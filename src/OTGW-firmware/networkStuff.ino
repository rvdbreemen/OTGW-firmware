/*
***************************************************************************
**  Program  : networkStuff.ino
**  Version  : v2.0.0-beta.1027
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**     based on Framework ESP8266 from Willem Aandewiel
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.
***************************************************************************
**
**  Implementation of WiFi, mDNS, LLMNR, Telnet, and NTP helpers.
**  Declarations live in networkStuff.h (included via OTGW-firmware.h).
*/

//=====[ Variable Definitions ]================================================
// Declared extern in networkStuff.h — defined here exactly once.

NtpStatus_t NtpStatus  = TIME_NOTSET;
time_t      NtpLastSync = 0;
// Note: sDhcpHostnameFixed and the platformRestartDHCP() call sites it guarded
// were removed (TASK-432, ported from dev). Calling the SDK's DHCP client
// stop/start while the station is connected takes DHCP ownership away from the
// SDK, so subsequent setAutoReconnect()-driven reassociations no longer auto-
// restart DHCP. The result was "associates but no IP after reboot" reported
// against dev's 1.5.0-beta+d40c2f6. The same call shape existed here on 2.0.0
// in three sites (startWiFi catch-all, WIFI_RECONNECTED, startNTP) and is now
// removed across the board. Hostname propagation still happens via
// platformSetHostname() before WiFi.begin(); the SDK manages DHCP autonomously.

// Debug telnet instance (port 23). SimpleTelnet replaces ESPTelnet for debug output.
// Port is fixed in the constructor; begin() needs no port argument.
AsyncSimpleTelnet<1> debugTelnet(23);

// TASK-865.9 (ADR-123 Phase 3): the synchronous WebServer moved to
// ESPAsyncWebServer. The async server runs every handler on the AsyncTCP
// service task (no loop() handleClient() polling). seq10 (WebSocket) and
// seq11 (OTA) attach to this same instance.
AsyncWebServer          server(WEB_HTTP_PORT);
OTGWUpdateServer        httpUpdater(true);

// Per-request context for the async bridge (webServerCompat.h). Single point
// of definition (ADR-044). Safe as file-static because ESPAsyncWebServer
// serializes all handlers on the one async_tcp task.
AsyncWebServerRequest*  currentRequest  = nullptr;
RestBufferedResponse*   g_restStream    = nullptr;
uint8_t                 g_restSizeClass = 0;     // TASK-1736: REST_SIZE_NONE
uint16_t                g_restSizeCap   = 0;
bool                    g_responseSent  = false;
bool                    g_restSlotHeld  = false;
WebPendingHeaders       g_pendingHeaders{};

FSInfo LittleFSinfo;
std::atomic<bool> LittleFSmounted{false};   // TASK-1995: also written by the fsWriter task (write probe, mount check)
bool   LittleFSsimFilePresent = false;     // TASK-1899: /otgw_simulation.log exists (refreshed on the loop task)
bool   LittleFSupdateIncomplete = false;   // TASK-1899: FS_UPDATE_INCOMPLETE_FILE exists (refreshed on the loop task)

//=====[ WiFi ]================================================================

// TASK-1446 record begin
// WiFi station link record (TASK-1446 telnet banner, TASK-1444 device/info; GH #682;
// port of the 1.x outage record). The driver raises STA_CONNECTED/STA_DISCONNECTED on
// the Arduino network event task, concurrently with the loop task (log drain) and the
// async_tcp task (telnet banner, device/info). The callbacks only write the record
// under g_wifiLinkMux: no logging, no allocation, no String. wifiLinkEventsLog() logs
// from loopWifi(); readers take a copy under the lock and format outside it.
//
// One outage runs from the first disconnect event after a connect until the next
// connect; the driver repeats the event (e.g. 201 NO_AP_FOUND) while it retries, so
// those count as events of the same outage. A disconnect that the firmware causes
// itself (Ethernet takeover, AP retry timeout, dead-link forced reconnect) is
// marked through wifiLinkMarkSelf() right before the call: the drop is recorded with
// its cause but not counted in iOutages. The mark only applies to a drop that starts
// while the link is up, and every disconnect or connect event clears it, so it can
// never land on a later field outage.
static portMUX_TYPE   g_wifiLinkMux            = portMUX_INITIALIZER_UNLOCKED;
static WifiLinkRecord g_wifiLink;                               // guarded by g_wifiLinkMux
static WifiSelfCause  g_wifiSelfPending        = WIFI_SELF_NONE;  // guarded
static bool           g_wifiDropLogPending     = false;           // guarded
static bool           g_wifiJoinLogPending     = false;           // guarded
static bool           g_wifiLinkEventsBegun    = false;           // loop task only

void wifiFormatBssid(char *buf, size_t size, const uint8_t *b)
{
  snprintf_P(buf, size, PSTR("%02X:%02X:%02X:%02X:%02X:%02X"), b[0], b[1], b[2], b[3], b[4], b[5]);
}

// arduino-esp32 3.3.5 names the wifi_err_reason_t codes itself (STA.cpp); it returns ""
// for a code it does not know (e.g. 209..212).
const char *wifiReasonName(uint8_t reason)
{
  const char *name = WiFi.disconnectReasonName((wifi_err_reason_t)reason);
  return (name && name[0]) ? name : "?";
}

static const char *wifiSelfCauseName(WifiSelfCause cause)
{
  switch (cause) {
    case WIFI_SELF_ETHERNET:  return "Ethernet takeover";
    case WIFI_SELF_AP_RETRY:  return "AP retry timeout";
    case WIFI_SELF_DEAD_LINK: return "dead-link check";
    case WIFI_SELF_NONE:      break;
  }
  return "";
}

static void wifiLinkOnConnected(const uint8_t *bssid, uint8_t channel, uint32_t now)
{
  portENTER_CRITICAL(&g_wifiLinkMux);
  memcpy(g_wifiLink.joinedBssid, bssid, sizeof(g_wifiLink.joinedBssid));
  g_wifiLink.iJoinedChannel = channel;
  g_wifiLink.bJoinSeen      = true;
  if (!g_wifiLink.bLinkUp && g_wifiLink.bDropValid) g_wifiLink.iDropDurationMs = now - g_wifiLink.iDropStartMs;
  g_wifiLink.bLinkUp        = true;
  g_wifiSelfPending         = WIFI_SELF_NONE;
  g_wifiJoinLogPending      = true;
  portEXIT_CRITICAL(&g_wifiLinkMux);
}

static void wifiLinkOnDisconnected(const uint8_t *bssid, uint8_t reason, uint32_t now)
{
  portENTER_CRITICAL(&g_wifiLinkMux);
  const WifiSelfCause self = g_wifiSelfPending;
  g_wifiSelfPending = WIFI_SELF_NONE;
  g_wifiLink.iDisconnectEvents++;
  if (g_wifiLink.bLinkUp) {   // first event after a connect: a new drop starts
    g_wifiLink.bLinkUp          = false;
    if (self == WIFI_SELF_NONE) g_wifiLink.iOutages++;
    g_wifiLink.bDropValid       = true;
    g_wifiLink.iDropFirstReason = reason;
    memcpy(g_wifiLink.dropBssid, bssid, sizeof(g_wifiLink.dropBssid));
    g_wifiLink.iDropChannel     = g_wifiLink.iJoinedChannel;
    g_wifiLink.iDropEvents      = 0;
    g_wifiLink.iDropStartMs     = now;
    g_wifiLink.iDropDurationMs  = 0;
    g_wifiLink.eDropSelf        = self;
    g_wifiDropLogPending        = true;
  }
  if (g_wifiLink.bDropValid) {
    g_wifiLink.iDropEvents++;
    g_wifiLink.iDropLastReason = reason;
  }
  portEXIT_CRITICAL(&g_wifiLinkMux);
}

// Network event task. Plain function pointer (WiFiEventSysCb): no std::function.
static void onWifiLinkEvent(arduino_event_t *ev)
{
  if (!ev) return;
  const uint32_t now = millis();
  if (ev->event_id == ARDUINO_EVENT_WIFI_STA_CONNECTED) {
    wifiLinkOnConnected(ev->event_info.wifi_sta_connected.bssid, ev->event_info.wifi_sta_connected.channel, now);
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryEvNet(0, (int8_t)WiFi.RSSI(), (uint32_t)WiFi.localIP());   // TASK-1473
#endif
  } else if (ev->event_id == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
    wifiLinkOnDisconnected(ev->event_info.wifi_sta_disconnected.bssid, ev->event_info.wifi_sta_disconnected.reason, now);
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryEvNet(1, (int8_t)ev->event_info.wifi_sta_disconnected.rssi, ev->event_info.wifi_sta_disconnected.reason);   // TASK-1473: ip = reason
#endif
  }
}

