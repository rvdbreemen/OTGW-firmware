#!/usr/bin/env python3
"""TASK-4074: a relative modulation (MsgID 17) outside 0..100 is shown and sent as the boiler gave it.

Some boilers send -100, 105 or 126 (GitHub #758, frames C0119C00 and C0117E00). The gas use of SAT does not use such a value
(test_sat_consumption.py); this test holds the outputs to the raw value. It cuts the real lines out of the firmware and compiles them: OpenthermData_t::f88(), the text that print_f88() sends to
the log and MQTT (Home Assistant reads that topic), getOTGWValue() (REST), the webhook variable and both lines of the OLED.

Run: python tests/test_msgid17_raw_value_4074.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("OTGW_SRC_DIR", Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"))


def one(pattern, name):
    found = re.findall(pattern, (SRC / name).read_text(encoding="utf-8"), re.S)
    if len(found) != 1:
        raise AssertionError(f"{name}: {len(found)} matches for {pattern}")
    return found[0]


def source():
    f88 = one(r"\nfloat OpenthermData_t::f88\(\) \{(.*?)\n\}", "OTGW-Core.ino")
    text = one(r"\nvoid print_f88\(float& value\)\s*\{(.*?dtostrf\(_value, 3, 2, _msg\);)", "OTGW-Core.ino")
    rest = one(r"case OT_RelModLevel:\s*(dtostrf\(OTcurrentSystemState\.RelModLevel, [^;]*;)", "OTGW-Core.ino")
    hook = one(r'PSTR\("relmod"\)\)\s*== 0\) \{ (snprintf_P\([^;]*;) \}', "webhook.ino")
    oled = re.findall(r'snprintf_P\(oledBuf, sizeof\(oledBuf\), PSTR\("[^"]*Mod:[^"]*"\), mod\);', (SRC / "OLED.ino").read_text(encoding="utf-8"))
    size = one(r"static char oledBuf\[(\d+)\];", "OLED.ino")
    if len(oled) != 2:
        raise AssertionError(f"OLED.ino: {len(oled)} modulation lines")
    return r"""
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define PSTR(s) s
#define snprintf_P snprintf
static char* dtostrf(double v, signed char w, unsigned char p, char* b) { sprintf(b, "%*.*f", w, p, v); return b; }
struct Data { uint8_t valueHB, valueLB; float f88() {""" + f88 + r"""
  } } OTdata;
struct { float RelModLevel; } OTcurrentSystemState;
static char oledBuf[""" + size + r"""];
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    unsigned long frame = strtoul(argv[i], nullptr, 16);
    OTdata.valueHB = (uint8_t)(frame >> 8); OTdata.valueLB = (uint8_t)frame;
    {""" + text + r"""
      printf("%s", _msg); OTcurrentSystemState.RelModLevel = _value; }
    { char buffer[32]; """ + rest + r""" printf("|%s", buffer); }
    { char val[16] = ""; """ + hook + r""" printf("|%s", val); }
    const float mod = OTcurrentSystemState.RelModLevel;
    """ + "\n    ".join(line + r' printf("|%s", oledBuf);' for line in oled) + r"""
    printf("\n");
  }
  return 0;
}
"""


class RawValue(unittest.TestCase):
    def test_every_output_gives_the_value_of_the_boiler(self):
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "t.cpp"
            cpp.write_text(source(), encoding="utf-8")
            exe = compile_cpp(cpp, Path(tmp) / "t.exe")
            if not exe:
                self.skipTest("no host C++ compiler")
            out = subprocess.run([str(exe), "C0119C00", "C0117E00", "C0116900", "40112180"], capture_output=True, text=True, check=True).stdout
        print("\n" + out)
        want = [("-100.00", "-100"), ("126.00", "126"), ("105.00", "105"), ("33.50", "34")]
        self.assertEqual(out.split("\n")[:-1],
                         [f"{two}|{two}|{whole}|Flame:on  Mod:{whole}%|* Mod: {whole}%" for two, whole in want])


if __name__ == "__main__":
    unittest.main(verbosity=2)
