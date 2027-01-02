#!/usr/bin/env python3
"""TASK-4047: per-sensor temperature statistics from one decoded remote telemetry bundle.

Reads decoded/frames.csv and decoded/sat_ticks.log of a bundle made by dl_telemetry.py and writes
decoded/sensor_stats.json and decoded/sensor_stats.md next to them. Per temperature series it gives the
quantisation step, the noise, the spikes, the jumps, the chatter between adjacent codes and the update interval, plus
what the room filter does and how far two sources of the same quantity lie apart.

    python -I sensor_stats.py <bundle folder>                 # writes the two files, refuses when they exist
    python -I sensor_stats.py <bundle folder> --force         # writes them again
    python -I sensor_stats.py --aggregate <bundle> <bundle>   # table over bundles on stdout, units named A, B, C

No network request is made and nothing is written outside <bundle>/decoded. The figures of one unit are pseudonymous
consent data: they stay in OTGW-field-data. Only the --aggregate table, which names no unit, may go into a task note.

Standard library only (no numpy): every estimator is a few lines, and the skill runs with `python -I`.
"""
import argparse, collections, csv, datetime as dt, json, math, os, re, statistics, sys

VERSION = 2
MIN_SAMPLES = 50          # fewer samples: "not enough data", never a number
SPIKE_K = 5.0             # a spike is further than SPIKE_K sigma (and 2.5 steps) from the median of 5 samples
GAP_FACTOR = 3.0          # a pause longer than this many median sample intervals splits the series
CHATTER_WINDOW = 10       # A -> B -> A counts as chatter when B lasts at most this many median sample intervals
SETTLE_TICKS = 10         # ticks after a jump of raw that are left out of the filter comparison (5 min, 6.7 tau)
NOT_ENOUGH = "not enough data"
NOT_MEASURABLE = "not measurable"

# A jump is a change between two samples that the quantity itself cannot make in that time: the value moved and
# stayed. 0.5 C is five times the SAT deadband (SAT_PID_DEADBAND, 0.1 C). Flow and return have no limit: a burner
# start moves them by 10 C between two samples.
JUMP_C = {"ot24_room": 0.5, "tick_raw": 0.5, "tick_room": 0.5, "ot27_outside": 1.0}

# MsgID -> (series name, frame source letter, frame kind). T = thermostat, B = boiler; the value is the f8.8 word.
FRAME_SERIES = {
    24: ("ot24_room", "T", "WRITE-DATA"),
    25: ("ot25_flow", "B", "READ-ACK"),
    27: ("ot27_outside", "B", "READ-ACK"),
    28: ("ot28_return", "B", "READ-ACK"),
}
SERIES_ORDER = ["ot24_room", "tick_raw", "tick_room", "ot25_flow", "ot28_return", "ot27_outside"]
SERIES_TEXT = {
    "ot24_room": "Room, thermostat (MsgID 24)",
    "tick_raw": "Room SAT reads, unfiltered (SATTICK raw=)",
    "tick_room": "Room SAT regulates on, filtered (SATTICK room=)",
    "ot25_flow": "Flow, boiler (MsgID 25)",
    "ot28_return": "Return, boiler (MsgID 28)",
    "ot27_outside": "Outside, boiler (MsgID 27)",
}


