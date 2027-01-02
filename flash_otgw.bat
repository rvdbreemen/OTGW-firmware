@echo off
rem TASK-2965: started by a double-click, Explorer runs cmd /c ""<this file>" " and closes
rem the window as soon as the script ends. Then run the script once more as a child and wait
rem for a key, so its last message (or error) stays readable. From cmd or PowerShell the
rem command line does not end in " " and nothing waits.
if defined OTGW_PAUSE_CHILD goto :otgw_pause_done
setlocal EnableDelayedExpansion
set "OTGW_CCL=!cmdcmdline!"
set "OTGW_Q=""
set "OTGW_DBL="
if "!OTGW_CCL:~-3!"=="!OTGW_Q! !OTGW_Q!" set "OTGW_DBL=1"
endlocal & set "OTGW_DBL=%OTGW_DBL%"
if not defined OTGW_DBL goto :otgw_pause_done
set "OTGW_PAUSE_CHILD=1"
call "%~f0" %*
set "OTGW_RC=%ERRORLEVEL%"
echo.
echo Press any key to close this window.
pause >nul
exit /b %OTGW_RC%
:otgw_pause_done
setlocal enabledelayedexpansion
title OTGW Flash Tool

REM ============================================================================
REM  flash_otgw.bat - Self-contained ESP flash tool for OTGW-firmware (Windows)
REM ----------------------------------------------------------------------------
REM  Downloads Espressif's standalone esptool binary on first run (no Python
REM  required). Two flashing modes:
REM
REM    FACTORY (--factory): erases the whole flash and writes a single
REM                        *-merged-full.bin. WiFi credentials AND settings are
REM                        wiped. Use for a clean install / recovery. It asks you
REM                        to type ERASE first (--yes skips only that question).
REM    A run without a mode flag shows a menu (TASK-2968, TASK-3394): 1 update and keep my
REM    settings (saved from the unit, put back), 2 firmware only (web pages stay old), 3
REM    firmware and web pages with a settings reset (type RESET), 4 factory reset (type ERASE).
REM
REM    UPDATE (--update):  writes the firmware image (app) and/or the filesystem
REM                        image (LittleFS) at their partition offsets WITHOUT
REM                        erasing flash. NVS is left untouched, so the stored
REM                        WiFi credentials (and other NVS state) SURVIVE. The
REM                        settings (settings.ini) live on LittleFS: writing a
REM                        filesystem image resets them, an app-only update keeps
REM                        them. With --app and/or --fs only those images are
REM                        written; bare --update auto-picks both. With --host <ip>
REM                        the settings are saved from the unit first and put back
REM                        after the write (TASK-3394).
REM
REM    MIGRATE (--migrate): one-time move of a unit to a new partition layout
REM                        (ADR-191 safeboot layout, TASK-1223.8). Saves
REM                        settings.ini over HTTP (--host), writes the two
REM                        *-migrate-*.bin images around NVS (WiFi kept), waits
REM                        for the unit, restores settings.ini and checks it.
REM
REM  Partition offsets (all 2.0.0 ESP32-S3 targets share partitions_otgw_esp32.csv, ADR-191):
REM    safeboot = 0x10000   app0 (firmware) = 0x100000   spiffs (LittleFS) = 0x350000   nvs = 0x9000
REM  --update refuses when the unit's partition table is not the TOOL_LAYOUT
REM  below; such a unit needs --migrate first.
REM
REM  Usage:
REM    flash_otgw.bat                         (menu: Enter = update and keep the settings)
REM    flash_otgw.bat --factory               (factory: auto-pick merged-full)
REM    flash_otgw.bat --bin <merged-full.bin> (factory: explicit image)
REM    flash_otgw.bat --update                (update: auto-pick app + fs, keep WiFi, resets settings)
REM    flash_otgw.bat --update --host <ip>    (update: auto-pick app + fs, keep WiFi and settings)
REM    flash_otgw.bat --update --app <fw.bin> --fs <littlefs.bin>
REM    flash_otgw.bat --update --app <fw.bin> (update: firmware only, keep WiFi)
REM    flash_otgw.bat --update --fs <littlefs.bin> (update: filesystem only, keep WiFi, resets settings)
REM    flash_otgw.bat --migrate --host <ip> [--password <pw>] [--no-backup]
REM    flash_otgw.bat --port COMx  --board esp32  --baud N
REM    flash_otgw.bat --help
REM ============================================================================

set "ESPTOOL_VERSION=v4.8.1"
REM TASK-2966: SHA-256 of esptool-%ESPTOOL_VERSION%-win64.zip. TRUST ON FIRST USE: Espressif publishes no checksum for this release (GitHub API
REM digest null, no .sha256 asset), so this is the hash of the asset as downloaded over HTTPS on 2026-12-04. It catches a later swap or
REM tampering of the asset, not a bad original. Change it together with ESPTOOL_VERSION (and flash_otgw.sh).
set "ESPTOOL_SHA256=2483d409e241d8826ae0ff023eecf31a7d4de6c10ca5ee855b1420cdfd53aaf6"
set "SYS=%SystemRoot%\System32"
set "SCRIPT_DIR=%~dp0"
set "TOOLS_DIR=%SCRIPT_DIR%tools\esptool"
set "ESPTOOL_EXE=%TOOLS_DIR%\esptool.exe"
set "DOWNLOAD_URL=https://github.com/espressif/esptool/releases/download/%ESPTOOL_VERSION%/esptool-%ESPTOOL_VERSION%-win64.zip"

REM Partition offsets (see partitions_otgw_esp32.csv). app0=0x100000, spiffs=0x350000.
set "APP_OFFSET=0x100000"
set "FS_OFFSET=0x350000"
REM The partition table these images are built for, told by the size of app0 in partitions_otgw_esp32.csv.
REM The unit's table is recognised by the size of its app0 entry, not by the name "safeboot": two tables share the
REM names, and a write at the other table's offsets lands inside its filesystem.
REM   no app0 entry / no safeboot = "legacy"; 0x230000 = "safeboot" (ADR-191, LittleFS 768K right after app0);
REM   0x240000 = "safeboot2" (app0 2304K, LittleFS 704K at 0x340000, ADR-298);
REM   0x250000 = "safeboot3" (app0 2368K, LittleFS 640K at 0x350000).
set "TOOL_APP0_SIZE=0x250000"
if /I "%TOOL_APP0_SIZE%"=="0x250000" ( set "TOOL_LAYOUT=safeboot3" ) else ( set "TOOL_LAYOUT=safeboot" )
REM Migration images: slice 1 at 0x0, slice 2 right after NVS (0x9000 + 0x5000).
set "MIGRATE_REST_OFFSET=0xE000"

set "ARG_PORT="
set "ARG_BIN="
set "ARG_APP="
set "ARG_FS="
set "ARG_BOARD="
set "ARG_BAUD="
set "ARG_UPDATE=0"
set "ARG_MIGRATE=0"
set "ARG_YES=0"
set "ARG_MODE_SET=0"
set "ARG_HOST="
set "ARG_PASSWORD="
set "ARG_NOBACKUP=0"
REM saved or unit: which settings to keep when an earlier update of this unit did not finish (TASK-3789)
set "ARG_SETTINGS_FROM="
set "ARG_NOFS=0"
set "ARG_CONFIRM_RESET=0"
set "KEEP_SETTINGS=0"
set "ARG_HELP=0"

REM TASK-1388: --compare-settings <saved> <after> runs only the settings check (used by the tests).
if /i "%~1"=="--compare-settings" (
    call :compare_settings "%~2" "%~3"
    exit /b !ERRORLEVEL!
)

REM ---- Parse arguments -------------------------------------------------------
if not "%~1"=="" call :parse_args %*
if errorlevel 1 exit /b %ERRORLEVEL%
if "%ARG_HELP%"=="1" goto show_help

REM ---- A run without a mode flag asks what to do (TASK-2968) -----------------
if "%ARG_MODE_SET%"=="0" call :choose_mode
if errorlevel 1 exit /b %ERRORLEVEL%
if defined OTGW_QUIT exit /b 0

if "%ARG_UPDATE%"=="1" ( set "MODE_NAME=update (keep WiFi credentials)" ) else ( set "MODE_NAME=factory reset (erase flash + WiFi credentials)" )
if "%ARG_MIGRATE%"=="1" (
    set "ARG_UPDATE=0"
    set "MODE_NAME=migrate to the new partition layout (keep WiFi, restore settings)"
    if "%ARG_HOST%"=="" if "%ARG_NOBACKUP%"=="0" (
        echo [ERROR] --migrate needs --host ^<device ip or name^> to save and restore settings.ini,
        echo         or --no-backup to migrate without keeping the settings.
        goto :otgw_fail2
    )
)
REM TASK-3394: KEEP_SETTINGS=1 means "save settings.ini from the unit before the write, put it back after": --migrate with a host, and an
REM update that writes a filesystem image with a --host (menu option 1).
if "%ARG_MIGRATE%"=="1" if "%ARG_NOBACKUP%"=="0" set "KEEP_SETTINGS=1"

echo.
echo ============================================================
echo  OTGW Flash Tool (Windows)
echo  esptool standalone version: %ESPTOOL_VERSION%
echo  Mode: %MODE_NAME%
echo ============================================================
echo.

REM ---- Step 1: ensure esptool is present ------------------------------------
if exist "%ESPTOOL_EXE%" (
    echo [OK] esptool found: %ESPTOOL_EXE%
) else (
    echo [INFO] esptool not found. Downloading from Espressif...
    echo        URL: %DOWNLOAD_URL%
    if not exist "%TOOLS_DIR%" mkdir "%TOOLS_DIR%" >nul 2>&1
    set "ZIP_FILE=%TOOLS_DIR%\esptool.zip"

    REM TASK-2966 (CLI review C5): no PowerShell for the download. An inline PowerShell download with -ExecutionPolicy Bypass was quarantined
    REM by a tester's Defender as a Trojan (TASK-1711, capture-mqtt-debug.bat). curl.exe, certutil and tar.exe ship with Windows 10 1803 and
    REM later; the System32 paths keep Git's tar (no zip support) out. TASK-3220: without PowerShell there is no PSModulePath to inherit.
    if not exist "%SYS%\curl.exe" goto :esptool_no_tools
    if not exist "%SYS%\certutil.exe" goto :esptool_no_tools
    if not exist "%SYS%\tar.exe" goto :esptool_no_tools
    "%SYS%\curl.exe" -fsSL --retry 2 -o "!ZIP_FILE!" "%DOWNLOAD_URL%"
    if not "!ERRORLEVEL!"=="0" (
        del "!ZIP_FILE!" >nul 2>&1
        echo [ERROR] Could not download esptool. Check internet connection.
        goto :otgw_fail1
    )

    echo [INFO] Checking the SHA-256 of the download...
    set "GOT="
    for /f "skip=1 delims=" %%H in ('""%SYS%\certutil.exe" -hashfile "!ZIP_FILE!" SHA256"') do if not defined GOT set "GOT=%%H"
    if defined GOT set "GOT=!GOT: =!"
    if /I not "!GOT!"=="%ESPTOOL_SHA256%" (
        del "!ZIP_FILE!" >nul 2>&1
        echo [ERROR] SHA-256 mismatch for the esptool download; the file was deleted and nothing was installed.
        echo         expected: %ESPTOOL_SHA256%
        echo         got:      !GOT!
        echo         Try again; if it keeps failing, download esptool %ESPTOOL_VERSION% by hand and report this mismatch.
        goto :otgw_fail1
    )
    echo [OK] SHA-256 matches the pinned value
    echo [INFO] Extracting esptool...
    "%SYS%\tar.exe" -xf "!ZIP_FILE!" -C "%TOOLS_DIR%"
    if not "!ERRORLEVEL!"=="0" (
        echo [ERROR] Could not extract esptool zip.
        goto :otgw_fail1
    )

    for /f "delims=" %%F in ('dir /b /s "%TOOLS_DIR%\esptool.exe" 2^>nul') do (
        copy /Y "%%F" "%ESPTOOL_EXE%" >nul
        goto esptool_copied
    )
    echo [ERROR] Extracted archive did not contain esptool.exe
    goto :otgw_fail1
    :esptool_copied
    del "!ZIP_FILE!" >nul 2>&1
    echo [OK] esptool installed: %ESPTOOL_EXE%
)

