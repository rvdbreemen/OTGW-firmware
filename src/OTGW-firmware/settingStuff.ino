/*
***************************************************************************  
**  Program  : settingsStuff
**  Version  : v2.1.0-beta.11
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**     based on Framework ESP8266 from Willem Aandewiel
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.                                                            
***************************************************************************      
*/

#include <ctype.h>

//=======================================================================
// Deferred settings write support (Finding #23: reduce flash wear + service restarts)
// Side-effect bitmask flags
#define SIDE_EFFECT_MQTT   0x01
#define SIDE_EFFECT_NTP    0x02
#define SIDE_EFFECT_MDNS   0x04
#define SIDE_EFFECT_OTGWSTREAM 0x08
#define SIDE_EFFECT_TELNET 0x10
#include <atomic>   // TASK-3195
// TASK-3405: both are touched by more than one task. updateSetting() runs on async_tcp (REST) and on the loop task (MQTT,
// SAT, OT-Direct); flushSettings() runs on the loop task. A plain bool/byte lost marks and bits when they raced the flush.
static std::atomic<bool>    settingsDirty{false};
static std::atomic<uint8_t> pendingSideEffects{0};
// [settings-file-guard:begin]
// TASK-3195: a settings.ini uploaded over HTTP (the flash tool's --migrate restore) replaces the file but not the RAM
// settings, which keep their boot values. Any later writeSettings() (the 2 s flush, doRestart(), MQTT/SAT/OT-Direct direct
// writes) would write those RAM values back over the uploaded file. Until the next boot reads the file, writes are skipped.
// Set from the async_tcp task (upload), read on the loop task: atomic.
static std::atomic<bool> settingsFileReplaced{false};
// TASK-4019: the filesystem did not mount when readSettings() ran, so RAM holds defaults (no admin password). A later begin()
// in the same boot can still mount it. settingsNotRead: RAM did not come from settings.ini and was not written to it.
// settingsUnreadFile: meanwhile the user's file was seen on flash; it stays as it is until a restart reads it.
static std::atomic<bool> settingsNotRead{false};
static std::atomic<bool> settingsUnreadFile{false};
void settingsNoteFileReplaced()
{
  settingsFileReplaced = true;
  settingsDirty = false;
  pendingSideEffects = 0;
}
// The upload did not end up as settings.ini after all: writes go on, the RAM settings are still the newest.
void settingsFileReplacedAbort()
{
  settingsFileReplaced = false;
  settingsDirty = true;
}
// Flags only, no LittleFS: both are called on async_tcp (TASK-1899).
bool settingsRebootPending()
{
  return settingsFileReplaced || settingsUnreadFile;
}
bool settingsNotReadYet()
{
  return settingsNotRead;
}
// Looks on flash while the file was not read, so for the loop task and the start of an upload only, never for a polled route.
bool settingsFileUnread()
{
  if (settingsNotRead && !settingsUnreadFile && LittleFS.exists(SETTINGS_FILE)) {
    settingsUnreadFile = true;
    noteUploadedBoardMode();   // ADR-370: RAM does not know a DIYLESS board now, and that board gets no software restart
    DebugTln(F("[Settings] settings.ini was not read at start-up: kept as it is, the next boot reads it"));
  }
  return settingsUnreadFile;
}
static bool settingsWriteBlocked()
{
  if (settingsFileUnread()) return true;   // TASK-4019: RAM holds defaults
  if (!settingsFileReplaced) return false;
  DebugTln(F("[Settings] settings.ini was replaced by an upload: not overwritten from RAM until the next boot"));
  return true;
}
// [settings-file-guard:end]

static bool isHttpPasswordPlaceholder(const char* value)
{
  if (!value) return false;

  if (strcasecmp_P(value, PSTR("notthepassword")) == 0 ||
      strcasecmp_P(value, PSTR("notthispassword")) == 0) {
    return true;
  }

  const size_t prefixLen = sizeof("password=") - 1;
  if (strncasecmp_P(value, PSTR("password="), prefixLen) != 0) {
    return false;
  }

  const char* lengthPart = value + prefixLen;
  if (*lengthPart == '\0') return false;

  while (*lengthPart) {
    if (!isdigit(static_cast<unsigned char>(*lengthPart))) return false;
    lengthPart++;
  }

  return true;
}

//=======================================================================
// Clear the dirty flag and pending side-effects without writing or restarting services.
// Call this after a direct writeSettings() to prevent the deferred-flush timer from
// triggering unnecessary service restarts (e.g. during the OTA reboot window).
void settingsMarkClean()
{
  settingsDirty = false;
  pendingSideEffects = 0;
}

// TASK-1495: a direct writeSettings() that failed leaves the settings for the next flush.
void settingsMarkDirty()
{
  settingsDirty = true;
}

void flushSettings()
{
  // TASK-3405: claim the dirty flag BEFORE the write. A POST that marks the settings dirty while the write runs
  // (async_tcp, 30 to 80 ms) keeps the flag set for the next flush; clearing it after the write wiped that mark and
  // the POST was gone after the next reboot. The service-restart bits are claimed at the same point and applied
  // below; a bit set from here on belongs to the next flush.
  if (!settingsDirty.exchange(false)) return;
  const uint8_t sideEffects = pendingSideEffects.exchange(0);

  DebugTln(F("[Settings] Flushing deferred settings write..."));
  if (!writeSettings(false)) {
    settingsDirty = true;
    DebugTln(F("[Settings] Flush failed; the settings stay dirty for the next flush"));
  }

#if defined(OTGW_HOLD_TRACE)
  OtHoldCallScope holdScope(OT_HOLD_C_RESTART);   // TASK-3920, bench build only
#endif
  // Apply deferred side effects — exactly once per service per save batch
  if (sideEffects & SIDE_EFFECT_MDNS) {
    DebugTln(F("[Settings] Restarting MDNS/LLMNR (deferred)"));
    startMDNS(settings.sHostname);
    startLLMNR(settings.sHostname);
  }
  if ((sideEffects & SIDE_EFFECT_MQTT) && settings.mqtt.bEnable) {
    DebugTln(F("[Settings] Restarting MQTT (deferred)"));
    startMQTT();
  }
  if (sideEffects & SIDE_EFFECT_NTP) {
    DebugTln(F("[Settings] Restarting NTP (deferred)"));
    startNTP();
  }
  if (sideEffects & SIDE_EFFECT_OTGWSTREAM) {
    DebugTln(F("[Settings] Applying legacy port 25238 setting (deferred)"));
    applyLegacyPort25238Setting();
  }
  if (sideEffects & SIDE_EFFECT_TELNET) {
    DebugTln(F("[Settings] Applying telnet debug console setting (deferred)"));
    startTelnet();   // starts or stops port 23 per settings.bTelnetEnabled (TASK-1644)
  }
}

//=======================================================================
// GPIO conflict detection (Finding #27)
// Returns true if the requested pin is already used by another feature.
// 'caller' identifies which feature is requesting the pin (e.g. "sensor", "s0", "output")
bool checkGPIOConflict(int pin, GPIOConflictCaller caller)
{
  if (pin < 0) return false; // disabled / not set

  bool conflict = false;
  // Check against each configurable GPIO (excluding 'caller' itself)
  if (caller != GPIOConflictCaller::Sensor && pin == settings.sensors.iPin && settings.sensors.iPin >= 0) {
    DebugTf(PSTR("GPIO conflict: pin %d already used by SENSORS\r\n"), pin);
    conflict = true;
  }
  if (caller != GPIOConflictCaller::S0 && pin == settings.s0.iPin && settings.s0.iPin >= 0) {
    DebugTf(PSTR("GPIO conflict: pin %d already used by S0 Counter\r\n"), pin);
    conflict = true;
  }
  if (caller != GPIOConflictCaller::Output && pin == settings.outputs.iPin && settings.outputs.iPin >= 0) {
    DebugTf(PSTR("GPIO conflict: pin %d already used by GPIO OUTPUTS\r\n"), pin);
    conflict = true;
  }
  return conflict;
}

//=======================================================================
// [apply-legacy-pin-defaults:begin] TASK-1698
// Called in setup() once the board map is known, before initOutputs()/initS0Count(). Moves a stored
// 1.x S0/output default to the board's free hole (legacyPinMigrated()) and saves it once, so the
// settings page shows the pin that is used.
void applyLegacyPinDefaults()
{
  const ComboPinMap map = comboActivePinMap();
  // TASK-3120: the Dallas default 10 is the step-up enable pin on the OTGW32 and moves to GPIO 4 there; the Classic maps keep it
  const int sen = legacyPinMigrated(settings.sensors.iPin, LEGACY_SENSOR_PIN, map, PIN_KEEP, PIN_KEEP,
                                    OTGW32_DALLAS_PIN, settings.s0.iPin, settings.outputs.iPin);
  const int s0  = legacyPinMigrated(settings.s0.iPin, LEGACY_S0_PIN, map, CLASSIC_S0_PIN,
                                    CLASSIC_PRO_S0_PIN, OTGW32_S0_DEFAULT_PIN, sen, settings.outputs.iPin);
  const int out = legacyPinMigrated(settings.outputs.iPin, LEGACY_OUTPUT_PIN, map, CLASSIC_OUTPUT_PIN,
                                    CLASSIC_PRO_OUTPUT_PIN, PIN_KEEP, sen, s0);
  if (sen == settings.sensors.iPin && s0 == settings.s0.iPin && out == settings.outputs.iPin) return;
  DebugTf(PSTR("Board pin defaults: Dallas pin %d -> %d, S0 pin %d -> %d, output pin %d -> %d\r\n"),
          settings.sensors.iPin, sen, settings.s0.iPin, s0, settings.outputs.iPin, out);
  settings.sensors.iPin = sen;
  settings.s0.iPin = s0;
  settings.outputs.iPin = out;
  if (!writeSettings(false)) settingsMarkDirty();   // TASK-1495: a failed write is retried by the flush
}
// [apply-legacy-pin-defaults:end]

//=======================================================================
static bool parseJsonKVLine(const char* line, char* keyOut, size_t keyOutSize, char* valueOut, size_t valueOutSize)
{
  if (!line || !keyOut || keyOutSize == 0 || !valueOut || valueOutSize == 0) return false;
  keyOut[0] = '\0';
  valueOut[0] = '\0';

  const char* keyStart = strchr(line, '"');
  if (!keyStart) return false;
  keyStart++;
  const char* keyEnd = keyStart;
  while (*keyEnd) {
    if (*keyEnd == '\\') {
      if (*(keyEnd + 1) == '\0') return false;
      keyEnd += 2;
      continue;
    }
    if (*keyEnd == '"') break;
    keyEnd++;
  }
  if (*keyEnd != '"') return false;
  size_t keyLen = static_cast<size_t>(keyEnd - keyStart);
  if (keyLen == 0 || keyLen >= keyOutSize) return false;
  memcpy(keyOut, keyStart, keyLen);
  keyOut[keyLen] = '\0';

  const char* p = keyEnd + 1;
  while (*p && isspace(static_cast<unsigned char>(*p))) p++;
  if (*p != ':') return false;
  p++;
  while (*p && isspace(static_cast<unsigned char>(*p))) p++;

  if (*p == '"') {
    p++;
    size_t n = 0;
    while (*p && n + 1 < valueOutSize) {
      if (*p == '\\') {
        if (*(p + 1) == '\0') return false;
        p++;
        switch (*p) {
          case '"': valueOut[n++] = '"'; break;
          case '\\': valueOut[n++] = '\\'; break;
          case '/': valueOut[n++] = '/'; break;
          case 'b': valueOut[n++] = '\b'; break;
          case 'f': valueOut[n++] = '\f'; break;
          case 'n': valueOut[n++] = '\n'; break;
          case 'r': valueOut[n++] = '\r'; break;
          case 't': valueOut[n++] = '\t'; break;
          default: valueOut[n++] = *p; break;
        }
        p++;
        continue;
      }
      if (*p == '"') break;
      valueOut[n++] = *p++;
    }
    valueOut[n] = '\0';
    return true;
  }

  const char* start = p;
  while (*p && *p != ',' && *p != '}' && !isspace(static_cast<unsigned char>(*p))) p++;
  size_t len = static_cast<size_t>(p - start);
  if (len == 0) return false;
  if (len >= valueOutSize) len = valueOutSize - 1;
  memcpy(valueOut, start, len);
  valueOut[len] = '\0';
  return true;
}

// settings.ini is written one key per line. The helpers put the separator before
// every entry but the first, so appending a key or leaving one out under #if can
// never drop a comma (TASK-1244). writeSettings() resets the flag and holds no
// yield() between calls.
static bool settingsJsonFirstEntry = true;

static const char* settingsJsonSeparator()
{
  const char* sep = settingsJsonFirstEntry ? "" : ",\n";
  settingsJsonFirstEntry = false;
  return sep;
}

static void writeJsonStringKV(File& file, const __FlashStringHelper* key, const char* value)
{
  // Use global cMsg as escape scratch — no heap allocation.
  // writeSettings() holds no yield() between calls, so cMsg cannot be clobbered mid-write.
  escapeJsonStringTo(value, cMsg, sizeof(cMsg));
  file.printf_P(PSTR("%s  \"%S\": \"%s\""),
                settingsJsonSeparator(),
                reinterpret_cast<PGM_P>(key),
                cMsg);
}

static void writeJsonBoolKV(File& file, const __FlashStringHelper* key, bool value)
{
  file.printf_P(PSTR("%s  \"%S\": %s"),
                settingsJsonSeparator(),
                reinterpret_cast<PGM_P>(key),
                value ? "true" : "false");
}

static void writeJsonIntKV(File& file, const __FlashStringHelper* key, int value)
{
  file.printf_P(PSTR("%s  \"%S\": %d"),
                settingsJsonSeparator(),
                reinterpret_cast<PGM_P>(key),
                value);
}

// decimals: 2 for every ordinary setting; coordinates and the learned thermal
// coefficient need 4 (about 11 m for a coordinate: TASK-3341; TASK-1336 for the coefficient).
static void writeJsonFloatKV(File& file, const __FlashStringHelper* key, float value, uint8_t decimals = 2)
{
  char valBuf[20];
  dtostrf(value, 1, decimals, valBuf);
  file.printf_P(PSTR("%s  \"%S\": %s"),
                settingsJsonSeparator(),
                reinterpret_cast<PGM_P>(key),
                valBuf);
}

// Indexed key such as SATblemac3 (keyBase in PROGMEM, index appended).
static void writeJsonIndexedStringKV(File& file, PGM_P keyBase, unsigned index, const char* value)
{
  escapeJsonStringTo(value, cMsg, sizeof(cMsg));
  file.printf_P(PSTR("%s  \"%S%u\": \"%s\""),
                settingsJsonSeparator(),
                keyBase,
                index,
                cMsg);
}

//=======================================================================
static constexpr bool kSatBlePinOnlyMarkerValue = true;   // TASK-3011: the SATblepinonly marker; its presence counts, not its value
static constexpr bool kSatPwmMarginMarkerValue = true;   // TASK-3151.3: the SATpwmmargin3 marker; its presence counts, not its value
static constexpr bool kSatCurveResetMarkerValue = true;   // TASK-3984: the SATcurvereset202 marker; its presence counts, not its value
static constexpr bool kOtdOhMarkerValue = true;   // TASK-1961: the OTDohpicdefault marker; its presence counts, not its value

