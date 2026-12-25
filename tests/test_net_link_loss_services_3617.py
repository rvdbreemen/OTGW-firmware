#!/usr/bin/env python3
"""TASK-3617: WebSocket, MQTT and webhook handling stop at once when the network link drops.

Robert, 2026-12-20: "Als de netwerk verbinding wegvalt dan moet je gelijk stoppen met websocket en MQTT en webhook
afhandeling." and "Zodra netwerk weggevallen is moeten de MQTT send en websocket niet langer gevuld worden. Die drukt
op heap." Since TASK-3521 the OT-Direct engine runs without a network, so frames keep reaching the consumers.

Behaviour, on the REAL code cut out of the firmware and compiled on the host with stubs:
  * netLinkEdgeTick() (OTGW-firmware.ino): stops MQTT and aborts /ws exactly once on the up->down edge, never at boot
    and never again while the link stays down.
  * evalWebhook() (webhook.ino): with the link down it enqueues nothing and latches nothing; once the link is back it
    sends the current state if it differs, and a send that the task stopped at a link loss is redelivered.
Source guards (no host build of espMqttClient/AsyncWebSocket): the MQTT and WebSocket send funnels and the webhook task
refuse on !isUplinkUp(). The bench run of TASK-3617 is the proof that the outbox and the heap do not grow.

Old-vs-fix: OTGW_MAIN_INO / OTGW_WEBHOOK_INO / OTGW_MQTT_INO / OTGW_WS_INO / OTGW_NET_INO point at other copies; the parent commit's
files fail every test here.
Run: python tests/test_net_link_loss_services_3617.py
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

FW = REPO / "src" / "OTGW-firmware"


def src(env, name):
    return Path(os.environ.get(env, FW / name)).read_text(encoding="utf-8").replace("\r\n", "\n")


MAIN = src("OTGW_MAIN_INO", "OTGW-firmware.ino")
WEBHOOK = src("OTGW_WEBHOOK_INO", "webhook.ino")
MQTT = src("OTGW_MQTT_INO", "MQTTstuff.ino")
WS = src("OTGW_WS_INO", "webSocketStuff.ino")
NET = src("OTGW_NET_INO", "networkStuff.ino")


def braced(text, start_pat):
    m = re.search(start_pat, text, re.M)
    if not m:
        return None
    i, depth = text.index("{", m.end() - 1), 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[m.start():j + 1]
    return None


MSVC_ATOMICS = r"""
#ifdef _MSC_VER
// TASK-3645: MSVC has no GCC __atomic builtins; this host test is single-threaded, so plain access keeps the meaning
#define __ATOMIC_RELAXED 0
#define __ATOMIC_ACQUIRE 2
#define __ATOMIC_RELEASE 3
#define __ATOMIC_ACQ_REL 4
template <class T, class V> static T __atomic_exchange_n(T* p, V v, int) { T o = *p; *p = v; return o; }
template <class T, class V> static void __atomic_store_n(T* p, V v, int) { *p = v; }
template <class T> static T __atomic_load_n(const T* p, int) { return *p; }
#endif
"""

def edge_code():
    """netLinkEdgeTick() with its drop counter (TASK-3696, absent before it)."""
    count = re.search(r"^static uint32_t s_netLinkDrops[^\n]*\n", MAIN, re.M)
    return (count.group(0) if count else "") + (braced(MAIN, r"^static void netLinkEdgeTick\(bool netUp\)\s*\{") or "")


PROG = MSVC_ATOMICS + r"""
#include <cstdio>
#include <cstring>
#include <cstdarg>
#include <cstdint>
#define PSTR(s) (s)
#define F(s) (s)
enum { NET_WIFI, NET_ETHERNET };
struct { struct { int eMode = NET_WIFI; } net; } state;
static void DebugTf(const char*, ...) {}
static void DebugTln(const char*) {}
static bool g_net = true;
static bool isUplinkUp() { return g_net; }   // Ethernet or a WiFi station; the AP fallback is false
// --- edge tick stubs
static int g_mqttStops = 0, g_wsAborts = 0;
static void mqttStopOnLinkLoss() { g_mqttStops++; }
static uint8_t webSocketStopOnLinkLoss() { g_wsAborts++; return 2; }
// --- webhook stubs
struct WebhookJob { bool stateOn; };
struct { struct { bool bEnabled; char sURLon[8]; char sURLoff[8]; } webhook; } settings = {{true, "on", "off"}};
static int g_queueObj;
static void* webhookQueue = &g_queueObj;
static bool g_bit = false;
static int g_sent = 0; static bool g_lastSentState = false;
static bool evalTriggerBit() { return g_bit; }
static bool buildWebhookJob(bool s, WebhookJob& j) { j.stateOn = s; return true; }
static bool platformQueueSend(void*, const void* p) { g_sent++; g_lastSentState = ((const WebhookJob*)p)->stateOn; return true; }
static bool webhookTaskReady() { return true; }   // its own test: test_webhook_task_when_used.py
static bool webhookInitialized = false;
static bool webhookLastState = false;
static volatile bool webhookInFlight = false;
static bool webhookRedeliver = false;

