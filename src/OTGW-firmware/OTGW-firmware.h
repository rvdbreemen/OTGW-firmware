/* 
***************************************************************************  
**  Program  : OTGW-firmware.h
**  Version  : v2.1.0-beta.12
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.                                                            
***************************************************************************      
*/

#ifndef OTGW_FIRMWARE_H
#define OTGW_FIRMWARE_H

#include <Arduino.h>
#include <AceTime.h>
#include "jsonEmit.h"           // ADR-146/TASK-886: embedded-robust streaming JSON writer (no JsonDocument); ArduinoJson fully removed from the REST path
#include "jsonChunked.h"        // TASK-883: true chunked/pull JSON streaming (no whole-response cbuf) — A/B vs the heap-tier gate mitigation
// #include <TimeLib.h>

// DEBUGGING: Uncomment the next line to disable WebSocket functionality
// #define DISABLE_WEBSOCKET

#include <AsyncSimpleTelnet.h>  // https://github.com/rvdbreemen/SimpleTelnet — AsyncTCP transport (non-blocking writes, TX backpressure); replaces the blocking sync SimpleTelnet write path (TASK-866/879)
extern AsyncSimpleTelnet<1> debugTelnet;   // defined in networkStuff.ino
#include "Wire.h"
#include "safeTimers.h"

// Per-component type headers (ADR-079). SAT is the first component extracted.
// SATtypes.h bundles both the runtime-state struct (SATRuntimeSection) and
// the settings struct (SATSection) in one file because their defaults and
// enums are tightly coupled; see SATtypes.h preamble for the rationale.
#include "SATtypes.h"
#include "fsWriter.h"           // TASK-1989: queued state-file writes (the update server drains it too)
#include "SATmqttPublish.h"     // ADR-111: on-change + jittered heartbeat helpers
#include "SATconfirm.h"         // ADR-439: the confirmation timeout of an outside controller
#include <boards.h>             // Board-specific pin maps and feature flags (HAS_PIC, HAS_DIRECT_OT)
// OTDirecttypes.h must follow boards.h because its contents are gated on HAS_DIRECT_OT (ADR-079).
#include "OTDirecttypes.h"
#include "OTGWLogMacros.h"
#include "localRecording.h"     // TASK-2984 (ADR-268): start result, DiagRecordingOn setting, redaction; glue in localRecording.ino
#if HAS_REMOTE_TELEMETRY
DiagStartResult recordingStart();           // manual start (REST, TASK-1666); sets the flag on success
bool recordingStop();                       // manual stop; clears the flag
void recordingBootResume();                 // from setup(): resume a recording that was on at the last reboot
#endif
#if HAS_PIC
#include <OTGWSerial.h>         // Schelte Bron's Serial class - it upgrades and more
#endif
#include "OTGW-Core.h"          // Core code for this firmware
#include <OneWire.h>            // required for Dallas sensor library
#include <DallasTemperature.h>  // Miles Burton's - Arduino Dallas library

// Legacy pin aliases — map old names to boards.h constants so existing code
// (and any user forks) keeps compiling without search-and-replace churn.
#define I2CSCL  PIN_I2C_SCL
#define I2CSDA  PIN_I2C_SDA
#if HAS_RUNTIME_HW_DETECT
// Combo board (ADR-127): the LED and button positions differ between the two
// physical boards (Classic-on-S3 vs OTGW32), so the legacy aliases resolve at
// runtime. The accessors are defined below, after the `settings` instantiation
// (they consult settings.iBoardMode); declaring them here is enough because
// the aliases only expand at call sites in the .ino files.
inline int activeButton();
inline int activeLed1();
inline int activeLed2();
#define BUTTON  activeButton()
#define LED1    activeLed1()
#define LED2    activeLed2()
#else
#define BUTTON  PIN_BUTTON
#define LED1    PIN_LED1
#define LED2    PIN_LED2
#endif

#if HAS_PIC
#define PICRST  PIN_PIC_RST
#define PICFIRMWARE "/gateway.hex"
// rx/tx: PIC UART pins from boards.h — must be passed here because the
// OTGWSerial library TU cannot see board pin macros (TASK-862, bug-119).
#if HAS_RUNTIME_HW_DETECT
// Combo: this is a global constructor — it runs before settings are read, so
// the runtime LED2 alias cannot be used. The PIC (and its firmware-upgrade
// progress LED) exist only in Classic mode, so the fixed Classic LED2 pin is
// correct by construction.
OTGWSerial OTGWSerial(PICRST, PIN_CLASSIC_LED2, PIN_PIC_RX, PIN_PIC_TX);
#else
OTGWSerial OTGWSerial(PICRST, LED2, PIN_PIC_RX, PIN_PIC_TX);
#endif
void fwupgradestart(const char *hexfile);
void handlePendingUpgrade();
// TASK-865.14: handlePendingPicHttp() is only invoked from loop() inside #if HAS_PIC,
// so its declaration belongs here with the other PIC-only loop hooks.
void handlePendingPicHttp();
#endif

String checkforupdatepic(String filename);
// TASK-865.14: the queue entry points are referenced from the always-compiled
// REST handler (sendPICUpdateCheck) and upgradepic(), so they are declared
// unconditionally — mirroring checkforupdatepic above. The definitions live under
// #if HAS_PIC in OTGW-Core.ino (the call sites are runtime-gated by isPICEnabled()).
bool queuePicUpdateCheck();
bool queuePicRefresh(const char *filename, const char *version);

#if HAS_DIRECT_OT
enum class OpenThermResponseStatus : byte;

// OTDirectRequestOrigin moved to OTDirecttypes.h (ADR-079/TASK-326)

// OT-direct forward declarations (defined in OTDirect.ino)
void initOTDirect();
void loopOTDirect();
void otdModeSettingChanged();   // TASK-1702: settings path, applied by loopOTDirect()
void otdModeSettingCancel();
void handleOTDirectBridgeStream();
bool handleOTDirectCommand(const char* buf, int len, bool satOwn = false);   // satOwn: TASK-1575, see addCommandToQueue; false = refused (TASK-1593)
bool otdCmdTextPush(const char* buf, int len, bool satOwn);   // TASK-1761: a command from another task, run on the loop task
void otdCmdTextDrain();                                        // TASK-1761: run the queued commands, in order (loop task)
bool otdCmdTextMustWait();                                     // TASK-1761: queued commands wait for the frame in flight
void sendOTDirectOverridesJSON();
const char* otdPicDataIdArg(const char* s, uint8_t lowest, uint8_t &id);   // TASK-3876: nullptr = id holds the Data-ID, else the PIC error code
bool sendPICSerial(const char* buf, int len);
bool otdFlowReadHasNoSlot();     // TASK-3779: gateway mode, and no read of MsgID 25 went to the boiler for two minutes
bool satFlowUsable();            // ADR-333: the flow temperature is one SAT can regulate on
uint32_t otdOwnFirstFrameMs();   // TASK-3339: our first message to the boiler, ms; 0 = none yet, or a thermostat is served
bool otDirectBoilerPresent();  // TASK-795 §4.2: real boiler answered MsgID 3 (excludes loopback)
// TASK-184: flame ratio metrics
uint8_t getFlameRatioDuty();
float   getFlameRatioFreq();
// TASK-185: MQTT-sourced room temp/setpoint routing
void otdMqttSetRoomTemp(float tempC);
void otdMqttSetRoomSetpoint(float tempC);
#endif

void blinkLEDnow();
void blinkLEDnow(uint8_t);
void setLed(uint8_t, uint8_t);

//Defaults and macro definitions
#define _HOSTNAME       "OTGW2"  // default hostname of the 2.0.0 line; 1.x keeps "OTGW" (TASK-1293)
#define MQTT_NAME_DEFAULT "OTGW"  // MQTT top-topic fallback and client-id prefix, independent of the hostname default
#define SETTINGS_FILE         "/settings.ini"
#define SETTINGS_TMP_FILE     "/settings.tmp"  // TASK-1913: writeSettings() writes here, then renames it over SETTINGS_FILE; holds the same secrets (ADR-056)
#define SETTINGS_UPLOAD_FILE  "/settings.upl"  // TASK-3195: an uploaded settings.ini lands here, then fsCommitTempFile() renames it over SETTINGS_FILE
#define FS_UPDATE_INCOMPLETE_FILE "/.fs_update_incomplete"  // TASK-1495: set by an interrupted filesystem update (the filesystem was formatted and restored), gone after a complete one
#define NTP_DEFAULT_TIMEZONE "Europe/Amsterdam"
#define NTP_HOST_DEFAULT "pool.ntp.org"
#define NTP_RESYNC_TIME 86400 //seconds = once per day. Was 1800 (30 min); raised on the 1.x line under TASK-1046 while hunting a recurring SNTP allocation cycle, and ported here as TASK-1051. NTP still syncs at boot, and 24h of drift stays far below the 1s the UI displays.
#define HOME_ASSISTANT_DISCOVERY_PREFIX   "homeassistant"  // Home Assistant discovery prefix
#define CMSG_SIZE  512   // General-purpose scratch buffer (webhook, REST API, JSON, MQTT topic render).
                         // All known users need ≤512 bytes.  MQTT autoconfig reads templates
                         // directly from PROGMEM pools (no RAM staging needed on ESP8266).
#define OT_TOPIC_LEN 50  // Shared MQTT topic scratch for OT print_* functions.
#define JSON_BUFF_MAX   1024
#define JSON_ENTRY_BUF   256  // max bytes for a single serialized JSON entry/object
// Replace CSTR macro with overloads to handle both String and char*
// Includes null pointer protection to prevent crashes
inline const char* CSTR(const String& x) { 
  const char* ptr = x.c_str(); 
  return ptr ? ptr : ""; 
}
inline const char* CSTR(const char* x) { return x ? x : ""; }
inline const char* CSTR(char* x) { return x ? x : ""; }

#define CONLINEOFFLINE(x) (x?"online":"offline")
#define CBOOLEAN(x) (x?"true":"false")
#define CONOFF(x) (x?"On":"Off")
#define CCONOFF(x) (x?"ON":"OFF")
#define CBINARY(x) (x?"1":"0")
#define EVALBOOLEAN(x) (strcasecmp(x,"true")==0||strcasecmp(x,"on")==0||strcasecmp(x,"1")==0)
#define ETX ((uint8_t)0x04)

// Per-component type headers (ADR-079 / TASK-326 AC3). Included after the
// #define block above because MQTTtypes.h references HOME_ASSISTANT_DISCOVERY_PREFIX
// and NTPtypes.h references NTP_DEFAULT_TIMEZONE / NTP_HOST_DEFAULT.
#include "Devicetypes.h"
#include "Hardwaretypes.h"
#include "Networktypes.h"
#include "LinkDeadRecord.h"      // TASK-3628: record of a dead wired link, kept over a power cycle
#include "RtcRecords.h"          // TASK-3848: the records that survive a restart, each at a fixed place
#include "EthChipReset.h"        // TASK-3740: reset of a W5500 that lost its setup or went silent
#include "PICtypes.h"
#include "OTBustypes.h"
// MQTTtypes.h merged into MQTTstuff.h (ADR-081). Include MQTTstuff.h here so
// the state/settings structs are visible before OTGWState / OTGWSettings
// reference them. Later .ino files that include MQTTstuff.h get a no-op via
// #pragma once.
#include "MQTTstuff.h"
#include "Flashtypes.h"
// debugStuff.h (formerly Debugtypes.h slot): ADR-081 merged DebugSection
// into debugStuff.h, so we include the whole stuff.h here -- early enough
// that DebugSection is defined before OTGWState references it (line ~255).
// The later #include "debugStuff.h" near the bottom becomes a no-op via
// #pragma once.
#include "debugStuff.h"
#include "Uptimetypes.h"
#include "NTPtypes.h"
#include "Sensorstypes.h"
#include "S0types.h"
#include "Outputstypes.h"
#include "Webhooktypes.h"
#include "UItypes.h"
#include "Locationtypes.h"