bool writeSettings(bool show)
{
#if defined(OTGW_HOLD_TRACE)
  OtHoldCallScope holdScope(OT_HOLD_C_SAVE);   // TASK-3920, bench build only
#endif
  if (settingsWriteBlocked()) return true;   // TASK-3195: nothing is lost, the file on flash is the newer copy

  DebugTf(PSTR("[Settings] State: writeSettings called (show=%s)\r\n"), show ? "true" : "false");
  DebugTf(PSTR("[Settings] Writing to [%s] ..\r\n"), SETTINGS_FILE);
  // TASK-1913: write a temp file and rename it over settings.ini (fsCommitTempFile), so a
  // reset or a full filesystem during the write keeps the old settings. Needs room for both.
  File file = LittleFS.open(SETTINGS_TMP_FILE, "w");
  if (!file)
  {
    DebugTf(PSTR("[Settings] Error: open(%s, 'w') FAILED!!! --> Bailout\r\n"), SETTINGS_TMP_FILE);
    return false;
  }

  DebugT(F("[Settings] State: Writing JSON settings... "));
  settingsJsonFirstEntry = true;
  file.print(F("{\n"));
  writeJsonStringKV(file, F("hostname"), settings.sHostname);
  writeJsonStringKV(file, F("httppasswd"), settings.sHTTPpasswd);
  writeJsonStringKV(file, F("DeviceManufacturer"), settings.device.sManufacturer);
  writeJsonStringKV(file, F("DeviceModel"), settings.device.sModel);
  writeJsonBoolKV(file, F("MQTTenable"), settings.mqtt.bEnable);
  writeJsonStringKV(file, F("MQTTbroker"), settings.mqtt.sBroker);
  writeJsonIntKV(file, F("MQTTbrokerPort"), settings.mqtt.iBrokerPort);
  writeJsonStringKV(file, F("MQTTuser"), settings.mqtt.sUser);
  writeJsonStringKV(file, F("MQTTpasswd"), settings.mqtt.sPasswd);
  writeJsonStringKV(file, F("MQTTtoptopic"), settings.mqtt.sTopTopic);
  writeJsonStringKV(file, F("MQTThaprefix"), settings.mqtt.sHaprefix);
  writeJsonStringKV(file, F("MQTTuniqueid"), settings.mqtt.sUniqueid);
  writeJsonBoolKV(file, F("MQTTOTmessage"), settings.mqtt.bOTmessage);
  writeJsonBoolKV(file, F("MQTTonChangePublishing"), settings.mqtt.bOnChangePublishing);
  writeJsonIntKV(file, F("MQTTinterval"), settings.mqtt.iInterval);
  writeJsonBoolKV(file, F("MQTTseparatesources"), settings.mqtt.bSeparateSources);
  writeJsonBoolKV(file, F("LegacyPort25238Enabled"), settings.mqtt.bLegacyPort25238Enabled);
  writeJsonBoolKV(file, F("MQTTharebootdetection"), settings.mqtt.bHaRebootDetect);
  writeJsonBoolKV(file, F("MQTTdiscoveryAutoVerify"), settings.mqtt.bDiscoveryAutoVerify);
  writeJsonBoolKV(file, F("MQTTuseLegacyOtTopics"), settings.mqtt.bUseLegacyOtTopics);
  writeJsonBoolKV(file, F("MQTTlastPublishedLegacy"), settings.mqtt.bLastPublishedLegacy);  // TASK-648 Task 6: topology stamp
  writeJsonBoolKV(file, F("MQTThaforceupdate"), settings.mqtt.bHaForceUpdate);  // TASK-3581 (GH #708)
  writeJsonBoolKV(file, F("MQTTthermostatDupsCleared"), settings.mqtt.bThermostatDupsCleared);  // TASK-1201: one-shot thermostat_ clear done
  writeJsonBoolKV(file, F("NTPenable"), settings.ntp.bEnable);
  writeJsonStringKV(file, F("NTPtimezone"), settings.ntp.sTimezone);
  writeJsonStringKV(file, F("NTPhostname"), settings.ntp.sHostname);
  writeJsonBoolKV(file, F("NTPsendtime"), settings.ntp.bSendtime);
  writeJsonBoolKV(file, F("LEDblink"), settings.bLEDblink);
  writeJsonBoolKV(file, F("darktheme"), settings.bDarkTheme);
  writeJsonBoolKV(file, F("nightlyrestart"), settings.bNightlyRestart);
  writeJsonBoolKV(file, F("telnetenabled"), settings.bTelnetEnabled);
  writeJsonIntKV(file, F("nightlyrestarthour"), settings.iRestartHour);
  writeJsonIntKV(file, F("boardmode"), settings.iBoardMode);  // ADR-127 combo board-mode cache/override
  writeJsonBoolKV(file, F("ui_onboarded"), settings.ui.bOnboarded);
  writeJsonBoolKV(file, F("sat_onboarded"), settings.ui.bSatOnboarded);
  writeJsonBoolKV(file, F("updatecheck"), settings.ui.bUpdateCheck);              // TASK-2023
  writeJsonBoolKV(file, F("updatecheckasked"), settings.ui.bUpdateCheckAsked);    // TASK-2023
  writeJsonBoolKV(file, F("updatecheckbeta"), settings.ui.bUpdateCheckBeta);      // TASK-2023
  writeJsonBoolKV(file, F("ui_locationoptout"), settings.ui.bLocationOptOut);     // TASK-3227
  writeJsonBoolKV(file, F("GPIOSENSORSenabled"), settings.sensors.bEnabled);
  writeJsonBoolKV(file, F("GPIOSENSORSlegacyformat"), settings.sensors.bLegacyFormat);
  writeJsonIntKV(file, F("GPIOSENSORSpin"), settings.sensors.iPin);
  writeJsonIntKV(file, F("GPIOSENSORSinterval"), settings.sensors.iInterval);
  writeJsonBoolKV(file, F("S0COUNTERenabled"), settings.s0.bEnabled);
  writeJsonIntKV(file, F("S0COUNTERpin"), settings.s0.iPin);
  writeJsonIntKV(file, F("S0COUNTERdebouncetime"), settings.s0.iDebounceTime);
  writeJsonIntKV(file, F("S0COUNTERpulsekw"), settings.s0.iPulsekw);
  writeJsonIntKV(file, F("S0COUNTERinterval"), settings.s0.iInterval);
  writeJsonBoolKV(file, F("OTGWcommandenable"), settings.picBoot.bEnable);
  writeJsonStringKV(file, F("OTGWcommands"), settings.picBoot.sCommands);
  writeJsonBoolKV(file, F("PICtempsensor"), settings.picBoot.bTempSensor);   // TASK-1940, the 1.x key
  writeJsonBoolKV(file, F("GPIOOUTPUTSenabled"), settings.outputs.bEnabled);
  writeJsonIntKV(file, F("GPIOOUTPUTSpin"), settings.outputs.iPin);
  writeJsonIntKV(file, F("GPIOOUTPUTStriggerBit"), settings.outputs.iTriggerBit);
  writeJsonBoolKV(file, F("WebhookEnabled"), settings.webhook.bEnabled);
  writeJsonStringKV(file, F("WebhookURLon"), settings.webhook.sURLon);
  writeJsonStringKV(file, F("WebhookURLoff"), settings.webhook.sURLoff);
  writeJsonIntKV(file, F("WebhookTriggerBit"), settings.webhook.iTriggerBit);
  writeJsonStringKV(file, F("WebhookPayload"), settings.webhook.sPayload);
  writeJsonStringKV(file, F("WebhookContentType"), settings.webhook.sContentType);
  // --- SAT settings ---
  writeJsonBoolKV(file, F("SATenabled"), settings.sat.bEnabled);
  writeJsonBoolKV(file, F("SATmqttfallback"), settings.sat.bMqttFallback);  // TASK-1345
  writeJsonIntKV(file, F("SATconfirmtimeout"), settings.sat.iConfirmTimeoutMin);   // ADR-439
  writeJsonIntKV(file, F("SATstopreason"), settings.sat.iStopReason);   // ADR-439: internal, not in the settings listing
  writeJsonIntKV(file, F("SATsystem"), settings.sat.iHeatingSystem);
  writeJsonIntKV(file, F("SATsource"), settings.sat.iHeatingSource);
  writeJsonIntKV(file, F("SAThpcycle"), settings.sat.iHpCycleSeconds);
  writeJsonFloatKV(file, F("SATtargettemp"), satUserTargetTemp());   // the user's own target, never a preset (TASK-1487)
  writeJsonFloatKV(file, F("SATcoefficient"), settings.sat.fHeatingCurveCoeff);
  writeJsonBoolKV(file, F("SATcurvereset202"), kSatCurveResetMarkerValue);   // TASK-3984: marker, the one-time reset of the slope is done
  writeJsonIntKV(file, F("SATinterval"), settings.sat.iControlInterval);
  writeJsonBoolKV(file, F("SATexternaltemp"), settings.sat.bUseExternalTemp);
  writeJsonFloatKV(file, F("SATpresetcomfort"), settings.sat.fPresetComfort);
  writeJsonFloatKV(file, F("SATpreseteco"), settings.sat.fPresetEco);
  writeJsonFloatKV(file, F("SATpresetaway"), settings.sat.fPresetAway);
  writeJsonFloatKV(file, F("SATpresetsleep"), settings.sat.fPresetSleep);
  writeJsonFloatKV(file, F("SATpresetactivity"), settings.sat.fPresetActivity);
  writeJsonFloatKV(file, F("SATpresethome"), settings.sat.fPresetHome);
  writeJsonIntKV(file, F("SATmaxmodulation"), settings.sat.iMaxRelModulation);
  writeJsonIntKV(file, F("SATpresatmaxtset"), settings.sat.iPreSatMaxTSet);   // TASK-1541: internal, not in the settings listing
  writeJsonIntKV(file, F("SATpresatdhwset"), settings.sat.iPreSatDhwSet);
  writeJsonFloatKV(file, F("SATpwmswitchmargin"), settings.sat.fPwmSwitchMargin);   // TASK-1888
  writeJsonBoolKV(file, F("SATpwmmargin3"), kSatPwmMarginMarkerValue);   // TASK-3151.3: marker, the one-time 1.5/2.0 -> 3.0 migration is done
  writeJsonFloatKV(file, F("SATmodsupdelay"), settings.sat.fModSupDelay);
  writeJsonFloatKV(file, F("SATmodsupoffset"), settings.sat.fModSupOffset);
  writeJsonFloatKV(file, F("SATdhwsetpoint"), settings.sat.fDhwSetpoint);
  writeJsonFloatKV(file, F("SATmaxsetpoint"), settings.sat.fMaxTSetUser);
  writeJsonFloatKV(file, F("SATminstartsetpoint"), settings.sat.fMinStartSetpoint);   // TASK-3269
  writeJsonBoolKV(file, F("SATdhwenabled"), settings.sat.bDhwEnabled);
  writeJsonBoolKV(file, F("SATdhwenable"), settings.sat.bDhwEnable);
  writeJsonBoolKV(file, F("SATpushsetpoint"), settings.sat.bPushSetpoint);
  writeJsonBoolKV(file, F("SATfollowthermostat"), settings.sat.bFollowThermostat);
  writeJsonBoolKV(file, F("SATenabledonce"), settings.sat.bEnabledOnce);   // TASK-3340 AC4: internal marker, settings.ini only
  writeJsonBoolKV(file, F("SATcurveselftune"), settings.sat.bCurveSelfTune);   // TASK-1525
  writeJsonBoolKV(file, F("SATfireplace"), settings.sat.bFireplaceMode);
  writeJsonFloatKV(file, F("SATflameoffset"), settings.sat.fFlameOffOffset);
  writeJsonBoolKV(file, F("SATwindowdetect"), settings.sat.bWindowDetection);
  writeJsonIntKV(file, F("SATwindowminsec"), settings.sat.iWindowMinOpenSec);
  writeJsonFloatKV(file, F("SATtempstep"), settings.sat.fTargetTempStep);
  writeJsonBoolKV(file, F("SATovershootprotection"), settings.sat.bOvershootProtection);
  writeJsonFloatKV(file, F("SATflowoffset"), settings.sat.fFlowOffset);
  writeJsonFloatKV(file, F("SATminpressure"), settings.sat.fMinPressure);
  writeJsonFloatKV(file, F("SATmaxpressure"), settings.sat.fMaxPressure);
  writeJsonFloatKV(file, F("SATmaxpressdrop"), settings.sat.fMaxPressureDrop);
  writeJsonIntKV(file, F("SATmanufacturer"), settings.sat.iManufacturer);
  writeJsonBoolKV(file, F("SATweatherenable"), settings.sat.bWeatherEnable);
  // TASK-3341 (ADR-336): the new keys first (4 decimals), then the old keys with the same location, so a downgrade keeps it (2.0.x dual-write)
  // Four decimals, about 11 m, on all four lines (coordinator 2026-12-12, architect second read of TASK-3423): the text is the float printed with
  // %.4f, which reads back as the same float32 for every |value| up to 180 and which the recorder snapshot rounds to 0.1 like every other
  // location text. The key names end in lat or lon on purpose: diagNameIsLocation (localRecording.h) matches on that suffix.
  writeJsonFloatKV(file, F("locationlat"), settings.location.fLat, 4);
  writeJsonFloatKV(file, F("locationlon"), settings.location.fLon, 4);
  writeJsonFloatKV(file, F("SATweatherlat"), settings.location.fLat, 4);
  writeJsonFloatKV(file, F("SATweatherlon"), settings.location.fLon, 4);
  writeJsonIntKV(file, F("SATweatherinterval"), settings.sat.iWeatherInterval);
  writeJsonFloatKV(file, F("SATboilercapacity"), settings.sat.fBoilerCapacity);
  writeJsonFloatKV(file, F("SATdhwcapacity"), settings.sat.fDhwCapacity);
  writeJsonFloatKV(file, F("SATboilerminpower"), settings.sat.fBoilerMinPower);   // TASK-3730
  writeJsonFloatKV(file, F("SATboilerratedkw"), settings.sat.fBoilerRatedKW);
  writeJsonFloatKV(file, F("SATboilerefficiency"), settings.sat.fBoilerEfficiency);
  writeJsonFloatKV(file, F("SATminconsumption"), settings.sat.fMinConsumption);
  writeJsonFloatKV(file, F("SATmaxconsumption"), settings.sat.fMaxConsumption);
  writeJsonBoolKV(file, F("SATpresetsync"), settings.sat.bPresetSync);
  writeJsonStringKV(file, F("SATpresetsynctopic"), settings.sat.sPresetSyncTopic);
  writeJsonBoolKV(file, F("SATsimulation"), settings.sat.bSimulation);
  writeJsonFloatKV(file, F("SATsimheatrate"), settings.sat.fSimHeatRate);
  writeJsonFloatKV(file, F("SATsimcoolrate"), settings.sat.fSimCoolRate);
  writeJsonFloatKV(file, F("SATthermalcoeff"), settings.sat.fThermalCoeff, 4);
  writeJsonBoolKV(file, F("SATsolargain"), settings.sat.bSolarGainEnable);
  writeJsonFloatKV(file, F("SATsolarminrise"), settings.sat.fSolarMinRiseRate);
  writeJsonFloatKV(file, F("SATsolaroffset"), settings.sat.fSolarSetpointOffset);
  writeJsonFloatKV(file, F("SATsolarminelev"), settings.sat.fSolarMinElevation);
  writeJsonBoolKV(file, F("SATsummersimmer"), settings.sat.bSummerSimmer);
  writeJsonFloatKV(file, F("SATsummerthreshold"), settings.sat.fSummerThreshold);
  writeJsonIntKV(file, F("SATsummerminhours"), settings.sat.iSummerMinHours);
  writeJsonBoolKV(file, F("SATmultiarea"), settings.sat.bMultiArea);
  writeJsonIntKV(file, F("SATmultiareacount"), settings.sat.iMultiAreaCount);
  writeJsonFloatKV(file, F("SATareaweight0"), settings.sat.fAreaWeight[0]);
  writeJsonFloatKV(file, F("SATareaweight1"), settings.sat.fAreaWeight[1]);
  writeJsonFloatKV(file, F("SATareaweight2"), settings.sat.fAreaWeight[2]);
  writeJsonFloatKV(file, F("SATareaweight3"), settings.sat.fAreaWeight[3]);
  // SAT Python parity settings (Task #82)
  writeJsonIntKV(file, F("SATsensormaxage"), settings.sat.iSensorMaxAgeS);
  writeJsonIntKV(file, F("SATpvsurplusmaxage"), settings.sat.iPvSurplusMaxAgeS);   // TASK-3771: its presence also says that the one-time 21600 -> 300 of SATsensormaxage is done
  writeJsonBoolKV(file, F("SATerrormon"), settings.sat.bErrorMonitoring);
  writeJsonIntKV(file, F("SATheatingmode"), settings.sat.iHeatingMode);
  writeJsonIntKV(file, F("SATcyclesperhour"), settings.sat.iCyclesPerHour);
  writeJsonIntKV(file, F("SATafterstop"), settings.sat.iAfterStop);   // TASK-3738
  writeJsonFloatKV(file, F("SATvalveoffset"), settings.sat.fValveOffset);
  writeJsonBoolKV(file, F("SATsolarfreezeint"), settings.sat.bSolarFreezeIntegral);
  writeJsonIntKV(file, F("SATflushtreshold"), settings.sat.iSatFlushThresholdH);
  // Multi-zone PID (Task #233)
  writeJsonIntKV(file, F("SATzonecount"), settings.sat.iZoneCount);
  writeJsonIntKV(file, F("SATzonetimeout"), settings.sat.iZoneTimeoutS);
  // TASK-587: DS18B20 sensor-to-SAT-area mapping (area 0..3)
  writeJsonStringKV(file, F("SATsensorarea0"), settings.sat.sSensorArea[0]);
  writeJsonStringKV(file, F("SATsensorarea1"), settings.sat.sSensorArea[1]);
  writeJsonStringKV(file, F("SATsensorarea2"), settings.sat.sSensorArea[2]);
  writeJsonStringKV(file, F("SATsensorarea3"), settings.sat.sSensorArea[3]);
  // PV-surplus setpoint boost (TASK-640)
  writeJsonBoolKV (file, F("SATpvboostenabled"),        settings.sat.bPvBoostEnabled);
  writeJsonIntKV  (file, F("SATpvboostthresholdw"),     settings.sat.iPvBoostThresholdW);
  writeJsonIntKV  (file, F("SATpvboostholds"),          settings.sat.iPvBoostHoldS);
  writeJsonFloatKV(file, F("SATpvboostdeltac"),         settings.sat.fPvBoostDeltaC);
  writeJsonFloatKV(file, F("SATpvboostmaxindoorc"),     settings.sat.fPvBoostMaxIndoorC);
  writeJsonIntKV  (file, F("SATpvboostmaxdurationmin"), settings.sat.iPvBoostMaxDurationMin);
  // BLE temperature sensor (Task #20). ESP-abstraction Tier 2 (TASK-742):
  // serialised unconditionally (fields exist on both platforms) so settings.json
  // round-trips between ESP8266 and ESP32; on ESP8266 these write zero/empty.
  writeJsonBoolKV(file, F("SATbleenable"), settings.sat.bBleEnable);
  writeJsonBoolKV(file, F("SATbleriskack"), settings.sat.bBleRiskAck);
  writeJsonBoolKV(file, F("SATblefailover"), settings.sat.bBleFailover);
  writeJsonBoolKV(file, F("SATblepinonly"), kSatBlePinOnlyMarkerValue);   // TASK-3011: marker, the one-time BLE pin/failover migration is done
  writeJsonBoolKV(file, F("SATblepinnotice"), settings.sat.bBlePinNotice); // TASK-3011: internal, not in the settings listing
  writeJsonIntKV(file, F("SATroomsource"), settings.sat.iRoomSource);        // TASK-3011: 0 auto, 1 thermostat, 2 external, 3 ble, 4 areas
  writeJsonStringKV(file, F("SATblemac"), settings.sat.sBleMAC);
  writeJsonIntKV(file, F("SATbleinterval"), settings.sat.iBleInterval);
  // TASK-895: name-prefix filter + ingestion toggle. The prefix is user text;
  // writeJsonStringKV escapes it (pre-escaping into cMsg ran away in place, TASK-1245).
  writeJsonStringKV(file, F("SATblenameprefix"), settings.sat.sBleNamePrefix);
  writeJsonBoolKV(file, F("SATblenamefilteringest"), settings.sat.bBleNameFilterIngest);
  // TASK-508: BLE roster — 8 × {mac, label, bindkey} + count. Indexed-key pattern
  // mirrors fAreaWeight precedent. Empty slots serialise as "" — readers
  // treat that as unused.
  for (uint8_t i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
    writeJsonIndexedStringKV(file, PSTR("SATblemac"), i, settings.sat.sBleMac[i]);
    writeJsonIndexedStringKV(file, PSTR("SATblelabel"), i, settings.sat.sBleLabel[i]);
    // TASK-930 Phase 2: per-slot MiBeacon bindkey (32 hex).
    // Persisted plaintext to settings.ini under the trusted-LAN model, like the
    // MQTT/HTTP passwords; it is masked on the REST read path and in logs.
    writeJsonIndexedStringKV(file, PSTR("SATblebindkey"), i, settings.sat.sBleBindkey[i]);
  }
  writeJsonIntKV(file, F("SATblerostercount"), settings.sat.iBleRosterCount);
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
  // --- OT-direct settings (OTGW32/OT-Thing only) ---
  writeJsonIntKV(file, F("OTDmode"), settings.otd.iMode);
  writeJsonBoolKV(file, F("OTDautodetect"), settings.otd.bAutoDetect);
  writeJsonFloatKV(file, F("OTDsetbacktemp"), settings.otd.fSetbackTemp);
  writeJsonBoolKV(file, F("OTDenableslave"), settings.otd.bEnableSlave);
  writeJsonBoolKV(file, F("OTDsummermode"), settings.otd.bSummerMode);
  writeJsonBoolKV(file, F("OTDfailsafe"), settings.otd.bFailSafe);
  writeJsonIntKV(file, F("OTDmsginterval"), settings.otd.iMsgInterval);
  writeJsonBoolKV(file, F("OTDmsginterval1000"), kOtdOhMarkerValue);   // TASK-3774: marker, the one-time change of a stored 100 is done
  // TASK-933 P2: persist the user-declared bypass-relay-fitted flag so it survives
  // a reboot (the POST dispatch + GET emit already existed; without this line the
  // flag reset to false every boot and the bypass-mode logic could never stay on).
  writeJsonBoolKV(file, F("OTDhasbypassrelay"), settings.otd.bHasBypassRelay);
  // --- TASK-584: ventilation override persistence ---
  writeJsonBoolKV(file, F("OTDventenable"), settings.otd.bVentEnable);
  writeJsonBoolKV(file, F("OTDopenbypass"), settings.otd.bOpenBypass);
  writeJsonBoolKV(file, F("OTDautobypass"), settings.otd.bAutoBypass);
  writeJsonBoolKV(file, F("OTDfreeventenable"), settings.otd.bFreeVentEnable);
  writeJsonIntKV(file, F("OTDventsetpoint"), settings.otd.iVentSetpoint);
  // TASK-1836: command state the PIC keeps in EEPROM
  writeJsonIntKV(file, F("OTDdhwoverride"), settings.otd.iDhwOverride);
  writeJsonFloatKV(file, F("OTDdhwsetpoint"), settings.otd.fDhwSetpoint);
  writeJsonFloatKV(file, F("OTDmaxchsetpoint"), settings.otd.fMaxChSetpoint);
  writeJsonBoolKV(file, F("OTDignoretransitions"), settings.otd.bIgnoreTransitions);
  writeJsonBoolKV(file, F("OTDoverridehb"), settings.otd.bOverrideHB);
  writeJsonBoolKV(file, F("OTDohpicdefault"), kOtdOhMarkerValue);   // TASK-1961: marker, the one-time OH=1 migration is done
  writeJsonStringKV(file, F("OTDunknownids"), settings.otd.sUnknownIds);
#endif
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  // Ethernet static IP (OTGW32 only)
  writeJsonBoolKV(file, F("ETHstaticip"), settings.eth.bStaticIP);
  writeJsonStringKV(file, F("ETHipaddress"), settings.eth.sIPaddress);
  writeJsonStringKV(file, F("ETHgateway"), settings.eth.sGateway);
  writeJsonStringKV(file, F("ETHsubnet"), settings.eth.sSubnet);
  writeJsonStringKV(file, F("ETHdns"), settings.eth.sDNS);
#endif
  // WiFi static IP (empty sStaticIp = DHCP)
  writeJsonStringKV(file, F("WifiStaticIP"), settings.wifi.sStaticIp);
  writeJsonStringKV(file, F("WifiSubnet"),   settings.wifi.sSubnet);
  writeJsonStringKV(file, F("WifiGateway"),  settings.wifi.sGateway);
  writeJsonStringKV(file, F("WifiDns1"),     settings.wifi.sDns1);
  writeJsonStringKV(file, F("WifiDns2"),     settings.wifi.sDns2);
  writeJsonBoolKV(file, F("WifiNoPortal"),   settings.wifi.bNoPortal);   // TASK-1645
  writeJsonBoolKV(file, F("DiagRecordingOn"), settings.diag.bRecordingOn); // TASK-1665: resume the diagnostic recording after a reboot
  size_t tail = file.print(F("\n}\n"));
  bool tailWritten = (tail == 3);
  size_t intended = file.position();
  Debugln(F("\r\n[Settings] State: File write complete, closing file"));
  file.close();  // Close write handle before any subsequent read
  safebootSyncNvs(settings.sHostname, settings.sHTTPpasswd);  // ADR-191: safeboot reads these from NVS
  // TASK-1495: a write that fails later (full or partly written filesystem) leaves a short
  // file. TASK-1913: that is now the temp file; fsCommitTempFile() checks its size and only
  // then renames it over settings.ini, so a short write keeps the old settings.
  // TASK-3195: an upload of settings.ini can land while this write is running (async_tcp vs loop); that file is newer
  if (settingsWriteBlocked()) { LittleFS.remove(SETTINGS_TMP_FILE); return true; }
  if (!fsCommitTempFile(SETTINGS_TMP_FILE, SETTINGS_FILE, tailWritten ? intended : 0)) {
    DebugTf(PSTR("[Settings] Error: short write or rename failed (%u bytes intended), %s kept\r\n"),
            static_cast<unsigned>(intended), SETTINGS_FILE);
    return false;
  }
  settingsNotRead = false;   // TASK-4019: there was no file to lose, and now the file is what RAM holds
  DebugTf(PSTR("[Settings] State: Settings saved successfully to %s\r\n"), SETTINGS_FILE);
  fsOtaRtcDropSettings();   // TASK-1774: flash now holds newer settings than an armed RTC snapshot

  if (show) {
    DebugTln(F("\r\n[Settings] JSON content:"));
    File showFile = LittleFS.open(SETTINGS_FILE, "r");
    while (showFile && showFile.available()) {
      debugTelnet.write(showFile.read());
    }
    if (showFile) showFile.close();
  }
  return true;
} // writeSettings()


