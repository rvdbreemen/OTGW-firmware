#!/usr/bin/env python3
"""TASK-3387: .claude/skills/dl-remote-telemetry/scripts/field_proof.py (the evaluator) and the real proof-specs.json, on SYNTHETIC facts.

A fixture that should FAIL, one that should PASS and the INSUFFICIENT ones all run through the real evaluator. The PASS fixture is the
only one that may print PASS; every minimum of the spec has a fixture that falls just below it.
RED run: OTGW_FIELD_PROOF_DIR=<a folder with a field_proof.py whose evaluate() always answers PASS> python tests/test_field_proof.py
Run: python tests/test_field_proof.py
"""
import copy
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / ".claude" / "skills" / "dl-remote-telemetry"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(REPO / "tests"))
if os.environ.get("OTGW_FIELD_PROOF_DIR"):      # a stub or an older version of the evaluator, for the red run
    sys.path.insert(0, os.environ["OTGW_FIELD_PROOF_DIR"])
import field_proof as fp  # noqa: E402

DAY = 86400000
T0 = int(dt.datetime(2026, 12, 8, tzinfo=dt.timezone.utc).timestamp()) * 1000
SPECS = {s["id"]: s for s in fp.load_specs(SKILL / "proof-specs.json")}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], capture_output=True, text=True, check=True).stdout.strip()


def make_repo(root):
    """c1, then the fix commit F, then c2: build 'before' holds c1 (no fix), build 'after' holds c2 (the fix is an ancestor)."""
    repo = Path(root) / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    out = {}
    for label in ("c1", "fix", "c2"):
        (repo / f"{label}.txt").write_text(label, encoding="utf-8")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", label)
        out[label] = git(repo, "rev-parse", "--short=9", "HEAD")
    return repo, out


def day(n):
    return dt.datetime.fromtimestamp((T0 + n * DAY) / 1000, dt.timezone.utc).strftime("%Y-%m-%d")


def build(name, githash, days=(0, 1), band_h=20, get_in_band=40, in_band_503=0, out_503=0, route_table="decoded",
          scanned=None, hits=None, first=T0, hours=48, one_side_503=0, location=None, never=None):
    """One build entry of a facts.json, written the way field_facts writes it."""
    return {
        "build_id": (name or "x")[-8:].replace(".", "0").replace("+", "0").ljust(8, "0")[:8], "name": name, "githash": githash,
        "route_table": route_table, "records": 100, "first_ms": first, "last_ms": first + hours * 3600000, "hours": hours,
        "health": {"n": 100, "min_block": 7668, "max_block": 7668, "min_free_heap": 1, "hist": {"7": 100}, "below_8192_n": 100,
                   "below_8192_s": 1.0, "below_8192_h": 1.0,
                   "day_bucket_s": {day(d): {"7": band_h * 3600.0} for d in days}},
        "rest_by_route": {"3": {"get200": get_in_band, "get200_pairs": {"7-7": get_in_band}, "get200_unbracketed": 0, "c503": in_band_503 + out_503 + one_side_503,
                                "c503_pairs": {k: v for k, v in (("7-7", in_band_503), ("9-9", out_503), ("7-15", one_side_503)) if v}, "c503_unbracketed": 0, "status": {}}},
        "rest_by_name": {}, "route_index_names": {"3": "sat" if route_table == "decoded" else "unknown"},
        "privacy": {"scanned": scanned if scanned is not None else {"events": 5000, "debug_lines": 2000}, "hits": hits or {}},
        **({"location": location} if location is not None else {}),
        **({"never_collected": never} if never is not None else {}),
    }


def window_run(end_ms):
    """A run folder name the way dl_telemetry.py writes it: pull stamp, then the window; the window end is the 'to-' part."""
    z = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y%m%dT%H%MZ")
    return f"2026-12-20_0000_from-{z(end_ms - DAY)}_to-{z(end_ms)}"


def unit(unit_id, builds, last_ms=None, runs=None):
    bs = {b["build_id"]: b for b in builds}
    return {"schema_version": 1, "unit": unit_id, "params": {}, "runs": runs or [], "records": 1, "first_ms": min(b["first_ms"] for b in builds),
            "last_ms": last_ms or max(b["last_ms"] for b in builds), "unattributed_events": 0, "builds": bs}