REM ---- Step 2: locate image(s) ----------------------------------------------
if "%ARG_MIGRATE%"=="1" (
    call :select_migrate_images
    if errorlevel 1 goto :otgw_fail1
    set "ARG_BOARD=esp32"
) else if "%ARG_UPDATE%"=="1" (
    call :select_update_images
    if errorlevel 1 goto :otgw_fail1
    if "%ARG_NOFS%"=="1" (
        set "FS_FILE="
        set "FS_NAME="
    )
    if not defined APP_FILE if not defined FS_FILE (
        echo [ERROR] Update mode found neither a firmware nor a filesystem image. Nothing was written.
        goto :otgw_fail1
    )
    if defined FS_FILE if not "%ARG_HOST%"=="" if "%ARG_NOBACKUP%"=="0" set "KEEP_SETTINGS=1"
) else (
    call :select_bin
    if errorlevel 1 goto :otgw_fail1
    REM !BIN_FILE! (delayed) — select_bin set it INSIDE this block, so %BIN_FILE% would be stale.
    for %%F in ("!BIN_FILE!") do set "BIN_NAME=%%~nxF"
)

REM ---- Step 3: derive board from filename (or user override) ----------------
REM All 2.0.0 targets are ESP32-S3 (esp32-otgw32, esp32-classic, esp32-combo).
if "%ARG_BOARD%"=="" (
    if "%ARG_UPDATE%"=="1" (
        if defined APP_NAME echo !APP_NAME! | findstr /I /C:"-esp32" >nul && set "ARG_BOARD=esp32"
        if "!ARG_BOARD!"=="" if defined FS_NAME echo !FS_NAME! | findstr /I /C:"-esp32" >nul && set "ARG_BOARD=esp32"
    ) else (
        echo %BIN_NAME% | findstr /I /C:"-esp32" >nul && set "ARG_BOARD=esp32"
    )
)
REM Every 2.0.0 target is an ESP32-S3, so default the board when the filename did
REM not carry the token (raw .pio firmware.bin/littlefs.bin, or a custom name).
if "%ARG_BOARD%"=="" set "ARG_BOARD=esp32"

REM TASK-3789: --settings-from on a route that puts no settings back: say so, do not reset them silently
if defined ARG_SETTINGS_FROM if not "%KEEP_SETTINGS%"=="1" (
    echo [ERROR] --settings-from works only with an update that keeps the settings. Nothing was written.
    goto :otgw_fail2
)

if /I "%ARG_BOARD%"=="esp32"   goto board_esp32
echo [ERROR] Unknown board: %ARG_BOARD% (expected esp32)
exit /b 1

:board_esp32
set "ESPTOOL_CHIP=esp32s3"
set "BOARD_NAME=Nodoshop OTGW ESP32-S3"
if "%ARG_BAUD%"=="" set "ARG_BAUD=921600"
goto board_done

:board_done
echo [OK] Board:    %BOARD_NAME%
echo [OK] Baud:     %ARG_BAUD%

REM ---- Step 4: locate serial port -------------------------------------------
REM   ESP32-S3 has a fixed USB VID/PID: 303A:1001 is the built-in USB-Serial
REM   JTAG (any board after our first flash), 303A:4001 the USB CDC of a fresh
REM   board's factory firmware (TASK-1394). esptool ORs repeated pid filters, so
REM   it finds either itself when no explicit --port is given. With more than one
REM   S3 attached, pass --port COMx to disambiguate.
if "%ARG_PORT%"=="" (
    set "ESPTOOL_PORT_ARGS=--port-filter vid=0x303A --port-filter pid=0x1001 --port-filter pid=0x4001"
    echo [OK] Port:     auto-detect via USB VID/PID 303A:1001 or 303A:4001
) else (
    set "ESPTOOL_PORT_ARGS=--port %ARG_PORT%"
    echo [OK] Port:     %ARG_PORT%
)

REM ---- Step 5: show selected flash action -----------------------------------
echo.
echo ------------------------------------------------------------
echo  Ready to flash:
if "%ARG_MIGRATE%"=="1" ( call :summary_migrate ) else if "%ARG_UPDATE%"=="1" ( call :summary_update ) else ( call :summary_factory )
echo ------------------------------------------------------------
echo.

REM ---- Step 5c: the settings are saved from the unit first (migrate, update with a host) ----
REM and the USB board must be the --host unit (TASK-3258): after the backup and before any write. The backup needs no USB and the unit
REM answers now; esptool read_mac resets the board, and a slow-booting unit would refuse the backup for about 10 s afterwards (bench
REM 2026-12-04). TASK-3789: an earlier update that did not finish is recognised here too.
if "%KEEP_SETTINGS%"=="1" (
    REM TASK-2980: the files the firmware keeps across a filesystem OTA (OTGW-ModUpdateServer-esp32.h KEEP_LIST); --migrate saves and
    REM restores them over HTTP too. tests/test_migrate_keep_list.py fails when this list and KEEP_LIST differ.
    set "MIGRATE_KEEP_FILES=/sat/sat_preset.json /sat_pid_state.json /sat_energy.json /sat_energy_estimate.json /sat/sat_hcr.json /sat_tune.json /sat_tune_steps.json /dallas_labels.ini /sat_markers.json /sat_pwm_state.json /reboot_count.txt /reboot_log.txt"
    call :settings_to_keep
    if errorlevel 3 goto :otgw_quit
    if errorlevel 2 goto :otgw_fail2
    if errorlevel 1 goto :otgw_fail1
) else if "%ARG_MIGRATE%"=="1" if not "%ARG_HOST%"=="" (
    call :verify_usb_host
    if errorlevel 1 goto :otgw_fail1
)

REM ---- Step 5c3: update needs the unit on this release's layout ------------
REM TASK-3394: after the save and the MAC check, never before them. This read restarts the unit, and it answers no HTTP while it
REM boots. The MAC check has pinned the port by now.
if "%ARG_UPDATE%"=="1" (
    call :check_device_layout
    if errorlevel 1 goto :otgw_fail1
)

REM ---- Step 5d: factory mode needs the typed word ERASE (TASK-2968) ---------
if "%ARG_MIGRATE%"=="0" if "%ARG_UPDATE%"=="0" (
    call :identify_erase_board
    if errorlevel 1 goto :otgw_fail1
    call :confirm_erase
    if errorlevel 1 exit /b !ERRORLEVEL!
)

REM ---- Step 5e: menu option 3 resets the settings: the word RESET must be typed (TASK-3394) ----
if "%ARG_UPDATE%"=="1" if "%ARG_CONFIRM_RESET%"=="1" if "%KEEP_SETTINGS%"=="0" if defined FS_FILE (
    call :confirm_reset
    if errorlevel 1 exit /b !ERRORLEVEL!
)

REM ---- Step 5f: from here until the settings are read back this update counts as unfinished (TASK-3789) ----
if "%KEEP_SETTINGS%"=="1" (
    call :mark_unfinished
    if errorlevel 1 goto :otgw_fail1
)

REM ---- Step 6: run esptool --------------------------------------------------
echo.
echo [STEP] Running esptool write_flash...
if "%ARG_MIGRATE%"=="1" (
    "%ESPTOOL_EXE%" --chip %ESPTOOL_CHIP% %ESPTOOL_PORT_ARGS% --baud %ARG_BAUD% --before default_reset --after hard_reset write_flash -z 0x0 "!MIG_FIRST!" %MIGRATE_REST_OFFSET% "!MIG_REST!"
) else if "%ARG_UPDATE%"=="1" (
    set "WRITE_ARGS="
    if defined APP_FILE set "WRITE_ARGS=!WRITE_ARGS! !APP_OFFSET! "!APP_FILE!""
    if defined FS_FILE  set "WRITE_ARGS=!WRITE_ARGS! !FS_OFFSET! "!FS_FILE!""
    "%ESPTOOL_EXE%" --chip %ESPTOOL_CHIP% %ESPTOOL_PORT_ARGS% --baud %ARG_BAUD% --before default_reset --after hard_reset write_flash -z !WRITE_ARGS!
) else (
    "%ESPTOOL_EXE%" --chip %ESPTOOL_CHIP% %ESPTOOL_PORT_ARGS% --baud %ARG_BAUD% --before default_reset --after hard_reset write_flash -z -e 0x0 "%BIN_FILE%"
)
REM TASK-3789: not "if errorlevel 1": an esptool that crashes or is killed exits with a negative code, and that test takes it as success.
if not "!ERRORLEVEL!"=="0" (
    call :write_failed
    goto :otgw_fail1
)

set "POWER_CUT="
if "%KEEP_SETTINGS%"=="1" (
    call :migrate_restore
    if errorlevel 1 goto :otgw_fail1
)

echo.
echo ============================================================
echo  Flash complete.
if "%ARG_MIGRATE%"=="1" ( call :done_migrate ) else if "%ARG_UPDATE%"=="1" ( call :done_update ) else ( call :done_factory )
echo ============================================================
exit /b 0

REM TASK-2996: the main flow ends an error with "goto" to a top-level label. An "exit /b 1" inside a
REM parenthesised if/else block returned 0 to "cmd /c flash_otgw.bat" (PowerShell, CI), so a script
REM could not see a failed flash. Here the exit is outside every block.
:otgw_fail1
exit /b 1

:esptool_no_tools
echo [ERROR] curl.exe, certutil.exe or tar.exe is missing from %SYS% (they ship with Windows 10 1803 and later).
echo         Download %DOWNLOAD_URL%
echo         unpack it so that %ESPTOOL_EXE% exists, and run this tool again.
exit /b 1

:otgw_fail2
exit /b 2

REM TASK-2967: the usual causes when esptool cannot reach or write the board. flash_otgw.sh prints the same four steps.
:flash_checklist
echo         What to try, in this order:
echo         1. Close other programs that use the serial port (OTmonitor, Arduino, a serial monitor).
echo         2. Use a USB data cable, not a charge-only cable.
echo         3. More than one board connected? Add --port COMx (Device Manager shows the number).
echo         4. Still failing? Add --baud 115200.
exit /b 0

:otgw_quit
exit /b 0

:write_failed
REM TASK-3789: what to do after a write that failed; the text depends on what the write does to the settings. flash_otgw.sh has the
REM same words; tests/test_flash_unfinished_update_3789.py checks both.
echo.
echo [ERROR] write_flash failed.
if "%ARG_MIGRATE%"=="0" if "%ARG_UPDATE%"=="0" goto :wf_factory
echo [ERROR] The write did not finish. The unit may not start now.
if "%KEEP_SETTINGS%"=="1" goto :wf_saved
if "%ARG_MIGRATE%"=="1" goto :wf_reset
if defined FS_FILE goto :wf_reset
echo         This update does not touch the settings on the unit.
goto :wf_again
:wf_reset
echo         No copy of the settings was saved: this choice resets them.
:wf_again
echo         Remove the USB cable and all other power for 10 seconds, connect the
echo         unit again and run this tool with the same choices.
goto :wf_checks
:wf_saved
echo         Your settings are saved on this computer:
echo           !BACKUP_DIR!
echo         To finish the update:
echo           1. Remove the USB cable and all other power for 10 seconds.
echo           2. Connect the unit again and run this tool again from this folder,
echo              with the same choices. It uses the saved settings above.
echo         Keep the folder until the update is done. It can contain passwords:
echo         do not share it.
goto :wf_checks
:wf_factory
echo [ERROR] The factory reset did not finish. The unit may not start now.
echo         Remove the USB cable and all other power for 10 seconds, connect the
echo         unit again and run the factory reset again.
:wf_checks
echo         Fails again?
call :flash_checklist
exit /b 1

