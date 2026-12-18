#!/usr/bin/env python3
"""TASK-3364 / ADR-321: scripts/check_pages_release.py checks the Pages side of a 2.x release.

Background: on 2026-12-10 the "Update from GitHub" page said "There is no newer release" for a unit on beta.577 although
beta.581 was public, because channels.json on GitHub Pages still named beta.558 (the release flow never pushed its Pages
step and nothing checked it). The script is run the way the release skill runs it, as a subprocess, against a local HTTP
server that stands in for GitHub Pages, the GitHub releases API and the release downloads, and a fake `gh`.

  1. A complete release passes, before it is published (--zip, --sums, --no-release) and after (zip and sums from the release).
  2. Every defect the check exists for is refused, with the matching FAIL line (RED_CASES).
  3. Only GET requests reach the server; --wait passes once the files appear and gives up at the deadline.
  4. Mutants: the marked line of every check (`# gate:<id>`) is replaced by `good = True`; the script then passes the
     defect it must refuse, so each red case above is the test that stops that mutant.
"""
import hashlib
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_pages_release.py"
SLUG = "rvdbreemen/OTGW-firmware"
BETA = "v2.0.0-beta.584"
OLD = "v2.0.0-beta.558"
APP = bytes(range(256)) * 40
FS = b"filesystem image " * 200
COMMIT = "783128077" + "a" * 31
SOAKED_APP = hashlib.sha256(APP).hexdigest()
SOAKED_FS = hashlib.sha256(FS).hexdigest()


def sha(b):
    return hashlib.sha256(b).hexdigest()


FAKE_GH = '''import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
if state.get("fail"):
    sys.stderr.write("gh: not logged in")
    sys.exit(1)
print(json.dumps({"status": state["status"], "commit": state["commit"]}))
'''


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body=b"", ctype="application/octet-stream"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        w = self.server.world
        w.requests.append(("GET", self.path))
        path = urllib.parse.unquote(self.path.split("?")[0])
        if path.startswith("/pages/"):
            p = w.pages / path[len("/pages/"):]
            if p.is_file():
                return self._send(200, p.read_bytes())
            return self._send(404)
        if path == f"/api/repos/{SLUG}/releases/tags/{w.tag}":
            return self._send(200, json.dumps(w.release_json()).encode(), "application/json")
        if path.startswith("/dl/") and path[len("/dl/"):] in w.assets:
            return self._send(200, w.assets[path[len("/dl/"):]])
        return self._send(404)

    def _other(self):
        self.server.world.requests.append((self.command, self.path))
        self._send(405)

    do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = _other


