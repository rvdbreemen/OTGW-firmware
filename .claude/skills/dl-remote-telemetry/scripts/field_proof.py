#!/usr/bin/env python3
"""TASK-3387: the field-proof evaluator. Reads the facts.json files of scripts/field_facts.py and the proof specs, prints one verdict per
build and spec (PASS, FAIL, INSUFFICIENT, and REVIEW for words a human must read) and, only with --write, adds each line to the build
ledger as a 'field' row. Read-only and offline otherwise (git is used locally for the fixed-in check). It reports what was measured,
never why, and it never ticks an acceptance criterion.

  python -I field_proof.py --facts <facts.json | folder of <unit>/facts.json> ... [--specs proof-specs.json] [--repo DIR] [--now-ms N]
                           [--exclude-unit ABCD ...] [--write [--ledger-dir DIR]]

PILOT: the minimums that the coordinator plan did not give (30 GET 200 samples in the band, 7 days fallback, 1000 scanned lines, silence 2 h on the
build and 6 h gap) are pilot proposals, confirmed by the coordinator on 2026-12-11 as pilot defaults: tune after the first run. A verdict line says
which unit-days a value left out, so a threshold can be judged from the output.

Rules that hold for every spec (they are what makes a verdict worth reading):
  - PASS is never printed below the spec's minimum units, unit-hours, days and trigger samples; the verdict is then INSUFFICIENT and the
    bench acceptance criterion stands.
  - A counterexample is a FAIL whatever the minimums say: one is enough to refuse.
  - Only the first 4 characters of a unit id appear in a line.
"""
import argparse
import collections
import datetime as dt
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SPECS = HERE.parent / "proof-specs.json"
SCHEMA = 1
BUCKET = 1024


class SpecError(Exception):
    pass


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_facts(paths):
    files = []
    for p in map(Path, paths):
        files += sorted(p.glob("*/facts.json")) if p.is_dir() else [p]
    facts = []
    for f in files:
        d = load_json(f)
        if d.get("schema_version") != SCHEMA:
            raise SpecError(f"{f.name}: facts schema_version {d.get('schema_version')!r}, this evaluator reads {SCHEMA}")
        facts.append(d)
    return facts


def load_specs(path):
    d = load_json(path)
    if d.get("schema_version") != SCHEMA:
        raise SpecError(f"specs schema_version {d.get('schema_version')!r}, this evaluator reads {SCHEMA}")
    for s in d["specs"]:
        if s["kind"] not in KINDS:
            raise SpecError(f"{s['id']}: unknown kind {s['kind']!r}")
        if s["kind"] == "sat_status_heap_floor":
            lo, hi = s["band_bytes"]
            if lo % BUCKET or (hi + 1) % BUCKET:
                raise SpecError(f"{s['id']}: the band must start and end on a {BUCKET} B bucket edge (facts.json holds {BUCKET} B buckets)")
    return d["specs"]


class Group:
    """One build over all units: {unit: [facts build dicts]}."""

    def __init__(self, key, name):
        self.key, self.name, self.units = key, name, collections.defaultdict(list)

    @property
    def githash(self):
        for entries in self.units.values():
            for b in entries:
                if b.get("githash"):
                    return b["githash"]
        return None

    @property
    def first_ms(self):
        return min(b["first_ms"] for e in self.units.values() for b in e if b.get("first_ms") is not None)

    def total(self, getter):
        return sum(getter(b) for e in self.units.values() for b in e)


def group_builds(facts_list):
    groups = {}
    for f in facts_list:
        for b in f["builds"].values():
            key = b["name"] or f"unknown-{b['build_id']}"
            g = groups.setdefault(key, Group(key, b["name"]))
            g.units[f["unit"]].append(b)
    return sorted(groups.values(), key=lambda g: g.first_ms)


def contains_fix(repo, fixes, githash):
    """True / False / None (unknown): is every fix commit an ancestor of the build's commit (git merge-base --is-ancestor, local)?"""
    if not githash:
        return None
    for fix in fixes:
        try:
            r = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", fix, githash], capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None
        if r.returncode == 1:
            return False
        if r.returncode != 0:
            return None
    return True


def result(spec, group, verdict, text, evidence="", ledger=True):
    ac = f" AC{spec['ac']}" if "ac" in spec else ""
    task = spec.get("task") or spec["id"]
    return {"spec": spec["id"], "build": group.key, "verdict": verdict, "fact": f"{task}{ac} {verdict}: {text}", "evidence": evidence, "ledger": ledger}


