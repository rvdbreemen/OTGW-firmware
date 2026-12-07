#!/usr/bin/env python3
"""Remote telemetry connect rate against WiFi outages, from capture telnet logs (TASK-3325).

One remote telemetry record is one TLS connection. The telnet log has one line per attempt:
  telemetry: seq <n> <len> B (<sent> B sent) HTTP <st> in <ms> ms; TLS resumed <r> full <f> ...   (the connection worked)
  telemetry: connect to <host>:<port> failed (heap .., block .., tls -0x<code>, cert flags 0x..)  (the handshake failed)
and the WiFi link writes
  WiFi: link lost, reason <n> <NAME>, AP ..          WiFi: joined AP ..
From these the script counts, per hour: connects per minute, failed handshakes with their reason, the HTTP status
spread, the growth of the resumed/full handshake counters, WiFi outages with their reasons, and RSSI (the
"wifirssi" value of the device-state files). The H4 question: does a connect peak (a minute with at least --peak
connects) fall within --window seconds of a WiFi event, and how often would that happen by chance (the share of all
minutes with a WiFi event within the same window)?

Usage:  python -I scripts/telemetry_connect_report.py <telnet.log | folder> [more ...] [--rssi <device-state file or folder>]
                                                      [--peak 6] [--window 60] [--json out.json]
A folder is searched for hours/<YYYYMMDD-HH>/telnet.log, h/<hour>/telnet.log and telnet*.log. Standard library only.
It prints counts, never log text, host names or addresses.
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

LINE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?\s+\([^)]*\)\s+[^(]*\(\s*\d+\):\s(.*)$")
OK = re.compile(r"^telemetry: seq \d+ \d+ B \(\d+ B sent\) HTTP (-?\d+) in (\d+) ms; TLS resumed (\d+) full (\d+)")
FAIL = re.compile(r"^telemetry: connect to \S+ failed \(heap \d+, block \d+, tls -0x([0-9a-fA-F]+)")
LOST = re.compile(r"^WiFi: link lost, reason (\d+) ([A-Za-z0-9_]+)")
JOINED = re.compile(r"^WiFi: joined AP")
HOUR_DIR = re.compile(r"^(\d{8})-(\d{2})$")
RSSI = re.compile(r'"wifirssi"\s*:\s*(-?\d+)')
STATE_TIME = re.compile(r"^# OTGW device state \([^)]*\), (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})")


def find_logs(paths):
    out = []
    for p in map(Path, paths):
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            found = sorted(p.rglob("telnet*.log"))
            out.extend(found)
    return sorted(dict.fromkeys(out), key=lambda f: (f.parent.name if HOUR_DIR.match(f.parent.name) else "", f.name))


def parse_events(logs):
    """Yield (seconds, kind, data) in time order; seconds count from the first day at 00:00. kind: ok, fail, lost, joined, line."""
    events = []
    day = 0
    first_date = None
    prev_tod = None
    for f in logs:
        m = HOUR_DIR.match(f.parent.name)
        if m:
            d = datetime.strptime(m.group(1), "%Y%m%d").toordinal()
            first_date = d if first_date is None else first_date
            day = d - first_date
            prev_tod = None
        with open(f, encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                m = LINE.match(raw)
                if not m:
                    continue
                tod = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
                if prev_tod is not None and tod < prev_tod - 43200:
                    day += 1
                prev_tod = tod
                t = day * 86400 + tod
                msg = m.group(4)
                if msg.startswith("telemetry: seq"):
                    k = OK.match(msg)
                    if k:
                        events.append((t, "ok", (int(k.group(1)), int(k.group(3)), int(k.group(4)))))
                elif msg.startswith("telemetry: connect to"):
                    k = FAIL.match(msg)
                    if k:
                        events.append((t, "fail", k.group(1).lower()))
                elif msg.startswith("WiFi: link lost"):
                    k = LOST.match(msg)
                    if k:
                        events.append((t, "lost", f"{k.group(1)} {k.group(2)}"))
                elif msg.startswith("WiFi: joined AP"):
                    events.append((t, "joined", None))
                else:
                    events.append((t, "line", None))
    events.sort(key=lambda e: e[0])
    return events


def read_rssi(paths):
    """(time string, rssi) from device-state files; the header carries the UTC time of the snapshot."""
    out = []
    files = []
    for p in map(Path, paths):
        files.extend(sorted(p.rglob("device-state-*.txt")) if p.is_dir() else [p])
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        h = STATE_TIME.search(text.splitlines()[0] if text else "")
        r = RSSI.search(text)
        if h and r:
            out.append((h.group(1), int(r.group(1))))
    return sorted(out)


def analyse(events, peak=6, window=60):
    attempts = [e for e in events if e[1] in ("ok", "fail")]
    wifi = [e[0] for e in events if e[1] in ("lost", "joined")]
    hours = defaultdict(lambda: {"ok": 0, "fail": 0, "first": None, "last": None, "http": Counter(), "tls": Counter(),
                                 "lost": Counter(), "joined": 0, "resumed": [], "full": []})
    for t, kind, data in events:
        h = hours[t // 3600]
        h["first"] = t if h["first"] is None else min(h["first"], t)
        h["last"] = t if h["last"] is None else max(h["last"], t)
        if kind == "ok":
            h["ok"] += 1
            h["http"][data[0]] += 1
            h["resumed"].append(data[1])
            h["full"].append(data[2])
        elif kind == "fail":
            h["fail"] += 1
            h["tls"]["-0x" + data] += 1
        elif kind == "lost":
            h["lost"][data] += 1
        elif kind == "joined":
            h["joined"] += 1
    per_hour = []
    for hr in sorted(hours):
        h = hours[hr]
        span = max(1, min(3600, h["last"] - h["first"]))
        n = h["ok"] + h["fail"]
        res = h["resumed"]
        ful = h["full"]
        per_hour.append({
            "hour_index": hr, "log_seconds": span, "connects": n, "connects_per_min": round(n * 60 / span, 2),
            "ok": h["ok"], "failed_handshakes": h["fail"], "tls_error_spread": dict(h["tls"]),
            "http_status_spread": {str(k): v for k, v in sorted(h["http"].items())},
            # the counters count since boot: the growth inside the hour, a drop means a reboot
            "resumed_growth": (res[-1] - res[0]) if res and res[-1] >= res[0] else None,
            "full_growth": (ful[-1] - ful[0]) if ful and ful[-1] >= ful[0] else None,
            "counter_reset": bool(res and res[-1] < res[0]) or bool(ful and ful[-1] < ful[0]),
            "wifi_link_lost": sum(h["lost"].values()), "wifi_lost_reasons": dict(h["lost"]), "wifi_joined": h["joined"]})
    per_min = Counter(e[0] // 60 for e in attempts)
    peaks = sorted(m for m, c in per_min.items() if c >= peak)

    def near(minute):
        a, b = minute * 60 - window, minute * 60 + 59 + window
        return any(a <= w <= b for w in wifi)

    peaks_with_wifi = [m for m in peaks if near(m)]
    if events:
        t0, t1 = events[0][0] // 60, events[-1][0] // 60
        minutes = max(1, t1 - t0 + 1)
        chance = sum(1 for m in range(t0, t1 + 1) if near(m)) / minutes
    else:
        chance = 0.0
    fails_with_wifi = sum(1 for t, k, _ in attempts if k == "fail" and any(t - window <= w <= t + window for w in wifi))
    fails = sum(1 for _, k, _ in attempts if k == "fail")
    return {"hours": per_hour, "peak_threshold_per_min": peak, "window_s": window, "peak_minutes": len(peaks),
            "peak_minutes_with_wifi_event": len(peaks_with_wifi),
            "chance_share_of_minutes_with_wifi_event": round(chance, 4),
            "failed_handshakes": fails, "failed_handshakes_with_wifi_event": fails_with_wifi,
            "total_connects": len(attempts), "wifi_events": len(wifi)}


def render(res, rssi):
    lines = [f"connects {res['total_connects']}, failed handshakes {res['failed_handshakes']}, wifi events {res['wifi_events']}"]
    for h in res["hours"]:
        lines.append(f"hour {h['hour_index']}: {h['connects']} connects in {h['log_seconds']} s = {h['connects_per_min']}/min, "
                     f"ok {h['ok']}, handshake fails {h['failed_handshakes']} {h['tls_error_spread'] or ''}, "
                     f"http {h['http_status_spread']}, resumed +{h['resumed_growth']} full +{h['full_growth']}"
                     f"{' (counter reset)' if h['counter_reset'] else ''}, wifi lost {h['wifi_link_lost']} {h['wifi_lost_reasons'] or ''}")
    lines.append(f"peaks (>= {res['peak_threshold_per_min']} connects/min): {res['peak_minutes']}, with a WiFi event within "
                 f"{res['window_s']} s: {res['peak_minutes_with_wifi_event']}; by chance a minute has one in "
                 f"{res['chance_share_of_minutes_with_wifi_event'] * 100:.1f} % of the cases")
    lines.append(f"failed handshakes with a WiFi event within {res['window_s']} s: {res['failed_handshakes_with_wifi_event']} of {res['failed_handshakes']}")
    if rssi:
        vals = [v for _, v in rssi]
        lines.append(f"rssi (device-state snapshots): {len(vals)} readings, min {min(vals)}, max {max(vals)}, first {rssi[0][1]} at {rssi[0][0]}Z, last {rssi[-1][1]}")
    else:
        lines.append("rssi: no device-state snapshot with wifirssi in the input")
    lines.append("ping loss: not in these logs (not computed)")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("paths", nargs="+")
    p.add_argument("--rssi", nargs="*", default=[])
    p.add_argument("--peak", type=int, default=6)
    p.add_argument("--window", type=int, default=60)
    p.add_argument("--json")
    a = p.parse_args(argv)
    logs = find_logs(a.paths)
    if not logs:
        print("no telnet log found", file=sys.stderr)
        return 2
    res = analyse(parse_events(logs), a.peak, a.window)
    rssi = read_rssi(a.rssi) if a.rssi else []
    res["rssi_readings"] = len(rssi)
    print(render(res, rssi))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