@@CODE@@

static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { printf("FAIL %s\n", msg); fails++; } } while (0)

int main(int argc, char** argv) {
  const char* which = argv[1];
  if (!strcmp(which, "edge")) {
#ifdef HAVE_EDGE
    g_net = false; netLinkEdgeTick(false);
    CHECK(g_mqttStops == 0 && g_wsAborts == 0, "no stop at boot while the link is still down");
    netLinkEdgeTick(true);
    CHECK(g_mqttStops == 0, "no stop on the down->up edge");
    netLinkEdgeTick(false);
    CHECK(g_mqttStops == 1 && g_wsAborts == 1, "MQTT stopped and /ws aborted on the up->down edge");
    netLinkEdgeTick(false); netLinkEdgeTick(false);
    CHECK(g_mqttStops == 1 && g_wsAborts == 1, "stopped once, not on every pass while down");
    netLinkEdgeTick(true); netLinkEdgeTick(false);
    CHECK(g_mqttStops == 2 && g_wsAborts == 2, "a second outage stops again");
#else
    CHECK(false, "netLinkEdgeTick() not found in OTGW-firmware.ino");
#endif
  } else if (!strcmp(which, "stamp")) {
#ifdef HAVE_STAMP
    netLinkEdgeTick(true);
    const uint32_t a = netLinkStamp();
    netLinkEdgeTick(true);
    CHECK(netLinkStamp() == a, "a link that stays up gives the same stamp");
    netLinkEdgeTick(false); netLinkEdgeTick(true);
    const uint32_t b = netLinkStamp();
    CHECK(b != a, "dropped and back: another stamp");
    state.net.eMode = NET_ETHERNET;                        // switchToEthernet(), before the next pass of the loop
    CHECK(netLinkStamp() != b && netLinkStamp() != a, "handed over to the wire: another stamp, at once");
#else
    CHECK(false, "netLinkStamp() not found in OTGW-firmware.ino");
#endif
  } else if (!strcmp(which, "webhook_down")) {
    g_net = true; g_bit = false; evalWebhook();            // prime
    g_net = false; g_bit = true; evalWebhook(); evalWebhook();
    CHECK(g_sent == 0, "no webhook enqueued while the link is down");
    CHECK(webhookLastState == false, "the edge is not latched while the link is down");
    g_net = true; evalWebhook();
    CHECK(g_sent == 1 && g_lastSentState == true, "the current state goes out once the link is back");
    webhookInFlight = false; evalWebhook();
    CHECK(g_sent == 1, "and only once");
  } else if (!strcmp(which, "webhook_back_to_delivered")) {
    g_net = true; g_bit = false; evalWebhook();            // prime, delivered OFF
    g_net = false; g_bit = true; evalWebhook(); g_bit = false; evalWebhook();
    g_net = true; evalWebhook();
    CHECK(g_sent == 0, "bit returned to the delivered state during the outage: nothing to send");
  } else if (!strcmp(which, "webhook_redeliver")) {
    g_net = true; g_bit = false; evalWebhook();            // prime
    g_bit = true; evalWebhook();                           // ON queued, latched
    CHECK(g_sent == 1, "edge queued");
    // the task stopped this send at a link loss: it sets the flag, then opens the gate
    webhookRedeliver = true; webhookInFlight = false;
    evalWebhook();
    CHECK(g_sent == 2 && g_lastSentState == true, "a send stopped by the link loss is redelivered with the current state");
    webhookInFlight = false; evalWebhook();
    CHECK(g_sent == 2, "redelivered once");
  }
  return fails ? 1 : 0;
}
"""


class LinkLossBehaviour(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        edge = edge_code()
        stamp = braced(MAIN, r"^uint32_t netLinkStamp\(\)\s*\{")
        hook = braced(WEBHOOK, r"^void evalWebhook\(\)\s*\{")
        assert hook, "evalWebhook() not found"
        code = (("#define HAVE_EDGE 1\n" + edge) if edge else "") + ("\n#define HAVE_STAMP 1\n" + stamp if stamp else "") + "\n" + hook
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        cpp = d / "ll.cpp"
        cpp.write_text(PROG.replace("@@CODE@@", code), encoding="utf-8")
        cls.exe = compile_cpp(cpp, d / ("ll.exe" if os.name == "nt" else "ll"))
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, name):
        r = subprocess.run([str(self.exe), name], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_edge_stops_once(self):
        self.run_case("edge")

    def test_stamp_changes_with_a_drop_and_with_the_interface(self):
        self.run_case("stamp")

    def test_mode_is_set_before_wifi_goes_off(self):
        body = braced((FW / "Ethernet.ino").read_text(encoding="utf-8"), r"^static void switchToEthernet\(\)\s*\{")
        self.assertLess(body.index("state.net.eMode = NET_ETHERNET;"), body.index("wifiRadioOff();"))   # TASK-3723: ends mDNS, then WiFi

    def test_webhook_quiet_while_down(self):
        self.run_case("webhook_down")

    def test_webhook_no_send_when_back_to_delivered_state(self):
        self.run_case("webhook_back_to_delivered")

    def test_webhook_redelivery_after_stopped_send(self):
        self.run_case("webhook_redeliver")


TASK_PROG = MSVC_ATOMICS + r"""
#include <cstdio>
#include <cstring>
#include <cstdarg>
#include <cstdint>
#include <cstdlib>
#include <deque>
#ifdef _MSC_VER
#define strcasecmp _stricmp
#define strncasecmp _strnicmp
#else
#include <strings.h>
#endif
#define PSTR(s) (s)
#define F(s) (s)
#define strncasecmp_P strncasecmp
#define snprintf_P snprintf
#define HAS_REMOTE_TELEMETRY 0
#define HTTPCLIENT_DEFAULT_TCP_TIMEOUT 5000
#define WEBHOOK_WEATHER_POLL_MS 500
#define CMSG_SIZE 512   // size only, the payload is not under test here
static bool g_trace = false;
static void DebugTf(const char* f, ...) { if (!g_trace) return; va_list a; va_start(a, f); printf("    log: "); vprintf(f, a); va_end(a); }
static void DebugTln(const char* s) { if (g_trace) printf("    log: %s\n", s); }

