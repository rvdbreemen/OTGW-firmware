"""TASK-2901: the remote telemetry recorder's NVS secret survives a reboot.

Bench .63, 2026-11-19 (poc.13): every boot after the first enrollment got 409 "uid enrolled with another secret"
and a 24 h backoff. Preferences::getString(key, buf, maxLen) returns nvs_get_str's length INCLUDING the NUL
(framework-arduinoespressif32 libraries/Preferences/src/Preferences.cpp:476-495), so remoteTelemetryIdentity()'s check
against sizeof(secret) - 1 failed on every boot and a new secret replaced the enrolled one.

The test compiles the REAL remoteTelemetryIdentity() (cut from src/OTGW-firmware/RemoteTelemetryDevice.h) against a Preferences
stub with the same return convention, runs it for two boots and checks the second boot keeps the secret.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402  (tests/hostcc.py picks the compiler)

ROOT = Path(__file__).resolve().parents[1]
DEVICE_H = ROOT / "src" / "OTGW-firmware" / "RemoteTelemetryDevice.h"

PRELUDE = r"""
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <string>
#include <map>
#define PSTR(s) (s)
#define snprintf_P snprintf
static std::map<std::string, std::string> g_nvs;   // survives a "reboot": only the globals below are reset
static int g_puts = 0;
static uint32_t g_rand = 0x12345678u;
// TASK-3833: the salt is read and written with the nvs_* calls, the secret with Preferences; one store.
typedef int esp_err_t; typedef int nvs_handle_t;
enum { ESP_OK = 0, ESP_ERR_NVS_NOT_FOUND = 0x1102, NVS_READWRITE = 1 };
#define DebugTf(...) ((void)0)
static esp_err_t nvs_open(const char *, int, nvs_handle_t *h) { *h = 1; return ESP_OK; }
static void nvs_close(nvs_handle_t) {}
static esp_err_t nvs_commit(nvs_handle_t) { return ESP_OK; }
static esp_err_t nvs_get_blob(nvs_handle_t, const char *k, void *b, size_t *n) {
  auto it = g_nvs.find(k);
  if (it == g_nvs.end()) return ESP_ERR_NVS_NOT_FOUND;
  *n = it->second.size(); memcpy(b, it->second.data(), *n); return ESP_OK;
}
static esp_err_t nvs_set_blob(nvs_handle_t, const char *k, const void *b, size_t n) { g_nvs[k] = std::string((const char *)b, n); g_puts++; return ESP_OK; }
struct Preferences {
  bool begin(const char *, bool) { return true; }
  void end() {}
  // nvs_get_str semantics: the length counts the NUL terminator; 0 on a missing key or a too small buffer.
  size_t getString(const char *key, char *value, size_t maxLen) {
    auto it = g_nvs.find(key);
    if (it == g_nvs.end()) return 0;
    size_t len = it->second.size() + 1;
    if (len > maxLen) return 0;
    memcpy(value, it->second.c_str(), len);
    return len;
  }
  size_t putString(const char *key, const char *value) { g_nvs[key] = value; g_puts++; return strlen(value); }
  // nvs_get_blob semantics: the stored length, 0 on a missing key or a wrong size.
  size_t getBytes(const char *key, void *buf, size_t maxLen) {
    auto it = g_nvs.find(key);
    if (it == g_nvs.end() || it->second.size() != maxLen) return 0;
    memcpy(buf, it->second.data(), maxLen);
    return maxLen;
  }
  size_t putBytes(const char *key, const void *buf, size_t len) { g_nvs[key] = std::string((const char *)buf, len); g_puts++; return len; }
};
// Not SHA-256: a stand-in with the same shape. This test is about the stored secret; the ID maths has its own test.
static void mbedtls_sha256(const uint8_t *in, size_t n, uint8_t *out, int) {
  uint32_t h = 2166136261u;
  for (size_t i = 0; i < n; i++) h = (h ^ in[i]) * 16777619u;
  for (int i = 0; i < 32; i++) { h = h * 1664525u + 1013904223u; out[i] = (uint8_t)(h >> 24); }
}
static void remoteTelemetryScrubWordsInit() {}
static void platformGetMacAddress(uint8_t *mac) { const uint8_t m[6] = {0xac, 0x27, 0x6e, 0xce, 0x45, 0xd8}; memcpy(mac, m, 6); }
static uint32_t platformHardwareRandom() { g_rand = g_rand * 1664525u + 1013904223u; return g_rand; }
static char remoteTelemetryUid[18] = "";   // holds the 10-character telemetry ID
static char remoteTelemetrySecret[33] = "";
"""

MAIN = r"""
int main() {
  remoteTelemetryIdentity();                                   // first boot: no secret yet, one is made and stored
  std::string first = remoteTelemetrySecret, firstUid = remoteTelemetryUid;
  memset(remoteTelemetrySecret, 0, sizeof(remoteTelemetrySecret));    // reboot: RAM is gone, NVS stays
  remoteTelemetryIdentity();
  printf("len %zu same %d puts %d uid %s uidsame %d\n", first.size(), first == remoteTelemetrySecret ? 1 : 0, g_puts, remoteTelemetryUid, firstUid == remoteTelemetryUid ? 1 : 0);
  return 0;
}
"""


def policy_source():
    """The REAL rtel::telemetryIdFromDigest() (RemoteTelemetryPolicy.h), in its namespace, for the identity under test."""
    pol = (DEVICE_H.parent / "RemoteTelemetryPolicy.h").read_text(encoding="utf-8").replace("\r\n", "\n")
    i = pol.index("static const size_t TELEMETRY_ID_LEN")
    return "namespace rtel {\n" + pol[i:pol.index("\n}\n", i) + 3] + "}\n"


def identity_source(text):
    start = text.index("static bool remoteTelemetryMakeId() {")     # TASK-3833: the ID part, then the rest
    return text[start:text.index("\n}\n", text.index("static void remoteTelemetryIdentity() {")) + 3]


def run(device_text):
    """Two boots of the given RemoteTelemetryDevice.h's remoteTelemetryIdentity(); returns the printed fields, None
    without a host compiler."""
    work = Path(tempfile.mkdtemp(prefix="crid_"))
    try:
        (work / "main.cpp").write_text(PRELUDE + policy_source() + identity_source(device_text) + MAIN, encoding="utf-8")
        exe = hostcc.compile_cpp(work / "main.cpp", work / "t.exe", std="c++20")
        if exe is None:
            return None
        out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout.split()
        return dict(zip(out[0::2], out[1::2]))
    finally:
        shutil.rmtree(work, ignore_errors=True)


class SecretSurvivesReboot(unittest.TestCase):
    def test_second_boot_keeps_the_enrolled_secret(self):
        r = run(DEVICE_H.read_text(encoding="utf-8"))
        if r is None:
            self.skipTest("no host C++ compiler")
        self.assertEqual(r["len"], "32")
        self.assertRegex(r["uid"], r"^[a-z2-7]{10}$")     # the telemetry ID, never otgw-<MAC>
        self.assertEqual(r["uidsame"], "1", r)            # and the same ID on the second boot
        self.assertEqual(r["same"], "1", r)
        self.assertEqual(r["puts"], "2", r)      # salt and secret, each made and stored once, never again


if __name__ == "__main__":
    # python tests/test_remote_telemetry_identity_secret.py <RemoteTelemetryDevice.h>: run another copy (red run on the old code).
    if len(sys.argv) > 1:
        print(run(Path(sys.argv[1]).read_text(encoding="utf-8")))
    else:
        unittest.main()
