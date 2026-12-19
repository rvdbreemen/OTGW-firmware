#!/usr/bin/env python3
"""TASK-3268: tests for .claude/skills/dl-remote-telemetry/scripts/dl_telemetry.py.

Pure parts (id check, window parsing, path layout, path escape) run everywhere. The end-to-end tests run the real
script against a local mock of the PocketBase REST API that serves synthetic mix records made with the dashboard's own
test fixtures (OTGW-dashboard/tests/fixtures.py); they are skipped when that checkout or matplotlib is missing.
Nothing here is real telemetry. Run: python tests/test_dl_remote_telemetry.py
"""
import base64, json, os, struct, sys, tempfile, threading, unittest, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / ".claude" / "skills" / "dl-remote-telemetry" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import dl_telemetry as dl  # noqa: E402

DASH = Path(os.environ.get("OTGW_DASHBOARD_APP", REPO.parent / "OTGW-dashboard" / "app"))
UID = "abcdef2345"
NOW = 1_796_385_600_000  # 2026-12-04T12:00Z, fixed "now" so the run folder name is stable


class NoHostInTheRepo(unittest.TestCase):
    """dev is public: the script must not carry a real host. URLs come from --dash-url/--pb-url or OTGW_DASH_URL/OTGW_PB_URL."""

    def test_the_script_file_holds_no_host_name_or_address(self):
        import re
        text = (SCRIPTS / "dl_telemetry.py").read_text(encoding="utf-8")
        self.assertNotRegex(text, r"terradisk|\.local|https?://\d", "a host or address is written in dl_telemetry.py")
        self.assertFalse(re.search(r"DEFAULT_(DASH|PB)_URL\s*=\s*[\"']http", text), "a default URL is a literal again")

    def test_without_an_url_the_run_refuses_with_a_clear_message_and_writes_nothing(self):
        env = {k: os.environ.pop(k) for k in ("OTGW_DASH_URL", "OTGW_PB_URL") if k in os.environ}
        try:
            with tempfile.TemporaryDirectory() as fd:
                import io, contextlib
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    rc = dl.main([UID, "15m", "--source", "dashboard", "--field-data", fd], now_ms=NOW)
                self.assertEqual(rc, 2)
                self.assertIn("OTGW_DASH_URL", err.getvalue())
                self.assertEqual(os.listdir(fd), [], "nothing is written when the URL is missing")
        finally:
            os.environ.update(env)

    def test_the_pb_url_is_only_needed_for_tier_b(self):
        import io, contextlib
        env = {k: os.environ.pop(k) for k in ("OTGW_DASH_URL", "OTGW_PB_URL") if k in os.environ}
        try:
            with tempfile.TemporaryDirectory() as fd, tempfile.TemporaryDirectory() as td:
                tok = os.path.join(td, "t.tok")
                with open(tok, "w") as f:
                    f.write("t")
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    rc = dl.main([UID, "15m", "--source", "pb", "--token-file", tok, "--dash-url", "http://127.0.0.1:9", "--field-data", fd], now_ms=NOW)
                self.assertEqual(rc, 2)
                self.assertIn("OTGW_PB_URL", err.getvalue())
                self.assertEqual(os.listdir(fd), [])
        finally:
            os.environ.update(env)


