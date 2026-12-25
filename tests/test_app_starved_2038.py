#!/usr/bin/env python3
"""TASK-2038 (ADR-330, WiFi only): a gateway that hears web requests but gets no answer out, because memory is nearly used up, is recovered,
also while the router still answers ping. A quiet gateway is never touched.

Part 1 drives the REAL WiFi state machine of networkStuff.ino with the fakes of test_wifi_deadlink.py. Web requests come in at a fixed
rate and are answered or not; the two time stamps (request came in, something was handled) are real times, so the 120 s windows count.
Two forms of the fault, because the old code failed in two ways:
  ping      free heap is fine, the largest block is 2 KB, the router answers: the answer cleared the count every minute
  no ping   free heap is low too, no ping can be sent: the request that came in was taken as proof that the network works
Part 2 compiles the REAL webBeginRequest(), webArmDisconnect() and restAnswerEnded(): which answer counts as sent.
Mutants: every condition has a wrong variant that must turn its own scenario red.

Old against new: OTGW_NETWORK_INO=<old networkStuff.ino> turns the tests of the fault red and leaves the quiet ones green.
Not covered: a real unit (how AsyncTCP and lwIP behave with a 2 KB block). The cable: test_eth_app_starved_3838.py. When MQTT can send, and
requests that the web server refused (ADR-403): test_page_and_mqtt_dead_2038.py.
Run: python tests/test_app_starved_2038.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_wifi_deadlink as dl  # noqa: E402
from test_sat_published_curve import compile_cpp  # noqa: E402

MIN, MAGIC = 60, dl.MAGIC
REASON = "WiFi: app starved, no progress"

MAIN = r"""
static uint32_t g_pollMs = 0;       // a web request every so often (0: none)
static uint32_t g_answerMs = 0;     // one of them is answered every so often (0: never)
static uint32_t g_mqttMs = 0;       // an MQTT message is handled every so often (0: never)
static void live(uint32_t seconds) {
  const uint32_t end = g_ms + seconds * 1000UL;
  while (g_ms < end) {
    if (g_pollMs && g_ms % g_pollMs == 0) g_restAt = g_ms;
    if (g_answerMs && g_ms % g_answerMs == 0) g_progressAt = g_ms;
    if (g_mqttMs && g_ms % g_mqttMs == 0) g_progressAt = g_ms;
    loopWifi();
    g_ms += 100;
  }
}
// Requests without an answer until the count is n, then the page is closed. The last request counts for 120 s more, so two more checks are
// still judged by the app or lie on its edge; the caller decides what the first quiet check sees.
static void closePageAt(uint8_t n) {
  while (wifiDeadProbes < n && g_ms < 7200000UL) {
    if (g_pollMs && g_ms % g_pollMs == 0) g_restAt = g_ms;
    loopWifi();
    g_ms += 100;
  }
  g_pollMs = 0;
  char t[40]; snprintf(t, sizeof t, "page_closed_at_%u", (unsigned)wifiDeadProbes); ev(t);
}
// From here every ping is lost until one check that is not judged by the app has run; then the router answers again.
static void oneLostPing() {
  live(70);                                              // the last check with a request in its window: answered, count n + 1
  g_gwIcmp = false; live(60); g_gwIcmp = true;
  char t[40]; snprintf(t, sizeof t, "after_lost_ping_%u", (unsigned)wifiDeadProbes); ev(t);
}
int main(int argc, char **argv) {
  if (argc < 4) return 2;
  const std::string sc = argv[1];
  g_heap = atoi(argv[2]) ? HEAP_LOW : HEAP_HEALTHY;      // low: no ping can be sent
  const HeapHealthLevel starvedHeap = g_heap;
  g_heap = HEAP_HEALTHY;
  g_softReset = true;
  g_ms = 20000;
#ifdef TASK1450
  g_rtcWifiDeadRestarts.magic = 0x4F544452UL; g_rtcWifiDeadRestarts.count = (uint32_t)atoi(argv[3]);
  captureWifiDeadRestarts();
#endif
  if (sc.rfind("wired", 0) == 0) state.net.eMode = NET_ETHERNET;
  g_powerCut = argc > 4 && atoi(argv[4]) != 0;
  state.mqtt.bConnected = false;
  g_pollMs = 10000; g_answerMs = 10000;
  live(5 * 60);                                          // healthy: the check is armed
  ev("starved");
  g_heap = starvedHeap; g_maxBlock = 2048;
  if (sc == "no_answer" || sc == "wired_no_answer") { g_answerMs = 0; live(40 * 60); }
  else if (sc == "no_answer_mqtt") { g_answerMs = 0; g_freeHeap = 6000; state.mqtt.bConnected = true; live(40 * 60); }   // connected, no room to send
  else if (sc == "rare_requests") { g_answerMs = 0; g_pollMs = 100000; live(40 * 60); }                   // one per 100 s: inside 120 s
  else if (sc == "quiet") { g_pollMs = g_answerMs = 0; live(60 * 60); }                                   // MQTT off, no requests
  else if (sc == "quiet_mqtt") { g_pollMs = g_answerMs = 0; state.mqtt.bConnected = true; live(60 * 60); }
  else if (sc == "answered") { live(60 * 60); }
  else if (sc == "slow_answers") { g_answerMs = 110000; live(60 * 60); }                                  // one per 110 s: inside 120 s
  else if (sc == "mqtt_messages") { g_answerMs = 0; g_mqttMs = 30000; live(60 * 60); }
  else if (sc == "stream") { g_answerMs = 0; g_streamWitness = true; live(60 * 60); }
  else if (sc == "big_block") { g_heap = HEAP_HEALTHY; g_maxBlock = 4096; g_answerMs = 0; live(60 * 60); }
  else if (sc == "now_and_then") { g_answerMs = 0; g_pollMs = 300000; live(60 * 60); }                    // one lost request per 5 min
  else if (sc == "page_closed") { g_answerMs = 0; closePageAt(6); oneLostPing(); live(30 * 60); }
  else if (sc == "page_closed_after_reconnect") {
    g_answerMs = 0;
    while (g_forced == 0 && g_ms < 7200000UL) live(1);
    closePageAt(6); oneLostPing(); live(30 * 60);
  }
  else if (sc == "closed_no_ping") {                     // no ping can be sent: the rule of ADR-258 goes on, from its start
    g_answerMs = 0;
    while (g_forced == 0 && g_ms < 7200000UL) live(1);
    g_pollMs = 0; ev("page_closed"); live(9 * 60);   // 8 checks more would restart it now, the old rule by itself needs 8 quiet ones for a reconnect
  }
  else if (sc == "recovers") {
    for (int i = 0; i < 5; i++) {                        // 6 bad minutes, 2 good ones, again and again
      g_heap = starvedHeap; g_maxBlock = 2048; g_answerMs = 0; live(6 * 60);
      g_heap = HEAP_HEALTHY; g_maxBlock = 31732; g_answerMs = 10000; live(2 * 60);
    }
  }
  else return 3;
  dumpRtc("RTC");
  printf("SUM|forced=%d|restarts=0|begun=%d|ap=%d|viol=%d\n", g_forced, g_begun, g_apFallback, g_violations);
  for (int i = 0; i < g_forced && i < 16; i++) printf("FORCEDAT|%u\n", (unsigned)(g_forcedAt[i] / 1000));
  return 0;
}
"""
START = 5 * MIN + 20      # s: the moment the memory is gone


class Machine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.src = dl.NET_INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    @classmethod
    def build(cls, name, old=None, new="", *more):
        cut = dl.cut_state_machine(cls.src)
        for old, new in ([(old, new)] if old else []) + list(more):
            assert cut.count(old) == 1, "mutation point moved: " + old
            cut = cut.replace(old, new)
        cpp = Path(cls.tmp.name) / (name + ".cpp")
        head = '#define _VERSION_PRERELEASE "beta.1"\n#define TASK1450 1\n'
        main = dl.STATE_MAIN[:dl.STATE_MAIN.index("// One loop pass every 100 ms")] + MAIN
        cpp.write_text(head + dl.STATE_STUBS.replace("@TIMERS@", dl.TIMERS) + cut + main, encoding="utf-8")
        exe = compile_cpp(cpp, Path(cls.tmp.name) / (name + ".exe"))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return exe

    def go(self, exe, sc, low=0, count=0, power_cut=0):
        return dl.parse(subprocess.run([str(exe), sc, str(low), str(count), str(power_cut)], capture_output=True, text=True, check=True).stdout)

    def logs(self, r, needle):
        return [t for t, s in r["LOG"] if needle in s]


class Starved(Machine):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.exe = cls.build("real")

    def acts(self, sc, low):
        r = self.go(self.exe, sc, low)
        self.assertEqual(r["SUM"]["forced"], 1, "%s, low=%d: no reconnect for a gateway that answers nobody" % (sc, low))
        self.assertGreaterEqual(r["FORCEDAT"][0] - START, 7 * MIN, "acted before 8 checks")
        self.assertLessEqual(r["FORCEDAT"][0] - START, 11 * MIN + 30)      # the last answer counts for two more minutes
        self.assertIsNotNone(r["RESTART"], "%s, low=%d: no restart after a reconnect that did not help" % (sc, low))
        self.assertGreaterEqual(r["RESTART"][0] - r["FORCEDAT"][0], 7 * MIN + 30)
        self.assertLessEqual(r["RESTART"][0] - r["FORCEDAT"][0], 9 * MIN + 30)
        self.assertEqual(r["RESTART"][1], REASON)
        self.assertEqual(r["RTC"], (MAGIC, 1), "the restart is not counted")
        return r

    def rests(self, sc, low):
        r = self.go(self.exe, sc, low)
        self.assertEqual((r["SUM"]["forced"], r["RESTART"]), (0, None), "%s, low=%d" % (sc, low))
        return r

    # the quiet gateway first (ADR-330 must)
    def test_a_quiet_gateway_with_mqtt_off_is_left_alone_while_the_router_answers(self):
        self.rests("quiet", 0)

    def test_a_quiet_gateway_that_only_has_mqtt_connected_is_left_alone(self):
        for low in (0, 1):
            self.rests("quiet_mqtt", low)

    # the fault
    def test_requests_without_an_answer_while_the_router_answers_ping(self):
        r = self.acts("no_answer", 0)
        self.assertEqual(self.logs(r, "stopped answering ping"), [], "the router did answer")
        self.assertEqual(len(self.logs(r, "no answer goes out")), 2, "one line per streak")

    def test_requests_without_an_answer_while_no_ping_can_be_sent(self):
        self.acts("no_answer", 1)

    def test_only_connected_to_mqtt_is_no_progress(self):   # and no memory for a value; with room to send: test_page_and_mqtt_dead_2038.py
        for low in (0, 1):
            self.acts("no_answer_mqtt", low)

    def test_a_request_every_100_seconds_is_enough_demand(self):
        self.acts("rare_requests", 0)

    def test_after_three_restarts_only_a_reconnect(self):
        r = self.go(self.exe, "no_answer", 0, count=3)
        self.assertIsNone(r["RESTART"])
        self.assertGreaterEqual(r["SUM"]["forced"], 1)
        self.assertEqual(r["RTC"], (MAGIC, 3))

    def test_a_board_that_needs_a_power_cut_only_reconnects(self):
        for low in (0, 1):
            r = self.go(self.exe, "no_answer", low, power_cut=1)
            self.assertIsNone(r["RESTART"], "a DIYLESS board can hang after a software restart (TASK-3709)")
            self.assertGreaterEqual(r["SUM"]["forced"], 1)
            self.assertEqual(r["RTC"], (MAGIC, 0))

    # at doubt no restart
    def test_a_gateway_that_does_its_work_is_left_alone(self):
        for sc in ("answered", "slow_answers", "mqtt_messages", "stream"):
            for low in (0, 1):
                self.rests(sc, low)

    def test_a_larger_free_block_changes_nothing(self):
        self.rests("big_block", 0)

    def test_a_lost_request_now_and_then_is_no_reason(self):
        self.rests("now_and_then", 0)

    def test_memory_that_comes_back_in_time_starts_the_count_again(self):
        for low in (0, 1):
            self.rests("recovers", low)

    # after the requests stop, nothing that this rule counted or did may be used against a gateway that is quiet by then
    def test_a_page_that_closes_before_the_eighth_check_leaves_no_count(self):
        r = self.go(self.exe, "page_closed", 0)
        self.assertIn("page_closed_at_6", [e for _, e in r["EV"]])
        self.assertEqual((r["SUM"]["forced"], r["RESTART"]), (0, None), "one lost ping of a quiet gateway was the eighth")

    def test_a_page_that_closes_after_the_reconnect_leads_to_no_restart(self):
        r = self.go(self.exe, "page_closed_after_reconnect", 0)
        self.assertIn("page_closed_at_6", [e for _, e in r["EV"]])
        self.assertEqual((r["SUM"]["forced"], r["RESTART"]), (1, None), "one lost ping of a quiet gateway was the step to the restart")

    def test_a_reconnect_by_this_rule_is_no_first_step_of_the_old_rule(self):
        r = self.go(self.exe, "closed_no_ping", 1)
        self.assertEqual((r["SUM"]["forced"], r["RESTART"]), (1, None), "restarted within 9 minutes after the last request")

    def test_the_cable_keeps_its_behaviour(self):
        r = self.rests("wired_no_answer", 0)
        self.assertEqual(self.logs(r, "no answer goes out"), [])


class WrongVariants(Machine):
    """Each condition of the rule, wrong or gone."""

    def forced(self, name, sc, low, old, new):
        r = self.go(self.build(name, old, new), sc, low)
        return r["SUM"]["forced"] + (1 if r["RESTART"] else 0)

    def test_without_the_memory_condition(self):
        self.assertGreater(self.forced("m_heap", "big_block", 0, "armed && maxBlock < WIFI_STARVED_MAXBLOCK && demand", "armed && demand"), 0)

    def test_without_demand(self):
        self.assertGreater(self.forced("m_demand", "quiet", 0, "maxBlock < WIFI_STARVED_MAXBLOCK && demand;", "maxBlock < WIFI_STARVED_MAXBLOCK;"), 0)

    def test_without_progress(self):
        self.assertGreater(self.forced("m_progress", "answered", 0, "appProgressWithin(WIFI_APP_PROGRESS_MS) || ", ""), 0)

    def test_without_port_25238(self):
        self.assertGreater(self.forced("m_stream", "stream", 0, " || otgwStreamRxWithin(WIFI_APP_PROGRESS_MS)", ""), 0)

    def test_with_the_old_witness(self):
        self.assertEqual(self.forced("m_witness", "no_answer", 1, "appJudged ? appProgress : wifiLanTrafficSeen()", "wifiLanTrafficSeen()"), 0)

    def test_with_an_answered_ping_that_clears_the_count(self):
        self.assertEqual(self.forced("m_ping", "no_answer", 0, "if (gatewayAnswered && !appStarved) {", "if (gatewayAnswered) {"), 0)

    def test_with_a_count_that_stays_when_the_requests_stop(self):
        self.assertGreater(self.forced("m_held", "page_closed", 0, "if (gatewayAnswered && appStarved) wifiAppHeldBack = true;", ""), 0)
        exe = self.build("m_clear", "if (wifiAppHeldBack && !appJudged) {", "if (false) {")
        self.assertGreater(self.go(exe, "page_closed")["SUM"]["forced"], 0)
        self.assertIsNotNone(self.go(exe, "page_closed_after_reconnect")["RESTART"])

    def test_with_a_reconnect_that_stays_when_the_requests_stop(self):
        self.assertGreater(self.forced("m_step", "closed_no_ping", 1, "if (appStarved && wifiLanTrafficSeen()) wifiAppHeldBack = true;", ""), 1)

    def test_without_the_question_for_the_power_cut(self):
        exe = self.build("m_power", "noRestart ? (uint8_t)WIFI_DEAD_RESTART_CAP : wifiDeadRestarts", "wifiDeadRestarts")
        self.assertIsNotNone(self.go(exe, "no_answer", power_cut=1)["RESTART"])

    def test_with_the_rule_on_the_cable(self):
        # the free block is not read there; the cable has its own step (ADR-399, test_eth_app_starved_3838.py)
        r = self.go(self.build("m_wired", "linkProbeWired ? UINT32_MAX : platformMaxFreeBlock()", "platformMaxFreeBlock()"), "wired_no_answer")
        self.assertTrue(self.logs(r, "no answer goes out"), "the scenario of the cable cannot see the rule")

    def test_with_a_window_of_one_minute(self):
        self.assertEqual(self.forced("m_window", "rare_requests", 0, "#define WIFI_APP_PROGRESS_MS      120000", "#define WIFI_APP_PROGRESS_MS       60000"), 0)


# --------------------------------------------------------------------------------- part 2: which answer counts as sent
WEB = r"""
#include <cstdint>
#include <cstdio>
#include <functional>
#define WEB_TCP_SEND_CAP 2872
static uint32_t g_ms = 1000;
static uint32_t millis() { return g_ms; }
struct Diag { uint32_t iWebAckAbortCount = 0; }; struct { Diag heapdiag; } state;
struct AsyncClient {
  std::function<void(void *, AsyncClient *, uint32_t)> to; int aborted = 0;
  void *pcb() { return nullptr; }
  uint32_t rx = 0; void setRxTimeout(uint32_t s) { rx = s; } uint32_t getRxTimeout() const { return rx; }
  void onTimeout(std::function<void(void *, AsyncClient *, uint32_t)> f, void *) { to = f; }
  void abort() { aborted++; }                       // like AsyncTCP: the disconnect comes later, as an event of its own
};
struct AsyncWebServerResponse { bool finished = false, failed = false; bool _finished() const { return finished || failed; } bool _failed() const { return failed; } };
struct AsyncWebServerRequest {
  AsyncClient *c; AsyncWebServerResponse *r = nullptr; std::function<void()> bye;
  explicit AsyncWebServerRequest(AsyncClient *cl) : c(cl) {}
  AsyncClient *client() { return c; }
  AsyncWebServerResponse *getResponse() const { return r; }
  void onDisconnect(std::function<void()> f) { bye = f; }
};
static void platformTcpCapSendBuffer(void *, int) {}
static AsyncWebServerRequest *currentRequest; static bool g_responseSent, g_restSlotHeld; static int g_restSizeClass, g_restSizeCap;
static void *g_restStream; struct { int count; } g_pendingHeaders;
static AsyncClient *g_one = nullptr;           // only for the variant with one place
const void *g_webAckAborted = nullptr;         // only for the first draft of this task, which had one place
static int g_released = 0;
void restSlotRelease() { g_released++; }
void restAnswerEnded(AsyncWebServerRequest *req);
@CODE@
static bool ran(AsyncWebServerRequest &q) { g_ms += 200000; q.bye(); return appProgressWithin(1000); }
static void begin(AsyncWebServerRequest &q, bool rest) { webBeginRequest(&q); webArmDisconnect(&q, rest); }
int main() {
  AsyncWebServerResponse sent, half, bad; sent.finished = true; bad.failed = true;
  { AsyncClient c1; AsyncWebServerRequest q(&c1); begin(q, true); q.r = &sent; printf("sent %d\n", ran(q)); }
  { AsyncClient c1; AsyncWebServerRequest q(&c1); begin(q, true); q.r = &half; printf("half %d\n", ran(q)); }
  { AsyncClient c1; AsyncWebServerRequest q(&c1); begin(q, true); q.r = &bad;  printf("failed %d\n", ran(q)); }
  { AsyncClient c1; AsyncWebServerRequest q(&c1); begin(q, true);              printf("none %d\n", ran(q)); }
  { AsyncClient c1; AsyncWebServerRequest q(&c1); begin(q, true); q.r = &sent; c1.to(nullptr, &c1, 5000); printf("unacked %d\n", ran(q)); }
  { AsyncClient c1; AsyncWebServerRequest q(&c1); begin(q, true); q.r = &sent; printf("next %d\n", ran(q)); }
  { AsyncClient c1, c2; AsyncWebServerRequest a(&c1), b(&c2); begin(a, true); begin(b, true); a.r = b.r = &sent;
    c1.to(nullptr, &c1, 5000); printf("other %d\n", ran(b)); printf("unacked2 %d\n", ran(a)); }
  { AsyncClient c1, c2; AsyncWebServerRequest a(&c1), b(&c2); begin(a, true); begin(b, false); a.r = b.r = &sent;      // both time out first
    c1.to(nullptr, &c1, 5000); c2.to(nullptr, &c2, 5000); printf("both1 %d\n", ran(a)); printf("both2 %d\n", ran(b)); }
  { AsyncClient c1; AsyncWebServerRequest f(&c1); begin(f, false); f.r = &sent; c1.to(nullptr, &c1, 5000); printf("file %d\n", ran(f)); }
  printf("released %d aborts %u\n", g_released, (unsigned)state.heapdiag.iWebAckAbortCount);
  return 0;
}
"""


def function(src, head):
    i = src.index(head)
    return src[i:src.index("\n}\n", i) + 3]


class AnswerSent(unittest.TestCase):
    WANT = {"sent": "1", "half": "0", "failed": "0", "none": "0", "unacked": "0", "next": "1", "other": "1", "unacked2": "0",
            "both1": "0", "both2": "0", "file": "0", "released": "9 aborts 5"}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        web, rest = [(dl.FW_DIR / f).read_text(encoding="utf-8").replace("\r\n", "\n") for f in ("webServerCompat.h", "restAPI.ino")]
        mark = "".join(l + "\n" for l in web.splitlines() if l.startswith("#define WEB_RX_ACK_ABORTED"))
        cls.code = mark + (rest[rest.index("static volatile uint32_t g_appProgressMs"):rest.index("bool appProgressWithin(")]
                    + function(rest, "bool appProgressWithin(") + function(rest, "void restAnswerEnded(")
                    + function(web, "inline void webArmDisconnect(") + function(web, "inline void webBeginRequest("))

    def run_it(self, name, old=None, new=""):
        code = self.code
        if old:
            assert code.count(old) == 1, "mutation point moved: " + old
            code = code.replace(old, new)
        cpp = Path(self.tmp.name) / (name + ".cpp")
        cpp.write_text(WEB.replace("@CODE@", code), encoding="utf-8")
        exe = compile_cpp(cpp, Path(self.tmp.name) / (name + (".exe" if os.name == "nt" else "")))
        if exe is None:
            self.skipTest("no host C++ compiler")
        return dict(l.split(" ", 1) for l in subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines())

    def test_only_an_answer_that_left_counts(self):
        self.assertEqual(self.run_it("real"), self.WANT)

    def test_one_place_for_all_connections_is_not_enough(self):
        code = self.code
        for old, new in (("c->setRxTimeout(WEB_RX_ACK_ABORTED);", "g_one = c;"), ("c->getRxTimeout() == WEB_RX_ACK_ABORTED", "g_one == c")):
            self.assertEqual(code.count(old), 1, old)
            code = code.replace(old, new)
        self.assertEqual(self.run_it("m_one", self.code, code)["both1"], "1", "two time-outs in a row are not in the test")

    def test_wrong_variants(self):
        for name, old, new, case in (
                ("m_ack", "c->setRxTimeout(WEB_RX_ACK_ABORTED);", "", "unacked"),
                ("m_failed", " && !r->_failed()", "", "failed"),
                ("m_finished", "r->_finished() && ", "", "half")):
            self.assertNotEqual(self.run_it(name, old, new)[case], self.WANT[case], name)


class Wiring(unittest.TestCase):
    def test_every_mqtt_message_that_comes_in_is_progress(self):
        src = (dl.FW_DIR / "MQTTstuff.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        src = src[src.rindex("static void onMqttMessage("):]      # the definition; the first one is the forward declaration
        body = function(src, "static void onMqttMessage(")
        first = [l.strip() for l in body[body.index("{\n") + 2:].splitlines() if l.strip() and not l.strip().startswith("//")][0]
        self.assertTrue(first.startswith("appProgressNote();"), first)

    def test_a_request_that_comes_in_is_not_progress(self):
        src = (dl.FW_DIR / "restAPI.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertNotIn("appProgressNote", function(src, "void processAPI(AsyncWebServerRequest *request)\n"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