// Called from startWiFi() right after WiFi.mode(WIFI_STA); registers once.
static void wifiLinkEventsBegin()
{
  if (g_wifiLinkEventsBegun) return;
  g_wifiLinkEventsBegun = true;
  WiFi.onEvent(onWifiLinkEvent, ARDUINO_EVENT_WIFI_STA_CONNECTED);
  WiFi.onEvent(onWifiLinkEvent, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
}

void wifiLinkMarkSelf(WifiSelfCause cause)
{
  portENTER_CRITICAL(&g_wifiLinkMux);
  if (g_wifiLink.bLinkUp) g_wifiSelfPending = cause;   // a running outage is never relabelled
  portEXIT_CRITICAL(&g_wifiLinkMux);
}

void wifiLinkSnapshot(WifiLinkRecord *out)
{
  if (!out) return;
  portENTER_CRITICAL(&g_wifiLinkMux);
  *out = g_wifiLink;
  portEXIT_CRITICAL(&g_wifiLinkMux);
}

// Called from loopWifi() on every pass, before the Ethernet early return, so a drop
// recorded before or during an Ethernet takeover is still logged.
static void wifiLinkEventsLog()
{
  WifiLinkRecord r;
  portENTER_CRITICAL(&g_wifiLinkMux);
  r = g_wifiLink;
  const bool dropLog = g_wifiDropLogPending;
  const bool joinLog = g_wifiJoinLogPending;
  g_wifiDropLogPending = false;
  g_wifiJoinLogPending = false;
  portEXIT_CRITICAL(&g_wifiLinkMux);

  char bssid[18];
  if (dropLog) {
    wifiFormatBssid(bssid, sizeof(bssid), r.dropBssid);
    DebugTf(PSTR("WiFi: link lost, reason %u %s, AP %s ch %u%s%s%s\r\n"),
            (unsigned)r.iDropFirstReason, wifiReasonName(r.iDropFirstReason), bssid, (unsigned)r.iDropChannel,
            r.eDropSelf != WIFI_SELF_NONE ? " (self: " : "", wifiSelfCauseName(r.eDropSelf),
            r.eDropSelf != WIFI_SELF_NONE ? ")" : "");
  }
  if (joinLog) {
    wifiFormatBssid(bssid, sizeof(bssid), r.joinedBssid);
    if (!r.bDropValid) {
      DebugTf(PSTR("WiFi: joined AP %s ch %u\r\n"), bssid, (unsigned)r.iJoinedChannel);
    } else {
      DebugTf(PSTR("WiFi: joined AP %s ch %u after %lu s, %lu disconnect event(s), last reason %u %s\r\n"),
              bssid, (unsigned)r.iJoinedChannel, (unsigned long)(r.iDropDurationMs / 1000),
              (unsigned long)r.iDropEvents, (unsigned)r.iDropLastReason, wifiReasonName(r.iDropLastReason));
    }
  }
  // The boot association can complete before wifiLinkEventsBegin() registers the
  // callbacks; take the joined AP from the driver then.
  if (!r.bJoinSeen && WiFi.status() == WL_CONNECTED) {
    uint8_t b[6];
    const bool haveBssid = (WiFi.BSSID(b) != nullptr);
    const uint8_t ch = (uint8_t)WiFi.channel();
    portENTER_CRITICAL(&g_wifiLinkMux);
    if (!g_wifiLink.bJoinSeen) {
      if (haveBssid) memcpy(g_wifiLink.joinedBssid, b, sizeof(g_wifiLink.joinedBssid));
      g_wifiLink.iJoinedChannel = ch;
      g_wifiLink.bJoinSeen      = true;
      g_wifiLink.bLinkUp        = true;
    }
    portEXIT_CRITICAL(&g_wifiLinkMux);
  }
}

// Two telnet banner lines, each its own _debugPrintf_P (256-byte buffer).
static void printWifiLinkBanner()
{
  WifiLinkRecord r;
  wifiLinkSnapshot(&r);
  const uint32_t now = millis();
  char bssid[18];
  wifiFormatBssid(bssid, sizeof(bssid), r.joinedBssid);
  _debugPrintf_P(PSTR("  Link : AP %s ch %u%s   outages %lu   disconnect events %lu\r\n"),
    bssid, (unsigned)r.iJoinedChannel, r.bLinkUp ? "" : " (down)",
    (unsigned long)r.iOutages, (unsigned long)r.iDisconnectEvents);
  if (!r.bDropValid) {
    debugTelnet.println(F("  Drop : none since boot"));
    return;
  }
  char down[16];
  if (r.bLinkUp) snprintf_P(down, sizeof(down), PSTR("%lu s"), (unsigned long)(r.iDropDurationMs / 1000));
  else           strlcpy(down, "ongoing", sizeof(down));
  wifiFormatBssid(bssid, sizeof(bssid), r.dropBssid);
  _debugPrintf_P(PSTR("  Drop : %lu s ago, down %s, reason %u %s (last %u %s, %lu events), AP %s ch %u%s%s\r\n"),
    (unsigned long)((now - r.iDropStartMs) / 1000), down,
    (unsigned)r.iDropFirstReason, wifiReasonName(r.iDropFirstReason),
    (unsigned)r.iDropLastReason, wifiReasonName(r.iDropLastReason),
    (unsigned long)r.iDropEvents, bssid, (unsigned)r.iDropChannel,
    r.eDropSelf != WIFI_SELF_NONE ? ", self: " : "", wifiSelfCauseName(r.eDropSelf));
}
// TASK-1446 record end

//gets called when WiFiManager enters configuration mode
static void configModeCallback(WiFiManager *myWiFiManager)
{
  DebugTln(F("\nEntered config mode"));   // not the network name: startWiFi() has just printed what may be recorded of it (TASK-3720)
  DebugTf(PSTR("IP address: %s\r\n"), WiFi.softAPIP().toString().c_str());
  DebugTln(F("Entered config mode\r"));
  DebugTln(WiFi.softAPIP().toString());
  // [TASK-750] Paint the "how to connect" screen on the OLED while the (blocking)
  // WiFiManager config portal is open. The portal AP is open, so no password.
  // oledShowConfigMode is a no-op when no OLED was detected at runtime.
  char oledUrl[28];
  snprintf_P(oledUrl, sizeof(oledUrl), PSTR("http://%s/"), WiFi.softAPIP().toString().c_str());
  oledShowConfigMode(myWiFiManager->getConfigPortalSSID().c_str(), nullptr, oledUrl);
} // configModeCallback()

// TASK-3628: WiFi credentials are stored. Set in startWiFi() and kept, because the radio is off while the wire is in use.
static bool s_wifiRadioStopped = false;   // TASK-3718, see wifiRadioOff()
static bool wifiCredsStored = false;
bool wifiNetworkStored() { return wifiCredsStored; }   // TASK-3791: device/info, the same answer that the check of the cable uses

// Erases the stored WiFi network, on WiFi, with the own access point open and on the cable. True when it is erased.
// TASK-3759: WiFi stays on. Switching it off destroys the station object while received data still points to it: that
// was the crash after "clear WiFi". The erase is refused while the station connects and on a stopped radio (TASK-3718).
bool resetWiFiSettings(void)
{
  if (state.net.eMode == NET_ETHERNET) wifiLinkMarkSelf(WIFI_SELF_ETHERNET);   // not a field outage: the unit runs on the cable
  WiFi.setAutoReconnect(false);   // else a reconnect can write the old network back
  wifiRadioOn();
  if (!(WiFi.getMode() & WIFI_STA)) WiFi.enableSTA(true);
  delay(500);                     // the start event of the radio, and the last answer to the browser
  for (uint8_t i = 0; i < 5; i++) {
    if (WiFi.disconnect(false, true)) {
      wifiCredsStored = false;   // TASK-3485: not every board restarts after this; at a lost cable the setup portal has to open
      return true;
    }
    delay(200);
  }
  DebugTln(F("WiFi: the stored network was NOT erased"));
  return false;
}

// TASK-1455: skip-portal mark, defined with the WiFi state machine below.
static bool wifiSkipPortalDecide(bool wifiConnected, bool wifiSaved, bool forcePortal);

// TASK-3618: boot hand-over to loopWifi(). startWiFi() starts the association with the saved network and returns at
// once; loopWifi() picks it up in WIFI_CONNECTING with a fresh 30 s attempt timer.
// TASK-3485: WIFI_PENDING_START asks loopWifi() to run startWiFi() itself first.
enum : uint8_t { WIFI_PENDING_NONE = 0, WIFI_PENDING_ATTEMPT = 1, WIFI_PENDING_START = 2 };
static uint8_t wifiBootConnectPending = WIFI_PENDING_NONE;
// TASK-3618: the non-blocking WiFiManager config portal (no saved credentials). Created in startWiFi(), serviced
// and ended by loopWifiPortal(); nullptr while no portal runs.
static WiFiManager* s_wifiPortal = nullptr;

// TASK-3724: switchToWiFi() has just started a connect attempt. loopWifi() takes it over as after a boot, with a fresh
// attempt timer and retry counter. Without this it went on in the state it had before the cable took over: after an
// earlier outage that is AP_FALLBACK, and then the access point never opened again.
void wifiStartFreshAttempt() {
  wifiBootConnectPending = WIFI_PENDING_ATTEMPT;
}

// TASK-3485 (ADR-363 point 2): the cable is gone and no WiFi is stored, so there is nothing to connect to: loopWifi() opens the
// setup portal. Not from here: one pass later MQTT and the WebSockets have ended (netLinkEdgeTick()) and the dead-link check
// has left the wire. Returns false when a network is stored; the caller then connects to it. TASK-3339: after a boot on the
// cable WiFi never ran, so then startWiFi() does it, also with a stored network.
bool wifiStartPortalInstead() {
  if (wifiCredsStored && wifiBootConnectPending != WIFI_PENDING_START) return false;
  wifiRadioOn();   // now, not at the 5 s timer of loopWifi(): that one only repeats a start that failed
  wifiBootConnectPending = WIFI_PENDING_START;
  return true;
}

// TASK-3339: this boot runs on the cable and startWiFi() is skipped. loopWifi() returns before it looks at the pending word as
// long as the wire is in use, so the word waits for a lost cable. The dead-link check needs to know now whether WiFi is stored.
// The radio counts as stopped: then a first start of the driver that fails is tried again every 5 s (loopWifi()).
void wifiNotStartedAtBoot() {
  wifiCredsStored        = platformWifiStored();
  wifiBootConnectPending = WIFI_PENDING_START;
  s_wifiRadioStopped     = true;
}

// platformWifiStored() reads a record of the closed WiFi driver. A boot that does start WiFi compares the two answers; the
// telnet banner reports a difference, because nobody is on telnet during the boot.
static bool wifiStoreMisread = false;
void wifiCheckStoredRead() { wifiStoreMisread = platformWifiStored() != wifiCredsStored; }

// TASK-3725: closes the setup portal and leaves the radio alone. Deleting the object closes its web server and its DNS
// server; handleWebserverListener() then binds our web server to port 80, after up to 2 minutes when the portal page
// was still open (its closed connections hold the port, FSexplorer.ino). Not stopConfigPortal(): that switches the
// access point on again, waits 1 s and leaves WiFi on. After Exit it would also use the web server that the
// portal has freed already (TASK-3711).
static void closeWifiPortal() {
  delete s_wifiPortal;
  s_wifiPortal = nullptr;
  WiFi.scanDelete();   // the scan results of the portal page belong to the core
  wifiCredsStored = platformWifiStoredInDriver();   // TASK-3791: a network typed on the page is stored before it is joined
}

// Switches the WiFi radio off on a unit that keeps running. The caller starts mDNS again when WiFi is off.
// TASK-3723: WIFI_OFF destroys the station and access point objects, but mDNS keeps its pointers to them (mdns 1.9.1,
// s_esp_netifs) and uses them again when the access point opens or WiFi gets an address: the unit can crash. So mDNS
// ends first, while the objects still exist (its own clean-up uses them too), and before the disconnect event.
//
// TASK-3718: the radio stops, but the WiFi driver and its station object stay (platformWifiRadioStop()). WIFI_OFF
// destroyed that object while a connection (remote telemetry, MQTT, web server, webhook) could still hold received
// data that points to it; reading or closing that connection afterwards could crash the unit. The driver's memory
// stays in use on the cable. An open access point goes first, because only WIFI_OFF used to remove it.

void wifiRadioOff() {
  if (s_wifiPortal != nullptr) {
    closeWifiPortal();
    DebugTln(F("WiFi: config portal closed, WiFi goes off"));
  }
  MDNS.end();
  if (WiFi.getMode() & WIFI_AP) WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  if (WiFi.getMode() == WIFI_OFF) return;   // WiFi was never started: nothing to stop
  if (platformWifiRadioStop()) s_wifiRadioStopped = true;
  else DebugTln(F("WiFi: the radio did not stop, the station stays disconnected"));
}

// TASK-3718: after wifiRadioOff() the mode still reads station, so WiFi.mode(WIFI_STA) does not start the radio.
// Call this after WiFi.mode() wherever WiFi is used again. Returns true when it started a stopped radio; a start that
// fails is tried again at the next call.
bool wifiRadioOn() {
  if (!s_wifiRadioStopped) return false;
  // TASK-3339: after a start on the cable the driver does not exist yet, and mode() makes it. As long as the radio did not start
  // the mode reads off, so mode() does the whole start again. The second branch is for a radio that wifiRadioOff() stopped.
  if (!(WiFi.getMode() == WIFI_OFF ? WiFi.mode(WIFI_STA) : platformWifiRadioStart())) { DebugTln(F("WiFi: the radio did not start")); return false; }
  s_wifiRadioStopped = false;
  return true;
}

// TASK-725 (port of TASK-548): apply the static IP of the settings.
// Empty sStaticIp = DHCP (default) → leave OS DHCP mode unchanged.
void applyWifiStaticIp()
{
  if (settings.wifi.sStaticIp[0] != '\0') {
    IPAddress ip, gw, sn, dns1, dns2;
    if (ip.fromString(settings.wifi.sStaticIp) &&
        sn.fromString(settings.wifi.sSubnet)   &&
        gw.fromString(settings.wifi.sGateway)) {
      if (settings.wifi.sDns1[0] != '\0') dns1.fromString(settings.wifi.sDns1);
      if (settings.wifi.sDns2[0] != '\0') dns2.fromString(settings.wifi.sDns2);
      WiFi.config(ip, gw, sn, dns1, dns2);
      DebugTf(PSTR("WiFi static IP: %s / %s gw %s\r\n"),
              settings.wifi.sStaticIp, settings.wifi.sSubnet, settings.wifi.sGateway);
    } else {
      DebugTln(F("WiFi static IP: parse error — falling back to DHCP"));
    }
  }
}

static void loopWifiPortal() {
  if (s_wifiPortal == nullptr) return;
  if (s_wifiPortal->process()) {
    if (restartNeedsPowerCut()) {
      // TASK-3709: no software restart on this board. process() has closed the portal, its web server and its AP before
      // it returns true, so only delete it here: stopConfigPortal() would use the freed server. loopWifi() takes the
      // connection over as after a boot and starts the services; handleWebserverListener() binds port 80 within 5 s.
      closeWifiPortal();
      applyWifiStaticIp();   // the portal switched the station off, which drops the static IP: it joined with DHCP
      WiFi.setAutoReconnect(true);   // startWiFi() returned before these two when it started the portal
      WiFi.persistent(true);
      wifiBootConnectPending = WIFI_PENDING_ATTEMPT;
      DebugTln(F("WiFi: configured through the config portal, going on without a restart"));
      return;
    }
    // Credentials saved and the network joined. Restart into the normal boot path: the services start against the
    // new network and our web server takes port 80 back (the portal's server holds it until then).
    DebugTln(F("WiFi: configured through the config portal, restarting to join the network"));
    doRestart("WiFi: configured through the config portal");
  } else if (!s_wifiPortal->getConfigPortalActive()) {
    // TASK-3711: "Exit" on the portal page. process() has closed the portal and its access point, so nothing is left to
    // reach the unit with. Do what a boot does: open the portal again, or connect when a network was saved meanwhile.
    closeWifiPortal();
    DebugTln(F("WiFi: config portal closed with Exit, starting WiFi as at boot"));
    startWiFi(CSTR(settings.sHostname), 240);
  }
}

//===========================================================================================
void startWiFi(const char* hostname, int timeOut, bool forcePortal)
{
  if (s_wifiPortal != nullptr) {   // TASK-3618: a second call (telnet debug menu) while the portal runs
    DebugTln(F("WiFi: config portal is running, startWiFi() skipped"));
    return;
  }
  WiFi.mode(WIFI_STA); // explicitly set mode, esp defaults to STA+AP
  wifiLinkEventsBegin();   // TASK-1446: WiFi link record (reason, AP, outages)
  wifiRadioOn();       // TASK-3718: a radio stopped for the cable does not start on the mode call

  // Keep DHCP-supplied NTP servers (option 42) out of SNTP: we run our own NTP
  // in startNTP(). lwIP already rejects them by default on this framework; the
  // call pins that default (TASK-1052). It sits under WiFi.mode() because that
  // call brings the TCP/IP stack up. See platformIgnoreDhcpNtp().
  platformIgnoreDhcpNtp();

  // TASK-1397: scan all channels and join the strongest AP of the SSID. Set here,
  // before the WiFiManager portal can call WiFi.begin(ssid, ...) itself.
  platformWifiPreferStrongestAp();

  applyWifiStaticIp();   // before any connect attempt

  WiFiManager* manageWiFi = new WiFiManager();   // TASK-3618: a running portal outlives startWiFi()
  uint32_t lTime = millis();
  char thisAP[33];
  // Full 6-byte MAC with colons to match the 1.x.x captive-portal naming scheme
  // (e.g. "OTGW-A4:CF:12:21:B4:F8"). Sourced from the eFuse MAC, which is always
  // valid — WiFi.macAddress() returns 00:00:00:00:00:00 before WiFi.begin() on ESP32.
  uint8_t apMac[6];
  platformGetMacAddress(apMac);
  // TASK-3720: a WiFi name has at most 32 characters and "-" plus the MAC take 18, so 14 are left for the hostname.
  // The core passes the full length to the driver (AP.cpp), and then the network does not appear.
  snprintf_P(thisAP, sizeof(thisAP), PSTR("%.14s-%02X:%02X:%02X:%02X:%02X:%02X"), hostname,
             apMac[0], apMac[1], apMac[2], apMac[3], apMac[4], apMac[5]);

  DebugTln(F("\nStart Wifi ..."));
  manageWiFi->setDebugOutput(true);

  //--- set callback that gets called when connecting to previous WiFi fails, and enters Access Point mode
  manageWiFi->setAPCallback(configModeCallback);

  //--- sets timeout until configuration portal gets turned off
  (void)timeOut;   // TASK-3618: no boot wait and no portal timeout any more (the portal waits for its user)

  //--- remove Info and Update buttons from Configuration Portal (security improvement 20230102)
  std::vector<const char *> wm_menu  = {"wifi", "exit"};
  manageWiFi->setShowInfoUpdate(false);
  manageWiFi->setShowInfoErase(false);
  manageWiFi->setMenu(wm_menu);
  manageWiFi->setHostname(hostname);

  bool wifiSaved     = manageWiFi->getWiFiIsSaved();
  bool wifiConnected = (WiFi.status() == WL_CONNECTED);

  DebugTf(PSTR("Wifi status: %s\r\n"), wifiConnected ? "Connected" : "Not connected");
  DebugTf(PSTR("Wifi AP stored: %s\r\n"), wifiSaved ? "Yes" : "No");
  // TASK-3720: without the hostname. The recorded debug text masks the whole hostname, not the 14 characters of it in thisAP.
  DebugTf(PSTR("Config portal SSID: <hostname>%s\r\n"), strrchr(thisAP, '-'));

  if (forcePortal)
  {
    DebugTln(F("Triple-reset detected, forcing WiFi config portal."));
    // ADR-043 / TASK-760: the triple-reset is the deliberate credential-recovery
    // gesture, so actually CLEAR the stored WiFi credentials here — not just force
    // the portal. Without this, old credentials survive a config-portal timeout,
    // contradicting ADR-043 ("clear saved WiFi credentials, then force the portal").
    manageWiFi->resetSettings();
    wifiConnected = false;
    wifiSaved     = false;   // credentials are gone now; keep downstream logic consistent
  }
  else if (wifiConnected)
  {
    // If the SDK auto-connected using a default/old hostname, ensure the DHCP
    // server sees the desired hostname. Avoid forcing a reconnect here so we
    // don't accidentally drop a working connection and fall back into the
    // WiFiManager config portal on transient failures.
    String currentHostname = platformGetHostname();
    if (currentHostname == hostname)
    {
      DebugTln(F("Wifi already connected with correct hostname, skipping hostname update."));
    }
    else
    {
      DebugTf(PSTR("Wifi connected with hostname '%s', updating to '%s' without reconnect.\r\n"),
              currentHostname.c_str(), hostname);
      // Update the hostname for future DHCP negotiations; the current lease
      // will typically keep using the old hostname until the next reconnect.
      platformSetHostname(hostname);
      DebugTln(F("Hostname updated; keeping existing WiFi connection active."));
    }
  }
  else if (wifiSaved)
  {
    // TASK-3618 (Robert, 2026-12-20: the OT engine keeps working regardless of WiFi): no wait for the saved network
    // here. setup() used to block up to timeOut/2 (120 s) in a WiFi.status() loop before initOTDirect(), so a boot
    // with the router still down (a power cut) sent no OpenTherm frame for two minutes. The association runs in the
    // background and loopWifi() takes it over in WIFI_CONNECTING: two 30 s attempts, then the AP fallback (or keep
    // retrying with wifinoportal), as for a drop at runtime (ADR-047).
    DebugTln(F("Saved WiFi found, connecting in the background (loopWifi takes over)"));
    platformSetHostname(hostname);  // set before begin() so DHCP sends the correct hostname
    platformWifiPreferStrongestAp();
    WiFi.begin(); // use stored credentials
    wifiBootConnectPending = WIFI_PENDING_ATTEMPT;
  }
  else
  {
    DebugTln(F("No saved WiFi, starting config portal."));
  }

  wifiCredsStored = wifiSaved;   // TASK-3628: after the triple reset cleared them, before the portal returns below
  // TASK-1455 (ADR-211): the supervisor-restart mark and wifinoportal skip the portal for a saved network. Since
  // TASK-3618 a saved network never opens the portal at boot, so the decision only clears the mark and logs.
  const bool portalSkipped = wifiSkipPortalDecide(wifiConnected, wifiSaved, forcePortal);
  if (portalSkipped)
  {
    if (settings.wifi.bNoPortal)   // TASK-1645
      DebugTln(F("WiFi: saved network not reachable, skipping the config portal (setting wifinoportal); loopWifi keeps retrying. Triple reset to reconfigure WiFi"));
    else
      DebugTln(F("WiFi: not connected after a WiFi supervisor restart, skipping the config portal; loopWifi keeps retrying"));
  }
  if (!wifiConnected && !wifiSaved)
  {
    // TASK-3618: no credentials (first boot, or the triple reset cleared them). The WiFiManager portal used to block
    // setup() for timeOut (240 s) and then restart, so the OT engine never started and a wired OTGW32 never reached
    // initEthernet(). Now it runs without blocking and without a timeout: loopWifi() services it (process()), the
    // portal keeps port 80 until it ends, and a saved configuration restarts the unit into the normal path.
    DebugTln(F("Starting config portal (non-blocking)..."));
    manageWiFi->setConfigPortalBlocking(false);
    manageWiFi->setConfigPortalTimeout(0);   // no timeout: no restart loop while nobody configures the unit
    manageWiFi->startConfigPortal(thisAP);
    s_wifiPortal = manageWiFi;               // owned by loopWifiPortal() from here on
    DebugTf(PSTR(" took [%lu] seconds => config portal\r\n"), (millis() - lTime) / 1000);
    return;
  }
  delete manageWiFi;
  manageWiFi = nullptr;

  DebugTf(PSTR("Wifi status: %s\r\n"), WiFi.status() == WL_CONNECTED ? "Connected" : "Not connected (loopWifi keeps connecting)");
  // SDK auto-reconnect handles brief WiFi glitches (channel hops, momentary
  // interference) transparently at the radio level, often in <1 second.
  // loopWifi() (ADR-047) is the fallback for longer outages.
  WiFi.setAutoReconnect(true);
  WiFi.persistent(true);
  platformWifiDisableSleep();  // keep radio always-on for a responsive web UI (TASK-817)

  if (WiFi.status() == WL_CONNECTED) {   // TASK-3618: usually not yet, loopWifi() logs the connect
    Debugln();
    DebugT(F("Connected to " )); Debugln(WiFi.SSID());
    DebugT(F("IP address: " ));  Debugln(WiFi.localIP());
    DebugT(F("IP gateway: " ));  Debugln(WiFi.gatewayIP());
    Debugln();
  }

  // Apply the configured hostname for the next DHCP exchange (renewal or
  // reconnect). No SDK DHCP calls here: the SDK manages DHCP autonomously
  // when user code never invokes wifi_station_dhcpc_start/stop. See TASK-432
  // for why the catch-all DHCP re-announce was removed.
  platformSetHostname(hostname);

  // TASK-865.11: the OTA /update route is registered once on the AsyncWebServer
  // in setupFSexplorer() (idempotent, guarded by _routesRegistered). Here we only
  // keep the HTTP Basic Auth credentials current so a password change applies
  // without re-registering the route.
  if (settings.sHTTPpasswd[0] != '\0') {
    httpUpdater.updateCredentials("admin", settings.sHTTPpasswd);
  }
  DebugTf(PSTR(" took [%lu] seconds => OK!\r\n"), (millis() - lTime) / 1000);

} // startWiFi()

//===========================================================================================
// AP fallback: a SoftAP when the saved WiFi is unreachable, so the web UI stays reachable.
// TASK-2931 (Robert, DM 1573067183825621095, 2026-11-19): part of prerelease AND stable builds.

static void startAPFallback() {
  // Build SSID: OTGW-<last 3 bytes of MAC, uppercase hex>
  uint8_t mac[6];
  platformGetMacAddress(mac);   // TASK-3339: valid without a started station, WiFi.macAddress() then leaves the buffer as it is
  char apSSID[32];
  snprintf_P(apSSID, sizeof(apSSID), PSTR("OTGW-%02X%02X%02X"), mac[3], mac[4], mac[5]);

  strlcpy(state.net.sAPSSID, apSSID, sizeof(state.net.sAPSSID));
  state.net.bAPFallback = true;

  WiFi.mode(WIFI_AP_STA);  // AP + STA so WiFi.begin() can retry without dropping AP
  // Passphrase MUST be >= 8 chars: esp_wifi rejects a shorter WPA2 key with
  // "passphrase too short!" and the fallback AP never starts, stranding a device
  // that has lost STA (no STA, no AP). "otgw123" was 7 chars -> too short (TASK-940).
  WiFi.softAP(apSSID, "otgw1234");

  DebugTf(PSTR("WiFi AP: fallback started SSID=[%s] IP=192.168.4.1 pass=otgw1234\r\n"), apSSID);
}

static void stopAPFallback() {
  if (!state.net.bAPFallback) return;
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_STA);
  state.net.bAPFallback = false;
  state.net.sAPSSID[0] = '\0';
  DebugTln(F("WiFi AP: fallback stopped, WiFi connected"));
}

//===========================================================================================
enum WifiState_t {
  WIFI_IDLE,         // connected, monitoring
  WIFI_DISCONNECTED, // just dropped — start reconnect
  WIFI_CONNECTING,   // waiting non-blocking for connection
  WIFI_RECONNECTED,  // just came back — restart services
  WIFI_FAILED,       // too many retries — trigger reboot
  WIFI_AP_FALLBACK,  // SoftAP active, retry WiFi every 5 min
  WIFI_AP_RETRY,     // attempting WiFi reconnect from AP mode
  WIFI_AP_JOINED,    // TASK-3881: that attempt joined the network, its address is still to come
};
static WifiState_t wifiState = WIFI_IDLE;
static int wifiRetryCount = 0;

//===========================================================================================
// TASK-1455 begin (1.x skip-portal port, ADR-211): a WiFi supervisor restart marks the next
// boot. On that boot startWiFi() opens neither the WiFiManager config portal nor the
// prerelease AP fallback when the saved network is still away after the direct-connect
// window: setup() finishes without WiFi and loopWifi() keeps retrying. WiFiManager 2.0.17
// switches the station off while the portal runs, so a gateway in the portal could not
// rejoin an access point that came back.
// The mark lives in RTC_NOINIT memory: it survives esp_restart() and is garbage after a
// power-on, so it needs the magic word and a software reset reason. setup() clears it, so it
// applies to one boot. No NVS or flash write. A power cycle, a boot without saved
// credentials, the triple reset and every other restart still get the portal.
#define WIFI_SKIP_PORTAL_MAGIC  0x4F545350UL   // "OTSP"
// The record g_rtcWifiSkipPortal is in RtcRecords.h.
static bool wifiSkipPortalBoot = false;   // this boot follows a WiFi supervisor restart

