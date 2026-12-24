@echo off
setlocal enabledelayedexpansion
title OTGW Flash Tool

REM Started from PowerShell 7, this script inherits its module path. Windows
REM PowerShell 5.1 then cannot load Get-FileHash, Get-PnpDevice and others.
REM Without the variable it uses its own default path.
set "PSModulePath="

REM ============================================================================
REM  flash_otgw.bat - Zero-install flash tool for OTGW-firmware (Windows)
REM ----------------------------------------------------------------------------
REM  Distributed with each OTGW-firmware release. Downloads Espressif's
REM  standalone esptool binary on first run - no Python or pip required.
REM
REM  Flashes the two release binaries onto an ESP8266:
REM    OTGW-firmware-*.ino.bin       firmware   -> 0x0
REM    OTGW-firmware*.littlefs.bin   filesystem -> 0x200000
REM
REM  If the release binaries are not present in the script directory, they are
REM  auto-downloaded from the latest GitHub release and integrity-checked
REM  against the release's SHA256SUMS asset.
REM
REM  Serial port is auto-detected by USB VID/PID (CP210x / CH340 / FTDI).
REM
REM  Usage:
REM    flash_otgw.bat
REM    flash_otgw.bat --port COM3
REM    flash_otgw.bat --list-ports
REM    flash_otgw.bat --yes
REM    flash_otgw.bat --help
REM
REM  Supported hardware: Nodoshop OTGW with Wemos D1 mini / NodeMCU (ESP8266)
REM ============================================================================

REM After esptool or PowerShell, test for "!ERRORLEVEL! NEQ 0". "if errorlevel 1"
REM means 1 or higher and misses a crash, which gives a negative code.

REM ---- Pinned versions / hashes ---------------------------------------------
REM Keep ESPTOOL_VERSION in sync with flash_otgw.sh
REM (enforced by .github/workflows/flash-scripts-lint.yml).
set "ESPTOOL_VERSION=v4.8.1"

