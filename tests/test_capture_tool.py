#!/usr/bin/env python3
"""
TASK-1475 / ADR-202: the Python capture tool scripts/otgw_capture.py.

Every case runs the real tool as a subprocess against in-test fakes: a telnet
listener with a toggle banner that flips states on key presses, an HTTP server
(/api/v2/health, /api/v2/device/info) and, for the MQTT case, a minimal MQTT
3.1.1 broker. The tool is stopped through the <run>/.stop file (or a signal), and
the test reads the merged transcript it leaves behind. Nothing of the tool is
re-implemented here.

Cases ported from tests/test_capture_telnet_worker.py (TASK-1299, which tested
the old bash heredoc worker):
  a  device resets the connection (RST)        -> reconnect, gap line, marker, gaps 1
  b  silent, healthy, constant uptime          -> zero reconnects, probes spaced by the idle period
  c  silent, uptime drops                      -> reconnect 'device rebooted (uptime reset)'
  d  silent, health answers 503                -> no reconnect (device is alive)
  e  silent, health unreachable                -> reconnect 'health probe failed'
  f  stop while the device is down             -> 'Telnet gap still open at stop'
  g  SIGTERM while the device is down          -> totals written once, transcript built (POSIX only)
  h  watchdog gap starts at the last successful probe, not the last telnet byte
New:
  i  TASK-1396: q/D wait for 'Setup finished!' (uptime 0 until then)
  j  TASK-1396: device/info probe body keeps hd_min_free_heap / hd_min_max_block
  k  TASK-1453: no broker -> MQTT skipped line, telnet still captured, no prompt with stdin redirected
  l  TASK-1453: toggles switched on are restored at stop; simulators never sent
  m  TASK-1453: restore after a mid-capture reconnect without reboot compares states
  n  TASK-1453: device gone at stop -> 'restore failed (device likely gone)', transcript still built, exit 0
  o  MQTT via the vendored paho wheel: messages land as 'topic payload' lines
  p  PowerShell-style arguments (-DeviceHost ...) are accepted
  q  browser child dies with the tool (fake browser process; Windows job object / Linux PDEATHSIG)
  r  TASK-1560: the stored core dump is fetched once at the end (200 kept, 404 / 401 one line, no credentials)
  t  Safari browser capture through a fake safaridriver: hook, poll lines, session closed at stop

Run: python tests/test_capture_tool.py
"""

import contextlib
import io
import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "scripts" / "otgw_capture.py"
IDLE = 2  # seconds of telnet silence before the health probe (the real floor is 15)

INITIAL_TOGGLES = [("1", "OTmsg", "0"), ("2", "REST API", "1"), ("3", "MQTT", "0"), ("8", "SensorSim", "0")]