// Called right before a WiFi supervisor doRestart(). Not while Ethernet is the active link:
// loopWifi() returns before both restart sites then, and this keeps it that way.
static void wifiMarkSkipPortal()
{
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (state.net.eMode == NET_ETHERNET) return;
#endif
  g_rtcWifiSkipPortal.magic  = WIFI_SKIP_PORTAL_MAGIC;
  g_rtcWifiSkipPortal.marked = 1;
}

// Called once near the top of setup(). Always clears the record. It counts only after a
// software restart: a panic or watchdog reset in doRestart()'s shutdown, or a power-on with
// garbage that happens to match, gets the portal as before.
void captureWifiSkipPortal()
{
  wifiSkipPortalBoot = platformResetWasSoftware()
                       && g_rtcWifiSkipPortal.magic == WIFI_SKIP_PORTAL_MAGIC
                       && g_rtcWifiSkipPortal.marked == 1;
  g_rtcWifiSkipPortal.magic  = 0;
  g_rtcWifiSkipPortal.marked = 0;
}

// startWiFi(): true when this boot must not open the portal (or the AP fallback). Takes the
// flag, so a later startWiFi() in the same boot (telnet debug menu) behaves as before.
static bool wifiSkipPortalDecide(bool wifiConnected, bool wifiSaved, bool forcePortal)
{
  const bool marked = wifiSkipPortalBoot;
  wifiSkipPortalBoot = false;
  // TASK-1645: with settings.wifi.bNoPortal every startWiFi() skips too, not only the one boot after a
  // supervisor restart. No saved credentials and the triple reset (forcePortal) still open the portal.
  return (marked || settings.wifi.bNoPortal) && !wifiConnected && wifiSaved && !forcePortal;
}
// TASK-1455 end

//===========================================================================================
// TASK-1450 begin (port of 1.x TASK-1248, GH #682): detect a WiFi link that stays
// associated with an IP while no traffic passes, and recover from it. loopWifi() only acts
// on WiFi.status() != WL_CONNECTED, and WL_CONNECTED means "associated and got an IP", so
// such a link was never acted on.
//
// Detection: while the link is up and loopWifi() is idle, the default gateway gets
// WIFI_PROBE_PINGS ICMP echo requests every WIFI_PROBE_INTERVAL_SEC, WIFI_PROBE_SPACING_MS
// apart, sent from the loop task through the platformGatewayProbe*() shims (one raw ICMP
// pcb that exists only during the probe, every lwIP call under the core lock). A probe is
// judged WIFI_PROBE_SPACING_MS after its last echo: any reply means the gateway answered.
// - Armed per gateway: a gateway counts only after it has answered once. A router that
//   drops ICMP never arms the check, a network that is dead from boot cannot trigger it,
//   and a new gateway address disarms it again.
// - Witnesses: a silent gateway alone does not prove a dead link. While MQTT is connected
//   (espMqttClient drops a connection after 2 keepalives without server traffic,
//   MqttClient.cpp:469, keepalive 60 s), a REST request arrived, or a port 25238 client
//   sent a byte within WIFI_WITNESS_WINDOW_MS, no action is taken. A router reboot
//   therefore leaves a gateway with any LAN client alone.
// - No probe while the heap is not HEALTHY, and a probe whose pcb or echo buffers could
//   not be allocated does not count (a TASK-1162-style overload is not a dead link). A
//   probe that took far longer than planned (the loop stalled) is discarded too.
//
// Escalation after WIFI_PROBE_FAILS_TO_ACT dead probes in a row:
// 1. a forced reconnect that keeps the stored credentials; loopWifi() then reconnects as
//    for any other drop. The DHCP lease is released by it, which is why the witnesses
//    come first. A prerelease build that cannot get the link back goes to its AP fallback;
// 2. if the link is still dead after that reconnect, doRestart(). A forced reconnect that
//    ends in WIFI_FAILED (release builds) restarts there and counts toward the same cap.
//
// Restart cap: a link that works for a few minutes after every boot and then dies would
// otherwise restart the gateway endlessly. Dead-link restarts are counted in RTC_NOINIT
// memory, kept only over a software restart (platformResetWasSoftware()). At
// WIFI_DEAD_RESTART_CAP the gateway stops restarting and forces at most one reconnect per
// WIFI_CAPPED_RECONNECT_MIN. The count clears after the link has stayed alive for
// WIFI_DEAD_RESTART_CLEAR_MIN, and on a power-on, panic or watchdog reset.
#define WIFI_PROBE_INTERVAL_SEC       60   // one probe per minute while connected
#define WIFI_PROBE_PINGS               3   // echo requests per probe
#define WIFI_PROBE_SPACING_MS       2000   // between echoes, and the wait after the last one
#define WIFI_PROBE_MAX_SPAN_MS     15000   // a probe open longer than this (normal: 6 s) is discarded
#define WIFI_PROBE_FAILS_TO_ACT        8   // dead probes in a row before acting: a typical router
                                           // reboot (a few minutes) passes unharmed
#define WIFI_WITNESS_WINDOW_MS     60000   // REST or port 25238 traffic this recent proves the LAN works
#define WIFI_APP_PROGRESS_MS      120000   // TASK-2038: a web request came in, or something was handled, this recently
#define WIFI_DEAD_RESTART_CAP          3
#define WIFI_DEAD_RESTART_CLEAR_MIN   60
#define WIFI_CAPPED_RECONNECT_MIN     15
#define WIFI_STARVED_MAXBLOCK       4096   // TASK-2026: a largest free block below this is a starved heap
#define WIFI_DEAD_RESTART_MAGIC  0x4F544452UL   // "OTDR"

// TASK-2923: starting the AP fallback on a starved heap panicked the wifi task (.61, beta.393 with the TASK-2026
// heap hold: LoadProhibited at NULL+0x2c in ieee80211_hostap_attach, reached from WiFi.mode(WIFI_AP_STA)). The
// threshold the closed driver needs is not known, so this uses the two limits the firmware already treats as low:
// HEAP_LOW_THRESHOLD for free heap and WIFI_STARVED_MAXBLOCK for the largest block.
static bool wifiApFallbackHeapOk(uint32_t freeHeap, uint32_t maxBlock)
{
  return freeHeap >= HEAP_LOW_THRESHOLD && maxBlock >= WIFI_STARVED_MAXBLOCK;
}

// TASK-2931: what a failed connect attempt leads to, in prerelease and stable builds alike. After 2 failed
// attempts (about 60 s) the AP fallback starts, except with wifinoportal (TASK-1645: no portal and no AP; keep
// retrying, no restart) and on a starved heap (TASK-2923: skip the AP, restart after 10 failed attempts).
// Returns a WifiState_t as uint8_t: the Arduino prototype generator puts a prototype of every function above the
// enum, so the enum cannot be the return type here.
static uint8_t wifiNextStateAfterFailedAttempt(int retryCount, bool noPortal)
{
  if (retryCount < 2 || noPortal) return WIFI_DISCONNECTED;
  const uint32_t apFree = platformFreeHeap(), apBlock = platformMaxFreeBlock();
  if (wifiApFallbackHeapOk(apFree, apBlock)) return WIFI_AP_FALLBACK;
  DebugTf(PSTR("WiFi: AP fallback skipped, heap starved (free %u B, largest block %u B); retrying, restart after 10 attempts\r\n"),
          (unsigned)apFree, (unsigned)apBlock);
  return (retryCount >= 10) ? WIFI_FAILED : WIFI_DISCONNECTED;
}
#define WIFI_IP4_ARGS(a) (unsigned)((a) & 0xFF), (unsigned)(((a) >> 8) & 0xFF), \
                         (unsigned)(((a) >> 16) & 0xFF), (unsigned)(((a) >> 24) & 0xFF)

// The record g_rtcWifiDeadRestarts is in RtcRecords.h.

static bool     wifiProbeScheduled      = false;  // wifiProbeNextMs is valid
static uint32_t wifiProbeNextMs         = 0;
static bool     wifiProbeOpen           = false;  // a probe runs (shim pcb exists)
static uint32_t wifiProbeStartMs        = 0;
static uint32_t wifiProbeTarget         = 0;      // gateway of the running probe
static uint16_t wifiEchoSeqBase         = 0;
static uint8_t  wifiEchoSent            = 0;
static bool     wifiEchoAllocFailed     = false;
static uint32_t wifiEchoNextMs          = 0;
static bool     wifiProbeSkipLogged     = false;  // "probe skipped" logged since the last judged probe
static bool     wifiStarvedLogged       = false;  // TASK-2026: "counted as dead (heap starved)" logged; quiet until an answer
static uint32_t wifiArmedGateway        = 0;      // gateway that answered; 0 = not armed
static uint8_t  wifiDeadProbes          = 0;
static bool     wifiDeadReconnectDone   = false;  // a forced reconnect ran in this dead streak
static bool     wifiWitnessLogged       = false;  // "traffic flows, no action" logged; quiet until an answer
static bool     wifiAppHeldBack         = false;  // TASK-2038: the count or the reconnect is there only because of linkAppJudged()
static uint8_t  wifiDeadRestarts        = 0;      // dead-link restarts, mirrored in RTC
static bool     wifiDeadRestartsLogged  = false;
static uint32_t wifiLinkAliveSinceMs    = 0;
static uint32_t wifiCappedReconnectMs   = 0;
static bool     wifiCappedReconnectDone = false;
// TASK-3628 U1b: the transport the state above belongs to. While it is the wired link the same check runs against the
// gateway of the Ethernet interface; wifiDeadReconnectDone then means "dead verdict reported in this streak".
static bool     linkProbeWired          = false;
#if !(defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE)   // no wired interface in this build (Ethernet.ino has the real ones)
// Not static, except the one with the '*': PlatformIO writes a prototype for every function it recognises, also inside an #if that is
// off, and "static" here clashes with the real function in Ethernet.ino (tests/test_ino_prototype_hoisting.py).
uint32_t linkProbeWiredGateway() { return 0; }
static esp_netif_t *linkProbeWiredNetif() { return nullptr; }
void linkDeadFillWired(LinkDeadEntry &) {}
void linkDeadReadChip(LinkDeadChip &) {}
void ethHoldWireAndUseWiFi() {}
bool ethWireIsHeld() { return false; }
EthReset *ethReset = nullptr;   // TASK-3740: stays nullptr, so none of these is called
EthChipSample ethChipTake(bool) { return EthChipSample(); }
bool ethChipRxPointer(uint16_t *) { return false; }
uint8_t ethResetStep(uint32_t) { return ETH_RESET_GOES_ON; }
void ethResetCameBack(bool) {}
void ethLeaveLostWire() {}
bool ethLinkIsUp() { return false; }
bool ethLinkIsOut() { return true; }
bool ethHasAddress() { return false; }
void ethForgetWifiDns() {}
#endif

// [link-dead-record:start]
// TASK-3628: the record of a dead verdict on the wire. Written from the loop task only, at the verdict, to flash: the
// testers end the hang with a power cycle, which clears RTC memory. Read on the first device/info request, never at boot.
// LIMIT: an lwIP thread that stands still for good also blocks a later MQTT connect in the loop task. The
// loop task watchdog (30 s, initWatchDog()) is then expected to reset the unit before 8 probes have passed, so that case
// would show as a reset reason and not as a record (from reading the code, not measured).
#define LINK_DRIVER_TASK "w5500_tsk"   // the ESP-IDF W5500 driver task; it wakes at least once a second
static LinkHeartbeat  linkHb              = {};       // loop task only
static bool           linkDriverSeen      = false;
static uint32_t       linkDriverRunTime   = 0;
static uint32_t       linkDriverMovedMs   = 0;
static uint8_t        linkDriverBusyPct   = 0;        // share of the last interval in which the driver task ran
static uint8_t        linkDeadVerdicts    = 0;        // records of this boot (dead verdicts and chip resets)
static uint8_t        linkDeadWrites      = 0;        // of those in flash
static portMUX_TYPE   linkDeadMux         = portMUX_INITIALIZER_UNLOCKED;
static LinkDeadRecord linkDeadRecord      = {};       // guarded by linkDeadMux
static bool           linkDeadLoaded      = false;    // guarded by linkDeadMux

bool linkLwipSlow() { return linkHbWaitsFor(linkHb, millis(), LINK_HB_SLOW_MS); }
bool linkDeadCheckArmed() { return linkProbeWired && wifiArmedGateway != 0; }

// Once a second while the wire is active. Neither call waits.
static void linkStampTick()
{
  const uint32_t now = millis();
  if (!linkHbTick(linkHb, now, platformLwipAckCount())) return;
  linkHbPosted(linkHb, now, platformLwipHeartbeatPost());
}

static void linkDriverStampTick()
{
  static uint32_t lastMs = 0;
  const uint32_t now = millis();
  const uint32_t elapsed = now - lastMs;
  if (lastMs != 0 && elapsed < 1000UL) return;
  lastMs = now;
  uint32_t run = 0;
  if (!platformTaskRunTime(LINK_DRIVER_TASK, &run)) return;
  linkDriverBusyPct = linkDriverSeen ? linkBusyPct(run - linkDriverRunTime, elapsed) : 0;
  if (linkDriverSeen && run == linkDriverRunTime) return;
  linkDriverSeen    = true;
  linkDriverRunTime = run;
  linkDriverMovedMs = now;
}

bool ethChipMayRead()
{
  return linkChipMayRead(linkDeadAgeS(linkDriverSeen, millis(), linkDriverMovedMs), linkDriverBusyPct) == LINK_CHIP_DONE;
}

// Called by the device/info handler (async_tcp task).
void linkDeadRecordSnapshot(LinkDeadRecord *out)
{
  if (!out) return;
  portENTER_CRITICAL(&linkDeadMux);
  const bool loaded = linkDeadLoaded;
  *out = linkDeadRecord;
  portEXIT_CRITICAL(&linkDeadMux);
  if (loaded) return;
  LinkDeadRecord stored;   // flash is read outside the lock
  if (!platformRtcRead(LINK_DEAD_RECORD_SLOT, reinterpret_cast<uint32_t*>(&stored), sizeof(stored))
      || !linkDeadRecordValid(stored)) {
    // a record that a build with version 1 left behind
    if (!platformRtcRead(LINK_DEAD_RECORD_SLOT, reinterpret_cast<uint32_t*>(&stored), LINK_DEAD_RECORD_SIZE_V1)
        || !linkDeadRecordFromV1(stored)) {
      memset(&stored, 0, sizeof(stored));
    }
  }
  portENTER_CRITICAL(&linkDeadMux);
  if (!linkDeadLoaded) {   // a verdict in the meantime wins
    linkDeadRecord = stored;
    linkDeadLoaded = true;
  }
  *out = linkDeadRecord;
  portEXIT_CRITICAL(&linkDeadMux);
}

// platformRtcWrite() does not report a failed put, so read it back.
static bool linkDeadRecordStore(const LinkDeadRecord &r)
{
  LinkDeadRecord check;
  return platformRtcWrite(LINK_DEAD_RECORD_SLOT, reinterpret_cast<const uint32_t*>(&r), sizeof(r))
      && platformRtcRead(LINK_DEAD_RECORD_SLOT, reinterpret_cast<uint32_t*>(&check), sizeof(check))
      && memcmp(&r, &check, sizeof(r)) == 0;
}

// The chip state, once per boot and only after the record itself is safe in flash: the read waits for the SPI lock without
// a limit. If it never comes back, the loop watchdog restarts the unit and the stored record says "started". Reports only.
static void linkDeadRecordChip()
{
  LinkDeadChip c;
  linkChipClear(c, LINK_CHIP_STARTED);
  c.driverBusyPct = linkDriverBusyPct;
  const uint8_t may = linkChipMayRead(linkDeadAgeS(linkDriverSeen, millis(), linkDriverMovedMs), linkDriverBusyPct);
  if (may == LINK_CHIP_DONE) linkDeadReadChip(c);
  else c.state = may;

  portENTER_CRITICAL(&linkDeadMux);
  linkDeadRecord.chip = c;
  const LinkDeadRecord copy = linkDeadRecord;
  portEXIT_CRITICAL(&linkDeadMux);
  const bool ok = linkDeadRecordStore(copy);
  char text[LINK_DEAD_TEXT_SIZE];
  linkDeadChipText(text, sizeof(text), c);
  DebugTf(PSTR("Eth: chip %s (%s)\r\n"), text, ok ? "stored" : "NOT stored, the flash write failed");
}

// follow: the step after a chip reset that did not help (same number). store: false keeps it in RAM only.
static void linkDeadRecordVerdict(uint8_t deadProbes, uint8_t nextStep, bool follow, bool store)
{
  const uint32_t now = millis();
  LinkDeadEntry e = {};
  const time_t t = time(nullptr);
  const uint32_t rest = restLastRequestMs(), stream = otgwStreamLastRxMs();
  e.uptimeS      = platformUptimeSeconds();
  e.epochS       = (t > 1600000000) ? (uint32_t)t : 0;   // without an NTP answer the clock counts from 1970
  e.bootCount    = state.uptime.iRebootCount;
  e.freeHeap     = platformFreeHeap();
  e.maxBlock     = platformMaxFreeBlock();
  e.mqttAgeS     = linkDeadAgeS(state.mqtt.iLastConnectedMs != 0, now, state.mqtt.iLastConnectedMs);
  e.restAgeS     = linkDeadAgeS(rest != 0, now, rest);
  e.streamAgeS   = linkDeadAgeS(stream != 0, now, stream);
  e.lwipStillS   = linkDeadAgeS(linkHb.answered, now, linkHb.answerMs);
  e.driverStillS = linkDeadAgeS(linkDriverSeen, now, linkDriverMovedMs);
  e.deadProbes   = deadProbes;
  e.nextStep     = nextStep;
  if (linkProbeWired) e.flags |= LINK_DEAD_F_WIRED;
  if (linkHb.refused) e.flags |= LINK_DEAD_F_POST_FAIL;
  linkDeadFillWired(e);

  portENTER_CRITICAL(&linkDeadMux);
  linkDeadRecordAdd(linkDeadRecord, e, linkDeadVerdicts, follow);
  linkDeadLoaded = true;
  const LinkDeadRecord copy = linkDeadRecord;
  portEXIT_CRITICAL(&linkDeadMux);

  if (!store) return;
  const char *what = (deadProbes >= WIFI_PROBE_FAILS_TO_ACT) ? "dead verdict" : "chip reset";
  if (linkDeadWrites >= LINK_DEAD_RECORD_MAX_WRITES) {
    DebugTf(PSTR("Eth: %s %u of this boot, not stored (limit %u per boot)\r\n"),
            what, (unsigned)linkDeadVerdicts, (unsigned)LINK_DEAD_RECORD_MAX_WRITES);
    return;
  }
  linkDeadWrites++;
  const bool ok = linkDeadRecordStore(copy);
  DebugTf(PSTR("Eth: %s %u of this boot %s\r\n"), what, (unsigned)linkDeadVerdicts,
          ok ? "stored" : "NOT stored, the flash write failed");
  if (ok && !follow && linkDeadVerdicts == 1) linkDeadRecordChip();
}

