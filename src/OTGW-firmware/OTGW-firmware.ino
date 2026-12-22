/* 
***************************************************************************  
**  Program  : OTGW-firmware.ino
**  Version  : v1.8.0-beta.3
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  TERMS OF USE: MIT License. See bottom of file.                                                            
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

bool readWifiPortalResetState(WifiPortalResetState &portalState) {
  return ESP.rtcUserMemoryRead(WIFI_PORTAL_RESET_RTC_SLOT, reinterpret_cast<uint32_t*>(&portalState), sizeof(portalState));
}

bool writeWifiPortalResetState(const WifiPortalResetState &portalState) {
  return ESP.rtcUserMemoryWrite(WIFI_PORTAL_RESET_RTC_SLOT, const_cast<uint32_t*>(reinterpret_cast<const uint32_t*>(&portalState)), sizeof(portalState));
}

void clearWifiPortalResetState() {
  WifiPortalResetState portalState = { WIFI_PORTAL_RESET_MAGIC, 0 };
  writeWifiPortalResetState(portalState);
}

bool isExternalSystemReset() {
  rst_info *resetInfo = ESP.getResetInfoPtr();
  return (resetInfo != nullptr) && (resetInfo->reason == REASON_EXT_SYS_RST);
}

bool shouldForceWifiConfigPortal() {
  // Use 'portalState' to avoid shadowing the global 'OTGWState state' (review K1)
  WifiPortalResetState portalState = { WIFI_PORTAL_RESET_MAGIC, 0 };
  WifiPortalResetState storedState = { 0, 0 };
  if (readWifiPortalResetState(storedState) && (storedState.magic == WIFI_PORTAL_RESET_MAGIC)) {
    portalState = storedState;
  }

  bool externalReset = isExternalSystemReset();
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

  writeWifiPortalResetState(portalState);
  return forcePortal;
}

bool wifiPortalResetWindowExpired() {
  return wifiPortalResetWindowOpen && ((int32_t)(millis() - wifiPortalResetWindowDeadline) >= 0);
}

//=====================================================================
void setup() {

 
  // Serial is initialized by OTGWSerial. It resets the pic and opens serialdevice.
  // OTGWSerial.begin();//OTGW Serial device that knows about OTGW PIC
  // while (!Serial) {} //Wait for OK
  WatchDogEnabled(0); // turn off watchdog

  // Take the RTC records left by the previous restart before anything in this
  // boot can restart again (startWiFi's config-portal timeout does).
  captureRebootReason();        // TASK-1247
  captureWifiDeadRestarts();    // TASK-1248

  // Ignore DHCP-supplied NTP servers (option 42). lwIP2 is built with
  // LWIP_DHCP_GET_NTP_SRV=1, so every DHCP renewal would push the router's
  // NTP server into the SDK SNTP module - leaking heap on routers that send
  // option 42 (Pi-hole, some D-Link). We run our own NTP via startNTP().
  // Must run before the persistent-WiFi auto-connect completes DHCP.
  sntp_servermode_dhcp(0);

  SetupDebugln(F("\r\n[OTGW firmware - Nodoshop version]\r\n"));
  SetupDebugf(PSTR("Booting....[%s]\r\n\r\n"), _VERSION);
  
  detectPIC();

  //setup randomseed the right way
  randomSeed(RANDOM_REG32); //This is 8266 HWRNG used to seed the Random PRNG: Read more: https://config9.com/arduino/getting-a-truly-random-number-in-arduino/
 
  //setup the status LED
  setLed(LED1, ON);
  setLed(LED2, ON);

  LittleFSmounted = LittleFS.begin();
  if (!LittleFSmounted) SetupDebugln(F("*** ERROR: LittleFS mount FAILED - running on compile-time defaults ***"));
  cacheBootFlashInfo();   // A: cache static flash/FS values once; used by /api/v2/device/info
  readSettings(true);
  checklittlefshash();
  loadOtSupportFiles();  // TASK-688: warm the in-RAM support bitmaps from prior-boot knowledge

  // Set hostname ASAP after loading settings. startWiFi() sets it again before
  // it connects, and turns the SDK auto-connect off (TASK-1301).
  WiFi.hostname(CSTR(settings.sHostname));

  // Connect to and initialise WiFi network
  setLed(LED1, ON);
  SetupDebugln(F("Attempting to connect to WiFi network\r"));

  bool forceWifiPortal = shouldForceWifiConfigPortal();
  startWiFi(CSTR(settings.sHostname), 240, forceWifiPortal);  // timeout 240 seconds

  //setup NTP after WiFi; startNTP() restores hostname after configTime()
  startNTP();
  blinkLED(LED1, 3, 100);
  setLed(LED1, OFF);

  startTelnet();              // start the debug port 23
  startMDNS(CSTR(settings.sHostname));
  startLLMNR(CSTR(settings.sHostname));
  setupFSexplorer();
  startWebserver();
  startWebSocket();          // start the WebSocket server for OT log streaming
  startMQTT();               // start the MQTT after webserver, always.
 
  { char wdReason[64]; initWatchDog(wdReason, sizeof(wdReason)); }  // setup the WatchDog
  strlcpy(lastReset, ESP.getResetReason().c_str(), sizeof(lastReset));
  SetupDebugf(PSTR("Last reset reason: [%s]\r\n"), CSTR(lastReset));
  state.uptime.iRebootCount = updateRebootCount();
  updateRebootLog(lastReset);

  // One-line boot signature for field diagnostics (TASK-395, port from 2.0.0
  // TASK-394 Phase 2). Captured AFTER full init so heap/fragmentation reflect
  // steady-state setup.
  logBootSignature("boot:");

  // TASK-396: warn once if flash hardware doesn't match the 4M2M DIO build.
  // Silent on matching boards; emits one or more [flash] WARN lines otherwise.
  maybeWarnFlashMismatch();

  SetupDebugln(F("Setup finished!\r\n"));

  // After resetting the OTGW PIC never send anything to Serial for debug
  // and switch to telnet port 23 for debug purposed. 
  // Setup the OTGW PIC
  resetOTGW();          // reset the OTGW pic
  startOTGWstream();    // start port 25238 
 // initSensors();        // init DS18B20 (after MQ is up! )
  initOutputs();
  
  WatchDogEnabled(1);   // turn on watchdog
  // Boot commands are no longer sent here; doTaskEvery1s() sends them once the
  // PIC has identified itself. Sending from setup() would defeat the diagnose
  // gate inside sendOTGWbootcmd(), because no banner has been read at this
  // point and firmwareType() is still FIRMWARE_UNKNOWN (TASK-1121).
  //Blink LED2 to signal setup done
  setLed(LED1, OFF);
  blinkLED(LED2, 3, 100);
  setLed(LED2, OFF);
  sendMQTTuptime();
  sendMQTTversioninfo();
  if (!LittleFSmounted) sendMQTTData(F("otgw-firmware/error"), "LittleFS mount failed - running on defaults", false);
  initS0Count();        // init S0 counter
  initSensors();        // init DS18B20 (after MQ is up!)
  // Clear the triple-reset portal counter: a successful setup() proves the device is healthy.
  // This prevents USB flash resets or stale RTC data from triggering the portal on next boot.
  clearWifiPortalResetState();
  triggerPICsettingsReadout();  // Start initial PIC settings discovery cycle
  state.bSetupComplete = true; // ADR-036: allow doBackgroundTasks() to run service handlers
}
//=====================================================================


//===[ Do task every 1s ]===
void doTaskEvery1s(){
  //== do tasks ==
  handleOTGWqueue(); //just check if there are commands to retry
  serviceRBPFlagsRepublish(); // TASK-3476: cached ID 6 values after its discovery config / HA birth
  // Seconds since boot from the clock. A tick counter here missed the time
  // setup() spends waiting for WiFi and every skipped tick (TASK-1289).
  state.uptime.iSeconds = (uint32_t)(micros64() / 1000000ULL);
  static uint8_t loopSeconds = 0;   // seconds of loop time, for the gate below
  if (loopSeconds < 255) loopSeconds++;

  // Configured boot commands, sent once, deferred out of setup() (TASK-1121).
  // sendOTGWbootcmd() skips a diagnose PIC, whose menu reads GW=1 as the five
  // keystrokes G, W, =, 1 and CR. That gate needs a firmware type to test, and
  // setup() has none: detectPIC() stops at the bootloader's ETX, before the
  // application banner, and nothing reads the port again until this loop runs,
  // so firmwareType() there is still FIRMWARE_UNKNOWN. handleOTGW() drains the
  // banner from the receive buffer within the first ticks. The three-second cap
  // keeps a PIC that never sends a banner from losing its boot commands. It
  // counts loop time, not uptime: setup() alone takes longer than three seconds.
  static bool bBootCommandsSent = false;
  if (!bBootCommandsSent
      && (OTGWSerial.firmwareType() != FIRMWARE_UNKNOWN || loopSeconds >= 3)) {
    bBootCommandsSent = true;
    sendOTGWbootcmd();
  }

#if HEAP_ONSET_DIAG
  // TASK-1037 diagnostic: per-second heap sampling in the onset window only.
  // No-op outside the window and compiled out entirely in production builds.
  if (state.uptime.iSeconds >= HEAP_ONSET_FROM_S && state.uptime.iSeconds <= HEAP_ONSET_TO_S) {
    logHeapStats();
  }
#endif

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

  // TASK-1135: re-evaluate OT-bus presence. processOT() evaluates it on every
  // frame, which covers a bus that is talking; this covers one that has gone
  // quiet. Without it the 30 s timeout could never fire in the case it exists
  // for, because the code that computes it only ran when a frame arrived.
  // Must stay ABOVE the picSettingsCycleActive early-return below.
  evaluateOTBusLiveness(false);

  // TASK-1147: PR=E every 3 minutes when the PIC temperature sensor setting is on.
  // Also above the picSettingsCycleActive early-return, which ends after boot.
  pollPicTempSensor();

  if (!picSettingsCycleActive) return;
  queryNextPICsetting();
}


//===[ Do task every 60s ]===
void doTaskEvery60s(){

  //== do tasks ==

  // TASK-1091: republish the cumulative DHW water total, so a restarted Home
  // Assistant refills the entity without waiting for a draw. No-op until a
  // MsgID 19 frame has actually decoded.
  publishDHWWaterMeter();

  // Re-check FS/firmware hash match every 60s so the warning persists
  // even if other runtime status messages are set and cleared elsewhere.
  checklittlefshash();

  // Query gateway mode from PIC — non-blocking, queues PR=M.
  // State update + MQTT publish handled by handlePRresponse() when response arrives.
  // Only gateway firmware supports PR=M; no dependency on OT bus traffic.
  if (isPICEnabled() && isGatewayFirmware()) {
    queryOTGWgatewaymode();
  }

  // Probe PIC firmware version if still unknown.
  // Runs regardless of isPICEnabled() so a transient boot-probe miss can recover:
  // detectPIC() relies on a single ETX check; if that fails, this 60s retry is the
  // only automatic path to re-detect a real PIC and re-enable all PIC functions.
  // Writes directly to serial (bypassing the guarded command queue).
  // Banner response in processOT() sets state.pic.bAvailable = true on success.
  //
  // Deliberately NOT gated on firmware type, unlike sendOTGWbootcmd() (TASK-1121).
  // On a diagnose PIC these five bytes would be menu input, but this only runs
  // while the device id is unknown, and an unknown device id means an unknown
  // firmware type too: firmwareType() is FIRMWARE_UNKNOWN, so a FIRMWARE_DIAG
  // test would never fire here and would add a gate that cannot trigger. Testing
  // the other way, refusing unless the PIC is known to be a gateway, would
  // disable the only automatic path back from a failed boot probe and strand the
  // device with all PIC functions off. Probing an unidentified PIC is worth one
  // stray line in a menu that a reset clears.
  if ((strcmp_P(state.pic.sDeviceid, PSTR("unknown")) == 0)
      || (strcmp_P(state.pic.sDeviceid, PSTR("no pic found")) == 0)
      || (state.pic.sDeviceid[0] == '\0')) {
    DebugTln(F("PIC is unknown, probe pic using PR=A"));
    OTGWSerial.write("PR=A\r\n");
    OTGWSerial.flush();
  }
  
  // Log heap statistics every minute for monitoring
  logHeapStats();

  // Hourly/daily dispatch moved to doTaskMinuteChanged (ADR-064 / TASK-350):
  // wall-clock aligned instead of boot-relative 60s drift. See that function
  // for the single call site of hourChanged/dayChanged/yearChanged.
}

// Extracted from the old hourly block so the new dispatcher reads cleanly
// (ADR-064). Preserves existing guards: bNightlyRestart + ntp.bEnable +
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
  DebugTf(PSTR("Nightly restart triggered at %02d:00 (uptime=%lu s)\r\n"),
          settings.iRestartHour, (unsigned long)state.uptime.iSeconds);
  doRestart("[nightly] scheduled restart");
}

//===[ Do task exactly on the minute ]===
// Single dispatcher for all sub-minute consume-on-read time-boundary helpers
// per ADR-064. The four helpers (minuteChanged + hourChanged/dayChanged/
// yearChanged) each have EXACTLY ONE call site in the firmware:
//   - minuteChanged() : main loop gate (OTGW-firmware.ino:366)
//   - hourChanged()   : this function
//   - dayChanged()    : this function
//   - yearChanged()   : this function
// Downstream consumers read the local flag, never re-call the helper.
// evaluate.py::check_time_boundary_single_caller enforces this rule.
void doTaskMinuteChanged(){
  // ADR-064: these three helpers are called here and only here. Downstream
  // consumers read the local flags below, never re-call the helper.
  // Enforced by evaluate.py::check_time_boundary_single_caller.
  const bool hourFlag = hourChanged();
  const bool dayFlag  = dayChanged();
  const bool yearFlag = yearChanged();

  // Per-minute work (unconditional).
  // WiFi reconnect is handled by loopWifi() state machine in doBackgroundTasks().
  sendtimecommand(dayFlag, yearFlag);

  // TASK-686: republish boiler unsupported-msgID CSV only when a new id has been
  // observed since the last publish. After boot warm-up the dirty flag fires a
  // handful of times then stays clean, so this is at most one extra publish per
  // minute and zero in steady state.
  if (getBoilerUnsupportedDirty()) {
    publishBoilerUnsupportedMsgids();
    clearBoilerUnsupportedDirty();
  }

  // Hourly consumers. New hourly tasks extend THIS block, never add a second
  // hourChanged() call elsewhere.
  if (hourFlag) {
    runNightlyRestartCheck();     // TASK-345: moved from doTaskEvery60s
    sendMQTTheapdiag();            // TASK-346: moved from doTaskEvery60s
  }

  // Daily consumers (TASK-351).
  if (dayFlag) {
    // TASK-1048: unconditional daily drip republish of retained discovery configs
    // as auto-heal. Replaces the discovery-verify readback (wildcard subscribe +
    // count), which mis-counted retained configs under the reduced PubSubClient
    // buffer, falsely declared configs missing, and triggered a runaway
    // republish+hourly-retry loop that leaked heap to death (~82 min in the field).
    // markAllMQTTConfigPending() only sets pending bits; loopMQTTDiscovery() drains
    // one ID per heap-gated tick, so the daily heal is bounded and self-throttling.
    // Guards: opted in, MQTT up, not already dripping, healthy max block.
    if (settings.mqtt.bDiscoveryAutoVerify
        && state.mqtt.bConnected
        && countPendingDiscoveryIds() == 0
        && ESP.getMaxFreeBlockSize() >= 8000) {
      markSeenMQTTConfigPending();   // TASK-3475: not the IDs this bus never carried (GH #711)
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
  publishOverrideStates();   // ADR-082: surface active gateway overrides on MQTT/HA
  publishAllPICsettings();  // Re-publish cached PIC settings every 5 min
}

//===[ Do task every 15min — TASK-688 ]===
// Debounced flush of /ot-thermo.json and /ot-boiler.json. The per-file dirty
// flag in OTGW-Core.ino gates the actual write, so a quiet boiler/thermostat
// causes zero filesystem writes. Ceiling: 2 writes per 15-min window per file,
// roughly 192 writes per day on a part rated 100k+ erase cycles per sector.
void do15minevent(){
  saveOtSupportFilesIfDirty();
}

static void handleEspFlashBackgroundTasks()
{
  debugTelnet.loop();         // Process new connections and disconnections
  OTGWstream.loop();          // Keep OTGWstream clients alive during flash
  handleDebug();              // Keep telnet debug active for monitoring
  httpServer.handleClient();  // MUST continue - processes upload chunks
  MDNS.update();              // Keep MDNS active for network discovery
  handleWebSocket();          // Keep WebSocket service responsive during flash
}

//===[ Do the background tasks ]===
void doBackgroundTasks()
{
  feedWatchDog();               // Feed the dog before it bites!

  // ADR-036: block service handlers until setup() completes.
  // blinkLED/delayms in setup() would otherwise invoke handleMQTT() before
  // startMQTT() sets the 1350-byte buffer, and handleOTGW() before resetOTGW().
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

  // Check for critically low heap and attempt recovery if needed
  if (getHeapHealth() == HEAP_CRITICAL) {
    emergencyHeapRecovery();
  }
  // Re-arm the OTGWstream listener if recovery stopped it (deferred until HEALTHY).
  serviceDeferredStreamRearm();

  if (WiFi.status() == WL_CONNECTED) {
    if (state.flash.bESPactive) {
      handleEspFlashBackgroundTasks();
    } else if (state.flash.bPICactive) {
      handlePicFlashBackgroundTasks();
    } else {
      //while connected handle everything that uses network stuff
      debugTelnet.loop();
      handleDebug();
      handleMQTT();
      handleOTGW();
      // After handleOTGW(), GH #715: loop() sends text that got no new bytes for 20 ms. The bytes that
      // waited in the serial buffer during a slow pass must be added first, or a line is cut in two.
      OTGWstream.loop();
      handleWebSocket();
      // Gate steady-state HTTP serving on heap fragmentation (TASK-841): under heavy
      // browser/dashboard load the webserver fragments the heap until a later alloc
      // faults. Skip serving while maxBlock is too low so the heap can coalesce; clients
      // retry. Flash-upload handlers (handleEsp/PicFlashBackgroundTasks) are NOT gated.
      // TASK-1039: when the gate is shut, still release pending connections. handleClient()
      // is the only thing that frees them, so withholding it alone makes the gate hold
      // itself shut; the reaper does that release without running any handler or allocating.
      if (canServeHttp()) httpServer.handleClient();
      else                reapPendingHttpConnections();
      MDNS.update();
      loopNTP();
    }
  } //otherwise, just wait until reconnected gracefully
  // Cap the cooperative loop rate. A bare yield() lets loop() spin unbounded,
  // which under sustained decode + MQTT + WS/HTTP load fragments the heap (the
  // largest free block collapses while total free still looks fine -> allocation
  // fails -> reboot). delay(1) caps the loop at ~1 kHz and yields to the SDK
  // (WiFi/LWIP) internally. This is the field-proven pre-TASK-651 behaviour
  // (stable through beta.13). A bench A/B under synthetic boiler load (sim replay
  // + MQTT) confirmed delay(1) holds the largest-block margin where bare yield()
  // reboots, at no real throughput cost under realistic mixed load.
  // See TASK-901 (1.6.x heap-fragmentation regression, bisected to TASK-651).
  delay(1);
  return;
}

void loop()
{
  DECLARE_TIMER_SEC(timer1s, 1, SKIP_MISSED_TICKS);
  DECLARE_TIMER_SEC(timer3s, 3, SKIP_MISSED_TICKS);
  DECLARE_TIMER_SEC(timer60s, 60, CATCH_UP_MISSED_TICKS);
  DECLARE_TIMER_MIN(timer5min, 5, CATCH_UP_MISSED_TICKS, 30000, 60000);
  DECLARE_TIMER_MIN(timer15min, 15, CATCH_UP_MISSED_TICKS);  // TASK-688

  if (!isFlashing()) {
    // Only run these tasks when NOT flashing firmware (ESP or PIC)
    if (DUE(timerFlushSettings))      flushSettings();  // coalesced settings write + service restarts
    if (DUE(timerpollsensor))         pollSensors();    // poll the temperature sensors connected to 2wire gpio pin
    if (DUE(timers0counter))          sendS0Counters(); // poll the s0 counter connected to gpio pin when due
    if (DUE(timer15min))              do15minevent();   // TASK-688: persist /ot-thermo.json + /ot-boiler.json
    if (DUE(timer5min))               do5minevent();
    if (DUE(timer60s))                doTaskEvery60s();
    if (DUE(timer3s))                 doTaskEvery3s();
    if (DUE(timer1s))                 doTaskEvery1s();
    if (minuteChanged())              doTaskMinuteChanged(); //ADR-064: sole minuteChanged() caller; hour/day/year dispatch lives inside
    loopMQTTDiscovery();
    evalOutputs();
    evalWebhook();
    handlePendingUpgrade();
  }

  doBackgroundTasks();              // run background tasks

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
* Permission is hereby granted, free of charge, to any person obtaining a
* copy of this software and associated documentation files (the
* "Software"), to deal in the Software without restriction, including
* without limitation the rights to use, copy, modify, merge, publish,
* distribute, sublicense, and/or sell copies of the Software, and to permit
* persons to whom the Software is furnished to do so, subject to the
* following conditions:
*
* The above copyright notice and this permission notice shall be included
* in all copies or substantial portions of the Software.
*
* THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
* OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
* MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
* IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
* CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT
* OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR
* THE USE OR OTHER DEALINGS IN THE SOFTWARE.
* 
****************************************************************************
*/
