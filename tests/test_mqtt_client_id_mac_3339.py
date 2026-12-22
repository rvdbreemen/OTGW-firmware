#!/usr/bin/env python3
"""TASK-3339: the MQTT client id and the fallback AP name are built from the eFuse MAC, not from the WiFi interface.

A boot that runs on the wire skips startWiFi(). The station interface then never exists and WiFi.macAddress() leaves the
buffer at zero, so two such gateways on one broker would share one client id and keep throwing each other off.
startAPFallback() had the same source with an uninitialised buffer. The test cuts the REAL lines that build the id
(MQTTstuff.ino) and the REAL startAPFallback() (networkStuff.ino) and runs them with a station that does not exist.
Not proven here: that the station MAC equals the eFuse MAC on a unit, so that the id of a WiFi unit stays the same.
Run: python tests/test_mqtt_client_id_mac_3339.py   (OTGW_MQTT_INO / OTGW_NET_INO point at other copies)
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

MQTT = Path(os.environ.get("OTGW_MQTT_INO", REPO / "src" / "OTGW-firmware" / "MQTTstuff.ino"))
NET = Path(os.environ.get("OTGW_NET_INO", REPO / "src" / "OTGW-firmware" / "networkStuff.ino"))

PROG = r"""
#include <cstdio>
#include <cstdint>
#include <cstring>
#define PSTR(s) (s)
#define snprintf_P snprintf
#define MQTT_NAME_DEFAULT "OTGW"
enum { WIFI_AP_STA = 3 };
static char g_ap[40];
struct {
  uint8_t* macAddress(uint8_t* mac) { return mac; }   // no station interface: nothing is written
  void mode(int) {}
  void softAP(const char* ssid, const char*) { snprintf(g_ap, sizeof(g_ap), "%s", ssid); }
} WiFi;
static void platformGetMacAddress(uint8_t* mac) { const uint8_t m[6] = {2, 0, 0, 0x11, 0x22, 0x33}; memcpy(mac, m, 6); }
#define strlcpy(d, s, n) snprintf(d, n, "%s", s)
template <class... A> static void DebugTf(A...) {}
struct { struct { char sAPSSID[33]; bool bAPFallback; } net; } state;
static char MQTTclientId[40];
@@AP@@
static void clientId() {
@@CODE@@
}
int main() {
  clientId(); startAPFallback();
  printf("%s %s\n", MQTTclientId, g_ap);
}
"""


class ClientId(unittest.TestCase):
    def test_names_without_a_station_interface(self):
        src = MQTT.read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.search(r"^ *uint8_t mac\[6\]\{0\};\n.*?^ *snprintf_P\(MQTTclientId,[^\n]*\n", src, re.M | re.S)
        self.assertIsNotNone(m, "the lines that build the client id were not found")
        ap = re.search(r"^static void startAPFallback\(\) \{\n.*?^\}\n", NET.read_text(encoding="utf-8").replace("\r\n", "\n"),
                       re.M | re.S)
        self.assertIsNotNone(ap, "startAPFallback() was not found")
        with tempfile.TemporaryDirectory() as d:
            cpp = Path(d) / "id.cpp"
            cpp.write_text(PROG.replace("@@CODE@@", m.group(0)).replace("@@AP@@", ap.group(0)), encoding="utf-8")
            exe = compile_cpp(cpp, Path(d) / ("id.exe" if os.name == "nt" else "id"))
            if exe is None:
                self.skipTest("no host C++ compiler")
            out = subprocess.run([str(exe)], capture_output=True, text=True).stdout.strip()
        self.assertEqual(out, "OTGW020000112233 OTGW-112233")


if __name__ == "__main__":
    unittest.main(verbosity=2)
