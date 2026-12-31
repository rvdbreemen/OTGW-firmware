#!/usr/bin/env python3
"""
Local build script for OTGW-firmware
This script automates the build process for Windows and Mac platforms,
replicating the CI/CD workflow for local development.

Requirements:
- Python 3.x
- PlatformIO (installed automatically if not found)  [default backend]
- arduino-cli (installed automatically if not found) [legacy backend]

Usage:
    build                                # Full build of esp32-combo on Windows Command Prompt
    ./build.sh                           # Full build of esp32-combo on Linux/macOS shells
    build --target esp32                 # Build for OTGW32 (OTDirect) only
    build --target esp32-classic         # Build for S3-in-Classic-socket (PIC) only
    build --target all                   # Build all three targets
    build --firmware                     # Build firmware only
    build --filesystem                   # Build filesystem only
    build --clean                        # Clean build artifacts
    build --distclean                    # Clean build + cached dependencies
    build --arduino-cli                  # Use arduino-cli backend instead
    build --help                         # Show help
"""

import argparse
import datetime
import gzip
import hashlib
import io
import json
import multiprocessing
import os
import platform
import re
import shutil
import ssl
import stat
import subprocess
import sys
import tarfile
import tempfile
import time

# Ensure stdout/stderr can handle Unicode on Windows
if sys.platform == 'win32':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    elif not isinstance(sys.stdout, io.TextIOWrapper) or sys.stdout.encoding != 'utf-8':
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
import traceback
import urllib.request
import zipfile
from pathlib import Path
# The embedded Python's python312._pth names one fixed tree and makes Python skip
# the script's own folder on sys.path, so "import config" loaded the main tree's
# config.py from any worktree: artifacts went to the main tree's build/ while the
# merged images and the flash zip in this tree picked up stale firmware.
_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR in sys.path:
    sys.path.remove(_THIS_DIR)
sys.path.insert(0, _THIS_DIR)
import config
sys.path.insert(1, str(Path(_THIS_DIR) / "scripts"))
import webui_pages  # TASK-1640: one gzipped file per web page (scripts/webui_pages.py)

# =============================================================================
# Target definitions — one entry per supported chip family
# =============================================================================
TARGETS = {
    "esp32": {
        "name": "ESP32-S3",
        "slug": "esp32-otgw32",  # hardware-board token in asset filenames (TASK-856)
        "core": "esp32:esp32",
        "board_manager_url": "https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json",
        "fqbn": "esp32:esp32:esp32s3:PartitionScheme=custom",
        "build_flags": "-DNO_GLOBAL_HTTPUPDATE -DBOARD_NODOSHOP_ESP32",
        "chip": "esp32s3",       # Nodoshop OTGW32 uses ESP32-S3
        "flash_mode": "dio",     # Nodoshop OTGW32 PCB wires SPI flash in DIO pinning
                                  # (the WP/HD pins are not routed to flash on this
                                  # board). The native PIO build produces a DIO
                                  # bootloader and a DIO app; forcing QIO here patches
                                  # only the bootloader header, creating a mismatch
                                  # that boots the chip into a non-functional state
                                  # (header says QIO, internals are DIO -> first
                                  # IROM read after SPI re-init fails). Matches the
                                  # tested Nodo-shop OT-Thing release.yml which also
                                  # uses --flash_mode dio.
        "flash_freq": "80m",
        "flash_size": "4MB",
        "firmware_offset": "0x100000",  # app0/ota_0 in partitions_otgw_esp32.csv; safeboot (factory) sits at 0x10000 (ADR-191)
        "fs_offset": "0x350000",   # "spiffs" label = LittleFS (begin() compat); 640K after the 2368K app slot (ADR-191, ADR-298)
        "fs_tool_path": "esp32/tools/mklittlefs",
        "fs_block": 4096,
        "fs_page": 256,
        "fs_size": 655360,        # 0xA0000 = 640K, matches partitions_otgw_esp32.csv (ADR-191, ADR-298)
        "app_size": 2424832,      # 0x250000 = 2368K, the app0/ota_0 slot in partitions_otgw_esp32.csv
                                  # (ADR-191 safeboot layout; was 2.375 MB before the safeboot partition).
        "bootloader_offset": "0x0",  # ESP32-S3 bootloader is at 0x0 (not 0x1000)
    },
}

# esp32-classic: LOLIN S3 Mini in the OTGW Classic D1-mini socket. Same
# ESP32-S3 silicon as esp32 (chip, flash mode/freq/size, partitions, offsets,
# fs geometry), so the merge and packaging path - keyed on these tcfg fields,
# not the target name - treats it identically. Fixed compile-time PIC gateway:
# HAS_PIC=1, no OTDirect, no runtime detection (supersedes the ADR-125 combo).
# Assets stay distinct because the entry carries its own "slug" — the dict
# spread would otherwise inherit esp32's "esp32-otgw32" token and the Classic
# artifacts would overwrite the OTGW32 ones (TASK-863). The PlatformIO env
# (esp32-classic, registered in PIO_ENV_MAP) supplies the real link-set; the
# build_flags below only matter to the legacy arduino-cli backend.
TARGETS["esp32-classic"] = {
    **TARGETS["esp32"],
    "name": "ESP32-S3 Classic",
    "slug": "esp32-classic",
    "build_flags": "-DNO_GLOBAL_HTTPUPDATE -DBOARD_NODOSHOP_ESP32_CLASSIC",
}

# esp32-combo (ADR-127, revives ADR-125): same ESP32-S3 silicon as esp32, but
# the PlatformIO env links BOTH OT engines (PIC OTGWSerial + OTDirect) and
# boot-detects which to drive (HAS_RUNTIME_HW_DETECT). Transitional 4th target:
# esp32 and esp32-classic stay until the combo is field-validated. Same tcfg
# spread/slug pattern as esp32-classic above.
TARGETS["esp32-combo"] = {
    **TARGETS["esp32"],
    "name": "ESP32-S3 Combo",
    "slug": "esp32-combo",
    "build_flags": "-DNO_GLOBAL_HTTPUPDATE -DBOARD_NODOSHOP_ESP32_COMBO",
    # Same shared 4MB safeboot table and offsets as esp32 (ADR-191, ADR-298); the 2368K
    # app slot holds both engines.
}

# esp32-combo-tlsdyn (TASK-2901 PoC, branch research/cloud-recording only): the esp32-combo image with the
# remote telemetry recorder compiled in, on the stock libraries (no IDF rebuild since TASK-2901 poc.12). Never published.
TLS_POC_TARGET = "esp32-combo-tlsdyn"
TARGETS[TLS_POC_TARGET] = {
    **TARGETS["esp32-combo"],
    "name": "ESP32-S3 Combo TLS-dyn PoC",
    "slug": "esp32-combo-tlsdyn",
}

# TASK-2980 (Robert 2026-11-21, option B): the mbedTLS trim through custom_sdkconfig (hybrid IDF compile), an EXPERIMENT
# target to measure the size and run the WiFi bench matrix before anything changes in esp32-combo. Never published;
# it keeps the default limit of 98 %: getting under it is the point of the experiment.
TRIM_TARGET = "esp32-combo-trim"
TARGETS[TRIM_TARGET] = {
    **TARGETS["esp32-combo"],
    "name": "ESP32-S3 Combo mbedTLS-trim experiment",
    "slug": "esp32-combo-trim",
}

# TASK-2983 (Robert 2026-11-20, option A1): esp32-combo carries the remote telemetry recorder and fails above 99.5 %
# of the app slot, TEMPORARILY, up to and including the 2.0.0 stable date. From 2026-11-30 it falls back to the 98 %
# of every other target without a code change. The trim back below 98 % is TASK-2980.
COMBO_TEMP_FAIL_PERCENT = "99.5"
COMBO_TEMP_FAIL_LAST_DAY = datetime.date(2026, 11, 29)


def app_size_fail_limit(target, today=None):
    """Extra argument list for scripts/check_app_size.py: [] means its default of 98 %."""
    if target == TLS_POC_TARGET:
        return ["99"]
    if target == "esp32-combo" and (today or datetime.date.today()) <= COMBO_TEMP_FAIL_LAST_DAY:
        return [COMBO_TEMP_FAIL_PERCENT]
    return []

def asset_slug(target):
    """Filename token for a target: OTGW-firmware-<slug>-<semver>-*. Defaults to
    the target key; the esp32 (OTGW32) target overrides it with esp32-otgw32 so
    every ESP32 asset name carries its hardware board (TASK-856)."""
    return TARGETS.get(target, {}).get("slug", target)


class Colors:
    """ANSI color codes for terminal output"""

    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

    @staticmethod
    def disable():
        """Disable colors for Windows if not supported"""
        Colors.HEADER = ''
        Colors.OKBLUE = ''
        Colors.OKCYAN = ''
        Colors.OKGREEN = ''
        Colors.WARNING = ''
        Colors.FAIL = ''
        Colors.ENDC = ''
        Colors.BOLD = ''
        Colors.UNDERLINE = ''


def print_step(message):
    """Print a build step message"""
    print(f"\n{Colors.OKBLUE}{'='*60}{Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.OKBLUE}[STEP] {message}{Colors.ENDC}")
    print(f"{Colors.OKBLUE}{'='*60}{Colors.ENDC}\n")


def print_success(message):
    """Print a success message"""
    print(f"{Colors.OKGREEN}✓ {message}{Colors.ENDC}")


def print_error(message):
    """Print an error message"""
    print(f"{Colors.FAIL}✗ ERROR: {message}{Colors.ENDC}", file=sys.stderr)


def print_warning(message):
    """Print a warning message"""
    print(f"{Colors.WARNING}⚠ WARNING: {message}{Colors.ENDC}")


def print_info(message):
    """Print an info message"""
    print(f"{Colors.OKCYAN}ℹ {message}{Colors.ENDC}")


# TASK-1894: build.py writes its own log. Redirecting build.bat from an agent's shell tool gave 0-byte files, and
# a child process started with stdout=None writes to file descriptor 1 directly, past sys.stdout. So: sys.stdout and
# sys.stderr are teed into build/logs/build-<time>.log, and every streamed child runs through run_streamed(), which
# reads its output line by line and writes it through the tee. At exit the log is copied to build/logs/latest.log.
_BUILD_LOG = None


class _TeeStream:
    """Write to the console stream and to the build log."""

    def __init__(self, stream):
        self._stream = stream

    def write(self, s):
        n = self._stream.write(s)
        if _BUILD_LOG is not None:
            _BUILD_LOG.write(s)
        return n

    def flush(self):
        self._stream.flush()
        if _BUILD_LOG is not None:
            _BUILD_LOG.flush()

    def __getattr__(self, name):
        return getattr(self._stream, name)


def start_build_log(project_dir):
    """Open build/logs/build-<time>.log, tee stdout/stderr into it; return its path."""
    global _BUILD_LOG
    log_dir = Path(project_dir) / "build" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"build-{time.strftime('%Y%m%d-%H%M%S')}.log"
    _BUILD_LOG = open(path, "w", encoding="utf-8", errors="replace", newline="\n")
    if not isinstance(sys.stdout, _TeeStream):
        sys.stdout = _TeeStream(sys.stdout)
    if not isinstance(sys.stderr, _TeeStream):
        sys.stderr = _TeeStream(sys.stderr)
    return path


def stop_build_log(path):
    """Close the build log and copy it to build/logs/latest.log."""
    global _BUILD_LOG
    if _BUILD_LOG is None:
        return
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:
        pass
    _BUILD_LOG.close()
    _BUILD_LOG = None
    try:
        shutil.copyfile(path, Path(path).parent / "latest.log")
    except OSError:
        pass


def run_streamed(cmd, cwd=None, env=None, shell=False):
    """Run cmd with stdout+stderr piped through Python (so the build log sees it); return the exit code."""
    p = subprocess.Popen(cmd, cwd=cwd, env=env, shell=shell, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace", bufsize=1)
    for line in p.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
    return p.wait()


def run_command(cmd, cwd=None, env=None, check=True, capture_output=False, show_output=True):
    """Run a shell command and handle errors"""
    try:
        if isinstance(cmd, str):
            cmd_str = cmd
            shell = True
        else:
            cmd_str = ' '.join(cmd)
            shell = False
        
        print_info(f"Running: {cmd_str}")
        
        if capture_output:
            # Capture output for checking
            result = subprocess.run(
                cmd,
                cwd=cwd,
                env=env,
                check=check,
                shell=shell,
                capture_output=True,
                text=True
            )
        elif show_output:
            # Stream output in real-time, through Python so the build log gets it too (TASK-1894)
            rc = run_streamed(cmd, cwd=cwd, env=env, shell=shell)
            if check and rc != 0:
                raise subprocess.CalledProcessError(rc, cmd)
            result = subprocess.CompletedProcess(cmd, rc)
        else:
            result = subprocess.run(
                cmd,
                cwd=cwd,
                env=env,
                check=check,
                shell=shell,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True
            )
        return result
    except subprocess.CalledProcessError as e:
        print_error(f"Command failed: {cmd_str}")
        if capture_output:
            if e.stdout:
                print(f"STDOUT:\n{e.stdout}")
            if e.stderr:
                print(f"STDERR:\n{e.stderr}")
        sys.exit(1)


def verify_artifact_exists(path, step_name, glob_pattern=None):
    """Verify a build step actually produced the expected artifact.

    Some toolchain failure modes return exit code 0 without producing output
    (notably pio's pre-flight Python version rejection). Trust the filesystem,
    not the exit code: if the artifact is missing, the build did not succeed
    regardless of what the subprocess claims. See TASK-337.

    Args:
        path: Path or string. If glob_pattern is None, treated as exact file
              that must exist. Otherwise treated as a directory to glob in.
        step_name: human-readable label used in the error message.
        glob_pattern: optional glob pattern (e.g. "**/*.ino.bin") to find the
              artifact under `path` when the exact filename is not known
              ahead of time (arduino-cli compile output).
    """
    p = Path(path)
    if glob_pattern is not None:
        matches = list(p.glob(glob_pattern))
        if not matches:
            print_error(
                f"{step_name}: subprocess returned success but no artifact "
                f"matching '{glob_pattern}' was produced under {p}"
            )
            print_error(
                "This usually means the build tool printed an error and exited 0 "
                "(e.g. pio 'Python version must be between 3.10 and 3.13'). "
                "Treating as build failure."
            )
            sys.exit(2)
        return matches
    if not p.exists():
        print_error(
            f"{step_name}: subprocess returned success but expected artifact "
            f"{p} was not produced"
        )
        print_error(
            "This usually means the build tool printed an error and exited 0 "
            "(e.g. pio 'Python version must be between 3.10 and 3.13'). "
            "Treating as build failure."
        )
        sys.exit(2)
    return [p]


def get_system_info():
    """Get system information"""
    system = platform.system()
    machine = platform.machine()
    print_info(f"Detected system: {system} ({machine})")
    return system, machine


def check_python_version():
    """Check if Python version is adequate"""
    print_step("Checking Python version")
    version = sys.version_info
    if version.major < 3:
        print_error(f"Python 3.x is required, but found Python {version.major}.{version.minor}")
        sys.exit(1)
    print_success(f"Python {version.major}.{version.minor}.{version.micro}")


# Build-critical vendored libraries that ship as git submodules. A plain
# `git clone` without `--recurse-submodules` leaves these empty, which makes
# the firmware compile fail late with a confusing missing-header error.
SUBMODULE_LIBS = [
    "src/libraries/SimpleTelnet",
    "src/libraries/OpenTherm",
]


def _submodule_has_sources(lib_dir):
    """A submodule is considered present if its tree contains any header."""
    return lib_dir.is_dir() and next(lib_dir.rglob("*.h"), None) is not None


def ensure_submodules(project_dir):
    """Self-heal: init build-critical git submodules when their sources are missing."""
    print_step("Checking git submodules")

    missing = [
        rel for rel in SUBMODULE_LIBS
        if not _submodule_has_sources(project_dir / rel)
    ]
    if not missing:
        print_success("Submodule libraries present")
        return

    print_warning(f"Missing submodule sources: {', '.join(missing)}")

    if not (project_dir / ".git").exists():
        print_warning(
            "Not a git checkout - cannot auto-init submodules. "
            "Obtain a full clone or fetch the sources with: "
            "git submodule update --init"
        )
        return
    if not shutil.which("git"):
        print_warning(
            "git not found on PATH - cannot auto-init submodules. "
            "Install git and run: git submodule update --init"
        )
        return

    result = run_command(
        ["git", "submodule", "update", "--init"] + missing,
        cwd=project_dir,
        check=False,
    )

    still_missing = [
        rel for rel in SUBMODULE_LIBS
        if not _submodule_has_sources(project_dir / rel)
    ]
    if result.returncode != 0 or still_missing:
        print_warning(
            "Submodule init incomplete - the firmware compile will likely "
            "fail. Resolve network/access and run: git submodule update --init"
        )
        return
    print_success("Submodule libraries initialized")


def setup_arduino_config(project_dir, target_names):
    """Setup arduino-cli configuration"""
    print_step("Configuring arduino-cli")

    arduino_dir = project_dir / "arduino"
    arduino_dir.mkdir(exist_ok=True)

    config_file = arduino_dir / "arduino-cli.yaml"

    # Initialize config
    run_command(["arduino-cli", "config", "init", "--dest-file", str(config_file), "--overwrite"])

    # Collect unique board manager URLs for the requested targets
    urls = list(dict.fromkeys(
        TARGETS[t]["board_manager_url"] for t in target_names
    ))

    # Set config values
    configs = [
        ["directories.data", str(arduino_dir)],
        ["board_manager.additional_urls"] + urls,
        ["directories.downloads", str(project_dir / "staging")],
        ["directories.user", str(project_dir)],
        ["sketch.always_export_binaries", "true"],
        ["library.enable_unsafe_install", "true"]
    ]

    for entry in configs:
        key = entry[0]
        values = entry[1:]
        run_command(["arduino-cli", "config", "set", key] + values + ["--config-file", str(config_file)])

    return config_file


def install_dependencies(project_dir, config_file, target_names):
    """Install cores and libraries for the requested targets"""
    print_step("Installing dependencies")

    cmd_base = ["arduino-cli", "--config-file", str(config_file)]

    # Update index
    print_info("Updating core index...")
    run_command(cmd_base + ["core", "update-index"])

    # Install cores for each requested target
    installed_cores = set()
    for t in target_names:
        core = TARGETS[t]["core"]
        if core not in installed_cores:
            print_info(f"Installing {TARGETS[t]['name']} core ({core})...")
            run_command(cmd_base + ["core", "install", core])
            installed_cores.add(core)

    # Update lib index
    print_info("Updating library index...")
    run_command(cmd_base + ["lib", "update-index"])

    # Install libraries (shared across all targets)
    libraries = [
        "WiFiManager@2.0.17",
        "pubsubclient@2.8.0",
        "AceCommon@1.6.2",
        "AceSorting@1.0.0",
        "AceTime@2.0.1",
        "OneWire@2.3.8",
        "DallasTemperature@4.0.6",
        "WebSockets@2.3.6"
    ]

    for lib in libraries:
        print_info(f"Installing {lib}...")
        run_command(cmd_base + ["lib", "install", lib])


def install_arduino_cli(system):
    """Install arduino-cli if not present. Returns the installation directory."""
    print_step("Checking for arduino-cli")
    
    # Determine installation directory
    if system == "Windows":
        install_dir = Path.home() / "AppData" / "Local" / "Arduino15" / "bin"
    else:
        install_dir = Path.home() / ".local" / "bin"
    
    # Check if arduino-cli is already installed in PATH or install_dir
    try:
        result = run_command(["arduino-cli", "version"], capture_output=True, check=False)
        if result.returncode == 0:
            print_success(f"arduino-cli is already installed: {result.stdout.strip()}")
            return install_dir
    except FileNotFoundError:
        # Check in the expected install directory
        cli_exe_name = "arduino-cli.exe" if system == "Windows" else "arduino-cli"
        cli_path = install_dir / cli_exe_name
        if cli_path.exists():
            print_success(f"arduino-cli found at {cli_path}")
            return install_dir
    
    print_info("arduino-cli not found, installing...")
    
    # Determine download URL based on system
    base_url = "https://downloads.arduino.cc/arduino-cli"
    version = "latest"
    
    if system == "Darwin":  # macOS
        if platform.machine() == "arm64":
            filename = "arduino-cli_latest_macOS_ARM64.tar.gz"
        else:
            filename = "arduino-cli_latest_macOS_64bit.tar.gz"
    elif system == "Windows":
        if platform.machine().endswith("64"):
            filename = "arduino-cli_latest_Windows_64bit.zip"
        else:
            filename = "arduino-cli_latest_Windows_32bit.zip"
    elif system == "Linux":
        if "arm" in platform.machine().lower():
            if "64" in platform.machine():
                filename = "arduino-cli_latest_Linux_ARM64.tar.gz"
            else:
                filename = "arduino-cli_latest_Linux_ARMv7.tar.gz"
        elif "64" in platform.machine():
            filename = "arduino-cli_latest_Linux_64bit.tar.gz"
        else:
            filename = "arduino-cli_latest_Linux_32bit.tar.gz"
    else:
        print_error(f"Unsupported system: {system}")
        sys.exit(1)
    
    url = f"{base_url}/{filename}"
    
    # Create a temporary directory for download
    temp_dir = Path.cwd() / "temp_arduino_cli"
    temp_dir.mkdir(exist_ok=True)
    
    try:
        # Download arduino-cli.
        # Use the system default SSL context: verifies certificates and hostnames.
        # Previously this code set CERT_NONE and check_hostname=False "to avoid
        # macOS cert errors", which opened the door to MITM of arduino-cli itself.
        # If a macOS user hits cert errors now, the fix is to run
        #   /Applications/Python\ 3.x/Install\ Certificates.command
        # once on their machine, not to disable verification globally.
        print_info(f"Downloading from {url}...")
        download_path = temp_dir / filename
        ctx = ssl.create_default_context()

        with urllib.request.urlopen(url, context=ctx) as response, open(download_path, 'wb') as out_file:
            shutil.copyfileobj(response, out_file)

        print_success("Download complete")

        # Extract. Use filter='data' on tar to block path traversal ('../') and
        # device/special files (Python 3.12+). For zip, validate each member's
        # resolved path stays inside temp_dir before extraction.
        print_info("Extracting...")
        if filename.endswith(".tar.gz"):
            with tarfile.open(download_path, "r:gz") as tar:
                try:
                    tar.extractall(temp_dir, filter='data')  # type: ignore[arg-type]
                except TypeError:
                    # Python < 3.12 does not accept filter= kwarg. Validate manually.
                    temp_resolved = temp_dir.resolve()
                    for member in tar.getmembers():
                        dest = (temp_dir / member.name).resolve()
                        if not str(dest).startswith(str(temp_resolved)):
                            print_error(f"tar member escapes temp dir: {member.name}")
                            sys.exit(1)
                    tar.extractall(temp_dir)
        elif filename.endswith(".zip"):
            with zipfile.ZipFile(download_path, "r") as zip_ref:
                temp_resolved = temp_dir.resolve()
                for member in zip_ref.namelist():
                    dest = (temp_dir / member).resolve()
                    if not str(dest).startswith(str(temp_resolved)):
                        print_error(f"zip member escapes temp dir: {member}")
                        sys.exit(1)
                zip_ref.extractall(temp_dir)
        
        # Find the extracted executable
        if system == "Windows":
            cli_exe = temp_dir / "arduino-cli.exe"
        else:
            cli_exe = temp_dir / "arduino-cli"
        
        if not cli_exe.exists():
            print_error("arduino-cli executable not found after extraction")
            sys.exit(1)
        
        # Make executable on Unix systems
        if system != "Windows":
            cli_exe.chmod(cli_exe.stat().st_mode | stat.S_IEXEC)
        
        # Determine installation directory
        if system == "Windows":
            install_dir = Path.home() / "AppData" / "Local" / "Arduino15" / "bin"
        else:
            install_dir = Path.home() / ".local" / "bin"
        
        install_dir.mkdir(parents=True, exist_ok=True)
        
        # Copy to installation directory
        dest_path = install_dir / cli_exe.name
        shutil.copy2(cli_exe, dest_path)
        
        # Make executable
        if system != "Windows":
            dest_path.chmod(dest_path.stat().st_mode | stat.S_IEXEC)
        
        print_success(f"arduino-cli installed to {dest_path}")
        
        # Return the installation directory
        return install_dir
        
    finally:
        # Clean up
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


def update_version(project_dir):
    """Update version.h using autoinc-semver.py"""
    print_step("Updating version information")
    
    script_path = project_dir / "scripts" / "autoinc-semver.py"
    if not script_path.exists():
        print_error(f"autoinc-semver.py not found at {script_path}")
        sys.exit(1)
    
    # Get git hash if available
    try:
        result = run_command(
            ["git", "rev-parse", "--short=7", "HEAD"],
            cwd=project_dir,
            capture_output=True,
            check=False
        )
        githash = result.stdout.strip() if result.returncode == 0 else "local"
    except (subprocess.SubprocessError, FileNotFoundError, OSError):
        githash = "local"
    
    # Run autoinc-semver.py
    cmd = [
        sys.executable,
        str(script_path),
        str(project_dir / "src" / "OTGW-firmware"),
        "--filename", "version.h",
        "--githash", githash
    ]
    run_command(cmd)
    print_success("Version information updated")


def get_semver(project_dir):
    """Extract semantic version from version.h"""
    version_file = project_dir / "src" / "OTGW-firmware" / "version.h"
    if not version_file.exists():
        return "unknown"
    
    try:
        with open(version_file, 'r') as f:
            for line in f:
                if '#define _SEMVER_FULL' in line:
                    # Extract version string between quotes
                    parts = line.split('"')
                    if len(parts) >= 2:
                        return parts[1]
    except (IOError, OSError):
        pass
    return "unknown"


def verify_app_version_string(project_dir, semver, target):
    """TASK-1976: the app image must carry the exact semver this build stamped.

    The artifact names, the zip and /version.hash take the githash from build.py, the app's own version string
    (device/info fwversion, the MQTT version topic) comes from version.h as it stood when pio compiled
    OTGW-firmware.ino.cpp. A version.h that changed in between (the beta.318 bench build: a `git checkout --
    version.h` while the build ran) gave an image named +56fb6db that reported +1233ba9. Returns True when the
    renamed .ino.bin holds `semver`, or when there is no app image (a filesystem-only build); False otherwise,
    after naming the version strings the image does hold.
    """
    build_dir = Path(project_dir) / "build"
    images = sorted(build_dir.glob(f"*-{asset_slug(target)}-{semver}.ino.bin"))
    if not images:
        return True
    import re
    for img in images:
        data = img.read_bytes()
        if semver.encode() in data:
            continue
        found = sorted({m.decode(errors="replace") for m in
                        re.findall(rb"\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?\+[0-9a-f]{7}", data)})
        print_error(f"{img.name} does not carry its own version {semver}; it holds: {', '.join(found) or 'none'}")
        print_error("version.h changed while the build ran (a checkout, stash or bump during the build?): rebuild")
        return False
    print_success(f"App version check: {', '.join(i.name for i in images)} carries {semver}")
    return True


BUILD_ARTIFACT_SUFFIXES = (".bin", ".elf", ".zip")
_REPARSE_POINT = 0x400   # FILE_ATTRIBUTE_REPARSE_POINT: a symlink or a directory junction (is_symlink() misses junctions before Python 3.12)


def _is_link(path):
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & _REPARSE_POINT)


