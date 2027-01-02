/* 
***************************************************************************  
**  Program  : OTGW-firmware.ino
**  Version  : v2.1.0-beta.15
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.                                                            
***************************************************************************      
*/

/*
 *  How to install the OTGW on your nodeMCU:
 *  Read this: https://github.com/rvdbreemen/OTGW-firmware/wiki/How-to-compile-OTGW-firmware-yourself
 *  
 *  How to upload to your LittleFS?
 *  Read this: https://github.com/rvdbreemen/OTGW-firmware/wiki/Upload-files-to-LittleFS-(filesystem)
 * 
 *  How to compile this firmware?
 *  - NodeMCU v1.0
 *  - Flashsize (4MB - FS:2MB - OTA ~1019KB)
 *  - CPU frequentcy: 160MHz 
 *  - Normal defaults should work fine. 
 *  First time: Make sure to flash sketch + wifi or flash ALL contents.
 *  
 */

#include "version.h"
#include "OTGW-firmware.h"
#include "controlRevision.h"

// ADR-191: on the 4MB safeboot layout a new image stays PENDING_VERIFY until the
// health gate in loop() confirms it (safebootMarkAppValid()), so an image that
// crashes before that is rolled back to safeboot by the bootloader. Without a
// factory partition there is nothing to roll back to, so the Arduino core marks
// the image valid at startup as before. Overrides the weak core hook
// (esp32-hal-misc.c, initArduino()).
extern "C" bool verifyRollbackLater() { return safebootPartition() != nullptr; }
// ADR-373: false = the Arduino core gives the BLE data areas to the heap before setup(). BLE needs PSRAM (ADR-257).
extern "C" bool btInUse() { return platformHasPsram(); }

#define SetupDebugTln(...) ({  DebugTln(__VA_ARGS__);    })
#define SetupDebugln(...)  ({  Debugln(__VA_ARGS__);    })
#define SetupDebugTf(...)  ({  DebugTf(__VA_ARGS__);    })
#define SetupDebugf(...)   ({  Debugf(__VA_ARGS__);    })
#define SetupDebugT(...)   ({  DebugT(__VA_ARGS__);    })
#define SetupDebug(...)    ({  Debug(__VA_ARGS__);    })
#define SetupDebugFlush()  ({  DebugFlush();    })

#define ON LOW
#define OFF HIGH

DECLARE_TIMER_SEC(timerpollsensor, settings.sensors.iInterval, CATCH_UP_MISSED_TICKS);
DECLARE_TIMER_SEC(timers0counter, settings.s0.iInterval, CATCH_UP_MISSED_TICKS);

#define WIFI_PORTAL_RESET_MAGIC           0x4F544750UL  // "OTGP"
#define WIFI_PORTAL_RESET_RTC_SLOT        96            // RTC user memory slot (4-byte units)
#define WIFI_PORTAL_RESET_TRIGGER_COUNT   3
#define WIFI_PORTAL_RESET_WINDOW_MS       10000UL

struct WifiPortalResetState {
  uint32_t magic;
  uint32_t resetCount;
};

uint32_t wifiPortalResetWindowDeadline = 0;
bool wifiPortalResetWindowOpen = false;

// Last millis() timestamp of a valid OT message received from processOT().
// Updated by OTGW-Core.ino. Used by LED heartbeat to detect "no OT traffic".
uint32_t lastOTmsgMs = 0;

bool readWifiPortalResetState(WifiPortalResetState &portalState) {
  return platformRtcRead(WIFI_PORTAL_RESET_RTC_SLOT, reinterpret_cast<uint32_t*>(&portalState), sizeof(portalState));
}

bool writeWifiPortalResetState(const WifiPortalResetState &portalState) {
  return platformRtcWrite(WIFI_PORTAL_RESET_RTC_SLOT, reinterpret_cast<const uint32_t*>(&portalState), sizeof(portalState));
}

void clearWifiPortalResetState() {
  // Skip the write when the stored state is already cleared: on ESP32 this is
  // an NVS commit, and a normal boot would otherwise burn a no-op flash write
  // every cycle (platform_esp32.h: call platformRtcWrite() infrequently).
  WifiPortalResetState storedState = { 0, 0 };
  if (readWifiPortalResetState(storedState) &&
      storedState.magic == WIFI_PORTAL_RESET_MAGIC && storedState.resetCount == 0) {
    return;
  }
  WifiPortalResetState portalState = { WIFI_PORTAL_RESET_MAGIC, 0 };
  writeWifiPortalResetState(portalState);
}

// ADR-238 (supersedes ADR-043's "external resets" on the ESP32-S3): a reset-button press and a power-on both count,
// so pulling the plug three times also opens the portal and wipes the WiFi credentials (Robert, TASK-1930).
bool isPortalResetGesture() {
  return platformIsResetButtonOrPowerOn();
}

bool shouldForceWifiConfigPortal() {
  // Use 'portalState' to avoid shadowing the global 'OTGWState state' (review K1)
  WifiPortalResetState portalState = { WIFI_PORTAL_RESET_MAGIC, 0 };
  WifiPortalResetState storedState = { 0, 0 };
  if (readWifiPortalResetState(storedState) && (storedState.magic == WIFI_PORTAL_RESET_MAGIC)) {
    portalState = storedState;
  }

  bool externalReset = isPortalResetGesture();
  if (externalReset) {
    if (portalState.resetCount < 255) {
      portalState.resetCount++;
    }
  } else {
    portalState.resetCount = 0;
  }

  bool forcePortal = (portalState.resetCount >= WIFI_PORTAL_RESET_TRIGGER_COUNT);
  if (forcePortal) {
    SetupDebugTf(PSTR("Detected %u external resets -> force WiFi config portal\r\n"), (unsigned int)portalState.resetCount);
    portalState.resetCount = 0;
    wifiPortalResetWindowOpen = false;
    wifiPortalResetWindowDeadline = 0;
  } else if (portalState.resetCount > 0) {
    wifiPortalResetWindowOpen = true;
    wifiPortalResetWindowDeadline = millis() + WIFI_PORTAL_RESET_WINDOW_MS;
    SetupDebugTf(PSTR("External reset count: %u/%u (window %lu ms)\r\n"),
      (unsigned int)portalState.resetCount,
      (unsigned int)WIFI_PORTAL_RESET_TRIGGER_COUNT,
      (unsigned long)WIFI_PORTAL_RESET_WINDOW_MS);
  } else {
    wifiPortalResetWindowOpen = false;
    wifiPortalResetWindowDeadline = 0;
  }

  // Only persist when something actually changed — on a normal power-on boot
  // (no external reset, count already 0) this skips an NVS commit on ESP32.
  if (portalState.magic != storedState.magic ||
      portalState.resetCount != storedState.resetCount) {
    writeWifiPortalResetState(portalState);
  }
  return forcePortal;
}

bool wifiPortalResetWindowExpired() {
  return wifiPortalResetWindowOpen && ((int32_t)(millis() - wifiPortalResetWindowDeadline) >= 0);
}

#if HAS_RUNTIME_HW_DETECT
// ADR-127: persist the boot hardware-detection result to a capped, rolling
// LittleFS log so it can be read after the fact via FSexplorer when no
// USB/IDF console is attached. The same data goes to the console with esp_rom_printf();
// this is the durable copy. Newest entry first, oldest trimmed at the cap
// (mirrors updateRebootLog() in helperStuff.ino).
static void appendBootDetectLog()
{
  #define BOOTDETECT_FILE     "/bootdetect.log"
  #define BOOTDETECT_TMP      "/bootdetect.t.log"
  #define BOOTDETECT_LINES    30
  #define BOOTDETECT_LINE_LEN 128

  if (!LittleFSmounted) return;

  // Monotonic boot number: parse the newest existing entry (first line) and +1.
  // Self-contained — survives independently of the global reboot counter, which
  // is not updated until later in setup().
  unsigned int bootNum = 1;
  File infh = LittleFS.open(BOOTDETECT_FILE, "r");
  if (infh) {
    char first[BOOTDETECT_LINE_LEN] = {0};
    int n = infh.readBytesUntil('\n', first, sizeof(first) - 1);
    first[n] = '\0';
    unsigned int prev = 0;
    // sscanf_P does not exist on ESP32 (this code is HAS_RUNTIME_HW_DETECT /
    // combo only). PSTR() is a no-op on ESP32, so a plain format is correct here.
    // siscanf: newlib's integer-only sscanf. The firmware never calls sscanf, so
    // the 8.8 KB floating-point scanner is not linked (TASK-1639,
    // tests/test_no_float_sscanf.py).
    if (siscanf(first, PSTR("boot#%u"), &prev) == 1) bootNum = prev + 1;
    infh.close();
  }

  // Build the new detection line (mirrors the log_e console format).
  char newline[BOOTDETECT_LINE_LEN] = {0};
  snprintf_P(newline, sizeof(newline),
    PSTR("boot#%u t=%lums eMode=%d pic=%d mode=%d pro=%d RST=%d RX=%d TX=%d I2C=%d/%d\n"),
    bootNum, (unsigned long)millis(),
    (int)state.hw.eMode, isPICEnabled() ? 1 : 0, (int)settings.iBoardMode,
    (int)state.hw.bClassicPro, activePicRst(), PIN_PIC_RX, PIN_PIC_TX, activeI2cSda(), activeI2cScl());

  // Write newest-first into a temp file, then append up to LINES-1 prior lines.
  File outfh = LittleFS.open(BOOTDETECT_TMP, "w");
  if (!outfh) {
    SetupDebugln(F("*** WARN: bootdetect log: temp open failed"));
    return;
  }
  outfh.print(newline);

  File oldfh = LittleFS.open(BOOTDETECT_FILE, "r");
  if (oldfh) {
    int i = 1;
    while (oldfh.available() && (i < BOOTDETECT_LINES)) {
      char line[BOOTDETECT_LINE_LEN] = {0};
      int n = oldfh.readBytesUntil('\n', line, sizeof(line) - 1);
      line[n] = '\0';
      if (n > 3) {                 // skip empty/short lines, keep file clean
        outfh.print(line);
        outfh.print('\n');
      }
      i++;
    }
    oldfh.close();
  }
  const size_t written = outfh.position();   // bytes written; size() may lag the stdio buffer
  outfh.close();

  // TASK-1916: rename the complete temp file over the live one (no remove first: lfs_rename replaces it).
  if (!fsCommitTempFile(BOOTDETECT_TMP, BOOTDETECT_FILE, written)) {
    SetupDebugln(F("*** WARN: bootdetect log: commit failed, previous log kept"));
  }
}