class World:
    """One release as the Pages site, the releases API, the downloads and gh show it; every part can be broken."""

    def __init__(self, test, tag=BETA, chan="beta"):
        self.tag, self.chan = tag, chan
        self.githash = "d4c9b7a"
        self.requests = []
        self.dir = Path(tempfile.mkdtemp(prefix="check-pages-"))
        test.addCleanup(shutil.rmtree, self.dir, True)
        self.pages = self.dir / "pages"
        self.app, self.fs = APP, FS
        self.release = {"draft": False, "prerelease": chan == "beta"}
        self.assets = {}
        self.zip_app = APP
        self.build = {"status": "built", "commit": COMMIT}
        self.write_pages()
        self.write_release()
        (self.dir / "fake_gh.py").write_text(FAKE_GH, encoding="utf-8")
        self.write_build()
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.world = self
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        test.addCleanup(self.server.server_close)
        test.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    # -- the Pages tree
    def manifest(self):
        files = [{"name": "app.bin", "role": "app", "size": len(APP), "sha256": SOAKED_APP},
                 {"name": "fs.bin", "role": "fs", "size": len(FS), "sha256": SOAKED_FS}]
        return {"schema": 1, "version": self.tag[1:], "tag": self.tag, "githash": self.githash, "channel": self.chan,
                "prerelease": self.chan == "beta", "release_url": f"https://github.com/{SLUG}/releases/tag/{self.tag}",
                "target": "esp32-combo", "partition_layout": "safeboot3", "needs_usb_from": "2.0.0-beta.522", "files": files}

    def write_channels(self, tag):
        entry = {"version": tag[1:], "tag": tag, "manifest": f"releases/{tag}/manifest.json"}
        ch = {"schema": 1, "stable": None, "beta": None}
        ch[self.chan] = entry
        (self.pages / "channels.json").write_text(json.dumps(ch, indent=2) + "\n", encoding="utf-8")

    def write_pages(self):
        rel = self.pages / "releases" / self.tag
        rel.mkdir(parents=True, exist_ok=True)
        (rel / "app.bin").write_bytes(self.app)
        (rel / "fs.bin").write_bytes(self.fs)
        (rel / "manifest.json").write_text(json.dumps(self.manifest(), indent=2) + "\n", encoding="utf-8")
        self.write_channels(self.tag)

    # -- the release: flash zip, SHA256SUMS, the API answer
    def write_release(self):
        self.zip_name = f"OTGW-firmware-esp32-combo-{self.tag[1:]}+d4c9b7a-flash.zip"
        zpath = self.dir / self.zip_name
        with zipfile.ZipFile(zpath, "w") as z:
            z.writestr("x.ino.bin", self.zip_app)
            z.writestr("x.littlefs.bin", FS)
            z.writestr("flash_otgw.bat", b"rem")
        self.zip_path = zpath
        self.assets = {self.zip_name: zpath.read_bytes(), "merged.bin": b"merged"}
        self.set_sums(sha(self.assets[self.zip_name]))

    def set_sums(self, zip_sha):
        text = f"{zip_sha}  {self.zip_name}\n{sha(b'merged')}  merged.bin\n"
        self.assets["SHA256SUMS"] = text.encode()
        self.sums_path = self.dir / "SHA256SUMS"
        self.sums_path.write_text(text, encoding="utf-8", newline="\n")

    def release_json(self):
        return {**self.release, "tag_name": self.tag, "assets": [
            {"name": n, "browser_download_url": f"{self.url}/dl/{urllib.parse.quote(n)}"} for n in self.assets]}

    def write_build(self):
        (self.dir / "gh_state.json").write_text(json.dumps(self.build), encoding="utf-8")

    # -- running the script
    def run(self, *extra, script=SCRIPT, tag=None):
        cmd = [sys.executable, "-I", str(script), "--tag", tag or self.tag, "--base-url", f"{self.url}/pages/",
               "--api-url", f"{self.url}/api", "--slug", SLUG,
               "--gh", sys.executable, "--gh", str(self.dir / "fake_gh.py"), "--gh", str(self.dir / "gh_state.json"), *extra]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        return p.returncode, p.stdout + p.stderr

    def pre(self):
        """The arguments of the run before the release is published."""
        return ["--zip", str(self.zip_path), "--sums", str(self.sums_path), "--no-release"]


def fails(out):
    return [ln for ln in out.splitlines() if ln.startswith("[FAIL]")]


# -- the defects: (id, what breaks, the world change, the minimal arguments that must catch it, the FAIL text, mutation point)
def d_channels_old(w):
    w.write_channels(OLD)


def d_manifest_flag(w):
    m = w.manifest()
    m["prerelease"] = False
    (w.pages / "releases" / w.tag / "manifest.json").write_text(json.dumps(m), encoding="utf-8")


def d_manifest_missing(w):
    shutil.rmtree(w.pages / "releases" / w.tag)


def d_image_bit(w):
    b = bytearray(APP)
    b[1000] ^= 1
    (w.pages / "releases" / w.tag / "app.bin").write_bytes(bytes(b))


def d_zip_differs(w):
    b = bytearray(APP)
    b[1000] ^= 1
    w.zip_app = bytes(b)
    w.write_release()


def d_sums_differ(w):
    w.set_sums("0" * 64)