def clean_build_directory(build_dir):
    """Empty build_dir (the directory itself stays), file by file. Returns the paths that could not be removed (a locked file, WinError 32)."""
    left = []

    def remove_link(path):
        # a link or junction is removed itself; its target is never entered (files outside build/ stay)
        try:
            os.rmdir(path) if path.is_dir() else path.unlink()
        except OSError:
            left.append(path)

    def remove_tree(path):
        for child in sorted(path.iterdir()):
            if _is_link(child):
                remove_link(child)
            elif child.is_dir():
                remove_tree(child)
            else:
                try:
                    child.unlink()
                except OSError:
                    left.append(child)
        try:
            path.rmdir()
        except OSError:
            pass   # not empty: its files are in `left`

    for entry in sorted(build_dir.iterdir()):
        if _is_link(entry):
            remove_link(entry)
        elif entry.is_dir():
            remove_tree(entry)
        else:
            try:
                entry.unlink()
            except OSError:
                left.append(entry)
    return left


def create_build_directory(project_dir):
    """Create and clean build directory"""
    print_step("Preparing build directory")
    
    build_dir = config.BUILD_DIR
    
    # Clean existing build directory if it exists. Removed file by file (TASK-2988): one locked file (WinError 32, e.g. a log) must not
    # leave the previous build's artifacts behind; whatever stays is reported, and a left-over ARTIFACT stops the build, because it would be
    # taken for the output of this one.
    if build_dir.exists():
        print_info("Cleaning existing build directory...")
        left = clean_build_directory(build_dir)
        if not left:
            print_success("Build directory cleaned")
        else:
            names = ", ".join(p.relative_to(build_dir).as_posix() for p in left)
            print_warning(f"Could not remove {len(left)} item(s) from the build directory: {names}")
            stale = [p for p in left if p.suffix.lower() in BUILD_ARTIFACT_SUFFIXES]
            if stale:
                print_error("Stale artifact(s) are still in the build directory and would be mistaken for the new output: "
                            + ", ".join(p.relative_to(build_dir).as_posix() for p in stale)
                            + ". Close whatever holds them (a flash tool, a file explorer) and build again.")
                sys.exit(1)
    
    # Create fresh build directory
    build_dir.mkdir(exist_ok=True)
    print_success(f"Build directory ready: {build_dir}")
    return build_dir


def build_firmware(project_dir, config_file, target):
    """Build firmware using arduino-cli for the given target"""
    tcfg = TARGETS[target]
    print_step(f"Building firmware [{tcfg['name']}]")

    # Use target-specific temporary directory for build artifacts
    temp_build_dir = config.TEMP_DIR / f"build-{target}"
    temp_build_dir.mkdir(parents=True, exist_ok=True)

    # When --reproducible is active, add -ffile-prefix-map so absolute source
    # paths do not bleed into the debug sections of the produced objects
    # (TASK-289). Applied to C, C++, and assembly. Non-reproducible builds
    # keep the existing flags untouched to preserve absolute paths for local
    # debugging convenience.
    reproducible = os.environ.get("OTGW_BUILD_REPRODUCIBLE") == "1"
    cpp_flags = tcfg["build_flags"]
    c_flags = ""
    s_flags = ""
    if reproducible:
        prefix_map = f"-ffile-prefix-map={project_dir}=."
        cpp_flags = f"{cpp_flags} {prefix_map}".strip()
        c_flags = prefix_map
        s_flags = prefix_map

    cmd = [
        "arduino-cli",
        "compile",
        "--fqbn", tcfg["fqbn"],
        "--warnings", "default",
        "--verbose",
        "--libraries", str(project_dir / "src" / "libraries"),
        "--build-property", f"compiler.cpp.extra_flags=\"{cpp_flags}\"",
    ]
    if reproducible:
        cmd.extend([
            "--build-property", f"compiler.c.extra_flags=\"{c_flags}\"",
            "--build-property", f"compiler.S.extra_flags=\"{s_flags}\"",
        ])

    # Override the upload.maximum_size default when the target pins an app size.
    # PartitionScheme=custom in the ESP32 boards.txt ships a 16 MB default, which
    # masks overflow on the OTGW32 4 MB layout. See TASK-288.
    if "app_size" in tcfg:
        cmd.extend(["--build-property", f"upload.maximum_size={tcfg['app_size']}"])

    cmd.extend([
        "--build-path", str(temp_build_dir),
        "--config-file", str(config_file),
        str(config.FIRMWARE_ROOT),
    ])

    run_command(cmd, cwd=project_dir, show_output=True)
    # TASK-337: trust the filesystem, not the exit code. Some toolchain
    # failure modes return success without producing artifacts.
    verify_artifact_exists(
        temp_build_dir,
        f"arduino-cli compile [{tcfg['name']}]",
        glob_pattern="**/*.ino.bin",
    )
    print_success(f"Firmware build complete [{tcfg['name']}]")


# TASK-1224: the LittleFS image is built from a staging copy of data/, never from
# data/ itself, so the readable source in git is never rewritten by a build.
# Browser assets (.js, .css) are minified in the copy; then each web page
# (webui_pages.PAGES) is built into one gzipped file with its stylesheets,
# scripts and fonts inlined, and those inputs are removed from the copy
# (TASK-1640, ADR-215). Every other file is copied byte-for-byte.
STAGING_DIR = config.PROJECT_DIR / ".pio" / "data-staging"
MINIFY_SUFFIXES = (".js", ".css")


def _minify_asset(path, data):
    """Return the minified bytes of one browser asset."""
    if path.suffix == ".js":
        import rjsmin
        return rjsmin.jsmin(data)
    import rcssmin
    return rcssmin.cssmin(data)


def stage_data_dir(source_dir, staging_dir, minify=True, i18n_dir=None):
    """Copy source_dir to staging_dir, minify the browser assets in the copy and
    replace the web pages by their gzipped single-file builds; with i18n_dir, also
    stage the gzipped language packs (TASK-1689, ADR-221). Returns
    ([(relative path, bytes before, bytes after)] for each minified file,
    {gzipped page or pack: bytes}). Raises on a minify, page-build or pack failure,
    so the build fails instead of shipping a broken page."""
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    shutil.copytree(source_dir, staging_dir)
    report = []
    if minify:
        for path in sorted(staging_dir.rglob("*")):
            if not (path.is_file() and path.suffix in MINIFY_SUFFIXES):
                continue
            rel = path.relative_to(staging_dir).as_posix()
            before = path.read_bytes()
            after = _minify_asset(path, before)
            if before.strip() and not after.strip():
                raise RuntimeError(f"minifier returned an empty result for {rel}")
            path.write_bytes(after)
            report.append((rel, len(before), len(after)))
    pages = webui_pages.write_pages(staging_dir)
    if i18n_dir is not None:
        pages.update(webui_pages.stage_i18n_packs(i18n_dir, staging_dir))
    return report, pages


def find_mklittlefs(project_dir, target):
    """Locate mklittlefs: the PlatformIO package first, then the arduino-cli core."""
    core_dir = Path(os.environ.get("PLATFORMIO_CORE_DIR", Path.home() / ".platformio"))
    exe = "mklittlefs.exe" if platform.system() == "Windows" else "mklittlefs"
    candidate = core_dir / "packages" / "tool-mklittlefs" / exe
    if candidate.is_file():
        return candidate
    tools_dir = project_dir / "arduino" / "packages" / TARGETS[target]["fs_tool_path"]
    if tools_dir.exists():
        for path in tools_dir.glob("**/mklittlefs*"):
            if path.is_file() and path.name in ("mklittlefs", "mklittlefs.exe"):
                return path
    return None


