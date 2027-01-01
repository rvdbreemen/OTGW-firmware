#!/usr/bin/env python3
"""TASK-3789: a flash that failed half way says where the settings are, and the next run finishes it with the settings from before.

The real flash_otgw.sh and flash_otgw.bat run from a temporary copy against a fake unit (HTTP on 127.0.0.1). The fake esptool is a
small client: it sends its arguments to the fake unit, which decides the output, the exit code and what the write does to the unit.
So both scripts meet exactly the same unit. The unit has four states:

  firmware   answers everything
  updater    answers, but has no settings.ini and no device/info (firmware half written, the safeboot updater runs)
  noweb      runs, but its filesystem cannot be read: 200 and the HTML upload page on every path that is no API path
  dead       refuses every request (a read_mac or a reset does not bring it back)

`unfinished.txt` (MAC, address, start time) lies next to the saved settings from just before the write until the settings are back.
OTGW_FLASH_SH=<old flash_otgw.sh> and OTGW_FLASH_BAT=<old flash_otgw.bat> run the same cases against another copy (old-vs-fix).
Run: python tests/test_flash_unfinished_update_3789.py
"""
import base64
import datetime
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
from test_sat_pwm_override import compile_cpp  # noqa: E402

SCRIPT = Path(os.environ.get("OTGW_FLASH_SH", REPO / "flash_otgw.sh"))
BAT = Path(os.environ.get("OTGW_FLASH_BAT", REPO / "flash_otgw.bat"))
CMD = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "cmd.exe")
BASH = find_bash()

MAC = "10:20:BA:00:00:01"
OTHER_MAC = "10:20:BA:00:00:02"
ETH_MAC = "12:20:BA:00:00:01"         # what the same unit gives on a network cable: the chip MAC with bit 0x02 set
OTHER_ETH_MAC = "12:20:BA:00:00:02"
SAVED = ('{\n  "hostname": "unit-a",\n  "MQTTbroker": "broker-of-the-user",\n  "SATcoefficient": 1.50,\n'
         '  "sat_onboarded": true\n}\n')
DEFAULTS = '{\n  "hostname": "OTGW2",\n  "MQTTbroker": "",\n  "SATcoefficient": 2.00,\n  "sat_onboarded": false\n}\n'
STEM = "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234"

# The texts, word for word the same in both scripts (only the port example differs).
F1 = ["The write did not finish. The unit may not start now.", "Your settings are saved on this computer:", "To finish the update:",
      "1. Remove the USB cable and all other power for 10 seconds.", "2. Connect the unit again and run this tool again from this folder,",
      "with the same choices. It uses the saved settings above.", "Keep the folder until the update is done. It can contain passwords:", "do not share it."]
F2 = ["The write did not finish. The unit may not start now.",
      "This update does not touch the settings on the unit.",
      "Remove the USB cable and all other power for 10 seconds, connect the", "unit again and run this tool with the same choices."]
F3 = ["The write did not finish. The unit may not start now.", "No copy of the settings was saved: this choice resets them.",
      "Remove the USB cable and all other power for 10 seconds, connect the", "unit again and run this tool with the same choices."]
F4 = ["The factory reset did not finish. The unit may not start now.",
      "Remove the USB cable and all other power for 10 seconds, connect the", "unit again and run the factory reset again."]
CHECKS = ["Fails again?", "What to try, in this order:",   # the four steps of TASK-2967
          "1. Close other programs that use the serial port (OTmonitor, Arduino, a serial monitor).",
          "2. Use a USB data cable, not a charge-only cable.", "3. More than one board connected? Add --port {port} (",
          "4. Still failing? Add --baud 115200."]
R1 = ["Or run this tool again from this folder with the same choices: it uses", "the saved settings above."]
# 3 of the 4 keys: SATcoefficient back at its default 2.0 is no difference for a file from before SATcurvereset202 (TASK-3984).
S1 = ["did not finish (", "The settings from before that update are still saved:", "3 of them differ from the settings on the unit now.",
      "Settings you changed after 20", " are only on the unit.",
      "Which settings do you want to keep?", "1) The saved settings from before that update   (recommended)",
      "2) The settings that are on the unit now", "Q) Quit"]
S2 = ["The settings on the unit match the copy from the earlier update."]
S3 = ["The settings could not be read from the unit at", "The USB board is the unit of the update that did not finish (",
      "The settings on the unit cannot be read now, so they cannot be saved first.", "Settings you changed after 20", " will be lost.",
      "Put back the settings saved then? Type Y to go on:", "Using the settings saved then:"]