// ADR-158: detect a LOLIN S3 Mini Pro in the Classic socket via its on-board
// QMI8658C 6-axis IMU. The Pro reroutes its headers (Classic I2C on 11/12, not
// the S3 Mini's 35/36), so this MUST run before the 0x26 watchdog disarm to pick
// the right Classic bus. The probe is a passive I2C read of WHO_AM_I at both
// possible addresses (SA0 strap) with a chip-id check, so a stray device on a
// non-Pro bus cannot trigger a false positive. On a plain S3 Mini those GPIOs
// carry MOSI/PIC-reset and on an OTGW32 they carry W5500 SPI — a brief probe
// there is benign (it precedes both the PIC and W5500 init).
static bool probeProImu()
{
  Wire.end();                                       // core 3.x: no silent re-pin
  Wire.begin(PIN_CLASSIC_PRO_I2C_SDA, PIN_CLASSIC_PRO_I2C_SCL);
  bool found = false;
  const uint8_t addrs[2] = { PRO_IMU_I2C_ADDR_LO, PRO_IMU_I2C_ADDR_HI };
  for (uint8_t i = 0; i < 2 && !found; i++) {
    // Zero-length presence probe first (i2c_master_probe, silent on NACK). endTransmission(false)
    // only marks a repeated start and returns 0 without touching the bus, so it cannot test the ACK (TASK-1216).
    Wire.beginTransmission(addrs[i]);
    if (Wire.endTransmission() != 0) continue;      // no ACK at this address
    Wire.beginTransmission(addrs[i]);
    Wire.write((uint8_t)PRO_IMU_WHOAMI_REG);
    if (Wire.endTransmission(false) != 0) continue;
    if (Wire.requestFrom((int)addrs[i], 1) != 1) continue;
    if (Wire.read() == PRO_IMU_WHOAMI_VALUE) found = true;
  }
  Wire.end();
  return found;
}

// ADR-127: after hardware-mode resolution the live pin map may differ from the
// pre-detection Classic default (or from the previous persisted mode). Move
// I2C, the ledc LED channels and the OLED (incl. its button pinMode) onto the
// resolved pins. All three are idempotent, so calling this when nothing
// changed is safe — boot-only cost.
static void applyResolvedComboPins()
{
  Wire.end();                                    // core 3.x: no silent re-pin
  if (boardHasI2cBus()) Wire.begin(activeI2cSda(), activeI2cScl());   // TASK-3531: never -1 (reuses the OT lines)
  reinitLedDriver();
  initOLED();                                    // re-probe 0x3C, re-pin button
}
#endif // HAS_RUNTIME_HW_DETECT

// TASK-3531, reworked in TASK-3537: the persisted board mode, mirrored in RTC memory so setup() knows it before
// LittleFS and readSettings(). The early Pro IMU probe (GPIO 11/12) and the 0x26 disarm (GPIO 35/36) run before the
// settings are read; on a DIYLESS board (boardmode 4) those pins are the OpenTherm shield lines, so a hint of 4 skips
// them. A stale hint is safe: after readSettings() setup() runs the skipped steps when the real mode is not 4.
// 0xFF = no hint (power-on, or no record yet): the early block then runs once, as it did before TASK-3531.
// NOT NVS: the first version (Preferences.begin("otgw-board") at the top of setup()) kept an OTGW32 off the network on
// the bench (.76, beta.655: silent, no AP, no panic; the same build without that early open boots). An early flash
// access has hung setup() before (TASK-1919, see LittleFS.begin() below), so the boot path has no flash access here:
// RTC_NOINIT keeps its content over a software, panic and watchdog reset and is garbage after power-on, hence the
// magic word (pattern of g_rtcRebootReason, helperStuff.ino). ADR-239: the record is outside the first 32 bytes of RTC
// slow memory (scripts/check_rtc_layout.py). Pinned by tests/test_board_hint_no_nvs_3537.py.
// [board-hint:begin]
#define BOARD_HINT_MAGIC 0x42484E54UL   // "BHNT"
// The record g_rtcBoardHint is in RtcRecords.h.
uint8_t bootBoardModeHint() {
  if (g_rtcBoardHint.magic != BOARD_HINT_MAGIC || g_rtcBoardHint.mode > 4) return 0xFF;
  return g_rtcBoardHint.mode;
}
void storeBoardModeHint(uint8_t mode) {
  if (mode > 4) { g_rtcBoardHint.magic = 0; return; }   // not a board mode: no hint
  g_rtcBoardHint.mode = mode;
  g_rtcBoardHint.magic = BOARD_HINT_MAGIC;
}
// [board-hint:end]

#if HAS_RUNTIME_HW_DETECT
// ===== TASK-3339 U2 (ADR-335): the combo hardware-mode resolution of setup(), moved as it was into ONE function with ONE call site.
// The block itself is unchanged by the move: same statements, same order. earlyI2c is the only local of setup() it reads.
// TASK-3339 U3b: WHERE it runs depends on the board, see the [boot-net-order] block in setup().
static void resolveHardwareMode(bool earlyI2c) {
  if (settings.iBoardMode == 4) {
    // DIYLESS shields on a LOLIN S3 Mini (ADR-357 item 4, TASK-3524). Same recovery as forced OT-Direct below
    // (TASK-1031): a PIC that answers means a Classic, so correct to Classic and persist. A module that is not
    // a LOLIN S3 Mini by eFuse (or an S3 Mini Pro by its IMU) never gets the DIYLESS OT lines driven: back to
    // auto, persisted, so the next boot runs the normal detection.
    // TASK-3531: the DIYLESS hint skipped the early Pro probe; run it once here, before the OT engine drives the lines.
    if (!earlyI2c) state.hw.bClassicPro = isLolinModule() && probeProImu();
    OTGWSerial.begin(9600, SERIAL_8N1, PIN_PIC_RX, PIN_PIC_TX);
    // The DIYLESS profile has no PIC; the recovery probe resets one on the Classic it may really be. TASK-3531 (Codex
    // P2): on an S3 Mini Pro that reset is GPIO40 (GPIO12 is its I2C SDA), and the binding stays for the rest of the boot.
    OTGWSerial.setResetPin(state.hw.bClassicPro ? PIN_CLASSIC_PRO_PIC_RST : PIN_PIC_RST);
    detectPIC();
    if (isPICEnabled()) {
      settings.iBoardMode = state.hw.bClassicPro ? 3 : 1;
      writeSettings(false);
      storeBoardModeHint(settings.iBoardMode);
      SetupDebugf(PSTR("Board mode: DIYLESS selected but a live PIC was found -> correcting to Original OTGW %s (iBoardMode=%d)\r\n"),
                  state.hw.bClassicPro ? "S3 Mini Pro" : "S3 Mini", (int)settings.iBoardMode);
    } else if (!isDiylessModulePossible()) {
      char model[24];
      platformModuleName(model, sizeof(model));
      settings.iBoardMode = 0;
      writeSettings(false);
      storeBoardModeHint(0);
      SetupDebugf(PSTR("Board mode: DIYLESS selected but the module is %s%s, not a LOLIN S3 Mini -> back to auto, restarting\r\n"),
                  model, state.hw.bClassicPro ? " with the S3 Mini Pro IMU" : "");
      // TASK-3531: no OT interface was started and UART0 is open on a pin that may float (ADR-125). Close it and
      // restart, so the auto detection of the next boot picks the real board at once.
      OTGWSerial.end();
      doRestart("DIYLESS board mode on a module that is not a LOLIN S3 Mini: back to auto");
    } else {
      OTGWSerial.end();          // tear down UART0 before OT-Direct (ADR-125)
      state.hw.bDiyless = true;  // TASK-3531: identity slug diyless-s3mini (ADR-357 decision 6)
      initOTDirect();
      SetupDebugln(F("Board mode: DIYLESS shields on LOLIN S3 Mini (no PIC found, OT-Direct on the DIYLESS pins)"));
    }
  } else if (settings.iBoardMode == 2) {
    // Forced OT-Direct. TASK-1031 recovery probe: since auto no longer persists 2
    // (a no-PIC auto result stays iBoardMode=0), a persisted 2 is either a
    // deliberate user force OR a legacy value stuck by the old auto-persist on a
    // board that actually has a live PIC. Probe once, a PIC present here always
    // means OT-Direct is wrong (OT-Direct needs the OTGW32 direct-OT transceiver;
    // a PIC-equipped Classic board has no such path, the PIC *is* its OT
    // interface), so correct to Classic and re-persist. A genuine OTGW32 finds no
    // PIC and stays OT-Direct. Same UART-open/probe/close shape as the auto path
    // below, so the ADR-125 floating-PIC-RX concern is handled identically (the
    // UART is torn down before initOTDirect when no PIC is found).
    OTGWSerial.begin(9600, SERIAL_8N1, PIN_PIC_RX, PIN_PIC_TX);
    OTGWSerial.setResetPin(activePicRst());
    OTGWSerial.setProgressLed(activeLed2());
    detectPIC();
    if (isPICEnabled()) {
      settings.iBoardMode = state.hw.bClassicPro ? 3 : 1;
      writeSettings(false);
      SetupDebugf(PSTR("Board mode: forced OT-Direct but a live PIC was found -> correcting to Original OTGW %s (iBoardMode=%d) -- TASK-1031 recovery\r\n"),
                  state.hw.bClassicPro ? "S3 Mini Pro" : "S3 Mini", (int)settings.iBoardMode);
    } else {
      OTGWSerial.end();          // tear down UART0 before OT-Direct (ADR-125)
      initOTDirect();
      SetupDebugln(F("Board mode: forced OT-Direct (no PIC found, OT-Direct confirmed)"));
    }
  } else {
    // The PIC UART was closed before the WiFi portal; re-open it for the probe.
    OTGWSerial.begin(9600, SERIAL_8N1, PIN_PIC_RX, PIN_PIC_TX);
    // ADR-158: bind the PIC reset / firmware-progress-LED to the live Classic
    // pin map (S3 Mini vs S3 Mini Pro) BEFORE detectPIC() drives them. The PIC
    // UART (RX/TX) is identical on both modules, so only reset+LED move.
    OTGWSerial.setResetPin(activePicRst());
    OTGWSerial.setProgressLed(activeLed2());
    if (settings.iBoardMode == 1 || settings.iBoardMode == 3) {
      SetupDebugln(F("Board mode: forced PIC"));
      detectPIC();               // sets HW_MODE_PIC, or HW_MODE_DEGRADED if dead
    } else {
      // AUTO (iBoardMode==0): FIRST-BOOT detection, then persist ONLY a positive
      // Classic verdict (TASK-949 persist-once, refined by TASK-1031 to an
      // ASYMMETRIC persist). Retry detectPIC a few times so a transient miss does
      // not mis-detect; PIC present => persist Classic (Pro=3 / regular=1 from the
      // IMU probe) and later boots take the forced path (line 348) whose
      // detectPIC() re-checks the PIC each boot. No PIC after retries => run
      // OT-Direct for this boot but do NOT persist (see below): the forced
      // OT-Direct path skips the PIC probe, so persisting a false-negative would
      // trap a live-PIC board in OT-Direct. iBoardMode is the soft setting: the
      // user can still force a mode in the settings menu.
      SetupDebugln(F("Board mode: auto, first-boot PIC detection (retried)"));
      bool picFound = false;
      for (uint8_t attempt = 0; attempt < 3 && !picFound; attempt++) {
        if (attempt) delay(60);    // let the PIC settle after the prior reset / IMU-probe transient
        detectPIC();               // resets the PIC + waits for ETX; drives only the PIC pins (benign on OTGW32)
        picFound = isPICEnabled();
      }
      if (picFound) {
        settings.iBoardMode = state.hw.bClassicPro ? 3 : 1;   // Classic: Pro (3) or S3 Mini (1)
        SetupDebugf(PSTR("Board mode: auto -> Original OTGW %s (persisting iBoardMode=%d)\r\n"),
                    state.hw.bClassicPro ? "S3 Mini Pro" : "S3 Mini", (int)settings.iBoardMode);
      } else {
        // No live PIC after retries. Run as OTGW32/OT-Direct for THIS boot, but do NOT
        // persist the negative verdict (TASK-1031): the forced OT-Direct path
        // (iBoardMode==2) skips detectPIC() entirely, so persisting a transient
        // first-boot PIC-miss would stick a live-PIC board in OT-Direct until the user
        // manually resets to Auto. Leaving iBoardMode=0 (auto) re-probes every boot
        // until a PIC is seen, then persists the positive Classic verdict. A genuine
        // OTGW32 just pays a benign PIC-NACK probe each boot.
        if (isOtgw32HardwarePossible()) {
          // OTGW32: no PIC is wired, so tear down UART0 BEFORE OT-Direct so a floating
          // PIC-RX pin can't drive an RX interrupt storm (ADR-125).
          OTGWSerial.end();
          initOTDirect();            // sets HW_MODE_OT_DIRECT for this boot only
          SetupDebugln(F("Board mode: auto -> no PIC -> OTGW32/OT-Direct (this boot; NOT persisted, re-probes next boot -- TASK-1031)"));
        } else {
          // TASK-1730: PSRAM or an S3 Mini Pro IMU means a LOLIN module in a Classic
          // socket, so this is a Classic whose PIC did not answer: leave the OTGW32
          // OT-Direct GPIOs alone (eMode stays HW_MODE_DEGRADED from detectPIC()).
          // TASK-1790: keep the PIC UART open. Its RX pin is wired to the PIC, not
          // floating, and the per-minute PR=A probe (doTaskEvery60s) can only find a
          // PIC that came up late through an open UART; its banner reply then
          // re-enables the PIC (applyPICBannerInfo) without a reboot.
          SetupDebugln(F("Board mode: auto -> no PIC on a LOLIN module (Original OTGW) -> OT-Direct not started (TASK-1730)"));
        }
      }
      // Persist ONLY a positive (Classic 1/3) verdict; a no-PIC result stays
      // iBoardMode=0 so auto-detection self-heals a transient miss on the next boot.
      if (settings.iBoardMode != 0) writeSettings(false);
    }
  }
  // The resolved mode may select the other pin map than the pre-detection
  // default (Classic): re-pin I2C, re-attach the ledc LEDs and re-init the
  // OLED (incl. its button pinMode) on the live pins.
  applyResolvedComboPins();
  // Boot-time detection result to the USB-Serial-JTAG console, next to any
  // task_wdt lines. ADR-389: esp_rom_printf() and not log_e(), which is left out
  // of the image (CORE_DEBUG_LEVEL=0). UART0 is muted, so it does not reach the PIC.
  // This is the ground-truth probe: did detection find the PIC, on which pins?
  esp_rom_printf("[combo] detect: eMode=%d picEnabled=%d boardMode=%d pro=%d (RST=%d RX=%d TX=%d I2C=%d/%d)\r\n",
                 (int)state.hw.eMode, isPICEnabled() ? 1 : 0, (int)settings.iBoardMode, (int)state.hw.bClassicPro,
                 activePicRst(), PIN_PIC_RX, PIN_PIC_TX, activeI2cSda(), activeI2cScl());
  // Durable copy of the detection result to LittleFS (/bootdetect.log),
  // readable via FSexplorer after a power cycle when no console is attached.
  appendBootDetectLog();
  // TASK-1870: IPC stack low point after the PIC probe, next to the one after full init below,
  // so a bench log shows which boot phase uses the ipc0/ipc1 stacks (ADR-225).
  // TASK-1870.1: kept in state as well, because this line prints before a telnet client can connect.
  state.heapdiag.iIpc0StackMinHwDetect = platformIpcStackHighWater("ipc0");
  state.heapdiag.iIpc1StackMinHwDetect = platformIpcStackHighWater("ipc1");
  SetupDebugf(PSTR("boot: ipc stack free min after hw detect ipc0=%ld ipc1=%ld B\r\n"),
              (long)state.heapdiag.iIpc0StackMinHwDetect, (long)state.heapdiag.iIpc1StackMinHwDetect);
}
#endif

