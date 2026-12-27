#!/usr/bin/env python3
"""OT-Direct keeps the SW= hot water setpoint when the boiler does not know MsgID 56, and drops it when the boiler refuses the value (TASK-3886).

The PIC (gateway.asm 6.6 and 6.8, hotwaterreturn): Data-Invalid goes to InvalidHotWater, which clears dhwsetpoint1/2 and the stored value;
Unknown-DataID keeps the value and acknowledges the thermostat with it. OT-Direct cleared the value, also the stored one, on both answers, so
one Unknown-DataID answer lost the setting of the user, and a thermostat that reads MsgID 56 got the upper bound instead of the value. After a
restart the value was sent again but not remembered, so a Data-Invalid answer did not clear it. MsgID 1 stays as it is: both answers end a CS= (ctrlsetptreturn tests bit 5 only).

REAL code, cut from OTDirect.ino through tests/test_otd_late_thermostat_1728.py: the queue, scheduleMasterRequest(), handleMasterResponse(),
loopOTDirect() and the otdZapInvalid block. STUBBED: ports, timers and the boiler, which gives the answer of the case. As the library does, a
Data-Invalid answer comes with the status INVALID. NOT covered: a real boiler.

Old code:  OTGW_OTD_INO=<older OTDirect.ino> python tests/test_otd_dhw_setpoint_kept.py
Run:       python tests/test_otd_dhw_setpoint_kept.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_otd_gateway_alt_slots as alt  # noqa: E402
import test_otd_late_thermostat_1728 as late  # noqa: E402

BOILER = "    if (id == 127) otMaster.response = frameOf(7, id, 0);\n"
ANSWERED = "    otMaster.status = OpenThermResponseStatus::SUCCESS; otMaster.answered = true;\n"

MAIN = r"""
// argv: the type and the MsgID of the boiler's odd answer, where the 55 degrees come from (cmd, boot, none), a thermostat (0, 1)
int main(int, char** argv) {
  g_type = (unsigned)atoi(argv[1]); g_id = (uint8_t)atoi(argv[2]); const std::string how = argv[3]; const bool thermostat = argv[4][0] == '1';
  stream(); g_stream.push_back(frameOf(0, 56, 0)); g_now = 1000; g_boiler = true;
  settings.otd.bAutoDetect = thermostat; g_thermostat = thermostat; g_nextT = g_now + 700;
  if (how == "boot") settings.otd.fDhwSetpoint = 55;
  bootTail(); run(8000);
  if (how == "cmd") { settings.otd.fDhwSetpoint = 55; otdDhwSetF88 = 0x3700; enqueueWriteCommand(56, 0x3700, "SW"); }
  enqueueWriteCommand(1, 0x2800, "CS"); otCSLastCommandMs = g_now;
  const size_t s0 = otSlave.sent.size(); run(60000);
  int w = 0; for (unsigned long f : otMaster.sent) if (idOf(f) == g_id) w++;
  std::string told;
  for (size_t i = s0; i < otSlave.sent.size(); i++) if (idOf(otSlave.sent[i]) == 56) { char b[12]; snprintf(b, sizeof b, "%X%04X,", typeOf(otSlave.sent[i]), (unsigned)(otSlave.sent[i] & 0xFFFF)); told += b; }
  printf("asked=%d stored=%d value=%d sw=%d cs=%d told=%s\n", w > 0, (int)settings.otd.fDhwSetpoint, (int)otdDhwSetF88, (int)ovr(56, 0x3700), (int)ovr(1, 0x2800), told.c_str());
  return 0;
}
"""


def source(ino):
    src = Path(ino).read_text(encoding="utf-8").replace("\r\n", "\n")
    whole = ("static void controlBump() {}\n" + late.source(ino))
    head = whole[:whole.index("int main(int argc, char** argv) {")]
    stub = re.search(r"^static void otdZapInvalid\(uint8_t\) \{\}[^\n]*\n", head, re.M).group(0)
    head = late.swap(head, stub, "static void otdZapInvalid(uint8_t msgId);\n")
    head = late.swap(head, "static void world() {\n", "static unsigned g_type = 5; static uint8_t g_id = 0;\nstatic void world() {\n")
    head = late.swap(head, BOILER, "    if (id == g_id && (type == 1 || g_type == 7)) otMaster.response = frameOf(g_type, id, q & 0xFFFF);\n    else" + BOILER[3:])
    head = late.swap(head, ANSWERED, ANSWERED.replace("OpenThermResponseStatus::SUCCESS",
                     "typeOf(otMaster.response) == 6 ? OpenThermResponseStatus::INVALID : OpenThermResponseStatus::SUCCESS"))
    parts = ""
    for decl in ("static uint16_t otdDhwSetF88 = 0;", "static bool otdInitSW = false;"):
        if not re.search(r"^static [^\n(]*\b%s\b" % decl.split()[2], head, re.M):
            parts += decl + "\n"
    if "static void otdPersistFloat(" not in head:
        parts += "static void otdPersistFloat(float& slot, float v) { slot = v; }\n"
    parts += re.search(r"// --- otdZapInvalid begin\n.*?// --- otdZapInvalid end\n", src, re.S).group(0)
    return head + parts + MAIN


class DhwSetpointKept(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(source(alt.OTD_INO), encoding="utf-8-sig")
        cls.exe = alt.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if cls.exe is None:
            raise unittest.SkipTest("no C++ compiler")

    def go(self, answer, msg_id, how="cmd", thermostat=False):
        p = subprocess.run([str(self.exe), str(answer), str(msg_id), how, str(int(thermostat))], capture_output=True, text=True, timeout=60)
        if p.returncode:      # a crash is never a red result
            raise RuntimeError("harness exit %d: %s" % (p.returncode, p.stderr))
        r = dict(t.split("=") for t in p.stdout.split())
        told = r.pop("told")
        r = {k: int(v) for k, v in r.items()}
        r["told"] = told.split(",")[:-1]
        self.assertEqual(r["asked"], 1, "the boiler never got a frame of this MsgID: %s" % r)
        return r

    def test_unknown_dataid_keeps_the_hot_water_setpoint_and_the_stored_value(self):
        for how in ("cmd", "boot"):
            r = self.go(7, 56, how)
            self.assertEqual((r["stored"], r["value"], r["sw"]), (55, 0x3700, 1), (how, r))

    def test_data_invalid_clears_both_also_after_a_restart(self):
        for how in ("cmd", "boot"):
            r = self.go(6, 56, how)
            self.assertEqual((r["stored"], r["value"], r["sw"]), (0, 0, 0), (how, r))

    def test_control_an_accepted_value_stays(self):
        r = self.go(5, 56)
        self.assertEqual((r["stored"], r["value"], r["sw"]), (55, 0x3700, 1), r)

    def test_msgid_1_is_dropped_on_both_answers_as_before(self):
        for answer in (6, 7):
            r = self.go(answer, 1)
            self.assertEqual((r["cs"], r["stored"]), (0, 55), (answer, r))
        self.assertEqual(self.go(5, 1)["cs"], 1)

    def test_the_thermostat_reads_the_kept_value(self):
        # hotwaterreturn: Read-Ack with dhwsetpoint1/2. Six reads: the last ones come after three strikes, when the gateway answers in the slot itself
        for how in ("cmd", "boot"):
            r = self.go(7, 56, how, thermostat=True)
            self.assertGreaterEqual(len(r["told"]), 5, r)
            self.assertEqual(set(r["told"]), {"43700"}, (how, r))

    def test_the_thermostat_reads_the_upper_bound_without_a_value(self):
        r = self.go(7, 56, "none", thermostat=True)
        self.assertGreaterEqual(len(r["told"]), 5, r)
        self.assertEqual(set(r["told"]), {"45000"}, r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
