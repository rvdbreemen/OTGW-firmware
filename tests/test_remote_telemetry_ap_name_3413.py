#!/usr/bin/env python3
"""TASK-3413 (finding of the TASK-3010 AC5 scan; Robert 2026-12-11 chose 'A: finding'): the remote telemetry recorder masks the
fallback WiFi AP's own name.

The name is 'OTGW-' plus the last three MAC bytes in hex (startAPFallback() in networkStuff.ino) and is logged in clear:
  networkStuff.ino   WiFi AP: fallback started SSID=[OTGW-xxxxxx] ...
  networkStuff.ino   AP-Fallback active: OTGW-xxxxxx
  OTGW-firmware.ino  WiFi: running in AP fallback mode, SSID=[OTGW-xxxxxx]
  restAPI.ino        a REST body field "ssid" with the AP name
TASK-3010 AC5 on build 2.0.0-beta.574+46af8c8 found 4 raw 'fallback started' lines on 1 of 4 units: the word list of the recorder
(remoteTelemetryScrubWords) held the joined SSID and the AP password, not the AP name.

This test compiles the REAL word list, remoteTelemetryScrubWordsInit() and remoteTelemetryScrub() / remoteTelemetryPrepareBody()
(RemoteTelemetryDevice.h) with the REAL localRecording.h, runs the init that the recorder runs before its first record, and scrubs
the lines above. The name must not remain; the text around it stays. A mutant with the wrong MAC bytes must leak (the test can fail).
Old-vs-fix: red on origin/dev 3973d0c24 (no AP name word), green on the fix.
Run: python tests/test_remote_telemetry_ap_name_3413.py
"""
import os
import re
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
AP = "OTGW-21B4F8"          # 'OTGW-' + mac[3], mac[4], mac[5] in upper-case hex, as networkStuff.ino builds it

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
#define HOME_ASSISTANT_DISCOVERY_PREFIX "homeassistant"
struct { char sHostname[41]; struct { char sBroker[65], sUser[41], sTopTopic[41], sUniqueid[41], sHaprefix[41]; } mqtt; struct { char sHostname[65]; } ntp;
         struct { char sPresetSyncTopic[65], sBleMAC[18], sBleMac[SAT_BLE_MAX_ROSTER][18]; } sat; }
  settings = {"kelder-otgw", {"", "", "OTGW", "", "homeassistant"}, {""}, {""}};
"""

MAIN = r"""
static void out(const char *tag, char *s) { remoteTelemetryScrub(s, strlen(s), true); printf("%s|%s\n", tag, s); }
int main() {
  remoteTelemetryScrubWordsInit();             // what the recorder init runs before its first record
  char started[] = "WiFi AP: fallback started SSID=[OTGW-21B4F8] IP=192.168.4.1 pass=otgw1234";
  char active[]  = "         AP-Fallback active: OTGW-21B4F8";
  char mode[]    = "WiFi: running in AP fallback mode, SSID=[OTGW-21B4F8]";
  char both[]    = "OTGW-21B4F8 and again OTGW-21B4F8";
  char other[]   = "OTGW-firmware 2.0.0 topic OTGW/value/x/otgw-firmware/uptime";
  out("started", started);
  out("active", active);
  out("mode", mode);
  out("both", both);
  out("other", other);
  char body[] = "{\"ssid\":\"OTGW-21B4F8\",\"ip\":\"192.168.4.1\"}";
  remoteTelemetryPrepareBody(body, strlen(body));   // a REST body as it enters the record
  printf("body|%s\n", body);
  return 0;
}
"""


def extract(src, head, end="\n}\n"):
    i = src.index(head)
    return src[i:src.index(end, i) + len(end)]


def build_and_run(mutate=None):
    dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
    # the words, remoteTelemetryScrubWords(), remoteTelemetryScrub() and the Prepare helpers, up to the tee code
    words = dev[dev.index("static char remoteTelemetrySsid[33]"):dev.index("static void remoteTelemetryTeeChunkLocked(")]
    refresh = extract(dev, "static void remoteTelemetryRefreshSettingWords() {")
    init = extract(dev, "static void remoteTelemetryScrubWordsInit() {")
    if mutate:
        old, new = mutate
        assert old in init, "mutation point moved: " + old
        init = init.replace(old, new)
    tmp = tempfile.TemporaryDirectory()
    try:
        cpp = Path(tmp.name) / "scrub.cpp"
        cpp.write_text(PRE.replace("@LOCALREC@", (SRC / "localRecording.h").as_posix()) + words + refresh + init + MAIN, encoding="utf-8")
        exe = compile_cpp(cpp, Path(tmp.name) / ("scrub.exe" if os.name == "nt" else "scrub"))
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        return dict(line.split("|", 1) for line in out.strip().splitlines())
    finally:
        tmp.cleanup()


class ApNameMasked(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = build_and_run()
        for k, v in cls.rows.items():
            print(f"  {k}: {v}")

    def assertNoApName(self, text):
        self.assertNotIn(AP.lower(), text.lower(), "AP name")
        self.assertNotIn("21b4f8", text.lower(), "the three MAC bytes of the AP name")

    def test_a_the_fallback_started_line(self):
        r = self.rows["started"]
        self.assertNoApName(r)
        self.assertIn("WiFi AP: fallback started SSID=[", r, "the text around the name stays readable")
        self.assertNotIn("otgw1234", r, "the AP password stays masked (pin of what was already masked)")

    def test_b_the_other_places_that_print_the_name(self):
        self.assertNoApName(self.rows["active"])
        self.assertIn("AP-Fallback active:", self.rows["active"])
        self.assertNoApName(self.rows["mode"])
        self.assertIn("running in AP fallback mode", self.rows["mode"])

    def test_c_every_occurrence_in_one_line(self):
        self.assertNoApName(self.rows["both"])
        self.assertIn(" and again ", self.rows["both"])

    def test_d_a_rest_body_field(self):
        b = self.rows["body"]
        self.assertNoApName(b)
        self.assertIn('"ssid"', b)

    def test_e_neighbours_stay_readable(self):
        o = self.rows["other"]
        self.assertIn("OTGW-firmware 2.0.0", o, "the product name is not the AP name")
        self.assertIn("OTGW/value/x/otgw-firmware/uptime", o, "the factory topic prefix is not the AP name")


class ApNameMutants(unittest.TestCase):
    def test_wrong_mac_bytes_leak_so_the_test_can_fail(self):
        rows = build_and_run(('PSTR("OTGW-%02X%02X%02X"), mac[3], mac[4], mac[5]', 'PSTR("OTGW-%02X%02X%02X"), mac[0], mac[1], mac[2]'))
        self.assertIn(AP, rows["started"], "a name built from the wrong bytes must leave the real name in the line")


class FormulaDrift(unittest.TestCase):
    def test_recorder_and_startAPFallback_build_the_same_name(self):
        net = (SRC / "networkStuff.ino").read_text(encoding="utf-8")
        dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")
        pat = re.compile(r'PSTR\("(OTGW-%02X%02X%02X)"\),\s*(mac\[3\],\s*mac\[4\],\s*mac\[5\])')
        a, b = pat.search(net), pat.search(dev)
        self.assertTrue(a, "startAPFallback() no longer builds the name this way: update the recorder word")
        self.assertTrue(b, "the recorder word does not build the name the way startAPFallback() does")
        self.assertEqual(a.groups(), b.groups())


if __name__ == "__main__":
    unittest.main(verbosity=2)
