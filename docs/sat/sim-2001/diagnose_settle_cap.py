#!/usr/bin/env python3
"""TASK-2001: why does the curve climb in a slow house with a schedule? Follow-up of sim_weekly_schedule.py.

Hypothesis, written down before the run: the room needs more than SAT_CT_SETTLE_MAX_HOURS (4) to get back to the target, so
heat-up hours count as "curve too low". Then (1) the counted hours with a clearly positive signal have the room below
the target, in the hours after the 4 hour limit, and (2) a longer limit, patched in memory only, stops the climb. If the
climb stays with a 24 hour limit, the hypothesis is wrong.
Run: python docs/sat/sim-2001/diagnose_settle_cap.py
"""
import os, re, statistics as st, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim_weekly_schedule as S                                   # noqa: E402

CAPS = (4, 8, 12, 24)


def program(cap):
    s = S.program()
    s = S.N.patch(s, '  ev("HOUR", "%d %s", (int)h.counted, satTuneReasonName(h.reason));\n',
                  '  ev("HOUR", "%d %s %.2f %.2f", (int)h.counted, satTuneReasonName(h.reason), (double)h.mean, (double)state.sat.fError);\n')
    s, n = re.subn(r"(static bool satTuneSettling\(SatTune& t, float target, float error, uint32_t nowMs, uint32_t hourMs\)\n\{)",
                   "#undef SAT_CT_SETTLE_MAX_HOURS\n#define SAT_CT_SETTLE_MAX_HOURS %dUL\n\\1" % cap, s)
    assert n == 1, n
    # room deviation while the comfort temperature is asked, from 4 hours after the change (loop period 1 s)
    s = S.N.patch(s, "  if (want != settings.sat.fTargetTemp) {", "  static uint32_t chg = 0; static double sum = 0, mx = -9; static unsigned long cnt = 0;\n"
                  "  if (want != settings.sat.fTargetTemp) chg = g_ms;\n"
                  "  if (g_ms - g_t0 > 28UL * 86400000UL && want >= 20.0f && g_ms - chg > 14400000UL) { sum += g_room - want; cnt++; if (g_room - want > mx) mx = g_room - want; }\n"
                  "  if (cnt && cnt % 3600 == 0) ev(\"HOUR\", \"ROOM %.3f %.2f\", sum / cnt, mx);\n"
                  "  if (want != settings.sat.fTargetTemp) {")
    return s


def one(job):
    exe, cap, name, tau, seed = job
    real, keep = subprocess.run, {}
    comfort, pts = S.SCHEDULES[name]
    # the same commands as S.one()
    import math, random
    rng, off = random.Random("3948|%d" % seed), 0.0
    cmds = ["house", "clock %d" % S.N.START, "dow0 %d" % (S.N.START // 86400 * 1440)] + ["point %d %.1f" % (d * 1440 + m, t) for d, m, t in pts]
    cmds += ["loadk 0.2", "croom %.0f" % (tau * 3600 * 0.15), "coeff 0.80", "qmin 30", "room %d" % comfort]
    for d in range(S.DAYS):
        off = 0.7 * off + math.sqrt(0.51) * 3.0 * rng.gauss(0, 1)
        cmds += ["outbase %.2f" % (5.0 + off), "run %d" % ((d + 1) * 86400000)]
    r = real([exe], input="\n".join(cmds) + "\n", capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-300:]
    coeff, hrs, room = 0.8, [], (0, 0)
    for line in r.stdout.splitlines():
        q = line.split()
        if q[2] == "SETTING" and q[3] == "SATcoefficient": coeff = float(q[4])
        elif q[2] == "HOUR" and q[3] == "ROOM": room = (float(q[4]), float(q[5]))
        elif q[2] == "HOUR" and q[3] == "1":
            hrs.append((((int(q[1]) // 1000 + S.N.START) % 86400) // 3600, float(q[5]), float(q[6])))
    return cap, name, tau, coeff, hrs, room


with tempfile.TemporaryDirectory() as t:
    exes = {}
    for c in CAPS:
        src, exe = Path(t) / ("s%d.cpp" % c), Path(t) / ("s%d.exe" % c)
        src.write_text(program(c), encoding="utf-8")
        rc, out = S.B.cl_compile(src, exe, "/O2"); assert rc == 0, out[-2000:]
        exes[c] = str(exe)
    jobs = [(exes[c], c, n, tau, k) for c in CAPS for n in ("constant 20", "night 20/17", "4 points mild", "4 points presets")
            for tau in (40, 100) for k in S.SEEDS if c == 4 or n != "constant 20"]
    with ThreadPoolExecutor(os.cpu_count()) as p: rows = list(p.map(one, jobs))
print("cap schedule          tau | end med (range)  | counted/day | signal>1: share, of which room >0.3 below | room dev mean / max")
for c in CAPS:
    for n in S.SCHEDULES:
        for tau in (40, 100):
            g = [r for r in rows if r[:3] == (c, n, tau)]
            if not g: continue
            e = [r[3] for r in g]; h = [x for r in g for x in r[4]]; hi = [x for x in h if x[1] > 1]
            print("%3d %-17s %4d | %.2f (%.2f-%.2f) | %6.1f | %3.0f%%  %3.0f%% | %+.2f / %+.2f" %
                  (c, n, tau, st.median(e), min(e), max(e), len(h) / len(g) / S.DAYS, 100 * len(hi) / max(1, len(h)),
                   100 * sum(x[2] > 0.3 for x in hi) / max(1, len(hi)), st.median(r[5][0] for r in g), max(r[5][1] for r in g)))
print("\n4 points mild, tau 100, cap 4: counted hours by clock hour (UTC clock of the model): n, mean signal, mean room error (target - room)")
h = [x for r in rows if r[:3] == (4, "4 points mild", 100) for x in r[4]]
for k in range(24):
    b = [x for x in h if x[0] == k]
    if b: print("%02d  %4d  %+6.2f  %+5.2f" % (k, len(b), st.mean(x[1] for x in b), st.mean(x[2] for x in b)))