// Is a dead verdict on record, and not only a chip reset that came before one? It is what a tester's unit has to show, and
// the restart after it is the moment at which the wire can still have no address.
static bool linkDeadRecordHoldsVerdict()
{
  LinkDeadRecord r;
  linkDeadRecordSnapshot(&r);
  return linkDeadRecordValid(r)
      && (r.first.deadProbes >= WIFI_PROBE_FAILS_TO_ACT || r.latest.deadProbes >= WIFI_PROBE_FAILS_TO_ACT);
}
// [link-dead-record:end]

static bool linkProbeIsWired() { return linkProbeWired; }
static PGM_P linkProbeTag() { return linkProbeWired ? PSTR("Eth") : PSTR("WiFi"); }

static void writeWifiDeadRestarts(uint32_t count)
{
  g_rtcWifiDeadRestarts.magic = WIFI_DEAD_RESTART_MAGIC;
  g_rtcWifiDeadRestarts.count = count;
}

// [eth-dead-state:start]
// TASK-3628 (ADR-364 point 5): what the dead-link check of the wire keeps over a software restart. RTC memory is the only
// copy. count: restarts by this check since the wire was last alive for an hour, apart from the WiFi count because a
// live wire says nothing about WiFi. gateway: the gateway of a wire that was judged dead, 0 = none. It re-arms the
// check on the wire after a restart or a replug: a fixed address goes back to a wire that is still dead, where no gateway
// will ever answer to arm it. No address leaves this struct for a log or the record.
#define ETH_DEAD_MAGIC  0x4F544544UL   // "OTED"
// The record g_rtcEthDead is in RtcRecords.h.
static bool ethHeldAttempt = false;   // the WiFi attempt that runs now started from a wire that was judged dead

uint8_t ethDeadRestartCount() { return (uint8_t)g_rtcEthDead.count; }

static void captureEthDeadState()
{
  if (platformResetWasSoftware() && g_rtcEthDead.magic == ETH_DEAD_MAGIC && g_rtcEthDead.count <= WIFI_DEAD_RESTART_CAP) return;
  g_rtcEthDead.magic   = ETH_DEAD_MAGIC;
  g_rtcEthDead.count   = 0;
  g_rtcEthDead.gateway = 0;
}
// [eth-dead-state:end]

// Called once near the top of setup(), before anything can restart. A software restart
// keeps the count; any other reset reason starts from zero (RTC_NOINIT is garbage after
// power-on, so the magic word is mandatory).
void captureWifiDeadRestarts()
{
  if (platformResetWasSoftware() && g_rtcWifiDeadRestarts.magic == WIFI_DEAD_RESTART_MAGIC
      && g_rtcWifiDeadRestarts.count <= WIFI_DEAD_RESTART_CAP) {
    wifiDeadRestarts = (uint8_t)g_rtcWifiDeadRestarts.count;
  } else {
    wifiDeadRestarts = 0;
    writeWifiDeadRestarts(0);
  }
  captureEthDeadState();   // TASK-3628: the same rule for the wire
}

// Proof that the LAN still carries traffic while the gateway is silent.
static bool wifiLanTrafficSeen()
{
  if (settings.mqtt.bEnable && state.mqtt.bConnected) return true;
  if (restRequestWithin(WIFI_WITNESS_WINDOW_MS)) return true;
  return otgwStreamRxWithin(WIFI_WITNESS_WINDOW_MS);
}

// ADR-403 (TASK-2038): a request that the web server refuses for lack of memory never reaches processAPI(), only this counter goes up (it is
// in the patched ESPAsyncWebServer). Looked at on every pass of loopWifi(): the checks can be minutes apart, and an old refusal is no demand.
extern uint32_t otgw_asyncws_parse_refused;
static uint32_t webRefusedSeen = 0;
static uint32_t webRefusedMs   = 0;   // 0 = none since boot
static void webRefusedNote()
{
  const uint32_t refused = otgw_asyncws_parse_refused;
  if (refused == webRefusedSeen) return;
  webRefusedSeen = refused;
  const uint32_t now = millis();
  webRefusedMs = now ? now : 1;
}

// ADR-403: somebody asks for the page or the API, and MQTT cannot send values either. Only then do ADR-330 (WiFi) and ADR-399 (the wire)
// judge what the gateway gets done. MQTT that can send is no sign of life in that judgement: there is nothing to judge then.
static bool webAskedAndMqttStuck()
{
  const bool asked = restRequestWithin(WIFI_APP_PROGRESS_MS)
                  || (webRefusedMs != 0 && (uint32_t)(millis() - webRefusedMs) < WIFI_APP_PROGRESS_MS);
  return asked && !mqttCanSend();
}

static void wifiProbeSkipped(PGM_P why)
{
  if (wifiProbeSkipLogged) return;
  wifiProbeSkipLogged = true;
  DebugTf(PSTR("%s: gateway probe skipped (%s), not counted\r\n"), linkProbeTag(), why);
}

// Ends a running probe without a verdict (link dropped, transport switch, stalled probe).
static void wifiLinkProbeAbort()
{
  if (!wifiProbeOpen) return;
  (void)platformGatewayProbeEnd();
  wifiProbeOpen = false;
}

// Back to the boot state of the check (the active transport changed). The restart count stays.
// Cheap when there is nothing to reset.
static void wifiLinkProbeReset()
{
  if (!wifiProbeOpen && !wifiProbeScheduled && wifiArmedGateway == 0 && wifiDeadProbes == 0
      && !wifiDeadReconnectDone) return;
  wifiLinkProbeAbort();
  if (wifiArmedGateway != 0) {
    if (linkProbeWired) DebugTln(F("Eth: WiFi is the active link, dead-link check disarmed"));
    else DebugTln(F("WiFi: wired link active, dead-link check disarmed"));
  }
  wifiProbeScheduled    = false;
  wifiArmedGateway      = 0;
  wifiDeadProbes        = 0;
  wifiDeadReconnectDone = false;
  wifiWitnessLogged     = false;
  wifiAppHeldBack       = false;
}

// Back on the wire with the gateway that had answered before the cable was pulled (ADR-382 section 2): armed at once.
// Another gateway starts unarmed, and the kept one is forgotten.
static void ethLostGatewayRestore()
{
  const uint32_t kept = ethReset->lostGateway;
  ethReset->lostGateway = 0;
  if (kept == 0 || linkLwipSlow() || linkProbeWiredGateway() != kept) return;
  wifiArmedGateway     = kept;
  wifiLinkAliveSinceMs = millis();
  DebugTln(F("Eth: the same gateway as before the cable was pulled, dead-link check armed without waiting for an answer"));
}

// TASK-3628 U1b: a gateway that answered over one transport says nothing about the other, so a change of transport
// drops the state of the check. True while the wired link is the active transport.
static bool linkProbeFollowTransport(bool wired)
{
  if (wired != linkProbeWired) {
    if (ethReset && !wired) ethReset->log.toWifiS = platformUptimeSeconds();
    if (ethReset && !wired) ethReset->lostGateway = ethWireIsHeld() ? 0 : wifiArmedGateway;   // held: g_rtcEthDead has it
    wifiLinkProbeReset();
    linkProbeWired = wired;
    if (ethReset) {   // ADR-400: the wire was in use, so it had an address; a dead wire counts from the moment it is put back (ADR-404)
      EthAwayWatch &w = ethReset->away;
      w.left = !wired && !ethWireIsHeld();
      w.back = w.resetCounts = w.failed = w.addressSeen = w.waits = w.wifiUp = false;
    }
    if (ethReset) {   // TASK-3740: what the wire did before says nothing now
      ethResetWatchClear(*ethReset);
      ethReset->extraProbe       = false;
      ethReset->limits.troubleMs = millis();
      ethReset->away.restart     = false;
      ethReset->appStuck         = 0;   // TASK-3838
      if (wired) ethLostGatewayRestore();
    }
  }
  return wired;
}

// [link-dead-rule:start]
// TASK-3628 U1a (ADR-364 point 2): the rules of the dead-link check as functions without state, clock or side effect,
// so the same rules can judge the wired link later and a host test can run them (tests/test_link_dead_rule_3628.py).
// Plain integer types on purpose: the Arduino prototype generator hoists these above every enum and struct.
#define LINK_DEAD_COUNTING      0   // no decision point yet (not armed, or fewer than WIFI_PROBE_FAILS_TO_ACT dead probes)
#define LINK_DEAD_HOLD_WITNESS  1   // decision point, but traffic flows: no action
#define LINK_DEAD_CAPPED_WAIT   2   // restart cap reached and the capped step ran less than WIFI_CAPPED_RECONNECT_MIN ago
#define LINK_DEAD_CAPPED_STEP   3   // restart cap reached: the first step only, never a restart
#define LINK_DEAD_FIRST_STEP    4   // the cheap step (WiFi: a forced reconnect)
#define LINK_DEAD_RESTART       5   // the first step did not bring traffic back: restart, counted toward the cap

// Called for an unanswered probe, with deadProbes already counting it.
static uint8_t linkDeadDecide(bool armed, uint8_t deadProbes, bool witness, uint8_t restarts, bool firstStepDone,
                              bool cappedStepDone, uint32_t cappedStepAgeMs)
{
  if (!armed) return LINK_DEAD_COUNTING;
  if (deadProbes < WIFI_PROBE_FAILS_TO_ACT) return LINK_DEAD_COUNTING;
  if (witness) return LINK_DEAD_HOLD_WITNESS;
  if (restarts >= WIFI_DEAD_RESTART_CAP) {
    return (cappedStepDone && cappedStepAgeMs < WIFI_CAPPED_RECONNECT_MIN * 60000UL) ? LINK_DEAD_CAPPED_WAIT : LINK_DEAD_CAPPED_STEP;
  }
  if (!firstStepDone) return LINK_DEAD_FIRST_STEP;
  return LINK_DEAD_RESTART;
}

// ADR-258: a probe that could not run for lack of memory counts as dead only when the check is armed and the heap is starved.
static bool linkProbeUnrunnableCountsDead(bool armed, uint32_t maxBlock)
{
  return armed && maxBlock < WIFI_STARVED_MAXBLOCK;
}

// ADR-261: a link that came back starts a fresh dead streak, except while the heap is starved.
static bool linkStreakResetsOnReconnect(uint32_t maxBlock)
{
  return maxBlock >= WIFI_STARVED_MAXBLOCK;
}

// ADR-330 (TASK-2038): with a starved heap and web requests coming in while MQTT cannot send (demand, webAskedAndMqttStuck()), the link is
// judged by what the gateway gets done, not by the router. No request, no judgement: a quiet gateway is never touched by this. WiFi and the
// wire share this rule; what follows differs (the wire: ethAppStarvedCheck(), ADR-399).
static bool linkAppJudged(bool armed, uint32_t maxBlock, bool demand)
{
  return armed && maxBlock < WIFI_STARVED_MAXBLOCK && demand;
}
// [link-dead-rule:end]

static void wifiDeadLinkReconnect()
{
  wifiDeadReconnectDone = true;
  wifiLinkMarkSelf(WIFI_SELF_DEAD_LINK);   // TASK-1446: not a field outage
  platformWifiForceReconnect();   // loopWifi() sees the drop and reconnects
}

// [eth-dead-recovery:start]
// TASK-3628 (ADR-364 point 5): the recovery steps after a dead verdict on the wire. First the stored WiFi, also when the
// restart cap is reached; without stored WiFi a restart, at most WIFI_DEAD_RESTART_CAP times without an hour of a
// live wire in between. Before these two comes a reset of the network chip (TASK-3740, ADR-372, below).
static uint8_t ethDeadNextStep(bool wifiStored, uint32_t restarts)
{
  if (wifiStored) return LINK_DEAD_STEP_WIFI;
  return (restarts < WIFI_DEAD_RESTART_CAP) ? LINK_DEAD_STEP_RESTART : LINK_DEAD_STEP_NONE;
}

static void ethDeadRestart()
{
  g_rtcEthDead.count++;
  wifiMarkSkipPortal();   // TASK-1455; does nothing while the wire is the active link, so only after a failed WiFi attempt
  doRestart("Ethernet: link up but no traffic");
}

// The one place that leaves a dead wire. switchToWiFi() hands loopWifi() a fresh attempt (wifiStartFreshAttempt(), TASK-3724).
// LIMIT: calls in that switch wait for the lwIP thread. When that thread is what hangs, the 30 s loop watchdog resets the unit.
static void ethDeadUseWiFi()
{
  DebugTln(F("Eth: switching to the stored WiFi, the wire is held until the cable is replugged"));
  ethHoldWireAndUseWiFi();
  ethHeldAttempt = true;
}

// The record and the armed gateway are stored before the step, because a step may not come back.
static void ethDeadStep(uint8_t deadProbes, bool follow, bool store)
{
  const uint8_t step = ethDeadNextStep(wifiCredsStored, g_rtcEthDead.count);
  linkDeadRecordVerdict(deadProbes, step, follow, store || step == LINK_DEAD_STEP_RESTART);
  if (wifiArmedGateway != 0) g_rtcEthDead.gateway = wifiArmedGateway;
  DebugTf(PSTR("Eth: %s, step %u, %u restart(s) counted (cap %u)\r\n"),
          follow ? "the chip reset did not help" : "link up but no traffic (dead verdict)",
          (unsigned)step, (unsigned)g_rtcEthDead.count, (unsigned)WIFI_DEAD_RESTART_CAP);
  if (step == LINK_DEAD_STEP_WIFI) ethDeadUseWiFi();
  else if (step == LINK_DEAD_STEP_RESTART) ethDeadRestart();
}

// Two failed attempts, about 60 s after the switch: restart instead of the AP fallback, the endless retries of
// wifinoportal or the 10 attempts of a starved heap. At the cap loopWifi() goes on as it does without a held wire.
static bool ethHeldAttemptGivesUp(int retryCount)
{
  if (!ethHeldAttempt || retryCount < 2) return false;
  ethHeldAttempt = false;
  return ethWireIsHeld() && g_rtcEthDead.count < WIFI_DEAD_RESTART_CAP;
}

// Back on a wire that was judged dead earlier: the check is armed at once when the gateway is the same.
static void ethDeadRestoreArmed(uint32_t gateway, uint32_t now)
{
  if (g_rtcEthDead.gateway == 0 || wifiArmedGateway != 0) return;
  if (g_rtcEthDead.gateway != gateway) {
    g_rtcEthDead.gateway = 0;
    return;
  }
  wifiArmedGateway     = gateway;
  wifiLinkAliveSinceMs = now;
  DebugTln(F("Eth: the wire was judged dead before, dead-link check armed without waiting for an answer"));
}
// [eth-dead-recovery:end]

// [eth-reset-begin:start]
// TASK-3740 (ADR-372): the reset of the network chip, the first step for a wire that fails. Rules and state machine:
// EthChipReset.h; driver steps: Ethernet.ino.
bool ethResetBusy() { return ethReset && ethReset->m.state != ETH_RESET_IDLE; }

// Starts a reset; its first driver step runs in the next loop pass. False: no chip, a gate or a limit says no.
static bool ethResetBegin(uint8_t trigger, uint8_t deadProbes)
{
  if (!ethReset || !linkProbeWired) return false;
  EthReset &r = *ethReset;
  const uint32_t now = millis();
  if (linkLwipSlow() || !ethChipMayRead() || !ethResetAllowed(r.limits, trigger, now)) return false;
  wifiLinkProbeAbort();
  r.extraProbe = false;
  // The record first. All resets before a verdict share one flash write per boot, so that a later verdict can be stored too.
  const bool early = (trigger != ETH_RESET_BY_VERDICT);
  linkDeadRecordVerdict(deadProbes, LINK_DEAD_STEP_CHIP, false, !early || !r.earlyStored);
  if (early) r.earlyStored = true;
  ethResetCounted(r.limits, trigger, now);
  r.limits.troubleMs = now;
  if (r.resets < 0xFF) r.resets++;
  r.lastTrigger = trigger;
  ethResetStart(r.m, trigger, deadProbes, ethLinkIsUp(), wifiArmedGateway != 0, now);
  DebugTf(PSTR("Eth: resetting the network chip (trigger %u, reset %u of this boot, %u failed)\r\n"),
          (unsigned)trigger, (unsigned)r.resets, (unsigned)r.limits.failed);
  return true;
}
// [eth-reset-begin:end]

// Something was finished: an answer was sent, an MQTT message handled, or a byte came in on port 25238.
static bool linkAppProgress()
{
  return appProgressWithin(WIFI_APP_PROGRESS_MS) || otgwStreamRxWithin(WIFI_APP_PROGRESS_MS);
}

// [eth-app-starved:start]
// TASK-3838 (ADR-399): the wire works, web requests come in, and for lack of memory nothing is answered or sent. A reset of the network chip
// frees no memory and WiFi would leave a good cable, so 8 of these checks in a row lead straight to a restart.
static bool ethAppJudged()
{
  if (!ethReset || !linkProbeWired || !webAskedAndMqttStuck()) return false;
  return linkAppJudged(wifiArmedGateway != 0, platformMaxFreeBlock(), true);
}

// While the app is judged a missed ping says nothing about the wire: the rules for a dead wire start from 0 afterwards. A silence
// that is forgotten here starts the hour that clears the restart count again, as the first answer after it does.
static void ethForgetMissedPings()
{
  if (wifiDeadProbes > 0 || wifiDeadReconnectDone || wifiWitnessLogged) wifiLinkAliveSinceMs = millis();
  wifiDeadProbes        = 0;
  wifiDeadReconnectDone = false;
  wifiWitnessLogged     = false;
}