def littlefs_minimum_kib(mklittlefs, content_dir, block, page, step_kib=4):
    """Smallest LittleFS image (KiB, step_kib steps) that holds content_dir."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "probe.bin"

        def fits(kib):
            result = subprocess.run(
                [str(mklittlefs), "-c", str(content_dir), "-b", str(block), "-p", str(page),
                 "-s", str(kib * 1024), str(out)],
                capture_output=True,
            )
            return result.returncode == 0

        lo, hi = 0, 4096
        if not fits(hi):
            return None
        while hi - lo > step_kib:
            mid = (lo + hi) // 2 // step_kib * step_kib
            if fits(mid):
                hi = mid
            else:
                lo = mid
        return hi


# TASK-1223.6: LittleFS room the firmware needs at runtime, on top of the shipped
# assets. Every file takes at least one 4 KiB block. The runtime files are:
# - 14 persistent files (settings.ini takes 2 blocks), 60 KiB: settings.ini,
#   reboot_count.txt, reboot_log.txt, bootdetect.log, dallas_labels.ini,
#   dhw_water.json, ot-boiler.json, ot-thermo.json, sat_energy.json,
#   sat_energy_estimate.json, sat_hcr.json, sat_markers.json, sat_pid_state.json,
#   topic_cleanup.bin;
# - 2 short-lived .tmp copies during atomic writes, 8 KiB;
# - growth of a PIC hex download over the shipped copy (it overwrites the same
#   name; the firmware expects 30-60 KB against the 27 KB shipped gateway.hex),
#   up to 33 KiB.
# 101 KiB in total. The gate allows 96 KiB because the .tmp copies never all
# exist at once. Files a user uploads through FSexplorer are not counted.
FS_RUNTIME_RESERVE_KIB = 96


def littlefs_budget_error(min_kib, fs_size_bytes, reserve_kib=FS_RUNTIME_RESERVE_KIB):
    """Return an error message when the shipped content plus the runtime reserve
    does not fit the LittleFS partition, else None."""
    partition_kib = fs_size_bytes // 1024
    need_kib = min_kib + reserve_kib
    if need_kib <= partition_kib:
        return None
    return (f"LittleFS budget exceeded: assets need {min_kib} KiB + {reserve_kib} KiB runtime "
            f"reserve = {need_kib} KiB, partition is {partition_kib} KiB "
            f"({need_kib - partition_kib} KiB over). Shrink the assets in "
            f"src/OTGW-firmware/data/ or change the partition table.")


_littlefs_min_cache = {}


def enforce_littlefs_budget(project_dir, target, fs_dir, required=False):
    """Fail the build when fs_dir does not fit the target's LittleFS partition with
    the runtime reserve. Returns True when the check ran. Without mklittlefs the
    check cannot run: that returns False, or fails the build when required."""
    tcfg = TARGETS[target]
    mklittlefs = find_mklittlefs(project_dir, target)
    if not mklittlefs:
        if required:
            print_error("mklittlefs not found: cannot check the LittleFS budget")
            sys.exit(1)
        return False
    key = (str(fs_dir), tcfg["fs_block"], tcfg["fs_page"])
    if key not in _littlefs_min_cache:
        _littlefs_min_cache[key] = littlefs_minimum_kib(mklittlefs, fs_dir, tcfg["fs_block"], tcfg["fs_page"])
    min_kib = _littlefs_min_cache[key]
    if min_kib is None:
        print_error(f"LittleFS budget: the staged content does not fit even a 4 MiB image ({fs_dir})")
        sys.exit(1)
    error = littlefs_budget_error(min_kib, tcfg["fs_size"])
    if error:
        print_error(error)
        sys.exit(1)
    print_success(f"LittleFS budget OK: {min_kib} KiB assets + {FS_RUNTIME_RESERVE_KIB} KiB reserve "
                  f"<= {tcfg['fs_size'] // 1024} KiB partition")
    return True


def prepare_filesystem_staging(project_dir, target, minify=True):
    """Build the staging copy for the LittleFS image and print the size report."""
    print_step("Staging web assets for the filesystem image")
    try:
        report, pages = stage_data_dir(config.DATA_DIR, STAGING_DIR, minify=minify,
                                       i18n_dir=config.PROJECT_DIR / "i18n")
    except ImportError as exc:
        print_error(f"Minifier not installed ({exc}). Run build.bat / build.sh, which install "
                    "requirements-build.txt, or use --no-minify.")
        sys.exit(1)
    except Exception as exc:
        print_error(f"Staging the web assets failed: {exc}")
        sys.exit(1)

    if minify:
        for rel, before, after in report:
            print_info(f"  minified {rel}: {before} -> {after} bytes")
        saved = sum(b - a for _, b, a in report)
        print_info(f"Minified {len(report)} files, {saved} bytes saved")
    else:
        print_warning("--no-minify: the web pages hold unminified CSS and JavaScript")
    for name, size in pages.items():
        kind = "language pack" if name.startswith("i18n/") else "web page"
        print_info(f"  {kind} {name}: {size} bytes (gzipped)")
    total = sum(p.stat().st_size for p in STAGING_DIR.rglob("*") if p.is_file())
    print_info(f"Staged content: {total} bytes in {STAGING_DIR}")
    tcfg = TARGETS[target]
    mklittlefs = find_mklittlefs(project_dir, target)
    if mklittlefs:
        min_kib = littlefs_minimum_kib(mklittlefs, STAGING_DIR, tcfg["fs_block"], tcfg["fs_page"])
        if min_kib is not None:
            print_info(f"LittleFS minimum image size: {min_kib} KiB "
                       f"(partition {tcfg['fs_size'] // 1024} KiB)")
    else:
        print_warning("mklittlefs not found yet; LittleFS minimum size not reported")
    return STAGING_DIR


def build_filesystem(project_dir, config_file, target, fs_dir):
    """Build filesystem using mklittlefs for the given target from fs_dir
    (the staging copy, see prepare_filesystem_staging)"""
    tcfg = TARGETS[target]
    print_step(f"Building filesystem [{tcfg['name']}]")
    # TASK-1640 (ADR-215): each web page ships as one gzipped file
    # (stage_data_dir); the firmware serves it with Content-Encoding: gzip and
    # an ETag (ADR-139). TASK-433's double-Content-Encoding bug came from the
    # library adding the header for a .gz sibling while the handler added it
    # too; the page handlers request the .gz name directly, so only one is sent.

    # Find mklittlefs under the target's tool path
    # e.g. arduino/packages/esp32/tools/mklittlefs/*/mklittlefs(.exe)
    tools_dir = project_dir / "arduino" / "packages" / tcfg["fs_tool_path"]

    mklittlefs_path = None
    if tools_dir.exists():
        for path in tools_dir.glob("**/mklittlefs*"):
            if path.is_file() and path.name in ("mklittlefs", "mklittlefs.exe"):
                mklittlefs_path = path
                break

    if not mklittlefs_path:
        print_error(f"mklittlefs not found for {tcfg['name']}. Make sure the {tcfg['core']} core is installed.")
        sys.exit(1)

    print_info(f"Using mklittlefs: {mklittlefs_path}")

    output_file = config.BUILD_DIR / f"{config.PROJECT_NAME}-{asset_slug(target)}.littlefs.bin"

    # Ensure build dir exists
    output_file.parent.mkdir(exist_ok=True)

    cmd = [
        str(mklittlefs_path),
        "-p", str(tcfg["fs_page"]),
        "-b", str(tcfg["fs_block"]),
        "-s", str(tcfg["fs_size"]),
        "-c", str(fs_dir),
        str(output_file)
    ]

    run_command(cmd, cwd=project_dir, show_output=True)
    # TASK-337: explicit artifact verification. mklittlefs returning success
    # without writing the output file would otherwise propagate as a fake build.
    verify_artifact_exists(
        output_file,
        f"mklittlefs [{tcfg['name']}]",
    )
    print_success(f"Filesystem build complete [{tcfg['name']}]")


def consolidate_build_artifacts(project_dir, target):
    """Move build artifacts from the target's temporary directory to build root"""
    tcfg = TARGETS[target]
    print_step(f"Consolidating build artifacts [{tcfg['name']}]")

    build_dir = config.BUILD_DIR
    build_dir.mkdir(exist_ok=True)

    # Target-specific temporary build directory
    temp_build_dir = config.TEMP_DIR / f"build-{target}"

    moved = []

    def process_artifact(source_path, dest_dir, rename_to=None):
        if not source_path.exists():
            return False
        dest_name = rename_to or source_path.name
        dest_path = dest_dir / dest_name
        if dest_path.exists() and dest_path != source_path:
            try:
                if source_path.resolve() == dest_path.resolve():
                    return False
            except OSError:
                pass
            print_warning(f"File {dest_name} already exists, overwriting")
            dest_path.unlink()
        if source_path != dest_path:
            shutil.move(str(source_path), str(dest_path))
            print_info(f"Moved: {source_path.name} -> {dest_name}")
            moved.append(dest_path)
            return True
        return False

    # Move firmware .bin from temp build dir, renaming to include target
    if temp_build_dir.exists():
        for file_path in temp_build_dir.glob("**/*.ino.bin"):
            # Rename: OTGW-firmware.ino.bin -> OTGW-firmware-esp32-otgw32.ino.bin
            new_name = file_path.name.replace(".ino.bin", f"-{asset_slug(target)}.ino.bin")
            process_artifact(file_path, build_dir, rename_to=new_name)

    # Move any remaining artifacts from subdirectories in build/
    for pattern in ["**/*.ino.bin", "**/*.littlefs.bin"]:
        for file_path in build_dir.glob(pattern):
            if file_path.parent == build_dir:
                continue
            process_artifact(file_path, build_dir)

    if moved:
        print_success(f"Consolidated {len(moved)} artifact(s) to build root")

    # Remove empty subdirectories in build/ (TASK-2988: only the empty ones; a directory that holds a file, such as the saved artifacts of an
    # earlier build, stays)
    for item in sorted(build_dir.iterdir()):
        if item.is_dir():
            if any(p.is_file() for p in item.rglob("*")):
                print_info(f"Kept non-empty directory: {item.name}")
                continue
            try:
                shutil.rmtree(item)
                print_info(f"Removed directory: {item.name}")
            except Exception as e:
                print_warning(f"Could not remove {item.name}: {e}")

    print_success(f"Build directory cleaned [{tcfg['name']}]")


def _rename_artifact(src, dst):
    """Rename src to dst. An existing dst (a rebuild of the same githash) is replaced: Path.rename() raises FileExistsError [WinError 183]
    on Windows (TASK-2988)."""
    if dst.exists():
        print_warning(f"{dst.name} exists from an earlier build of this version: replaced by the new one")
    try:
        src.replace(dst)
    except OSError as e:
        # a reader that holds dst open without FILE_SHARE_DELETE (esptool, a Python open()) makes replace() raise PermissionError
        print_error(f"Cannot replace {dst.name}: {e}. Close whatever holds it (a flash tool, a file explorer) and build again.")
        sys.exit(1)


def rename_build_artifacts(project_dir, semver, target):
    """Rename build artifacts with version number for the given target"""
    tcfg = TARGETS[target]
    print_step(f"Renaming build artifacts [{tcfg['name']}]")

    build_dir = config.BUILD_DIR
    if not build_dir.exists():
        print_warning("Build directory not found, skipping rename")
        return

    renamed = []

    # Rename firmware binaries that belong to this target
    for file_path in build_dir.glob(f"*-{asset_slug(target)}.ino.bin"):
        new_name = file_path.stem.replace(".ino", "") + f"-{semver}.ino.bin"
        new_path = file_path.parent / new_name
        _rename_artifact(file_path, new_path)
        renamed.append(new_path)
        print_info(f"Renamed: {file_path.name} -> {new_name}")

    # Rename filesystem binaries that belong to this target
    for file_path in build_dir.glob(f"*-{asset_slug(target)}.littlefs.bin"):
        base_name = file_path.stem.replace(".littlefs", "")
        new_name = base_name + f"-{semver}.littlefs.bin"
        new_path = file_path.parent / new_name
        _rename_artifact(file_path, new_path)
        renamed.append(new_path)
        print_info(f"Renamed: {file_path.name} -> {new_name}")

    # Rename ELF file that belongs to this target
    for file_path in build_dir.glob(f"*-{asset_slug(target)}.elf"):
        new_name = file_path.stem + f"-{semver}.elf"
        new_path = file_path.parent / new_name
        _rename_artifact(file_path, new_path)
        renamed.append(new_path)
        print_info(f"Renamed: {file_path.name} -> {new_name}")

    if renamed:
        print_success(f"Renamed {len(renamed)} artifact(s)")

    return renamed


def copy_flash_scripts(project_dir):
    """Copy the standalone flash scripts (flash_otgw.bat / flash_otgw.sh) into
    build/ so they ship alongside the .bin artifacts in release zips.

    The scripts are self-contained: they download Espressif's standalone
    esptool binary on first run, so end-users don't need Python.
    """
    build_dir = project_dir / "build"
    if not build_dir.exists():
        return

    copied = []
    for script_name in ("flash_otgw.bat", "flash_otgw.sh"):
        src = project_dir / script_name
        if not src.exists():
            continue
        dst = build_dir / script_name
        try:
            if script_name.endswith(".bat"):
                text = src.read_text(encoding="utf-8")
                text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
                dst.write_text(text, encoding="utf-8", newline="")
            else:
                shutil.copy2(src, dst)
            # Preserve executable bit for the .sh on POSIX hosts so a release
            # zip carrying mode-bits keeps it directly runnable.
            if script_name.endswith(".sh") and platform.system() != "Windows":
                os.chmod(dst, 0o755)
            copied.append(script_name)
        except Exception as e:
            print_warning(f"Could not copy {script_name} to build/: {e}")

    if copied:
        print_info(f"Copied flash scripts to build/: {', '.join(copied)}")


def _zip_add(zf, arcname, data, mode=0o644, mtime=None):
    """Add one entry to a distribution zip with a Unix mode and a real date.

    zipfile on Windows stamps create_system=0 (MS-DOS); Info-ZIP unzip on Linux
    then ignores the Unix mode in external_attr, so a .sh unpacks as
    -rw-r--r-- (TASK-1505). Forcing create_system=3 makes unzip honour the mode.
    mtime is a POSIX timestamp (default: now), clamped to the zip minimum of 1980.
    """
    if isinstance(data, str):
        data = data.encode("utf-8")
    year, month, day, hour, minute, sec = time.localtime(
        time.time() if mtime is None else mtime)[:6]
    if year < 1980:
        year, month, day, hour, minute, sec = 1980, 1, 1, 0, 0, 0
    info = zipfile.ZipInfo(arcname, (year, month, day, hour, minute, sec))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3  # Unix
    info.external_attr = (0o100000 | mode) << 16
    zf.writestr(info, data, compresslevel=9)