:summary_update
echo    Mode:     UPDATE  no-erase, WiFi credentials preserved
if defined APP_FILE echo    Firmware: !APP_NAME!   -^> !APP_OFFSET!
if defined FS_FILE  echo    Filesys:  !FS_NAME!   -^> !FS_OFFSET!
echo    Board:    %BOARD_NAME%
echo    Baud:     %ARG_BAUD%
if defined FS_FILE (
    if "%KEEP_SETTINGS%"=="1" (
        echo    Effect:   WiFi credentials ^(NVS^) kept. The filesystem is replaced: settings.ini
        echo              is saved from %ARG_HOST% first and put back after the flash.
    ) else (
        echo    Effect:   WiFi credentials ^(NVS^) kept. The filesystem is REPLACED, so the
        echo              settings are reset ^(hostname too^). To keep them add --host ^<unit ip^>,
        echo              or write the firmware only with --app ^<file^>.
    )
) else (
    echo    Effect:   Firmware only. WiFi credentials and settings kept. The web pages stay
    echo              old: the web UI shows "web files do not match" until you repair them
    echo              on its update page.
)
exit /b 0

:summary_factory
echo    Mode:     FACTORY RESET  full erase
echo    Firmware: %BIN_NAME%
echo    Board:    %BOARD_NAME%
echo    Baud:     %ARG_BAUD%
echo    Effect:   Erases flash, then writes firmware + filesystem.
echo              WiFi credentials and settings WILL be removed.
exit /b 0

:done_update
echo  Update flashed. WiFi credentials preserved - the device
echo  should rejoin your network on reboot with no re-config.
if "%KEEP_SETTINGS%"=="1" (
    echo  Settings kept: saved from the unit and put back. Saved copy: !BACKUP_DIR!
    if "!POWER_CUT!"=="1" (
        echo  This board applies them after a power cut: unplug the USB cable, remove the power for 10 seconds
        echo  and switch it on again. Update this board over USB, not over WiFi.
    )
    exit /b 0
)
if defined FS_FILE echo  The filesystem was replaced: settings are back at defaults ^(reset^). Restore a saved settings.ini through the File Explorer, or reconfigure.
if not defined FS_FILE echo  The web pages were not updated: repair them on the update page of the web UI.
exit /b 0

:done_factory
echo  Factory reset done.
echo  The unit now opens its own WiFi network for setup:  OTGW2-^<MAC address^>
echo  (for example OTGW2-A4:CF:12:21:B4:F8). Connect to it and enter your home
echo  WiFi. The MAC address is printed on the unit and shown by esptool above.
exit /b 0

:ask_init
REM Answers are read from stdin with set /p. When stdin is redirected (a script, CI) nobody can answer: that counts as "no".
REM OTGW_FLASH_STDIN=1 says the redirected stdin carries the answers (used by the tests).
if defined IN_REDIR exit /b 0
REM The check itself starts powershell, which swallows a redirected stdin: with OTGW_FLASH_STDIN it is skipped.
if defined OTGW_FLASH_STDIN ( set "IN_REDIR=Answers" & exit /b 0 )
REM Fail safe: when powershell cannot answer, stdin counts as redirected (no terminal), so nothing is guessed.
set "IN_REDIR=True"
REM TASK-2966: PowerShell stays here, the only stock way to ask whether stdin is a terminal; failing safe (no answer = redirected) is handled right below.
for /f "delims=" %%R in ('powershell -NoProfile -Command "[Console]::IsInputRedirected" 2^>nul') do set "IN_REDIR=%%R"
exit /b 0

:choose_mode
REM TASK-3394: Enter = 1, the update that keeps the settings. 2 firmware only, 3 firmware and web pages with a settings reset (RESET),
REM 4 factory reset (ERASE). tests/test_flash_menu_label_matches_docs_3374.py compares this text with flash_otgw.sh and the docs.
call :ask_init
set "CM_TRIES=0"
echo.
echo  OTGW Flash Tool
echo  What do you want to do?
echo.
echo    1) Update and keep my settings   (recommended)
echo       Saves your settings from the unit first and puts them back. Needs
echo       the unit's IP address; the unit must be on your network now.
echo    2) Update the firmware only
echo       Your settings stay. The web pages stay old: the web UI shows a
echo       'web files do not match' banner until you repair them there.
echo    3) Update the firmware and the web pages, reset my settings
echo       The settings (hostname too) go back to the defaults. WiFi login stays.
echo    4) Factory reset: erase everything and install from scratch
echo    Q) Quit
echo.
:choose_again
if /I "!IN_REDIR!"=="True" (
    echo.
    echo [ERROR] No terminal to ask on. Nothing was flashed. Use --update, --migrate or --factory --yes.
    exit /b 2
)
set "CM_ANS="
set /p "CM_ANS= Choose 1-4 or Q [1]: "
if not defined CM_ANS (
    if /I "!IN_REDIR!"=="Answers" (
        echo.
        echo [ERROR] No answer received ^(input closed^). Nothing was flashed.
        exit /b 2
    )
    set "CM_ANS=1"
)
if "!CM_ANS!"=="1" goto :choose_keep
if "!CM_ANS!"=="2" ( set "ARG_UPDATE=1" & set "ARG_NOFS=1" & exit /b 0 )
if "!CM_ANS!"=="3" ( set "ARG_UPDATE=1" & set "ARG_CONFIRM_RESET=1" & exit /b 0 )
if "!CM_ANS!"=="4" ( set "ARG_UPDATE=0" & exit /b 0 )
if /I "!CM_ANS!"=="Q" ( echo  Quit. Nothing was flashed. & set "OTGW_QUIT=1" & exit /b 0 )
set /a CM_TRIES+=1
if !CM_TRIES! GEQ 2 (
    echo [ERROR] Invalid choice. Nothing was flashed.
    exit /b 2
)
echo  Please type 1, 2, 3, 4 or Q.
goto choose_again

:choose_keep
set "CM_HOST="
set /p "CM_HOST= Address of the unit (IP address, as your router lists it): "
if not defined CM_HOST (
    echo.
    echo [ERROR] No address given. Nothing was written.
    echo         Choose 2 to update the firmware only ^(settings stay, web pages stay old^),
    echo         or 3 to update the firmware and the web pages ^(settings are reset^).
    exit /b 2
)
set "ARG_HOST=!CM_HOST!"
set "ARG_UPDATE=1"
exit /b 0

