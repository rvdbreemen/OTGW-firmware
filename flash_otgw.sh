#!/usr/bin/env bash
# =============================================================================
#  flash_otgw.sh - Zero-install flash tool for OTGW-firmware (Linux/macOS)
# -----------------------------------------------------------------------------
#  Distributed with each OTGW-firmware release. Downloads Espressif's
#  standalone esptool binary on first run — no Python or pip required.
#
#  Flashes the two release binaries onto an ESP8266:
#    • OTGW-firmware-*.ino.bin      (firmware)   at 0x0
#    • OTGW-firmware*.littlefs.bin  (filesystem) at 0x200000
#
#  If the release binaries are not present in the script directory, they are
#  auto-downloaded from the newest stable 1.x (v1.*) GitHub release and
#  integrity-checked against the SHA256SUMS of that release.
#
#  Serial port is auto-detected by USB VID/PID (CP210x / CH340 / FTDI).
#
#  Usage:
#    ./flash_otgw.sh                         # auto-detect everything
#    ./flash_otgw.sh --port /dev/ttyUSB0     # explicit port
#    ./flash_otgw.sh --list-ports            # show detected ports and exit
#    ./flash_otgw.sh --yes                   # skip confirmation prompt
#    ./flash_otgw.sh --help
#
#  Supported hardware: Nodoshop OTGW with Wemos D1 mini / NodeMCU (ESP8266)
# =============================================================================

set -e
set -u
set -o pipefail 2>/dev/null || true

ORIGINAL_ARGS=("$@")

# ---- Pinned versions / hashes -----------------------------------------------
# Keep ESPTOOL_VERSION in sync with flash_otgw.bat
# (enforced by .github/workflows/flash-scripts-lint.yml).
ESPTOOL_VERSION="v4.8.1"

# Pinned esptool SHA256 (https://github.com/espressif/esptool/releases/tag/v4.8.1)
ESPTOOL_SHA256_LINUX_AMD64="84c18a8b46224f53ddf69775945600558eaceb35f61892bfeea65a248e6bd874"
ESPTOOL_SHA256_LINUX_ARM64="dbbe06ccf2fa4b33e5e6f466db740235b08891d5b1d57ef1b0091915cec60562"
ESPTOOL_SHA256_LINUX_ARM32="5ea486d974a7cbc0dfcc329ab8674e77b50d06412da1cea9fa1865f68adb18ee"
ESPTOOL_SHA256_MACOS="d25735b1b8939003dae6d1f193668d6c9e565e0f581606f44d7396b0ca623906"

GITHUB_REPO="rvdbreemen/OTGW-firmware"
# Never use releases/latest: that can be a 2.x release, which is for another board.
GITHUB_API="https://api.github.com/repos/${GITHUB_REPO}"
GITHUB_RELEASES="https://github.com/${GITHUB_REPO}/releases"

# USB-serial VID/PID allowlist (lower-case hex, no separator)
USB_VID_PID_LIST="10c4:ea60 1a86:7523 0403:6001"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLS_DIR="${SCRIPT_DIR}/tools/esptool"
ESPTOOL_BIN="${TOOLS_DIR}/esptool"

# Exit codes
EXIT_OK=0
EXIT_GENERIC=1
EXIT_BAD_ARGS=2
EXIT_SHA_MISMATCH=3

# ---- Terminal colours -------------------------------------------------------
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
    C_GREEN=$'\033[0;32m'; C_RED=$'\033[0;31m'; C_YELLOW=$'\033[0;33m'
    C_CYAN=$'\033[0;36m';  C_BOLD=$'\033[1m';   C_RESET=$'\033[0m'
else
    C_GREEN=""; C_RED=""; C_YELLOW=""; C_CYAN=""; C_BOLD=""; C_RESET=""
fi

ok()   { printf "%s[OK]%s    %s\n" "$C_GREEN"  "$C_RESET" "$*"; }
info() { printf "%s[INFO]%s  %s\n" "$C_CYAN"   "$C_RESET" "$*"; }
warn() { printf "%s[WARN]%s  %s\n" "$C_YELLOW" "$C_RESET" "$*"; }
err()  { printf "%s[ERROR]%s %s\n" "$C_RED"    "$C_RESET" "$*" >&2; }
step() { printf "\n%s[STEP]%s  %s\n" "$C_BOLD$C_CYAN" "$C_RESET" "$*"; }

