#!/usr/bin/env python3
"""MsgID 3 on MQTT: supports_pump_control and supports_remote_water_filling are ON when the boiler allows it (TASK-3885, ADR-416).

OpenTherm v4.2, ID 3, slave configuration: bit 4 "Master low-off&pump control function [allowed, not allowed]" and bit 6 "Remote water filling
function [available or unknown, not available]". A 1 means no, so the names that start with "supports" said the opposite of the boiler.
supports_remote_reset became supports_remote_water_filling: its old Home Assistant entity and its old topic are emptied on the broker.
The names of 1.x (setting mqttuselegacyottopics) keep giving the bit itself, and so does slave_configuration.

An answer without a value (Data-Invalid, Unknown-DataID) publishes nothing: its zeros would now read as a yes.

REAL code for the clean-up: the list and clearRetiredSatEntities(), sanitizeHaObjectId() and buildBinSensorDiscoveryTopic() of MQTTHaDiscovery.cpp.
REAL code: print_slavememberid() and is_value_valid(), cut from OTGW-Core.ino. STUBBED: the reserved ranges, the frame, the log, the SAT sinks and MQTT, which collects what is sent.

Old code:  OTGW_CORE_INO=<older OTGW-Core.ino> OTGW_HA_CPP=<older MQTTHaDiscovery.cpp> python tests/test_mqtt_slave_config_flags.py
Run:       python tests/test_mqtt_slave_config_flags.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402
import test_otd_gateway_alt_slots as alt  # noqa: E402
import test_sat_mqtt_contract_1485 as sat  # noqa: E402

HA = Path(os.environ.get("OTGW_HA_CPP", alt.REPO / "src" / "OTGW-firmware" / "MQTTHaDiscovery.cpp"))
CORE = Path(os.environ.get("OTGW_CORE_INO", alt.REPO / "src" / "OTGW-firmware" / "OTGW-Core.ino"))

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
enum { OTGW_BOILER = 1 };
enum { SAT_SRC_GAS_BOILER = 1, SAT_SRC_HEAT_PUMP = 2 };
enum { OT_READ, OT_WRITE, OT_RW };
enum { OT_READ_DATA = 0, OT_WRITE_DATA = 1, OT_READ_ACK = 4, OT_WRITE_ACK = 5 };
enum { OT_Statusflags = 0, OT_StatusVH = 70, OT_SolarStorageMaster = 101 };
struct OpenthermData_t { int id, type; bool skipthis; int rsptype; uint8_t valueHB, valueLB; bool bLocalAnswer, bReplayed; uint16_t u16() const { return (uint16_t)(valueHB << 8 | valueLB); } };
struct OTlookup_t { int msgcmd; const char* label; };
static OpenthermData_t OTdata;
static OTlookup_t OTlookupitem = { OT_READ, "SlaveConfigMemberIDcode" };
static bool isMsgIdReservedInActiveProfile(int) { return false; }
static struct { struct { bool bUseLegacyOtTopics; } mqtt; } settings;
static struct { struct { int iDetectedHeatingSource; } sat; } state;
#define F(s) s
template <class... A> static void AddLogf(const char*, A...) {}
static const char* byte_to_binary(uint8_t v) { static char b[9]; for (int i = 0; i < 8; i++) b[i] = (v & (0x80 >> i)) ? '1' : '0'; b[8] = 0; return b; }
static void sendMQTTData(const char* topic, const char* value) { printf("%s=%s\n", topic, value); }
static char* numText(unsigned v, char* b) { snprintf(b, 15, "%u", v); return b; }
#define utoa(v, b, radix) numText((v), (b))
static void satNoteSlaveConfig(uint8_t) {}
static void satDetectManufacturer(uint8_t) {}
"""
MAIN = r"""
int main(int, char** argv) {
  OTdata = { 3, atoi(argv[3]), false, OTGW_BOILER, (uint8_t)strtol(argv[1], nullptr, 16), 11, false, false };
  settings.mqtt.bUseLegacyOtTopics = argv[2][0] == '1';
  uint16_t value = 0; print_slavememberid(value); return 0;
}
"""
NEW = ("supports_hot_water", "control_type", "supports_cooling", "hot_water_config", "supports_pump_control", "supports_ch_2",
       "supports_remote_water_filling", "heat_cool_mode_control")
OLD = ("dhw_present", "control_type_modulation", "cooling_config", "dhw_config", "master_low_off_pump_control_function", "ch2_present",
       "remote_water_filling_function", "heat_cool_mode_control")