def _capture_local_modules(capture_py):
    """The scripts/<name>.py files that capture_py imports (top-level absolute imports, anywhere in the file),
    in name order. TASK-2917."""
    import ast
    names = set()
    for node in ast.walk(ast.parse(capture_py.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    here = capture_py.parent
    return [here / f"{n}.py" for n in sorted(names) if n != capture_py.stem and (here / f"{n}.py").is_file()]


def create_distribution_zip(project_dir, semver, target):
    """Create a per-target distribution zip: one complete package for USB
    flashing, the one-time migration, WiFi updates and capture logs.

    Output: build/OTGW-firmware-<target>-<semver>-flash.zip containing
        OTGW-firmware-<target>-<semver>-merged-full.bin
        OTGW-firmware-<target>-<semver>-migrate-0x0.bin / -migrate-rest.bin
        OTGW-firmware-<target>-<semver>.ino.bin / .littlefs.bin
        flash_otgw.bat, flash_otgw.sh
        capture-mqtt-debug.bat, capture-mqtt-debug.sh, capture-mqtt-debug-macos.sh
        otgw_capture.py, vendor/paho_mqtt-<ver>-py3-none-any.whl (ADR-202)
        the scripts/*.py modules otgw_capture.py imports, e.g. sat_log_to_csv.py (TASK-2917)
        README.txt, README_NL.txt

    The loose .ino.bin / .littlefs.bin are what /update takes over WiFi, and
    what 'flash_otgw --update' picks up from its own folder (TASK-1263).
    """
    tcfg = TARGETS[target]
    build_dir = project_dir / "build"

    # Locate merged-full bin produced earlier in this build run.
    if semver and semver != "unknown":
        merged_pattern = f"OTGW-firmware-{asset_slug(target)}-{semver}-merged-full.bin"
    else:
        merged_pattern = f"OTGW-firmware-{asset_slug(target)}-merged-full.bin"
    merged_full = build_dir / merged_pattern

    if not merged_full.exists():
        candidates = sorted(build_dir.glob(f"OTGW-firmware-{asset_slug(target)}-*-merged-full.bin"))
        if candidates:
            merged_full = candidates[-1]
        else:
            print_warning(
                f"Skipping distribution zip for {tcfg['name']}: no merged-full bin found "
                f"(expected {merged_pattern})"
            )
            return None

    # Locate flash helper scripts in project root.
    flash_bat = project_dir / "flash_otgw.bat"
    flash_sh  = project_dir / "flash_otgw.sh"
    missing = [s.name for s in (flash_bat, flash_sh) if not s.exists()]
    if missing:
        print_warning(
            f"Skipping distribution zip for {tcfg['name']}: missing flash script(s): "
            f"{', '.join(missing)}"
        )
        return None

    # The loose app and filesystem images of the same build sit next to the
    # merged-full image and share its name stem.
    stem = merged_full.name[:-len("-merged-full.bin")]
    app_bin = build_dir / f"{stem}.ino.bin"
    fs_bin = build_dir / f"{stem}.littlefs.bin"
    missing = [p.name for p in (app_bin, fs_bin) if not p.exists()]
    if missing:
        print_warning(
            f"Skipping distribution zip for {tcfg['name']}: missing image(s): "
            f"{', '.join(missing)}"
        )
        return None

    # Capture tool for log reports (ADR-202): the Python tool, its vendored
    # paho-mqtt wheel, and the Windows .bat / Linux and macOS .sh launchers.
    scripts_dir = project_dir / "scripts"
    capture_bat = scripts_dir / "capture-mqtt-debug.bat"
    capture_shs = [scripts_dir / "capture-mqtt-debug.sh", scripts_dir / "capture-mqtt-debug-macos.sh"]
    capture_py = scripts_dir / "otgw_capture.py"
    capture_wheels = sorted((scripts_dir / "vendor").glob("paho_mqtt-*-py3-none-any.whl"))
    missing = [p.name for p in [capture_bat, *capture_shs, capture_py] if not p.exists()]
    # TASK-2917: the modules otgw_capture.py imports from scripts/ (sat_log_to_csv for the telnet.log CSV) ship
    # next to it, read from its own imports so a new helper cannot be forgotten.
    capture_mods = _capture_local_modules(capture_py) if capture_py.exists() else []
    if not capture_wheels:
        missing.append("vendor/paho_mqtt-*.whl")
    if missing:
        print_warning(
            f"Skipping distribution zip for {tcfg['name']}: missing capture script(s): "
            f"{', '.join(missing)}"
        )
        return None

    zip_name = f"OTGW-firmware-{asset_slug(target)}-{semver}-flash.zip" if semver and semver != "unknown" \
               else f"OTGW-firmware-{asset_slug(target)}-flash.zip"
    zip_path = build_dir / zip_name

    print_step(f"Creating distribution zip [{tcfg['name']}]")
    print_info(f"Zip: {zip_name}")
    print_info(f"  + {merged_full.name}  (factory reset flash)")
    print_info(f"  + {app_bin.name}  (firmware, WiFi update / --update)")
    print_info(f"  + {fs_bin.name}  (filesystem, WiFi update / --update)")
    print_info(f"  + flash_otgw.bat")
    print_info(f"  + flash_otgw.sh")
    print_info(f"  + capture-mqtt-debug.bat / .sh / -macos.sh + otgw_capture.py + vendor/{capture_wheels[0].name}")
    print_info(f"  + README.txt      (English)")
    print_info(f"  + README_NL.txt   (Nederlands)")

    readme_en = _build_readme_en(target, tcfg, merged_full.name, None, semver)
    readme_nl = _build_readme_nl(target, tcfg, merged_full.name, None, semver)

    try:
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            # Factory-reset bin used by the flash scripts.
            # Every entry goes through _zip_add (Unix mode, real date; TASK-1505).
            def add_file(path, arcname=None, data=None, mode=0o644):
                _zip_add(zf, arcname or path.name,
                         path.read_bytes() if data is None else data,
                         mode, path.stat().st_mtime)

            add_file(merged_full)
            # TASK-1223.8: migration images for the one-time move to the
            # safeboot layout (flash_otgw --migrate), when this build made them.
            for part in migration_slice_paths(merged_full):
                if part.exists():
                    add_file(part)
                    print_info(f"  + {part.name}  (one-time layout migration)")
            add_file(app_bin)
            add_file(fs_bin)

            # Windows batch scripts: force CRLF line endings for cmd.exe.
            for bat in (flash_bat, capture_bat):
                bat_text = bat.read_text(encoding="utf-8")
                bat_text = bat_text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
                add_file(bat, data=bat_text.encode("utf-8"))

            # Unix shell scripts: force LF endings and mode 0755 (create_system=3
            # makes Info-ZIP unzip keep +x on Linux).
            for sh in (flash_sh, *capture_shs):
                add_file(sh, data=sh.read_bytes().replace(b"\r\n", b"\n"), mode=0o755)

            # The capture tool the launchers run (they start it via python, so
            # it needs no +x), and the MQTT client it imports straight from the
            # wheel (zipimport), so the wheel ships as-is.
            add_file(capture_py)
            for mod in capture_mods:
                add_file(mod)
                print_info(f"  + {mod.name}  (imported by otgw_capture.py)")
            add_file(capture_wheels[0], arcname=f"vendor/{capture_wheels[0].name}")

            _zip_add(zf, "README.txt", readme_en)
            _zip_add(zf, "README_NL.txt", readme_nl)

        size_kb = zip_path.stat().st_size / 1024
        print_success(f"Created distribution zip: {zip_name} ({size_kb:.1f} KB)")
        return zip_path

    except Exception as e:
        print_error(f"Failed to create distribution zip for {tcfg['name']}: {e}")
        return None


def archive_build_artifacts(project_dir, semver):
    """Compress every build artifact into a single per-build zip outside the repo.

    The semver already embeds the git short hash (e.g. 1.7.0-beta.4+84918da), so
    each build becomes one immutable <semver>.zip under config.ARCHIVE_DIR
    (../OTGW-build-archive by default, outside the working tree). Keeps the exact
    .elf for any shipped or bisect build so an ESP32 panic backtrace can be decoded
    with addr2line long after build/ has been overwritten. .bin
    (firmware/filesystem/merged) and .zip (flash bundles) are archived alongside so
    a build is fully reproducible from its zip.
    """
    print_step("Archiving build")

    build_dir = config.BUILD_DIR
    if not build_dir.exists():
        print_warning("Build directory not found, skipping archive")
        return None

    # Sanitize semver for use as a file name (defensive; normally safe).
    safe = re.sub(r'[\\/:*?"<>|]', '_', semver).strip() or "unknown"
    archive_root = config.ARCHIVE_DIR
    archive_root.mkdir(parents=True, exist_ok=True)

    artifacts = (list(build_dir.glob("*.bin"))
                 + list(build_dir.glob("*.elf"))
                 + list(build_dir.glob("*.zip")))
    if not artifacts:
        print_warning("No artifacts to archive")
        return None

    zip_path = archive_root / f"{safe}.zip"
    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for art in artifacts:
                zf.write(str(art), art.name)
    except OSError as e:
        print_warning(f"Could not write archive {zip_path.name}: {e}")
        return None

    size_mb = zip_path.stat().st_size / (1024 * 1024)
    print_success(f"Archived {len(artifacts)} artifact(s) -> {zip_path} ({size_mb:.1f} MB)")
    return zip_path


def _build_distribution_readme(target, tcfg, merged_full_name, upgrade_bin_name, semver):
    """Backwards-compatible alias: returns the English README.

    Older callers passed no language argument. Use the language-explicit
    helpers (`_build_readme_en` / `_build_readme_nl`) for new code.
    """
    return _build_readme_en(target, tcfg, merged_full_name, upgrade_bin_name, semver)


def _build_readme_en(target, tcfg, merged_full_name, upgrade_bin_name, semver):
    """English README.txt that ships in every distribution zip.

    Structure:
      - About the OTGW (one paragraph for newcomers)
      - Quick Start (physical procedure + script run)
      - Archive contents (every file explained)
      - Flash behavior (factory reset)
      - First-time setup (AP, captive portal, network join)
      - Routine use (Web UI, telnet, REST, MQTT, OTA)
      - Troubleshooting (common failure modes per OS)
      - Recovery (manual download mode)
      - FAQ (most-asked questions)
      - Where to get help

    Hostname / AP-SSID values come from src/OTGW-firmware/OTGW-firmware.h
    (_HOSTNAME = "OTGW2") combined with the full MAC address; see the
    AP construction in networkStuff.ino startWiFi().
    """
    boot_hint = (
        "On an ESP32-S3 board you usually do NOT need to press anything;\n"
        "     the built-in USB-Serial JTAG can put the chip in download mode\n"
        "     on its own. If the script reports 'no serial data' or\n"
        "     'failed to connect', hold the BOOT button while plugging\n"
        "     the USB cable in, then release BOOT and re-run the script."
    )

    return (
        f"OTGW-firmware {semver} - {tcfg['name']}\n"
        f"================================================================\n"
        f"\n"
        f"A Dutch translation of this file is included as README_NL.txt.\n"
        f"\n"
        f"About the OpenTherm Gateway\n"
        f"---------------------------\n"
        f"The OpenTherm Gateway (OTGW) sits between your boiler and your\n"
        f"thermostat, intercepting OpenTherm messages so you can monitor\n"
        f"and override what happens. This firmware adds a Web UI, an MQTT\n"
        f"bridge, a REST API, and Home Assistant auto-discovery on top.\n"
        f"\n"
        f"  ESP32-S3    more flash, more RAM, native USB, BLE for SAT\n"
        f"              integration.\n"
        f"\n"
        f"This archive flashes the {tcfg['name']} over USB. No Python\n"
        f"required; the flash script self-downloads Espressif's standalone\n"
        f"esptool on first run.\n"
        f"\n"
        f"Quick Start\n"
        f"-----------\n"
        f"  1) Connect the {tcfg['name']} board via USB.\n"
        f"     {boot_hint}\n"
        f"  2) Run the flash script for your operating system:\n"
        f"        Windows:        double-click flash_otgw.bat\n"
        f"        Linux / macOS:  ./flash_otgw.sh   (in a terminal)\n"
        f"     A menu asks what to do. Choose 4 (factory reset) for a NEW or\n"
        f"     blank board; choose 1 (update) only for a unit that already\n"
        f"     runs 2.x. Factory reset asks you to type ERASE first.\n"
        f"     Option 1 keeps your WiFi login and your settings: it saves them\n"
        f"     from the unit first (it asks for the unit's IP address) and puts\n"
        f"     them back. Option 2 updates the firmware only: your settings\n"
        f"     stay, but the web pages stay old and the web UI shows \"The web\n"
        f"     files do not match the firmware\" until you repair them on its\n"
        f"     update page. Option 3 also writes the web pages and resets your\n"
        f"     settings (hostname too); it asks you to type RESET.\n"
        f"     Optional targeting flags:\n"
        f"        --port <port>   choose the serial port\n"
        f"        --baud <rate>   override the default baud rate\n"
        f"        --bin <file>    use a specific merged-full image\n"
        f"  3) The script downloads esptool (~8 MB) on first run,\n"
        f"     erases flash, and writes firmware plus filesystem.\n"
        f"     The on-board status LED should pulse during transfer.\n"
        f"  4) The board reboots automatically. Continue with First-time\n"
        f"     setup below; this flash flow removes existing WiFi and\n"
        f"     application settings.\n"
        f"\n"
        f"Archive contents\n"
        f"----------------\n"
        f"  {merged_full_name}\n"
        f"      Factory image: bootloader + partitions + app + filesystem.\n"
        f"      Used by 'flash_otgw.*'. The script erases flash first,\n"
        f"      then writes this image from offset 0x0. WiFi credentials,\n"
        f"      NVS, LittleFS settings, and application config are removed.\n"
        f"\n"
        f"  *-migrate-0x0.bin and *-migrate-rest.bin\n"
        f"      One-time move of a unit to the current flash layout, used\n"
        f"      by 'flash_otgw.* --migrate'. Together they hold the same\n"
        f"      image, minus the area that stores the WiFi credentials.\n"
        f"\n"
        f"  *.ino.bin\n"
        f"      Firmware only. Upload it over WiFi on /update (see Routine\n"
        f"      use), or let 'flash_otgw.* --update' write it over USB.\n"
        f"\n"
        f"  *.littlefs.bin\n"
        f"      Filesystem only (web UI files). Upload it over WiFi on\n"
        f"      /update after the firmware, or write it with\n"
        f"      'flash_otgw.* --update'.\n"
        f"\n"
        f"  flash_otgw.bat\n"
        f"      Windows flash tool. Double-click or run from cmd.exe.\n"
        f"      Downloads Espressif's standalone esptool on first run.\n"
        f"\n"
        f"  flash_otgw.sh\n"
        f"      Linux / macOS flash tool. Run with ./flash_otgw.sh in a\n"
        f"      terminal. Downloads esptool on first run via curl or wget.\n"
        f"      On Linux it auto-escalates with sudo when the user is not\n"
        f"      in the dialout group.\n"
        f"\n"
        f"  capture-mqtt-debug.bat (Windows)\n"
        f"  capture-mqtt-debug.sh (Linux), capture-mqtt-debug-macos.sh (macOS)\n"
        f"      Record a debug log for a bug report: the telnet debug log,\n"
        f"      the MQTT stream and device info in one transcript. Run with\n"
        f"      --help for the options, and attach the transcript to your\n"
        f"      report on Discord or GitHub. They run otgw_capture.py and\n"
        f"      need Python 3.9 or newer; without it the .bat (about 11 MB)\n"
        f"      and the .sh (about 65 MB; needs curl or wget) download a\n"
        f"      portable Python once.\n"
        f"      Keep otgw_capture.py, sat_log_to_csv.py and the vendor folder\n"
        f"      next to them.\n"
        f"\n"
        f"  README.txt        This file (English).\n"
        f"  README_NL.txt     Dutch translation of this file.\n"
        f"\n"
        f"Flash behavior\n"
        f"--------------\n"
        f"  Without arguments the flash scripts show a menu. Choice 4 is\n"
        f"  the factory reset: it erases flash, writes the merged-full\n"
        f"  image, and forces first-time setup on next boot. This also\n"
        f"  puts the unit on the current flash layout. Two other modes\n"
        f"  exist:\n"
        f"\n"
        f"    --migrate --host <ip> [--password <pw>]\n"
        f"        One-time move of a unit on the old flash layout to the\n"
        f"        current one. Saves settings.ini over the network, writes\n"
        f"        the migrate images, keeps WiFi, then restores and checks\n"
        f"        settings.ini. A copy stays in the 'backup' folder.\n"
        f"    --update\n"
        f"        Writes firmware and/or filesystem over USB and keeps WiFi.\n"
        f"        Without --app/--fs it uses the .ino.bin and .littlefs.bin\n"
        f"        from this folder.\n"
        f"        Writing the filesystem resets the settings. Refuses a\n"
        f"        unit that still has the old layout; migrate it first.\n"
        f"\n"
        f"  If an update that keeps your settings stops half way, remove\n"
        f"  the USB cable and all other power for 10 seconds, connect the\n"
        f"  unit again and run the tool again from the same folder with\n"
        f"  the same choices: it finds the settings it saved in the backup\n"
        f"  folder and finishes the update. If the unit has other settings\n"
        f"  by then, it asks which ones to keep; if they cannot be read,\n"
        f"  it asks before it uses the saved ones. --settings-from saved\n"
        f"  or --settings-from unit answers this beforehand.\n"
        f"\n"
        f"  After the device is configured, update the firmware over WiFi\n"
        f"  (see Routine use).\n"
        f"\n"
        f"First-time setup (after flashing)\n"
        f"---------------------------------\n"
        f"  1) The board boots into Access Point mode if it has no\n"
        f"     stored WiFi credentials (always true after this flash).\n"
        f"  2) From your phone or laptop, connect to the open WiFi\n"
        f"     network 'OTGW2-XX:XX:XX:XX:XX:XX', where the suffix is\n"
        f"     the board's MAC address. There is no password.\n"
        f"  3) Most operating systems open a captive portal\n"
        f"     automatically. If yours does not, browse to\n"
        f"     http://192.168.4.1/ manually.\n"
        f"  4) Enter your home WiFi SSID and password. Save.\n"
        f"  5) The board reboots and joins your network. Find it via:\n"
        f"        - http://otgw2.local/ (if your router supports mDNS)\n"
        f"        - The IP shown in your router's DHCP client list\n"
        f"  6) Open the Web UI to verify version, configure MQTT and\n"
        f"     hostname, and start using the gateway.\n"
        f"\n"
        f"Routine use\n"
        f"-----------\n"
        f"  Web UI               http://otgw2.local/  (or the IP)\n"
        f"  Telnet debug log     port 23 (e.g. 'telnet otgw2.local')\n"
        f"  REST API             /api/v2/...\n"
        f"  MQTT                 configurable via Settings -> MQTT\n"
        f"  Home Assistant       MQTT auto-discovery is supported\n"
        f"\n"
        f"Firmware updates over WiFi:\n"
        f"  1) Open http://otgw2.local/update and click 'Restart into the\n"
        f"     firmware updater'. The unit restarts into a small updater\n"
        f"     (safeboot) at the same address.\n"
        f"  2) Upload the .ino.bin (not the littlefs or merged image).\n"
        f"     The unit restarts into the new firmware, about 15 s for\n"
        f"     2 MB. Settings and WiFi are kept.\n"
        f"  If an upload fails, or a new firmware crashes in its first\n"
        f"  30 seconds, the unit returns to the updater, which stays\n"
        f"  reachable over WiFi. The gateway does not run meanwhile.\n"
        f"\n"
        f"The filesystem (.littlefs.bin) is uploaded on the same /update\n"
        f"page, after the firmware. The running firmware writes its\n"
        f"settings and the Dallas sensor labels back after the upload.\n"
        f"Download settings.ini first anyway (File Explorer) as a\n"
        f"safety net. Heating-curve markers are not kept.\n"
        f"\n"
        f"Full guide: docs/guides/WIFI_FIRMWARE_UPDATE.md in the repo.\n"
        f"This archive holds everything: the USB images for the first\n"
        f"flash, the one-time migration and recovery, plus the .ino.bin\n"
        f"and .littlefs.bin for WiFi updates.\n"
        f"\n"
        f"Troubleshooting\n"
        f"---------------\n"
        f"  Board not detected by the script\n"
        f"      Hold the BOOT button on the board, plug in USB, then\n"
        f"      release BOOT. Re-run the script. This forces the chip\n"
        f"      into download mode regardless of what firmware is\n"
        f"      currently running.\n"
        f"\n"
        f"  'A fatal error occurred: Failed to connect to ESP32'\n"
        f"      Same as above, the chip is not in download mode. Try\n"
        f"      the manual BOOT button procedure. If that still fails,\n"
        f"      try a different USB cable (some are charge-only and\n"
        f"      have no data lines) or a different USB port.\n"
        f"\n"
        f"  Windows: 'No driver found' or no COM port appears\n"
        f"      The ESP32-S3 uses a built-in USB-Serial JTAG and\n"
        f"      works without an external driver on Windows 10/11. If no\n"
        f"      COM port appears, try a different USB cable (some are\n"
        f"      charge-only) or a different USB port.\n"
        f"\n"
        f"  Linux: 'Permission denied' on /dev/ttyUSB0 or /dev/ttyACM0\n"
        f"      The script auto-escalates to sudo if your user is not\n"
        f"      in the dialout group. The cleaner permanent fix:\n"
        f"          sudo usermod -aG dialout $USER\n"
        f"      then log out and back in (or run 'newgrp dialout') so\n"
        f"      the new group membership takes effect.\n"
        f"\n"
        f"  macOS: 'cu.usbmodem* not found'\n"
        f"      The ESP32-S3 appears as /dev/cu.usbmodem*\n"
        f"      without any driver install. If it does not show up, try\n"
        f"      a different USB cable or port.\n"
        f"\n"
        f"  Flash succeeds but the board never connects to WiFi\n"
        f"      The flash script removes WiFi credentials. Connect to the\n"
        f"      OTGW access point and redo first-time setup. If the access\n"
        f"      point does not appear, re-run the script with the manual\n"
        f"      BOOT procedure from the recovery section below.\n"
        f"\n"
        f"  Web UI shows old version after a flash\n"
        f"      Hard-reload your browser (Ctrl-F5 / Cmd-Shift-R). The\n"
        f"      Web UI's static assets are cached aggressively to keep\n"
        f"      the on-device flash hits down.\n"
        f"\n"
        f"  After flash: board boots into AP mode every time\n"
        f"      This is expected after factory reset until WiFi is saved.\n"
        f"      Reconfigure once via the AP; on subsequent boots the\n"
        f"      board joins the saved network automatically.\n"
        f"\n"
        f"Recovery\n"
        f"--------\n"
        f"  If the board is bricked or stuck in a boot loop, the\n"
        f"  simplest fix is to re-run the flash script. It wipes all NVS,\n"
        f"  OTA, app and filesystem partitions, writes a fresh factory\n"
        f"  image, and forces first-time setup on next boot.\n"
        f"\n"
        f"  Hardware-level recovery: hold BOOT, plug in USB, release\n"
        f"  BOOT, then re-run the flash script. The chip enters\n"
        f"  download mode even if the on-flash bootloader is corrupt.\n"
        f"\n"
        f"  Stuck in the firmware updater after a failed WiFi update?\n"
        f"  Open http://<unit>/ and upload a working .ino.bin. Without\n"
        f"  stored WiFi the updater opens an access point named\n"
        f"  '<hostname>-safeboot'; connect and open http://192.168.4.1/.\n"
        f"\n"
        f"Frequently Asked Questions\n"
        f"--------------------------\n"
        f"  Q: Which hardware does this firmware run on?\n"
        f"  A: ESP32-S3 boards: plenty of RAM and flash, native USB,\n"
        f"     and Bluetooth (used for SAT integration). Build flags pick\n"
        f"     the variant (OTDirect, PIC, or combo).\n"
        f"\n"
        f"  Q: Can I update over WiFi once the board is on WiFi?\n"
        f"  A: Yes, once the unit is on the current flash layout (after\n"
        f"     this factory flash, or after one '--migrate'). Use the\n"
        f"     .ino.bin (firmware) and .littlefs.bin (filesystem) from\n"
        f"     this archive. Firmware goes through the updater, see\n"
        f"     Routine use above.\n"
        f"\n"
        f"  Q: I lost my WiFi credentials. How do I get back into the\n"
        f"     access point?\n"
        f"  A: Re-run the flash script. That clears NVS and forces the\n"
        f"     board back into AP mode on next boot.\n"
        f"\n"
        f"  Q: Which version is currently flashed?\n"
        f"  A: Check the Web UI Information page, or:\n"
        f"        - http://otgw2.local/api/v2/device/info  (REST)\n"
        f"        - the publish on MQTT topic '<root>/version' (MQTT)\n"
        f"\n"
        f"  Q: Can I downgrade to an older version?\n"
        f"  A: Yes, by flashing an older release zip. Note that older\n"
        f"     firmware may not understand newer settings stored in\n"
        f"     LittleFS; if you see odd behaviour after a downgrade,\n"
        f"     re-run the flash script to start from a clean filesystem.\n"
        f"\n"
        f"Where to get help\n"
        f"-----------------\n"
        f"  Discord:       https://discord.gg/zjW3ju7vGQ\n"
        f"                 The OTGW community Discord. Best place for\n"
        f"                 quick questions, log analysis, and getting\n"
        f"                 unstuck. Channels in both English and Dutch.\n"
        f"  Documentation: https://github.com/rvdbreemen/OTGW-firmware\n"
        f"  Issues:        https://github.com/rvdbreemen/OTGW-firmware/issues\n"
        f"\n"
        f"License & credits\n"
        f"-----------------\n"
        f"  See the project README and the LICENSE file in the repo\n"
        f"  for licensing details and the authors of the upstream PIC\n"
        f"  firmware (Schelte Bron) and this WiFi/ESP firmware.\n"
    )


def _build_readme_nl(target, tcfg, merged_full_name, upgrade_bin_name, semver):
    """Nederlandse README_NL.txt die meeloopt in elke distribution-zip.

    Zelfde structuur en informatie als de Engelse versie. Geen em-dashes
    (per project conventie); gebruikt dubbelepunten, punten, komma's en
    haakjes als alternatief.
    """
    boot_hint = (
        "Bij een ESP32-S3-bord hoef je meestal niets in te drukken; de\n"
        "     ingebouwde USB-Serial JTAG kan de chip zelf in download-\n"
        "     mode zetten. Als het script meldt 'no serial data' of\n"
        "     'failed to connect', houd dan de BOOT-knop ingedrukt\n"
        "     terwijl je de USB-kabel insteekt, laat BOOT los en draai\n"
        "     het script opnieuw."
    )

    return (
        f"OTGW-firmware {semver} - {tcfg['name']}\n"
        f"================================================================\n"
        f"\n"
        f"An English version of this file is included as README.txt.\n"
        f"\n"
        f"Over de OpenTherm Gateway\n"
        f"-------------------------\n"
        f"De OpenTherm Gateway (OTGW) zit tussen je CV-ketel en je\n"
        f"thermostaat in en luistert OpenTherm-berichten af. Daardoor\n"
        f"kun je monitoren wat er gebeurt en eventueel sturen of\n"
        f"overschrijven. Deze firmware voegt daar een Web UI, een\n"
        f"MQTT-bridge, een REST API en Home Assistant auto-discovery\n"
        f"aan toe.\n"
        f"\n"
        f"  ESP32-S3    meer flash, meer RAM, native USB, BLE voor\n"
        f"              SAT-integratie.\n"
        f"\n"
        f"Dit archief flasht de {tcfg['name']} via USB. Geen Python\n"
        f"vereist; het flash-script downloadt Espressif's standalone\n"
        f"esptool zelf bij de eerste keer draaien.\n"
        f"\n"
        f"Snelstart\n"
        f"---------\n"
        f"  1) Sluit de {tcfg['name']} aan via USB.\n"
        f"     {boot_hint}\n"
        f"  2) Draai het flash-script voor jouw besturingssysteem:\n"
        f"        Windows:        dubbelklik op flash_otgw.bat\n"
        f"        Linux / macOS:  ./flash_otgw.sh   (in een terminal)\n"
        f"     Een menu vraagt wat je wilt. Kies 4 (fabrieksreset) voor een\n"
        f"     NIEUW of leeg bord; kies 1 (update) alleen voor een unit die al\n"
        f"     2.x draait. Bij fabrieksreset moet je eerst ERASE typen.\n"
        f"     Optie 1 behoudt je WiFi-login en je instellingen: ze worden\n"
        f"     eerst uit de unit opgeslagen (het menu vraagt het IP-adres van\n"
        f"     de unit) en daarna teruggezet. Optie 2 werkt alleen de firmware\n"
        f"     bij: je instellingen blijven, maar de webpagina's blijven oud en\n"
        f"     de web-UI toont \"The web files do not match the firmware\" tot je\n"
        f"     ze repareert op de updatepagina. Optie 3 schrijft ook de\n"
        f"     webpagina's en zet je instellingen terug naar de\n"
        f"     standaardwaarden (de hostnaam ook); het menu vraagt je RESET te\n"
        f"     typen.\n"
        f"     Optionele doel-vlaggen:\n"
        f"        --port <poort>  kies de seriele poort\n"
        f"        --baud <rate>   overschrijf de standaard baudrate\n"
        f"        --bin <file>    gebruik een specifieke merged-full image\n"
        f"  3) Het script downloadt esptool (~8 MB) bij de eerste keer,\n"
        f"     wist flash en schrijft firmware plus bestandssysteem.\n"
        f"     De status-LED op het bord knippert tijdens het overzetten.\n"
        f"  4) Het bord start automatisch opnieuw op. Ga verder met de\n"
        f"     Eerste configuratie hieronder; deze flash-flow verwijdert\n"
        f"     bestaande WiFi- en applicatie-instellingen.\n"
        f"\n"
        f"Inhoud van het archief\n"
        f"----------------------\n"
        f"  {merged_full_name}\n"
        f"      Fabrieksimage: bootloader + partities + app +\n"
        f"      bestandssysteem. Wordt gebruikt door 'flash_otgw.*'\n"
        f"      Het script wist flash eerst en schrijft daarna deze image\n"
        f"      vanaf offset 0x0. WiFi-credentials, NVS, LittleFS-\n"
        f"      instellingen en applicatieconfig worden verwijderd.\n"
        f"\n"
        f"  *-migrate-0x0.bin en *-migrate-rest.bin\n"
        f"      Eenmalige overstap van een unit naar de huidige flash-\n"
        f"      indeling, gebruikt door 'flash_otgw.* --migrate'. Samen\n"
        f"      bevatten ze dezelfde image, zonder het deel waarin de\n"
        f"      WiFi-gegevens staan.\n"
        f"\n"
        f"  *.ino.bin\n"
        f"      Alleen de firmware. Upload via WiFi op /update (zie\n"
        f"      Dagelijks gebruik), of laat 'flash_otgw.* --update' hem\n"
        f"      via USB schrijven.\n"
        f"\n"
        f"  *.littlefs.bin\n"
        f"      Alleen het bestandssysteem (de web-UI-bestanden). Upload\n"
        f"      via WiFi op /update na de firmware, of schrijf hem met\n"
        f"      'flash_otgw.* --update'.\n"
        f"\n"
        f"  flash_otgw.bat\n"
        f"      Windows flash-tool. Dubbelklik of draai vanuit cmd.exe.\n"
        f"      Downloadt Espressif's standalone esptool bij de\n"
        f"      eerste keer draaien.\n"
        f"\n"
        f"  flash_otgw.sh\n"
        f"      Linux / macOS flash-tool. Draai met ./flash_otgw.sh in\n"
        f"      een terminal. Downloadt esptool bij eerste keer via\n"
        f"      curl of wget. Op Linux escaleert hij automatisch naar\n"
        f"      sudo als je niet in de dialout-groep zit.\n"
        f"\n"
        f"  capture-mqtt-debug.bat (Windows)\n"
        f"  capture-mqtt-debug.sh (Linux), capture-mqtt-debug-macos.sh (macOS)\n"
        f"      Leggen een debuglog vast voor een foutmelding: de telnet-\n"
        f"      debuglog, de MQTT-stroom en de device-info in een\n"
        f"      transcript. Draai met --help voor de opties en voeg het\n"
        f"      transcript toe aan je melding op Discord of GitHub. Ze\n"
        f"      starten otgw_capture.py en hebben Python 3.9 of nieuwer\n"
        f"      nodig; zonder Python halen de .bat (ongeveer 11 MB) en de .sh\n"
        f"      (ongeveer 65 MB; heeft curl of wget nodig) eenmalig een losse\n"
        f"      Python op.\n"
        f"      Laat otgw_capture.py, sat_log_to_csv.py en de map vendor\n"
        f"      ernaast staan.\n"
        f"\n"
        f"  README.txt        Engelse versie van dit bestand.\n"
        f"  README_NL.txt     Dit bestand (Nederlands).\n"
        f"\n"
        f"Flash-gedrag\n"
        f"-------------\n"
        f"  Zonder argumenten tonen de flash-scripts een menu. Keuze 4 is\n"
        f"  de factory reset: die wist flash, schrijft de merged-full image\n"
        f"  en forceert de eerste configuratie bij de volgende start.\n"
        f"  Daarmee staat de unit ook meteen op de huidige flash-indeling.\n"
        f"  Er zijn nog twee andere modi:\n"
        f"\n"
        f"    --migrate --host <ip> [--password <wachtwoord>]\n"
        f"        Eenmalige overstap van een unit op de oude flash-\n"
        f"        indeling naar de huidige. Bewaart settings.ini via het\n"
        f"        netwerk, schrijft de migrate-images, houdt WiFi, en zet\n"
        f"        settings.ini daarna terug en controleert die. Een kopie\n"
        f"        blijft in de map 'backup'.\n"
        f"    --update\n"
        f"        Schrijft firmware en/of bestandssysteem via USB en houdt\n"
        f"        WiFi. Zonder --app/--fs neemt hij de .ino.bin en\n"
        f"        .littlefs.bin uit deze map. Het bestandssysteem\n"
        f"        schrijven zet de instellingen\n"
        f"        terug. Weigert een unit die nog de oude indeling heeft;\n"
        f"        migreer die eerst.\n"
        f"\n"
        f"  Stopt een update die je instellingen behoudt halverwege, haal\n"
        f"  dan de USB-kabel en alle andere voeding 10 seconden los, sluit\n"
        f"  de unit weer aan en start het programma opnieuw vanuit\n"
        f"  dezelfde map met dezelfde keuzes: het vindt de bewaarde\n"
        f"  instellingen in de map backup en maakt de update af. Heeft de\n"
        f"  unit dan andere instellingen, dan vraagt het welke je wilt\n"
        f"  houden; zijn ze niet te lezen, dan vraagt het eerst of het de\n"
        f"  bewaarde mag gebruiken. --settings-from saved of\n"
        f"  --settings-from unit geeft dat antwoord vooraf.\n"
        f"\n"
        f"  Update na configuratie de firmware via WiFi (zie Dagelijks\n"
        f"  gebruik).\n"
        f"\n"
        f"Eerste configuratie (na flashen)\n"
        f"--------------------------------\n"
        f"  1) Het bord start in Access Point modus als er geen WiFi-\n"
        f"     credentials zijn opgeslagen (altijd zo na deze flash).\n"
        f"  2) Verbind vanaf je telefoon of laptop met het open WiFi-\n"
        f"     netwerk 'OTGW2-XX:XX:XX:XX:XX:XX', waarbij de suffix het\n"
        f"     MAC-adres van het bord is. Geen wachtwoord.\n"
        f"  3) De meeste OS'en openen automatisch een captive portal.\n"
        f"     Zo niet, browse handmatig naar http://192.168.4.1/.\n"
        f"  4) Vul je thuisnetwerk SSID en wachtwoord in. Opslaan.\n"
        f"  5) Het bord start opnieuw op en sluit aan op je netwerk.\n"
        f"     Vind het via:\n"
        f"        - http://otgw2.local/ (als je router mDNS ondersteunt)\n"
        f"        - Het IP-adres in de DHCP-clientlijst van je router\n"
        f"  6) Open de Web UI om de versie te verifiëren, MQTT en\n"
        f"     hostname te configureren, en de gateway in gebruik te\n"
        f"     nemen.\n"
        f"\n"
        f"Dagelijks gebruik\n"
        f"-----------------\n"
        f"  Web UI            http://otgw2.local/  (of het IP)\n"
        f"  Telnet debuglog   poort 23 ('telnet otgw2.local')\n"
        f"  REST API          /api/v2/...\n"
        f"  MQTT              instelbaar via Settings -> MQTT\n"
        f"  Home Assistant    MQTT auto-discovery wordt ondersteund\n"
        f"\n"
        f"Firmware-updates via WiFi:\n"
        f"  1) Open http://otgw2.local/update en klik op 'Restart into the\n"
        f"     firmware updater'. De unit herstart in een kleine updater\n"
        f"     (safeboot) op hetzelfde adres.\n"
        f"  2) Upload de .ino.bin (niet de littlefs- of merged-image).\n"
        f"     De unit herstart in de nieuwe firmware, ongeveer 15 s\n"
        f"     voor 2 MB. Instellingen en WiFi blijven behouden.\n"
        f"  Mislukt een upload, of crasht nieuwe firmware in de eerste\n"
        f"  30 seconden, dan gaat de unit terug naar de updater, die via\n"
        f"  WiFi bereikbaar blijft. De gateway draait dan niet.\n"
        f"\n"
        f"Het bestandssysteem (.littlefs.bin) upload je op dezelfde\n"
        f"/update-pagina, na de firmware. De draaiende firmware schrijft\n"
        f"zijn instellingen en de Dallas-sensorlabels na de upload\n"
        f"terug. Download settings.ini toch eerst (File Explorer) als\n"
        f"vangnet. Markers in de stooklijn blijven niet bewaard.\n"
        f"\n"
        f"Volledige handleiding: docs/guides/WIFI_FIRMWARE_UPDATE.md in\n"
        f"de repo. Dit archief bevat alles: de USB-images voor de eerste\n"
        f"flash, de eenmalige migratie en herstel, plus de .ino.bin en\n"
        f".littlefs.bin voor updates via WiFi.\n"
        f"\n"
        f"Probleemoplossing\n"
        f"-----------------\n"
        f"  Bord wordt niet gevonden door het script\n"
        f"      Houd de BOOT-knop op het bord ingedrukt, steek de USB\n"
        f"      kabel in en laat BOOT los. Draai het script opnieuw.\n"
        f"      Hierdoor komt de chip altijd in download-mode,\n"
        f"      ongeacht welke firmware er nu draait.\n"
        f"\n"
        f"  'A fatal error occurred: Failed to connect to ESP32'\n"
        f"      Hetzelfde verhaal: chip staat niet in download-mode.\n"
        f"      Probeer de handmatige BOOT-knopprocedure. Als dat ook\n"
        f"      niet werkt, probeer een andere USB-kabel (sommige zijn\n"
        f"      alleen voor opladen, zonder data) of een andere USB-\n"
        f"      poort.\n"
        f"\n"
        f"  Windows: 'No driver found' of geen COM-poort zichtbaar\n"
        f"      De ESP32-S3 gebruikt een ingebouwde USB-Serial\n"
        f"      JTAG en werkt zonder externe driver op Windows 10/11.\n"
        f"      Verschijnt er geen COM-poort, probeer dan een andere\n"
        f"      USB-kabel (sommige zijn alleen voor opladen) of poort.\n"
        f"\n"
        f"  Linux: 'Permission denied' op /dev/ttyUSB0 of /dev/ttyACM0\n"
        f"      Het script escaleert automatisch naar sudo als je niet\n"
        f"      in de dialout-groep zit. De nettere permanente fix:\n"
        f"          sudo usermod -aG dialout $USER\n"
        f"      Daarna uitloggen en weer inloggen (of 'newgrp dialout'\n"
        f"      draaien) zodat de nieuwe groepslidmaatschap actief\n"
        f"      wordt.\n"
        f"\n"
        f"  macOS: 'cu.usbmodem* not found'\n"
        f"      De ESP32-S3 verschijnt als /dev/cu.usbmodem*\n"
        f"      zonder driver-installatie. Verschijnt hij niet, probeer\n"
        f"      dan een andere USB-kabel of poort.\n"
        f"\n"
        f"  Flash lukt, maar het bord komt niet op WiFi\n"
        f"      Het flash-script verwijdert WiFi-credentials. Verbind\n"
        f"      met het OTGW access point en doe de eerste configuratie\n"
        f"      opnieuw. Verschijnt het access point niet, draai het\n"
        f"      script opnieuw met de handmatige BOOT-procedure uit\n"
        f"      de herstel-sectie hieronder.\n"
        f"\n"
        f"  Web UI toont oude versie na een flash\n"
        f"      Doe een hard reload van je browser (Ctrl-F5 / Cmd-\n"
        f"      Shift-R). De Web UI cachet zijn statische assets\n"
        f"      agressief om de flash-belasting laag te houden.\n"
        f"\n"
        f"  Na een flash: bord start telkens in AP-mode\n"
        f"      Dit is verwacht na factory reset totdat WiFi is opgeslagen.\n"
        f"      Configureer eenmalig via de AP; bij volgende starts sluit\n"
        f"      het bord vanzelf weer aan op het opgeslagen netwerk.\n"
        f"\n"
        f"Herstel\n"
        f"-------\n"
        f"  Als het bord 'gebricked' is of in een boot-loop hangt, is\n"
        f"  de simpelste oplossing het flash-script opnieuw draaien. Dat wist alle\n"
        f"  NVS-, OTA-, app- en filesystem-partities, schrijft een\n"
        f"  verse fabrieksimage en forceert de eerste configuratie\n"
        f"  bij de volgende start.\n"
        f"\n"
        f"  Hardware-niveau herstel: houd BOOT vast, steek USB in,\n"
        f"  laat BOOT los, en draai het flash-script opnieuw. De chip\n"
        f"  komt dan in download-mode, zelfs als de bootloader op de\n"
        f"  flash corrupt is.\n"
        f"\n"
        f"  Blijft de unit na een mislukte WiFi-update in de updater?\n"
        f"  Open http://<unit>/ en upload een werkende .ino.bin. Zonder\n"
        f"  opgeslagen WiFi opent de updater een access point met de\n"
        f"  naam '<hostname>-safeboot'; verbind en open\n"
        f"  http://192.168.4.1/.\n"
        f"\n"
        f"Veelgestelde vragen\n"
        f"-------------------\n"
        f"  V: Op welke hardware draait deze firmware?\n"
        f"  A: ESP32-S3-borden: ruim RAM en flash, native USB en\n"
        f"     Bluetooth (gebruikt voor SAT-integratie). Build-vlaggen\n"
        f"     kiezen de variant (OTDirect, PIC of combo).\n"
        f"\n"
        f"  V: Kan ik via WiFi updaten zodra het bord op WiFi zit?\n"
        f"  A: Ja, zodra de unit op de huidige flash-indeling staat (na\n"
        f"     deze factory flash, of na een keer '--migrate'). Gebruik de\n"
        f"     .ino.bin (firmware) en .littlefs.bin (bestandssysteem) uit\n"
        f"     dit archief. Firmware gaat via de updater, zie Dagelijks\n"
        f"     gebruik hierboven.\n"
        f"\n"
        f"  V: Ik ben mijn WiFi-credentials kwijt. Hoe kom ik weer in\n"
        f"     het access point?\n"
        f"  A: Draai het flash-script opnieuw. Dat wist NVS en forceert het\n"
        f"     bord terug naar AP-mode bij de volgende start.\n"
        f"\n"
        f"  V: Welke versie staat er nu op?\n"
        f"  A: Kijk op de Information-pagina van de Web UI, of:\n"
        f"        - http://otgw2.local/api/v2/device/info  (REST)\n"
        f"        - de publish op MQTT topic '<root>/version' (MQTT)\n"
        f"\n"
        f"  V: Kan ik downgraden naar een oudere versie?\n"
        f"  A: Ja, door een oudere release-zip te flashen. Let op:\n"
        f"     oudere firmware kent mogelijk niet alle nieuwe\n"
        f"     instellingen die in LittleFS staan. Zie je vreemd\n"
        f"     gedrag na een downgrade, draai het flash-script opnieuw om\n"
        f"     met een schoon bestandssysteem te beginnen.\n"
        f"\n"
        f"Hulp en documentatie\n"
        f"--------------------\n"
        f"  Discord:      https://discord.gg/zjW3ju7vGQ\n"
        f"                De OTGW community Discord. De beste plek voor\n"
        f"                snelle vragen, log-analyse en hulp als je\n"
        f"                vast zit. Met Nederlandstalige en Engelse\n"
        f"                kanalen.\n"
        f"  Documentatie: https://github.com/rvdbreemen/OTGW-firmware\n"
        f"  Issues:       https://github.com/rvdbreemen/OTGW-firmware/issues\n"
        f"\n"
        f"Licentie & credits\n"
        f"------------------\n"
        f"  Zie de project-README en het LICENSE-bestand in de repo\n"
        f"  voor licentiedetails en de auteurs van de upstream PIC-\n"
        f"  firmware (Schelte Bron) en deze WiFi/ESP-firmware.\n"
    )


def append_build_ledger(project_dir, semver, target_names):
    """TASK-3176: append ONE 'build' line per target to the per-build ledger (OTGW-field-data/_builds/<version>.md) after a SUCCESSFUL build.
    Best effort: any error is swallowed with one warning line, the build never fails or slows down because of it. OTGW_BUILD_LEDGER=0 turns it
    off; a build without a ledger is skipped silently (the ledger is opened by the coordinator, never here)."""
    if os.environ.get("OTGW_BUILD_LEDGER", "1") == "0":
        return
    try:
        import hashlib
        import importlib.util
        spec = importlib.util.spec_from_file_location("buildledger", Path(project_dir) / "scripts" / "buildledger.py")
        bl = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bl)
        build = str(semver).split("+")[0]
        if not bl.ledger_path(build).exists():
            return
        build_dir = Path(project_dir) / "build"
        for target in target_names:
            stem = f"OTGW-firmware-{asset_slug(target)}-{semver}"
            parts = []
            for suffix, label in ((".ino.bin", ".ino.bin"), (".littlefs.bin", ".littlefs.bin"), ("-flash.zip", "flash zip")):
                p = build_dir / (stem + suffix)
                if not p.is_file():
                    continue
                size = p.stat().st_size
                digest = hashlib.sha256(p.read_bytes()).hexdigest()[:12]
                extra = ""
                if suffix == ".ino.bin" and TARGETS.get(target, {}).get("app_size"):
                    extra = f" ({size * 100.0 / TARGETS[target]['app_size']:.2f} % of the app slot)"
                parts.append(f"{label} {size} B sha256 {digest}{extra}")
            if parts:
                bl.add(build, "build.py", "build", f"BUILD {semver} [{target}]: " + ", ".join(parts), str(build_dir))
    except Exception as exc:  # never fail or slow the build
        print_warning(f"build ledger: not written ({exc})")


def list_build_artifacts(project_dir):
    """List all build artifacts"""
    print_step("Build artifacts")

    build_dir = project_dir / "build"
    if not build_dir.exists():
        print_warning("Build directory not found")
        return

    artifacts = list(build_dir.glob("*.bin")) + list(build_dir.glob("*.elf"))

    if not artifacts:
        print_warning("No build artifacts found")
        return

    print(f"\n{Colors.BOLD}Build artifacts in {build_dir}:{Colors.ENDC}")
    for artifact in sorted(artifacts):
        size = artifact.stat().st_size
        size_mb = size / (1024 * 1024)
        print(f"  • {artifact.name} ({size_mb:.2f} MB)")

    # Also list flash helper scripts when they have been staged into build/.
    scripts = [s for s in ("flash_otgw.bat", "flash_otgw.sh") if (build_dir / s).exists()]
    if scripts:
        print(f"\n{Colors.BOLD}Flash helpers in {build_dir}:{Colors.ENDC}")
        for s in scripts:
            sp = build_dir / s
            print(f"  • {s} ({sp.stat().st_size} bytes)")

    # Per-target distribution zips for end-user download.
    zips = sorted(build_dir.glob("OTGW-firmware-*-flash.zip"))
    if zips:
        print(f"\n{Colors.BOLD}Distribution zips in {build_dir}:{Colors.ENDC}")
        for z in zips:
            size_kb = z.stat().st_size / 1024
            print(f"  • {z.name} ({size_kb:.1f} KB)")
    print()


def create_merged_binary(project_dir, semver, target, compress=False, include_filesystem=True):
    """Create a merged binary using esptool merge_bin.

    Args:
        project_dir:        Project directory path
        semver:             Semantic version string
        target:             Target key ("esp32", "esp32-classic", or "esp32-combo")
        compress:           If True, also create a gzip-compressed version
        include_filesystem: If True, include the LittleFS image (full factory binary).
                            If False, produce bootloader + partitions + app only
                            (preserves existing filesystem when flashed).

    Returns:
        Path to the merged binary (or compressed version if compress=True)
    """
    tcfg = TARGETS[target]
    variant = "full" if include_filesystem else "fw"
    print_step(f"Creating merged binary [{tcfg['name']}] (variant: {variant})")

    build_dir = project_dir / "build"
    if not build_dir.exists():
        print_error("Build directory not found")
        return None

    # Find firmware and filesystem files for this target
    firmware_file = None
    filesystem_file = None

    for pattern in [f"*-{asset_slug(target)}-{semver}*.ino.bin", f"*-{asset_slug(target)}*.ino.bin"]:
        matches = list(build_dir.glob(pattern))
        matches = [m for m in matches if "littlefs" not in m.name.lower() and "merged" not in m.name.lower()]
        if matches:
            firmware_file = sorted(matches)[0]
            break

    for pattern in [f"*-{asset_slug(target)}-{semver}*.littlefs.bin", f"*-{asset_slug(target)}*.littlefs.bin"]:
        matches = list(build_dir.glob(pattern))
        if matches:
            filesystem_file = sorted(matches)[0]
            break

    if not firmware_file:
        print_error(f"Firmware binary not found for {tcfg['name']}")
        return None

    if include_filesystem and not filesystem_file:
        print_warning("Filesystem binary not found - falling back to firmware-only merged binary")
        include_filesystem = False

    print_info(f"Firmware: {firmware_file.name}")
    if include_filesystem and filesystem_file:
        print_info(f"Filesystem: {filesystem_file.name}")

    # Create output filename
    # -merged-full.bin  = bootloader + partitions + app + filesystem (factory flash)
    # -merged.bin       = bootloader + partitions + app only (preserves existing filesystem)
    suffix = "merged-full" if include_filesystem else "merged"
    if semver and semver != "unknown":
        merged_name = f"OTGW-firmware-{asset_slug(target)}-{semver}-{suffix}.bin"
    else:
        merged_name = f"OTGW-firmware-{asset_slug(target)}-{suffix}.bin"

    merged_file = build_dir / merged_name

    # Build esptool merge_bin command
    cmd = [
        sys.executable, "-m", "esptool",
        "--chip", tcfg["chip"],
        "merge_bin",
        "-o", str(merged_file),
        "--flash_mode", tcfg["flash_mode"],
        "--flash_freq", tcfg["flash_freq"],
        "--flash_size", tcfg["flash_size"],
    ]

    # ESP32 needs bootloader + partition table in the merged image
    if "bootloader_offset" in tcfg:
        # Search paths: arduino-cli temp dir, build/ (PlatformIO artifacts), and .pio/build/<env>
        temp_build_dir = config.TEMP_DIR / f"build-{target}"
        pio_build_dir = project_dir / ".pio" / "build" / PIO_ENV_MAP.get(target, target)
        search_dirs = [d for d in [temp_build_dir, pio_build_dir, build_dir] if d.exists()]

        # Find bootloader
        # Exact locations first: PlatformIO's env dir, then the copies that
        # collect_pio_artifacts() leaves in build/ as <target>-bootloader.bin and
        # <target>-partitions.bin (the env dir may be cleaned by buildfs). Then
        # the legacy globs for the arduino-cli backend.
        def _first(exact, globs):
            for cand in exact:
                if cand.exists():
                    return cand
            for sd in search_dirs:
                for pattern in globs:
                    for hit in sd.glob(pattern):
                        return hit
            return None

        bootloader = _first([pio_build_dir / "bootloader.bin", build_dir / f"{target}-bootloader.bin"],
                            ["**/bootloader.bin"])
        partitions = _first([pio_build_dir / "partitions.bin", build_dir / f"{target}-partitions.bin"],
                            ["**/partitions.bin", "**/*.partitions.bin"])
        # A merged image without a bootloader or partition table does not boot,
        # and a one-time migration written from it would leave the unit dead.
        if bootloader is None or partitions is None:
            print_error("Bootloader and/or partition table not found in the build output; "
                        "refusing to create a merged image that cannot boot.")
            return None
        # The partition table must be the one built from the current CSV.
        has_safeboot_csv = "safeboot" in read_partition_table(project_dir)
        has_safeboot_bin = b"safeboot" in partitions.read_bytes()
        if has_safeboot_csv != has_safeboot_bin:
            print_error(f"{partitions.name} does not match {PARTITIONS_CSV} "
                        "(safeboot partition present in one, absent in the other); rebuild.")
            return None
        cmd.extend([tcfg["bootloader_offset"], str(bootloader)])
        print_info(f"Bootloader: {bootloader.name}")
        cmd.extend(["0x8000", str(partitions)])
        print_info(f"Partitions: {partitions.name}")

        # Find boot_app0.bin. WITHOUT this entry at offset 0xe000 the otadata
        # partition keeps whatever was there before the flash. On a board that
        # already had OTA state, the bootloader can then boot a stale OTA slot
        # instead of the freshly written app. Nodo-shop's tested OT-Thing
        # release.yml relies on the same trick (see their workflow:
        # `find ~/.platformio/packages/framework-arduinoespressif32 -name boot_app0.bin`).
        #
        # PlatformIO installs packages in ~/.platformio (per-user, global) by
        # default; the previous project-local search missed that path. Search
        # order tries the most likely locations first.
        boot_app = None
        search_roots = []
        # Honour a relocated PlatformIO core FIRST. The core dir defaults to
        # ~/.platformio but is commonly moved via PLATFORMIO_CORE_DIR (e.g. to
        # D:\DevData\platformio here); without this the merged-binary step fails
        # with "boot_app0.bin not found" even though the framework is installed.
        _pio_core = os.environ.get("PLATFORMIO_CORE_DIR")
        if _pio_core:
            search_roots.append(Path(_pio_core) / "packages" / "framework-arduinoespressif32")
            search_roots.append(Path(_pio_core) / "packages")
        search_roots += [
            Path.home() / ".platformio" / "packages" / "framework-arduinoespressif32",
            Path.home() / ".platformio" / "packages",
            project_dir / ".platformio" / "packages",
            project_dir / "arduino" / "packages" / "esp32",
            project_dir / "src" / "OTGW-firmware" / "build",  # arduino-cli legacy build dir
        ]
        for packages_dir in search_roots:
            if not packages_dir.exists():
                continue
            for ba in packages_dir.glob("**/boot_app0.bin"):
                boot_app = ba
                break
            if boot_app:
                break

        if boot_app:
            cmd.extend(["0xe000", str(boot_app)])
            print_info(f"Boot app0:  {boot_app}")
        else:
            # Without boot_app0.bin the merged image is missing otadata, which
            # makes a no-erase flash unreliable on boards with stale OTA state.
            # Fail loudly instead of producing a silently-broken artifact.
            print_error("boot_app0.bin not found in any known location.")
            print_error("Searched:")
            for p in search_roots:
                print_error(f"  - {p}")
            print_error("Without it, merged-full.bin will not boot reliably on")
            print_error("ESP32 boards that have prior OTA state. Install PlatformIO")
            print_error("or the Espressif Arduino core so framework-arduinoespressif32")
            print_error("is available, then rebuild.")
            return None

    # Safeboot updater in the app/factory partition (ADR-191), when the table has one.
    safeboot_part = read_partition_table(project_dir).get("safeboot")
    if safeboot_part is not None:
        safeboot_file = find_safeboot_bin(project_dir, semver)
        if safeboot_file is None:
            print_error("Partition table has a safeboot partition but no OTGW-safeboot-*.bin is in build/")
            return None
        cmd.extend([hex(safeboot_part[0]), str(safeboot_file)])
        print_info(f"Safeboot: {safeboot_file.name}")

    # Firmware
    cmd.extend([tcfg["firmware_offset"], str(firmware_file)])

    # Filesystem (only for full variant)
    if include_filesystem and filesystem_file:
        cmd.extend([tcfg["fs_offset"], str(filesystem_file)])

    print_info("Running: esptool merge_bin...")

    try:
        run_command(cmd, cwd=project_dir, capture_output=True, show_output=False)

        if merged_file.exists():
            size_mb = merged_file.stat().st_size / (1024 * 1024)
            print_success(f"Created merged binary: {merged_name} ({size_mb:.2f} MB)")
            if include_filesystem and safeboot_part is not None:
                write_migration_slices(project_dir, merged_file)

            if compress:
                print_info("Compressing merged binary with gzip...")
                compressed_file = build_dir / f"{merged_name}.gz"

                try:
                    with open(merged_file, 'rb') as f_in:
                        with gzip.open(compressed_file, 'wb', compresslevel=9) as f_out:
                            shutil.copyfileobj(f_in, f_out)

                    compressed_size_mb = compressed_file.stat().st_size / (1024 * 1024)
                    compression_ratio = (1 - compressed_file.stat().st_size / merged_file.stat().st_size) * 100
                    print_success(f"Created compressed binary: {compressed_file.name} ({compressed_size_mb:.2f} MB, {compression_ratio:.1f}% reduction)")
                    return compressed_file

                except Exception as e:
                    print_warning(f"Compression failed: {e}")
                    return merged_file

            return merged_file
        else:
            print_error("Merged binary was not created")
            return None

    except Exception as e:
        print_error(f"Failed to create merged binary: {e}")
        print_info("Make sure esptool is installed: pip install esptool")
        return None


PARTITIONS_CSV = "partitions_otgw_esp32.csv"
SAFEBOOT_DIR = "safeboot"


def read_partition_table(project_dir):
    """Parse the 4MB partition CSV into {name: (offset, size)} (ints)."""
    table = {}
    csv_path = project_dir / PARTITIONS_CSV
    if not csv_path.exists():
        return table
    for line in csv_path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        cols = [c.strip() for c in line.split(",")]
        if len(cols) >= 5 and cols[3] and cols[4]:
            table[cols[0]] = (int(cols[3], 0), int(cols[4], 0))
    return table


def migration_slice_paths(merged_full):
    """The two migration images cut from a merged-full image (TASK-1223.8)."""
    stem = merged_full.name[:-len("-merged-full.bin")]
    return (merged_full.with_name(f"{stem}-migrate-0x0.bin"),
            merged_full.with_name(f"{stem}-migrate-rest.bin"))


def write_migration_slices(project_dir, merged_full):
    """TASK-1223.8: cut a merged-full image around the NVS partition, so the
    one-time USB migration to the safeboot layout writes bootloader, partition
    table, otadata, safeboot, app and LittleFS while keeping NVS (the stored
    WiFi credentials). Slice 1 = [0x0, nvs start) written at 0x0; slice 2 =
    [nvs end, end of image) written at nvs end. Returns (slice1, slice2,
    rest_offset) or None when the table has no nvs/safeboot partition."""
    table = read_partition_table(project_dir)
    if "nvs" not in table or "safeboot" not in table:
        return None
    nvs_start, nvs_size = table["nvs"]
    rest_offset = nvs_start + nvs_size
    data = merged_full.read_bytes()
    # The first slice replaces the bootloader and the partition table, which can
    # only be rewritten over USB: never cut it from an image that lacks them.
    if data[:1] != b"\xe9" or data[0x8000:0x8002] != b"\xaa\x50":
        print_error(f"{merged_full.name} has no bootloader at 0x0 or no partition table at 0x8000; "
                    "no migration images written")
        return None
    first, rest = migration_slice_paths(merged_full)
    first.write_bytes(data[:nvs_start])
    rest.write_bytes(data[rest_offset:])
    print_success(f"Migration images: {first.name} (@0x0), {rest.name} (@{rest_offset:#x}); "
                  f"NVS {nvs_start:#x}-{rest_offset:#x} left untouched")
    return first, rest, rest_offset


def find_safeboot_bin(project_dir, semver=None):
    """The safeboot updater image in build/, newest first, or None."""
    build_dir = project_dir / "build"
    if semver and semver != "unknown":
        exact = build_dir / f"OTGW-safeboot-{semver}.bin"
        if exact.exists():
            return exact
    found = sorted(build_dir.glob("OTGW-safeboot-*.bin"), key=lambda p: p.stat().st_mtime, reverse=True)
    return found[0] if found else None


def build_safeboot(project_dir, semver):
    """TASK-1223.3 (ADR-191): build the safeboot updater (safeboot/, its own
    PlatformIO project) when the partition table has a "safeboot" partition,
    fail when the image does not fit it, and copy it to build/ as
    OTGW-safeboot-<semver>.bin. Returns the copied path, or None when the
    table has no safeboot partition (layout before ADR-191)."""
    part = read_partition_table(project_dir).get("safeboot")
    if part is None:
        print_info("Partition table has no safeboot partition: safeboot updater not built")
        return None
    print_step("Building the safeboot updater")
    run_command([sys.executable, "-m", "platformio", "run", "-d", SAFEBOOT_DIR,
                 "--jobs", str(pio_jobs())], cwd=project_dir)
    image = project_dir / SAFEBOOT_DIR / ".pio" / "build" / "safeboot" / "firmware.bin"
    if not image.exists():
        print_error(f"Safeboot build produced no image ({image})")
        sys.exit(1)
    size, limit = image.stat().st_size, part[1]
    if size > limit:
        print_error(f"Safeboot image {size} B exceeds the safeboot partition ({limit} B) by {size - limit} B")
        sys.exit(1)
    print_success(f"Safeboot updater: {size} B of {limit} B ({limit - size} B free)")
    create_build_directory(project_dir)
    out = project_dir / "build" / f"OTGW-safeboot-{semver}.bin"
    shutil.copy2(image, out)
    return out


def check_esptool():
    """Check if esptool is installed, and install it if not."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "esptool", "version"],
            capture_output=True,
            text=True,
            check=False
        )
        if result.returncode == 0:
            print_success("esptool is already installed")
            return True
    except Exception:
        pass

    print_info("esptool not found. Installing...")

    # Embedded/portable Python runtimes may not include setuptools/wheel.
    # esptool can resolve to an sdist, which requires these build backends.
    try:
        bootstrap = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", "setuptools", "wheel"],
            capture_output=True,
            text=True,
            check=False
        )
        if bootstrap.returncode != 0:
            detail = (bootstrap.stderr or bootstrap.stdout or "").strip()
            if detail:
                print_warning(f"Failed to preinstall setuptools/wheel: {detail.splitlines()[-1]}")
    except Exception:
        pass
    
    # Try multiple installation strategies
    install_attempts = [
        ([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--prefer-binary", "esptool"], "standard installation"),
        ([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--prefer-binary", "--user", "esptool"], "user installation"),
        ([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--prefer-binary", "--break-system-packages", "esptool"], "system installation with override"),
    ]
    
    for cmd, description in install_attempts:
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False
            )
            if result.returncode == 0:
                print_success(f"esptool installed successfully ({description})")
                return True
            detail = (result.stderr or result.stdout or "").strip()
            if detail:
                print_warning(f"esptool install failed ({description}): {detail.splitlines()[-1]}")
        except Exception:
            continue
    
    print_error("Failed to install esptool automatically")
    print_info("Please install esptool manually: pip install esptool")
    return False


def cleanup_temp_directory(project_dir):
    """Clean up temporary build directory"""
    print_step("Cleaning up temporary files")

    temp_dir = config.TEMP_DIR

    if temp_dir.exists():
        print_info(f"Removing {temp_dir}...")
        try:
            shutil.rmtree(temp_dir)
            print_success("Temporary directory cleaned")
        except Exception as e:
            print_warning(f"Could not remove {temp_dir}: {e}")
    else:
        print_info("No temporary directory to clean")


# =============================================================================
# PlatformIO backend
# =============================================================================

# Map target names to PlatformIO environment names
PIO_ENV_MAP = {
    "esp32": "esp32",
    "esp32-classic": "esp32-classic",
    "esp32-combo": "esp32-combo",
    "esp32-combo-tlsdyn": "esp32-combo-tlsdyn",
    "esp32-combo-trim": "esp32-combo-trim",
}


def check_platformio():
    """Find PlatformIO CLI, add to PATH if needed, auto-install if missing."""
    print_step("Checking for PlatformIO")
    system = platform.system()

    def _pio_in_path():
        # Invoke PlatformIO as a MODULE under the current interpreter, never the
        # bare `pio` console script. A `pip install platformio` into a portable
        # embed Python installs the package but generates NO pio.exe wrapper, so
        # `pio --version` fails even though `python -m platformio` works fine.
        # This also guarantees pio runs under sys.executable (the 3.10-3.13 the
        # wrapper selected), so it is never rejected by pio's own version guard.
        try:
            r = subprocess.run([sys.executable, "-m", "platformio", "--version"],
                               capture_output=True, text=True, check=False)
            if r.returncode == 0:
                print_success(f"PlatformIO: {r.stdout.strip()}")
                return True
        except FileNotFoundError:
            pass
        return False

    # Common install locations that may not be in PATH.
    # Always check the PlatformIO penv FIRST: it runs under PlatformIO's own
    # bundled Python (3.11.x) and will not be rejected by PlatformIO's own
    # Python-version guard. System-wide pip-installed pio may run under a newer
    # Python (e.g. 3.14) that PlatformIO rejects.
    if system == "Windows":
        python_scripts = (
            Path(os.environ.get("LOCALAPPDATA", ""))
            / "Programs" / "Python"
            / f"Python{sys.version_info.major}{sys.version_info.minor}"
            / "Scripts"
        )
        candidates = [
            Path.home() / ".platformio" / "penv" / "Scripts",
            python_scripts,
        ]
    else:
        candidates = [
            Path.home() / ".platformio" / "penv" / "bin",
            Path.home() / ".local" / "bin",
        ]

    exe_name = "pio.exe" if system == "Windows" else "pio"
    for scripts_dir in candidates:
        if (scripts_dir / exe_name).is_file():
            os.environ["PATH"] = f"{scripts_dir}{os.pathsep}{os.environ.get('PATH', '')}"
            print_info(f"Added {scripts_dir} to PATH")
            if _pio_in_path():
                return True

    # penv not found or non-functional — fall back to whatever pio is in PATH
    if _pio_in_path():
        return True

    # Not found anywhere — try to install via pip
    print_info("PlatformIO not found — installing via pip...")
    for cmd in [
        [sys.executable, "-m", "pip", "install", "--user", "platformio"],
        [sys.executable, "-m", "pip", "install", "platformio"],
    ]:
        r = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if r.returncode == 0:
            print_success("PlatformIO installed successfully")
            if _pio_in_path():
                return True
            # Re-check the candidate paths after install
            for scripts_dir in candidates:
                if (scripts_dir / exe_name).is_file():
                    os.environ["PATH"] = f"{scripts_dir}{os.pathsep}{os.environ.get('PATH', '')}"
                    if _pio_in_path():
                        return True
            break

    print_error("Could not find or install PlatformIO. Run: pip install platformio")
    sys.exit(1)


PIO_MAX_JOBS = 6


def pio_jobs():
    """Compiler jobs for `platformio run` (TASK-1335, TASK-1456). scons defaults to
    one per logical core, which saturates a machine that also runs agent sessions;
    with several sessions, too many jobs gets builds killed on commit charge.
    Default min(6, cpu_count); OTGW_BUILD_JOBS=<n> may lower it, never above 6
    (maintainer 2026-10-29 for 4; raised to 6 on 2026-12-19, TASK-3590)."""
    default = min(PIO_MAX_JOBS, os.cpu_count() or 1)
    raw = os.environ.get("OTGW_BUILD_JOBS", "").strip()
    if raw:
        try:
            n = int(raw)
            if n >= 1:
                return min(n, PIO_MAX_JOBS)
        except ValueError:
            pass
        print_info(f"Ignoring OTGW_BUILD_JOBS={raw!r}: not a positive integer")
    return default


def build_firmware_pio(project_dir, target):
    """Build firmware using PlatformIO."""
    tcfg = TARGETS[target]
    env_name = PIO_ENV_MAP[target]
    print_step(f"Building firmware [{tcfg['name']}] (PlatformIO)")
    # idf_tools.py (bundled with framework-arduinoespressif32) refuses to run in
    # MSYS/MinGW environments (Git Bash sets MSYSTEM, MSYSTEM_PREFIX, MINGW_PREFIX,
    # etc.). Strip all MSYS markers so the subprocess sees a plain Windows env.
    _MSYS_KEYS = frozenset({
        "MSYSTEM", "MSYSTEM_PREFIX", "MSYSTEM_CHOST", "MSYSTEM_CARCH",
        "MINGW_PREFIX", "MINGW_CHOST", "MINGW_PACKAGE_PREFIX",
    })
    pio_env = {k: v for k, v in os.environ.items() if k not in _MSYS_KEYS}
    # `python -m platformio`, not bare `pio`: a portable embed Python has the
    # package but no pio.exe wrapper (see _pio_in_path).
    run_command([sys.executable, "-m", "platformio", "run", "-e", env_name,
                 "--jobs", str(pio_jobs())], cwd=project_dir, env=pio_env)
    # TASK-337: pio's pre-flight Python version rejection prints "Python version
    # must be between 3.10 and 3.13" but exits 0, leaving no firmware.bin behind.
    # Verify the artifact exists rather than trusting the subprocess exit code.
    verify_artifact_exists(
        project_dir / ".pio" / "build" / env_name / "firmware.bin",
        f"pio run [{tcfg['name']}]",
    )
    print_success(f"Firmware build complete [{tcfg['name']}]")


def pio_fs_build_root(project_dir):
    """TASK-1921: the build directory of the `pio run -t buildfs` step. PlatformIO keeps a checksum of the
    project configuration in <build_dir>/project.checksum and removes the whole build directory when it
    differs (platformio/run/helpers.py clean_build_dir). PLATFORMIO_DATA_DIR changes that configuration,
    so a buildfs run in .pio/build removed every firmware object, and the next firmware run removed the
    filesystem run's directory again: every build was cold. The buildfs step gets its own build directory,
    so .pio/build keeps one checksum and its objects."""
    return project_dir / ".pio" / "build-fs"


def build_filesystem_pio(project_dir, target, fs_dir):
    """Build LittleFS filesystem using PlatformIO from fs_dir (the staging copy,
    see prepare_filesystem_staging). PLATFORMIO_DATA_DIR overrides data_dir in
    platformio.ini for this one run; PLATFORMIO_BUILD_DIR moves the run to its own
    build directory (pio_fs_build_root, TASK-1921)."""
    tcfg = TARGETS[target]
    env_name = PIO_ENV_MAP[target]
    print_step(f"Building filesystem [{tcfg['name']}] (PlatformIO)")
    # Web UI assets ship as plain readable files (no gzip); see build_filesystem above.
    _MSYS_KEYS = frozenset({
        "MSYSTEM", "MSYSTEM_PREFIX", "MSYSTEM_CHOST", "MSYSTEM_CARCH",
        "MINGW_PREFIX", "MINGW_CHOST", "MINGW_PACKAGE_PREFIX",
    })
    pio_env = {k: v for k, v in os.environ.items() if k not in _MSYS_KEYS}
    pio_env["PLATFORMIO_DATA_DIR"] = str(fs_dir)
    pio_env["PLATFORMIO_BUILD_DIR"] = str(pio_fs_build_root(project_dir))
    # `python -m platformio`, not bare `pio` (see _pio_in_path / build_firmware_pio).
    run_command([sys.executable, "-m", "platformio", "run", "-e", env_name, "-t", "buildfs",
                 "--jobs", str(pio_jobs())], cwd=project_dir, env=pio_env)
    # TASK-337: same fail-fast pattern as build_firmware_pio. The buildfs target
    # can also be silently skipped on toolchain misconfiguration.
    verify_artifact_exists(
        pio_fs_build_root(project_dir) / env_name / "littlefs.bin",
        f"pio run -t buildfs [{tcfg['name']}]",
    )
    print_success(f"Filesystem build complete [{tcfg['name']}]")


def collect_pio_artifacts(project_dir, target, want_firmware=True, want_filesystem=True, want_elf=True):
    """Copy PlatformIO build artifacts to the common build/ directory.

    Call this in phases (firmware first, filesystem later). Before TASK-1921 the
    buildfs step ran in `.pio/build` with another project checksum and PlatformIO
    removed `.pio/build/<env>` (firmware.bin included); it now has its own build
    directory (pio_fs_build_root), and the phases stay as a safe order.
    """
    tcfg = TARGETS[target]
    env_name = PIO_ENV_MAP[target]
    print_step(f"Collecting build artifacts [{tcfg['name']}]")

    pio_build_dir = project_dir / ".pio" / "build" / env_name
    build_dir = config.BUILD_DIR
    build_dir.mkdir(exist_ok=True)

    collected = []

    # Firmware binary
    if want_firmware:
        fw_src = pio_build_dir / "firmware.bin"
        if fw_src.exists():
            fw_dest = build_dir / f"{config.PROJECT_NAME}-{asset_slug(target)}.ino.bin"
            shutil.copy2(fw_src, fw_dest)
            print_info(f"Copied: firmware.bin -> {fw_dest.name}")
            collected.append(fw_dest)
            # TASK-1993 (TASK-1955 AC2): log the image against the app0/ota_0 slot; WARN > 95 %, FAIL > 98 %.
            if "bootloader_offset" in tcfg:
                slot = read_partition_table(project_dir).get("app0", (0, tcfg.get("app_size", 0)))[1]
                # TASK-2901: the PoC env fails above 99 %; TASK-2983: esp32-combo above 99.5 % until 2026-11-29; else 98 %.
                limit = app_size_fail_limit(target)
                rc = run_streamed([sys.executable, str(project_dir / "scripts" / "check_app_size.py"),
                                   str(fw_dest), str(slot)] + limit)
                if rc != 0:
                    print_error("App size check failed (scripts/check_app_size.py): see the lines above")
                    sys.exit(1)

    # Filesystem binary (from the buildfs step's own build directory, TASK-1921)
    if want_filesystem:
        fs_src = pio_fs_build_root(project_dir) / env_name / "littlefs.bin"
        if fs_src.exists():
            fs_dest = build_dir / f"{config.PROJECT_NAME}-{asset_slug(target)}.littlefs.bin"
            shutil.copy2(fs_src, fs_dest)
            print_info(f"Copied: littlefs.bin -> {fs_dest.name}")
            collected.append(fs_dest)

    # ELF file — useful for crash debugging (addr2line, exception decoder)
    if want_elf:
        elf_src = pio_build_dir / "firmware.elf"
        if elf_src.exists():
            elf_dest = build_dir / f"{config.PROJECT_NAME}-{asset_slug(target)}.elf"
            shutil.copy2(elf_src, elf_dest)
            print_info(f"Copied: firmware.elf -> {elf_dest.name}")
            collected.append(elf_dest)
            # TASK-1918 / ADR-239: no RTC_NOINIT record may sit in the 0x20 B at 0x50000200 that the safeboot
            # updater's bootloader load overwrites. The linker decides the order, so check the real ELF.
            # TASK-3828: and every record keeps the place it has in the last public release, or has a reason.
            if "bootloader_offset" in tcfg:
                rc = run_streamed([sys.executable, str(project_dir / "scripts" / "check_rtc_layout.py"),
                                   str(elf_src)])
                if rc != 0:
                    print_error("RTC layout check failed (scripts/check_rtc_layout.py): see the lines above")
                    sys.exit(1)
                # ADR-373 / TASK-3743: the BLE code block may become heap only when nothing else uses it.
                rc = run_streamed([sys.executable, str(project_dir / "scripts" / "check_ble_iram.py"),
                                   str(elf_src), str(elf_src.with_suffix(".map"))])
                if rc != 0:
                    print_error("BLE memory check failed (scripts/check_ble_iram.py): see the lines above")
                    sys.exit(1)
                # ADR-392 / TASK-3745: the ring buffer code runs from flash, so nothing may call it during a flash write,
                # and the drivers for flash chips that we do not support are left out.
                rc = run_streamed([sys.executable, str(project_dir / "scripts" / "check_iram_trim.py"),
                                   str(elf_src), str(elf_src.with_suffix(".map"))])
                if rc != 0:
                    print_error("Trimmed framework code check failed (scripts/check_iram_trim.py): see the lines above")
                    sys.exit(1)
                # ADR-393 / TASK-3235: new (std::nothrow) must be ours, the one of libstdc++ can restart the unit.
                rc = run_streamed([sys.executable, str(project_dir / "scripts" / "check_nothrow_new.py"),
                                   str(elf_src.with_suffix(".map"))])
                if rc != 0:
                    print_error("operator new check failed (scripts/check_nothrow_new.py): see the lines above")
                    sys.exit(1)

    # ESP32 extras needed for merged binary (esp32 + esp32-classic: both ESP32-S3,
    # both carry a separate bootloader + partition table). Keyed on the presence
    # of bootloader_offset so it follows the esp32 family, not a literal name.
    if "bootloader_offset" in tcfg and want_firmware:
        for extra in ["bootloader.bin", "partitions.bin"]:
            src = pio_build_dir / extra
            if src.exists():
                dest = build_dir / f"{target}-{extra}"
                shutil.copy2(src, dest)
                print_info(f"Copied: {extra} -> {dest.name}")
                collected.append(dest)

    if collected:
        print_success(f"Collected {len(collected)} artifact(s)")
    else:
        # TASK-337: a successful pio run that produced no artifacts is a
        # build failure, not a warning. The verify_artifact_exists() calls
        # in build_firmware_pio / build_filesystem_pio already catch this
        # earlier; this is belt-and-suspenders for any future entry point
        # that bypasses those.
        requested = []
        if want_firmware:
            requested.append("firmware")
        if want_filesystem:
            requested.append("filesystem")
        if want_elf:
            requested.append("elf")
        print_error(
            f"No build artifacts found in PlatformIO output for "
            f"{tcfg['name']} (requested: {', '.join(requested)}; looked under {pio_build_dir})"
        )
        sys.exit(2)

    return collected


def clean_build(project_dir, distclean=False):
    """Clean build artifacts. distclean also removes downloaded cores/libraries and PlatformIO cache."""
    print_step("Cleaning build artifacts" + (" (distclean)" if distclean else ""))

    # Always clean
    always_clean = [
        config.BUILD_DIR,
        config.TEMP_DIR,
        project_dir / ".pio" / "build",   # PlatformIO incremental build cache
        pio_fs_build_root(project_dir),   # the buildfs step's own build directory (TASK-1921)
    ]

    # Only on distclean: arduino-cli downloads and full PlatformIO directory
    distclean_extras = [
        project_dir / "arduino",
        project_dir / "staging",
        project_dir / ".pio",             # Also removes libdeps, cache, etc.
    ]

    targets = always_clean + (distclean_extras if distclean else [])

    for d in targets:
        if d.exists():
            print_info(f"Removing {d}...")
            try:
                shutil.rmtree(d)
            except Exception as e:
                print_warning(f"Could not remove {d}: {e}")

    print_success("Clean complete")


def verify_image_header(project_dir, target):
    """Run `esptool image-info` on each produced .bin under build/ and confirm
    that flash_mode, flash_freq and flash_size match TARGETS[target]. Returns
    True when every image matches, False on the first mismatch or when esptool
    is missing. Deliberately tolerant of missing image-info output: a binary
    without a recognised header is skipped with a warning (not a failure).

    Covers AC #1 of TASK-290.
    """
    tcfg = TARGETS[target]
    build_dir = project_dir / "build"
    if not build_dir.exists():
        print_warning("Build directory not found, nothing to verify")
        return False

    # Only the main flash images carry a full image header; bootloader images
    # do too, but partition / filesystem binaries do not. Stick to *.bin at the
    # top level of build/ for now; skip anything under subdirs.
    images = sorted(build_dir.glob("*.bin"))
    if not images:
        print_warning("No .bin artifacts found under build/")
        return False

    print_step(f"Verifying image headers [{tcfg['name']}]")

    import re
    patt_mode = re.compile(r"Flash mode:\s*(\S+)", re.IGNORECASE)
    patt_freq = re.compile(r"Flash freq:\s*(\S+)", re.IGNORECASE)
    patt_size = re.compile(r"Flash size:\s*(\S+)", re.IGNORECASE)

    expected = {
        "mode": str(tcfg.get("flash_mode", "")).lower(),
        "freq": str(tcfg.get("flash_freq", "")).lower(),
        "size": str(tcfg.get("flash_size", "")).lower(),
    }
    all_ok = True
    for img in images:
        try:
            out = subprocess.run(
                [sys.executable, "-m", "esptool", "--chip", tcfg["chip"],
                 "image-info", str(img)],
                check=False, capture_output=True, text=True,
            )
        except FileNotFoundError:
            print_error("esptool not available; install via `pip install esptool`")
            return False
        text = out.stdout + out.stderr
        if "Image Header" not in text:
            print_info(f"{img.name}: no image header, skipped")
            continue

        got = {}
        for key, pat in (("mode", patt_mode), ("freq", patt_freq), ("size", patt_size)):
            m = pat.search(text)
            got[key] = m.group(1).lower() if m else ""

        # ESP32-S3 by design: the core boards.txt sets
        # esp32s3.menu.FlashMode.qio.build.flash_mode=dio so the app image
        # header is always DIO even when the user selected QIO; the QIO
        # switch happens at bootloader time. Do not flag that as a drift.
        if (tcfg.get("chip") == "esp32s3"
                and expected["mode"] == "qio"
                and got.get("mode") == "dio"):
            got["mode"] = "qio"  # normalise for the comparison below

        mismatches = [k for k in ("mode", "freq", "size")
                      if expected[k] and got[k] != expected[k]]
        if mismatches:
            print_error(
                f"{img.name}: image header mismatch on {mismatches}. "
                f"Expected {expected}, got {got}"
            )
            all_ok = False
        else:
            print_success(f"{img.name}: header OK ({got})")
    return all_ok


def verify_flash_on_device(project_dir, target, port):
    """Run `esptool verify-flash` against a connected device for the produced
    bootloader + partitions + app + filesystem binaries. Returns True on pass.

    Covers AC #2 of TASK-290. Meaningful for the ESP32-S3 targets where
    multiple artifacts land at documented offsets.
    """
    tcfg = TARGETS[target]
    if "bootloader_offset" not in tcfg:
        print_warning(f"{tcfg['name']}: verify-flash expects a multi-artifact layout; skipped")
        return False

    build_dir = project_dir / "build"
    candidates = {
        tcfg["bootloader_offset"]: next(iter(build_dir.glob("**/bootloader.bin")), None),
        "0x8000": next(iter(list(build_dir.glob("**/partitions.bin")) + list(build_dir.glob("**/*.partitions.bin"))), None),
        tcfg["firmware_offset"]: next(iter(build_dir.glob("*.bin")), None),
        tcfg["fs_offset"]: next(iter(build_dir.glob("*littlefs*.bin")), None),
    }
    missing = [o for o, p in candidates.items() if p is None]
    if missing:
        print_error(f"verify-flash: missing artifacts for offsets {missing}")
        return False

    cmd = [
        sys.executable, "-m", "esptool",
        "--chip", tcfg["chip"],
        "--port", port,
        "verify-flash",
        "--flash-mode", tcfg["flash_mode"],
        "--flash-freq", tcfg["flash_freq"],
        "--flash-size", tcfg["flash_size"],
    ]
    for off, path in candidates.items():
        cmd.extend([off, str(path)])

    print_step(f"Verifying on-device flash [{tcfg['name']}] via {port}")
    if run_streamed(cmd) != 0:
        print_error("verify-flash reported a mismatch; see esptool output above")
        return False
    print_success("verify-flash: on-device image matches build output")
    return True


def setup_reproducible_env(project_dir, use_ccache=False):
    """Configure environment variables for reproducible builds and optional ccache.

    Per the deep-research flash-esp32 report (TASK-287): pin locale, timezone,
    PYTHONHASHSEED and SOURCE_DATE_EPOCH so repeated builds on the same source
    produce identical binaries. Also wire ccache into the build when the user
    asks for it. ccache with CCACHE_COMPILERCHECK=content is robust against
    silent compiler-version drift (ccache docs).

    Mutates os.environ in place and returns a dict of the keys set for logging.
    """
    pinned = {
        "LC_ALL": "C",
        "LANG": "C",
        "TZ": "UTC",
        "PYTHONHASHSEED": "0",
        # Pinned epoch (2024-01-01 UTC) so timestamps embedded in objects match
        # across machines. Override by exporting SOURCE_DATE_EPOCH before build.
        "SOURCE_DATE_EPOCH": os.environ.get("SOURCE_DATE_EPOCH", "1704067200"),
    }
    if use_ccache:
        ccache_dir = project_dir / ".cache" / "ccache"
        ccache_dir.mkdir(parents=True, exist_ok=True)
        pinned["CCACHE_DIR"] = str(ccache_dir)
        pinned["CCACHE_COMPILERCHECK"] = "content"
        pinned["CCACHE_LOGFILE"] = str(ccache_dir / "ccache.log")

    # Signal downstream (e.g. build_firmware) that reproducibility is on so
    # compiler flags like -ffile-prefix-map can be appended selectively.
    # Scoped to the current process only.
    pinned["OTGW_BUILD_REPRODUCIBLE"] = "1"

    for k, v in pinned.items():
        os.environ[k] = v
    return pinned


def write_build_manifest(project_dir, semver):
    """Compute sha256 hashes for every build artifact under build/ and write
    build/manifest.sha256.json. Used for release integrity checks and factory
    flash provenance (TASK-287).
    """
    build_dir = project_dir / "build"
    if not build_dir.exists():
        print_warning("Build directory not found, skipping manifest")
        return None

    artifacts = sorted(
        list(build_dir.rglob("*.bin")) + list(build_dir.rglob("*.elf"))
    )
    if not artifacts:
        print_warning("No build artifacts found, skipping manifest")
        return None

    print_step("Writing build manifest (sha256)")

    manifest = {
        "semver": semver,
        "generated": "build.py --manifest",
        "files": {},
    }
    for artifact in artifacts:
        h = hashlib.sha256()
        h.update(artifact.read_bytes())
        rel = artifact.relative_to(build_dir).as_posix()
        manifest["files"][rel] = {
            "sha256": h.hexdigest(),
            "size_bytes": artifact.stat().st_size,
        }

    manifest_path = build_dir / "manifest.sha256.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print_success(f"Manifest: {manifest_path} ({len(manifest['files'])} artifacts)")
    return manifest_path


def build_arg_parser():
    """Command-line parser for build.py (separate from main() so tests can parse argument lists)."""
    parser = argparse.ArgumentParser(
        description="Local build script for OTGW-firmware",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  build                                      # Full build of esp32-combo on Windows Command Prompt
  ./build.sh                                 # Full build of esp32-combo on Linux/macOS shells
  build --target esp32                       # OTGW32 (OTDirect) only
  build --target esp32-classic               # S3-in-Classic-socket (PIC) only
  build --target all                         # All three targets
  build --firmware                           # Build firmware only
  build --filesystem                         # Build filesystem only
  build                                      # Default: full build, merged bins, distribution zip
  build --no-merged --no-zip                 # Faster dev build: skip merged + zip steps
  build --compress                           # Also produce gzip-compressed merged-full.bin
  build --clean                              # Clean build artifacts (keeps PlatformIO libdeps)
  build --distclean                          # Full clean including cores/libraries cache
  build --arduino-cli                        # Use legacy arduino-cli backend
        """
    )

    # Backend selection
    backend_group = parser.add_mutually_exclusive_group()
    backend_group.add_argument(
        "--backend",
        choices=["arduino-cli", "platformio"],
        default="platformio",
        help="Build backend (default: platformio)"
    )
    backend_group.add_argument(
        "--arduino-cli",
        action="store_const",
        const="arduino-cli",
        dest="backend",
        help="Shorthand for --backend arduino-cli"
    )
    backend_group.add_argument(
        "--pio",
        action="store_const",
        const="platformio",
        dest="backend",
        help="Shorthand for --backend platformio"
    )

    parser.add_argument(
        "--firmware",
        action="store_true",
        help="Build firmware only"
    )
    parser.add_argument(
        "--filesystem",
        action="store_true",
        help="Build filesystem only"
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Clean build artifacts"
    )
    parser.add_argument(
        "--distclean",
        action="store_true",
        help="Remove build artifacts plus downloaded cores/libraries (slower)"
    )
    # --merged is now default-on so every build produces the artifacts needed
    # for both an initial USB flash (-merged-full.bin) and an OTA upgrade
    # (the existing .ino.bin / .littlefs.bin). Use --no-merged for fast
    # iterative dev builds where the merged step is unwanted.
    parser.add_argument(
        "--merged",
        dest="merged",
        action="store_true",
        default=True,
        help="Create merged binaries (factory + firmware-only) for each target [default]"
    )
    parser.add_argument(
        "--no-merged",
        dest="merged",
        action="store_false",
        help="Skip merged binary creation (faster dev builds; OTA artifacts still produced)"
    )
    parser.add_argument(
        "--compress",
        action="store_true",
        help="Compress the merged binary with gzip (requires --merged)"
    )
    # Distribution zip is also default-on. It packages the merged-full bin
    # together with both flash scripts and a README.txt, ready for end-user
    # download from a release page. --no-zip skips it for dev builds.
    parser.add_argument(
        "--zip",
        dest="zip_dist",
        action="store_true",
        default=True,
        help="Create per-target distribution zip with merged-full bin and flash scripts [default]"
    )
    parser.add_argument(
        "--no-zip",
        dest="zip_dist",
        action="store_false",
        help="Skip per-target distribution zip creation"
    )
    parser.add_argument(
        "--target",
        choices=["esp32", "esp32-classic", "esp32-combo", "esp32-combo-tlsdyn", "esp32-combo-trim", "all"],
        default="esp32-combo",
        help="Target platform: esp32, esp32-classic, esp32-combo, or all (default = esp32-combo)"
    )
    parser.add_argument(
        "--no-install-cli",
        action="store_true",
        help="Skip arduino-cli installation check/install (arduino-cli backend only)"
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable colored output"
    )
    parser.add_argument(
        "--ccache",
        action="store_true",
        help="Route compiler invocations through ccache (requires ccache on PATH)"
    )
    parser.add_argument(
        "--manifest",
        action="store_true",
        help="Write build/manifest.sha256.json with sha256 of every produced artifact"
    )
    parser.add_argument(
        "--reproducible",
        action="store_true",
        help="Pin LC_ALL, TZ, PYTHONHASHSEED, SOURCE_DATE_EPOCH for reproducible builds"
    )
    parser.add_argument(
        "--verify-image",
        action="store_true",
        help="After build, run esptool image-info on each .bin and confirm flash_mode/freq/size match the target config"
    )
    parser.add_argument(
        "--verify-flash",
        metavar="PORT",
        help="After build, run esptool verify-flash against the given serial port"
    )
    parser.add_argument(
        "--no-minify",
        action="store_true",
        help="Build the filesystem image with unminified web assets (debugging; TASK-1224)"
    )
    parser.add_argument(
        "--no-archive",
        action="store_true",
        help="Skip copying this build's artifacts to build-archive/<semver>/ (archiving is on by default)"
    )
    return parser


