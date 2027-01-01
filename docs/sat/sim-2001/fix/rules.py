#!/usr/bin/env python3
"""TASK-2001: self-tune rules for a house with target changes. REAL SAT control loop (PID, PWM, CH, self-tune) against the model
house of sim_weekly_schedule.py. Rules are patched in memory; src/ is not changed.

Finding behind this study (decompose.py): the self-tune signal is almost only the P term, about 20 C of water per C of room error.
An hour in which the room is still moving toward the target therefore reads as a curve error, in both directions.

Rule "settle,move[,win]":
  settle 1 = the rule of today stays (ADR-412: wait until within 0.3 C, at most 4 h); 0 = it is switched off.
  move X  = a tick does not count while the room error changed more than X C per hour: the mean error of the last full
            15 minutes against the 15 minutes one hour before it. 0 = off. Until one hour of data exists it does not count.
  near N  = (4th field, optional) a tick does not count while the room is more than N C from the target. 0 = off.
  min, cap = (5th and 6th field, optional) the hours of the ADR-412 rule, default 2 and 4.
  Added after the first screening, on Robert's request, to try what other controllers do:
    "Alex-like"   1,0,0.2,0.5,0.5  samples only within 0.2 C of the target and 30 minutes after a change (Alex Wijn's SAT develop,
                  HeatingCurveAdvisor: |error| <= 0.2 C, 1800 s after a target change; its night-only and multi-day rules are not modelled).
    "VTherm-like" 1,0,0,4.5,18 and 1,0,0,9,36  wait 3 closed-loop times and until within 0.3 C, forced after 12 (Versatile Thermostat
                  Auto-TPI, _is_settled_for_kext); the closed-loop time there is learned per house, 30 to 180 minutes: here 90 and 180.
Sensor "quant,noise": the room sensor rounds to quant C after adding uniform noise of +-noise C. 0,0 = exact.

CRITERION, written down before the first run. Per house and sensor; reference R = the fixed target runs of the comfort temperature
with the rule of today and a start of 0.8. A cell is one schedule and one start:
  C1 start 0.8 (a curve that is right): the median end value is within 0.2 of the median of R, and no run ends more than 0.2
     outside the lowest to highest run of R.
  C2 start 0.4 and 2.0 (a curve that is wrong): the median distance to the median of R at the end is at most 0.2 more than
     with a fixed target, the rule of today and the same start. So learning with a schedule may not be much worse than without.
  C3 fixed target, every start: the median end value is within 0.2 of that with the rule of today.
A rule passes when no cell fails. Screening: seeds 1 and 2, 28 days. Final: seeds 6 to 10, 42 days.
Run: python docs/sat/sim-2001/fix/rules.py OUT.csv RULE[;RULE...] [taus] [seeds] [days] [sensor]
"""
import csv, math, os, random, statistics as st, subprocess, sys, tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sim_weekly_schedule as S                                   # noqa: E402

arg = lambda i, d: sys.argv[i] if len(sys.argv) > i else d
RULES, TAUS, SEEDS = arg(2, "1,0").split(";"), [int(x) for x in arg(3, "40,100,200").split(",")], [int(x) for x in arg(4, "1,2").split(",")]
DAYS, SENSOR, STARTS = int(arg(5, "28")), arg(6, "0,0"), (0.8, 0.4, 2.0)
NAMES = ["constant 20", "constant 21", "night 20/17", "4 points mild", "4 points presets", "8 points"]

C = r"""#include <cstdint>
#include <cmath>
using std::isfinite;
static int g_sSettle = 1; static float g_sNear = 0.0f, g_sMin = 2.0f, g_sCap = 4.0f; static float g_sMove = 0.0f, g_sQuant = 0.0f, g_sNoise = 0.0f; static uint32_t g_sRng = 12345u;
static float simNoise() { g_sRng = g_sRng * 1664525u + 1013904223u; return ((float)(g_sRng >> 8) / 8388608.0f) - 1.0f; }
static bool simMoving(float error, uint32_t nowMs)
{
  static double sum = 0; static int n = 0, have = 0; static float slot[5]; static uint32_t start = 0; static bool init = false;
  if (!isfinite(error)) { have = 0; n = 0; sum = 0; init = false; return false; }
  if (!init) { init = true; start = nowMs; }
  if ((uint32_t)(nowMs - start) >= 900000u) {
    if (n > 0) { for (int i = 4; i > 0; i--) slot[i] = slot[i - 1]; slot[0] = (float)(sum / n); if (have < 5) have++; }
    sum = 0; n = 0; start = nowMs;
  }
  sum += error; n++;
  return have < 5 || fabsf(slot[0] - slot[4]) > g_sMove;
}
"""


