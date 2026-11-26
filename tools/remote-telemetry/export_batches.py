#!/usr/bin/env python3
"""Exports one gateway's OT stream from the OTGW collection point as a replay file (TASK-1938).

    python3 export_batches.py http://<nas>:8090 <superuser-email> <password> <device-uid> out/otframes.log \
        [--since 2026-11-14T00:00] [--until ...] [--tz Europe/Amsterdam]

Run it on the LAN: the superuser API is not exposed through the tunnel.
The output uses the otframes.log layout that the replay reads (ADR-209):
    host_time TAB device_time TAB source TAB frame
host_time is the frame time in ISO-8601 with ms and the UTC offset, device_time is HH:MM:SS.uuuuuu in local time.
A missing batch (a gap in seq) becomes a "#" note line, which the replay skips.
Standard library only (plus otrec.py and the codec next to it in the repo).
"""
import argparse, base64, datetime, json, os, sys, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import otrec  # noqa: E402

HEADER = ("# OTGW frames exported from the collection point (TASK-1938). Columns, tab separated: "
          "host_time (frame time, ISO-8601, ms, local time with UTC offset) | device_time (HH:MM:SS.uuuuuu, local) | "
          "source letter | 8 hex digits. Lines starting with # are notes.")


def api(base, path, token=None, body=None):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                 method="POST" if body is not None else "GET")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", token)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def to_pb_time(s):
    """'2026-11-14T00:00' (local or with offset) -> PocketBase 'YYYY-MM-DD HH:MM:SS.sssZ' in UTC."""
    t = datetime.datetime.fromisoformat(s)
    if t.tzinfo is None:
        t = t.astimezone()
    return t.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S.000Z")


def fetch_batches(base, token, device_id, stream, since=None, until=None):
    flt = f'device="{device_id}" && stream="{stream}"'
    if since:
        flt += f' && t0>={int(datetime.datetime.fromisoformat(since).astimezone().timestamp() * 1000)}'
    if until:
        flt += f' && t0<{int(datetime.datetime.fromisoformat(until).astimezone().timestamp() * 1000)}'
    page, out = 1, []
    while True:
        q = urllib.parse.urlencode({"filter": flt, "sort": "seq", "perPage": 500, "page": page,
                                    "fields": "seq,t0,fmt,payload,build_id", "skipTotal": 1})
        items = api(base, f"/api/collections/batches/records?{q}", token)["items"]
        out += items
        if len(items) < 500:
            return out
        page += 1


def fetch_batches_db(db_path, device_uid, stream, since=None, until=None):
    """The same records as fetch_batches(), read from a (copy of the) PocketBase data.db, read-only: no API, no superuser.
    The batches table holds seq, t0, fmt, payload (base64 text), build_id and the id of the device record."""
    import sqlite3
    conn = sqlite3.connect("file:" + str(db_path).replace("\\", "/") + "?mode=ro", uri=True)
    try:
        row = conn.execute("select id from devices where uid = ?", (device_uid,)).fetchone()
        if row is None:
            raise SystemExit(f"device {device_uid} not found in {db_path}")
        sql, args = "select seq, t0, fmt, payload, build_id from batches where device = ? and stream = ?", [row[0], stream]
        if since:
            sql += " and t0 >= ?"
            args.append(int(datetime.datetime.fromisoformat(since).astimezone().timestamp() * 1000))
        if until:
            sql += " and t0 < ?"
            args.append(int(datetime.datetime.fromisoformat(until).astimezone().timestamp() * 1000))
        rows = conn.execute(sql + " order by seq", args).fetchall()
    finally:
        conn.close()
    return [{"seq": r[0], "t0": r[1], "fmt": r[2], "payload": r[3], "build_id": r[4]} for r in rows]


def write_otframes(batches, path, tz):
    frames_out = gaps = 0
    with open(path, "w", newline="\n") as f:
        f.write(HEADER + "\n")
        prev = None
        for b in batches:
            if prev is not None and b["seq"] != prev + 1:
                f.write(f"# gap: batches {prev + 1}..{b['seq'] - 1} missing\n")
                gaps += 1
            prev = b["seq"]
            raw = base64.b64decode(b["payload"])
            if b["fmt"] == otrec.FMT_OT_V1:
                frames = otrec.unpack_ot(b["t0"], raw)
            elif b["fmt"] in (otrec.FMT_MIX_V1, otrec.FMT_MIX_LZ):
                frames = otrec.unpack_mix(b["t0"], otrec.record_payload(b["fmt"], raw)).get(otrec.SEC_OT, [])
            else:
                f.write(f"# batch {b['seq']}: unknown fmt {b['fmt']}, skipped\n")
                continue
            for t, letter, fr in frames:
                ts = datetime.datetime.fromtimestamp(t / 1000, tz)
                f.write(f"{ts.isoformat(timespec='milliseconds')}\t{ts.strftime('%H:%M:%S.%f')}\t{letter}\t{fr:08X}\n")
                frames_out += 1
    return frames_out, gaps


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("admin_email")
    ap.add_argument("admin_password")
    ap.add_argument("device_uid", help="otgw-<12 hex>, the uid the gateway enrolled with")
    ap.add_argument("out")
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--tz", default="Europe/Amsterdam")
    ap.add_argument("--stream", default="ot", choices=["ot", "mix"], help="ot records, or mix records (OT section)")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    token = api(base, "/api/collections/_superusers/auth-with-password", None,
                {"identity": a.admin_email, "password": a.admin_password})["token"]
    q = urllib.parse.urlencode({"filter": f'uid="{a.device_uid}"', "fields": "id"})
    found = api(base, f"/api/collections/devices/records?{q}", token)["items"]
    if not found:
        sys.exit(f"device {a.device_uid} not found")
    batches = fetch_batches(base, token, found[0]["id"], a.stream, a.since, a.until)
    n, gaps = write_otframes(batches, a.out, ZoneInfo(a.tz))
    print(f"{len(batches)} batches, {n} frames, {gaps} gaps -> {a.out}")


if __name__ == "__main__":
    main()
