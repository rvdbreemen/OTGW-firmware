#!/usr/bin/env python3
"""TASK-2001: what is the self-tune signal made of in the hours after a target change? Real SAT control loop, model house.

Per tuner hour: mean room error (target - room), mean P, I and D of the PID, mean signal, and whether the hour counted.
Run: python docs/sat/sim-2001/fix/decompose.py [tau] [schedule]   (default 100 "4 points mild"; 10 days, the last 2 are printed)
"""
import math, random, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sim_weekly_schedule as S                                   # noqa: E402

tau = int(sys.argv[1]) if len(sys.argv) > 1 else 100
name = sys.argv[2] if len(sys.argv) > 2 else "4 points mild"
s = S.program()
s = S.N.patch(s, "    ti.signal = sigPid - curveValue;\n", "    ti.signal = sigPid - curveValue;\n"
              "    g_acc[0] += state.sat.fError; g_acc[1] += state.sat.fPidP; g_acc[2] += state.sat.fPidI; g_acc[3] += state.sat.fPidD; g_acc[4] += ti.signal; g_acc[5] += pwmMode; g_acc[6] += 1;\n")
s = S.N.patch(s, '  ev("HOUR", "%d %s", (int)h.counted, satTuneReasonName(h.reason));\n',
              '  { const double n = g_acc[6] > 0 ? g_acc[6] : 1; ev("HOUR", "%d %s %.2f %.2f %.2f %.2f %.2f %.2f %.1f %.2f", (int)h.counted, satTuneReasonName(h.reason), g_acc[0] / n, g_acc[1] / n, g_acc[2] / n, g_acc[3] / n, g_acc[4] / n, g_acc[5] / n, (double)settings.sat.fTargetTemp, (double)settings.sat.fHeatingCurveCoeff); for (double& a : g_acc) a = 0; }\n')
s = "static double g_acc[7];\n" + s
comfort, pts = S.SCHEDULES[name]
rng, off = random.Random("3948|1"), 0.0
cmds = ["house", "clock %d" % S.N.START, "dow0 %d" % (S.N.START // 86400 * 1440)] + ["point %d %.1f" % (d * 1440 + m, t) for d, m, t in pts]
cmds += ["loadk 0.2", "croom %.0f" % (tau * 3600 * 0.15), "coeff 0.80", "qmin 30", "room %d" % comfort]
for d in range(10):
    off = 0.7 * off + math.sqrt(0.51) * 3.0 * rng.gauss(0, 1)
    cmds += ["outbase %.2f" % (5.0 + off), "run %d" % ((d + 1) * 86400000)]
with tempfile.TemporaryDirectory() as t:
    src, exe = Path(t) / "s.cpp", Path(t) / "s.exe"
    src.write_text(s, encoding="utf-8"); rc, out = S.B.cl_compile(src, exe, "/O2"); assert rc == 0, out[-2000:]
    r = subprocess.run([str(exe)], input="\n".join(cmds) + "\n", capture_output=True, text=True, timeout=300)
print("hour-end  target coeff  error     P      I      D  signal  pwm  counted")
for line in r.stdout.splitlines():
    q = line.split()
    if q[2] == "HOUR" and int(q[1]) > 8 * 86400000:
        tm = (int(q[1]) // 1000 + S.N.START) % 86400
        print("%02d:%02d     %5s %5s %6s %6s %6s %6s %7s %4s  %s" % (tm // 3600, tm % 3600 // 60, q[11], q[12], q[5], q[6], q[7], q[8], q[9], q[10], "yes" if q[3] == "1" else q[4]))
