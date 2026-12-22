#!/usr/bin/env python3
"""TASK-3475 (1.x, GH #711): the daily discovery auto-heal only re-announces OT IDs this bus has carried.

The dayFlag block in OTGW-firmware.ino calls a function from MQTTstuff.ino to mark discovery IDs pending. This
test reads which function that block calls, cuts that function (and what it calls) out of the real MQTTstuff.ino,
and compiles it on the host with a stub discovery table: OT IDs 3, 6, 25 and 80 have rows; the bus carried 3, 6
(boiler acked read) and 25 (thermostat wrote). ID 80 (ventilation, never on this bus) must not become pending.
Pseudo IDs (Dallas 246, firmware info 248) and ID 0/27 stay pending. The explicit republish
(markAllMQTTConfigPending) still marks everything, ID 80 included.
On v1.7.11 the daily heal calls markAllMQTTConfigPending(), so ID 80 becomes pending: the test fails there.
The S0 pulse counter (pseudo ID 245) is announced only while it is switched on: with the counter off neither the
daily heal nor the explicit republish may queue it (the s0_pulse_count example in GH #711).
OTGW_SRC_DIR points at another copy of src/OTGW-firmware (old-vs-fix). Run: python tests/test_discovery_daily_heal_seen.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ot_log_order import compile_cpp  # noqa: E402


def daily_heal_call():
    fw = (SRC / "OTGW-firmware.ino").read_text(encoding="utf-8")
    blk = fw[fw.index("if (dayFlag) {"):]
    blk = blk[:blk.index("ESP.getMaxFreeBlockSize() >= 8000) {") + 200]
    m = re.search(r"ESP\.getMaxFreeBlockSize\(\) >= 8000\) \{\s*(\w+)\(\);", blk)
    return m.group(1)


def cut(text, start_marker, end_marker):
    i = text.index(start_marker)
    j = text.index(end_marker, i)
    return text[i:j]


def heal_code():
    m = (SRC / "MQTTstuff.ino").read_text(encoding="utf-8")
    start = m.find("// TASK-3475 (GH #711): true when OT message ID")
    if start < 0:
        start = m.index("void markAllMQTTConfigPending()\n{")
    end = m.index("//===========================================================================================\n// loopMQTTDiscovery()", start)
    code = m[start:end]
    # TASK-3577: the orphan cleanup engine sits between these functions; it has its own test.
    k = code.find("// TASK-3577 (GH #711 follow-up): one-time cleanup")
    if k >= 0:
        k0 = code.rfind("//=====", 0, k)
        code = code[:k0] + code[code.index("// Explicit republish", k):]
    return code


PRE = r'''
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <set>
typedef uint8_t byte;
#define F(s) (s)
#define MQTTDebugTln(...) ((void)0)
#define MQTT_HA_INDEX_NONE 0xFFFF
static byte OTGWcmddropid = 241, OTGWdhwmeterid = 243, OTGWpictempid = 242, OTGWdallasdataid = 246,
            OTGWheapstatsid = 247, OTGWfwinfoid = 248, OTGWpicinfoid = 249, OTGWpicsettingsid = 250, OTGWpiccontrolsid = 251, OTGWs0dataid = 245;
static struct { struct { bool bEnabled = false; } s0; } settings;
static std::set<int> rows = {3, 6, 25, 80, 242, 243, 245, 246, 248};
static std::set<int> ackedRead = {3, 6}, ackedWrite = {}, sentWrite = {25};
static std::set<int> pending;
static bool dripDeviceInfoPending = false;
static uint16_t readSensorIndex(uint8_t id) { return rows.count(id) ? 1 : MQTT_HA_INDEX_NONE; }
static uint16_t readBinSensorIndex(uint8_t) { return MQTT_HA_INDEX_NONE; }
static void clearMQTTConfigDone() {}
static uint32_t MQTTautoCfgPendingMap[8];
static void setMQTTConfigPending(uint8_t id) { pending.insert(id); }
static bool dhwWaterMeterHasData() { return false; }
static bool picTempSensorHasData() { return false; }
static bool isBoilerMsgIdAckedRead(uint8_t id) { return ackedRead.count(id); }
static bool isBoilerMsgIdAckedWrite(uint8_t id) { return ackedWrite.count(id); }
static bool isThermostatMsgIdSentWrite(uint8_t id) { return sentWrite.count(id); }
'''


def run(daily, explicit):
    main = ("\nstatic void dump(const char* tag){ printf(\"%s\", tag); for (int i : pending) printf(\" %d\", i); printf(\"\\n\"); pending.clear(); }\n"
            "int main(){ " + daily + "(); dump(\"DAILY\"); " + explicit + "(); dump(\"EXPLICIT\");\n"
            "settings.s0.bEnabled = true; " + daily + "(); dump(\"DAILY_S0\"); " + explicit + "(); dump(\"EXPLICIT_S0\"); return 0; }\n")
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "t.cpp"
        cpp.write_text(PRE + heal_code() + main, encoding="utf-8")
        exe = compile_cpp(cpp, Path(d) / "t.exe")
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()
    return {l.split()[0]: set(map(int, l.split()[1:])) for l in out}


class DailyHeal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = run(daily_heal_call(), "markAllMQTTConfigPending")

    def test_daily_heal_skips_ids_never_on_the_bus(self):
        daily = self.res["DAILY"]
        self.assertNotIn(80, daily, "the daily heal re-announces an OT ID this bus never carried (GH #711)")
        self.assertTrue({0, 3, 6, 25, 27, 246, 248} <= daily, daily)
        self.assertNotIn(243, daily)   # water meter without data (TASK-1093) still skipped
        self.assertNotIn(242, daily)   # PIC temperature without data (TASK-1147) still skipped

    def test_s0_counter_only_when_switched_on(self):
        self.assertNotIn(245, self.res["DAILY"], "the daily heal announces a disabled S0 counter (GH #711)")
        self.assertNotIn(245, self.res["EXPLICIT"], "the explicit republish announces a disabled S0 counter")
        self.assertIn(245, self.res["DAILY_S0"])
        self.assertIn(245, self.res["EXPLICIT_S0"])

    def test_explicit_republish_marks_all_rows(self):
        self.assertTrue({0, 3, 6, 25, 27, 80, 246, 248} <= self.res["EXPLICIT"], self.res["EXPLICIT"])


if __name__ == "__main__":
    unittest.main()