def fallback_note(spec, group, now_ms):
    days = (now_ms - group.first_ms) / 86400000.0
    note = " The bench AC stands."
    if "fallback_days" in spec and days >= spec["fallback_days"]:
        note += f" Fallback reached: {days:.0f} days since the build first reported, limit {spec['fallback_days']}: the bench AC applies."
    return note


def debug_short(spec, dbg_units):
    """None, or why the debug text rule is not met. A PASS must never be weaker than its first word: the events rule asks for
    min_units units, so the debug text rule asks for the same number of units, not for 'some unit'."""
    if spec.get("need_debug_text") and len(dbg_units) < spec["min_units"]:
        return (f"debug text scanned for {len(dbg_units)} of {spec['min_units']} units needed "
                "(it needs the firmware image of the build; not scanned is not zero hits)")
    return None


def unit_list(group, units=None):
    return ",".join(sorted(units if units is not None else group.units)) or "none"


# ---------------------------------------------------------------- TASK-3277 AC2
def longest_run(days):
    best = run = 0
    prev = None
    for d in sorted(days):
        o = dt.date.fromisoformat(d).toordinal()
        run = run + 1 if prev is not None and o == prev + 1 else 1
        best, prev = max(best, run), o
    return best


RUN_TO = re.compile(r"_to-(\d{8}T\d{4})Z")
RUN_STAMP = re.compile(r"^(\d{4}-\d{2}-\d{2}_\d{4})(?:_|$)")


def pulled_until_ms(facts):
    """End of the newest pull window of a unit, from the names of its run folders: 'to-<UTC>' when the window was given, else the pull stamp
    (UTC) that every run folder starts with. None when no name has either. Silence can only be shown up to this moment."""
    ends = []
    for name in facts.get("runs", []):
        m = RUN_TO.search(name)
        fmt, text = ("%Y%m%dT%H%M", m.group(1)) if m else (None, None)
        if not m:
            m = RUN_STAMP.match(name)
            fmt, text = ("%Y-%m-%d_%H%M", m.group(1)) if m else (None, None)
        if m:
            ends.append(int(dt.datetime.strptime(text, fmt).replace(tzinfo=dt.timezone.utc).timestamp()) * 1000)
    return max(ends) if ends else None


def band_side(lo, hi, lo_b, hi_b):
    """'both' when the health lines before and after are both in the band, 'one' when exactly one is, else 'none' (lo and hi are the smaller and the larger bucket)."""
    n = (lo_b <= lo <= hi_b) + (lo_b <= hi <= hi_b)
    return ("none", "one", "both")[n]


def sat_counts(spec, group):
    """Per unit: GET 200 inside the band, 503 inside the band, 503 outside, 503 unbracketed, days of band time. Only the route named in the spec."""
    lo_b, hi_b = spec["band_bytes"][0] // BUCKET, spec["band_bytes"][1] // BUCKET
    per = {}
    for u, entries in group.units.items():
        c = collections.Counter()
        day_s = collections.Counter()
        for b in entries:
            for idx, nm in b.get("route_index_names", {}).items():
                if nm != spec["route_name"]:
                    continue
                r = b["rest_by_route"].get(idx, {})
                for key, n in r.get("get200_pairs", {}).items():
                    lo, hi = map(int, key.split("-"))
                    c["get_in_band" if lo >= lo_b and hi <= hi_b else "get_out"] += n
                for key, n in r.get("c503_pairs", {}).items():
                    lo, hi = map(int, key.split("-"))
                    c[{"both": "503_in_band", "one": "503_one_side", "none": "503_out"}[band_side(lo, hi, lo_b, hi_b)]] += n
                c["503_unbracketed"] += r.get("c503_unbracketed", 0)
            for day, buckets in b["health"].get("day_bucket_s", {}).items():
                day_s[day] += sum(s for k, s in buckets.items() if lo_b <= int(k) <= hi_b)
        good = [d for d, s in day_s.items() if s >= spec["min_unit_hours_per_day"] * 3600]
        c["best_run_days"] = longest_run(good)
        c["short_days"] = sorted((d, s / 3600.0) for d, s in day_s.items() if 0 < s < spec["min_unit_hours_per_day"] * 3600)
        c["band_hours"] = sum(day_s.values()) / 3600.0
        per[u] = c
    return per