// TASK-3339 U3b: the WiFi phase of setup(), in one function so the [boot-net-order] block can run it before or after the
// hardware-mode resolution. startWiFi() returns at once (TASK-3618): loopWifi() connects, a portal is non-blocking.
static void bootStartWiFi(bool forcePortal) {
  state.heapdiag.iBootBlkPreWifi = platformMaxFreeBlock();   // TASK-3652: before telnet exists; shown in the banner and the APIs
  startWiFi(CSTR(settings.sHostname), 240, forcePortal);
  bootHeapPhase(PSTR("setup-services"));
  if (!forcePortal) wifiCheckStoredRead();   // TASK-3339
  if (state.net.bAPFallback) {
    SetupDebugf(PSTR("WiFi: running in AP fallback mode, SSID=[%s]\r\n"), state.net.sAPSSID);
  }
}

//=====================================================================
void setup() {
  captureRebootReason();  // TASK-1447: before any path that can restart (config-portal timeout)
  captureWifiDeadRestarts();  // TASK-1450: same rule, the dead-link restart count
  captureWifiSkipPortal();    // TASK-1455: one-boot skip-portal mark of a WiFi supervisor restart
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryInstallTlsAllocator();   // TASK-2901: after the RTC captures, before any mbedTLS user (WiFi crypto, esp-tls)
#endif
  (void)*(volatile uint8_t *)g_rtcSafebootGuard;   // TASK-1918: one reference keeps the guard through --gc-sections
  platformMarkLoopTask();  // TASK-1761: setup() runs on the loop task (before WiFi starts async_tcp); off-loop OT-Direct commands go via a ring
  {
    const esp_err_t bleErr = platformReleaseBleMemory();   // ADR-373: before anything can start BLE; does nothing with PSRAM
    if (bleErr != ESP_OK && bleErr != ESP_ERR_NOT_SUPPORTED) SetupDebugf(PSTR("BLE memory not released to the heap (%d)\r\n"), (int)bleErr);
  }
  bootHeapPhase(PSTR("setup-early"));  // TASK-1339 diagnostics: windowed heap minimum over the boot path
  // TASK-1763 (b): GPIO ISR service now, before startWiFi() and before the first attachInterrupt()
  // (initOTDirect -> OpenTherm::begin): the install runs on the ipc1 stack (platform_esp32.h).
  {
    const esp_err_t gpioIsrErr = platformGpioIsrServiceInstallEarly();
    if (gpioIsrErr != ESP_OK && gpioIsrErr != ESP_ERR_INVALID_STATE) {
      SetupDebugf(PSTR("GPIO ISR service early install failed (%d); attachInterrupt() retries it\r\n"), (int)gpioIsrErr);
    }
  }

  // Serial is initialized by OTGWSerial. It resets the pic and opens serialdevice.
  // OTGWSerial.begin();//OTGW Serial device that knows about OTGW PIC
  // while (!Serial) {} //Wait for OK

#if HAS_PIC || HAS_RUNTIME_HW_DETECT
  // TASK-1217: the primary IDF console is UART0, the same UART that the
  // OTGWSerial global constructor has already opened at 9600 baud on the PIC
  // pins. Mute it before the first log line of setup() (the I2C/IMU probes
  // below log errors), so no console text reaches the PIC RX line. The console
  // keeps logging on USB-Serial-JTAG (see platformMuteUart0Console). The ROM
  // boot banner and anything logged by global constructors still go out on
  // UART0, because they run before setup().
  platformMuteUart0Console();
#endif

#if HAS_RUNTIME_HW_DETECT
  // ADR-158: decide S3 Mini vs S3 Mini Pro BEFORE the 0x26 watchdog disarm,
  // because the Pro's watchdog (and its IMU) live on a different Classic I2C bus
  // (11/12 vs 35/36). Settings are not read yet, but the IMU is a hardware fact
  // so the live probe is self-sufficient; a cached/forced iBoardMode override is
  // applied after readSettings() via the re-pin below. activeI2c*() then resolves
  // to the Pro bus when a Pro is found.
  // TASK-3531: not with a DIYLESS hint: there 11 is the Slave shield out and 35/36 the Master shield lines.
  const bool earlyI2c = (bootBoardModeHint() != 4);
  if (earlyI2c) state.hw.bClassicPro = isLolinModule() && probeProImu();   // TASK-3528: only a LOLIN can be a Pro; no probe on 11/12 elsewhere
#else
  const bool earlyI2c = true;
#endif

  // I2C must be on the board's pins BEFORE the watchdog-disarm below. On the
  // ESP8266 the Wire defaults happen to equal PIN_I2C_SDA/SCL (4/5), but on the
  // ESP32-S3 Classic they do not (35/36, or 11/12 on a Pro, vs core defaults) —
  // without this the 0x26 disarm goes out on the wrong pins and an armed
  // watchdog from the previous session can reset the board mid-WiFi-portal. On
  // the combo board (ADR-127/157) settings are not read yet, so activeI2c*()
  // resolves to the CLASSIC (or Pro, per the probe above) pins — exactly where a
  // real 0x26 lives; on an OTGW32 those pins float and the disarm is a NACKed
  // no-op. Fixed boards: PIN_I2C_SDA/SCL.
  if (earlyI2c) {
    Wire.begin(activeI2cSda(), activeI2cScl());
    WatchDogEnabled(0); // turn off watchdog
    readExtWatchdogResetFlag();   // TASK-1904: before the first feed clears it, and before the reboot log
  }

  SetupDebugln(F("\r\n[OTGW firmware - Nodoshop version]\r\n"));
  SetupDebugf(PSTR("Booting....[%s]\r\n\r\n"), _VERSION);
  SetupDebugf(PSTR("PSRAM: found=%d size=%u | BLE default %s\r\n"),
    (int)psramFound(), (unsigned)ESP.getPsramSize(), psramFound() ? "ON" : "gated (no PSRAM)");

  //setup randomseed the right way
  controlBootId = platformHardwareRandom();
  randomSeed(platformHardwareRandom()); // Hardware RNG to seed the Random PRNG

  // TASK-865.5 (ADR-123 Phase-1): create the OT-frame queue + OTGWState mutex
  // ONCE, before any OT path can enqueue a frame. doBackgroundTasks() is gated
  // on bSetupComplete, so nothing parses OT before setup() finishes, but the
  // queue/mutex must exist so the very first drain in loop() has its handles.
  setupOTConcurrency();
  graphHistoryInit();   // TASK-1296: Monitor graph history ring + mutex

  //setup the status LED
  setLed(LED1, ON);
  setLed(LED2, ON);

  LittleFSmounted = LittleFS.begin();
  if (!LittleFSmounted) LittleFSmounted = LittleFS.begin();   // TASK-4019: once more; checklittlefshash() did this after readSettings()
  // TASK-1919: drop the stale otadata entry, so a failure of this new image from here on rolls back to the
  // safeboot updater at once. Not earlier: as the first call in setup() it hung the boot inside hasSafeboot()
  // (esp_ota_get_partition_description(), a flash read; the two partition lookups before it returned), with no
  // panic and no reset; right after this mount it runs (09's markers on .61, debug builds beta.324dbg and
  // beta.324dbg2, 2026-11-15). Why the read hangs that early is not known.
  {
    char otadataMsg[120];
    safebootDropStaleOtadata(otadataMsg, sizeof(otadataMsg));
    if (otadataMsg[0]) SetupDebugf(PSTR("%s\r\n"), otadataMsg);
  }
  if (!LittleFSmounted) SetupDebugln(F("*** ERROR: LittleFS mount FAILED - running on compile-time defaults ***"));
  // ADR-298: this firmware on another partition table than it is built for (an app OTA does not rewrite the table). It
  // runs on the old filesystem; the filesystem OTA refuses images of the other table, /update names the USB migration.
  if (strcmp(partitionLayout(), partitionLayoutExpected()) != 0)
    SetupDebugf(PSTR("*** WARNING: partition table is '%s', this firmware is built for '%s': migrate once over USB (flash_otgw --migrate); no filesystem update until then ***\r\n"),
                partitionLayout(), partitionLayoutExpected());
  if (LittleFSmounted && LittleFS.exists(SETTINGS_TMP_FILE)) LittleFS.remove(SETTINGS_TMP_FILE);   // TASK-1913: a reset mid-save leaves it; it holds secrets, and the web server is not up yet
  if (LittleFSmounted && LittleFS.exists(SETTINGS_UPLOAD_FILE)) LittleFS.remove(SETTINGS_UPLOAD_FILE);   // TASK-3195: an upload that never finished
  fsOtaRtcRestoreAtBoot(LittleFSmounted);   // TASK-1774: a reset during a filesystem OTA; before readSettings()
  cacheBootFlashInfo();   // A: cache static flash/FS values once; used by /api/v2/device/info
  readSettings(true);
  bootHeapPhase(PSTR("setup-net"));
  checklittlefshash();
  loadOtSupportFiles();  // TASK-693 port: warm the in-RAM support bitmaps from prior-boot knowledge
  loadDHWWaterMeter();   // TASK-1123: restore the DHW water total before any OT frame is decoded
  loadDallasLabels();    // TASK-1912: the labels REST serves from RAM, read before the web server starts
  loadSatMarkers();      // TASK-1911: the markers REST serves from RAM too

  // Set hostname ASAP after loading settings.  WiFi.persistent(true) from a
  // previous boot lets the SDK auto-connect before startWiFi() is reached;
  // without this early call the DHCP request carries the default "ESP-XXXXXX".
  platformSetHostname(CSTR(settings.sHostname));

#if HAS_RUNTIME_HW_DETECT
  // Settings are in: the persisted board mode may point at the other pin map
  // than the pre-settings Classic default that the 0x26 disarm above used.
  // Re-pin I2C so the OLED below comes up on the right bus. ESP32 core 3.x
  // does not silently re-pin on a second begin(); end() first.
  // TASK-3531: a DIYLESS hint skipped the Pro probe and the 0x26 disarm above. When the settings say the board is not
  // DIYLESS (stale hint), run them now on the same pre-detection Classic bus, still before the WiFi portal and the
  // reboot log. Then mirror the real mode for the next boot, and never begin I2C on a board without a bus.
  if (!earlyI2c && settings.iBoardMode != 4) {
    state.hw.bClassicPro = isLolinModule() && probeProImu();
    const BoardProfile& pre = boardProfileAt(state.hw.bClassicPro ? COMBO_MAP_CLASSIC_PRO : COMBO_MAP_CLASSIC);
    Wire.end();
    Wire.begin(pre.i2cSda, pre.i2cScl);
    WatchDogEnabled(0);
    readExtWatchdogResetFlag();
  }
  storeBoardModeHint(settings.iBoardMode);
  Wire.end();
  if (boardHasI2cBus()) Wire.begin(activeI2cSda(), activeI2cScl());

  // Tear down UART0 (opened by the OTGWSerial global ctor) BEFORE the WiFi
  // portal: on an OTGW32 the PIC-RX pin floats and an RX interrupt storm can
  // starve the cooperative portal web server (ADR-125 field finding). The
  // hardware-mode block below re-opens it for the PIC probe.
  OTGWSerial.end();
#endif

  // [TASK-750] Bring up the OLED BEFORE startWiFi(): the WiFiManager config
  // portal blocks inside startWiFi(), so the boot splash and the "how to
  // connect" config screen must already be on the display by the time the
  // portal opens. I2C is already up (top of setup, before the watchdog disarm).
  initOLEDBeforeDetect();                         // TASK-1678: also finds the display on a board without a PIC

#if HAS_STATUS_PIXEL
  startStatusPixel();  // before startWiFi(): the config portal blocks setup()
#endif

  // Connect to and initialise WiFi network
  setLed(LED1, ON);
  SetupDebugln(F("Attempting to connect to WiFi network\r"));

  bool forceWifiPortal = shouldForceWifiConfigPortal();

  // ===== Hardware-mode resolution (ADR-127) and the WiFi phase: their order (TASK-3339 U3b, ADR-363) =====
  // A board that can NOT be an OTGW32 (a Classic: a LOLIN module, an S3 Mini Pro, or a persisted board mode 1/3) keeps
  // WiFi first (TASK-853): the captive portal on a fresh flash must never be blocked by the PIC probe or a starved
  // UART, and the PIC is not probed or reset before the portal (ADR-335 rejected the early PIC probe on a Classic).
  // A board that can be an OTGW32 resolves the hardware first, so the wired probe of ADR-363 can run before
  // startWiFi() (U3c). Cost on that board: the PIC probe (up to three detectPIC() tries, benign PIC-NACK) now runs
  // before the WiFi association starts; its duration is not measured yet.
  // The hardware-mode block:
  // Fixed boards: detect PIC, then init OTDirect if compiled in (unchanged).
  // Combo board: honour the MANUAL settings.iBoardMode override (1/2/3), else
  // (0=auto) PIC-probe-first EVERY boot — the PIC is the only reliable
  // discriminator; OLED/W5500 are optional on OTGW32. TASK-947: auto NEVER
  // persists its verdict into iBoardMode (that conflated auto with a user force
  // and stuck OTDirect); it re-detects each boot and defaults to OTGW32 when no
  // live PIC + no live OT bus (bench / non-production).
  // [boot-net-order:start]
#if HAS_RUNTIME_HW_DETECT
  const bool hwFirst = isOtgw32HardwarePossible();
#else
  const bool hwFirst = false;   // fixed boards: today's order
#endif
  // A persisted Classic can never become OT-Direct in this boot, so its PIC queues are created before the WiFi stack,
  // which keeps its heap layout as it was. Every other board creates them below, when the mode is known.
  if (settings.iBoardMode == 1 || settings.iBoardMode == 3) setupPICQueues();
  if (!hwFirst) bootStartWiFi(forceWifiPortal);
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (hwFirst) bootGuardBegin();   // TASK-3339: from here on a crash counts
#endif
#if HAS_RUNTIME_HW_DETECT
  resolveHardwareMode(earlyI2c);
#else
  // UART0 was muted at the top of setup() (TASK-1131, TASK-1217).
  detectPIC();
  #if HAS_DIRECT_OT
  initOTDirect();         // initialize OT-direct GPIO (OTGW32 only)
  #endif
#endif
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (hwFirst) bootGuardBoard();
#endif
  setupPICQueues();   // no-op in OT-Direct mode and when they already exist
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (hwFirst && !bootTakesWire(forceWifiPortal)) bootStartWiFi(forceWifiPortal);   // ADR-369: the cable first
#else
  if (hwFirst) bootStartWiFi(forceWifiPortal);
#endif
  // [boot-net-order:end]

  // TASK-865.17: universal human-readable boot banner for the resolved hardware
  // mode on the telnet/debug stream (all three targets). The combo's log_e above
  // only reaches the USB console; detectPIC()/initOTDirect() log their own
  // detail but not one clean resolved-mode line. The indicator must be VISIBLE,
  // not a silent guess (combo board-delta audit). Mirrors the retained MQTT
  // otgw-firmware/hardware_mode topic published from sendMQTTversioninfo().
  SetupDebugf(PSTR("Hardware mode: %S\r\n"), (PGM_P)hardwareModeName());

  //setup NTP after WiFi; startNTP() restores hostname after configTime()
  if (!state.net.bAPFallback)
    startNTP();
  blinkLED(LED1, 3, 100);
  setLed(LED1, OFF);

  startTelnet();              // start the debug port 23
#if defined(_VERSION_PRERELEASE)
  if (strstr(_SEMVER_FULL, "alpha") || strstr(_SEMVER_FULL, "beta"))
    enableDebugForPrerelease();
#endif
  startMDNS(CSTR(settings.sHostname));
  startLLMNR(CSTR(settings.sHostname));
  // TASK-1909: the reboot counter and log are written before the web server starts. An OTA filesystem
  // upload that arrives right after startWebserver() copies these files to the heap and unmounts
  // LittleFS; written after that, the new count and boot line were lost (and the write mounted the
  // partition being overwritten).
  platformResetReason(lastReset, sizeof(lastReset));
  platformResetRawCodes(lastResetRaw, sizeof(lastResetRaw));   // TASK-1904: raw per-core code next to the text
  SetupDebugf(PSTR("Last reset reason: [%s] rst:%s, external 0x26 watchdog reset: %s\r\n"), CSTR(lastReset),
              lastResetRaw, g_extWdResetAtBoot ? "yes" : "no");
  state.uptime.iRebootCount = updateRebootCount();
  updateRebootLog(lastReset);
  crashLogCacheRefresh();    // TASK-3168: the REST crash-log route serves this RAM copy (no flash read on async_tcp)
  setupFSexplorer();
  startWebserver();
  startWebSocket();          // start the WebSocket server for OT log streaming
  if (!state.net.bAPFallback)
    startMQTT();               // start the MQTT after webserver, always.
  bootHeapPhase(PSTR("setup-late"));

#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  // [TASK-751] Probe the W5500; if a wired link with an IP is present, switch to
  // Ethernet and disable WiFi. Placed after startMDNS()/startWebSocket()/startMQTT()
  // because switchToEthernet() rebinds those services to the wired interface —
  // running it earlier would double-init them. OLED was already brought up above.
  // ADR-127 / TASK-1730: probe the W5500 only on a confirmed OTGW32. The SPI probe
  // clocks GPIO12, which on a Classic PCB is the PIC reset hole, and a Classic PCB
  // has no Ethernet. "No PIC enabled" alone is not enough: a Classic whose PIC is
  // dead (board mode 1/3, HW_MODE_DEGRADED) probed it and restart-looped
  // (crashevans, beta.77, task watchdog in w5500_tsk).
  if (isConfirmedOtgw32()) initEthernet();
#endif

  { char wdReason[64]; initWatchDog(wdReason, sizeof(wdReason)); }  // setup the WatchDog
#if HAS_REMOTE_TELEMETRY
  recordingBootResume();   // TASK-1665/TASK-2984: a recording that was on at the last reboot starts again
#endif

  // One-line boot signature for field diagnostics (TASK-394 Phase 2).
  // Captured AFTER full init so heap/fragmentation reflect steady-state setup.
  logBootSignature("boot:");
  // TASK-1763: the IPC stacks' low point after the GPIO ISR install (bench evidence; the prebuilt libs give 1024 B each).
  SetupDebugf(PSTR("boot: ipc stack free min ipc0=%ld ipc1=%ld B\r\n"),
              (long)platformIpcStackHighWater("ipc0"), (long)platformIpcStackHighWater("ipc1"));

  // TASK-396: warn once if flash hardware doesn't match the 4M2M DIO build.
  // Silent on matching boards; emits one or more [flash] WARN lines otherwise.
  // Dual-target via platformFlashChipMode()/RealSize()/Size(); on ESP32 the
  // DIO-mode sub-check is automatically skipped (mode=4 = platform unknown).
  maybeWarnFlashMismatch();


  SetupDebugln(F("Setup finished!\r\n"));

  // After resetting the OTGW PIC never send anything to Serial for debug
  // and switch to telnet port 23 for debug purposed. 
  // Setup the OTGW PIC
  resetOTGW();          // reset the OTGW pic
  startPICStream();    // start port 25238
  // TASK-865.6 (ADR-123 Phase-1): hand the PIC UART to its dedicated FreeRTOS
  // task. Started AFTER resetOTGW()/detectPIC() so boot-time control I/O
  // (resetPic/find/version readout) has already run loop-side; from here the
  // task is the sole runtime owner of OTGWSerial byte I/O. No-op on an OTDirect
  // combo boot (the UART is closed there) and on a no-PIC build.
  startPICSerialTask();
  // TASK-865.13 (ADR-123 Phase-4): start the dedicated webhook sender task. It
  // owns the blocking HTTPClient send off the loop; evalWebhook() and the REST
  // test endpoint only detect+enqueue. Created once (ADR-044). A board
  // without PSRAM gets it here only when the webhook or the SAT weather fetch is
  // switched on (the settings are loaded).
  startWebhookTask();
#if HAS_REMOTE_TELEMETRY
  remoteTelemetrySetup();          // TASK-2901 PoC: off unless /telemetry.cfg enables it
#endif
  if (statshare::setup(_SEMVER_FULL) != ESP_OK) DebugTln(F("statistics: the store cannot be read; nothing is asked and nothing is sent"));   // TASK-3835
 // initSensors();        // init DS18B20 (after MQ is up! )
  applyLegacyPinDefaults();   // TASK-1698: 1.x S0/output defaults are board pins on a Classic S3
  initOutputs();
  
  WatchDogEnabled(1);   // turn on watchdog
  sendPICBootCommands();   
  //Blink LED2 to signal setup done
  setLed(LED1, OFF);
  blinkLED(LED2, 3, 100);
  setLed(LED2, OFF);
  sendMQTTuptime();
  sendMQTTversioninfo();
  if (!LittleFSmounted) sendMQTTData(F("otgw-firmware/error"), "LittleFS mount failed - running on defaults", false);
  initS0Count();        // init S0 counter
  initSensors();        // init DS18B20 (after MQ is up!)
  fsWriterBegin();      // TASK-1989: queued state-file writes off the loop task; before initSAT(), its first saver
  initSAT();            // init SAT thermostat controller
  // Clear the triple-reset portal counter: a successful setup() proves the device is healthy.
  // This prevents USB flash resets or stale RTC data from triggering the portal on next boot.
  clearWifiPortalResetState();
  triggerPICsettingsReadout();  // Start initial PIC settings discovery cycle
  bootHeapPhase(PSTR("wait-mqtt"));  // setup() done; runs until onMqttConnect
  state.heapdiag.iBootBlkSetupEnd = platformMaxFreeBlock();  // TASK-3652: the boot's layout decides device/info, read it here
  state.bSetupComplete = true; // ADR-036: allow doBackgroundTasks() to run service handlers
}
//=====================================================================