//=======================================================================
// TASK-648: set true while parsing if the file carries the MQTTuseLegacyOtTopics key.
// Absent on a 1.x.x config (predates ADR-106) -> readSettings defaults to legacy topics.
static bool g_sawLegacyTopicsKey = false;
static bool g_satCphOutOfSet = false;    // TASK-1375: set when the file carried a SATcyclesperhour other than 3 or 4; the deferred flush then rewrites the snapped value
static bool g_sawLocationLat = false;    // TASK-3341 (ADR-336): set when locationlat is parsed; the old SATweatherlat is then ignored in this file
static bool g_sawLocationLon = false;    // TASK-3341: same for locationlon
static bool g_sawSatFollowKey = false;   // TASK-1259: set when SATfollowthermostat is parsed; its absence means "default to the push-setpoint value"
static bool g_sawOtdOhMarkerKey = false;   // TASK-1961: set when OTDohpicdefault is parsed; absent = OH not yet migrated to 1
static bool g_sawOtdMsgIntervalMarkerKey = false;   // TASK-3774: set when OTDmsginterval1000 is parsed; absent = a stored 100 not yet changed
static bool g_sawSatBlePinOnlyMarkerKey = false;   // TASK-3011: set when SATblepinonly is parsed; absent = BLE pin/failover not yet migrated
static bool g_sawSatPwmMarginMarkerKey = false;   // TASK-3151.3: set when SATpwmmargin3 is parsed; absent = margin not yet migrated
static bool g_sawSatCurveResetKey = false;   // TASK-3984: set when SATcurvereset202 is parsed; absent = the slope of the old self-tune not yet reset
static bool g_sawSatPvAgeKey = false;   // TASK-3771: set when SATpvsurplusmaxage is parsed; absent = SATsensormaxage not yet migrated
static bool g_sawSatZoneCountKey = false;   // TASK-3102: set when SATzonecount is parsed; absent in an existing file = an install from before the key, which keeps 1
// TASK-2013: true while readSettings() applies settings.ini. A value loaded from the file is not a user change:
// SATtargettemp then holds the user's own target (satUserTargetTemp()), so it must not clear a preset that holds the
// live target. Set and restored by readSettings() only, on every exit path (SettingsLoadScope).
static bool g_loadingSettingsFile = false;
struct SettingsLoadScope {
  const bool prev;
  SettingsLoadScope() : prev(g_loadingSettingsFile) { g_loadingSettingsFile = true; }
  ~SettingsLoadScope() { g_loadingSettingsFile = prev; }
};
static bool g_sawOnboardedKey = false;   // TASK-997: set when ui_onboarded is parsed; its absence marks a pre-feature (existing) install
static bool g_sawBleEnableKey = false;   // TASK-1693: set when SATbleenable is parsed; its absence means no stored BLE choice yet
static bool g_bleRefusedNoPsram = false; // TASK-2025: a request for BLE on was refused on a board without PSRAM
// [ble-nopsram-refuse:begin] TASK-2025
// BLE can only be on with PSRAM: without it the scanner exhausts the internal heap (TASK-2025). Every write of
// SATbleenable goes through this, so the boot parse of settings.ini, REST and MQTT all get the same answer.
static bool bleEnableAllowed(bool psram, bool want)
{
  return want && psram;
}
// [ble-nopsram-refuse:end]
// [ble-nopsram-default:begin] TASK-1693
// On a board without PSRAM, BLE starts off: no stored choice means off, and the web UI shows the
// stability warning when the user switches it on (ADR-169 successor). PSRAM boards keep the struct
// default (on), and a stored SATbleenable always wins.
static void applyBleNoPsramDefault(bool psram)
{
  if (!psram) settings.sat.bBleEnable = false;
}
// [ble-nopsram-default:end]