// Forward declarations for heap monitoring (defined in helperStuff.ino)
enum HeapHealthLevel {
  HEAP_HEALTHY,
  HEAP_LOW,
  HEAP_WARNING,
  HEAP_CRITICAL
};
HeapHealthLevel getHeapHealth();
uint8_t getHeapFragmentation();
bool canSendWebSocket();
bool canPublishMQTT();
void logHeapStats();
void emergencyHeapRecovery();
// Status-frame burst quiesce (TASK-342): suppress MQTT discovery drip during
// Status sub-topic fanout so allocation peaks do not stack.
// Post-burst cooldown (TASK-347): hold drip for STATUS_BURST_COOLDOWN_MS after
// an endStatusBurst() that had real MQTT traffic, to let lwIP pbufs drain.
void beginStatusBurst();
void endStatusBurst();
bool isStatusBurstActive();
bool dripDueWithinMs(uint32_t windowMs);  // true if drip fires within windowMs ms or is overdue
// isDripDeferred() is internal to MQTTstuff.ino (TASK-362) — single caller in loopMQTTDiscovery.
void incrementStatusBurstPublishCount(); // called by status publishers on each real MQTT send
bool updateLittleFSStatus(const char *probePath = nullptr);
bool updateLittleFSStatus(const __FlashStringHelper *probePath);
void refreshLittleFSFileFlags();   // TASK-1899: file-exists flags for REST, on the loop task
bool fsCommitTempFile(const char *tmpPath, const char *path, size_t expected);   // TASK-1913: rename a complete temp file over path
void loadDallasLabels();           // TASK-1912: RAM copy of /dallas_labels.ini (sensors_ext.ino)
void flushDallasLabels();
void loopDallasLabels();
bool dallasLabelsLock(uint32_t waitMs);
void dallasLabelsUnlock();
const char* dallasLabelsJson();
void dallasLabelsReplaceLocked(const char* json, size_t len);
void dallasLabelsFileChanged(const char* path);
void loadSatMarkers();              // TASK-1911: RAM copy of /sat_markers.json (restAPI.ino)
void flushSatMarkers();
void loopSatMarkers();
void satMarkersFileChanged(const char* path);     // FSexplorer uploaded or deleted path
bool satMarkersLock(uint32_t waitMs);              // REST side of the markers copy (satMarkers.ino)
void satMarkersUnlock();
const char* satMarkersJsonLocked();
void satMarkersScanLocked(int& count, int& maxId);
int  satMarkersAppendLocked(const char* entry, int count);   // 0 ok, 1 full, 2 no room
bool satMarkersDeleteLocked(int id);   // FSexplorer uploaded or deleted path
void loopLittleFSStatus();   // TASK-1865: mount check + write probe off async_tcp; TASK-1995: run by the fsWriter task
bool fsHealthService();      // TASK-1995: one pending write probe or mount check, on the fsWriter task
// Longest reboot-log line incl. CRLF and NUL: a core-dump detail line with all 16 backtrace frames the ESP-IDF
// summary holds is 236 chars ("Core dump: " + task (15) + pc + elf + "bt=" + 16 PCs + "!\r\n"; TASK-1538).
#define REBOOT_LOG_LINE_MAX 240
// TASK-1931: the reboot log keeps this many lines (updateRebootLog(), helperStuff.ino), so its worst case is
// REBOOT_LOG_FILE_MAX: every line at REBOOT_LOG_LINE_MAX - 1 bytes incl. CRLF. The filesystem-OTA keep list
// (OTGW-ModUpdateServer-esp32.h KEEP_LIST) checks its cap against this at compile time.
#define REBOOT_LOG_LINES 20
#define REBOOT_LOG_FILE_MAX (REBOOT_LOG_LINES * (REBOOT_LOG_LINE_MAX - 1))
bool readLatestCrashLog(char* summary, size_t summarySize, char* details, size_t detailsSize);   // flash read: loop task only
// TASK-3168: the crash-log pair cached in RAM, for the REST handler on the async_tcp task.
void crashLogCacheRefresh();                                   // loop task: read /reboot_log.txt into the cache
bool crashLogCacheGet(char* summary, size_t summarySize, char* details, size_t detailsSize);   // any task, no flash
void crashLogCacheFileChanged(const char* path);               // FSexplorer deleted or uploaded path
void crashLogCacheLoop();                                      // loop task: refresh after a file change

//prototype
// ADR-104 (2.0.0 sibling of dev's ADR-076): return true iff the publish was
// queued into the espMqttClient Outbox (TASK-865.7: was "reached endPublish()"
// under PubSubClient; the async client has no synchronous on-wire signal, so
// "queued" is the commit point). Bit/byte/normal slot helpers use the return
// value (or the mqttSendSuccessCount counter for the multi-publish normal-msgId
// path) to commit or discard pending throttle-slot updates so a heap-throttled
// early-return cannot leave a stale pending that the next unrelated publish
// silently commits.
bool sendMQTTData(const char*, const char*, const bool = false);
bool sendMQTTData(const __FlashStringHelper*, const char*, const bool = false);
bool sendMQTTData(const __FlashStringHelper*, const __FlashStringHelper*, const bool = false);
// Monotonic counter — sendMQTTData() increments after a publish is queued into
// the espMqttClient Outbox (TASK-865.7: was "confirmed endPublish()"). OTPublishGate
// callers use it to detect whether *any* downstream publish landed for the current
// msgId frame, so the matching mqttPendingSlot is committed only when the frame
// actually emitted at least one MQTT message. (ADR-104 Decision item 7 / dev TASK-644.)
extern uint32_t mqttSendSuccessCount;
// PIC subtree helper -- prepends kPicSubtreePrefix so the otgw-pic/ subtree
// name has a single source of truth (ADR-065). Used by TASK-390 migrations.
void sendMQTTDataPic(const __FlashStringHelper* label, const char* value);
void sendMQTTDataPic(const __FlashStringHelper* label, const __FlashStringHelper* value);
void publishToSourceTopic(const char*, const char*, byte);
void loopMQTTDiscovery();
// ADR-106: topic-naming-mode cleanup helpers (defined in MQTTstuff.ino).
void armTopicCleanupOnLegacyToggle(bool newUseLegacy);
void runTopicCleanupStep();
void setMQTTConfigPending(const uint8_t MSGid);
void requeueMQTTConfigIfDone(const uint8_t MSGid);   // TASK-3581
void markAllMQTTConfigPending();
void markSeenMQTTConfigPending();
bool startOrphanDiscoveryCleanup(bool manual);   // TASK-3582 (1.x TASK-3577): remove retained configs of never-seen OT IDs
bool isOrphanDiscoveryCleanupActive();
uint16_t orphanCleanupRemovedTopics();
uint16_t orphanCleanupRemovedIds();
bool orphanCleanupDoneMarker();   // reads LittleFS once: loop task only
bool orphanCleanupDoneCached();   // RAM only, safe on the async_tcp task (TASK-3612)
const char *messageIDToString(OTLibMessageID message_id);
// Result of addCommandToQueue (TASK-1569): Queued = new entry, Replaced = same command updated and moved to the back,
// Sent = OT-Direct board handled it at once, Dropped = not queued (refused, invalid, queue full or busy).
enum class CmdQueueResult : uint8_t { Queued, Replaced, Sent, Dropped };
// satOwn (TASK-1575, TASK-1695): true only for SAT's own commands (every call in SAT*.ino). While SAT is enabled every other CV control
// command (the list in satBlocksExternalCommand) is refused (ADR-179); the origin travels with the call, so a command from
// another task (REST, MQTT, boot commands) cannot pass as SAT's.
CmdQueueResult addCommandToQueue(const char* ,  int , const bool = false, const int16_t = 1000, const bool satOwn = false);
// Echo latency of the PIC command queue (TASK-1571): hist buckets <10,<20,<50,<100,<200,<500,<1000 ms, timeout.
struct CmdQueueEchoStats { uint32_t count, timeouts, minMs, maxMs, sumMs; uint32_t hist[8]; };
extern CmdQueueEchoStats g_cmdQueueEcho;
// TASK-1573: one consistent snapshot of the PIC command queue for /api/v2/device/info, taken under the queue lock.
struct CmdQueueSnap {
  bool     valid;            // false: the queue lock was busy, the other fields are zero
  uint8_t  depth;            // entries in the queue
  char     oldest[16];       // first entry in send order ("" when empty); PIC_CMD_MAX_LEN + 1
  uint32_t oldestAgeMs;      // how long that entry has been due (0 when not due yet)
  char     inflight[16];     // command sent and waiting for its echo ("" when none); PIC_CMD_MAX_LEN + 1
  uint8_t  prioSlot;         // DataID that holds the PIC's priority-message slot, 0xFF when free
  uint32_t sent, retried, rejected, prioTimeouts;
  CmdQueueEchoStats echo;
};
void cmdQueueSnapshot(CmdQueueSnap* out);
void triggerPICsettingsReadout();
void requestPICsettingsReadout();
void sendMQTTheapdiag();
void loopMQTTStatsPacer();                       // TASK-2004: one hourly stat per loop pass
// TASK-692 / TASK-693 port (dev TASK-686 / TASK-688): OT-bus support-map
// accessors. State lives at file scope in OTGW-Core.ino; MQTT publisher
// lives in MQTTstuff.ino; LittleFS persistence lives in OTGW-Core.ino.
bool isBoilerMsgIdUnsupportedRead(uint8_t id);
bool isBoilerMsgIdUnsupportedWrite(uint8_t id);
bool isBoilerMsgIdAckedRead(uint8_t id);
bool isBoilerMsgIdAckedWrite(uint8_t id);
bool isThermostatMsgIdSentRead(uint8_t id);
bool isThermostatMsgIdSentWrite(uint8_t id);
bool getBoilerUnsupportedDirty();
void clearBoilerUnsupportedDirty();
void markBoilerUnsupportedDirty();         // TASK-3705: a refused publish, the minute tick retries
bool mqttConnectPortionsBusy();            // TASK-3705: true while the portions after an MQTT connect go out
bool getPicSettingsMqttDirty();            // TASK-3705: a PIC setting was refused by MQTT, the minute tick sends them again
// TASK-3000: which of the two support lists changed since its last MQTT publish.
enum : uint8_t { OT_SUPPORT_LIST_BOILER = 1, OT_SUPPORT_LIST_THERMOSTAT = 2, OT_SUPPORT_LIST_OVERRIDE = 4 };   // 4: TASK-3033 thermostat/override_refused
// TASK-3033: does the thermostat follow a TT=/TC= override? 0 unknown, 1 followed, 2 refused (see OTGW-Core.ino, otOverride block).
void reportCommandDropped(const char* cmd);   // TASK-3904: also for an OT-Direct command refused later
void clearCommandDropped();                    // TASK-3904: a confirmed command clears command_retry_exceeded
void otOverrideNoteCommand(const char* buf, int len);
void otOverrideNoteUndelivered(const char* buf, int len);   // TASK-3033: the PIC queue gave up on a TT=/TC= (retries used up, PIC refused it)
bool otOverrideOnThermostatSetpoint(float tr);
uint8_t getOtOverrideVerdict();
uint8_t getOtSupportListsDirty();
void clearOtSupportListsDirty(uint8_t bits);
void markOtSupportListsDirty(uint8_t bits);
// TASK-1871: last boiler answer per ID this boot (RAM only), for GET /api/v2/otgw/messages/<id>.
void recordBoilerAnswer(uint8_t id, uint8_t type, uint32_t nowMs);
int32_t boilerAnswerAgeS(uint8_t id, uint32_t nowMs);   // -1 = not seen this boot
const char* boilerAnswerStatus(uint8_t id);              // PSTR: never_seen / ack / unknown_dataid / data_invalid
enum : uint8_t { OT_VALSRC_NONE = 0, OT_VALSRC_BOILER, OT_VALSRC_GATEWAY, OT_VALSRC_THERMOSTAT, OT_VALSRC_SUMMARY, OT_VALSRC_REPLAY };  // TASK-1965
void recordValueSource(uint8_t id, uint8_t src);           // TASK-1965: which frame wrote the served value
bool otValueReplayed(uint8_t id);                          // TASK-3855: still the value of a replayed recording
const char* valueSourceName(uint8_t id);                   // PSTR: none / boiler / gateway / thermostat / summary / replay
bool publishBoilerUnsupportedMsgids();    // MQTT retained CSV ("14W,16W,24R,...")
uint8_t publishOtSupportMsgidLists(uint8_t lists);   // TASK-3000: boiler/supported_msgids, thermostat/sent_msgids; returns the lists done
bool otSupportMapLoadedAtBoot();               // TASK-3582: a current-format bus-map file was read at boot
void loadOtSupportFiles();                 // read /ot-thermo.json and /ot-boiler.json at boot
void saveOtSupportFilesIfDirty();          // 15-min debounced atomic write
void saveOtSupportFilesForced();           // TASK-1286: write both now (filesystem update write-back)
void doMqttDisconnect();                 // graceful disconnect for reboot path (MQTTclient is file-static)
void mqttStopOnLinkLoss();              // TASK-3617: force-disconnect MQTT when the network link drops
bool mqttCanSend();                      // ADR-403 (TASK-2038): a value can go out over MQTT now
uint8_t webSocketStopOnLinkLoss();      // TASK-3617: abort the /ws connections when the network link drops
void doWebSocketClose();                 // close all WS clients before reboot (otLogWs not extern'd in any header)
uint16_t webSocketClientCount();         // connected /ws clients (port 80); used by the web connection cap (ADR-188)
void doRestart(const char* reason);      // canonical reboot path: flushSettings + prepareForReboot + ESP.restart
void captureRebootReason();                        // TASK-1447: take the stored restart reason; first call in setup()
void storeRebootReasonUnlessPending(const char *reason); // TASK-1447: keep a taken but unlogged reason instead
const char *bootRestartReason();                   // TASK-3901: why the firmware restarted itself; empty after any other reset
void captureWifiDeadRestarts();          // TASK-1450: take the dead-link restart count, once, near the top of setup()
bool restRequestWithin(uint32_t ms);     // TASK-1450: a REST request arrived within ms (dead-link witness)
void appProgressNote();                  // TASK-2038: a web request was answered or an MQTT message came in
bool appProgressWithin(uint32_t ms);     // TASK-2038: that happened within ms
void otgwStreamRxNote();                 // TASK-1450: a port 25238 client sent a byte
bool otgwStreamRxWithin(uint32_t ms);    // TASK-1450: a port 25238 byte arrived within ms (dead-link witness)
uint32_t restLastRequestMs();            // TASK-3628: millis() of the last REST request, 0 = none
uint32_t otgwStreamLastRxMs();           // TASK-3628: millis() of the last port 25238 byte, 0 = none
bool linkDeadCheckArmed();               // TASK-3628: the dead-link check of the wire is armed
void linkDeadRecordSnapshot(LinkDeadRecord *out);   // TASK-3628: copy of the record; reads flash on the first call only
bool linkLwipSlow();                     // TASK-3628: the lwIP thread owes an answer, do not call into it now
bool ethOffByGuard();                    // TASK-3339 (ADR-369): the boot-loop guard keeps Ethernet off until the power was off
void bootGuardBegin();
void bootGuardBoard();
void bootGuardDrop();
void bootGuardTick();
bool bootTakesWire(bool forcePortal);    // setup(): waits for the cable, true when this boot runs on it
bool ethWireIsHeld();                    // TASK-3628: no return to the wire after a dead verdict, until the cable is replugged
uint8_t ethDeadRestartCount();           // TASK-3628: restarts by the dead-link check of the wire that count toward its cap
extern EthReset *ethReset;               // TASK-3740: nullptr = no W5500 in this unit
bool ethResetBusy();                     // TASK-3740: the W5500 is being reset, the wire carries nothing now
void ethAwayPoll(bool linkUp, bool hasAddress);   // TASK-3740 (ADR-382): every 5 s while the wire is not in use
void ethForgetWifiDns();                 // TASK-3740: a new WiFi connection brings its own DNS server
bool ethChipMayRead();                   // TASK-3740: the loop may take the SPI lock of the Ethernet driver now
bool ethChipPoll(bool linkUp, bool hasAddress, bool leaving);   // TASK-3740: true = a reset started, leave the link alone
void ethResetInfo(EthResetInfo *out);    // TASK-3740: the counters for device/info
bool ethLogCopy(EthLog *out);            // TASK-3740: the log of the chip and the check; false without a chip
EthChipSample ethChipTake(bool linkUp);  // TASK-3740, from here on: the driver side in Ethernet.ino
bool ethChipRxPointer(uint16_t *pointer);
uint8_t ethResetStep(uint32_t nowMs);
void ethResetCameBack(bool works);
void ethLeaveLostWire();
bool ethLinkIsUp();
bool ethLinkIsOut();
bool ethHasAddress();
void wifiLinkMarkSelf(WifiSelfCause cause);    // TASK-1446: call right before the firmware's own WiFi disconnect
void wifiLinkSnapshot(WifiLinkRecord *out);    // TASK-1444: copy the WiFi link record under its lock
const char *wifiReasonName(uint8_t reason);    // TASK-1446: wifi_err_reason_t name, "?" when unknown
void wifiFormatBssid(char *buf, size_t size, const uint8_t *b);  // TASK-1446: "AA:BB:CC:DD:EE:FF"
// MQTT discovery verification (ADR-062, TASK-349): state machine lives in
// mqtt_discovery_verify.cpp as of TASK-363; public API in that file's header.
// startDiscoveryVerification() / isDiscoveryVerificationActive() are
// re-declared here so that callers already transitively including OTGW-firmware.h
// keep compiling; prefer including mqtt_discovery_verify.h directly for new
// callers. endDiscoveryVerification() remains file-static inside the .cpp.
bool     startDiscoveryVerification();
bool     isDiscoveryVerificationActive();
uint16_t countPendingDiscoveryIds();
bool     discoveryDripHeapHealthy();   // ADR-170: drip's own restore predicate, reused by the daily auto-heal
void     bootHeapPhase(const char *pstrName);  // TASK-1339 diagnostics: close the running boot heap window (log line), open the next
struct BootHeapRec { const char *name; uint32_t ms, min, free, maxblk, outbox; uint8_t sburst, cburst; int16_t drip; };  // TASK-1339: one closed boot heap phase
void     incPublishedTopicCount();    // called by streaming helpers in MQTTHaDiscovery.cpp (ADR-044 shim)
void sendLogToWebSocket(char* logMessage);

