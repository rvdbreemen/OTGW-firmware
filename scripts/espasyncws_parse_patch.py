"""TASK-3285: refuse a connection in the ESPAsyncWebServer 3.11.2 request parse while the largest free heap block is under a floor.

The request parse in .pio/libdeps/<env>/ESPAsyncWebServer/src/WebRequest.cpp allocates one std::list node per header and per
parameter with a plain new. On an exhausted heap that throws std::bad_alloc; the exception object cannot be allocated either, so
std::terminate reboots the unit from the async_tcp task (bench .76, beta.563, 2026-12-05 09:12:47: terminate <- __cxa_allocate_exception
<- operator new <- list<AsyncWebHeader>::emplace_back <- _parseReqHeader). A try/catch around the parse cannot help there, the abort
happens before any catch block runs. The stored patch therefore checks the heap BEFORE the parse allocates: while the parse state is
before the body and ESP.getMaxAllocHeap() is under OTGW_ASYNCWS_PARSE_MIN_BLOCK (2048 B), it counts otgw_asyncws_parse_refused and
aborts the client. A body in progress (an upload) is never cut.

scripts/patch_pio_libs.py calls ensure_patched() before every esp32 build, in the way of scripts/asynctcp_patch.py (ADR-232).
The file is identified by its sha256 with line endings normalized:
  BASE_SHA256     ESPAsyncWebServer 3.11.2 src/WebRequest.cpp -> apply the stored patch
  PATCHED_SHA256  3.11.2 + this patch                        -> already patched, nothing to do
  anything else   -> PatchError: a changed pin or a moved upstream file must not build unpatched.

Pure Python (no git, no SCons), so tests/test_espasyncws_parse_heap_floor.py can call it directly.
"""
from pathlib import Path

import asynctcp_patch as _base   # the hunk reader, the sha helper and PatchError of ADR-232

HERE = Path(__file__).resolve().parent
PATCH_FILE = HERE / "patches" / "espasyncwebserver-3.11.2-parse-heap-floor.patch"
BASE_SHA256 = "3cee4e3d367a3cfcebff59eca211533c38b9ce4bc1b91be669feb81a77a28423"
PATCHED_SHA256 = "53d03e696f5652c6d342447d15d84a032c50bc01bd27915c2d19e8074aea8b27"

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
            f"{p} is neither ESPAsyncWebServer 3.11.2 nor 3.11.2 + the parse heap floor patch (sha256 {h[:12]}): "
            "the pin or upstream moved; re-check TASK-3285 before building")
    patched = apply_patch(text, Path(patch_file).read_text(encoding="utf-8"))
    if _base._sha(patched) != PATCHED_SHA256:
        raise PatchError(f"patched {p} has sha256 {_base._sha(patched)[:12]}, expected {PATCHED_SHA256[:12]}")
    p.write_bytes((patched.replace("\n", "\r\n") if crlf else patched).encode("utf-8"))
    return "applied"


def libdeps_cpp(project_dir, pioenv):
    return Path(project_dir) / ".pio" / "libdeps" / pioenv / "ESPAsyncWebServer" / "src" / "WebRequest.cpp"


if __name__ == "__main__":
    import sys
    print(ensure_patched(sys.argv[1]))