void readSettings(bool show)
{
  SettingsLoadScope loadScope;   // TASK-2013: values from the file are not user changes
  settingsFileReplaced = false;   // TASK-3195: RAM now follows the file again
  DebugTf(PSTR(" %s ..\r\n"), SETTINGS_FILE);
  g_sawLegacyTopicsKey = false;  // reset per parse; updateSetting() sets it when the key is seen
  g_sawOnboardedKey = false;     // TASK-997: same sentinel pattern for the first-time-setup flag
  g_sawBleEnableKey = false;     // TASK-1693: same sentinel pattern for the BLE default
  g_bleRefusedNoPsram = false;   // TASK-2025: set by the setter when a stored true is refused (no PSRAM)
  g_satCphOutOfSet = false;      // TASK-1375: same sentinel pattern for SATcyclesperhour
  g_sawSatFollowKey = false;     // TASK-1259: same sentinel pattern for SATfollowthermostat
  g_sawLocationLat = false;      // TASK-3341: same sentinel pattern for the new location keys (they win over the old SATweather keys)
  g_sawLocationLon = false;
  g_sawOtdOhMarkerKey = false;   // TASK-1961: same sentinel pattern for the OH=1 migration marker
  g_sawOtdMsgIntervalMarkerKey = false;   // TASK-3774: same sentinel pattern for the new MI= default
  g_sawSatPwmMarginMarkerKey = false;   // TASK-2005: same sentinel pattern for the switch margin migration
  g_sawSatBlePinOnlyMarkerKey = false;  // TASK-3011: same sentinel pattern for the BLE pin/failover migration
  g_sawSatCurveResetKey = false;        // TASK-3984: same sentinel pattern for the reset of the heating curve slope
  g_sawSatPvAgeKey = false;             // TASK-3771: same sentinel pattern for the 5 minutes of the external room temperature
  g_sawSatZoneCountKey = false;         // TASK-3102: same sentinel pattern for the zone count default
  if (!LittleFS.exists(SETTINGS_FILE))
  {  //create settings file if it does not exist yet.
    DebugTln(F(" .. file not found! --> created file!"));
    applyBleNoPsramDefault(psramFound());   // TASK-1693: a fresh install without PSRAM starts with BLE off
    settingsUnreadFile = false;             // TASK-4019: gone since it was seen; a skipped write would answer true here, without end
    if (!writeSettings(show)) {   // TASK-4019: no filesystem, or a full one. Reading again would find no file again, without end
      // Go on with the defaults in RAM. The unique id has no default there, and MQTT (on by default) puts it in every topic.
      // Not marked dirty: RAM holds nothing worth saving. The user's file may still be on flash: settingsNotRead protects it.
      settingsNotRead = true;
      if (strlen(settings.mqtt.sUniqueid) == 0) strlcpy(settings.mqtt.sUniqueid, getUniqueId(), sizeof(settings.mqtt.sUniqueid));
      DebugTln(F(" .. settings file not created, use existing defaults."));
      return;
    }
    readSettings(false); //now it should work...
    return;
  }

  File file = LittleFS.open(SETTINGS_FILE, "r");
  if (!file) {
    DebugTln(F("Failed to open settings file, use existing defaults."));
    settingsDirty = true;  // TASK-1495: the next flush rewrites it from RAM
    return;
  }
  if (file.size() == 0) {
    file.close();
    DebugTln(F("Settings file is empty, use existing defaults."));
    settingsDirty = true;  // TASK-1495: an empty file would otherwise stay empty
    return;
  }
  // Own line buffer — prevents cMsg clobber if readSettings() is called from an
  // HTTP handler where file.readBytesUntil() calls yield() internally, which
  // could allow writeSettings() → writeJsonStringKV() to overwrite cMsg mid-parse.
  static char lineBuf[256];
  static char keyBuf[64];
  static char valueBuf[201]; // must fit the largest setting value (WebhookPayload: 201 bytes)

  while (file.available()) {
    size_t len = file.readBytesUntil('\n', lineBuf, sizeof(lineBuf) - 1);
    lineBuf[len] = '\0';
    if (len == (sizeof(lineBuf) - 1)) {
      // Line was longer than lineBuf — discard remainder and skip it.
      while (file.available()) {
        char discardBuf[32];
        size_t chunkLen = file.readBytesUntil('\n', discardBuf, sizeof(discardBuf) - 1);
        if (chunkLen < (sizeof(discardBuf) - 1)) break;
        yield();
      }
      continue;
    }

    if (parseJsonKVLine(lineBuf, keyBuf, sizeof(keyBuf), valueBuf, sizeof(valueBuf))) {
      if (strcasecmp_P(keyBuf, PSTR("SATcyclesperhour")) == 0) {
        const int cph = atoi(valueBuf);
        if (cph != 3 && cph != 4) g_satCphOutOfSet = true;
      }
      updateSetting(keyBuf, valueBuf);
    }
  }
  file.close();
  settingsNotRead = settingsUnreadFile = false;   // TASK-4019: RAM follows the file, the password is known

  // Loading from file must NOT trigger a rewrite or service restarts —
  // clear any dirty/side-effect state set by updateSetting() above.
  settingsDirty = false;
  pendingSideEffects = 0;
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
  otdModeSettingCancel();   // TASK-1702: the boot path sets the mode in initOTDirect()
#endif

  // Post-processing: apply defaults for any missing or empty values
  if (strlen(settings.sHostname) == 0) strlcpy(settings.sHostname, _HOSTNAME, sizeof(settings.sHostname));

  char *trimmedUser = trimwhitespace(settings.mqtt.sUser);
  if (trimmedUser != settings.mqtt.sUser) memmove(settings.mqtt.sUser, trimmedUser, strlen(trimmedUser) + 1);
  char *trimmedPasswd = trimwhitespace(settings.mqtt.sPasswd);
  if (trimmedPasswd != settings.mqtt.sPasswd) memmove(settings.mqtt.sPasswd, trimmedPasswd, strlen(trimmedPasswd) + 1);

  if (strlen(settings.mqtt.sTopTopic) == 0 || strcmp_P(settings.mqtt.sTopTopic, PSTR("null")) == 0) {
    strlcpy(settings.mqtt.sTopTopic, MQTT_NAME_DEFAULT, sizeof(settings.mqtt.sTopTopic));
    for (int i = 0; settings.mqtt.sTopTopic[i]; i++) settings.mqtt.sTopTopic[i] = tolower(settings.mqtt.sTopTopic[i]);
  }
  if (strlen(settings.mqtt.sHaprefix) == 0 || strcmp_P(settings.mqtt.sHaprefix, PSTR("null")) == 0)
    strlcpy(settings.mqtt.sHaprefix, HOME_ASSISTANT_DISCOVERY_PREFIX, sizeof(settings.mqtt.sHaprefix));
  if (strlen(settings.mqtt.sUniqueid) == 0 || strcmp_P(settings.mqtt.sUniqueid, PSTR("null")) == 0)
    strlcpy(settings.mqtt.sUniqueid, getUniqueId(), sizeof(settings.mqtt.sUniqueid));
  // TASK-648: topic naming (bUseLegacyOtTopics) and device topology (bLegacyMode) are
  // INDEPENDENT axes. Device topology defaults to modern five-device for everyone.
  // Topic naming defaults to LEGACY for a 1.x.x upgrade (its config predates ADR-106, so
  // the MQTTuseLegacyOtTopics key was absent from the file) and to NEW for fresh installs
  // and existing 2.0.0 configs (which carry the key, written by writeSettings). The key's
  // presence is its own sentinel: g_sawLegacyTopicsKey is set when the key is parsed.
  if (!g_sawLegacyTopicsKey) {
    settings.mqtt.bUseLegacyOtTopics = true;   // 1.x.x upgrade: keep old topic names so existing automations survive
    settingsDirty = true;                      // deferred persist; the key then exists on the next boot
    DebugTln(F("[Settings] 1.x.x upgrade detected (no MQTTuseLegacyOtTopics key): defaulting to legacy OT topics. Opt in to new topics in settings."));
  }
  // TASK-997: first-time-setup wizard runs ONLY on a genuinely fresh device. A fresh
  // install has no settings file, so writeSettings() above created it WITH ui_onboarded
  // (=false) and the re-read sees the key -> onboard. An EXISTING install that predates
  // this feature parsed a file WITHOUT the key -> migrate it to onboarded so the wizard
  // never appears for already-configured users ("only the first time ever").
  // TASK-1693: no stored BLE choice (e.g. settings from 1.x): without PSRAM BLE starts off. The deferred
  // flush persists the key, so from then on the stored value wins.
  if (!g_sawBleEnableKey && !psramFound()) {
    applyBleNoPsramDefault(false);
    settingsDirty = true;
    DebugTln(F("[Settings] no SATbleenable key on a board without PSRAM: BLE off by default"));
  }
  // TASK-2025: a stored SATbleenable=true on a board without PSRAM was refused by the setter; persist the off once.
  if (g_bleRefusedNoPsram) {
    settingsDirty = true;
    DebugTln(F("[Settings] SATbleenable=true refused: BLE needs PSRAM on this board (TASK-2025)"));
  }
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
  // [otd-oh-migrate:begin] TASK-1961 (Robert, option B): OH= defaults to 1 like the PIC (gateway.asm 6.8 SavedSettings
  // :5459 sets OverrideHigh). A file without the OTDohpicdefault marker was written before this release; it gets OH=1
  // once, whatever OTDoverridehb it holds (since beta.203 every save wrote that key, so a stored 0 is no user choice).
  // The deferred flush writes the marker, so an OH=0 set after this boot stays.
  if (!g_sawOtdOhMarkerKey) {
    settings.otd.bOverrideHB = true;
    settingsDirty = true;
    DebugTln(F("[Settings] no OTDohpicdefault marker: OH= set to 1 once (PIC default)"));
  }
  // [otd-oh-migrate:end]
  // [otd-msginterval-migrate:begin] TASK-3774 (ADR-378): the default gap is 1000 ms. Every save wrote OTDmsginterval, so a stored 100 is the
  // old default: it becomes 1000 once. Any other value is a user choice and stays, and so does a 100 set after this boot.
  if (!g_sawOtdMsgIntervalMarkerKey) {
    if (settings.otd.iMsgInterval == 100) settings.otd.iMsgInterval = 1000;
    settingsDirty = true;
    DebugTln(F("[Settings] no OTDmsginterval1000 marker: a stored MI= of 100 becomes 1000 once"));
  }
  // [otd-msginterval-migrate:end]
#endif
  // [sat-pwmmargin-migrate:begin] TASK-3151.3 (Robert 2026-11-28 08:57 and the coordinator, ADR-306: thermo-nova's 3.0 is the new
  // default). Since TASK-1888 every save wrote SATpwmswitchmargin, so a stored 1.5 or 2.0 is an old default (TASK-2005 moved 1.5
  // to 2.0) and cannot be told from a deliberate choice: it becomes 3.0 once. Any other value is a user choice and stays; an
  // unset value is the default 3.0. The deferred flush writes the marker (SATpwmmargin3), so a 2.0 set after this boot stays.
  if (!g_sawSatPwmMarginMarkerKey) {
    const float m = settings.sat.fPwmSwitchMargin;
    if (fabsf(m - 1.5f) < 0.01f || fabsf(m - 2.0f) < 0.01f) settings.sat.fPwmSwitchMargin = 3.0f;
    settingsDirty = true;
    DebugTln(F("[Settings] no SATpwmmargin3 marker: a stored PWM switch margin of 1.5 or 2.0 becomes 3.0 once"));
  }
  // [sat-pwmmargin-migrate:end]
  // [sat-blepinonly-migrate:begin] TASK-3011 (entry 451, Robert Q2 A and Q3 C). BLE now feeds SAT only from a pinned sensor.
  // A stored pin may have been set by the removed auto-select (TASK-508) or by the user; the firmware cannot tell them apart,
  // so every stored pin stays (it keeps driving SAT) and is flagged once for confirmation. A stored bBleFailover=true (the
  // old default, which could switch to an unchosen sensor) is reset once to off.
  if (!g_sawSatBlePinOnlyMarkerKey) {
    settings.sat.bBleFailover = false;
    settings.sat.bBlePinNotice = (settings.sat.sBleMAC[0] != '\0');
    settingsDirty = true;
    DebugTf(PSTR("[Settings] no SATblepinonly marker: BLE failover off; stored BLE pin '%s' %s\r\n"),
            settings.sat.sBleMAC, settings.sat.bBlePinNotice ? "kept, needs confirmation" : "none");
  }
  // [sat-blepinonly-migrate:end]
  // [sat-roomage-migrate:begin] TASK-3771 (entry 698, Robert). An external room temperature is valid for 5 minutes, was 6 hours. A file
  // without SATpvsurplusmaxage is from before this change: a stored 21600 is the old default and becomes 300 once, any other value is
  // the user's and stays. The PV surplus used the same setting until now and keeps that value (see the SATsensormaxage setter).
  if (!g_sawSatPvAgeKey) {
    if (settings.sat.iSensorMaxAgeS == 21600UL) settings.sat.iSensorMaxAgeS = 300;
    settingsDirty = true;
    DebugTln(F("[Settings] file from before SATpvsurplusmaxage: SATsensormaxage checked once (21600 becomes 300)"));
  }
  // [sat-roomage-migrate:end]
  // [sat-curvereset-migrate:begin] TASK-3984 (Robert, 2026-12-30). Before TASK-3948 the self-tune counted night setback hours and could lower
  // the slope down to 0.1. A file without SATcurvereset202 is from before that fix: the slope goes back to the default once and the
  // self-tune starts again with an empty window and an empty step history. The firmware cannot tell a wrong step from a right one, so this
  // holds for every stored slope, also with the self-tune off (Robert). The deferred flush writes the marker, so a slope set or tuned after
  // this boot stays.
  if (!g_sawSatCurveResetKey) {
    DebugTf(PSTR("[Settings] no SATcurvereset202 marker: heating curve slope %.2f becomes 2.00 once, the self-tune starts again\r\n"),
            (double)settings.sat.fHeatingCurveCoeff);
    settings.sat.fHeatingCurveCoeff = 2.0f;   // the default of SATtypes.h
    satCurveTuneForgetStored();
    settingsDirty = true;
  }
  // [sat-curvereset-migrate:end]
  // [sat-zonecount-migrate:begin] TASK-3102 (entry 503, Robert Q12 A; entry 459). The default of SATzonecount is now 0 (no extra
  // rooms). A settings file that predates the key has no stored value, so the install ran with the old default 1: it keeps 1 and the
  // key is persisted, so this runs once. A fresh install writes its in-RAM defaults first (readSettings creates the file), so
  // the key is present and 0 applies. A stored 0..4 is never changed.
  if (!g_sawSatZoneCountKey) {
    settings.sat.iZoneCount = 1;
    settingsDirty = true;
    DebugTln(F("[Settings] no SATzonecount key: an install from before the key keeps 1 extra room"));
  }
  // [sat-zonecount-migrate:end]
  if (!g_sawOnboardedKey) {
    settings.ui.bOnboarded = true;
    settingsDirty = true;              // persist the key so this migration runs once
    DebugTln(F("[Settings] existing install (no ui_onboarded key): marking as already onboarded."));
  }
  // TASK-1375: an out-of-set SATcyclesperhour (2, 5, 6 from earlier builds) was snapped to 3 or 4 by the
  // setter; persist the snapped value through the deferred flush, not a write here.
  if (g_satCphOutOfSet) {
    settingsDirty = true;
    DebugTf(PSTR("[Settings] SATcyclesperhour out of set, snapped to %u\r\n"), (unsigned)settings.sat.iCyclesPerHour);
  }
  // TASK-1259: a unit that has no stored SATfollowthermostat yet follows the thermostat exactly when it
  // pushes the SAT target to it (Sergeant D: on when push-setpoint is on). Applied here, after the whole
  // file is read, because SATpushsetpoint may come later in the file than the follow key would. The
  // derived value is persisted by the deferred flush, so from then on the stored value wins and a later
  // change of push-setpoint does not move it.
  if (!g_sawSatFollowKey) {
    settings.sat.bFollowThermostat = settings.sat.bPushSetpoint;
    settingsDirty = true;
    DebugTf(PSTR("[Settings] no SATfollowthermostat key: default %s (= push-setpoint)\r\n"), CBOOLEAN(settings.sat.bFollowThermostat));
  }
  // TASK-648 Task 6: NO stamp seeding here. bLastPublishedLegacy=false on a
  // legacy upgrade boot means "stamp says modern, but mode is now legacy" —
  // that IS a real migration that needs cleanup. Let the first boot do one
  // benign migration pass (empty-publish to nonexistent modern topics = broker
  // no-op) and stamp true on drain completion. Seeding would silently suppress
  // the migration check and leave modern ghosts after a real switch.
  // See TASK-648 Task 6 design notes for the full invariant.
  if (strlen(settings.ntp.sTimezone) == 0 || strcmp_P(settings.ntp.sTimezone, PSTR("null")) == 0)
    strlcpy(settings.ntp.sTimezone, "Europe/Amsterdam", sizeof(settings.ntp.sTimezone));
  if (strlen(settings.ntp.sHostname) == 0 || strcmp_P(settings.ntp.sHostname, PSTR("null")) == 0)
    strlcpy(settings.ntp.sHostname, NTP_HOST_DEFAULT, sizeof(settings.ntp.sHostname));
  if (strcmp_P(settings.picBoot.sCommands, PSTR("null")) == 0) settings.picBoot.sCommands[0] = 0;

  // ADR-116 one-time migration: an on-change config that still carries the legacy
  // interval=0 (pre-this-release, where the key is absent so the flag defaults true)
  // is bumped to a 60s heartbeat. Persist via the deferred flushSettings() path in
  // loop() — NOT a write here — so the "loading must not rewrite" invariant holds.
  if (settings.mqtt.bOnChangePublishing && settings.mqtt.iInterval == 0) {
    DebugTf(PSTR("[Settings] Migrating MQTTinterval 0 -> %u (on-change publishing default)\r\n"),
            MQTT_DEFAULT_PUBLISH_INTERVAL_SEC);
    settings.mqtt.iInterval = MQTT_DEFAULT_PUBLISH_INTERVAL_SEC;
    settingsDirty = true;  // deferred write; no boot-time writeSettings(), no service restart
  }

  CHANGE_INTERVAL_SEC(timerpollsensor, settings.sensors.iInterval, CATCH_UP_MISSED_TICKS);
  CHANGE_INTERVAL_SEC(timers0counter, settings.s0.iInterval, CATCH_UP_MISSED_TICKS);

  DebugTln(F(" .. done\r\n"));

  if (show) {
    Debugln(F("\r\n==== read Settings ===================================================\r"));
    Debugf(PSTR("Hostname              : %s\r\n"), CSTR(settings.sHostname));
    Debugf(PSTR("HTTP password         : %s\r\n"), settings.sHTTPpasswd[0] ? "***" : "(not set)");
    Debugf(PSTR("MQTT enabled          : %s\r\n"), CBOOLEAN(settings.mqtt.bEnable));
    Debugf(PSTR("MQTT broker           : %s\r\n"), CSTR(settings.mqtt.sBroker));
    Debugf(PSTR("MQTT port             : %d\r\n"), settings.mqtt.iBrokerPort);
    Debugf(PSTR("MQTT username         : %s\r\n"), CSTR(settings.mqtt.sUser));
    Debugf(PSTR("MQTT password set     : %s\r\n"), CBOOLEAN(settings.mqtt.sPasswd[0] != '\0'));
    Debugf(PSTR("MQTT toptopic         : %s\r\n"), CSTR(settings.mqtt.sTopTopic));
    Debugf(PSTR("MQTT uniqueid         : %s\r\n"), CSTR(settings.mqtt.sUniqueid));
    Debugf(PSTR("MQTT publish on change: %s\r\n"), CBOOLEAN(settings.mqtt.bOnChangePublishing));
    Debugf(PSTR("MQTT separate sources : %s\r\n"), CBOOLEAN(settings.mqtt.bSeparateSources));
    Debugf(PSTR("Legacy port 25238     : %s\r\n"), CBOOLEAN(settings.mqtt.bLegacyPort25238Enabled));
    Debugf(PSTR("MQTT interval         : %d\r\n"), settings.mqtt.iInterval);
    Debugf(PSTR("HA prefix             : %s\r\n"), CSTR(settings.mqtt.sHaprefix));
    Debugf(PSTR("HA reboot detection   : %s\r\n"), CBOOLEAN(settings.mqtt.bHaRebootDetect));
    Debugf(PSTR("HA force_update 24/27 : %s\r\n"), CBOOLEAN(settings.mqtt.bHaForceUpdate));
    Debugf(PSTR("Discovery auto-verify : %s\r\n"), CBOOLEAN(settings.mqtt.bDiscoveryAutoVerify));
    Debugf(PSTR("Use legacy OT topics  : %s\r\n"), CBOOLEAN(settings.mqtt.bUseLegacyOtTopics));
    Debugf(PSTR("NTP enabled           : %s\r\n"), CBOOLEAN(settings.ntp.bEnable));
    Debugf(PSTR("NPT timezone          : %s\r\n"), CSTR(settings.ntp.sTimezone));
    Debugf(PSTR("NPT hostname          : %s\r\n"), CSTR(settings.ntp.sHostname));
    Debugf(PSTR("NPT send time         : %s\r\n"), CBOOLEAN(settings.ntp.bSendtime));
    Debugf(PSTR("Led Blink             : %s\r\n"), CBOOLEAN(settings.bLEDblink));
    Debugf(PSTR("Nightly Restart       : %s (hour=%d)\r\n"), CBOOLEAN(settings.bNightlyRestart), settings.iRestartHour);
    Debugf(PSTR("Telnet console (23)   : %s\r\n"), CBOOLEAN(settings.bTelnetEnabled));
    Debugf(PSTR("Board Mode (ADR-127)  : %d (0=auto,1=pic,2=otdirect,3=pic-pro,4=diyless)\r\n"), settings.iBoardMode);
    Debugf(PSTR("GPIO Sensors          : %s\r\n"), CBOOLEAN(settings.sensors.bEnabled));
    Debugf(PSTR("GPIO Sen. Legacy      : %s\r\n"), CBOOLEAN(settings.sensors.bLegacyFormat));
    Debugf(PSTR("GPIO Sen. Pin         : %d\r\n"), settings.sensors.iPin);
    Debugf(PSTR("GPIO Interval         : %d\r\n"), settings.sensors.iInterval);
    Debugf(PSTR("S0 Counter            : %s\r\n"), CBOOLEAN(settings.s0.bEnabled));
    Debugf(PSTR("S0 Counter Pin        : %d\r\n"), settings.s0.iPin);
    Debugf(PSTR("S0 Counter Debouncetime:%d\r\n"), settings.s0.iDebounceTime);
    Debugf(PSTR("S0 Counter Pulses/kw  : %d\r\n"), settings.s0.iPulsekw);
    Debugf(PSTR("S0 Counter Interval   : %d\r\n"), settings.s0.iInterval);
    Debugf(PSTR("OTGW boot cmd enabled : %s\r\n"), CBOOLEAN(settings.picBoot.bEnable));
    Debugf(PSTR("OTGW boot cmd         : %s\r\n"), CSTR(settings.picBoot.sCommands));
    Debugf(PSTR("GPIO Outputs          : %s\r\n"), CBOOLEAN(settings.outputs.bEnabled));
    Debugf(PSTR("GPIO Out. Pin         : %d\r\n"), settings.outputs.iPin);
    Debugf(PSTR("GPIO Out. Trg. Bit    : %d\r\n"), settings.outputs.iTriggerBit);
    Debugf(PSTR("Webhook enabled       : %s\r\n"), CBOOLEAN(settings.webhook.bEnabled));
    Debugf(PSTR("Webhook URL ON set    : %s\r\n"), CBOOLEAN(settings.webhook.sURLon[0] != '\0'));
    Debugf(PSTR("Webhook URL OFF set   : %s\r\n"), CBOOLEAN(settings.webhook.sURLoff[0] != '\0'));
    Debugf(PSTR("Webhook Trigger Bit   : %d\r\n"), settings.webhook.iTriggerBit);
    Debugf(PSTR("Webhook Payload set   : %s\r\n"), CBOOLEAN(settings.webhook.sPayload[0] != '\0'));
    Debugf(PSTR("Webhook ContentType   : %s\r\n"), CSTR(settings.webhook.sContentType));
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
    Debugf(PSTR("OTD Mode              : %d\r\n"), settings.otd.iMode);
    Debugf(PSTR("OTD Auto-detect       : %s\r\n"), CBOOLEAN(settings.otd.bAutoDetect));
    Debugf(PSTR("OTD Setback temp      : "));
    { char tb[8]; dtostrf(settings.otd.fSetbackTemp, 1, 1, tb); Debugf(PSTR("%s\r\n"), tb); }
    Debugf(PSTR("OTD Enable slave      : %s\r\n"), CBOOLEAN(settings.otd.bEnableSlave));
#endif
  }

  Debugln(F("-\r\n"));

  safebootSyncNvs(settings.sHostname, settings.sHTTPpasswd);  // ADR-191: safeboot reads these from NVS
} // readSettings()


//=======================================================================
// Parse a float setting and clamp it to [lo, hi]. The whole text must be one number, with a decimal point or a
// decimal comma (TASK-3733: strtof() stops at a comma, so "0,69" was stored as 0). Anything else keeps the current
// value, and so does "nan" or "inf": constrain() passes NaN through, and a NaN would be written as 'nan' into
// settings.ini and the REST JSON (TASK-1243). A caller that must know whether the text is a number passes NAN as the
// current value: NAN comes back only for a refused text (postSettings()).
// The line names neither the posted text nor the current value: this function also parses the weather
// latitude and longitude, and the debug text goes into the remote telemetry stream (a location is
// recorded at 0.1 degree only). The field and its redacted value are on the echo line of updateSetting().
static float clampSettingFloat(const char* newValue, float current, float lo, float hi)
{
  char num[48];
  size_t n = 0;
  for (; newValue[n] != '\0' && n < sizeof(num) - 1; n++) num[n] = (newValue[n] == ',') ? '.' : newValue[n];
  num[n] = '\0';
  char* end = nullptr;
  const float v = strtof(num, &end);
  bool isNumber = (end != num) && newValue[n] == '\0' && isfinite(v);
  while (*end == ' ' || *end == '\t' || *end == '\r' || *end == '\n') end++;
  if (*end != '\0') isNumber = false;
  if (!isNumber) {
    DebugTln(F("[Settings] Ignoring a value that is not a number, keeping the current one"));
    return current;
  }
  return constrain(v, lo, hi);
}

// TASK-1373: user Max flow setpoint. 0 = not chosen; 1..19 (a typo) and non-finite input keep the current
// value, anything else is cut at SAT_MAXTSET_MAX.
static float parseMaxTSetUser(const char* newValue, float current)
{
  // -1 as the lower bound keeps a negative input out of 0 ("not chosen"): it fails satMaxTSetInputOk() below.
  const float v = clampSettingFloat(newValue, current, -1.0f, (float)SAT_MAXTSET_MAX);
  if (!satMaxTSetInputOk(v)) {
    DebugTf(PSTR("[Settings] Ignoring SATmaxsetpoint [%s], keeping %.1f\r\n"), newValue, current);
    return current;
  }
  return v;
}