:confirm_reset
REM TASK-3394: menu option 3 writes the filesystem image without saving settings.ini. The word RESET must be typed, unless --yes.
if "%ARG_YES%"=="1" exit /b 0
call :ask_init
echo  This writes the web pages image to the connected unit.
echo  Its settings ^(hostname too^) go back to the defaults. The WiFi login stays.
echo  To keep them, stop here and choose 1 ^(it needs the unit's IP address^).
echo.
if /I "!IN_REDIR!"=="True" (
    echo [ERROR] No terminal and no --yes: refusing to reset the settings. Add --yes to confirm.
    exit /b 2
)
set "RS_ANS="
set /p "RS_ANS= Type RESET to continue, or press Enter to stop: "
if not "!RS_ANS!"=="RESET" (
    echo.
    echo  Cancelled: nothing was flashed.
    exit /b 1
)
exit /b 0

:use_unit_ip
REM TASK-3394: the hostname goes back to the default when the filesystem is written, so the restore must not depend on a name. When
REM --host is not an IP address (digits, dots, an optional :port), the unit's "ipaddress" from device/info is used for the rest of the run.
echo %ARG_HOST%| findstr /R "[^0-9.:]" >nul
if errorlevel 1 exit /b 0
set "CURL_AUTH="
if not "%ARG_PASSWORD%"=="" set "CURL_AUTH=-u admin:%ARG_PASSWORD%"
set "UI_PORT="
for /f "tokens=2 delims=:" %%P in ("%ARG_HOST%") do set "UI_PORT=:%%P"
set "UI_TMP=%TEMP%\otgw-unitip-%RANDOM%%RANDOM%"
set "UNIT_IP="
for /f %%C in ('curl.exe -s --max-time 5 !CURL_AUTH! -o "!UI_TMP!.info" -w "%%{http_code}" "http://%ARG_HOST%/api/v2/device/info"') do call :save_code %%C
REM TASK-2966: PowerShell stays here, a JSON field read (as verify_usb_host does for the MAC address).
if exist "!UI_TMP!.info" for /f "delims=" %%I in ('powershell -NoProfile -Command "if ((Get-Content -Raw '!UI_TMP!.info') -match 'ipaddress\W+([0-9]{1,3}(\.[0-9]{1,3}){3})') { $matches[1] }"') do set "UNIT_IP=%%I"
del "!UI_TMP!.info" >nul 2>&1
if "!UNIT_IP!"=="" (
    set "SAVE_ERR=Could not read the IP address of the unit from http://%ARG_HOST%/api/v2/device/info. Its name stops working during the update. Nothing was written."
    set "SAVE_ERR2=Give the IP address instead."
    exit /b 1
)
echo [INFO] Using !UNIT_IP!!UI_PORT! instead of %ARG_HOST%: the hostname resets during the update
set "ARG_HOST=!UNIT_IP!!UI_PORT!"
exit /b 0

:confirm_erase
if "%ARG_YES%"=="1" exit /b 0
call :ask_init
echo  This erases the WHOLE flash of the connected unit.
echo  Its WiFi login and all its settings will be gone.
echo  Settings can only be kept by saving http://^<device^>/settings.ini first.
echo.
if /I "!IN_REDIR!"=="True" (
    echo [ERROR] No terminal and no --yes: refusing to erase. Add --yes to confirm a factory flash.
    exit /b 2
)
set "ER_ANS="
set /p "ER_ANS= Type ERASE to continue, or press Enter to stop: "
if not "!ER_ANS!"=="ERASE" (
    echo.
    echo  Cancelled: nothing was flashed.
    exit /b 1
)
exit /b 0


:parse_args
if "%~1"=="" exit /b 0
if /I "%~1"=="--port"     ( set "ARG_PORT=%~2" & shift & shift & goto parse_args )
if /I "%~1"=="--bin"      ( set "ARG_BIN=%~2" & set "ARG_MODE_SET=1" & shift & shift & goto parse_args )
if /I "%~1"=="--app"      ( set "ARG_APP=%~2" & set "ARG_MODE_SET=1" & set "ARG_UPDATE=1" & shift & shift & goto parse_args )
if /I "%~1"=="--fs"       ( set "ARG_FS=%~2" & set "ARG_MODE_SET=1" & set "ARG_UPDATE=1" & shift & shift & goto parse_args )
if /I "%~1"=="--board"    ( set "ARG_BOARD=%~2"& shift & shift & goto parse_args )
if /I "%~1"=="--baud"     ( set "ARG_BAUD=%~2" & shift & shift & goto parse_args )
if /I "%~1"=="--update"   ( set "ARG_UPDATE=1" & set "ARG_MODE_SET=1" & shift & goto parse_args )
if /I "%~1"=="--factory"  ( set "ARG_UPDATE=0" & set "ARG_MODE_SET=1" & shift & goto parse_args )
if /I "%~1"=="--yes"      ( set "ARG_YES=1" & shift & goto parse_args )
if /I "%~1"=="-y"         ( set "ARG_YES=1" & shift & goto parse_args )
if /I "%~1"=="--migrate"  ( set "ARG_MIGRATE=1" & set "ARG_MODE_SET=1" & shift & goto parse_args )
if /I "%~1"=="--host"     ( set "ARG_HOST=%~2" & shift & shift & goto parse_args )
if /I "%~1"=="--password" ( set "ARG_PASSWORD=%~2" & shift & shift & goto parse_args )
if /I "%~1"=="--no-backup" ( set "ARG_NOBACKUP=1" & shift & goto parse_args )
if /I "%~1"=="--settings-from" (
    if /I "%~2"=="saved" ( set "ARG_SETTINGS_FROM=saved" & shift & shift & goto parse_args )
    if /I "%~2"=="unit"  ( set "ARG_SETTINGS_FROM=unit" & shift & shift & goto parse_args )
    echo [ERROR] --settings-from needs saved or unit. Nothing was written.
    exit /b 2
)
if /I "%~1"=="--help"     ( set "ARG_HELP=1" & exit /b 0 )
if /I "%~1"=="-h"         ( set "ARG_HELP=1" & exit /b 0 )
echo [ERROR] Unknown argument: %~1
echo Run "flash_otgw.bat --help" for usage.
exit /b 2


:select_bin
REM FACTORY mode: locate a single *-merged-full.bin (explicit --bin wins).
set "BIN_FILE="
if not "%ARG_BIN%"=="" (
    if not exist "%ARG_BIN%" (
        echo [ERROR] Specified --bin file does not exist: %ARG_BIN%
        exit /b 1
    )
    set "BIN_FILE=%ARG_BIN%"
    exit /b 0
)
set "BIN_COUNT=0"
for %%F in ("%SCRIPT_DIR%OTGW-firmware-*-merged-full.bin") do call :add_bin "%%F"
if !BIN_COUNT! EQU 0 (
    for %%F in ("%SCRIPT_DIR%build\OTGW-firmware-*-merged-full.bin") do call :add_bin "%%F"
)
if !BIN_COUNT! EQU 0 (
    echo [ERROR] No merged-full bin found.
    echo         Expected in: %SCRIPT_DIR%
    echo                  or: %SCRIPT_DIR%build\
    echo         Use --bin to specify a path, or --update to flash separate app+fs.
    exit /b 1
)
if !BIN_COUNT! EQU 1 (
    set "BIN_FILE=!BIN_1!"
    exit /b 0
)
echo.
echo [INFO] Multiple merged-full images found:
for /l %%I in (1,1,!BIN_COUNT!) do echo   [%%I] !BIN_%%I_NAME!
echo.
set /p "BIN_CHOICE=Select firmware number [1-!BIN_COUNT!]: "
call set "BIN_FILE=%%BIN_!BIN_CHOICE!%%"
if "!BIN_FILE!"=="" (
    echo [ERROR] Invalid firmware selection.
    exit /b 1
)
exit /b 0


:select_update_images
REM UPDATE mode: resolve the app (firmware) and filesystem (LittleFS) images.
REM Explicit --app/--fs win. Otherwise auto-detect release-named artifacts, then
REM fall back to raw .pio build outputs. At least one of app/fs must resolve.
set "APP_FILE="
set "FS_FILE="
set "APP_NAME="
set "FS_NAME="

if not "%ARG_APP%"=="" (
    if not exist "%ARG_APP%" ( echo [ERROR] --app file not found: %ARG_APP% & exit /b 1 )
    set "APP_FILE=%ARG_APP%"
)
if not "%ARG_FS%"=="" (
    if not exist "%ARG_FS%" ( echo [ERROR] --fs file not found: %ARG_FS% & exit /b 1 )
    set "FS_FILE=%ARG_FS%"
)

REM An explicit --app or --fs means exactly that image: auto-detection only runs
REM when neither was given. Pairing a picked-up LittleFS image with an explicit
REM --app silently replaced the filesystem, and with it settings.ini (TASK-1160).
if defined APP_FILE goto :select_update_done
if defined FS_FILE  goto :select_update_done

REM Auto-detect app (firmware) when not given explicitly.
if not defined APP_FILE (
    for %%F in ("%SCRIPT_DIR%OTGW-firmware-*.ino.bin") do if not defined APP_FILE set "APP_FILE=%%F"
    if not defined APP_FILE for %%F in ("%SCRIPT_DIR%build\OTGW-firmware-*.ino.bin") do if not defined APP_FILE set "APP_FILE=%%F"
    if not defined APP_FILE for %%F in ("%SCRIPT_DIR%.pio\build\*\firmware.bin") do if not defined APP_FILE set "APP_FILE=%%F"
)
REM Auto-detect filesystem (LittleFS) when not given explicitly.
if not defined FS_FILE (
    for %%F in ("%SCRIPT_DIR%OTGW-firmware-*.littlefs.bin") do if not defined FS_FILE set "FS_FILE=%%F"
    if not defined FS_FILE for %%F in ("%SCRIPT_DIR%build\OTGW-firmware-*.littlefs.bin") do if not defined FS_FILE set "FS_FILE=%%F"
    if not defined FS_FILE for %%F in ("%SCRIPT_DIR%.pio\build-fs\*\littlefs.bin") do if not defined FS_FILE set "FS_FILE=%%F"
    if not defined FS_FILE for %%F in ("%SCRIPT_DIR%.pio\build\*\littlefs.bin") do if not defined FS_FILE set "FS_FILE=%%F"
)

:select_update_done
if not defined APP_FILE if not defined FS_FILE (
    echo [ERROR] Update mode found neither a firmware nor a filesystem image.
    echo         Provide --app ^<firmware.bin^> and/or --fs ^<littlefs.bin^>, or run
    echo         a build so .pio\build\^<env^>\firmware.bin / littlefs.bin exist.
    exit /b 1
)
if defined APP_FILE for %%N in ("%APP_FILE%") do set "APP_NAME=%%~nxN"
if defined FS_FILE  for %%N in ("%FS_FILE%")  do set "FS_NAME=%%~nxN"
if defined APP_FILE echo [OK] Firmware: %APP_NAME%
if defined FS_FILE  echo [OK] Filesys:  %FS_NAME%
exit /b 0


:select_migrate_images
REM MIGRATE mode: a matching *-migrate-0x0.bin + *-migrate-rest.bin pair (build.py
REM cuts both from the merged-full image around NVS). Release folder first, then build\.
REM --bin <...-migrate-0x0.bin> picks one explicitly. Without it exactly one
REM candidate must exist: the images are board-specific, so with several targets
REM in build\ the tool refuses to guess.
set "MIG_FIRST="
set "MIG_REST="
set "MIG_COUNT=0"
if not "%ARG_BIN%"=="" (
    if not exist "%ARG_BIN%" ( echo [ERROR] --bin file not found: %ARG_BIN% & exit /b 1 )
    set "MIG_FIRST=%ARG_BIN%"
    goto :migrate_have_first
)
for %%F in ("%SCRIPT_DIR%OTGW-firmware-*-migrate-0x0.bin") do ( set /a MIG_COUNT+=1 & set "MIG_FIRST=%%F" )
if !MIG_COUNT! EQU 0 for %%F in ("%SCRIPT_DIR%build\OTGW-firmware-*-migrate-0x0.bin") do ( set /a MIG_COUNT+=1 & set "MIG_FIRST=%%F" )
if !MIG_COUNT! EQU 0 (
    echo [ERROR] No *-migrate-0x0.bin found next to this script or in build\.
    exit /b 1
)
if !MIG_COUNT! GTR 1 (
    echo [ERROR] Several migration images found; they are board-specific. Pick one with --bin:
    for %%F in ("%SCRIPT_DIR%OTGW-firmware-*-migrate-0x0.bin" "%SCRIPT_DIR%build\OTGW-firmware-*-migrate-0x0.bin") do echo           %%~nxF
    exit /b 1
)
:migrate_have_first
set "MIG_REST=!MIG_FIRST:-migrate-0x0.bin=-migrate-rest.bin!"
if not exist "!MIG_REST!" (
    echo [ERROR] Missing the matching image: !MIG_REST!
    exit /b 1
)
for %%N in ("!MIG_FIRST!") do set "MIG_FIRST_NAME=%%~nxN"
for %%N in ("!MIG_REST!") do set "MIG_REST_NAME=%%~nxN"
echo [OK] Migrate:  !MIG_FIRST_NAME! + !MIG_REST_NAME!
exit /b 0


:check_device_layout
REM Read the unit's partition table (0x8000) and refuse an --update whose images
REM are built for a different layout: writing the app to the wrong offset leaves
REM a unit that does not boot.
REM TASK-3394: --after hard_reset, not no_reset: every stop after this read (other layout, no RESET typed) must leave a running unit.
set "PT_FILE=%TEMP%\otgw-pt-%RANDOM%.bin"
echo [STEP] Reading the partition table of the unit...
"%ESPTOOL_EXE%" --chip %ESPTOOL_CHIP% %ESPTOOL_PORT_ARGS% --baud %ARG_BAUD% --before default_reset --after hard_reset read_flash 0x8000 0x1000 "%PT_FILE%" >nul
if not "!ERRORLEVEL!"=="0" (
    echo [ERROR] Could not read the partition table from the unit.
    call :flash_checklist
    exit /b 1
)
set "DEVICE_LAYOUT=legacy"
REM app0 entry: 32-byte entries, label at +12, size (little endian) at +8; prints legacy / safeboot / safeboot2 / safeboot3 / unknown(app0=0x...)
REM TASK-2966: PowerShell stays here, reads the partition-table bytes (little-endian sizes next to a label); cmd cannot read binary. Needs only the bundled Windows PowerShell.
for /f "delims=" %%L in ('powershell -NoProfile -Command "$b=[IO.File]::ReadAllBytes('%PT_FILE%'); $s=[Text.Encoding]::ASCII.GetString($b); if (-not $s.Contains('safeboot')) { 'legacy' } else { $i=$s.IndexOf('app0'); if ($i -lt 4) { 'legacy' } else { $z=[BitConverter]::ToUInt32($b,$i-4); if ($z -eq 0x230000) { 'safeboot' } elseif ($z -eq 0x240000) { 'safeboot2' } elseif ($z -eq 0x250000) { 'safeboot3' } else { 'unknown(app0=0x{0:X})' -f $z } } }"') do set "DEVICE_LAYOUT=%%L"
del "%PT_FILE%" >nul 2>&1
echo [OK] Unit layout: !DEVICE_LAYOUT!   images: %TOOL_LAYOUT%
if /I not "!DEVICE_LAYOUT!"=="%TOOL_LAYOUT%" (
    echo [ERROR] This unit uses the !DEVICE_LAYOUT! partition layout; these images are for %TOOL_LAYOUT%.
    if /I "!DEVICE_LAYOUT!"=="legacy" goto :layout_needs_migrate
    if /I "!DEVICE_LAYOUT!"=="safeboot" goto :layout_needs_migrate
    if /I "!DEVICE_LAYOUT!"=="safeboot2" goto :layout_needs_migrate
    echo         These images do not match that layout; use the flash package of the firmware the unit runs, or a full factory flash.
    exit /b 1
)
exit /b 0
:layout_needs_migrate
echo         Run a one-time migration first:
echo           flash_otgw.bat --migrate --host ^<device ip^>
exit /b 1


:read_usb_board
REM Opens the board esptool picks (read_mac resets it): sets USB_MAC, USB_PORT and NPORTS. Exit 1 when esptool fails.
set "USB_MAC="
set "USB_PORT="
set "NPORTS="
set "RB_TMP=%TEMP%\otgw-usbread-%RANDOM%%RANDOM%"
"%ESPTOOL_EXE%" --chip %ESPTOOL_CHIP% %ESPTOOL_PORT_ARGS% --baud %ARG_BAUD% read_mac > "!RB_TMP!.out" 2>&1
if not "!ERRORLEVEL!"=="0" (
    type "!RB_TMP!.out"
    del "!RB_TMP!.out" >nul 2>&1
    echo [ERROR] esptool could not read the MAC of the USB board. Nothing was written.
    call :flash_checklist
    exit /b 1
)
for /f "tokens=2" %%N in ('findstr /c:"Found " "!RB_TMP!.out"') do set "NPORTS=%%N"
for /f "tokens=3" %%P in ('findstr /b /c:"Serial port " "!RB_TMP!.out"') do set "USB_PORT=%%P"
for /f "tokens=2" %%M in ('findstr /b /c:"MAC: " "!RB_TMP!.out"') do set "USB_MAC=%%M"
del "!RB_TMP!.out" >nul 2>&1
if defined USB_PORT set "USB_PORT=!USB_PORT::=!"
exit /b 0

:identify_erase_board
REM TASK-3708: factory mode names the board it will erase before the ERASE question, pins the write to that port, and stops
REM when esptool sees more than one candidate port and no --port was given. --yes skips the question, never this check.
echo [STEP] Reading which board is about to be erased...
call :read_usb_board
if errorlevel 1 exit /b 1
if "%ARG_PORT%"=="" if defined NPORTS if !NPORTS! GTR 1 (
    echo [ERROR] esptool found !NPORTS! candidate USB ports and --port was not given; it opened !USB_PORT! ^(MAC !USB_MAC!^). A factory reset erases a whole board. Nothing was written.
    echo         Run again with --port ^<the port of the unit to erase^>, or unplug the other board^(s^).
    exit /b 1
)
if "!USB_MAC!"=="" (
    echo [ERROR] Could not read the MAC of the USB board from the esptool output. Nothing was written.
    exit /b 1
)
if "!USB_PORT!"=="" (
    echo [ERROR] Could not read the port of the USB board from the esptool output. Nothing was written.
    exit /b 1
)
echo [OK] Board to erase: !USB_PORT!, MAC !USB_MAC!
set "ESPTOOL_PORT_ARGS=--port !USB_PORT!"
exit /b 0

:verify_usb_host
REM TASK-3258: with --host the USB board must be the host unit. Incident 2026-12-04: two boards on USB, esptool took the first,
REM the settings came from the other unit, and the write went to the wrong board. Reads the host MAC (device/info "macaddress")
REM and the MAC of the board esptool opens (read_mac), and stops before any write when the host MAC is unknown, esptool sees more
REM than one candidate port and no --port was given, or the MACs differ. On a match ESPTOOL_PORT_ARGS is pinned to the verified
REM port, so the write cannot go to another board. read_mac opens the port and resets the board.
call :read_host_mac
goto :verify_usb_mac

:read_host_mac
REM HOST_MAC = the MAC address the unit at ARG_HOST gives, empty when it gives none.
set "CURL_AUTH="
if not "%ARG_PASSWORD%"=="" set "CURL_AUTH=-u admin:%ARG_PASSWORD%"
set "VU_TMP=%TEMP%\otgw-usbcheck-%RANDOM%%RANDOM%"
set "HOST_MAC="
curl.exe -s -f --max-time 5 !CURL_AUTH! -o "!VU_TMP!.info" "http://%ARG_HOST%/api/v2/device/info"
REM TASK-2966: PowerShell stays here, a JSON field read; batch has no JSON parser and findstr cannot cut one value out of the one-line device/info answer.
if exist "!VU_TMP!.info" for /f "delims=" %%M in ('powershell -NoProfile -Command "if ((Get-Content -Raw '!VU_TMP!.info') -match 'macaddress\W+([0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5})') { $matches[1].ToUpper() }"') do set "HOST_MAC=%%M"
del "!VU_TMP!.info" >nul 2>&1
exit /b 0

:verify_usb_mac
if "!HOST_MAC!"=="" (
    echo [ERROR] Could not read "macaddress" from http://%ARG_HOST%/api/v2/device/info, so the USB board cannot be checked against the unit. Nothing was written.
    exit /b 1
)
echo [STEP] Checking that the USB board is the unit at %ARG_HOST% ^(MAC !HOST_MAC!^)
call :read_usb_board
if errorlevel 1 exit /b 1
if "%ARG_PORT%"=="" if defined NPORTS if !NPORTS! GTR 1 (
    echo [ERROR] esptool found !NPORTS! candidate USB ports and --port was not given; it opened !USB_PORT! ^(MAC !USB_MAC!^), the unit at %ARG_HOST% has MAC !HOST_MAC!. Nothing was written.
    echo         Run again with --port ^<the port of that unit^>. Find it by unplugging the other board^(s^).
    exit /b 1
)
if "!USB_MAC!"=="" (
    echo [ERROR] Could not read the MAC of the USB board from the esptool output. Nothing was written.
    exit /b 1
)
if "!USB_PORT!"=="" (
    echo [ERROR] Could not read the port of the USB board from the esptool output. Nothing was written.
    exit /b 1
)
call :eth_mac "!USB_MAC!"
if /I not "!CHIP_MAC!"=="!HOST_MAC!" if /I not "!ETH_MAC!"=="!HOST_MAC!" (
    echo [ERROR] The USB board on !USB_PORT! has MAC !USB_MAC!, but the unit at %ARG_HOST% has MAC !HOST_MAC!: that is a different board. Nothing was written.
    echo         Use --port ^<the port of the unit at %ARG_HOST%^>, or unplug the other board^(s^).
    exit /b 1
)
echo [OK] USB board on !USB_PORT! is the unit at %ARG_HOST% ^(MAC !USB_MAC!^); the write is pinned to this port
set "ESPTOOL_PORT_ARGS=--port !USB_PORT!"
set "UNIT_MAC=!CHIP_MAC!"
exit /b 0

:eth_mac
REM On a network cable the unit gives the MAC address derived from the chip MAC (bit 0x02 of the first byte set); esptool reads the chip MAC.
REM Sets CHIP_MAC to the given chip MAC in upper case and ETH_MAC to the derived one.
set "CHIP_MAC="
set "ETH_MAC="
REM TASK-2966: PowerShell stays here, it sets one bit in the first byte of the MAC address; set /a can do that, but batch cannot write the result back as hex.
for /f "tokens=1,2" %%M in ('powershell -NoProfile -Command "$c='%~1'.ToUpper(); $m=$c.Split(':'); $m[0]='{0:X2}' -f ([convert]::ToByte($m[0],16) -bor 2); $c + ' ' + ($m -join ':')"') do (
    set "CHIP_MAC=%%M"
    set "ETH_MAC=%%N"
)
exit /b 0

REM ---- TASK-3789: an update that did not finish ------------------------------
REM unfinished.txt lies in the folder with the saved settings from just before the write until the settings were read back. It has the
REM MAC address of the unit, its address and the start time. The MAC decides: an IP address can belong to another unit by now.

:settings_to_keep
REM Before a write that replaces the filesystem: afterwards BACKUP_DIR is the folder with the settings to put back, the USB board is the
REM unit and ESPTOOL_PORT_ARGS is pinned to it. Exit 1 = stop, 2 = no usable answer, 3 = quit.
call :read_unit_settings
if not errorlevel 1 goto :keep_from_unit
set "RESUMED="
call :resume_unfinished
if errorlevel 1 exit /b !ERRORLEVEL!
if defined RESUMED exit /b 0
call :read_unit_settings
if errorlevel 1 goto :save_error
:keep_from_unit
call :verify_usb_host
if errorlevel 1 exit /b 1
goto :choose_settings

:read_unit_settings
set "SAVE_ERR="
set "SAVE_ERR2="
set "SAVE_DENIED="
call :use_unit_ip
if errorlevel 1 exit /b 1
goto :migrate_backup

:count_kept
REM An empty file and the HTML upload page (it starts with "<") are no runtime file.
set "IS_L="
if not "%~z1"=="0" set /p "IS_L=" < "%~1"
set "IS_BAD="
if "%~z1"=="0" set "IS_BAD=1"
if "!IS_L:~0,1!"=="<" set "IS_BAD=1"
if defined IS_BAD ( del "%~1" >nul 2>&1 ) else ( set /a KEPT+=1 )
exit /b 0

:is_settings
REM 0 = the file starts as a settings file. A unit without a readable filesystem answers every path with 200 and its HTML upload page
REM (FSexplorer.ino handleFile).
set "IS_L="
if exist "%~1" set /p "IS_L=" < "%~1"
if "!IS_L:~0,1!"=="{" exit /b 0
exit /b 1

:save_code
REM The HTTP code of a read for the save. 401 or 403: the unit wants its password, never go on with an older copy then.
set "SAVE_CODE=%~1"
if "%~1"=="401" set "SAVE_DENIED=1"
if "%~1"=="403" set "SAVE_DENIED=1"
exit /b 0

:save_error
echo [ERROR] !SAVE_ERR!
if defined SAVE_ERR2 echo         !SAVE_ERR2!
exit /b 1

:find_unfinished
REM Sets UF_DIR to the folder of the oldest unfinished update of the given MAC (no MAC: of any unit), empty when there is none; UF_HOST and
REM UF_STARTED come from its unfinished.txt.
set "UF_DIR="
set "UF_HOST="
set "UF_STARTED="
for /d %%D in ("%SCRIPT_DIR%backup\*") do call :check_unfinished "%%~fD" "%~1"
exit /b 0

:check_unfinished
if not exist "%~1\settings.ini" exit /b 0
for %%S in ("%~1\settings.ini") do if "%%~zS"=="0" exit /b 0
call :read_marker "%~1"
if errorlevel 1 exit /b 0
if not "%~2"=="" if /I not "!MK_mac!"=="%~2" exit /b 0
if defined UF_DIR if "!MK_started!" GEQ "!UF_STARTED!" exit /b 0
set "UF_DIR=%~1"
set "UF_HOST=!MK_host!"
set "UF_STARTED=!MK_started!"
exit /b 0

:read_marker
set "MK_mac="
set "MK_host="
set "MK_started="
if not exist "%~1\unfinished.txt" exit /b 1
for /f "usebackq eol=# tokens=1,* delims==" %%A in ("%~1\unfinished.txt") do set "MK_%%A=%%B"
exit /b 0

:mark_unfinished
REM Just before the write. First the marker for the copy in use, then the older markers of this unit go: one marker per unit.
call :read_marker "!BACKUP_DIR!"
if not defined MK_started set "MK_started=!STAMP:~0,4!-!STAMP:~4,2!-!STAMP:~6,2! !STAMP:~9,2!:!STAMP:~11,2!:!STAMP:~13,2!"
> "!BACKUP_DIR!\unfinished.txt" (
    echo # The update of this unit did not finish. The flash tool uses this file to finish it.
    echo mac=!UNIT_MAC!
    echo host=!ARG_HOST!
    echo started=!MK_started!
)
call :read_marker "!BACKUP_DIR!"
if not "!MK_mac!"=="!UNIT_MAC!" (
    echo [ERROR] Could not write !BACKUP_DIR!\unfinished.txt. Nothing was written to the unit.
    exit /b 1
)
for /d %%D in ("%SCRIPT_DIR%backup\*") do if /I not "%%~nxD"=="!BACKUP_NAME!" (
    call :read_marker "%%~fD"
    if /I "!MK_mac!"=="!UNIT_MAC!" del "%%~fD\unfinished.txt" >nul 2>&1
)
exit /b 0

:use_copy
REM BACKUP_DIR = the folder with the settings to put back.
set "BACKUP_DIR=%~1"
set "BACKUP_NAME=%~nx1"
exit /b 0

:choose_settings
REM The settings are saved and the USB board is the unit. When an earlier update of this unit did not finish, the unit may run on
REM defaults: ask which settings to keep.
call :find_unfinished "!UNIT_MAC!"
if not defined UF_DIR (
    if "%ARG_SETTINGS_FROM%"=="saved" (
        echo [ERROR] --settings-from saved: there is no unfinished update of this unit. Nothing was written.
        exit /b 2
    )
    exit /b 0
)
set "CMP_COUNT=1"
set "CS_TMP=%TEMP%\otgw-count-%RANDOM%%RANDOM%"
call :compare_settings "!UF_DIR!\settings.ini" "!BACKUP_DIR!\settings.ini" > "!CS_TMP!"
set "CS_RC=!ERRORLEVEL!"
set "CMP_COUNT="
set "CS_N="
set /p "CS_N=" < "!CS_TMP!"
del "!CS_TMP!" >nul 2>&1
if not "!CS_RC!"=="0" (
    echo [ERROR] Could not compare the settings on the unit with !UF_DIR!\settings.ini. Nothing was written.
    exit /b 1
)
if "!CS_N!"=="0" (
    echo [OK] The settings on the unit match the copy from the earlier update.
    REM put back by hand: the runtime files ^(labels, SAT state^) are only in that copy
    for %%F in (%MIGRATE_KEEP_FILES%) do (
        set "LP=%%F"
        set "LP=!LP:/=\!"
        if exist "!UF_DIR!\keep!LP!" if not exist "!BACKUP_DIR!\keep!LP!" copy /Y "!UF_DIR!\keep!LP!" "!BACKUP_DIR!\keep!LP!" >nul
    )
    if exist "!UF_DIR!\keep\dallas_labels.ini" (
        fc /b "!UF_DIR!\keep\dallas_labels.ini" "!BACKUP_DIR!\keep\dallas_labels.ini" >nul 2>&1
        if not "!ERRORLEVEL!"=="0" (
            echo [INFO] The sensor names on the unit differ from that copy. The names on the unit are kept.
            echo         The earlier names are in: !UF_DIR!\keep\dallas_labels.ini
        )
    )
    exit /b 0
)
if defined ARG_SETTINGS_FROM goto :settings_chosen
echo [INFO] An earlier update of this unit did not finish (!UF_STARTED:~0,16!).
echo         The settings from before that update are still saved:
echo           !UF_DIR!
echo         !CS_N! of them differ from the settings on the unit now.
echo         Settings you changed after !UF_STARTED:~0,16! are only on the unit.
echo.
echo  Which settings do you want to keep?
echo    1) The saved settings from before that update   (recommended)
echo    2) The settings that are on the unit now
echo    Q) Quit
call :ask_init
set "CS_TRIES=0"
:ask_settings
if /I "!IN_REDIR!"=="True" (
    echo.
    echo [ERROR] An earlier update of this unit did not finish ^(!UF_STARTED:~0,16!^), and there is
    echo         no terminal to ask which settings to keep. Nothing was written.
    echo         Add --settings-from saved   the settings from before that update
    echo         or  --settings-from unit    the settings on the unit now
    exit /b 2
)
set "CS_ANS="
set /p "CS_ANS= Choose 1, 2 or Q [1]: "
if not defined CS_ANS (
    if /I "!IN_REDIR!"=="Answers" (
        echo.
        echo [ERROR] No answer received ^(input closed^). Nothing was written.
        exit /b 2
    )
    set "CS_ANS=1"
)
if "!CS_ANS!"=="1" ( set "ARG_SETTINGS_FROM=saved" & goto :settings_chosen )
if "!CS_ANS!"=="2" ( set "ARG_SETTINGS_FROM=unit" & goto :settings_chosen )
if /I "!CS_ANS!"=="Q" ( echo  Quit. Nothing was written. & exit /b 3 )
set /a CS_TRIES+=1
if !CS_TRIES! GEQ 2 (
    echo [ERROR] Invalid choice. Nothing was written.
    exit /b 2
)
echo  Please type 1, 2 or Q.
goto :ask_settings
:settings_chosen
if "!ARG_SETTINGS_FROM!"=="saved" (
    call :use_copy "!UF_DIR!"
    echo [INFO] Using the saved settings from before the earlier update: !BACKUP_DIR!
) else (
    echo [INFO] Using the settings that are on the unit now: !BACKUP_DIR!
)
exit /b 0

