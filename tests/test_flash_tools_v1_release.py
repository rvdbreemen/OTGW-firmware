#!/usr/bin/env python3
"""The 1.x flash tools download the newest stable v1 release only (TASK-3117).

Runs the real flash_otgw.sh, flash_otgw.bat and flash_esp.py against a small
web server on this computer that answers like GitHub, where v2.0.0 is "latest".
Only the two GitHub addresses in the copy of the tool are changed, so curl,
wget, PowerShell and Python make real requests. A stand-in for esptool writes
down its arguments. No request leaves this computer and nothing is flashed.

flash_otgw.sh runs on Linux or in WSL, flash_otgw.bat on Windows, flash_esp.py
on both. Set FLASH_DIR to test the tools of another checkout.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(os.environ.get("FLASH_DIR", Path(__file__).resolve().parent.parent))
REPO = "rvdbreemen/OTGW-firmware"
LINUX, WINDOWS = sys.platform.startswith("linux"), sys.platform == "win32"


def names(tag):
    v = tag[1:] + "+abc1234"
    if tag.startswith("v2"):
        return [f"OTGW-firmware-esp32-combo-{v}.ino.bin", f"OTGW-firmware-esp32-combo-{v}.littlefs.bin"]
    return [f"OTGW-firmware-{v}.ino.bin", f"OTGW-firmware.{v}.littlefs.bin"]


class FakeGitHub:
    def __init__(self):
        self.tags = ["v1.10.0", "v1.2.0", "v1.9.0"]  # by name, as GitHub sorts them
        self.no_release, self.prerelease, self.draft = set(), set(), set()
        self.fail = {}        # part of a path -> HTTP status
        self.page_size = None
        self.corrupt = False
        self.log = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                path = unquote(self.path)
                fake.log.append(path)
                status, body, headers = fake.answer(path)
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def file(self, tag, name):
        if name == "SHA256SUMS":
            return "".join(f"{hashlib.sha256(self.file(tag, n)).hexdigest()} *{n}\n" for n in names(tag)).encode()
        return f"{tag} {name}\n".encode() * 40

    def release(self, tag):
        return {"tag_name": tag, "name": tag, "draft": tag in self.draft, "prerelease": tag in self.prerelease,
                "assets": [{"name": n, "size": 1, "browser_download_url": f"{self.url}/{REPO}/releases/download/{tag}/{n}"}
                           for n in names(tag) + ["SHA256SUMS"]],
                "body": 'text with "prerelease": true and "draft": true in it'}

    def answer(self, path):
        for part, status in self.fail.items():
            if part in path:
                return status, b'{"message":"refused"}', {}
        # GitHub sends its JSON on one line.
        js = lambda x, **h: (200, json.dumps(x, separators=(",", ":")).encode(), {"Content-Type": "application/json", **h})
        api = f"/repos/{REPO}/"
        if path == api + "releases/latest":
            return js(self.release("v2.0.0"))
        path, _, query = path.partition("?")
        if path == api + "git/matching-refs/tags/v1":
            refs = [{"ref": "refs/tags/" + t, "object": {"type": "commit"}} for t in self.tags]
            if not self.page_size:
                return js(refs)
            page = int(query.partition("page=")[2] or 1)
            link = f'<{self.url}{path}?page=1>; rel="first"'
            if page * self.page_size < len(refs):
                link += f', <{self.url}{path}?page={page + 1}>; rel="next"'
            return js(refs[(page - 1) * self.page_size:page * self.page_size], Link=link)
        if path.startswith(api + "releases/tags/"):
            tag = path.rsplit("/", 1)[1]
            if tag in self.tags and tag not in self.no_release:
                return js(self.release(tag))
        for start, tag in ((f"/{REPO}/releases/latest/download/", "v2.0.0"), (f"/{REPO}/releases/download/", None)):
            if path.startswith(start):
                rest = path[len(start):]
                tag, name = (tag, rest) if tag else rest.split("/", 1)
                if name in names(tag) + ["SHA256SUMS"]:
                    data = self.file(tag, name)
                    if self.corrupt and name != "SHA256SUMS":
                        data = data[:-1] + b"x"
                    return 200, data, {"Content-Type": "application/octet-stream"}
        return 404, b'{"message":"Not Found"}', {}


class Cases:
    """The same cases for every tool. A subclass sets the tool and the command."""
    TOOL = ""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="flashv1_"))
        self.addCleanup(shutil.rmtree, self.d, True)
        self.gh = FakeGitHub()
        self.addCleanup(self.gh.close)
        self.env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH" and not k.lower().endswith("_proxy")}
        self.env.update(T_ARGS=str(self.d / "args.txt"), PYTHONUTF8="1", TMPDIR=str(self.d), TEMP=str(self.d), TMP=str(self.d))
        self.install()

    def copy_tool(self, url=None):
        text = (ROOT / self.TOOL).read_bytes()
        if not WINDOWS:
            text = text.replace(b"\r\n", b"\n")
        for host in (b"https://api.github.com", b"https://github.com"):
            self.assertIn(host, text)
            text = text.replace(host, (url or self.gh.url).encode())
        (self.d / self.TOOL).write_bytes(text)

    def run_tool(self):
        r = subprocess.run(self.command(), cwd=self.d, env=self.env, stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=120)
        f = self.d / "args.txt"
        esptool = f.read_text(encoding="utf-8").splitlines() if f.exists() else None
        out = r.stdout + r.stderr
        self.assertFalse([p for p in self.gh.log if "/latest" in p], f"{out}\nesptool got: {esptool}")
        return r.returncode, out, esptool

    def assert_flashed(self, tag):
        rc, out, esptool = self.run_tool()
        self.assertEqual(rc, 0, out)
        self.assertIsNotNone(esptool, out)
        files = [Path(a) for a in esptool if a.endswith(".bin")]
        self.assertEqual([f.name for f in files], names(tag), out)
        self.assertEqual([f.read_bytes() for f in files], [self.gh.file(tag, n) for n in names(tag)])
        self.assertIn(tag[1:], out)

    def assert_stopped(self, *texts, code=1):
        rc, out, esptool = self.run_tool()
        self.assertIsNone(esptool, out)
        self.assertEqual(rc, code, out)
        for t in texts:
            self.assertIn(t, out)
        self.assertEqual(list(self.d.rglob("OTGW-firmware[-.][0-9]*.bin")), [], out)
        return out

    def test_newest_v1_not_latest(self):
        self.assert_flashed("v1.10.0")  # 1.10 is newer than 1.9

    def test_beta_and_other_tags_are_skipped(self):
        self.gh.tags += ["v1.10.1-beta.1", "v1.11.0-fix", "v1.12", "v1.x", "v10.0.0"]
        self.assert_flashed("v1.10.0")

    def test_tag_without_stable_release_is_skipped(self):
        self.gh.tags += ["v1.10.1", "v1.10.2", "v1.10.3"]
        self.gh.no_release, self.gh.prerelease, self.gh.draft = {"v1.10.1"}, {"v1.10.2"}, {"v1.10.3"}
        self.assert_flashed("v1.10.0")

    def test_every_page_of_the_tag_list_is_read(self):
        self.gh.tags, self.gh.page_size = ["v1.2.0", "v1.3.0", "v1.4.0", "v1.5.0", "v1.6.0"], 2
        self.assert_flashed("v1.6.0")

    def test_request_limit_stops(self):
        for part in ("matching-refs", "releases/tags"):
            with self.subTest(part=part):
                self.gh.fail = {part: 403}
                self.assert_stopped("403", "limit", f"{REPO}/releases", "v1")

    def test_server_error_stops(self):
        for part in ("matching-refs", "releases/tags"):
            with self.subTest(part=part):
                self.gh.fail = {part: 500}
                self.assert_stopped("500", f"{REPO}/releases", "v1")

    def test_no_network_stops(self):
        self.gh.close()
        self.assert_stopped("internet", f"{REPO}/releases", "v1")

    def test_no_stable_v1_release_stops(self):
        self.gh.no_release = set(self.gh.tags)
        self.assert_stopped(f"{REPO}/releases")

    def test_missing_file_stops(self):
        for part in ("SHA256SUMS", ".littlefs.bin"):
            with self.subTest(part=part):
                self.gh.fail = {part: 404}
                self.assert_stopped("404", f"{REPO}/releases")

    def test_changed_file_is_not_flashed_and_not_kept(self):
        self.gh.corrupt = True
        self.assert_stopped("SHA256 mismatch", code=self.MISMATCH)

    MISMATCH = 3


class LocalFiles:
    """The scripts first look for files next to them."""

    def put(self, *tags):
        for n in [n for t in tags for n in names(t)]:
            (self.d / n).write_bytes(b"local")

    def test_2x_files_next_to_the_script_are_ignored(self):
        self.put("v2.0.0")
        self.assert_flashed("v1.10.0")

    def test_newest_local_files_are_used_without_download(self):
        self.put("v1.9.0", "v2.0.0", "v1.10.0", "v1.2.0")
        rc, out, esptool = self.run_tool()
        self.assertEqual(rc, 0, out)
        self.assertEqual([Path(a).name for a in esptool if a.endswith(".bin")], names("v1.10.0"), out)
        self.assertEqual(self.gh.log, [])


@unittest.skipUnless(LINUX, "run this on Linux or in WSL")
class ShCurl(LocalFiles, Cases, unittest.TestCase):
    TOOL = "flash_otgw.sh"

    def install(self):
        self.copy_tool()
        t = self.d / "tools/esptool/esptool"
        t.parent.mkdir(parents=True)
        t.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$T_ARGS"\n')
        t.chmod(0o755)

    def command(self):
        return ["bash", str(self.d / self.TOOL), "--yes", "--no-sudo", "--port", "/dev/null"]


class ShWget(ShCurl):
    def install(self):
        super().install()
        b = self.d / "bin"
        b.mkdir()
        for folder in ("/bin", "/usr/bin"):
            for f in os.listdir(folder):
                if f != "curl" and not (b / f).is_symlink():
                    (b / f).symlink_to(f"{folder}/{f}")
        self.env["PATH"] = str(b)


@unittest.skipUnless(WINDOWS, "flash_otgw.bat runs on Windows only")
class Bat(LocalFiles, Cases, unittest.TestCase):
    TOOL = "flash_otgw.bat"

    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp(prefix="flashv1_exe_"))
        cls.addClassCleanup(shutil.rmtree, cls.base, True)
        (cls.base / "stub.cs").write_text(
            'public static class Stub { public static int Main(string[] a) {'
            ' System.IO.File.WriteAllLines(System.Environment.GetEnvironmentVariable("T_ARGS"), a); return 0; } }')
        env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
        subprocess.run(["powershell", "-NoProfile", "-Command", "Add-Type -TypeDefinition (Get-Content -Raw stub.cs) "
                        "-OutputAssembly esptool.exe -OutputType ConsoleApplication"], cwd=cls.base, env=env, check=True)

    def install(self):
        self.copy_tool()
        (self.d / "tools/esptool").mkdir(parents=True)
        shutil.copy(self.base / "esptool.exe", self.d / "tools/esptool")

    def command(self):
        return ["cmd", "/c", ".\\" + self.TOOL, "--yes", "--port", "COM3"]


class Py(Cases, unittest.TestCase):
    TOOL = "flash_esp.py"
    MISMATCH = 1

    def install(self):
        self.copy_tool()
        shutil.copy(ROOT / "config.py", self.d)
        (self.d / "esptool.py").write_text(
            "import os, sys\nif 'write_flash' in sys.argv:\n"
            "    open(os.environ['T_ARGS'], 'w', encoding='utf-8').write('\\n'.join(sys.argv[1:]))\n")

    def command(self):
        return [sys.executable, self.TOOL, "--download", "--no-interactive", "--port", "TEST"]


if __name__ == "__main__":
    unittest.main()
