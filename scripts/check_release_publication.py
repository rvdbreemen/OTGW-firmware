#!/usr/bin/env python3
"""Publication completeness gate for a stable 2.x release (TASK-3944).

The v2.0.0 retro found that a release can look published on GitHub while /update still names an old beta
and the READMEs still point at an old stable. This gate checks the user-visible publication end to end:

  (a) GitHub release: releases/latest == tag, the release is public, its asset count/names equal the recorded
      SHA256SUMS list plus SHA256SUMS itself, and the flash zip sha256 equals its SHA256SUMS line
      (and --expect-zip-sha256 when given).
  (b) GitHub Pages: channels.json stable == tag and releases/<tag>/manifest.json app/fs size and sha256
      equal the .ino.bin and .littlefs.bin inside the release flash zip.
  (c) README version/branch references on origin/dev, origin/release/2.x and origin/release/1.x:
      current stable mentioned, 1.x links to the v1.x tag and not /releases/latest, no stale version.
  (d) /update GitHub source condition: the stable channel in Pages channels.json names this tag.
  (e) One [PASS]/[FAIL] line per check, a summary and exit 0 only when every check passed.

No network in tests: call check_publication() with a source object exposing get_json/get_bytes/get_text and
latest_stable_1x(). LiveSource uses GitHub and the project Pages site. Exit codes: 0 PASS, 1 FAIL.

Run: python scripts/check_release_publication.py --tag v2.0.0
"""
import argparse
import hashlib
import io
import json
import re
import sys
import urllib.request
import zipfile

API = "https://api.github.com"
SLUG = "rvdbreemen/OTGW-firmware"
PAGES = "https://rvdbreemen.github.io/OTGW-firmware/"
RAW = "https://raw.githubusercontent.com/{slug}"
UA = {"User-Agent": "otgw-release-publication-check/1"}
STABLE_TAG = re.compile(r"^v\d+\.\d+\.\d+$")


def sha(data):
    return hashlib.sha256(data).hexdigest()


class LiveSource:
    def __init__(self, api=API, slug=SLUG, pages=PAGES, raw=None):
        self.api = api.rstrip("/")
        self.slug = slug
        self.pages = pages.rstrip("/") + "/"
        self.raw = (raw or RAW.format(slug=slug)).rstrip("/")

    def get_bytes(self, url):
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
            return r.read()

    def get_text(self, url):
        return self.get_bytes(url).decode("utf-8")

    def get_json(self, url):
        return json.loads(self.get_text(url))

    def latest_stable_1x(self):
        rows = self.get_json(f"{self.api}/repos/{self.slug}/releases?per_page=100")
        for row in rows:
            tag = row.get("tag_name") or ""
            if STABLE_TAG.match(tag) and tag.startswith("v1.") and not row.get("draft") and not row.get("prerelease"):
                return tag
        return None


class Report:
    def __init__(self):
        self.ok = True
        self.lines = []
        self.passed = 0
        self.total = 0

    def line(self, good, text):
        self.total += 1
        if good:
            self.passed += 1
        else:
            self.ok = False
        self.lines.append(("[PASS] " if good else "[FAIL] ") + text)
        return good

    def summary(self, tag):
        mark = "PASS" if self.ok else "FAIL"
        self.lines.append(f"[{mark}] publication completeness for {tag}: {self.passed}/{self.total} checks passed")
        return self.ok


def parse_sha256sums(text):
    out = {}
    for raw in text.splitlines():
        parts = raw.strip().split(None, 1)
        if len(parts) == 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            name = parts[1].strip().lstrip("*")
            out[name] = parts[0].lower()
    return out


def zip_images(zbytes):
    z = zipfile.ZipFile(io.BytesIO(zbytes))
    names = z.namelist()
    app = [n for n in names if n.endswith(".ino.bin")]
    fs = [n for n in names if n.endswith(".littlefs.bin")]
    if len(app) != 1 or len(fs) != 1:
        raise ValueError(f"flash zip has {len(app)} .ino.bin and {len(fs)} .littlefs.bin entries")
    return {"app": z.read(app[0]), "fs": z.read(fs[0])}, app[0], fs[0]