// Once per minute that is due, before every other way out of wifiLinkProbeTick(). True: a stuck check, and no ping goes out this
// minute. Calls nothing that waits for the lwIP thread; a probe that is still open is ended by the next loop pass.
static bool ethAppStarvedCheck(uint32_t now)
{
  if (!ethAppJudged()) {
    if (ethReset) ethReset->appStuck = 0;
    return false;
  }
  EthReset &r = *ethReset;
  ethForgetMissedPings();
  if (linkAppProgress()) {
    r.appStuck = 0;   // the ping goes out: its answer proves the wire, a miss is forgotten (handleWifiProbeVerdict())
    return false;
  }
  wifiProbeNextMs = now + WIFI_PROBE_INTERVAL_SEC * 1000UL;
  wifiLinkAliveSinceMs = now;   // the hour that clears the restart count starts again
  r.limits.troubleMs   = now;   // and so does the hour for a router that is not armed (ethChipPoll())
  if (r.appStuck < 0xFF) r.appStuck++;
  if (r.appStuck == 1) {
    DebugTf(PSTR("Eth: web requests come in but no answer goes out and MQTT cannot send, memory low (largest block %u B), acting after %u checks\r\n"),
            (unsigned)platformMaxFreeBlock(), (unsigned)WIFI_PROBE_FAILS_TO_ACT);
  }
  if (r.appStuck != WIFI_PROBE_FAILS_TO_ACT) return true;
  const bool restart = !restartNeedsPowerCut() && g_rtcEthDead.count < WIFI_DEAD_RESTART_CAP;
  if (!restart && r.appNoted) return true;
  linkDeadRecordVerdict(WIFI_PROBE_FAILS_TO_ACT, restart ? LINK_DEAD_STEP_APP : LINK_DEAD_STEP_NONE, false, true);
  if (!restart) {
    r.appNoted = true;
    DebugTln(F("Eth: no web request was answered for 8 checks, but no restart: 3 were done, or this board needs its power cut"));
    return true;
  }
  g_rtcEthDead.gateway = 0;   // also not the one of an earlier start: it marks a wire that was judged dead, and this one works
  g_rtcEthDead.count++;
  doRestart("Ethernet: app starved, no progress");
  return true;
}
// [eth-app-starved:end]

static void handleWifiProbeVerdict(bool gatewayAnswered)
{
  const uint32_t now = millis();
  if (!gatewayAnswered && ethAppJudged()) {   // TASK-3838: a ping that was missed for lack of memory
    ethForgetMissedPings();
    return;
  }
  // An answer of a gateway that was not armed yet only arms the check.
  const bool armed = wifiArmedGateway != 0 && (!gatewayAnswered || wifiArmedGateway == wifiProbeTarget);
  const uint32_t maxBlock = linkProbeWired ? UINT32_MAX : platformMaxFreeBlock();   // the wire has ethAppStarvedCheck()
  const bool appJudged = linkAppJudged(armed, maxBlock, webAskedAndMqttStuck());
  const bool appProgress = appJudged && linkAppProgress();
  const bool appStarved = appJudged && !appProgress;   // counts as dead, also when the router answered
  if (gatewayAnswered && appStarved) wifiAppHeldBack = true;
  if (wifiAppHeldBack && !appJudged) {   // the requests stopped, MQTT can send or the memory is back: do now what the held answer would have done
    wifiAppHeldBack = false;
    if (!gatewayAnswered) {
      DebugTln(F("WiFi: no web request is waiting or MQTT can send, dead-link check starts again"));
      wifiDeadProbes        = 0;
      wifiDeadReconnectDone = false;
      wifiWitnessLogged     = false;
      wifiLinkAliveSinceMs  = now;
    }
  }
  if (gatewayAnswered && !appStarved) {
    wifiAppHeldBack = false;
    if (ethReset && linkProbeWired) ethReset->log.answeredS = platformUptimeSeconds();
    if (wifiArmedGateway != wifiProbeTarget) {
      wifiArmedGateway = wifiProbeTarget;
      wifiLinkAliveSinceMs = now;
      if (linkProbeWired) {   // wired lines carry no address
        DebugTln(F("Eth: gateway answers, dead-link check armed"));   // ping or ARP (ADR-382)
      } else {
        DebugTf(PSTR("WiFi: gateway %u.%u.%u.%u answers ping, dead-link check armed\r\n"),
                WIFI_IP4_ARGS(wifiArmedGateway));
      }
    }
    if (wifiDeadProbes > 0 || wifiDeadReconnectDone || wifiWitnessLogged) {
      DebugTf(PSTR("%s: gateway answers again, dead-link check reset\r\n"), linkProbeTag());
      wifiLinkAliveSinceMs = now;
    }
    wifiDeadProbes        = 0;
    wifiDeadReconnectDone = false;
    wifiWitnessLogged     = false;
    wifiStarvedLogged     = false;
    if (linkProbeWired) {
      g_rtcEthDead.gateway = 0;   // TASK-3628: the wire works again
      if (ethReset) ethReset->limits.streakUsed = false;   // TASK-3740
      if (g_rtcEthDead.count > 0 && (uint32_t)(now - wifiLinkAliveSinceMs) >= WIFI_DEAD_RESTART_CLEAR_MIN * 60000UL) {
        g_rtcEthDead.count = 0;
        DebugTln(F("Eth: wire alive for an hour, dead-link restart count cleared"));
      }
    }
    if (!linkProbeWired && wifiDeadRestarts > 0   // the count is of WiFi restarts: a live wire says nothing about them
        && (uint32_t)(now - wifiLinkAliveSinceMs) >= WIFI_DEAD_RESTART_CLEAR_MIN * 60000UL) {
      DebugTln(F("WiFi: link alive for an hour, dead-link restart count cleared"));
      wifiDeadRestarts        = 0;
      wifiCappedReconnectDone = false;
      writeWifiDeadRestarts(0);
    }
    return;
  }
  if (wifiArmedGateway == 0) return;   // no gateway answered yet: check stays off

  if (wifiDeadProbes < 255) wifiDeadProbes++;
  if (wifiDeadProbes == 1 && !wifiWitnessLogged) {
    if (appStarved) {
      DebugTf(PSTR("WiFi: web requests come in but no answer goes out and MQTT cannot send, memory low (largest block %u B): counted as dead (acting after %u checks)\r\n"),
              (unsigned)maxBlock, (unsigned)WIFI_PROBE_FAILS_TO_ACT);
    } else if (!linkProbeWired) {
      DebugTf(PSTR("WiFi: gateway %u.%u.%u.%u stopped answering ping (acting after %u probes)\r\n"),
              WIFI_IP4_ARGS(wifiArmedGateway), (unsigned)WIFI_PROBE_FAILS_TO_ACT);
    } else if (!wifiDeadReconnectDone) {   // once per dead streak
      DebugTf(PSTR("Eth: gateway stopped answering (verdict after %u probes)\r\n"), (unsigned)WIFI_PROBE_FAILS_TO_ACT);
    }
  }
  // TASK-3709: a board that hangs after a software restart counts as "cap reached": reconnect only.
  const bool noRestart = restartNeedsPowerCut();
  const uint8_t restarts = linkProbeWired ? 0 : noRestart ? (uint8_t)WIFI_DEAD_RESTART_CAP : wifiDeadRestarts;
  const uint8_t action = linkDeadDecide(true, wifiDeadProbes, appJudged ? appProgress : wifiLanTrafficSeen(), restarts, wifiDeadReconnectDone,
                                        wifiCappedReconnectDone, (uint32_t)(now - wifiCappedReconnectMs));
  if (action == LINK_DEAD_COUNTING) return;
  const uint8_t deadProbes = wifiDeadProbes;   // for the record of the wired link
  wifiDeadProbes = 0;

  if (action == LINK_DEAD_HOLD_WITNESS) {
    if (!wifiWitnessLogged) {   // once, until the gateway answers again
      wifiWitnessLogged = true;
      DebugTf(PSTR("%s: gateway silent but MQTT, REST or port 25238 traffic flows, no action\r\n"), linkProbeTag());
    }
    return;
  }
  wifiWitnessLogged = false;
  if (appStarved && wifiLanTrafficSeen()) wifiAppHeldBack = true;   // the old rules would have held this step back
  // [eth-dead-verdict:start]
  // TASK-3628 (ADR-364): a dead verdict on the wire, once per dead streak. First a reset of the network chip (TASK-3740);
  // the other steps when that may not run, or later when it did not help.
  if (linkProbeWired) {
    if (wifiDeadReconnectDone) return;   // reported; quiet until the gateway answers again
    wifiDeadReconnectDone = true;
    if (wifiArmedGateway != 0) g_rtcEthDead.gateway = wifiArmedGateway;   // before the reset: it may end without a dead step
    if (!ethResetBegin(ETH_RESET_BY_VERDICT, deadProbes)) ethDeadStep(deadProbes, false, true);
    return;
  }
  // [eth-dead-verdict:end]
  // Cap reached: no more restarts, and at most one forced reconnect per
  // WIFI_CAPPED_RECONNECT_MIN so a false verdict cannot bounce every session.
  if (action == LINK_DEAD_CAPPED_WAIT) return;
  if (action == LINK_DEAD_CAPPED_STEP) {
    if (noRestart) DebugTln(F("WiFi: no traffic, no restart on this board, reconnecting only"));
    else DebugTf(PSTR("WiFi: no traffic, restart cap (%u) reached, reconnecting only\r\n"),
                 (unsigned)WIFI_DEAD_RESTART_CAP);
    wifiCappedReconnectDone = true;
    wifiCappedReconnectMs   = now;
    wifiDeadLinkReconnect();
    return;
  }
  if (action == LINK_DEAD_FIRST_STEP) {
    if (appStarved) DebugTln(F("WiFi: no web request was answered for 8 checks, forcing a reconnect"));
    else DebugTln(F("WiFi: connected but no traffic, forcing a reconnect"));
    wifiDeadLinkReconnect();
    return;
  }
  wifiDeadRestarts++;
  writeWifiDeadRestarts(wifiDeadRestarts);
  if (appStarved) {
    wifiMarkSkipPortal();   // TASK-1455
    doRestart("WiFi: app starved, no progress");
    return;
  }
  wifiMarkSkipPortal();   // TASK-1455
  doRestart("WiFi: connected but no traffic");
}

// TASK-2026: a probe that cannot run for lack of memory ('heap not healthy', 'no pcb', 'no echo buffer') is skipped,
// not counted, so a router-side outage during a busy heap does not count against the link. But when the heap is
// starved as well (largest free block below WIFI_STARVED_MAXBLOCK) the network cannot work at all, and with the
// skip the unit stayed unreachable without any recovery (.61, no PSRAM, BLE on, beta.370: 13 min until a USB reset;
// the loop kept feeding both watchdogs). Then the probe counts as dead and the existing path takes over: 8 in a row,
// a forced reconnect, then a restart, capped at WIFI_DEAD_RESTART_CAP. Only once the check is armed (a gateway
// answered since boot). Returns true when the probe was counted.
static bool wifiProbeStarvedDead(PGM_P why)
{
  const uint32_t maxBlock = platformMaxFreeBlock();
  if (!linkProbeUnrunnableCountsDead(wifiArmedGateway != 0, maxBlock)) return false;
  if (!wifiStarvedLogged && !ethAppJudged()) {   // while the app is judged the miss is forgotten
    wifiStarvedLogged = true;
    DebugTf(PSTR("%s: gateway probe not possible (%s), heap starved (largest block %u B): counted as dead\r\n"),
            linkProbeTag(), why, (unsigned)maxBlock);
  }
  handleWifiProbeVerdict(false);
  return true;
}

// A probe that could not be made or sent for lack of memory. On the wire it counts as unanswered (ADR-382 section 3): the
// verdict there starts with a chip reset, and the witnesses still stop it. On WiFi only a starved heap makes it count.
static void linkProbeNoMemory(PGM_P why)
{
  if (linkProbeWired) handleWifiProbeVerdict(false);
  else if (!wifiProbeStarvedDead(why)) wifiProbeSkipped(why);
}

// The probe itself, shared by the check of every minute, the extra probes on a silent wire and a chip reset that waits for
// the gateway (TASK-3740).
#define LINK_PROBE_RUNS        0
#define LINK_PROBE_ANSWERED    1
#define LINK_PROBE_SILENT      2
#define LINK_PROBE_STALLED     3   // the loop stood still during the probe: its result says nothing
#define LINK_PROBE_NO_BUFFER   4   // heard nothing and could not send everything
#define LINK_PROBE_NO_PCB      5
#define LINK_PROBE_NO_WIRE     6

static uint8_t linkProbeStart(uint32_t gateway, uint32_t now)
{
  wifiEchoSeqBase = (uint16_t)(wifiEchoSeqBase + WIFI_PROBE_PINGS);
  if (!platformGatewayProbeBegin(gateway, wifiEchoSeqBase)) return LINK_PROBE_NO_PCB;
  // TASK-3628 U1b: the wired probe leaves over the wire or not at all. An unbound pcb would follow the default route.
  if (linkProbeIsWired() && !platformGatewayProbeBindTo(linkProbeWiredNetif())) {
    (void)platformGatewayProbeEnd();
    return LINK_PROBE_NO_WIRE;
  }
  wifiProbeOpen       = true;
  wifiProbeStartMs    = now;
  wifiProbeTarget     = gateway;
  wifiEchoSent        = 0;
  wifiEchoAllocFailed = false;
  wifiEchoNextMs      = now;
  return LINK_PROBE_RUNS;
}

// Called while a probe is open: sends the next echo, or ends the probe and returns its result.
static uint8_t linkProbeStep(uint32_t now)
{
  if ((uint32_t)(now - wifiProbeStartMs) > WIFI_PROBE_MAX_SPAN_MS) {
    wifiLinkProbeAbort();
    return LINK_PROBE_STALLED;
  }
  if ((int32_t)(now - wifiEchoNextMs) < 0) return LINK_PROBE_RUNS;
  if (wifiEchoSent < WIFI_PROBE_PINGS) {
    if (!platformGatewayProbeSend((uint16_t)(wifiEchoSeqBase + wifiEchoSent))) wifiEchoAllocFailed = true;
    wifiEchoSent++;
    wifiEchoNextMs = now + WIFI_PROBE_SPACING_MS;
    return LINK_PROBE_RUNS;
  }
  const uint8_t replies = platformGatewayProbeEnd();
  wifiProbeOpen = false;
  if (replies != 0) return LINK_PROBE_ANSWERED;
  return wifiEchoAllocFailed ? LINK_PROBE_NO_BUFFER : LINK_PROBE_SILENT;
}

// [eth-reset-run:start]
// TASK-3740 (ADR-372): the part of the chip reset that runs from the loop.
// Every 5 s from loopEthernet() while the wire is the active link: the two early triggers. leaving: the link read down at
// two checks in a row, or was lost three times in 30 s (TASK-3485), and WiFi would take over now; then one bad sample is enough. True: a reset started.
bool ethChipPoll(bool linkUp, bool hasAddress, bool leaving)
{
  if (!ethReset || !linkProbeWired) return false;
  EthReset &r = *ethReset;
  const uint32_t now = millis();
  bool works = false;
  if (ethChipMayRead()) {
    const EthChipSample s = ethChipTake(linkUp);
    if (s.bad && s.bad != r.registers.lastBad) {   // not every 5 s: a chip that may not be reset any more stays bad
      DebugTf(PSTR("Eth: network chip registers differ, bad %02X (ver %02X phy %02X mr %02X rxbuf %02X simr %02X sr %02X, link %u)\r\n"),
              (unsigned)s.bad, (unsigned)s.versionr, (unsigned)s.phycfgr, (unsigned)s.snMr, (unsigned)s.snRxBuf,
              (unsigned)s.simr, (unsigned)s.snSr, s.linkUp ? 1u : 0u);
    }
    if (ethChipWatchAdd(r.registers, now, s) || (leaving && s.bad)) {
      r.badRegisters = s.bad;
      if (ethResetBegin(ETH_RESET_BY_REGISTERS, 0)) return true;
    }

    uint16_t pointer = 0;
    if (linkUp && wifiArmedGateway != 0 && getHeapHealth() == HEAP_HEALTHY && ethChipRxPointer(&pointer)) {
      ethSilentPointer(r.silent, now, pointer);
    } else {
      memset(&r.silent, 0, sizeof(r.silent));
    }
    works = linkUp && hasAddress && s.bad == 0 && wifiDeadProbes == 0 && r.silent.missed == 0 && !wifiDeadReconnectDone;
  }
  // An hour of a working wire clears the counts. The restart count here only for a gateway that never answers ping; with an
  // answer handleWifiProbeVerdict() does it.
  if (!works) {
    r.limits.troubleMs = now;
  } else if ((uint32_t)(now - r.limits.troubleMs) >= ETH_RESET_HOUR_MS) {
    r.limits.failed = 0;
    if (wifiArmedGateway == 0) g_rtcEthDead.count = 0;
  }
  return false;
}

// The silent wire: extra probes back to back once the receive pointer stands still. They do not count for the verdict.
static void ethSilentProbeStart(uint32_t now)
{
  if (!ethReset || !linkProbeWired || wifiArmedGateway == 0 || !ethSilentWantsProbe(ethReset->silent, now)) return;
  if (!ethResetAllowed(ethReset->limits, ETH_RESET_BY_SILENCE, now) || getHeapHealth() != HEAP_HEALTHY) return;
  const uint32_t gateway = linkProbeWiredGateway();
  if (gateway == wifiArmedGateway && linkProbeStart(gateway, now) == LINK_PROBE_RUNS) ethReset->extraProbe = true;
  else memset(&ethReset->silent, 0, sizeof(ethReset->silent));   // cannot probe now: wait another 20 s, not one loop pass
}

// A probe ended with or without a reply. The pointer is read once more right before the decision.
static void ethSilentProbeResult(uint32_t startMs, bool answered)
{
  if (!ethReset || !linkProbeWired || ethResetBusy()) return;
  EthReset &r = *ethReset;
  const uint32_t now = millis();
  if (!ethSilentProbeEnded(r.silent, now, startMs, answered)) return;
  uint16_t pointer = 0;
  if (!ethChipMayRead() || !ethChipRxPointer(&pointer)) return;
  ethSilentPointer(r.silent, now, pointer);
  if (r.silent.missed != 0) (void)ethResetBegin(ETH_RESET_BY_SILENCE, ETH_SILENT_PROBES);
}

// May a failed reset off the wire end in a restart of the unit? Not while WiFi is connected (a stored network that cannot be
// reached does not count), not on a board that hangs after one, and at most WIFI_DEAD_RESTART_CAP times.
static bool ethAwayMayRestart()
{
  return WiFi.status() != WL_CONNECTED && !restartNeedsPowerCut() && g_rtcEthDead.count < WIFI_DEAD_RESTART_CAP;
}

// ADR-400 point 1: the cable worked since the start, is back in, and a restart of the unit may follow. The ONE place that says
// so: both places that open the emergency network (setup portal or access point) ask it, and the restart itself. The link also
// counts as up while our own reset or its result makes it read down.
static bool ethAwayLinkThere()
{
  return ethResetBusy() || ethReset->away.stopped || ethReset->away.restart || !ethLinkIsOut();
}
static bool ethRestartFirst()
{
  return ethReset && !linkProbeWired && ethReset->away.left && ethAwayMayRestart() && ethAwayLinkThere();
}