def build_lock_path():
    """One lock file for every worktree and session of this user (TASK-1488)."""
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".cache")
    return Path(base) / "OTGW-build" / "build.lock"


def _pid_alive(pid):
    """True when a process with this pid still runs."""
    if pid <= 0:
        return False
    if platform.system() == "Windows":
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _pid_start_ms(pid):
    """Start time of the process in epoch milliseconds, or None when it cannot be read.

    Together with the pid it identifies one process: Windows reuses a pid for an unrelated
    process soon after the old one ends (TASK-1553).
    """
    if pid <= 0:
        return None
    try:
        if platform.system() == "Windows":
            import ctypes
            from ctypes import wintypes
            kernel32 = ctypes.windll.kernel32
            kernel32.OpenProcess.restype = wintypes.HANDLE
            handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return None
            try:
                created, _exit, _kernel, _user = (wintypes.FILETIME() for _ in range(4))
                if not kernel32.GetProcessTimes(wintypes.HANDLE(handle), ctypes.byref(created), ctypes.byref(_exit),
                                                ctypes.byref(_kernel), ctypes.byref(_user)):
                    return None
                ticks = (created.dwHighDateTime << 32) | created.dwLowDateTime  # 100 ns since 1601-01-01
                return (ticks - 116444736000000000) // 10000
            finally:
                kernel32.CloseHandle(handle)
        if os.path.exists("/proc/self/stat"):
            with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
                stat = f.read()
            ticks = int(stat.rsplit(")", 1)[1].split()[19])  # field 22: start time in clock ticks since boot
            with open("/proc/stat", encoding="utf-8") as f:
                boot = next(int(line.split()[1]) for line in f if line.startswith("btime "))
            return boot * 1000 + ticks * 1000 // os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError, StopIteration):
        return None
    return None