// Forward declarations for functions defined in later .ino files
// (Arduino auto-prototype generation can fail for these)
enum class GPIOConflictCaller : uint8_t {
  Sensor,
  S0,
  Output,
};

enum class StatusMessage : uint8_t {
  None,
  LittleFSMismatch,
  PSModeActive,
};

void readSettings(bool show);
bool writeSettings(bool show);
void updateSetting(const char *field, const char *newValue);
bool checkGPIOConflict(int pin, GPIOConflictCaller caller);
const __FlashStringHelper* getStatusMessageText();
const __FlashStringHelper* sensorAddressError(const char* field, const char* value);
void escapeJsonStringTo(const char* src, char* dest, size_t destSize);
void GetVersion(const char* hexfile, char* version, size_t destSize);
void startWebSocket();
void handleWebSocket();
void handleDebug();
void startPICStream();
void stopPICStream();
void applyLegacyPort25238Setting();
void handleOTGWstream();
bool testWebhook(bool testOn);
void evalWebhook();
bool startWebhookTask();  // ADR-123 Phase-4: create the webhook sender task once; without PSRAM only when it is needed (webhook.ino, loop task only)
bool webhookTaskNeeded(); // the webhook or the SAT weather fetch is switched on
bool webhookTaskAvailable();
bool webhookTaskStartFailed(); // switched on, but the task could not start for lack of memory
uint8_t webFileInFlightNow();
uint8_t restInFlightNow();
uint16_t mqttQueueNow();                 // TASK-1679: MQTT outbox entries (heap diagnostics)
void bootHeapConnectTraceTick();          // TASK-1757: connect-window heap trace (MQTTstuff.ino)
#if defined(_VERSION_PRERELEASE)
void heapHoldTick();  // TASK-2026: telnet 'H' bench hook (handleDebug.ino), loop task
bool restDebugToggleForceStarved();  // TASK-2921: telnet 'B' bench hook, the REST gate acts as on a starved heap (restAPI.ino)
#endif
void sampleHeapDip();  // TASK-1669: the sender task exists, so it can run the weather fetch (webhook.ino)
void weatherWorkerPoll();     // TASK-1669: run a requested weather fetch; webhook task only (SATweather.ino)
bool checkHttpAuth();  // HTTP Basic Auth guard (ADR-056; defined in restAPI.ino)
extern bool picSettingsCycleActive;  // PIC settings readout cycle flag (OTGW-Core.ino)

// SAT Weather forward declarations — defined in SATweather.ino
void weatherLoop();
void weatherFetch();
void weatherLocationChanged();   // TASK-3341: a location change reaches the weather fetch within 60 s (SATweather.ino)
void weatherSendStatusJSON();
void weatherPublishMQTT();

// SAT BLE forward declarations. ESP-abstraction Tier 2 (TASK-742): declared
// unconditionally. On ESP32 they are defined in SATble.ino / MQTTstuff.ino;
// on ESP8266 platform_esp8266.h provides inline no-op stubs (no BLE radio).
// The label=nullptr default below lives ONLY here, never in the stubs.
void satBLEInit();
void satBLELoop();
void satBLEUpdateState();
void satBLEPublishMQTT();
void satBLESendStatusJSON(JsonEmit& je, const SATRuntimeSection& sat, bool bleFailoverActive);  // TASK-885/883: appends ble_* fields from a frozen SAT snapshot into the caller's open SAT-status object (deterministic streaming)
bool satBLEFailoverActive();                // TASK-883: read the BLE failover flag for per-response snapshotting

// TASK-488 / TASK-492: BLE HA-discovery + per-MAC state-topic helpers
// (defined in MQTTstuff.ino). Caller (satBLEPublishMQTT) wires these in once
// per first-seen MAC (discovery) and on every publish cycle (state) — the
// publish cadence is iBleInterval, the radio scan itself is continuous since
// TASK-494. One-shot discovery via per-slot bDiscoveryPublished flag.
// satBLEMacToCompact is the canonical "AA:BB:..:FF" -> "aabb..ff" helper used
// by both the caller in SATble.ino and internally in MQTTstuff.ino.
// 12 hex chars + NUL — fixed by the BLE MAC layout, not a tunable.
static constexpr size_t BLE_MAC_COMPACT_SIZE = 13;
void satBLEMacToCompact(const char* macWithColons, char* out, size_t outSize);
void satBLEPublishStateTopics(const char* macCompact, float temp, float hum, uint8_t bat, int8_t rssi);
// TASK-493 (1A-H1): returns true only when all 4 retained discovery configs
// were successfully published; caller MUST gate per-MAC `bDiscoveryPublished`
// on this so transient failures retry on the next iBleInterval cycle.
// TASK-508: optional `label` injects a user-friendly name into HA's
// `friendly_name` template. NULL or empty falls back to "BLE <mac>".
bool satBLEPublishHaDiscovery(const char* macCompact, const char* macWithColons,
                              const char* label = nullptr);
// TASK-508: wipe HA retained discovery configs for one MAC by publishing
// 4 zero-byte retained payloads. Called from Forget on the selected slot.
void satBLEUnpublishDiscovery(const char* macCompact);
// TASK-508: roster REST helpers (called from handleSAT in restAPI.ino).
// All run on the Arduino loop task; settings mutations route through
// updateSetting() so the existing 2-s flush debounce persists them.
void satBLERosterSendJSON();
bool satBLERosterSelect(const char* mac);
bool satBLERosterSetLabel(const char* mac, const char* label);
bool satBLERosterForget(const char* mac);
void satBLERescanRequest();   // TASK-895: trigger an on-demand active-scan name burst

