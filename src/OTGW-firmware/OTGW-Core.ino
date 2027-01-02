/* 
***************************************************************************  
**  Program  : OTGW-Core.ino
**  Version  : v1.8.2-beta.2
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**  Borrowed from OpenTherm library from: 
**      https://github.com/jpraus/arduino-opentherm
**
**  TERMS OF USE: MIT License. See bottom of file.
***************************************************************************
*/

/*
***************************************************************************
**  OTGW-Core.ino — Section Map
**
**  Event / Log Helpers              ~ line  108
**  Global Data Arrays & Variables   ~ line  216
**  OT Spec Profile Helpers          ~ line  241
**  Send useful information to MQTT   ~ line  296
**  Reset OTGW                       ~ line  326
**  getpicfwversion                  ~ line  348
**  queryOTGWgatewaymode             ~ line  365
**  queryNextPICsetting              ~ line  580
**  publishAllPICsettings            ~ line  680
**  sendOTGWbootcmd                  ~ line  444
**  OTGW Command & Response          ~ line  463
**  Watchdog OTGW                    ~ line  531
**  OpenTherm Data Types             ~ line  598
**  Status Bit Query Helpers         ~ line  681
**  MQTT throttle helpers            ~ line  820
**  OT Message Field Formatters      ~ line 1037
**  Command Queue implementation      ~ line 1902
**  Send buffer to OTGW              ~ line 2095
**  PS=1 Summary Parsing             ~ line 2281
**  OT Message Processing            ~ line 2725
**  HandleOTGW                       ~ line 3256
**  functions for REST API           ~ line 3403
**  Upgrade PIC firmware             ~ line 3537
***************************************************************************
*/

#define OTGWDebugTln(...) ({ if (state.debug.bOTmsg) DebugTln(__VA_ARGS__);    })
#define OTGWDebugln(...)  ({ if (state.debug.bOTmsg) Debugln(__VA_ARGS__);    })
#define OTGWDebugTf(...)  ({ if (state.debug.bOTmsg) DebugTf(__VA_ARGS__);    })
#define OTGWDebugf(...)   ({ if (state.debug.bOTmsg) Debugf(__VA_ARGS__);    })
#define OTGWDebugT(...)   ({ if (state.debug.bOTmsg) DebugT(__VA_ARGS__);    })
#define OTGWDebug(...)    ({ if (state.debug.bOTmsg) Debug(__VA_ARGS__);    })
#define OTGWDebugFlush()  ({ if (state.debug.bOTmsg) DebugFlush();    })

//define Nodoshop OTGW hardware
#define OTGW_BUTTON 0   //D3
#define OTGW_RESET  14  //D5
#define OTGW_LED1   2   //D4
#define OTGW_LED2   16  //D0

//external watchdog 
#define EXT_WD_I2C_ADDRESS 0x26
#define PIN_I2C_SDA 4   //D2
#define PIN_I2C_SCL 5   //D1

//used by update firmware functions
const char *hexheaders[] = {
  "Last-Modified",
  "X-Version"
};

//Macro to Feed the Watchdog
#define FEEDWATCHDOGNOW   Wire.beginTransmission(EXT_WD_I2C_ADDRESS);   Wire.write(0xA5);   Wire.endTransmission();

/* --- PRINTF_BYTE_TO_BINARY macro's --- */
#define PRINTF_BINARY_PATTERN_INT8 "%c%c%c%c%c%c%c%c"
#define PRINTF_BYTE_TO_BINARY_INT8(i)    \
    (((i) & 0x80ll) ? '1' : '0'), \
    (((i) & 0x40ll) ? '1' : '0'), \
    (((i) & 0x20ll) ? '1' : '0'), \
    (((i) & 0x10ll) ? '1' : '0'), \
    (((i) & 0x08ll) ? '1' : '0'), \
    (((i) & 0x04ll) ? '1' : '0'), \
    (((i) & 0x02ll) ? '1' : '0'), \
    (((i) & 0x01ll) ? '1' : '0')

#define PRINTF_BINARY_PATTERN_INT16     PRINTF_BINARY_PATTERN_INT8              PRINTF_BINARY_PATTERN_INT8
#define PRINTF_BYTE_TO_BINARY_INT16(i)  PRINTF_BYTE_TO_BINARY_INT8((i) >> 8),   PRINTF_BYTE_TO_BINARY_INT8(i)
#define PRINTF_BINARY_PATTERN_INT32     PRINTF_BINARY_PATTERN_INT16             PRINTF_BINARY_PATTERN_INT16
#define PRINTF_BYTE_TO_BINARY_INT32(i)  PRINTF_BYTE_TO_BINARY_INT16((i) >> 16), PRINTF_BYTE_TO_BINARY_INT16(i)
#define PRINTF_BINARY_PATTERN_INT64     PRINTF_BINARY_PATTERN_INT32             PRINTF_BINARY_PATTERN_INT32
#define PRINTF_BYTE_TO_BINARY_INT64(i)  PRINTF_BYTE_TO_BINARY_INT32((i) >> 32), PRINTF_BYTE_TO_BINARY_INT32(i)


/* --- Endf of macro's --- */

/* --- LOG marcro's ---*/

#define OT_LOG_BUFFER_SIZE 320  // one OT-frame log line; longest decoded line ~100 chars, 320 is ample (was 512)
char ot_log_buffer[OT_LOG_BUFFER_SIZE];
size_t ot_log_pos = 0;  // tracked write position — eliminates O(n²) strlen per AddLog call

#define ClrLog()            ({ ot_log_buffer[0] = '\0'; ot_log_pos = 0; })
#define AddLogf(...)        ({ if (ot_log_pos < (OT_LOG_BUFFER_SIZE - 1)) { \
                                 int _w = snprintf(ot_log_buffer + ot_log_pos, OT_LOG_BUFFER_SIZE - ot_log_pos, __VA_ARGS__); \
                                 if (_w > 0) { size_t _rem = OT_LOG_BUFFER_SIZE - 1 - ot_log_pos; ot_log_pos += ((size_t)_w < _rem) ? (size_t)_w : _rem; } \
                               } })
#define AddLogf_P(...)      ({ if (ot_log_pos < (OT_LOG_BUFFER_SIZE - 1)) { \
                                 int _w = snprintf_P(ot_log_buffer + ot_log_pos, OT_LOG_BUFFER_SIZE - ot_log_pos, __VA_ARGS__); \
                                 if (_w > 0) { size_t _rem = OT_LOG_BUFFER_SIZE - 1 - ot_log_pos; ot_log_pos += ((size_t)_w < _rem) ? (size_t)_w : _rem; } \
                               } })
#define AddLog(logstring)   ({ if (ot_log_pos < (OT_LOG_BUFFER_SIZE - 1)) { \
                                 size_t _rem = OT_LOG_BUFFER_SIZE - ot_log_pos; \
                                 size_t _src = strlcpy(ot_log_buffer + ot_log_pos, logstring, _rem); \
                                 ot_log_pos += (_src < _rem) ? _src : (_rem - 1); \
                               } })
#define AddLogln()          ({ if (ot_log_pos < (OT_LOG_BUFFER_SIZE - 2)) { \
                                 ot_log_buffer[ot_log_pos++] = '\r'; \
                                 ot_log_buffer[ot_log_pos++] = '\n'; \
                                 ot_log_buffer[ot_log_pos] = '\0'; \
                               } })

static uint32_t gOTGWStartupQuietStartMs = 0;
static bool     gOTGWStartupQuietActive  = false;
static const uint32_t OTGW_STARTUP_QUIET_PERIOD_MS = 15000;

/* --- End of LOG marcro's ---*/

//===================[ Event / Log Helpers ]===================
/* Send a single-line event to the WebSocket with a prefix character.
   Prefix conventions: '>' sent command, '<' command response, '!' error/warning, '*' system event.
   Uses ot_log_buffer; no additional buffers needed.
   sendEventToWebSocket   - msg is a DRAM string; len < 0 means null-terminated, else bounded by len.
   sendEventToWebSocket_P - msg_P is a PROGMEM string (pass with PSTR). */
static void sendEventToWebSocket(char prefix, const char *msg, int len = -1) {
  ClrLog();
  AddLog(getOTLogTimestamp());
  AddLogf_P(PSTR(" %c "), prefix);
  if (len < 0) AddLog(msg);
  else AddLogf_P(PSTR("%.*s"), len, msg);
  AddLogln();
  sendLogToWebSocket(ot_log_buffer);
  ClrLog();
}

static void sendEventToWebSocket_P(char prefix, PGM_P msg_P) {
  ClrLog();
  AddLog(getOTLogTimestamp());
  AddLogf_P(PSTR(" %c "), prefix);
  if (ot_log_pos < (OT_LOG_BUFFER_SIZE - 1)) {
    size_t _rem  = OT_LOG_BUFFER_SIZE - ot_log_pos;
    size_t _src  = strlen_P(msg_P);
    // strlcpy_P is absent from ESP8266 2.7.4; replicate with memcpy_P.
    size_t _copy = (_src < _rem - 1) ? _src : (_rem - 1);
    memcpy_P(ot_log_buffer + ot_log_pos, msg_P, _copy);
    ot_log_buffer[ot_log_pos + _copy] = '\0';
    ot_log_pos += _copy;
  }
  AddLogln();
  sendLogToWebSocket(ot_log_buffer);
  ClrLog();
}

static void scheduleOTGWStartupQuietPeriod()
{
  gOTGWStartupQuietStartMs = millis();
  gOTGWStartupQuietActive  = true;
}

static bool isOTGWStartupQuietPeriodActive()
{
  if (!gOTGWStartupQuietActive) return false;
  if ((millis() - gOTGWStartupQuietStartMs) >= OTGW_STARTUP_QUIET_PERIOD_MS) {
    gOTGWStartupQuietActive = false;
    return false;
  }
  return true;
}

static bool canFanOutOTGWEvent()
{
  return (settings.mqtt.bEnable && MQTTclient.connected() && isValidIP(MQTTbrokerIP)) || hasWebSocketClients();
}

static void reportOTGWEvent(const char *eventMsg, char prefix, bool suppressDuringStartup = false)
{
  if (eventMsg == nullptr) return;
  if (suppressDuringStartup && isOTGWStartupQuietPeriodActive()) return;
  if (!canFanOutOTGWEvent()) return;

  if (settings.mqtt.bEnable && MQTTclient.connected() && isValidIP(MQTTbrokerIP)) {
    sendMQTTData(F("event_report"), eventMsg);
  }
  if (hasWebSocketClients()) {
    sendEventToWebSocket(prefix, eventMsg);
  }
}

static void reportOTGWEvent_P(PGM_P eventMsg_P, char prefix, bool suppressDuringStartup = false)
{
  if (eventMsg_P == nullptr) return;
  if (suppressDuringStartup && isOTGWStartupQuietPeriodActive()) return;
  if (!canFanOutOTGWEvent()) return;

  if (settings.mqtt.bEnable && MQTTclient.connected() && isValidIP(MQTTbrokerIP)) {
    sendMQTTData(F("event_report"), reinterpret_cast<const __FlashStringHelper*>(eventMsg_P));
  }
  if (hasWebSocketClients()) {
    sendEventToWebSocket_P(prefix, eventMsg_P);
  }
}

static const char* skipOTLogTimestamp(const char* logLine)
{
  if (!logLine) return logLine;
  if (strlen(logLine) < 16) return logLine;

  const bool hasTimestamp =
      (logLine[0] >= '0' && logLine[0] <= '9') &&
      (logLine[1] >= '0' && logLine[1] <= '9') &&
      (logLine[2] == ':') &&
      (logLine[3] >= '0' && logLine[3] <= '9') &&
      (logLine[4] >= '0' && logLine[4] <= '9') &&
      (logLine[5] == ':') &&
      (logLine[6] >= '0' && logLine[6] <= '9') &&
      (logLine[7] >= '0' && logLine[7] <= '9') &&
      (logLine[8] == '.') &&
      (logLine[9] >= '0' && logLine[9] <= '9') &&
      (logLine[10] >= '0' && logLine[10] <= '9') &&
      (logLine[11] >= '0' && logLine[11] <= '9') &&
      (logLine[12] >= '0' && logLine[12] <= '9') &&
      (logLine[13] >= '0' && logLine[13] <= '9') &&
      (logLine[14] >= '0' && logLine[14] <= '9') &&
      (logLine[15] == ' ');

  return hasTimestamp ? (logLine + 16) : logLine;
}


//===================[ Global Data Arrays & Variables ]================
//some variable's
OpenthermData_t OTdata, delayedOTdata, tmpOTdata;

// ADR-082: gateway-override state store (see OTGW-Core.h for rationale).
OTOverrideEntry_t otOverrideStore[OVERRIDE_STORE_MAX] = {};

// recordOTOverride(): linear find-or-allocate. Pure RAM write, called only from
// print_f88() on an explicit override frame. No yield, no shared buffer.
// Find-or-allocate by msgid; if the store is full a new id is dropped (≤11 ids
// can be overridden in practice, see OVERRIDE_STORE_MAX). discovered=false on a
// fresh slot so the periodic publisher emits JIT HA discovery once.
void recordOTOverride(uint8_t id, uint8_t kind, float value) {
  int slot = -1;
  for (uint8_t i = 0; i < OVERRIDE_STORE_MAX; i++) {
    if (otOverrideStore[i].lastSeen != 0 && otOverrideStore[i].id == id) { slot = i; break; }
    if (slot < 0 && otOverrideStore[i].lastSeen == 0) slot = i;
  }
  if (slot < 0) return;  // store full
  const bool fresh = (otOverrideStore[slot].lastSeen == 0 || otOverrideStore[slot].id != id);
  otOverrideStore[slot].id    = id;
  otOverrideStore[slot].kind  = kind;
  otOverrideStore[slot].value = value;
  otOverrideStore[slot].lastSeen = millis();
  if (millis() == 0) otOverrideStore[slot].lastSeen = 1;  // 0 marks an empty slot; never store 0
  if (fresh) otOverrideStore[slot].discovered = false;
}

// isOTOverrideActive(): active = seen within OVERRIDE_ACTIVE_TIMEOUT. The store
// is never cleared by a subsequent valid frame (the real boiler B passes the
// canonical gate every poll during an active answer-override).
bool isOTOverrideActive(const OTOverrideEntry_t &entry) {
  if (entry.lastSeen == 0) return false;
  return (millis() - entry.lastSeen) < OVERRIDE_ACTIVE_TIMEOUT;
}

static constexpr uint8_t MQTT_TRACKED_RESPONSE_ID_COUNT = 128; // linear msgid slots for IDs 0-127
static constexpr uint16_t MQTT_TRACKED_SLOT_COUNT = MQTT_TRACKED_RESPONSE_ID_COUNT * 2; // response + request view

// TASK-400: Status-bit specific heartbeat interval. Hardcoded to 60 seconds
// so the msgId 0 status_master / status_slave fan-out (and the msgId 70
// Status VH equivalent) publishes at least once a minute as a state-snapshot
// for HA reconnect recovery, INDEPENDENT of settings.mqtt.iInterval (which
// governs all OTHER topic throttles). The 60s cadence is a compromise: long
// enough to eliminate per-frame publish spam under steady-state boiler
// conditions (drops 160 publishes/sec → ~0.27/sec), short enough that HA
// regains full state within one minute after any MQTT broker reconnect.
static constexpr uint16_t STATUS_HEARTBEAT_INTERVAL_SEC = 60;

// Global state arrays — defined here (one definition rule), declared extern in OTGW-Core.h. (ADR-044)
uint32_t mqttlastsent[MQTT_TRACKED_SLOT_COUNT] = {0}; // packed throttle for msgids 0-127: bits31-16=last published u16, bits15-0=seconds-since-boot
uint16_t mqttlastsentstatusbit[16] = {0}; // per-bit publish timers for OT_Statusflags (slots 0-7=master, 8-15=slave)
bool     mqttPublishAllowed        = true; // MQTT interval gate — managed via OTPublishGate (OTGW-Core.h)
static uint16_t mqttlastsentstatusbyte[2] = {0}; // combined status_master/status_slave publish timers
static uint16_t mqttlastsentstatusvhbit[16] = {0}; // per-bit publish timers for OT_StatusVH (slots 0-7=master, 8-15=slave)
static uint16_t mqttlastsentstatusvhbyte[2] = {0}; // combined status_vh_master/status_vh_slave publish timers
static bool mqttForceNextMasterStatusPublish = true;
static bool mqttForceNextSlaveStatusPublish  = true;
static bool mqttForceNextMasterStatusVHPublish = true;
static bool mqttForceNextSlaveStatusVHPublish  = true;

// TASK-401: per-bit / per-byte publish timers for non-Status fan-out sites
// that fire frequently enough to matter for heap pressure. Same first-seen +
// change + STATUS_HEARTBEAT_INTERVAL_SEC heartbeat gating as msgId 0 Status.
// Reset to TRACKED_TIME_UNSEEN in resetMqttTrackedState() so the first frame
// after boot publishes all bits/bytes once.
static uint16_t mqttlastsentASFbit[8]   = {0};  // msgId 5 ASF bits 0-5 (slots 6-7 reserved)
static uint16_t mqttlastsentASFbyte[1]  = {0};  // msgId 5 ASF_flags byte-topic
static uint16_t mqttlastsentRBPbit[4]   = {0};  // msgId 6 RBP: 0=dhw_sp, 1=max_ch_sp, 2=rw_dhw_sp, 3=rw_max_ch_sp
static uint16_t mqttlastsentRBPbyte[2]  = {0};  // msgId 6 RBP: 0=transfer_enable, 1=read_write
static uint16_t mqttlastsentRObit[2]    = {0};  // msgId 100 Remote Override: 0=manual, 1=program
static uint16_t mqttlastsentRObyte[1]   = {0};  // msgId 100 Remote Override LB flag8

// ADR-076: a global rate-gate (TASK-402's MQTT_GATED_PUBLISH_SPACING_MS) used
// to live here and was meant to spread the 60s heartbeat storm across slots.
// Instead it starved per-bit slots inside the same fan-out (the combined byte
// always grabbed the token first, the bits lost it for the next heartbeat
// too). Removed under ADR-076 — heap-tier back-pressure via canPublishMQTT()
// (ADR-030) is now the sole publish throttle.

// Pending MQTT throttle slot update — applied only after successful publish.
// Prevents the throttle from "burning" a slot when sendMQTTData fails silently.
struct MQTTPendingSlotUpdate {
  uint8_t  idx;         // tracked slot index
  uint16_t rawValue;    // value to record
  uint16_t trackedTime; // timestamp to record
  bool     pending;     // true = waiting for confirmation
  bool     isTimeOnly;  // true = PS=1 mode (update time only, preserve value bits)
};
static MQTTPendingSlotUpdate mqttPendingSlot = {0, 0, 0, false, false};

struct MQTTPendingTrackedUpdate {
  uint16_t *trackedSlots; // pointer to the tracked array
  uint8_t   slot;         // slot index
  uint16_t  trackedTime;  // timestamp to record
  bool      pending;
};
static MQTTPendingTrackedUpdate mqttPendingBitSlot  = {nullptr, 0, 0, false};
static MQTTPendingTrackedUpdate mqttPendingByteSlot = {nullptr, 0, 0, false};

// TRACKED_TIME_UNSEEN must be a sentinel that currentTrackedSeconds() can never produce.
// currentTrackedSeconds() returns values in [0, TRACKED_TIME_MODULUS-1] = [0, 65534].
// 0xFFFF (65535) is therefore never produced, making it a safe "not yet seen" marker.
// TRACKED_TIME_MODULUS = 65535 keeps the rolling window at ~18.2 hours.
static constexpr uint16_t TRACKED_TIME_UNSEEN  = 0xFFFFU; // sentinel: never produced by currentTrackedSeconds()
static constexpr uint32_t TRACKED_TIME_MODULUS = 65535UL; // modulus → valid range [0, 65534]

enum RestLastUpdatedSlot : uint8_t {
  REST_UPDATED_STATUSFLAGS = 0,
  REST_UPDATED_ASFFLAGS,
  REST_UPDATED_TOUTSIDE,
  REST_UPDATED_TR,
  REST_UPDATED_TRSET,
  REST_UPDATED_TROVERRIDE,
  REST_UPDATED_TSET,
  REST_UPDATED_RELMODLEVEL,
  REST_UPDATED_MAXRELMODLEVELSETTING,
  REST_UPDATED_TBOILER,
  REST_UPDATED_TRET,
  REST_UPDATED_TDHW,
  REST_UPDATED_TDHWSET,
  REST_UPDATED_MAXTSET,
  REST_UPDATED_CHPRESSURE,
  REST_UPDATED_OEMDIAGNOSTICCODE,
  REST_UPDATED_COUNT
};

static uint16_t restLastUpdated[REST_UPDATED_COUNT] = {
  TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN,
  TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN,
  TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN,
  TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN, TRACKED_TIME_UNSEEN
};

static uint16_t currentTrackedSeconds()
{
  return static_cast<uint16_t>((millis() / 1000UL) % TRACKED_TIME_MODULUS);
}

static uint16_t elapsedTrackedSeconds(uint16_t now, uint16_t lastTime)
{
  return (now >= lastTime)
           ? static_cast<uint16_t>(now - lastTime)
           : static_cast<uint16_t>((TRACKED_TIME_MODULUS - lastTime) + now);
}

static int8_t restLastUpdatedSlotForMsgId(uint8_t msgId)
{
  switch (msgId) {
    case OT_Statusflags: return REST_UPDATED_STATUSFLAGS;
    case OT_ASFflags: return REST_UPDATED_ASFFLAGS;
    case OT_Toutside: return REST_UPDATED_TOUTSIDE;
    case OT_Tr: return REST_UPDATED_TR;
    case OT_TrSet: return REST_UPDATED_TRSET;
    case OT_TrOverride: return REST_UPDATED_TROVERRIDE;
    case OT_TSet: return REST_UPDATED_TSET;
    case OT_RelModLevel: return REST_UPDATED_RELMODLEVEL;
    case OT_MaxRelModLevelSetting: return REST_UPDATED_MAXRELMODLEVELSETTING;
    case OT_Tboiler: return REST_UPDATED_TBOILER;
    case OT_Tret: return REST_UPDATED_TRET;
    case OT_Tdhw: return REST_UPDATED_TDHW;
    case OT_TdhwSet: return REST_UPDATED_TDHWSET;
    case OT_MaxTSet: return REST_UPDATED_MAXTSET;
    case OT_CHPressure: return REST_UPDATED_CHPRESSURE;
    case OT_OEMDiagnosticCode: return REST_UPDATED_OEMDIAGNOSTICCODE;
    default: return -1;
  }
}

static void clearMsgLastUpdated()
{
  for (uint8_t i = 0; i < REST_UPDATED_COUNT; i++) {
    restLastUpdated[i] = TRACKED_TIME_UNSEEN;
  }
}

uint16_t getMsgLastUpdated(uint8_t msgId)
{
  int8_t slot = restLastUpdatedSlotForMsgId(msgId);
  if (slot < 0) return 0;
  uint16_t tracked = restLastUpdated[slot];
  return (tracked == TRACKED_TIME_UNSEEN) ? 0 : tracked;
}

static void setMsgLastUpdated(uint8_t msgId, uint16_t trackedNow)
{
  int8_t slot = restLastUpdatedSlotForMsgId(msgId);
  if (slot >= 0) {
    restLastUpdated[slot] = trackedNow;
  }
}

static bool tryGetTrackedSlotIndex(uint8_t id, byte masterslave, uint8_t &trackedSlot)
{
  if (id > 127) return false;
  trackedSlot = (masterslave == OT_MSGTYPE_REQUEST)
                ? static_cast<uint8_t>(id + MQTT_TRACKED_RESPONSE_ID_COUNT)
                : id;
  return true;
}

static void resetMqttTrackedState()
{
  for (uint16_t i = 0; i < MQTT_TRACKED_SLOT_COUNT; i++) {
    mqttlastsent[i] = TRACKED_TIME_UNSEEN;
  }
  for (uint8_t i = 0; i < 16; i++) {
    mqttlastsentstatusbit[i] = TRACKED_TIME_UNSEEN;
    mqttlastsentstatusvhbit[i] = TRACKED_TIME_UNSEEN;
  }
  mqttlastsentstatusbyte[0] = TRACKED_TIME_UNSEEN;
  mqttlastsentstatusbyte[1] = TRACKED_TIME_UNSEEN;
  mqttlastsentstatusvhbyte[0] = TRACKED_TIME_UNSEEN;
  mqttlastsentstatusvhbyte[1] = TRACKED_TIME_UNSEEN;
  // TASK-401: non-Status fan-out trackers (ASF / RBP / Remote Override)
  for (uint8_t i = 0; i < 8; i++) mqttlastsentASFbit[i] = TRACKED_TIME_UNSEEN;
  mqttlastsentASFbyte[0] = TRACKED_TIME_UNSEEN;
  for (uint8_t i = 0; i < 4; i++) mqttlastsentRBPbit[i]  = TRACKED_TIME_UNSEEN;
  mqttlastsentRBPbyte[0] = TRACKED_TIME_UNSEEN;
  mqttlastsentRBPbyte[1] = TRACKED_TIME_UNSEEN;
  mqttlastsentRObit[0]  = TRACKED_TIME_UNSEEN;
  mqttlastsentRObit[1]  = TRACKED_TIME_UNSEEN;
  mqttlastsentRObyte[0] = TRACKED_TIME_UNSEEN;
}

struct TrackingStateInitializer {
  TrackingStateInitializer()
  {
    clearMsgLastUpdated();
    resetMqttTrackedState();
  }
};

static TrackingStateInitializer gTrackingStateInitializer;
struct OT_cmd_t cmdqueue[CMDQUEUE_MAX];
int cmdQueueSize = 0;  // fill-pointer: entries are 0..cmdQueueSize-1, left-shift on deletion

#define OTGW_BANNER "OpenTherm Gateway"

enum OTSpecCompatMode : uint8_t {
  OT_SPEC_COMPAT_AUTO = 0,
  OT_SPEC_COMPAT_V4X_STRICT,
  OT_SPEC_COMPAT_PRE_V42_LEGACY
};

// Default behavior:
// - AUTO keeps pre-v4.2 compatibility until a 4.x OpenTherm version is detected,
//   then applies v4.x reserved-ID rules (IDs 50-55 and 58-69).
// Note: IDs 56 (TdhwSet) and 57 (MaxTSet) are valid in OpenTherm v4.2 and are NOT
// reserved; only IDs 50-55 and 58-69 are reserved/legacy in v4.x mode.
static OTSpecCompatMode gOTSpecCompatMode = OT_SPEC_COMPAT_AUTO;

//===================[ OT Spec Profile Helpers ]====================
// Returns true for IDs that were pre-v4.2 parameter IDs but are reserved/redefined
// in OpenTherm v4.x. Per OpenTherm v4.2 spec, the reserved ranges are 50-55 and
// 58-69. IDs 56 (TdhwSet) and 57 (MaxTSet) remain valid in v4.2 and must NOT be
// included here.
static bool isLegacyPreV42CompatibilityId(uint8_t msgid)
{
  return (msgid >= 50U && msgid <= 55U) || (msgid >= 58U && msgid <= 69U);
}

static bool useV4xReservedIdRules()
{
  switch (gOTSpecCompatMode) {
    case OT_SPEC_COMPAT_V4X_STRICT:
      return true;
    case OT_SPEC_COMPAT_PRE_V42_LEGACY:
      return false;
    case OT_SPEC_COMPAT_AUTO:
    default:
      return (OTcurrentSystemState.OpenThermVersionSlave >= 4.0f) ||
             (OTcurrentSystemState.OpenThermVersionMaster >= 4.0f);
  }
}

static bool isMsgIdReservedInActiveProfile(uint8_t msgid)
{
  return isLegacyPreV42CompatibilityId(msgid) && useV4xReservedIdRules();
}

static PGM_P activeOTSpecProfileName_P()
{
  if (useV4xReservedIdRules()) return PSTR("OpenTherm v4.x");
  return PSTR("pre-v4.2 legacy");
}

static void copyProgmemString(char *dst, size_t dstSize, PGM_P src)
{
  if (dst == nullptr || dstSize == 0) return;
  if (src == nullptr) {
    dst[0] = '\0';
    return;
  }
  strncpy_P(dst, src, dstSize - 1);
  dst[dstSize - 1] = '\0';
}

static inline const __FlashStringHelper* toFlashStringHelper(PGM_P p)
{
  return reinterpret_cast<const __FlashStringHelper*>(p);
}

static void appendProgmemSuffix(char *dst, size_t dstSize, PGM_P suffix)
{
  if (dst == nullptr || dstSize == 0 || suffix == nullptr) return;
  size_t len = strlen(dst);
  if (len >= (dstSize - 1)) return;
  strncat_P(dst, suffix, dstSize - len - 1);
}

static void handlePicFlashBackgroundTasks()
{
  debugTelnet.loop();         // Keep debug telnet connections alive
  OTGWstream.loop();          // Keep OTGWstream clients alive during PIC flash
  handleDebug();              // Keep telnet debug active for monitoring
  httpServer.handleClient();  // Keep HTTP active
  MDNS.update();              // Keep MDNS active for network discovery
  handleOTGW();               // REQUIRED for PIC flash - processes serial communication
  handleWebSocket();          // Keep WebSocket service responsive during flash
}

//===================[ Reset OTGW ]===============================
void resetOTGW() {
  if (!isPICEnabled()) return;
  scheduleOTGWStartupQuietPeriod();
  OTGWSerial.resetPic();
}

/*
  To detect the pic, reset the pic, then find ETX in the response after reset (within 1 second).
  The ETX response is send by the bootload, when received it also means you have a pic connected.
*/
void detectPIC(){
  OTGWSerial.registerFirmwareCallback(fwreportinfo); //register the callback to report version, type en device ID
  scheduleOTGWStartupQuietPeriod();
  OTGWSerial.resetPic(); // make sure it the firmware is detected
  state.pic.bAvailable = OTGWSerial.find(ETX);
  if (state.pic.bAvailable) {
      DebugTln(F("ETX found after reset: Pic detected!"));
  } else {
      DebugTln(F("No ETX found after reset: no Pic detected!"));
      DebugTln(F("All PIC-related functions are disabled (no PIC-based OTGW detected)"));
  }
}

//===================[ getpicfwversion ]===========================
/*
Get the information of the pic firmware: version  number, device type and firmware type. 
This is done by sending a PR=A command, requesting a banner from the PIC. This will trigger detection of version.
*/
void getpicfwversion(){
  // Non-blocking: queues PR=A via the command queue.
  // The banner response is processed by handlePRresponse() which copies
  // OTGWSerial version fields into state.pic.* and publishes MQTT.
  addOTWGcmdtoqueue("PR=A", 4, true);
}
//===================[ port 25238 client guard ]===================
/*
  TASK-3444 (GH #715): every byte the PIC sends is passed through to the port 25238
  clients (TASK-1109), including the answers to the firmware's own PR= queries. A
  client such as pyotgw matches each answer strictly against the command it sent, so
  an unsolicited "PR: M=G" makes it retry or time out. While a client is connected
  the firmware therefore sends no PR= queries of its own: the 60 s PR=M poll, the PIC
  settings readout cycle and the PR=E poll wait until the last client disconnects.
  Exception: a PIC settings readout that somebody asks for, see requestPICsettingsReadout().
  PR: answers to the client's own queries still pass through processOT() and update
  the cached PIC state.
*/
static bool otgwStreamClientHoldsPIC() {
  const bool held = OTGWstream.connectedCount() > 0;
  static bool wasHeld = false;
  if (held != wasHeld) {
    wasHeld = held;
    OTGWDebugTln(held ? F("Port 25238 client connected: own PR= polling paused")
                      : F("Port 25238 client gone: own PR= polling resumed"));
  }
  return held;
}

//===================[ queryOTGWgatewaymode ]======================
/*
Query the actual gateway mode setting from the PIC firmware using PR=M command.
Non-blocking: queues PR=M via the command queue. The response is processed
asynchronously by handlePRresponse() when it arrives via processOT().
*/
void queryOTGWgatewaymode(){
  static uint32_t lastGatewayModeQueryMs = 0;
  constexpr uint32_t GATEWAY_MODE_QUERY_MIN_INTERVAL_MS = 60000; // max one PR=M per minute

  if (!state.pic.bAvailable) {
    OTGWDebugTln(F("queryOTGWgatewaymode: PIC not available"));
    return;
  }
  // TASK-3444: no own PR=M while a port 25238 client is connected, once the mode is known.
  if (state.otgw.bGatewayModeKnown && otgwStreamClientHoldsPIC()) return;

  const uint32_t now = millis();
  if (state.otgw.bGatewayModeKnown && ((uint32_t)(now - lastGatewayModeQueryMs) < GATEWAY_MODE_QUERY_MIN_INTERVAL_MS)) {
    OTGWDebugTf(PSTR("queryOTGWgatewaymode: throttled\r\n"));
    return;
  }

  lastGatewayModeQueryMs = now;
  addOTWGcmdtoqueue("PR=M", 4, true);  // forceQueue=true; response handled by handlePRresponse()
}

//===================[ PIC settings readout control ]=============
/*
  On-demand PIC settings readout.
  Call triggerPICsettingsReadout() to start a full cycle.
  pollPICsettings() is called from the main loop every iteration;
  it spaces out PR= commands every 3 seconds when a cycle is active.

  A cycle runs automatically at boot. Subsequent cycles are triggered
  by the REST API (GET /api/v2/pic/settings) or after any command
  is sent to the PIC via addOTWGcmdtoqueue().

  Multiple rapid triggers are coalesced: while a cycle is in
  progress, additional triggers are silently ignored.
*/
bool            picSettingsCycleActive = false;
static uint8_t  picSettingsQueryIdx    = 0;
static constexpr uint8_t kPICSettingsCount = 15;

void triggerPICsettingsReadout() {
  if (!isPICEnabled()) return;
  if (picSettingsCycleActive) {
    return;  // cycle already in progress — ignore until it completes
  }
  picSettingsQueryIdx    = 0;
  picSettingsCycleActive = true;
  OTGWDebugTln(F("PIC settings readout cycle triggered"));
}

/*
  GET /api/v2/pic/settings asks for a readout. It runs also while a port 25238 client is connected
  (TASK-3444); that client then sees up to 15 PR: answers it did not ask for. The web page repeats
  this GET every 3 s while its PIC page is open, so with a client connected a new readout starts at
  most once per 5 minutes: otherwise an open page would keep disturbing the client.
*/
static bool picSettingsOnRequest = false;
void requestPICsettingsReadout() {
  constexpr uint32_t REQUEST_MIN_INTERVAL_MS = 300000UL;
  static uint32_t lastRequestMs = 0;
  static bool     requestedOnce = false;
  if (!otgwStreamClientHoldsPIC()) { triggerPICsettingsReadout(); return; }
  if (!isPICEnabled() || picSettingsOnRequest) return;
  const uint32_t now = millis();
  if (requestedOnce && (uint32_t)(now - lastRequestMs) < REQUEST_MIN_INTERVAL_MS) return;
  requestedOnce = true;
  lastRequestMs = now;
  picSettingsOnRequest   = true;
  picSettingsQueryIdx    = 0;      // also when an automatic cycle was waiting halfway: read all 15 again
  picSettingsCycleActive = true;
  OTGWDebugTln(F("PIC settings readout on request, with a port 25238 client connected"));
}

//===================[ queryNextPICsetting ]======================
/*
  Polls one PIC setting via a PR= command and advances to the next.
  Called by pollPICsettings() every 3 seconds during an active cycle.
  A full cycle of 15 settings completes in ~45 seconds.

  PR= command reference (Schelte Bron, https://otgw.tclcode.com/firmware.html):
    PR=A and PR=M are handled separately (getpicfwversion / queryOTGWgatewaymode).

    PR=O  -> setpoint override: "O=T20.5" (TT active), "O=C20.5" (TC active), or "O=N" (none)
    PR=S  -> setback temperature: "S=15.0"
    PR=W  -> DHW (hot water) override: "W=0" (off), "W=1" (on), or "W=A" (auto)
    PR=G  -> GPIO A+B function codes: "G=05" (two digits, function per pin)
    PR=I  -> GPIO A+B current input states: "I=00"
    PR=L  -> LED A-F function chars: "L=RFFTTT" (six chars)
    PR=T  -> Tweaks: "T=NM" (ignore_transitions + ovrd_high_byte, two chars)
    PR=D  -> External temp sensor function: "D=O" (outside) or "D=R" (return water); v5+ only
    PR=P  -> Smart power mode: "P=L" (low), "P=M" (medium), "P=H" (high), or "P=N" (off)
    PR=R  -> Thermostat detection setting
    PR=B  -> Firmware build date/time: "B=17:52 12-03-2023"
    PR=C  -> PIC clock speed in MHz: "C=4"
    PR=Q  -> Last reset cause: "Q=W" (watchdog), "Q=B" (brownout), "Q=P" (power-on)
    PR=N  -> Message interval in standalone mode: "N=30"
    PR=V  -> Voltage reference setting: "V=1"

  Values are stored in state.picSettings and published to MQTT when they change.
  NG/SE/TO responses are silently ignored (keeps previous cached value).
  Skips all queries when PIC is unavailable, offline, or flashing is in progress.
*/
void queryNextPICsetting() {
  if (!isPICEnabled() || !isGatewayFirmware()) return;
  if (state.flash.bESPactive || state.flash.bPICactive) return;
  // Defer PR= queries during Status-burst fanouts and when a drip tick is imminent.
  // Each PR= response triggers 2 MQTT publishes; landing these inside a burst or
  // drip window amplifies heap pressure. Deferred queries retry on the next 3s tick.
  if (isStatusBurstActive()) return;
  if (dripDueWithinMs(500)) return;
  // TASK-3444: the cycle stays pending (index not advanced) while a port 25238 client is connected,
  // except when somebody asked for this readout.
  if (!picSettingsOnRequest && otgwStreamClientHoldsPIC()) return;

  const uint8_t idx = picSettingsQueryIdx;
  picSettingsQueryIdx++;
  if (picSettingsQueryIdx >= kPICSettingsCount) {
    picSettingsCycleActive = false;
    picSettingsOnRequest   = false;
    OTGWDebugTln(F("PIC settings readout cycle complete"));
  }

  // Map index → register letter. Response parsing is handled asynchronously
  // by handlePRresponse() when the PR: response arrives via processOT().
  char letter = 0;
  switch (idx) {
    case  0: letter = 'O'; break;  // Setpoint override
    case  1: letter = 'S'; break;  // Setback temperature
    case  2: letter = 'W'; break;  // DHW override
    case  3: letter = 'G'; break;  // GPIO configuration
    case  4: letter = 'I'; break;  // GPIO states
    case  5: letter = 'L'; break;  // LED configuration
    case  6: letter = 'T'; break;  // Tweaks
    case  7: letter = 'D'; break;  // Temperature sensor
    case  8: letter = 'P'; break;  // Smart power
    case  9: letter = 'R'; break;  // Thermostat detect
    case 10: letter = 'B'; break;  // Build date
    case 11: letter = 'C'; break;  // Clock MHz
    case 12: letter = 'Q'; break;  // Reset cause
    case 13: letter = 'N'; break;  // Standalone interval
    case 14: letter = 'V'; break;  // Voltage reference
    default: return;
  }

  char cmd[5];
  snprintf_P(cmd, sizeof(cmd), PSTR("PR=%c"), letter);
  addOTWGcmdtoqueue(cmd, 4, true);  // forceQueue=true: bypass PR prefix dedup
}

//===================[ pollPicTempSensor ]=========================
/*
  TASK-1147: reads the temperature sensor wired to the PIC (PR=E) once every
  3 minutes, only when settings.otgw.bPicTempSensor is on. The reply is handled
  by handlePRresponse(). Same gates as queryNextPICsetting(); the due check runs
  last, so a gated tick fires as soon as the gate clears instead of waiting for
  the next interval.
*/
void pollPicTempSensor() {
  DECLARE_TIMER_SEC(timerPicTempSensor, 180, SKIP_MISSED_TICKS);
  if (!settings.otgw.bPicTempSensor) return;
  if (!isPICEnabled() || !isGatewayFirmware()) return;
  if (state.flash.bESPactive || state.flash.bPICactive) return;
  if (isStatusBurstActive()) return;
  if (dripDueWithinMs(500)) return;
  if (otgwStreamClientHoldsPIC()) return;   // TASK-3444: checked before DUE, so it fires once the client leaves
  if (!DUE(timerPicTempSensor)) return;
  addOTWGcmdtoqueue("PR=E", 4, true);  // forceQueue=true: bypass PR prefix dedup
}

// True once a valid PR=E reading has arrived; gates the Home Assistant discovery
// of the reading so a gateway without a sensor never announces it (ADR-094).
bool picTempSensorHasData() {
  return state.picSettings.sTempReading[0] != '\0';
}

//===================[ handlePRresponse ]==========================
/*
  Asynchronous handler for PR: responses from the PIC.
  Called from processOT() when a line starting with "PR:" is received.
  Dispatches based on register letter: updates state, publishes MQTT.
  Special cases: 'M' (gateway mode), 'A' (firmware banner).
*/
static void handlePRresponse(const char* buf, size_t len) {
  // buf = "PR: X=value" or "PR: OpenTherm Gateway x.x"
  if (len < 4 || buf[0] != 'P' || buf[1] != 'R' || buf[2] != ':') return;

  // Skip "PR:" prefix and trim leading whitespace
  const char* payload = buf + 3;
  while (*payload == ' ') payload++;
  size_t plen = strlen(payload);
  if (plen == 0) return;

  // Note: PR=A banner ("OpenTherm Gateway x.x") never reaches here because
  // the banner has no ":" at position 2. It is handled in processOT() directly.

  // --- Register response: "X=value" ---
  if (plen < 3 || payload[1] != '=') return;  // need at least "X=v"
  const char  reg   = payload[0];
  const char* value = payload + 2;

  // --- Gateway mode (register 'M'): "M=G" or "M=M" ---
  if (reg == 'M') {
    static bool prevGatewayMode = false;
    static bool prevGatewayKnown = false;
    char modeVal = value[0];
    bool isGateway;
    if (modeVal == 'G' || modeVal == 'g') {
      isGateway = true;
    } else if (modeVal == 'M' || modeVal == 'm') {
      isGateway = false;
    } else {
      OTGWDebugTf(PSTR("handlePRresponse: PR=M unexpected value [%c]\r\n"), modeVal);
      return;
    }
    state.otgw.bGatewayMode = isGateway;
    state.otgw.bGatewayModeKnown = true;
    if (isGateway != prevGatewayMode || !prevGatewayKnown) {
      sendMQTTDataPic(F("gateway_mode"), CCONOFF(isGateway));
      prevGatewayMode = isGateway;
      prevGatewayKnown = true;
      OTGWDebugTf(PSTR("handlePRresponse: gateway mode = %s\r\n"), CCONOFF(isGateway));
    }
    return;
  }

  // --- PIC-attached temperature sensor (register 'E', TASK-1147) ---
  // "PR: E=19.19" is a reading in degrees C; "PR: E=-" means no sensor. Only a
  // complete number is published, so a missing sensor produces no topic and no
  // entity rather than a zero or an error string. Published on every reading,
  // since it is only requested every 3 minutes. With the setting off the reply is
  // ignored too, so another tool on port 25238 asking PR=E cannot announce the entity.
  if (reg == 'E') {
    if (!settings.otgw.bPicTempSensor) return;
    char* end = nullptr;
    const double reading = strtod(value, &end);
    const bool valid = (end != value) && (*end == '\0') && reading > -60.0 && reading < 150.0;
    if (!valid) {
      state.picSettings.sTempReading[0] = '\0';
      OTGWDebugTf(PSTR("handlePRresponse: PR=E no sensor reading [%s]\r\n"), value);
      return;
    }
    const bool firstReading = !picTempSensorHasData();
    strlcpy(state.picSettings.sTempReading, value, sizeof(state.picSettings.sTempReading));
    if (firstReading) setMQTTConfigPending(OTGWpictempid);  // announce discovery on first data
    sendMQTTDataPic(F("temperature_reading"), state.picSettings.sTempReading);
    return;
  }

  // --- PIC settings registers ---
  char*       stateField = nullptr;
  size_t      fieldSize  = 0;
  const __FlashStringHelper* mqttTopic = nullptr;

  switch (reg) {
    case 'O': stateField = state.picSettings.sSetpointOverride;
              fieldSize = sizeof(state.picSettings.sSetpointOverride);
              mqttTopic = F("otgw-pic/settings/setpoint_override"); break;
    case 'S': stateField = state.picSettings.sSetback;
              fieldSize = sizeof(state.picSettings.sSetback);
              mqttTopic = F("otgw-pic/settings/setback");           break;
    case 'W': stateField = state.picSettings.sDhwOverride;
              fieldSize = sizeof(state.picSettings.sDhwOverride);
              mqttTopic = F("otgw-pic/settings/dhw_override");      break;
    case 'G': stateField = state.picSettings.sGpio;
              fieldSize = sizeof(state.picSettings.sGpio);
              mqttTopic = F("otgw-pic/settings/gpio");              break;
    case 'I': stateField = state.picSettings.sGpioStates;
              fieldSize = sizeof(state.picSettings.sGpioStates);
              mqttTopic = F("otgw-pic/settings/gpio_states");       break;
    case 'L': stateField = state.picSettings.sLed;
              fieldSize = sizeof(state.picSettings.sLed);
              mqttTopic = F("otgw-pic/settings/led");               break;
    case 'T': stateField = state.picSettings.sTweaks;
              fieldSize = sizeof(state.picSettings.sTweaks);
              mqttTopic = F("otgw-pic/settings/tweaks");            break;
    case 'D': stateField = state.picSettings.sTempSensor;
              fieldSize = sizeof(state.picSettings.sTempSensor);
              mqttTopic = F("otgw-pic/settings/temp_sensor");       break;
    case 'P': stateField = state.picSettings.sSmartPower;
              fieldSize = sizeof(state.picSettings.sSmartPower);
              mqttTopic = F("otgw-pic/settings/smart_power");       break;
    case 'R': stateField = state.picSettings.sThermostatDetect;
              fieldSize = sizeof(state.picSettings.sThermostatDetect);
              mqttTopic = F("otgw-pic/settings/thermostat_detect"); break;
    case 'B': stateField = state.picSettings.sBuilddate;
              fieldSize = sizeof(state.picSettings.sBuilddate);
              mqttTopic = F("otgw-pic/settings/builddate");         break;
    case 'C': stateField = state.picSettings.sClockMHz;
              fieldSize = sizeof(state.picSettings.sClockMHz);
              mqttTopic = F("otgw-pic/settings/clock_mhz");         break;
    case 'Q': stateField = state.picSettings.sResetCause;
              fieldSize = sizeof(state.picSettings.sResetCause);
              mqttTopic = F("otgw-pic/settings/reset_cause");       break;
    case 'N': stateField = state.picSettings.sStandaloneInterval;
              fieldSize = sizeof(state.picSettings.sStandaloneInterval);
              mqttTopic = F("otgw-pic/settings/standalone_interval"); break;
    case 'V': stateField = state.picSettings.sVoltageRef;
              fieldSize = sizeof(state.picSettings.sVoltageRef);
              mqttTopic = F("otgw-pic/settings/voltage_ref");       break;
    default:
      OTGWDebugTf(PSTR("handlePRresponse: unknown register [%c]\r\n"), reg);
      return;
  }

  // A non-printable answer (PR=Q gave 0xFF on GH #688) becomes "0x.." text, so
  // MQTT and the REST JSON stay valid UTF-8. Compare the cleaned value, or the
  // raw byte would never match the stored text and republish every readout.
  char cleaned[sizeof(state.picSettings.sBuilddate)];  // largest PR= field
  if (fieldSize > sizeof(cleaned)) fieldSize = sizeof(cleaned);
  copyPicSettingValue(cleaned, fieldSize, value);

  bool changed = (strcmp(stateField, cleaned) != 0);
  if (changed) {
    strlcpy(stateField, cleaned, fieldSize);
    OTGWDebugTf(PSTR("handlePRresponse: PR=%c updated to [%s]\r\n"), reg, stateField);
    sendMQTTData(mqttTopic, stateField);
  }

  if (hasWebSocketClients()) {
    char eventBuf[80];
    snprintf_P(eventBuf, sizeof(eventBuf), PSTR("PIC setting PR=%c = %s"), reg, stateField);
    sendEventToWebSocket('*', eventBuf);
  }
}

//===================[ publishAllPICsettings ]=====================
/*
  Publishes all currently cached PIC settings to MQTT.
  Call on reconnect or periodic refresh to sync all topics.
  Only publishes fields that have been queried (non-empty).
*/
void publishAllPICsettings() {
  if (!isPICEnabled()) return;
  // Active settings
  if (state.picSettings.sSetpointOverride[0]   != '\0') sendMQTTData(F("otgw-pic/settings/setpoint_override"),   state.picSettings.sSetpointOverride);
  if (state.picSettings.sSetback[0]            != '\0') sendMQTTData(F("otgw-pic/settings/setback"),             state.picSettings.sSetback);
  if (state.picSettings.sDhwOverride[0]        != '\0') sendMQTTData(F("otgw-pic/settings/dhw_override"),        state.picSettings.sDhwOverride);
  // Hardware configuration
  if (state.picSettings.sGpio[0]               != '\0') sendMQTTData(F("otgw-pic/settings/gpio"),                state.picSettings.sGpio);
  if (state.picSettings.sGpioStates[0]         != '\0') sendMQTTData(F("otgw-pic/settings/gpio_states"),         state.picSettings.sGpioStates);
  if (state.picSettings.sLed[0]                != '\0') sendMQTTData(F("otgw-pic/settings/led"),                 state.picSettings.sLed);
  if (state.picSettings.sTweaks[0]             != '\0') sendMQTTData(F("otgw-pic/settings/tweaks"),              state.picSettings.sTweaks);
  if (state.picSettings.sTempSensor[0]         != '\0') sendMQTTData(F("otgw-pic/settings/temp_sensor"),         state.picSettings.sTempSensor);
  if (state.picSettings.sSmartPower[0]         != '\0') sendMQTTData(F("otgw-pic/settings/smart_power"),         state.picSettings.sSmartPower);
  if (state.picSettings.sThermostatDetect[0]   != '\0') sendMQTTData(F("otgw-pic/settings/thermostat_detect"),   state.picSettings.sThermostatDetect);
  // Diagnostics
  if (state.picSettings.sBuilddate[0]          != '\0') sendMQTTData(F("otgw-pic/settings/builddate"),           state.picSettings.sBuilddate);
  if (state.picSettings.sClockMHz[0]           != '\0') sendMQTTData(F("otgw-pic/settings/clock_mhz"),           state.picSettings.sClockMHz);
  if (state.picSettings.sResetCause[0]         != '\0') sendMQTTData(F("otgw-pic/settings/reset_cause"),         state.picSettings.sResetCause);
  if (state.picSettings.sStandaloneInterval[0] != '\0') sendMQTTData(F("otgw-pic/settings/standalone_interval"), state.picSettings.sStandaloneInterval);
  if (state.picSettings.sVoltageRef[0]         != '\0') sendMQTTData(F("otgw-pic/settings/voltage_ref"),         state.picSettings.sVoltageRef);
}

//===================[ sendOTGWbootcmd ]=====================
void sendOTGWbootcmd(){
  if (!isPICEnabled()) return;
  if (!settings.otgw.bEnable) return;
  // The diagnose PIC image is a menu that reads single keystrokes, so a boot
  // command such as GW=1 does not arrive as a command at all: G, W, =, 1 and CR
  // select menu entries and start tests. Skip them on a PIC identified as
  // diagnose (TASK-1121, reported by Schelte Bron).
  //
  // The caller matters: this is reached from doTaskEvery1s(), not from setup(),
  // precisely so there is a firmware type to test. In setup() there is none,
  // because detectPIC() stops at the bootloader's ETX and the application
  // banner is not read until the main loop runs.
  //
  // The polarity is the point, and the obvious version is wrong. A positive
  // isGatewayFirmware() test would fail CLOSED and silently drop boot commands
  // on a gateway whose banner was missed. firmwareType() starts at
  // FIRMWARE_UNKNOWN, so testing for FIRMWARE_DIAG fails OPEN: an unidentified
  // PIC still gets its boot commands, only a confirmed diagnose PIC is spared.
  // Typed accessor rather than state.pic.sType: that is a char[32], so == would
  // compare pointers and never match. Same shape as networkStuff.ino:563.
  if (OTGWSerial.firmwareType() == FIRMWARE_DIAG) {
    OTGWDebugTln(F("Boot commands skipped: PIC runs diagnose firmware"));
    return;
  }
  OTGWDebugTf(PSTR("OTGW boot message = [%s]\r\n"), CSTR(settings.otgw.sCommands));

  // parse and execute commands
  char bootcmds[129];
  strlcpy(bootcmds, settings.otgw.sCommands, sizeof(bootcmds));
  
  char* cmd;
  int i = 0;
  cmd = strtok(bootcmds, ";");
  while (cmd != NULL) {
    size_t cmdLen = strlen(cmd);
    // Validate the command prefix (same check as handleCommandSubmit, TASK-3477: C2=/H2= allowed)
    if (otgwCommandFormatOk(cmd, cmdLen)) {
      OTGWDebugTf(PSTR("Boot command[%d]: %s\r\n"), i, cmd);
      addOTWGcmdtoqueue(cmd, cmdLen, true);
    } else {
      OTGWDebugTf(PSTR("Boot command[%d]: skipped invalid [%s]\r\n"), i, cmd);
    }
    i++;
    cmd = strtok(NULL, ";");
  }
}

//===================[ Watchdog OTGW ]===============================
void initWatchDog(char* reasonBuf, size_t reasonSize) {
  // Hardware WatchDog is based on:
  // https://github.com/rvdbreemen/ESPEasySlaves/tree/master/TinyI2CWatchdog
  // Code here is based on ESPEasy code, modified to work in the project.

  // configure hardware pins according to eeprom settings.
  if (reasonSize > 0) reasonBuf[0] = '\0';
  OTGWDebugTln(F("Setup Watchdog"));
  OTGWDebugTln(F("INIT : I2C"));
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);  //configure the I2C bus
  //=============================================
  // I2C Watchdog boot status check
  delay(100);
  Wire.beginTransmission(EXT_WD_I2C_ADDRESS);   // OTGW WD address
  Wire.write(0x83);             // command to set pointer
  Wire.write(17);               // pointer value to status byte
  Wire.endTransmission();

  Wire.requestFrom((uint8_t)EXT_WD_I2C_ADDRESS, (uint8_t)1);
  if (Wire.available())
  {
    byte status = Wire.read();
    if (status & 0x1)
    {
      OTGWDebugTln(F("INIT : Reset by WD!"));
      strlcpy(reasonBuf, "Reset by External WD\r\n", reasonSize);
      //lastReset = BOOT_CAUSE_EXT_WD;
    }
  }
  //===========================================
}

void WatchDogEnabled(byte stateWatchdog){
    Wire.beginTransmission(EXT_WD_I2C_ADDRESS);   //Nodoshop design uses the hardware WD on I2C, address 0x26
    Wire.write(7);                                //Write to register 7, the action register
    Wire.write(stateWatchdog);                    //1 = armed to reset, 0 = turned off     
    Wire.endTransmission();                       //That's all there is...
}

//===[ Feed the WatchDog before it bites! ]===
void feedWatchDog() {
  //Feed the watchdog at most every 100ms to prevent hardware watchdog resets
  //during blocking operations while limiting I2C bus traffic
  //==== feed the WD over I2C ==== 
  // Address: 0x26
  // I2C Watchdog feed - rate limited to 100ms
  DECLARE_TIMER_MS(timerWD, 100, SKIP_MISSED_TICKS);
  if DUE(timerWD)
  {
    Wire.beginTransmission(EXT_WD_I2C_ADDRESS);   //Nodoshop design uses the hardware WD on I2C, address 0x26
    Wire.write(0xA5);                             //Feed the dog, before it bites.
    Wire.endTransmission();                       //That's all there is...

  }

  //==== blink LED1 once a second to show we are alive ====
  DECLARE_TIMER_MS(timerWDBlink, 1000, SKIP_MISSED_TICKS);
  if DUE(timerWDBlink)
  {
    blinkLEDnow(LED1);
  }
  //yield(); 
}

//===================[ END Watchdog OTGW ]===============================

//===================[ OpenTherm Data Types & Protocol Helpers ]=========
float OpenthermData_t::f88() {
  float value = (int8_t) valueHB;
  return value + (float)valueLB / 256.0f;
}

void OpenthermData_t::f88(float value) {
  // f8.8 format: signed high byte + unsigned fractional low byte (two's complement)
  int16_t fixed = (int16_t)(value * 256.0f);
  valueHB = (uint8_t)((fixed >> 8) & 0xFF);
  valueLB = (uint8_t)(fixed & 0xFF);
}

uint16_t OpenthermData_t::u16() {
  uint16_t value = valueHB;
  return ((value << 8) + valueLB);
}

void OpenthermData_t::u16(uint16_t value) {
  valueLB = value & 0xFF;
  valueHB = (value >> 8) & 0xFF;
}

int16_t OpenthermData_t::s16() {
  int16_t value = valueHB;
  return ((value << 8) + valueLB);
}

void OpenthermData_t::s16(int16_t value) {
  valueLB = value & 0xFF;
  valueHB = (value >> 8) & 0xFF;
}

//parsing helpers
const char *messageTypeToString(OpenThermMessageType message_type)
{
	switch (message_type) {
		case OT_READ_DATA:        return "Read-Data";
		case OT_WRITE_DATA:       return "Write-Data";
		case OT_INVALID_DATA:     return "Invalid-Data";
		case OT_RESERVED:         return "Reserved";
		case OT_READ_ACK:         return "Read-Ack";
		case OT_WRITE_ACK:        return "Write-Ack";
		case OT_DATA_INVALID:     return "Data-Invalid";
		case OT_UNKNOWN_DATA_ID:  return "Unknown-Data-Id";
		default:                  return "Unknown";
	}
}

const char *messageIDToString(OpenThermMessageID message_id){
  if (message_id <= OT_MSGID_MAX) {
    PROGMEM_readAnything (&OTmap[message_id], OTlookupitem);
    return OTlookupitem.label;
  } else return "Undefined";}

OpenThermMessageType getMessageType(unsigned long message)
{
    OpenThermMessageType msg_type = static_cast<OpenThermMessageType>((message >> 28) & 7);
    return msg_type;
}

OpenThermMessageID getDataID(unsigned long frame)
{
    return (OpenThermMessageID)((frame >> 16) & 0xFF);
}

//===================[ Status Bit Query Helpers ]========================
//parsing responses - helper functions
// bit: description [ clear/0, set/1]
// 0: CH enable [ CH is disabled, CH is enabled]
// 1: DHW enable [ DHW is disabled, DHW is enabled]
// 2: Cooling enable [ Cooling is disabled, Cooling is enabled]
// 3: OTC active [OTC not active, OTC is active]
// 4: CH2 enable [CH2 is disabled, CH2 is enabled]
// 5: reserved
// 6: reserved
// 7: reserved

bool isCentralHeatingEnabled() {
	return OTcurrentSystemState.MasterStatus & 0x01;
}

bool isDomesticHotWaterEnabled() {
	return OTcurrentSystemState.MasterStatus & 0x02;
}

bool isCoolingEnabled() {
	return OTcurrentSystemState.MasterStatus & 0x04;
}

bool isOutsideTemperatureCompensationActive() {
	return OTcurrentSystemState.MasterStatus & 0x08;
}

bool isCentralHeating2enabled() {
	return OTcurrentSystemState.MasterStatus & 0x10;
}

//Slave
// bit: description [ clear/0, set/1]
// 0: fault indication [ no fault, fault ]
// 1: CH mode [CH not active, CH active]
// 2: DHW mode [ DHW not active, DHW active]
// 3: Flame status [ flame off, flame on ]
// 4: Cooling status [ cooling mode not active, cooling mode active ]
// 5: CH2 mode [CH2 not active, CH2 active]
// 6: diagnostic indication [no diagnostics, diagnostic event]
// 7: reserved

bool isFaultIndicator() {
	return OTcurrentSystemState.SlaveStatus & 0x01;
}

bool isCentralHeatingActive() {
	return OTcurrentSystemState.SlaveStatus & 0x02;
}

bool isDomesticHotWaterActive() {
	return OTcurrentSystemState.SlaveStatus & 0x04;
}

bool isFlameStatus() {
	return OTcurrentSystemState.SlaveStatus & 0x08;
}

bool isCoolingActive() {
	return OTcurrentSystemState.SlaveStatus & 0x10;
}

bool isCentralHeating2Active() {
	return OTcurrentSystemState.SlaveStatus & 0x20;
}

bool isDiagnosticIndicator() {
	return OTcurrentSystemState.SlaveStatus & 0x40;
}

  //bit: [clear/0, set/1]
  //0: Service request [service not req’d, service required]
  //1: Lockout-reset [ remote reset disabled, rr enabled]
  //2: Low water press [ no WP fault, water pressure fault]
  //3: Gas/flame fault [ no G/F fault, gas/flame fault ]
  //4: Air press fault [ no AP fault, air pressure fault ]
  //5: Water over-temp[ no OvT fault, over-temperat. Fault]
  //6: reserved
  //7: reserved

bool isServiceRequest() {
	return OTcurrentSystemState.ASFflags & 0x0100;
}

bool isLockoutReset() {
	return OTcurrentSystemState.ASFflags & 0x0200;
}

bool isLowWaterPressure() {
	return OTcurrentSystemState.ASFflags & 0x0400;
}

bool isGasFlameFault() {
	return OTcurrentSystemState.ASFflags & 0x0800;
}

bool isAirTemperature() {
	return OTcurrentSystemState.ASFflags & 0x1000;
}

bool isWaterOverTemperature() {
	return OTcurrentSystemState.ASFflags & 0x2000;
}

const char *byte_to_binary(int x)
{
    static char b[9];
    b[0] = '\0';

    int z;
    for (z = 128; z > 0; z >>= 1) {
        strlcat(b, ((x & z) == z) ? "1" : "0", sizeof(b));
    }

    return b;
}  //byte_to_binary


/*
  This determines if the value in the OpenTherm message is valid and can be used in the data object, MQTT or REST API.
  Rules are:
  - NOTE: is_value_valid does NOT reject gateway overrides by source. R and A frames are validated purely
    on message type below, so override frames stay valid for use on the source-separated MQTT topics.
    Excluding an override from the canonical/master value is done separately in is_value_valid_for_master_topic().
  - if the OT message is a READ message, and the received OT msg is being read and acknowledged, then the value is valid.
  - if the OT message is a WRITE message, and the received OT msg is being written (OT_WRITE_DATA) or
    write-acknowledged by the slave (OT_WRITE_ACK), then the value is valid. The slave's WRITE-ACK may contain a
    different (e.g., clamped) value than the master's WRITE-DATA request, so both are captured.
    This also enables source-separated MQTT topics: WRITE-DATA publishes to the thermostat source,
    WRITE-ACK publishes to the boiler source.
  - if the OT message is a READ/WRITE message, and receive OT msg is being read and acknowledged, written, or
    write-acknowledged by the slave (OT_WRITE_ACK), then the value is valid.
  - if the OT message is a status message (from Heating, HAVC or Solar), then the message is always valid.
*/
bool is_value_valid(OpenthermData_t OT, const OTlookup_t &OTlookup) {
  if (OT.skipthis) return false;
  if (isMsgIdReservedInActiveProfile(OT.id)) return false;
  bool _valid = false;
  _valid = _valid || (OTlookup.msgcmd==OT_READ && OT.type==OT_READ_ACK);
  _valid = _valid || (OTlookup.msgcmd==OT_WRITE && (OT.type==OT_WRITE_DATA || OT.type==OT_WRITE_ACK));
  _valid = _valid || (OTlookup.msgcmd==OT_RW && (OT.type==OT_READ_ACK || OT.type==OT_WRITE_DATA || OT.type==OT_WRITE_ACK));
  _valid = _valid || (OT.id==OT_Statusflags) || (OT.id==OT_StatusVH) || (OT.id==OT_SolarStorageMaster);;
  return _valid;
}

// ADR-066: Master-topic validity check. Mirrors is_value_valid but excludes
// WRITE-ACK for OT_WRITE / OT_RW messages.
//
// ADR-069 refines the canonical interpretation from "thermostat-side intent"
// to "boiler-side worldview" (= the value that was actually transmitted to
// the boiler, including any gateway override). Two additional gates implement
// that shift:
//   - OTGW_ANSWER_THERMOSTAT (A) frames are gateway-faked answers TO the
//     thermostat; they never reach the boiler-side. Suppress canonical for A.
//   - OTGW_THERMOSTAT (T) frames flagged bGatewaySubstituted=true did not
//     reach the boiler (R replaced them). Suppress canonical for those T's;
//     the corresponding R frame will populate canonical.
// B frames (boiler responses) always publish to canonical regardless of
// answer-substitution: B IS the boiler-side reality even when the gateway
// fakes a different answer to the thermostat.
//
// Source-separated subtopics still use the broader is_value_valid; routing
// across /thermostat vs /boiler is decided inside publishToSourceTopic() per
// the ADR-069 worldview rules.
//
// See ADR-066 + docs/api/MQTT-message-id-echo-audit.md for the per-MsgID
// Write-Ack classification rationale (preserved by this ADR).
bool is_value_valid_for_master_topic(OpenthermData_t OT, const OTlookup_t &OTlookup) {
  if (OT.skipthis) return false;
  if (isMsgIdReservedInActiveProfile(OT.id)) return false;
  // ADR-069/ADR-075 canonical = boiler-side worldview gates:
  // ADR-075: only an answer-override A (a genuine B owns canonical) is blocked. A proxy A
  // (no preceding B — e.g. MaxTSet/57) IS the boiler-side value and reaches canonical.
  if (OT.rsptype == OTGW_ANSWER_THERMOSTAT && OT.bAnswerOverride) return false;
  if (OT.rsptype == OTGW_THERMOSTAT && OT.bGatewaySubstituted) return false;
  bool _valid = false;
  _valid = _valid || (OTlookup.msgcmd==OT_READ && OT.type==OT_READ_ACK);
  _valid = _valid || (OTlookup.msgcmd==OT_WRITE && OT.type==OT_WRITE_DATA);
  _valid = _valid || (OTlookup.msgcmd==OT_RW && (OT.type==OT_READ_ACK || OT.type==OT_WRITE_DATA));
  _valid = _valid || (OT.id==OT_Statusflags) || (OT.id==OT_StatusVH) || (OT.id==OT_SolarStorageMaster);
  return _valid;
}

// ADR-066 (PS=1 amendment, TASK-483 ACs #8-#13): The PS=1 summary stream emits
// one value per MsgID, chosen by the PIC from its most recent observation.
// For OT_WRITE / OT_RW MsgIDs whose slave Write-Ack data byte is per-spec
// undefined (bSlaveEchoesValue=false in OTmap[]), the PIC may have captured
// either the meaningful Write-Data or the undefined Write-Ack byte; the PS=1
// stream cannot distinguish these at this layer. For those MsgIDs we suppress
// base-topic publication and state-write so the master-topic invariant holds
// across both the live OT-bus path and the PS=1 path. READ messages are
// always meaningful (slave's Read-Ack carries the value). Status-flag MsgIDs
// (Statusflags / StatusVH) are handled inside ot_flag8flag8 with their own
// per-MsgID switch and are not gated here.
static bool is_msgid_valid_for_master_topic_in_ps_summary(const OTlookup_t &lookup)
{
  if (lookup.msgcmd == OT_READ) return true;
  return lookup.bSlaveEchoesValue;
}

// =====================[ MQTT throttle helpers ]==================
#define CoreMQTTDebugTf(...) ({ if (state.debug.bMQTTGate) DebugTf(__VA_ARGS__); })

static char mqttPublishSourceTag(byte masterslave)
{
  return (masterslave == OT_MSGTYPE_REQUEST) ? 'M' : 'S';
}

static void logMQTTValueGateDecision(byte id,
                                     byte masterslave,
                                     uint8_t idx,
                                     uint16_t previousValue,
                                     uint16_t currentValue,
                                     bool firstSeen,
                                     bool valueChanged,
                                     bool intervalElapsed,
                                     uint16_t lastTime,
                                     uint16_t now,
                                     bool allowPublish,
                                     const __FlashStringHelper *reason)
{
  if (!state.debug.bMQTTGate) return;
  DebugTf(PSTR("MQTT gate id=%u src=%c slot=%u prev=0x%04X curr=0x%04X first=%s changed=%s interval=%s last=%u now=%u => %s [%S]\r\n"),
                  id,
                  mqttPublishSourceTag(masterslave),
                  idx,
                  previousValue,
                  currentValue,
                  CBOOLEAN(firstSeen),
                  CBOOLEAN(valueChanged),
                  CBOOLEAN(intervalElapsed),
                  lastTime,
                  now,
                  allowPublish ? "publish" : "skip",
                  reason);
}

static void logMQTTStatusBitDecision(uint8_t bitSlot,
                                     const char *topic,
                                     bool previousValue,
                                     bool currentValue,
                                     bool forcePublish,
                                     bool allowPublish)
{
  if (!state.debug.bMQTTGate) return;
  if (!allowPublish) return;  // skips are not interesting
  if ((!settings.mqtt.bOnChangePublishing || settings.mqtt.iInterval == 0) && previousValue == currentValue && !forcePublish) return;  // legacy always-publish: only log actual changes
  const char *reason = forcePublish                    ? "force"
                     : (previousValue != currentValue) ? "changed"
                     :                                   "first-seen";
  DebugTf(PSTR("MQTT bit[%u] %s %s->%s [%s]\r\n"),
                  bitSlot,
                  topic,
                  CBOOLEAN(previousValue),
                  CBOOLEAN(currentValue),
                  reason);
}

static bool shouldForceMasterStatusPublish()
{
  return mqttForceNextMasterStatusPublish;
}

static bool shouldForceSlaveStatusPublish()
{
  return mqttForceNextSlaveStatusPublish;
}

static bool shouldForceMasterStatusVHPublish()
{
  return mqttForceNextMasterStatusVHPublish;
}

static bool shouldForceSlaveStatusVHPublish()
{
  return mqttForceNextSlaveStatusVHPublish;
}

static bool hasTrackedTime(uint16_t trackedTime)
{
  return trackedTime != TRACKED_TIME_UNSEEN;
}

static uint16_t getPackedSlotTime(uint32_t packed)
{
  return static_cast<uint16_t>(packed & 0xFFFFU);
}

// ADR-081: on-change publishing is active when the flag is set AND a heartbeat
// interval is configured. Flag false (or interval 0) => legacy always-publish.
static bool mqttOnChangePublishingActive()
{
  return settings.mqtt.bOnChangePublishing && settings.mqtt.iInterval > 0;
}

static void setPackedSlot(uint8_t idx, uint16_t rawValue, uint16_t trackedNow)
{
  mqttlastsent[idx] = (static_cast<uint32_t>(rawValue) << 16) | trackedNow;
}

// Confirm pending throttle slot updates after successful MQTT publish.
// Called from sendMQTTData() on success so the slot is only marked
// "published" when the data actually reached the broker.
void confirmMQTTPublishSlot()
{
  if (!mqttPendingSlot.pending) return;
  if (mqttPendingSlot.isTimeOnly) {
    mqttlastsent[mqttPendingSlot.idx] =
      (mqttlastsent[mqttPendingSlot.idx] & 0xFFFF0000UL) |
      static_cast<uint32_t>(mqttPendingSlot.trackedTime);
  } else {
    setPackedSlot(mqttPendingSlot.idx, mqttPendingSlot.rawValue, mqttPendingSlot.trackedTime);
  }
  mqttPendingSlot.pending = false;
}

void confirmMQTTPublishBitSlot()
{
  if (!mqttPendingBitSlot.pending || !mqttPendingBitSlot.trackedSlots) return;
  mqttPendingBitSlot.trackedSlots[mqttPendingBitSlot.slot] = mqttPendingBitSlot.trackedTime;
  mqttPendingBitSlot.pending = false;
}

void confirmMQTTPublishByteSlot()
{
  if (!mqttPendingByteSlot.pending || !mqttPendingByteSlot.trackedSlots) return;
  mqttPendingByteSlot.trackedSlots[mqttPendingByteSlot.slot] = mqttPendingByteSlot.trackedTime;
  mqttPendingByteSlot.pending = false;
}

void requestMQTTRepublishAll()
{
  resetMqttTrackedState();
  requestMQTTStatusRepublish();
}

void requestMQTTStatusRepublish()
{
  mqttForceNextMasterStatusPublish = true;
  mqttForceNextSlaveStatusPublish = true;
  mqttForceNextMasterStatusVHPublish = true;
  mqttForceNextSlaveStatusVHPublish = true;
}

// shouldPublishMQTTForID - returns true if this OT slot's value should be
// published now (value changed OR interval elapsed). Takes explicit rawValue
// so the caller controls which value is compared — normal OT mode passes
// OTdata.value; PS=1 mode passes 0 to rely on interval-only gating. (ADR-006)
bool shouldPublishMQTTForID(byte id, byte masterslave, uint16_t rawValue) {
  if (id == OT_Statusflags || id == OT_StatusVH) {
    CoreMQTTDebugTf(PSTR("MQTT gate id=%u src=%c curr=0x%04X => publish [delegated to status-byte/bit gates]\r\n"),
                    id,
                    mqttPublishSourceTag(masterslave),
                    rawValue);
    return true; // status uses dedicated combined-byte and per-bit gates
  }
  // IDs 128-255 (manufacturer-specific/Remeha) wrap when offset +128, aliasing
  // with critical RESPONSE slots (Status flags, TSet…). Always publish to avoid
  // cross-slot throttle contamination. (ADR-006)
  if (id > 127) {
    CoreMQTTDebugTf(PSTR("MQTT gate id=%u src=%c prev=%s curr=0x%04X => publish [passthrough id>127]\r\n"),
                    id,
                    mqttPublishSourceTag(masterslave),
                    "untracked",
                    rawValue);
    return true;
  }
  uint8_t idx = 0;
  if (!tryGetTrackedSlotIndex(id, masterslave, idx)) return true;
  uint32_t packed = mqttlastsent[idx];
  const bool firstSeen = !hasTrackedTime(getPackedSlotTime(packed));
  uint16_t lastVal  = (uint16_t)(packed >> 16);             // bits 31-16: last published u16
  uint16_t lastTime = getPackedSlotTime(packed);            // bits 15-0: rolling seconds-since-boot
  uint16_t now      = currentTrackedSeconds();
  if (!mqttOnChangePublishingActive()) {
    logMQTTValueGateDecision(id, masterslave, idx, lastVal, rawValue, firstSeen, rawValue != lastVal, false, lastTime, now, true,
                             settings.mqtt.bOnChangePublishing ? F("interval=0") : F("on-change disabled"));
    return true;   // legacy: always publish
  }
  bool valueChanged    = (rawValue != lastVal);
  bool intervalElapsed = !firstSeen && (elapsedTrackedSeconds(now, lastTime) >= settings.mqtt.iInterval);
  const bool allowPublish = firstSeen || valueChanged || intervalElapsed;
  logMQTTValueGateDecision(id, masterslave, idx, lastVal, rawValue, firstSeen, valueChanged, intervalElapsed, lastTime, now, allowPublish,
                           allowPublish ? F("tracked update") : F("suppressed by interval"));
  if (allowPublish) {
    // Defer slot update until sendMQTTData confirms successful publish.
    // If publish fails, the slot retains its previous state so the value
    // will be retried on the next observation.
    mqttPendingSlot = {idx, rawValue, now, true, false};
    return true;
  }
  return false;
}

// shouldPublishMQTTForPSField - interval-only gate for PS=1 summary fields.
// PS=1 mode does not carry a raw OT uint16 (values are pre-decoded ASCII),
// so change-detection uses only the time dimension. Shares the mqttlastsent[]
// array with normal OT mode (response slot, masterslave=0) so both paths
// respect the same per-ID interval regardless of which mode is active. (ADR-006)
bool shouldPublishMQTTForPSField(byte id) {
  if (!mqttOnChangePublishingActive()) {
    CoreMQTTDebugTf(PSTR("MQTT gate PS id=%u => publish [%s]\r\n"),
                    id, settings.mqtt.bOnChangePublishing ? "interval=0" : "on-change disabled");
    return true;
  }
  if (id > 127) {
    CoreMQTTDebugTf(PSTR("MQTT gate PS id=%u => publish [passthrough id>127]\r\n"), id);
    return true;
  }
  if (id == OT_Statusflags || id == OT_StatusVH) {
    CoreMQTTDebugTf(PSTR("MQTT gate PS id=%u => publish [delegated to status-byte/bit gates]\r\n"), id);
    return true; // status uses dedicated combined-byte and per-bit gates
  }
  uint8_t idx = 0;
  if (!tryGetTrackedSlotIndex(id, 0, idx)) return true;
  uint16_t lastTime = getPackedSlotTime(mqttlastsent[idx]);
  const bool firstSeen = !hasTrackedTime(lastTime);
  uint16_t now      = currentTrackedSeconds();
  const bool intervalElapsed = !firstSeen && (elapsedTrackedSeconds(now, lastTime) >= settings.mqtt.iInterval);
  const bool allowPublish = firstSeen || intervalElapsed;
  CoreMQTTDebugTf(PSTR("MQTT gate PS id=%u slot=%u first=%s interval=%s last=%u now=%u => %s\r\n"),
                  id,
                  idx,
                  CBOOLEAN(firstSeen),
                  CBOOLEAN(intervalElapsed),
                  lastTime,
                  now,
                  allowPublish ? "publish" : "skip");
  if (allowPublish) {
    mqttPendingSlot = {idx, 0, now, true, true}; // isTimeOnly for PS=1
    return true;
  }
  return false;
}

// shouldPublishStatusBit - per-bit publish decision for OT_Statusflags.
// TASK-400: pure change-detection with a fixed 60-second heartbeat.
//   - forcePublish (boot reset-flag): publish once to establish state
//   - firstSeen (per-bit sentinel): publish the very first value per bit
//   - valueChanged: publish only when the bit actually flipped
//   - 60-second heartbeat (STATUS_HEARTBEAT_INTERVAL_SEC): republish if no
//     change for ≥60s, so HA has recent state after MQTT broker reconnect
// Behaviour change vs pre-TASK-400: previously settings.mqtt.iInterval
// governed the heartbeat AND iInterval==0 forced publish on every frame
// (causing 160 MQTT publishes/sec on Status frames). Status bits now use
// a dedicated 60s constant, independent of iInterval — other topic throttles
// continue to honour iInterval.
static bool shouldPublishTrackedStatusBit(uint16_t *trackedSlots, uint8_t bitSlot, bool newVal, bool prevVal, bool forcePublish) {
  mqttPendingBitSlot.pending = false; // discard unconfirmed pending from prior call
  const uint16_t lastTime = trackedSlots[bitSlot];
  const bool firstSeen = !hasTrackedTime(lastTime);
  const uint16_t now = currentTrackedSeconds();
  // Change-detect has absolute priority — bit-flips publish immediately.
  // Excludes firstSeen (handled below as a first-seen publish, not a "flip").
  const bool valueChanged = !firstSeen && (newVal != prevVal);
  if (valueChanged) {
    mqttPendingBitSlot = {trackedSlots, bitSlot, now, true};
    return true;
  }
  const bool intervalElapsed = !firstSeen
                             && (elapsedTrackedSeconds(now, lastTime) >= STATUS_HEARTBEAT_INTERVAL_SEC);
  if (firstSeen || forcePublish || intervalElapsed) {
    // ADR-076: per-slot heartbeat only. No global cross-slot spacing — that
    // was TASK-402's MQTT_GATED_PUBLISH_SPACING_MS and it starved the
    // per-bit slots when the combined byte won the token at every tick.
    mqttPendingBitSlot = {trackedSlots, bitSlot, now, true};
    return true;
  }
  return false;
}

bool shouldPublishStatusBit(uint8_t bitSlot, bool newVal, bool prevVal, bool forcePublish) {
  return shouldPublishTrackedStatusBit(mqttlastsentstatusbit, bitSlot, newVal, prevVal, forcePublish);
}

static bool shouldPublishStatusVHBit(uint8_t bitSlot, bool newVal, bool prevVal, bool forcePublish)
{
  return shouldPublishTrackedStatusBit(mqttlastsentstatusvhbit, bitSlot, newVal, prevVal, forcePublish);
}

// TASK-400: same rules as shouldPublishTrackedStatusBit — the status_master
// and status_slave combined-byte topics (and Status VH equivalents) also use
// the hardcoded 60-second heartbeat, independent of settings.mqtt.iInterval.
static bool shouldPublishTrackedStatusByte(uint16_t *trackedSlots, uint8_t byteSlot, uint8_t newVal, uint8_t prevVal, bool forcePublish)
{
  mqttPendingByteSlot.pending = false; // discard unconfirmed pending from prior call
  const uint16_t lastTime = trackedSlots[byteSlot];
  const bool firstSeen = !hasTrackedTime(lastTime);
  const uint16_t now = currentTrackedSeconds();
  // Change-detect priority — byte changed -> immediate publish.
  const bool valueChanged = !firstSeen && (newVal != prevVal);
  if (valueChanged) {
    mqttPendingByteSlot = {trackedSlots, byteSlot, now, true};
    return true;
  }
  const bool intervalElapsed = !firstSeen
                             && (elapsedTrackedSeconds(now, lastTime) >= STATUS_HEARTBEAT_INTERVAL_SEC);
  if (firstSeen || forcePublish || intervalElapsed) {
    // ADR-076: per-slot heartbeat only — see shouldPublishTrackedStatusBit()
    // for the rationale on removing the global rate-gate.
    mqttPendingByteSlot = {trackedSlots, byteSlot, now, true};
    return true;
  }
  return false;
}

static bool shouldPublishStatusByte(uint8_t byteSlot, uint8_t newVal, uint8_t prevVal, bool forcePublish)
{
  return shouldPublishTrackedStatusByte(mqttlastsentstatusbyte, byteSlot, newVal, prevVal, forcePublish);
}

static bool shouldPublishStatusVHByte(uint8_t byteSlot, uint8_t newVal, uint8_t prevVal, bool forcePublish)
{
  return shouldPublishTrackedStatusByte(mqttlastsentstatusvhbyte, byteSlot, newVal, prevVal, forcePublish);
}

// publishStatusBitMQTT - publish a status bit with per-bit change-detect + interval.
// Uses OTPublishGate (RAII) so the outer gate state is always restored even if
// publishMQTTOnOff() or any callee throws or early-returns. (ADR-006)
void publishStatusBitMQTT(uint8_t bitSlot, const char* topic, bool newVal, bool prevVal,
                          bool forcePublish, uint8_t previousBits, uint8_t currentBits) {
  const bool allowPublish = shouldPublishStatusBit(bitSlot, newVal, prevVal, forcePublish);
  logMQTTStatusBitDecision(bitSlot, topic, prevVal, newVal, forcePublish, allowPublish);
  OTPublishGate gate(allowPublish);
  if (allowPublish) incrementStatusBurstPublishCount();  // TASK-347: arm cooldown only for real sends
  // ADR-076: commit pending bit-slot only when sendMQTTData confirms success.
  // On any early-return (heap throttle, disconnect) discard the pending so an
  // unrelated downstream publish cannot silently commit it.
  if (publishMQTTOnOff(topic, newVal)) confirmMQTTPublishBitSlot();
  else                                 mqttPendingBitSlot.pending = false;
}

static void publishStatusVHBitMQTT(uint8_t bitSlot, const char* topic, bool newVal, bool prevVal,
                                   bool forcePublish, uint8_t previousBits, uint8_t currentBits)
{
  const bool allowPublish = shouldPublishStatusVHBit(bitSlot, newVal, prevVal, forcePublish);
  logMQTTStatusBitDecision(bitSlot, topic, prevVal, newVal, forcePublish, allowPublish);
  OTPublishGate gate(allowPublish);
  if (allowPublish) incrementStatusBurstPublishCount();  // TASK-354: arm cooldown only for real sends
  if (publishMQTTOnOff(topic, newVal)) confirmMQTTPublishBitSlot();
  else                                 mqttPendingBitSlot.pending = false;
}

// TASK-401: generic gate-wrapped publish helpers for non-Status fan-out
// (msgId 5 ASF, msgId 6 RBP, msgId 100 Remote Override). Reuse the Status
// gate (shouldPublishTrackedStatusBit/Byte) so heartbeat semantics match
// msgId 0. No status-burst cooldown here — that mechanism is scoped to the
// high-frequency msgId 0 flow and these sites publish an order of magnitude
// less often.
static void publishGatedBitMQTT(uint16_t *trackedSlots, uint8_t bitSlot,
                                const __FlashStringHelper *topic,
                                bool newVal, bool prevVal)
{
  const bool allowPublish = shouldPublishTrackedStatusBit(trackedSlots, bitSlot, newVal, prevVal, /*forcePublish=*/false);
  OTPublishGate gate(allowPublish);
  // ADR-076: commit pending only when sendMQTTData confirms success.
  if (publishMQTTOnOff(topic, newVal)) confirmMQTTPublishBitSlot();
  else                                 mqttPendingBitSlot.pending = false;
}

static void publishGatedByteMQTT(uint16_t *trackedSlots, uint8_t byteSlot,
                                 const __FlashStringHelper *topic, const char *payload,
                                 uint8_t newVal, uint8_t prevVal)
{
  const bool allowPublish = shouldPublishTrackedStatusByte(trackedSlots, byteSlot, newVal, prevVal, /*forcePublish=*/false);
  OTPublishGate gate(allowPublish);
  // ADR-076: commit pending only when sendMQTTData confirms success.
  if (sendMQTTData(topic, payload)) confirmMQTTPublishByteSlot();
  else                              mqttPendingByteSlot.pending = false;
}

// Overload for dynamically-built char* topics (e.g. "<msgid>_flag8").
static void publishGatedByteMQTT(uint16_t *trackedSlots, uint8_t byteSlot,
                                 const char *topic, const char *payload,
                                 uint8_t newVal, uint8_t prevVal)
{
  const bool allowPublish = shouldPublishTrackedStatusByte(trackedSlots, byteSlot, newVal, prevVal, /*forcePublish=*/false);
  OTPublishGate gate(allowPublish);
  if (sendMQTTData(topic, payload)) confirmMQTTPublishByteSlot();
  else                              mqttPendingByteSlot.pending = false;
}

static void copyBinaryByteString(uint8_t value, char *dest, size_t destSize)
{
  if (!dest || destSize == 0) return;
  strlcpy(dest, byte_to_binary(value), destSize);
}

static void buildStatusMasterText(uint8_t valueHB, char *statusText, size_t statusTextSize)
{
  if (!statusText || statusTextSize < 9) return;
  statusText[0] = ((valueHB & 0x01) ? 'C' : '-');
  statusText[1] = ((valueHB & 0x02) ? 'D' : '-');
  statusText[2] = ((valueHB & 0x04) ? 'C' : '-');
  statusText[3] = ((valueHB & 0x08) ? 'O' : '-');
  statusText[4] = ((valueHB & 0x10) ? '2' : '-');
  statusText[5] = ((valueHB & 0x20) ? 'S' : 'W');
  statusText[6] = ((valueHB & 0x40) ? 'B' : '-');
  statusText[7] = ((valueHB & 0x80) ? '.' : '-');
  statusText[8] = '\0';
}

static void buildStatusSlaveText(uint8_t valueLB, char *statusText, size_t statusTextSize)
{
  if (!statusText || statusTextSize < 9) return;
  statusText[0] = ((valueLB & 0x01) ? 'E' : '-');
  statusText[1] = ((valueLB & 0x02) ? 'C' : '-');
  statusText[2] = ((valueLB & 0x04) ? 'W' : '-');
  statusText[3] = ((valueLB & 0x08) ? 'F' : '-');
  statusText[4] = ((valueLB & 0x10) ? 'C' : '-');
  statusText[5] = ((valueLB & 0x20) ? '2' : '-');
  statusText[6] = ((valueLB & 0x40) ? 'D' : '-');
  statusText[7] = ((valueLB & 0x80) ? 'P' : '-');
  statusText[8] = '\0';
}

// GH #665 / TASK-938: HA-climate hvac_mode + hvac_action for a unified
// heat/cool/off thermostat entity. hvac_mode follows the MASTER enable bits
// (the thermostat's intent), hvac_action the SLAVE actual bits (what the
// appliance is doing). Mode is reflective: the thermostat owns heat/cool
// switching, the OTGW only mirrors it. Both report "off" when the thermostat
// is disconnected. Published on change, and on force (reconnect/interval).
static int8_t mqttLastHvacMode   = -1;  // -1 unset, 0 off, 1 heat, 2 cool
static int8_t mqttLastHvacAction = -1;  // -1 unset, 0 off, 1 idle, 2 heating, 3 cooling
// Heartbeat: a stable mode is otherwise only re-sent on a real change or an HA restart, so a
// consumer that missed the last publish stays stale indefinitely. Longer than the 60 s status
// heartbeat because these two are slow-moving intent, not per-cycle demand. (TASK-1060)
static constexpr uint16_t HVAC_HEARTBEAT_INTERVAL_SEC = 300;
static uint16_t mqttLastHvacModeSent   = TRACKED_TIME_UNSEEN;
static uint16_t mqttLastHvacActionSent = TRACKED_TIME_UNSEEN;

// True when the per-value heartbeat window has elapsed. Never true before the first send:
// an unset slot publishes because the value differs from the -1 sentinel, not on a timer.
static bool hvacHeartbeatDue(uint16_t lastSent)
{
  return hasTrackedTime(lastSent)
      && (elapsedTrackedSeconds(currentTrackedSeconds(), lastSent) >= HVAC_HEARTBEAT_INTERVAL_SEC);
}

static void publishHvacMode(bool forcePublish)
{
  // mode is the thermostat's standing intent, not its momentary demand: a
  // connected heating thermostat stays "heat" even while satisfied/idle (gas
  // boilers clear ch_enable between calls — validated against George's idle
  // 1.7.0-beta.34 capture). Only the master's cooling_enable bit flips it to
  // "cool"; "off" is reserved for a disconnected thermostat. (GH #665)
  const uint8_t hb = OTcurrentSystemState.MasterStatus;
  const int8_t mode = !state.otgw.bThermostatState ? 0   // off when no thermostat
                    : (hb & 0x04)                  ? 2   // cooling_enable -> cool
                    :                                1;  // connected, not cooling -> heat
  if (forcePublish || mode != mqttLastHvacMode || hvacHeartbeatDue(mqttLastHvacModeSent)) {
    // ADR-076: latch the cache only when the send landed. forcePublish is one-shot and the
    // caller already cleared it, so latching a dropped send would strand hvac_mode until the
    // mode genuinely changes. Fall back to the unset sentinel instead, so the next frame retries.
    // The heartbeat stamp moves only on a confirmed send for the same reason: a dropped publish
    // must retry on the next frame, not restart the 5-minute window. (TASK-1060)
    if (sendMQTTData("hvac_mode", mode == 2 ? "cool" : mode == 1 ? "heat" : "off")) {
      mqttLastHvacMode     = mode;
      mqttLastHvacModeSent = currentTrackedSeconds();
    } else {
      mqttLastHvacMode = -1;
    }
  }
}

static void publishHvacAction(bool forcePublish)
{
  const uint8_t lb = OTcurrentSystemState.SlaveStatus;
  const int8_t action = !state.otgw.bThermostatState ? 0   // off when no thermostat
                      : (lb & 0x10)                  ? 3   // cooling        -> cooling
                      : (lb & 0x02)                  ? 2   // centralheating -> heating
                      :                                1;  // else           -> idle
  if (forcePublish || action != mqttLastHvacAction || hvacHeartbeatDue(mqttLastHvacActionSent)) {
    // ADR-076: see publishHvacMode — latch only on a confirmed send, else reset to unset so
    // the next frame retries rather than stranding hvac_action on a one-shot force. The
    // heartbeat stamp follows the same rule. (TASK-1060)
    if (sendMQTTData("hvac_action",
                     action == 3 ? "cooling" : action == 2 ? "heating" : action == 1 ? "idle" : "off")) {
      mqttLastHvacAction     = action;
      mqttLastHvacActionSent = currentTrackedSeconds();
    } else {
      mqttLastHvacAction = -1;
    }
  }
}

static void publishMasterStatusState(uint8_t valueHB, const char *statusText)
{
  const uint8_t previousStatus = OTcurrentSystemState.MasterStatus;
  const bool forcePublish = shouldForceMasterStatusPublish();
  const bool publishCombined = shouldPublishStatusByte(0, valueHB, previousStatus, forcePublish);
  if (state.debug.bMQTTGate) {
    const bool logWorthy = forcePublish || (valueHB != previousStatus) || mqttOnChangePublishingActive();
    if (logWorthy) {
      char previousBitsText[9] {0};
      char currentBitsText[9] {0};
      copyBinaryByteString(previousStatus, previousBitsText, sizeof(previousBitsText));
      copyBinaryByteString(valueHB, currentBitsText, sizeof(currentBitsText));
      const char *reason = forcePublish                ? "force"
                         : (valueHB != previousStatus) ? "changed"
                         : publishCombined             ? "interval"
                         :                              "no-change";
      DebugTf(PSTR("MQTT gate status_master 0x%02X[%s]->0x%02X[%s] => %s[%s]\r\n"),
              previousStatus, previousBitsText, valueHB, currentBitsText,
              publishCombined ? "publish" : "skip", reason);
    }
  }
  OTcurrentSystemState.MasterStatus = valueHB;
  mqttForceNextMasterStatusPublish = false;
  // Suppress MQTT discovery drip during this sub-topic fanout (TASK-342)
  // and arm post-burst cooldown on real sends (TASK-347).
  beginStatusBurst();
  {
    OTPublishGate gate(publishCombined);
    if (publishCombined) incrementStatusBurstPublishCount();
    // ADR-076: commit pending byte-slot only when sendMQTTData confirms success.
    if (sendMQTTData("status_master", statusText)) confirmMQTTPublishByteSlot();
    else                                           mqttPendingByteSlot.pending = false;
  }
  publishStatusBitMQTT(0, "ch_enable",        (valueHB & 0x01), (previousStatus & 0x01), forcePublish, previousStatus, valueHB);
  publishStatusBitMQTT(1, "dhw_enable",       (valueHB & 0x02), (previousStatus & 0x02), forcePublish, previousStatus, valueHB);
  publishStatusBitMQTT(2, "cooling_enable",   (valueHB & 0x04), (previousStatus & 0x04), forcePublish, previousStatus, valueHB);
  publishStatusBitMQTT(3, "otc_active",       (valueHB & 0x08), (previousStatus & 0x08), forcePublish, previousStatus, valueHB);
  publishStatusBitMQTT(4, "ch2_enable",       (valueHB & 0x10), (previousStatus & 0x10), forcePublish, previousStatus, valueHB);
  publishStatusBitMQTT(5, "summerwintertime", (valueHB & 0x20), (previousStatus & 0x20), forcePublish, previousStatus, valueHB);
  publishStatusBitMQTT(6, "dhw_blocking",     (valueHB & 0x40), (previousStatus & 0x40), forcePublish, previousStatus, valueHB);
  publishHvacMode(forcePublish);   // GH #665: HA-climate hvac_mode from the master enable bits
  endStatusBurst();
}

static void publishSlaveStatusState(uint8_t valueLB, const char *statusText)
{
  const uint8_t previousStatus = OTcurrentSystemState.SlaveStatus;
  const bool forcePublish = shouldForceSlaveStatusPublish();
  const bool publishCombined = shouldPublishStatusByte(1, valueLB, previousStatus, forcePublish);
  if (state.debug.bMQTTGate) {
    const bool logWorthy = forcePublish || (valueLB != previousStatus) || mqttOnChangePublishingActive();
    if (logWorthy) {
      char previousBitsText[9] {0};
      char currentBitsText[9] {0};
      copyBinaryByteString(previousStatus, previousBitsText, sizeof(previousBitsText));
      copyBinaryByteString(valueLB, currentBitsText, sizeof(currentBitsText));
      const char *reason = forcePublish                ? "force"
                         : (valueLB != previousStatus) ? "changed"
                         : publishCombined             ? "interval"
                         :                              "no-change";
      DebugTf(PSTR("MQTT gate status_slave 0x%02X[%s]->0x%02X[%s] => %s[%s]\r\n"),
              previousStatus, previousBitsText, valueLB, currentBitsText,
              publishCombined ? "publish" : "skip", reason);
    }
  }
  OTcurrentSystemState.SlaveStatus = valueLB;
  mqttForceNextSlaveStatusPublish = false;
  // Suppress MQTT discovery drip during this sub-topic fanout (TASK-342)
  // and arm post-burst cooldown on real sends (TASK-347).
  beginStatusBurst();
  {
    OTPublishGate gate(publishCombined);
    if (publishCombined) incrementStatusBurstPublishCount();
    // ADR-076: commit pending byte-slot only when sendMQTTData confirms success.
    if (sendMQTTData("status_slave", statusText)) confirmMQTTPublishByteSlot();
    else                                          mqttPendingByteSlot.pending = false;
  }
  publishStatusBitMQTT(8,  "fault",                (valueLB & 0x01), (previousStatus & 0x01), forcePublish, previousStatus, valueLB);
  publishStatusBitMQTT(9,  "centralheating",       (valueLB & 0x02), (previousStatus & 0x02), forcePublish, previousStatus, valueLB);
  publishStatusBitMQTT(10, "domestichotwater",     (valueLB & 0x04), (previousStatus & 0x04), forcePublish, previousStatus, valueLB);
  publishStatusBitMQTT(11, "flame",                (valueLB & 0x08), (previousStatus & 0x08), forcePublish, previousStatus, valueLB);
  publishStatusBitMQTT(12, "cooling",              (valueLB & 0x10), (previousStatus & 0x10), forcePublish, previousStatus, valueLB);
  publishStatusBitMQTT(13, "centralheating2",      (valueLB & 0x20), (previousStatus & 0x20), forcePublish, previousStatus, valueLB);
  publishStatusBitMQTT(14, "diagnostic_indicator", (valueLB & 0x40), (previousStatus & 0x40), forcePublish, previousStatus, valueLB);
  publishStatusBitMQTT(15, "electric_production",  (valueLB & 0x80), (previousStatus & 0x80), forcePublish, previousStatus, valueLB);
  publishHvacAction(forcePublish);   // GH #665: HA-climate hvac_action from the slave actual bits
  endStatusBurst();
}

static uint16_t publishCombinedStatusState(uint8_t valueHB, uint8_t valueLB)
{
  char masterStatus[9] {0};
  char slaveStatus[9] {0};
  buildStatusMasterText(valueHB, masterStatus, sizeof(masterStatus));
  buildStatusSlaveText(valueLB, slaveStatus, sizeof(slaveStatus));
  // Status-burst quiesce is inside publishMasterStatusState/publishSlaveStatusState
  // so the individual-side callers (lines 1871 and 1899 of this file) also benefit.
  publishMasterStatusState(valueHB, masterStatus);
  publishSlaveStatusState(valueLB, slaveStatus);
  return (OTcurrentSystemState.MasterStatus << 8) | OTcurrentSystemState.SlaveStatus;
}

static void buildStatusVHMasterText(uint8_t valueHB, char *statusText, size_t statusTextSize)
{
  if (!statusText || statusTextSize < 9) return;
  statusText[0] = ((valueHB & 0x01) ? 'V' : '-');
  statusText[1] = ((valueHB & 0x02) ? 'P' : '-');
  statusText[2] = ((valueHB & 0x04) ? 'M' : '-');
  statusText[3] = ((valueHB & 0x08) ? 'F' : '-');
  statusText[4] = ((valueHB & 0x10) ? '.' : '-');
  statusText[5] = ((valueHB & 0x20) ? '.' : '-');
  statusText[6] = ((valueHB & 0x40) ? '.' : '-');
  statusText[7] = ((valueHB & 0x80) ? '.' : '-');
  statusText[8] = '\0';
}

static void buildStatusVHSlaveText(uint8_t valueLB, char *statusText, size_t statusTextSize)
{
  if (!statusText || statusTextSize < 9) return;
  statusText[0] = ((valueLB & 0x01) ? 'F' : '-');
  statusText[1] = ((valueLB & 0x02) ? 'V' : '-');
  statusText[2] = ((valueLB & 0x04) ? 'P' : '-');
  statusText[3] = ((valueLB & 0x08) ? 'A' : '-');
  statusText[4] = ((valueLB & 0x10) ? 'F' : '-');
  statusText[5] = ((valueLB & 0x20) ? '.' : '-');
  statusText[6] = ((valueLB & 0x40) ? 'D' : '-');
  statusText[7] = ((valueLB & 0x80) ? '.' : '-');
  statusText[8] = '\0';
}

static void publishMasterStatusVHState(uint8_t valueHB, const char *statusText)
{
  const uint8_t previousStatus = OTcurrentSystemState.MasterStatusVH;
  const bool forcePublish = shouldForceMasterStatusVHPublish();
  const bool publishCombined = shouldPublishStatusVHByte(0, valueHB, previousStatus, forcePublish);
  if (state.debug.bMQTTGate) {
    const bool logWorthy = forcePublish || (valueHB != previousStatus) || mqttOnChangePublishingActive();
    if (logWorthy) {
      char previousBitsText[9] {0};
      char currentBitsText[9] {0};
      copyBinaryByteString(previousStatus, previousBitsText, sizeof(previousBitsText));
      copyBinaryByteString(valueHB, currentBitsText, sizeof(currentBitsText));
      const char *reason = forcePublish                ? "force"
                         : (valueHB != previousStatus) ? "changed"
                         : publishCombined             ? "interval"
                         :                              "no-change";
      DebugTf(PSTR("MQTT gate status_vh_master 0x%02X[%s]->0x%02X[%s] => %s[%s]\r\n"),
              previousStatus, previousBitsText, valueHB, currentBitsText,
              publishCombined ? "publish" : "skip", reason);
    }
  }
  OTcurrentSystemState.MasterStatusVH = valueHB;
  mqttForceNextMasterStatusVHPublish = false;
  // Suppress MQTT discovery drip during this sub-topic fanout (TASK-342/354)
  // and arm post-burst cooldown on real sends (TASK-347/354).
  beginStatusBurst();
  {
    OTPublishGate gate(publishCombined);
    if (publishCombined) incrementStatusBurstPublishCount();
    // ADR-076: commit pending byte-slot only when sendMQTTData confirms success.
    if (sendMQTTData(F("status_vh_master"), statusText)) confirmMQTTPublishByteSlot();
    else                                                 mqttPendingByteSlot.pending = false;
  }
  publishStatusVHBitMQTT(0, "vh_ventilation_enabled",    (valueHB & 0x01), (previousStatus & 0x01), forcePublish, previousStatus, valueHB);
  publishStatusVHBitMQTT(1, "vh_bypass_position",        (valueHB & 0x02), (previousStatus & 0x02), forcePublish, previousStatus, valueHB);
  publishStatusVHBitMQTT(2, "vh_bypass_mode",            (valueHB & 0x04), (previousStatus & 0x04), forcePublish, previousStatus, valueHB);
  publishStatusVHBitMQTT(3, "vh_free_ventilation_mode", (valueHB & 0x08), (previousStatus & 0x08), forcePublish, previousStatus, valueHB);
  endStatusBurst();
}

static void publishSlaveStatusVHState(uint8_t valueLB, const char *statusText)
{
  const uint8_t previousStatus = OTcurrentSystemState.SlaveStatusVH;
  const bool forcePublish = shouldForceSlaveStatusVHPublish();
  const bool publishCombined = shouldPublishStatusVHByte(1, valueLB, previousStatus, forcePublish);
  if (state.debug.bMQTTGate) {
    const bool logWorthy = forcePublish || (valueLB != previousStatus) || mqttOnChangePublishingActive();
    if (logWorthy) {
      char previousBitsText[9] {0};
      char currentBitsText[9] {0};
      copyBinaryByteString(previousStatus, previousBitsText, sizeof(previousBitsText));
      copyBinaryByteString(valueLB, currentBitsText, sizeof(currentBitsText));
      const char *reason = forcePublish                ? "force"
                         : (valueLB != previousStatus) ? "changed"
                         : publishCombined             ? "interval"
                         :                              "no-change";
      DebugTf(PSTR("MQTT gate status_vh_slave 0x%02X[%s]->0x%02X[%s] => %s[%s]\r\n"),
              previousStatus, previousBitsText, valueLB, currentBitsText,
              publishCombined ? "publish" : "skip", reason);
    }
  }
  OTcurrentSystemState.SlaveStatusVH = valueLB;
  mqttForceNextSlaveStatusVHPublish = false;
  // Suppress MQTT discovery drip during this sub-topic fanout (TASK-342/354)
  // and arm post-burst cooldown on real sends (TASK-347/354).
  beginStatusBurst();
  {
    OTPublishGate gate(publishCombined);
    if (publishCombined) incrementStatusBurstPublishCount();
    // ADR-076: commit pending byte-slot only when sendMQTTData confirms success.
    if (sendMQTTData(F("status_vh_slave"), statusText)) confirmMQTTPublishByteSlot();
    else                                                mqttPendingByteSlot.pending = false;
  }
  // Slave bits live in slots 8-15, per the mqttlastsentstatusvhbit[] contract and
  // matching the OT_Statusflags fan-out. They previously reused the master's slots
  // 0-4, so the master fan-out stamped those slots microseconds earlier and the
  // slave bits' 60s heartbeat never elapsed: vh_fault, vh_ventilation_mode,
  // vh_bypass_status and vh_bypass_automatic_status only ever published on
  // first-seen or on a force. Slots 4 and 6 had no master counterpart, which is
  // why those two alone kept heartbeating. (TASK-1066)
  publishStatusVHBitMQTT(8,  "vh_fault",                   (valueLB & 0x01), (previousStatus & 0x01), forcePublish, previousStatus, valueLB);
  publishStatusVHBitMQTT(9,  "vh_ventilation_mode",        (valueLB & 0x02), (previousStatus & 0x02), forcePublish, previousStatus, valueLB);
  publishStatusVHBitMQTT(10, "vh_bypass_status",           (valueLB & 0x04), (previousStatus & 0x04), forcePublish, previousStatus, valueLB);
  publishStatusVHBitMQTT(11, "vh_bypass_automatic_status", (valueLB & 0x08), (previousStatus & 0x08), forcePublish, previousStatus, valueLB);
  publishStatusVHBitMQTT(12, "vh_free_ventliation_status", (valueLB & 0x10), (previousStatus & 0x10), forcePublish, previousStatus, valueLB);
  publishStatusVHBitMQTT(14, "vh_diagnostic_indicator",    (valueLB & 0x40), (previousStatus & 0x40), forcePublish, previousStatus, valueLB);
  endStatusBurst();
}

static uint16_t publishCombinedStatusVHState(uint8_t valueHB, uint8_t valueLB)
{
  char masterStatus[9] {0};
  char slaveStatus[9] {0};
  buildStatusVHMasterText(valueHB, masterStatus, sizeof(masterStatus));
  buildStatusVHSlaveText(valueLB, slaveStatus, sizeof(slaveStatus));
  publishMasterStatusVHState(valueHB, masterStatus);
  publishSlaveStatusVHState(valueLB, slaveStatus);
  return (OTcurrentSystemState.MasterStatusVH << 8) | OTcurrentSystemState.SlaveStatusVH;
}

// TASK-401: gated RBP publish. `prevTransfer` and `prevReadWrite` come from the
// previously stored OTcurrentSystemState.RBPflags (HB<<8 | LB) so the gate can
// compute per-bit change vs last frame. First-seen + change-only + 60s heartbeat.
static uint16_t publishRBPFlagsState(uint8_t transferEnableFlags, uint8_t readWriteFlags,
                                     uint8_t prevTransfer, uint8_t prevReadWrite)
{
  char transferEnableText[9] {0};
  char readWriteText[9] {0};
  copyBinaryByteString(transferEnableFlags, transferEnableText, sizeof(transferEnableText));
  copyBinaryByteString(readWriteFlags, readWriteText, sizeof(readWriteText));

  publishGatedByteMQTT(mqttlastsentRBPbyte, 0, F("RBP_flags_transfer_enable"), transferEnableText,
                       transferEnableFlags, prevTransfer);
  publishGatedByteMQTT(mqttlastsentRBPbyte, 1, F("RBP_flags_read_write"), readWriteText,
                       readWriteFlags, prevReadWrite);
  publishGatedBitMQTT(mqttlastsentRBPbit, 0, F("rbp_dhw_setpoint"),
                      (transferEnableFlags & 0x01), (prevTransfer & 0x01));
  publishGatedBitMQTT(mqttlastsentRBPbit, 1, F("rbp_max_ch_setpoint"),
                      (transferEnableFlags & 0x02), (prevTransfer & 0x02));
  publishGatedBitMQTT(mqttlastsentRBPbit, 2, F("rbp_rw_dhw_setpoint"),
                      (readWriteFlags & 0x01), (prevReadWrite & 0x01));
  publishGatedBitMQTT(mqttlastsentRBPbit, 3, F("rbp_rw_max_ch_setpoint"),
                      (readWriteFlags & 0x02), (prevReadWrite & 0x02));

  return ((uint16_t)transferEnableFlags << 8) | readWriteFlags;
}

//===================[ RBP flags republish (TASK-3476, GH #712) ]=========
/*
  Most thermostats read ID 6 (RBP flags) only around boot. Its values go out first-seen when that
  frame arrives, which is before the JIT discovery config for ID 6 is published (the drip runs
  later), and after a Home Assistant restart the republish waits for bus traffic that never comes
  for ID 6. HA then shows the rbp_* entities as unknown until the next boot. The cached value is
  therefore published again a few seconds after the ID 6 config went out and after HA comes back
  online, through the normal gates with the slots reset (first-seen).
*/
static bool     sRBPflagsKnown        = false;  // a valid ID 6 value is held in OTcurrentSystemState.RBPflags
static bool     sRBPrepublishArmed    = false;
static uint32_t sRBPrepublishAtMs     = 0;

void scheduleRBPFlagsRepublish(uint32_t delayMs)
{
  if (!sRBPflagsKnown) return;
  sRBPrepublishAtMs  = millis() + delayMs;
  sRBPrepublishArmed = true;
}

void serviceRBPFlagsRepublish()
{
  if (!sRBPrepublishArmed || (int32_t)(millis() - sRBPrepublishAtMs) < 0) return;
  sRBPrepublishArmed = false;
  if (!sRBPflagsKnown || !state.mqtt.bConnected) return;
  for (uint8_t i = 0; i < 4; i++) mqttlastsentRBPbit[i] = TRACKED_TIME_UNSEEN;
  mqttlastsentRBPbyte[0] = TRACKED_TIME_UNSEEN;
  mqttlastsentRBPbyte[1] = TRACKED_TIME_UNSEEN;
  const uint16_t v  = OTcurrentSystemState.RBPflags;
  const uint8_t  hb = (uint8_t)(v >> 8);
  const uint8_t  lb = (uint8_t)(v & 0xFF);
  publishRBPFlagsState(hb, lb, hb, lb);
}

//===================[ OT Message Field Formatters ]=========

void print_f88(float& value)
{
  //function to print data
  float _value = roundf(OTdata.f88()*100.0f) / 100.0f; // round float 2 digits, like this: x.xx
  // AddLog("%s = %3.2f %s", OTlookupitem.label, _value , OTlookupitem.unit);
  char _msg[15] {0};
  dtostrf(_value, 3, 2, _msg);

  // ADR-066/069/075: gate log decode + state write on master-topic validity. The protocol
  // event stays visible (timestamp/source/msgid/type/indicator are added in processOT);
  // suppressed from the log value + REST/canonical state are the per-spec-undefined Write-Ack
  // data byte AND gateway-substituted (T) / answer-override (A) frames (boiler-side worldview).
  const bool validForMaster = is_value_valid_for_master_topic(OTdata, OTlookupitem);
  if (validForMaster) {
    AddLogf("%s = %s %s", OTlookupitem.label, _msg, OTlookupitem.unit);
  } else {
    AddLogf("%s", OTlookupitem.label);
  }

  // ADR-082: additive capture of gateway overrides the worldview gate drops.
  // All 9 numeric override-capable ids are ot_f88, so this is the only capture site.
  // Gated ONLY on the two explicit override flag combinations (not !validForMaster,
  // which is also false for non-override reasons). Pure RAM write — no publish here.
  if (OTdata.rsptype == OTGW_ANSWER_THERMOSTAT && OTdata.bAnswerOverride) {
    recordOTOverride(OTdata.id, OVERRIDE_KIND_ANSWER, _value);
  } else if (OTdata.rsptype == OTGW_THERMOSTAT && OTdata.bGatewaySubstituted) {
    recordOTOverride(OTdata.id, OVERRIDE_KIND_SUBSTITUTED, _value);
  }

  //SendMQTT
  if (is_value_valid(OTdata, OTlookupitem)){
    char topic[OT_TOPIC_LEN]; strlcpy(topic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(topic));  // copy scratch ptr to local (OTmap now PROGMEM-backed; defends if feedWatchDog ever yields)
    if (validForMaster) sendMQTTData(topic, _msg);
    publishToSourceTopic(topic, _msg, OTdata.rsptype);
    if (validForMaster) {
      value = _value;
      // TASK-1091: MsgID 19 (DHWFlowRate) also feeds the cumulative water meter.
      // Literal id, not OT_DHWFlowRate: OpenThermMessageID is a dense enum and
      // its values do not equal the OpenTherm message ids.
      if (OTdata.id == 19) updateDHWWaterMeter(_value, millis());
    }
  }
}


void print_s16(int16_t& value)
{
  int16_t _value = OTdata.s16();
  // AddLogf("%s = %5d %s", OTlookupitem.label, _value, OTlookupitem.unit);
  //Build string for MQTT
  char _msg[15] {0};
  itoa(_value, _msg, 10);

  // ADR-066: gate log decode + state write on master-topic validity (see print_f88).
  const bool validForMaster = is_value_valid_for_master_topic(OTdata, OTlookupitem);
  if (validForMaster) {
    AddLogf("%s = %s %s", OTlookupitem.label, _msg, OTlookupitem.unit);
  } else {
    AddLogf("%s", OTlookupitem.label);
  }

  //SendMQTT
  if (is_value_valid(OTdata, OTlookupitem)){
    char topic[OT_TOPIC_LEN]; strlcpy(topic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(topic));  // copy scratch ptr to local (OTmap now PROGMEM-backed; defends if feedWatchDog ever yields)
    if (validForMaster) sendMQTTData(topic, _msg);
    publishToSourceTopic(topic, _msg, OTdata.rsptype);
    if (validForMaster) value = _value;
  }
}

void print_s8s8(uint16_t& value)
{
  // ADR-066: gate log decode + state write on master-topic validity (see print_f88).
  const bool validForMaster = is_value_valid_for_master_topic(OTdata, OTlookupitem);
  if (validForMaster) {
    AddLogf("%s = %3d / %3d %s", OTlookupitem.label, (int8_t)OTdata.valueHB, (int8_t)OTdata.valueLB, OTlookupitem.unit);
  } else {
    AddLogf("%s", OTlookupitem.label);
  }

  //Build string for MQTT
  char _msg[15] {0};
  otTopic[0] = '\0';
  itoa((int8_t)OTdata.valueHB, _msg, 10);
  strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
  strlcat(otTopic, "_value_hb", sizeof(otTopic));
  //AddLogf("%s = %s %s", OTlookupitem.label, _msg, OTlookupitem.unit);
  const bool _valid = is_value_valid(OTdata, OTlookupitem);
  if (_valid){
    if (validForMaster) sendMQTTData(otTopic, _msg);
    publishToSourceTopic(otTopic, _msg, OTdata.rsptype);
  }
  //Build string for MQTT
  itoa((int8_t)OTdata.valueLB, _msg, 10);
  strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
  strlcat(otTopic, "_value_lb", sizeof(otTopic));
  //AddLogf("%s = %s %s", OTlookupitem.label, _msg, OTlookupitem.unit);
  if (_valid){
    if (validForMaster) sendMQTTData(otTopic, _msg);
    publishToSourceTopic(otTopic, _msg, OTdata.rsptype);
    if (validForMaster) value = OTdata.u16();
  }
}

void print_u16(uint16_t& value)
{
  uint16_t _value = OTdata.u16();
  //Build string for MQTT
  char _msg[15] {0};
  utoa(_value, _msg, 10);

  // ADR-066: gate log decode + state write on master-topic validity (see print_f88).
  const bool validForMaster = is_value_valid_for_master_topic(OTdata, OTlookupitem);
  if (validForMaster) {
    AddLogf("%s = %s %s", OTlookupitem.label, _msg, OTlookupitem.unit);
  } else {
    AddLogf("%s", OTlookupitem.label);
  }

  //SendMQTT
  if (is_value_valid(OTdata, OTlookupitem)){
    char topic[OT_TOPIC_LEN]; strlcpy(topic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(topic));  // copy scratch ptr to local (OTmap now PROGMEM-backed; defends if feedWatchDog ever yields)
    if (validForMaster) sendMQTTData(topic, _msg);
    publishToSourceTopic(topic, _msg, OTdata.rsptype);
    if (validForMaster) value = _value;
  }
}

void print_status(uint16_t& value)
{
  char _flag8_master[9] {0};
  char _flag8_slave[9] {0};
  
  if (OTdata.masterslave == 0) {
    // Parse master bits
    //bit: [clear/0, set/1]
    //  0: CH enable [ CH is disabled, CH is enabled]
    //  1: DHW enable [ DHW is disabled, DHW is enabled]
    //  2: Cooling enable [ Cooling is disabled, Cooling is enabled]]
    //  3: OTC active [OTC not active, OTC is active]
    //  4: CH2 enable [CH2 is disabled, CH2 is enabled]
    //  5: Summer/winter mode [Summertime, Wintertime]
    //  6: DHW blocking [ DHW not blocking, DHW blocking ]
    //  7: reserved
    _flag8_master[0] = (((OTdata.valueHB) & 0x01) ? 'C' : '-');
    _flag8_master[1] = (((OTdata.valueHB) & 0x02) ? 'D' : '-');
    _flag8_master[2] = (((OTdata.valueHB) & 0x04) ? 'C' : '-'); 
    _flag8_master[3] = (((OTdata.valueHB) & 0x08) ? 'O' : '-');
    _flag8_master[4] = (((OTdata.valueHB) & 0x10) ? '2' : '-'); 
    _flag8_master[5] = (((OTdata.valueHB) & 0x20) ? 'S' : 'W'); 
    _flag8_master[6] = (((OTdata.valueHB) & 0x40) ? 'B' : '-'); 
    _flag8_master[7] = (((OTdata.valueHB) & 0x80) ? '.' : '-');
    _flag8_master[8] = '\0';

    AddLog(" ");
    AddLog(OTlookupitem.label);
    AddLogf(" = Master [%s]", _flag8_master);

    //Master Status — ADR-069 boiler-side worldview: suppress canonical for
    //gateway-substituted T-frames so the HW override is reflected in dhw_enable.
    if (is_value_valid_for_master_topic(OTdata, OTlookupitem)){
      publishMasterStatusState(OTdata.valueHB, _flag8_master);
    }
  } else {
    // Parse slave bits
    //  0: fault indication [ no fault, fault ]
    //  1: CH mode [CH not active, CH active]
    //  2: DHW mode [ DHW not active, DHW active]
    //  3: Flame status [ flame off, flame on ]
    //  4: Cooling status [ cooling mode not active, cooling mode active ]
    //  5: CH2 mode [CH2 not active, CH2 active]
    //  6: diagnostic indication [no diagnostics, diagnostic event]
    //  7: Electricity production [no electric production, electric production]
    _flag8_slave[0] = (((OTdata.valueLB) & 0x01) ? 'E' : '-');
    _flag8_slave[1] = (((OTdata.valueLB) & 0x02) ? 'C' : '-'); 
    _flag8_slave[2] = (((OTdata.valueLB) & 0x04) ? 'W' : '-'); 
    _flag8_slave[3] = (((OTdata.valueLB) & 0x08) ? 'F' : '-'); 
    _flag8_slave[4] = (((OTdata.valueLB) & 0x10) ? 'C' : '-'); 
    _flag8_slave[5] = (((OTdata.valueLB) & 0x20) ? '2' : '-'); 
    _flag8_slave[6] = (((OTdata.valueLB) & 0x40) ? 'D' : '-'); 
    _flag8_slave[7] = (((OTdata.valueLB) & 0x80) ? 'P' : '-');
    _flag8_slave[8] = '\0';

    AddLog(" ");
    AddLog(OTlookupitem.label);
    AddLogf(" = Slave  [%s]", _flag8_slave);
    
    //Slave Status — ADR-069 boiler-side worldview: suppress canonical for
    //gateway-faked A-frames so the boiler's true DHW mode is what we publish.
    if (is_value_valid_for_master_topic(OTdata, OTlookupitem)){
      publishSlaveStatusState(OTdata.valueLB, _flag8_slave);
    }
  }

  if (is_value_valid_for_master_topic(OTdata, OTlookupitem)){
    // AddLogf("Status u16 [%04x] _value [%04x] hb [%02x] lb [%02x]", OTdata.u16(), _value, OTdata.valueHB, OTdata.valueLB);
    value = (OTcurrentSystemState.MasterStatus<<8) | OTcurrentSystemState.SlaveStatus;
  }
}

void print_solar_storage_status(uint16_t& value)
{ 
  char _msg[15] {0};

  if (OTdata.masterslave == 0) {
    // Master Solar Storage 
    // ID101:HB012: Master Solar Storage: Solar mode
    uint8_t MasterSolarMode = (OTdata.valueHB) & 0x7;
    AddLogf("%s = Solar Storage Master Mode [%d] ", OTlookupitem.label, MasterSolarMode);
    if (is_value_valid(OTdata, OTlookupitem)){
      sendMQTTData(F("solar_storage_master_mode"), itoa(MasterSolarMode, _msg, 10));  //delayms(5);
      OTcurrentSystemState.SolarMasterStatus = OTdata.valueHB;
    }
  } else { 
    //Slave
    // ID101:LB0: Slave Solar Storage: Fault indication
    uint8_t SlaveSolarFaultIndicator =  (OTdata.valueLB) & 0x01;
    // ID101:LB123: Slave Solar Storage: Solar mode status
    uint8_t SlaveSolarModeStatus = (OTdata.valueLB>>1) & 0x07;
    // ID101:LB45: Slave Solar Storage: Solar status
    uint8_t SlaveSolarStatus = (OTdata.valueLB>>4)& 0x03;
    AddLogf("\r\n%s = Slave Solar Fault Indicator [%d] ", OTlookupitem.label, SlaveSolarFaultIndicator);
    AddLogf("\r\n%s = Slave Solar Mode Status [%d] ", OTlookupitem.label, SlaveSolarModeStatus);
    AddLogf("\r\n%s = Slave Solar Status [%d] ", OTlookupitem.label, SlaveSolarStatus);
    if (is_value_valid(OTdata, OTlookupitem)){
      sendMQTTData(F("solar_storage_slave_fault_indicator"),  ((SlaveSolarFaultIndicator) ? "ON" : "OFF"));   
      sendMQTTData(F("solar_storage_mode_status"), itoa(SlaveSolarModeStatus, _msg, 10));  
      sendMQTTData(F("solar_storage_slave_status"), itoa(SlaveSolarStatus, _msg, 10));  
      OTcurrentSystemState.SolarSlaveStatus = OTdata.valueLB;
    }
  }
  if (is_value_valid(OTdata, OTlookupitem)){
    //OTGWDebugTf(PSTR("Solar Storage Master / Slave Mode u16 [%04x] _value [%04x] hb [%02x] lb [%02x]"), OTdata.u16(), _value, OTdata.valueHB, OTdata.valueLB);
    value = (OTcurrentSystemState.SolarMasterStatus<<8) | OTcurrentSystemState.SolarSlaveStatus;
  }
}

void print_statusVH(uint16_t& value)
{ 
  char _flag8_master[9] {0};
  char _flag8_slave[9] {0};

  if (OTdata.masterslave == 0){
      
    // Parse master bits
    //bit: [clear/0, set/1]
    // ID70:HB0: Master status ventilation / heat-recovery: Ventilation enable
    // ID70:HB1: Master status ventilation / heat-recovery: Bypass postion
    // ID70:HB2: Master status ventilation / heat-recovery: Bypass mode
    // ID70:HB3: Master status ventilation / heat-recovery: Free ventilation mode
    //  4: reserved
    //  5: reserved
    //  6: reserved
    //  7: reserved
    _flag8_master[0] = (((OTdata.valueHB) & 0x01) ? 'V' : '-');
    _flag8_master[1] = (((OTdata.valueHB) & 0x02) ? 'P' : '-');
    _flag8_master[2] = (((OTdata.valueHB) & 0x04) ? 'M' : '-'); 
    _flag8_master[3] = (((OTdata.valueHB) & 0x08) ? 'F' : '-');
    _flag8_master[4] = (((OTdata.valueHB) & 0x10) ? '.' : '-'); 
    _flag8_master[5] = (((OTdata.valueHB) & 0x20) ? '.' : '-'); 
    _flag8_master[6] = (((OTdata.valueHB) & 0x40) ? '.' : '-'); 
    _flag8_master[7] = (((OTdata.valueHB) & 0x80) ? '.' : '-');
    _flag8_master[8] = '\0';

    
    AddLogf("%s = VH Master [%s]", OTlookupitem.label, _flag8_master);
    //Master Status
    if (is_value_valid(OTdata, OTlookupitem)){
      publishMasterStatusVHState(OTdata.valueHB, _flag8_master);
    }
  } else {
    // Parse slave bits
    // ID70:LB0: Slave status ventilation / heat-recovery: Fault indication
    // ID70:LB1: Slave status ventilation / heat-recovery: Ventilation mode
    // ID70:LB2: Slave status ventilation / heat-recovery: Bypass status
    // ID70:LB3: Slave status ventilation / heat-recovery: Bypass automatic status
    // ID70:LB4: Slave status ventilation / heat-recovery: Free ventilation status
    // ID70:LB6: Slave status ventilation / heat-recovery: Diagnostic indication
    _flag8_slave[0] = (((OTdata.valueLB) & 0x01) ? 'F' : '-');
    _flag8_slave[1] = (((OTdata.valueLB) & 0x02) ? 'V' : '-'); 
    _flag8_slave[2] = (((OTdata.valueLB) & 0x04) ? 'P' : '-'); 
    _flag8_slave[3] = (((OTdata.valueLB) & 0x08) ? 'A' : '-'); 
    _flag8_slave[4] = (((OTdata.valueLB) & 0x10) ? 'F' : '-'); 
    _flag8_slave[5] = (((OTdata.valueLB) & 0x20) ? '.' : '-');
    _flag8_slave[6] = (((OTdata.valueLB) & 0x40) ? 'D' : '-'); 
    _flag8_slave[7] = (((OTdata.valueLB) & 0x80) ? '.' : '-');
    _flag8_slave[8] = '\0';

    
    AddLogf("%s = VH Slave  [%s]", OTlookupitem.label, _flag8_slave);

    //Slave Status
    if (is_value_valid(OTdata, OTlookupitem)){
      publishSlaveStatusVHState(OTdata.valueLB, _flag8_slave);
    }
  }

  if (is_value_valid(OTdata, OTlookupitem)){
    //OTGWDebugTf(PSTR("Status u16 [%04x] _value [%04x] hb [%02x] lb [%02x]"), OTdata.u16(), _value, OTdata.valueHB, OTdata.valueLB);
    value = (OTcurrentSystemState.MasterStatusVH<<8) | OTcurrentSystemState.SlaveStatusVH;
  }
}


void print_ASFflags(uint16_t& value)
{
  AddLogf("%s = ASF flags[%s] OEM faultcode [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueHB), OTdata.valueLB);

  if (is_value_valid(OTdata, OTlookupitem)){
    // TASK-401: gate ASF_flags byte-topic + 6 bit-topics on first-seen + change + 60s heartbeat.
    // Previous byte value lives in `value` (uint16_t& ref to OTcurrentSystemState.ASFflags).
    const uint8_t prevHB = (uint8_t)((value >> 8) & 0xFF);
    const uint8_t newHB  = OTdata.valueHB;
    //Application Specific Fault (byte, gated)
    publishGatedByteMQTT(mqttlastsentASFbyte, 0, F("ASF_flags"), byte_to_binary(newHB), newHB, prevHB);
    //OEM fault code — numeric value, not a bit; left raw (low publish cost vs HA wants fresh code)
    char _msg[15] {0};
    utoa(OTdata.valueLB, _msg, 10);
    sendMQTTData(F("OEMFaultCode"), _msg);

    //bit: [clear/0, set/1]
    //0: Service request [service not req’d, service required]
    //1: Lockout-reset [ remote reset disabled, rr enabled]
    //2: Low water press [ no WP fault, water pressure fault]
    //3: Gas/flame fault [ no G/F fault, gas/flame fault ]
    //4: Air press fault [ no AP fault, air pressure fault ]
    //5: Water over-temp[ no OvT fault, over-temperat. Fault]
    //6: reserved
    //7: reserved
    publishGatedBitMQTT(mqttlastsentASFbit, 0, F("service_request"),        (newHB & 0x01), (prevHB & 0x01));
    publishGatedBitMQTT(mqttlastsentASFbit, 1, F("lockout_reset"),          (newHB & 0x02), (prevHB & 0x02));
    publishGatedBitMQTT(mqttlastsentASFbit, 2, F("low_water_pressure"),     (newHB & 0x04), (prevHB & 0x04));
    publishGatedBitMQTT(mqttlastsentASFbit, 3, F("gas_flame_fault"),        (newHB & 0x08), (prevHB & 0x08));
    publishGatedBitMQTT(mqttlastsentASFbit, 4, F("air_pressure_fault"),     (newHB & 0x10), (prevHB & 0x10));
    publishGatedBitMQTT(mqttlastsentASFbit, 5, F("water_over_temperature"), (newHB & 0x20), (prevHB & 0x20));
    value = OTdata.u16();
  }
}

void print_RBPflags(uint16_t& value)
{
  AddLogf("%s = M[%s] OEM fault code [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueHB), OTdata.valueLB);
  if (is_value_valid(OTdata, OTlookupitem)){
    // TASK-401: extract previous HB/LB so publishRBPFlagsState can gate per-bit vs last frame.
    const uint8_t prevTransfer  = (uint8_t)((value >> 8) & 0xFF);
    const uint8_t prevReadWrite = (uint8_t)(value & 0xFF);
    value = publishRBPFlagsState(OTdata.valueHB, OTdata.valueLB, prevTransfer, prevReadWrite);
    sRBPflagsKnown = true;   // TASK-3476
  }
}

void print_slavememberid(uint16_t& value)
{
  AddLogf("%s = Slave Config[%s] MemberID code [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueHB), OTdata.valueLB);
  if (is_value_valid(OTdata, OTlookupitem)){
    //Build string for SendMQTT
    sendMQTTData(F("slave_configuration"), byte_to_binary(OTdata.valueHB));
    char _msg[15] {0};
    utoa(OTdata.valueLB, _msg, 10);
    sendMQTTData(F("slave_memberid_code"), _msg);

    
    // bit: description  [ clear/0, set/1] 
    // 0:  DHW present  [ dhw not present, dhw is present ] 
    // 1:  Control type  [ modulating, on/off ] 
    // 2:  Cooling config  [ cooling not supported,  
    //     cooling supported] 
    // 3:  DHW config  [instantaneous or not-specified, 
    //     storage tank] 
    // 4:  Master low-off&pump control function [allowed, 
    //     not allowed] 
    // 5:  CH2 present  [CH2 not present, CH2 present] 
    // 6:  Remote water filling function
    //     NOTE: pyotgw / HA core's opentherm_gw integration names this bit
    //     DATA_SLAVE_REMOTE_RESET. The OpenTherm 2.2 spec and this firmware's
    //     label call it "remote_water_filling_function". Both refer to the
    //     same wire bit (MsgID 3, HB bit 6); HA-side discovery parity is
    //     audited in docs/audits/2026-05-21-ha-capability-flags-dev.md (TASK-649).
    // 7:  Heat/cool mode control

    sendMQTTData(F("dhw_present"),                             (((OTdata.valueHB) & 0x01) ? "ON" : "OFF"));  
    sendMQTTData(F("control_type_modulation"),                 (((OTdata.valueHB) & 0x02) ? "ON" : "OFF"));  
    sendMQTTData(F("cooling_config"),                          (((OTdata.valueHB) & 0x04) ? "ON" : "OFF"));  
    sendMQTTData(F("dhw_config"),                              (((OTdata.valueHB) & 0x08) ? "ON" : "OFF"));  
    sendMQTTData(F("master_low_off_pump_control_function"),    (((OTdata.valueHB) & 0x10) ? "ON" : "OFF"));   
    sendMQTTData(F("ch2_present"),                             (((OTdata.valueHB) & 0x20) ? "ON" : "OFF"));  
    sendMQTTData(F("remote_water_filling_function"),           (((OTdata.valueHB) & 0x40) ? "ON" : "OFF"));    
    sendMQTTData(F("heat_cool_mode_control"),                  (((OTdata.valueHB) & 0x80) ? "ON" : "OFF"));  
    value = OTdata.u16();
  }
}

void print_mastermemberid(uint16_t& value)
{
  AddLogf("%s = Master Config[%s] MemberID code [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueHB), OTdata.valueLB);
  if (is_value_valid(OTdata, OTlookupitem)){
    //Build string for MQTT
    char _msg[15] {0};
    sendMQTTData(F("master_configuration"), byte_to_binary(OTdata.valueHB));
    sendMQTTData(F("master_configuration_smart_power"), (((OTdata.valueHB) & 0x01) ? "ON" : "OFF"));  
    
    utoa(OTdata.valueLB, _msg, 10);
    sendMQTTData(F("master_memberid_code"), _msg);
    value = OTdata.u16();
  }
}

void print_vh_configmemberid(uint16_t& value)
{
  AddLogf("%s = VH Config[%s] MemberID code [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueHB), OTdata.valueLB);
  if (is_value_valid(OTdata, OTlookupitem)){
    //Build string for MQTT
    char _msg[15] {0};
    sendMQTTData(F("vh_configuration"), byte_to_binary(OTdata.valueHB)); 
    sendMQTTData(F("vh_configuration_system_type"),    (((OTdata.valueHB) & 0x01) ? "ON" : "OFF"));  
    sendMQTTData(F("vh_configuration_bypass"),         (((OTdata.valueHB) & 0x02) ? "ON" : "OFF"));  
    sendMQTTData(F("vh_configuration_speed_control"),  (((OTdata.valueHB) & 0x04) ? "ON" : "OFF"));  
    
    utoa(OTdata.valueLB, _msg, 10);
    sendMQTTData(F("vh_memberid_code"), _msg);
    value = OTdata.u16();
  }
}

void print_solarstorage_slavememberid(uint16_t& value)
{
  AddLogf("%s = Solar Storage Slave Config[%s] MemberID code [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueHB), OTdata.valueLB);
  if (is_value_valid(OTdata, OTlookupitem)){
     //Build string for SendMQTT
    sendMQTTData(F("solar_storage_slave_configuration"), byte_to_binary(OTdata.valueHB));
    char _msg[15] {0};
    utoa(OTdata.valueLB, _msg, 10);
    sendMQTTData(F("solar_storage_slave_memberid_code"), _msg);

    //ID103:HB0: Slave Configuration Solar Storage: System type1
    sendMQTTData(F("solar_storage_system_type"),    (((OTdata.valueHB) & 0x01) ? "ON" : "OFF"));  
    value = OTdata.u16();
  }
}

void print_remoteoverridefunction(uint16_t& value)
{
// MsdID 100 Remote override room setpoint 
// LB: Remote override function 
// bit: description  [ clear/0, set/1] 
// 0:  Manual change priority [disable overruling remote 
//     setpoint by manual setpoint change, enable overruling 
//     remote setpoint by manual setpoint change ] 
// 1:  Program change priority [disable overruling remote 
//     setpoint by program setpoint change, enable overruling 
//     remote setpoint by program setpoint change ] 
// 2:  reserved  
// 3:  reserved 
// 4:  reserved 
// 5:  reserved 
// 6:  reserved 
// 7:  reserved 
// HB: reserved 
  
  AddLogf("%s = flag8 = [%s] - decimal = [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueLB), OTdata.valueLB);

  if (is_value_valid(OTdata, OTlookupitem)){
    // TASK-401: gate <msgid>_flag8 byte + 2 bit-topics. Remote Override msgId 100
    // stores full u16 in `value`; LB holds the flag byte (HB is reserved).
    const uint8_t prevLB = (uint8_t)(value & 0xFF);
    const uint8_t newLB  = OTdata.valueLB;
    //Build string for MQTT
    otTopic[0] = '\0';
    //flag8 value
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_flag8", sizeof(otTopic));
    publishGatedByteMQTT(mqttlastsentRObyte, 0, otTopic, byte_to_binary(newLB), newLB, prevLB);
    //report remote override flags to MQTT
    publishGatedBitMQTT(mqttlastsentRObit, 0, F("remote_override_manual_change_priority"),
                        (newLB & 0x01), (prevLB & 0x01));
    publishGatedBitMQTT(mqttlastsentRObit, 1, F("remote_override_program_change_priority"),
                        (newLB & 0x02), (prevLB & 0x02));
    value = OTdata.u16();
  }
}

void print_flag8u8(uint16_t& value)
{
  AddLogf("%s = M[%s] - [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueHB), OTdata.valueLB);

  if (is_value_valid(OTdata, OTlookupitem)){
    //Build string for MQTT
    otTopic[0] = '\0';
    //flag8 value
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_flag8", sizeof(otTopic));
    sendMQTTData(otTopic, byte_to_binary(OTdata.valueHB));
    //u8 value
    char _msg[15] {0};
    utoa(OTdata.valueLB, _msg, 10);
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_code", sizeof(otTopic));
    sendMQTTData(otTopic, _msg);
    value = OTdata.u16(); 
  }
}

void print_flag8(uint16_t& value)
{
  
  AddLogf("%s = flag8 = [%s] - decimal = [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueLB), OTdata.valueLB);

   if (is_value_valid(OTdata, OTlookupitem)){
    //Build string for MQTT
    otTopic[0] = '\0';
    //flag8 value
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_flag8", sizeof(otTopic));
    sendMQTTData(otTopic, byte_to_binary(OTdata.valueLB));
    value = OTdata.u16();
  }
}


void print_flag8flag8(uint16_t& value)
{ 
  //Build string for MQTT
  otTopic[0] = '\0';
  //flag8 valueHB
  
  AddLogf("%s = HB flag8[%s] -[%3d] ", OTlookupitem.label, byte_to_binary(OTdata.valueHB), OTdata.valueHB);

  if (is_value_valid(OTdata, OTlookupitem)){
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_hb_flag8", sizeof(otTopic));
    sendMQTTData(otTopic, byte_to_binary(OTdata.valueHB));
  }
  //flag8 valueLB
  AddLogf("%s = LB flag8[%s] - [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueLB), OTdata.valueLB);
  if (is_value_valid(OTdata, OTlookupitem)){
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_lb_flag8", sizeof(otTopic));
    sendMQTTData(otTopic, byte_to_binary(OTdata.valueLB));
    value = OTdata.u16();
  }
}

void print_vh_remoteparametersetting(uint16_t& value)
{ 
  //Build string for MQTT
  otTopic[0] = '\0';
  //flag8 valueHB
  
  AddLogf("%s = HB flag8[%s] -[%3d] ", OTlookupitem.label, byte_to_binary(OTdata.valueHB), OTdata.valueHB);
  if (is_value_valid(OTdata, OTlookupitem)){
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_hb_flag8", sizeof(otTopic));
    sendMQTTData(otTopic, byte_to_binary(OTdata.valueHB));
    sendMQTTData(F("vh_transfer_enable_nominal_ventilation_value"),    (((OTdata.valueHB) & 0x01) ? "ON" : "OFF"));
  }
  //flag8 valueLB
  AddLogf("%s = LB flag8[%s] - [%3d]", OTlookupitem.label, byte_to_binary(OTdata.valueLB), OTdata.valueLB);
  if (is_value_valid(OTdata, OTlookupitem)){
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_lb_flag8", sizeof(otTopic));
    sendMQTTData(otTopic, byte_to_binary(OTdata.valueLB));
    sendMQTTData(F("vh_rw_nominal_ventilation_value"),    (((OTdata.valueLB) & 0x01) ? "ON" : "OFF"));
    value = OTdata.u16();
  }
}

void print_command(uint16_t& value)
{ 
  //Known Commands
  // ID4 (HB=1): Remote Request Boiler Lockout-reset
  // ID4 (HB=2): Remote Request Water filling
  // ID4 (HB=10): Remote Request Service request reset
  
  AddLogf("%s = %3d / %3d %s", OTlookupitem.label, (uint8_t)OTdata.valueHB, (uint8_t)OTdata.valueLB, OTlookupitem.unit);
  if (is_value_valid(OTdata, OTlookupitem)){
    //Build string for MQTT
    otTopic[0] = '\0';
    char _msg[10] {0};
    //flag8 valueHB
    utoa((OTdata.valueHB), _msg, 10);
    //AddLogf("%s = HB u8[%s] [%3d]", OTlookupitem.label, _msg, OTdata.valueHB);
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_hb_u8", sizeof(otTopic));
    sendMQTTData(otTopic, _msg);
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_remote_command", sizeof(otTopic));
    switch (OTdata.valueHB) {
      case 1: sendMQTTData(otTopic, "Remote Request Boiler Lockout-reset");  AddLogf("\r\n%s = remote command [%s]", OTlookupitem.label, "Remote Request Boiler Lockout-reset"); break;
      case 2: sendMQTTData(otTopic, "Remote Request Water filling"); AddLogf("\r\n%s = remote command [%s]", OTlookupitem.label, "Remote Request Water filling"); break;
      case 10: sendMQTTData(otTopic, "Remote Request Service request reset");  AddLogf("\r\n%s = remote command [%s]", OTlookupitem.label, "Remote Request Service request reset");break;
      default: sendMQTTData(otTopic, "Unknown command"); AddLogf("\r\n%s = remote command [%s]", OTlookupitem.label, "Unknown command");break;
    } 

    //flag8 valueLB
    utoa((OTdata.valueLB), _msg, 10);
    //AddLogf("%s = LB u8[%s] [%3d]", OTlookupitem.label, _msg, OTdata.valueLB);
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_lb_u8", sizeof(otTopic));
    sendMQTTData(otTopic, _msg);
    value = OTdata.u16();
  }
}

void print_u8u8(uint16_t& value)
{ 
  
  AddLogf("%s = %3d / %3d %s", OTlookupitem.label, (uint8_t)OTdata.valueHB, (uint8_t)OTdata.valueLB, OTlookupitem.unit);

  if (is_value_valid(OTdata, OTlookupitem)){
    //Build string for MQTT
    otTopic[0] = '\0';
    char _msg[10] {0};
    //flag8 valueHB
    utoa((OTdata.valueHB), _msg, 10);
    //AddLogf("%s = HB u8[%s] [%3d]", OTlookupitem.label, _msg, OTdata.valueHB);
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_hb_u8", sizeof(otTopic));
    sendMQTTData(otTopic, _msg);
    //flag8 valueLB
    utoa((OTdata.valueLB), _msg, 10);
    //AddLogf("%s = LB u8[%s] [%3d]", OTlookupitem.label, _msg, OTdata.valueLB);
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_lb_u8", sizeof(otTopic));
    sendMQTTData(otTopic, _msg);
    value = OTdata.u16();
  }
}

static void publish_u8_alias_topics(const char* baseTopic)
{
  char _msg[10] {0};

  utoa(OTdata.valueHB, _msg, 10);
  strlcpy(otTopic, baseTopic, sizeof(otTopic));
  appendProgmemSuffix(otTopic, sizeof(otTopic), PSTR("_hb_u8"));
  if (is_value_valid_for_master_topic(OTdata, OTlookupitem)) sendMQTTData(otTopic, _msg);
  publishToSourceTopic(otTopic, _msg, OTdata.rsptype);

  utoa(OTdata.valueLB, _msg, 10);
  strlcpy(otTopic, baseTopic, sizeof(otTopic));
  appendProgmemSuffix(otTopic, sizeof(otTopic), PSTR("_lb_u8"));
  if (is_value_valid_for_master_topic(OTdata, OTlookupitem)) sendMQTTData(otTopic, _msg);
  publishToSourceTopic(otTopic, _msg, OTdata.rsptype);
}

static void print_u8_single(uint16_t& value, bool useHB)
{
  const uint8_t activeByte = useHB ? OTdata.valueHB : OTdata.valueLB;
  const uint8_t reservedByte = useHB ? OTdata.valueLB : OTdata.valueHB;
  const char activeByteName0 = useHB ? 'H' : 'L';
  const char activeByteName1 = 'B';
  const char reservedByteName0 = useHB ? 'L' : 'H';
  const char reservedByteName1 = 'B';

  AddLogf_P(PSTR("%s = %3u %s (%c%c used, %c%c=%u)"),
            OTlookupitem.label,
            activeByte,
            OTlookupitem.unit,
            activeByteName0, activeByteName1,
            reservedByteName0, reservedByteName1,
            reservedByte);

  if (is_value_valid(OTdata, OTlookupitem)){
    char _msg[10] {0};
    char baseTopic[OT_TOPIC_LEN]; strlcpy(baseTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(baseTopic));  // copy scratch ptr to local (OTmap PROGMEM-backed defense-in-depth)
    utoa(activeByte, _msg, 10);
    if (is_value_valid_for_master_topic(OTdata, OTlookupitem)) sendMQTTData(baseTopic, _msg);
    publishToSourceTopic(baseTopic, _msg, OTdata.rsptype);

    // Backward compatibility for earlier generic u8u8 decoding.
    publish_u8_alias_topics(baseTopic);
    value = activeByte;
  }
}

void print_u8_hb(uint16_t& value)
{
  print_u8_single(value, true);
}

void print_u8_lb(uint16_t& value)
{
  print_u8_single(value, false);
}

static PGM_P rfSensorTypeToString_P(uint8_t code)
{
  switch (code) {
    case 0x0: return PSTR("room_temperature_controller");
    case 0x1: return PSTR("room_temperature_sensor");
    case 0x2: return PSTR("outside_temperature_sensor");
    case 0xF: return PSTR("not_defined_type");
    default:  return PSTR("reserved");
  }
}

static PGM_P rfBatteryIndicationToString_P(uint8_t code)
{
  switch (code) {
    case 0x0: return PSTR("no_indication");
    case 0x1: return PSTR("low_battery");
    case 0x2: return PSTR("nearly_low_battery");
    case 0x3: return PSTR("battery_ok");
    default:  return PSTR("reserved");
  }
}

static PGM_P rfSignalStrengthToString_P(uint8_t code)
{
  switch (code) {
    case 0x0: return PSTR("no_indication");
    case 0x1: return PSTR("strength_1_weak");
    case 0x2: return PSTR("strength_2");
    case 0x3: return PSTR("strength_3");
    case 0x4: return PSTR("strength_4");
    case 0x5: return PSTR("strength_5_perfect");
    default:  return PSTR("reserved");
  }
}

static PGM_P heatingOverrideModeToString_P(uint8_t code)
{
  switch (code) {
    case 0: return PSTR("no_override");
    case 1: return PSTR("auto");
    case 2: return PSTR("comfort");
    case 3: return PSTR("precomfort");
    case 4: return PSTR("reduced");
    case 5: return PSTR("protection");
    case 6: return PSTR("off");
    default: return PSTR("reserved");
  }
}

static PGM_P dhwOverrideModeToString_P(uint8_t code)
{
  switch (code) {
    case 0: return PSTR("no_override");
    case 1: return PSTR("auto");
    case 2: return PSTR("anti_legionella");
    case 3: return PSTR("comfort");
    case 4: return PSTR("reduced");
    case 5: return PSTR("protection");
    case 6: return PSTR("off");
    default: return PSTR("reserved");
  }
}

static PGM_P onOffToString_P(bool isOn)
{
  return isOn ? PSTR("ON") : PSTR("OFF");
}

static void publish_current_message_u8_alias_topics()
{
  publish_u8_alias_topics(messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)));
}

static void publish_mqtt_u8_value_topic(const __FlashStringHelper *topic, uint8_t value)
{
  char msg[4] {0};
  utoa(value, msg, 10);
  sendMQTTData(topic, msg);
}

static void publish_mqtt_pgm_payload_topic(const __FlashStringHelper *topic, PGM_P payload)
{
  sendMQTTData(topic, toFlashStringHelper(payload));
}

static void publish_mqtt_u8_code_and_text_topics(const __FlashStringHelper *codeTopic,
                                                 const __FlashStringHelper *textTopic,
                                                 uint8_t code,
                                                 PGM_P text)
{
  publish_mqtt_u8_value_topic(codeTopic, code);
  publish_mqtt_pgm_payload_topic(textTopic, text);
}

void print_rf_sensor_status_information(uint16_t& value)
{
  const uint8_t sensorIndex = OTdata.valueHB & 0x0F;
  const uint8_t sensorType = (OTdata.valueHB >> 4) & 0x0F;
  const uint8_t batteryInd = OTdata.valueLB & 0x03;
  const uint8_t signalStrength = (OTdata.valueLB >> 2) & 0x07;
  char sensorTypeText[32] {0};
  char signalStrengthText[24] {0};
  char batteryIndText[24] {0};

  copyProgmemString(sensorTypeText, sizeof(sensorTypeText), rfSensorTypeToString_P(sensorType));
  copyProgmemString(signalStrengthText, sizeof(signalStrengthText), rfSignalStrengthToString_P(signalStrength));
  copyProgmemString(batteryIndText, sizeof(batteryIndText), rfBatteryIndicationToString_P(batteryInd));

  AddLogf_P(PSTR("%s = sensor_type[%u:%s] sensor_index[%u] signal[%u:%s] battery[%u:%s]"),
            OTlookupitem.label,
            sensorType, sensorTypeText,
            sensorIndex,
            signalStrength, signalStrengthText,
            batteryInd, batteryIndText);

  if (is_value_valid(OTdata, OTlookupitem)){
    publish_current_message_u8_alias_topics();

    publish_mqtt_u8_value_topic(F("RFSensorStatusInformation_sensor_index"), sensorIndex);
    publish_mqtt_u8_code_and_text_topics(F("RFSensorStatusInformation_sensor_type_code"),
                                         F("RFSensorStatusInformation_sensor_type"),
                                         sensorType,
                                         rfSensorTypeToString_P(sensorType));
    publish_mqtt_u8_code_and_text_topics(F("RFSensorStatusInformation_signal_strength_code"),
                                         F("RFSensorStatusInformation_signal_strength"),
                                         signalStrength,
                                         rfSignalStrengthToString_P(signalStrength));
    publish_mqtt_u8_code_and_text_topics(F("RFSensorStatusInformation_battery_indication_code"),
                                         F("RFSensorStatusInformation_battery_indication"),
                                         batteryInd,
                                         rfBatteryIndicationToString_P(batteryInd));

    value = OTdata.u16();
  }
}

void print_remote_override_operating_mode(uint16_t& value)
{
  const uint8_t hc1Mode = OTdata.valueLB & 0x0F;
  const uint8_t hc2Mode = (OTdata.valueLB >> 4) & 0x0F;
  const uint8_t dhwMode = OTdata.valueHB & 0x0F;
  const bool manualDhwPush = (OTdata.valueHB & 0x10) != 0;
  char dhwModeText[20] {0};
  char hc1ModeText[16] {0};
  char hc2ModeText[16] {0};
  char manualDhwPushText[4] {0};

  copyProgmemString(dhwModeText, sizeof(dhwModeText), dhwOverrideModeToString_P(dhwMode));
  copyProgmemString(hc1ModeText, sizeof(hc1ModeText), heatingOverrideModeToString_P(hc1Mode));
  copyProgmemString(hc2ModeText, sizeof(hc2ModeText), heatingOverrideModeToString_P(hc2Mode));
  copyProgmemString(manualDhwPushText, sizeof(manualDhwPushText), onOffToString_P(manualDhwPush));

  AddLogf_P(PSTR("%s = DHW[%u:%s push:%s] HC1[%u:%s] HC2[%u:%s]"),
            OTlookupitem.label,
            dhwMode, dhwModeText, manualDhwPushText,
            hc1Mode, hc1ModeText,
            hc2Mode, hc2ModeText);

  if (is_value_valid(OTdata, OTlookupitem)){
    publish_current_message_u8_alias_topics();

    publish_mqtt_u8_code_and_text_topics(F("RemoteOverrideOperatingMode_dhw_mode_code"),
                                         F("RemoteOverrideOperatingMode_dhw_mode"),
                                         dhwMode,
                                         dhwOverrideModeToString_P(dhwMode));
    publish_mqtt_pgm_payload_topic(F("RemoteOverrideOperatingMode_manual_dhw_push"), onOffToString_P(manualDhwPush));

    publish_mqtt_u8_code_and_text_topics(F("RemoteOverrideOperatingMode_hc1_mode_code"),
                                         F("RemoteOverrideOperatingMode_hc1_mode"),
                                         hc1Mode,
                                         heatingOverrideModeToString_P(hc1Mode));
    publish_mqtt_u8_code_and_text_topics(F("RemoteOverrideOperatingMode_hc2_mode_code"),
                                         F("RemoteOverrideOperatingMode_hc2_mode"),
                                         hc2Mode,
                                         heatingOverrideModeToString_P(hc2Mode));

    value = OTdata.u16();
  }
}

void print_date(uint16_t& value)
{ 
  
  AddLogf("%s = %3d / %3d %s", OTlookupitem.label, (uint8_t)OTdata.valueHB, (uint8_t)OTdata.valueLB, OTlookupitem.unit);
  if (is_value_valid(OTdata, OTlookupitem)){
    //Build string for MQTT
    otTopic[0] = '\0';
    char _msg[10] {0};
    //flag8 valueHB
    utoa((OTdata.valueHB), _msg, 10);
    //AddLogf("%s = HB u8[%s] [%3d]", OTlookupitem.label, _msg, OTdata.valueHB);
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_month", sizeof(otTopic));
    sendMQTTData(otTopic, _msg);
    //flag8 valueLB
    utoa((OTdata.valueLB), _msg, 10);
    //AddLogf("%s = LB u8[%s] [%3d]", OTlookupitem.label, _msg, OTdata.valueLB);
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_day_of_month", sizeof(otTopic));
    sendMQTTData(otTopic, _msg);
    value = OTdata.u16();
  }
}

void print_daytime(uint16_t& value)
{
  //function to print data
  static const char str_unknown[] PROGMEM = "Unknown";
  static const char str_monday[] PROGMEM = "Monday";
  static const char str_tuesday[] PROGMEM = "Tuesday";
  static const char str_wednesday[] PROGMEM = "Wednesday";
  static const char str_thursday[] PROGMEM = "Thursday";
  static const char str_friday[] PROGMEM = "Friday";
  static const char str_saturday[] PROGMEM = "Saturday";
  static const char str_sunday[] PROGMEM = "Sunday";
  static const char* const dayOfWeekName[] PROGMEM = { str_unknown, str_monday, str_tuesday, str_wednesday, str_thursday, str_friday, str_saturday, str_sunday, str_unknown };
  
  uint8_t dayIdx = (OTdata.valueHB >> 5) & 0x7;
  char dayName[15];
  strcpy_P(dayName, (PGM_P)pgm_read_ptr(&dayOfWeekName[dayIdx]));
  AddLogf("%s = %s - %.2d:%.2d", OTlookupitem.label, dayName, (OTdata.valueHB & 0x1F), OTdata.valueLB); 
  if (is_value_valid(OTdata, OTlookupitem)){
    //Build string for MQTT
    otTopic[0] = '\0';
    char _msg[10] {0};
    //dayofweek
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_dayofweek", sizeof(otTopic));
    sendMQTTData(otTopic, dayName); 
    //hour
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_hour", sizeof(otTopic));
    sendMQTTData(otTopic, itoa((OTdata.valueHB & 0x1F), _msg, 10)); 
    //min
    strlcpy(otTopic, messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)), sizeof(otTopic));
    strlcat(otTopic, "_minutes", sizeof(otTopic));
    sendMQTTData(otTopic, itoa((OTdata.valueLB), _msg, 10)); 
    value = OTdata.u16();
  }
}

//===================[ Command Queue implementation ]============================

#define OTGW_CMD_RETRY 5
#define OTGW_CMD_INTERVAL_MS 5000
#define SER2NET_QUIET_MS 2000       // queue pauses after ser2net activity
static uint32_t lastSer2netCmdMs = 0 - SER2NET_QUIET_MS;  // expired at boot
#define OTGW_DELAY_SEND_MS 1000
#define MAX_QUEUE_MSGSIZE 127

// Dropped-command feedback (TASK-1431). A drop publishes the command once
// (not retained, nothing to clear) and latches command_retry_exceeded ON
// (retained) until the next confirmed command. A drop while MQTT is down is
// not replayed; the counter in /api/v2/device/info still has it.
void publishCommandDroppedState() {
  sendMQTTData(F("otgw-firmware/command_retry_exceeded"), CCONOFF(state.otgw.bCmdRetryExceeded), true);
}

static void reportCommandDropped(const char* cmd) {
  state.otgw.iCmdDropped++;
  sendMQTTData(F("otgw-firmware/command_dropped"), cmd, false);
  if (!state.otgw.bCmdRetryExceeded) {
    state.otgw.bCmdRetryExceeded = true;
    publishCommandDroppedState();
  }
}

static void clearCommandDropped() {
  if (!state.otgw.bCmdRetryExceeded) return;
  state.otgw.bCmdRetryExceeded = false;
  publishCommandDroppedState();
}

// The PIC refuses a command with one of these codes instead of echoing it:
// NG unknown command, SE syntax error, BV bad value, OR out of range, NS no
// space, NF not found, OE overrun (otgw.tclcode.com/firmware.html).
static bool isPicErrorReply(const char* code) {
  static const char kCodes[] PROGMEM = "NG SE BV OR NS NF OE";
  if (!isupper((unsigned char)code[0]) || !isupper((unsigned char)code[1])) return false;
  if (code[2] != '\0' && code[2] != ' ' && code[2] != '\r' && code[2] != '\n') return false;
  for (const char* p = kCodes; pgm_read_byte(p) != '\0'; p += 3) {
    if (pgm_read_byte(p) == code[0] && pgm_read_byte(p + 1) == code[1]) return true;
  }
  return false;
}

// A refused command is reported like a dropped one, with the code appended,
// e.g. "ZZ=1 (NG)", and is not retried: the PIC would refuse it again (TASK-1442).
static void reportCommandRejected(const char* cmd, const char* code) {
  char msg[sizeof(cmdqueue[0].cmd) + 6];
  snprintf_P(msg, sizeof(msg), PSTR("%s (%c%c)"), cmd, code[0], code[1]);
  reportCommandDropped(msg);
}

// Remove entry at index from the command queue, shifting remaining entries down.
static void removeFromCmdQueue(int index) {
  for (int j = index; j < (cmdQueueSize - 1); j++) {
    strlcpy(cmdqueue[j].cmd, cmdqueue[j+1].cmd, sizeof(cmdqueue[j].cmd));
    cmdqueue[j].cmdlen = cmdqueue[j+1].cmdlen;
    cmdqueue[j].retrycnt = cmdqueue[j+1].retrycnt;
    cmdqueue[j].due = cmdqueue[j+1].due;
  }
  cmdQueueSize--;
  cmdqueue[cmdQueueSize].cmd[0] = '\0';
  cmdqueue[cmdQueueSize].cmdlen = 0;
  cmdqueue[cmdQueueSize].retrycnt = 0;
  cmdqueue[cmdQueueSize].due = 0;
}

/*
  addOTWGcmdtoqueue adds a command to the queue.
  First it checks the queue, if the command is in the queue, it's updated.
  Otherwise it's simply added to the queue, unless there are no free queue slots.
*/

//void addOTWGcmdtoqueue(const char* buf, const int len, const bool forceQueue = false, const int16_t delay = OTGW_DELAY_SEND_MS);
void addOTWGcmdtoqueue(const char* buf, const int len, const bool forceQueue, const int16_t delay){
  if (!isPICEnabled()) {
    OTGWDebugTln(F("CmdQueue: No PIC detected - command ignored"));
    return;
  }

  constexpr int kMaxCmdLen = (int)(sizeof(cmdqueue[0].cmd) - 1);

  if (buf == nullptr) {
    OTGWDebugTln(F("CmdQueue: Error: null command"));
    return;
  }
  if ((len < 3) || (buf[2] != '=')){ 
    // Not a valid command
    OTGWDebugT(F("CmdQueue: Error: Not a valid command=["));
    for (int i = 0; i < len; i++) {
      OTGWDebug((char)buf[i]);
    }
    OTGWDebugf(PSTR("] (%d)\r\n"), len);
    return;
  }
  if (len > kMaxCmdLen) {
    OTGWDebugTf(PSTR("CmdQueue: Error: command too long (%d > %d)\r\n"), len, kMaxCmdLen);
    OTGWDebugFlush();
    return;
  }

  //check to see if the cmd is in queue
  bool foundcmd = false;
  int8_t insertptr = cmdQueueSize; //set insertptr to next empty slot
  // TP= commands are never replaced: each one goes behind the others (TASK-1431).
  const bool appendOnly = forceQueue || (buf[0] == 'T' && buf[1] == 'P');
  if (!appendOnly){
    char cmd[3];
    memset(cmd, 0, sizeof(cmd));
    memcpy(cmd, buf, 2);
    for (int i=0; i<cmdQueueSize; i++){
      if (cmdqueue[i].cmd[0] == cmd[0] && cmdqueue[i].cmd[1] == cmd[1]) {
        //found cmd exists, set the inertptr to found slot
        foundcmd = true;
        insertptr = i;
        break;
      }
    } 
  } 
  if (foundcmd) OTGWDebugTf(PSTR("CmdQueue: Found cmd exists in slot [%d]\r\n"), insertptr);
  else OTGWDebugTf(PSTR("CmdQueue: Adding cmd end of queue, slot [%d]\r\n"), insertptr);

  if (!foundcmd && cmdQueueSize >= CMDQUEUE_MAX) {
    OTGWDebugTln(F("CmdQueue: Error: Reached max queue"));
    OTGWDebugFlush();
    return;
  }
  if (insertptr < 0 || insertptr >= CMDQUEUE_MAX) {
    OTGWDebugTf(PSTR("CmdQueue: Error: Invalid insert slot [%d]\r\n"), insertptr);
    OTGWDebugFlush();
    return;
  }

  //insert to the queue
  OTGWDebugTf(PSTR("CmdQueue: Insert queue in slot[%d]:"), insertptr);
  OTGWDebug(F("cmd["));
  for (int i = 0; i < len; i++) {
    OTGWDebug((char)buf[i]);
  }
  OTGWDebugf(PSTR("] (%d)\r\n"), len); 

  //copy the command into the queue
  int cmdlen = min((int)len , (int)(sizeof(cmdqueue[insertptr].cmd)-1));
  memset(cmdqueue[insertptr].cmd, 0, cmdlen+1);
  memcpy(cmdqueue[insertptr].cmd, buf, cmdlen);
  cmdqueue[insertptr].cmdlen = cmdlen;
  cmdqueue[insertptr].retrycnt = 0;
  const uint32_t safeDelay = (delay <= 0) ? 0u : (uint32_t)delay;
  cmdqueue[insertptr].due = millis() + safeDelay;

  //if not found
  if (!foundcmd) {
    //if not reached max of queue
    if (cmdQueueSize < CMDQUEUE_MAX) {
      cmdQueueSize++; //next free slot
      OTGWDebugTf(PSTR("CmdQueue: Next free queue slot: [%d]\r\n"), cmdQueueSize);
    } else {
      // Should be prevented above; keep as defensive fallback.
      OTGWDebugTln(F("CmdQueue: Error: Reached max queue"));
    }
  } else OTGWDebugTf(PSTR("CmdQueue: Found command at: [%d] - [%d]\r\n"), insertptr, cmdQueueSize);

  // Trigger PIC settings re-read only for commands that modify readable PIC settings (PR=).
  // GW→PR=M, SB→PR=S, VR→PR=V, TS→PR=D, IT/OH→PR=T, GA/GB→PR=G, LA-LF→PR=L
  if (len >= 2) {
    char cmd[3] = { buf[0], buf[1], '\0' };
    static const char kSettingsCmds[] PROGMEM = "GW GA GB SB VR TS IT OH LA LB LC LD LE LF";
    char cmdList[sizeof(kSettingsCmds)]; strlcpy_P(cmdList, kSettingsCmds, sizeof(cmdList));  // list now in flash
    if (strstr(cmdList, cmd)) {
      triggerPICsettingsReadout();
    }
  }

  OTGWDebugFlush();
}

/*
  handleOTGWqueue should be called every second from main loop. 
  This checks the queue for message are due to be resent.
  If retry max is reached the cmd is delete from the queue
*/
void handleOTGWqueue(){
  // Pause queue processing briefly after ser2net activity to avoid collisions
  if ((millis() - lastSer2netCmdMs) < SER2NET_QUIET_MS) return;
  const uint32_t now = millis();
  for (int i = 0; i < cmdQueueSize; i++) {
    // OTGWDebugTf(PSTR("CmdQueue: Checking due in queue slot[%d]:[%lu]=>[%lu]\r\n"), (int)i, (unsigned long)millis(), (unsigned long)cmdqueue[i].due);
    if ((int32_t)(now - cmdqueue[i].due) >= 0) {
      OTGWDebugTf(PSTR("CmdQueue: Queue slot [%d] due\r\n"), i);
      sendOTGW(cmdqueue[i].cmd, cmdqueue[i].cmdlen);
      // GW=R resets the PIC; it sends no GW: response so the queue would
      // never match it and would keep firing every OTGW_CMD_INTERVAL_MS,
      // causing a continuous reset loop. Remove it immediately after send.
      if (strcmp_P(cmdqueue[i].cmd, PSTR("GW=R")) == 0) {
        OTGWDebugTln(F("CmdQueue: GW=R sent, removing (fire-and-forget)"));
        removeFromCmdQueue(i);
        i--;
        continue;
      }
      cmdqueue[i].retrycnt++;
      cmdqueue[i].due = now + OTGW_CMD_INTERVAL_MS;
      if (cmdqueue[i].retrycnt >= OTGW_CMD_RETRY){
        //max retry reached, so delete command from queue
        OTGWDebugTf(PSTR("CmdQueue: Delete [%d] from queue\r\n"), i);
        snprintf_P(cMsg, sizeof(cMsg), PSTR("%s [dropped]"), cmdqueue[i].cmd);
        sendEventToWebSocket('!', cMsg);
        reportCommandDropped(cmdqueue[i].cmd);
        removeFromCmdQueue(i);
        i--; // re-check current index after shift
      }
      // //exit queue handling, after 1 command
      // return;
    }
  }
  OTGWDebugFlush();
}

/*
  checkOTGWcmdqueue (buf, len)
  This takes response from otgw and checks to see if the command was accepted.
  Checks the response, and finds the command (if it's there).
  Then checks if incoming response matches what was to be set.
  Only then it's deleted from the queue.
*/
void checkOTGWcmdqueue(const char *buf, unsigned int len){
  if ((len<3) || (buf[2]!=':')) {
    OTGWDebugT(F("CmdQueue: Error: Not a command response ["));
    for (unsigned int i = 0; i < len; i++) {
      OTGWDebug((char)buf[i]);
    }
    OTGWDebugf(PSTR("] (%d)\r\n"), len); 
    return; //not a valid command response
  }

  OTGWDebugT(F("CmdQueue: Checking if command is in in queue ["));
  for (unsigned int i = 0; i < len; i++) {
    OTGWDebug((char)buf[i]);
  }
  OTGWDebugf(PSTR("] (%d)\r\n"), len); 

  char cmd[3]; memset( cmd, 0, sizeof(cmd));
  char value[11]; memset( value, 0, sizeof(value));
  memcpy(cmd, buf, 2);
  memcpy(value, buf+3, ((len-3)<(sizeof(value)-1))?(len-3):(sizeof(value)-1));
  const char* code = value;
  while (*code == ' ') code++;
  const bool rejected = isPicErrorReply(code);
  for (int i=0; i<cmdQueueSize; i++){
      OTGWDebugTf(PSTR("CmdQueue: Checking [%2s]==>[%d]:[%s] from queue\r\n"), cmd, i, cmdqueue[i].cmd);
    if (cmdqueue[i].cmd[0] == cmd[0] && cmdqueue[i].cmd[1] == cmd[1]){
      // An error reply carries no register letter or value to match on, so it
      // goes to the first queued command with these two letters (TASK-1442).
      if (rejected) {
        OTGWDebugTf(PSTR("CmdQueue: PIC refused [%d]:[%s] with [%s]\r\n"), i, cmdqueue[i].cmd, code);
        reportCommandRejected(cmdqueue[i].cmd, code);
        removeFromCmdQueue(i);
        break;
      }
      // For PR commands, also match the register letter
      // (e.g., response "PR: S=16.00" must match "PR=S" in queue, not "PR=O")
      // value starts at buf+3, which may have a leading space (e.g., " S=16.00")
      if (cmd[0] == 'P' && cmd[1] == 'R' && cmdqueue[i].cmdlen >= 4) {
        const char* reg = value;
        while (*reg == ' ') reg++;
        if (cmdqueue[i].cmd[3] != *reg) continue;
      }
      //command found
      OTGWDebugTf(PSTR("CmdQueue: Found cmd [%2s]==>[%d]:[%s]\r\n"), cmd, i, cmdqueue[i].cmd);
        OTGWDebugTf(PSTR("CmdQueue: Found value [%s]==>[%d]:[%s]\r\n"), value, i, cmdqueue[i].cmd);
        OTGWDebugTf(PSTR("CmdQueue: Remove from queue [%d]:[%s] from queue\r\n"), i, cmdqueue[i].cmd);
        // PR= readouts run every few seconds on their own, so only a confirmed
        // command that was sent on purpose clears the dropped flag (TASK-1431).
        if (!(cmd[0] == 'P' && cmd[1] == 'R')) clearCommandDropped();
        removeFromCmdQueue(i);
        break;
      // } else OTGWDebugTf(PSTR("Error: Did not find value [%s]==>[%d]:[%s]\r\n"), value, i, cmdqueue[i].cmd); 
    }
  }
  OTGWDebugFlush();
}


//===================[ Send buffer to OTGW ]=============================
/* 
  sendOTGW(const char* buf, int len) sends a string to the serial OTGW device.
  The buffer is send out to OTGW on the serial device instantly, as long as there is space in the buffer.
*/
void sendOTGW(const char* buf, int len)
{
  if (!isPICEnabled()) {
    OTGWDebugTln(F("sendOTGW: No PIC detected - command ignored"));
    return;
  }
  if (state.debug.bOTGWSimulation) {
    OTGWDebugTln(F("OTGW simulation active - serial send blocked"));
    sendEventToWebSocket_P('!', PSTR("OTGW simulation blocked serial send"));
    return;
  }

  // while (OTGWSerial.availableForWrite() < (len+2)) {
  //   //cannot write, buffer full, wait for some space in serial out buffer
  // feedWatchDog();     //this yields for other processes
  // }

  //Send the buffer to OTGW when the Serial interface is available
  if (OTGWSerial.availableForWrite()>=len+2) {
    //check the write buffer
    //OTGWDebugf("Serial Write Buffer space = [%d] - needed [%d]\r\n",OTGWSerial.availableForWrite(), (len+2));
    OTGWDebugT(F("Sending to Serial ["));
    for (int i = 0; i < len; i++) {
      OTGWDebug((char)buf[i]);
    }
    OTGWDebug(F("] (")); OTGWDebug(len); OTGWDebug(F(")")); OTGWDebugln();
        
    //write buffer to serial
    OTGWSerial.write(buf, len);
    OTGWSerial.write('\r');
    OTGWSerial.write('\n');
    OTGWSerial.flush();
    sendEventToWebSocket('>', buf, len);
  } else OTGWDebugln(F("Error: Write buffer not big enough!"));
}

// Hand one complete, NUL-terminated line to the OT parser.
// Forwarding to the ser2net clients is NOT done here: handleOTGW() passes every
// serial byte through to OTGWstream as it arrives, so that a payload without a
// line terminator still reaches the client and embedded CR/LF/NUL bytes survive
// (TASK-1109). Callers that synthesise lines without going through the serial
// read loop must write to OTGWstream themselves.
static void dispatchOTGWInputLine(const char* buf, size_t len)
{
  if (len == 0) return;

  blinkLEDnow(LED2);
  processOT(buf, len);
}

static bool readOTGWSimulationLine(File& replayFile, char* buffer, size_t bufferSize, size_t& lineLen)
{
  lineLen = 0;
  bool discardCurrentLine = false;

  while (replayFile.available()) {
    int inByte = replayFile.read();
    if (inByte < 0) break;

    char inChar = static_cast<char>(inByte);
    if (inChar == '\r' || inChar == '\n') {
      if (discardCurrentLine) {
        discardCurrentLine = false;
        lineLen = 0;
        continue;
      }
      if (lineLen == 0) continue;

      buffer[lineLen] = '\0';
      return true;
    }

    if (!discardCurrentLine) {
      if (lineLen < (bufferSize - 1)) {
        buffer[lineLen++] = inChar;
      } else {
        discardCurrentLine = true;
        lineLen = 0;
        DebugTln(F("OTGW simulation line too long, discarding line"));
      }
    }
    feedWatchDog();
  }

  if (!discardCurrentLine && lineLen > 0) {
    buffer[lineLen] = '\0';
    return true;
  }

  lineLen = 0;
  return false;
}

static void resetOTGWLineBuffers(size_t& bytesRead, size_t& bytesWrite, bool& discardCurrentReadLine)
{
  bytesRead = 0;
  bytesWrite = 0;
  discardCurrentReadLine = false;
}

static bool reopenOTGWSimulationFile(File& otgwSimulationFile)
{
  if (otgwSimulationFile) otgwSimulationFile.close();
  otgwSimulationFile = LittleFS.open(F("/otgw_simulation.log"), "r");
  return static_cast<bool>(otgwSimulationFile);
}

static bool replayNextOTGWSimulationLine(File& otgwSimulationFile, char* sReplay, size_t replaySize)
{
  size_t replayLen = 0;
  bool haveReplayLine = false;
  uint8_t replayPass = 0;

  while (!haveReplayLine && replayPass < 2) {
    haveReplayLine = readOTGWSimulationLine(otgwSimulationFile, sReplay, replaySize, replayLen);
    if (haveReplayLine) break;

    replayPass++;
    if (!reopenOTGWSimulationFile(otgwSimulationFile)) break;
  }

  if (haveReplayLine) {
    // Synthetic lines never pass the serial read loop, so they need their own
    // write to the ser2net clients (see dispatchOTGWInputLine).
    OTGWstream.writeWholeLines(reinterpret_cast<const uint8_t*>(sReplay), replayLen);
    OTGWstream.writeWholeLines(reinterpret_cast<const uint8_t*>("\r\n"), 2);
    dispatchOTGWInputLine(sReplay, replayLen);
    state.debug.iOTGWSimulationNextDueMs = millis() + state.debug.iOTGWSimulationIntervalMs;
    return true;
  }

  return false;
}

static bool handleOTGWSimulation(File& otgwSimulationFile,
                                 bool& otgwSimulationWasEnabled,
                                 size_t& bytesRead,
                                 size_t& bytesWrite,
                                 bool& discardCurrentReadLine,
                                 char* sReplay,
                                 size_t replaySize)
{
  if (!state.debug.bOTGWSimulation && otgwSimulationWasEnabled) {
    if (otgwSimulationFile) otgwSimulationFile.close();
    otgwSimulationWasEnabled = false;
    resetOTGWLineBuffers(bytesRead, bytesWrite, discardCurrentReadLine);
  }

  if (!state.debug.bOTGWSimulation) return false;

  if (!otgwSimulationWasEnabled) {
    if (otgwSimulationFile) otgwSimulationFile.close();
    otgwSimulationWasEnabled = true;
    resetOTGWLineBuffers(bytesRead, bytesWrite, discardCurrentReadLine);
    state.debug.iOTGWSimulationNextDueMs = 0;
  }

  while (OTGWSerial.available()) {
    OTGWSerial.read();
    feedWatchDog();
  }

  if (!LittleFSmounted) {
    DebugTln(F("OTGW simulation disabled: LittleFS not mounted"));
    sendEventToWebSocket_P('!', PSTR("OTGW simulation disabled [LittleFS unavailable]"));
    state.debug.bOTGWSimulation = false;
    if (otgwSimulationFile) otgwSimulationFile.close();
    otgwSimulationWasEnabled = false;
    return true;
  }

  if (!otgwSimulationFile && !reopenOTGWSimulationFile(otgwSimulationFile)) {
    DebugTln(F("OTGW simulation disabled: /otgw_simulation.log not found"));
    sendEventToWebSocket_P('!', PSTR("OTGW simulation disabled [/otgw_simulation.log missing]"));
    state.debug.bOTGWSimulation = false;
    otgwSimulationWasEnabled = false;
    return true;
  }

  if ((state.debug.iOTGWSimulationNextDueMs == 0) || (static_cast<int32_t>(millis() - state.debug.iOTGWSimulationNextDueMs) >= 0)) {
    if (!replayNextOTGWSimulationLine(otgwSimulationFile, sReplay, replaySize) && !otgwSimulationFile) {
      DebugTln(F("OTGW simulation disabled: replay file reopen failed"));
      sendEventToWebSocket_P('!', PSTR("OTGW simulation disabled [replay file reopen failed]"));
      state.debug.bOTGWSimulation = false;
      otgwSimulationWasEnabled = false;
      return true;
    }
  }

  return false;
}

//===================[ PS=1 Summary Parsing ]===============

/*
  PS=1 (Print Summary) mode field-to-MsgID mapping tables.
  When in PS=1 mode, the OTGW PIC firmware outputs a single comma-separated summary
  line per OpenTherm cycle. Two formats exist:
    - Old firmware (< v5): 25 comma-separated fields (24 commas)
    - New firmware (v5+) : 34 comma-separated fields (33 commas)
  Each entry is the OpenTherm MsgID for the corresponding field position.
*/
static const uint8_t PSSUMMARY_MSGIDS_OLD[25] PROGMEM = {
  /*  0 */ 0,   // Status flags         (flag8/flag8)
  /*  1 */ 1,   // TSet                 (f88)
  /*  2 */ 6,   // RBPflags             (flag8/flag8)
  /*  3 */ 14,  // MaxRelModLevelSetting(f88)
  /*  4 */ 15,  // MaxCapacityMinModLevel (u8/u8)
  /*  5 */ 16,  // TrSet                (f88)
  /*  6 */ 17,  // RelModLevel          (f88)
  /*  7 */ 18,  // CHPressure           (f88)
  /*  8 */ 24,  // Tr                   (f88)
  /*  9 */ 25,  // Tboiler              (f88)
  /* 10 */ 26,  // Tdhw                 (f88)
  /* 11 */ 27,  // Toutside             (f88)
  /* 12 */ 28,  // Tret                 (f88)
  /* 13 */ 48,  // TdhwSetUBTdhwSetLB   (s8/s8)
  /* 14 */ 49,  // MaxTSetUBMaxTSetLB   (s8/s8)
  /* 15 */ 56,  // TdhwSet              (f88)
  /* 16 */ 57,  // MaxTSet              (f88)
  /* 17 */ 116, // BurnerStarts         (u16)
  /* 18 */ 117, // CHPumpStarts         (u16)
  /* 19 */ 118, // DHWPumpValveStarts   (u16)
  /* 20 */ 119, // DHWBurnerStarts      (u16)
  /* 21 */ 120, // BurnerOperationHours (u16)
  /* 22 */ 121, // CHPumpOperationHours (u16)
  /* 23 */ 122, // DHWPumpValveOperationHours (u16)
  /* 24 */ 123  // DHWBurnerOperationHours    (u16)
};

static const uint8_t PSSUMMARY_MSGIDS_NEW[34] PROGMEM = {
  /*  0 */ 0,   // Status flags              (flag8/flag8)
  /*  1 */ 1,   // TSet                      (f88)
  /*  2 */ 6,   // RBPflags                  (flag8/flag8)
  /*  3 */ 7,   // CoolingControl            (f88)     [new in v5+]
  /*  4 */ 8,   // TsetCH2                   (f88)     [new in v5+]
  /*  5 */ 14,  // MaxRelModLevelSetting     (f88)
  /*  6 */ 15,  // MaxCapacityMinModLevel    (u8/u8)
  /*  7 */ 16,  // TrSet                     (f88)
  /*  8 */ 17,  // RelModLevel               (f88)
  /*  9 */ 18,  // CHPressure                (f88)
  /* 10 */ 19,  // DHWFlowRate               (f88)     [new in v5+]
  /* 11 */ 23,  // TrSetCH2                  (f88)     [new in v5+]
  /* 12 */ 24,  // Tr                        (f88)
  /* 13 */ 25,  // Tboiler                   (f88)
  /* 14 */ 26,  // Tdhw                      (f88)
  /* 15 */ 27,  // Toutside                  (f88)
  /* 16 */ 28,  // Tret                      (f88)
  /* 17 */ 31,  // TflowCH2                  (f88)     [new in v5+]
  /* 18 */ 33,  // Texhaust                  (s16)     [new in v5+]
  /* 19 */ 48,  // TdhwSetUBTdhwSetLB        (s8/s8)
  /* 20 */ 49,  // MaxTSetUBMaxTSetLB        (s8/s8)
  /* 21 */ 56,  // TdhwSet                   (f88)
  /* 22 */ 57,  // MaxTSet                   (f88)
  /* 23 */ 70,  // StatusVH                  (flag8/flag8) [new in v5+]
  /* 24 */ 71,  // ControlSetpointVH         (u8)      [new in v5+]
  /* 25 */ 77,  // RelativeVentilation       (u8)      [new in v5+]
  /* 26 */ 116, // BurnerStarts              (u16)
  /* 27 */ 117, // CHPumpStarts              (u16)
  /* 28 */ 118, // DHWPumpValveStarts        (u16)
  /* 29 */ 119, // DHWBurnerStarts           (u16)
  /* 30 */ 120, // BurnerOperationHours      (u16)
  /* 31 */ 121, // CHPumpOperationHours      (u16)
  /* 32 */ 122, // DHWPumpValveOperationHours(u16)
  /* 33 */ 123  // DHWBurnerOperationHours   (u16)
};

static void enterPSMode(PGM_P debugMessage, PGM_P eventMessage, bool resetMsgLastUpdated)
{
  if (!state.otgw.bPSmode && debugMessage) {
    OTGWDebugTln(reinterpret_cast<const __FlashStringHelper*>(debugMessage));
  }

  state.otgw.bPSmode = true;
  state.statusMessage = StatusMessage::PSModeActive;

  if (resetMsgLastUpdated) {
    clearMsgLastUpdated();
  }

  if (eventMessage) {
    sendEventToWebSocket_P('*', eventMessage);
  }
}

static void leavePSMode(PGM_P debugMessage, PGM_P eventMessage)
{
  if (state.otgw.bPSmode && debugMessage) {
    OTGWDebugTln(reinterpret_cast<const __FlashStringHelper*>(debugMessage));
  }

  state.otgw.bPSmode = false;
  if (state.statusMessage == StatusMessage::PSModeActive) {
    state.statusMessage = StatusMessage::None;
  }

  if (eventMessage) {
    sendEventToWebSocket_P('*', eventMessage);
  }
}

static bool parseStrictSignedLong(const char *text, long minValue, long maxValue, long &value)
{
  if (!text || *text == '\0') return false;

  char *endPtr = nullptr;
  long parsedValue = strtol(text, &endPtr, 10);
  if ((endPtr == text) || (*endPtr != '\0') || (parsedValue < minValue) || (parsedValue > maxValue)) {
    return false;
  }

  value = parsedValue;
  return true;
}

static bool parseStrictUnsignedLong(const char *text, unsigned long maxValue, unsigned long &value)
{
  if (!text || *text == '\0' || *text == '-') return false;

  char *endPtr = nullptr;
  unsigned long parsedValue = strtoul(text, &endPtr, 10);
  if ((endPtr == text) || (*endPtr != '\0') || (parsedValue > maxValue)) {
    return false;
  }

  value = parsedValue;
  return true;
}

static bool parseStrictFloat(const char *text, float &value)
{
  if (!text || *text == '\0') return false;

  char *endPtr = nullptr;
  double parsedValue = strtod(text, &endPtr);
  if ((endPtr == text) || (*endPtr != '\0')) {
    return false;
  }

  value = static_cast<float>(parsedValue);
  return true;
}

static bool splitPSSummaryPair(const char *text, char separator,
                               char *left, size_t leftSize,
                               char *right, size_t rightSize)
{
  if (!text || !left || !right || leftSize == 0 || rightSize == 0) return false;

  const char *separatorPos = strchr(text, separator);
  if (!separatorPos || strchr(separatorPos + 1, separator)) return false;

  const size_t leftLen = static_cast<size_t>(separatorPos - text);
  const size_t rightLen = strlen(separatorPos + 1);
  if (leftLen == 0 || rightLen == 0 || leftLen >= leftSize || rightLen >= rightSize) return false;

  memcpy(left, text, leftLen);
  left[leftLen] = '\0';
  strlcpy(right, separatorPos + 1, rightSize);
  return true;
}

static bool parsePSSummaryS8S8(const char *text, int8_t &upperByte, int8_t &lowerByte)
{
  char left[12] {0};
  char right[12] {0};
  long leftValue = 0;
  long rightValue = 0;
  if (!splitPSSummaryPair(text, '/', left, sizeof(left), right, sizeof(right))) return false;
  if (!parseStrictSignedLong(left, -128, 127, leftValue)) return false;
  if (!parseStrictSignedLong(right, -128, 127, rightValue)) return false;
  upperByte = static_cast<int8_t>(leftValue);
  lowerByte = static_cast<int8_t>(rightValue);
  return true;
}

static bool parsePSSummaryU8U8(const char *text, uint8_t &upperByte, uint8_t &lowerByte)
{
  char left[12] {0};
  char right[12] {0};
  unsigned long leftValue = 0;
  unsigned long rightValue = 0;
  if (!splitPSSummaryPair(text, '/', left, sizeof(left), right, sizeof(right))) return false;
  if (!parseStrictUnsignedLong(left, 255UL, leftValue)) return false;
  if (!parseStrictUnsignedLong(right, 255UL, rightValue)) return false;
  upperByte = static_cast<uint8_t>(leftValue);
  lowerByte = static_cast<uint8_t>(rightValue);
  return true;
}

static bool parseBinaryOctet(const char *text, uint8_t &value)
{
  if (!text || strlen(text) != 8) return false;

  value = 0;
  for (uint8_t i = 0; i < 8; i++) {
    if (text[i] != '0' && text[i] != '1') return false;
    value = static_cast<uint8_t>((value << 1) | (text[i] - '0'));
  }
  return true;
}

static bool parsePSSummaryFlag8Flag8(const char *text, uint8_t &upperByte, uint8_t &lowerByte)
{
  char left[9] {0};
  char right[9] {0};
  if (!splitPSSummaryPair(text, '/', left, sizeof(left), right, sizeof(right))) return false;
  if (!parseBinaryOctet(left, upperByte)) return false;
  if (!parseBinaryOctet(right, lowerByte)) return false;
  return true;
}

static void updatePSSummaryFloatState(uint8_t msgid, float fval)
{
  switch (msgid) {
    case  1: OTcurrentSystemState.TSet                  = fval; break;
    case  7: OTcurrentSystemState.CoolingControl        = fval; break;
    case  8: OTcurrentSystemState.TsetCH2               = fval; break;
    case 14: OTcurrentSystemState.MaxRelModLevelSetting = fval; break;
    case 16: OTcurrentSystemState.TrSet                 = fval; break;
    case 17: OTcurrentSystemState.RelModLevel           = fval; break;
    case 18: OTcurrentSystemState.CHPressure            = fval; break;
    case 19: OTcurrentSystemState.DHWFlowRate           = fval; break;
    case 23: OTcurrentSystemState.TrSetCH2              = fval; break;
    case 24: OTcurrentSystemState.Tr                    = fval; break;
    case 25: OTcurrentSystemState.Tboiler               = fval; break;
    case 26: OTcurrentSystemState.Tdhw                  = fval; break;
    case 27: OTcurrentSystemState.Toutside              = fval; break;
    case 28: OTcurrentSystemState.Tret                  = fval; break;
    case 31: OTcurrentSystemState.TflowCH2              = fval; break;
    case 56: OTcurrentSystemState.TdhwSet               = fval; break;
    case 57: OTcurrentSystemState.MaxTSet               = fval; break;
    default: break;
  }
}

static void updatePSSummaryU16State(uint8_t msgid, uint16_t value)
{
  switch (msgid) {
    case 116: OTcurrentSystemState.BurnerStarts               = value; break;
    case 117: OTcurrentSystemState.CHPumpStarts               = value; break;
    case 118: OTcurrentSystemState.DHWPumpValveStarts         = value; break;
    case 119: OTcurrentSystemState.DHWBurnerStarts            = value; break;
    case 120: OTcurrentSystemState.BurnerOperationHours       = value; break;
    case 121: OTcurrentSystemState.CHPumpOperationHours       = value; break;
    case 122: OTcurrentSystemState.DHWPumpValveOperationHours = value; break;
    case 123: OTcurrentSystemState.DHWBurnerOperationHours    = value; break;
    default:  break;
  }
}

static void publishPSSummarySplitBytes(const char *label, const char *hbSuffix, const char *lbSuffix,
                                       const char *hbValue, const char *lbValue)
{
  char topicBuf[MQTT_TOPIC_MAX_LEN];
  strlcpy(topicBuf, label, sizeof(topicBuf));
  strlcat(topicBuf, hbSuffix, sizeof(topicBuf));
  sendMQTTData(topicBuf, hbValue);
  strlcpy(topicBuf, label, sizeof(topicBuf));
  strlcat(topicBuf, lbSuffix, sizeof(topicBuf));
  sendMQTTData(topicBuf, lbValue);
}

static void ensurePSSummaryDiscovery(uint8_t msgid)
{
  // Non-blocking: just mark pending; drainOnePendingDiscovery() publishes later.
  if (settings.mqtt.bEnable && !getMQTTConfigDone(msgid)) {
    setMQTTConfigPending(msgid);
  }
}

static void logPSSummaryField(const char *label, const char *rawField)
{
  ClrLog();
  AddLogf_P(PSTR("PS1 %-20s = %s"), label, rawField);
  AddLogln();
  sendLogToWebSocket(ot_log_buffer);
  ClrLog();
}

static bool publishPSSummaryFieldValue(uint8_t msgid, uint8_t valueType, const char *label, const char *rawField)
{
  char valueBuf[12] {0};
  const uint16_t trackedNow = currentTrackedSeconds();

  // ADR-066 (PS=1 amendment): Caller already populated the global OTlookupitem
  // via PROGMEM_readAnything(&OTmap[msgid], ...) before invoking us. Use it to
  // gate base-topic publication and OTcurrentSystemState updates so the PS=1
  // path matches the live OT-bus master-topic invariant. setMsgLastUpdated is
  // intentionally left ungated (cosmetic epoch tick, consistent with
  // OTGW-Core.ino:4034 in the live-bus path). The ot_flag8flag8 case keeps its
  // own per-MsgID handling (status-flag semantics) and is not gated here.
  const bool validForMaster = is_msgid_valid_for_master_topic_in_ps_summary(OTlookupitem);
  if (!validForMaster) {
    DebugTf(PSTR("PS=1 master-topic gate suppressed MsgID %u (%s): bSlaveEchoesValue=false\r\n"),
            msgid, label);
  }

  switch (valueType) {
    case ot_f88: {
      float value = 0.0f;
      if (!parseStrictFloat(rawField, value)) return false;
      dtostrf(value, 3, 2, valueBuf);
      if (validForMaster) sendMQTTData(label, valueBuf);
      setMsgLastUpdated(msgid, trackedNow);
      if (validForMaster) updatePSSummaryFloatState(msgid, value);
      return true;
    }

    case ot_s16: {
      long parsedValue = 0;
      if (!parseStrictSignedLong(rawField, -32768L, 32767L, parsedValue)) return false;
      itoa(static_cast<int16_t>(parsedValue), valueBuf, 10);
      if (validForMaster) sendMQTTData(label, valueBuf);
      setMsgLastUpdated(msgid, trackedNow);
      if (validForMaster && msgid == 33) OTcurrentSystemState.Texhaust = static_cast<int16_t>(parsedValue);
      return true;
    }

    case ot_u16: {
      unsigned long parsedValue = 0;
      if (!parseStrictUnsignedLong(rawField, 65535UL, parsedValue)) return false;
      utoa(static_cast<uint16_t>(parsedValue), valueBuf, 10);
      if (validForMaster) sendMQTTData(label, valueBuf);
      setMsgLastUpdated(msgid, trackedNow);
      if (validForMaster) updatePSSummaryU16State(msgid, static_cast<uint16_t>(parsedValue));
      return true;
    }

    case ot_s8s8: {
      int8_t upperByte = 0;
      int8_t lowerByte = 0;
      if (!parsePSSummaryS8S8(rawField, upperByte, lowerByte)) return false;
      char lowerValueBuf[12] {0};
      itoa(upperByte, valueBuf, 10);
      itoa(lowerByte, lowerValueBuf, 10);
      if (validForMaster) publishPSSummarySplitBytes(label, "_value_hb", "_value_lb", valueBuf, lowerValueBuf);
      setMsgLastUpdated(msgid, trackedNow);
      if (validForMaster) {
        if (msgid == 48) OTcurrentSystemState.TdhwSetUBTdhwSetLB = ((uint8_t)upperByte << 8) | (uint8_t)lowerByte;
        else if (msgid == 49) OTcurrentSystemState.MaxTSetUBMaxTSetLB = ((uint8_t)upperByte << 8) | (uint8_t)lowerByte;
      }
      return true;
    }

    case ot_u8u8: {
      uint8_t upperByte = 0;
      uint8_t lowerByte = 0;
      if (!parsePSSummaryU8U8(rawField, upperByte, lowerByte)) return false;
      char lowerValueBuf[12] {0};
      utoa(upperByte, valueBuf, 10);
      utoa(lowerByte, lowerValueBuf, 10);
      if (validForMaster) publishPSSummarySplitBytes(label, "_value_hb", "_value_lb", valueBuf, lowerValueBuf);
      setMsgLastUpdated(msgid, trackedNow);
      if (validForMaster && msgid == 15) OTcurrentSystemState.MaxCapacityMinModLevel = ((uint16_t)upperByte << 8) | lowerByte;
      return true;
    }

    case ot_u8: {
      unsigned long parsedValue = 0;
      if (!parseStrictUnsignedLong(rawField, 255UL, parsedValue)) return false;
      utoa(static_cast<uint8_t>(parsedValue), valueBuf, 10);
      if (validForMaster) sendMQTTData(label, valueBuf);
      setMsgLastUpdated(msgid, trackedNow);
      if (validForMaster) {
        if (msgid == 71) OTcurrentSystemState.ControlSetpointVH = static_cast<uint8_t>(parsedValue);
        else if (msgid == 77) OTcurrentSystemState.RelativeVentilation = static_cast<uint8_t>(parsedValue);
      }
      return true;
    }

    case ot_flag8flag8: {
      uint8_t upperByte = 0;
      uint8_t lowerByte = 0;
      if (!parsePSSummaryFlag8Flag8(rawField, upperByte, lowerByte)) return false;
      setMsgLastUpdated(msgid, trackedNow);
      switch (msgid) {
        case 0:
          OTcurrentSystemState.Statusflags = publishCombinedStatusState(upperByte, lowerByte);
          break;
        case 6: {
          // TASK-401: feed previous HB/LB into publishRBPFlagsState so per-bit gate works via PS summary path too.
          const uint16_t prevCombined = OTcurrentSystemState.RBPflags;
          const uint8_t  prevTransfer  = (uint8_t)((prevCombined >> 8) & 0xFF);
          const uint8_t  prevReadWrite = (uint8_t)(prevCombined & 0xFF);
          OTcurrentSystemState.RBPflags = publishRBPFlagsState(upperByte, lowerByte, prevTransfer, prevReadWrite);
          sRBPflagsKnown = true;   // TASK-3476
          break;
        }
        case 70:
          OTcurrentSystemState.StatusVH = publishCombinedStatusVHState(upperByte, lowerByte);
          break;
        default:
          sendMQTTData(label, rawField);
          break;
      }
      return true;
    }

    default:
      return false;
  }
}

/*
  Process a PS=1 (Print Summary) comma-separated summary line from the OTGW PIC firmware.
  Parses each field, updates OTcurrentSystemState, and publishes to MQTT.
  Old firmware (< v5): 25 fields / 24 commas.
  New firmware (v5+) : 34 fields / 33 commas.
*/
static void notePSSummaryBusTraffic();

void processPSSummary(const char *buf, int len) {
  int commaCount = 0;
  for (int i = 0; i < len; i++) {
    if (buf[i] == ',') commaCount++;
  }

  const bool bFW5 = (commaCount == 33);
  if (commaCount != 24 && commaCount != 33) return;

  // TASK-3936 (GH #753): a valid PS=1 summary is live bus traffic for both sides.
  notePSSummaryBusTraffic();

  enterPSMode(PSTR("PS mode auto-detected as ON (comma-separated summary)"), nullptr, false);

  const uint8_t *msgIdTable = bFW5 ? PSSUMMARY_MSGIDS_NEW : PSSUMMARY_MSGIDS_OLD;
  const uint8_t tableSize   = bFW5 ? 34 : 25;
  const char *p = buf;
  const char *end = buf + len;
  int idx = 0;
  char fBuf[22];
  char vBuf[12];

  while (p <= end && idx < tableSize) {
    const char *comma = (const char*)memchr(p, ',', end - p);
    const int fieldLen = (comma != nullptr) ? (int)(comma - p) : (int)(end - p);

    if (fieldLen > 0 && fieldLen < (int)sizeof(fBuf)) {
      memcpy(fBuf, p, fieldLen);
      fBuf[fieldLen] = '\0';

      const uint8_t msgid = pgm_read_byte(&msgIdTable[idx]);
      if (msgid <= OT_MSGID_MAX) {
        PROGMEM_readAnything(&OTmap[msgid], OTlookupitem);
        const char *label = OTlookupitem.label;
        // ADR-076 (extended in TASK-644): scope mqttPendingSlot commit to this
        // frame. shouldPublishMQTTForPSField installs pending; capture the
        // pre-publish success count, run the publish path, then commit if any
        // sendMQTTData succeeded — else clear the pending so a later unrelated
        // publish cannot silently commit it.
        const uint32_t preSuccessCount = mqttSendSuccessCount;
        OTPublishGate psGate(shouldPublishMQTTForPSField(msgid));

        if (publishPSSummaryFieldValue(msgid, OTlookupitem.type, label, fBuf)) {
          ensurePSSummaryDiscovery(msgid);
          logPSSummaryField(label, fBuf);
        }

        if (mqttPendingSlot.pending) {
          if (mqttSendSuccessCount > preSuccessCount) confirmMQTTPublishSlot();
          else                                        mqttPendingSlot.pending = false;
        }
      }
    }

    if (comma == nullptr) break;
    p = comma + 1;
    idx++;
  }

  OTGWDebugTf(PSTR("PS=1 summary parsed: %d fields (%s firmware)\r\n"), idx + 1, bFW5 ? "v5+" : "<v5");
}

//===================[ OT Message Processing ]===============

/*
  This function checks if the string received is a valid "raw OT message".
  Raw OTmessages are 9 chars long and start with TBARE when talking to OTGW PIC.
  Message is not an OTmessage if length is not 9 long OR 3th char is ':' (= OTGW command response)
*/
bool isvalidotmsg(const char *buf, int len){
  bool _ret =  (len==9);    //check 9 chars long
  _ret &= (buf[2]!=':');    //not a otgw command response 
  char c = buf[0];
  _ret &= (c=='T' || c=='B' || c=='A' || c=='R' || c=='E'); //1 char matches any of 'B', 'T', 'A', 'R' or 'E'
  return _ret;
}

static bool decodeAndPublishStatusAndConfigValue(OpenThermMessageID msgId)
{
  switch (msgId) {
    case OT_Statusflags:                            print_status(OTcurrentSystemState.Statusflags); return true;
    case OT_ASFflags:                               print_ASFflags(OTcurrentSystemState.ASFflags); return true;
    case OT_MasterConfigMemberIDcode:               print_mastermemberid(OTcurrentSystemState.MasterConfigMemberIDcode); return true;
    case OT_SlaveConfigMemberIDcode:                print_slavememberid(OTcurrentSystemState.SlaveConfigMemberIDcode); return true;
    case OT_Command:                                print_command(OTcurrentSystemState.Command );  return true;
    case OT_RBPflags:                               print_RBPflags(OTcurrentSystemState.RBPflags); return true;
    case OT_TSP:                                    print_u8u8(OTcurrentSystemState.TSP); return true;
    case OT_TSPindexTSPvalue:                       print_u8u8(OTcurrentSystemState.TSPindexTSPvalue); return true;
    case OT_FHBsize:                                print_u8u8(OTcurrentSystemState.FHBsize); return true;
    case OT_FHBindexFHBvalue:                       print_u8u8(OTcurrentSystemState.FHBindexFHBvalue); return true;
    case OT_MaxCapacityMinModLevel:                 print_u8u8(OTcurrentSystemState.MaxCapacityMinModLevel); return true;
    case OT_Date:                                   print_date(OTcurrentSystemState.Date); return true;
    case OT_Year:                                   print_u16(OTcurrentSystemState.Year); return true;
    case OT_TdhwSetUBTdhwSetLB:                     print_s8s8(OTcurrentSystemState.TdhwSetUBTdhwSetLB ); return true;
    case OT_MaxTSetUBMaxTSetLB:                     print_s8s8(OTcurrentSystemState.MaxTSetUBMaxTSetLB); return true;
    case OT_HcratioUBHcratioLB:                     print_s8s8(OTcurrentSystemState.HcratioUBHcratioLB); return true;
    case OT_Remoteparameter4boundaries:             print_s8s8(OTcurrentSystemState.Remoteparameter4boundaries); return true;
    case OT_Remoteparameter5boundaries:             print_s8s8(OTcurrentSystemState.Remoteparameter5boundaries); return true;
    case OT_Remoteparameter6boundaries:             print_s8s8(OTcurrentSystemState.Remoteparameter6boundaries); return true;
    case OT_Remoteparameter7boundaries:             print_s8s8(OTcurrentSystemState.Remoteparameter7boundaries); return true;
    case OT_Remoteparameter8boundaries:             print_s8s8(OTcurrentSystemState.Remoteparameter8boundaries); return true;
    case OT_RemoteOverrideFunction:                 print_remoteoverridefunction(OTcurrentSystemState.RemoteOverrideFunction); return true;
    case OT_OEMDiagnosticCode:                      print_u16(OTcurrentSystemState.OEMDiagnosticCode); return true;
    case OT_OpenThermVersionMaster:                 print_f88(OTcurrentSystemState.OpenThermVersionMaster); return true;
    case OT_OpenThermVersionSlave:                  print_f88(OTcurrentSystemState.OpenThermVersionSlave); return true;
    case OT_MasterVersion:                          print_u8u8(OTcurrentSystemState.MasterVersion ); return true;
    case OT_SlaveVersion:                           print_u8u8(OTcurrentSystemState.SlaveVersion); return true;
    case OT_Brand:                                  print_u8u8(OTcurrentSystemState.Brand); return true;
    case OT_BrandVersion:                           print_u8u8(OTcurrentSystemState.BrandVersion); return true;
    case OT_BrandSerialNumber:                      print_u8u8(OTcurrentSystemState.BrandSerialNumber); return true;
    default:
      return false;
  }
}

static bool decodeAndPublishTemperatureAndSensorValue(OpenThermMessageID msgId)
{
  switch (msgId) {
    case OT_TSet:                                   print_f88(OTcurrentSystemState.TSet); return true;
    case OT_CoolingControl:                         print_f88(OTcurrentSystemState.CoolingControl); return true;
    case OT_TsetCH2:                                print_f88(OTcurrentSystemState.TsetCH2); return true;
    case OT_TrOverride:                             print_f88(OTcurrentSystemState.TrOverride); return true;
    case OT_MaxRelModLevelSetting:                  print_f88(OTcurrentSystemState.MaxRelModLevelSetting); return true;
    case OT_TrSet:                                  print_f88(OTcurrentSystemState.TrSet); return true;
    case OT_TrSetCH2:                               print_f88(OTcurrentSystemState.TrSetCH2); return true;
    case OT_RelModLevel:                            print_f88(OTcurrentSystemState.RelModLevel); return true;
    case OT_CHPressure:                             print_f88(OTcurrentSystemState.CHPressure); return true;
    case OT_DHWFlowRate:                            print_f88(OTcurrentSystemState.DHWFlowRate); return true;
    case OT_Tr:                                     print_f88(OTcurrentSystemState.Tr); return true;
    case OT_Tboiler:                                print_f88(OTcurrentSystemState.Tboiler);return true;
    case OT_Tdhw:                                   print_f88(OTcurrentSystemState.Tdhw); return true;
    case OT_Toutside:                               print_f88(OTcurrentSystemState.Toutside); return true;
    case OT_Tret:                                   print_f88(OTcurrentSystemState.Tret); return true;
    case OT_Tsolarstorage:                          print_f88(OTcurrentSystemState.Tsolarstorage); return true;
    case OT_Tsolarcollector:                        print_s16(OTcurrentSystemState.Tsolarcollector); return true;
    case OT_TflowCH2:                               print_f88(OTcurrentSystemState.TflowCH2); return true;
    case OT_Tdhw2:                                  print_f88(OTcurrentSystemState.Tdhw2 ); return true;
    case OT_Texhaust:                               print_s16(OTcurrentSystemState.Texhaust); return true;
    case OT_Theatexchanger:                         print_f88(OTcurrentSystemState.Theatexchanger); return true;
    case OT_TdhwSet:                                print_f88(OTcurrentSystemState.TdhwSet); return true;
    case OT_MaxTSet:                                print_f88(OTcurrentSystemState.MaxTSet); return true;
    case OT_Hcratio:                                print_f88(OTcurrentSystemState.Hcratio); return true;
    case OT_Remoteparameter4:                       print_f88(OTcurrentSystemState.Remoteparameter4); return true;
    case OT_Remoteparameter5:                       print_f88(OTcurrentSystemState.Remoteparameter5); return true;
    case OT_Remoteparameter6:                       print_f88(OTcurrentSystemState.Remoteparameter6); return true;
    case OT_Remoteparameter7:                       print_f88(OTcurrentSystemState.Remoteparameter7); return true;
    case OT_Remoteparameter8:                       print_f88(OTcurrentSystemState.Remoteparameter8); return true;
    case OT_BurnerStarts:                           print_u16(OTcurrentSystemState.BurnerStarts); return true;
    case OT_CHPumpStarts:                           print_u16(OTcurrentSystemState.CHPumpStarts); return true;
    case OT_DHWPumpValveStarts:                     print_u16(OTcurrentSystemState.DHWPumpValveStarts); return true;
    case OT_DHWBurnerStarts:                        print_u16(OTcurrentSystemState.DHWBurnerStarts); return true;
    case OT_BurnerOperationHours:                   print_u16(OTcurrentSystemState.BurnerOperationHours); return true;
    case OT_CHPumpOperationHours:                   print_u16(OTcurrentSystemState.CHPumpOperationHours); return true;
    case OT_DHWPumpValveOperationHours:             print_u16(OTcurrentSystemState.DHWPumpValveOperationHours); return true;
    case OT_DHWBurnerOperationHours:                print_u16(OTcurrentSystemState.DHWBurnerOperationHours); return true;
    case OT_FanSpeed:                               print_u8u8(OTcurrentSystemState.FanSpeed); return true;
    case OT_ElectricalCurrentBurnerFlame:           print_f88(OTcurrentSystemState.ElectricalCurrentBurnerFlame); return true;
    case OT_TRoomCH2:                               print_f88(OTcurrentSystemState.TRoomCH2); return true;
    case OT_RelativeHumidity:                       print_f88(OTcurrentSystemState.RelativeHumidity); return true;
    case OT_TrOverride2:                            print_f88(OTcurrentSystemState.TrOverride2); return true;
    case OT_CoolingOperationHours:                  print_u16(OTcurrentSystemState.CoolingOperationHours); return true;
    case OT_PowerCycles:                            print_u16(OTcurrentSystemState.PowerCycles); return true;
    case OT_ElectricityProducerStarts:              print_u16(OTcurrentSystemState.ElectricityProducerStarts); return true;
    case OT_ElectricityProducerHours:               print_u16(OTcurrentSystemState.ElectricityProducerHours); return true;
    case OT_ElectricityProduction:                  print_u16(OTcurrentSystemState.ElectricityProduction); return true;
    case OT_CumulativeElectricityProduction:        print_u16(OTcurrentSystemState.CumulativeElectricityProduction); return true;
    case OT_BurnerUnsuccessfulStarts:               print_u16(OTcurrentSystemState.BurnerUnsuccessfulStarts); return true;
    case OT_FlameSignalTooLow:                      print_u16(OTcurrentSystemState.FlameSignalTooLow); return true;
    default:
      return false;
  }
}

static bool decodeAndPublishVentilationValue(OpenThermMessageID msgId)
{
  switch (msgId) {
    case OT_StatusVH:                               print_statusVH(OTcurrentSystemState.StatusVH); return true;
    case OT_ControlSetpointVH:                      print_u8_lb(OTcurrentSystemState.ControlSetpointVH); return true;
    case OT_ASFFaultCodeVH:                         print_flag8u8(OTcurrentSystemState.ASFFaultCodeVH); return true;
    case OT_DiagnosticCodeVH:                       print_u16(OTcurrentSystemState.DiagnosticCodeVH); return true;
    case OT_ConfigMemberIDVH:                       print_vh_configmemberid(OTcurrentSystemState.ConfigMemberIDVH); return true;
    case OT_OpenthermVersionVH:                     print_f88(OTcurrentSystemState.OpenthermVersionVH); return true;
    case OT_VersionTypeVH:                          print_u8u8(OTcurrentSystemState.VersionTypeVH ); return true;
    case OT_RelativeVentilation:                    print_u8_lb(OTcurrentSystemState.RelativeVentilation); return true;
    case OT_RelativeHumidityExhaustAir:             print_u8_lb(OTcurrentSystemState.RelativeHumidityExhaustAir); return true;
    case OT_CO2LevelExhaustAir:                     print_u16(OTcurrentSystemState.CO2LevelExhaustAir); return true;
    case OT_SupplyInletTemperature:                 print_f88(OTcurrentSystemState.SupplyInletTemperature); return true;
    case OT_SupplyOutletTemperature:                print_f88(OTcurrentSystemState.SupplyOutletTemperature); return true;
    case OT_ExhaustInletTemperature:                print_f88(OTcurrentSystemState.ExhaustInletTemperature); return true;
    case OT_ExhaustOutletTemperature:               print_f88(OTcurrentSystemState.ExhaustOutletTemperature); return true;
    case OT_ActualExhaustFanSpeed:                  print_u16(OTcurrentSystemState.ActualExhaustFanSpeed); return true;
    case OT_ActualSupplyFanSpeed:                   print_u16(OTcurrentSystemState.ActualSupplyFanSpeed); return true;
    case OT_RemoteParameterSettingVH:               print_vh_remoteparametersetting(OTcurrentSystemState.RemoteParameterSettingVH); return true;
    case OT_NominalVentilationValue:                print_u8_hb(OTcurrentSystemState.NominalVentilationValue); return true;
    case OT_TSPNumberVH:                            print_u8u8(OTcurrentSystemState.TSPNumberVH); return true;
    case OT_TSPEntryVH:                             print_u8u8(OTcurrentSystemState.TSPEntryVH); return true;
    case OT_FaultBufferSizeVH:                      print_u8u8(OTcurrentSystemState.FaultBufferSizeVH); return true;
    case OT_FaultBufferEntryVH:                     print_u8u8(OTcurrentSystemState.FaultBufferEntryVH); return true;
    default:
      return false;
  }
}

static bool decodeAndPublishSpecialValue(OpenThermMessageID msgId)
{
  switch (msgId) {
    case OT_DayTime:                                print_daytime(OTcurrentSystemState.DayTime); return true;
    case OT_RFstrengthbatterylevel:                 print_rf_sensor_status_information(OTcurrentSystemState.RFstrengthbatterylevel); return true;
    case OT_OperatingMode_HC1_HC2_DHW:              print_remote_override_operating_mode(OTcurrentSystemState.OperatingMode_HC1_HC2_DHW ); return true;
    default:
      return false;
  }
}

static bool decodeAndPublishSolarStorageValue(OpenThermMessageID msgId)
{
  switch (msgId) {
    case OT_SolarStorageMaster:                     print_solar_storage_status(OTcurrentSystemState.SolarStorageStatus ); return true;
    case OT_SolarStorageASFflags:                   print_flag8u8(OTcurrentSystemState.SolarStorageASFflags); return true;
    case OT_SolarStorageSlaveConfigMemberIDcode:    print_solarstorage_slavememberid(OTcurrentSystemState.SolarStorageSlaveConfigMemberIDcode); return true;
    case OT_SolarStorageVersionType:                print_u8u8(OTcurrentSystemState.SolarStorageVersionType); return true;
    case OT_SolarStorageTSP:                        print_u8u8(OTcurrentSystemState.SolarStorageTSP ); return true;
    case OT_SolarStorageTSPindexTSPvalue:           print_u8u8(OTcurrentSystemState.SolarStorageTSPindexTSPvalue ); return true;
    case OT_SolarStorageFHBsize:                    print_u8u8(OTcurrentSystemState.SolarStorageFHBsize ); return true;
    case OT_SolarStorageFHBindexFHBvalue:           print_u8u8(OTcurrentSystemState.SolarStorageFHBindexFHBvalue ); return true;
    default:
      return false;
  }
}

static bool decodeAndPublishVendorValue(OpenThermMessageID msgId)
{
  switch (msgId) {
    case OT_RemehadFdUcodes:                        print_u8u8(OTcurrentSystemState.RemehadFdUcodes); return true;
    case OT_RemehaServicemessage:                   print_u8u8(OTcurrentSystemState.RemehaServicemessage); return true;
    case OT_RemehaDetectionConnectedSCU:            print_u8u8(OTcurrentSystemState.RemehaDetectionConnectedSCU); return true;
    default:
      return false;
  }
}
static void decodeAndPublishOTValue()
{
  if (isMsgIdReservedInActiveProfile(OTdata.id)) {
    char activeProfileName[20] {0};
    copyProgmemString(activeProfileName, sizeof(activeProfileName), activeOTSpecProfileName_P());
    AddLogf_P(PSTR("Reserved in %s profile (legacy pre-v4.2 ID %u ignored)"),
              activeProfileName,
              (unsigned)OTdata.id);
    return;
  }

  const OpenThermMessageID msgId = static_cast<OpenThermMessageID>(OTdata.id);

  if (decodeAndPublishStatusAndConfigValue(msgId)) return;
  if (decodeAndPublishTemperatureAndSensorValue(msgId)) return;
  if (decodeAndPublishVentilationValue(msgId)) return;
  if (decodeAndPublishSpecialValue(msgId)) return;
  if (decodeAndPublishSolarStorageValue(msgId)) return;
  if (decodeAndPublishVendorValue(msgId)) return;

  AddLogf("Unknown message [%02d] value [%04X] f8.8 [%3.2f] u16 [%d] s16 [%d]",
          OTdata.id,
          OTdata.value,
          OTdata.f88(),
          OTdata.u16(),
          OTdata.s16());
}

// ---------------------------------------------------------------------------
// TASK-397: sub-trace inside processOT() to isolate heap/time cost of the
// three main sub-phases: decodeAndPublishOTValue, sendLogToWebSocket, and
// everything else. Toggle with #define OTPROCESS_TRACE; set to 0 to compile
// out entirely. Output is per-OT-frame so volume mirrors OT message rate
// (~10/sec at idle). Each probe logs: phase name, duration since last probe,
// current heap, current max block, delta heap vs baseline at frame entry.
// ---------------------------------------------------------------------------
#define OTPROCESS_TRACE 0

#if OTPROCESS_TRACE
  #define OTTRACE(name) do { \
      uint32_t _now = micros(); \
      uint32_t _h = ESP.getFreeHeap(); \
      DebugTf(PSTR("[ot] %s %luus heap=%u max=%u dHeap=%d (src=%c id=%u)\r\n"), \
              name, (unsigned long)(_now - _otPrev), \
              (unsigned)_h, \
              (unsigned)ESP.getMaxFreeBlockSize(), \
              (int)_h - (int)_otBaselineHeap, \
              buf[0], (unsigned)OTdata.id); \
      _otPrev = _now; \
    } while(0)
#else
  #define OTTRACE(name) ((void)0)
#endif

// --- PIC short-token dispatch table (TASK-680) ---------------------------
// Collapses 12 uniform else-if branches in processOT into one PROGMEM lookup.
// Each branch was: Debugln(F(msg)) + reportOTGWEvent_P(PSTR(msg), severity, true).
// Severity '!' = command error, '*' = status notification. All branches set
// suppressDuringStartup=true; that flag remains hard-coded in the helper.
static const char OTGW_TOK_NG[]   PROGMEM = "NG";
static const char OTGW_TOK_SE[]   PROGMEM = "SE";
static const char OTGW_TOK_BV[]   PROGMEM = "BV";
static const char OTGW_TOK_OR[]   PROGMEM = "OR";
static const char OTGW_TOK_NS[]   PROGMEM = "NS";
static const char OTGW_TOK_NF[]   PROGMEM = "NF";
static const char OTGW_TOK_OE[]   PROGMEM = "OE";
static const char OTGW_MSG_NG[]   PROGMEM = "NG - No Good. The command code is unknown.";
static const char OTGW_MSG_SE[]   PROGMEM = "SE - Syntax Error. The command contained an unexpected character or was incomplete.";
static const char OTGW_MSG_BV[]   PROGMEM = "BV - Bad Value. The command contained a data value that is not allowed.";
static const char OTGW_MSG_OR[]   PROGMEM = "OR - Out of Range. A number was specified outside of the allowed range.";
static const char OTGW_MSG_NS[]   PROGMEM = "NS - No Space. The alternative Data-ID could not be added because the table is full.";
static const char OTGW_MSG_NF[]   PROGMEM = "NF - Not Found. The specified alternative Data-ID could not be removed because it does not exist in the table.";
static const char OTGW_MSG_OE[]   PROGMEM = "OE - Overrun Error. The processor was busy and failed to process all received characters.";
// For these five the on-bus token IS the human message; share one string for both fields.
static const char OTGW_S_THERMO_DISC[] PROGMEM = "Thermostat disconnected";
static const char OTGW_S_THERMO_CONN[] PROGMEM = "Thermostat connected";
static const char OTGW_S_LOW_POWER[]   PROGMEM = "Low power";
static const char OTGW_S_MED_POWER[]   PROGMEM = "Medium power";
static const char OTGW_S_HIGH_POWER[]  PROGMEM = "High power";

struct OTGWErrorCode {
  PGM_P token;     // PROGMEM string to match against buf
  PGM_P message;   // PROGMEM string fed to Debugln + reportOTGWEvent_P
  char  severity;  // '!' (command error) or '*' (status)
};

static const OTGWErrorCode kOTGWErrorCodes[] PROGMEM = {
  { OTGW_TOK_NG, OTGW_MSG_NG, '!' },
  { OTGW_TOK_SE, OTGW_MSG_SE, '!' },
  { OTGW_TOK_BV, OTGW_MSG_BV, '!' },
  { OTGW_TOK_OR, OTGW_MSG_OR, '!' },
  { OTGW_TOK_NS, OTGW_MSG_NS, '!' },
  { OTGW_TOK_NF, OTGW_MSG_NF, '!' },
  { OTGW_TOK_OE, OTGW_MSG_OE, '!' },
  { OTGW_S_THERMO_DISC, OTGW_S_THERMO_DISC, '*' },
  { OTGW_S_THERMO_CONN, OTGW_S_THERMO_CONN, '*' },
  { OTGW_S_LOW_POWER,   OTGW_S_LOW_POWER,   '*' },
  { OTGW_S_MED_POWER,   OTGW_S_MED_POWER,   '*' },
  { OTGW_S_HIGH_POWER,  OTGW_S_HIGH_POWER,  '*' },
};

static bool handleOTGWErrorCode(const char *buf) {
  for (size_t i = 0; i < sizeof(kOTGWErrorCodes)/sizeof(kOTGWErrorCodes[0]); ++i) {
    OTGWErrorCode e;
    memcpy_P(&e, &kOTGWErrorCodes[i], sizeof(e));
    if (strcmp_P(buf, e.token) == 0) {
      Debugln(reinterpret_cast<const __FlashStringHelper*>(e.message));
      reportOTGWEvent_P(e.message, e.severity, true);
      return true;
    }
  }
  return false;
}

/*
  Process OTGW messages coming from the PIC.
  It knows about:
  - raw OTmsg format
  - error format
  - ...
*/
// TASK-684 / TASK-685 / TASK-686 / TASK-688: per-msgID bitmaps recording each
// side of the OT bus's observed capability. Populated in processOT (idempotent
// set on every observation). File scope so REST/MQTT/file-persistence layers
// can read them through the accessors below.
//
// Memory: 6 * 32 = 192 B bitmaps + 3 B dirty flags + 32 B scratch = 227 B.
//
// Persistence (TASK-688): the *FileDirty flags drive 15-min debounced atomic
// writes to /ot-thermo.json and /ot-boiler.json (saveOtSupportFilesIfDirty).
// boilerUnsupportedDirty stays independent because the MQTT republish has its
// own (1-min) cadence and consumes only the unsupported subset.
static uint8_t boilerLastMasterWasWrite[32] = {0};  // scratch — not persisted
static uint8_t boilerUnsupportedRead[32]    = {0};
static uint8_t boilerUnsupportedWrite[32]   = {0};
static uint8_t boilerAckedRead[32]          = {0};
static uint8_t boilerAckedWrite[32]         = {0};
static uint8_t thermostatSentRead[32]       = {0};
static uint8_t thermostatSentWrite[32]      = {0};
static bool boilerUnsupportedDirty = false;  // MQTT CSV republish gate (1-min cadence)
static bool boilerFileDirty        = false;  // /ot-boiler.json   write gate (15-min cadence)
static bool thermostatFileDirty    = false;  // /ot-thermo.json   write gate (15-min cadence)

bool isBoilerMsgIdUnsupportedRead(uint8_t id) {
  return (boilerUnsupportedRead[id >> 3] & (uint8_t)(1u << (id & 7))) != 0;
}
bool isBoilerMsgIdUnsupportedWrite(uint8_t id) {
  return (boilerUnsupportedWrite[id >> 3] & (uint8_t)(1u << (id & 7))) != 0;
}
bool isBoilerMsgIdAckedRead(uint8_t id) {
  return (boilerAckedRead[id >> 3] & (uint8_t)(1u << (id & 7))) != 0;
}
bool isBoilerMsgIdAckedWrite(uint8_t id) {
  return (boilerAckedWrite[id >> 3] & (uint8_t)(1u << (id & 7))) != 0;
}
bool isThermostatMsgIdSentRead(uint8_t id) {
  return (thermostatSentRead[id >> 3] & (uint8_t)(1u << (id & 7))) != 0;
}
bool isThermostatMsgIdSentWrite(uint8_t id) {
  return (thermostatSentWrite[id >> 3] & (uint8_t)(1u << (id & 7))) != 0;
}
bool getBoilerUnsupportedDirty()   { return boilerUnsupportedDirty; }
void clearBoilerUnsupportedDirty() { boilerUnsupportedDirty = false; }

//===========================================================================================
// OT-bus liveness: who was last heard, and what we last told MQTT about it.
//
// File-scope rather than static locals in processOT() because the timeout that
// turns "heard recently" into "gone" has to be evaluated when NO message
// arrives. That is the whole point of a liveness timeout, and it was the defect
// in TASK-1135: the evaluation lived inside the message-processing path, so a
// PIC that stopped delivering left the last value standing until reboot.
//===========================================================================================
static time_t epochBoilerlastseen = 0;
static time_t epochThermostatlastseen = 0;
static bool bOTGWboilerpreviousstate = false;
static bool bOTGWthermostatpreviousstate = false;
static bool bOTGWpreviousstate = false;

//===========================================================================================
// evaluateOTBusLiveness() — derive boiler/thermostat/bus presence and publish
// the transitions.
//
// Called both from processOT() (so a frame that arrives is reflected at once)
// and from the periodic tick in doBackgroundTasks() (so silence is reflected
// too). firstMessage forces a publish on the very first frame after boot,
// which is what cntOTmessagesprocessed==1 used to express inline.
//
// The publishes are deliberately NOT gated on isPICEnabled(). An absent PIC is
// not a reason to stay quiet about the bus; it is the reason the bus is dead,
// and the entities have to say so.
//===========================================================================================
void evaluateOTBusLiveness(bool firstMessage)
{
  // The decision itself is a pure function in otBusLiveness.h, unit-tested on
  // the host with a driven clock. This function only applies the verdict and
  // publishes it. Flash suppression is part of the verdict, not of this caller:
  // a PIC flash stops the stream for longer than the timeout by design, so the
  // decision freezes rather than flapping every entity on each update.
  const OtBusLiveness v = evalOtBusLiveness(time(nullptr),
                                            epochBoilerlastseen,
                                            epochThermostatlastseen,
                                            bOTGWboilerpreviousstate,
                                            bOTGWthermostatpreviousstate,
                                            bOTGWpreviousstate,
                                            firstMessage,
                                            isFlashing());

  state.otgw.bBoilerState = v.bBoiler;
  state.otgw.bThermostatState = v.bThermostat;
  state.otgw.bOnline = v.bOnline;

  if (v.bBoilerChanged) {
    sendMQTTDataPic(F("boiler_connected"), CCONOFF(state.otgw.bBoilerState));
    bOTGWboilerpreviousstate = state.otgw.bBoilerState;
  }

  if (v.bThermostatChanged) {
    sendMQTTDataPic(F("thermostat_connected"), CCONOFF(state.otgw.bThermostatState));
    publishHvacMode(false);    // GH #665: re-evaluate hvac_mode/action on thermostat connect/disconnect (off when gone)
    publishHvacAction(false);
    bOTGWthermostatpreviousstate = state.otgw.bThermostatState;
  }

  if (v.bOnlineChanged) {
    sendMQTTDataPic(F("otgw_connected"), CCONOFF(state.otgw.bOnline));
    // ADR-074: availability of HA entities reflects MQTT-link state (LWT/birth),
    // not OT-bus liveness. Do not republish to MQTTPubNamespace on bus state changes —
    // the LWT/birth pair on <toptopic>/<hostname> owns the availability topic.
    bOTGWpreviousstate = state.otgw.bOnline; //remember state, so we can detect statechanges
  }
}

// TASK-3936 (GH #753): in PS=1 summary mode the PIC sends summary lines, not raw T/B frames.
// The summary carries both sides values, so a valid line stamps both sides and evaluates liveness at once;
// the 3 s tick still clears the flags after 30 s without a summary.
static void notePSSummaryBusTraffic() {
  const time_t now = time(nullptr);
  epochBoilerlastseen = now;
  epochThermostatlastseen = now;
  evaluateOTBusLiveness(false);
}

static bool bOTframeDelayed = false;   //delayedOTdata holds a frame that has not been printed yet

static void printAndPublishOTframe();

//Print the frame that is still held back (see processOT).
static void flushDelayedOTframe(){
  if (!bOTframeDelayed) return;
  OTdata = delayedOTdata;
  OTdata.bGatewaySubstituted = false;
  bOTframeDelayed = false;
  printAndPublishOTframe();
}

//Print, decode and publish the frame in OTdata. Called for the frame that was delayed by one
//message, and for a frame that is flushed because a line that is no OT frame arrived (flushDelayedOTframe).
static void printAndPublishOTframe(){
  ClrLog();
  AddLog(OTdata.logts);   //arrival time of this frame, not of the frame that triggered the print
  AddLog(" ");
  //when parity error in OTGW then skip data to MQTT nor store it local in data object
  OTdata.skipthis = (OTdata.rsptype == OTGW_PARITY_ERROR);

  //Read information from this OT message ready for use...
  if (OTdata.id <= OT_MSGID_MAX) {
    PROGMEM_readAnything (&OTmap[OTdata.id], OTlookupitem);
  } else {
    //unknown message id, set safe defaults to prevent OTmap OOB read
    OTlookupitem.id = OTdata.id;
    OTlookupitem.msgcmd = OT_UNDEF;
    OTlookupitem.type = ot_undef;
    // S1: label/friendlyname/unit are now char[] arrays, so copy instead of assign.
    strlcpy(OTlookupitem.label, "Unknown", sizeof(OTlookupitem.label));
    strlcpy(OTlookupitem.friendlyname, "Unknown", sizeof(OTlookupitem.friendlyname));
    OTlookupitem.unit[0] = '\0';
  }

  // TASK-685 / TASK-686 / TASK-688: maintain the six per-msgID bitmaps that
  // describe each side of the OT bus. Dirty flags fire on 0->1 transitions
  // so the periodic publishers (MQTT every minute, file every 15 min) do
  // work once per newly-discovered (id, direction).
  // TASK-1080: the unsupported bitmaps also have a 1->0 transition — a
  // genuine boiler Ack retracts an earlier "does not implement" verdict —
  // so they are no longer monotonic. The retraction is gated on a real B
  // frame, which bounds how often it can fire.
  {
    const uint8_t idx  = OTdata.id >> 3;
    const uint8_t mask = (uint8_t)(1u << (OTdata.id & 7));
    if (OTdata.masterslave == 0) {
      // Master frame — track thermostat-side requests.
      if (OTdata.type == OT_WRITE_DATA) {
        boilerLastMasterWasWrite[idx] |= mask;
        if ((thermostatSentWrite[idx] & mask) == 0) {
          thermostatSentWrite[idx] |= mask;
          thermostatFileDirty = true;
        }
      } else if (OTdata.type == OT_READ_DATA) {
        boilerLastMasterWasWrite[idx] &= ~mask;
        if ((thermostatSentRead[idx] & mask) == 0) {
          thermostatSentRead[idx] |= mask;
          thermostatFileDirty = true;
        }
      }
    } else if (!(OTdata.rsptype == OTGW_ANSWER_THERMOSTAT && OTdata.bAnswerOverride)) {
      // Slave frame — track boiler-side response classification.
      //
      // The masterslave bit alone is not enough to call a frame boiler
      // evidence: a gateway-generated override answer to the thermostat is
      // a type-7 with masterslave==1, and counting it marked msgids the
      // boiler had just Write-Acked as "not implemented" (GH #677). A
      // proxy A with no preceding B still counts, per ADR-075 — the same
      // distinction is_value_valid_for_master_topic() already makes.
      if (OTdata.type == OT_READ_ACK) {
        if ((boilerAckedRead[idx] & mask) == 0) {
          boilerAckedRead[idx] |= mask;
          boilerFileDirty = true;
        }
        // A real answer retracts an earlier "unsupported" verdict. Without
        // this the bitmap is a one-way latch that is persisted and reloaded
        // at boot, so one bad observation brands the msgid forever.
        //
        // Retraction deliberately demands stricter evidence than the set:
        // only a genuine B frame from the boiler. bAnswerOverride alone is
        // not enough, because it is set only when a B preceded the A — a
        // gateway that answers the thermostat outright (an SR= response
        // override, or a synthesised answer) emits (T,A) with no B, so the
        // flag stays false and such a frame would otherwise clear a verdict
        // the boiler really gave. Setting stays permissive so a proxy A
        // still counts as boiler evidence (ADR-075).
        if (OTdata.rsptype == OTGW_BOILER && (boilerUnsupportedRead[idx] & mask) != 0) {
          boilerUnsupportedRead[idx] &= ~mask;
          boilerUnsupportedDirty = true;
          boilerFileDirty        = true;
        }
      } else if (OTdata.type == OT_WRITE_ACK) {
        if ((boilerAckedWrite[idx] & mask) == 0) {
          boilerAckedWrite[idx] |= mask;
          boilerFileDirty = true;
        }
        // Same stricter rule as the read side above: only a genuine B.
        if (OTdata.rsptype == OTGW_BOILER && (boilerUnsupportedWrite[idx] & mask) != 0) {
          boilerUnsupportedWrite[idx] &= ~mask;
          boilerUnsupportedDirty = true;
          boilerFileDirty        = true;
        }
      } else if (OTdata.type == OT_UNKNOWN_DATA_ID) {
        // Master direction is read from boilerLastMasterWasWrite (set on
        // the preceding master frame). The slave's type-7 alone doesn't
        // carry intent.
        const bool isWriteCtx = (boilerLastMasterWasWrite[idx] & mask) != 0;
        uint8_t * const bitmap = isWriteCtx ? boilerUnsupportedWrite : boilerUnsupportedRead;
        if ((bitmap[idx] & mask) == 0) {
          bitmap[idx] |= mask;
          boilerUnsupportedDirty = true;  // MQTT republish (1-min cadence)
          boilerFileDirty        = true;  // file write     (15-min cadence)
        }
      }
    }
  }

  //keep track of last update time — only for valid responses
  if (is_value_valid(OTdata, OTlookupitem)) {
    setMsgLastUpdated(OTdata.id, currentTrackedSeconds());
  }

  // Queue MQTT HA discovery for this OT message ID if not yet published.
  // Non-blocking: just sets the pending bit; loopMQTTDiscovery() drains it.
  //
  // hasConfig filter mirrors markAllMQTTConfigPending() (MQTTstuff.ino:1336-1345)
  // so JIT and F-force paths enqueue the same ID set. Without it, an OT-bus
  // message for an ID with a valid OTmap msgcmd but no HA sensor/binsensor
  // entry would set a pending bit doAutoConfigureMsgid() cannot publish;
  // the drip loop retains the bit on failure (MQTTstuff.ino:1475-1482) and
  // re-picks the same lowest-numbered ID forever, stalling all subsequent
  // drip progress until the operator runs F. (ADR-073)
  // getMQTTConfigDone() (one bit read) is checked before hasConfig (two
  // PROGMEM word reads): after warm-up most MsgIDs are already "done" and
  // arrive frequently, so the cheap done-bit short-circuits the hot path.
  if (is_value_valid(OTdata, OTlookupitem) && settings.mqtt.bEnable
      && !getMQTTConfigDone(OTdata.id)) {
    const bool hasConfig = (readSensorIndex(OTdata.id) != MQTT_HA_INDEX_NONE)
                        || (readBinSensorIndex(OTdata.id) != MQTT_HA_INDEX_NONE)
                        || (OTdata.id == 0)   // climate (thermostat + DHW)
                        || (OTdata.id == 27); // number (Toutside override)
    if (hasConfig) {
      setMQTTConfigPending(OTdata.id);
    }
  }


  // Decode and print OpenTherm Gateway Message
  switch (OTdata.rsptype){
    case OTGW_BOILER:
      AddLog("Boiler            ");
      break;
    case OTGW_THERMOSTAT:
      AddLog("Thermostat        ");
      break;
    case OTGW_REQUEST_BOILER:
      AddLog("Request Boiler    ");
      break;
    case OTGW_ANSWER_THERMOSTAT:
      AddLog("Answer Thermostat ");
      break;
    case OTGW_PARITY_ERROR:
      AddLog("Parity Error      ");
      break;
    default:
      AddLog("Unknown           ");
      break;
  }

  //print message Type and ID
  AddLogf(" %s %3d", OTdata.buf, OTdata.id);
  AddLogf(" %-16s", messageTypeToString(static_cast<OpenThermMessageType>(OTdata.type)));
  //OTGWDebugf("[%-30s]", messageIDToString(static_cast<OpenThermMessageID>(OTdata.id)));
  //OTGWDebugf("[M=%d]",OTdata.master);

  //Add indicators for parity error, gateway-substituted frame, or valid value
  if (OTdata.rsptype == OTGW_PARITY_ERROR) AddLog("P");
  else if (OTdata.skipthis || OTdata.bGatewaySubstituted) AddLog("-");
  else if (is_value_valid(OTdata, OTlookupitem)) AddLog(">");
  else AddLog(" ");  //placeholder for alignment
  
  AddLog(" ");  // Space before payload for readability

  // TASK-397 sub-trace: measure heap/time per phase so we can isolate
  // whether decode+publish or WebSocket send is the heap consumer.
  uint32_t _otBaselineHeap = ESP.getFreeHeap();
  uint32_t _otPrev = micros();
  OTTRACE("pre-decode");

  //next step interpret the OT protocol
  // OTPublishGate RAII: gate closes for this OT slot's throttle decision and
  // is guaranteed to reopen (restore true) when the scope exits, even on early
  // return. Non-OT sends (event_report, etc.) that follow are not affected. (ADR-006)
  // ADR-076 (extended in TASK-644): scope mqttPendingSlot commit to this OT
  // frame. shouldPublishMQTTForID installs pending; capture the pre-publish
  // success count, run decodeAndPublishOTValue, then commit if any
  // sendMQTTData succeeded — else clear the pending so a later unrelated
  // publish cannot silently commit it.
  {
    const uint32_t preSuccessCount = mqttSendSuccessCount;
    OTPublishGate gate(shouldPublishMQTTForID(OTdata.id, OTdata.masterslave, OTdata.value));
    decodeAndPublishOTValue();
    if (mqttPendingSlot.pending) {
      if (mqttSendSuccessCount > preSuccessCount) confirmMQTTPublishSlot();
      else                                        mqttPendingSlot.pending = false;
    }
  }
  OTTRACE("post-decode");

  if (OTdata.skipthis || OTdata.bGatewaySubstituted) AddLog(" <ignored> ");
  // TASK-685: plain-English direction-aware suffix on slave Unknown-Data-Id.
  // Emitted on every occurrence so a tester who opens telnet after the first
  // such frame still sees the diagnostic context. The same suffix reaches the
  // WebSocket OT Monitor via the shared ot_log_buffer.
  if (OTdata.masterslave == 1 && OTdata.type == OT_UNKNOWN_DATA_ID) {
    const uint8_t idx  = OTdata.id >> 3;
    const uint8_t mask = (uint8_t)(1u << (OTdata.id & 7));
    const bool isWriteCtx = (boilerLastMasterWasWrite[idx] & mask) != 0;
    AddLog(isWriteCtx ? " (boiler rejected write)" : " (boiler does not implement)");
  }
  AddLogln();
  OTGWDebugT(skipOTLogTimestamp(ot_log_buffer));
  OTTRACE("post-debug");

  // Send log buffer directly to WebSocket (no JSON, no queue)
  sendLogToWebSocket(ot_log_buffer);
  OTTRACE("post-ws");

  // Throttle TCP flush to once per second instead of per-message (~10/sec).
  // debugTelnet (SimpleTelnet) buffers output; flushing just forces a TCP push.
  // At 10 msg/sec the per-message flush was the single largest TCP cost.
  { static unsigned long lastOTFlushMs = 0;
    unsigned long now = millis();
    if ((uint32_t)(now - lastOTFlushMs) >= 1000) {
      OTGWDebugFlush();
      lastOTFlushMs = now;
    }
  }
  ClrLog();
}

//===================[ lines that arrive while a frame waits for its pair ]===================
/*
  TASK-3474 (GH #710), variant B. processOT() holds every OT frame back by one message, so a T can be
  matched with the R the gateway sends in its place (and a B with its A), ADR-069/075. A line that is no
  OT frame (a command answer such as "CS: 55.00", PR: answers, Error lines) can arrive between the two.
  1.7.11 printed the held frame at once to keep the log in PIC order, which lost the match: the
  thermostat's own TSet went out as canonical TSet although the gateway had replaced it (GH #710).
  Now such a line is parked while the held T or B can still be paired (< 500 ms), and handled right
  after the held frame is printed: on the next frame, or by serviceDeferredOTlines() once the 500 ms
  window has passed. The log keeps PIC order and the pairing stays correct. A line that does not fit
  (too long, or the park is full) is handled at once and the held frame stays held: pairing wins.
*/
#define OT_DEFER_LINES     3
#define OT_DEFER_LINE_LEN 48
static char    sDeferredOTlines[OT_DEFER_LINES][OT_DEFER_LINE_LEN];
static uint8_t sDeferredOTlen[OT_DEFER_LINES];
static uint8_t sDeferredOTcount = 0;

static void processOTnonFrameLine(const char *buf, int len);

//True while the held frame is a T or B that an R or A may still replace (same window as the pair check).
static bool heldFrameAwaitsPair(){
  return bOTframeDelayed &&
         (delayedOTdata.rsptype == OTGW_THERMOSTAT || delayedOTdata.rsptype == OTGW_BOILER) &&
         ((uint32_t)(millis() - (uint32_t)delayedOTdata.time) < 500);
}

static bool deferOTline(const char *buf, int len){
  if (len <= 0 || len >= OT_DEFER_LINE_LEN || sDeferredOTcount >= OT_DEFER_LINES) return false;
  memcpy(sDeferredOTlines[sDeferredOTcount], buf, len);
  sDeferredOTlines[sDeferredOTcount][len] = '\0';
  sDeferredOTlen[sDeferredOTcount] = (uint8_t)len;
  sDeferredOTcount++;
  return true;
}

//Handle the parked lines in arrival order. Copied out first: handling a line can publish to MQTT,
//and a yield there may run handleOTGW() again, which must find an empty park.
static void drainDeferredOTlines(){
  if (sDeferredOTcount == 0) return;
  const uint8_t n = sDeferredOTcount;
  char lines[OT_DEFER_LINES][OT_DEFER_LINE_LEN];
  uint8_t lens[OT_DEFER_LINES];
  memcpy(lines, sDeferredOTlines, sizeof(lines));
  memcpy(lens, sDeferredOTlen, sizeof(lens));
  sDeferredOTcount = 0;
  for (uint8_t i = 0; i < n; i++) processOTnonFrameLine(lines[i], lens[i]);
}

//Called from handleOTGW() every pass: once the held T/B can no longer be paired, print it (unpaired,
//as it reached the other side) and then the lines parked behind it.
void serviceDeferredOTlines(){
  if (sDeferredOTcount == 0 || heldFrameAwaitsPair()) return;
  flushDelayedOTframe();
  drainDeferredOTlines();
}

void processOT(const char *buf, int len){
  time_t now = time(nullptr);

  const bool isOTframe = isvalidotmsg(buf, len);
  if (!isOTframe) {
    //A line that is no OT frame is handled at once, after the held frame is printed so the stream keeps
    //PIC order (TASK-3233); unless the held frame may still be paired, then it is parked (TASK-3474).
    if (heldFrameAwaitsPair()) {
      if (deferOTline(buf, len)) return;
    } else {
      flushDelayedOTframe();
      drainDeferredOTlines();
    }
    processOTnonFrameLine(buf, len);
    return;
  }

  { 
    // Raw OT frames indicate normal streaming mode (PS=0).
    if (state.otgw.bPSmode) {
      leavePSMode(PSTR("PS mode auto-detected as OFF (raw OT stream resumed)"),
                  PSTR("PS=0 [auto-detected, raw mode resumed]"));
    }

    //OT protocol messages are 9 chars long
    if (settings.mqtt.bOTmessage) sendMQTTData(F("otmessage"), buf);

    // counter of number of OT messages processed
    static int32_t cntOTmessagesprocessed = 0;
    cntOTmessagesprocessed++;
    // char _msg[15] {0};
    // sendMQTTData(F("otmsg_count"), itoa(cntOTmessagesprocessed, _msg, 10)); 

    // source of otmsg
    if (buf[0]=='B'){
      epochBoilerlastseen = now; 
      OTdata.rsptype = OTGW_BOILER;
    } else if (buf[0]=='T'){
      epochThermostatlastseen = now;
      OTdata.rsptype = OTGW_THERMOSTAT;
    } else if (buf[0]=='R')    {
      OTdata.rsptype = OTGW_REQUEST_BOILER;
    } else if (buf[0]=='A')    {
      OTdata.rsptype = OTGW_ANSWER_THERMOSTAT;
    } else if (buf[0]=='E')    {
      OTdata.rsptype = OTGW_PARITY_ERROR;
    } 

    // Reflect this frame in the bus-presence entities right away. The same
    // evaluation runs on a periodic tick so that silence is reflected too.
    evaluateOTBusLiveness(cntOTmessagesprocessed == 1);

    //process the OTGW message
    const char *bufval = buf + 1; //skip the first char
    uint32_t value = 0;
    //split 32bit value into the relevant OT protocol parts
    memset(OTdata.buf, 0, sizeof(OTdata.buf));        // clear buffer
    memcpy(OTdata.buf, buf, len);                     // copy the raw message to the buffer
    OTdata.len = len;                                 // set the length of the message  
    if (sscanf(bufval, "%8x", &value) != 1) return;    // extract the value, abort on parse failure
    OTdata.value = value;                             // store the value
    OTdata.type = (value >> 28) & 0x7;                // byte 1 = take 3 bits that define msg msgType
    OTdata.masterslave = (OTdata.type >> 2) & 0x1;    // MSB from type --> 0 = master and 1 = slave
    OTdata.id = (value >> 16) & 0xFF;                 // byte 2 = message id 8 bits 
    OTdata.valueHB = (value >> 8) & 0xFF;             // byte 3 = high byte
    OTdata.valueLB = value & 0xFF;                    // byte 4 = low byte
    OTdata.time = millis();                           // time of reception    
    // Log timestamp of THIS frame, taken now: the frame is printed one frame later
    // (the delay below), so the stamp has to travel with it.
    strlcpy(OTdata.logts, getOTLogTimestamp(), sizeof(OTdata.logts));
    OTdata.skipthis = false;                          // default: do not skip this message
    OTdata.bGatewaySubstituted = false;               // default: not substituted by gateway
    OTdata.bAnswerOverride = false;                   // ADR-075: default proxy A (no preceding B)

    if (!bOTframeDelayed) {                  //first message (or the delayed one was flushed): only store it
      // Boot-time one-shot: the very first OT frame has no prior delayed frame to pair
      // against, so the (B,A) and (T,R) substitution-detection logic below cannot run.
      // We store the raw frame with bAnswerOverride=false / bGatewaySubstituted=false
      // initialised above. Worst case: if the first frame happens to be an A that was
      // already an answer-override on the bus, it would reach _boiler/canonical once;
      // the next (B,A) pair recomputes correctly and behaviour self-corrects. Bounded,
      // intentional, one-shot drift — review TASK-665.
      delayedOTdata = OTdata;       //store current msg
      bOTframeDelayed = true;
      OTGWDebugln(F("delaying first message!"));
    } else {                              //any other message will be processed
      // ADR-069 worldview semantics: when the gateway substitutes the bus traffic for an OT id
      // (T → R on the master-side, or B → A on the slave-side response), the older (delayed)
      // frame did not reach the *opposite* side. Earlier code marked the older frame as
      // skipthis=true, which silently dropped the thermostat-side (or boiler-side) value
      // entirely — the cause of the data-loss bug fixed by ADR-069. We now flag the older
      // frame as bGatewaySubstituted=true; the publish-time worldview routing in
      // publishToSourceTopic() then sends the value to the same-side subtopic only and
      // suppresses canonical / opposite-side publication. The OT-bus log decoration ("<ignored>")
      // is preserved as a diagnostic marker (see processOT log section).
      // Pattern detection is unchanged from the original skipthis logic:
      //   if T (master write) is followed within 500 ms by R (gateway-substituted write)
      //     → T did not reach the boiler; R replaces it on canonical and /boiler.
      //   if B (slave response) is followed within 500 ms by A (gateway-substituted answer)
      //     → A reaches the thermostat instead of B; B still represents boiler-side reality.
      bool bGatewaySubstituted = (delayedOTdata.id == OTdata.id) && (OTdata.time - delayedOTdata.time < 500) &&
           (((OTdata.rsptype == OTGW_ANSWER_THERMOSTAT) && (delayedOTdata.rsptype == OTGW_BOILER)) ||
            ((OTdata.rsptype == OTGW_REQUEST_BOILER) && (delayedOTdata.rsptype == OTGW_THERMOSTAT)));

      //delay message processing by 1 message, to make sure detection of value decoding is done correctly with R and A message.
      tmpOTdata = delayedOTdata;          //fetch delayed msg
      delayedOTdata = OTdata;             //store current msg
      // ADR-075: mark the incoming A (now the delayed frame) as an answer-override A iff a
      // (B,A) pair was just detected. It rides the struct copy to the cycle that publishes
      // it. A proxy A (no preceding B) keeps the init default 0 → reaches _boiler/canonical.
      delayedOTdata.bAnswerOverride = bGatewaySubstituted && (delayedOTdata.rsptype == OTGW_ANSWER_THERMOSTAT);
      OTdata = tmpOTdata;                 //then process delayed msg

      OTdata.bGatewaySubstituted = bGatewaySubstituted;
      printAndPublishOTframe();
      drainDeferredOTlines();   //TASK-3474: lines that arrived after the printed frame, before this one
    } 
  }
}

//Everything that is no OT frame: command answers, PIC error lines, banner, PS=1 lines (see processOT).
static void processOTnonFrameLine(const char *buf, int len){
  if (buf[2]==':') { //seems to be a response to a command, so check to verify if it was
    checkOTGWcmdqueue(buf, len);
    if (buf[0] == 'P' && buf[1] == 'R') {
      handlePRresponse(buf, len);  // process PR: responses (PIC settings, gateway mode, banner)
    }
    Debugln(buf);
    reportOTGWEvent(buf, '<', true);
  } else if (handleOTGWErrorCode(buf)) {
    // Matched a known PIC short-token (NG/SE/BV/OR/NS/NF/OE or status notification);
    // table dispatch above performed the Debugln + reportOTGWEvent_P. See kOTGWErrorCodes.
  // cMsg SAFETY NOTE: snprintf_P(cMsg,...) → sendEventToWebSocket('!', cMsg) is safe here.
  // sendEventToWebSocket copies cMsg into ot_log_buffer synchronously (AddLog call) before
  // any yield. So even if doBackgroundTasks re-enters via feedWatchDog, cMsg is no longer
  // needed by the time any yield can occur. Exception: reportOTGWEvent (below) calls both
  // sendMQTTData AND sendEventToWebSocket; feedWatchDog in the MQTT path can yield between
  // the two calls, so callers of reportOTGWEvent must use a local buffer (see evtBuf below).
  } else if (strstr_P(buf, PSTR("\r\nError 01"))!= NULL) {
    char errorBuf[12];
    OTcurrentSystemState.error01++;
    OTGWDebugTf(PSTR("\r\nError 01 = %d\r\n"),OTcurrentSystemState.error01);
    snprintf_P(errorBuf, sizeof(errorBuf), PSTR("%u"), OTcurrentSystemState.error01);
    sendMQTTData(F("Error 01"), errorBuf);
    snprintf_P(cMsg, sizeof(cMsg), PSTR("Error 01 [%u]"), OTcurrentSystemState.error01);
    sendEventToWebSocket('!', cMsg);
  } else if (strstr_P(buf, PSTR("Error 02"))!= NULL) {
    char errorBuf[12];
    OTcurrentSystemState.error02++;
    OTGWDebugTf(PSTR("\r\nError 02 = %d\r\n"),OTcurrentSystemState.error02);
    snprintf_P(errorBuf, sizeof(errorBuf), PSTR("%u"), OTcurrentSystemState.error02);
    sendMQTTData(F("Error 02"), errorBuf);
    snprintf_P(cMsg, sizeof(cMsg), PSTR("Error 02 [%u]"), OTcurrentSystemState.error02);
    sendEventToWebSocket('!', cMsg);
  } else if (strstr_P(buf, PSTR("Error 03"))!= NULL) {
    char errorBuf[12];
    OTcurrentSystemState.error03++;
    OTGWDebugTf(PSTR("\r\nError 03 = %d\r\n"),OTcurrentSystemState.error03);
    snprintf_P(errorBuf, sizeof(errorBuf), PSTR("%u"), OTcurrentSystemState.error03);
    sendMQTTData(F("Error 03"), errorBuf);
    snprintf_P(cMsg, sizeof(cMsg), PSTR("Error 03 [%u]"), OTcurrentSystemState.error03);
    sendEventToWebSocket('!', cMsg);
  } else if (strstr_P(buf, PSTR("Error 04"))!= NULL){
    char errorBuf[12];
    OTcurrentSystemState.error04++;
    OTGWDebugTf(PSTR("\r\nError 04 = %d\r\n"),OTcurrentSystemState.error04);
    snprintf_P(errorBuf, sizeof(errorBuf), PSTR("%u"), OTcurrentSystemState.error04);
    sendMQTTData(F("Error 04"), errorBuf);
    snprintf_P(cMsg, sizeof(cMsg), PSTR("Error 04 [%u]"), OTcurrentSystemState.error04);
    sendEventToWebSocket('!', cMsg);
  } else if (strstr(buf, OTGW_BANNER)!=NULL){
    //found a banner, so get the version of PIC
    // Re-enable PIC functions if boot-time detection missed it (transient startup failure).
    if (!state.pic.bAvailable) {
      state.pic.bAvailable = true;
      DebugTln(F("PIC detected via banner — PIC functions re-enabled"));
    }
    strlcpy(state.pic.sFwversion, OTGWSerial.firmwareVersion(), sizeof(state.pic.sFwversion));
    OTGWDebugTf(PSTR("Current firmware version: %s\r\n"), state.pic.sFwversion);
    strlcpy(state.pic.sDeviceid, OTGWSerial.processorToString().c_str(), sizeof(state.pic.sDeviceid));
    OTGWDebugTf(PSTR("Current device id: %s\r\n"), state.pic.sDeviceid);
    strlcpy(state.pic.sType, OTGWSerial.firmwareToString().c_str(), sizeof(state.pic.sType));
    OTGWDebugTf(PSTR("Current firmware type: %s\r\n"), state.pic.sType);
    // MQTT publish is handled by the fwreportinfo callback (registered in setup).
    // Calling sendMQTTversioninfo() here as well would produce duplicate publications.
    // Banner is the response to PR=A — remove it directly from the command queue
    for (int qi = 0; qi < cmdQueueSize; qi++) {
      if (cmdqueue[qi].cmd[0] == 'P' && cmdqueue[qi].cmd[1] == 'R' &&
          cmdqueue[qi].cmdlen >= 4 && cmdqueue[qi].cmd[3] == 'A') {
        removeFromCmdQueue(qi);
        break;
      }
    }
    { char evtBuf[60]; snprintf_P(evtBuf, sizeof(evtBuf), PSTR("OTGW PIC restarted [%s]"), state.pic.sFwversion); reportOTGWEvent(evtBuf, '*', true); }
  } else if (strchr(buf, ',') != nullptr) {
    // Comma-separated line: handle PS=1 summary (25 or 34 comma-separated fields).
    // processPSSummary() validates the field count and returns silently if not a PS=1 line.
    // Individual decoded field lines are forwarded to WebSocket inside processPSSummary().
    if (!isOTGWStartupQuietPeriodActive()) {
      processPSSummary(buf, len);
    }
  } else if ((strchr(buf, '=') != nullptr) && (strchr(buf, ':') == nullptr)) {
    // Lines containing '=' but no ':' are echoed commands or command responses in PS=1 mode
    // (e.g. "PS=0" after sending PS=0 to exit PS mode, "TT=20.0" for a setpoint command echo).
    // Forward to WebSocket and MQTT so the OT Monitor tab remains usable in PS=1 mode and
    // the user can see the result of commands like "PS=0". (ADR-038)
    Debugln(buf);
    reportOTGWEvent(buf, '<', true);
    // PS=0 echo: the PIC is exiting summary mode — update state accordingly.
    // All other XX=value lines (PS=1, TT=20.0, etc.) indicate PS=1 mode is active.
    if (strcasecmp_P(buf, PSTR("PS=0")) == 0) {
      leavePSMode(PSTR("PS=0 echo: exiting PS=1 mode"), nullptr);
    } else {
      enterPSMode(PSTR("PS mode auto-detected as ON (summary key=value stream)"), nullptr, false);
    }
  } else {
    OTGWDebugTf(PSTR("Not processed, received from OTGW => (%s) [%d]\r\n"), buf, len);
    reportOTGWEvent(buf, '<', true);
  }
}


//====================[ HandleOTGW ]====================
/*  
** This is the core of the OTGW firmware. 
** This code basically reads from serial, connected to the OTGW hardware, and
** processes each OT message coming. It can also be used to send data into the
** OpenTherm Gateway. 
**
** The main purpose is to read each OT Msg (9 bytes), or anything that comes 
** from the OTGW hardware firmware. Default it assumes raw OT messages, however
** it can handle the other messages to, like PS=1/PS=0 etc.
** 
** Also, this code bit implements the serial 2 network (port 25238). The serial port 
** is forwarded to port 25238, and visavera. So you can use it with OTmonitor (the
** original OpenTherm program that comes with the hardware). Both directions are
** byte transparent: every byte read from the serial port is passed straight to
** port 25238, and every byte from port 25238 is written straight to the serial
** port. Line assembly happens alongside the passthrough, purely to feed the OT
** parser — it never gates what the network client receives (TASK-1109).
**
** The write buffer (incoming from port 25238) is also line printed to the Debug (port 23).
** The read line buffer is per line parsed by the proces OT parser code (processOT (buf, len)).
*/
// Coalescing chunk for the passthrough. A per-byte WiFiClient::write() emits
// one TCP segment per byte on the ESP8266 core, which a 30-byte OT line would
// turn into 30 packets. At file scope because forwardDiagnoseChunk() sizes its
// frame buffer from it too (ADR-095 requires this literal to stay in this file).
#define OTGW_PASSTHRU_CHUNK 64

// TASK-1127: mirror the raw PIC stream to the browser while the PIC runs diagnose
// firmware, so the diagnose screen needs no external tool. Only ever active on a
// diagnose PIC, so a gateway pays one enum compare per chunk and nothing else.
//
// Frames carry an STX prefix because the same socket already carries OpenTherm log
// lines; the frontend routes on that prefix. Bytes outside printable ASCII are
// dropped rather than escaped: WebSocket text frames must be valid UTF-8, and the
// only control bytes this firmware emits are CR, LF and the 0x04 it sends before a
// menu redraw, which is protocol noise on a screen that shows text.
#define DIAG_WS_PREFIX "\x02""DIAG"
static void forwardDiagnoseChunk(const uint8_t *data, uint8_t len) {
  if (len == 0) return;
  if (OTGWSerial.firmwareType() != FIRMWARE_DIAG) return;
  if (!hasWebSocketClients() || !canSendWebSocket()) return;

  char frame[sizeof(DIAG_WS_PREFIX) + OTGW_PASSTHRU_CHUNK];
  uint8_t out = 0;
  memcpy_P(frame, PSTR(DIAG_WS_PREFIX), sizeof(DIAG_WS_PREFIX) - 1);
  out = sizeof(DIAG_WS_PREFIX) - 1;
  for (uint8_t i = 0; i < len; i++) {
    const uint8_t c = data[i];
    if ((c >= 0x20 && c <= 0x7E) || c == '\r' || c == '\n') frame[out++] = (char)c;
  }
  if (out == sizeof(DIAG_WS_PREFIX) - 1) return;   // nothing printable in this chunk
  frame[out] = '\0';
  sendLogToWebSocket(frame);
}

// Write floor for port 25238 (ADR-097). Starting values, to be confirmed by
// measurement: the text timeout must exceed the gap between the bytes of one
// command, the binary timeout the longest pause of the PIC bootloader between
// blocks during an OTmonitor upgrade.
constexpr uint32_t OTGW_NET_FLOOR_IDLE_MS        = 100;
constexpr uint32_t OTGW_NET_FLOOR_BINARY_IDLE_MS = 3000;
static int8_t   netFloorSlot       = -1;     // slot that may write to the PIC, -1 = free
static uint8_t  netFloorLastHolder = OTGW_NET_SLOTS - 1;
static bool     netFloorBinary     = false;  // holder has sent a non-text byte
static uint32_t netFloorLastByteMs = 0;

// TASK-1248: bytes from a port 25238 client prove that the LAN carries
// traffic, so the WiFi dead-link check takes no action while they arrive.
bool otgwStreamRxWithin(uint32_t ms)
{
  return netFloorLastByteMs != 0 && (uint32_t)(millis() - netFloorLastByteMs) < ms;
}

void handleOTGW()
{
  //handle serial communication and line processing
  #define MAX_BUFFER_READ 512       //PS=1 summary lines can exceed 256 bytes
  #define MAX_BUFFER_WRITE 128
  // TASK-671: per-call cap on completed lines processed by each drain loop.
  // PIC sends roughly one OT message per second; loop() ticks every few ms,
  // so 4 lines/tick easily keeps up at steady state and bounds the worst
  // case (boot dump, ser2net paste) to ~5-10ms instead of 10-50ms stalls.
  #define HANDLE_OTGW_LINES_PER_CALL 4
  // TASK-1109: the ser2net passthrough is byte-oriented, so the line cap alone
  // no longer bounds the serial drain — a payload that carries no terminator
  // would run until the UART FIFO is empty. 256 bytes is ~266ms of 9600-baud
  // wire time, well above anything one loop tick produces at steady state.
  #define HANDLE_OTGW_BYTES_PER_CALL 256
  static char sRead[MAX_BUFFER_READ];
  static char sWrite[MAX_BUFFER_WRITE];
  static size_t bytes_read = 0;
  static size_t bytes_write = 0;
  static bool discardCurrentReadLine = false;
  static uint32_t droppedReadLines = 0;
  static uint8_t outByte;
  static File otgwSimulationFile;
  static bool otgwSimulationWasEnabled = false;
  static char sReplay[MAX_BUFFER_READ];

  // TASK-3474: lines parked behind a T/B whose pair window has closed are handled now.
  serviceDeferredOTlines();

  if (handleOTGWSimulation(otgwSimulationFile,
                           otgwSimulationWasEnabled,
                           bytes_read,
                           bytes_write,
                           discardCurrentReadLine,
                           sReplay,
                           sizeof(sReplay))) {
    return;
  }

  //Handle incoming data from OTGW through serial port (READ BUFFER)
  if (!state.debug.bOTGWSimulation) {
    if (OTGWSerial.hasOverrun()) {
      DebugT(F("Serial Overrun\r\n"));
      reportOTGWEvent_P(PSTR("Serial Overrun"), '!', true);
    }
    if (OTGWSerial.hasRxError()){
      DebugT(F("Serial Rx Error\r\n"));
      reportOTGWEvent_P(PSTR("Serial Rx Error"), '!', true);
    }
    
    // TASK-671: bound the drain so a PIC burst can't stall the mainloop.
    // Cap at HANDLE_OTGW_LINES_PER_CALL completed lines; remaining bytes stay
    // in the UART RX buffer and are drained on the next doBackgroundTasks().
    // No yield() inside this loop: the static sRead/bytes_read state would
    // be clobbered if handleOTGW() re-entered via yield -> doBackgroundTasks.
    // TASK-1109: forward every byte to the ser2net clients exactly as it comes
    // off the wire, independent of the line assembly below. A prompt that ends
    // without a newline reaches the client (writeWholeLines() holds it for
    // about 20 ms, to send a line in one piece), and CR/LF/NUL bytes
    // inside a payload survive instead of being eaten as terminators. The
    // buffer is on the stack and always flushed before returning, so a
    // re-entrant handleOTGW() cannot inherit a half-filled chunk.
    uint8_t passthru[OTGW_PASSTHRU_CHUNK];
    uint8_t passthruLen = 0;

    uint8_t serialLinesProcessed = 0;
    uint16_t serialBytesProcessed = 0;
    while (OTGWSerial.available()
           && serialLinesProcessed < HANDLE_OTGW_LINES_PER_CALL
           && serialBytesProcessed < HANDLE_OTGW_BYTES_PER_CALL) {
      outByte = OTGWSerial.read();
      serialBytesProcessed++;
      passthru[passthruLen++] = outByte;
      // TASK-3444 (GH #715): writeWholeLines() collects the pieces of a line and drops a whole
      // line for a client that cannot take it, instead of cutting it in half.
      if (passthruLen == sizeof(passthru) || outByte == '\n') {
        OTGWstream.writeWholeLines(passthru, passthruLen);
        forwardDiagnoseChunk(passthru, passthruLen);
        passthruLen = 0;
      }
      if (outByte == '\r' || outByte == '\n') {
        if ((bytes_read == 0) && !discardCurrentReadLine) continue;

        if (discardCurrentReadLine) {
          droppedReadLines++;
          DebugTf(PSTR("Serial line dropped after overflow. Dropped lines total: %lu\r\n"),
                  static_cast<unsigned long>(droppedReadLines));
        }

        if (!discardCurrentReadLine) {
          sRead[bytes_read] = '\0';
          dispatchOTGWInputLine(sRead, bytes_read);
        }

        bytes_read = 0;
        discardCurrentReadLine = false;
        serialLinesProcessed++;
      } else if (bytes_read < (MAX_BUFFER_READ-1)) {
        if (!discardCurrentReadLine) {
          sRead[bytes_read++] = outByte;
        }
      } else {
        // Buffer overflow detected - discard this complete line and log error
        OTcurrentSystemState.errorBufferOverflow++;
        DebugTf(PSTR("Serial Buffer Overflow! Discarding %d bytes. Total overflows: %d\r\n"),
                bytes_read, OTcurrentSystemState.errorBufferOverflow);
        snprintf_P(cMsg, sizeof(cMsg), PSTR("Serial overflow [%u]"), OTcurrentSystemState.errorBufferOverflow);
        sendEventToWebSocket('!', cMsg);
        // Rate limit MQTT notifications - only send every 10 overflows to avoid overwhelming broker
        static uint8_t overflowsSinceLastReport = 0;
        overflowsSinceLastReport++;
        if (overflowsSinceLastReport >= 10) {
          char overflowCountBuf[12] = {0};
          utoa(OTcurrentSystemState.errorBufferOverflow, overflowCountBuf, 10);
          sendMQTTData(F("Error_BufferOverflow"), overflowCountBuf);
          overflowsSinceLastReport = 0;
        }
        // Drop this line until next CR/LF so the OT parser never sees a
        // truncated message. The ser2net passthrough above is unaffected —
        // the client still receives every byte.
        bytes_read = 0;
        discardCurrentReadLine = true;
      }
    }

    // Flush whatever is left in the coalescing buffer; nothing may survive
    // this call (see the passthru declaration above).
    if (passthruLen > 0) {
      OTGWstream.writeWholeLines(passthru, passthruLen);
      forwardDiagnoseChunk(passthru, passthruLen);
    }
  }

  //handle incoming data from network (port 25238) sent to serial port OTGW (WRITE BUFFER)
  // TASK-671: same per-call cap as the serial drain above. A ser2net echo
  // storm or large paste from OTmonitor could otherwise spin here for tens
  // of milliseconds and starve MQTT/WS/HTTP. Static sWrite/bytes_write state
  // again forbids yielding inside the loop.
  uint8_t netLinesProcessed = 0;

  // OTGW_NET_WRITE_FLOOR (ADR-097): two clients may be connected, but only one
  // may write to the PIC at a time. The holder's bytes go to the PIC exactly as
  // before, one by one and unchanged; the other slot is simply not read, so its
  // bytes wait untouched in its own TCP buffer. The floor is released only on
  // silence or disconnect, never on a byte value: a PIC upgrade from OTmonitor
  // is binary and contains CR bytes, and a second client's byte landing inside
  // it can leave the PIC unbootable. Once the holder sends a non-text byte the
  // stream counts as binary and gets the long idle timeout.
  if (netFloorSlot >= 0) {
    const uint32_t idleLimit = netFloorBinary ? OTGW_NET_FLOOR_BINARY_IDLE_MS : OTGW_NET_FLOOR_IDLE_MS;
    if (!OTGWstream.isSlotActive(netFloorSlot)
        || (OTGWstream.availableFrom(netFloorSlot) == 0 && (millis() - netFloorLastByteMs) >= idleLimit)) {
      netFloorSlot = -1;
      bytes_write = 0;   // the command observer starts clean for the next holder
    }
  }
  if (netFloorSlot < 0) {
    // Start the search after the previous holder, so two busy clients alternate.
    for (uint8_t n = 1; n <= OTGW_NET_SLOTS; n++) {
      const uint8_t idx = (uint8_t)((netFloorLastHolder + n) % OTGW_NET_SLOTS);
      if (OTGWstream.availableFrom(idx) > 0) {
        netFloorSlot = (int8_t)idx;
        netFloorLastHolder = idx;
        netFloorBinary = false;
        netFloorLastByteMs = millis();
        break;
      }
    }
  }

  while (netFloorSlot >= 0 && OTGWstream.availableFrom(netFloorSlot) > 0 && netLinesProcessed < HANDLE_OTGW_LINES_PER_CALL){
    outByte = OTGWstream.readFrom(netFloorSlot);  // read from port 25238, floor holder only
    netFloorLastByteMs = millis();
    if (!((outByte >= 0x20 && outByte <= 0x7E) || outByte == '\r' || outByte == '\n')) {
      netFloorBinary = true;
    }
    if (!state.debug.bOTGWSimulation) {
      OTGWSerial.write(outByte);    // write to serial port
    }
    if (outByte == '\r')
    { //on CR, do something...
      sWrite[bytes_write] = 0;
      if (state.debug.bOTGWSimulation) {
        OTGWDebugTf(PSTR("Net2Ser blocked by simulation mode: [%s] (%d)\r\n"), sWrite, bytes_write);
        if (bytes_write > 0) {
          snprintf_P(cMsg, sizeof(cMsg), PSTR("Simulation blocked cmd [%s]"), sWrite);
          sendEventToWebSocket('!', cMsg);
        }
      } else {
        OTGWDebugTf(PSTR("Net2Ser: Sending to OTGW: [%s] (%d)\r\n"), sWrite, bytes_write);
        if (bytes_write > 0) sendEventToWebSocket('>', sWrite); // log every ser2net command
        // Track ser2net activity and remove conflicting queue entries
        if (bytes_write >= 3 && sWrite[2] == '=') {
          lastSer2netCmdMs = millis();
          // Remove matching command from queue to prevent override
          for (int qi = 0; qi < cmdQueueSize; qi++) {
            if (cmdqueue[qi].cmd[0] == sWrite[0] && cmdqueue[qi].cmd[1] == sWrite[1]) {
              // For PR commands, also match the register letter (e.g., ser2net PR=S must not remove PR=O)
              if (sWrite[0] == 'P' && sWrite[1] == 'R' && bytes_write >= 4 && cmdqueue[qi].cmdlen >= 4) {
                if (cmdqueue[qi].cmd[3] != sWrite[3]) continue;
              }
              OTGWDebugTf(PSTR("Ser2net: Removing [%s] from queue (overridden by ser2net)\r\n"), cmdqueue[qi].cmd);
              removeFromCmdQueue(qi);
              break;
            }
          }
        }
        //check for reset command
        if (strcmp_P(sWrite, PSTR("GW=R"))==0){
          //detected [GW=R], then reset the gateway the gpio way
          OTGWDebugTln(F("Detected: GW=R. Reset gateway command executed."));
          sendEventToWebSocket_P('!', PSTR("GW=R [reset]"));
          resetOTGW();
        } else if (strcasecmp_P(sWrite, PSTR("PS=1"))==0) {
          //detected [PS=1], then PrintSummary mode = true --> From this point on you need to ask for summary.
          enterPSMode(nullptr, PSTR("PS=1 [print summary mode]"), true);
        } else if (strcasecmp_P(sWrite, PSTR("PS=0"))==0) {
          //detected [PS=0], then PrintSummary mode = OFF --> Raw mode is turned on again.
          leavePSMode(nullptr, PSTR("PS=0 [raw mode]"));
        }
      }
      bytes_write = 0; //start next line
      netLinesProcessed++;
    } else if  (outByte == '\n')
    {
      // on LF, skip
    }
    else
    {
      if (bytes_write < (MAX_BUFFER_WRITE-1))
        sWrite[bytes_write++] = outByte;
    }
  }
}// END of handleOTGW

//====================[ functions for REST API ]====================
const char* getOTGWValue(int msgid)
{
  static char buffer[32];
  
  switch (static_cast<OpenThermMessageID>(msgid)) { 
    case OT_TSet:                              dtostrf(OTcurrentSystemState.TSet, 0, 2, buffer); return buffer;
    case OT_CoolingControl:                    dtostrf(OTcurrentSystemState.CoolingControl, 0, 2, buffer); return buffer;
    case OT_TsetCH2:                           dtostrf(OTcurrentSystemState.TsetCH2, 0, 2, buffer); return buffer;
    case OT_TrOverride:                        dtostrf(OTcurrentSystemState.TrOverride, 0, 2, buffer); return buffer;
    case OT_TrOverride2:                       dtostrf(OTcurrentSystemState.TrOverride2, 0, 2, buffer); return buffer;
    case OT_MaxRelModLevelSetting:             dtostrf(OTcurrentSystemState.MaxRelModLevelSetting, 0, 2, buffer); return buffer;
    case OT_TrSet:                             dtostrf(OTcurrentSystemState.TrSet, 0, 2, buffer); return buffer;
    case OT_TrSetCH2:                          dtostrf(OTcurrentSystemState.TrSetCH2, 0, 2, buffer); return buffer;
    case OT_RelModLevel:                       dtostrf(OTcurrentSystemState.RelModLevel, 0, 2, buffer); return buffer;
    case OT_CHPressure:                        dtostrf(OTcurrentSystemState.CHPressure, 0, 2, buffer); return buffer;
    case OT_DHWFlowRate:                       dtostrf(OTcurrentSystemState.DHWFlowRate, 0, 2, buffer); return buffer;
    case OT_Tr:                                dtostrf(OTcurrentSystemState.Tr, 0, 2, buffer); return buffer;
    case OT_Tboiler:                           dtostrf(OTcurrentSystemState.Tboiler, 0, 2, buffer); return buffer;
    case OT_Tdhw:                              dtostrf(OTcurrentSystemState.Tdhw, 0, 2, buffer); return buffer;
    case OT_Toutside:                          dtostrf(OTcurrentSystemState.Toutside, 0, 2, buffer); return buffer;
    case OT_Tret:                              dtostrf(OTcurrentSystemState.Tret, 0, 2, buffer); return buffer;
    case OT_Tsolarstorage:                     dtostrf(OTcurrentSystemState.Tsolarstorage, 0, 2, buffer); return buffer;
    case OT_Tsolarcollector:                   dtostrf(OTcurrentSystemState.Tsolarcollector, 0, 2, buffer); return buffer;
    case OT_TflowCH2:                          dtostrf(OTcurrentSystemState.TflowCH2, 0, 2, buffer); return buffer;
    case OT_Tdhw2:                             dtostrf(OTcurrentSystemState.Tdhw2, 0, 2, buffer); return buffer;
    case OT_Texhaust:                          dtostrf(OTcurrentSystemState.Texhaust, 0, 2, buffer); return buffer;
    case OT_Theatexchanger:                    dtostrf(OTcurrentSystemState.Theatexchanger, 0, 2, buffer); return buffer;
    case OT_TdhwSet:                           dtostrf(OTcurrentSystemState.TdhwSet, 0, 2, buffer); return buffer;
    case OT_MaxTSet:                           dtostrf(OTcurrentSystemState.MaxTSet, 0, 2, buffer); return buffer;
    case OT_Hcratio:                           dtostrf(OTcurrentSystemState.Hcratio, 0, 2, buffer); return buffer;
    case OT_Remoteparameter4:                  dtostrf(OTcurrentSystemState.Remoteparameter4, 0, 2, buffer); return buffer;
    case OT_Remoteparameter5:                  dtostrf(OTcurrentSystemState.Remoteparameter5, 0, 2, buffer); return buffer;
    case OT_Remoteparameter6:                  dtostrf(OTcurrentSystemState.Remoteparameter6, 0, 2, buffer); return buffer;
    case OT_Remoteparameter7:                  dtostrf(OTcurrentSystemState.Remoteparameter7, 0, 2, buffer); return buffer;
    case OT_Remoteparameter8:                  dtostrf(OTcurrentSystemState.Remoteparameter8, 0, 2, buffer); return buffer;
    case OT_OpenThermVersionMaster:            dtostrf(OTcurrentSystemState.OpenThermVersionMaster, 0, 2, buffer); return buffer;
    case OT_OpenThermVersionSlave:             dtostrf(OTcurrentSystemState.OpenThermVersionSlave, 0, 2, buffer); return buffer;
    case OT_Statusflags:                       dtostrf(OTcurrentSystemState.Statusflags, 0, 2, buffer); return buffer;
    case OT_ASFflags:                          dtostrf(OTcurrentSystemState.ASFflags, 0, 2, buffer); return buffer;
    case OT_MasterConfigMemberIDcode:          dtostrf(OTcurrentSystemState.MasterConfigMemberIDcode, 0, 2, buffer); return buffer;
    case OT_SlaveConfigMemberIDcode:           dtostrf(OTcurrentSystemState.SlaveConfigMemberIDcode, 0, 2, buffer); return buffer;
    case OT_Command:                           dtostrf(OTcurrentSystemState.Command, 0, 2, buffer); return buffer;
    case OT_RBPflags:                          dtostrf(OTcurrentSystemState.RBPflags, 0, 2, buffer); return buffer;
    case OT_TSP:                               dtostrf(OTcurrentSystemState.TSP, 0, 2, buffer); return buffer;
    case OT_TSPindexTSPvalue:                  dtostrf(OTcurrentSystemState.TSPindexTSPvalue, 0, 2, buffer); return buffer;
    case OT_FHBsize:                           dtostrf(OTcurrentSystemState.FHBsize, 0, 2, buffer); return buffer;
    case OT_FHBindexFHBvalue:                  dtostrf(OTcurrentSystemState.FHBindexFHBvalue, 0, 2, buffer); return buffer;
    case OT_MaxCapacityMinModLevel:            dtostrf(OTcurrentSystemState.MaxCapacityMinModLevel, 0, 2, buffer); return buffer;
    case OT_DayTime:                           dtostrf(OTcurrentSystemState.DayTime, 0, 2, buffer); return buffer;
    case OT_Date:                              dtostrf(OTcurrentSystemState.Date, 0, 2, buffer); return buffer;
    case OT_Year:                              dtostrf(OTcurrentSystemState.Year, 0, 2, buffer); return buffer;
    case OT_TdhwSetUBTdhwSetLB:                dtostrf(OTcurrentSystemState.TdhwSetUBTdhwSetLB, 0, 2, buffer); return buffer;
    case OT_MaxTSetUBMaxTSetLB:                dtostrf(OTcurrentSystemState.MaxTSetUBMaxTSetLB, 0, 2, buffer); return buffer;
    case OT_HcratioUBHcratioLB:                dtostrf(OTcurrentSystemState.HcratioUBHcratioLB, 0, 2, buffer); return buffer;
    case OT_Remoteparameter4boundaries:        dtostrf(OTcurrentSystemState.Remoteparameter4boundaries, 0, 2, buffer); return buffer;
    case OT_Remoteparameter5boundaries:        dtostrf(OTcurrentSystemState.Remoteparameter5boundaries, 0, 2, buffer); return buffer;
    case OT_Remoteparameter6boundaries:        dtostrf(OTcurrentSystemState.Remoteparameter6boundaries, 0, 2, buffer); return buffer;
    case OT_Remoteparameter7boundaries:        dtostrf(OTcurrentSystemState.Remoteparameter7boundaries, 0, 2, buffer); return buffer;
    case OT_Remoteparameter8boundaries:        dtostrf(OTcurrentSystemState.Remoteparameter8boundaries, 0, 2, buffer); return buffer;
    case OT_RemoteOverrideFunction:            dtostrf(OTcurrentSystemState.RemoteOverrideFunction, 0, 2, buffer); return buffer;
    case OT_OEMDiagnosticCode:                 dtostrf(OTcurrentSystemState.OEMDiagnosticCode, 0, 2, buffer); return buffer;
    case OT_BurnerStarts:                      dtostrf(OTcurrentSystemState.BurnerStarts, 0, 2, buffer); return buffer;
    case OT_CHPumpStarts:                      dtostrf(OTcurrentSystemState.CHPumpStarts, 0, 2, buffer); return buffer;
    case OT_DHWPumpValveStarts:                dtostrf(OTcurrentSystemState.DHWPumpValveStarts, 0, 2, buffer); return buffer;
    case OT_DHWBurnerStarts:                   dtostrf(OTcurrentSystemState.DHWBurnerStarts, 0, 2, buffer); return buffer;
    case OT_BurnerOperationHours:              dtostrf(OTcurrentSystemState.BurnerOperationHours, 0, 2, buffer); return buffer;
    case OT_CHPumpOperationHours:              dtostrf(OTcurrentSystemState.CHPumpOperationHours, 0, 2, buffer); return buffer;
    case OT_DHWPumpValveOperationHours:        dtostrf(OTcurrentSystemState.DHWPumpValveOperationHours, 0, 2, buffer); return buffer;
    case OT_DHWBurnerOperationHours:           dtostrf(OTcurrentSystemState.DHWBurnerOperationHours, 0, 2, buffer); return buffer;
    case OT_Brand:                             dtostrf(OTcurrentSystemState.Brand, 0, 2, buffer); return buffer;
    case OT_BrandVersion:                      dtostrf(OTcurrentSystemState.BrandVersion, 0, 2, buffer); return buffer;
    case OT_BrandSerialNumber:                 dtostrf(OTcurrentSystemState.BrandSerialNumber, 0, 2, buffer); return buffer;
    case OT_CoolingOperationHours:             dtostrf(OTcurrentSystemState.CoolingOperationHours, 0, 2, buffer); return buffer;
    case OT_PowerCycles:                       dtostrf(OTcurrentSystemState.PowerCycles, 0, 2, buffer); return buffer;
    case OT_MasterVersion:                     dtostrf(OTcurrentSystemState.MasterVersion, 0, 2, buffer); return buffer;
    case OT_SlaveVersion:                      dtostrf(OTcurrentSystemState.SlaveVersion, 0, 2, buffer); return buffer;
    case OT_StatusVH:                          dtostrf(OTcurrentSystemState.StatusVH, 0, 2, buffer); return buffer;
    case OT_ControlSetpointVH:                 dtostrf(OTcurrentSystemState.ControlSetpointVH, 0, 2, buffer); return buffer;
    case OT_ASFFaultCodeVH:                    dtostrf(OTcurrentSystemState.ASFFaultCodeVH, 0, 2, buffer); return buffer;
    case OT_DiagnosticCodeVH:                  dtostrf(OTcurrentSystemState.DiagnosticCodeVH, 0, 2, buffer); return buffer;
    case OT_ConfigMemberIDVH:                  dtostrf(OTcurrentSystemState.ConfigMemberIDVH, 0, 2, buffer); return buffer;
    case OT_OpenthermVersionVH:                dtostrf(OTcurrentSystemState.OpenthermVersionVH, 0, 2, buffer); return buffer;
    case OT_VersionTypeVH:                     dtostrf(OTcurrentSystemState.VersionTypeVH, 0, 2, buffer); return buffer;
    case OT_RelativeVentilation:               dtostrf(OTcurrentSystemState.RelativeVentilation, 0, 2, buffer); return buffer;
    case OT_RelativeHumidityExhaustAir:        dtostrf(OTcurrentSystemState.RelativeHumidityExhaustAir, 0, 2, buffer); return buffer;
    case OT_CO2LevelExhaustAir:                dtostrf(OTcurrentSystemState.CO2LevelExhaustAir, 0, 2, buffer); return buffer;
    case OT_SupplyInletTemperature:            dtostrf(OTcurrentSystemState.SupplyInletTemperature, 0, 2, buffer); return buffer;
    case OT_SupplyOutletTemperature:           dtostrf(OTcurrentSystemState.SupplyOutletTemperature, 0, 2, buffer); return buffer;
    case OT_ExhaustInletTemperature:           dtostrf(OTcurrentSystemState.ExhaustInletTemperature, 0, 2, buffer); return buffer;
    case OT_ExhaustOutletTemperature:          dtostrf(OTcurrentSystemState.ExhaustOutletTemperature, 0, 2, buffer); return buffer;
    case OT_ActualExhaustFanSpeed:             dtostrf(OTcurrentSystemState.ActualExhaustFanSpeed, 0, 2, buffer); return buffer;
    case OT_ActualSupplyFanSpeed:              dtostrf(OTcurrentSystemState.ActualSupplyFanSpeed, 0, 2, buffer); return buffer;
    case OT_RemoteParameterSettingVH:          dtostrf(OTcurrentSystemState.RemoteParameterSettingVH, 0, 2, buffer); return buffer;
    case OT_NominalVentilationValue:           dtostrf(OTcurrentSystemState.NominalVentilationValue, 0, 2, buffer); return buffer;
    case OT_TSPNumberVH:                       dtostrf(OTcurrentSystemState.TSPNumberVH, 0, 2, buffer); return buffer;
    case OT_TSPEntryVH:                        dtostrf(OTcurrentSystemState.TSPEntryVH, 0, 2, buffer); return buffer;
    case OT_FaultBufferSizeVH:                 dtostrf(OTcurrentSystemState.FaultBufferSizeVH, 0, 2, buffer); return buffer;
    case OT_FaultBufferEntryVH:                dtostrf(OTcurrentSystemState.FaultBufferEntryVH, 0, 2, buffer); return buffer;
    case OT_FanSpeed:                          dtostrf(OTcurrentSystemState.FanSpeed, 0, 2, buffer); return buffer;
    case OT_ElectricalCurrentBurnerFlame:      dtostrf(OTcurrentSystemState.ElectricalCurrentBurnerFlame, 0, 2, buffer); return buffer;
    case OT_TRoomCH2:                          dtostrf(OTcurrentSystemState.TRoomCH2, 0, 2, buffer); return buffer;
    case OT_RelativeHumidity:                  dtostrf(OTcurrentSystemState.RelativeHumidity, 0, 2, buffer); return buffer;
    case OT_RFstrengthbatterylevel:            dtostrf(OTcurrentSystemState.RFstrengthbatterylevel, 0, 2, buffer); return buffer;
    case OT_OperatingMode_HC1_HC2_DHW:         dtostrf(OTcurrentSystemState.OperatingMode_HC1_HC2_DHW, 0, 2, buffer); return buffer;
    case OT_ElectricityProducerStarts:         dtostrf(OTcurrentSystemState.ElectricityProducerStarts, 0, 2, buffer); return buffer;
    case OT_ElectricityProducerHours:          dtostrf(OTcurrentSystemState.ElectricityProducerHours, 0, 2, buffer); return buffer;
    case OT_ElectricityProduction:             dtostrf(OTcurrentSystemState.ElectricityProduction, 0, 2, buffer); return buffer;
    case OT_CumulativeElectricityProduction:   dtostrf(OTcurrentSystemState.CumulativeElectricityProduction, 0, 2, buffer); return buffer;
    case OT_BurnerUnsuccessfulStarts:          dtostrf(OTcurrentSystemState.BurnerUnsuccessfulStarts, 0, 2, buffer); return buffer;
    case OT_FlameSignalTooLow:                 dtostrf(OTcurrentSystemState.FlameSignalTooLow, 0, 2, buffer); return buffer;
    case OT_RemehadFdUcodes:                   dtostrf(OTcurrentSystemState.RemehadFdUcodes, 0, 2, buffer); return buffer;
    case OT_RemehaServicemessage:              dtostrf(OTcurrentSystemState.RemehaServicemessage, 0, 2, buffer); return buffer;
    case OT_RemehaDetectionConnectedSCU:       dtostrf(OTcurrentSystemState.RemehaDetectionConnectedSCU, 0, 2, buffer); return buffer;
    case OT_SolarStorageMaster:                dtostrf(OTcurrentSystemState.SolarStorageStatus, 0, 2, buffer); return buffer;
    case OT_SolarStorageASFflags:              dtostrf(OTcurrentSystemState.SolarStorageASFflags, 0, 2, buffer); return buffer;
    case OT_SolarStorageSlaveConfigMemberIDcode:  dtostrf(OTcurrentSystemState.SolarStorageSlaveConfigMemberIDcode, 0, 2, buffer); return buffer;
    case OT_SolarStorageVersionType:           dtostrf(OTcurrentSystemState.SolarStorageVersionType, 0, 2, buffer); return buffer;
    case OT_SolarStorageTSP:                   dtostrf(OTcurrentSystemState.SolarStorageTSP, 0, 2, buffer); return buffer;
    case OT_SolarStorageTSPindexTSPvalue:      dtostrf(OTcurrentSystemState.SolarStorageTSPindexTSPvalue, 0, 2, buffer); return buffer;
    case OT_SolarStorageFHBsize:               dtostrf(OTcurrentSystemState.SolarStorageFHBsize, 0, 2, buffer); return buffer;
    case OT_SolarStorageFHBindexFHBvalue:      dtostrf(OTcurrentSystemState.SolarStorageFHBindexFHBvalue, 0, 2, buffer); return buffer;
    default: 
      strncpy_P(buffer, PSTR("Error: not implemented yet!\r\n"), sizeof(buffer) - 1);
      buffer[sizeof(buffer) - 1] = '\0';
      return buffer;
  } // switch
} // getOTGWValue

void startOTGWstream()
{
  if (!settings.mqtt.bLegacyPort25238Enabled) {
    DebugTln(F("[OTGWstream] legacy port 25238 disabled"));
    OTGWstream.stop();
    return;
  }

  // Defense-in-depth: WiFiServer::begin() allocates a listen socket. Refuse to
  // allocate when the largest contiguous block is below the publish floor — a
  // failed socket alloc here is a candidate StoreProhibited. Recovery path
  // (serviceDeferredStreamRearm) only calls this once heap is HEALTHY anyway.
  if (ESP.getMaxFreeBlockSize() < MQTT_PUBLISH_MIN_MAXBLOCK) {
    DebugTf(PSTR("[OTGWstream] start deferred: maxBlock=%u < %u\r\n"),
            (unsigned)ESP.getMaxFreeBlockSize(), (unsigned)MQTT_PUBLISH_MIN_MAXBLOCK);
    return;
  }

  if (OTGWstream.begin(false)) {    // false = skip WiFi check; bind unconditionally
    DebugTln(F("[OTGWstream] legacy port 25238 enabled"));
  } else {
    DebugTln(F("[OTGWstream] legacy port 25238 start failed"));
  }
}

void stopOTGWstream()
{
  DebugTln(F("[OTGWstream] stopping legacy port 25238"));
  OTGWstream.stop();
}

void applyLegacyPort25238Setting()
{
  if (settings.mqtt.bLegacyPort25238Enabled) {
    startOTGWstream();
  } else {
    stopOTGWstream();
  }
}

//---------[ Upgrade PIC stuff taken from Schelte Bron's NodeMCU Firmware ]---------

void upgradepicnow(const char *filename) {
  if (!isPICEnabled()) {
    DebugTln(F("PIC upgrade rejected: no PIC detected"));
    return;
  }
  if (OTGWSerial.busy()) {
    DebugTln(F("ERROR: PIC upgrade already in progress, ignoring request"));
    return; // if already in programming mode, never call it twice
  }
  DebugTln(F(""));
  DebugTln(F(">>> Initiating PIC Upgrade <<<"));
  DebugTf(PSTR("Hex file: %s\r\n"), filename);
  fwupgradestart(filename);
  // Upgrade runs in background via OTGWSerial callbacks and upgradeTick called from available()
  DebugTln(F("PIC upgrade object created and started"));
  DebugTln(F("Upgrade runs in background via:"));
  DebugTln(F("  - handleOTGW() processes serial data"));
  DebugTln(F("  - OTGWSerial.available() calls upgradeTick()"));
  DebugTln(F("  - Progress callbacks update WebUI"));
  DebugTln(F(">>> Background upgrade active <<<"));
  DebugTln(F(""));
}

// Helper function to escape JSON strings for WebSocket messages
// Escapes quotes, backslashes, and control characters
// Note: Input is assumed to be null-terminated; embedded nulls are replaced with spaces
static void jsonEscape(const char *in, char *out, size_t outSize) {
  size_t j = 0;
  for (size_t i = 0; in[i] != '\0' && j + 1 < outSize; ++i) {
    char c = in[i];
    if (c == '"' || c == '\\') {
      if (j + 2 >= outSize) break;
      out[j++] = '\\';
      out[j++] = c;
    } else if (static_cast<unsigned char>(c) < 0x20) {
      if (j + 1 >= outSize) break;
      out[j++] = ' '; // Replace control characters with space
    } else {
      out[j++] = c;
    }
  }
  out[j] = '\0';
}

void fwupgradedone(OTGWError result, short errors = 0, short retries = 0) {
  DebugTln(F(""));
  DebugTln(F("=== PIC Upgrade Complete ==="));
  DebugTf(PSTR("Result code: %d\r\n"), (int)result);
  DebugTf(PSTR("Errors: %d, Retries: %d\r\n"), errors, retries);
  switch (result) {
    case OTGWError::OTGW_ERROR_NONE:          snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("PIC upgrade was successful")); break;
    case OTGWError::OTGW_ERROR_MEMORY:        snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Not enough memory available")); break;
    case OTGWError::OTGW_ERROR_INPROG:        snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Firmware upgrade in progress")); break;
    case OTGWError::OTGW_ERROR_HEX_ACCESS:    snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Could not open hex file")); break;
    case OTGWError::OTGW_ERROR_HEX_FORMAT:    snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Invalid format of hex file")); break;
    case OTGWError::OTGW_ERROR_HEX_DATASIZE:  snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Wrong data size in hex file")); break;
    case OTGWError::OTGW_ERROR_HEX_CHECKSUM:  snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Bad checksum in hex file")); break;
    case OTGWError::OTGW_ERROR_MAGIC:         snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Hex file does not contain expected data")); break;
    case OTGWError::OTGW_ERROR_RESET:         snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("PIC reset failed")); break;
    case OTGWError::OTGW_ERROR_RETRIES:       snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Too many retries")); break;
    case OTGWError::OTGW_ERROR_MISMATCHES:    snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Too many mismatches")); break;
    case OTGWError::OTGW_ERROR_DEVICE:        snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Wrong PIC (16F88 <=> 16F1847)")); break;
    default:                                  snprintf_P(state.flash.sError, sizeof(state.flash.sError), PSTR("Unknown state")); break;
  }
  DebugTf(PSTR("Message: %s\r\n"), CSTR(state.flash.sError));
  DebugTf(PSTR("File: %s\r\n"), state.flash.sPICfile);
  OTGWDebugTf(PSTR("Upgrade finished: Errorcode = %d - %s - %d retries, %d errors\r\n"), result, CSTR(state.flash.sError), retries, errors);
  
  // Mark flash as complete
  state.flash.bPICactive = false;
  state.flash.iPICprogress = (result == OTGWError::OTGW_ERROR_NONE) ? 100 : -1; // -1 indicates error
  if (result == OTGWError::OTGW_ERROR_NONE) {
    DebugTln(F("*** UPGRADE SUCCESSFUL ***"));
  } else {
    DebugTln(F("*** UPGRADE FAILED ***"));
  }

#ifndef DISABLE_WEBSOCKET
  // Send completion message in format frontend expects
  // Escape strings to prevent JSON injection
  char buf[320]; // Sized for escaped filename (129) + error (96) + JSON overhead (~70) = ~295 bytes
  char filenameEsc[129]; // state.flash.sPICfile is 65 chars, doubled for worst-case escaping
  char errorEsc[96]; // error messages are short literals (<50 chars); matches _setStatus() pattern
  jsonEscape(state.flash.sPICfile, filenameEsc, sizeof(filenameEsc));
  jsonEscape(state.flash.sError, errorEsc, sizeof(errorEsc));
  
  const char *state = (result == OTGWError::OTGW_ERROR_NONE) ? "end" : "error";
  int written = snprintf_P(buf, sizeof(buf), 
    PSTR("{\"state\":\"%s\",\"flash_written\":100,\"flash_total\":100,\"filename\":\"%s\",\"error\":\"%s\"}"),
    state, filenameEsc, errorEsc);
  
  if (written > 0 && written < (int)sizeof(buf)) {
    DebugTln(F("Sending WebSocket completion message..."));
    sendWebSocketJSON(buf);
  } else {
    DebugTln(F("ERROR: WebSocket message too large, not sent"));
  }
#endif

  DebugTln(F("============================"));
  DebugTln(F(""));

  // Note: Keep filename and progress for polling API until next flash starts
}

void fwupgradestep(int pct) {
  // Only log every 10% to avoid spam, plus always log 0% and 100%
  static int lastReportedPct = -1;
  bool shouldLog = (pct == 0) || (pct == 100) || (pct % 10 == 0 && pct != lastReportedPct);
  if (shouldLog) {
    DebugTf(PSTR("Upgrade progress: %d%%\r\n"), pct);
    lastReportedPct = pct;
  }
  
  // Update progress for polling API
  state.flash.iPICprogress = pct;
  
#ifndef DISABLE_WEBSOCKET
  // Send progress message in format frontend expects
  // Use percentage as flash_written for progress display
  char buf[256]; // Sized for escaped filename (129) + JSON overhead (~90)
  char filenameEsc[129]; // state.flash.sPICfile is 65 chars, doubled for worst-case escaping
  jsonEscape(state.flash.sPICfile, filenameEsc, sizeof(filenameEsc));
  
  const char *state = (pct == 0) ? "start" : "write";
  int written = snprintf_P(buf, sizeof(buf), 
    PSTR("{\"state\":\"%s\",\"flash_written\":%d,\"flash_total\":100,\"filename\":\"%s\"}"),
    state, pct, filenameEsc);
  
  if (written > 0 && written < (int)sizeof(buf)) {
    sendWebSocketJSON(buf);
  }
#endif
}

void fwreportinfo(OTGWFirmware fw, const char *version) {
    DebugTln(F("Callback: fwreportinfo"));
    // Belt-and-suspenders: if GW=R is still in the queue when the PIC restart
    // fires, the fire-and-forget in handleOTGWqueue may not have run yet
    // (e.g. fwreportinfo fires during the first send tick). Remove it here too.
    for (int qi = 0; qi < cmdQueueSize; qi++) {
      if (strcmp_P(cmdqueue[qi].cmd, PSTR("GW=R")) == 0) {
        OTGWDebugTln(F("fwreportinfo: PIC restart confirms GW=R, removing from queue"));
        removeFromCmdQueue(qi);
        break;
      }
    }
    // Snapshot before the copies below, so the publish gate at the end can tell a
    // genuine change from the diagnose firmware simply redrawing its menu (TASK-1127).
    const bool bannerChanged =
        (strcmp(state.pic.sFwversion, version) != 0) ||
        (strcmp(state.pic.sDeviceid, OTGWSerial.processorToString().c_str()) != 0) ||
        (strcmp(state.pic.sType, OTGWSerial.firmwareToString(fw).c_str()) != 0);

    // TASK-1126: this callback is the only banner handler that fires for ALL three
    // firmware types. The gateway-only self-heal in processOT() cannot help diagnose
    // or interface: it matches OTGW_BANNER ("OpenTherm Gateway") with a case-sensitive
    // strstr, while the diagnose PIC announces "Opentherm gateway diagnostics" with a
    // lowercase g, and the interface PIC says "OpenTherm Interface". Without this,
    // bAvailable is set exactly once by the find(ETX) probe in detectPIC(), and if that
    // probe ever misses, every PIC route answers 503 forever, including the /pic route
    // that is the only way to flash gateway.hex back.
    if (!state.pic.bAvailable) {
      state.pic.bAvailable = true;
      DebugTln(F("PIC detected via firmware banner: PIC functions re-enabled"));
    }
    strlcpy(state.pic.sFwversion, version, sizeof(state.pic.sFwversion));
    //state.pic.sFwversion = String(OTGWSerial.firmwareVersion());
    DebugTf(PSTR("Current firmware version: %s\r\n"), state.pic.sFwversion);
    strlcpy(state.pic.sDeviceid, OTGWSerial.processorToString().c_str(), sizeof(state.pic.sDeviceid));
    DebugTf(PSTR("Current device id: %s\r\n"), state.pic.sDeviceid);
    //instead of using the firmware string
    strlcpy(state.pic.sType, OTGWSerial.firmwareToString(fw).c_str(), sizeof(state.pic.sType));
    OTGWDebugTf(PSTR("Current firmware type: %s\r\n"), state.pic.sType);
    // TASK-1127: publish only when something actually changed. Measured on hardware:
    // the diagnose PIC reprints its full banner on EVERY return to its menu, so each
    // redraw re-enters this callback. Without this gate an interactive diagnose
    // session publishes MQTT version info on every keypress. Comparing costs three
    // strcmp against buffers we were about to overwrite anyway.
    if (bannerChanged) {
      sendMQTTversioninfo();
    } else {
      OTGWDebugTln(F("Banner repeat, nothing changed: MQTT version publish skipped"));
    }
}

void fwupgradestart(const char *hexfile) {
  DebugTln(F("--- fwupgradestart() ---"));
  DebugTf(PSTR("Hex file path: %s\r\n"), hexfile);
  OTGWError result;
  
  // Store filename for WebSocket progress messages and polling API
  // Extract just the filename from the path
  const char *filename = strrchr(hexfile, '/');
  if (filename) {
    filename++; // Skip the '/'
  } else {
    filename = hexfile; // No path, use as-is
  }
  strlcpy(state.flash.sPICfile, filename, sizeof(state.flash.sPICfile));
  DebugTf(PSTR("Extracted filename: %s\r\n"), state.flash.sPICfile);
  
  // Mark flash as started
  state.flash.bPICactive = true;
  state.flash.iPICprogress = 0;
  state.flash.sError[0] = '\0'; // Clear previous error
  DebugTln(F("Flash state set: state.flash.bPICactive=true, progress=0"));

  // Turn on LED to indicate flashing
  digitalWrite(LED1, LOW);
  DebugTln(F("LED1 activated (LOW=ON)"));
  DebugTln(F("Calling OTGWSerial.startUpgrade()..."));
  result = OTGWSerial.startUpgrade(hexfile);
  if (result!= OTGWError::OTGW_ERROR_NONE) {
    DebugTf(PSTR("ERROR: startUpgrade() failed immediately with error code %d\r\n"), (int)result);
    fwupgradedone(result);
  } else {
    DebugTln(F("SUCCESS: startUpgrade() returned OTGW_ERROR_NONE"));
    DebugTln(F("Registering callbacks..."));
    OTGWSerial.registerFinishedCallback(fwupgradedone);
    OTGWSerial.registerProgressCallback(fwupgradestep);
    DebugTln(F("Callbacks registered: fwupgradedone, fwupgradestep"));
    DebugTln(F("Upgrade is now running in background"));
  }
  DebugTln(F("--- fwupgradestart() complete ---"));
}

// Validate that a file stored in LittleFS is a valid Intel HEX file.
// Checks record structure and checksums; requires an EOF record.
// Returns true only if the file passes all checks.
// Security note: This guards against corrupted or non-HEX downloads over the
// unauthenticated HTTP channel; it does NOT authenticate the origin.
bool validateIntelHex(const char *filepath) {
  File f = LittleFS.open(filepath, "r");
  if (!f) return false;

  char line[128];  // 128 bytes handles records up to 59 data bytes, sufficient for PIC hex files
  bool hasEof = false;
  bool valid = true;

  // Helper: parse two hex chars at position pos in line[], returns -1 on invalid input or out of bounds
  auto hexByte = [&](int pos) -> int {
    if (pos + 1 >= (int)sizeof(line)) return -1; // bounds guard
    char h[3] = {line[pos], line[pos + 1], '\0'};
    char *end;
    long v = strtol(h, &end, 16);
    if (end != h + 2) return -1;
    return (int)v;
  };

  while (f.available() && valid) {
    int len = f.readBytesUntil('\n', line, sizeof(line) - 1);
    if (len <= 0) break;
    // Strip trailing CR/LF
    while (len > 0 && (line[len - 1] == '\r' || line[len - 1] == '\n')) len--;
    line[len] = '\0';
    if (len == 0) continue; // Skip blank lines

    // Each record must start with ':'
    if (line[0] != ':') { valid = false; break; }

    // Minimum record: ':LLAAAATTCC' = 11 chars (0 data bytes)
    if (len < 11) { valid = false; break; }

    int byteCount = hexByte(1);
    if (byteCount < 0) { valid = false; break; }

    // Expected record length: ':' + (LL + AAAA + TT + data + CC) * 2 hex chars
    // = 1 + (byteCount + 5) * 2  (5 = LL(1) + AAAA(2) + TT(1) + CC(1))
    int expectedLen = 1 + (byteCount + 5) * 2;
    if (len < expectedLen) { valid = false; break; }

    // Verify checksum: sum of all bytes (LL + addr_hi + addr_lo + type + data + CC) must equal 0 mod 256
    byte sum = 0;
    for (int i = 1; i < expectedLen; i += 2) {
      int b = hexByte(i);
      if (b < 0) { valid = false; break; }
      sum += (byte)b;
    }
    if (!valid) break;
    if (sum != 0) { valid = false; break; }

    // Check record type (positions 7-8)
    int recType = hexByte(7);
    if (recType < 0) { valid = false; break; }
    if (recType == 1) { // EOF record
      hasEof = true;
      break;
    }
  }

  f.close();
  return valid && hasEof;
}

// Builds "http://otgw.tclcode.com/download/<deviceid>/<filename>" into url.
// TASK-1141 / ADR-049: char[] instead of String concatenation.
static void buildPicDownloadUrl(const char* filename, char* url, size_t urlSize) {
  snprintf_P(url, urlSize, PSTR("http://otgw.tclcode.com/download/%s/%s"), state.pic.sDeviceid, filename);
}

// Asks Schelte's site for the current version of a PIC hex (HTTP HEAD, X-Version
// header) and writes it into latest, or "" when the request fails.
// TASK-1141 / ADR-049: caller-provided char[] instead of a String return.
void checkforupdatepic(const char* filename, char* latest, size_t latestSize) {
  WiFiClient client;
  HTTPClient http;
  int code;
  if (latestSize > 0) latest[0] = '\0';

  // Security note: download is over unencrypted HTTP; ensure device is on a
  // trusted local network and is not reachable from untrusted networks.
  char url[96];
  buildPicDownloadUrl(filename, url, sizeof(url));
  http.begin(client, url);
  char useragent[40] = "esp8266-otgw-firmware/";
  strlcat(useragent, _SEMVER_CORE, sizeof(useragent));
  http.setUserAgent(useragent);
  http.collectHeaders(hexheaders, 2);
  code = http.sendRequest("HEAD");
  if (code == HTTP_CODE_OK) {
    for (int i = 0; i< http.headers(); i++) {
      DebugTf(PSTR("%s: %s\r\n"), hexheaders[i], http.header(i).c_str());
    }
    // http.header() returns a String by API; copy it out in the same statement.
    strlcpy(latest, http.header(1).c_str(), latestSize);
    DebugTf(PSTR("Update %s -> [%s]\r\n"), filename, latest);
  } else OTGWDebugln(F("Failed to fetch version from Schelte Bron website"));
  http.end(); // Always close connection, even on failure (Finding #24)
}

void refreshpic(const char* filename, const char* version) {
  if (strcmp_P(state.pic.sDeviceid, PSTR("unknown")) == 0) return; // no pic version found, don't upgrade

  WiFiClient client;
  HTTPClient http;
  char latest[32];
  int code;

  checkforupdatepic(filename, latest, sizeof(latest));

  // Same comparison as before: an empty latest (fetch failed) still differs from
  // a non-empty version and proceeds to the download. Behaviour kept as-is.
  if (strcmp(latest, version) != 0) {
    OTGWDebugTf(PSTR("Update (%s)%s: %s -> %s\r\n"), state.pic.sDeviceid, filename, version, latest);
    OTGWDebugTln(F("NOTE: PIC firmware is downloaded over plain HTTP (no TLS); ensure device is on a trusted local network."));
    char url[96];
    buildPicDownloadUrl(filename, url, sizeof(url));
    http.begin(client, url);
    char useragent[40] = "esp8266-otgw-firmware/";
    strlcat(useragent, _SEMVER_CORE, sizeof(useragent));
    http.setUserAgent(useragent);
    code = http.GET();
    if (code == HTTP_CODE_OK) {
      // Same sizing as pendingUpgradePath: "/" + deviceid (max 32) + "/" + hex name.
      char hexpath[80];
      snprintf_P(hexpath, sizeof(hexpath), PSTR("/%s/%s"), state.pic.sDeviceid, filename);
      File f = LittleFS.open(hexpath, "w");
      if (f) {
        http.writeToStream(&f);
        f.close();
        // Validate the downloaded file is a well-formed Intel HEX before accepting it.
        // This rejects truncated or non-HEX responses that could corrupt the PIC.
        if (!validateIntelHex(hexpath)) {
          OTGWDebugTln(F("ERROR: Downloaded file failed Intel HEX validation - discarding"));
          LittleFS.remove(hexpath);
        } else {
          // Sibling ".ver" file: swap the extension in place.
          char verfile[80];
          strlcpy(verfile, hexpath, sizeof(verfile));
          char* ext = strrchr(verfile, '.');
          if (ext != nullptr && strcmp_P(ext, PSTR(".hex")) == 0) strcpy_P(ext, PSTR(".ver"));
          f = LittleFS.open(verfile, "w");
          if (f) {
            f.print(latest);
            f.print('\n');
            f.close();
            OTGWDebugTln(F("Update successful"));
          }
        }
      }
    }
    http.end();
  }
}

// --- Pending Upgrade Logic ---
// TASK-673 / ADR-004: char[] instead of String to avoid heap fragmentation on the hot path.
// Worst-case path = "/" + state.pic.sDeviceid (max 32) + "/" + hex filename (~30) + NUL.
// 80 bytes gives headroom for the truncation-safe snprintf_P below.
static char pendingUpgradePath[80] = {0};

void handlePendingUpgrade() {
  if (pendingUpgradePath[0] == '\0') return;
  DebugTln(F(""));
  DebugTln(F("=== Starting Deferred PIC Upgrade ==="));
  DebugTf(PSTR("Hex file path: %s\r\n"), pendingUpgradePath);
  DebugTf(PSTR("Flash state: state.flash.bESPactive=%d, state.flash.bPICactive=%d\r\n"), state.flash.bESPactive, state.flash.bPICactive);
  DebugTf(PSTR("Free heap: %d bytes\r\n"), ESP.getFreeHeap());
  upgradepicnow(pendingUpgradePath);
  pendingUpgradePath[0] = '\0';
  DebugTln(F("Deferred upgrade initiated, upgrade now runs in background"));
  DebugTln(F("Monitor progress via telnet or WebUI"));
  DebugTln(F("======================================="));
}

// The path of a PIC image: a plain file name that ends in .hex, in the folder of this PIC (TASK-4055).
// false: another name, or one that does not fit whole in out.
static bool picHexPath(const char *name, char *out, size_t cap) {
  const size_t len = strlen(name);
  if (len < 5 || strcmp_P(name + len - 4, PSTR(".hex")) != 0) return false;
  for (const char *p = name; *p; p++) {
    if (*p == '/' || (uint8_t)*p < ' ') return false;
  }
  const int n = snprintf_P(out, cap, PSTR("/%s/%s"), state.pic.sDeviceid, name);
  return n > 0 && (size_t)n < cap;
}

void upgradepic() {
  if (!checkHttpAuth()) return;
  if (!isPICEnabled()) {
    httpServer.send_P(400, PSTR("text/plain"), PSTR("No PIC detected - PIC functions disabled"));
    return;
  }

  // ADR-004 / TASK-673: stack char[] instead of String for HTTP args.
  // 80 bytes covers a hex filename + path overhead; truncation via strlcpy is safe.
  char action[80], filename[80], version[80];
  strlcpy(action,   httpServer.arg("action").c_str(),  sizeof(action));
  strlcpy(filename, httpServer.arg("name").c_str(),    sizeof(filename));
  strlcpy(version,  httpServer.arg("version").c_str(), sizeof(version));

  DebugTln(F("=== PIC Flash HTTP Request Received ==="));
  DebugTf(PSTR("Action: %s, File: %s, Version: %s\r\n"), action, filename, version);
  DebugTf(PSTR("PIC Device ID: %s\r\n"), state.pic.sDeviceid);
  DebugTf(PSTR("Current state: state.flash.bPICactive=%d, state.flash.bESPactive=%d\r\n"), state.flash.bPICactive, state.flash.bESPactive);

  if (action[0] == '\0' || filename[0] == '\0') {
    DebugTln(F("ERROR: Missing action or filename parameter"));
    httpServer.send_P(400, PSTR("text/plain"), PSTR("Missing action or name"));
    return;
  }

  if (strcmp_P(state.pic.sDeviceid, PSTR("unknown")) == 0) {
    DebugTln(F("ERROR: PIC device id is unknown, cannot upgrade"));
    httpServer.send_P(400, PSTR("text/plain"), PSTR("PIC device not detected"));
    return; // no pic version found, don't upgrade
  }

  char path[sizeof(pendingUpgradePath)];
  if (!picHexPath(filename, path, sizeof(path))) {
    DebugTln(F("ERROR: not the name of a PIC firmware file"));
    httpServer.send_P(400, PSTR("text/plain"), PSTR("Not the name of a PIC firmware file"));
    return;
  }

  if (strcmp_P(action, PSTR("upgrade")) == 0) {
    DebugTf(PSTR("Upgrade requested for /%s/%s\r\n"), state.pic.sDeviceid, filename);
    httpServer.send_P(200, PSTR("application/json"), PSTR("{\"status\":\"started\"}"));
    httpServer.client().flush();  // Ensure response buffer is sent to client
    DebugTln(F("HTTP response sent and flushed"));

    // Defer the actual upgrade start to the main loop to ensure HTTP response is sent
    strlcpy(pendingUpgradePath, path, sizeof(pendingUpgradePath));
    DebugTf(PSTR("Pending upgrade queued: [%s]\r\n"), pendingUpgradePath);
    DebugTln(F("=== HTTP handler complete, upgrade will start in main loop ==="));
    return;
  } else if (strcmp_P(action, PSTR("refresh")) == 0) {
    DebugTf(PSTR("Refresh %s/%s\r\n"), state.pic.sDeviceid, filename);
    refreshpic(filename, version);
  } else if (strcmp_P(action, PSTR("delete")) == 0) {
    DebugTf(PSTR("Delete %s/%s\r\n"), state.pic.sDeviceid, filename);
    LittleFS.remove(path);
    char *ext = strstr(path, ".hex");
    if (ext) {
      strlcpy(ext, ".ver", sizeof(path) - (ext - path));
      LittleFS.remove(path);
    }
  }
  httpServer.sendHeader(F("Location"), F("index.html#tabPICflash"), true);
  httpServer.send_P(303, PSTR("text/html; charset=UTF-8"), PSTR("<a href='index.html#tabPICflash'>Return</a>"));
}

// =========================================================================
// TASK-688: persist the OT-bus support map across reboots.
//
// Files (LittleFS):
//   /ot-thermo.json — {"v":1,"device":"thermostat","sent_read":[...],"sent_write":[...]}
//   /ot-boiler.json — {"v":1,"device":"boiler","acked_read":[...],"acked_write":[...],
//                     "unsupported_read":[...],"unsupported_write":[...]}
//
// Read on boot (loadOtSupportFiles, called from setup() after LittleFS.begin).
// Write every 15 min from doTaskMinuteChanged when the per-file dirty flag is
// set. Atomic: write to <path>.tmp, remove canonical, rename. A power loss
// mid-write leaves a *.tmp dangling; the next boot ignores it (only the
// canonical name is loaded) and the next dirty write replaces it.
//
// Stream-based reader (Stream::find + parseInt) and writer (file.print per id)
// — no large RAM buffer at any point.
// =========================================================================

static const char OT_SUPPORT_FILE_VERSION = '1';

// Read one named integer array from an open File, into a 32-byte bitmap.
// Streams via Stream::find() + parseInt(); does NOT allocate a buffer.
// Returns true if the key was found (regardless of how many ids it contained).
static bool readBitmapArrayFromJson(File &f, const __FlashStringHelper *keyPattern, uint8_t bitmap[32]) {
  // Stream::find() advances the read cursor past the matched pattern. We
  // reset to start so multiple calls on the same file find each key.
  f.seek(0);
  char patBuf[40];
  strncpy_P(patBuf, reinterpret_cast<PGM_P>(keyPattern), sizeof(patBuf) - 1);
  patBuf[sizeof(patBuf) - 1] = '\0';
  if (!f.find(patBuf)) return false;
  while (f.available()) {
    int c = f.peek();
    if (c == ']') break;
    if (c >= '0' && c <= '9') {
      long id = f.parseInt();
      if (id >= 0 && id <= 255) bitmap[id >> 3] |= (uint8_t)(1u << (id & 7));
    } else {
      f.read();  // consume separator (comma / whitespace)
    }
  }
  return true;
}

// Stream one bitmap as a JSON integer array body (no brackets) to an open File.
static void writeBitmapArrayToJson(File &f, const uint8_t bitmap[32]) {
  bool first = true;
  for (int i = 0; i <= 255; i++) {
    if ((bitmap[i >> 3] & (uint8_t)(1u << (i & 7))) == 0) continue;
    if (!first) f.print(',');
    f.print(i);
    first = false;
  }
}

// TASK-3577: true when at least one bus-map file was read at boot, so the support bitmaps carry
// knowledge from earlier runs. The one-time discovery cleanup waits longer when they do not.
static bool sOtSupportLoadedFromFile = false;
bool otSupportMapLoadedAtBoot() { return sOtSupportLoadedFromFile; }

void loadOtSupportFiles() {
  // Thermostat side.
  File f = LittleFS.open("/ot-thermo.json", "r");
  if (f) {
    // Magic gate: read the start of the file and verify "v":1 is present.
    char header[16] = {0};
    int n = f.read((uint8_t*)header, sizeof(header) - 1);
    header[n > 0 ? n : 0] = '\0';
    if (strstr_P(header, PSTR("\"v\":1")) != nullptr) {
      readBitmapArrayFromJson(f, F("\"sent_read\":["),  thermostatSentRead);
      readBitmapArrayFromJson(f, F("\"sent_write\":["), thermostatSentWrite);
      sOtSupportLoadedFromFile = true;
      DebugTln(F("ot-support: thermostat profile loaded from /ot-thermo.json"));
    } else {
      DebugTln(F("ot-support: /ot-thermo.json header missing/invalid — starting fresh"));
    }
    f.close();
  }
  // Boiler side.
  f = LittleFS.open("/ot-boiler.json", "r");
  if (f) {
    char header[16] = {0};
    int n = f.read((uint8_t*)header, sizeof(header) - 1);
    header[n > 0 ? n : 0] = '\0';
    if (strstr_P(header, PSTR("\"v\":1")) != nullptr) {
      readBitmapArrayFromJson(f, F("\"acked_read\":["),       boilerAckedRead);
      readBitmapArrayFromJson(f, F("\"acked_write\":["),      boilerAckedWrite);
      readBitmapArrayFromJson(f, F("\"unsupported_read\":["), boilerUnsupportedRead);
      readBitmapArrayFromJson(f, F("\"unsupported_write\":["),boilerUnsupportedWrite);
      sOtSupportLoadedFromFile = true;
      DebugTln(F("ot-support: boiler profile loaded from /ot-boiler.json"));
    } else {
      DebugTln(F("ot-support: /ot-boiler.json header missing/invalid — starting fresh"));
    }
    f.close();
  }
  // We loaded what's on disk, so the on-disk copy matches RAM: not dirty.
  thermostatFileDirty = false;
  boilerFileDirty     = false;
}

// Atomic write: <path>.tmp -> remove canonical -> rename. A power loss between
// the two final steps leaves only one valid file (either the old canonical or
// the new *.tmp ignored by loadOtSupportFiles); next dirty write recovers.
static bool writeOtThermoFile(const char* canonicalPath, const char* tmpPath) {
  File f = LittleFS.open(tmpPath, "w");
  if (!f) return false;
  f.print(F("{\"v\":1,\"device\":\"thermostat\",\"sent_read\":["));
  writeBitmapArrayToJson(f, thermostatSentRead);
  f.print(F("],\"sent_write\":["));
  writeBitmapArrayToJson(f, thermostatSentWrite);
  f.print(F("]}\n"));
  f.close();
  LittleFS.remove(canonicalPath);  // no-op if absent
  return LittleFS.rename(tmpPath, canonicalPath);
}

static bool writeOtBoilerFile(const char* canonicalPath, const char* tmpPath) {
  File f = LittleFS.open(tmpPath, "w");
  if (!f) return false;
  f.print(F("{\"v\":1,\"device\":\"boiler\",\"acked_read\":["));
  writeBitmapArrayToJson(f, boilerAckedRead);
  f.print(F("],\"acked_write\":["));
  writeBitmapArrayToJson(f, boilerAckedWrite);
  f.print(F("],\"unsupported_read\":["));
  writeBitmapArrayToJson(f, boilerUnsupportedRead);
  f.print(F("],\"unsupported_write\":["));
  writeBitmapArrayToJson(f, boilerUnsupportedWrite);
  f.print(F("]}\n"));
  f.close();
  LittleFS.remove(canonicalPath);
  return LittleFS.rename(tmpPath, canonicalPath);
}

void saveOtSupportFilesIfDirty() {
  if (thermostatFileDirty) {
    if (writeOtThermoFile("/ot-thermo.json", "/ot-thermo.json.tmp")) {
      thermostatFileDirty = false;
      DebugTln(F("ot-support: /ot-thermo.json written"));
    } else {
      DebugTln(F("ot-support: /ot-thermo.json write FAILED — will retry"));
    }
  }
  if (boilerFileDirty) {
    if (writeOtBoilerFile("/ot-boiler.json", "/ot-boiler.json.tmp")) {
      boilerFileDirty = false;
      DebugTln(F("ot-support: /ot-boiler.json written"));
    } else {
      DebugTln(F("ot-support: /ot-boiler.json write FAILED — will retry"));
    }
  }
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
***************************************************************************/
