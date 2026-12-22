/* 
***************************************************************************  
**  Program  : MQTTstuff
**  Version  : v1.8.0-beta.2
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**      Modified version from (c) 2020 Willem Aandewiel
**
**  TERMS OF USE: MIT License. See bottom of file.                                                            
***************************************************************************      
*/

#include <PubSubClient.h>           // MQTT client publish and subscribe functionality
#include <ctype.h>
#include <pgmspace.h>
#include "OTGW-Core.h"              // Core OpenTherm data structures and functions
#include "MQTTstuff.h"              // Structured discovery data layer (enums, structs, streaming API)
#include "mqtt_discovery_verify.h"  // Discovery-verify state machine (TASK-363: separate TU)
#include "mqttBrokerAddress.h"      // broker lookup decisions, host-testable (TASK-1250)

// MQTT Streaming Mode - ALWAYS ENABLED
// Large auto-discovery messages are sent in 128-byte chunks instead of
// requiring a large buffer resize. This prevents heap fragmentation on ESP8266.
// Similar to ESPHome's chunked MQTT publishing strategy.

#define MQTTDebugTln(...) ({ if (state.debug.bMQTT) DebugTln(__VA_ARGS__);    })
#define MQTTDebugln(...)  ({ if (state.debug.bMQTT) Debugln(__VA_ARGS__);    })
#define MQTTDebugTf(...)  ({ if (state.debug.bMQTT) DebugTf(__VA_ARGS__);    })
#define MQTTDebugf(...)   ({ if (state.debug.bMQTT) Debugf(__VA_ARGS__);    })
#define MQTTDebugT(...)   ({ if (state.debug.bMQTT) DebugT(__VA_ARGS__);    })
#define MQTTDebug(...)    ({ if (state.debug.bMQTT) Debug(__VA_ARGS__);    })

void doAutoConfigure();
void setMQTTConfigPending(const uint8_t MSGid);
void markAllMQTTConfigPending();
void clearMQTTConfigPending();
void publishNonOTDiscoveryConfigs();
void loopMQTTDiscovery();
static HaDiscoveryContext buildDiscoveryContext(bool isFirst);  // ADR-082: used by publishOverrideStates() before its definition

// Declare some variables within global scope

static IPAddress  MQTTbrokerIP;
static char       MQTTbrokerResolvedFor[sizeof(settings.mqtt.sBroker)];  // broker name MQTTbrokerIP was looked up for (TASK-1250)
static char       MQTTbrokerIPchar[16];   // max IPv4 "255.255.255.255"=15+nul; snprintf_P(sizeof) bounds (was 20)
constexpr size_t  MQTT_ID_MAX_LEN = 48;   // NodeId 'otgw-<chipid>' ~20, clientId/topicToken < 48 (was 96)
constexpr size_t  MQTT_NAMESPACE_MAX_LEN = 96;   // <topTopic(<=41)>/value|set/<NodeId(~20)> ~67 chars; 96 ample (was 192)
constexpr size_t  MQTT_TOPIC_MAX_LEN = 200;
constexpr size_t  MQTT_CLIENT_BUFFER_SIZE = 384;
constexpr size_t  MQTT_PROGMEM_STAGE_LEN = 63;
constexpr uint8_t MQTT_WRITE_MAX_RETRIES = 10;  // retry short TCP writes (yield to let lwIP sndbuf drain) before declaring desync
// TASK-1155. WiFiClient sets _timeout = 5000 and ClientContext::_is_timeout() resets
// its clock on every byte of progress, so a short write already proves five seconds
// with zero progress. Retrying after that just waits another five seconds, up to
// MQTT_WRITE_MAX_RETRIES times, with the PIC serial line undrained. Bound the whole
// chunk write to one such timeout instead.
constexpr uint32_t MQTT_WRITE_STALL_BUDGET_MS = 5000;
// TASK-1164. How long the send-buffer pre-flight waits for tcp_sndbuf room before
// deferring a publish. Room only comes back when the broker ACKs, so the wait has
// to cover one ACK round trip including the broker's delayed ACK; a count of
// yield() calls returns long before that and dropped the tail of every burst.
constexpr uint32_t MQTT_SNDBUF_WAIT_MS = 200;
// After a deferral, later publishes skip the wait for this long. A broker that has
// stopped reading then costs one wait per burst instead of one per publish.
constexpr uint32_t MQTT_SNDBUF_BACKOFF_MS = 1000;
// Minimum free heap required before attempting a discovery publish.
// Streaming HA discovery (ADR-042: streaming JSON, no ArduinoJson) only needs
// ~200 bytes per chunk, so the historical 1200-byte floor is obsolete. Value
// aligned with HEAP_WARNING_THRESHOLD (3072) in canPublishMQTT(): if heap is
// already at WARNING the drip skips rather than competing with publish-gate
// throttling.
constexpr uint32_t MQTT_DISCOVERY_HEAP_MIN = 3000;  // Streaming needs ~200 bytes; aligned with WARNING tier
// Offline duration above which a reconnect is assumed to imply broker state loss (e.g. broker
// restarted without persistence). Below this threshold a reconnect is treated as a network blip
// and OT retained topics are NOT republished (the broker still holds them).
constexpr uint32_t MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS = 300000UL;  // 5 minutes

// PIC subtree prefix -- single source of truth for the otgw-pic/ MQTT subtree.
// Declared extern in MQTTstuff.h. See ADR-065 for the public-API contract.
// Consumed on the discovery side by composeBinSensorPayload/composeSensorPayload/
// climate payload in mqtt_configuratie.cpp, and on the publish side by the
// sendMQTTDataPic() helper below. TASK-390 migrated 9 direct publish call-sites
// in this file and 4 in OTGW-Core.ino to the helper. The indirect dispatcher
// path at OTGW-Core.ino:707-794 (picSettings switch-case + picSettings publish
// block, 30 literals total) still uses F("otgw-pic/settings/...") directly;
// migrating that set requires a dispatcher refactor and is tracked separately.
const char kPicSubtreePrefix[] PROGMEM = "otgw-pic/";

// MQTT autoconfig buffer design:
// feedWatchDog() is used (not doBackgroundTasks()) during autoconfig iterations
// to prevent cMsg from being overwritten by HTTP/MQTT callbacks.

// Guard shared MQTT autoconfig buffer (cMsg for sTopic) against accidental re-entry.
// feedWatchDog() (not doBackgroundTasks()) is the only yield used during autoconfig,
// so no HTTP/MQTT callback can overwrite cMsg mid-use.
// Not volatile: ESP8266 is cooperative single-threaded; no ISR enters this path.
static bool mqttAutoConfigInProgress = false;

struct MQTTAutoConfigSessionLock {
  bool locked = false;
  MQTTAutoConfigSessionLock() {
    if (!mqttAutoConfigInProgress) {
      mqttAutoConfigInProgress = true;
      locked = true;
    }
  }
  ~MQTTAutoConfigSessionLock() {
    if (locked) mqttAutoConfigInProgress = false;
  }
  // Prevent accidental copy/move which would cause double-release or leaked lock.
  MQTTAutoConfigSessionLock(const MQTTAutoConfigSessionLock&) = delete;
  MQTTAutoConfigSessionLock& operator=(const MQTTAutoConfigSessionLock&) = delete;
};

// pgm_strncmp_PP() and pgm_read_char() are in MQTTstuff.h (inline, shared with mqtt_configuratie.cpp)

// Status-burst quiesce (TASK-342) + post-burst cooldown (TASK-347).
// A Status-frame fanout publishes status_master plus 7 bits, and/or status_slave
// plus 8 bits in rapid succession (~20ms). If loopMQTTDiscovery fires a drip in
// the middle of that burst, the two allocations overlap and push the heap into
// the throttle band unnecessarily. beginStatusBurst() opens the window,
// endStatusBurst() closes it; during the window the drip skips.
//
// After endStatusBurst(), a cooldown of STATUS_BURST_COOLDOWN_MS is armed so
// lwIP pbufs from the just-finished publishes can drain before the next heap
// allocation. The cooldown is armed ONLY if the burst had at least one real
// MQTT publish (statusBurstPublishCount > 0). Empty bursts (every single bit
// was gated out by shouldPublishStatusBit) cost no TCP bandwidth, so no
// cooldown is needed — this prevents pointless drip pauses in idle state.
//
// TUNING (TASK-353): the Crashevans log shows Status-frames arriving at ~3s
// cadence. A 10s cooldown overlapped consecutive bursts and stalled the drip
// under heavy Status traffic (iDripCooldownSkipCount grew without discovery
// progressing). 2000ms is the chosen default: it fits comfortably between
// Status-frames (~3s cadence leaves ~1s of drip window per cycle) while still
// giving lwIP pbufs from the just-finished burst time to drain before the next
// heap allocation. If you see iDripCooldownSkipCount climb again without
// discovery progressing, consider lowering further; raising above ~2500ms
// re-introduces the overlap stall.
//
// Timeout safety: if endStatusBurst() is never reached (exception path),
// isStatusBurstActive() auto-clears after STATUS_BURST_TIMEOUT_MS.
static bool            statusBurstActive     = false;
static unsigned long   statusBurstStartMs    = 0;
static uint16_t        statusBurstPublishCount = 0;
static unsigned long   burstCooldownUntilMs  = 0;
static uint32_t        sDripDueAtMs          = 0;   // updated by loopMQTTDiscovery(); read by dripDueWithinMs()
static bool            dripDeviceInfoPending = false; // true after markAllMQTTConfigPending(); first drip entity carries full device block
constexpr unsigned long STATUS_BURST_TIMEOUT_MS  = 500;
constexpr unsigned long STATUS_BURST_COOLDOWN_MS = 2000;   // TASK-353: 10000->2000; stays under the ~3s Status cadence so the drip gets a window per cycle

void beginStatusBurst() {
  statusBurstActive = true;
  statusBurstStartMs = millis();
  statusBurstPublishCount = 0;
}

void endStatusBurst() {
  statusBurstActive = false;
  if (statusBurstPublishCount > 0) {
    burstCooldownUntilMs = millis() + STATUS_BURST_COOLDOWN_MS;
  }
  // else: empty burst, no cooldown armed
}

void incrementStatusBurstPublishCount() {
  if (statusBurstActive) statusBurstPublishCount++;
}

bool isStatusBurstActive() {
  if (!statusBurstActive) return false;
  // Self-heal against a missed endStatusBurst() call.
  if ((unsigned long)(millis() - statusBurstStartMs) > STATUS_BURST_TIMEOUT_MS) {
    statusBurstActive = false;
    return false;
  }
  return true;
}

// Returns true when the next drip tick will fire within windowMs milliseconds,
// or is already overdue. Callers (e.g. queryNextPICsetting) use this to avoid
// issuing MQTT publishes that would land on top of a drip allocation.
bool dripDueWithinMs(uint32_t windowMs) {
  long timeLeft = (long)(sDripDueAtMs - millis());
  return timeLeft <= (long)windowMs;
}

static bool isDripDeferred() {
  if (isStatusBurstActive()) return true;
  // Post-burst cooldown window still open?
  // Use signed diff for millis() rollover safety.
  if (burstCooldownUntilMs != 0 && (long)(millis() - burstCooldownUntilMs) < 0) {
    return true;
  }
  return false;
}

// MQTT auto-discovery verification implementation lives below the MQTTclient +
// NodeId static declarations (search for "MQTT auto-discovery verification (ADR-062").

static            PubSubClient MQTTclient(wifiClient);

int8_t            reconnectAttempts = 0;
char              lastMQTTtimestamp[15] = "";

enum states_of_MQTT { MQTT_STATE_INIT, MQTT_STATE_TRY_TO_CONNECT, MQTT_STATE_IS_CONNECTED, MQTT_STATE_WAIT_CONNECTION_ATTEMPT, MQTT_STATE_WAIT_FOR_RECONNECT, MQTT_STATE_ERROR };
enum states_of_MQTT stateMQTT = MQTT_STATE_INIT;

static char       MQTTclientId[MQTT_ID_MAX_LEN];
static char       MQTTPubNamespace[MQTT_NAMESPACE_MAX_LEN];
static char       MQTTSubNamespace[MQTT_NAMESPACE_MAX_LEN];
static char       NodeId[MQTT_ID_MAX_LEN];

// =====================================================================
// MQTT auto-discovery verification (ADR-062, TASK-349)
// State machine extracted to mqtt_discovery_verify.cpp under TASK-363.
// MQTTstuff.ino keeps only the small accessor surface that the extracted
// TU calls back into (state/settings access, MQTT client ops, logging).
// Public API: startDiscoveryVerification(), isDiscoveryVerificationActive(),
// tickDiscoveryVerification(), handleDiscoveryVerifyMessage()
//   - all declared in mqtt_discovery_verify.h.
// =====================================================================

// Pin the numeric mapping between VerifyOutcome (OTGW-firmware.h) and the
// uint8_t codes used across the extracted TU boundary. If the enum ever
// gets reordered this will fail to compile.
static_assert((uint8_t)VerifyOutcome::UNKNOWN            == 0, "VerifyOutcome UNKNOWN must be 0");
static_assert((uint8_t)VerifyOutcome::CLEAN              == 1, "VerifyOutcome CLEAN must be 1");
static_assert((uint8_t)VerifyOutcome::MISSING            == 2, "VerifyOutcome MISSING must be 2");
static_assert((uint8_t)VerifyOutcome::ABORTED_HEAP       == 3, "VerifyOutcome ABORTED_HEAP must be 3");
static_assert((uint8_t)VerifyOutcome::ABORTED_DISCONNECT == 4, "VerifyOutcome ABORTED_DISCONNECT must be 4");

// Counter increment shim for mqtt_configuratie.cpp (ADR-044: that TU does not
// include OTGW-firmware.h / the state global). Must be called from each
// stream*Discovery() helper after a successful endPublish().
void incPublishedTopicCount() {
  state.discovery.iPublishedTopicCount++;
}

// Returns number of msgids currently pending discovery publication.
uint16_t countPendingDiscoveryIds() {
  uint16_t n = 0;
  for (uint8_t g = 0; g < 8; g++) {
    uint32_t m = MQTTautoCfgPendingMap[g];
    while (m) { n += (m & 1u); m >>= 1; }
  }
  return n;
}

// ---------------------------------------------------------------------
// Discovery-verify TU accessors (TASK-363). Implemented here because
// mqtt_discovery_verify.cpp is a separate translation unit and cannot
// include OTGW-firmware.h (the header defines sketch-level globals that
// would cause ODR violations when pulled into a second TU). All access
// to state/settings/MQTTclient/NodeId/etc. from the extracted file goes
// through these narrow bridges.
// ---------------------------------------------------------------------
bool        verifyAccessorMqttConnected()            { return state.mqtt.bConnected; }
bool        verifyAccessorPicFlashing()              { return isFlashing(); }
bool        verifyAccessorNtpTimeSet()               { return isNTPtimeSet(); }
uint32_t    verifyAccessorUptimeSeconds()            { return state.uptime.iSeconds; }
uint32_t    verifyAccessorPublishedTopicCount()      { return state.discovery.iPublishedTopicCount; }
uint16_t    verifyAccessorCountPendingDiscoveryIds() { return countPendingDiscoveryIds(); }
const char* verifyAccessorHaPrefix()                 { return CSTR(settings.mqtt.sHaprefix); }
const char* verifyAccessorNodeId()                   { return NodeId; }

