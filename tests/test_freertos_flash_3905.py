#!/usr/bin/env python3
"""TASK-3905: FreeRTOS functions that no interrupt uses run from flash.

1. MOVED in scripts/freertos_flash_ld.py is the list of ESP-IDF 5.5.1 (tests/fixtures/idf_5_5_1_freertos_linker.lf, an unchanged copy
   of components/freertos/linker.lf) for the settings of our framework.
2. scripts/freertos_flash_ld.py stops on every framework value that moved.
3. scripts/check_freertos_flash.py: each rule goes red on a prepared bad image and is green on a good one.
4. The real linker with the real libfreertos.a: red without the change, green with it (no firmware build).

Run: python tests/test_freertos_flash_3905.py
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
import check_freertos_flash as chk  # noqa: E402
import freertos_flash_ld as gen  # noqa: E402
from check_ble_iram import Elf  # noqa: E402
from test_ble_iram_3743 import LIBS, PIO, make_elf  # noqa: E402

LF = REPO / "tests/fixtures/idf_5_5_1_freertos_linker.lf"
NUMBERS = {"SOC_CPU_COPROC_NUM": 2, "IDF_TARGET_ARCH_XTENSA": 1}      # not in sdkconfig.h: the ESP32-S3 itself


def settings():
    text = (LIBS / "qio_qspi/include/sdkconfig.h").read_text(encoding="utf-8")
    out = {n: int(v) for n, v in re.findall(r"^#define CONFIG_(\w+) (\d+)$", text, re.M)}
    # The one setting that our framework does not have, and that this change replaces.
    return {**out, **NUMBERS, "FREERTOS_PLACE_FUNCTIONS_INTO_FLASH": 1}


def true(condition, conf):
    for part in condition.split("&&"):
        name, op, value = re.fullmatch(r"\s*(\w+)\s*(!=|=|>)\s*(\w+)\s*", part).groups()
        want, have = {"y": 1, "n": 0}.get(value) if value in "yn" else int(value), conf.get(name, 0)
        if not {"=": have == want, "!=": have != want, ">": have > want}[op]:
            return False
    return True


def flash_list(text, conf):
    """The functions that linker.lf places in flash with these settings: {object: {names}}."""
    out, open_ifs = {}, []
    for line in text.splitlines():
        line = line.split("#")[0].rstrip()
        if not line:
            continue
        depth, line = len(line) - len(line.lstrip()), line.strip()
        while open_ifs and depth <= open_ifs[-1][0]:
            open_ifs.pop()
        if re.match(r"(elif|else)\b", line):
            raise AssertionError(f"the reader of linker.lf does not know: {line}")
        m = re.fullmatch(r"if (.*):", line)
        if m:
            open_ifs.append((depth, true(m.group(1), conf)))
            continue
        m = re.fullmatch(r"(\w+):(\w+)\s+\(default\)", line)
        if m and all(ok for _d, ok in open_ifs):
            out.setdefault(m.group(1), set()).add(m.group(2))
    return out


class TheList(unittest.TestCase):
    @unittest.skipUnless(LIBS, "PlatformIO packages not present")
    def test_moved_is_the_list_of_esp_idf(self):
        self.assertEqual({k: set(v) for k, v in gen.MOVED.items()}, flash_list(LF.read_text(encoding="utf-8"), settings()))

    def test_nothing_for_an_interrupt_is_moved(self):
        names = {n for v in gen.MOVED.values() for n in v}
        self.assertEqual({n for n in names if "ISR" in n}, set())
        self.assertFalse(names & {"vTaskSwitchContext", "xTaskIncrementTick", "xTaskRemoveFromEventList", "xPortEnterCriticalTimeout",
                                  "vPortExitCritical", "xPortSysTickHandler", "uxListRemove", "vListInsertEnd"})


@unittest.skipUnless(LIBS, "PlatformIO packages not present")
class Generator(unittest.TestCase):
    def setUp(self):
        self.archive = (LIBS / "qio_qspi" / gen.LIB).read_bytes()
        self.text = ble_iram_ld.patch(ble_iram_ld.check_framework(LIBS, "qio_qspi"))

    def test_another_library_stops(self):
        with mock.patch.object(gen, "LIB_SHA256", "0" * 64), self.assertRaisesRegex(ble_iram_ld.LinkerScriptError, "libfreertos.a"):
            gen.patcher(LIBS, "qio_qspi")

    def test_another_linker_script_stops(self):
        line = next(x for x in self.text.splitlines(keepends=True) if "libfreertos.a:tasks." in x)
        for bad in (self.text.replace(line, "", 1), self.text.replace(gen.FLASH_ANCHOR, ""), gen.patch(self.text, self.archive)):
            with self.assertRaises(ble_iram_ld.LinkerScriptError):
                gen.patch(bad, self.archive)

    def test_every_section_has_one_place(self):
        out = gen.patch(self.text, self.archive)
        iram = out[out.index("  .iram0.text :\n"):]
        iram = iram[:iram.index("  } > iram0_0_seg\n")]
        for member, obj in gen.ar_members(self.archive):
            name = member.split(".")[0]
            rule = re.findall(rf"\*libfreertos\.a:{name}\.\*\((.*)\)\n", iram)
            named = rule[0].split() if rule else []
            for sect in gen.code_sections(obj):
                if not sect.startswith(".iram1"):
                    self.assertEqual(sect in named, not gen.goes_to_flash(name, sect), (name, sect))


class Checker(unittest.TestCase):
    def image(self, moved=0x42001000, stay=0x40374010, word=0, owner="esp_log_impl_lock", known=()):
        elf = make_elf([(".iram0.text", 1, 6, 0x40374000, struct.pack("<I", word) + b"\0" * 60), (".flash.text", 1, 6, 0x42001000, b"\0" * 64)],
                       [(owner, 0x40374000, 8, 2)])
        lib = r"D:/x/lib\libfreertos.a"
        mp = ("Linker script and memory map\n\n"
              f" .text.owner    0x40374000        0x8 D:/x/lib\\liblog.a(log_lock.c.obj)\n"
              f" .text.vTaskDelay\n                0x{moved:08x}       0x20 {lib}(tasks.c.obj)\n"
              f" .text.vTaskSwitchContext\n                0x{stay:08x}       0x10 {lib}(tasks.c.obj)\n"
              "\nCross Reference Table\n\nSymbol  File\n")
        return chk.check(Elf(elf), mp, dict.fromkeys(known, "test"))

    def red(self, rule, **kw):
        bad = self.image(**kw)
        self.assertTrue(bad and all(b.startswith(f"rule {rule}") for b in bad), bad)

    def test_good_image(self):
        self.assertEqual(self.image(), [])
        self.assertEqual(self.image(word=0x42001000, known=("esp_log_impl_lock",)), [])

    def test_rule1_a_moved_function_in_internal_memory(self):
        self.red(1, moved=0x40374020)

    def test_rule2_an_interrupt_function_in_flash(self):
        self.red(2, stay=0x42001020)

    def test_rule3_a_new_caller_in_internal_memory(self):
        self.red(3, word=0x42001000)
        self.red(3, word=0x42001000, owner="another", known=("esp_log_impl_lock",))


@unittest.skipUnless(LIBS, "PlatformIO packages not present")
class RealLinker(unittest.TestCase):
    def link(self, tmp, more):
        ld = next((PIO / "packages/toolchain-xtensa-esp-elf/bin").glob("xtensa-esp32s3-elf-ld*"))
        script = ble_iram_ld.generate(LIBS, "qio_qspi", tmp, more)
        # This link is small: move the code up, as the other IRAM code does in the firmware.
        script.write_text(script.read_text().replace(ble_iram_ld.TEXT_START, ble_iram_ld.TEXT_START + "    . += 0x8000;\n"), newline="\n")
        run = subprocess.run([str(ld), "--unresolved-symbols=ignore-all", "--noinhibit-exec", "-e", "0", f"-L{LIBS / 'ld'}", "-T", "memory.ld",
                              "-T", str(script), f"-Map={tmp}/t.map", "--cref", "--whole-archive", str(LIBS / "qio_qspi" / gen.LIB),
                              "-o", f"{tmp}/t.elf"], capture_output=True, text=True, timeout=110)
        self.assertEqual(run.returncode, 0, run.stderr[-1500:])
        elf = Elf(Path(tmp, "t.elf").read_bytes())
        return chk.check(elf, Path(tmp, "t.map").read_text(errors="replace")), {n: s for n, _t, _f, _a, s, _d in elf.sections}[".iram0.text"]

    def test_red_without_the_change_and_green_with_it(self):
        with tempfile.TemporaryDirectory() as t:
            before, size = self.link(t, [])
            self.assertTrue(any(b.startswith("rule 1: queue .text.xQueueSemaphoreTake is at 0x403") for b in before), before[:5])
            after, less = self.link(t, [gen.patcher(LIBS, "qio_qspi")])
            self.assertEqual(after, [])
            self.assertGreater(size - less, 9000)


if __name__ == "__main__":
    unittest.main()