def eval_sat_status(spec, group, repo, now_ms):
    units = unit_list(group)
    fix = contains_fix(repo, spec["fixed_in"], group.githash)
    if fix is None:
        return [result(spec, group, "INSUFFICIENT", "the githash of the build is unknown or not in the repository, so the fixed-in check cannot run."
                       + fallback_note(spec, group, now_ms), f"units {units}")]
    per = sat_counts(spec, group)
    in503 = sum(c["503_in_band"] for c in per.values())
    one503 = sum(c["503_one_side"] for c in per.values())
    if not fix:
        return [result(spec, group, "SKIP", f"this build does not contain the fix {','.join(spec['fixed_in'])}, so the criterion is not about it. Baseline on route "
                       f"'{spec['route_name']}': {in503} x 503 with the block inside the band on both sides, {one503} x 503 with the block inside the band on one side only, "
                       f"{sum(c['503_out'] for c in per.values())} outside, "
                       f"{sum(c['503_unbracketed'] for c in per.values())} unbracketed, {sum(c['get_in_band'] for c in per.values())} GET 200 inside the band.",
                       f"units {units}", ledger=False)]
    if not any(b.get("route_table") == "decoded" for e in group.units.values() for b in e):
        return [result(spec, group, "INSUFFICIENT", f"the route names of this build are not decoded, so route '{spec['route_name']}' cannot be told from the others."
                       + fallback_note(spec, group, now_ms), f"units {units}")]
    qualifying = sorted(u for u, c in per.items() if c["best_run_days"] >= spec["consecutive_days"])
    samples = sum(per[u]["get_in_band"] for u in qualifying)
    skipped = [f"{u} {d[5:]} {h:.1f} h" for u, c in sorted(per.items()) for d, h in c["short_days"]]
    left_out = ("unit-days left out by the " + str(spec["min_unit_hours_per_day"]) + " h rule: " + (", ".join(skipped[:8]) + (f" and {len(skipped) - 8} more" if len(skipped) > 8 else "") if skipped else "none")
                + f"; GET 200 in the band on all units {sum(c['get_in_band'] for c in per.values())}, on the qualifying units {samples}.")
    runs = ", ".join(u + " " + str(c["best_run_days"]) for u, c in sorted(per.items()))
    measured = (f"route '{spec['route_name']}' (route level, all of {spec['route_name']}/*): {in503} x 503 with the block inside the band on both sides; "
                f"{samples} GET 200 inside the band on the qualifying units (min {spec['min_get200_samples_in_band']}); "
                f"{len(qualifying)} of {spec['min_units']} units with {spec['consecutive_days']} consecutive days of >= {spec['min_unit_hours_per_day']} h in the band "
                f"(longest run per unit: {runs}); "
                f"{sum(c['band_hours'] for c in per.values()):.0f} unit-hours in the band; " + left_out + " "
                f"{one503} x 503 with the block inside the band on one side only; "
                f"{sum(c['503_out'] for c in per.values())} x 503 outside the band, {sum(c['503_unbracketed'] for c in per.values())} unbracketed.")
    ev = f"units {units}; band {spec['band_bytes'][0]}-{spec['band_bytes'][1]} B; 90 s match"
    if in503:
        return [result(spec, group, "FAIL", measured + " A counterexample to look at; the cause is not in the event.", ev)]
    if one503:
        return [result(spec, group, "REVIEW", measured + " The block was inside the band on only one side of each of these 503 (it moved within the 90 s window), "
                       "so they are neither counted as counterexamples nor passed over: a human looks at them. No PASS while they exist.", ev)]
    short = []
    if len(qualifying) < spec["min_units"]:
        short.append("units or band days")
    if samples < spec["min_get200_samples_in_band"]:
        short.append("GET 200 samples in the band")
    if short:
        return [result(spec, group, "INSUFFICIENT", measured + " Short on: " + ", ".join(short) + "." + fallback_note(spec, group, now_ms), ev)]
    return [result(spec, group, "PASS", measured + " Route-level, so an upper bound for sat/status.", ev)]


