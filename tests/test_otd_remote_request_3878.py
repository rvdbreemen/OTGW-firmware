#!/usr/bin/env python3
"""TASK-3878: RR= (MsgID 4, remote request) on OT-Direct reads its value as the PIC and is repeated without an answer.

The PIC (gateway.asm 6.8) reads the code with GetDecimalArg (RemoteRequest :5287: no digit is SE, above 255 is OR) and sends the request
again until the boiler has answered (INITRR, cleared in MessageID4). OT-Direct read the code with atoi(), so RR=abc sent request 0 and
RR=257 sent request 1, and it sent the request once: one lost frame and it was gone. Now it goes out three times at most.

REAL code, cut from OTDirect.ino through tests/test_otd_late_thermostat_1728.py: the RR= branch, the queue, scheduleMasterRequest(),
sendMasterRequestAsync(), handleMasterResponse(), loopOTDirect() and the mode change. The judge is what reaches the boiler port.
STUBBED: ports, timers, web socket and the boiler, which answers MsgID 4 as the case says. NOT covered: a real boiler that locks out.

Old code:  OTGW_OTD_INO=<older OTDirect.ino> python tests/test_otd_remote_request_3878.py
Run:       python tests/test_otd_remote_request_3878.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_otd_gateway_alt_slots as alt  # noqa: E402
import test_otd_late_thermostat_1728 as late  # noqa: E402

BOILER = "    if (id == 127) otMaster.response = frameOf(7, id, 0);\n"
BOILER_4 = """    if (id == 4 && !answer4(q)) {                         // no answer: the library gives up after 1 s
      if (age >= 1000) { otMaster.response = 0; otMaster.status = OpenThermResponseStatus::TIMEOUT; otMaster.answered = true; }
      return;
    }
    if (id == 4) otMaster.response = g_answer4;
    else if (id == 127) otMaster.response = frameOf(7, id, 0);
