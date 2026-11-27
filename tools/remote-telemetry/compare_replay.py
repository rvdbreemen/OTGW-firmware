#!/usr/bin/env python3
"""Checks that a remote telemetry download holds a replayed capture losslessly (TASK-2901 AC #6).

    python3 compare_replay.py <replay-input.log> <downloaded otframes.log> [--report out.md]

<replay-input.log> is the file the gateway replayed as /otgw_simulation.log (otframes.log lines, 3 or 4 columns);
<downloaded otframes.log> is what decode_all.py wrote from the collection point. The replay starts again at the top
when its file ends, so the download may hold the input more than once: every complete pass found in the download is
checked frame by frame (source letter + frame, in order) and its timing against the recorded gaps.

Exit 0 when the judged pass (--pass, default the last: the newest run) matches exactly and its gaps are within
--max-gap-ms of the input (TASK-2901: Robert, 3 ms), 1 otherwise. --extract writes that pass back in the input's own format (3 or 4 columns,
times shifted so its first frame has the input's first time): byte-identical to the input when the stream is.
Standard library only.
"""
import argparse
import sys
from datetime import datetime


def frames(path):
    """(time_s or None, letter, frame) per data line; '#' lines are notes. 3- or 4-column otframes.log layout."""
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            cols = line.split("\t")
            if len(cols) < 3:
                continue
            dev, letter, frame = cols[-3], cols[-2], cols[-1].upper()
            t = None
            try:
                hh, mm, rest = dev.split(":")
                t = int(hh) * 3600 + int(mm) * 60 + float(rest)
            except ValueError:
                pass
            out.append((t, letter, frame))
    return out


def extract(replay_path, src, got, out_path):
    """Writes got (one matching pass) in the replay file's own layout, times shifted to the input's first time."""
    import datetime
    raw = [l.rstrip("\r\n") for l in open(replay_path, encoding="utf-8", errors="replace")]
    notes = [l for l in raw if l.startswith("#")]
    data = [l for l in raw if l and not l.startswith("#")]
    four = len(data[0].split("\t")) >= 4
    shift = src[0][0] - got[0][0]
    out = list(notes[:1])
    base = None
    if four:
        base = datetime.datetime.fromisoformat(data[0].split("\t")[0]) - datetime.timedelta(seconds=src[0][0])
    for (t, letter, frame) in got:
        tt = round(t + shift, 6)
        h, m, sec = int(tt // 3600) % 24, int(tt % 3600 // 60), tt % 60
        dev = "%02d:%02d:%06.3f" % (h, m, sec)
        if four:
            ts = base + datetime.timedelta(seconds=tt)
            out.append(f"{ts.isoformat(timespec='milliseconds')}\t{ts.strftime('%H:%M:%S.%f')}\t{letter}\t{frame}")
        else:
            out.append(f"{dev}\t{letter}\t{frame}")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


_EPOCH = {}


def _epoch(path, index):
    """Local epoch seconds of data line `index` of a 4-column download (column 1 is the ISO time)."""
    if path not in _EPOCH:
        _EPOCH[path] = [datetime.fromisoformat(l.split("	")[0]).timestamp()
                        for l in open(path, encoding="utf-8", errors="replace")
                        if l.strip() and not l.startswith("#") and len(l.split("	")) >= 4]
    return _EPOCH[path][index]


def gaps(seq):
    return [b[0] - a[0] for a, b in zip(seq, seq[1:]) if a[0] is not None and b[0] is not None]


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("replay")
    ap.add_argument("download")
    ap.add_argument("--report")
    ap.add_argument("--max-gap-ms", type=float, default=3.0, help="largest allowed gap deviation (default 3 ms)")
    ap.add_argument("--extract", help="write the judged pass in the input's format to this file")
    ap.add_argument("--all-since", help="judge every pass that starts at or after this local time (YYYY-MM-DDTHH:MM, "
                                         "the run's start): all must match and be within --max-gap-ms (the 1-day test)")
    ap.add_argument("--pass", dest="which", type=int, default=0,
                    help="the pass to judge and extract, 1-based; default 0 = the last one (the newest run)")
    a = ap.parse_args(argv)
    src, got = frames(a.replay), frames(a.download)
    key_src = [(l, f) for _, l, f in src]
    key_got = [(l, f) for _, l, f in got]
    n = len(key_src)
    lines = [f"# Replay vs remote telemetry download ({datetime.now():%Y-%m-%d %H:%M})", "",
             f"- replay input: `{a.replay}`: {n} frames",
             f"- download: `{a.download}`: {len(key_got)} frames", ""]
    # every start of the input's first frame in the download is a candidate pass
    starts = [i for i in range(len(key_got) - n + 1) if key_got[i] == key_src[0] and key_got[i:i + n] == key_src]
    ok = bool(starts)
    since = None
    if a.all_since:
        since = datetime.fromisoformat(a.all_since).timestamp()
    judged = []
    if ok:
        for k, i in enumerate(starts, 1):
            g_src, g_got = gaps(src), gaps(got[i:i + n])
            dev = [abs(x - y) for x, y in zip(g_src, g_got)]
            worst = max(dev) if dev else 0.0
            late = sum(1 for d in dev if d > 1.0)
            within = worst * 1000 <= a.max_gap_ms + 1e-6
            lines.append(f"- pass {k}: download frames {i}..{i + n - 1}: all {n} frames equal and in order; "
                         f"gap deviation max {worst * 1000:.1f} ms ({'within' if within else 'OVER'} {a.max_gap_ms:g} ms), "
                         f"{late} gaps off by more than 1 s")
            if since is not None:
                if got[i][0] is not None and _epoch(a.download, i) >= since:
                    judged.append(within)
            elif k == (a.which or len(starts)):
                ok = within
                lines.append(f"- judged: pass {k}")
                if a.extract:
                    extract(a.replay, src, got[i:i + n], a.extract)
                    lines.append(f"- extracted pass {k} in the input's format: `{a.extract}`")
    else:
        # longest prefix match, to show where it breaks
        best, at = 0, -1
        for i in range(len(key_got)):
            m = 0
            while m < n and i + m < len(key_got) and key_got[i + m] == key_src[m]:
                m += 1
            if m > best:
                best, at = m, i
        lines.append(f"- NO complete pass. Longest run from the top of the input: {best} of {n} frames "
                     f"(download index {at}).")
        if 0 <= at and best < n:
            exp = key_src[best]
            seen = key_got[at + best] if at + best < len(key_got) else None
            lines.append(f"- first difference at input frame {best}: expected {exp}, got {seen}")
    if since is not None:
        ok = bool(judged) and all(judged)
        lines.append(f"- judged every pass since {a.all_since}: {sum(judged)} of {len(judged)} within {a.max_gap_ms:g} ms")
    text = "\n".join(lines) + "\n"
    print(text)
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
