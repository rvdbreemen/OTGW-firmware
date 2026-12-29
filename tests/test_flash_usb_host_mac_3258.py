#!/usr/bin/env python3
"""TASK-3258: flash_otgw --migrate --host <ip> never writes to a USB board whose MAC is not the host's.

Incident 2026-12-04 18:04: two ESP32 boards on USB, the tool took the first one (COM8 = .63) while the settings came from
host .76; the USB write went to the wrong unit and was cut at 42 %. Now, with --host, the tool reads the host MAC
(GET /api/v2/device/info, "macaddress") and the MAC of the board esptool picks (`read_mac`), and refuses before any write when

  - the host MAC cannot be read,
  - esptool reports more than one candidate port and no --port was given,
  - the two MACs differ.

When they match, the write is pinned to the verified port (`--port <port>`), so it cannot go to another board.

The real flash_otgw.sh runs from a temporary copy against a fake unit (threaded HTTP server on 127.0.0.1) with a fake esptool
that logs its arguments (FAKE_LOG) and prints what a real esptool 4.8 prints for `read_mac`: "Found N serial ports...",
"Serial port <port>", "MAC: <mac>". OTGW_FLASH_SH=<old flash_otgw.sh> runs the same scenarios on another copy (old-vs-fix).
Run: python tests/test_flash_usb_host_mac_3258.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gitbash import find_bash  # noqa: E402

SCRIPT = Path(os.environ.get("OTGW_FLASH_SH", REPO / "flash_otgw.sh"))
BASH = find_bash()

HOST_MAC = "10:20:BA:21:B4:F8"
HOST_ETH_MAC = "12:20:BA:21:B4:F8"   # chip MAC with the locally-administered bit 0x02
OTHER_MAC = "10:20:BA:21:B5:0C"
SAVED = '{\n  "hostname": "unit-a",\n  "SATcoefficient": 1.50\n}\n'

FAKE_ESPTOOL = r"""#!/usr/bin/env bash
echo "$*" >> "$FAKE_LOG"
case " $* " in
  *" read_mac "*)
    [ "${FAKE_NPORTS:-1}" != "0" ] && case " $* " in *" --port-filter "*) echo "Found ${FAKE_NPORTS:-1} serial ports..." ;; esac
    echo "Serial port ${FAKE_PORT:-COM8}"
    echo "Connecting...."
    echo "Chip is ESP32-S3 (QFN56) (revision v0.2)"
    echo "MAC: ${FAKE_MAC}"
    [ -n "$FAKE_UNIT" ] && curl -s -o /dev/null "http://$FAKE_UNIT/__reset"   # a real read_mac resets the board
    ;;
  *" write_flash "*) curl -s -o /dev/null "http://$FAKE_UNIT/__flashed" ;;
