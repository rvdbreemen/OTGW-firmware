#!/usr/bin/env python3
"""Release manifest, channels.json and the publish gate for the one-click upgrade (TASK-3240, ADR-321).

The shapes are defined in docs/design/oneclick-manifest-schema.md. This module writes the images and the manifest into a
directory that stands for the Pages branch, re-reads what it wrote, and refuses a release whose files do not match their
manifest. It never talks to GitHub: the caller decides where the directory comes from and whether it is pushed.
"""
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

SCHEMA = 1
TARGET = "esp32-combo"
ROLES = ("app", "fs")
CHANNELS = ("stable", "beta")
_SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")
_NAME = re.compile(r"^[A-Za-z0-9._-]+$")


class ManifestError(Exception):
    pass


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _ver(text):
    m = _SEMVER.match(text) if isinstance(text, str) else None
    if not m:
        raise ManifestError(f"not a version: {text!r}")
    pre = m.group(4)
    ids = None if pre is None else [(0, int(i)) if i.isdigit() else (1, i) for i in pre.split(".")]
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))), ids


def _less(a, b):
    """Semver precedence a < b (the build part is ignored; a pre-release is lower than its release)."""
    (ca, pa), (cb, pb) = _ver(a), _ver(b)
    if ca != cb:
        return ca < cb
    if pa is None or pb is None:
        return pa is not None and pb is None
    return pa < pb


def needs_usb(running, needs_usb_from):
    """True when a unit running `running` needs a USB flash first: running < needs_usb_from (null: never)."""
    if needs_usb_from is None:
        _ver(running)
        return False
    return _less(running, needs_usb_from)  # gate:MUT_USB


def _need(cond, why):
    if not cond:
        raise ManifestError(why)


