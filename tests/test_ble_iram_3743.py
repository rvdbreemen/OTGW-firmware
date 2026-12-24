#!/usr/bin/env python3
"""TASK-3743, ADR-373: the BLE controller code goes to the heap on a board without PSRAM.

1. scripts/ble_iram_ld.py: the change in sections.ld, and a stop on every framework value that moved.
2. scripts/check_ble_iram.py: each rule goes red on a prepared bad image and green on a good one.
3. The real linker accepts the copy and puts the block last (needs the PlatformIO packages, no firmware build).
4. platformReleaseBleMemory(), cut from platform_esp32.h and compiled: only without PSRAM, once, a failure is kept.
5. NimBLEDevice::init() is called only behind psramFound().

Run: python tests/test_ble_iram_3743.py
"""
import os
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
import ble_iram_ld as gen  # noqa: E402
import check_ble_iram as chk  # noqa: E402
import hostcc  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
PLATFORM_H = REPO / "src/libraries/Platform/src/platform_esp32.h"
PIO = next((p for p in (Path(os.environ.get("PLATFORMIO_CORE_DIR", "D:/DevData/platformio")), Path.home() / ".platformio")
            if (p / "packages/framework-arduinoespressif32-libs/esp32s3").is_dir()), None)
LIBS = PIO / "packages/framework-arduinoespressif32-libs/esp32s3" if PIO else None

SMALL_LD = ("SECTIONS\n{\n  .iram0.text :\n  {\n" + gen.TEXT_START + gen.ANY_IRAM1 +
            "    *libx.a:(.text)\n  } > iram0_0_seg\n  .rest : { }\n}\n")


class Generator(unittest.TestCase):
    def test_block_is_last_in_iram_text(self):
        out = gen.patch(SMALL_LD)
        text = out[out.index(".iram0.text"):out.index(gen.SECTION_END)]
        self.assertNotIn(gen.ANY_IRAM1, out)
        self.assertLess(text.index("EXCLUDE_FILE(*libbtdm_app.a) .iram1"), text.index("*libx.a"))
        self.assertLess(text.index("*libx.a"), text.index("_otgw_btdm_iram_start"))
        self.assertTrue(text.rstrip().endswith("_otgw_btdm_iram_end = ABSOLUTE(.);"))
        self.assertIn("ASSERT(_otgw_btdm_iram_start >= _diram_i_start", out)

    def test_changed_script_stops(self):
        for bad in (SMALL_LD.replace(gen.ANY_IRAM1, ""), SMALL_LD.replace(".iram0.text", ".other"),
                    SMALL_LD + gen.ANY_IRAM1):
            with self.assertRaises(gen.LinkerScriptError):
                gen.patch(bad)

    def framework(self, tmp, version="1", memprot="", ld=SMALL_LD, lib=b"lib"):
        files = {"qio/sections.ld": ld.encode(), "ld/libbtdm_app.a": lib, "qio/include/sdkconfig.h": memprot.encode(),
                 "include/esp_common/include/esp_idf_version.h":
                 f"#define ESP_IDF_VERSION_MAJOR 5\n#define ESP_IDF_VERSION_MINOR 5\n#define ESP_IDF_VERSION_PATCH {version}\n".encode()}
        for name, data in files.items():
            p = Path(tmp) / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        return tmp

    def test_every_moved_value_stops(self):
        pins = mock.patch.multiple(gen, SECTIONS_SHA256=gen._sha(SMALL_LD.encode()), BTDM_SHA256=gen._sha(b"lib"))
        with tempfile.TemporaryDirectory() as t, pins:
            out = gen.generate(self.framework(t), "qio", Path(t) / "build")
            self.assertEqual(out.read_bytes().decode(), gen.patch(SMALL_LD))
            for word, bad in (("ESP-IDF", {"version": "2"}), ("libbtdm_app.a", {"lib": b"new"}),
                              ("sections.ld", {"ld": SMALL_LD + "\n"}),
                              ("MEMPROT", {"memprot": "#define CONFIG_ESP_SYSTEM_MEMPROT_FEATURE 1\n"})):
                with self.subTest(word), self.assertRaisesRegex(gen.LinkerScriptError, word):
                    gen.generate(self.framework(t, **bad), "qio", Path(t) / "build")

    def test_linkflags(self):
        flags = ["-T", "memory.ld", "-T", "sections.ld", "-u", "x"]
        self.assertEqual(gen.use_in_linkflags(flags, "C:/b/o.ld"), ["-T", "memory.ld", "-T", "C:/b/o.ld", "-u", "x"])
        for bad in (["-T", "memory.ld"], flags + flags):
            with self.assertRaises(gen.LinkerScriptError):
                gen.use_in_linkflags(bad, "o.ld")

    def test_build_uses_both_scripts(self):
        self.assertIn("  post:scripts/platformio_linker_script.py\n", (REPO / "platformio.ini").read_text(encoding="utf-8"))
        self.assertIn('"check_ble_iram.py"', (REPO / "build.py").read_text(encoding="utf-8"))

    @unittest.skipUnless(LIBS, "PlatformIO packages not present")
    def test_installed_framework_is_the_reviewed_one(self):
        self.assertIn("_otgw_btdm_iram_start", gen.patch(gen.check_framework(LIBS, "qio_qspi")))


