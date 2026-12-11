#!/usr/bin/env python3
"""TASK-3387: the field-proof signals of one unit (facts.json and facts.md), from its local remote-telemetry run folders.

Reads OTGW-field-data/remote-telemetry/<unit id>/<run>/ (raw/batches.jsonl and decoded/*) of every run of the unit, merges the runs
(a record counts once by seq, an event line once by its text: the morning and evening pulls overlap), attributes every event to the build
that sent the record it sits in, and counts, per build:
  - health lines (largest free heap block, 1 per minute): count, minimum, a histogram in 1024 B buckets and the time spent in each bucket
    per UTC day, so a band such as 6144 to 8191 B is a sum of buckets 6 and 7;
  - REST results per route index and per route name (the name comes from the kV2Routes table of the build's own githash, 'unknown' when it
    cannot be read): GET 200 counts (rest_gets) and every other status, with the largest free block around each 503 and each GET minute;
  - privacy scan counts over every decoded text (events, SAT ticks, frames, series and, when the firmware images are given, the debug text):
    counts only, the matched text is never stored or printed.
It reports what it measured, never why. Read-only, offline, standard library only (plus the skill's own dl_telemetry for the debug decode).

  python -I field_facts.py --unit <telemetry id> [--field-data DIR] [--repo DIR] [--images-dir DIR [--scan-debug]] [--out DIR]

The output holds the unit as its first 4 characters only; the full id stays in the local folder names.
"""
import argparse
import ast
import bisect
import collections
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SCHEMA_VERSION = 1
BUCKET = 1024            # bytes per largest-block bucket: 6144 and 8192 are bucket edges
MATCH_S = 90             # a health line matches an event when it is at most this many seconds before or after it
GAP_CAP_S = 120          # time between two health lines counts at most this long as time at the first line's value
BUILD_SLACK_MS = 5000    # an event up to this long before its record's t0 still belongs to that record (tick-before-t0 race)
EVENT_RE = re.compile(r"^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.(\d{1,3}))?Z (\w+) (.*)$")
TS_RE = re.compile(r"^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.(\d{1,3}))?Z")
HARD_PATTERNS = ("ipv4", "mac", "hostname_local", "email")      # a hit is a finding
WORD_PATTERNS = ("ssid_word", "mqtt_user_word")                 # a hit is for a human to read (REVIEW)
PATTERNS = {
    "ipv4": re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"),
    "mac": re.compile(r"(?i)\b[0-9a-f]{2}(?:[:-][0-9a-f]{2}){5}\b"),
    "hostname_local": re.compile(r"(?i)\b[\w-]+\.(?:local|lan|home|internal)\b"),
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "ssid_word": re.compile(r"(?i)\bssid\b"),
    "mqtt_user_word": re.compile(r"(?i)\b(?:user(?:name)?|passw(?:or)?d)\s*[=:]"),
}
LOC_KINDS = ("mqtt_pub", "mqtt_in", "setting")                   # event kinds that can carry the weather location
LOC_HINT = re.compile(r"(?i)weather_?l(?:at|on)")
LOC_KEY = re.compile(r"(?i)weather_?l(?:at|on)$")                 # a topic or setting field that ends in the location key
LOC_VALUE = re.compile(r"^-?\d{1,3}(?:\.(\d+))?$")
SECRET_WORDS = ("pass", "key", "token", "secret", "user", "mac", "url", "psk", "auth")   # diagNameIsSecret, localRecording.h:69-74
PLAIN_VALUE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)$")                                       # a plain number, diagIsPlainValue, localRecording.h
NEVER_KINDS = ("telnet_key", "bridge_in", "date")                                             # event kinds the firmware never writes (field-list.md section 3)
TEXT_FILES = (("events", "events.log"), ("sat_ticks", "sat_ticks.log"), ("frames", "frames.csv"), ("series", "series.csv"))
UTC = dt.timezone.utc


def ms_of(match):
    """Epoch ms of a TS_RE / EVENT_RE match (groups 1 to 7)."""
    y, mo, d, h, mi, s = (int(match.group(i)) for i in range(1, 7))
    frac = match.group(7)
    return int(dt.datetime(y, mo, d, h, mi, s, tzinfo=UTC).timestamp()) * 1000 + (int(frac.ljust(3, "0")) if frac else 0)


def day_of(ms):
    return dt.datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d")


