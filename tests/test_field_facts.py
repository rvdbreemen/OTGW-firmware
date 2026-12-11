#!/usr/bin/env python3
"""TASK-3387: .claude/skills/dl-remote-telemetry/scripts/field_facts.py on SYNTHETIC run folders (no real telemetry is in the repo).

The fixture is two overlapping pulls of one unit with two builds; every expected number below is counted by hand from how the fixture is
written, not by calling the code under test. Run: python tests/test_field_facts.py
"""
import collections
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / ".claude" / "skills" / "dl-remote-telemetry" / "scripts"))
if os.environ.get("OTGW_FIELD_FACTS_DIR"):      # a stub or an older version of the module, for the red run
    sys.path.insert(0, os.environ["OTGW_FIELD_FACTS_DIR"])
import field_facts as ff  # noqa: E402

UID = "abcdef2345"
T0 = int(dt.datetime(2026, 12, 9, tzinfo=dt.timezone.utc).timestamp()) * 1000
A_ID, B_ID = "aa" * 32, "bb" * 32
SOURCE = """static const char kRouteHealth[]   PROGMEM = "health";
static const char kRouteSettings[] PROGMEM = "settings";
static const char kRouteOtdirect[] PROGMEM = "otdirect";
static const char kRouteSat[]      PROGMEM = "sat";
static const ApiRoute kV2Routes[] PROGMEM = {
  { kRouteHealth,     handleHealth },
  { kRouteSettings,   handleSettings },
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
  { kRouteOtdirect,   handleOTDirect },
#endif
  { kRouteSat,        handleSAT },   // comment
  { nullptr,          nullptr }  // sentinel
};
"""


def iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{ms % 1000:03d}Z"


def ev(ms, kind, data):
    return f"{iso(ms)} {kind} {data!r}"


def health(k):
    return ev(T0 + k * 60000 + 30000, "health", {"free_heap": 27120, "max_block": 7668 if k < 120 else 9000, "min_free_heap": 2224, "rssi": -32, "uptime_s": 1})


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], capture_output=True, text=True, check=True).stdout.strip()