// TASK-3405: fingerprint of the settings struct for the no-op check of updateSetting(). Two 32-bit lanes over the struct
// word by word. Every step is a bijection in the state and in the word (xor or add, an odd multiplier, a fold of the high
// half into the low half), so two inputs that differ in exactly one word always give different values. The fold carries
// the upper bits down: without it, a flip of bit 31 in two different words cancels. Inputs that differ in several words
// collide with a probability of about 2^-64 (heuristic, not proven). Pure arithmetic: no allocation and no shared state,
// so every task may call it, also while another task is inside updateSetting().
static uint64_t settingsFingerprint(const void* data, size_t len)
{
  const uint8_t* p = static_cast<const uint8_t*>(data);
  uint32_t h1 = 2166136261u, h2 = 0x9E3779B9u;
  size_t i = 0;
  for (; i + 4 <= len; i += 4) {
    uint32_t w;
    memcpy(&w, p + i, sizeof(w));
    h1 = (h1 ^ w) * 16777619u;     h1 ^= h1 >> 16;
    h2 = (h2 + w) * 0x85EBCA6Bu;   h2 ^= h2 >> 13;
  }
  for (; i < len; i++) {
    h1 = (h1 ^ p[i]) * 16777619u;     h1 ^= h1 >> 16;
    h2 = (h2 + p[i]) * 0x85EBCA6Bu;   h2 ^= h2 >> 13;
  }
  return ((uint64_t)h2 << 32) | h1;
}

// TASK-3341 (ADR-336 decision 5, ADR-318 decision 6): the opt-out is a deliberate choice and a place never exists next to it. While it
// is set a place write is ignored on every path: a settings file (in either line order, because the opt-out setter also empties a place
// that was read before it), REST, a MQTT command (a retained one too, which the broker delivers again at every subscribe) and the web
// UI. Only an explicit ui_locationoptout=false ends it; the dialog posts that first, then the latitude and the longitude (v2.js locSave).
static bool locationPlaceBlocked(const char *field)
{
  if (!settings.ui.bLocationOptOut) return false;
  DebugTf(PSTR("Location: %s ignored, the location opt-out is set\r\n"), field);
  return true;
}

// TASK-3341 (ADR-336): what a changed location sets going, called by updateSetting() after its no-op check. latWas/lonWas are the values
// from before the cascade; locationCleared says the opt-out emptied the location (the field that was written is then ui_locationoptout,
// so the two location items go out here, under the wire names). Slice B adds the device-record sync to this one place.
static void locationChangedApply(float latWas, float lonWas, bool locationCleared)
{
  (void)locationCleared;
  if (settings.location.fLat == latWas && settings.location.fLon == lonWas) return;
  weatherLocationChanged();   // a fetch for the new place within 60 s; none for 0,0 (SATweather.ino)
  remoteTelemetryLocationChanged();   // ADR-337: the device record gets the new place with the next upload
#if HAS_REMOTE_TELEMETRY
  if (locationCleared) {
    remoteTelemetryEvSetting("SATweatherlat", "0");
    remoteTelemetryEvSetting("SATweatherlon", "0");
  }
#endif
}

// TASK-3782: the settings that updateSetting() reads with atoi()/atol(). atoi("abc") and atoi("") are 0, so such a text used to be
// stored as 0 or as the lowest allowed value. tests/test_settings_whole_number_3782.py keeps this list equal to the setters.
// Not in the list: SATpvboostenabled ("true" is valid) and SATroomsource (takes names, satRoomSourceParse()).
static const char* const PROGMEM intSettings[] = {
  "boardmode", "gpiooutputspin", "gpiooutputstriggerbit", "gpiosensorsinterval", "gpiosensorspin",
  "mqttbrokerport", "mqttinterval", "nightlyrestarthour",
  "otddhwoverride", "otdmode", "otdmsginterval", "otdventsetpoint",
  "s0counterdebouncetime", "s0counterinterval", "s0counterpin", "s0counterpulsekw",
  "satafterstop", "satbleinterval", "satblerostercount", "satconfirmtimeout", "satcyclesperhour", "satflushtreshold", "satheatingmode", "sathpcycle",
  "satinterval", "satmanufacturer", "satmaxmodulation", "satmultiareacount", "satpresatdhwset", "satpresatmaxtset",
  "satpvboostholds", "satpvboostmaxdurationmin", "satpvboostthresholdw", "satpvsurplusmaxage", "satsensormaxage", "satsource",
  "satstopreason", "satsummerminhours", "satsystem", "satweatherinterval", "satwindowminsec", "satzonecount", "satzonetimeout",
  "webhooktriggerbit",
};

static bool isIntSetting(const char* field) {
  for (size_t i = 0; i < sizeof(intSettings) / sizeof(intSettings[0]); i++) {
    if (strcasecmp(field, intSettings[i]) == 0) return true;
  }
  return false;
}

// True when the whole text is one whole number. "5.0" counts (Home Assistant sends a whole number like that), with a point or a
// comma and at most two zeros: "1.000" can mean one or a thousand, so it is refused, like "5.7".
static bool isWholeNumberText(const char* value) {
  if (value == nullptr) return false;
  const char* p = value;
  while (isspace((unsigned char)*p)) p++;
  if (*p == '-' || *p == '+') p++;
  if (!isdigit((unsigned char)*p)) return false;
  while (isdigit((unsigned char)*p)) p++;
  if (*p == '.' || *p == ',') {
    p++;
    for (uint8_t zeros = 0; zeros < 2 && *p == '0'; zeros++) p++;
  }
  while (isspace((unsigned char)*p)) p++;
  return *p == '\0';
}

static bool satBleMacValid(const char* m) {           // empty (clear) or 17-char colon-hex
  if (!m || m[0] == '\0') return true;
  if (strlen(m) != 17) return false;
  for (int p = 0; p < 17; p++) {
    if (p == 2 || p == 5 || p == 8 || p == 11 || p == 14) { if (m[p] != ':') return false; }
    else if (!isxdigit((unsigned char)m[p])) return false;
  }
  return true;
}

// TASK-3850: the settings that hold the address of a room sensor. Returns the message for a wrong text, nullptr when it is right or the
// setting is another one. A SAT area takes a Bluetooth address or the 16 digits of a DS18B20 (ADR-178).
const __FlashStringHelper* sensorAddressError(const char* field, const char* value) {
  if (satBleMacValid(value)) return nullptr;
  if (strcasecmp_P(field, PSTR("SATblemac")) == 0) return F("value must be empty or a Bluetooth address, such as AA:BB:CC:DD:EE:FF");
  if (strncasecmp_P(field, PSTR("SATsensorarea"), 13) != 0) return nullptr;
  size_t n = 0;
  while (isxdigit((unsigned char)value[n])) n++;
  if (n == 16 && value[n] == '\0') return nullptr;
  return F("value must be empty, a Bluetooth address such as AA:BB:CC:DD:EE:FF, or the 16 digits (0-9, A-F) of a DS18B20");
}

//=======================================================================
void updateSetting(const char *field, const char *newValue)
{ //do not just trust the caller to do the right thing, server side validation is here!
  // Mask password fields in debug log to avoid leaking credentials
  // (TASK-930: + per-slot MiBeacon bindkey secret, SATblebindkeyN)
  // SATweatherapikey is no longer a setting (TASK-1280), but an older settings.ini
  // still carries the OpenWeatherMap key; it is ignored on load and stays masked here.
  if (strcasecmp_P(field, PSTR("httppasswd")) == 0 ||
      strcasecmp_P(field, PSTR("MQTTpasswd")) == 0 ||
      strcasecmp_P(field, PSTR("SATweatherapikey")) == 0 ||
      strncasecmp_P(field, PSTR("SATblebindkey"), 13) == 0) {
    DebugTf(PSTR("-> field[%s], newValue[***]\r\n"), field);
  } else {
    // the debug text goes into the remote telemetry stream (ADR-302 dec. 3): every value passes diagRedactSetting, so free text
    // (webhook URL with its token, host names, topics, addresses) shows as set/empty, a location at 0.1 degree, a plain number or boolean as is
    char shownBuf[24];
    diagRedactSetting(field, newValue ? newValue : "", shownBuf, sizeof(shownBuf));
    DebugTf(PSTR("-> field[%s], newValue[%s]\r\n"), field, shownBuf);
  }

  // TASK-3782: one check for every way in (REST, MQTT, settings.ini). At boot the setting keeps its default.
  if (isIntSetting(field) && !isWholeNumberText(newValue)) {
    DebugTf(PSTR("[Settings] %s: not a whole number, keeping the current value\r\n"), field);
    if (strcasecmp_P(field, PSTR("SATzonecount")) == 0) g_sawSatZoneCountKey = true;   // the key is there: not an install from before it (TASK-3102)
    return;
  }

  // TASK-3850: a wrong address of a room sensor is refused for REST and MQTT. A line of settings.ini is taken as it is, so an
  // upgrade changes nothing for an address that was stored before this check.
  if (!g_loadingSettingsFile && sensorAddressError(field, newValue) != nullptr) {
    DebugTf(PSTR("[Settings] %s: not a sensor address, keeping the current value\r\n"), field);
    return;
  }

  // TASK-564: per-field no-op detection. SergeantD's alpha.3 telnet log showed
  // 6 full /settings.ini rewrites in 14 s for a single SAT/BLE form interaction
  // because identical-value writes (satblemac flushed twice with the same empty
  // value; satexternaltemp toggled false→true→false→true) all marked the
  // settings dirty. The fingerprint of the settings struct at entry is a local of this call, so a preempting or
  // nested update on another task cannot overwrite it (TASK-3405). Every change confined to one 32-bit word is
  // detected; a change spread over several words collides with a probability of about 2^-64 (heuristic).
  const uint64_t settingsFp = settingsFingerprint(&settings, sizeof(settings));
  const float locLatWas = settings.location.fLat, locLonWas = settings.location.fLon;   // TASK-3341: for locationChangedApply() below
  bool locationCleared = false;   // set by the ui_locationoptout setter when it emptied the location
  uint8_t sideEffects = 0;   // TASK-3405: this call's service-restart bits, published below once the update is a real change

  if (strcasecmp_P(field, PSTR("hostname"))==0)
  { //make sure we have a valid hostname here...
    strlcpy(settings.sHostname, newValue, sizeof(settings.sHostname));
    if (strlen(settings.sHostname)==0) snprintf_P(settings.sHostname, sizeof(settings.sHostname), PSTR("OTGW-%06x"), (unsigned int)platformChipId());
    
    //strip away anything beyond the dot
    char *dot = strchr(settings.sHostname, '.');
    if (dot) *dot = '\0';
    
    // Defer MDNS/LLMNR and MQTT restart to flushSettings()
    sideEffects |= SIDE_EFFECT_MDNS | SIDE_EFFECT_MQTT;

    Debugln();
    DebugTf(PSTR("Need reboot before new %s.local will be available!\r\n\n"), settings.sHostname);
  }

  else if (strcasecmp_P(field, PSTR("DeviceManufacturer")) == 0) {
    strlcpy(settings.device.sManufacturer, newValue, sizeof(settings.device.sManufacturer));
  }
  else if (strcasecmp_P(field, PSTR("DeviceModel")) == 0) {
    strlcpy(settings.device.sModel, newValue, sizeof(settings.device.sModel));
  }
  else if (strcasecmp_P(field, PSTR("httppasswd")) == 0) {
    // Only update if not the placeholder value.
    if (newValue && !isHttpPasswordPlaceholder(newValue)) {
      strlcpy(settings.sHTTPpasswd, newValue, sizeof(settings.sHTTPpasswd));
      // Trim leading/trailing whitespace — trailing spaces are easy to enter in the UI
      char* trimmed = trimwhitespace(settings.sHTTPpasswd);
      if (trimmed != settings.sHTTPpasswd) memmove(settings.sHTTPpasswd, trimmed, strlen(trimmed) + 1);
      // Update OTA update server credentials immediately
      if (settings.sHTTPpasswd[0] != '\0') {
        httpUpdater.updateCredentials("admin", settings.sHTTPpasswd);
      } else {
        httpUpdater.updateCredentials("", "");
      }
    }
  }
  else if (strcasecmp_P(field, PSTR("MQTTenable"))==0)      settings.mqtt.bEnable = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("MQTTbroker")) == 0)    strlcpy(settings.mqtt.sBroker, newValue, sizeof(settings.mqtt.sBroker));
  else if (strcasecmp_P(field, PSTR("MQTTbrokerPort"))==0) {
    int port = atoi(newValue);
    if (port < 1 || port > 65535) { DebugTf(PSTR("WARNING: MQTTbrokerPort %d out of range 1-65535, ignored\r\n"), port); }
    else settings.mqtt.iBrokerPort = port;
  }
  else if (strcasecmp_P(field, PSTR("MQTTuser"))==0) {
    strlcpy(settings.mqtt.sUser, newValue, sizeof(settings.mqtt.sUser));
    // Trim leading/trailing whitespace from username
    char* trimmedUser = trimwhitespace(settings.mqtt.sUser);
    if (trimmedUser != settings.mqtt.sUser) {
      memmove(settings.mqtt.sUser, trimmedUser, strlen(trimmedUser) + 1);
    }
  }
  else if (strcasecmp_P(field, PSTR("MQTTpasswd"))==0){
    if (newValue && !isHttpPasswordPlaceholder(newValue)) {
      strlcpy(settings.mqtt.sPasswd, newValue, sizeof(settings.mqtt.sPasswd));
      // Trim leading/trailing whitespace from password
      char* trimmedPasswd = trimwhitespace(settings.mqtt.sPasswd);
      if (trimmedPasswd != settings.mqtt.sPasswd) {
        memmove(settings.mqtt.sPasswd, trimmedPasswd, strlen(trimmedPasswd) + 1);
      }
    }
  }
  else if (strcasecmp_P(field, PSTR("MQTTtoptopic"))==0)    {
    strlcpy(settings.mqtt.sTopTopic, newValue, sizeof(settings.mqtt.sTopTopic));
    if (strlen(settings.mqtt.sTopTopic)==0)    {
      strlcpy(settings.mqtt.sTopTopic, MQTT_NAME_DEFAULT, sizeof(settings.mqtt.sTopTopic));
      for(int i = 0; settings.mqtt.sTopTopic[i]; i++) settings.mqtt.sTopTopic[i] = tolower(settings.mqtt.sTopTopic[i]);
    }
  }
  else if (strcasecmp_P(field, PSTR("MQTThaprefix"))==0)    {
    strlcpy(settings.mqtt.sHaprefix, newValue, sizeof(settings.mqtt.sHaprefix));
    if (strlen(settings.mqtt.sHaprefix)==0)    strlcpy(settings.mqtt.sHaprefix, HOME_ASSISTANT_DISCOVERY_PREFIX, sizeof(settings.mqtt.sHaprefix));
  }
  else if (strcasecmp_P(field, PSTR("MQTTharebootdetection"))==0)      settings.mqtt.bHaRebootDetect = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("MQTTdiscoveryAutoVerify"))==0)    settings.mqtt.bDiscoveryAutoVerify = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("MQTTuseLegacyOtTopics"))==0) {
    // TASK-648: this key being present marks a config that already knows the topic-naming
    // axis (fresh install / existing 2.0.0), so the 1.x.x-upgrade legacy default is NOT applied.
    g_sawLegacyTopicsKey = true;
    // ADR-106: detect transition and arm cleanup of the OTHER label-set's retained discovery topics.
    const bool oldVal = settings.mqtt.bUseLegacyOtTopics;
    const bool newVal = EVALBOOLEAN(newValue);
    settings.mqtt.bUseLegacyOtTopics = newVal;
    if (oldVal != newVal) {
      armTopicCleanupOnLegacyToggle(newVal);
      // Republish all discovery configs under the new label set (their topics/object_ids
      // carry the chosen label). This is the topic-naming axis only; device topology
      // (bLegacyMode) is unaffected, so the topology migration is not triggered here.
      markAllMQTTConfigPending();
    }
  }
  else if (strcasecmp_P(field, PSTR("MQTTuniqueid")) == 0)  {
    strlcpy(settings.mqtt.sUniqueid, newValue, sizeof(settings.mqtt.sUniqueid));
    if (strlen(settings.mqtt.sUniqueid) == 0)   strlcpy(settings.mqtt.sUniqueid, getUniqueId(), sizeof(settings.mqtt.sUniqueid));
  }
  else if (strcasecmp_P(field, PSTR("MQTTOTmessage"))==0)   settings.mqtt.bOTmessage = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("MQTTonChangePublishing"))==0) settings.mqtt.bOnChangePublishing = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("MQTTinterval"))==0) {
    int val = atoi(newValue);
    if (val < 0 || val > 65535) { DebugTf(PSTR("WARNING: MQTTinterval %d out of range 0-65535, ignored\r\n"), val); }
    else settings.mqtt.iInterval = (uint16_t)val;
  }
  else if (strcasecmp_P(field, PSTR("MQTTseparatesources"))==0) settings.mqtt.bSeparateSources = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("MQTThaforceupdate"))==0) {   // TASK-3581 (GH #708)
    const bool newVal = EVALBOOLEAN(newValue);
    if (newVal != settings.mqtt.bHaForceUpdate) {
      settings.mqtt.bHaForceUpdate = newVal;
      requeueMQTTConfigIfDone(24);   // only already-announced IDs: no config for an ID this bus never carried
      requeueMQTTConfigIfDone(27);
    }
  }
  else if (strcasecmp_P(field, PSTR("MQTTlastPublishedLegacy"))==0) settings.mqtt.bLastPublishedLegacy = EVALBOOLEAN(newValue);  // TASK-648 Task 6
  else if (strcasecmp_P(field, PSTR("MQTTthermostatDupsCleared"))==0) settings.mqtt.bThermostatDupsCleared = EVALBOOLEAN(newValue);  // TASK-1201
  else if (strcasecmp_P(field, PSTR("LegacyPort25238Enabled"))==0) {
    settings.mqtt.bLegacyPort25238Enabled = EVALBOOLEAN(newValue);
    sideEffects |= SIDE_EFFECT_OTGWSTREAM;
  }
  else if (strcasecmp_P(field, PSTR("NTPenable"))==0)      settings.ntp.bEnable = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("NTPhostname"))==0)    {
    strlcpy(settings.ntp.sHostname, newValue, sizeof(settings.ntp.sHostname));
    sideEffects |= SIDE_EFFECT_NTP; // defer NTP restart to flushSettings()
  }
  else if (strcasecmp_P(field, PSTR("NTPtimezone"))==0)    {
    strlcpy(settings.ntp.sTimezone, newValue, sizeof(settings.ntp.sTimezone));
    sideEffects |= SIDE_EFFECT_NTP; // defer NTP restart to flushSettings()
  }
  else if (strcasecmp_P(field, PSTR("NTPsendtime"))==0)    settings.ntp.bSendtime = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("LEDblink"))==0)      settings.bLEDblink = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("darktheme"))==0)     settings.bDarkTheme = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("nightlyrestart"))==0)     settings.bNightlyRestart = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("telnetenabled"))==0) {
    settings.bTelnetEnabled = EVALBOOLEAN(newValue);
    sideEffects |= SIDE_EFFECT_TELNET;   // TASK-1644: applied live, no reboot
  }
  else if (strcasecmp_P(field, PSTR("nightlyrestarthour"))==0) { int h = atoi(newValue); settings.iRestartHour = (h >= 0 && h <= 23) ? h : 4; }
  else if (strcasecmp_P(field, PSTR("boardmode"))==0)          { int m = atoi(newValue); settings.iBoardMode = (m >= 0 && m <= 4) ? (uint8_t)m : 0; storeBoardModeHint(settings.iBoardMode); }  // ADR-127/157, 4 = DIYLESS (ADR-357); TASK-3531 NVS hint

  else if (strcasecmp_P(field, PSTR("ui_onboarded"))==0)    { settings.ui.bOnboarded = EVALBOOLEAN(newValue); g_sawOnboardedKey = true; }  // TASK-997: key presence = existing install (see readSettings migration)
  else if (strcasecmp_P(field, PSTR("updatecheck"))==0)       settings.ui.bUpdateCheck = EVALBOOLEAN(newValue);       // TASK-2023
  else if (strcasecmp_P(field, PSTR("updatecheckasked"))==0)  settings.ui.bUpdateCheckAsked = EVALBOOLEAN(newValue);  // TASK-2023
  else if (strcasecmp_P(field, PSTR("updatecheckbeta"))==0)   settings.ui.bUpdateCheckBeta = EVALBOOLEAN(newValue);   // TASK-2023
  else if (strcasecmp_P(field, PSTR("ui_locationoptout")) == 0) {
    // TASK-3227; TASK-3341 (ADR-336 decision 5): "do not use a location" empties the location here, so every path (web UI, REST, MQTT,
    // a file) behaves the same. Turning it off again does not bring the old place back.
    settings.ui.bLocationOptOut = EVALBOOLEAN(newValue);
    if (settings.ui.bLocationOptOut && (settings.location.fLat != 0.0f || settings.location.fLon != 0.0f)) {
      settings.location.fLat = 0.0f;
      settings.location.fLon = 0.0f;
      locationCleared = true;
    }
  }
