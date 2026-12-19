#!/usr/bin/env python3
"""dl-remote-telemetry: download a time window of remote telemetry for one unit, decode it locally, chart it.

Pseudonymous consent data: everything lands under OTGW-field-data/remote-telemetry/<id>/<run>/ and nowhere else.
Nothing is posted, nothing is deleted, only GET requests are sent.

  raw/      the download exactly as the server gave it (batches.jsonl, or the series reply), SHA256SUMS.txt, pull.log
  decoded/  frames.csv, sat_ticks.log, events.log, series.csv, decode_report.json
  charts/   01_room_vs_setpoint.png, 02_modulation.png, 03_flow_vs_control_setpoint.png
  summary.md, run_params.json

Sources: "batches" = the raw batches through the dashboard's read route GET /api/units/<id>/batches (no credential needed,
decoded here; tier B'), "pb" = PocketBase batches (raw, decoded here with the dashboard's own decoder; needs a credential),
"dashboard" = the dashboard's decoded series (no credential, much less detail). Python standard library plus matplotlib.
"""
import argparse, base64, csv, datetime as dt, hashlib, importlib, json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request

ID_RE = re.compile(r"^(?:[a-z2-7]{10}|otgw-[0-9a-f]{12})$")
WINDOW_RE = re.compile(r"^(\d+)([mhd])$")
MAX_WINDOW_MS = 8 * 86400000          # the dashboard API limit; the same cap is kept for the PocketBase route
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(SKILL_DIR)))
RVDB = os.path.dirname(REPO)
DEFAULT_FIELD_DATA = os.path.join(RVDB, "OTGW-field-data")
DEFAULT_DASH_APP = os.path.join(RVDB, "OTGW-dashboard", "app")
# No host or address is written in this file (dev is public). The dashboard and PocketBase URLs come from --dash-url / --pb-url
# or the environment variables OTGW_DASH_URL / OTGW_PB_URL, set locally (never in git); see SKILL.md.


class Refuse(Exception):
    """A refusal or a user error: printed without a traceback, exit code 2."""


# ---------------------------------------------------------------- pure parts (unit tested)
def validate_id(uid):
    if not isinstance(uid, str) or not ID_RE.fullmatch(uid):
        raise Refuse("telemetry id must be 10 lowercase characters [a-z2-7] (or the old otgw-<12 hex> form)")
    return uid


def parse_utc(text):
    """'2026-12-04T10:00' or '2026-12-04T10:00:30Z' or '2026-12-04' -> epoch ms. No zone means UTC; any other zone is refused."""
    s = text.strip()
    if s.endswith(("Z", "z")):
        s = s[:-1]
    elif re.search(r"[+-]\d\d:?\d\d$", s[10:]):
        raise Refuse("give times in UTC without an offset (for example 2026-12-04T10:00 or 2026-12-04T10:00Z)")
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        raise Refuse(f"cannot read time {text!r}; use ISO UTC like 2026-12-04T10:00")
    return int(d.replace(tzinfo=dt.timezone.utc).timestamp() * 1000)


def parse_window(window, t_from, t_to, now_ms):
    """-> (from_ms, to_ms, label). Either a relative window (6h, 90m, 7d; default 24h) or an explicit from/to in UTC."""
    if t_from or t_to:
        if not (t_from and t_to):
            raise Refuse("give both --from and --to")
        a, b = parse_utc(t_from), parse_utc(t_to)
        label = "from-" + dt.datetime.fromtimestamp(a / 1000, dt.timezone.utc).strftime("%Y%m%dT%H%MZ") + "_to-" + \
            dt.datetime.fromtimestamp(b / 1000, dt.timezone.utc).strftime("%Y%m%dT%H%MZ")
    else:
        w = (window or "24h").strip().lower()
        m = WINDOW_RE.match(w)
        if not m or int(m.group(1)) == 0:
            raise Refuse(f"window {window!r} not understood; use a number plus m, h or d (15m, 6h, 24h, 7d)")
        n, unit = int(m.group(1)), m.group(2)
        a, b = now_ms - n * {"m": 60000, "h": 3600000, "d": 86400000}[unit], now_ms
        label = w
    if b <= a:
        raise Refuse("the window must end after it starts")
    if b - a > MAX_WINDOW_MS:
        raise Refuse("the window is longer than 8 days; pull it in pieces")
    if b > now_ms + 60000:
        raise Refuse("the window ends in the future")
    return a, b, label


def auto_step(from_ms, to_ms):
    """Seconds per chart point: at most about 1000 points, a multiple of 5 s, at least 5 s."""
    return max(5, math.ceil((to_ms - from_ms) / 1000 / 1000 / 5) * 5)


def inside(path, base):
    """True when path is base or below it (False across drives too)."""
    try:
        return os.path.commonpath([os.path.realpath(base), os.path.realpath(path)]) == os.path.realpath(base)
    except ValueError:
        return False


