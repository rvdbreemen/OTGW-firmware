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

Old-vs-fix: OTGW_MAIN_INO / OTGW_WEBHOOK_INO / OTGW_MQTT_INO / OTGW_WS_INO point at other copies; the parent commit's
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


PROG = r"""
#include <cstdio>
#include <cstring>
#include <cstdarg>
#include <cstdint>
#define PSTR(s) (s)
#define F(s) (s)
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
        edge = braced(MAIN, r"^static void netLinkEdgeTick\(bool netUp\)\s*\{")
        hook = braced(WEBHOOK, r"^void evalWebhook\(\)\s*\{")
        assert hook, "evalWebhook() not found"
        code = (("#define HAVE_EDGE 1\n" + edge) if edge else "") + "\n" + hook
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

    def test_webhook_quiet_while_down(self):
        self.run_case("webhook_down")

    def test_webhook_no_send_when_back_to_delivered_state(self):
        self.run_case("webhook_back_to_delivered")

    def test_webhook_redelivery_after_stopped_send(self):
        self.run_case("webhook_redeliver")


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