def program():
    s = S.program()
    s = S.N.patch(s, "  if (t.satActive && !t.dhw) t.settling = satTuneSettling(_sat_tune, t.target, t.error, t.nowMs, satTuneHourMs());\n",
                  "  if (t.satActive && !t.dhw) { const bool st = satTuneSettling(_sat_tune, t.target, t.error, t.nowMs, satTuneHourMs());\n"
                  "    const bool mv = g_sMove > 0.0f && simMoving(t.error, t.nowMs); t.settling = (g_sSettle && st) || mv || (g_sNear > 0.0f && isfinite(t.error) && fabsf(t.error) > g_sNear); }\n")
    s = S.N.patch(s, "age >= SAT_CT_SETTLE_MIN_HOURS * hourMs) || age >= SAT_CT_SETTLE_MAX_HOURS * hourMs", "age >= (uint32_t)(g_sMin * (float)hourMs)) || age >= (uint32_t)(g_sCap * (float)hourMs)")
    s = S.N.patch(s, "  bo.roomC = g_room;\n", "  bo.roomC = g_sQuant > 0.0f ? roundf((g_room + g_sNoise * simNoise()) / g_sQuant) * g_sQuant : g_room;\n")
    s = S.N.patch(s, '    else if (!strcmp(cmd, "dow0")) g_dow0 = atoll(a);\n', '    else if (!strcmp(cmd, "dow0")) g_dow0 = atoll(a);\n'
                  '    else if (!strcmp(cmd, "ssettle")) g_sSettle = (int)v;\n    else if (!strcmp(cmd, "smove")) g_sMove = (float)v;\n'
                  '    else if (!strcmp(cmd, "snear")) g_sNear = (float)v;\n    else if (!strcmp(cmd, "smin")) g_sMin = (float)v;\n    else if (!strcmp(cmd, "scap")) g_sCap = (float)v;\n'
                  '    else if (!strcmp(cmd, "squant")) g_sQuant = (float)v;\n    else if (!strcmp(cmd, "snoise")) g_sNoise = (float)v;\n')
    return C + s


def one(job):
    exe, rule, name, tau, start, seed = job
    comfort, pts = S.SCHEDULES[name]
    q = rule.split(","); settle, move, near, mn, cap = q + ["1", "0", "0", "2", "4"][len(q):]; quant, noise = SENSOR.split(",")
    rng, off = random.Random("3948|%d" % seed), 0.0
    cmds = ["house", "ssettle " + settle, "smove " + move, "snear " + near, "smin " + mn, "scap " + cap, "squant " + quant, "snoise " + noise, "clock %d" % S.N.START, "dow0 %d" % (S.N.START // 86400 * 1440)]
    cmds += ["point %d %.1f" % (d * 1440 + m, t) for d, m, t in pts]
    cmds += ["loadk 0.2", "croom %.0f" % (tau * 3600 * 0.15), "coeff %.2f" % start, "qmin 30", "room %d" % comfort]
    for d in range(DAYS):
        off = 0.7 * off + math.sqrt(0.51) * 3.0 * rng.gauss(0, 1)
        cmds += ["outbase %.2f" % (5.0 + off), "run %d" % ((d + 1) * 86400000)]
    r = subprocess.run([exe], input="\n".join(cmds) + "\n", capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, (r.returncode, r.stderr[-300:])
    hours, steps = Counter(), []
    for line in r.stdout.splitlines():
        q = line.split()
        if q[2] == "HOUR": hours["counted" if q[3] == "1" else q[4]] += 1
        elif q[2] == "SETTING" and q[3] == "SATcoefficient": steps.append((round(int(q[1]) / 864e5, 2), float(q[4])))
    assert sum(hours.values()) > DAYS * 24 - 5, hours
    return dict(rule=rule, sensor=SENSOR, days=DAYS, schedule=name, tau=tau, start=start, seed=seed, end=steps[-1][1] if steps else start, steps=len(steps),
                counted_per_day=round(hours["counted"] / DAYS, 2), trace=";".join("%.2f:%.2f" % x for x in steps))


def judge(rows):
    g = lambda rule, n, tau, s: [r["end"] for r in rows if (r["rule"], r["schedule"], r["tau"], r["start"]) == (rule, n, tau, s)]
    cnt = lambda rule, n, tau: st.median(r["counted_per_day"] for r in rows if (r["rule"], r["schedule"], r["tau"]) == (rule, n, tau))
    for rule in RULES:
        bad, cells = [], 0
        print("\nrule %s, sensor %s, %d days, seeds %s: median end (lowest-highest), counted hours per day" % (rule, SENSOR, DAYS, SEEDS))
        for tau in TAUS:
            for n in NAMES:
                fix = "constant %d" % S.SCHEDULES[n][0]; R = g("1,0", fix, tau, 0.8); m = st.median(R); out = []
                for s in STARTS:
                    e = g(rule, n, tau, s); cells += 1
                    if n.startswith("constant"):
                        f = "C3" if abs(st.median(e) - st.median(g("1,0", n, tau, s))) > 0.2001 else ""
                    elif s == 0.8:
                        f = "C1" if abs(st.median(e) - m) > 0.2001 or min(e) < min(R) - 0.2001 or max(e) > max(R) + 0.2001 else ""
                    else:
                        f = "C2" if st.median(abs(x - m) for x in e) > st.median(abs(x - m) for x in g("1,0", fix, tau, s)) + 0.2001 else ""
                    if f: bad.append((tau, n, s))
                    out.append("%.1f: %.2f (%.2f-%.2f)%s" % (s, st.median(e), min(e), max(e), " " + f if f else ""))
                print("tau %3d %-17s %s | %4.1f h" % (tau, n, " | ".join(out), cnt(rule, n, tau)))
        print("rule %s: %d of %d cells fail %s" % (rule, len(bad), cells, bad if bad else ""))


def main():
    rules = RULES if "1,0" in RULES else ["1,0"] + RULES            # the rule of today is always needed as the reference
    out = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as t:
        src, exe = Path(t) / "s.cpp", Path(t) / "s.exe"
        src.write_text(program(), encoding="utf-8"); rc, log = S.B.cl_compile(src, exe, "/O2"); assert rc == 0, log[-3000:]
        jobs = [(str(exe), r, n, tau, s, k) for r in rules for n in NAMES for tau in TAUS for s in STARTS for k in SEEDS]
        with ThreadPoolExecutor(os.cpu_count()) as p: rows = list(p.map(one, jobs))
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    judge(rows)


if __name__ == "__main__":
    main()
