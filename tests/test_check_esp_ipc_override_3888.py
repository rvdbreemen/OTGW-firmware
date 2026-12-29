#!/usr/bin/env python3
"""TASK-3888: check_esp_ipc_override.py ignores .xt.prop/.xt.lit data in objdump -d.

The beta.944 ELF has .xt.prop and .xt.lit sections; objdump -d prints their bytes as code and made the
old script report a false FAIL ("no function loads ipc_task..."). The script now runs objdump on a temp
copy with those sections removed and leaves the original ELF and its SHA-256 untouched.

The archived beta.944 ELF is used when present (OTGW_BETA944_ELF or the sibling OTGW-field-data /
OTGW-build-archive). A copy with the creator's stack immediate changed from 0x500 to 0x400 (prebuilt
esp_ipc.c.obj) must still fail.
Run: python tests/test_check_esp_ipc_override_3888.py
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_esp_ipc_override.py"
ELF_NAME = "OTGW-firmware-esp32-combo-2.0.0-beta.944+10f66d4.elf"
PATCH_OFFSET = 0x000b5020 + (0x420b6fb9 - 0x42000020)   # .flash.text file offset of creator's movi a12, 0x500


def has_toolchain():
    roots = []
    if os.environ.get("PLATFORMIO_CORE_DIR"):
        roots.append(Path(os.environ["PLATFORMIO_CORE_DIR"]))
    roots += [Path("D:/DevData/platformio"), Path.home() / ".platformio"]
    return any((r / "packages" / "toolchain-xtensa-esp-elf" / "bin").is_dir() for r in roots)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class EspIpcOverrideScript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        env_elf = os.environ.get("OTGW_BETA944_ELF")
        field_elf = (REPO.parent / "OTGW-field-data" / "_builds" / "artifacts-944-10f66d44c" / ELF_NAME)
        archive = REPO.parent / "OTGW-build-archive" / "2.0.0-beta.944+10f66d4.zip"
        if env_elf and Path(env_elf).is_file():
            cls.elf = Path(env_elf)
        elif field_elf.is_file():
            cls.elf = field_elf
        elif archive.is_file():
            cls.elf = tmp / ELF_NAME
            with zipfile.ZipFile(archive) as z:
                cls.elf.write_bytes(z.read(ELF_NAME))
        else:
            cls.elf = None
        if cls.elf is None:
            cls.tmp.cleanup()
            raise unittest.SkipTest("beta.944 ELF not on this machine")
        if not has_toolchain():
            cls.tmp.cleanup()
            raise unittest.SkipTest("toolchain-xtensa-esp-elf not installed")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_beta944_passes_with_xt_data_sections_and_original_unchanged(self):
        before = sha256(self.elf)
        r = subprocess.run([sys.executable, str(SCRIPT), "--elf", str(self.elf)],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS: IPC tasks come from esp_ipc_stack.c with a 1280 B stack", r.stdout)
        self.assertIn("stack argument 1280 (0x500)", r.stdout)
        self.assertEqual(sha256(self.elf), before, "the script modified the input ELF")

    def test_prebuilt_ipc_stack_still_fails(self):
        data = bytearray(self.elf.read_bytes())
        self.assertEqual(data[PATCH_OFFSET:PATCH_OFFSET + 3], b"\xc2\xa5\x00",
                         "beta.944 creator instruction moved: update PATCH_OFFSET")
        data[PATCH_OFFSET:PATCH_OFFSET + 3] = b"\xc2\xa4\x00"   # movi a12, 0x500 -> 0x400
        prebuilt = Path(self.tmp.name) / "prebuilt.elf"
        prebuilt.write_bytes(data)
        r = subprocess.run([sys.executable, str(SCRIPT), "--elf", str(prebuilt)],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("IPC stack is 1024 B, want 1280 B", r.stdout)
        self.assertIn("prebuilt esp_ipc.c.obj linked", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
