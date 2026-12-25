#!/usr/bin/env python3
"""TASK-3833: every gateway makes its telemetry ID at boot, also without PSRAM and without remote telemetry.

Before, only remoteTelemetryIdentity() made the ID, and it ran only when the upload or a recording started: a board without PSRAM
never had one. This test compiles the REAL remoteTelemetrySetup(), remoteTelemetryIdentity(), remoteTelemetryApplyResetId() and (when
present) remoteTelemetryMakeId(), cut from RemoteTelemetryDevice.h, against a small key store that can fail, and "boots" it.
Stand-ins: the hash (the formula has its own test, test_remote_telemetry_id_not_from_mac.py), the store, the random source.
NOT covered: the real NVS and a real board (bench: .76 without PSRAM, .63 keeps its ID).
OTGW_RTEL_DEVICE_H points at an older copy of RemoteTelemetryDevice.h for the red run.
Run: python tests/test_remote_telemetry_id_at_boot_3833.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hostcc  # noqa: E402  (tests/hostcc.py picks the compiler)

FW = HERE.parent / "src" / "OTGW-firmware"
DEVICE_H = Path(os.environ.get("OTGW_RTEL_DEVICE_H", FW / "RemoteTelemetryDevice.h"))

PRELUDE = r"""
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <string>
#include <map>
#define PSTR(s) (s)
#define F(s) (s)
#define snprintf_P snprintf
#define DebugTf(...) ((void)0)
#define DebugTln(x) (g_log = (x))
static const char *g_log = "";
static size_t cpy(char *d, const char *s, size_t n) { snprintf(d, n, "%s", s); return strlen(s); }
#define strlcpy cpy
// The store. g_read / g_write: 0 = that access fails with an error. It survives a "boot".
static std::map<std::string, std::string> g_nvs;
static bool g_open = true, g_read = true, g_write = true;
static int g_writes = 0;
typedef int esp_err_t; typedef int nvs_handle_t;
enum { ESP_OK = 0, ESP_FAIL = -1, ESP_ERR_NVS_NOT_FOUND = 0x1102, NVS_READWRITE = 1 };
static esp_err_t nvs_open(const char *ns, int, nvs_handle_t *h) { *h = 1; return g_open && !strcmp(ns, "telemetry") ? ESP_OK : ESP_FAIL; }
static void nvs_close(nvs_handle_t) {}
static esp_err_t nvs_get_blob(nvs_handle_t, const char *k, void *b, size_t *n) {
  if (!g_read) return ESP_FAIL;
  auto it = g_nvs.find(k);
  if (it == g_nvs.end()) return ESP_ERR_NVS_NOT_FOUND;
  if (it->second.size() > *n) return ESP_FAIL;
  *n = it->second.size(); memcpy(b, it->second.data(), *n); return ESP_OK;
}
static esp_err_t nvs_set_blob(nvs_handle_t, const char *k, const void *b, size_t n) {
  if (!g_write) return ESP_FAIL;
  g_nvs[k] = std::string((const char *)b, n); g_writes++; return ESP_OK;
}
static esp_err_t nvs_commit(nvs_handle_t) { return g_write ? ESP_OK : ESP_FAIL; }
struct Preferences {
  bool begin(const char *, bool) { return g_open; }
  void end() {}
  bool remove(const char *k) { return g_write && g_nvs.erase(k) > 0; }
  size_t getString(const char *k, char *v, size_t n) {     // the length counts the NUL
    auto it = g_nvs.find(k);
    if (!g_read || it == g_nvs.end() || it->second.size() + 1 > n) return 0;
    memcpy(v, it->second.c_str(), it->second.size() + 1); return it->second.size() + 1;
  }
  size_t putString(const char *k, const char *v) { if (!g_write) return 0; g_nvs[k] = v; g_writes++; return strlen(v); }
  size_t getBytes(const char *k, void *b, size_t n) { return nvs_get_blob(1, k, b, &n) == ESP_OK ? n : 0; }
  size_t putBytes(const char *k, const void *b, size_t n) { return nvs_set_blob(1, k, b, n) == ESP_OK ? n : 0; }
};
static void mbedtls_sha256(const uint8_t *in, size_t n, uint8_t *out, int) {
  uint32_t h = 2166136261u;
  for (size_t i = 0; i < n; i++) h = (h ^ in[i]) * 16777619u;
  for (int i = 0; i < 32; i++) { h = h * 1664525u + 1013904223u; out[i] = (uint8_t)(h >> 24); }
}
static uint32_t g_rand = 1;
static uint32_t platformHardwareRandom() { g_rand = g_rand * 1664525u + 1013904223u; return g_rand; }
static void platformGetMacAddress(uint8_t *mac) { for (int i = 0; i < 6; i++) mac[i] = (uint8_t)(i + 1); }
static int g_scrub = 0, g_starts = 0, g_opt = 2;
static void remoteTelemetryScrubWordsInit() { g_scrub++; }
static char remoteTelemetryUid[18] = "", remoteTelemetrySecret[33] = "";
#define REMOTE_TELEMETRY_DEFAULT_HOST "host.invalid"
static struct { char host[64]; } remoteTelemetryCfg;
static void remoteTelemetryReadConfig() {}
static uint8_t remoteTelemetryOptIn() { return (uint8_t)g_opt; }
static void remoteTelemetryIdentity();
static void remoteTelemetryStart() { g_starts++; remoteTelemetryIdentity(); }
static volatile bool remoteTelemetryResetIdPending = false;
static bool g_forget = true;                                     // TASK-3835: can the registered release be cleared?
static std::string g_saltAtForget;                               // the ID part that was stored at that moment
namespace statshare { static esp_err_t forgetReported() { g_saltAtForget = g_nvs.count("idsalt") ? g_nvs["idsalt"] : ""; return g_forget ? ESP_OK : ESP_FAIL; } }
"""

MAIN = r"""
static void boot() { remoteTelemetryUid[0] = remoteTelemetrySecret[0] = 0; g_scrub = g_starts = g_writes = 0; remoteTelemetrySetup(); }
static void show(const char *name) {
  printf("%s uid=%s salt=%d secret=%d ram=%d starts=%d scrub=%d writes=%d keys=%d\n", name, remoteTelemetryUid[0] ? remoteTelemetryUid : "-",
         (int)g_nvs.count("idsalt"), (int)g_nvs.count("secret"), remoteTelemetrySecret[0] ? 1 : 0, g_starts, g_scrub, g_writes, (int)g_nvs.size());
}
static void fresh() { g_nvs.clear(); g_open = g_read = g_write = true; g_opt = 2; }
static void reset() { remoteTelemetryResetIdPending = true; remoteTelemetryApplyResetId(); }
int main() {
  fresh(); boot(); show("never1"); boot(); show("never2");                       // never chosen, also what a board without PSRAM does
  g_opt = 0; boot(); show("off"); g_opt = 1; boot(); show("on1"); std::string s = remoteTelemetrySecret; boot(); show("on2");
  printf("secretsame x=%d\n", s == remoteTelemetrySecret);
  g_opt = 0; boot(); show("offagain");
  { const std::string old = g_nvs["idsalt"]; reset(); printf("order old=%d\n", !old.empty() && g_saltAtForget == old); }
  show("reset"); printf("secretnew x=%d\n", s != g_nvs["secret"]); boot(); show("resetboot");
  { const std::string sec = g_nvs["secret"], salt = g_nvs["idsalt"]; g_forget = false; reset(); show("noforget");
    printf("noforgetsame x=%d\n", sec == g_nvs["secret"] && salt == g_nvs["idsalt"]); g_forget = true; }
  g_write = false; reset(); show("resetro"); g_write = true; boot(); show("resetroboot");      // nothing could be removed: the old ID stays
  fresh(); boot(); show("half0");
  fresh(); g_write = false; boot(); show("ro1"); boot(); show("ro2"); g_opt = 1; boot(); show("roon"); g_write = true; g_opt = 2; boot(); show("rogood");
  g_read = false; boot(); show("noread"); g_read = true; boot(); show("noreadafter");          // the stored salt is not overwritten
  fresh(); g_open = false; boot(); show("noopen");
  return 0;
}
"""


def cut(text, head):
    i = text.find(head)
    return "" if i < 0 else text[i:text.index("\n}\n", i) + 3]


def run(text):
    """Compile and run the real functions of this copy; {name: {field: value}}, or None without a host compiler."""
    text = text.replace("\r\n", "\n")
    pol = (FW / "RemoteTelemetryPolicy.h").read_text(encoding="utf-8").replace("\r\n", "\n")
    i = pol.index("static const size_t TELEMETRY_ID_LEN")
    src = PRELUDE + "namespace rtel {\n" + pol[i:pol.index("\n}\n", i) + 3] + "}\n"
    for head in ("static bool remoteTelemetryMakeId() {", "static void remoteTelemetryIdentity() {",
                 "static void remoteTelemetryApplyResetId() {", "void remoteTelemetrySetup() {"):
        src += cut(text, head)
    work = Path(tempfile.mkdtemp(prefix="id3833_"))
    try:
        (work / "main.cpp").write_text(src + MAIN, encoding="utf-8")
        exe = hostcc.compile_cpp(work / "main.cpp", work / "t.exe", std="c++20")
        if exe is None:
            return None
        out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout
        return {ln.split()[0]: dict(kv.split("=") for kv in ln.split()[1:]) for ln in out.splitlines()}
    finally:
        shutil.rmtree(work, ignore_errors=True)


class IdAtBoot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = DEVICE_H.read_text(encoding="utf-8")
        cls.r = run(cls.text)

    def setUp(self):
        if self.r is None:
            self.skipTest("no host C++ compiler")

    def uid(self, name):
        return self.r[name]["uid"]

    def test_1_an_id_after_a_boot_without_telemetry(self):
        self.assertRegex(self.uid("never1"), r"^[a-z2-7]{10}$")

    def test_2_the_id_stays_the_same(self):
        for name in ("never2", "off", "on1", "on2", "offagain"):
            self.assertEqual(self.uid(name), self.uid("never1"), name)
        self.assertEqual(self.r["never2"]["writes"], "0", "a later boot writes nothing")

    def test_3_the_id_starts_nothing_and_makes_no_secret(self):
        for name in ("never1", "never2", "off"):
            r = self.r[name]
            self.assertEqual((r["secret"], r["ram"], r["starts"], r["scrub"], r["keys"]), ("0", "0", "0", "0", "1"), name)

    def test_4_telemetry_still_gets_its_secret_and_scrub_words(self):
        self.assertEqual((self.r["on1"]["secret"], self.r["on1"]["ram"], self.r["on1"]["scrub"]), ("1", "1", "1"))
        self.assertEqual(self.r["secretsame"]["x"], "1")

    def test_5_a_store_that_cannot_be_written_or_opened_gives_an_empty_id(self):
        for name in ("ro1", "ro2", "roon", "noopen"):
            self.assertEqual((self.uid(name), self.r[name]["ram"]), ("-", "0"), name)
        self.assertRegex(self.uid("rogood"), r"^[a-z2-7]{10}$")

    def test_6_a_salt_that_cannot_be_read_is_not_replaced(self):
        self.assertEqual(self.uid("noread"), "-")
        self.assertEqual(self.uid("noreadafter"), self.uid("rogood"))

    def test_7_a_new_id_changes_the_id_and_the_secret(self):
        self.assertNotIn(self.uid("reset"), ("-", self.uid("never1")))
        self.assertEqual(self.r["secretnew"]["x"], "1")
        self.assertEqual(self.uid("resetboot"), self.uid("reset"))

    def test_8_a_reset_that_cannot_write_keeps_page_and_store_equal(self):
        self.assertEqual(self.uid("resetro"), self.uid("noforget"))
        self.assertEqual(self.uid("resetroboot"), self.uid("noforget"))

    def test_8b_the_registered_release_goes_first(self):
        """TASK-3835: a new ID must never exist next to the release that the old ID registered."""
        self.assertEqual(self.r["order"]["old"], "1", "the release is cleared while the old ID is still there")
        self.assertEqual(self.uid("noforget"), self.uid("reset"), "no new ID when the release cannot be cleared")
        self.assertEqual(self.r["noforgetsame"]["x"], "1")

    def test_9_setup_calls_it_once_on_every_board(self):
        ino = (FW / "OTGW-firmware.ino").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"^\s*remoteTelemetrySetup\(\);", ino, re.M)), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
