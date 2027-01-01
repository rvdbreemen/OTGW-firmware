#!/usr/bin/env python3
"""TASK-3920: the stamps of the hold trace, src/OTGW-firmware/OTHoldTraceHook.cpp, with a clock and tasks of the test.

The real file is compiled on the host. Only what is around it is made up: the clock, the names of the tasks, the two real flash
functions (they do nothing) and malloc. The test plays a story (this task opens a handler, that one starts a freeze, the loop sends a
frame) and reads the answer of the endpoint with the script that the bench uses, tools/bench/othold.py.

Also here: without -DOTGW_HOLD_TRACE nothing of the trace is left in the source, and the rule of othold.py on made up windows.
NOT covered (build and bench): that the wrapper is linked in and runs from internal memory, and what a real unit shows.
Run: python tests/test_ot_hold_trace_hook_3920.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "tools" / "bench"))
import othold  # noqa: E402
from test_sat_published_curve import compile_cpp  # noqa: E402

SRC = REPO / "src" / "OTGW-firmware"
HOOK = SRC / "OTHoldTraceHook.cpp"


def build(d, code):
    """The program of one story line per step around this text of the hook file, or None without a compiler."""
    code = re.sub(r"^#include <.*$", "", code, flags=re.M)
    assert code.count('#include "OTHoldTraceHook.h"') == 1
    code = code.replace('#include "OTHoldTraceHook.h"', f'#include "{(SRC / "OTHoldTraceHook.h").as_posix()}"')
    (d / "t.cpp").write_text(STUBS + code + MAIN, encoding="utf-8")
    return compile_cpp(d / "t.cpp", d / "t.exe")


LOOP, ASYNC, OTHER = 1, 2, 3        # task handles in the test
READY, BLOCKED = 1, 2

STUBS = r"""
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cstddef>
#ifdef _MSC_VER
#define __attribute__(x)
#endif
#define IRAM_ATTR
#define OTGW_HOLD_TRACE 1
typedef void* TaskHandle_t;
typedef int BaseType_t;
enum eTaskState { eRunning = 0, eReady, eBlocked, eSuspended, eDeleted, eInvalid };
struct TaskStatus_t { uint32_t ulRunTimeCounter; };
#define pdFALSE 0
#define pdMS_TO_TICKS(x) (x)
#define ESP_OK 0
#define MALLOC_CAP_INTERNAL 1
#define MALLOC_CAP_8BIT 2
static uint64_t clk = 0; static size_t me = 1; static int loopState = 0; static uint32_t runUs = 0, pendUs = 0, ipcUs = 0, slept = 0; static int noMem = 0, inIsr = 0, masked = 0;
static void* esp_flash_default_chip = 0;
static int64_t esp_timer_get_time() { return (int64_t)clk; }
static uint32_t millis() { return (uint32_t)(clk / 1000); }
static TaskHandle_t xTaskGetCurrentTaskHandle() { return (TaskHandle_t)me; }
static TaskHandle_t xTaskGetHandle(const char* n) { return !strcmp(n, "async_tcp") ? (TaskHandle_t)2 : !strcmp(n, "ipc0") ? (TaskHandle_t)4 : 0; }
static eTaskState eTaskGetState(TaskHandle_t) { return (eTaskState)loopState; }
static void vTaskGetInfo(TaskHandle_t t, TaskStatus_t* s, BaseType_t, eTaskState) { if (!t) exit(5); s->ulRunTimeCounter = t == (TaskHandle_t)4 ? ipcUs : runUs; }
static void taskYIELD() { runUs += pendUs; pendUs = 0; }     // a task switch books the time of the running task, before that it is not in the counter
static int xPortInIsrContext() { return inIsr; }
static void vTaskDelay(uint32_t t) { slept += t; }
static int esp_flash_read_id(void*, uint32_t* id) { *id = 0xC84018; return ESP_OK; }
static void* heap_caps_malloc(size_t n, int) { return noMem ? 0 : malloc(n); }
static void noInterrupts() { masked++; }
static void interrupts() { masked--; }
extern "C" { static void __real_spi_flash_disable_interrupts_caches_and_other_cpu(void) {} static void __real_spi_flash_enable_interrupts_caches_and_other_cpu(void) {} }
"""

MAIN = r"""
static uint32_t rd() { unsigned long long v = 0; if (scanf("%llu", &v) != 1) exit(3); return (uint32_t)v; }
int main() {
  char c[16];
  while (scanf("%15s", c) == 1) {
    if (!strcmp(c, "t")) { unsigned long long v; if (scanf("%llu", &v) != 1) return 3; clk = v; }
    else if (!strcmp(c, "task")) me = rd();
    else if (!strcmp(c, "state")) loopState = (int)rd();
    else if (!strcmp(c, "run")) runUs = rd();
    else if (!strcmp(c, "pend")) pendUs = rd();
    else if (!strcmp(c, "ipc")) ipcUs = rd();
    else if (!strcmp(c, "nomem")) noMem = (int)rd();
    else if (!strcmp(c, "isr")) inIsr = (int)rd();
    else if (!strcmp(c, "off")) __wrap_spi_flash_disable_interrupts_caches_and_other_cpu();
    else if (!strcmp(c, "on")) __wrap_spi_flash_enable_interrupts_caches_and_other_cpu();
    else if (!strcmp(c, "hopen")) otHoldHandlerOpen((uint8_t)rd());
    else if (!strcmp(c, "hclose")) otHoldHandlerClose();
    else if (!strcmp(c, "copen")) printf("%d\n", otHoldCallOpen((uint8_t)rd()) ? 1 : 0);
    else if (!strcmp(c, "cclose")) otHoldCallClose();
    else if (!strcmp(c, "upload")) otHoldUploadStart();
    else if (!strcmp(c, "pause")) { slept = 0; otHoldPause(); printf("%lu\n", (unsigned long)slept); }
    else if (!strcmp(c, "step")) otHoldStep((uint8_t)rd());
    else if (!strcmp(c, "pass")) otHoldPass(rd());
    else if (!strcmp(c, "answer")) otHoldAnswer(rd());
    else if (!strcmp(c, "send")) { if (otHoldSending() != (uint32_t)clk) return 6; }
    else if (!strcmp(c, "frame")) { const uint32_t e = rd(), s = rd(); printf("%d\n", otHoldFrame(e, s, rd() != 0) ? 1 : 0); }
    else if (!strcmp(c, "ask")) { const uint32_t s = rd(); printf("%d\n", otHoldAsk(s != 0, rd()) ? 1 : 0); }
    else if (!strcmp(c, "busy")) printf("%d\n", otHoldBusy() ? 1 : 0);
    else if (!strcmp(c, "read")) {          // read <piece>: in pieces of that many bytes, as the web library asks for them
      static uint8_t b[4096]; const uint32_t piece = rd(); size_t at = 0, n;
      while ((n = otHoldRead(b, piece, at)) != 0) { for (size_t i = 0; i < n; i++) printf("%02x", b[i]); at += n; }
      printf("\n");
    } else return 4;
  }
  return masked;
}
"""


class Story:
    """Lines for the program. Times are in ms after the start of the last frame, turned into us."""
    def __init__(self, exe, base=1_000_000):
        self.exe, self.lines, self.t0, self.end = exe, [], base, base + 34000

    def at(self, ms, *cmds, task=None):
        self.lines.append(f"t {self.t0 + round(ms * 1000)}")
        if task is not None:
            self.lines.append(f"task {task}")
        self.lines += cmds
        return self

    def frame(self, ms, end=34, have=1, after=()):
        """The loop sends a frame ms after the start bit of the last one; the stamp is 200 us before the start bit. The frame takes end ms.
        after: what happens between the send and the moment that the trace writes it down."""
        start = self.t0 + round(ms * 1000)
        self.lines += [f"t {start - 200}", f"task {LOOP}", "send", *after, f"frame {self.end % 2**32} {(start - 200) % 2**32} {have}"]
        self.t0, self.end = start, start + round(end * 1000)
        return self

    def freeze(self, a, b, task, state=READY):
        return self.at(a, f"state {state}", "off", task=task).at(b, "on")

    def handler(self, a, b, bit=1):
        return self.at(a, f"hopen {bit}", task=ASYNC).at(b, "hclose", task=ASYNC)

    def opened(self, pause=0):
        self.lines += [f"task {ASYNC}", f"ask 1 {pause}"]
        return self.frame(1034)

    def run(self, piece=536):
        """Close the window at one more frame that is on time, read it and return (window, the other answers)."""
        self.lines += [f"task {ASYNC}", "ask 0 0"]
        self.frame(1034.5)
        self.lines += ["busy", f"read {piece}"]
        out = self.play()
        return othold.parse(bytes.fromhex(out[-1])), out[:-1]

    def play(self):
        p = subprocess.run([str(self.exe)], input="\n".join(self.lines) + "\n", capture_output=True, text=True, timeout=60)
        if p.returncode:
            raise AssertionError(f"exit {p.returncode}: {p.stderr}")
        return p.stdout.splitlines()


class OtHoldHook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(Path(cls.tmp.name), HOOK.read_text(encoding="utf-8"))
        if not cls.exe:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def row(self, w, **want):
        self.assertEqual(len(w["rows"]), 1, w["rows"])
        r = w["rows"][0]
        self.assertEqual({k: r[k] for k in want}, want)
        parts = sum(r[k] for k in ("async_freeze", "handler", "call_freeze", "call", "shared", "loop_freeze", "other_freeze"))
        self.assertLessEqual(parts, max(0, r["late"]))
        self.assertEqual(othold.classify(r), r["cls"])                    # the script and the unit use the same rule
        return r

    def test_rest_is_on_time(self):
        for base in (1_000_000, 2**32 - 2_500_000):                       # also across the wrap of the clock
            s = Story(self.exe, base).opened()
            for _ in range(5):
                s.frame(1034.4)
            w, said = s.run()
            self.assertEqual((w["frames"], w["late_frames"], w["records"], w["no_task_frames"]), (6, 0, 0, 0))
            self.assertEqual((w["due_over"]["max_us"], w["due_over"]["sum_us"], w["late"]["max_us"]), (34000, 6 * 34000, 500))
            self.assertAlmostEqual(w["window_ms"], 5 * 1034.4 + 1034.5, delta=1)   # a difference of two whole ms
            self.assertEqual(w["flash_id"], 0xC84018)
            self.assertEqual(othold.valid(w), [])
            self.assertTrue(othold.rest_ok(w)[0])
            self.assertEqual(said[:2], ["1", "1"])                        # asked, and the frame opened the window
            self.assertEqual(said[-1], "0")                               # closed again

    def test_upload_holds_the_loop(self):
        s = Story(self.exe).at(0, "ipc 4294967000").opened()              # its run time wraps in the window
        s.at(0, "upload", "ipc 140204")
        s.freeze(500, 540, ASYNC)                                         # long before due: only in the totals of the window
        s.at(1000, "hopen 1", task=ASYNC).freeze(1010, 1060, ASYNC).freeze(1070, 1120, ASYNC, BLOCKED).freeze(1130, 1130.5, ASYNC)
        s.at(1200, "hclose")
        w, _ = s.frame(1210).run()
        self.row(w, gap=1210000, due_off=1034000, late=176000, freeze_left=26000, async_freeze=76000, handler=90000, call=0, shared=0, freezes=3,
                 loop_ready=2, loop_blocked=1, short_freeze_10us=50, cls=othold.UPLOAD, handlers=1, calls=0, flags=0, seq=0)
        self.assertEqual((w["uploads"], w["late_frames"], w["short_freezes"], w["loop_ready"], w["loop_blocked"]), (1, 1, 1, 3, 1))
        self.assertEqual(w["freeze_n"], {"loop": 0, "async_tcp": 4, "other": 0})
        self.assertEqual((w["freeze_max_us"]["async_tcp"], w["freeze_sum_us"]["async_tcp"]), (50000, 140500))
        self.assertEqual((w["ipc0_us"], w["ipc1_us"]), (140500, 0))

    def save_and_upload(self, sent):
        s = Story(self.exe).opened()
        s.at(1000, "copen 1", task=LOOP).at(1005, "hopen 1", task=ASYNC)   # the upload waits for the lock that the save holds
        s.freeze(1010, 1100, LOOP).freeze(1110, 1300, LOOP).freeze(1310, 1330, OTHER, BLOCKED)
        s.at(1400, "cclose", task=LOOP).at(1450, "hclose", task=ASYNC)
        return s.frame(sent).run()[0]

    def test_save_while_an_upload_waits(self):
        # due 1034: loop freezes 66 + 190, other 20, both open without a freeze 1100-1110, 1300-1310 and 1330-1400, handler alone 50
        want = dict(call_freeze=256000, shared=90000, handler=50000, call=0, other_freeze=20000, async_freeze=0, calls=1)
        # 350 ms too much: neither the upload (50 to 140) nor the save (256 to 346) is enough, whoever gets the shared time
        self.row(self.save_and_upload(1500), late=466000, cls=othold.BOTH, **want)
        # 330 ms too much: the save alone is enough only when the shared time is its own, and nothing here can tell that
        self.row(self.save_and_upload(1480), late=446000, cls=othold.UNDECIDED, **want)

    def test_save_alone(self):
        s = Story(self.exe).opened()
        s.at(1000, "copen 1", task=LOOP).freeze(1010, 1500, LOOP).at(1520, "cclose", "copen 2").at(1600, "cclose")
        w, said = s.frame(1605).run()
        r = self.row(w, gap=1605000, freeze_left=466000, call_freeze=466000, call=100000, cls=othold.CALL, calls=3, loop_ready=0, loop_blocked=0)
        self.assertTrue(r["flags"] & othold.F_NO_TASK)                    # the freeze at due took longer than the room
        self.assertEqual(w["no_task_frames"], 1)
        self.assertEqual(said[2:4], ["1", "1"])
        self.assertEqual(Story(self.exe).at(0, "copen 1", task=ASYNC).play(), ["0"])   # settings written by another task: no call of the loop

    def test_handler_still_open_when_the_loop_sends(self):
        s = Story(self.exe).opened()
        s.at(1040, "hopen 2", task=ASYNC).frame(1200).at(1, "hclose", task=ASYNC)
        w, _ = s.run()
        self.row(w, handler=160000, handlers=2, late=166000)

    def test_freeze_at_the_end_of_a_frame_moves_due(self):
        s = Story(self.exe).opened()
        s.frame(1034, end=160)                                            # its end was stamped 126 ms late
        w, _ = s.frame(1161).run()
        r = self.row(w, due_off=1160000, late=1000, freeze_left=0, cls=othold.NEITHER)
        self.assertEqual(r["flags"], othold.F_NO_TASK)

    def test_answer_and_lost_start_stamp(self):
        s = Story(self.exe).opened()
        s.at(950, f"answer {s.t0 + 950000}", task=LOOP).frame(1200, have=0)
        w, _ = s.run()
        self.row(w, due_off=1050000, flags=othold.F_ANSWERED | othold.F_NO_START)
        s = Story(self.exe).opened()                                      # the answer belongs to one frame, the next one has none
        w, _ = s.at(950, f"answer {s.t0 + 950000}", task=LOOP).frame(1050).frame(1200).run()
        self.row(w, due_off=1034000, flags=0)

    def test_nested_and_interrupt_and_foreign_pairs(self):
        s = Story(self.exe).at(500, "off", task=ASYNC)                    # open before the window: not ours
        s.opened()
        s.at(1, "on")
        s.at(1050, "off", "off", task=ASYNC).at(1060, "on").at(1080, "on")   # a pair inside a pair is one freeze
        s.at(1090, "isr 1", "off").at(1095, "on", "isr 0")
        w, _ = s.frame(1200).run()
        self.row(w, async_freeze=30000, freezes=1)
        self.assertEqual(sum(w["freeze_n"].values()), 1)

    def test_steps_and_run_time(self):
        s = Story(self.exe).opened()
        s.at(400, "step 3", task=LOOP).at(700, "step 4")                  # before the first 1000 ms: not of this hold
        s.at(1020, "run 5000", "step 11", f"pass {s.end}").at(1060, "step 1").at(1190, "run 95000", "step 2", f"pass {s.end}")
        w, _ = s.frame(1200).run()
        self.row(w, step_ms=320, step_from=4, step_to=11, async_run_100us=900, lead_100us=140)

    def test_run_time_when_the_loop_stood_still_long_before_due(self):
        s = Story(self.exe).opened()
        s.at(50, "run 100", f"pass {s.end}", task=LOOP)                   # the last frame has only just ended: no sample yet
        s.at(690, "run 1000", f"pass {s.end}").at(695, "run 4000", f"pass {s.end}")   # a sample every 10 ms is enough
        s.at(1300, "run 401000")
        w, _ = s.frame(1300).run()
        self.row(w, async_run_100us=4000, lead_100us=3440)
        s = Story(self.exe).opened()
        w, _ = s.at(50, "run 100", f"pass {s.end}", task=LOOP).frame(1300).run()
        self.row(w, async_run_100us=0, lead_100us=0)                      # no sample at all

    def test_run_time_at_the_start_of_a_handler(self):
        for base in (1_000_000, 2**31 + 5_000_000, 2**32 - 1_500_000):
            # The loop stands still from 500 ms on and the upload goes on: the last handler that started in the first second is closer to due.
            s = Story(self.exe, base).opened()
            s.at(500, "run 1000", f"pass {s.end}", task=LOOP).at(900, "run 300000").handler(901, 950)
            s.at(975, "run 350000").handler(976, 1005).at(1008, "run 380000").handler(1009, 1300)
            w, _ = s.at(1350, "run 650000").frame(1350).frame(1300).run()
            self.assertEqual([(r["async_run_100us"], r["lead_100us"]) for r in w["rows"]], [(3000, 580), (0, 0)])   # the next frame has no sample
            s = Story(self.exe, base).opened()                            # a later pass of the loop is closer still
            s.at(975, "run 350000").handler(976, 980).at(1020, "run 360000", f"pass {s.end}", task=LOOP)
            w, _ = s.at(1350, "run 650000").frame(1350).run()
            self.row(w, async_run_100us=2900, lead_100us=140)

    def test_own_sample_is_booked_first(self):
        # The counter of a running task stands still. 20 ms that async_tcp ran before due would else count as after it.
        s = Story(self.exe).opened()
        s.at(960, "run 100000", "pend 3000").handler(961, 970).at(990, "run 110000", "pend 20000").handler(991, 1300).at(1340, "run 130000")
        w, _ = s.frame(1350).run()
        self.row(w, async_run_100us=0, lead_100us=430)
        self.assertEqual(w["booked_max_us"], 20000)                       # and the answer says how much that was

    def test_run_time_stops_at_the_send(self):
        s = Story(self.exe).opened()
        s.at(1020, "run 1000", f"pass {s.end}", task=LOOP).at(1190, "run 21000")
        w, _ = s.frame(1200, after=("run 91000",)).run()                  # async_tcp came in between the send and the record
        self.row(w, async_run_100us=200, lead_100us=140)

    def test_pause_start_stop_and_no_memory(self):
        s = Story(self.exe).at(0, "pause").opened(pause=10)
        s.at(5, "pause", "busy")
        w, said = s.run()
        self.assertEqual(w["pause_ms"], 10)
        self.assertEqual(said[:5], ["0", "1", "1", "10", "1"])
        self.assertEqual(Story(self.exe).at(0, "nomem 1", "ask 1 0", "busy").play(), ["0", "0"])
        s = Story(self.exe).opened(pause=10)                              # the pause ends with the window
        s.lines += [f"task {ASYNC}", "ask 0 0"]
        self.assertEqual(s.frame(1034).at(5, "pause").play()[-1], "0")
        s = Story(self.exe).opened().frame(1300)                          # a new window starts empty
        s.lines += [f"task {ASYNC}", "ask 1 0"]
        w, _ = s.frame(1300).frame(1034).run()
        self.assertEqual((w["frames"], w["late_frames"], w["pause_ms"]), (2, 0, 0))

    def test_the_longest_hold_of_the_logs_fits(self):
        # 2.4 s without a frame. An upload of 60 kB comes in pieces of 1460 B, about 78 per second, and LittleFS writes them per 512 B:
        # about 225 writes and 28 erases per second (436 to 557 uploads per 10 min in the runs of 27 Dec, half of the time in an upload).
        spans = [(1000 + 6 * k, 1005.9 + 6 * k) for k in range(230)]
        frozen = [(a + x, a + x + 1.2) for a, _ in spans for x in (0.5, 3)]
        us = [round(1000 * sum(max(0, min(b, 2400) - max(a, 1034)) for a, b in part)) for part in (frozen, spans)]
        for state in (READY, BLOCKED):                                    # pushed aside, or waiting: the only sign of a loop that waits for a file
            s = Story(self.exe).opened()
            for i in range(200):
                s.freeze(2 * i, 2 * i + 0.5, ASYNC, READY)                # what an upload did before the first second is not of this hold
            for k, (a, b) in enumerate(spans):
                s.at(a, "hopen 1", task=ASYNC).freeze(*frozen[2 * k], ASYNC, state).freeze(*frozen[2 * k + 1], ASYNC, state).at(b, "hclose", task=ASYNC)
            w, _ = s.frame(2400).run()
            self.row(w, flags=0, freezes=460, async_freeze=us[0], handler=us[1] - us[0], cls=othold.UPLOAD,
                     loop_ready=460 if state == READY else 0, loop_blocked=460 if state == BLOCKED else 0)

    def test_too_many_is_said(self):
        s = Story(self.exe).opened()
        for i in range(520):
            s.freeze(1040 + 2 * i, 1041.5 + 2 * i, ASYNC)
        w, _ = s.frame(2100).run()
        self.assertTrue(self.row(w)["flags"] & othold.F_LOST)
        self.assertEqual(othold.valid(w), ["1 frames with spans lost"])
        s = Story(self.exe).opened()
        for _ in range(203):
            s.frame(1200)
        w, _ = s.run(piece=1000)                                          # the pieces end in the middle of a record
        self.assertEqual((w["frames"], w["late_frames"], len(w["rows"]), w["records_lost"]), (204, 203, 200, 3))
        self.assertEqual([r["seq"] for r in w["rows"]], list(range(200)))
        self.assertEqual(othold.valid(w), ["3 late frames did not fit"])


MUTANTS = (
    ("a pair inside a pair is a second freeze", "if (sDepth++ != 0) return;", "sDepth++;"),
    ("a pair of an interrupt counts", "sArmed && !xPortInIsrContext()", "sArmed"),
    ("the loop counts as the upload task", "if (me == sLoop) by = OT_HOLD_BY_LOOP;", "if (me == sLoop) by = OT_HOLD_BY_ASYNC;"),
    ("a short freeze is a span", "if (us >= OT_HOLD_SHORT_US) otHoldRingPush", "if (true) otHoldRingPush"),
    ("an open handler is forgotten", "if (handlerOpen) {", "if (false) {"),
    ("a call of another task counts", "if (sLoop == nullptr || xTaskGetCurrentTaskHandle() != sLoop) return false;", ""),
    ("the lead in is forgotten", "startStampUs + OT_HOLD_LEAD_IN_US", "startStampUs"),
    ("an answer stays for the next frame", "  sAnswered = false;\n", ""),
    ("a new window keeps the old counts", "memset(&sHead, 0, sizeof(sHead));", ""),
    ("the pause stays on after the window", "  sArmed = false;\n  sPauseMs = 0;\n", "  sArmed = false;\n"),
    ("what an upload did in the first second counts", "if ((int32_t)(from - sKeepFromUs) < 0) return;", ""),
    ("no sample of the run time before the last 100 ms", "if (t - sPrevStartUs < 100000U) return;", "if (t - sPrevStartUs < 900000U) return;"),
    ("the start of a handler gives no sample", "sOpenSample = { nowUs(), taskRunUs(sAsync) };", ""),
    ("the run time is not booked before the sample", "taskYIELD();", ""),
    ("a handler that started after the first second gives one too", "(int32_t)(nowUs() - sKeepFromUs) <= 0", "true"),
    ("the sample of an earlier frame is used", "if (o.us - sPrevStartUs <= due - sPrevStartUs", "if (o.us != 0"),
    ("the older of the two samples is used", "(int32_t)(o.us - at.us) > 0", "(int32_t)(o.us - at.us) < 0"),
    ("the run time is read after the send", "sSendRunUs - at.runUs", "taskRunUs(sAsync) - at.runUs"),
    ("a full store is not said", "else sHead.recordsLost++;", ""),
    ("the run time of ipc0 from before the window counts", "addIpcRun(0U - 1U);", ""),
)


class MutantGate(unittest.TestCase):
    """Each change above must turn at least one story red."""
    def test_every_mutant_is_seen(self):
        good = HOOK.read_text(encoding="utf-8")
        stories = [n for n in dir(OtHoldHook) if n.startswith("test_")]
        for name, old, new in MUTANTS:
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                self.assertEqual(good.count(old), 1, old)
                exe = build(Path(d), good.replace(old, new))
                if not exe:
                    self.skipTest("no host C++ compiler")
                red = []
                for n in stories:
                    case = OtHoldHook(n)
                    case.exe = exe
                    try:
                        getattr(case, n)()
                    except AssertionError:
                        red.append(n)
                self.assertTrue(red, "no story sees it")
                print(f"  {name}: red in {', '.join(red)}", flush=True)


def flag_blocks(text):
    """(the text without the OTGW_HOLD_TRACE blocks, those blocks). Counts nested #if lines, as the compiler does."""
    rest, blocks, depth = [], [], 0
    for line in text.splitlines(keepends=True):
        if depth:
            blocks[-1] += line
            depth += 1 if re.match(r"\s*#\s*if", line) else -1 if re.match(r"\s*#\s*endif", line) else 0
        elif line.startswith("#if defined(OTGW_HOLD_TRACE)"):
            blocks.append(line)
            depth = 1
        else:
            rest.append(line)
    return "".join(rest), blocks


