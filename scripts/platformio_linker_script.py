"""PlatformIO post script: link with our generated copy of sections.ld (ADR-373, TASK-3743, scripts/ble_iram_ld.py), and keep
framework code out of internal memory that needs no place there (ADR-392, TASK-3745, scripts/iram_trim.py).

A post script, because the framework sets LINKFLAGS after the pre scripts ran.
"""
Import("env")  # noqa: F821  (SCons variable injected by PlatformIO)
import os
import sys

sys.path.insert(0, os.path.join(env["PROJECT_DIR"], "scripts"))
import ble_iram_ld
import freertos_flash_ld
import heap_flash_ld
import iram_trim

try:
    _libs = os.path.join(env.PioPlatform().get_package_dir("framework-arduinoespressif32-libs"), "esp32s3")
    _mem = env.BoardConfig().get("build.arduino.memory_type")
    # TASK-3905: FreeRTOS functions that no interrupt uses go to flash. TASK-3906: the heap (malloc, free) too.
    _ld = ble_iram_ld.generate(_libs, _mem, env.subst("$BUILD_DIR"), [freertos_flash_ld.patcher(_libs, _mem), heap_flash_ld.patcher(_libs)])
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