def _pid_name(pid):
    """Executable name of the process, or '?' when it cannot be read (shown in the wait message)."""
    try:
        if platform.system() == "Windows":
            import ctypes
            from ctypes import wintypes
            kernel32 = ctypes.windll.kernel32
            kernel32.OpenProcess.restype = wintypes.HANDLE
            handle = kernel32.OpenProcess(0x1000, False, pid)
            if not handle:
                return "?"
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(len(buf))
                if kernel32.QueryFullProcessImageNameW(wintypes.HANDLE(handle), 0, buf, ctypes.byref(size)):
                    return os.path.basename(buf.value)
            finally:
                kernel32.CloseHandle(handle)
            return "?"
        with open(f"/proc/{pid}/comm", encoding="utf-8") as f:
            return f.read().strip() or "?"
    except OSError:
        return "?"


def _holder_is_live(lines):
    """True when the process that wrote this lock file still runs (TASK-1553).

    New format: line 4 holds the holder's start time in epoch ms; a live pid with another start
    time is a reused pid, so the lock is stale. Old format (no line 4): a live pid whose process
    started more than 2 s after the lock was written is a reused pid; when the start time cannot
    be read the holder counts as live (the conservative answer).
    """
    try:
        pid = int(lines[0]) if lines else 0
    except ValueError:
        return False
    if not _pid_alive(pid):
        return False
    started = _pid_start_ms(pid)
    if started is None:
        return True
    if len(lines) >= 4:
        try:
            return started == int(lines[3])
        except ValueError:
            return True
    try:
        written = time.mktime(time.strptime(lines[2].strip(), "%Y-%m-%d %H:%M:%S"))
    except (IndexError, ValueError):
        return True
    return started / 1000.0 <= written + 2.0


