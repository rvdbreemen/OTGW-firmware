"""ADR-301 / TASK-3119: give ESPAsyncWebServer 3.11.2 a mutex that cannot fail to be created.

The registry copy of ESPAsyncWebServer 3.11.2 in .pio/libdeps/<env>/ESPAsyncWebServer declares
`typedef std::recursive_mutex mutex_type;` (src/ESPAsyncWebServer.h). On this toolchain that mutex is created by
pthread_mutex_init() (a malloc plus an RTOS semaphore), libstdc++ ignores a failure, and the first lock() of a mutex whose
creation failed panics async_tcp (bench 2026-11-27, TASK-3119). The stored patch replaces the typedef with a recursive
mutex whose semaphore lives in a static buffer inside the object (no heap, cannot fail).
scripts/patch_pio_libs.py calls ensure_patched() before every esp32 build, the same way as scripts/asynctcp_patch.py (ADR-232).

The file is identified by its sha256 with line endings normalized:
  BASE_SHA256     ESPAsyncWebServer 3.11.2 src/ESPAsyncWebServer.h  -> apply the stored patch
  PATCHED_SHA256  3.11.2 + this patch                               -> already patched, nothing to do
  anything else   -> PatchError: a changed pin or a moved upstream file must not build unpatched.

Pure Python (no git, no SCons), so tests/test_espasyncws_mutex_patch.py can call it directly.
"""
from pathlib import Path

import asynctcp_patch as _base   # the hunk reader, the sha helper and PatchError of ADR-232

HERE = Path(__file__).resolve().parent
PATCH_FILE = HERE / "patches" / "espasyncwebserver-3.11.2-static-mutex.patch"
BASE_SHA256 = "84363c2492238a265e27506b29d2c02be6e34bedf5eda3c0fd05e666e9cf3113"
PATCHED_SHA256 = "d9f06b9c38b4ec5b7a457a4e486d4d56f342ea9193fa6a6d05c8a90ecde6e86f"

PatchError = _base.PatchError


def apply_patch(text, patch_text):
    return _base.apply_patch(text, patch_text)


def ensure_patched(h_path, patch_file=PATCH_FILE):
    """Bring h_path to the patched state. Returns 'applied' or 'already'; raises PatchError otherwise."""
    p = Path(h_path)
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
            f"{p} is neither ESPAsyncWebServer 3.11.2 nor 3.11.2 + the ADR-301 patch (sha256 {h[:12]}): "
            "the pin or upstream moved; re-check ADR-301 before building")
    patched = apply_patch(text, Path(patch_file).read_text(encoding="utf-8"))
    if _base._sha(patched) != PATCHED_SHA256:
        raise PatchError(f"patched {p} has sha256 {_base._sha(patched)[:12]}, expected {PATCHED_SHA256[:12]}")
    p.write_bytes((patched.replace("\n", "\r\n") if crlf else patched).encode("utf-8"))
    return "applied"


def libdeps_h(project_dir, pioenv):
    return Path(project_dir) / ".pio" / "libdeps" / pioenv / "ESPAsyncWebServer" / "src" / "ESPAsyncWebServer.h"


if __name__ == "__main__":
    import sys
    print(ensure_patched(sys.argv[1]))
