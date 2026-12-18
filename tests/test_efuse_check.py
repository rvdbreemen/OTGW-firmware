#!/usr/bin/env python3
"""TASK-3529 AC#1 tooling: scripts/efuse_check.py compares an `espefuse summary` with /api/v2/device/info.

The summaries in tests/fixtures/efuse/ are real esptool v5.1.0 output, made with virtual eFuses (no hardware, all
other fields zero), for example:
    espefuse --chip esp32s3 --virt --path-efuse-file x.bin --do-not-confirm burn-efuse FLASH_CAP 2 FLASH_VENDOR 1 \
        PSRAM_CAP 2 PSRAM_VENDOR 1
    espefuse --chip esp32s3 --virt --path-efuse-file x.bin summary
esptool's own decode in those files agrees with module_kind.h: PSRAM_CAP 0b01 = 8M, 0b10 = 2M, 0b11 = 16M,
FLASH_CAP 0b010 = 4M, PSRAM_VENDOR 0b10 = AP_1v8.
The device/info side is a dict built in the test: the script is checked, not the firmware (the bench run is).
Run: python tests/test_efuse_check.py
"""
import importlib.util
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
FIX = TESTS / "fixtures" / "efuse"

spec = importlib.util.spec_from_file_location("efuse_check", REPO / "scripts" / "efuse_check.py")
efuse_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(efuse_check)

# fixture -> raw codes as device/info reports them (pkg, flash_cap, flash_vendor, psram_cap incl. bit 2, psram_vendor)
EXPECTED = {
    "fh4r2": (0, 2, 1, 2, 1),
    "s3r8": (0, 0, 0, 1, 1),
    "s3r16v": (0, 0, 0, 3, 2),
    "cap3": (0, 0, 0, 4, 1),     # PSRAM_CAP_3 alone: combined code 4 (4 MB)
}
KEYS = ("efuse_pkg", "efuse_flash_cap", "efuse_flash_vendor", "efuse_psram_cap", "efuse_psram_vendor")


def info_for(codes, **extra):
    d = dict(zip(KEYS, codes))
    d.update(chip_model="ESP32-S3FH4R2", module_kind="flash-psram")
    d.update(extra)
    return {"device": d}


class EfuseCheck(unittest.TestCase):
    def summary(self, name):
        return (FIX / f"espefuse-virt-{name}.txt").read_text(encoding="utf-8")

    def test_parses_real_espefuse_output(self):
        for name, codes in EXPECTED.items():
            with self.subTest(name):
                fields = efuse_check.parse_summary(self.summary(name))
                self.assertEqual(set(fields), set(efuse_check.FIELDS))
                self.assertEqual(tuple(efuse_check.expected_codes(fields).values()), codes)

    def test_match_exits_zero_and_prints_ledger_line(self):
        rc, lines = efuse_check.check(self.summary("fh4r2"), info_for(EXPECTED["fh4r2"])["device"], "lolin")
        self.assertEqual(rc, 0, "\n".join(lines))
        self.assertTrue(any(l.startswith("ledger: bench | lolin:") and "match" in l for l in lines))

    def test_mismatch_is_reported(self):
        wrong = list(EXPECTED["s3r8"])
        wrong[3] = 2                      # firmware read 2 MB where espefuse says 8 MB
        rc, lines = efuse_check.check(self.summary("s3r8"), info_for(wrong)["device"], "n8r8")
        self.assertEqual(rc, 1)
        self.assertTrue(any(l.startswith("FAIL efuse_psram_cap") for l in lines), "\n".join(lines))

    def test_firmware_without_efuse_fields_fails(self):
        rc, _ = efuse_check.check(self.summary("fh4r2"), {"chip_model": "ESP32-S3"}, "old")
        self.assertEqual(rc, 1)

    def test_truncated_summary_is_unusable(self):
        rc, lines = efuse_check.check("espefuse v5.1.0\n", info_for(EXPECTED["fh4r2"])["device"], "x")
        self.assertEqual(rc, 2, "\n".join(lines))

    def test_cli_with_saved_info(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "info.json"
            p.write_text(json.dumps(info_for(EXPECTED["s3r16v"], module_kind="psram", chip_model="ESP32-S3R16V")))
            rc = efuse_check.main(["--summary", str(FIX / "espefuse-virt-s3r16v.txt"), "--info", str(p), "--unit", "v"])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