class Fixture:
    """Builds the unit folder; self.hash_a is a real commit of a temp repo whose restAPI.ino holds SOURCE, build B names a commit that is not there."""

    def __init__(self, root):
        self.root = Path(root)
        self.repo = self.root / "repo"
        (self.repo / "src" / "OTGW-firmware").mkdir(parents=True)
        git(self.repo, "init", "-q")
        (self.repo / "src" / "OTGW-firmware" / "restAPI.ino").write_text(SOURCE, encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "x")
        self.hash_a = git(self.repo, "rev-parse", "--short=7", "HEAD")
        self.unit = self.root / "remote-telemetry" / UID
        a_lines, b_r1, b_r2 = [], [], []
        for k in range(0, 180):
            if k in (30, 31, 32):           # a 3 minute hole in the health lines
                continue
            (a_lines if k < 60 else b_r1 if k < 120 else b_r2).append(health(k))
        b_both = [health(k) for k in range(100, 120)]       # the overlap of the two pulls: in both runs
        b_r1 = [h for h in b_r1 if h not in b_both]
        # build A (seq 1..60, k < 60)
        a_lines += [
            ev(T0 + 1000, "session", {"epoch_ms": T0, "next_frame_seq": 1, "firmware": f"2.0.0-beta.1+{self.hash_a} (09-12-2026)", "uid": UID}),
            ev(T0 + 10 * 60000 + 40000, "rest", {"route": 3, "method": 1, "status": 503}),
            ev(T0 + 10 * 60000 + 40000, "rest", {"route": 3, "method": 1, "status": 503}),    # identical, same ms: both count
            ev(T0 + 11 * 60000 + 20000, "rest", {"route": 3, "method": 1, "status": 503}),
            ev(T0 + 31 * 60000 + 10000, "rest", {"route": 3, "method": 1, "status": 503}),    # inside the hole: no health line within 90 s
            ev(T0 + 12 * 60000 + 45000, "rest_gets", {"counts": [(0, 5), (3, 20)]}),
            ev(T0 + 2 * 60000, "mqtt_pub", {"topic": "x", "value": "192.168.1.5"}),
            ev(T0 + 3 * 60000, "rest", {"route": 3, "method": 3, "status": 200}),
            # location values: 5 numeric (2 finer than 0.1 degree), 1 not numeric, and two numbers on topics that are no location key
            ev(T0 + 4 * 60000, "mqtt_pub", {"topic": "sat/weather_lat", "value": "52.4000"}),
            ev(T0 + 4 * 60000 + 1000, "mqtt_pub", {"topic": "sat/weather_lon", "value": "4.9000"}),
            ev(T0 + 4 * 60000 + 2000, "mqtt_pub", {"topic": "sat/weather_lat", "value": "52.3702"}),
            ev(T0 + 4 * 60000 + 3000, "setting", {"field": "SATweatherlat", "value": "52.4"}),
            ev(T0 + 4 * 60000 + 4000, "mqtt_in", {"topic": "huis/set/otgw-x/sat/weather_lon", "value": "4.8951"}),
            ev(T0 + 4 * 60000 + 5000, "setting", {"field": "SATweatherlon", "value": "set"}),
            ev(T0 + 4 * 60000 + 6000, "mqtt_pub", {"topic": "sat/room_temp", "value": "21.3702"}),
            ev(T0 + 4 * 60000 + 7000, "mqtt_pub", {"topic": "sat/weather_lat_age", "value": "12.3456"}),    # the hint is in the line, the key does not end in lat or lon
            # never-collected rows: 10 readable setting events (3 plain, 2 set/empty markers, 1 free text, 4 secret-named of which 2 leak),
            # 1 setting line that cannot be read, and one event each of the three kinds that are never written
            ev(T0 + 5 * 60000, "setting", {"field": "SATpidKp", "value": "1.5"}),
            ev(T0 + 5 * 60000 + 1000, "setting", {"field": "OTGWsomeflag", "value": "true"}),
            ev(T0 + 5 * 60000 + 2000, "setting", {"field": "MQTTpasswd", "value": "set"}),
            ev(T0 + 5 * 60000 + 3000, "setting", {"field": "MQTTuser", "value": "empty"}),
            ev(T0 + 5 * 60000 + 4000, "setting", {"field": "NTPhostname", "value": "empty"}),
            ev(T0 + 5 * 60000 + 5000, "setting", {"field": "Hostname", "value": "myhome"}),
            ev(T0 + 5 * 60000 + 6000, "setting", {"field": "MQTTpass", "value": "hunter2"}),
            ev(T0 + 5 * 60000 + 7000, "setting", {"field": "wifikey", "value": 12}),
            f"{iso(T0 + 5 * 60000 + 8000)} setting {{'field': ",
            ev(T0 + 5 * 60000 + 9000, "telnet_key", {"key": 65}),
            ev(T0 + 5 * 60000 + 10000, "bridge_in", {"refused": 0, "text": "hello"}),
            ev(T0 + 5 * 60000 + 11000, "date", {"kind": 1}),
        ]
        # build B (seq 61..180, k >= 60)
        t_b = T0 + 60 * 60000
        b_only_r1 = [
            ev(t_b + 1000, "session", {"epoch_ms": t_b, "next_frame_seq": 1, "firmware": "2.0.0-beta.2+0000000 (09-12-2026)", "uid": UID}),
            ev(t_b + 1 * 60000 + 45000, "rest_gets", {"counts": [(3, 7)]}),
            ev(T0 + 70 * 60000, "setting", {"field": "x", "value": "ssid=home"}),
            ev(T0 + 71 * 60000, "mqtt_in", {"topic": "y", "value": "a@b.nl"}),
        ]
        shared = [ev(T0 + 110 * 60000 + 40000, "rest", {"route": 3, "method": 1, "status": 503})]    # in the overlap: in both pulls
        b_r2_only = [ev(T0 + 130 * 60000 + 40000, "rest", {"route": 3, "method": 1, "status": 503})]
        self.a_lines, self.b_lines_union = a_lines, set(b_r1 + b_only_r1 + b_both + shared + b_r2 + b_r2_only)
        self.write_run("2026-12-09_0100_r1", range(1, 121), a_lines + b_r1 + b_only_r1 + b_both + shared,
                       {"sat_ticks.log": [f"{iso(T0 + 5 * 60000)} SATTICK room=20.0", f"{iso(T0 + 6 * 60000)} SATTICK room=20.1"],
                        "frames.csv": ["t_utc,t_ms,src,id,name,value,raw,kind", f"{iso(T0 + 5 * 60000)},1,R,0,x,1,0x0,READ-DATA", f"{iso(T0 + 6 * 60000)},2,R,0,x,1,0x0,READ-DATA"],
                        "series.csv": [f"{iso(t_b + 5 * 60000)},0,1"]})
        self.write_run("2026-12-09_0300_r2", range(100, 181), b_both + shared + b_r2 + b_r2_only, {})

    def write_run(self, name, seqs, event_lines, extra):
        run = self.unit / name
        (run / "raw").mkdir(parents=True)
        (run / "decoded").mkdir()
        with open(run / "raw" / "batches.jsonl", "w", encoding="utf-8") as fh:
            for seq in seqs:
                fh.write(json.dumps({"seq": seq, "t0": T0 + (seq - 1) * 60000, "fmt": 5, "payload": "", "build_id": A_ID if seq <= 60 else B_ID}) + "\n")
        (run / "decoded" / "events.log").write_text("\n".join(event_lines) + "\n", encoding="utf-8")
        for fname, lines in extra.items():
            (run / "decoded" / fname).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def facts(self):
        return ff.build_facts(UID, ff.run_folders(self.unit), self.repo)