// SAT (Smart Autotune Thermostat) forward declarations — defined in SATcontrol.ino, SATpid.ino, SATcycles.ino
void initSAT();
void satControlLoop();
// TASK-1150 / ADR-179: single predicate for "does SAT own the control setpoint
// (MsgID 1) right now". Keyed on SAT being ENABLED, not on bActive: a
// safety-tripped SAT is still the owner, it just is not commanding, and handing
// TSet back to the heating curve in that window is how the two used to fight.
bool satOwnsControlSetpoint();
bool satNoReturnFloodActive();   // TASK-3774: the start-up flood of SAT runs
// TASK-3017: one /ws client as device/info shows it (webSocketStuff.ino webSocketSnapshotClients, async_tcp only).
struct WsClientSnap { uint32_t id; const char* status; uint16_t queueLen; uint32_t statusAgeS; uint32_t ageS; };
uint8_t webSocketSnapshotClients(WsClientSnap* out, uint8_t max, uint32_t now);
void satNoteExternalCS(const char* value);   // TASK-3021: a CS= that is not SAT's own (addCommandToQueue)
// TASK-1709: shape of an OTGW command as the REST API accepts it: a letter, then a letter or a digit (C2=, H2=), then '='.
// The caller checks the length and the PIC checks the value. Digit-first and non-ASCII prefixes fail.
inline bool otgwCommandFormatOk(const char* s, size_t len) {
  if (s == nullptr || len < 3 || s[2] != '=') return false;
  const unsigned char a = (unsigned char)s[0], b = (unsigned char)s[1];
  const bool aLetter = (a >= 'A' && a <= 'Z') || (a >= 'a' && a <= 'z');
  const bool bAlnum  = (b >= 'A' && b <= 'Z') || (b >= 'a' && b <= 'z') || (b >= '0' && b <= '9');
  return aLetter && bAlnum;
}
// TASK-3876: the PIC ignores a line feed and takes a carriage return as the end of a command (gateway.asm 6.8 SerialReceive
// :1457-1487). OT-Direct reads the text itself, so a line end behind an MQTT or REST command comes off: "UI=34\n" is UI=34.
inline void otgwCommandDropLineEnd(char* cmd) {
  size_t n = strlen(cmd);
  while (n > 0 && (cmd[n - 1] == '\n' || cmd[n - 1] == '\r')) cmd[--n] = '\0';
}
// TASK-1695, TASK-3781 (ADR-380): while SAT is enabled no other channel may send a heating command. True for CS=, CH=, MM=, C2=, H2=, TT=, TC=,
// SH=, SM=, CE=, CL=, CC=, MH=, M2= and BS= (case-insensitive); hot water (HW=, SW=, BW=, MW=) and every other command are free. Callers combine it with satOwnsControlSetpoint() and the satOwn argument of addCommandToQueue().
// One command per text: anything behind a line end is refused, so that every command is judged by itself.
inline bool satBlocksExternalCommand(const char* buf, int len) {
  if (buf == nullptr || len < 3 || buf[2] != '=') return false;
  bool ended = false;
  for (int i = 0; i < len; i++) {
    if (buf[i] == '\r') ended = true;
    else if (ended && buf[i] != '\n') return true;
  }
  const char a = (buf[0] >= 'a' && buf[0] <= 'z') ? (char)(buf[0] - 32) : buf[0];
  const char b = (buf[1] >= 'a' && buf[1] <= 'z') ? (char)(buf[1] - 32) : buf[1];
  switch (a) {
    case 'C': return b == 'S' || b == 'H' || b == '2' || b == 'E' || b == 'L' || b == 'C';
    case 'M': return b == 'M' || b == 'H' || b == '2';
    case 'S': return b == 'H' || b == 'M';
    case 'B': return b == 'S';
    case 'H': return b == '2';
    case 'T': return b == 'T' || b == 'C';
    default:  return false;
  }
}
// Counts and logs one refused external command (state.sat.iExtCmdRefused / sExtCmdLastRefused, GET /api/v2/sat/status).
void satNoteExternalRefused(const char* buf, int len);
// ADR-217: counts and logs one line the Classic port 25238 bridge dropped while SAT is enabled (binary or overlong; state.sat.iExtBridgeDropped).
void satNoteBridgeDropped(const char* reasonP);
// TASK-1150: true only while SAT is itself submitting a command through the shared
// command queue, so the CS= handler can refuse an EXTERNAL setpoint without refusing
// SAT's own.
void satCurveTuneNoteManualChange();      // TASK-1525: a coefficient change that is not the self-tune's own empties its window
void satCurveTuneForgetStored();          // TASK-3984: drops the stored window and step history of the self-tune
void satCurveTuneSetHourS(uint32_t s);    // TASK-1525: simulation-only bench hook, tuner hour length in seconds
void satOnThermostatSetpoint(float tr);  // TASK-1259: thermostat MsgID 16 Write-Data (T frame), edge detector for follow-thermostat
void satFrostOnThermostatFrame(uint8_t id, uint8_t type, uint16_t value);   // TASK-3772: what the thermostat itself asks, for the frost guard
void satOnBoilerCsWrite(bool write, bool ack, float value);   // TASK-3911: the MsgID 1 write to the boiler and its answer, for the setpoint warnings
void satOnBoilerCsFrame();               // TASK-3601: a MsgID 1 R or B frame, for SAT's setpoint delivery watch
void satClearSafetyTrip();  // TASK-1159: the one place a SAT safety trip is cleared
void satPublishMQTT();
void satEchoRearm();  // TASK-3129: any task; a SAT setting changed, so the settings echo goes out once more while SAT is held back
void satNoteMqttReconnect();  // TASK-3259: loop task; the MQTT broker came back within the republish threshold, SAT spaces and serves one echo while held back
void satClimateBridgeForce();  // TASK-1979 / ADR-248: any task; the HA thermostat card's sat/climate_target and sat/climate_current publish again on the next pass
void satRepublishCoreState();  // TASK-1284: re-arm the enabled/active/mode/... shadows so the next pass re-publishes (ADR-174)
bool satHandleExternalTemp(const char* value, bool retained = false);
bool satHandleExternalOutdoor(const char* value);
bool satHandleTargetTemp(const char* value);
bool satHandleZoneRoomTemp(uint8_t zone, const char* value);
bool satHandleZoneSetpoint(uint8_t zone, const char* value);
void satHandleEnabled(const char* value);
bool satFollowAdoptPendingNext(bool pending, bool satWas, bool satNow, bool followWas, bool followNow, bool setupComplete);   // TASK-3340
bool satConfirmReceived();   // ADR-439
void satConfirmStartPeriod();
bool satEnabledOnceDecide(bool satWas, bool satNow, bool setupComplete, bool loadingFile, bool thermostatSeen, bool thermostatPresent, bool &enabledOnce);   // TASK-3340 AC4
void satHandleHeatingMode(const char* value);
void satDisable(bool persistPid = true, bool keepPwm = false);
void satHandleControlMode(const char* value);
void satCycleOnFlameChange(bool flameOn);
// SAT test-observability narration (TASK-815): one source, two sinks
// (Telnet via DebugTf + Web UI live-log via sendEventToWebSocket('S',...)).
void satNarrate_P(PGM_P msg_P);
void satNarratef_P(PGM_P fmt_P, ...);
bool satSimulationBlocksBusTx(const char* cmd, const __FlashStringHelper* source);  // TASK-795 plan §4.1: bus-tx isolation gate
void satNotifyPicRestart();       // TASK-1570: PIC banner seen -> SAT resends its on-change MM=/CH=
void satPushHoldAtSwitchOn();                // TASK-3900: SAT is about to be switched on: its old target waits for the thermostat's setpoint
void satNotifyThermostat(bool connected);   // TASK-3777: "Thermostat connected"/"disconnected" seen -> SAT resends its TC= after a return
void satMaxTSetSendAgain();       // TASK-3775: OT-Direct cleared its values -> SAT sends its SH= again
void satNotifyBoilerFrameSeen();  // TASK-795 plan §4.2: slave-frame edge hook → deferred auto-disable
bool satIsEnabled();              // SATcontrol.ino; used by OTDirect.ino (TASK-1759 MsgID 28 slot)
uint8_t satRoomSourceParse(const char* v, uint8_t current);   // SATcontrol.ino; SATroomsource name/number -> SAT_ROOMSRC_* (TASK-3011)
const char* satPrimaryRoomSourceName(uint8_t src);          // SATcontrol.ino (TASK-3011)
bool otRealBoilerSeenRecently();  // TASK-1185: a real boiler B (not loopback, not replayed) within 30 s
bool satBoilerHardwarePresent();  // TASK-795 plan §4.2: real boiler on bus (REST 409 / MQTT reject guard)
void satSetDebugForceBoilerPresent(bool on);  // TASK-802 F7-A: test-only boiler-present override (trips §4.2 edge, transient)
bool satSimInjectEvent(const char* event, float value, int32_t durationS);  // TASK-797 plan §12 F2: scenario injection
void satSendStatusJSON();
uint32_t satCycleGetFlameOnStartMs();
uint32_t satCycleGetFlameOffStartMs();
bool    satPwmIsIdle();             // TASK-1387: PWM status IDLE, read by the cycle classifier (SATcontrol.ino)
bool    satCycleIsHourLimitReached();
void    satCycleRecordPwmStart();   // TASK-1401: the per-hour counter holds PWM ON-phase starts only (SATcycles.ino)
bool    satCycleCountPwmStartThisFlame(bool flameOn);   // entry 428: at most one counted PWM ON start per flame (SATcycles.ino)
uint8_t satCycleGetCyclesThisHour();
void satHCRSaveState();
void satHCRLoadState();
void satHCRReset();
void satHCRAddSample();
const char* satHeatingCurveRecommendation();
// Cycle window persistence and flush (Task #237, defined in SATcycles.ino / SATcontrol.ino)
void satFlushCycleWindow();
void satFlushShortLivedData();
void satPidSaveForRestart();               // TASK-3872: doRestart()
void satResetControlState();               // TASK-1414: PID integral + raw derivative (primary and zones), SATcontrol.ino
void satPersistAllToFs();                  // TASK-1286: write the SAT learned state from RAM (filesystem update write-back)
bool satStateLoaded();   // TASK-1771: SAT files loaded into RAM (initSAT() done)
float satUserTargetTemp();                 // TASK-1487: the user's own target (settings.ini), never a preset temperature
void satPresetClearForUserTarget();        // TASK-1487: a changed SATtargettemp clears an active preset / window switch
void satSavePresetState();                 // TASK-1487: /sat/sat_preset.json

// HardwareSection + NetworkSection + enums moved to Hardwaretypes.h / Networktypes.h (ADR-079/TASK-326 AC3)


// PIC / OTBus / MQTT runtime / Flash / Debug / Uptime / PicSettings state structs moved per ADR-079/TASK-326 AC3

// --- SAT enums + SATWindowRecord + SATZoneState + SATRuntimeSection moved to state_sat.h (ADR-079/TASK-326)

// Verify-pass outcome classification (TASK-361). Replaces the earlier hack of
// writing verifyReceivedCount=expected on heap-abort to suppress the false-
// missing republish, which also lied to telemetry. With this enum the heap-
// abort and disconnect paths can honestly report what happened while still
// suppressing republish only when the outcome is ABORTED_* (not when CLEAN).
enum class VerifyOutcome : uint8_t {
  UNKNOWN = 0,            // no verify completed yet
  CLEAN,                  // verify closed with receivedCount >= expected, no missing
  MISSING,                // verify closed with missingCount > 0, republish triggered
  ABORTED_HEAP,           // heap dropped below VERIFICATION_MIN_HEAP_ABORT during window
  ABORTED_DISCONNECT      // MQTT disconnected during window
};

struct DiscoverySection {                    // state.discovery — MQTT auto-discovery verify telemetry (ADR-062)
  uint32_t iLastVerifyEpoch         = 0;     // unix-epoch of last endVerify (0 = never)
  uint32_t iLastDailyHealEpoch      = 0;     // ADR-170: unix-epoch of last daily drip re-announce (0 = never).
                                             // Under automatic operation iLastVerifyEpoch now only moves on a
                                             // MANUAL verify, so without this the retained last_verify_epoch
                                             // topic freezes and reads as "verification is broken" in HA.
  uint32_t iVerifyRunCount          = 0;     // lifetime verify-start counter
  uint32_t iRepublishTriggeredCount = 0;     // lifetime count where missing>0 → markAllMQTTConfigPending
  uint32_t iPublishedTopicCount     = 0;     // running counter incremented by stream helpers after endPublish
  uint16_t iLastMissingCount        = 0;     // last run: expected - received
  uint16_t iLastOrphanCount         = 0;     // last run: foreign-nodeId retained configs observed
  VerifyOutcome eLastOutcome        = VerifyOutcome::UNKNOWN;  // TASK-361: honest outcome label for last verify pass
  // Active-window indicator is exposed via isDiscoveryVerificationActive()
  // reading the MQTTstuff.ino static-local verifyActive flag — single source
  // of truth. Do not add a mirror bool here (was removed in TASK-362).
};

