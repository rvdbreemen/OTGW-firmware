#!/usr/bin/env bash
# =============================================================================
#  flash_otgw.sh - Self-contained ESP flash tool for OTGW-firmware (Linux/macOS)
# -----------------------------------------------------------------------------
#  Distributed alongside merged binary releases. Downloads Espressif's
#  standalone esptool binary on first run (no Python required).
#
#  A run without a mode flag asks what you want (TASK-2968, TASK-3394): 1 update
#  and keep the settings (saved from the unit, put back), 2 firmware only, 3
#  firmware and web pages with a settings reset (type RESET), 4 factory reset
#  (type ERASE), Q quit. --yes skips the RESET and ERASE questions.
#
#  Usage:
#    ./flash_otgw.sh
#    ./flash_otgw.sh --port /dev/ttyACM0
#    ./flash_otgw.sh --bin <merged-full.bin>
#    ./flash_otgw.sh --board esp32       (Nodoshop OTGW, ESP32-S3)
#    ./flash_otgw.sh --baud N
#    ./flash_otgw.sh --help
# =============================================================================

set -e
set -u
set -o pipefail 2>/dev/null || true

# TASK-1388: compare settings.ini per key, not byte for byte. A newer firmware rewrites the file in its
# own format (new keys, defaults, number precision), so every saved key must come back with the same
# value (numbers as numbers); new keys are fine. Only key names are printed, never values.
# A retired key (a setting the firmware no longer has) may be missing after the restore.
RETIRED_KEYS="OTDchmode OTDflowtemp OTDflowmax OTDroomsetpoint OTDgradient OTDexponent OTDoffset OTDroomcomp OTDkp OTDki OTDkboost OTDhysteresisenable OTDhysteresis"
# With "count" as third argument it prints only how many saved keys differ (TASK-3789); exit 2 = a file cannot be read.
compare_settings() {
    awk -v A="$1" -v B="$2" -v MODE="${3:-}" -v RK="$RETIRED_KEYS" '
    function load(f, m,   line, k, v, n) {
        n = 0
        while ((getline line < f) > 0) {
            if (line !~ /^[ \t]*"[^"]+"[ \t]*:/) continue
            k = line; sub(/^[ \t]*"/, "", k); sub(/".*/, "", k)
            v = line; sub(/^[ \t]*"[^"]+"[ \t]*:[ \t]*/, "", v); sub(/[ \t]*,?[ \t\r]*$/, "", v)
            m[k] = v; n++
        }
        close(f)
        return n
    }
    function isnum(s) { return s ~ /^-?[0-9]+(\.[0-9]+)?([eE][-+]?[0-9]+)?$/ }
    BEGIN {
        if (load(A, a) == 0 || load(B, b) == 0) { if (MODE != "count") print "[ERROR] Cannot read the settings files."; exit 2 }
        bad = ""
        n = split(RK, rk, " "); for (i = 1; i <= n; i++) retired[rk[i]] = 1
        for (k in a) {
            if (!(k in b)) { if (k in retired) continue; bad = bad (bad != "" ? ", " : "") k " (missing)"; continue }
            # TASK-3771: a file from before SATpvsurplusmaxage: the firmware changes the old default of this key once
            if (k == "SATsensormaxage" && !("SATpvsurplusmaxage" in a) && a[k] == "21600" && b[k] == "300") continue
            # TASK-3984: a file from before SATcurvereset202: the firmware puts the heating curve slope back to its default 2.0 once
            if (k == "SATcoefficient" && !("SATcurvereset202" in a) && isnum(b[k]) && b[k] + 0 == 2) continue
            if (isnum(a[k]) && isnum(b[k])) {
                d = a[k] - b[k]; if (d < 0) d = -d
                t = a[k] < 0 ? -a[k] : a[k]; if (t < 1) t = 1
                if (d > 1e-6 * t) bad = bad (bad != "" ? ", " : "") k
            } else if (a[k] != b[k]) bad = bad (bad != "" ? ", " : "") k
        }
        if (MODE == "count") { print (bad == "" ? 0 : split(bad, bk, ", ")); exit 0 }
        if (bad != "") { print "[ERROR] Settings changed after the restore: " bad; exit 1 }
        print "[OK] Settings restored and verified (every saved key is back with the same value)"
        exit 0
    }'
}
if [ "${1:-}" = "--compare-settings" ]; then   # used by the tests
    compare_settings "${2:-}" "${3:-}"
    exit $?
fi

ORIGINAL_ARGS=("$@")
ESPTOOL_VERSION="v4.8.1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLS_DIR="${SCRIPT_DIR}/tools/esptool"
ESPTOOL_BIN="${TOOLS_DIR}/esptool"

# ---- Terminal colours ------------------------------------------------------
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
    C_GREEN=$'\033[0;32m'
    C_RED=$'\033[0;31m'
    C_YELLOW=$'\033[0;33m'
    C_CYAN=$'\033[0;36m'
    C_BOLD=$'\033[1m'
    C_RESET=$'\033[0m'
else
    C_GREEN=""; C_RED=""; C_YELLOW=""; C_CYAN=""; C_BOLD=""; C_RESET=""
fi

ok()    { printf "%s[OK]%s    %s\n" "$C_GREEN"  "$C_RESET" "$*"; }
info()  { printf "%s[INFO]%s  %s\n" "$C_CYAN"   "$C_RESET" "$*"; }
warn()  { printf "%s[WARN]%s  %s\n" "$C_YELLOW" "$C_RESET" "$*"; }
err()   { printf "%s[ERROR]%s %s\n" "$C_RED"    "$C_RESET" "$*" >&2; }
step()  { printf "\n%s[STEP]%s  %s\n" "$C_BOLD$C_CYAN" "$C_RESET" "$*"; }
# TASK-2967: the usual causes when esptool cannot reach or write the board. flash_otgw.bat prints the same four steps.
flash_checklist() {
    {
        echo "        What to try, in this order:"
        echo "        1. Close other programs that use the serial port (OTmonitor, Arduino, a serial monitor)."
        echo "        2. Use a USB data cable, not a charge-only cable."
        echo "        3. More than one board connected? Add --port /dev/ttyACM0 (macOS: /dev/cu.usbmodem-XXXX)."
        echo "        4. Still failing? Add --baud 115200."
    } >&2
}

# ---- Defaults --------------------------------------------------------------
ARG_PORT=""
ARG_BIN=""
ARG_BOARD=""
ARG_BAUD=""
ARG_MIGRATE=0
ARG_HOST=""
ARG_PASSWORD=""
ARG_NOBACKUP=0
ARG_SETTINGS_FROM="" # saved | unit: which settings to keep when an earlier update of this unit did not finish (TASK-3789)
ARG_UPDATE=0
ARG_NOFS=0         # menu option 2: update the firmware only, never the filesystem image
ARG_CONFIRM_RESET=0 # menu option 3: ask for the word RESET before the filesystem image resets the settings
ARG_APP=""
ARG_FS=""
ARG_YES=0          # --yes / -y: skip the RESET question (menu option 3) and the ERASE question (factory mode)
ARG_MODE_SET=0     # 1 when a mode flag was given (--update --factory --migrate --bin --app --fs): no menu
# Migration images: slice 1 at 0x0, slice 2 right after NVS (0x9000 + 0x5000).
MIGRATE_REST_OFFSET="0xE000"
# TASK-2028: --update offsets, as flash_otgw.bat (partitions_otgw_esp32.csv, ADR-191: safeboot layout).
APP_OFFSET="0x100000"
FS_OFFSET="0x350000"
# The table these images are built for, told by the size of app0 in partitions_otgw_esp32.csv (not by the name
# "safeboot": two tables share the names, and a write at the other table's offsets lands inside its filesystem).
TOOL_APP0_SIZE="0x250000"

# Layout name for an app0 size read from a partition table (empty size = no app0 entry found).
layout_name_for_size() {
    case "$1" in
        0x230000) echo "safeboot" ;;    # ADR-191: app0 2240K, LittleFS 768K right after app0
        0x240000) echo "safeboot2" ;;   # ADR-298: app0 2304K, LittleFS 704K at 0x340000
        0x250000) echo "safeboot3" ;;   # app0 2368K, LittleFS 640K at 0x350000
        "")       echo "legacy" ;;
        *)        echo "unknown(app0=$1)" ;;
    esac
}

# Size of the app0 entry in a partition table dump: 32-byte entries, label at +12, size (LE) at +8.
partition_app0_size() {
    local off b0 b1 b2 b3
    off="$(LC_ALL=C grep -boa 'app0' "$1" | head -n1 | cut -d: -f1)"
    [ -n "$off" ] && [ "$off" -ge 4 ] || return 0
    read -r b0 b1 b2 b3 < <(od -An -tu1 -j $((off - 4)) -N4 "$1")
    printf '0x%X' $(( b0 + b1 * 256 + b2 * 65536 + b3 * 16777216 ))
}