// Asked right before the emergency network opens. True: not yet, the restart comes first.
static bool ethEmergencyWaits()
{
  if (!ethReset) return false;
  EthAwayWatch &w = ethReset->away;
  const bool waits = ethRestartFirst() && ethAwayNetworkWaits(w, millis(), ethResetBusy(), ethHasAddress());
  if (waits && !w.waits) {
    DebugTln(F("Eth: the cable is back without a connection, the emergency network waits for a restart"));
  } else if (!waits && w.waits) {
    DebugTf(PSTR("Eth: the emergency network opens now: %s\r\n"), !ethAwayMayRestart() ? "no restart is possible"
            : !ethAwayLinkThere() ? "the cable is out" : "not back on the cable in time");
  }
  w.waits = waits;
  return waits;
}
static bool ethEmergencyWaitEnded() { return ethReset && ethReset->away.waits && !ethEmergencyWaits(); }

// The restart of a unit that is off the wire. The record is in flash first, inside its limit of writes per start. As a follow-up
// it leaves "first" alone, which can be the dead verdict of an earlier start.
static void ethAwayRestart()
{
  if (!ethReset->away.left) { ethDeadRestart(); return; }
  linkDeadRecordVerdict(0, LINK_DEAD_STEP_RESTART, ethReset->away.stored || linkDeadRecordHoldsVerdict(), true);
  g_rtcEthDead.count++;
  // no wifiMarkSkipPortal(): after this restart the emergency network has to open (ADR-400 point 5)
  doRestart("Ethernet: cable back without an address");
}

// ADR-382 section 1: the wire is not in use. WiFi, MQTT, the access point and the portal go on during this reset, so nothing
// here touches the probe of WiFi, its armed gateway or the services.
void ethAwayPoll(bool linkUp, bool hasAddress)
{
  if (!ethReset || linkProbeWired || ethResetBusy()) return;
  EthReset &r = *ethReset;
  const uint32_t now = millis();
  const bool mayRead = ethChipMayRead();
  // ADR-386: the restart that is due waits for a device on our access point or the setup portal, now or in the last 60 s:
  // somebody may be typing the WiFi password. An open portal without a device does not hold it: without stored WiFi it stays
  // open as long as the cable is away. The registers are read again first; a driver that does not run counts as bad whatever
  // they say.
  const bool deviceNear = ethAwayDeviceNear(r.away, now, WiFi.softAPgetStationNum() != 0);
  // ADR-400: also with a good chip, and whatever the chip or the memory lets us read. Address and WiFi are those of this moment.
  ethAwayTrack(r.away, now, ethAwayLinkThere(), WiFi.status() == WL_CONNECTED, hasAddress);
  const bool restartFirst = ethRestartFirst();
  if (restartFirst && !deviceNear && ethAwayRestartDue(r.away, now, linkUp || r.away.stopped)) {
    DebugTf(PSTR("Eth: no address %lu s after the cable came back, restarting before the emergency network opens\r\n"),
            (unsigned long)((now - r.away.backMs) / 1000));
    ethAwayRestart();
  }
  if (r.away.restart && mayRead && !deviceNear) {
    r.away.restart = ethAwayMayRestart() && (r.away.stopped || ethChipTake(linkUp).bad != 0);
    if (r.away.restart) ethAwayRestart();
  }
  const bool reset = ethAwayWantsReset(r.away, now, linkUp, hasAddress, ethWireIsHeld(), mayRead, linkLwipSlow(), getHeapHealth() == HEAP_HEALTHY);
  if (!reset && !r.away.lowHeap) return;
  if (restartFirst && (uint32_t)(now - r.away.backMs) >= ETH_AWAY_LAST_RESET_MS) return;   // too late, the restart comes first
  if (!reset) { ethLogResetHeld(r.log, platformUptimeSeconds()); return; }   // TASK-3790: only written down
  r.away.resetCounts = restartFirst;
  if (!r.away.stored) {   // at most once per boot, and never over a dead verdict, of this boot or an earlier one
    r.away.stored = true;
    if (!linkDeadRecordHoldsVerdict()) linkDeadRecordVerdict(0, LINK_DEAD_STEP_CHIP, false, true);
  }
  r.away.restart = false;
  if (r.resets < 0xFF) r.resets++;
  r.lastTrigger = ETH_RESET_BY_NO_ADDRESS;
  r.badRegisters = ethChipTake(linkUp).bad;   // TASK-3790: only written down, the reset comes whatever they say
  ethResetStart(r.m, ETH_RESET_BY_NO_ADDRESS, 0, linkUp, false, now);
  DebugTf(PSTR("Eth: link up but no address, registers bad %02X, resetting the network chip (reset %u of this boot)\r\n"),
          (unsigned)r.badRegisters, (unsigned)r.resets);
}

// It ended. Success: loopEthernet() finds link and address and goes back to the wire.
static void ethAwayEnded(uint8_t result)
{
  EthReset &r = *ethReset;
  const uint32_t now = millis();
  r.away.ended    = true;
  r.away.endedMs  = now;
  r.away.stopped  = (result == ETH_RESET_FAILED_STOPPED);
  r.away.counting = false;
  ethResetCameBack(false);
  if (result == ETH_RESET_DONE) {
    if (r.succeeded < 0xFF) r.succeeded++;
    DebugTf(PSTR("Eth: the network chip works again, %lu ms\r\n"), (unsigned long)(now - r.m.beginMs));
    return;
  }
  r.away.failed = r.away.resetCounts;
  const bool linkUp  = !r.away.stopped && ethLinkIsUp();
  const bool chipBad = ethChipMayRead() && ethChipTake(linkUp).bad != 0;
  r.away.restart = (r.away.stopped || chipBad) && ethAwayMayRestart();
  DebugTf(PSTR("Eth: chip reset without a wired address, driver %s, chip %s, %s\r\n"), r.away.stopped ? "stopped" : "runs",
          chipBad ? "bad" : "good", (r.away.restart || (r.away.failed && ethRestartFirst())) ? "restart is due" : "next try in 15 minutes");
}

// The reset has ended: go on, or take the next step (ADR-372 section 3).
static void ethResetEnded(uint8_t result)
{
  if (!linkProbeWired) { ethAwayEnded(result); return; }
  EthReset &r = *ethReset;
  const uint32_t now = millis();
  const bool probed = r.m.answered;
  const bool stopped = (result == ETH_RESET_FAILED_STOPPED);
  r.away.stopped = stopped;   // when the wire is left with a stopped driver, the next try is 15 minutes away
  r.away.ended   = stopped;
  r.away.endedMs = now;
  wifiLinkProbeAbort();
  ethResetWatchClear(r);
  ethResetCameBack(result == ETH_RESET_DONE);
  if (result == ETH_RESET_DONE) {
    if (r.succeeded < 0xFF) r.succeeded++;
    DebugTf(PSTR("Eth: the network chip works again, %lu ms\r\n"), (unsigned long)(now - r.m.beginMs));
    if (probed) handleWifiProbeVerdict(true);   // clears the dead streak
    startMQTT();
    return;
  }
  r.limits.troubleMs = now;
  if (!r.m.retry && r.limits.failed < 0xFF) r.limits.failed++;
  // The link of this moment: the cable can have gone during the reset. A chip that may not be read is not proven bad.
  const bool linkUp  = !stopped && ethLinkIsUp();
  const bool chipBad = ethChipMayRead() && ethChipTake(linkUp).bad != 0;
  const uint8_t next = ethResetNext(r.m, !linkUp, stopped, chipBad, wifiCredsStored, g_rtcEthDead.count < WIFI_DEAD_RESTART_CAP);
  DebugTf(PSTR("Eth: chip reset failed, driver %s, chip %s, next %u\r\n"), stopped ? "stopped" : "runs", chipBad ? "bad" : "good", (unsigned)next);
  if (next == ETH_NEXT_LINK_LOST) { ethLeaveLostWire(); return; }
  if (next == ETH_NEXT_STEP || (next == ETH_NEXT_PARK && !r.m.retry)) {
    ethDeadStep(r.m.deadProbes, true, r.m.trigger == ETH_RESET_BY_VERDICT);
  }
  if (next == ETH_NEXT_PARK) ethResetPark(r.m, now);
  // The 8 minute clock keeps running: the probe of the minute that was due during the reset counts, and the rhythm stays.
  if (next == ETH_NEXT_WATCH && wifiArmedGateway != 0 && (int32_t)(now - wifiProbeNextMs) >= 0) {
    wifiProbeNextMs += WIFI_PROBE_INTERVAL_SEC * 1000UL;
    handleWifiProbeVerdict(false);
  }
}

// Every loop pass. True while a reset runs: then nothing else judges the wire. Off the wire an open probe is one of WiFi.
static bool ethResetRun()
{
  if (!ethResetBusy()) return false;
  EthReset &r = *ethReset;
  const uint32_t now = millis();
  if (linkProbeWired && r.m.state == ETH_RESET_WAIT_UP && !linkLwipSlow()) {
    if (wifiProbeOpen) {
      if (linkProbeStep(now) == LINK_PROBE_ANSWERED) r.m.answered = true;
    } else if (ethResetWantsProbe(r.m, now)) {
      const uint32_t gateway = linkProbeWiredGateway();
      if (gateway != 0) (void)linkProbeStart(gateway, now);
    }
  }
  const bool parked = (r.m.state == ETH_RESET_PARKED);
  if (parked && (linkLwipSlow() || !ethChipMayRead())) return true;   // a new try passes the same gates as the first
  const uint8_t result = ethResetStep(now);
  if (parked && r.m.state != ETH_RESET_PARKED && r.resets < 0xFF) r.resets++;
  if (result != ETH_RESET_GOES_ON) ethResetEnded(result);
  return true;
}

void ethResetInfo(EthResetInfo *out)
{
  if (!ethReset) { memset(out, 0, sizeof(*out)); return; }
  *out = { ethReset->resets, ethReset->succeeded, ethReset->lastTrigger, ethReset->badRegisters };
}
// A copy, for the answer of device/info. False: this unit has no network chip.
bool ethLogCopy(EthLog *out)
{
  if (!ethReset) return false;
  *out = ethReset->log;
  out->readS  = platformUptimeSeconds();   // after the copy, so that no time in it is later
  out->mqttOn = settings.mqtt.bEnable;
  return true;
}
// [eth-reset-run:end]

// Called from loopWifi() while the link is up and the state machine is idle.
static void wifiLinkProbeTick()
{
  const uint32_t now = millis();
  if (!wifiDeadRestartsLogged) {
    wifiDeadRestartsLogged = true;
    if (wifiDeadRestarts > 0) {
      DebugTf(PSTR("WiFi: %u dead-link restart(s) since the link was last alive for an hour (cap %u)\r\n"),
              (unsigned)wifiDeadRestarts, (unsigned)WIFI_DEAD_RESTART_CAP);
    }
  }
  if (!wifiProbeScheduled) {   // first idle pass after boot, a reconnect or a transport switch
    wifiProbeScheduled = true;
    wifiProbeNextMs = now + WIFI_PROBE_INTERVAL_SEC * 1000UL;
    return;
  }

  if ((int32_t)(now - wifiProbeNextMs) >= 0 && ethAppStarvedCheck(now)) return;   // TASK-3838 (ADR-399)

  // TASK-3628: every probe shim takes the lwIP core lock without a time limit. While the lwIP thread owes an answer none
  // is called (an open probe stays parked; the span check below drops it later). A probe that is due then counts as
  // unanswered once the thread has been silent for LINK_HB_STUCK_MS.
  if (linkProbeWired && linkLwipSlow()) {
    if ((int32_t)(now - wifiProbeNextMs) < 0 || !linkHbWaitsFor(linkHb, now, LINK_HB_STUCK_MS)) return;
    wifiProbeNextMs = now + WIFI_PROBE_INTERVAL_SEC * 1000UL;
    handleWifiProbeVerdict(false);
    return;
  }

  if (wifiProbeOpen) {
    const uint32_t startMs = wifiProbeStartMs;
    const uint8_t result = linkProbeStep(now);
    if (result == LINK_PROBE_RUNS) return;
    const bool extra = ethReset && ethReset->extraProbe;   // TASK-3740: a missed extra probe does not count here
    if (extra) ethReset->extraProbe = false;
    if (result == LINK_PROBE_STALLED) return;
    if (result == LINK_PROBE_NO_BUFFER) {
      if (!extra) linkProbeNoMemory(PSTR("no echo buffer"));
      return;
    }
    const bool answered = (result == LINK_PROBE_ANSWERED);
    if (!extra) wifiProbeSkipLogged = false;
    if (answered || !extra) handleWifiProbeVerdict(answered);
    ethSilentProbeResult(startMs, answered);
    return;
  }

  if ((int32_t)(now - wifiProbeNextMs) < 0) {
    ethSilentProbeStart(now);
    return;
  }
  wifiProbeNextMs = now + WIFI_PROBE_INTERVAL_SEC * 1000UL;

  // Read once per probe, not per loop pass: it reads the active interface's address fields.
  const uint32_t gateway = linkProbeWired ? linkProbeWiredGateway() : platformWifiGatewayV4();
  if (gateway == 0) {   // static IP without a gateway: nothing to probe
    // TASK-3740: a wire that had a gateway and has no address now is as silent as one that does not answer
    if (linkProbeWired && wifiArmedGateway != 0 && !ethHasAddress()) handleWifiProbeVerdict(false);
    return;
  }
  if (wifiArmedGateway != 0 && gateway != wifiArmedGateway) {
    if (linkProbeWired) {
      DebugTln(F("Eth: gateway address changed, dead-link check disarmed"));
    } else {
      DebugTf(PSTR("WiFi: gateway address changed to %u.%u.%u.%u, dead-link check disarmed\r\n"),
              WIFI_IP4_ARGS(gateway));
    }
    wifiArmedGateway      = 0;
    wifiDeadProbes        = 0;
    wifiDeadReconnectDone = false;
    wifiWitnessLogged     = false;
    wifiAppHeldBack       = false;
  }
  if (linkProbeWired) ethDeadRestoreArmed(gateway, now);   // TASK-3628: before the heap check, which needs an armed check
  // TASK-2026: counted as dead when the heap is also starved. The wire asks all the same while a block is left for the ping.
  if (getHeapHealth() != HEAP_HEALTHY && !(linkProbeWired && platformMaxFreeBlock() >= WIFI_STARVED_MAXBLOCK)) {
    if (!wifiProbeStarvedDead(PSTR("heap not healthy"))) wifiProbeSkipped(PSTR("heap not healthy"));
    return;
  }

  const uint8_t result = linkProbeStart(gateway, now);
  if (result == LINK_PROBE_NO_PCB) {
    linkProbeNoMemory(PSTR("no pcb"));
  } else if (result == LINK_PROBE_NO_WIRE) {
    wifiProbeSkipped(PSTR("no wired interface"));
  }
}

// The link came back through loopWifi(): a fresh dead streak and alive window, first probe
// one interval from now. Arming and wifiDeadReconnectDone stay: a reconnect that did not
// bring traffic back leads to the restart.
static void wifiLinkProbeOnReconnect()
{
  // TASK-2026 run 3 (.63): under a starved heap the AP dropped the association every ~4 min, and this reset kept the
  // dead streak under 8 for 30 min, so a starved, unreachable unit was never recovered. While the heap is starved
  // (largest free block below WIFI_STARVED_MAXBLOCK) a re-association is part of the symptom: the streak continues.
  const uint32_t maxBlock = platformMaxFreeBlock();
  if (linkStreakResetsOnReconnect(maxBlock)) {
    wifiDeadProbes = 0;
  } else if (wifiDeadProbes > 0) {
    DebugTf(PSTR("WiFi: re-associated while the heap is starved (largest block %u B), dead-link streak kept at %u\r\n"),
            (unsigned)maxBlock, (unsigned)wifiDeadProbes);
  }
  wifiLinkAliveSinceMs = millis();
  wifiProbeScheduled   = false;
}

// WIFI_FAILED: true when loopWifi() must keep retrying instead of restarting (a forced
// dead-link reconnect failed while the restart cap is reached). Otherwise a restart that a
// forced reconnect led to is counted toward the cap.
static bool wifiDeadLinkFailedRetry()
{
  if (restartNeedsPowerCut()) {   // TASK-3709: never a software restart on this board
    DebugTln(F("WiFi: reconnect failed, no restart on this board, retrying"));
    return true;
  }
  if (!wifiDeadReconnectDone) return false;
  if (wifiDeadRestarts >= WIFI_DEAD_RESTART_CAP) {
    DebugTln(F("WiFi: reconnect failed, dead-link restart cap reached, retrying"));
    return true;
  }
  wifiDeadRestarts++;
  writeWifiDeadRestarts(wifiDeadRestarts);
  return false;
}
// TASK-1450 end

