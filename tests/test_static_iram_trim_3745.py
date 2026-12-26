#!/usr/bin/env python3
"""TASK-3745, ADR-392: framework code that our boards do not need in internal memory leaves it.

1. scripts/iram_trim.py: takes the ring object out of the archive, and stops on every framework value that moved.
2. scripts/check_iram_trim.py: each rule goes red on a prepared bad image and is green on a good one.
3. The real linker with the real framework libraries: red without the change, green with it (no firmware build).

Run: python tests/test_static_iram_trim_3745.py
"""
import re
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
import check_iram_trim as chk  # noqa: E402
import iram_trim as trim  # noqa: E402
from check_ble_iram import Elf  # noqa: E402
from test_ble_iram_3743 import LIBS, PIO, make_elf  # noqa: E402


def ar(*members):
    out = b"!<arch>\n"
    for name, body in members:
        out += f"{name:<16}{0:<12}{0:<6}{0:<6}{100644:<8}{len(body):<10}`\n".encode() + body + b"\n" * (len(body) & 1)
    return out


class Extract(unittest.TestCase):
    def framework(self, tmp, lib, config=""):
        for name, data in {"lib/libesp_ringbuf.a": lib, "qio/include/sdkconfig.h": config.encode()}.items():
            p = Path(tmp) / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        return tmp

    def take(self, lib, config="", pin=None):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(trim, "RING_SHA256", pin or trim.hashlib.sha256(lib).hexdigest()):
            return trim.ring_object(self.framework(t, lib, config), "qio", Path(t) / "b").read_bytes()

    def test_object_comes_out_byte_for_byte(self):
        lib = ar(("/", b"symbols"), ("//", b"averylongname.c.obj/\n"), ("ringbuf.c.obj/", b"\x7fELF-ring"))
        self.assertEqual(self.take(lib), b"\x7fELF-ring")
        self.assertEqual([n for n, _ in trim.ar_members(ar(("//", b"averylongname.c.obj/\n"), ("/0", b"x")))], ["averylongname.c.obj"])

    def test_every_moved_value_stops(self):
        good = ar(("ringbuf.c.obj/", b"ring"))
        for word, kw in (("sha256", {"lib": good, "pin": "0" * 64}),
                         ("expected only", {"lib": ar(("ringbuf.c.obj/", b"ring"), ("more.c.obj/", b"m"))}),
                         ("expected only", {"lib": ar(("other.c.obj/", b"ring"))}),
                         ("not an ar", {"lib": b"text"}), ("damaged", {"lib": good[:-2]}),
                         ("CONFIG_UART_ISR_IN_IRAM", {"lib": good, "config": "#define CONFIG_UART_ISR_IN_IRAM 1\n"})):
            with self.subTest(word), self.assertRaisesRegex(trim.TrimError, word):
                self.take(**kw)
        with tempfile.TemporaryDirectory() as t, self.assertRaisesRegex(trim.TrimError, "not found"):
            trim.ring_object(t, "qio", t)

    def test_other_memory_type_or_library_stops(self):
        for word, kind in (("octal flash", "opi_opi"), ("not found", "qio_qspi")):
            with tempfile.TemporaryDirectory() as t, self.assertRaisesRegex(trim.TrimError, word):
                trim.driver_flags(t, kind)

    def test_build_uses_it_and_safeboot_does_not(self):
        self.assertIn("iram_trim.ring_object(", (REPO / "scripts/platformio_linker_script.py").read_text(encoding="utf-8"))
        self.assertIn("iram_trim.driver_flags(", (REPO / "scripts/platformio_linker_script.py").read_text(encoding="utf-8"))
        self.assertIn('"check_iram_trim.py"', (REPO / "build.py").read_text(encoding="utf-8"))
        self.assertNotRegex((REPO / "safeboot/platformio.ini").read_text(encoding="utf-8"), r"linker_script|iram_trim|defsym")


RING, UART = r"C:/b\otgw_ringbuf.c.obj", r"D:/x/lib\libesp_driver_uart.a(uart.c.obj)"


class Checker(unittest.TestCase):
    def image(self, at=0x42001000, iram=0, dram=0, users=(RING, UART), ring_file=RING, inner=0x42001020):
        elf = make_elf([(".iram0.text", 1, 6, 0x40374000, struct.pack("<II", 1, iram)),
                        (".dram0.data", 1, 3, 0x3FC90000, struct.pack("<I", dram)),
                        (".flash.text", 1, 6, 0x42001000, b"\0" * 64)], [("xRingbufferSend", at, 32, 2)])
        mp = ("Linker script and memory map\n\n" f" .text.xRingbufferSend\n                0x{at:08x}       0x20 {ring_file}\n"
              f" .text.prvReceiveGeneric\n                0x{inner:08x}       0x10 {RING}\n"
              "\nCross Reference Table\n\nSymbol  File\n"
              + f"{'xRingbufferSend':<50}{users[0]}\n" + "".join(" " * 50 + f + "\n" for f in users[1:]))
        return chk.check_ring(Elf(elf), mp)

    def red(self, rule, **kw):
        bad = self.image(**kw)
        self.assertTrue(bad and all(b.startswith(f"rule {rule}") for b in bad), bad)

    def test_good_image(self):
        self.assertEqual(self.image(), [])
        self.assertEqual(self.image(users=(RING, "C:/T/ccX.ltrans4.ltrans.o", "C:/b/HWCDC.cpp.o (symbol from plugin)")), [])

    def test_rule1_ring_in_internal_memory_or_from_the_archive(self):
        self.red(1, at=0x40374000)
        self.red(1, ring_file=r"D:/x/lib\libesp_ringbuf.a(ringbuf.c.obj)")
        self.red(1, inner=0x40374100)

    def test_rule2_caller_or_table_in_internal_memory(self):
        self.red(2, iram=0x42001000)
        self.red(2, dram=0x42001000)

    def test_rule3_new_user(self):
        self.red(3, users=(RING, r"C:/b\OTGW-firmware.ino.cpp.o (symbol from plugin)"))

    def test_rule4_interrupt_during_a_flash_write(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t, "a.ino")
            p.write_text("// ESP_INTR_FLAG_IRAM\nesp_intr_alloc(1, 0, f, 0, 0);\n", encoding="utf-8")
            self.assertEqual(chk.check_sources(t), [])
            p.write_text("esp_intr_alloc(1, ESP_INTR_FLAG_IRAM, f, 0, 0);\n", encoding="utf-8")
            self.assertEqual(len(chk.check_sources(t)), 1)
        self.assertEqual(chk.check_sources(REPO / "src"), [])


