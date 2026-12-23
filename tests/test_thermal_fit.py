#!/usr/bin/env python3
"""TASK-3729.1: tools/thermal/thermal_fit.py recovers a known house, and its mutants fail.

A synthetic 1R1C house (tools/thermal/synth_house.py) with known H and C, heated by a boiler that follows the
OpenTherm MsgID 17 definition, goes through the real analysis tool as a subprocess, the same way a field run
does. Acceptance: H and C within 10 % on 28 days, the gas-meter check picks model B, and two mutants that must
bias H fail: the energy signature without the gains intercept, and the uncalibrated firmware power model A.

The synthetic house is the generator's model, not a real house: this proves the pipeline recovers what the model
contains, not that real houses behave like it. That gap is what the field test (TASK-3729.2) is for.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "thermal", "thermal_fit.py")
SYNTH = os.path.join(ROOT, "tools", "thermal", "synth_house.py")
TOL = 0.10

HOUSES = (                         # (name, H kW/K, C kWh/K, seed)
    ("medium", 0.15, 6.0, 7),
    ("leaky-light", 0.22, 4.0, 11),
)


def run_tool(d, mutant=""):
    env = dict(os.environ)
    env.pop("THERMAL_MUTANT", None)
    if mutant:
        env["THERMAL_MUTANT"] = mutant
    res = os.path.join(d, f"res{('_' + mutant) if mutant else ''}.json")
    subprocess.run([sys.executable, TOOL, "--otframes", os.path.join(d, "otframes.log"), "--gas",
                    os.path.join(d, "gas.csv"), "--tz", "UTC", "--efficiency", "0.92", "--json", res,
                    "--out", os.devnull], check=True, env=env, cwd=ROOT)
    with open(res) as f:
        return json.load(f)


class SyntheticHouse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cases = {}
        for name, H, C, seed in HOUSES:
            d = os.path.join(cls.tmp.name, name)
            subprocess.run([sys.executable, SYNTH, d, "--days", "28", "--seed", str(seed), "--H", str(H),
                            "--C", str(C)], check=True, capture_output=True, cwd=ROOT)
            cls.cases[name] = (d, H, C)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rel(self, est, true):
        return abs(est / true - 1.0)

    def test_recovers_H_and_C(self):
        for name, (d, H, C) in self.cases.items():
            with self.subTest(house=name):
                o = run_tool(d)
                h = o["signature"]["H_kW_per_K"]
                c = o["derived"]["C_kWh_per_K"]
                self.assertLess(self.rel(h, H), TOL, f"H {h:.4f} vs {H}")
                self.assertLess(self.rel(c, C), TOL, f"C {c:.2f} vs {C}")
                self.assertLessEqual(o["signature"]["H_p2_5"], H * 1.02)
                self.assertGreaterEqual(o["signature"]["H_p97_5"], H * 0.98)
                for g, v in o["gates"].items():
                    self.assertTrue(v["pass"], f"{g}: {v['detail']}")

    def test_gas_check_picks_the_opentherm_model(self):
        for name, (d, _H, _C) in self.cases.items():
            with self.subTest(house=name):
                o = run_tool(d)
                self.assertEqual(o["power_verdict"], "model B")
                self.assertTrue(o["power_check"]["B"]["plausible"])
                self.assertFalse(o["power_check"]["A"]["plausible"])
                self.assertAlmostEqual(o["power_check"]["B"]["a_gas_per_ch_heat"], 1 / 0.92, delta=0.01)

    def test_mutant_without_gains_intercept_fails(self):
        for name, (d, H, _C) in self.cases.items():
            with self.subTest(house=name):
                o = run_tool(d, "no_intercept")
                self.assertGreater(self.rel(o["signature"]["H_kW_per_K"], H), TOL)

    def test_mutant_uncalibrated_model_a_fails(self):
        for name, (d, H, _C) in self.cases.items():
            with self.subTest(house=name):
                o = run_tool(d, "model_a")
                self.assertGreater(self.rel(o["signature"]["H_kW_per_K"], H), TOL)


class BundleLoader(unittest.TestCase):
    """The --bundle path (raw/batches.jsonl, decoded with otrec) gives the same result as --otframes."""

    def test_bundle_equals_otframes(self):
        import base64
        sys.path.insert(0, os.path.join(ROOT, "tools", "remote-telemetry"))
        sys.path.insert(0, os.path.join(ROOT, "tools", "thermal"))
        import otrec
        import thermal_fit
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, SYNTH, d, "--days", "28", "--seed", "7"], check=True,
                           capture_output=True, cwd=ROOT)
            frames = thermal_fit.read_otframes(os.path.join(d, "otframes.log"))
            os.makedirs(os.path.join(d, "run", "raw"))
            with open(os.path.join(d, "run", "raw", "batches.jsonl"), "w") as f:
                for i in range(0, len(frames), 400):            # records of 400 frames, like a batch upload
                    chunk = frames[i:i + 400]
                    payload = otrec.pack_mix(chunk[0][0], chunk)
                    f.write(json.dumps({"t0": chunk[0][0], "fmt": otrec.FMT_MIX_V1,
                                        "payload": base64.b64encode(payload).decode()}) + "\n")
            got, _ticks = thermal_fit.read_bundle(os.path.join(d, "run"))
            self.assertEqual(got, frames)


if __name__ == "__main__":
    unittest.main(verbosity=2)