# ---- Defaults ---------------------------------------------------------------
ARG_PORT=""
ARG_BAUD="460800"
ARG_YES=0
ARG_LIST_PORTS=0
ARG_NO_SUDO=0

# ---- Help -------------------------------------------------------------------
show_help() {
    cat <<EOF
NAME
  flash_otgw.sh - Zero-install flash tool for OTGW-firmware (ESP8266)

SYNOPSIS
  ./flash_otgw.sh [options]

DESCRIPTION
  Flashes the firmware (0x0) and filesystem (0x200000) onto a Nodoshop OTGW
  WiFi module. Looks for the release binaries next to this script:
      OTGW-firmware-*.ino.bin       firmware
      OTGW-firmware*.littlefs.bin   filesystem
  If either is missing, downloads the newest stable 1.x release from GitHub
  and verifies SHA256 against the SHA256SUMS of that release.

  The serial port is auto-detected by USB VID/PID (CP210x, CH340, FTDI).
  If none or more than one is found, the script asks for the port; pass
  --port to choose it up front.

OPTIONS
  --port <dev>    Serial port (e.g. /dev/ttyUSB0, /dev/cu.usbserial-XXXX).
  --baud N        Override baud rate (default: ${ARG_BAUD}).
  --yes, -y       Skip the "Continue? [y/N]" confirmation prompt.
  --list-ports    List detected serial ports (with VID/PID) and exit.
  --no-sudo       Disable silent sudo escalation on Linux. With --no-sudo
                  and a non-writable port, prints instructions for adding
                  yourself to the dialout group and exits non-zero.
  --help, -h      Show this help.

FIRST-RUN BEHAVIOUR
  Downloads esptool ${ESPTOOL_VERSION} to ./tools/esptool/ (SHA256-verified).
  On Linux, silently re-executes under sudo when the serial device is not
  writable (override with --no-sudo).

AFTER FLASHING
  The device opens a WiFi AP named "OTGW-<MAC-address>".
  Connect and browse to http://192.168.4.1 to configure WiFi.
EOF
}

# ---- Parse arguments --------------------------------------------------------
while [ $# -gt 0 ]; do
    case "$1" in
        --port)         ARG_PORT="$2"; shift 2 ;;
        --baud)         ARG_BAUD="$2"; shift 2 ;;
        --yes|-y)       ARG_YES=1; shift ;;
        --list-ports)   ARG_LIST_PORTS=1; shift ;;
        --no-sudo)      ARG_NO_SUDO=1; shift ;;
        --help|-h)      show_help; exit "$EXIT_OK" ;;
        *) err "Unknown argument: $1"; echo "Run './flash_otgw.sh --help' for usage."; exit "$EXIT_BAD_ARGS" ;;
    esac
done

# ---- Generic helpers --------------------------------------------------------
sha256_of() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print $1}'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    else
        err "sha256sum or shasum is required for integrity verification."
        return 1
    fi
}

verify_sha256() {
    # $1 = path, $2 = expected hex
    local actual
    actual="$(sha256_of "$1")" || return 1
    if [ "$actual" != "$2" ]; then
        err "SHA256 mismatch for $(basename "$1")"
        err "  expected: $2"
        err "  actual:   $actual"
        return 1
    fi
}

http_get() {
    # $1 = URL, $2 = output path, $3 = optional file for the response headers.
    # Echoes HTTP status (or "000" on transport error).
    local url="$1" out="$2" headers="${3:-/dev/null}" code ok=0 log
    if command -v curl >/dev/null 2>&1; then
        code="$(curl -fsSL --retry 2 -A "OTGW-Flash-Tool" -D "$headers" -w "%{http_code}" -o "$out" "$url" 2>/dev/null)" && ok=1
    elif command -v wget >/dev/null 2>&1; then
        log="$(wget -q -S --user-agent="OTGW-Flash-Tool" -O "$out" "$url" 2>&1)" && ok=1
        printf "%s\n" "$log" > "$headers"
        code="$(printf "%s\n" "$log" | awk '/^ *HTTP\// { c = $2 } END { print c }')"
        [ "$ok" = "0" ] || code="200"
    else
        err "Neither curl nor wget is available. Install one and re-run."
        return 1
    fi
    # A transfer that broke off halfway can still report 200.
    if [ "$ok" = "0" ]; then
        case "$code" in [45][0-9][0-9]) ;; *) code="000" ;; esac
    fi
    echo "$code"
}

