#!/usr/bin/env python3
"""TASK-3628 U1b (ADR-364 point 3, Proposed): while Ethernet is the active transport the gateway probe leaves over the
wire, because its raw pcb is bound to the Ethernet interface.

Part 1 cuts the REAL shim platformGatewayProbeBindTo() ([eth-probe-bind:start] .. [eth-probe-bind:end]) and the real
TASK-1450 probe shims out of platform_esp32.h and compiles them against the fake lwIP of tests/test_wifi_deadlink.py,
extended with raw_bind_netif() and esp_netif_get_netif_impl(). Part 2 is a source gate on networkStuff.ino: the wired
probe is bound right after it opens and a probe that could not be bound is closed without a verdict. Mutants of the
real text must turn a check red (the bind removed, the bind outside the core lock, an unbound probe kept).

NOT proven here: that lwIP sends a bound pcb's packets only over that interface. That is raw_bind_netif()'s documented
contract (lwip/raw.h:108 in the prebuilt package); the lwIP source is not in the package and no cabled unit is on the
bench. Run: python tests/test_eth_probe_bound_3628.py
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
from test_wifi_deadlink import SHIM_STUBS  # noqa: E402

PLATFORM_H = Path(os.environ.get("OTGW_PLATFORM_H", REPO / "src" / "libraries" / "Platform" / "src" / "platform_esp32.h"))
NET_INO = Path(os.environ.get("OTGW_NETWORK_INO", REPO / "src" / "OTGW-firmware" / "networkStuff.ino"))
P_START, P_END = "// TASK-1450 probe begin", "// TASK-1450 probe end"
B_START, B_END = "// [eth-probe-bind:start]", "// [eth-probe-bind:end]"

FAKE = r"""
struct esp_netif_obj; typedef struct esp_netif_obj esp_netif_t;
static const netif *g_bound = nullptr; static int g_binds = 0, g_implNull = 0;
static void raw_bind_netif(raw_pcb *p, const netif *n) { NEED_LOCK(); g_bound = n; g_binds++; p->netif_idx = (u8_t)n->id; }
static void *esp_netif_get_netif_impl(esp_netif_t *) { return g_implNull ? nullptr : &g_wire; }
"""
MAIN = r"""
static const u32_t GW = 0x0105A8C0;
// A received frame as the driver task hands it to the interface: no lock held. Returns the result of a probe that saw it.
struct Frame { u8_t b[60]; };
static Frame arpFrame() {
  Frame f; memset(&f, 0, sizeof(f));
  const u8_t kind[10] = { 0x08, 0x06, 0, 1, 0x08, 0, 6, 4, 0, 2 }, gwMac[6] = { 2, 9, 9, 9, 9, 9 };
  memcpy(f.b, g_wire.hwaddr, 6); memcpy(f.b + 6, gwMac, 6); memcpy(f.b + 12, kind, 10); memcpy(f.b + 22, gwMac, 6);
  memcpy(f.b + 28, &GW, 4); memcpy(f.b + 32, g_wire.hwaddr, 6); memcpy(f.b + 38, &g_wire.ip.addr, 4);
  return f;
}
static void hear(Frame f, u16_t len = 60) { pbuf p = { f.b, len, len }; g_wire.input(&p, &g_wire); }
static unsigned probe(Frame f, bool bind = true, u16_t len = 60) {
  platformGatewayProbeBegin(GW, 10);
  if (bind) platformGatewayProbeBindTo((esp_netif_t *)0x1000);
  platformGatewayProbeSend(10);
  hear(f, len);
  return platformGatewayProbeEnd();
}
static void arp() {
  const u8_t all[6] = { 255, 255, 255, 255, 255, 255 };
  Frame f = arpFrame();
  int asked = g_arpAsked; const int passed = g_passed;
  printf("ARP_REPLY|%u\n", probe(f));
  printf("ARP_ASKED|%d|%d\n", g_arpAsked - asked, g_arpFor == GW ? 1 : 0);
  printf("ARP_PASSED|%d\n", g_passed - passed);
  printf("ARP_RESTORED|%d\n", g_wire.input == tcpip_input ? 1 : 0);
  asked = g_arpAsked;
  printf("ARP_WIFI|%u|%d\n", probe(f, false), g_arpAsked - asked);   // not bound: a probe of WiFi
  hear(f); platformGatewayProbeBegin(GW, 10); platformGatewayProbeBindTo((esp_netif_t *)0x1000);
  printf("ARP_BEFORE|%u\n", platformGatewayProbeEnd());             // heard before the probe
  f = arpFrame(); f.b[21] = 1; printf("ARP_REQUEST|%u\n", probe(f));                        // the gateway asks for us
  f = arpFrame(); memcpy(f.b, all, 6); memcpy(f.b + 32, all, 6); memcpy(f.b + 38, &GW, 4);
  printf("ARP_GRATUITOUS|%u\n", probe(f));                          // a reply that nobody asked for
  f = arpFrame(); memcpy(f.b, all, 6); printf("ARP_BROADCAST|%u\n", probe(f));
  f = arpFrame(); f.b[37]++; printf("ARP_OTHER_MAC|%u\n", probe(f));
  f = arpFrame(); f.b[41]++; printf("ARP_OTHER_IP|%u\n", probe(f));
  f = arpFrame(); f.b[31]++; printf("ARP_OTHER_SENDER|%u\n", probe(f));
  f = arpFrame(); f.b[13] = 0; printf("ARP_IP_FRAME|%u\n", probe(f));
  printf("ARP_SHORT|%u\n", probe(arpFrame(), true, 41));
}
int main() {
  esp_netif_t *eth = (esp_netif_t *)0x1000;
  printf("NO_PCB|%d\n", platformGatewayProbeBindTo(eth) ? 1 : 0);
  platformGatewayProbeBegin(0x0158A8C0, 10);
  printf("NULL_HANDLE|%d\n", platformGatewayProbeBindTo(nullptr) ? 1 : 0);
  g_implNull = 1; printf("NO_IMPL|%d\n", platformGatewayProbeBindTo(eth) ? 1 : 0); g_implNull = 0;
  printf("BINDS_BEFORE|%d\n", g_binds);
  printf("BOUND|%d\n", platformGatewayProbeBindTo(eth) ? 1 : 0);
  printf("BOUND_TO_WIRE|%d\n", g_bound == &g_wire ? 1 : 0);
  printf("BINDS|%d\n", g_binds);
  platformGatewayProbeEnd();
  arp();
  printf("LOCK|%d|%d\n", g_lockViolations, g_lock);
  return 0;
}
"""


# (text in platform_esp32.h, replacement, the line that must change)
ARP_MUTANTS = [
    ("6, 4, 0x00, 0x02 };", "6, 4, 0x00, 0x01 };", "ARP_REQUEST"),
    ("  return memcmp(f + 28, &target, 4) == 0            // from the gateway\n", "  return true\n", "ARP_OTHER_SENDER"),
    ("      && memcmp(f, nif->hwaddr, 6) == 0 ", "      ", "ARP_BROADCAST"),
    ("      && memcmp(f + 32, nif->hwaddr, 6) == 0\n", "", "ARP_OTHER_MAC"),
    ("\n      && memcmp(f + 38, &own, 4) == 0;", ";", "ARP_OTHER_IP"),
    ("p->len < 42", "p->len < 14", "ARP_SHORT"),
    ("    if (wire != nullptr && wire->input == platformGatewayProbeInput) wire->input = tcpip_input;\n", "", "ARP_RESTORED"),
    ("      (void)etharp_request(wire, &gw);", "      ", "ARP_ASKED"),
    ("    s.arpReply  = 0;\n", "", "ARP_REQUEST"),
    ("  return tcpip_input(p, nif);\n", "  return 0;\n", "ARP_PASSED"),
]


def run_shim(src, workdir, name):
    a, b = src.find(P_START), src.find(P_END)
    c, d = src.find(B_START), src.find(B_END)
    if min(a, b, c, d) < 0:
        return None
    cpp = Path(workdir) / f"{name}.cpp"
    cpp.write_text(SHIM_STUBS + FAKE + src[a:b] + src[c:d] + MAIN, encoding="utf-8")
    exe = compile_cpp(cpp, Path(workdir) / (f"{name}.exe" if os.name == "nt" else name))
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    return dict(line.split("|", 1) for line in out.splitlines())


def strip_comments(text):
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", text, flags=re.S))


def wired_open(src):
    """The code of linkProbeStart() from the probe open to the end of the function, without comments."""
    a = src.find("static uint8_t linkProbeStart(")
    b = src.find("static uint8_t linkProbeStep(")
    if a < 0 or b < 0:
        return ""
    body = strip_comments(src[a:b])
    return body[body.find("platformGatewayProbeBegin("):]


def gate_findings(src):
    out = []
    t = wired_open(src)
    if "linkProbeIsWired()" not in strip_comments(src):
        return ["no linkProbeIsWired() in networkStuff.ino"]
    m = re.search(r"if \(linkProbeIsWired\(\) && !platformGatewayProbeBindTo\(linkProbeWiredNetif\(\)\)\) \{(.*?)\n  \}", t, re.S)
    if not m:
        return ["the wired probe is not bound right after it opens"]
    if "platformGatewayProbeEnd();" not in m.group(1) or "return LINK_PROBE_NO_WIRE;" not in m.group(1):
        out.append("a wired probe that could not be bound is not closed")
    if t.find("wifiProbeOpen       = true;") < m.start():
        out.append("the probe is marked open before the bind")
    if len(re.findall(r"platformGatewayProbeBegin\(", strip_comments(src))) != 1:
        out.append("more than one place opens a probe")
    return out


class Shim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = PLATFORM_H.read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.r = run_shim(cls.src, cls.tmp.name, "shim")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def need(self):
        self.assertIsNotNone(self.r, "platformGatewayProbeBindTo() is not in platform_esp32.h")
        return self.r

    def test_an_open_probe_is_bound_to_the_interface_of_the_handle(self):
        r = self.need()
        self.assertEqual((r["BOUND"], r["BOUND_TO_WIRE"], r["BINDS"]), ("1", "1", "1"))

    def test_nothing_to_bind_reports_false_and_binds_nothing(self):
        r = self.need()
        self.assertEqual((r["NO_PCB"], r["NULL_HANDLE"], r["NO_IMPL"], r["BINDS_BEFORE"]), ("0", "0", "0", "0"))

    def test_an_arp_reply_to_us_is_an_answer(self):
        r = self.need()
        self.assertEqual((r["ARP_REPLY"], r["ARP_ASKED"], r["ARP_PASSED"]), ("128", "1|1", "1"))

    def test_the_input_function_is_back_after_the_probe(self):
        self.assertEqual(self.need()["ARP_RESTORED"], "1")

    def test_other_frames_are_no_answer(self):
        r = self.need()
        names = ("BEFORE", "REQUEST", "GRATUITOUS", "BROADCAST", "OTHER_MAC", "OTHER_IP", "OTHER_SENDER", "IP_FRAME", "SHORT")
        self.assertEqual({n: r["ARP_" + n] for n in names}, dict.fromkeys(names, "0"))

    def test_a_probe_of_wifi_asks_and_hears_no_arp(self):
        self.assertEqual(self.need()["ARP_WIFI"], "0|0")

    def test_every_arp_rule_has_a_mutant_that_turns_it_red(self):
        self.need()
        for i, (old, new, key) in enumerate(ARP_MUTANTS):
            with self.subTest(key, i=i):
                self.assertEqual(self.src.count(old), 1, old)
                self.assertNotEqual(run_shim(self.src.replace(old, new), self.tmp.name, "arp%d" % i)[key], self.r[key])

    def test_the_bind_runs_under_the_core_lock(self):
        self.assertEqual(self.need()["LOCK"], "0|0")

    def test_mutant_without_the_bind_goes_red(self):
        self.need()
        old = "raw_bind_netif(s.pcb, nif);"
        self.assertEqual(self.src.count(old), 1)
        with tempfile.TemporaryDirectory() as d:
            r = run_shim(self.src.replace(old, ""), d, "m1")
        self.assertNotEqual(r["BOUND_TO_WIRE"], "1")

    def test_mutant_with_the_bind_outside_the_lock_goes_red(self):
        self.need()
        c, d_ = self.src.find(B_START), self.src.find(B_END)
        block = self.src[c:d_]
        self.assertEqual(block.count("LOCK_TCPIP_CORE();"), 2)   # LOCK and UNLOCK both contain the text
        mutated = block.replace("  LOCK_TCPIP_CORE();\n", "", 1).replace("  UNLOCK_TCPIP_CORE();\n", "", 1)
        with tempfile.TemporaryDirectory() as d:
            r = run_shim(self.src[:c] + mutated + self.src[d_:], d, "m2")
        self.assertNotEqual(r["LOCK"], "0|0")


RECOVERY = re.compile(r"\b(doRestart|wifiDeadLinkReconnect|platformWifiForceReconnect|writeWifiDeadRestarts|"
                      r"wifiMarkSkipPortal|switchToWiFi|startAPFallback|ESP\.restart)\b")
WIRE_STEP = re.compile(r"\b(ethDeadUseWiFi|ethDeadRestart)\(")   # ADR-364 point 5; behaviour: test_eth_dead_recovery_3628.py
LOW_LEVEL = re.compile(r"\b(raw_bind_netif|esp_netif_get_netif_impl)\b")


def function(code, head):
    a = code.find(head)
    return code[a:code.find("\n}\n", a)] if a >= 0 else ""


def verdict_findings(src):
    """The wired dead verdict stores its record and the armed gateway, then takes a step of its own (ADR-364), and
    returns before any recovery step of the WiFi path."""
    code = strip_comments(src)
    a = code.find("static void handleWifiProbeVerdict(")
    b = code.find("static bool wifiProbeStarvedDead(")
    if a < 0 or b < 0:
        return ["handleWifiProbeVerdict() not found"]
    body = code[a:b]
    dead = body.find("if (wifiArmedGateway == 0) return;")   # below it: the unanswered probe (the answered part ends in a return)
    if dead < 0:
        return ["the dead part of handleWifiProbeVerdict() not found"]
    body = body[dead:]
    m = re.search(r"\n  if \(linkProbeWired\) \{\n(.*?)\n  \}\n", body, re.S)
    if not m:
        return ["no wired branch in handleWifiProbeVerdict()"]
    out = []
    if RECOVERY.search(m.group(1)):
        out.append("the wired branch calls a recovery step of the WiFi path")
    if "if (!ethResetBegin(ETH_RESET_BY_VERDICT, deadProbes)) ethDeadStep(deadProbes, false, true);" not in m.group(1):
        out.append("the wired branch does not try the chip reset first (ADR-372) and then the step of ADR-364")
    if WIRE_STEP.search(m.group(1)):
        out.append("the wired branch takes a step past ethDeadStep()")
    dead_step = function(code, "static void ethDeadStep(")
    if RECOVERY.search(dead_step):
        out.append("ethDeadStep() calls a recovery step of the WiFi path")
    steps = [s.start() for s in WIRE_STEP.finditer(dead_step)]
    if len(steps) != 2:
        out.append("ethDeadStep() does not take the two steps of ADR-364")
    for first in ("linkDeadRecordVerdict(", "g_rtcEthDead.gateway ="):
        i = dead_step.find(first)
        if i < 0 or (steps and i > steps[0]):
            out.append("a recovery step runs before " + first)
    begin = function(code, "static bool ethResetBegin(")
    if not 0 <= begin.find("linkDeadRecordVerdict(") < begin.find("ethResetStart("):
        out.append("a chip reset starts before its record")
    if not m.group(1).rstrip().endswith("return;"):
        out.append("the wired branch falls through to the WiFi recovery")
    first = RECOVERY.search(body)
    if first and first.start() < m.start():
        out.append("a recovery step runs before the wired branch")
    return out


class WiredProbeGate(unittest.TestCase):
    src = NET_INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_the_wired_verdict_stores_first_and_runs_no_step_of_the_wifi_path(self):
        self.assertEqual(verdict_findings(self.src), [])

    def test_mutant_wired_branch_falls_through_goes_red(self):
        old = """    if (!ethResetBegin(ETH_RESET_BY_VERDICT, deadProbes)) ethDeadStep(deadProbes, false, true);
    return;
