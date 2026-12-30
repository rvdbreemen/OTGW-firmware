#!/usr/bin/env python3
"""TASK-3835 (ADR-401) and TASK-3955 (ADR-431): what the gateway stores and answers about its registration.

Compiles the REAL src/OTGW-firmware/StatisticsShare.h, the REAL postStatistics() (cut from restAPI.ino) and the REAL JSON reader
(cut from jsonStuff.ino) against a small NVS stand-in that can fail, and "boots" it a number of times.
The wiring (setup, loop, new telemetry ID, order in postSettings(), keys in the settings answer) is checked in the source text.
NOT covered: the real NVS, the two tasks at the same moment, a real board (bench).
OTGW_FW_DIR points at another copy of src/OTGW-firmware for a red run.
Run: python tests/test_statistics_share_3835.py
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

FW = Path(os.environ.get("OTGW_FW_DIR", HERE.parent / "src" / "OTGW-firmware"))

NVS_H = r"""
#pragma once
#include <cstdint>
#include <cstring>
#include <map>
#include <string>
typedef int esp_err_t; typedef int nvs_handle_t;
enum { ESP_OK = 0, ESP_FAIL = -1, ESP_ERR_NVS_NOT_FOUND = 0x1102, ESP_ERR_NVS_INVALID_LENGTH = 0x110c };
enum { NVS_READONLY = 0, NVS_READWRITE = 1 };
inline std::map<std::string, std::string> g_nvs;                 // survives a "boot"; empty = the namespace does not exist
inline bool g_open = true, g_read = true, g_write = true, g_commit = true;
inline std::string g_badread, g_badwrite;                        // TASK-3955: only this key fails
inline int g_left = -1;                                          // so many writes still land, then the power is gone; -1 = no limit
inline int g_writes = 0, g_rw = 0;                               // g_rw: opens for writing; the real one creates the namespace then
inline esp_err_t nvs_open(const char *ns, int mode, nvs_handle_t *h) {
  *h = mode; if (mode == NVS_READWRITE) g_rw++;
  if (!g_open || strcmp(ns, "statistics")) return ESP_FAIL;
  return mode == NVS_READONLY && g_nvs.empty() ? ESP_ERR_NVS_NOT_FOUND : ESP_OK;
}
inline void nvs_close(nvs_handle_t) {}
inline esp_err_t nvs_get_u8(nvs_handle_t, const char *k, uint8_t *v) {
  if (!g_read || g_badread == k) return ESP_FAIL;
  auto it = g_nvs.find(k); if (it == g_nvs.end()) return ESP_ERR_NVS_NOT_FOUND;
  *v = (uint8_t)it->second[0]; return ESP_OK;
}
inline esp_err_t nvs_get_str(nvs_handle_t, const char *k, char *v, size_t *n) {
  if (!g_read) return ESP_FAIL;
  auto it = g_nvs.find(k); if (it == g_nvs.end()) return ESP_ERR_NVS_NOT_FOUND;
  if (it->second.size() + 1 > *n) return ESP_ERR_NVS_INVALID_LENGTH;
  *n = it->second.size() + 1; memcpy(v, it->second.c_str(), *n); return ESP_OK;
}
inline esp_err_t put(nvs_handle_t h, const char *k, const std::string &v) {
  if (!g_write || h != NVS_READWRITE || g_badwrite == k || g_left == 0) return ESP_FAIL;
  if (g_left > 0) g_left--;
  g_nvs[k] = v; g_writes++; return ESP_OK;
}
inline esp_err_t nvs_set_u8(nvs_handle_t h, const char *k, uint8_t v) { return put(h, k, std::string(1, (char)v)); }
inline esp_err_t nvs_set_str(nvs_handle_t h, const char *k, const char *v) { return put(h, k, v); }
inline esp_err_t nvs_erase_key(nvs_handle_t h, const char *k) {
  if (!g_write || h != NVS_READWRITE) return ESP_FAIL;
  return g_nvs.erase(k) ? ESP_OK : ESP_ERR_NVS_NOT_FOUND;
}
inline esp_err_t nvs_commit(nvs_handle_t) { return g_commit ? ESP_OK : ESP_FAIL; }
"""

PRELUDE = r"""
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <string>
#define PSTR(s) (s)
#define PROGMEM
struct __FlashStringHelper;
#define F(s) ((const __FlashStringHelper *)(s))
typedef const char *PGM_P;
#define strcmp_P strcmp
#include "StatisticsShare.h"
#define strlen_P strlen
#define strncmp_P strncmp
#define strncpy_P strncpy
#define memcpy_P memcpy
#define pgm_read_byte(p) (*(const uint8_t *)(p))
struct String { std::string s; const char *c_str() const { return s.c_str(); } };
static int strcasecmp_P(const char *a, const char *b) {
  for (;; a++, b++) { const int d = (*a | 32) - (*b | 32); if (d || !*a) return d; }
}
static std::string g_run = "2.0.0-beta.876+1a2b3c4";
#define _SEMVER_FULL g_run.c_str()
static int g_code; static std::string g_text;
static void sendApiError(int c, const __FlashStringHelper *m) { g_code = c; g_text = (const char *)m; }
static void webSend(int c, const __FlashStringHelper *, const char *b) { g_code = c; g_text = b; }
"""

MAIN = r"""
static void boot() {                                             // the RAM as after a restart, then setup()
  statshare::share = statshare::SHARE_UNREAD; statshare::reported = statshare::REPORTED_NONE; statshare::older[0] = 0;
  statshare::askShare = -1; statshare::askReported = false; g_writes = g_rw = 0;
  statshare::setup(_SEMVER_FULL);
}
static void show(const char *name) {
  statshare::Live l{_SEMVER_FULL};
  const char *s[] = {"off", "on", "never", "hidden"};
  printf("%s share=%s rep=%s writes=%d keys=%d rw=%d\n", name, s[l.share], l.reported[0] ? l.reported : "-", g_writes, (int)g_nvs.size(), g_rw);
}
static void post(const char *name, const char *field, const char *body) {
  g_code = 0; g_text = "";
  char v[201] = "";
  extractJsonField(body, F("value"), v, sizeof(v));
  const bool h = postStatistics(field, v, body);
  for (char &c : g_text) if (c == ' ') c = '_';
  printf("%s handled=%d code=%d text=%s\n", name, h, g_code, g_text.substr(0, 60).c_str());
}
static void sw(const char *v) { post("-", "statistics", (std::string("{\"name\":\"statistics\",\"value\":") + v + ",\"source\":\"card\"}").c_str()); }
static void rep(const char *v) { post("-", "statisticsreported", (std::string("{\"name\":\"statisticsreported\",\"value\":\"") + v + "\",\"source\":\"card\"}").c_str()); }
static void run() { statshare::loop(_SEMVER_FULL); }
static void raw(const char *k, int v) { g_nvs[k] = std::string(1, (char)v); }   // what another release left in NVS
static void fresh() { g_nvs.clear(); g_badread = g_badwrite = ""; g_left = -1; g_open = g_read = g_write = g_commit = true; g_run = "2.0.0-beta.876+1a2b3c4"; boot(); }
int main() {
  statshare::Live before{_SEMVER_FULL}; printf("unread share=%d\n", before.share);
  fresh(); show("new"); run(); show("newloop");
  sw("true"); show("asked"); run(); show("on"); boot(); show("onboot");
  rep("2.0.0-beta.876"); show("repasked"); run(); show("rep"); rep("2.0.0-beta.876+other"); run(); show("repagain"); boot(); show("repboot");
  g_run = "2.0.0-beta.880+9"; boot(); show("upgrade"); rep("2.0.0-beta.880"); run(); show("uprep");
  g_run = "2.0.0-beta.876+1a2b3c4"; boot(); show("downgrade");
  sw("false"); run(); show("off"); boot(); show("offboot"); g_run = "2.0.1+77"; boot(); show("offupgrade"); sw("false"); run(); show("offsame");
  fresh(); sw("true"); sw("false"); run(); show("last");
  // a posted copy of the settings answer, and other wrong posts
  fresh();
  post("dumpon", "statistics", "{\"name\":\"statistics\",\"value\":true}"); post("dumpoff", "statistics", "{\"name\":\"statistics\",\"value\":false}");
  post("dumprep", "statisticsreported", "{\"name\":\"statisticsreported\",\"value\":\"2.0.0-beta.876\"}");
  post("badsource", "statistics", "{\"name\":\"statistics\",\"value\":true,\"source\":\"prompt\"}");
  post("badvalue", "statistics", "{\"name\":\"statistics\",\"value\":\"maybe\",\"source\":\"card\"}");
  post("wrongrel", "statisticsreported", "{\"name\":\"statisticsreported\",\"value\":\"2.0.0-beta.875\",\"source\":\"card\"}");
  post("emptyrel", "statisticsreported", "{\"name\":\"statisticsreported\",\"value\":\"\",\"source\":\"card\"}");
  run(); show("afterbad");
  for (const char *s : {"wizard", "card", "settings"}) { fresh(); post(s, "statistics", (std::string("{\"name\":\"statistics\",\"value\":true,\"source\":\"") + s + "\"}").c_str()); run(); show((std::string("s") + s).c_str()); }
  post("other", "remotetelemetry", "{\"name\":\"remotetelemetry\",\"value\":true,\"source\":\"card\"}");
  // the store fails
  fresh(); g_write = false; sw("true"); run(); show("nowrite"); g_write = true; g_commit = false; sw("true"); run(); show("nocommit");
  fresh(); sw("true"); run(); g_write = false; sw("false"); run(); show("onnowrite"); rep("2.0.0-beta.876"); run(); show("repnowrite");
  fresh(); sw("false"); run(); g_read = false; boot(); show("noread"); sw("true"); rep("2.0.0-beta.876"); run(); show("noreadpost");
  g_read = true; boot(); show("noreadafter"); g_open = false; boot(); show("noopen");
  // a new telemetry ID
  fresh(); sw("true"); rep("2.0.0-beta.876"); run(); show("id0"); statshare::forgetReported(); show("id1"); boot(); show("id2");
  rep("2.0.0-beta.876"); statshare::forgetReported(); run(); show("idlate");
  rep("2.0.0-beta.876"); run(); g_write = false; statshare::forgetReported(); show("idnowrite");
  // TASK-3955: 2.0.1 and older store only "share"; o = that old answer, n = the new one
  for (int o = 0; o < 2; o++) {
    const std::string t = o ? "yes" : "no";
    fresh(); raw("share", o); g_nvs["reported"] = "2.0.1"; g_run = "2.0.2+5"; boot(); show(("old" + t).c_str()); run(); show(("old" + t + "loop").c_str());
    for (int n = 0; n < 2; n++) {
      const std::string u = t + (n ? "yes" : "no");
      fresh(); raw("share", o); boot(); sw(n ? "true" : "false"); run(); boot(); show(("new" + u).c_str());
      printf("key%s share=%d\n", u.c_str(), g_nvs["share"][0]);
      raw("share", 1 - n); boot(); show(("down" + u).c_str());                    // 2.0.1 stored the other answer
      raw("share", n); boot(); show(("same" + u).c_str());                        // 2.0.1 stored the same answer
      fresh(); raw("share", o); boot(); g_badwrite = "answer"; sw(n ? "true" : "false"); run(); show(("cut" + u).c_str());
      g_badwrite = ""; boot(); show(("cutboot" + u).c_str());
      fresh(); raw("share", o); boot(); g_left = 1; sw(n ? "true" : "false"); run(); g_left = -1; boot(); show(("power" + u).c_str());
      printf("powerkey%s share=%d\n", u.c_str(), g_nvs["share"][0]);
      fresh(); sw(o ? "true" : "false"); run(); g_badwrite = "answer"; sw(n ? "true" : "false"); run(); show(("half" + u).c_str());
      g_badwrite = ""; boot(); show(("halfboot" + u).c_str());                     // a second answer to the new question, half written
    }
    fresh(); raw("share", o); raw("answer", o); boot(); show(("earlier" + t).c_str());   // the answer to a question with a lower number
    fresh(); sw(o ? "true" : "false"); run(); g_badread = "answer"; boot(); show(("badmark" + t).c_str());
    g_badread = ""; boot(); show(("goodmark" + t).c_str());
  }
  return 0;
}
"""


def read(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def run():
    """{name: {field: value}}, or None without a host compiler."""
    js, rest = read("jsonStuff.ino"), read("restAPI.ino")
    scanner = js[js.index("// ==== host-testable JSON scanner: BEGIN"):js.index("// ==== host-testable JSON scanner: END")]
    a = rest.index("// ---- statistics post begin ----")
    work = Path(tempfile.mkdtemp(prefix="st3835_"))
    try:
        (work / "nvs.h").write_text(NVS_H, encoding="utf-8")
        shutil.copy(FW / "StatisticsShare.h", work)
        (work / "main.cpp").write_text(PRELUDE + scanner + rest[a:rest.index("// ---- statistics post end", a)] + MAIN, encoding="utf-8")
        exe = hostcc.compile_cpp(work / "main.cpp", work / "t.exe", std="c++20", includes=(work,))
        if exe is None:
            return None
        out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout
        return {ln.split()[0]: dict(kv.split("=", 1) for kv in ln.split()[1:]) for ln in out.splitlines()}
    finally:
        shutil.rmtree(work, ignore_errors=True)


class Share(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run()

    def setUp(self):
        if self.r is None:
            self.skipTest("no host C++ compiler")

    def st(self, name):
        return self.r[name]["share"], self.r[name]["rep"]

    def test_01_never_asked_and_nothing_written(self):
        for name in ("new", "newloop"):
            self.assertEqual(self.r[name], {"share": "never", "rep": "-", "writes": "0", "keys": "0", "rw": "0"}, name)

    def test_02_the_answer_changes_only_after_the_write(self):
        self.assertEqual(self.st("asked"), ("never", "-"))
        self.assertEqual(self.st("on"), ("on", "-"))
        self.assertEqual(self.st("onboot"), ("on", "-"))
        self.assertEqual(self.st("repasked"), ("on", "-"))

    def test_03_the_release_is_kept_without_the_hash(self):
        self.assertEqual(self.st("rep"), ("on", "2.0.0-beta.876"))
        self.assertEqual(self.r["repagain"]["writes"], self.r["rep"]["writes"], "the same release is not written twice")
        self.assertEqual(self.st("repboot"), ("on", "2.0.0-beta.876"))

    def test_04_an_upgrade_and_a_downgrade_show_the_older_report(self):
        self.assertEqual(self.st("upgrade"), ("on", "2.0.0-beta.876"))
        self.assertEqual(self.st("uprep"), ("on", "2.0.0-beta.880"))
        self.assertEqual(self.st("downgrade"), ("on", "2.0.0-beta.880"))

    def test_05_off_stays_off(self):
        for name in ("off", "offboot", "offupgrade", "offsame"):
            self.assertEqual(self.r[name]["share"], "off", name)
        self.assertEqual(self.r["offsame"]["writes"], "0", "the same answer is not written again")
        self.assertEqual(self.st("last"), ("off", "-"))

    def test_06_a_posted_copy_of_the_settings_changes_nothing(self):
        for name in ("dumpon", "dumpoff", "dumprep", "badsource"):
            self.assertEqual((self.r[name]["handled"], self.r[name]["code"]), ("1", "400"), name)
            self.assertIn("source", self.r[name]["text"])
        self.assertEqual(self.r["afterbad"], {"share": "never", "rep": "-", "writes": "0", "keys": "0", "rw": "0"})

    def test_07_wrong_values(self):
        self.assertEqual(self.r["badvalue"]["code"], "400")
        for name in ("wrongrel", "emptyrel"):
            self.assertEqual(self.r[name]["code"], "409", name)
            self.assertIn("not_the_release_that_runs_now", self.r[name]["text"])

    def test_08_the_three_screens_and_no_other_setting(self):
        for name in ("wizard", "card", "settings"):
            self.assertEqual(self.r[name]["code"], "200", name)
            self.assertEqual(self.r["s" + name]["share"], "on", name)
        self.assertEqual((self.r["other"]["handled"], self.r["other"]["code"]), ("0", "0"))

    def test_09_a_failed_write_keeps_the_old_answer(self):
        self.assertEqual(self.st("nowrite"), ("never", "-"))
        self.assertEqual(self.st("nocommit"), ("never", "-"))
        self.assertEqual(self.st("onnowrite"), ("on", "-"))
        self.assertEqual(self.st("repnowrite"), ("on", "-"))

    def test_10_an_unreadable_store_gives_no_question_and_no_report(self):
        self.assertEqual(self.r["unread"]["share"], "3", "before setup() read the store")
        for name in ("noread", "noreadpost", "noopen"):          # "hidden" = the settings answer has none of the three keys
            self.assertEqual(self.st(name), ("hidden", "-"), name)
            self.assertEqual(self.r[name]["writes"], "0", name)
        self.assertEqual(self.st("noreadafter"), ("off", "-"), "the earlier no is still there")

    def test_11_a_new_id_is_not_registered_yet(self):
        self.assertEqual(self.st("id0"), ("on", "2.0.0-beta.876"))
        for name in ("id1", "id2", "idlate"):
            self.assertEqual(self.st(name), ("on", "-"), name)
        self.assertEqual(self.st("idnowrite"), ("on", "2.0.0-beta.876"), "page and store stay equal")

    def test_12_an_answer_from_before_2_0_2_does_not_count(self):
        for name in ("oldyes", "oldno", "oldyesloop", "oldnoloop", "earlieryes", "earlierno"):
            self.assertEqual(self.r[name]["share"], "never", name)
            self.assertEqual(self.r[name]["writes"], "0", name)
        self.assertEqual(self.r["oldyes"]["rep"], "2.0.1", "the last registered release is not an answer and stays")

    def test_13_the_new_answer_stays_after_a_restart(self):
        for old in ("yes", "no"):
            for new, share in (("yes", "on"), ("no", "off")):
                self.assertEqual(self.r["new" + old + new]["share"], share, old + new)
                self.assertEqual(self.r["key" + old + new]["share"], "1" if new == "yes" else "0", "2.0.1 reads the last answer")

    def test_14_an_answer_changed_by_an_older_release_is_asked_again(self):
        for old in ("yes", "no"):
            for new, share in (("yes", "on"), ("no", "off")):
                self.assertEqual(self.r["down" + old + new]["share"], "never", old + new)
                self.assertEqual(self.r["same" + old + new]["share"], share, old + new)

    def test_15_a_half_written_answer_never_counts(self):
        for old, share in (("yes", "on"), ("no", "off")):
            for new in ("yes", "no"):
                self.assertEqual(self.r["cut" + old + new]["share"], "never", old + new)
                self.assertEqual(self.r["cutboot" + old + new]["share"], "never", old + new)
                self.assertEqual(self.r["half" + old + new]["share"], share, "the state in RAM changes only after both writes")
                self.assertEqual(self.r["halfboot" + old + new]["share"], share if old == new else "never", old + new)

    def test_15b_the_power_goes_after_the_first_write(self):
        """Whatever key is written first: the user is asked again, and 2.0.1 would follow the answer that was pressed."""
        for old in ("yes", "no"):
            for new in ("yes", "no"):
                self.assertEqual(self.r["power" + old + new]["share"], "never", old + new)
                self.assertEqual(self.r["powerkey" + old + new]["share"], "1" if new == "yes" else "0", old + new)

    def test_16_an_unreadable_mark_is_not_a_missing_one(self):
        for old, share in (("yes", "on"), ("no", "off")):
            self.assertEqual(self.r["badmark" + old]["share"], "hidden", old)
            self.assertEqual(self.r["goodmark" + old]["share"], share, old)


class Wiring(unittest.TestCase):
    def test_1_settings_answer(self):
        rest = read("restAPI.ino")
        m = re.search(r"if \(live->stats\.share != statshare::SHARE_UNREAD\) \{(.*?)\n  \}", rest, re.S)
        self.assertIsNotNone(m, "the keys are left out while the store is unread")
        self.assertEqual(re.findall(r'add\w+\(F\("(\w+)"\)', m.group(1)), ["statistics", "statisticsasked", "statisticsreported"])
        self.assertEqual(len(re.findall(r'F\("statistics(?:asked|reported)?"\)', rest)), 3)
        # TASK-3955: on only after a yes; never answered is off and not asked yet
        self.assertIn('addBool(F("statistics"), live->stats.share == statshare::SHARE_ON, "b");', m.group(1))
        self.assertIn('addBool(F("statisticsasked"), live->stats.share != statshare::SHARE_NEVER, "b");', m.group(1))

    def test_2_post_order(self):
        rest = read("restAPI.ino")
        body = rest[rest.index("\nvoid postSettings()"):rest.index("} // postSettings()")]
        order = [body.index(s) for s in ("isKnownSetting(field)", "if (postStatistics(field, newValue, body)) return;", "updateSetting(field, newValue);")]
        self.assertEqual(order, sorted(order))

    def test_3_setup_loop_and_new_id(self):
        ino = read("OTGW-firmware.ino")
        self.assertEqual(ino.count("statshare::setup(_SEMVER_FULL)"), 1)
        self.assertGreater(ino.index("statshare::setup("), ino.index("  remoteTelemetrySetup();"))
        self.assertEqual(ino.count("statshare::loop(_SEMVER_FULL)"), 1)
        dev = read("RemoteTelemetryDevice.h")
        body = dev[dev.index("static void remoteTelemetryApplyResetId() {"):dev.index("// ---- reset id end ----")]
        self.assertLess(body.index("statshare::forgetReported()"), body.index('prefs.remove("idsalt")'))

    def test_4_settings_ini_does_not_know_it(self):
        self.assertNotRegex(read("settingStuff.ino"), r'"statistics')


if __name__ == "__main__":
    unittest.main(verbosity=2)