def d_release_draft(w):
    w.release["draft"] = True


def d_build_running(w):
    w.build["status"] = "building"
    w.write_build()


def d_build_other_commit(w):
    w.build["commit"] = "b" * 40
    w.write_build()


def d_none(w):
    pass


RED_CASES = [
    # name, world change, args (None = w.pre()), expected FAIL text, mutation point
    ("channels.json still names the older beta", d_channels_old, ["--no-release", "--no-builds"], "channels.json beta names v2.0.0-beta.558", "MUT_CHANNELS"),
    ("manifest says prerelease false on the beta channel", d_manifest_flag, ["--no-release", "--no-builds"], "manifest releases/", "MUT_MANIFEST"),
    ("manifest and images were never pushed", d_manifest_missing, ["--no-release", "--no-builds"], "manifest not readable", None),
    ("one flipped bit in an image", d_image_bit, ["--no-release", "--no-builds"], "image app.bin", "MUT_IMAGE"),
    ("the images are not the soaked ones", d_none, ["--no-release", "--no-builds", "--expect-app-sha256", "0" * 64], "equals the soaked sha256", "MUT_SOAKED"),
    ("the zip holds another .ino.bin than Pages", d_zip_differs, "pre", "Pages images equal the .ino.bin", "MUT_ZIP"),
    ("SHA256SUMS names another sha for the zip", d_sums_differ, "pre", "SHA256SUMS line for", "MUT_SUMS"),
    ("the release is still a draft", d_release_draft, ["--no-builds"], "is public", "MUT_RELEASE"),
    ("the newest Pages build is not built yet", d_build_running, ["--no-release"], "newest Pages build is building", "MUT_BUILD"),
    ("the newest Pages build is another commit", d_build_other_commit, ["--no-release", "--pages-commit", COMMIT[:9]], "newest Pages build is built", "MUT_BUILD"),
]


def case_args(w, args):
    """"pre" is the run before publication (local zip and sums); only the check under test may refuse, so no Pages build check."""
    return w.pre() + ["--no-builds"] if args == "pre" else list(args)


class Passes(unittest.TestCase):
    def test_a_published_release_passes(self):
        w = World(self)
        rc, out = w.run("--expect-app-sha256", SOAKED_APP, "--expect-fs-sha256", SOAKED_FS, "--pages-commit", COMMIT[:9])
        self.assertEqual(rc, 0, out)
        self.assertEqual(fails(out), [])
        self.assertIn("RESULT: PASS", out)
        for text in ("channels.json beta names v2.0.0-beta.584", "manifest releases/v2.0.0-beta.584/manifest.json",
                     "image app.bin (app)", "image fs.bin (fs)", "app image sha256", "fs image sha256",
                     "release v2.0.0-beta.584 is public (prerelease", "Pages images equal the .ino.bin and .littlefs.bin inside",
                     "SHA256SUMS line for", "newest Pages build is built"):
            self.assertIn(text, out)
        self.assertEqual(out.count("[PASS]"), 10, out)

    def test_a_release_before_publication_passes_from_local_files(self):
        w = World(self)
        rc, out = w.run(*w.pre(), "--expect-app-sha256", SOAKED_APP, "--pages-commit", COMMIT[:9])
        self.assertEqual(rc, 0, out)
        self.assertEqual(fails(out), [])
        self.assertFalse([p for m, p in w.requests if p.startswith("/api/") or p.startswith("/dl/")], "the draft must not be looked up")

    def test_sums_in_binary_marker_format_pass_both_before_and_after_publication(self):
        """TASK-3491: sha256sum writes '<hash> *<name>' by default; beta_publish.py writes two spaces. Both pass."""
        for marker in (" *", "  "):
            with self.subTest(marker=repr(marker)):
                w = World(self)
                text = f"{sha(w.assets[w.zip_name])}{marker}{w.zip_name}\n{sha(b'merged')}{marker}merged.bin\n"
                w.sums_path.write_text(text, encoding="utf-8", newline="\n")
                rc, out = w.run(*w.pre(), "--expect-app-sha256", SOAKED_APP, "--pages-commit", COMMIT[:9])
                self.assertEqual(rc, 0, out)
                self.assertEqual(fails(out), [])
                w.assets["SHA256SUMS"] = text.encode()
                rc, out = w.run("--expect-app-sha256", SOAKED_APP, "--pages-commit", COMMIT[:9])
                self.assertEqual(rc, 0, out)
                self.assertEqual(fails(out), [])

    def test_the_stable_channel_reads_the_stable_entry(self):
        w = World(self, tag="v2.0.0", chan="stable")
        rc, out = w.run("--no-builds")
        self.assertEqual(rc, 0, out)
        self.assertIn("channels.json stable names v2.0.0", out)
        self.assertIn("release v2.0.0 is public (stable", out)

    def test_only_get_requests_are_made(self):
        w = World(self)
        rc, out = w.run(*w.pre())
        self.assertEqual(rc, 0, out)
        self.assertTrue(w.requests)
        self.assertEqual({m for m, _ in w.requests}, {"GET"})

    def test_a_skipped_check_says_so(self):
        w = World(self)
        rc, out = w.run("--no-release", "--no-builds")
        self.assertEqual(rc, 0, out)
        self.assertIn("[SKIP] flash zip and SHA256SUMS", out)
        self.assertIn("[SKIP] Pages build", out)

    def test_a_tag_that_is_no_release_is_refused(self):
        w = World(self)
        rc, out = w.run("--no-release", "--no-builds", tag="banana")
        self.assertEqual(rc, 1, out)
        self.assertIn("is not a release tag", out)


