#!/usr/bin/env python3
"""TASK-3030: no own MAC and no hostname in any remote-telemetry record, by behaviour, from the first record on.

.63 soak end of 464a188 (otgw-bench-tester, OTGW-field-data/bench-63/2026-11-22_464a188-soak-end/privacy-counts.txt):
the decoded recording held the own MAC as 12 hex (device uid otgw-<MAC12>, setting MQTTuniqueid) and the hostname 122
times (121 mqtt_pub of otgw-firmware/hostname, 1 setting). Upload and local download carry the same records (ADR-268).
Robert 2026-11-21: no IP, MAC, SSID, BSSID, name or e-mail in PocketBase; Robert 'A' 2026-11-22 (DM
1573975272397733991): the hostname stays out. This test is the guard for that decision (TASK-2937).

This test compiles the REAL scrub words, remoteTelemetryScrubWordsInit() and remoteTelemetryScrub()
(RemoteTelemetryDevice.h) with the REAL localRecording.h, runs the init the recorder runs before its first record (no
telemetry loop has run), and then scrubs or redacts what a record carries:
  a  an MQTT publish of otgw-firmware/hostname (topic with the MAC12, payload the hostname)
  b  a debug line with the MAC with colons (both cases), bare (both cases), an IPv4 address and the hostname
  c  the settings MQTTuniqueid (otgw-<MAC12>) and hostname through diagRedactSetting
None of the MAC (any form), the hostname or the IP may remain. Red on the code before TASK-3030: no
remoteTelemetryScrubWordsInit (the hostname was only filled by the first telemetry loop) = compile error.
Run: python tests/test_remote_telemetry_no_mac_hostname.py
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

SRC = Path(os.environ.get("RTEL_SRC", HERE.parent / "src" / "OTGW-firmware"))
MAC = bytes.fromhex("1020ba21b4f8")
HOST = "kelder-otgw"

PRE = r"""
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include "@LOCALREC@"
#define PSTR(s) s
#define snprintf_P snprintf
static size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
static const uint8_t g_mac[6] = {0x10, 0x20, 0xba, 0x21, 0xb4, 0xf8};
void platformGetMacAddress(uint8_t *m) { memcpy(m, g_mac, 6); }
#define strcmp_P strcmp
static int g_lockStub;
static int *remoteTelemetryLock = &g_lockStub;
static bool platformMutexLock(int *, int) { return true; }
static void platformMutexUnlock(int *) {}
static const size_t REMOTE_TELEMETRY_LOCK_WAIT_MS = 10;
#define SAT_BLE_MAX_ROSTER 8
static int DallasrealDeviceCount = 0; static struct { uint8_t addr[8]; } DallasrealDevice[16];   // TASK-3820: the wired sensors, none here
#define HOME_ASSISTANT_DISCOVERY_PREFIX "homeassistant"   // TASK-3135 AC4 R1: the recorder reads the factory prefix and masks only a user's own
struct { char sHostname[41]; struct { char sBroker[65], sUser[41], sTopTopic[41], sUniqueid[41], sHaprefix[41]; } mqtt; struct { char sHostname[65]; } ntp;
         struct { char sPresetSyncTopic[65], sBleMAC[18], sBleMac[SAT_BLE_MAX_ROSTER][18]; } sat; }   // R2: the user-chosen preset-sync topic
  settings = {"kelder-otgw", {"", "", "OTGW", "", "homeassistant"}, {""}, {""}};
"""

MAIN = r"""
static void out(const char *tag, char *s) { remoteTelemetryScrub(s, strlen(s), true); printf("%s|%s\n", tag, s); }
int main() {
  remoteTelemetryScrubWordsInit();             // what the recorder init runs before its first record
  char topic[] = "OTGW/value/otgw-1020ba21b4f8/otgw-firmware/hostname";
  char payload[] = "kelder-otgw";
  char dbg[] = "WiFi 10:20:ba:21:b4:f8 / 10:20:BA:21:B4:F8 bare 1020ba21b4f8 1020BA21B4F8 ip 192.168.1.61 host kelder-otgw";
  out("topic", topic);
  out("payload", payload);
  out("dbg", dbg);
  char red[64];
  diagRedactSetting("MQTTuniqueid", "otgw-1020ba21b4f8", red, sizeof(red)); out("set_uid", red);
  diagRedactSetting("hostname", "kelder-otgw", red, sizeof(red)); out("set_host", red);
  return 0;
}
"""


def extract(src, head, end="\n}\n"):
    i = src.index(head)
    return src[i:src.index(end, i) + len(end)]


class NoMacHostname(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        # the words + remoteTelemetryScrubWords() + remoteTelemetryScrub(), up to the MQTT/REST prepare helpers
        words = dev[dev.index("static char remoteTelemetrySsid[33]"):dev.index("// An MQTT publish or command / a REST body as it enters the record")]
        refresh = extract(dev, "static void remoteTelemetryRefreshSettingWords() {")
        init = extract(dev, "static void remoteTelemetryScrubWordsInit() {")
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "scrub.cpp"
        cpp.write_text(PRE.replace("@LOCALREC@", (SRC / "localRecording.h").as_posix()) + words + refresh + init + MAIN,
                       encoding="utf-8")
        exe = compile_cpp(cpp, Path(cls.tmp.name) / ("scrub.exe" if os.name == "nt" else "scrub"))
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        cls.rows = dict(line.split("|", 1) for line in out.strip().splitlines())
        for k, v in cls.rows.items():
            print(f"  {k}: {v}")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def assertClean(self, text):
        low = text.lower()
        self.assertNotIn(MAC.hex(), low, "bare MAC")
        self.assertNotIn(":".join(f"{b:02x}" for b in MAC), low, "MAC with colons")
        self.assertNotIn(HOST, low, "hostname")
        self.assertNotIn("192.168.1.61", text, "IPv4")

    def test_a_mqtt_publish_of_the_hostname(self):
        self.assertClean(self.rows["topic"])
        self.assertClean(self.rows["payload"])
        self.assertIn("otgw-firmware", self.rows["topic"], "the rest of the topic stays readable")

    def test_b_debug_line(self):
        self.assertClean(self.rows["dbg"])
        self.assertIn("WiFi", self.rows["dbg"])

    def test_c_settings(self):
        self.assertClean(self.rows["set_uid"])
        self.assertClean(self.rows["set_host"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
