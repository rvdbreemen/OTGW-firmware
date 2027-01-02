#!/usr/bin/env python3
"""TASK-2001: what does a weekly schedule do to the heating curve self-tune? Closed loop, no change to src/.

REAL CODE: the whole SAT control loop (PID, PWM, CH, cold cutoff, self-tune), through the program of
tests/test_sat_tuner_no_demand_3948.py. MODEL: that test's house and boiler; here the target follows a 7-day schedule.
A target change does what updateSetting("SATtargettemp") does: set the target, reset the control state.

CRITERION, written down before the first run. Recommendation A (accept slower learning) stands when, for every schedule
and house, starting from a curve that is right (0.8):
  1. the median end value is within 0.2 of the median with a constant target of the same comfort temperature, and
  2. no single run ends below 0.6 or above 1.0 (the curve runs away).
A curve that starts wrong (0.4, 2.0) is reported, with the day of the last step: how much slower is it?
Run: python docs/sat/sim-2001/sim_weekly_schedule.py [out.csv]
     SETTLE_LIMIT=8 python ... out.csv   the same with another limit in satTuneSettling(), patched in memory (added after
     the first result, see README.md; the schedules with a constant target are skipped, the limit does nothing there)
"""
import csv, math, os, random, re, statistics as st, subprocess, sys, tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests"))
import sat_loop_build as B                      # noqa: E402
import test_sat_tuner_no_demand_3948 as N       # noqa: E402

DAYS, SEEDS, TAUS, STARTS = 42, (1, 2, 3, 4, 5), (20, 40, 100), (0.8, 2.0, 0.4)
LIMIT = int(os.environ.get("SETTLE_LIMIT", "4"))
W, Z = range(0, 5), range(5, 7)


def week(work, weekend=None):
    return [(d, int(h * 60), t) for days, pts in ((W, work), (Z, weekend or work)) for d in days for h, t in pts]


SCHEDULES = {   # comfort temperature, points
    "constant 20":       (20, week([(0, 20)])),
    "constant 21":       (21, week([(0, 21)])),
    "night 20/17":       (20, week([(7, 20), (23, 17)])),
    "4 points mild":     (20, week([(6.5, 20), (8.5, 18.5), (17, 20), (22.5, 17)], [(8, 20), (23, 17)])),
    "4 points presets":  (21, week([(6.5, 21), (8.5, 18), (17, 21), (22.5, 16)], [(8, 21), (23, 16)])),
    "8 points":          (20, week([(6, 20), (8, 18), (10, 20), (12, 18), (14, 20), (16, 18), (18, 20), (22, 17)])),
}


def program():
    s = N.program()
    s = N.patch(s, "  const float want = (h >= 7.0f && h < 23.0f) ? 20.0f : g_night;\n",
                "  const int mow = (int)((harnessTime(nullptr) / 60 - g_dow0) % 10080);\n"
                "  float want = g_pt[g_npt - 1].t; for (int i = 0; i < g_npt && g_pt[i].m <= mow; i++) want = g_pt[i].t;\n")
    s = N.patch(s, "static void house(float dt) {\n",
                "struct Pt { int m; float t; }; static Pt g_pt[64]; static int g_npt = 0; static long long g_dow0 = 0;\nstatic void house(float dt) {\n")
    s = N.patch(s, '    else if (!strcmp(cmd, "night")) g_night = (float)v;\n',
                '    else if (!strcmp(cmd, "point")) { double t = 0; sscanf(line, "%*s %*s %lf", &t); g_pt[g_npt].m = atoi(a); g_pt[g_npt++].t = (float)t; }\n'
                '    else if (!strcmp(cmd, "dow0")) g_dow0 = atoll(a);\n')
    # atoi() stops at 24.8 days
    if LIMIT != 4:
        s, n = re.subn(r"(static bool satTuneSettling\(SatTune& t, float target, float error, uint32_t nowMs, uint32_t hourMs\)\n\{)",
                       "#undef SAT_CT_SETTLE_MAX_HOURS\n#define SAT_CT_SETTLE_MAX_HOURS %dUL\n\\1" % LIMIT, s)
        assert n == 1, n
    return N.patch(s, '"run")) run((uint32_t)atoi(a));', '"run")) run((uint32_t)strtoul(a, nullptr, 10));')