LATER = ["The saved settings are in:", "To put them back later, connect the unit with USB and run:",
         "--host <address of your unit>", "Add the other options you used now, for example --port."]
S4 = ["no terminal to ask which settings to keep. Nothing was written.", "Add --settings-from saved   the settings from before that update",
      "or  --settings-from unit    the settings on the unit now"]


UPLOAD_PAGE = b"<br>You first need to upload this file (from the filesystem build, .pio/data-staging):\n<ul>\n"    # FSexplorer.ino Helper


class Unit:
    def __init__(self, tmp):
        self.tmp = tmp
        self.state = "firmware"
        self.settings = SAVED
        self.usb_mac = MAC              # the board on the USB cable
        self.net_mac = MAC              # the unit that answers at the address
        self.net_mac_after = MAC        # the same, from the next write on
        self.files = {}                 # runtime files: path -> text
        self.no_pages = False           # settings.ini is there, the web pages are not: a missing file gives 200 and the upload page
        self.mac_misses_after = 0       # after the next write this many device/info answers have no MAC address
        self.mac_misses = 0
        self.fail = ""                  # the next write stops in: "app" (then the updater runs), "fs" (then nothing runs) or "web"
        self.fail_code = 2              # exit code of esptool for that write
        self.after_write = "firmware"   # state after a write that succeeds
        self.reject_uploads = False
        self.password = ""
        self.ports = 1
        self.booting = 0
        self.down_next = 0
        self.bootcount = 7
        self.esptool = []               # every esptool command line
        self.markers = []               # per write: {folder: text of unfinished.txt} at the moment the write starts
        self.uploads = 0
        self.lock = threading.Lock()

    def marker_files(self):
        return {p.parent.name: p.read_text(encoding="utf-8") for p in sorted((self.tmp / "backup").glob("*/unfinished.txt"))}

    def run_esptool(self, args):
        """-> (exit code, output)"""
        self.esptool.append(" ".join(args))
        if "read_mac" in args:
            self.booting = 1
            found = "Found %d serial ports\n" % self.ports if self.ports > 1 else ""
            return 0, found + "Serial port FAKE\nMAC: %s\n" % self.usb_mac.lower()
        if "read_flash" in args:
            self.booting = 1
            Path(args[-1]).write_bytes(partition_table("safeboot3"))
            return 0, ""
        if "write_flash" in args:
            self.markers.append(self.marker_files())
            if self.fail:
                self.state = {"app": "updater", "fs": "dead", "web": "noweb"}[self.fail]
                self.fail = ""
                return self.fail_code, "A fatal error occurred: Packet content transfer stopped\n"
            if {"0x350000", "0xE000", "-e"} & set(args):
                self.settings, self.files = DEFAULTS, {}
            self.state, self.net_mac = self.after_write, self.net_mac_after
            self.no_pages, self.mac_misses = False, self.mac_misses_after
            self.booting = 0
            self.bootcount += 1
        return 0, ""


def make_handler(unit):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body=b""):
            self.send_response(code)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def refused(self):
            """True when the request was answered with an error because of the state of the unit."""
            if unit.state == "dead" or unit.booting:
                unit.booting = max(0, unit.booting - 1)
                self.send(503)
                return True
            if unit.state == "updater":
                self.send(404)
                return True
            if unit.password:
                want = "Basic " + base64.b64encode(("admin:" + unit.password).encode()).decode()
                if self.headers.get("Authorization") != want:
                    self.send(401)
                    return True
            return False

        def do_GET(self):
            with unit.lock:
                if self.refused():
                    return None
                if self.path == "/ReBoot":
                    unit.bootcount += 1
                    unit.down_next = 1
                    return self.send(200)
                if self.path == "/api/v2/device/info":
                    if unit.down_next:
                        unit.down_next -= 1
                        return self.send(503)
                    mac = "" if unit.mac_misses else unit.net_mac
                    unit.mac_misses = max(0, unit.mac_misses - 1)
                    return self.send(200, ('{"bootcount": %d, "macaddress": "%s", "ipaddress": "127.0.0.1"}' % (unit.bootcount, mac)).encode())
                if unit.state == "noweb":
                    return self.send(200, UPLOAD_PAGE)
                if self.path in unit.files:
                    return self.send(200, unit.files[self.path].encode())
                if self.path == "/settings.ini":
                    return self.send(200, unit.settings.encode())
                if unit.no_pages:
                    return self.send(200, UPLOAD_PAGE)
                return self.send(404)

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            with unit.lock:
                if self.path == "/__esptool":
                    rc, out = unit.run_esptool([a for a in body.decode().split("\n") if a])
                    return self.send(200, ("%d\n%s" % (rc, out)).encode())
                if self.refused():
                    return None
                unit.uploads += 1
                if unit.reject_uploads:
                    return self.send(500)
                text = body.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0].decode()
                name = body.split(b'filename="', 1)[1].split(b'"', 1)[0].decode()
                if name == "settings.ini":
                    unit.settings = text
                else:
                    full = self.path.split("path=", 1)[1] + name
                    unit.files[full[1:] if full.startswith("//") else full] = text    # as FSexplorer.ino handleFileUpload
                return self.send(200)
    return H