#if HAS_REMOTE_TELEMETRY
  else if (strcasecmp_P(field, PSTR("remotetelemetry"))==0) {
    // TASK-3135 (review M3, ADR-299 + ADR-302 decision 1): the opt-in lives in NVS and is applied only by postSettings(), after the
    // consent version check. updateSetting() is also what readSettings() calls for every settings.ini line (a USB --migrate restore, a
    // hand-edited file), so a "remotetelemetry": true there must not switch the upload on.
    DebugTln(F("remotetelemetry: not applied from settings.ini; switch it on in the web UI (consent dialog)"));
  }
#endif
  else if (strcasecmp_P(field, PSTR("sat_onboarded"))==0)     settings.ui.bSatOnboarded = EVALBOOLEAN(newValue);  // TASK-1012: no g_sawKey migration — defaults false so existing SAT users are prompted once (client gates on satenabled)

  else if (strcasecmp_P(field, PSTR("GPIOSENSORSenabled")) == 0)
  {
    settings.sensors.bEnabled = EVALBOOLEAN(newValue);
    Debugln();
    DebugTf(PSTR("Need reboot before GPIO SENSORS will search for sensors on pin GPIO%d!\r\n\n"), settings.sensors.iPin);
  }
  else if (strcasecmp_P(field, PSTR("GPIOSENSORSlegacyformat")) == 0)
  {
    settings.sensors.bLegacyFormat = EVALBOOLEAN(newValue);
    Debugln();
    DebugTf(PSTR("Updated GPIO Sensors Legacy Format to %s\r\n\n"), CBOOLEAN(settings.sensors.bLegacyFormat));
  }
  else if (strcasecmp_P(field, PSTR("GPIOSENSORSpin")) == 0)
  {
    int newPin = atoi(newValue);
    if (!settingGpioInRange(newPin)) { DebugTf(PSTR("WARNING: GPIOSENSORSpin %d is not a GPIO of the ESP32-S3 (0-21, 26-48), ignored\r\n"), newPin); }
    else {
      if (checkGPIOConflict(newPin, GPIOConflictCaller::Sensor)) {
        DebugTf(PSTR("WARNING: GPIO%d conflicts with another enabled feature!\r\n"), newPin);
      }
      settings.sensors.iPin = newPin;
      Debugln();
      DebugTf(PSTR("Need reboot before GPIO SENSORS will use new pin GPIO%d!\r\n\n"), settings.sensors.iPin);
    }
  }
  else if (strcasecmp_P(field, PSTR("GPIOSENSORSinterval")) == 0) {
    int val = atoi(newValue);
    settings.sensors.iInterval = constrain(val, 1, 3600);
    CHANGE_INTERVAL_SEC(timerpollsensor, settings.sensors.iInterval, CATCH_UP_MISSED_TICKS);
  }
  else if (strcasecmp_P(field, PSTR("S0COUNTERenabled")) == 0)
  {
    settings.s0.bEnabled = EVALBOOLEAN(newValue);
    Debugln();
    DebugTf(PSTR("Need reboot before S0 Counter starts counting on pin GPIO%d!\r\n\n"), settings.s0.iPin);
  }
  else if (strcasecmp_P(field, PSTR("S0COUNTERpin")) == 0)
  {
    int newPin = atoi(newValue);
    if (newPin == -1) { settings.s0.iPin = -1; DebugTf(PSTR("S0COUNTERpin: not set (%d)\r\n"), newPin); }   // TASK-3120
    else if (!settingGpioInRange(newPin)) { DebugTf(PSTR("WARNING: S0COUNTERpin %d is not a GPIO of the ESP32-S3 (0-21, 26-48), ignored\r\n"), newPin); }
    else {
      if (checkGPIOConflict(newPin, GPIOConflictCaller::S0)) {
        DebugTf(PSTR("WARNING: GPIO%d conflicts with another enabled feature!\r\n"), newPin);
      }
      settings.s0.iPin = newPin;
      Debugln();
      DebugTf(PSTR("Need reboot before S0 Counter will use new pin GPIO%d!\r\n\n"), settings.s0.iPin);
    }
  }
  else if (strcasecmp_P(field, PSTR("S0COUNTERdebouncetime")) == 0) { int val = atoi(newValue); settings.s0.iDebounceTime = constrain(val, 0, 1000); }
  else if (strcasecmp_P(field, PSTR("S0COUNTERpulsekw")) == 0)      { int val = atoi(newValue); settings.s0.iPulsekw = constrain(val, 1, 65535); }

  else if (strcasecmp_P(field, PSTR("S0COUNTERinterval")) == 0) {
    int val = atoi(newValue);
    settings.s0.iInterval = constrain(val, 1, 3600);
    CHANGE_INTERVAL_SEC(timers0counter, settings.s0.iInterval, CATCH_UP_MISSED_TICKS);
  }
  else if (strcasecmp_P(field, PSTR("OTGWcommandenable"))==0)    settings.picBoot.bEnable = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("PICtempsensor"))==0)        settings.picBoot.bTempSensor = EVALBOOLEAN(newValue);  // TASK-1940
  else if (strcasecmp_P(field, PSTR("OTGWcommands"))==0)         strlcpy(settings.picBoot.sCommands, newValue, sizeof(settings.picBoot.sCommands));
  else if (strcasecmp_P(field, PSTR("GPIOOUTPUTSenabled")) == 0)
  {
    if (EVALBOOLEAN(newValue) && !boardHasOutputPin()) {   // TASK-3120: no pad for the output on this board
      settings.outputs.bEnabled = false;
      DebugTln(F("GPIO OUTPUTS: this board has no output pin, not enabled"));
    } else {
      settings.outputs.bEnabled = EVALBOOLEAN(newValue);
      Debugln();
      DebugTf(PSTR("Need reboot before GPIO OUTPUTS will be enabled on pin GPIO%d!\r\n\n"), settings.outputs.iPin);
    }
  }
  else if (strcasecmp_P(field, PSTR("GPIOOUTPUTSpin")) == 0)
  {
    int newPin = atoi(newValue);
    if (!settingGpioInRange(newPin)) { DebugTf(PSTR("WARNING: GPIOOUTPUTSpin %d is not a GPIO of the ESP32-S3 (0-21, 26-48), ignored\r\n"), newPin); }
    else {
      if (checkGPIOConflict(newPin, GPIOConflictCaller::Output)) {
        DebugTf(PSTR("WARNING: GPIO%d conflicts with another enabled feature!\r\n"), newPin);
      }
      settings.outputs.iPin = newPin;
      Debugln();
      DebugTf(PSTR("Need reboot before GPIO OUTPUTS will use new pin GPIO%d!\r\n\n"), settings.outputs.iPin);
    }
  }
  else if (strcasecmp_P(field, PSTR("GPIOOUTPUTStriggerBit")) == 0)
  {
    int val = atoi(newValue);
    settings.outputs.iTriggerBit = constrain(val, 0, 15);
    Debugln();
    DebugTf(PSTR("Need reboot before GPIO OUTPUTS will use new trigger bit %d!\r\n\n"), settings.outputs.iTriggerBit);
  }
  else if (strcasecmp_P(field, PSTR("webhookenable")) == 0 ||
      strcasecmp_P(field, PSTR("WebhookEnabled")) == 0) {
    settings.webhook.bEnabled = EVALBOOLEAN(newValue);
  }
  else if (strcasecmp_P(field, PSTR("WebhookURLon")) == 0 ||
      strcasecmp_P(field, PSTR("webhookurlon")) == 0) {
    strlcpy(settings.webhook.sURLon, newValue, sizeof(settings.webhook.sURLon));
    if (strlen(newValue) >= sizeof(settings.webhook.sURLon)) {
      DebugTf(PSTR("Warning: webhook URL truncated [%s]\r\n"), field);
    }
  }
  else if (strcasecmp_P(field, PSTR("WebhookURLoff")) == 0 ||
      strcasecmp_P(field, PSTR("webhookurloff")) == 0) {
    strlcpy(settings.webhook.sURLoff, newValue, sizeof(settings.webhook.sURLoff));
    if (strlen(newValue) >= sizeof(settings.webhook.sURLoff)) {
      DebugTf(PSTR("Warning: webhook URL truncated [%s]\r\n"), field);
    }
  }
  else if (strcasecmp_P(field, PSTR("WebhookTriggerBit")) == 0 ||
      strcasecmp_P(field, PSTR("webhooktriggerbit")) == 0) settings.webhook.iTriggerBit = constrain(atoi(newValue), 0, 15);
  else if (strcasecmp_P(field, PSTR("WebhookPayload")) == 0 ||
      strcasecmp_P(field, PSTR("webhookpayload")) == 0)    strlcpy(settings.webhook.sPayload, newValue, sizeof(settings.webhook.sPayload));
  else if (strcasecmp_P(field, PSTR("WebhookContentType")) == 0 ||
      strcasecmp_P(field, PSTR("webhookcontenttype")) == 0) strlcpy(settings.webhook.sContentType, newValue, sizeof(settings.webhook.sContentType));
  // --- SAT settings ---
  else if (strcasecmp_P(field, PSTR("SATenabled")) == 0) {
    bool wasEnabled = settings.sat.bEnabled;
    // TASK-3900: before bEnabled, because the control loop runs on another task and may send at once
    if (!wasEnabled && EVALBOOLEAN(newValue) && state.bSetupComplete) satPushHoldAtSwitchOn();
    if (!wasEnabled && state.bSetupComplete && EVALBOOLEAN(newValue)) satConfirmStartPeriod();   // ADR-439: before bEnabled too
    settings.sat.bEnabled = EVALBOOLEAN(newValue);
    if (!wasEnabled && settings.sat.bEnabled && !g_loadingSettingsFile) settings.sat.iStopReason = 0;   // ADR-439: a switch-on ends the stop
    if (wasEnabled != settings.sat.bEnabled) satClimateBridgeForce();   // TASK-1979 / ADR-248: the HA card's target and temperature topics change meaning
    // TASK-1345: a user switch-off also ends and blocks an MQTT-loss takeover, even when the setting was already off
    if (!settings.sat.bEnabled && state.bSetupComplete) state.sat.bFallbackSuppressed = true;
    // Only disable on actual enabled→disabled transition, and not during boot
    if (wasEnabled && !settings.sat.bEnabled && state.bSetupComplete) {
      satDisable();
    }
    // Re-enabling from any path resumes a tripped SAT (TASK-1159). Not during the
    // boot-time file parse: a trip does not survive a reboot anyway.
    if (!wasEnabled && settings.sat.bEnabled && state.bSetupComplete) {
      satClearSafetyTrip();
    }
    // HVAC off -> heat: thermo-nova resets the control state on a mode call (climate.py:570-583). Another client
    // or a retained MQTT message can repeat SATenabled=1, so only the real off -> on transition resets.
    if (!wasEnabled && settings.sat.bEnabled && state.bSetupComplete) {
      satResetControlState();
    }
    // TASK-3340 AC4 (entries 648, 652, 653, 660, 663): a real SAT enable switches follow-thermostat on once, by itself, when a thermostat
    // is present and SATenabledonce is not set yet; the flag is set at every such enable, except before the first thermostat line
    // since boot (tThermostatLastSeen is 0): that enable decides nothing. Nothing here switches follow off. Plain assignment: the
    // settings fingerprint at the end of updateSetting() persists both fields. The switch-on arms the adoption below like any
    // other switch-on, so the next thermostat setpoint is taken over at once (entry 660).
    const bool followWas = settings.sat.bFollowThermostat;
    const bool onceWas = settings.sat.bEnabledOnce;
    const bool autoFollow = satEnabledOnceDecide(wasEnabled, settings.sat.bEnabled, state.bSetupComplete, g_loadingSettingsFile,
                                                 state.otBus.tThermostatLastSeen != 0, state.otBus.bThermostatState,
                                                 settings.sat.bEnabledOnce) && !followWas;
    if (autoFollow) { settings.sat.bFollowThermostat = true; state.sat.bFollowAutoNarrPending = true; }
    if (!settings.sat.bEnabled) state.sat.bFollowAutoNarrPending = false;   // a disable ends a narration the loop task has not drained yet
    if (autoFollow || settings.sat.bEnabledOnce != onceWas)
      DebugTf(PSTR("SAT enabled-once: thermostat %d, flag %d -> %d, follow %d -> %d\r\n"), (int)state.otBus.bThermostatState,
              (int)onceWas, (int)settings.sat.bEnabledOnce, (int)followWas, (int)settings.sat.bFollowThermostat);
    else if (!wasEnabled && settings.sat.bEnabled && state.bSetupComplete && !g_loadingSettingsFile && state.otBus.tThermostatLastSeen == 0)
      DebugTf(PSTR("SAT enabled-once: no thermostat line since boot, flag stays %d, the next enable decides\r\n"), (int)settings.sat.bEnabledOnce);
    // TASK-3340 (entries 611, 614): switching SAT on with follow-thermostat already on adopts the thermostat setpoint
    state.sat.bFollowAdoptPending = satFollowAdoptPendingNext(state.sat.bFollowAdoptPending, wasEnabled, settings.sat.bEnabled,
                                      settings.sat.bFollowThermostat, settings.sat.bFollowThermostat, state.bSetupComplete);
  }
  else if (strcasecmp_P(field, PSTR("SATsystem")) == 0)          settings.sat.iHeatingSystem = constrain(atoi(newValue), 0, 2);  // 0=auto,1=radiators,2=underfloor
  else if (strcasecmp_P(field, PSTR("SATsource")) == 0)          settings.sat.iHeatingSource = constrain(atoi(newValue), 0, 3);  // 0=auto,1=gas_boiler,2=heat_pump,3=hybrid (TASK-891.8)
  else if (strcasecmp_P(field, PSTR("SAThpcycle")) == 0)         settings.sat.iHpCycleSeconds = (atoi(newValue) >= 7200) ? 10800 : ((atoi(newValue) >= 3000) ? 3600 : ((atoi(newValue) >= 2100) ? 2400 : 1800));  // heat-pump PWM cycle length: 1800=2/hr, 2400=1.5/hr (entries 40/50), 3600=1/hr (entry 228, TASK-1557), 10800=3 h for the experimental on/off heat-pump type (entry 195, TASK-1542); other values snap to the nearest one
  else if (strcasecmp_P(field, PSTR("SATtargettemp")) == 0) {
    // TASK-1487: a target that really changes clears an active preset or window switch
    // (thermo-nova climate.py:567). An unchanged value, e.g. a settings POST that carries the
    // shown target, keeps them.
    // TASK-2013: a reload of settings.ini while a preset or window switch holds the target (telnet 'q') carries the
    // user's own target, which the preset state already keeps; it changes nothing. At boot no preset is held yet:
    // satLoadPresetState() restores it after readSettings(), like thermo-nova after a restart (climate.py:176-194).
    const bool heldByPreset = (state.sat.eActivePreset != SAT_PRESET_NONE) || (state.sat.fPreWindowTarget > 0.0f);
    if (!(g_loadingSettingsFile && heldByPreset)) {
      const float before = settings.sat.fTargetTemp;
      settings.sat.fTargetTemp = clampSettingFloat(newValue, settings.sat.fTargetTemp, 5.0f, 30.0f);
      if (fabsf(settings.sat.fTargetTemp - before) >= SAT_TARGET_CHANGE_MIN_C) {
        satPresetClearForUserTarget();
        satResetControlState();   // thermo-nova: a target that really changes resets the control state (climate.py:643-660)
      }
    }
  }
  else if (strcasecmp_P(field, PSTR("SATcoefficient")) == 0) {
    const float coeffBefore = settings.sat.fHeatingCurveCoeff;
    settings.sat.fHeatingCurveCoeff = clampSettingFloat(newValue, settings.sat.fHeatingCurveCoeff, 0.1f, 5.0f);
    // TASK-1525 (ADR-205 decision 7): a coefficient change that is not the tuner's own empties the self-tune window
    if (settings.sat.fHeatingCurveCoeff != coeffBefore) satCurveTuneNoteManualChange();
  }
  else if (strcasecmp_P(field, PSTR("SATcurvereset202")) == 0) g_sawSatCurveResetKey = true;   // TASK-3984: key presence = the one-time reset is done
  else if (strcasecmp_P(field, PSTR("SATinterval")) == 0) {
    settings.sat.iControlInterval = constrain(atoi(newValue), 10, 300);
    CHANGE_INTERVAL_SEC(timerSATControl, settings.sat.iControlInterval);
  }
  else if (strcasecmp_P(field, PSTR("SATexternaltemp")) == 0)    settings.sat.bUseExternalTemp = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATpresetcomfort")) == 0)   settings.sat.fPresetComfort = clampSettingFloat(newValue, settings.sat.fPresetComfort, 15.0f, 28.0f);
  else if (strcasecmp_P(field, PSTR("SATpreseteco")) == 0)       settings.sat.fPresetEco = clampSettingFloat(newValue, settings.sat.fPresetEco, 10.0f, 22.0f);
  else if (strcasecmp_P(field, PSTR("SATpresetaway")) == 0)      settings.sat.fPresetAway = clampSettingFloat(newValue, settings.sat.fPresetAway, 5.0f, 18.0f);
  else if (strcasecmp_P(field, PSTR("SATpresetsleep")) == 0)     settings.sat.fPresetSleep = clampSettingFloat(newValue, settings.sat.fPresetSleep, 5.0f, 25.0f);
  else if (strcasecmp_P(field, PSTR("SATpresetactivity")) == 0)  settings.sat.fPresetActivity = clampSettingFloat(newValue, settings.sat.fPresetActivity, 5.0f, 20.0f);
  else if (strcasecmp_P(field, PSTR("SATpresethome")) == 0)      settings.sat.fPresetHome = clampSettingFloat(newValue, settings.sat.fPresetHome, 10.0f, 25.0f);
  else if (strcasecmp_P(field, PSTR("SATmaxmodulation")) == 0)   settings.sat.iMaxRelModulation = constrain(atoi(newValue), 0, 100);
  else if (strcasecmp_P(field, PSTR("SATpresatmaxtset")) == 0)   settings.sat.iPreSatMaxTSet = constrain(atoi(newValue), 0, 100);   // TASK-1541
  else if (strcasecmp_P(field, PSTR("SATpresatdhwset")) == 0)    settings.sat.iPreSatDhwSet = constrain(atoi(newValue), 0, 100);
  else if (strcasecmp_P(field, PSTR("SATpwmswitchmargin")) == 0) settings.sat.fPwmSwitchMargin = clampSettingFloat(newValue, settings.sat.fPwmSwitchMargin, 0.5f, 5.0f);   // TASK-1888
  else if (strcasecmp_P(field, PSTR("SATpwmmargin3")) == 0)      g_sawSatPwmMarginMarkerKey = true;   // TASK-3151.3: key presence = migration done; a stale SATpwmmargin2 line matches nothing and is ignored
  else if (strcasecmp_P(field, PSTR("SATmodsupdelay")) == 0)    settings.sat.fModSupDelay = clampSettingFloat(newValue, settings.sat.fModSupDelay, 0.0f, 120.0f);
  else if (strcasecmp_P(field, PSTR("SATmodsupoffset")) == 0)   settings.sat.fModSupOffset = clampSettingFloat(newValue, settings.sat.fModSupOffset, 0.0f, 5.0f);
  else if (strcasecmp_P(field, PSTR("SATdhwsetpoint")) == 0)    settings.sat.fDhwSetpoint = clampSettingFloat(newValue, settings.sat.fDhwSetpoint, 0.0f, (float)SAT_DHW_SETPOINT_MAX);
  else if (strcasecmp_P(field, PSTR("SATmaxsetpoint")) == 0)    settings.sat.fMaxTSetUser = parseMaxTSetUser(newValue, settings.sat.fMaxTSetUser);
  else if (strcasecmp_P(field, PSTR("SATminstartsetpoint")) == 0) settings.sat.fMinStartSetpoint = clampSettingFloat(newValue, settings.sat.fMinStartSetpoint, 10.0f, (float)SAT_MINSTART_MAX);   // TASK-3269: 10.0f is SAT_MINSTART_MIN (tests/test_sat_min_start_setpoint_3269.py keeps them equal)
  else if (strcasecmp_P(field, PSTR("SATdhwenabled")) == 0)     settings.sat.bDhwEnabled = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATdhwenable")) == 0) {
    // TASK-516: master DHW enable. Persist always; only emit HW= when boiler
    // reports MsgID 3 HB3=1 (storage tank). HB3 sits in bit 11 of the uint16
    // SlaveConfigMemberIDcode (= bit 3 of the high byte). On combi boilers
    // (HB3=0) we silently keep the setting in NVRAM but never push HW=.
    bool newVal = EVALBOOLEAN(newValue);
    bool changed = (settings.sat.bDhwEnable != newVal);
    settings.sat.bDhwEnable = newVal;
    if (changed && (OTcurrentSystemState.SlaveConfigMemberIDcode & 0x0800)) {
      const char *cmd = newVal ? "HW=1" : "HW=0";
      addCommandToQueue(cmd, strlen(cmd), true);
      DebugTf(PSTR("TASK-516: dhw_enable -> %s, queued %s\r\n"), CBOOLEAN(newVal), cmd);
    }
  }
  else if (strcasecmp_P(field, PSTR("SATpushsetpoint")) == 0)   settings.sat.bPushSetpoint = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATcurveselftune")) == 0)  settings.sat.bCurveSelfTune = EVALBOOLEAN(newValue);   // TASK-1525: the tuner clock sees the change and starts or stops with an empty window
  else if (strcasecmp_P(field, PSTR("SATfollowthermostat")) == 0) {
    const bool wasFollow = settings.sat.bFollowThermostat;
    settings.sat.bFollowThermostat = EVALBOOLEAN(newValue); g_sawSatFollowKey = true;
    // TASK-3340 (entry 611): switching follow-thermostat on while SAT is on adopts the thermostat setpoint at once
    state.sat.bFollowAdoptPending = satFollowAdoptPendingNext(state.sat.bFollowAdoptPending, settings.sat.bEnabled, settings.sat.bEnabled,
                                      wasFollow, settings.sat.bFollowThermostat, state.bSetupComplete);
  }  // TASK-1259: key presence = stored value (see readSettings default)
  else if (strcasecmp_P(field, PSTR("SATenabledonce")) == 0)  settings.sat.bEnabledOnce = EVALBOOLEAN(newValue);   // TASK-3340 AC4: internal marker, only settings.ini sets it
  else if (strcasecmp_P(field, PSTR("SATfireplace")) == 0)     settings.sat.bFireplaceMode = EVALBOOLEAN(newValue);  // TASK-1374
  else if (strcasecmp_P(field, PSTR("SATmqttfallback")) == 0)  settings.sat.bMqttFallback = EVALBOOLEAN(newValue);  // TASK-1345
  else if (strcasecmp_P(field, PSTR("SATconfirmtimeout")) == 0) {   // ADR-439
    const uint8_t before = settings.sat.iConfirmTimeoutMin;
    if (before == 0 && state.bSetupComplete) satConfirmStartPeriod();   // first: the loop task may decide at once
    settings.sat.iConfirmTimeoutMin = satConfirmClampMinutes(atol(newValue));
    if (settings.sat.iConfirmTimeoutMin == 0) settings.sat.iStopReason = 0;   // else the block of SATmqttfallback comes back with the next timeout
  }
  else if (strcasecmp_P(field, PSTR("SATstopreason")) == 0) settings.sat.iStopReason = constrain(atoi(newValue), 0, 1);   // ADR-439: internal, only settings.ini and SAT itself set it
  else if (strcasecmp_P(field, PSTR("SATflameoffset")) == 0)    settings.sat.fFlameOffOffset = clampSettingFloat(newValue, settings.sat.fFlameOffOffset, 0.0f, 30.0f);
  else if (strcasecmp_P(field, PSTR("SATwindowdetect")) == 0)  settings.sat.bWindowDetection = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATwindowminsec")) == 0)  settings.sat.iWindowMinOpenSec = constrain(atoi(newValue), 10, 600);
  else if (strcasecmp_P(field, PSTR("SATtempstep")) == 0)     settings.sat.fTargetTempStep = clampSettingFloat(newValue, settings.sat.fTargetTempStep, 0.1f, 1.0f);
  else if (strcasecmp_P(field, PSTR("SATovershootprotection")) == 0) settings.sat.bOvershootProtection = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATflowoffset")) == 0)   settings.sat.fFlowOffset = clampSettingFloat(newValue, settings.sat.fFlowOffset, 0.5f, 10.0f);
  else if (strcasecmp_P(field, PSTR("SATminpressure")) == 0)  settings.sat.fMinPressure = clampSettingFloat(newValue, settings.sat.fMinPressure, 0.0f, 3.0f);
  else if (strcasecmp_P(field, PSTR("SATmaxpressure")) == 0)  settings.sat.fMaxPressure = clampSettingFloat(newValue, settings.sat.fMaxPressure, 1.0f, 4.0f);
  else if (strcasecmp_P(field, PSTR("SATmaxpressdrop")) == 0) settings.sat.fMaxPressureDrop = clampSettingFloat(newValue, settings.sat.fMaxPressureDrop, 0.05f, 2.0f);
  else if (strcasecmp_P(field, PSTR("SATmanufacturer")) == 0) settings.sat.iManufacturer = constrain(atoi(newValue), 0, SAT_MFR_COUNT - 1);
  else if (strcasecmp_P(field, PSTR("SATweatherenable")) == 0) settings.sat.bWeatherEnable = EVALBOOLEAN(newValue);
  // TASK-3341 (ADR-336): the new keys set the location and mark themselves; the old names are aliases (REST, MQTT, an old file). In a
  // file the new key wins by this flag, not by line order; a write at run time through the old name is never blocked.
  else if (strcasecmp_P(field, PSTR("locationlat")) == 0) {
    if (!locationPlaceBlocked(field)) settings.location.fLat = clampSettingFloat(newValue, settings.location.fLat, -90.0f, 90.0f);
    g_sawLocationLat = true;
  }
  else if (strcasecmp_P(field, PSTR("locationlon")) == 0) {
    if (!locationPlaceBlocked(field)) settings.location.fLon = clampSettingFloat(newValue, settings.location.fLon, -180.0f, 180.0f);
    g_sawLocationLon = true;
  }
  else if (strcasecmp_P(field, PSTR("SATweatherlat")) == 0) {
    if (!(g_loadingSettingsFile && g_sawLocationLat) && !locationPlaceBlocked(field)) settings.location.fLat = clampSettingFloat(newValue, settings.location.fLat, -90.0f, 90.0f);
  }
  else if (strcasecmp_P(field, PSTR("SATweatherlon")) == 0) {
    if (!(g_loadingSettingsFile && g_sawLocationLon) && !locationPlaceBlocked(field)) settings.location.fLon = clampSettingFloat(newValue, settings.location.fLon, -180.0f, 180.0f);
  }
  else if (strcasecmp_P(field, PSTR("SATweatherinterval")) == 0) {
    // Hard floor at 900 s (15 min) to stay well inside the Open-Meteo
    // free-tier rate limit.
    settings.sat.iWeatherInterval = constrain(atoi(newValue), 900, 3600);
    CHANGE_INTERVAL_SEC(timerWeatherPoll, settings.sat.iWeatherInterval);
  }
  else if (strcasecmp_P(field, PSTR("SATboilercapacity")) == 0) settings.sat.fBoilerCapacity = clampSettingFloat(newValue, settings.sat.fBoilerCapacity, 1.0f, 100.0f);
  else if (strcasecmp_P(field, PSTR("SATdhwcapacity")) == 0) settings.sat.fDhwCapacity = clampSettingFloat(newValue, settings.sat.fDhwCapacity, 0.0f, 100.0f);
  else if (strcasecmp_P(field, PSTR("SATboilerminpower")) == 0) settings.sat.fBoilerMinPower = clampSettingFloat(newValue, settings.sat.fBoilerMinPower, 0.0f, 100.0f);   // TASK-3730, 0 = unknown
  else if (strcasecmp_P(field, PSTR("SATboilerratedkw")) == 0)   settings.sat.fBoilerRatedKW = clampSettingFloat(newValue, settings.sat.fBoilerRatedKW, 0.0f, 200.0f);
  else if (strcasecmp_P(field, PSTR("SATboilerefficiency")) == 0) settings.sat.fBoilerEfficiency = clampSettingFloat(newValue, settings.sat.fBoilerEfficiency, 0.5f, 1.0f);
  else if (strcasecmp_P(field, PSTR("SATminconsumption")) == 0)   settings.sat.fMinConsumption = clampSettingFloat(newValue, settings.sat.fMinConsumption, 0.0f, 8.0f);
  else if (strcasecmp_P(field, PSTR("SATmaxconsumption")) == 0)   settings.sat.fMaxConsumption = clampSettingFloat(newValue, settings.sat.fMaxConsumption, 0.0f, 8.0f);
  else if (strcasecmp_P(field, PSTR("SATpresetsync")) == 0) settings.sat.bPresetSync = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATpresetsynctopic")) == 0) strlcpy(settings.sat.sPresetSyncTopic, newValue, sizeof(settings.sat.sPresetSyncTopic));
  else if (strcasecmp_P(field, PSTR("SATsimulation")) == 0) {
    bool wantSim = EVALBOOLEAN(newValue);
    // TASK-795 §4.2: availability gate. Simulation is a boiler-absent bench
    // mode. Refuse to enable it while a real boiler is on the bus, regardless
    // of the request source (MQTT, settings restore, REST — REST also returns
    // HTTP 409 earlier for a clearer client error). This is the single
    // chokepoint that every writer funnels through.
    if (wantSim && satBoilerHardwarePresent()) {
      DebugTln(F("SAT-SIM: enable rejected — boiler hardware present"));
      satPostWsEvent_P('!', PSTR("SAT-SIM: enable rejected, boiler present"));   // TASK-1337: async_tcp posts, the loop task sends
      settings.sat.bSimulation = false;
    } else {
      settings.sat.bSimulation = wantSim;
      if (settings.sat.bSimulation) {
        state.sat.iSimLastUpdateMs = 0;  // reset on enable
        state.sat.bSimWarmupDone = false;
      }
    }
  }
  else if (strcasecmp_P(field, PSTR("SATsimheatrate")) == 0) settings.sat.fSimHeatRate = clampSettingFloat(newValue, settings.sat.fSimHeatRate, 0.01f, 5.0f);
  else if (strcasecmp_P(field, PSTR("SATsimcoolrate")) == 0) settings.sat.fSimCoolRate = clampSettingFloat(newValue, settings.sat.fSimCoolRate, 0.01f, 5.0f);
  else if (strcasecmp_P(field, PSTR("SATthermalcoeff")) == 0) settings.sat.fThermalCoeff = clampSettingFloat(newValue, settings.sat.fThermalCoeff, 0.005f, 0.3f);
  else if (strcasecmp_P(field, PSTR("SATsolargain")) == 0) settings.sat.bSolarGainEnable = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATsolarminrise")) == 0) settings.sat.fSolarMinRiseRate = clampSettingFloat(newValue, settings.sat.fSolarMinRiseRate, 0.1f, 5.0f);
  else if (strcasecmp_P(field, PSTR("SATsolaroffset")) == 0) settings.sat.fSolarSetpointOffset = clampSettingFloat(newValue, settings.sat.fSolarSetpointOffset, 0.5f, 10.0f);
  else if (strcasecmp_P(field, PSTR("SATsolarminelev")) == 0) settings.sat.fSolarMinElevation = clampSettingFloat(newValue, settings.sat.fSolarMinElevation, -10.0f, 45.0f);
  else if (strcasecmp_P(field, PSTR("SATsummersimmer")) == 0) settings.sat.bSummerSimmer = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATsummerthreshold")) == 0) settings.sat.fSummerThreshold = clampSettingFloat(newValue, settings.sat.fSummerThreshold, 5.0f, 35.0f);
  else if (strcasecmp_P(field, PSTR("SATsummerminhours")) == 0) settings.sat.iSummerMinHours = constrain(atoi(newValue), 1, 48);
  else if (strcasecmp_P(field, PSTR("SATmultiarea")) == 0) settings.sat.bMultiArea = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATmultiareacount")) == 0) settings.sat.iMultiAreaCount = constrain(atoi(newValue), 0, 4);
  else if (strcasecmp_P(field, PSTR("SATareaweight0")) == 0) settings.sat.fAreaWeight[0] = clampSettingFloat(newValue, settings.sat.fAreaWeight[0], 0.0f, 10.0f);
  else if (strcasecmp_P(field, PSTR("SATareaweight1")) == 0) settings.sat.fAreaWeight[1] = clampSettingFloat(newValue, settings.sat.fAreaWeight[1], 0.0f, 10.0f);
  else if (strcasecmp_P(field, PSTR("SATareaweight2")) == 0) settings.sat.fAreaWeight[2] = clampSettingFloat(newValue, settings.sat.fAreaWeight[2], 0.0f, 10.0f);
  else if (strcasecmp_P(field, PSTR("SATareaweight3")) == 0) settings.sat.fAreaWeight[3] = clampSettingFloat(newValue, settings.sat.fAreaWeight[3], 0.0f, 10.0f);
  // SAT Python parity settings (Task #82)
  else if (strcasecmp_P(field, PSTR("SATsensormaxage")) == 0) {
    settings.sat.iSensorMaxAgeS = constrain((uint32_t)atol(newValue), (uint32_t)60, (uint32_t)86400);
    // TASK-3771: in a file from before SATpvsurplusmaxage this value was also the limit of the PV surplus; that key wins in any order
    if (g_loadingSettingsFile && !g_sawSatPvAgeKey) settings.sat.iPvSurplusMaxAgeS = settings.sat.iSensorMaxAgeS;
  }
  else if (strcasecmp_P(field, PSTR("SATpvsurplusmaxage")) == 0) {
    settings.sat.iPvSurplusMaxAgeS = constrain((uint32_t)atol(newValue), (uint32_t)60, (uint32_t)86400);
    if (g_loadingSettingsFile) g_sawSatPvAgeKey = true;
  }
  else if (strcasecmp_P(field, PSTR("SATerrormon")) == 0)      settings.sat.bErrorMonitoring = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATafterstop")) == 0)     settings.sat.iAfterStop = constrain(atoi(newValue), 0, 1);   // TASK-3738
  else if (strcasecmp_P(field, PSTR("SATheatingmode")) == 0)   settings.sat.iHeatingMode = constrain(atoi(newValue), 0, 1);
  else if (strcasecmp_P(field, PSTR("SATcyclesperhour")) == 0) settings.sat.iCyclesPerHour = (atoi(newValue) >= 4) ? 4 : 3;  // gas boilers and hybrids: 3 or 4 PWM cycles per hour only (entries 30/52); 2 and lower snap to 3, 5 and higher to 4
  else if (strcasecmp_P(field, PSTR("SATvalveoffset")) == 0)   settings.sat.fValveOffset = clampSettingFloat(newValue, settings.sat.fValveOffset, -1.0f, 1.0f);
  else if (strcasecmp_P(field, PSTR("SATsolarfreezeint")) == 0) settings.sat.bSolarFreezeIntegral = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATflushtreshold")) == 0)  settings.sat.iSatFlushThresholdH = (uint16_t)constrain(atoi(newValue), 1, 720);
  // Multi-zone PID (Task #233)
  else if (strcasecmp_P(field, PSTR("SATzonecount")) == 0) {   // TASK-3102: 0 = no extra rooms (entry 459); key presence = the migration above is done
    g_sawSatZoneCountKey = true;
    settings.sat.iZoneCount = (uint8_t)constrain(atoi(newValue), 0, 4);
  }
  else if (strcasecmp_P(field, PSTR("SATzonetimeout")) == 0)  settings.sat.iZoneTimeoutS = (uint16_t)constrain(atoi(newValue), 30, 3600);
  // TASK-587: DS18B20 sensor-to-SAT-area mapping
  else if (strcasecmp_P(field, PSTR("SATsensorarea0")) == 0) strlcpy(settings.sat.sSensorArea[0], newValue, sizeof(settings.sat.sSensorArea[0]));
  else if (strcasecmp_P(field, PSTR("SATsensorarea1")) == 0) strlcpy(settings.sat.sSensorArea[1], newValue, sizeof(settings.sat.sSensorArea[1]));
  else if (strcasecmp_P(field, PSTR("SATsensorarea2")) == 0) strlcpy(settings.sat.sSensorArea[2], newValue, sizeof(settings.sat.sSensorArea[2]));
  else if (strcasecmp_P(field, PSTR("SATsensorarea3")) == 0) strlcpy(settings.sat.sSensorArea[3], newValue, sizeof(settings.sat.sSensorArea[3]));
  // PV-surplus setpoint boost (TASK-640)
  else if (strcasecmp_P(field, PSTR("SATpvboostenabled")) == 0) {
    settings.sat.bPvBoostEnabled = (strcasecmp_P(newValue, PSTR("true")) == 0 || atoi(newValue) != 0);
    if (!settings.sat.bPvBoostEnabled) {
      state.sat.bPvBoostActive = false;
      state.sat.fPvBoostAppliedC = 0.0f;
      state.sat.iPvBoostStartedMs = 0;
    }
  }
  else if (strcasecmp_P(field, PSTR("SATpvboostthresholdw")) == 0)     settings.sat.iPvBoostThresholdW = (uint16_t)constrain(atoi(newValue), 100, 10000);
  else if (strcasecmp_P(field, PSTR("SATpvboostholds")) == 0)          settings.sat.iPvBoostHoldS = (uint16_t)constrain(atoi(newValue), 30, 600);
  else if (strcasecmp_P(field, PSTR("SATpvboostdeltac")) == 0)         settings.sat.fPvBoostDeltaC = clampSettingFloat(newValue, settings.sat.fPvBoostDeltaC, 0.5f, 5.0f);
  else if (strcasecmp_P(field, PSTR("SATpvboostmaxindoorc")) == 0)     settings.sat.fPvBoostMaxIndoorC = clampSettingFloat(newValue, settings.sat.fPvBoostMaxIndoorC, 18.0f, 28.0f);
  else if (strcasecmp_P(field, PSTR("SATpvboostmaxdurationmin")) == 0) settings.sat.iPvBoostMaxDurationMin = (uint16_t)constrain(atoi(newValue), 30, 1440);
  // --- BLE temperature sensor settings (Task #20) ---
  // ESP-abstraction Tier 2 (TASK-742): parsed unconditionally so a settings.json
  // written on either platform round-trips; harmless no-op fields on ESP8266.
  else if (strcasecmp_P(field, PSTR("SATbleenable")) == 0)  { g_sawBleEnableKey = true; const bool want = EVALBOOLEAN(newValue); settings.sat.bBleEnable = bleEnableAllowed(psramFound(), want); if (want && !settings.sat.bBleEnable) g_bleRefusedNoPsram = true; }  // TASK-1693 sentinel, TASK-2025 refusal
  else if (strcasecmp_P(field, PSTR("SATbleriskack")) == 0) settings.sat.bBleRiskAck = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATblefailover")) == 0) settings.sat.bBleFailover = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("SATblepinonly")) == 0)  g_sawSatBlePinOnlyMarkerKey = true;   // TASK-3011: key presence = migration done
  else if (strcasecmp_P(field, PSTR("SATblepinnotice")) == 0) settings.sat.bBlePinNotice = EVALBOOLEAN(newValue);   // TASK-3011: internal
  else if (strcasecmp_P(field, PSTR("SATroomsource")) == 0)  settings.sat.iRoomSource = satRoomSourceParse(newValue, settings.sat.iRoomSource);   // TASK-3011
  else if (strcasecmp_P(field, PSTR("SATblemac")) == 0) {    strlcpy(settings.sat.sBleMAC, newValue, sizeof(settings.sat.sBleMAC));
    if (!g_loadingSettingsFile) settings.sat.bBlePinNotice = false;   // TASK-3011: a user write (same or other MAC, or clear) confirms the pin
  }
  else if (strcasecmp_P(field, PSTR("SATbleinterval")) == 0) settings.sat.iBleInterval = constrain(atoi(newValue), 10, 300);
  // TASK-895: name-prefix filter + ingestion toggle. Exact-match keys placed
  // before the SATblemacN/SATblelabelN prefix branches below; "SATblename..."
  // shares no 9/11-char prefix with "SATblemac"/"SATblelabel" so no collision.
  else if (strcasecmp_P(field, PSTR("SATblenameprefix")) == 0)      strlcpy(settings.sat.sBleNamePrefix, newValue, sizeof(settings.sat.sBleNamePrefix));
  else if (strcasecmp_P(field, PSTR("SATblenamefilteringest")) == 0) settings.sat.bBleNameFilterIngest = EVALBOOLEAN(newValue);
  // TASK-508: roster slot keys — SATblemacN / SATblelabelN with N=0..7.
  // Prefix-match + digit suffix to avoid 17 individual else-if branches.
  // The exact-match SATblemac above takes precedence (legacy selected MAC).
  else if (strncasecmp_P(field, PSTR("SATblemac"), 9) == 0 && isdigit((unsigned char)field[9])) {
    int idx = atoi(field + 9);
    if (idx >= 0 && idx < SAT_BLE_MAX_ROSTER) {
      if (satBleMacValid(newValue)) {   // empty clears the slot
        strlcpy(settings.sat.sBleMac[idx], newValue, sizeof(settings.sat.sBleMac[idx]));
        // Canonicalise to uppercase so onResult comparisons via strcasecmp
        // match the BLE-stack-emitted form.
        for (int p = 0; settings.sat.sBleMac[idx][p]; p++) {
          settings.sat.sBleMac[idx][p] = toupper((unsigned char)settings.sat.sBleMac[idx][p]);
        }
      }
    }
  }
  else if (strncasecmp_P(field, PSTR("SATblelabel"), 11) == 0 && isdigit((unsigned char)field[11])) {
    int idx = atoi(field + 11);
    if (idx >= 0 && idx < SAT_BLE_MAX_ROSTER) {
      strlcpy(settings.sat.sBleLabel[idx], newValue, sizeof(settings.sat.sBleLabel[idx]));
    }
  }
  // TASK-930 Phase 2: per-slot MiBeacon bindkey. Accept empty (clear) or EXACTLY
  // 32 hex chars; store lowercase. Malformed input is ignored (slot unchanged).
  // No 9/11-char prefix collision with SATblemac/SATblelabel (differ at index 6).
  else if (strncasecmp_P(field, PSTR("SATblebindkey"), 13) == 0 && isdigit((unsigned char)field[13])) {
    int idx = atoi(field + 13);
    if (idx >= 0 && idx < SAT_BLE_MAX_ROSTER) {
      size_t n = strlen(newValue);
      bool ok = (n == 0);
      if (n == 32) {
        ok = true;
        for (size_t p = 0; p < 32; p++) { if (!isxdigit((unsigned char)newValue[p])) { ok = false; break; } }
      }
      if (ok) {
        strlcpy(settings.sat.sBleBindkey[idx], newValue, sizeof(settings.sat.sBleBindkey[idx]));
        for (int p = 0; settings.sat.sBleBindkey[idx][p]; p++) {
          settings.sat.sBleBindkey[idx][p] = tolower((unsigned char)settings.sat.sBleBindkey[idx][p]);
        }
      }
    }
  }
  else if (strcasecmp_P(field, PSTR("SATblerostercount")) == 0) {
    settings.sat.iBleRosterCount = (uint8_t)constrain(atoi(newValue), 0, SAT_BLE_MAX_ROSTER);
  }
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
  // --- OT-direct settings ---
  else if (strcasecmp_P(field, PSTR("OTDmode")) == 0) {
    settings.otd.iMode = constrain(atoi(newValue), 0, 4);
    otdModeSettingChanged();   // TASK-1702: loopOTDirect() applies the mode live
  }
  else if (strcasecmp_P(field, PSTR("OTDautodetect")) == 0)    settings.otd.bAutoDetect = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("OTDsetbacktemp")) == 0)    settings.otd.fSetbackTemp = clampSettingFloat(newValue, settings.otd.fSetbackTemp, 1.0f, 30.0f);
  else if (strcasecmp_P(field, PSTR("OTDenableslave")) == 0)   settings.otd.bEnableSlave = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("OTDsummermode")) == 0)    settings.otd.bSummerMode = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("OTDfailsafe")) == 0)      settings.otd.bFailSafe = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("OTDmsginterval")) == 0)   settings.otd.iMsgInterval = constrain(atoi(newValue), 100, 1275);
  else if (strcasecmp_P(field, PSTR("OTDmsginterval1000")) == 0) g_sawOtdMsgIntervalMarkerKey = true;   // TASK-3774: key presence = done
  else if (strcasecmp_P(field, PSTR("OTDhasbypassrelay")) == 0) settings.otd.bHasBypassRelay = EVALBOOLEAN(newValue);
  // --- TASK-584: ventilation override persistence ---
  else if (strcasecmp_P(field, PSTR("OTDventenable")) == 0)      settings.otd.bVentEnable = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("OTDopenbypass")) == 0)      settings.otd.bOpenBypass = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("OTDautobypass")) == 0)      settings.otd.bAutoBypass = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("OTDfreeventenable")) == 0)  settings.otd.bFreeVentEnable = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("OTDventsetpoint")) == 0)    settings.otd.iVentSetpoint = (uint8_t)constrain(atoi(newValue), 0, 100);
  // --- TASK-1836: command state the PIC keeps in EEPROM ---
  else if (strcasecmp_P(field, PSTR("OTDdhwoverride")) == 0) {
    const int v = atoi(newValue);
    settings.otd.iDhwOverride = (v == 0 || v == 1) ? (uint8_t)v : 0xFF;
  }
  else if (strcasecmp_P(field, PSTR("OTDdhwsetpoint")) == 0)     settings.otd.fDhwSetpoint = clampSettingFloat(newValue, settings.otd.fDhwSetpoint, 0.0f, 127.0f);
  else if (strcasecmp_P(field, PSTR("OTDmaxchsetpoint")) == 0)   settings.otd.fMaxChSetpoint = clampSettingFloat(newValue, settings.otd.fMaxChSetpoint, 0.0f, 127.0f);
  else if (strcasecmp_P(field, PSTR("OTDignoretransitions")) == 0) settings.otd.bIgnoreTransitions = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("OTDoverridehb")) == 0)      settings.otd.bOverrideHB = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("OTDohpicdefault")) == 0)    g_sawOtdOhMarkerKey = true;   // TASK-1961: key presence = migrated
  else if (strcasecmp_P(field, PSTR("OTDunknownids")) == 0)      strlcpy(settings.otd.sUnknownIds, newValue, sizeof(settings.otd.sUnknownIds));