void loopWifi() {
  wifiLinkEventsLog();   // TASK-1446: every pass, before the Ethernet early return
  webRefusedNote();      // ADR-403: the same
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  // ADR-382: a chip reset while WiFi, the access point or the portal is in use, and the clocks behind its gates.
  if (ethReset && state.net.eMode != NET_ETHERNET) {
    linkStampTick();
    linkDriverStampTick();
    (void)ethResetRun();
  }
#endif
  // TASK-3618: while the config portal runs it owns the radio (its AP and station); no reconnect or AP fallback.
  if (s_wifiPortal != nullptr) { loopWifiPortal(); return; }
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  // When wired Ethernet is the active transport, the WiFi radio is powered down
  // by switchToEthernet() (WIFI_OFF). Do not run the reconnect state machine —
  // it would call WiFi.begin() and resurrect the station, fighting the wired
  // link. loopEthernet() owns the transition back to WiFi on cable removal.
  // A connected wired link also preempts the AP fallback: WIFI_OFF in
  // switchToEthernet() tears down the softAP, and this early return keeps the
  // AP-retry states dormant while Ethernet is active.
  // TASK-3628 U1b: the dead-link check follows the active transport. A switch drops its state, so each side starts
  // unarmed (a wire that was judged dead before is armed again, ethDeadRestoreArmed()).
  if (linkProbeFollowTransport(state.net.eMode == NET_ETHERNET)) {
    linkStampTick();   // before the probe: it decides whether lwIP may be called
    linkDriverStampTick();
    if (!ethResetRun()) wifiLinkProbeTick();   // TASK-3740: no judgement while the network chip is being reset
    return;
  }
#endif
  // TASK-3718: a radio that did not start when the cable went (switchToWiFi()) is started here; without it neither the
  // station nor the fallback access point can come up. Costs one flag test when the radio runs.
  static uint32_t radioTryMs = 0;   // a plain time: DECLARE_TIMER_SEC takes 8 bytes of static RAM more
  if (s_wifiRadioStopped && (uint32_t)(millis() - radioTryMs) >= 5000) {
    radioTryMs = millis();
    if (wifiRadioOn() && wifiBootConnectPending != WIFI_PENDING_START) {   // the begin() of switchToWiFi() did nothing on the stopped radio
      platformWifiPreferStrongestAp();
      WiFi.begin();
    }
  }
  if (wifiBootConnectPending == WIFI_PENDING_START) {   // TASK-3485: wifiStartPortalInstead()
    if (s_wifiRadioStopped) return;   // tried again every 5 s above; nothing starts the radio once the portal is open
    wifiCredsStored = platformWifiStoredInDriver();   // TASK-3339: the driver runs now, so no guess
    if (!wifiCredsStored && ethEmergencyWaits()) return;  // ADR-400: only the portal waits, a stored network is tried at once
    wifiBootConnectPending = WIFI_PENDING_NONE;
    DebugTln(wifiCredsStored ? F("WiFi: cable lost, starting WiFi") : F("WiFi: cable lost and no network stored, opening the setup portal"));
    if (!wifiCredsStored) {
      server.end();   // the portal needs port 80 and says nothing when it cannot have it; handleWebserverListener() takes it back
      DebugTf(PSTR("WiFi: our web server is %s, port 80 is for the portal\r\n"), server.state() == LISTEN ? "STILL LISTENING" : "closed");
    }
    const uint32_t t0 = millis();
    startWiFi(CSTR(settings.sHostname), 240);
    DebugTf(PSTR("WiFi: start after the cable held the loop for %lu ms\r\n"), (unsigned long)(millis() - t0));
    return;
  }
  DECLARE_TIMER_SEC(timerWifiRetry,  30, CATCH_UP_MISSED_TICKS);
  DECLARE_TIMER_SEC(timerAPRetry,   300, CATCH_UP_MISSED_TICKS);  // 5 min between AP→WiFi retries
  DECLARE_TIMER_SEC(timerAPConnWait, 30, CATCH_UP_MISSED_TICKS);  // 30 s to wait for reconnect from AP

  // TASK-3618: startWiFi() started the association with the saved network and did not wait for it.
  if (wifiBootConnectPending) {
    wifiBootConnectPending = WIFI_PENDING_NONE;
    wifiRetryCount = 0;
    RESTART_TIMER(timerWifiRetry);
    wifiState = (WiFi.status() == WL_CONNECTED) ? WIFI_RECONNECTED : WIFI_CONNECTING;
  }

  switch (wifiState) {
    case WIFI_IDLE:
      if (WiFi.status() != WL_CONNECTED) {
        DebugTln(F("WiFi: connection lost, starting non-blocking reconnect"));
        wifiLinkProbeAbort();   // TASK-1450: a probe across the drop says nothing
        wifiRetryCount = 0;
        wifiState = WIFI_DISCONNECTED;
      } else {
        wifiLinkProbeTick();   // TASK-1450
      }
      break;

    case WIFI_DISCONNECTED:
      DebugTf(PSTR("WiFi: reconnect attempt %d starting for hostname [%s]\r\n"),
              wifiRetryCount + 1,
              CSTR(settings.sHostname));
      platformSetHostname(CSTR(settings.sHostname));
      platformWifiPreferStrongestAp();
      WiFi.begin();  // uses stored credentials
      RESTART_TIMER(timerWifiRetry);
      wifiState = WIFI_CONNECTING;
      break;

    case WIFI_CONNECTING:
      if (WiFi.status() == WL_CONNECTED) {
        wifiState = WIFI_RECONNECTED;
        wifiRetryCount = 0;
      } else if (DUE(timerWifiRetry) || ethEmergencyWaitEnded()) {
        wifiRetryCount++;
        DebugTf(PSTR("WiFi: connect attempt %d failed\r\n"), wifiRetryCount);
        if (ethHeldAttemptGivesUp(wifiRetryCount)) ethDeadRestart();   // TASK-3628: does not return
        wifiState = (WifiState_t)wifiNextStateAfterFailedAttempt(wifiRetryCount, settings.wifi.bNoPortal);
        if (wifiState == WIFI_AP_FALLBACK && ethEmergencyWaits()) wifiState = WIFI_DISCONNECTED;   // ADR-400: go on trying
        if (wifiState == WIFI_AP_FALLBACK) {
          DebugTln(F("WiFi: retries exhausted, entering AP fallback mode"));
          startAPFallback();
          RESTART_TIMER(timerAPRetry);
        }
      }
      break;

    case WIFI_RECONNECTED:
      ethForgetWifiDns();       // TASK-3740
      ethHeldAttempt = false;   // TASK-3628: from here on the WiFi check judges this link by its own rules
      // Re-apply the configured hostname so the next DHCP exchange uses it.
      // No SDK DHCP calls here: the SDK already handled DHCP as part of the
      // association triggered by WiFi.begin() in WIFI_DISCONNECTED. See
      // TASK-432 for why platformRestartDHCP() was removed (it took DHCP
      // ownership away from the SDK and broke setAutoReconnect-driven DHCP
      // on subsequent reassociations).
      stopAPFallback();  // tear down AP if it was active
      platformSetHostname(CSTR(settings.sHostname));
      platformWifiDisableSleep();  // re-assert: modem-sleep can reset across reassociation (TASK-817)
      startTelnet();
      // OTGWstream is auto-started by handleOTGW() in the main loop
      startMQTT();
      startWebSocket();
      wifiLinkProbeOnReconnect();   // TASK-1450
      wifiState = WIFI_IDLE;
      DebugTf(PSTR("WiFi: reconnected, services restarted; IP=%s\r\n"),
              WiFi.localIP().toString().c_str());
      break;

    case WIFI_FAILED:
      // TASK-1450: when the dead-link check forced this reconnect, the restart counts toward
      // its cap; at the cap keep retrying instead of restarting.
      if (wifiDeadLinkFailedRetry()) {
        wifiRetryCount = 0;
        wifiState = WIFI_DISCONNECTED;
        break;
      }
      wifiMarkSkipPortal();   // TASK-1455
      doRestart("WiFi: too many reconnect failures");
      break;

    case WIFI_AP_FALLBACK:
      // Periodically attempt to reconnect to the configured WiFi network
      if (WiFi.status() == WL_CONNECTED) {   // TASK-3881: the WiFi core also tries by itself, until our first disconnect()
        DebugTln(F("WiFi AP: WiFi is back"));
        wifiState = WIFI_RECONNECTED;
        wifiRetryCount = 0;
      } else if (DUE(timerAPRetry)) {
        DebugTln(F("WiFi AP: 5-min timer — attempting WiFi reconnect"));
        platformSetHostname(CSTR(settings.sHostname));
        platformWifiPreferStrongestAp();
        WiFi.begin();  // uses stored credentials
        RESTART_TIMER(timerAPConnWait);
        wifiState = WIFI_AP_RETRY;
      }
      break;

    case WIFI_AP_RETRY:
    case WIFI_AP_JOINED:
      if (WiFi.status() == WL_CONNECTED) {
        DebugTln(F("WiFi AP: WiFi reconnected from AP mode"));
        wifiState = WIFI_RECONNECTED;
        wifiRetryCount = 0;
      } else if (DUE(timerAPConnWait)) {
        // TASK-3881: status() says connected only when the address is in, and 30 s can end between the join and the address.
        if (wifiState == WIFI_AP_RETRY && WiFi.STA.connected()) {
          DebugTln(F("WiFi AP: joined, waiting 30 s more for an address"));
          RESTART_TIMER(timerAPConnWait);
          wifiState = WIFI_AP_JOINED;
          break;
        }
        DebugTln(F("WiFi AP: WiFi reconnect timed out, staying in AP fallback"));
        wifiLinkMarkSelf(WIFI_SELF_AP_RETRY);   // TASK-1446: only applies if the link came up (connect without IP)
        WiFi.disconnect();
        RESTART_TIMER(timerAPRetry);
        wifiState = WIFI_AP_FALLBACK;
      }
      break;
  }
}

//===========================================================================================
// SAT enum stringifiers — used only by the welcome banner below. Short literal
// strings; the compiler dedupes and places them in flash via the literal pool.
static const char* satControlModeStr(SATControlMode m) {
  switch (m) {
    case SAT_MODE_OFF:        return "off";
    case SAT_MODE_CONTINUOUS: return "continuous";
    case SAT_MODE_PWM:        return "pwm";
  }
  return "?";
}
static const char* satBoilerStatusStr(SATBoilerStatus s) {
  switch (s) {
    case SAT_BS_OFF:               return "off";
    case SAT_BS_IDLE:              return "idle";
    case SAT_BS_PREHEATING:        return "preheat";
    case SAT_BS_AT_SETPOINT:       return "at_setpoint";
    case SAT_BS_MODULATING_UP:     return "mod_up";
    case SAT_BS_MODULATING_DOWN:   return "mod_down";
    case SAT_BS_IGNITION_SURGE:    return "ign_surge";
    case SAT_BS_STALLED_IGNITION:  return "stalled";
    case SAT_BS_ANTI_CYCLING:      return "anti_cycle";
    case SAT_BS_PUMP_STARTING:     return "pump_start";
    case SAT_BS_WAITING_FLAME:     return "wait_flame";
    case SAT_BS_OVERSHOOT_COOLING: return "over_cool";
    case SAT_BS_POST_CYCLE:        return "post_cycle";
    case SAT_BS_HEATING:           return "heating";
    case SAT_BS_COOLING:           return "cooling";
  }
  return "?";
}
static const char* satCycleClassStr(SATCycleClass c) {
  switch (c) {
    case SAT_CYCLE_NONE:      return "none";
    case SAT_CYCLE_GOOD:      return "good";
    case SAT_CYCLE_OVERSHOOT: return "overshoot";
    case SAT_CYCLE_UNDERHEAT: return "underheat";
    case SAT_CYCLE_SHORT:     return "short";
    case SAT_CYCLE_UNCERTAIN: return "uncertain";
    case SAT_CYCLE_UNDERHEAT_PWM: return "underheat_pwm";
    case SAT_CYCLE_INSUFFICIENT:  return "insufficient";
  }
  return "?";
}

//===========================================================================================
// Send the welcome banner to a freshly-connected telnet client.
// Called from the SimpleTelnet onConnect callback — receives client IP as const char*.
// Compact log-triage snapshot covering: firmware identity + reset reason, hostname/uptime,
// network transport (WiFi or Ethernet, AP-fallback if active), heap (computed fragmentation
// via platform_esp32.h helpers), heap-diag drop counters, PIC, OT-bus, MQTT, NTP, SAT
// control state, BLE sensor health (ESP32), and live state of every debug toggle. Each
// line is its own _debugPrintf_P / println so the 256-byte vsnprintf stack buffer is
// reclaimed between fields.
static void sendTelnetBanner(const char* ip)
{
  char rstReason[40];
  platformResetReason(rstReason, sizeof(rstReason));

  debugTelnet.println(F("\r\n============================================"));
  debugTelnet.println(F("  OpenTherm Gateway -- OTGW-firmware"));
  _debugPrintf_P(PSTR("  FW   : %s #%u  fs:%s\r\n"),
    _VERSION,
    (unsigned)_VERSION_BUILD,
    checklittlefshash() ? "ok" : "mismatch");
  _debugPrintf_P(PSTR("  Boot : %s\r\n"), rstReason);
  _debugPrintf_P(PSTR("  Host : %s   Up: %s   Reboots: %lu\r\n"),
    settings.sHostname,
    upTime().c_str(),
    (unsigned long)state.uptime.iRebootCount);
  debugTelnet.println(F("============================================"));
  debugTelnet.print(F("  Net  : "));
  debugTelnet.print(networkModeName());
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (state.net.eMode == NET_ETHERNET) {
    _debugPrintf_P(PSTR("   IP %s\r\n"), getActiveIP().c_str());
  } else
#endif
  {
    const int wifiRssi = WiFi.RSSI();
    _debugPrintf_P(PSTR("   SSID %s   RSSI %d dBm (%d%% %s)   IP %s\r\n"),
      WiFi.SSID().c_str(), wifiRssi, signal_quality_perc_quad(wifiRssi),
      dBmtoQuality(wifiRssi).c_str(), getActiveIP().c_str());
  }
  if (state.net.bAPFallback) {
    _debugPrintf_P(PSTR("         AP-Fallback active: %s\r\n"), state.net.sAPSSID);
  }
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (wifiStoreMisread) debugTelnet.println(F("         Stored WiFi: the flash record and the WiFi driver DISAGREE, please report this"));   // TASK-3339
  if (ethBootAddressMs) _debugPrintf_P(PSTR("         Started on the cable: link after %u ms, address after %u ms\r\n"), (unsigned)ethBootLinkMs, (unsigned)ethBootAddressMs);   // TASK-3339 AC7
  if (ethOffByGuard()) debugTelnet.println(F("         Ethernet is off: two starts in a row crashed. Switch the power off and on to use the cable again"));   // ADR-369
#endif
  printWifiLinkBanner();   // TASK-1446: Link + Drop lines (WiFi station record, also while wired)
  _debugPrintf_P(PSTR("  Heap : free %u  frag %u%%  minFree %u  maxBlk %u  sketchFree %u\r\n"),
    (unsigned)platformFreeHeap(),
    (unsigned)platformHeapFragmentation(),
    (unsigned)platformMinFreeHeap(),
    (unsigned)platformMaxFreeBlock(),
    (unsigned)platformFreeSketchSpace());
  // TASK-3652: the largest block at two boot points, from before any telnet client could connect (0 = not reached)
  _debugPrintf_P(PSTR("  Boot heap: maxBlk before WiFi %lu  at setup end %lu\r\n"),
    (unsigned long)state.heapdiag.iBootBlkPreWifi, (unsigned long)state.heapdiag.iBootBlkSetupEnd);
  _debugPrintf_P(PSTR("  Drops: ws %lu  mqtt %lu   low/warn/crit %lu/%lu/%lu   slow %lu   maxLoopGap %lu ms\r\n"),
    (unsigned long)state.heapdiag.iWsDropsTotal,
    (unsigned long)state.heapdiag.iMqttDropsTotal,
    (unsigned long)state.heapdiag.iEnteredLowCount,
    (unsigned long)state.heapdiag.iEnteredWarningCount,
    (unsigned long)state.heapdiag.iEnteredCriticalCount,
    (unsigned long)state.heapdiag.iDripSlowModeCount,
    (unsigned long)state.heapdiag.iMaxLoopGapMs);
  debugTelnet.println(F("--------------------------------------------"));
  _debugPrintf_P(PSTR("  PIC  : %s  v%s   id %s\r\n"),
    state.pic.sType, state.pic.sFwversion, state.pic.sDeviceid);
  _debugPrintf_P(PSTR("  OTbus: %s   GW-mode: %s   Boiler: %s  Thermostat: %s   PS: %s\r\n"),
    state.otBus.bOnline ? "online" : "offline",
    state.otBus.bGatewayModeKnown ? CCONOFF(state.otBus.bGatewayMode) : "detecting",
    CCONOFF(state.otBus.bBoilerState),
    CCONOFF(state.otBus.bThermostatState),
    CCONOFF(state.otBus.bPSmode));
  _debugPrintf_P(PSTR("  MQTT : %s   broker %s:%d   ha-prefix: %s\r\n"),
    state.mqtt.bConnected ? "connected" : "disconnected",
    settings.mqtt.sBroker,
    (int)settings.mqtt.iBrokerPort,
    settings.mqtt.sHaprefix);
  _debugPrintf_P(PSTR("  NTP  : %s   tz %s   sendtime: %s\r\n"),
    settings.ntp.bEnable ? "on" : "off",
    settings.ntp.sTimezone,
    CCONOFF(settings.ntp.bSendtime));
  debugTelnet.println(F("--------------------------------------------"));
  _debugPrintf_P(PSTR("  SAT  : %s   mode %s   sp %.1fC   mod %u%%\r\n"),
    state.sat.bActive ? "active" : "inactive",
    satControlModeStr(state.sat.eControlMode),
    (double)state.sat.fFinalSetpoint,
    (unsigned)state.sat.iCurrentModulation);
  _debugPrintf_P(PSTR("         status %s   lastCycle %s   fallback %s   wx %s\r\n"),
    satBoilerStatusStr(state.sat.eBoilerStatus),
    satCycleClassStr(satReportedLastCycleClass(state.sat, millis())),
    state.sat.bFallbackActive ? "ON" : "off",
    state.sat.weather.bValid ? "ok" : "stale");
#if HAS_SAT_BLE
  // TASK-742: gate the BLE status line on the capability flag (not raw ESP32)
  // so a BLE-less board does not print a misleading "sensors 0" line.
  char battBuf[5] = "-";
  if (state.sat.bBleTempValid && state.sat.iBleBattery != BLE_BATT_NONE) snprintf_P(battBuf, sizeof(battBuf), PSTR("%u%%"), (unsigned)state.sat.iBleBattery);
  _debugPrintf_P(PSTR("  BLE  : sensors %u   batt %s   rssi %d dBm\r\n"),
    (unsigned)state.sat.iBleSensorCount,
    battBuf,
    (int)state.sat.iBleRssi);
#endif
  debugTelnet.println(F("--------------------------------------------"));
  debugTelnet.println(F("  Debug toggles (press key to flip):"));
  _debugPrintf_P(PSTR("    1 OTmsg     [%s]    2 REST API  [%s]    3 MQTT      [%s]\r\n"),
    state.debug.bOTmsg    ? "1" : "0",
    state.debug.bRestAPI  ? "1" : "0",
    state.debug.bMQTT     ? "1" : "0");
  _debugPrintf_P(PSTR("    4 Sensors   [%s]    5 SAT       [%s]    6 OTDirect  [%s]\r\n"),
    state.debug.bSensors  ? "1" : "0",
    state.debug.bSAT      ? "1" : "0",
    state.debug.bOTDirect ? "1" : "0");
#if HAS_SAT_BLE
  _debugPrintf_P(PSTR("    7 SATBLE    [%s]    g MQTTGate  [%s]    n NTP       [%s]\r\n"),
    state.debug.bSATBLE   ? "1" : "0",
    state.debug.bMQTTGate ? "1" : "0",
    state.debug.bNTP      ? "1" : "0");
#else
  _debugPrintf_P(PSTR("    g MQTTGate  [%s]    n NTP       [%s]\r\n"),
    state.debug.bMQTTGate ? "1" : "0",
    state.debug.bNTP      ? "1" : "0");
#endif
  _debugPrintf_P(PSTR("    d SensorSim [%s]    OTGW-Sim    [%s]    8 SATtrace  [%s]\r\n"),
    state.debug.bSensorSim       ? "1" : "0",
    state.debug.bOTGWSimulation  ? "1" : "0",
    state.debug.bSATTrace        ? "1" : "0");
  debugTelnet.println(F("--------------------------------------------"));
  debugTelnet.println(F("  Press 'h' for command menu."));
  _debugPrintf_P(PSTR("  Connected from: %s\r\n"), ip);
  debugTelnet.println(F("============================================\r\n"));
}