class OtHoldWiring(unittest.TestCase):
    def test_flag_blocks_counts_nested_blocks(self):
        flag, inner = "#if defined(OTGW_HOLD_TRACE)\n", "#if defined(X)\n  b();\n#endif\n"
        self.assertEqual(flag_blocks("a();\n" + flag + inner + "  c();\n#endif\nd();\n"), ("a();\nd();\n", [flag + inner + "  c();\n#endif\n"]))

    def test_nothing_is_left_without_the_flag(self):
        used = 0
        for f in sorted(SRC.glob("*.ino")) + [SRC / "OTHoldTraceHook.cpp", SRC / "OTHoldTraceHook.h"]:
            text = f.read_text(encoding="utf-8")
            rest = flag_blocks(text)[0].replace("OT_HOLD_TRACE_HOOK_H", "")   # the include guard of the header
            used += text != rest
            rest = re.sub(r"//.*|/\*.*?\*/", "", rest, flags=re.S) if f.suffix != ".ino" else rest
            self.assertIsNone(re.search(r"otHold|OtHold|OT_HOLD_[A-GI-Z]|OTDHold|otdHold", rest), f.name)
        self.assertEqual(used, 7)                                         # five sketch files and the two of the trace

    def test_stamps_around_the_send(self):
        text = (SRC / "OTDirect.ino").read_text(encoding="utf-8")
        body = text[text.index("const uint32_t holdBeforeUs = otHoldSending()"):]
        self.assertLess(body.index("otMaster.sendRequestAsync(request)"), body.index("otdHoldSent(holdEndUs, holdBeforeUs, holdDone)"))
        self.assertEqual(text.count("otHoldSending()"), 1)
        for block in flag_blocks(text)[1]:
            self.assertNotIn("otdSentUs", block)                          # that one only exists in a prerelease

    def test_no_environment_sets_the_flag(self):
        self.assertNotIn("OTGW_HOLD_TRACE", (REPO / "platformio.ini").read_text(encoding="utf-8"))
        gate = (REPO / "scripts" / "check_static_ram.py").read_text(encoding="utf-8")
        self.assertIn('"__wrap_spi_flash_disable_interrupts_caches_and_other_cpu"', gate)   # and an image that has it is refused

    def test_linker_option_only_with_the_flag(self):
        text = (REPO / "scripts" / "platformio_linker_script.py").read_text(encoding="utf-8")
        self.assertEqual(text.count("--wrap="), 1)
        cond = text.index('== "OTGW_HOLD_TRACE"')
        self.assertLess(cond, text.index("--wrap="))
        for name in re.findall(r"__wrap_(\w+)\(void\)", HOOK.read_text(encoding="utf-8")):
            self.assertIn(f'"{name}"', text[cond:])


