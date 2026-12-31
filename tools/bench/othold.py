#!/usr/bin/env python3
"""Read the answer of GET /api/v2/debug/othold and apply the decision rule of TASK-3920.

The hold trace (src/OTGW-firmware/OTHoldTrace.h, bench build with -DOTGW_HOLD_TRACE) shows for every OpenTherm frame that went
out late what held it between the moment it was due and the moment it went out. Save each closed window as a file and give the
files a name per arm:

  python tools/bench/othold.py A1=a1.bin A2=a2.bin B1=b1.bin B2=b2.bin D1=d1.bin D2=d2.bin rest1=r1.bin ...

  A = uploads   B = uploads and a settings save every 30 s   C = only the saves   D = A with a pause   rest = no load

The rule was written before the measurement: OTGW-field-data/_comms/task-3920-measurement-plan-20261231.md, section 7.
"""
import struct
import sys
from pathlib import Path

HEAD = struct.Struct("<8sHH10I3I3I4x3Q5I4x" + "8IIIQ" * 4)
REC = struct.Struct("<3IiI7I8H6B2x")
HEAD_NAMES = ("window_ms frames late_frames no_task_frames records records_lost ring_lost uploads pause_ms flash_id").split()
REC_NAMES = ("t_ms gap due_off late freeze_left async_freeze handler call_freeze call shared loop_freeze other_freeze "
             "seq async_run_100us lead_100us step_ms short_freeze_10us freezes "
             "loop_ready loop_blocked step_from step_to handlers calls flags cls").split()
STARTERS = ("loop", "async_tcp", "other")
CLASSES = ("on time", "upload work only", "loop call only", "either one is enough", "both needed", "neither", "undecided")
ON_TIME, UPLOAD, CALL, EITHER, BOTH, NEITHER, UNDECIDED = range(7)
F_ANSWERED, F_NO_START, F_LOST, F_NO_TASK = 1, 2, 4, 8
C_SAVE, C_RESTART = 1, 2
LIMIT_US = 1150000
ROOM_US = 116000           # 1150 ms minus the 1034 ms at which a frame is due without a boiler


def parse(data):
    """One closed window as a dict. Raises ValueError when the bytes are not one whole answer."""
    if len(data) < HEAD.size or data[:8] != b"OTHOLD1\0":
        raise ValueError("not an answer of /api/v2/debug/othold")
    v = HEAD.unpack_from(data)
    if (v[1], v[2]) != (HEAD.size, REC.size):
        raise ValueError(f"sizes {v[1]} and {v[2]}, this script reads {HEAD.size} and {REC.size}")
    w = dict(zip(HEAD_NAMES, v[3:13]))
    w["freeze_n"], w["freeze_max_us"], w["freeze_sum_us"] = (dict(zip(STARTERS, v[a:a + 3])) for a in (13, 16, 19))
    w["short_freezes"], w["loop_ready"], w["loop_blocked"], w["ipc0_us"], w["ipc1_us"] = v[22:27]
    for i, name in enumerate(("late", "due_over", "left", "need")):
        s = v[27 + 11 * i:38 + 11 * i]
        w[name] = {"bins": list(s[:8]), "max_us": s[8], "n": s[9], "sum_us": s[10]}
    if len(data) != HEAD.size + w["records"] * REC.size:
        raise ValueError(f"{len(data)} bytes, expected {HEAD.size + w['records'] * REC.size}")
    w["rows"] = [dict(zip(REC_NAMES, r)) for r in REC.iter_unpack(data[HEAD.size:])]
    return w


def classify(r, run_us=None):
    """The class of a frame from its parts, as otHoldClass() in OTHoldTrace.h. With run_us the upload work is not more than that."""
    if r["gap"] <= LIMIT_US:
        return ON_TIME
    excess = r["gap"] - LIMIT_US
    work, call = r["async_freeze"] + r["handler"], r["call_freeze"] + r["call"]
    if run_us is not None:
        work = min(work, run_us)

    def one(u, c):
        if u >= excess:
            return EITHER if c >= excess else UPLOAD
        return CALL if c >= excess else BOTH if u + c >= excess else NEITHER
    a, b = one(work + r["shared"], call), one(work, call + r["shared"])
    return a if a == b else UNDECIDED


def judge(r):
    """The class that counts. A handler can be open and only wait for the file system lock that a call of the loop holds; then
    async_tcp did not run. So a class that rests on more upload work than async_tcp ran (or on a run time that is not known) is undecided."""
    known = r["lead_100us"] or r["async_run_100us"]
    if r["cls"] not in (UPLOAD, EITHER, BOTH) or (known and classify(r, r["async_run_100us"] * 100) == r["cls"]):
        return r["cls"]
    return UNDECIDED


def shares(w):
    """Number of late frames per class. The frames that are kept for another reason are not late and not counted."""
    n = [0] * len(CLASSES)
    for r in w["rows"]:
        if r["cls"] != ON_TIME:
            n[judge(r)] += 1
    return n


def valid(w):
    """Why this window does not count, or an empty list."""
    bad = []
    if w["records_lost"]:
        bad.append(f"{w['records_lost']} late frames did not fit")
    if w["ring_lost"]:
        bad.append(f"{w['ring_lost']} frames with spans lost")
    if not w["frames"]:
        bad.append("no frames")
    return bad


def rest_ok(w):
    """In a window without load a frame goes out when it is due, and that is about 1034 ms after the last one. If not, "due" is wrong."""
    mean = {k: w[k]["sum_us"] / max(1, w[k]["n"]) for k in ("late", "due_over")}
    return mean["late"] < 10000 and 30000 < mean["due_over"] < 40000 and not w["late_frames"], mean


