#!/usr/bin/env python3
"""TASK-2001: which hours count, and do they pull the curve up or down? Rule of today, curve 0.8, model of sim_weekly_schedule.py.

Hours are grouped by the time since the last target change and its direction. mean = mean signal (C of water, + is "curve too low").
Expectation, written before the run: counted hours soon after a rise pull up, soon after a drop pull down, also where the
room is already within 0.3 C, because the PID still carries what it built up. Hours long after a change are near 0.
Run: python docs/sat/sim-2001/hour_signals.py
"""
import os, math, random, statistics as st, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim_weekly_schedule as S                                   # noqa: E402


def program():
    return S.N.patch(S.program(), '  ev("HOUR", "%d %s", (int)h.counted, satTuneReasonName(h.reason));\n',
                  '  ev("HOUR", "%d %s %.2f %.3f", (int)h.counted, satTuneReasonName(h.reason), (double)h.mean, (double)state.sat.fError);\n')


def one(job):
    exe, name, tau, seed = job
    comfort, pts = S.SCHEDULES[name]
    rng, off = random.Random("3948|%d" % seed), 0.0
    cmds = ["house", "clock %d" % S.N.START, "dow0 %d" % (S.N.START // 86400 * 1440)] + ["point %d %.1f" % (d * 1440 + m, t) for d, m, t in pts]
    cmds += ["loadk 0.2", "croom %.0f" % (tau * 3600 * 0.15), "coeff 0.80", "qmin 30", "room %d" % comfort]
    for d in range(S.DAYS):
        off = 0.7 * off + math.sqrt(0.51) * 3.0 * rng.gauss(0, 1)
        cmds += ["outbase %.2f" % (5.0 + off), "run %d" % ((d + 1) * 86400000)]
    r = subprocess.run([exe], input="\n".join(cmds) + "\n", capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-300:]
    ev = sorted((d * 1440 + m, t) for d, m, t in pts); out = []
    for line in r.stdout.splitlines():
        q = line.split()
        if q[2] == "HOUR" and q[3] == "1":
            now = (int(q[1]) // 60000 + S.N.START // 60 - S.N.START // 86400 * 1440 - 1) % 10080   # the hour that ends at a switch point belongs to the time before it
            i = max((k for k, e in enumerate(ev) if e[0] <= now), default=-1)
            j = i
            while ev[j][1] == ev[j - 1][1]: j -= 1                # skip points that change nothing
            out.append((ev[j][1] > ev[j - 1][1], ((now - ev[j][0]) % 10080) / 60, float(q[5]), float(q[6])))
    return name, tau, out


with tempfile.TemporaryDirectory() as t:
    src, exe = Path(t) / "s.cpp", Path(t) / "s.exe"
    src.write_text(program(), encoding="utf-8"); rc, out = S.B.cl_compile(src, exe, "/O2"); assert rc == 0, out[-2000:]
    names = [n for n in S.SCHEDULES if not n.startswith("constant")]
    with ThreadPoolExecutor(os.cpu_count()) as p:
        rows = list(p.map(one, [(str(exe), n, tau, k) for n in names for tau in S.TAUS for k in S.SEEDS]))
B = [(0, 3.5), (3.5, 5.5), (5.5, 8.5), (8.5, 12.5), (12.5, 999)]
print("%-17s %4s %-5s" % ("schedule", "tau", "after") + "".join("%22s" % ("%g to %g h" % b if b[1] < 99 else "later") for b in B) + "   [n, mean signal, mean |target - room|]")
for n in names:
    for tau in S.TAUS:
        h = [x for r in rows if r[:2] == (n, tau) for x in r[2]]
        for up in (True, False):
            c = [[x for x in h if x[0] == up and a <= x[1] < b] for a, b in B]
            print("%-17s %4d %-5s" % (n, tau, "rise" if up else "drop") + "".join("%22s" % ("%4d %+6.2f %5.2f" % (len(x), st.mean(y[2] for y in x), st.mean(abs(y[3]) for y in x)) if x else "-") for x in c))