:resume_unfinished
REM The settings could not be read from the unit (SAVE_ERR). Goes on only when the USB board is the unit of an unfinished update. Sets
REM RESUMED when BACKUP_DIR is that copy; returns 0 without it when the unit answers after all.
if defined SAVE_DENIED goto :save_error
if "%ARG_SETTINGS_FROM%"=="unit" goto :save_error
call :find_unfinished
if not defined UF_DIR goto :save_error
echo [WARN] The settings could not be read from the unit at %ARG_HOST%.
echo [STEP] Checking whether the USB board is the unit of an update that did not finish
call :read_usb_board
if errorlevel 1 exit /b 1
if "%ARG_PORT%"=="" if defined NPORTS if !NPORTS! GTR 1 (
    echo [ERROR] esptool found !NPORTS! candidate USB ports and --port was not given. Nothing was written.
    echo         Run again with --port ^<the port of that unit^>. Find it by unplugging the other board^(s^).
    exit /b 1
)
set "RU_OK=1"
if "!USB_MAC!"=="" set "RU_OK="
if "!USB_PORT!"=="" set "RU_OK="
if not defined RU_OK (
    echo [ERROR] Could not read the port and MAC of the USB board from the esptool output. Nothing was written.
    exit /b 1
)
call :find_unfinished "!USB_MAC!"
if not defined UF_DIR (
    call :save_error
    echo         The USB board on !USB_PORT! ^(MAC !USB_MAC!^) has no update that did not finish.
    exit /b 1
)
REM The unit may only be restarting (a stopped run ends with a reset). Then its own settings can still be read, and the user must choose.
echo [INFO] The unit restarts now. Waiting up to 90 seconds for its settings...
set "RU_STEP=3"
if defined OTGW_RESTORE_STEP set "RU_STEP=!OTGW_RESTORE_STEP!"
set /a RU_PINGS=RU_STEP+1
set "RU_TMP=%TEMP%\otgw-poll-%RANDOM%%RANDOM%"
for /l %%I in (1,1,15) do (
    set "SAVE_CODE="
    for /f %%C in ('curl.exe -s --max-time 3 !CURL_AUTH! -o "!RU_TMP!" -w "%%{http_code}" "http://%ARG_HOST%/settings.ini"') do call :save_code %%C
    call :is_settings "!RU_TMP!"
    set "RU_NOT=!ERRORLEVEL!"
    del "!RU_TMP!" >nul 2>&1
    if defined SAVE_DENIED goto :save_error
    if "!SAVE_CODE:~0,1!"=="2" (
        if "!RU_NOT!"=="0" exit /b 0
        goto :resume_ask
    )
    ping -n !RU_PINGS! 127.0.0.1 >nul
)
:resume_ask
echo [OK] The USB board is the unit of the update that did not finish (!UF_STARTED:~0,16!).
if "%ARG_SETTINGS_FROM%"=="saved" goto :resume_copy
echo         The settings on the unit cannot be read now, so they cannot be saved first.
echo         Settings you changed after !UF_STARTED:~0,16! will be lost.
call :ask_init
if /I "!IN_REDIR!"=="True" (
    echo.
    echo [ERROR] No answer received. Nothing was written.
    call :later_hint
    echo         No keyboard? Also add --settings-from saved.
    exit /b 2
)
set "RU_ANS="
set /p "RU_ANS= Put back the settings saved then? Type Y to go on: "
if /I not "!RU_ANS!"=="Y" (
    echo.
    echo  Stopped. Nothing was written.
    call :later_hint
    exit /b 3
)
:resume_copy
echo [INFO] Using the settings saved then: !UF_DIR!
call :use_copy "!UF_DIR!"
call :read_marker "!BACKUP_DIR!"
set "UNIT_MAC=!MK_mac!"
set "RESUMED=1"
set "ESPTOOL_PORT_ARGS=--port !USB_PORT!"
REM A name stops working when the filesystem is written: then the address of the first run. A typed IP address may be the newer one.
echo %ARG_HOST%| findstr /R "[^0-9.:]" >nul
if not errorlevel 1 set "ARG_HOST=!UF_HOST!"
exit /b 0