FAKE_SH = r"""#!/usr/bin/env bash
for a in "$@"; do
  case "$a" in /*) command -v cygpath >/dev/null 2>&1 && a="$(cygpath -m "$a")" ;; esac   # the fake unit is a Windows program there
  printf '%s\n' "$a"
done > "$FAKE_DIR/args.txt"
curl -s -o "$FAKE_DIR/reply.txt" --data-binary "@$FAKE_DIR/args.txt" "http://$FAKE_UNIT/__esptool"
{ read -r rc; cat; } < "$FAKE_DIR/reply.txt"
exit "$rc"
"""

FAKE_CPP = r"""
#include <cstdio>
#include <cstdlib>
#include <string>
int main(int argc, char** argv) {
  std::string dir = getenv("FAKE_DIR"), unit = getenv("FAKE_UNIT"), args = dir + "\\args.txt", reply = dir + "\\reply.txt";
  FILE* f = fopen(args.c_str(), "wb");
  for (int i = 1; i < argc; i++) fprintf(f, "%s\n", argv[i]);
  fclose(f);
  system(("curl.exe -s -o \"" + reply + "\" --data-binary \"@" + args + "\" http://" + unit + "/__esptool").c_str());
  f = fopen(reply.c_str(), "rb");
  int rc = 99, c;
  if (!f || fscanf(f, "%d", &rc) != 1) return 99;
  fgetc(f);
  while ((c = fgetc(f)) != EOF) putchar(c);
  fclose(f);
  return rc;
}
"""

# powershell.exe first in the PATH: crashes in the check of the settings, runs the real one for everything else.
CRASH_PS_CPP = r"""
#include <windows.h>
#include <cstdlib>
#include <string>
int main() {
  if (getenv("CMP_A")) return -65536;
  std::string rest = GetCommandLineA();
  size_t at = rest[0] == '"' ? rest.find('"', 1) + 1 : rest.find(' ');
  std::string cmd = std::string("\"") + getenv("SystemRoot") + "\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\"" + rest.substr(at);
  STARTUPINFOA si = {sizeof(si)};
  PROCESS_INFORMATION pi;
  if (!CreateProcessA(NULL, &cmd[0], NULL, NULL, TRUE, 0, NULL, NULL, &si, &pi)) return 98;
  WaitForSingleObject(pi.hProcess, INFINITE);
  DWORD rc = 97;
  GetExitCodeProcess(pi.hProcess, &rc);
  return (int)rc;
}
"""