"""

ANSWER = r"""
static const char* g_case = "ack"; static int g_asked4 = 0; static unsigned long g_answer4 = 0; static size_t g_seen4 = 0;
static unsigned long frameOf(unsigned type, unsigned id, uint16_t data);
// how the boiler answers a WRITE of MsgID 4; it is asked every millisecond, so a frame counts once
static bool answer4(unsigned long q) {
  if (g_seen4 != otMaster.sent.size()) { g_seen4 = otMaster.sent.size(); g_asked4++; }
  const uint8_t code = (uint8_t)((q >> 8) & 0xFF);
  if (!strcmp(g_case, "silent") || (!strcmp(g_case, "third") && g_asked4 < 3) || (!strcmp(g_case, "newer") && code == 1)) return false;
  if (!strcmp(g_case, "invalid")) g_answer4 = frameOf(6, 4, (uint16_t)(code << 8));
  else if (!strcmp(g_case, "unknown")) g_answer4 = frameOf(7, 4, 0);
  else if (!strcmp(g_case, "other")) g_answer4 = frameOf(5, 4, 0x0900);          // accepted, but another request code
  else g_answer4 = frameOf(5, 4, (uint16_t)(code << 8 | 0x80));                   // the low byte is the boiler's own answer
  return true;
}
"""

MAIN = r"""
static std::string g_reply; static int g_logs = 0;
static void rrCommand(const char* value) {
  const char cmd0 = 'R', cmd1 = 'R'; const char* buf = "RR"; char rspBuf[24]; (void)buf;
  auto one = [&]() -> bool {
    if (false) {}
    @RR@
    return true;
  };
  g_reply.clear(); one(); if (g_reply.empty()) g_reply = "none";
}
int main(int argc, char** argv) {
  g_case = argv[1]; const char* value = argc > 2 ? argv[2] : "1"; const std::string act = argc > 3 ? argv[3] : "";
  stream(); g_now = 1000; g_boiler = true; settings.otd.bAutoDetect = false;
  if (act == "master") settings.otd.iMode = OTD_MODE_MASTER, otCurrentMode = OTD_MODE_MASTER;
  if (act == "thermostat") { g_stream.push_back(frameOf(0, 127, 0)); g_thermostat = true; g_nextT = g_now + 700; }   // an ID the boiler lacks: its slot is the gateway's
  bootTail(); run(30000);
  const size_t n0 = otMaster.sent.size(); g_logs = 0;
  if (act != "none") rrCommand(value);
  auto sent4 = [&]() { int n = 0; for (size_t i = n0; i < otMaster.sent.size(); i++) if (idOf(otMaster.sent[i]) == 4) n++; return n; };
  if (act == "newer" || act == "read" || act == "mode" || act == "reset") {
    for (int i = 0; i < 20000 && sent4() == 0; i++) run(1);
    if (act == "newer") rrCommand("10");
    if (act == "read") otCmdEnqueue(OpenTherm::buildRequest(OpenThermMessageType::READ_DATA, static_cast<OpenThermMessageID>(4), 0));   // as PM=4
    if (act == "mode") setOTDirectMode(OTD_MODE_MASTER);
    if (act == "reset") resetTransientState();
  }
  run(120000);
  int n = 0, wrongType = 0; std::string codes;
  uint32_t last0 = 0, gap0 = 0;
  for (size_t i = n0; i < otMaster.sent.size(); i++) { const unsigned long f = otMaster.sent[i];
    if (idOf(f) == 0) { if (last0 && otMaster.sentAt[i] - last0 > gap0) gap0 = otMaster.sentAt[i] - last0; last0 = otMaster.sentAt[i]; }
    if (idOf(f) != 4) continue;
    n++; if (typeOf(f) != 1 || (f & 0xFF)) wrongType++; codes += std::to_string((f >> 8) & 0xFF) + ","; }
  printf("reply=%s sent=%d bad=%d codes=%s logs=%d gap0=%u\n", g_reply.empty() ? "none" : g_reply.c_str(), n, wrongType, codes.empty() ? "-" : codes.c_str(), g_logs, (unsigned)gap0);
  return 0;
}
"""


def source(ino):
    src = Path(ino).read_text(encoding="utf-8").replace("\r\n", "\n")
    whole = ("static void controlBump() {}\n" + late.source(ino))
    head = whole[:whole.index("int main(int argc, char** argv) {")]
    head = late.swap(head, "#define DebugTf(...)     ((void)0)\n",
                     "static int g_rrLogs = 0;\n#define DebugTf(...)     (void)(g_rrLogs += strstr(strFirst(__VA_ARGS__), \"RR=\") ? 1 : 0)\n"
                     "template <class... A> static const char* strFirst(const char* s, A...) { return s; }\n")
    head = late.swap(head, BOILER, BOILER_4)
    head = late.swap(head, "static void world() {\n", ANSWER + "static void world() {\n")
    for name in ("otDirectBridgeProcessStatus", "synthesizeResponse"):
        assert not re.search(r"^static void %s\(" % name, head, re.M), name
    parts = ("static std::string& replyText();\n"
             "static void otDirectBridgeProcessStatus(const char* s) { replyText() = s; }\n"
             "static void synthesizeResponse(const char*, const char* s) { replyText() = s; }\n")
    if "static const char* otdPicDecimalArg(" not in head:
        parts += alt.construct(src, r"^static const char\* otdPicDecimalArg\(") + "\n"
    main = MAIN.replace("@RR@", alt.construct(src, r"^  else if \(cmd0 == 'R' && cmd1 == 'R'\) \{"))
    main = late.swap(main, "static int g_logs = 0;\n", "static std::string& replyText() { return g_reply; }\n#define g_logs g_rrLogs\n")
    return head + parts + main


class RemoteRequest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(source(alt.OTD_INO), encoding="utf-8-sig")
        cls.exe = alt.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if cls.exe is None:
            raise unittest.SkipTest("no C++ compiler")

    def go(self, *args):
        p = subprocess.run([str(self.exe), *args], capture_output=True, text=True, timeout=60)
        if p.returncode:      # a crash is never a red result
            raise RuntimeError("harness exit %d: %s" % (p.returncode, p.stderr))
        r = dict(t.split("=", 1) for t in p.stdout.split())
        return {k: int(v) if v.isdigit() and k != "reply" else v for k, v in r.items()}

    def test_a_value_that_is_no_number_is_refused(self):
        for value, reply in (("abc", "SE"), ("-1", "SE"), ("", "SE"), ("257", "OR"), ("256", "OR")):
            r = self.go("ack", value)
            self.assertEqual((r["reply"], r["sent"]), (reply, 0), (value, r))

    def test_control_0_to_255_go_out_once_when_the_boiler_answers(self):
        for value in ("0", "1", "10", "255"):
            r = self.go("ack", value)
            self.assertEqual((r["reply"], r["codes"], r["bad"], r["logs"]), (value, value + ",", 0, 0), r)

    def test_without_an_answer_it_goes_out_three_times_and_then_one_log_line(self):
        for act in ("", "master", "thermostat"):
            r = self.go("silent", "1", act)
            self.assertEqual((r["codes"], r["bad"], r["logs"]), ("1,1,1,", 0, 1), (act, r))

    def test_it_stops_at_the_first_answer(self):
        self.assertEqual([self.go(c)["sent"] for c in ("invalid", "unknown")], [1, 1])
        r = self.go("third")
        self.assertEqual((r["sent"], r["logs"]), (3, 0), r)

    def test_an_answer_with_another_code_does_not_end_it(self):
        r = self.go("other")
        self.assertEqual((r["sent"], r["logs"]), (3, 1), r)

    def test_a_newer_request_takes_the_place_of_the_old_one(self):
        r = self.go("newer", "1", "newer")
        self.assertEqual((r["codes"], r["logs"]), ("1,10,", 0), r)

    def test_a_newer_request_has_three_turns_of_its_own(self):
        self.assertEqual(self.go("silent", "1", "newer")["codes"], "1,10,10,10,")

    def test_a_read_of_the_same_id_is_no_try_and_does_not_take_its_place(self):
        r = self.go("silent", "1", "read")            # bad counts the one read; it goes out once, the request three times
        self.assertEqual((r["codes"], r["bad"], r["logs"]), ("1,0,1,1,", 1, 1), r)

    def test_a_mode_change_and_gw_r_end_it(self):
        for act in ("mode", "reset"):
            r = self.go("silent", "1", act)
            self.assertEqual((r["sent"], r["logs"]), (1, 0), (act, r))

    def test_the_status_stays_on_time_while_it_is_repeated(self):
        # every request without an answer holds the bus for the library's timeout of 1 s; the status may wait for one of them, not for all three
        for act in ("", "master"):
            before, during = self.go("silent", "1", "none")["gap0"], self.go("silent", "1", act)["gap0"]
            print("status gap ms, mode %r: without RR= %d, with %d" % (act or "gateway", before, during))
            self.assertLess(during, before + 2000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