"""
        self.assertEqual(self.src.count(old), 1)
        self.assertNotEqual(verdict_findings(self.src.replace(old, old.replace("    return;\n", ""))), [])

    def test_mutant_step_before_the_record_goes_red(self):
        old = "  linkDeadRecordVerdict(deadProbes, step, follow, store || step == LINK_DEAD_STEP_RESTART);\n"
        self.assertEqual(self.src.count(old), 1)
        last = "  else if (step == LINK_DEAD_STEP_RESTART) ethDeadRestart();\n"
        self.assertNotEqual(verdict_findings(self.src.replace(old, "").replace(last, last + old)), [])

    def test_mutant_wired_branch_restarts_goes_red(self):
        old = "    wifiDeadReconnectDone = true;\n    if (wifiArmedGateway != 0) g_rtcEthDead.gateway"
        self.assertEqual(self.src.count(old), 1)
        self.assertNotEqual(verdict_findings(self.src.replace(old, "    doRestart(\"x\");\n" + old)), [])

    def test_mutant_wire_step_calls_the_wifi_recovery_goes_red(self):
        old = "  if (step == LINK_DEAD_STEP_WIFI) ethDeadUseWiFi();\n"
        self.assertEqual(self.src.count(old), 1)
        self.assertNotEqual(verdict_findings(self.src.replace(old, old + "  wifiDeadLinkReconnect();\n")), [])

    def test_mutant_chip_reset_before_its_record_goes_red(self):
        old = "  linkDeadRecordVerdict(deadProbes, LINK_DEAD_STEP_CHIP, false, !early || !r.earlyStored);\n"
        self.assertEqual(self.src.count(old), 1)
        self.assertNotEqual(verdict_findings(self.src.replace(old, "")), [])

    def test_bind_and_interface_lookup_stay_in_the_platform_header(self):
        hits = []
        for path in sorted(NET_INO.parent.glob("*.ino")) + sorted(NET_INO.parent.glob("*.h")) + sorted(NET_INO.parent.glob("*.cpp")):
            for i, line in enumerate(strip_comments(path.read_text(encoding="utf-8", errors="replace")).splitlines()):
                if LOW_LEVEL.search(line):
                    hits.append("%s:%d" % (path.name, i + 1))
        self.assertEqual(hits, [])

    def test_the_wired_probe_is_bound_or_closed(self):
        self.assertEqual(gate_findings(self.src), [])

    def test_mutant_bind_removed_goes_red(self):
        m = re.search(r"\n  if \(linkProbeIsWired\(\) && !platformGatewayProbeBindTo\(linkProbeWiredNetif\(\)\)\) \{.*?\n  \}\n", self.src, re.S)
        self.assertIsNotNone(m, "bind call not found")
        self.assertNotEqual(gate_findings(self.src[:m.start()] + "\n" + self.src[m.end():]), [])

    def test_mutant_unbound_probe_kept_open_goes_red(self):
        m = re.search(r"(if \(linkProbeIsWired\(\) && !platformGatewayProbeBindTo\(linkProbeWiredNetif\(\)\)\) \{)(.*?)(\n  \})", self.src, re.S)
        self.assertIsNotNone(m, "bind call not found")
        mutated = self.src[:m.start(2)] + m.group(2).replace("(void)platformGatewayProbeEnd();", "") + self.src[m.end(2):]
        self.assertNotEqual(gate_findings(mutated), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
