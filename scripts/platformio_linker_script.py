"""PlatformIO post script: link with our generated copy of sections.ld (ADR-373, TASK-3743, scripts/ble_iram_ld.py).

A post script, because the framework sets LINKFLAGS after the pre scripts ran.
"""
Import("env")  # noqa: F821  (SCons variable injected by PlatformIO)
import os
import sys

sys.path.insert(0, os.path.join(env["PROJECT_DIR"], "scripts"))
import ble_iram_ld

try:
    _libs = os.path.join(env.PioPlatform().get_package_dir("framework-arduinoespressif32-libs"), "esp32s3")
    _ld = ble_iram_ld.generate(_libs, env.BoardConfig().get("build.arduino.memory_type"), env.subst("$BUILD_DIR"))
    env.Replace(LINKFLAGS=ble_iram_ld.use_in_linkflags(list(env["LINKFLAGS"]), _ld))
    env.Depends(os.path.join("$BUILD_DIR", "${PROGNAME}.elf"), str(_ld))
    print(f"platformio_linker_script: linking with {_ld} (ADR-373)")
except ble_iram_ld.LinkerScriptError as _err:
    print(f"platformio_linker_script: FAILED (ADR-373): {_err}")
    env.Exit(1)