REM Pinned esptool SHA256 (https://github.com/espressif/esptool/releases/tag/v4.8.1)
set "ESPTOOL_SHA256_WIN64=2483d409e241d8826ae0ff023eecf31a7d4de6c10ca5ee855b1420cdfd53aaf6"

set "GITHUB_REPO=rvdbreemen/OTGW-firmware"
REM Never use releases/latest: that can be a 2.x release, which is for another board.
set "GITHUB_API=https://api.github.com/repos/%GITHUB_REPO%"
set "GITHUB_RELEASES=https://github.com/%GITHUB_REPO%/releases"

REM USB-serial VID/PID allowlist (CP210x, CH340, FTDI). Passed to PowerShell via env var.
set "USB_VID_PID_LIST=10C4:EA60;1A86:7523;0403:6001"

set "SCRIPT_DIR=%~dp0"
set "TOOLS_DIR=%SCRIPT_DIR%tools\esptool"
set "ESPTOOL_EXE=%TOOLS_DIR%\esptool.exe"
set "DOWNLOAD_URL=https://github.com/espressif/esptool/releases/download/%ESPTOOL_VERSION%/esptool-%ESPTOOL_VERSION%-win64.zip"

REM Exit codes
set "EXIT_OK=0"
set "EXIT_GENERIC=1"
set "EXIT_BAD_ARGS=2"
set "EXIT_SHA_MISMATCH=3"

set "ARG_PORT="
set "ARG_BAUD=460800"
set "ARG_HELP=0"
set "ARG_YES=0"
set "ARG_LIST_PORTS=0"

if not "%~1"=="" call :parse_args %*
if errorlevel 1 exit /b %ERRORLEVEL%
if "%ARG_HELP%"=="1" goto show_help
if defined ARG_PORT (
    call :check_port ARG_PORT
    if errorlevel 1 (
        echo [ERROR] --port needs a COM port, for example --port COM3.
        exit /b %EXIT_BAD_ARGS%
    )
)

REM --list-ports short-circuits before any download
if "%ARG_LIST_PORTS%"=="1" (
    echo Detected serial ports:
    call :list_serial_ports
    exit /b %EXIT_OK%
)

echo.
echo ============================================================
echo  OTGW Flash Tool (Windows)
echo  Target: Nodoshop OTGW WiFi module (ESP8266)
echo  esptool: %ESPTOOL_VERSION%
echo ============================================================
echo.

REM ---- Step 1: ensure esptool is present (SHA256-verified) ------------------
if exist "%ESPTOOL_EXE%" (
    echo [OK] esptool found
) else (
    echo [INFO] Downloading esptool %ESPTOOL_VERSION% ^(win64^)...
    if not exist "%TOOLS_DIR%" mkdir "%TOOLS_DIR%" >nul 2>&1
    set "ZIP_FILE=%TOOLS_DIR%\esptool.zip"

    set "OTGW_DL_URL=%DOWNLOAD_URL%"
    set "OTGW_DL_OUT=!ZIP_FILE!"
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
        "$ProgressPreference='SilentlyContinue';" ^
        "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12;" ^
        "try { Invoke-WebRequest -UseBasicParsing -Headers @{'User-Agent'='OTGW-Flash-Tool'} -Uri $env:OTGW_DL_URL -OutFile $env:OTGW_DL_OUT -ErrorAction Stop }" ^
        "catch { Write-Host '[ERROR] Download failed:' $_.Exception.Message; exit 1 }"
    set "OTGW_DL_URL="
    set "OTGW_DL_OUT="
    if !ERRORLEVEL! NEQ 0 (
        echo [ERROR] Could not download esptool. Check internet connection.
        goto fail_generic
    )

    echo [INFO] Verifying esptool SHA256...
    set "OTGW_DL_FILE=!ZIP_FILE!"
    set "OTGW_DL_EXPECTED=%ESPTOOL_SHA256_WIN64%"
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
        "try { $h = (Get-FileHash -Algorithm SHA256 -LiteralPath $env:OTGW_DL_FILE -ErrorAction Stop).Hash.ToLower() }" ^
        "catch { Write-Host '[ERROR] Could not calculate the SHA256 of the esptool download:' $_.Exception.Message; exit 3 };" ^
        "$e = $env:OTGW_DL_EXPECTED.ToLower();" ^
        "if ($h -ne $e) { Write-Host \"[ERROR] SHA256 mismatch:\"; Write-Host \"  expected: $e\"; Write-Host \"  actual:   $h\"; exit 3 }"
    set "_sha_err=!ERRORLEVEL!"
    set "OTGW_DL_FILE="
    set "OTGW_DL_EXPECTED="
    if !_sha_err! NEQ 0 (
        del "!ZIP_FILE!" >nul 2>&1
        goto fail_sha
    )
    echo [OK] esptool SHA256 verified

    echo [INFO] Extracting esptool...
    set "OTGW_DL_ZIP=!ZIP_FILE!"
    set "OTGW_DL_DEST=%TOOLS_DIR%"
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
        "$ProgressPreference='SilentlyContinue';" ^
        "Expand-Archive -LiteralPath $env:OTGW_DL_ZIP -DestinationPath $env:OTGW_DL_DEST -Force"
    set "OTGW_DL_ZIP="
    set "OTGW_DL_DEST="
    if !ERRORLEVEL! NEQ 0 (
        echo [ERROR] Could not extract esptool zip.
        goto fail_generic
    )

    set "FOUND_EXE="
    for /f "delims=" %%F in ('dir /b /s "%TOOLS_DIR%\esptool.exe" 2^>nul') do (
        if not defined FOUND_EXE set "FOUND_EXE=%%F"
    )
    if not defined FOUND_EXE (
        echo [ERROR] Extracted archive did not contain esptool.exe
        goto fail_generic
    )
    copy /Y "!FOUND_EXE!" "%ESPTOOL_EXE%" >nul
    del "!ZIP_FILE!" >nul 2>&1
    echo [OK] esptool installed
)

REM ---- Step 2: locate firmware and filesystem (version-aware) ---------------
call :find_highest_version "OTGW-firmware-*.ino.bin" FW_FILE
call :find_highest_version "OTGW-firmware*.littlefs.bin" FS_FILE

set "VERIFIED_FROM_RELEASE=0"
if not defined FW_FILE goto try_download
if not defined FS_FILE goto try_download
goto after_download

:try_download
echo [INFO] Release binaries not found locally - attempting auto-download.
call :download_release_binaries "%SCRIPT_DIR%"
if !ERRORLEVEL! NEQ 0 (
    echo [ERROR] Auto-download failed. Download the two .bin files of the newest v1
    echo         release from %GITHUB_RELEASES%
    echo         and place them in the same directory as this script. Do not use a
    echo         v2 release: that is for another board.
    goto fail_generic
)
REM Use exactly the files of this release, not another version next to the script.
REM They get their name after the SHA256 check; until then they end in .part, so
REM no run ever flashes an unchecked download.
set "FW_FILE="
set "FS_FILE="
for /f "tokens=2" %%A in ('findstr /C:".ino.bin" "%SCRIPT_DIR%SHA256SUMS"') do set "FW_FILE=%%A"
for /f "tokens=2" %%A in ('findstr /C:".littlefs.bin" "%SCRIPT_DIR%SHA256SUMS"') do set "FS_FILE=%%A"
if defined FW_FILE set "FW_FILE=%SCRIPT_DIR%!FW_FILE:**=!"
if defined FS_FILE set "FS_FILE=%SCRIPT_DIR%!FS_FILE:**=!"
if not defined FW_FILE (
    echo [ERROR] Firmware binary not found after download.
    goto fail_generic
)
if not defined FS_FILE (
    echo [ERROR] Filesystem binary not found after download.
    goto fail_generic
)
set "VERIFIED_FROM_RELEASE=1"

:after_download

REM ---- Step 3: SHA256 verify for auto-downloaded binaries -------------------
if "%VERIFIED_FROM_RELEASE%"=="1" (
    set "SUMS_FILE=%SCRIPT_DIR%SHA256SUMS"
    echo [INFO] Verifying release binaries against SHA256SUMS...
    call :verify_against_sums "%FW_FILE%.part" "!SUMS_FILE!"
    if !ERRORLEVEL! NEQ 0 goto fail_sha
    call :verify_against_sums "%FS_FILE%.part" "!SUMS_FILE!"
    if !ERRORLEVEL! NEQ 0 goto fail_sha
    move /Y "%FW_FILE%.part" "%FW_FILE%" >nul
    move /Y "%FS_FILE%.part" "%FS_FILE%" >nul
) else (
    echo [INFO] Using local binaries - SHA256 verification skipped.
)

for %%F in ("%FW_FILE%") do set "FW_NAME=%%~nxF"
for %%F in ("%FS_FILE%") do set "FS_NAME=%%~nxF"
call :extract_firmware_version "%FW_NAME%" FW_VER

echo [OK] Firmware:   %FW_NAME%
echo [OK] Filesystem: %FS_NAME%
echo [OK] Version:    %FW_VER%
echo [OK] Baud:       %ARG_BAUD%

REM ---- Step 4: auto-detect serial port (VID/PID-aware) ----------------------
if not "%ARG_PORT%"=="" (
    echo [OK] Port:       %ARG_PORT% (specified^)
    goto after_port_detection
)

call :detect_port ARG_PORT
call :check_port ARG_PORT
if not errorlevel 1 (
    echo [OK] Port:       !ARG_PORT! (auto-detected^)
    goto after_port_detection
)
REM Never guess: the flash erases whatever board is on the port.
set "ARG_PORT="
echo [WARN] Not sure which port is your OTGW: no known USB-serial adapter
echo        (CP210x, CH340, FTDI^) found, or more than one.
echo        If yours is missing, connect it via USB or install its driver.
echo        Serial ports on this computer:
call :list_serial_ports
echo.
set /p "ARG_PORT=Enter COM port of the OTGW (e.g. COM3), or press Enter to cancel: "
call :check_port ARG_PORT
if errorlevel 1 (
    echo [ERROR] No valid COM port given. Nothing was flashed.
    goto fail_generic
)
echo [OK] Port:       !ARG_PORT! (manual^)
:after_port_detection

REM ---- Step 5: summary ------------------------------------------------------
echo.
echo ------------------------------------------------------------
echo  Ready to flash:
echo    Firmware:   %FW_NAME%
echo    Filesystem: %FS_NAME%
echo    Version:    %FW_VER%
echo    Port:       %ARG_PORT%
echo    Baud:       %ARG_BAUD%
echo.
echo    WARNING: this erases the whole flash, including your
echo    settings and the WiFi login. Save your settings first.
echo    Then it writes the firmware and the filesystem.
echo ------------------------------------------------------------
echo.

REM ---- Step 6: confirmation -------------------------------------------------
if "%ARG_YES%"=="1" goto do_flash
choice /c yn /n /t 30 /d n /m "Continue? [y/N] (auto-cancel in 30s): "
if errorlevel 2 (
    echo [INFO] Aborted by user.
    exit /b %EXIT_OK%
)

:do_flash
REM ---- Step 7: flash --------------------------------------------------------
echo [STEP] Flashing firmware and filesystem...

"%ESPTOOL_EXE%" --chip esp8266 --port %ARG_PORT% --baud %ARG_BAUD% --before default_reset --after hard_reset write_flash --flash_mode dio -z --erase-all 0x0 "%FW_FILE%" 0x200000 "%FS_FILE%"

if !ERRORLEVEL! NEQ 0 (
    echo.
    echo [ERROR] Flash failed.
    echo         Troubleshooting tips:
    echo           - Try a different USB cable (data cable, not charge-only^)
    echo           - Install CP210x or CH340 USB-serial drivers
    echo           - Try a lower baud rate: --baud 115200
    echo           - Specify the correct port: --port COM3
    echo           - Boya flash chip ^(vendor ID 0x68^): requires --flash_mode dio ^(never qio^)
    exit /b %EXIT_GENERIC%
)

echo.
echo ============================================================
echo  Flash complete.
echo  Connect to WiFi AP "OTGW-^<MAC-address^>" and browse to
echo  http://192.168.4.1 to configure WiFi settings.
echo ============================================================
exit /b %EXIT_OK%


REM "cmd /c flash_otgw.bat" returns 0 for an exit /b inside a nested block, so
REM the steps above jump here to stop with the right exit code.
:fail_generic
exit /b %EXIT_GENERIC%
:fail_sha
exit /b %EXIT_SHA_MISMATCH%


REM ===========================================================================
REM Subroutines
REM ===========================================================================

:find_highest_version
REM %1 = glob pattern (quoted), %2 = output var name.
REM Uses PowerShell to sort matches by parsed [Version], picks the highest.
REM Only names with a version number right after OTGW-firmware count, so 2.x
REM (esp32) files are left out.
REM Searches script directory first, then build\ subdirectory as fallback.
set "OTGW_FHV_DIR=%SCRIPT_DIR%"
set "OTGW_FHV_BDIR=%SCRIPT_DIR%build"
set "OTGW_FHV_PATTERN=%~1"
for /f "usebackq delims=" %%V in (`powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$dirs = @($env:OTGW_FHV_DIR);" ^
    "if (Test-Path $env:OTGW_FHV_BDIR) { $dirs += $env:OTGW_FHV_BDIR };" ^
    "$pat=$env:OTGW_FHV_PATTERN;" ^
    "$files = $dirs | ForEach-Object { Get-ChildItem -LiteralPath $_ -Filter $pat -ErrorAction SilentlyContinue } | Where-Object { $_.Name -match '^OTGW-firmware[-.][0-9]' };" ^
    "if (-not $files) { exit 0 }" ^
    "$ranked = foreach ($f in $files) {" ^
    "  $v = $f.Name -replace '^OTGW-firmware[-.]', '' -replace '\.(ino|littlefs)\.bin$', '' -replace '[-+].*$', '';" ^
    "  $parsed = $null;" ^
    "  if ([Version]::TryParse($v, [ref]$parsed)) { [pscustomobject]@{ V = $parsed; F = $f.FullName } }" ^
    "  else { [pscustomobject]@{ V = [Version]'0.0.0'; F = $f.FullName } }" ^
    "}" ^
    "($ranked | Sort-Object -Property V -Descending | Select-Object -First 1).F"`) do (
    set "%~2=%%V"
)
set "OTGW_FHV_DIR="
set "OTGW_FHV_BDIR="
set "OTGW_FHV_PATTERN="
exit /b 0


:extract_firmware_version
REM %1 = filename (basename), %2 = output var name.
set "OTGW_EFV_NAME=%~1"
for /f "usebackq delims=" %%V in (`powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$n = $env:OTGW_EFV_NAME;" ^
    "$n -replace '^OTGW-firmware-?', '' -replace '\.(ino|littlefs)\.bin$', ''"`) do (
    set "%~2=%%V"
)
set "OTGW_EFV_NAME="
exit /b 0


:verify_against_sums
REM %1 = file path, %2 = SHA256SUMS path. Exit 0 on match, 1 on mismatch/missing.
set "OTGW_VAS_FILE=%~1"
set "OTGW_VAS_SUMS=%~2"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$file = $env:OTGW_VAS_FILE; $sums = $env:OTGW_VAS_SUMS;" ^
    "$fn = (Split-Path -Leaf $file) -replace '\.part$', '';" ^
    "$line = (Get-Content -LiteralPath $sums) | Where-Object { ($_ -split '\s+', 2)[1].TrimStart('*') -eq $fn } | Select-Object -First 1;" ^
    "if (-not $line) { Write-Host \"[ERROR] No SHA256 entry for $fn in SHA256SUMS\"; exit 1 }" ^
    "$expected = (($line -split '\s+', 2)[0]).ToLower();" ^
    "try { $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $file -ErrorAction Stop).Hash.ToLower() }" ^
    "catch { Write-Host \"[ERROR] Could not calculate the SHA256 of ${fn}:\" $_.Exception.Message; exit 1 };" ^
    "if ($expected -ne $actual) { Write-Host \"[ERROR] SHA256 mismatch for $fn\"; Write-Host \"  expected: $expected\"; Write-Host \"  actual:   $actual\"; exit 1 }" ^
    "Write-Host \"[OK] SHA256 verified: $fn\""
set "_v_err=%ERRORLEVEL%"
set "OTGW_VAS_FILE="
set "OTGW_VAS_SUMS="
exit /b %_v_err%


:list_serial_ports
REM Enumerate USB-serial ports with VID/PID and description via Get-PnpDevice.
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "Get-PnpDevice -Class Ports -PresentOnly -ErrorAction SilentlyContinue |" ^
    "ForEach-Object {" ^
    "  $name = $_.FriendlyName;" ^
    "  $port = if ($name -match '\((COM\d+)\)') { $matches[1] } else { '' };" ^
    "  $vidpid = if ($_.InstanceId -match 'VID_([0-9A-Fa-f]{4})[&+]PID_([0-9A-Fa-f]{4})') { ($matches[1] + ':' + $matches[2]).ToLower() } else { '?' };" ^
    "  if ($port) { '{0,-10} {1,-12} {2}' -f $port, $vidpid, $name }" ^
    "} | Sort-Object"
exit /b 0


:detect_port
REM %1 = output var name. Gives the port of the only adapter in USB_VID_PID_LIST.
REM With none or more than one it gives nothing: the user has to choose.
REM FTDI ports have a plus sign in their id: FTDIBUS\VID_0403+PID_6001+...
set "OTGW_DP_LIST=%USB_VID_PID_LIST%"
for /f "usebackq delims=" %%P in (`powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$allow = ($env:OTGW_DP_LIST -split ';') | ForEach-Object { $_.ToLower() };" ^
    "$ports = Get-PnpDevice -Class Ports -PresentOnly -ErrorAction SilentlyContinue |" ^
    "  ForEach-Object {" ^
    "    $name = $_.FriendlyName;" ^
    "    $port = if ($name -match '\((COM\d+)\)') { $matches[1] } else { $null };" ^
    "    $vidpid = if ($_.InstanceId -match 'VID_([0-9A-Fa-f]{4})[&+]PID_([0-9A-Fa-f]{4})') { ($matches[1] + ':' + $matches[2]).ToLower() } else { $null };" ^
    "    if ($port) { [pscustomobject]@{ Port = $port; VidPid = $vidpid } }" ^
    "  };" ^
    "$matched = @($ports | Where-Object { $_.VidPid -and ($allow -contains $_.VidPid) });" ^
    "if ($matched.Count -eq 1) { $matched[0].Port }"`) do (
    set "%~1=%%P"
)
set "OTGW_DP_LIST="
exit /b 0


:check_port
REM %1 = name of a variable. Exit 0 when it holds COM plus digits, else 1.
REM Spaces around the value are removed.
set "_cp="
for /f "tokens=1* delims=	 " %%A in ("!%~1!") do if "%%B"=="" set "_cp=%%A"
if not defined _cp exit /b 1
if /I not "!_cp:~0,3!"=="COM" exit /b 1
if "!_cp:~3!"=="" exit /b 1
set "_cp_ok=0"
for /f "tokens=1* delims=0123456789" %%A in ("x!_cp:~3!x") do if "%%A%%B"=="xx" set "_cp_ok=1"
if "!_cp_ok!"=="0" exit /b 1
set "%~1=!_cp!"
exit /b 0


:download_release_binaries
REM %1 = destination directory (absolute path).
REM Downloads SHA256SUMS and the two files it names (as .part) of the newest stable v1
REM release. A tag can be without a release, and a release can be a draft or prerelease.
echo [INFO] Looking for the newest stable 1.x release on GitHub...
set "OTGW_DL_DIR=%~1"
set "OTGW_DL_API=%GITHUB_API%"
set "OTGW_DL_WEB=%GITHUB_RELEASES%"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ProgressPreference='SilentlyContinue';" ^
    "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12;" ^
    "$dir = $env:OTGW_DL_DIR; $api = $env:OTGW_DL_API; $web = $env:OTGW_DL_WEB;" ^
    "$ask = @{ UseBasicParsing = $true; Headers = @{ 'User-Agent' = 'OTGW-Flash-Tool' }; ErrorAction = 'Stop' };" ^
    "try {" ^
    "  $what = 'the list of versions'; $url = $api + '/git/matching-refs/tags/v1'; $versions = @(); $pages = 0;" ^
    "  while ($url) {" ^
    "    $pages++; if ($pages -gt 20) { throw 'The list of versions from GitHub does not end.' };" ^
    "    $r = Invoke-WebRequest @ask -Uri $url;" ^
    "    foreach ($x in ($r.Content | ConvertFrom-Json)) { if ($x.ref -match '^refs/tags/v(1\.[0-9]+\.[0-9]+)$') { $versions += [Version]$matches[1] } };" ^
    "    $url = $null; if ([string]$r.Headers['Link'] -match '<([^>]*)>; *rel=.next') { $url = $matches[1] }" ^
    "  };" ^
    "  $tag = $null;" ^
    "  foreach ($v in ($versions | Sort-Object -Descending)) {" ^
    "    $what = 'release v' + $v;" ^
    "    try { $rel = (Invoke-WebRequest @ask -Uri ($api + '/releases/tags/v' + $v)).Content | ConvertFrom-Json }" ^
    "    catch { if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 404) { continue }; throw };" ^
    "    if (-not ($rel.draft -or $rel.prerelease)) { $tag = 'v' + $v; break }" ^
    "  };" ^
    "  if (-not $tag) { throw 'No stable 1.x release found on GitHub.' };" ^
    "  Write-Host ('[OK] Release: ' + $tag);" ^
    "  $what = 'SHA256SUMS of ' + $tag; $sums = Join-Path $dir 'SHA256SUMS';" ^
    "  Invoke-WebRequest @ask -Uri ($web + '/download/' + $tag + '/SHA256SUMS') -OutFile $sums;" ^
    "  $names = @(Get-Content -LiteralPath $sums | ForEach-Object { if ($_ -match '(OTGW-firmware[-.][0-9][0-9A-Za-z.+-]*\.(ino|littlefs)\.bin)$') { $matches[1] } });" ^
    "  if (-not ($names -like '*.ino.bin') -or -not ($names -like '*.littlefs.bin')) { throw ('Release ' + $tag + ' has no firmware or no filesystem file.') };" ^
    "  foreach ($n in $names) {" ^
    "    $what = $n; Write-Host ('[INFO] Downloading ' + $n + '...');" ^
    "    Invoke-WebRequest @ask -Uri ($web + '/download/' + $tag + '/' + $n) -OutFile (Join-Path $dir ($n + '.part'))" ^
    "  }" ^
    "} catch {" ^
    "  $e = $_.Exception; $code = 0; if ($e.Response) { $code = [int]$e.Response.StatusCode };" ^
    "  if ($code -eq 403 -or $code -eq 429) { Write-Host ('[ERROR] GitHub refused the request for ' + $what + ' (HTTP ' + $code + '). Without a login the limit is 60 requests per hour: try again in an hour.') }" ^
    "  elseif ($code) { Write-Host ('[ERROR] GitHub answered HTTP ' + $code + ' for ' + $what + '. Try again later.') }" ^
    "  elseif ($e -is [Net.WebException]) { Write-Host ('[ERROR] Could not get ' + $what + ' from GitHub. Check the internet connection. ' + $e.Message) }" ^
    "  else { Write-Host ('[ERROR] ' + $e.Message) };" ^
    "  exit 1" ^
    "}"
set "_dl_err=%ERRORLEVEL%"
set "OTGW_DL_DIR="
set "OTGW_DL_API="
set "OTGW_DL_WEB="
exit /b %_dl_err%


:parse_args
if "%~1"=="" exit /b 0
if /I "%~1"=="--port"        ( set "ARG_PORT=%~2" & shift & shift & goto parse_args )
if /I "%~1"=="--baud"        ( set "ARG_BAUD=%~2" & shift & shift & goto parse_args )
if /I "%~1"=="--yes"         ( set "ARG_YES=1"    & shift & goto parse_args )
if /I "%~1"=="-y"            ( set "ARG_YES=1"    & shift & goto parse_args )
if /I "%~1"=="--list-ports"  ( set "ARG_LIST_PORTS=1" & shift & goto parse_args )
if /I "%~1"=="--help"        ( set "ARG_HELP=1"   & exit /b 0 )
if /I "%~1"=="-h"            ( set "ARG_HELP=1"   & exit /b 0 )
echo [ERROR] Unknown argument: %~1
echo Run "flash_otgw.bat --help" for usage.
exit /b %EXIT_BAD_ARGS%


:show_help
echo NAME
echo   flash_otgw.bat - Zero-install flash tool for OTGW-firmware ^(ESP8266^)
echo.
echo SYNOPSIS
echo   flash_otgw.bat [options]
echo.
echo DESCRIPTION
echo   Flashes the firmware ^(0x0^) and filesystem ^(0x200000^) onto a Nodoshop OTGW
echo   WiFi module. Looks for the release binaries next to this script:
echo       OTGW-firmware-*.ino.bin       firmware
echo       OTGW-firmware*.littlefs.bin   filesystem
echo   If either is missing, downloads the newest stable 1.x release from GitHub
echo   and verifies SHA256 against the SHA256SUMS of that release.
echo.
echo   The serial port is auto-detected by USB VID/PID ^(CP210x, CH340, FTDI^).
echo   If none or more than one is found, the script asks for the port; pass
echo   --port to choose it up front.
echo.
echo OPTIONS
echo   --port COMx     Serial port ^(e.g. COM3, COM5^).
echo   --baud N        Override baud rate ^(default: 460800^).
echo   --yes, -y       Skip the "Continue? [y/N]" confirmation prompt.
echo   --list-ports    List detected serial ports ^(with VID/PID^) and exit.
echo   --help, -h      Show this help.
echo.
echo FIRST-RUN BEHAVIOUR
echo   Downloads esptool %ESPTOOL_VERSION% to .\tools\esptool\ ^(SHA256-verified^).
echo.
echo AFTER FLASHING
echo   Connect to WiFi AP "OTGW-^<MAC-address^>" and browse to
echo   http://192.168.4.1 to configure WiFi settings.
exit /b %EXIT_OK%
