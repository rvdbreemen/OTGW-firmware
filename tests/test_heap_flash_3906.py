#!/usr/bin/env python3
"""TASK-3906: the heap (malloc, free) runs from flash.

1. scripts/heap_flash_ld.py stops on another libheap.a or another linker script, and leaves no heap rule in internal memory.
2. scripts/check_heap_flash.py: each rule goes red on a prepared bad image and is green on a good one.
3. The real linker with the real libheap.a: red without the change, green with it (no firmware build).

Run: python tests/test_heap_flash_3906.py
"""
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "tests"))
import ble_iram_ld  # noqa: E402
import check_heap_flash as chk  # noqa: E402
import freertos_flash_ld  # noqa: E402
import heap_flash_ld as gen  # noqa: E402
from check_ble_iram import Elf  # noqa: E402
from test_ble_iram_3743 import LIBS, PIO, make_elf  # noqa: E402


@unittest.skipUnless(LIBS, "PlatformIO packages not present")
class Generator(unittest.TestCase):
    def setUp(self):
        self.text = ble_iram_ld.patch(ble_iram_ld.check_framework(LIBS, "qio_qspi"))

    def test_another_library_stops(self):
        with mock.patch.object(gen, "LIB_SHA256", "0" * 64), self.assertRaisesRegex(ble_iram_ld.LinkerScriptError, "libheap.a"):
            gen.patcher(LIBS)

    def test_another_linker_script_stops(self):
        line = gen.IRAM_LINE.search(self.text).group(0)
        for bad in (self.text.replace(line, "", 1), self.text.replace(ble_iram_ld.OTHER_IRAM1, ""),
                    self.text.replace(gen.FLASH_ANCHOR + ".literal.multi_heap_check", "", 1), gen.patch(self.text)):
            self.assertNotEqual(bad, self.text)
            with self.assertRaises(ble_iram_ld.LinkerScriptError):
                gen.patch(bad)

    def test_it_fits_with_the_change_of_freertos(self):
        both = gen.patch(freertos_flash_ld.patcher(LIBS, "qio_qspi")(self.text))
        iram = both[both.index("  .iram0.text :\n"):]
        iram = iram[:iram.index("  } > iram0_0_seg\n")]
        self.assertEqual([x for x in iram.splitlines(keepends=True) if gen.LIB in x], [gen.IRAM1])


class Checker(unittest.TestCase):
    def image(self, heap=0x42001000, word=0, owner="wifi_malloc", known=("wifi_malloc",), extra="OpenTherm::isReady", file="a.ltrans.o"):
        names = [("tlsf_malloc", heap, 32, 2), (owner, 0x40374000, 8, 2), (extra, 0x40374010, 8, 2)]
        elf = make_elf([(".iram0.text", 1, 6, 0x40374000, struct.pack("<I", word) + b"\0" * 60), (".flash.text", 1, 6, 0x42001000, b"\0" * 64)],
                       names)
        mp = ("Linker script and memory map\n\n"
              " .text.owner    0x40374000        0x8 D:/x/lib\\libesp_wifi.a(esp_adapter.c.obj)\n"
              f" .iram1.2       0x40374010        0x8 C:/t/{file}\n"
              f" .text.tlsf_malloc\n                0x{heap:08x}       0x20 D:/x/lib\\libheap.a(tlsf.c.obj)\n"
              "\nCross Reference Table\n\nSymbol  File\n")
        return chk.check(Elf(elf), mp, dict.fromkeys(known, "test"), {"OpenTherm::isReady": "test"})

    def red(self, rule, **kw):
        bad = self.image(**kw)
        self.assertTrue(bad and all(b.startswith(f"rule {rule}") for b in bad), bad)

    def test_good_image(self):
        self.assertEqual(self.image(), [])
        self.assertEqual(self.image(word=0x42001000), [])
        self.assertEqual(self.image(extra="_ZN9OpenTherm7isReadyEv$isra$0"), [])
        self.assertEqual(self.image(extra="esp_new", file="libesp_x.a(x.c.obj)"), [])          # a pinned library, not our own build

    def test_rule1_heap_code_in_internal_memory(self):
        self.red(1, heap=0x40374020)

    def test_rule2_a_new_caller_in_internal_memory(self):
        self.red(2, word=0x42001000, owner="another")

    def test_rule3_an_image_that_does_more_than_scan(self):
        for name in ("ble_gap_adv_start", "ble_gap_ext_adv_start$lto_priv$0", "_ZN17NimBLEAdvertising5startEmPK13NimBLEAddress",
                     "ble_gap_connect", "ble_gap_ext_connect$lto_priv$0", "ble_gap_periodic_adv_sync_create"):
            self.red(3, extra=name, file="libx.a(x.c.obj)")
        self.assertEqual(self.image(extra="ble_gap_disc", file="libx.a(x.c.obj)"), [])

    def test_rule4_a_new_function_of_our_own_in_internal_memory(self):
        self.red(4, extra="_ZL6newISRv")

    def test_names(self):
        for name, want in (("_ZN7OneWire5resetEv$isra$0", "OneWire::reset"), ("_ZL8slaveISRv$lto_priv$0", "slaveISR"),
                           ("_Z10IRQcounterv", "IRQcounter"), ("ipc_task$lto_priv$0", "ipc_task")):
            self.assertEqual(chk.plain(name), want)


@unittest.skipUnless(LIBS, "PlatformIO packages not present")
class RealLinker(unittest.TestCase):
    def link(self, tmp, more):
        ld = next((PIO / "packages/toolchain-xtensa-esp-elf/bin").glob("xtensa-esp32s3-elf-ld*"))
        script = ble_iram_ld.generate(LIBS, "qio_qspi", tmp, more)
        # This link is small: move the code up, as the other IRAM code does in the firmware.
        script.write_text(script.read_text().replace(ble_iram_ld.TEXT_START, ble_iram_ld.TEXT_START + "    . += 0x8000;\n"), newline="\n")
        run = subprocess.run([str(ld), "--unresolved-symbols=ignore-all", "--noinhibit-exec", "-e", "0", f"-L{LIBS / 'ld'}", "-T", "memory.ld",
                              "-T", str(script), f"-Map={tmp}/t.map", "--cref", "--whole-archive", str(LIBS / "lib" / gen.LIB),
                              "-o", f"{tmp}/t.elf"], capture_output=True, text=True, timeout=110)
        self.assertEqual(run.returncode, 0, run.stderr[-1500:])
        elf = Elf(Path(tmp, "t.elf").read_bytes())
        return chk.check(elf, Path(tmp, "t.map").read_text(errors="replace")), {n: s for n, _t, _f, _a, s, _d in elf.sections}[".iram0.text"]

    def test_red_without_the_change_and_green_with_it(self):
        with tempfile.TemporaryDirectory() as t:
            before, size = self.link(t, [])
            self.assertTrue(any("libheap.a(tlsf.c.obj) .text.tlsf_malloc is at 0x403" in b for b in before), before[:5])
            after, less = self.link(t, [gen.patcher(LIBS)])
            self.assertEqual(after, [])
            self.assertGreater(size - less, 6000)


if __name__ == "__main__":
    unittest.main()
