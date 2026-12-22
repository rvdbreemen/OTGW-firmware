#!/usr/bin/env python3
"""The code graph of src/, always fresh (TASK-3678): the one way to use graphify in this repository.

  python scripts/graph.py affected <function>        who calls or uses it (add --depth 2 for one step further)
  python scripts/graph.py explain <function>         the node, what it calls and what calls it
  python scripts/graph.py path <A> <B>               how A reaches B
  python scripts/graph.py query "<question>"         the part of the graph around a question
  python scripts/graph.py god-nodes                  the most connected functions
  python scripts/graph.py refresh | status | usage   rebuild now | is it fresh | who used it, per day

Why a wrapper. Until 2026-12-22 the instructions said `graphify update src`, which writes src/graphify-out/ (ignored by git), while the
queries read the tracked graphify-out/ of 2026-07-26: no refresh ever reached a reader. The installed graphify also skipped every .ino
file, so the graph held none of the firmware's own functions. This script rebuilds the graph when a file under src/ changed (about 5
seconds, no model tokens), fails when an .ino file is missing from it, and passes the question on to graphify.

The graph is not tracked by git: it is made from src/ in the worktree you are in. It is a map, not proof: a call through a macro, a
function pointer or a string is not in it. Read the lines it names, and use git grep for a claim of "never" or "only".

Install: uv tool install "graphifyy>=0.9.132"   (or pip install the same). Older versions do not read .ino files.
"""
import collections
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_VERSION = (0, 9, 132)
PASS_ON = ("affected", "explain", "path", "query", "god-nodes")


class GraphError(Exception):
    pass


def out_dir(root):
    return root / "src" / "graphify-out"


def fingerprint(root, version):
    """Changes when a file under src/ is added, removed or written, and when graphify itself changes."""
    h = hashlib.sha256(repr(version).encode())
    skip = str(out_dir(root))
    for folder, dirs, files in os.walk(root / "src"):
        dirs[:] = sorted(d for d in dirs if d != ".git" and os.path.join(folder, d) != skip)
        for name in sorted(files):
            p = os.path.join(folder, name)
            st = os.stat(p)
            h.update(f"{os.path.relpath(p, root)}|{st.st_size}|{st.st_mtime_ns}\n".encode())
    return h.hexdigest()


def find_graphify():
    """(command, version) of the first graphify that is new enough. OTGW_GRAPHIFY names another command (tests)."""
    seen = []
    named = os.environ.get("OTGW_GRAPHIFY")
    if named:
        cands = [json.loads(named)]
    else:
        cands = [[p] for p in [shutil.which("graphify")] if p] + [[sys.executable, "-m", "graphify"]]
    for cmd in cands:
        try:
            p = subprocess.run([*cmd, "--version"], capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            continue
        m = re.search(r"(\d+)\.(\d+)\.(\d+)", p.stdout)
        if p.returncode != 0 or not m:
            continue
        version = tuple(int(x) for x in m.groups())
        if version >= MIN_VERSION:
            return cmd, version
        seen.append(m.group(0))
    need = ".".join(map(str, MIN_VERSION))
    raise GraphError((f"graphify {', '.join(seen)} is too old (it skips .ino files)" if seen else "graphify is not installed")
                     + f": run  uv tool install --upgrade \"graphifyy>={need}\"  (or pip install). Until then use git grep.")


def missing_ino(root):
    graph = json.loads((out_dir(root) / "graph.json").read_text(encoding="utf-8"))
    have = {str(n.get("source_file") or "").replace("\\", "/").rsplit("/", 1)[-1] for n in graph.get("nodes", [])}
    return sorted(p.name for p in (root / "src").rglob("*.ino") if "graphify-out" not in p.parts and p.name not in have)


def is_fresh(root, mark):
    try:
        return json.loads((out_dir(root) / "otgw_stamp.json").read_text(encoding="utf-8"))["fingerprint"] == mark \
            and (out_dir(root) / "graph.json").is_file()
    except (OSError, ValueError, KeyError):
        return False


def refresh(root, cmd, version, force=False):
    """Rebuild when src/ changed. Returns True when it rebuilt."""
    mark = fingerprint(root, version)
    if not force and is_fresh(root, mark):
        return False
    p = subprocess.run([*cmd, "update", "src", "--force"], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0 or not (out_dir(root) / "graph.json").is_file():
        raise GraphError("graphify update src failed: " + (p.stderr or p.stdout).strip()[-600:])
    gone = missing_ino(root)
    if gone:
        raise GraphError(f"the graph holds nothing of {len(gone)} .ino file(s) ({', '.join(gone[:5])}): it must not be used")
    stamp = {"fingerprint": mark, "built": datetime.datetime.now().isoformat(timespec="seconds"), "graphify": ".".join(map(str, version))}
    (out_dir(root) / "otgw_stamp.json").write_text(json.dumps(stamp), encoding="utf-8")
    return True


def usage_file():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return Path(os.environ.get("OTGW_GRAPH_USAGE") or Path(base) / "OTGW-build" / "graph-usage.tsv")


def note_use(root, args):
    """One line per question, so that it can be seen whether the graph is used. Best effort."""
    try:
        f = usage_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, "a", encoding="utf-8", newline="\n") as h:
            h.write("\t".join([datetime.datetime.now().isoformat(timespec="seconds"), root.name, *(" ".join(a.split()) for a in args)]) + "\n")
    except OSError:
        pass


def show_usage():
    f = usage_file()
    if not f.is_file():
        print("no recorded use yet")
        return 0
    days = collections.defaultdict(collections.Counter)
    for line in f.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) >= 3:
            days[parts[0][:10]][parts[2]] += 1
    for day in sorted(days)[-30:]:
        print(day, sum(days[day].values()), ", ".join(f"{k} {v}" for k, v in days[day].most_common()))
    return 0


def main(argv=None, root=ROOT):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help") or argv[0] not in (*PASS_ON, "refresh", "status", "usage"):
        print(__doc__)
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    if argv[0] == "usage":
        return show_usage()
    try:
        cmd, version = find_graphify()
        if argv[0] == "status":
            fresh = is_fresh(root, fingerprint(root, version))
            print("fresh" if fresh else "stale: the next question rebuilds it")
            return 0 if fresh else 1
        if refresh(root, cmd, version, force=argv[0] == "refresh"):
            print("[graph] rebuilt from src/", file=sys.stderr)
        if argv[0] == "refresh":
            return 0
    except GraphError as e:
        print(f"[graph] {e}", file=sys.stderr)
        return 1
    note_use(root, argv)
    sys.stdout.flush()
    return subprocess.run([*cmd, *argv, "--graph", str(out_dir(root) / "graph.json")], cwd=root).returncode


if __name__ == "__main__":
    sys.exit(main())
