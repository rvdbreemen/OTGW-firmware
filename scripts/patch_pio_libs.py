"""
PlatformIO pre-build script: fix tool paths for the ESP32-S3 build.

Patch 3 — ESP32 mklittlefs PATH (pioarduino platform):
  The pioarduino ESP32 platform installs tool-mklittlefs 3.2.0 from its own
  registry, so the package directory has a src-xxx hash suffix and is NOT
  the canonical tool-mklittlefs directory. PlatformIO's SCons builder calls
  mklittlefs as a bare command name, relying on PATH. If the versioned
  package dir is not on PATH, buildfs fails with "not recognized". We prepend
  the directory that actually contains mklittlefs.exe so buildfs finds it.

Patch 4 — AsyncTCP 3.4.10 + upstream 7befe25 (ADR-232):
  Applies the stored upstream fix to the libdeps AsyncTCP.cpp (tcp_accept returns
  ERR_ABRT after tcp_abort) through scripts/asynctcp_patch.py, hash-checked; the
  build stops when the file is neither 3.4.10 nor already patched. A second patch in
  the same file reserves the event "connection broken" (TASK-3235).

Patch 7: ESPAsyncWebServer 3.11.2 static recursive mutex (ADR-301):
  Replaces `typedef std::recursive_mutex mutex_type` in the libdeps ESPAsyncWebServer.h with a mutex whose
  RTOS semaphore lives in the object (no heap, cannot fail to be created) through scripts/espasyncws_patch.py,
  hash-checked like patch 4. Source: 3.11.2 src/ESPAsyncWebServer.h:256-264 (the typedef), src/AsyncWebSocket.cpp:998-1005 (the new
  /ws client that holds one). Upstream status (2026-12-26): v3.12.1 and main still use std::recursive_mutex, no report of it.
"""

Import("env")  # noqa: F821  (SCons variable injected by PlatformIO)
import os

# --- Patch 3: ESP32 mklittlefs PATH fix (pioarduino platform) -----------------
# The pioarduino platform installs tool-mklittlefs 3.2.0 with a src-xxx hash
# suffix in the directory name.  PlatformIO's SCons builder calls mklittlefs
# as a bare name so it relies on PATH, but the versioned package dir is never
# added.  We prepend it here so `pio run -t buildfs` can find mklittlefs.exe.
# There can be multiple tool-mklittlefs packages; scan all of them (including
# versioned src-xxx dirs) for the one that actually contains mklittlefs.exe.
# Applies to every ESP32-S3 env on the pioarduino platform: esp32, esp32-classic,
# and esp32-combo, which extend esp32 and need the same mklittlefs on PATH for
# `-t buildfs`. startswith("esp32") matches all three.
if env.get("PIOENV", "").startswith("esp32"):
    packages_dir = env["PROJECT_PACKAGES_DIR"]
    mklittlefs_found = False
    for entry in sorted(os.listdir(packages_dir)):
        if entry.startswith("tool-mklittlefs"):
            candidate = os.path.join(packages_dir, entry)
            exe = os.path.join(candidate, "mklittlefs.exe")
            if os.path.isfile(exe):
                env.PrependENVPath("PATH", candidate)
                print(f"patch_pio_libs: ESP32 mklittlefs PATH: added {candidate}")
                mklittlefs_found = True
                break
    if not mklittlefs_found:
        print("patch_pio_libs: ESP32 mklittlefs PATH: mklittlefs.exe not found in any tool-mklittlefs* package")

# --- Patch 4: AsyncTCP 3.4.10 + upstream 7befe25 (ADR-232, TASK-1746.1) -------
# tcp_accept() in the pinned 3.4.10 returns ERR_OK after tcp_abort(), which sends
# lwIP into a freed pcb. scripts/asynctcp_patch.py applies the stored upstream
# commit to the libdeps copy and stops the build when the file is neither 3.4.10
# nor already patched, so a moved pin can never build unpatched.
if env.get("PIOENV", "").startswith("esp32"):
    import sys
    sys.path.insert(0, os.path.join(env["PROJECT_DIR"], "scripts"))
    import asynctcp_patch
    _cpp = asynctcp_patch.libdeps_cpp(env["PROJECT_DIR"], env["PIOENV"])
    try:
        _state = asynctcp_patch.ensure_patched(_cpp)
        print(f"patch_pio_libs: AsyncTCP 7befe25 (ADR-232) and error event reserve (TASK-3235): {_state}")
    except asynctcp_patch.PatchError as _err:
        print(f"patch_pio_libs: AsyncTCP 7befe25 (ADR-232) and error event reserve (TASK-3235): FAILED: {_err}")
        env.Exit(1)

