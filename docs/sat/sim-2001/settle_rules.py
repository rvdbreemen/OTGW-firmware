#!/usr/bin/env python3
"""TASK-2001: a settle rule that stops both pulls (up after a rise, down after a drop)? Patched in memory, no change to src/.

Rule "min,band,hold,cap": after a target change of 0.5 C or more the self-tune counts again when min hours have passed and the
room has stayed within band C of the target for hold hours without a break, or after cap hours. Today: 2,0.3,0,4.

CRITERION, written down before the first run. Reference = the runs with a fixed target of the same comfort temperature, same
house (results.csv, start 0.8). A rule passes when, for every schedule and house:
  1. start 0.8: the median end value is within 0.2 of the reference median;
  2. start 0.8: no run ends more than 0.2 outside the lowest to highest reference run;
  3. start 0.4 and 2.0: no run ends further from the reference median than it started (no learning is allowed, wrong learning not).
Screening uses weather seeds 1 to 3; the chosen rule is run again with the new seeds 6 to 10.
Run: python docs/sat/sim-2001/settle_rules.py RULE [starts] [seeds] [taus] [out.csv]   e.g. 2,0.1,2,48 0.8 1,2,3 20,100
"""
import csv, os, re, statistics as st, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim_weekly_schedule as S                                   # noqa: E402

RULE = [float(x) for x in sys.argv[1].split(",")]
nums = lambda i, d, f: [f(x) for x in (sys.argv[i] if len(sys.argv) > i else d).split(",")]
STARTS, SEEDS, TAUS = nums(2, "0.8", float), nums(3, "1,2,3", int), nums(4, "20,100", int)
S.SCHEDULES.update({"night 20/18": (20, S.week([(7, 20), (23, 18)])), "night 20/15": (20, S.week([(7, 20), (23, 15)]))})
NAMES = [n for n in S.SCHEDULES if not n.startswith("constant")]


def program():
    mn, band, hold, cap = RULE
    new = """  static uint32_t nearMs = 0; static bool near = false;
  if (!isfinite(t.settleRef)) t.settleRef = target;
  if (fabsf(target - t.settleRef) >= SAT_CT_SETTLE_STEP_C) {
    t.settleRef = target; t.settleSinceMs = nowMs; t.settling = true; near = false;
  } else if (t.settling) {
    const uint32_t age = nowMs - t.settleSinceMs; const bool nr = isfinite(error) && fabsf(error) <= %ff;
    if (nr && !near) nearMs = nowMs;
    near = nr;
    if ((nr && age >= (uint32_t)(%f * hourMs) && nowMs - nearMs >= (uint32_t)(%f * hourMs)) || age >= (uint32_t)(%f * hourMs)) t.settling = false;
  } else if (t.ticks == 0) { t.settleRef = target; }
  return t.settling;
}""" % (band, mn, hold, cap)
    s, n = re.subn(r"(static bool satTuneSettling\(SatTune& t, float target, float error, uint32_t nowMs, uint32_t hourMs\)\n\{\n).*?\n\}", lambda m: m.group(1) + new, S.program(), flags=re.S)
    assert n == 1, n
    return s


ref = {}
for r in csv.DictReader(open(Path(__file__).with_name("results.csv"))):
    if r["schedule"].startswith("constant") and r["start"] == "0.8":
        ref.setdefault((int(r["schedule"][9:]), int(r["tau"])), []).append(float(r["end"]))
with tempfile.TemporaryDirectory() as t:
    src, exe = Path(t) / "s.cpp", Path(t) / "s.exe"
    src.write_text(program(), encoding="utf-8"); rc, out = S.B.cl_compile(src, exe, "/O2"); assert rc == 0, out[-2000:]
    with ThreadPoolExecutor(os.cpu_count()) as p:
        rows = list(p.map(S.one, [(str(exe), n, tau, s, k) for n in NAMES for tau in TAUS for s in STARTS for k in SEEDS]))
if len(sys.argv) > 5:
    with open(sys.argv[5], "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), lineterminator="\n"); w.writeheader(); w.writerows(rows)
bad = 0
print("rule", sys.argv[1])
for n in NAMES:
    for tau in TAUS:
        for s in STARTS:
            g = [r for r in rows if (r["schedule"], r["tau"], r["start"]) == (n, tau, s)]
            e, R = [r["end"] for r in g], ref[S.SCHEDULES[n][0], tau]; m = st.median(R)
            if s == 0.8:
                f = ("1" if abs(st.median(e) - m) > 0.2001 else "") + ("2" if min(e) < min(R) - 0.2001 or max(e) > max(R) + 0.2001 else "")
            else:
                f = "3" if any(abs(x - m) > abs(s - m) + 1e-6 for x in e) else ""
            bad += bool(f)
            print("%-17s %4d %4.1f | %.2f (%.2f-%.2f) ref %.2f | counts %4.1f h/day | %s" % (n, tau, s, st.median(e), min(e), max(e), m, st.median(r["counted_per_day"] for r in g), "FAIL " + f if f else "ok"))
print("rule %s: %d of %d cells fail" % (sys.argv[1], bad, len(NAMES) * len(TAUS) * len(STARTS)))