@@TYPES@@

// --- world: one step per attempt, and per second of backoff
static bool g_net = true;
static int g_attempts = 0, g_delays = 0;
static int g_dropInAttempt = 0;       // the link drops inside this attempt (0 = never)
static int g_flapInAttempt = 0;       // TASK-3696: the link drops and is back inside this attempt (0 = never)
static int g_switchInAttempt = 0;     // TASK-3696: WiFi hands over to Ethernet inside this attempt, isUplinkUp() stays true
static uint32_t g_stamp = 0;
static uint32_t netLinkStamp() { return g_stamp; }   // the real one: LinkStamp below
static int g_dropInDelay = 0;         // the link drops during this second of the backoff (0 = never)
static int g_okAttempt = 0;           // this attempt gets HTTP 200 (0 = none)
static bool g_dropAfterOk = false;    // the link drops right after that 200
static bool isUplinkUp() { return g_net; }
static void platformTaskDelay(uint32_t) { if (++g_delays == g_dropInDelay) g_net = false; }

struct IPAddress { uint8_t b[4] = {0, 0, 0, 0}; IPAddress(uint32_t = 0) {} uint8_t operator[](int i) const { return b[i]; } };
// Every attempt resolves its URL first. g_dnsFails: a host name whose lookup fails because the link just dropped.
static bool g_dnsFails = false;
static bool g_dnsDead = false;        // no lookup ever answers, with the link up
static bool g_public = false;         // the host resolves to an address outside the local network
static bool platformResolveHost(const char*, IPAddress& ip) {
  g_attempts++;
  if (g_dnsDead) return false;
  if (g_dnsFails && g_attempts == g_dropInAttempt) { g_net = false; return false; }
  ip.b[0] = g_public ? 8 : 192; ip.b[1] = 168; ip.b[2] = 1; ip.b[3] = 10;
  return true;
}
@@NET@@
struct WiFiClient {};
// The link is up when the attempt starts and may drop while it connects.
static bool netConnectIp(WiFiClient&, const IPAddress&, uint16_t, uint32_t, uint32_t) {
  if (g_attempts == g_dropInAttempt) { g_net = false; return false; }
  if (g_attempts == g_flapInAttempt || g_attempts == g_switchInAttempt) { g_stamp++; return false; }
  return true;
}
struct HTTPClient {
  void setTimeout(int) {}
  bool begin(WiFiClient&, const char*) { return true; }
  void addHeader(const char*, const char*) {}
  int code() { if (g_attempts != g_okAttempt) return 500; if (g_dropAfterOk) g_net = false; return 200; }
  int POST(uint8_t*, size_t) { return code(); }
  int GET() { return code(); }
  void end() {}
};
static void weatherWorkerPoll() {}