# ---- Linux: silent sudo escalation (default) --------------------------------
maybe_sudo_relaunch() {
    [ "$(uname -s)" = "Linux" ] || return 0
    [ "${EUID:-$(id -u)}" -ne 0 ] || return 0   # already root

    local need_sudo=0 d
    for d in /dev/ttyUSB0 /dev/ttyACM0 /dev/ttyUSB1 /dev/ttyACM1; do
        [ -e "$d" ] || continue
        [ -w "$d" ] || need_sudo=1
    done
    [ "$need_sudo" = "1" ] || return 0

    # Already in dialout/uucp? Bad group cache, not a permission issue.
    local grp
    for grp in dialout uucp; do
        if id -nG "$USER" 2>/dev/null | grep -qw "$grp"; then
            warn "User $USER is in '$grp' but cannot write to the serial device."
            warn "Try logging out and back in to refresh group membership."
            return 0
        fi
    done

    if [ "$ARG_NO_SUDO" = "1" ]; then
        err "Serial device is not writable and --no-sudo was passed."
        err "To grant permanent access without sudo, add yourself to the"
        err "serial group and log out / back in:"
        err "    sudo usermod -aG dialout \$USER     # Debian/Ubuntu"
        err "    sudo usermod -aG uucp \$USER        # Arch/Fedora"
        exit "$EXIT_GENERIC"
    fi

    info "Serial device not writable — re-running with sudo..."
    exec sudo -E bash "$0" "${ORIGINAL_ARGS[@]}"
}

# ---- Platform detection -----------------------------------------------------
detect_platform() {
    local kernel arch
    kernel="$(uname -s)"
    arch="$(uname -m)"
    case "$kernel" in
        Linux)
            case "$arch" in
                x86_64|amd64)       echo "linux-amd64" ;;
                aarch64|arm64)      echo "linux-arm64" ;;
                armv7l|armv7|armhf) echo "linux-arm32" ;;
                *) err "Unsupported Linux arch: $arch"; return 1 ;;
            esac ;;
        Darwin)
            echo "macos" ;;
        MINGW*|MSYS*|CYGWIN*)
            err "Detected Windows shell. Use flash_otgw.bat from cmd.exe or PowerShell."
            return 1 ;;
        *) err "Unsupported OS: $kernel"; return 1 ;;
    esac
}

expected_esptool_sha256() {
    case "$1" in
        linux-amd64) echo "$ESPTOOL_SHA256_LINUX_AMD64" ;;
        linux-arm64) echo "$ESPTOOL_SHA256_LINUX_ARM64" ;;
        linux-arm32) echo "$ESPTOOL_SHA256_LINUX_ARM32" ;;
        macos)       echo "$ESPTOOL_SHA256_MACOS" ;;
        *) return 1 ;;
    esac
}

# ---- Ensure esptool is present (with SHA256 verification) -------------------
ensure_esptool() {
    if [ -x "$ESPTOOL_BIN" ]; then
        ok "esptool: $ESPTOOL_BIN"
        return 0
    fi

    local platform_tag asset_name url zip_path expected_sha code
    platform_tag="$(detect_platform)" || exit "$EXIT_GENERIC"
    asset_name="esptool-${ESPTOOL_VERSION}-${platform_tag}.zip"
    url="https://github.com/espressif/esptool/releases/download/${ESPTOOL_VERSION}/${asset_name}"
    expected_sha="$(expected_esptool_sha256 "$platform_tag")" \
        || { err "No pinned SHA256 for platform $platform_tag."; exit "$EXIT_GENERIC"; }

    info "Downloading esptool ${ESPTOOL_VERSION} (${platform_tag})..."
    mkdir -p "$TOOLS_DIR"
    zip_path="${TOOLS_DIR}/${asset_name}"

    code="$(http_get "$url" "$zip_path")"
    if [ "$code" != "200" ] && [ "$code" != "302" ]; then
        err "Download failed (HTTP $code): $url"
        exit "$EXIT_GENERIC"
    fi

    info "Verifying esptool SHA256..."
    verify_sha256 "$zip_path" "$expected_sha" \
        || { rm -f "$zip_path"; exit "$EXIT_SHA_MISMATCH"; }
    ok "esptool SHA256 verified"

    command -v unzip >/dev/null 2>&1 \
        || { err "'unzip' is required. Install it and re-run."; exit "$EXIT_GENERIC"; }
    info "Extracting esptool..."
    unzip -q -o "$zip_path" -d "$TOOLS_DIR"

    local found
    found="$(find "$TOOLS_DIR" -maxdepth 4 -type f -name esptool 2>/dev/null | head -n 1)"
    [ -n "$found" ] || { err "Extracted archive did not contain an esptool binary."; exit "$EXIT_GENERIC"; }

    cp "$found" "$ESPTOOL_BIN"
    chmod +x "$ESPTOOL_BIN"
    rm -f "$zip_path"
    ok "esptool installed: $ESPTOOL_BIN"
}