// NOTE: this struct is NOT authoritative for the retained otgw-firmware/stats/*
// MQTT topics. The hourly round started by sendMQTTheapdiag() publishes 26 individual retained topics (paced, TASK-2004): 15
// from this struct (8 cumulative counters + min_max_block + max_loop_gap_ms + 5
// maxBlock histogram buckets), 4 live values (free_heap / max_block / frag_pct /
// min_free_heap — the last via getMinFreeHeap(), not stored here), and 7 from
// state.discovery (verify_runs / republish_triggered / last_missing /
// last_orphan / published_topics / last_verify_epoch / last_daily_heal_epoch). Adding a field here does
// NOT automatically surface on MQTT — add a corresponding
// case to publishStatAt() in MQTTstuff.ino and raise STATS_COUNT.
struct HeapDiagSection {                 // state.heapdiag — cumulative heap-pressure diagnostics (reset on reboot)
  uint32_t iWsRecoveryAborts        = 0; // TASK-3025: /ws connections aborted by the heap recovery (ADR-295)
  uint32_t iWsAckAbortCount         = 0; // TASK-3017: /ws connections aborted on the ack timeout (ADR-189 applied to /ws; not in iWebAckAbortCount)
  uint32_t iWsAllocFail            = 0; // TASK-3119: /ws broadcasts dropped because textAll() threw std::bad_alloc (also counted in iWsDropsTotal)
  uint32_t iWsDisconnects           = 0; // TASK-3017: /ws disconnects of accepted clients (incl. the AsyncTCP rx timeout close)
  uint32_t iWsDropsTotal            = 0; // lifetime WebSocket messages dropped: refused at heap CRITICAL, or not queued for every client (a full client queue, TASK-3017)
  uint32_t iMqttDropsTotal          = 0; // lifetime MQTT messages dropped for memory: canPublishMQTT(), or refused in mqttPublishRaw() while connected (TASK-3703)
  uint32_t iEnteredLowCount         = 0; // transitions into HEAP_LOW tier (from HEALTHY)
  uint32_t iEnteredWarningCount     = 0; // transitions into HEAP_WARNING tier
  uint32_t iEnteredCriticalCount    = 0; // transitions into HEAP_CRITICAL tier
  uint32_t iEnteredFromWatermark    = 0; // TASK-1386: how many of the iEntered* counts came from the low-water mark (a dip sampling missed)
  uint32_t iDripActiveBurstSkipCount = 0; // drip ticks skipped DURING active Status-burst (TASK-342)
  uint32_t iDripCooldownSkipCount   = 0; // drip ticks skipped in post-burst cooldown window (TASK-347)
  uint32_t iDripSlowModeCount       = 0; // transitions to 10s slow-mode due to heap pressure
  uint32_t iMaxLoopGapMs            = 0; // TASK-866/879: longest gap between loop() entries since boot (loop-stall / core-1 starvation watermark; see loop() detector)
  // TASK-934 soak instrumentation (pure observation; reset by telnet 'z'):
  uint32_t iMinMaxBlock            = 0xFFFFFFFF; // smallest contiguous free block (maxBlock) seen since boot/reset
  uint32_t aMaxBlockBucket[5]      = {0, 0, 0, 0, 0}; // 1 Hz maxBlock histogram, mutually-exclusive ranges: [0]<2k [1]2k-4k [2]4k-8k [3]8k-16k [4]>=16k
  // TASK-1017 load-test instrumentation (ADR-147 gate observability; reset by telnet 'z'):
  uint8_t  iRestInflightHwm        = 0; // high-watermark of concurrent REST in-flight requests (restAPI.ino restInFlight) since boot/reset
  uint8_t  iWebfileInflightHwm     = 0; // high-watermark of concurrent web-file-serve in-flight requests (restAPI.ino webFileInFlight) since boot/reset
  uint16_t iWebCutCount            = 0; // TASK-3710: web answers that did not fit in memory and were not sent (webNoteCut). This and the two iWebCutLast* fields each fill a 2-byte gap
  uint32_t iWebfileQueued          = 0; // actual deferrals, once per response
  uint32_t iWebfileAdmitted        = 0; // deferred responses admitted to stream
  uint32_t iWebfileCancelled       = 0; // deferred responses destroyed before admission
  uint32_t iWebfileTimeout         = 0; // pending deadline refusals
  uint32_t iWebfileMaxWaitMs       = 0; // longest observed pending wait, rollover-safe
  uint8_t  iWebfilePending         = 0; // observed queue depth, never used for admission
  uint8_t  iWebfilePendingHwm      = 0;
  uint16_t iWebCutLastDramBlock    = 0; // TASK-3710: largest DRAM block when the last cut answer ran out of memory (B, capped at 65535)
  uint32_t iRest503Count           = 0; // lifetime REST 503s from the concurrency gate (processAPI)
  uint16_t iRestLowHeapMinBlock    = 0xFFFF; // smallest / last largest-free-block (B, capped at 65535) seen at a low-heap refusal; 0xFFFF = none yet
  uint16_t iRestLowHeapLastBlock   = 0;
  uint32_t iRestLowHeapCount       = 0; // lifetime REST refusals "low heap" (sendApiBusyLowHeap): a handler floor, not the admission rule
  uint32_t iWebfile503Count        = 0; // lifetime web-file-serve 503s from the concurrency gate (webFileGateTryAdmit)
  uint32_t iWebConn503Count        = 0; // 503s from the web connection cap (restAPI.ino webConnCapExceeded, ADR-188)
  uint32_t iWebAckAbortCount       = 0; // web connections aborted on the ack timeout (webServerCompat.h webBeginRequest, ADR-189)
  // TASK-1673: snapshot taken by the loop task at the lowest free heap it has seen (the native
  // watermark hd_min_free_heap can be lower: the loop only sees what it samples).
  uint32_t iDipFreeHeap            = 0xFFFFFFFF;
  uint32_t iDipMaxBlock            = 0;
  uint32_t iBootBlkPreWifi         = 0;  // TASK-3652: largest block just before startWiFi() (0 = not reached)
  uint32_t iBootBlkSetupEnd        = 0;  // TASK-3652: largest block at the end of setup() (0 = not reached)
  uint32_t iDipTxBytes             = 0;  // bytes port-80 pcbs hold in their send queue
  uint16_t iDipTxPcbs              = 0;  // port-80 pcbs with unsent/unacked data
  uint16_t iDipActivePcbs          = 0;
  uint16_t iDipTimeWaitPcbs        = 0;
  uint8_t  iDipFiles               = 0;  // file streams admitted by the file gate
  uint8_t  iDipRest                = 0;  // REST requests in flight
  uint8_t  iDipWs                  = 0;  // WebSocket clients
  uint16_t iDipMqttQueue           = 0;  // TASK-1679: MQTT outbox entries at the dip
  uint32_t iDipMqttTxBytes         = 0;  // TASK-1679: bytes queued in lwIP on the broker connection at the dip
  uint16_t iMqttQueueHwm           = 0;  // TASK-1679: largest MQTT outbox seen by the loop since the last reset
  uint16_t iWebCutLastFree         = 0;  // TASK-3710: free heap at that same moment (B, capped at 65535)
  // TASK-1679: lowest heap-window minimum that fell inside a file response's library ack,
  // the free heap just before that ack, and how many acks lowered the minimum.
  uint32_t iAckLowMin              = 0xFFFFFFFF;
  uint32_t iAckLowFreeBefore       = 0;
  uint32_t iAckLowHits             = 0;
  // TASK-1870.1: ipc0/ipc1 stack bytes free at the low point, taken right after the hardware detection
  // in setup(); -1 when not taken (no runtime detection, or the task was not found).
  int32_t  iIpc0StackMinHwDetect   = -1;
  int32_t  iIpc1StackMinHwDetect   = -1;
  uint8_t  iAckLowFiles            = 0;  // file streams admitted at that moment
  uint8_t  iWebShiftCount          = 0;  // TASK-3698: answers broken off because a value changed between two pieces (stops at 255; fills a padding byte)
  uint16_t iTcpActivePcbs          = 0; // lwIP active TCP PCB count, sampled 1 Hz from the loop task (platformTcpActivePcbCount)
};

enum RestPerfTarget : uint8_t {
  REST_PERF_NONE = 0,
  REST_PERF_SAT_STATUS,
  REST_PERF_DEVICE_INFO,
  REST_PERF_SETTINGS
};

struct RestPerfSample {
  uint32_t iLastTotalMs     = 0;
  uint32_t iLastSendMs      = 0;
  uint32_t iLastRenderMs    = 0;
  uint32_t iLastChunkCount  = 0;
  uint32_t iMaxTotalMs      = 0;
  uint32_t iSampleCount     = 0;
};

struct RestPerfSection {
  RestPerfSample satStatus;
  RestPerfSample deviceInfo;
  RestPerfSample settings;
  RestPerfTarget eActiveTarget = REST_PERF_NONE;
  uint32_t       iActiveSendMs = 0;
  uint32_t       iActiveChunkCount = 0;
};


struct OTGWState {
  HardwareSection    hw;          // state.hw.eMode, state.hw.bOLEDPresent
  NetworkSection     net;         // state.net (always present; fields vary by platform/build)
  PICSection         pic;         // state.pic.bAvailable, state.pic.sFwversion
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
  OTDirectSection    otd;         // state.otd — OT-direct schedule/override stats (OTGW32)
#endif
  OTBusState       otBus;       // state.otBus.bOnline, state.otBus.bBoilerState
  MQTTRuntimeSection mqtt;        // state.mqtt.bConnected
  FlashSection       flash;       // state.flash.bESPactive, state.flash.iPICprogress
  DebugSection       debug;       // state.debug.bOTmsg, state.debug.bMQTT
  UptimeSection      uptime;      // state.uptime.iSeconds, state.uptime.iRebootCount
  HeapDiagSection    heapdiag;    // state.heapdiag.iMqttDropsTotal, ...
  RestPerfSection    restperf;    // state.restperf — last REST timing breakdown for profiled endpoints
  DiscoverySection   discovery;   // state.discovery.iPublishedTopicCount, ... (ADR-062)
  PicSettingsSection picSettings; // state.picSettings — PR=-polled settings from PIC
  SATRuntimeSection  sat;         // state.sat — SAT thermostat controller
  StatusMessage      statusMessage = StatusMessage::None;
  bool               bSetupComplete = false;
};

OTGWState state;

// Central PIC availability guard — returns true when a PIC is available.
// Set at boot by detectPIC() and can flip true at runtime if a PIC banner is received.
// All PIC-related operations (commands, queries, upgrades) check this before proceeding.
inline bool isPICEnabled() {
#if HAS_PIC
  return state.pic.bAvailable;
#else
  return false;  // compiled out on OTGW32
#endif
}

// Returns true when OT-direct hardware is active (OTGW32 with working OT bus).
inline bool isOTDirectEnabled() {
#if HAS_DIRECT_OT
  return state.hw.eMode == HW_MODE_OT_DIRECT;
#else
  return false;  // compiled out on PIC boards
#endif
}

inline bool hasOTCommandInterface() {
  return isPICEnabled() || isOTDirectEnabled();
}

// Returns a PROGMEM string describing the hardware mode for display/MQTT/REST.
// TASK-865.17: HW_MODE_UNKNOWN reports "Detecting" so the boot-mode indicator
// reads naturally before detection resolves (the AC's third state). By the time
// the web UI / MQTT load, eMode is normally already resolved to PIC/OT-Direct.
inline const __FlashStringHelper* hardwareModeName() {
  switch (state.hw.eMode) {
    case HW_MODE_PIC:        return F("PIC");
    case HW_MODE_OT_DIRECT:  return F("OT-Direct");
    case HW_MODE_DEGRADED:   return F("Degraded");
    default:                 return F("Detecting");
  }
}

// Returns a PROGMEM string describing the active network transport.
inline const __FlashStringHelper* networkModeName() {
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  return (state.net.eMode == NET_ETHERNET) ? F("Ethernet") : F("WiFi");
#else
  return F("WiFi");
#endif
}