// --- queue: the task leaves its endless loop through an exception when there is no job left
struct QueueEmpty {};
static std::deque<WebhookJob> g_queue;
static int g_queued = 0; static bool g_lastQueued = false;
static int g_queueObj;
static void* webhookQueue = &g_queueObj;
static bool platformQueueSend(void*, const void* p) {
  g_queue.push_back(*(const WebhookJob*)p); g_queued++; g_lastQueued = g_queue.back().stateOn; return true;
}
static bool platformQueueReceive(void*, void* p, uint32_t) {
  if (g_queue.empty()) throw QueueEmpty();
  *(WebhookJob*)p = g_queue.front(); g_queue.pop_front(); return true;
}

struct { struct { bool bEnabled; char sURLon[100]; char sURLoff[100]; } webhook; } settings =
  {{true, "http://192.168.1.10/on", "http://192.168.1.10/off"}};
static bool g_bit = false;
static bool evalTriggerBit() { return g_bit; }
static bool buildWebhookJob(bool s, WebhookJob& j) {
  memset(&j, 0, sizeof(j)); j.stateOn = s; strcpy(j.sURL, s ? settings.webhook.sURLon : settings.webhook.sURLoff); return true;
}
static bool webhookInitialized = false;
static bool webhookLastState = false;
static volatile bool webhookInFlight = false;
static bool webhookRedeliver = false;
static WebhookJob g_webhookJob;
static bool webhookTaskReady() { return true; }

@@CODE@@

static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { printf("FAIL %s (attempts=%d backoff_s=%d queued=%d)\n", msg, g_attempts, g_delays, g_queued); fails++; } } while (0)
static void runTask() { try { webhookTaskBody(nullptr); } catch (QueueEmpty&) {} }

