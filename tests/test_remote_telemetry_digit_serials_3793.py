#!/usr/bin/env python3
"""TASK-3793: a sensor serial number with only digits is removed from the diagnostic text, a counter or a time stamp is not.

Compiles the REAL filter of localRecording.h with the REAL word list and Prepare helpers of RemoteTelemetryDevice.h, and the REAL
satBLEMacToCompact() of MQTTstuff.ino, which writes the BLE address as the topics carry it. Settings hold one pinned and one listed sensor.

removed    16 digits that are a 1-wire ROM address (family code and Dallas CRC8), 12 digits that are a BLE sensor in the settings;
           each in a debug line, an MQTT topic and an MQTT value; also counted when the filter only looks (mask off)
stays      counters and time stamps of 12, 13 and 16 digits, also a 16 digit number that starts with a family code
setting    the REAL remoteTelemetryEvSetting(): SATsensorarea0..3 hold such a number and send only "set" or "empty"; other numbers stay
known gap  a BLE sensor that is no longer in the settings: 12 digits cannot be told from a counter
Mutants: no CRC rule, no family code, no CRC compare, no compact BLE form, the list not passed, no word for the room sensor setting. Each must turn its own case red.
The first, the fourth and the last are the old behaviour. All numbers are invented.
Run: python tests/test_remote_telemetry_digit_serials_3793.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402
import test_remote_telemetry_ap_name_3413 as ap  # noqa: E402

ROMS = ("1051819093786553", "2275749118625239", "2807924402685965")     # family 10, 22, 28 with a right CRC8
LISTED, PINNED, GONE = "104050607080", "203040506070", "304050607080"
STAY = ("123456789012", "179663874100", "1796638741000", "1796638741000000", "2807924402685966", "2812345678901234",
        "1751819093786553")


def colons(mac):
    return ":".join(mac[i:i + 2] for i in range(0, 12, 2))


def crc8(data):
    c = 0
    for x in data:
        for _ in range(8):
            c = (c >> 1) ^ (0x8C if (c ^ x) & 1 else 0)
            x >>= 1
    return c


MAIN = r"""
#define BLE_MAC_COMPACT_SIZE 13
#define MQTTDebugTf(...)
@COMPACT@
static const bool remoteTelemetryActive = true;
static const size_t REMOTE_TELEMETRY_EV_TEXT_MAX = 256;
namespace rtel { enum { EV_SETTING = 20 }; static const char *locationWireName(const char *f) { return f; } }
struct RemoteTelemetryEv {                      // the event as text: what leaves the gateway
  void textz(const char *s) { printf("%s|", s); }
  void send(int) { printf("\n"); }
};
@EVSETTING@
int main() {
  remoteTelemetryScrubWordsInit();
  strlcpy(settings.sat.sBleMAC, "@PINNED@", 18);
  strlcpy(settings.sat.sBleMac[7], "@LISTED@", 18);     // the last slot: the whole list must be passed
  char line[256];
  while (fgets(line, sizeof line, stdin)) {
    line[strcspn(line, "\r\n")] = 0;
    char *t = line + 2;
    if (line[0] == 'D') { remoteTelemetryScrub(t, strlen(t), true); printf("%s\n", t); }
    if (line[0] == 'L') printf("%u\n", (unsigned)remoteTelemetryScrub(t, strlen(t), false));
    if (line[0] == 'C') { char out[BLE_MAC_COMPACT_SIZE]; satBLEMacToCompact(t, out, sizeof out); printf("%s\n", out); }
    if (line[0] == 'S') { char *v = strchr(t, '|'); *v++ = 0; remoteTelemetryEvSetting(t, v); }
    if (line[0] == 'M') {
      char *v = strchr(t, '|'); *v++ = 0;
      char val[REMOTE_TELEMETRY_MQTT_VAL_CAP]; strlcpy(val, v, sizeof val);
      size_t n = strlen(val);
      remoteTelemetryPrepareMqtt(false, t, val, n);
      printf("%s|%.*s\n", t, (int)n, val);
    }
  }
  return 0;
}
"""

CRC_RULE = " || (n == 16 && diagIsRomAddress(buf + i))"
FAMILY = "    if (i == 0 && b != 0x10 && b != 0x22 && b != 0x28 && b != 0x3B && b != 0x42) return false;\n"
CRC_CMP = "    if (i == 7) return b == crc;"
COMPACT = "size_t found = wl == 17 ? diagScrubCompactMac(buf, len, word, mask) : 0;"
AREA = ', "sensorarea"'
LIST = "for (size_t i = 0; i < SAT_BLE_MAX_ROSTER; i++) w[n++] = settings.sat.sBleMac[i];"


class DigitSerials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = cls.build("real")

    @classmethod
    def build(cls, name, old=None, new=""):
        src = {f: (ap.SRC / f).read_text(encoding="utf-8").replace("\r\n", "\n")
               for f in ("localRecording.h", "RemoteTelemetryDevice.h", "MQTTstuff.ino")}
        if old:
            hits = [f for f in src if old in src[f]]
            assert len(hits) == 1 and src[hits[0]].count(old) == 1, "mutation point moved: " + old
            src[hits[0]] = src[hits[0]].replace(old, new)
        d = Path(cls.tmp.name) / name
        d.mkdir()
        (d / "localRecording.h").write_text(src["localRecording.h"], encoding="utf-8")
        dev = src["RemoteTelemetryDevice.h"]
        words = dev[dev.index("static char remoteTelemetrySsid[33]"):dev.index("static void remoteTelemetryTeeChunkLocked(")]
        main = (MAIN.replace("@PINNED@", colons(PINNED)).replace("@LISTED@", colons(LISTED))
                .replace("@COMPACT@", ap.extract(src["MQTTstuff.ino"], "void satBLEMacToCompact("))
                .replace("@EVSETTING@", ap.extract(dev, "void remoteTelemetryEvSetting(const char *field, const char *value) {")))
        cpp = d / "t.cpp"
        cpp.write_text("#include <cctype>\n" + ap.PRE.replace("@LOCALREC@", (d / "localRecording.h").as_posix()) + words
                       + ap.extract(dev, "static void remoteTelemetryRefreshSettingWords() {")
                       + ap.extract(dev, "static void remoteTelemetryScrubWordsInit() {") + main, encoding="utf-8")
        exe = compile_cpp(cpp, d / ("t.exe" if os.name == "nt" else "t"))
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        return exe

    def go(self, lines, exe=None):
        out = subprocess.run([str(exe or self.exe)], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True,
                             timeout=60).stdout.splitlines()
        self.assertEqual(len(out), len(lines), out)
        return out

    def forms(self, num):
        return ["D Sensor device no[0] addr[%s] TempC: 21.5" % num, "D " + num, "M OTGW/value/x/%s|21.5" % num,
                "M homeassistant/sensor/x_ble_%s_temp/config|{\"uniq_id\":\"x_ble_%s_temp\"}" % (num, num)]

    def left(self, num, exe=None):
        return [o for o in self.go(self.forms(num), exe) if num in o]

    def test_the_sample_rom_addresses_are_what_the_library_accepts(self):
        self.assertEqual(crc8(bytes.fromhex("021CB801000000")), 0xA2)      # the worked example of Maxim application note 27
        for r in ROMS:
            self.assertEqual(crc8(bytes.fromhex(r[:14])), int(r[14:], 16), r)

    def test_a_wired_sensor_with_only_digits_is_removed(self):
        for r in ROMS:
            self.assertEqual(self.left(r), [], r)

    def test_a_known_ble_sensor_with_only_digits_is_removed(self):
        for mac in (LISTED, PINNED):
            self.assertEqual(self.go(["C " + colons(mac)]), [mac])         # the form the topics carry
            self.assertEqual(self.left(mac), [], mac)

    def test_the_text_around_the_number_and_its_length_stay(self):
        self.assertEqual(self.go(["D addr[%s] TempC: 21.5" % ROMS[2], "M sat/ble/%s/temp|21.5" % LISTED]),
                         ["addr[%s] TempC: 21.5" % ("*" * 16), "sat/ble/%s/temp|21.5" % ("*" * 12)])

    def test_the_filter_also_counts_them_when_it_only_looks(self):
        got = [int(x) for x in self.go(["L " + ROMS[2], "L " + LISTED, "L uptime 179663874100"])]
        self.assertTrue(got[0] > 0 and got[1] > 0 and got[2] == 0, got)

    def test_counters_and_time_stamps_stay_readable(self):
        for num in STAY:
            self.assertEqual(len(self.left(num)), 4, num)

    def test_a_number_inside_a_longer_one_stays_readable(self):
        self.assertEqual(self.go(["D 9" + LISTED, "D " + LISTED + "9", "D 9" + ROMS[2]]), ["9" + LISTED, LISTED + "9", "9" + ROMS[2]])

    def test_the_setting_of_a_room_sensor_never_sends_the_number(self):
        for key in ["SATsensorarea%d" % i for i in range(4)] + ["satsensorarea0"]:
            for num in ROMS + ("28FF641E8216C3A1", colons(PINNED)):
                self.assertEqual(self.go(["S %s|%s" % (key, num)]), [key + "|set|"], num)
            self.assertEqual(self.go(["S %s|" % key]), [key + "|empty|"])
        for i in ("", "0", "7"):
            self.assertEqual(self.go(["S SATblemac%s|%s" % (i, PINNED)]), ["SATblemac%s|set|" % i])

    def test_other_settings_with_a_number_are_still_sent(self):
        for key, val in (("SATareaweight0", "1.5"), ("SATmultiareacount", "2"), ("MQTTbrokerPort", "1883"), ("GPIOSENSORSinterval", "20")):
            self.assertEqual(self.go(["S %s|%s" % (key, val)]), ["%s|%s|" % (key, val)])

    def test_known_gap_a_ble_sensor_that_left_the_list_stays_readable_without_colons(self):
        self.assertEqual(len(self.left(GONE)), 4)
        self.assertNotIn(colons(GONE), self.go(["D seen " + colons(GONE)])[0])     # with colons it is always removed

    def test_mutants(self):
        self.assertTrue(self.left(ROMS[2], self.build("m_nocrcrule", CRC_RULE)))
        self.assertTrue(self.left(LISTED, self.build("m_nocompact", COMPACT, "size_t found = 0;")))
        self.assertTrue(self.left(LISTED, self.build("m_nolist", LIST)))
        self.assertEqual(self.go(["S SATsensorarea0|" + ROMS[2]], self.build("m_noarea", AREA)), ["SATsensorarea0|%s|" % ROMS[2]])
        self.assertLess(len(self.left("2812345678901234", self.build("m_nocmp", CRC_CMP, "    if (i == 7) return true;"))), 4)
        num = next("17%012d" % k + "%02X" % crc8(bytes.fromhex("17%012d" % k)) for k in range(500)
                   if ("%02X" % crc8(bytes.fromhex("17%012d" % k))).isdigit())      # right CRC, no family code: a time stamp by chance
        self.assertEqual(len(self.left(num)), 4, num)
        self.assertEqual(self.left(num, self.build("m_nofamily", FAMILY)), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