# ---------------------------------------------------------------- route names of a build
ROUTE_ROW = re.compile(r"^\s*\{\s*(k\w+|nullptr)\s*,")
ROUTE_CONST = re.compile(r'static\s+const\s+char\s+(k\w+)\[\]\s*(?:PROGMEM)?\s*=\s*"([^"]*)"')


def parse_route_table(source, has_direct_ot=True):
    """Segment names of kV2Routes in table order (the route byte of a rest event is the index), or None when the table is not found.
    Only the HAS_DIRECT_OT conditional is evaluated (the combo image has it on, boards.h); any other #if is read as included."""
    consts = dict(ROUTE_CONST.findall(source))
    m = re.search(r"kV2Routes\[\]\s*PROGMEM\s*=\s*\{", source)
    if not m:
        return None
    names, keep, stack = [], True, []
    for line in source[m.end():].split("};", 1)[0].splitlines():
        s = line.strip()
        if s.startswith("#if"):
            cond = has_direct_ot if "HAS_DIRECT_OT" in s else True
            stack.append((keep, cond))
            keep = keep and cond
        elif s.startswith("#else") and stack:
            keep = stack[-1][0] and not stack[-1][1]
        elif s.startswith("#endif") and stack:
            keep = stack.pop()[0]
        elif keep:
            row = ROUTE_ROW.match(line)
            if row:
                if row.group(1) == "nullptr":
                    break
                names.append(consts.get(row.group(1), "unknown"))
    return names or None