#endif
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  // Ethernet static IP (OTGW32 only)
  else if (strcasecmp_P(field, PSTR("ETHstaticip")) == 0)       settings.eth.bStaticIP = EVALBOOLEAN(newValue);
  else if (strcasecmp_P(field, PSTR("ETHipaddress")) == 0)    { IPAddress t; if (t.fromString(newValue)) strlcpy(settings.eth.sIPaddress, newValue, sizeof(settings.eth.sIPaddress)); else DebugTf(PSTR("Invalid IP '%s', ignored\r\n"), newValue); }
  else if (strcasecmp_P(field, PSTR("ETHgateway")) == 0)      { IPAddress t; if (t.fromString(newValue)) strlcpy(settings.eth.sGateway, newValue, sizeof(settings.eth.sGateway)); else DebugTf(PSTR("Invalid IP '%s', ignored\r\n"), newValue); }
  else if (strcasecmp_P(field, PSTR("ETHsubnet")) == 0)       { IPAddress t; if (t.fromString(newValue)) strlcpy(settings.eth.sSubnet, newValue, sizeof(settings.eth.sSubnet)); else DebugTf(PSTR("Invalid IP '%s', ignored\r\n"), newValue); }
  else if (strcasecmp_P(field, PSTR("ETHdns")) == 0)          { IPAddress t; if (t.fromString(newValue)) strlcpy(settings.eth.sDNS, newValue, sizeof(settings.eth.sDNS)); else DebugTf(PSTR("Invalid IP '%s', ignored\r\n"), newValue); }
