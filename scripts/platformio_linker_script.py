"""PlatformIO post script: link with our generated copy of sections.ld (ADR-373, TASK-3743, scripts/ble_iram_ld.py), and keep
framework code out of internal memory that needs no place there (ADR-392, TASK-3745, scripts/iram_trim.py).
A bench build with -DOTGW_HOLD_TRACE also gets a wrapper around the two IDF functions that turn the flash cache off and on (TASK-3920).

A post script, because the framework sets LINKFLAGS after the pre scripts ran.
"""
Import("env")  # noqa: F821  (SCons variable injected by PlatformIO)
import os
import sys

sys.path.insert(0, os.path.join(env["PROJECT_DIR"], "scripts"))
import ble_iram_ld
import iram_trim

try:
    _libs = os.path.join(env.PioPlatform().get_package_dir("framework-arduinoespressif32-libs"), "esp32s3")
    _ld = ble_iram_ld.generate(_libs, env.BoardConfig().get("build.arduino.memory_type"), env.subst("$BUILD_DIR"))
    env.Replace(LINKFLAGS=ble_iram_ld.use_in_linkflags(list(env["LINKFLAGS"]), _ld))
    env.Depends(os.path.join("$BUILD_DIR", "${PROGNAME}.elf"), str(_ld))
    print(f"platformio_linker_script: linking with {_ld} (ADR-373)")
except ble_iram_ld.LinkerScriptError as _err:
    print(f"platformio_linker_script: FAILED (ADR-373): {_err}")
    env.Exit(1)

try:
    _ring = iram_trim.ring_object(_libs, env.BoardConfig().get("build.arduino.memory_type"), env.subst("$BUILD_DIR"))
    env.Append(LINKFLAGS=[_ring.as_posix()] + iram_trim.driver_flags(_libs, env.BoardConfig().get("build.arduino.memory_type")))
    env.Depends(os.path.join("$BUILD_DIR", "${PROGNAME}.elf"), str(_ring))
    print(f"platformio_linker_script: ring buffer code to flash, unused flash drivers left out (ADR-392)")
except iram_trim.TrimError as _err:
    print(f"platformio_linker_script: FAILED (ADR-392): {_err}")
    env.Exit(1)

# TASK-3920: the wrappers are in src/OTGW-firmware/OTHoldTraceHook.cpp. The define can come from build_flags or from PLATFORMIO_BUILD_FLAGS.
if any((d[0] if isinstance(d, (list, tuple)) else d) == "OTGW_HOLD_TRACE" for d in env.get("CPPDEFINES", [])):
    env.Append(LINKFLAGS=[f"-Wl,--wrap={name}" for name in ("spi_flash_disable_interrupts_caches_and_other_cpu",
                                                            "spi_flash_enable_interrupts_caches_and_other_cpu")])
    print("platformio_linker_script: BENCH BUILD, hold trace around the flash cache functions (TASK-3920)")