class SlaveConfigFlags(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        src = CORE.read_text(encoding="utf-8").replace("\r\n", "\n")
        cpp = Path(cls.tmp.name) / "t.cpp"
        helper = re.search(r"^static bool isStatusMsgId\(byte id\).*\n", src, re.M)   # TASK-3879; an older revision has none
        helper = helper.group(0).replace("byte id", "int id") if helper else ""
        cpp.write_text(PRE + helper + alt.construct(src, r"^bool is_value_valid\(") + alt.construct(src, r"^void print_slavememberid\(uint16_t& value\)") + MAIN, encoding="utf-8-sig")
        cls.exe = compile_cpp(cpp, cpp.with_suffix(".exe"))
        if cls.exe is None:
            raise unittest.SkipTest("no C++ compiler")

    def flags(self, hb, legacy, kind=4):
        out = subprocess.run([str(self.exe), "%02x" % hb, str(int(legacy)), str(kind)], capture_output=True, text=True, check=True).stdout
        return dict(line.split("=", 1) for line in out.splitlines())

    def test_a_boiler_that_allows_pump_control_and_filling_says_on(self):
        r = self.flags(0x00, False)
        self.assertEqual((r["supports_pump_control"], r["supports_remote_water_filling"]), ("ON", "ON"))

    def test_each_bit_changes_its_own_name_only(self):
        for bit in range(8):
            r = self.flags(1 << bit, False)
            for i, name in enumerate(NEW):
                on = (i == bit) != (i in (4, 6))          # bits 4 and 6: a 1 means not allowed, not available
                self.assertEqual(r[name], "ON" if on else "OFF", "bit %d, %s" % (bit, name))
            self.assertEqual(r["slave_configuration"], format(1 << bit, "08b"))

    def test_the_names_of_1_x_give_the_bit_itself(self):
        for bit in range(8):
            r = self.flags(1 << bit, True)
            self.assertEqual([r[n] for n in OLD], ["ON" if i == bit else "OFF" for i in range(8)], "bit %d" % bit)
            self.assertNotIn("supports_pump_control", r)

    def test_an_answer_without_a_value_publishes_nothing(self):
        for kind in (6, 7):                               # Data-Invalid, Unknown-DataID
            for legacy in (False, True):
                self.assertEqual(self.flags(0x00, legacy, kind), {}, (kind, legacy))


CLEAN = r"""
#define STREAM_TOPIC_MAX 200
#define strlcpy_P strlcpy
struct HaDiscoveryContext { const char* mqttPubTopic; const char* haPrefix; const char* nodeId; };
static bool publishEmptyRetained(const char* t) { g_out.push_back(t); return true; }
"""
CLEAN_MAIN = r"""
int main(int argc, char** argv) {
  char t[STREAM_TOPIC_MAX];
  if (argc > 2) { if (!buildBinSensorDiscoveryTopic(t, sizeof t, "homeassistant", "otgw-1", argv[1], argv[2])) return 3; printf("%s\n", t); return 0; }
  HaDiscoveryContext ctx{ "OTGW/value/otgw-1", "homeassistant", "otgw-1" };
  clearRetiredSatEntities(ctx);
  for (auto& s : g_out) printf("%s\n", s.c_str());
  return 0;
}
"""


class TheOldEntityGoes(unittest.TestCase):
    """The rename: every form of the old retained config is emptied, no topic that the firmware still sends is."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.src = src = HA.read_text(encoding="utf-8").replace("\r\n", "\n")
        code = (sat.COMMON + CLEAN + sat.body(src, "static void sanitizeHaObjectId(char *s)") + "\n"
                + src[src.index("static bool buildBinSensorDiscoveryTopic("):].split("\n}\n", 1)[0] + "\n}\n"
                + sat.segment(src, "struct RetiredSatEntity {", "void clearRetiredSatEntities(")
                + sat.body(src, "void clearRetiredSatEntities(const HaDiscoveryContext &ctx)") + CLEAN_MAIN)
        cls.exe = sat.build(cls.tmp.name, "clean", code)
        if not cls.exe:
            raise unittest.SkipTest("no C++ compiler")
        cls.emptied = set(sat.run(cls.exe))

    def config(self, label, device):                      # the topic as the firmware builds it; device "" is the legacy topology
        return sat.run(self.exe, label, device)[0]

    def rows(self):                                       # label name -> text, and the labels of the MsgID 3 rows: alias (new naming) or not
        text = dict(re.findall(r'^const char (ha_lbl_\w+)\[\]\s+PROGMEM = "([^"]+)";', self.src, re.M))
        return [(text[lbl], flag) for flag, lbl in re.findall(r"^    \{\s*3, (\w+),\s*(ha_lbl_\w+),", self.src, re.M)]

    def test_every_form_of_the_old_config_and_the_old_topic_is_emptied(self):
        want = {self.config("supports_remote_reset", d) for d in ("boiler", "", "thermostat")} | {"OTGW/value/otgw-1/supports_remote_reset"}
        self.assertEqual(len(want), 4)
        self.assertEqual(want - self.emptied, set())

    def test_nothing_that_is_still_sent_is_emptied(self):
        labels = {lbl for lbl, _ in self.rows()}
        self.assertLessEqual({"supports_remote_water_filling", "remote_water_filling_function"}, labels)
        for lbl in labels:
            for device in ("boiler", ""):
                self.assertNotIn(self.config(lbl, device), self.emptied)
            self.assertNotIn("OTGW/value/otgw-1/" + lbl, self.emptied)

    def test_the_entities_are_the_topics_that_are_published(self):
        rows = self.rows()
        self.assertEqual({lbl for lbl, flag in rows if flag == "MQTT_HA_FLAG_IS_HA_CORE_ALIAS"}, set(NEW) - {"heat_cool_mode_control"})
        self.assertLessEqual(set(OLD), {lbl for lbl, flag in rows if flag != "MQTT_HA_FLAG_IS_HA_CORE_ALIAS"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