def one(job):
    exe, name, tau, start, seed = job
    comfort, pts = SCHEDULES[name]
    rng, off = random.Random("3948|%d" % seed), 0.0     # the weather of the existing test; the same for every schedule
    day0 = N.START // 86400 * 1440
    cmds = ["house", "clock %d" % N.START, "dow0 %d" % day0] + ["point %d %.1f" % (d * 1440 + m, t) for d, m, t in pts]
    cmds += ["loadk 0.2", "croom %.0f" % (tau * 3600 * 0.15), "coeff %.2f" % start, "qmin 30", "room %d" % comfort]
    for d in range(DAYS):
        off = 0.7 * off + math.sqrt(0.51) * 3.0 * rng.gauss(0, 1)
        cmds += ["outbase %.2f" % (5.0 + off), "run %d" % ((d + 1) * 86400000)]
    r = subprocess.run([exe], input="\n".join(cmds) + "\n", capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, (r.returncode, r.stderr[-300:])
    hours, steps = Counter(), []
    for line in r.stdout.splitlines():
        q = line.split()
        if q[2] == "HOUR":
            hours["counted" if q[3] == "1" else q[4]] += 1
        elif q[2] == "SETTING" and q[3] == "SATcoefficient":
            steps.append((int(q[1]) / 864e5, float(q[4])))
    assert sum(hours.values()) > DAYS * 24 - 5, hours
    vals = [start] + [c for _, c in steps]
    dirs = [1 if b > a else -1 for a, b in zip(vals, vals[1:]) if b != a]
    return dict(schedule=name, tau=tau, start=start, seed=seed, end=vals[-1], low=min(vals), high=max(vals), steps=len(steps),
                reversals=sum(a != b for a, b in zip(dirs, dirs[1:])), last_step_day=round(steps[-1][0], 1) if steps else 0,
                day_in_band=next((round(d, 1) for d, c in steps if 0.6 <= c <= 1.0), "" if not 0.6 <= start <= 1.0 else 0),
                counted_per_day=round(hours["counted"] / DAYS, 2), target_change=hours["target_change"], no_demand=hours["no_demand"],
                other=sum(v for k, v in hours.items() if k not in ("counted", "target_change", "no_demand")),
                trace=";".join("%.2f:%.2f" % x for x in steps))


def main():
    with tempfile.TemporaryDirectory() as t:
        src, exe = Path(t) / "s.cpp", Path(t) / "s.exe"
        src.write_text(program(), encoding="utf-8")
        rc, out = B.cl_compile(src, exe, "/O2")
        assert rc == 0, out[-3000:]
        names = [n for n in SCHEDULES if LIMIT == 4 or not n.startswith("constant")]
        jobs = [(str(exe), n, tau, s, k) for n in names for tau in TAUS for s in STARTS for k in SEEDS]
        with ThreadPoolExecutor(os.cpu_count()) as p:
            rows = list(p.map(one, jobs))
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("results.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    print("%-17s %4s %5s | %-16s | %5s %4s | %7s %7s | %7s %6s %6s %6s" %
          ("schedule", "tau", "start", "end med (range)", "steps", "rev", "band d", "last d", "cnt/day", "tgt", "nodem", "other"))
    for n in names:
        for tau in TAUS:
            for s in STARTS:
                g = [r for r in rows if (r["schedule"], r["tau"], r["start"]) == (n, tau, s)]
                m = lambda k: st.median(r[k] for r in g)
                e = [r["end"] for r in g]
                band = [r["day_in_band"] for r in g if r["day_in_band"] != ""]
                print("%-17s %4d %5.1f | %.2f (%.2f-%.2f) | %5.0f %4.0f | %4s/%d %7.1f | %7.1f %6.0f %6.0f %6.0f" %
                      (n, tau, s, m("end"), min(e), max(e), m("steps"), m("reversals"), "%.1f" % st.median(band) if band else "-", len(band),
                       m("last_step_day"), m("counted_per_day"), m("target_change"), m("no_demand"), m("other")))


if __name__ == "__main__":
    main()