int main(int argc, char** argv) {
  if (argc < 2) return 2;
  const char* which = argv[1];
  g_trace = argc > 2;
  if (!strcmp(which, "bad_port"))  strcpy(settings.webhook.sURLon, "http://192.168.1.10:99999/on");
  if (!strcmp(which, "long_host")) { strcpy(settings.webhook.sURLon, "http://"); memset(settings.webhook.sURLon + 7, 'a', 64); strcpy(settings.webhook.sURLon + 71, "/on"); }
  g_bit = false; evalWebhook();                 // prime: OFF
  g_bit = true;  evalWebhook();                 // edge: ON queued and latched
  CHECK(g_queued == 1 && webhookInFlight, "precondition: the ON edge is queued");
  int attempts = 0, delays = -1, queued = 2;    // expectations
  bool bitAfter = true;
  if (!strcmp(which, "attempt3"))              { g_dropInAttempt = 3; attempts = 3; delays = 60; }
  else if (!strcmp(which, "attempt3_flipped")) { g_dropInAttempt = 3; attempts = 3; delays = 60; bitAfter = false; }
  // TASK-3696: the link is up again (or on the other interface) before the attempt fails
  else if (!strcmp(which, "flap3"))            { g_flapInAttempt = 3; attempts = 3; delays = 60; }
  else if (!strcmp(which, "switch3"))          { g_switchInAttempt = 3; attempts = 3; delays = 60; }
  else if (!strcmp(which, "attempt1"))         { g_dropInAttempt = 1; attempts = 1; delays = 0; }
  else if (!strcmp(which, "backoff"))          { g_dropInDelay = 35;  attempts = 2; delays = 35; }
  else if (!strcmp(which, "server_down"))      { attempts = 3; delays = 60; queued = 1; }
  else if (!strcmp(which, "ok_then_loss"))     { g_okAttempt = 3; g_dropAfterOk = true; attempts = 3; delays = 60; queued = 1; }
  // The lookup of a host name fails because the link drops during the attempt.
  else if (!strcmp(which, "dns_loss"))         { g_dnsFails = true; g_dropInAttempt = 1; attempts = 1; delays = 0; }
  else if (!strcmp(which, "dns_loss3"))        { g_dnsFails = true; g_dropInAttempt = 3; attempts = 3; delays = 60; }
  else if (!strcmp(which, "dns_dead"))         { g_dnsDead = true; attempts = 3; delays = 60; queued = 1; }
  else if (!strcmp(which, "policy"))           { g_public = true; attempts = 1; delays = 0; queued = 1; }
  // A malformed URL never reaches a lookup: dropped at once, no backoff (the same task runs the weather fetch).
  else if (!strcmp(which, "bad_port") || !strcmp(which, "long_host")) { attempts = 0; delays = 0; queued = 1; }
  else return 2;
  runTask();
  CHECK(g_attempts == attempts, "number of attempts in the first cycle");
  CHECK(g_delays == delays, "seconds of backoff in the first cycle");
  CHECK(!webhookInFlight, "the task released the gate");
  g_bit = bitAfter;
  if (!g_net) { evalWebhook(); CHECK(g_queued == 1, "nothing is queued while the link is down"); }
  g_net = true; g_dropInAttempt = 0; g_dropInDelay = 0; g_okAttempt = g_attempts + 1; g_dropAfterOk = false;
  evalWebhook();
  if (queued == 2) CHECK(g_queued == 2 && g_lastQueued == bitAfter, "the undelivered state is not sent once the link is back");
  else             CHECK(g_queued == 1, "nothing may be sent again");
  runTask(); evalWebhook();
  CHECK(g_queued == queued, "jobs queued in total");
  return fails ? 1 : 0;
}
"""


class WebhookTaskLinkLoss(unittest.TestCase):
    """AC3: the REAL webhookTaskBody(), sendWebhookJob(), isLocalUrl() and evalWebhook(), stubs only below them."""

    @classmethod
    def setUpClass(cls):
        heads = (r"^static bool isLocalUrl\([^)]*\)\s*\{", r"^static bool sendWebhookJob\([^)]*\)\s*\{",
                 r"^static void webhookTaskBody\(void \*arg\)\s*\{", r"^void evalWebhook\(\)\s*\{")
        parts = [braced(WEBHOOK, h) for h in heads]
        assert all(parts), "webhook.ino: a function under test was not found"
        net = "\n".join([re.search(r"^static const size_t NET_HOST_MAX[^\n]*", NET, re.M).group(0),
                         braced(NET, r"^static const char\* netUrlHostSpan\([^)]*\)\s*\{"),
                         braced(NET, r"^bool netResolveUrlHost\([^)]*\)\s*\{")])
        types = src("OTGW_WEBHOOKTYPES_H", "Webhooktypes.h").replace("#pragma once", "").replace("#include <Arduino.h>", "")
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(os.environ.get("OTGW_KEEP_DIR", cls.tmp.name))
        cpp = d / "wt.cpp"
        cpp.write_text(TASK_PROG.replace("@@TYPES@@", types).replace("@@NET@@", net).replace("@@CODE@@", "\n\n".join(parts)), encoding="utf-8")
        cls.exe = compile_cpp(cpp, d / ("wt.exe" if os.name == "nt" else "wt"))
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, name):
        r = subprocess.run([str(self.exe), name], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_loss_during_attempt_3_is_redelivered(self):
        self.run_case("attempt3")

    def test_loss_during_attempt_3_sends_the_latest_state(self):
        self.run_case("attempt3_flipped")

    def test_link_back_within_attempt_3_is_redelivered(self):
        self.run_case("flap3")

    def test_switch_to_the_wire_in_attempt_3_is_redelivered(self):
        self.run_case("switch3")

    def test_loss_during_attempt_1_is_redelivered(self):
        self.run_case("attempt1")

    def test_loss_during_backoff_is_redelivered(self):
        self.run_case("backoff")

    def test_server_down_with_link_up_is_dropped_after_3(self):
        self.run_case("server_down")

    def test_delivered_on_attempt_3_then_loss_sends_no_duplicate(self):
        self.run_case("ok_then_loss")

    def test_name_lookup_fails_in_a_link_loss(self):
        self.run_case("dns_loss")
        self.run_case("dns_loss3")

    def test_name_lookup_that_never_answers_is_retried_and_given_up(self):
        self.run_case("dns_dead")

    def test_a_policy_block_is_not_retried(self):
        self.run_case("policy")

    def test_a_malformed_url_is_dropped_at_once(self):
        for case in ("bad_port", "long_host"):
            with self.subTest(case):
                self.run_case(case)


AP_PROG = MSVC_ATOMICS + r"""
#include <algorithm>
#include <cstdio>
#define EMC_MIN_FREE_MEMORY 2048   // platformio.ini
#include <cstring>
#include <cstdint>
#include <new>
#define PSTR(s) (s)
#define F(s) (s)
#define HAS_ETH_CAPABLE 1
template <class... A> static void DebugTf(A...) {}
static void DebugTln(const char*) {}
static uint32_t millis() { return 1000; }
static uint32_t platformFreeHeap() { return 90000; }
static uint32_t platformMaxFreeBlock() { return 31732; }
static bool platformHasPsram() { return false; }
enum { WL_CONNECTED = 3, WL_DISCONNECTED = 6 };
enum NetMode { NET_WIFI, NET_ETHERNET };
struct { int st = WL_DISCONNECTED; int status() { return st; } } WiFi;
struct { struct { NetMode eMode = NET_WIFI; bool bAPFallback = false; } net; struct { uint32_t iWsAllocFail = 0, iMqttDropsTotal = 0; } heapdiag; } state;
struct { struct { bool bEnabled = true; char sURLon[8] = "on"; char sURLoff[8] = "off"; } webhook; struct { bool bEnable = true; } mqtt; } settings;
// what reaches the network layer
static int g_publishes = 0, g_connectSteps = 0, g_sends = 0, g_wsSends = 0, g_hooks = 0, g_pumps = 0, g_stops = 0;
static void feedWatchDog() {}
struct { bool connected() { return true; } void loop() { g_pumps++; }
         uint16_t publish(const char*, int, bool, const uint8_t*, size_t) { g_publishes++; return 1; } } MQTTclient;
