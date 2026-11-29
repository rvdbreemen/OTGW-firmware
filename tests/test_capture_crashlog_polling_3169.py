#!/usr/bin/env python3
"""TASK-3169 (mitigation for TASK-3168): the capture tool reads the crash log and /reboot_log.txt only at the start, when the device
bootcount changed and at the stop, not on every 30 s poll.

Why: gruijter's beta.474 task watchdog hit GET /api/v2/device/crashlog (a flash read on async_tcp) while the tool polled it and
/reboot_log.txt every 30 s (2 x 2,880 flash reads in 24 h). The poll now reads device/info (RAM on the device) and the two flash routes
only when bootcount moved.

Runs the REAL CrashlogCapture of scripts/otgw_capture.py against a small HTTP server that counts the requests per route; the poll
interval is shortened by the fake capture object (its wait() returns at once). OTGW_CAPTURE_PY points at an older copy (git show
<rev>:scripts/otgw_capture.py) for the red run: the old class reads both routes on every poll.

Run: python tests/test_capture_crashlog_polling_3169.py
"""
import http.server
import importlib.util
import os
import sys
import threading
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = Path(os.environ.get("OTGW_CAPTURE_PY", REPO / "scripts" / "otgw_capture.py"))


def load_tool():
    spec = importlib.util.spec_from_file_location("otgw_capture_under_test", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["otgw_capture_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


class FakeDevice:
    """GET counts per path; bootcount is whatever the test sets. device/info answers like the firmware: {"device": {..., "bootcount": N}}."""

    def __init__(self):
        self.counts = {}
        self.bootcount = 136
        self.info_ok = True
        dev = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                dev.counts[self.path] = dev.counts.get(self.path, 0) + 1
                if self.path == "/api/v2/device/info":
                    if not dev.info_ok:
                        self.send_response(503); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")
                        return
                    body = ('{"device":{"fwversion":"2.0.0-test","bootcount":%d}}' % dev.bootcount).encode()
                elif self.path == "/api/v2/device/crashlog":
                    body = b'{"crashlog":{"available":true,"summary":"reboot %d","details":"x"}}' % dev.bootcount
                elif self.path == "/reboot_log.txt":
                    body = b"2026-11-28 20:49:36 - reboot cause: Task watchdog (6) \r\n"
                else:
                    self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class FakeStore:
    def __init__(self):
        self.lines = []

    def write(self, name, text):
        self.lines.append(text)


class FakeCap:
    """Stops after `polls` polls; wait() does not sleep. on_poll(n) runs before poll n (to change the fake device)."""

    def __init__(self, polls, on_poll=None):
        self.store = FakeStore()
        self.polls = polls
        self.n = 0
        self.on_poll = on_poll
        self.summaries = []

    def stopping(self):
        return self.n >= self.polls

    def wait(self, seconds):
        self.n += 1
        if self.on_poll and self.n < self.polls:
            self.on_poll(self.n + 1)

    def summary(self, text):
        self.summaries.append(text)


class CrashlogPolling(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()

    def run_capture(self, polls, on_poll=None, always=False, info_url="default", dev=None):
        dev = dev or FakeDevice()
        self.addCleanup(dev.close)
        cap = FakeCap(polls, (lambda n: on_poll(dev, n)) if on_poll else None)
        kwargs = {}
        if info_url == "default":
            kwargs["info_url"] = dev.url("/api/v2/device/info")
        if always:
            kwargs["always"] = True
        try:
            c = self.tool.CrashlogCapture(cap, dev.url("/api/v2/device/crashlog"), dev.url("/reboot_log.txt"), 30, **kwargs)
        except TypeError as exc:
            self.fail("CrashlogCapture does not take info_url/always (the old tool, TASK-3169 not in): %s" % exc)
        c.run()
        return dev, cap, c

    def test_a_quiet_run_reads_the_flash_routes_at_the_start_and_the_stop_only(self):
        dev, cap, _ = self.run_capture(20)    # 20 polls of 30 s = 10 minutes
        self.assertEqual(dev.counts.get("/api/v2/device/crashlog"), 2, dev.counts)
        self.assertEqual(dev.counts.get("/reboot_log.txt"), 2, dev.counts)
        self.assertEqual(dev.counts.get("/api/v2/device/info"), 20, dev.counts)

    def test_a_bootcount_change_reads_the_crash_log_once_more(self):
        def bump(dev, n):
            if n == 8:
                dev.bootcount = 137
        dev, cap, _ = self.run_capture(20, on_poll=bump)
        self.assertEqual(dev.counts.get("/api/v2/device/crashlog"), 3, dev.counts)   # start + the restart + stop
        self.assertEqual(dev.counts.get("/reboot_log.txt"), 3, dev.counts)
        text = "".join(cap.store.lines)
        self.assertIn("bootcount 136 -> 137", text)
        self.assertIn("reboot 137", text)                       # the new crash record reached crashlog.log

    def test_an_unreadable_device_info_reads_nothing_until_it_answers_with_a_new_bootcount(self):
        def flap(dev, n):
            dev.info_ok = n not in (5, 6, 7)
            if n == 7:
                dev.bootcount = 138                                # restarted while info was unreachable
        dev, cap, _ = self.run_capture(12, on_poll=flap)
        self.assertEqual(dev.counts.get("/api/v2/device/crashlog"), 3, dev.counts)   # start + after the restart + stop

    def test_the_old_behaviour_is_one_flag_away(self):
        dev, cap, _ = self.run_capture(20, always=True)
        self.assertEqual(dev.counts.get("/api/v2/device/crashlog"), 20, dev.counts)
        self.assertEqual(dev.counts.get("/reboot_log.txt"), 20, dev.counts)
        self.assertNotIn("/api/v2/device/info", dev.counts)

    def test_the_tool_default_is_the_new_behaviour(self):
        text = TOOL.read_text(encoding="utf-8")
        self.assertIn('"--crashlog-always"', text)
        self.assertIn("always=args.crashlog_always", text)


if __name__ == "__main__":
    unittest.main()