def validate_manifest(m):
    _need(isinstance(m, dict), "manifest is not an object")
    for k in ("schema", "version", "tag", "githash", "channel", "prerelease", "release_url", "target", "partition_layout",
              "needs_usb_from", "files"):
        _need(k in m, f"manifest has no '{k}'")
    _need(m["schema"] == SCHEMA and type(m["schema"]) is int, f"manifest schema {m['schema']!r} is not {SCHEMA}")
    _ver(m["version"])
    _need(m["tag"] == "v" + m["version"], f"tag {m['tag']!r} is not v + version")
    _need(isinstance(m["githash"], str) and re.fullmatch(r"[0-9a-f]{7,40}", m["githash"]), "githash is not 7 to 40 lowercase hex")
    _need(m["channel"] in CHANNELS, f"channel {m['channel']!r} is not stable or beta")
    _need(m["prerelease"] is (m["channel"] == "beta"), "prerelease disagrees with channel")
    for k in ("release_url", "target", "partition_layout"):
        _need(isinstance(m[k], str) and m[k], f"'{k}' is not a non-empty string")
    if m["needs_usb_from"] is not None:
        _need(isinstance(m["needs_usb_from"], str), "needs_usb_from is neither null nor a version string")
        _ver(m["needs_usb_from"])
    files = m["files"]
    _need(isinstance(files, list) and len(files) == len(ROLES), "files must hold exactly one entry per role (app, fs)")
    seen = set()
    for f in files:
        _need(isinstance(f, dict), "a files entry is not an object")
        _need(f.get("role") in ROLES, f"file role {f.get('role')!r} is not app or fs")
        _need(f["role"] not in seen, f"role {f['role']} appears twice")
        seen.add(f["role"])
        n = f.get("name")
        _need(isinstance(n, str) and _NAME.fullmatch(n) and n not in (".", "..") and ".." not in n, f"file name {n!r} is not a plain name")
        _need(type(f.get("size")) is int and f["size"] > 0, f"size of {n} is not a positive integer")
        _need(isinstance(f.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", f["sha256"]), f"sha256 of {n} is not 64 lowercase hex")
    return m


LABEL_RE = re.compile(r"RC[0-9]{1,2}")      # TASK-3824: the web UI shows nothing else (updLabel in v2.js, chanEntry in update.html)


def validate_channels(c):
    _need(isinstance(c, dict), "channels.json is not an object")
    _need(c.get("schema") == SCHEMA and type(c.get("schema")) is int, f"channels schema is not {SCHEMA}")
    for ch in CHANNELS:
        _need(ch in c, f"channels.json has no '{ch}'")
        e = c[ch]
        if e is None:
            continue
        _need(isinstance(e, dict), f"channels.{ch} is neither null nor an object")
        for k in ("version", "tag", "manifest"):
            _need(isinstance(e.get(k), str) and e[k], f"channels.{ch}.{k} is missing")
        _need(e["tag"] == "v" + e["version"], f"channels.{ch}: tag is not v + version")
        _need(e["manifest"] == f"releases/{e['tag']}/manifest.json", f"channels.{ch}: manifest path is not releases/<tag>/manifest.json")
        _need("label" not in e or (isinstance(e["label"], str) and LABEL_RE.fullmatch(e["label"])), f"channels.{ch}.label is not RC and one or two digits")
    return c


def build_manifest(version, githash, channel, release_url, partition_layout, needs_usb_from, app_path, fs_path, target=TARGET):
    files = []
    for role, path, name in (("app", app_path, "app.bin"), ("fs", fs_path, "fs.bin")):
        p = Path(path)
        _need(p.is_file(), f"{role} image not found: {p}")
        files.append({"name": name, "role": role, "size": p.stat().st_size, "sha256": sha256_file(p)})
    m = {"schema": SCHEMA, "version": version, "tag": "v" + version, "githash": githash, "channel": channel,
         "prerelease": channel == "beta", "release_url": release_url, "target": target,
         "partition_layout": partition_layout, "needs_usb_from": needs_usb_from, "files": files}
    return validate_manifest(m)


def _read_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ManifestError(f"{what} not found: {path}") from None
    except ValueError as exc:
        raise ManifestError(f"{what} is not valid JSON: {exc}") from None


_LANG = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$")


def _check_pack(lang, data):
    """A remote language pack (TASK-3566, ADR-362): a language code as name and a JSON object as content."""
    _need(isinstance(lang, str) and _LANG.match(lang), f"not a language code: {lang!r}")
    try:
        pack = json.loads(data.decode("utf-8") if isinstance(data, bytes) else data)
    except (ValueError, UnicodeDecodeError) as e:
        raise ManifestError(f"language pack {lang} is not JSON: {e}") from None
    _need(isinstance(pack, dict), f"language pack {lang} is not a JSON object")


def read_remote_packs(repo_dir, commit):
    """TASK-3566 (ADR-362): {lang: bytes} of the packs that i18n/packs.json lists as remote at commit. A commit without
    i18n/packs.json (from before TASK-3566) has none. A listed pack that is missing or not a JSON object is refused."""
    def show(path):
        return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=str(repo_dir), capture_output=True)
    listing = show("i18n/packs.json")
    if listing.returncode != 0:
        return {}
    try:
        remote = json.loads(listing.stdout.decode("utf-8")).get("remote", [])
    except (ValueError, AttributeError) as e:
        raise ManifestError(f"i18n/packs.json at {commit} cannot be read: {e}") from None
    packs = {}
    for lang in remote:
        p = show(f"i18n/{lang}.json")
        _need(p.returncode == 0, f"i18n/{lang}.json is listed as remote but missing at {commit}")
        data = p.stdout.replace(b"\r\n", b"\n")
        _check_pack(lang, data)
        packs[lang] = data
    return packs


def publish(pages_dir, version, githash, channel, release_url, partition_layout, needs_usb_from, app_path, fs_path,
            i18n_packs=None, label=None):
    """Write the images, the manifest and channels.json under pages_dir, keep only the newest release of the channel, and
    re-read everything (verify_published). Nothing is written when the sources are missing or the manifest is invalid.
    i18n_packs ({lang: bytes}, TASK-3566) are the language packs that are not on LittleFS; they go to releases/<tag>/i18n/."""
    _need(label is None or LABEL_RE.fullmatch(label), "label is not RC and one or two digits")
    pages = Path(pages_dir)
    m = build_manifest(version, githash, channel, release_url, partition_layout, needs_usb_from, app_path, fs_path)
    packs = dict(i18n_packs or {})
    for lang, data in packs.items():
        _check_pack(lang, data)
    rel = pages / "releases" / m["tag"]
    rel.mkdir(parents=True, exist_ok=True)
    for f, src in zip(m["files"], (app_path, fs_path)):
        shutil.copyfile(src, rel / f["name"])
    if packs:
        (rel / "i18n").mkdir(exist_ok=True)
        for lang, data in packs.items():
            (rel / "i18n" / f"{lang}.json").write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    (rel / "manifest.json").write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8", newline="\n")
    ch_path = pages / "channels.json"
    ch = _read_json(ch_path, "channels.json") if ch_path.is_file() else {"schema": SCHEMA, "stable": None, "beta": None}
    old = ch.get(channel)
    ch[channel] = {"version": version, "tag": m["tag"], "manifest": f"releases/{m['tag']}/manifest.json"}
    if label:                       # a new entry each time, so the next release without a label has none
        ch[channel]["label"] = label
    ch_path.write_text(json.dumps(ch, indent=2) + "\n", encoding="utf-8", newline="\n")
    if old and old.get("tag") and old["tag"] != m["tag"]:
        shutil.rmtree(pages / "releases" / old["tag"], ignore_errors=True)
    verify_published(pages, m["tag"], i18n_langs=sorted(packs))
    return m


def verify_published(pages_dir, tag, i18n_langs=None):
    """The publish gate: re-read what is on the Pages directory and refuse unless the release is complete and consistent.
    TASK-3566: every language pack in releases/<tag>/i18n/ must be a JSON object, and each of i18n_langs must be there."""
    pages = Path(pages_dir)
    rel = pages / "releases" / tag
    for lang in i18n_langs or ():
        _need((rel / "i18n" / f"{lang}.json").is_file(), f"language pack {lang} of {tag} is missing")
    if (rel / "i18n").is_dir():
        for p in sorted((rel / "i18n").glob("*.json")):
            _check_pack(p.stem, p.read_bytes())
    m = validate_manifest(_read_json(rel / "manifest.json", f"manifest of {tag}"))
    _need(m["tag"] == tag, f"manifest in releases/{tag} says tag {m['tag']}")
    for f in m["files"]:
        p = rel / f["name"]
        _need(p.is_file(), f"{f['name']} of {tag} is missing")  # gate:MUT_EXISTS
        _need(p.stat().st_size == f["size"], f"size of {f['name']} is {p.stat().st_size}, manifest says {f['size']}")  # gate:MUT_SIZE
        _need(sha256_file(p) == f["sha256"], f"sha256 of {f['name']} differs from the manifest")  # gate:MUT_SHA
    ch = validate_channels(_read_json(pages / "channels.json", "channels.json"))
    e = ch[m["channel"]]
    _need(e is not None, f"channels.json has no {m['channel']} release")
    _need(e["tag"] == tag, f"channels.json names {e['tag']} as the newest {m['channel']}, not {tag}")  # gate:MUT_CHANNELS
    return m
