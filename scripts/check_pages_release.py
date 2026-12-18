#!/usr/bin/env python3
"""Check the Pages side of a 2.x release (ADR-321, TASK-3364): the files a browser on the /update page reads.

The "Update from GitHub" page reads channels.json on the project's Pages site, not the releases API. A release that is
published without its Pages step leaves channels.json naming an older beta, and every unit on that version or newer is
told "There is no newer release" (beta.574 and beta.581, reported 2026-12-10). This script fails until the release is
really reachable. One PASS or FAIL line per check:

  1. channels.json   200, the channel of the tag names exactly this tag and releases/<tag>/manifest.json
  2. manifest.json   200, tag, version, channel and prerelease agree, app and fs entries with size and sha256
  3. images          both images downloaded: size and sha256 equal the manifest
  3b. language packs (TASK-3566, ADR-360) every pack that i18n/packs.json lists as remote at the manifest's githash is
                     served at releases/<tag>/i18n/<lang>.json and equals the committed file (--i18n-repo, default this
                     repository; SKIP when the githash is not in it)
  4. soaked sha256   (--expect-app-sha256, --expect-fs-sha256) the Pages images are the images that were soaked
  5. release zip     its .ino.bin and .littlefs.bin entries equal the Pages images; its sha256 equals its SHA256SUMS line.
                     The zip and the sums come from --zip / --sums, or from the published GitHub release (default); the
                     release itself holds only the zip, merged image, elf and safeboot image, so the images reach
                     SHA256SUMS through the zip. --no-release skips the GitHub lookup while the release is still a draft.
  6. Pages build     gh api repos/<slug>/pages/builds: the newest build is "built" (and is --pages-commit when given).
                     The API needs a login, so this uses the gh CLI; --no-builds skips it.

Exit 0 only when every check passed. --wait SECONDS repeats the whole run every --interval seconds until it passes: the Pages
build takes about 30 s and channels.json is served with max-age=600. Only GET requests, nothing is written anywhere.

Before the release is published (the zip and the sums are local files):
    python -I scripts/check_pages_release.py --tag v2.0.0-beta.N --expect-app-sha256 <soaked> --zip <flash zip> \\
        --sums <SHA256SUMS> --no-release --pages-commit <pushed Pages commit> --wait 900
After it is published:
    python -I scripts/check_pages_release.py --tag v2.0.0-beta.N --expect-app-sha256 <soaked> --pages-commit <commit>
"""
import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

PAGES = "https://rvdbreemen.github.io/OTGW-firmware/"
API = "https://api.github.com"
SLUG = "rvdbreemen/OTGW-firmware"
UA = {"User-Agent": "otgw-pages-check/1"}
TAG_RE = re.compile(r"^v\d+\.\d+\.\d+(-beta\.\d+)?$")


def get(url, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def get_json(url):
    return json.loads(get(url).decode("utf-8"))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def remote_packs(repo, githash):
    """{lang: bytes} of the packs i18n/packs.json lists as remote at githash; {} when that commit has no pack list,
    None when the githash is not in repo."""
    def show(path):
        return subprocess.run(["git", "-C", str(repo), "show", f"{githash}:{path}"], capture_output=True)
    if not githash or subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"{githash}^{{commit}}"],
                                     capture_output=True).returncode != 0:
        return None
    listing = show("i18n/packs.json")
    if listing.returncode != 0:
        return {}
    out = {}
    for lang in json.loads(listing.stdout.decode("utf-8")).get("remote", []):
        p = show(f"i18n/{lang}.json")
        out[lang] = p.stdout.replace(b"\r\n", b"\n") if p.returncode == 0 else b""
    return out


def manifest_ok(man, tag, chan):
    files = {f.get("role"): f for f in man.get("files", [])}
    return (man.get("schema") == 1 and man.get("tag") == tag and man.get("version") == tag[1:]
            and man.get("channel") == chan and man.get("prerelease") is (chan == "beta")
            and set(files) == {"app", "fs"}
            and re.fullmatch(r"[0-9a-f]{7,40}", str(man.get("githash", ""))) is not None
            and all(re.fullmatch(r"[0-9a-f]{64}", str(f.get("sha256", ""))) and isinstance(f.get("size"), int) and f["size"] > 0
                    for f in files.values()))


def zip_matches(zbytes, imgs):
    z = zipfile.ZipFile(io.BytesIO(zbytes))
    za = [n for n in z.namelist() if n.endswith(".ino.bin")]
    zf = [n for n in z.namelist() if n.endswith(".littlefs.bin")]
    return len(za) == 1 and len(zf) == 1 and sha(z.read(za[0])) == sha(imgs.get("app", b"x")) \
        and sha(z.read(zf[0])) == sha(imgs.get("fs", b"x"))


