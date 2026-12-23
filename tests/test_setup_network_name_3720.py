#!/usr/bin/env python3
"""TASK-3720: the name of the setup network fits in a WiFi name (32 characters), whatever the hostname.

startWiFi() builds "<hostname>-<MAC>". The MAC with colons takes 17 characters, so a hostname above 14 characters gave
a name above 32. The Arduino core copies 32 bytes of it but passes the full length (AP.cpp, APClass::create()), and on
the bench that network did not appear.

The test cuts the REAL lines that build thisAP out of startWiFi(). It proves the name, not the radio.

Second part: the debug text is recorded for remote telemetry, and there the whole hostname is masked. A shortened
hostname does not match that word, so no debug line may print the name of the setup network. The test runs every REAL
debug line of networkStuff.ino that uses this name.
Old-vs-fix: OTGW_NET_INO points at another copy of networkStuff.ino; the one before the fix fails the long hostnames.
Run: python tests/test_setup_network_name_3720.py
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

INO = Path(os.environ.get("OTGW_NET_INO") or REPO / "src" / "OTGW-firmware" / "networkStuff.ino")
NET = INO.read_text(encoding="utf-8").replace("\r\n", "\n")
MAC = "A4:CF:12:21:B4:F8"
WIFI_NAME_MAX = 32   # IEEE 802.11: an SSID has 0 to 32 octets

PROG = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#define PSTR(s) (s)
#define snprintf_P snprintf
static void t_strlcpy(char *d, const char *s, size_t n) { snprintf(d, n, "%s", s); }
static void t_strlcat(char *d, const char *s, size_t n) { size_t l = strlen(d); if (l < n) snprintf(d + l, n - l, "%s", s); }
#define strlcpy t_strlcpy
#define strlcat t_strlcat
static void platformGetMacAddress(uint8_t *m) { const uint8_t a[6] = {0xA4, 0xCF, 0x12, 0x21, 0xB4, 0xF8}; memcpy(m, a, 6); }
struct Name { const char *s; const char *c_str() const { return s; } };
struct Portal { const char *ap; Name getConfigPortalSSID() { return {ap}; } };
#define F(s) (s)
#define DebugTf(...) (printf("LINE "), printf(__VA_ARGS__))
static void DebugTln(Name n) { printf("LINE %s\n", n.s); }
int main(int argc, char **argv) {
  for (int i = 1; i < argc; i++) {
    const char *hostname = argv[i];
@@BODY@@
    printf("%s\n", thisAP);
@@LINES@@
  }
  return 0;
}
"""


def run(hosts, lines=""):
    m = re.search(r'^  char thisAP\[.*?(?=^  DebugTln\(F\("\\nStart Wifi)', NET, re.S | re.M)
    if m is None:
        raise AssertionError("the code that builds thisAP was not found in startWiFi()")
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "t3720.cpp"
        cpp.write_text(PROG.replace("@@BODY@@", m.group(0)).replace("@@LINES@@", lines), encoding="utf-8")
        exe = compile_cpp(cpp, Path(d) / ("t3720.exe" if os.name == "nt" else "t3720"))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return subprocess.run([str(exe), *hosts], capture_output=True, text=True, check=True).stdout.splitlines()


def names(hosts):
    return dict(zip(hosts, run(hosts), strict=True))


class SetupNetworkName(unittest.TestCase):
    def test_short_hostnames_keep_their_name(self):
        hosts = ["OTGW2", "OTGW", "a", "zaphod63", "x" * 14]
        self.assertEqual(names(hosts), {h: f"{h}-{MAC}" for h in hosts})

    def test_long_hostnames_fit_and_keep_the_whole_mac(self):
        for host, name in names(["y" * 15, "zaphod-classic-s3", "z" * 40]).items():
            with self.subTest(host=host):
                self.assertEqual(name, f"{host[:14]}-{MAC}")
                self.assertLessEqual(len(name), WIFI_NAME_MAX)

    def test_no_debug_line_prints_the_shortened_hostname(self):
        lines = re.findall(r"^ *Debug\w*\(.*(?:thisAP|getConfigPortalSSID).*$", NET, re.M)
        self.assertTrue(lines, "no debug line about the setup network found: the pattern of this test is out of date")
        out = run(["zaphod-classic-s3"], "    Portal portal{thisAP}, *myWiFiManager = &portal; (void)myWiFiManager;\n" + "\n".join(lines))
        printed = [s for s in out if s.startswith("LINE ")]
        self.assertEqual(len(printed), len(lines), out)
        for s in printed:
            self.assertNotIn("zaphod", s)
            self.assertIn(MAC, s)   # the address is masked by its own pattern


if __name__ == "__main__":
    unittest.main(verbosity=2)
