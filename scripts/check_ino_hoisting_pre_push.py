#!/usr/bin/env python3
"""Pre-push: run tests/test_ino_prototype_hoisting.py when the push changes an .ino or .h of the firmware (TASK-3494).

Incident: the first esp32-combo build of TASK-3429 failed on an Arduino prototype hoist (a function with a parameter
or return type that an .ino declares after the first function). The test that catches it existed since TASK-1885
but nothing ran it: the lane picked its tests by "files that read restAPI.ino", and no hook called it.

For every pushed branch ref (deletes, tags, `main` and `release/*` are skipped, like check_prerelease_bump.py) that
changes a file src/OTGW-firmware/*.ino or *.h in the range remote-old-tip..pushed-tip, the check exports
src/OTGW-firmware of the PUSHED commit (not the working tree) and runs the test against that copy
(OTGW_FW_DIR). A push without such a file does not run it. A new remote branch is compared with origin/dev.

Bypass in the hook (maintainer only, not named in the refusal): OTGW_HOISTING_HOOK_DISABLE=1.
Usage: check_ino_hoisting_pre_push.py [--root DIR]   (ref lines on stdin: <local ref> <local sha> <remote ref> <remote sha>)
Exit 0 = nothing to check or all fine, 1 = the test failed for a pushed tip.
"""
import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ZERO = "0" * 40
TOUCH = re.compile(r"^src/OTGW-firmware/[^/]+\.(?:ino|h)$")
SKIP_REFS = re.compile(r"^refs/heads/(?:main|release/.*)$")


def git(root, *args, binary=False):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True)
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def base_of(root, remote_sha, local_sha):
    if remote_sha != ZERO:
        return remote_sha
    mb = git(root, "merge-base", "origin/dev", local_sha).strip()
    return mb or None


def pushed_files(root, base, local_sha):
    return [f for f in git(root, "diff", "--name-only", f"{base}..{local_sha}").splitlines() if TOUCH.match(f)]


def check_tip(root, local_sha):
    """Run the test against src/OTGW-firmware of local_sha. Returns (ok, output)."""
    test = Path(root) / "tests" / "test_ino_prototype_hoisting.py"
    if not test.is_file():
        return True, "tests/test_ino_prototype_hoisting.py missing; check skipped"
    data = git(root, "archive", "--format=tar", local_sha, "src/OTGW-firmware", binary=True)
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(data)) as tf:
            try:
                tf.extractall(tmp, filter="data")
            except TypeError:                       # Python before 3.12 has no filter argument
                tf.extractall(tmp)
        env = dict(os.environ, OTGW_FW_DIR=str(Path(tmp, "src", "OTGW-firmware")))
        r = subprocess.run([sys.executable, "-I", str(test)], cwd=root, env=env, capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr)


def main(argv):
    root = "."
    if "--root" in argv:
        root = argv[argv.index("--root") + 1]
    rc = 0
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if len(parts) != 4:
            continue
        _lref, local_sha, remote_ref, remote_sha = parts
        if local_sha == ZERO or not remote_ref.startswith("refs/heads/") or SKIP_REFS.match(remote_ref):
            continue
        base = base_of(root, remote_sha, local_sha)
        if not base:
            print("[ino-hoisting] warning: no base to compare with (origin/dev not fetched); check skipped", file=sys.stderr)
            continue
        touched = pushed_files(root, base, local_sha)
        if not touched:
            continue
        ok, out = check_tip(root, local_sha)
        if not ok:
            rc = 1
            print(f"[ino-hoisting] refused: {local_sha[:9]} changes {', '.join(touched[:4])}"
                  f"{' ...' if len(touched) > 4 else ''} and tests/test_ino_prototype_hoisting.py fails.\n"
                  "A function whose parameter or return type is declared later in an .ino needs a declaration of its own before its definition\n"
                  "(the Arduino builder hoists a prototype above the type otherwise). Test output:", file=sys.stderr)
            print("\n".join(l for l in out.splitlines() if "uses" in l or "FAIL" in l)[:1500], file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