//===[ LOLIN RGB status pixel ]===

#if HAS_STATUS_PIXEL
#include <Ticker.h>

// WiFi status on the LOLIN's on-board WS2812B (TASK-1221), flashing at 1 Hz:
// RED = not connected, PURPLE = an access point is up (config portal or AP
// fallback), GREEN = connected. A Ticker (esp_timer task) drives it, because
// the WiFiManager config portal blocks setup() and loop() never runs then.
// The Ticker callback is the only writer to the pixel.
#define STATUS_PIXEL_LEVEL     40    // channel brightness 0..255
#define STATUS_PIXEL_HALF_MS   500   // on/off half period

static Ticker  statusPixelTicker;
static uint8_t statusPixelPin      = 0;
static bool    statusPixelRgbOrder = false;
static bool    statusPixelLit      = false;

static void statusPixelTick() {
  statusPixelLit = !statusPixelLit;
  uint8_t r = 0, g = 0, b = 0;
  if (statusPixelLit) {
    if (WiFi.getMode() & WIFI_MODE_AP) {
      r = STATUS_PIXEL_LEVEL;
      b = STATUS_PIXEL_LEVEL;
    } else if (WiFi.status() == WL_CONNECTED) {
      g = STATUS_PIXEL_LEVEL;
    } else {
      r = STATUS_PIXEL_LEVEL;
    }
  }
  platformPixelWrite(statusPixelPin, statusPixelRgbOrder, r, g, b);
}

