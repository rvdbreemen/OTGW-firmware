#!/usr/bin/env python3
"""Per-build ledger: the single truth for one build (TASK-3176).

A ledger is one Markdown file per build, OTGW-field-data/_builds/<build>.md (for example 2.0.0-beta.504+1d0c5e4.md; a name without the githash finds it too, TASK-3472): a STATUS block the
coordinator rewrites and an append-only Log below the line '## Log', one table row per fact:
  | time | who | type | fact | evidence |
Types: build | bench | soak | test | review | decision | waiver | publish | note | issue | field (a field-proof verdict from telemetry, TASK-3387; never a hardware leg).

  python scripts/buildledger.py add <build> <who> <type> "<fact>" ["<evidence>"] [--supersedes <hash>] [--range-diff <path>]
      a build line needs a githash, .ino.bin and its sha256, or it is refused: "BUILD 2.0.0-beta.504+1d0c5e4: .ino.bin 2169520 B sha256 d62621202604"
  python scripts/buildledger.py open <build> [--supersedes <hash>]
  python scripts/buildledger.py reserve <label> <lane> [--hash <hash>]
  python scripts/buildledger.py check <build> --for publish
  python scripts/buildledger.py archive --days 7 [--dry-run]

Ledger directory: env OTGW_BUILD_LEDGER_DIR, else <repo>/../OTGW-field-data/_builds (the repo is the one that holds this file; worktrees sit
next to OTGW-field-data too). Standard library only. The time comes from the machine clock (--now YYYY-MM-DD HH:MM overrides it for tests).
"""
import argparse
import contextlib
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

TYPES = ("build", "bench", "soak", "test", "review", "decision", "waiver", "publish", "note", "issue", "field")
LOG_HEADER = "## Log (append-only)"
TEMPLATE = """# Build {build}: the one truth for this build (ledger)

Every fact about this build goes in the Log below with a time from the machine clock (scripts/buildledger.py add). A fact that is not in
the Log does not count. The STATUS block is rewritten by the coordinator; the Log is append-only.

## STATUS (coordinator rewrites this block)

- Stage: not published.
- Source:
- Binary:
- NOT verified:

One example per type (this comment block is never read; the rows go below the Log header):
<!--
| time | who | type | fact | evidence |
| 2026-11-29 09:44 | poc-dev | build | BUILD 2.0.0-beta.504+1d0c5e4: .ino.bin 2169520 B sha256 d62621202604, size 94.58 % | build/ |
| 2026-11-29 07:18 | bench-tester | bench | OTA on .63 ok, settings diff empty | EVIDENCE.md |
| 2026-11-29 08:18 | bench-tester | soak | .63 soak PASS, 15 min on 1d0c5e4: 30/30 samples, no restart | EVIDENCE.md |
| 2026-11-29 09:20 | dev | test | run_tests 127 pass 0 fail | output file |
| 2026-11-29 06:00 | architect | review | second read, read only, 3 Musts met | note file |
| 2026-11-29 08:42 | coordinator | decision | candidate bench accepted as PASS | |
| 2026-11-29 09:46 | robert | waiver | no extra soak of the release build | CLI |
| 2026-11-29 09:55 | docs | publish | PUBLISHED v2.0.0-beta.504 | release URL |
| 2026-11-29 09:49 | dev | note | any other fact | |
| 2026-11-29 09:30 | dev | issue | something found that is open | |
| 2026-12-10 23:30 | field-proof | field | TASK-3277 AC2 INSUFFICIENT: units 1 of 2, days 1 of 2 | inputs 1a2b3c4d |
-->

{log_header}

| time | who | type | fact | evidence |
|---|---|---|---|---|
"""


def repo_root():
    return Path(__file__).resolve().parent.parent


def ledger_dir():
    env = os.environ.get("OTGW_BUILD_LEDGER_DIR")
    if env:
        return Path(env)
    return repo_root().parent / "OTGW-field-data" / "_builds"


def ledger_path(build, directory=None):
    """The file of a build. One naming rule (TASK-3472): <version>-beta.N+<githash>.md. A name without the githash finds the one ledger of that
    label; with more than one it finds the build that holds the label in _labels.json, and otherwise no file (say the githash)."""
    folder = Path(directory or ledger_dir())
    exact = folder / f"{build}.md"
    if "+" in build or exact.exists():
        return exact
    found = sorted(folder.glob(f"{build}+*.md"))
    if len(found) > 1:
        held = (read_labels(directory).get(build) or {}).get("build")
        found = [p for p in found if p.stem == held]
    return found[0] if len(found) == 1 else exact