PARTS = {othold.UPLOAD: (150, 0, 0), othold.CALL: (0, 150, 0), othold.EITHER: (150, 150, 0), othold.BOTH: (60, 60, 0),
         othold.NEITHER: (10, 10, 0), othold.UNDECIDED: (50, 60, 50)}     # ms of upload work, call and shared time, for 100 ms too much


def frame(cls, calls=0, run=400, lead=14, **kw):
    u, c, both = PARTS[cls]
    r = dict(cls=cls, calls=calls, flags=0, due_off=1034000, gap=1250000, late=216000, async_freeze=u * 400, handler=u * 600, call_freeze=0,
             call=c * 1000, shared=both * 1000, loop_freeze=0, other_freeze=0, async_run_100us=run * 10, lead_100us=lead * 10, loop_ready=9, loop_blocked=1)
    return {**r, **kw}


def window(late=(), frames=540, longest=30000, no_task=0, due_over=34000, late_us=300, uploads=500, **kw):
    rows = [x if isinstance(x, dict) else frame(*x) for x in late]
    w = dict(window_ms=600000, uploads=uploads, booked_max_us=3000, frames=frames, late_frames=len(rows), records_lost=0, ring_lost=0, no_task_frames=no_task, rows=rows,
             freeze_max_us=dict(loop=0, async_tcp=longest, other=0), late=dict(sum_us=late_us * frames, n=frames), due_over=dict(sum_us=due_over * frames, n=frames))
    return {**w, **kw}