// Called once from setup() before startWiFi(). Only a LOLIN module drives the
// pixel; on an OTGW32 GPIO47 is the bypass relay (TASK-3528: by eFuse, an N8R2
// OTGW32 has PSRAM too).
void startStatusPixel() {
  if (!isLolinModule()) return;
#if HAS_RUNTIME_HW_DETECT
  const bool pro = state.hw.bClassicPro;
#else
  const bool pro = false;  // the fixed Classic target maps the plain S3 Mini
#endif
  if (pro) {
    pinMode(PIN_PIXEL_PRO_POWER, OUTPUT);
    digitalWrite(PIN_PIXEL_PRO_POWER, HIGH);
    statusPixelPin      = PIN_PIXEL_PRO;
    statusPixelRgbOrder = false;
  } else {
    statusPixelPin      = PIN_PIXEL_MINI;
    statusPixelRgbOrder = true;
  }
  SetupDebugf(PSTR("Status pixel: GPIO%u (%s)\r\n"), (unsigned)statusPixelPin,
              pro ? "S3 Mini Pro" : "S3 Mini");
  statusPixelTicker.attach_ms(STATUS_PIXEL_HALF_MS, statusPixelTick);
}

// GPIO of the driven pixel for /api/v2/device/info, 0 when none is driven.
uint8_t statusPixelGpio() { return statusPixelPin; }
#endif

//===[ blink status led ]===

#if HAS_LEDC_LED
// --- ESP32-S3: PWM-dimmed LEDs via ledc ------------------------------------
// Active-LOW status LEDs (PIN_LED1/PIN_LED2 from boards.h).
// ledc output inversion: duty=0 → pin HIGH → LED off;
//                        duty=LED_BRIGHTNESS → pin briefly LOW → LED dim on.
// Same technique as OT-Thing firmware (LED_BRIGHTNESS=5, ~2% on-time).

#define LED1_LEDC_CHANNEL  0
#define LED2_LEDC_CHANNEL  1
#define LED_FREQ_HZ        5000
#define LED_RESOLUTION     8      // 8-bit: 0..255

static bool _led_state[2] = { false, false };  // index 0=LED1, 1=LED2
static bool _ledsInitDone = false;

static inline uint8_t _ledIdx(uint8_t led) { return (led == LED2) ? 1 : 0; }
// TASK-3531: a board profile without status LEDs (DIYLESS) has led1/led2 = -1, which reaches these helpers as 255.
static inline bool _ledPinValid(uint8_t led) { return led <= 48; }

static void _ensureLEDsInit() {
  if (_ledsInitDone) return;
  if (_ledPinValid(LED1)) {
    ledcAttachChannel(LED1, LED_FREQ_HZ, LED_RESOLUTION, LED1_LEDC_CHANNEL);
    ledcOutputInvert(LED1, true);   // active LOW → invert PWM
    ledcWrite(LED1, 0);
  }
  if (_ledPinValid(LED2)) {
    ledcAttachChannel(LED2, LED_FREQ_HZ, LED_RESOLUTION, LED2_LEDC_CHANNEL);
    ledcOutputInvert(LED2, true);
    ledcWrite(LED2, 0);
  }
  _ledsInitDone = true;
}