def make_elf(sections, symbols):
    """sections: [(name, type, flags, addr, data)]; symbols: [(name, addr, size, type)] -> bytes of a small ELF32."""
    strtab = b"\0" + b"".join(n.encode() + b"\0" for n, *_ in symbols)
    symtab, at = b"\0" * 16, 1
    for n, addr, size, typ in symbols:
        symtab += struct.pack("<IIIBBH", at, addr, size, 0x10 | typ, 0, 0xFFF1)
        at += len(n) + 1
    allsec = [("", 0, 0, 0, b"", 0, 0)] + [(n, t, f, a, d, 0, 0) for n, t, f, a, d in sections]
    allsec += [(".symtab", 2, 0, 0, symtab, len(allsec) + 1, 16), (".strtab", 3, 0, 0, strtab, 0, 0)]
    names = b"".join(s[0].encode() + b"\0" for s in allsec) + b".shstrtab\0"
    allsec.append((".shstrtab", 3, 0, 0, names, 0, 0))
    body, heads, off, n_off = b"", b"", 52, 0
    for name, typ, flags, addr, data, link, ent in allsec:
        heads += struct.pack("<10I", n_off, typ, flags, addr, off, len(data), link, 0, 4, ent)
        body, off, n_off = body + data, off + len(data), n_off + len(name) + 1
    return (b"\x7fELF\x01\x01\x01" + b"\0" * 9 + struct.pack("<HHIIIIIHHHHHH", 2, 94, 1, 0, 0, off, 0, 52, 0, 0, 40,
            len(allsec), len(allsec) - 1) + body + heads)


BASE, BLK = 0x40378000, 0x40378100
BT, DRV, APP = r"D:/x/ld\libbtdm_app.a(arch.o)", r"D:/x/lib\libbt.a(bt.c.obj)", r"D:/x/lib\libpp.a(pp.o)"