//===========================================================================================
// Forward declaration — defined in handleDebug.ino.
void handleDebugChar(char c);

// SimpleTelnet input callback: line mode off means one char per keypress.
static void onTelnetInput(const char* s) {
  if (s && s[0] != '\0') handleDebugChar(s[0]);
}

// TASK-1644: stop() closes a connected client from the server side, which leaves that connection in
// TIME_WAIT on local port 23 for 2 x CONFIG_LWIP_TCP_MSL (120 s). AsyncTCP binds the listener without
// SO_REUSEADDR, so a begin() inside that window fails its tcp_bind and port 23 stays closed (bench .61,
// 2026-11-05: refused until the window passed). After a stop, startTelnet() opens a retry window in
// which telnetRelistenTick() calls begin() again every 10 s; begin() returns at once while listening.
static const uint32_t TELNET_RELISTEN_WINDOW_MS = 180000UL;   // TIME_WAIT 120 s plus margin
static bool     telnetStoppedSinceBoot = false;
static uint32_t telnetRelistenStartMs  = 0;
static bool     telnetRelistenActive   = false;

//===========================================================================================
void startTelnet()
{
  // TASK-1644: settings.bTelnetEnabled false closes port 23 and drops a connected client. Debug output
  // then goes nowhere: AsyncSimpleTelnet::write() returns 0 with no client. Every caller (boot, WiFi
  // reconnect, the deferred settings apply) comes through here, so the setting holds on every path.
  if (!settings.bTelnetEnabled) {
    DebugTln(F("Telnet debug console disabled (setting telnetenabled), closing port 23"));
    debugTelnet.stop();
    telnetStoppedSinceBoot = true;
    telnetRelistenActive = false;
    return;
  }
  if (telnetStoppedSinceBoot) {
    telnetRelistenStartMs = millis();
    telnetRelistenActive = true;
  }
  debugTelnet.onConnect(sendTelnetBanner);
  debugTelnet.setLineMode(false);
  // TASK-1333: Nagle on for the debug console only, so the TCP stack merges the
  // small fragments of each log line. With every fragment sent at once, a debug
  // burst held ~40 KB of heap in send buffers (minimum free heap 1064 B on the
  // bench). Port 25238 (OTGWstream) keeps NoDelay for the PIC request/response.
  debugTelnet.setNoDelay(false);
  debugTelnet.onInputReceived(onTelnetInput);
  debugTelnet.begin(false);        // port was fixed in the constructor (23)
  DebugT(F("\r\nTelnet debug server started on "));
  DebugT(getActiveIP());
  DebugTln(F(":23"));
} // startTelnet()

//===========================================================================================
// TASK-1644: called from doBackgroundTasks(). Only active for TELNET_RELISTEN_WINDOW_MS after a
// re-enable that followed a stop(); does nothing otherwise.
void telnetRelistenTick()
{
  if (!telnetRelistenActive) return;
  if (!settings.bTelnetEnabled || (uint32_t)(millis() - telnetRelistenStartMs) > TELNET_RELISTEN_WINDOW_MS) {
    telnetRelistenActive = false;
    return;
  }
  DECLARE_TIMER_SEC(timerTelnetRelisten, 10, SKIP_MISSED_TICKS);
  if (DUE(timerTelnetRelisten)) debugTelnet.begin(false);
}

//=======================================================================
void startMDNS(const char *hostname)
{
  DebugTf(PSTR("mDNS setup as [%s.local]\r\n"), hostname);
  if (MDNS.begin(hostname))               // Start the mDNS responder for Hostname.local
  {
    DebugTf(PSTR("mDNS responder started as [%s.local]\r\n"), hostname);
  }
  else
  {
    DebugTln(F("Error setting up MDNS responder!\r\n"));
  }
  MDNS.addService("http", "tcp", 80);
} // startMDNS()

void startLLMNR(const char *hostname)
{
#if HAS_LLMNR
  DebugTf(PSTR("LLMNR setup as [%s]\r\n"), hostname);
  if (LLMNR.begin(hostname))               // Start the LLMNR responder for hostname
  {
    DebugTf(PSTR("LLMNR responder started as [%s]\r\n"), hostname);
  }
  else
  {
    DebugTln(F("Error setting up LLMNR responder!\r\n"));
  }
#else
  (void)hostname;  // LLMNR not available on this platform
#endif
} // startLLMNR()

//=====[ NTP ]=================================================================

void startNTP()
{
  if (!settings.ntp.bEnable) return;
  if (strlen(settings.ntp.sTimezone) == 0) strlcpy(settings.ntp.sTimezone, NTP_DEFAULT_TIMEZONE, sizeof(settings.ntp.sTimezone));
  if (strlen(settings.ntp.sHostname) == 0) strlcpy(settings.ntp.sHostname, NTP_HOST_DEFAULT, sizeof(settings.ntp.sHostname));

  // platformNtpHostnameFix() guards an ESP8266 SDK bug where configTime()
  // resets the WiFi station hostname; it is a no-op on ESP32. Call before and
  // after configTime() so this path stays platform-neutral (see TASK-432).
  platformNtpHostnameFix(CSTR(settings.sHostname));
  configTime(0, 0, settings.ntp.sHostname, nullptr, nullptr);
  platformNtpHostnameFix(CSTR(settings.sHostname));
  NtpStatus = TIME_WAITFORSYNC;
}


void loopNTP()
{
  time_t now = time(nullptr);
  if (!settings.ntp.bEnable) return;

  // Periodic NTP telemetry (every 60s unsynced, 300s synced) — toggle with key '6'
  if (state.debug.bNTP) {
    static uint32_t lastNtpTelemetry = 0;
    uint32_t interval = (NtpStatus == TIME_SYNC) ? 300000 : 60000;
    if ((millis() - lastNtpTelemetry) > interval) {
      lastNtpTelemetry = millis();
      const char *stateStr = "?";
      switch (NtpStatus) {
        case TIME_NOTSET:       stateStr = "NOTSET"; break;
        case TIME_SYNC:         stateStr = "SYNC"; break;
        case TIME_WAITFORSYNC:  stateStr = "WAITFORSYNC"; break;
        case TIME_NEEDSYNC:     stateStr = "NEEDSYNC"; break;
      }
      DebugTf(PSTR("[NTP] state=%s now=%lu (0x%08lX) NtpLastSync=%lu (0x%08lX) delta=%ld host=[%s] tz=[%s]\r\n"),
              stateStr,
              (unsigned long)now, (unsigned long)now,
              (unsigned long)NtpLastSync, (unsigned long)NtpLastSync,
              (long)(now - NtpLastSync),
              settings.ntp.sHostname,
              CSTR(settings.ntp.sTimezone));
      DebugTf(PSTR("[NTP] now>EPOCH2000=%s now<EPOCH2038=%s now>=LastSync=%s\r\n"),
              (now > EPOCH_2000_01_01) ? "Y" : "N",
              (now < EPOCH_2038_01_19) ? "Y" : "N",
              (now >= NtpLastSync) ? "Y" : "N");
    }
  }

  switch (NtpStatus) {
    case TIME_NOTSET:
    case TIME_NEEDSYNC:
    {
      // Guard: only store a valid timestamp as the sync baseline. If time() still
      // returns the SDK bogus initial value (0xFFFFFFFF = year 2106) or a small
      // pre-epoch value, use 0 instead. This prevents NtpLastSync from being
      // poisoned to 4294967295, which would make the TIME_WAITFORSYNC check
      //   (now >= NtpLastSync)  always fail once real NTP time arrives.
      time_t prevSync = NtpLastSync;
      bool nowValid = (now > EPOCH_2000_01_01) && (now < EPOCH_2038_01_19);
      NtpLastSync = nowValid ? now : 0;
      DEBUG_GATED(bNTP, DBGREC_NTP, DebugTfX, PSTR("[NTP] NEEDSYNC: now=%lu (0x%08lX) valid=%s prevSync=%lu -> NtpLastSync=%lu\r\n"),
              (unsigned long)now, (unsigned long)now,
              nowValid ? "Y" : "N",
              (unsigned long)prevSync, (unsigned long)NtpLastSync);
      DebugTln(F("Start time syncing"));
      startNTP();
      DebugTf(PSTR("Starting timezone lookup for [%s]\r\n"), CSTR(settings.ntp.sTimezone));
      NtpStatus = TIME_WAITFORSYNC;
      break;
    }
    case TIME_WAITFORSYNC:
    {
      // Guard: ESP8266 SDK initialises time() to 0xFFFFFFFF (year 2106) before
      // SNTP sync. That value passes the lower-bound check alone, so we also
      // require an upper bound to reject the bogus SDK initial value.
      bool aboveEpoch = (now > EPOCH_2000_01_01);
      bool belowMax   = (now < EPOCH_2038_01_19);
      bool aboveSync  = (now >= NtpLastSync);
      if (aboveEpoch && belowMax && aboveSync) {
        NtpLastSync = now;
        DEBUG_GATED(bNTP, DBGREC_NTP, DebugTfX, PSTR("[NTP] SYNC candidate: now=%lu (0x%08lX) -> NtpLastSync updated\r\n"),
                (unsigned long)now, (unsigned long)now);
        TimeZone myTz = timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
        if (myTz.isError()) {
          DebugTf(PSTR("[NTP] Error: Timezone Invalid/Not Found: [%s]\r\n"), CSTR(settings.ntp.sTimezone));
          strlcpy(settings.ntp.sTimezone, NTP_DEFAULT_TIMEZONE, sizeof(settings.ntp.sTimezone));
          myTz = timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
        } else {
          ZonedDateTime myTime = ZonedDateTime::forUnixSeconds64(now, myTz);
          DEBUG_GATED(bNTP, DBGREC_NTP, DebugTfX, PSTR("[NTP] ZonedDateTime: %02d:%02d:%02d %02d-%02d-%04d isError=%s\r\n"),
                  myTime.hour(), myTime.minute(), myTime.second(),
                  myTime.day(), myTime.month(), myTime.year(),
                  myTime.isError() ? "Y" : "N");
          if (!myTime.isError()) {
            NtpStatus = TIME_SYNC;
#if HAS_REMOTE_TELEMETRY
            remoteTelemetryEvTimeSync((uint32_t)now);   // TASK-1473
#endif
            DebugTln(F("[NTP] Time synced!"));
          } else {
            DEBUG_GATED(bNTP, DBGREC_NTP, DebugTlnX, F("[NTP] ZonedDateTime error, staying in WAITFORSYNC"));
          }
        }
      }
      break;
    }
    case TIME_SYNC:
      if ((now - NtpLastSync) > NTP_RESYNC_TIME) {
        DEBUG_GATED(bNTP, DBGREC_NTP, DebugTfX, PSTR("[NTP] Resync needed: now=%lu NtpLastSync=%lu delta=%ld > %d\r\n"),
                (unsigned long)now, (unsigned long)NtpLastSync,
                (long)(now - NtpLastSync), NTP_RESYNC_TIME);
        NtpStatus = TIME_NEEDSYNC;
      }
      break;
  }
} // loopNTP()

bool isNTPtimeSet()
{
  return NtpStatus == TIME_SYNC;
}

// ADR-086 (TASK-350): signature takes pre-computed flags from the single
// dispatcher in doTaskMinuteChanged. Internal dayChanged/yearChanged calls
// are removed so each helper has exactly ONE call site firmware-wide.
void sendtimecommand(bool dayFlag, bool yearFlag){
  if (state.otBus.bPSmode) return;                  // when in Print Summary mode (PS=1), no timesync commands (improving legacy/Domoticz compatibility)
  if (!settings.ntp.bEnable) return;        // if NTP is disabled, then return
  if (!settings.ntp.bSendtime) return;      // if NTP send time is disabled, then return
  if (NtpStatus != TIME_SYNC) return;   // only send time command when time is synced
  // TASK-441: widen gate so OTDirect builds also receive time/date sync.
  // OTDirect now parses PIC-style SR=21:m,d and SR=22:hi,lo decimal bytes.
  if (!hasOTCommandInterface()) return;        // PIC OR OTDirect must be ready
  if (!isGatewayFirmware()) return; // only send timecommand when in gateway firmware, not in diagnostic or interface mode

  //send time command to OTGW
  //send time / weekday
  time_t now = time(nullptr);
  TimeZone myTz =  timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
  ZonedDateTime myTime = ZonedDateTime::forUnixSeconds64(now, myTz);
  //DebugTf(PSTR("%02d:%02d:%02d %02d-%02d-%04d\r\n"), myTime.hour(), myTime.minute(), myTime.second(), myTime.day(), myTime.month(), myTime.year());

  char msg[15]={0};
  //Send msg id xx: hour:minute/day of week
  int day_of_week = (myTime.dayOfWeek()+6)%7+1;
  snprintf_P(msg, sizeof(msg), PSTR("SC=%d:%02d/%d"), myTime.hour(), myTime.minute(), day_of_week);
  addCommandToQueue(msg, strlen(msg), false, 0);

  if (dayFlag){
    //Send msg id 21: month, day
    snprintf_P(msg, sizeof(msg), PSTR("SR=21:%d,%d"), myTime.month(), myTime.day());
    addCommandToQueue(msg, strlen(msg), true, 0);
  }

  if (yearFlag){
    //Send msg id 22: HB of Year, LB of Year
    snprintf_P(msg, sizeof(msg), PSTR("SR=22:%d,%d"), (myTime.year() >> 8) & 0xFF, myTime.year() & 0xFF);
    addCommandToQueue(msg, strlen(msg), true, 0);
  }
}

//=====[ Helpers ]=============================================================

const char* getMacAddress()
{
  static char baseMacChr[13] = {0};
  uint8_t baseMac[6];
  platformGetMacAddress(baseMac);
  snprintf_P(baseMacChr, sizeof(baseMacChr), PSTR("%02X%02X%02X%02X%02X%02X"),
             baseMac[0], baseMac[1], baseMac[2], baseMac[3], baseMac[4], baseMac[5]);
  return baseMacChr;
}

const char* getUniqueId()
{
  static char uniqueId[32];
  snprintf_P(uniqueId, sizeof(uniqueId), PSTR("otgw-%s"), getMacAddress());
  return uniqueId;
}

//=====[ Outbound HTTP by IP (TASK-1605) ]=====================================
// Application code never resolves through Network/WiFi.hostByName() and never lets
// HTTPClient or NetworkClient connect by hostname, because that path clears the lwIP DNS
// cache without the core lock (see platformResolveHost() in platform_esp32.h).
// tests/test_no_hostbyname.py enforces this.

static const size_t NET_HOST_MAX = 64;

// The host part of an http:// URL: a pointer into url and its length (no port, path or query). nullptr
// when the URL does not start with http://. Debug text prints only this part: a URL can carry a location
// or a token in its path or query (the weather request carries the coordinates).
static const char* netUrlHostSpan(const char* url, size_t& len)
{
  len = 0;
  if (url == nullptr || strncasecmp_P(url, PSTR("http://"), 7) != 0) return nullptr;
  const char* host = url + 7;
  while (host[len] && host[len] != '/' && host[len] != ':' && host[len] != '?') len++;
  return host;
}

// Host and port of an "http://host[:port]/..." URL, host resolved with platformResolveHost().
// Port 80 when the URL has none. False on a malformed URL (port is 0) or a failed lookup (port is set, ip is 0.0.0.0).
bool netResolveUrlHost(const char* url, IPAddress& ip, uint16_t& port)
{
  ip = IPAddress(static_cast<uint32_t>(0));
  port = 0;
  size_t len = 0;
  const char* host = netUrlHostSpan(url, len);
  if (host == nullptr || len == 0 || len >= NET_HOST_MAX) return false;
  char hostBuf[NET_HOST_MAX];
  memcpy(hostBuf, host, len);
  hostBuf[len] = '\0';
  uint32_t p = 80;
  if (host[len] == ':') {
    const char* s = host + len + 1;
    p = 0;
    size_t digits = 0;
    while (*s >= '0' && *s <= '9' && digits < 6) { p = p * 10 + (uint32_t)(*s - '0'); s++; digits++; }
    if (digits == 0 || p == 0 || p > 65535) return false;
  }
  port = (uint16_t)p;
  return platformResolveHost(hostBuf, ip);
}

// Connect client by IP and set its read timeout. HTTPClient only sets the read timeout on
// its own connect path (HTTPClient.cpp:1115, arduino-esp32 3.3.5), which a pre-connected
// client skips.
bool netConnectIp(WiFiClient& client, const IPAddress& ip, uint16_t port,
                  uint32_t connectTimeoutMs, uint32_t readTimeoutMs)
{
  if (!client.connect(ip, port, (int32_t)connectTimeoutMs)) return false;
  client.setTimeout(readTimeoutMs);
  return true;
}

// Resolve the host of url and connect client to it by IP, for an HTTPClient that then reuses
// the connection. The order at the call site matters (HTTPClient.cpp, arduino-esp32 3.3.5):
//   1. http.begin(client, url): begin() on a client that is already connected stops it when
//      the host differs from the previous one, and a fresh HTTPClient has none (:283-287).
//   2. netConnectUrl(client, url, ...): resolve with platformResolveHost(), connect(ip, port).
//   3. http.GET() / sendRequest(): connect() finds the client connected and reuses it without
//      DNS (:1075-1085). The Host header still carries the hostname from the URL (:288, :1145).
// If this returns false the caller must not send the request: HTTPClient would then connect by
// hostname itself.
bool netConnectUrl(WiFiClient& client, const char* url, uint32_t connectTimeoutMs, uint32_t readTimeoutMs)
{
  IPAddress ip;
  uint16_t port = 80;
  if (!netResolveUrlHost(url, ip, port)) {
    size_t hostLen = 0;
    const char* host = netUrlHostSpan(url, hostLen);
    char hostBuf[NET_HOST_MAX];
    snprintf_P(hostBuf, sizeof(hostBuf), PSTR("%.*s"), (int)(host ? hostLen : 0), host ? host : "");
    DebugTf(PSTR("Net: DNS lookup failed for host [%s]\r\n"), hostBuf);
    return false;
  }
  if (!netConnectIp(client, ip, port, connectTimeoutMs, readTimeoutMs)) {
    DebugTf(PSTR("Net: connect to %u.%u.%u.%u:%u failed\r\n"), ip[0], ip[1], ip[2], ip[3], port);
    return false;
  }
  return true;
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
