#!/usr/bin/env python3
"""flash_otgw.bat (TASK-3715, TASK-3825): hash check, crashes, port choice, erase warning.

Runs the real script in a temporary folder. A small stub takes the place of
esptool.exe (writes down its arguments) and of powershell.exe (serves the
downloads and the detected port from the test, passes everything else to the
real Windows PowerShell). No network, no serial port, nothing is flashed.

Set FLASH_BAT to test another copy of the script, for example an older one.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAT = Path(os.environ.get("FLASH_BAT", ROOT / "flash_otgw.bat"))
WINPS = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
PWSH = shutil.which("pwsh")

STUB = r'''
using System; using System.IO; using System.Diagnostics; using System.Reflection;
public static class Stub {
  static string E(string n) { return Environment.GetEnvironmentVariable(n) ?? ""; }
  public static int Main(string[] a) {
    string me = Path.GetFileNameWithoutExtension(Assembly.GetExecutingAssembly().Location).ToLower();
    if (me == "esptool") { File.WriteAllLines(E("T_ARGS"), a); return int.Parse(E("T_ESPTOOL_RC")); }
    if (E("T_PS_CRASH") != "" && Environment.CommandLine.Contains(E("T_PS_CRASH"))) return -1073741819;
    string raw = Environment.CommandLine;
    raw = raw.StartsWith("\"") ? raw.Substring(raw.IndexOf('"', 1) + 1) : raw.Substring(raw.IndexOf(' ') + 1);
    if (raw.Contains("OTGW_DP_LIST") && E("T_PORT_SET") == "1") { Console.WriteLine(E("T_PORT")); return 0; }
    if (E("T_DEVICES") != "") raw = raw.Replace("Get-PnpDevice -Class Ports -PresentOnly -ErrorAction SilentlyContinue", E("T_DEVICES"));
    if (raw.Contains("Invoke-WebRequest")) {
      if (E("OTGW_DL_DIR") != "") {
        foreach (string f in Directory.GetFiles(E("T_RELEASE"))) File.Copy(f, Path.Combine(E("OTGW_DL_DIR"), Path.GetFileName(f) + (f.EndsWith(".bin") ? ".part" : "")), true);
        return 0;
      }
      if (E("OTGW_DL_URL").EndsWith("win64.zip")) { File.Copy(E("T_ZIP"), E("OTGW_DL_OUT"), true); return 0; }
      Console.WriteLine("TEST: unexpected download"); return 9;
    }
    if (E("T_NOHASH") == "1") raw = raw.Replace("Get-FileHash", "Get-FileHashMissing");
    ProcessStartInfo i = new ProcessStartInfo(E("T_WINPS"), raw); i.UseShellExecute = false;
    Process p = Process.Start(i); p.WaitForExit(); return p.ExitCode;
  }
}
'''


@unittest.skipUnless(sys.platform == "win32", "flash_otgw.bat runs on Windows only")
class FlashBat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp(prefix="flashbat_"))
        (cls.base / "stub.cs").write_text(STUB, encoding="ascii")
        env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
        subprocess.run([str(WINPS), "-NoProfile", "-Command",
                        "Add-Type -TypeDefinition (Get-Content -Raw stub.cs) -OutputAssembly stub.exe "
                        "-OutputType ConsoleApplication"], cwd=cls.base, env=env, check=True)
        with zipfile.ZipFile(cls.base / "esptool.zip", "w") as z:
            z.write(cls.base / "stub.exe", "esptool-win64/esptool.exe")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def run_bat(self, *args, port=None, download=False, corrupt=False, nohash=False, via_pwsh=False, stdin="", devices=(),
                esptool_rc=0, ps_crash=""):
        d = Path(tempfile.mkdtemp(dir=self.base))
        rel = d / "release"
        rel.mkdir()
        sums = []
        for name in ("OTGW-firmware-1.2.3.ino.bin", "OTGW-firmware.1.2.3.littlefs.bin"):
            data = name.encode() * 50
            sums.append(f"{hashlib.sha256(data).hexdigest()}  {name}\n")
            (rel / name).write_bytes(data + (b"x" if corrupt else b""))
            if not download:
                shutil.copy(rel / name, d)
        (rel / "SHA256SUMS").write_text("".join(sums), encoding="ascii", newline="\n")
        # Only the pinned hash changes: the test zip is not the real esptool.
        good = hashlib.sha256((self.base / "esptool.zip").read_bytes()).hexdigest()
        text, n = re.subn(rb'(ESPTOOL_SHA256_WIN64=)[0-9a-f]{64}', rb'\g<1>' + good.encode(), BAT.read_bytes())
        self.assertEqual(n, 1)
        (d / "flash_otgw.bat").write_bytes(text)
        shutil.copy(self.base / "stub.exe", d / "powershell.exe")
        if not download:
            (d / "tools/esptool").mkdir(parents=True)
            shutil.copy(self.base / "stub.exe", d / "tools/esptool/esptool.exe")
        env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
        env.update(T_ARGS=str(d / "args.txt"), T_RELEASE=str(rel), T_ZIP=str(self.base / "esptool.zip"),
                   T_WINPS=str(WINPS), T_NOHASH="1" if nohash else "0",
                   T_ESPTOOL_RC=str(esptool_rc), T_PS_CRASH=ps_crash,
                   T_PORT_SET="0" if port is None else "1", T_PORT=port or "",
                   T_DEVICES="; ".join("[pscustomobject]@{FriendlyName='Serial (%s)';InstanceId='%s\\VID_%s%sPID_%s\\1'}"
                                       % ((d[0], "FTDIBUS", d[1], "+", d[2]) if d[1] == "0403" else (d[0], "USB", d[1], "&", d[2]))
                                       for d in devices))
        if devices:
            env["T_DEVICES"] = "@(" + env["T_DEVICES"] + ")"
        env["PATH"] = str(d) + os.pathsep + env["PATH"]
        cmd = ["cmd", "/c", "flash_otgw.bat", *args]
        if via_pwsh:
            cmd = [PWSH, "-NoProfile", "-Command", "cmd /c flash_otgw.bat " + " ".join(args) + "; exit $LASTEXITCODE"]
        r = subprocess.run(cmd, cwd=d, env=env, input=stdin, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
        args_file = d / "args.txt"
        esptool = args_file.read_text().splitlines() if args_file.exists() else None
        return r.returncode, r.stdout + r.stderr, esptool

    def assert_flashed(self, res, port):
        rc, out, esptool = res
        self.assertEqual(rc, 0, out)
        self.assertIn("Flash complete", out)
        self.assertIsNotNone(esptool, out)
        self.assertEqual(esptool[esptool.index("--port") + 1], port, out)

    # --- hash check ---------------------------------------------------------
    def test_good_download_from_cmd(self):
        self.assert_flashed(self.run_bat("--yes", "--port", "COM3", download=True), "COM3")

    @unittest.skipUnless(PWSH, "PowerShell 7 is not installed")
    def test_good_download_from_powershell_7(self):
        res = self.run_bat("--yes", "--port", "COM3", download=True, via_pwsh=True)
        self.assertNotIn("mismatch", res[1])
        self.assert_flashed(res, "COM3")

    def test_changed_file_is_a_mismatch(self):
        rc, out, esptool = self.run_bat("--yes", "--port", "COM3", download=True, corrupt=True)
        self.assertEqual(rc, 3, out)
        self.assertIn("SHA256 mismatch", out)
        self.assertIsNone(esptool)

    def test_hash_that_cannot_be_calculated_is_not_a_mismatch(self):
        rc, out, esptool = self.run_bat("--yes", "--port", "COM3", download=True, nohash=True)
        self.assertEqual(rc, 3, out)
        self.assertIn("Could not calculate", out)
        self.assertNotIn("mismatch", out)
        self.assertIsNone(esptool)

    # --- crashes: Windows gives a negative exit code ------------------------
    def test_failed_write_is_reported(self):
        codes = (1, 2, -1, -1073741819)
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda c: self.run_bat("--yes", "--port", "COM3", esptool_rc=c), codes))
        for code, (rc, out, esptool) in zip(codes, results):
            with self.subTest(code=code):
                self.assertIsNotNone(esptool, out)
                self.assertEqual(rc, 1, out)
                self.assertIn("Flash failed", out)
                self.assertNotIn("Flash complete", out)

    def test_powershell_crash_stops_before_esptool(self):
        # Each text is in the command line of one PowerShell step of the script.
        steps = {"esptool download": "OTGW_DL_URL", "esptool hash": "OTGW_DL_EXPECTED", "esptool unzip": "Expand-Archive",
                 "release download": "OTGW_DL_DIR", "release hash": "OTGW_VAS_SUMS"}
        with ThreadPoolExecutor(5) as pool:
            results = list(pool.map(lambda text: self.run_bat("--yes", "--port", "COM3", download=True, corrupt=True,
                                                              ps_crash=text), steps.values()))
        for step, (rc, out, esptool) in zip(steps, results):
            with self.subTest(step=step):
                self.assertNotEqual(rc, 0, out)
                self.assertIsNone(esptool, out)
                self.assertNotIn("Flash complete", out)
                if step in ("esptool download", "esptool unzip", "release download"):
                    self.assertIn({"esptool download": "Could not download esptool", "esptool unzip": "Could not extract esptool",
                                   "release download": "Auto-download failed"}[step], out)

    # --- port choice --------------------------------------------------------
    def test_detected_port_is_used(self):
        self.assert_flashed(self.run_bat("--yes", port="COM12"), "COM12")

    def test_detection_takes_the_only_known_adapter(self):
        other, ch340, cp210x = ("COM3", "303A", "1001"), ("COM12", "1A86", "7523"), ("COM4", "10C4", "EA60")
        ftdi = ("COM9", "0403", "6001")
        self.assert_flashed(self.run_bat("--yes", devices=(other, ch340)), "COM12")
        self.assert_flashed(self.run_bat("--yes", devices=(other, ftdi)), "COM9")
        for devices in ((other,), (ch340, cp210x), (cp210x, ftdi)):
            with self.subTest(devices=devices):
                rc, out, esptool = self.run_bat("--yes", devices=devices)
                self.assertIn("Enter COM port", out)
                self.assertIn(devices[0][0], out)
                self.assertNotEqual(rc, 0, out)
                self.assertIsNone(esptool, out)

    def test_no_valid_detected_port_asks(self):
        cases = ("", " ", "\t", "COM", "COMx", "COM3 COM4", "COM3;", "COM;3", "COM3x4", "ttyS0")
        with ThreadPoolExecutor(5) as pool:
            results = list(pool.map(lambda found: self.run_bat("--yes", port=found), cases))
        for found, (rc, out, esptool) in zip(cases, results):
            with self.subTest(found=found):
                self.assertIn("Enter COM port", out)
                self.assertNotEqual(rc, 0, out)
                self.assertIsNone(esptool, out)

    def test_typed_port(self):
        self.assert_flashed(self.run_bat("--yes", port=" ", stdin="com7\n"), "com7")
        rc, out, esptool = self.run_bat("--yes", port=" ", stdin="7\n")
        self.assertNotEqual(rc, 0, out)
        self.assertIsNone(esptool, out)

    def test_wrong_port_argument(self):
        rc, out, esptool = self.run_bat("--yes", "--port", "banana")
        self.assertEqual(rc, 2, out)
        self.assertIsNone(esptool, out)

    def test_port_of_an_unknown_board_is_never_picked(self):
        self.assertNotIn(b"SERIALCOMM", BAT.read_bytes())

    # --- warning ------------------------------------------------------------
    def test_summary_names_what_is_erased(self):
        _, out, _ = self.run_bat("--yes", "--port", "COM3")
        summary = out[out.index("Ready to flash"):out.index("[STEP] Flashing")].lower()
        self.assertIn("settings", summary)
        self.assertIn("wifi login", summary)


if __name__ == "__main__":
    unittest.main()
