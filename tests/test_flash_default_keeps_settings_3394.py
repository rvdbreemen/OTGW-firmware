#!/usr/bin/env python3
"""TASK-3394: the default of the flash tool keeps the settings; every write that resets them is an explicit, confirmed choice.

The real flash_otgw.sh runs from a temporary copy against a fake unit (a threaded HTTP server on 127.0.0.1) and a fake esptool
that logs its arguments and tells the unit "flashed" (the unit then answers with defaults, as after a filesystem write).
Answers come through OTGW_FLASH_TTY like on a terminal. What each case proves:

  enter + address     the settings.ini GET happens BEFORE write_flash, the upload AFTER it, and the unit ends on the saved settings
  enter + no address  nothing is written (no write_flash, no request), the message names the two explicit choices
                      (the fake unit is offline after an esptool read: until the next reset with --after no_reset, as a real chip in the
                      bootloader, and for its first request with --after hard_reset, as a real unit that boots)
  stop after the read the unit runs again when the tool stops on another partition layout or without the typed word RESET
  enter + a name      the restore talks to the unit's IP from device/info: the hostname resets with the filesystem
  no device/info      the tool names what it could not read (IP address, MAC address) and writes nothing
  option 2            firmware only: one write at the app offset, no filesystem offset, and the text says the web pages stay old
  option 3            writes app and filesystem only after the typed word RESET; Enter at that question writes nothing
  --update --host     the same save and restore without the menu
  --update            keeps its old meaning (app and filesystem, no save) and says plainly that the settings are reset

The factory reset (option 4, typed word ERASE) is covered by test_flash_otgw_menu_erase_2968.py.
FlashBatDefault runs the same cases through the real flash_otgw.bat in cmd.exe (a C++ fake esptool that calls the fake unit on a
write at the filesystem offset; Windows only).
OTGW_FLASH_SH=<old flash_otgw.sh> and OTGW_FLASH_BAT=<old flash_otgw.bat> run the same cases against another copy (old-vs-fix:
red on the script from before).
Run: python tests/test_flash_default_keeps_settings_3394.py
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
from test_sat_pwm_override import compile_cpp  # noqa: E402

SCRIPT = Path(os.environ.get("OTGW_FLASH_SH", REPO / "flash_otgw.sh"))
BAT = Path(os.environ.get("OTGW_FLASH_BAT", REPO / "flash_otgw.bat"))
CMD = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "cmd.exe")
BASH = find_bash()

SAVED = ('{\n  "hostname": "unit-a",\n  "MQTTbroker": "192.168.1.10",\n  "SATcoefficient": 1.50,\n'
         '  "sat_onboarded": true\n}\n')
DEFAULTS = '{\n  "hostname": "OTGW2",\n  "MQTTbroker": "",\n  "SATcoefficient": 2.00,\n  "sat_onboarded": false\n}\n'

FAKE_ESPTOOL = r"""#!/usr/bin/env bash
echo "$*" >> "$FAKE_LOG"
out=""
for a in "$@"; do out="$a"; done
case " $* " in
  *" read_mac "*) curl -s -o /dev/null "http://$FAKE_UNIT/__booted"; echo "Serial port /dev/null"; echo "MAC: 10:20:ba:00:00:01" ;;
  *" read_flash "*) cp "$FAKE_TABLE" "$out"
    case " $* " in *" --after no_reset "*) curl -s -o /dev/null "http://$FAKE_UNIT/__bootloader" ;;   # the chip stays in the bootloader
      *) curl -s -o /dev/null "http://$FAKE_UNIT/__booted" ;; esac ;;
  *" write_flash "*) case " $* " in *" 0x350000 "*) curl -s -o /dev/null "http://$FAKE_UNIT/__flashed" ;; esac ;;   # only a filesystem write resets the settings
