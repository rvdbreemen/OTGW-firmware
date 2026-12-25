"""ADR-232 / TASK-1746.1: apply upstream AsyncTCP commit 7befe25 to the pinned 3.4.10 copy.

The registry copy of AsyncTCP 3.4.10 in .pio/libdeps/<env>/AsyncTCP ends tcp_accept() in
`tcp_abort(pcb); return ERR_OK;`, which sends lwIP into a freed pcb. Upstream fixed it in
7befe25 (https://github.com/ESP32Async/AsyncTCP/commit/7befe25a549c71b0fc7794596ba9d21fa6fd9d1f),
not yet in a release. scripts/patch_pio_libs.py calls ensure_patched() before every esp32 build.

TASK-3235 puts a patch of our own on top: the event "connection broken" is reserved when the connection is accepted, so the
web server always hears that a connection is gone, also when there is no memory at that moment.

The file is identified by its sha256 with line endings normalized:
  BASE_SHA256     AsyncTCP v3.4.10 src/AsyncTCP.cpp       -> apply the stored upstream patch
  PATCHED_SHA256  v3.4.10 + 7befe25                        -> apply our patch (a build folder from before TASK-3235)
  FINAL_SHA256    v3.4.10 + 7befe25 + our patch            -> already patched, nothing to do
  anything else   -> PatchError: a changed pin or a moved upstream file must not build unpatched.

Pure Python (no git, no SCons), so tests/test_asynctcp_accept_patch.py can call it directly.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATCH_FILE = HERE / "patches" / "asynctcp-3.4.10-7befe25.patch"
UPSTREAM_COMMIT = "7befe25a549c71b0fc7794596ba9d21fa6fd9d1f"
BASE_SHA256 = "10b7124eea6b9b0b8734d058d480219f81e2663ddfd958eb6be27241bac048da"
PATCHED_SHA256 = "c786989e25a4372d7a0c855910d84a823c1e3a6e011c5b7a052a31214044e4e5"
RESERVE_PATCH_FILE = HERE / "patches" / "asynctcp-3.4.10-error-event-reserve.patch"
FINAL_SHA256 = "37c792a0082340b38e4e51e65b8b6d320cd2d27b50a0edf8da1759c8b8e4e56d"
STAGES = ((BASE_SHA256, PATCH_FILE, PATCHED_SHA256), (PATCHED_SHA256, RESERVE_PATCH_FILE, FINAL_SHA256))


class PatchError(RuntimeError):
    pass


def delete_hint(cpp_path):
    """What the user can do about a library file that no patch knows: the folder to delete, PlatformIO then fetches the library again."""
    return (f"A build of another commit may have patched this file. Delete the folder {Path(cpp_path).parent.parent} and build again. "
            "Does it stop again? Then the pin in platformio.ini or the library itself changed")


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _hunks(patch_text):
    """Yield (old_block, new_block) for each hunk of the single-file unified diff."""
    lines = patch_text.replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        if lines[i].startswith("@@"):
            old, new = [], []
            i += 1
            while i < len(lines) and not lines[i].startswith(("@@", "-- ", "diff ")):
                ln = lines[i]
                if ln.startswith(" ") or ln == "":
                    old.append(ln[1:]); new.append(ln[1:])
                elif ln.startswith("-"):
                    old.append(ln[1:])
                elif ln.startswith("+"):
                    new.append(ln[1:])
                i += 1
            while old and new and old[-1] == "" and new[-1] == "":   # trailing blank padding
                old.pop(); new.pop()
            yield "\n".join(old) + "\n", "\n".join(new) + "\n"
        else:
            i += 1


def apply_patch(text, patch_text):
    """Apply every hunk to text (LF). Each hunk's old block must occur exactly once."""
    for old, new in _hunks(patch_text):
        n = text.count(old)
        if n != 1:
            raise PatchError(f"hunk context found {n} times, expected once")
        text = text.replace(old, new)
    return text


def patched_text(text):
    """text (LF) with every patch that is still missing. Raises PatchError for a text that is not one of the known states."""
    if _sha(text) not in (BASE_SHA256, PATCHED_SHA256, FINAL_SHA256):
        raise PatchError(
            f"neither AsyncTCP 3.4.10 nor 3.4.10 with our patches (sha256 {_sha(text)[:12]})")
    for before, patch_file, after in STAGES:
        if _sha(text) == before:
            text = apply_patch(text, patch_file.read_text(encoding="utf-8"))
            if _sha(text) != after:
                raise PatchError(f"after {patch_file.name} the sha256 is {_sha(text)[:12]}, expected {after[:12]}")
    return text


def ensure_patched(cpp_path):
    """Bring cpp_path to the patched state. Returns 'applied' or 'already'; raises PatchError otherwise."""
    p = Path(cpp_path)
    if not p.is_file():
        raise PatchError(f"{p} not found (is AsyncTCP 3.4.10 still in lib_deps?)")
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    try:
        patched = patched_text(text)
    except PatchError as err:
        raise PatchError(f"{p}: {err}. {delete_hint(p)}: re-check ADR-232 and ADR-397.") from None
    if patched == text:
        return "already"
    p.write_bytes((patched.replace("\n", "\r\n") if crlf else patched).encode("utf-8"))
    return "applied"


def libdeps_cpp(project_dir, pioenv):
    return Path(project_dir) / ".pio" / "libdeps" / pioenv / "AsyncTCP" / "src" / "AsyncTCP.cpp"


if __name__ == "__main__":
    import sys
    print(ensure_patched(sys.argv[1]))