#if HAS_RUNTIME_HW_DETECT
// ADR-127: the LED driver attaches on first setLed() call — that is BEFORE
// settings/detection, so on the combo the channels may sit on the wrong
// board's pins. Detach both candidate positions and re-attach on the live map
// (LED1/LED2 resolve through activeLed*()). ledcDetach on a never-attached pin
// is a harmless no-op.
void reinitLedDriver() {
  if (!_ledsInitDone) return;
  ledcDetach(PIN_CLASSIC_LED1);
  ledcDetach(PIN_CLASSIC_LED2);
  ledcDetach(PIN_LED1);
  ledcDetach(PIN_LED2);
  _ledsInitDone = false;
  _led_state[0] = _led_state[1] = false;
  _ensureLEDsInit();
}
#endif

void setLed(uint8_t led, uint8_t status) {
  _ensureLEDsInit();
  if (!_ledPinValid(led)) return;
  bool on = (status == ON);
  _led_state[_ledIdx(led)] = on;
  ledcWrite(led, on ? LED_BRIGHTNESS : 0);
}

void blinkLEDnow(uint8_t led) {
  _ensureLEDsInit();
  if (!_ledPinValid(led)) return;
  if (settings.bLEDblink) {
    bool on = !_led_state[_ledIdx(led)];
    _led_state[_ledIdx(led)] = on;
    ledcWrite(led, on ? LED_BRIGHTNESS : 0);
  } else {
    setLed(led, OFF);
  }
}

#else  // plain digitalWrite LEDs (ESP8266) ------------------------------------

void setLed(uint8_t led, uint8_t status){
  pinMode(led, OUTPUT);
  digitalWrite(led, status);
}

void blinkLEDnow(uint8_t led){
  pinMode(led, OUTPUT);
  if (settings.bLEDblink) {
    digitalWrite(led, !digitalRead(led));
  } else setLed(led, OFF);
}

#endif  // HAS_LEDC_LED

// Zero-argument wrapper — calls LED1 variant. Defined once for both boards.
void blinkLEDnow() { blinkLEDnow(LED1); }

void blinkLED(uint8_t led, int nr, uint32_t waittime_ms){
    for (int i = nr; i>0; i--){
      blinkLEDnow(led);
      delayms(waittime_ms);
      blinkLEDnow(led);
      delayms(waittime_ms);
    }
}

//===[ cooperative delay running background tasks in ms ]===
// Previously used DECLARE_TIMER_MS, which expands to static locals: init-once
// semantics made the wait collapse to 0 ms on the first call and freeze at the
// first interval ever passed on later calls. Use a local timestamp so each call
// honours its own delay_ms parameter and millis() rollover is handled by the
// unsigned subtraction.
void delayms(unsigned long delay_ms)
{
  uint32_t start = millis();
  while ((uint32_t)(millis() - start) < delay_ms) {
    doBackgroundTasks();
  }
}

//=====================================================================

//===[ Do task every 1s ]===
void doTaskEvery1s(){
  //== do tasks ==
  state.uptime.iSeconds = platformUptimeSeconds();   // TASK-1449 (1.x TASK-1289): from the boot clock, not counted per tick
  sampleHeapWatermark();   // TASK-934: 1 Hz maxBlock min-watermark + histogram
  graphHistoryTick();      // TASK-1296: Monitor graph history slot (30 s, or 120 s with PSRAM)
  serviceRBPFlagsRepublish(); // TASK-3580: cached ID 6 values after its discovery config / a republish-all

  // LED status indicators (evaluated every 1s):
  //   No WiFi          → LED2 blinks 1x/s, LED1 off
  //   WiFi + no OT >10s → LED1 blinks 1x/s, LED2 blinks 2x/s (handled by timer500ms in loop)
  //   WiFi + OT active → LEDs off (normal operation takes over)
  {
    static bool _hbLed2    = false;
    static bool _hbLed1    = false;
    static bool _wasNoWiFi = false;
    static bool _wasNoOT   = false;

    bool noWiFi = (WiFi.status() != WL_CONNECTED);
    bool noOT   = !noWiFi &&
                  ((lastOTmsgMs == 0) || ((millis() - lastOTmsgMs) > 10000UL));

    if (noWiFi) {
      _hbLed2 = !_hbLed2;
      setLed(LED2, _hbLed2 ? ON : OFF);
      setLed(LED1, OFF);
      _wasNoWiFi = true;
    } else {
      if (_wasNoWiFi) {
        // Just got WiFi: clear LED2 so normal op can take over
        setLed(LED2, OFF);
        _wasNoWiFi = false;
      }

      if (noOT) {
        // LED1 @ 1x/s; LED2 @ 2x/s is driven by timer500ms in loop()
        _hbLed1 = !_hbLed1;
        setLed(LED1, _hbLed1 ? ON : OFF);
        _wasNoOT = true;
      } else if (_wasNoOT) {
        // OT traffic resumed: turn both indicators off
        setLed(LED1, OFF);
        setLed(LED2, OFF);
        _wasNoOT = false;
      }
    }
  }

  if (wifiPortalResetWindowExpired()) {
    SetupDebugTln(F("Reset trigger window expired, clearing pending reset count"));
    clearWifiPortalResetState();
    wifiPortalResetWindowOpen = false;
    wifiPortalResetWindowDeadline = 0;
  }
}

//===[ Do task every 3s ]===
void doTaskEvery3s(){
  //== do tasks ==

  // TASK-1137: re-evaluate OT-bus presence. processOT() evaluates it on every
  // frame, which covers a bus that is talking; this covers one that has gone
  // quiet. Without it the 30 s timeout could never fire in the case it exists
  // for, because the code that computes it only ran when a frame arrived.
  evaluateOTBusLiveness(OTBusLivenessTrigger::Tick);

  // TASK-1940 (1.x TASK-1147): PR=E every 3 minutes when the PIC temperature sensor
  // setting is on. The PR= settings cycle runs from the loop (pollPICsettingsQuery, TASK-1971).
  pollPicTempSensor();
}


//===[ Do task every 60s ]===
void doTaskEvery60s(){

  //== do tasks ==

  // TASK-1123 (ADR-176): publish the DHW water total (a no-op until a MsgID 19 sample
  // was taken on this boot), then persist it when the write-rate rule says so.
  publishDHWWaterMeter();
  saveDHWWaterMeterIfDue(millis());

  // Re-check FS/firmware hash match every 60s so the warning persists
  // even if other runtime status messages are set and cleared elsewhere.
  checklittlefshash();

  // Query gateway mode from PIC — non-blocking, queues PR=M.
  // State update + MQTT publish handled by handlePRresponse() when response arrives.
  // Only gateway firmware supports PR=M; no dependency on OT bus traffic.
  if (isPICEnabled() && isGatewayFirmware()) {
    queryOTGWgatewaymode();
  }

  // TASK-1314: return water from a wired sensor (PIC 6.6+, function R), one PR=E a minute.
  pollPicReturnSensor();

  // Probe PIC firmware version if still unknown.
  // Runs regardless of isPICEnabled() so a transient boot-probe miss can recover:
  // detectPIC() relies on a single ETX check; if that fails, this 60s retry is the
  // only automatic path to re-detect a real PIC and re-enable all PIC functions.
  // Writes through the PIC task's TX queue (bypassing the guarded command queue).
  // The reply "PR: A=OpenTherm Gateway x.x" goes to handlePRresponse(), which
  // ignores register A. The firmware callback sees the banner, and its loop-side
  // consumer applyPICBannerInfo() re-enables the PIC (bAvailable, HW_MODE_PIC) and
  // fills state.pic.sDeviceid, which stops this probe (TASK-1179).
#if HAS_PIC
  // ADR-127: on a combo running OTDirect the PIC UART is closed and the retry
  // would be pure noise forever — gate on !isOTDirectEnabled(). On the fixed
  // PIC boards isOTDirectEnabled() is compile-time false, so behaviour there
  // is unchanged.
  if (!isOTDirectEnabled() &&
      ((strcmp_P(state.pic.sDeviceid, PSTR("unknown")) == 0)
      || (strcmp_P(state.pic.sDeviceid, PSTR("no pic found")) == 0)
      || (state.pic.sDeviceid[0] == '\0'))) {
    DebugTln(F("PIC is unknown, probe pic using PR=A"));
    // TASK-865.6: route through the PIC task's TX queue (sole UART writer)
    // instead of writing OTGWSerial directly.
    static const uint8_t kProbePRA[] = { 'P','R','=','A','\r','\n' };
    enqueuePICTx(kProbePRA, sizeof(kProbePRA));
  }
#endif
  
  // Log heap statistics every minute for monitoring
  logHeapStats();

  // Hourly/daily dispatch moved to doTaskMinuteChanged (ADR-086 / TASK-350):
  // wall-clock aligned instead of boot-relative 60s drift. See that function
  // for the single call site of hourChanged/dayChanged/yearChanged.
}

// Extracted from the old hourly block so the new dispatcher reads cleanly
// (ADR-086). Preserves existing guards: bNightlyRestart + ntp.bEnable +
// uptime>3600 + NTP-synced sanity.
static void runNightlyRestartCheck() {
  if (!settings.bNightlyRestart) return;
  if (!settings.ntp.bEnable) return;
  if (state.uptime.iSeconds <= 3600) return;
  const int64_t now_sec = time(nullptr);
  if (now_sec <= 946684800) return;     // sanity: after 2000-01-01 (NTP synced)
  TimeZone myTz = timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
  ZonedDateTime myTime = ZonedDateTime::forUnixSeconds64(now_sec, myTz);
  if (myTime.hour() != settings.iRestartHour) return;
  if (restartNeedsPowerCut()) {   // TASK-3709
    DebugTln(F("Nightly restart skipped: this board only comes back after a power cut"));
    return;
  }
  DebugTf(PSTR("Nightly restart triggered at %02d:00 (uptime=%lu s)\r\n"),
          settings.iRestartHour, (unsigned long)state.uptime.iSeconds);
  doRestart("[nightly] scheduled restart");
}