# --- Patch 5: ESPAsyncWebServer 3.11.2 request parse refuses on a low heap (TASK-3285) ---
# The request parse in WebRequest.cpp allocates list nodes with a plain new; on an exhausted heap the bad_alloc exception object
# cannot be allocated either and std::terminate reboots the unit from async_tcp. scripts/espasyncws_parse_patch.py makes
# _onData() abort the connection while the largest free block is under a floor, before the parse allocates; hash-checked like
# Patch 4: the build stops when the file is neither 3.11.2 nor already patched.
if env.get("PIOENV", "").startswith("esp32"):
    import espasyncws_parse_patch
    _pcpp = espasyncws_parse_patch.libdeps_cpp(env["PROJECT_DIR"], env["PIOENV"])
    try:
        _pstate = espasyncws_parse_patch.ensure_patched(_pcpp)
        print(f"patch_pio_libs: ESPAsyncWebServer parse heap floor (TASK-3285): {_pstate}")
    except espasyncws_parse_patch.PatchError as _perr:
        print(f"patch_pio_libs: ESPAsyncWebServer parse heap floor (TASK-3285): FAILED: {_perr}")
        env.Exit(1)

# --- Patch 6: ESPAsyncWebServer 3.11.2 refuses a connection when there is no memory for the request object (ADR-393, TASK-3235) ---
if env.get("PIOENV", "").startswith("esp32"):
    import espasyncws_accept_patch
    _acpp = espasyncws_accept_patch.libdeps_cpp(env["PROJECT_DIR"], env["PIOENV"])
    try:
        _astate = espasyncws_accept_patch.ensure_patched(_acpp)
        print(f"patch_pio_libs: ESPAsyncWebServer accept nothrow (ADR-393): {_astate}")
    except espasyncws_accept_patch.PatchError as _aerr:
        print(f"patch_pio_libs: ESPAsyncWebServer accept nothrow (ADR-393): FAILED: {_aerr}")
        env.Exit(1)

# --- Patch 7: ESPAsyncWebServer 3.11.2 static recursive mutex (ADR-301) ---
# At a critical heap pthread_mutex_init() inside std::recursive_mutex fails silently and the first lock() of a new /ws client
# panics async_tcp. scripts/espasyncws_patch.py swaps the typedef for a mutex with a static semaphore buffer and stops the
# build when the file is neither 3.11.2 nor already patched, so a moved pin can never build unpatched.
if env.get("PIOENV", "").startswith("esp32"):
    import espasyncws_patch
    _h = espasyncws_patch.libdeps_h(env["PROJECT_DIR"], env["PIOENV"])
    try:
        _mstate = espasyncws_patch.ensure_patched(_h)
        print(f"patch_pio_libs: ESPAsyncWebServer static mutex (ADR-301): {_mstate}")
    except espasyncws_patch.PatchError as _merr:
        print(f"patch_pio_libs: ESPAsyncWebServer static mutex (ADR-301): FAILED: {_merr}")
        env.Exit(1)

# --- Patch 8: ESPAsyncWebServer 3.11.2 sends an answer without content at once (TASK-4054) ---
if env.get("PIOENV", "").startswith("esp32"):
    import espasyncws_empty_body_patch
    _ecpp = espasyncws_empty_body_patch.libdeps_cpp(env["PROJECT_DIR"], env["PIOENV"])
    try:
        _estate = espasyncws_empty_body_patch.ensure_patched(_ecpp)
        print(f"patch_pio_libs: ESPAsyncWebServer empty answers (TASK-4054): {_estate}")
    except espasyncws_empty_body_patch.PatchError as _eerr:
        print(f"patch_pio_libs: ESPAsyncWebServer empty answers (TASK-4054): FAILED: {_eerr}")
        env.Exit(1)