# ---- Version-aware file selection -------------------------------------------
find_highest_version() {
    # $1 = directory, $2 = file name end. Outputs the highest version (sort -V),
    # or nothing. Only names with a version number right after OTGW-firmware
    # count, so 2.x (esp32) files are left out.
    local f
    for f in "$1"/OTGW-firmware[-.][0-9]*"$2"; do
        if [ -f "$f" ]; then printf "%s\n" "$f"; fi
    done | sort -V -r | sed -n 1p
}

extract_firmware_version() {
    # OTGW-firmware-1.10.0.ino.bin -> 1.10.0
    basename "$1" | sed -E 's/^OTGW-firmware-?(.+)\.ino\.bin$/\1/'
}

# ---- GitHub release download ------------------------------------------------
github_failed() {
    # $1 = HTTP status, $2 = what was asked for
    case "$1" in
        403|429) err "GitHub refused the request for $2 (HTTP $1). Without a login the limit"
                 err "is 60 requests per hour: try again in an hour." ;;
        000)     err "Could not get $2 from GitHub. Check the internet connection." ;;
        *)       err "GitHub answered HTTP $1 for $2. Try again later." ;;
    esac
}

find_v1_release() {
    # Echoes the tag of the newest stable 1.x release. $1 = file for the answers.
    local json="$1" url="${GITHUB_API}/git/matching-refs/tags/v1" code versions="" v pages=0
    while [ -n "$url" ]; do
        pages=$((pages + 1))
        [ "$pages" -le 20 ] || { err "The list of versions from GitHub does not end."; return 1; }
        code="$(http_get "$url" "$json" "${json}.headers")"
        [ "$code" = "200" ] || { github_failed "$code" "the list of versions"; return 1; }
        versions="${versions} $(grep -oE '"refs/tags/v1\.[0-9]+\.[0-9]+"' "$json" | tr -d '"' | sed 's|refs/tags/v||' || true)"
        url="$(tr -d '\r' < "${json}.headers" | sed -n 's/^ *[Ll][Ii][Nn][Kk]:.*<\([^>]*\)>; *rel="next".*/\1/p')"
    done
    # A tag can be without a release, and a release can be a draft or a prerelease.
    for v in $(printf "%s\n" $versions | sort -t. -k1,1nr -k2,2nr -k3,3nr); do
        code="$(http_get "${GITHUB_API}/releases/tags/v${v}" "$json")"
        [ "$code" != "404" ] || continue
        [ "$code" = "200" ] || { github_failed "$code" "release v${v}"; return 1; }
        if ! grep -qE '"(draft|prerelease)" *: *true' "$json"; then
            echo "v${v}"
            return 0
        fi
    done
    err "No stable 1.x release found on GitHub."
    return 1
}

