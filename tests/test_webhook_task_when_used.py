#!/usr/bin/env python3
"""TASK-3690: when the webhook sender task (which also runs the SAT weather fetch) is created.

A board with PSRAM makes the task at boot. A board without PSRAM makes it at boot or later, only when the webhook or the
weather is switched on. A late start can fail for lack of memory: it is tried again after 60 s, device/info shows it, a
webhook change in that time is delivered afterwards, and the webhook and the weather do not use up each other's try.

Compiles the REAL functions from webhook.ino with stubs below them. NOT proven here: the heap that is saved, and a late
start on a real fragmented heap (bench).

OTGW_WEBHOOK_INO points at another copy of webhook.ino for the old-vs-fix run, for example the output of
`git show b7ab26411:src/OTGW-firmware/webhook.ino`.
Run: python tests/test_webhook_task_when_used.py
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
from test_ble_nopsram_refuse import function_body  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
WEBHOOK = Path(os.environ.get("OTGW_WEBHOOK_INO", FW / "webhook.ino"))

PROG = r"""
#include <cstdint>
#include <cstdio>
#include <cstring>
#define F(s) (s)
#define PSTR(s) (s)
#define DebugTln(x) ((void)0)
#define DebugTf(...) ((void)0)
#define WEBHOOK_QUEUE_DEPTH 2
#define OT_STATE_READ_LOCK_MS 10
#ifndef __GNUC__   // MSVC host: one thread, so a plain exchange stands in for the builtin
#define __ATOMIC_ACQ_REL 0
static bool __atomic_exchange_n(bool* p, bool v, int) { bool o = *p; *p = v; return o; }
#endif
typedef void* PlatformQueue; typedef void* PlatformTask;
struct WebhookJob { bool on; };
struct OTStateLock { explicit OTStateLock(int) {} ~OTStateLock() {} };
struct Hook { bool bEnabled; char sURLon[8]; char sURLoff[8]; }; struct Sat { bool bWeatherEnable; };
static struct { Hook webhook; Sat sat; } settings;
static uint32_t g_ms = 1000; static int g_queues, g_tasks, g_tries, g_sent; static bool g_noMem, g_psram, g_bit, g_lastSent;
static uint32_t millis() { return g_ms; }
static bool isUplinkUp() { return true; }
static uint32_t netLinkStamp() { return 0; }
static bool platformHasPsram() { return g_psram; }
static bool evalTriggerBit() { return g_bit; }
static PlatformQueue webhookQueue; static PlatformTask g_webhookTask; static int obj;
static bool webhookInitialized, webhookLastState, webhookRedeliver; static volatile bool webhookInFlight;
static PlatformQueue platformQueueCreate(int, size_t) { g_queues++; return &obj; }
static bool platformQueueSend(PlatformQueue, const void* p) { g_sent++; g_lastSent = ((const WebhookJob*)p)->on; return true; }
static void webhookTaskBody(void*) {}
static PlatformTask platformTaskCreatePinned(void (*)(void*), const char*, int, void*, int) {
  g_tries++; if (g_noMem) return nullptr; g_tasks++; return &obj; }
static bool buildWebhookJob(bool on, WebhookJob& j) { j.on = on; return true; }
@@FNS@@
static void hookOn() { settings.webhook.bEnabled = true; strcpy(settings.webhook.sURLon, "u"); }
static void weatherOn() { settings.sat.bWeatherEnable = true; }
static void boot() { startWebhookTask(); }   // the call in setup()
static bool is(const char* a, const char* b) { return strcmp(a, b) == 0; }

