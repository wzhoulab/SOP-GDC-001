import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


life = load_module("sop_gdc_lifecycle", ROOT / "lifecycle" / "sop_gdc_lifecycle.py")
builder = load_module("build_bundle", ROOT / "scripts" / "build_bundle.py")


class Stage4LifecycleTests(unittest.TestCase):
    def make_bundle(self, directory):
        dtt = directory / "qualified-gdc-client"
        dtt.write_text("#!/bin/sh\nprintf '2.3\\n'\n", encoding="utf-8")
        dtt.chmod(0o755)
        dtt_hash = hashlib.sha256(dtt.read_bytes()).hexdigest()
        output = directory / life.ARCHIVE_ROOT
        with patch.object(builder, "DTT_SHA256", dtt_hash), patch.object(life, "DTT_SHA256", dtt_hash):
            builder.build_bundle(ROOT, output, dtt)
            manifest = life.validate_bundle(output)
        return output, manifest

    def install_bundle(self, root):
        bundle, manifest = self.make_bundle(root)
        home = root / "home"
        dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
        with patch.object(life, "DTT_SHA256", dtt_hash):
            self.assertEqual(life.fresh_install(home, bundle, manifest), 0)
        return home, bundle, manifest

    def test_builder_rejects_relative_dtt_even_if_qualified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dtt = root / "qualified-gdc-client"
            dtt.write_text("#!/bin/sh\nprintf '2.3\\n'\n", encoding="utf-8")
            dtt.chmod(0o755)
            relative = Path(os.path.relpath(dtt, Path.cwd()))
            with patch.object(builder, "DTT_SHA256", hashlib.sha256(dtt.read_bytes()).hexdigest()), patch.object(builder, "dtt_version", return_value="2.3"):
                with self.assertRaises(builder.BundleError):
                    builder.build_bundle(ROOT, root / builder.ARCHIVE_ROOT, relative)

    def test_absolute_qualified_dtt_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle, manifest = self.make_bundle(Path(directory))
            self.assertEqual(manifest["dtt"]["version_output"], "2.3")
            self.assertTrue((bundle / "engine" / "dtt" / "gdc-client").is_file())

    def test_builder_manifest_and_bundle_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle, manifest = self.make_bundle(Path(directory))
            self.assertEqual(manifest["product_id"], "SOP-GDC-001")
            self.assertEqual(manifest["sop_version"], "0.5.0")
            self.assertEqual((bundle / "VERSION").read_text(encoding="utf-8"), "0.5.0\n")
            self.assertEqual(set(life.all_regular_files(bundle)), {entry["path"] for entry in manifest["files"]})
            self.assertTrue((bundle / "SHA256SUMS").is_file())

    def test_bundle_tamper_and_path_escape_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle, _ = self.make_bundle(Path(directory))
            (bundle / "README.md").write_text("tampered\n", encoding="utf-8")
            with patch.object(life, "DTT_SHA256", hashlib.sha256((Path(directory) / "qualified-gdc-client").read_bytes()).hexdigest()):
                with self.assertRaises(life.LifecycleError):
                    life.validate_bundle(bundle)
            with self.assertRaises(life.LifecycleError):
                life.safe_relative("../outside")

    def test_install_noop_uninstall_and_unknown_content_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home = root / "home"
            with patch.object(life, "DTT_SHA256", hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()):
                self.assertEqual(life.fresh_install(home, bundle, manifest), 0)
                installed = home / life.INSTALL_MANIFEST
                self.assertTrue(installed.is_file())
                self.assertEqual(life.installed_status(home)[0], "MANIFEST")
                self.assertEqual(life.fresh_install(home, bundle, manifest), 0)
                marker = home / life.PRODUCT_ROOT / "user-owned.txt"
                marker.write_text("keep\n", encoding="utf-8")
                self.assertEqual(life.uninstall(home, lambda: "n"), 0)
                self.assertTrue(marker.exists())
                self.assertEqual(life.uninstall(home, lambda: "yes"), 0)
                self.assertTrue(marker.exists())
                self.assertFalse(installed.exists())

    def test_owned_leaf_symlink_fails_closed_for_validation_and_uninstall(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home, _, _ = self.install_bundle(root)
            user_target = home / "user-target.txt"
            user_target.write_bytes(b"user data\n")
            owned = home / life.STABLE_COMMAND
            owned.unlink()
            owned.symlink_to(user_target)
            with self.assertRaises(life.LifecycleError):
                life.validate_installed_manifest(home)
            with self.assertRaises(life.LifecycleError):
                life.uninstall(home, lambda: "yes")
            self.assertEqual(user_target.read_bytes(), b"user data\n")

    def test_owned_parent_symlink_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home, _, _ = self.install_bundle(root)
            real_bin = home / ".local" / "bin"
            moved_bin = home / ".local" / "bin-real"
            user_bin = home / "user-bin"
            user_bin.mkdir()
            shutil.copyfile(real_bin / "SOP-GDC-001", user_bin / "SOP-GDC-001")
            real_bin.rename(moved_bin)
            real_bin.symlink_to(user_bin, target_is_directory=True)
            with self.assertRaises(life.LifecycleError):
                life.validate_installed_manifest(home)
            self.assertEqual((user_bin / "SOP-GDC-001").read_bytes(), (moved_bin / "SOP-GDC-001").read_bytes())

    def test_uninstall_rechecks_after_confirmation_before_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home, _, _ = self.install_bundle(root)
            manifest = life.validate_installed_manifest(home)
            owned_relative = next(entry["path"] for entry in manifest["files"] if entry["path"].endswith("SOP_GDC_001_v0.5.0.py"))
            owned = home / owned_relative
            other = home / life.STABLE_COMMAND
            user_target = home / "user-data.txt"
            user_target.write_bytes(b"keep this data\n")
            other_before = other.read_bytes()

            def replace_before_confirmation():
                owned.unlink()
                owned.symlink_to(user_target)
                return "yes"

            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            with patch.object(life, "DTT_SHA256", dtt_hash):
                with self.assertRaises(life.LifecycleError):
                    life.uninstall(home, replace_before_confirmation)
            self.assertEqual(user_target.read_bytes(), b"keep this data\n")
            self.assertEqual(other.read_bytes(), other_before)
            self.assertTrue((home / life.INSTALL_MANIFEST).is_file())

    def test_uninstall_preserves_unknown_directories_and_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home, _, _ = self.install_bundle(root)
            product = home / life.PRODUCT_ROOT
            unknown_file = product / "unknown.txt"
            unknown_file.write_text("keep\n", encoding="utf-8")
            unknown_nonempty = product / "unknown-nonempty"
            unknown_nonempty.mkdir()
            (unknown_nonempty / "nested.txt").write_text("keep\n", encoding="utf-8")
            unknown_empty = product / "unknown-empty"
            unknown_empty.mkdir()
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            with patch.object(life, "DTT_SHA256", dtt_hash):
                self.assertEqual(life.uninstall(home, lambda: "yes"), 0)
            self.assertTrue(unknown_file.is_file())
            self.assertTrue((unknown_nonempty / "nested.txt").is_file())
            self.assertTrue(unknown_empty.is_dir())

    def test_uninstall_cleans_only_owned_empty_parent_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home, _, _ = self.install_bundle(root)
            product = home / life.PRODUCT_ROOT
            release = product / "releases" / life.VERSION
            self.assertTrue(release.is_dir())
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            with patch.object(life, "DTT_SHA256", dtt_hash):
                self.assertEqual(life.uninstall(home, lambda: "yes"), 0)
            self.assertFalse(release.exists())
            self.assertFalse(product.exists())

    def test_exact_v01_upgrade_removes_only_program_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home = root / "home"
            old_launcher = Path.home() / ".local/bin/SOP-GDC-001"
            old_core = Path.home() / ".local/share/SOP-GDC-001/SOP_GDC_001_v0.1.0.py"
            target_launcher = home / ".local/bin/SOP-GDC-001"
            target_core = home / ".local/share/SOP-GDC-001/SOP_GDC_001_v0.1.0.py"
            target_launcher.parent.mkdir(parents=True)
            target_core.parent.mkdir(parents=True)
            shutil.copyfile(old_launcher, target_launcher)
            target_launcher.chmod(stat.S_IMODE(old_launcher.stat().st_mode))
            shutil.copyfile(old_core, target_core)
            with patch.object(life, "DTT_SHA256", hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()):
                self.assertEqual(life.upgrade(home, bundle, manifest), 0)
            self.assertFalse(target_core.exists())
            installed = json.loads((home / life.INSTALL_MANIFEST).read_text(encoding="utf-8"))
            self.assertEqual(installed["sop_version"], "0.5.0")
            self.assertTrue((home / life.STABLE_COMMAND).is_file())

    def test_switch_failure_restores_existing_v01_installation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home = root / "home"
            target_launcher = home / ".local/bin/SOP-GDC-001"
            target_core = home / ".local/share/SOP-GDC-001/SOP_GDC_001_v0.1.0.py"
            target_launcher.parent.mkdir(parents=True)
            target_core.parent.mkdir(parents=True)
            shutil.copyfile(Path.home() / ".local/bin/SOP-GDC-001", target_launcher)
            target_launcher.chmod(stat.S_IMODE((Path.home() / ".local/bin/SOP-GDC-001").stat().st_mode))
            shutil.copyfile(Path.home() / ".local/share/SOP-GDC-001/SOP_GDC_001_v0.1.0.py", target_core)
            old_launcher_hash = hashlib.sha256(target_launcher.read_bytes()).hexdigest()
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            with patch.object(life, "DTT_SHA256", dtt_hash), patch.dict("os.environ", {"SOP_GDC_STAGE4_TEST_FAIL": "switch"}):
                with self.assertRaises(life.LifecycleError):
                    life.upgrade(home, bundle, manifest)
            self.assertEqual(hashlib.sha256(target_launcher.read_bytes()).hexdigest(), old_launcher_hash)
            self.assertTrue(target_core.exists())
            self.assertFalse((home / life.INSTALL_MANIFEST).exists())
            self.assertFalse((home / life.PRODUCT_ROOT / "releases" / life.VERSION).exists())


if __name__ == "__main__":
    unittest.main()