# ---- Help ------------------------------------------------------------------
show_help() {
    cat <<EOF
flash_otgw.sh - Self-contained ESP flash tool for OTGW-firmware

Usage:
  ./flash_otgw.sh [options]

Default:
  Shows a menu. Enter chooses 1: update and keep the settings and the WiFi
  login.

Targeting:
  --port <dev>         Serial port (e.g. /dev/cu.usbmodem-XXXX). The script
                       falls back to the USB VID/PID filter (303A:1001, or
                       303A:4001 on a fresh board with factory firmware) when
                       no --port is given.
  --bin <file>         Factory reset with this merged-full image.
  --board esp32        Force board type (Nodoshop OTGW, ESP32-S3).
  --baud N             Override baud rate (default: 921600).

One-time layout migration (ADR-191, TASK-1223.8):
  --migrate            Move a unit to the new partition layout. Saves
                       settings.ini over HTTP, writes the *-migrate-0x0.bin and
                       *-migrate-rest.bin images around NVS (WiFi kept), waits
                       for the unit, restores settings.ini and checks it.
  --host <ip|name>     The unit's address (needed unless --no-backup).
  --password <pw>      Admin password, when the unit has one set.
  --no-backup          Migrate or update without saving settings (they return to defaults).
  --settings-from saved|unit
                       Only after an update that did not finish: keep the saved
                       settings from before that update, or the settings on the
                       unit now. Without it the tool asks.
  --bin <x-migrate-0x0.bin>  With --migrate: pick the board's migration image
                       when several are present (they are board-specific).

Update without erase (keeps the WiFi credentials, TASK-2028):
  --update             Write the firmware (app) and/or the filesystem (LittleFS)
                       at app0 ${APP_OFFSET} / spiffs ${FS_OFFSET}, no erase. A
                       filesystem image resets settings.ini; an app-only update
                       keeps it. Bare --update picks both release images.
                       With --host <ip|name> (TASK-3394) the settings are saved
                       from the unit first and put back after the write.
  --app <fw.bin>       With --update: this firmware image only.
  --fs <littlefs.bin>  With --update: this filesystem image only.
                       --update first reads the unit's partition table and
                       refuses when the unit still needs --migrate.

Factory reset (erases everything, WiFi login and settings too):
  --factory            Erase the flash, then write firmware and filesystem from
                       the merged-full image. Asks you to type ERASE.

Questions (TASK-2968):
  No mode flag         Shows a menu: 1 update and keep my settings (asks for
                       the unit's IP address), 2 firmware only (web pages stay
                       old), 3 firmware and web pages (resets settings, type
                       RESET), 4 factory reset (type ERASE), Q quit. Enter = 1.
                       Without a terminal it flashes nothing.
  --yes, -y            Skips the RESET question (menu option 3) and the ERASE
                       question of factory mode.

Other:
  --help, -h           Show this help.

The script downloads esptool ${ESPTOOL_VERSION} to ./tools/esptool/ on first run.
No Python required. On Linux it auto-escalates with sudo if the user is not
in the dialout group and the serial device is not writable.
EOF
}

# ---- Parse arguments -------------------------------------------------------
while [ $# -gt 0 ]; do
    case "$1" in
        --port)     ARG_PORT="$2";  shift 2 ;;
        --bin)      ARG_BIN="$2"; ARG_MODE_SET=1; shift 2 ;;
        --board)    ARG_BOARD="$2"; shift 2 ;;
        --baud)     ARG_BAUD="$2";  shift 2 ;;
        --migrate)  ARG_MIGRATE=1; ARG_MODE_SET=1; shift ;;
        --host)     ARG_HOST="$2";  shift 2 ;;
        --password) ARG_PASSWORD="$2"; shift 2 ;;
        --no-backup) ARG_NOBACKUP=1; shift ;;
        --settings-from)
            case "${2:-}" in
                saved|unit) ARG_SETTINGS_FROM="$2"; shift 2 ;;
                *) err "--settings-from needs saved or unit. Nothing was written."; exit 2 ;;
            esac ;;
        --update)   ARG_UPDATE=1; ARG_MODE_SET=1; shift ;;
        --factory)  ARG_UPDATE=0; ARG_MODE_SET=1; shift ;;
        --yes|-y)   ARG_YES=1;      shift ;;
        --app)      ARG_APP="$2"; ARG_MODE_SET=1; ARG_UPDATE=1; shift 2 ;;   # --app/--fs imply --update
        --fs)       ARG_FS="$2"; ARG_MODE_SET=1; ARG_UPDATE=1; shift 2 ;;
        --help|-h)  show_help; exit 0 ;;
        *) err "Unknown argument: $1"; echo "Run './flash_otgw.sh --help' for usage."; exit 2 ;;
    esac
done

# ---- Linux: auto-escalate to sudo if dialout permission is missing --------
# Mirrors Nodo-shop's tested approach: if the typical serial device exists,
# is not writable, and the user is not root and not in the dialout group,
# re-exec under sudo. Avoids cryptic "Permission denied: /dev/ttyUSB0" errors.
maybe_sudo_relaunch() {
    [ "$(uname -s)" = "Linux" ] || return 0
    [ "${EUID:-$(id -u)}" -ne 0 ] || return 0

    local need_sudo=0
    for d in /dev/ttyUSB0 /dev/ttyACM0 /dev/ttyUSB1 /dev/ttyACM1; do
        [ -e "$d" ] || continue
        if [ ! -w "$d" ]; then
            need_sudo=1
        fi
    done

    [ "$need_sudo" = "1" ] || return 0

    if id -nG "$USER" 2>/dev/null | grep -qw "dialout"; then
        # User is in dialout but device still not writable: a logout/login is
        # likely required. Don't sudo-spam in that case.
        warn "User $USER is in 'dialout' group but cannot write to the serial"
        warn "        device. Try logging out and back in to refresh group membership."
        return 0
    fi

    info "Serial device not writable and user not in 'dialout'. Re-running with sudo..."
    exec sudo -E bash "$0" "${ORIGINAL_ARGS[@]}"
}
maybe_sudo_relaunch

# ---- Questions (TASK-2968) --------------------------------------------------
# Answers are read from the terminal, like the firmware picker: ask_line VAR returns 0 with the line, 1 when the input
# ended without an answer (EOF), 3 when there is no terminal at all. A missing answer never means yes.
FLASH_TTY="${OTGW_FLASH_TTY:-/dev/tty}"
ask_line() {
    local __v="$1" __l=""
    if [ -z "${FLASH_TTY_OPEN:-}" ]; then      # opened once: the next question continues where the last answer ended
        { : < "$FLASH_TTY"; } 2>/dev/null || return 3
        exec 3< "$FLASH_TTY"
        FLASH_TTY_OPEN=1
    fi
    if IFS= read -r __l <&3; then printf -v "$__v" '%s' "$__l"; return 0; fi
    printf -v "$__v" '%s' "$__l"
    return 1
}

# A run without a mode flag asks what to do. Enter = 1, the choice that keeps the settings (TASK-3394).
choose_mode() {
    local c="" rc=0 tries=0 a=""
    echo
    echo " OTGW Flash Tool"
    echo " What do you want to do?"
    echo
    echo "   1) Update and keep my settings   (recommended)"
    echo "      Saves your settings from the unit first and puts them back. Needs"
    echo "      the unit's IP address; the unit must be on your network now."
    echo "   2) Update the firmware only"
    echo "      Your settings stay. The web pages stay old: the web UI shows a"
    echo "      'web files do not match' banner until you repair them there."
    echo "   3) Update the firmware and the web pages, reset my settings"
    echo "      The settings (hostname too) go back to the defaults. WiFi login stays."
    echo "   4) Factory reset: erase everything and install from scratch"
    echo "   Q) Quit"
    echo
    while :; do
        printf ' Choose 1-4 or Q [1]: '
        ask_line c && rc=0 || rc=$?
        if [ "$rc" = "3" ]; then echo; err "No terminal to ask on. Nothing was flashed. Use --update, --migrate or --factory --yes."; exit 2; fi
        if [ "$rc" = "1" ]; then echo; err "No answer received (input closed). Nothing was flashed."; exit 2; fi
        case "$c" in
            ''|1)
                printf ' Address of the unit (IP address, as your router lists it): '
                ask_line a && rc=0 || rc=$?
                if [ "$rc" != "0" ] || [ -z "$a" ]; then
                    echo
                    err "No address given. Nothing was written."
                    echo "        Choose 2 to update the firmware only (settings stay, web pages stay old)," >&2
                    echo "        or 3 to update the firmware and the web pages (settings are reset)." >&2
                    exit 2
                fi
                ARG_HOST="$a"; ARG_UPDATE=1; return 0 ;;
            2)    ARG_UPDATE=1; ARG_NOFS=1; return 0 ;;
            3)    ARG_UPDATE=1; ARG_CONFIRM_RESET=1; return 0 ;;
            4)    ARG_UPDATE=0; return 0 ;;
            q|Q)  echo " Quit. Nothing was flashed."; exit 0 ;;
        esac
        tries=$((tries + 1))
        if [ "$tries" -ge 2 ]; then err "Invalid choice. Nothing was flashed."; exit 2; fi
        echo " Please type 1, 2, 3, 4 or Q."
    done
}

# Menu option 3 and the update with a filesystem image reset settings.ini: the word RESET must be typed (case-sensitive), unless --yes.
confirm_reset() {
    [ "$ARG_YES" = "1" ] && return 0
    local a="" rc=0
    echo " This writes the web pages image to the connected unit."
    echo " Its settings (hostname too) go back to the defaults. The WiFi login stays."
    echo " To keep them, stop here and choose 1 (it needs the unit's IP address)."
    echo
    printf ' Type RESET to continue, or press Enter to stop: '
    ask_line a && rc=0 || rc=$?
    if [ "$rc" = "3" ]; then echo; err "No terminal and no --yes: refusing to reset the settings. Add --yes to confirm."; exit 2; fi
    if [ "$a" != "RESET" ]; then echo; echo " Cancelled: nothing was flashed."; exit 1; fi
}