def methods(k=SPIKE_K):
    """The method of every figure, with the settings of this run filled in."""
    return {
        "window": "first and last sample that entered the figure, UTC; covered_h leaves out every pause longer than %g "
                  "median sample intervals. Samples with the time of the sample before them are dropped" % GAP_FACTOR,
        "step_c": "smallest non-zero difference between two consecutive samples; step_mode_c is the most frequent one; "
                  "grid_c is the step the noise is measured in: the mean of the smallest differences that make up at "
                  "least 5 % of the non-zero ones (a 0.1 C sensor arrives as 25 or 26 units of 1/256 C)",
        "noise_c": "1.4826 x median(|d - median(d)|) / sqrt(2), d = difference of two consecutive samples inside one "
                   "stretch without a pause; the median is interpolated inside its bin of one grid step. It holds the "
                   "quantisation of the source and any real movement of about a step per sample. When at least half of "
                   "the differences equal the median difference the figure is '%s': the sensor is quieter than its "
                   "step, or the source updates slower than it is sampled, and the repeats cannot tell which"
                   % NOT_MEASURABLE,
        "change_c": "change_p95_c, change_p99_c and change_max_c: 95th and 99th percentile and maximum of |d|, what the "
                    "consumer sees from one sample to the next, real movement included. No root mean square is given: a "
                    "few jumps carry nearly all of it",
        "spikes": "samples further than max(%g x sigma, 2.5 x grid) from the median of the 5 samples centred on them; "
                  "sigma = noise_c, or when that is not measurable 1.4826 x median(|d| of the non-zero d) / sqrt(2). The "
                  "first and last two samples of a stretch have no centred window: there a sample that goes over the "
                  "jump limit and comes back in the next sample is counted as a spike, nothing else is judged" % k,
        "jumps": "differences over jump_limit_c (room 0.5 C, outside 1.0 C; none for flow and return) that are not part "
                 "of a spike: the value moved and stayed, which the quantity cannot do in one sample interval",
        "reversals_per_h": "value changes A -> B -> A over at most 1.5 x step_mode where B lasts at most %d median sample "
                           "intervals, per covered hour" % CHATTER_WINDOW,
        "interval_s": "median and maximum time between two samples (the maximum includes pauses); "
                      "change_interval_median_s is the median time between two changes of the value",
        "filter": "over pairs of consecutive ticks that lie more than %d ticks after a pause or a change of raw of more "
                  "than 0.5 C: the root mean square of the tick-to-tick change of raw and of room, and their ratio "
                  "(reduction). The firmware filter is y += dt/(45 s + dt) x (x - y). On 30 s ticks the ratio is 3.2 for "
                  "noise that differs per tick (its amplitude is halved), 2.0 for a change that stays and 1 for a steady "
                  "drift, so a ratio near 2 or lower says raw mostly moves for real. room= is printed at 0.01 C: that "
                  "rounding lowers the ratio when raw changes less than about 0.02 C per tick. raw_minus_room_rms_c is "
                  "over all ticks and holds the lag of the filter on a moving room" % SETTLE_TICKS,
        "overlap": "per tick the latest sample of the other source, at most max_age_s old: mean, standard deviation and "
                   "5th/95th percentile of tick value - other source, and equal_share, the share of pairs within "
                   "equal_within_c (0.006 C for raw=, printed with two decimals; 0.051 C for out=, printed with one)",
    }