static bool mqttPublishAllowed = true;
static int MQTTbrokerIP = 1; static bool isValidIP(int) { return true; }
#define DECLARE_TIMER_SEC(...)
static void bootHeapTick() {} static void bootHeapFinish(const char*) {} static void heapBurstClose(const char*) {} static void heapBurstTick() {}
enum { CPROBE_MQTT_PRE_LOOP, CPROBE_MQTT_POST_LOOP }; static void connProbe(int) {}
static void tickDiscoveryVerification() {} static void mqttV2MigrationTick() {}
struct AsyncWebSocket { enum SendStatus { DISCARDED, ENQUEUED, PARTIALLY_ENQUEUED }; };
struct { int count() { return 2; } AsyncWebSocket::SendStatus textAll(const char*) { g_wsSends++; return AsyncWebSocket::ENQUEUED; } } otLogWs;
static bool wsInitialized = true;
static const uint32_t WS_ALLOC_LOG_INTERVAL_MS = 10000;
static void mqttStopOnLinkLoss() { g_stops++; }
static uint8_t webSocketStopOnLinkLoss() { return 0; }
struct WebhookJob { bool stateOn; };
static int g_queueObj; static void* webhookQueue = &g_queueObj;
static bool g_bit = false; static bool evalTriggerBit() { return g_bit; }
static bool buildWebhookJob(bool s, WebhookJob& j) { j.stateOn = s; return true; }
static bool platformQueueSend(void*, const void*) { g_hooks++; return true; }
static char MQTTPubNamespace[] = "ns";   // mqttPublishRaw(): the online status topic (TASK-3703)
static bool webhookInitialized = false, webhookLastState = false, webhookRedeliver = false; static volatile bool webhookInFlight = false;
static bool webhookTaskReady() { return true; }
static bool g_ethReset = false; bool ethResetBusy() { return g_ethReset; }   // TASK-3740

