"""Every copy of the partition layout equals partitions_otgw_esp32.csv (ADR-298, TASK-2980).

The CSV is the table the firmware is built with. build.py, the USB flash tools, the bench scripts and the update page
carry the same numbers; one of them stale writes an image at an offset the unit does not use. The check reads the CSV
and compares every mirror, so a change of the table fails here until all of them moved.
"""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def read(rel):
    return (REPO / rel).read_text(encoding="utf-8", errors="replace")


def table():
    rows = {}
    for line in read("partitions_otgw_esp32.csv").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        p = [x.strip() for x in line.split(",")]
        rows[p[0]] = (int(p[3], 16), int(p[4], 16))
    return rows


T = table()
APP0_OFF, APP0_SIZE = T["app0"]
FS_OFF, FS_SIZE = T["spiffs"]


class Mirrors(unittest.TestCase):
    def test_the_csv_is_one_contiguous_4mb_table(self):
        self.assertEqual(T["safeboot"][0] + T["safeboot"][1], APP0_OFF)
        self.assertEqual(APP0_OFF + APP0_SIZE, FS_OFF)
        self.assertEqual(FS_OFF + FS_SIZE, T["coredump"][0])
        self.assertEqual(T["coredump"][0] + T["coredump"][1], 0x400000)
        self.assertEqual(APP0_OFF % 0x10000, 0, "app offsets are 64K aligned")

    def test_build_py(self):
        b = read("build.py")
        self.assertIn('"firmware_offset": "0x%X"' % APP0_OFF, b)
        self.assertIn('"fs_offset": "0x%X"' % FS_OFF, b)
        self.assertIn('"fs_size": %d,' % FS_SIZE, b)
        self.assertIn('"app_size": %d,' % APP0_SIZE, b)

    def test_flash_otgw_bat_and_sh(self):
        for name in ("flash_otgw.bat", "flash_otgw.sh"):
            t = read(name)
            self.assertRegex(t, r'APP_OFFSET="?0x%X' % APP0_OFF, name)
            self.assertRegex(t, r'FS_OFFSET="?0x%X' % FS_OFF, name)
            self.assertRegex(t, r'TOOL_APP0_SIZE="?0x%X"' % APP0_SIZE, name)
            self.assertNotRegex(t, r"0x%X\b" % 0x330000, name + ": the offset of the previous table is left behind")
            self.assertNotRegex(t, r'FS_OFFSET="?0x340000', name + ": the file-system offset of the 2304K table is left behind")

    def test_flash_esp(self):
        t = read("flash_esp.py")
        self.assertIn('"firmware_address": "0x%X"' % APP0_OFF, t)
        self.assertIn('"filesystem_address": "0x%X"' % FS_OFF, t)
        self.assertIn('_read_fs_offset_from_csv(default="0x%X")' % FS_OFF, t)

    def test_bench_scripts(self):
        self.assertIn('("0x%X", "littlefs.bin")' % FS_OFF, read("scripts/otgw-test.py"))
        self.assertIn("0x%X" % FS_OFF, read("scripts/device-verify.sh"))

    def test_update_page(self):
        m = re.search(r"var APP_MAX = (0x[0-9A-F]+), FS_SIZE = (0x[0-9A-F]+)", read("src/OTGW-firmware/webui/update.html"))
        self.assertIsNotNone(m)
        self.assertEqual((int(m.group(1), 16), int(m.group(2), 16)), (APP0_SIZE, FS_SIZE))

    def test_the_firmware_expects_the_layout_the_csv_describes(self):
        h = read("src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h")
        name = {0x230000: "safeboot", 0x240000: "safeboot2", 0x250000: "safeboot3"}[APP0_SIZE]
        self.assertIn('#define OTGW_PARTITION_LAYOUT "%s"' % name, h)
        self.assertIn("app0Size == 0x%Xu) return \"%s\"" % (APP0_SIZE, name), h)

    def test_the_update_orchestrator_test_uses_the_partition_size(self):
        t = read("tests/webui/update-orchestrator.test.mjs")
        self.assertIn("size=%d" % FS_SIZE, t)
        self.assertIn("0x%X + 1" % APP0_SIZE, t)


if __name__ == "__main__":
    unittest.main()