# ---------------------------------------------------------------- TASK-3010 AC5
def eval_privacy(spec, group, repo, now_ms):
    scanned, hits = collections.Counter(), collections.Counter()
    for entries in group.units.values():
        for b in entries:
            scanned.update(b["privacy"]["scanned"])
            hits.update(b["privacy"]["hits"])
    lines = sum(scanned.values())
    debug = scanned.get("debug_lines", 0)
    hard = {p: hits[p] for p in spec["hard_patterns"] if hits.get(p)}
    words = {p: hits[p] for p in spec["word_patterns"] if hits.get(p)}
    units = unit_list(group)
    dbg_units = sorted(u for u, entries in group.units.items() if sum(b["privacy"]["scanned"].get("debug_lines", 0) for b in entries))
    dbg_note = f"debug text scanned for {len(dbg_units)} of {len(group.units)} units ({','.join(dbg_units) or 'none'})"
    ev = f"units {units}; {lines} lines scanned, {debug} of them debug text; debug text units {','.join(dbg_units) or 'none'}; counts only"
    out = []
    if hard:
        out.append(result(spec, group, "FAIL", f"hard pattern hits {dict(sorted(hard.items()))} in {lines} scanned lines; the matched text is not kept.", ev))
    else:
        short = []
        if len(group.units) < spec["min_units"]:
            short.append(f"units {len(group.units)} of {spec['min_units']}")
        if lines < spec["min_scanned_lines"]:
            short.append(f"lines {lines} of {spec['min_scanned_lines']}")
        dbg_short = debug_short(spec, dbg_units)
        if dbg_short:
            short.append(dbg_short)
        scope = " Scope: the download only; " + "; ".join(spec["not_covered"]) + " is not checked."
        if short:
            out.append(result(spec, group, "INSUFFICIENT", "0 hard pattern hits, but " + "; ".join(short) + "." + fallback_note(spec, group, now_ms), ev))
        else:
            out.append(result(spec, group, "PASS", f"0 hits of {', '.join(spec['hard_patterns'])} in {lines} scanned lines ({debug} debug lines; {dbg_note})." + scope, ev))
    if words:
        out.append(result(spec, group, "REVIEW", f"word hits {dict(sorted(words.items()))} (counts only); a human reads them, the words are not values.", ev))
    return out


# ---------------------------------------------------------------- TASK-3010 AC4
def eval_location(spec, group, repo, now_ms):
    values = finer = other = 0
    missing = []
    for unit, entries in group.units.items():
        for b in entries:
            loc = b.get("location")
            if loc is None:
                missing.append(unit)
                continue
            values += loc.get("values", 0)
            finer += loc.get("finer", 0)
            other += loc.get("not_numeric", 0)
    ev = f"units {unit_list(group)}; {values} location values read, {finer} finer than 0.1 degree, {other} not numeric; counts only"
    if finer:
        return [result(spec, group, "FAIL", f"{finer} of {values} location values carry more than one decimal digit (finer than 0.1 degree); the values are not kept.", ev)]
    short = []
    if missing:
        short.append(f"facts.json of unit(s) {','.join(sorted(set(missing)))} has no location counts (regenerate it)")
    if len(group.units) - len(set(missing)) < spec["min_units"]:
        short.append(f"units {len(group.units) - len(set(missing))} of {spec['min_units']}")
    if values < spec["min_location_values"]:
        short.append(f"location values {values} of {spec['min_location_values']}")
    if short:
        return [result(spec, group, "INSUFFICIENT", f"0 location values finer than 0.1 degree, but " + "; ".join(short) + "." + fallback_note(spec, group, now_ms), ev)]
    scope = " Scope: events only (" + ", ".join(spec["event_kinds"]) + "); " + "; ".join(spec["not_covered"]) + " is not checked."
    return [result(spec, group, "PASS", f"all {values} location values are an exact multiple of 0.1 degree, {other} not numeric." + scope, ev)]