class FakeDevice:
    """Telnet + HTTP fake. Toggle state lives on the device and survives reconnects."""

    def __init__(self, toggles=INITIAL_TOGGLES, uptime=5, setup_line=False, info_pad=400, mqtt=None):
        self.mqtt = mqtt            # TASK-1988: {setting: value} served on /api/v2/settings; None = 404 as before
        self.uptime = uptime
        self.health = "ok"          # ok | 503
        self.health_times = []
        self.accepts = 0
        self.received = []
        self.conns = []
        self.keys = {k: label for k, label, _ in toggles}
        self.states = {label: s for _, label, s in toggles}
        self.setup_line = setup_line
        self.info_pad = info_pad
        self._lock = threading.Lock()
        self.tsock = socket.socket()
        self.tsock.bind(("127.0.0.1", 0))
        self.tsock.listen(5)
        self.telnet_port = self.tsock.getsockname()[1]
        threading.Thread(target=self._accept_loop, daemon=True).start()
        dev = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send_body(self, code, body):
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/api/v2/health":
                    dev.health_times.append(time.monotonic())
                    if dev.health != "ok":
                        self.send_body(503, b"{}")
                        return
                    m = dev.uptime
                    self.send_body(200, json.dumps({"health": {"status": "UP", "uptime": "0(d)-%02d:%02d(H:m)" % (m // 60, m % 60)}}).encode())
                elif self.path == "/api/v2/device/info":
                    info = {"device": {"hostname": "fake-otgw", "fwversion": "2.0.0-test", "padding": "x" * dev.info_pad,
                                       "hd_min_free_heap": 12345, "hd_min_max_block": 6789}}
                    self.send_body(200, json.dumps(info).encode())
                elif self.path == "/api/v2/settings" and dev.mqtt is not None:
                    self.send_body(200, json.dumps({"settings": {k: {"value": v} for k, v in dev.mqtt.items()}}).encode())
                else:
                    self.send_body(404, b"{}")

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.http_port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def banner(self):
        lines = ["OTGW fake device"]
        for key, label in self.keys.items():
            lines.append(f"  {key}  {label} [{self.states[label]}]")
        lines.append("Press 'h' for command menu")
        return ("\r\n".join(lines) + "\r\n").encode()

    def _accept_loop(self):
        while True:
            try:
                c, _ = self.tsock.accept()
            except OSError:
                return
            self.accepts += 1
            with self._lock:
                self.conns.append(c)
            try:
                c.sendall(self.banner())
            except OSError:
                pass
            threading.Thread(target=self._client, args=(c,), daemon=True).start()

    def _client(self, c):
        while True:
            try:
                data = c.recv(64)
            except OSError:
                return
            if not data:
                return
            for ch in data.decode("ascii", "replace"):
                with self._lock:
                    self.received.append(ch)
                    if ch in self.keys:
                        label = self.keys[ch]
                        self.states[label] = "1" if self.states[label] == "0" else "0"
                try:
                    c.sendall(f"key {ch}\r\n".encode())
                except OSError:
                    return

    def send_all(self, text):
        with self._lock:
            conns = list(self.conns)
        for c in conns:
            try:
                c.sendall(text.encode())
            except OSError:
                pass

    def reset_connections(self):
        with self._lock:
            conns, self.conns = self.conns, []
        for c in conns:
            try:
                c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                # TASK-3020: on Linux a close() while the handler thread blocks in recv() on this socket sends
                # nothing (the in-flight recv keeps it alive), so the tool never saw the reset; shutdown() first
                # wakes that thread and ends the connection on every platform.
                try:
                    c.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                c.close()
            except OSError:
                pass

    def close_telnet(self):
        try:
            self.tsock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.tsock.close()
        self.reset_connections()

    def close_http(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def shutdown(self):
        for f in (self.close_telnet, self.close_http):
            try:
                f()
            except Exception:
                pass


class FakeBroker:
    """Just enough MQTT 3.1.1: CONNACK, SUBACK, one PUBLISH, PINGRESP."""

    def __init__(self, topic="otgw-firmware/value/test", payload=b"42", extra=()):
        self.topic = topic
        self.payload = payload
        self.extra = list(extra)    # TASK-1988: more (topic, payload) PUBLISHes after the first, e.g. other devices
        self.subscribed = []        # the topic filters the client asked for
        self.connects = 0
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(2)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._loop, daemon=True).start()

    @staticmethod
    def _read_packet(c):
        head = c.recv(1)
        if not head:
            return None, b""
        mult, length = 1, 0
        while True:
            b = c.recv(1)[0]
            length += (b & 0x7F) * mult
            if not b & 0x80:
                break
            mult *= 128
        body = b""
        while len(body) < length:
            chunk = c.recv(length - len(body))
            if not chunk:
                break
            body += chunk
        return head[0], body

    def _loop(self):
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._client, args=(c,), daemon=True).start()

    def _client(self, c):
        try:
            while True:
                ptype, body = self._read_packet(c)
                if ptype is None:
                    return
                kind = ptype >> 4
                if kind == 1:
                    self.connects += 1
                    c.sendall(b"\x20\x02\x00\x00")
                elif kind == 8:
                    filters, i = [], 2
                    while i + 2 <= len(body):
                        n = struct.unpack("!H", body[i:i + 2])[0]
                        filters.append(body[i + 2:i + 2 + n].decode())
                        i += 2 + n + 1
                    self.subscribed += filters
                    codes = b"\x00" * max(1, len(filters))
                    c.sendall(bytes([0x90, 2 + len(codes)]) + body[:2] + codes)
                    for topic, payload in [(self.topic, self.payload)] + self.extra:
                        t = topic.encode()
                        var = struct.pack("!H", len(t)) + t + payload
                        c.sendall(bytes([0x30, len(var)]) + var)
                elif kind == 12:
                    c.sendall(b"\xd0\x00")
                elif kind == 14:
                    return
        except OSError:
            return

    def shutdown(self):
        self.sock.close()


def wait_for(pred, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.1)
    return False


def section(transcript_text, title):
    m = re.search(r"={60}\n=== " + re.escape(title) + r"\n={60}\n(.*?)(?=\n={60}\n=== |\Z)", transcript_text, re.S)
    return m.group(1) if m else ""


class ToolCase(unittest.TestCase):
    def start(self, idle=IDLE, extra=(), dev=None, broker=None, wait_text="Debug toggle actions", stdin=subprocess.DEVNULL):
        self.dev = dev or FakeDevice()
        self.addCleanup(self.dev.shutdown)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "out"
        env = dict(os.environ, OTGW_CAPTURE_SETTINGS=str(Path(self.tmp.name) / "settings.json"))
        args = [sys.executable, str(TOOL), "--device", "127.0.0.1", "--telnet-port", str(self.dev.telnet_port),
                "--http-port", str(self.dev.http_port), "--output-root", str(self.out),
                "--telnet-connect-timeout-seconds", "2", "--telnet-reconnect-delay-ms", "250",
                "--telnet-post-disconnect-delay-ms", "250", "--idle-check-floor", "1",
                "--telnet-idle-check-seconds", str(idle), "--skip-browser-capture", "--skip-crashlog-capture",
                "--skip-http-probes",
                # TASK-1964: the device state sweep also GETs /api/v2/health, which these watchdog cases count as
                # probes; the sweep, graph history and diag recording have their own test_capture_device_data.py.
                "--skip-device-state", "--skip-graph-history", "--skip-diag-recording"]
        if broker is not None:
            args += ["--broker", "127.0.0.1", "--broker-port", str(broker.port)]
        else:
            args += ["--broker", ""]
        args += list(extra)
        self.proc = subprocess.Popen(args, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        self.addCleanup(self._kill)
        self.assertTrue(wait_for(lambda: self.run_dir() is not None, 30), "no run folder")  # interpreter start-up under load
        if wait_text:
            self.assertTrue(wait_for(lambda: wait_text in self.text(), 15), "tool never got to '%s':\n%s" % (wait_text, self.text()))

    def _kill(self):
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()

    def run_dir(self):
        dirs = [d for d in self.out.glob("*") if d.is_dir()] if self.out.exists() else []
        return dirs[0] if dirs else None

    def transcript(self):
        found = list(self.run_dir().glob("transcript-*.txt"))
        return found[0].read_text(encoding="utf-8", errors="replace") if found else None

    def text(self):
        """summary.txt while running, the transcript's SUMMARY section afterwards."""
        d = self.run_dir()
        if d is None:
            return ""
        s = d / "summary.txt"
        if s.exists():
            return s.read_text(encoding="utf-8", errors="replace")
        t = self.transcript()
        return section(t, "SUMMARY (summary.txt)") if t else ""

    def telnet_text(self):
        d = self.run_dir()
        log = d / "telnet.log"
        if log.exists():
            return log.read_text(encoding="utf-8", errors="replace")
        return section(self.transcript() or "", "OTGW TELNET DEBUG (telnet.log)")

    def stop(self, timeout=30):
        (self.run_dir() / ".stop").touch()
        try:
            self.rc = self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.fail("tool did not stop after the stop file:\n" + self.text())
        self.output = self.proc.stdout.read().decode(errors="replace")   # what the tool printed
        self.assertIsNotNone(self.transcript(), "no transcript written:" + chr(10) + self.output)
        return self.text()

    # ---- TASK-1299 cases (ported) ----------------------------------------
    def test_a_reset_reconnects_with_gap_and_marker(self):
        self.start(idle=0)
        time.sleep(0.5)
        self.dev.reset_connections()
        self.assertTrue(wait_for(lambda: "Telnet gap:" in self.text(), 15), self.text())
        t = self.stop()
        self.assertIn("Telnet gaps: 1,", t)
        self.assertRegex(t, r"Telnet gap: \S+ -> \S+ \(\d+ s, \d+ failed connect attempts, (read failed|connection closed)\)")
        secs = re.search(r"Telnet gap: \S+ -> \S+ \((\d+) s", t).group(1)
        self.assertIn("reconnected after %s s gap" % secs, self.telnet_text())

    def test_b_quiet_healthy_device_is_not_disconnected(self):
        self.start()
        self.assertTrue(wait_for(lambda: len(self.dev.health_times) >= 4, 15), "no health probes: " + self.text())
        t = self.stop()
        self.assertEqual(self.dev.accepts, 1, t)
        self.assertNotIn("reconnect", t)
        self.assertIn("Telnet gaps: 0, total 0 s", t)
        watchdog = self.dev.health_times[1:]  # the first probe is the setup check at connect
        gaps = [b - a for a, b in zip(watchdog, watchdog[1:])]
        self.assertTrue(all(g >= IDLE - 0.3 for g in gaps), "probes closer than the idle period: %r" % gaps)

    def test_c_uptime_drop_reconnects(self):
        self.start()
        self.assertTrue(wait_for(lambda: len(self.dev.health_times) >= 2, 10))
        self.dev.uptime = 1
        self.assertTrue(wait_for(lambda: "Telnet gap:" in self.text(), 15), self.text())
        t = self.stop()
        self.assertRegex(t, r"Telnet gap: .*device rebooted \(uptime reset\)\)")

    def test_d_health_503_keeps_the_connection(self):
        self.start(wait_text="Settings dump: sent")
        self.dev.health = "503"
        n = len(self.dev.health_times)
        self.assertTrue(wait_for(lambda: len(self.dev.health_times) >= n + 3, 15), "no health probes: " + self.text())
        t = self.stop()
        self.assertEqual(self.dev.accepts, 1, t)
        self.assertNotIn("reconnect", t)
        self.assertIn("Telnet gaps: 0, total 0 s", t)

    def test_e_health_unreachable_reconnects(self):
        self.start(wait_text="Settings dump: sent")
        self.dev.close_http()
        self.assertTrue(wait_for(lambda: "Telnet gap:" in self.text(), 15), self.text())
        t = self.stop()
        self.assertRegex(t, r"Telnet gap: .*health probe failed\)")
        self.assertIn("Telnet gaps: 1,", t)

    def test_f_stop_while_device_down_reports_open_gap(self):
        self.start(idle=0)
        self.dev.close_telnet()
        self.assertTrue(wait_for(lambda: "Telnet connect attempt" in self.text(), 15), self.text())
        t = self.stop()
        self.assertIn("Telnet gap still open at stop: since", t)
        self.assertIn("Telnet gaps: 1,", t)
        self.assertEqual(t.count("Telnet gaps:"), 1)

    @unittest.skipIf(os.name == "nt", "SIGTERM handling is the POSIX stop path")
    def test_g_sigterm_writes_totals_once(self):
        self.start(idle=0)
        self.dev.close_telnet()
        self.assertTrue(wait_for(lambda: "Telnet connect attempt" in self.text(), 15), self.text())
        self.proc.send_signal(signal.SIGTERM)
        self.rc = self.proc.wait(timeout=30)
        t = self.text()
        self.assertEqual(t.count("Telnet gaps:"), 1, t)
        self.assertIn("Telnet gap still open at stop: since", t)
        self.assertEqual(self.rc, 130)

    def test_h_watchdog_gap_starts_at_last_successful_probe(self):
        self.start(wait_text="Settings dump: sent")
        t0 = time.monotonic()
        self.assertTrue(wait_for(lambda: len(self.dev.health_times) >= 5, 20))
        self.dev.uptime = 1
        self.assertTrue(wait_for(lambda: "Telnet gap:" in self.text(), 15), self.text())
        quiet = time.monotonic() - t0
        t = self.stop()
        secs = int(re.search(r"Telnet gap: \S+ -> \S+ \((\d+) s", t).group(1))
        self.assertGreater(quiet, 3 * IDLE)
        self.assertLessEqual(secs, 2 * IDLE + 2, "gap counted from the last telnet byte, not the last probe: " + t)

    # ---- TASK-1396 ------------------------------------------------------
    def test_i_settings_dump_waits_for_setup_finished(self):
        dev = FakeDevice(uptime=0)
        self.start(idle=0, dev=dev, wait_text="Settings dump: waiting")
        time.sleep(2)
        self.assertNotIn("q", dev.received, "q sent while setup() still ran: %r" % dev.received)
        self.assertNotIn("D", dev.received)
        dev.send_all("Setup finished!\r\n")
        self.assertTrue(wait_for(lambda: "Settings dump: sent" in self.text(), 10), self.text())
        self.stop()
        self.assertIn("D", dev.received)
        # TASK-2013: 'q' runs readSettings(true) on the device (handleDebug.ino) and re-applies settings.ini over
        # live state (a preset dropped to none). A capture only reads: it never sends 'q'.
        self.assertNotIn("q", dev.received, dev.received)

    def test_i2_reconnect_dumps_again_but_never_reloads_settings(self):
        # TASK-2013: after_connect() re-arms the dump on every reconnect, so the old code sent 'q' each time.
        dev = FakeDevice()
        self.start(dev=dev, idle=0, wait_text="Settings dump: sent")
        dev.reset_connections()
        self.assertTrue(wait_for(lambda: "Telnet gap:" in self.text(), 15), self.text())
        self.assertTrue(wait_for(lambda: dev.received.count("D") >= 2, 15), dev.received)
        self.stop()
        self.assertEqual(dev.received.count("q"), 0, dev.received)

    def test_j_device_info_probe_keeps_heap_fields(self):
        dev = FakeDevice(info_pad=400)  # pushes the heap fields past the 200-character cut
        self.addCleanup(dev.shutdown)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "out"
        env = dict(os.environ, OTGW_CAPTURE_SETTINGS=str(Path(tmp.name) / "settings.json"))
        rc = subprocess.run([sys.executable, str(TOOL), "--device", "127.0.0.1", "--telnet-port", str(dev.telnet_port),
                             "--http-port", str(dev.http_port), "--output-root", str(out), "--broker", "",
                             "--duration", "3", "--telnet-idle-check-seconds", "0", "--skip-browser-capture",
                             "--skip-crashlog-capture"], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=90).returncode
        self.assertEqual(rc, 0)
        transcript = next(out.glob("*/transcript-*.txt")).read_text(encoding="utf-8")
        probes = section(transcript, "HTTP PROBES (curl-probes.log)")
        self.assertIn("hd_min_free_heap", probes)
        self.assertIn("hd_min_max_block", probes)
        self.assertRegex(probes, r"HTTP\s+404 .*/api/v2/sat/status")

    def test_j2_device_state_start_and_stop_land_in_the_upload(self):
        """TASK-1964: main() reads the device state at start (off the main thread) and at stop, and both files
        travel in the upload zip; graph history and diag recording answer 404 here and leave one line each."""
        dev = FakeDevice()
        self.addCleanup(dev.shutdown)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "out"
        env = dict(os.environ, OTGW_CAPTURE_SETTINGS=str(Path(tmp.name) / "settings.json"))
        rc = subprocess.run([sys.executable, str(TOOL), "--device", "127.0.0.1", "--telnet-port", str(dev.telnet_port),
                             "--http-port", str(dev.http_port), "--output-root", str(out), "--broker", "",
                             "--duration", "3", "--telnet-idle-check-seconds", "0", "--skip-browser-capture",
                             "--skip-crashlog-capture", "--skip-http-probes"],
                            stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=120).returncode
        self.assertEqual(rc, 0)
        upload = next(out.glob("*-upload.zip"))
        with zipfile.ZipFile(upload) as z:
            names = z.namelist()
            start = [n for n in names if n.startswith("device-state-start-")]
            stop = [n for n in names if n.startswith("device-state-stop-")]
            self.assertEqual((len(start), len(stop)), (1, 1), names)
            self.assertIn("### GET /api/v2/health -> 200", z.read(start[0]).decode("utf-8"))
        transcript = next(out.glob("*/transcript-*.txt")).read_text(encoding="utf-8")
        self.assertIn("Graph history 24h (stop): HTTP 404", transcript)
        self.assertIn("Diag recording (stop): not on this firmware (404), skipped", transcript)   # TASK-2984 (ADR-268)

    # ---- TASK-1453 ------------------------------------------------------
    def test_k_no_broker_skips_mqtt_and_keeps_telnet(self):
        dev = FakeDevice()
        self.start(dev=dev, idle=0)
        t = self.stop()
        self.assertIn("MQTT capture skipped: no BrokerHost given (telnet, probe and crash log still run).", t)
        self.assertIn("OTGW fake device", self.telnet_text())
        self.assertEqual(self.rc, 0)

    def test_l_toggles_restored_at_stop_simulator_untouched(self):
        dev = FakeDevice()
        self.start(dev=dev, idle=0)
        self.assertTrue(wait_for(lambda: dev.states["OTmsg"] == "1" and dev.states["MQTT"] == "1", 5), dev.states)
        t = self.stop()
        self.assertEqual(dev.states, {label: s for _, label, s in INITIAL_TOGGLES}, t)
        self.assertNotIn("8", dev.received, "simulator toggle key sent")
        self.assertIn("Debug toggles restored to their state at capture start: OTmsg, MQTT", t)

    def test_m_restore_after_reconnect_without_reboot(self):
        dev = FakeDevice()
        self.start(dev=dev, idle=0)
        time.sleep(0.5)
        dev.reset_connections()
        self.assertTrue(wait_for(lambda: "Telnet gap:" in self.text(), 15), self.text())
        time.sleep(1)
        t = self.stop()
        self.assertIn("OTmsg=already-on", t)
        self.assertEqual(dev.states, {label: s for _, label, s in INITIAL_TOGGLES}, t)
        self.assertEqual(dev.received.count("1"), 2, dev.received)  # on at start, off at stop
        self.assertNotIn("8", dev.received)

    def test_n_restore_when_device_gone_is_bounded(self):
        dev = FakeDevice()
        self.start(dev=dev, idle=0)
        dev.close_telnet()
        self.assertTrue(wait_for(lambda: "Telnet connect attempt" in self.text() or "Telnet disconnected" in self.text()
                                 or "Telnet read failed" in self.text(), 15), self.text())
        t0 = time.monotonic()
        t = self.stop(timeout=30)
        self.assertLess(time.monotonic() - t0, 20)
        self.assertIn("Debug toggles restore failed (device likely gone)", t)
        self.assertEqual(self.rc, 0)

    # ---- MQTT, CLI, browser ------------------------------------------------
    FOREIGN = [("zigbee2mqtt/Kitchen plug", b'{"power":12}'), ("otgw-firmware/value/other-gw/Tboiler", b"50"),
               ("otgw-firmware/set/test/command", b"SW=40")]

    def mqtt_device(self, broker):
        # TASK-1988: the gateway's own MQTT settings, as /api/v2/settings serves them
        return FakeDevice(mqtt={"mqttenable": True, "mqttbroker": "127.0.0.1", "mqttbrokerport": broker.port,
                                "mqtttoptopic": "otgw-firmware", "mqttuniqueid": "test", "mqtthaprefix": "homeassistant"})

    def test_o_mqtt_messages_via_vendored_paho(self):
        broker = FakeBroker(extra=self.FOREIGN)
        self.addCleanup(broker.shutdown)
        self.start(broker=broker, idle=0, wait_text="MQTT connected", dev=self.mqtt_device(broker))
        time.sleep(1)
        self.stop()
        mqtt = section(self.transcript(), "MQTT BROKER STREAM (mqtt.log)")
        self.assertIn("otgw-firmware/value/test 42", mqtt)
        for topic, _ in self.FOREIGN:   # TASK-1988: other devices, other gateways and commands are never written
            self.assertNotIn(topic, mqtt)
        self.assertNotIn("#", [f for f in broker.subscribed if f == "#"])
        self.assertIn("otgw-firmware/value/test/#", broker.subscribed)

    def test_o2_mqtt_all_topics_is_an_opt_in_with_a_warning(self):
        broker = FakeBroker(extra=self.FOREIGN)
        self.addCleanup(broker.shutdown)
        self.start(broker=broker, idle=0, wait_text="MQTT connected", dev=self.mqtt_device(broker),
                   extra=["--mqtt-all-topics"])
        time.sleep(1)
        t = self.stop()
        mqtt = section(self.transcript(), "MQTT BROKER STREAM (mqtt.log)")
        for topic, _ in self.FOREIGN:
            self.assertIn(topic, mqtt)
        self.assertEqual(broker.subscribed, ["#"])
        self.assertIn("other devices", section(self.transcript(), "SUMMARY (summary.txt)"))
        self.assertIn("WARNING: --mqtt-all-topics", self.output + t)   # on the console too

    def test_p_powershell_style_arguments(self):
        dev = FakeDevice()
        self.addCleanup(dev.shutdown)
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, OTGW_CAPTURE_SETTINGS=str(Path(tmp) / "s.json"))
            r = subprocess.run([sys.executable, str(TOOL), "-DeviceHost", "127.0.0.1", "-BrokerHost", "",
                                "-DurationSeconds", "2", "-OutputRoot", tmp, "-SkipBrowserCapture", "-SkipCrashlogCapture",
                                "-SkipHttpProbes", "-TelnetIdleCheckSeconds", "0", "--telnet-port", str(dev.telnet_port),
                                "--http-port", str(dev.http_port)], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout.decode(errors="replace") + r.stderr.decode(errors="replace"))
            self.assertTrue(list(Path(tmp).glob("*/transcript-*.txt")))
            saved = json.loads((Path(tmp) / "s.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["DeviceHost"], "127.0.0.1")
            self.assertNotIn("MqttPassword", saved)

    def test_r_run_without_broker_keeps_saved_mqtt_prefill(self):
        """TASK-1453 risk: saving an empty BrokerHost must not break the next run's prefill."""
        dev = FakeDevice()
        self.addCleanup(dev.shutdown)
        with tempfile.TemporaryDirectory() as tmp:
            settings = Path(tmp) / "s.json"
            seeded = {"DeviceHost": "old-host", "BrokerHost": "broker.lan", "BrokerPort": 1884, "Topic": "otgw/#",
                      "Username": "otgw", "MqttPassword": "kept-secret", "WifiSsid": "bench"}
            settings.write_text(json.dumps(seeded), encoding="utf-8")
            env = dict(os.environ, OTGW_CAPTURE_SETTINGS=str(settings))
            r = subprocess.run([sys.executable, str(TOOL), "--device", "127.0.0.1", "--broker", "", "--duration", "2",
                                "--output-root", tmp, "--skip-browser-capture", "--skip-crashlog-capture", "--skip-http-probes",
                                "--telnet-idle-check-seconds", "0", "--telnet-port", str(dev.telnet_port),
                                "--http-port", str(dev.http_port)], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout.decode(errors="replace"))
            saved = json.loads(settings.read_text(encoding="utf-8"))
            self.assertEqual(saved, dict(seeded, DeviceHost="127.0.0.1"))

    def test_q_browser_child_dies_with_the_tool(self):
        if not (os.name == "nt" or sys.platform.startswith("linux")):
            self.skipTest("kill-with-parent is implemented for Windows and Linux")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        pidfile = Path(tmp.name) / "browser.pid"
        fake = Path(tmp.name) / "fake_browser.py"
        fake.write_text("import os,sys,time\nopen(sys.argv[1],'w').write(str(os.getpid()))\ntime.sleep(300)\n", encoding="utf-8")
        if os.name == "nt":
            launcher = Path(tmp.name) / "fake_browser.cmd"
            launcher.write_text(f'@"{sys.executable}" "{fake}" "{pidfile}"\r\n', encoding="utf-8")
            browser = launcher
        else:
            launcher = Path(tmp.name) / "fake_browser.sh"
            launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "{pidfile}"\n', encoding="utf-8")
            launcher.chmod(0o755)
            browser = launcher
        dev = FakeDevice()
        self.addCleanup(dev.shutdown)
        env = dict(os.environ, OTGW_CAPTURE_SETTINGS=str(Path(tmp.name) / "s.json"))
        proc = subprocess.Popen([sys.executable, str(TOOL), "--device", "127.0.0.1", "--broker", "",
                                 "--telnet-port", str(dev.telnet_port), "--http-port", str(dev.http_port),
                                 "--output-root", str(Path(tmp.name) / "out"), "--browser-path", str(browser),
                                 "--skip-crashlog-capture", "--skip-http-probes", "--telnet-idle-check-seconds", "0"],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        self.assertTrue(wait_for(lambda: pidfile.exists() and pidfile.read_text().strip(), 15), "fake browser never started")
        bpid = int(pidfile.read_text())
        proc.kill()  # hard kill: no cleanup code in the tool runs
        proc.wait()
        self.assertTrue(wait_for(lambda: not pid_alive(bpid), 10), "browser child %d outlived the killed tool" % bpid)


    def test_t_safari_capture_via_fake_safaridriver(self):
        if os.name == "nt":
            self.skipTest("the fake safaridriver is a POSIX shell launcher")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        fake = Path(tmp.name) / "fake_safaridriver.py"
        fake.write_text(FAKE_SAFARIDRIVER, encoding="utf-8")
        driver = Path(tmp.name) / "safaridriver"
        driver.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "$@"\n', encoding="utf-8")
        driver.chmod(0o755)
        dev = FakeDevice()
        self.addCleanup(dev.shutdown)
        env = dict(os.environ, OTGW_CAPTURE_SETTINGS=str(Path(tmp.name) / "s.json"))
        out = Path(tmp.name) / "out"
        r = subprocess.run([sys.executable, str(TOOL), "--device", "127.0.0.1", "--broker", "", "--duration", "4",
                            "--browser", "safari", "--safaridriver-path", str(driver), "--browser-debug-port", "9655",
                            "--telnet-port", str(dev.telnet_port), "--http-port", str(dev.http_port),
                            "--output-root", str(out), "--skip-crashlog-capture", "--skip-http-probes",
                            "--telnet-idle-check-seconds", "0"],
                           stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=90)
        self.assertEqual(r.returncode, 0, r.stdout.decode(errors="replace") + r.stderr.decode(errors="replace"))
        text = next(out.glob("*/transcript-*.txt")).read_text(encoding="utf-8", errors="replace")
        browser = section(text, "BROWSER DEVTOOLS (browser.log)")
        self.assertIn("webdriver session S1: safari 99.1", browser)
        self.assertIn("hook: installed", browser)
        self.assertIn("[console.error] boom", browser)
        self.assertRegex(browser, r"\[net\]\s+12 ms\s+200\s+GET http://dev/api/v2/health")
        self.assertIn("[net] FAILED      7 ms  TypeError  GET http://dev/api/v2/x", browser)
        self.assertIn("[ws] open ws://dev/ws", browser)
        self.assertIn("http://dev/api/v2/settings", browser)
        self.assertIn("[nav] navigate status 200", browser)
        self.assertIn("2 request(s) to other sites not logged", browser)
        self.assertIn("Browser capture (Safari): completed normally.", text)
        calls = Path(str(fake) + ".calls").read_text()
        self.assertIn("DELETE /session/S1", calls)



FAKE_SAFARIDRIVER = r"""
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
port = int(sys.argv[sys.argv.index('--port') + 1])
calls = open(sys.argv[0] + '.calls', 'a')
polls = [0]
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def reply(self, value, code=200):
        body = json.dumps({'value': value}).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        self.reply({'ready': True, 'message': ''})
    def do_DELETE(self):
        calls.write('DELETE ' + self.path + '\n'); calls.flush(); self.reply(None)
    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        body = json.loads(self.rfile.read(n) or b'{}')
        calls.write('POST ' + self.path + '\n'); calls.flush()
        if self.path == '/session':
            return self.reply({'sessionId': 'S1', 'capabilities': {'browserName': 'safari', 'browserVersion': '99.1', 'platformName': 'mac'}})
        if self.path.endswith('/url'):
            return self.reply(None)
        script = body.get('script', '')
        if '__otgwCap = ' in script:
            return self.reply('installed')
        polls[0] += 1
        if polls[0] == 1:
            t = 1700000000000
            return self.reply({'q': [[t, 'console.error', 'boom'], [t, 'net', '12|200|GET http://dev/api/v2/health'],
                                     [t, 'net-fail', '7|GET http://dev/api/v2/x|TypeError'], [t, 'ws', 'open ws://dev/ws']],
                               'res': [[t, 33, 0, 'fetch', 'http://dev/api/v2/settings', 512]],
                               'nav': [t, 900, 200, 'navigate', 800, 900], 'href': 'http://dev/', 'dropped': 0, 'other': 2})
        return self.reply({'q': [], 'res': [], 'nav': None, 'href': 'http://dev/', 'dropped': 0, 'other': 0})
HTTPServer(('127.0.0.1', port), H).serve_forever()
"""

# ---- TASK-1523: hourly segments, zips, index, disk floor -------------------

sys.path.insert(0, str(REPO / "scripts"))
import zipfile  # noqa: E402
from datetime import datetime  # noqa: E402
from unittest import mock  # noqa: E402
import otgw_capture as oc  # noqa: E402


class FakeClock:
    def __init__(self, start):
        self.now = start

    def __call__(self):
        return self.now


def zip_lines(zip_path, member):
    with zipfile.ZipFile(zip_path) as z:
        return z.read(member).decode("utf-8").splitlines()


class SegmentStoreCase(unittest.TestCase):
    """The rotating writer of the long-run mode (TASK-1523), driven by an injected
    clock. No device; threads only in the one test that wants them."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run = Path(self.tmp.name)
        self.clock = FakeClock(datetime(2026, 10, 31, 10, 59, 58))
        self.errors = []
        self.store = oc.SegmentStore(self.run, hourly=True, now_fn=self.clock, background=False,
                                     on_error=self.errors.append, retry_seconds=0)

    def test_two_hours_make_two_zips_with_every_line_once(self):
        st = self.store
        st.register("telnet.log")
        st.register("mqtt.log", header="# mqtt header\n")
        sent = []
        for i in range(5):
            st.write("telnet.log", f"t{i}\n")
            st.write("mqtt.log", f"m{i}\n")
            sent += [f"t{i}", f"m{i}"]
        self.clock.now = datetime(2026, 10, 31, 11, 0, 1)    # hour boundary
        for i in range(5, 9):
            st.write("telnet.log", f"t{i}\n")
            sent.append(f"t{i}")
        st.close()                                             # packs the partial last hour
        z10, z11 = self.run / "hours" / "20261031-10.zip", self.run / "hours" / "20261031-11.zip"
        self.assertTrue(z10.is_file() and z11.is_file())
        got = []
        for z in (z10, z11):
            with zipfile.ZipFile(z) as zf:
                self.assertEqual(zf.testzip(), None)
                self.assertTrue(all(i.compress_type == zipfile.ZIP_DEFLATED for i in zf.infolist()))
                for name in zf.namelist():
                    got += [l for l in zf.read(name).decode().splitlines() if not l.startswith("#")]
        self.assertEqual(sorted(got), sorted(sent))
        self.assertEqual(len(got), len(set(got)))
        self.assertEqual(zip_lines(z10, "mqtt.log")[0], "# mqtt header")
        live = self.run / "live"
        self.assertEqual(list(live.iterdir()) if live.exists() else [], [])
        self.assertEqual(self.errors, [])

    def test_zip_is_verified_before_the_plain_files_are_deleted(self):
        st = self.store
        st.register("telnet.log")
        st.write("telnet.log", "keep me\n")
        self.clock.now = datetime(2026, 10, 31, 11, 0, 1)
        with mock.patch.object(zipfile.ZipFile, "testzip", return_value="telnet.log"):
            st.tick()                                          # rotation: pack fails verification
        live_dir = self.run / "live" / "20261031-10"
        self.assertTrue((live_dir / "telnet.log").is_file(), "plain file must survive a failed verification")
        self.assertFalse((self.run / "hours" / "20261031-10.zip").exists())
        self.assertTrue(self.errors, "a failed verification must be reported")
        st.tick()                                              # next tick retries the stale hour, verification ok now
        self.assertTrue((self.run / "hours" / "20261031-10.zip").is_file())
        self.assertFalse(live_dir.exists())
        self.assertEqual(zip_lines(self.run / "hours" / "20261031-10.zip", "telnet.log"), ["keep me"])
        st.close()

    def test_index_csv_rows(self):
        st = self.store
        st.register("telnet.log")
        st.register("otframes.log")
        st.write("telnet.log", "a\nb\n")
        st.write("otframes.log", "f1\n")
        st.note_gap("telnet.log")
        self.clock.now = datetime(2026, 10, 31, 11, 5, 0)
        st.write("telnet.log", "c\n")
        st.close()
        rows = [l.split(",") for l in (self.run / "index.csv").read_text().splitlines()]
        self.assertEqual(rows[0], ["hour", "stream", "lines", "bytes", "first_ts", "last_ts", "gaps"])
        by = {(r[0], r[1]): r for r in rows[1:]}
        t10 = by[("20261031-10", "telnet.log")]
        self.assertEqual((t10[2], t10[3], t10[6]), ("2", "4", "1"))
        self.assertTrue(t10[4].startswith("2026-10-31T10:59:58") and t10[5].startswith("2026-10-31T10:59:58"))
        self.assertEqual(by[("20261031-10", "otframes.log")][2], "1")
        self.assertEqual(by[("20261031-11", "telnet.log")][2], "1")
        self.assertEqual(len(rows), 4)

    def test_no_line_lost_with_concurrent_writers_across_the_boundary(self):
        st = self.store
        st.register("mqtt.log")
        self.clock.now = datetime(2026, 10, 31, 10, 30, 0)
        total, threads = 400, 4
        flipped = threading.Event()

        def writer(n):
            for i in range(total):
                if n == 0 and i == total // 2 and not flipped.is_set():
                    self.clock.now = datetime(2026, 10, 31, 11, 0, 5)
                    flipped.set()
                st.write("mqtt.log", f"w{n}-{i}\n")

        ts = [threading.Thread(target=writer, args=(n,)) for n in range(threads)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        st.close()
        got = []
        for z in sorted((self.run / "hours").glob("*.zip")):
            got += zip_lines(z, "mqtt.log")
        self.assertEqual(len(got), total * threads)
        self.assertEqual(len(set(got)), total * threads)
        self.assertEqual(len(list((self.run / "hours").glob("*.zip"))), 2)

    def test_short_mode_keeps_plain_files_in_the_run_folder(self):
        st = oc.SegmentStore(self.run, hourly=False, now_fn=self.clock)
        st.register("telnet.log")
        st.write("telnet.log", "x\n")
        self.clock.now = datetime(2026, 10, 31, 12, 0, 0)
        st.write("telnet.log", "y\n")
        st.close()
        self.assertEqual((self.run / "telnet.log").read_text(), "x\ny\n")
        self.assertFalse((self.run / "hours").exists())


class DiskGuardCase(unittest.TestCase):
    def test_floor_triggers_a_clean_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            cap = oc.Capture(tmp, echo=False)
            free = [5 * 1024 ** 3]
            guard = oc.DiskGuard(tmp, 1024 ** 3, free_fn=lambda path: free[0])
            self.assertTrue(guard.check(cap))
            self.assertFalse(cap.stopping())
            free[0] = 900 * 1024 ** 2
            self.assertFalse(guard.check(cap))
            self.assertTrue(cap.stopping())
            self.assertIn("free disk space", cap.stop_reason)
            self.assertIn("free disk space", (Path(tmp) / "summary.txt").read_text())

    def test_estimate_line_names_the_floor(self):
        line = oc.disk_estimate_line(72 * 3600, 1024 ** 3)
        self.assertIn("1.0 GB", line)
        self.assertIn("72", line)


def long_run_writes_hour_zip_index_and_short_transcript(self):
    self.start(extra=["--long-run", "--snapshot-seconds", "1"])
    time.sleep(3)
    self.dev.send_all("2026-10-31 SAT line one\r\n")
    time.sleep(1)
    self.stop()
    run = self.run_dir()
    zips = sorted((run / "hours").glob("*.zip"))
    self.assertTrue(zips, list(run.rglob("*")))
    members = {}
    for zp in zips:   # a run that happens to cross an hour boundary has two zips
        with zipfile.ZipFile(zp) as z:
            for name in z.namelist():
                members[name] = members.get(name, "") + z.read(name).decode()
    self.assertIn("telnet.log", members)
    self.assertIn("SAT line one", members["telnet.log"])
    self.assertIn("/api/v2/device/info", members["snapshots.log"])
    self.assertIn("/api/v2/sat?detail=full", members["snapshots.log"])
    index = (run / "index.csv").read_text().splitlines()
    self.assertEqual(index[0], "hour,stream,lines,bytes,first_ts,last_ts,gaps")
    self.assertTrue(any(",telnet.log," in l for l in index))
    self.assertFalse((run / "live").exists() and any((run / "live").iterdir()))
    transcript = self.transcript()
    self.assertIn("HOUR INDEX (index.csv)", transcript)
    self.assertIn("LAST HOUR TAIL", transcript)
    self.assertEqual(self.rc, 0)
    upload = run.parent / (run.name + "-upload.zip")
    self.assertTrue(upload.is_file(), "the single upload file is missing")
    with zipfile.ZipFile(upload) as z:
        names = z.namelist()
    self.assertTrue(any(n.startswith("hours/") and n.endswith(".zip") for n in names), names)
    self.assertTrue({"index.csv", "summary.txt"} <= set(names) and any(n.startswith("transcript-") for n in names), names)
    out = self.output
    self.assertEqual(out.strip().splitlines()[-1], "Upload this one file: " + str(upload), out)


ToolCase.test_s_long_run_writes_hour_zip_index_and_short_transcript = long_run_writes_hour_zip_index_and_short_transcript


import test_capture_otframes as tco  # noqa: E402


class TwoShotWs(tco.FakeWs):
    """/ws fake that serves one batch per connection, closing after each."""

    def __init__(self, batches):
        self.batches = batches
        super().__init__([])

    def run(self):
        for batch in self.batches:
            self.messages = batch
            tco.FakeWs.run(self)


class FrameGapCase(unittest.TestCase):
    def test_ws_drop_leaves_a_gap_marker_and_an_index_gap(self):
        ws = TwoShotWs([[tco.LINES["T"]], [tco.LINES["B"]]])
        with tempfile.TemporaryDirectory() as tmp:
            cap = oc.Capture(tmp, echo=False, hourly=True)
            self.addCleanup(cap.store.close)   # idempotent; releases the files before the folder is removed
            t = oc.FrameCapture(cap, "127.0.0.1", ws.port)
            t.start()
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline and not (cap.path("gaps.log").exists() and "T" in cap.path("gaps.log").read_text()):
                time.sleep(0.2)
            time.sleep(1.0)
            cap.request_stop("test")
            t.join(timeout=15)
            self.assertFalse(t.is_alive())
            gaps = cap.path("gaps.log").read_text()
            self.assertRegex(gaps, r"\totframes\.log\t\S")   # reason: closed by the device, or the reset the OS reports
            self.assertEqual(len(gaps.splitlines()), 1, gaps)
            cap.store.close()
            text = "".join(zipfile.ZipFile(z).read("otframes.log").decode() for z in sorted((Path(tmp) / "hours").glob("*.zip")))
            self.assertRegex(text, r"# \S+ GAP start=\S+ end=\S+ secs=\d+ reason=\S")
            frames = [l.split("\t")[2] + l.split("\t")[3] for l in text.splitlines() if not l.startswith("#")]
            self.assertEqual(frames, ["T10010A00", "B40000800"])
            idx = (Path(tmp) / "index.csv").read_text()
            self.assertRegex(idx, r"otframes\.log,\d+,\d+,\S+,\S+,1\n")


def long_run_telnet_gap_is_in_marker_gaps_and_index(self):
    self.start(idle=0, extra=["--long-run", "--snapshot-seconds", "0"])
    time.sleep(0.5)
    self.dev.reset_connections()
    self.assertTrue(wait_for(lambda: "Telnet gap:" in self.text(), 15), self.text())
    self.stop()
    run = self.run_dir()
    t = self.transcript()
    self.assertRegex(section(t, "GAP MARKERS (gaps.log)"), r"\ttelnet\.log\t(read failed|connection closed)")
    members = {}
    for zp in (run / "hours").glob("*.zip"):
        with zipfile.ZipFile(zp) as z:
            for name in z.namelist():
                members[name] = members.get(name, "") + z.read(name).decode()
    self.assertRegex(members["telnet.log"], r"reconnected after \d+ s gap \([a-z ]+\); gap start=\S+ end=\S+")
    self.assertNotIn("snapshots.log", members)   # --snapshot-seconds 0 switches them off
    self.assertRegex((run / "index.csv").read_text(), r"telnet\.log,\d+,\d+,\S+,\S+,1\n")


ToolCase.test_t_long_run_telnet_gap_marker_gaps_log_and_index = long_run_telnet_gap_is_in_marker_gaps_and_index


class HourCsvCase(unittest.TestCase):
    """TASK-1523 AC #8/#9: CSVs inside the hour zip, one upload zip, and the hardening of the hour packer."""

    SAT_LINE = "10:59:58.123456 SATTICK room=20.5 target=21.0 out=40 mode=heat\n"
    FRAME_T = "2026-10-31T10:59:58.100+01:00\t10:59:58.100000\tT\t10010A00\n"
    FRAME_B = "2026-10-31T10:59:58.350+01:00\t10:59:58.350000\tB\t40000800\n"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run = Path(self.tmp.name) / "run"
        self.run.mkdir()
        self.clock = FakeClock(datetime(2026, 10, 31, 10, 59, 58))
        self.errors = []
        self.store = oc.SegmentStore(self.run, hourly=True, now_fn=self.clock, background=False,
                                     on_error=self.errors.append, retry_seconds=0)
        self.store.register("otframes.log", header=oc.FRAMES_HEADER + "\n", newline="\n")
        self.store.register("mqtt.log", header=oc.MQTT_HOURLY_HEADER)

    def fill_hour(self):
        st = self.store
        st.write("telnet.log", "boot noise\n" + self.SAT_LINE)
        st.write("otframes.log", self.FRAME_T)
        st.write("otframes.log", self.FRAME_B)
        st.write("otframes.log", "# 2026-10-31T10:59:59+01:00 GAP start=a end=b secs=1 reason=test\n")
        st.write("mqtt.log", "2026-10-31T10:59:58.200+01:00\t1\totgw/set/x\t{\"a\": 1}\n")

    def test_hour_zip_holds_the_csv_files(self):
        self.fill_hour()
        self.store.close()
        z = self.run / "hours" / "20261031-10.zip"
        with zipfile.ZipFile(z) as zf:
            names = set(zf.namelist())
        self.assertTrue({"telnet.log", "otframes.log", "mqtt.log", "sattick.csv", "otframes.csv", "mqtt.csv"} <= names, names)
        self.assertNotIn("satboot.csv", names)          # empty kinds are skipped
        self.assertEqual(zip_lines(z, "sattick.csv"), ["time,room,target,out,mode", "10:59:58.123456,20.5,21.0,40,heat"])
        self.assertEqual(zip_lines(z, "otframes.csv"), [
            "host_time,device_time,source,frame,msgid,type,value_hb,value_lb,f88,u16",
            "2026-10-31T10:59:58.100+01:00,10:59:58.100000,T,10010A00,1,WRITE-DATA,10,0,10.0,2560",
            "2026-10-31T10:59:58.350+01:00,10:59:58.350000,B,40000800,0,READ-ACK,8,0,8.0,2048"])
        self.assertEqual(zip_lines(z, "mqtt.csv"), [
            "host_time,retain,topic,payload",
            '2026-10-31T10:59:58.200+01:00,1,otgw/set/x,"{""a"": 1}"'])
        self.assertEqual(self.errors, [])
        self.assertFalse(list(self.run.glob("csv-*.tmp")), "temporary CSV folder must be removed")

    def test_signed_f88_value(self):
        word = oc.decode_ot_frame("1001FF00")   # 0xFF00 = -1.0
        self.assertEqual((word[0], word[1], word[4], word[5]), (1, "WRITE-DATA", -1.0, 0xFF00))
        self.assertIsNone(oc.decode_ot_frame("xyz"))

    def test_conversion_error_never_blocks_the_zip(self):
        self.fill_hour()
        with mock.patch.object(oc, "convert_otframes_csv", side_effect=ValueError("boom")):
            self.store.close()
        z = self.run / "hours" / "20261031-10.zip"
        with zipfile.ZipFile(z) as zf:
            names = set(zf.namelist())
        self.assertTrue({"telnet.log", "otframes.log", "mqtt.log", "sattick.csv", "mqtt.csv"} <= names, names)
        self.assertNotIn("otframes.csv", names)
        self.assertEqual(len([e for e in self.errors if "csv conversion of otframes.log failed" in e]), 1, self.errors)
        self.assertFalse((self.run / "live" / "20261031-10").exists())

    def test_upload_zip_long_run(self):
        self.fill_hour()
        self.clock.now = datetime(2026, 10, 31, 11, 0, 5)
        self.store.write("telnet.log", "second hour\n")
        self.store.close()
        cap = oc.Capture(self.run, echo=False, store=self.store)
        cap.summary("ResolvedHostname: bench")
        cap.path(oc.GAPS_LOG).write_text("gap line\n")
        transcript = self.run / "transcript-x.txt"
        transcript.write_text("short transcript\n")
        upload = oc.build_upload_zip(cap, transcript, True)
        self.assertEqual(upload, Path(self.tmp.name) / "run-upload.zip")
        with zipfile.ZipFile(upload) as zf:
            names = set(zf.namelist())
            self.assertEqual(zf.testzip(), None)
            self.assertTrue({"hours/20261031-10.zip", "hours/20261031-11.zip", "index.csv", "gaps.log", "summary.txt",
                             "transcript-x.txt"} <= names, names)
            inner = zipfile.ZipFile(io.BytesIO(zf.read("hours/20261031-10.zip")))
            self.assertIn("sattick.csv", inner.namelist())
        self.assertFalse(list(self.run.glob("csv-*.tmp")))

    def test_upload_zip_short_run_holds_transcript_frames_and_csv(self):
        store = oc.SegmentStore(self.run, hourly=False)
        store.register("otframes.log", header=oc.FRAMES_HEADER + "\n", newline="\n")
        store.write("telnet.log", self.SAT_LINE)
        store.write("otframes.log", self.FRAME_T)
        store.close()
        cap = oc.Capture(self.run, echo=False, store=store)
        transcript = self.run / "transcript-y.txt"
        transcript.write_text("merged\n")
        upload = oc.build_upload_zip(cap, transcript, False)
        with zipfile.ZipFile(upload) as zf:
            names = set(zf.namelist())
        self.assertTrue({"transcript-y.txt", "otframes.log", "csv/sattick.csv", "csv/otframes.csv"} <= names, names)

    def test_failed_delete_does_not_pack_the_hour_twice(self):
        self.fill_hour()
        self.clock.now = datetime(2026, 10, 31, 11, 0, 5)
        with mock.patch.object(oc.shutil, "rmtree", lambda *a, **k: None):   # the delete of the plain files fails
            self.store.tick()
        hours = self.run / "hours"
        self.assertEqual([p.name for p in hours.glob("*.zip")], ["20261031-10.zip"])
        leftover = self.run / "live" / "20261031-10.packed"
        self.assertTrue(leftover.is_dir(), "the half-deleted hour must be recognisable")
        self.assertTrue(any("could not delete" in e for e in self.errors), self.errors)
        for _ in range(3):                                   # retries while the delete keeps failing
            with mock.patch.object(oc.shutil, "rmtree", lambda *a, **k: None):
                self.store.tick()
        self.assertEqual([p.name for p in hours.glob("*.zip")], ["20261031-10.zip"])
        self.store.tick()                                    # delete works again
        self.assertFalse(leftover.exists())
        self.assertEqual([p.name for p in hours.glob("*.zip")], ["20261031-10.zip"])
        index = (self.run / "index.csv").read_text().splitlines()
        self.assertEqual(len([l for l in index if l.startswith("20261031-10,telnet.log")]), 1, index)
        self.store.close()

    def test_clock_jump_back_never_writes_into_a_packed_hour(self):
        self.store.write("telnet.log", "hour ten\n")
        self.clock.now = datetime(2026, 10, 31, 11, 0, 5)
        self.store.write("telnet.log", "hour eleven\n")      # hour ten is packed now
        self.clock.now = datetime(2026, 10, 31, 10, 20, 0)   # NTP step back across the hour
        self.store.write("telnet.log", "after the jump\n")
        self.store.close()
        zips = sorted(p.name for p in (self.run / "hours").glob("*.zip"))
        self.assertEqual(zips, ["20261031-10.zip", "20261031-11.zip"])
        self.assertEqual(zip_lines(self.run / "hours" / zips[0], "telnet.log"), ["hour ten"])
        self.assertEqual(zip_lines(self.run / "hours" / zips[1], "telnet.log"), ["hour eleven", "after the jump"])
        self.assertEqual(self.errors, [])

    def test_zip_is_flushed_to_disk_before_it_is_moved_into_place(self):
        self.store.write("telnet.log", "x\n")
        with mock.patch.object(oc.os, "fsync") as fsync:
            self.store.close()
        self.assertTrue(fsync.called)
        self.assertTrue((self.run / "hours" / "20261031-10.zip").is_file())


class TelnetBufferCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run = Path(self.tmp.name)
        self.clock = FakeClock(datetime(2026, 10, 31, 10, 59, 58))
        store = oc.SegmentStore(self.run, hourly=True, now_fn=self.clock, background=False)
        self.cap = oc.Capture(self.run, echo=False, store=store)
        self.t = oc.TelnetCapture(self.cap, "127.0.0.1", 23, "http://127.0.0.1", 2, 0.25, 0.25, 0)
        self.t.writer = oc.StreamWriter(store, "telnet.log")

    def test_a_line_is_never_split_over_two_hours(self):
        self.t.emit("12:00:00 SAT")                  # no newline yet: nothing written
        self.assertFalse(list((self.run / "live").glob("*/telnet.log")))
        self.clock.now = datetime(2026, 10, 31, 11, 0, 1)
        self.t.emit("TICK a=1\nnext li")
        self.t.emit("ne\n")
        self.t.emit("tail without newline")
        self.t.flush_partial()                       # the link ends inside a line
        self.cap.store.close()
        z10, z11 = self.run / "hours" / "20261031-10.zip", self.run / "hours" / "20261031-11.zip"
        self.assertFalse(z10.exists(), "nothing was written in hour ten")
        self.assertEqual(zip_lines(z11, "telnet.log"), ["12:00:00 SATTICK a=1", "next line", "tail without newline"])

    def test_metadata_is_kept_in_memory(self):
        self.t.emit("hostname: bench-otgw\nversion: 2.0.0-alpha.9\nunique_id: otgw-ABC\n")
        self.assertEqual(self.cap.metadata_seen, {"hostname": "bench-otgw", "firmware_version": "2.0.0-alpha.9",
                                                  "unique_id": "otgw-ABC"})
        self.cap.store.close()   # the hour with the banner is gone from live/ now
        name = oc.resolve_metadata(self.cap, "127.0.0.1", "http://127.0.0.1:1", "20261031-100000")
        self.assertIn("bench-otgw", name)
        self.assertIn("2.0.0-alpha.9", name)
        self.assertIn("otgw-ABC", name)


class FakeSock:
    def __init__(self):
        self.sent = []

    def sendall(self, data):
        self.sent.append(data)


class SatTraceToggleCase(unittest.TestCase):
    BANNER = "  1 OTmsg [0]\n  5 SATlog [0]\n  8 SATtrace [0]\nPress 'h' for command menu\n"

    def run_toggles(self, include_trace):
        with tempfile.TemporaryDirectory() as tmp:
            cap = oc.Capture(tmp, echo=False)
            t = oc.TelnetCapture(cap, "127.0.0.1", 23, "http://127.0.0.1", 2, 0.25, 0.25, 0)
            t.sock = FakeSock()
            t.read_available = lambda: ""
            t.include_trace = include_trace
            result = t.enable_debug_toggles(self.BANNER)
            cap.store.close()
            return t.sock.sent, result

    def test_trace_is_left_off_by_default(self):
        sent, result = self.run_toggles(False)
        self.assertEqual(sent, [b"1", b"5"])
        self.assertIn("SATtrace=left off", result)

    def test_trace_goes_on_with_the_option(self):
        sent, result = self.run_toggles(True)
        self.assertEqual(sent, [b"1", b"5", b"8"])
        self.assertIn("SATtrace=on", result)


# ---- TASK-1560: core dump fetch at the end of a capture --------------------

class CoreDumpFetchCase(unittest.TestCase):
    DUMP = bytes(range(256)) * 20

    def serve(self, status, sha="a1b2c3d4e", body=None, crashlog=None, info=None):
        seen = []
        dump = self.DUMP if body is None else body
        side = {"/api/v2/device/crashlog": crashlog, "/api/v2/device/info": info}   # TASK-1972

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                seen.append((self.path, self.headers.get("Authorization")))
                if self.path in side:   # the two answers coredump_age() reads; 404 when the case gives none
                    msg = json.dumps(side[self.path]).encode() if side[self.path] is not None else b"{}"
                    self.send_response(200 if side[self.path] is not None else 404)
                    self.send_header("Content-Length", str(len(msg)))
                    self.end_headers()
                    self.wfile.write(msg)
                    return
                self.send_response(status)
                if status == 200:
                    self.send_header("Content-Type", "application/octet-stream")
                    if sha:
                        self.send_header("X-Coredump-App-Sha256", sha)
                    self.send_header("Content-Length", str(len(dump)))
                    self.end_headers()
                    self.wfile.write(dump)
                else:
                    msg = b"{}"
                    self.send_header("Content-Length", str(len(msg)))
                    self.end_headers()
                    self.wfile.write(msg)

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)   # cleanups run last-in first-out: shutdown, then close
        self.addCleanup(httpd.shutdown)
        return "http://127.0.0.1:%d" % httpd.server_address[1], seen

    def fetch(self, status, **kw):
        base, seen = self.serve(status, **kw)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run = Path(tmp.name) / "20261104-120000"
        run.mkdir()
        cap = oc.Capture(run, echo=False)
        line = oc.fetch_coredump(cap, base, 5)
        cap.store.close()
        return cap, line, seen

    def test_200_is_kept_with_the_app_sha(self):
        cap, line, seen = self.fetch(200)
        target = cap.run_path / "coredump-20261104-120000-app-a1b2c3d4e-unknown.bin"
        self.assertEqual(target.read_bytes(), self.DUMP)
        self.assertIn("a1b2c3d4e", line)
        self.assertEqual(seen[0], ("/api/v2/device/coredump", None))   # the dump once, first
        self.assertEqual([p for p, _ in seen].count("/api/v2/device/coredump"), 1)
        self.assertTrue(all(a is None for _, a in seen))                # and no credentials sent anywhere
        self.assertIn(line, (cap.run_path / "summary.txt").read_text(encoding="utf-8"))

    def test_200_without_sha_header_still_kept(self):
        cap, line, _ = self.fetch(200, sha="")
        self.assertEqual((cap.run_path / "coredump-20261104-120000-unknown.bin").read_bytes(), self.DUMP)
        self.assertNotIn("sha256", line)

    def test_404_logs_one_line_and_keeps_nothing(self):
        cap, line, _ = self.fetch(404)
        self.assertIn("none stored", line)
        self.assertEqual(list(cap.run_path.glob("coredump-*.bin")), [])

    def test_401_and_403_say_the_password_is_needed(self):
        for code in (401, 403):
            cap, line, seen = self.fetch(code)
            self.assertIn("admin password needed", line)
            self.assertEqual(list(cap.run_path.glob("coredump-*.bin")), [])
            self.assertEqual(len(seen), 1)

    def test_unreachable_device_is_one_line(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        with tempfile.TemporaryDirectory() as tmp:
            cap = oc.Capture(tmp, echo=False)
            line = oc.fetch_coredump(cap, "http://127.0.0.1:%d" % port, 2)
            cap.store.close()
        self.assertIn("request failed", line)

    def test_dump_goes_into_the_upload_zip(self):
        cap, _, _ = self.fetch(200)
        transcript = cap.run_path / "transcript.txt"
        transcript.write_text("t", encoding="utf-8")
        target = oc.build_upload_zip(cap, transcript, False)
        with zipfile.ZipFile(target) as z:
            self.assertIn("coredump-20261104-120000-app-a1b2c3d4e-unknown.bin", z.namelist())
            self.assertEqual(z.read("coredump-20261104-120000-app-a1b2c3d4e-unknown.bin"), self.DUMP)
        target.unlink()

    # TASK-1972: the dump is labelled with its age. The detail line is the one platformResetRegisterDump()
    # writes at the boot after the crash: 'Core dump: <task> pc=0x... elf=<8 hex of the dump's ELF> bt=...'.
    INFO = {"device": {"fwversion": "2.0.0-beta.327+0d06069", "lastreset": "Software reset"}}

    def crashlog(self, elf8, available=True):
        return {"crashlog": {"available": available,
                             "summary": "2026-11-15 19:48:24 - reboot cause: Panic" if available else "",
                             "details": f"Core dump: loopTask pc=0x42001234 elf={elf8} bt=0x42001234" if available else ""}}

    def test_dump_of_the_latest_logged_crash(self):
        cap, line, _ = self.fetch(200, crashlog=self.crashlog("a1b2c3d4"), info=self.INFO)
        self.assertTrue((cap.run_path / "coredump-20261104-120000-app-a1b2c3d4e-latest.bin").exists())
        self.assertIn("latest crash in the reboot log", line)
        self.assertIn("2.0.0-beta.327+0d06069", line)

    def test_dump_without_a_logged_crash_is_old(self):   # 09 on .63: crashlog available:false, a dump served
        cap, line, _ = self.fetch(200, crashlog=self.crashlog("", available=False), info=self.INFO)
        self.assertTrue((cap.run_path / "coredump-20261104-120000-app-a1b2c3d4e-old.bin").exists())
        self.assertIn("OLD", line)
        self.assertIn("Software reset", line)

    def test_dump_of_another_elf_than_the_logged_crash_is_old(self):
        cap, line, _ = self.fetch(200, crashlog=self.crashlog("ffff0000"), info=self.INFO)
        self.assertTrue((cap.run_path / "coredump-20261104-120000-app-a1b2c3d4e-old.bin").exists())
        self.assertIn("ffff0000", line)

    def test_age_unknown_without_the_crashlog_or_the_sha(self):
        self.assertEqual(oc.coredump_age("a1b2c3d4e", None, self.INFO)[0], "unknown")
        self.assertEqual(oc.coredump_age("", self.crashlog("a1b2c3d4"), self.INFO)[0], "unknown")
        self.assertEqual(oc.coredump_age("A1B2C3D4E", self.crashlog("a1b2c3d4"), None)[0], "latest")   # case-blind

    # TASK-1983: device/info carries the running build's ELF sha (appelfsha256); the dump's prefix says this build or not
    RUN_SHA = "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90"

    def info_with(self, sha):
        return {"device": dict(self.INFO["device"], appelfsha256=sha)}

    def test_dump_of_this_build(self):
        _, s = oc.coredump_age("A1B2C3D4E", self.crashlog("a1b2c3d4"), self.info_with(self.RUN_SHA))
        self.assertIn("dump of this build", s)

    def test_dump_of_an_earlier_build(self):
        _, s = oc.coredump_age("ffff00001", self.crashlog("", available=False), self.info_with(self.RUN_SHA))
        self.assertIn("dump of an earlier build", s)

    def test_build_unknown_without_the_running_sha(self):   # firmware before TASK-1983: no appelfsha256 field
        _, s = oc.coredump_age("a1b2c3d4e", self.crashlog("a1b2c3d4"), self.INFO)
        self.assertNotIn("build", s.replace("running firmware", ""))
        self.assertEqual(oc.dump_build("a1b2c3d4e", ""), "")
        self.assertEqual(oc.dump_build("", self.RUN_SHA), "")

    def test_fetch_line_names_the_build(self):
        _, line, _ = self.fetch(200, crashlog=self.crashlog("a1b2c3d4"), info=self.info_with(self.RUN_SHA))
        self.assertIn("dump of this build", line)

    def test_skip_flag_and_call_site(self):
        self.assertTrue(oc.build_parser().parse_args(["--skip-coredump"]).skip_coredump)
        self.assertFalse(oc.build_parser().parse_args([]).skip_coredump)


def pid_alive(pid):
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, 0, pid)
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().split()[2] != "Z"
    except OSError:
        return True


# ---- TASK-1677: the MQTT broker comes from the gateway, not from typing ------

class FakeSettingsGateway:
    """Serves GET /api/v2/settings in the firmware's shape: {"settings":{"<name>":{"value":...}}}."""

    def __init__(self, status=200, broker="192.168.2.101", port=1884, user="otgw", enable=True):
        gw = self
        self.hits = 0

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path != "/api/v2/settings":
                    self.send_response(404)
                    self.end_headers()
                    return
                gw.hits += 1
                body = json.dumps({"settings": {
                    "mqttenable": {"value": enable, "type": "b"},
                    "mqttbroker": {"value": broker, "type": "s", "maxlen": 32},
                    "mqttbrokerport": {"value": port, "type": "i", "min": 0, "max": 65535},
                    "mqttuser": {"value": user, "type": "s", "maxlen": 32},
                    "mqttpasswd": {"value": "password=8", "type": "p", "maxlen": 100},
                }}).encode() if status == 200 else b'{"error":"unauthorized"}'
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class GatewayBrokerCase(unittest.TestCase):
    """A field capture had an empty MQTT stream: the broker was typed as 192.168.1.101 while the
    gateway published to 192.168.2.101. The tool now takes host, port and user from the gateway."""

    def resolve(self, gw, extra=(), saved=None):
        parser = oc.build_parser()
        args = parser.parse_args(oc.normalize_argv(["--device", "127.0.0.1", "--http-port", str(gw.port),
                                                    "--no-prompt", *extra]))
        out = io.StringIO()
        with mock.patch.object(oc, "load_settings", return_value=dict(saved or {})), \
                mock.patch.object(oc, "interactive", return_value=False), \
                contextlib.redirect_stdout(out):
            oc.resolve_inputs(args, parser)
        return args, out.getvalue()

    def test_gateway_broker_replaces_a_saved_typo(self):
        gw = FakeSettingsGateway()
        self.addCleanup(gw.close)
        args, out = self.resolve(gw, saved={"BrokerHost": "192.168.1.101", "Username": "someone"})
        self.assertEqual(args.broker, "192.168.2.101")
        self.assertEqual(args.broker_port, 1884)
        self.assertEqual(args.username, "otgw")
        self.assertIn("192.168.2.101:1884", out)

    def test_typed_broker_that_differs_is_reported(self):
        gw = FakeSettingsGateway()
        self.addCleanup(gw.close)
        args, out = self.resolve(gw, extra=["--broker", "192.168.1.101"])
        self.assertEqual(args.broker, "192.168.1.101")   # an explicit command-line value is kept
        self.assertIn("differs from the gateway", out)
        self.assertIn("192.168.2.101", out)

    def test_mqtt_off_on_the_gateway_skips_the_stream(self):
        gw = FakeSettingsGateway(enable=False)
        self.addCleanup(gw.close)
        args, out = self.resolve(gw, saved={"BrokerHost": "192.168.1.101"})
        self.assertEqual(args.broker, "")
        self.assertIn("MQTT is off on the gateway", out)

    def test_unauthorized_falls_back_with_a_message(self):
        gw = FakeSettingsGateway(status=401)
        self.addCleanup(gw.close)
        args, out = self.resolve(gw, extra=["--broker", "10.0.0.5"])
        self.assertEqual(args.broker, "10.0.0.5")
        self.assertIn("could not read the MQTT settings from the gateway", out)
        self.assertIn("401", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