class RouteTable(unittest.TestCase):
    def test_the_index_is_the_position_with_the_direct_ot_row_kept_or_dropped(self):
        self.assertEqual(ff.parse_route_table(SOURCE, True), ["health", "settings", "otdirect", "sat"])
        self.assertEqual(ff.parse_route_table(SOURCE, False), ["health", "settings", "sat"])
        self.assertIsNone(ff.parse_route_table("int main() {}", True))

    def test_the_names_come_from_the_build_at_its_githash_and_unknown_when_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = Fixture(tmp)
            self.assertEqual(ff.route_names(fx.repo, fx.hash_a), ["health", "settings", "otdirect", "sat"])
            self.assertIsNone(ff.route_names(fx.repo, "0000000"))
            self.assertIsNone(ff.route_names(fx.repo, None))


class Facts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.fx = Fixture(cls.tmp.name)
        cls.f = cls.fx.facts()
        cls.a, cls.b = cls.f["builds"]["aaaaaaaa"], cls.f["builds"]["bbbbbbbb"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_records_merge_by_seq_and_builds_get_their_names(self):
        self.assertEqual(self.f["schema_version"], 1)
        self.assertEqual(self.f["records"], 180)               # 120 + 81 records, seq 100..120 in both pulls
        self.assertEqual((self.a["records"], self.b["records"]), (60, 120))
        self.assertEqual(self.a["name"], f"2.0.0-beta.1+{self.fx.hash_a}")
        self.assertEqual(self.b["name"], "2.0.0-beta.2+0000000")
        self.assertEqual(self.f["unit"], UID[:4])

    def test_health_counts_histogram_and_time_in_buckets(self):
        ha, hb = self.a["health"], self.b["health"]
        self.assertEqual((ha["n"], ha["min_block"], ha["max_block"]), (57, 7668, 7668))      # 60 minus the 3 in the hole
        self.assertEqual(ha["hist"], {"7": 57})
        self.assertEqual((hb["n"], hb["min_block"], hb["max_block"]), (120, 7668, 9000))      # the 20 lines of the overlap count once
        self.assertEqual(hb["hist"], {"7": 60, "8": 60})
        self.assertEqual((ha["below_8192_n"], hb["below_8192_n"]), (57, 60))
        # time at a value: 60 s per line, a hole counts at most 120 s (k=29 is followed by k=33, 240 s apart)
        self.assertEqual(sum(ha["day_bucket_s"]["2026-12-09"].values()), 56 * 60 + 120)
        self.assertEqual(round(ha["below_8192_h"], 2), round((56 * 60 + 120) / 3600, 2))

    def test_rest_503_counts_pair_with_the_block_around_them_and_identical_lines_inside_one_run_both_count(self):
        r = self.a["rest_by_route"]["3"]
        self.assertEqual(r["c503"], 4)
        self.assertEqual(r["c503_pairs"], {"7-7": 3})
        self.assertEqual(r["c503_unbracketed"], 1)             # inside the 3 minute hole
        self.assertEqual(r["status"], {"200": 1, "503": 4})
        self.assertEqual((r["get200"], r["get200_pairs"]), (20, {"7-7": 20}))
        self.assertEqual(self.a["rest_by_route"]["0"]["get200"], 5)
        rb = self.b["rest_by_route"]["3"]
        self.assertEqual(rb["c503"], 2)                        # the line in both pulls counts once, the one in the second pull alone once
        self.assertEqual(rb["c503_pairs"], {"7-7": 1, "8-8": 1})
        self.assertEqual((rb["get200"], rb["get200_pairs"]), (7, {"7-7": 7}))

    def test_route_names_per_build_and_unknown_without_a_table(self):
        self.assertEqual(self.a["route_table"], "decoded")
        self.assertEqual(self.a["route_index_names"], {"0": "health", "3": "sat"})
        self.assertEqual(self.b["route_index_names"], {"3": "unknown"})
        self.assertEqual(self.a["rest_by_name"]["sat"], {"c503": 4, "get200": 20})
        self.assertEqual(self.a["rest_by_name"]["health"], {"c503": 0, "get200": 5})
        self.assertEqual(self.b["route_table"], "unknown")
        self.assertEqual(self.b["rest_by_name"]["unknown"], {"c503": 2, "get200": 7})

    def test_privacy_counts_per_build_without_the_matched_text(self):
        pa, pb = self.a["privacy"], self.b["privacy"]
        self.assertEqual(pa["hits"], {"ipv4": 1})
        self.assertEqual(pb["hits"], {"email": 1, "ssid_word": 1})
        self.assertEqual(pa["scanned"]["events"], len(self.fx.a_lines))
        self.assertEqual(pb["scanned"]["events"], len(self.fx.b_lines_union))
        self.assertEqual((pa["scanned"]["sat_ticks"], pa["scanned"]["frames"], pb["scanned"]["series"]), (2, 2, 1))
        text = json.dumps(self.f) + ff.render_md(self.f)
        self.assertNotIn("192.168.1.5", text)
        self.assertNotIn("a@b.nl", text)

    def test_location_values_are_counted_by_precision_and_never_kept(self):
        self.assertEqual(self.a["location"], {"finer": 2, "not_numeric": 1, "values": 5})
        self.assertEqual(self.b.get("location", {}), {})
        text = json.dumps(self.f) + ff.render_md(self.f)
        for value in ("52.3702", "4.8951", "52.4000", "21.3702", "12.3456"):
            self.assertNotIn(value, text)

    def test_never_collected_rows_are_counted_without_keeping_a_value(self):
        self.assertEqual(self.a["never_collected"], {
            "kind_bridge_in": 1, "kind_date": 1, "kind_telnet_key": 1, "secret_leak": 2, "secret_named": 4, "setting_events": 10,
            "setting_marker": 2, "setting_other": 1, "setting_plain": 3, "setting_unparsed": 1})
        self.assertEqual(self.b["never_collected"], {"setting_events": 1, "setting_other": 1})
        text = json.dumps(self.f) + ff.render_md(self.f)
        for value in ("hunter2", "myhome", "hello"):
            self.assertNotIn(value, text)

    def test_the_output_never_holds_the_whole_telemetry_id(self):
        self.assertNotIn(UID, json.dumps(self.f))
        self.assertNotIn(UID, ff.render_md(self.f))


class FactsMarkdown(unittest.TestCase):
    def test_facts_md_holds_exactly_the_numbers_of_facts_json_and_the_cli_writes_both(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = Fixture(tmp)
            out = Path(tmp) / "out"
            self.assertEqual(ff.main(["--unit", UID, "--field-data", tmp, "--repo", str(fx.repo), "--out", str(out)]), 0)
            facts = json.loads((out / "facts.json").read_text(encoding="utf-8"))
            self.assertEqual(ff.parse_md((out / "facts.md").read_text(encoding="utf-8")), ff.flatten(facts))
            self.assertEqual(facts["builds"]["aaaaaaaa"]["health"]["n"], 57)
            self.assertEqual(ff.main(["--unit", "zzzzzzzzzz", "--field-data", tmp, "--out", str(out)]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