# ---------------------------------------------------------------- TASK-3138 AC3
def eval_never_collected(spec, group, repo, now_ms):
    scanned, hits, nc = collections.Counter(), collections.Counter(), collections.Counter()
    loc_values = loc_finer = 0
    missing = set()
    for unit_id, entries in group.units.items():
        for b in entries:
            scanned.update(b["privacy"]["scanned"])
            hits.update(b["privacy"]["hits"])
            counts, loc = b.get("never_collected"), b.get("location")
            if counts is None or loc is None:
                missing.add(unit_id)
                continue
            nc.update(counts)
            loc_values += loc.get("values", 0)
            loc_finer += loc.get("finer", 0)
    events, debug, lines = scanned.get("events", 0), scanned.get("debug_lines", 0), sum(scanned.values())
    settings, other = nc.get("setting_events", 0), nc.get("setting_other", 0)
    secret_n, secret_leak = nc.get("secret_named", 0), nc.get("secret_leak", 0)
    never = sum(nc.get("kind_" + k, 0) for k in spec["never_kinds"])
    kinds = ", ".join(spec["never_kinds"])
    hard = {p: hits[p] for p in spec["hard_patterns"] if hits.get(p)}
    words = {p: hits[p] for p in spec["word_patterns"] if hits.get(p)}
    dbg_units = sorted(u for u, entries in group.units.items() if sum(b["privacy"]["scanned"].get("debug_lines", 0) for b in entries))
    dbg_note = f"debug text scanned for {len(dbg_units)} of {len(group.units)} units ({','.join(dbg_units) or 'none'})"
    ev = (f"units {unit_list(group)}; {lines} lines scanned ({events} events, {debug} debug lines); {settings} setting values, {loc_values} location values; "
          f"debug text units {','.join(dbg_units) or 'none'}; counts only")
    findings = []
    if hard:
        findings.append("hard pattern hits " + ", ".join(f"{p} {n}" for p, n in sorted(hard.items())))
    if other:
        findings.append(f"{other} of {settings} setting values are free text")
    if secret_leak:
        findings.append(f"{secret_leak} of {secret_n} secret-named setting values are not set or empty")
    if never:
        findings.append(f"{never} events of the never-written kinds ({kinds})")
    if loc_finer:
        findings.append(f"{loc_finer} of {loc_values} location values finer than 0.1 degree")
    out = []
    if findings:
        out.append(result(spec, group, "FAIL", "; ".join(findings) + "; the matched text is not kept.", ev))
    else:
        short = []
        usable = len(group.units) - len(missing)
        if missing:
            short.append(f"facts.json of unit(s) {','.join(sorted(missing))} has no never-collected or location counts (regenerate it)")
        if usable < spec["min_units"]:
            short.append(f"units {usable} of {spec['min_units']}")
        if events < spec["min_events"]:
            short.append(f"events {events} of {spec['min_events']}")
        if settings < spec["min_setting_events"]:
            short.append(f"setting values {settings} of {spec['min_setting_events']}")
        dbg_short = debug_short(spec, dbg_units)
        if dbg_short:
            short.append(dbg_short)
        if short:
            out.append(result(spec, group, "INSUFFICIENT", "no finding, but " + "; ".join(short) + "." + fallback_note(spec, group, now_ms), ev))
        else:
            out.append(result(spec, group, "PASS",
                              f"no finding in the checkable rows of the never-collected list: ip 0, mac 0, host name (.local and similar) 0, e-mail 0 in {lines} scanned lines "
                              f"({debug} debug lines; {dbg_note}); 0 of {settings} setting values are free text; 0 of {secret_n} secret-named setting values carry more than set or empty; "
                              f"0 of {loc_values} location values finer than 0.1 degree; 0 of the never-written events ({kinds}) in {events} events. "
                              f"Scope: the download only. Not checked here: " + "; ".join(spec["not_covered"]) + ".", ev))
    unread = nc.get("setting_unparsed", 0)
    if words or unread:
        parts = []
        if words:
            parts.append(f"word hits {dict(sorted(words.items()))} (counts only, the words are not values)")
        if unread:
            parts.append(f"{unread} setting lines could not be read")
        out.append(result(spec, group, "REVIEW", "; ".join(parts) + "; a human reads them.", ev))
    return out


# ---------------------------------------------------------------- BUILD-SILENT
def eval_silent(spec, group, facts_by_unit, now_ms):
    out = []
    for unit, entries in sorted(group.units.items()):
        f = facts_by_unit[unit]
        builds = sorted(f["builds"].values(), key=lambda b: b["first_ms"])
        mine = {b["build_id"] for b in entries}
        last = builds[-1]
        if len(builds) < 2 or last["build_id"] not in mine:
            continue
        on_build_h = (last["last_ms"] - last["first_ms"]) / 3.6e6
        until = pulled_until_ms(f)
        ref = until if until is not None else now_ms
        how = ("up to the end of its newest pull window" if until is not None
               else "no pull window in the run names, so the newest data of any unit is the reference")
        silent_h = (ref - f["last_ms"]) / 3.6e6
        if on_build_h <= spec["silence_window_h"] and silent_h > spec["silence_gap_h"]:
            out.append(result(spec, group, "FAIL", f"unit {unit} changed to this build, sent records for {on_build_h:.1f} h and none for the {silent_h:.1f} h since "
                              f"({how}). Measured only: the reason is not in the data.", f"unit {unit}"))
    return out


