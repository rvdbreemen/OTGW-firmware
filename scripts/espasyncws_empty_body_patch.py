"""TASK-4054: the web server sends an answer without content at once.

AsyncBasicResponse::write_send_buffs() in .pio/libdeps/<env>/ESPAsyncWebServer/src/WebResponses.cpp queues the header with add() and
then calls write() for the content. With a length of 0, AsyncClient::write() returns before its send(), so the header of a 204, 303, 304
or 507 waited until a timer of lwIP sent it: up to 500 ms (unit 2, 2027-01-01, 67 of 172 uploads more than 250 ms late). The stored
patch adds that one send(), once per answer: each send() also sets the time from which the limit of 5 s of ADR-189 counts.

scripts/patch_pio_libs.py calls ensure_patched() before every esp32 build, in the way of scripts/asynctcp_patch.py (ADR-232).
The file is identified by its sha256 with line endings normalized:
  BASE_SHA256     ESPAsyncWebServer 3.11.2 src/WebResponses.cpp -> apply the stored patch
  PATCHED_SHA256  3.11.2 + this patch                           -> already patched, nothing to do
  anything else   -> PatchError: a changed pin or a moved upstream file must not build unpatched.
A release after 3.12.1 has the repair itself: drop this patch when the pin moves there.

Pure Python (no git, no SCons), so tests/test_espasyncws_empty_body_patch.py can call it directly.
"""
from pathlib import Path

import asynctcp_patch as _base   # the hunk reader, the sha helper and PatchError of ADR-232

HERE = Path(__file__).resolve().parent
PATCH_FILE = HERE / "patches" / "espasyncwebserver-3.11.2-empty-body-send.patch"
BASE_SHA256 = "12055aa687cd0f6f719b65057c7a1d203baf6f0ef88e96b3fb4909ac68d0e6f8"
PATCHED_SHA256 = "4d18e65338b72f5738df3cbfc70257d7f680e47f1ec8a3eb48c93c2629ba033c"

PatchError = _base.PatchError


def apply_patch(text, patch_text):
    return _base.apply_patch(text, patch_text)


def ensure_patched(cpp_path, patch_file=PATCH_FILE):
    """Bring cpp_path to the patched state. Returns 'applied' or 'already'; raises PatchError otherwise."""
    p = Path(cpp_path)
    if not p.is_file():
        raise PatchError(f"{p} not found (is ESPAsyncWebServer 3.11.2 still in lib_deps?)")
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    h = _base._sha(text)
    if h == PATCHED_SHA256:
        return "already"
    if h != BASE_SHA256:
        raise PatchError(
            f"{p}: neither ESPAsyncWebServer 3.11.2 nor 3.11.2 with our patch for empty answers (sha256 {h[:12]}). "
            f"{_base.delete_hint(p)}: re-check TASK-4054.")
    patched = apply_patch(text, Path(patch_file).read_text(encoding="utf-8"))
    if _base._sha(patched) != PATCHED_SHA256:
        raise PatchError(f"patched {p} has sha256 {_base._sha(patched)[:12]}, expected {PATCHED_SHA256[:12]}")
    p.write_bytes((patched.replace("\n", "\r\n") if crlf else patched).encode("utf-8"))
    return "applied"


def libdeps_cpp(project_dir, pioenv):
    return Path(project_dir) / ".pio" / "libdeps" / pioenv / "ESPAsyncWebServer" / "src" / "WebResponses.cpp"


if __name__ == "__main__":
    import sys
    print(ensure_patched(sys.argv[1]))
