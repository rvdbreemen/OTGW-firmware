#!/usr/bin/env python3
"""TASK-3219: the settings restore of flash_otgw.sh --migrate survives a unit that is not settled yet.

Bench .63, 2026-12-03 (OTGW-field-data/bench-63/2026-12-03_layout_migration): right after "Unit is back" the settings.ini
upload failed once, and once it was accepted but the unit came up on defaults. The old restore took one answer of
device/info as "ready", uploaded once without retry, and compared only after the reboot.

The real flash_otgw.sh runs from a temporary copy against a fake unit (a threaded HTTP server on 127.0.0.1) with a fake
esptool that tells the unit "flashed" (the unit then answers with defaults, as after a migration). Scenarios:
  flaky_503     the first uploads answer 503
  flaky_409     the first uploads answer 409
  reset         the first uploads are cut (connection closed without an answer)
  flapping      device/info answers, but the bootcount moves twice (the unit resets again after its first answer)
  loses_file    the upload is accepted, but the first reboot brings back defaults (stepA on .63)
  always_503    every upload fails: the tool stops, says so, and prints the exact hand command
OTGW_FLASH_SH=<old flash_otgw.sh> runs the same scenarios against another copy (old-vs-fix: red on the script from before).
Run: python tests/test_flash_migrate_restore_retry.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gitbash import find_bash  # noqa: E402
from test_flash_otgw_sh_update import partition_table  # noqa: E402

SCRIPT = Path(os.environ.get("OTGW_FLASH_SH", REPO / "flash_otgw.sh"))
BASH = find_bash()

SAVED = ('{\n  "hostname": "unit-a",\n  "MQTTbroker": "10.0.0.5",\n  "SATcoefficient": 1.50,\n'
         '  "sat_onboarded": true\n}\n')
DEFAULTS = '{\n  "hostname": "OTGW2",\n  "MQTTbroker": "",\n  "SATcoefficient": 2.00,\n  "sat_onboarded": false\n}\n'

FAKE_ESPTOOL = r"""#!/usr/bin/env bash
case " $* " in
  *" read_flash "*) cp "$FAKE_TABLE" "${@: -1}" ;;
  *" read_mac "*) echo "Serial port /dev/null"; echo "MAC: 10:20:ba:21:b4:f8" ;;
  *" write_flash "*) curl -s -o /dev/null "http://$FAKE_UNIT/__flashed" ;;
