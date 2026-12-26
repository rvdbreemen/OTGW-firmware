"""ADR-392 / TASK-3745: keep framework code out of internal memory that our boards do not need there.

Part 1, the ring buffer code. sections.ld places everything of libesp_ringbuf.a in IRAM, by the name of the archive. We take the
one object file out of the archive and link it by itself: the rule no longer matches and the same code goes to flash.
This is only right while no ring function runs during a flash write; scripts/check_iram_trim.py proves that on every build.

Part 2, drivers for flash chips that no supported board has: octal flash, and a second flash chip on another bus. A linker option
gives each name in DRIVER_NAMES another target, so the linker does not fetch the driver. Quad flash only (memory_type qio_qspi).
Octal PSRAM (an N8R8 module) is something else and does not use these files.

The framework package itself is never changed. The files the change was reviewed against are pinned here; a file that moved stops
the build. Then read ADR-392 (Decision Contract) and both checks again, and only after that put the new value here. The version of
ESP-IDF and sections.ld are pinned in scripts/ble_iram_ld.py, which runs first in the same build script.

Pure Python (no SCons), so tests/test_static_iram_trim_3745.py calls it directly. The update program (safeboot) does not use this.
"""
import hashlib
import re
from pathlib import Path

RING_LIB, RING_MEMBER, RING_OUT = "libesp_ringbuf.a", "ringbuf.c.obj", "otgw_ringbuf.c.obj"
RING_SHA256 = "0d8f32b8dc56c34438c819a51c381509040bd61ed161e5dccb9e3e183453d30a"
# With one of these the framework keeps an interrupt on during a flash write, and that interrupt uses the ring.
FORBIDDEN_CONFIG = ("CONFIG_UART_ISR_IN_IRAM",)

FLASH_SHA256 = "954dd6290c1061816daa7aa2a0b4dfdb39e19ec6a5dfdf9026ecca5fee21f45c"   # libspi_flash.a
HAL_SHA256 = "3a312cbf525135f7eaec2935a54bab31f81b277cbefcfb8a2901ae8006a72bd6"   # libhal.a
MEMORY_TYPE = "qio_qspi"
# The object files that must be gone from the image, and the names that fetched them. The octal chip becomes the next entry of the
# framework's table of chips (spi_flash_chip_drivers.c), so its place there only asks the same question twice. A call to one of the
# others stops the firmware at once; that needs octal flash or a second flash chip.
DRIVER_OBJECTS = ("spi_flash_chip_mxic_opi.c.obj", "spi_flash_oct_flash_init.c.obj", "spi_flash_hal_gpspi.c.obj")
DRIVER_NAMES = {"esp_flash_chip_mxic_opi": "esp_flash_chip_generic", "esp_opiflash_init": "abort"}
DRIVER_NAMES.update({"spi_flash_hal_gpspi_" + n: "abort" for n in (
    "check_status", "common_command", "configure_host_io_mode", "device_config", "poll_cmd_done", "read",
    "supports_direct_read", "supports_direct_write")})


class TrimError(RuntimeError):
    pass


def _pinned(path, want):
    if not path.is_file():
        raise TrimError(f"{path} not found")
    data = path.read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        raise TrimError(f"{path.name} has sha256 {got[:12]}, expected {want[:12]}: look at ADR-392 again before a new value "
                        "goes in scripts/iram_trim.py")
    return data


def ar_members(data):
    """The object files in a GNU ar archive: [(name, bytes)], without its symbol table and its table of long names."""
    if data[:8] != b"!<arch>\n":
        raise TrimError("not an ar archive")
    at, longnames, out = 8, b"", []
    while at + 60 <= len(data):
        head = data[at:at + 60]
        if head[58:60] != b"`\n":
            raise TrimError("damaged ar archive")
        name, size = head[:16].decode("ascii").rstrip(), int(head[48:58])
        body = data[at + 60:at + 60 + size]
        if len(body) != size:
            raise TrimError("damaged ar archive")
        if name == "//":
            longnames = body
        elif name not in ("/", "/SYM64/"):
            if re.fullmatch(r"/\d+", name):
                start = int(name[1:])
                name = longnames[start:longnames.index(b"/\n", start)].decode("ascii")
            out.append((name.rstrip("/"), body))
        at += 60 + size + (size & 1)
    return out


def ring_object(libs_dir, memory_type, out_dir):
    """Write the ring object in out_dir and return its path. The file is only touched when the content differs."""
    libs = Path(libs_dir)
    cfg = libs / memory_type / "include" / "sdkconfig.h"
    if not cfg.is_file():
        raise TrimError(f"{cfg} not found")
    text = cfg.read_text(encoding="utf-8")
    for name in FORBIDDEN_CONFIG:
        if re.search(rf"^\s*#define\s+{name}\s+1\b", text, re.M):
            raise TrimError(f"{name} is on: the ring buffer code must stay in internal memory then (ADR-392)")
    members = ar_members(_pinned(libs / "lib" / RING_LIB, RING_SHA256))
    if [n for n, _ in members] != [RING_MEMBER]:
        raise TrimError(f"{RING_LIB} holds {[n for n, _ in members]}, expected only {RING_MEMBER}")
    out = Path(out_dir) / RING_OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.is_file() or out.read_bytes() != members[0][1]:
        out.write_bytes(members[0][1])
    return out


def driver_flags(libs_dir, memory_type):
    """The linker options (for g++) that leave the unused flash drivers out."""
    if memory_type != MEMORY_TYPE:
        raise TrimError(f"memory type is {memory_type}, not {MEMORY_TYPE}: a board with octal flash needs these drivers (ADR-392)")
    libs = Path(libs_dir)
    _pinned(libs / memory_type / "libspi_flash.a", FLASH_SHA256)
    _pinned(libs / "lib" / "libhal.a", HAL_SHA256)
    return [f"-Wl,--defsym={name}={target}" for name, target in DRIVER_NAMES.items()]