@unittest.skipUnless(LIBS, "PlatformIO packages not present")
class RealLinker(unittest.TestCase):
    ROOTS = ("xRingbufferCreate", "xRingbufferSend", "xRingbufferSendFromISR", "vRingbufferReturnItem")

    def link(self, tmp, flags):
        ld = next((PIO / "packages/toolchain-xtensa-esp-elf/bin").glob("xtensa-esp32s3-elf-ld*"))
        script = ble_iram_ld.generate(LIBS, "qio_qspi", tmp)
        # This link is small: move the code up, as the other IRAM code does in the firmware.
        script.write_text(script.read_text().replace(ble_iram_ld.TEXT_START, ble_iram_ld.TEXT_START + "    . += 0x8000;\n"), newline="\n")
        libs = [str(LIBS / "qio_qspi/libspi_flash.a"), str(LIBS / "lib/libhal.a"), str(LIBS / "lib/libesp_ringbuf.a")]
        run = subprocess.run([str(ld), "--unresolved-symbols=ignore-all", "--noinhibit-exec", "--gc-sections", "-e", "0", f"-L{LIBS / 'ld'}",
                        "-T", "memory.ld", "-T", str(script), f"-Map={tmp}/t.map", "--cref"]
                       + [x for r in self.ROOTS for x in ("-u", r)] + flags + ["--start-group", *libs, "--end-group", "-o", f"{tmp}/t.elf"],
                       capture_output=True, text=True, timeout=110)
        self.assertEqual(run.returncode, 0, run.stderr[-1500:])
        return Elf(Path(tmp, "t.elf").read_bytes()), Path(tmp, "t.map").read_text(errors="replace")

    def test_ring_goes_to_flash(self):
        with tempfile.TemporaryDirectory() as t:
            before = chk.check_ring(*self.link(t, []))
            self.assertTrue(any(b.startswith("rule 1: xRingbufferSend is at 0x403") for b in before), before)
            elf, text = self.link(t, [str(trim.ring_object(LIBS, "qio_qspi", t))])
            self.assertEqual(chk.check_ring(elf, text), [])

    def test_unused_flash_drivers_are_gone(self):
        with tempfile.TemporaryDirectory() as t:
            roots = ["-u", "esp_flash_init_main", "-u", "memspi_host_init_pointers", "-u", "esp_flash_registered_chips",
                     "-u", "spi_flash_init_chip_state", "--defsym=abort=0x40379000"]
            elf, text = self.link(t, roots)
            before = chk.check_drivers(elf, text)
            for obj in trim.DRIVER_OBJECTS:
                self.assertIn(f"rule 5: {obj} is in the image", before)
            size = {n: s for n, _t, _f, _a, s, _d in elf.sections}
            elf, text = self.link(t, roots + [f.removeprefix("-Wl,") for f in trim.driver_flags(LIBS, "qio_qspi")])
            self.assertEqual(chk.check_drivers(elf, text), [])
            after = {n: s for n, _t, _f, _a, s, _d in elf.sections}
            self.assertGreater(size[".iram0.text"] - after[".iram0.text"], 3500)
            self.assertGreater(size[".dram0.data"] - after[".dram0.data"], 600)

    def test_generic_is_the_next_entry_of_the_table_of_chips(self):
        """ADR-392: the octal chip gets the target of the entry behind it, so no other chip is asked in another order."""
        body = dict(trim.ar_members((LIBS / "qio_qspi/libspi_flash.a").read_bytes()))["spi_flash_chip_drivers.c.obj"]
        dump = next((PIO / "packages/toolchain-xtensa-esp-elf/bin").glob("xtensa-esp32s3-elf-objdump*"))
        with tempfile.TemporaryDirectory() as t:
            Path(t, "d.o").write_bytes(body)
            out = subprocess.run([str(dump), "-r", f"{t}/d.o"], capture_output=True, text=True, check=True).stdout
        chips = re.findall(r"R_XTENSA_32\s+(esp_flash_chip_\w+)", out)
        self.assertEqual(chips[-2:], ["esp_flash_chip_mxic_opi", "esp_flash_chip_generic"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