:later_hint
set "LH_MODE=--update"
if "%ARG_MIGRATE%"=="1" set "LH_MODE=--migrate"
echo         The saved settings are in:
echo           !UF_DIR!
echo         To put them back later, connect the unit with USB and run:
echo           flash_otgw.bat !LH_MODE! --host ^<address of your unit^>
echo         Add the other options you used now, for example --port.
exit /b 0

:migrate_backup
REM Save settings.ini and the runtime files of MIGRATE_KEEP_FILES over HTTP before the
REM filesystem is replaced. Stops the migration when settings.ini cannot be saved.
set "CURL_AUTH="
if not "%ARG_PASSWORD%"=="" set "CURL_AUTH=-u admin:%ARG_PASSWORD%"
REM TASK-2966: PowerShell stays here, a locale-independent timestamp; %DATE% depends on the regional settings and wmic is gone on Windows 11 24H2.
for /f %%T in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "STAMP=%%T"
REM no colon in the folder name (host:port), as flash_otgw.sh
set "BACKUP_BASE=%ARG_HOST::=_%-!STAMP!"
set "BACKUP_NAME=!BACKUP_BASE!"
set "BK_N=1"
:backup_name
REM TASK-3789: never write into an earlier copy
if exist "%SCRIPT_DIR%backup\!BACKUP_NAME!" (
    set /a BK_N+=1
    set "BACKUP_NAME=!BACKUP_BASE!-!BK_N!"
    goto :backup_name
)
set "BACKUP_DIR=%SCRIPT_DIR%backup\!BACKUP_NAME!"
mkdir "!BACKUP_DIR!" >nul 2>&1
echo [STEP] Saving settings from http://%ARG_HOST% to !BACKUP_DIR!
set "SAVE_CODE="
for /f %%C in ('curl.exe -s --max-time 20 !CURL_AUTH! -o "!BACKUP_DIR!\settings.ini" -w "%%{http_code}" "http://%ARG_HOST%/settings.ini" ^|^| echo failed') do call :save_code %%C
REM exactly three digits, the first a 2: a download that broke off gives 200failed
if not "!SAVE_CODE:~0,1!!SAVE_CODE:~3!"=="2" set "SAVE_ERR=Could not download settings.ini from http://%ARG_HOST%/ . Stopped, nothing written."
if not defined SAVE_ERR for %%A in ("!BACKUP_DIR!\settings.ini") do set "BACKUP_SIZE=%%~zA"
if not defined SAVE_ERR if "!BACKUP_SIZE!"=="0" set "SAVE_ERR=settings.ini downloaded empty. Stopped, nothing written."
if not defined SAVE_ERR (
    call :is_settings "!BACKUP_DIR!\settings.ini"
    if errorlevel 1 set "SAVE_ERR=The unit gave no settings file. Stopped, nothing written."
)
if defined SAVE_ERR (
    del "!BACKUP_DIR!\settings.ini" >nul 2>&1
    rmdir "!BACKUP_DIR!" >nul 2>&1
    exit /b 1
)
echo [OK] Saved settings.ini (!BACKUP_SIZE! bytes)
set "KEPT=0"
set "KEPT_ALL=0"
for %%F in (%MIGRATE_KEEP_FILES%) do (
    set /a KEPT_ALL+=1
    set "LP=%%F"
    set "LP=!LP:/=\!"
    for %%D in ("!BACKUP_DIR!\keep!LP!") do mkdir "%%~dpD" >nul 2>&1
    curl.exe -s -f --max-time 20 !CURL_AUTH! -o "!BACKUP_DIR!\keep!LP!" "http://%ARG_HOST%%%F"
    if not "!ERRORLEVEL!"=="0" (
        del "!BACKUP_DIR!\keep!LP!" >nul 2>&1
    ) else (
        call :count_kept "!BACKUP_DIR!\keep!LP!"
    )
)
echo [OK] Saved !KEPT! of !KEPT_ALL! runtime files ^(SAT state, labels, reboot log^); a missing file is skipped
exit /b 0