download_release_binaries() {
    # Sets FW_FILE and FS_FILE. The files get that name after the SHA256 check;
    # until then they end in .part, so no run ever flashes an unchecked download.
    local tag sums="${SCRIPT_DIR}/SHA256SUMS" code name
    info "Looking for the newest stable 1.x release on GitHub..."
    mkdir -p "$TOOLS_DIR"
    tag="$(find_v1_release "${TOOLS_DIR}/github.json")" || return 1
    ok "Release: $tag"

    code="$(http_get "${GITHUB_RELEASES}/download/${tag}/SHA256SUMS" "$sums")"
    [ "$code" = "200" ] || { github_failed "$code" "SHA256SUMS of $tag"; return 1; }
    FW_FILE=""; FS_FILE=""
    for name in $(grep -oE 'OTGW-firmware[-.][0-9][0-9A-Za-z.+-]*\.(ino|littlefs)\.bin' "$sums" || true); do
        info "Downloading ${name}..."
        code="$(http_get "${GITHUB_RELEASES}/download/${tag}/${name}" "${SCRIPT_DIR}/${name}.part")"
        [ "$code" = "200" ] || { github_failed "$code" "$name"; return 1; }
        case "$name" in
            *.ino.bin) FW_FILE="${SCRIPT_DIR}/${name}" ;;
            *)         FS_FILE="${SCRIPT_DIR}/${name}" ;;
        esac
    done
    if [ -z "$FW_FILE" ] || [ -z "$FS_FILE" ]; then
        err "Release $tag has no firmware or no filesystem file."
        return 1
    fi
}

verify_against_sums() {
    # $1 = binary path (.part is left out of the name), $2 = SHA256SUMS path
    local file="$1" sums="$2" fn expected actual
    fn="$(basename "$file" .part)"
    expected="$(awk -v f="$fn" 'BEGIN{IGNORECASE=0} { if ($2 == f || $2 == "*"f) { print $1; exit } }' "$sums")"
    if [ -z "$expected" ]; then
        err "No SHA256 entry for $fn in SHA256SUMS."
        return 1
    fi
    actual="$(sha256_of "$file")" || return 1
    if [ "$expected" != "$actual" ]; then
        err "SHA256 mismatch for $fn"
        err "  expected: $expected"
        err "  actual:   $actual"
        return 1
    fi
    ok "SHA256 verified: $fn"
}

# ---- Serial port detection (VID/PID-aware) ----------------------------------
linux_port_info() {
    # $1 = device path (/dev/ttyUSB0 etc). Echoes: <vid:pid>\t<description>
    # Returns 1 if no USB-serial sysfs entry.
    local dev="$1" base sys vid pid product manufacturer
    base="$(basename "$dev")"
    sys="/sys/class/tty/${base}"
    [ -e "$sys/device" ] || return 1
    local devpath
    devpath="$(realpath "$sys/device" 2>/dev/null)" || return 1
    # Walk up to find idVendor/idProduct
    while [ -n "$devpath" ] && [ "$devpath" != "/" ]; do
        if [ -f "$devpath/idVendor" ] && [ -f "$devpath/idProduct" ]; then
            vid="$(cat "$devpath/idVendor" 2>/dev/null)"
            pid="$(cat "$devpath/idProduct" 2>/dev/null)"
            product="$(cat "$devpath/product" 2>/dev/null || true)"
            manufacturer="$(cat "$devpath/manufacturer" 2>/dev/null || true)"
            printf "%s:%s\t%s %s\n" "$vid" "$pid" "$manufacturer" "$product"
            return 0
        fi
        devpath="$(dirname "$devpath")"
    done
    return 1
}

macos_port_info() {
    # $1 = device path (/dev/cu.usbserial-XXXX). Echoes: <vid:pid>\t<description>
    # Uses ioreg to map the device path to USB VID/PID. ioreg prints a tree: the
    # USB device with its IDs first, the serial port deeper in the same branch.
    # Plain awk only: the awk of macOS has no match() with an array.
    local dev="$1" out
    out="$(ioreg -r -c IOUSBHostDevice -l -w 0 2>/dev/null || true)"
    [ -n "$out" ] || out="$(ioreg -r -c IOUSBDevice -l -w 0 2>/dev/null || true)"
    [ -n "$out" ] || return 1
    awk -v dev="$dev" '
        function value(s) { sub(/^[^=]*= /, "", s); gsub(/"/, "", s); return s }
        /<class [A-Za-z]*USB(Host)?Device,/ { vid = ""; pid = ""; product = "" }
        /"idVendor" = /         { vid = value($0) }
        /"idProduct" = /        { pid = value($0) }
        /"USB Product Name" = / { product = value($0) }
        /"IOCalloutDevice" = /  {
            if (value($0) == dev && vid != "" && pid != "") {
                printf "%04x:%04x\t%s\n", vid, pid, product
                exit
            }
        }
    ' <<< "$out"
}

port_vid_pid_match() {
    # $1 = "vid:pid". Returns 0 if in allowlist.
    local needle="$1" entry
    for entry in $USB_VID_PID_LIST; do
        [ "$needle" = "$entry" ] && return 0
    done
    return 1
}

candidate_ports() {
    case "$(uname -s)" in
        Linux)  ls -1 /dev/ttyUSB* /dev/ttyACM* 2>/dev/null ;;
        Darwin) ls -1 /dev/cu.usbserial-* /dev/cu.usbmodem* /dev/cu.SLAB_USBtoUART* \
                       /dev/cu.wchusbserial* 2>/dev/null ;;
    esac
}