//===================[ Unified network helpers ]===================
// Single API for checking connectivity and retrieving IP/MAC regardless
// of whether WiFi or Ethernet is the active transport.
// On ESP8266 the Ethernet branches compile away entirely (HAS_ETH_CAPABLE=0).

inline bool isNetworkUp() {
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (state.net.eMode == NET_ETHERNET) return true;  // Ethernet: link was verified by loopEthernet()
#endif
  if (state.net.bAPFallback) return true;  // SoftAP counts as network-up for web/telnet
  return (WiFi.status() == WL_CONNECTED);
}

// TASK-3617 (Robert, 2026-12-20): a real uplink, Ethernet or a connected WiFi station. Unlike isNetworkUp() the SoftAP
// fallback does not count: "Alleen in een echte verbinding via wifi of ethernet mag je data zenden." MQTT, WebSocket and
// the webhook send only while this is true; the web server itself keeps serving over the AP.
inline bool isUplinkUp() {
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (state.net.eMode == NET_ETHERNET) return !ethResetBusy();  // link verified by loopEthernet(); TASK-3740: not during a chip reset
#endif
  return (WiFi.status() == WL_CONNECTED);            // station link only; the AP fallback is not an uplink
}

// Forward declarations for Ethernet.ino helpers (defined after this header)
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
String getEthernetIPString();
String getEthernetMACString();
#endif

inline String getActiveIP() {
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (state.net.eMode == NET_ETHERNET) return getEthernetIPString();
#endif
  return WiFi.localIP().toString();
}

inline String getActiveMAC() {
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (state.net.eMode == NET_ETHERNET) return getEthernetMACString();
#endif
  return WiFi.macAddress();
}

// Returns a PROGMEM string describing the board variant. BOARD_NAME comes from
// the board's section in boards.h (same pattern as HW_TYPE_NAME), so no raw
// BOARD_* conditionals are needed here (ESP-abstraction rule).
inline const __FlashStringHelper* boardName() {
  return F(BOARD_NAME);
}

// Returns the hardware-type slug (board class) — machine-readable. Distinct from
// hardwareModeName() (runtime operational mode) and boardName() (display string).
// This is the contract codepath/UI selection switches on; see ADR-113.
// Values: "otgw-original" (PIC), "otgw32" (OTDirect) or "diyless-s3mini" (OTDirect on
// the DIYLESS shields, ADR-357 decision 6); future "ot-thing".
// On the fixed boards this is the compile-time HW_TYPE_NAME. On the combo
// board (ADR-127 §runtime identity, amending ADR-113 §1) it follows the
// boot-detected mode, so a combo in PIC mode advertises "otgw-original" and in
// OTDirect mode "otgw32". TASK-3531: state.hw.bDiyless is set where setup() starts
// OT-Direct on the DIYLESS path (boardmode 4), and only there.
inline const __FlashStringHelper* hardwareTypeName() {
#if HAS_RUNTIME_HW_DETECT
  if (state.hw.eMode == HW_MODE_PIC) return F("otgw-original");
  return (state.hw.eMode == HW_MODE_OT_DIRECT && state.hw.bDiyless) ? F("diyless-s3mini") : F("otgw32");
#else
  return F(HW_TYPE_NAME);
#endif
}

#if HAS_PIC
inline bool isGatewayFirmware() { return strcmp_P(state.pic.sType, PSTR("gateway")) == 0; }
// Diagnostic firmware replaces the OpenTherm protocol with an interactive text
// test menu, so anything that assumes OT semantics has to know. Uses the typed
// accessor rather than state.pic.sType, because this is also read from PIC-task
// context: firmwareType() returns a library-owned static and touches no
// OTGWState (ADR-123).
inline bool isDiagnoseFirmware() { return OTGWSerial.firmwareType() == FIRMWARE_DIAG; }
#else
inline bool isGatewayFirmware() { return false; }
inline bool isDiagnoseFirmware() { return false; }
#endif

//===================[ Persistent Settings — serialized to LittleFS (ADR-051) ]===================
// Sub-section structs for OTGWSettings — groups configuration by feature area.
// Hungarian prefixes: b=bool, s=string/char[], i=int/uint, f=float

// MQTTSettingsSection moved to MQTTstuff.h (ADR-079/TASK-326 AC3; merged per ADR-081)
// NOTE: settings.mqtt.bDiscoveryAutoVerify (ADR-062/TASK-349/351) is referenced by
// restAPI.ino, settingStuff.ino, and OTGW-firmware.ino. The field must be added to
// MQTTSettingsSection in MQTTstuff.h for the tree to compile — this is a cross-file
// concern owned by the MQTT implementer, not resolvable from this header.

// NTPSection moved to NTPtypes.h (ADR-079/TASK-326 AC3)

// SensorsSection moved to Sensorstypes.h (ADR-079/TASK-326 AC3)

// S0Section moved to S0types.h (ADR-079/TASK-326 AC3)

// OutputsSection moved to Outputstypes.h (ADR-079/TASK-326 AC3)

// WebhookSection moved to Webhooktypes.h (ADR-079/TASK-326 AC3)

// UISection moved to UItypes.h (ADR-079/TASK-326 AC3)

// PICBootSection moved to PICtypes.h (ADR-079/TASK-326 AC3)

//--- SAT (Smart Autotune Thermostat) settings ---
// Ported from SAT releases/thermo-nova (https://github.com/Alexwijn/SAT)
// with permission from the SAT authors.
// SATSection moved to settings_sat.h (ADR-079/TASK-326)

// OTDirectSettingsSection moved to OTDirecttypes.h (ADR-079/TASK-326)

// EthernetSection moved to Networktypes.h (ADR-079/TASK-326 AC3)


// DeviceSection moved to Devicetypes.h (ADR-079/TASK-326 AC3)

struct OTGWSettings {
  // Device-level fields (universal device identity)
  char sHostname[41] = _HOSTNAME;
  char sHTTPpasswd[41] = "";  // HTTP Basic Auth password (empty = no authentication required)
  bool bLEDblink     = true;
  bool bDarkTheme    = false;
  bool bMyDEBUG      = false;
  bool bNightlyRestart = false;  // scheduled daily restart for heap recovery
  bool bTelnetEnabled = true;    // TASK-1644: debug console on port 23 (no login; keys u/i drive the GPIO output)
  uint8_t iRestartHour = 4;     // hour (0-23) for nightly restart
  // Combo board (ADR-127 / ADR-158) persisted hardware-mode selector / override.
  // 0 = auto (boot-detect PIC vs OTDirect + S3 Mini vs S3 Mini Pro, then cache
  // the result here), 1 = force PIC (S3 Mini), 2 = force OTDirect,
  // 3 = force PIC (S3 Mini Pro). Ignored on the fixed boards.
  uint8_t iBoardMode = 0;

  // Named sub-sections — access as settings.mqtt.sBroker, settings.ntp.sTimezone, etc.
  DeviceSection       device;
  WifiSection         wifi;
  MQTTSettingsSection mqtt;
  NTPSection          ntp;
  SensorsSection      sensors;
  S0Section           s0;
  OutputsSection      outputs;
  WebhookSection      webhook;
  UISection           ui;
  LocationSection     location;   // TASK-3341 (ADR-336): latitude and longitude of the home
  PICBootSection     picBoot;
  SATSection          sat;
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
  OTDirectSettingsSection otd;
#endif
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  EthernetSection     eth;
#endif
  DiagSettingsSection diag;   // TASK-1665: local recording flag (DiagRecordingOn), ADR-268
};

OTGWSettings settings;

// TASK-1719: true when the web UI may show OT-Direct settings and elements. In PIC
// mode (board mode 1 = Classic S3 Mini, 3 = Classic S3 Mini Pro, or a live PIC) it is
// false, also when the forced PIC turned out dead. Needs `settings`, so it lives here.
inline bool isOTDirectUiExposed() {
#if !HAS_DIRECT_OT
  return false;
#elif HAS_RUNTIME_HW_DETECT
  if (settings.iBoardMode == 1 || settings.iBoardMode == 3) return false;
  return !isPICEnabled();
#else
  return true;
#endif
}

// TASK-3981: a TT= or TC= is active on OT-Direct, so its answers on MsgID 9 hold that value.
inline bool otdRemoteOverrideActive() {
#if HAS_DIRECT_OT
  return isOTDirectEnabled() && state.otd.eOverrideMode != OT_OVERRIDE_NONE;
#else
  return false;
#endif
}

// TASK-3528 (Robert 2026-12-17, "A + stappen 1-3"): is this the module of a LOLIN S3 Mini or
// S3 Mini Pro? The chip's eFuse says so (ESP32-S3FH4R2, flash and PSRAM in the package); only
// when its codes are unknown does PSRAM decide, as before. PSRAM alone is no LOLIN marker: an
// OTGW32 with a WROOM-1 N8R2 module has quad PSRAM that the qspi build finds.
inline bool isLolinModule() {
  const int8_t v = platformModuleLolinVerdict();
  return v >= 0 ? (v == 1) : psramFound();
}

// TASK-1730 (Robert 2026-11-08): the W5500 and the OT-Direct GPIOs may only be touched
// on a board that can be an OTGW32, never in PIC mode. On the combo that means: board
// mode not 1/3 (no Classic persisted or forced), no PIC enabled, no S3 Mini Pro IMU
// found, and not a LOLIN module. That last term tells the boards apart even when the PIC
// never answered: a Classic always carries a LOLIN S3 Mini / Mini Pro (ESP32-S3FH4R2), an
// OTGW32 never does (TASK-3528: by eFuse, no longer by PSRAM).
// Fixed boards: the compile-time class.
inline bool isOtgw32HardwarePossible() {
#if HAS_RUNTIME_HW_DETECT
  if (settings.iBoardMode == 1 || settings.iBoardMode == 3) return false;
  return !isPICEnabled() && !state.hw.bClassicPro && !isLolinModule();
#else
  return HAS_DIRECT_OT && !isPICEnabled();
#endif
}

// ADR-357 item 4 (TASK-3524): boardmode 4 (DIYLESS shields on a LOLIN S3 Mini) may only drive its OT lines on
// the module it was made for: an ESP32-S3FH4R2 by eFuse (in-package flash and PSRAM) without the S3 Mini Pro
// IMU. A Classic in a socket has the same module; the PIC probe in the boot path tells it apart first.
inline bool isDiylessModulePossible() {
#if HAS_RUNTIME_HW_DETECT
  return platformModuleKind() == MODULE_KIND_FLASH_PSRAM && !state.hw.bClassicPro;
#else
  return false;
#endif
}

// [restart-power-cut:begin]
// TASK-3709 (GitHub #738): on a DIYLESS board every software restart in the evidence hangs until the power is
// removed, and the boiler can fire meanwhile. Until the cause is known this board gets no software restart and no
// web update; the user removes the power. bDiyless: running on the DIYLESS pins, also after the user picked another
// board that waits for the restart. The rest: board mode 4 just chosen, or in a settings.ini uploaded this boot (a
// restored backup: RAM keeps the old mode), and not restarted yet. Every other board: false.
// NOT seen: a DIYLESS unit booted in mode 0 to 3, which looks like a Classic with a dead PIC.
inline bool restartNeedsPowerCut() {
#if HAS_RUNTIME_HW_DETECT
  return state.hw.bDiyless ||
         ((settings.iBoardMode == 4 || state.hw.bDiylessUploaded) && isDiylessModulePossible() && !isPICEnabled());
#else
  return false;
#endif
}
#define POWER_CUT_RESTART_TEXT "This board cannot restart from the web page. Remove the power for 10 seconds, then switch it on again. " \
                               "Do not use the reset button. Unplug a USB cable too."
#define POWER_CUT_UPDATE_TEXT  "this board cannot be updated over Wi-Fi. Update it over USB with flash_otgw."
// [restart-power-cut:end]

// The same, after OT-Direct actually started (eMode resolved to HW_MODE_OT_DIRECT):
// the only state in which the W5500 probe runs (it clocks GPIO12 = PIC reset on a Classic).
inline bool isConfirmedOtgw32() {
  return isOtgw32HardwarePossible() && state.hw.eMode == HW_MODE_OT_DIRECT;
}