# Factory mode erases the whole flash: the word ERASE must be typed (case-sensitive), unless --yes.
confirm_erase() {
    [ "$ARG_YES" = "1" ] && return 0
    local a="" rc=0
    echo " This erases the WHOLE flash of the connected unit."
    echo " Its WiFi login and all its settings will be gone."
    echo " Settings can only be kept by saving http://<device>/settings.ini first."
    echo
    printf ' Type ERASE to continue, or press Enter to stop: '
    ask_line a && rc=0 || rc=$?
    if [ "$rc" = "3" ]; then echo; err "No terminal and no --yes: refusing to erase. Add --yes to confirm a factory flash."; exit 2; fi
    if [ "$a" != "ERASE" ]; then echo; echo " Cancelled: nothing was flashed."; exit 1; fi
}

if [ "$ARG_MODE_SET" = "0" ]; then choose_mode; fi

echo
echo "============================================================"
echo " OTGW Flash Tool ($(uname -s))"
echo " esptool standalone version: ${ESPTOOL_VERSION}"
if [ "$ARG_MIGRATE" = "1" ]; then echo " Mode: one-time layout migration (WiFi kept)"
elif [ "$ARG_UPDATE" = "1" ]; then echo " Mode: update (no erase, WiFi credentials kept)"
else echo " Mode: factory reset (erase flash + WiFi credentials)"; fi
echo "============================================================"
echo

# ---- Step 1: detect host platform and pick esptool asset -------------------
detect_platform() {
    local kernel arch
    kernel="$(uname -s)"
    arch="$(uname -m)"
    case "$kernel" in
        Linux)
            case "$arch" in
                x86_64|amd64)        echo "linux-amd64" ;;
                aarch64|arm64)       echo "linux-arm64" ;;
                armv7l|armv7|armhf)  echo "linux-arm32" ;;
                *) err "Unsupported Linux arch: $arch"; return 1 ;;
            esac
            ;;
        Darwin)
            # Espressif ships one universal macOS asset (esptool-vX.Y.Z-macos.zip)
            # that runs on both Apple Silicon (arm64) and Intel (x86_64).
            echo "macos"
            ;;
        MINGW*|MSYS*|CYGWIN*)
            err "Detected Windows shell ($kernel). Use flash_otgw.bat instead;"
            err "        run it from cmd.exe or PowerShell so port enumeration works."
            return 1
            ;;
        *) err "Unsupported OS: $kernel"; return 1 ;;
    esac
}

# TASK-2966: SHA-256 pins of the esptool v4.8.1 standalone archives. TRUST ON FIRST USE: Espressif publishes no checksum for this
# release (GitHub API digest null, no .sha256 asset), so these are the hashes of the assets as downloaded over HTTPS on 2026-12-04
# (sizes equal the GitHub API sizes). A pin catches a later swap or tampering of the asset, not a bad original. Change them together
# with ESPTOOL_VERSION (and flash_otgw.bat).
esptool_pinned_sha256() {
    case "$1" in
        linux-amd64) echo "84c18a8b46224f53ddf69775945600558eaceb35f61892bfeea65a248e6bd874" ;;
        linux-arm64) echo "dbbe06ccf2fa4b33e5e6f466db740235b08891d5b1d57ef1b0091915cec60562" ;;
        linux-arm32) echo "5ea486d974a7cbc0dfcc329ab8674e77b50d06412da1cea9fa1865f68adb18ee" ;;
        macos)       echo "d25735b1b8939003dae6d1f193668d6c9e565e0f581606f44d7396b0ca623906" ;;
        *) return 1 ;;
    esac
}

file_sha256() {
    if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
    elif command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | cut -d' ' -f1
    elif command -v openssl >/dev/null 2>&1; then openssl dgst -sha256 "$1" | sed 's/.*= *//'
    else return 1; fi
}

# verify_esptool_sha256 <zip> <expected>: a mismatch (or no hash tool) deletes the archive and returns 1.
verify_esptool_sha256() {
    local got
    if [ -z "${2:-}" ]; then err "No pinned SHA-256 for this esptool archive; it was deleted and nothing was installed."; rm -f "$1"; return 1; fi
    got="$(file_sha256 "$1")" || { err "No sha256sum, shasum or openssl found to check the esptool download; it was deleted."; rm -f "$1"; return 1; }
    if [ "$got" != "$2" ]; then
        err "SHA-256 mismatch for the esptool download; the file was deleted and nothing was installed."
        err "  expected: $2"
        err "  got:      $got"
        rm -f "$1"
        return 1
    fi
    ok "esptool download SHA-256 matches the pinned value"
}

# ---- Step 2: ensure esptool is present -------------------------------------
ensure_esptool() {
    if [ -x "$ESPTOOL_BIN" ]; then
        ok "esptool found: $ESPTOOL_BIN"
        return 0
    fi

    local platform_tag asset_name url zip_path
    platform_tag="$(detect_platform)" || exit 1
    asset_name="esptool-${ESPTOOL_VERSION}-${platform_tag}.zip"
    url="https://github.com/espressif/esptool/releases/download/${ESPTOOL_VERSION}/${asset_name}"
    zip_path="${TOOLS_DIR}/${asset_name}"

    info "esptool not found. Downloading from Espressif..."
    info "URL: $url"
    mkdir -p "$TOOLS_DIR"

    if command -v curl >/dev/null 2>&1; then
        curl -fSL --retry 2 -o "$zip_path" "$url" || { err "Download failed (curl)."; exit 1; }
    elif command -v wget >/dev/null 2>&1; then
        wget -q -O "$zip_path" "$url" || { err "Download failed (wget)."; exit 1; }
    else
        err "Neither curl nor wget is available. Install one and re-run."
        exit 1
    fi

    info "Checking the SHA-256 of the download..."
    verify_esptool_sha256 "$zip_path" "$(esptool_pinned_sha256 "$platform_tag")" || exit 1

    if ! command -v unzip >/dev/null 2>&1; then
        err "'unzip' is required to extract the esptool archive. Install it and re-run."
        exit 1
    fi

    info "Extracting esptool..."
    unzip -q -o "$zip_path" -d "$TOOLS_DIR"

    local found
    found="$(find "$TOOLS_DIR" -maxdepth 4 -type f -name esptool 2>/dev/null | head -n 1)" || true   # set -e: the message below must still appear
    if [ -z "$found" ]; then
        err "Extracted archive did not contain an esptool binary."
        exit 1
    fi

    cp "$found" "$ESPTOOL_BIN"
    chmod +x "$ESPTOOL_BIN"
    rm -f "$zip_path"
    ok "esptool installed: $ESPTOOL_BIN"
}

ensure_esptool

# TASK-3789: what to do after a write that failed. $1 = what the write does to the settings: saved (a copy is in $backup), kept
# (firmware only), reset (no copy) or factory. flash_otgw.bat has the same words; tests/test_flash_unfinished_update_3789.py.
write_failed() {
    echo >&2
    err "write_flash failed."
    if [ "$1" = "factory" ]; then err "The factory reset did not finish. The unit may not start now."
    else err "The write did not finish. The unit may not start now."; fi
    case "$1" in
        saved) cat >&2 <<EOF
        Your settings are saved on this computer:
          $backup
        To finish the update:
          1. Remove the USB cable and all other power for 10 seconds.
          2. Connect the unit again and run this tool again from this folder,
             with the same choices. It uses the saved settings above.
        Keep the folder until the update is done. It can contain passwords:
        do not share it.
EOF
            ;;
        kept) echo "        This update does not touch the settings on the unit." >&2 ;;
        reset) echo "        No copy of the settings was saved: this choice resets them." >&2 ;;
    esac
    if [ "$1" != "saved" ]; then
        echo "        Remove the USB cable and all other power for 10 seconds, connect the" >&2
        if [ "$1" = "factory" ]; then echo "        unit again and run the factory reset again." >&2
        else echo "        unit again and run this tool with the same choices." >&2; fi
    fi
    echo "        Fails again?" >&2
    flash_checklist
    exit "$2"
}

# Opens the board esptool picks (read_mac resets it). $1 = port arguments, $2 = baud. Sets usb_nports, usb_port, usb_mac and
# usb_out; exit 1 when esptool fails.
read_usb_board() {
    # shellcheck disable=SC2086
    usb_out="$("$ESPTOOL_BIN" --chip esp32s3 $1 --baud "$2" read_mac 2>&1)" || {
        printf '%s\n' "$usb_out" >&2
        err "esptool could not read the MAC of the USB board. Nothing was written."
        flash_checklist
        exit 1
    }
    usb_nports="$(printf '%s\n' "$usb_out" | sed -n 's/.*Found \([0-9][0-9]*\) serial port.*/\1/p' | head -n 1)"
    usb_port="$(printf '%s\n' "$usb_out" | sed -n 's/^Serial port \([^[:space:]:]*\).*/\1/p' | head -n 1)"
    usb_mac="$(printf '%s\n' "$usb_out" | sed -n 's/^MAC:[[:space:]]*\([0-9A-Fa-f:]*\).*/\1/p' | head -n 1 | tr 'a-f' 'A-F')"
}