def clean(text):
    return str(text).replace("\r", " ").replace("\n", " ").replace("|", "/").strip()


def now_text(now=None):
    if now:
        return now
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


# TASK-3309: one label, several binaries. The prerelease label (the build name before '+') belongs to one lane and one hash; a second
# ledger for the same label with another hash is refused unless --supersedes names the reserved hash. The reservation lives beside the
# ledgers in _labels.json (never in the repo), so it survives a worktree switch; a superseded ledger gets a 'superseded-by' note row.
LABELS_FILE = "_labels.json"


def labels_path(directory=None):
    return Path(directory or ledger_dir()) / LABELS_FILE


def label_of(build):
    return build.split("+", 1)[0]


def hash_of(build):
    return build.split("+", 1)[1].lower() if "+" in build else ""


def read_labels(directory=None):
    try:
        data = json.loads(labels_path(directory).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_labels(data, directory=None):
    path = labels_path(directory)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with ledger_lock(path):
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, path)


def reserve(label, lane, directory=None, now=None, githash=None):
    """Bind a prerelease label to a lane. The hash is bound by the first ledger for that label, or here with --hash."""
    data = read_labels(directory)
    entry = data.get(label)
    if entry and entry.get("lane") != lane:
        raise ValueError(f"label {label} is reserved for lane {entry.get('lane')} "
                         f"({entry.get('build') or label + '+' + (entry.get('hash') or '?')}); reserve it in that lane")
    entry = entry or {"lane": lane, "hash": None, "build": None, "reserved": now_text(now), "history": []}
    entry["lane"] = lane
    if githash:
        entry["hash"] = githash.lower()
        entry["build"] = label + "+" + githash.lower()
    elif not entry.get("hash"):
        # The build is opened before the label is reserved in practice: exactly one existing ledger for the label names its hash.
        existing = sorted(p.stem for p in Path(directory or ledger_dir()).glob(label + "+*.md"))
        if len(existing) == 1:
            entry["hash"], entry["build"] = hash_of(existing[0]), existing[0]
    data[label] = entry
    write_labels(data, directory)
    return entry


def bind_label(build, directory=None, supersedes=None, now=None):
    """The label check for open/add. Returns the reservation (or None when the label was never reserved).
    A different hash needs --supersedes <reserved hash>; that writes 'superseded-by <build>' into the old ledger."""
    label, githash = label_of(build), hash_of(build)
    if not githash:
        return None
    data = read_labels(directory)
    entry = data.get(label)
    if not entry:
        return None
    old = entry.get("build") or (label + "+" + (entry.get("hash") or ""))
    if not entry.get("hash") or entry.get("hash") == githash:
        if entry.get("hash") != githash:
            entry["hash"], entry["build"] = githash, build
            write_labels(data, directory)
        return entry
    if not supersedes:
        raise ValueError(f"label {label} is reserved for {old} (lane {entry.get('lane')}); "
                         f"pass --supersedes {entry['hash']} to replace it")
    if supersedes.lower()[:7] != entry["hash"][:7]:
        raise ValueError(f"--supersedes {supersedes} is not the reserved hash {entry['hash']} of {label}")
    if old and old != build:
        entry.setdefault("history", []).append(old)
        add(old, "buildledger", "note", f"superseded-by {build} (lane {entry.get('lane')})", "", directory, now)
    entry["hash"], entry["build"] = githash, build
    write_labels(data, directory)
    return entry


def open_ledger(build, directory=None, supersedes=None, now=None):
    bind_label(build, directory, supersedes, now)
    path = ledger_path(build, directory)
    if path.exists():
        return path, False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.format(build=build, log_header=LOG_HEADER), encoding="utf-8", newline="\n")
    return path, True


# A field row (TASK-3387) names a unit by the first 4 characters of its telemetry id, never by the whole id. The refusal is by the names of the unit
# folders under OTGW-field-data/remote-telemetry/ (every id that was ever pulled has one) and by the legacy otgw-<12 hex> form, which embeds a MAC.
# A shape rule would not do: [a-z2-7]{10} matches ordinary words such as "background".
LEGACY_UNIT_ID = re.compile(r"(?<![0-9a-z])otgw-[0-9a-f]{12}(?![0-9a-z])", re.I)


def unit_folder_names(directory=None):
    roots = {Path(directory or ledger_dir()).parent}
    if os.environ.get("OTGW_FIELD_DATA"):
        roots.add(Path(os.environ["OTGW_FIELD_DATA"]))
    names = set()
    for root in roots:
        try:
            names.update(p.name.lower() for p in (root / "remote-telemetry").iterdir() if p.is_dir())
        except OSError:
            pass
    return names