class Cases:
    """The cases; the two classes below run them through flash_otgw.sh and flash_otgw.bat."""
    port_example = ""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="flash3789-"))
        for name in (".ino.bin", ".littlefs.bin", "-merged-full.bin", "-migrate-0x0.bin", "-migrate-rest.bin"):
            (self.tmp / (STEM + name)).write_bytes(b"\xe9image")
        (self.tmp / "fake").mkdir()
        (self.tmp / "tools" / "esptool").mkdir(parents=True)
        self.install()
        self.unit = Unit(self.tmp)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.unit))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.host = "127.0.0.1:%d" % self.srv.server_address[1]

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- helpers ---------------------------------------------------------------------------------------------------------
    def writes(self):
        return [c for c in self.unit.esptool if " write_flash " in " " + c + " "]

    def folders(self):
        return sorted(p for p in (self.tmp / "backup").glob("*") if p.is_dir())

    def marked(self):
        return sorted(self.unit.marker_files())

    def assertText(self, wanted, out):
        """Every line is in the output, in this order."""
        at = 0
        for line in wanted:
            i = out.find(line.format(port=self.port_example) if "{port}" in line else line, at)
            self.assertGreaterEqual(i, 0, "missing or out of order: %r in\n%s" % (line, out))
            at = i + 1

    def assertNoValues(self, out):
        for value in ("broker-of-the-user", "unit-a", "OTGW2\""):
            self.assertNotIn(value, out)

    def keep(self, *more, port=True):
        """The default update: menu choice 1 and the address."""
        return self.run_tool(["1", self.host, *more], port=port)

    def failed_restore(self):
        self.unit.reject_uploads = True
        rc, out = self.keep()
        self.unit.reject_uploads = False
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, DEFAULTS)
        return out

    def failed_write(self, where="app"):
        self.unit.fail = where
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        return out

    # ---- the messages after a write that failed (AC1) ----------------------------------------------------------------------
    def test_failed_write_with_saved_settings_names_the_folder(self):
        out = self.failed_write()
        self.assertText(F1 + CHECKS, out)
        self.assertIn(self.folders()[0].name, out[out.index(F1[1]):])
        self.assertNoValues(out)

    def test_failed_write_firmware_only(self):
        self.unit.fail = "app"
        rc, out = self.run_tool(["2"])
        self.assertNotEqual(rc, 0, out)
        self.assertText(F2 + CHECKS, out)
        self.assertEqual(self.marked(), [])

    def test_failed_write_that_resets_the_settings(self):
        for answers, args in ((["3", "RESET"], ()), (None, ("--update",)), (None, ("--update", "--no-backup", "--host", self.host))):
            with self.subTest(args=args):
                self.unit.state, self.unit.fail = "firmware", "fs"
                rc, out = self.run_tool(answers, *args)
                self.assertNotEqual(rc, 0, out)
                self.assertText(F3 + CHECKS, out)

    def test_failed_factory_reset(self):
        self.unit.fail = "app"
        rc, out = self.run_tool(None, "--factory", "--yes")
        self.assertNotEqual(rc, 0, out)
        self.assertText(F4 + CHECKS, out)

    def test_an_esptool_that_crashes_is_a_failed_write(self):
        """Windows gives a negative exit code for a crash or a killed process; "if errorlevel 1" in batch takes that as success."""
        for code in (-1073741819, -1):
            with self.subTest(code=code):
                self.unit.fail, self.unit.fail_code, self.unit.state = "app", code, "firmware"
                rc, out = self.run_tool(None, "--factory", "--yes")
                self.assertNotEqual(rc, 0, out)
                self.assertText(F4 + CHECKS, out)
                self.assertNotIn("Flash complete", out)

    # ---- unfinished.txt (AC2) ----------------------------------------------------------------------------------------------
    def test_marker_exists_during_the_write_and_is_gone_after_the_restore(self):
        rc, out = self.keep()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, SAVED)
        self.assertEqual(len(self.unit.markers), 1)
        (text,) = self.unit.markers[0].values()
        self.assertIn("mac=" + MAC, text)
        self.assertIn("host=" + self.host, text)
        self.assertRegex(text, r"started=\d{4}-\d\d-\d\d \d\d:\d\d")
        self.assertEqual(self.marked(), [])
        self.assertEqual(len(self.folders()), 1)

    def test_a_stop_before_the_write_leaves_no_marker(self):
        self.unit.usb_mac = OTHER_MAC
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(self.writes(), [])
        self.assertEqual(self.marked(), [])

    # ---- the second run, the unit answers (AC3) ------------------------------------------------------------------------------
    def test_enter_puts_back_the_settings_from_before_the_first_run(self):
        out = self.failed_restore()
        self.assertText(R1, out[out.index("NOT restored"):])
        first = self.folders()
        self.assertEqual(self.marked(), [first[0].name])
        rc, out = self.keep("1")
        self.assertEqual(rc, 0, out)
        self.assertText(S1, out)
        self.assertNoValues(out)
        self.assertEqual(self.unit.settings, SAVED, "the second run put the defaults back")
        self.assertEqual(self.marked(), [])
        self.assertEqual((first[0] / "settings.ini").read_text(), SAVED)
        self.assertEqual(len(self.folders()), 2)

    def test_choice_2_keeps_the_settings_on_the_unit(self):
        self.failed_restore()
        first = self.folders()[0]
        rc, out = self.keep("2")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, DEFAULTS)
        self.assertEqual(len(self.unit.markers[-1]), 1)
        self.assertNotIn(first.name, self.unit.markers[-1], "the marker did not move to the copy in use")
        self.assertEqual(self.marked(), [])
        self.assertEqual((first / "settings.ini").read_text(), SAVED, "the earlier copy must stay")

    def test_quit_and_two_wrong_answers_write_nothing(self):
        self.failed_restore()
        for answers, want in ((["Q"], 0), (["x", "y"], 2)):
            with self.subTest(answers=answers):
                rc, out = self.keep(*answers)
                self.assertEqual(rc, want, out)
                self.assertEqual(len(self.writes()), 1, out)
                self.assertEqual(len(self.marked()), 1)

    def test_equal_settings_ask_nothing(self):
        self.unit.files = {"/dallas_labels.ini": "label of the user", "/sat/sat_hcr.json": "{}"}
        self.failed_restore()
        self.unit.settings = SAVED      # put back by hand, without the runtime files
        self.assertEqual(self.unit.files, {})
        rc, out = self.keep()
        self.assertEqual(rc, 0, out)
        self.assertText(S2, out)
        self.assertNotIn("Which settings", out)
        self.assertEqual(self.unit.settings, SAVED)
        self.assertEqual(self.unit.files, {"/dallas_labels.ini": "label of the user", "/sat/sat_hcr.json": "{}"})
        self.assertEqual(self.marked(), [])

    def test_no_terminal_needs_the_flag(self):
        self.failed_restore()
        args = ("--update", "--host", self.host)
        rc, out = self.run_tool(None, *args)
        self.assertEqual(rc, 2, out)
        self.assertText(S4, out)
        rc, out = self.run_tool(None, *args, "--yes")
        self.assertEqual(rc, 2, "--yes must not choose the settings: " + out)
        self.assertEqual(len(self.writes()), 1)
        rc, out = self.run_tool(None, *args, "--settings-from", "saved")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, SAVED)

    def test_flag_unit_keeps_the_settings_on_the_unit(self):
        self.failed_restore()
        rc, out = self.run_tool(None, "--update", "--host", self.host, "--settings-from", "unit")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, DEFAULTS)
        self.assertEqual(self.marked(), [])

    def test_wrong_use_of_the_flag_writes_nothing(self):
        for value in ("other", "saved"):    # saved: there is no unfinished update
            with self.subTest(value=value):
                rc, out = self.run_tool(None, "--update", "--host", self.host, "--settings-from", value)
                self.assertEqual(rc, 2, out)
                self.assertIn("--settings-from", out)
                self.assertEqual(self.writes(), [])
        for args in (("--update",), ("--factory", "--yes"), ("--migrate", "--no-backup")):      # nothing is put back there
            with self.subTest(args=args):
                rc, out = self.run_tool(None, *args, "--settings-from", "saved")
                self.assertEqual(rc, 2, out)
                self.assertIn("--settings-from works only with", out)
                self.assertEqual(self.writes(), [])

    def test_a_second_failure_still_leads_to_the_first_copy(self):
        self.failed_restore()
        first = self.folders()[0].name
        self.unit.fail = "app"
        rc, out = self.keep("1")
        self.assertNotEqual(rc, 0, out)
        self.assertIn(first, out[out.index(F1[1]):])
        self.assertEqual(self.marked(), [first])
        rc, out = self.keep("Y")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, SAVED)

    def test_an_unfinished_update_of_another_unit_is_left_alone(self):
        self.failed_restore()
        marker = self.folders()[0] / "unfinished.txt"
        marker.write_text(marker.read_text().replace(MAC, OTHER_MAC))
        rc, out = self.keep()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Which settings", out)
        self.assertEqual(self.unit.settings, DEFAULTS)
        self.assertEqual(self.marked(), [self.folders()[0].name])

    # ---- the second run, the settings cannot be read (AC4) -------------------------------------------------------------------
    def test_a_unit_that_gives_no_settings_is_finished_from_the_copy(self):
        for where in ("app", "fs", "web"):
            with self.subTest(where=where):
                self.unit.state, self.unit.settings = "firmware", SAVED
                self.failed_write(where)
                rc, out = self.keep("Y")
                self.assertEqual(rc, 0, out)
                self.assertText(S3, out)
                self.assertEqual(self.unit.settings, SAVED)
                self.assertEqual(self.marked(), [])

    def test_the_copy_is_not_used_without_a_yes(self):
        """The settings on the unit may be newer than the copy, for example with an old marker and a wrong address."""
        self.failed_write()
        n = len(self.writes())
        folder = self.folders()[0].name
        for answer in ("", "n"):
            rc, out = self.keep(answer)
            self.assertEqual(len(self.writes()), n, "it wrote without a yes")
            self.assertEqual(rc, 0, out)
            self.assertText(["Stopped. Nothing was written."] + LATER, out)
            self.assertIn(folder, out[out.index(LATER[0]):])
            self.assertEqual(len(self.writes()), n)
        rc, out = self.run_tool(None, "--update", "--host", self.host, "--yes")
        self.assertEqual(rc, 2, out)
        self.assertText(["No answer received. Nothing was written."] + LATER, out)
        self.assertIn("--update --host <address of your unit>", out)
        self.assertIn("No keyboard? Also add --settings-from saved.", out)
        self.assertEqual(len(self.writes()), n)
        self.assertEqual(len(self.marked()), 1)
        rc, out = self.run_tool(None, "--update", "--host", self.host, "--settings-from", "saved")   # the command it names
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, SAVED)

    def test_a_page_instead_of_the_settings_is_not_saved(self):
        self.unit.state = "noweb"
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("The unit gave no settings file.", out)
        self.assertEqual(self.writes(), [])
        self.assertEqual(self.folders(), [])

    def test_the_settings_never_go_to_another_unit(self):
        for mac, text in ((OTHER_MAC, "is a different one. Your settings were not put back."),    # it has the address now
                          ("", "Could not check which unit is at %s. Your settings were not put back." % self.host)):
            with self.subTest(mac=mac):
                self.unit.net_mac, self.unit.net_mac_after, self.unit.settings = MAC, mac, SAVED
                rc, out = self.keep("1")        # the second time round it asks which settings: 1
                self.assertNotEqual(rc, 0, out)
                self.assertIn(text, out)
                self.assertNotIn(OTHER_MAC, out)
                self.assertEqual(self.unit.uploads, 0)
                self.assertEqual(len(self.marked()), 1)

    def test_one_answer_without_a_mac_address_does_not_stop_the_restore(self):
        self.unit.mac_misses_after = 5      # the wait takes four answers, the check starts with the fifth
        rc, out = self.keep()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, SAVED)

    def test_the_upload_page_is_no_runtime_file(self):
        self.unit.no_pages, self.unit.files = True, {"/dallas_labels.ini": "label of the user"}
        rc, out = self.keep()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.files, {"/dallas_labels.ini": "label of the user"})

    def test_sensor_names_that_differ_are_reported(self):
        self.unit.files = {"/dallas_labels.ini": "kitchen"}
        self.failed_restore()
        self.unit.settings, self.unit.files = SAVED, {"/dallas_labels.ini": "Sensor 1"}     # put back by hand, the firmware made new names
        rc, out = self.keep()
        self.assertEqual(rc, 0, out)
        self.assertText(S2 + ["The sensor names on the unit differ from that copy.", "The earlier names are in:"], out)
        self.assertEqual((self.folders()[0] / "keep" / "dallas_labels.ini").read_text(), "kitchen")

    def test_a_unit_that_is_only_restarting_is_asked_about_not_overwritten(self):
        self.failed_restore()
        self.unit.booting = 1       # the first read fails, a moment later the unit answers
        rc, out = self.keep("2")
        self.assertEqual(rc, 0, out)
        self.assertIn("Which settings", out)
        self.assertNotIn(S3[1], out)
        self.assertEqual(self.unit.settings, DEFAULTS, "the older copy went back without a question")

    def test_a_host_name_goes_on_at_the_address_of_the_first_run(self):
        name = "localhost:%d" % self.srv.server_address[1]
        self.unit.fail = "app"
        rc, out = self.run_tool(["1", name])
        self.assertNotEqual(rc, 0, out)
        self.assertIn("host=" + self.host, "".join(self.unit.marker_files().values()))
        rc, out = self.run_tool(["1", "no-such-unit.invalid", "Y"])     # the name is gone with the filesystem
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, SAVED)

    def test_another_board_or_two_boards_write_nothing(self):
        self.failed_write()
        n = len(self.writes())
        self.unit.usb_mac = OTHER_MAC
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        self.unit.usb_mac, self.unit.ports = MAC, 2
        rc, out = self.keep(port=False)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("--port", out)
        self.assertEqual(len(self.writes()), n)
        self.assertEqual(len(self.marked()), 1)

    # ---- a unit on a network cable: device/info gives the derived MAC address, esptool reads the chip MAC ------------------------
    def test_a_unit_on_a_network_cable_gets_its_settings_back(self):
        for after in (ETH_MAC, MAC):        # MAC: it came back on WiFi
            with self.subTest(after=after):
                self.unit.net_mac, self.unit.net_mac_after, self.unit.settings = ETH_MAC, after, SAVED
                rc, out = self.keep()
                self.assertEqual(rc, 0, out)
                self.assertEqual(self.unit.settings, SAVED)
                self.assertIn("mac=" + MAC, "".join(self.unit.markers[-1].values()))
                self.assertEqual(self.marked(), [])

    def test_an_update_that_stopped_on_a_network_cable_can_be_finished(self):
        self.unit.net_mac = self.unit.net_mac_after = ETH_MAC
        self.failed_write()
        rc, out = self.keep("Y")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, SAVED)
        self.assertEqual(self.marked(), [])

    def test_the_settings_never_go_to_another_unit_on_a_network_cable(self):
        self.unit.net_mac_after = OTHER_ETH_MAC
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("is a different one. Your settings were not put back.", out)
        self.assertEqual(self.unit.uploads, 0)

    def test_without_an_unfinished_update_the_board_is_not_opened(self):
        self.unit.state = "dead"
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("Could not download settings.ini", out)
        self.assertEqual(self.unit.esptool, [])
        self.assertEqual(self.folders(), [], "an empty folder stayed")

    def test_a_missing_password_does_not_bring_back_old_settings(self):
        self.failed_restore()
        n = len(self.unit.esptool)
        self.unit.password = "secret"
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(len(self.unit.esptool), n, "the tool went on although the unit only asked for its password")

    # ---- the restore cannot reach the unit ----------------------------------------------------------------------------------
    def test_a_unit_that_does_not_come_back_keeps_the_marker(self):
        self.unit.after_write = "dead"
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        self.assertText(R1, out[out.index("did not come back"):])
        self.assertEqual(len(self.marked()), 1)

    # ---- --migrate (AC5) ----------------------------------------------------------------------------------------------------
    def test_migrate_failed_write_and_second_run(self):
        args = ("--migrate", "--host", "localhost:%d" % self.srv.server_address[1])
        self.unit.fail = "app"
        rc, out = self.run_tool(None, *args)
        self.assertNotEqual(rc, 0, out)
        self.assertText(F1 + CHECKS, out)
        self.assertIn("host=" + self.host, "".join(self.unit.marker_files().values()))
        rc, out = self.run_tool(["n"], *args)
        self.assertEqual(rc, 0, out)
        self.assertIn("--migrate --host <address of your unit>", out)
        self.assertEqual(len(self.writes()), 1)
        rc, out = self.run_tool(["Y"], "--migrate", "--host", self.host)     # the command it names
        self.assertEqual(rc, 0, out)
        self.assertText(S3, out)
        self.assertEqual(self.unit.settings, SAVED)
        self.assertEqual(self.marked(), [])

    def test_migrate_without_a_copy_says_so(self):
        self.unit.fail = "app"
        rc, out = self.run_tool(None, "--migrate", "--no-backup")
        self.assertNotEqual(rc, 0, out)
        self.assertText(F3 + CHECKS, out)

    # ---- no copy is overwritten (AC6) -----------------------------------------------------------------------------------------
    def test_a_folder_of_the_same_second_is_not_reused(self):
        now = datetime.datetime.now()
        old = []
        for s in range(60):
            d = self.tmp / "backup" / ("%s-%s" % (self.host.replace(":", "_"), (now + datetime.timedelta(seconds=s)).strftime("%Y%m%d-%H%M%S")))
            d.mkdir(parents=True)
            (d / "settings.ini").write_text("earlier copy")
            old.append(d)
        rc, out = self.keep()
        self.assertEqual(rc, 0, out)
        self.assertTrue(all((d / "settings.ini").read_text() == "earlier copy" for d in old), "an earlier copy was overwritten")
        self.assertEqual(len(self.folders()), 61)