# TASK-3708: factory mode names the board it will erase before the ERASE question, pins the write to that port, and stops when
# esptool sees more than one candidate port and no --port was given. --yes skips the question, never this check.
identify_erase_board() {
    step "Reading which board is about to be erased"
    read_usb_board "$PORT_ARGS" "$ARG_BAUD"
    if [ -z "$ARG_PORT" ] && [ "${usb_nports:-1}" -gt 1 ]; then
        err "esptool found $usb_nports candidate USB ports and --port was not given; it opened ${usb_port:-?} (MAC ${usb_mac:-?}). A factory reset erases a whole board. Nothing was written."
        echo "        Run again with --port <the port of the unit to erase>, or unplug the other board(s)." >&2
        exit 1
    fi
    if [ -z "$usb_mac" ] || [ -z "$usb_port" ]; then
        printf '%s\n' "$usb_out" >&2
        err "Could not read the port and MAC of the USB board from the esptool output. Nothing was written."
        exit 1
    fi
    ok "Board to erase: $usb_port, MAC $usb_mac"
    PORT_ARGS="--port $usb_port"
}

# TASK-3258: with --host the USB board must be the host unit. Incident 2026-12-04: two boards on USB, esptool took the
# first, the settings came from the other unit, and the write went to the wrong board. Reads the host MAC (device/info
# "macaddress") and the MAC of the board esptool opens (read_mac), and refuses before any write when the host MAC is unknown,
# esptool sees more than one candidate port and no --port was given, or the MACs differ. On a match port_args (the caller's
# local) is pinned to the verified port, so the write cannot go to another board. read_mac opens the port and resets the board.
host_mac() {     # the MAC address the unit at $ARG_HOST gives, empty when it gives none (never an error: set -e)
    curl -sf --max-time 5 ${auth[@]+"${auth[@]}"} "http://$ARG_HOST/api/v2/device/info" \
        | sed -n 's/.*"macaddress"[[:space:]]*:[[:space:]]*"\([0-9A-Fa-f:]*\)".*/\1/p' | head -n 1 | tr 'a-f' 'A-F' || true
}
# On a network cable the unit gives the MAC address derived from the chip MAC (bit 0x02 of the first byte set); esptool reads the chip MAC.
eth_mac() { printf '%02X:%s' "$((16#${1%%:*} | 2))" "${1#*:}"; }
verify_usb_unit_is_host() {
    local hostmac out nports usbmac port
    hostmac="$(host_mac)"
    if [ -z "$hostmac" ]; then
        err "Could not read \"macaddress\" from http://$ARG_HOST/api/v2/device/info, so the USB board cannot be checked against the unit. Nothing was written."
        exit 1
    fi
    step "Checking that the USB board is the unit at $ARG_HOST (MAC $hostmac)"
    read_usb_board "$port_args" "$baud"
    out="$usb_out"; nports="$usb_nports"; port="$usb_port"; usbmac="$usb_mac"
    if [ -z "$ARG_PORT" ] && [ "${nports:-1}" -gt 1 ]; then
        err "esptool found $nports candidate USB ports and --port was not given; it opened ${port:-?} (MAC ${usbmac:-?}), the unit at $ARG_HOST has MAC $hostmac. Nothing was written."
        echo "        Run again with --port <the port of that unit>. Find it by unplugging the other board(s)." >&2
        exit 1
    fi
    if [ -z "$usbmac" ] || [ -z "$port" ]; then
        printf '%s\n' "$out" >&2
        err "Could not read the port and MAC of the USB board from the esptool output. Nothing was written."
        exit 1
    fi
    if [ "$usbmac" != "$hostmac" ] && [ "$(eth_mac "$usbmac")" != "$hostmac" ]; then
        err "The USB board on $port has MAC $usbmac, but the unit at $ARG_HOST has MAC $hostmac: that is a different board. Nothing was written."
        echo "        Use --port <the port of the unit at $ARG_HOST>, or unplug the other board(s)." >&2
        exit 1
    fi
    ok "USB board on $port is the unit at $ARG_HOST (MAC $usbmac); the write is pinned to this port"
    port_args="--port $port"
    UNIT_MAC="$usbmac"
}

# TASK-2980: the files the firmware keeps across a filesystem OTA (OTGW-ModUpdateServer-esp32.h KEEP_LIST), saved and
# restored over HTTP by --migrate as well; tests/test_migrate_keep_list.py fails when this list and KEEP_LIST differ.
MIGRATE_KEEP_FILES=("/sat/sat_preset.json" "/sat_pid_state.json" "/sat_energy.json" "/sat_energy_estimate.json" "/sat/sat_hcr.json" "/sat_tune.json" "/sat_tune_steps.json" "/dallas_labels.ini" "/sat_markers.json" "/sat_pwm_state.json" "/reboot_count.txt" "/reboot_log.txt")

# Saves settings.ini and the KEEP_LIST files from the unit at $ARG_HOST into a new folder under backup/ (sets `backup`, uses the
# caller's `auth`). When settings.ini cannot be read, SAVE_ERR has the message and nothing is written.
settings_save() {
    local base n=1 code
    base="$SCRIPT_DIR/backup/${ARG_HOST//:/_}-$(date +%Y%m%d-%H%M%S)"   # no colon in the folder name (host:port, IPv6)
    backup="$base"
    while [ -e "$backup" ]; do n=$((n + 1)); backup="$base-$n"; done      # never write into an earlier copy
    mkdir -p "$backup"
    step "Saving settings from http://$ARG_HOST to $backup"
    code="$(curl -s --max-time 20 ${auth[@]+"${auth[@]}"} -o "$backup/settings.ini" -w '%{http_code}' "http://$ARG_HOST/settings.ini")" || code="${code:-000}-"
    case "$code" in 401|403) SAVE_DENIED=1 ;; esac
    case "$code" in
        2??) if [ ! -s "$backup/settings.ini" ]; then SAVE_ERR="settings.ini downloaded empty. Stopped, nothing written."
             # a unit without a readable filesystem answers every path with 200 and its HTML upload page (FSexplorer.ino handleFile)
             elif [ "$(head -c 1 "$backup/settings.ini")" != "{" ]; then SAVE_ERR="The unit gave no settings file. Stopped, nothing written."; fi ;;
        *)   SAVE_ERR="Could not download settings.ini. Stopped, nothing written." ;;
    esac
    if [ -n "$SAVE_ERR" ]; then rm -f "$backup/settings.ini"; rmdir "$backup" 2>/dev/null || true; return 0; fi
    ok "Saved settings.ini ($(wc -c < "$backup/settings.ini") bytes)"
    kept=0
    for kf in "${MIGRATE_KEEP_FILES[@]}"; do
        mkdir -p "$backup/keep$(dirname "$kf")"
        if curl -sf --max-time 20 ${auth[@]+"${auth[@]}"} -o "$backup/keep$kf" "http://$ARG_HOST$kf" && [ -s "$backup/keep$kf" ] \
           && [ "$(head -c 1 "$backup/keep$kf")" != "<" ]; then      # "<": the HTML upload page instead of a missing file
            kept=$((kept + 1))
        else
            rm -f "$backup/keep$kf"
        fi
    done
    ok "Saved $kept of ${#MIGRATE_KEEP_FILES[@]} runtime files (SAT state, labels, reboot log); a missing file is skipped"
}

# ---- TASK-3789: an update that did not finish ---------------------------------
# unfinished.txt lies in the folder with the saved settings from just before the write until the settings were read back. It has the MAC
# address of the unit, its address and the start time. The MAC decides: an IP address can belong to another unit by now.
SAVE_ERR=""
SAVE_DENIED=0       # 1 = the unit answers but wants its password: never go on with an older copy then
UNIT_MAC=""
marker_get() { sed -n "s/^$2=//p" "$1/unfinished.txt" 2>/dev/null | tr -d '\r' | head -n 1 || true; }

# Prints the folder of the oldest unfinished update of MAC $1 (empty $1: of any unit), nothing when there is none.
find_unfinished() {
    local d t best="" best_t=""
    for d in "$SCRIPT_DIR"/backup/*/; do
        d="${d%/}"
        if [ ! -f "$d/unfinished.txt" ] || [ ! -s "$d/settings.ini" ]; then continue; fi
        if [ -n "$1" ] && [ "$(marker_get "$d" mac)" != "$1" ]; then continue; fi
        t="$(marker_get "$d" started)"
        if [ -z "$best" ] || [[ "$t" < "$best_t" ]]; then best="$d"; best_t="$t"; fi
    done
    printf '%s' "$best"
}

# Just before the write. First the marker for the copy in use, then the older markers of this unit go: one marker per unit.
mark_unfinished() {
    local d t
    t="$(marker_get "$backup" started)"
    if ! printf '%s\n' "# The update of this unit did not finish. The flash tool uses this file to finish it." "mac=$UNIT_MAC" "host=$ARG_HOST" \
        "started=${t:-$(date '+%Y-%m-%d %H:%M:%S')}" > "$backup/unfinished.txt"; then
        err "Could not write $backup/unfinished.txt. Nothing was written to the unit."
        exit 1
    fi
    for d in "$SCRIPT_DIR"/backup/*/; do
        d="${d%/}"
        if [ "$d" != "$backup" ] && [ -f "$d/unfinished.txt" ] && [ "$(marker_get "$d" mac)" = "$UNIT_MAC" ]; then rm -f "$d/unfinished.txt"; fi
    done
}