KINDS = {"sat_status_heap_floor": eval_sat_status, "privacy_scan": eval_privacy, "location_rounding": eval_location, "never_collected": eval_never_collected, "silent_after_change": eval_silent}


def evaluate(facts_list, specs, repo=REPO, now_ms=None, exclude=()):
    """Verdicts for every build over all units except `exclude` (4-character ids; bench units are not field units)."""
    facts_list = [f for f in facts_list if f["unit"] not in set(exclude)]
    if not facts_list:
        return []
    now_ms = now_ms or max(f["last_ms"] for f in facts_list if f.get("last_ms"))
    by_unit = {f["unit"]: f for f in facts_list}
    results = []
    for group in group_builds(facts_list):
        for spec in specs:
            if spec["kind"] == "silent_after_change":
                results += eval_silent(spec, group, by_unit, now_ms)
            else:
                results += KINDS[spec["kind"]](spec, group, repo, now_ms)
    return results


# ---------------------------------------------------------------- ledger
def load_buildledger():
    spec = importlib.util.spec_from_file_location("buildledger", REPO / "scripts" / "buildledger.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LEDGER_PREFIX = "PILOT evaluator output (TASK-3387), spec values are proposals, no human check: "


def write_ledger(results, ledger_dir=None):
    """Adds each ledger line once. Never creates a ledger. -> [(build, status)]; status is 'written', 'already there' or 'no ledger'."""
    bl = load_buildledger()
    out = []
    for r in results:
        if not r["ledger"]:
            continue
        names = [r["build"]] + ([r["build"].split("+")[0]] if "+" in r["build"] else [])
        status = "no ledger"
        for name in names:
            path = bl.ledger_path(name, ledger_dir)
            if not path.exists():
                continue
            fact = LEDGER_PREFIX + r["fact"]
            if any(row["type"] == "field" and row["fact"] == bl.clean(fact) for row in bl.read_rows(path)):
                status = "already there"
            else:
                bl.add(name, "field-proof", "field", fact, r["evidence"], ledger_dir)
                status = "written"
            break
        out.append((r["build"], r["spec"], status))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--facts", nargs="+", required=True)
    ap.add_argument("--specs", default=str(SPECS))
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--now-ms", type=int, default=None, help="reference time; default the newest record of any unit")
    ap.add_argument("--exclude-unit", action="append", default=[], metavar="ABCD", help="4-character id of a unit that is not a field unit (a bench unit); repeatable")
    ap.add_argument("--spec-id", action="append", default=[], metavar="ID", help="run (and write) only this spec, for example TASK-3010-AC4; repeatable")
    ap.add_argument("--write", action="store_true", help="add the lines to the build ledgers (default: print only)")
    ap.add_argument("--ledger-dir", default=None)
    a = ap.parse_args(argv)
    try:
        facts, specs = load_facts(a.facts), load_specs(a.specs)
    except (SpecError, OSError, KeyError, ValueError) as err:
        print(f"refused: {err}", file=sys.stderr)
        return 2
    if not facts:
        print("refused: no facts.json found", file=sys.stderr)
        return 2
    if a.spec_id:
        unknown = sorted(set(a.spec_id) - {sp["id"] for sp in specs})
        if unknown:
            print(f"refused: unknown spec id {', '.join(unknown)}", file=sys.stderr)
            return 2
        specs = [sp for sp in specs if sp["id"] in a.spec_id]
    results = evaluate(facts, specs, Path(a.repo), a.now_ms, a.exclude_unit)
    if a.exclude_unit:
        print("excluded units: " + ", ".join(a.exclude_unit))
    for r in results:
        print(f"{r['verdict']:<12} | {r['build']} | {r['fact']}" + ("" if r["ledger"] else "  [stdout only]"))
    if not results:
        print("no verdict lines")
    if a.write:
        for build, spec, status in write_ledger(results, a.ledger_dir):
            print(f"ledger {status}: {build} {spec}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