int main(int argc, char** argv) {
  const char* c = argc > 1 ? argv[1] : "";
  g_psram = strncmp(c, "psram_", 6) == 0;
  if (is(c, "psram_both_off") || is(c, "bare_both_off")) { boot(); evalWebhook(); printf("tasks=%d queues=%d", g_tasks, g_queues); }
  else if (is(c, "psram_boot_fails_then_webhook_on")) { g_noMem = true; boot(); printf("flag=%d ", webhookTaskStartFailed()); g_noMem = false;
    hookOn(); evalWebhook(); printf("tasks=%d flag=%d", g_tasks, webhookTaskStartFailed()); }
  else if (is(c, "bare_url_but_off"))    { strcpy(settings.webhook.sURLon, "u"); boot(); evalWebhook(); printf("tasks=%d", g_tasks); }
  else if (is(c, "bare_on_without_url")) { settings.webhook.bEnabled = true; boot(); evalWebhook(); printf("tasks=%d", g_tasks); }
  else if (is(c, "bare_webhook_at_boot")) { settings.webhook.bEnabled = true; strcpy(settings.webhook.sURLoff, "u"); boot(); boot(); printf("tasks=%d", g_tasks); }
  else if (is(c, "bare_weather_at_boot")) { weatherOn(); boot(); boot(); printf("tasks=%d", g_tasks); }
  else if (is(c, "bare_late_start")) { boot(); printf("boot=%d ", g_tasks); hookOn(); evalWebhook(); evalWebhook();
    printf("tasks=%d flag=%d", g_tasks, webhookTaskStartFailed()); }
  else if (is(c, "bare_late_fail_retry")) { boot(); hookOn(); g_noMem = true; evalWebhook(); evalWebhook();
    printf("tries=%d flag=%d test=%d ", g_tries, webhookTaskStartFailed(), testWebhook(true));
    g_noMem = false; g_ms += 59999; evalWebhook(); printf("at59999=%d ", g_tasks);
    g_ms += 1; evalWebhook(); evalWebhook(); bool t = testWebhook(true);
    printf("at60000=%d queues=%d flag=%d test=%d sent=%d", g_tasks, g_queues, webhookTaskStartFailed(), t, g_sent); }
  else if (is(c, "bare_flag_clears_when_off")) { boot(); hookOn(); g_noMem = true; evalWebhook(); printf("on=%d ", webhookTaskStartFailed());
    settings.webhook.bEnabled = false; printf("off=%d", webhookTaskStartFailed()); }
  else if (is(c, "bare_change_during_failure")) { boot(); hookOn(); g_noMem = true; evalWebhook();      // start state: off
    g_bit = true; evalWebhook(); printf("during=%d ", g_sent);
    g_noMem = false; g_ms += 60000; evalWebhook(); evalWebhook(); printf("after=%d on=%d", g_sent, g_lastSent); }
  else if (is(c, "bare_change_and_back")) { boot(); hookOn(); g_noMem = true; evalWebhook();
    g_bit = true; evalWebhook(); g_bit = false; evalWebhook();
    g_noMem = false; g_ms += 60000; evalWebhook(); evalWebhook(); printf("tasks=%d sent=%d", g_tasks, g_sent); }
  else if (is(c, "bare_weather_try_after_webhook_fail")) { boot(); hookOn(); weatherOn(); g_noMem = true; evalWebhook();
    g_noMem = false; g_ms += 1000; bool w = startWebhookTask(); printf("weather=%d tries=%d", w, g_tries); }
  else if (is(c, "bare_webhook_try_after_weather_fail")) { boot(); hookOn(); weatherOn(); g_noMem = true; startWebhookTask();
    g_noMem = false; g_ms += 1000; evalWebhook(); printf("tasks=%d tries=%d", g_tasks, g_tries); }
  else if (is(c, "bare_test_route_starts_nothing")) { weatherOn(); bool t = testWebhook(true); printf("test=%d tasks=%d sent=%d", t, g_tasks, g_sent); }
  else return 9;
  return 0;
}
"""

EXPECT = {
    "psram_both_off": "tasks=1 queues=1",                       # as before TASK-3690
    "psram_boot_fails_then_webhook_on": "flag=0 tasks=1 flag=0",
    "bare_both_off": "tasks=0 queues=0",
    "bare_url_but_off": "tasks=0",
    "bare_on_without_url": "tasks=0",
    "bare_webhook_at_boot": "tasks=1",
    "bare_weather_at_boot": "tasks=1",
    "bare_late_start": "boot=0 tasks=1 flag=0",
    "bare_late_fail_retry": "tries=1 flag=1 test=0 at59999=0 at60000=1 queues=1 flag=0 test=1 sent=1",
    "bare_flag_clears_when_off": "on=1 off=0",
    "bare_change_during_failure": "during=0 after=1 on=1",
    "bare_change_and_back": "tasks=1 sent=0",
    "bare_weather_try_after_webhook_fail": "weather=1 tries=2",
    "bare_webhook_try_after_weather_fail": "tasks=1 tries=2",
    "bare_test_route_starts_nothing": "test=0 tasks=0 sent=0",
}


def text(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def webhook():
    return WEBHOOK.read_text(encoding="utf-8").replace("\r\n", "\n")


def build(src, d):
    """Compile the harness around src. Functions the old code does not have get a stand-in, so it fails on behaviour."""
    consts = re.findall(r"^#define WEBHOOK_TASK_RETRY_MS[^\n]*|^static (?:bool|uint32_t)\s+g_webhookTask(?:FailMs|StartFailed)\b[^\n]*", src, re.M)
    sigs = ("bool webhookTaskAvailable()", "bool webhookTaskNeeded()", "bool webhookTaskStartFailed()", "bool startWebhookTask()",
            "static bool webhookTaskReady()", "bool testWebhook(bool testOn)", "void evalWebhook()")
    fns = {s: function_body(src, s + " {") for s in sigs}
    if not fns["bool webhookTaskStartFailed()"]:
        fns["bool webhookTaskStartFailed()"] = "static bool webhookTaskStartFailed() { return false; }"
    missing = [s for s in sigs if not fns[s] and s != "static bool webhookTaskReady()"]
    assert not missing, missing
    cpp = Path(d) / "w.cpp"
    cpp.write_text(PROG.replace("@@FNS@@", "\n".join(consts + [fns[s] for s in sigs])), encoding="utf-8")
    exe = compile_cpp(cpp, Path(d) / "w.exe")
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    return exe


def run(exe, case):
    return subprocess.run([str(exe), case], capture_output=True, text=True, check=True, timeout=60).stdout.strip()


class Compiled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = build(webhook(), cls.tmp.name)

    def test_every_case(self):
        for case, want in EXPECT.items():
            with self.subTest(case=case):
                self.assertEqual(run(self.exe, case), want)

    def mutant(self, old, new, case):
        src = webhook()
        self.assertEqual(src.count(old), 1, old)
        with tempfile.TemporaryDirectory() as d:
            self.assertNotEqual(run(build(src.replace(old, new), d), case), EXPECT[case])

    def test_mutant_psram_board_waits_too_goes_red(self):
        self.mutant("if (!platformHasPsram() && !webhookTaskNeeded()) return false;", "if (!webhookTaskNeeded()) return false;", "psram_both_off")

    def test_mutant_always_at_boot_goes_red(self):
        self.mutant("if (!platformHasPsram() && !webhookTaskNeeded()) return false;", "", "bare_both_off")

    def test_mutant_change_without_task_is_latched_goes_red(self):
        self.mutant("  if (!taskReady) return;\n", "  if (!taskReady) { webhookLastState = bitState; return; }\n", "bare_change_during_failure")


class Source(unittest.TestCase):
    def test_the_header_declares_what_webhook_ino_defines(self):
        # The harness above compiles without OTGW-firmware.h: a void/bool mismatch passed it and broke the build of 03c9cb576.
        header, src = text("OTGW-firmware.h"), webhook()
        for name in ("testWebhook", "evalWebhook", "startWebhookTask", "webhookTaskNeeded", "webhookTaskAvailable", "webhookTaskStartFailed"):
            with self.subTest(function=name):
                decl = re.findall(r"^(\w+ " + name + r"\([^)]*\));", header, re.M)
                self.assertEqual(decl, re.findall(r"^(\w+ " + name + r"\([^)]*\)) \{", src, re.M))
                self.assertEqual(len(decl), 1)

    def test_only_loop_side_code_starts_the_task(self):
        users = {p.name for p in FW.glob("*.ino") if "startWebhookTask()" in text(p.name)}
        self.assertEqual(users, {"OTGW-firmware.ino", "SATweather.ino", "webhook.ino"})   # never restAPI.ino (async_tcp)

    def test_setup_starts_it_after_the_settings_are_read(self):
        s = text("OTGW-firmware.ino")
        self.assertLess(s.index("\n  readSettings("), s.index("\n  startWebhookTask();"))

    def test_the_rest_route_reports_a_missing_task(self):
        s = text("restAPI.ino")
        i = s.index("if (!testWebhook(isOn)) {")
        self.assertIn("sendApiError(503", s[i:i + 400])
        self.assertIn("sendApiError(409", s[i:i + 400])

    def test_device_info_shows_the_failed_start_from_the_snapshot(self):
        s = text("restAPI.ino")
        self.assertEqual(s.count("webhookTaskStartFailed()"), 1)      # read once per request, never in the emit closure
        self.assertIn("snap->webhookTaskFailed = webhookTaskStartFailed();", s)
        self.assertIn('je.field(F("webhook_task_failed"), snap->webhookTaskFailed);', s)

    def test_the_heap_line_shows_the_stack_low_point(self):
        fn = function_body(text("helperStuff.ino"), "void logHeapStats() {")
        self.assertIn("wh_stack_free=%ld", fn)
        self.assertIn('platformIpcStackHighWater("webhook")', fn)
        self.assertIn('webhookTaskBody, "webhook", 8192', text("webhook.ino"))   # the name the lookup needs


if __name__ == "__main__":
    unittest.main(verbosity=2)