list_serial_ports() {
    local kernel p info vidpid desc
    kernel="$(uname -s)"
    local found=0
    while IFS= read -r p; do
        [ -n "$p" ] || continue
        case "$kernel" in
            Linux)  info="$(linux_port_info "$p" 2>/dev/null || true)" ;;
            Darwin) info="$(macos_port_info "$p" 2>/dev/null || true)" ;;
            *)      info="" ;;
        esac
        if [ -n "$info" ]; then
            vidpid="$(printf '%s' "$info" | cut -f1)"
            desc="$(printf '%s' "$info" | cut -f2-)"
        else
            vidpid="?"
            desc=""
        fi
        printf "  %-30s %-12s %s\n" "$p" "$vidpid" "$desc"
        found=$((found + 1))
    done < <(candidate_ports | sort)
    [ "$found" -gt 0 ] || info "No serial ports detected."
}

detect_port() {
    # Echoes the port of the only known USB-serial adapter. With none or more
    # than one it echoes nothing: the flash erases whatever board is on the port.
    # On macOS one adapter with two drivers has two ports, and only one works:
    # that counts as two, so the user is asked.
    local kernel p info vidpid matched="" count=0
    kernel="$(uname -s)"

    while IFS= read -r p; do
        [ -n "$p" ] || continue
        case "$kernel" in
            Linux)  info="$(linux_port_info "$p" 2>/dev/null || true)" ;;
            Darwin) info="$(macos_port_info "$p" 2>/dev/null || true)" ;;
            *)      info="" ;;
        esac
        vidpid="$(printf '%s' "$info" | cut -f1)"
        if port_vid_pid_match "$vidpid"; then
            matched="$p"
            count=$((count + 1))
        fi
    done < <(candidate_ports | sort)

    if [ "$count" -eq 1 ]; then echo "$matched"; fi
}

ask_port() {
    # Sets ARG_PORT to a port typed by the user, or stops.
    warn "Not sure which port is your OTGW: no known USB-serial adapter"
    warn "(CP210x, CH340, FTDI) found, or more than one."
    echo "Serial ports on this computer:"
    list_serial_ports
    if [ ! -t 0 ]; then
        err "stdin is not a terminal. Pass the port of your OTGW with --port."
        exit "$EXIT_GENERIC"
    fi
    printf "Enter the port of the OTGW, or press Enter to cancel: "
    read -r ARG_PORT || ARG_PORT=""
    if [ ! -c "$ARG_PORT" ]; then
        err "No valid serial port given. Nothing was flashed."
        exit "$EXIT_GENERIC"
    fi
}

# ---- Confirmation prompt ----------------------------------------------------
confirm_or_exit() {
    [ "$ARG_YES" = "1" ] && return 0
    if [ ! -t 0 ]; then
        err "stdin is not a terminal and --yes was not passed. Aborting."
        exit "$EXIT_GENERIC"
    fi
    local ans=""
    printf "Continue? [y/N] (auto-cancel in 30s): "
    if ! read -t 30 -r ans 2>/dev/null; then
        echo ""
        err "Timed out waiting for confirmation. Aborting."
        exit "$EXIT_GENERIC"
    fi
    case "$ans" in
        y|Y|yes|YES) return 0 ;;
        *) info "Aborted by user."; exit "$EXIT_OK" ;;
    esac
}

# =============================================================================
# Main flow
# =============================================================================

# --list-ports short-circuits before any download/escalation
if [ "$ARG_LIST_PORTS" = "1" ]; then
    echo "Detected serial ports:"
    list_serial_ports
    exit "$EXIT_OK"
fi

maybe_sudo_relaunch

echo
echo "============================================================"
echo " OTGW Flash Tool  ($(uname -s))"
echo " Target: Nodoshop OTGW WiFi module (ESP8266)"
echo " esptool: ${ESPTOOL_VERSION}"
echo "============================================================"
echo