class Checker(unittest.TestCase):
    def image(self, after=b"", block_lib=BT, extra_place="", cref=(("ble_fn", (BT, DRV)),), rodata=0x1234,
              start=BLK, diram=BASE, item="table", drop=None):
        text = b"\0" * (BLK - BASE) + b"\0" * 0x40 + after
        syms = [(chk.START, start, 0, 0), (chk.END, BLK + 0x40, 0, 0), (chk.DIRAM, diram, 0, 0),
                ("ble_fn", BLK, 0x20, 2), (item, 0x3C190000, 4, 1)]
        elf = make_elf([(".iram0.text", 1, 6, BASE, text), (".flash.rodata", 1, 2, 0x3C190000, struct.pack("<I", rodata))],
                       [s for s in syms if s[0] != drop])
        mp = ("Linker script and memory map\n\n"
              f" .iram1.1       0x{BASE:08x}      0x100 {APP}\n .iram1.5       0x{BLK:08x}       0x40 {block_lib}\n"
              f" .rodata.table\n                0x3c190000        0x4 {APP}\n{extra_place}\nCross Reference Table\n\nSymbol  File\n"
              + "".join(f"{n:<50}{fs[0]}\n" + "".join(" " * 50 + f + "\n" for f in fs[1:]) for n, fs in cref))
        return chk.check(chk.Elf(elf), mp)[0]

    def red(self, rule, **kw):
        bad = self.image(**kw)
        self.assertTrue(bad and all(b.startswith(f"rule {rule}") for b in bad), bad)

    def test_good_image(self):
        self.assertEqual(self.image(), [])

    def test_rule1_symbols_and_place(self):
        self.red(1, drop=chk.START)
        self.red(1, start=BLK + 0x40)
        self.red(1, diram=BLK + 4)

    def test_rule2_code_after_the_block(self):
        self.red(2, after=b"\0" * 8)

    def test_rule3_foreign_code_inside_or_ble_code_outside(self):
        self.red(3, block_lib=APP)
        self.red(3, extra_place=f" .iram1.9       0x{BASE + 0x80:08x}       0x10 {BT}\n")

    def test_rule4_reference_from_another_library(self):
        self.red(4, cref=(("ble_fn", (BT, DRV, APP)),))

    def test_rule5_shared_constant(self):
        p, target = BLK + 0x44, BLK + 0x10
        imm = (target - ((p + 3) & ~3)) // 4 & 0xFFFF
        bad = self.image(after=b"\0" * 4 + bytes((0x21, imm & 255, imm >> 8)) + b"\0")
        self.assertEqual([b for b in bad if b.startswith("rule 5")],
                         [f"rule 5: a possible l32r at 0x{p:08x} in .iram0.text reads 0x{target:08x}"])

    def test_rule6_stored_address(self):
        self.red(6, rodata=BLK + 0x10)
        with mock.patch.dict(chk.REVIEWED_ITEMS, {"a_table": "read, only a number"}):
            self.assertEqual(self.image(rodata=BLK + 0x10, item="a_table"), [])   # reviewed, by name
        self.assertNotEqual(self.image(rodata=BLK + 0x10, item="a_table"), [])

    @unittest.skipUnless(LIBS, "PlatformIO packages not present")
    def test_real_linker_puts_the_block_last(self):
        ld = next((PIO / "packages/toolchain-xtensa-esp-elf/bin").glob("xtensa-esp32s3-elf-ld*"))
        with tempfile.TemporaryDirectory() as t:
            script = gen.generate(LIBS, "qio_qspi", t)
            # The two libraries alone are small: move them up, as the other IRAM code does in the firmware.
            script.write_text(script.read_text().replace(gen.TEXT_START, gen.TEXT_START + "    . += 0x4000;\n"), newline="\n")
            subprocess.run([str(ld), "--unresolved-symbols=ignore-all", "--noinhibit-exec", "-e", "0", f"-L{LIBS / 'ld'}",
                            "-T", "memory.ld", "-T", str(script), f"-Map={t}/t.map", "--cref", "--whole-archive",
                            str(LIBS / "ld/libbtdm_app.a"), str(LIBS / "lib/libbt.a"), "-o", f"{t}/t.elf"],
                           capture_output=True, timeout=110, check=True)
            bad, block = chk.check(chk.Elf(Path(t, "t.elf").read_bytes()), Path(t, "t.map").read_text(errors="replace"))
        self.assertEqual(bad, [])
        self.assertGreater(block[1] - block[0], 16000)


