#!/usr/bin/env python3
"""TASK-3579 (2.x port of 1.x TASK-3475, GH #711): the daily discovery heal only re-announces OT IDs this bus carried.

The dayFlag block in OTGW-firmware.ino calls a function from MQTTstuff.ino to mark discovery IDs pending. This test
reads which function that block calls, cuts the marking code (markAllMQTTConfigPending and what replaces it) out of
the real MQTTstuff.ino and compiles it on the host with a stub discovery table: OT IDs 3, 6, 25 and 80 have rows; the
bus carried 3, 6 (boiler acked read) and 25 (thermostat wrote). ID 80 (ventilation, never on this bus) must not become
pending. ID 0/27 and the faux IDs come from queueNonOTDiscoveryIds() (stubbed) and stay pending. The explicit
republish (markAllMQTTConfigPending) still marks everything, ID 80 included.
On origin/dev before the fix the daily heal calls markAllMQTTConfigPending(), so ID 80 becomes pending: the test fails.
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
    blk = fw[fw.index("  if (dayFlag) {"):]
    m = re.search(r"discoveryDripHeapHealthy\(\)\) \{\s*(\w+)\(\);", blk)
    return m.group(1)


def heal_code():
    m = (SRC / "MQTTstuff.ino").read_text(encoding="utf-8")
    start = m.find("// TASK-3579 (2.x port of 1.x TASK-3475, GH #711): true when OT message ID")
    if start < 0:
        start = m.index("void markAllMQTTConfigPending()\n{")
    end = m.index("//===========================================================================================\n// loopMQTTDiscovery()", start)
    code = m[start:end]
    # TASK-3582: the orphan cleanup engine may sit between these functions; it has its own test.
    k = code.find("// TASK-3582")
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
#define PSTR(s) (s)
#define MQTTDebugTln(...) ((void)0)
#define DebugTf(...) ((void)0)
#define MQTT_HA_INDEX_NONE 0xFFFF
static byte OTGWpictempid = 239, OTGWcmddropid = 240, OTGWdhwmeterid = 241;
struct { struct { bool bLastPublishedLegacy = false, bLegacyMode = false; } mqtt; } settings;
static void armTopologyCleanup(bool) {}
static std::set<int> rows = {3, 6, 25, 80, 239, 241};
static std::set<int> ackedRead = {3, 6}, ackedWrite = {}, sentWrite = {25};
static std::set<int> pending;
static uint16_t readSensorIndex(uint8_t id) { return rows.count(id) ? 1 : MQTT_HA_INDEX_NONE; }
static uint16_t readBinSensorIndex(uint8_t) { return MQTT_HA_INDEX_NONE; }
static void clearMQTTConfigDone() {}
static uint32_t MQTTautoCfgPendingMap[8];
static void setMQTTConfigPending(uint8_t id) { pending.insert(id); }
static void queueNonOTDiscoveryIds() { pending.insert(0); pending.insert(27); pending.insert(246); pending.insert(248); }
static bool isBoilerMsgIdAckedRead(uint8_t id) { return ackedRead.count(id); }
static bool isBoilerMsgIdAckedWrite(uint8_t id) { return ackedWrite.count(id); }
static bool isThermostatMsgIdSentWrite(uint8_t id) { return sentWrite.count(id); }
void markAllMQTTConfigPending();
void markSeenMQTTConfigPending();
'''


def run(daily, explicit):
    main = ("\nstatic void dump(const char* tag){ printf(\"%s\", tag); for (int i : pending) printf(\" %d\", i); printf(\"\\n\"); pending.clear(); }\n"
            "int main(){ " + daily + "(); dump(\"DAILY\"); " + explicit + "(); dump(\"EXPLICIT\"); return 0; }\n")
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
        self.assertNotIn(239, daily)   # PIC temperature: queueNonOTDiscoveryIds() decides
        self.assertNotIn(241, daily)   # water meter: queueNonOTDiscoveryIds() decides

    def test_explicit_republish_marks_all_rows(self):
        self.assertTrue({0, 3, 6, 25, 27, 80, 246, 248} <= self.res["EXPLICIT"], self.res["EXPLICIT"])


if __name__ == "__main__":
    unittest.main()