def run_dir(field_data, uid, now_ms, label):
    """<field-data>/remote-telemetry/<id>/<YYYY-MM-DD_HHMM>_<window>; refuses anything that would leave field-data."""
    validate_id(uid)
    if not re.match(r"^[A-Za-z0-9._-]+$", label):
        raise Refuse("unsafe window label")
    stamp = dt.datetime.fromtimestamp(now_ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d_%H%M")
    root = os.path.realpath(field_data)
    path = os.path.realpath(os.path.join(root, "remote-telemetry", uid, f"{stamp}_{label}"))
    if not inside(path, root) or path == root:
        raise Refuse("output path leaves OTGW-field-data")
    return path


def safe_join(base, *parts):
    """Join under base; refuses a result outside base (used for every file the run writes)."""
    p = os.path.realpath(os.path.join(base, *parts))
    if not inside(p, base):
        raise Refuse("output path leaves the run folder")
    return p


def iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


# ---------------------------------------------------------------- http (GET only)
class Unreachable(Refuse):
    """http_get got no answer at all (timeout, connection error): a Refuse that batches_download may retry."""


def http_get(url, token=None, timeout=60):
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    if token:
        req.add_header("Authorization", token)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (urllib.error.URLError, OSError) as e:
        raise Unreachable(f"cannot reach {url.split('?')[0]}: {getattr(e, 'reason', e)}")


def read_token(args):
    """Token from --token-file, OTGW_PB_TOKEN_FILE or OTGW_PB_TOKEN; never printed, never stored. A token file inside
    the repo or inside OTGW-field-data is refused."""
    path = args.token_file or os.environ.get("OTGW_PB_TOKEN_FILE")
    if path:
        real = os.path.realpath(path)
        for bad in (REPO, os.path.realpath(args.field_data)):
            if inside(real, bad):
                raise Refuse("the token file must live outside the repo and outside OTGW-field-data")
        with open(real, "r", encoding="utf-8") as f:
            return f.read().strip() or None
    return os.environ.get("OTGW_PB_TOKEN", "").strip() or None


# ---------------------------------------------------------------- download
def pb_download(base, token, uid, from_ms, to_ms, log):
    """-> list of raw records {seq,t0,fmt,payload,build_id} for the window (by t0, 5 minutes of look-back)."""
    q = urllib.parse.quote
    st, body = http_get(f'{base}/api/collections/devices/records?filter={q(chr(40) + "uid=" + chr(34) + uid + chr(34) + chr(41))}&fields=id', token)
    log(f"GET devices?filter=uid=<id> -> {st}")
    if st != 200:
        raise Refuse(f"device lookup answered HTTP {st} (credential missing or wrong?)")
    items = json.loads(body).get("items", [])
    if not items:
        return None
    dev = items[0]["id"]
    out, page = [], 1
    flt = f'device="{dev}" && stream="mix" && t0>={from_ms - 300000} && t0<{to_ms}'
    while True:
        url = (f"{base}/api/collections/batches/records?filter={q(flt)}&sort=seq&perPage=100&page={page}"
               f"&fields=seq,t0,fmt,payload,build_id&skipTotal=1")
        st, body = http_get(url, token, timeout=120)
        log(f"GET batches page {page} -> {st}, {len(body)} bytes")
        if st != 200:
            raise Refuse(f"batches answered HTTP {st}")
        got = json.loads(body).get("items", [])
        out += [{k: r.get(k) for k in ("seq", "t0", "fmt", "payload", "build_id")} for r in got]
        if len(got) < 100:
            return out
        page += 1


PAGE_LIMIT = 500                       # records per page of the batches route
RETRY_BACKOFF_S = (10, 20, 40, 60, 60)  # waits before retry 1..5 of one page after a 502/503/504 or a timeout
PAGE_PAUSE_S = 4.0                     # pause between two pages: the NAS is small, one request at a time
COMMIT_CHARGE_MAX = 98.0               # Windows only: wait while the laptop's commit charge is above this


def commit_charge_pct():
    """Windows commit charge in percent, None elsewhere or when it cannot be read."""
    try:
        import ctypes

        class PI(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong)] + [(n, ctypes.c_size_t) for n in (
                "CommitTotal", "CommitLimit", "CommitPeak", "PhysicalTotal", "PhysicalAvailable", "SystemCache",
                "KernelTotal", "KernelPaged", "KernelNonpaged", "PageSize")] + [("HandleCount", ctypes.c_ulong),
                                                                              ("ProcessCount", ctypes.c_ulong), ("ThreadCount", ctypes.c_ulong)]
        p = PI()
        p.cb = ctypes.sizeof(p)
        ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(p), p.cb)
        return 100.0 * p.CommitTotal / p.CommitLimit
    except Exception:
        return None


def seq_breaks(seqs):
    """Steps between neighbouring records that are not +1. The seq is composite (a per-session part and a counter),
    so max-min says nothing: inside one recording session every step is +1, a new session starts with a jump.
    A jump can be a restart or lost records; the seq alone cannot tell which."""
    s = sorted({int(x) for x in seqs if x is not None})
    return sum(1 for a, b in zip(s, s[1:]) if b - a != 1)