# The settings are saved and the USB board is the unit. When an earlier update of this unit did not finish, the unit may run on
# defaults: ask which settings to keep. Changes `backup` to the earlier folder for "saved".
choose_settings() {
    local old when n c="" rc=0 tries=0
    old="$(find_unfinished "$UNIT_MAC")"
    if [ -z "$old" ]; then
        if [ "$ARG_SETTINGS_FROM" = "saved" ]; then
            err "--settings-from saved: there is no unfinished update of this unit. Nothing was written."
            exit 2
        fi
        return 0
    fi
    when="$(marker_get "$old" started)"; when="${when%:*}"
    if ! n="$(compare_settings "$old/settings.ini" "$backup/settings.ini" count)"; then
        err "Could not compare the settings on the unit with $old/settings.ini. Nothing was written."
        exit 1
    fi
    if [ "$n" = "0" ]; then
        ok "The settings on the unit match the copy from the earlier update."
        for kf in "${MIGRATE_KEEP_FILES[@]}"; do     # put back by hand: the runtime files (labels, SAT state) are only in that copy
            if [ -s "$old/keep$kf" ] && [ ! -f "$backup/keep$kf" ]; then mkdir -p "$backup/keep$(dirname "$kf")"; cp "$old/keep$kf" "$backup/keep$kf"; fi
        done
        if [ -s "$old/keep/dallas_labels.ini" ] && ! cmp -s "$old/keep/dallas_labels.ini" "$backup/keep/dallas_labels.ini"; then
            info "The sensor names on the unit differ from that copy. The names on the unit are kept."
            echo "        The earlier names are in: $old/keep/dallas_labels.ini"
        fi
        return 0
    fi
    if [ -z "$ARG_SETTINGS_FROM" ]; then
        info "An earlier update of this unit did not finish ($when)."
        echo "        The settings from before that update are still saved:"
        echo "          $old"
        echo "        $n of them differ from the settings on the unit now."
        echo "        Settings you changed after $when are only on the unit."
        echo
        echo " Which settings do you want to keep?"
        echo "   1) The saved settings from before that update   (recommended)"
        echo "   2) The settings that are on the unit now"
        echo "   Q) Quit"
        while [ -z "$ARG_SETTINGS_FROM" ]; do
            printf ' Choose 1, 2 or Q [1]: '
            ask_line c && rc=0 || rc=$?
            if [ "$rc" = "3" ]; then
                echo
                err "An earlier update of this unit did not finish ($when), and there is"
                echo "        no terminal to ask which settings to keep. Nothing was written." >&2
                echo "        Add --settings-from saved   the settings from before that update" >&2
                echo "        or  --settings-from unit    the settings on the unit now" >&2
                exit 2
            fi
            if [ "$rc" = "1" ]; then echo; err "No answer received (input closed). Nothing was written."; exit 2; fi
            case "$c" in
                ''|1) ARG_SETTINGS_FROM="saved" ;;
                2)    ARG_SETTINGS_FROM="unit" ;;
                q|Q)  echo " Quit. Nothing was written."; exit 0 ;;
                *)    tries=$((tries + 1))
                      if [ "$tries" -ge 2 ]; then err "Invalid choice. Nothing was written."; exit 2; fi
                      echo " Please type 1, 2 or Q." ;;
            esac
        done
    fi
    if [ "$ARG_SETTINGS_FROM" = "saved" ]; then
        backup="$old"
        info "Using the saved settings from before the earlier update: $backup"
    else
        info "Using the settings that are on the unit now: $backup"
    fi
}

# The settings could not be read from the unit (SAVE_ERR). Goes on only when the USB board is the unit of an unfinished update. Sets
# RESUMED=1 when `backup` is that copy; returns without it when the unit answers after all.
resume_unfinished() {
    local old when i body c="" rc=0 given="$ARG_HOST"
    if [ "$SAVE_DENIED" = "1" ] || [ "$ARG_SETTINGS_FROM" = "unit" ] || [ -z "$(find_unfinished "")" ]; then err "$SAVE_ERR"; exit 1; fi
    warn "The settings could not be read from the unit at $given."
    step "Checking whether the USB board is the unit of an update that did not finish"
    read_usb_board "$port_args" "$baud"
    if [ -z "$ARG_PORT" ] && [ "${usb_nports:-1}" -gt 1 ]; then
        err "esptool found $usb_nports candidate USB ports and --port was not given. Nothing was written."
        echo "        Run again with --port <the port of that unit>. Find it by unplugging the other board(s)." >&2
        exit 1
    fi
    if [ -z "$usb_mac" ] || [ -z "$usb_port" ]; then
        printf '%s\n' "$usb_out" >&2
        err "Could not read the port and MAC of the USB board from the esptool output. Nothing was written."
        exit 1
    fi
    old="$(find_unfinished "$usb_mac")"
    if [ -z "$old" ]; then
        err "$SAVE_ERR"
        echo "        The USB board on $usb_port (MAC $usb_mac) has no update that did not finish." >&2
        exit 1
    fi
    # The unit may only be restarting (a stopped run ends with a reset). Then its own settings can still be read, and the user must choose.
    info "The unit restarts now. Waiting up to 90 seconds for its settings..."
    for i in $(seq 1 15); do
        body="$(curl -s --max-time 3 ${auth[@]+"${auth[@]}"} -w '\n%{http_code}' "http://$ARG_HOST/settings.ini")" || body=""
        case "$body" in
            *$'\n'401|*$'\n'403) err "$SAVE_ERR"; exit 1 ;;
            "{"*$'\n'2??) return 0 ;;
            *$'\n'2??) break ;;     # it runs, but it has no settings file
        esac
        sleep "${OTGW_RESTORE_POLL_STEP:-3}"
    done
    when="$(marker_get "$old" started)"; when="${when%:*}"
    ok "The USB board is the unit of the update that did not finish ($when)."
    if [ "$ARG_SETTINGS_FROM" != "saved" ]; then
        echo "        The settings on the unit cannot be read now, so they cannot be saved first."
        echo "        Settings you changed after $when will be lost."
        printf ' Put back the settings saved then? Type Y to go on: '
        ask_line c && rc=0 || rc=$?
        case "$c" in
            y|Y) ;;
            *) echo
               if [ "$rc" = "0" ]; then echo " Stopped. Nothing was written."
               else err "No answer received. Nothing was written."; fi
               echo "        The saved settings are in:"
               echo "          $old"
               echo "        To put them back later, connect the unit with USB and run:"
               if [ "$ARG_MIGRATE" = "1" ]; then i="--migrate"; else i="--update"; fi
               echo "          ./flash_otgw.sh $i --host <address of your unit>"
               echo "        Add the other options you used now, for example --port."
               if [ "$rc" = "0" ]; then exit 0; fi
               echo "        No keyboard? Also add --settings-from saved."
               exit 2 ;;
        esac
    fi
    info "Using the settings saved then: $old"
    backup="$old"; UNIT_MAC="$usb_mac"; port_args="--port $usb_port"; RESUMED=1
    # A name stops working when the filesystem is written: then the address of the first run. A typed IP address may be the newer one.
    case "$ARG_HOST" in *[!0-9.:]*) ARG_HOST="$(marker_get "$old" host)" ;; esac
}

# The hostname goes back to the default when the filesystem is written, so a restore must not depend on a name: when --host is not an
# IP address (digits, dots, an optional :port), read the unit's "ipaddress" from device/info and use that for the rest of the run.
use_unit_ip() {
    case "$ARG_HOST" in *[!0-9.:]*) ;; *) return 0 ;; esac
    local port="" ip body
    case "$ARG_HOST" in *:[0-9]*) port=":${ARG_HOST##*:}" ;; esac
    body="$(curl -s --max-time 5 ${auth[@]+"${auth[@]}"} -w '\nhttp=%{http_code}' "http://$ARG_HOST/api/v2/device/info")" || true
    case "$body" in *http=401|*http=403) SAVE_DENIED=1 ;; esac
    ip="$(printf '%s\n' "$body" | sed -n 's/.*"ipaddress"[[:space:]]*:[[:space:]]*"\([0-9.]*\)".*/\1/p' | head -n 1)"
    if [ -z "$ip" ]; then
        SAVE_ERR="Could not read the IP address of the unit from http://$ARG_HOST/api/v2/device/info. Its name stops working during the update. Nothing was written.
        Give the IP address instead."
        return 0
    fi
    info "Using $ip$port instead of $ARG_HOST: the hostname resets during the update"
    ARG_HOST="$ip$port"
}

read_unit_settings() {
    SAVE_ERR=""; SAVE_DENIED=0
    use_unit_ip
    if [ -z "$SAVE_ERR" ]; then settings_save; fi
}

# Before a write that replaces the filesystem: afterwards `backup` is the folder with the settings to put back, the USB board is the
# unit and port_args is pinned to it. A host name is replaced by the IP address first: the name resets with the filesystem.
settings_to_keep() {
    RESUMED=0
    read_unit_settings
    if [ -n "$SAVE_ERR" ]; then
        resume_unfinished
        if [ "$RESUMED" = "1" ]; then return 0; fi
        read_unit_settings
        if [ -n "$SAVE_ERR" ]; then err "$SAVE_ERR"; exit 1; fi
    fi
    verify_usb_unit_is_host
    choose_settings
}

