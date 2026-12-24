"""ADR-393 / TASK-3235: the web server refuses a new connection when there is no memory for its request object.

The accept function in .pio/libdeps/<env>/ESPAsyncWebServer/src/WebServer.cpp:50 makes an AsyncWebServerRequest with a normal new. On
an exhausted heap that raises std::bad_alloc, nothing catches it, and the unit restarts (bench .76, beta.527, 2026-12-03 22:39). The
stored patch changes that one line to new (std::nothrow), so the null check right after it works: it breaks the connection off and
deletes the client. src/OTGW-firmware/nothrowNew.cpp makes new (std::nothrow) really return null, and the patch of TASK-3235 in
scripts/asynctcp_patch.py removes the error event that abort() leaves behind for the deleted client.

scripts/patch_pio_libs.py calls ensure_patched() before every esp32 build, in the way of scripts/asynctcp_patch.py (ADR-232).
The file is identified by its sha256 with line endings normalized:
  BASE_SHA256     ESPAsyncWebServer 3.11.2 src/WebServer.cpp -> apply the stored patch
  PATCHED_SHA256  3.11.2 + this patch                        -> already patched, nothing to do
  anything else   -> PatchError: a changed pin or a moved upstream file must not build unpatched.

Pure Python (no git, no SCons), so tests/test_espasyncws_accept_patch.py can call it directly.
"""
from pathlib import Path

import asynctcp_patch as _base   # the hunk reader, the sha helper and PatchError of ADR-232

HERE = Path(__file__).resolve().parent
PATCH_FILE = HERE / "patches" / "espasyncwebserver-3.11.2-accept-nothrow.patch"
BASE_SHA256 = "296d916bf2d4704aefb392353526c5e84395f44c69e4722d55ed74fab12b1c89"
PATCHED_SHA256 = "65752af3ee228ad14aa045d29c07f1fcc3b0a133018e2f7fd38b972266f9b350"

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
            f"{p}: neither ESPAsyncWebServer 3.11.2 nor 3.11.2 with our accept patch (sha256 {h[:12]}). "
            f"{_base.delete_hint(p)}: re-check ADR-393.")
    patched = apply_patch(text, Path(patch_file).read_text(encoding="utf-8"))
    if _base._sha(patched) != PATCHED_SHA256:
        raise PatchError(f"patched {p} has sha256 {_base._sha(patched)[:12]}, expected {PATCHED_SHA256[:12]}")
    p.write_bytes((patched.replace("\n", "\r\n") if crlf else patched).encode("utf-8"))
    return "applied"


def libdeps_cpp(project_dir, pioenv):
    return Path(project_dir) / ".pio" / "libdeps" / pioenv / "ESPAsyncWebServer" / "src" / "WebServer.cpp"


if __name__ == "__main__":
    import sys
    print(ensure_patched(sys.argv[1]))