class Refuse(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------------
# Reading. A series is a list of (t_ms, code) with code an integer in units of `scale` C, so differences are exact.

def _iso_ms(text):
    return int(round(dt.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() * 1000))


def read_frames(path):
    """{series name: [(t_ms, code)]} in 1/256 C from frames.csv; an absent file gives empty series."""
    out = {name: [] for name, _, _ in FRAME_SERIES.values()}
    if not os.path.isfile(path):
        return out
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:     # only ASCII columns are read
        for row in csv.DictReader(fh):
            try:
                spec = FRAME_SERIES.get(int(row["id"]))
                if not spec or row["src"] != spec[1] or row["kind"] != spec[2]:
                    continue
                word = int(row["raw"], 16) & 0xFFFF
                out[spec[0]].append((int(row["t_ms"]), word - 0x10000 if word & 0x8000 else word))
            except (KeyError, TypeError, ValueError):
                continue
    for s in out.values():
        s.sort()
    return out


_KV = re.compile(r"(\w+)=(\S+)")


def read_ticks(path):
    """Ticks with a usable room temperature (rv=1, not a hot-water tick): dicts with t_ms, room, raw, out, osrc."""
    ticks, seen = [], set()
    if not os.path.isfile(path):
        return ticks
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            head, _, rest = line.partition(" SATTICK ")
            if not rest:
                continue
            kv = dict(_KV.findall(rest))
            if kv.get("rv") != "1" or "room" not in kv or "raw" not in kv:
                continue
            try:
                tick = {"t_ms": _iso_ms(head.strip()), "room": float(kv["room"]), "raw": float(kv["raw"])}
                out = float(kv["out"]) if "out" in kv else None
            except ValueError:
                continue
            if not (math.isfinite(tick["room"]) and math.isfinite(tick["raw"])) or tick["t_ms"] in seen:
                continue
            seen.add(tick["t_ms"])
            if out is not None and math.isfinite(out):
                tick["out"] = out
                tick["osrc"] = kv.get("osrc", "?")
            ticks.append(tick)
    ticks.sort(key=lambda t: t["t_ms"])
    return ticks


def tick_series(ticks, key):
    return [(t["t_ms"], int(round(t[key] * 100))) for t in ticks]


# ---------------------------------------------------------------------------------------------------------------
# Estimators

def _interp_median_abs(devs):
    """Median of non-negative integer deviations, interpolated inside its bin: j stands for [j-0.5, j+0.5), 0 for
    [0, 0.5). Returns (median, True when the median lies in the 0 bin)."""
    counts = collections.Counter(devs)
    half = len(devs) / 2.0
    below = 0
    for j in sorted(counts):
        n = counts[j]
        if below + n >= half:
            lo, width = (0.0, 0.5) if j == 0 else (j - 0.5, 1.0)
            return lo + width * (half - below) / n, j == 0
        below += n
    return 0.0, True


def find_grid(nonzero):
    """The step of the source in codes, from the sorted non-zero |d|: the mean of the lowest cluster [c, 1.5 c] that
    holds at least 5 % of them. A stray small difference does not set the grid; a noisy fine sensor gets a coarser
    grid, which costs no accuracy because the bins stay small against its noise."""
    i, need = 0, 0.05 * len(nonzero)
    while i < len(nonzero):
        c = nonzero[i]
        j = i
        while j < len(nonzero) and nonzero[j] <= 1.5 * c:
            j += 1
        if j - i >= need:
            return sum(nonzero[i:j]) / float(j - i)
        i = j
    return float(nonzero[0])


def estimate_noise(segments, grid=1.0):
    """Noise in codes from stretches of consecutive codes: robust sigma of the first differences / sqrt(2), with the
    median interpolated in bins of one grid step. Returns (sigma, True when it is not measurable).
    Replaceable in the host test, which proves a plain standard deviation fails."""
    d = [b - a for seg in segments for a, b in zip(seg, seg[1:])]
    if not d:
        return 0.0, True
    mid = statistics.median_low(d)
    med, in_zero_bin = _interp_median_abs([int(round(abs(x - mid) / grid)) for x in d])
    return 1.4826 * med * grid / math.sqrt(2.0), in_zero_bin


def _segments(samples, gap_ms):
    segs, cur = [], [samples[0]]
    for prev, s in zip(samples, samples[1:]):
        if s[0] - prev[0] > gap_ms:
            segs.append(cur)
            cur = []
        cur.append(s)
    segs.append(cur)
    return segs


def _spike_indexes(codes, limit, jump_codes=None):
    """Samples further than `limit` from the median of the 5 samples centred on them. The first and last two samples of a
    stretch have no centred window: there only a sample that goes over the jump limit and comes back is a spike."""
    n = len(codes)
    hits = set()
    for i in range(2, n - 2):
        if abs(codes[i] - statistics.median(codes[i - 2:i + 3])) > limit:
            hits.add(i)
    if jump_codes is not None:
        for i in (1, n - 2):
            if 0 < i < n - 1 and i not in hits:
                a, b = codes[i] - codes[i - 1], codes[i + 1] - codes[i]
                if abs(a) > jump_codes and abs(b) > jump_codes and (a > 0) != (b > 0):
                    hits.add(i)
    return hits


def _utc(ms):
    return dt.datetime.fromtimestamp(ms / 1000.0, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _r(x, digits=4):
    return None if x is None else round(x, digits)


def _pct(sorted_values, share):
    return sorted_values[int(share * (len(sorted_values) - 1))]


def series_stats(samples, scale, min_samples=MIN_SAMPLES, k=SPIKE_K, jump_c=None):
    """Statistics of one series; `scale` is the size of one code in C, `jump_c` the jump limit in C or None."""
    min_samples = max(min_samples, 3)
    total = len(samples)
    samples = [s for i, s in enumerate(samples) if i == 0 or s[0] != samples[i - 1][0]]
    n = len(samples)
    if n < min_samples:
        return {"status": NOT_ENOUGH, "n": n, "needed": min_samples}
    dts = [b[0] - a[0] for a, b in zip(samples, samples[1:])]
    dt_med = statistics.median(dts)
    segs = _segments(samples, GAP_FACTOR * dt_med)
    code_segs = [[c for _, c in seg] for seg in segs]
    diffs = [b - a for seg in code_segs for a, b in zip(seg, seg[1:])]
    covered_ms = sum(seg[-1][0] - seg[0][0] for seg in segs)
    res = {
        "status": "ok", "n": n, "same_time_dropped": total - n,
        "window": {"from": _utc(samples[0][0]), "to": _utc(samples[-1][0])},
        "covered_h": _r(covered_ms / 3.6e6, 2), "stretches": len(segs),
        "interval_median_s": _r(dt_med / 1000.0, 1), "interval_max_s": _r(max(dts) / 1000.0, 1),
        "min_c": _r(min(c for _, c in samples) * scale, 2), "max_c": _r(max(c for _, c in samples) * scale, 2),
    }
    if len(diffs) < min_samples - 1:
        res.update(status=NOT_ENOUGH, needed=min_samples,
                   note="too few consecutive samples without a pause (%d differences)" % len(diffs))
        return res
    nonzero = sorted(abs(d) for d in diffs if d)
    absd = sorted(abs(d) for d in diffs)
    res.update(zero_diff_share=_r(1.0 - len(nonzero) / len(diffs), 3), change_p95_c=_r(_pct(absd, 0.95) * scale),
               change_p99_c=_r(_pct(absd, 0.99) * scale), change_max_c=_r(absd[-1] * scale), jump_limit_c=jump_c)
    if not nonzero:
        res.update(step_c=None, step_mode_c=None, grid_c=None, noise_c=None, spikes=0,
                   jumps=None if jump_c is None else 0, reversals_per_h=0.0, change_interval_median_s=None,
                   noise_note="%s: the value never changed in this window" % NOT_MEASURABLE)
        return res
    step_mode = min(collections.Counter(nonzero).most_common(), key=lambda kv: (-kv[1], kv[0]))[0]
    grid = find_grid(nonzero)
    res.update(step_c=_r(nonzero[0] * scale), step_mode_c=_r(step_mode * scale), grid_c=_r(grid * scale))

    sigma, unmeasurable = estimate_noise(code_segs, grid)
    if unmeasurable:
        res["noise_c"] = None
        res["noise_note"] = ("%s: at least half of the differences equal the median difference (%.0f %% are 0). The "
                             "sensor is quieter than its step or the source updates slower than it is sampled"
                             % (NOT_MEASURABLE, 100.0 * res["zero_diff_share"]))
        sigma = 1.4826 * statistics.median(nonzero) / math.sqrt(2.0)       # for the spike limit only
    else:
        res["noise_c"] = _r(sigma * scale)
    limit = max(k * sigma, 2.5 * grid)
    res["spike_limit_c"] = _r(limit * scale)

    spikes, jumps, changes, reversals = 0, 0, [], 0
    jump_codes = None if jump_c is None else jump_c / scale
    for seg, codes in zip(segs, code_segs):
        hits = _spike_indexes(codes, limit, jump_codes)
        spikes += len(hits)
        if jump_codes is not None:
            jumps += sum(1 for i, (a, b) in enumerate(zip(codes, codes[1:]))
                         if abs(b - a) > jump_codes and i not in hits and i + 1 not in hits)
        ch = [(seg[i][0], codes[i - 1], codes[i]) for i in range(1, len(codes)) if codes[i] != codes[i - 1]]
        changes += [b[0] - a[0] for a, b in zip(ch, ch[1:])]
        for a, b in zip(ch, ch[1:]):
            if b[2] == a[1] and abs(a[2] - a[1]) <= 1.5 * step_mode and b[0] - a[0] <= CHATTER_WINDOW * dt_med:
                reversals += 1
    res["spikes"] = spikes
    res["jumps"] = None if jump_codes is None else jumps
    res["reversals_per_h"] = _r(reversals / (covered_ms / 3.6e6), 2) if covered_ms else None
    res["change_interval_median_s"] = _r(statistics.median(changes) / 1000.0, 1) if changes else None
    return res


def filter_stats(ticks, min_samples=MIN_SAMPLES, jump_c=JUMP_C["tick_raw"], settle=SETTLE_TICKS):
    """What the room filter does: the tick-to-tick change of raw against that of room, over quiet ticks only."""
    min_samples = max(min_samples, 3)
    n = len(ticks)
    if n < min_samples:
        return {"status": NOT_ENOUGH, "n": n, "needed": min_samples}
    dt_med = statistics.median(b["t_ms"] - a["t_ms"] for a, b in zip(ticks, ticks[1:]))
    gap = GAP_FACTOR * dt_med
    quiet, hold = [True] * n, 0
    for i in range(1, n):
        if ticks[i]["t_ms"] - ticks[i - 1]["t_ms"] > gap or abs(ticks[i]["raw"] - ticks[i - 1]["raw"]) > jump_c:
            hold = settle + 1            # the tick of the jump or after the pause, and `settle` ticks after it
        if hold:
            quiet[i] = False
            hold -= 1
    pairs = [(ticks[i]["raw"] - ticks[i - 1]["raw"], ticks[i]["room"] - ticks[i - 1]["room"])
             for i in range(1, n) if quiet[i] and quiet[i - 1]]
    res = {"n": n, "quiet_pairs": len(pairs), "left_out_share": _r(1.0 - sum(quiet) / n, 3),
           "window": {"from": _utc(ticks[0]["t_ms"]), "to": _utc(ticks[-1]["t_ms"])},
           "tick_interval_s": _r(dt_med / 1000.0, 1),
           "raw_minus_room_rms_c": _r(math.sqrt(sum((t["raw"] - t["room"]) ** 2 for t in ticks) / n))}
    if len(pairs) < min_samples:
        res.update(status=NOT_ENOUGH, needed=min_samples)
        return res
    raw_rms = math.sqrt(sum(a * a for a, _ in pairs) / len(pairs))
    room_rms = math.sqrt(sum(b * b for _, b in pairs) / len(pairs))
    res.update(status="ok", raw_tick_to_tick_rms_c=_r(raw_rms), room_tick_to_tick_rms_c=_r(room_rms),
               reduction=_r(raw_rms / room_rms, 2) if raw_rms and room_rms else None)
    notes = []
    if res["reduction"] is None:
        notes.append("no ratio: raw or room did not change over the quiet ticks")
    if not 25.0 <= dt_med / 1000.0 <= 35.0:
        notes.append("the ticks are not 30 s apart: the ratios 3.2, 2.0 and 1 of the method do not apply")
    if notes:
        res["note"] = "; ".join(notes)
    return res


def overlap_stats(ticks, key, other, other_scale, max_age_s, min_samples=MIN_SAMPLES, equal_within_c=0.006):
    """Tick value minus the latest sample of another source of the same quantity, at most max_age_s old."""
    min_samples = max(min_samples, 3)
    diffs, times, j = [], [], -1
    for t in ticks:
        if key not in t:
            continue
        while j + 1 < len(other) and other[j + 1][0] <= t["t_ms"]:
            j += 1
        if j >= 0 and t["t_ms"] - other[j][0] <= max_age_s * 1000:
            diffs.append(t[key] - other[j][1] * other_scale)
            times.append(t["t_ms"])
    res = {"n": len(diffs), "max_age_s": max_age_s, "equal_within_c": equal_within_c}
    if len(diffs) < min_samples:
        res.update(status=NOT_ENOUGH, needed=min_samples)
        return res
    ds = sorted(diffs)
    res.update(status="ok", window={"from": _utc(times[0]), "to": _utc(times[-1])},
               mean_c=_r(statistics.fmean(ds)), stdev_c=_r(statistics.pstdev(ds)),
               p05_c=_r(_pct(ds, 0.05)), p95_c=_r(_pct(ds, 0.95)),
               equal_share=_r(sum(1 for d in ds if abs(d) < equal_within_c) / len(ds), 3))
    return res


# ---------------------------------------------------------------------------------------------------------------
# One bundle

def analyse(bundle, min_samples=MIN_SAMPLES, k=SPIKE_K):
    decoded = os.path.join(bundle, "decoded")
    if not os.path.isdir(decoded):
        raise Refuse("no decoded/ folder in the bundle: run dl_telemetry.py with a source that decodes (pb or batches)")
    frames = read_frames(os.path.join(decoded, "frames.csv"))
    ticks = read_ticks(os.path.join(decoded, "sat_ticks.log"))
    series = {name: series_stats(s, 1.0 / 256.0, min_samples, k, JUMP_C.get(name)) for name, s in frames.items()}
    for key in ("raw", "room"):
        series["tick_" + key] = series_stats(tick_series(ticks, key), 0.01, min_samples, k, JUMP_C["tick_" + key])
    osrc = collections.Counter(t.get("osrc", "-") for t in ticks)
    return {
        "tool": "sensor_stats.py", "version": VERSION,
        "settings": {"min_samples": max(min_samples, 3), "spike_k": k, "gap_factor": GAP_FACTOR,
                     "chatter_window": CHATTER_WINDOW, "settle_ticks": SETTLE_TICKS},
        "series": series,
        "filter": filter_stats(ticks, min_samples),
        "overlap": {
            "tick_raw_minus_ot24_room": overlap_stats(ticks, "raw", frames["ot24_room"], 1.0 / 256.0, 120, min_samples),
            "tick_out_minus_ot27_outside": overlap_stats(ticks, "out", frames["ot27_outside"], 1.0 / 256.0, 900,
                                                         min_samples, 0.051),
        },
        "tick_outside_source_share": {s: _r(n / len(ticks), 3) for s, n in sorted(osrc.items())} if ticks else {},
        "limits": [
            "The SATTICK line does not name the room source, so the figures of tick_raw cannot be assigned to BLE, areas, "
            "external or thermostat (TASK-4048). An equal_share near 1 in tick_raw_minus_ot24_room fits the thermostat "
            "as source; it does not prove it.",
            "The absolute error of a sensor cannot be measured from telemetry: an overlap gives only the difference "
            "between two sources.",
            "Noise can only be measured when the source gives a new value for most samples and its noise is at least "
            "about half a step. A room source that updates every few minutes, read every 30 s, is 'not measurable': its "
            "repeats say nothing about its noise.",
            "A value that moves about one step per sample (a room that warms up on a 0.01 C sensor, flow and return "
            "while the burner runs or cycles) has that movement in its noise and spike figures: an upper bound for "
            "the sensor.",
            "SATTICK prints flow, return and outside with one decimal; their statistics come from the frames.",
            "A sensor with a step of 0.1 C arrives in units of 1/256 C, so its step shows as 0.0977 or 0.1016.",
        ],
        "methods": methods(k),
    }


def _cell(v, unit=""):
    return "-" if v is None else ("%g%s" % (v, unit))


def _share(v):
    return "-" if v is None else "%.1f %%" % (100.0 * v)


def _noise_cell(s):
    return "%g" % s["noise_c"] if s.get("noise_c") is not None else NOT_MEASURABLE


def render_md(stats):
    lines = ["# Sensor statistics", "",
             "Made by sensor_stats.py (TASK-4047) from decoded/frames.csv and decoded/sat_ticks.log. Figures of one unit: "
             "they stay in OTGW-field-data. Temperatures in C, times in s.", "",
             "| Series | Samples | Covered h | Step | Step (most frequent) | Noise | Change p95 | Change p99 | Change max | "
             "Spikes | Jumps | Reversals/h | Interval median | Interval max | Change interval |",
             "|" + "---|" * 15]
    for name in SERIES_ORDER:
        s = stats["series"][name]
        if s["status"] != "ok":
            lines.append("| %s | %d | %s |%s" % (SERIES_TEXT[name], s["n"], NOT_ENOUGH, "  |" * 12))
            continue
        lines.append("| %s | %d | %s |" % (SERIES_TEXT[name], s["n"], " | ".join([
            _cell(s["covered_h"]), _cell(s["step_c"]), _cell(s["step_mode_c"]), _noise_cell(s), _cell(s["change_p95_c"]),
            _cell(s["change_p99_c"]), _cell(s["change_max_c"]), _cell(s["spikes"]), _cell(s["jumps"]),
            _cell(s["reversals_per_h"]), _cell(s["interval_median_s"]), _cell(s["interval_max_s"]),
            _cell(s["change_interval_median_s"])])))
    lines += ["", "Windows (UTC): " + "; ".join(
        "%s %s to %s" % (n, stats["series"][n]["window"]["from"], stats["series"][n]["window"]["to"])
        for n in SERIES_ORDER if "window" in stats["series"][n]) + "."]
    notes = ["- %s: %s." % (n, stats["series"][n]["noise_note"]) for n in SERIES_ORDER if "noise_note" in stats["series"][n]]
    if notes:
        lines += ["", "Noise:", ""] + notes
    lines += ["", "## Room filter", ""]
    f = stats["filter"]
    if f["status"] != "ok":
        lines.append("%s (%d ticks with a usable room temperature, %d quiet pairs)." % (
            NOT_ENOUGH, f["n"], f.get("quiet_pairs", 0)))
    else:
        lines.append("Over %d quiet pairs of %d ticks from %s to %s (%s of the ticks left out after a jump or a pause): "
                     "tick-to-tick change of raw %s C root mean square, of room %s C, ratio %s. Over all ticks raw - room is "
                     "%s C root mean square.%s" % (
                         f["quiet_pairs"], f["n"], f["window"]["from"], f["window"]["to"], _share(f["left_out_share"]),
                         _cell(f["raw_tick_to_tick_rms_c"]), _cell(f["room_tick_to_tick_rms_c"]), _cell(f["reduction"]),
                         _cell(f["raw_minus_room_rms_c"]), " Note: %s." % f["note"] if "note" in f else ""))
    lines += ["", "## Two sources of the same quantity", ""]
    for name, o in stats["overlap"].items():
        if o["status"] != "ok":
            lines.append("- %s: %s (%d pairs, other source at most %d s old)." % (name, NOT_ENOUGH, o["n"], o["max_age_s"]))
        else:
            lines.append("- %s: %d pairs from %s to %s, mean %g, standard deviation %g, 5th to 95th percentile %g to %g, "
                         "within %g C in %s of the pairs (other source at most %d s old)." % (
                             name, o["n"], o["window"]["from"], o["window"]["to"], o["mean_c"], o["stdev_c"], o["p05_c"],
                             o["p95_c"], o["equal_within_c"], _share(o["equal_share"]), o["max_age_s"]))
    if stats["tick_outside_source_share"]:
        lines.append("- Outside source letter of the ticks (osrc): " + ", ".join(
            "%s %s" % (k, _share(v)) for k, v in stats["tick_outside_source_share"].items()) + ".")
    lines += ["", "## Limits", ""] + ["- " + t for t in stats["limits"]]
    lines += ["", "## Method", ""] + ["- **%s**: %s." % kv for kv in stats["methods"].items()]
    return "\n".join(lines) + "\n"


def write_outputs(bundle, stats, force=False):
    """Writes the two files inside <bundle>/decoded, both or neither. A decoded/ that is a link to another place is
    refused. Each file is written under a temporary name and then moved, so a hard link is never written through."""
    real_bundle = os.path.realpath(bundle)
    decoded = os.path.realpath(os.path.join(bundle, "decoded"))
    if os.path.normcase(decoded) != os.path.normcase(os.path.join(real_bundle, "decoded")):
        raise Refuse("decoded/ is a link to another place: refused")
    todo = []
    for name, text in (("sensor_stats.json", json.dumps(stats, indent=1) + "\n"), ("sensor_stats.md", render_md(stats))):
        path = os.path.join(decoded, name)
        if os.path.lexists(path) and not force:
            raise Refuse("%s exists already; pass --force to write it again" % name)
        if os.path.isdir(path):
            raise Refuse("%s is a folder: refused" % name)
        todo.append((path, path + ".tmp%d" % os.getpid(), text))
    try:
        for _, tmp, text in todo:
            with open(tmp, "x", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        for path, tmp, _ in todo:
            os.replace(tmp, path)
    finally:
        for _, tmp, _ in todo:
            if os.path.lexists(tmp):
                os.remove(tmp)
    return [p for p, _, _ in todo]


# ---------------------------------------------------------------------------------------------------------------
# Several bundles: one table without unit ids

AGG_COLUMNS = [("step_c", "step"), ("noise_c", "noise"), ("change_p95_c", "change p95"), ("change_p99_c", "change p99"),
               ("change_max_c", "change max"), ("spikes", "spikes"), ("jumps", "jumps"), ("reversals_per_h", "reversals/h"),
               ("interval_median_s", "interval s"), ("change_interval_median_s", "change interval s"),
               ("interval_max_s", "max interval s")]


def _spread(values, digits=4):
    """'median (min to max)' of the values that are numbers, or '-'."""
    v = sorted(round(x, digits) for x in values if x is not None)
    if not v:
        return "-"
    return "%g (%g to %g)" % (round(statistics.median(v), digits), v[0], v[-1])


def summary_md(all_stats):
    """One row per series over all bundles: how many units have it, then median (min to max) over those units."""
    lines = ["| Series | Units with data | Step (most frequent) | Noise: units not measurable | Noise of the others | "
             "Change p99 | Spikes per 24 h | Jumps per 24 h | Reversals/h | Interval s | Change interval s | "
             "Max interval s |",
             "|" + "---|" * 12]
    for series in SERIES_ORDER:
        ok = [s["series"][series] for s in all_stats if s["series"][series]["status"] == "ok"]
        per_day = lambda key: [s[key] * 24.0 / s["covered_h"] if s.get(key) is not None and s["covered_h"] else None
                               for s in ok]
        lines.append("| %s | %d of %d | %s |" % (series, len(ok), len(all_stats), " | ".join([
            _spread(s.get("step_mode_c") for s in ok),
            str(sum(1 for s in ok if s.get("noise_c") is None)),
            _spread(s.get("noise_c") for s in ok), _spread(s.get("change_p99_c") for s in ok),
            _spread(per_day("spikes"), 1), _spread(per_day("jumps"), 1), _spread((s.get("reversals_per_h") for s in ok), 2),
            _spread((s.get("interval_median_s") for s in ok), 1),
            _spread((s.get("change_interval_median_s") for s in ok), 1),
            _spread((s.get("interval_max_s") for s in ok), 1)])))
    flt = [s["filter"] for s in all_stats if s["filter"]["status"] == "ok"]
    o24 = [s["overlap"]["tick_raw_minus_ot24_room"] for s in all_stats]
    o24 = [o for o in o24 if o["status"] == "ok"]
    o27 = [s["overlap"]["tick_out_minus_ot27_outside"] for s in all_stats]
    o27 = [o for o in o27 if o["status"] == "ok"]
    lines += ["",
              "Room filter, %d of %d units: ratio %s; tick-to-tick change of raw %s C, of room %s C; raw - room over all "
              "ticks %s C root mean square." % (
                  len(flt), len(all_stats), _spread((f.get("reduction") for f in flt), 2),
                  _spread(f.get("raw_tick_to_tick_rms_c") for f in flt),
                  _spread(f.get("room_tick_to_tick_rms_c") for f in flt), _spread(f.get("raw_minus_room_rms_c") for f in flt)),
              "raw= against MsgID 24, %d of %d units: mean %s C, standard deviation %s C; within 0.006 C in at least 95 %% "
              "of the pairs at %d units." % (
                  len(o24), len(all_stats), _spread(o.get("mean_c") for o in o24), _spread(o.get("stdev_c") for o in o24),
                  sum(1 for o in o24 if o["equal_share"] >= 0.95)),
              "Tick out= against MsgID 27, %d of %d units: mean %s C, standard deviation %s C." % (
                  len(o27), len(all_stats), _spread(o.get("mean_c") for o in o27), _spread(o.get("stdev_c") for o in o27))]
    return "\n".join(lines) + "\n"


def aggregate_md(all_stats):
    """Summary over the bundles, then one row per series and unit. Units are named A, B, C in the order given; no id,
    folder or time is printed."""
    names = [chr(ord("A") + i) if i < 26 else "U%d" % (i + 1) for i in range(len(all_stats))]
    lines = ["Sensor statistics over %d bundles (sensor_stats.py, TASK-4047). Temperatures in C, times in s; 'n.m.' is "
             "noise that is not measurable; 'a (b to c)' is the median over the units with its lowest and highest value."
             % len(all_stats), "", summary_md(all_stats),
             "| Series | Unit | Samples | Covered h | " + " | ".join(t for _, t in AGG_COLUMNS) + " |",
             "|---|---|---|---|" + "---|" * len(AGG_COLUMNS)]
    for series in SERIES_ORDER:
        for unit, stats in zip(names, all_stats):
            s = stats["series"][series]
            if s["status"] != "ok":
                lines.append("| %s | %s | %d | %s |%s" % (series, unit, s["n"], NOT_ENOUGH, " |" * len(AGG_COLUMNS)))
                continue
            cells = ["n.m." if key == "noise_c" and s.get("noise_c") is None else _cell(s.get(key))
                     for key, _ in AGG_COLUMNS]
            lines.append("| %s | %s | %d | %s | %s |" % (series, unit, s["n"], _cell(s["covered_h"]), " | ".join(cells)))
    lines += ["", "| Unit | filter: raw tick-to-tick rms | room tick-to-tick rms | ratio | left out | raw - room rms | "
              "raw - MsgID 24: mean | stdev | within 0.006 C | out - MsgID 27: mean | stdev |",
              "|" + "---|" * 11]
    for unit, stats in zip(names, all_stats):
        f = stats["filter"]
        o, p = stats["overlap"]["tick_raw_minus_ot24_room"], stats["overlap"]["tick_out_minus_ot27_outside"]
        ok = f["status"] == "ok"
        lines.append("| %s | %s |" % (unit, " | ".join([
            _cell(f.get("raw_tick_to_tick_rms_c")) if ok else NOT_ENOUGH, _cell(f.get("room_tick_to_tick_rms_c")),
            _cell(f.get("reduction")), _share(f.get("left_out_share")), _cell(f.get("raw_minus_room_rms_c")),
            _cell(o.get("mean_c")) if o["status"] == "ok" else NOT_ENOUGH, _cell(o.get("stdev_c")),
            _share(o.get("equal_share")), _cell(p.get("mean_c")) if p["status"] == "ok" else NOT_ENOUGH,
            _cell(p.get("stdev_c"))])))
    return "\n".join(lines) + "\n"


def _os_reason(e):
    """An OS error without its path: a bundle path holds the telemetry id and the pull time."""
    name = os.path.basename(e.filename) if getattr(e, "filename", None) else "a file"
    return "%s: %s" % (name, e.strerror or type(e).__name__)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("bundle", nargs="+", help="run folder of dl_telemetry.py (the folder that holds decoded/)")
    ap.add_argument("--aggregate", action="store_true", help="print one table over the bundles on stdout; writes nothing")
    ap.add_argument("--force", action="store_true", help="write sensor_stats.json and .md again when they exist")
    ap.add_argument("--min-samples", type=int, default=MIN_SAMPLES, help="at least 10 (default %d)" % MIN_SAMPLES)
    ap.add_argument("--k", type=float, default=SPIKE_K, help="spike limit in sigma (default %g)" % SPIKE_K)
    a = ap.parse_args(argv)
    try:
        if a.min_samples < 10:
            raise Refuse("--min-samples must be at least 10")
        if a.k <= 0:
            raise Refuse("--k must be above 0")
        if a.aggregate:
            all_stats = []
            for i, b in enumerate(a.bundle):
                try:
                    all_stats.append(analyse(b, a.min_samples, a.k))
                except OSError as e:
                    raise Refuse("bundle %d of %d: cannot read %s" % (i + 1, len(a.bundle), _os_reason(e)))
                except Refuse as e:
                    raise Refuse("bundle %d of %d: %s" % (i + 1, len(a.bundle), e))
            sys.stdout.write(aggregate_md(all_stats))
            return 0
        if len(a.bundle) != 1:
            raise Refuse("one bundle at a time, or --aggregate for a table over several")
        try:
            stats = analyse(a.bundle[0], a.min_samples, a.k)
            write_outputs(a.bundle[0], stats, a.force)
        except OSError as e:
            raise Refuse("cannot read or write %s" % _os_reason(e))
        sys.stdout.write(render_md(stats))
        return 0
    except Refuse as e:
        sys.stderr.write("sensor_stats: %s\n" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
