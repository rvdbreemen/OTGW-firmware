#!/usr/bin/env python3
"""OT-Direct: the gateway's own read of MsgID 70 carries the four ventilation settings, and it reads no MsgID 101 by itself.

OpenTherm v4.2 section 6.4: the master status of MsgID 70 is the high byte of the read: bit 0 ventilation enable, bit 1
bypass open, bit 2 bypass automatic, bit 3 free ventilation. Before the change every own read had 0 there, so the four
settings never left the gateway. Section 6.7: the high byte of MsgID 101 is the solar mode the master asks for, and 0 means
"completely switched off"; the gateway has no setting for it, so it does not ask. A thermostat's own MsgID 70 and 101 pass
as they are.

A changed setting takes the next turn, or the next alternative slot: MsgID 70 has an interval of 10 minutes on a unit that does
not report itself as a ventilation unit in MsgID 3. A thermostat that sends MsgID 70 itself decides alone: the gateway then
sends none of its own until that thermostat is gone.

The harness is that of tests/test_otd_gateway_alt_slots.py: the real loopOTDirect(), scheduleMasterRequest(),
otdAltSlotTaken(), the schedule table and the relay path on a fake bus and fake time. Only the boiler model differs: it
answers every Data-ID except 2, 4, 9 and 127, so those four give the alternative slots.
There is no ventilation unit in this test: it proves the frame, not what a unit does with it.

Old-vs-fix: OTGW_OTD_INO points at another copy of OTDirect.ino. OTGW_OTD_MUTANT names a mutant of MUTANTS.
Run: python tests/test_otd_own_vent_read.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_otd_gateway_alt_slots as alt  # noqa: E402

BITS = ("bVentEnable", "bOpenBypass", "bAutoBypass", "bFreeVentEnable")

# One mutant per setting and per sender: each must make this file red.
MUTANTS = {
    "bit0": ("if (settings.otd.bVentEnable)     hb |= 0x01;", ""),
    "bit1": ("if (settings.otd.bOpenBypass)     hb |= 0x02;", "if (settings.otd.bOpenBypass)     hb |= 0x04;"),
    "bit2": ("if (settings.otd.bAutoBypass)     hb |= 0x04;", "if (settings.otd.bAutoBypass)     hb |= 0x08;"),
    "bit3": ("if (settings.otd.bFreeVentEnable) hb |= 0x08;", "if (settings.otd.bFreeVentEnable) hb |= 0x10;"),
    "schedule": ("entry->isWrite ? entry->cachedValue : otdReadRequestData(entry->msgId)", "entry->isWrite ? entry->cachedValue : 0"),
    "slot": ("e.isWrite ? e.cachedValue : otdReadRequestData(e.msgId)", "e.isWrite ? e.cachedValue : 0"),
    "solar": ("  R_ENTRY(102, OT_SLOW_INTERVAL_MS),", "  R_ENTRY(101, OT_SLOW_INTERVAL_MS),\n  R_ENTRY(102, OT_SLOW_INTERVAL_MS),"),
    "every_id": ("if (msgId != 70) return 0;", ""),
    "change_schedule": ("    if (otdReadChanged(i)) { entry = &e; break; }\n", ""),
    "change_slot": ("    if (otdReadChanged(i)) return i;\n", ""),
    "sent_schedule": ("    if (!entry->isWrite) entry->cachedValue = (uint16_t)(request & 0xFFFF);\n", "    if (entry->msgId == 0) entry->cachedValue = (uint16_t)(request & 0xFFFF);\n"),
    "sent_slot": ("if (!otSchedule[idx].isWrite) otSchedule[idx].cachedValue = (uint16_t)(request & 0xFFFF);", ""),
    "thermostat_first": ("(type == 0 && msgId == 70)", "(false)"),
}

MAIN = r"""
static int own70(size_t from, uint16_t data) {   // reads of 70 with exactly this data, from this place in the list on
  int n = 0;
  for (size_t i = from; i < otMaster.sent.size(); i++) if (typeOf(otMaster.sent[i]) == 0 && idOf(otMaster.sent[i]) == 70 && (otMaster.sent[i] & 0xFFFF) == data) n++;
  return n;
}
// change <sched | master | slot>: all settings off for 20 minutes, then one on. How long until it goes out, and how often after that?
static int change(const std::string& sc) {
  settings.otd.bVentEnable = settings.otd.bOpenBypass = settings.otd.bAutoBypass = settings.otd.bFreeVentEnable = false;
  resetAll(); buildStream(0x02);
  if (sc == "master") otCurrentMode = OTD_MODE_MASTER;
  const bool thermostat = sc == "slot";
  const uint32_t step = thermostat ? 1000u * (uint32_t)g_stream.size() : 1000u;   // whole rounds of the thermostat
  simulate(thermostat, 1200000 / step * step);
  const size_t from = otMaster.sent.size();
  settings.otd.bOpenBypass = true;
  int steps = 0;
  while (steps < 1200 && own70(from, 0x0200) == 0) { simulate(thermostat, step); steps++; }
  const int before = own70(from, 0);
  for (int i = 0; i < 10; i++) simulate(thermostat, step);
  printf("CHANGE %d steps, old value %d, after ten more steps %d\n", steps, before, own70(from, 0x0200));
  return 0;
}
// argv: scenario (sched | master | slot | ask | askvent | gone), then the four settings as 0/1; or change and a scenario
int main(int, char** argv) {
  if (std::string(argv[1]) == "change") return change(argv[2]);
  const std::string sc = argv[1];
  settings.otd.bVentEnable = argv[2][0] == '1'; settings.otd.bOpenBypass = argv[3][0] == '1';
  settings.otd.bAutoBypass = argv[4][0] == '1'; settings.otd.bFreeVentEnable = argv[5][0] == '1';
  resetAll(); buildStream(0x02);
  if (sc == "master") otCurrentMode = OTD_MODE_MASTER;
  g_vent = sc == "askvent";
  const bool asks = sc == "ask" || sc == "askvent" || sc == "gone";
  if (asks) {   // the thermostat asks 70 (its own master status 0x35) and 101 (solar mode 0x02) itself
    g_stream.push_back(frameOf(0, 70, 0x3500)); g_stream.push_back(frameOf(0, 0, 0x0200)); g_stream.push_back(frameOf(0, 101, 0x0200));
  }
  const bool thermostat = sc == "slot" || asks;
  simulate(thermostat, thermostat ? 1800000 : 900000);
  if (sc == "gone") {   // the thermostat leaves: the gateway sends by itself again
    otMaster.sent.clear(); state.otd.bThermostatConnected = false; otdForgetThermostatWrites();
    simulate(false, 900000);
  }
  for (unsigned long q : otMaster.sent) if (idOf(q) == 70 || idOf(q) == 101) printf("SENT %08lX\n", q);
  int other = 0;   // an own read of any other Data-ID carries 0
  if (!thermostat) for (unsigned long q : otMaster.sent) if (typeOf(q) == 0 && idOf(q) != 0 && idOf(q) != 70 && (q & 0xFFFF)) other++;
  printf("OTHER %d of %d\n", other, (int)otMaster.sent.size());
  for (const LogEntry& e : g_log) if (e.prefix == 'B' && idOf(e.frame) == 101) printf("ANSWER %08lX\n", e.frame);
  return 0;
}
"""


def source(mutant=""):
    src = alt.OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
    if mutant:
        old, new = MUTANTS[mutant]
        if src.count(old) != 1:
            raise RuntimeError("mutant %s: text occurs %d times" % (mutant, src.count(old)))
        src = src.replace(old, new)
    return src


def program(src):
    enums, statics, types = alt.lib_and_types()
    pre = alt.PRE.replace("@LIB_ENUMS@", enums).replace("@LIB_STATICS@", statics).replace("@TYPES@", types)
    model = alt.MAIN[:alt.MAIN.index("static void print(const char* name")]
    limited = "default: return id <= 57 || (id >= 116 && id <= 123);"
    if model.count(limited) != 1:
        raise RuntimeError("the boiler model of test_otd_gateway_alt_slots.py changed")
    answer = "else r = frameOf(4, id, (uint16_t)(0x1000 + id));"
    if model.count(answer) != 1:
        raise RuntimeError("the boiler model of test_otd_gateway_alt_slots.py changed")
    model = model.replace(answer, "else if (id == 3 && g_vent) r = frameOf(4, 3, 0xC003);\n  " + answer)
    # g_vent: a unit that reports itself as a ventilation unit in MsgID 3 (otIsVentSlave), then MsgID 70 is due every 10 s
    return pre + "static bool g_vent = false;\n" + alt.slices(src) + model.replace(limited, "default: return true;") + MAIN


def frame(msg_id, hb):
    v = (msg_id << 16) | (hb << 8)
    return "%08X" % (v | (0x80000000 if bin(v).count("1") % 2 else 0))


class OwnVentRead(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "vent.cpp"
        cpp.write_text(program(source(os.environ.get("OTGW_OTD_MUTANT", ""))), encoding="utf-8")
        cls.exe = alt.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if cls.exe is None:
            raise unittest.SkipTest("no C++ compiler")

    def go(self, scenario, on=()):
        out = subprocess.run([str(self.exe), scenario, *("1" if i in on else "0" for i in range(4))],
                             capture_output=True, text=True, check=True).stdout.split("\n")
        sent = [line.split()[1] for line in out if line.startswith("SENT ")]
        self.other = [line for line in out if line.startswith("OTHER ")][0]
        self.answers = [line.split()[1] for line in out if line.startswith("ANSWER ")]
        self.solar = [f for f in sent if int(f, 16) >> 16 & 0xFF == 101]
        return [f for f in sent if int(f, 16) >> 16 & 0xFF == 70]

    def test_each_setting_sets_its_own_bit(self):
        for scenario in ("sched", "master", "slot"):
            for bit in range(4):
                got = self.go(scenario, (bit,))
                self.assertGreater(len(got), 0, "%s sent no MsgID 70: nothing tested" % scenario)
                self.assertEqual(set(got), {frame(70, 1 << bit)}, "%s, only %s on" % (scenario, BITS[bit]))

    def test_all_on_and_all_off(self):
        for scenario in ("sched", "master", "slot"):
            self.assertEqual(set(self.go(scenario, (0, 1, 2, 3))), {frame(70, 0x0F)}, scenario)
            self.assertEqual(set(self.go(scenario)), {frame(70, 0)}, scenario)

    def test_other_reads_carry_no_data(self):
        self.go("sched", (0, 1, 2, 3))
        self.assertRegex(self.other, r"^OTHER 0 of [1-9]\d\d+$")

    def test_a_thermostats_own_70_passes_unchanged(self):
        got = self.go("ask", (0, 1, 2, 3))
        self.assertGreater(got.count(frame(70, 0x35)), 10, "the thermostat's frames did not pass")
        # a value that the thermostat reads itself is not asked a second time (otdNoteThermostatFrame)
        self.assertEqual(set(got), {frame(70, 0x35)}, "nothing of the gateway goes out besides its frames")

    def test_a_changed_setting_goes_out_at_once_and_once(self):
        # steps of 1 s, for the slot steps of one round of the thermostat (22 s, with slots in every round)
        for scenario, most in (("sched", 3), ("master", 3), ("slot", 1)):
            out = subprocess.run([str(self.exe), "change", scenario], capture_output=True, text=True, check=True).stdout
            steps, old, after = map(int, re.search(r"CHANGE (\d+) steps, old value (\d+), after ten more steps (\d+)", out).groups())
            self.assertLessEqual(steps, most, "%s: %s" % (scenario, out))
            self.assertEqual(old, 0, scenario)
            self.assertEqual(after, 1, "%s: the new value is sent once, then at its own interval: %s" % (scenario, out))

    def test_a_thermostat_that_sends_70_itself_decides_alone_on_a_ventilation_unit(self):
        got = self.go("askvent", (0, 1, 2, 3))
        self.assertGreater(len(got), 10)
        self.assertEqual(set(got), {frame(70, 0x35)}, "the gateway's own 70 went out between those of the thermostat")

    def test_after_that_thermostat_is_gone_the_gateway_sends_70_again(self):
        self.assertEqual(set(self.go("gone", (1,))), {frame(70, 0x02)})

    def test_no_own_read_of_101(self):
        for scenario in ("sched", "master", "slot"):
            self.go(scenario)
            self.assertEqual(self.solar, [], scenario)

    def test_a_thermostats_101_is_asked_and_its_answer_published(self):
        self.go("ask")
        self.assertGreater(len(self.solar), 10)
        self.assertEqual(set(self.solar), {frame(101, 0x02)}, "only the thermostat's own frames")
        self.assertEqual(len(self.answers), len(self.solar), "every answer reaches the parser")


if __name__ == "__main__":
    unittest.main(verbosity=2)