:migrate_restore
REM TASK-3219 (OTGW_RESTORE_GAP / _STEP / _BACKOFF shorten the waits for the host test): the restore waits for a SETTLED unit (three device/info polls with the same bootcount: the first boot of
REM a fresh filesystem can reset again after the first answer), retries the upload with backoff, reads settings.ini back
REM BEFORE the reboot and makes a restore that does not hold after the reboot loud (one more round, then the hand command).
if not defined OTGW_RESTORE_GAP set "OTGW_RESTORE_GAP=5"
if not defined OTGW_RESTORE_STEP set "OTGW_RESTORE_STEP=3"
if not defined OTGW_RESTORE_BACKOFF set "OTGW_RESTORE_BACKOFF=3 6 10 15 0"
set /a RGAP1=OTGW_RESTORE_GAP+1
set /a RSTEP1=OTGW_RESTORE_STEP+1
call :find_moved_hosts
if defined MOVED_HOSTS echo [INFO] The saved settings have a fixed IP address. Until they are back, the unit can be at another address.
call :wait_for_host
if errorlevel 1 exit /b 1
echo [STEP] Restoring settings.ini
call :restore_cycle
if errorlevel 1 (
    if defined WH_STOP exit /b 1
    echo [WARN] The restore did not hold; trying once more
    call :wait_for_host
    if errorlevel 1 exit /b 1
    call :restore_cycle
    if errorlevel 1 (
        if defined WH_STOP exit /b 1
        echo [ERROR] The settings were NOT restored: the unit runs on defaults. Saved settings: !BACKUP_DIR!
        call :hand_hint
        exit /b 1
    )
)
REM the settings were read back: this update is done
del "!BACKUP_DIR!\unfinished.txt" >nul 2>&1
exit /b 0


:hand_hint
echo         By hand:  curl.exe -F "upload=@!BACKUP_DIR!\settings.ini;filename=settings.ini" "http://%ARG_HOST%/upload?path=/"
echo         then open http://%ARG_HOST%/ReBoot and compare http://%ARG_HOST%/settings.ini with !BACKUP_DIR!\settings.ini
if defined MOVED_HOSTS (
    echo         Or run this tool again from this folder, with the address the unit has now:
    echo         it uses the saved settings above.
    exit /b 0
)
echo         Or run this tool again from this folder with the same choices: it uses
echo         the saved settings above.
exit /b 0


:restore_cycle
REM 0 = every saved key is back after the reboot, 1 = it did not hold or the upload failed.
set "RC_TRY=0"
:restore_upload
set /a RC_TRY+=1
set "UP_FILE=!BACKUP_DIR!\settings.ini"
set "UP_NAME=settings.ini"
set "UP_DIR=/"
call :upload_with_retry
if errorlevel 1 exit /b 1
if exist "!BACKUP_DIR!\settings-pre.ini" del "!BACKUP_DIR!\settings-pre.ini" >nul 2>&1
curl.exe -s -f --max-time 20 !CURL_AUTH! -o "!BACKUP_DIR!\settings-pre.ini" "http://%ARG_HOST%/settings.ini"
call :compare_settings "!BACKUP_DIR!\settings.ini" "!BACKUP_DIR!\settings-pre.ini"
if errorlevel 1 (
    echo [WARN] settings.ini read back before the reboot differs from the saved file ^(try !RC_TRY! of 3^)
    if !RC_TRY! GEQ 3 exit /b 1
    ping -n !RSTEP1! 127.0.0.1 >nul
    goto :restore_upload
)
set "SETTINGS_SENT=1"
for %%F in (%MIGRATE_KEEP_FILES%) do (
    set "LP=%%F"
    set "LP=!LP:/=\!"
    if exist "!BACKUP_DIR!\keep!LP!" (
        set "UP_DIR=%%~pF"
        set "UP_DIR=!UP_DIR:\=/!"
        set "UP_FILE=!BACKUP_DIR!\keep!LP!"
        set "UP_NAME=%%~nxF"
        call :upload_with_retry
        if defined WH_STOP exit /b 1
        if errorlevel 1 echo [WARN] Upload of %%F failed ^(the unit starts with its default for that file^).
    )
)
set "RB_CODE="
for /f %%C in ('curl.exe -s --max-time 10 !CURL_AUTH! -o nul -w "%%{http_code}" "http://%ARG_HOST%/ReBoot"') do set "RB_CODE=%%C"
REM TASK-3709: a DIYLESS board does not restart by software; the settings apply after a power cut.
if "!RB_CODE!"=="409" (
    set "POWER_CUT=1"
    echo [OK] settings.ini is on the unit. This board applies it after a power cut, not after a restart.
    exit /b 0
)
REM Wait until the unit is really down (up to 30 s), then until it is up and settled again.
for /l %%W in (1,1,30) do (
    curl.exe -s -f --max-time 2 -o nul !CURL_AUTH! "http://%ARG_HOST%/api/v2/device/info" || goto :restore_down
    ping -n 2 127.0.0.1 >nul
)
:restore_down
call :wait_for_host
if errorlevel 1 exit /b 1
if exist "!BACKUP_DIR!\settings-after.ini" del "!BACKUP_DIR!\settings-after.ini" >nul 2>&1
curl.exe -s -f --max-time 20 !CURL_AUTH! -o "!BACKUP_DIR!\settings-after.ini" "http://%ARG_HOST%/settings.ini"
call :compare_settings "!BACKUP_DIR!\settings.ini" "!BACKUP_DIR!\settings-after.ini"
exit /b %ERRORLEVEL%


:upload_with_retry
REM UP_FILE, UP_NAME, UP_DIR in; 0 = accepted (HTTP 2xx or 3xx), 1 = every attempt failed (5 attempts, backoff 3/6/10/15 s).
set "UP_N=0"
for %%D in (%OTGW_RESTORE_BACKOFF%) do (
    set /a UP_N+=1
    set "UP_CODE="
    for /f %%C in ('curl.exe -s --max-time 30 !CURL_AUTH! -o nul -w "%%{http_code}" -F "upload=@!UP_FILE!;filename=!UP_NAME!" "http://!ARG_HOST!/upload?path=!UP_DIR!"') do set "UP_CODE=%%C"
    if "!UP_CODE:~0,1!"=="2" exit /b 0
    if "!UP_CODE:~0,1!"=="3" exit /b 0
    echo [WARN] Upload of !UP_NAME! attempt !UP_N! failed ^(HTTP !UP_CODE!^)
    if not "%%D"=="0" (
        set /a DP=%%D+1
        ping -n !DP! 127.0.0.1 >nul
        call :wait_for_host
        if errorlevel 1 exit /b 1
    )
)
exit /b 1


:compare_settings
REM TASK-1388: compare per key, not byte for byte. A newer firmware rewrites settings.ini in its own
REM format (new keys, defaults, number precision), so every saved key must come back with the same
REM value (numbers as numbers); new keys are fine. Only key names are printed, never values.
REM A retired key (a setting the firmware no longer has) may be missing after the restore.
REM TASK-3771: SATsensormaxage 21600 from a file without SATpvsurplusmaxage becomes 300 once; that is no loss.
REM TASK-3984: SATcoefficient from a file without SATcurvereset202 becomes its default 2.0 once; that is no loss.
REM With CMP_COUNT=1 it prints only how many saved keys differ (TASK-3789); exit 2 = a file cannot be read.
REM PSModulePath is cleared so Windows PowerShell 5.1 finds its own modules when started from pwsh 7.
set "CMP_A=%~1"
set "CMP_B=%~2"
set "PSModulePath="
REM TASK-2966: PowerShell stays here, compares two settings.ini JSON files key by key; cmd has no JSON parser. Runs with the PSModulePath cleared (TASK-3220). No -ExecutionPolicy Bypass: the policy only governs script files and this is an inline -Command
REM (the other PowerShell calls in this file never had it), and that flag is the one a tester's Defender flagged in TASK-1711.
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; try { $a = Get-Content -Raw -LiteralPath $env:CMP_A | ConvertFrom-Json; $b = Get-Content -Raw -LiteralPath $env:CMP_B | ConvertFrom-Json } catch { Write-Output ('[ERROR] Cannot read the settings files: ' + $_.Exception.Message); exit 2 }; $bad = @(); $retired = @('OTDchmode', 'OTDflowtemp', 'OTDflowmax', 'OTDroomsetpoint', 'OTDgradient', 'OTDexponent', 'OTDoffset', 'OTDroomcomp', 'OTDkp', 'OTDki', 'OTDkboost', 'OTDhysteresisenable', 'OTDhysteresis'); foreach ($p in $a.PSObject.Properties) { $q = $b.PSObject.Properties[$p.Name]; if ($null -eq $q) { if ($retired -contains $p.Name) { continue }; $bad += ($p.Name + ' (missing)'); continue }; $x = $p.Value; $y = $q.Value; if ($p.Name -eq 'SATsensormaxage' -and $null -eq $a.PSObject.Properties['SATpvsurplusmaxage'] -and $x -eq 21600 -and $y -eq 300) { continue }; if ($p.Name -eq 'SATcoefficient' -and $null -eq $a.PSObject.Properties['SATcurvereset202'] -and $y -eq 2) { continue }; $nx = ($x -is [ValueType]) -and -not ($x -is [bool]); $ny = ($y -is [ValueType]) -and -not ($y -is [bool]); if ($nx -and $ny) { if ([math]::Abs([double]$x - [double]$y) -gt 1e-6 * [math]::Max(1, [math]::Abs([double]$x))) { $bad += $p.Name } } elseif ([string]$x -cne [string]$y) { $bad += $p.Name } }; if ($env:CMP_COUNT) { Write-Output $bad.Count; exit 0 }; if ($bad.Count) { Write-Output ('[ERROR] Settings changed after the restore: ' + ($bad -join ', ')); exit 1 }; Write-Output '[OK] Settings restored and verified (every saved key is back with the same value)'; exit 0" <nul
REM The callers test with "if errorlevel 1": a PowerShell that crashes (negative code) compared nothing and must not count as equal.
set "CMP_RC=%ERRORLEVEL%"
set "CMP_A="
set "CMP_B="
if %CMP_RC% LSS 0 exit /b 2
exit /b %CMP_RC%


:wait_for_host
REM 0 = the unit answers and it is the unit that was written. 1 = stop; WH_STOP says that the message is already given.
REM With MOVED_HOSTS a round takes longer (more addresses), so the clock decides, and then comes the question.
set "WH_STOP="
:wait_again
set "WH_I=0"
call :clock WH_START
echo [STEP] Waiting for http://%ARG_HOST% to answer and settle (up to 3 minutes)...
:wait_round
curl.exe -s -f --max-time 3 -o nul !CURL_AUTH! "http://%ARG_HOST%/api/v2/device/info" && call :unit_settled && goto :wait_found
if defined MOVED_HOSTS call :unit_moved && call :unit_settled && goto :wait_found
ping -n !RSTEP1! 127.0.0.1 >nul
set /a WH_I+=1
if not defined MOVED_HOSTS if !WH_I! LSS 60 goto :wait_round
if not defined MOVED_HOSTS goto :wait_lost
call :clock WH_NOW
set /a WH_I=WH_NOW-WH_START
if !WH_I! LSS 0 set /a WH_I+=86400
set "WH_MAX=180"
if defined OTGW_RESTORE_WAIT set "WH_MAX=!OTGW_RESTORE_WAIT!"
if !WH_I! LSS !WH_MAX! goto :wait_round
call :ask_moved_host && goto :wait_again
:wait_lost
set "WH_STOP=1"
echo [ERROR] The unit did not come back at http://%ARG_HOST%/ . Saved settings: !BACKUP_DIR!
call :hand_hint
exit /b 1