def batches_download(base, uid, from_ms, to_ms, log, debug="keep", sleep=time.sleep, pause=PAGE_PAUSE_S, strict=False):
    """Tier B': the raw records through the dashboard route, page by page (after=<seq>), PAGE_LIMIT records per page,
    `pause` seconds between pages, one request at a time. -> list of {seq,t0,fmt,payload,build_id}, None when the route
    does not exist (older dashboard) or the unit is unknown. 5 minutes of look-back like pb_download, kept inside the
    route's 8 day window. A busy answer (429) is waited out a few times, unless strict (then it stops like any other
    non-200); a 502/503/504 or a timeout (the reverse proxy in front of a stalled route answers 502 after about 30 s) is
    retried on the same page up to 5 times with RETRY_BACKOFF_S, also not when strict; a blocked unit is refused. The window can hold less than asked: the caller reports the real first/last t0."""
    frm = max(from_ms - 300000, to_ms - MAX_WINDOW_MS)
    out, after, tries, pages, nbytes, retries = [], None, 0, 0, 0, 0
    while True:
        while True:
            cc = commit_charge_pct()
            if cc is None or cc <= COMMIT_CHARGE_MAX:
                break
            log(f"commit charge {cc:.1f} %, waiting")
            sleep(20)
        q = f"from={frm}&to={to_ms}&limit={PAGE_LIMIT}&debug={debug}" + (f"&after={after}" if after is not None else "")
        try:
            st, body = http_get(f"{base}/api/units/{uid}/batches?{q}", None, timeout=120)
        except Unreachable as e:
            if strict or retries >= len(RETRY_BACKOFF_S):
                raise Refuse(f"{e} (after {retries + 1} attempts)" if retries else str(e))
            wait = RETRY_BACKOFF_S[retries]
            retries += 1
            log(f"batches page {pages + 1}: no answer, attempt {retries} of {len(RETRY_BACKOFF_S) + 1} failed, waiting {wait} s")
            sleep(wait)
            continue
        pages += 1
        nbytes += len(body)
        log(f"GET batches page {pages} after={after} -> {st}, {len(body)} bytes, total {nbytes} bytes")
        if st in (502, 503, 504) and not strict:
            if retries >= len(RETRY_BACKOFF_S):
                raise Refuse(f"the batches route answered HTTP {st} after {retries + 1} attempts (retried with backoff)")
            wait = RETRY_BACKOFF_S[retries]
            retries += 1
            log(f"batches page {pages}: HTTP {st}, attempt {retries} of {len(RETRY_BACKOFF_S) + 1} failed, waiting {wait} s")
            sleep(wait)
            continue
        if st == 429 and tries < 6 and not strict:
            tries += 1
            sleep(3 * tries)
            continue
        if st == 403:
            raise Refuse("this unit is blocked (the owner stopped sharing): nothing is pulled")
        if st == 404:
            return None
        if st != 200:
            raise Refuse(f"the batches route answered HTTP {st}" + (" (strict: stopped on the first non-200)" if strict else ""))
        tries = retries = 0
        js = json.loads(body)
        out += [{k: r.get(k) for k in ("seq", "t0", "fmt", "payload", "build_id")} for r in js["items"]]
        if js.get("next_after") is None:
            return out
        after = js["next_after"]
        sleep(pause)


def dash_get(base, path):
    # The dashboard decodes the window on the server: a 24 h series took 75 s on 2026-12-04, so allow 5 minutes.
    st, body = http_get(base + path, timeout=300)
    return st, (json.loads(body) if body[:1] in (b"{", b"[") else None), body


# ---------------------------------------------------------------- decode (dashboard decoder, loaded from its repo)
def load_dashboard(app_dir):
    if not os.path.isfile(os.path.join(app_dir, "dashboard", "decode.py")):
        raise Refuse(f"dashboard decoder not found at {app_dir} (set OTGW_DASHBOARD_APP to the OTGW-dashboard/app folder)")
    sys.path.insert(0, app_dir)
    return importlib.import_module("dashboard.decode"), importlib.import_module("dashboard.stats")


def decode_records(dec, records, from_ms, to_ms):
    """-> (decoded list, report). Frames, ticks and events are trimmed to [from, to); a record that fails to decode is
    counted, never fatal."""
    decoded, errors, lost = [], 0, 0
    for r in records:
        d = dec.decode_record(int(r["fmt"]), int(r["t0"]), r["payload"])
        d.frames = [x for x in d.frames if from_ms <= x[0] < to_ms]
        d.ticks = [x for x in d.ticks if from_ms <= x[0] < to_ms]
        d.events = [x for x in d.events if from_ms <= x[0] < to_ms]
        errors += 1 if d.error else 0
        lost += d.lost
        decoded.append(d)
    seqs = sorted({int(r["seq"]) for r in records if r.get("seq") is not None})
    t0s = [int(r["t0"]) for r in records if r.get("t0") is not None]
    iso = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rep = {"records": len(records), "decode_errors": errors, "gateway_lost_items": lost, "seq_breaks": seq_breaks(seqs),
           "first_t0": iso(min(t0s)) if t0s else None, "last_t0": iso(max(t0s)) if t0s else None,
           "span_hours": round((max(t0s) - min(t0s)) / 3.6e6, 1) if t0s else 0.0,
           "asked_hours": round((to_ms - from_ms) / 3.6e6, 1),
           "frames": sum(len(d.frames) for d in decoded), "sat_ticks": sum(len(d.ticks) for d in decoded),
           "events": sum(len(d.events) for d in decoded),
           "builds": sorted({str(r.get("build_id")) for r in records if r.get("build_id")}),
           "debug_text": "not decoded (needs the firmware.bin of each build)"}
    return decoded, rep


