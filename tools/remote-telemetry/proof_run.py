#!/usr/bin/env python3
"""Judges a real-unit remote telemetry run: what went in against what comes out of the collection point.

    python3 proof_run.py --db data.db --uid <10 chars> --image firmware.ino.bin --input otgw_simulation_input.log \
        --out run-dir [--secrets secrets.txt] [--telnet telnet.txt] [--build-hash 73a369b] [--max-gap-ms 3]

1. decode_all.py --db: every stream of the device, read-only from a copy of PocketBase's data.db.
2. compare_replay.py: frame by frame (source letter + 8 hex digits, in order) and the recorded gaps within --max-gap-ms.
   --extract writes the judged pass back in the input's format; its source letters and frames must equal the input's
   exactly (the time columns follow the unit's own clock while it replays, so they are judged by the gap check).
3. Counts: records, frames, "#" gap lines, lost items/records the unit itself reports.
4. uid form: ^[a-z2-7]{10}$ (not the old otgw-<MAC> form).
5. Privacy scan: --secrets is a text file OUTSIDE the repo, one value per line (MAC with and without colons, hostname,
   SSID, BSSID, IP, ...). Each value is searched, case-insensitive, in every decoded file, in the device record and in the
   raw payload bytes of all batches (plain, base64-decoded and, when it inflates, the decoded form). The values are never
   printed; only their number and the hit counts per file.
6. Optional --telnet: compare_telnet.py of the decoded debug.log with the telnet capture of the run.
Writes report.md in --out and exits 0 only when every check passes.
Standard library only.
"""
import argparse, base64, hashlib, os, re, sqlite3, subprocess, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable


def run(cmd):
    r = subprocess.run([PY, "-I"] + cmd, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def variants(secret):
    s = secret.strip()
    if not s:
        return []
    out = {s.lower(), s.lower().replace(":", "").replace("-", "")}
    return sorted(v.encode() for v in out if len(v) >= 4)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", required=True)
    ap.add_argument("--uid", required=True)
    ap.add_argument("--image", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--secrets")
    ap.add_argument("--telnet")
    ap.add_argument("--build-hash", default="")
    ap.add_argument("--max-gap-ms", default="3")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    dec = os.path.join(a.out, "decoded")
    rows, ok = [], True

    def check(name, passed, detail):
        nonlocal ok
        ok = ok and passed
        rows.append((name, passed, detail))

    check("uid form ^[a-z2-7]{10}$", re.fullmatch(r"[a-z2-7]{10}", a.uid) is not None, f"{len(a.uid)} characters")

    rc, out = run([os.path.join(HERE, "decode_all.py"), "--db", a.db, "--image", a.image, a.uid, dec])
    check("decode_all --db", rc == 0, out.splitlines()[-1] if out else "no output")
    summary = out.splitlines()[-1] if out else ""
    m = re.search(r"(\d+) records, (\d+) OT frames", summary)
    records, frames = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    lost = re.search(r"lost (\d+) items / (\d+) records", summary)
    check("unit reports nothing lost", bool(lost) and lost.group(1) == "0" and lost.group(2) == "0",
          lost.group(0) if lost else "?")

    otf = os.path.join(dec, "otframes.log")
    gaps = sum(1 for l in open(otf, encoding="utf-8") if l.startswith("# gap")) if os.path.exists(otf) else -1
    check('no "# gap" lines in the download', gaps == 0, f"{gaps} gap lines")

    ext = os.path.join(a.out, "extract.log")
    rc, out = run([os.path.join(HERE, "compare_replay.py"), a.input, otf, "--report", os.path.join(a.out, "compare_replay.md"),
                   "--max-gap-ms", a.max_gap_ms, "--extract", ext])
    check("compare_replay exit 0 (frames in order, gaps within %s ms)" % a.max_gap_ms, rc == 0, out.splitlines()[-1] if out else "")
    # The device stamps the frames with its own clock while it replays, so the time columns of the download follow
    # the replay's pacing (checked above within --max-gap-ms); the frames themselves must be byte-identical.
    def letters_frames(path):
        return [tuple(l.rstrip("\r\n").split("\t")[-2:]) for l in open(path, encoding="utf-8") if l.strip() and not l.startswith("#")]

    if os.path.exists(ext):
        want, got = letters_frames(a.input), letters_frames(ext)
        first = next((i for i, (x, y) in enumerate(zip(want, got)) if x != y), None)
        check("extract: every source letter + frame identical to the input, same count",
              want == got, f"{len(got)} of {len(want)} frames" + ("" if first is None else f", first difference at line {first}"))
    else:
        check("extract: every source letter + frame identical to the input, same count", False, "no extract")

    secrets = []
    if a.secrets:
        for line in open(a.secrets, encoding="utf-8-sig"):
            secrets += variants(line)
    if secrets:
        hits = {}

        def scan(label, blob):
            low = blob.lower()
            hits[label] = hits.get(label, 0) + sum(low.count(s) for s in secrets)

        for name in sorted(os.listdir(dec)):
            p = os.path.join(dec, name)
            if os.path.isfile(p):
                scan(name, open(p, "rb").read())
        c = sqlite3.connect("file:" + a.db.replace("\\", "/") + "?mode=ro", uri=True)
        for row in c.execute("select * from devices where uid = ?", (a.uid,)):
            scan("devices record", repr(row).encode())
        for (payload, build) in c.execute("select payload, build_id from batches where device = (select id from devices where uid = ?)", (a.uid,)):
            scan("batch payload (text)", (payload or "").encode())
            scan("batch build_id", (build or "").encode())
            try:
                raw = base64.b64decode(payload)
                scan("batch payload (decoded bytes)", raw)
                try:
                    scan("batch payload (inflated)", zlib.decompress(raw))
                except zlib.error:
                    pass
            except Exception:
                pass
        c.close()
        total = sum(hits.values())
        check(f"privacy scan: {len(secrets)} forbidden values must have 0 hits", total == 0,
              f"{total} hits: " + ", ".join(f"{k}: {v}" for k, v in sorted(hits.items())))
    else:
        rows.append(("privacy scan", None, "NOT RUN (no --secrets file)"))

    if a.telnet:
        rc, out = run([os.path.join(HERE, "compare_telnet.py"), os.path.join(dec, "debug.log"), a.telnet])
        rows.append(("debug.log against the telnet capture (telnet itself can drop lines)", rc == 0, out[-400:]))

    lines = ["# Remote telemetry proof run", "", f"- device uid: {a.uid[:4]}.. ({len(a.uid)} characters)",
             f"- firmware githash: {a.build_hash or 'not given'}", f"- input: {os.path.basename(a.input)} sha256 {sha(a.input)}",
             f"- records downloaded: {records}, OT frames decoded: {frames}", "",
             "| Check | Result | Detail |", "|---|---|---|"]
    for name, passed, detail in rows:
        lines.append(f"| {name} | {'PASS' if passed else ('NOT RUN' if passed is None else 'FAIL')} | {detail.replace('|', '/')} |")
    lines += ["", "**OVERALL: " + ("PASS" if ok else "FAIL") + "**"]
    open(os.path.join(a.out, "report.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