:wait_found
REM TASK-3789: the address can belong to another unit by now (a host name, a new DHCP lease, a typed address): never put these settings on
REM that one. Checked every time the unit is found, because a restore can upload again after a wait.
set "MR_TRY=0"
:restore_mac
set /a MR_TRY+=1
set "HOST_MAC="
REM a name is looked up again for every request and two gateways can have the same one: check and write at the IP address
call :use_unit_ip && call :read_host_mac
set "SAVE_ERR="
set "SAVE_ERR2="
if "!HOST_MAC!"=="" if !MR_TRY! LSS 5 (
    ping -n !RSTEP1! 127.0.0.1 >nul
    goto :restore_mac
)
set "MR_BAD="
call :is_our_mac
if errorlevel 1 set "MR_BAD=The unit at %ARG_HOST% is a different one. Your settings were not put back."
if defined MR_BAD if defined SETTINGS_SENT set "MR_BAD=The unit at %ARG_HOST% is a different one. Nothing was written to it. Your settings can already be back on your own unit."
if "!HOST_MAC!"=="" set "MR_BAD=Could not check which unit is at %ARG_HOST%. Your settings were not put back."
if "!HOST_MAC!"=="" if defined SETTINGS_SENT set "MR_BAD=Could not check which unit is at %ARG_HOST%. Your settings can already be back on your unit: open it in your browser to check."
if defined MR_BAD (
    set "WH_STOP=1"
    echo [ERROR] !MR_BAD!
    echo         Saved settings: !BACKUP_DIR!
    echo         Check the address of your unit in your router. Run this tool again from
    echo         this folder with the same choices and that address.
    exit /b 1
)
echo [OK] Unit is back and settled
exit /b 0

:clock
REM Sets the given variable to the seconds since midnight.
for /f "tokens=1-3 delims=:., " %%a in ("!TIME!") do (
    set "CK_H=0%%a"
    set "CK_M=0%%b"
    set "CK_S=0%%c"
    set /a "%~1=(1!CK_H:~-2!-100)*3600+(1!CK_M:~-2!-100)*60+(1!CK_S:~-2!-100)"
)
exit /b 0

:is_our_mac
REM 0 = HOST_MAC is the MAC address of the unit that was written, on WiFi or on a network cable.
if "!HOST_MAC!"=="" exit /b 1
if /I "!HOST_MAC!"=="!UNIT_MAC!" exit /b 0
call :eth_mac "!UNIT_MAC!"
if /I "!HOST_MAC!"=="!ETH_MAC!" exit /b 0
exit /b 1


:find_moved_hosts
REM TASK-4015: a fixed IP address is one of the settings. After the write the unit runs on defaults, so on an address from the router
REM (DHCP); after the restore it is on the fixed address again. MOVED_HOSTS has the other addresses to look at while waiting: the fixed
REM ones from the saved settings and the default name. Not defined without a fixed address: then the unit stays where it was.
set "MOVED_HOSTS="
set "SETTINGS_SENT="
set "MH_ASKED=0"
set "MH_LIST="
set "MH_FILE=!BACKUP_DIR!\settings.ini"
REM TASK-2966: PowerShell stays here, reads the address fields of settings.ini (JSON); cmd has no JSON parser.
for /f "delims=" %%L in ('powershell -NoProfile -Command "$s = Get-Content -Raw -LiteralPath $env:MH_FILE; if ($s -match 'WifiStaticIP\W+([0-9]{1,3}(\.[0-9]{1,3}){3})') { $matches[1] }; if ($s -match 'ETHstaticip\W+true' -and $s -match 'ETHipaddress\W+([0-9]{1,3}(\.[0-9]{1,3}){3})') { $matches[1] }"') do if not "%%L"=="0.0.0.0" set "MH_LIST=!MH_LIST! %%L"
if not defined MH_LIST exit /b 0
set "MH_PORT="
for /f "tokens=2 delims=:" %%P in ("%ARG_HOST%") do set "MH_PORT=:%%P"
set "MH_NAME=otgw2.local"
if defined OTGW_DEFAULT_NAME set "MH_NAME=!OTGW_DEFAULT_NAME!"
for %%H in (!MH_LIST! !MH_NAME!) do set "MOVED_HOSTS=!MOVED_HOSTS! %%H!MH_PORT!"
exit /b 0


:unit_moved
REM 0 = the unit answers at one of MOVED_HOSTS, and ARG_HOST is that address now.
for %%H in (!MOVED_HOSTS!) do if /I not "%%H"=="!ARG_HOST!" (
    call :is_our_unit "%%H"
    if not errorlevel 1 (
        echo [OK] The unit is now at http://%%H/
        set "ARG_HOST=%%H"
        REM the default name stops working too, when the settings are back
        call :use_unit_ip
        set "SAVE_ERR="
        set "SAVE_ERR2="
        exit /b 0
    )
)
exit /b 1


:is_our_unit
REM 0 = the unit at the given address has the MAC address of the unit that was written. Only that decides which unit it is.
setlocal
set "ARG_HOST=%~1"
call :read_host_mac
call :is_our_mac
exit /b !ERRORLEVEL!


:ask_moved_host
REM The unit was not found. 0 = the user gave another address, 1 = nobody answers, or no address. At most three questions per run.
if !MH_ASKED! GEQ 3 exit /b 1
call :ask_init
if /I "!IN_REDIR!"=="True" exit /b 1
echo [WARN] The unit does not answer at http://%ARG_HOST%/.
if defined SETTINGS_SENT (
    echo         Your settings are on the unit, so it should be at its fixed address:!MH_LIST!
    echo         Check that address in your browser, or look up the unit in your router.
) else (
    echo         It has a fixed IP address in its own settings. Until those are back, your router
    echo         gives it another address. Look that up in your router.
)
:ask_moved_again
if !MH_ASKED! GEQ 3 exit /b 1
set /a MH_ASKED+=1
set "MH_ANS="
set /p "MH_ANS= Address of the unit now, for example 192.168.1.50 (Enter = stop): "
if not defined MH_ANS (
    echo.
    exit /b 1
)
set "MH_ANS=!MH_ANS:http://=!"
if defined MH_ANS set "MH_ANS=!MH_ANS:https://=!"
set "MH_HOST="
for /f "tokens=1 delims=/" %%H in (".!MH_ANS!") do set "MH_HOST=%%H"
REM Only letters, digits, dot, colon and hyphen: whatever is left between those is not part of an address. The dot in front keeps a
REM semicolon from being read as a comment.
set "MH_BAD="
for /f "delims=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.:-" %%X in ("!MH_HOST!") do set "MH_BAD=1"
if "!MH_HOST!"=="." set "MH_BAD=1"
if defined MH_BAD (
    echo  That is not an address.
    goto :ask_moved_again
)
set "ARG_HOST=!MH_HOST:~1!"
exit /b 0


:unit_settled
REM Three polls 5 s apart, all answered, the same bootcount: the unit did not reset again after its first answer.
set "PSModulePath="
set "BC_PREV="
for /l %%P in (1,1,3) do (
    curl.exe -s -f --max-time 5 !CURL_AUTH! -o "%TEMP%\otgw_info.json" "http://%ARG_HOST%/api/v2/device/info" || exit /b 1
    set "BC_NOW="
    REM TASK-2966: PowerShell stays here, reads one JSON field (bootcount) of /api/v2/device/info; cmd has no JSON parser.
    for /f "delims=" %%B in ('powershell -NoProfile -Command "try { (Get-Content -Raw -LiteralPath $env:TEMP\otgw_info.json | ConvertFrom-Json).bootcount } catch { '' }"') do set "BC_NOW=%%B"
    if defined BC_PREV if not "!BC_NOW!"=="!BC_PREV!" exit /b 1
    set "BC_PREV=!BC_NOW!"
    if %%P LSS 3 ping -n !RGAP1! 127.0.0.1 >nul
)
exit /b 0


:summary_migrate
echo    Mode:     MIGRATE  one-time move to the new partition layout
echo    Images:   !MIG_FIRST_NAME!   -^> 0x0
echo              !MIG_REST_NAME!   -^> %MIGRATE_REST_OFFSET%
echo    Board:    %BOARD_NAME%
if "%ARG_NOBACKUP%"=="1" (
    echo    Effect:   WiFi credentials ^(NVS^) kept. Settings are NOT saved: they return to defaults.
) else (
    echo    Effect:   WiFi credentials ^(NVS^) kept. settings.ini is saved from %ARG_HOST% first
    echo              and restored after the flash.
)
exit /b 0

:done_migrate
if "!POWER_CUT!"=="1" (
    echo  Migration done and the settings are restored. This board applies them after a power cut:
    echo  unplug the USB cable, remove the power for 10 seconds and switch it on again.
    echo  Update this board over USB, not over WiFi.
) else (
    echo  Migration done. The unit runs the new layout; from now on firmware
    echo  updates work over WiFi through the /update page.
)
if "%ARG_NOBACKUP%"=="0" echo  Saved settings: !BACKUP_DIR!
exit /b 0


:add_bin
set /a BIN_COUNT+=1
set "BIN_!BIN_COUNT!=%~1"
for %%N in ("%~1") do set "BIN_!BIN_COUNT!_NAME=%%~nxN"
exit /b 0


:show_help
echo flash_otgw.bat - Self-contained ESP flash tool for OTGW-firmware
echo.
echo Two modes:
echo   FACTORY (--factory) Erase flash, write a single *-merged-full.bin.
echo                      WiFi credentials and settings are REMOVED. Asks for ERASE.
echo                      Names port and MAC first; with more boards connected it needs --port.
echo   UPDATE  (--update) Write firmware (app) and/or filesystem (LittleFS)
echo                      WITHOUT erasing. NVS WiFi credentials are PRESERVED.
echo.
echo Usage:
echo   flash_otgw.bat                          Menu: 1 update and keep my settings, 2 firmware only,
echo                                           3 firmware + web pages (resets settings), 4 factory reset, Q quit.
echo   flash_otgw.bat --factory                Factory: auto-pick merged-full, asks you to type ERASE.
echo   flash_otgw.bat --factory --yes          Factory without the ERASE question (scripts).
echo   flash_otgw.bat --bin ^<merged-full.bin^>   Factory: explicit merged image.
echo   flash_otgw.bat --update                  Update: auto-pick app + fs, keep WiFi, resets settings.
echo   flash_otgw.bat --update --host ^<ip^>      Update: the settings are saved from the unit first and put back.
echo   flash_otgw.bat --update --app ^<fw.bin^> --fs ^<littlefs.bin^>
echo   flash_otgw.bat --update --app ^<fw.bin^>   Update firmware only, keep WiFi.
echo   flash_otgw.bat --update --fs ^<littlefs.bin^>  Update filesystem only, keep WiFi, resets settings.
echo   flash_otgw.bat --migrate --host ^<ip^>     One-time move to a new partition layout: saves
echo                                            settings.ini, writes the *-migrate-*.bin images
echo                                            (WiFi kept), then restores and checks settings.ini.
echo     --password ^<pw^>   admin password, when the unit has one set
echo     --no-backup         migrate or update without saving settings (they return to defaults)
echo     --settings-from saved^|unit   only after an update that did not finish: keep the saved settings from
echo                         before that update, or the settings on the unit now; without it the tool asks
echo     --bin ^<x-migrate-0x0.bin^>  pick the board's migration image when several are present
echo.
echo   --update checks the unit's partition table first and refuses when it needs --migrate.
echo.
echo Targeting:
echo   --port COMx          Serial port (auto-detect via USB VID/PID 303A:1001, or
echo                        303A:4001 on a fresh board with factory firmware).
echo                        Pass explicitly when more than one ESP32-S3 is attached.
echo   --board esp32        Force board type (all 2.0.0 S3 targets).
echo   --baud N             Override baud rate (default: 921600).
echo   --factory / --update Select mode explicitly (no flag: a menu asks).
echo   --yes, -y            Skips the RESET question (menu option 3) and the ERASE question of factory mode.
echo.
echo Offsets: safeboot=0x10000, app0=0x100000, spiffs/LittleFS=0x350000 (partitions_otgw_esp32.csv).
echo Downloads esptool %ESPTOOL_VERSION% to .\tools\esptool\ on first run. No Python required.
exit /b 0
