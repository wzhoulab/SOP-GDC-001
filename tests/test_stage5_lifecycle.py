import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


life = load_module("sop_gdc_lifecycle", ROOT / "lifecycle" / "lifecycle.py")
builder = load_module("build_bundle", ROOT / "scripts" / "build_bundle.py")


def formal_v01_bytes(name):
    return subprocess.run(["git", "show", f"v0.1.0:{name}"], cwd=ROOT, check=True, capture_output=True).stdout


class Stage5LifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Real launchers use python -B. Direct fixture imports must preserve
        # the same no-bytecode condition or they mutate the owned inventory.
        cls.bytecode_policy = patch.object(sys, "dont_write_bytecode", True)
        cls.bytecode_policy.start()
        cls.addClassCleanup(cls.bytecode_policy.stop)

    def make_bundle(self, directory):
        dtt = directory / "qualified-gdc-client"
        dtt.write_text("#!/bin/sh\nprintf '2.3\\n'\n", encoding="utf-8")
        dtt.chmod(0o755)
        dtt_hash = hashlib.sha256(dtt.read_bytes()).hexdigest()
        output = directory / life.ARCHIVE_ROOT
        with patch.object(builder, "DTT_SHA256_BY_PLATFORM", {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}), patch.object(life, "DTT_SHA256_BY_PLATFORM", {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}):
            builder.build_tree(ROOT, output, dtt, dtt, host_platform="macos-arm64")
            manifest = life.validate_bundle(output)
        return output, manifest

    def install_bundle(self, root):
        bundle, manifest = self.make_bundle(root)
        home = root / "home"
        dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
        with patch.object(life, "DTT_SHA256_BY_PLATFORM", {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}):
            self.assertEqual(life.fresh_install(home, bundle, manifest), 0)
        return home, bundle, manifest

    def synthetic_predecessor_install(self, root, bundle, bundle_manifest, version, home=None):
        """Create a manifest-valid predecessor release for transaction tests."""
        home = home or root / "upgrade-home"
        entries = []
        for source, target in life.candidate_files(bundle, bundle_manifest):
            old_target = target.replace(f"/{life.VERSION}/", f"/{version}/").replace(f"SOP_GDC_001_v{life.VERSION}.py", f"SOP_GDC_001_v{version}.py")
            destination = home / old_target
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(bundle / source, destination)
            destination.chmod(stat.S_IMODE((bundle / source).stat().st_mode))
            entries.append(life.manifest_file_entry(destination, old_target, "release_payload" if old_target != life.STABLE_COMMAND else "stable_launcher"))
        entries.append({"path": life.INSTALL_MANIFEST, "sha256": None, "mode": "0644", "role": "install_manifest"})
        entries.sort(key=lambda entry: entry["path"].encode("utf-8"))
        old_manifest = {
            "manifest_format_version": 1,
            "product_id": life.PRODUCT,
            "sop_version": version,
            "active_release": version,
            "product_root": life.PRODUCT_ROOT,
            "stable_command": life.STABLE_COMMAND,
            "files": entries,
        }
        manifest_path = home / life.INSTALL_MANIFEST
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_bytes(life.json_bytes(old_manifest))
        life.validate_installed_manifest(home)
        return home, old_manifest

    def synthetic_v05_install(self, root, bundle, bundle_manifest):
        return self.synthetic_predecessor_install(root, bundle, bundle_manifest, "0.5.0")

    def synthetic_v06_install(self, root, bundle, bundle_manifest):
        return self.synthetic_predecessor_install(root, bundle, bundle_manifest, "0.6.0")

    def synthetic_v10_install(self, root, bundle, bundle_manifest, home=None):
        return self.synthetic_predecessor_install(root, bundle, bundle_manifest, "1.0.0", home=home)

    def make_archive(self, root):
        dtt = root / "qualified-gdc-client"
        dtt.write_text("#!/bin/sh\nprintf '2.3\\n'\n", encoding="utf-8")
        dtt.chmod(0o755)
        dtt_hash = hashlib.sha256(dtt.read_bytes()).hexdigest()
        hashes = {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}
        archive = root / builder.ARCHIVE_NAME
        with patch.object(builder, "DTT_SHA256_BY_PLATFORM", hashes), patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes):
            builder.build_bundle(ROOT, archive, dtt, dtt, host_platform="macos-arm64")
        return archive, dtt_hash

    def copy_candidate_bundle(self, root, label):
        source = root / life.ARCHIVE_ROOT
        if not source.is_dir():
            source, _ = self.make_bundle(root)
        parent = root / label
        parent.mkdir()
        copied = parent / life.ARCHIVE_ROOT
        shutil.copytree(source, copied)
        return copied

    def refresh_bundle_identity(self, bundle, *, version=None, path_substitutions=None):
        """Recompute manifest hashes and SHA256SUMS after a focused mutation."""
        manifest_path = bundle / "RELEASE_MANIFEST.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if version is not None:
            manifest["sop_version"] = version
            manifest["archive_root"] = bundle.name
        for entry in manifest["files"]:
            for old, new in (path_substitutions or {}).items():
                entry["path"] = entry["path"].replace(old, new)
            if entry["path"] not in {"RELEASE_MANIFEST.json", "SHA256SUMS"}:
                entry["sha256"] = life.sha256_file(bundle / entry["path"])
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        files = sorted((path for path in bundle.rglob("*") if path.is_file() and path.name != "SHA256SUMS"), key=lambda path: path.relative_to(bundle).as_posix().encode("utf-8"))
        (bundle / "SHA256SUMS").write_text("\n".join(f"{life.sha256_file(path)}  {path.relative_to(bundle).as_posix()}" for path in files) + "\n", encoding="ascii")
        return manifest

    def package_bundle(self, parent, bundle, dtt_hash):
        parent.mkdir(parents=True, exist_ok=True)
        archive_name = f"{bundle.name}.tar.gz"
        archive = parent / archive_name
        hashes = {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}
        with patch.object(builder, "DTT_SHA256_BY_PLATFORM", hashes), patch.object(builder, "ARCHIVE_NAME", archive_name):
            builder.create_archive(bundle, archive)
        builder.create_checksum_sidecar(archive)
        return archive

    def install_candidate(self, root, label="installed-home"):
        bundle, manifest = self.make_bundle(root)
        home = root / label
        dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
        hashes = {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}
        with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes):
            self.assertEqual(life.fresh_install(home, bundle, manifest), 0)
        return home, bundle, manifest, dtt_hash

    def test_builder_rejects_relative_dtt_even_if_qualified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dtt = root / "qualified-gdc-client"
            dtt.write_text("#!/bin/sh\nprintf '2.3\\n'\n", encoding="utf-8")
            dtt.chmod(0o755)
            relative = Path(os.path.relpath(dtt, Path.cwd()))
            with patch.object(builder, "DTT_SHA256_BY_PLATFORM", {"wsl2-x86_64": hashlib.sha256(dtt.read_bytes()).hexdigest(), "macos-arm64": hashlib.sha256(dtt.read_bytes()).hexdigest()}), patch.object(builder, "dtt_version", return_value="2.3"):
                with self.assertRaises(builder.BundleError):
                    builder.build_tree(ROOT, root / builder.ARCHIVE_ROOT, relative, dtt, host_platform="macos-arm64")

    def test_absolute_qualified_dtt_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle, manifest = self.make_bundle(Path(directory))
            self.assertEqual(manifest["supported_platforms"]["macos-arm64"]["dtt_runtime_version"], "2.3")
            self.assertTrue((bundle / "engine" / "dtt" / "macos-arm64" / "gdc-client").is_file())

    def test_builder_manifest_and_bundle_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle, manifest = self.make_bundle(Path(directory))
            self.assertEqual(manifest["product_id"], "SOP-GDC-001")
            self.assertEqual(manifest["sop_version"], life.VERSION)
            self.assertEqual((bundle / "VERSION").read_text(encoding="utf-8"), f"{life.VERSION}\n")
            self.assertEqual(set(life.all_regular_files(bundle)), {entry["path"] for entry in manifest["files"]})
            self.assertTrue((bundle / "SHA256SUMS").is_file())

    def test_bundle_tamper_and_path_escape_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle, _ = self.make_bundle(Path(directory))
            (bundle / "README.md").write_text("tampered\n", encoding="utf-8")
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: hashlib.sha256((Path(directory) / "qualified-gdc-client").read_bytes()).hexdigest() for key in life.DTT_SHA256_BY_PLATFORM}):
                with self.assertRaises(life.LifecycleError):
                    life.validate_bundle(bundle)
            with self.assertRaises(life.LifecycleError):
                life.safe_relative("../outside")

    def test_repeated_install_no_clobber_uninstall_and_unknown_content_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home = root / "home"
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest() for key in life.DTT_SHA256_BY_PLATFORM}):
                self.assertEqual(life.fresh_install(home, bundle, manifest), 0)
                installed = home / life.INSTALL_MANIFEST
                self.assertTrue(installed.is_file())
                self.assertEqual(life.installed_status(home)[0], "MANIFEST")
                with self.assertRaises(life.LifecycleError):
                    life.fresh_install(home, bundle, manifest)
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
            owned_relative = next(entry["path"] for entry in manifest["files"] if entry["path"].endswith(f"SOP_GDC_001_v{life.VERSION}.py"))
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
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}):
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
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}):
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
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}):
                self.assertEqual(life.uninstall(home, lambda: "yes"), 0)
            self.assertFalse(release.exists())
            self.assertFalse(product.exists())

    def test_exact_v01_upgrade_removes_only_program_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home = root / "home"
            target_launcher = home / ".local/bin/SOP-GDC-001"
            target_core = home / ".local/share/SOP-GDC-001/SOP_GDC_001_v0.1.0.py"
            target_launcher.parent.mkdir(parents=True)
            target_core.parent.mkdir(parents=True)
            target_launcher.write_bytes(formal_v01_bytes("SOP-GDC-001"))
            target_launcher.chmod(0o755)
            target_core.write_bytes(formal_v01_bytes("SOP_GDC_001_v0.1.0.py"))
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest() for key in life.DTT_SHA256_BY_PLATFORM}):
                self.assertEqual(life.upgrade(home, bundle, manifest), 0)
            self.assertFalse(target_core.exists())
            installed = json.loads((home / life.INSTALL_MANIFEST).read_text(encoding="utf-8"))
            self.assertEqual(installed["sop_version"], life.VERSION)
            self.assertTrue((home / life.STABLE_COMMAND).is_file())

    def test_exact_v06_upgrade_removes_only_owned_predecessor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home, old_manifest = self.synthetic_v06_install(root, bundle, manifest)
            sentinel = home / "user-project" / "result.tsv"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_bytes(b"preserve\n")
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}):
                self.assertEqual(life.upgrade(home, bundle, manifest), 0)
            installed = life.validate_installed_manifest(home)
            self.assertEqual(installed["sop_version"], life.VERSION)
            self.assertTrue((home / life.PRODUCT_ROOT / "releases" / "0.6.0").is_dir())
            self.assertEqual(installed["previous_releases"], ["0.6.0"])
            self.assertTrue(sentinel.is_file())
            self.assertEqual(sentinel.read_bytes(), b"preserve\n")

    def test_rollback_can_reupgrade_same_candidate_and_preserve_user_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home, _ = self.synthetic_v06_install(root, bundle, manifest)
            sentinel = home / "user-project" / "result.tsv"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_bytes(b"preserve\n")
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}):
                self.assertEqual(life.upgrade(home, bundle, manifest), 0)
                self.assertEqual(life.rollback(home), 0)
                rolled_back = life.validate_installed_manifest(home)
                self.assertEqual(rolled_back["active_release"], "0.6.0")
                self.assertEqual(rolled_back["sop_version"], life.VERSION)
                self.assertEqual(life.upgrade(home, bundle, manifest), 0)
            reactivated = life.validate_installed_manifest(home)
            self.assertEqual(reactivated["active_release"], life.VERSION)
            self.assertEqual(reactivated["previous_releases"], ["0.6.0"])
            self.assertTrue(sentinel.is_file())
            self.assertEqual(sentinel.read_bytes(), b"preserve\n")

    def test_switch_failure_restores_existing_v01_installation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home = root / "home"
            target_launcher = home / ".local/bin/SOP-GDC-001"
            target_core = home / ".local/share/SOP-GDC-001/SOP_GDC_001_v0.1.0.py"
            target_launcher.parent.mkdir(parents=True)
            target_core.parent.mkdir(parents=True)
            target_launcher.write_bytes(formal_v01_bytes("SOP-GDC-001"))
            target_launcher.chmod(0o755)
            target_core.write_bytes(formal_v01_bytes("SOP_GDC_001_v0.1.0.py"))
            old_launcher_hash = hashlib.sha256(target_launcher.read_bytes()).hexdigest()
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            original_copy_atomic = life.copy_atomic
            failure_injected = False

            def fail_when_switching(source, destination, *, mode=None):
                nonlocal failure_injected
                if destination == target_launcher and not failure_injected:
                    failure_injected = True
                    raise life.LifecycleError("injected switch failure for focused test")
                return original_copy_atomic(source, destination, mode=mode)

            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}), patch.object(life, "copy_atomic", side_effect=fail_when_switching):
                with self.assertRaises(life.LifecycleError):
                    life.upgrade(home, bundle, manifest)
            self.assertEqual(hashlib.sha256(target_launcher.read_bytes()).hexdigest(), old_launcher_hash)
            self.assertTrue(target_core.exists())
            self.assertFalse((home / life.INSTALL_MANIFEST).exists())
            self.assertFalse((home / life.PRODUCT_ROOT / "releases" / life.VERSION).exists())

    def test_candidate_collision_preserves_old_active_release_and_unknown_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home, old_manifest = self.synthetic_v05_install(root, bundle, manifest)
            collision = home / life.PRODUCT_ROOT / "releases" / life.VERSION / f"SOP_GDC_001_v{life.VERSION}.py"
            collision.parent.mkdir(parents=True, exist_ok=True)
            collision.write_bytes(b"user-owned collision\n")
            old_core = home / life.PRODUCT_ROOT / "releases" / "0.5.0" / "SOP_GDC_001_v0.5.0.py"
            old_core_hash = hashlib.sha256(old_core.read_bytes()).hexdigest()
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}):
                with self.assertRaises(life.LifecycleError):
                    life.upgrade(home, bundle, manifest)
            self.assertEqual(life.validate_installed_manifest(home), old_manifest)
            self.assertEqual(hashlib.sha256(old_core.read_bytes()).hexdigest(), old_core_hash)
            self.assertEqual(collision.read_bytes(), b"user-owned collision\n")
            self.assertFalse((home / life.PRODUCT_ROOT / "releases" / life.VERSION / "dtt").exists())

    def test_post_switch_validation_failure_restores_old_active_release(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home, old_manifest = self.synthetic_v05_install(root, bundle, manifest)
            sentinel = home / "user-project-data" / "result.tsv"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_bytes(b"do not change\n")
            def fail_after_switch(*args, **kwargs):
                raise life.LifecycleError("injected post-switch validation failure for focused test")

            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}), patch.object(life, "validate_active_release", side_effect=fail_after_switch):
                with self.assertRaises(life.LifecycleError):
                    life.upgrade(home, bundle, manifest)
            self.assertEqual(life.validate_installed_manifest(home), old_manifest)
            self.assertEqual(sentinel.read_bytes(), b"do not change\n")
            self.assertFalse((home / life.PRODUCT_ROOT / "releases" / life.VERSION).exists())
            self.assertTrue((home / life.PRODUCT_ROOT / "releases" / "0.5.0").is_dir())

    def test_uninstall_prompt_is_exact_and_reprompts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home, _, _ = self.install_bundle(root)
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            hashes = {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}
            answers = iter(["maybe", "n"])
            output = io.StringIO()
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes), redirect_stdout(output):
                self.assertEqual(life.uninstall(home, lambda: next(answers)), 0)
            text = output.getvalue()
            self.assertIn("Continue uninstall? [Y/N]", text)
            self.assertIn("Enter Y or Yes to uninstall, or N or No to cancel.", text)
            self.assertIn("Uninstall cancelled; no files were changed.", text)
            self.assertTrue((home / life.INSTALL_MANIFEST).is_file())

            blank = io.StringIO()
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes), redirect_stdout(blank):
                self.assertEqual(life.uninstall(home, lambda: ""), 0)
            self.assertIn("Uninstall cancelled; no files were changed.", blank.getvalue())

            def interrupted():
                raise KeyboardInterrupt

            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes), redirect_stdout(io.StringIO()):
                self.assertEqual(life.uninstall(home, interrupted), 0)
            self.assertTrue((home / life.INSTALL_MANIFEST).is_file())

            confirmed = io.StringIO()
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes), redirect_stdout(confirmed):
                self.assertEqual(life.uninstall(home, lambda: " YES "), 0)
            self.assertIn("Uninstalled", confirmed.getvalue())
            self.assertFalse((home / life.INSTALL_MANIFEST).exists())

    def test_installed_archive_upgrade_from_home_and_already_current(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            archive, dtt_hash = self.make_archive(root)
            home = root / "archive-home"
            self.synthetic_v10_install(root, bundle, manifest, home=home)
            sentinel = home / "user-project" / "result.tsv"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_bytes(b"preserve\n")
            shutil.copyfile(archive, home / archive.name)
            shutil.copyfile(archive.with_name(archive.name + ".sha256"), home / f"{archive.name}.sha256")
            hashes = {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes):
                self.assertEqual(life.upgrade_from_archive(home), 0)
            installed = life.validate_installed_manifest(home)
            self.assertEqual(installed["sop_version"], life.VERSION)
            self.assertEqual(installed["previous_releases"], ["1.0.0"])
            self.assertTrue((home / life.PRODUCT_ROOT / "releases" / "1.0.0").is_dir())
            self.assertEqual(sentinel.read_bytes(), b"preserve\n")
            output = io.StringIO()
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes), redirect_stdout(output):
                self.assertEqual(life.upgrade_from_archive(home), 0)
            self.assertIn("ALREADY_CURRENT", output.getvalue())
            self.assertEqual(life.validate_installed_manifest(home), installed)

    def test_installed_archive_upgrade_explicit_from_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            archive, dtt_hash = self.make_archive(root)
            home = root / "from-home"
            self.synthetic_v10_install(root, bundle, manifest, home=home)
            hashes = {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes):
                self.assertEqual(life.upgrade_from_archive(home, str(archive)), 0)
            self.assertEqual(life.validate_installed_manifest(home)["sop_version"], life.VERSION)

    def test_archive_upgrade_fails_closed_without_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            archive, dtt_hash = self.make_archive(root)
            home = root / "closed-home"
            self.synthetic_v10_install(root, bundle, manifest, home=home)
            hashes = {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes):
                with self.assertRaisesRegex(life.LifecycleError, "no SOP-GDC-001-v"):
                    life.upgrade_from_archive(home)
                shutil.copyfile(archive, home / archive.name)
                with self.assertRaisesRegex(life.LifecycleError, "sidecar is missing"):
                    life.upgrade_from_archive(home)
                shutil.copyfile(archive.with_name(archive.name + ".sha256"), home / f"{archive.name}.sha256")
                with (home / archive.name).open("ab") as handle:
                    handle.write(b"tampered")
                with self.assertRaisesRegex(life.LifecycleError, "checksum does not match"):
                    life.upgrade_from_archive(home)
                bad_archive = root / "SOP-GDC-001-v1.1.1.tar.gz"
                with tarfile.open(bad_archive, "w:gz") as bundle:
                    root_info = tarfile.TarInfo("SOP-GDC-001-v1.1.1")
                    root_info.type = tarfile.DIRTYPE
                    root_info.mode = 0o755
                    bundle.addfile(root_info)
                    file_info = tarfile.TarInfo("SOP-GDC-001-v1.1.1/README.md")
                    file_info.size = 1
                    file_info.mode = 0o600
                    bundle.addfile(file_info, io.BytesIO(b"x"))
                bad_archive.with_name(f"{bad_archive.name}.sha256").write_text(f"{hashlib.sha256(bad_archive.read_bytes()).hexdigest()}  {bad_archive.name}\n", encoding="ascii")
                with self.assertRaisesRegex(life.LifecycleError, "mode is not allowed"):
                    life.upgrade_from_archive(home, str(bad_archive))
            self.assertEqual(life.validate_installed_manifest(home)["sop_version"], "1.0.0")

    def test_candidate_declaration_is_validated_against_its_own_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}):
                self.assertEqual(
                    life.validate_bundle_declaration(bundle, expected_root=life.ARCHIVE_ROOT, expected_version=life.VERSION, runtime_factory=lambda: life.bundle_runtime(bundle)),
                    manifest,
                )
            with self.assertRaises(life.LifecycleError):
                life.validate_bundle_declaration(bundle, expected_root="SOP-GDC-001-v1.1.1", expected_version=life.VERSION, runtime_factory=lambda: life.bundle_runtime(bundle))
            with self.assertRaises(life.LifecycleError):
                life.validate_bundle_declaration(bundle, expected_root=life.ARCHIVE_ROOT, expected_version="1.1.1", runtime_factory=lambda: life.bundle_runtime(bundle))

    def test_archive_discovery_requires_explicit_selection_when_ambiguous(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home = root / "ambiguous-home"
            home.mkdir()
            for name in (builder.ARCHIVE_NAME, "SOP-GDC-001-v1.0.0.tar.gz"):
                (home / name).write_bytes(b"placeholder")
            with self.assertRaisesRegex(life.LifecycleError, "multiple candidate archives"):
                life.find_home_archive(home)

    def test_v10_first_upgrade_rollback_and_reactivation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home, previous = self.synthetic_v10_install(root, bundle, manifest)
            sentinel = home / "user-project" / "result.tsv"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_bytes(b"preserve\n")
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            hashes = {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes):
                with patch.object(life, "validate_active_release", side_effect=KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        life.upgrade(home, bundle, manifest)
                self.assertEqual(life.validate_installed_manifest(home), previous)
                self.assertEqual(life.upgrade(home, bundle, manifest), 0)
                upgraded = life.validate_installed_manifest(home)
                self.assertEqual(upgraded["active_release"], life.VERSION)
                self.assertEqual(upgraded["previous_releases"], ["1.0.0"])
                self.assertTrue((home / life.PRODUCT_ROOT / "releases" / "1.0.0" / "SOP_GDC_001_v1.0.0.py").is_file())
                validate = life.validate_installed_manifest

                def interrupt_rollback(*args, **kwargs):
                    current = validate(*args, **kwargs)
                    if current["active_release"] == "1.0.0":
                        raise KeyboardInterrupt
                    return current

                with patch.object(life, "validate_installed_manifest", side_effect=interrupt_rollback):
                    with self.assertRaises(KeyboardInterrupt):
                        life.rollback(home)
                self.assertEqual(validate(home), upgraded)
                self.assertEqual(life.rollback(home), 0)
                previous = validate(home)
                self.assertEqual(life.validate_installed_manifest(home)["active_release"], "1.0.0")
                with patch.object(life, "validate_active_release", side_effect=KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        life.upgrade(home, bundle, manifest)
                self.assertEqual(life.validate_installed_manifest(home), previous)
                self.assertEqual(life.upgrade(home, bundle, manifest), 0)
            reactivated = life.validate_installed_manifest(home)
            self.assertEqual(reactivated["active_release"], life.VERSION)
            self.assertEqual(reactivated["previous_releases"], ["1.0.0"])
            self.assertEqual(sentinel.read_bytes(), b"preserve\n")

    def test_same_version_different_identity_archive_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home, bundle, manifest, dtt_hash = self.install_candidate(root)
            installed_before = life.validate_installed_manifest(home)
            sentinel = home / "user-project" / "result.tsv"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_bytes(b"preserve\n")
            altered = self.copy_candidate_bundle(root, "altered")
            (altered / "README.md").write_text((altered / "README.md").read_text(encoding="utf-8") + "altered\n", encoding="utf-8")
            self.refresh_bundle_identity(altered)
            archive = self.package_bundle(root / "altered-archive", altered, dtt_hash)
            hashes = {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes):
                with self.assertRaisesRegex(life.LifecycleError, "same-version candidate identity"):
                    life.upgrade_from_archive(home, str(archive))
            self.assertEqual(life.validate_installed_manifest(home), installed_before)
            self.assertEqual(sentinel.read_bytes(), b"preserve\n")
            self.assertFalse((home / life.PRODUCT_ROOT / "releases" / "1.1.1").exists())

    def test_lower_version_archive_is_refused_before_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home, bundle, manifest, dtt_hash = self.install_candidate(root)
            installed_before = life.validate_installed_manifest(home)
            lowered = self.copy_candidate_bundle(root, "lowered")
            os.rename(lowered / "engine" / f"SOP_GDC_001_v{life.VERSION}.py", lowered / "engine" / "SOP_GDC_001_v0.9.0.py")
            (lowered / "VERSION").write_text("0.9.0\n", encoding="utf-8")
            os.rename(lowered, lowered.parent / "SOP-GDC-001-v0.9.0")
            lowered = lowered.parent / "SOP-GDC-001-v0.9.0"
            self.refresh_bundle_identity(lowered, version="0.9.0", path_substitutions={f"SOP_GDC_001_v{life.VERSION}.py": "SOP_GDC_001_v0.9.0.py"})
            archive = self.package_bundle(root / "lower-archive", lowered, dtt_hash)
            hashes = {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes):
                with self.assertRaisesRegex(life.LifecycleError, "older than the active release"):
                    life.upgrade_from_archive(home, str(archive))
            self.assertEqual(life.validate_installed_manifest(home), installed_before)
            self.assertFalse((home / life.PRODUCT_ROOT / "releases" / "0.9.0").exists())

    def test_archive_route_does_not_execute_candidate_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home, bundle, manifest, dtt_hash = self.install_candidate(root)
            installed_before = life.validate_installed_manifest(home)
            sentinel = root / "candidate-runtime-executed"
            altered = self.copy_candidate_bundle(root, "sentinel-bundle")
            (altered / "engine" / "python" / "platform_runtime.py").write_text(
                f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('executed')\n",
                encoding="utf-8",
            )
            self.refresh_bundle_identity(altered)
            archive = self.package_bundle(root / "sentinel-archive", altered, dtt_hash)
            hashes = {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", hashes):
                with self.assertRaisesRegex(life.LifecycleError, "same-version candidate identity"):
                    life.upgrade_from_archive(home, str(archive))
            self.assertFalse(sentinel.exists())
            self.assertEqual(life.validate_installed_manifest(home), installed_before)

    def test_unknown_manifest_predecessor_refuses_without_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, manifest = self.make_bundle(root)
            home, old_manifest = self.synthetic_v05_install(root, bundle, manifest)
            old_manifest["sop_version"] = "0.4.0"
            old_manifest["active_release"] = "0.4.0"
            (home / life.INSTALL_MANIFEST).write_bytes(life.json_bytes(old_manifest))
            old_core = home / life.PRODUCT_ROOT / "releases" / "0.5.0" / "SOP_GDC_001_v0.5.0.py"
            old_core_hash = hashlib.sha256(old_core.read_bytes()).hexdigest()
            dtt_hash = hashlib.sha256((root / "qualified-gdc-client").read_bytes()).hexdigest()
            with patch.object(life, "DTT_SHA256_BY_PLATFORM", {key: dtt_hash for key in life.DTT_SHA256_BY_PLATFORM}):
                with self.assertRaises(life.LifecycleError):
                    life.upgrade(home, bundle, manifest)
            self.assertEqual(life.validate_installed_manifest(home), old_manifest)
            self.assertEqual(hashlib.sha256(old_core.read_bytes()).hexdigest(), old_core_hash)
            self.assertFalse((home / life.PRODUCT_ROOT / "releases" / life.VERSION).exists())


if __name__ == "__main__":
    unittest.main()