def readme_issues(text, branch, tag, stable_1x):
    issues = []
    lines = text.splitlines()
    head = text.split("\n## ", 1)[0]   # README header/intro; historical "What was new" sections may name old versions
    if "/releases/latest" in text:
        issues.append("contains /releases/latest (1.x links must use the v1.x tag)")
    if re.search(r"\bv1\.7\.11\b", head):
        issues.append("stale v1.7.11 in the README header")
    if branch in ("dev", "release/2.x"):
        if not re.search(rf"^# OTGW-firmware {re.escape(tag)}\s*$", text, re.M):
            issues.append(f"title does not name {tag} as the current stable")
        if f"releases/tag/{tag}" not in text:
            issues.append(f"no link to releases/tag/{tag}")
        if stable_1x and stable_1x not in head:
            issues.append(f"header does not name the 1.x stable {stable_1x}")
    else:  # release/1.x
        if stable_1x and stable_1x not in head:
            issues.append(f"header does not name the 1.x stable {stable_1x}")
        if stable_1x and f"releases/tag/{stable_1x}" not in head:
            issues.append(f"header has no link to releases/tag/{stable_1x}")
    if stable_1x:
        bad_links = [t for t in re.findall(r"releases/tag/(v1\.\d+\.\d+)", head) if t != stable_1x]
        if bad_links:
            issues.append(f"header 1.x link(s) not {stable_1x}: {', '.join(sorted(set(bad_links)))}")
        for line in lines:
            if re.search(r"latest stable", line, re.I) and re.search(r"1\.x", line):
                links = re.findall(r"releases/tag/(v1\.\d+\.\d+)", line)
                if links and any(t != stable_1x for t in links):
                    issues.append(f"stale latest-stable link: {line.strip()[:100]}")
    return issues


def check_publication(tag, source, *, api=API, slug=SLUG, pages=None, raw=None,
                      stable_1x=None, expect_zip_sha256=None):
    r = Report()
    api = api.rstrip("/")
    pages = pages if pages is not None else source_pages(source)
    pages = pages.rstrip("/") + "/"
    raw = (raw or RAW.format(slug=slug)).rstrip("/")
    version = tag[1:] if tag.startswith("v") else tag

    # (a) GitHub release: latest == tag, public, assets, flash zip sha256
    rel = None
    latest_tag = None
    try:
        latest = source.get_json(f"{api}/repos/{slug}/releases/latest")
        latest_tag = latest.get("tag_name")
        r.line(latest_tag == tag, f"GitHub release latest is {latest_tag or '?'}; wanted {tag}")
    except Exception as e:
        r.line(False, f"GitHub release latest not readable: {e}")
    try:
        rel = source.get_json(f"{api}/repos/{slug}/releases/tags/{tag}")
        r.line(rel.get("tag_name") == tag and not rel.get("draft") and not rel.get("prerelease"),
               f"GitHub release {tag} is public and stable (draft={rel.get('draft')}, prerelease={rel.get('prerelease')})")
    except Exception as e:
        r.line(False, f"GitHub release {tag} not readable: {e}")

    assets, sums, zbytes, zip_name = {}, {}, None, None
    if rel is not None:
        assets = {a.get("name"): a for a in rel.get("assets", []) if a.get("name")}
        sum_asset = assets.get("SHA256SUMS")
        if sum_asset is None:
            r.line(False, "GitHub release assets: SHA256SUMS is missing, cannot read the recorded asset list")
        else:
            try:
                sums = parse_sha256sums(source.get_text(sum_asset.get("browser_download_url") or sum_asset.get("url")))
                expected = set(sums) | {"SHA256SUMS"}
                good = set(assets) == expected and len(assets) == len(expected)
                missing = sorted(expected - set(assets))
                extra = sorted(set(assets) - expected)
                r.line(good, f"GitHub release assets ({len(assets)}) match SHA256SUMS + SHA256SUMS"
                             + (f"; missing {missing}" if missing else "") + (f"; extra {extra}" if extra else ""))
            except Exception as e:
                r.line(False, f"GitHub release SHA256SUMS not readable: {e}")
        zips = [n for n in assets if n.endswith("-flash.zip")]
        zip_name = zips[0] if len(zips) == 1 else None
        if zip_name is None:
            r.line(False, f"GitHub release flash zip: expected one *-flash.zip asset, found {len(zips)}")
        else:
            try:
                zbytes = source.get_bytes(assets[zip_name].get("browser_download_url") or assets[zip_name].get("url"))
            except Exception as e:
                r.line(False, f"GitHub release flash zip {zip_name} not readable: {e}")
        if zbytes is not None:
            got = sha(zbytes)
            want = sums.get(zip_name)
            good = want is not None and got == want
            if expect_zip_sha256:
                good = good and got == expect_zip_sha256.lower()
            r.line(good, f"GitHub release flash zip {zip_name}: sha256 {got[:16]}... equals recorded {str(want)[:16] if want else '?'}..."
                         + (f" and expected {expect_zip_sha256[:16]}..." if expect_zip_sha256 else ""))
    else:
        r.line(False, "GitHub release assets: release not readable")
        r.line(False, "GitHub release flash zip: release not readable")

    # (b) GitHub Pages channels + manifest against the release zip images
    channels = None
    try:
        channels = source.get_json(f"{pages}channels.json")
        entry = channels.get("stable") if isinstance(channels, dict) and channels.get("schema") == 1 else None
        good = bool(entry) and entry.get("tag") == tag and entry.get("manifest") == f"releases/{tag}/manifest.json"
        r.line(good, f"GitHub Pages channels.json stable names {entry.get('tag') if entry else None}; wanted {tag}")
    except Exception as e:
        r.line(False, f"GitHub Pages channels.json not readable: {e}")
    try:
        man = source.get_json(f"{pages}releases/{tag}/manifest.json")
        files = {f.get("role"): f for f in man.get("files", [])}
        good_man = (man.get("schema") == 1 and man.get("tag") == tag and man.get("version") == version
                    and man.get("channel") == "stable" and man.get("prerelease") is False
                    and set(files) == {"app", "fs"}
                    and all(isinstance(files[k].get("size"), int) and files[k]["size"] > 0
                            and re.fullmatch(r"[0-9a-f]{64}", str(files[k].get("sha256", ""))) for k in ("app", "fs")))
        if not good_man:
            r.line(False, f"GitHub Pages manifest {tag}: tag/version/channel/files invalid")
        elif zbytes is None:
            r.line(False, f"GitHub Pages manifest {tag}: release flash zip not available to compare")
        else:
            imgs, aname, fname = zip_images(zbytes)
            good = True
            details = []
            for role, name in (("app", aname), ("fs", fname)):
                b = imgs[role]
                f = files[role]
                same = len(b) == f["size"] and sha(b) == f["sha256"]
                good = good and same
                details.append(f"{role}={name} {len(b)} B/{sha(b)[:12]} vs manifest {f['size']} B/{str(f['sha256'])[:12]}")
            r.line(good, f"GitHub Pages manifest {tag} app/fs equal release zip images (" + "; ".join(details) + ")")
    except Exception as e:
        r.line(False, f"GitHub Pages manifest {tag} not readable or invalid: {e}")

    # (d) /update GitHub source: channels stable == tag (same channels.json, the user route)
    try:
        entry = channels.get("stable") if isinstance(channels, dict) else None
        good = bool(entry) and entry.get("tag") == tag
        r.line(good, f"/update GitHub source: channels.json stable == {entry.get('tag') if entry else None} (wanted {tag})")
    except Exception as e:
        r.line(False, f"/update GitHub source channels stable not readable: {e}")

    # (c) README version and branch pointers on the three branches
    if stable_1x is None:
        try:
            stable_1x = source.latest_stable_1x()
        except Exception as e:
            r.line(False, f"latest stable 1.x tag not readable: {e}")
            stable_1x = None
    if not stable_1x:
        r.line(False, "latest stable 1.x tag is unknown; README checks cannot run")
    else:
        for branch in ("dev", "release/2.x", "release/1.x"):
            try:
                text = source.get_text(f"{raw}/{branch}/README.md")
                issues = readme_issues(text, branch, tag, stable_1x)
                topic = f"2.x {tag}" if branch != "release/1.x" else f"1.x {stable_1x}"
                r.line(not issues, f"README {branch}: current stable {topic}, no /releases/latest"
                                   + (f"; {', '.join(issues)}" if issues else ""))
            except Exception as e:
                r.line(False, f"README {branch} not readable: {e}")

    r.summary(tag)
    return r