esac
exit 0
"""


class Unit:
    """The fake gateway. `events` is the ordered story of what the tool did to it."""

    def __init__(self):
        self.settings = SAVED
        self.flashed = False
        self.booting = 0             # requests refused after a reset, while the unit boots
        self.in_bootloader = False   # after esptool --after no_reset the firmware does not run: no HTTP answer
        self.bootcount = 7
        self.down_next = 0
        self.no_info = False         # device/info answers 503
        self.events = []
        self.lock = threading.Lock()


def make_handler(unit, ip):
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
                    unit.in_bootloader = False
                    unit.booting = 0
                    unit.settings = DEFAULTS
                    unit.bootcount += 1
                    unit.events.append(("FLASH", ""))
                    return self.send(200)
                if self.path in ("/__bootloader", "/__booted"):
                    unit.in_bootloader = self.path == "/__bootloader"
                    unit.booting = 1
                    return self.send(200)
                if unit.in_bootloader:
                    unit.events.append(("OFFLINE", self.path))
                    return self.send(503)
                if unit.booting:
                    unit.booting -= 1
                    unit.events.append(("OFFLINE", self.path))
                    return self.send(503)
                host = self.headers.get("Host", "")
                unit.events.append(("GET", self.path, host))
                if self.path == "/ReBoot":
                    unit.bootcount += 1
                    unit.down_next = 1
                    return self.send(200)
                if self.path == "/api/v2/device/info":
                    if unit.no_info:
                        return self.send(503)
                    if unit.down_next:
                        unit.down_next -= 1
                        return self.send(503)
                    body = '{"bootcount": %d, "macaddress": "10:20:BA:00:00:01", "ipaddress": "%s"}' % (unit.bootcount, ip)
                    return self.send(200, body.encode(), "application/json")
                if self.path == "/settings.ini":
                    return self.send(200, unit.settings.encode(), "application/json")
            self.send(404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(n)
            with unit.lock:
                if not self.path.startswith("/upload"):
                    return self.send(404)
                text = body.decode(errors="replace")
                name = "settings.ini" if 'filename="settings.ini"' in text else "other"
                unit.events.append(("UPLOAD", name, self.headers.get("Host", "")))
                if name == "settings.ini":
                    unit.settings = body.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0].decode()
                self.send_response(303)
                self.send_header("Location", "/FSexplorer.html")
                self.send_header("Content-Length", "0")
                self.end_headers()
    return H


@unittest.skipUnless(BASH, "bash not found")
class FlashShDefault(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="flashkeep-"))
        shutil.copy(SCRIPT, self.tmp / "flash_otgw.sh")
        tools = self.tmp / "tools" / "esptool"
        tools.mkdir(parents=True)
        (tools / "esptool").write_text(FAKE_ESPTOOL, encoding="utf-8", newline="\n")
        (tools / "esptool").chmod(0o755)
        self.app = self.tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234.ino.bin"
        self.fs = self.tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234.littlefs.bin"
        self.app.write_bytes(b"\xe9app")
        self.fs.write_bytes(b"fs")
        (self.tmp / "table.bin").write_bytes(partition_table("safeboot3"))
        self.log = self.tmp / "esptool.log"
        self.unit = Unit()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.unit, "127.0.0.1"))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.host = "127.0.0.1:%d" % self.srv.server_address[1]

    def tearDown(self):
        self.srv.shutdown()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_sh(self, answers, *args):
        """answers: the lines typed on the terminal (None = no terminal)."""
        env = dict(os.environ, FAKE_LOG=self.log.as_posix(), FAKE_TABLE=(self.tmp / "table.bin").as_posix(), FAKE_UNIT=self.host,
                   NO_COLOR="1", OTGW_RESTORE_POLL_GAP="0", OTGW_RESTORE_BACKOFF="0 0 0 0", OTGW_RESTORE_DOWN_WAIT="2",
                   OTGW_RESTORE_POLL_STEP="0")
        if answers is None:
            env["OTGW_FLASH_TTY"] = str(self.tmp / "no-such-terminal")
        else:
            (self.tmp / "answers.txt").write_text("".join(a + "\n" for a in answers), encoding="utf-8", newline="\n")
            env["OTGW_FLASH_TTY"] = str(self.tmp / "answers.txt")
        r = subprocess.run([BASH, (self.tmp / "flash_otgw.sh").as_posix(), "--port", "/dev/null", *args],
                           capture_output=True, text=True, env=env, cwd=str(self.tmp), timeout=120, stdin=subprocess.DEVNULL)
        calls = self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []
        return r.returncode, r.stdout + r.stderr, calls

    def writes(self, calls):
        return [c for c in calls if " write_flash " in " " + c + " "]

    def assertWriteAt(self, call, offset, path):
        """The write list has `offset <some directory>/<file name>` (the log holds the path as the script saw it)."""
        self.assertRegex(call, r"%s \S*%s( |$)" % (offset, path.name.replace("+", r"\+").replace(".", r"\.")), call)

    def kinds(self):
        return [e[0] + ":" + e[1] for e in self.unit.events]

    def assertSavedBeforeAndRestoredAfterTheWrite(self):
        ev = self.kinds()
        self.assertIn("FLASH:", ev, ev)
        i = ev.index("FLASH:")
        self.assertIn("GET:/settings.ini", ev[:i], "settings.ini was not saved before the write: %r" % ev)
        self.assertIn("UPLOAD:settings.ini", ev[i:], "settings.ini was not uploaded after the write: %r" % ev)
        self.assertEqual(self.unit.settings, SAVED, "the unit did not end on the saved settings")

    # ---- option 1, the default ------------------------------------------------------------------------------------------
    def test_enter_and_an_address_saves_before_the_write_and_restores_after_it(self):
        rc, out, calls = self.run_sh(["", self.host])
        self.assertEqual(rc, 0, out)
        w = self.writes(calls)
        self.assertEqual(len(w), 1, calls)
        self.assertWriteAt(w[0], "0x100000", self.app)
        self.assertWriteAt(w[0], "0x350000", self.fs)
        self.assertSavedBeforeAndRestoredAfterTheWrite()

    def test_enter_and_no_address_writes_nothing_and_names_the_two_explicit_choices(self):
        rc, out, calls = self.run_sh(["", ""])
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(self.writes(calls), [], calls)
        self.assertEqual(self.unit.events, [], "the unit was touched without an address")
        self.assertIn("Nothing was written", out)
        self.assertRegex(out, r"(?s)2.*firmware only.*3.*web pages")

    def test_a_host_name_is_replaced_by_the_ip_the_unit_reports_because_the_hostname_resets(self):
        name = "localhost:%d" % self.srv.server_address[1]
        rc, out, calls = self.run_sh(["", name])
        self.assertEqual(rc, 0, out)
        ev = self.unit.events
        i = [e[0] for e in ev].index("FLASH")
        after = [e[2] for e in ev[i + 1:] if len(e) > 2]
        self.assertTrue(after, ev)
        self.assertTrue(all(h == self.host for h in after), "after the write the tool still used the name: %r" % after)

    def test_a_host_name_without_an_answer_says_so_and_writes_nothing(self):
        self.unit.no_info = True
        rc, out, calls = self.run_sh(["", "localhost:%d" % self.srv.server_address[1]])
        self.assertNotEqual(rc, 0, out)
        self.assertIn("Could not read the IP address of the unit", out)
        self.assertEqual(self.writes(calls), [], calls)

    def test_a_unit_without_device_info_says_so_and_writes_nothing(self):
        self.unit.no_info = True
        rc, out, calls = self.run_sh(["", self.host])
        self.assertNotEqual(rc, 0, out)
        self.assertRegex(out, r'Could not read .?"?macaddress')
        self.assertEqual(self.writes(calls), [], calls)

    def test_update_with_a_host_does_the_same_without_the_menu(self):
        rc, out, calls = self.run_sh(None, "--update", "--host", self.host)
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(self.writes(calls)), 1, calls)
        self.assertSavedBeforeAndRestoredAfterTheWrite()

    # ---- the explicit choices ---------------------------------------------------------------------------------------------
    def test_option_2_writes_the_firmware_only_and_says_the_web_pages_stay_old(self):
        rc, out, calls = self.run_sh(["2"])
        self.assertEqual(rc, 0, out)
        w = self.writes(calls)
        self.assertEqual(len(w), 1, calls)
        self.assertWriteAt(w[0], "0x100000", self.app)
        self.assertNotIn("0x350000", w[0], "option 2 wrote the filesystem: %s" % w[0])
        self.assertRegex(out, r"(?i)web (pages|files).*(old|do not match)")
        self.assertEqual(self.unit.settings, SAVED, "the settings changed")

    def test_option_3_needs_the_typed_word_reset(self):
        rc, out, calls = self.run_sh(["3", ""])
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(self.writes(calls), [], calls)
        self.assertRegex(out, r"(?i)settings.*(lost|reset|defaults)")
        rc, out, calls = self.run_sh(["3", "RESET"])
        self.assertEqual(rc, 0, out)
        w = self.writes(calls)
        self.assertEqual(len(w), 1, calls)
        self.assertWriteAt(w[0], "0x350000", self.fs)

    # ---- a stop after the partition read leaves a running unit ---------------------------------------------------------------
    def test_no_reset_typed_leaves_the_unit_running(self):
        rc, out, calls = self.run_sh(["3", ""])
        self.assertNotEqual(rc, 0, out)
        self.assertTrue([c for c in calls if "read_flash" in c], calls)
        self.assertEqual(self.writes(calls), [], calls)
        self.assertFalse(self.unit.in_bootloader, "the unit was left in the bootloader: offline until a power cut")

    def test_another_partition_layout_leaves_the_unit_running(self):
        (self.tmp / "table.bin").write_bytes(partition_table("safeboot2"))
        rc, out, calls = self.run_sh(["", self.host])
        self.assertNotEqual(rc, 0, out)
        self.assertIn("--migrate --host", out)
        self.assertTrue([c for c in calls if "read_flash" in c], calls)
        self.assertEqual(self.writes(calls), [], calls)
        self.assertFalse(self.unit.in_bootloader, "the unit was left in the bootloader: --migrate --host cannot reach it")

    # ---- the flags keep their meaning ----------------------------------------------------------------------------------
    def test_a_bare_update_still_writes_app_and_filesystem_and_says_the_settings_are_reset(self):
        rc, out, calls = self.run_sh(None, "--update")
        self.assertEqual(rc, 0, out)
        w = self.writes(calls)
        self.assertEqual(len(w), 1, calls)
        self.assertIn("0x350000", w[0])
        self.assertIn("--host", out, "the output does not say how to keep the settings")
        self.assertRegex(out, r"(?i)settings.*reset|reset.*settings")


FAKE_CPP = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
static void tell_unit(const char* path) {
  const char* u = getenv("FAKE_UNIT");
  if (u) { std::string c = std::string("curl.exe -s -o NUL http://") + u + "/" + path; system(c.c_str()); }
}
int main(int argc, char** argv) {
  std::string all;
  for (int i = 1; i < argc; i++) { all += argv[i]; all += " "; }
  const char* log = getenv("FAKE_LOG");
  if (log) { FILE* f = fopen(log, "ab"); if (f) { fprintf(f, "%s\n", all.c_str()); fclose(f); } }
  if (all.find("read_mac") != std::string::npos) {
    tell_unit("__booted");
    printf("Serial port FAKE\nConnecting....\nMAC: 10:20:ba:00:00:01\n");
    return 0;
  }
  if (all.find("read_flash") != std::string::npos) {
    const char* tbl = getenv("FAKE_TABLE");
    FILE* in = tbl ? fopen(tbl, "rb") : nullptr;
    FILE* out = fopen(argv[argc - 1], "wb");
    if (in && out) { char b[4096]; size_t n; while ((n = fread(b, 1, sizeof b, in)) > 0) fwrite(b, 1, n, out); }
    if (in) fclose(in);
    if (out) fclose(out);
    if (all.find("--after no_reset") != std::string::npos) tell_unit("__bootloader");   // the chip stays in the bootloader
    else tell_unit("__booted");
  }
  if (all.find("write_flash") != std::string::npos && all.find("0x350000 ") != std::string::npos) {
    tell_unit("__flashed");
  }
  return 0;
}
"""