#endif
  // WiFi static IP. Empty string = DHCP. Parse-validate non-empty values.
  else if (strcasecmp_P(field, PSTR("WifiStaticIP")) == 0) {
    if (newValue[0] == '\0') { settings.wifi.sStaticIp[0] = '\0'; }
    else { IPAddress t; if (t.fromString(newValue)) strlcpy(settings.wifi.sStaticIp, newValue, sizeof(settings.wifi.sStaticIp)); else DebugTf(PSTR("Invalid IP '%s', ignored\r\n"), newValue); }
  }
  else if (strcasecmp_P(field, PSTR("WifiSubnet")) == 0) {
    if (newValue[0] == '\0') { settings.wifi.sSubnet[0] = '\0'; }
    else { IPAddress t; if (t.fromString(newValue)) strlcpy(settings.wifi.sSubnet, newValue, sizeof(settings.wifi.sSubnet)); else DebugTf(PSTR("Invalid IP '%s', ignored\r\n"), newValue); }
  }
  else if (strcasecmp_P(field, PSTR("WifiGateway")) == 0) {
    if (newValue[0] == '\0') { settings.wifi.sGateway[0] = '\0'; }
    else { IPAddress t; if (t.fromString(newValue)) strlcpy(settings.wifi.sGateway, newValue, sizeof(settings.wifi.sGateway)); else DebugTf(PSTR("Invalid IP '%s', ignored\r\n"), newValue); }
  }
  else if (strcasecmp_P(field, PSTR("WifiDns1")) == 0) {
    if (newValue[0] == '\0') { settings.wifi.sDns1[0] = '\0'; }
    else { IPAddress t; if (t.fromString(newValue)) strlcpy(settings.wifi.sDns1, newValue, sizeof(settings.wifi.sDns1)); else DebugTf(PSTR("Invalid IP '%s', ignored\r\n"), newValue); }
  }
  else if (strcasecmp_P(field, PSTR("WifiNoPortal")) == 0) {
    settings.wifi.bNoPortal = EVALBOOLEAN(newValue);   // TASK-1645: read by the next startWiFi()
  }
  else if (strcasecmp_P(field, PSTR("DiagRecordingOn")) == 0) {
    settings.diag.bRecordingOn = EVALBOOLEAN(newValue);   // TASK-1665: flag only; recordingStart()/Stop() act on it
  }
  else if (strcasecmp_P(field, PSTR("WifiDns2")) == 0) {
    if (newValue[0] == '\0') { settings.wifi.sDns2[0] = '\0'; }
    else { IPAddress t; if (t.fromString(newValue)) strlcpy(settings.wifi.sDns2, newValue, sizeof(settings.wifi.sDns2)); else DebugTf(PSTR("Invalid IP '%s', ignored\r\n"), newValue); }
  }

  // Side-effect checks — independent if's, multiple can fire
  // Every MQTT key starts with "MQTT"; case-insensitive, because REST passes the name as sent (TASK-1240)
  if (strncasecmp_P(field, PSTR("mqtt"), 4) == 0)   sideEffects |= SIDE_EFFECT_MQTT; // defer MQTT restart to flushSettings()

  // TASK-564: no-op detection. If the cascade above produced no change to the
  // OTGWSettings struct, this update is identical to the current state — skip
  // the dirty mark, drop this call's bits (they were never published), and do
  // NOT restart the debounce timer (which would have triggered a wasted flash
  // rewrite). Verified by smoke test toggling satblemac twice with the same
  // empty value: only one would-be flush fires.
  if (settingsFingerprint(&settings, sizeof(settings)) == settingsFp) {
    DebugTf(PSTR("[Settings] no-op skip: field[%s] equals current value, no flush scheduled\r\n"), field);
    return;
  }

  // Mark settings dirty and restart debounce timer — actual write + service
  // restarts are deferred to flushSettings() which runs from loop() timer.
  // This coalesces multiple field updates into a single flash write and at most
  // one restart per service (Finding #23: reduce flash wear + MQTT churn).
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryEvSetting(field, newValue);   // TASK-1473
#endif
  locationChangedApply(locLatWas, locLonWas, locationCleared);   // TASK-3341: weather fetch for the new place, items for a cleared location

  if (strncasecmp_P(field, PSTR("SAT"), 3) == 0) satEchoRearm();   // TASK-3129: a changed SAT setting reaches the broker while SAT is held back too (every SAT-prefixed key counts, also SATble* and the API key: one extra pass that publishes nothing new)

  // TASK-3405: publish in this order, struct change (above), bits, dirty mark. The flush claims the flag first and the bits
  // second, so whatever it writes holds every change that was published before its claim, and a mark that lands later
  // stays for the next flush.
  if (sideEffects) pendingSideEffects |= sideEffects;
  settingsDirty = true;
  RESTART_TIMER(timerFlushSettings);

} // updateSetting()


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
