#!/usr/bin/env python3
"""TASK-3920: the arithmetic of the hold trace, src/OTGW-firmware/OTHoldTrace.h.

The hold trace is a bench tool (-DOTGW_HOLD_TRACE). For every OpenTherm frame that the gateway sends it shows what held the
sending between the moment the frame was due and the moment it went out. The real header is compiled on the host (it has no
Arduino dependency on purpose); nothing of it is written again here.
  - otHoldDueUs(): when the frame was due, from stamps that a loop that stands still cannot move.
  - otHoldSplit(): the time from due to sent in parts that do not overlap and add up. Checked against a count per 10 us step
    over random spans, a second way to the same answer.
  - otHoldFreezeLeftUs() and otHoldNoTaskInTime(): a freeze of the flash chip that runs when the frame is due.
  - otHoldClass(): which cause explains a late frame. Both sides of every limit, and the time that can belong to either side.
  - the ring of spans: what is kept, what is dropped, overflow.
MutantGate proves that the checks go red when a rule in the header is changed.

NOT covered here (build and bench): the stamps themselves, the linker option that puts the wrapper around the flash calls, and
every number of a unit.
Run: python tests/test_ot_hold_trace_3920.py   (OTGW_OT_HOLD_H points at another copy)
"""
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
HDR = Path(os.environ.get("OTGW_OT_HOLD_H", REPO / "src" / "OTGW-firmware" / "OTHoldTrace.h"))
LOOP, ASYNC, OTHER = 0, 1, 2
PARTS = ("async_freeze", "handler", "call_freeze", "call", "shared", "loop_freeze", "other_freeze", "rest")
ON_TIME, UPLOAD, CALL, EITHER, BOTH, NEITHER, UNDECIDED = range(7)
LIMIT = 1150000

# One command per line on stdin, one answer per line on stdout.
MAIN = r"""
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include "HDR"
static OtHoldSpan F[256], H[256], C[256];
static uint32_t rd() { unsigned long long v = 0; if (scanf("%llu", &v) != 1) exit(3); return (uint32_t)v; }
static uint32_t spans(OtHoldSpan* a) { const uint32_t n = rd(); for (uint32_t i = 0; i < n; i++) { a[i].fromUs = rd(); a[i].toUs = rd(); a[i].tag = (uint8_t)rd(); } return n; }
static OtHoldRing<128> ring;
int main() {
  char cmd[16];
  while (scanf("%15s", cmd) == 1) {
    if (!strcmp(cmd, "due")) {
      const uint32_t p = rd(), e = rd(), a = rd(), r = rd();
      printf("%lu\n", (unsigned long)otHoldDueUs(p, e, a != 0, r));
    } else if (!strcmp(cmd, "split")) {
      const uint32_t due = rd(), sent = rd();
      const uint32_t nf = spans(F), nh = spans(H), nc = spans(C);
      const OtHoldParts p = otHoldSplit(F, nf, H, nh, C, nc, due, sent);
      printf("%lu %lu %lu %lu %lu %lu %lu %lu\n", (unsigned long)p.asyncFreezeUs, (unsigned long)p.handlerUs, (unsigned long)p.callFreezeUs,
             (unsigned long)p.callUs, (unsigned long)p.sharedUs, (unsigned long)p.loopFreezeUs, (unsigned long)p.otherFreezeUs, (unsigned long)p.restUs);
    } else if (!strcmp(cmd, "left")) {
      const uint32_t due = rd(); const uint32_t nf = spans(F);
      printf("%lu\n", (unsigned long)otHoldFreezeLeftUs(F, nf, due));
    } else if (!strcmp(cmd, "notask")) {
      const uint32_t off = rd(), left = rd();
      printf("%d\n", otHoldNoTaskInTime(off, left) ? 1 : 0);
    } else if (!strcmp(cmd, "class")) {
      const uint32_t gap = rd(), u = rd(), l = rd(), s = rd();
      OtHoldParts p; memset(&p, 0, sizeof(p)); p.asyncFreezeUs = u / 2; p.handlerUs = u - u / 2; p.callFreezeUs = l / 3; p.callUs = l - l / 3; p.sharedUs = s;
      printf("%u\n", (unsigned)otHoldClass(gap, p));
    } else if (!strcmp(cmd, "bin")) {
      printf("%u\n", (unsigned)otHoldBin(rd()));
    } else if (!strcmp(cmd, "ring")) {        // ring <keepFrom> <n> then n spans; prints the spans taken, or OVERFLOW
      memset(&ring, 0, sizeof(ring));
      const uint32_t keep = rd(), n = rd();
      for (uint32_t i = 0; i < n; i++) { const uint32_t a = rd(), b = rd(); otHoldRingPush(ring, a, b, (uint8_t)rd(), keep); }
      static OtHoldSpan out[128];
      const uint32_t head = ring.head;
      uint32_t got = 0;
      const bool ok = otHoldRingTake(ring, head, out, &got);
      printf("%s", ok ? "ok" : "OVERFLOW");
      for (uint32_t i = 0; ok && i < got; i++) printf(" %lu:%lu:%u", (unsigned long)out[i].fromUs, (unsigned long)out[i].toUs, (unsigned)out[i].tag);
      const bool again = otHoldRingTake(ring, ring.head, out, &got);
      printf(" then %s %lu\n", again ? "ok" : "OVERFLOW", (unsigned long)got);
    } else if (!strcmp(cmd, "size")) {
      printf("%u\n", (unsigned)sizeof(OtHoldRecord));
    } else return 4;
  }
  return 0;
}
"""


