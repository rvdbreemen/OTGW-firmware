#!/usr/bin/env python3
"""Publish a 2.x beta prerelease from a soaked build: one command for Phases 4 to 5 of the beta-release-2x skill.

Input: the release commit, the build directory, the SHA-256 of the soaked binary, the soak verdict file, the
release notes file, the tag and a short theme. Steps (each prints one line, any failure stops before anything
irreversible):

  1. preflight    tag is a beta (not the stable), gh is logged in, the release commit is on origin/dev
  1b. window      a real run starts between 07:00 and 22:00 (Europe/Amsterdam) and at least 2 hours after the last published 2.x
                  beta (Robert, 2026-12-24); --window-exception "<reason>" records an exception; a dry run only reports
  2. verdict      the soak verdict file says PASS for at least 15 minutes (soak_class small is refused: the soaked binary is the published
                  binary), and its sha256, when given, matches
  3. build files  the six assets exist, the zip githash is the release commit (or an ancestor with no change under
                  src/ or libraries), the .ino.bin sha256 equals the soaked sha256, the flash zip holds the images
                  and the capture tools, which also go up as loose assets (Robert, 2026-12-10), each equal to its zip member
  3c. pages       (default) clone origin/gh-pages into the scratch directory, write releases/<tag>/ and channels.json, re-read
                  them, commit; nothing is pushed yet. --no-pages skips it loudly, --pages-dir keeps the local-only variant
  4. body         the notes file has no em dash; a body over 125000 characters becomes the shortened body of the skill
  5. tag          annotated tag on the release commit, pushed (real run only)
  6. SHA256SUMS   written in a scratch directory, never in build/
  7. draft        gh release create --draft --prerelease --latest=false, then names and sizes equal the local files
  7b. pages push  ONE normal push of the step 3c commit to gh-pages, then scripts/check_pages_release.py --no-release (a draft
                  is invisible to the API): channels.json names the tag, the images equal the soaked sha256 and the zip
                  entries, the Pages build is built                                [real run only]
  8. publish      PATCH the draft to published (prerelease, never latest)          [real run only]
  9. re-download  every asset downloaded again and compared by sha256              [real run only]
  9b. pages check the same check on the published release                          [real run only]
 10. report       what the coordinator posts (BlueFlame does the Discord posting; this script posts nothing)

--dry-run runs 1 to 7 against a throw-away tag name (nothing is pushed, the draft is created with --target and
deleted again, the local throw-away tag is removed) and records the success in the dry-run ledger. A real run needs
--yes-publish and refuses until two dry runs on two different betas are in that ledger.

Pages is part of every beta (Robert, DM 1580549858341818459, 2026-12-10: "you need to make SURE that with a public beta release the
gh-pagina gets updated, otherwise the in-app update does NOT work. So do B! You have my persmission to always do that from now on,
make it a default of the beta_publish.py script!"). That permission covers betas; this script refuses a stable tag and /release-2x
keeps its own per-action yes. The push happens after the draft is verified and before the publish. When a step after the push fails
the script exits non-zero, prints the two commands that revert the Pages commit, writes a ledger line and never reverts by itself.

    python scripts/beta_publish.py --tag v2.0.0-beta.440 --release-commit <sha> --build-dir build \\
        --soaked-sha256 <sha256 of the .ino.bin that was soaked> --verdict soak-verdict.txt \\
        --notes docs/releases/RELEASE_NOTES_2.0.0-beta.440.md --theme "web UI polish" --dry-run

Run it from any worktree that has the release commit in its history (git fetch first): the tool only reads history
(rev-parse, merge-base, diff between the build commit and the release commit), so extra commits on the lane it runs
from do not matter; only the diff between the BUILD commit and the RELEASE commit is checked.
--build-commit X names the commit the soaked build was made from (a fix build under a docs-only release commit);
--require-text TEXT (repeatable) makes the run refuse when the final body, shortened or not, lacks TEXT.

Soak verdict file (my format, one `key: value` per line, `#` lines ignored):
    verdict: PASS
    soak_minutes: 15
    sha256: <sha256 of the soaked .ino.bin>        (optional; must equal --soaked-sha256 when present)
A beta or release candidate is soaked for 15 minutes, only a stable release for 75 (Robert, 2026-12-24 11:15: "Breng maximale soak tijd op 15min.
Alleen voor een echte release gaan we lang soak van 75min doen."). This tool refuses a stable tag; the 75 minutes are checked by
scripts/buildledger.py. Longer running time is read from the remote telemetry of tester units as a field row (TASK-3482).
"""
import argparse
import ast
import datetime
import fnmatch
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO_SLUG = "rvdbreemen/OTGW-firmware"
MAX_BODY = 125000                      # GitHub refuses a release body over this many characters (HTTP 422)
EM_DASH = "—"
# The publish window (Robert, 2026-12-24, typed: "Mails mogen elk uur uitkomen, publieke beta-mails, als ze beschikbaar zijn. Tussen 7 uur 's morgens en 10 uur 's avonds."
# "mails" is read as builds). The spacing: Robert, 2026-12-24 11:13, typed: "Breng publieke beta tempo terug naar elke 2uur. Ipv elk uur."
# Checked when the run starts; the publish itself follows a few minutes later.
WINDOW_START, WINDOW_END = datetime.time(7, 0), datetime.time(22, 0)
MIN_SPACING = datetime.timedelta(hours=2)
SPACING_TEXT = f"{MIN_SPACING // datetime.timedelta(hours=1)} hours"
WINDOW_ZONE = "Europe/Amsterdam"
# TASK-3573: every beta body tells a unit on the old flash layout to do the one-time USB step first (the update page refuses
# the image otherwise; a raw upload would leave the unit in safeboot). Added by make_body when the notes lack it.
LAYOUT_LINE = "Running beta.504 or older? Do the one-time USB step first (flash_otgw --migrate), see the beta.522 notes. The update page refuses the image otherwise."
SAT_HEADING = "## SAT is off by default"   # required section: the shortened body is cut here (TASK-3281)
SAT_EXPERIMENTAL_RE = re.compile(r"\bSAT\b.*\bexperimental\b|\bexperimental\b.*\bSAT\b", re.I)
# The on/off heat-pump type (3 h cycle) stays experimental (Robert): a line about that type may say so.
HEAT_PUMP_RE = re.compile(r"heat[ -]?pump|warmtepomp|Wärmepumpe|αντλία θερμότητας", re.I)
TARGET = "esp32-combo"
TAG_RE = re.compile(r"^v(\d+\.\d+\.\d+-beta\.\d+)$")
SEMVER_FULL_RE = re.compile(r'#define\s+_SEMVER_FULL\s+"([^"]+)"')


class Refuse(Exception):
    """A gate said no. Nothing irreversible happened before this was raised."""


def step(n, text):
    print(f"[{n:>2}] {text}", flush=True)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def default_ledger_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return Path(base) / "OTGW-capture"


def _build_ledger():
    """scripts/buildledger.py (TASK-3176) as a module, or None when it is not there."""
    import importlib.util
    path = Path(__file__).resolve().parent / "buildledger.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("buildledger", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MIN_SOAK_MINUTES = _build_ledger().BETA_SOAK_MIN    # written once, in buildledger.py; a stable release takes STABLE_SOAK_MIN there


def _release_manifest():
    """scripts/release_manifest.py (TASK-3240) as a module."""
    import importlib.util
    if "release_manifest" in sys.modules:
        return sys.modules["release_manifest"]
    path = Path(__file__).resolve().parent / "release_manifest.py"
    spec = importlib.util.spec_from_file_location("release_manifest", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["release_manifest"] = mod
    spec.loader.exec_module(mod)
    return mod


def build_ledger_name(build_dir, semver):
    """The ledger of the build that is published: <semver>+<githash> as the build directory names it, when that ledger exists; else the
    bare version, which buildledger.py resolves to the one ledger of that label (TASK-3472: no hand-made copy under another name)."""
    bl = _build_ledger()
    try:
        full = find_semver_full(build_dir, semver)
        if bl is not None and bl.ledger_path(full).exists():
            return full
    except Refuse:
        pass            # no build files yet: step 3 says so
    return semver


def ledger_publish_line(build, fact, evidence=""):
    """Append a 'publish' line to the per-build ledger; best effort, never fails the publish."""
    try:
        bl = _build_ledger()
        if bl is not None and os.environ.get("OTGW_BUILD_LEDGER", "1") != "0":
            bl.add(build, "beta_publish.py", "publish", fact, evidence)
    except Exception as exc:
        print(f"build ledger: publish line not written ({exc})")


class Tools:
    """git and gh through subprocess, so tests can put a fake gh in place."""

    def __init__(self, repo, gh_cmd, slug):
        self.repo, self.gh_cmd, self.slug = Path(repo), list(gh_cmd), slug

    def git(self, *args, check=True):
        p = subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if check and p.returncode != 0:
            raise Refuse(f"git {' '.join(args)} failed: {strip_credentials((p.stderr or p.stdout).strip())}")
        return p

    def git_bytes(self, *args):
        p = subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True)
        if p.returncode != 0:
            raise Refuse(f"git {' '.join(args)} failed: {p.stderr.decode('utf-8', 'replace').strip()}")
        return p.stdout

    def gh(self, *args, check=True):
        p = subprocess.run([*self.gh_cmd, *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", cwd=str(self.repo))
        if check and p.returncode != 0:
            raise Refuse(f"gh {' '.join(args[:3])} failed (exit {p.returncode}): {(p.stderr or p.stdout).strip()}")
        return p

    def api_json(self, path, *extra):
        import json
        return json.loads(self.gh("api", path, *extra).stdout or "null")


def ledger_backup_line():
    """Run scripts/ledger_backup.py and return its last line for the report."""
    try:
        p = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "ledger_backup.py")], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300)
        last = ((p.stdout + p.stderr).strip().splitlines() or ["no output"])[-1]
        return f"backup    : {last}" if p.returncode == 0 else f"backup    : NOT MADE, run python scripts/ledger_backup.py by hand: {last}"
    except (OSError, subprocess.SubprocessError) as e:
        return f"backup    : NOT MADE, run python scripts/ledger_backup.py by hand: {e}"