ensure_esptool

# ---- Locate firmware and filesystem binaries (auto-download if missing) -----
FW_FILE=""
FS_FILE=""

for dir in "$SCRIPT_DIR" "$SCRIPT_DIR/build"; do
    [ -d "$dir" ] || continue
    [ -n "$FW_FILE" ] || FW_FILE="$(find_highest_version "$dir" ".ino.bin")"
    [ -n "$FS_FILE" ] || FS_FILE="$(find_highest_version "$dir" ".littlefs.bin")"
done

VERIFIED_FROM_RELEASE=0
if [ -z "$FW_FILE" ] || [ -z "$FS_FILE" ]; then
    info "Release binaries not found locally — attempting auto-download."
    if ! download_release_binaries; then
        err "Auto-download failed. Download the two .bin files of the newest v1"
        err "release from ${GITHUB_RELEASES}"
        err "and place them in the same directory as this script. Do not use a"
        err "v2 release: that is for another board."
        exit "$EXIT_GENERIC"
    fi
    VERIFIED_FROM_RELEASE=1
fi

# Verify SHA256 for auto-downloaded files
if [ "$VERIFIED_FROM_RELEASE" = "1" ]; then
    SUMS_FILE="${SCRIPT_DIR}/SHA256SUMS"
    info "Verifying release binaries against SHA256SUMS..."
    verify_against_sums "${FW_FILE}.part" "$SUMS_FILE" || exit "$EXIT_SHA_MISMATCH"
    verify_against_sums "${FS_FILE}.part" "$SUMS_FILE" || exit "$EXIT_SHA_MISMATCH"
    mv -f "${FW_FILE}.part" "$FW_FILE"
    mv -f "${FS_FILE}.part" "$FS_FILE"
else
    info "Using local binaries — SHA256 verification skipped."
fi

FW_VER="$(extract_firmware_version "$FW_FILE")"
ok "Firmware:   $(basename "$FW_FILE")"
ok "Filesystem: $(basename "$FS_FILE")"
ok "Version:    $FW_VER"
ok "Baud:       $ARG_BAUD"

# ---- Auto-detect serial port -----------------------------------------------
if [ -n "$ARG_PORT" ]; then
    ok "Port:       $ARG_PORT (specified)"
else
    ARG_PORT="$(detect_port)"
    if [ -n "$ARG_PORT" ]; then
        ok "Port:       $ARG_PORT (auto-detected)"
    else
        ask_port
        ok "Port:       $ARG_PORT (manual)"
    fi
fi

# ---- Summary ----------------------------------------------------------------
echo
echo "------------------------------------------------------------"
echo " Ready to flash:"
printf "   Firmware:   %s\n" "$(basename "$FW_FILE")"
printf "   Filesystem: %s\n" "$(basename "$FS_FILE")"
echo "   Version:    $FW_VER"
echo "   Port:       $ARG_PORT"
echo "   Baud:       $ARG_BAUD"
echo ""
echo "   WARNING: this erases the whole flash, including your"
echo "   settings and the WiFi login. Save your settings first."
echo "   Then it writes the firmware and the filesystem."
echo "------------------------------------------------------------"
echo

confirm_or_exit

# ---- Flash ------------------------------------------------------------------
step "Flashing firmware and filesystem..."

if ! "$ESPTOOL_BIN" --chip esp8266 --port "$ARG_PORT" --baud "$ARG_BAUD" \
    --before default_reset --after hard_reset \
    write_flash --flash_mode dio -z --erase-all \
    0x0       "$FW_FILE" \
    0x200000  "$FS_FILE"; then
    echo
    err "Flash failed."
    err "  Troubleshooting:"
    err "    - Try a different USB cable (data cable, not charge-only)"
    err "    - Install CP210x or CH340 USB-serial drivers if missing"
    err "    - Try a lower baud rate: --baud 115200"
    err "    - Specify the port explicitly: --port $ARG_PORT"
    err "    - Boya flash chip (vendor ID 0x68): requires --flash_mode dio (never qio)"
    exit "$EXIT_GENERIC"
fi

echo
echo "============================================================"
echo " Flash complete."
echo " Connect to WiFi AP 'OTGW-<MAC-address>' and browse to"
echo " http://192.168.4.1 to configure WiFi settings."
echo "============================================================"