//===[ Do task exactly on the minute ]===
// Single dispatcher for all sub-minute consume-on-read time-boundary helpers
// per ADR-086. The four helpers (minuteChanged + hourChanged/dayChanged/
// yearChanged) each have EXACTLY ONE call site in the firmware:
//   - minuteChanged() : main loop gate (OTGW-firmware.ino:366)
//   - hourChanged()   : this function
//   - dayChanged()    : this function
//   - yearChanged()   : this function
// Downstream consumers read the local flag, never re-call the helper.
// evaluate.py::check_time_boundary_single_caller enforces this rule.
void doTaskMinuteChanged(){
  // ADR-086: these three helpers are called here and only here. Downstream
  // consumers read the local flags below, never re-call the helper.
  // Enforced by evaluate.py::check_time_boundary_single_caller.
  const bool hourFlag = hourChanged();
  const bool dayFlag  = dayChanged();
  const bool yearFlag = yearChanged();

  // Per-minute work (unconditional).
  // WiFi reconnect is handled by loopWifi() state machine in doBackgroundTasks().
  sendtimecommand(dayFlag, yearFlag);

  // TASK-692 port (dev TASK-686): republish boiler unsupported-msgID CSV only
  // when a new id has been observed since the last publish. After boot warm-up
  // the dirty flag fires a handful of times then stays clean, so this is at
  // most one extra publish per minute and zero in steady state.
  if (getBoilerUnsupportedDirty()) {
    if (publishBoilerUnsupportedMsgids()) clearBoilerUnsupportedDirty();   // TASK-3705: refused = next minute again
  }
  if (getPicSettingsMqttDirty() && state.mqtt.bConnected && !mqttConnectPortionsBusy()) publishAllPICsettings();   // TASK-3705
  // TASK-3000: the same for the boiler/supported_msgids and thermostat/sent_msgids lists, only the one that changed.
  if (const uint8_t lists = getOtSupportListsDirty()) clearOtSupportListsDirty(publishOtSupportMsgidLists(lists));

  // Hourly consumers. New hourly tasks extend THIS block, never add a second
  // hourChanged() call elsewhere.
  if (hourFlag) {
    runNightlyRestartCheck();     // TASK-345: moved from doTaskEvery60s
    sendMQTTheapdiag();            // TASK-346: moved from doTaskEvery60s
  }

  // Daily consumers (TASK-351).
  if (dayFlag) {
    // ADR-170: unconditional daily drip republish of the retained discovery configs,
    // replacing ADR-062's automatic verify readback. The readback subscribed to a
    // node-scoped wildcard and compared a received count against an expected count;
    // a partial read (the normal outcome under a retained-config flood) was misread
    // as "configs missing" and triggered a full republish, which on the 1.x line
    // re-armed hourly and leaked heap until the device died (1.x ADR-087, 82 min).
    //
    // markAllMQTTConfigPending() only sets pending bits; loopMQTTDiscovery() drains
    // ONE id per heap-gated tick (2s healthy / 10s under pressure), so the heal is
    // bounded, self-throttling and outbound-only: no wildcard subscribe, no count,
    // no false-missing, no retry storm. The manual diagnostic verify path
    // (POST /api/v2/discovery, telnet) is deliberately left untouched.
    //
    // isNTPtimeSet() is load-bearing, not belt-and-braces: dayChanged() reads
    // time(nullptr) against a static lastday and is NOT itself NTP-guarded, so it
    // fires a second time when the clock jumps from 1970 to real time at first sync.
    // The uptime gate then skips a device that finished announcing minutes ago.
    if (settings.mqtt.bDiscoveryAutoVerify
        && settings.mqtt.bEnable
        && state.mqtt.bConnected
        && isNTPtimeSet()
        && state.uptime.iSeconds > 3600
        && !isDiscoveryVerificationActive()   // do not move the target under a manual verify
        && countPendingDiscoveryIds() == 0    // a drip is already draining; do not restart it
        && discoveryDripHeapHealthy()) {
      markSeenMQTTConfigPending();   // TASK-3579 (GH #711): only IDs this bus carried, as JIT would
      state.discovery.iLastDailyHealEpoch = (uint32_t)time(nullptr);
      DebugTln(F("[ADR-170] daily discovery re-announce: bus-seen configs queued for drip"));
    }
  }

  // Yearly consumers: SR=22 via sendtimecommand(dayFlag, yearFlag) above is the
  // only current consumer. New yearly work extends THIS block (and keeps the
  // single-caller rule for yearChanged()).
}

//===[ Do task every 5min ]===
void do5minevent(){
  sendMQTTuptime();
  sendMQTTversioninfo();
  sendMQTTstateinformation();
  // OQ3 option D (TASK-2949.11): the PIC settings are retained and published on change and on connect, not every 5 min
}

//===[ Do task every 15min — TASK-693 port ]===
// Debounced flush of /ot-thermo.json and /ot-boiler.json. The per-file dirty
// flag in OTGW-Core.ino gates the actual write, so a quiet boiler/thermostat
// causes zero filesystem writes. Ceiling: 2 writes per 15-min window per file,
// roughly 192 writes per day on a part rated 100k+ erase cycles per sector.
void do15minevent(){
  saveOtSupportFilesIfDirty();
}

static void handleEspFlashBackgroundTasks()
{
  handleDebug();              // Keep telnet debug active for monitoring
  // TASK-865.9: HTTP runs on the AsyncTCP task — no handleClient() pump needed.
  // TASK-865.10: WebSocket is serviced on the AsyncTCP task too — no handleWebSocket()
  // pump needed during flash. fwupgradestep() progress messages keep the socket warm.
#if MDNS_NEEDS_UPDATE
  MDNS.update();
#endif              // Keep MDNS active for network discovery
}

static void handlePicFlashBackgroundTasks()
{
  handleDebug();              // Keep telnet debug active for monitoring
  // TASK-865.9: HTTP runs on the AsyncTCP task — no handleClient() pump needed.
#if MDNS_NEEDS_UPDATE
  MDNS.update();
#endif              // Keep MDNS active for network discovery
#if HAS_PIC
  // TASK-865.6: the dedicated PIC task is parked during a flash; the loop-side
  // path must drive the OTGWSerial upgrade state machine. A single available()
  // poll per call ticks upgradeTick() (OTGWSerial byte-I/O short-circuits to the
  // upgrade FSM while busy()). This REPLACES the old handlePICSerial() drain.
  picSerialPumpUpgrade();
#endif
  // TASK-865.10: WebSocket runs on the AsyncTCP task — no handleWebSocket() pump
  // needed during flash. fwupgradestep() progress messages keep the socket warm.
}


// TASK-3617 (Robert, 2026-12-20): when the uplink drops, WebSocket, MQTT and webhook handling stop at once, and they
// stay silent in the AP fallback (isUplinkUp(): Ethernet or a WiFi station, never the SoftAP). The send funnels refuse
// while isUplinkUp() is false (mqttPublishRaw/sendMQTTData, wsTextAllNoThrow/hasWebSocketClients, handleMQTT's state
// machine, evalWebhook and the webhook task); this edge also ends what was already open, so nothing keeps filling the
// MQTT outbox or the /ws send queues on the heap during the outage. Reconnect: WIFI_RECONNECTED -> startWebSocket() and
// startMQTT(), or the MQTT INIT state once handleMQTT() runs again.
static uint32_t s_netLinkDrops = 0;
static void netLinkEdgeTick(bool netUp) {
  static bool s_netWasUp = false;
  if (s_netWasUp && !netUp) {
    s_netLinkDrops++;
    mqttStopOnLinkLoss();
    const uint8_t aborted = webSocketStopOnLinkLoss();
    DebugTf(PSTR("Network down: MQTT stopped, %u WebSocket connection(s) aborted, webhook paused\r\n"), (unsigned)aborted);
  }
  s_netWasUp = netUp;
}

// TASK-3696: differs when the uplink dropped, or moved to the other interface, since an earlier call. isUplinkUp()
// before and after a send misses both when the link is back in time. Read by the webhook task; switchToEthernet()
// sets eMode before it turns WiFi off, so the new mode is there before a send over WiFi can fail.
uint32_t netLinkStamp() {
  return (__atomic_load_n(&s_netLinkDrops, __ATOMIC_ACQUIRE) << 1) | (state.net.eMode == NET_ETHERNET ? 1U : 0U);
}

#if HAS_DIRECT_OT
// TASK-3521: on OT-Direct the ESP is the gateway, so the OT engine runs whether or not the network is up. Behind the
// isNetworkUp() gate a WiFi loss stopped every master frame for about 60 s (two 30 s reconnect attempts before the AP
// fallback), and with wifinoportal on until WiFi returned; the spec asks for a frame at least every 1 s + 15 % and reads
// Vlow without a valid frame for 5 s or more as a heat demand (OpenTherm v4.2 p.24, p.26-27). The callers keep the
// flash guard (no engine while an ESP or PIC flash runs) and the TCP 25238 bridge stays inside the network gate.
static void runOTDirectEngine() {
  if (!isOTDirectEnabled()) return;   // guards against a degraded init on the fixed OTGW32
  loopOTDirect();                     // OT-direct GPIO poll
  connProbe(CPROBE_POST_OTD);         // TASK-1757 AC3
}
#endif

//===[ Do the background tasks ]===
void doBackgroundTasks()
{
  feedWatchDog();               // Feed the dog before it bites!

  // ADR-036: block service handlers until setup() completes.
  // blinkLED/delayms in setup() would otherwise invoke handleMQTT() before
  // startMQTT() sets the 1350-byte buffer, and handlePICSerial() before resetOTGW().
  if (!state.bSetupComplete) return;
  // ADR-047: Non-blocking WiFi reconnect state machine.
  // Guard: skip during any flash operation (ESP or PIC).
  // During Update.write() the ESP8266 suspends flash reads, starving the WiFi
  // stack. After the write, WiFi.status() may transiently return WL_DISCONNECTED,
  // causing loopWifi() to initiate a reconnect mid-upload. If the reconnect
  // completes while the upload is still in progress, WIFI_RECONNECTED calls
  // startWebSocket()/startMQTT(), potentially tearing down the HTTP connection
  // carrying the OTA data and leaving the LittleFS partition partially written.
  if (!isFlashing()) loopWifi();
  telnetRelistenTick();       // TASK-1644: re-listen on port 23 after a disable/enable (TIME_WAIT window)
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (!isFlashing()) loopEthernet();   // W5500 link-poll + WiFi↔Ethernet failover (every 5s)
#endif

  // Check for critically low heap and attempt recovery if needed
  if (getHeapHealth() == HEAP_CRITICAL) {
    emergencyHeapRecovery();
  }
  if (!isFlashing()) loopLittleFSStatus();   // TASK-1865: LittleFS mount check / write probe off async_tcp
  connProbe(CPROBE_FS_END);   // TASK-1995: splits the background step at the LittleFS check
  if (!isFlashing()) crashLogCacheLoop();    // TASK-3168: reboot_log.txt changed through the file manager

  netLinkEdgeTick(isUplinkUp());   // TASK-3617: real uplink only, the AP fallback does not count
  if (isNetworkUp()) {
    if (state.flash.bESPactive) {
      handleEspFlashBackgroundTasks();
    } else if (state.flash.bPICactive) {
      handlePicFlashBackgroundTasks();
    } else {
      //while connected handle everything that uses network stuff
      handleDebug();
      handleOTGWstream();          // OTGW serial bridge on TCP port 25238
      connProbe(CPROBE_PRE_MQTT);   // TASK-1757 AC3
      handleMQTT();                 // MQTT transmissions
      connProbe(CPROBE_POST_MQTT);  // TASK-1757 AC3
      handleOTReplay();             // TASK-1071: fixture replay, transport-independent
      handlePICSerial();            // OTGW/PIC handling
      connProbe(CPROBE_POST_PIC);   // TASK-1757 AC3
#if HAS_DIRECT_OT
      if (isOTDirectEnabled()) handleOTDirectBridgeStream(); // OTGW32/TCP 25238 command bridge, needs the network
      runOTDirectEngine();          // TASK-3521: also runs in the network-down branch below
#endif
      // TASK-865.10: WebSocket serving moved onto the AsyncTCP service task — there
      // is no longer a per-loop library poll pump. handleWebSocket() now only does
      // periodic housekeeping (cleanupClients + 30s keepalive), so it runs on a 1s
      // timer rather than every loop turn.
      {
        DECLARE_TIMER_SEC(timerWsHousekeeping, 1, SKIP_MISSED_TICKS);
        if (DUE(timerWsHousekeeping)) handleWebSocket();
      }
      {
        DECLARE_TIMER_SEC(timerWebListener, 5, SKIP_MISSED_TICKS);
        if (DUE(timerWebListener)) handleWebserverListener();  // TASK-1130
      }
      // TASK-865.9: HTTP serving moved onto the AsyncTCP service task — there is
      // no longer a per-loop handleClient() drain. The sat-slider stall / XHR
      // latency ramp (TASK-817) is gone because every parallel socket is served
      // on the async task instead of one-per-loop-turn here.
    #if MDNS_NEEDS_UPDATE
  MDNS.update();
#endif
      loopNTP();
    }
  } else {
    // No network: the network services wait until reconnected gracefully, the OT engine does not (TASK-3521).
#if HAS_DIRECT_OT
    if (!isFlashing()) runOTDirectEngine();
#endif
  }
  yield();
  return;
}

