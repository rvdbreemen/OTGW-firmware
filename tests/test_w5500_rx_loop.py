#!/usr/bin/env python3
"""ADR-402: one wrong frame length may not stop reception on the cable for good.

The real source of the ESP-IDF W5500 driver runs here against a simulated chip (tests/fixtures/w5500_driver/chip.c). Per
case 6 frames wait with one fault in them, and 400 good frames come after that.

  - upstream_9bb7aa84fe.c is the driver inside the libesp_eth.a of our core. It must go wrong: that keeps the test honest.
  - src/OTGW-firmware/esp_eth_mac_w5500.c is our copy: release/v5.5 of ESP-IDF plus the marked lines of ADR-402. It must go
    on in every case.

What this does not prove: how the real chip behaves after a read pointer that went too far, sending (the copy also checks
the reset bit of the chip before it sends), and whether the linker takes our object. The first two need a board with a
cable, the last one scripts/check_w5500_override.py on a build.
Run: python tests/test_w5500_rx_loop.py
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tests"))
import hostcc  # noqa: E402

FIX = REPO / "tests" / "fixtures" / "w5500_driver"
COPY = REPO / "src" / "OTGW-firmware" / "esp_eth_mac_w5500.c"
HEADER = COPY.with_name("w5500.h")
PREBUILT = FIX / "upstream_9bb7aa84fe.c"

SHA_PREBUILT = "cf2a70dce2ad71c4095003636f3c27c8e9e6786cd325e582de95214e73a6cbb8"    # tags v5.5.2, v5.5.3 and v5.5.4 have the same file
SHA_RELEASE = "11e69c0ded1444c85a508b7c7f06702e04a1103b4fb9743995c4d1d1b75121ee"     # tag v5.5.6
SHA_HEADER = "467d6a83fb561e0d41915ac7e96ecf54577e593917d4a7ec30b340059b53c860"      # w5500.h, the same in both
PATCH_RE = re.compile(r" *// OTGW-PATCH-BEGIN[^\n]*\n.*? *// OTGW-PATCH-END\n", re.S)
IDF_HEADERS = """esp_eth_mac_spi.h driver/gpio.h esp_private/gpio.h soc/io_mux_reg.h driver/spi_master.h esp_attr.h
esp_log.h esp_check.h esp_timer.h esp_system.h esp_intr_alloc.h esp_heap_caps.h esp_cpu.h freertos/FreeRTOS.h
freertos/task.h freertos/semphr.h sdkconfig.h esp_idf_version.h""".split()
if os.name == "nt":
    IDF_HEADERS.append("sys/cdefs.h")   # on Linux the C library has its own, and a stand-in breaks stdio.h

RESET = "chip reset between frame 2 and 3"
ONES = "only ones on the bus from frame 3"


def text(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def run_driver(source, idf="5,5,1"):
    """Compile the driver text with the simulated chip; returns {case: (result, good, wrong, later)}."""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        for name in IDF_HEADERS:
            p = t / "inc" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('#include "host_stub.h"\n', encoding="utf-8")
        stub = text(FIX / "host_stub.h")
        assert stub.count("ESP_IDF_VERSION_VAL(5,5,1)") == 1
        (t / "host_stub.h").write_text(stub.replace("ESP_IDF_VERSION_VAL(5,5,1)", "ESP_IDF_VERSION_VAL(%s)" % idf), encoding="utf-8")
        (t / "chip.c").write_text(text(FIX / "chip.c"), encoding="utf-8")
        (t / "w5500.h").write_text(text(HEADER), encoding="utf-8")
        (t / "driver.c").write_text(source, encoding="utf-8")
        # one file: "g++ -x c" takes only the first file as C, and the driver is not valid C++
        (t / "all.c").write_text('#include "chip.c"\n#define malloc hostMalloc\n#include "driver.c"\n', encoding="utf-8")
        exe = hostcc.compile_cpp(t / "all.c", t / "all", gcc_flags=("-x", "c", "-O1", "-w"), cl_flags=("/O1", "/W0"),
                                 std="c11", includes=(t / "inc", t))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60, check=True).stdout
    rows = [line.split("|") for line in out.splitlines()]
    return {r[0]: (r[1], int(r[2]), int(r[3]), int(r[4])) for r in rows}


def lengths(rows):
    return {k: v for k, v in rows.items() if "header" in k}


def count(rows, result):
    return sum(1 for v in rows.values() if v[0] == result)


class Source(unittest.TestCase):
    def test_fixtures_are_upstream(self):
        self.assertEqual(sha(text(PREBUILT)), SHA_PREBUILT)
        self.assertEqual(sha(text(HEADER)), SHA_HEADER)

    def test_one_copy_in_the_repository(self):
        for name in (COPY.name, HEADER.name):
            found = [p.relative_to(REPO).as_posix() for d in ("src", "tests", "include") for p in sorted((REPO / d).rglob(name))]
            self.assertEqual(found, ["src/OTGW-firmware/" + name])

    def test_the_licence_stays(self):
        for path in (COPY, HEADER):
            head = text(path)[:400]
            self.assertIn("SPDX-License-Identifier: Apache-2.0", head)
            self.assertIn("Espressif Systems (Shanghai) CO LTD", head)

    def test_copy_differs_only_in_the_marked_lines(self):
        s = text(COPY)
        self.assertEqual(len(PATCH_RE.findall(s)), 2)
        self.assertEqual(sha(PATCH_RE.sub("", s)), SHA_RELEASE)

    def test_copy_stops_the_build_on_another_core(self):
        self.assertRegex(text(COPY), r"#if ESP_IDF_VERSION != ESP_IDF_VERSION_VAL\(5, 5, 1\)\n#error ")

    def test_another_idf_version_does_not_compile(self):
        if hostcc.choose() is None:
            self.skipTest("no host C++ compiler")
        with self.assertRaises((AssertionError, subprocess.CalledProcessError)) as cm:
            run_driver(text(COPY), idf="5,5,2")
        if isinstance(cm.exception, AssertionError):     # MSVC; g++ writes its messages to stderr
            self.assertIn("The core has another ESP-IDF", str(cm.exception))

    def test_core_still_has_the_driver_without_the_repair(self):
        roots = [Path(r) for r in (os.environ.get("PLATFORMIO_CORE_DIR"), "D:/DevData/platformio") if r]
        roots.append(Path.home() / ".platformio")
        for r in roots:
            lib = r / "packages" / "framework-arduinoespressif32-libs" / "esp32s3" / "lib" / "libesp_eth.a"
            if lib.is_file():
                break
        else:
            self.skipTest("the prebuilt libraries are not on this machine")
        self.assertNotIn(b"RX buffer corruption", lib.read_bytes(),
                         "the core has the length check now: is our copy still needed? (ADR-402)")


class Reception(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        copy = text(COPY)
        hostcc.choose()
        with ThreadPoolExecutor(3) as pool:
            cls.prebuilt, cls.copy, cls.release = pool.map(run_driver, (text(PREBUILT), copy, PATCH_RE.sub("", copy)))

    def test_all_cases_ran(self):
        for rows in (self.prebuilt, self.copy, self.release):
            self.assertEqual(len(rows), 32)
            self.assertEqual(len(lengths(rows)), 28)
            self.assertEqual(rows["no fault"], ("receives", 406, 0, 400))

    def test_prebuilt_driver_goes_wrong(self):
        rows = lengths(self.prebuilt)
        self.assertEqual((count(rows, "loop"), count(rows, "stuck"), count(rows, "receives")), (19, 2, 7), rows)
        self.assertEqual(self.prebuilt[RESET][0], "loop")

    def test_copy_goes_on_after_every_wrong_length(self):
        for name, row in lengths(self.copy).items():
            with self.subTest(name):
                self.assertEqual((row[0], row[3]), ("receives", 400))
                self.assertLessEqual(row[2], 1, "more than one wrong frame went to the network stack")

    def test_copy_goes_on_after_a_chip_reset(self):
        self.assertEqual(self.copy[RESET][0], "receives")
        self.assertEqual(self.copy[RESET][3], 400)

    def test_release_without_our_line_loops_after_a_chip_reset(self):
        self.assertEqual(self.release[RESET][0], "loop", "is the line of ADR-402 still needed?")
        self.assertEqual(count(lengths(self.release), "receives"), 28)

    def test_copy_does_not_loop_on_a_dead_bus(self):
        self.assertEqual(self.copy[ONES][0], "stuck")       # nothing can arrive; the task sleeps between two tries

    def test_copy_goes_on_after_a_moment_without_memory(self):
        self.assertEqual(self.copy["no memory for frame 3"][0], "receives")


if __name__ == "__main__":
    unittest.main(verbosity=2)
