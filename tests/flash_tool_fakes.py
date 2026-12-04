"""Fakes for the flash tool tests: never a real esptool, never a real device.

fake_esptool_exe(dest)  compiles a tiny Windows exe (the .NET Framework csc.exe that ships with Windows)
                        that appends its arguments to the file named by the FAKE_LOG environment variable,
                        writes a partition table for read_flash (FAKE_LAYOUT=safeboot|legacy) and exits with
                        FAKE_RC (default 0). Returns False when csc.exe is missing (the test then skips).
run_cmd(command_line)   runs cmd.exe with exactly this command line (str = CreateProcess verbatim); stdin is a
                        FILE (a pipe lets the first `set /p` swallow every later answer).
"""
import os
import subprocess
import tempfile
from pathlib import Path

CMD = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "cmd.exe")
CSC = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"

FAKE_CS = r"""
using System; using System.IO; using System.Text;
class P { static int Main(string[] a) {
  string log = Environment.GetEnvironmentVariable("FAKE_LOG");
  if (log != null) File.AppendAllText(log, string.Join(" ", a) + "\n");
  if (Array.IndexOf(a, "read_mac") >= 0) {
    string np = Environment.GetEnvironmentVariable("FAKE_NPORTS");
    if (np != null && np != "0" && Array.IndexOf(a, "--port-filter") >= 0) Console.WriteLine("Found " + np + " serial ports...");
    Console.WriteLine("Serial port " + (Environment.GetEnvironmentVariable("FAKE_PORT") ?? "COM8"));
    Console.WriteLine("Connecting....");
    Console.WriteLine("MAC: " + (Environment.GetEnvironmentVariable("FAKE_MAC") ?? "00:00:00:00:00:00"));
    { string u2 = Environment.GetEnvironmentVariable("FAKE_UNIT"); if (u2 != null) try { new System.Net.WebClient().DownloadString("http://" + u2 + "/__reset"); } catch (Exception) { } }   // a real read_mac resets the board
    return 0;
  }
  if (Array.IndexOf(a, "write_flash") >= 0) {
    string u = Environment.GetEnvironmentVariable("FAKE_UNIT");
    if (u != null) try { new System.Net.WebClient().DownloadString("http://" + u + "/__flashed"); } catch (Exception) { }
  }
  bool rf = Array.IndexOf(a, "read_flash") >= 0;
  if (rf) {
    string layout = Environment.GetEnvironmentVariable("FAKE_LAYOUT") ?? "safeboot";
    byte[] pt = layout == "safeboot"
      ? Encoding.ASCII.GetBytes("\u00aaP\u0001\u0002nvs\0\0\0\0\0\0\0\0\0\0\0\0\0safeboot\0\0\0\0\0\0\0\0app0\0spiffs\0")
      : Encoding.ASCII.GetBytes("\u00aaP\u0001\u0002nvs\0\0\0\0\0\0\0\0\0\0\0\0\0app0\0app1\0spiffs\0");
    File.WriteAllBytes(a[a.Length - 1], pt);
  }
  string rc = Environment.GetEnvironmentVariable("FAKE_RC");
  return rc == null ? 0 : int.Parse(rc);
} }
"""


def fake_esptool_exe(dest: Path) -> bool:
    if not CSC.exists():
        return False
    work = Path(tempfile.mkdtemp(prefix="fake-esptool-src-"))
    src = work / "fake.cs"
    src.write_text(FAKE_CS, encoding="utf-8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([str(CSC), "/nologo", "/optimize", f"/out:{dest}", str(src)], capture_output=True, timeout=120)
    return r.returncode == 0 and dest.exists()


def run_cmd(command_line, cwd, stdin_bytes=b"", env_extra=None, timeout=120):
    """Run cmd.exe with this exact command line. stdin_bytes goes in through a file (None = NUL)."""
    env = dict(os.environ)
    env.pop("OTGW_PAUSE_CHILD", None)
    env.update(env_extra or {})
    if stdin_bytes is None:
        stdin = subprocess.DEVNULL
        holder = None
    else:
        holder = tempfile.NamedTemporaryFile(prefix="stdin-", delete=False)
        holder.write(stdin_bytes)
        holder.close()
        stdin = open(holder.name, "rb")
    try:
        p = subprocess.run(command_line, cwd=cwd, stdin=stdin, capture_output=True, timeout=timeout, env=env)
    finally:
        if holder is not None:
            stdin.close()
            os.unlink(holder.name)
    return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")
