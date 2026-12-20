"""TASK-3483 (ADR-352, register entry 675): the shipped 7-day curve advice of ADR-310 is gone from 2.0.0.

Red on the source that still has the advice (every check below finds a surface), green once it is removed.
What is checked, on the real source files:
  - the REST object advice_7d, the MQTT topics sat/curve_tune/advice_7d/* and the file /sat_advice7d.json are absent from the firmware;
  - the advice code, types and constants are absent (the ADR-352 grep list), so no advice RAM or flash is left;
  - the keep list of the filesystem update and both flash scripts no longer name /sat_advice7d.json;
  - the docs and skills that listed the surfaces no longer name them (release notes, ADRs, the register and the CHANGELOG are history and are
    not scanned);
  - the hourly curve_recommendation (TASK-1884, AC3 of TASK-3483) is a different feature and stays.
Run: python tests/test_sat_curve_advice_removed.py
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FW = ROOT / "src" / "OTGW-firmware"

# The grep list of ADR-352 / TASK-3483 AC1 and AC15.
PATTERN = re.compile(
    r"satAdvice|SatAdvice|advice_7d|sat_advice7d|advice_reset|SAT_CA_|advDays|advCoeff|_sat_adv|s_ct_adv|SAT_ADV_|SATADV|SAT_TUNE_ADVICE")

SCAN = [
    FW / "SATcontrol.ino",
    FW / "SATcurveTune.h",
    FW / "OTGW-ModUpdateServer-esp32.h",
    ROOT / "flash_otgw.bat",
    ROOT / "flash_otgw.sh",
    ROOT / "tests" / "test_fs_update_keep.py",
    ROOT / "tests" / "test_sat_curve_selftune.py",
    ROOT / "tests" / "webui" / "sat-tune-needs-loc-order-3179.test.mjs",
    ROOT / "docs" / "api" / "MQTT.md",
    ROOT / "docs" / "api" / "openapi.yaml",
    ROOT / "docs" / "api" / "README.md",
    ROOT / "docs" / "MANUAL.md",
    ROOT / "docs" / "manuals" / "en" / "ch09-api-reference.md",
    ROOT / "docs" / "manuals" / "nl" / "h09-api-referentie.md",
    ROOT / "docs" / "diagnostics" / "sat-event-list.md",
    ROOT / "docs" / "sat" / "sat-log-format.md",
    ROOT / ".claude" / "skills" / "dl-remote-telemetry" / "SKILL.md",
]


def hits(path):
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if PATTERN.search(line):
            out.append(f"{path.relative_to(ROOT).as_posix()}:{n}: {line.strip()[:110]}")
    return out


class AdviceRemoved(unittest.TestCase):
    def test_firmware_has_no_advice_surface(self):
        found = []
        for p in SCAN[:3]:
            found += hits(p)
        self.assertEqual(found, [], "advice surfaces left in the firmware:\n" + "\n".join(found[:12]))

    def test_keep_list_and_flash_scripts_do_not_name_the_file(self):
        found = []
        for p in (FW / "OTGW-ModUpdateServer-esp32.h", ROOT / "flash_otgw.bat", ROOT / "flash_otgw.sh", ROOT / "tests" / "test_fs_update_keep.py"):
            found += [h for h in hits(p) if "advice7d" in h]
        self.assertEqual(found, [], "\n".join(found))

    def test_tests_and_docs_do_not_name_the_advice(self):
        found = []
        for p in SCAN[3:]:
            if p.name in ("flash_otgw.bat", "flash_otgw.sh", "test_fs_update_keep.py"):
                continue
            found += hits(p)
        self.assertEqual(found, [], "advice named in tests/docs/skills:\n" + "\n".join(found[:15]))

    def test_old_advice_test_is_gone(self):
        self.assertFalse((ROOT / "tests" / "test_sat_curve_advice.py").exists())

    def test_hourly_curve_recommendation_stays(self):
        ino = (FW / "SATcontrol.ino").read_text(encoding="utf-8", errors="replace")
        js = (FW / "data" / "v2.js").read_text(encoding="utf-8", errors="replace")
        self.assertIn("curve_recommendation", ino)
        self.assertIn("sat_curve_rec_", js)


if __name__ == "__main__":
    unittest.main()