esac
exit 0
"""


def make_handler(state):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body=b"", ctype="text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/__flashed":
                state["flashed"] = True
                return self.send(200)
            if self.path == "/__reset":
                state["down_until"] = time.monotonic() + state.get("reset_s", 0.0)
                return self.send(200)
            if self.path in ("/settings.ini", "/api/v2/device/info") and time.monotonic() < state.get("down_until", 0.0):
                return self.send(503)   # the unit is rebooting after the reset: it refuses until it is back
            if self.path == "/api/v2/device/info":
                body = '{"bootcount": 7%s}' % (', "macaddress": "%s"' % state["mac"] if state["mac"] else "")
                return self.send(200, body.encode(), "application/json")
            if self.path == "/settings.ini":
                return self.send(200, SAVED.encode(), "application/json")
            self.send(404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0"))
            self.rfile.read(n)
            self.send_response(303)
            self.send_header("Location", "/FSexplorer.html")
            self.send_header("Content-Length", "0")
            self.end_headers()
    return H


@unittest.skipUnless(BASH, "bash not found")
class UsbBoardIsHost(unittest.TestCase):
    def run_tool(self, usb_mac, nports=1, port="COM8", host_mac=HOST_MAC, explicit_port=None, script=SCRIPT, reset_s=0.0):
        state = {"flashed": False, "mac": host_mac, "reset_s": reset_s}
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        tmp = Path(tempfile.mkdtemp(prefix="usbmac-"))
        try:
            shutil.copy(script, tmp / "flash_otgw.sh")
            tools = tmp / "tools" / "esptool"
            tools.mkdir(parents=True)
            (tools / "esptool").write_text(FAKE_ESPTOOL, encoding="utf-8", newline="\n")
            (tools / "esptool").chmod(0o755)
            first = tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234-migrate-0x0.bin"
            first.write_bytes(b"x")
            (tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234-migrate-rest.bin").write_bytes(b"y")
            host = "127.0.0.1:%d" % srv.server_address[1]
            log = tmp / "esptool.log"
            env = dict(os.environ, FAKE_UNIT=host, FAKE_LOG=log.as_posix(), FAKE_MAC=usb_mac, FAKE_NPORTS=str(nports), FAKE_PORT=port,
                       NO_COLOR="1", OTGW_RESTORE_POLL_GAP="0", OTGW_RESTORE_BACKOFF="0 0 0 0", OTGW_RESTORE_DOWN_WAIT="1",
                       OTGW_RESTORE_POLL_STEP="0")
            cmd = [BASH, (tmp / "flash_otgw.sh").as_posix(), "--migrate", "--host", host, "--bin", first.as_posix()]
            if explicit_port:
                cmd += ["--port", explicit_port]
            r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=str(tmp), timeout=180)
            calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
            writes = [c for c in calls if " write_flash " in " %s " % c]
            return r.returncode, r.stdout + r.stderr, writes, state

        finally:
            srv.shutdown()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_backup_is_taken_before_read_mac_resets_the_board(self):
        # bench 2026-12-04: read_mac resets the board and the unit refuses HTTP for ~10 s; the backup right after it stopped the migration
        rc, out, writes, state = self.run_tool(HOST_MAC, reset_s=0.6)
        self.assertNotIn("Could not download settings.ini", out, out)
        self.assertEqual(len(writes), 1, out)
        self.assertLess(out.index("Saving settings from"), out.index("Checking that the USB board"), "the backup must come before the MAC check: " + out)

    def test_a_board_with_another_mac_is_refused_before_any_write(self):
        rc, out, writes, state = self.run_tool(OTHER_MAC)
        self.assertEqual(writes, [], "a write went to the wrong board:\n" + out)
        self.assertFalse(state["flashed"], out)
        self.assertNotEqual(rc, 0, out)
        self.assertIn(OTHER_MAC.lower(), out.lower(), "the message must name the USB MAC:\n" + out)
        self.assertIn(HOST_MAC.lower(), out.lower(), "the message must name the host MAC:\n" + out)
        self.assertIn("COM8", out, out)

    def test_more_than_one_candidate_port_without_port_is_refused_before_any_write(self):
        rc, out, writes, state = self.run_tool(HOST_MAC, nports=2)
        self.assertEqual(writes, [], "a write happened with two candidate ports and no --port:\n" + out)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("--port", out)
        self.assertIn("2", out)

    def test_a_matching_board_is_flashed_on_the_verified_port(self):
        rc, out, writes, state = self.run_tool(HOST_MAC.lower())          # esptool prints the MAC in lower case
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(writes), 1, out)
        self.assertIn("--port COM8", writes[0], "the write must be pinned to the verified port: " + writes[0])
        self.assertNotIn("--port-filter", writes[0], writes[0])

    def test_a_board_with_the_derived_ethernet_mac_is_the_same_unit(self):
        # On the cable device/info returns the derived Ethernet MAC; esptool reads the chip MAC.
        rc, out, writes, state = self.run_tool(HOST_MAC, host_mac=HOST_ETH_MAC)
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(writes), 1, out)

    def test_an_explicit_port_with_the_matching_mac_still_flashes(self):
        rc, out, writes, state = self.run_tool(HOST_MAC, explicit_port="COM9", port="COM9", nports=0)
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(writes), 1, out)
        self.assertIn("--port COM9", writes[0])

    def test_an_explicit_port_with_another_mac_is_refused(self):
        rc, out, writes, state = self.run_tool(OTHER_MAC, explicit_port="COM9", port="COM9", nports=0)
        self.assertEqual(writes, [], out)
        self.assertNotEqual(rc, 0, out)

    def test_a_host_that_does_not_report_its_mac_is_refused(self):
        rc, out, writes, state = self.run_tool(HOST_MAC, host_mac=None)
        self.assertEqual(writes, [], out)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("macaddress", out)


BAT = Path(os.environ.get("OTGW_FLASH_BAT", REPO / "flash_otgw.bat"))


@unittest.skipUnless(os.name == "nt" and shutil.which("curl.exe") and shutil.which("powershell"), "needs Windows curl.exe and powershell")
class BatUsbBoardIsHost(unittest.TestCase):
    """The same refusals for flash_otgw.bat: the real script under cmd.exe with a fake esptool.exe (tests/flash_tool_fakes.py)."""

    @classmethod
    def setUpClass(cls):
        from flash_tool_fakes import fake_esptool_exe
        cls.fake = Path(tempfile.mkdtemp(prefix="fakeesptool-")) / "esptool.exe"
        if not fake_esptool_exe(cls.fake):
            raise unittest.SkipTest("csc.exe not found: no fake esptool.exe")

    def run_tool(self, usb_mac, nports=1, port="COM8", host_mac=HOST_MAC, explicit_port=None, reset_s=0.0):
        from flash_tool_fakes import CMD, run_cmd
        state = {"flashed": False, "mac": host_mac, "reset_s": reset_s}
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        tmp = Path(tempfile.mkdtemp(prefix="usbmacbat-"))
        try:
            shutil.copy(BAT, tmp / "flash_otgw.bat")
            tools = tmp / "tools" / "esptool"
            tools.mkdir(parents=True)
            shutil.copy(self.fake, tools / "esptool.exe")
            first = tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234-migrate-0x0.bin"
            first.write_bytes(b"x")
            (tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234-migrate-rest.bin").write_bytes(b"y")
            host = "127.0.0.1:%d" % srv.server_address[1]
            log = tmp / "esptool.log"
            env = {"FAKE_LOG": str(log), "FAKE_MAC": usb_mac, "FAKE_NPORTS": str(nports), "FAKE_PORT": port, "FAKE_UNIT": host,
                   "OTGW_RESTORE_GAP": "0", "OTGW_RESTORE_STEP": "0", "OTGW_RESTORE_BACKOFF": "0 0 0 0 0"}
            extra = (" --port " + explicit_port) if explicit_port else ""
            cmdline = f'"{CMD}" /d /c ""{tmp / "flash_otgw.bat"}" --board esp32 --migrate --host {host} --bin "{first}"{extra}"'
            rc, out = run_cmd(cmdline, str(tmp), stdin_bytes=b"", env_extra=env, timeout=240)
            calls = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.exists() else []
            writes = [c for c in calls if " write_flash " in " %s " % c]
            return rc, out, writes, state
        finally:
            srv.shutdown()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_backup_is_taken_before_read_mac_resets_the_board(self):
        rc, out, writes, state = self.run_tool(HOST_MAC, reset_s=0.6)
        self.assertNotIn("Could not download settings.ini", out, out)
        self.assertLess(out.index("Saving settings from"), out.index("Checking that the USB board"), "the backup must come before the MAC check: " + out)

    def test_a_board_with_another_mac_is_refused_before_any_write(self):
        rc, out, writes, state = self.run_tool(OTHER_MAC)
        self.assertEqual(writes, [], "a write went to the wrong board: " + out)
        self.assertNotEqual(rc, 0, out)
        self.assertIn(OTHER_MAC.lower(), out.lower(), out)
        self.assertIn(HOST_MAC.lower(), out.lower(), out)
        self.assertIn("COM8", out, out)

    def test_more_than_one_candidate_port_without_port_is_refused_before_any_write(self):
        rc, out, writes, state = self.run_tool(HOST_MAC, nports=2)
        self.assertEqual(writes, [], out)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("--port", out)

    def test_a_board_with_the_derived_ethernet_mac_is_the_same_unit(self):
        rc, out, writes, state = self.run_tool(HOST_MAC, host_mac=HOST_ETH_MAC)
        self.assertIn("USB board on COM8 is the unit at", out, out)
        self.assertNotIn("different board", out, out)

    def test_a_matching_board_passes_the_check_and_the_write_is_pinned(self):
        # The fake unit has a host:port name; the real backup folder is named after the host and a colon is not a legal folder
        # character on Windows, so the run stops at the backup (after the check) in this harness. The write line of the .sh test
        # shows the pin; here the check line must pass and nothing may be refused before the backup.
        rc, out, writes, state = self.run_tool(HOST_MAC.lower())
        self.assertIn("USB board on COM8 is the unit at", out, out)
        self.assertIn("the write is pinned to this port", out, out)
        self.assertNotIn("different board", out, out)
        self.assertNotIn("candidate USB ports", out, out)

    def test_an_explicit_port_with_another_mac_is_refused(self):
        rc, out, writes, state = self.run_tool(OTHER_MAC, explicit_port="COM9", port="COM9", nports=0)
        self.assertEqual(writes, [], out)
        self.assertNotEqual(rc, 0, out)

    def test_a_host_that_does_not_report_its_mac_is_refused(self):
        rc, out, writes, state = self.run_tool(HOST_MAC, host_mac=None)
        self.assertEqual(writes, [], out)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("macaddress", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