def decide(runs):
    """The rule of section 7 on the windows by name (A1, A2, B1, ...). Returns lines of text."""
    out = []
    arm = {k: [w for n, w in sorted(runs.items()) if n.startswith(k)] for k in "ABCD"}
    for name, w in sorted(runs.items()):
        for why in valid(w):
            out.append(f"{name} DOES NOT COUNT: {why}")
        if name.startswith("rest"):
            ok, mean = rest_ok(w)
            out.append(f"{name}: due formula {'fits' if ok else 'DOES NOT FIT'} (late {mean['late'] / 1000:.1f} ms, due 1000 + {mean['due_over'] / 1000:.1f} ms, "
                       f"{w['late_frames']} late frames)")
    ab = arm["A"] + arm["B"]
    if ab:
        n = sum(w["no_task_frames"] for w in ab)
        longest = max(max(w["freeze_max_us"].values()) for w in ab)
        if n:
            verdict = "no task and no priority can always hold 1.15 s"
        elif 2 * longest <= ROOM_US:
            verdict = "a freeze that is too long is excluded for this load"
        else:
            verdict = "possible, not seen"
        moved = sum(1 for w in ab for r in w["rows"] if r["flags"] & F_NO_TASK and r["due_off"] > LIMIT_US)
        out.append(f"Can a task of its own always be in time? {n} frames of {sum(w['frames'] for w in ab)} where it cannot ({moved} by a due that moved), "
                   f"longest freeze {longest / 1000:.1f} ms: {verdict}")
    if arm["A"]:
        part = []
        for w in arm["A"]:
            s = shares(w)
            part.append(100.0 * (s[UPLOAD] + s[EITHER]) / max(1, sum(s)))
        out.append(f"Is the upload work the cause? {', '.join(f'{p:.0f} %' for p in part)} of the late frames of A: "
                   + ("shown" if len(part) >= 2 and min(part) >= 80 else "mixed" if len(part) >= 2 else "one run, not enough"))
        rest = [100.0 * shares(w)[NEITHER] / max(1, sum(shares(w))) for w in arm["A"]]
        out.append(f"Unexplained: {', '.join(f'{p:.0f} %' for p in rest)} of the late frames of A"
                   + (": first look at async_tcp outside the handlers (async_run), then at the sender" if max(rest) > 20 else ""))
    if arm["B"]:
        need = [sum(1 for r in w["rows"] if judge(r) in (CALL, BOTH) and r["calls"] & C_SAVE) for w in arm["B"]]
        out.append(f"Is the settings save the second cause? Needed for {', '.join(map(str, need))} late frames of B: "
                   + ("shown" if len(need) >= 2 and min(need) > 0 else "not shown"))
    if arm["D"]:
        late = [w["late_frames"] for w in arm["D"]]
        out.append(f"Is a pause enough? {', '.join(map(str, late))} late frames in D: " + ("yes" if len(late) >= 2 and not any(late) else "no"))
    return out


def show(name, w):
    s = shares(w)
    up = f", {100.0 * w['late_frames'] / w['uploads']:.1f} per 100 uploads" if w["uploads"] else ""
    fz = ", ".join(f"{k} {w['freeze_n'][k]} (sum {w['freeze_sum_us'][k] / 1000:.0f} ms, longest {w['freeze_max_us'][k] / 1000:.1f} ms)" for k in STARTERS)
    print(f"{name}: {w['window_ms'] / 1000:.0f} s, {w['frames']} frames, {w['uploads']} uploads, {w['late_frames']} late{up}, pause {w['pause_ms']} ms, flash 0x{w['flash_id']:06x}")
    print(f"  freezes: {fz}; {w['short_freezes']} under 1 ms; loop ready at {w['loop_ready']}, blocked at {w['loop_blocked']}")
    print(f"  check on the clock: {sum(w['freeze_sum_us'].values()) / 1000:.0f} ms frozen, the other core was held for "
          f"{w['ipc0_us'] / 1000:.0f} ms (core 0) and {w['ipc1_us'] / 1000:.0f} ms (core 1)")
    print("  late frames: " + ", ".join(f"{c} {n}" for c, n in zip(CLASSES[1:], s[1:])))
    late = [r for r in w["rows"] if r["cls"] != ON_TIME]
    if late:
        waited = sum(1 for r in late if judge(r) != r["cls"])
        ready, blocked = sum(r["loop_ready"] for r in late), sum(r["loop_blocked"] for r in late)
        parts = {k: sum(r[k] for r in late) / 1000 for k in ("async_freeze", "handler", "call_freeze", "call", "shared", "loop_freeze", "other_freeze")}
        total = sum(r["late"] for r in late) / 1000
        print(f"  their time from due to sent: {total:.0f} ms = " + ", ".join(f"{k} {v:.0f}" for k, v in parts.items())
              + f", none of these {total - sum(parts.values()):.0f}")
        print(f"  the loop at the freezes of these frames: ready {ready}, blocked {blocked} (it waits, for the file system lock for example); "
              f"{waited} frames undecided because async_tcp did not run as long as its handler was open")
    for k, what in (("late", "due to sent"), ("due_over", "due after the first 1000 ms"), ("left", "freeze left at due"), ("need", "those two together")):
        print(f"  {what}: longest {w[k]['max_us'] / 1000:.1f} ms, bins <1 <5 <20 <50 <100 <150 <500 more: {w[k]['bins']}")


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help") or not all("=" in a for a in argv[1:]):
        print(__doc__)
        return 2
    runs = {}
    for a in argv[1:]:
        name, path = a.split("=", 1)
        runs[name] = parse(Path(path).read_bytes())
        show(name, runs[name])
    print("\n".join(["", *decide(runs)]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
