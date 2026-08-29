import hashlib
import importlib.util
import json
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