@unittest.skipUnless(os.name == "nt", "cmd.exe only")
class FlashBatDefault(FlashShDefault):
    """The same cases through the real flash_otgw.bat. Answers arrive on stdin (a file) with OTGW_FLASH_STDIN=1."""

    @classmethod
    def setUpClass(cls):
        cls._dir = Path(tempfile.mkdtemp(prefix="fakeesptool3394-"))
        (cls._dir / "esptool.cpp").write_text(FAKE_CPP, encoding="utf-8")
        cls._fake = compile_cpp(cls._dir / "esptool.cpp", cls._dir / "esptool.exe")
        if cls._fake is None:
            raise unittest.SkipTest("no C++ compiler for the fake esptool")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls._dir, ignore_errors=True)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="flashbatkeep-"))
        shutil.copy(BAT, self.tmp / "flash_otgw.bat")
        tools = self.tmp / "tools" / "esptool"
        tools.mkdir(parents=True)
        shutil.copy(self._fake, tools / "esptool.exe")
        self.app = self.tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234.ino.bin"
        self.fs = self.tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234.littlefs.bin"
        self.app.write_bytes(b"\xe9app")
        self.fs.write_bytes(b"fs")
        (self.tmp / "table.bin").write_bytes(partition_table("safeboot3"))
        self.log = self.tmp / "esptool.log"
        self.unit = Unit()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.unit, "127.0.0.1"))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.host = "127.0.0.1:%d" % self.srv.server_address[1]

    def run_sh(self, answers, *args):
        env = dict(os.environ, FAKE_LOG=str(self.log), FAKE_TABLE=str(self.tmp / "table.bin"), FAKE_UNIT=self.host, NO_COLOR="1",
                   OTGW_RESTORE_GAP="0", OTGW_RESTORE_STEP="0", OTGW_RESTORE_BACKOFF="0 0 0 0 0")
        env.pop("OTGW_PAUSE_CHILD", None)
        if answers is not None:
            env["OTGW_FLASH_STDIN"] = "1"
        else:
            env.pop("OTGW_FLASH_STDIN", None)
        cmdline = f'"{CMD}" /d /c ""{self.tmp / "flash_otgw.bat"}" --board esp32 --port FAKE {" ".join(args)}"'
        # cmd's `set /p` cannot tell an empty line (Enter) from a closed input, so the first answer "" (Enter at the menu) is typed as the
        # default "1"; the program behaves the same for both.
        typed = ["1" if (i == 0 and a == "") else a for i, a in enumerate(answers or [])]
        (self.tmp / "answers.txt").write_bytes("".join(a + "\r\n" for a in typed).encode("utf-8"))
        with open(self.tmp / "answers.txt", "rb") as fh:
            r = subprocess.run(cmdline, cwd=self.tmp, env=env, stdin=fh, capture_output=True, timeout=240)
        calls = self.log.read_text(encoding="utf-8", errors="replace").splitlines() if self.log.exists() else []
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace"), calls


if __name__ == "__main__":
    unittest.main(verbosity=2)
