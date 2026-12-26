#!/usr/bin/env python3
"""TASK-3213 P4/P5 (Robert 2026-12-03: Q1 A, Q2 A, Q3 A): the maintainer stops and resumes a gateway on its device record.

Compiles the REAL remoteTelemetryApplyStop() and remoteTelemetrySeqPeek() of RemoteTelemetryDevice.h against stubs (locks that
can time out, a ring that records upSkip) and checks:
  1  a stopped flag stops capture (pause marker, UpdateActive) and remembers the first seq given after the stop
  2  clearing it skips [stop seq, resume seq) for the uploader (records a local recording made meanwhile are never sent),
     restarts capture and writes the resume marker
  3  a resume that cannot read the seq (recorder lock busy) stays stopped, then resumes when the lock is free (fail closed)
  4  a stop that cannot read the seq is not applied and is retried by the next call; it never stores 0 as the boundary, because
     the resume would then skip every unsent record from before the stop (Robert 2026-12-03, Q1 A: they stay and are sent)
  4b the boundary is read before the stop and again after the pause marker; when only the second read fails the first stays
     (never later than the true boundary, so a stopped record is still never sent), not 0
  5  a flag that did not change does nothing
  6  a gateway that is not opted in ignores the flag
  7  a local recording keeps capture on during the stop: the open record is closed at the stop
The rest (uploader and capture gates, the health key) is checked in the source text. The ring side (skip windows, full ring)
is test_rec_ring_upload_cursor.py case 12. Run: python tests/test_remote_telemetry_stop_resume.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402
import test_remote_telemetry_seq_fail_closed as seq  # noqa: E402

SRC = seq.SRC

STUBS = r"""
struct RCfg { bool stopped; };
static RCfg remoteTelemetryRemote = {false};
static bool remoteTelemetryWanted = true;
static volatile bool remoteTelemetryStopped = false;
static uint64_t remoteTelemetryStopSeq = 0;
static const char *remoteTelemetryPauseWhy = nullptr;
static bool remoteTelemetryActive = true;
static int g_upd = 0, g_pause = 0, g_resume = 0, g_close = 0;
static void remoteTelemetryUpdateActive() { g_upd++; remoteTelemetryActive = remoteTelemetryLocalOn || !remoteTelemetryStopped; }
static void remoteTelemetryEvUploadPause(bool p, const char *) { if (p) g_pause++; else g_resume++; }
static void remoteTelemetryEvStop(bool p, const char *) { if (p) g_pause++; else g_resume++; }   // the real one is in class Markers
static volatile bool remoteTelemetryBlockedNow = false;
static bool remoteTelemetryUploadPaused = false;
static int64_t remoteTelemetryNowUs() { return 0; }
static void remoteTelemetryCloseLocked(int64_t) { g_close++; }
"""

MAIN = r"""
static void show(const char *tag) {
  printf("%s stopped=%d stopSeq=%llu upd=%d pause=%d resume=%d close=%d skips=%d from=%llu to=%llu active=%d why=%d\n", tag,
         (int)remoteTelemetryStopped, (unsigned long long)remoteTelemetryStopSeq, g_upd, g_pause, g_resume, g_close,
         remoteTelemetryRing.skips, (unsigned long long)remoteTelemetryRing.skipFrom, (unsigned long long)remoteTelemetryRing.skipTo,
         (int)remoteTelemetryActive, remoteTelemetryPauseWhy ? 1 : 0);
}
int main(int argc, char **argv) {
  const char *c = argc > 1 ? argv[1] : "";
  g_has_psram = true; g_init_ok = true; g_psram_free = 1930000;
  remoteTelemetryRingEnsure();
  remoteTelemetrySeqNext = 100;
  if (c[0] == '1') { remoteTelemetryRemote.stopped = true; remoteTelemetryApplyStop(); show("A"); }
  else if (c[0] == '2') {
    remoteTelemetryRemote.stopped = true; remoteTelemetryApplyStop();
    remoteTelemetrySeqNext = 140;                                   // a local recording made records meanwhile
    remoteTelemetryRemote.stopped = false; remoteTelemetryApplyStop(); show("A");
  } else if (c[0] == '3') {
    remoteTelemetryRemote.stopped = true; remoteTelemetryApplyStop();
    remoteTelemetrySeqNext = 140;
    remoteTelemetryRemote.stopped = false; g_failRec = true; remoteTelemetryApplyStop(); show("busy");
    g_failRec = false; remoteTelemetryApplyStop(); show("free");
  } else if (c[0] == '4') {
    remoteTelemetryRemote.stopped = true; g_failRec = true; remoteTelemetryApplyStop(); show("busy");   // the recorder lock is busy
    g_failRec = false; remoteTelemetryApplyStop(); show("free");                                        // the next call stops it
  } else if (c[0] == '8') {
    remoteTelemetryRemote.stopped = true; g_failRecNth = 2; remoteTelemetryApplyStop(); show("A");        // the read after the marker fails
  } else if (c[0] == '5') { remoteTelemetryApplyStop(); show("A"); }
  else if (c[0] == '6') { remoteTelemetryWanted = false; remoteTelemetryRemote.stopped = true; remoteTelemetryApplyStop(); show("A"); }
  else if (c[0] == '7') { remoteTelemetryLocalOn = true; remoteTelemetryRemote.stopped = true; remoteTelemetryApplyStop(); show("A"); }
  return 0;
}
"""


class StopResume(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        heads = ["static bool remoteTelemetryRingEnsure() {", "static bool remoteTelemetrySeqPeek(uint64_t &out) {",
                 "static void remoteTelemetryApplyStop() {"]
        body = "".join(seq.extract(cls.dev, h) for h in heads)
        cls.body = body
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "stop.cpp"
        cpp.write_text(seq.build_pre() + STUBS + body + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("stop.exe" if os.name == "nt" else "stop"))
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, c):
        out = subprocess.run([str(self.exe), c], capture_output=True, text=True, check=True).stdout.strip().splitlines()
        print(f"  {c}: {out}")
        return [dict(kv.split("=") for kv in l.split()[1:]) for l in out]

    def test_1_stop_flag_stops_capture_and_marks_the_boundary(self):
        (r,) = self.run_case("1")
        self.assertEqual((r["stopped"], r["stopSeq"], r["pause"], r["upd"], r["active"]), ("1", "100", "1", "1", "0"))

    def test_2_resume_skips_what_was_captured_meanwhile_and_restarts(self):
        (r,) = self.run_case("2")
        self.assertEqual((r["stopped"], r["skips"], r["from"], r["to"]), ("0", "1", "100", "140"))
        self.assertEqual((r["resume"], r["upd"], r["active"]), ("1", "2", "1"))

    def test_3_resume_without_the_seq_stays_stopped_then_resumes(self):
        busy, free = self.run_case("3")
        self.assertEqual((busy["stopped"], busy["skips"], busy["resume"]), ("1", "0", "0"), "no seq, no resume: a stopped record could be sent")
        self.assertEqual((free["stopped"], free["skips"], free["from"], free["to"]), ("0", "1", "100", "140"))

    def test_4_stop_without_the_seq_is_not_applied_and_the_next_call_stops_it(self):
        busy, free = self.run_case("4")
        self.assertEqual((busy["stopped"], busy["pause"], busy["upd"], busy["close"], busy["stopSeq"]), ("0", "0", "0", "0", "0"),
                         "no boundary, no stop: nothing is half applied")
        self.assertEqual((free["stopped"], free["stopSeq"], free["pause"]), ("1", "100", "1"),
                         "the retry stops with the real boundary; 0 would make the resume skip every unsent record from before the stop")

    def test_4b_a_failed_second_read_keeps_the_first_boundary_not_zero(self):
        (r,) = self.run_case("8")
        self.assertEqual((r["stopped"], r["stopSeq"], r["pause"]), ("1", "100", "1"))

    def mutant_rows(self, old, new, case):
        body = self.body
        self.assertEqual(body.count(old), 1, f"mutant text {old!r}")
        with tempfile.TemporaryDirectory() as d:
            cpp = Path(d) / "mut.cpp"
            cpp.write_text(seq.build_pre() + STUBS + body.replace(old, new) + MAIN, encoding="utf-8")
            exe = compile_cpp(cpp, Path(d) / ("mut.exe" if os.name == "nt" else "mut"))
            out = subprocess.run([str(exe), case], capture_output=True, text=True, check=True).stdout.strip().splitlines()
        return [dict(kv.split("=") for kv in l.split()[1:]) for l in out]

    def test_mutant_second_read_falls_back_to_zero(self):
        (r,) = self.mutant_rows("s = before;", "s = 0;", "8")
        self.assertEqual(r["stopSeq"], "0", "the mutant stores 0, which test_4b rejects")

    def test_mutant_no_first_read_applies_the_stop_without_a_boundary(self):
        busy, _ = self.mutant_rows("if (!remoteTelemetrySeqPeek(before)) return;", "(void)remoteTelemetrySeqPeek(before);", "4")
        self.assertEqual((busy["stopped"], busy["stopSeq"]), ("1", "0"), "the mutant stops with boundary 0, which test_4 rejects")

    def test_5_unchanged_flag_does_nothing(self):
        (r,) = self.run_case("5")
        self.assertEqual((r["stopped"], r["upd"], r["pause"], r["resume"]), ("0", "0", "0", "0"))

    def test_6_not_opted_in_ignores_the_flag(self):
        (r,) = self.run_case("6")
        self.assertEqual((r["stopped"], r["upd"], r["pause"]), ("0", "0", "0"))

    def test_7_local_recording_keeps_capture_but_closes_the_record(self):
        (r,) = self.run_case("7")
        self.assertEqual((r["stopped"], r["active"], r["close"]), ("1", "1", "1"))


MARK_STUBS = r"""
#include <string>
namespace rtel { static const uint8_t EV_PAUSE = 7; }
enum { SVC_OFF, SVC_PROBE, SVC_UP, SVC_BACKOFF };
static int remoteTelemetrySvc = SVC_PROBE;
static uint8_t remoteTelemetryBackoffStep = 3;
static char remoteTelemetryUid[16] = "testunit01";
struct RCfg { bool stopped; };
static RCfg remoteTelemetryRemote = {false};
static bool remoteTelemetryWanted = true;
static volatile bool remoteTelemetryStopped = false;
static volatile bool remoteTelemetryBlockedNow = false;
static uint64_t remoteTelemetryStopSeq = 0;
static const char *remoteTelemetryPauseWhy = nullptr;
static bool remoteTelemetryActive = true;
static void remoteTelemetryUpdateActive() { remoteTelemetryActive = remoteTelemetryLocalOn || !remoteTelemetryStopped; }
static int64_t remoteTelemetryNowUs() { return 0; }
static void remoteTelemetryCloseLocked(int64_t) {}
static std::string g_marks;                       // every EV_PAUSE written: P(reason) for a pause, R(reason) for a resume
struct RemoteTelemetryEv {
  uint8_t kind = 0; std::string why;
  void u8(uint8_t v) { kind = v; }
  void textz(const char *t) { why = t; }
  void send(uint8_t ev) { if (ev == rtel::EV_PAUSE) g_marks += (kind ? "P(" : "R(") + why + ")"; }
};
static bool remoteTelemetryUploadPaused = false;
"""

MARK_MAIN = r"""
int main(int argc, char **argv) {
  const char *c = argc > 1 ? argv[1] : "";
  g_has_psram = true; g_init_ok = true; g_psram_free = 1930000;
  remoteTelemetryRingEnsure();
  remoteTelemetrySeqNext = 100;
  if (c[0] == '2') remoteTelemetryEvUploadPause(true, "service unreachable");   // a backoff ran before the login
  if (c[0] == '1' || c[0] == '2') {
    remoteTelemetryRemote.stopped = true; remoteTelemetryApplyStop();   // the login reply says stopped (remoteTelemetryLogin)
    remoteTelemetryResume();                                            // then the loop sees the 200
    remoteTelemetryApplyStop();                                         // later ticks change nothing
    printf("stopped %s\n", g_marks.c_str());
    remoteTelemetrySeqNext = 140;
    remoteTelemetryRemote.stopped = false; remoteTelemetryApplyStop();  // the maintainer clears the flag
    printf("cleared %s\n", g_marks.c_str());
  } else if (c[0] == '3') {                                             // stopped, then blocked (remoteTelemetryBlocked order)
    remoteTelemetrySvc = SVC_UP;
    remoteTelemetryRemote.stopped = true; remoteTelemetryApplyStop();
    remoteTelemetryBlockedNow = true; remoteTelemetryRemote.stopped = false; remoteTelemetryApplyStop();
    remoteTelemetryEvUploadPause(true, "blocked by the collection point");
    printf("blocked %s skips=%d stopped=%d\n", g_marks.c_str(), remoteTelemetryRing.skips, (int)remoteTelemetryStopped);
  } else if (c[0] == '5') {                                             // stopped, then blocked while the recorder lock is busy
    remoteTelemetrySvc = SVC_UP;
    remoteTelemetryRemote.stopped = true; remoteTelemetryApplyStop();
    remoteTelemetryBlockedNow = true; remoteTelemetryRemote.stopped = false;
    g_failRec = true; remoteTelemetryApplyStop();                       // remoteTelemetryBlocked: the resume cannot read the seq
    printf("busy stopped=%d active=%d\n", (int)remoteTelemetryStopped, (int)remoteTelemetryActive);
    remoteTelemetrySvc = SVC_BACKOFF; g_failRec = false; remoteTelemetryApplyStop();   // the next loop tick in the backoff
    printf("tick stopped=%d active=%d skips=%d\n", (int)remoteTelemetryStopped, (int)remoteTelemetryActive, remoteTelemetryRing.skips);
  } else if (c[0] == '4') {                                             // control: no stop, a backoff, then a good login
    remoteTelemetryEvUploadPause(true, "service unreachable");
    remoteTelemetryResume();
    printf("resumed %s\n", g_marks.c_str());
  }
  return 0;
}
"""


class Markers(unittest.TestCase):
    """The EV_PAUSE markers of a stop and a resume (otgw-dev-2 review 2026-12-19). Compiles the REAL remoteTelemetryEvUploadPause,
    remoteTelemetryResume and remoteTelemetryApplyStop (and the stop marker helper when it exists); only the event writer is a
    stub that logs each marker. A stop learnt at a login (the loop's Resume follows) or during a backoff (the pause latch is
    already set) must still give one stop marker, no resume marker while stopped, and one resume marker when it is cleared."""

    @classmethod
    def setUpClass(cls):
        dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        heads = ["static bool remoteTelemetryRingEnsure() {", "static bool remoteTelemetrySeqPeek(uint64_t &out) {",
                 "static void remoteTelemetryEvUploadPause(bool paused, const char *why) {"]
        if "static void remoteTelemetryEvStop(" in dev:
            heads.append("static void remoteTelemetryEvStop(")
        heads += ["static void remoteTelemetryResume() {", "static void remoteTelemetryApplyStop() {"]
        body = "".join(seq.extract(dev, h) for h in heads)
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "mark.cpp"
        cpp.write_text(seq.build_pre() + MARK_STUBS + body + MARK_MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("mark.exe" if os.name == "nt" else "mark"))
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rows(self, c):
        out = subprocess.run([str(self.exe), c], capture_output=True, text=True, check=True).stdout.strip().splitlines()
        print(f"  {c}: {out}")
        return {l.split(" ", 1)[0]: (l.split(" ", 1)[1] if " " in l else "") for l in out}

    STOP = "P(stopped by the collection point)"
    BACK = "R(upload resumed after a stop)"

    def test_m1_stop_learnt_at_login_keeps_its_markers(self):
        r = self.rows("1")
        self.assertEqual(r["stopped"], self.STOP, "while stopped no resume marker: the login's Resume must not claim the upload is back")
        self.assertEqual(r["cleared"], self.STOP + self.BACK, "the real resume must write its marker")

    def test_m2_stop_learnt_during_a_backoff_keeps_its_markers(self):
        r = self.rows("2")
        self.assertEqual(r["stopped"], "P(service unreachable)" + self.STOP, "the stop marker is written although the latch was set")
        self.assertEqual(r["cleared"], "P(service unreachable)" + self.STOP + self.BACK)

    def test_m3_block_ends_a_stop_without_a_resume_marker(self):
        r = self.rows("3")
        self.assertEqual(r["blocked"], self.STOP + "P(blocked by the collection point) skips=1 stopped=0",
                         "blocked beats stopped: the skip window holds, no resume is claimed, the block writes its own marker")

    def test_m5_block_with_a_busy_lock_ends_the_stop_on_the_next_tick(self):
        r = self.rows("5")
        self.assertEqual(r["busy"], "stopped=1 active=0", "premise: a busy recorder lock keeps the stop for now")
        self.assertEqual(r["tick"], "stopped=0 active=1 skips=1", "the next tick ends it: capture goes on into the ring for the block")

    def test_m4_control_plain_resume_after_a_backoff(self):
        r = self.rows("4")
        self.assertEqual(r["resumed"], "P(service unreachable)R(upload resumed)")


class Wiring(unittest.TestCase):
    """What does not compile on the host is read from the source."""

    @classmethod
    def setUpClass(cls):
        cls.dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_capture_and_uploader_honour_the_stop(self):
        ua = seq.extract(self.dev, "static void remoteTelemetryUpdateActive() {")
        self.assertIn("!remoteTelemetryStopped", ua[ua.index("bool want"):ua.index("\n", ua.index("bool want"))])
        self.assertIn("remoteTelemetrySvc == SVC_UP && !remoteTelemetryStopped && isNetworkUp()", self.dev)

    def test_local_recording_is_not_stopped(self):
        ua = seq.extract(self.dev, "static void remoteTelemetryUpdateActive() {")
        line = ua[ua.index("bool want"):ua.index("\n", ua.index("bool want"))]
        self.assertTrue(line.index("remoteTelemetryLocalOn") < line.index("!remoteTelemetryStopped"),
                        "a recording the user made on this unit goes on (LAN only)")

    def test_the_flag_is_applied_from_every_record_read(self):
        self.assertIn("remoteTelemetryApplyStop();", seq.extract(self.dev, "static void remoteTelemetryApplyRemote() {"))

    def test_a_pending_stop_change_is_retried_every_tick_also_while_not_up(self):
        """Blocked beats stopped (Robert 2026-12-03 Q2 A): when the resume inside remoteTelemetryBlocked cannot read the seq, the
        loop must retry it in the backoff too, where it does not call ApplyRemote; otherwise capture stays off until the next probe."""
        task = seq.extract(self.dev, "static void remoteTelemetryTask(void *) {")
        branch = task[task.index("if (remoteTelemetrySvc != SVC_UP) {"):]
        self.assertIn("remoteTelemetryApplyStop();", branch[:branch.index("remoteTelemetryProbe(")])

    def test_health_says_stopped(self):
        rest = (SRC / "restAPI.ino").read_text(encoding="utf-8")
        self.assertIn('je.field(F("stopped"), rt.stopped);', rest)
        self.assertIn("h.stopped = remoteTelemetryStopped;", self.dev)
    def test_health_says_blocked_and_poll_minutes(self):
        """Coordinator 2026-12-03 23:00 (ADR-317): state stays off|connected|error|connecting; bools stopped and blocked and the poll
        period in minutes are added. blocked = the last login or upload answered 403 otgw-blocked; the poll period comes from the
        one constant the refresh uses, never a second 15."""
        rest = (SRC / "restAPI.ino").read_text(encoding="utf-8")
        hdr = (SRC / "RemoteTelemetry.h").read_text(encoding="utf-8")
        self.assertIn('je.field(F("blocked"), rt.blocked);', rest)
        self.assertIn('je.field(F("poll_minutes"), rt.pollMinutes);', rest)
        self.assertIn("bool blocked;", hdr)
        self.assertIn("pollMinutes;", hdr)
        self.assertIn("h.blocked = remoteTelemetryBlockedNow;", self.dev)
        self.assertIn("h.pollMinutes = (uint32_t)(REMOTE_TELEMETRY_REFRESH_MS / 60000UL);", self.dev)
        blocked_fn = seq.extract(self.dev, "static void remoteTelemetryBlocked() {")
        self.assertIn("remoteTelemetryBlockedNow = true;", blocked_fn)
        self.assertIn("remoteTelemetryBlockedNow = false;", seq.extract(self.dev, "static void remoteTelemetryResume() {"))
        self.assertIn('rt.svc == 2 || rt.svc == 3) ? "error"', rest)   # state unchanged

    def test_user_off_clears_stopped_and_blocked(self):
        """TASK-3213 (otgw-dev-2 2026-12-19): the user's Off forgets the collection point's stop and block, so the health of a unit
        that is switched off never says stopped or blocked, and a later Yes starts from the record it reads at its first login."""
        off = seq.extract(self.dev, "static void remoteTelemetryStop() {")
        for line in ("remoteTelemetryStopped = false;", "remoteTelemetryBlockedNow = false;", "remoteTelemetryRemote.stopped = false;"):
            self.assertIn(line, off)

    def test_blocked_ends_a_stop_and_keeps_its_skip_window(self):
        """Robert 2026-12-03 Q2 A (ADR-317 part B): blocked beats stopped. The block clears the record (stopped false) and applies it
        before it pauses, so the stop ends through the normal resume path: the records captured while stopped get their skip window
        and are never sent, and capture goes on into the ring for the block."""
        b = seq.extract(self.dev, "static void remoteTelemetryBlocked() {")
        self.assertIn("remoteTelemetryRemote = {rtel::RM_DEFAULT, 0, 0, false};", b)
        self.assertLess(b.index("remoteTelemetryApplyRemote();"), b.index("remoteTelemetryPause(true);"))

    def test_blocked_keeps_the_opt_in_on_and_backs_off(self):
        """TASK-2904 AC2 (rewritten 2026-12-20: ADR-299 Must Not, kept by ADR-317 part A): a 403 otgw-blocked reply never turns the opt-in
        off. remoteTelemetryBlocked() does not touch the opt-in (no ApplyOptIn, no Wanted = false, no cache or config write) and
        pauses with a spread backoff of at most 10 minutes (ADR-419). Text pin on device code that cannot be compiled on the
        host: it proves what the function contains, not what a unit does after a real 403 (that is a bench or field row)."""
        b = seq.extract(self.dev, "static void remoteTelemetryBlocked() {")
        for never in ("remoteTelemetryApplyOptIn(", "remoteTelemetryWanted = false", "remoteTelemetryOptInCache =",
                      "remoteTelemetrySetOptIn(", "remoteTelemetryWriteCfg(", "/telemetry.cfg"):
            self.assertNotIn(never, b, never)
        self.assertIn("remoteTelemetryPause(true);", b)
        self.assertIn("rtel::backoffMs(remoteTelemetryBackoffStep, remoteTelemetryRandom())", b)
        self.assertIn("remoteTelemetryBackoffStep++", b)
        self.assertIn("remoteTelemetrySvc = SVC_BACKOFF;", b)


if __name__ == "__main__":
    unittest.main(verbosity=2)