class Refuses(unittest.TestCase):
    def test_every_defect_is_refused_with_its_own_line(self):
        for name, change, args, text, _mut in RED_CASES:
            with self.subTest(name):
                w = World(self)
                change(w)
                rc, out = w.run(*case_args(w, args))
                self.assertEqual(rc, 1, f"{name}: {out}")
                self.assertIn("RESULT: FAIL", out)
                self.assertTrue(any(text in ln for ln in fails(out)), f"{name}: no FAIL line with {text!r} in\n{out}")

    def test_wait_passes_once_the_files_appear(self):
        w = World(self)
        w.write_channels(OLD)
        timer = threading.Timer(2.0, w.write_channels, args=(BETA,))
        timer.start()
        self.addCleanup(timer.cancel)
        rc, out = w.run("--no-release", "--no-builds", "--wait", "30", "--interval", "1")
        self.assertEqual(rc, 0, out)
        self.assertIn("--- not yet, retry in 1 s", out)
        self.assertIn("RESULT: PASS", out)

    def test_wait_gives_up_at_the_deadline(self):
        w = World(self)
        w.write_channels(OLD)
        rc, out = w.run("--no-release", "--no-builds", "--wait", "2", "--interval", "1")
        self.assertEqual(rc, 1, out)
        self.assertIn("--- not yet", out)
        self.assertIn("RESULT: FAIL", out)

    def test_a_gh_failure_is_a_failed_check_not_a_crash(self):
        w = World(self)
        w.build = {"fail": True}
        w.write_build()
        rc, out = w.run("--no-release")
        self.assertEqual(rc, 1, out)
        self.assertTrue(any("newest Pages build" in ln for ln in fails(out)), out)


