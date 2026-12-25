#!/usr/bin/env python3
"""TASK-1604 (TASK-1471 R1, R2): the weather GET runs on a worker task, and the PIC refresh
stops after a failed update check. TASK-1669: that worker is the persistent webhook sender task,
not a task created and deleted per fetch (which lost ~132 B of heap per fetch).

The code under test is NOT re-implemented here. The compiled tests cut the real weather parser, the
WeatherResult scratch struct and the worker/handoff/scheduler block (weatherFetchWork ..
weatherLoop) out of src/OTGW-firmware/SATweather.ino and compile them on the host with stubs: a fake
HTTPClient/WiFiClient over a byte buffer, a webhookTaskAvailable() stub that records each worker request
(the test runs weatherWorkerPoll() by hand, so "worker" and "loop" interleave deterministically), a
controllable millis() and heap level.

Source tests (no compiler needed):
  S1 http.GET() exists only in weatherFetchWork(); the loop-path functions never call it
  S2 weatherFetchWork() sets a connect timeout of at most 2000 ms
  S3 the weather code creates and deletes no task per fetch (TASK-1669); the webhook sender task
     calls weatherWorkerPoll() in its loop
  S4 R2: refreshpic() returns after an empty checkforupdatepic() answer, before any GET
Compiled tests:
  C1 handoff: nothing is written to state.sat.weather before the loop task consumes the result;
     consuming applies it once and a second consume is a no-op (idempotent)
  C2 busy guard: no second worker while one runs or while its result is unconsumed
  C3 heap CRITICAL: no worker is started
  C4 failure path and first-fetch backoff (60 s, 120 s) keep working through the handoff
  C5 no worker task available: counts one fetch error and leaves the state IDLE

OTGW_SATWEATHER_INO / OTGW_CORE_INO point at another copy (for example the output of
`git show HEAD:src/OTGW-firmware/SATweather.ino`) for the old-vs-fix run.

Run: python tests/test_weather_worker_handoff.py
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
from test_weather_stream_tail import make_json  # noqa: E402

WEATHER_INO = Path(os.environ.get("OTGW_SATWEATHER_INO", REPO / "src" / "OTGW-firmware" / "SATweather.ino"))
CONTROL_INO = REPO / "src" / "OTGW-firmware" / "SATcontrol.ino"
CORE_INO = Path(os.environ.get("OTGW_CORE_INO", REPO / "src" / "OTGW-firmware" / "OTGW-Core.ino"))
WEBHOOK_INO = Path(os.environ.get("OTGW_WEBHOOK_INO", REPO / "src" / "OTGW-firmware" / "webhook.ino"))


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def function_chunks(src: str):
    """Split a .ino into top-level chunks that end at a line holding only '}'."""
    return src.split("\n}\n")


# ---------------------------------------------------------------- source tests
class SourceChecks(unittest.TestCase):
    def test_s1_get_only_in_worker(self):
        src = read(WEATHER_INO)
        holders = [c for c in function_chunks(src) if "http.GET()" in c]
        self.assertEqual(len(holders), 1, "expected exactly one http.GET()")
        self.assertIn("weatherFetchWork()", holders[0],
                      "http.GET() must live in weatherFetchWork() (worker task), not in a loop-path function")
        # the loop-path functions must not touch HTTP at all
        for name in ("weatherLoop", "weatherFetch", "weatherRequestFetch", "weatherConsumeResult",
                     "weatherApplyResult", "weatherSeedWork", "weatherFetchOpenMeteoNow"):
            m = re.search(r"\n(?:static )?\w+ %s\([^)]*\)\n\{\n(.*?)\n\}\n" % name, src, re.S)
            self.assertIsNotNone(m, name + " not found")
            for bad in ("http.GET", "HTTPClient", "weatherParseStream", "weatherFetchWork("):
                self.assertNotIn(bad, m.group(1), "%s() must not use %s" % (name, bad))

    def test_s2_connect_timeout(self):
        src = read(WEATHER_INO)
        self.assertIn("http.setConnectTimeout(WEATHER_CONNECT_TIMEOUT_MS)", src)
        m = re.search(r"WEATHER_CONNECT_TIMEOUT_MS\s*=\s*(\d+)UL", src)
        self.assertIsNotNone(m)
        self.assertLessEqual(int(m.group(1)), 2000)

    def test_s3_no_task_per_fetch(self):
        # TASK-1669: a task created and deleted per fetch lost ~132 B of internal heap per fetch
        src = read(WEATHER_INO)
        for call in ("platformTaskCreatePinned(", "platformTaskExit(", "xTaskCreate", "vTaskDelete"):
            self.assertNotIn(call, src, "SATweather.ino must not create or delete a task per fetch: " + call)
        wh = read(WEBHOOK_INO)
        a = wh.index("static void webhookTaskBody(")
        body = wh[a:wh.index("\n}\n", a)]
        self.assertIn("weatherWorkerPoll();", body, "the webhook sender task must run the weather fetch")
        self.assertNotIn("PLATFORM_QUEUE_WAIT_FOREVER", body, "the sender task must wake up for a weather request")

    def test_s4_r2_refreshpic_stops_on_empty_version(self):
        src = read(CORE_INO)
        a = src.index("void refreshpic(String filename, String version)")
        body = src[a:src.index("\n}\n", a)]
        p1 = body.index("latest = checkforupdatepic(filename);")
        p2 = body.index("if (latest != version)")
        guard = body[p1:p2]
        self.assertRegex(guard, r"if \(latest\.length\(\) == 0\)\s*\{[^}]*return;",
                         "refreshpic() must return when checkforupdatepic() gave no version")
        self.assertLess(p2, body.index("http.GET()"))


# ---------------------------------------------------------------- compiled harness
STUB = r'''
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#define HAS_WEATHER_FORECAST 1
#define PSTR(x) x
#define F(x) x
#define strcmp_P strcmp
#define snprintf_P snprintf
#define DebugTf(...) ((void)0)
#define DebugTln(x) ((void)0)
#ifndef __GNUC__   // MSVC host: the harness is single threaded, so plain accesses stand in for the builtins
#define __ATOMIC_ACQUIRE 0
#define __ATOMIC_RELEASE 0
#define __atomic_load_n(p, o) (*(p))
#define __atomic_store_n(p, v, o) ((void)(*(p) = (v)))
#define __ATOMIC_ACQ_REL 0
template <class T> static T host_xchg(T* p, T v) { T o = *p; *p = v; return o; }
#define __atomic_exchange_n(p, v, o) host_xchg((p), (v))
#endif

static uint32_t g_ms = 0;
static uint32_t millis() { return g_ms; }
static void yield() {}

static std::string g_data;
static size_t g_pos = 0;
struct WiFiClient {
  int available() { return (int)(g_data.size() - g_pos); }
  int read() { return g_pos < g_data.size() ? (unsigned char)g_data[g_pos++] : -1; }
  int peek() { return g_pos < g_data.size() ? (unsigned char)g_data[g_pos] : -1; }
};
static int g_httpCode = 200;
static uint32_t g_connectTimeout = 0;
static int g_getCalls = 0;
static WiFiClient g_stream;
struct HTTPClient {
  void setConnectTimeout(uint32_t t) { g_connectTimeout = t; }
  void setTimeout(uint32_t) {}
  bool begin(WiFiClient&, const char*) { return true; }
  void useHTTP10(bool) {}
  int GET() { g_getCalls++; return g_httpCode; }
  WiFiClient* getStreamPtr() { return &g_stream; }
  void end() {}
  bool connected() { return true; }
};
// TASK-1605: the worker pre-connects by IP (networkStuff.ino); the connect order itself is
// tested in test_no_hostbyname.py. Here the connection always succeeds.
static bool netConnectUrl(WiFiClient&, const char*, uint32_t, uint32_t) { return true; }

struct WeatherState {
  float fTemperature = 0, fApparentTemp = 0, fHumidity = 0, fWindSpeed = 0, fCloudCover = 0;
  float fWindDirection = 0, fWindGusts = 0, fPressureMsl = 0, fPrecipitation = 0, fRain = 0, fSnowfall = 0;
  uint16_t iWeatherCode = 0; bool bIsDay = false;
  bool bValid = false; uint32_t iLastUpdateMs = 0; uint16_t iFetchErrors = 0;
};
struct SatState { WeatherState weather; };
struct OtgwState { SatState sat; };
static OtgwState state;
struct SatSettings { bool bWeatherEnable = true; uint16_t iWeatherInterval = 900;
  float fWeatherLat = 52.1f, fWeatherLon = 6.2f; };   // legacy: only the code from before TASK-3341 reads these
struct LocationSettings { float fLat = 52.1f, fLon = 6.2f; };   // settings.location, TASK-3341 (ADR-336)
struct Settings { SatSettings sat; LocationSettings location; };
static Settings settings;
struct { float Toutside = 0.0f; } OTcurrentSystemState;
// TASK-1897: stands in for SATcontrol.ino satOtOutsideFresh() (MsgID 27 stamped by a live Read-Ack < 1 h ago); the
// real helper is compiled by tests/test_sat_outside_order.py. Unused by code from before the fix.
static bool g_otFresh = false;
static bool satOtOutsideFresh(uint32_t) { return g_otFresh; }
// TASK-2039: stands in for satOtOutsideFreshAhead() (fresh for at least 10 more minutes); g_otNearExpiry = the stamp
// is in its last 10 minutes. The real helper is compiled by tests/test_sat_outside_order.py. Unused before TASK-2039.
static bool g_otNearExpiry = false;
[[maybe_unused]] static bool satOtOutsideFreshAhead(uint32_t) { return g_otFresh && !g_otNearExpiry; }

enum HeapHealthLevel { HEAP_HEALTHY, HEAP_LOW, HEAP_WARNING, HEAP_CRITICAL };
static HeapHealthLevel g_heap = HEAP_HEALTHY;
static HeapHealthLevel getHeapHealth() { return g_heap; }

// TASK-1669: a worker request goes to the persistent webhook sender task. g_createCalls counts the
// requests (one per started fetch); g_createFails stands for "no sender task".
static int g_createCalls = 0;
static bool g_createFails = false;
static bool startWebhookTask() {
  g_createCalls++;
  return !g_createFails;
}

static int g_restartTimer = 0;
static bool g_due = false;
#define RESTART_TIMER(t) (g_restartTimer++)
#define DUE(t) (g_due)
static int g_dumps = 0;
static void weatherDumpStateToTelnet() { g_dumps++; }

static const char kWeatherUrlFmt[] = "http://x/?lat=%.4f&lon=%.4f";
static const uint16_t WEATHER_POLL_MIN_SEC = 300;
static const uint32_t WEATHER_FIRST_RETRY_MS = 60000UL;

%LOCSHIM%
#include "weather_cut.inc"

static void runWorker(const std::string& body, int code) {
  g_data = body; g_pos = 0; g_httpCode = code;
  weatherWorkerPoll();
}
#define P(k, v) printf("%s=%g\n", k, (double)(v))

int main(int argc, char** argv) {
  FILE* f = fopen(argv[1], "rb");
  static char buf[8192]; size_t n = fread(buf, 1, sizeof(buf) - 1, f); fclose(f);
  std::string json(buf, n);
  const WeatherState& w = state.sat.weather;

  // ---- C1 handoff + idempotence
  P("c1_req", weatherRequestFetch());
  P("c1_create", g_createCalls);
  P("c1_connect_timeout_set_before_run", 0);
  g_ms = 1000;
  runWorker(json, 200);
  P("c1_connect_timeout", g_connectTimeout);
  P("c1_gets", g_getCalls);
  P("c1_temp_before_consume", w.fTemperature);
  P("c1_valid_before_consume", w.bValid);
  P("c1_errors_before_consume", w.iFetchErrors);
  g_ms = 2000;
  weatherConsumeResult();
  P("c1_temp", w.fTemperature);
  P("c1_hum", w.fHumidity);
  P("c1_valid", w.bValid);
  P("c1_lastupdate", w.iLastUpdateMs);
  P("c1_fc_t0", _weather_forecastTemp[0]);
  P("c1_fc_count", _weather_forecastCount);
  P("c1_timer_restarts", g_restartTimer);
  g_ms = 9000;
  weatherConsumeResult();
  P("c1_lastupdate_after_second", w.iLastUpdateMs);
  P("c1_timer_restarts_after_second", g_restartTimer);
  P("c1_errors", w.iFetchErrors);

  // ---- C2 busy guard
  int c0 = g_createCalls;
  P("c2_first", weatherRequestFetch());
  P("c2_second_while_running", weatherRequestFetch());
  P("c2_create_delta", g_createCalls - c0);
  runWorker(json, 200);                       // READY, not consumed
  P("c2_third_while_ready", weatherRequestFetch());
  P("c2_create_delta_ready", g_createCalls - c0);
  weatherConsumeResult();
  P("c2_after_consume", weatherRequestFetch());
  P("c2_create_delta_final", g_createCalls - c0);
  runWorker(json, 200); weatherConsumeResult();

  // ---- C3 heap critical
  g_heap = HEAP_CRITICAL; c0 = g_createCalls;
  P("c3_req", weatherRequestFetch());
  P("c3_create_delta", g_createCalls - c0);
  g_heap = HEAP_HEALTHY;

  // ---- C5 create failure
  g_createFails = true; int e0 = w.iFetchErrors;
  P("c5_req", weatherRequestFetch());
  P("c5_errors_delta", w.iFetchErrors - e0);
  g_createFails = false;
  P("c5_req_after", weatherRequestFetch());     // state must be IDLE again, so this starts
  runWorker(json, 200); weatherConsumeResult();

  // ---- C4 failure path and first-fetch backoff through weatherLoop
  state.sat.weather.bValid = false; state.sat.weather.iLastUpdateMs = 0; g_restartTimer = 0; g_ms = 400000UL;   // never fetched
  c0 = g_createCalls;
  weatherLoop();                               // first try starts
  P("c4_started", g_createCalls - c0);
  weatherLoop();                               // busy, no second worker
  P("c4_still_one", g_createCalls - c0);
  runWorker(json, 503);
  e0 = w.iFetchErrors;
  weatherLoop();                               // consume the failure, backoff 60 s
  P("c4_errors_delta", w.iFetchErrors - e0);
  P("c4_valid", w.bValid);
  P("c4_retry_ms", _wxFirstRetryMs);
  weatherLoop();
  P("c4_no_retry_inside_60s", g_createCalls - c0);
  g_ms += 60001;
  weatherLoop();                               // second try
  P("c4_second_try", g_createCalls - c0);
  runWorker(json, 503);
  weatherLoop();
  P("c4_retry_ms_2", _wxFirstRetryMs);
  g_ms += 120001;
  weatherLoop();
  runWorker(json, 200);
  weatherLoop();                               // success: backoff cleared, poll timer restarted
  P("c4_valid_after_success", w.bValid);
  P("c4_retry_ms_after_success", _wxFirstRetryMs);
  P("c4_timer_restarted", g_restartTimer);

  // ---- C6 TASK-1897: only a fresh, non-zero MsgID 27 skips the weather fetch (the resolver's rule)
  auto c6 = [&](bool fresh, float tout) {
    state.sat.weather.bValid = false; state.sat.weather.iLastUpdateMs = 0; _wxFirstRetryMs = 0;
    g_otFresh = fresh; OTcurrentSystemState.Toutside = tout;
    int before = g_createCalls;
    weatherLoop();
    int started = g_createCalls - before;
    if (started) { runWorker(json, 200); weatherConsumeResult(); }
    return started;
  };
  P("c6_stale_nonzero_fetches", c6(false, 5.0f));     // DS18B20 / gateway-filled Toutside, never stamped
  P("c6_fresh_nonzero_skips", c6(true, 5.0f));        // the boiler answers MsgID 27: SAT uses it
  P("c6_fresh_zero_fetches", c6(true, 0.0f));         // 0.0 ranks below weather in satResolveOutsideTemp()
  P("c6_stale_zero_fetches", c6(false, 0.0f));
  // ---- C7 TASK-2039 (marceld beta.361): MsgID 27 still fresh but in its last 10 minutes, weather never fetched
  // (weather_valid false for the whole hour): the fallback must be fetched now, before MsgID 27 expires.
  g_otNearExpiry = true;
  P("c7_near_expiry_fetches", c6(true, 5.34f));
  g_otNearExpiry = false;
  P("c7_fresh_ahead_still_skips", c6(true, 5.34f));   // the TASK-1897 saving stays while MsgID 27 has > 10 min left
  g_otFresh = false; OTcurrentSystemState.Toutside = 0.0f;

  // ---- C8 TASK-3341 (ADR-336 decision 6): a location change starts a fetch for the new place within 60 s; a change to 0,0 starts none
  auto c8wait = [&](uint32_t limitMs) -> long {   // loop passes every 500 ms; returns the ms until a worker request, or -1
    int before = g_createCalls;
    for (uint32_t t = 0; t <= limitMs; t += 500) { weatherLoop(); if (g_createCalls > before) return (long)t; g_ms += 500; }
    return -1L;
  };
  state.sat.weather.bValid = true; g_otFresh = false; g_otNearExpiry = false; OTcurrentSystemState.Toutside = 0.0f;
  g_due = false; g_ms = 900000UL; _wxFirstRetryMs = 0; state.sat.weather.iLastUpdateMs = g_ms;   // fetched before
  P("c8_idle_no_fetch", c8wait(60000));                       // nothing moved: no fetch (valid weather, poll timer not due)
  settings.location.fLat = 51.0f; weatherLocationChanged();
  P("c8_fetch_after_ms", c8wait(60000));
  P("c8_request_lat", _wxWork.fReqLat);
  P("c8_request_lon", _wxWork.fReqLon);
  runWorker(json, 200); weatherConsumeResult();
  settings.location.fLat = 48.2f; weatherLocationChanged(); g_ms += 1000;       // a lat and a lon that arrive as two writes
  settings.location.fLon = 16.37f; weatherLocationChanged();
  int b0 = g_createCalls;
  P("c8_burst_after_ms", c8wait(60000));
  P("c8_burst_lat", _wxWork.fReqLat);
  P("c8_burst_lon", _wxWork.fReqLon);
  runWorker(json, 200); weatherConsumeResult();
  P("c8_burst_workers", g_createCalls - b0);
  P("c8_no_second_fetch", c8wait(60000));
  settings.location.fLat = 0.0f; settings.location.fLon = 0.0f; weatherLocationChanged();
  P("c8_zero_no_fetch", c8wait(60000));
  settings.location.fLat = 41.0f; settings.location.fLon = -3.0f;               // a place back WITHOUT a change call: nothing is pending any more
  P("c8_zero_pending_cleared", c8wait(60000));
  settings.location.fLat = 40.0f; settings.location.fLon = -3.7f;
  P("c8_busy_start", weatherRequestFetch());                  // a worker is running
  weatherLocationChanged();
  P("c8_busy_waits", c8wait(20000));                          // no second worker while one runs
  runWorker(json, 200); weatherConsumeResult();
  P("c8_busy_then_fetch", c8wait(60000));
  P("c8_busy_lat", _wxWork.fReqLat);
  runWorker(json, 200); weatherConsumeResult();

  // ---- C9 TASK-3856: the service cannot be reached for 5 hours, one loop pass per second, the poll timer due every 900 s
  g_otFresh = false; OTcurrentSystemState.Toutside = 0.0f; _wxFirstRetryMs = 0; g_ms = 0xFFFFFFFFUL - 5400000UL;   // millis() wraps during the outage
  weatherRequestFetch(); runWorker(json, 200); weatherConsumeResult();
  P("c9_valid_fresh", restValid());
  { const int before = g_createCalls; int offGrid = 0;
    for (uint32_t s = 1; s <= 18000; s++) {
      g_ms += 1000; g_due = s % 900 == 0;
      const int n = g_createCalls; weatherLoop();
      if (g_createCalls != n) { if (!g_due) offGrid++; runWorker(json, 503); }
      if (s == 3599) P("c9_valid_59m59", restValid());
      if (s == 3600) P("c9_valid_1h", restValid());
    }
    P("c9_fetches", g_createCalls - before); P("c9_fetches_between", offGrid); }
  P("c9_valid_5h", restValid());
  P("c9_age", restAge());
  g_due = true; weatherLoop(); g_due = false; runWorker(json, 200); weatherLoop();
  P("c9_valid_again", restValid());
  P("c9_age_again", restAge());
  settings.sat.bWeatherEnable = false; g_ms += 3600000UL; weatherLoop(); settings.sat.bWeatherEnable = true;
  P("c9_valid_switched_off_1h", restValid());
  weatherRequestFetch(); runWorker(json, 200); weatherConsumeResult();

  // ---- manual fetch dumps once on consume
  g_dumps = 0;
  weatherFetchOpenMeteoNow();
  runWorker(json, 200);
  weatherConsumeResult();
  P("manual_dumps", g_dumps);
  return 0;
}
'''


def cut(src: str) -> str:
    a = src.index("static const uint8_t  WEATHER_FORECAST_HOURS")
    b = src.index("#endif  // HAS_WEATHER_FORECAST", a)
    arrays = src[a:b]
    sa = src.index("struct WeatherResult")
    sb = src.index("static WeatherResult _wxWork;") + len("static WeatherResult _wxWork;")
    p = src.index("// Read one byte from stream")
    q = src.index("//=== HTTP Fetch (worker task)")
    q = src.rindex("//====", 0, q)
    h1 = src.index("static const uint8_t WX_IDLE")
    h2 = src.index("//=== REST API: GET /api/v2/sat/weather ===")
    h2 = src.rindex("//====", 0, h2)
    return arrays + "\n" + src[sa:sb] + "\n" + src[p:q] + "\n" + src[h1:h2]


def run_harness(workdir: Path):
    cut_text = cut(read(WEATHER_INO))
    src = read(WEATHER_INO).replace("\r\n", "\n")
    # what GET /api/v2/sat/weather answers for valid and age_seconds: the lines of the firmware
    valid = re.search(r'^ +je\.field\(F\("valid"\).*$', src, re.M).group(0)
    a = src.index("    // Age in seconds\n")
    age = src[a:src.index("#if HAS_WEATHER_FORECAST", a)]
    limit = re.search(r"^static const uint32_t SAT_OUTSIDE_VALID_MS\s*=.*?;", read(CONTROL_INO), re.M).group(0)
    rest = ('struct RestStub { long valid = -9, age = -9; void field(const char* k, bool v) { if (!strcmp(k, "valid")) valid = v; }\n'
            '  void field(const char* k, int32_t v) { if (!strcmp(k, "age_seconds")) age = v; } };\n'
            "static RestStub restAnswer() { RestStub je;\n" + valid + "\n" + age + "  return je; }\n"
            "static long restValid() { return restAnswer().valid; }\nstatic long restAge() { return restAnswer().age; }\n")
    (workdir / "weather_cut.inc").write_text(limit + "\n" + cut_text + rest, encoding="utf-8")
    cpp = workdir / "handoff_host.cpp"
    # code from before TASK-3341 has no weatherLocationChanged(): a no-op stands in, so the C8 cases fail on behaviour, not on the compile
    shim = "" if "void weatherLocationChanged()" in cut_text else "static void weatherLocationChanged() {}"
    cpp.write_text(STUB.replace("%LOCSHIM%", shim), encoding="utf-8")
    exe = compile_cpp(cpp, workdir / "handoff_host.exe")
    if exe is None:
        return None
    (workdir / "in.json").write_text(make_json(), encoding="utf-8")
    r = subprocess.run([str(exe), str(workdir / "in.json")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    out = {}
    for line in r.stdout.splitlines():
        k, v = line.split("=", 1)
        out[k] = float(v)
    print("\n" + r.stdout.strip())
    return out


class Compiled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        try:
            cls.out = run_harness(Path(cls.tmp.name))
            cls.err = None
        except ValueError as e:        # old code: the handoff block does not exist
            cls.out, cls.err = None, e

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if self.err is not None:
            self.fail("handoff block not found in the source: %s" % self.err)
        if self.out is None:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    def test_c1_handoff_and_idempotence(self):
        o = self.out
        self.assertEqual(o["c1_req"], 1)
        self.assertEqual(o["c1_create"], 1)
        self.assertEqual(o["c1_gets"], 1)
        self.assertEqual(o["c1_connect_timeout"], 2000)
        # the worker ran, but nothing reached the SAT state yet
        self.assertEqual(o["c1_temp_before_consume"], 0)
        self.assertEqual(o["c1_valid_before_consume"], 0)
        self.assertEqual(o["c1_errors_before_consume"], 0)
        # consume applies it
        self.assertAlmostEqual(o["c1_temp"], 11.4, places=2)
        self.assertEqual(o["c1_hum"], 83)
        self.assertEqual(o["c1_valid"], 1)
        self.assertEqual(o["c1_lastupdate"], 2000)
        self.assertAlmostEqual(o["c1_fc_t0"], 10.0, places=2)
        self.assertEqual(o["c1_fc_count"], 24)
        self.assertEqual(o["c1_timer_restarts"], 1)
        # a second consume does nothing
        self.assertEqual(o["c1_lastupdate_after_second"], 2000)
        self.assertEqual(o["c1_timer_restarts_after_second"], 1)
        self.assertEqual(o["c1_errors"], 0)

    def test_c2_busy_guard(self):
        o = self.out
        self.assertEqual(o["c2_first"], 1)
        self.assertEqual(o["c2_second_while_running"], 0)
        self.assertEqual(o["c2_create_delta"], 1)
        self.assertEqual(o["c2_third_while_ready"], 0)
        self.assertEqual(o["c2_create_delta_ready"], 1)
        self.assertEqual(o["c2_after_consume"], 1)
        self.assertEqual(o["c2_create_delta_final"], 2)

    def test_c3_heap_critical(self):
        self.assertEqual(self.out["c3_req"], 0)
        self.assertEqual(self.out["c3_create_delta"], 0)

    def test_c5_create_failure(self):
        self.assertEqual(self.out["c5_req"], -1)
        self.assertEqual(self.out["c5_errors_delta"], 1)
        self.assertEqual(self.out["c5_req_after"], 1)

    def test_c4_backoff(self):
        o = self.out
        self.assertEqual(o["c4_started"], 1)
        self.assertEqual(o["c4_still_one"], 1)
        self.assertEqual(o["c4_errors_delta"], 1)
        self.assertEqual(o["c4_valid"], 0)
        self.assertEqual(o["c4_retry_ms"], 60000)
        self.assertEqual(o["c4_no_retry_inside_60s"], 1)
        self.assertEqual(o["c4_second_try"], 2)
        self.assertEqual(o["c4_retry_ms_2"], 120000)
        self.assertEqual(o["c4_valid_after_success"], 1)
        self.assertEqual(o["c4_retry_ms_after_success"], 0)
        self.assertEqual(o["c4_timer_restarted"], 1)

    def test_c6_outside_gate_follows_resolver(self):
        # TASK-1897: a Toutside SAT does not use (no live MsgID 27 Read-Ack) must not block the weather fallback.
        o = self.out
        self.assertEqual(o["c6_stale_nonzero_fetches"], 1, "stale/unstamped Toutside blocked the weather fetch")
        self.assertEqual(o["c6_fresh_nonzero_skips"], 0)
        self.assertEqual(o["c6_fresh_zero_fetches"], 1)
        self.assertEqual(o["c6_stale_zero_fetches"], 1)

    def test_c7_weather_prefetched_before_msgid27_expires(self):
        # TASK-2039 (marceld beta.361, 2026-11-17 10:11:45): MsgID 27 expired with the weather never fetched, so SAT
        # handed the boiler back mid-burn and resumed 0.4 s later on the first fetch. Red on the code before TASK-2039.
        o = self.out
        self.assertEqual(o["c7_near_expiry_fetches"], 1, "no weather fetch in the last 10 min of MsgID 27")
        self.assertEqual(o["c7_fresh_ahead_still_skips"], 0, "the TASK-1897 API saving is lost")

    def test_c9_a_value_without_a_new_fetch_is_not_valid_after_an_hour(self):
        # TASK-3856: valid stayed true for as long as the gateway ran
        o = self.out
        self.assertEqual([o[k] for k in ("c9_valid_fresh", "c9_valid_59m59", "c9_valid_1h", "c9_valid_5h")], [1, 1, 0, 0])
        self.assertEqual(o["c9_valid_switched_off_1h"], 0, "the option switched off does not keep an old value valid")
        self.assertEqual(o["c9_age"], 18000, "the age stays known")

    def test_c9_the_next_good_fetch_makes_it_valid_again(self):
        self.assertEqual([self.out["c9_valid_again"], self.out["c9_age_again"]], [1, 0])

    def test_c9_an_outage_does_not_change_how_often_is_fetched(self):
        # green on the old code too: once per poll interval, 20 times in 5 hours
        self.assertEqual([self.out["c9_fetches"], self.out["c9_fetches_between"]], [20, 0])

    def test_c8_location_change_fetches_the_new_place_within_60s(self):
        # TASK-3341 (ADR-336 decision 6). Red on origin/dev e737f1596: the fetch waited for the 15 min poll.
        o = self.out
        self.assertEqual(o["c8_idle_no_fetch"], -1, "a fetch started with no location change")
        self.assertTrue(0 <= o["c8_fetch_after_ms"] <= 60000, "no fetch within 60 s of a location change: %r" % o["c8_fetch_after_ms"])
        self.assertAlmostEqual(o["c8_request_lat"], 51.0, places=3)        # the request carries the new place
        self.assertAlmostEqual(o["c8_request_lon"], 6.2, places=3)

    def test_c8_a_lat_and_a_lon_written_apart_make_one_fetch_for_the_final_place(self):
        o = self.out
        self.assertTrue(0 <= o["c8_burst_after_ms"] <= 60000)
        self.assertEqual(o["c8_burst_workers"], 1)
        self.assertAlmostEqual(o["c8_burst_lat"], 48.2, places=3)
        self.assertAlmostEqual(o["c8_burst_lon"], 16.37, places=3)
        self.assertEqual(o["c8_no_second_fetch"], -1, "the same change fetched twice")

    def test_c8_a_change_to_0_0_starts_no_fetch(self):
        self.assertEqual(self.out["c8_zero_no_fetch"], -1)
        self.assertEqual(self.out["c8_zero_pending_cleared"], -1, "the request of the 0,0 change stayed pending and fired for the next place")

    def test_c8_a_change_while_a_worker_runs_is_fetched_after_it(self):
        o = self.out
        self.assertEqual(o["c8_busy_start"], 1)
        self.assertEqual(o["c8_busy_waits"], -1, "a second worker started while one was running")
        self.assertTrue(0 <= o["c8_busy_then_fetch"] <= 60000)
        self.assertAlmostEqual(o["c8_busy_lat"], 40.0, places=3)

    def test_manual_fetch_dumps_once(self):
        self.assertEqual(self.out["manual_dumps"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