void        verifyAccessorSetOutcome(uint8_t outcome) {
  state.discovery.eLastOutcome = (VerifyOutcome)outcome;
}
uint8_t     verifyAccessorGetOutcome() {
  return (uint8_t)state.discovery.eLastOutcome;
}
void        verifyAccessorIncVerifyRunCount()         { state.discovery.iVerifyRunCount++; }
void        verifyAccessorIncRepublishTriggeredCount(){ state.discovery.iRepublishTriggeredCount++; }
void        verifyAccessorSetLastVerifyEpoch(uint32_t epoch)   { state.discovery.iLastVerifyEpoch = epoch; }
void        verifyAccessorSetLastMissingCount(uint16_t missing){ state.discovery.iLastMissingCount = missing; }
void        verifyAccessorSetLastOrphanCount(uint16_t orphan)  { state.discovery.iLastOrphanCount = orphan; }
// TASK-3577 (decision Q2 A): a verify that finds configs missing re-announces only the bus-seen IDs,
// so it does not undo the orphan cleanup.
void        verifyAccessorMarkSeenMQTTConfigPending()          { markSeenMQTTConfigPending(); }

bool        verifyAccessorSetMqttBufferSize(uint16_t sizeBytes) {
  return MQTTclient.setBufferSize(sizeBytes);
}
bool        verifyAccessorRestoreMqttBufferSize() {
  return MQTTclient.setBufferSize(MQTT_CLIENT_BUFFER_SIZE);
}
bool        verifyAccessorMqttSubscribe(const char *topic) {
  return MQTTclient.subscribe(topic, 0);
}
bool        verifyAccessorMqttUnsubscribe(const char *topic) {
  return MQTTclient.unsubscribe(topic);
}

// Logging bridge: accept a pre-formatted RAM string and dispatch through
// the usual DebugTln helper so the telnet BOL prefix is preserved.
// The verify TU pre-formats with snprintf_P because it cannot include
// Debug.h (ODR violation on function bodies defined there).
void verifyAccessorLogLine(const char* ramMessage) {
  if (ramMessage != nullptr) DebugTln(ramMessage);
}

static bool writeMqttChunk(const char *data, size_t len)
{
  const size_t CHUNK_SIZE = 128;
  size_t pos = 0;
  const uint32_t started = millis();
  while (pos < len) {
    size_t chunkLen = (len - pos) > CHUNK_SIZE ? CHUNK_SIZE : (len - pos);
    size_t written = 0;
    uint8_t attempts = 0;
    while (written < chunkLen && attempts < MQTT_WRITE_MAX_RETRIES
           && (uint32_t)(millis() - started) < MQTT_WRITE_STALL_BUDGET_MS) {
      size_t w = MQTTclient.write(reinterpret_cast<const uint8_t*>(data + pos + written), chunkLen - written);
      written += w;
      if (written < chunkLen) { feedWatchDog(); yield(); attempts++; }
    }
    if (written != chunkLen) {
      PrintMQTTError();
      return false;
    }
    pos += chunkLen;
    feedWatchDog();
  }
  return true;
}

static bool writeMqttProgmemChunk(PGM_P data, size_t len)
{
  char stage[MQTT_PROGMEM_STAGE_LEN + 1];
  size_t pos = 0;
  const uint32_t started = millis();
  while (pos < len) {
    size_t chunkLen = (len - pos) > MQTT_PROGMEM_STAGE_LEN ? MQTT_PROGMEM_STAGE_LEN : (len - pos);
    for (size_t i = 0; i < chunkLen; i++) {
      stage[i] = static_cast<char>(pgm_read_byte(data + pos + i));
    }
    size_t written = 0;
    uint8_t attempts = 0;
    while (written < chunkLen && attempts < MQTT_WRITE_MAX_RETRIES
           && (uint32_t)(millis() - started) < MQTT_WRITE_STALL_BUDGET_MS) {
      size_t w = MQTTclient.write(reinterpret_cast<const uint8_t*>(stage + written), chunkLen - written);
      written += w;
      if (written < chunkLen) { feedWatchDog(); yield(); attempts++; }
    }
    if (written != chunkLen) {
      PrintMQTTError();
      return false;
    }
    pos += chunkLen;
    feedWatchDog();
  }
  return true;
}

// TASK-1154. Bytes a PUBLISH puts on the wire before its payload: the fixed
// header byte, the Remaining Length varint, the two-byte topic length and the
// topic itself. This is the part beginPublish() emits in a single write() and
// the only part with no recovery path, because PubSubClient does not report how
// many bytes went out and endPublish() is a no-op.
static size_t mqttFrameHeaderSize(size_t topicLen, size_t payloadLen)
{
  const size_t remaining = 2 + topicLen + payloadLen;   // what the varint encodes
  size_t varint = 1;
  if      (remaining >= 2097152UL) varint = 4;
  else if (remaining >=   16384UL) varint = 3;
  else if (remaining >=     128UL) varint = 2;
  return 1 + varint + 2 + topicLen;
}

// Send-buffer pre-flight (TASK-1154, TASK-1155). A short write inside beginPublish()
// leaves half a PUBLISH header on the wire, and MQTT has no way to abort a packet
// once its Remaining Length is out, so the only remedy left is to drop the link.
// Refusing to START a frame that does not fit avoids that dead end.
//
// Only the header and topic are checked, not the payload: TCP_SND_BUF is just
// 2*TCP_MSS, and a large discovery config legitimately completes across several ACK
// rounds inside one blocking write(). The header is the half PubSubClient gives no
// way to resume, and it is small enough that this check almost always passes.
//
// A full buffer is normal during a burst: room comes back when the broker ACKs,
// which takes one round trip plus the broker's delayed ACK. The publish therefore
// waits up to MQTT_SNDBUF_WAIT_MS of wall-clock time before it is deferred
// (TASK-1164; a count of yield() calls returned before any ACK could arrive, and
// the tail of each 5-minute burst was dropped). This lowers how often the
// disconnect fires but cannot remove it: the reading is a snapshot and nothing
// reserves that space until beginPublish() actually writes.
//
// A deferral starts a back-off in which the wait is skipped, so a broker that has
// stopped reading stalls the loop once per burst, not once per publish.
//
// Shared by every publish path, including the discovery composers in
// mqtt_configuratie.cpp, which is why it is not file-static.
bool mqttFrameFitsSndbuf(const char *topic, size_t payloadLen)
{
  static uint32_t lastDeferMs = 0;
  static bool     deferredOnce = false;

  const size_t frameLen = mqttFrameHeaderSize(strlen(topic), payloadLen);
  size_t avail = wifiClient.availableForWrite();
  const bool inBackoff = deferredOnce && (millis() - lastDeferMs) < MQTT_SNDBUF_BACKOFF_MS;
  if (avail < frameLen && !inBackoff) {
    const uint32_t start = millis();
    while (avail < frameLen && (millis() - start) < MQTT_SNDBUF_WAIT_MS) {
      feedWatchDog();
      delay(1);   // not yield(): the loop has to sleep for lwIP to process the ACK
      avail = wifiClient.availableForWrite();
    }
  }
  if (avail < frameLen) {
    lastDeferMs = millis();
    deferredOnce = true;
    state.heapdiag.iMqttSndbufSkips++;
    MQTTDebugTf(PSTR("MQTT: deferring [%s], sndbuf %u < frame %u\r\n"),
                topic, (unsigned)avail, (unsigned)frameLen);
    return false;
  }
  return true;
}

// Counter half of mqttDropLinkOnDesync(), which lives in mqtt_configuratie.cpp.
// It cannot live here: the Arduino preprocessor hoists a prototype for every .ino
// function to the top of the concatenated sketch, ahead of <PubSubClient.h>, so a
// .ino signature naming PubSubClient does not compile. This half names no class.
void mqttCountDesyncDrop()
{
  state.heapdiag.iMqttDesyncDrops++;
}

static bool beginMqttPublish(const char *topic, size_t len, bool retain)
{
  // Defense-in-depth maxBlock pre-flight: covers any publish path that reaches
  // here without going through canPublishMQTT(). PubSubClient/lwIP need a
  // contiguous buffer; refuse (graceful skip, NOT an error) when the largest
  // block is below the floor rather than let the alloc fail and fault.
  if (ESP.getMaxFreeBlockSize() < MQTT_PUBLISH_MIN_MAXBLOCK) {
    state.heapdiag.iMqttMaxBlockSkips++;
    return false;
  }
  if (!mqttFrameFitsSndbuf(topic, len)) return false;

  if (!MQTTclient.beginPublish(topic, len, retain)) {
    // beginPublish() writes the fixed header and the topic to the socket in one
    // _client->write() and only reports whether the full count went out. On
    // ESP8266 that write returns a partial count once the lwIP send buffer stays
    // full for the 5 s no-progress timeout (ClientContext.h _write_from_source returns
    // _written after _is_timeout()), so a failure here can leave half a PUBLISH
    // header on the wire with the connection still up. The broker then reads the
    // next packet -- a PINGREQ or the next publish -- as the payload that header
    // promised, and drops the client with "malformed packet" (GH #682).
    //
    // false covers both a partial write and one that never started, and the two
    // are indistinguishable from here, so drop the link either way: a needless
    // reconnect costs one gap, a desynchronised stream costs every packet after
    // it. TASK-769 applied the same remedy to the payload half of this publish.
    PrintMQTTError();
    mqttDropLinkOnDesync(MQTTclient);
    return false;
  }
  return true;
}

// ---------------------------------------------------------------------------
// Forwarding functions for MqttJsonWriter (MQTTstuff.h).
// Bridge to the file-static writeMqttChunk helpers and MQTTclient.
// ---------------------------------------------------------------------------
bool writeMqttChunkExt(const char *data, size_t len) {
  return writeMqttChunk(data, len);
}

bool writeMqttProgmemChunkExt(PGM_P data, size_t len) {
  return writeMqttProgmemChunk(data, len);
}

bool writeMqttByteExt(uint8_t b) {
  return MQTTclient.write(b) == 1;
}

// ---------------------------------------------------------------------------
// The streaming JSON helpers, compose functions, topic builders, and the
// public streamXxxDiscovery() API live in mqtt_configuratie.cpp to avoid
// Arduino's auto-prototype generator mangling custom-type parameters.
// ---------------------------------------------------------------------------

static void buildNamespace(char *dest, size_t destSize, const char *base, const char *segment, const char *node) {
  if (!dest) return;
  dest[0] = '\0';
  if (!base || !segment || !node) return;
  strlcpy(dest, base, destSize);
  size_t len = strlen(dest);
  if (len > 0 && dest[len - 1] == '/') dest[len - 1] = '\0';
  strlcat(dest, "/", destSize);
  strlcat(dest, segment, destSize);
  strlcat(dest, "/", destSize);
  strlcat(dest, node, destSize);
}

static size_t copyMQTTPayloadToBuffer(const byte *payload, unsigned int length, char *dest, size_t destSize) {
  if (!dest || destSize == 0) return 0;
  dest[0] = '\0';
  if (!payload || length == 0) return 0;

  const size_t copyLen = (length < (destSize - 1)) ? length : (destSize - 1);
  memcpy(dest, payload, copyLen);
  dest[copyLen] = '\0';
  return copyLen;
}

static bool readMQTTTopicToken(const char *&cursor, char *token, size_t tokenSize) {
  if (!cursor || !token || tokenSize == 0) return false;

  while (*cursor == '/') {
    cursor++;
  }
  if (*cursor == '\0') {
    token[0] = '\0';
    return false;
  }

  size_t len = 0;
  while (*cursor != '\0' && *cursor != '/') {
    if (len < (tokenSize - 1)) {
      token[len++] = *cursor;
    }
    cursor++;
  }
  token[len] = '\0';
  return (len > 0);
}

//set command list
// Move strings to PROGMEM to save RAM
const char s_raw[] PROGMEM = "raw";
const char s_temp[] PROGMEM = "temp";
const char s_on[] PROGMEM = "on";
const char s_level[] PROGMEM = "level";
const char s_function[] PROGMEM = "function";
const char s_reset[] PROGMEM = "reset";
const char s_empty[] PROGMEM = "";

const char s_cmd_command[] PROGMEM = "command";
const char s_cmd_setpoint[] PROGMEM = "setpoint";
const char s_cmd_constant[] PROGMEM = "constant";
const char s_cmd_outside[] PROGMEM = "outside";
const char s_cmd_hotwater[] PROGMEM = "hotwater";
const char s_cmd_gatewaymode[] PROGMEM = "gatewaymode";
const char s_cmd_setback[] PROGMEM = "setback";
const char s_cmd_maxchsetpt[] PROGMEM = "maxchsetpt";
const char s_cmd_maxdhwsetpt[] PROGMEM = "maxdhwsetpt";
const char s_cmd_maxmodulation[] PROGMEM = "maxmodulation";
const char s_cmd_ctrlsetpt[] PROGMEM = "ctrlsetpt";
const char s_cmd_ctrlsetpt2[] PROGMEM = "ctrlsetpt2";
const char s_cmd_chenable[] PROGMEM = "chenable";
const char s_cmd_chenable2[] PROGMEM = "chenable2";
const char s_cmd_ventsetpt[] PROGMEM = "ventsetpt";
const char s_cmd_temperaturesensor[] PROGMEM = "temperaturesensor";
const char s_cmd_addalternative[] PROGMEM = "addalternative";
const char s_cmd_delalternative[] PROGMEM = "delalternative";
const char s_cmd_unknownid[] PROGMEM = "unknownid";
const char s_cmd_knownid[] PROGMEM = "knownid";
const char s_cmd_priomsg[] PROGMEM = "priomsg";
const char s_cmd_setresponse[] PROGMEM = "setresponse";
const char s_cmd_clearrespons[] PROGMEM = "clearrespons";
const char s_cmd_resetcounter[] PROGMEM = "resetcounter";
const char s_cmd_ignoretransitations[] PROGMEM = "ignoretransitations";
const char s_cmd_overridehb[] PROGMEM = "overridehb";
const char s_cmd_forcethermostat[] PROGMEM = "forcethermostat";
const char s_cmd_voltageref[] PROGMEM = "voltageref";
const char s_cmd_debugptr[] PROGMEM = "debugptr";
const char s_cmd_gpioa[] PROGMEM = "gpioa";
const char s_cmd_gpiob[] PROGMEM = "gpiob";
const char s_cmd_leda[] PROGMEM = "leda";
const char s_cmd_ledb[] PROGMEM = "ledb";
const char s_cmd_ledc[] PROGMEM = "ledc";
const char s_cmd_ledd[] PROGMEM = "ledd";
const char s_cmd_lede[] PROGMEM = "lede";
const char s_cmd_ledf[] PROGMEM = "ledf";
const char s_cmd_setclock[] PROGMEM = "setclock";
const char s_cmd_resetgateway[] PROGMEM = "resetgateway";