# TASK-4015: a fixed IP address is one of the settings. After the write the unit runs on defaults, so on an address from the router
# (DHCP); after the restore it is on the fixed address again. MOVED_HOSTS has the other addresses to look at while waiting: the fixed
# ones from the saved settings and the default name. Empty without a fixed address: then the unit stays where it was.
MOVED_HOSTS=""
FIXED_IPS=""
find_moved_hosts() {
    local ip port="" list
    MOVED_HOSTS=""; FIXED_IPS=""
    saved_value() { sed -n "s/^[[:space:]]*\"$1\"[[:space:]]*:[[:space:]]*\"\{0,1\}\([^\",]*\).*/\1/p" "$backup/settings.ini" | tr -d ' \r' | head -n 1 || true; }
    list="$(saved_value WifiStaticIP)"
    if [ "$(saved_value ETHstaticip)" = "true" ]; then list="$list $(saved_value ETHipaddress)"; fi
    case "$ARG_HOST" in *:[0-9]*) port=":${ARG_HOST##*:}" ;; esac
    for ip in $list; do
        case "$ip" in 0.0.0.0|*[!0-9.]*) ;; *) MOVED_HOSTS="$MOVED_HOSTS $ip$port"; FIXED_IPS="$FIXED_IPS $ip" ;; esac
    done
    if [ -n "$MOVED_HOSTS" ]; then MOVED_HOSTS="$MOVED_HOSTS ${OTGW_DEFAULT_NAME:-otgw2.local}$port"; fi
}
is_our_mac() { [ -n "$1" ] && { [ "$1" = "$UNIT_MAC" ] || [ "$1" = "$(eth_mac "$UNIT_MAC")" ]; }; }
# 0 = the unit answers at one of MOVED_HOSTS, and ARG_HOST is that address now. Only the MAC address decides which unit it is.
unit_moved() {
    local h
    for h in $MOVED_HOSTS; do
        if [ "$h" = "$ARG_HOST" ]; then continue; fi
        if is_our_mac "$(ARG_HOST="$h"; host_mac)"; then
            ok "The unit is now at http://$h/"
            ARG_HOST="$h"
            use_unit_ip; SAVE_ERR=""      # the default name stops working too, when the settings are back
            return 0
        fi
    done
    return 1
}
# The unit was not found. 0 = the user gave another address. 1 = nobody answers, or no address. At most three questions per run.
ASKED_HOST=0
SETTINGS_SENT=0      # 1 = the saved settings are on the unit, so it goes back to its fixed address
ask_moved_host() {
    local a="" rc=0
    if [ -z "$MOVED_HOSTS" ] || [ "$ASKED_HOST" -ge 3 ]; then return 1; fi
    warn "The unit does not answer at http://$ARG_HOST/."
    if [ "$SETTINGS_SENT" = "1" ]; then
        echo "        Your settings are on the unit, so it should be at its fixed address:$FIXED_IPS"
        echo "        Check that address in your browser, or look up the unit in your router."
    else
        echo "        It has a fixed IP address in its own settings. Until those are back, your router"
        echo "        gives it another address. Look that up in your router."
    fi
    while [ "$ASKED_HOST" -lt 3 ]; do
        ASKED_HOST=$((ASKED_HOST + 1))
        printf ' Address of the unit now, for example 192.168.1.50 (Enter = stop): '
        ask_line a && rc=0 || rc=$?
        a="${a#http://}"; a="${a#https://}"; a="${a%%/*}"
        if [ "$rc" != "0" ] || [ -z "$a" ]; then echo; return 1; fi
        case "$a" in *[!A-Za-z0-9.:-]*) echo " That is not an address." ;; *) ARG_HOST="$a"; return 0 ;; esac
    done
    return 1
}

# Puts the saved settings back after the filesystem write: waits for a SETTLED unit, retries the upload, reads settings.ini back
# before the reboot and after it. Stops with exit 1 and the hand command when the restore does not hold. Uses the caller's
# `auth` and `backup`.
POWER_CUT=0
power_cut_text() {   # TASK-3709
    echo " This board applies them after a power cut: unplug the USB cable, remove the power for 10 seconds"
    echo " and switch it on again. Update this board over USB, not over WiFi."
}
settings_restore() {
    # TASK-3219: the restore waits for a SETTLED unit (three device/info polls, same bootcount: the first boot of a
    # fresh filesystem can reset again after the first answer), retries the upload with backoff, reads settings.ini back
    # BEFORE the reboot, and makes a restore that does not hold after the reboot loud instead of silent.
    RESTORE_POLL_GAP="${OTGW_RESTORE_POLL_GAP:-5}"      # seconds between the three readiness polls
    RESTORE_BACKOFF="${OTGW_RESTORE_BACKOFF:-3 6 10 15}" # waits between upload attempts (one more attempt than words)
    RESTORE_DOWN_WAIT="${OTGW_RESTORE_DOWN_WAIT:-30}"   # seconds to wait for the unit to go down after /ReBoot
    RESTORE_POLL_STEP="${OTGW_RESTORE_POLL_STEP:-3}"    # seconds between polls while waiting for the unit
    hand_hint() {
        echo "        By hand:  curl -F \"upload=@$backup/settings.ini;filename=settings.ini\" \"http://$ARG_HOST/upload?path=/\"" >&2
        echo "        then open http://$ARG_HOST/ReBoot and compare http://$ARG_HOST/settings.ini with $backup/settings.ini" >&2
        if [ -n "$MOVED_HOSTS" ]; then
            echo "        Or run this tool again from this folder, with the address the unit has now:" >&2
            echo "        it uses the saved settings above." >&2
        else
            echo "        Or run this tool again from this folder with the same choices: it uses" >&2
            echo "        the saved settings above." >&2
        fi
    }
    bootcount_of() { sed -n 's/.*"bootcount"[[:space:]]*:[[:space:]]*\([0-9][0-9]*\).*/\1/p' | head -1; }
    unit_settled() {
        local i body bc prev=""
        for i in 1 2 3; do
            body="$(curl -sf --max-time 5 ${auth[@]+"${auth[@]}"} "http://$ARG_HOST/api/v2/device/info")" || return 1
            bc="$(printf '%s' "$body" | bootcount_of)"
            if [ -n "$prev" ] && [ "$bc" != "$prev" ]; then return 1; fi
            prev="$bc"
            [ "$i" -lt 3 ] && sleep "$RESTORE_POLL_GAP"
        done
        return 0
    }
    # The address can belong to another unit by now (a host name, a new DHCP lease, a typed address): never put these settings on that
    # one. Checked every time the unit is found, because a restore can upload again after a wait.
    check_unit() {
        local now_mac="" n
        for n in 1 2 3 4 5; do
            # a name is looked up again for every request and two gateways can have the same one: check and write at the IP address
            use_unit_ip; SAVE_ERR=""
            case "$ARG_HOST" in *[!0-9.:]*) ;; *) now_mac="$(host_mac)" ;; esac
            if [ -n "$now_mac" ]; then break; fi
            sleep "$RESTORE_POLL_STEP"
        done
        if is_our_mac "$now_mac"; then return 0; fi
        if [ -z "$now_mac" ] && [ "$SETTINGS_SENT" = "1" ]; then err "Could not check which unit is at $ARG_HOST. Your settings can already be back on your unit: open it in your browser to check."
        elif [ -z "$now_mac" ]; then err "Could not check which unit is at $ARG_HOST. Your settings were not put back."
        elif [ "$SETTINGS_SENT" = "1" ]; then err "The unit at $ARG_HOST is a different one. Nothing was written to it. Your settings can already be back on your own unit."
        else err "The unit at $ARG_HOST is a different one. Your settings were not put back."; fi
        echo "        Saved settings: $backup" >&2
        echo "        Check the address of your unit in your router. Run this tool again from" >&2
        echo "        this folder with the same choices and that address." >&2
        exit 1
    }
    wait_for_host() {
        local i start
        while :; do
            info "Waiting for http://$ARG_HOST to answer and settle (up to 3 minutes)..."
            i=0; start=$SECONDS
            while :; do
                if curl -sf --max-time 3 -o /dev/null ${auth[@]+"${auth[@]}"} "http://$ARG_HOST/api/v2/device/info" && unit_settled; then
                    check_unit; ok "Unit is back and settled"; return 0
                fi
                if unit_moved && unit_settled; then check_unit; ok "Unit is back and settled"; return 0; fi
                sleep "$RESTORE_POLL_STEP"
                i=$((i + 1))
                # more addresses take more time per round: then the clock decides
                if [ -n "$MOVED_HOSTS" ]; then [ $((SECONDS - start)) -lt "${OTGW_RESTORE_WAIT:-180}" ] || break
                else [ "$i" -lt 60 ] || break; fi
            done
            ask_moved_host || break
        done
        err "The unit did not come back at http://$ARG_HOST/. Saved settings: $backup"
        hand_hint
        exit 1
    }
    # $1 file, $2 target directory on the unit, $3 file name. 0 = accepted (2xx/3xx), 1 = every attempt failed.
    upload_with_retry() {
        local n=0 d code rc last=""
        for d in $RESTORE_BACKOFF 0; do
            n=$((n + 1)); rc=0
            # A native Windows curl does not translate a path inside -F "upload=@<path>"; cygpath -m gives it a form it reads.
            local fpath="$1"
            command -v cygpath >/dev/null 2>&1 && fpath="$(cygpath -m "$1")"
            code="$(curl -s --max-time 30 ${auth[@]+"${auth[@]}"} -o /dev/null -w '%{http_code}' \
                    -F "upload=@$fpath;filename=$3" "http://$ARG_HOST/upload?path=$2")" || rc=$?
            case "$code" in 2*|3*) [ "$rc" = 0 ] && return 0 ;; esac
            last="curl exit $rc, HTTP ${code:-none}"
            warn "Upload of $3 attempt $n failed ($last)"
            if [ "$d" != "0" ]; then sleep "$d"; wait_for_host; fi
        done
        RESTORE_LAST_ERROR="$last"
        return 1
    }
    # One restore round. 0 = every saved key is back after the reboot, 1 = it did not hold, 2 = the upload itself failed.
    restore_cycle() {
        local tries=0 pre="$backup/settings-pre.ini" out
        while :; do
            tries=$((tries + 1))
            upload_with_retry "$backup/settings.ini" / settings.ini || return 2
            : > "$pre"
            curl -sf --max-time 20 ${auth[@]+"${auth[@]}"} -o "$pre" "http://$ARG_HOST/settings.ini" || true
            if out="$(compare_settings "$backup/settings.ini" "$pre" 2>&1)"; then break; fi
            warn "settings.ini read back before the reboot differs from the saved file (try $tries of 3)"
            [ "$tries" -ge 3 ] && { printf '%s\n' "$out" >&2; return 1; }
            sleep "$RESTORE_POLL_STEP"
        done
        SETTINGS_SENT=1
        for kf in "${MIGRATE_KEEP_FILES[@]}"; do
            [ -f "$backup/keep$kf" ] || continue
            kdir="$(dirname "$kf")/"
            upload_with_retry "$backup/keep$kf" "$kdir" "$(basename "$kf")" || warn "Upload of $kf failed (the unit starts with its default for that file)."
        done
        local rb
        rb="$(curl -s --max-time 10 ${auth[@]+"${auth[@]}"} -o /dev/null -w '%{http_code}' "http://$ARG_HOST/ReBoot" || true)"
        if [ "$rb" = "409" ]; then   # TASK-3709: a DIYLESS board does not restart by software
            POWER_CUT=1
            ok "settings.ini is on the unit. This board applies it after a power cut, not after a restart."
            return 0
        fi
        local w=0
        while [ "$w" -lt "$RESTORE_DOWN_WAIT" ]; do      # wait until the unit is really down, then up again
            curl -sf --max-time 2 -o /dev/null ${auth[@]+"${auth[@]}"} "http://$ARG_HOST/api/v2/device/info" || break
            sleep 1; w=$((w + 1))
        done
        wait_for_host
        : > "$backup/settings-after.ini"
        curl -sf --max-time 20 ${auth[@]+"${auth[@]}"} -o "$backup/settings-after.ini" "http://$ARG_HOST/settings.ini" || true
        compare_settings "$backup/settings.ini" "$backup/settings-after.ini" || return 1
        return 0
    }
    find_moved_hosts
    if [ -n "$MOVED_HOSTS" ]; then info "The saved settings have a fixed IP address. Until they are back, the unit can be at another address."; fi
    wait_for_host
    step "Restoring settings.ini"
    RESTORE_LAST_ERROR=""
    POWER_CUT=0
    rc=0; restore_cycle || rc=$?
    if [ "$rc" != 0 ]; then
        warn "The restore did not hold ($([ "$rc" = 2 ] && echo "upload failed: $RESTORE_LAST_ERROR" || echo "settings differ after the reboot")); trying once more"
        wait_for_host
        rc=0; restore_cycle || rc=$?
    fi
    if [ "$rc" != 0 ]; then
        err "The settings were NOT restored: the unit runs on defaults. Saved settings: $backup"
        hand_hint
        exit 1
    fi
    rm -f "$backup/unfinished.txt"      # the settings were read back: this update is done
}