# ---------------------------------------------------------------------------------------------------------------
def read_verdict(path, soaked_sha, waiver=None):
    """Return the soak minutes of a PASS verdict. A soak under MIN_SOAK_MINUTES passes only with waiver, the maintainer's
    quoted words (--soak-waiver, beta.694 2026-12-21); the caller records them. Nothing else is lifted by a waiver."""
    if waiver is not None and not waiver.strip():
        raise Refuse("--soak-waiver is empty: give the maintainer's words, quoted verbatim")
    if not Path(path).is_file():
        raise Refuse(f"soak verdict file not found: {path}")
    kv = {}
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        kv[k.strip().lower()] = v.strip()
    if kv.get("verdict", "").upper() != "PASS":
        raise Refuse(f"soak verdict is not PASS (verdict: {kv.get('verdict', '<missing>')!r})")
    try:
        minutes = float(kv.get("soak_minutes", ""))
    except ValueError:
        raise Refuse("soak verdict has no numeric soak_minutes") from None
    if kv.get("soak_class", "").lower() == "small":
        raise Refuse("soak_class small never applies to a publish: the soaked binary is the published binary "
                     f"and needs a plain PASS of {MIN_SOAK_MINUTES} min, without a class")
    if minutes < MIN_SOAK_MINUTES and waiver is None:
        raise Refuse(f"soak was {minutes:g} min, the gate is {MIN_SOAK_MINUTES} min on the published binary "
                     "(only the maintainer can waive it: --soak-waiver \"<his words>\")")
    if "sha256" in kv and kv["sha256"].lower() != soaked_sha.lower():
        raise Refuse("soak verdict sha256 differs from --soaked-sha256: the verdict is for another binary")
    return minutes


def asset_names(semver_full):
    p = f"OTGW-firmware-{TARGET}-{semver_full}"
    return {"zip": f"{p}-flash.zip", "app": f"{p}.ino.bin", "fs": f"{p}.littlefs.bin",
            "merged": f"{p}-merged-full.bin", "elf": f"{p}.elf", "safeboot": f"OTGW-safeboot-{semver_full}.bin"}


# TASK-3116: a 1.x flash tool (flash_otgw.sh/.bat, flash_esp.py) picks the newest release asset by name and writes it to
# an ESP8266 with --erase-all; esptool does not stop an ESP32-S3 image there. So no loose release asset may carry one
# of the names those tools look for. The app and filesystem images stay inside the flash zip, under their own names
# (the update page of the 2.x betas reads them from there), and are not uploaded one by one.
UPLOADED_KEYS = ("zip", "merged", "elf", "safeboot")
LOOSE_GLOBS = ("*.ino.bin", "*.littlefs.bin", "OTGW-firmware-*.ino.bin", "OTGW-firmware*.littlefs.bin")   # flash_otgw.sh/.bat
LOOSE_SUBSTRINGS = (".ino.bin", "fw.bin", "firmware.bin", "littlefs.bin", "fs.bin", "filesystem.bin")      # 1.x flash_esp.py, lowercased


def loose_asset_violations(names):
    """[(asset name, matcher)] for every release asset name a 1.x flash tool would pick up."""
    hits = []
    for n in names:
        for g in LOOSE_GLOBS:
            if fnmatch.fnmatchcase(n, g):
                hits.append((n, f"glob {g}"))
        for s in LOOSE_SUBSTRINGS:
            if s in n.lower():
                hits.append((n, f"substring {s}"))
    return hits


def find_semver_full(build_dir, semver):
    """The zip in build/ carries <semver>+<githash>; there must be exactly one for this tag."""
    pat = re.compile(rf"^OTGW-firmware-{TARGET}-({re.escape(semver)}\+[0-9a-f]{{7,40}})-flash\.zip$")
    hits = sorted(m.group(1) for f in Path(build_dir).glob(f"OTGW-firmware-{TARGET}-*-flash.zip")
                  if (m := pat.match(f.name)))
    if not hits:
        raise Refuse(f"no {TARGET} flash zip for {semver} in {build_dir}")
    if len(hits) > 1:
        raise Refuse(f"several flash zips for {semver} in {build_dir}: {hits}; remove the stale ones")
    return hits[0]


BUILD_COMMIT_PATHS = ("src/", "libraries/", "build.py", "platformio.ini")   # plus build_scripts(): the scripts the build uses
SCRIPT_ROOTS = ("build.py", "platformio.ini", "scripts/otgw_capture.py")   # the build, its PlatformIO hooks, the capture tool in the zip


def build_scripts(tools, rev):
    """scripts/<name>.py files the build uses at `rev`: named by build.py or platformio.ini (scripts/<name>.py), imported
    by them or by each other (import <name> / from <name> import ...), and the capture tool that ships in the flash zip.
    A host-only tool under scripts/ (SAT replay, load tests, this publisher) is not in the set: changing it between the
    build commit and the release commit does not change the binary."""
    listing = tools.git("ls-tree", "-r", "--name-only", rev, "--", "scripts/", check=False).stdout.split()
    avail = {n[len("scripts/"):-3] for n in listing if n.endswith(".py") and n.count("/") == 1}
    found = {r[len("scripts/"):-3] for r in SCRIPT_ROOTS if r.startswith("scripts/") and r[len("scripts/"):-3] in avail}
    todo, seen = list(SCRIPT_ROOTS), set()
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        text = tools.git("show", f"{rev}:{f}", check=False).stdout
        names = set(re.findall(r"scripts[/\\]([A-Za-z0-9_]+)\.py", text))
        names |= {m for m in re.findall(r"^\s*(?:from|import)\s+([A-Za-z0-9_]+)", text, re.M) if m in avail}
        for n in sorted(names & avail):
            if n not in found:
                found.add(n)
                todo.append(f"scripts/{n}.py")
    return [f"scripts/{n}.py" for n in sorted(found)]


def check_githash(tools, commit_full, githash, build_commit=None):
    """The zip githash is the release commit, or an ancestor of it with nothing changed under src/ or libraries
    (the normal slot release: a docs-only release commit on top of the soaked candidate).

    With an explicit build_commit (--build-commit) the zip githash must belong to that commit and the release
    commit must be it or a descendant with an empty diff under src/, libraries/, build.py, platformio.ini and the
    scripts the build uses (build_scripts(); host-only tools under scripts/ may change) - a docs-only release commit
    on top of a fix build."""
    if build_commit:
        built = tools.git("rev-parse", "--verify", "-q", f"{build_commit}^{{commit}}", check=False)
        if built.returncode != 0:
            raise Refuse(f"--build-commit {build_commit} is not a commit in this repository")
        built_full = built.stdout.strip()
        if not built_full.startswith(githash):
            raise Refuse(f"zip githash {githash} is not the --build-commit {built_full[:9]}: this is not the build "
                         "that was named")
        if built_full == commit_full:
            return "zip githash is the build commit and the release commit"
        anc = tools.git("merge-base", "--is-ancestor", built_full, commit_full, check=False)
        if anc.returncode != 0:
            raise Refuse(f"--build-commit {built_full[:9]} is not an ancestor of the release commit {commit_full[:9]}")
        checked = [*BUILD_COMMIT_PATHS, *build_scripts(tools, built_full), *build_scripts(tools, commit_full)]
        checked = list(dict.fromkeys(checked))
        changed = tools.git("diff", "--name-only", built_full, commit_full, "--", *checked).stdout.split()
        if changed:
            raise Refuse(f"{changed[0]} changed between the build commit {built_full[:9]} and the release commit "
                         f"{commit_full[:9]} (checked: src/, libraries/, build.py, platformio.ini and the "
                         f"{len(checked) - len(BUILD_COMMIT_PATHS)} scripts the build uses): the binary is not what the "
                         "tag contains")
        return (f"build commit {built_full[:9]} is an ancestor of the release commit, nothing changed under "
                f"src/, libraries/, build.py, platformio.ini or the scripts the build uses since")
    if commit_full.startswith(githash):
        return "zip githash is the release commit"
    full = tools.git("rev-parse", "--verify", "-q", f"{githash}^{{commit}}", check=False)
    if full.returncode != 0:
        raise Refuse(f"zip githash {githash} is not a commit in this repository")
    anc = tools.git("merge-base", "--is-ancestor", full.stdout.strip(), commit_full, check=False)
    if anc.returncode != 0:
        raise Refuse(f"zip githash {githash} is not the release commit {commit_full[:9]} nor one of its ancestors")
    changed = tools.git("diff", "--name-only", full.stdout.strip(), commit_full, "--",
                        "src/", "libraries/").stdout.split()
    if changed:
        raise Refuse(f"zip githash {githash} is not the release commit {commit_full[:9]}, and src/ changed in "
                     f"between ({changed[0]} ...): the binary is not what the tag contains")
    return f"zip githash {githash} is an ancestor of the release commit, no change under src/ since"


def check_zip(zip_path, names):
    want = {names["app"], names["fs"], names["merged"]}
    with zipfile.ZipFile(zip_path) as z:
        bad = z.testzip()
        if bad:
            raise Refuse(f"flash zip is corrupt at {bad}")
        have = set(z.namelist())
    missing = sorted(want - have)
    if missing:
        raise Refuse(f"flash zip lacks {missing}")
    for must in ("flash_otgw.bat", "flash_otgw.sh", "otgw_capture.py"):
        if must not in have:
            raise Refuse(f"flash zip lacks {must} (flash scripts and capture tools ship in it)")
    return len(have)