// ADR-069: subtopic names "thermostat" and "boiler" are inlined into
// snprintf_P calls in publishToSourceTopic(). The earlier table-based
// dispatch (mqttSourceKeys[] / resolveSourceIndex / copySourceTableEntry)
// was removed when worldview routing replaced the 1-of-N source mapping.

const char s_otgw_TT[] PROGMEM = "TT";
const char s_otgw_TC[] PROGMEM = "TC";
const char s_otgw_OT[] PROGMEM = "OT";
const char s_otgw_HW[] PROGMEM = "HW";
const char s_otgw_GW[] PROGMEM = "GW";
const char s_otgw_SB[] PROGMEM = "SB";
const char s_otgw_SH[] PROGMEM = "SH";
const char s_otgw_SW[] PROGMEM = "SW";
const char s_otgw_MM[] PROGMEM = "MM";
const char s_otgw_CS[] PROGMEM = "CS";
const char s_otgw_C2[] PROGMEM = "C2";
const char s_otgw_CH[] PROGMEM = "CH";
const char s_otgw_H2[] PROGMEM = "H2";
const char s_otgw_VS[] PROGMEM = "VS";
const char s_otgw_TS[] PROGMEM = "TS";
const char s_otgw_AA[] PROGMEM = "AA";
const char s_otgw_DA[] PROGMEM = "DA";
const char s_otgw_UI[] PROGMEM = "UI";
const char s_otgw_KI[] PROGMEM = "KI";
const char s_otgw_PM[] PROGMEM = "PM";
const char s_otgw_SR[] PROGMEM = "SR";
const char s_otgw_CR[] PROGMEM = "CR";
const char s_otgw_RS[] PROGMEM = "RS";
const char s_otgw_IT[] PROGMEM = "IT";
const char s_otgw_OH[] PROGMEM = "OH";
const char s_otgw_FT[] PROGMEM = "FT";
const char s_otgw_VR[] PROGMEM = "VR";
const char s_otgw_DP[] PROGMEM = "DP";
const char s_otgw_GA[] PROGMEM = "GA";
const char s_otgw_GB[] PROGMEM = "GB";
const char s_otgw_LA[] PROGMEM = "LA";
const char s_otgw_LB[] PROGMEM = "LB";
const char s_otgw_LC[] PROGMEM = "LC";
const char s_otgw_LD[] PROGMEM = "LD";
const char s_otgw_LE[] PROGMEM = "LE";
const char s_otgw_LF[] PROGMEM = "LF";
const char s_otgw_SC[] PROGMEM = "SC";

struct MQTT_set_cmd_t
{
    PGM_P setcmd;
    PGM_P otgwcmd;
    PGM_P ottype;
};


const MQTT_set_cmd_t setcmds[] PROGMEM = {
  {   s_cmd_command, s_empty, s_raw },
  {   s_cmd_setpoint, s_otgw_TT, s_temp },
  {   s_cmd_constant, s_otgw_TC, s_temp },
  {   s_cmd_outside, s_otgw_OT, s_temp },
  {   s_cmd_hotwater, s_otgw_HW, s_on },  // HW=0 (off), HW=1 (on), HW=P (DHW push), HW=<other> (auto)
  {   s_cmd_gatewaymode, s_otgw_GW, s_on },
  {   s_cmd_setback, s_otgw_SB, s_temp },
  {   s_cmd_maxchsetpt, s_otgw_SH, s_temp },
  {   s_cmd_maxdhwsetpt, s_otgw_SW, s_temp },
  {   s_cmd_maxmodulation, s_otgw_MM, s_level },        
  {   s_cmd_ctrlsetpt, s_otgw_CS, s_temp },        
  {   s_cmd_ctrlsetpt2, s_otgw_C2, s_temp },        
  {   s_cmd_chenable, s_otgw_CH, s_on },        
  {   s_cmd_chenable2, s_otgw_H2, s_on },        
  {   s_cmd_ventsetpt, s_otgw_VS, s_level },
  {   s_cmd_temperaturesensor, s_otgw_TS, s_function },
  {   s_cmd_addalternative, s_otgw_AA, s_function },
  {   s_cmd_delalternative, s_otgw_DA, s_function },
  {   s_cmd_unknownid, s_otgw_UI, s_function },
  {   s_cmd_knownid, s_otgw_KI, s_function },
  {   s_cmd_priomsg, s_otgw_PM, s_function },
  {   s_cmd_setresponse, s_otgw_SR, s_function },
  {   s_cmd_clearrespons, s_otgw_CR, s_function },
  {   s_cmd_resetcounter, s_otgw_RS, s_function },
  {   s_cmd_ignoretransitations, s_otgw_IT, s_function },
  {   s_cmd_overridehb, s_otgw_OH, s_function },
  {   s_cmd_forcethermostat, s_otgw_FT, s_function },
  {   s_cmd_voltageref, s_otgw_VR, s_function },
  {   s_cmd_debugptr, s_otgw_DP, s_function },
  // GPIO / LED / clock / reset — parity with HA Core opentherm_gw named services
  {   s_cmd_gpioa, s_otgw_GA, s_function },        // GA=0..7 (GPIO A function)
  {   s_cmd_gpiob, s_otgw_GB, s_function },        // GB=0..7 (GPIO B function)
  {   s_cmd_leda, s_otgw_LA, s_function },         // LA=B/C/E/F/H/M/O/P/R/T/W/X
  {   s_cmd_ledb, s_otgw_LB, s_function },
  {   s_cmd_ledc, s_otgw_LC, s_function },
  {   s_cmd_ledd, s_otgw_LD, s_function },
  {   s_cmd_lede, s_otgw_LE, s_function },
  {   s_cmd_ledf, s_otgw_LF, s_function },
  {   s_cmd_setclock, s_otgw_SC, s_function },     // SC=day/HH:MM (e.g. "3/14:30")
  {   s_cmd_resetgateway, s_empty, s_reset },      // hardware PIC reset, payload ignored
} ;

const int nrcmds = sizeof(setcmds) / sizeof(setcmds[0]);

static int findMQTTSetCommandIndex(const char *topicToken)
{
  if (!topicToken) return -1;

  for (int i = 0; i < nrcmds; i++) {
    PGM_P pSetCmd = (PGM_P)pgm_read_ptr(&setcmds[i].setcmd);
    if (strcasecmp_P(topicToken, pSetCmd) == 0) {
      return i;
    }

    PGM_P pOtgwCmd = (PGM_P)pgm_read_ptr(&setcmds[i].otgwcmd);
    if (strlen_P(pOtgwCmd) > 0 && strcasecmp_P(topicToken, pOtgwCmd) == 0) {
      return i;
    }
  }

  return -1;
}

//===========================================================================================
// Clean MQTT disconnect for reboot path. MQTTclient is file-static so we expose
// a wrapper; called from prepareForReboot() in helperStuff.ino before ESP.restart().
// Arduino Core 3.1.0 removed implicit WiFiClient::stopAll() from the Update path,
// so without this the TCP socket lingers in lwIP and the next boot comes up in a
// weird half-state (WiFi associated but services non-responsive).
void doMqttDisconnect() {
  if (MQTTclient.connected()) MQTTclient.disconnect();
}

//===========================================================================================
void startMQTT()
{
  if (!settings.mqtt.bEnable) return;

  // Eliminate the TCP_SND_BUF temporary copy in WiFiClient (~1072 bytes saved).
  // With sync mode, writes flush directly to lwIP without intermediate buffering.
  wifiClient.setSync(true);
  wifiClient.setNoDelay(true);

  // Outbound publishes stream via beginPublish/write/endPublish.
  // Keep only enough client buffer for inbound subscribed topics and payloads.
  MQTTclient.setBufferSize(MQTT_CLIENT_BUFFER_SIZE);
  
  stateMQTT = MQTT_STATE_INIT;
  // Rebuild namespaces (also needed when top-topic changes).
  strlcpy(NodeId, CSTR(settings.mqtt.sUniqueid), sizeof(NodeId));
  buildNamespace(MQTTPubNamespace, sizeof(MQTTPubNamespace), CSTR(settings.mqtt.sTopTopic), "value", NodeId);
  buildNamespace(MQTTSubNamespace, sizeof(MQTTSubNamespace), CSTR(settings.mqtt.sTopTopic), "set", NodeId);
  // Fresh start: clear done/pending bitmaps, then queue only non-OT configs.
  // OT ID configs publish JIT as each MsgID is received on the bus (ADR-073).
  clearMQTTConfigDone();
  clearMQTTConfigPending();
  publishNonOTDiscoveryConfigs();
  handleMQTT(); //initialize the MQTT statemachine
}

bool bHAcycle = false;

// handles MQTT subscribe incoming stuff
void handleMQTTcallback(char* topic, byte* payload, unsigned int length) {

  if (state.debug.bMQTT) {
    DebugT(F("Message arrived on topic [")); Debug(topic); Debug(F("] = ["));
    for (unsigned int i = 0; i < length; i++) {
      Debug((char)payload[i]);
    }
    Debug(F("] (")); Debug(length); Debug(F(")")); Debugln(); DebugFlush();
  }

  // Verify-window retained-config filter (ADR-062, TASK-349, TASK-357).
  // TASK-363: extracted to mqtt_discovery_verify.cpp. If the verify window is
  // active and the topic matches our <haprefix>/ prefix, the extracted filter
  // consumes the message and returns true; we must not fall through to the
  // OT command dispatcher in that case.
  if (handleDiscoveryVerifyMessage(topic, length)) return;

  //detect home assistant going down...
  char msgPayload[128];
  copyMQTTPayloadToBuffer(payload, length, msgPayload, sizeof(msgPayload));

  // Check if payload was truncated — refuse to forward truncated commands to PIC
  if (length >= sizeof(msgPayload)) {
    DebugTf(PSTR("WARNING: MQTT payload truncated (%u > %u), skipping command\r\n"),
            length, (unsigned int)(sizeof(msgPayload) - 1));
    return;
  }

  if (strcasecmp_P(topic, PSTR("homeassistant/status")) == 0) {
    //incoming message on status, detect going down
    // ADR-088: bHAcycle is armed ONLY by an observed "offline". HA's birth message may be
    // retained, in which case the broker replays "online" on every MQTT reconnect; requiring
    // a real transition keeps those replays from triggering a republish.
    if (strcasecmp_P(msgPayload, PSTR("offline")) == 0){
      //home assistant went down
      DebugTln(F("Home Assistant went offline!"));
      bHAcycle = true; //set flag, so it triggers when it goes back online
    } else if ((strcasecmp_P(msgPayload, PSTR("online")) == 0) && bHAcycle){
      DebugTln(F("Home Assistant went online!"));
      bHAcycle = false; //clear flag, so it does not trigger again
      // Discovery configs are retained, so HA rebuilds entities from the broker on its own.
      // State is not retained and most values publish only on change, so a freshly restarted
      // HA would sit on "unknown" until each value happened to change. Reset the publish
      // gates so every tracked value re-publishes as first-seen (ADR-088, supersedes ADR-073).
      // Paced by OT bus arrival, not a synchronous flood. Discovery is deliberately untouched.
      requestMQTTRepublishAll();
      // TASK-3476 (GH #712): values that do not come back on the bus (ID 6) are sent from the cache.
      scheduleRBPFlagsRepublish(5000);
    } else {
      DebugTf(PSTR("Home Assistant Status=[%s] and HA cycle status [%s]\r\n"), msgPayload, CBOOLEAN(bHAcycle)); 
    }
  }


  // parse the incoming topic and execute commands
  char otgwcmd[51]={0};
  static char topicToken[MQTT_ID_MAX_LEN];
  topicToken[0] = '\0';
  const char *topicCursor = topic;

  //first check toptopic part, it can include the seperator, e.g. "myHome/OTGW" or "OTGW""
  const size_t topTopicLen = strlen(CSTR(settings.mqtt.sTopTopic));
  if (strncmp(topicCursor, CSTR(settings.mqtt.sTopTopic), topTopicLen) != 0) {
    MQTTDebugln(F("MQTT: wrong top topic"));
    return;
  } else {
    //remove the top topic part
    MQTTDebugTf(PSTR("Parsing topic: %s/"), CSTR(settings.mqtt.sTopTopic));
    topicCursor += topTopicLen;
    while (*topicCursor == '/') {
      topicCursor++;
    }
  }
  // naming convention /set/<node id>/<command>
  if (!readMQTTTopicToken(topicCursor, topicToken, sizeof(topicToken))) {
    MQTTDebugln(F("MQTT: missing 'set' token"));
    return;
  }
  MQTTDebugf(PSTR("%s/"), topicToken);
  if (strcasecmp_P(topicToken, PSTR("set")) == 0) {
    if (!readMQTTTopicToken(topicCursor, topicToken, sizeof(topicToken))) {
      MQTTDebugln(F("MQTT: missing node-id token"));
      return;
    }
    MQTTDebugf(PSTR("%s/"), topicToken);
    if (strcasecmp(topicToken, NodeId) == 0) {
      if (!readMQTTTopicToken(topicCursor, topicToken, sizeof(topicToken))) {
        MQTTDebugln(F("MQTT: missing command token"));
        return;
      }
      MQTTDebugf(PSTR("%s"), topicToken);
      if (topicToken[0] != '\0') {
        if (!isPICEnabled()) {
          DebugTf(PSTR("MQTT command [%s] dropped: no PIC detected\r\n"), topicToken);
          return;
        }
        const int cmdIndex = findMQTTSetCommandIndex(topicToken);
        if (cmdIndex >= 0) {
          PGM_P pOtgwCmd = (PGM_P)pgm_read_ptr(&setcmds[cmdIndex].otgwcmd);
          PGM_P pOtType = (PGM_P)pgm_read_ptr(&setcmds[cmdIndex].ottype);

          if (pOtType == s_raw){
            //raw command
            snprintf_P(otgwcmd, sizeof(otgwcmd), PSTR("%s"), msgPayload);
            MQTTDebugf(PSTR(" found command, sending payload [%s]\r\n"), otgwcmd);
            addOTWGcmdtoqueue(otgwcmd, strlen(otgwcmd), true);
          } else if (pOtType == s_reset) {
            // TASK-661: payload validation + rate-limit. Hardware PIC reset is
            // disruptive (interrupts any in-flight OT command); previously the
            // payload was ignored entirely. Match HA-discovery payload_press="1".
            // Rate-limit to once per RESETGATEWAY_COOLDOWN_MS to absorb storms
            // from misconfigured automations.
            if (strcmp_P(msgPayload, PSTR("1")) != 0) {
              MQTTDebugf(PSTR(" command: resetgateway - ignored, payload [%s] != \"1\"\r\n"), msgPayload);
            } else {
              static uint32_t lastResetMs = 0;
              const uint32_t RESETGATEWAY_COOLDOWN_MS = 5000;
              uint32_t now = millis();
              if (lastResetMs != 0 && (uint32_t)(now - lastResetMs) < RESETGATEWAY_COOLDOWN_MS) {
                MQTTDebugTf(PSTR(" command: resetgateway - rate-limited (%lu ms cooldown remaining)\r\n"),
                            (unsigned long)(RESETGATEWAY_COOLDOWN_MS - (now - lastResetMs)));
              } else {
                lastResetMs = now;
                MQTTDebugTln(F(" found command: resetgateway - resetting PIC"));
                resetOTGW();
              }
            }
          } else {
            //all other commands are <otgwcmd>=<payload message>
            // Copy command string from Flash to temp buffer for snprintf
            char cmdBuf[10];
            strncpy_P(cmdBuf, pOtgwCmd, sizeof(cmdBuf));
            cmdBuf[sizeof(cmdBuf)-1] = 0; // Ensure null termination

            snprintf_P(otgwcmd, sizeof(otgwcmd), PSTR("%s=%s"), cmdBuf, msgPayload);
            MQTTDebugf(PSTR(" found command, sending payload [%s]\r\n"), otgwcmd);
            addOTWGcmdtoqueue(otgwcmd, strlen(otgwcmd), true);
          }
        } else {
          //no match found
          MQTTDebugln();
          DebugTf(PSTR("MQTT command [%s] dropped: no matching OTGW command (check topic spelling)\r\n"), topicToken);
        }
      }
    }
  }
}