def build(header: Path, d: Path):
    cpp = d / "t.cpp"
    cpp.write_text(MAIN.replace("HDR", header.as_posix()), encoding="utf-8")
    return compile_cpp(cpp, d / "t.exe")


def ask(exe, lines):
    p = subprocess.run([str(exe)], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=60)
    if p.returncode:
        raise AssertionError(f"exit {p.returncode}: {p.stderr}")
    return p.stdout.splitlines()


def fmt(spans):
    return " ".join([str(len(spans))] + [f"{a % 2**32} {b % 2**32} {t}" for a, b, t in spans])


def split_cmd(due, sent, f=(), h=(), c=()):
    return f"split {due % 2**32} {sent % 2**32} {fmt(f)} {fmt(h)} {fmt(c)}"


def by_steps(due, sent, f, h, c, step=10):
    """The same split, counted per step of 10 us: who has this moment?"""
    got = dict.fromkeys(PARTS, 0)
    for t in range(due, sent, step):
        def at(spans):
            return next((tag for a, b, tag in spans if a <= t < b), None)
        fr, ha, ca = at(f), at(h), at(c)
        if fr == ASYNC:
            k = "async_freeze"
        elif fr == LOOP:
            k = "call_freeze" if ca is not None else "loop_freeze"
        elif fr == OTHER:
            k = "other_freeze"
        elif ha is not None and ca is not None:
            k = "shared"
        elif ha is not None:
            k = "handler"
        elif ca is not None:
            k = "call"
        else:
            k = "rest"
        got[k] += step
    return got


