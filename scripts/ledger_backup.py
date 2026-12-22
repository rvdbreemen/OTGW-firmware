#!/usr/bin/env python3
"""A second copy of the build ledgers (TASK-3683). They are the only proof behind every public beta and lived on one disk.

  python scripts/ledger_backup.py                    copy every new or changed ledger, compare by sha256
  python scripts/ledger_backup.py --verify           copy nothing: is every ledger there, and equal?
  python scripts/ledger_backup.py --restore <build>  copy one ledger back into a new folder next to the ledgers (_restored/)

Where to: env OTGW_LEDGER_BACKUP_DIR, else the first line of <ledger directory>/_backup_dir.txt. The place is not in this repository,
because it names a private machine. beta_publish.py runs this after every publish.

Nothing is ever deleted at the destination: an archived ledger keeps its copy. A ledger with fewer Log rows than its copy is
not copied over it (the log is append-only, so it is damaged or cut): the run says so and exits 1.
"""
import argparse
import hashlib
import importlib.util
import os
import shutil
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("buildledger", Path(__file__).resolve().parent / "buildledger.py")
BL = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BL)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def destination(src):
    named = os.environ.get("OTGW_LEDGER_BACKUP_DIR", "").strip()
    note = src / "_backup_dir.txt"
    if not named and note.is_file():
        named = (note.read_text(encoding="utf-8-sig").splitlines() or [""])[0].strip()
    return Path(named) if named else None


def ledgers(src):
    """name -> file. An archived ledger has the same name as before, so its copy stays the same file."""
    out = {}
    for p in [*sorted((src / "archive").rglob("*.md")), *sorted(src.glob("*.md"))]:
        out[p.name] = p
    if (src / BL.LABELS_FILE).is_file():
        out[BL.LABELS_FILE] = src / BL.LABELS_FILE
    return out


def lost_rows(new, old):
    """True when old has Log rows, or the Log itself, that new has not. The STATUS block may shrink."""
    if len(BL.read_rows(new)) < len(BL.read_rows(old)):
        return True
    return "## Log" in old.read_text(encoding="utf-8", errors="replace") and "## Log" not in new.read_text(encoding="utf-8", errors="replace")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--restore", metavar="BUILD")
    a = ap.parse_args(argv)
    src = Path(BL.ledger_dir())
    dest = destination(src)
    if dest is None:
        print("ledger backup: no destination. Set OTGW_LEDGER_BACKUP_DIR or write the folder into _backup_dir.txt next to the ledgers", file=sys.stderr)
        return 2
    if not dest.is_dir():
        print(f"ledger backup: {dest} is not reachable", file=sys.stderr)
        return 2
    if a.restore:
        found = sorted(p for p in dest.glob(f"{a.restore}*.md") if p.stem == a.restore or p.stem.startswith(a.restore + "+"))
        if len(found) != 1:
            print(f"ledger backup: {len(found)} copies match {a.restore}: {', '.join(p.name for p in found) or 'none'}", file=sys.stderr)
            return 1
        back = src / "_restored" / found[0].name
        back.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(found[0], back)
        ok = sha(back) == sha(found[0])
        print(f"ledger backup: {found[0].name} restored to {back.parent.name}/, sha256 {'equal' if ok else 'DIFFERS'}")
        return 0 if ok else 1
    copied, same, bad = 0, 0, []
    all_ = ledgers(src)
    for name, p in all_.items():
        q = dest / name
        if q.is_file() and sha(q) == sha(p):
            same += 1
            continue
        if a.verify:
            bad.append(f"{name} {'differs' if q.is_file() else 'is missing'}")
            continue
        if q.is_file() and name != BL.LABELS_FILE and lost_rows(p, q):
            bad.append(f"{name} has fewer Log rows than its copy, not copied")
            continue
        try:
            tmp = dest / (name + ".part")
            shutil.copyfile(p, tmp)
            if sha(tmp) != sha(p):
                raise OSError("the copy differs")
            os.replace(tmp, q)
            copied += 1
        except OSError as e:
            bad.append(f"{name}: {e}")
    for b in bad:
        print("ledger backup: " + b, file=sys.stderr)
    print(f"ledger backup: {len(all_)} files, {copied} copied, {same} already equal, {len(bad)} problem(s)")
    return 1 if bad or not all_ else 0


if __name__ == "__main__":
    sys.exit(main())