def source_pages(source):
    return getattr(source, "pages", PAGES)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tag", required=True, help="stable release tag, for example v2.0.0")
    ap.add_argument("--slug", default=SLUG)
    ap.add_argument("--api-url", default=API)
    ap.add_argument("--pages-url", default=PAGES)
    ap.add_argument("--raw-url", default=None, help="raw README base URL (default raw.githubusercontent.com/<slug>)")
    ap.add_argument("--stable-1x", default=None, help="expected latest stable 1.x tag (default: latest v1 stable release on GitHub)")
    ap.add_argument("--expect-zip-sha256", default=None, help="expected flash zip sha256 in addition to the release SHA256SUMS line")
    a = ap.parse_args(argv)
    if not STABLE_TAG.match(a.tag):
        print(f"[FAIL] {a.tag} is not a stable release tag (vMAJOR.MINOR.PATCH)")
        return 1
    src = LiveSource(api=a.api_url, slug=a.slug, pages=a.pages_url, raw=a.raw_url)
    r = check_publication(a.tag, src, api=a.api_url, slug=a.slug, pages=a.pages_url, raw=a.raw_url,
                          stable_1x=a.stable_1x, expect_zip_sha256=a.expect_zip_sha256)
    for line in r.lines:
        print(line)
    return 0 if r.ok else 1


if __name__ == "__main__":
    sys.exit(main())