@@CODE@@

static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { printf("FAIL %s\n", msg); fails++; } } while (0)
static void pass() {   // one round of everything that wants to send
  netLinkEdgeTick(isUplinkUp()); handleMQTT();
  mqttPublishRaw("t", (const uint8_t*)"x", 1, false); sendMQTTData("t", "x", false);
  wsTextAllNoThrow("line"); webhookInFlight = false; g_bit = !g_bit; evalWebhook();
}
static void zero() { g_publishes = g_connectSteps = g_sends = g_wsSends = g_hooks = g_pumps = g_stops = 0; }
int main() {
  WiFi.st = WL_CONNECTED; evalWebhook();   // prime with a link
  pass(); pass();
  CHECK(g_publishes == 2 && g_connectSteps == 2 && g_sends == 2 && g_wsSends == 2 && g_hooks == 2 && hasWebSocketClients() && mqttIsConnected(),
        "control: with a station link everything is sent");
  zero(); WiFi.st = WL_DISCONNECTED; state.net.bAPFallback = true;
  CHECK(isNetworkUp(), "the AP serves the web UI");
  for (int i = 0; i < 5; i++) pass();
  CHECK(g_connectSteps == 0, "AP fallback: no MQTT connect step");
  CHECK(g_publishes == 0 && g_sends == 0 && !mqttIsConnected(), "AP fallback: nothing published");
  CHECK(g_wsSends == 0 && !hasWebSocketClients(), "AP fallback: nothing on the WebSocket");
  CHECK(g_hooks == 0, "AP fallback: no webhook");
  CHECK(g_pumps == 5 && g_stops == 1, "the MQTT engine is still pumped, and stopped once");
  zero(); state.net.eMode = NET_ETHERNET; pass(); pass();
  CHECK(g_publishes == 2 && g_connectSteps == 2 && g_sends == 2 && g_wsSends == 2 && g_hooks > 0, "control: on the wire everything is sent, a stale AP flag does not matter");
  zero(); g_ethReset = true;
  for (int i = 0; i < 5; i++) pass();
  CHECK(g_publishes == 0 && g_connectSteps == 0 && g_sends == 0 && g_wsSends == 0 && g_hooks == 0, "chip reset on the wire: nothing is sent");
  zero(); g_ethReset = false; pass(); pass();
  CHECK(g_publishes == 2 && g_connectSteps == 2 && g_sends == 2 && g_wsSends == 2, "after the chip reset everything is sent again");
  return fails ? 1 : 0;
}
"""


class ApFallbackIsSilent(unittest.TestCase):
    """AC6 as behaviour: the REAL isUplinkUp() and the REAL gates run with the AP fallback on and no station link.

    handleMQTT() and sendMQTTData() are long, so they are cut at the first thing behind their gate; what follows is
    replaced by a counter. The other functions run whole."""

    def test_ap_fallback_sends_nothing(self):
        hdr = src("OTGW_FW_H", "OTGW-firmware.h")
        parts = [braced(hdr, r"^inline bool isNetworkUp\(\)\s*\{"), braced(hdr, r"^inline bool isUplinkUp\(\)\s*\{"),
                 edge_code(), braced(WEBHOOK, r"^void evalWebhook\(\)\s*\{"),
                 braced(MQTT, r"^static bool mqttHasRoom\([^)]*\)\s*\{"), braced(MQTT, r"^bool mqttPublishRaw\([^)]*\)\s*\{"), braced(MQTT, r"^bool mqttIsConnected\(\)\s*\{"),
                 braced(WS, r"^bool hasWebSocketClients\(\)\s*\{"),
                 braced(WS, r"^static AsyncWebSocket::SendStatus wsTextAllNoThrow\(const char\* msg\)\s*\{")]
        self.assertTrue(all(parts), "a gated function was not found")
        mqtt = braced(MQTT, r"^void handleMQTT\(\)\s*\{")
        parts.append(mqtt[:mqtt.index("switch(stateMQTT)")] + "g_connectSteps++;\n}")
        send = braced(MQTT, r"^bool sendMQTTData\(const char\* topic, const char \*json, const bool retain\)\s*\{")
        parts.append(send[:send.index("// Check heap health")] + "g_sends++; return true;\n}")
        with tempfile.TemporaryDirectory() as t:
            cpp = Path(t) / "ap.cpp"
            cpp.write_text(AP_PROG.replace("@@CODE@@", "\n\n".join(parts)), encoding="utf-8")
            exe = compile_cpp(cpp, Path(t) / ("ap.exe" if os.name == "nt" else "ap"))
            if exe is None:
                self.skipTest("no host C++ compiler")
            r = subprocess.run([str(exe)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


class FunnelGuards(unittest.TestCase):
    """Source guards: each funnel refuses on !isNetworkUp() before it touches a queue or the heap."""

    def assert_gated(self, text, head, what):
        body = braced(text, head)
        self.assertIsNotNone(body, what + " not found")
        self.assertRegex(body, r"if\s*\(\s*!isUplinkUp\(\)\s*\)\s*return", what + " must refuse while the link is down")

    def test_mqtt_publish_raw(self):
        self.assert_gated(MQTT, r"^bool mqttPublishRaw\(", "mqttPublishRaw()")

    def test_send_mqtt_data(self):
        self.assert_gated(MQTT, r"^bool sendMQTTData\(const char\* topic, const char \*json, const bool retain\)", "sendMQTTData()")

    def test_ws_broadcast_funnel(self):
        self.assert_gated(WS, r"^static AsyncWebSocket::SendStatus wsTextAllNoThrow\(const char\* msg\)\s*\{", "wsTextAllNoThrow()")

    def test_ws_has_clients_false_when_down(self):
        body = braced(WS, r"^bool hasWebSocketClients\(\)\s*\{")
        self.assertIn("isUplinkUp()", body or "", "hasWebSocketClients() must be false without a real uplink")

    def test_mqtt_stop_forces_disconnect(self):
        body = braced(MQTT, r"^void mqttStopOnLinkLoss\(\)\s*\{")
        self.assertIsNotNone(body, "mqttStopOnLinkLoss() not found")
        self.assertIn("MQTTclient.disconnect(true)", body)

    def test_webhook_task_checks_link(self):
        body = braced(WEBHOOK, r"^static void webhookTaskBody\(void \*arg\)\s*\{")
        self.assertIn("isUplinkUp()", body or "", "the webhook task must stop its send/retry on a link loss")
        self.assertNotIn("platformTaskDelay(30000)", body or "", "the 30 s backoff must notice a link loss within 1 s")

    def test_edge_wired_in_background_tasks(self):
        body = braced(MAIN, r"^void doBackgroundTasks\(\)\s*\{")
        self.assertIn("netLinkEdgeTick(isUplinkUp())", body or "", "the edge follows the real uplink, not the AP fallback")

    def test_uplink_excludes_ap_fallback(self):
        """Robert 2026-12-20: silent in AP mode, data only over a real WiFi or Ethernet link."""
        hdr = (FW / "OTGW-firmware.h").read_text(encoding="utf-8")
        body = braced(hdr, r"^inline bool isUplinkUp\(\)\s*\{")
        self.assertIsNotNone(body, "isUplinkUp() not found in OTGW-firmware.h")
        self.assertNotIn("bAPFallback", body, "the AP fallback must not count as an uplink")
        self.assertIn("NET_ETHERNET", body)
        self.assertIn("WL_CONNECTED", body)

    def test_mqtt_state_machine_waits_without_uplink(self):
        body = braced(MQTT, r"^void handleMQTT\(\)\s*\{") or ""
        loop_at = body.find("MQTTclient.loop();")
        gate_at = body.find("if (!isUplinkUp()) return;")
        state_at = body.find("switch")
        self.assertTrue(0 <= loop_at < gate_at, "the pump runs first so a started disconnect completes")
        self.assertTrue(gate_at < state_at, "no connect attempt (state machine) without a real uplink")


if __name__ == "__main__":
    unittest.main()