class OtHoldRule(unittest.TestCase):
    """The rule of section 7 of the plan, each side of its limits."""
    U, E, B, N, X = (othold.UPLOAD, 0), (othold.EITHER, 1), (othold.BOTH, 1), (othold.NEITHER, 0), (othold.UNDECIDED, 1)

    def says(self, text, **runs):
        out = othold.decide(runs)
        self.assertTrue(any(text in x for x in out), (text, out))
        return out

    def test_upload(self):
        good, just = [self.U] * 79 + [self.E] + [self.N] * 20, [self.U] * 79 + [self.N] * 20 + [self.X]
        self.says("the cause? 80 %, 80 % of the late frames of A: shown", A1=window(good), A2=window(good))
        self.says("the cause? 80 %, 79 % of the late frames of A: mixed", A1=window(good), A2=window(just))   # undecided stays in the total
        self.says("one run, not enough", A1=window(good))
        self.says("Unexplained: 20 %, 20 % of the late frames of A", A1=window(good), A2=window(good))
        out = self.says("first look at async_tcp", A1=window([self.U] * 40 + [self.N] * 20))
        self.assertTrue(any("loop_freeze" in x for x in out), out)        # a file call of the loop without a name ends up there too

    def test_a_handler_that_waited_is_no_upload_work(self):
        # The handler was open for 150 ms and async_tcp ran 20 ms of it: it waited for the lock of a file call of the loop.
        waited = frame(othold.UPLOAD, run=20)
        self.assertEqual(othold.classify(waited), othold.UPLOAD)
        self.assertEqual(othold.judge(waited), othold.UNDECIDED)
        self.assertEqual(othold.judge(frame(othold.UPLOAD, run=114)), othold.UPLOAD)      # 100 ms is just enough, and 14 ms can be from before due
        self.assertEqual(othold.judge(frame(othold.UPLOAD, run=113)), othold.UNDECIDED)
        self.assertEqual(othold.judge(frame(othold.EITHER, 1, run=20)), othold.UNDECIDED)
        self.assertEqual(othold.judge(frame(othold.CALL, 1, run=0)), othold.CALL)         # does not rest on the upload work
        self.assertEqual(othold.judge(frame(othold.UPLOAD, run=0, lead=0)), othold.UNDECIDED)   # no sample, so it cannot be checked
        good, bad = [self.U] * 80 + [self.N] * 20, [self.U] * 79 + [waited] + [self.N] * 20
        self.says("the cause? 80 %, 79 % of the late frames of A: mixed", A1=window(good), A2=window(bad))

    def test_a_sample_from_long_before_due(self):
        # The run time also holds what async_tcp did before due. 366 ms from due to sent, the handler was open for 350 ms of it, 250 ms is too much.
        def held(run, lead):
            r = dict.fromkeys(othold.REC_NAMES, 0)
            r.update(gap=1400000, due_off=1034000, late=366000, handler=350000, async_run_100us=run, lead_100us=lead)
            r["cls"] = othold.classify(r)
            return othold.CLASSES[othold.judge(r)]
        self.assertEqual(held(5000, 5000), "undecided")                   # it ran 500 ms before due, and then waited for the lock
        self.assertEqual(held(8600, 5000), "upload work only")            # it ran all the time
        self.assertEqual(held(80, 100), "undecided")
        self.assertEqual(held(2900, 400), "upload work only")             # exactly the 250 ms after due that are needed
        self.assertEqual(held(2899, 400), "undecided")
        frozen = frame(othold.UPLOAD, async_freeze=100000, handler=50000, run=150, lead=150)
        self.assertEqual(othold.judge(frozen), othold.UPLOAD)             # a freeze that async_tcp started is its work, whatever the sample says

    def test_due_that_came_too_late(self):
        # A freeze at the end of a frame moves its end stamp, and due with it. Nothing after due can explain that frame.
        moved = frame(othold.NEITHER, due_off=1160000, late=20000, gap=1180000, flags=othold.F_NO_TASK)
        self.assertEqual(othold.classify(moved), othold.NEITHER)
        self.assertEqual(othold.CLASSES[othold.judge(moved)], "due came too late")
        self.assertEqual(othold.judge({**moved, "due_off": 1150000}), othold.NEITHER)
        w = window([self.U] * 20 + [moved] * 40, no_task=40)
        out = self.says("the cause? 100 %, 100 % of the late frames of A: shown", A1=w, A2=w)
        self.assertTrue(any("Unexplained: 0 %, 0 %" in x and "first look" not in x for x in out), out)
        self.assertTrue(any("40, 40 late frames of A" in x and "due" in x for x in out), out)
        self.assertTrue(any("80 frames of 1080 where it cannot (80 by a due that moved)" in x for x in out), out)

    def test_not_reproduced(self):
        good = window([self.U] * 100)
        self.says("not reproduced", A1=good, A2=window())
        self.says("not reproduced", A1=good, A2=window([self.U] * 19))
        self.says("of A: shown", A1=good, A2=window([self.U] * 20))
        # Most late frames have a due that came too late: that is the problem, but a share of the few others says nothing.
        moved = frame(othold.NEITHER, due_off=1160000, late=20000, gap=1180000, flags=othold.F_NO_TASK)
        for others in (0, 10, 19):
            out = self.says(f"100, {others} other late frames in A: too few for a share", A1=good, A2=window([self.U] * others + [moved] * 140))
            self.assertFalse(any("not reproduced" in x or "shown" in x for x in out), out)

    def test_task_of_its_own(self):
        self.says("excluded for this load", A1=window(longest=58000))
        self.says("possible, not seen", A1=window(longest=58001))
        self.says("no task and no priority", A1=window(longest=20000), B1=window(no_task=1))

    def test_save_and_pause(self):
        self.says("late frames of B: shown", B1=window([self.B]), B2=window([(othold.CALL, 1)]))
        self.says("late frames of B: not shown", B1=window([self.B]), B2=window([(othold.CALL, 2), self.E]))
        a = dict(A1=window([self.U] * 100), A2=window([self.U] * 100, uploads=300))
        self.says("late frames in D: yes", **a, D1=window(uploads=200), D2=window())          # 200 is half of the mean of A
        self.says("late frames in D: no", **a, D1=window(), D2=window([self.U]))
        self.says("late frames in D: no", **a, D1=window(uploads=10), D2=window([self.U]))
        self.says("late frames in D: cannot be said", **a, D1=window(uploads=199), D2=window())
        self.says("late frames in D: cannot be said", D1=window(), D2=window())               # nothing to compare with
        self.says("late frames in D: cannot be said", A1=window(), D1=window(), D2=window())
        self.says("late frames in D: one run, not enough", **a, D1=window())

    def test_windows_that_do_not_count(self):
        good = [self.U] * 100
        out = self.says("A1 DOES NOT COUNT: 2 late frames did not fit", A1=window(good, records_lost=2), A2=window(good))
        self.assertTrue(any("100 % of the late frames of A: one run, not enough" in x for x in out), out)   # and it is in no conclusion
        self.assertTrue(any("0 frames of 540" in x for x in out), out)
        for arm in "ABD":
            self.assertEqual(othold.decide({arm + "1": window(good, uploads=0)}), [arm + "1 DOES NOT COUNT: no uploads"])
            self.assertEqual(othold.decide({arm + "1": window(good, booked_max_us=0)}), [arm + "1 DOES NOT COUNT: no run time booked at the start of a handler"])
        self.assertEqual(othold.decide({"C1": window(uploads=0)}), [])
        self.says("rest1: due formula fits", rest1=window())
        self.says("DOES NOT FIT", rest1=window(due_over=120000))
        self.says("DOES NOT FIT", rest1=window(late_us=12000))

    def test_not_an_answer(self):
        for data in (b"", b"{}" * 200, b"OTHOLD1\0" + bytes(400)):
            with self.assertRaises(ValueError):
                othold.parse(data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