class Evaluator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.repo, cls.h = make_repo(cls.tmp.name)
        cls.after = f"2.0.0-beta.2+{cls.h['c2']}"
        cls.before = f"2.0.0-beta.1+{cls.h['c1']}"
        cls.spec = copy.deepcopy(SPECS["TASK-3277-AC2"])
        cls.spec["fixed_in"] = [cls.h["fix"]]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_sat(self, units, now_ms=None):
        res = fp.evaluate(units, [self.spec], self.repo, now_ms)
        self.assertEqual(len(res), 1, res)
        return res[0]

    def two_units(self, **kw):
        return [unit("rexa", [build(self.after, self.h["c2"], **kw)]), unit("yfhd", [build(self.after, self.h["c2"], **kw)])]

    # ---- TASK-3277 AC2
    def test_pass_needs_every_minimum_and_says_route_level(self):
        r = self.run_sat(self.two_units())
        self.assertEqual(r["verdict"], "PASS", r["fact"])
        self.assertIn("route level", r["fact"])
        self.assertIn("rexa,yfhd", r["evidence"])
        self.assertTrue(r["fact"].startswith("TASK-3277 AC2 PASS:"))

    def test_an_excluded_unit_counts_for_nothing(self):
        units = self.two_units()
        res = fp.evaluate(units, [self.spec], self.repo, None, exclude=("yfhd",))
        self.assertEqual([r["verdict"] for r in res], ["INSUFFICIENT"], res)
        self.assertNotIn("yfhd", res[0]["evidence"])
        self.assertEqual(fp.evaluate(units, [self.spec], self.repo, None, exclude=("rexa", "yfhd")), [])

    def test_one_unit_is_insufficient_and_the_bench_ac_stands(self):
        r = self.run_sat(self.two_units()[:1])
        self.assertEqual(r["verdict"], "INSUFFICIENT", r["fact"])
        self.assertIn("bench AC stands", r["fact"])

    def test_each_minimum_just_below_is_insufficient_never_pass(self):
        for label, kw in (("hours", {"band_h": 7.9}), ("days", {"days": (0, 2)}), ("one day only", {"days": (0,)}), ("samples", {"get_in_band": 14})):
            r = self.run_sat(self.two_units(**kw))
            self.assertEqual(r["verdict"], "INSUFFICIENT", f"{label}: {r['fact']}")
        # the same at exactly the minimum passes: 8 h, 2 consecutive days, 2 units x 15 samples = 30
        self.assertEqual(self.run_sat(self.two_units(band_h=8, get_in_band=15))["verdict"], "PASS")

    def test_one_503_inside_the_band_fails_even_below_every_minimum(self):
        r = self.run_sat([unit("rexa", [build(self.after, self.h["c2"], days=(0,), band_h=1, get_in_band=1, in_band_503=1)])])
        self.assertEqual(r["verdict"], "FAIL", r["fact"])
        self.assertIn("counterexample", r["fact"])

    def test_a_503_outside_the_band_is_counted_but_does_not_fail(self):
        r = self.run_sat(self.two_units(out_503=5))
        self.assertEqual(r["verdict"], "PASS", r["fact"])
        self.assertIn("5 x 503 outside the band".replace("5 x", "10 x"), r["fact"])      # 2 units x 5

    def test_a_503_in_the_band_on_one_side_only_is_a_review_never_a_pass(self):
        # the real case: block 7668 before the burst, 16372 after it (rexa, 8 Dec): not a both-sides counterexample, not a PASS either
        r = self.run_sat(self.two_units(one_side_503=3))
        self.assertEqual(r["verdict"], "REVIEW", r["fact"])
        self.assertIn("6 x 503 with the block inside the band on one side only", r["fact"])
        self.assertTrue(r["ledger"])
        # below every minimum it still asks for a human
        low = self.run_sat([unit("rexa", [build(self.after, self.h["c2"], days=(0,), band_h=1, get_in_band=1, one_side_503=1)])])
        self.assertEqual(low["verdict"], "REVIEW", low["fact"])
        # a both-sides counterexample outranks it
        both = self.run_sat([unit("rexa", [build(self.after, self.h["c2"], in_band_503=1, one_side_503=2)])])
        self.assertEqual(both["verdict"], "FAIL", both["fact"])

    def test_a_build_without_the_fix_is_skipped_and_never_written(self):
        r = self.run_sat([unit("rexa", [build(self.before, self.h["c1"], in_band_503=26)])])
        self.assertEqual(r["verdict"], "SKIP", r["fact"])
        self.assertFalse(r["ledger"])
        self.assertIn("26 x 503", r["fact"])
        # the baseline shows the one-sided ones too, so a burst like rexa's is not hidden in "outside"
        one = self.run_sat([unit("rexa", [build(self.before, self.h["c1"], one_side_503=26)])])
        self.assertIn("26 x 503 with the block inside the band on one side only", one["fact"])

    def test_unknown_route_table_and_unknown_githash_are_insufficient(self):
        r = self.run_sat([unit("rexa", [build(self.after, self.h["c2"], route_table="unknown")])])
        self.assertEqual((r["verdict"], "not decoded" in r["fact"]), ("INSUFFICIENT", True))
        r = self.run_sat([unit("rexa", [build("2.0.0-beta.9", None)])])
        self.assertEqual((r["verdict"], "unknown" in r["fact"]), ("INSUFFICIENT", True))

    def test_the_fallback_note_appears_after_the_days_in_the_spec(self):
        young = self.run_sat(self.two_units(days=(0,)), now_ms=T0 + 3 * DAY)
        old = self.run_sat(self.two_units(days=(0,)), now_ms=T0 + 9 * DAY)
        self.assertNotIn("Fallback reached", young["fact"])
        self.assertIn("Fallback reached", old["fact"])

    # ---- TASK-3010 AC5
    def run_privacy(self, units):
        res = fp.evaluate(units, [SPECS["TASK-3010-AC5"]], self.repo)
        return {r["verdict"]: r for r in res}

    def test_privacy_pass_fail_insufficient_and_review(self):
        ok = self.run_privacy([unit("rexa", [build(self.after, self.h["c2"])])])
        self.assertEqual(list(ok), ["PASS"], ok)
        self.assertIn("PocketBase device record", ok["PASS"]["fact"])
        bad = self.run_privacy([unit("rexa", [build(self.after, self.h["c2"], hits={"ipv4": 2})])])
        self.assertEqual(list(bad), ["FAIL"])
        self.assertIn("ipv4", bad["FAIL"]["fact"])
        self.assertNotIn("PASS", bad)
        nodebug = self.run_privacy([unit("rexa", [build(self.after, self.h["c2"], scanned={"events": 5000})])])
        self.assertEqual(list(nodebug), ["INSUFFICIENT"])
        self.assertIn("not scanned is not zero hits", nodebug["INSUFFICIENT"]["fact"])
        few = self.run_privacy([unit("rexa", [build(self.after, self.h["c2"], scanned={"events": 10, "debug_lines": 5})])])
        self.assertEqual(list(few), ["INSUFFICIENT"])
        words = self.run_privacy([unit("rexa", [build(self.after, self.h["c2"], hits={"ssid_word": 4, "mqtt_user_word": 2})])])
        self.assertEqual(sorted(words), ["PASS", "REVIEW"])
        self.assertIn("ssid_word", words["REVIEW"]["fact"])

    def test_a_privacy_pass_says_for_how_many_units_the_debug_text_was_scanned(self):
        both = [unit("rexa", [build(self.after, self.h["c2"], scanned={"events": 5000, "debug_lines": 2000})]),
                unit("yfhd", [build(self.after, self.h["c2"], scanned={"events": 5000})])]       # no debug text for this unit
        res = self.run_privacy(both)
        self.assertEqual(list(res), ["PASS"], res)
        self.assertIn("debug text scanned for 1 of 2 units (rexa)", res["PASS"]["fact"])
        self.assertIn("debug text units rexa", res["PASS"]["evidence"])
        one = self.run_privacy([unit("rexa", [build(self.after, self.h["c2"])])])
        self.assertIn("debug text scanned for 1 of 1 units (rexa)", one["PASS"]["fact"])

    # ---- TASK-3010 AC4
    def run_location(self, units):
        res = fp.evaluate(units, [SPECS["TASK-3010-AC4"]], self.repo)
        self.assertEqual(len(res), 1, res)
        return res[0]

    def loc_units(self, **loc):
        return [unit("rexa", [build(self.after, self.h["c2"], location=dict(loc))]), unit("yfhd", [build(self.after, self.h["c2"], location=dict(loc))])]

    def test_location_at_a_tenth_of_a_degree_is_a_pass_that_names_its_scope(self):
        r = self.run_location(self.loc_units(values=300))
        self.assertEqual(r["verdict"], "PASS", r["fact"])
        self.assertIn("600 location values", r["fact"])
        self.assertIn("events only", r["fact"])
        self.assertIn("rexa,yfhd", r["evidence"])
        self.assertTrue(r["fact"].startswith("TASK-3010 AC4 PASS:"))

    def test_one_finer_location_value_is_a_fail_with_counts_only(self):
        units = self.loc_units(values=300)
        units[0]["builds"][next(iter(units[0]["builds"]))]["location"] = {"values": 300, "finer": 2}
        r = self.run_location(units)
        self.assertEqual(r["verdict"], "FAIL", r["fact"])
        self.assertIn("2 of 600", r["fact"])

    def test_location_below_a_minimum_or_missing_is_insufficient_never_pass(self):
        for label, units in (("few values", self.loc_units(values=40)),
                             ("one unit", self.loc_units(values=300)[:1]),
                             ("no counts in the facts", [unit("rexa", [build(self.after, self.h["c2"])]), unit("yfhd", [build(self.after, self.h["c2"])])])):
            r = self.run_location(units)
            self.assertEqual(r["verdict"], "INSUFFICIENT", label + ": " + r["fact"])

    # ---- TASK-3138 AC3: the never-collected list
    CLEAN = {"setting_events": 120, "setting_plain": 80, "setting_marker": 30, "secret_named": 10}

    def run_never(self, units):
        return fp.evaluate(units, [SPECS["TASK-3138-AC3"]], self.repo)

    def never_units(self, never=None, location=None, hits=None, scanned=None, n=2):
        def one(u):
            return unit(u, [build(self.after, self.h["c2"], never=dict(self.CLEAN, **(never or {})), location=location or {"values": 300},
                                  hits=hits, scanned=scanned)])
        return [one(u) for u in ("rexa", "yfhd", "3sbc")[:n]]

    def test_a_clean_download_is_a_pass_that_names_what_it_cannot_check(self):
        res = self.run_never(self.never_units())
        self.assertEqual([r["verdict"] for r in res], ["PASS"], res)
        f = res[0]["fact"]
        self.assertTrue(f.startswith("TASK-3138 AC3 PASS:"), f)
        for part in ("ip 0", "mac 0", "e-mail 0", "0 of 240 setting values are free text", "0 of 20 secret-named", "0 of 600 location values",
                     "0 of the never-written events", "Not checked here", "SSID", "debug text scanned for 2 of 2 units"):
            self.assertIn(part, f)

    def test_each_row_of_the_list_has_its_own_fail(self):
        cases = {
            "ip": dict(hits={"ipv4": 1}), "mac": dict(hits={"mac": 2}), "host name": dict(hits={"hostname_local": 1}), "e-mail": dict(hits={"email": 1}),
            "free text": dict(never={"setting_other": 1}), "secret": dict(never={"secret_leak": 1}),
            "telnet": dict(never={"kind_telnet_key": 1}), "bridge": dict(never={"kind_bridge_in": 1}), "date": dict(never={"kind_date": 1}),
            "location": dict(location={"values": 300, "finer": 1}),
        }
        for label, kw in cases.items():
            res = self.run_never(self.never_units(**kw))
            self.assertEqual([r["verdict"] for r in res], ["FAIL"], label + ": " + str(res))
            self.assertTrue(res[0]["fact"].startswith("TASK-3138 AC3 FAIL:"), res[0]["fact"])
            self.assertNotIn("1.2.3.4", res[0]["fact"] + res[0]["evidence"])

    def test_word_hits_and_unreadable_settings_are_review_next_to_the_pass(self):
        res = self.run_never(self.never_units(hits={"ssid_word": 3}, never={"setting_unparsed": 2}))
        self.assertEqual(sorted(r["verdict"] for r in res), ["PASS", "REVIEW"], res)

    def test_a_download_below_a_minimum_or_without_counts_is_insufficient_never_pass(self):
        facts_old = [unit(u, [build(self.after, self.h["c2"], location={"values": 300})]) for u in ("rexa", "yfhd")]      # facts.json from before this check
        facts_no_loc = [unit(u, [build(self.after, self.h["c2"], never=dict(self.CLEAN))]) for u in ("rexa", "yfhd")]
        for label, units in (("one unit", self.never_units(n=1)),
                             ("few events", self.never_units(scanned={"events": 300, "debug_lines": 2000})),
                             ("no debug text", self.never_units(scanned={"events": 5000})),
                             ("few setting events", self.never_units(never={"setting_events": 10, "setting_plain": 10, "setting_marker": 0, "secret_named": 0})),
                             ("facts without never_collected", facts_old), ("facts without location", facts_no_loc)):
            res = self.run_never(units)
            self.assertEqual([r["verdict"] for r in res], ["INSUFFICIENT"], label + ": " + str(res))
            if label.startswith("facts without"):
                self.assertIn("regenerate", res[0]["fact"], label)

    def never_unit(self, name, debug):
        scanned = {"events": 5000, "debug_lines": debug} if debug else {"events": 5000}
        return unit(name, [build(self.after, self.h["c2"], never=dict(self.CLEAN), location={"values": 300}, scanned=scanned)])

    def test_debug_text_for_fewer_than_min_units_units_is_insufficient_never_pass(self):
        # A PASS must never be weaker than its first word: the events rule asks for min_units units, so the debug text rule does too.
        res = self.run_never([self.never_unit("rexa", 2000), self.never_unit("yfhd", 0)])
        self.assertEqual([r["verdict"] for r in res], ["INSUFFICIENT"], res)
        self.assertIn("debug text scanned for 1 of 2 units needed", res[0]["fact"])
        self.assertFalse(res[0]["fact"].startswith("TASK-3138 AC3 PASS"), res[0]["fact"])

    def test_debug_text_for_min_units_of_more_units_is_enough_and_the_pass_names_the_coverage(self):
        res = self.run_never([self.never_unit("rexa", 2000), self.never_unit("yfhd", 2000), self.never_unit("3sbc", 0)])
        self.assertEqual([r["verdict"] for r in res], ["PASS"], res)
        self.assertIn("debug text scanned for 2 of 3 units", res[0]["fact"])

    def test_the_units_rule_stands_on_its_own_when_a_spec_needs_no_debug_text(self):
        # With need_debug_text on, one unit can never have debug text for min_units units, so that rule hides the units rule.
        # A spec without the debug need must still refuse one unit by itself.
        spec = dict(SPECS["TASK-3138-AC3"], need_debug_text=False)
        one = fp.evaluate(self.never_units(n=1, scanned={"events": 5000}), [spec], self.repo)
        self.assertEqual([r["verdict"] for r in one], ["INSUFFICIENT"], one)
        self.assertIn("units 1 of 2", one[0]["fact"])
        two = fp.evaluate(self.never_units(n=2, scanned={"events": 5000}), [spec], self.repo)
        self.assertEqual([r["verdict"] for r in two], ["PASS"], two)

    # ---- silent after a build change
    def test_a_unit_silent_right_after_the_change_is_a_fail_for_that_build(self):
        a, b = f"2.0.0-beta.1+{self.h['c1']}", f"2.0.0-beta.2+{self.h['c2']}"
        silent = unit("3sbc", [build(a, self.h["c1"], first=T0, hours=30), build(b, self.h["c2"], first=T0 + 30 * 3600000, hours=1)])
        alive = unit("rexa", [build(b, self.h["c2"], first=T0, hours=96)])
        res = [r for r in fp.evaluate([silent, alive], [SPECS["BUILD-SILENT"]], self.repo)]
        self.assertEqual([(r["verdict"], r["build"]) for r in res], [("FAIL", b)])
        self.assertIn("3sbc", res[0]["fact"])
        self.assertIn("reason is not in the data", res[0]["fact"])
        steady = unit("3sbc", [build(a, self.h["c1"], first=T0, hours=30), build(b, self.h["c2"], first=T0 + 30 * 3600000, hours=60)])
        self.assertEqual(fp.evaluate([steady, alive], [SPECS["BUILD-SILENT"]], self.repo), [])

    def test_silence_is_measured_to_the_end_of_the_units_own_pull_window(self):
        a, b = f"2.0.0-beta.1+{self.h['c1']}", f"2.0.0-beta.2+{self.h['c2']}"
        last = T0 + 31 * 3600000                                   # the unit's last record
        alive = unit("rexa", [build(b, self.h["c2"], first=T0, hours=96)])           # another unit has data until T0 + 96 h

        def silent(end_ms):
            return unit("3sbc", [build(a, self.h["c1"], first=T0, hours=30), build(b, self.h["c2"], first=T0 + 30 * 3600000, hours=1)],
                        runs=[window_run(end_ms)])
        early = fp.evaluate([silent(last + 1 * 3600000), alive], [SPECS["BUILD-SILENT"]], self.repo)
        self.assertEqual(early, [], "pulled only 1 h after the last record: silence is not shown, whatever the other units did")
        late = fp.evaluate([silent(last + 9 * 3600000), alive], [SPECS["BUILD-SILENT"]], self.repo)
        self.assertEqual([r["verdict"] for r in late], ["FAIL"], late)
        self.assertIn("9.0 h", late[0]["fact"])
        self.assertIn("pull window", late[0]["fact"])
        # no window in the run names: the older reference (newest data of any unit) is used and named
        none = fp.evaluate([unit("3sbc", [build(a, self.h["c1"], first=T0, hours=30), build(b, self.h["c2"], first=T0 + 30 * 3600000, hours=1)]), alive],
                           [SPECS["BUILD-SILENT"]], self.repo)
        self.assertEqual([r["verdict"] for r in none], ["FAIL"])
        self.assertIn("newest data of any unit", none[0]["fact"])

    def test_the_pull_end_comes_from_to_or_else_from_the_pull_stamp(self):
        end = int(dt.datetime(2026, 12, 10, 19, 20, tzinfo=dt.timezone.utc).timestamp()) * 1000
        self.assertEqual(fp.pulled_until_ms({"runs": ["2026-12-10_2059_from-20261209T1920Z_to-20261210T1920Z"]}), end)
        stamp = int(dt.datetime(2026, 12, 10, 20, 59, tzinfo=dt.timezone.utc).timestamp()) * 1000
        self.assertEqual(fp.pulled_until_ms({"runs": ["2026-12-10_2059_24h"]}), stamp)
        self.assertEqual(fp.pulled_until_ms({"runs": ["2026-12-10_2059_24h", "2026-12-10_0047_from-20261209T0008Z_to-20261210T0007Z"]}), stamp)
        self.assertIsNone(fp.pulled_until_ms({"runs": ["notes", "x"]}))
        self.assertIsNone(fp.pulled_until_ms({}))

    # ---- the spec file
    def test_every_spec_states_what_the_plan_asks_for(self):
        for s in SPECS.values():
            self.assertIn("claim", s)
            self.assertTrue(s["signals"], s["id"])
            for sig in s["signals"]:
                for key in ("signal", "operator", "noise_floor", "sample_size"):
                    self.assertTrue(sig.get(key), f"{s['id']} {sig.get('signal')}: {key}")
        doc = json.loads((SKILL / "proof-specs.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(doc["limits"]), 8)
        self.assertEqual(SPECS["TASK-3277-AC2"]["min_unit_hours_per_day"], 8)
        for k in ("fixed_in", "min_units", "consecutive_days", "fallback_days", "min_get200_samples_in_band"):
            self.assertIn(k, SPECS["TASK-3277-AC2"])

    def test_a_band_off_the_bucket_edge_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = {"schema_version": 1, "specs": [dict(SPECS["TASK-3277-AC2"], band_bytes=[6000, 8191])]}
            path = Path(tmp) / "s.json"
            path.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(fp.SpecError):
                fp.load_specs(path)


class Ledger(unittest.TestCase):
    def test_write_adds_each_line_once_never_creates_a_ledger_and_the_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, h = make_repo(tmp)
            ledgers = Path(tmp) / "_builds"
            ledgers.mkdir()
            name = f"2.0.0-beta.2+{h['c2']}"
            (ledgers / f"{name}.md").write_text("## Log (append-only)\n\n| time | who | type | fact | evidence |\n|---|---|---|---|---|\n", encoding="utf-8")
            facts_dir = Path(tmp) / "facts" / "rexa"
            facts_dir.mkdir(parents=True)
            spec = copy.deepcopy(SPECS["TASK-3277-AC2"])
            spec["fixed_in"] = [h["fix"]]
            specs_path = Path(tmp) / "specs.json"
            specs_path.write_text(json.dumps({"schema_version": 1, "specs": [spec]}), encoding="utf-8")
            other = unit("zzzz", [build("2.0.0-beta.3+" + h["c2"], h["c2"])])       # a build with no ledger
            (facts_dir / "facts.json").write_text(json.dumps(unit("rexa", [build(name, h["c2"])])), encoding="utf-8")
            (Path(tmp) / "facts" / "zzzz").mkdir()
            (Path(tmp) / "facts" / "zzzz" / "facts.json").write_text(json.dumps(other), encoding="utf-8")
            args = ["--facts", str(Path(tmp) / "facts"), "--specs", str(specs_path), "--repo", str(repo), "--ledger-dir", str(ledgers)]
            self.assertEqual(fp.main(args), 0)
            self.assertNotIn("field-proof", (ledgers / f"{name}.md").read_text(encoding="utf-8"), "the dry run must not write")
            self.assertEqual(fp.main(args + ["--write"]), 0)
            rows = fp.load_buildledger().read_rows(ledgers / f"{name}.md")
            self.assertEqual([(r["who"], r["type"]) for r in rows], [("field-proof", "field")])
            self.assertTrue(rows[0]["fact"].startswith(fp.LEDGER_PREFIX), rows[0]["fact"])
            self.assertIn("spec values are proposals", rows[0]["fact"])
            self.assertIn("evaluator output", rows[0]["fact"])
            self.assertIn("TASK-3277 AC2", rows[0]["fact"])
            self.assertEqual(fp.main(args + ["--write"]), 0)
            self.assertEqual(len(fp.load_buildledger().read_rows(ledgers / f"{name}.md")), 1, "the same line is not added twice")
            self.assertEqual([p.name for p in ledgers.iterdir()], [f"{name}.md"], "a missing ledger is never created")

    def test_spec_id_limits_the_run_and_the_write_to_the_named_specs(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, h = make_repo(tmp)
            ledgers = Path(tmp) / "_builds"
            ledgers.mkdir()
            name = f"2.0.0-beta.2+{h['c2']}"
            (ledgers / f"{name}.md").write_text("## Log (append-only)\n\n| time | who | type | fact | evidence |\n|---|---|---|---|---|\n", encoding="utf-8")
            for u in ("rexa", "yfhd"):
                d = Path(tmp) / "facts" / u
                d.mkdir(parents=True)
                (d / "facts.json").write_text(json.dumps(unit(u, [build(name, h["c2"], location={"values": 300})])), encoding="utf-8")
            args = ["--facts", str(Path(tmp) / "facts"), "--repo", str(repo), "--ledger-dir", str(ledgers)]
            self.assertEqual(fp.main(args + ["--spec-id", "TASK-3010-AC4", "--write"]), 0)
            rows = fp.load_buildledger().read_rows(ledgers / f"{name}.md")
            self.assertEqual(len(rows), 1, [r["fact"][:60] for r in rows])
            self.assertIn("TASK-3010 AC4", rows[0]["fact"])
            self.assertEqual(fp.main(args + ["--spec-id", "NO-SUCH-SPEC"]), 2)

    def test_a_schema_it_does_not_know_is_refused_with_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "facts.json"
            f.write_text(json.dumps({"schema_version": 99, "unit": "abcd", "builds": {}}), encoding="utf-8")
            self.assertEqual(fp.main(["--facts", str(f)]), 2)


class EndToEnd(unittest.TestCase):
    def test_facts_made_by_field_facts_run_through_the_evaluator(self):
        """The generator's output fed to the real evaluator: build A of the field_facts fixture has 3 x 503 on route sat inside the band."""
        import test_field_facts as tf
        with tempfile.TemporaryDirectory() as tmp:
            fx = tf.Fixture(tmp)
            facts = fx.facts()
            spec = copy.deepcopy(SPECS["TASK-3277-AC2"])
            spec["fixed_in"] = [fx.hash_a]            # a commit is its own ancestor
            res = fp.evaluate([facts], [spec], fx.repo)
            by_build = {r["build"]: r for r in res}
            a = by_build[f"2.0.0-beta.1+{fx.hash_a}"]
            self.assertEqual(a["verdict"], "FAIL", a["fact"])
            self.assertIn("3 x 503", a["fact"])
            b = by_build["2.0.0-beta.2+0000000"]
            self.assertEqual(b["verdict"], "INSUFFICIENT", b["fact"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