def route_names(repo, githash):
    """Route names of the build at githash from the repo's own history (git show, offline), or None."""
    if not githash:
        return None
    try:
        out = subprocess.run(["git", "-C", str(repo), "show", f"{githash}:src/OTGW-firmware/restAPI.ino"], capture_output=True, timeout=60, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return parse_route_table(out.stdout.decode("utf-8", "replace"))


# ---------------------------------------------------------------- reading the run folders
def run_folders(unit_dir):
    return sorted(p for p in Path(unit_dir).iterdir() if p.is_dir() and (p / "raw" / "batches.jsonl").is_file() and (p / "decoded").is_dir())


def load_records(runs):
    """{seq: (t0_ms, build_id)} over all runs: a record that two overlapping pulls both hold counts once."""
    recs = {}
    for run in runs:
        with open(run / "raw" / "batches.jsonl", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if not line.strip():
                    continue
                d = json.loads(line)
                recs[int(d["seq"])] = (int(d["t0"]), d.get("build_id") or "")
    return recs


class Timeline:
    def __init__(self, records):
        rows = sorted(records.values())
        self.t = [r[0] for r in rows]
        self.b = [r[1] for r in rows]

    def build_at(self, ms):
        i = bisect.bisect_right(self.t, ms + BUILD_SLACK_MS) - 1
        return self.b[i] if i >= 0 and self.b[i] else None


def read_lines(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            yield from fh
    except OSError:
        return


def new_build():
    return {"records": 0, "first_ms": None, "last_ms": None, "name": None,
            "health": {"n": 0, "min_block": None, "max_block": None, "min_free_heap": None, "hist": collections.Counter(),
                       "below_8192_n": 0, "below_8192_s": 0.0, "day_bucket_s": collections.defaultdict(collections.Counter)},
            "rest": collections.defaultdict(lambda: {"get200": 0, "get200_pairs": collections.Counter(), "get200_unbracketed": 0,
                                                     "c503": 0, "c503_pairs": collections.Counter(), "c503_unbracketed": 0,
                                                     "status": collections.Counter()}),
            "privacy": {"scanned": collections.Counter(), "hits": collections.Counter()},
            "location": collections.Counter(), "never_collected": collections.Counter()}


def count_location(counter, rest):
    """Counts one location event by precision: values, finer (more than one decimal digit once trailing zeros are dropped), not_numeric. The value is never kept."""
    try:
        data = ast.literal_eval(rest)
    except (ValueError, SyntaxError):
        return
    if not isinstance(data, dict) or not LOC_KEY.search(str(data.get("topic") or data.get("field") or "")):
        return
    m = LOC_VALUE.match(str(data.get("value", "")).strip())
    if not m:
        counter["not_numeric"] += 1
        return
    counter["values"] += 1
    if len((m.group(1) or "").rstrip("0")) > 1:
        counter["finer"] += 1


def count_setting(counter, rest):
    """Counts one setting event against the never-collected rules: a secret-named field must carry only set or empty, any other
    field a plain number, a boolean or set or empty (diagRedactSetting, localRecording.h). Values are never kept."""
    try:
        data = ast.literal_eval(rest)
    except (ValueError, SyntaxError):
        data = None
    if not isinstance(data, dict) or "field" not in data or "value" not in data:
        counter["setting_unparsed"] += 1
        return
    counter["setting_events"] += 1
    value = data["value"]
    text = str(value)
    marker = isinstance(value, str) and text in ("set", "empty")
    plain = isinstance(value, (bool, int, float)) or text in ("true", "false") or bool(PLAIN_VALUE.match(text))
    if any(w in str(data["field"]).lower() for w in SECRET_WORDS):
        counter["secret_named"] += 1
        if not marker:
            counter["secret_leak"] += 1
    elif marker:
        counter["setting_marker"] += 1
    elif plain:
        counter["setting_plain"] += 1
    else:
        counter["setting_other"] += 1


def bracket(htimes, hblocks, t):
    """(lowest, highest) largest block of the health lines just before and just after t, or None when one side is more than MATCH_S away."""
    i = bisect.bisect_left(htimes, t)
    if i == 0 or i >= len(htimes):
        return None
    if t - htimes[i - 1] > MATCH_S * 1000 or htimes[i] - t > MATCH_S * 1000:
        return None
    a, b = hblocks[i - 1], hblocks[i]
    return min(a, b), max(a, b)


def pair_key(lo_hi):
    return f"{lo_hi[0] // BUCKET}-{lo_hi[1] // BUCKET}"


def collect(runs, timeline, scan_texts=None):
    """-> (builds {build_id: dict}, unattributed event count). scan_texts: {build_id: debug text} scanned as one more text file."""
    builds = collections.defaultdict(new_build)
    health, rests, gets, sessions, unattributed = [], [], [], [], 0
    prev_max = collections.Counter()      # how often a line occurred in the most generous earlier run: that many copies are already counted
    for run in runs:
        dec = run / "decoded"
        run_count = collections.Counter()
        for label, fname in TEXT_FILES:
            for line in read_lines(dec / fname):
                h = hash((label, line))
                run_count[h] += 1
                if run_count[h] <= prev_max[h]:   # the same line from an overlapping earlier pull; two equal lines inside ONE run both count
                    continue
                m = EVENT_RE.match(line) if label == "events" else TS_RE.match(line)
                if not m:
                    continue
                t = ms_of(m)
                bid = timeline.build_at(t)
                if bid is None:
                    unattributed += 1
                    continue
                pv = builds[bid]["privacy"]
                pv["scanned"][label] += 1
                for name, rx in PATTERNS.items():
                    n = len(rx.findall(line))
                    if n:
                        pv["hits"][name] += n
                if label != "events":
                    continue
                kind, rest = m.group(8), m.group(9)
                if kind == "setting":
                    count_setting(builds[bid]["never_collected"], rest)
                elif kind in NEVER_KINDS:
                    builds[bid]["never_collected"]["kind_" + kind] += 1
                if kind in LOC_KINDS and LOC_HINT.search(rest):
                    count_location(builds[bid]["location"], rest)
                    continue
                if kind not in ("health", "rest", "rest_gets", "session"):
                    continue
                try:
                    data = ast.literal_eval(rest)
                except (ValueError, SyntaxError):
                    continue
                if kind == "health":
                    health.append((t, bid, int(data.get("max_block", 0)), int(data.get("free_heap", 0)), int(data.get("min_free_heap", 0))))
                elif kind == "rest":
                    rests.append((t, bid, int(data["route"]), int(data["method"]), int(data["status"])))
                elif kind == "rest_gets":
                    gets.append((t, bid, [(int(r), int(c)) for r, c in data.get("counts", [])]))
                else:
                    sessions.append((t, bid, str(data.get("firmware", "")).split(" ")[0]))
        for h, n in run_count.items():
            if n > prev_max[h]:
                prev_max[h] = n
    for bid, text in (scan_texts or {}).items():
        pv = builds[bid]["privacy"]
        pv["scanned"]["debug_lines"] += text.count("\n") + (1 if text and not text.endswith("\n") else 0)
        for name, rx in PATTERNS.items():
            pv["hits"][name] += len(rx.findall(text))
    for t, bid, name in sessions:
        if name:
            builds[bid]["name"] = name
    health.sort()
    htimes, hblocks = [h[0] for h in health], [h[2] for h in health]
    for i, (t, bid, block, free, minfree) in enumerate(health):
        hb = builds[bid]["health"]
        hb["n"] += 1
        hb["min_block"] = block if hb["min_block"] is None else min(hb["min_block"], block)
        hb["max_block"] = block if hb["max_block"] is None else max(hb["max_block"], block)
        hb["min_free_heap"] = minfree if hb["min_free_heap"] is None else min(hb["min_free_heap"], minfree)
        hb["hist"][block // BUCKET] += 1
        span = min(((health[i + 1][0] - t) / 1000.0) if i + 1 < len(health) else 60.0, GAP_CAP_S)
        hb["day_bucket_s"][day_of(t)][block // BUCKET] += span
        if block < 8192:
            hb["below_8192_n"] += 1
            hb["below_8192_s"] += span
    for t, bid, route, method, status in rests:
        r = builds[bid]["rest"][route]
        r["status"][status] += 1
        if status == 503:
            r["c503"] += 1
            br = bracket(htimes, hblocks, t)
            if br:
                r["c503_pairs"][pair_key(br)] += 1
            else:
                r["c503_unbracketed"] += 1
    for t, bid, counts in gets:
        br = bracket(htimes, hblocks, t)
        for route, n in counts:
            r = builds[bid]["rest"][route]
            r["get200"] += n
            if br:
                r["get200_pairs"][pair_key(br)] += n
            else:
                r["get200_unbracketed"] += n
    for t, bid in zip(timeline.t, timeline.b):
        if not bid:
            continue
        b = builds[bid]
        b["records"] += 1
        b["first_ms"] = t if b["first_ms"] is None else min(b["first_ms"], t)
        b["last_ms"] = t if b["last_ms"] is None else max(b["last_ms"], t)
    return builds, unattributed


# ---------------------------------------------------------------- build names
def image_names(images_dir):
    """{build_id: '2.0.0-beta.558+23d7cb5'} from the firmware images under images_dir (the telemetry build id is the app_elf_sha256 of the image)."""
    if not images_dir:
        return {}
    sys.path.insert(0, str(REPO / "tools" / "remote-telemetry"))
    import esp_image  # noqa: E402
    out = {}
    for p in Path(images_dir).rglob("*.ino.bin"):
        m = re.search(r"(\d+\.\d+\.\d+-[\w.]+\+[0-9a-f]+)\.ino\.bin$", p.name)
        try:
            bid = esp_image.EspImage(str(p)).build_id
        except (OSError, ValueError):
            continue
        if bid and m:
            out[bid] = m.group(1)
    return out


def jsonable(x):
    if isinstance(x, collections.Counter) or isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in sorted(x.items(), key=lambda kv: str(kv[0]))}
    if isinstance(x, float):
        return round(x, 2)
    return x


def build_facts(unit, runs, repo=REPO, images_dir=None, scan_texts=None):
    records = load_records(runs)
    timeline = Timeline(records)
    builds, unattributed = collect(runs, timeline, scan_texts)
    img = image_names(images_dir)
    out_builds = {}
    for bid, b in sorted(builds.items(), key=lambda kv: (kv[1]["first_ms"] is None, kv[1]["first_ms"])):
        name = b["name"] or img.get(bid)
        githash = name.split("+")[1] if name and "+" in name else None
        names = route_names(repo, githash)
        by_route, index_names = {}, {}
        by_name = collections.defaultdict(lambda: collections.Counter())
        for route, r in sorted(b["rest"].items()):
            by_route[str(route)] = jsonable(r)
            nm = names[route] if names and route < len(names) else "unknown"
            index_names[str(route)] = nm
            by_name[nm]["get200"] += r["get200"]
            by_name[nm]["c503"] += r["c503"]
        out_builds[bid[:8]] = {
            "build_id": bid[:8], "name": name, "githash": githash, "route_table": "decoded" if names else "unknown",
            "records": b["records"], "first_ms": b["first_ms"], "last_ms": b["last_ms"],
            "hours": round(((b["last_ms"] or 0) - (b["first_ms"] or 0)) / 3.6e6, 2),
            "health": jsonable({**b["health"], "below_8192_h": round(b["health"]["below_8192_s"] / 3600.0, 2)}),
            "rest_by_route": by_route, "rest_by_name": jsonable(by_name), "route_index_names": index_names,
            "privacy": jsonable(b["privacy"]),
            "location": jsonable(b["location"]),
            "never_collected": jsonable(b["never_collected"]),
        }
    return {
        "schema_version": SCHEMA_VERSION,
        "unit": unit[:4],
        "params": {"bucket_bytes": BUCKET, "match_s": MATCH_S, "gap_cap_s": GAP_CAP_S},
        "runs": [r.name for r in runs],
        "records": len(records),
        "first_ms": timeline.t[0] if timeline.t else None,
        "last_ms": timeline.t[-1] if timeline.t else None,
        "unattributed_events": unattributed,
        "builds": out_builds,
    }


# ---------------------------------------------------------------- facts.md (a dump of the same numbers)
def flatten(obj, prefix=""):
    """{dotted key: scalar} of a nested dict (lists are not used in facts.json)."""
    out = {}
    for k, v in obj.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        elif isinstance(v, list):
            out[key] = json.dumps(v)
        else:
            out[key] = v
    return out


def render_md(facts):
    lines = [f"# Field-proof facts of unit {facts['unit']} (schema {facts['schema_version']})", "",
             "Every line is `key = value`, the same numbers as facts.json. It reports what was measured, never why.", ""]
    for k, v in flatten(facts).items():
        lines.append(f"{k} = {json.dumps(v)}")
    return "\n".join(lines) + "\n"


def parse_md(text):
    out = {}
    for line in text.splitlines():
        if " = " in line and not line.startswith("#"):
            k, v = line.split(" = ", 1)
            if " " not in k:                     # a key has no space: prose lines are skipped
                out[k] = json.loads(v)
    return out


def debug_texts(runs, images_dir):
    """{build_id: decoded debug text} for the records of all runs, decoded with each record's own image (needs images); {} without."""
    if not images_dir:
        return {}
    sys.path.insert(0, str(HERE))
    import dl_telemetry as dl  # noqa: E402
    imgs = [str(p) for p in Path(images_dir).rglob("*.ino.bin")]
    texts = collections.defaultdict(list)
    seen = set()
    for run in runs:
        recs = []
        with open(run / "raw" / "batches.jsonl", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                d = json.loads(line)
                if int(d["seq"]) not in seen:
                    seen.add(int(d["seq"]))
                    recs.append(d)
        by_build = collections.defaultdict(list)
        for d in recs:
            by_build[d.get("build_id") or ""].append(d)
        for bid, group in by_build.items():
            text, _why = dl.decode_debug(group, imgs, "UTC")
            if text:
                texts[bid].append(text)
    return {k: "".join(v) for k, v in texts.items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--unit", required=True, help="telemetry id (the folder name under remote-telemetry/)")
    ap.add_argument("--field-data", default=os.environ.get("OTGW_FIELD_DATA") or str(REPO.parent / "OTGW-field-data"))
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--images-dir", default=None, help="firmware images (*.ino.bin): names a build whose session event is outside the pulled windows")
    ap.add_argument("--scan-debug", action="store_true", help="also decode the debug text with those images and scan it (slow: minutes per unit)")
    ap.add_argument("--out", default=None, help="output folder (default <field-data>/remote-telemetry/_field-proof/<first 4 characters>)")
    a = ap.parse_args(argv)
    unit_dir = Path(a.field_data) / "remote-telemetry" / a.unit
    if not unit_dir.is_dir():
        print(f"no such unit folder: {unit_dir.name}", file=sys.stderr)
        return 2
    runs = run_folders(unit_dir)
    if not runs:
        print("no run folder with raw/batches.jsonl and decoded/ for this unit", file=sys.stderr)
        return 2
    facts = build_facts(a.unit, runs, Path(a.repo), a.images_dir, debug_texts(runs, a.images_dir) if a.scan_debug else None)
    out = Path(a.out) if a.out else Path(a.field_data) / "remote-telemetry" / "_field-proof" / a.unit[:4]
    out.mkdir(parents=True, exist_ok=True)
    (out / "facts.json").write_text(json.dumps(facts, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (out / "facts.md").write_text(render_md(facts), encoding="utf-8")
    print(f"unit {a.unit[:4]}: {len(runs)} runs, {facts['records']} records, {len(facts['builds'])} builds -> {out.name}/facts.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