# Robert, 2026-12-10 (relayed by the coordinator): "Make sure to always include the capture script in every beta release asset, so
# people can easily use it." The capture tools are loose assets of every beta next to the flash zip that also holds them. Each is
# the member of the same name in the flash zip (what was built and soaked) and equals the file in the release commit. The loose set
# must work on its own: the launchers need otgw_capture.py next to them, which needs the scripts/<name>.py modules it imports and
# the vendored paho wheel (otgw_capture.py load_paho() finds it next to itself); without paho the MQTT stream is dropped.
CAPTURE_TOOLS = ("capture-mqtt-debug.bat", "capture-mqtt-debug.sh", "capture-mqtt-debug-macos.sh", "otgw_capture.py")
PAHO_WHEEL_PATH_RE = re.compile(r"^scripts/vendor/paho_mqtt-[^/]+-py3-none-any\.whl$")


def capture_entries(tools, rev):
    """[(asset name, member name in the flash zip, path in the release commit, binary)] of the loose capture assets at `rev`:
    the launchers and otgw_capture.py, the scripts/<name>.py modules otgw_capture.py imports (the same set build.py puts in the
    zip) and the vendored paho wheel (build.py takes the first sorted match)."""
    listing = set(tools.git("ls-tree", "-r", "--name-only", rev, "--", "scripts/", check=False).stdout.split())
    for n in CAPTURE_TOOLS:
        if f"scripts/{n}" not in listing:
            raise Refuse(f"scripts/{n} is not in the release commit {rev[:9]}: the capture tools ship with every beta")
    text = tools.git_bytes("show", f"{rev}:scripts/otgw_capture.py").decode("utf-8", "replace")
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        raise Refuse(f"scripts/otgw_capture.py at {rev[:9]} does not parse ({e}): the modules it imports cannot be listed") from None
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.add(node.module.split(".")[0])
    modules = sorted(m for m in imported if m != "otgw_capture" and f"scripts/{m}.py" in listing)
    wheels = sorted(p for p in listing if PAHO_WHEEL_PATH_RE.match(p))
    if not wheels:
        raise Refuse(f"no scripts/vendor/paho_mqtt-*-py3-none-any.whl in the release commit {rev[:9]}: the loose capture set "
                     "would have no MQTT stream")
    wheel = Path(wheels[0]).name
    return ([(n, n, f"scripts/{n}", False) for n in CAPTURE_TOOLS]
            + [(f"{m}.py", f"{m}.py", f"scripts/{m}.py", False) for m in modules]
            + [(wheel, f"vendor/{wheel}", wheels[0], True)])


def capture_assets(tools, rev, zip_path):
    """{asset name: bytes} for the loose capture assets: the flash zip's own members. A text file equals the file in the release
    commit after CRLF to LF (the zip is built from a Windows checkout); the wheel equals it byte for byte; a shell launcher with
    CRLF line endings would not start on Linux or macOS."""
    out = {}
    with zipfile.ZipFile(zip_path) as z:
        have = set(z.namelist())
        for name, member, repo_path, binary in capture_entries(tools, rev):
            if member not in have:
                raise Refuse(f"flash zip lacks {member} (the capture tools ship in it and as a loose release asset)")
            data, blob = z.read(member), tools.git_bytes("show", f"{rev}:{repo_path}")
            same = data == blob if binary else data.replace(b"\r\n", b"\n") == blob.replace(b"\r\n", b"\n")
            if not same:
                raise Refuse(f"{member} in the flash zip differs from {repo_path} at the release commit {rev[:9]}: the capture "
                             "tools in the release are not the ones in the tag")
            if name.endswith(".sh") and b"\r\n" in data:
                raise Refuse(f"{member} in the flash zip has CRLF line endings: a shell launcher would not start on Linux or macOS")
            out[name] = data
    return out


PAGES_BRANCH = "gh-pages"
PAGES_PROBE_TIMEOUT = 30        # seconds the read of origin gets after a failed Pages push
PAGES_ORIGIN_HOSTS = ("github.com", "ssh.github.com")     # the hosts a real run pushes gh-pages to; the host tests set None (their origin is a local bare repo)
PAGES_PARTITION_TABLE = "partitions_otgw_esp32.csv"   # the file that defines the partition_layout the images need
PAGES_WAIT_SECONDS = 900                              # how long the Pages check may wait for GitHub's Pages build


def run_pages_check(argv):
    """scripts/check_pages_release.py main(argv): 0 is PASS. Tests replace this function."""
    import importlib.util
    path = Path(__file__).resolve().parent / "check_pages_release.py"
    spec = importlib.util.spec_from_file_location("check_pages_release", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.main(argv)


def pages_check_argv(args, tag, app_sha, fs_sha, gh_cmd, new_commit=None, zip_path=None, sums_path=None):
    """The arguments of check_pages_release.py. With zip_path the release is still a draft: the API cannot see it, so the zip and the
    sums come from the local files. new_commit is the gh-pages commit that must be the newest built one."""
    argv = ["--tag", tag, "--slug", args.slug, "--expect-app-sha256", app_sha, "--expect-fs-sha256", fs_sha,
            "--wait", str(PAGES_WAIT_SECONDS)]
    if args.slug != REPO_SLUG:
        owner, repo = args.slug.split("/", 1)
        argv += ["--base-url", f"https://{owner.lower()}.github.io/{repo}"]
    if zip_path is not None:
        argv += ["--no-release", "--zip", str(zip_path), "--sums", str(sums_path)]
    if new_commit:
        argv += ["--pages-commit", new_commit]
    return argv + [f"--gh={tok}" for tok in gh_cmd]


def strip_credentials(text):
    """user:password@ in a URL must never reach the output. Everything up to the LAST @ before the first / goes: a password may hold an
    unencoded @ (https://u:p@ss@host/ must not leave ss@host behind). An @ after the host is part of the path and stays."""
    return re.sub(r"(://)[^/\s]*@", r"\1", text or "")


def origin_parts(url):
    """(scheme, userinfo, host) of a remote URL, from its shape only (nothing is resolved). scheme is 'https', 'ssh', 'file', ... for a URL,
    'ssh' for an scp-style address (git@github.com:owner/repo) and '' for a local path (Windows drive, UNC, absolute path), whose host is ''."""
    url = (url or "").strip()
    m = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*)://([^/]*)", url)
    if m:
        userinfo, _, hostport = m.group(2).rpartition("@")           # the LAST @: a password may hold one
        return m.group(1).lower(), userinfo or None, re.sub(r":\d*$", "", hostport).lower()
    m = re.match(r"^(?:([^@/\\\s]+)@)?([^/\\:\s]{2,}):(?!/)", url)         # at least two characters: a single letter is a Windows drive
    if m:
        return "ssh", m.group(1), m.group(2).lower()
    return "", None, ""


def check_pages_origin(url, slug, repo=None):
    """Refuse an origin the Pages branch must not be pushed to: a host other than GitHub, a scheme that cannot push there, credentials in an
    https URL (they would be stored in the clone's .git/config), and a repository that is not --slug. A repository name that matches says
    nothing about the host: a gitlab URL or a local mirror of rvdbreemen/OTGW-firmware matches too."""
    shown = strip_credentials(url)
    if PAGES_ORIGIN_HOSTS is not None:
        scheme, userinfo, host = origin_parts(url)
        if scheme not in ("https", "ssh") or host not in PAGES_ORIGIN_HOSTS:
            raise Refuse(f"origin of {repo or 'this repository'} is {shown}, which is not on GitHub ({' or '.join(PAGES_ORIGIN_HOSTS)} over https "
                         f"or ssh): gh-pages is only pushed to GitHub, because the in-app update reads it from there. Point the remote at "
                         f"https://github.com/{slug}.git")
        if scheme == "https" and userinfo:
            raise Refuse(f"origin of {repo or 'this repository'} is {shown}, an https URL with credentials in it: they would be stored in the "
                         "Pages clone's .git/config. Use a credential helper or ssh, and take the credentials out of the remote URL")
    if not origin_is_slug(url, slug):
        raise Refuse(f"origin of {repo or 'this repository'} is {shown}, not {slug}: the Pages branch would be pushed to another "
                     "repository (fix the remote, or pass --slug for the repository this run is for)")


def origin_is_slug(url, slug):
    """True when a remote URL (https, ssh or a local path) ends in <owner>/<repo>[.git], case-insensitive like GitHub."""
    owner, repo = slug.split("/", 1)
    return re.search(rf"(^|[/\\:@]){re.escape(owner)}[/\\]{re.escape(repo)}(\.git)?[/\\]?$", (url or "").strip(), re.I) is not None