void sendMQTT(const char* topic, const char *json);

void handleMQTT() 
{  
  if (!settings.mqtt.bEnable) return;
  DECLARE_TIMER_SEC(timerMQTTwaitforconnect, 42, CATCH_UP_MISSED_TICKS);   // wait before trying to connect again
  DECLARE_TIMER_SEC(timerMQTTwaitforretry, 3, CATCH_UP_MISSED_TICKS);     // wait for retry

  //State debug timers
  DECLARE_TIMER_SEC(timerMQTTdebugwaitforreconnect, 13);
  DECLARE_TIMER_SEC(timerMQTTdebugerrorstate, 13);
  DECLARE_TIMER_SEC(timerMQTTdebugwaitconnectionattempt, 1);
  DECLARE_TIMER_SEC(timerMQTTdebugisconnected, 60);
  
  if (MQTTclient.connected()) MQTTclient.loop();  //always do a MQTTclient.loop() first

  // Poll the discovery-verify window closer (ADR-062). Handles timeout,
  // MQTT-disconnect fast-close, and heap-abort.
  tickDiscoveryVerification();

  switch(stateMQTT) 
  {
    case MQTT_STATE_INIT:  
      MQTTDebugTln(F("MQTT State: MQTT Initializing")); 
    {
      // PubSubClient keeps a pointer to MQTTbrokerIPchar (setServer), so the
      // text is only rewritten when the broker address itself changes.
      // Static, not on the stack: a DNS answer that arrives after the timeout
      // while another lookup is pending is written into this address.
      static IPAddress lookedUp;
      // Core default timeout (10 s, the loop is blocked meanwhile). Shorter would
      // turn a slow but working DNS into a permanent failure, and lwIP keeps
      // retrying for about 15 s per server, so a late answer could wake a later
      // lookup with the wrong address.
      WiFi.hostByName(CSTR(settings.mqtt.sBroker), lookedUp);
      const MqttBrokerLookup lookup = decideMqttBrokerLookup(isValidIP(lookedUp), isValidIP(MQTTbrokerIP),
                                                             MQTTbrokerResolvedFor, CSTR(settings.mqtt.sBroker));
      if (lookup.bUseResult) {
        MQTTbrokerIP = lookedUp;
        strlcpy(MQTTbrokerResolvedFor, CSTR(settings.mqtt.sBroker), sizeof(MQTTbrokerResolvedFor));
        snprintf_P(MQTTbrokerIPchar, sizeof(MQTTbrokerIPchar), PSTR("%d.%d.%d.%d"), MQTTbrokerIP[0], MQTTbrokerIP[1], MQTTbrokerIP[2], MQTTbrokerIP[3]);
      } else if (lookup.bUsable) {
        MQTTDebugTf(PSTR("MQTT: lookup of [%s] failed, using the last known address %s\r\n"), CSTR(settings.mqtt.sBroker), MQTTbrokerIPchar);
      }
      if (lookup.bUsable)  
      {
        MQTTDebugTf(PSTR("[%s] => setServer(%s, %d)\r\n"), CSTR(settings.mqtt.sBroker), MQTTbrokerIPchar, settings.mqtt.iBrokerPort);
        MQTTclient.disconnect();
        MQTTclient.setServer(MQTTbrokerIPchar, settings.mqtt.iBrokerPort);
        MQTTclient.setCallback(handleMQTTcallback);
        // 15 s socketTimeout caps the PubSubClient connect() stall during broker
        // outage (worst case ~15 s, retry-gated to 42 s by timerMQTTwaitforconnect).
        // Tighter values regress reconnect stability on busy WiFi / slow brokers
        // — accepted as a known sync-blocker (ADR-080 / TASK-674 Item 6).
        MQTTclient.setSocketTimeout(15);
        // 60 s keepalive reduces MQTT reconnect churn vs PubSubClient's 15 s default.
        MQTTclient.setKeepAlive(60);
        uint8_t mac[6]{0};
        WiFi.macAddress(mac);
        snprintf_P(MQTTclientId, sizeof(MQTTclientId), PSTR("%s%02X%02X%02X%02X%02X%02X"), _HOSTNAME, mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
        //skip try to connect
        reconnectAttempts =0;
        stateMQTT = MQTT_STATE_TRY_TO_CONNECT;
      }
      else
      { // invalid IP, then goto error state
        MQTTDebugTf(PSTR("ERROR: [%s] => is not a valid URL\r\n"), CSTR(settings.mqtt.sBroker));
        // No usable address for this name. startMQTT() leaves an open session
        // alone, and MQTTbrokerIP still holds the previous broker's address,
        // so without this a renamed broker kept receiving publishes over the
        // old session (TASK-1250).
        doMqttDisconnect();
        stateMQTT = MQTT_STATE_ERROR;
        //DebugTln(F("Next State: MQTT_STATE_ERROR"));
      }    
    }
      RESTART_TIMER(timerMQTTwaitforconnect); 
    break;

    case MQTT_STATE_TRY_TO_CONNECT:
      MQTTDebugTln(F("MQTT State: MQTT try to connect"));
      MQTTDebugTf(PSTR("MQTT server is [%s], IP[%s]\r\n"), settings.mqtt.sBroker, MQTTbrokerIPchar);
      DebugTf(PSTR("[HEAP] pre-connect: free=%u max_block=%u\r\n"), ESP.getFreeHeap(), ESP.getMaxFreeBlockSize());

      MQTTDebugT(F("Attempting MQTT connection .. "));
      reconnectAttempts++;

      //If no username, then anonymous connection to broker, otherwise assume username/password.
      if (strlen(settings.mqtt.sUser) == 0)
      {
        MQTTDebug(F("without a Username/Password "));
        if(!MQTTclient.connect(MQTTclientId, MQTTPubNamespace, 0, true, "offline")) PrintMQTTError();
      }
      else
      {
        MQTTDebugf(PSTR("Username [%s] "), CSTR(settings.mqtt.sUser));
        if(!MQTTclient.connect(MQTTclientId, CSTR(settings.mqtt.sUser), CSTR(settings.mqtt.sPasswd), MQTTPubNamespace, 0, true, "offline")) PrintMQTTError();
      }
      DebugTf(PSTR("[HEAP] post-connect: free=%u max_block=%u\r\n"), ESP.getFreeHeap(), ESP.getMaxFreeBlockSize());

      //If connection was made succesful, move on to next state...
      if (MQTTclient.connected())
      {
        reconnectAttempts = 0;
        // Reset the retry back-off to its 3 s base so the next outage starts fresh.
        CHANGE_INTERVAL_SEC(timerMQTTwaitforretry, 3, CATCH_UP_MISSED_TICKS);
        MQTTDebugln(F(" .. connected\r"));
        Debugln(F("MQTT connected"));
        stateMQTT = MQTT_STATE_IS_CONNECTED;
        MQTTDebugTln(F("Next State: MQTT_STATE_IS_CONNECTED"));
        // birth message, sendMQTT retains  by default
        sendMQTT(MQTTPubNamespace, "online");
        DebugTf(PSTR("[HEAP] post-birth: free=%u max_block=%u\r\n"), ESP.getFreeHeap(), ESP.getMaxFreeBlockSize());

        // Republish all OT retained topics only if offline long enough that the broker
        // may have lost its retained state (e.g. broker restart without persistence).
        // Short outages are network blips — the broker still holds all retained topics.
        // iLastConnectedMs == 0 means never connected (first enable, first boot): treat
        // as offlineMs = 0 so republish is skipped. mqttlastsent[] starts as
        // TRACKED_TIME_UNSEEN, so the first-seen logic naturally publishes every value
        // the first time it appears on the OT bus — no explicit republish needed.
        {
          uint32_t offlineMs = (state.mqtt.iLastConnectedMs > 0)
                               ? (millis() - state.mqtt.iLastConnectedMs)
                               : 0;
          if (offlineMs > MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS) {
            DebugTf(PSTR("[MQTT] offline %lums > threshold — broker may have restarted; republishing values + resetting discovery\r\n"), (unsigned long)offlineMs);
            requestMQTTRepublishAll();
            // Broker restart assumed: retained discovery configs may be gone (ADR-073).
            // Clear done-bitmap so JIT re-publishes OT configs as messages arrive.
            clearMQTTConfigDone();
            clearMQTTConfigPending();
            publishNonOTDiscoveryConfigs();
            // TASK-1093: the water meter announces itself JIT and latches that it
            // did. Its retained config went with the rest, so re-arm the latch or
            // the entity never comes back without a reboot.
            forgetDHWWaterMeterAnnounce();
          } else {
            DebugTf(PSTR("[MQTT] offline %lums <= threshold, broker retains topics — skipping republish\r\n"), (unsigned long)offlineMs);
          }
        }
        DebugTf(PSTR("[HEAP] post-republish: free=%u max_block=%u\r\n"), ESP.getFreeHeap(), ESP.getMaxFreeBlockSize());

        //Subscribe to topics
        char topic[MQTT_TOPIC_MAX_LEN];
        strlcpy(topic, MQTTSubNamespace, sizeof(topic));
        strlcat(topic, "/#", sizeof(topic));
        MQTTDebugTf(PSTR("Subscribe to MQTT: TopicId [%s]\r\n"), topic);
        if (MQTTclient.subscribe(topic)){
          MQTTDebugTf(PSTR("MQTT: Subscribed successfully to TopicId [%s]\r\n"), topic);
        }
        else
        {
          MQTTDebugTf(PSTR("MQTT: Subscribe TopicId [%s] FAILED! \r\n"), topic);
          PrintMQTTError();
        }
        MQTTclient.subscribe("homeassistant/status");
        DebugTf(PSTR("[HEAP] post-subscribe: free=%u max_block=%u\r\n"), ESP.getFreeHeap(), ESP.getMaxFreeBlockSize());
        sendMQTTversioninfo();
        publishAllPICsettings();
        publishCommandDroppedState();  // TASK-1431: replaces a retained ON left from before a reboot
        publishBoilerUnsupportedMsgids();  // TASK-686: republish the retained CSV so HA/dashboards see it after every reconnect.
        clearBoilerUnsupportedDirty();
        DebugTf(PSTR("[HEAP] post-versioninfo: free=%u max_block=%u\r\n"), ESP.getFreeHeap(), ESP.getMaxFreeBlockSize());
      }
      else
      { // no connection, try again, do a non-blocking wait for 3 seconds.
        // Exponential back-off between connect attempts (3,6,12,24,48 s) to cut
        // lwIP socket alloc/free churn during a broker/WiFi outage, which is the
        // leading heap-fragmentation suspect. Capped at 48 s; after 5 attempts the
        // state machine drops to WAIT_FOR_RECONNECT (42 s) anyway. NOT publish
        // spacing — ADR-076 deliberately removed that; this is connection spacing.
        int8_t backoffShift = (reconnectAttempts > 5 ? 5 : reconnectAttempts) - 1;
        if (backoffShift < 0) backoffShift = 0;
        uint32_t backoffSec = 3u << backoffShift;
        if (backoffSec > 48u) backoffSec = 48u;
        MQTTDebugln(F(" .. \r"));
        MQTTDebugTf(PSTR("failed, retrycount=[%d], rc=[%d] .. back-off, try again in %u seconds\r\n"), reconnectAttempts, MQTTclient.state(), (unsigned)backoffSec);
        CHANGE_INTERVAL_SEC(timerMQTTwaitforretry, backoffSec, CATCH_UP_MISSED_TICKS);
        stateMQTT = MQTT_STATE_WAIT_CONNECTION_ATTEMPT;  // if the re-connect did not work, then return to wait for reconnect
        MQTTDebugTln(F("Next State: MQTT_STATE_WAIT_CONNECTION_ATTEMPT"));
      }
      
      //After 5 attempts... go wait for a while.
      if (reconnectAttempts >= 5)
      {
        MQTTDebugTln(F("5 attempts have failed. Retry wait for next reconnect in 42 seconds\r"));
        RESTART_TIMER(timerMQTTwaitforconnect);
        stateMQTT = MQTT_STATE_WAIT_FOR_RECONNECT;  // if the re-connect did not work, then return to wait for reconnect
        MQTTDebugTln(F("Next State: MQTT_STATE_WAIT_FOR_RECONNECT"));
      }   
    break;
    
    case MQTT_STATE_IS_CONNECTED:
      if DUE(timerMQTTdebugisconnected) MQTTDebugTln(F("MQTT State: MQTT is Connected"));
      if (MQTTclient.connected())
      { //if the MQTT client is connected, then please do a .loop call...
        MQTTclient.loop();
        state.mqtt.iLastConnectedMs = millis();  // stamp each confirmed-live tick for offline-duration tracking
      }
      else
      { //else go and wait 42 seconds, before trying again.
        RESTART_TIMER(timerMQTTwaitforconnect);
        stateMQTT = MQTT_STATE_WAIT_FOR_RECONNECT;
        MQTTDebugTln(F("Next State: MQTT_STATE_WAIT_FOR_RECONNECT"));
      }
    break;

    case MQTT_STATE_WAIT_CONNECTION_ATTEMPT:
      //do non-blocking wait for 3 seconds
      if  DUE(timerMQTTdebugwaitconnectionattempt) MQTTDebugTln(F("MQTT State: MQTT_WAIT_CONNECTION_ATTEMPT"));
      if (DUE(timerMQTTwaitforretry))
      {
        //Try again... after waitforretry non-blocking delay
        stateMQTT = MQTT_STATE_TRY_TO_CONNECT;
        MQTTDebugTln(F("Next State: MQTT_STATE_TRY_TO_CONNECT"));
      }
    break;
    
    case MQTT_STATE_WAIT_FOR_RECONNECT:
      //do non-blocking wait for 42 seconds, then look the broker name up again and try to connect. 
      if DUE(timerMQTTdebugwaitforreconnect) MQTTDebugTln(F("MQTT State: MQTT wait for reconnect"));
      if (DUE(timerMQTTwaitforconnect))
      {
        // MQTT is down whenever this wait runs out, so look the broker name up
        // again before the next attempts (TASK-1250): it may have failed
        // before, or the broker may have moved. INIT keeps the last good
        // address for this name when the lookup fails.
        stateMQTT = MQTT_STATE_INIT;
        MQTTDebugTln(F("Next State: MQTT_STATE_INIT"));
      }
    break;

    case MQTT_STATE_ERROR:
      if DUE(timerMQTTdebugerrorstate) MQTTDebugTln(F("MQTT State: MQTT ERROR, wait for 42 seconds, before trying again"));
      //wait for next retry
      RESTART_TIMER(timerMQTTwaitforconnect);
      stateMQTT = MQTT_STATE_WAIT_FOR_RECONNECT;
      MQTTDebugTln(F("Next State: MQTT_STATE_WAIT_FOR_RECONNECT"));
    break;

    default:
      MQTTDebugTln(F("MQTT State: default, this should NEVER happen!"));
      //do nothing, this state should not happen
      stateMQTT = MQTT_STATE_INIT;
      DebugTln(F("Next State: MQTT_STATE_INIT"));
    break;
  }
  state.mqtt.bConnected = MQTTclient.connected();
} // handleMQTT()

void PrintMQTTError(){
  MQTTDebugln();
  switch (MQTTclient.state())
  {
    case MQTT_CONNECTION_TIMEOUT     : MQTTDebugTln(F("Error: MQTT connection timeout"));break;
    case MQTT_CONNECTION_LOST        : MQTTDebugTln(F("Error: MQTT connections lost"));break;
    case MQTT_CONNECT_FAILED         : MQTTDebugTln(F("Error: MQTT connection failed"));break;
    case MQTT_DISCONNECTED           : MQTTDebugTln(F("Error: MQTT disconnected"));break;
    case MQTT_CONNECTED              : MQTTDebugTln(F("Error: MQTT connected"));break;
    case MQTT_CONNECT_BAD_PROTOCOL   : MQTTDebugTln(F("Error: MQTT connect bad protocol"));break;
    case MQTT_CONNECT_BAD_CLIENT_ID  : MQTTDebugTln(F("Error: MQTT connect bad client id"));break;
    case MQTT_CONNECT_UNAVAILABLE    : MQTTDebugTln(F("Error: MQTT connect unavailable"));break;
    case MQTT_CONNECT_BAD_CREDENTIALS: MQTTDebugTln(F("Error: MQTT connect bad credentials"));break;
    case MQTT_CONNECT_UNAUTHORIZED   : MQTTDebugTln(F("Error: MQTT connect unauthorized"));break;
    default: MQTTDebugTln(F("Error: MQTT unknown error"));
  }
}

// ADR-076 (extended in TASK-644): monotonic publish-success counter. Each
// sendMQTTData() success path increments this exactly once. OTPublishGate
// callers capture pre/post values to determine whether any send landed during
// their frame and commit the matching mqttPendingSlot accordingly.
uint32_t mqttSendSuccessCount = 0;

/*
  topic:  <string> , sensor topic, will be automatically prefixed with <mqtt topic>/value/<node_id>
  json:   <string> , payload to send
  retain: <bool> , retain mqtt message
*/
bool sendMQTTData(const char* topic, const char *json, const bool retain)
{
  if (!settings.mqtt.bEnable) return false;
  if (!mqttPublishAllowed) return false;
  if (!MQTTclient.connected()) { return false; }  // handleMQTT() logs disconnect and manages reconnect
  if (!isValidIP(MQTTbrokerIP)) {DebugTln(F("Error: MQTT broker IP not valid.")); return false;}

  // Check heap health before publishing
  if (!canPublishMQTT()) {
    // Message dropped due to low heap - canPublishMQTT() handles logging
    return false;
  }

  char full_topic[MQTT_TOPIC_MAX_LEN];
  snprintf_P(full_topic, sizeof(full_topic), PSTR("%s/"), MQTTPubNamespace);
  strlcat(full_topic, topic, sizeof(full_topic));
  MQTTDebugTf(PSTR("Sending MQTT: server %s:%d => TopicId [%s] --> Message [%s]\r\n"), settings.mqtt.sBroker, settings.mqtt.iBrokerPort, full_topic, json);
  const size_t payloadLen = strlen(json);
  if (!beginMqttPublish(full_topic, payloadLen, retain)) return false;
  if (!writeMqttChunk(json, payloadLen)) {
    // desync: drop TCP so broker never sees a truncated/malformed publish (TASK-769)
    mqttDropLinkOnDesync(MQTTclient);
    return false;
  }
  if (!MQTTclient.endPublish()) { PrintMQTTError(); return false; }
  // ADR-076 (extended in TASK-644): no auto-commit of pending slot updates
  // inside sendMQTTData. Bit/byte slots commit-or-discard in their per-helper
  // publish path; the normal-msgId mqttPendingSlot is committed-or-discarded
  // by the OTPublishGate caller using the mqttSendSuccessCount delta to detect
  // whether any send landed during the frame.
  ++mqttSendSuccessCount;
  feedWatchDog();//feed the dog
  return true;
} // sendMQTTData()

bool sendMQTTData(const __FlashStringHelper *topic, const char *json, const bool retain)
{
  char topicBuf[MQTT_TOPIC_MAX_LEN];
  strncpy_P(topicBuf, reinterpret_cast<PGM_P>(topic), sizeof(topicBuf) - 1);
  topicBuf[sizeof(topicBuf) - 1] = '\0';
  return sendMQTTData(topicBuf, json, retain);
}

bool sendMQTTData(const __FlashStringHelper *topic, const __FlashStringHelper *json, const bool retain)
{
  if (!settings.mqtt.bEnable) return false;
  if (!mqttPublishAllowed) return false;
  if (!MQTTclient.connected()) { return false; }  // handleMQTT() logs disconnect and manages reconnect
  if (!isValidIP(MQTTbrokerIP)) {DebugTln(F("Error: MQTT broker IP not valid.")); return false;}
  if (!canPublishMQTT()) return false;

  char topicBuf[MQTT_TOPIC_MAX_LEN];
  char full_topic[MQTT_TOPIC_MAX_LEN];
  strncpy_P(topicBuf, reinterpret_cast<PGM_P>(topic), sizeof(topicBuf) - 1);
  topicBuf[sizeof(topicBuf) - 1] = '\0';
  snprintf_P(full_topic, sizeof(full_topic), PSTR("%s/"), MQTTPubNamespace);
  strlcat(full_topic, topicBuf, sizeof(full_topic));

  MQTTDebugTf(PSTR("Sending MQTT: server %s:%d => TopicId [%s] --> Message ["),
              settings.mqtt.sBroker,
              settings.mqtt.iBrokerPort,
              full_topic);
  MQTTDebug(json);
  MQTTDebugln(F("]"));

  PGM_P payload = reinterpret_cast<PGM_P>(json);
  const size_t payloadLen = strlen_P(payload);
  if (!beginMqttPublish(full_topic, payloadLen, retain)) return false;
  if (!writeMqttProgmemChunk(payload, payloadLen)) {
    // desync: drop TCP so broker never sees a truncated/malformed publish (TASK-769)
    mqttDropLinkOnDesync(MQTTclient);
    return false;
  }
  if (!MQTTclient.endPublish()) { PrintMQTTError(); return false; }
  // ADR-076 (extended in TASK-644): no auto-commit of pending slot updates
  // inside sendMQTTData. See the corresponding comment in the char* overload.
  ++mqttSendSuccessCount;
  feedWatchDog();
  return true;
}

//===========================================================================================
// sendMQTTDataPic -- publish to the otgw-pic/ subtree using kPicSubtreePrefix.
// Single source of truth for the subtree name (ADR-065). Callers pass the
// label without the otgw-pic/ prefix; the helper composes the full topic on
// a local 128-byte stack buffer (longest in-scope topic is
// "otgw-pic/thermostat_connected" = 29 chars + NUL, 64 bytes margin).
// PROGMEM-correct per ADR-004: no String class. Uses strlcpy_P + strncat_P;
// strlcat_P is not declared in ESP8266 Arduino Core 3.1.2, so the canonical
// project pattern is strncat_P with (dstSize - strlen(dst) - 1) bound
// (mirrors OTGW-Core.ino:475).
//===========================================================================================
void sendMQTTDataPic(const __FlashStringHelper* label, const char* value) {
  char topic[128];
  strlcpy_P(topic, reinterpret_cast<PGM_P>(kPicSubtreePrefix), sizeof(topic));
  strncat_P(topic, reinterpret_cast<PGM_P>(label), sizeof(topic) - strlen(topic) - 1);
  sendMQTTData(topic, value);
}

// F-value overload: preserves PROGMEM semantics for flash-literal values
// (e.g. sendMQTTDataPic(F("designer"), F("Schelte Bron"))). Copies value to
// a stack buffer then delegates to the char*-value overload.
void sendMQTTDataPic(const __FlashStringHelper* label, const __FlashStringHelper* value) {
  char valueBuf[64];
  strlcpy_P(valueBuf, reinterpret_cast<PGM_P>(value), sizeof(valueBuf));
  sendMQTTDataPic(label, static_cast<const char*>(valueBuf));
}

//===========================================================================================
// publishDHWWaterMeter() — publish the cumulative DHW water volume (TASK-1091).
// Runs on the 60s heartbeat, so a restarted Home Assistant refills the entity
// within a minute; the value is accumulated in dhwWaterMeter.ino as MsgID 19
// frames arrive.
//
// Silent until the first MsgID 19 frame decodes. The gateway does not poll that
// id, so on an installation whose thermostat never asks for it there is no water
// meter to report, and publishing 0.0 forever would be a fiction. Discovery is
// announced the same way OT IDs are: JIT, on first data.
//===========================================================================================
void publishDHWWaterMeter()
{
  if (!settings.mqtt.bEnable) return;
  if (!dhwWaterMeterHasData()) return;

  if (dhwWaterMeterNeedsAnnounce()) {
    setMQTTConfigPending(OTGWdhwmeterid);
    markDHWWaterMeterAnnounced();
  }

  char msg[16] = {0};
  dtostrf(dhwWaterTotalL, 0, 1, msg);
  sendMQTTData(F("dhw_water_total"), msg, false);
}

//===================[ Send useful information to MQTT ]======================

void sendMQTTuptime(){
  DebugTf(PSTR("Uptime seconds: %lu\r\n"), (unsigned long)state.uptime.iSeconds);
  char uptimeBuf[11] = {0};
  snprintf_P(uptimeBuf, sizeof(uptimeBuf), PSTR("%lu"), (unsigned long)state.uptime.iSeconds);
  sendMQTTData(F("otgw-firmware/uptime"), uptimeBuf, false);
}

/*
Publish usefull firmware version information to MQTT broker.
*/
void sendMQTTversioninfo(){
  char rebootCountBuf[12];
  snprintf_P(rebootCountBuf, sizeof(rebootCountBuf), PSTR("%lu"), static_cast<unsigned long>(state.uptime.iRebootCount));
  sendMQTTData(F("otgw-firmware/hostname"), CSTR(settings.sHostname), true);  // retained: human-readable mapping of <uniqueid> to device name
  sendMQTTData("otgw-firmware/version", _SEMVER_FULL);
  sendMQTTData("otgw-firmware/reboot_count", rebootCountBuf);
  sendMQTTData("otgw-firmware/reboot_reason", lastReset);
  if (isPICEnabled()) {
    sendMQTTDataPic(F("version"), state.pic.sFwversion);
    sendMQTTDataPic(F("deviceid"), state.pic.sDeviceid);
    sendMQTTDataPic(F("firmwaretype"), state.pic.sType);
    sendMQTTDataPic(F("designer"), F("Schelte Bron"));
  }
  sendMQTTDataPic(F("picavailable"), CCONOFF(state.pic.bAvailable));
}

/*
Publish cumulative heap-pressure and drop diagnostics as individual retained
topics under <topTopic>/value/<uniqueid>/otgw-firmware/stats/*. Each metric
lives on its own topic (not bundled in a JSON blob) so consumers can subscribe
to a single counter, expose it as a Home Assistant entity without JSON path
templating, or graph it in Grafana without parsing. sendMQTTData() prepends
MQTTPubNamespace, so uniqueid already scopes the topics per device - multiple
OTGWs on one broker never collide.

Called from doTaskMinuteChanged() under if (hourFlag) per ADR-064 (wall-clock
aligned hourly dispatch). NOT piggybacked on the 5-minute loop to keep traffic
low. Counters reset on reboot; correlate with otgw-firmware/reboot_count and
/uptime to reason about lifetime vs. session rates. To map <uniqueid> back to
a human-readable device name, subscribe to
<topTopic>/value/<uniqueid>/otgw-firmware/hostname (retained).
*/
static void publishStatU32(const __FlashStringHelper *topic, unsigned long value) {
  char buf[12];  // max uint32 decimal = 10 digits + sign + NUL
  snprintf_P(buf, sizeof(buf), PSTR("%lu"), value);
  sendMQTTData(topic, buf, true);  // retained
}

// TASK-686: publish the boiler unsupported-msgID map as one MQTT retained CSV.
// Payload shape: "<id>R" for read-direction Unknown-Data-Id, "<id>W" for write.
// Examples (typical boiler): "14W,16W,24R,26R,27R,33R,36R". Empty bitmap → "".
// Single 256-byte stack buffer: realistic boilers flag <20 msgIDs so the buffer
// is comfortably large. The (pos + 6 > sizeof) guards truncate silently rather
// than overflow on pathological inputs.
void publishBoilerUnsupportedMsgids() {
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return;
  char csv[256] = {0};
  size_t pos = 0;
  for (int i = 0; i <= 255; i++) {
    if (!isBoilerMsgIdUnsupportedRead((uint8_t)i)) continue;
    if (pos + 6 > sizeof(csv)) break;  // 6 = ",NNNR" + NUL
    int n = snprintf_P(csv + pos, sizeof(csv) - pos,
                       pos == 0 ? PSTR("%dR") : PSTR(",%dR"), i);
    if (n < 0) break;
    pos += (size_t)n;
  }
  for (int i = 0; i <= 255; i++) {
    if (!isBoilerMsgIdUnsupportedWrite((uint8_t)i)) continue;
    if (pos + 6 > sizeof(csv)) break;
    int n = snprintf_P(csv + pos, sizeof(csv) - pos,
                       pos == 0 ? PSTR("%dW") : PSTR(",%dW"), i);
    if (n < 0) break;
    pos += (size_t)n;
  }
  sendMQTTData(F("otgw-firmware/boiler/unsupported_msgids"), csv, true);  // retained
}

void sendMQTTheapdiag(){
  if (!settings.mqtt.bEnable) return;
  if (!state.mqtt.bConnected) return;

  // Heap pressure tier transitions and drop counters
  publishStatU32(F("otgw-firmware/stats/ws_drops"),              (unsigned long)state.heapdiag.iWsDropsTotal);
  publishStatU32(F("otgw-firmware/stats/mqtt_drops"),            (unsigned long)state.heapdiag.iMqttDropsTotal);
  publishStatU32(F("otgw-firmware/stats/ws_fragskips"),          (unsigned long)state.heapdiag.iWsMaxBlockSkips);
  publishStatU32(F("otgw-firmware/stats/mqtt_fragskips"),        (unsigned long)state.heapdiag.iMqttMaxBlockSkips);
  publishStatU32(F("otgw-firmware/stats/http_fragskips"),        (unsigned long)state.heapdiag.iHttpFragSkips);
  // Topic name kept for compatibility: it is retained and may be bound to HA sensors.
  // It counts loop ticks on which the HTTP gate was shut, not requests (TASK-1039).
  publishStatU32(F("otgw-firmware/stats/http_reaped"),           (unsigned long)state.heapdiag.iHttpReaped);
  publishStatU32(F("otgw-firmware/stats/enter_low"),             (unsigned long)state.heapdiag.iEnteredLowCount);
  publishStatU32(F("otgw-firmware/stats/enter_warning"),         (unsigned long)state.heapdiag.iEnteredWarningCount);
  publishStatU32(F("otgw-firmware/stats/enter_critical"),        (unsigned long)state.heapdiag.iEnteredCriticalCount);

  // Discovery drip throttle counters
  publishStatU32(F("otgw-firmware/stats/drip_burst_skip"),       (unsigned long)state.heapdiag.iDripActiveBurstSkipCount);
  publishStatU32(F("otgw-firmware/stats/drip_cooldown_skip"),    (unsigned long)state.heapdiag.iDripCooldownSkipCount);
  publishStatU32(F("otgw-firmware/stats/drip_slowmode"),         (unsigned long)state.heapdiag.iDripSlowModeCount);

  // Live heap snapshot at publish time
  publishStatU32(F("otgw-firmware/stats/free_heap"),             (unsigned long)ESP.getFreeHeap());
  publishStatU32(F("otgw-firmware/stats/max_block"),             (unsigned long)ESP.getMaxFreeBlockSize());
  publishStatU32(F("otgw-firmware/stats/frag_pct"),              (unsigned long)getHeapFragmentation());

  // Discovery verification telemetry (ADR-062)
  publishStatU32(F("otgw-firmware/stats/disc_verify_runs"),         (unsigned long)state.discovery.iVerifyRunCount);
  publishStatU32(F("otgw-firmware/stats/disc_republish_triggered"), (unsigned long)state.discovery.iRepublishTriggeredCount);
  publishStatU32(F("otgw-firmware/stats/disc_last_missing"),        (unsigned long)state.discovery.iLastMissingCount);
  publishStatU32(F("otgw-firmware/stats/disc_last_orphan"),         (unsigned long)state.discovery.iLastOrphanCount);
  publishStatU32(F("otgw-firmware/stats/disc_published_topics"),    (unsigned long)state.discovery.iPublishedTopicCount);
  publishStatU32(F("otgw-firmware/stats/disc_last_verify_epoch"),   (unsigned long)state.discovery.iLastVerifyEpoch);
}

/*
Publish state information of PIC firmware version information to MQTT broker.
*/
void sendMQTTstateinformation(){
  // TASK-1135: the bus-presence values are NOT gated on isPICEnabled(). These
  // topics are not retained, so this heartbeat is the only thing that refreshes
  // them for a Home Assistant that restarted. Withholding it on a gateway whose
  // PIC is absent left HA holding "connected" indefinitely, which is the state
  // an absent PIC most needs to contradict.
  sendMQTTDataPic(F("boiler_connected"), CCONOFF(state.otgw.bBoilerState));
  sendMQTTDataPic(F("thermostat_connected"), CCONOFF(state.otgw.bThermostatState));
  sendMQTTDataPic(F("otgw_connected"), CCONOFF(state.otgw.bOnline));
  if (!isPICEnabled()) return;   // gateway_mode below describes the PIC itself
  if (state.otgw.bGatewayModeKnown) {
    sendMQTTDataPic(F("gateway_mode"), CCONOFF(state.otgw.bGatewayMode));
  }
  // ADR-074: do NOT write OT-bus state to the MQTT availability topic. The LWT/birth
  // pair on <toptopic>/<hostname> owns availability and reflects MQTT-link state.
}

// ADR-082 / TASK-805: publish active gateway overrides from the periodic path.
// For each active store entry, emit JIT HA discovery once (entry.discovered),
// then publish the retained state topic <label>/override. sendMQTTData prepends
// the publish namespace, so the value lands at <base>/<label>/override — the
// same topic the discovery stat_t and the retargeted Toutside_override Number
// entity point at. Reads the store written by recordOTOverride() in print_f88;
// this is the publish side (the decode hook never publishes), respecting the
// re-entrancy / buffer discipline.
void publishOverrideStates(){
  if (!settings.mqtt.bEnable) return;
  if (!MQTTclient.connected()) return;
  HaDiscoveryContext ctx = buildDiscoveryContext(false);
  char topic[MQTT_TOPIC_MAX_LEN];
  char val[16];
  for (uint8_t i = 0; i < OVERRIDE_STORE_MAX; i++) {
    OTOverrideEntry_t &e = otOverrideStore[i];
    if (!isOTOverrideActive(e)) continue;
    const char* label = messageIDToString(static_cast<OpenThermMessageID>(e.id));
    if (!label || label[0] == '\0') continue;
    if (!e.discovered) {
      if (streamOverrideSensorDiscovery(MQTTclient, e.id, label, ctx)) e.discovered = true;
    }
    snprintf_P(topic, sizeof(topic), PSTR("%s/override"), label);
    dtostrf(e.value, 3, 2, val);
    sendMQTTData(topic, val, true);  // retained
    feedWatchDog();
  }
}

/*
* topic:  <string> , topic will be used as is (no prefixing), retained = true
* json:   <string> , payload to send
*/
//===========================================================================================
// Streaming version - sends message in 128-byte chunks to avoid buffer reallocation
// This prevents heap fragmentation on ESP8266 (similar to ESPHome's approach)
void sendMQTT(const char* topic, const char *json) {
  if (!settings.mqtt.bEnable) return;
  if (!MQTTclient.connected()) return;
  if (!isValidIP(MQTTbrokerIP)) return;
  if (!canPublishMQTT()) return;

  const size_t len = strlen(json);
  if (!beginMqttPublish(topic, len, true)) return;
  // desync: drop TCP so broker never sees a truncated/malformed publish (TASK-769)
  if (!writeMqttChunk(json, len)) { mqttDropLinkOnDesync(MQTTclient); return; }
  if (!MQTTclient.endPublish()) PrintMQTTError();
  feedWatchDog();
}

//===========================================================================================
// Helper functions to reduce duplicated MQTT topic building patterns
//===========================================================================================

/**
 * Publish ON/OFF value to MQTT topic.
 * ADR-076: returns sendMQTTData()'s success so bit/byte publish helpers can
 * commit-or-discard their pending throttle-slot records.
 */
bool publishMQTTOnOff(const char* topic, bool value) {
  return sendMQTTData(topic, value ? "ON" : "OFF");
}

bool publishMQTTOnOff(const __FlashStringHelper* topic, bool value) {
  return sendMQTTData(topic, value ? "ON" : "OFF");
}

/**
 * Publish numeric value as string to MQTT topic
 * Reduces duplicate pattern of number-to-string conversion with static buffer
 */
void publishMQTTNumeric(const char* topic, float value, uint8_t decimals = 2) {
  static char buffer[16];
  dtostrf(value, 1, decimals, buffer);
  sendMQTTData(topic, buffer);
}

void publishMQTTNumeric(const __FlashStringHelper* topic, float value, uint8_t decimals = 2) {
  static char buffer[16];
  dtostrf(value, 1, decimals, buffer);
  sendMQTTData(topic, buffer);
}

/**
 * Publish integer value as string to MQTT topic
 */
void publishMQTTInt(const char* topic, int value) {
  static char buffer[12];
  snprintf(buffer, sizeof(buffer), "%d", value);
  sendMQTTData(topic, buffer);
}

void publishMQTTInt(const __FlashStringHelper* topic, int value) {
  static char buffer[12];
  snprintf(buffer, sizeof(buffer), "%d", value);
  sendMQTTData(topic, buffer);
}

// ADR-069 worldview routing + ADR-070 sibling-suffix topic shape.
//
// Each per-source topic represents what *that device* sees on the OpenTherm
// bus, regardless of which side put the frame on the wire. Topics are sibling
// leaves of the canonical topic (suffix shape per ADR-070, replacing the
// nested-children shape from beta.20):
//
//   <topic>            canonical (boiler-side worldview)
//   <topic>_thermostat value the thermostat sent (T) or received (A under
//                      override, B under pass-through)
//   <topic>_boiler     value the boiler received (R under override, T under
//                      pass-through) or sent (B)
//
// Routing decisions per (rsptype, OTdata.bGatewaySubstituted, OTdata.bAnswerOverride):
//
//   T  no-override (bGS=false): _thermostat AND _boiler
//   T  with R-follow (bGS=true): _thermostat only (R wins _boiler)
//   R                          : _boiler only
//   B  no-override (bGS=false): _thermostat AND _boiler
//   B  with A-follow (bGS=true): _boiler only (A wins _thermostat)
//   A  answer-override (bAnswerOverride=true) : _thermostat only (genuine B owns _boiler)
//   A  proxy answer    (bAnswerOverride=false): _thermostat AND _boiler (no B exists)
//
// The bGatewaySubstituted flag is set on the OLDER frame in a (T,R) or (B,A)
// sequence by processOT() in OTGW-Core.ino:4046+. ADR-075: bAnswerOverride is
// set true only on an A that followed a B (answer-override); a proxy A (no
// preceding B — e.g. MaxTSet/57) keeps it false so its value reaches _boiler
// and canonical instead of being starved. There is no _gateway suffix;
// override visibility is achieved by divergence between _thermostat and
// _boiler, not by a third topic.
//
// The ADR-066 Write-Ack gate (bSlaveEchoesValue) is preserved unchanged for
// _boiler publications.
void publishToSourceTopic(const char* topic, const char* json, byte rsptype)
{
  if (!settings.mqtt.bSeparateSources || !topic || !json) return;
  // ADR-066: skip the source subtopics for MsgIDs where the slave's Write-Ack
  // data byte is per-spec undefined. Without this gate, the _thermostat /
  // _boiler topics flap between the Write-Data value and the Ack's protocol-
  // zero (e.g. Tr, TrSet, MaxRelModLevelSetting). The bSlaveEchoesValue flag
  // is populated for every MsgID in OTmap[] per
  // docs/api/MQTT-message-id-echo-audit.md.
  //
  // The frame-type check MUST use OTdata.type (OpenThermMessageType, where
  // OT_WRITE_ACK==B101==5), NOT rsptype (OTGW_response_type, 0..5). The two
  // enum families collide numerically: rsptype==OT_WRITE_ACK is true only
  // for OTGW_UNDEF, never for a real boiler Write-Ack. We additionally
  // require rsptype==OTGW_BOILER so this only fires on real boiler frames
  // (B), not on gateway-faked Answer-Thermostat frames (A) where the value
  // is deliberately constructed.
  //
  // OTlookupitem and OTdata are set by processOT before each print_* call
  // and are valid here.
  if (OTdata.type == OT_WRITE_ACK
      && rsptype == OTGW_BOILER
      && !OTlookupitem.bSlaveEchoesValue) return;
  // Re-entrancy guard: sendMQTTData may yield via feedWatchDog, allowing
  // a second processOT call to overwrite the static buffer mid-publish.
  static bool inUse = false;
  if (inUse) return;
  inUse = true;

  // Worldview routing decision (ADR-069, refined by ADR-075 for proxy A).
  bool toThermostat = false;
  bool toBoiler = false;
  switch (rsptype) {
    case OTGW_THERMOSTAT:        // T: thermostat-sent write
      toThermostat = true;
      toBoiler = !OTdata.bGatewaySubstituted;  // R wins /boiler when override active
      break;
    case OTGW_BOILER:            // B: boiler-sent response
      toBoiler = true;
      toThermostat = !OTdata.bGatewaySubstituted;  // A wins /thermostat when answer-override active
      break;
    case OTGW_REQUEST_BOILER:    // R: gateway-substituted write (only the boiler sees this value)
      toBoiler = true;
      break;
    case OTGW_ANSWER_THERMOSTAT: // A: gateway-faked answer
      toThermostat = true;
      toBoiler = !OTdata.bAnswerOverride;  // ADR-075: proxy A (no B) → _boiler too; override A → _thermostat only
      break;
    default:                     // parity errors, unknown types
      inUse = false;
      return;
  }

  static char sourceTopic[MQTT_TOPIC_MAX_LEN];
  if (toThermostat) {
    snprintf_P(sourceTopic, sizeof(sourceTopic), PSTR("%s_thermostat"), topic);
    sendMQTTData(sourceTopic, json, false);
  }
  if (toBoiler) {
    snprintf_P(sourceTopic, sizeof(sourceTopic), PSTR("%s_boiler"), topic);
    sendMQTTData(sourceTopic, json, false);
  }
  inUse = false;
}

//===========================================================================================
bool getMQTTConfigDone(const uint8_t MSGid)
{
  return bitRead(MQTTautoConfigMap[MSGid >> 5], MSGid & 0x1F) != 0;
}
//===========================================================================================
void setMQTTConfigDone(const uint8_t MSGid)
{
  bitSet(MQTTautoConfigMap[MSGid >> 5], MSGid & 0x1F);
}
//===========================================================================================
void clearMQTTConfigDone()
{
  memset(MQTTautoConfigMap, 0, sizeof(MQTTautoConfigMap));
  // Reset published-topic counter so it stays in sync with the bitmap (ADR-062).
  // Stream helpers re-increment on each successful endPublish.
  state.discovery.iPublishedTopicCount = 0;
}
//===========================================================================================
// Pending-bitmap helpers for async drip-discovery (ADR-073).
// MQTTautoCfgPendingMap[8] mirrors MQTTautoConfigMap layout: 8 × uint32_t = 256 bits.
// Setting a bit means "this OT ID needs its discovery config (re-)published".
//===========================================================================================
void clearMQTTConfigPending()
{
  memset(MQTTautoCfgPendingMap, 0, sizeof(MQTTautoCfgPendingMap));
}
//===========================================================================================
// publishNonOTDiscoveryConfigs() — queue only the non-OT discovery configs for drip publish.
// Called at boot, top-topic change, and broker restart.
// OT ID configs are NOT queued here; they publish JIT as each MsgID arrives on the bus.
//===========================================================================================
void publishNonOTDiscoveryConfigs()
{
  if (!settings.mqtt.bEnable) return;
  setMQTTConfigPending(0);                  // climate: thermostat + DHW control
  setMQTTConfigPending(27);                 // number: outside temperature override
  setMQTTConfigPending(OTGWdallasdataid);   // Dallas temperature sensors
  setMQTTConfigPending(OTGWheapstatsid);    // heap / discovery statistics
  setMQTTConfigPending(OTGWfwinfoid);       // firmware info
  setMQTTConfigPending(OTGWpicinfoid);      // PIC info
  setMQTTConfigPending(OTGWpicsettingsid);  // PIC settings
  setMQTTConfigPending(OTGWpiccontrolsid);  // PIC controls: resetgateway button, GPIO/LED selects
  setMQTTConfigPending(OTGWconnstatusid);   // gateway_mode + otgw_connected binary-sensors (faux id 244)
  setMQTTConfigPending(OTGWcmddropid);      // command_dropped sensor + command_retry_exceeded binary-sensor (faux id 241)
  if (settings.s0.bEnabled) setMQTTConfigPending(OTGWs0dataid);  // S0 pulse counter (faux id 245), only when in use (GH #711)
  dripDeviceInfoPending = true;
  MQTTDebugTln(F("MQTT discovery: non-OT configs queued; OT IDs will publish JIT"));
}
//===========================================================================================
void setMQTTConfigPending(const uint8_t MSGid)
{
  uint8_t group = (MSGid >> 5) & 0x07;
  uint8_t bit   = MSGid & 0x1F;
  bitSet(MQTTautoCfgPendingMap[group], bit);
}
//===========================================================================================
//===========================================================================================
// TASK-3475 (GH #711): true when OT message ID `id` ever carried a value on this bus: the boiler
// acked a read or write (a proxy A counts, ADR-075) or the thermostat wrote a value. These are the
// persisted per-direction bitmaps of TASK-685/688 (/ot-boiler.json, /ot-thermo.json), so an ID the
// thermostat reads only at boot (ID 6, RBP flags) still counts after a restart. A read request that
// was never answered with a value does not count.
static bool otIdCarriedValueOnBus(uint8_t id)
{
  return isBoilerMsgIdAckedRead(id) || isBoilerMsgIdAckedWrite(id) || isThermostatMsgIdSentWrite(id);
}

// Real OpenTherm message IDs sit below the firmware's pseudo IDs (OTGWcmddropid 241 .. 251).
static bool isRealOTMsgId(uint8_t id)
{
  return id < OTGWcmddropid;
}

static void markMQTTConfigPendingImpl(bool includeUnseen)
{
  // Mark every OT ID that appears in the PROGMEM discovery tables as pending.
  // Also clears the "published" bitmap so drainOnePendingDiscovery re-publishes.
  clearMQTTConfigDone();
  memset(MQTTautoCfgPendingMap, 0, sizeof(MQTTautoCfgPendingMap));
  for (uint16_t i = 0; i < 256; i++) {
    uint16_t sIdx = readSensorIndex(static_cast<uint8_t>(i));
    uint16_t bIdx = readBinSensorIndex(static_cast<uint8_t>(i));
    if (sIdx != MQTT_HA_INDEX_NONE || bIdx != MQTT_HA_INDEX_NONE) {
      // TASK-1093 / ADR-093: the water meter is announced on first MsgID 19 data.
      // This scan covers every table row, so without the gate the daily discovery
      // auto-heal re-announces it on a gateway whose bus never carries that id,
      // leaving a retained config for an entity that never receives state.
      if (static_cast<uint8_t>(i) == OTGWdhwmeterid && !dhwWaterMeterHasData()) continue;
      // TASK-1147: same for the PIC temperature reading, announced on its first valid PR=E.
      if (static_cast<uint8_t>(i) == OTGWpictempid && !picTempSensorHasData()) continue;
      // GH #711: a disabled S0 counter never publishes a value, so its four entities would stay unknown.
      if (static_cast<uint8_t>(i) == OTGWs0dataid && !settings.s0.bEnabled) continue;
      // TASK-3475 (GH #711): the daily heal only re-announces real OT IDs that carried a value on this
      // bus, as JIT discovery (ADR-041/073) would. Without it every table row got a retained config,
      // and HA showed ~190 entities that stay unknown forever. ID 0 (climate) and 27 are marked below.
      if (!includeUnseen && isRealOTMsgId(static_cast<uint8_t>(i))
          && !otIdCarriedValueOnBus(static_cast<uint8_t>(i))) continue;
      setMQTTConfigPending(static_cast<uint8_t>(i));
    }
  }
  // Mark climate (ID 0) and number (ID 27) as pending
  setMQTTConfigPending(0);   // climate thermostat + DHW
  setMQTTConfigPending(27);  // number Toutside override
  // Also mark the Dallas sensor pseudo-ID
  setMQTTConfigPending(OTGWdallasdataid);
  // Heap/discovery statistics discovery (TASK-346): 17 retained otgw-firmware/stats/* topics
  setMQTTConfigPending(OTGWheapstatsid);
  // Diagnostic discovery (TASK-540): firmware info, PIC info, PIC settings.
  // PIC pseudo-IDs use MQTT_HA_FLAG_IS_PIC_ENTRY so they self-skip when isPICEnabled() is false.
  setMQTTConfigPending(OTGWfwinfoid);
  setMQTTConfigPending(OTGWpicinfoid);
  setMQTTConfigPending(OTGWpicsettingsid);
  // PIC control entities (pseudo-ID 251): resetgateway button + gpioa/gpiob/leda-f selects.
  // Discovery publishes unconditionally (like 248-250); the matching set-commands and
  // the data topics are PIC-gated at their source, so no isPICEnabled() gate here.
  setMQTTConfigPending(OTGWpiccontrolsid);
  dripDeviceInfoPending = true;
  if (includeUnseen) MQTTDebugTln(F("MQTT discovery: all IDs marked pending for async drip publish"));
  else               MQTTDebugTln(F("MQTT discovery: bus-seen IDs marked pending for async drip publish"));
}

//===========================================================================================
// TASK-3577 (GH #711 follow-up): one-time cleanup of retained HA discovery configs for real OT IDs
// this bus never carried. Installs that ran 1.7.x kept a retained config for every table row
// (daily heal before TASK-3475, explicit republish), so HA shows entities that never get a state.
// The cleanup sends a zero-byte retained config to every topic of such an ID, one ID per drip
// tick, only while no discovery is pending. Robert, interactive, 20:48 UTC 2026-12-18:
// "1. A / 2. A": once automatically after the upgrade (marker file), plus a manual trigger.
// An ID that shows up later is announced again by JIT discovery: its done bit is not set.
//===========================================================================================
static const char kOrphanCleanupMarker[] PROGMEM = "/disc-cleanup.done";
constexpr uint32_t ORPHAN_CLEANUP_UPTIME_WITH_MAP_S = 3600UL;    // bus map read from file at boot
constexpr uint32_t ORPHAN_CLEANUP_UPTIME_FRESH_S    = 86400UL;   // bus map built from scratch this run
static bool     sOrphanCleanupActive  = false;
static bool     sOrphanCleanupManual  = false;
static uint8_t  sOrphanCleanupCursor  = 1;
static uint16_t sOrphanCleanupTopics  = 0;
static uint16_t sOrphanCleanupIds     = 0;
static int8_t   sOrphanCleanupMarker  = -1;    // -1 unknown, 0 absent, 1 present (read once per boot)
static bool     sS0RemovalPending     = false; // S0 counter switched off, or a cleanup reached its end with S0 off

// The OT IDs the cleanup may remove: a real OT ID with discovery rows that this bus never carried,
// that is not announced now and not queued. ID 0 (climate) and ID 27 (number plus Toutside) are
// always announced by publishNonOTDiscoveryConfigs() and the daily heal, so they are never removed.
bool isOrphanCleanupCandidate(uint8_t id)
{
  if (!isRealOTMsgId(id) || id == 0 || id == 27) return false;
  if (readSensorIndex(id) == MQTT_HA_INDEX_NONE && readBinSensorIndex(id) == MQTT_HA_INDEX_NONE) return false;
  if (otIdCarriedValueOnBus(id)) return false;
  if (getMQTTConfigDone(id)) return false;
  if (bitRead(MQTTautoCfgPendingMap[id >> 5], id & 0x1F)) return false;
  return true;
}

bool orphanCleanupDoneMarker()
{
  if (sOrphanCleanupMarker < 0) {
    char path[24];
    strlcpy_P(path, kOrphanCleanupMarker, sizeof(path));
    sOrphanCleanupMarker = LittleFS.exists(path) ? 1 : 0;
  }
  return sOrphanCleanupMarker == 1;
}

static void writeOrphanCleanupMarker()
{
  char path[24];
  strlcpy_P(path, kOrphanCleanupMarker, sizeof(path));
  File f = LittleFS.open(path, "w");
  if (f) {
    f.printf_P(PSTR("{\"fw\":\"%s\",\"ids\":%u,\"topics\":%u}\n"),
               _VERSION, (unsigned)sOrphanCleanupIds, (unsigned)sOrphanCleanupTopics);
    f.close();
  }
  sOrphanCleanupMarker = 1;
}

bool isOrphanDiscoveryCleanupActive() { return sOrphanCleanupActive; }
uint16_t orphanCleanupRemovedTopics() { return sOrphanCleanupTopics; }
uint16_t orphanCleanupRemovedIds()    { return sOrphanCleanupIds; }

bool startOrphanDiscoveryCleanup(bool manual)
{
  if (sOrphanCleanupActive) return false;
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return false;
  sOrphanCleanupActive = true;
  sOrphanCleanupManual = manual;
  sOrphanCleanupCursor = 1;
  sOrphanCleanupTopics = 0;
  sOrphanCleanupIds    = 0;
  MQTTDebugTf(PSTR("[cleanup] removing discovery configs of OT IDs never seen on this bus (%S)\r\n"),
              manual ? PSTR("manual") : PSTR("one-time after upgrade"));
  return true;
}

// Auto trigger, checked on every drip tick: once per install, after the bus map had time to fill.
static void checkOrphanCleanupAutoStart()
{
  static bool sChecked = false;   // the marker is final for this boot once it was seen or written
  if (sChecked || sOrphanCleanupActive) return;
  const uint32_t need = otSupportMapLoadedAtBoot() ? ORPHAN_CLEANUP_UPTIME_WITH_MAP_S
                                                   : ORPHAN_CLEANUP_UPTIME_FRESH_S;
  if (state.uptime.iSeconds < need) return;
  sChecked = true;
  if (orphanCleanupDoneMarker()) return;
  if (!startOrphanDiscoveryCleanup(false)) sChecked = false;   // MQTT down: try again later
}

// The S0 counter was switched on or off (settingStuff.ino). On: announce its entities. Off: remove them,
// they get no value any more. Without MQTT the removal waits in RAM; after a restart the manual cleanup does it.
void onS0CounterEnabledChanged(bool enabled)
{
  const uint8_t group = OTGWs0dataid >> 5, bit = OTGWs0dataid & 0x1F;
  sS0RemovalPending = !enabled;
  if (!enabled) bitClear(MQTTautoCfgPendingMap[group], bit);
  // Still announced (off and on again before the removal ran): publishing again would count twice.
  else if (!getMQTTConfigDone(OTGWs0dataid)) setMQTTConfigPending(OTGWs0dataid);
}

// Remove the discovery configs of a disabled S0 counter. Returns true when it used this drip tick.
static bool s0RemovalStep()
{
  if (!sS0RemovalPending) return false;
  if (settings.s0.bEnabled) { sS0RemovalPending = false; return false; }
  if (!MQTTclient.connected()) return false;
  const int n = removeDiscoveryForOtId(MQTTclient, OTGWs0dataid, CSTR(settings.mqtt.sHaprefix), NodeId);
  if (n < 0) return true;                             // retry on the next tick
  sS0RemovalPending = false;
  if (getMQTTConfigDone(OTGWs0dataid)) {
    // Keep the published count in step, or the discovery verify reports these configs as missing (ADR-062).
    bitClear(MQTTautoConfigMap[OTGWs0dataid >> 5], OTGWs0dataid & 0x1F);
    state.discovery.iPublishedTopicCount -= ((uint32_t)n < state.discovery.iPublishedTopicCount) ? n : state.discovery.iPublishedTopicCount;
  }
  MQTTDebugTf(PSTR("[cleanup] S0 counter is off: %d retained configs cleared\r\n"), n);
  return true;
}

// One step of the cleanup: at most one OT ID per call. Returns true when it used this drip tick.
static bool orphanCleanupStep()
{
  if (!sOrphanCleanupActive) return false;
  if (!MQTTclient.connected()) return false;          // resume where it stopped after a reconnect
  while (sOrphanCleanupCursor < OTGWcmddropid) {
    const uint8_t id = sOrphanCleanupCursor;
    if (!isOrphanCleanupCandidate(id)) { sOrphanCleanupCursor++; continue; }
    const int n = removeDiscoveryForOtId(MQTTclient, id, CSTR(settings.mqtt.sHaprefix), NodeId);
    if (n < 0) {
      MQTTDebugTf(PSTR("[cleanup] OT ID %u failed, retry next tick\r\n"), id);
      return true;
    }
    sOrphanCleanupTopics += (uint16_t)n;
    sOrphanCleanupIds++;
    sOrphanCleanupCursor++;
    MQTTDebugTf(PSTR("[cleanup] OT ID %u: %d retained configs cleared\r\n"), id, n);
    return true;
  }
  sOrphanCleanupActive = false;
  // Earlier versions announced the S0 entities also with the counter off (GH #711).
  if (!settings.s0.bEnabled) sS0RemovalPending = true;
  writeOrphanCleanupMarker();
  MQTTDebugTf(PSTR("[cleanup] done: %u OT IDs, %u retained configs cleared\r\n"),
              (unsigned)sOrphanCleanupIds, (unsigned)sOrphanCleanupTopics);
  return false;
}

// Explicit republish (REST /api/v2/discovery/republish, serial F, doAutoConfigure): every table row.
void markAllMQTTConfigPending()
{
  markMQTTConfigPendingImpl(true);
}

// Daily discovery auto-heal (TASK-1048): only the OT IDs this bus has carried (TASK-3475, GH #711).
void markSeenMQTTConfigPending()
{
  markMQTTConfigPendingImpl(false);
}
//===========================================================================================
// loopMQTTDiscovery() — call from the main loop on every iteration.
// Manages its own timer internally.  When the timer fires, finds the next
// pending OT ID, publishes its discovery config, clears its pending bit,
// and sets its "done" bit.  Publishes exactly ONE ID per timer tick to
// spread broker load over time.
//
// Adaptive interval: 2s when heap is healthy, 10s under heap pressure.
// The 2s cadence gives heap time to recover between discovery bursts so that
// a Status-frame fanout (9 sub-topic publishes in ~20ms) does not overlap
// with the next drip alloc. Pressure trigger is HEAP_LOW (not WARNING): the
// drip MUST back off before the publish gate starts dropping, otherwise we
// only mitigate drops at the gate instead of preventing them at the source.
//
// Three hysteresis layers gate normal<->slow mode transitions:
//  1. Time hysteresis (TASK-370): a mode holds for at least one full
//     timerDiscoveryDrip_interval before a switch is allowed in either
//     direction. Normal (2s) -> Slow: requires >=2s in normal; Slow (10s)
//     -> Normal: requires >=10s in slow.
//  2. Threshold hysteresis (TASK-553): entry trigger uses HEAP_LOW
//     (freeHeap<5120). Restore trigger uses HEAP_LOW_RESTORE_THRESHOLD
//     (freeHeap>=6144), giving a 1KB deadband / Schmitt-trigger so a single
//     post-recovery burst does not immediately tip back below entry.
//  3. K-ticks hysteresis (TASK-553): restore additionally requires
//     consecutiveHealthyTicks >= 2 — i.e. ~20s of confirmed-healthy heap
//     on the 10s slow-mode cadence — so a transient burst-aligned
//     recovery sample cannot drive a premature restore. Counter is updated
//     once per timer tick (post-DUE) and resets to 0 on any unhealthy read
//     or on slow-mode entry.
//===========================================================================================
constexpr uint8_t DISCOVERY_INTERVAL_NORMAL = 2;   // seconds (heap recovery between bursts)
constexpr uint8_t DISCOVERY_INTERVAL_SLOW   = 10;  // seconds (heap pressure backoff)
constexpr uint8_t DRIP_RESTORE_K_TICKS      = 2;   // TASK-553: consecutive healthy ticks required to restore

void loopMQTTDiscovery()
{
  DECLARE_TIMER_SEC(timerDiscoveryDrip, DISCOVERY_INTERVAL_NORMAL, SKIP_MISSED_TICKS);
  static uint32_t modeEnteredMs = 0;  // millis() when current mode was entered; 0 = boot
  static uint8_t  consecutiveHealthyTicks = 0;  // TASK-553: K-ticks counter for restore decision
  sDripDueAtMs = timerDiscoveryDrip_due;  // expose due-time for dripDueWithinMs()

  if (!DUE(timerDiscoveryDrip)) return;

  // Tick-boundary K-ticks counter update: runs exactly once per timer tick.
  // Increments when freeHeap is comfortably above HEAP_LOW_THRESHOLD (deadband
  // restore threshold), resets on any unhealthy read. The restore decision
  // below requires this counter to reach DRIP_RESTORE_K_TICKS (TASK-553).
  if (ESP.getFreeHeap() >= HEAP_LOW_RESTORE_THRESHOLD) {
    if (consecutiveHealthyTicks < 0xFF) consecutiveHealthyTicks++;
  } else {
    consecutiveHealthyTicks = 0;
  }

  // Mode switch decision (per-tick). Entry trigger uses HEAP_LOW; restore
  // trigger uses the threshold-hysteresis + K-ticks predicate.
  bool heapPressure = (getHeapHealth() >= HEAP_LOW);
  bool canSwitch = (modeEnteredMs == 0) ||
                   ((millis() - modeEnteredMs) >= timerDiscoveryDrip_interval);
  if (heapPressure && timerDiscoveryDrip_interval != DISCOVERY_INTERVAL_SLOW * 1000UL && canSwitch) {
    CHANGE_INTERVAL_SEC(timerDiscoveryDrip, DISCOVERY_INTERVAL_SLOW, SKIP_MISSED_TICKS);
    state.heapdiag.iDripSlowModeCount++;
    modeEnteredMs = millis();
    consecutiveHealthyTicks = 0;  // restore needs fresh K healthy ticks (TASK-553)
    MQTTDebugTf(PSTR("[drip] slowed to %ds (heap pressure)\r\n"), DISCOVERY_INTERVAL_SLOW);
  } else if (!heapPressure
             && consecutiveHealthyTicks >= DRIP_RESTORE_K_TICKS
             && timerDiscoveryDrip_interval != DISCOVERY_INTERVAL_NORMAL * 1000UL
             && canSwitch) {
    CHANGE_INTERVAL_SEC(timerDiscoveryDrip, DISCOVERY_INTERVAL_NORMAL, SKIP_MISSED_TICKS);
    modeEnteredMs = millis();
    MQTTDebugTf(PSTR("[drip] restored to %ds (heap healthy)\r\n"), DISCOVERY_INTERVAL_NORMAL);
  }

  if (!settings.mqtt.bEnable) return;
  if (!state.mqtt.bConnected) return;
  if (ESP.getFreeHeap() < MQTT_DISCOVERY_HEAP_MIN) return;
  // Defer drip during Status-frame fanout AND for STATUS_BURST_COOLDOWN_MS afterwards.
  // Timer keeps running; next tick picks up as soon as the deferred window clears.
  // Track which of the two reasons triggered the skip for diagnostics.
  if (isStatusBurstActive()) {
    state.heapdiag.iDripActiveBurstSkipCount++;
    return;
  }
  if (isDripDeferred()) {
    state.heapdiag.iDripCooldownSkipCount++;
    return;
  }

  // Scan pending bitmap for the next set bit
  for (uint8_t group = 0; group < 8; group++) {
    if (MQTTautoCfgPendingMap[group] == 0) continue;
    for (uint8_t bit = 0; bit < 32; bit++) {
      if (!bitRead(MQTTautoCfgPendingMap[group], bit)) continue;

      uint8_t msgId = (group << 5) | bit;

      // Already published (e.g. by explicit doAutoConfigure while drip was pending)
      if (getMQTTConfigDone(msgId)) {
        bitClear(MQTTautoCfgPendingMap[group], bit);
        continue;  // check next pending bit in same call
      }

      // Dallas sensors use a separate path (configSensors)
      if (msgId == OTGWdallasdataid) {
        MQTTDebugTln(F("[drip] publishing Dallas sensor discovery"));
        configSensors();
        bitClear(MQTTautoCfgPendingMap[group], bit);
        return;  // one per tick
      }

      MQTTDebugTf(PSTR("[drip] publishing discovery for OT ID %d\r\n"), msgId);
      bool success = doAutoConfigureMsgid(msgId, dripDeviceInfoPending);
      if (success) {
        dripDeviceInfoPending = false;
        setMQTTConfigDone(msgId);
        bitClear(MQTTautoCfgPendingMap[group], bit);
        MQTTDebugTf(PSTR("[drip] OT ID %d published OK\r\n"), msgId);
        // TASK-3476 (GH #712): ID 6 is read around boot only, so its value went out before this
        // config existed in HA. Send it again once HA has created the entities.
        if (msgId == OT_RBPflags) scheduleRBPFlagsRepublish(5000);
      } else {
        // Leave pending bit set — next drip tick retries automatically.
        // Rate-limited by the drip timer itself (2s normal, 10s slow-mode under
        // heap pressure), so no busy-loop risk. Fixes the limbo where a failed
        // publish used to drop the msgid until an external markAllMQTTConfigPending
        // call arrived (TASK-348).
        MQTTDebugTf(PSTR("[drip] OT ID %d publish failed, retaining pending\r\n"), msgId);
      }
      return;  // one attempt per tick regardless of success
    }
  }

  // TASK-3577: nothing pending, so this tick may serve the one-time orphan cleanup.
  if (s0RemovalStep()) return;
  checkOrphanCleanupAutoStart();
  orphanCleanupStep();
}
//===========================================================================================
// Build a discovery context from the current MQTT state.
// Caller sets ctx.isFirstEntity as appropriate.
static HaDiscoveryContext buildDiscoveryContext(bool isFirst = false) {
  // configuration_url ("cu"): the IP, not the hostname, because <host>.local does not
  // resolve on every client (TASK-1378). Rebuilt per context, so a republish after an
  // IP change carries the new address.
  static char configUrl[24];  // "http://255.255.255.255/" = 23 + nul
  const IPAddress ip = WiFi.localIP();
  snprintf_P(configUrl, sizeof(configUrl), PSTR("http://%u.%u.%u.%u/"), ip[0], ip[1], ip[2], ip[3]);
  HaDiscoveryContext ctx;
  ctx.nodeId = NodeId;
  ctx.hostname = CSTR(settings.sHostname);
  ctx.version = _VERSION;
  ctx.mqttPubTopic = MQTTPubNamespace;
  ctx.mqttSubTopic = MQTTSubNamespace;
  ctx.haPrefix = CSTR(settings.mqtt.sHaprefix);
  ctx.configUrl = configUrl;
  ctx.isFirstEntity = isFirst;
  ctx.sourceSuffix = "";
  ctx.sourceName = "";
  ctx.sourceTopicSegment = "";
  ctx.forceUpdate = settings.mqtt.bHaForceUpdate;   // TASK-3222
  return ctx;
}

// ADR-070 supersedes ADR-068: under sibling-suffix shape the canonical
// entity coexists with the source variants without semantic duplication, so
// the base-entity suppression bitmap (msgIdHasAnySourceEntry) is removed.

void doAutoConfigure(){
  // Force-republish HA discovery configs by routing through the drip publisher.
  // Enqueues every ID; loopMQTTDiscovery() drains them one per timer tick so
  // handleOTGW() is not stalled by a single synchronous publish burst.
  if (!settings.mqtt.bEnable) return;
  markAllMQTTConfigPending();
}
//===========================================================================================
bool doAutoConfigureMsgid(byte OTid, bool isFirst)
{
  // Dallas sensors have their own discovery path
  if (OTid == OTGWdallasdataid) {
    configSensors();
    return true;
  }

  MQTTAutoConfigSessionLock sessionLock;
  if (!sessionLock.locked) return false;
  if (!settings.mqtt.bEnable) return false;
  if (!MQTTclient.connected()) return false;
  if (!isValidIP(MQTTbrokerIP)) return false;
  if (ESP.getFreeHeap() < MQTT_DISCOVERY_HEAP_MIN) return false;

  bool result = false;
  HaDiscoveryContext ctx = buildDiscoveryContext(isFirst);

  // Sensors
  uint16_t sIdx = readSensorIndex(OTid);
  if (sIdx != MQTT_HA_INDEX_NONE) {
    while (sIdx < MQTT_HA_SENSOR_COUNT) {
      MqttHaSensorCfg cfg = readSensorCfg(sIdx);
      if (cfg.id != OTid) break;
      if (cfg.flags & MQTT_HA_FLAG_ANY_SOURCE) {
        if (settings.mqtt.bSeparateSources) {
          if (expandAndStreamSensorSources(MQTTclient, cfg, ctx)) result = true;
        }
      } else {
        // ADR-070: base entity always emitted (ADR-068 suppression dropped).
        if (streamSensorDiscovery(MQTTclient, cfg, ctx)) result = true;
      }
      sIdx++;
      feedWatchDog();
    }
  }

  // Binary sensors
  uint16_t bIdx = readBinSensorIndex(OTid);
  if (bIdx != MQTT_HA_INDEX_NONE) {
    while (bIdx < MQTT_HA_BINSENSOR_COUNT) {
      MqttHaBinSensorCfg cfg = readBinSensorCfg(bIdx);
      if (cfg.id != OTid) break;
      if (streamBinarySensorDiscovery(MQTTclient, cfg, ctx)) result = true;
      bIdx++;
      feedWatchDog();
    }
  }

  // Climate (OT ID 0)
  if (OTid == 0) {
    if (streamClimateDiscovery(MQTTclient, 0, ctx)) result = true;
    if (streamClimateDiscovery(MQTTclient, 1, ctx)) result = true;
    // TASK-941 / GH #665 follow-up: standalone hvac_mode + hvac_action sensors,
    // grouped with the status-derived (OT ID 0) entities they reflect.
    if (streamHvacSensorDiscovery(MQTTclient, 0, ctx)) result = true;
    if (streamHvacSensorDiscovery(MQTTclient, 1, ctx)) result = true;
  }
  // Number (OT ID 27)
  if (OTid == 27) {
    if (streamNumberDiscovery(MQTTclient, ctx)) result = true;
  }

  // PIC control entities (pseudo-ID 251): resetgateway button + GPIO/LED selects.
  // Published unconditionally — like the other PIC pseudo-IDs (249/250) the entity
  // is always discovered; the data topics and set-commands are PIC-gated at their
  // source. Gating discovery on isPICEnabled() here would leave result=false on
  // PIC-less devices and make loopMQTTDiscovery() retry this ID every drip tick
  // forever (PR#576 review finding).
  //
  // All-or-nothing: the pending bit is cleared only when every one of the nine
  // configs published this tick. If any single publish fails (transient MQTT/heap),
  // result stays false so loopMQTTDiscovery() retains the pending bit and retries
  // the whole set next tick. The configs are retained idempotent publishes, so
  // re-publishing the ones that already succeeded is harmless.
  if (OTid == OTGWpiccontrolsid) {
    bool allOk = streamButtonDiscovery(MQTTclient, ctx);  // resetgateway button
    feedWatchDog();
    // gpioa/gpiob + leda-ledf function selects (idx 0-7)
    for (uint8_t i = 0; i <= 7; i++) {
      if (!streamSelectDiscovery(MQTTclient, i, ctx)) allOk = false;
      feedWatchDog();
    }
    if (allOk) result = true;
  }

  return result;
}


void sensorAutoConfigure(byte dataid, bool finishflag, const char *cfgSensorId = nullptr) {
  // Dallas temperature sensor discovery via streaming API.
  // cfgSensorId is the Dallas device address string (e.g. "28FF1234567890").
  if (getMQTTConfigDone(dataid) && finishflag) return;
  if (!cfgSensorId || cfgSensorId[0] == '\0') return;

  HaDiscoveryContext ctx = buildDiscoveryContext();
  bool success = streamDallasSensorDiscovery(MQTTclient, cfgSensorId, ctx);
  if (success) {
    MQTTDebugTf(PSTR("Dallas discovery sent for [%s]\r\n"), cfgSensorId);
    if (finishflag) setMQTTConfigDone(dataid);
  } else {
    MQTTDebugTf(PSTR("Dallas discovery failed for [%s]\r\n"), cfgSensorId);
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