class Mutants(unittest.TestCase):
    """Each marked check, replaced by `good = True`, must let its own defect through: that is what the red cases stop."""

    def test_each_mutation_point_exists_once(self):
        src = SCRIPT.read_text(encoding="utf-8").splitlines()
        for ident in sorted({m for *_x, m in RED_CASES if m}):
            self.assertEqual(sum(1 for ln in src if f"# gate:{ident}" in ln), 1, ident)

    def test_each_mutant_misses_its_defect(self):
        src = SCRIPT.read_text(encoding="utf-8").splitlines()
        for name, change, args, _text, ident in RED_CASES:
            if not ident:
                continue
            with self.subTest(f"{ident}: {name}"):
                lines = list(src)
                i = [n for n, ln in enumerate(lines) if f"# gate:{ident}" in ln][0]
                indent = lines[i][: len(lines[i]) - len(lines[i].lstrip())]
                lines[i] = indent + "good = True  # mutant"
                w = World(self)
                mut = w.dir / "check_pages_release_mut.py"
                mut.write_text("\n".join(lines) + "\n", encoding="utf-8")
                change(w)
                rc, out = w.run(*case_args(w, args), script=mut)
                self.assertEqual(rc, 0, f"the mutant still refuses '{name}', so the red case does not depend on {ident}:\n{out}")


if __name__ == "__main__":
    unittest.main()


PACK = '{\n  "nav": {\n    "home": "Panoramica"\n  }\n}\n'


class RemoteLanguagePacks(unittest.TestCase):
    """TASK-3566 (ADR-360): a pack that i18n/packs.json lists as remote at the release's githash must be served at
    releases/<tag>/i18n/<lang>.json, byte-equal to the committed file."""

    def setUp(self):
        self.w = World(self)
        self.repo = self.w.dir / "repo"
        (self.repo / "i18n").mkdir(parents=True)
        (self.repo / "i18n" / "packs.json").write_text('{"local": ["nl"], "remote": ["it"]}\n', encoding="utf-8")
        (self.repo / "i18n" / "nl.json").write_text('{"nav": {"home": "Home"}}\n', encoding="utf-8")
        (self.repo / "i18n" / "it.json").write_text(PACK, encoding="utf-8", newline="\n")
        g = lambda *a: subprocess.run(["git", "-C", str(self.repo), *a], capture_output=True, text=True, check=True)
        g("init", "-q")
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "packs")
        self.w.githash = g("rev-parse", "--short=9", "HEAD").stdout.strip()
        self.w.write_pages()
        self.args = ["--no-release", "--no-builds", "--i18n-repo", str(self.repo)]

    def serve(self, body):
        d = self.w.pages / "releases" / self.w.tag / "i18n"
        d.mkdir(exist_ok=True)
        (d / "it.json").write_bytes(body)

    def test_the_committed_pack_passes(self):
        self.serve(PACK.encode())
        rc, out = self.w.run(*self.args)
        self.assertEqual(rc, 0, out)
        self.assertIn("[PASS] language pack it", out)

    def test_a_missing_pack_fails(self):
        rc, out = self.w.run(*self.args)
        self.assertNotEqual(rc, 0, out)
        self.assertTrue(any("language pack it not readable" in ln for ln in fails(out)), out)

    def test_another_pack_fails(self):
        self.serve(PACK.replace("Panoramica", "Home").encode())
        rc, out = self.w.run(*self.args)
        self.assertNotEqual(rc, 0, out)
        self.assertTrue(any("language pack it:" in ln for ln in fails(out)), out)

    def test_a_githash_outside_the_repo_is_skipped(self):
        self.w.githash = "d4c9b7a"
        self.w.write_pages()
        rc, out = self.w.run(*self.args)
        self.assertEqual(rc, 0, out)
        self.assertIn("language packs: githash d4c9b7a is not in", out)

    def test_the_mutant_misses_another_pack(self):
        src = SCRIPT.read_text(encoding="utf-8")
        lines = [ln for ln in src.splitlines() if "# gate:MUT_I18N" in ln]
        self.assertEqual(len(lines), 1)
        indent = lines[0][:len(lines[0]) - len(lines[0].lstrip())]
        mutant = self.w.dir / "mutant.py"
        mutant.write_text(src.replace(lines[0], indent + "good = True"), encoding="utf-8")
        self.serve(PACK.replace("Panoramica", "Home").encode())
        rc, out = self.w.run(*self.args, script=mutant)
        self.assertEqual(rc, 0, "the mutant should miss the defect: " + out)