class Firmware(unittest.TestCase):
    def test_ble_starts_only_with_psram(self):
        calls = 0
        for p in list(FW.glob("*.ino")) + list(FW.glob("*.cpp")) + list(FW.glob("*.h")):
            src = re.sub(r"//[^\n]*", "", p.read_text(encoding="utf-8"))
            for m in re.finditer(r"NimBLEDevice::init\(", src):
                calls += 1
                func = src[src.rfind("\n{", 0, m.start()):m.start()]
                # More reasons to stop may stand beside it, but only joined with ||: each one alone must stop the start.
                self.assertRegex(func, r"^\n\{\s*if \((?:!?\w+(?:\(\))? \|\| )*!bleActive\(\)(?: \|\| !?\w+(?:\(\))?)*\) return;", p.name)
        self.assertEqual(calls, 1)
        ble = (FW / "SATble.ino").read_text(encoding="utf-8")
        self.assertRegex(ble, r"bool bleActive\(\) \{\s*return settings\.sat\.bBleEnable && psramFound\(\);\s*\}")

    def test_release_comes_before_everything_that_can_start_ble(self):
        ino = (FW / "OTGW-firmware.ino").read_text(encoding="utf-8")
        setup = ino[ino.index("\nvoid setup()"):]
        self.assertLess(setup.index("platformReleaseBleMemory()"), setup.index("readSettings("))
        self.assertIn('extern "C" bool btInUse() { return platformHasPsram(); }', ino)

    def test_release_function(self):
        src = PLATFORM_H.read_text(encoding="utf-8")
        cut = src[src.index("struct PlatformBleRelease"):src.index("// True when the board has PSRAM (TASK-1665")]
        prog = """#include <cstdint>
#include <cstdio>
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_ERR_NOT_FOUND 0x105
#define ESP_ERR_NOT_SUPPORTED 0x106
#define MAP_IRAM_TO_DRAM(a) (a - 0x6F0000)
static uint32_t _otgw_btdm_iram_start = 0x40378100, _otgw_btdm_iram_end = 0x4037C3C8;
static bool psram; static int calls; static esp_err_t answer; static intptr_t a0, a1;
static bool psramFound() { return psram; }
static esp_err_t heap_caps_add_region(intptr_t s, intptr_t e) { calls++; a0 = s; a1 = e; return answer; }
""" + cut + """
static void show() { printf("%d %u %d\\n", calls, platformBleRelease().bytes, platformBleRelease().err); }
int main() {
  psram = true;  platformReleaseBleMemory(); show();
  psram = false; answer = ESP_ERR_NOT_FOUND; platformReleaseBleMemory(); show();
  answer = ESP_OK; platformReleaseBleMemory(); show();
  platformReleaseBleMemory(); show();
  printf("%lx %lx\\n", (unsigned long)a0, (unsigned long)a1);
}
"""
        with tempfile.TemporaryDirectory() as t:
            cpp, exe = Path(t, "r.cpp"), Path(t, "r.exe")
            cpp.write_text(prog, encoding="utf-8")
            if hostcc.compile_cpp(cpp, exe) is None:
                self.skipTest("no host C++ compiler")
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split("\n")
        self.assertEqual(out[:5], ["0 0 262", "1 0 261", f"2 {0x42C8} 0", f"2 {0x42C8} 0", "3fc88100 3fc8c3c8"])


class HeapIntegrityOnTelnet(unittest.TestCase):
    """ADR-373 asks for a heap integrity check during the bench run; telnet key M prints it, in a prerelease only."""

    def test_key_m_checks_the_internal_heap_before_the_map(self):
        s = (REPO / "src" / "OTGW-firmware" / "helperStuff.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.search(r"^void heapMapTick\(\) \{\n(.*?)^\}", s, re.M | re.S)
        self.assertIsNotNone(m)
        body = m.group(1)
        self.assertIn("heap_caps_check_integrity(MALLOC_CAP_INTERNAL, true)", body)
        self.assertLess(body.index("heap_caps_check_integrity"), body.index("heapMapDump("))


if __name__ == "__main__":
    unittest.main(verbosity=1)