// ---- Combo runtime pin resolution (ADR-127; ADR-158 adds the S3 Mini Pro) --
// The combo binary carries THREE pin maps: OTGW32 (PIN_*), Classic-on-S3-Mini
// (PIN_CLASSIC_*) and Classic-on-S3-Mini-Pro (PIN_CLASSIC_PRO_*). These
// accessors pick the live one. Defined here (not next to the other hw helpers)
// because they need the `settings` instantiation: peripherals come up BEFORE
// hardware detection (WiFi-portal-first boot, TASK-853), so resolution falls
// back to the persisted settings.iBoardMode — every boot after the first
// detection has the cached mode and picks the right pins immediately.
// Unresolved auto (very first boot) defaults to the CLASSIC pins, EXCEPT when
// the early IMU probe flagged a Pro (state.hw.bClassicPro): the 0x26 watchdog
// disarm at the top of setup() is the safety-critical consumer and a Pro's
// watchdog lives on the Pro I2C bus. A stray I2C/LED write on the OTGW32 (where
// those GPIOs are re-initialized after detection) is benign. On the fixed
// boards everything folds to the single compile-time pin map.
enum ComboPinMap : uint8_t {
  COMBO_MAP_OTGW32      = 0,   // OTDirect (no PIC)
  COMBO_MAP_CLASSIC     = 1,   // PIC — LOLIN S3 Mini in the Classic socket
  COMBO_MAP_CLASSIC_PRO = 2,   // PIC — LOLIN S3 Mini Pro in the Classic socket
  COMBO_MAP_DIYLESS_S3MINI = 3,   // OTDirect — DIYLESS OpenTherm shields on a LOLIN S3 Mini (ADR-357, boardmode 4)
};
// The value is the row of kBoardProfiles in boards.h (ADR-357): every per-board pin and capability is read there.
inline ComboPinMap comboActivePinMap() {
#if HAS_RUNTIME_HW_DETECT
  // Explicit override / cached decision (persisted in settings.iBoardMode).
  switch (settings.iBoardMode) {
    case 1: return COMBO_MAP_CLASSIC;      // forced PIC (S3 Mini)
    case 2: return COMBO_MAP_OTGW32;       // forced OTDirect
    case 3: return COMBO_MAP_CLASSIC_PRO;  // forced PIC (S3 Mini Pro)
    case 4: return COMBO_MAP_DIYLESS_S3MINI;  // DIYLESS shields on a LOLIN S3 Mini (ADR-357)
    default: break;                        // 0 = auto
  }
  // auto: a module that is not a LOLIN can only be an OTGW32 (TASK-3528), so it never gets the
  // Classic pins, not even before detection: no 0x26 disarm on 35/36, which are octal PSRAM lines
  // on an N8R8. Otherwise the early IMU probe flags a Pro, then the PIC/OTDirect axis decides
  // (default Classic until the PIC probe settles eMode).
  if (!isLolinModule()) return COMBO_MAP_OTGW32;
  if (state.hw.bClassicPro) return COMBO_MAP_CLASSIC_PRO;
  return (state.hw.eMode == HW_MODE_OT_DIRECT) ? COMBO_MAP_OTGW32 : COMBO_MAP_CLASSIC;
#else
  return COMBO_MAP_OTGW32;  // fixed boards: single pin map, value unused
#endif
}
inline int activeI2cSda() {
#if HAS_RUNTIME_HW_DETECT
  return boardProfileAt(comboActivePinMap()).i2cSda;   // ADR-357 board profile
#else
  return PIN_I2C_SDA;
#endif
}
inline int activeI2cScl() {
#if HAS_RUNTIME_HW_DETECT
  return boardProfileAt(comboActivePinMap()).i2cScl;
#else
  return PIN_I2C_SCL;
#endif
}
// TASK-3531: a board profile without an I2C bus (DIYLESS: D1/D2 carry the Master shield) has -1 pins. Never pass them
// to Wire.begin(): Arduino-ESP32 3.x TwoWire::initPins() reuses the previously configured pins for a negative argument
// (Wire.end() keeps them), so the bus would come back on the OT lines. Every Wire user of the active map checks this.
inline bool boardHasI2cBus() { return activeI2cSda() >= 0 && activeI2cScl() >= 0; }
#if HAS_RUNTIME_HW_DETECT
inline int activeButton() { return boardProfileAt(comboActivePinMap()).button; }
inline int activeLed1()   { return boardProfileAt(comboActivePinMap()).led1; }
inline int activeLed2()   { return boardProfileAt(comboActivePinMap()).led2; }
// PIC reset differs between the two Classic modules (S3 Mini 12, Pro 40). The
// OTGWSerial ctor binds the S3 Mini pin at global-init; it is re-pinned after
// detection via OTGWSerial.setResetPin(activePicRst()). OTGW32 has no PIC.
// [pic-rst-pin:begin] TASK-1402
// Forced OT-Direct (iBoardMode 2) resolves the OTGW32 map, whose PIC reset (12)
// is the I2C SDA on a Pro. The TASK-1031 recovery probe in that mode still
// resets a PIC, so it uses the Pro's reset (40) when the IMU probe found a Pro.
inline int picRstPinFor(ComboPinMap map, uint8_t boardMode, bool classicPro) {
  const bool pro = (map == COMBO_MAP_CLASSIC_PRO) || (boardMode == 2 && classicPro);
  return pro ? PIN_CLASSIC_PRO_PIC_RST : PIN_PIC_RST;
}
// [pic-rst-pin:end]
inline int activePicRst() {
  return picRstPinFor(comboActivePinMap(), settings.iBoardMode, state.hw.bClassicPro);
}
#endif

// [board-pin-reserved:begin] TASK-1552
// True when a user-configurable GPIO (S0 counter, Dallas bus, relay output)
// would land on a pin the board itself drives. The defaults carried over from
// 1.x (S0 = 12, output = 16) hit the PIC reset and LED1 on the S3 Mini and the
// I2C SDA of the 0x26 watchdog on the S3 Mini Pro (boards.h pin tables), so
// the callers refuse such a pin instead of reconfiguring it.
// On every ESP32-S3: GPIO 19/20 are the native USB D-/D+ (USB flashing and the
// console) and GPIO 26-32 carry the SPI flash / in-package PSRAM.
inline bool boardPinReserved(int pin, ComboPinMap map) {
  if (pin == 19 || pin == 20) return true;
  if (pin >= 26 && pin <= 32) return true;
#if HAS_RUNTIME_HW_DETECT
  return boardProfileReserves(map, pin);   // ADR-357: the pins of the active board profile (boards.h)
#else
  (void)map;
#if defined(PIN_OT_MASTER_IN)
  return pin == PIN_BUTTON || pin == PIN_CONFIG_BUTTON || pin == PIN_LED1 ||
         pin == PIN_LED2 || pin == PIN_LED_GREEN || pin == PIN_I2C_SCL ||
         pin == PIN_I2C_SDA || pin == PIN_OT_MASTER_IN || pin == PIN_OT_MASTER_OUT ||
         pin == PIN_OT_SLAVE_IN || pin == PIN_OT_SLAVE_OUT || pin == PIN_STEPUP_ENABLE ||
         pin == PIN_BYPASS_RELAY || pin == PIN_SPI_CS || pin == PIN_SPI_INT ||
         pin == PIN_SPI_RST || pin == PIN_SPI_SCK || pin == PIN_SPI_MISO ||
         pin == PIN_SPI_MOSI;
#else
  return pin == PIN_PIC_RX || pin == PIN_PIC_TX || pin == PIN_PIC_RST ||
         pin == PIN_I2C_SCL || pin == PIN_I2C_SDA || pin == PIN_BUTTON ||
         pin == PIN_LED1 || pin == PIN_LED2;
#endif
#endif
}
// [board-pin-reserved:end]
// TASK-3531: on an octal PSRAM module (N8R8 / R8 / R16V) GPIO 33-37 are the upper PSRAM data lines and DQS (ESP32-S3
// datasheet section 2.3.5), so a sensor, S0 or output pin there is refused like a board pin.
inline bool isBoardReservedPin(int pin) {
  return boardPinReserved(pin, comboActivePinMap()) || (pin >= 33 && pin <= 37 && platformModulePsramOctal());
}

// [board-has-output:begin] TASK-3120 (Robert Q32 A)
// The OTGW32 has no pad for the GPIO output (no net on the ESP32-S3 module, no terminal on J4), so the output is hidden
// there: not started, not enabled by a setting, has_output_pin false in device/info. A runtime predicate, not a compile
// time macro: the combo image picks its board at boot (HAS_RUNTIME_HW_DETECT), like boardPinReserved().
inline bool boardHasOutputPin(ComboPinMap map) {
#if HAS_RUNTIME_HW_DETECT
  return boardProfileHas(map, BOARD_CAP_OUTPUT_PIN);   // ADR-357 board profile
#else
  (void)map;
  return !HAS_DIRECT_OT;   // a fixed OTGW32 build has none, a fixed Classic build has the D1-mini holes
#endif
}
inline bool boardHasOutputPin() { return boardHasOutputPin(comboActivePinMap()); }
// [board-has-output:end]

// [legacy-pin-defaults:begin] TASK-1698
// The S0 and output defaults carried over from 1.x (12 and 16) are board pins on both Classic S3
// modules (see the TASK-1552 block above), so S0 or the output did nothing until the user changed
// the pin. On a Classic map a stored legacy default moves to a free D1-mini hole:
//   S0:     D6 hole, the hole the 1.x default used (ESP8266 GPIO12): S3 Mini 13, S3 Mini Pro 39
//   output: S3 Mini D7 hole (11); S3 Mini Pro D8 hole (37), because its D7 hole (38) is the TFT MOSI.
//           The Mini's D8 hole (10) is the sensor default.
// Sources: LOLIN variants lolin_s3_mini / lolin_s3_mini_pro pins_arduino.h (MISO/MOSI/SS =
// 13/11/10 and 39/38/37; TFT on 33-36, 38, 40) and docs/hardware/combo-esp32-s3-pinout.md.
// A pin the user chose stays, and so does a legacy default whose new hole another feature holds.
// TASK-3120 (Robert Q32 A, 'S0 is belofte van mij'): on the OTGW32 map the Dallas default 10 is the step-up enable pin,
// so a stored 10 becomes GPIO 4 (the 1-Wire pin of the board); the S0 default 12 is the W5500 SCK, so a stored 12 becomes
// GPIO 5, the DI pad of the terminal block (net SWR; the hardware owner confirmed 2026-11-27: 330 R series, 3k3 pull-up,
// 470 pF to ground; not yet tested with an S0 meter). A target another feature holds stays unmoved. The output default 16 is the W5500 RST; the output is hidden on the OTGW32
// (boardHasOutputPin() below), so it is not moved there. A stored pin that is not the legacy default never moves.
#define LEGACY_S0_PIN            12
#define LEGACY_OUTPUT_PIN        16
#define LEGACY_SENSOR_PIN        10
#define CLASSIC_S0_PIN           13   // S3 Mini, D6 hole
#define CLASSIC_PRO_S0_PIN       39   // S3 Mini Pro, D6 hole
#define CLASSIC_OUTPUT_PIN       11   // S3 Mini, D7 hole
#define CLASSIC_PRO_OUTPUT_PIN   37   // S3 Mini Pro, D8 hole
#define OTGW32_DALLAS_PIN        4    // PIN_1WIRE, boards.h
#define OTGW32_S0_DEFAULT_PIN    5    // DI pad of the terminal block (net SWR), untested with an S0 meter
#define PIN_KEEP                 1000 // "no migration on this map"
inline int legacyPinMigrated(int stored, int legacy, ComboPinMap map, int classicPin, int proPin, int otgw32Pin,
                             int busyA, int busyB) {
  if (stored != legacy) return stored;
  if (map == COMBO_MAP_DIYLESS_S3MINI) return stored;   // TASK-3531: a LOLIN S3 Mini; the OTGW32 pads do not exist there
  const int target = (map == COMBO_MAP_CLASSIC) ? classicPin : (map == COMBO_MAP_CLASSIC_PRO) ? proPin : otgw32Pin;
  if (target == PIN_KEEP) return stored;
  if (target >= 0 && (target == busyA || target == busyB)) return stored;   // -1 (not set) is never "busy"
  return target;
}
// [legacy-pin-defaults:end]