@unittest.skipUnless(BASH, "bash not found")
class FlashSh(Cases, unittest.TestCase):
    port_example = "/dev/ttyACM0"

    def install(self):
        shutil.copy(SCRIPT, self.tmp / "flash_otgw.sh")
        fake = self.tmp / "tools" / "esptool" / "esptool"
        fake.write_text(FAKE_SH, encoding="utf-8", newline="\n")
        fake.chmod(0o755)

    def run_tool(self, answers, *args, port=True):
        tty = self.tmp / "answers.txt"
        if answers is None:
            tty = self.tmp / "no-such-terminal"
        else:
            tty.write_text("".join(a + "\n" for a in answers), encoding="utf-8", newline="\n")
        env = dict(os.environ, FAKE_DIR=(self.tmp / "fake").as_posix(), FAKE_UNIT=self.host, TMPDIR=(self.tmp / "fake").as_posix(),
                   NO_COLOR="1", OTGW_RESTORE_POLL_GAP="0", OTGW_RESTORE_BACKOFF="0 0", OTGW_RESTORE_DOWN_WAIT="2",
                   OTGW_RESTORE_POLL_STEP="0", OTGW_FLASH_TTY=tty.as_posix())
        r = subprocess.run([BASH, (self.tmp / "flash_otgw.sh").as_posix(), *(["--port", "FAKE"] if port else []), *args],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, cwd=str(self.tmp), timeout=180,
                           stdin=subprocess.DEVNULL)     # one stream: the order the user sees
        return r.returncode, r.stdout

    def test_a_find_that_fails_still_names_the_missing_esptool(self):
        """AC7: the real ensure_esptool with stubs for the download; `find` ends with an error, as on an unreadable folder."""
        body = SCRIPT.read_text(encoding="utf-8")
        body = body[body.index("ensure_esptool() {"):]
        body = body[:body.index("\n}\n") + 3]
        stubs = ("set -e; set -u; set -o pipefail\nTOOLS_DIR=fake; ESPTOOL_BIN=fake/none; ESPTOOL_VERSION=v0\n"
                 "info() { :; }; ok() { :; }; err() { echo \"$*\" >&2; }\ndetect_platform() { echo x; }; esptool_pinned_sha256() { echo x; }\n"
                 "verify_esptool_sha256() { :; }; curl() { :; }; unzip() { :; }; find() { return 1; }\n")
        (self.tmp / "ensure.sh").write_text(stubs + body + "ensure_esptool\n", encoding="utf-8", newline="\n")
        r = subprocess.run([BASH, "ensure.sh"], capture_output=True, text=True, cwd=str(self.tmp), timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Extracted archive did not contain an esptool binary.", r.stderr)


@unittest.skipUnless(os.name == "nt", "cmd.exe only")
class FlashBat(Cases, unittest.TestCase):
    port_example = "COMx"

    @classmethod
    def setUpClass(cls):
        cls._dir = Path(tempfile.mkdtemp(prefix="fakeesptool3789-"))
        (cls._dir / "esptool.cpp").write_text(FAKE_CPP, encoding="utf-8")
        cls._fake = compile_cpp(cls._dir / "esptool.cpp", cls._dir / "esptool.exe")
        if cls._fake is None:
            raise unittest.SkipTest("no C++ compiler for the fake esptool")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls._dir, ignore_errors=True)

    def install(self):
        shutil.copy(BAT, self.tmp / "flash_otgw.bat")
        shutil.copy(self._fake, self.tmp / "tools" / "esptool" / "esptool.exe")

    def run_tool(self, answers, *args, port=True):
        env = dict(os.environ, FAKE_DIR=str(self.tmp / "fake"), FAKE_UNIT=self.host, NO_COLOR="1",
                   OTGW_RESTORE_GAP="0", OTGW_RESTORE_STEP="0", OTGW_RESTORE_BACKOFF="0 0")
        env["PATH"] = str(self.tmp) + os.pathsep + env["PATH"]      # a fake powershell.exe goes first; cmd may skip the current folder
        env.pop("OTGW_PAUSE_CHILD", None)
        env.pop("OTGW_FLASH_STDIN", None)
        if answers is not None:
            env["OTGW_FLASH_STDIN"] = "1"
        cmdline = f'"{CMD}" /d /c ""{self.tmp / "flash_otgw.bat"}" --board esp32 {"--port FAKE" if port else ""} {" ".join(args)}"'
        (self.tmp / "answers.txt").write_bytes("".join(a + "\r\n" for a in answers or []).encode())
        with open(self.tmp / "answers.txt", "rb") as fh:
            r = subprocess.run(cmdline, cwd=self.tmp, env=env, stdin=fh, capture_output=True, timeout=240)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace").replace("\r\n", "\n")

    def test_a_check_of_the_settings_that_crashes_is_no_success(self):
        """PowerShell compares the settings. When it crashes nothing was compared, so the update is not finished."""
        (self._dir / "ps.cpp").write_text(CRASH_PS_CPP, encoding="utf-8")
        exe = compile_cpp(self._dir / "ps.cpp", self._dir / "powershell.exe")
        self.assertIsNotNone(exe)
        shutil.copy(exe, self.tmp / "powershell.exe")
        rc, out = self.keep()
        self.assertIn("Unit layout: safeboot3", out)      # the other PowerShell call did its work
        self.assertNotIn("Settings restored and verified", out)      # only the real PowerShell prints this: then the crash was not tested
        self.assertNotEqual(rc, 0, out)
        self.assertIn("The settings were NOT restored", out)
        self.assertEqual(len(self.marked()), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