def refuse_whole_unit_id(text, directory=None):
    low = str(text).lower()
    if LEGACY_UNIT_ID.search(low):
        raise ValueError("a field line must not carry a legacy telemetry id (it embeds a MAC): use the first 4 characters")
    for uid in unit_folder_names(directory):
        if uid in low:
            raise ValueError("a field line must not carry a whole telemetry id: use the first 4 characters")


@contextlib.contextmanager
def ledger_lock(path, timeout=5.0, stale=30.0):
    """One writer at a time per ledger: a <ledger>.lock file made with O_EXCL (works across threads and processes on both platforms).
    A lock older than `stale` seconds is the leftover of a crashed writer and is taken over."""
    lock = Path(str(path) + ".lock")
    deadline = time.monotonic() + timeout
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError):   # PermissionError: Windows, the other writer's unlink is still pending
            try:
                if time.time() - lock.stat().st_mtime > stale:
                    lock.unlink()
                    continue
            except OSError:
                continue
            if time.monotonic() > deadline:
                raise TimeoutError(f"ledger {Path(path).name} is locked by another writer for more than {timeout:.0f} s")
            time.sleep(0.005)
    try:
        yield
    finally:
        try:
            lock.unlink()
        except OSError:
            pass


def add(build, who, typ, fact, evidence="", directory=None, now=None, supersedes=None, range_diff=None):
    """Append one row. Returns the ledger path, or None when the build has no ledger (never creates one).
    Writers are serialised by ledger_lock: a plain open(path, "a") lost rows when 8 threads appended at once on Windows (the CRT
    seeks to the end and writes as two steps, also with O_APPEND); tests/test_buildledger.py test_concurrent_adds_never_interleave_rows.
    TASK-3309: bind_label() applies the label reservation first (--supersedes), and --range-diff records the range-diff path in the
    evidence column of a build row, which check --for publish demands when the bench names another commit of the same binary."""
    if typ not in TYPES:
        raise ValueError(f"type must be one of {', '.join(TYPES)}")
    if typ == "build":
        problems = build_line_problems(clean(fact))
        if problems:
            raise ValueError(f"the build line needs {', '.join(problems)}; nothing is written. Example: {BUILD_LINE_EXAMPLE}. "
                             "Another fact about the build (static RAM, image growth) is a line of type note")
    if typ == "field":
        refuse_whole_unit_id(f"{who} {fact} {evidence}", directory)
    bind_label(build, directory, supersedes, now)
    path = ledger_path(build, directory)
    if not path.exists():
        return None
    evidence = clean(evidence)
    if range_diff:
        evidence = ((evidence + " ") if evidence else "") + "range-diff " + clean(range_diff)
    row = f"| {now_text(now)} | {clean(who)} | {typ} | {clean(fact)} | {evidence} |\n"
    with ledger_lock(path):
        with open(path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(row)
    return path


def read_rows(path):
    """The Log rows as dicts: time, who, type, fact, evidence."""
    rows, in_log = [], False
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## Log"):
            in_log = True
            continue
        if not in_log or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if len(cells) < 4 or cells[0] in ("time", "---") or set(cells[0]) <= set("-|: "):
            continue
        cells += [""] * (5 - len(cells))
        rows.append(dict(zip(("time", "who", "type", "fact", "evidence"), cells[:5])))
    return rows


def status_block(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    start = text.find("## STATUS")
    end = text.find("## Log")
    return text[start:end].strip() if start >= 0 and end > start else ""


HEX = re.compile(r"(?<![0-9a-zA-Z])(?=[0-9]*[a-f])[0-9a-f]{7,64}(?![0-9a-zA-Z])", re.I)


def hex_tokens(text):
    return [t.lower() for t in HEX.findall(text)]


# TASK-3810: what a complete build line is. add() and check_for_publish() both use build_line_problems(), so a line that add accepts is a
# line that the publish check accepts. The checksum is the hex run after the word sha256; every other hex run can be the githash. A githash
# of digits only is accepted as <version>+<githash>, because HEX wants a letter (a size in bytes is not a hash).
BUILD_LINE_EXAMPLE = 'build | BUILD 2.0.0-beta.504+1d0c5e4: .ino.bin 2169520 B sha256 d62621202604'
SHA256 = re.compile(r"sha256\b.{0,40}?(?<![0-9a-z])([0-9a-f]{12,64})(?![0-9a-z])", re.I)
PLUS_HASH = re.compile(r"\+([0-9a-f]{7,40})(?![0-9a-z])", re.I)


def build_line_problems(fact):
    """What is missing in one build line (empty = complete)."""
    shas = {t.lower() for t in SHA256.findall(fact)}
    others = [t for t in hex_tokens(fact) + [t.lower() for t in PLUS_HASH.findall(fact)] if len(t) <= 40 and t not in shas]
    problems = []
    if not others:
        problems.append("a githash (7-40 hex, or version+hash)")
    if "ino.bin" not in fact.lower():
        problems.append("the word .ino.bin")
    if not shas:
        problems.append("the sha256 of the .ino.bin (the word sha256 and at least 12 hex)")
    return problems


HARDWARE = re.compile(r"\bon (?:the )?(?:bench )?unit\b|\bunit [.#]?\d+\b|(?<![0-9A-Za-z])\.\d{2,3}(?![0-9])|\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", re.I)  # an ip, .NN or "on unit"; not "unit test"


def names(text, githash, ino_sha):
    low = text.lower()
    return bool((githash and githash.lower()[:7] in low) or (ino_sha and ino_sha.lower()[:12] in low))


# The inputs of the images that are flashed (the app image, the LittleFS image, the safeboot updater and the partition table). Robert's decision "B"
# names `src/ data/ platformio.ini`; the coordinator's decision of 10 Dec 2026 07:48 (stricter only: a refusal costs one bench line, a false "same
# binary" breaks the soaked-equals-published rule) adds the rest. Each entry with the line that shows it is an input:
#   src/                              platformio.ini:13 src_dir, :14 data_dir = src/OTGW-firmware/data (so data/ under src/ is covered), :20 lib_extra_dirs = src/libraries
#   data/                             Robert's literal list; there is no root data/ (git ls-files data prints nothing)
#   i18n/                             build.py:1072-1073 stages i18n/*.json into the LittleFS image (scripts/webui_pages.py:98 stage_i18n_packs)
#   platformio.ini                    build flags, board, libraries
#   partitions_otgw_esp32.csv         platformio.ini:242 board_build.partitions; build.py:93 firmware_offset is its app0 offset
#   build.py                          build.py:941 stage_data_dir (LittleFS image), :2522-2534 builds the safeboot updater
#   safeboot/                         build.py:2457 SAFEBOOT_DIR, :2532 `platformio run -d safeboot`: its own PlatformIO project, flashed at the factory partition
#   scripts/webui_pages.py            build.py:67 import, :963 write_pages; scripts/platformio_webui.py:18-20 write_update_header, write_asset_headers
#   scripts/platformio_webui.py       platformio.ini:30 pre: script, writes the headers that are compiled in
#   scripts/platformio_version.py     platformio.ini:28 pre: script, updates version.h; scripts/autoinc-semver.py is what it runs (platformio_version.py:25)
#   scripts/autoinc-semver.py
#   scripts/patch_pio_libs.py         platformio.ini:29 pre: script, patch 4 changes the compiled AsyncTCP (patch_pio_libs.py:12-13, ADR-232)
#   scripts/asynctcp_patch.py         the stored fix that patch_pio_libs.py applies (patch_pio_libs.py:13)
# TASK-3896 added the inputs below; they were missing, so a build that differed only there counted as the same binary:
#   scripts/espasyncws_parse_patch.py, scripts/espasyncws_accept_patch.py, scripts/espasyncws_patch.py   change the compiled ESPAsyncWebServer (patch_pio_libs.py)
#   scripts/patches/                  the patch texts that those scripts and asynctcp_patch.py apply
#   scripts/platformio_linker_script.py, scripts/ble_iram_ld.py             platformio.ini post: script, the linker script of the app (ADR-373)
#   scripts/iram_trim.py              platformio_linker_script.py: linker options and the ring buffer object of the app (ADR-392, TASK-3745)
#   scripts/freertos_flash_ld.py      platformio_linker_script.py: which FreeRTOS functions run from flash (TASK-3905)
#   scripts/heap_flash_ld.py          platformio_linker_script.py: the heap runs from flash (TASK-3906)
#   include/                          platformio.ini -Iinclude: sdkconfig.h, compiled into every file (ADR-185)
#   tests/fixtures/otgw_simulation.builtin.log   webui_pages.py deflates it into a header that is compiled in (ADR-247)
#   config.py                         the folders build.py reads from
#   requirements-build.txt            the minifiers of the web files in the LittleFS image
#   build.bat, build.sh               choose the Python that compresses those files, and install the minifiers
# tests/test_buildledger_image_inputs.py derives the inputs from the build and is red when one is missing here.
# The literal `src/ data/ platformio.ini` alone lets the language-pack pair b0f20d6 to fc7732f (i18n/de.json) through: i18n/ lives in the repo root.
SAME_BINARY_PATHS = ("src/", "data/", "i18n/", "platformio.ini", "partitions_otgw_esp32.csv", "build.py", "safeboot/",
                     "scripts/webui_pages.py", "scripts/platformio_webui.py", "scripts/platformio_version.py", "scripts/autoinc-semver.py",
                     "scripts/patch_pio_libs.py", "scripts/asynctcp_patch.py",
                     "scripts/espasyncws_parse_patch.py", "scripts/espasyncws_accept_patch.py", "scripts/espasyncws_patch.py", "scripts/patches/",
                     "scripts/platformio_linker_script.py", "scripts/ble_iram_ld.py", "scripts/iram_trim.py", "scripts/freertos_flash_ld.py", "scripts/heap_flash_ld.py",
                     "include/",
                     "tests/fixtures/otgw_simulation.builtin.log", "config.py", "requirements-build.txt", "build.bat", "build.sh")
EXIT_ZERO = re.compile(r"\bexit(?:s|ed)?(?:\s+code)?\s*[:=]?\s*0\b", re.I)


def git_text(repo, *args):
    """(exit code, stdout) of one read-only git call; (None, '') when git cannot be started."""
    try:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None, ""
    return done.returncode, done.stdout


def same_binary(old, new, notes, repo=None):
    """Robert, DM reply "B" (id 1580467253013512273): a rebuild whose `git diff --quiet <benched> <new> -- <SAME_BINARY_PATHS>` is empty counts as the same
    binary as the benched one, with ONE ledger note line that holds the command and its exit code 0. Returns (True, "") or (False, reason). The check runs
    git itself: the note line alone is never trusted, and a diff that is not empty is refused whatever the note says."""
    repo = Path(repo or repo_root())
    cmd = "git diff --quiet %s %s -- %s" % (old[:7], new[:7], " ".join(SAME_BINARY_PATHS))
    rc, _ = git_text(repo, "diff", "--quiet", old, new, "--", *SAME_BINARY_PATHS)
    if rc == 1:
        _, out = git_text(repo, "diff", "--name-only", old, new, "--", *SAME_BINARY_PATHS)
        changed = [n for n in out.splitlines() if n][:3]
        return False, "%s to %s differs in %s" % (old[:7], new[:7], ", ".join(changed))
    if rc != 0:
        return False, "git could not compare %s and %s (exit %s)" % (old[:7], new[:7], rc)
    for r in notes:
        low = r["fact"].lower()
        if old[:7].lower() in low and new[:7].lower() in low and "git diff --quiet" in low and EXIT_ZERO.search(r["fact"]):
            return True, ""
    return False, "the diff is empty, now write the note line: note | %s exit 0" % cmd


# The soak of a published binary (Robert, 2026-12-24 11:15, typed: "Breng maximale soak tijd op 15min. Alleen voor een echte release gaan we lang soak van
# 75min doen."): 15 min for a beta or release candidate, 75 min for a stable release. This replaces the 60 min and the class small of TASK-3466; an old
# `class small` line of 15 min passes for a beta like any other.
BETA_SOAK_MIN = 15
STABLE_SOAK_MIN = 75
SOAK_MIN = re.compile(r"(\d+(?:\.\d+)?)\s*min(?:utes?)?\b", re.I)
STABLE_BUILD = re.compile(r"v?\d+\.\d+\.\d+(?:\+.*)?")      # 2.0.0 or 2.0.0+1d0c5e4; a prerelease has -beta.N, -rc.N or the like
# TASK-3717: the result of a soak or bench line. The words count in capitals only: a PASS line may say "boot 42 start and end" or "0 failed".
# "no FAIL" is not a failure, and "no PASS" is not a pass.
NEGATED = re.compile(r"\b(?:no|not|not a|without|zero|0|geen|niet)\s+(?:FAIL(?:ED|URES?|S)?|PASS(?:ED)?|INTERRUPTED)\b")
RESULT_FAIL = re.compile(r"\bFAIL(?:ED|URES?|S)?\b")
RESULT_OPEN = re.compile(r"\b(?:START(?:ED)?|INTERRUPTED)\b")
RESULT_PASS = re.compile(r"\bPASS(?:ED)?\b")
SOAK_WORD = re.compile(r"\bsoak", re.I)    # a waiver line replaces a soak only when it names the soak (Robert, 2026-12-24 20:09: "Ja, nu meteen")


def result_of(fact):
    """'fail', 'open' (only started, or interrupted), 'pass' or None (no result word)."""
    text = NEGATED.sub(" ", fact)
    if RESULT_FAIL.search(text):
        return "fail"
    if RESULT_OPEN.search(text):
        return "open"
    return "pass" if RESULT_PASS.search(text) else None


def soak_minutes_needed(build):
    return STABLE_SOAK_MIN if STABLE_BUILD.fullmatch(build) else BETA_SOAK_MIN


def soak_problem(fact, build):
    """Why a soak line is no evidence for a publish of build (None = fine): it needs the result PASS and enough minutes."""
    result = result_of(fact)
    if result != "pass":
        return {"fail": "its result is FAIL", "open": "it only started or was interrupted"}.get(
            result, "it has no result, PASS in capitals is needed")
    need = soak_minutes_needed(build)
    m = SOAK_MIN.search(fact)
    if not m:
        return "it does not name its length in min"
    if float(m.group(1)) >= need:
        return None
    return f"a soak of {float(m.group(1)):g} min is under the {need} min of a {'stable release' if need == STABLE_SOAK_MIN else 'beta'}"


def unit_of(fact):
    """The unit a line is about, as '.63' or 'unit 2'; None when it names none."""
    m = HARDWARE.search(fact)
    if not m:
        return None
    text = m.group(0).lower()
    return "." + text.rsplit(".", 1)[1] if "." in text and not text.startswith("unit") else " ".join(text.split())


def quoted(r):
    """One ledger line in a refusal, so that the reader can find it."""
    return f'line {r["time"]} {r["who"]} {r["type"]} "{r["fact"][:110]}"'


def check_for_publish(build, directory=None, githash=None, ino_sha=None, repo=None):
    """What is missing for a publish (empty = ready), and the STATUS block. Line-type checks, lenient on wording and order:
      - one 'build' line that is complete by itself: a githash, the word .ino.bin and its sha256, see build_line_problems(), the same rule as
        in add() (a sha token alone never satisfies the githash);
      - the hardware leg: a 'bench' line (or a 'soak' line) on a unit (the word unit, or an ip like .63 / 192.168.x.y); a host 'test' or a
        read-only 'review' never counts; and a 'soak' line or a 'waiver' line for the soak;
      - results (TASK-3717): a 'soak' line counts only with PASS and its minutes (soak_problem()); per unit the last finished soak of this binary
        decides, so a FAIL after a PASS blocks until a later PASS on that unit, or a soak waiver written after the FAIL. A waiver replaces a soak
        only when its line names the soak. A 'bench' line that says
        FAIL, START or INTERRUPTED is no evidence; it does not block, because one ledger holds benches of many features;
      - with githash/ino_sha (beta_publish passes the githash of the RELEASE commit and the sha256 of the .ino.bin it uploads): the build lines
        carry both, the bench line and the soak line (or a waiver) name that githash or the sha prefix, so a bench of another binary does not count.
        Exception (Robert, DM reply "B"): a bench, soak or waiver line that names another COMMIT counts when that commit is the same binary as the
        release, see same_binary(): `git diff --quiet <benched> <release> -- <SAME_BINARY_PATHS>` exits 0 (run here, in `repo`, default
        this repository) and one 'note' line holds that command and its exit code 0.
    'issue' lines never block; they are listed so the human reads them."""
    path = ledger_path(build, directory)
    if not path.exists():
        return [f"no ledger for {build} ({path})"], ""
    rows = read_rows(path)
    missing = []
    bound = bool(githash and ino_sha)
    build_rows = [r for r in rows if r["type"] == "build"]
    incomplete = [build_line_problems(r["fact"]) for r in build_rows]
    if not build_rows or all(incomplete):
        need = min(incomplete, key=len) if incomplete else build_line_problems("")
        missing.append("a complete 'build' line; it needs " + ", ".join(need) + "; example: " + BUILD_LINE_EXAMPLE)
    if bound:
        g, sh = githash.lower()[:7], ino_sha.lower()[:12]
        if not any(g in r["fact"].lower() and sh in r["fact"].lower() for r in build_rows):
            missing.append(f"a 'build' line that names the release githash {g} AND the .ino.bin sha256 prefix {sh} (the binary that is published)")
    repo_dir = Path(repo or repo_root())
    notes = [r for r in rows if r["type"] == "note"]
    tried = {}   # another commit named in a bench/soak/waiver line -> (ok, reason), or None when the token is no commit

    def covers(r):
        """The line names the release (githash or sha prefix), or a commit that is the same binary as the release."""
        if names(r["fact"], githash, ino_sha):
            return True
        found = False
        for tok in hex_tokens(r["fact"]):
            if not githash or tok[:7] == githash.lower()[:7]:
                continue
            if tok not in tried:
                rc, _ = git_text(repo_dir, "cat-file", "-e", tok + "^{commit}")
                tried[tok] = same_binary(tok, githash, notes, repo_dir) if rc == 0 else None
            if tried[tok] and tried[tok][0]:
                found = True
        return found

    hw = [r for r in rows if r["type"] in ("bench", "soak") and HARDWARE.search(r["fact"])]
    on_unit = [r for r in rows if r["type"] == "bench" and HARDWARE.search(r["fact"])]
    benches = [r for r in on_unit if result_of(r["fact"]) not in ("fail", "open")]
    if not benches:
        why = "".join(f"; {quoted(r)} does not count: it says {'FAIL' if result_of(r['fact']) == 'fail' else 'START or INTERRUPTED'}" for r in on_unit)
        missing.append("a 'bench' line on a unit (the hardware leg; the fact names the unit or its ip like .63; a host 'test' or a read-only 'review' does not count); example: bench | OTA on .63 PASS" + why)
    soaks = [r for r in rows if r["type"] == "soak" and HARDWARE.search(r["fact"])]
    waivers = [r for r in rows if r["type"] == "waiver" and SOAK_WORD.search(r["fact"])]
    other_waivers = [r for r in rows if r["type"] == "waiver" and not SOAK_WORD.search(r["fact"])]
    not_soak = "".join(f"; {quoted(r)} does not replace the soak: it does not name it" for r in other_waivers)
    soak_why = {}
    for r in soaks:
        why_not = soak_problem(r["fact"], str(build))
        if why_not:
            soak_why[id(r)] = why_not
    if soaks and not waivers and all(id(r) in soak_why for r in soaks):
        missing.append("a valid 'soak' line: " + "; ".join(f"{quoted(r)} does not count: {soak_why[id(r)]}" for r in soaks) + not_soak)
    elif not soaks and not waivers:
        missing.append("a 'soak' line on a unit or a 'waiver' line (a soak that was waived, Robert's words verbatim); example: soak | .63 soak PASS, 15 min on 1d0c5e4 (75 min for a stable release)   or   waiver | Robert: no extra soak of 1d0c5e4" + not_soak)
    failed = {}                               # unit -> its last soak line of this binary, when that says FAIL
    for r in rows:
        if r["type"] == "waiver" and SOAK_WORD.search(r["fact"]) and (not bound or covers(r)):
            failed.clear()
        if r["type"] != "soak":
            continue
        result, unit = result_of(r["fact"]), unit_of(r["fact"])
        ours = not bound or covers(r)
        # a FAIL counts against this binary also when it names no binary at all; not when it names another commit
        if result == "fail" and (ours or not any(tried.get(tok) for tok in hex_tokens(r["fact"]))):
            failed[unit] = r
        elif result == "pass" and unit and ours and id(r) not in soak_why:
            failed.pop(unit, None)
            failed.pop(None, None)
    for r in failed.values():
        missing.append(f"a later 'soak' line with PASS on the same unit: {quoted(r)} is the last soak result there and says FAIL")
    if bound:
        bench_ok = any(covers(r) for r in benches)
        soak_ok = any(covers(r) for r in waivers) or any(covers(r) and id(r) not in soak_why for r in soaks)
        why = "; ".join("%s: %s" % (tok[:7], res[1]) for tok, res in tried.items() if res and not res[0])
        why = f" (same-binary check: {why})" if why else ""
        # TASK-3309: a bench of another commit that is the same binary means the lane was rebased between bench and push; the range-diff
        # of the two commits is then the evidence that the content did not change under the bench, and the build line must carry it.
        rebased = sorted(tok for tok, res in tried.items() if res and res[0])
        if rebased and not any(r["type"] == "build" and g in r["fact"].lower() and re.search(r"range-diff\s+\S+", r["evidence"], re.I)
                               for r in rows):
            missing.append(f"a range-diff evidence path on the 'build' line (the lane was rebased: a bench line names {rebased[0][:7]}, "
                           f"the same binary as {githash.lower()[:7]}); add it with: add ... build ... --range-diff <path>")
        if not bench_ok:
            missing.append(f"a 'bench' line on a unit that names the release githash {githash.lower()[:7]} or the sha prefix {ino_sha.lower()[:12]} (the evidence must be of the published binary){why}")
        if not soak_ok:
            missing.append(f"a 'soak' line on a unit, or a 'waiver' line, that names the release githash {githash.lower()[:7]} (soaked or benched a different binary does not count){why}{not_soak}")
    issues = [r for r in rows if r["type"] == "issue"]
    status = status_block(path)
    if issues:
        listing = "\n".join("  - %s %s: %s" % (r["time"], r["who"], r["fact"][:140]) for r in issues)
        status += "\n\nNOTE: %d 'issue' line(s) in the Log (they never block, read them):\n%s" % (len(issues), listing)
    return missing, status


def parse_time(text):
    return datetime.datetime.strptime(text.strip()[:16], "%Y-%m-%d %H:%M")


def archive(days, dry_run=False, directory=None, now=None):
    """Move ledgers whose LAST 'publish' line that says PUBLISHED is older than `days` into archive/<year>/. Returns (moved, kept)."""
    base = Path(directory or ledger_dir())
    current = parse_time(now) if now else datetime.datetime.now()
    moved, kept = [], []
    for path in sorted(base.glob("*.md")):
        published = [r for r in read_rows(path) if r["type"] == "publish" and "PUBLISHED" in r["fact"]]
        if not published:
            kept.append((path.name, "no PUBLISHED line"))
            continue
        when = parse_time(published[-1]["time"])
        age = (current - when).total_seconds() / 86400.0
        if age <= days:
            kept.append((path.name, f"published {age:.1f} days ago"))
            continue
        target = base / "archive" / str(when.year) / path.name
        moved.append((path.name, str(target), f"published {age:.1f} days ago"))
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), str(target))
    return moved, kept


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=None, help="ledger directory (default: env OTGW_BUILD_LEDGER_DIR or ../OTGW-field-data/_builds)")
    ap.add_argument("--now", default=None, help="override the clock, 'YYYY-MM-DD HH:MM' (tests)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("build"); a.add_argument("who"); a.add_argument("type", choices=TYPES); a.add_argument("fact"); a.add_argument("evidence", nargs="?", default="")
    a.add_argument("--supersedes", default=None, help="the reserved hash this build replaces (same label)")
    a.add_argument("--range-diff", default=None, dest="range_diff", help="path of git range-diff <benched>...<this build> when the lane was rebased")
    o = sub.add_parser("open")
    o.add_argument("build"); o.add_argument("--supersedes", default=None)
    rv = sub.add_parser("reserve")
    rv.add_argument("label"); rv.add_argument("lane"); rv.add_argument("--hash", default=None)
    c = sub.add_parser("check")
    c.add_argument("build"); c.add_argument("--for", dest="purpose", default="publish", choices=("publish",))
    c.add_argument("--githash", default=None, help="githash of the binary that is published: bench/soak evidence must name it")
    c.add_argument("--sha", default=None, help="sha256 prefix (12 hex) of the published .ino.bin")
    r = sub.add_parser("archive")
    r.add_argument("--days", type=float, default=7); r.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "open":
        try:
            path, created = open_ledger(args.build, args.dir, args.supersedes, args.now)
        except ValueError as err:
            print(f"refused: {err}")
            return 4
        print(("created " if created else "exists ") + str(path))
        return 0
    if args.cmd == "reserve":
        try:
            entry = reserve(args.label, args.lane, args.dir, args.now, args.hash)
        except ValueError as err:
            print(f"refused: {err}")
            return 4
        print(f"reserved {args.label} for lane {entry['lane']}"
              + (f" ({entry['build']})" if entry.get("build") else " (no hash yet: the first ledger binds it)"))
        return 0
    if args.cmd == "add":
        try:
            path = add(args.build, args.who, args.type, args.fact, args.evidence, args.dir, args.now,
                       args.supersedes, args.range_diff)
        except ValueError as err:
            print(f"refused: {err}")
            return 4
        if path is None:
            print(f"no ledger for {args.build} (run: buildledger.py open {args.build})")
            return 3
        print("ok", now_text(args.now))
        return 0
    if args.cmd == "check":
        missing, status = check_for_publish(args.build, args.dir, args.githash, args.sha)
        if status:
            print(status)
            print()
        if missing:
            print(f"NOT READY to publish {args.build}, missing:")
            for item in missing:
                print("  - " + item)
            return 1
        print(f"ledger {args.build}: the required lines are there")
        return 0
    moved, kept = archive(args.days, args.dry_run, args.dir, args.now)
    for name, target, why in moved:
        print(("would move " if args.dry_run else "moved ") + f"{name} -> {target} ({why})")
    for name, why in kept:
        print(f"kept {name} ({why})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