esac
exit 0
"""


class Unit:
    def __init__(self, scenario):
        self.scenario = scenario
        self.settings = SAVED
        self.flashed = False
        self.bootcount = 7
        self.fail_uploads = {"flaky_503": 2, "flaky_409": 2, "reset": 2, "always_503": 999}.get(scenario, 0)
        self.flaps = 2 if scenario == "flapping" else 0
        self.lose_on_reboot = scenario == "loses_file"
        self.down_next = 0
        self.uploads = []
        self.lock = threading.Lock()


def make_handler(unit):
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
            with unit.lock:
                if self.path == "/__flashed":
                    unit.flashed = True
                    unit.settings = DEFAULTS
                    unit.bootcount += 1
                    return self.send(200)
                if self.path == "/ReBoot" and unit.scenario == "power_cut":   # TASK-3709: a DIYLESS board refuses
                    unit.reboot_refused = True
                    return self.send(409, b"This board cannot restart from the web page.")
                if self.path == "/ReBoot":
                    unit.bootcount += 1
                    unit.down_next = 1
                    if unit.lose_on_reboot:
                        unit.settings = DEFAULTS
                        unit.lose_on_reboot = False
                    return self.send(200)
                if self.path == "/api/v2/device/info":
                    if unit.down_next:
                        unit.down_next -= 1
                        return self.send(503)
                    if unit.flashed and unit.flaps:
                        unit.flaps -= 1
                        unit.bootcount += 1
                        unit.settings = DEFAULTS   # a settling boot of the fresh filesystem rewrites the defaults
                    return self.send(200, ('{"bootcount": %d, "macaddress": "10:20:BA:21:B4:F8"}' % unit.bootcount).encode(), "application/json")
                if self.path == "/settings.ini":
                    return self.send(200, unit.settings.encode(), "application/json")
            self.send(404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(n)
            with unit.lock:
                if not self.path.startswith("/upload"):
                    return self.send(404)
                if unit.flashed and unit.fail_uploads:
                    unit.fail_uploads -= 1
                    if unit.scenario == "reset":
                        self.close_connection = True
                        self.connection.close()
                        return
                    return self.send(409 if unit.scenario == "flaky_409" else 503)
                data = body.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0].decode()
                unit.uploads.append(self.path)
                if "filename=\"settings.ini\"" in body.decode(errors="replace"):
                    unit.settings = data
                self.send_response(303)
                self.send_header("Location", "/FSexplorer.html")
                self.send_header("Content-Length", "0")
                self.end_headers()
    return H


@unittest.skipUnless(BASH, "bash not found")
class MigrateRestore(unittest.TestCase):
    def run_scenario(self, scenario):
        unit = Unit(scenario)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(unit))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        tmp = Path(tempfile.mkdtemp(prefix="restore-"))
        try:
            shutil.copy(SCRIPT, tmp / "flash_otgw.sh")
            tools = tmp / "tools" / "esptool"
            tools.mkdir(parents=True)
            (tools / "esptool").write_text(FAKE_ESPTOOL, encoding="utf-8", newline="\n")
            (tools / "esptool").chmod(0o755)
            first = tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234-migrate-0x0.bin"
            first.write_bytes(b"x")
            (tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234-migrate-rest.bin").write_bytes(b"y")
            host = "127.0.0.1:%d" % srv.server_address[1]
            env = dict(os.environ, FAKE_UNIT=host, NO_COLOR="1", OTGW_RESTORE_POLL_GAP="0", OTGW_RESTORE_BACKOFF="0 0 0 0",
                       OTGW_RESTORE_DOWN_WAIT="2", OTGW_RESTORE_POLL_STEP="0")
            r = subprocess.run([BASH, (tmp / "flash_otgw.sh").as_posix(), "--migrate", "--host", host, "--port", "/dev/null",
                                "--bin", first.as_posix()], capture_output=True, text=True, env=env, cwd=str(tmp), timeout=180)
            return r.returncode, r.stdout + r.stderr, unit
        finally:
            srv.shutdown()
            shutil.rmtree(tmp, ignore_errors=True)

    def assertRestored(self, scenario):
        rc, out, unit = self.run_scenario(scenario)
        self.assertEqual(rc, 0, out)
        self.assertEqual(unit.settings, SAVED, "the unit did not end on the saved settings:\n" + out)
        self.assertIn("Settings restored and verified", out)
        self.assertIn("Firmware updates now work over WiFi", out)   # TASK-3709: a board that may restart keeps this text
        self.assertNotIn("power cut", out)
        return out

    def test_baseline_a_settled_unit_is_restored(self):
        self.assertRestored("baseline")

    def test_uploads_answered_503_are_retried(self):
        out = self.assertRestored("flaky_503")
        self.assertIn("attempt 1 failed", out)

    def test_uploads_answered_409_are_retried(self):
        out = self.assertRestored("flaky_409")
        self.assertIn("HTTP 409", out)

    def test_uploads_cut_by_a_reset_are_retried(self):
        self.assertRestored("reset")

    def test_a_unit_that_resets_again_after_its_first_answer_is_waited_for(self):
        self.assertRestored("flapping")

    def test_defaults_after_the_reboot_are_not_silent_the_restore_runs_again(self):
        out = self.assertRestored("loses_file")
        self.assertIn("did not hold", out)

    def test_a_restore_that_cannot_be_done_stops_loudly_with_the_hand_command(self):
        rc, out, unit = self.run_scenario("always_503")
        self.assertNotEqual(rc, 0, out)
        self.assertIn("NOT restored", out)
        self.assertIn("curl -F", out)
        self.assertIn("/upload?path=/", out)
        self.assertIn("/ReBoot", out)

    def test_a_board_that_needs_a_power_cut_is_told_so(self):   # TASK-3709
        rc, out, unit = self.run_scenario("power_cut")
        self.assertEqual(rc, 0, out)
        self.assertEqual(unit.settings, SAVED, out)
        self.assertIn("after a power cut", out)
        self.assertNotIn("Settings restored and verified", out)   # nothing restarted, so nothing is claimed as verified
        self.assertNotIn("now work over WiFi", out)
        self.assertNotIn("did not hold", out)


@unittest.skipUnless(BASH, "bash not found")
class UpdateKeepsSettings(unittest.TestCase):
    """TASK-3709: the same restore serves --update with --host, so the power cut is told there too, in update words."""

    def run_update(self, scenario):
        unit = Unit(scenario)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(unit))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        tmp = Path(tempfile.mkdtemp(prefix="updkeep-"))
        try:
            shutil.copy(SCRIPT, tmp / "flash_otgw.sh")
            tools = tmp / "tools" / "esptool"
            tools.mkdir(parents=True)
            (tools / "esptool").write_text(FAKE_ESPTOOL, encoding="utf-8", newline="\n")
            (tools / "esptool").chmod(0o755)
            app = tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234.ino.bin"
            app.write_bytes(b"\xe9app")
            fs = tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234.littlefs.bin"
            fs.write_bytes(b"fs")
            table = tmp / "table.bin"
            table.write_bytes(partition_table("safeboot3"))
            host = "127.0.0.1:%d" % srv.server_address[1]
            env = dict(os.environ, FAKE_UNIT=host, FAKE_TABLE=table.as_posix(), NO_COLOR="1", OTGW_RESTORE_POLL_GAP="0",
                       OTGW_RESTORE_BACKOFF="0 0 0 0", OTGW_RESTORE_DOWN_WAIT="2", OTGW_RESTORE_POLL_STEP="0")
            r = subprocess.run([BASH, (tmp / "flash_otgw.sh").as_posix(), "--update", "--host", host, "--port", "/dev/null",
                                "--app", app.as_posix(), "--fs", fs.as_posix()],
                               capture_output=True, text=True, env=env, cwd=str(tmp), timeout=180)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertEqual(unit.settings, SAVED, out)
            self.assertIn("Update done", out)
            self.assertNotIn("Migration done", out)
            return out
        finally:
            srv.shutdown()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_board_that_restarts_gets_no_power_cut_text(self):
        self.assertNotIn("power cut", self.run_update("baseline"))

    def test_a_board_that_needs_a_power_cut_is_told_so(self):
        self.assertIn("remove the power for 10 seconds", self.run_update("power_cut"))


BAT = REPO / "flash_otgw.bat"


@unittest.skipUnless(os.name == "nt" and shutil.which("curl.exe") and shutil.which("powershell"), "needs Windows curl.exe and powershell")
class BatMigrateRestore(unittest.TestCase):
    """The same scenarios for flash_otgw.bat: the real :migrate_restore .. :summary_migrate region runs in a harness."""

    def run_scenario(self, scenario, unit_mac="10:20:BA:21:B4:F8"):
        text = Path(os.environ.get("OTGW_FLASH_BAT", BAT)).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        region = text[text.index("\n:migrate_restore\n") + 1:text.index("\n:summary_migrate\n") + 1]
        if "\n:read_host_mac\n" in text:   # TASK-3789: the restore checks which unit answers; that subroutine is elsewhere in the file
            region += "exit /b 0\n" + text[text.index("\n:read_host_mac\n") + 1:text.index("\n:verify_usb_mac\n") + 1]
        if "call :use_unit_ip" in region:   # TASK-4015: the restore looks up the IP address of a name first; also elsewhere in the file
            region += "exit /b 0\n" + text[text.index("\n:use_unit_ip\n") + 1:text.index("\n:confirm_erase\n") + 1]
        unit = Unit(scenario)
        unit.flashed = True            # the harness starts after the flash: the unit answers with defaults
        unit.settings = DEFAULTS
        unit.bootcount += 1
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(unit))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        tmp = Path(tempfile.mkdtemp(prefix="restorebat-"))
        try:
            backup = tmp / "backup"
            backup.mkdir()
            (backup / "settings.ini").write_bytes(SAVED.encode())
            harness = ("@echo off\nsetlocal enabledelayedexpansion\n"
                       'set "ARG_HOST=127.0.0.1:%d"\nset "BACKUP_DIR=%s"\nset "CURL_AUTH="\nset "MIGRATE_KEEP_FILES="\n'
                       'set "ARG_PASSWORD="\nset "UNIT_MAC=%s"\n'
                       "call :migrate_restore\nexit /b !ERRORLEVEL!\n\n" % (srv.server_address[1], backup, unit_mac)) + region
            (tmp / "harness.bat").write_text(harness.replace("\n", "\r\n"), encoding="utf-8", newline="")
            env = dict(os.environ, OTGW_RESTORE_GAP="0", OTGW_RESTORE_STEP="0", OTGW_RESTORE_BACKOFF="0 0 0 0 0")
            r = subprocess.run(["cmd", "/c", str(tmp / "harness.bat")], capture_output=True, text=True, env=env, cwd=str(tmp), timeout=240)
            return r.returncode, r.stdout + r.stderr, unit
        finally:
            srv.shutdown()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_settled_unit_is_restored(self):
        rc, out, unit = self.run_scenario("baseline")
        self.assertEqual(rc, 0, out)
        self.assertEqual(unit.settings, SAVED, out)

    def test_another_unit_at_the_address_gets_no_settings(self):   # TASK-3789
        rc, out, unit = self.run_scenario("baseline", unit_mac="10:20:BA:00:00:01")
        self.assertNotEqual(rc, 0, out)
        self.assertIn("is a different one", out)
        self.assertEqual((unit.uploads, unit.settings), ([], DEFAULTS), out)

    def test_uploads_answered_503_are_retried(self):
        rc, out, unit = self.run_scenario("flaky_503")
        self.assertEqual(rc, 0, out)
        self.assertEqual(unit.settings, SAVED, out)
        self.assertIn("attempt 1 failed", out)

    def test_defaults_after_the_reboot_are_not_silent_the_restore_runs_again(self):
        rc, out, unit = self.run_scenario("loses_file")
        self.assertEqual(rc, 0, out)
        self.assertEqual(unit.settings, SAVED, out)
        self.assertIn("did not hold", out)

    def test_a_unit_that_resets_again_after_its_first_answer_is_waited_for(self):
        rc, out, unit = self.run_scenario("flapping")
        self.assertEqual(rc, 0, out)
        self.assertEqual(unit.settings, SAVED, out)

    def test_a_restore_that_cannot_be_done_stops_loudly_with_the_hand_command(self):
        rc, out, unit = self.run_scenario("always_503")
        self.assertNotEqual(rc, 0, out)
        self.assertIn("NOT restored", out)
        self.assertIn("curl.exe -F", out)
        self.assertIn("/ReBoot", out)

    def test_a_board_that_needs_a_power_cut_is_told_so(self):   # TASK-3709
        rc, out, unit = self.run_scenario("power_cut")
        self.assertEqual(rc, 0, out)
        self.assertEqual(unit.settings, SAVED, out)
        self.assertIn("after a power cut", out)
        # flash_otgw.bat prints "restored and verified" at its read-back before the reboot, on every board: the power cut must be said after it
        self.assertGreater(out.rfind("after a power cut"), out.rfind("Settings restored and verified"), out)
        self.assertNotIn("did not hold", out)


@unittest.skipUnless(os.name == "nt", "needs cmd")
class BatMigrateClosingText(unittest.TestCase):
    """TASK-3709: the real :done_migrate block of flash_otgw.bat, with and without the power cut."""

    def closing(self, power_cut):
        text = Path(os.environ.get("OTGW_FLASH_BAT", BAT)).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        region = text[text.index("\n:done_migrate\n") + 1:text.index("\n:add_bin\n") + 1]
        with tempfile.TemporaryDirectory(prefix="donebat-") as tmp:
            harness = ('@echo off\nsetlocal enabledelayedexpansion\nset "ARG_NOBACKUP=0"\nset "BACKUP_DIR=x"\n'
                       'set "POWER_CUT=%s"\ncall :done_migrate\nexit /b !ERRORLEVEL!\n\n' % power_cut) + region
            path = Path(tmp) / "harness.bat"
            path.write_text(harness.replace("\n", "\r\n"), encoding="utf-8", newline="")
            r = subprocess.run(["cmd", "/c", str(path)], capture_output=True, text=True, cwd=tmp, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Migration done", r.stdout)
        self.assertIn("Saved settings: x", r.stdout)
        return r.stdout

    def test_a_board_that_restarts_is_told_that_wifi_updates_work(self):
        out = self.closing("")
        self.assertIn("work over WiFi through the /update page", out)
        self.assertNotIn("power cut", out)

    def test_a_board_that_needs_a_power_cut_is_not_told_so(self):
        out = self.closing("1")
        self.assertIn("remove the power for 10 seconds", out)
        self.assertIn("not over WiFi", out)
        self.assertNotIn("/update page", out)


@unittest.skipUnless(os.name == "nt", "needs cmd")
class BatUpdateClosingText(unittest.TestCase):
    """TASK-3709: the real :done_update block of flash_otgw.bat, with and without the power cut."""

    def closing(self, power_cut):
        text = Path(os.environ.get("OTGW_FLASH_BAT", BAT)).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        region = text[text.index("\n:done_update\n") + 1:text.index("\n:done_factory\n") + 1]
        with tempfile.TemporaryDirectory(prefix="donebat-") as tmp:
            harness = ('@echo off\nsetlocal enabledelayedexpansion\nset "KEEP_SETTINGS=1"\nset "BACKUP_DIR=x"\n'
                       'set "POWER_CUT=%s"\ncall :done_update\nexit /b !ERRORLEVEL!\n\n' % power_cut) + region
            path = Path(tmp) / "harness.bat"
            path.write_text(harness.replace("\n", "\r\n"), encoding="utf-8", newline="")
            r = subprocess.run(["cmd", "/c", str(path)], capture_output=True, text=True, cwd=tmp, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Settings kept", r.stdout)
        return r.stdout

    def test_the_power_cut_is_named_only_for_such_a_board(self):
        self.assertNotIn("power cut", self.closing(""))
        self.assertIn("remove the power for 10 seconds", self.closing("1"))


if __name__ == "__main__":
    unittest.main()