void loop()
{
  // TASK-866/879 loop-stall detector. AsyncTCP runs on core 1
  // (CONFIG_ASYNC_TCP_RUNNING_CORE=1) where the Arduino loopTask also runs, so a
  // long synchronous section in this loop starves AsyncTCP (multi-second HTTP
  // latency) and, past the 30s loop-task TWDT, panics into a 'Boot: Task watchdog'
  // reboot. Measure the wall-clock gap between consecutive loop() entries: keep the
  // max as a banner watermark, and timestamp any gap >200ms so the preceding
  // per-section debug line names the culprit. Unsigned subtraction is millis()
  // rollover-safe.
  {
    static uint32_t s_lastLoopMs = 0;
    uint32_t nowMs = millis();
    if (s_lastLoopMs != 0) {
      uint32_t gapMs = nowMs - s_lastLoopMs;
      if (gapMs > state.heapdiag.iMaxLoopGapMs) state.heapdiag.iMaxLoopGapMs = gapMs;
      if (gapMs > 200) {
        // TASK-1989: name the slowest step between two CPROBE_* probes (tags in MQTTstuff.h) of the stalled pass
        uint8_t stepFrom = 0, stepTo = 0;
        uint32_t stepMs = 0;
        loopSlowestStep(&stepFrom, &stepTo, &stepMs);
        DebugTf(PSTR("[loop-stall] %lu ms gap, slowest step %u->%u %lu ms\r\n"),
                (unsigned long)gapMs, (unsigned)stepFrom, (unsigned)stepTo, (unsigned long)stepMs);
      }
    }
    s_lastLoopMs = nowMs;
  }


  connProbe(CPROBE_LOOP_TOP);       // TASK-1757 AC3 (no-op outside the boot connect phase)
  DECLARE_TIMER_SEC(timer1s,   1,   SKIP_MISSED_TICKS);
  DECLARE_TIMER_SEC(timer3s,   3,   SKIP_MISSED_TICKS);
  DECLARE_TIMER_MS(timer500ms, 500, SKIP_MISSED_TICKS);
  DECLARE_TIMER_SEC(timer60s, 60, CATCH_UP_MISSED_TICKS);
  DECLARE_TIMER_MIN(timer5min, 5, CATCH_UP_MISSED_TICKS, 30000, 60000);  // 30-60s jitter desyncs from timer60s so the 5-min + 60s publishes don't fire together (heap spike); port of 1.x 7199e158
  DECLARE_TIMER_MIN(timer15min, 15, CATCH_UP_MISSED_TICKS);  // TASK-693 port

  // ADR-191 health gate: 30 s after boot with loop() still running, the image
  // confirms itself so the bootloader keeps it. Short on purpose: a power cut
  // inside the window rolls back to safeboot, which is recoverable over WiFi.
  static bool s_appConfirmed = false;
  if (!s_appConfirmed && millis() > 30000UL) {
    safebootMarkAppValid();
    s_appConfirmed = true;
  }
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  bootGuardTick();   // TASK-3339: 120 s of uptime clear the crash count
#endif

  if (!isFlashing()) {
    // Only run these tasks when NOT flashing firmware (ESP or PIC)
    if (DUE(timerFlushSettings))      flushSettings();  // coalesced settings write + service restarts
    if (DUE(timerpollsensor))         pollSensors();    // poll the temperature sensors connected to 2wire gpio pin
    if (DUE(timers0counter))          sendS0Counters(); // poll the s0 counter connected to gpio pin when due
    if (DUE(timer15min))              do15minevent();   // TASK-693 port: persist /ot-thermo.json + /ot-boiler.json
    if (DUE(timer5min))               do5minevent();
    if (DUE(timer60s))                doTaskEvery60s();
    if (DUE(timer3s))                 doTaskEvery3s();
    if (DUE(timer1s))                 doTaskEvery1s();
    handleCommandQueue();             // TASK-1571: PIC command queue, paced by the PIC's echo (not by a timer)
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryLoop();            // TASK-2901 poc.23: flash writes the telemetry task (PSRAM stack) hands over
#endif
    if (statshare::loop(_SEMVER_FULL) != ESP_OK) DebugTln(F("statistics: the store cannot be written; the old answer stays"));   // TASK-3835
    connProbe(CPROBE_TIMERS);         // TASK-1757 AC3
    if (DUE(timer500ms)) {
      // LED2 fast blink (2x/s) when WiFi is up but no OT traffic for >10s
      bool noOT = (WiFi.status() == WL_CONNECTED) &&
                  ((lastOTmsgMs == 0) || ((millis() - lastOTmsgMs) > 10000UL));
      if (noOT) {
        static bool _led2Fast = false;
        _led2Fast = !_led2Fast;
        setLed(LED2, _led2Fast ? ON : OFF);
      }
    }
    if (minuteChanged())              doTaskMinuteChanged(); //ADR-086: sole minuteChanged() caller; hour/day/year dispatch lives inside
    loopMQTTStatsPacer();             // TASK-2004: the hourly stats, one per >= 100 ms
    loopMQTTDiscovery();              // async MQTT discovery drip (self-timed, one config per 1 s normal / 10 s slow)
#if defined(_VERSION_PRERELEASE)
    restGateLogTick();                // TASK-3104: the REST gate sampler line, 1 Hz while restlog = 1
#endif
    pollPICsettingsQuery();           // TASK-1971: PR= settings cycle, >= 3 s apart, right after a drip tick when deferred
    connProbe(CPROBE_DISCOVERY);      // TASK-1757 AC3
    runTopicCleanupStep();            // ADR-106: drain stale-mode discovery topics after bUseLegacyOtTopics toggle
    evalOutputs();                    // when the bits change, the output gpio bit will follow
    evalWebhook();                    // when the trigger bit changes, fire the webhook
    satControlLoop();                 // SAT thermostat control loop (timer-guarded internally)
    connProbe(CPROBE_SAT);            // TASK-1757 AC3
    satBLELoop();                     // BLE temperature sensor scan (timer-guarded, Task #20). TASK-742: no-op stub on ESP8266.
    weatherLoop();                    // Weather data fetch (timer-guarded, Task #50)
#if HAS_PIC
    handlePendingUpgrade();           // Check if we need to start an upgrade
    handlePendingPicHttp();           // TASK-865.14: run deferred PIC update-check/refresh outbound HTTP off the AsyncTCP task
#endif
    loopOLED();                       // OLED display refresh and button handling (no-op if no OLED detected)
    connProbe(CPROBE_APP_END);        // TASK-1757 AC3
  }

  doBackgroundTasks();              // run background tasks
  connProbe(CPROBE_BG_END);         // TASK-1757 AC3
  sampleHeapDip();                  // TASK-1673: who holds memory at the lowest free heap
#if defined(_VERSION_PRERELEASE)
  heapHoldTick();                   // TASK-2026: the 'H' bench hook (prerelease builds only)
#endif
  bootHeapConnectTraceTick();       // TASK-1757: connect-window heap trace (boot only, no-op otherwise)
  satTakeoverHeapTraceTick();       // TASK-2019: prints the SAT takeover heap trace 5 s after it was armed (no-op otherwise)

  // TASK-865.5 (ADR-123 Phase-1): consume OT frames produced this iteration.
  // handlePICSerial()/loopOTDirect() ran inside doBackgroundTasks() and enqueued
  // frames; drain them HERE (loop() proper) — never inside doBackgroundTasks(),
  // which re-enters via doAutoConfigure's file-reading loop and could nest the
  // OTStateLock. processOT() runs from loop() context (not a task) in Phase 1.
  handlePendingMQTTRepublish();     // TASK-1176: apply a REST-queued republish reset before these frames
  handlePendingDHWWaterMeterReset(); // TASK-1123: apply a REST- or MQTT-queued DHW water total reset before these frames
  drainOTFrameQueue();
  connProbe(CPROBE_OTFRAMES);       // TASK-1757 AC3

  // TASK-396: heap watermark tick + deferred-reboot gate. The watermark runs
  // every loop so slow leaks are visible in the minHeap field of the boot
  // signature on the next reboot. The deferred-reboot check re-uses the
  // existing isFlashing() guard so we never reset mid-OTA. When a callback
  // (e.g. OTA success handler) or timer (nightly restart) has set the pending
  // flag, the actual reset fires here — OUTSIDE the callback context so any
  // pending HTTP response bytes have already left the socket.
  rebootHeapWatermarkTick();
  if (isRebootPending() && !isFlashing()) performDeferredReboot();
}



/***************************************************************************
*
* This program is free software: you can redistribute it and/or modify
* it under the terms of the GNU General Public License as published by
* the Free Software Foundation, either version 3 of the License, or
* (at your option) any later version.
*
* This program is distributed in the hope that it will be useful,
* but WITHOUT ANY WARRANTY; without even the implied warranty of
* MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
* GNU General Public License for more details.
*
* You should have received a copy of the GNU General Public License
* along with this program. If not, see <https://www.gnu.org/licenses/>.
* 
****************************************************************************
*/
