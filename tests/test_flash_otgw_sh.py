#!/usr/bin/env python3
"""flash_otgw.sh (TASK-3715): a port of an unknown board is never picked.

Runs the real script in a temporary folder, on Linux (on Windows: through WSL).
Stand-ins take the place of esptool (writes down its arguments), ls (lists the
serial ports), uname and ioreg. The Linux case reads a copy of the USB part of
/sys. No serial port is opened and nothing is flashed. The ioreg text is
written by hand after the format of ioreg, it is no recording from a Mac.

Set FLASH_SH to test another copy of the script, for example an older one.
"""
import os
import select
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SH = Path(os.environ.get("FLASH_SH", ROOT / "flash_otgw.sh"))

IOREG = '''+-o USB3.0 Hub@14100000  <class IOUSBHostDevice, id 0x100000a01, registered, matched, active, busy 0 (5 ms), retain 30>
  | {
  |   "idProduct" = 2065
  |   "idVendor" = 1507
  |   "USB Product Name" = "USB3.0 Hub"
  | }
  |
  +-o Other Board@14110000  <class IOUSBHostDevice, id 0x100000a10, registered, matched, active, busy 0 (5 ms), retain 30>
  | | {
  | |   "idProduct" = 4097
  | |   "idVendor" = 12346
  | |   "USB Product Name" = "Other Board"
  | | }
  | |
  | +-o IOSerialBSDClient  <class IOSerialBSDClient, id 0x100000a13, registered, matched, active, busy 0 (0 ms), retain 5>
  |     {
  |       "IOCalloutDevice" = "/dev/cu.usbmodem1101"
  |       "IODialinDevice" = "/dev/tty.usbmodem1101"
  |     }
  |
  +-o USB Serial@14120000  <class IOUSBHostDevice, id 0x100000a20, registered, matched, active, busy 0 (5 ms), retain 30>
    | {
    |   "idProduct" = 29987
    |   "idVendor" = 6790
    |   "USB Product Name" = "USB Serial"
    | }
    |
    +-o AppleUSBCHCOM  <class AppleUSBCHCOM, id 0x100000a22, registered, matched, active, busy 0 (1 ms), retain 7>
      | {
      |   "IOClass" = "AppleUSBCHCOM"
      | }
      |
      +-o IOSerialBSDClient  <class IOSerialBSDClient, id 0x100000a23, registered, matched, active, busy 0 (0 ms), retain 5>
          {
            "IOCalloutDevice" = "/dev/cu.usbserial-1120"
            "IODialinDevice" = "/dev/tty.usbserial-1120"
          }
'''
OTHER, CH340 = "/dev/cu.usbmodem1101", "/dev/cu.usbserial-1120"


