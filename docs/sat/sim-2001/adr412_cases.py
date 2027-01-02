#!/usr/bin/env python3
"""TASK-2001: the settle rules in the 120 day simulation of ADR-412 (tests/test_sat_tuner_settle_gate_3575.py), no change to src/.

True coefficient 1.8, start 1.0, a random disturbance per hour of 0.2 C/h. Added here: a house that reacts 3 times as slowly (loss and
gains / 3), a night of 15 C, a 4 point day, and a sensor with steps of 0.1 C and random noise. Real tuner, simple controller.
CRITERION, written down before the first run: a rule passes a case when every run makes at least one step, and the median last
coefficient is within 0.2 of the median with a fixed target and the same house and sensor.
Run: python docs/sat/sim-2001/adr412_cases.py RULE [RULE ...]   (SENSORS=0,0.1 limits the sensors)
"""
import os, statistics as st, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests")); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_tuner_settle_gate_3575 as G                       # noqa: E402
import settle_rule                                                # noqa: E402

EDITS = [
    ("  const float K = 0.1f, ", "  const float slow = (float)atof(argv[13]), sens = (float)atof(argv[14]); const float K = 0.1f / slow, "),
    ("sched == 0 ? 20.0f : (dayTime ? 20.0f : (sched == 1 ? 17.0f : 18.5f))",
     "sched == 0 ? 20.0f : sched == 4 ? (m < 390 || m >= 1350 ? 17.0f : m >= 510 && m < 1020 ? 18.5f : 20.0f) : (dayTime ? 20.0f : sched == 1 ? 17.0f : sched == 2 ? 18.5f : 15.0f)"),
    ("      const float e = target - tin;\n", "      const float seen = sens > 0.0f ? roundf((tin + 2.0f * sens * noise()) * 10.0f) / 10.0f : tin;\n      const float e = target - seen;\n"),
    ("+ gains + hourGain)", "+ (gains + hourGain) / slow)"),
    ("  fputs(g_log, stdout);\n", "")]                            # the hour log is large and not used here
SENSORS = [float(x) for x in os.environ.get("SENSORS", "0,0.05,0.1,0.2").split(",")]
CASES = {0: "fixed 20", 1: "night 17", 2: "night 18.5", 3: "night 15", 4: "4 points"}


def main():
    with tempfile.TemporaryDirectory() as t:
        exes = {}
        for i, rule in enumerate(sys.argv[1:]):
            s = G.source()
            for a, b in EDITS:
                assert s.count(a) == 1, a
                s = s.replace(a, b)
            cpp = Path(t) / ("r%d.cpp" % i); cpp.write_text(settle_rule.patch(s, rule), encoding="utf-8")
            exes[rule] = str(G.clk.base.compile_cpp(cpp, Path(t) / ("r%d.exe" % i)))

        def one(j):
            rule, slow, sens, sched, seed = j
            tag = Path(t) / "_".join(map(str, (list(exes).index(rule),) + j[1:]))
            env = dict(os.environ, SATTUNE_FILE=str(tag) + ".json", SATTUNE_HIST_FILE=str(tag) + ".steps.json")
            r = subprocess.run([exes[rule], "1.8", "1.0", "120", "0.0", "3.0", "0", "0.2", str(seed), "-1", "0.0", str(sched), "1", str(slow), str(sens)],
                               capture_output=True, text=True, check=True, env=env, cwd=t)
            return j[:4], float(r.stdout.split("FINAL coeff=")[1].split()[0]), r.stdout.count("STEP day=")
        rows = {}
        with ThreadPoolExecutor(os.cpu_count()) as p:
            for k, c, n in p.map(one, [(r, sl, se, c, k) for r in exes for sl in (1, 3) for se in SENSORS for c in CASES for k in (1, 2, 3, 4, 5)]):
                rows.setdefault(k, []).append((c, n))
    print("last coefficient: median (range), median steps; true value 1.8")
    for rule in exes:
        bad = 0
        for sl in (1, 3):
            for se in SENSORS:
                ref = st.median(x[0] for x in rows[rule, sl, se, 0]); out = []
                for c in CASES:
                    g = rows[rule, sl, se, c]; e = [x[0] for x in g]; m = st.median(e)
                    f = c and (abs(m - ref) > 0.2001 or min(x[1] for x in g) == 0); bad += bool(f)
                    out.append("%s %.2f (%.2f-%.2f) %d%s" % (CASES[c], m, min(e), max(e), st.median(x[1] for x in g), " FAIL" if f else ""))
                print("%-14s slow x%d sensor +-%.2f | %s" % (rule, sl, se, " | ".join(out)))
        print("%s: %d of %d cases fail" % (rule, bad, 8 * len(SENSORS)))


main()