// [setting-gpio-range:begin] TASK-1686
// The GPIO numbers the sensor, S0 and output pin settings accept: the ESP32-S3 has GPIO 0-21 and
// 26-48 (22-25 do not exist). The 0-16 range came from the ESP8266 and kept the S3 Mini Pro's free
// holes D6-D8 (GPIO 39/38/37) out of reach. Board pins inside the set stay refused where the pin is
// used (isBoardReservedPin() in initSensors(), initS0Count() and validateGPIOOutputsConfig()).
#define SETTING_GPIO_MAX 48
inline bool settingGpioInRange(int pin) { return pin >= 0 && pin <= SETTING_GPIO_MAX && !(pin >= 22 && pin <= 25); }
// [setting-gpio-range:end]

//===================[ Global variables — not part of settings or state ]===================
WiFiClient  wifiClient;
char        cMsg[CMSG_SIZE];
char        otTopic[OT_TOPIC_LEN];  // Shared MQTT topic scratch for OT print_* functions (sequential, not re-entrant)
char        lastReset[24] = "";   // platformResetReason(): 18 characters at most, tests/test_reset_reason_names.py
char        lastResetRaw[16] = "";   // TASK-1904: "0xNN/0xNN", the raw reset code of core 0 / core 1
bool        g_extWdResetAtBoot = false;   // TASK-1904: the external 0x26 watchdog reset this boot (readExtWatchdogResetFlag())
// TASK-1918 / ADR-239: the safeboot updater's bootloader load writes 0x20 B at 0x50000200 every time safeboot
// starts (an app OTA). This guard holds that range, so every RTC_NOINIT record of this firmware starts at or above
// 0x50000220. It is initialised RTC data (.rtc.data), which the IDF linker script places before .rtc.bss and
// .rtc_noinit, so its place does not depend on source or LTO order (an RTC_NOINIT guard landed after the static
// records). TASK-3848: the records are one struct now, RtcRecords.h. The bootloader reloads it on every boot of this firmware; it is padding, never read or written as data.
// scripts/check_rtc_layout.py, run by build.py on the ELF, fails the build when a record lands below 0x50000220.
RTC_DATA_ATTR __attribute__((used)) uint8_t g_rtcSafebootGuard[32] = {0x5B};
uint32_t    MQTTautoConfigMap[8] = { 0 };
uint32_t    MQTTautoCfgPendingMap[8] = { 0 };  // bitmap for async MQTT discovery drip
// Deferred settings write timer (Finding #23: coalesce flash writes)
uint32_t  timerFlushSettings_interval = 2000;  // 2 second debounce
uint32_t  timerFlushSettings_due = 0;          // initially not due
byte      timerFlushSettings_type = 0;         // SKIP_MISSED_TICKS

// Helper inline function to check if any firmware flash is in progress
inline bool isFlashing() {
  return state.flash.bESPactive || state.flash.bPICactive;
}

//Use acetime
using namespace ace_time;
// TASK-3742: one zone (the setting) is in use at a time. Two callers keep theirs for up to 300 s, so after a change of the
// setting the old and the new zone are both needed: 2 is the least.
static const int CACHE_SIZE = 2;
static ExtendedZoneProcessorCache<CACHE_SIZE> zoneProcessorCache;
static ExtendedZoneManager timezoneManager(
  zonedbx::kZoneAndLinkRegistrySize,
  zonedbx::kZoneAndLinkRegistry,
  zoneProcessorCache);

const char *weekDayName[]  {  "Unknown", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Unknown" };
const char *flashMode[]    { "QIO", "QOUT", "DIO", "DOUT", "Unknown" };

//===================[ Module-local variables with extern declarations ]===================
// Dallas sensor variables — definitions in sensors_ext.ino
byte      OTGWdallasdataid = 246;                // foney dataid for temp sensor autoconfigure
int       DallasrealDeviceCount = 0;             // Total temperature devices found on the bus
bool      bSensorsDetected = false;              // Runtime: true when sensors initialized this boot
#define   MAXDALLASDEVICES 16                    // maximum number of devices on the bus

// Define structure to store temperature device addresses found on bus with their latest tempC value
struct
{
  DeviceAddress addr;
  float tempC;
  uint32_t lasttime;   // epoch seconds; 32 bits keep the record at 16 bytes and make the read by the web server one step
} DallasrealDevice[MAXDALLASDEVICES];
// prototype to allow use in restAPI.ino
char* getDallasAddress(DeviceAddress deviceAddress);
// forward declarations — defined in sensors_ext.ino (concatenated after handleDebug.ino)
void pollSensors();
// forward declarations — defined in s0PulseCount.ino (concatenated after OTGW-firmware.ino)
void initS0Count();
void sendS0Counters();

// S0 Counter variables — definitions here, used across modules
uint16_t  OTGWs0pulseCount;                       // Number of S0 pulses in measurement interval
uint32_t  OTGWs0pulseCountTot = 0;                // Number of S0 pulses since start of measurement
float     OTGWs0powerkw = 0.0f ;                  // Calculated kW actual consumption
time_t    OTGWs0lasttime = 0;                     // Last time S0 counters have been read
byte      OTGWs0dataid = 245;                     // foney dataid for counter autoconfigure

// Heap & discovery statistics (TASK-346): faux dataid used to anchor HA discovery
// configs for the 17 retained otgw-firmware/stats/* topics. Not an OT message ID;
// MQTTautoCfgPendingMap tracks this entry like any other in markAllMQTTConfigPending().
byte      OTGWheapstatsid = 247;                  // foney dataid for heap-stats autoconfigure

// Diagnostic discovery pseudo-IDs (TASK-540 / TASK-541):
//   248 — otgw-firmware/{reboot_count,reboot_reason,version,hostname}
//   249 — otgw-pic/{version,deviceid,firmwaretype,designer} (PIC-gated; picavailable removed per ADR-113 stage 2)
//   250 — otgw-pic/settings/* (15 PR=-polled topics, PIC-gated)
//   251 — 2.0.0-specific diagnostics: otgw32/flame_*, sat/ble_* health, sat/ch_pressure_status
//   252 — TASK-543 SAT control/PID/cycle/statistics primaries
//   253 — TASK-543 SAT BLE + pressure + weather primaries
//   254 — TASK-543 SAT binary primaries + flame status
//   255 — TASK-543 dynamic SAT zone discovery
//
// TASK-543 gating decision: publish discovery unconditionally on the dual-target
// 2.0.0 branch. Runtime/platform publish paths determine whether an entity has
// live data (for example ESP32-only weather/BLE fields on ESP8266 stay
// unavailable instead of disappearing from discovery).
// 244 — resetgateway button + gpioa/gpiob/leda-f select entities (PIC control;
//       discovery unconditional per the TASK-543 gating decision above)
byte      OTGWpiccontrolsid  = 244;
byte      OTGWfwinfoid       = 248;
byte      OTGWpicinfoid      = 249;
byte      OTGWpicsettingsid  = 250;
byte      OTGWotdirectid     = 243;   // ADR-124: OTDirect flame metrics, split out of 251 -> OT-Core (Pic) device
byte      OTGWdiag200id      = 251;
byte      OTGWsatcoreid      = 252;
byte      OTGWsatweatherid   = 253;
byte      OTGWsatbinaryid    = 254;
byte      OTGWsatzoneid      = 255;
// TASK-942 (GH #665): faux dataid anchoring the standalone hvac_mode/hvac_action HA
// sensors that mirror the unified climate entity's published topics. 242 is the first
// free slot below the 243-255 faux block; routed to the OT-Core device (deviceForOTId).
byte      OTGWhvacid         = 242;
// TASK-1123 (ADR-176): faux dataid anchoring the dhw_water_total sensor for the Home
// Assistant Energy dashboard; the first free slot below 242. queueNonOTDiscoveryIds()
// queues it at boot like the other faux ids; the state waits for a MsgID 19 sample.
byte      OTGWdhwmeterid     = 241;
// Dropped-command discovery pseudo-ID (TASK-1439; 1.x TASK-1431 uses 241 there):
// anchors the otgw-firmware/command_dropped sensor and the
// otgw-firmware/command_retry_exceeded binary sensor. First free slot below 241.
byte      OTGWcmddropid      = 240;
// PIC-attached temperature sensor discovery pseudo-ID (TASK-1940; 1.x TASK-1147 uses 242 there,
// which is OTGWhvacid here): anchors otgw-pic/temperature_reading. First free slot below 240.
// Announced on the first valid PR=E reading only, so a gateway without a sensor never shows it.
byte      OTGWpictempid      = 239;
// Cumulative DHW water total (TASK-1123), see dhwWaterMeter.ino.
extern double dhwWaterTotalL;
void updateDHWWaterMeter(float flowLitresPerMin, uint32_t nowMs);
bool dhwWaterMeterHasData();
bool dhwWaterMeterSaveDue(uint32_t nowMs);
void saveDHWWaterMeterIfDue(uint32_t nowMs);
void flushDHWWaterMeter();
void loadDHWWaterMeter();
void queueDHWWaterMeterReset();          // any task: ask loop() to zero the total (REST, MQTT)
void handlePendingDHWWaterMeterReset();  // loop(): zero RAM and file, publish 0
void sendDHWWaterTotal();                // publish dhw_water_total now (MQTTstuff.ino)
void publishDHWWaterMeter();             // the 60 s publish, silent until a MsgID 19 sample
uint8_t   satGetMaxZones();
bool      satShouldDiscoverZone(uint8_t zoneIndex);

// Forward declarations for helperStuff.ino functions called from template
// instantiations in OTGW-ModUpdateServer-impl.h (pulled in via networkStuff.h).
// Without these, GCC 4.8.2 (Arduino Core 2.7.4 toolchain) reports
// "'foo' was not declared in this scope" at template-instantiation time because
// the template uses these names before their actual definitions are parsed.
// GCC 10.3 (Core 3.1.2 toolchain) resolved this via ADL/2-phase lookup; 4.8.2
// does not. Keep these in sync with helperStuff.ino definitions.
void logBootSignature(const char *phase);          // one-line boot/runtime signature for field diagnostics
void requestDeferredReboot(const char *reason);    // mark reboot pending; actual reset fires from loop() on next tick
void performDeferredReboot();                      // called by loop() when g_rebootPending && !isFlashing()
bool isRebootPending();                            // true when a deferred reboot is queued
void rebootHeapWatermarkTick();                    // update min-free-heap watermark; called from loop()
uint32_t getMinFreeHeap();                         // read current heap watermark (wraps platformMinFreeHeap)
void     sampleHeapWatermark();                    // TASK-934: 1 Hz maxBlock min-watermark + histogram sampler
void     resetHeapWatermark();                     // TASK-934: zero soak watermark/histogram/pressure counters
void maybeWarnFlashMismatch();                     // one-shot flash-config sanity check at boot

//Now load Debug & network library
#include "debugStuff.h"
#include "debugFlags.h"          // TASK-1561: debug log flags by name (telnet keys + REST /api/v2/debug/flags)
#include "RemoteTelemetryEvents.h"      // TASK-1473: remote telemetry recorder event capture points (empty inline without HAS_REMOTE_TELEMETRY)
#include "StatisticsShare.h"     // TASK-3835: the registration switch and the release registered last
#include "tcpRingDiag.h"         // TASK-3119: 1 Hz lwIP / heap ring for the stall after a memory emergency, prerelease builds only (empty in a stable build)
#include "heapMapDiag.h"         // TASK-3329: telnet key M, internal heap block map (what pins the largest free block), prerelease builds only
#include "restGateDiag.h"        // TASK-3104: REST admission gate switches and statistics, prerelease builds only (empty in a stable build)
#include "OTHoldTraceHook.h"     // TASK-3920: what held an OpenTherm frame that goes out late, bench builds with -DOTGW_HOLD_TRACE only (empty otherwise)
#if defined(_VERSION_PRERELEASE)
void restGateLogTick();          // TASK-3104: one telnet line per second while restlog = 1 (restAPI.ino)
#endif
#include "networkStuff.h"
#include "helperStuff.h"
#include "graphHistoryStuff.h"   // TASK-1296: device-side Monitor graph history (ADR-081 stuff.h)


    // That's all folks...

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

#endif // OTGW_FIRMWARE_H