@unittest.skipUnless(sys.platform.startswith("linux"), "run this on Linux or in WSL")
class FlashSh(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="flashsh_"))
        self.addCleanup(shutil.rmtree, self.d, True)
        for name in ("OTGW-firmware-1.2.3.ino.bin", "OTGW-firmware.1.2.3.littlefs.bin"):
            (self.d / name).write_bytes(b"x")
        (self.d / "sys").mkdir()
        text = SH.read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertIn('sys="/sys/class/tty/', text)
        (self.d / "flash_otgw.sh").write_text(text.replace("/sys/class/tty/", f"{self.d}/sys/"), encoding="utf-8")
        (self.d / "ioreg.txt").write_text(IOREG)
        self.tool("tools/esptool/esptool", 'printf "%s\\n" "$@" > "$T/args.txt"')
        self.tool("bin/ls", 'case "$*" in */dev/tty*|*/dev/cu.*) printf "%s\\n" $T_PORTS ;; *) exec /bin/ls "$@" ;; esac')
        self.tool("bin/ioreg", 'cat "$T/ioreg.txt"')
        # gawk accepts more than the awk of macOS, so use a plain awk.
        plain = shutil.which("original-awk") or shutil.which("mawk")
        self.assertTrue(plain, "install mawk: this test needs an awk that is not gawk")
        self.tool("bin/awk", f'exec {plain} "$@"')
        self.tool("bin/uname", 'case "${1:-}" in -m) echo x86_64 ;; *) echo "$T_OS" ;; esac')

    def tool(self, name, body):
        p = self.d / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(p.stat().st_mode | stat.S_IXUSR)

    def usb(self, port, vid, pid):
        d = self.d / "sys" / Path(port).name / "device"
        d.mkdir(parents=True)
        (d / "idVendor").write_text(vid + "\n")
        (d / "idProduct").write_text(pid + "\n")

    def run_sh(self, *args, system="Linux", ports=(), answer=None):
        """answer None: stdin is no terminal. Otherwise: a terminal where answer is typed."""
        env = dict(os.environ, T=str(self.d), T_OS=system, T_PORTS=" ".join(ports),
                   PATH=f"{self.d}/bin:{os.environ['PATH']}")
        cmd = ["bash", str(self.d / "flash_otgw.sh"), *args]
        if answer is None:
            r = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
            rc, out = r.returncode, r.stdout + r.stderr
        else:
            import pty  # not on Windows
            master, slave = pty.openpty()
            p = subprocess.Popen(cmd, env=env, stdin=slave, stdout=slave, stderr=slave)
            os.close(slave)
            out, typed, end = "", False, time.time() + 30
            while time.time() < end:
                if select.select([master], [], [], 0.1)[0]:
                    try:
                        data = os.read(master, 4096)
                    except OSError:
                        break
                    if not data:
                        break
                    out += data.decode(errors="replace")
                if "Enter the port" in out and not typed:
                    os.write(master, answer.encode())
                    typed = True
            os.close(master)
            if p.poll() is None and time.time() >= end:
                p.kill()
            rc = p.wait()
        f = self.d / "args.txt"
        esptool = f.read_text().splitlines() if f.exists() else None
        return rc, out, esptool

    def assert_flashed(self, res, port):
        rc, out, esptool = res
        self.assertEqual(rc, 0, out)
        self.assertIsNotNone(esptool, out)
        self.assertEqual(esptool[esptool.index("--port") + 1], port, out)

    def assert_stopped(self, res):
        rc, out, esptool = res
        self.assertIsNone(esptool, out)
        self.assertEqual(rc, 1, out)

    def test_linux_known_adapter_is_used(self):
        self.usb("/dev/ttyACM0", "303a", "1001")
        self.usb("/dev/ttyUSB0", "1a86", "7523")
        self.assert_flashed(self.run_sh("--yes", ports=("/dev/ttyACM0", "/dev/ttyUSB0")), "/dev/ttyUSB0")

    def test_macos_known_adapter_is_used(self):
        self.assert_flashed(self.run_sh("--yes", system="Darwin", ports=(OTHER, CH340)), CH340)

    def test_macos_second_silabs_port_is_seen(self):
        ports = ("/dev/cu.SLAB_USBtoUART", "/dev/cu.SLAB_USBtoUART7")
        dev = ("+-o CP2102@1410000%d  <class IOUSBHostDevice, id 0x%d, registered>\n"
               '  {\n    "idProduct" = 60000\n    "idVendor" = 4292\n  }\n'
               "  +-o IOSerialBSDClient  <class IOSerialBSDClient, id 0x9%d>\n"
               '      {\n        "IOCalloutDevice" = "%s"\n      }\n')
        (self.d / "ioreg.txt").write_text("".join(dev % (i, i, i, p) for i, p in enumerate(ports)))
        self.assert_flashed(self.run_sh("--yes", system="Darwin", ports=ports[1:]), ports[1])
        (self.d / "args.txt").unlink()
        self.assert_stopped(self.run_sh("--yes", system="Darwin", ports=ports))
        # ls is a stand-in, so check the real pattern as well.
        self.assertIn("/dev/cu.SLAB_USBtoUART*", (self.d / "flash_otgw.sh").read_text(encoding="utf-8"))

    def test_unknown_adapter_without_terminal_stops(self):
        for system, port in (("Linux", "/dev/ttyACM0"), ("Darwin", OTHER)):
            with self.subTest(system=system):
                res = self.run_sh("--yes", system=system, ports=(port,))
                self.assert_stopped(res)
                self.assertIn("--port", res[1])
                self.assertIn(port, res[1])

    def test_two_known_adapters_ask(self):
        self.usb("/dev/ttyUSB0", "10c4", "ea60")
        self.usb("/dev/ttyUSB1", "1a86", "7523")
        ports = ("/dev/ttyUSB0", "/dev/ttyUSB1")
        res = self.run_sh("--yes", ports=ports, answer="\n")
        self.assertIn("Enter the port", res[1])
        self.assert_stopped(res)
        self.assert_stopped(self.run_sh("--yes", ports=ports))

    def test_no_port_at_all_stops(self):
        self.assert_stopped(self.run_sh("--yes"))

    def test_unknown_adapter_asks(self):
        # /dev/null stands for the typed port: it is a character device too.
        res = self.run_sh("--yes", ports=("/dev/ttyACM0",), answer="/dev/null\n")
        self.assertIn("/dev/ttyACM0", res[1][:res[1].index("Enter the port")])
        self.assert_flashed(res, "/dev/null")

    def test_wrong_answer_stops(self):
        for answer in ("\n", "   \n", "banana\n", "/dev/does-not-exist\n", "/tmp\n", "\x04"):
            with self.subTest(answer=answer):
                res = self.run_sh("--yes", ports=("/dev/ttyACM0",), answer=answer)
                self.assertIn("Enter the port", res[1])
                self.assert_stopped(res)

    def test_given_port_is_used(self):
        self.assert_flashed(self.run_sh("--yes", "--port", "/dev/ttyACM0"), "/dev/ttyACM0")


if __name__ == "__main__":
    unittest.main()
