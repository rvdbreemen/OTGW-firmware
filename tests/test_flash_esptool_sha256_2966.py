"""TASK-2966: the flash tools check the SHA-256 of the esptool archive they download, and flash_otgw.bat downloads it without PowerShell.

The code under test is REAL: the SHA-256 check region of flash_otgw.bat (from 'Checking the SHA-256' to 'Extracting esptool') runs in a
cmd harness, and the verify function of flash_otgw.sh runs in bash. A small fixture zip stands in for the 30-60 MB esptool archive;
the real assets are an opt-in local run (see below).

The pins are trust on first use: GitHub publishes no digest for the esptool v4.8.1 assets (API digest null, no checksum in the release
body, no .sha256 asset), so the pinned values are the hashes of the assets downloaded over HTTPS on 2026-12-04. A pin catches a later swap
or tampering of the asset, not a bad original. OTGW-field-data/_comms/esptool_v4.8.1_sha256.txt lists URLs, sizes and hashes.

Opt-in against the real assets (not needed in CI): OTGW_ESPTOOL_ASSET_DIR=<dir with esptool-v4.8.1-*.zip> python tests/test_flash_esptool_sha256_2966.py
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gitbash import find_bash  # noqa: E402

BAT = (REPO / "flash_otgw.bat").read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
SH = (REPO / "flash_otgw.sh").read_text(encoding="utf-8", errors="replace")
BASH = find_bash()
ASSET_DIR = os.environ.get("OTGW_ESPTOOL_ASSET_DIR")
PLATFORMS = ("linux-amd64", "linux-arm64", "linux-arm32", "macos")


def make_zip(path: Path) -> str:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("esptool-win64/esptool.exe", b"MZ fake esptool for the SHA-256 check")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def flip_one_byte(path: Path):
    b = bytearray(path.read_bytes())
    b[len(b) // 2] ^= 0x01
    path.write_bytes(bytes(b))


class BatNoPowerShellForEsptool(unittest.TestCase):
    def test_the_esptool_step_uses_curl_certutil_and_tar_from_system32_and_no_powershell(self):
        start = BAT.index("REM ---- Step 1: ensure esptool is present")
        end = BAT.index("echo [OK] esptool installed")
        step = BAT[start:end]
        code = "\n".join(l for l in step.split("\n") if not l.lstrip().lower().startswith("rem"))
        self.assertNotIn("powershell", code.lower())
        self.assertNotIn("Invoke-WebRequest", code)
        for tool in ("curl.exe", "certutil.exe", "tar.exe"):
            self.assertIn("%SYS%\\" + tool, step)
        self.assertIn('set "SYS=%SystemRoot%\\System32"', BAT)

    def test_every_remaining_powershell_call_has_a_written_reason(self):
        lines = BAT.split("\n")
        calls = [i for i, l in enumerate(lines) if re.search(r"\bpowershell\b", l, re.I) and not l.lstrip().lower().startswith(("rem", "::"))]
        self.assertGreaterEqual(len(calls), 3)
        for i in calls:
            window = "\n".join(lines[max(0, i - 6):i + 1])
            self.assertIn("TASK-2966", window, "powershell call at line %d has no TASK-2966 reason comment: %s" % (i + 1, lines[i][:80]))

    def test_the_pin_is_stated_as_trust_on_first_use(self):
        self.assertRegex(BAT, r"(?i)trust on first use")
        self.assertNotRegex(BAT, r"(?i)verified against upstream")


@unittest.skipUnless(os.name == "nt", "cmd harness")
class BatSha256Check(unittest.TestCase):
    def run_check(self, mutate=None):
        start = BAT.index("    echo [INFO] Checking the SHA-256")
        end = BAT.index("    echo [INFO] Extracting esptool...")
        region = BAT[start:end]
        with tempfile.TemporaryDirectory(prefix="esptoolsha-") as d:
            zpath = Path(d) / "esptool.zip"
            good = make_zip(zpath)
            if mutate:
                mutate(zpath)
            head = ["@echo off", "setlocal enabledelayedexpansion", 'set "SYS=%SystemRoot%\\System32"',
                    'set "ZIP_FILE=%s"' % zpath, 'set "ESPTOOL_SHA256=%s"' % good]
            tail = ["echo HARNESS-CONTINUED", "exit /b 0", ":otgw_fail1", "echo HARNESS-FAIL", "exit /b 1"]
            bat = Path(d) / "harness.bat"
            bat.write_bytes(("\n".join(head) + "\n" + region + "\n" + "\n".join(tail) + "\n").replace("\n", "\r\n").encode("utf-8"))
            r = subprocess.run(["cmd", "/c", str(bat)], capture_output=True, text=True, timeout=60)
            return r.returncode, r.stdout + r.stderr, zpath.exists(), good

    def test_the_right_archive_passes(self):
        rc, out, still, good = self.run_check()
        self.assertEqual(rc, 0, out)
        self.assertIn("HARNESS-CONTINUED", out)
        self.assertTrue(still, out)

    def test_one_flipped_byte_is_refused_names_the_mismatch_and_deletes_the_file(self):
        rc, out, still, good = self.run_check(flip_one_byte)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("HARNESS-FAIL", out)
        self.assertNotIn("HARNESS-CONTINUED", out)
        self.assertRegex(out, r"(?i)mismatch")
        self.assertIn(good, out.lower())
        self.assertFalse(still, "the mismatching archive must be deleted: " + out)

    def test_the_pinned_win64_hash_has_the_shape_of_a_sha256(self):
        self.assertRegex(BAT, r'set "ESPTOOL_SHA256=[0-9a-f]{64}"')

    @unittest.skipUnless(ASSET_DIR and (Path(ASSET_DIR or ".") / "esptool-v4.8.1-win64.zip").exists(), "opt-in: OTGW_ESPTOOL_ASSET_DIR with the real win64 zip")
    def test_the_real_win64_asset_matches_the_pin(self):
        real = hashlib.sha256((Path(ASSET_DIR) / "esptool-v4.8.1-win64.zip").read_bytes()).hexdigest()
        self.assertEqual(re.search(r'set "ESPTOOL_SHA256=([0-9a-f]{64})"', BAT).group(1), real)


FUNCS = None
if SH:
    m = re.search(r"(?ms)^esptool_pinned_sha256\(\) \{.*?^\}\n.*?^verify_esptool_sha256\(\) \{.*?^\}\n", SH)
    FUNCS = m.group(0) if m else None


@unittest.skipUnless(BASH, "bash not found")
class ShSha256Check(unittest.TestCase):
    def bash(self, script, cwd):
        pre = 'err(){ echo "[ERROR] $*" >&2; }\nok(){ echo "[OK] $*"; }\ninfo(){ echo "[INFO] $*"; }\n'
        r = subprocess.run([str(BASH), "-c", pre + FUNCS + "\n" + script], cwd=cwd, capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def test_the_verify_functions_exist_in_the_real_script(self):
        self.assertIsNotNone(FUNCS, "esptool_pinned_sha256 / verify_esptool_sha256 not found in flash_otgw.sh")

    def test_the_right_archive_passes_and_stays(self):
        self.assertIsNotNone(FUNCS)
        with tempfile.TemporaryDirectory() as d:
            z = Path(d) / "a.zip"
            good = make_zip(z)
            rc, out = self.bash('verify_esptool_sha256 a.zip %s' % good, d)
            self.assertEqual(rc, 0, out)
            self.assertTrue(z.exists())

    def test_one_flipped_byte_is_refused_names_the_mismatch_and_deletes_the_file(self):
        self.assertIsNotNone(FUNCS)
        with tempfile.TemporaryDirectory() as d:
            z = Path(d) / "a.zip"
            good = make_zip(z)
            flip_one_byte(z)
            rc, out = self.bash('verify_esptool_sha256 a.zip %s' % good, d)
            self.assertNotEqual(rc, 0, out)
            self.assertRegex(out, r"(?i)mismatch")
            self.assertIn(good, out)
            self.assertFalse(z.exists(), out)

    def test_every_platform_has_a_64_hex_pin_and_an_unknown_one_has_none(self):
        self.assertIsNotNone(FUNCS)
        with tempfile.TemporaryDirectory() as d:
            for p in PLATFORMS:
                rc, out = self.bash("esptool_pinned_sha256 %s" % p, d)
                self.assertEqual(rc, 0, out)
                self.assertRegex(out.strip(), r"^[0-9a-f]{64}$", p)
            rc, out = self.bash("esptool_pinned_sha256 plan9", d)
            self.assertNotEqual(rc, 0)

    def test_ensure_esptool_verifies_before_it_extracts(self):
        body = SH[SH.index("ensure_esptool() {"):SH.index("\nensure_esptool\n")]
        self.assertIn("verify_esptool_sha256", body)
        self.assertLess(body.index("verify_esptool_sha256"), body.index("unzip -q"))
        self.assertRegex(SH, r"(?i)trust on first use")

    @unittest.skipUnless(ASSET_DIR and BASH, "opt-in: OTGW_ESPTOOL_ASSET_DIR with the real zips")
    def test_the_real_assets_match_the_pins(self):
        found = 0
        with tempfile.TemporaryDirectory() as d:
            for p in PLATFORMS:
                f = Path(ASSET_DIR) / ("esptool-v4.8.1-%s.zip" % p)
                if not f.exists():
                    continue
                found += 1
                rc, out = self.bash("esptool_pinned_sha256 %s" % p, d)
                self.assertEqual(out.strip(), hashlib.sha256(f.read_bytes()).hexdigest(), p)
        self.assertGreater(found, 0)


if __name__ == "__main__":
    unittest.main()
