import hashlib
import importlib.util
import io
import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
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


runtime = load_module("stage6_platform_runtime", ROOT / "python" / "platform_runtime.py")
builder = load_module("stage6_builder", ROOT / "scripts" / "build_bundle.py")
life = load_module("stage6_lifecycle", ROOT / "lifecycle" / "lifecycle.py")


class Stage6PlatformTests(unittest.TestCase):
    def facts(self, **values):
        facts = {
            "python_version_info": (3, 12, 4),
            "python_version": "3.12.4",
            "system": "Darwin",
            "sys_platform": "darwin",
            "machine": "arm64",
            "macos_version": "15.7.7",
            "proc_translated": 0,
            "wsl2": False,
        }
        facts.update(values)
        return facts

    def test_dispatcher_accepts_only_two_frozen_profiles(self):
        self.assertEqual(runtime.resolve_platform(self.facts()), "macos-arm64")
        self.assertEqual(runtime.resolve_platform(self.facts(system="Linux", sys_platform="linux", machine="x86_64", macos_version="", wsl2=True)), "wsl2-x86_64")
        for facts in (
            self.facts(python_version_info=(3, 9, 6), python_version="3.9.6"),
            self.facts(machine="x86_64"),
            self.facts(proc_translated=1),
            self.facts(macos_version="13.6"),
            self.facts(system="Linux", sys_platform="linux", machine="x86_64", macos_version="", wsl2=False),
            self.facts(system="Windows", sys_platform="win32", machine="AMD64"),
        ):
            with self.assertRaises(runtime.PlatformError):
                runtime.resolve_platform(facts)

    def test_launcher_negative_case_uses_controlled_incompatible_python(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake_bin = root / "fake-bin"
            fake_bin.mkdir()
            fake_python = fake_bin / "python3"
            sentinel = root / "fake-python-executed"
            # The launcher invokes the first PATH python3 with `-B -c` for
            # its compatibility probe on macOS.  Linux/WSL intentionally
            # selects the fixed /usr/bin/python3 instead, so the sentinel
            # distinguishes the two frozen launcher contracts.
            fake_python.write_text(f"#!/bin/sh\ntouch '{sentinel}'\nexit 1\n", encoding="utf-8")
            fake_python.chmod(0o755)
            candidate_root = root / life.ARCHIVE_ROOT
            candidate_root.mkdir()
            shutil.copy2(ROOT / "SOP-GDC-001", candidate_root / "SOP-GDC-001")
            lifecycle_dir = candidate_root / "lifecycle"
            lifecycle_dir.mkdir()
            shutil.copy2(ROOT / "lifecycle" / "lifecycle.py", lifecycle_dir / "sop_gdc_lifecycle.py")
            home = root / "home"
            home.mkdir()
            before = list(home.rglob("*"))
            environment = os.environ.copy()
            environment.update({"HOME": str(home), "PATH": f"{fake_bin}:/usr/bin:/bin:/usr/sbin:/sbin"})
            result = subprocess.run([str(candidate_root / "SOP-GDC-001"), "--install"], cwd=home, env=environment, text=True, capture_output=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(before, list(home.rglob("*")))

            host_system = platform.system()
            host_sys_platform = sys.platform
            host_machine = platform.machine()
            try:
                wsl_kernel = Path("/proc/sys/kernel/osrelease").read_text(encoding="utf-8", errors="replace").lower()
            except OSError:
                wsl_kernel = ""

            if host_system == "Darwin" and host_sys_platform == "darwin" and host_machine == "arm64":
                self.assertTrue(sentinel.is_file())
                self.assertIn("python3 >= 3.11", result.stderr)
                self.assertNotIn("RELEASE_MANIFEST", result.stderr)
            elif host_system == "Linux" and host_sys_platform == "linux" and host_machine == "x86_64" and ("microsoft-standard" in wsl_kernel or "wsl2" in wsl_kernel):
                self.assertFalse(sentinel.exists())
                self.assertNotIn("python3 >= 3.11", result.stderr)
                self.assertIn("LIFECYCLE_ERROR: cannot read JSON metadata", result.stderr)
            else:
                self.skipTest("host is outside the two frozen platform profiles")

    def test_builder_hashes_foreign_payload_without_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / "foreign-executed"
            foreign = root / "linux-gdc-client"
            foreign.write_text(f"#!/bin/sh\ntouch '{marker}'\nprintf '2.3\\n'\n", encoding="utf-8")
            foreign.chmod(0o755)
            selected = root / "mac-gdc-client"
            selected.write_text("#!/bin/sh\nprintf '2.3\\n'\n", encoding="utf-8")
            selected.chmod(0o755)
            hashes = {
                "wsl2-x86_64": hashlib.sha256(foreign.read_bytes()).hexdigest(),
                "macos-arm64": hashlib.sha256(selected.read_bytes()).hexdigest(),
            }
            output = root / builder.ARCHIVE_ROOT
            with patch.object(builder, "DTT_SHA256_BY_PLATFORM", hashes):
                builder.build_tree(ROOT, output, foreign, selected, host_platform="macos-arm64")
            self.assertFalse(marker.exists())
            manifest = json.loads((output / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["manifest_format_version"], 2)
            self.assertEqual(set(manifest["supported_platforms"]), {"wsl2-x86_64", "macos-arm64"})
            self.assertFalse(any(key in manifest for key in ("architecture", "target_platform", "dtt")))

    def test_builder_sidecar_uses_archive_basename_and_verifies_in_place(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dtt = root / "qualified-gdc-client"
            dtt.write_text("#!/bin/sh\nprintf '2.3\\n'\n", encoding="utf-8")
            dtt.chmod(0o755)
            dtt_hash = hashlib.sha256(dtt.read_bytes()).hexdigest()
            archive = root / builder.ARCHIVE_NAME
            with patch.object(builder, "DTT_SHA256_BY_PLATFORM", {"wsl2-x86_64": dtt_hash, "macos-arm64": dtt_hash}):
                builder.build_bundle(ROOT, archive, dtt, dtt, host_platform="macos-arm64")
            sidecar = archive.with_name(f"{archive.name}.sha256")
            self.assertEqual(sidecar.read_text(encoding="ascii"), f"{hashlib.sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n")
            self.assertNotIn(str(archive.parent), sidecar.read_text(encoding="ascii"))
            result = subprocess.run(["sha256sum", "--check", "--strict", sidecar.name], cwd=archive.parent, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_archive_namespace_rejects_casefold_collision(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "bad.tar.gz"
            with tarfile.open(archive, "w:gz") as bundle:
                for name in (life.ARCHIVE_ROOT, f"{life.ARCHIVE_ROOT}/A", f"{life.ARCHIVE_ROOT}/a"):
                    info = tarfile.TarInfo(name)
                    if name == life.ARCHIVE_ROOT:
                        info.type = tarfile.DIRTYPE
                        info.mode = 0o755
                        bundle.addfile(info)
                    else:
                        data = b"x"
                        info.size = len(data)
                        info.mode = 0o644
                        bundle.addfile(info, io.BytesIO(data))
            with self.assertRaises(life.LifecycleError):
                life.validate_archive_members(archive)

    def test_archive_namespace_rejects_ambiguous_normalized_path(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "bad.tar.gz"
            with tarfile.open(archive, "w:gz") as bundle:
                root_info = tarfile.TarInfo(life.ARCHIVE_ROOT)
                root_info.type = tarfile.DIRTYPE
                root_info.mode = 0o755
                bundle.addfile(root_info)
                info = tarfile.TarInfo(f"{life.ARCHIVE_ROOT}//README.md")
                info.size = 1
                info.mode = 0o644
                bundle.addfile(info, io.BytesIO(b"x"))
            with self.assertRaises(life.LifecycleError):
                life.validate_archive_members(archive)

    def test_archive_namespace_rejects_disallowed_member_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "file-mode.tar.gz"
            with tarfile.open(archive, "w:gz") as bundle:
                root_info = tarfile.TarInfo(life.ARCHIVE_ROOT)
                root_info.type = tarfile.DIRTYPE
                root_info.mode = 0o755
                bundle.addfile(root_info)
                file_info = tarfile.TarInfo(f"{life.ARCHIVE_ROOT}/README.md")
                file_info.size = 1
                file_info.mode = 0o600
                bundle.addfile(file_info, io.BytesIO(b"x"))
            with self.assertRaises(life.LifecycleError):
                life.validate_archive_members(archive)

        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "dir-mode.tar.gz"
            with tarfile.open(archive, "w:gz") as bundle:
                root_info = tarfile.TarInfo(life.ARCHIVE_ROOT)
                root_info.type = tarfile.DIRTYPE
                root_info.mode = 0o700
                bundle.addfile(root_info)
                file_info = tarfile.TarInfo(f"{life.ARCHIVE_ROOT}/README.md")
                file_info.size = 1
                file_info.mode = 0o644
                bundle.addfile(file_info, io.BytesIO(b"x"))
            with self.assertRaises(life.LifecycleError):
                life.validate_archive_members(archive)

    def test_source_does_not_bind_qualification_interpreter(self):
        checked = [ROOT / "SOP-GDC-001", ROOT / "bin" / "SOP-GDC-001", ROOT / "python" / "platform_runtime.py", ROOT / "scripts" / "build_bundle.py", ROOT / "lifecycle" / "lifecycle.py", ROOT / "README.md"]
        for path in checked:
            self.assertNotIn("/opt/anaconda3", path.read_text(encoding="utf-8"), str(path))


if __name__ == "__main__":
    unittest.main()