def random_spans(rng, lo, hi, tags, n):
    """n spans that do not overlap, on a grid of 10 us, some of them before and after the window."""
    cuts = sorted(rng.sample(range(lo // 10, hi // 10), 2 * n))
    return [(cuts[2 * i] * 10, cuts[2 * i + 1] * 10, rng.choice(tags)) for i in range(n)]


# Every check is a function of the program, so that MutantGate can run the same ones on a changed header.
def check_due(exe):
    P = 5_000_000
    cases = [
        ((P, P + 34000, 0, 0), P + 1_034_000),                       # no answer: 1000 ms after the end of the frame
        ((P, P + 34000, 1, P + 90_000), P + 1_000_000),              # an answer: 1000 ms after the start
        ((P, P + 34000, 1, P + 950_000), P + 1_050_000),             # a late answer: 100 ms after it
        ((P, P + 34000, 1, P + 900_000), P + 1_000_000),             # both limits at the same moment
        ((P, P + 114_000, 0, 0), P + 1_114_000),                     # a freeze at the end of the frame moves "due"
        ((P, P + 34000, 0, P + 999_999), P + 1_034_000),             # an old answer stamp does not count without an answer
        ((2**32 - 500_000, 2**32 - 466_000, 0, 0), 534_000),         # across the wrap of the clock
        ((2**32 - 500_000, 2**32 - 466_000, 1, 480_000), 580_000),
    ]
    for (p, e, a, r), want in cases:
        assert ask(exe, [f"due {p} {e} {a} {r}"]) == [str(want)], (p, e, a, r, want)


def check_split_cases(exe):
    due, sent = 1000, 11000
    cases = [
        ("nothing runs", {}, dict(rest=10000)),
        ("handler open before due", dict(h=[(0, 5000, 1)]), dict(handler=4000, rest=6000)),
        ("handler still open at sent", dict(h=[(9000, 20000, 1)]), dict(handler=2000, rest=8000)),
        ("freeze across due", dict(f=[(500, 3000, ASYNC)]), dict(async_freeze=2000, rest=8000)),
        ("freeze that ends exactly at due", dict(f=[(0, 1000, ASYNC)]), dict(rest=10000)),
        ("freeze that starts exactly at sent", dict(f=[(11000, 12000, ASYNC)]), dict(rest=10000)),
        ("freeze of the upload in its handler", dict(f=[(2000, 5000, ASYNC)], h=[(1000, 11000, 1)]), dict(async_freeze=3000, handler=7000)),
        ("freeze of the loop in an open handler", dict(f=[(2000, 5000, LOOP)], h=[(1000, 11000, 1)], c=[(1000, 11000, 1)]),
         dict(call_freeze=3000, shared=7000)),
        ("freeze of the loop outside a named call", dict(f=[(2000, 5000, LOOP)]), dict(loop_freeze=3000, rest=7000)),
        ("freeze of another task inside both", dict(f=[(2000, 5000, OTHER)], h=[(1000, 11000, 1)], c=[(1000, 11000, 1)]),
         dict(other_freeze=3000, shared=7000)),
        ("freeze of the upload during the save", dict(f=[(2000, 5000, ASYNC)], c=[(1000, 11000, 1)]), dict(async_freeze=3000, call=7000)),
        ("handler and call overlap in part", dict(h=[(2000, 6000, 1)], c=[(4000, 9000, 1)]), dict(handler=2000, shared=2000, call=3000, rest=3000)),
    ]
    for name, spans, want in cases:
        for shift in (0, 2**32 - 5000):                              # the second time across the wrap of the clock
            moved = {k: [(a + shift, b + shift, t) for a, b, t in v] for k, v in spans.items()}
            got = dict(zip(PARTS, map(int, ask(exe, [split_cmd(due + shift, sent + shift, **moved)])[0].split())))
            assert got == {**dict.fromkeys(PARTS, 0), **want}, (name, shift, got)


def check_split_random(exe):
    rng = random.Random(3920)
    lines, wants = [], []
    for _ in range(300):
        due, sent = 20000, 20000 + 10 * rng.randrange(1, 3000)
        f = random_spans(rng, 0, 60000, (LOOP, ASYNC, OTHER), rng.randrange(0, 12))
        h = random_spans(rng, 0, 60000, (1, 2, 4), rng.randrange(0, 12))
        c = random_spans(rng, 0, 60000, (1, 2), rng.randrange(0, 4))
        lines.append(split_cmd(due, sent, f, h, c))
        wants.append((by_steps(due, sent, f, h, c), sent - due))
    for got, (want, total) in zip(ask(exe, lines), wants):
        got = dict(zip(PARTS, map(int, got.split())))
        assert got == want, (got, want)
        assert sum(got.values()) == total


def check_split_empty_window(exe):
    f, h = [(900, 5000, ASYNC)], [(900, 5000, 1)]
    assert ask(exe, [split_cmd(3000, 3000, f, h), split_cmd(3000, 2500, f, h)]) == [" ".join("0" * 8)] * 2   # sent at due, and just before it


def check_left(exe):
    f = [(1000, 2000, ASYNC), (5000, 9000, OTHER)]
    want = {999: 0, 1000: 1000, 1999: 1, 2000: 0, 4999: 0, 5000: 4000, 6500: 2500, 8999: 1, 9000: 0}
    assert ask(exe, [f"left {d} {fmt(f)}" for d in want]) == [str(v) for v in want.values()]
    s = 2**32 - 6000                                                 # the freeze runs across the wrap
    assert ask(exe, [f"left {(6500 + s) % 2**32} {fmt([(a + s, b + s, t) for a, b, t in f])}"]) == ["2500"]


def check_no_task_in_time(exe):
    cases = [((1_034_000, 0), 0), ((1_034_000, 116_000), 0), ((1_034_000, 116_001), 1), ((1_150_000, 0), 0), ((1_150_001, 0), 1), ((1_000_000, 150_001), 1)]
    assert ask(exe, [f"notask {o} {x}" for (o, x), _ in cases]) == [str(w) for _, w in cases]


def check_class(exe):
    e = 100_000                                                      # 100 ms too much
    cases = [
        (LIMIT, 0, 0, 0, ON_TIME), (LIMIT, 9 * e, 9 * e, 0, ON_TIME),
        (LIMIT + 1, 1, 0, 0, UPLOAD),
        (LIMIT + e, e, 0, 0, UPLOAD), (LIMIT + e, e - 1, 0, 0, NEITHER),
        (LIMIT + e, 0, e, 0, CALL), (LIMIT + e, 0, e - 1, 0, NEITHER),
        (LIMIT + e, e, e, 0, EITHER), (LIMIT + e, e, e - 1, 0, UPLOAD), (LIMIT + e, e - 1, e, 0, CALL),
        (LIMIT + e, e // 2, e // 2, 0, BOTH), (LIMIT + e, e // 2, e // 2 - 1, 0, NEITHER),
        (LIMIT + e, e, 0, e - 1, UPLOAD),                            # the shared time changes nothing
        (LIMIT + e, e, 0, e, UNDECIDED),                             # with it, the call would do as well
        (LIMIT + e, 0, 0, e, UNDECIDED), (LIMIT + e, 0, 0, e - 1, NEITHER),
        (LIMIT + e, e // 2, e // 4, e // 4, BOTH),                   # both needed, whoever has the shared time
        (LIMIT + e, e // 2, e // 2, e // 2, UNDECIDED),
    ]
    got = ask(exe, [f"class {g} {u} {l} {s}" for g, u, l, s, _ in cases])
    assert got == [str(c[-1]) for c in cases], list(zip(cases, got))


def check_bins(exe):
    want = {0: 0, 999: 0, 1000: 1, 4999: 1, 5000: 2, 19999: 2, 20000: 3, 49999: 3, 50000: 4, 99999: 4, 100000: 5, 149999: 5, 150000: 6, 499999: 6,
            500000: 7, 4294967295: 7}
    assert ask(exe, [f"bin {v}" for v in want]) == [str(b) for b in want.values()]


def check_ring(exe):
    def push(keep, spans):
        return ask(exe, [f"ring {keep % 2**32} {fmt(spans)}"])[0]
    assert push(1000, [(0, 900, 1), (100, 1000, 1), (900, 1001, 2), (2000, 2001, 0)]) == "ok 900:1001:2 2000:2001:0 then ok 0"
    k = 2**32 - 100                                                  # keep from just before the wrap
    assert push(k, [(k - 50, k - 1, 1), (k - 50, k + 200, 2)]) == f"ok {k - 50}:{(k + 200) % 2**32}:2 then ok 0"
    full = [(1000 * i, 1000 * i + 10, 1) for i in range(1, 130)]
    assert push(0, full[:128]).startswith("ok 1000:1010:1") and push(0, full[:128]).endswith("128000:128010:1 then ok 0")
    assert push(0, full[:129]) == "OVERFLOW then ok 0"               # one too many: said, and the next frame starts clean


CHECKS = (check_due, check_split_cases, check_split_random, check_split_empty_window, check_left, check_no_task_in_time, check_class, check_bins, check_ring)


class OtHoldTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(HDR, Path(cls.tmp.name))
        if not cls.exe:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_record_is_72_bytes(self):
        self.assertEqual(ask(self.exe, ["size"]), ["72"])            # the bench script reads it by this size


for _check in CHECKS:
    setattr(OtHoldTrace, "test_" + _check.__name__[6:], lambda self, c=_check: c(self.exe))


class MutantGate(unittest.TestCase):
    """Each change below breaks one rule of the header. At least one check must go red on it."""
    MUTANTS = {
        "due ignores the end of the frame": ("OT_HOLD_ANSWER_WAIT_US 1000000UL", "OT_HOLD_ANSWER_WAIT_US 900000UL"),
        "due ignores the wait after an answer": ("OT_HOLD_AFTER_ANSWER_US 100000UL", "OT_HOLD_AFTER_ANSWER_US 0UL"),
        "limit off by one ms": ("OT_HOLD_LIMIT_US 1150000UL", "OT_HOLD_LIMIT_US 1151000UL"),
        "a freeze that starts at due does not count": ("if (a <= 0 && b > 0)", "if (a < 0 && b > 0)"),
        "limit itself counts as late": ("if (gapUs <= OT_HOLD_LIMIT_US)", "if (gapUs < OT_HOLD_LIMIT_US)"),
        "shared time always to the upload": ("otHoldClassOf(excess, u, l + p.sharedUs)", "otHoldClassOf(excess, u + p.sharedUs, l)"),
        "a freeze of the loop counts as upload": ("p.callFreezeUs += inCall;", "p.asyncFreezeUs += inCall;"),
        "the ring keeps old spans": ("if ((int32_t)(toUs - keepFromUs) <= 0) return;", ""),
        "the ring says nothing when it is full": ("n > N", "n > 2U * N"),
    }

    def test_every_mutant_is_seen(self):
        text = HDR.read_text(encoding="utf-8")
        for name, (old, new) in self.MUTANTS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                self.assertEqual(text.count(old), 1, f"{old!r} is not in the header exactly once")
                h = Path(d) / "OTHoldTrace.h"
                h.write_text(text.replace(old, new), encoding="utf-8")
                exe = build(h, Path(d))
                if not exe:
                    self.skipTest("no host C++ compiler")
                red = []
                for c in CHECKS:
                    try:
                        c(exe)
                    except (AssertionError, subprocess.SubprocessError):
                        red.append(c.__name__)
                print(f"  {name}: red in {', '.join(red) or 'NOTHING'}")
                self.assertTrue(red)


if __name__ == "__main__":
    unittest.main(verbosity=2)