def acquire_build_lock(project_dir, wait_minutes=None, poll_seconds=10, lock_path=None):
    """Machine-wide build lock (maintainer 2026-10-29: never more than one build at a time).

    Creates the lock file exclusively. While another live build holds it, waits and prints the
    holder; a lock whose pid is dead is taken over. OTGW_BUILD_LOCK_WAIT=<minutes> bounds the
    wait (0 = refuse at once). Returns the lock path; the caller releases it with
    release_build_lock().
    """
    lock = Path(lock_path) if lock_path else build_lock_path()
    lock.parent.mkdir(parents=True, exist_ok=True)
    if wait_minutes is None:
        raw = os.environ.get("OTGW_BUILD_LOCK_WAIT", "").strip()
        wait_minutes = float(raw) if raw else 120.0
    deadline = time.time() + wait_minutes * 60.0
    told = False
    while True:
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(f"{os.getpid()}\n{project_dir}\n{time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            return lock
        except FileExistsError:
            try:
                lines = lock.read_text(encoding="utf-8").splitlines()
                holder_pid = int(lines[0]) if lines else 0
            except (OSError, ValueError):
                lines, holder_pid = [], 0
            if not _holder_is_live(lines):
                print_warning(f"Removing stale build lock (pid {holder_pid} is not running or was reused by another process): {lock}")
                try:
                    lock.unlink()
                except FileNotFoundError:
                    pass
                continue
            holder = (" | ".join(lines[:3]) if lines else "unknown") + f" | process {_pid_name(holder_pid)}"
            if time.time() >= deadline:
                print_error(f"Another build is running ({holder}); not starting a second one. Lock: {lock}")
                sys.exit(3)
            if not told:
                print_info(f"Waiting for the running build to finish ({holder}); lock: {lock}")
                told = True
            time.sleep(poll_seconds)


def release_build_lock(lock):
    """Remove the lock if this process still owns it."""
    try:
        lines = Path(lock).read_text(encoding="utf-8").splitlines()
        if lines and int(lines[0]) == os.getpid():
            Path(lock).unlink()
    except (OSError, ValueError):
        pass


def main():
    """Main build script entry point"""
    args = build_arg_parser().parse_args()

    # TASK-1725: stop before any work when OpenTherm or SimpleTelnet is not checked out (an empty
    # submodule directory in a new worktree), with the command that fixes it, instead of a compiler error.
    sys.path.insert(0, str(Path(__file__).parent.resolve() / "scripts"))
    import submodule_check
    submodule_check.check(Path(__file__).parent.resolve(), submodule_check.BUILD)
    # TASK-3639: and refuse when one is checked out at another commit than HEAD records (read-only check).
    # It prints its line after the build log opens below, so the pass or WARNING line is in the log.
    _drift_line = submodule_check.check_drift(Path(__file__).parent.resolve(), submodule_check.BUILD, echo=False)

    # TASK-1488: one build at a time on this machine, across all sessions and worktrees.
    import atexit
    _lock = acquire_build_lock(Path(__file__).parent.resolve())
    atexit.register(release_build_lock, _lock)

    # TASK-1894: the whole run, child tools included, also goes to build/logs/ (latest.log after the run).
    _log_path = start_build_log(Path(__file__).parent.resolve())
    atexit.register(stop_build_log, _log_path)
    print_info(f"Build log: {_log_path} (copied to build/logs/latest.log at the end)")
    print(_drift_line)   # TASK-3639: the submodule check line, now inside the build log

    # Disable colors if requested or on Windows (unless ANSICON is present)
    if args.no_color or (platform.system() == "Windows" and not os.environ.get("ANSICON")):
        Colors.disable()
    
    # Validate arguments
    if args.compress and not args.merged:
        print_error("--compress requires --merged flag")
        sys.exit(2)
    
    # Get project directory (script should be in project root)
    project_dir = Path(__file__).parent.resolve()

    # Apply reproducible-build env and ccache wiring before any tool runs.
    if args.reproducible or args.ccache:
        pinned = setup_reproducible_env(project_dir, use_ccache=args.ccache)
        print_info(
            "Build env pinned: " + ", ".join(f"{k}={v}" for k, v in pinned.items())
        )

    use_pio = (args.backend == "platformio")

    print(f"{Colors.HEADER}{Colors.BOLD}")
    print("=" * 60)
    print("  OTGW-firmware Local Build Script")
    print(f"  Backend: {'PlatformIO' if use_pio else 'arduino-cli'}")
    print("=" * 60)
    print(f"{Colors.ENDC}")

    # Check system
    system, machine = get_system_info()

    # Check Python version
    check_python_version()

    # Handle cleaning options
    if args.distclean and args.clean:
        print_error("Use only one of --clean or --distclean")
        sys.exit(2)
    if args.clean:
        clean_build(project_dir)
        return
    if args.distclean:
        clean_build(project_dir, distclean=True)
        return

    # Self-heal missing git submodules (fresh clone / web-container sessions)
    ensure_submodules(project_dir)

    # Resolve target list
    if args.target == "all":
        target_names = [target for target in TARGETS if target not in (TLS_POC_TARGET, TRIM_TARGET)]
    else:
        target_names = [args.target]

    if args.target in (TLS_POC_TARGET, TRIM_TARGET):
        if not use_pio:
            print_error(f"{args.target} requires the PlatformIO backend")
            sys.exit(2)

    print_info(f"Target(s): {', '.join(TARGETS[t]['name'] for t in target_names)}")

    # Backend-specific setup
    config_file = None
    if use_pio:
        check_platformio()
    else:
        # Arduino-CLI setup
        if not args.no_install_cli:
            cli_install_dir = install_arduino_cli(system)
            if cli_install_dir:
                current_path = os.environ.get("PATH", "")
                os.environ["PATH"] = f"{cli_install_dir}{os.pathsep}{current_path}"
                print_info(f"Added {cli_install_dir} to PATH for this build session")

        config_file = setup_arduino_config(project_dir, target_names)
        install_dependencies(project_dir, config_file, target_names)

    # Update version
    update_version(project_dir)

    # TASK-1640: gzip the firmware update pages into their PROGMEM header before any
    # compile (the arduino-cli path does not run the PlatformIO pre-scripts).
    webui_pages.write_update_header(project_dir)
    webui_pages.write_asset_headers(project_dir)   # TASK-1955 (ADR-247): settings help + replay fixture, deflated

    # TASK-1224: stage (and minify) the web assets once for all targets; the
    # filesystem image is built from this copy, data/ stays untouched.
    fs_dir = None
    if not (args.firmware and not args.filesystem):
        fs_dir = prepare_filesystem_staging(project_dir, target_names[0], minify=not args.no_minify)

    # Get semantic version
    semver = get_semver(project_dir)
    print_info(f"Building version: {semver}")

    # Create build directory
    create_build_directory(project_dir)

    # TASK-1223.3: the safeboot updater is shared by every 4MB target; build it
    # once with the firmware (a no-op while the table has no safeboot partition).
    if use_pio and not (args.filesystem and not args.firmware):
        build_safeboot(project_dir, semver)

    # Build each target
    for target in target_names:
        tcfg = TARGETS[target]
        print(f"\n{Colors.HEADER}{Colors.BOLD}--- Building for {tcfg['name']} ---{Colors.ENDC}\n")

        # TASK-1223.6: check the LittleFS budget before building the image. On a
        # first build mklittlefs may not be installed yet; then the check runs
        # right after the filesystem build, which installs it.
        budget_checked = fs_dir is None or enforce_littlefs_budget(project_dir, target, fs_dir)

        if use_pio:
            # PlatformIO build path
            if args.firmware and not args.filesystem:
                build_firmware_pio(project_dir, target)
                collect_pio_artifacts(project_dir, target, want_firmware=True, want_filesystem=False, want_elf=True)
            elif args.filesystem and not args.firmware:
                build_filesystem_pio(project_dir, target, fs_dir)
                collect_pio_artifacts(project_dir, target, want_firmware=False, want_filesystem=True, want_elf=False)
            else:
                build_firmware_pio(project_dir, target)
                collect_pio_artifacts(project_dir, target, want_firmware=True, want_filesystem=False, want_elf=True)
                build_filesystem_pio(project_dir, target, fs_dir)
                collect_pio_artifacts(project_dir, target, want_firmware=False, want_filesystem=True, want_elf=False)
        else:
            # Arduino-CLI build path
            if args.firmware and not args.filesystem:
                build_firmware(project_dir, config_file, target)
            elif args.filesystem and not args.firmware:
                build_filesystem(project_dir, config_file, target, fs_dir)
            else:
                build_firmware(project_dir, config_file, target)
                build_filesystem(project_dir, config_file, target, fs_dir)

            consolidate_build_artifacts(project_dir, target)

        if not budget_checked:
            enforce_littlefs_budget(project_dir, target, fs_dir, required=True)

        # Rename artifacts with version
        rename_build_artifacts(project_dir, semver, target)
        if not verify_app_version_string(project_dir, semver, target):
            sys.exit(4)

        # Create merged binaries if requested
        if args.merged:
            if not check_esptool():
                print_error("esptool is required for creating merged binaries")
                sys.exit(1)

            flash_offset = tcfg.get("bootloader_offset", "0x0")

            # ESP32-S3: produce both variants
            # 1) firmware-only merged (preserves existing filesystem/settings on flash)
            fw_merged = create_merged_binary(project_dir, semver, target,
                                             compress=False, include_filesystem=False)
            if not fw_merged:
                print_error(f"Failed to create firmware-only merged binary for {tcfg['name']}")
                sys.exit(1)
            print_info(f"Firmware flash:  esptool.py --chip {tcfg['chip']} --port <PORT> -b 460800 write_flash {flash_offset} {fw_merged.name}")

            # 2) full merged (bootloader + partitions + app + filesystem, for factory install)
            full_merged = create_merged_binary(project_dir, semver, target,
                                               compress=args.compress, include_filesystem=True)
            if not full_merged:
                print_error(f"Failed to create full merged binary for {tcfg['name']}")
                sys.exit(1)
            print_info(f"Factory flash:   esptool.py --chip {tcfg['chip']} --port <PORT> -b 460800 write_flash {flash_offset} {full_merged.name}")

        # Per-target distribution zip: bundle the merged-full bin together
        # with the cross-platform flash scripts. Requires --merged to have
        # produced a *-merged-full.bin earlier in this iteration.
        if args.zip_dist and args.merged:
            create_distribution_zip(project_dir, semver, target)

    # Optional sha256 manifest before listing
    if args.manifest:
        write_build_manifest(project_dir, semver)

    # Optional image-header / on-device flash verification (TASK-290).
    if args.verify_image:
        for target in target_names:
            if not verify_image_header(project_dir, target):
                print_error(f"Image verification failed for {TARGETS[target]['name']}")
                sys.exit(3)

    if args.verify_flash:
        # verify-flash only makes sense for one target at a time; pick the
        # first target the user asked for.
        if not verify_flash_on_device(project_dir, target_names[0], args.verify_flash):
            print_error("On-device verify-flash failed")
            sys.exit(3)

    # Stage flash helper scripts so they ship with release artifacts.
    copy_flash_scripts(project_dir)

    # Archive this build (unique per semver+githash) before listing
    if not args.no_archive:
        archive_build_artifacts(project_dir, semver)

    # List build artifacts
    list_build_artifacts(project_dir)

    # Clean up temporary directory (arduino-cli only; PlatformIO uses .pio/)
    if not use_pio:
        cleanup_temp_directory(project_dir)

    # TASK-337: reaching this line means every target produced its expected
    # artifacts. Per-target failures (subprocess non-zero, missing artifact
    # via verify_artifact_exists, or collect_pio_artifacts finding nothing)
    # all call sys.exit() earlier in this loop. The success banner is therefore
    # genuinely gated on full per-target success, not just on subprocess exit
    # codes that some toolchains return as 0 even when nothing was built.
    print(f"\n{Colors.OKGREEN}{Colors.BOLD}")
    print("=" * 60)
    print("  Build completed successfully!")
    print("=" * 60)
    print(f"{Colors.ENDC}")
    print_info("Build artifacts are in the 'build' directory")
    append_build_ledger(project_dir, semver, target_names)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print_error("\nBuild interrupted by user")
        sys.exit(1)
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        traceback.print_exc()
        sys.exit(1)