class Report:
    def __init__(self):
        self.ok = True

    def line(self, good, text):
        if not good:
            self.ok = False
        print(("[PASS] " if good else "[FAIL] ") + text, flush=True)
        return good

    def skip(self, text):
        print("[SKIP] " + text, flush=True)


def run_once(a):
    r = Report()
    base = a.base_url.rstrip("/") + "/"
    chan = "beta" if "-beta." in a.tag else "stable"
    if not TAG_RE.match(a.tag):
        r.line(False, f"{a.tag} is not a release tag (vX.Y.Z or vX.Y.Z-beta.N)")
        return r.ok

    # 1 channels.json
    try:
        ch = get_json(base + "channels.json")
        entry = ch.get(chan) if ch.get("schema") == 1 else None
        good = bool(entry) and entry.get("tag") == a.tag and entry.get("manifest") == f"releases/{a.tag}/manifest.json"  # gate:MUT_CHANNELS
        r.line(good, f"channels.json {chan} names {entry.get('tag') if entry else None} "
                     f"(manifest {entry.get('manifest') if entry else None}); wanted {a.tag}")
    except (urllib.error.URLError, ValueError, OSError) as e:
        r.line(False, f"channels.json not readable at {base}channels.json: {e}")

    # 2 manifest
    man = None
    try:
        man = get_json(base + f"releases/{a.tag}/manifest.json")
        good = manifest_ok(man, a.tag, chan)  # gate:MUT_MANIFEST
        r.line(good, f"manifest releases/{a.tag}/manifest.json: tag, version, channel and prerelease agree, app and fs listed "
                     f"(githash {man.get('githash')}, layout {man.get('partition_layout')}, needs_usb_from {man.get('needs_usb_from')})")
        if not good:
            man = None
    except (urllib.error.URLError, ValueError, OSError) as e:
        r.line(False, f"manifest not readable at {base}releases/{a.tag}/manifest.json: {e}")

    # 3 images
    imgs = {}
    if man:
        for f in man["files"]:
            url = base + f"releases/{a.tag}/{f['name']}"
            try:
                b = get(url, timeout=120)
                imgs[f["role"]] = b
                good = len(b) == f["size"] and sha(b) == f["sha256"]  # gate:MUT_IMAGE
                r.line(good, f"image {f['name']} ({f['role']}): {len(b)} B, sha256 {sha(b)[:12]}; manifest says {f['size']} B, {f['sha256'][:12]}")
            except (urllib.error.URLError, OSError) as e:
                r.line(False, f"image {f['name']} not readable at {url}: {e}")
    else:
        r.line(False, "images not checked: no valid manifest")

    # 3b remote language packs (TASK-3566): the browser fetches them from here, so they must be the committed ones
    if man:
        packs = remote_packs(a.i18n_repo, man.get("githash"))
        if packs is None:
            r.skip(f"language packs: githash {man.get('githash')} is not in {a.i18n_repo}")
        for lang, want in sorted((packs or {}).items()):
            url = base + f"releases/{a.tag}/i18n/{lang}.json"
            try:
                got = get(url)
                good = got == want  # gate:MUT_I18N
                r.line(good, f"language pack {lang}: {len(got)} B served, {len(want)} B committed at {man.get('githash')}")
            except (urllib.error.URLError, OSError) as e:
                r.line(False, f"language pack {lang} not readable at {url}: {e}")

    # 4 soaked sha256
    for role, want in (("app", a.expect_app_sha256), ("fs", a.expect_fs_sha256)):
        if want:
            got = sha(imgs[role]) if role in imgs else None
            good = got == want.lower()  # gate:MUT_SOAKED
            r.line(good, f"{role} image sha256 {str(got)[:12]} equals the soaked sha256 {want[:12]}")

    # 5 release zip and SHA256SUMS
    zbytes, sums_text, zname = None, None, None
    try:
        if a.zip:
            zname = a.zip.replace("\\", "/").rsplit("/", 1)[-1]
            zbytes = get(a.zip, timeout=300) if a.zip.startswith("http") else open(a.zip, "rb").read()
        elif not a.no_release:
            rel = get_json(f"{a.api_url.rstrip('/')}/repos/{a.slug}/releases/tags/{a.tag}")
            assets = {x["name"]: x["browser_download_url"] for x in rel.get("assets", [])}
            zname = next((n for n in assets if n.endswith("-flash.zip")), None)
            if zname:
                zbytes = get(assets[zname], timeout=300)
            if "SHA256SUMS" in assets:
                sums_text = get(assets["SHA256SUMS"]).decode("utf-8")
            good = zname is not None and not rel.get("draft") and rel.get("prerelease") == (chan == "beta")  # gate:MUT_RELEASE
            r.line(good, f"release {a.tag} is public ({'prerelease' if rel.get('prerelease') else 'stable'}, draft={rel.get('draft')}), "
                         f"{len(assets)} assets, flash zip {zname}")
    except (urllib.error.URLError, ValueError, OSError, KeyError) as e:
        r.line(False, f"release zip not available: {e}")
    if a.sums:
        sums_text = open(a.sums, encoding="utf-8").read()
    if zbytes is not None and imgs:
        try:
            good = zip_matches(zbytes, imgs)  # gate:MUT_ZIP
            r.line(good, f"Pages images equal the .ino.bin and .littlefs.bin inside {zname}")
        except (zipfile.BadZipFile, KeyError) as e:
            r.line(False, f"flash zip unreadable: {e}")
        if sums_text is not None:
            lines = {ln.split(None, 1)[1].strip().removeprefix("*"): ln.split(None, 1)[0] for ln in sums_text.splitlines() if len(ln.split(None, 1)) == 2}
            good = lines.get(zname) == sha(zbytes)  # gate:MUT_SUMS
            r.line(good, f"SHA256SUMS line for {zname} equals the zip sha256 {sha(zbytes)[:12]}")
        else:
            r.skip("SHA256SUMS: no --sums and no SHA256SUMS asset on the release")
    else:
        r.skip("flash zip and SHA256SUMS: no --zip, and --no-release or no images to compare")

    # 6 Pages build
    if a.no_builds:
        r.skip("Pages build: --no-builds")
    else:
        try:
            p = subprocess.run([*a.gh, "api", f"repos/{a.slug}/pages/builds", "--jq", ".[0] | {status, commit}"],
                               capture_output=True, text=True, timeout=60)
            b = json.loads(p.stdout) if p.returncode == 0 and p.stdout.strip() else None
            good = bool(b) and b.get("status") == "built" and (not a.pages_commit or str(b.get("commit", "")).startswith(a.pages_commit))  # gate:MUT_BUILD
            r.line(good, f"newest Pages build is {b.get('status') if b else p.stderr.strip()[:80]} at "
                         f"{str(b.get('commit', ''))[:9] if b else '?'}" + (f" (wanted {a.pages_commit[:9]})" if a.pages_commit else ""))
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            r.line(False, f"Pages build state not readable: {e}")
    return r.ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--tag", required=True, help="v2.0.0-beta.N or vX.Y.Z")
    ap.add_argument("--base-url", default=PAGES)
    ap.add_argument("--api-url", default=API, help="GitHub API root for the release lookup")
    ap.add_argument("--slug", default=SLUG)
    ap.add_argument("--i18n-repo", default=str(Path(__file__).resolve().parent.parent),
                    help="git repository that holds the release's githash (for the remote language packs)")
    ap.add_argument("--expect-app-sha256", default=None, help="sha256 of the soaked .ino.bin")
    ap.add_argument("--expect-fs-sha256", default=None, help="sha256 of the soaked .littlefs.bin")
    ap.add_argument("--zip", default=None, help="flash zip, local path or URL; default: the asset of the GitHub release")
    ap.add_argument("--sums", default=None, help="local SHA256SUMS; default: the asset of the GitHub release")
    ap.add_argument("--pages-commit", default=None, help="the gh-pages commit that must be the newest built one")
    ap.add_argument("--no-builds", action="store_true", help="skip the Pages build check")
    ap.add_argument("--no-release", action="store_true", help="skip the GitHub release lookup (the release is still a draft)")
    ap.add_argument("--gh", action="append", default=None, metavar="ARG", help="the gh command, one token per option (default: gh)")
    ap.add_argument("--wait", type=int, default=0, help="repeat until it passes, at most this many seconds")
    ap.add_argument("--interval", type=int, default=15, help="seconds between two runs with --wait")
    a = ap.parse_args(argv)
    a.gh = a.gh or ["gh"]
    t0 = time.monotonic()
    while True:
        ok = run_once(a)
        if ok or time.monotonic() - t0 >= a.wait:
            break
        print(f"--- not yet, retry in {a.interval} s ({int(time.monotonic() - t0)} s of {a.wait} s)", flush=True)
        time.sleep(a.interval)
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
