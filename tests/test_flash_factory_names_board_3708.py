"""TASK-3708: a full erase names the board it will erase and refuses when it cannot tell which one.

Factory reset took whatever ESP32-S3 esptool found first: with two boards on USB the wrong unit could lose its WiFi login and
settings. Now flash_otgw.sh / .bat read the port and MAC (esptool read_mac) before the ERASE question, pin the write to that port,
and stop with nothing written when more than one candidate port is there without --port, or when the board cannot be read.
flash_esp.py does the same for -e (--erase).

The real scripts run from a temporary copy with a fake esptool; no unit and no download. --yes skips the question, never the check.
Real units hang on the machines that run this, so the test stops with an error rather than touch one: the only esptool a script
can start is the fake at its fixed tools/esptool path (checked byte for byte), a download is blocked, the port names are ones no
machine has (COM990, COM991; it fails when one exists or when any other COM port shows up), and the Python cases fake the port
list and refuse every esptool command but read_mac.

Old-vs-fix: OTGW_FLASH_SH / OTGW_FLASH_BAT / OTGW_FLASH_ESP=<old file> run the same cases against another copy.
Run: python tests/test_flash_factory_names_board_3708.py
"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from flash_tool_fakes import CMD, fake_esptool_exe, run_cmd  # noqa: E402
from gitbash import find_bash  # noqa: E402
from test_flash_usb_host_mac_3258 import FAKE_ESPTOOL  # noqa: E402
from test_flash_esp_settings_reset_3394 import ARTIFACT, Terminal, load  # noqa: E402

SH = Path(os.environ.get("OTGW_FLASH_SH", REPO / "flash_otgw.sh"))
BAT = Path(os.environ.get("OTGW_FLASH_BAT", REPO / "flash_otgw.bat"))
BASH = find_bash()
MAC = "10:20:BA:00:00:01"
IMAGE = "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234-merged-full.bin"
PORT, PORT2 = "COM990", "COM991"
# curl has no route out: a script that misses the fake cannot fetch the real esptool
NO_DOWNLOAD = {"https_proxy": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9"}


def real_ports():
    if os.name != "nt":
        return []
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as key:
            return [winreg.EnumValue(key, i)[1] for i in range(winreg.QueryInfoKey(key)[1])]
    except FileNotFoundError:
        return []


def setUpModule():
    clash = sorted({PORT, PORT2} & set(real_ports()))
    if clash:
        raise RuntimeError(f"real serial port(s) {clash} exist on this machine: refusing to run")


def only_fake_ports(text):
    other = sorted(set(re.findall(r"\bCOM\d+\b", text)) - {PORT, PORT2})
    if other:
        raise RuntimeError(f"a port that is not a fake one showed up: {other}")


def fake_only_env(tools, binary, content, extra):
    """After checking that the binary the script will start IS the fake: a PATH with the fake first and without any directory that
    holds a real esptool."""
    if binary.read_bytes() != content:
        raise RuntimeError(f"{binary} is not the fake esptool: refusing to run")
    names = ("esptool", "esptool.exe", "esptool.py", "esptool.cmd", "esptool.bat")
    rest = [d for d in os.environ["PATH"].split(os.pathsep) if d and not any((Path(d) / n).exists() for n in names)]
    path = os.pathsep.join([str(tools), *rest])
    for name in names:
        found = shutil.which(name, path=path)
        if found and Path(found).parent.resolve() != tools.resolve():
            raise RuntimeError(f"a real esptool is still reachable: {found}")
    return dict(NO_DOWNLOAD, PATH=path, **extra)


class Scenarios:
    """The same cases for both shell tools. A subclass runs the script and returns (exit code, output)."""

    def writes(self):
        log = self.log.read_text(encoding="utf-8", errors="replace") if self.log.exists() else ""
        return [line for line in log.splitlines() if "write_flash" in line]

    def test_one_board_is_named_before_the_erase_question_and_the_write_is_pinned_to_it(self):
        rc, out = self.run_tool("4\nERASE\n")
        self.assertEqual(rc, 0, out)
        self.assertIn(MAC, out)
        self.assertIn(PORT, out)
        self.assertLess(out.index(MAC), out.index("Type ERASE"), out)
        w = self.writes()
        self.assertEqual(len(w), 1, out)
        self.assertIn(f"--port {PORT} ", w[0])
        self.assertNotIn("--port-filter", w[0])

    def test_two_boards_without_port_stop_before_the_question(self):
        rc, out = self.run_tool("4\nERASE\n", nports="2")
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn("Type ERASE", out)
        self.assertIn("--port", out)
        self.assertIn("Nothing was written", out)
        self.assertEqual(self.writes(), [], out)

    def test_yes_does_not_skip_the_check(self):
        rc, out = self.run_tool("", "--factory", "--yes", nports="2")
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(self.writes(), [], out)

    def test_two_boards_with_port_go_on(self):
        rc, out = self.run_tool("4\nERASE\n", "--port", PORT, nports="2")
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(self.writes()), 1, out)

    def test_a_board_that_cannot_be_read_is_not_erased(self):
        rc, out = self.run_tool("4\nERASE\n", mac=" ")
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn("Type ERASE", out)
        self.assertEqual(self.writes(), [], out)


def scratch(script, name):
    tmp = Path(tempfile.mkdtemp(prefix="flash3708-"))
    shutil.copy(script, tmp / name)
    (tmp / "tools" / "esptool").mkdir(parents=True)
    (tmp / IMAGE).write_bytes(b"\xe9merged")
    return tmp


@unittest.skipUnless(BASH, "bash not found")
class Sh(Scenarios, unittest.TestCase):
    def setUp(self):
        self.tmp = scratch(SH, "flash_otgw.sh")
        fake = self.tmp / "tools" / "esptool" / "esptool"
        fake.write_text(FAKE_ESPTOOL, encoding="utf-8", newline="\n")
        fake.chmod(0o755)
        self.fake = fake
        self.log = self.tmp / "esptool.log"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_tool(self, answers, *args, nports="1", mac=MAC):
        (self.tmp / "answers.txt").write_text(answers, encoding="utf-8", newline="\n")
        extra = {"FAKE_LOG": str(self.log), "FAKE_NPORTS": nports, "FAKE_MAC": mac, "FAKE_UNIT": "127.0.0.1:9", "FAKE_PORT": PORT,
                 "OTGW_FLASH_TTY": str(self.tmp / "answers.txt")}
        env = dict(os.environ, **fake_only_env(self.fake.parent, self.fake, FAKE_ESPTOOL.encode("utf-8"), extra))
        r = subprocess.run([BASH, "flash_otgw.sh", "--board", "esp32", *args], cwd=self.tmp, env=env, capture_output=True,
                           text=True, timeout=120, stdin=subprocess.DEVNULL)
        only_fake_ports(r.stdout + r.stderr + (self.log.read_text(encoding="utf-8") if self.log.exists() else ""))
        return r.returncode, r.stdout + r.stderr


@unittest.skipUnless(os.name == "nt", "cmd.exe only")
class Bat(Scenarios, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake_dir = Path(tempfile.mkdtemp(prefix="fake3708-"))
        if not fake_esptool_exe(cls.fake_dir / "esptool.exe"):
            raise unittest.SkipTest("no csc.exe for the fake esptool")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.fake_dir, ignore_errors=True)

    def setUp(self):
        self.tmp = scratch(BAT, "flash_otgw.bat")
        shutil.copy(self.fake_dir / "esptool.exe", self.tmp / "tools" / "esptool" / "esptool.exe")
        self.log = self.tmp / "esptool.log"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_tool(self, answers, *args, nports="1", mac=MAC):
        line = f'"{CMD}" /d /c ""{self.tmp / "flash_otgw.bat"}" --board esp32 {" ".join(args)}"'
        extra = {"FAKE_LOG": str(self.log), "FAKE_NPORTS": nports, "FAKE_MAC": mac, "FAKE_PORT": PORT, "OTGW_FLASH_STDIN": "1"}
        tools = self.tmp / "tools" / "esptool"
        env = fake_only_env(tools, tools / "esptool.exe", (self.fake_dir / "esptool.exe").read_bytes(), extra)
        rc, out = run_cmd(line, self.tmp, answers.replace("\n", "\r\n").encode("utf-8"), env)   # set /p needs CRLF
        only_fake_ports(out + (self.log.read_text(encoding="utf-8", errors="replace") if self.log.exists() else ""))
        return rc, out


class Esp(unittest.TestCase):
    """flash_esp.py -e: the real main(), fake serial port list, esptool calls recorded."""

    def run_main(self, ports, typed, *argv, mac=MAC):
        fe = load()
        calls, run_log = [], []
        comports = [types.SimpleNamespace(device=p, vid=0x303A, pid=0x1001) for p in ports]
        list_ports = types.ModuleType("serial.tools.list_ports")
        list_ports.comports = lambda: comports
        tools = types.ModuleType("serial.tools")
        tools.list_ports = list_ports
        serial = types.ModuleType("serial")
        serial.tools = tools

        real_run = subprocess.run

        def fake_run(cmd, *a, **kw):
            text = " ".join(map(str, cmd)) if isinstance(cmd, (list, tuple)) else str(cmd)
            if "esptool" not in text:
                return real_run(cmd, *a, **kw)
            if "read_mac" not in text:
                raise RuntimeError(f"esptool would have run for real: {text}")
            run_log.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout=f"MAC: {mac.lower()}\n" if mac else "no chip\n", stderr="")

        answers = iter(typed)
        out = io.StringIO()

        def fake_input(prompt=""):
            out.write(prompt)
            return next(answers)

        patches = [
            mock.patch.dict(sys.modules, {"serial": serial, "serial.tools": tools, "serial.tools.list_ports": list_ports}),
            mock.patch.object(sys, "argv", ["flash_esp.py", "--board", "esp32", *argv]),
            mock.patch.object(sys, "stdin", Terminal("")),
            mock.patch.object(fe, "check_esptool", return_value=True),
            mock.patch.object(fe, "check_build_artifacts", return_value={"merged_full": ARTIFACT}),
            mock.patch.object(fe, "esptool_subcmd", side_effect=lambda name: name),
            mock.patch.object(fe, "flash_device", side_effect=lambda **kw: calls.append(kw) or True),
            mock.patch.object(fe.subprocess, "run", side_effect=fake_run),
            mock.patch("builtins.input", side_effect=fake_input),
        ]
        code = None
        with contextlib.ExitStack() as stack:
            for p in patches:
                stack.enter_context(p)
            seen = fe.detect_serial_ports()
            if seen != sorted(ports):
                raise RuntimeError(f"the port list is not the fake one: {seen}")
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(out))
            try:
                fe.main()
            except SystemExit as e:
                code = e.code
        return code, calls, out.getvalue()

    def test_erase_names_port_and_mac_before_proceed(self):
        code, calls, out = self.run_main([PORT], ["1", "RESET", ""], "-e")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(calls), 1, out)
        self.assertEqual(calls[0]["port"], PORT)
        self.assertIn(MAC, out)
        self.assertLess(out.index(MAC), out.index("Proceed?"), out)

    def test_erase_with_two_boards_and_no_port_stops(self):
        for argv, typed in ((("-e",), ["1", "RESET", ""]), (("-e", "--yes", "-f", str(ARTIFACT), "-s", str(ARTIFACT)), [])):
            with self.subTest(argv=argv):
                code, calls, out = self.run_main([PORT, PORT2], typed, *argv)
                self.assertEqual(calls, [], out)
                self.assertNotEqual(code, 0, out)
                self.assertIn("--port", out)

    def test_erase_with_two_boards_and_port_goes_on(self):
        code, calls, out = self.run_main([PORT, PORT2], ["1", "RESET", ""], "-e", "-p", PORT2)
        self.assertEqual(code, 0, out)
        self.assertEqual(calls[0]["port"], PORT2)

    def test_erase_of_a_board_that_cannot_be_read_stops(self):
        code, calls, out = self.run_main([PORT], ["1", "RESET", ""], "-e", mac="")
        self.assertEqual(calls, [], out)
        self.assertIn("no chip", out, "what esptool said is shown, not swallowed")
        self.assertNotEqual(code, 0, out)

    def test_one_adapter_with_a_tty_and_a_cu_name_on_macos_is_one_board(self):
        fe = load()
        pair = ["/dev/cu.usbserial-10", "/dev/tty.usbserial-10"]
        with mock.patch.object(fe, "board_ports", return_value=[]), mock.patch.object(fe, "detect_serial_ports", return_value=pair), \
                mock.patch.object(fe.platform, "system", return_value="Darwin"), \
                mock.patch.object(fe, "read_board_mac", return_value=MAC), contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(fe.identify_erase_board("esp32", pair[0], False))


if __name__ == "__main__":
    unittest.main(verbosity=2)