class Pure(unittest.TestCase):
    def test_id_accepts_new_and_legacy(self):
        self.assertEqual(dl.validate_id(UID), UID)
        self.assertEqual(dl.validate_id("otgw-0123456789ab"), "otgw-0123456789ab")

    def test_id_refuses_bad(self):
        for bad in ("", "ABCDEF2345", "abcdef234", "abcdef23456", "abcdef234!", "abcdef1890", "../etc/passwd", "otgw-0123456789AB", "otgw-123", None, "abcdef2345\n"):
            with self.assertRaises(dl.Refuse, msg=repr(bad)):
                dl.validate_id(bad)

    def test_window_relative(self):
        self.assertEqual(dl.parse_window(None, None, None, NOW)[:2], (NOW - 86400000, NOW))
        self.assertEqual(dl.parse_window("6h", None, None, NOW)[:2], (NOW - 6 * 3600000, NOW))
        self.assertEqual(dl.parse_window("15m", None, None, NOW)[2], "15m")
        self.assertEqual(dl.parse_window("7d", None, None, NOW)[0], NOW - 7 * 86400000)

    def test_window_refuses(self):
        for w in ("0h", "9d", "24", "h", "1w", "-3h"):
            with self.assertRaises(dl.Refuse, msg=w):
                dl.parse_window(w, None, None, NOW)

    def test_window_explicit_utc(self):
        a, b, label = dl.parse_window(None, "2026-12-04T10:00", "2026-12-04T11:30Z", NOW)
        self.assertEqual(b - a, 90 * 60000)
        self.assertTrue(label.startswith("from-20261204T1000Z_to-"))
        with self.assertRaises(dl.Refuse):
            dl.parse_window(None, "2026-12-04T10:00+02:00", "2026-12-04T11:00", NOW)   # offsets refused, UTC only
        with self.assertRaises(dl.Refuse):
            dl.parse_window(None, "2026-12-04T10:00", None, NOW)                       # one end only
        with self.assertRaises(dl.Refuse):
            dl.parse_window(None, "2026-12-04T11:00", "2026-12-04T10:00", NOW)         # reversed
        with self.assertRaises(dl.Refuse):
            dl.parse_window(None, "2026-12-01T00:00", "2026-12-10T00:00", NOW)         # > 8 days

    def test_hold_carries_state_but_not_forever(self):
        self.assertEqual(dl.hold([1, None, None, 0, None], 60, 120), [1, 1, 1, 0, 0])
        self.assertEqual(dl.hold([1, None, None, None], 60, 120), [1, 1, 1, None])
        self.assertEqual(dl.hold([None, None, 1], 60, 120), [None, None, 1])

    def test_step(self):
        self.assertEqual(dl.auto_step(0, 15 * 60000), 5)
        self.assertLessEqual(86400 / dl.auto_step(0, 86400000), 1000)
        self.assertEqual(dl.auto_step(0, 86400000) % 5, 0)

    def test_run_dir_layout_and_escape(self):
        with tempfile.TemporaryDirectory() as td:
            p = dl.run_dir(td, UID, NOW, "24h")
            rel = os.path.relpath(p, os.path.realpath(td)).replace(os.sep, "/")
            self.assertRegex(rel, r"^remote-telemetry/abcdef2345/\d{4}-\d\d-\d\d_\d{4}_24h$")
            with self.assertRaises(dl.Refuse):
                dl.run_dir(td, UID, NOW, "../../x")
            with self.assertRaises(dl.Refuse):
                dl.run_dir(td, "../x", NOW, "24h")
            with self.assertRaises(dl.Refuse):
                dl.safe_join(p, "..", "..", "escape.txt")

    def test_write_new_never_overwrites(self):
        with tempfile.TemporaryDirectory() as td:
            f = os.path.join(td, "a", "x.txt")
            dl.write_new(f, "one")
            with self.assertRaises(FileExistsError):
                dl.write_new(f, "two")
            self.assertEqual(Path(f).read_text(), "one")

    def test_token_file_inside_repo_refused(self):
        class A:  # minimal args
            token_file = str(REPO / "README.md")
            field_data = tempfile.gettempdir()
        with self.assertRaises(dl.Refuse):
            dl.read_token(A())

    def test_cli_refuses_bad_id_without_touching_disk(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(dl.main(["NOTANID", "--field-data", td], now_ms=NOW), 2)
            self.assertEqual(os.listdir(td), [])


def _fixtures():
    sys.path.insert(0, str(DASH.parent / "tests"))
    import fixtures as fx
    return fx


class Mock(BaseHTTPRequestHandler):
    records = []
    token = "secret-test-token"
    seen_methods = []

    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        Mock.seen_methods.append("GET")
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path.startswith("/api/units/"):
            return self._send(404, {"error": "not_found"})
        if self.headers.get("Authorization") != Mock.token:
            return self._send(200, {"items": [], "totalItems": 0})   # what PocketBase gives an anonymous caller
        if u.path == "/api/collections/devices/records":
            return self._send(200, {"items": [{"id": "devrec1"}]} if UID in q["filter"][0] else {"items": []})
        if u.path == "/api/collections/batches/records":
            page, per = int(q["page"][0]), int(q["perPage"][0])
            return self._send(200, {"items": Mock.records[(page - 1) * per: page * per]})
        self._send(404, {})

    def do_POST(self):
        Mock.seen_methods.append("POST")
        self._send(405, {})


@unittest.skipUnless((DASH / "dashboard" / "decode.py").is_file(), "OTGW-dashboard checkout not found")
class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import matplotlib  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("matplotlib missing")
        fx = _fixtures()
        t_start = NOW - 15 * 60000
        recs = []
        for i in range(15):
            t0 = t_start + i * 60000
            fmt, pay = fx.mix(t0, frames=fx.heating_minute(t0, flame=1 if 3 <= i < 9 else 0, room=19.0 + i * 0.05, flow=40 + i, mod=30 + i),
                              ticks=[(t0 + 1000, fx.tick_text(19.0 + i * 0.05, 45.0, 42.0, 0, 1 if 3 <= i < 9 else 0, 40 + i, 32.0))])
            recs.append({"seq": 100 + i + (1 if i >= 10 else 0), "t0": t0, "fmt": fmt, "payload": pay, "build_id": "abc123"})   # one seq gap
        Mock.records = recs
        cls.srv = HTTPServer(("127.0.0.1", 0), Mock)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def run_cli(self, td, uid=UID, extra=()):
        tf = os.path.join(td, "outside", "token")
        os.makedirs(os.path.dirname(tf), exist_ok=True)
        open(tf, "w").write(Mock.token + "\n")
        fd = os.path.join(td, "field")
        os.makedirs(fd, exist_ok=True)
        # the token file lives in td/outside, field data in td/field: both outside the repo
        rc = dl.main([uid, "15m", "--source", "pb", "--token-file", tf, "--pb-url", self.url, "--dash-url", self.url,
                      "--dash-app", str(DASH), "--field-data", fd, *extra], now_ms=NOW)
        return rc, fd

    def test_full_pipeline(self):
        with tempfile.TemporaryDirectory() as td:
            rc, fd = self.run_cli(td)
            self.assertEqual(rc, 0)
            run = Path(fd, "remote-telemetry", UID)
            runs = list(run.iterdir())
            self.assertEqual(len(runs), 1)
            r = runs[0]
            for rel in ("raw/batches.jsonl", "raw/SHA256SUMS.txt", "raw/pull.log", "decoded/frames.csv", "decoded/series.csv",
                        "decoded/sat_ticks.log", "decoded/events.log", "decoded/decode_report.json", "charts/01_room_vs_setpoint.png",
                        "charts/02_modulation.png", "charts/03_flow_vs_control_setpoint.png", "summary.md", "run_params.json"):
                self.assertTrue((r / rel).is_file(), rel)
            rep = json.loads((r / "decoded" / "decode_report.json").read_text())
            self.assertEqual(rep["records"], 15)
            self.assertEqual(rep["frames"], 15 * 8)
            self.assertEqual(rep["sat_ticks"], 15)
            self.assertEqual(rep["seq_breaks"], 1)
            self.assertEqual(rep["decode_errors"], 0)
            self.assertGreater((r / "charts" / "01_room_vs_setpoint.png").stat().st_size, 5000)
            self.assertNotIn(Mock.token, (r / "raw" / "pull.log").read_text())
            self.assertNotIn(Mock.token, (r / "summary.md").read_text())
            self.assertNotIn(Mock.token, (r / "run_params.json").read_text())
            self.assertEqual(set(Mock.seen_methods), {"GET"})
            # everything written is below field-data/remote-telemetry
            for p in Path(fd).rglob("*"):
                self.assertTrue(str(p.relative_to(fd)).replace("\\", "/").startswith("remote-telemetry"))
            # series: flame minutes come out of the frames (6 flame minutes in the fixture)
            self.assertIn("flame_minutes: 6.0" + chr(10) + "- flame_starts: 1" + chr(10), (r / "summary.md").read_text())

    def test_second_run_same_minute_refused_not_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(self.run_cli(td)[0], 0)
            tf = os.path.join(td, "outside", "token")
            fd = os.path.join(td, "field")
            rc = dl.main([UID, "15m", "--source", "pb", "--token-file", tf, "--pb-url", self.url, "--dash-url", self.url, "--dash-app", str(DASH), "--field-data", fd], now_ms=NOW)
            self.assertEqual(rc, 2)

    def test_wrong_token_writes_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            tf = os.path.join(td, "outside", "token")
            os.makedirs(os.path.dirname(tf))
            open(tf, "w").write("wrong")
            fd = os.path.join(td, "field")
            os.makedirs(fd)
            rc = dl.main([UID, "15m", "--source", "pb", "--token-file", tf, "--pb-url", self.url, "--dash-url", self.url, "--dash-app", str(DASH), "--field-data", fd], now_ms=NOW)
            self.assertEqual(rc, 2)                       # unit not found for an anonymous-looking caller
            self.assertEqual(os.listdir(fd), [])

    def test_token_inside_field_data_refused(self):
        with tempfile.TemporaryDirectory() as td:
            fd = os.path.join(td, "field")
            os.makedirs(fd)
            tf = os.path.join(fd, "token")
            open(tf, "w").write(Mock.token)
            rc = dl.main([UID, "15m", "--source", "pb", "--token-file", tf, "--pb-url", self.url, "--dash-app", str(DASH), "--field-data", fd], now_ms=NOW)
            self.assertEqual(rc, 2)


class RouteMock(BaseHTTPRequestHandler):
    """A local fake of the dashboard's GET /api/units/<id>/batches route (the real one is in the dashboard repo, lane
    dash-batches). Pages of 6 records, keyset by seq, 429 first when busy_once is set, 403/404 by mode."""
    records, mode, busy_once, calls = [], "ok", False, []
    fail_status, fail_first = 502, 0       # answer fail_status to the first fail_first requests of a run (-1: always)

    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        RouteMock.calls.append((u.path, {k: v[0] for k, v in q.items()}, self.headers.get("Authorization")))
        if not u.path.endswith("/batches"):
            return self._send(404, {"error": "not_found"})
        if RouteMock.mode == "blocked":
            return self._send(403, {"error": "blocked"})
        if RouteMock.mode == "noroute":
            return self._send(404, {"error": "not_found"})
        if RouteMock.fail_first and (RouteMock.fail_first < 0 or len(RouteMock.calls) <= RouteMock.fail_first):
            return self._send(RouteMock.fail_status, {})
        if RouteMock.busy_once:
            RouteMock.busy_once = False
            return self._send(429, {"error": "busy"})
        after = int(q["after"][0]) if "after" in q else -1
        rows = [r for r in RouteMock.records if r["seq"] > after and int(q["from"][0]) <= r["t0"] < int(q["to"][0])]
        page, more = rows[:6], len(rows) > 6
        self._send(200, {"unit": UID, "count": len(page), "truncated": False, "next_after": page[-1]["seq"] if more else None, "items": page})


@unittest.skipUnless((DASH / "dashboard" / "decode.py").is_file(), "OTGW-dashboard checkout not found")
class TierBPrime(unittest.TestCase):
    """--source batches: the raw records through the dashboard's read route, no credential, decoded here."""

    @classmethod
    def setUpClass(cls):
        try:
            import matplotlib  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("matplotlib missing")
        fx = _fixtures()
        t_start = NOW - 15 * 60000
        recs = []
        for i in range(15):
            t0 = t_start + i * 60000
            fmt, pay = fx.mix(t0, frames=fx.heating_minute(t0, flame=1 if 3 <= i < 9 else 0, room=19.0 + i * 0.05, flow=40 + i, mod=30 + i),
                              ticks=[(t0 + 1000, fx.tick_text(19.0 + i * 0.05, 5.5, 42.0, 1 if i % 2 else 0, 1 if 3 <= i < 9 else 0, 40 + i, 32.0))])
            recs.append({"seq": 100 + i, "t0": t0, "fmt": fmt, "payload": pay, "build_id": "abc123"})
        RouteMock.records = recs
        cls.srv = HTTPServer(("127.0.0.1", 0), RouteMock)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        RouteMock.mode, RouteMock.busy_once, RouteMock.calls = "ok", False, []
        RouteMock.fail_status, RouteMock.fail_first = 502, 0
        self._sleep, dl.time.sleep = dl.time.sleep, lambda s: None

    def tearDown(self):
        dl.time.sleep = self._sleep

    def go(self, td, *extra, source="batches", token=None):
        fd = os.path.join(td, "field")
        os.makedirs(fd, exist_ok=True)
        args = [UID, "15m", "--source", source, "--dash-url", self.url, "--dash-app", str(DASH), "--field-data", fd, *extra]
        if token:
            args += ["--token-file", token]
        return dl.main(args, now_ms=NOW), fd

    def run_folder(self, fd):
        return next(Path(fd, "remote-telemetry", UID).iterdir())

    def _bd(self, **kw):
        sl = []
        recs = RouteMock.records
        try:
            out = dl.batches_download(self.url, UID, recs[0]["t0"], recs[-1]["t0"] + 1, lambda m: None,
                                      sleep=sl.append, pause=0, **kw)
        except dl.Refuse as e:
            out = e
        return out, [x for x in sl if x != 3], len([c for c in RouteMock.calls if c[0].endswith("/batches")])

    def test_batches_retries_502_with_backoff_then_succeeds(self):
        RouteMock.fail_status, RouteMock.fail_first = 502, 2
        out, sl, n = self._bd()
        self.assertIsInstance(out, list)
        self.assertEqual(len(out), 15)
        self.assertEqual(sl[:2], [10, 20])
        self.assertEqual(n, 2 + 3)             # two 502, then three pages

    def test_batches_retries_503_and_504_too(self):
        for code in (503, 504):
            RouteMock.calls.clear()
            RouteMock.fail_status, RouteMock.fail_first = code, 1
            out, sl, n = self._bd()
            self.assertIsInstance(out, list, code)
            self.assertEqual(sl[:1], [10])

    def test_batches_502_forever_refuses_after_six_requests_and_names_attempts(self):
        RouteMock.fail_status, RouteMock.fail_first = 502, -1
        out, sl, n = self._bd()
        self.assertIsInstance(out, dl.Refuse)
        self.assertEqual(n, 6)
        self.assertEqual(sl, [10, 20, 40, 60, 60])
        self.assertIn("6 attempts", str(out))
        self.assertIn("502", str(out))

    def test_batches_strict_stops_at_the_first_502(self):
        RouteMock.fail_status, RouteMock.fail_first = 502, -1
        out, sl, n = self._bd(strict=True)
        self.assertIsInstance(out, dl.Refuse)
        self.assertEqual((n, sl), (1, []))

    def test_batches_timeout_is_retried_like_a_502(self):
        real, n = dl.http_get, [0]

        def flaky(url, token=None, timeout=60):
            n[0] += 1
            if n[0] == 1:
                raise dl.Unreachable("cannot reach x: timed out")
            return real(url, token, timeout)
        dl.http_get = flaky
        try:
            out, sl, _ = self._bd()
        finally:
            dl.http_get = real
        self.assertIsInstance(out, list)
        self.assertEqual(sl[:1], [10])

    def test_batches_404_is_not_retried(self):
        RouteMock.mode = "noroute"
        out, sl, n = self._bd()
        self.assertIsNone(out)
        self.assertEqual((n, sl), (1, []))

    def test_pulls_every_page_without_a_credential_and_decodes_everything(self):
        with tempfile.TemporaryDirectory() as td:
            rc, fd = self.go(td)
            self.assertEqual(rc, 0)
            r = self.run_folder(fd)
            rep = json.loads((r / "decoded" / "decode_report.json").read_text())
            self.assertEqual((rep["records"], rep["frames"], rep["sat_ticks"], rep["decode_errors"]), (15, 15 * 8, 15, 0))
            self.assertEqual(sum(1 for c in RouteMock.calls if c[0].endswith("/batches")), 3)        # 6 + 6 + 3 records, three pages
            self.assertTrue(all(c[2] is None for c in RouteMock.calls), "no Authorization header may be sent to the route")
            self.assertEqual(len((r / "raw" / "batches.jsonl").read_text().splitlines()), 15)

    def test_sat_behaviour_section_comes_from_the_ticks_and_says_what_is_missing(self):
        with tempfile.TemporaryDirectory() as td:
            rc, fd = self.go(td)
            text = (self.run_folder(fd) / "decoded" / "sat_behaviour.md").read_text()
            self.assertIn("SAT ticks: 15", text)
            self.assertIn("pid (SAT requested setpoint) range", text)
            self.assertIn("cs range: [42.0, 42.0]", text)
            self.assertIn("not available: debug text is not decoded", text)                           # no --image given

    def test_a_busy_answer_is_retried_and_a_blocked_unit_writes_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            RouteMock.busy_once = True
            self.assertEqual(self.go(td)[0], 0)
        with tempfile.TemporaryDirectory() as td:
            RouteMock.mode = "blocked"
            import io, contextlib
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc, fd = self.go(td)
            self.assertEqual(rc, 2)
            self.assertIn("blocked", err.getvalue())                  # refused as blocked, not as a generic HTTP error
            self.assertEqual(os.listdir(fd), [])

    def test_a_dashboard_without_the_route_is_refused_for_batches_and_falls_back_for_auto(self):
        RouteMock.mode = "noroute"
        with tempfile.TemporaryDirectory() as td:
            rc, fd = self.go(td)
            self.assertEqual(rc, 2)
            self.assertEqual(os.listdir(fd), [])
        with tempfile.TemporaryDirectory() as td:
            rc, fd = self.go(td, source="auto")                      # falls back to the series, which this fake does not serve: refused, nothing written
            self.assertEqual(rc, 2)
            self.assertTrue(any(c[0].endswith("/series") for c in RouteMock.calls), "auto must have tried the dashboard series after the 404")

    def test_the_report_names_the_real_span_and_counts_seq_breaks_not_a_naive_gap(self):
        with tempfile.TemporaryDirectory() as td:
            rc, fd = self.go(td)
            rep = json.loads((self.run_folder(fd) / "decoded" / "decode_report.json").read_text())
        self.assertIn("first_t0", rep); self.assertIn("last_t0", rep); self.assertIn("span_hours", rep)
        self.assertIn("seq_breaks", rep)
        self.assertNotIn("seq_gaps_missing_records", rep)          # the composite seq makes max-min meaningless
        self.assertEqual(dl.seq_breaks([5, 6, 7, 9000000000, 9000000001]), 1)
        self.assertEqual(dl.seq_breaks([5]), 0)

    def test_strict_mode_stops_on_the_first_busy_answer_and_the_limit_is_500(self):
        with tempfile.TemporaryDirectory() as td:
            RouteMock.busy_once = True
            import io, contextlib
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc, fd = self.go(td, "--strict")
            self.assertEqual(rc, 2)
            self.assertIn("429", err.getvalue())
            self.assertEqual(os.listdir(fd), [])
        c = [c for c in RouteMock.calls if c[0].endswith("/batches")][0][1]
        self.assertEqual(c["limit"], "500")

    def test_the_window_sent_to_the_route_stays_inside_eight_days(self):
        with tempfile.TemporaryDirectory() as td:
            fd = os.path.join(td, "f")
            os.makedirs(fd)
            dl.main([UID, "8d", "--source", "batches", "--dash-url", self.url, "--dash-app", str(DASH), "--field-data", fd], now_ms=NOW)
        c = [c for c in RouteMock.calls if c[0].endswith("/batches")][0][1]
        self.assertLessEqual(int(c["to"]) - int(c["from"]), 8 * 86400000)


class SatTuneScan(unittest.TestCase):
    """The text sections, on synthetic debug text (no firmware image needed)."""

    TUNE = ("12:00:01 SATTUNEH hour=484000 mean=1.25 ticks=118 counted=1 reason=ok wmean=- wticks=0 fmean=1.25 fticks=118\\r\\n"
            "13:00:01 SATTUNEH hour=484001 mean=- ticks=40 counted=0 reason=short wmean=- wticks=0 fmean=- fticks=0\\r\\n"
            "13:00:02 SATTUNEH hour=484001 mean=- ticks=40 counted=0 reason=short wmean=- wticks=0 fmean=- fticks=0\\r\\n")

    def test_tune_lines_are_parsed_and_a_repeated_hour_counts_once(self):
        rows, lines = dl.tune_section(self.TUNE)
        self.assertEqual([r[0] for r in rows], ["484000", "484001"])
        self.assertEqual(rows[0][4], "ok")
        self.assertIn("2 distinct hours", lines[0])

    def test_scan_counts_each_pattern_and_never_returns_the_matched_text(self):
        text = "connect 192.168.1.20 mac aa:bb:cc:dd:ee:ff and 10.0.0.1 ssid=Home host nas.local user=bob clean line 1.2.3"
        c = dl.scan_counts(text)
        self.assertEqual((c["ipv4"], c["mac"], c["ssid_word"], c["hostname_local"], c["mqtt_user_word"]), (2, 1, 1, 1, 1))
        self.assertTrue(all(isinstance(v, int) for v in c.values()))
        self.assertEqual(dl.scan_counts("nothing here, version 2.0.0-beta.537 and 4 octets 1.2.3"), {k: 0 for k in c})

    def test_without_an_image_the_debug_text_is_not_decoded_and_says_why(self):
        text, why = dl.decode_debug([], [], "Europe/Amsterdam")
        self.assertIsNone(text)
        self.assertIn("--image", why)


class DecodeDebugTwoImages(unittest.TestCase):
    """TASK-3349: --image is repeatable, one image per build. A record of the second build must not abort the run, and a
    record must never be decoded with the image of another build (that can succeed and give wrong text)."""

    BASE = 0x3C000000
    DESC = 176   # esp_app_desc_t at the start of the first segment: magic, app_elf_sha256 at byte 144
    T0 = 1_796_385_600_000
    SHA_A, SHA_B, SHA_C, SHA_X = "aa" * 32, "bb" * 32, "cc" * 32, "dd" * 32

    def _image(self, path, body, sha):
        desc = struct.pack("<I", 0xABCD5432).ljust(144, b"\0") + bytes.fromhex(sha)
        seg = desc + body
        # 24-byte header (magic 0xE9, one segment), then load address, length, data: the layout esp_image.EspImage reads.
        path.write_bytes(bytes([0xE9, 1]) + bytes(22) + struct.pack("<II", self.BASE, len(seg)) + seg)

    def _record(self, str_off, fn_off, t0, build_id=None):
        """One real mix record (otrec.pack_mix) with one debug line; offsets are into the image body."""
        sys.path.insert(0, str(REPO / "tools" / "remote-telemetry"))
        import otrec
        b = self.BASE + self.DESC
        dbg = otrec.dbg_encode(t0, [("println", t0 * 1000 + 1000, b + str_off, b + fn_off, 42)])
        rec = {"fmt": 4, "t0": t0, "payload": base64.b64encode(otrec.pack_mix(t0, dbg=dbg)).decode()}
        if build_id:
            rec["build_id"] = build_id
        return rec

    def _decode(self, bodies, records):
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for n, (body, sha) in enumerate(bodies):
                paths.append(Path(d) / f"{n}.bin")
                self._image(paths[-1], body, sha)
            return dl.decode_debug(records, [str(x) for x in paths], "Europe/Amsterdam")

    def test_without_a_build_id_the_next_image_is_tried_and_an_unknown_record_is_counted_not_fatal(self):
        # image A ends 12 bytes into its body; build B's strings sit past that, where read_cstr raises KeyError on A
        a, b = b"A-fn\0line A\0", bytes(16) + b"B-fn\0line B\0"
        text, why = self._decode([(a, self.SHA_A), (b, self.SHA_B)],
                                 [self._record(5, 0, self.T0),
                                  self._record(21, 16, self.T0 + 60_000),
                                  self._record(500, 480, self.T0 + 120_000)])
        self.assertIn("line A", text)
        self.assertIn("line B", text)
        self.assertIn("decoded from 2 records, 1 records not decodable", why)

    def test_the_build_id_of_the_record_picks_the_image_even_when_an_earlier_image_decodes_it_wrongly(self):
        # A and C have a valid string at the same addresses; trying A first would decode the record of C without an error
        a, c = b"A-fn\0line A\0", b"C-fn\0line C\0"
        text, why = self._decode([(a, self.SHA_A), (c, self.SHA_C)],
                                 [self._record(5, 0, self.T0, self.SHA_C), self._record(5, 0, self.T0 + 60_000, self.SHA_A)])
        self.assertIn("line C", text)
        self.assertIn("line A", text)
        self.assertEqual(text.count("line A"), 1)
        self.assertIn("decoded from 2 records, 0 records not decodable", why)

    def test_a_record_of_a_build_without_an_image_is_counted_and_not_decoded_with_a_wrong_image(self):
        a, c = b"A-fn\0line A\0", b"C-fn\0line C\0"
        text, why = self._decode([(a, self.SHA_A), (c, self.SHA_C)], [self._record(5, 0, self.T0, self.SHA_X)])
        self.assertEqual(text, "")
        self.assertIn("decoded from 0 records, 1 records not decodable", why)


if __name__ == "__main__":
    unittest.main(verbosity=2)