def hold(lane, step_s, max_s=120):
    """Carry a state lane (flame, dhw) forward over steps without a sample, for at most max_s seconds: the boiler status
    is a sample of a state, not an event, so the empty steps between two samples keep the earlier value."""
    out, last, last_i = list(lane), None, None
    for i, v in enumerate(lane):
        if v is not None:
            last, last_i = v, i
        elif last is not None and (i - last_i) * step_s <= max_s:
            out[i] = last
    return out


def dhw_lane(dec, decoded, from_ms, to_ms, step_s):
    """1 while the boiler status says DHW active (MsgID 0 boiler answer, slave bit 2), per series step; None = no sample."""
    step = step_s * 1000
    n = max(1, -(-(to_ms - from_ms) // step))
    lane = [None] * n
    for d in decoded:
        for t, letter, fr in d.frames:
            mt, did, val = dec.frame_parts(fr)
            if letter == "B" and mt == 4 and did == 0 and from_ms <= t < to_ms:
                i = (t - from_ms) // step
                v = 1 if val & 0x04 else 0
                lane[i] = v if lane[i] is None else max(lane[i], v)
    return lane


# ---------------------------------------------------------------- SAT, self-tune, scan (tier B and B')
TICK_KV = re.compile(r"(\w+)=(\S+)")
MODE_NAMES = {0: "off", 1: "continuous", 2: "PWM"}
TUNE_RE = re.compile(r"SATTUNEH hour=(\d+) mean=(\S+) ticks=(\d+) counted=(\d) reason=(\S+) wmean=(\S+) wticks=(\d+) fmean=(\S+) fticks=(\d+)")
# Counts-only patterns: what the scrubbing on the unit might have missed. The matched text is never stored or printed.
SCAN_PATTERNS = {
    "ipv4": re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"),
    "mac": re.compile(r"(?i)\b[0-9a-f]{2}(?:[:-][0-9a-f]{2}){5}\b"),
    "ssid_word": re.compile(r"(?i)\bssid\b"),
    "hostname_local": re.compile(r"(?i)\b[\w-]+\.(?:local|lan|home|internal)\b"),
    "mqtt_user_word": re.compile(r"(?i)\b(?:user(?:name)?|passw(?:or)?d)\s*[=:]"),
}


def sat_section(decoded):
    """Behaviour of the SAT ticks (SATTICK, SATcontrol.ino:9087): control mode minutes, PWM share, request (pid) and control
    setpoint ranges, starts. Facts from the ticks only; no judgement. -> (dict, lines)."""
    modes, pwm_on, n, pid, cs, starts, prev_t = {}, 0, 0, [], [], [], None
    ticks = sorted((t, x) for d in decoded for t, x in d.ticks)
    for t, x in ticks:
        kv = dict(TICK_KV.findall(x))
        try:
            m = int(kv["mode"])
        except (KeyError, ValueError):
            continue
        n += 1
        dtm = min((t - prev_t) / 1000.0, 120.0) if prev_t is not None else 0.0
        prev_t = t
        modes[m] = modes.get(m, 0.0) + dtm
        pwm_on += dtm if kv.get("pwm") == "1" else 0.0
        for key, lst in (("pid", pid), ("cs", cs)):
            try:
                lst.append(float(kv[key]))
            except (KeyError, ValueError):
                pass
        try:
            starts.append((t, int(kv["starts"])))
        except (KeyError, ValueError):
            pass
    out = {"ticks": n, "mode_minutes": {MODE_NAMES.get(m, str(m)): round(v / 60, 1) for m, v in sorted(modes.items())},
           "pwm_on_minutes": round(pwm_on / 60, 1), "pid_range": [min(pid), max(pid)] if pid else None,
           "cs_range": [min(cs), max(cs)] if cs else None, "starts_last_tick": starts[-1][1] if starts else None}
    lines = [f"- SAT ticks: {n}", f"- minutes per control mode: {out['mode_minutes']} (gaps over 120 s are not counted)",
             f"- PWM ON-phase minutes (pwm=1): {out['pwm_on_minutes']}", f"- pid (SAT requested setpoint) range: {out['pid_range']}",
             f"- control setpoint cs range: {out['cs_range']}", f"- starts in the hour counter at the last tick: {out['starts_last_tick']}"]
    return out, lines


def tune_section(debug_text):
    """Self-tune hourly records (SATTUNEH, SATcontrol.ino:7527) found in decoded debug text. -> (rows, lines)."""
    rows = [m.groups() for m in TUNE_RE.finditer(debug_text)]
    seen, uniq = set(), []
    for r in rows:
        if r[0] not in seen:
            seen.add(r[0]); uniq.append(r)
    lines = [f"- SATTUNEH records: {len(uniq)} distinct hours"] + [
        f"  - hour {r[0]}: mean={r[1]} ticks={r[2]} counted={r[3]} reason={r[4]} warmup={r[5]}/{r[6]} floating={r[7]}/{r[8]}" for r in uniq[:48]]
    return uniq, lines


def scan_counts(text):
    """{pattern: hits} over debug text: counts only."""
    return {k: len(rx.findall(text)) for k, rx in SCAN_PATTERNS.items()}


def decode_debug(records, images, tz_name):
    """Decoded debug text (str) of all records, with the firmware image of each batch's build; (None, why) without images."""
    if not images:
        return None, "debug text is not decoded: it needs the matching firmware.bin of each build (--image)"
    sys.path.insert(0, os.path.join(REPO, "tools", "remote-telemetry"))
    import otrec, esp_image, zlib, struct
    from zoneinfo import ZoneInfo
    imgs = [esp_image.EspImage(pth) for pth in images]
    by_build = {im.build_id: im for im in imgs if im.build_id}
    tz, out, errs = ZoneInfo(tz_name), [], 0
    for r in records:
        d = otrec.record_payload(int(r["fmt"]), base64.b64decode(r["payload"]))
        sec = otrec.unpack_mix(int(r["t0"]), d)
        z = sec.get(otrec.SEC_DBG_Z)
        dbg = zlib.decompress(z) if z is not None else sec.get(otrec.SEC_DBG, b"")
        if not dbg:
            continue
        # A record names its build: decode it with that image only. Another build's image can decode it without any
        # error and give wrong text (measured: 258 of 12298 records of one unit). A record without a build id tries the
        # images in order; the exceptions a wrong image raises are KeyError (string address not in the image), IndexError
        # and struct.error (arguments cut short), all measured on real records.
        bid = r.get("build_id")
        cands = [by_build[bid]] if bid in by_build else ([] if bid and by_build else imgs)
        for im in cands:
            try:
                out.append(otrec.dbg_decode(int(r["t0"]), dbg, im, tz).decode("utf-8", "replace"))
                break
            except (KeyError, struct.error, OSError, OverflowError, ValueError, IndexError):
                continue
        else:
            errs += 1
    return "".join(out), f"debug text decoded from {len(out)} records, {errs} records not decodable with the given images"


# ---------------------------------------------------------------- write
def write_new(path, data, mode="w"):
    """Create a file; never overwrites (exclusive create). mode "wb" writes bytes."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if "b" in mode:
        with open(path, "xb") as f:
            f.write(data)
    else:
        with open(path, "x", encoding="utf-8", newline="") as f:
            f.write(data)


def write_frames(dec, decoded, path):
    rows = sorted((t, letter, fr) for d in decoded for t, letter, fr in d.frames)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "x", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_utc", "t_ms", "src", "id", "name", "value", "raw", "kind"])
        for t, letter, fr in rows:
            did, name, value, raw, kind = dec.describe(fr)
            w.writerow([iso(t), t, letter, did, name, value, raw, kind])
    return len(rows)


def write_series_csv(series, dhw, path):
    keys = ["room", "roomSet", "req", "cs", "flow", "ret", "mod", "maxMod", "flame", "mode"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "x", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_utc", "t_ms"] + keys + (["dhw"] if dhw is not None else []))
        for i, t in enumerate(series["t"]):
            w.writerow([iso(t), t] + ["" if series[k][i] is None else series[k][i] for k in keys] +
                       ([] if dhw is None else ["" if dhw[i] is None else dhw[i]]))


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- charts (dataviz palette as in analyze-capture)
C = {"blue": "#2a78d6", "orange": "#eb6834", "aqua": "#1baf7a", "magenta": "#d55181", "ink": "#1b2430", "muted": "#6b7686", "grid": "#e3e7ee"}


def make_charts(series, dhw, out_dir, title, tier_note):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    xs = [dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc) for t in series["t"]]

    gap_s = max(600, series["step"] * 12) if "step" in series else 600

    def line(ax, key, label, color, drawstyle="default"):
        """Joins the real samples only (empty steps are skipped, nothing is invented); a gap longer than gap_s breaks the line."""
        pts = [(x, v) for x, v in zip(xs, series[key]) if v is not None]
        if not pts:
            return False
        seg, segs = [pts[0]], []
        for a, b in zip(pts, pts[1:]):
            if (b[0] - a[0]).total_seconds() > gap_s:
                segs.append(seg)
                seg = []
            seg.append(b)
        segs.append(seg)
        for k, sg in enumerate(segs):
            ax.plot([x for x, _ in sg], [v for _, v in sg], label=label if k == 0 else None, color=color, lw=1.4,
                    drawstyle=drawstyle, marker="." if len(pts) < 200 else None, ms=4)
        return True

    def band(ax, lane, color, label, mask=None):
        on = [bool(v) and not (mask and mask[i]) for i, v in enumerate(lane)]
        if any(on):
            ylim = ax.get_ylim()
            ax.fill_between(xs, 0, 1, where=on, transform=ax.get_xaxis_transform(), color=color, alpha=0.18, lw=0, step="post", label=label, zorder=0)
            ax.set_ylim(ylim)

    def finish(fig, ax, name, ylabel, ttl, inside=False):
        ax.set_ylabel(ylabel)
        ax.grid(True, color=C["grid"], lw=0.7)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %H:%M"))
        h, _ = ax.get_legend_handles_labels()
        if h:
            ax.legend(loc="upper left", ncol=5, frameon=False, fontsize=9) if inside else ax.legend(loc="upper left", bbox_to_anchor=(0, -0.22), ncol=3, frameon=False, fontsize=9)
        else:
            ax.text(0.5, 0.5, "no data in this window", transform=ax.transAxes, ha="center", color=C["muted"])
        ax.set_title(ttl, loc="left", fontsize=11, color=C["ink"])
        ax.set_title(f"{title}  UTC  {tier_note}", loc="right", fontsize=7, color=C["muted"])   # in the title row: the legend below the plot has the space to itself
        fig.autofmt_xdate()
        fig.savefig(os.path.join(out_dir, name), dpi=130, bbox_inches="tight")
        plt.close(fig)

    os.makedirs(out_dir, exist_ok=True)
    made = []
    flame = series["flame"]
    # 1 room vs setpoint, flame band (central heating only: not while DHW runs)
    fig, ax = plt.subplots(figsize=(11, 4.2))
    line(ax, "room", "room temperature", C["blue"])
    line(ax, "roomSet", "room setpoint", C["ink"], "steps-post")
    band(ax, flame, C["orange"], "flame, central heating" if dhw is not None else "flame (hot water not separated)", dhw)
    finish(fig, ax, "01_room_vs_setpoint.png", "deg C", "Does the room reach and hold its target?")
    made.append("01_room_vs_setpoint.png")
    # 2 modulation vs the maximum-modulation command, PWM mode lane underneath
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(11, 4.8), sharex=True, gridspec_kw={"height_ratios": [4, 1]})
    line(ax, "mod", "relative modulation (MsgID 17)", C["blue"])
    line(ax, "maxMod", "max modulation command (MsgID 14)", C["orange"], "steps-post")
    ax.set_ylim(-5, 105)
    line(ax2, "mode", "SAT mode flag", C["magenta"], "steps-post")
    ax2.set_ylabel("SAT mode flag" + chr(10) + "(raw, meaning" + chr(10) + "not confirmed)", fontsize=7)
    ax2.grid(True, color=C["grid"], lw=0.7)
    for s in ("top", "right"):
        ax2.spines[s].set_visible(False)
    finish(fig, ax, "02_modulation.png", "percent", "Does the boiler modulate low, and what max did SAT command?", inside=True)
    made.append("02_modulation.png")
    # 3 flow vs control setpoint, outside temperature (the series called req), return, flame shading
    fig, ax = plt.subplots(figsize=(11, 4.2))
    line(ax, "flow", "boiler flow temperature", C["blue"])
    line(ax, "cs", "control setpoint (CS)", C["ink"], "steps-post")
    line(ax, "req", "outside temperature (SATTICK out=)", C["magenta"], "steps-post")
    line(ax, "ret", "return temperature", C["aqua"])
    band(ax, flame, C["orange"], "flame")
    finish(fig, ax, "03_flow_vs_control_setpoint.png", "deg C", "Is the control setpoint sane next to the flow temperature?")
    made.append("03_flow_vs_control_setpoint.png")
    return made


# ---------------------------------------------------------------- summary
def summarize(series, dhw, step_s):
    def vals(k):
        return [v for v in series[k] if v is not None]
    out = {}
    for k in ("room", "roomSet", "flow", "ret", "mod", "maxMod", "cs", "req"):
        v = vals(k)
        out[k] = {"n": len(v), "min": min(v) if v else None, "max": max(v) if v else None, "last": v[-1] if v else None}
    fl = series["flame"]
    out["flame_minutes"] = round(sum(1 for v in fl if v) * step_s / 60, 1)
    out["flame_starts"] = sum(1 for a, b in zip([0] + [x or 0 for x in fl], [x or 0 for x in fl]) if b == 1 and a == 0)
    if dhw is not None:
        out["dhw_minutes"] = round(sum(1 for v in dhw if v) * step_s / 60, 1)
    return out


def write_summary(path, uid_hidden, tier, window, rep, stats, step_s, charts, notes):
    L = [f"# Remote telemetry pull ({tier})", "", f"- unit: {uid_hidden}", f"- window (UTC): {window}", f"- chart step: {step_s} s", ""]
    L += ["## What was downloaded and decoded", ""] + [f"- {k}: {v}" for k, v in rep.items()] + ["", "## Numbers (per chart step)", ""]
    for k, v in stats.items():
        L.append(f"- {k}: {v}")
    L += ["", "## Charts", ""] + [f"- charts/{c}" for c in charts] + ["", "## Not verified / caveats", ""] + [f"- {n}" for n in notes]
    L += ["- Pseudonymous consent data: local only, never post it to Discord or any public place."]
    write_new(path, "\n".join(L) + "\n")


# ---------------------------------------------------------------- main
def main(argv=None, now_ms=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("id", help="telemetry id: 10 lowercase chars [a-z2-7] (or old otgw-<12 hex>)")
    ap.add_argument("window", nargs="?", help="6h, 24h (default), 7d, 15m")
    ap.add_argument("--from", dest="t_from", help="explicit start, UTC, e.g. 2026-12-04T10:00")
    ap.add_argument("--to", dest="t_to", help="explicit end, UTC")
    ap.add_argument("--source", choices=("auto", "batches", "pb", "dashboard"), default="auto",
                    help="auto = pb with a token, else batches (dashboard read route), else dashboard series")
    ap.add_argument("--debug", choices=("keep", "strip"), default="keep", help="batches route: keep (default) or strip the debug text")
    ap.add_argument("--image", action="append", default=[], help="firmware.bin of a build in the window (repeatable): decodes the debug text, enables the self-tune section and --scan")
    ap.add_argument("--scan", action="store_true", help="count IP/MAC/SSID-like patterns in the decoded debug text (counts only, nothing is stored or printed)")
    ap.add_argument("--strict", action="store_true", help="batches route: stop on the first non-200, a busy 429 included (default: wait out 429)")
    ap.add_argument("--pause", type=float, default=PAGE_PAUSE_S, help="batches route: seconds between two pages (default 4)")
    ap.add_argument("--tz", default="Europe/Amsterdam", help="time zone of the debug text stamps")
    ap.add_argument("--token-file", help="file with a PocketBase token (outside the repo and outside OTGW-field-data); or env OTGW_PB_TOKEN_FILE / OTGW_PB_TOKEN")
    ap.add_argument("--pb-url", default=os.environ.get("OTGW_PB_URL"), help="PocketBase base URL (tier B), or env OTGW_PB_URL")
    ap.add_argument("--dash-url", default=os.environ.get("OTGW_DASH_URL"), help="dashboard base URL, or env OTGW_DASH_URL")
    ap.add_argument("--dash-app", default=os.environ.get("OTGW_DASHBOARD_APP", DEFAULT_DASH_APP))
    ap.add_argument("--field-data", default=os.environ.get("OTGW_FIELD_DATA", DEFAULT_FIELD_DATA))
    ap.add_argument("--step", type=int, help="seconds per chart point (default: automatic, about 1000 points)")
    ap.add_argument("--index", action="store_true", help="append one row to OTGW-field-data/INDEX.md")
    a = ap.parse_args(argv)
    try:
        return run(a, int(now_ms if now_ms is not None else dt.datetime.now(dt.timezone.utc).timestamp() * 1000))
    except Refuse as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


def run(a, now_ms):
    uid = validate_id(a.id)
    t_from, t_to, label = parse_window(a.window, a.t_from, a.t_to, now_ms)
    step = a.step or auto_step(t_from, t_to)
    if step < 5:
        raise Refuse("step must be at least 5 seconds")
    field = os.path.realpath(a.field_data)
    if not os.path.isdir(field):
        raise Refuse(f"OTGW-field-data not found at {field}")
    rdir = run_dir(field, uid, now_ms, label)
    if os.path.exists(rdir):
        raise Refuse(f"run folder exists already (nothing is overwritten): {rdir}")
    if not a.dash_url:
        raise Refuse("no dashboard URL: set the environment variable OTGW_DASH_URL (or pass --dash-url); it is local to this laptop and is not stored in the repo")
    token = read_token(a)
    tier = a.source if a.source != "auto" else ("pb" if token else "batches")
    if tier == "pb" and not token:
        raise Refuse("source pb needs a token (--token-file, OTGW_PB_TOKEN_FILE or OTGW_PB_TOKEN)")
    if tier == "pb" and not a.pb_url:
        raise Refuse("no PocketBase URL: set the environment variable OTGW_PB_URL (or pass --pb-url); it is local to this laptop and is not stored in the repo")
    plog = []
    log = lambda m: plog.append(f"{iso(int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000))} {m}")
    log(f"window {iso(t_from)} .. {iso(t_to)} source={tier} step={step}s")

    # 1. the unit must not be blocked (best effort; the dashboard knows the state)
    unit = None
    try:
        st, js, _ = dash_get(a.dash_url, f"/api/units/{uid}")
        log(f"GET {a.dash_url}/api/units/<id> -> {st}")
        if st == 200 and js:
            unit = js
            if js.get("state") == "blocked":
                raise Refuse("this unit is blocked (the owner stopped sharing): nothing is pulled")
    except Refuse as e:
        if "blocked" in str(e):
            raise
        log(f"dashboard unreachable ({e}); state not checked")

    # 2. download
    if tier == "batches":
        records = batches_download(a.dash_url, uid, t_from, t_to, log, a.debug, pause=a.pause, strict=a.strict)
        if records is None and a.source == "auto":
            log("batches route not available (HTTP 404): falling back to the dashboard series")
            tier, records = "dashboard", None
        elif records is None:
            raise Refuse("the batches route answered 404: unknown unit, or this dashboard does not have the route yet")
    elif tier == "pb":
        records = pb_download(a.pb_url, token, uid, t_from, t_to, log)
        if records is None:
            raise Refuse("no such unit in PocketBase (devices.uid not found)")
    if tier in ("pb", "batches"):
        if not records:
            raise Refuse("the unit exists but has no batches in this window (nothing written)")
        raw_name, raw_bytes = "batches.jsonl", ("\n".join(json.dumps(r, separators=(",", ":")) for r in records) + "\n").encode()
    else:
        st, js, body = dash_get(a.dash_url, f"/api/units/{uid}/series?from={t_from}&to={t_to}&step={step}")
        log(f"GET series -> {st}, {len(body)} bytes")
        if st != 200 or not js:
            raise Refuse(f"dashboard series answered HTTP {st}")
        if not any(v is not None for k in ("room", "flow", "flame", "mod") for v in js.get(k, [])):
            raise Refuse("the dashboard has no data for this unit in this window (nothing written)")
        raw_name, raw_bytes = f"api_series_{t_from}_{t_to}_step{js.get('step', step)}.json", body
        records = None

    # 3. store raw first, then decode
    if unit:
        write_new(safe_join(rdir, "raw", "unit.json"), json.dumps(unit, indent=1))
    write_new(safe_join(rdir, "raw", raw_name), raw_bytes, "wb")
    dec, stats_mod = load_dashboard(a.dash_app)
    if tier in ("pb", "batches"):
        decoded, rep = decode_records(dec, records, t_from, t_to)
        series = stats_mod.build_series(decoded, t_from, t_to, step)
        dhw = hold(dhw_lane(dec, decoded, t_from, t_to, step), step)
        series["flame"] = hold(series["flame"], step)
        nf = write_frames(dec, decoded, safe_join(rdir, "decoded", "frames.csv"))
        write_new(safe_join(rdir, "decoded", "sat_ticks.log"), "".join(f"{iso(t)} {x}\n" for d in decoded for t, x in d.ticks))
        write_new(safe_join(rdir, "decoded", "events.log"), "".join(f"{iso(t)} {n} {f}\n" for d in decoded for t, n, f in d.events))
        write_new(safe_join(rdir, "decoded", "decode_report.json"), json.dumps(rep, indent=1))
        sat_out, sat_lines = sat_section(decoded)
        text, why = decode_debug(records, a.image, a.tz)
        extra = ["", "## SAT behaviour (from the SAT ticks)", ""] + sat_lines
        if a.debug == "strip" and tier == "batches":
            extra += ["", "## Self-tune", "", "- not available: the batches were pulled with debug=strip (the self-tune lines are debug text)"]
        elif text is None:
            extra += ["", "## Self-tune", "", f"- not available: {why}"]
        else:
            _rows, tl = tune_section(text)
            extra += ["", "## Self-tune (SATTUNEH, from the debug text)", "", f"- {why}"] + tl
            if a.scan:
                cnt = scan_counts(text)
                rep["debug_scan_counts"] = cnt
                extra += ["", "## Scan of the debug text (counts only)", ""] + [f"- {k}: {v}" for k, v in cnt.items()]
        if a.scan and text is None:
            extra += ["", "## Scan of the debug text", "", "- not run: needs --image (the debug text is not decoded)"]
        rep["debug_text"] = why
        write_new(safe_join(rdir, "decoded", "sat_behaviour.md"), chr(10).join(extra) + chr(10))
        notes = ["Debug text is decoded only with --image (the matching firmware.bin of each build); see decoded/sat_behaviour.md.", "Flame and hot-water lanes hold the last boiler status sample for up to 120 s; flame minutes and starts are counted at chart-step resolution.", "SAT tick field mapping (req, cs, mode) is the dashboard's reading of the SATTICK format, not confirmed on a real boiler."]
    else:
        series, dhw, nf = {k: js.get(k, []) for k in ("t", "room", "roomSet", "req", "cs", "flow", "ret", "mod", "maxMod", "flame", "mode")}, None, 0
        step = int(js.get("step", step))
        series["flame"] = hold(series["flame"], step)
        rep = {"records": 0, "note": "dashboard series only: server-decoded, no raw batches, no frames, ticks or events"}
        notes = ["Tier 'dashboard': numbers were decoded by the server, not here; no frame-level or SAT tick evidence.", "Hot water is not separated from the flame band."]
    write_series_csv(series, dhw, safe_join(rdir, "decoded", "series.csv"))
    charts = make_charts(series, dhw, safe_join(rdir, "charts"), f"{label}", f"source: {tier}")
    stats = summarize(series, dhw, step)
    write_summary(safe_join(rdir, "summary.md"), "id is the parent folder name", tier, f"{iso(t_from)} .. {iso(t_to)}", rep, stats, step, charts, notes)
    write_new(safe_join(rdir, "raw", "pull.log"), "\n".join(plog) + "\n")
    write_new(safe_join(rdir, "run_params.json"), json.dumps({"source": tier, "from_ms": t_from, "to_ms": t_to, "step_s": step, "window": label}, indent=1))
    sums = [f"{sha_file(os.path.join(dp, f))}  {os.path.relpath(os.path.join(dp, f), rdir)}" for dp, _, fs in os.walk(os.path.join(rdir, "raw")) for f in sorted(fs)]
    write_new(safe_join(rdir, "raw", "SHA256SUMS.txt"), "\n".join(sorted(sums)) + "\n")
    readme = safe_join(field, "remote-telemetry", "README.md")
    if not os.path.exists(readme):
        write_new(readme, "# remote-telemetry\n\nLocal only. Pseudonymous consent data: never commit it, never post it to Discord or any public place.\n"
                  "Server retention is 30 days, so these files may be the only copy. Layout: <id>/<YYYY-MM-DD_HHMM>_<window>/{raw,decoded,charts}.\n"
                  "Delete a unit's folder when its owner blocks or deletes the data. Legacy otgw-<12hex> ids embed a MAC: treat as more sensitive.\n")
    if a.index:
        row = f"| remote-telemetry/{uid if not uid.startswith('otgw-') else '<legacy-id>'} | {os.path.relpath(rdir, field)} | - | FIELD (remote telemetry) | raw+decoded+charts | {tier} | {label}, {nf} frames, sha {sums and sums[0][:8]} |\n"
        with open(os.path.join(field, "INDEX.md"), "a", encoding="utf-8") as f:
            f.write(row)
    print(f"run folder: {rdir}")
    print(f"source={tier} records={rep.get('records')} frames={nf} step={step}s charts={len(charts)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