# ---- Migration (TASK-1223.8): its own path, then exit -----------------------
migrate_flow() {
    local first="" rest dir f
    if [ "$ARG_NOBACKUP" != "1" ] && [ -z "$ARG_HOST" ]; then
        err "--migrate needs --host <device ip or name>, or --no-backup."
        exit 2
    fi
    # --bin <...-migrate-0x0.bin> picks one explicitly. Without it exactly one
    # candidate must exist: the images are board-specific.
    local cands=()
    if [ -n "$ARG_BIN" ]; then
        [ -f "$ARG_BIN" ] || { err "--bin file not found: $ARG_BIN"; exit 1; }
        cands=("$ARG_BIN")
    else
        for dir in "$SCRIPT_DIR" "$SCRIPT_DIR/build"; do
            for f in "$dir"/OTGW-firmware-*-migrate-0x0.bin; do
                [ -f "$f" ] && cands+=("$f")
            done
            [ ${#cands[@]} -gt 0 ] && break
        done
    fi
    [ ${#cands[@]} -gt 0 ] || { err "No *-migrate-0x0.bin found next to this script or in build/."; exit 1; }
    if [ ${#cands[@]} -gt 1 ]; then
        err "Several migration images found; they are board-specific. Pick one with --bin:"
        for f in "${cands[@]}"; do echo "          $(basename "$f")" >&2; done
        exit 1
    fi
    first="${cands[0]}"
    rest="${first%-migrate-0x0.bin}-migrate-rest.bin"
    [ -f "$rest" ] || { err "Missing the matching image: $rest"; exit 1; }

    local port_args baud auth=() backup=""
    baud="${ARG_BAUD:-921600}"
    if [ -n "$ARG_PORT" ]; then port_args="--port $ARG_PORT"
    else port_args="--port-filter vid=0x303A --port-filter pid=0x1001 --port-filter pid=0x4001"; fi
    [ -n "$ARG_PASSWORD" ] && auth=(-u "admin:$ARG_PASSWORD")

    # TASK-3258: after the backup and before any write. The backup needs no USB and the unit answers now; esptool read_mac resets the board,
    # and a slow-booting unit would refuse the backup for ~10 s afterwards (bench 2026-12-04: curl rc 7 at t+0, rc 0 at t+9.8 s).
    if [ "$ARG_NOBACKUP" != "1" ]; then settings_to_keep
    else
        flag_needs_saved_settings
        if [ -n "$ARG_HOST" ]; then verify_usb_unit_is_host; fi
    fi

    local after_fail="reset"
    if [ "$ARG_NOBACKUP" != "1" ]; then after_fail="saved"; mark_unfinished; fi
    step "Writing $(basename "$first") @0x0 and $(basename "$rest") @$MIGRATE_REST_OFFSET (NVS kept)"
    # shellcheck disable=SC2086
    "$ESPTOOL_BIN" --chip esp32s3 $port_args --baud "$baud" \
        --before default_reset --after hard_reset \
        write_flash -z 0x0 "$first" "$MIGRATE_REST_OFFSET" "$rest" || write_failed "$after_fail" $?

    [ "$ARG_NOBACKUP" = "1" ] && { ok "Migration done. Settings are at defaults."; exit 0; }

    settings_restore
    echo
    echo "============================================================"
    if [ "$POWER_CUT" = "1" ]; then
        echo " Migration done and the settings are restored. Saved settings: $backup"
        power_cut_text
    else
        echo " Migration done. Firmware updates now work over WiFi through"
        echo " the /update page. Saved settings: $backup"
    fi
    echo "============================================================"
    exit 0
}
flag_needs_saved_settings() {     # --settings-from on a route that puts no settings back: say so, do not reset them silently
    if [ -n "$ARG_SETTINGS_FROM" ]; then err "--settings-from works only with an update that keeps the settings. Nothing was written."; exit 2; fi
}
[ "$ARG_MIGRATE" = "1" ] && migrate_flow

# ---- Update without erase (TASK-2028): its own path, then exit --------------
# The flash_otgw.bat --update flow: explicit --app/--fs win (an explicit image means exactly that image, so a
# filesystem image lying next to it is not written along: TASK-1160); without either, the release images next to
# the script or in build/, then the raw .pio outputs. The unit's partition table must be the safeboot layout,
# otherwise the app would land at the wrong offset and the unit would not boot. No erase and no write at NVS
# (0x9000), so the WiFi credentials stay.
update_flow() {
    local app="" fs="" f keep=0 auth=() backup=""
    [ -n "$ARG_PASSWORD" ] && auth=(-u "admin:$ARG_PASSWORD")
    if [ -n "$ARG_APP" ]; then [ -f "$ARG_APP" ] || { err "--app file not found: $ARG_APP"; exit 1; }; app="$ARG_APP"; fi
    if [ -n "$ARG_FS" ];  then [ -f "$ARG_FS" ]  || { err "--fs file not found: $ARG_FS"; exit 1; };  fs="$ARG_FS"; fi
    if [ -z "$app" ] && [ -z "$fs" ]; then
        for f in "$SCRIPT_DIR"/OTGW-firmware-*.ino.bin "$SCRIPT_DIR"/build/OTGW-firmware-*.ino.bin "$SCRIPT_DIR"/.pio/build/*/firmware.bin; do
            [ -f "$f" ] && { app="$f"; break; }
        done
        for f in "$SCRIPT_DIR"/OTGW-firmware-*.littlefs.bin "$SCRIPT_DIR"/build/OTGW-firmware-*.littlefs.bin \
                 "$SCRIPT_DIR"/.pio/build-fs/*/littlefs.bin "$SCRIPT_DIR"/.pio/build/*/littlefs.bin; do
            [ -f "$f" ] && { fs="$f"; break; }
        done
    fi
    if [ "$ARG_NOFS" = "1" ]; then fs=""; fi
    if [ -z "$app" ] && [ -z "$fs" ]; then
        err "Update mode found neither a firmware nor a filesystem image."
        echo "        Provide --app <firmware.bin> and/or --fs <littlefs.bin>." >&2
        exit 1
    fi
    [ -n "$app" ] && ok "Firmware: $(basename "$app") -> $APP_OFFSET"
    [ -n "$fs" ]  && ok "Filesys:  $(basename "$fs") -> $FS_OFFSET"

    local port_args baud pt layout unit_app0 tool_layout
    baud="${ARG_BAUD:-921600}"
    if [ -n "$ARG_PORT" ]; then port_args="--port $ARG_PORT"
    else port_args="--port-filter vid=0x303A --port-filter pid=0x1001 --port-filter pid=0x4001"; fi

    # TASK-3394: with a --host and a filesystem image the settings are saved from the unit before the write and put back after it.
    # Save and MAC check come before the partition read: that read restarts the unit, and it answers no HTTP while it boots.
    # The MAC check also pins port_args, so only the checked board is opened.
    [ -n "$ARG_HOST" ] && [ "$ARG_NOBACKUP" != "1" ] && [ -n "$fs" ] && keep=1
    if [ "$keep" = "1" ]; then
        settings_to_keep
    else
        flag_needs_saved_settings
    fi

    step "Reading the partition table of the unit"
    # --after hard_reset, not no_reset: every stop after this read (other layout, no RESET typed) must leave a running unit.
    pt="$(mktemp "${TMPDIR:-/tmp}/otgw-pt-XXXXXX")"
    # shellcheck disable=SC2086
    "$ESPTOOL_BIN" --chip esp32s3 $port_args --baud "$baud" --before default_reset --after hard_reset \
        read_flash 0x8000 0x1000 "$pt" >/dev/null \
        || { rm -f "$pt"; err "Could not read the partition table from the unit."; flash_checklist; exit 1; }
    unit_app0="$(partition_app0_size "$pt")"
    layout="legacy"
    if LC_ALL=C grep -aq "safeboot" "$pt"; then layout="$(layout_name_for_size "$unit_app0")"; fi
    rm -f "$pt"
    tool_layout="$(layout_name_for_size "$TOOL_APP0_SIZE")"
    ok "Unit layout: $layout   images: $tool_layout"
    if [ "$layout" != "$tool_layout" ]; then
        err "This unit uses the $layout partition layout; these images are for $tool_layout."
        if [ "$layout" = "legacy" ] || [ "$layout" = "safeboot" ] || [ "$layout" = "safeboot2" ]; then
            echo "        Run a one-time migration first:  ./flash_otgw.sh --migrate --host <device ip>" >&2
        else
            echo "        These images do not match that layout; use the flash package of the firmware the unit runs, or a full factory flash." >&2
        fi
        exit 1
    fi

    if [ -z "$fs" ]; then
        info "Firmware only: the settings stay. The web pages stay old: the web UI shows 'web files do not match' until you repair them on its update page."
    elif [ "$keep" != "1" ]; then
        warn "The filesystem image resets settings.ini (hostname too). To keep them add --host <unit ip>, or write the firmware only with --app <file>."
        [ "$ARG_CONFIRM_RESET" = "1" ] && confirm_reset
    fi

    local writes=() after_fail="kept"
    if [ "$keep" = "1" ]; then after_fail="saved"; mark_unfinished
    elif [ -n "$fs" ]; then after_fail="reset"; fi
    [ -n "$app" ] && writes+=("$APP_OFFSET" "$app")
    [ -n "$fs" ]  && writes+=("$FS_OFFSET" "$fs")
    if [ "$keep" = "1" ]; then step "Writing without erase (WiFi login kept, settings saved and put back)"
    else step "Writing without erase (WiFi credentials kept)"; fi
    # shellcheck disable=SC2086
    "$ESPTOOL_BIN" --chip esp32s3 $port_args --baud "$baud" --before default_reset --after hard_reset \
        write_flash -z "${writes[@]}" || write_failed "$after_fail" $?
    [ "$keep" = "1" ] && settings_restore
    echo
    echo "============================================================"
    if [ "$keep" = "1" ]; then
        echo " Update done. WiFi login and settings kept. Saved copy: $backup"
        [ "$POWER_CUT" = "1" ] && power_cut_text
    else
        echo " Update done. WiFi credentials kept."
        [ -n "$fs" ] && echo " The filesystem was replaced: settings.ini is back at defaults (reset)."
        [ -z "$fs" ] && echo " The web pages were not updated: repair them on the update page of the web UI."
    fi
    echo "============================================================"
    exit 0
}
[ "$ARG_UPDATE" = "1" ] && update_flow
flag_needs_saved_settings

# ---- Step 3: locate firmware bin -------------------------------------------
find_bin() {
    if [ -n "$ARG_BIN" ]; then
        if [ ! -f "$ARG_BIN" ]; then
            err "Specified --bin file does not exist: $ARG_BIN"
            exit 1
        fi
        echo "$ARG_BIN"
        return 0
    fi

    # Collect all merged-full candidates from the first dir that has any. A
    # release zip carries exactly one bin -> single match -> auto-selected. When
    # several coexist (e.g. both ESP32-S3 targets, esp32 and esp32-combo, in
    # build/) we list them and let the user choose instead of silently taking
    # the first.
    local cands=() dir f
    for dir in "$SCRIPT_DIR" "$SCRIPT_DIR/build"; do
        for f in "$dir"/OTGW-firmware-*-merged-full.bin; do
            [ -f "$f" ] && cands+=("$f")
        done
        [ ${#cands[@]} -gt 0 ] && break
    done

    if [ ${#cands[@]} -eq 0 ]; then
        err "No merged-full bin found."
        err "        Expected in: $SCRIPT_DIR"
        err "                 or: $SCRIPT_DIR/build"
        err "        Use --bin to specify a path."
        exit 1
    fi

    if [ ${#cands[@]} -eq 1 ]; then
        echo "${cands[0]}"
        return 0
    fi

    # Multiple candidates. Prompt on stderr and read from the tty so the chosen
    # path stays the only thing on stdout (this function's output is captured).
    {
        echo ""
        echo "[INFO] Multiple firmware images found:"
        local i=1
        for f in "${cands[@]}"; do
            echo "  [$i] $(basename "$f")"
            i=$((i + 1))
        done
        echo ""
        printf "Select firmware number [1-%d]: " "${#cands[@]}"
    } >&2
    local choice=""
    read -r choice < /dev/tty
    case "$choice" in
        ''|*[!0-9]*) err "Invalid firmware selection."; exit 1 ;;
    esac
    if [ "$choice" -lt 1 ] || [ "$choice" -gt ${#cands[@]} ]; then
        err "Invalid firmware selection."
        exit 1
    fi
    echo "${cands[$((choice - 1))]}"
}

BIN_FILE="$(find_bin)"
BIN_NAME="$(basename "$BIN_FILE")"

# ---- Step 4: derive board from filename (or user override) -----------------
# All 2.0.0 targets are ESP32-S3 (esp32-otgw32, esp32-classic, esp32-combo),
# so any merged-full image maps to the esp32 board.
if [ -z "$ARG_BOARD" ]; then
    case "$BIN_NAME" in
        *-esp32-*) ARG_BOARD="esp32" ;;
    esac
fi

case "$ARG_BOARD" in
    esp32)
        ESPTOOL_CHIP="esp32s3"
        BOARD_NAME="Nodoshop OTGW (ESP32-S3)"
        [ -z "$ARG_BAUD" ] && ARG_BAUD="921600"
        ;;
    "")
        err "Could not detect board from filename. Use --board esp32"
        exit 1
        ;;
    *)
        err "Unknown board: $ARG_BOARD (expected esp32)"
        exit 1
        ;;
esac

ok "Board:    $BOARD_NAME"
ok "Baud:     $ARG_BAUD"

# ---- Step 5: locate serial port --------------------------------------------
# ESP32-S3 has a fixed USB VID/PID: 303A:1001 is the built-in USB-Serial JTAG
# (any board after our first flash), 303A:4001 the USB CDC of a fresh board's
# factory firmware (TASK-1394). esptool ORs repeated pid filters, so it finds
# either itself when no explicit --port is given.
PORT_ARGS=""
if [ -n "$ARG_PORT" ]; then
    PORT_ARGS="--port $ARG_PORT"
    ok "Port:     $ARG_PORT"
else
    PORT_ARGS="--port-filter vid=0x303A --port-filter pid=0x1001 --port-filter pid=0x4001"
    ok "Port:     auto-detect via USB VID/PID 303A:1001 or 303A:4001"
fi

ok "Firmware: $BIN_NAME"

# ---- Step 6: show selected flash action ------------------------------------
echo
echo "------------------------------------------------------------"
echo " Ready to flash:"
echo "   Firmware: $BIN_NAME"
echo "   Board:    $BOARD_NAME"
echo "   Baud:     $ARG_BAUD"
echo "   Mode:     factory reset"
echo "   Effect:   Erases flash, then writes firmware and filesystem."
echo "             WiFi credentials and settings will be removed."
echo "------------------------------------------------------------"
echo

# ---- Step 6b: factory mode needs the typed word ERASE (TASK-2968) ----------
identify_erase_board
confirm_erase

# ---- Step 7: run esptool ---------------------------------------------------
step "Running esptool write_flash..."
"$ESPTOOL_BIN" --chip "$ESPTOOL_CHIP" $PORT_ARGS --baud "$ARG_BAUD" \
    --before default_reset --after hard_reset \
    write_flash -z -e 0x0 "$BIN_FILE" || write_failed factory $?

echo
echo "============================================================"
echo " Factory reset done."
echo " The unit now opens its own WiFi network for setup:  OTGW2-<MAC address>"
echo " (for example OTGW2-A4:CF:12:21:B4:F8). Connect to it and enter your home"
echo " WiFi. The MAC address is printed on the unit and shown by esptool above."
echo "============================================================"