def prepare_pages(tools, args, scratch, tag, semver, githash, commit, local, names):
    """Step 3c: clone origin/gh-pages into the scratch directory and commit this beta's manifest, images and channels.json there. Nothing
    is pushed. Returns {dir, prev, new (None when Pages already holds this beta), layout, usb_from, stat}."""
    rmod = _release_manifest()
    with zipfile.ZipFile(local[names["zip"]]) as z:                     # Pages and the flash zip must offer the same images
        for role in ("app", "fs"):
            member = names[role]
            if hashlib.sha256(z.read(member)).hexdigest() != sha256_file(local[member]):
                raise Refuse(f"{member} in the flash zip differs from the build file: Pages and the zip would offer different images")
    url = tools.git("remote", "get-url", "origin").stdout.strip()
    check_pages_origin(url, args.slug, tools.repo)
    clone = Path(tempfile.mkdtemp(prefix=f"pages-{tag}-", dir=scratch))      # one per run: the revert note of an earlier run points at its own
    p = subprocess.run(["git", "clone", "--quiet", "--single-branch", "--branch", PAGES_BRANCH, "--depth", "1", url, str(clone)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise Refuse(f"cannot clone the {PAGES_BRANCH} branch of origin ({strip_credentials(url)}): "
                     f"{strip_credentials((p.stderr or p.stdout).strip())}")
    pg = Tools(clone, tools.gh_cmd, tools.slug)
    prev = pg.git("rev-parse", "HEAD").stdout.strip()
    downgrade_from = unreadable = None
    try:
        current = rmod.validate_channels(json.loads((clone / "channels.json").read_text(encoding="utf-8"))).get("beta")
    except FileNotFoundError:
        current = None          # no channels.json on gh-pages yet: a first publication, nothing to move backwards
    except (OSError, ValueError, rmod.ManifestError) as e:
        current, unreadable = None, e
    if unreadable is not None:  # fail closed: a file that cannot be checked may name a newer beta, and publish() overwrites its beta entry without looking
        if not args.allow_pages_downgrade:
            raise Refuse(f"channels.json on {PAGES_BRANCH} cannot be read or is not valid ({unreadable}): whether {tag} would move the in-app "
                         "update backwards cannot be checked. Repair it on gh-pages, or pass --allow-pages-downgrade if replacing it is meant")
        unreadable = str(unreadable)
    if current:
        try:
            older = rmod._less(semver, current["version"])      # semver precedence, numeric per identifier: beta.1000 is newer than beta.99
        except rmod.ManifestError:
            older = None                                        # not a version: the order cannot be checked
        if older is None or older:
            if not args.allow_pages_downgrade:
                if older is None:
                    raise Refuse(f"channels.json on {PAGES_BRANCH} names {current['tag']}, whose order against {tag} cannot be checked: "
                                 "pass --allow-pages-downgrade only if replacing it is meant")
                raise Refuse(f"channels.json on {PAGES_BRANCH} names {current['tag']}, newer than {tag}: pushing {tag} would move the in-app "
                             "update backwards (and release_manifest.publish would delete the newer release's images). Publish the newest "
                             "beta, or pass --allow-pages-downgrade if going back is meant")
            downgrade_from = current["tag"]
    layout = args.partition_layout
    usb_from = None if args.needs_usb_from in ("none", "null") else args.needs_usb_from
    if layout is None or args.needs_usb_from is None:
        try:
            channels = rmod.validate_channels(json.loads((clone / "channels.json").read_text(encoding="utf-8")))
            entry = channels.get("beta")
            if not entry:
                raise Refuse(f"channels.json on {PAGES_BRANCH} names no beta yet: pass --partition-layout and --needs-usb-from "
                             "(a version, or 'none')")
            before = rmod.validate_manifest(json.loads((clone / entry["manifest"]).read_text(encoding="utf-8")))
        except (OSError, ValueError, rmod.ManifestError) as e:
            raise Refuse(f"cannot read the previous beta from {PAGES_BRANCH} ({e}): pass --partition-layout and --needs-usb-from") from None
        same = tools.git("diff", "--quiet", before["githash"], commit, "--", PAGES_PARTITION_TABLE, check=False).returncode
        if same == 1:
            raise Refuse(f"{PAGES_PARTITION_TABLE} changed between the previous beta ({before['githash']}) and {commit[:9]}: pass "
                         "--partition-layout and --needs-usb-from yourself, the previous values may no longer hold")
        if same != 0:
            raise Refuse(f"cannot compare {PAGES_PARTITION_TABLE} with the previous beta's githash {before['githash']} (unknown to "
                         "this repository?): pass --partition-layout and --needs-usb-from")
        layout = layout or before["partition_layout"]
        usb_from = usb_from if args.needs_usb_from is not None else before["needs_usb_from"]
    try:
        man = rmod.publish(clone, version=semver, githash=githash, channel="beta",
                           release_url=f"https://github.com/{args.slug}/releases/tag/{tag}",
                           partition_layout=layout, needs_usb_from=usb_from,
                           app_path=local[names["app"]], fs_path=local[names["fs"]],
                           i18n_packs=rmod.read_remote_packs(tools.repo, commit), label=args.label)   # TASK-3566 (ADR-362)
    except rmod.ManifestError as e:
        raise Refuse(f"Pages manifest refused: {e}") from None
    pg.git("add", "-A")
    name = tools.git("config", "user.name", check=False).stdout.strip() or "OTGW beta_publish"
    email = tools.git("config", "user.email", check=False).stdout.strip() or "noreply@users.noreply.github.com"
    plan = {"dir": clone, "prev": prev, "new": None, "layout": layout, "usb_from": usb_from, "stat": "", "downgrade_from": downgrade_from,
            "check_skipped": unreadable,
            "identity": (name, email)}
    if not pg.git("status", "--porcelain").stdout.strip():
        return plan
    by = {f["role"]: f for f in man["files"]}
    msg = (f"Pages: {tag} (manifest and images; beta_publish.py, ADR-321)\n\n"
           f"channels.json names {tag}. app.bin sha256 {by['app']['sha256']}, fs.bin sha256 {by['fs']['sha256']}, githash {githash}, "
           f"partition_layout {layout}, needs_usb_from {usb_from}.\n"
           "Standing permission: Robert, DM 1580549858341818459 (2026-12-10), every public 2.x beta.\n")
    pg.git("-c", f"user.name={name}", "-c", f"user.email={email}", "commit", "-q", "-m", msg)
    plan["new"] = pg.git("rev-parse", "HEAD").stdout.strip()
    plan["stat"] = pg.git("diff", "--stat", prev, "HEAD").stdout.rstrip()
    return plan


def revert_commands(plan):
    """The two commands that put the previous Pages state back. The revert commit carries the same identity this run committed with: the
    clone has no user.name of its own, and a machine with no global one would fail the revert exactly when it is needed."""
    clone, new = plan["dir"], plan["new"]
    name, email = plan["identity"]
    return [f'git -C "{clone}" -c "user.name={name}" -c "user.email={email}" revert --no-edit {new}',
            f'git -C "{clone}" push origin HEAD:{PAGES_BRANCH}']


def remove_pages_clone(clone):
    """The clone of a run that passed every check has done its job (a failed run keeps it: the notes point at it). git writes read-only pack
    files and Windows refuses to unlink those, so they are made writable first. The release is already out: a clone that cannot be deleted is
    a note, never a failure."""
    def writable(func, path, _exc):
        os.chmod(path, stat.S_IWRITE)
        func(path)
    try:
        if sys.version_info >= (3, 12):
            shutil.rmtree(clone, onexc=writable)
        else:
            shutil.rmtree(clone, onerror=writable)
    except OSError as e:
        print(f"note: could not delete the Pages clone {clone}: {e}", file=sys.stderr)
        return False
    return True


def pages_on_top_hint(plan):
    """One line (it must not look like a command line of its own): what to do when the push of the revert is rejected."""
    clone = plan["dir"]
    return (f"If the push of the revert is rejected (non-fast-forward), someone pushed on top of it: run git -C \"{clone}\" fetch origin "
            f"{PAGES_BRANCH} and git -C \"{clone}\" reset --hard origin/{PAGES_BRANCH}, then the revert and the push again.")


def pages_revert_note(plan, tag, semver):
    """After the push a failure cannot be undone by the script: say exactly what undoes the Pages commit."""
    prev, new = plan["prev"], plan["new"]
    cmds = revert_commands(plan)
    print(f"PAGES WAS PUSHED: {PAGES_BRANCH} {prev[:12]}..{new[:12]} names {tag}, and this run failed after that push.\n"
          "The in-app update offers this beta now. The script does not undo it by itself. To put the previous beta back "
          "(a new commit and a normal push, no force):\n" + "\n".join(f"  {c}" for c in cmds) + "\n" + pages_on_top_hint(plan) + "\n"
          f"or fix forward: the next beta's Pages push replaces this one. The tag {tag} and its release (a draft unless step 8 passed) stay "
          "on GitHub; the tag is burned, so a new attempt is the next beta.\n"
          "Before reverting, make sure the Pages state is really broken: if only the check failed (api.github.com allows 60 anonymous requests "
          "an hour per IP address, or the network dropped), the release and Pages may be fine. Run scripts/check_pages_release.py by hand "
          f"(--tag {tag}, see /beta-release-2x Phase 5) and revert only on a FAIL.", file=sys.stderr)
    ledger_publish_line(plan.get("ledger", semver), f"Pages PUSHED {prev[:12]}..{new[:12]} for {tag} but the run failed afterwards",
                        "revert: " + " ; ".join(cmds))


def pages_remote_tip(plan):
    """The commit origin/gh-pages is at right now, or None when it cannot be read (non-zero exit, timeout, no git, a second Ctrl+C).
    This runs inside the failure handler, on the network that probably just failed: it must neither hang nor raise, or the notes
    that say what state Pages is in are never printed. It never prompts for a password either."""
    try:
        p = subprocess.run(["git", "-C", str(plan["dir"]), "ls-remote", "origin", f"refs/heads/{PAGES_BRANCH}"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                           timeout=PAGES_PROBE_TIMEOUT, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except BaseException:       # the original failure is re-raised by the caller; this read only decides which note to print
        return None
    words = p.stdout.split()
    return words[0] if p.returncode == 0 and words else None


def pages_not_landed_note(plan, tag, semver):
    """origin/gh-pages is still at the tip this run started from: the push failed or was interrupted before it went out."""
    prev, new = plan["prev"], plan["new"]
    print(f"PAGES PUSH DID NOT LAND: origin/{PAGES_BRANCH} is still at {prev[:12]}, the tip this run started from; the push of {new[:12]} failed "
          f"or was interrupted before it went out. gh-pages is unchanged.\n"
          f"The tag {tag} is already on origin and a draft release exists: the tag is burned and the release stays a draft (delete the draft "
          "on GitHub if it should go). A new attempt is the next beta.", file=sys.stderr)
    ledger_publish_line(plan.get("ledger", semver), f"Pages push for {tag} did NOT land: origin {PAGES_BRANCH} unchanged at {prev[:12]}; "
                                              "the tag is burned and the release stays a draft", "")


def pages_moved_note(plan, tag, semver, tip):
    """origin/gh-pages is at a commit that is neither the tip this run started from nor the commit it pushed: someone else pushed. Either they
    were first and this push was rejected (nothing of ours is there), or this push landed and they pushed on top (ours is inside). Only the
    fetch and the `branch -r --contains` below tell which; 'unchanged' would be wrong in the second case."""
    clone, prev, new = plan["dir"], plan["prev"], plan["new"]
    revert, push = revert_commands(plan)
    reset = f'git -C "{clone}" reset --hard origin/{PAGES_BRANCH}'
    print(f"PAGES STATE UNCLEAR: origin/{PAGES_BRANCH} is at {tip[:12]}, which is neither the tip this run started from ({prev[:12]}) nor the "
          f"commit it pushed ({new[:12]}). Someone else pushed to gh-pages: either before this push (it was rejected, nothing of ours is on "
          f"gh-pages) or after it (it landed and their commit is on top of ours). Find out which:\n"
          f"  git -C \"{clone}\" fetch origin {PAGES_BRANCH}\n  git -C \"{clone}\" branch -r --contains {new}\n"
          f"If that prints origin/{PAGES_BRANCH}, ours is inside: the in-app update may offer {tag} (or what was pushed after it). To take ours "
          f"out and keep their commit (a new commit and a normal push, no force):\n  {reset}\n  {revert}\n  {push}\n"
          f"If it prints nothing, nothing of ours is on gh-pages. Either way the tag {tag} and its draft stay on GitHub; the tag is burned, "
          "so a new attempt is the next beta.", file=sys.stderr)
    ledger_publish_line(plan.get("ledger", semver), f"Pages push for {tag}: origin {PAGES_BRANCH} moved to {tip[:12]}, outcome UNCLEAR "
                                              f"(ours {new[:12]} may or may not be inside): see the note of the run", "")


def pages_unknown_note(plan, tag, semver):
    clone, new = plan["dir"], plan["new"]
    revert, push = revert_commands(plan)
    print(f"PAGES PUSH OUTCOME UNKNOWN: origin/{PAGES_BRANCH} could not be read after the failure, so it is not known whether {new[:12]} "
          f"(names {tag}) landed. Check:\n  git -C \"{clone}\" ls-remote origin refs/heads/{PAGES_BRANCH}\n"
          f"If that prints {new}, it landed; to put the previous beta back (a new commit and a normal push, no force):\n"
          f"  {revert}\n  {push}\n{pages_on_top_hint(plan)}\n"
          f"If it prints something else, nothing landed. The tag {tag} and its draft stay on GitHub; the tag is burned.", file=sys.stderr)
    ledger_publish_line(plan.get("ledger", semver), f"Pages push for {tag} failed, outcome UNKNOWN: check origin {PAGES_BRANCH} against {new[:12]}", "")


def pages_after_failure(plan, tag, semver, known_pushed):
    """The push was started and the run failed: say what is true, from origin, not from what this process saw. Rejected, interrupted
    before the push went out, interrupted after it landed and an unreadable remote each need a different note."""
    tip = None if known_pushed else pages_remote_tip(plan)
    if known_pushed or (tip is not None and tip == plan["new"]):
        pages_revert_note(plan, tag, semver)
    elif tip is None:
        pages_unknown_note(plan, tag, semver)
    elif tip == plan["prev"]:
        pages_not_landed_note(plan, tag, semver)
    else:
        pages_moved_note(plan, tag, semver, tip)


def missing_text(text, body, require_text):
    """The body that goes out keeps the honest part of the notes: the disclaimer block (when the notes have one) and
    every --require-text string (for example the numbers of a check the coordinator named)."""
    if "**Disclaimer" in text and "**Disclaimer" not in body:
        raise Refuse("the shortened body lost the disclaimer block of the notes")
    for needle in require_text:
        if needle not in body:
            raise Refuse(f"the release body lacks the required text: {needle!r}")


def add_appended(body, append_text):
    """Put the appended paragraph in front of the footer (the '## How to report' section), or at the end."""
    add = append_text.strip("\n") + "\n\n"
    i = body.rfind("\n## How to report")
    if i < 0:
        return body.rstrip("\n") + "\n\n" + add.rstrip("\n") + "\n"
    return body[:i + 1] + add + body[i + 1:]


def make_body(notes_path, tag, require_text=(), append_text=None):
    try:
        text = Path(notes_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise Refuse(f"cannot read the release notes {notes_path}: {e}") from None
    if EM_DASH in text:
        i = text.index(EM_DASH)
        raise Refuse(f"release notes contain an em dash (line {text.count(chr(10), 0, i) + 1}); "
                     "the writing rules forbid it")
    if LAYOUT_LINE not in text and LAYOUT_LINE not in (append_text or ""):
        append_text = LAYOUT_LINE + ("\n\n" + append_text.lstrip("\n") if append_text else "")
    for label, chunk in (("release notes", text), ("--append-body text", append_text or "")):
        for n, line in enumerate(chunk.splitlines(), 1):
            if SAT_EXPERIMENTAL_RE.search(line) and not HEAT_PUMP_RE.search(line):
                raise Refuse(f"the {label} call SAT experimental (line {n}); SAT is described as off by default "
                             "(Robert, 2026-12-05, TASK-3281)")
    if append_text is not None:
        if EM_DASH in append_text:
            raise Refuse("the --append-body text contains an em dash")
        require_text = (*require_text, append_text.strip("\n"))
    full = add_appended(text, append_text) if append_text is not None else text
    if len(full) <= MAX_BODY:
        missing_text(text, full, require_text)
        return full, "full notes file" + (" + appended text" if append_text is not None else "")
    # Shortened body (SKILL.md Phase 4.4): the header through the "What changed since" section, a short
    # "Earlier changes" section linking the full file at the tag, then every section from the 'SAT is ...' heading on.
    heads = [(m.start(), m.group(0)) for m in re.finditer(r"(?m)^## .*$", text)]
    what = next((i for i, (_, h) in enumerate(heads) if h.startswith("## What changed since")), None)
    sat = next((p for p, h in heads if h.strip() == SAT_HEADING), None)
    if what is None or sat is None:
        raise Refuse(f"notes are {len(text)} characters (limit {MAX_BODY}) and lack the 'What changed since' or "
                     f"'{SAT_HEADING}' heading the shortened body is cut at")
    end_what = heads[what + 1][0] if what + 1 < len(heads) else len(text)
    if sat < end_what:
        raise Refuse("the SAT section comes before the end of 'What changed since': cannot cut the body")
    semver = TAG_RE.match(tag).group(1)
    link = (f"https://github.com/{REPO_SLUG}/blob/{tag}/docs/releases/RELEASE_NOTES_{semver}.md")
    earlier = (f"## Earlier changes\n\nThe changes of earlier betas are in the full release notes at the tag: "
               f"{link}\n\n")
    body = text[:end_what].rstrip("\n") + "\n\n" + earlier + text[sat:]
    if append_text is not None:
        body = add_appended(body, append_text)
    if len(body) > MAX_BODY:
        raise Refuse(f"even the shortened body is {len(body)} characters (limit {MAX_BODY})")
    if EM_DASH in body:
        raise Refuse("the shortened body contains an em dash")
    missing_text(text, body, require_text)
    return body, f"shortened ({len(text)} -> {len(body)} characters)" + (" + appended text" if append_text is not None else "")


def read_ledger(path):
    if not Path(path).is_file():
        return set()
    out = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[2] == "ok":
            out.add(parts[1])
    return out


def _now():
    """The current time in the zone of the publish window. Windows without the tzdata package has no zone database: then the clock
    zone of the machine is used, and the window line prints its UTC offset. The tests replace this function."""
    try:
        import zoneinfo
        return datetime.datetime.now(zoneinfo.ZoneInfo(WINDOW_ZONE))
    except Exception:       # ZoneInfoNotFoundError, or a Python without zoneinfo
        return datetime.datetime.now().astimezone()


def last_public_beta(tools, tag):
    """(tag, published_at) of the newest published beta of the same major version, other than tag itself; None when there is none."""
    rows = tools.api_json(f"repos/{tools.slug}/releases?per_page=100")
    if not isinstance(rows, list):
        raise Refuse(f"publish window: GitHub gave no list of releases, the spacing of {SPACING_TEXT} cannot be checked")
    major, best = tag.split(".")[0], None
    for r in rows:
        name = r.get("tag_name") or ""
        if r.get("draft") or name == tag or not TAG_RE.match(name) or name.split(".")[0] != major:
            continue
        try:
            when = datetime.datetime.fromisoformat(r["published_at"].replace("Z", "+00:00"))
        except (KeyError, AttributeError, ValueError):
            raise Refuse(f"publish window: release {name} has no readable published_at, the spacing of {SPACING_TEXT} cannot be checked") from None
        if best is None or when > best[1]:
            best = (name, when)
    return best


def window_problems(now, last):
    """What the publish window has against a publish at now: a list of sentences, empty when it is allowed."""
    out = []
    if not WINDOW_START <= now.time().replace(second=0, microsecond=0) <= WINDOW_END:
        out.append(f"it is {now:%H:%M} (UTC{now:%z}), public betas are published between {WINDOW_START:%H:%M} and {WINDOW_END:%H:%M}")
    if last is not None and now - last[1] < MIN_SPACING:
        out.append(f"{last[0]} was published at {last[1].astimezone(now.tzinfo):%Y-%m-%d %H:%M}, less than {SPACING_TEXT} ago; the next one may go "
                   f"from {(last[1] + MIN_SPACING).astimezone(now.tzinfo):%Y-%m-%d %H:%M}")
    return out


def find_draft(tools, tag):
    """The id of the draft for this tag. A draft that has no pushed tag is only visible through the list."""
    for r in tools.api_json(f"repos/{tools.slug}/releases?per_page=100") or []:
        if r.get("tag_name") == tag and r.get("draft"):
            return r["id"]
    raise Refuse(f"no draft release found for {tag} after gh release create")


def verify_assets(release, local):
    got = {a["name"]: a["size"] for a in release.get("assets", [])}
    want = {n: Path(p).stat().st_size for n, p in local.items()}
    if set(got) != set(want):
        raise Refuse(f"asset names differ: missing {sorted(set(want) - set(got))}, extra {sorted(set(got) - set(want))}")
    wrong = {n: (got[n], want[n]) for n in want if got[n] != want[n]}
    if wrong:
        raise Refuse(f"asset sizes differ (release, local): {wrong}")


def run(args, gh_cmd):
    repo = Path(args.repo).resolve()
    tools = Tools(repo, gh_cmd, args.slug)
    m = TAG_RE.match(args.tag)
    if not m:
        raise Refuse(f"{args.tag!r} is not a 2.x beta tag (v<major>.<minor>.<patch>-beta.<n>); the stable release "
                     "is not this script's job")
    semver = m.group(1)
    if args.latest:
        raise Refuse("--latest: a 2.x beta is never the latest release (dev is the default branch, 1.x stays latest)")
    if not args.dry_run and not args.yes_publish:
        raise Refuse("a real run needs --yes-publish; use --dry-run first")
    if args.no_pages and args.pages_dir:
        raise Refuse("--no-pages and --pages-dir contradict each other: --pages-dir is the local-only Pages step, --no-pages has none")
    if args.no_pages and args.require_pages:
        raise Refuse("--require-pages contradicts --no-pages: the Pages step is the default now, --no-pages switches it off")
    if args.label and not re.fullmatch(r"RC[0-9]{1,2}", args.label):
        raise Refuse(f"--label {args.label!r}: only RC and one or two digits, for example RC3")
    if re.match(r"RC[0-9]", args.theme):       # the header would show a name that channels.json does not have
        raise Refuse("--theme starts with the name of a release candidate: pass that name with --label")
    ledger_name = build_ledger_name(args.build_dir, semver)
    ledger = Path(args.ledger) if args.ledger else default_ledger_dir() / "beta-publish-dryruns.tsv"
    if not args.dry_run:
        # TASK-3176: the per-build ledger is the single truth; its required lines gate a real publish (before the dry-run gate). A skipped gate says so.
        if os.environ.get("OTGW_BUILD_LEDGER", "1") == "0":
            step(0, "build ledger gate SKIPPED: OTGW_BUILD_LEDGER=0")
        elif _build_ledger() is None:
            step(0, "build ledger gate SKIPPED: scripts/buildledger.py not found")
        else:
            missing, status = _build_ledger().check_for_publish(ledger_name)
            if missing:
                raise Refuse(f"build ledger {ledger_name} is not ready to publish, missing: " + "; ".join(missing))
            step(0, f"build ledger {ledger_name}: the required lines are there (bound to the published binary after step 3)")
    if not args.dry_run:
        done = read_ledger(ledger)
        if len(done) < 2:
            raise Refuse(f"{len(done)} successful dry run(s) on different betas in {ledger}, the gate is 2")
        step(0, f"dry-run gate: {len(done)} betas dry-run clean ({', '.join(sorted(done))})")

    # 1. preflight
    commit = tools.git("rev-parse", "--verify", f"{args.release_commit}^{{commit}}").stdout.strip()
    tools.gh("auth", "status")
    tools.git("fetch", "--quiet", "origin", "dev", check=False)
    onrem = tools.git("merge-base", "--is-ancestor", commit, "origin/dev", check=False)
    if onrem.returncode != 0 and not args.dry_run:
        raise Refuse(f"release commit {commit[:9]} is not on origin/dev: push it first")
    step(1, f"preflight ok: {args.tag}, release commit {commit[:9]}"
            f"{'' if onrem.returncode == 0 else ' (not on origin/dev yet, dry run)'}")

    # 1b. publish window
    if args.window_exception is not None and not args.window_exception.strip():
        raise Refuse("--window-exception is empty: give the reason (the hotfix and what it breaks) or the maintainer's words, quoted verbatim")
    now = _now()
    last = last_public_beta(tools, args.tag)
    problems = window_problems(now, last)
    window_fact = None
    if not problems:
        step("1b", f"publish window ok: {now:%H:%M} (UTC{now:%z}), last public beta {last[0] if last else '<none>'}"
                   + ("; --window-exception given but not needed" if args.window_exception else ""))
    elif args.window_exception:
        window_fact = f"window EXCEPTION: {'; '.join(problems)}; reason: \"{args.window_exception.strip()}\""
        step("1b", window_fact)
        if not args.dry_run:
            ledger_publish_line(ledger_name, f"{window_fact} ({args.tag})", "")
    elif args.dry_run:
        step("1b", f"publish window: a real run would be REFUSED now: {'; '.join(problems)}")
    else:
        raise Refuse(f"publish window: {'; '.join(problems)} (only a hotfix for a public beta that breaks or crashes units, or the "
                     "maintainer, goes around it: --window-exception \"<reason>\")")

    # 2. verdict
    minutes = read_verdict(args.verdict, args.soaked_sha256, args.soak_waiver)
    waiver_fact = None
    if minutes < MIN_SOAK_MINUTES:
        waiver_fact = (f"soak WAIVER: {minutes:g} min, under the {MIN_SOAK_MINUTES} min gate, maintainer's words: "
                       f"\"{args.soak_waiver.strip()}\"")
        step(2, f"soak verdict PASS, {minutes:g} min; {waiver_fact}")
        if not args.dry_run:
            ledger_publish_line(ledger_name, f"{waiver_fact} ({args.tag})", "")
    else:
        step(2, f"soak verdict PASS, {minutes:g} min" + ("; --soak-waiver given but not needed" if args.soak_waiver else ""))

    # 3. build files
    semver_full = find_semver_full(args.build_dir, semver)
    githash = semver_full.split("+")[1]
    names = asset_names(semver_full)
    local = {}
    for key, name in names.items():
        p = Path(args.build_dir) / name
        if not p.is_file() or p.stat().st_size == 0:
            raise Refuse(f"missing or empty build file: {p}")
        local[name] = p
    uploads = {names[k]: local[names[k]] for k in UPLOADED_KEYS}
    bad = loose_asset_violations([*uploads, "SHA256SUMS"])
    if bad:
        raise Refuse(f"release asset {bad[0][0]} matches {bad[0][1]}, which an old 1.x flash tool would download and write "
                     "to an ESP8266 (TASK-3116); app and filesystem images stay inside the flash zip")
    got = sha256_file(local[names["app"]])
    if got.lower() != args.soaked_sha256.lower():
        raise Refuse(f"{names['app']} sha256 {got} differs from the soaked sha256 {args.soaked_sha256}: "
                     "this is not the binary that was soaked")
    how = check_githash(tools, commit, githash, args.build_commit)
    n_in_zip = check_zip(local[names["zip"]], names)
    capture = capture_assets(tools, commit, local[names["zip"]])
    bad = loose_asset_violations(list(capture))
    if bad:
        raise Refuse(f"loose capture asset {bad[0][0]} matches {bad[0][1]}, which an old 1.x flash tool would download (TASK-3116)")
    if not args.dry_run and os.environ.get("OTGW_BUILD_LEDGER", "1") != "0" and _build_ledger() is not None:
        # TASK-3176: bind the ledger to the binary that is published: bench/soak evidence must name this githash or the .ino.bin sha prefix
        missing, _status = _build_ledger().check_for_publish(ledger_name, None, githash, got)
        if missing:
            raise Refuse(f"build ledger is not bound to the published binary {githash} ({got[:12]}), missing: " + "; ".join(missing))
        step(3, f"build ledger bound to the published binary {githash} ({got[:12]})")
    step(3, f"build files ok: {len(uploads) + len(capture)} assets to upload ({len(capture)} loose capture assets, each equal to its flash zip member "
            f"and to the release commit), .ino.bin (stays in the zip) equals the soaked sha256, {how}, flash zip holds {n_in_zip} files")

    # 3b. --pages-dir (TASK-3240, ADR-321): the manifest and images written into a LOCAL directory and re-read; nothing is pushed from it
    if args.pages_dir:
        if not args.partition_layout:
            raise Refuse("--pages-dir needs --partition-layout (for example safeboot3): the manifest names the layout the images need")
        rmod = _release_manifest()
        try:
            man = rmod.publish(args.pages_dir, version=semver, githash=githash, channel="beta",
                               release_url=f"https://github.com/{args.slug}/releases/tag/{args.tag}",
                               partition_layout=args.partition_layout, needs_usb_from=args.needs_usb_from,
                               app_path=local[names["app"]], fs_path=local[names["fs"]],
                               i18n_packs=rmod.read_remote_packs(tools.repo, commit), label=args.label)   # TASK-3566 (ADR-362)
        except rmod.ManifestError as e:
            raise Refuse(f"Pages manifest refused: {e}") from None
        step("3b", f"pages manifest ok in {args.pages_dir}: {len(man['files'])} images re-read, sha256 and size equal the manifest "
                   "(written locally, not pushed)")

    # 4. body
    append_text = None
    if args.append_body:
        try:
            append_text = Path(args.append_body).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            raise Refuse(f"cannot read --append-body {args.append_body}: {e}") from None
        if not append_text.strip():
            raise Refuse(f"--append-body {args.append_body} is empty")
    body, how_body = make_body(args.notes, args.tag, args.require_text, append_text)
    step(4, f"release body ok: {how_body}, no em dash, {len(body)} characters")

    scratch = Path(args.scratch) if args.scratch else Path(tempfile.mkdtemp(prefix="beta-publish-"))
    scratch.mkdir(parents=True, exist_ok=True)
    if Path(args.build_dir).resolve() in scratch.resolve().parents or scratch.resolve() == Path(args.build_dir).resolve():
        raise Refuse("the scratch directory must not be inside the build directory")
    body_file = scratch / "body.md"
    body_file.write_text(body, encoding="utf-8", newline="\n")
    cap_dir = scratch / "capture"
    cap_dir.mkdir(exist_ok=True)
    for cap_name, cap_data in capture.items():
        (cap_dir / cap_name).write_bytes(cap_data)
    uploads = {**uploads, **{cap_name: cap_dir / cap_name for cap_name in capture}}
    sums = scratch / "SHA256SUMS"
    sums.write_text("".join(f"{sha256_file(p)}  {n}\n" for n, p in uploads.items()), encoding="utf-8", newline="\n")
    assets_all = {**uploads, "SHA256SUMS": sums}

    # 3c. Pages (default): prepared and committed in a scratch clone of origin/gh-pages; pushed in 7b after the draft is verified
    pages, pages_pushed, pages_push_started = None, False, False
    if args.no_pages:
        step("3c", "pages step SKIPPED (--no-pages): the in-app update will not offer this beta until channels.json on "
                   f"{PAGES_BRANCH} names it; push it by hand")
        if not args.dry_run:
            ledger_publish_line(ledger_name, f"Pages step SKIPPED (--no-pages) for {args.tag}", "")
    elif not args.pages_dir:
        pages = prepare_pages(tools, args, scratch, args.tag, semver, githash, commit, local, names)
        pages["ledger"] = ledger_name           # the notes of a failed run write there too
        if pages["new"]:
            step("3c", f"pages prepared in {pages['dir']}: commit {pages['new'][:9]} on top of origin/{PAGES_BRANCH} {pages['prev'][:9]} "
                       f"({pages['layout']}, needs_usb_from {pages['usb_from']}); nothing is pushed yet")
            print(pages["stat"])
            if pages["downgrade_from"]:
                step("3c", f"DOWNGRADE allowed by --allow-pages-downgrade: channels.json names {pages['downgrade_from']} now, {args.tag} replaces it")
                if not args.dry_run:        # a decision taken before anything is pushed, not an outcome
                    ledger_publish_line(ledger_name, f"Pages DOWNGRADE allowed (--allow-pages-downgrade; decision, nothing pushed yet): "
                                                              f"{pages['downgrade_from']} -> {args.tag}", "")
            elif pages["check_skipped"]:
                step("3c", f"DOWNGRADE CHECK SKIPPED by --allow-pages-downgrade: channels.json on {PAGES_BRANCH} cannot be read or is not valid "
                           f"({pages['check_skipped']}), {args.tag} replaces whatever it names")
                if not args.dry_run:
                    ledger_publish_line(ledger_name, f"Pages downgrade check SKIPPED (--allow-pages-downgrade; decision, nothing pushed yet): "
                                                              f"channels.json cannot be read or is not valid ({pages['check_skipped']})", "")
        else:
            step("3c", f"origin/{PAGES_BRANCH} already has {args.tag} with these images: nothing to commit")

    use_tag = args.tag if not args.dry_run else f"{args.tag}-dryrun.{datetime.datetime.now(datetime.timezone.utc):%Y%m%dT%H%M%S}"
    tag_msg = f"{semver}: {args.theme}"

    # 5. tag
    if not args.dry_run:
        have = tools.git("rev-parse", "-q", "--verify", f"refs/tags/{use_tag}", check=False)
        if have.returncode == 0:
            if tools.git("rev-parse", f"{use_tag}^{{}}").stdout.strip() != commit:
                raise Refuse(f"tag {use_tag} exists and points elsewhere")
        else:
            remote_tag = tools.git("ls-remote", "--tags", "origin", f"refs/tags/{use_tag}", check=False).stdout.strip()
            if remote_tag:
                raise Refuse(f"tag {use_tag} exists on origin: a release with it exists or was burned; use the next beta")
            tools.git("tag", "-a", use_tag, commit, "-m", tag_msg)
    else:
        tools.git("tag", "-a", use_tag, commit, "-m", tag_msg)
    try:
        pointed = tools.git("rev-parse", f"{use_tag}^{{}}").stdout.strip()
        if pointed != commit:
            raise Refuse(f"tag {use_tag} points at {pointed[:9]}, not at the release commit {commit[:9]}")
        if not args.dry_run:
            tools.git("push", "origin", f"refs/tags/{use_tag}")
        step(5, f"tag {use_tag} -> {commit[:9]}{' (local only, throw-away)' if args.dry_run else ' pushed'}")
        step(6, f"SHA256SUMS written in {scratch} ({len(uploads)} lines)")

        # 7. draft
        create = ["release", "create", use_tag, "--repo", tools.slug, "--draft", "--prerelease", "--latest=false",
                  "--title", f"{use_tag} ({args.label + ', ' if args.label else ''}{args.theme})", "--notes-file", str(body_file)]
        create += ["--target", commit] if args.dry_run else ["--verify-tag"]
        draft_id = None
        try:
            tools.gh(*create, *[str(p) for p in assets_all.values()])
            draft_id = find_draft(tools, use_tag)
            rel = tools.api_json(f"repos/{tools.slug}/releases/{draft_id}")
            if not (rel.get("draft") and rel.get("prerelease")):
                raise Refuse(f"draft flags wrong: draft={rel.get('draft')} prerelease={rel.get('prerelease')}")
            verify_assets(rel, assets_all)
            if not args.dry_run:
                ledger_publish_line(ledger_name, f"DRAFT created for {use_tag} (id {draft_id})", rel.get("html_url", ""))
            step(7, f"draft ok (id {draft_id}): prerelease, not latest, {len(rel['assets'])} assets, sizes equal the local files")
            if args.dry_run:
                tools.gh("api", "-X", "DELETE", f"repos/{tools.slug}/releases/{draft_id}")
                gone = [r for r in tools.api_json(f"repos/{tools.slug}/releases?per_page=100")
                        if r.get("id") == draft_id]
                if gone:
                    raise Refuse(f"throw-away draft {draft_id} is still there after DELETE")
                step(8, "throw-away draft deleted; nothing pushed, nothing published")
                draft_id = None
        except Refuse:
            if args.dry_run and draft_id is not None:
                tools.gh("api", "-X", "DELETE", f"repos/{tools.slug}/releases/{draft_id}", check=False)
            raise
        if args.dry_run:
            if pages is not None:
                step("7b", "pages: dry run, "
                     + (f"commit {pages['new'][:9]} on top of {pages['prev'][:9]} is prepared in {pages['dir']}, nothing pushed" if pages["new"]
                        else f"origin/{PAGES_BRANCH} already has this beta, nothing pushed")
                     + "; the Pages check is not run (nothing is live)")
            ledger.parent.mkdir(parents=True, exist_ok=True)
            with open(ledger, "a", encoding="utf-8", newline="\n") as f:
                f.write(f"{datetime.datetime.now(datetime.timezone.utc):%Y-%m-%dT%H:%M:%SZ}\t{semver}\tok\n")
            print(f"DRY RUN OK for {args.tag}. Ledger: {ledger} ({len(read_ledger(ledger))} beta(s) clean)")
            return 0

        # 7b. Pages push and check, after the draft is verified and before the publish (Robert, 2026-12-10: a beta must update gh-pages)
        if pages is not None:
            app_sha, fs_sha = sha256_file(local[names["app"]]), sha256_file(local[names["fs"]])
            if pages["new"]:
                tools_pg = Tools(pages["dir"], tools.gh_cmd, tools.slug)
                pages_push_started = True                                  # before the push: Ctrl+C can hit before or after it landed
                tools_pg.git("push", "origin", f"HEAD:{PAGES_BRANCH}")     # a normal push: refused when origin moved, never forced
                pages_pushed = True
                ledger_publish_line(ledger_name, f"Pages PUSHED {pages['prev'][:12]}..{pages['new'][:12]} for {args.tag}", "")
                step("7b", f"pages pushed: {PAGES_BRANCH} {pages['prev'][:9]}..{pages['new'][:9]}")
            argv = pages_check_argv(args, args.tag, app_sha, fs_sha, tools.gh_cmd, pages["new"], local[names["zip"]], sums)
            if run_pages_check(argv) != 0:
                raise Refuse("the Pages check failed after the push (output above): the release stays a draft and is not published")
            step("7b", "pages check PASS on the draft: channels.json, manifest, images and the Pages build")
            ledger_publish_line(ledger_name, f"Pages check PASS on the draft of {args.tag}", f"{PAGES_BRANCH} {pages['new'][:12] if pages['new'] else 'unchanged'}")

        # 8. publish: prerelease, never latest
        tools.gh("api", "-X", "PATCH", f"repos/{tools.slug}/releases/{draft_id}", "-F", "draft=false",
                 "-F", "prerelease=true", "-f", "make_latest=false")
        rel = tools.api_json(f"repos/{tools.slug}/releases/{draft_id}")
        if rel.get("draft") or not rel.get("prerelease") or rel.get("tag_name") != use_tag:
            raise Refuse(f"published release flags wrong: {rel.get('draft')=} {rel.get('prerelease')=} {rel.get('tag_name')=}")
        latest = tools.api_json(f"repos/{tools.slug}/releases/latest")
        if latest and latest.get("tag_name") == use_tag:
            raise Refuse(f"{use_tag} became the latest release: fix this on GitHub now (edit: Set as latest = off)")
        step(8, f"published as prerelease; latest is still {latest.get('tag_name') if latest else '<none>'}")
        ledger_publish_line(ledger_name, f"PUBLISHED {use_tag} as prerelease (not latest)"
                            + (f"; {waiver_fact}" if waiver_fact else "") + (f"; {window_fact}" if window_fact else ""), rel.get("html_url", ""))

        # 9. re-download and compare
        dl = scratch / "redownload"
        dl.mkdir(exist_ok=True)
        tools.gh("release", "download", use_tag, "--repo", tools.slug, "--dir", str(dl), "--clobber")
        for n, p in assets_all.items():
            f = dl / n
            if not f.is_file():
                raise Refuse(f"re-download lacks {n}")
            if sha256_file(f) != sha256_file(p):
                raise Refuse(f"re-downloaded {n} differs from the local file: the published asset is wrong, ship the next beta")
        step(9, f"re-downloaded {len(assets_all)} assets, every sha256 equals the local file")

        # 9b. the same Pages check on the published release
        if pages is not None:
            argv = pages_check_argv(args, args.tag, sha256_file(local[names["app"]]), sha256_file(local[names["fs"]]), tools.gh_cmd,
                                    pages["new"])
            if run_pages_check(argv) != 0:
                raise Refuse("the Pages check failed on the published release (output above)")
            step("9b", "pages check PASS on the published release")
            ledger_publish_line(ledger_name, f"Pages check PASS on the published release {args.tag}", f"{PAGES_BRANCH} {pages['new'][:12] if pages['new'] else 'unchanged'}")
    except BaseException:       # a Refuse, a crash or Ctrl+C from the push on: say what origin looks like, whatever this process saw
        if pages_push_started:
            pages_after_failure(pages, args.tag, semver, pages_pushed)
        raise
    finally:
        if args.dry_run:
            tools.git("tag", "-d", use_tag, check=False)

    if pages is not None and not args.dry_run:                  # every step passed, including 9b: the clone has nothing left to tell
        if remove_pages_clone(pages["dir"]):
            step("9c", f"pages clone {pages['dir']} deleted (every check passed)")

    # 9d. a second copy of the ledger (TASK-3683); a failure is said and does not undo the publish
    if not args.dry_run and os.environ.get("OTGW_BUILD_LEDGER", "1") != "0":
        print(ledger_backup_line())

    # 10. what to post (this script posts nothing)
    post_dir = default_ledger_dir()
    key = semver
    keys = post_dir / "published-tags.txt"
    posted = keys.is_file() and key in keys.read_text(encoding="utf-8").split()
    print("\n=== PUBLISHED. For the coordinator / BlueFlame to post ===")
    print(f"release   : https://github.com/{tools.slug}/releases/tag/{use_tag}")
    print(f"tag       : {use_tag} -> {commit[:9]}   zip githash {githash}")
    print(f"zip sha256: {sha256_file(local[names['zip']])}  ({names['zip']})")
    if waiver_fact:
        print(f"soak      : {waiver_fact}")
    if window_fact:
        print(f"window    : {window_fact}")
    if args.no_pages:
        print("pages     : SKIPPED (--no-pages): the in-app update does not offer this beta until channels.json on gh-pages names it")
    elif pages is None:
        print(f"pages     : local only ({args.pages_dir}), nothing pushed")
    elif pages["new"]:
        print(f"pages     : {PAGES_BRANCH} {pages['prev'][:9]}..{pages['new'][:9]} pushed, channels.json names {args.tag}, "
              "check PASS before and after the publish"
              + (f"; DOWNGRADE from {pages['downgrade_from']} (--allow-pages-downgrade)" if pages["downgrade_from"] else "")
              + ("; downgrade check skipped (--allow-pages-downgrade)" if pages["check_skipped"] else ""))
    else:
        print(f"pages     : {PAGES_BRANCH} already had {args.tag}, nothing to push, check PASS before and after the publish")
    print(f"capture   : {len(capture)} loose assets next to the zip (each equal to its zip member and to the tag):")
    for cap_name, cap_path in ((n, uploads[n]) for n in capture):
        print(f"            {sha256_file(cap_path)}  {cap_name}")
    print(f"ledger    : zip key {key} {'FOUND in published-tags.txt: post a short note with the release link '
          'and the earlier zip message id from published-posts.tsv, do not run discord-post-build.sh' if posted else 'not in published-tags.txt: the zip is not posted yet (discord-post-build.sh from a worktree at the tag commit)'}")
    print("then    : #beta-testing announcement per SKILL.md Phase 6.2; read every post back")
    return 0


def main(argv=None, gh_cmd=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 epilog="Pages: gh-pages is pushed by default with every public 2.x beta (Robert, DM 1580549858341818459, 2026-12-10), "
                                        "checked before and after the publish; --no-pages switches it off. A stable release (/release-2x) is out of "
                                        "scope and keeps its per-action yes: this script refuses a stable tag.")
    ap.add_argument("--tag", required=True, help="v2.0.0-beta.N")
    ap.add_argument("--release-commit", required=True)
    ap.add_argument("--build-dir", default="build")
    ap.add_argument("--soaked-sha256", required=True, help="sha256 of the .ino.bin that passed the soak")
    ap.add_argument("--verdict", required=True, help=f"soak verdict file (verdict: PASS, soak_minutes: {MIN_SOAK_MINUTES} or more)")
    ap.add_argument("--notes", required=True, help="docs/releases/RELEASE_NOTES_<semver>.md")
    ap.add_argument("--soak-waiver", default=None,
                    help=f"the maintainer's words, quoted verbatim, that allow a PASS soak under {MIN_SOAK_MINUTES} min for this one publish; "
                         "recorded in the step output, the build ledger and the PUBLISHED line (soak_class small stays refused)")
    ap.add_argument("--window-exception", default=None,
                    help=f"publish outside 07:00 to 22:00 or within {SPACING_TEXT} of the last public beta: the reason (a hotfix for a public beta "
                         "that breaks or crashes units) or the maintainer's words, quoted verbatim; recorded in the step output, the build "
                         "ledger, the PUBLISHED line and the report")
    ap.add_argument("--theme", required=True, help="short theme for the release title and the tag message")
    ap.add_argument("--label", default=None,
                    help="name of a release candidate, RC and one or two digits (RC3): goes in front of the theme in the release title and in "
                         "channels.json, where the web UI reads it (TASK-3824)")
    ap.add_argument("--build-commit", default=None,
                    help="the commit the soaked build was made from; the zip githash must be it and the release "
                         "commit must add nothing under src/, libraries/, scripts/, build.py, platformio.ini")
    ap.add_argument("--require-text", action="append", default=[],
                    help="text that must be in the release body (repeatable), for example the numbers of a check")
    ap.add_argument("--append-body", default=None,
                    help="file whose text is appended to the body AFTER the shortening, in front of the footer "
                         "('## How to report'); it is also a required text, so it cannot be dropped")
    ap.add_argument("--pages-dir", default=None,
                    help="LOCAL-ONLY Pages step: write releases/<tag>/ (manifest + images) and channels.json into this directory and "
                         "re-read them (TASK-3240); nothing is pushed from it. Without it the script clones origin/gh-pages itself and "
                         "pushes (the default)")
    ap.add_argument("--allow-pages-downgrade", action="store_true",
                    help="let the Pages step replace a NEWER beta in channels.json with this older one (refused by default: the in-app "
                         "update would move backwards); named in the 3c line, the ledger and the report")
    ap.add_argument("--no-pages", action="store_true",
                    help="skip the Pages step (the in-app update will not offer this beta until gh-pages names it); loud in the output, "
                         "the ledger and the report")
    ap.add_argument("--partition-layout", default=None,
                    help="partition table the images need, for example safeboot3; default: the previous beta's, when "
                         "partitions_otgw_esp32.csv is unchanged since its githash")
    ap.add_argument("--needs-usb-from", default=None,
                    help="oldest version that can take this release over WiFi; older units need USB (docs/design/oneclick-manifest-schema.md); "
                         "'none' = never; default: the previous beta's, under the same condition")
    ap.add_argument("--require-pages", action="store_true",
                    help="accepted for old command lines: the Pages step is the default now (refused together with --no-pages)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--yes-publish", action="store_true", help="required for a real (non dry) run")
    ap.add_argument("--latest", action="store_true", help="refused: a beta is never the latest release")
    ap.add_argument("--repo", default=".", help="the git worktree at (or containing) the release commit")
    ap.add_argument("--slug", default=REPO_SLUG)
    ap.add_argument("--scratch", default=None, help="scratch directory (default: a new temp dir)")
    ap.add_argument("--ledger", default=None, help="dry-run ledger file (default: <OTGW-capture>/beta-publish-dryruns.tsv)")
    ap.add_argument("--gh", default="gh")
    a = ap.parse_args(argv)
    try:
        return run(a, gh_cmd or shlex.split(a.gh, posix=(os.name != "nt")))
    except Refuse as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
