/* 
***************************************************************************  
**  Program  : MQTTstuff
**  Version  : v2.0.5-beta.13
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**      Modified version from (c) 2020 Willem Aandewiel
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.                                                            
***************************************************************************      
*/

#include <espMqttClient.h>          // bertmelis async MQTT client (ADR-123 Phase 2, TASK-865.7)
#include <ctype.h>
#include <pgmspace.h>
#include "OTGW-Core.h"              // Core OpenTherm data structures and functions
#include "MQTTstuff.h"              // Structured discovery data layer (enums, structs, streaming API)
#include "LoopStepWatch.h"          // TASK-1989: slowest loop step for the [loop-stall] line
#include "mqttBrokerAddress.h"      // decideMqttBrokerLookup() (TASK-1451)
#include "mqtt_discovery_verify.h"  // Discovery-verify state machine (TASK-363: separate TU)

// MQTT publish model (TASK-865.7 / ADR-123): espMqttClient frames every publish
// atomically — it copies (topic + payload) into its Outbox at publish() time,
// then drives the bytes onto the wire from loop(). There is no streaming
// beginPublish/write/endPublish API. Outbound publishes go through the single
// mqttPublishRaw() chokepoint; discovery payloads are buffered into a transient
// heap buffer first (~900 B worst case, trivial on the ESP32-S3). The old
// 128-byte ESP8266-only chunker is gone.

#define MQTTDebugTln(...) DEBUG_GATED(bMQTT, DBGREC_MQTT, DebugTlnX, __VA_ARGS__)
#define MQTTDebugln(...)  DEBUG_GATED(bMQTT, DBGREC_MQTT, DebuglnX, __VA_ARGS__)
#define MQTTDebugTf(...)  DEBUG_GATED(bMQTT, DBGREC_MQTT, DebugTfX, __VA_ARGS__)
#define MQTTDebugf(...)   DEBUG_GATED(bMQTT, DBGREC_MQTT, DebugfX, __VA_ARGS__)
#define MQTTDebugT(...)   DEBUG_GATED(bMQTT, DBGREC_MQTT, DebugTX, __VA_ARGS__)
#define MQTTDebug(...)    DEBUG_GATED(bMQTT, DBGREC_MQTT, DebugX, __VA_ARGS__)

void doAutoConfigure();
void setMQTTConfigPending(const uint8_t MSGid);
void markAllMQTTConfigPending();
void markSeenMQTTConfigPending();
void clearMQTTConfigPending();
void publishNonOTDiscoveryConfigs();
void loopMQTTDiscovery();
// ADR-106: topic-naming-mode cleanup helpers
void armTopicCleanupOnLegacyToggle(bool newUseLegacy);
void runTopicCleanupStep();
// TASK-648 Task 6: device-topology migration cleanup
static void armTopologyCleanup(bool staleIsLegacy);
static void runTopologyCleanupStep();
// TASK-1201: one-time clear of the duplicate thermostat_ discovery configs
static void runThermostatDupCleanupStep();
static void checkOrphanCleanupAutoStart();   // TASK-3582
static bool orphanCleanupStep();             // TASK-3582

// Declare some variables within global scope

static uint32_t   MQTTbrokerIP = 0;   // IPv4 as IPAddress stores it, 0 = none; a plain word: an IPAddress static takes 28 B
// The broker address as text, for the log lines only.
static const char *mqttBrokerIPText(char (&buf)[16]) {
  const IPAddress ip(MQTTbrokerIP);
  snprintf_P(buf, sizeof(buf), PSTR("%d.%d.%d.%d"), ip[0], ip[1], ip[2], ip[3]);
  return buf;
}
// The broker name MQTTbrokerIP was resolved for (TASK-1451): a held address is only reused for that name.
static char       MQTTbrokerResolvedFor[sizeof(settings.mqtt.sBroker)];
constexpr size_t  MQTT_ID_MAX_LEN = 96;
constexpr size_t  MQTT_NAMESPACE_MAX_LEN = 192;
constexpr size_t  MQTT_TOPIC_MAX_LEN = 200;
// Minimum free heap required before attempting a discovery publish.
// HA discovery (ADR-042: streaming JSON composer, no ArduinoJson) buffers one
// payload (~900 B worst case) into a transient heap allocation, so the guard is
// an absolute "last safety rail", not a performance throttle.
// MQTT_DISCOVERY_HEAP_MIN is board-defined in boards.h
// (ESP-abstraction Tier 3): 3000 on ESP8266 (WARNING-tier floor, ~80KB RAM
// total), 2048 on ESP32 (larger DRAM budget should not block discovery while
// tens of KB are still free).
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
// progressing). ESP8266 keeps a 2000ms cooldown: it fits comfortably between
// Status-frames (~3s cadence leaves ~1s of drip window per cycle) while still
// giving lwIP pbufs from the just-finished burst time to drain before the next
// heap allocation. ESP32 can drain the same burst with much more headroom, so
// it uses a shorter cooldown to avoid counting ordinary discovery progress as
// "pressure" when free heap is still tens of KB.
//
// Timeout safety: if endStatusBurst() is never reached (exception path),
// isStatusBurstActive() auto-clears after STATUS_BURST_TIMEOUT_MS.
static bool            statusBurstActive     = false;
static unsigned long   statusBurstStartMs    = 0;
static uint16_t        statusBurstPublishCount = 0;
static unsigned long   burstCooldownUntilMs  = 0;
static uint32_t        sDripDueAtMs          = 0;   // updated by loopMQTTDiscovery(); read by dripDueWithinMs()
static bool            dripDeviceInfoPending = false; // true after markAllMQTTConfigPending(); first drip entity carries full device block
static DiscoveryDripCursor sDripCursor;             // TASK-1699: drip position inside one OT id (one config per tick)
// ADR-140: single-device topology. The per-device identifier machinery from
// TASK-648 (g_haDeviceIntroduced[], HaDeviceMetaBufs, g_haDeviceMeta[],
// kHaDeviceSuffixes[]) is gone — there is one HA device (bare nodeId), the full
// block rides the first entity (dripDeviceInfoPending -> ctx.isFirstEntity), and
// per-group identity is expressed via the entity source prefix in
// MQTTHaDiscovery.cpp (haSourcePrefix/haSourceNamePrefix), not a device suffix.
constexpr unsigned long STATUS_BURST_TIMEOUT_MS  = 500;
// STATUS_BURST_COOLDOWN_MS is board-defined in boards.h (ESP-abstraction Tier 3,
// ADR-088): 2000 on ESP8266 (TASK-353: stays under the ~3s Status cadence so the
// drip gets a window per cycle), 250 on ESP32 (more heap headroom to drain a
// burst). Bound enforced by check_status_burst_cooldown_bound in evaluate.py.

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
  // TASK-1699: the drip ticks every second; without pending discovery a tick publishes nothing, so it defers no one.
  bool pending = false;
  for (uint8_t g = 0; g < 8 && !pending; g++) pending = (MQTTautoCfgPendingMap[g] != 0);
  if (!pending) return false;
  long timeLeft = (long)(sDripDueAtMs - millis());
  return timeLeft <= (long)windowMs;
}

static bool isDripDeferred() {
  if (isStatusBurstActive()) return true;
  // Post-burst cooldown window still open?
  // Unsigned and bounded: the end lies at most one cooldown ahead. A signed difference took an end of more than 24.8 days
  // ago for a coming one and held the drip (TASK-3786).
  const uint32_t ahead = (uint32_t)(burstCooldownUntilMs - millis());
  return burstCooldownUntilMs != 0 && ahead != 0 && ahead <= STATUS_BURST_COOLDOWN_MS;
}

// MQTT auto-discovery verification implementation lives below the MQTTclient +
// NodeId static declarations (search for "MQTT auto-discovery verification (ADR-062").

// espMqttClient instance (TASK-865.7 / ADR-123 Phase 2). UseInternalTask::NO is
// load-bearing: the no-arg / (priority,core) ctors would spawn an internal
// FreeRTOS task that fires onConnect/onMessage off the main loop, detonating
// every static-buffer + re-entrancy assumption in this single-threaded
// firmware. With NO, the engine is pumped only by our explicit MQTTclient.loop()
// from handleMQTT() (and prepareForReboot's drain), so callbacks run on the
// same cooperative loop as the rest of doBackgroundTasks(). If MQTT later moves
// to its own task (seq9/10/11), that task becomes the sole loop() pumper and
// the re-entrancy contract must be re-evaluated there.
// ClientSync owns its own TCP socket, so the old WiFiClient injection is gone.
static espMqttClient MQTTclient(espMqttClientTypes::UseInternalTask::NO);
uint16_t mqttQueueNow() { const size_t n = MQTTclient.queueSize(); return n > 0xFFFF ? 0xFFFF : (uint16_t)n; }

// onConnect/onDisconnect handlers (defined below) need a forward declaration so
// they can be wired with onConnect()/onDisconnect() in startMQTT().
static void onMqttConnect(bool sessionPresent);
static void mqttRetryPendingSubscribes();   // TASK-1778: defined next to onMqttConnect()
static void onMqttDisconnect(espMqttClientTypes::DisconnectReason reason);
static void onMqttMessage(const espMqttClientTypes::MessageProperties& properties,
                          const char* topic, const uint8_t* payload,
                          size_t len, size_t index, size_t total);

// Thin wrapper around the espMqttClient async connect. Kept as the only call
// site so the engine has a single, named entry point for "begin connecting"
// (and so the synchronous PubSubClient-style connect(clientId, ...) signature
// never reappears in application code). Returns the library's queued-bool.
static inline bool mqttBeginConnect() { return MQTTclient.connect(); }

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
// TASK-3582 (1.x TASK-3577): a verify that finds configs missing re-announces only the bus-seen IDs.
void        verifyAccessorMarkSeenMQTTConfigPending()          { markSeenMQTTConfigPending(); }

// TASK-865.8: the verify window no longer resizes the RX buffer. espMqttClient
// has no settable RX buffer: EMC_RX_BUFFER_SIZE is a fixed 1440 bytes,
// comfortably above the ~900 B worst-case retained discovery config, and the
// verify filter inspects only the topic name. The setBufferSize/restore
// accessors the PubSubClient grow/shrink dance needed are therefore gone.
bool        verifyAccessorMqttSubscribe(const char *topic) {
  return MQTTclient.subscribe(topic, 0) != 0;   // packetId 0 == not queued
}
bool        verifyAccessorMqttUnsubscribe(const char *topic) {
  return MQTTclient.unsubscribe(topic) != 0;
}

// Logging bridge: accept a pre-formatted RAM string and dispatch through
// the usual DebugTln helper so the telnet BOL prefix is preserved.
// The verify TU pre-formats with snprintf_P because it cannot include
// Debug.h (ODR violation on function bodies defined there).
void verifyAccessorLogLine(const char* ramMessage) {
  if (ramMessage != nullptr) DebugTln(ramMessage);
}

// ---------------------------------------------------------------------------
// mqttPublishRaw -- the single MQTT publish chokepoint (TASK-865.7 / ADR-123).
// Declared in MQTTstuff.h. Every outbound publish in the firmware funnels here.
//
// espMqttClient frames the publish atomically: publish() copies topic+payload
// into its Outbox (see Packets/Packet.cpp memcpy) and queues it, so the caller's
// payload buffer can be freed the instant this returns — no streaming, no
// truncated-packet desync window (the TASK-770 disconnect-on-short-write guard
// is therefore obsolete). QoS 0 (fire-and-forget, matches the old behaviour).
// Returns true when the publish was queued (packetId != 0). packetId 0 means
// the client was not connected or the Outbox was out of memory.
//
// TASK-3703: without PSRAM a publish also needs room. The measure is the total free heap plus a block that holds this packet, not
// one large block: that block can stay at 7668-8180 B for a whole boot with 30 kB free. The floor is one REST request (14336,
// REST_RMAX in restGateDiag.h), the critical heap line (3072, HEAP_CRITICAL_THRESHOLD) and one full TCP send buffer of the broker
// connection (4 segments of about 1600 B). SUBSCRIBE, PINGREQ and the acks do not pass here: only EMC_MIN_FREE_MEMORY
// (platformio.ini) holds them. With PSRAM nothing changes: the client measures the PSRAM block there.
// The retained "online" status needs only the block: without it Home Assistant shows every entity as unavailable.
// Every refusal while the client is connected counts in hd_mqtt_drops, also one by the library.
// mqttHasRoom() is the one place that decides; the discovery drip asks it before it composes a config (discoveryCanPublishNow()).
// ---------------------------------------------------------------------------
static bool mqttHasRoom(uint32_t need, bool isStatus) {
  constexpr uint32_t PUBLISH_FREE_FLOOR = 14336U + 3072U + 4U * 1600U;   // 23808 B, see above
  constexpr uint32_t PUBLISH_BLOCK_ROOM = 512U;                          // header, allocator and the outbox node
  if (platformHasPsram()) return true;
  // The library refuses every publish while the largest block is below EMC_MIN_FREE_MEMORY (Packet::_allocate()), so do not say yes there.
  return (isStatus || platformFreeHeap() >= PUBLISH_FREE_FLOOR + need)
      && platformMaxFreeBlock() >= std::max<uint32_t>(need + PUBLISH_BLOCK_ROOM, EMC_MIN_FREE_MEMORY);
}

bool mqttPublishRaw(const char* topic, const uint8_t* payload, size_t len, bool retain) {
  if (!isUplinkUp()) return false;   // TASK-3617: no PUBLISH into the outbox while the link is down
  const bool isStatus = (topic == MQTTPubNamespace);                     // publishBirthOnline() is its only caller here
  if (!mqttHasRoom((uint32_t)(strlen(topic) + len), isStatus)) {
    if (MQTTclient.connected()) state.heapdiag.iMqttDropsTotal++;
    return false;
  }
  uint16_t packetId = MQTTclient.publish(topic, /*qos=*/0, retain, payload, len);
  if (packetId == 0 && MQTTclient.connected()) state.heapdiag.iMqttDropsTotal++;
  feedWatchDog();
  return packetId != 0;
}

// Cross-TU connected accessor (TASK-865.7). MQTTHaDiscovery.cpp cannot see the
// file-static MQTTclient, so it tests link state through this narrow bridge.
bool mqttIsConnected() {
  return isUplinkUp() && MQTTclient.connected();   // TASK-3617: callers skip their compose + malloc while the link is down
}

// ADR-403 (TASK-2038): can a value of ordinary size go out over MQTT now? For the rule that restarts a gateway with a dead web page. The
// same conditions as sendMQTTData(), but not through canPublishMQTT(): that counts a dropped value at every call.
bool mqttCanSend() {
  return settings.mqtt.bEnable && mqttIsConnected() && getHeapHealth() != HEAP_CRITICAL && mqttHasRoom(256, false);
}

// ---------------------------------------------------------------------------
// The streaming JSON helpers, compose functions, topic builders, and the
// public streamXxxDiscovery() API live in MQTTHaDiscovery.cpp to avoid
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
const char s_cmd_outside_temp[] PROGMEM = "outside_temp";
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
const char s_cmd_resetgateway[] PROGMEM = "resetgateway";

// ADR-096: subtopic names "thermostat" and "boiler" are inlined into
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
  {   s_cmd_outside_temp, s_otgw_OT, s_temp },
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
  if (!MQTTclient.connected()) return;
  // TASK-1780: with UseInternalTask::NO only loop() sends, and the reboot path restarts without one.
  // A clean DISCONNECT suppresses the will, so publish the retained "offline" first; disconnect()
  // queues the DISCONNECT once the outbox is empty. Pump until disconnected, at most 500 ms.
  MQTTclient.publish(MQTTPubNamespace, 0, true, "offline");
  MQTTclient.disconnect();
  const uint32_t t0 = millis();
  while (!MQTTclient.disconnected() && (millis() - t0) < 500) {
    MQTTclient.loop();
    delay(1);
  }
}

// TASK-3617: the link dropped. With UseInternalTask::NO only handleMQTT() pumps the client, and it sits behind the
// network gate, so without this the session would stay State::connected and keep taking PUBLISH packets into
// its outbox for the whole outage. disconnect(true) moves it to disconnectingTcp1 at once, after which publish()
// refuses (MqttClient.cpp, publish: _state != State::connected); the two loop() passes stop the transport and,
// once it reports closed, clear the queue and fire onMqttDisconnect. No DISCONNECT packet: the link is gone, the
// broker publishes the will. The reconnect stays with startMQTT() (WIFI_RECONNECTED) or the INIT state.
void mqttStopOnLinkLoss() {
  state.mqtt.bConnected = false;
  if (MQTTclient.disconnected()) return;
  MQTTclient.disconnect(true);
  MQTTclient.loop();
  MQTTclient.loop();
  stateMQTT = MQTT_STATE_INIT;
}

//===========================================================================================
void startMQTT()
{
  if (!settings.mqtt.bEnable) return;

  // Wire the async event callbacks once. espMqttClient keeps a single callback
  // (EMC_MULTIPLE_CALLBACKS off), so re-registering on every startMQTT() just
  // overwrites the same slot — idempotent and cheap.
  MQTTclient.onConnect(onMqttConnect);
  MQTTclient.onDisconnect(onMqttDisconnect);
  MQTTclient.onMessage(onMqttMessage);

  stateMQTT = MQTT_STATE_INIT;
  // Rebuild namespaces (also needed when top-topic changes).
  strlcpy(NodeId, CSTR(settings.mqtt.sUniqueid), sizeof(NodeId));
  buildNamespace(MQTTPubNamespace, sizeof(MQTTPubNamespace), CSTR(settings.mqtt.sTopTopic), "value", NodeId);
  buildNamespace(MQTTSubNamespace, sizeof(MQTTSubNamespace), CSTR(settings.mqtt.sTopTopic), "set", NodeId);
  // Fresh start: clear done/pending bitmaps, then queue only non-OT configs.
  // OT ID configs publish JIT as each MsgID is received on the bus (ADR-100).
  clearMQTTConfigDone();
  clearMQTTConfigPending();
  publishNonOTDiscoveryConfigs();
  handleMQTT(); //initialize the MQTT statemachine
}

bool bHAcycle = false;

// ===========================================================================
// SAT MQTT sub-command dispatch table (ADR-078)
// ===========================================================================
// Replaces the 76-branch chained strcasecmp_P that used to live inline inside
// handleMQTTcallback. Each entry is either a handler delegate (for commands
// whose payload needs typed parsing) or a setting-key passthrough (for
// commands that just forward the payload to updateSetting). Sub-token commands
// (sat/area/<idx>, sat/zone/<idx>/<cmd>) stay outside the table as special
// cases because they consume additional topic segments. See ADR-078 for the
// rationale + the kV2Routes[] precedent this mirrors.

// --- Adapters: wrap bool-returning and no-arg handlers into the uniform
// void(const char*) signature expected by the dispatch table. ---
static void _satTargetTempCmd(const char* v)     { satHandleTargetTemp(v); }
// TASK-1979 / ADR-248: the HA thermostat card's target. While SAT owns the control setpoint (ADR-179) the value is
// SAT's target (satHandleTargetTemp also selects a matching preset); otherwise it is today's TT= command. The card
// sends a bare number, so the payload is validated here before TT= is built.
static bool _mqttMsgRetained = false;   // the message being handled is retained (set in the MQTT callback, before the dispatch)
static void _satClimateTargetCmd(const char* v) {
  if (!v || !*v) return;
  if (satOwnsControlSetpoint()) { satHandleTargetTemp(v); return; }
  if (_mqttMsgRetained && settings.sat.iConfirmTimeoutMin != 0) {   // ADR-439: an old target of a dead controller is not for the thermostat
    satNarrate_P(PSTR("Target for the thermostat refused: a retained message does not count while the confirmation timeout is on"));
    return;
  }
  char* endp = nullptr;
  const float t = strtof(v, &endp);
  if (endp == v || *endp != '\0' || !isfinite(t)) {
    DebugTf(PSTR("MQTT sat/climate_target ignored, not a number [%s]\r\n"), v);
    return;
  }
  char cmd[24];
  const int n = snprintf_P(cmd, sizeof(cmd), PSTR("TT=%s"), v);
  if (n < 0 || (size_t)n >= sizeof(cmd)) {
    DebugTf(PSTR("MQTT sat/climate_target ignored, payload too long\r\n"));
    return;
  }
  if (addCommandToQueue(cmd, n, true) == CmdQueueResult::Dropped) {
    DebugTf(PSTR("MQTT sat/climate_target [%s] dropped (refused or queue full)\r\n"), cmd);
  }
}
// ADR-439: with a confirmation timeout a retained message is no new act. It comes back at each reconnect, also when the controller is dead. Not in
// satHandleEnabled(): REST uses that too, and _mqttMsgRetained keeps the mark of the last MQTT message.
static void _satEnabledCmd(const char* v)
{
  if (_mqttMsgRetained && settings.sat.iConfirmTimeoutMin != 0 && v && EVALBOOLEAN(v)) {
    satNarrate_P(PSTR("Switch-on refused: a retained message does not count while the confirmation timeout is on"));
    return;
  }
  satHandleEnabled(v);
}
static void _satExtTempCmd(const char* v)        { satHandleExternalTemp(v, _mqttMsgRetained); }
// ADR-439: the outside controller still decides. A retained message comes back at each reconnect, also when the controller is dead.
static void _satConfirmCmd(const char* v)
{
  if (_mqttMsgRetained) { satNarrate_P(PSTR("Confirmation refused: a retained message does not count")); return; }
  if (!v || strcmp_P(v, PSTR("1")) != 0) { DebugTln(F("MQTT sat/confirm ignored, the payload is not 1")); return; }
  if (!satConfirmReceived()) DebugTln(F("MQTT sat/confirm ignored, SATenabled is off"));
}
static void _satExtOutdoorCmd(const char* v)     { satHandleExternalOutdoor(v); }
static void _satPvSurplusCmd(const char* v)      { satHandlePvSurplus(v); }                  // TASK-640
static void _satSunElevationCmd(const char* v)   { satHandleSunElevation(v); }

// TASK-3016: weather location over MQTT. The whole payload must be one finite number inside the range; anything else is ignored
// (the REST path clamps instead, settingStuff.ino SATweatherlat/lon). A clamped 95 would store a wrong place.
static void _satSetCoordinate(const char* v, const char* key, float lo, float hi) {
  if (!v || !*v) return;
  char* endp = nullptr;
  float f = strtof(v, &endp);
  if (endp == v || *endp != '\0' || !isfinite(f) || f < lo || f > hi) {
    // no value in the line: it is the location the owner typed, and the debug text goes into the remote telemetry stream (ADR-302)
    DebugTf(PSTR("MQTT: %s ignored, not one number in %.0f..%.0f\r\n"), key, lo, hi);
    return;
  }
  updateSetting(key, v);
}
static void _satWeatherLatCmd(const char* v)     { _satSetCoordinate(v, "SATweatherlat", -90.0f, 90.0f); }
static void _satWeatherLonCmd(const char* v)     { _satSetCoordinate(v, "SATweatherlon", -180.0f, 180.0f); }

static void _satResetIntegralCmd(const char* v)  { (void)v; satResetControlState(); }
static void _satFlushCmd(const char* v) {
  (void)v;
  satFlushShortLivedData();
  MQTTDebugln(F("SAT: flushed short-lived data via MQTT"));
}

static void _satWindowCmd(const char* v) {
  bool isOpen = (strcasecmp_P(v, PSTR("open")) == 0 ||
                 strcasecmp_P(v, PSTR("1"))    == 0 ||
                 strcasecmp_P(v, PSTR("ON"))   == 0);
  satHandleWindow(isOpen);
}

static void _satValvesOpenCmd(const char* v) {
  state.sat.bValvesOpen = (strcasecmp_P(v, PSTR("true")) == 0 ||
                           strcmp_P   (v, PSTR("1"))    == 0 ||
                           strcasecmp_P(v, PSTR("open")) == 0);
  DebugTf(PSTR("SAT: valves_open = %s\r\n"), state.sat.bValvesOpen ? "true" : "false");
}

typedef void (*SatMqttHandler)(const char*);

struct SatMqttCmdEntry {
  const char*    cmd;         // command token (lower-case). Compared with strcasecmp.
  const char*    settingKey;  // NULL when handler is used
  SatMqttHandler handler;     // NULL when settingKey is used
};

// Dispatch table. Terminated by a { nullptr, nullptr, nullptr } sentinel,
// same convention as kV2Routes[] in restAPI.ino. Placed in PROGMEM so the
// ~960 B of struct entries lives in flash, not DRAM. The string literals
// reachable via cmd/settingKey remain in their default placement (rodata
// .str pools, which the ESP8266 linker script maps to .irom0.text). Read
// each row with memcpy_P in the dispatch loop below.
static const SatMqttCmdEntry kSatMqttCmds[] PROGMEM = {
  // --- Typed handlers (payload parsing lives in the handler) ---
  { "target",                 nullptr,                _satTargetTempCmd },
  { "climate_target",         nullptr,                _satClimateTargetCmd },   // TASK-1979 / ADR-248
  { "indoor_temp",            nullptr,                _satExtTempCmd },
  { "outdoor_temp",           nullptr,                _satExtOutdoorCmd },
  // TASK-640: PV-surplus boost. set/<nodeId>/sat/pv_surplus_w (watts),
  //                              set/<nodeId>/sat/pv_boost_enabled (0/1).
  // pv_boost_enabled is a stored setting: it goes through updateSetting() like the other
  // switches, so it survives a reboot; that branch also clears a running boost on disable (TASK-1459).
  { "pv_surplus_w",           nullptr,                _satPvSurplusCmd },
  { "pv_boost_enabled",       "SATpvboostenabled",    nullptr },
  { "enabled",                nullptr,                _satEnabledCmd },   // ADR-439
  { "control_mode",           nullptr,                satHandleControlMode },
  { "preset",                 nullptr,                satHandlePreset },
  { "heating_mode",           nullptr,                satHandleHeatingMode },
  { "sun_elevation",          nullptr,                _satSunElevationCmd },
  { "window",                 nullptr,                _satWindowCmd },
  { "valves_open",            nullptr,                _satValvesOpenCmd },
  { "reset_integral",         nullptr,                _satResetIntegralCmd },
  { "flush",                  nullptr,                _satFlushCmd },
  { "confirm",                nullptr,                _satConfirmCmd },   // ADR-439

  // --- Direct setting-key passthrough ---
  { "pwm_switch_margin",      "SATpwmswitchmargin",   nullptr },   // TASK-1888
  { "heating_system",         "SATsystem",            nullptr },
  { "room_source",            "SATroomsource",        nullptr },   // TASK-3011: set/<node>/sat/room_source auto|thermostat|external|ble|areas
  { "manufacturer",           "SATmanufacturer",      nullptr },
  { "max_modulation",         "SATmaxmodulation",     nullptr },
  { "dhw_setpoint",           "SATdhwsetpoint",       nullptr },
  { "max_setpoint",           "SATmaxsetpoint",       nullptr }, // TASK-1373: user Max flow setpoint (MaxTSet), 0 = not chosen
  { "min_start_setpoint",     "SATminstartsetpoint",  nullptr }, // TASK-3269 (entry 561): minimum start setpoint, 10-80, default 22
  { "dhw_enabled",            "SATdhwenabled",        nullptr },
  { "dhw_enable",             "SATdhwenable",         nullptr }, // TASK-516: master DHW enable (HW= command, gated on MsgID 3 HB3)
  { "interval",               "SATinterval",          nullptr },
  { "push_setpoint",          "SATpushsetpoint",      nullptr },
  { "flame_off_offset",       "SATflameoffset",       nullptr },
  { "overshoot_protection",   "SATovershootprotection", nullptr },
  { "follow_thermostat",      "SATfollowthermostat",  nullptr },
  { "curve_self_tune",        "SATcurveselftune",     nullptr },  // TASK-1525
  { "fireplace_mode",         "SATfireplace",         nullptr },  // TASK-1374 (entry 49)
  { "mqtt_fallback",          "SATmqttfallback",      nullptr },  // TASK-1345
  { "external_temp",          "SATexternaltemp",      nullptr },  // TASK-1284: use the MQTT/REST indoor temp (indoor_temp) as the room source
  { "flow_offset",            "SATflowoffset",        nullptr },
  { "summer_simmer",          "SATsummersimmer",      nullptr },
  { "summer_threshold",       "SATsummerthreshold",   nullptr },
  { "summer_min_hours",       "SATsummerminhours",    nullptr },
  { "simulation",             "SATsimulation",        nullptr },
  { "ble_enable",             "SATbleenable",         nullptr },
  { "ble_failover",           "SATblefailover",       nullptr },
  { "ble_mac",                "SATblemac",            nullptr },
  { "ble_interval",           "SATbleinterval",       nullptr },
  { "preset_sync",            "SATpresetsync",        nullptr },
  { "preset_sync_topic",      "SATpresetsynctopic",   nullptr },
  { "multi_area",             "SATmultiarea",         nullptr },
  { "multi_area_count",       "SATmultiareacount",    nullptr },
  { "heating_curve_coeff",    "SATcoefficient",       nullptr },  // TASK-1485: was "heating_curve"
  { "mod_sup_delay",          "SATmodsupdelay",       nullptr },
  { "mod_sup_offset",         "SATmodsupoffset",      nullptr },
  { "boiler_capacity",        "SATboilercapacity",    nullptr },
  { "dhw_capacity",           "SATdhwcapacity",       nullptr },
  { "boiler_min_power",       "SATboilerminpower",    nullptr },  // TASK-3730: kW, 0 = unknown
  { "target_temp_step",       "SATtempstep",          nullptr },
  { "min_pressure",           "SATminpressure",       nullptr },
  { "max_pressure",           "SATmaxpressure",       nullptr },
  { "max_pressure_drop",      "SATmaxpressdrop",      nullptr },
  { "preset_comfort",         "SATpresetcomfort",     nullptr },
  { "preset_eco",             "SATpreseteco",         nullptr },
  { "preset_away",            "SATpresetaway",        nullptr },
  { "preset_sleep",           "SATpresetsleep",       nullptr },
  { "preset_activity",        "SATpresetactivity",    nullptr },
  { "preset_home",            "SATpresethome",        nullptr },
  { "solar_gain",             "SATsolargain",         nullptr },
  { "window_detection",       "SATwindowdetect",      nullptr },
  { "sensor_max_age",         "SATsensormaxage",      nullptr },
  { "error_monitoring",       "SATerrormon",          nullptr },
  { "cycles_per_hour",        "SATcyclesperhour",     nullptr },
  { "after_stop",             "SATafterstop",         nullptr },   // TASK-3738: 0 = PWM, 1 = continuous
  { "valve_offset",           "SATvalveoffset",       nullptr },
  { "solar_freeze_integral",  "SATsolarfreezeint",    nullptr },
  { "zone_count",             "SATzonecount",         nullptr },
  { "weather_lat",            nullptr,                _satWeatherLatCmd },   // TASK-3016
  { "weather_lon",            nullptr,                _satWeatherLonCmd },   // TASK-3016
  { "zone_timeout_s",         "SATzonetimeout",       nullptr },
  { "solar_min_elevation",    "SATsolarminelev",      nullptr },
  { "flush_threshold_h",      "SATflushtreshold",     nullptr },
  // TASK-640: PV-surplus boost settings (numeric set-commands).
  { "pv_boost_threshold_w",      "SATpvboostthresholdw",   nullptr },
  { "pv_boost_hold_s",           "SATpvboostholds",        nullptr },
  { "pv_boost_delta_c",          "SATpvboostdeltac",       nullptr },
  { "pv_boost_max_indoor_c",     "SATpvboostmaxindoorc",   nullptr },
  { "pv_boost_max_duration_min", "SATpvboostmaxdurationmin", nullptr },
  { "pv_surplus_max_age",        "SATpvsurplusmaxage",     nullptr },   // TASK-3771

  { nullptr, nullptr, nullptr } // sentinel
};

// The setting behind a sub-command name ("flow_offset" -> "SATflowoffset"), or nullptr when the name is unknown or has its own
// handler. POST /api/v2/sat/settings/<name> uses the same names (TASK-3733).
static const char* satMqttSettingKey(const char* cmd) {
  for (size_t i = 0; ; i++) {
    SatMqttCmdEntry e;
    memcpy_P(&e, &kSatMqttCmds[i], sizeof(SatMqttCmdEntry));
    if (e.cmd == nullptr) return nullptr;  // sentinel
    if (strcasecmp(cmd, e.cmd) == 0) return e.settingKey;
  }
}

// Returns true when the sub-command was found in the table and dispatched.
// kSatMqttCmds is PROGMEM; copy each row into a stack-local before reading
// its fields (the pointer values inside the row point at .rodata-string-pool
// content which is itself in flash; once memcpy'd to RAM they can be passed
// to strcasecmp / updateSetting like any normal const char*).
static bool dispatchSatMqttCmd(const char* cmd, const char* payload) {
  for (size_t i = 0; ; i++) {
    SatMqttCmdEntry e;
    memcpy_P(&e, &kSatMqttCmds[i], sizeof(SatMqttCmdEntry));
    if (e.cmd == nullptr) break;  // sentinel
    if (strcasecmp(cmd, e.cmd) == 0) {
      if (e.handler) {
        e.handler(payload);
      } else if (e.settingKey) {
        updateSetting(e.settingKey, payload);
      }
      return true;
    }
  }
  return false;
}

// TASK-3808: true when the whole message is one number (white space around it is allowed). atof() made 0 of "unavailable", and 0 C
// then went to the boiler as the room temperature or the room setpoint.
static bool mqttPayloadNumber(const char* text, float& number) {
  char* end = nullptr;
  number = strtof(text, &end);
  if (end == text || !isfinite(number)) return false;
  while (isspace((unsigned char)*end)) end++;
  return *end == '\0';
}

// handles MQTT subscribe incoming stuff
static void handleMQTTcallback(char* topic, byte* payload, unsigned int length, bool retained) {

  if (state.debug.bMQTT) {
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryMute(true);    // telnet only: a message that passes the early returns below is recorded as one EV_MQTT_IN event (a location at 0.1 degree, a sun elevation as set, ADR-302); one that returns early is not recorded
#endif
    DebugT(F("Message arrived on topic [")); Debug(topic); Debug(F("] = ["));
    for (unsigned int i = 0; i < length; i++) {
      Debug((char)payload[i]);
    }
    Debug(F("] (")); Debug(length); Debug(F(")")); Debugln(); DebugFlush();
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryMute(false);
#endif
  }

  // TASK-410 / ADR-084: catch retained payloads on the six deprecated OT-bus
  // topics before they reach the normal set/* dispatcher. The helper clears
  // the retained entry on the broker and unsubscribes for that specific topic.
  // Payload content is ignored: the mere arrival of the message is the trigger.
  if (mqttV2MigrationHandleIfDeprecated(topic)) return;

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


#if HAS_REMOTE_TELEMETRY
  remoteTelemetryEvMqttIn(topic, msgPayload, strlen(msgPayload));   // TASK-1473
#endif

  if (strcasecmp_P(topic, PSTR("homeassistant/status")) == 0) {
    //incoming message on status, detect going down
    // ADR-174: bHAcycle is armed ONLY by an observed "offline". HA's birth message may be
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
      // gates so every tracked value re-publishes as first-seen (ADR-174, supersedes ADR-100).
      // Paced by OT bus arrival, not a synchronous flood. Discovery is deliberately untouched.
      requestMQTTRepublishAll();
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
        // --- SAT MQTT commands: set/<nodeId>/sat/<sub-command> ---
        if (strcasecmp_P(topicToken, PSTR("sat")) == 0) {
          // F6 (TASK-876): must hold the longest kSatMqttCmds token + NUL. The
          // longest is "pv_boost_max_duration_min" at 25 chars (TASK-640); the
          // old 24-byte buffer truncated it to "pv_boost_max_duration_m" so it
          // never matched the dispatch table and was silently dropped. The
          // static_assert ties the buffer to the actual longest literal token
          // (sizeof(literal) == length+1, compile-time) so a longer future
          // command fails the build instead of silently truncating.
          char satSubCmd[32];
          static_assert(sizeof("pv_boost_max_duration_min") <= sizeof(satSubCmd),
                        "satSubCmd too small for the longest kSatMqttCmds token");
          if (readMQTTTopicToken(topicCursor, satSubCmd, sizeof(satSubCmd))) {
#if HAS_REMOTE_TELEMETRY
            remoteTelemetryMute(true);    // telnet only: the EV_MQTT_IN event of this command holds it, a location at 0.1 degree, a sun elevation as set (ADR-302)
#endif
            MQTTDebugTf(PSTR("MQTT SAT cmd: %s [%s]\r\n"), satSubCmd, msgPayload);
#if HAS_REMOTE_TELEMETRY
            remoteTelemetryMute(false);
#endif
            // ADR-078 dispatch. Sub-token commands (area, zone) cannot fit the
            // uniform (cmd, payload) table because they consume additional
            // topic segments, so they stay as special cases before the table scan.
            if (strcasecmp_P(satSubCmd, PSTR("area")) == 0) {
              char areaIdx[4];
              if (readMQTTTopicToken(topicCursor, areaIdx, sizeof(areaIdx))) {
                int idx = atoi(areaIdx);
                if (idx >= 0 && idx < 4) {
                  satHandleAreaTemp((uint8_t)idx, msgPayload);
                } else {
                  MQTTDebugTf(PSTR("SAT: area index out of range [%s]\r\n"), areaIdx);
                }
              }
            } else if (strcasecmp_P(satSubCmd, PSTR("zone")) == 0) {
              char zoneIdx[4];
              if (readMQTTTopicToken(topicCursor, zoneIdx, sizeof(zoneIdx))) {
                int zn = atoi(zoneIdx);
                char zoneCmd[16];
                if (readMQTTTopicToken(topicCursor, zoneCmd, sizeof(zoneCmd))) {
                  if (strcasecmp_P(zoneCmd, PSTR("room_temp")) == 0) {
                    satHandleZoneRoomTemp((uint8_t)zn, msgPayload);
                  } else if (strcasecmp_P(zoneCmd, PSTR("setpoint")) == 0) {
                    satHandleZoneSetpoint((uint8_t)zn, msgPayload);
                  } else {
                    MQTTDebugTf(PSTR("SAT zone: unknown cmd [%s]\r\n"), zoneCmd);
                  }
                }
              }
            } else if (!dispatchSatMqttCmd(satSubCmd, msgPayload)) {
              MQTTDebugTf(PSTR("SAT: unknown sub-command [%s]\r\n"), satSubCmd);
            }
          } else {
            MQTTDebugTln(F("MQTT SAT: missing sub-command"));
          }
          return;
        }
        // --- OTGW32 OT-direct MQTT commands: set/<nodeId>/otgw32/<sub-command> ---
        if (strcasecmp_P(topicToken, PSTR("otgw32")) == 0) {
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
          // Reject otgw32 commands when the OT-direct hardware is not active.
          if (isOTDirectEnabled()) {
            char otgw32Cmd[20];
            if (readMQTTTopicToken(topicCursor, otgw32Cmd, sizeof(otgw32Cmd))) {
              MQTTDebugTf(PSTR("MQTT OTGW32 cmd: %s [%s]\r\n"), otgw32Cmd, msgPayload);
              const bool isRoomTemp = strcasecmp_P(otgw32Cmd, PSTR("room_temp")) == 0;
              float val = 0.0f;
              if (!isRoomTemp && strcasecmp_P(otgw32Cmd, PSTR("room_setpoint")) != 0) {
                MQTTDebugTf(PSTR("OTGW32: unknown sub-command [%s]\r\n"), otgw32Cmd);
              } else if (isRoomTemp && retained) {   // the broker hands it out after every reconnect and does not say how old it is (TASK-3771)
                MQTTDebugTln(F("OTGW32: room_temp ignored, the message is retained"));
              } else if (!mqttPayloadNumber(msgPayload, val)) {
                MQTTDebugTf(PSTR("OTGW32: %s ignored, not one number\r\n"), otgw32Cmd);
              } else if (isRoomTemp) {
                otdMqttSetRoomTemp(val);
              } else if (satOwnsControlSetpoint()) {   // the same as BS=, which SAT refuses too (TASK-3781, Robert 2026-12-26)
                char cmd[12];
                snprintf_P(cmd, sizeof(cmd), PSTR("BS=%.2f"), (double)val);
                satNoteExternalRefused(cmd, (int)strlen(cmd));
                MQTTDebugTln(F("OTGW32: room_setpoint refused, SAT is enabled"));
              } else {
                otdMqttSetRoomSetpoint(val);
              }
            } else {
              MQTTDebugTln(F("MQTT OTGW32: missing sub-command"));
            }
          } else {
            MQTTDebugTln(F("MQTT OTGW32: OT-direct not active in this mode"));
          }
#else
          MQTTDebugTln(F("MQTT OTGW32: OT-direct not available on this build"));
#endif
          return;
        }
        // --- Gateway commands: set/<nodeId>/otgw/<sub-command> ---
        // reset_water_total is the MQTT half of POST /api/v2/otgw/reset_water_total
        // (ADR-176, TASK-1123); the payload is ignored, like sat/reset_integral. It sits
        // before the OT command interface gate below: the DHW water total needs none.
        if (strcasecmp_P(topicToken, PSTR("otgw")) == 0) {
          char otgwSubCmd[24];
          static_assert(sizeof("reset_water_total") < sizeof(otgwSubCmd),
                        "otgwSubCmd must hold reset_water_total plus one more character, so a longer token cannot truncate into it");
          if (readMQTTTopicToken(topicCursor, otgwSubCmd, sizeof(otgwSubCmd)) &&
              strcasecmp_P(otgwSubCmd, PSTR("reset_water_total")) == 0) {
            // A retained reset is delivered again on every reconnect and would wipe the
            // litres counted since, so only a live (non-retained) command resets.
            if (retained) {
              MQTTDebugTln(F("MQTT OTGW cmd: reset_water_total ignored, the message is retained"));
            } else {
              MQTTDebugTln(F("MQTT OTGW cmd: reset_water_total, queued for loop()"));
              queueDHWWaterMeterReset();
            }
          } else {
            MQTTDebugTln(F("MQTT OTGW: missing or unknown sub-command"));
          }
          return;
        }
        // TASK-439: gate generic OTGW command topics on hasOTCommandInterface()
        // (true for PIC OR OTDirect) instead of isPICEnabled(). addCommandToQueue()
        // already fans out to handleOTDirectCommand() on PIC-less builds, so OTGW32/
        // OTDirect targets must accept setpoint/constant/hotwater/outside/ctrlsetpt/
        // gatewaymode/raw command topics. PIC-only behaviour (firmware flashing,
        // PIC availability, PIC settings) stays gated on isPICEnabled() elsewhere.
        if (!hasOTCommandInterface()) {
          DebugTf(PSTR("MQTT command [%s] dropped: no OT command interface available\r\n"), topicToken);
          return;
        }
        const int cmdIndex = findMQTTSetCommandIndex(topicToken);
        if (cmdIndex >= 0) {
          PGM_P pOtgwCmd = (PGM_P)pgm_read_ptr(&setcmds[cmdIndex].otgwcmd);
          PGM_P pOtType = (PGM_P)pgm_read_ptr(&setcmds[cmdIndex].ottype);

          if (pOtType == s_raw){
            //raw command
            // TASK-878: guard the otgwcmd[51] sink. snprintf_P truncates silently;
            // msgPayload is up to 127 chars, so a long raw payload would be sent
            // truncated. snprintf_P returns the length it WOULD have written —
            // drop+log instead of queueing a corrupted command.
            int n = snprintf_P(otgwcmd, sizeof(otgwcmd), PSTR("%s"), msgPayload);
            if (n < 0 || (size_t)n >= sizeof(otgwcmd)) {
              DebugTf(PSTR("MQTT raw command dropped: payload too long (%d >= %u)\r\n"), n, (unsigned)sizeof(otgwcmd));
            } else {
              otgwCommandDropLineEnd(otgwcmd);
              MQTTDebugf(PSTR(" found command, sending payload [%s]\r\n"), otgwcmd);
              if (addCommandToQueue(otgwcmd, strlen(otgwcmd), true) == CmdQueueResult::Dropped) {   // TASK-1761: no reply topic, so log it
                DebugTf(PSTR("MQTT command [%s] dropped (refused or queue full)\r\n"), otgwcmd);
              }
            }
          } else if (pOtType == s_reset) {
            // TASK-669 (port of dev TASK-661): payload validation + rate-limit.
            // Hardware PIC reset is disruptive (interrupts any in-flight OT
            // command); the older code ignored payload entirely. Match the
            // HA-discovery payload_press="1" already published by the button
            // entity, and rate-limit to one reset per RESETGATEWAY_COOLDOWN_MS
            // to absorb storms from misconfigured automations.
            if (strcmp_P(msgPayload, PSTR("1")) != 0) {
              MQTTDebugf(PSTR(" command: resetgateway - ignored, payload [%s] != \"1\"\r\n"), msgPayload);
            } else {
              static uint32_t lastResetMs = 0;
              const uint32_t RESETGATEWAY_COOLDOWN_MS = 5000;
              uint32_t now = millis();
              if (lastResetMs != 0 && (uint32_t)(now - lastResetMs) < RESETGATEWAY_COOLDOWN_MS) {
                MQTTDebugf(PSTR(" command: resetgateway - rate-limited (%lu ms cooldown remaining)\r\n"),
                           (unsigned long)(RESETGATEWAY_COOLDOWN_MS - (now - lastResetMs)));
              } else {
                lastResetMs = now;
                MQTTDebugf(PSTR(" found command: resetgateway - resetting PIC\r\n"));
                resetOTGW();
              }
            }
          } else {
            //all other commands are <otgwcmd>=<payload message>
            // Copy command string from Flash to temp buffer for snprintf
            char cmdBuf[10];
            strncpy_P(cmdBuf, pOtgwCmd, sizeof(cmdBuf));
            cmdBuf[sizeof(cmdBuf)-1] = 0; // Ensure null termination

            // TASK-878: guard the otgwcmd[51] sink against silent truncation of
            // the composed "<cmd>=<payload>" (msgPayload is up to 127 chars).
            int n = snprintf_P(otgwcmd, sizeof(otgwcmd), PSTR("%s=%s"), cmdBuf, msgPayload);
            if (n < 0 || (size_t)n >= sizeof(otgwcmd)) {
              DebugTf(PSTR("MQTT command [%s] dropped: composed command too long (%d >= %u)\r\n"), cmdBuf, n, (unsigned)sizeof(otgwcmd));
            } else {
              otgwCommandDropLineEnd(otgwcmd);
              MQTTDebugf(PSTR(" found command, sending payload [%s]\r\n"), otgwcmd);
              if (addCommandToQueue(otgwcmd, strlen(otgwcmd), true) == CmdQueueResult::Dropped) {   // TASK-1761: no reply topic, so log it
                DebugTf(PSTR("MQTT command [%s] dropped (refused or queue full)\r\n"), otgwcmd);
              }
            }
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

// espMqttClient onMessage shim (TASK-865.7). The library delivers inbound
// messages as (props, const char* topic, const uint8_t* payload, len, index,
// total) and CAN split a large payload across calls (index/total cursor).
//
// Every topic we subscribe to is tiny: set/<nodeId>/<cmd> commands are a few
// bytes, homeassistant/status is "online"/"offline", and the verify-window
// filter (<haprefix>/+/<nodeId>/#) inspects only the topic NAME, never the
// payload bytes. The fixed RX buffer (EMC_RX_BUFFER_SIZE = 1440) dwarfs all of
// these, so a real inbound message always arrives whole (index==0 && len==total).
// F4 (TASK-875, ADR-131 item 8): gate on the FULL first-and-only-chunk condition
// (index==0 && len==total). espMqttClient splits a PUBLISH payload on TCP read
// boundaries, so a payload can arrive as several onMessage calls even below
// EMC_RX_BUFFER_SIZE; an index==0/len<total first chunk would otherwise be
// dispatched truncated with the rest dropped. COMMANDS chunked are dropped whole
// (a partial command must never execute). TASK-889: the discovery-verify read
// path is exempt -- it keys only on the topic name, so it is delivered on the
// first chunk even when the payload is split (see below).
static void onMqttMessage(const espMqttClientTypes::MessageProperties& properties,
                          const char* topic, const uint8_t* payload,
                          size_t len, size_t index, size_t total) {
  appProgressNote();   // TASK-2038 (ADR-330): "connected" proves nothing on a starved heap, a message that came in does
  // TASK-889: deliver the topic to the discovery-verify handler on the first
  // chunk even when the PAYLOAD is chunked. handleDiscoveryVerifyMessage ignores
  // the payload and keys only on the topic name (which espMqttClient delivers in
  // full on every chunk), so a chunked ~900B retained config is still counted --
  // instead of being dropped by the whole-message gate below, scored MISSING, and
  // triggering a spurious republish. Returns true (consumed) for verify topics.
  if (index == 0 && handleDiscoveryVerifyMessage(topic, (unsigned int)total)) return;
  if (index != 0 || len != total) return;  // F4 (TASK-875, ADR-131 item 8): commands only on a whole single-chunk payload

  // The legacy dispatcher takes a mutable char* topic (it never writes through
  // it — only strcmp/strcasecmp_P and a read-only cursor walk). Copy into a
  // bounded buffer so we hand it a real char* without const_cast surprises.
  char topicBuf[MQTT_TOPIC_MAX_LEN];
  strlcpy(topicBuf, topic ? topic : "", sizeof(topicBuf));
  _mqttMsgRetained = properties.retain;
  handleMQTTcallback(topicBuf, const_cast<byte*>(payload), (unsigned int)len, properties.retain);
}

void publishBirthOnline();  // F3 (TASK-874): gate-bypassing retained availability birth

// ---------------------------------------------------------------------
// TASK-1339 diagnostics: windowed heap low-water mark around the MQTT
// connect burst and around each discovery drip tick that publishes.
// Telnet lines only, no behaviour change. Always on (no heap toggle exists,
// and the boot burst happens before anyone can press a debug key); the burst
// trace logs at most one line per second and skips a second in which a drip
// line was printed. One IDF monitor window is shared (platformHeapWindow*):
// a drip tick restarts it, so the burst first folds the running window
// minimum into its own accumulator. Runs on the loop task only.
// ---------------------------------------------------------------------
static bool     sHeapBurstOpen       = false;
static uint32_t sHeapBurstStartMs    = 0;
static uint32_t sHeapBurstLastLineMs = 0;  // last [HEAP] burst/drip line (shared 1 s limiter)
static uint32_t sHeapBurstNonEmptyMs = 0;  // last time the outbox held a packet
static uint32_t sHeapBurstMin        = 0xFFFFFFFFu;
static uint16_t sHeapBurstLines      = 0;

enum : uint8_t { BOOTHEAP_IDLE = 0, BOOTHEAP_RUN = 1, BOOTHEAP_DONE = 2 };
static uint8_t     sBootHeapState   = BOOTHEAP_IDLE;
static uint32_t    sBootHeapMin     = 0xFFFFFFFFu;   // running boot-phase minimum (boot windows below)

// ---------------------------------------------------------------------
// TASK-1757 AC2 diagnostics: connect-window trace. The boot 'connect' phase
// (MQTT CONNACK until the first discovery drip tick) holds the deepest boot dip.
// While it runs, every sample reads the shared window minimum (one cheap read, no
// restart). When it falls below the lowest value seen so far in this phase, one
// entry records who was active: outbox, web files, REST, WS, TCP TX bytes, and the
// same gauges of the previous sample, which bracket the drop. The window is
// restarted by the burst/drip code; every restart first calls heapBurstFold(),
// which samples here, and platformHeapWinGen() marks the new baseline. The last
// 16 drops are kept (the phase minimum is the last drop) and printed when the
// phase closes, with a check that the trace minimum equals the phase minimum.
// Heap values are stored in 4-byte units to keep the table at 16 x 22 B.
// The table is on the heap while the phase runs and is freed after the print (TASK-3755). Without memory for it the trace
// still counts and prints its end line, with entries=0.
// Diagnostic only, loop task only.
// ---------------------------------------------------------------------
struct ConnTraceRec {
  uint16_t tMs, dtMs;              // since the phase opened / since the previous sample
  uint16_t min4, free4, maxblk4;   // window minimum, free heap, largest block (4 B units)
  uint16_t txBytes, mqttTxBytes;   // unacked TCP bytes on port 80 / to the broker (capped)
  uint8_t  outbox, files, rest, ws;
  uint8_t  pOutbox, pFiles, pRest; // previous sample
  uint8_t  gen;                    // low byte of platformHeapWinGen(): a restart between samples shows here
};
static ConnTraceRec *sConnTrace = nullptr;   // 16 records, only while a trace runs
static uint8_t  sConnTraceN = 0, sConnTraceHead = 0;
static bool     sConnTraceOn = false;
static uint32_t sConnTraceT0 = 0, sConnTraceLastMs = 0, sConnTraceMin = 0xFFFFFFFFu, sConnTraceGen = 0;
static uint8_t  sConnTracePOutbox = 0, sConnTracePFiles = 0, sConnTracePRest = 0;
static uint16_t sConnTraceSamples = 0, sConnTraceRestarts = 0;
// TASK-2019 diagnostics: the same probes, armed for SAT_TRACE_MS after the SAT takeover (satTakeoverHeapTraceBegin()).
static bool     sSatTraceOn = false, sSatTraceOwnWindow = false;
static uint32_t sSatTraceT0 = 0;
static constexpr uint32_t SAT_TRACE_MS = 5000;

static inline uint16_t connTraceCap16(uint32_t v) { return v > 0xFFFFu ? 0xFFFFu : (uint16_t)v; }
static inline uint8_t  connTraceCap8(uint32_t v)  { return v > 0xFFu ? 0xFFu : (uint8_t)v; }

// TASK-1757 AC3 diagnostics: connect-window probes. The beta.208/211 traces show
// 40-55 KB vanish in one 83-288 ms sample gap right after onMqttConnect, in which
// the loop does not reach the trace tick. connProbe(tag) is called between the big
// loop steps (OTGW-firmware.ino, handleMQTT) while the connect trace runs. A probe
// is kept when the window minimum fell by 1 KB or more since the previous probe
// (same window generation; after a restart: against the previous free heap), or
// when 20 ms or more passed since the previous probe. Each kept probe names the
// step that ended there and the step before it, so the drop is bracketed by two
// call sites. The first 32 are printed with the connect trace. Loop task only.
// The tags (CPROBE_*) are in MQTTstuff.h.
struct ConnProbeRec {
  uint16_t tMs, dtMs;              // since the phase opened / since the previous probe
  uint16_t min4, free4, pFree4, maxblk4;  // 4 B units; pFree = free heap at the previous probe
  uint16_t mqttTxBytes;
  uint8_t  tag, pTag, outbox, ws, gen;
};
static ConnProbeRec *sConnProbe = nullptr;   // 32 records, from connProbeReset() until connProbePrint() (TASK-3755)
static uint8_t  sConnProbeN = 0, sConnProbePTag = 0;
static uint32_t sConnProbePMs = 0, sConnProbePFree = 0, sConnProbePW = 0, sConnProbePGen = 0;
static uint16_t sConnProbeCalls = 0;

static void connProbeReset() {
  if (!sConnProbe) sConnProbe = (ConnProbeRec *)malloc(32 * sizeof(ConnProbeRec));   // before the first heap reading below
  sConnProbeN = 0; sConnProbePTag = 0; sConnProbeCalls = 0;
  sConnProbePMs = millis(); sConnProbePFree = platformFreeHeap();
  sConnProbePW = platformHeapWindowMin(); sConnProbePGen = platformHeapWinGen();
}

// TASK-1989: the slowest step of every loop pass, always on (one millis() per probe); the [loop-stall] line prints it.
static LoopStepWatch sLoopSteps;

void loopSlowestStep(uint8_t* from, uint8_t* to, uint32_t* ms) {
  loopStepSlowest(sLoopSteps, millis(), CPROBE_LOOP_TOP, from, to, ms);
}

void connProbe(uint8_t tag) {
#if defined(OTGW_HOLD_TRACE)
  otHoldStep(tag);   // TASK-3920, bench build only
#endif
  loopStepProbe(sLoopSteps, tag, millis(), CPROBE_LOOP_TOP);   // TASK-1989: before the trace gate, so it runs after boot too
  if (!sConnTraceOn && !sSatTraceOn) return;
  const uint32_t now = millis();
  const uint32_t freeNow = platformFreeHeap();
  const uint32_t w = platformHeapWindowMin();
  const uint32_t gen = platformHeapWinGen();
  sConnProbeCalls++;
  const uint32_t ref = (gen == sConnProbePGen) ? sConnProbePW : sConnProbePFree;
  const bool fell = (w != 0) && (w + 1024U <= ref);
  const bool slow = (now - sConnProbePMs) >= 20U;
  // TASK-2019: the takeover trace keeps drops only, so its 32 slots are not filled by slow passes before the dip
  const bool keep = sConnTraceOn ? (fell || slow) : fell;
  if (keep && sConnProbe && sConnProbeN < 32) {
    ConnProbeRec &r = sConnProbe[sConnProbeN++];
    r.tMs = connTraceCap16(now - (sConnTraceOn ? sConnTraceT0 : sSatTraceT0));  r.dtMs = connTraceCap16(now - sConnProbePMs);
    r.min4 = connTraceCap16(w / 4);              r.free4 = connTraceCap16(freeNow / 4);
    r.pFree4 = connTraceCap16(sConnProbePFree / 4);
    r.maxblk4 = connTraceCap16(platformMaxFreeBlock() / 4);
    r.mqttTxBytes = connTraceCap16(platformTcpTxBytesToRemotePort(settings.mqtt.iBrokerPort));
    r.tag = tag; r.pTag = sConnProbePTag; r.outbox = connTraceCap8(mqttQueueNow());
    r.ws = connTraceCap8(webSocketClientCount()); r.gen = (uint8_t)gen;
  }
  sConnProbePTag = tag; sConnProbePMs = now; sConnProbePFree = freeNow;
  sConnProbePW = w; sConnProbePGen = gen;
}

static void connProbePrint(PGM_P label) {
  for (uint8_t i = 0; i < sConnProbeN; i++) {
    const ConnProbeRec &r = sConnProbe[i];
    DebugTf(PSTR("[HEAP] %s t=%u dt=%u at=%u from=%u min=%lu free=%lu pfree=%lu maxblk=%lu outbox=%u ws=%u mqttTx=%u gen=%u\r\n"),
            label, r.tMs, r.dtMs, r.tag, r.pTag, (unsigned long)r.min4 * 4, (unsigned long)r.free4 * 4,
            (unsigned long)r.pFree4 * 4, (unsigned long)r.maxblk4 * 4, r.outbox, r.ws, r.mqttTxBytes, r.gen);
  }
  DebugTf(PSTR("[HEAP] %s end kept=%u calls=%u\r\n"), label, (unsigned)sConnProbeN, (unsigned)sConnProbeCalls);
  free(sConnProbe); sConnProbe = nullptr; sConnProbeN = 0;
}

// --- satHeapTrace begin
// TASK-2019 diagnostics (no behaviour change): on .61 (beta.369) the since-boot heap minimum fell to 1068 B right after
// the SAT takeover (window minimum 2.5-6.3 KB for 3 s, MQTT outbox 1 packet; a boot without SAT stays near 14-23 KB).
// For SAT_TRACE_MS after the takeover the connect probes record every drop of 1 KB or more with the step before it
// (at= / from= are CPROBE_* tags, MQTTstuff.h), then print as '[HEAP] sat-takeover-probe'. Not while the boot connect
// trace runs (it owns the probes); a connect trace that starts while it runs first ends it (satTakeoverHeapTraceYield()),
// so the takeover records are printed under their own label and not wiped by the connect trace's reset. It arms at the
// boot takeover and at every later 'outside temperature valid again'. The trace opens its own heap window when none is
// open and closes only that one, and only when no burst or boot window needs it. Known limit: once another owner closes
// the shared window (after boot: the drip tick or a burst end), platformHeapWindowMin() reads 0 and no drop is kept;
// at boot the boot watch keeps the window open. Loop task only.
// ADR-265 cut 1 (TASK-2949.6): the SAT pacer counters since boot and the runtime switch, one line after the heap summaries
// that the bench reads (sat-takeover end, boot done, burst end). Same counters as hd_pace_sat_no / hd_pace_sat_live.
static void heapPaceLine() {
  DebugTf(PSTR("[HEAP] pace sat no=%lu live=%lu sw=%d drip no=%lu live=%lu sw=%d conn no=%lu live=%lu sw=%d\r\n"),
          (unsigned long)satPaceNoCount(), (unsigned long)satPaceLiveCount(), (int)state.debug.bPaceSat,
          (unsigned long)dripPaceNoCount(), (unsigned long)dripPaceLiveCount(), (int)state.debug.bPaceDrip,
          (unsigned long)connPaceNoCount(), (unsigned long)connPaceLiveCount(), (int)state.debug.bPaceConn);
  DebugTf(PSTR("[HEAP] pace tail ovr no=%lu live=%lu stats no=%lu live=%lu sw=%d\r\n"),
          (unsigned long)ovrPaceNoCount(), (unsigned long)ovrPaceLiveCount(),
          (unsigned long)statsPaceNoCount(), (unsigned long)statsPaceLiveCount(), (int)state.debug.bPaceTail);
}

static void satTakeoverHeapTraceFinish() {
  sSatTraceOn = false;
  connProbePrint(PSTR("sat-takeover-probe"));
  DebugTf(PSTR("[HEAP] sat-takeover end min=%lu winMin=%lu free=%lu\r\n"), (unsigned long)platformMinFreeHeap(),
          (unsigned long)platformHeapWindowMin(), (unsigned long)platformFreeHeap());
  heapPaceLine();
  if (sSatTraceOwnWindow && !sHeapBurstOpen && sBootHeapState != BOOTHEAP_RUN) platformHeapWindowStop();
  sSatTraceOwnWindow = false;
}

// The boot connect trace takes the probes over: end a running takeover trace first.
static void satTakeoverHeapTraceYield() {
  if (sSatTraceOn) satTakeoverHeapTraceFinish();
}

void satTakeoverHeapTraceBegin() {
  if (sConnTraceOn || sSatTraceOn) return;
  sSatTraceOwnWindow = !platformHeapWindowActive() && platformHeapWindowStart();
  sSatTraceOn = true;
  sSatTraceT0 = millis();
  connProbeReset();
  DebugTf(PSTR("[HEAP] sat-takeover begin min=%lu free=%lu maxblk=%lu win=%d own=%d\r\n"),
          (unsigned long)platformMinFreeHeap(), (unsigned long)platformFreeHeap(), (unsigned long)platformMaxFreeBlock(),
          (int)platformHeapWindowActive(), (int)sSatTraceOwnWindow);
}

void satTakeoverHeapTraceTick() {
  if (!sSatTraceOn || (uint32_t)(millis() - sSatTraceT0) < SAT_TRACE_MS) return;
  satTakeoverHeapTraceFinish();
}
// --- satHeapTrace end

static void connTraceBegin() {
  satTakeoverHeapTraceYield();   // TASK-2019: print the takeover trace before the reset below takes its records
  sConnTraceOn = true;
  if (!sConnTrace) sConnTrace = (ConnTraceRec *)malloc(16 * sizeof(ConnTraceRec));
  sConnTraceN = sConnTraceHead = 0;
  sConnTraceT0 = sConnTraceLastMs = millis();
  sConnTraceMin = 0xFFFFFFFFu;
  sConnTraceGen = platformHeapWinGen();
  sConnTraceSamples = sConnTraceRestarts = 0;
  sConnTracePOutbox = connTraceCap8(mqttQueueNow());
  sConnTracePFiles  = webFileInFlightNow();
  sConnTracePRest   = restInFlightNow();
  connProbeReset();  // TASK-1757 AC3
}

// Called every loop pass (via the public tick), at points inside onMqttConnect,
// and from heapBurstFold() before every window restart.
static void connTraceSample() {
  if (!sConnTraceOn) return;
  const uint32_t now = millis();
  const uint32_t gen = platformHeapWinGen();
  const uint32_t w = platformHeapWindowMin();
  if (gen != sConnTraceGen) { sConnTraceGen = gen; sConnTraceRestarts++; }
  sConnTraceSamples++;
  const uint8_t outbox = connTraceCap8(mqttQueueNow());
  const uint8_t files  = webFileInFlightNow();
  const uint8_t rest   = restInFlightNow();
  if (w != 0 && w < sConnTraceMin) {
    sConnTraceMin = w;
    if (sConnTrace) {
      const PlatformTcpHoldSnapshot t = platformTcpHoldSnapshot(80);  // core-lock walk: only on a new low
      ConnTraceRec &r = sConnTrace[sConnTraceHead];
      r.tMs = connTraceCap16(now - sConnTraceT0);   r.dtMs = connTraceCap16(now - sConnTraceLastMs);
      r.min4 = connTraceCap16(w / 4);               r.free4 = connTraceCap16(platformFreeHeap() / 4);
      r.maxblk4 = connTraceCap16(platformMaxFreeBlock() / 4);
      r.txBytes = connTraceCap16(t.txBytes);
      r.mqttTxBytes = connTraceCap16(platformTcpTxBytesToRemotePort(settings.mqtt.iBrokerPort));
      r.outbox = outbox; r.files = files; r.rest = rest; r.ws = connTraceCap8(webSocketClientCount());
      r.pOutbox = sConnTracePOutbox; r.pFiles = sConnTracePFiles; r.pRest = sConnTracePRest;
      r.gen = (uint8_t)gen;
      sConnTraceHead = (uint8_t)((sConnTraceHead + 1) % 16);
      if (sConnTraceN < 16) sConnTraceN++;
    }
  }
  sConnTracePOutbox = outbox; sConnTracePFiles = files; sConnTracePRest = rest;
  sConnTraceLastMs = now;
}

// Print the kept drops, oldest first, and whether the trace caught the phase minimum.
static void connTraceEnd(uint32_t phaseMin) {
  if (!sConnTraceOn) return;
  sConnTraceOn = false;
  const uint8_t first = (uint8_t)((sConnTraceHead + 16 - sConnTraceN) % 16);
  for (uint8_t i = 0; i < sConnTraceN; i++) {
    const ConnTraceRec &r = sConnTrace[(first + i) % 16];
    DebugTf(PSTR("[HEAP] connect-trace t=%u dt=%u min=%lu free=%lu maxblk=%lu outbox=%u files=%u rest=%u ws=%u tx=%u mqttTx=%u prev(outbox=%u files=%u rest=%u) gen=%u\r\n"),
            r.tMs, r.dtMs, (unsigned long)r.min4 * 4, (unsigned long)r.free4 * 4, (unsigned long)r.maxblk4 * 4,
            r.outbox, r.files, r.rest, r.ws, r.txBytes, r.mqttTxBytes, r.pOutbox, r.pFiles, r.pRest, r.gen);
  }
  const uint32_t tmin = (sConnTraceMin == 0xFFFFFFFFu) ? 0 : sConnTraceMin;
  DebugTf(PSTR("[HEAP] connect-trace end entries=%u samples=%u restarts=%u traceMin=%lu phaseMin=%lu match=%u\r\n"),
          (unsigned)sConnTraceN, (unsigned)sConnTraceSamples, (unsigned)sConnTraceRestarts,
          (unsigned long)tmin, (unsigned long)phaseMin, (tmin == phaseMin) ? 1u : 0u);
  free(sConnTrace); sConnTrace = nullptr; sConnTraceN = 0;
  connProbePrint(PSTR("connect-probe"));  // TASK-1757 AC3
}

// Public tick for the loop (OTGW-firmware.ino), next to sampleHeapDip().
void bootHeapConnectTraceTick() { connTraceSample(); }

static void heapBurstFold() {
  connTraceSample();  // TASK-1757: sample before the window is restarted or read
  uint32_t w = platformHeapWindowMin();
  if (w != 0 && w < sHeapBurstMin) sHeapBurstMin = w;
  if (sBootHeapState == BOOTHEAP_RUN && w != 0 && w < sBootHeapMin) sBootHeapMin = w;  // TASK-1339: boot phase shares the window
}

// ---------------------------------------------------------------------
// TASK-1339 diagnostics, part 2: consecutive boot windows. The burst/drip
// windows below missed the deepest boot dip (hd_min 2032 B on bench boot 1,
// every burst/drip window minimum was >= 5700 B). From early setup() until the
// boot discovery drip has finished, one IDF window is always running, split
// into phases (bootHeapPhase() closes the running phase with one [HEAP] boot
// line and opens the next). Only one IDF window exists, so every restart by the
// burst/drip code folds the running minimum into the boot phase first
// (heapBurstFold) and every stop becomes a restart while boot runs
// (heapWinRelease). Lines closed before the telnet server is up are kept in a
// small static table and printed when setup() ends. Diagnostic only.
// Not covered: global constructors and anything before setup().
// ---------------------------------------------------------------------
static const char *sBootHeapName    = nullptr;       // PSTR of the running phase
static uint32_t    sBootHeapT0Ms    = 0;             // phase start
static uint32_t    sBootHeapAllMin  = 0xFFFFFFFFu;   // minimum over all closed phases
static uint16_t    sBootHeapPhases  = 0;
static int         sBootHeapDripId  = -1;            // last drip id published in this phase
static bool        sBootHeapShow    = false;         // telnet is up: print at once

static BootHeapRec sBootHeapRec[8];  // struct in OTGW-firmware.h: the .ino prototype pass needs it early
static uint8_t     sBootHeapRecN = 0;

static void bootHeapPrint(const BootHeapRec &r) {
  DebugTf(PSTR("[HEAP] boot win=%s dur=%lu minWin=%lu free=%u maxblk=%u outbox=%lu sburst=%u connburst=%u drip=%d\r\n"),
          r.name, (unsigned long)r.ms, (unsigned long)r.min, (unsigned)r.free, (unsigned)r.maxblk,
          (unsigned long)r.outbox, (unsigned)r.sburst, (unsigned)r.cburst, (int)r.drip);
}

// The stored setup() lines are kept: bootHeapFinish() prints them again, for a
// telnet client that connected after setup() ended.
static void bootHeapFlushStored() {
  sBootHeapShow = true;
  for (uint8_t i = 0; i < sBootHeapRecN; i++) bootHeapPrint(sBootHeapRec[i]);
}

// Close the running phase: fold, then log (or store) one line.
static void bootHeapCloseLine() {
  heapBurstFold();
  const uint32_t m = (sBootHeapMin == 0xFFFFFFFFu) ? 0 : sBootHeapMin;  // 0 = no window could be opened
  if (m != 0 && m < sBootHeapAllMin) sBootHeapAllMin = m;
  sBootHeapPhases++;
  BootHeapRec r = { sBootHeapName, millis() - sBootHeapT0Ms, m, platformFreeHeap(), platformMaxFreeBlock(),
                    (uint32_t)MQTTclient.queueSize(), (uint8_t)isStatusBurstActive(), (uint8_t)sHeapBurstOpen,
                    (int16_t)sBootHeapDripId };
  if (sBootHeapShow) bootHeapPrint(r);
  else if (sBootHeapRecN < (sizeof(sBootHeapRec) / sizeof(sBootHeapRec[0]))) sBootHeapRec[sBootHeapRecN++] = r;
  connTraceEnd(m);  // TASK-1757: no-op unless this was the connect phase
  sBootHeapDripId = -1;
}

// Stop the shared window, or restart it while the boot phases still need it.
static void heapWinRelease() {
  if (sBootHeapState == BOOTHEAP_RUN) platformHeapWindowStart();
  else platformHeapWindowStop();
}

void bootHeapPhase(const char *pstrName) {
  if (sBootHeapState == BOOTHEAP_DONE) return;
  if (sBootHeapState == BOOTHEAP_RUN) bootHeapCloseLine();
  // setup() is over (telnet is up): print the stored lines before the first live one.
  if (!sBootHeapShow && strcmp_P(pstrName, PSTR("wait-mqtt")) == 0) bootHeapFlushStored();
  sBootHeapState = BOOTHEAP_RUN;
  sBootHeapName  = pstrName;
  sBootHeapT0Ms  = millis();
  sBootHeapMin   = 0xFFFFFFFFu;
  platformHeapWindowStart();  // false (heap nearly exhausted) shows up as minWin=0
}

// End of the boot watch: close the last phase, then the overall comparison.
static void bootHeapFinish(const char *pstrReason) {
  if (sBootHeapState != BOOTHEAP_RUN) return;
  bootHeapCloseLine();
  sBootHeapState = BOOTHEAP_DONE;
  bootHeapFlushStored();  // the setup() phases again, next to the summary below
  if (!sHeapBurstOpen) platformHeapWindowStop();  // the IDF merges the window minimum: native value is exact again
  const uint32_t nativeMin = platformMinFreeHeap();
  DebugTf(PSTR("[HEAP] boot done reason=%s phases=%u allWinMin=%lu nativeMin=%lu outside=%d\r\n"),
          pstrReason, (unsigned)sBootHeapPhases, (unsigned long)sBootHeapAllMin, (unsigned long)nativeMin,
          (nativeMin < sBootHeapAllMin) ? 1 : 0);  // 1 = a dip outside every window
  heapPaceLine();
}

// Failsafe: a boot that never reaches the end of the discovery drip stops watching after 10 min.
static void bootHeapTick() {
  if (sBootHeapState == BOOTHEAP_RUN && millis() > 600000UL) bootHeapFinish(PSTR("timeout"));
}

static void heapBurstClose(const char *reason) {
  if (!sHeapBurstOpen) return;
  heapBurstFold();
  sHeapBurstOpen = false;
  heapWinRelease();
  DebugTf(PSTR("[HEAP] burst end t=%lu reason=%s minWin=%lu lines=%u free=%u maxblk=%u\r\n"),
          (unsigned long)(millis() - sHeapBurstStartMs), reason,
          (unsigned long)sHeapBurstMin, (unsigned)sHeapBurstLines,
          (unsigned)platformFreeHeap(), (unsigned)platformMaxFreeBlock());
  heapPaceLine();
}

// Called at the top of onMqttConnect, before anything is queued.
static void heapBurstOpen() {
  heapBurstClose(PSTR("reconnect"));
  heapBurstFold();  // TASK-1339: the start below restarts the shared window
  const uint32_t now = millis();
  sHeapBurstStartMs    = now;
  sHeapBurstLastLineMs = now;
  sHeapBurstNonEmptyMs = now;
  sHeapBurstMin        = 0xFFFFFFFFu;
  sHeapBurstLines      = 0;
  sHeapBurstOpen       = platformHeapWindowStart();
  DebugTf(PSTR("[HEAP] burst start window=%s free=%u maxblk=%u\r\n"),
          sHeapBurstOpen ? PSTR("on") : PSTR("off"), (unsigned)platformFreeHeap(), (unsigned)platformMaxFreeBlock());
}

// Called every handleMQTT() pass, after MQTTclient.loop(). Closes the window
// once the outbox has been empty for 3 s, after 60 s, or on disconnect.
static void heapBurstTick() {
  if (!sHeapBurstOpen) return;
  if (!state.mqtt.bConnected) { heapBurstClose(PSTR("disconnect")); return; }
  const uint32_t now = millis();
  if (now - sHeapBurstLastLineMs < 1000) return;
  const uint32_t q = (uint32_t)MQTTclient.queueSize();  // packet count, O(n) list walk
  if (q > 0) sHeapBurstNonEmptyMs = now;
  heapBurstFold();
  sHeapBurstLastLineMs = now;
  sHeapBurstLines++;
  DebugTf(PSTR("[HEAP] burst t=%lu free=%u minWin=%lu maxblk=%u outbox=%lu\r\n"),
          (unsigned long)(now - sHeapBurstStartMs), (unsigned)platformFreeHeap(),
          (unsigned long)sHeapBurstMin, (unsigned)platformMaxFreeBlock(), (unsigned long)q);
  if (now - sHeapBurstNonEmptyMs >= 3000) heapBurstClose(PSTR("drained"));
  else if (now - sHeapBurstStartMs >= 60000) heapBurstClose(PSTR("timeout"));
}

// Discovery drip tick: open (or restart) the window before the publish and
// return the published-topic count at that moment.
static uint32_t heapDripTickBegin() {
  heapBurstFold();
  platformHeapWindowStart();
  return state.discovery.iPublishedTopicCount;
}

// After the tick: one line with the topics queued, the heap now and the window
// minimum over the tick (the outbox mallocs at queue time; the send happens in
// later MQTTclient.loop() calls and shows up in the burst trace).
static void heapDripTickEnd(int msgId, bool ok, uint32_t topicsBefore) {
  const uint32_t tickMin = platformHeapWindowMin();
  if (sHeapBurstOpen) {
    if (tickMin != 0 && tickMin < sHeapBurstMin) sHeapBurstMin = tickMin;  // the burst keeps the window running
  } else if (sBootHeapState != BOOTHEAP_RUN) {
    platformHeapWindowStop();
  }
  if (sBootHeapState == BOOTHEAP_RUN) {
    if (tickMin != 0 && tickMin < sBootHeapMin) sBootHeapMin = tickMin;
    sBootHeapDripId = msgId;
    bootHeapPhase(PSTR("drip"));  // window = previous tick end .. this tick end (gap plus tick)
  }
  // A message ID whose discovery keeps failing is retried every tick without
  // end; outside a burst window only its first failure is logged, so this
  // always-on line cannot repeat forever.
  static int sLastFailedDripId = -1;
  if (ok) {
    sLastFailedDripId = -1;
  } else {
    const bool repeat = (msgId == sLastFailedDripId);
    sLastFailedDripId = msgId;
    if (repeat && !sHeapBurstOpen) return;
  }
  sHeapBurstLastLineMs = millis();
  DebugTf(PSTR("[HEAP] drip id=%d ok=%d topics=%lu free=%u maxblk=%u outbox=%lu minWin=%lu\r\n"),
          msgId, ok ? 1 : 0,
          (unsigned long)(state.discovery.iPublishedTopicCount - topicsBefore),
          (unsigned)platformFreeHeap(), (unsigned)platformMaxFreeBlock(),
          (unsigned long)MQTTclient.queueSize(), (unsigned long)tickMin);
}

void handleMQTT()
{
  bootHeapTick();
  if (!settings.mqtt.bEnable) { heapBurstClose(PSTR("disabled")); bootHeapFinish(PSTR("mqtt-off")); return; }  // TASK-1339: no-op unless a burst window is open
  DECLARE_TIMER_SEC(timerMQTTwaitforconnect, 42, CATCH_UP_MISSED_TICKS);   // wait before trying to connect again
  DECLARE_TIMER_SEC(timerMQTTwaitforretry, 3, CATCH_UP_MISSED_TICKS);     // wait for retry

  //State debug timers
  DECLARE_TIMER_SEC(timerMQTTdebugwaitforreconnect, 13);
  DECLARE_TIMER_SEC(timerMQTTdebugerrorstate, 13);
  DECLARE_TIMER_SEC(timerMQTTdebugwaitconnectionattempt, 1);
  DECLARE_TIMER_SEC(timerMQTTdebugisconnected, 60);
  DECLARE_TIMER_SEC(timerMQTToverridepublish, 60);  // ADR-118: refresh retained <label>/override topics
  DECLARE_TIMER_SEC(timerMQTTbirthreassert, 300);   // F3 (TASK-874): re-assert retained availability "online"
  
  // Pump the espMqttClient engine EVERY tick, unconditionally (TASK-865.7).
  // With UseInternalTask::NO, loop() is the SOLE driver of the connection state
  // machine: connect() only queues the CONNECT packet and sets state to
  // connectingTcp1; loop() advances connectingTcp -> connectingMqtt -> CONNACK
  // -> onConnect, pumps the outbox, reads incoming, and sends keepalive pings.
  // Gating it on connected() (as the synchronous PubSubClient path did) would
  // stall the handshake forever — connected() never becomes true because the
  // thing that makes it true is loop() itself. It is a safe no-op when idle.
  connProbe(CPROBE_MQTT_PRE_LOOP);   // TASK-1757 AC3
  MQTTclient.loop();
  connProbe(CPROBE_MQTT_POST_LOOP);  // TASK-1757 AC3
  heapBurstTick();  // TASK-1339 diagnostics: [HEAP] burst trace, no behaviour change

  // TASK-3617: no connect attempt and no publish without a real uplink (the AP fallback reaches no broker). The pump
  // above still runs, so a disconnect started by mqttStopOnLinkLoss() completes; the state machine waits here.
  if (!isUplinkUp()) return;

  // Poll the discovery-verify window closer (ADR-062). Handles timeout,
  // MQTT-disconnect fast-close, and heap-abort.
  tickDiscoveryVerification();

  // TASK-410 / ADR-084: close the V2 retained-cleanup subscribe window a few
  // seconds after MQTT (re)connect, so the six deprecated topics no longer
  // deliver traffic once the initial retained sweep is done.
  mqttV2MigrationTick();

  switch(stateMQTT) 
  {
    case MQTT_STATE_INIT:
      MQTTDebugTln(F("MQTT State: MQTT Initializing"));
      { // own scope: the locals below must not cross the following case labels
      // Resolve the broker to an IP (TASK-1605: the platform shim, never hostByName(), which
      // clears the lwIP DNS cache without the core lock). The shim zeroes its target on failure, so
      // it resolves into a local: a failed lookup must not destroy the last good address (TASK-1451).
      IPAddress lookedUp;
      char ipText[16];
      platformResolveHost(CSTR(settings.mqtt.sBroker), lookedUp);
      const MqttBrokerLookup lookup = decideMqttBrokerLookup(isValidIP(lookedUp), isValidIP(MQTTbrokerIP),
                                                             MQTTbrokerResolvedFor, CSTR(settings.mqtt.sBroker));
      if (lookup.bUseResult)
      {
        MQTTbrokerIP = (uint32_t)lookedUp;
        strlcpy(MQTTbrokerResolvedFor, CSTR(settings.mqtt.sBroker), sizeof(MQTTbrokerResolvedFor));
      }
      else if (lookup.bUsable)
      {
        MQTTDebugTf(PSTR("MQTT: lookup of [%s] failed, using the last known address %s\r\n"), CSTR(settings.mqtt.sBroker), mqttBrokerIPText(ipText));
      }
      if (lookup.bUsable)
      {
        MQTTDebugTf(PSTR("[%s] => setServer(%s, %d)\r\n"), CSTR(settings.mqtt.sBroker), mqttBrokerIPText(ipText), settings.mqtt.iBrokerPort);
        MQTTclient.disconnect();
        // setServer(IPAddress, port) stores the IP by value — no lifetime concern.
        MQTTclient.setServer(IPAddress(MQTTbrokerIP), settings.mqtt.iBrokerPort);
        MQTTclient.setKeepAlive(60);       // 60s (default 15) to reduce reconnections; maps over from PubSubClient.
        MQTTclient.setCleanSession(true);  // fresh session each connect (matches old PubSubClient default)

        uint8_t mac[6]{0};
        platformGetMacAddress(mac);   // TASK-3339: the chip MAC; without a started station WiFi.macAddress() leaves zeros
        snprintf_P(MQTTclientId, sizeof(MQTTclientId), PSTR("%s%02X%02X%02X%02X%02X%02X"), MQTT_NAME_DEFAULT, mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
        // POINTER-LIFETIME CONTRACT (espMqttClient stores pointers, never copies
        // them until connect() builds the CONNECT packet):
        //  - setClientId(MQTTclientId): MQTTclientId is the file-static buffer at
        //    file scope — valid for the whole program.
        //  - setWill(MQTTPubNamespace, ...): MQTTPubNamespace is the file-static
        //    namespace buffer (rebuilt in startMQTT) + the literal "offline" in
        //    .rodata; both outlive every connect() call. The library memcpys the
        //    will topic+payload into the CONNECT packet at connect() time
        //    (Packets/Packet.cpp), so the pointers only need to be alive here.
        //  - setCredentials(sUser, sPasswd): point into the persistent
        //    settings.mqtt struct (never a stack temporary).
        // The LWT MUST be set BEFORE connect() so it is embedded in the CONNECT
        // packet. Birth ("online", retained) is published from onMqttConnect().
        MQTTclient.setClientId(MQTTclientId);
        MQTTclient.setWill(MQTTPubNamespace, 0, true, (const uint8_t*)"offline", 7);
        if (strlen(settings.mqtt.sUser) == 0) {
          MQTTclient.setCredentials(nullptr, nullptr);  // anonymous
        } else {
          MQTTclient.setCredentials(CSTR(settings.mqtt.sUser), CSTR(settings.mqtt.sPasswd));
        }

        reconnectAttempts = 0;
        stateMQTT = MQTT_STATE_TRY_TO_CONNECT;
      }
      else
      { // no usable address for this name, then goto error state
        // A rename whose lookup fails must not leave the previous broker's session open, nor a CONNECT
        // still in flight to it, whose late CONNACK would set IS_CONNECTED on the old broker (TASK-1451).
        // disconnect(false) only acts on an established session, so a pending CONNECT is aborted with disconnect(true).
        if (MQTTclient.connected()) MQTTclient.disconnect();               // graceful close of an open session
        else if (!MQTTclient.disconnected()) MQTTclient.disconnect(true);  // abort a CONNECT still in flight
        MQTTbrokerIP = 0;                     // keeps the publish guards (isValidIP) closed
        MQTTbrokerResolvedFor[0] = '\0';
        MQTTDebugTf(PSTR("ERROR: [%s] => is not a valid URL\r\n"), CSTR(settings.mqtt.sBroker));
        stateMQTT = MQTT_STATE_ERROR;
        //DebugTln(F("Next State: MQTT_STATE_ERROR"));
      }
      RESTART_TIMER(timerMQTTwaitforconnect);
      }
    break;

    case MQTT_STATE_TRY_TO_CONNECT:
      MQTTDebugTln(F("MQTT State: MQTT try to connect"));
      {
        char ipText[16];
        MQTTDebugTf(PSTR("MQTT server is [%s], IP[%s]\r\n"), settings.mqtt.sBroker, mqttBrokerIPText(ipText));
      }
      DebugTf(PSTR("[HEAP] pre-connect: free=%u max_block=%u\r\n"), platformFreeHeap(), platformMaxFreeBlock());

      MQTTDebugT(F("Attempting MQTT connection .. "));
      reconnectAttempts++;

      // ADR-123 Phase 2: connect() is ASYNC — it queues the TCP+CONNECT work and
      // returns immediately. There is NO 5s sync stall (ADR-108's premise is
      // gone, superseded under ADR-123). The result arrives later via
      // onMqttConnect (success -> MQTT_STATE_IS_CONNECTED) or onMqttDisconnect
      // (failure/refused). We back off non-blockingly while we wait.
      if (strlen(settings.mqtt.sUser) == 0) {
        MQTTDebug(F("without a Username/Password "));
      } else {
        MQTTDebugf(PSTR("Username [%s] "), CSTR(settings.mqtt.sUser));
      }
      mqttBeginConnect();
      DebugTf(PSTR("[HEAP] post-connect-queue: free=%u max_block=%u\r\n"), platformFreeHeap(), platformMaxFreeBlock());

      // Arm the per-attempt wait (3s, 6s, 9s, 12s backoff). If onMqttConnect
      // fires before it expires, the state is already IS_CONNECTED and the
      // WAIT branch becomes a no-op. Inline timer-bump (vs CHANGE_INTERVAL_SEC)
      // to save flash; safeTimers.h DUE() only reads _due.
      timerMQTTwaitforretry_due = millis() + (3000UL * reconnectAttempts);
      MQTTDebugTln(F("Next State: MQTT_STATE_WAIT_CONNECTION_ATTEMPT"));
      stateMQTT = MQTT_STATE_WAIT_CONNECTION_ATTEMPT;

      //After 5 attempts... go wait for a while.
      if (reconnectAttempts >= 5)
      {
        MQTTDebugTln(F("5 attempts have failed. Retry wait for next reconnect (42s)\r"));
        RESTART_TIMER(timerMQTTwaitforconnect);
        stateMQTT = MQTT_STATE_WAIT_FOR_RECONNECT;  // if the re-connect did not work, then return to wait for reconnect
        MQTTDebugTln(F("Next State: MQTT_STATE_WAIT_FOR_RECONNECT"));
      }
    break;

    case MQTT_STATE_IS_CONNECTED:
      if DUE(timerMQTTdebugisconnected) MQTTDebugTln(F("MQTT State: MQTT is Connected"));
      if (MQTTclient.connected())
      { // engine already pumped by the unconditional loop() at top of handleMQTT()
        state.mqtt.iLastConnectedMs = millis();  // stamp each confirmed-live tick for offline-duration tracking
        connStageTick();  // TASK-1757: rest of the connect burst, in portions
        staleOverrideClearTick();  // TASK-1991: clear <label>/override topics retained from before a reboot
        mqttRetryPendingSubscribes();  // TASK-1778: a SUBSCRIBE refused at connect
        // ADR-118: periodically refresh the retained gateway-override topics so HA / dashboards
        // reflect active overrides even when no new override frame arrived this minute.
        if (DUE(timerMQTToverridepublish)) publishActiveOverrides();
        // F3 (TASK-874): backstop re-assert of the retained availability birth.
        // The on-connect birth can be lost (async outbox full at CONNACK); without
        // a re-assert the retained LWT "offline" strands the whole device
        // "unavailable" in HA while the link stays up. publishBirthOnline() bypasses
        // the heap/throttle gate so a low-heap moment cannot drop it again.
        if (DUE(timerMQTTbirthreassert)) publishBirthOnline();
      }
      else
      { //onMqttDisconnect cleared the live flag — wait for next reconnect (42s).
        //RESTART_TIMER stays here (not in the callback) because timerMQTTwaitforconnect
        //is a handleMQTT()-local DECLARE_TIMER_SEC and only in scope on this path.
        RESTART_TIMER(timerMQTTwaitforconnect);
        stateMQTT = MQTT_STATE_WAIT_FOR_RECONNECT;
        MQTTDebugTln(F("Next State: MQTT_STATE_WAIT_FOR_RECONNECT"));
      }
    break;

    case MQTT_STATE_WAIT_CONNECTION_ATTEMPT:
      //non-blocking wait for the async connect to land; retry after the backoff
      if  DUE(timerMQTTdebugwaitconnectionattempt) MQTTDebugTln(F("MQTT State: MQTT_WAIT_CONNECTION_ATTEMPT"));
      if (MQTTclient.connected())
      {
        // onMqttConnect should have advanced us already; guard against a missed
        // edge by syncing here.
        stateMQTT = MQTT_STATE_IS_CONNECTED;
      }
      else if (DUE(timerMQTTwaitforretry))
      {
        //async connect did not land in time -> try again
        MQTTDebugTf(PSTR("connect attempt %d not yet connected .. retry\r\n"), reconnectAttempts);
        stateMQTT = MQTT_STATE_TRY_TO_CONNECT;
        MQTTDebugTln(F("Next State: MQTT_STATE_TRY_TO_CONNECT"));
      }
    break;
    
    case MQTT_STATE_WAIT_FOR_RECONNECT:
      //do non-blocking wait (timerMQTTwaitforconnect, 42s), then try to connect again.
      if DUE(timerMQTTdebugwaitforreconnect) MQTTDebugTln(F("MQTT State: MQTT wait for reconnect"));
      if (DUE(timerMQTTwaitforconnect))
      {
        //remember when you tried last time to reconnect
        RESTART_TIMER(timerMQTTwaitforretry);
        reconnectAttempts = 0;
        // F2 (TASK-873): re-enter INIT (not TRY_TO_CONNECT) so platformResolveHost()+
        // setServer() re-run every reconnect cycle. Recovers a boot-time DNS miss
        // (resolver/mDNS not yet up), a broker that changed IP via DHCP, and a
        // first INIT pass that landed in MQTT_STATE_ERROR with no server ever set.
        stateMQTT = MQTT_STATE_INIT;
        MQTTDebugTln(F("Next State: MQTT_STATE_INIT"));
      }
    break;

    case MQTT_STATE_ERROR:
      if DUE(timerMQTTdebugerrorstate) MQTTDebugTln(F("MQTT State: MQTT ERROR, wait for next reconnect (42s) before trying again"));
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
  // Backstop sync: onMqttConnect/onMqttDisconnect are the authoritative writers
  // of state.mqtt.bConnected (they fire from MQTTclient.loop()), but mirror the
  // live client flag here too so a missed callback edge cannot leave the rest of
  // the firmware reading a stale value.
  state.mqtt.bConnected = MQTTclient.connected();
} // handleMQTT()

// Last disconnect reason captured by onMqttDisconnect(), surfaced by
// PrintMQTTError() (espMqttClient has no PubSubClient-style state() code).
static espMqttClientTypes::DisconnectReason lastMqttDisconnectReason =
    espMqttClientTypes::DisconnectReason::TCP_DISCONNECTED;

void PrintMQTTError(){
  MQTTDebugln();
  // TASK-1664: a publish or subscribe that espMqttClient refuses while the link
  // is up is not a disconnect. mqttPublishRaw() refuses a packet when the heap
  // has no room for it, the library when the largest free block is below EMC_MIN_FREE_MEMORY.
  // Printing lastMqttDisconnectReason here would repeat a stale reason.
  if (MQTTclient.connected()) {
    MQTTDebugTf(PSTR("Error: MQTT packet not queued (connected, maxblk=%u free=%u)\r\n"),
                (unsigned)platformMaxFreeBlock(), (unsigned)platformFreeHeap());
    return;
  }
  switch (lastMqttDisconnectReason)
  {
    case espMqttClientTypes::DisconnectReason::USER_OK:
      MQTTDebugTln(F("Error: MQTT user disconnect"));break;
    case espMqttClientTypes::DisconnectReason::MQTT_UNACCEPTABLE_PROTOCOL_VERSION:
      MQTTDebugTln(F("Error: MQTT connect bad protocol"));break;
    case espMqttClientTypes::DisconnectReason::MQTT_IDENTIFIER_REJECTED:
      MQTTDebugTln(F("Error: MQTT connect bad client id"));break;
    case espMqttClientTypes::DisconnectReason::MQTT_SERVER_UNAVAILABLE:
      MQTTDebugTln(F("Error: MQTT connect unavailable"));break;
    case espMqttClientTypes::DisconnectReason::MQTT_MALFORMED_CREDENTIALS:
      MQTTDebugTln(F("Error: MQTT connect bad credentials"));break;
    case espMqttClientTypes::DisconnectReason::MQTT_NOT_AUTHORIZED:
      MQTTDebugTln(F("Error: MQTT connect unauthorized"));break;
    case espMqttClientTypes::DisconnectReason::TLS_BAD_FINGERPRINT:
      MQTTDebugTln(F("Error: MQTT TLS bad fingerprint"));break;
    case espMqttClientTypes::DisconnectReason::TCP_DISCONNECTED:
      MQTTDebugTln(F("Error: MQTT TCP disconnected"));break;
    default: MQTTDebugTln(F("Error: MQTT unknown error"));
  }
}

// =====================================================================
// espMqttClient async event handlers (TASK-865.7 / ADR-123 Phase 2)
// =====================================================================

// Birth + subscribe + republish + versioninfo. PubSubClient ran this inline in
// MQTT_STATE_TRY_TO_CONNECT once connect() returned true; with the async client
// it runs here, when the broker's CONNACK actually lands. sessionPresent is
// unused (we always setCleanSession(true)).
// --- connStage (TASK-1757) ---------------------------------------------------
// The connect burst used to queue ~17 packets inside onMqttConnect (up to ~30
// with a PIC). Queueing them is cheap; transmitting them in one go is not: the
// boot connect trace (beta.171) showed the heap fall 30-50 KB in the 50-150 ms
// in which they were sent, and with a browser loading the UI at the same time
// that reached 2.9 KB, below CRITICAL. onMqttConnect now sends only the birth
// and the two command subscriptions; connStageTick() sends the rest in five
// portions. A portion goes only when the previous one has left the outbox, the
// largest block is large enough for a burst, and the
// previous portion is CONN_STAGE_GAP_MS old; after CONN_STAGE_MAX_WAIT_MS it
// goes anyway, so nothing is skipped. Runs in the loop task (espMqttClient is
// pumped from handleMQTT(), UseInternalTask::NO), like onMqttConnect itself.
static void mqttV2MigrationOnConnect();
static bool discoveryCanPublishNow();   // TASK-3705: the Dallas branch of the drip asks it too
constexpr uint32_t CONN_STAGE_MAX_OUTBOX   = 2;        // packets still queued from the previous portion
constexpr uint32_t CONN_STAGE_MIN_BLOCK    = 20480U;   // bytes; bulk only, single publishes: mqttPublishRaw()
constexpr uint32_t CONN_STAGE_GAP_MS       = 200;      // a send dip lasted 50-150 ms in the trace
constexpr uint32_t CONN_STAGE_MAX_WAIT_MS  = 5000;     // then send anyway
static uint8_t  sConnStage   = 0;   // 0 = idle, 1..5 = next portion to send
static uint32_t sConnStageMs = 0;   // millis() of connect or of the last portion

static bool     sConnPaceOn = false;  // post-connect pace window for the SAT publish gate (below)
static uint32_t sConnPaceMs = 0;      // millis() of the CONNACK that opened it
static void connStageStart() { sConnStage = 1; sConnStageMs = millis(); sConnPaceOn = true; sConnPaceMs = sConnStageMs; startStaleOverrideClear(); }
static void connStageReset() { sConnStage = 0; sConnPaceOn = false; }
bool mqttConnectPortionsBusy() { return sConnStage != 0; }   // TASK-3705: the PIC settings still go out as portion 3

// True when the next portion may go now.
static bool connStageReady(uint32_t nowMs, uint32_t outbox, uint32_t maxBlock) {
  uint32_t waited = nowMs - sConnStageMs;
  if (waited >= CONN_STAGE_MAX_WAIT_MS) return true;
  return waited >= CONN_STAGE_GAP_MS && outbox <= CONN_STAGE_MAX_OUTBOX && maxBlock >= CONN_STAGE_MIN_BLOCK;
}

// ADR-265 cut 3 (TASK-2949.8): the connect portions also ask the shared pacer, on top of the old connStageReady() condition
// (outbox, block, gap and the 5 s bound all stay, as a hard AND: the pacer never lets a portion go earlier than before). A portion
// is counted once when the pacer holds it back (sConnPaceNo) and once more when the 5 s bound lets it go without a yes
// (sConnPaceLive). With the switch off (kMqttPaceConnOn or state.debug.bPaceConn false) connStageReady() decides alone, as before.
static uint32_t sConnPaceNo = 0;
static uint32_t sConnPaceLive = 0;
static bool     sConnPaceNoCounted = false;
uint32_t connPaceNoCount()   { return sConnPaceNo; }
uint32_t connPaceLiveCount() { return sConnPaceLive; }
static void connPaceCountNo() { if (!sConnPaceNoCounted) { sConnPaceNoCounted = true; ++sConnPaceNo; } }
static bool connStagePaceReady(uint32_t nowMs) {
  // The old condition stays a hard AND (ADR-265 review of cut 3: no gate lets more through than before, the connect window is
  // where the large dips sit): the pacer can only hold a portion back, and its counters see the portions it held back or let go.
  if (!connStageReady(nowMs, (uint32_t)MQTTclient.queueSize(), platformMaxFreeBlock())) return false;
  const uint32_t waited = nowMs - sConnStageMs;
  if (waited >= CONN_STAGE_MAX_WAIT_MS) {
    if (!mqttPaceAllows()) { connPaceCountNo(); ++sConnPaceLive; }
    return true;
  }
  if (mqttPaceAllows()) return true;
  connPaceCountNo();
  return false;
}

static void connStageTick() {
  if (sConnStage == 0) return;
  if (!MQTTclient.connected()) { connStageReset(); return; }
  const bool ready = (kMqttPaceConnOn && state.debug.bPaceConn)
      ? connStagePaceReady(millis())
      : connStageReady(millis(), (uint32_t)MQTTclient.queueSize(), platformMaxFreeBlock());
  if (!ready) return;
  sConnPaceNoCounted = false;   // the next portion is counted afresh
  switch (sConnStage) {
    case 1:
      // TASK-410 / ADR-084: briefly subscribe to the six deprecated OT-bus topics so
      // the broker delivers any lingering retained payloads from pre-2.0.0 firmware.
      // The callback clears them; mqttV2MigrationTick() closes the window.
      mqttV2MigrationOnConnect();
      break;
    case 2:
      sendMQTTversioninfo();
      break;
    case 3:
      publishAllPICsettings();
      break;
    case 4:
      publishCommandDroppedState();      // TASK-1439: replaces a retained ON left from before a reboot
      // TASK-692 port: republish the retained CSV after every reconnect. TASK-3705: refused = the minute tick retries.
      if (publishBoilerUnsupportedMsgids()) clearBoilerUnsupportedDirty();
      else markBoilerUnsupportedDirty();
      break;
    default: {
      // TASK-3000: the two support lists (up to a few hundred bytes each) in a portion of their own, after the outbox drained.
      // A list this portion could not send (heap, a forced portion that mqttPublishRaw() refuses) is marked for the minute tick.
      const uint8_t all  = OT_SUPPORT_LIST_BOILER | OT_SUPPORT_LIST_THERMOSTAT | OT_SUPPORT_LIST_OVERRIDE;
      const uint8_t done = publishOtSupportMsgidLists(all);
      clearOtSupportListsDirty(done);
      markOtSupportListsDirty((uint8_t)(all & ~done));
      break;
    }
  }
  DebugTf(PSTR("[HEAP] connect stage %u: free=%u max_block=%u\r\n"), (unsigned)sConnStage, platformFreeHeap(), platformMaxFreeBlock());
  connTraceSample();  // TASK-1757
  sConnStageMs = millis();
  sConnStage = (sConnStage >= 5) ? 0 : (uint8_t)(sConnStage + 1);
}

// TASK-1991: the sweep started in connStageStart() runs after the five portions, one empty retained message per
// pass at least 100 ms apart and only while the outbox is shallow (TASK-2004: 26 small retained publishes in one go
// dipped the free heap ~50 KB on a board without PSRAM). About 40 labels, so the sweep ends a few seconds after connect.
constexpr uint32_t OVR_CLEAR_GAP_MS = 100;
static uint32_t sOvrClearMs = 0;

// ADR-265 cut 4 (TASK-2949.9): the stale override sweep and the hourly stats ask the shared pacer. One gate state per producer:
// the first refusal of a step is counted once (no), a step that goes after MQTT_PACE_MAX_WAIT_MS without a yes is counted once
// more (live) and the wait starts afresh. The sweep keeps its old outbox limit (CONN_STAGE_MAX_OUTBOX) as a hard AND, the pacer
// comes on top; the stats had no outbox gate before and now get the pacer (stricter). With the switch off (kMqttPaceTailOn or
// state.debug.bPaceTail false) both behave as before the cut.
struct PaceGate { uint32_t since = 0; bool counted = false; uint32_t no = 0; uint32_t live = 0; };
static bool paceGateStep(PaceGate& g, uint32_t now);   // own prototype: the builder's auto-prototype would sit above the struct (tests/test_ino_prototype_hoisting.py)
static bool paceGateStep(PaceGate& g, uint32_t now) {
  if (mqttPaceAllows()) { g.since = 0; g.counted = false; return true; }
  if (!g.counted) { g.counted = true; ++g.no; }
  if (g.since == 0) g.since = now ? now : 1;
  if ((uint32_t)(now - g.since) >= MQTT_PACE_MAX_WAIT_MS) { g.since = 0; g.counted = false; ++g.live; return true; }
  return false;
}
static PaceGate sOvrPaceGate;
static PaceGate sStatsPaceGate;
uint32_t ovrPaceNoCount()    { return sOvrPaceGate.no; }
uint32_t ovrPaceLiveCount()  { return sOvrPaceGate.live; }
uint32_t statsPaceNoCount()  { return sStatsPaceGate.no; }
uint32_t statsPaceLiveCount(){ return sStatsPaceGate.live; }

static void staleOverrideClearTick() {
  if (sConnStage != 0) return;
  const uint32_t now = millis();
  if ((uint32_t)(now - sOvrClearMs) < OVR_CLEAR_GAP_MS) return;
  // The old condition stays a hard AND (ADR-265 review of cut 4): the pacer gate comes on top, it never lets more through than before.
  if ((uint32_t)MQTTclient.queueSize() > CONN_STAGE_MAX_OUTBOX) return;
  if (kMqttPaceTailOn && state.debug.bPaceTail && !paceGateStep(sOvrPaceGate, now)) return;
  if (staleOverrideClearStep()) sOvrClearMs = now;
}
// Post-connect pace window (TASK-1757, beta.215 probes): right after CONNACK the SAT
// always-on state set (~14 topics, first pass after a connect) was queued in one
// pass and espMqttClient sent the whole outbox in one MQTTclient.loop(): free heap
// fell 32-36 KB there, to 11-18 KB with a page load on top. The SAT publish gate
// (TASK-1339, SATmqttPublish.cpp satOutboxFull()) asks this function: while the
// window is open a SAT publish waits for the same conditions as a connStage
// portion (outbox <= CONN_STAGE_MAX_OUTBOX, largest block >= CONN_STAGE_MIN_BLOCK),
// so the set leaves a few packets per pass. Nothing is dropped: a held publish keeps
// its shadow and is retried on the next pass. The window closes when the connStage
// portions are done and the outbox is shallow, or CONN_PACE_MAX_MS after CONNACK at
// the latest, and reopens on every connect. Loop task only.
constexpr uint32_t CONN_PACE_MAX_MS = 60000;   // hard end, so a stuck low block cannot hold SAT publishes
bool mqttConnectPaceHold() {
  if (!sConnPaceOn) return false;
  if (millis() - sConnPaceMs >= CONN_PACE_MAX_MS) { sConnPaceOn = false; return false; }
  const bool hold = (uint32_t)MQTTclient.queueSize() > CONN_STAGE_MAX_OUTBOX ||
                    platformMaxFreeBlock() < CONN_STAGE_MIN_BLOCK;
  if (!hold && sConnStage == 0) sConnPaceOn = false;   // portions sent and the outbox is shallow: window done
  return hold;
}
// --- end connStage -----------------------------------------------------------

// TASK-1778 begin: a SUBSCRIBE that espMqttClient refuses at connect is retried. The library refuses every
// packet while its largest free block (max of heap and PSRAM) is below EMC_MIN_FREE_MEMORY = 2048 B
// (platformio.ini; espMqttClient Helpers.h, Packets/Packet.cpp), which a board without PSRAM reaches in the connect burst.
// With a clean session a refused command SUBSCRIBE left every MQTT command dead until the next reconnect.
static bool     mqttSubCmdPending   = false;   // <namespace>/# not subscribed yet
static bool     mqttSubHaPending    = false;   // homeassistant/status not subscribed yet
static uint32_t mqttSubRetryLastMs  = 0;

static bool mqttSubscribeCommandTopic() {
  char topic[MQTT_TOPIC_MAX_LEN];
  strlcpy(topic, MQTTSubNamespace, sizeof(topic));
  strlcat(topic, "/#", sizeof(topic));
  MQTTDebugTf(PSTR("Subscribe to MQTT: TopicId [%s]\r\n"), topic);
  const bool ok = MQTTclient.subscribe(topic, 0) != 0;   // packetId 0 == refused / not queued
  if (ok) MQTTDebugTf(PSTR("MQTT: Subscribed successfully to TopicId [%s]\r\n"), topic);
  else    MQTTDebugTf(PSTR("MQTT: Subscribe TopicId [%s] FAILED, retried while connected\r\n"), topic);
  return ok;
}

// Connected-state loop: at most one attempt per second until both topics are subscribed. A refused attempt
// costs nothing (the library refuses before it allocates). Cleared on success; set again on every connect.
static void mqttRetryPendingSubscribes() {
  if (!mqttSubCmdPending && !mqttSubHaPending) return;
  if ((uint32_t)(millis() - mqttSubRetryLastMs) < 1000UL) return;
  mqttSubRetryLastMs = millis();
  if (mqttSubCmdPending && mqttSubscribeCommandTopic()) mqttSubCmdPending = false;
  if (mqttSubHaPending && MQTTclient.subscribe("homeassistant/status", 0) != 0) mqttSubHaPending = false;
}
// TASK-1778 end

static void onMqttConnect(bool sessionPresent) {
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryEvMqttConn(true, sessionPresent ? 1 : 0);   // TASK-1473
#endif
  (void)sessionPresent;
  if (sBootHeapState == BOOTHEAP_RUN) {
    bootHeapPhase(PSTR("connect"));  // TASK-1339: closes wait-mqtt
    connTraceBegin();                // TASK-1757: trace the connect phase from here
  }
  heapBurstOpen();  // TASK-1339 diagnostics: windowed heap minimum over the connect burst
  reconnectAttempts = 0;
  state.mqtt.bConnected = true;
  stateMQTT = MQTT_STATE_IS_CONNECTED;
  MQTTDebugln(F(" .. connected\r"));
  Debugln(F("MQTT connected"));
  MQTTDebugTln(F("Next State: MQTT_STATE_IS_CONNECTED"));

  // Birth message (retained "online" on the HA availability topic).
  // F3 (TASK-874): gate-bypassing publish so a low-heap CONNACK cannot drop the
  // birth and strand HA at the retained LWT "offline". A periodic re-assert in
  // MQTT_STATE_IS_CONNECTED backstops a transient outbox-full at this instant.
  publishBirthOnline();
  DebugTf(PSTR("[HEAP] post-birth: free=%u max_block=%u\r\n"), platformFreeHeap(), platformMaxFreeBlock());
  connProbe(CPROBE_CONN_BIRTH);  // TASK-1757 AC3

  // Republish OT retained topics and reset discovery only if offline long enough
  // that the broker may have lost its retained state (e.g. broker restart without
  // persistence). Short outages are network blips — broker still holds everything.
  // iLastConnectedMs == 0 means never connected (first boot): skip republish.
  {
    uint32_t offlineMs = (state.mqtt.iLastConnectedMs > 0)
                         ? (millis() - state.mqtt.iLastConnectedMs)
                         : 0;
    if (offlineMs > MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS) {
      DebugTf(PSTR("[MQTT] offline %lums > threshold — broker may have restarted; republishing values + resetting discovery\r\n"), (unsigned long)offlineMs);
      requestMQTTRepublishAll();
      // Broker restart assumed: retained discovery configs may be gone (ADR-100).
      clearMQTTConfigDone();
      clearMQTTConfigPending();
      publishNonOTDiscoveryConfigs();
    } else {
      DebugTf(PSTR("[MQTT] offline %lums <= threshold, broker retains topics — skipping republish\r\n"), (unsigned long)offlineMs);
      // TASK-3259: a broker restart WITHOUT persistence inside the threshold lost the retained SAT echo topics all the same. A real reconnect
      // (not the first connect after boot: the boot echo covers that) lets SAT answer it; SAT spaces and paces it (SATcontrol.ino).
      if (state.mqtt.iLastConnectedMs > 0) satNoteMqttReconnect();
    }
  }
  DebugTf(PSTR("[HEAP] post-republish: free=%u max_block=%u\r\n"), platformFreeHeap(), platformMaxFreeBlock());

  //Subscribe to topics (TASK-1778: a refused one is retried from the connected state)
  mqttSubRetryLastMs = millis();
  mqttSubCmdPending = !mqttSubscribeCommandTopic();
  if (mqttSubCmdPending) PrintMQTTError();
  mqttSubHaPending = (MQTTclient.subscribe("homeassistant/status", 0) == 0);
  DebugTf(PSTR("[HEAP] post-subscribe: free=%u max_block=%u\r\n"), platformFreeHeap(), platformMaxFreeBlock());
  connProbe(CPROBE_CONN_SUBS);   // TASK-1757 AC3
  connTraceSample();  // TASK-1757
  // TASK-1757: the rest of the connect burst (V2 migration subscribes, version
  // info, PIC settings, command_retry_exceeded, unsupported_msgids) leaves in
  // portions from connStageTick(), so it is not transmitted in one go.
  connStageStart();
}

// Disconnect / connect-refused. Records the reason for PrintMQTTError() and
// clears the connected flag. It does NOT drive the state machine: the timer
// restarts (timerMQTTwaitforconnect) live inside handleMQTT() where the
// DECLARE_TIMER_SEC locals are in scope. The next handleMQTT() tick observes
// !connected() and takes the matching branch:
//   - from MQTT_STATE_IS_CONNECTED -> RESTART_TIMER + WAIT_FOR_RECONNECT (42s)
//   - from MQTT_STATE_WAIT_CONNECTION_ATTEMPT -> retry after the per-attempt
//     backoff, with the 5-attempts-then-42s fallback preserved.
static void onMqttDisconnect(espMqttClientTypes::DisconnectReason reason) {
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryEvMqttConn(false, (uint8_t)reason);   // TASK-1473
#endif
  lastMqttDisconnectReason = reason;
  state.mqtt.bConnected = false;
  connStageReset();  // TASK-1757: the next connect starts the portions again
  PrintMQTTError();
}

// ADR-104 Decision item 7: monotonic publish-success counter. Each
// sendMQTTData() success path increments this exactly once. OTPublishGate
// callers capture pre/post values to determine whether any send landed during
// their frame and commit the matching mqttPendingSlot accordingly.
uint32_t mqttSendSuccessCount = 0;

// TASK-1339: packets queued in the outbox, for the SAT publish gate (SATmqttPublish.cpp,
// declared in SATmqttPublish.h). O(n) list walk under the client mutex.
uint32_t mqttOutboxDepth() { return (uint32_t)MQTTclient.queueSize(); }

// ADR-265 (TASK-2949.6): the shared pacer for deferrable bulk publishers. A QoS 0 packet leaves the outbox once it is
// written, so this bounds what our producers have waiting, not what already sits in lwIP. Loop task only.
// Constants and the switch: SATmqttPublish.h.
bool mqttPaceSatEnabled() { return state.debug.bPaceSat; }
bool mqttPaceAllows() {
  if ((uint32_t)MQTTclient.queueSize() > MQTT_PACE_MAX_OUTBOX) return false;
  if (platformMaxFreeBlock() < MQTT_PACE_MIN_BLOCK) return false;
  return true;
}

/*
  topic:  <string> , sensor topic, will be automatically prefixed with <mqtt topic>/value/<node_id>
  json:   <string> , payload to send
  retain: <bool> , retain mqtt message
*/
bool sendMQTTData(const char* topic, const char *json, const bool retain)
{
  if (!settings.mqtt.bEnable) return false;
  if (!mqttPublishAllowed) return false;
  if (!isUplinkUp()) return false;               // TASK-3617: the link is down, drop before any formatting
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
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryMute(true);    // TASK-2901: telnet only, the EV_MQTT_PUB event below records the publish
#endif
  MQTTDebugTf(PSTR("Sending MQTT: server %s:%d => TopicId [%s] --> Message [%s]\r\n"), settings.mqtt.sBroker, settings.mqtt.iBrokerPort, full_topic, json);
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryMute(false);
#endif
  const size_t payloadLen = strlen(json);
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryEvMqttPub(topic, json);   // TASK-1473
#endif
  // espMqttClient frames atomically (copies topic+payload into its Outbox); the
  // TASK-770 disconnect-on-truncated-write guard is obsolete.
  if (!mqttPublishRaw(full_topic, reinterpret_cast<const uint8_t*>(json), payloadLen, retain)) {
    PrintMQTTError();
    return false;
  }
  // ADR-104 Decision item 7: no auto-commit of pending slot updates inside
  // sendMQTTData. Bit/byte slots commit-or-discard in their per-helper publish
  // path; the normal-msgId mqttPendingSlot is committed-or-discarded by the
  // OTPublishGate caller using the mqttSendSuccessCount delta to detect
  // whether any send landed during the frame.
  // NOTE (TASK-865.7): mqttSendSuccessCount now counts publishes QUEUED into the
  // espMqttClient Outbox, not bytes confirmed on the wire (the async client has
  // no synchronous "sent" signal). The OTPublishGate slot-commit semantics are
  // unchanged: a queued publish is the commit point.
  ++mqttSendSuccessCount;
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

#if HAS_REMOTE_TELEMETRY
  remoteTelemetryMute(true);    // TASK-2901: telnet only, the EV_MQTT_PUB event below records the publish
#endif
  MQTTDebugTf(PSTR("Sending MQTT: server %s:%d => TopicId [%s] --> Message ["),
              settings.mqtt.sBroker,
              settings.mqtt.iBrokerPort,
              full_topic);
  MQTTDebug(json);
  MQTTDebugln(F("]"));
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryMute(false);
#endif

  // espMqttClient::publish memcpys the payload from RAM, so stage the PROGMEM
  // value into a stack buffer first. These F()-literal payloads are short
  // (birth "online", version strings); MQTT_TOPIC_MAX_LEN is comfortable.
  PGM_P payload = reinterpret_cast<PGM_P>(json);
  char payloadBuf[MQTT_TOPIC_MAX_LEN];
  strlcpy_P(payloadBuf, payload, sizeof(payloadBuf));
  const size_t payloadLen = strlen(payloadBuf);
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryEvMqttPub(topicBuf, payloadBuf);   // TASK-1473
#endif
  if (!mqttPublishRaw(full_topic, reinterpret_cast<const uint8_t*>(payloadBuf), payloadLen, retain)) {
    PrintMQTTError();
    return false;
  }
  // ADR-104 Decision item 7: no auto-commit. See char* overload comment.
  ++mqttSendSuccessCount;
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

// ---------------------------------------------------------------------------
// TEMPORARY MIGRATION CODE -- added in firmware 2.0.0 (2026-04-24) for TASK-410.
//
// Why this exists:
//   Up to and including 1.4.x the OT-bus presence values were published under
//   hardware-specific subtrees (`otgw-pic/*` and `otgw-otdirect/*`). In 2.0.0
//   they moved to the generic `OTGW/value/<uniqueId>/<label>` namespace
//   (see ADR-084, amends ADR-065). Brokers that previously served those
//   topics still hold retained payloads on the old topics, which would
//   otherwise confuse custom consumers and leave ghost state visible forever.
//
//   This block subscribes briefly after each MQTT reconnect, wipes any
//   retained payload it encounters on the deprecated topics, and unsubscribes
//   after a short timeout. Idempotent: no-op on brokers that never saw the
//   pre-2.0.0 firmware.
//
// When can this be removed:
//   Safe to delete once 2.0.0 (or a newer version containing this block) has
//   been in the field long enough that all brokers serving OTGW data have
//   seen at least one reconnect of the 2.0.0+ firmware. Practical target:
//   remove in 2.3.0 at the earliest, or as part of the 3.0.0 cleanup --
//   whichever comes first. Backlog follow-up: TASK-409
//   (remove 2.0.0 retained-cleanup migration helper).
//
//   Do not remove this block unless ADR-084 is superseded by a new ADR that
//   explicitly declares the migration complete.
// ---------------------------------------------------------------------------
static const char kV2Dep0[] PROGMEM = "otgw-pic/boiler_connected";
static const char kV2Dep1[] PROGMEM = "otgw-pic/thermostat_connected";
static const char kV2Dep2[] PROGMEM = "otgw-pic/otgw_connected";
static const char kV2Dep3[] PROGMEM = "otgw-otdirect/boiler_connected";
static const char kV2Dep4[] PROGMEM = "otgw-otdirect/thermostat_connected";
static const char kV2Dep5[] PROGMEM = "otgw-otdirect/ot_online";

static const char * const kV2DeprecatedTopics[] PROGMEM = {
  kV2Dep0, kV2Dep1, kV2Dep2, kV2Dep3, kV2Dep4, kV2Dep5
};
static constexpr size_t kV2DeprecatedCount =
  sizeof(kV2DeprecatedTopics) / sizeof(kV2DeprecatedTopics[0]);

static bool     v2MigrationSubscribed = false;
static uint32_t v2MigrationSubscribeMs = 0;   // millis() at subscribe time
static constexpr uint32_t V2_MIGRATION_WINDOW_MS = 5000;

// Compose "<MQTTPubNamespace>/<leaf>" into outBuf, mirroring what sendMQTTData
// does internally. Leaf is a PROGMEM pointer (read via strlcpy_P / strlcat).
static void v2MigrationBuildFullTopic(char *outBuf, size_t outSize, PGM_P leafProgmem) {
  snprintf_P(outBuf, outSize, PSTR("%s/"), MQTTPubNamespace);
  size_t used = strlen(outBuf);
  if (used < outSize) {
    strlcpy_P(outBuf + used, leafProgmem, outSize - used);
  }
}

static void mqttV2MigrationOnConnect() {
  char fullTopic[MQTT_TOPIC_MAX_LEN];
  for (size_t i = 0; i < kV2DeprecatedCount; ++i) {
    PGM_P leaf = reinterpret_cast<PGM_P>(pgm_read_ptr(&kV2DeprecatedTopics[i]));
    v2MigrationBuildFullTopic(fullTopic, sizeof(fullTopic), leaf);
    MQTTclient.subscribe(fullTopic, 0);
  }
  v2MigrationSubscribed = true;
  v2MigrationSubscribeMs = millis();
  DebugTln(F("V2 migration: subscribed to deprecated topics for retained cleanup"));
}

static bool mqttV2MigrationHandleIfDeprecated(const char* topic) {
  if (!v2MigrationSubscribed) return false;
  char fullTopic[MQTT_TOPIC_MAX_LEN];
  for (size_t i = 0; i < kV2DeprecatedCount; ++i) {
    PGM_P leaf = reinterpret_cast<PGM_P>(pgm_read_ptr(&kV2DeprecatedTopics[i]));
    v2MigrationBuildFullTopic(fullTopic, sizeof(fullTopic), leaf);
    if (strcmp(topic, fullTopic) == 0) {
      // Publish zero-length retained payload => broker deletes the retained
      // entry for this topic (MQTT 3.1.1 section 3.3.1.3).
      mqttPublishRaw(fullTopic, nullptr, 0, /*retain=*/true);
      MQTTclient.unsubscribe(fullTopic);
      DebugTf(PSTR("V2 migration: cleared retained on %s\r\n"), fullTopic);
      return true;
    }
  }
  return false;
}

static void mqttV2MigrationTick() {
  if (!v2MigrationSubscribed) return;
  // Rollover-safe elapsed check: unsigned subtraction wraps correctly so the
  // window closes ~5s after subscribe even across the 49.7-day millis() wrap.
  if ((uint32_t)(millis() - v2MigrationSubscribeMs) < V2_MIGRATION_WINDOW_MS) return;
  char fullTopic[MQTT_TOPIC_MAX_LEN];
  for (size_t i = 0; i < kV2DeprecatedCount; ++i) {
    PGM_P leaf = reinterpret_cast<PGM_P>(pgm_read_ptr(&kV2DeprecatedTopics[i]));
    v2MigrationBuildFullTopic(fullTopic, sizeof(fullTopic), leaf);
    MQTTclient.unsubscribe(fullTopic);
  }
  v2MigrationSubscribed = false;
  DebugTln(F("V2 migration: cleanup window closed, unsubscribed from deprecated topics"));
}
// ---------------------------------------------------------------------------
// END TEMPORARY MIGRATION CODE (TASK-410 / ADR-084)
// ---------------------------------------------------------------------------

//===========================================================================================
// sendDHWWaterTotal(): publishes the cumulative DHW water volume (ADR-176, TASK-1123) as
// dhw_water_total, in litres with one decimal and not retained, like the 1.x line.
// snprintf_P keeps any total inside the buffer. dhwWaterMeter.ino accumulates it; its
// reset calls this directly, so a reset publishes 0 even before the first MsgID 19 sample.
//===========================================================================================
void sendDHWWaterTotal()
{
  if (!settings.mqtt.bEnable) return;
  char msg[24];
  snprintf_P(msg, sizeof(msg), PSTR("%.1f"), dhwWaterTotalL);
  sendMQTTData(F("dhw_water_total"), msg, false);
}

//===========================================================================================
// publishDHWWaterMeter(): the 60 s task's publish, so a restarted Home Assistant refills
// the entity within a minute. Silent until a MsgID 19 sample was taken on this boot
// (TASK-1123 AC#2): on an installation whose masters never ask for that id there is no
// value to report, and a restored total alone does not make one.
// It also announces the entity, just in time as on the 1.x line (ADR-182): the first
// publish after a sample queues the discovery config, and once the drip has published
// it the done bit keeps it from being queued again every minute.
//===========================================================================================
void publishDHWWaterMeter()
{
  if (!settings.mqtt.bEnable) return;
  if (!dhwWaterMeterHasData()) return;
  if (!getMQTTConfigDone(OTGWdhwmeterid)) setMQTTConfigPending(OTGWdhwmeterid);
  sendDHWWaterTotal();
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
  sendMQTTData("otgw-firmware/version", _SEMVER_FULL, true);  // retained: integrations (Homey) read it at pairing; it only changes with a flash (TASK-1348)
  sendMQTTData("otgw-firmware/reboot_count", rebootCountBuf);
  sendMQTTData("otgw-firmware/reboot_reason", lastReset);
  // ADR-113: static, machine-readable hardware-type slug (board class). Retained so
  // HA/UI can select codepath on hardware identity instead of runtime PIC liveness.
  sendMQTTData(F("otgw-firmware/hardware_type"), hardwareTypeName(), true);
  // TASK-865.17: runtime-resolved hardware mode (PIC / OT-Direct / Degraded /
  // Detecting). Plain retained topic alongside hardware_type — no HA-discovery
  // entry (KISS; hardware_type already carries the board-class slug to HA).
  sendMQTTData(F("otgw-firmware/hardware_mode"), hardwareModeName(), true);
  if (isPICEnabled()) {
    sendMQTTDataPic(F("version"), state.pic.sFwversion);
    sendMQTTDataPic(F("deviceid"), state.pic.sDeviceid);
    sendMQTTDataPic(F("firmwaretype"), state.pic.sType);
    sendMQTTDataPic(F("designer"), F("Schelte Bron"));
  }
  // ADR-113 stage 2 (TASK-754): picavailable removed. Selection uses
  // otgw-firmware/hardware_type; liveness uses isPICEnabled(). Deprecation
  // window (one release after alpha.89) has passed.
}

/*
Publish cumulative heap-pressure and drop diagnostics as individual retained
topics under <topTopic>/value/<uniqueid>/otgw-firmware/stats/*. Each metric
lives on its own topic (not bundled in a JSON blob) so consumers can subscribe
to a single counter, expose it as a Home Assistant entity without JSON path
templating, or graph it in Grafana without parsing. sendMQTTData() prepends
MQTTPubNamespace, so uniqueid already scopes the topics per device - multiple
OTGWs on one broker never collide.

Called from doTaskMinuteChanged() under if (hourFlag) per ADR-086 (wall-clock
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

// TASK-692 port (dev TASK-686): publish the boiler unsupported-msgID map as one
// MQTT retained CSV. Payload shape: "<id>R" for read-direction Unknown-Data-Id,
// "<id>W" for write. Examples (typical boiler): "14W,16W,24R,26R,27R,33R,36R".
// Empty bitmap -> "". Single 256-byte stack buffer: realistic boilers flag <20
// msgIDs so the buffer is comfortably large. The (pos + 6 > sizeof) guards
// truncate silently rather than overflow on pathological inputs.
// Returns true when the publish was accepted; otherwise the caller keeps the dirty flag (TASK-3705).
bool publishBoilerUnsupportedMsgids() {
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return false;
  // TASK-696: single PSTR format string with a sep prefix ("" or ",") replaces
  // the previous pos==0 dual-format pattern — one fewer PSTR literal per loop.
  char csv[256] = {0};
  size_t pos = 0;
  for (int i = 0; i <= 255; i++) {
    if (!isBoilerMsgIdUnsupportedRead((uint8_t)i)) continue;
    if (pos + 6 > sizeof(csv)) break;  // 6 = ",NNNR" + NUL
    int n = snprintf_P(csv + pos, sizeof(csv) - pos,
                       PSTR("%s%dR"), pos == 0 ? "" : ",", i);
    if (n < 0) break;
    pos += (size_t)n;
  }
  for (int i = 0; i <= 255; i++) {
    if (!isBoilerMsgIdUnsupportedWrite((uint8_t)i)) continue;
    if (pos + 6 > sizeof(csv)) break;
    int n = snprintf_P(csv + pos, sizeof(csv) - pos,
                       PSTR("%s%dW"), pos == 0 ? "" : ",", i);
    if (n < 0) break;
    pos += (size_t)n;
  }
  return sendMQTTData(F("otgw-firmware/boiler/unsupported_msgids"), csv, true);  // retained
}

// TASK-3000 (gruijter, Robert released it): the rest of GET /api/v2/otgw/ot-support as retained CSV, same shape as
// unsupported_msgids: "<id>R" for every read MsgID, then "<id>W" for every write MsgID.
//   otgw-firmware/boiler/supported_msgids  - the boiler acknowledged it (blAR / blAW)
//   otgw-firmware/thermostat/sent_msgids   - the thermostat sent it (tsR / tsW)
// These bitmaps only grow, so an empty list means "not known yet" and is not published: a retained list on the broker
// is never replaced by "" (TASK-1781 lesson). The buffer is sized from the bit count (at most "255R," per entry), so
// a long list is never cut; it is freed right after espMqttClient copied it into its outbox.
static bool publishMsgidCsv(const __FlashStringHelper* topic, bool (*isRead)(uint8_t), bool (*isWrite)(uint8_t)) {
  size_t n = 0;
  for (int i = 0; i <= 255; i++) n += (size_t)isRead((uint8_t)i) + (size_t)isWrite((uint8_t)i);
  if (n == 0) return true;   // nothing known yet: keep what the broker retains
  const size_t cap = n * 5 + 1;
  char* csv = (char*)malloc(cap);
  if (!csv) return false;   // retried at the next minute tick (the dirty bit stays)
  size_t pos = 0;
  for (uint8_t pass = 0; pass < 2; pass++) {
    for (int i = 0; i <= 255; i++) {
      if (!(pass == 0 ? isRead : isWrite)((uint8_t)i)) continue;
      const int w = snprintf_P(csv + pos, cap - pos, PSTR("%s%d%c"), pos == 0 ? "" : ",", i, pass == 0 ? 'R' : 'W');
      if (w > 0) pos += (size_t)w;
    }
  }
  const bool ok = sendMQTTData(topic, csv, true);  // retained
  free(csv);
  return ok;
}

uint8_t publishOtSupportMsgidLists(uint8_t lists) {
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return 0;
  uint8_t done = 0;
  if ((lists & OT_SUPPORT_LIST_BOILER) &&
      publishMsgidCsv(F("otgw-firmware/boiler/supported_msgids"), isBoilerMsgIdAckedRead, isBoilerMsgIdAckedWrite))
    done |= OT_SUPPORT_LIST_BOILER;
  if ((lists & OT_SUPPORT_LIST_THERMOSTAT) &&
      publishMsgidCsv(F("otgw-firmware/thermostat/sent_msgids"), isThermostatMsgIdSentRead, isThermostatMsgIdSentWrite))
    done |= OT_SUPPORT_LIST_THERMOSTAT;
  // TASK-3033: retained true/false once a TT=/TC= override has been judged; before that nothing is published (an
  // unknown verdict must not read as "works").
  if (lists & OT_SUPPORT_LIST_OVERRIDE) {
    const uint8_t v = getOtOverrideVerdict();
    if (v == 0 || sendMQTTData(F("otgw-firmware/thermostat/override_refused"), v == 2 ? "true" : "false", true))
      done |= OT_SUPPORT_LIST_OVERRIDE;
  }
  return done;
}

// TASK-2004: the 26 hourly stats used to go out back to back from doTaskMinuteChanged(). On a board without PSRAM
// (bench .61, 2026-11-16) the free heap fell by ~44 KB inside that burst (50,264 -> 6,484 B at 16:00:00, 26/26
// topics on the broker, no other publish in that second). They now go out one per loop pass, at least
// STATS_PACE_MS apart, so the broker's ACKs free each send's buffers before the next one. A stat waits while
// canPublishMQTT() blocks (heap CRITICAL) instead of being dropped. The value is read when it is sent.
static constexpr uint8_t  STATS_COUNT    = 26;
static constexpr uint8_t  STATS_IDLE     = 0xFF;
static constexpr uint32_t STATS_PACE_MS  = 100;
static uint8_t  statsPaceIdx    = STATS_IDLE;   // next stat to send, STATS_IDLE when no round runs
static uint32_t statsPaceLastMs = 0;

// Publish stat i (0 .. STATS_COUNT-1); false past the last one.
static bool publishStatAt(uint8_t i) {
  switch (i) {
    case  0: publishStatU32(F("otgw-firmware/stats/ws_drops"), (unsigned long)state.heapdiag.iWsDropsTotal); return true;
    case  1: publishStatU32(F("otgw-firmware/stats/mqtt_drops"), (unsigned long)state.heapdiag.iMqttDropsTotal); return true;
    case  2: publishStatU32(F("otgw-firmware/stats/enter_low"), (unsigned long)state.heapdiag.iEnteredLowCount); return true;
    case  3: publishStatU32(F("otgw-firmware/stats/enter_warning"), (unsigned long)state.heapdiag.iEnteredWarningCount); return true;
    case  4: publishStatU32(F("otgw-firmware/stats/enter_critical"), (unsigned long)state.heapdiag.iEnteredCriticalCount); return true;
    case  5: publishStatU32(F("otgw-firmware/stats/drip_burst_skip"), (unsigned long)state.heapdiag.iDripActiveBurstSkipCount); return true;
    case  6: publishStatU32(F("otgw-firmware/stats/drip_cooldown_skip"), (unsigned long)state.heapdiag.iDripCooldownSkipCount); return true;
    case  7: publishStatU32(F("otgw-firmware/stats/drip_slowmode"), (unsigned long)state.heapdiag.iDripSlowModeCount); return true;
    case  8: publishStatU32(F("otgw-firmware/stats/free_heap"), (unsigned long)platformFreeHeap()); return true;
    case  9: publishStatU32(F("otgw-firmware/stats/max_block"), (unsigned long)platformMaxFreeBlock()); return true;
    case 10: publishStatU32(F("otgw-firmware/stats/frag_pct"), (unsigned long)getHeapFragmentation()); return true;
    case 11: publishStatU32(F("otgw-firmware/stats/disc_verify_runs"), (unsigned long)state.discovery.iVerifyRunCount); return true;
    case 12: publishStatU32(F("otgw-firmware/stats/disc_republish_triggered"), (unsigned long)state.discovery.iRepublishTriggeredCount); return true;
    case 13: publishStatU32(F("otgw-firmware/stats/disc_last_missing"), (unsigned long)state.discovery.iLastMissingCount); return true;
    case 14: publishStatU32(F("otgw-firmware/stats/disc_last_orphan"), (unsigned long)state.discovery.iLastOrphanCount); return true;
    case 15: publishStatU32(F("otgw-firmware/stats/disc_published_topics"), (unsigned long)state.discovery.iPublishedTopicCount); return true;
    case 16: publishStatU32(F("otgw-firmware/stats/disc_last_verify_epoch"), (unsigned long)state.discovery.iLastVerifyEpoch); return true;
    case 17: publishStatU32(F("otgw-firmware/stats/disc_last_daily_heal_epoch"), (unsigned long)state.discovery.iLastDailyHealEpoch); return true;
    case 18: publishStatU32(F("otgw-firmware/stats/min_max_block"), (unsigned long)state.heapdiag.iMinMaxBlock); return true;
    case 19: publishStatU32(F("otgw-firmware/stats/min_free_heap"), (unsigned long)getMinFreeHeap()); return true;
    case 20: publishStatU32(F("otgw-firmware/stats/max_loop_gap_ms"), (unsigned long)state.heapdiag.iMaxLoopGapMs); return true;
    case 21: publishStatU32(F("otgw-firmware/stats/maxblock_lt2k"), (unsigned long)state.heapdiag.aMaxBlockBucket[0]); return true;
    case 22: publishStatU32(F("otgw-firmware/stats/maxblock_lt4k"), (unsigned long)state.heapdiag.aMaxBlockBucket[1]); return true;
    case 23: publishStatU32(F("otgw-firmware/stats/maxblock_lt8k"), (unsigned long)state.heapdiag.aMaxBlockBucket[2]); return true;
    case 24: publishStatU32(F("otgw-firmware/stats/maxblock_lt16k"), (unsigned long)state.heapdiag.aMaxBlockBucket[3]); return true;
    case 25: publishStatU32(F("otgw-firmware/stats/maxblock_ge16k"), (unsigned long)state.heapdiag.aMaxBlockBucket[4]); return true;
    default: return false;
  }
}

// Hourly entry point (ADR-086, doTaskMinuteChanged): starts a paced round. A round still running is restarted.
void sendMQTTheapdiag(){
  if (!settings.mqtt.bEnable) return;
  if (!state.mqtt.bConnected) return;
  statsPaceIdx    = 0;
  statsPaceLastMs = millis() - STATS_PACE_MS;   // the first stat may go out on this loop pass
}

// Called every loop pass: sends at most one stat.
void loopMQTTStatsPacer(){
  if (statsPaceIdx == STATS_IDLE) return;
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) { statsPaceIdx = STATS_IDLE; return; }  // next hour
  const uint32_t now = millis();
  if ((uint32_t)(now - statsPaceLastMs) < STATS_PACE_MS) return;
  if (getHeapHealth() == HEAP_CRITICAL) return;   // wait; canPublishMQTT() would drop it
  if (kMqttPaceTailOn && state.debug.bPaceTail && !paceGateStep(sStatsPaceGate, now)) return;   // ADR-265 cut 4
  statsPaceLastMs = now;
  if (!publishStatAt(statsPaceIdx) || ++statsPaceIdx >= STATS_COUNT) statsPaceIdx = STATS_IDLE;
}

// ADR-084: OT-bus presence values (boiler_connected, thermostat_connected,
// otgw_connected) are published only under the generic
// OTGW/value/<uniqueId>/<label> namespace. Hardware-specific duplicates that
// used to live under otgw-pic/* and otgw-otdirect/* have been removed in
// 2.0.0. See also the V2 migration helpers below for retained cleanup of
// pre-2.0.0 payloads on the deprecated topics.
static void publishBoilerConnectedState()
{
  sendMQTTData(F("boiler_connected"), CCONOFF(state.otBus.bBoilerState));
}

static void publishThermostatConnectedState()
{
  sendMQTTData(F("thermostat_connected"), CCONOFF(state.otBus.bThermostatState));
}

static void publishOTGWConnectedState()
{
  // ADR-102: OT-bus liveness drives only the otgw_connected sensor. The base
  // namespace topic is the HA avty_t and is owned solely by the MQTT
  // birth/LWT mechanism (birth "online" on connect, broker LWT "offline").
  sendMQTTData(F("otgw_connected"), CCONOFF(state.otBus.bOnline));
}

/*
Publish state information of PIC firmware version information to MQTT broker.
*/
void sendMQTTstateinformation(){
  publishBoilerConnectedState();
  publishThermostatConnectedState();
  if (state.otBus.bGatewayModeKnown) {
    sendMQTTData(F("otgw-pic/gateway_mode"), CCONOFF(state.otBus.bGatewayMode));
  }
  publishOTGWConnectedState();
}

// F3 (TASK-874): publish the retained availability birth "online" to the base
// namespace (== the LWT topic set in MQTT_STATE_INIT). Deliberately BYPASSES the
// canPublishMQTT() heap gate that sendMQTTData() applies: the birth is a 7-byte
// control-plane message and dropping it strands every entity "unavailable" in HA
// behind the retained LWT "offline". Called once from onMqttConnect() and then
// periodically re-asserted while connected, so a transient outbox-full or a
// low-heap moment self-heals on the next tick.
void publishBirthOnline() {
  if (!settings.mqtt.bEnable) return;
  if (!MQTTclient.connected()) return;
  if (!isValidIP(MQTTbrokerIP)) return;
  if (!mqttPublishRaw(MQTTPubNamespace, reinterpret_cast<const uint8_t*>("online"), 6, true)) {
    PrintMQTTError();
  }
}

//===========================================================================================
// Helper functions to reduce duplicated MQTT topic building patterns
//===========================================================================================

/**
 * Publish ON/OFF value to MQTT topic.
 * ADR-104: returns sendMQTTData()'s success so bit/byte publish helpers can
 * commit-or-discard their pending throttle-slot records.
 */
bool publishMQTTOnOff(const char* topic, bool value) {
  return sendMQTTData(topic, value ? "ON" : "OFF");
}

bool publishMQTTOnOff(const __FlashStringHelper* topic, bool value) {
  return sendMQTTData(topic, value ? "ON" : "OFF");
}

// ADR-096 worldview routing + ADR-097 sibling-suffix topic shape.
//
// Each per-source topic represents what the named device sees on the OT bus,
// regardless of which side originated the frame. Topics are sibling leaves
// of the canonical topic (suffix shape per ADR-097, replacing the nested-
// children shape from 2.0.0-alpha):
//
//   <topic>            canonical (boiler-side worldview)
//   <topic>_thermostat value the thermostat sent (T) or received (A under
//                      answer-override, B under pass-through)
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
// sequence by processOT() in OTGW-Core.ino. ADR-103: bAnswerOverride is set
// true only on an A that followed a B (answer-override); a proxy A (no
// preceding B — e.g. MaxTSet/57) keeps it false so its value reaches _boiler
// and canonical instead of being starved. There is no _gateway suffix;
// override visibility is achieved by divergence between _thermostat and
// _boiler, not by a third topic.
//
// The ADR-097 Write-Ack gate (bSlaveEchoesValue) suppresses real-boiler
// Write-Ack frames whose data byte is per-spec undefined; see the gate
// comment inside the function for the OTdata.type vs rsptype distinction.
void publishToSourceTopic(const char* topic, const char* json, byte rsptype)
{
  if (!settings.mqtt.bSeparateSources || !topic || !json) return;
  // ADR-097: skip the source subtopics for MsgIDs where the slave's Write-Ack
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
  // Re-entrancy guard (precautionary). On ESP32 (ADR-128 dropped ESP8266)
  // feedWatchDog() does not yield and doAutoConfigure runs async, so sendMQTTData
  // no longer re-enters this path cooperatively — but the guard is kept cheap so a
  // future yielding publish path cannot overwrite the static buffer mid-publish.
  static bool inUse = false;
  if (inUse) return;
  inUse = true;

  // Worldview routing decision (ADR-096, refined by ADR-103 for proxy A).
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
      toBoiler = !OTdata.bAnswerOverride;  // ADR-103: proxy A (no B) → _boiler too; override A → _thermostat only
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
// TASK-3581: publish one already-announced ID again on the next drip tick (its config payload
// changed, e.g. force_update). An ID that was never announced stays unannounced (JIT, ADR-100).
void requeueMQTTConfigIfDone(const uint8_t MSGid)
{
  if (!getMQTTConfigDone(MSGid)) return;
  bitClear(MQTTautoConfigMap[MSGid >> 5], MSGid & 0x1F);
  setMQTTConfigPending(MSGid);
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
// Pending-bitmap helpers for async drip-discovery (ADR-100).
// MQTTautoCfgPendingMap[8] mirrors MQTTautoConfigMap layout: 8 × uint32_t = 256 bits.
// Setting a bit means "this OT ID needs its discovery config (re-)published".
//===========================================================================================
void clearMQTTConfigPending()
{
  memset(MQTTautoCfgPendingMap, 0, sizeof(MQTTautoCfgPendingMap));
}
//===========================================================================================
// queueNonOTDiscoveryIds() — the SINGLE definition of "which non-bus-seen IDs need a
// discovery config queued" (ADR-171).
//
// These faux IDs never arrive on the OT bus, so JIT publish (ADR-100) can never reach
// them: an ID missing from this list is announced only when something else calls
// markAllMQTTConfigPending(). Both queueing entry points call this helper, so the boot
// set and the republish set cannot drift apart again — they had, and 243/245/251/252/
// 253/254/255 were boot-unreachable, which meant SAT never announced itself to Home
// Assistant on a clean boot until a settings save or a manual republish.
//
// Enforced by evaluate.py::check_non_ot_discovery_single_source.
//===========================================================================================
static void queueNonOTDiscoveryIds()
{
  setMQTTConfigPending(0);                  // climate: thermostat + DHW control
  setMQTTConfigPending(27);                 // number: outside temperature override
  setMQTTConfigPending(OTGWcmddropid);      // 240 TASK-1439 command_dropped + command_retry_exceeded
  if (picTempSensorHasData()) setMQTTConfigPending(OTGWpictempid);      // 239 PIC temperature reading, first valid PR=E (TASK-1940)
  if (dhwWaterMeterHasData()) setMQTTConfigPending(OTGWdhwmeterid);     // 241 DHW water total, just in time (ADR-182)
  setMQTTConfigPending(OTGWhvacid);         // 242 TASK-942 hvac_mode/hvac_action companions
  setMQTTConfigPending(OTGWotdirectid);     // 243 ADR-124 OTDirect flame metrics
  setMQTTConfigPending(OTGWpiccontrolsid);  // 244 resetgateway button + GPIO/LED selects
  setMQTTConfigPending(OTGWs0dataid);       // 245 S0 pulse counters
  setMQTTConfigPending(OTGWdallasdataid);   // 246 Dallas temperature sensors
  setMQTTConfigPending(OTGWheapstatsid);    // 247 heap / discovery statistics
  setMQTTConfigPending(OTGWfwinfoid);       // 248 firmware info
  setMQTTConfigPending(OTGWpicinfoid);      // 249 PIC info
  setMQTTConfigPending(OTGWpicsettingsid);  // 250 PIC settings
  setMQTTConfigPending(OTGWdiag200id);      // 251 SAT / flame diagnostics
  setMQTTConfigPending(OTGWsatcoreid);      // 252 TASK-543 SAT control/PID/cycle/stats
  setMQTTConfigPending(OTGWsatweatherid);   // 253 TASK-543 SAT BLE/pressure/weather
  setMQTTConfigPending(OTGWsatbinaryid);    // 254 TASK-543 SAT binaries + flame status
  setMQTTConfigPending(OTGWsatzoneid);      // 255 TASK-543 dynamic SAT zone discovery
  dripDeviceInfoPending = true;  // ADR-140: first drip entity carries the full single-device block
  sDripCursor = DiscoveryDripCursor();  // TASK-1699: a new pass starts every id at its first slot
}
//===========================================================================================
// publishNonOTDiscoveryConfigs() — queue only the non-OT discovery configs for drip publish.
// Called at boot, top-topic change, and broker restart.
// OT ID configs are NOT queued here; they publish JIT as each MsgID arrives on the bus.
//===========================================================================================
void publishNonOTDiscoveryConfigs()
{
  if (!settings.mqtt.bEnable) return;
  // TASK-648 Task 6: detect topology migration (legacy<->modern scheme change).
  // Compare the stored stamp against the current effective mode. If different,
  // a scheme migration occurred (either via runtime toggle + reboot, or
  // config-file edit + reboot). Arm stale-topic cleanup and force a full
  // discovery republish under the new scheme so HA rebuilds its entity set.
  if (settings.mqtt.bLastPublishedLegacy != settings.mqtt.bLegacyMode) {
    DebugTf(PSTR("[TASK-648] topology migration detected: stamp=%d -> mode=%d; arming stale cleanup\r\n"),
            (int)settings.mqtt.bLastPublishedLegacy, (int)settings.mqtt.bLegacyMode);
    armTopologyCleanup(settings.mqtt.bLastPublishedLegacy);
    markAllMQTTConfigPending();  // republish everything under the new scheme
    // markAllMQTTConfigPending resets dripDeviceInfoPending,
    // so we return here; it will have queued the non-OT IDs too.
    return;
  }
  queueNonOTDiscoveryIds();  // ADR-171: same set markAllMQTTConfigPending() queues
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
// TASK-3579 (2.x port of 1.x TASK-3475, GH #711): true when OT message ID `id` ever carried a
// value on this bus: the boiler acked a read or write, or the thermostat wrote a value. These
// are the persisted per-direction bitmaps (/ot-boiler.json, /ot-thermo.json), so an ID the
// thermostat reads only at boot (ID 6, RBP flags) still counts after a restart. A read request
// that was never answered with a value does not count.
static bool otIdCarriedValueOnBus(uint8_t id)
{
  return isBoilerMsgIdAckedRead(id) || isBoilerMsgIdAckedWrite(id) || isThermostatMsgIdSentWrite(id);
}

// Real OpenTherm message IDs sit below the firmware's pseudo IDs (OTGWpictempid 239 .. 255).
static bool isRealOTMsgId(uint8_t id)
{
  return id < OTGWpictempid;
}

static void markMQTTConfigPendingImpl(bool includeUnseen)
{
  // Mark every OT ID that appears in the PROGMEM discovery tables as pending.
  // Also clears the "published" bitmap so drainOnePendingDiscovery re-publishes.
  // TASK-648 Task 6: arm topology cleanup if the scheme has changed since last publish.
  // This covers the F-key / API force-republish path. publishNonOTDiscoveryConfigs()
  // already calls this function when it detects a migration, so the check is idempotent.
  if (settings.mqtt.bLastPublishedLegacy != settings.mqtt.bLegacyMode) {
    DebugTf(PSTR("[TASK-648] topology migration (via markAll): stamp=%d -> mode=%d\r\n"),
            (int)settings.mqtt.bLastPublishedLegacy, (int)settings.mqtt.bLegacyMode);
    armTopologyCleanup(settings.mqtt.bLastPublishedLegacy);
  }
  clearMQTTConfigDone();
  memset(MQTTautoCfgPendingMap, 0, sizeof(MQTTautoCfgPendingMap));
  for (uint16_t i = 0; i < 256; i++) {
    if (i == OTGWdhwmeterid) continue;   // 241 waits for a MsgID 19 sample: queueNonOTDiscoveryIds() decides (ADR-182)
    if (i == OTGWpictempid) continue;    // 239 waits for a valid PR=E reading: queueNonOTDiscoveryIds() decides (TASK-1940)
    uint16_t sIdx = readSensorIndex(static_cast<uint8_t>(i));
    uint16_t bIdx = readBinSensorIndex(static_cast<uint8_t>(i));
    if (sIdx != MQTT_HA_INDEX_NONE || bIdx != MQTT_HA_INDEX_NONE) {
      // TASK-3579 (GH #711): the daily heal re-announces only real OT IDs that carried a value on
      // this bus, as JIT discovery (ADR-100) would. Without this every table row got a retained
      // config and HA showed entities that stay unknown forever. ID 0 (climate) and 27 (number)
      // come back through queueNonOTDiscoveryIds() below.
      if (!includeUnseen && isRealOTMsgId(static_cast<uint8_t>(i))
          && !otIdCarriedValueOnBus(static_cast<uint8_t>(i))) continue;
      setMQTTConfigPending(static_cast<uint8_t>(i));
    }
  }
  // ADR-171: both callers below then queue the non-bus-seen faux IDs from the shared helper, so
  // that set and the boot set in publishNonOTDiscoveryConfigs() cannot drift. It runs AFTER the memset above;
  // setMQTTConfigPending() is an idempotent bitSet, so overlap with the LUT walk is a no-op.
  // PIC pseudo-IDs carry MQTT_HA_FLAG_IS_PIC_ENTRY and self-skip when isPICEnabled() is false;
  // SAT discovery stays unconditional on this dual-target branch per the TASK-543 decision.
}

// Explicit republish (F-key, REST, settings save, topology migration): every table row.
void markAllMQTTConfigPending()
{
  markMQTTConfigPendingImpl(true);
  queueNonOTDiscoveryIds();
  MQTTDebugTln(F("MQTT discovery: all IDs marked pending for async drip publish"));
}

// TASK-3579 (GH #711): the daily heal (ADR-170) re-announces only what this bus carried.
void markSeenMQTTConfigPending()
{
  markMQTTConfigPendingImpl(false);
  queueNonOTDiscoveryIds();
  MQTTDebugTln(F("MQTT discovery: bus-seen IDs marked pending for async drip publish"));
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
//     direction. Normal (1s) -> Slow: requires >=1s in normal; Slow (10s)
//     -> Normal: requires >=10s in slow.
//  2. Threshold hysteresis (TASK-553 / TASK-555): entry trigger uses the
//     existing discoveryDripHasHeapPressure() predicate; restore trigger
//     uses the companion discoveryDripIsHeapHealthyForRestore() predicate
//     with a deadband above the entry thresholds (1KB on ESP8266, 2KB on
//     ESP32-S3 freeHeap + 1KB maxBlock). Schmitt-trigger pattern prevents
//     a single post-recovery burst from immediately tipping back below
//     the entry threshold.
//  3. K-ticks hysteresis (TASK-553 / TASK-555): restore additionally
//     requires consecutiveHealthyTicks >= 2 — i.e. ~20s of confirmed-
//     healthy heap on the 10s slow-mode cadence — so a transient
//     burst-aligned recovery sample cannot drive a premature restore.
//     Counter is updated once per timer tick (post-DUE) and resets to 0
//     on any unhealthy read or on slow-mode entry.
//===========================================================================================
constexpr uint8_t DISCOVERY_INTERVAL_NORMAL = 1;   // seconds between two discovery configs (TASK-1699: one config per tick)
constexpr uint8_t DISCOVERY_INTERVAL_SLOW   = 10;  // seconds (heap pressure backoff)
constexpr uint8_t DRIP_RESTORE_K_TICKS      = 2;   // TASK-555: consecutive healthy ticks required to restore

static bool discoveryDripHasHeapPressure() {
  // Slow the drip only when both total free heap and the largest allocatable
  // block are genuinely low. The ESP8266 alternative (a HEAP_LOW tier check
  // from TASK-370) was removed with the tier machine under ADR-167/TASK-1036.
  return (platformFreeHeap() < 16384U) && (platformMaxFreeBlock() < 8192U);
}

// Companion to discoveryDripHasHeapPressure(): returns true when heap is
// comfortably above the entry thresholds, with a deadband to prevent thrash
// (TASK-553 / TASK-555). Used together with the K-ticks counter to gate
// slow->normal restoration.
static bool discoveryDripIsHeapHealthyForRestore() {
  // ~12-15% deadband above the entry thresholds (16384/8192). Conservative
  // starting values; the S3 has ~300KB DRAM so thrash is unlikely in field.
  // Tunable post-validation.
  return (platformFreeHeap() >= 18432U) && (platformMaxFreeBlock() >= 9216U);
}

// ADR-170: public wrapper so the daily discovery auto-heal can ask the drip's OWN
// question — "would the drainer run this job at full speed right now?" — instead of
// carrying a second heap constant. Deliberately NOT a new threshold: 1.x used a bare
// ESP.getMaxFreeBlockSize() >= 8000, which is an ESP8266 "20% of heap is contiguous"
// bar and would be both meaningless here and a third heap number on a branch that
// already has two. Delegating also means ADR-167 (retire the tier machine) cannot
// leave a stale literal behind in the auto-heal path.
bool discoveryDripHeapHealthy() { return discoveryDripIsHeapHealthyForRestore(); }

// TASK-1757 (B): the drip skips a tick while more than DRIP_OUTBOX_MAX packets
// wait in the MQTT outbox (the connect burst or a status fan-out still leaving),
// at most DRIP_OUTBOX_MAX_WAITS ticks in a row; then it publishes anyway, so a
// busy outbox delays discovery but never starves it. Nothing is dropped: the
// pending bit stays set. Returns true when this tick must be skipped.
constexpr uint32_t DRIP_OUTBOX_MAX       = 8;
constexpr uint8_t  DRIP_OUTBOX_MAX_WAITS = 5;
static bool dripOutboxWait(uint32_t outbox, uint8_t& waits) {
  if (outbox > DRIP_OUTBOX_MAX && waits < DRIP_OUTBOX_MAX_WAITS) { waits++; return true; }
  waits = 0;
  return false;
}

// ADR-265 cut 2 (TASK-2949.7): the drip asks the shared pacer instead of its own outbox threshold. The liveness is the old
// tick count (DRIP_OUTBOX_MAX_WAITS ticks in a row, then publish anyway). With the switch off (kMqttPaceDripOn or
// state.debug.bPaceDrip false) it is exactly dripOutboxWait() as before the cut. The counters are per tick.
static uint32_t sDripPaceNo = 0;
static uint32_t sDripPaceLive = 0;
uint32_t dripPaceNoCount()   { return sDripPaceNo; }
uint32_t dripPaceLiveCount() { return sDripPaceLive; }
static bool dripPaceWait(uint8_t& waits) {
  if (!(kMqttPaceDripOn && state.debug.bPaceDrip)) return dripOutboxWait(mqttOutboxDepth(), waits);
  if (mqttPaceAllows()) { waits = 0; return false; }
  ++sDripPaceNo;
  if (waits < DRIP_OUTBOX_MAX_WAITS) { waits++; return true; }
  waits = 0;
  ++sDripPaceLive;
  return false;
}

void loopMQTTDiscovery()
{
  DECLARE_TIMER_SEC(timerDiscoveryDrip, DISCOVERY_INTERVAL_NORMAL, SKIP_MISSED_TICKS);
  static uint32_t modeEnteredMs = 0;  // millis() when current mode was entered; 0 = boot
  static uint8_t  consecutiveHealthyTicks = 0;  // TASK-555: K-ticks counter for restore decision
  sDripDueAtMs = timerDiscoveryDrip_due;  // expose due-time for dripDueWithinMs()

  if (!DUE(timerDiscoveryDrip)) return;

  // Tick-boundary K-ticks counter update: runs exactly once per timer tick.
  // Increments when heap is comfortably above entry thresholds (deadband),
  // resets on any unhealthy read. The restore decision below requires this
  // counter to reach DRIP_RESTORE_K_TICKS (TASK-555).
  if (discoveryDripIsHeapHealthyForRestore()) {
    if (consecutiveHealthyTicks < 0xFF) consecutiveHealthyTicks++;
  } else {
    consecutiveHealthyTicks = 0;
  }

  // Mode switch decision (per-tick). Entry trigger uses the existing
  // pressure predicate; restore trigger uses the threshold-hysteresis
  // predicate plus the K-ticks counter.
  bool heapPressure = discoveryDripHasHeapPressure();
  bool canSwitch = (modeEnteredMs == 0) ||
                   ((millis() - modeEnteredMs) >= timerDiscoveryDrip_interval);
  if (heapPressure && timerDiscoveryDrip_interval != DISCOVERY_INTERVAL_SLOW * 1000UL && canSwitch) {
    CHANGE_INTERVAL_SEC(timerDiscoveryDrip, DISCOVERY_INTERVAL_SLOW, SKIP_MISSED_TICKS);
    state.heapdiag.iDripSlowModeCount++;
    modeEnteredMs = millis();
    consecutiveHealthyTicks = 0;  // restore needs fresh K healthy ticks (TASK-555)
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
  if (!state.mqtt.bConnected) { sDripCursor = DiscoveryDripCursor(); return; }   // TASK-1699: restart the id after a drop
  if (platformFreeHeap() < MQTT_DISCOVERY_HEAP_MIN) return;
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
  {
    static uint8_t outboxWaits = 0;  // TASK-1757: ticks skipped in a row on a deep outbox
    if (dripPaceWait(outboxWaits)) return;   // ADR-265 cut 2: the shared pacer (dripOutboxWait with the switch off)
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
        if (!discoveryCanPublishNow()) return;   // TASK-3705: no room or no broker now: wait like the other ids, not a try
        MQTTDebugTln(F("[drip] publishing Dallas sensor discovery"));
        const uint32_t heapTopics0 = heapDripTickBegin();  // TASK-1339 diagnostics
        // TASK-3705: a refused config is retried next tick from that sensor on, DRIP_MAX_TRIES times in all; then it is
        // passed (always logged), so it cannot hold up the ids behind it. It returns with the next full discovery.
        if (sDripCursor.otid != (int16_t)msgId) {
          sDripCursor = DiscoveryDripCursor();
          sDripCursor.otid = (int16_t)msgId;
        }
        const uint16_t first = sDripCursor.next;
        const bool sent = configSensors(sDripCursor.next);
        heapDripTickEnd(msgId, sent, heapTopics0);
        if (!sent) {
          if (sDripCursor.next != first) sDripCursor.tries = 0;   // got further: the refusals were about an earlier sensor
          if (++sDripCursor.tries >= DRIP_MAX_TRIES) {
            DebugTf(PSTR("[drip] Dallas sensor %u refused %u times, waits for the next full discovery\r\n"),
                    (unsigned)sDripCursor.next, (unsigned)sDripCursor.tries);
            sDripCursor.next++;
            sDripCursor.tries = 0;
          }
          return;  // same id next tick
        }
        sDripCursor = DiscoveryDripCursor();
        bitClear(MQTTautoCfgPendingMap[group], bit);
        return;  // one per tick
      }

      // TASK-1699: one discovery config per tick; an id with N entities takes N ticks.
      const uint32_t heapTopics0 = heapDripTickBegin();  // TASK-1339 diagnostics
      bool success = false;
      const uint16_t slot0 = (sDripCursor.otid == (int16_t)msgId) ? sDripCursor.next : 0;
      bool configSent = false;
      const DripStepResult step = doAutoConfigureMsgidStep(msgId, dripDeviceInfoPending, sDripCursor, &success,
                                                           &configSent);
      if (configSent) dripDeviceInfoPending = false;   // a config went out, so the full device block did (ADR-140)
      if (step == DripStepResult::Retry) {
        heapDripTickEnd(msgId, false, heapTopics0);
        return;  // discovery cannot publish now; same slot next tick
      }
      MQTTDebugTf(PSTR("[drip] OT ID %d slot %u%s\r\n"), msgId, (unsigned)slot0,
                  step == DripStepResult::More ? "" : " (last)");
      if (step == DripStepResult::More) {
        heapDripTickEnd(msgId, true, heapTopics0);
        return;  // one config per tick
      }
      heapDripTickEnd(msgId, success, heapTopics0);
      if (step == DripStepResult::Incomplete) {
        // TASK-3703: a config was refused DRIP_MAX_TRIES times with room for it. Left pending, this id would send all its configs
        // again and hold up the ids behind it; not marked, the next OT frame would queue it again. So it waits for the next full
        // discovery: a restart, more than 5 minutes offline, a rediscovery by hand or by a settings change, or the daily
        // re-announce (ADR-170, when it is on). That can take a day, so this line is always logged.
        setMQTTConfigDone(msgId);
        bitClear(MQTTautoCfgPendingMap[group], bit);
        DebugTf(PSTR("[drip] OT ID %d incomplete, waits for the next full discovery\r\n"), msgId);
      } else if (success) {
        setMQTTConfigDone(msgId);
        bitClear(MQTTautoCfgPendingMap[group], bit);
        MQTTDebugTf(PSTR("[drip] OT ID %d published OK\r\n"), msgId);
        // TASK-3580 (GH #712): ID 6 is read around boot only, so its value went out before this
        // config existed in HA. Send it again once HA has created the entities.
        if (msgId == OT_RBPflags) scheduleRBPFlagsRepublish(5000);
      } else {
        // Leave pending bit set — next drip tick retries automatically.
        // Rate-limited by the drip timer itself (1s normal, 10s slow-mode under
        // heap pressure), so no busy-loop risk. Fixes the limbo where a failed
        // publish used to drop the msgid until an external markAllMQTTConfigPending
        // call arrived (TASK-348).
        MQTTDebugTf(PSTR("[drip] OT ID %d publish failed, retaining pending\r\n"), msgId);
      }
      return;  // one attempt per tick regardless of success
    }
  }

  bootHeapFinish(PSTR("drip-done"));  // TASK-1339 diagnostics: no discovery pending, boot is over

  // No discovery publish pending on this tick: spend it on the one-time clear of
  // the duplicate thermostat_ configs while that still has work (TASK-1201).
  checkOrphanCleanupAutoStart();
  if (orphanCleanupStep()) return;   // TASK-3582: one OT ID per tick, the dup walk takes the next free tick
  runThermostatDupCleanupStep();
}


//===========================================================================================
// Build a discovery context from the current MQTT state.
// Caller sets ctx.isFirstEntity as appropriate.
static HaDiscoveryContext buildDiscoveryContext(bool isFirst = false) {
  // configuration_url ("cu"): the active transport's IP, not <host>.local, which does not
  // resolve on every client (TASK-1377.1). Rebuilt per context, so a republish after an IP
  // change carries the new address. IPAddress + snprintf_P: no String on this path (ADR-180).
  static char configUrl[24];  // "http://255.255.255.255/" = 23 + nul
  IPAddress ip = WiFi.localIP();
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  if (state.net.eMode == NET_ETHERNET) ip = Ethernet.localIP();
#endif
  snprintf_P(configUrl, sizeof(configUrl), PSTR("http://%u.%u.%u.%u/"), ip[0], ip[1], ip[2], ip[3]);
  HaDiscoveryContext ctx;
  ctx.nodeId = NodeId;
  ctx.hostname = CSTR(settings.sHostname);
  ctx.version = _VERSION;
  ctx.mqttPubTopic = MQTTPubNamespace;
  ctx.mqttSubTopic = MQTTSubNamespace;
  ctx.haPrefix = CSTR(settings.mqtt.sHaprefix);
  ctx.configUrl = configUrl;
  ctx.manufacturer = settings.device.sManufacturer;
  ctx.model = settings.device.sModel;
  ctx.isFirstEntity = isFirst;
  ctx.forceUpdate = settings.mqtt.bHaForceUpdate;  // TASK-3581 (GH #708)
  ctx.legacyMode = settings.mqtt.bLegacyMode;  // threaded for the .cpp TU (it cannot see globals); ADR-140: no longer branches the device block
  ctx.device = HaDevice::Esp;          // default; deviceForOTId() routes per entity (selects source prefix, ADR-140)
  ctx.sourceSuffix = "";
  ctx.sourceName = "";
  ctx.sourceTopicSegment = "";
  // TASK-847: OtCore device suffix/name — runtime on combo, compile-time on fixed boards.
#if HAS_RUNTIME_HW_DETECT
  ctx.otCoreSuffix = (state.hw.eMode == HW_MODE_OT_DIRECT) ? PSTR("-ot-direct") : PSTR("-pic");
  ctx.otCoreName   = (state.hw.eMode == HW_MODE_OT_DIRECT) ? "ot-direct" : "pic";
#else
  ctx.otCoreSuffix = PSTR(HA_OTCORE_SUFFIX);
  ctx.otCoreName   = HA_OTCORE_NAME;
#endif
  return ctx;
}

static bool publishDiscoveryJson(const char *topic,
                                 const char *payload,
                                 size_t payloadLen)
{
  // payload is already fully composed in a caller-owned buffer; hand it to the
  // single mqttPublishRaw chokepoint (espMqttClient frames it atomically).
  if (!mqttPublishRaw(topic, reinterpret_cast<const uint8_t*>(payload), payloadLen, /*retain=*/true)) return false;
  incPublishedTopicCount();
  return true;
}

// Forward declaration — defined below (used by buildDiscoveryDeviceBlock for
// JSON-escaping user-supplied manufacturer/model and the hostname).
static void mqttJsonEscape(const char* src, char* dst, size_t dstSize);

static bool buildDiscoveryDeviceBlock(char *dest, size_t destSize, HaDiscoveryContext &ctx)
{
  // ADR-140: single HA device. Identifier is the bare nodeId; the full block
  // (manufacturer/model/name/sw_version) rides the first entity of the cycle
  // (ctx.isFirstEntity), every later entity gets the minimal ids-only block.
  // No per-device suffix, no via_device, no per-device metadata. Mirrors
  // writeDeviceBlock() in MQTTHaDiscovery.cpp. User-supplied manufacturer/model
  // and the hostname are JSON-escaped so they cannot break the payload.
  // Buffers are sized so escaping the 32-char manufacturer/model and the
  // 40-char hostname never truncates (worst-case doubling). ctx.version is a
  // build-controlled string with no JSON-special chars, so it is passed
  // unescaped — matching the .cpp twin's (un-truncated) sw_version output.
  int n;
  if (ctx.isFirstEntity) {
    char mfrEsc[72];
    char modelEsc[72];
    char hostEsc[96];
    mqttJsonEscape(ctx.manufacturer, mfrEsc,   sizeof(mfrEsc));
    mqttJsonEscape(ctx.model,        modelEsc, sizeof(modelEsc));
    mqttJsonEscape(ctx.hostname,     hostEsc,  sizeof(hostEsc));
    n = snprintf_P(dest, destSize,
                   PSTR("\"dev\":{\"identifiers\":\"%s\",\"manufacturer\":\"%s\",\"model\":\"%s\",\"name\":\"OpenTherm Gateway (%s)\",\"sw_version\":\"%s\"}"),
                   ctx.nodeId, mfrEsc, modelEsc, hostEsc, ctx.version);
  } else {
    n = snprintf_P(dest, destSize,
                   PSTR("\"dev\":{\"identifiers\":\"%s\"}"),
                   ctx.nodeId);
  }
  return (n > 0 && static_cast<size_t>(n) < destSize);
}

// TASK-1699: slot gate helpers for the per-entity drip (DiscoveryEmitGate in MQTTstuff.h). With g == nullptr
// every slot runs (full pass). In drip mode a slot runs when its index is at or past g->skip and nothing has
// published yet in this call; the first slot that publishes ends the call (later slots only set g->more).
// A slot that fails while discovery cannot publish right now (broker gone, publish gate closed, heap below the
// composers' floor) ends the call and stays the next slot (g->failed), so a heap dip mid-id is retried instead of
// marking the rest of the id done. A slot that fails while publishing is possible (an entity that does not apply)
// is passed, as before.
// TASK-3703: the drip waits, without an attempt, until the largest config has room, so a long dip adds nothing to
// hd_mqtt_drops. A publish that is refused all the same is seen by that counter (the heap looks fine again afterwards: the
// composer has freed its buffer). That slot is retried next tick, DRIP_MAX_TRIES times in all, then given up.
static bool discoveryCanPublishNow() {
  return MQTTclient.connected() && mqttHasRoom(DISCOVERY_PUBLISH_NEED, false) && canPublishMQTT()
         && platformFreeHeap() >= HA_DISCOVERY_STREAM_HEAP_MIN;
}
static bool discSlot(DiscoveryEmitGate *g) {
  if (g == nullptr) return true;
  const uint16_t idx = g->seen++;
  if (idx < g->skip) return false;            // done in an earlier tick
  if (g->published || g->failed) { g->more = true; return false; }
  g->next = idx + 1;
  g->drops = state.heapdiag.iMqttDropsTotal;
  return true;
}
// isConfig = false for the empty retained clears of retired entities: they end the tick but do not carry the
// device block, so they do not count as the first config (ADR-140).
static bool discNote(DiscoveryEmitGate *g, bool ok, bool isConfig = true) {
  if (g == nullptr) return ok;
  const bool refused = state.heapdiag.iMqttDropsTotal != g->drops;
  if (refused && !(ok && isConfig)) {         // a clear is two publishes: one refused is enough to do it again
    if (g->tries + 1 >= DRIP_MAX_TRIES) {     // passed like a slot that was sent, so the rest of the id still goes out
      g->gaveUp = true;
      g->published = true;
      return true;
    }
    g->refused = true;
    g->failed = true;
    g->next = (uint16_t)(g->next - 1);        // retry this slot next tick
  } else if (ok) {
    g->published = true;
    if (isConfig) g->cfgSent = true;
  } else if (!discoveryCanPublishNow()) {
    g->failed = true;
    g->next = (uint16_t)(g->next - 1);        // retry this slot next tick
  } else {
    g->tries = 0;                             // passed: the refusals were about this slot, not the next one
  }
  return ok;
}

// Forward declaration — defined just below streamSatZoneDiscovery (TASK-640).
static bool streamSatPvBoostDiscovery(HaDiscoveryContext &ctx, DiscoveryEmitGate *gate = nullptr);

bool streamSatZoneDiscovery(HaDiscoveryContext &ctx, DiscoveryEmitGate *gate)
{
  if (!MQTTclient.connected()) return false;
  if (!canPublishMQTT()) return false;

  const uint8_t maxZones = satGetMaxZones();

  char topic[160];
  char payload[768];
  char deviceBlock[320];   // ADR-140: single-device block (no via_device key)

  // ADR-140: single device — uniq_id prefix is always the bare nodeId.
  char idPrefix[sizeof(settings.mqtt.sUniqueid) + 16];
  strlcpy(idPrefix, ctx.nodeId, sizeof(idPrefix));

  auto publishZoneSensor = [&](uint8_t zoneNumber,
                               const char *metric,
                               const char *friendlySuffix,
                               const char *icon,
                               const char *unit,
                               const char *deviceClass,
                               const char *stateClass) -> bool {
    if (!buildDiscoveryDeviceBlock(deviceBlock, sizeof(deviceBlock), ctx)) return false;
    int topicLen = snprintf_P(topic, sizeof(topic),
                              PSTR("%s/sensor/%s/sat_zone_%u_%s/config"),
                              ctx.haPrefix, ctx.nodeId, zoneNumber, metric);
    if (topicLen <= 0 || static_cast<size_t>(topicLen) >= sizeof(topic)) return false;
    int payloadLen = snprintf_P(payload, sizeof(payload),
                                PSTR("{\"avty_t\":\"%s\",%s,\"uniq_id\":\"%s-sat_zone_%u_%s\",\"name\":\"SAT Zone %u %s\",\"stat_t\":\"%s/sat/zone/%u/%s\",\"device_class\":\"%s\",\"unit_of_measurement\":\"%s\",\"state_class\":\"%s\",\"icon\":\"mdi:%s\",\"value_template\":\"{{ value }}\",\"origin\":{\"name\":\"OTGW-firmware\",\"sw\":\"%s\",\"url\":\"https://github.com/rvdbreemen/OTGW-firmware\"}}"),
                                ctx.mqttPubTopic, deviceBlock, idPrefix, zoneNumber, metric,  // TASK-648: idPrefix (nodeId+suffix in modern, bare nodeId in legacy)
                                zoneNumber, friendlySuffix,  // TASK-1608: no hostname, spaced name (matches TASK-572)
                                ctx.mqttPubTopic, zoneNumber, metric,
                                deviceClass, unit, stateClass, icon, ctx.version);
    if (payloadLen <= 0 || static_cast<size_t>(payloadLen) >= sizeof(payload)) return false;
    if (!publishDiscoveryJson(topic, payload, static_cast<size_t>(payloadLen))) return false;
    ctx.isFirstEntity = false;
    return true;
  };

  auto publishZoneBinary = [&](uint8_t zoneNumber,
                               const char *metric,
                               const char *friendlySuffix,
                               const char *icon) -> bool {
    if (!buildDiscoveryDeviceBlock(deviceBlock, sizeof(deviceBlock), ctx)) return false;
    int topicLen = snprintf_P(topic, sizeof(topic),
                              PSTR("%s/binary_sensor/%s/sat_zone_%u_%s/config"),
                              ctx.haPrefix, ctx.nodeId, zoneNumber, metric);
    if (topicLen <= 0 || static_cast<size_t>(topicLen) >= sizeof(topic)) return false;
    int payloadLen = snprintf_P(payload, sizeof(payload),
                                PSTR("{\"avty_t\":\"%s\",%s,\"uniq_id\":\"%s-sat_zone_%u_%s\",\"name\":\"SAT Zone %u %s\",\"stat_t\":\"%s/sat/zone/%u/%s\",\"pl_on\":\"true\",\"pl_off\":\"false\",\"stat_on\":\"true\",\"stat_off\":\"false\",\"icon\":\"mdi:%s\",\"origin\":{\"name\":\"OTGW-firmware\",\"sw\":\"%s\",\"url\":\"https://github.com/rvdbreemen/OTGW-firmware\"}}"),
                                ctx.mqttPubTopic, deviceBlock, idPrefix, zoneNumber, metric,  // TASK-648: idPrefix
                                zoneNumber, friendlySuffix,
                                ctx.mqttPubTopic, zoneNumber, metric,
                                icon, ctx.version);
    if (payloadLen <= 0 || static_cast<size_t>(payloadLen) >= sizeof(payload)) return false;
    if (!publishDiscoveryJson(topic, payload, static_cast<size_t>(payloadLen))) return false;
    ctx.isFirstEntity = false;
    return true;
  };

  // TASK-543 decision: publish zone discovery only for zones that are configured
  // now or still considered active from recent SAT runtime data.
  for (uint8_t i = 0; i < maxZones; i++) {
    // Three slots per zone, taken also for a zone that is not discovered now, so slot numbers stay the same when a
    // zone times out or appears during the drip (TASK-1699).
    const bool zoneOn = satShouldDiscoverZone(i);
    const uint8_t zoneNumber = i + 1;
    if (discSlot(gate) && zoneOn && !discNote(gate, publishZoneBinary(zoneNumber, "active", "Active", "thermostat"))) return false;
    if (discSlot(gate) && zoneOn && !discNote(gate, publishZoneSensor(zoneNumber, "output", "Output", "thermometer", "°C", "temperature", "measurement"))) return false;
    if (discSlot(gate) && zoneOn && !discNote(gate, publishZoneSensor(zoneNumber, "error", "Error", "thermometer", "°C", "temperature", "measurement"))) return false;
  }

  // TASK-640: PV-surplus boost discovery. Chained into the zone discovery drip
  // slot so we don't have to allocate a new pseudo-ID. The switch + 5 number
  // entities are emitted unconditionally (so users can enable the feature from
  // HA); the sensor / binary_sensor entities are emitted only when enabled to
  // keep the dashboard clean for users who don't use it.
  if (!streamSatPvBoostDiscovery(ctx, gate)) return false;

  return true;
}

// TASK-640: PV-surplus boost HA auto-discovery.
// Mirrors the local-lambda pattern of streamSatZoneDiscovery: small helpers
// stamp out sensor/binary_sensor/switch/number configs with the shared device
// block + origin block. All entities live under the unique-id namespace
// "<nodeId>-sat_pv_boost_*" so HA aggregates them under the OTGW device.
static bool streamSatPvBoostDiscovery(HaDiscoveryContext &ctx, DiscoveryEmitGate *gate)
{
  if (!MQTTclient.connected()) return false;
  if (!canPublishMQTT()) return false;

  char topic[180];
  char payload[768];
  char deviceBlock[320];   // ADR-140: single-device block (no via_device key)

  // ADR-140: single device — uniq_id prefix is always the bare nodeId.
  char idPrefix[sizeof(settings.mqtt.sUniqueid) + 16];
  strlcpy(idPrefix, ctx.nodeId, sizeof(idPrefix));

  auto publishSensor = [&](const char *metric,
                           const char *friendlySuffix,
                           const char *unit,
                           const char *deviceClass,
                           const char *stateClass,
                           const char *icon) -> bool {
    if (!buildDiscoveryDeviceBlock(deviceBlock, sizeof(deviceBlock), ctx)) return false;
    int topicLen = snprintf_P(topic, sizeof(topic),
                              PSTR("%s/sensor/%s/sat_pv_%s/config"),
                              ctx.haPrefix, ctx.nodeId, metric);
    if (topicLen <= 0 || static_cast<size_t>(topicLen) >= sizeof(topic)) return false;
    int payloadLen = snprintf_P(payload, sizeof(payload),
                                PSTR("{\"avty_t\":\"%s\",%s,\"uniq_id\":\"%s-sat_pv_%s\",\"name\":\"SAT PV %s\",\"stat_t\":\"%s/sat/pv_%s\",\"device_class\":\"%s\",\"unit_of_measurement\":\"%s\",\"state_class\":\"%s\",\"icon\":\"mdi:%s\",\"value_template\":\"{{ value }}\",\"origin\":{\"name\":\"OTGW-firmware\",\"sw\":\"%s\",\"url\":\"https://github.com/rvdbreemen/OTGW-firmware\"}}"),
                                ctx.mqttPubTopic, deviceBlock, idPrefix, metric,  // TASK-648: idPrefix
                                friendlySuffix,  // TASK-1608: no hostname, spaced name (matches TASK-572)
                                ctx.mqttPubTopic, metric,
                                deviceClass, unit, stateClass, icon, ctx.version);
    if (payloadLen <= 0 || static_cast<size_t>(payloadLen) >= sizeof(payload)) return false;
    if (!publishDiscoveryJson(topic, payload, static_cast<size_t>(payloadLen))) return false;
    ctx.isFirstEntity = false;
    return true;
  };

  auto publishBinary = [&](const char *metric,
                           const char *friendlySuffix,
                           const char *icon) -> bool {
    if (!buildDiscoveryDeviceBlock(deviceBlock, sizeof(deviceBlock), ctx)) return false;
    int topicLen = snprintf_P(topic, sizeof(topic),
                              PSTR("%s/binary_sensor/%s/sat_pv_%s/config"),
                              ctx.haPrefix, ctx.nodeId, metric);
    if (topicLen <= 0 || static_cast<size_t>(topicLen) >= sizeof(topic)) return false;
    int payloadLen = snprintf_P(payload, sizeof(payload),
                                PSTR("{\"avty_t\":\"%s\",%s,\"uniq_id\":\"%s-sat_pv_%s\",\"name\":\"SAT PV %s\",\"stat_t\":\"%s/sat/pv_%s\",\"pl_on\":\"true\",\"pl_off\":\"false\",\"icon\":\"mdi:%s\",\"origin\":{\"name\":\"OTGW-firmware\",\"sw\":\"%s\",\"url\":\"https://github.com/rvdbreemen/OTGW-firmware\"}}"),
                                ctx.mqttPubTopic, deviceBlock, idPrefix, metric,  // TASK-648: idPrefix
                                friendlySuffix,
                                ctx.mqttPubTopic, metric,
                                icon, ctx.version);
    if (payloadLen <= 0 || static_cast<size_t>(payloadLen) >= sizeof(payload)) return false;
    if (!publishDiscoveryJson(topic, payload, static_cast<size_t>(payloadLen))) return false;
    ctx.isFirstEntity = false;
    return true;
  };

  auto publishSwitch = [&](const char *metric,
                           const char *friendlySuffix,
                           const char *icon) -> bool {
    if (!buildDiscoveryDeviceBlock(deviceBlock, sizeof(deviceBlock), ctx)) return false;
    int topicLen = snprintf_P(topic, sizeof(topic),
                              PSTR("%s/switch/%s/sat_pv_%s/config"),
                              ctx.haPrefix, ctx.nodeId, metric);
    if (topicLen <= 0 || static_cast<size_t>(topicLen) >= sizeof(topic)) return false;
    int payloadLen = snprintf_P(payload, sizeof(payload),
                                PSTR("{\"avty_t\":\"%s\",%s,\"uniq_id\":\"%s-sat_pv_%s\",\"name\":\"SAT PV %s\",\"stat_t\":\"%s/sat/pv_%s\",\"cmd_t\":\"%s/sat/pv_%s\",\"pl_on\":\"1\",\"pl_off\":\"0\",\"stat_on\":\"1\",\"stat_off\":\"0\",\"icon\":\"mdi:%s\",\"origin\":{\"name\":\"OTGW-firmware\",\"sw\":\"%s\",\"url\":\"https://github.com/rvdbreemen/OTGW-firmware\"}}"),
                                ctx.mqttPubTopic, deviceBlock, idPrefix, metric,  // TASK-648: idPrefix
                                friendlySuffix,
                                ctx.mqttPubTopic, metric,
                                ctx.mqttSubTopic, metric,
                                icon, ctx.version);
    if (payloadLen <= 0 || static_cast<size_t>(payloadLen) >= sizeof(payload)) return false;
    if (!publishDiscoveryJson(topic, payload, static_cast<size_t>(payloadLen))) return false;
    ctx.isFirstEntity = false;
    return true;
  };

  auto publishNumber = [&](const char *metric,
                           const char *friendlySuffix,
                           float minVal, float maxVal, float step,
                           const char *unit,
                           const char *icon) -> bool {
    if (!buildDiscoveryDeviceBlock(deviceBlock, sizeof(deviceBlock), ctx)) return false;
    int topicLen = snprintf_P(topic, sizeof(topic),
                              PSTR("%s/number/%s/sat_pv_%s/config"),
                              ctx.haPrefix, ctx.nodeId, metric);
    if (topicLen <= 0 || static_cast<size_t>(topicLen) >= sizeof(topic)) return false;
    char minBuf[12], maxBuf[12], stepBuf[12];
    dtostrf(minVal, 1, 2, minBuf);
    dtostrf(maxVal, 1, 2, maxBuf);
    dtostrf(step,   1, 2, stepBuf);
    int payloadLen = snprintf_P(payload, sizeof(payload),
                                PSTR("{\"avty_t\":\"%s\",%s,\"uniq_id\":\"%s-sat_pv_%s\",\"name\":\"SAT PV %s\",\"stat_t\":\"%s/sat/pv_%s\",\"cmd_t\":\"%s/sat/pv_%s\",\"min\":%s,\"max\":%s,\"step\":%s,\"unit_of_measurement\":\"%s\",\"mode\":\"box\",\"icon\":\"mdi:%s\",\"origin\":{\"name\":\"OTGW-firmware\",\"sw\":\"%s\",\"url\":\"https://github.com/rvdbreemen/OTGW-firmware\"}}"),
                                ctx.mqttPubTopic, deviceBlock, idPrefix, metric,  // TASK-648: idPrefix
                                friendlySuffix,
                                ctx.mqttPubTopic, metric,
                                ctx.mqttSubTopic, metric,
                                minBuf, maxBuf, stepBuf, unit, icon, ctx.version);
    if (payloadLen <= 0 || static_cast<size_t>(payloadLen) >= sizeof(payload)) return false;
    if (!publishDiscoveryJson(topic, payload, static_cast<size_t>(payloadLen))) return false;
    ctx.isFirstEntity = false;
    return true;
  };

  // Always-on entities: switch + 5 numbers (so HA users can enable from UI).
  if (discSlot(gate) && !discNote(gate, publishSwitch("boost_enabled", "Boost Enabled", "solar-power-variant"))) return false;
  if (discSlot(gate) && !discNote(gate, publishNumber("boost_threshold_w",      "Boost Threshold",     100, 10000, 100, "W",   "flash")))         return false;
  if (discSlot(gate) && !discNote(gate, publishNumber("boost_hold_s",           "Boost Hold",           30,   600,  10, "s",   "timer-sand")))    return false;
  if (discSlot(gate) && !discNote(gate, publishNumber("boost_delta_c",          "Boost Delta",         0.5,    5,  0.1, "°C",  "thermometer-plus"))) return false;
  if (discSlot(gate) && !discNote(gate, publishNumber("boost_max_indoor_c",     "Boost Max Indoor",     18,    28, 0.5, "°C",  "home-thermometer"))) return false;
  if (discSlot(gate) && !discNote(gate, publishNumber("boost_max_duration_min", "Boost Max Duration",   30,  1440,  10, "min", "timer")))         return false;

  // Telemetry entities: only when feature is enabled, keeps dashboard clean. Their slots are taken either way so
  // the slot numbers do not depend on the setting (TASK-1699).
  const bool pvOn = settings.sat.bPvBoostEnabled;
  if (discSlot(gate) && pvOn && !discNote(gate, publishSensor("surplus_w",     "Surplus",        "W",  "power",       "measurement", "solar-power"))) return false;
  if (discSlot(gate) && pvOn && !discNote(gate, publishBinary("boost_active",  "Boost Active",                                       "fire"))) return false;
  if (discSlot(gate) && pvOn && !discNote(gate, publishSensor("boost_applied_c","Boost Applied", "°C", "temperature", "measurement", "thermometer-chevron-up"))) return false;

  return true;
}

// ADR-097 supersedes ADR-095: under sibling-suffix shape the canonical entity
// coexists with the source variants without semantic duplication, so the base-
// entity suppression bitmap (msgIdHasAnySourceEntry, originally added under
// TASK-528 / ADR-095) is removed. Source variants are now purely additive.

void doAutoConfigure(){
  // Force-publishes HA discovery configs for ALL entries asynchronously.
  // Routes through the drip publisher (markAllMQTTConfigPending +
  // loopMQTTDiscovery) instead of streaming the full set inline. This
  // eliminates the handleOTGW() stall during F-key force-discovery and
  // POST /api/v2/otgw/discovery; the REST endpoint already returns
  // 202 Accepted before this call, so the contract was always async.
  if (!settings.mqtt.bEnable) return;
  markAllMQTTConfigPending();
}
//===========================================================================================
// TASK-648 Task 4: per-OT-ID / per-category device routing.
//
// Real OT message IDs (0..127, i.e. DATA_*) route to Boiler and each entity is announced
// once: config topic boiler_<label> in modern mode, the bare <label> in legacy mode.
// The Thermostat route renders the same uniq_id (<nodeId>-<pic_|otd_><label>), name and
// state topic, so a second announcement under thermostat_<label> is a duplicate that
// Home Assistant rejects ("does not generate unique IDs"). The per-side readings are the
// _thermostat / _boiler source variants (bSeparateSources), which carry their own uniq_id.
//
// Non-OT pseudo-IDs map to a source-prefix cluster within the single HA device
// (ADR-140 single-device topology, was ADR-124 seven-device):
//   241 (dhwmeter)    : Sensors   - DHW water total; a meter, so its uniq_id prefix must not
//                                   follow the OT engine (pic_/otd_), which can differ per boot
//   243 (otdirect)    : OtCore    — OTDirect flame metrics (split out of 251; Ot-Core device)
//   244 (piccontrols) : Gateway   — resetgateway button, GPIO/LED selects
//   245 (s0)          : Sensors   — S0 pulse counter (physical hardware sensor)
//   246 (dallas)      : Sensors   — external 1-wire temperature sensors (was Esp)
//   247 (heapstats)   : Esp       — firmware heap & discovery statistics
//   248 (fwinfo)      : Esp       — firmware version, hostname, hardware type
//   249 (picinfo)     : OtCore    — PIC version, device id, firmware type (was Gateway)
//   250 (picsettings) : Gateway   — PIC settings (setpoint override, LED, GPIO…)
//   251 (diag200)     : Sat       — SAT BLE health/availability + SAT pressure status
//   252 (satcore)     : Sat       — SAT control, PID, cycle statistics
//   253 (satble)      : Sat       — SAT BLE sensor primaries + weather
//   254 (satbinary)   : Sat       — SAT flame status
//   255 (satzone)     : Sat       — SAT zone discovery
//
// Climate (piggybacked on OT ID 0): Thermostat (both thermostat + DHW control entities).
// DHW control (climateIdx=1) stays on Thermostat: it is a setpoint-control entity whose
// command side lives at the thermostat side of the OT bus.
//
// SAT switches/select (piggybacked on OT ID 0): Sat.
// Number entity (OT ID 27, Toutside_override): Thermostat.
// Override sensors (ADR-118, IDs 1,8,9,14,16,39,56,57): Gateway (OTGW-internal overrides).
//
static HaDevice deviceForOTId(byte OTid) {
  // Real OT message IDs (DATA_*): the Boiler route, the one they are announced on.
  if (OTid <= 127) return HaDevice::Boiler;
  switch (OTid) {
    case 239: return HaDevice::Sensors;     // TASK-1940 PIC-attached temperature sensor, with the Dallas sensors
    case 240: return HaDevice::Gateway;     // TASK-1439 dropped-command sensor + binary sensor
    case 241: return HaDevice::Sensors;     // TASK-1123 DHW water total: fixed "sensors_" uniq_id prefix
    case 242: return HaDevice::OtCore;      // TASK-942 hvac_mode/hvac_action companion sensors
    case 243: return HaDevice::OtCore;      // otdirect flame metrics (ADR-140, was ADR-124)
    case 244: return HaDevice::Gateway;  // piccontrols
    case 245: return HaDevice::Sensors;  // s0 pulse counter (ADR-140, was ADR-124)
    case 246: return HaDevice::Sensors;  // dallas 1-wire temps (ADR-140, was ADR-124/Esp)
    case 247: return HaDevice::Esp;      // heapstats
    case 248: return HaDevice::Esp;      // fwinfo
    case 249: return HaDevice::OtCore;      // picinfo (ADR-140, was ADR-124/Gateway)
    case 250: return HaDevice::Gateway;  // picsettings
    case 251: return HaDevice::Sat;      // diag200 (SAT BLE health)
    case 252: return HaDevice::Sat;      // satcore
    case 253: return HaDevice::Sat;      // satble + weather
    case 254: return HaDevice::Sat;      // satbinary (flame status)
    case 255: return HaDevice::Sat;      // satzone
    default:  return HaDevice::Esp;
  }
}

bool doAutoConfigureMsgid(byte OTid, bool isFirst)
{
  return doAutoConfigureMsgidImpl(OTid, isFirst, nullptr);
}

bool doAutoConfigureMsgidImpl(byte OTid, bool isFirst, DiscoveryEmitGate *gate)
{
  // Dallas sensors have their own discovery path
  if (OTid == OTGWdallasdataid) {
    if (gate != nullptr) gate->ran = true;
    uint16_t first = 0;
    return configSensors(first);
  }

  MQTTAutoConfigSessionLock sessionLock;
  if (!sessionLock.locked) return false;
  if (!settings.mqtt.bEnable) return false;
  if (!MQTTclient.connected()) return false;
  if (!isValidIP(MQTTbrokerIP)) return false;
  if (platformFreeHeap() < MQTT_DISCOVERY_HEAP_MIN) return false;
  if (gate != nullptr && !discoveryCanPublishNow()) return false;   // TASK-1699: drip waits, same slot next tick
  if (gate != nullptr) gate->ran = true;

  bool result = false;
  HaDiscoveryContext ctx = buildDiscoveryContext(isFirst);

  // TASK-648: two orthogonal axes.
  //  - bLegacyMode        = config-topic shape: bare <label> (legacy) or <device>_<label>
  //                         (modern, the default). The builders read it as ctx.legacyMode.
  //  - bUseLegacyOtTopics = OT-topic label naming (ADR-106 legacy names vs new aliases).
  // Topic naming defaults to legacy for 1.x.x upgraders (see readSettings migration) and
  // to new for fresh installs.
  const bool topicLegacy = settings.mqtt.bUseLegacyOtTopics;   // ADR-106 label axis

  // One announcement per entity, on the route deviceForOTId() picks: Boiler for the real
  // OT IDs (0..127). The sensor and binary-sensor sections below keep that route.
  ctx.device = deviceForOTId(OTid);

  // Sensors
  uint16_t sIdx = readSensorIndex(OTid);
  if (sIdx != MQTT_HA_INDEX_NONE) {
    uint16_t i = sIdx;
    while (i < MQTT_HA_SENSOR_COUNT) {
      MqttHaSensorCfg cfg = readSensorCfg(i);
      if (cfg.id != OTid) break;
      if (cfg.flags & MQTT_HA_FLAG_ANY_SOURCE) {
        // Source variants (bSeparateSources): the _thermostat and _boiler entities.
        // Both variant slots are taken also with bSeparateSources off, so the slot numbers do not depend on it.
        const bool sep = settings.mqtt.bSeparateSources;
        for (int8_t v = 0; v < (int8_t)HA_SENSOR_SOURCE_VARIANTS; v++) {
          if (discSlot(gate) && sep && discNote(gate, expandAndStreamSensorSources(cfg, ctx, v))) result = true;
        }
      } else {
        // ADR-097: base entity always emitted.
        if (discSlot(gate) && discNote(gate, streamSensorDiscovery(cfg, ctx))) result = true;
      }
      i++;
      feedWatchDog();
    }
  }

  // Binary sensors: indexed range. ADR-106: filter by naming mode.
  // - new mode (default): SKIP rows flagged MQTT_HA_FLAG_LEGACY_REPLACED_BY_ALIAS.
  // - legacy mode: publish all indexed rows.
  {
    uint16_t bIdx = readBinSensorIndex(OTid);
    if (bIdx != MQTT_HA_INDEX_NONE) {
      while (bIdx < MQTT_HA_BINSENSOR_INDEXED_COUNT) {
        MqttHaBinSensorCfg cfg = readBinSensorCfg(bIdx);
        if (cfg.id != OTid) break;
        const bool skipReplaced = !topicLegacy && (cfg.flags & MQTT_HA_FLAG_LEGACY_REPLACED_BY_ALIAS);
        if (!skipReplaced) {
          if (discSlot(gate) && discNote(gate, streamBinarySensorDiscovery(cfg, ctx))) result = true;
        }
        bIdx++;
        feedWatchDog();
      }
    }
    // ADR-106: alias tail (non-contiguous; not covered by index). Walked only in new topic-naming mode.
    if (!topicLegacy) {
      for (uint16_t aIdx = MQTT_HA_BINSENSOR_INDEXED_COUNT; aIdx < MQTT_HA_BINSENSOR_COUNT; aIdx++) {
        MqttHaBinSensorCfg cfg = readBinSensorCfg(aIdx);
        if (cfg.id != OTid) continue;
        if (discSlot(gate) && discNote(gate, streamBinarySensorDiscovery(cfg, ctx))) result = true;
        feedWatchDog();
      }
    }
  }

  // Climate + SAT switches/select (OT ID 0 — TASK-284 piggyback).
  // Climate: Thermostat (both climateIdx=0 thermostat and climateIdx=1 DHW control).
  // SAT switches/select: Sat.
  if (OTid == 0) {
    ctx.device = HaDevice::Thermostat;
    if (discSlot(gate) && discNote(gate, streamClimateDiscovery(0, ctx))) result = true;
    if (discSlot(gate) && discNote(gate, streamClimateDiscovery(1, ctx))) result = true;
    ctx.device = HaDevice::Sat;
    // TASK-516: idx 10 (dhw_enable) gated on MsgID 3 HB3=1 (storage tank).
    const bool dhwEnableSwitchAllowed =
        (OTcurrentSystemState.SlaveConfigMemberIDcode & 0x0800) != 0;
    for (uint8_t swIdx = 0; swIdx < SAT_HA_SWITCH_COUNT; swIdx++) {
      // The slot is taken before the dhw check so slot numbers stay the same when MsgID 3 arrives mid-drip.
      if (!discSlot(gate)) continue;
      if (swIdx == 10 && !dhwEnableSwitchAllowed) continue;
      feedWatchDog();
      if (discNote(gate, streamSatSwitchDiscovery(swIdx, ctx))) result = true;
    }
    feedWatchDog();
    for (uint8_t selIdx = 0; selIdx < SAT_HA_SELECT_COUNT; selIdx++) {
      if (discSlot(gate) && discNote(gate, streamSatSelectDiscovery(selIdx, ctx))) result = true;
      feedWatchDog();
    }
    feedWatchDog();
    if (discSlot(gate) && discNote(gate, streamSatNumberDiscovery(0, ctx))) result = true;   // TASK-1373: Max flow setpoint
    feedWatchDog();
    if (discSlot(gate) && discNote(gate, streamSatNumberDiscovery(1, ctx))) result = true;   // TASK-1514: Max relative modulation
    // Retired SAT entities: one empty retained clear per slot (TASK-1699). Not part of result.
    for (size_t r = 0; r < retiredSatEntityCount(); r++) {
      if (discSlot(gate)) discNote(gate, clearRetiredSatEntityAt(r, ctx), false);
      feedWatchDog();
    }
  }
  // Number (OT ID 27): Thermostat (room temperature outside override is thermostat-side).
  if (OTid == 27) {
    ctx.device = HaDevice::Thermostat;
    if (discSlot(gate) && discNote(gate, streamNumberDiscovery(ctx))) result = true;
  }

  // ADR-118: active-gateway-override sensor for the override-capable numeric ids.
  // 27 is excluded (covered by the Toutside_override number entity above).
  // These are OTGW-internal override states: Gateway device.
  switch (OTid) {
    case 1: case 8: case 9: case 14: case 16: case 39: case 56: case 57: {
      ctx.device = HaDevice::Gateway;
      const char* ovrLabel = messageIDToString(static_cast<OTLibMessageID>(OTid));
      if (discSlot(gate) && discNote(gate, streamOverrideSensorDiscovery(ctx, OTid, ovrLabel))) result = true;
      break;
    }
    default: break;
  }

  if (OTid == OTGWsatzoneid) {
    ctx.device = HaDevice::Sat;
    // The zone composer takes the gate itself: one zone/PV config per slot (TASK-1699).
    if (streamSatZoneDiscovery(ctx, gate)) result = true;
  }

  // PIC control entities (pseudo-ID 244): resetgateway button + GPIO/LED selects.
  // Published unconditionally — like the other PIC pseudo-IDs (249/250) the entity
  // is always discovered; the set-commands and otgw-pic/ state topics are PIC-gated
  // at their source. Gating discovery on isPICEnabled() would leave result=false on
  // PIC-less devices and make loopMQTTDiscovery() retry this ID every drip tick
  // forever (the bug fixed on dev in PR #596).
  //
  // All-or-nothing: clear the pending bit only when every one of the nine configs
  // published this tick. If any single publish fails (transient MQTT/heap), result
  // is false so loopMQTTDiscovery() retains the pending bit and retries the whole
  // set next tick (retained idempotent re-publish). Mirrors dev PR #596.
  // result is assigned, not OR-ed: the two ID-244 binary-sensor rows above already
  // set it true, which used to hide a failed button or select publish (TASK-1206).
  if (OTid == OTGWpiccontrolsid) {
    ctx.device = HaDevice::Gateway;
    // TASK-1699: in drip mode only the slots run this call are judged; the step accumulates allOk.
    bool allOk = true;
    if (discSlot(gate) && !discNote(gate, streamButtonDiscovery(ctx))) allOk = false;
    feedWatchDog();
    for (uint8_t i = 0; i <= 7; i++) {
      if (discSlot(gate) && !discNote(gate, streamSelectDiscovery(i, ctx))) allOk = false;
      feedWatchDog();
    }
    result = allOk;
  }

  return result;
}



// TASK-1699: one drip tick for one OT id. Runs the id's slots from cursor.next until one publishes, so each
// tick sends one discovery config (Robert 2026-11-07: "one mqtt discovery message at a time ... 1 second apart").
//   More  : a slot published and later slots remain; the cursor moved on.
//   Done  : the id has no slots left; *success is the old whole-id verdict (any slot OK; id 244: all OK).
//   Retry : the call stopped at a guard (session lock, broker, heap) before any slot, or a slot was refused; same slot next tick.
//   Incomplete : no slots left, but at least one config was given up after DRIP_MAX_TRIES refusals.
// The cursor belongs to one id: a different id, markAllMQTTConfigPending() or an MQTT drop resets it.
DripStepResult doAutoConfigureMsgidStep(byte OTid, bool isFirst, DiscoveryDripCursor &cursor, bool *success,
                                        bool *configSent)
{
  if (configSent != nullptr) *configSent = false;
  // Ids 244 (PIC controls, TASK-1206) and 255 (SAT zones + PV boost) are all-or-nothing: one failed config
  // retries the whole id. Every other id is done when any of its configs went out.
  const bool allOrNothing = (OTid == OTGWpiccontrolsid) || (OTid == OTGWsatzoneid);
  if (cursor.otid != (int16_t)OTid) {
    cursor.otid = (int16_t)OTid;
    cursor.next = 0;
    cursor.acc  = allOrNothing;
    cursor.tries = 0;
  }
  DiscoveryEmitGate gate;
  gate.skip = cursor.next;
  gate.next = cursor.next;
  gate.tries = cursor.tries & ~DRIP_LOST;
  const bool r = doAutoConfigureMsgidImpl(OTid, isFirst, &gate);
  if (!gate.ran) return DripStepResult::Retry;
  if (configSent != nullptr) *configSent = gate.cfgSent;
  if (gate.failed) {                 // discovery could not publish: the failed slot is the next one, nothing judged
    if (gate.next != cursor.next) cursor.tries &= DRIP_LOST;   // slots before it did not apply: a new slot starts at 0
    if (gate.refused) cursor.tries++;
    cursor.next = gate.next;
    return DripStepResult::Retry;
  }
  cursor.tries &= DRIP_LOST;
  if (gate.gaveUp) {
    cursor.tries |= DRIP_LOST;
    DebugTf(PSTR("[drip] OT ID %d slot %u refused %u times, given up\r\n"), OTid, (unsigned)(gate.next - 1), (unsigned)DRIP_MAX_TRIES);
  }
  cursor.acc = allOrNothing ? (cursor.acc && r) : (cursor.acc || r);
  cursor.next = gate.next;
  if (gate.more) return DripStepResult::More;
  if (success != nullptr) *success = cursor.acc;
  const bool lost = (cursor.tries & DRIP_LOST) != 0;
  cursor = DiscoveryDripCursor();
  return lost ? DripStepResult::Incomplete : DripStepResult::Done;
}

// Returns false only when a config was refused (TASK-3705).
bool sensorAutoConfigure(byte dataid, bool finishflag, const char *cfgSensorId = nullptr) {
  // Dallas temperature sensor discovery via streaming API.
  // cfgSensorId is the Dallas device address string (e.g. "28FF1234567890").
  if (getMQTTConfigDone(dataid) && finishflag) return true;
  if (!cfgSensorId || cfgSensorId[0] == '\0') return true;

  HaDiscoveryContext ctx = buildDiscoveryContext();
  ctx.device = HaDevice::Sensors;  // ADR-124: Dallas temps are physical hardware sensors (was Esp)
  bool success = streamDallasSensorDiscovery(cfgSensorId, ctx);
  if (success) {
    MQTTDebugTf(PSTR("Dallas discovery sent for [%s]\r\n"), cfgSensorId);
    if (finishflag) setMQTTConfigDone(dataid);
  } else {
    MQTTDebugTf(PSTR("Dallas discovery failed for [%s]\r\n"), cfgSensorId);
  }
  return success;
}

#if HAS_SAT_BLE
//===========================================================================================
// TASK-488 BLE HA-discovery helpers (ESP32 / OTGW32 only).
// TASK-742: guarded by HAS_SAT_BLE (not raw defined(ESP32)); ESP8266 uses the
// inline no-op stubs in platform_esp8266.h.
//
// Caller wiring (lives in SATble.ino, finalised by TASK-487):
//   In satBLEPublishMQTT(), iterate _bleSensors[] valid slots:
//     1. Build macCompact via satBLEMacToCompact(slot.sMacAddress, ...).
//     2. If slot.bDiscoveryPublished is false:
//          - Call satBLEPublishHaDiscovery(macCompact, slot.sMacAddress)
//          - Set slot.bDiscoveryPublished = true on success path
//     3. Call satBLEPublishStateTopics(macCompact, slot.fTemperature, ...)
//   The bDiscoveryPublished flag must be added to BLESensorData by TASK-487.
//
// ADR-077 conformance: HA discovery configs are emitted via a SINGLE-buffer
// publish through mqttPublishRaw() (TASK-865.7) per the bounded-payload
// exception — the per-config payload is statically capped at 768 bytes and all
// four BLE configs comfortably fit. ADR-077 normally prescribes a two-pass
// MEASURE-then-WRITE for unbounded payloads; the bounded case is the addendum
// codified in ADR-077 (TASK-499 / 1B-M1).
// The 256-bit OT-ID drip bitmap (MQTTautoCfgPendingMap) does not apply
// here: BLE MACs are not OT IDs. Drip pacing is provided by the caller
// cadence (one BLE scan per iBleInterval, typically 30 s) plus the
// one-shot bDiscoveryPublished flag — there is no synchronous burst of
// N×4 retained configs per scan. canPublishMQTT() and
// MQTT_DISCOVERY_HEAP_MIN gate every publish, so heap pressure
// transparently defers via the existing tier machine without needing a
// separate queue.
//===========================================================================================

// Convert "AA:BB:CC:DD:EE:FF" into "aabbccddeeff" (lowercase, no colons).
// Bounded write; on malformed input (not exactly 17 chars / wrong colon
// positions) writes empty string. No String, no heap. Exported for
// SATble.ino which builds the compact MAC before calling
// satBLEPublishHaDiscovery / satBLEPublishStateTopics.
void satBLEMacToCompact(const char* macWithColons, char* out, size_t outSize)
{
  if (!out || outSize == 0) return;
  out[0] = '\0';
  if (!macWithColons) return;
  // Expect exactly 17 chars: "AA:BB:CC:DD:EE:FF"
  size_t inLen = strnlen(macWithColons, 18);
  if (inLen != 17) {
    MQTTDebugTf(PSTR("[ble-disc] malformed MAC '%s' (len=%u, want 17)\r\n"),
                macWithColons, (unsigned)inLen);
    return;
  }
  // Need 12 hex chars + NUL in output.
  if (outSize < BLE_MAC_COMPACT_SIZE) return;
  size_t o = 0;
  for (size_t i = 0; i < 17; i++) {
    char c = macWithColons[i];
    if ((i % 3) == 2) {
      if (c != ':') {
        MQTTDebugTf(PSTR("[ble-disc] malformed MAC '%s' (colon expected at %u)\r\n"),
                    macWithColons, (unsigned)i);
        out[0] = '\0';
        return;
      }
      continue;
    }
    if (!isxdigit(static_cast<unsigned char>(c))) {
      MQTTDebugTf(PSTR("[ble-disc] malformed MAC '%s' (non-hex at %u)\r\n"),
                  macWithColons, (unsigned)i);
      out[0] = '\0';
      return;
    }
    out[o++] = static_cast<char>(tolower(static_cast<unsigned char>(c)));
  }
  out[o] = '\0';
}

// Publish 4 BLE state topics under <MQTTPubNamespace>/sat/ble/<mac>/{temp,rh,bat,rssi}.
// Not retained (state). Skips silently if MQTT is not connected.
//
// ADR-111: on-change + jittered heartbeat. The shadows below cover the
// "currently published MAC". When the selected MAC changes (user picks a
// different sensor) we reset all four shadows so values for the new MAC
// don't get suppressed by stale comparisons against the previous MAC.
void satBLEPublishStateTopics(const char* macCompact, float temp, float hum, uint8_t bat, int8_t rssi)
{
  if (!macCompact || macCompact[0] == '\0') return;
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return;

  static SATShadowF s_ble_temp;
  static SATShadowF s_ble_rh;
  static SATShadowI s_ble_bat;
  static SATShadowI s_ble_rssi;
  static char       s_last_mac[BLE_MAC_COMPACT_SIZE] = {0};

  // MAC changed (or first call): wipe shadows so the new MAC publishes fresh.
  if (strncmp(macCompact, s_last_mac, sizeof(s_last_mac)) != 0) {
    s_ble_temp = SATShadowF{};
    s_ble_rh   = SATShadowF{};
    s_ble_bat  = SATShadowI{};
    s_ble_rssi = SATShadowI{};
    strlcpy(s_last_mac, macCompact, sizeof(s_last_mac));
  }

  char topic[64];

  snprintf_P(topic, sizeof(topic), PSTR("sat/ble/%s/temp"), macCompact);
  if (!isnan(temp)) publishIfChangedF(topic, temp, s_ble_temp, SAT_EPS_TEMP, 2, false);   // TASK-3858: NAN = no temperature

  snprintf_P(topic, sizeof(topic), PSTR("sat/ble/%s/rh"), macCompact);
  if (!isnan(hum)) publishIfChangedF(topic, hum, s_ble_rh, SAT_EPS_TEMP_COARSE, 2, false);   // TASK-3863

  snprintf_P(topic, sizeof(topic), PSTR("sat/ble/%s/bat"), macCompact);
  if (bat != BLE_BATT_NONE) publishIfChangedI(topic, (int32_t)bat, s_ble_bat, false);   // TASK-3864

  snprintf_P(topic, sizeof(topic), PSTR("sat/ble/%s/rssi"), macCompact);
  publishIfChangedI(topic, (int32_t)rssi, s_ble_rssi, false);
}

// Build one HA discovery config payload and publish it retained to
// <HaPrefix>/sensor/<uniqueId>_ble_<mac>_<kind>/config.
// Manual JSON via snprintf_P (no ArduinoJson per ADR). Returns true on
// successful endPublish.
//
// Single-buffer publish via the streaming primitives. Payload size is
// bounded at 768 bytes (the four discovery configs each fit comfortably
// under 600), so one stack-local allocation suffices and we skip the
// two-pass MEASURE-then-WRITE dance ADR-077 prescribes for unbounded
// payloads. Heap pressure is still bounded by the canPublishMQTT() and
// MQTT_DISCOVERY_HEAP_MIN gates per call, so behaviour is heap-safe.
// TASK-508: tiny JSON-escaper for user-supplied labels in HA discovery
// payloads. Local to MQTTstuff.ino to avoid the global cMsg scratch
// buffer used by escapeJsonStringTo() (which is unsafe to call from
// here while writeSettings() may be flushing — even though they
// currently share the loop task, this keeps the contract explicit).
// Handles the only characters JSON forbids in a quoted string: " \ and
// the ASCII control range 0x00-0x1F. Output is always NUL-terminated.
static void mqttJsonEscape(const char* src, char* dst, size_t dstSize)
{
  if (!dst || dstSize == 0) return;
  size_t di = 0;
  for (size_t si = 0; src && src[si] && di + 1 < dstSize; si++) {
    char c = src[si];
    if (c == '"' || c == '\\') {
      if (di + 2 >= dstSize) break;
      dst[di++] = '\\';
      dst[di++] = c;
    } else if ((unsigned char)c < 0x20) {
      if (di + 6 >= dstSize) break;
      di += snprintf_P(dst + di, dstSize - di, PSTR("\\u%04x"), (unsigned)c);
    } else {
      dst[di++] = c;
    }
  }
  dst[di] = '\0';
}

static bool satBLEPublishOneDiscovery(const char* macCompact,
                                         const char* macWithColons,
                                         const char* kindKey,        // "temp" | "rh" | "bat" | "rssi"
                                         const __FlashStringHelper* friendlyName,
                                         const __FlashStringHelper* deviceClass,
                                         const __FlashStringHelper* unit,
                                         const __FlashStringHelper* valueTemplate,
                                         const char* labelOverride)  // TASK-508: optional, NULL = legacy "BLE %s %s" form
{
  // TASK-2971 H5 (ADR-148): a BLE entity turns unavailable when the gateway is offline (avty_t = the gateway
  // availability topic, as every main entity) or when its value stops coming (exp_aft). The state topics are
  // published on change plus a heartbeat of at most SAT_HEARTBEAT_MAX_MS (11 min, SATmqttPublish.h), and stop
  // once the sensor is stale (BLE_STALE_MS, SATble.ino). So the longest gap while the sensor is alive is one
  // heartbeat plus a publish cycle: 1260 s = 660 s (SAT_HEARTBEAT_MAX_MS, SATmqttPublish.h:58) + 2 x 300 s
  // (the iBleInterval maximum, settingStuff.ino:1331; BLE_STALE_MS is also 300 s, SATble.ino:42). The four kinds
  // (temp, rh, bat, rssi) share that cadence, so they share the value. A dead probe turns unavailable in HA
  // after at most ~21 min. tests/test_ble_discovery_availability.py fails when the three sources outgrow it.
  static const uint32_t BLE_HA_EXPIRE_AFTER_S = 660UL + 2UL * 300UL;
  if (!settings.mqtt.bEnable) return false;
  if (!MQTTclient.connected()) return false;
  if (!isValidIP(MQTTbrokerIP)) return false;
  if (!canPublishMQTT()) return false;
  if (platformFreeHeap() < MQTT_DISCOVERY_HEAP_MIN) return false;

  const char* haPrefix  = CSTR(settings.mqtt.sHaprefix);
  const char* uniqueId  = CSTR(settings.mqtt.sUniqueid);
  const char* topTopic  = CSTR(settings.mqtt.sTopTopic);

  char topic[MQTT_TOPIC_MAX_LEN];
  snprintf_P(topic, sizeof(topic),
             PSTR("%s/sensor/%s_ble_%s_%s/config"),
             haPrefix, uniqueId, macCompact, kindKey);

  char stateTopic[MQTT_TOPIC_MAX_LEN];
  snprintf_P(stateTopic, sizeof(stateTopic),
             PSTR("%s/value/%s/sat/ble/%s/%s"),
             topTopic, uniqueId, macCompact, kindKey);

  // TASK-508: when a user-set label is provided, render the entity name
  // as "<label> <Kind>" (e.g. "Woonkamer Temperature") and the device
  // name as "<label>". Both fields are JSON-escaped locally to handle
  // quotes/backslashes in user input without reaching for cMsg.
  bool useLabel = (labelOverride && labelOverride[0] != '\0');
  char labelEsc[64] = {0};
  if (useLabel) {
    mqttJsonEscape(labelOverride, labelEsc, sizeof(labelEsc));
  }

  // Compose the JSON payload into a single bounded RAM buffer.
  // Two snprintf_P branches (label vs legacy) keep the format strings
  // statically analysable and the headroom calculation explicit.
  char payload[768];
  int n;
  if (useLabel) {
    n = snprintf_P(payload, sizeof(payload),
      PSTR("{"
        "\"name\":\"%s %S\","
        "\"uniq_id\":\"%s_ble_%s_%s\","
        "\"stat_t\":\"%s\","
        "\"avty_t\":\"%s\","
        "\"exp_aft\":%lu,"
        "\"dev_cla\":\"%S\","
        "\"unit_of_meas\":\"%S\","
        "\"val_tpl\":\"%S\","
        "\"dev\":{"
          "\"ids\":[\"%s_ble_%s\"],"
          "\"name\":\"%s\","
          "\"mdl\":\"BLE Sensor\","
          "\"mf\":\"BLE\","
          "\"via_device\":\"%s\""
        "}"
      "}"),
      labelEsc, reinterpret_cast<PGM_P>(friendlyName),
      uniqueId, macCompact, kindKey,
      stateTopic,
      MQTTPubNamespace, (unsigned long)BLE_HA_EXPIRE_AFTER_S,
      reinterpret_cast<PGM_P>(deviceClass),
      reinterpret_cast<PGM_P>(unit),
      reinterpret_cast<PGM_P>(valueTemplate),
      uniqueId, macCompact,
      labelEsc,
      uniqueId);
  } else {
    n = snprintf_P(payload, sizeof(payload),
      PSTR("{"
        "\"name\":\"BLE %s %s\","
        "\"uniq_id\":\"%s_ble_%s_%s\","
        "\"stat_t\":\"%s\","
        "\"avty_t\":\"%s\","
        "\"exp_aft\":%lu,"
        "\"dev_cla\":\"%S\","
        "\"unit_of_meas\":\"%S\","
        "\"val_tpl\":\"%S\","
        "\"dev\":{"
          "\"ids\":[\"%s_ble_%s\"],"
          "\"name\":\"BLE %s\","
          "\"mdl\":\"BLE Sensor\","
          "\"mf\":\"BLE\","
          "\"via_device\":\"%s\""
        "}"
      "}"),
      macWithColons, reinterpret_cast<PGM_P>(friendlyName),
      uniqueId, macCompact, kindKey,
      stateTopic,
      MQTTPubNamespace, (unsigned long)BLE_HA_EXPIRE_AFTER_S,
      reinterpret_cast<PGM_P>(deviceClass),
      reinterpret_cast<PGM_P>(unit),
      reinterpret_cast<PGM_P>(valueTemplate),
      uniqueId, macCompact,
      macWithColons,
      uniqueId);
  }

  if (n <= 0 || (size_t)n >= sizeof(payload)) {
    MQTTDebugTf(PSTR("[ble-disc] payload truncated for %s/%s\r\n"), macCompact, kindKey);
    return false;
  }

  // TASK-496 (2B-H1): every return path that follows a network attempt feeds
  // the watchdog. The payload is already composed in `payload`; mqttPublishRaw
  // buffers it atomically (and feeds the dog itself), so the truncated-write
  // desync guard (TASK-770) is gone.
  if (!mqttPublishRaw(topic, reinterpret_cast<const uint8_t*>(payload), (size_t)n, /*retain=*/true)) {
    PrintMQTTError();
    feedWatchDog();
    return false;
  }
  feedWatchDog();
  return true;
}

// Publish 4 retained HA-discovery configs (temperature, humidity, battery,
// signal_strength) for one BLE sensor MAC. One-shot per MAC: the caller is
// responsible for tracking bDiscoveryPublished to avoid re-publishing on
// every publish cycle. This is intentional — the bitmap-drip in
// loopMQTTDiscovery() is keyed by OT message ID and does not have a slot
// for arbitrary MACs; the satBLEPublishMQTT cadence (every iBleInterval
// seconds, typically 30 s — post-TASK-494 the BLE scan itself is continuous,
// only the publish loop is throttled) already provides drip pacing.
// TASK-493 (1A-H1): returns true only when ALL four discovery configs were
// successfully published. The caller (satBLEPublishMQTT) gates the per-slot
// `bDiscoveryPublished` flag on this return value; a transient first-scan
// failure will retry on the next iBleInterval cycle instead of permanently
// suppressing HA discovery for that sensor.
bool satBLEPublishHaDiscovery(const char* macCompact, const char* macWithColons,
                              const char* label /* TASK-508: optional, NULL/"" = legacy */)
{
  if (!macCompact || macCompact[0] == '\0') return false;
  if (!macWithColons || macWithColons[0] == '\0') return false;
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return false;

  // Each kind: short-name, device_class, unit, value_template. All PROGMEM.
  bool ok;
  ok = satBLEPublishOneDiscovery(macCompact, macWithColons,
        "temp",
        F("Temperature"),
        F("temperature"),
        F("°C"),
        F("{{ value | float }}"),
        label);
  if (!ok) {
    MQTTDebugTf(PSTR("[ble-disc] temp publish failed for %s\r\n"), macCompact);
    return false;
  }

  ok = satBLEPublishOneDiscovery(macCompact, macWithColons,
        "rh",
        F("Humidity"),
        F("humidity"),
        F("%"),
        F("{{ value | float }}"),
        label);
  if (!ok) {
    MQTTDebugTf(PSTR("[ble-disc] rh publish failed for %s\r\n"), macCompact);
    return false;
  }

  ok = satBLEPublishOneDiscovery(macCompact, macWithColons,
        "bat",
        F("Battery"),
        F("battery"),
        F("%"),
        F("{{ value | int }}"),
        label);
  if (!ok) {
    MQTTDebugTf(PSTR("[ble-disc] bat publish failed for %s\r\n"), macCompact);
    return false;
  }

  ok = satBLEPublishOneDiscovery(macCompact, macWithColons,
        "rssi",
        F("Signal Strength"),
        F("signal_strength"),
        F("dBm"),
        F("{{ value | int }}"),
        label);
  if (!ok) {
    MQTTDebugTf(PSTR("[ble-disc] rssi publish failed for %s\r\n"), macCompact);
    return false;
  }

  if (label && label[0] != '\0') {
    MQTTDebugTf(PSTR("[ble-disc] published 4 HA configs for MAC %s (label='%s')\r\n"),
                macCompact, label);
  } else {
    MQTTDebugTf(PSTR("[ble-disc] published 4 HA configs for MAC %s\r\n"), macCompact);
  }
  return true;
}

// TASK-508: wipe Home Assistant retained discovery configs for one BLE
// MAC. Publishes 4 zero-byte retained payloads to the same topics
// satBLEPublishOneDiscovery wrote — HA interprets empty retained
// discovery as device removal. Called from satBLERosterForget() in
// SATble.ino when the user drops the active selection.
void satBLEUnpublishDiscovery(const char* macCompact)
{
  if (!macCompact || macCompact[0] == '\0') return;
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return;
  if (!isValidIP(MQTTbrokerIP)) return;
  if (!canPublishMQTT()) return;

  const char* haPrefix = CSTR(settings.mqtt.sHaprefix);
  const char* uniqueId = CSTR(settings.mqtt.sUniqueid);

  // Same kind keys as satBLEPublishHaDiscovery / satBLEPublishOneDiscovery.
  // PROGMEM kind names match the publish path; deviation here would leak
  // orphans on the broker.
  static const char* const kKinds[] = { "temp", "rh", "bat", "rssi" };

  for (int k = 0; k < 4; k++) {
    char topic[MQTT_TOPIC_MAX_LEN];
    snprintf_P(topic, sizeof(topic),
               PSTR("%s/sensor/%s_ble_%s_%s/config"),
               haPrefix, uniqueId, macCompact, kKinds[k]);
    // Zero-length retained payload deletes the retained config — same path as
    // the publish side, so retain semantics are identical.
    if (!mqttPublishRaw(topic, nullptr, 0, /*retain=*/true)) {
      PrintMQTTError();
    }
    feedWatchDog();
  }
  MQTTDebugTf(PSTR("[ble-disc] unpublished HA configs for MAC %s\r\n"),
              macCompact);
}
#endif // defined(ESP32)

// ============================================================================
// ADR-106: topic-naming-mode cleanup machinery
// ============================================================================
// When settings.mqtt.bUseLegacyOtTopics toggles, the firmware needs to clear
// the OTHER name set's retained discovery configs from the broker so HA
// removes those entities. We don't clear retained state-topic values — those
// stale out naturally via the LWT/availability fall.
//
// State: 1 byte mode + 5-byte bitmap, persisted to LittleFS '/topic_cleanup.bin'
//   mode 0  = idle (no cleanup pending)
//   mode 1  = clear 37 alias topics       (toggle was new→legacy)
//   mode 2  = clear 37 legacy-replaced    (toggle was legacy→new)
// Bitmap bit N = "the N-th topic in this mode is still pending".
//
// Drain is paced (1 publish per loop tick) and gated by canPublishMQTT().
// Reboot mid-drain: state is on flash, resumed lazily by runTopicCleanupStep.
// MQTT disconnect mid-drain: runTopicCleanupStep no-ops while not connected,
// auto-resumes when MQTT reconnects.
// ----------------------------------------------------------------------------

constexpr uint8_t TOPIC_CLEANUP_MODE_IDLE             = 0;
constexpr uint8_t TOPIC_CLEANUP_MODE_CLEAR_ALIASES    = 1;
constexpr uint8_t TOPIC_CLEANUP_MODE_CLEAR_LEGACY_REP = 2;
constexpr const char *kTopicCleanupFile = "/topic_cleanup.bin";

struct TopicCleanupState {
  uint8_t mode;        // see TOPIC_CLEANUP_MODE_* above
  uint8_t bitmap[5];   // 40 bits; up to 37 used (3 unused top bits cleared at arm)
};
static TopicCleanupState g_topicCleanup = {TOPIC_CLEANUP_MODE_IDLE, {0, 0, 0, 0, 0}};
static bool              g_topicCleanupLoaded = false;

static void writeTopicCleanupState() {
  File f = LittleFS.open(kTopicCleanupFile, "w");
  if (!f) return;
  f.write(&g_topicCleanup.mode, 1);
  f.write(g_topicCleanup.bitmap, sizeof(g_topicCleanup.bitmap));
  f.close();
}

static void deleteTopicCleanupFile() {
  if (LittleFS.exists(kTopicCleanupFile)) LittleFS.remove(kTopicCleanupFile);
}

static void readTopicCleanupStateOnce() {
  if (g_topicCleanupLoaded) return;
  g_topicCleanupLoaded = true;
  if (!LittleFS.exists(kTopicCleanupFile)) return;
  File f = LittleFS.open(kTopicCleanupFile, "r");
  if (!f) return;
  uint8_t buf[6] = {0};
  if (f.read(buf, sizeof(buf)) == (int)sizeof(buf)) {
    g_topicCleanup.mode = buf[0];
    memcpy(g_topicCleanup.bitmap, &buf[1], 5);
  }
  f.close();
  if (g_topicCleanup.mode != TOPIC_CLEANUP_MODE_IDLE) {
    DebugTf(PSTR("[ADR-106] topic cleanup state resumed from flash (mode=%u)\r\n"),
            (unsigned)g_topicCleanup.mode);
  }
}

// Arm cleanup: called from settingStuff.ino when bUseLegacyOtTopics flips.
// newUseLegacy=true  → we're entering legacy mode → clear the alias topics.
// newUseLegacy=false → we're entering new mode    → clear the legacy-replaced topics.
void armTopicCleanupOnLegacyToggle(bool newUseLegacy) {
  readTopicCleanupStateOnce();
  g_topicCleanup.mode = newUseLegacy ? TOPIC_CLEANUP_MODE_CLEAR_ALIASES
                                     : TOPIC_CLEANUP_MODE_CLEAR_LEGACY_REP;
  // Set all 37 bits (bits 0..36 = pending). Bits 37..39 stay 0.
  memset(g_topicCleanup.bitmap, 0xFF, 4);
  g_topicCleanup.bitmap[4] = 0x1F;  // 5 low bits set (bits 32..36); bits 37..39 cleared
  writeTopicCleanupState();
  DebugTf(PSTR("[ADR-106] armed topic cleanup mode=%u (37 topics pending)\r\n"),
          (unsigned)g_topicCleanup.mode);
}

// Find the N-th legacy-replaced row in mqttHaBinSensors[] (indexed range
// 0..MQTT_HA_BINSENSOR_INDEXED_COUNT-1). Returns -1 if not found.
static int16_t findNthLegacyReplacedRow(uint8_t n) {
  uint8_t count = 0;
  for (uint16_t i = 0; i < MQTT_HA_BINSENSOR_INDEXED_COUNT; i++) {
    MqttHaBinSensorCfg cfg = readBinSensorCfg(i);
    if (cfg.flags & MQTT_HA_FLAG_LEGACY_REPLACED_BY_ALIAS) {
      if (count == n) return (int16_t)i;
      count++;
    }
  }
  return -1;
}

// Publish an empty retained payload to the discovery topic for the given row.
// HA reads zero-length retained as "remove this entity".
static bool publishEmptyDiscoveryFor(const MqttHaBinSensorCfg &cfg) {
  if (!MQTTclient.connected()) return false;
  if (!canPublishMQTT()) return false;
  char labelBuf[48];
  strlcpy_P(labelBuf, cfg.label, sizeof(labelBuf));
  char topic[MQTT_TOPIC_MAX_LEN];
  snprintf_P(topic, sizeof(topic), PSTR("%s/binary_sensor/%s/%s/config"),
             CSTR(settings.mqtt.sHaprefix), CSTR(settings.mqtt.sUniqueid), labelBuf);
  // Zero-length retained payload deletes the retained config — same path as the
  // deregister code in mqttSatBLEUnpublishHaDiscoveryForMac().
  return mqttPublishRaw(topic, nullptr, 0, /*retain=*/true);
}

// Drain one bit per call from doBackgroundTasks(). Total work = up to 37
// successful publishes per toggle, paced by the loop tick cadence.
// TASK-648 Task 6: also drives the topology cleanup state machine (folded here
// so OTGW-firmware.ino needs no new call sites).
void runTopicCleanupStep() {
  // TASK-648 Task 6: topology cleanup runs regardless of label-cleanup state.
  runTopologyCleanupStep();

  readTopicCleanupStateOnce();
  if (g_topicCleanup.mode == TOPIC_CLEANUP_MODE_IDLE) return;
  if (!MQTTclient.connected()) return;  // resume on next connect
  if (!canPublishMQTT()) return;

  // Find the next pending bit (lowest set bit).
  int8_t bitIdx = -1;
  for (uint8_t i = 0; i < 37; i++) {
    if (g_topicCleanup.bitmap[i >> 3] & (1 << (i & 7))) { bitIdx = i; break; }
  }
  if (bitIdx < 0) {
    // Drain complete.
    DebugTln(F("[ADR-106] topic cleanup complete; deleting state file"));
    g_topicCleanup.mode = TOPIC_CLEANUP_MODE_IDLE;
    memset(g_topicCleanup.bitmap, 0, sizeof(g_topicCleanup.bitmap));
    deleteTopicCleanupFile();
    return;
  }

  // Look up the row this bit refers to.
  int16_t rowIdx = -1;
  if (g_topicCleanup.mode == TOPIC_CLEANUP_MODE_CLEAR_ALIASES) {
    // Alias rows are at indices MQTT_HA_BINSENSOR_INDEXED_COUNT..COUNT-1 (37 entries).
    rowIdx = MQTT_HA_BINSENSOR_INDEXED_COUNT + bitIdx;
    if (rowIdx >= (int16_t)MQTT_HA_BINSENSOR_COUNT) rowIdx = -1;
  } else if (g_topicCleanup.mode == TOPIC_CLEANUP_MODE_CLEAR_LEGACY_REP) {
    rowIdx = findNthLegacyReplacedRow((uint8_t)bitIdx);
  }
  if (rowIdx < 0) {
    // Mapping failure (shouldn't happen) — clear the bit and persist to avoid
    // an infinite loop, then return.
    g_topicCleanup.bitmap[bitIdx >> 3] &= ~(1 << (bitIdx & 7));
    writeTopicCleanupState();
    return;
  }

  MqttHaBinSensorCfg cfg = readBinSensorCfg((uint16_t)rowIdx);
  if (publishEmptyDiscoveryFor(cfg)) {
    g_topicCleanup.bitmap[bitIdx >> 3] &= ~(1 << (bitIdx & 7));
    writeTopicCleanupState();
    feedWatchDog();
  }
  // On failure: leave bit set, retry next tick.
}

// ============================================================================
// TASK-648 Task 6: device-topology migration cleanup machinery
// ============================================================================
// When settings.mqtt.bLegacyMode changes (modern<->legacy), the OTHER scheme's
// HA discovery config topics must be erased (empty retained publish) so HA
// removes the stale entities. This is separate from the ADR-106 label-set
// cleanup above: ADR-106 clears stale OT-topic LABEL names; this clears stale
// DEVICE-topology paths (<device>_<label> vs bare <label> config topics).
//
// State: 1 byte mode + 32-byte OT-ID bitmap (256 bits, RAM-only).
//   mode 0  = idle
//   mode 1  = clearing modern discovery  (was modern, now legacy)
//   mode 2  = clearing legacy discovery  (was legacy, now modern)
// Each bit N in the bitmap = "OT ID N still needs stale topic(s) cleared".
//
// Bitmap is RAM-only — reboot resumes because bLastPublishedLegacy != bLegacyMode
// is still true until the drain completes and stamps bLastPublishedLegacy.
// bLastPublishedLegacy is updated (and persisted via writeSettings) ONLY after
// the full drain completes to preserve the invariant across reboots.
// ----------------------------------------------------------------------------

constexpr uint8_t TOPO_CLEANUP_MODE_IDLE          = 0;
constexpr uint8_t TOPO_CLEANUP_MODE_CLEAR_MODERN  = 1;  // was modern → entering legacy
constexpr uint8_t TOPO_CLEANUP_MODE_CLEAR_LEGACY  = 2;  // was legacy → entering modern

struct TopoCleanupState {
  uint8_t  mode;
  uint8_t  tries;       // TASK-3705: refused tries of the current ID, 0 = not refused (tries and refusedMs fill the padding)
  uint16_t refusedMs;   // low 16 bits of millis() at the last refusal
  uint32_t bitmap[8];   // 256 bits, one per OT ID
};
static TopoCleanupState g_topoCleanup = {TOPO_CLEANUP_MODE_IDLE, 0, 0, {0,0,0,0,0,0,0,0}};

// Arm: populate the bitmap with every OT ID that has sensor or binary_sensor
// table entries — the only component types whose config-topic format changes
// with the topology (modern adds a <device>_ prefix; legacy uses bare labels).
//
// Special-case entities that do NOT change topic format with topology are
// intentionally excluded: climate (ID 0), number (ID 27), button/selects
// (ID 244), SAT zone (ID 255), override sensors (IDs 1,8,9,14,16,39,56,57
// — these DO have sensor rows and will be picked up by the table walk anyway),
// SAT BLE topics (keyed by MAC, not by topology device prefix).
static void armTopologyCleanup(bool staleIsLegacy) {
  g_topoCleanup.mode = staleIsLegacy ? TOPO_CLEANUP_MODE_CLEAR_LEGACY
                                     : TOPO_CLEANUP_MODE_CLEAR_MODERN;
  g_topoCleanup.tries = 0;
  memset(g_topoCleanup.bitmap, 0, sizeof(g_topoCleanup.bitmap));
  // Walk all 256 OT IDs and set bits for those with sensor or binsensor entries.
  // The same walk as markAllMQTTConfigPending() — consistent set of IDs.
  for (uint16_t i = 0; i < 256; i++) {
    uint16_t sIdx = readSensorIndex(static_cast<uint8_t>(i));
    uint16_t bIdx = readBinSensorIndex(static_cast<uint8_t>(i));
    if (sIdx != MQTT_HA_INDEX_NONE || bIdx != MQTT_HA_INDEX_NONE) {
      g_topoCleanup.bitmap[i >> 5] |= (1UL << (i & 31));
    }
  }
  DebugTf(PSTR("[TASK-648] topology cleanup armed (stale=%s)\r\n"),
          staleIsLegacy ? "legacy" : "modern");
}

// Drain one OT ID per call. For each armed bit, calls the .cpp helper to
// publish empty retained to all stale config topics for that ID.
// On full drain: stamps bLastPublishedLegacy and persists via writeSettings().
static void runTopologyCleanupStep() {
  if (g_topoCleanup.mode == TOPO_CLEANUP_MODE_IDLE) return;
  if (!MQTTclient.connected()) return;
  if (!canPublishMQTT()) return;

  // Find the lowest set bit.
  int16_t otId = -1;
  for (uint16_t i = 0; i < 256; i++) {
    if (g_topoCleanup.bitmap[i >> 5] & (1UL << (i & 31))) { otId = (int16_t)i; break; }
  }
  if (otId < 0) {
    // Drain complete: stamp the topology and persist.
    DebugTln(F("[TASK-648] topology cleanup complete; stamping bLastPublishedLegacy"));
    g_topoCleanup.mode = TOPO_CLEANUP_MODE_IDLE;
    settings.mqtt.bLastPublishedLegacy = settings.mqtt.bLegacyMode;
    writeSettings(false);  // persist the stamp so reboot does not re-arm
    return;
  }

  // TASK-3705: a refused clear keeps the ID and is tried again after a pause; this step runs on every loop pass.
  // Each try sends the clears of the ID from the start, so an ID that never fits as a whole is passed after TOPO_MAX_TRIES;
  // otherwise the cleanup would never end and never be stamped.
  constexpr uint16_t TOPO_RETRY_MS  = 1000;
  constexpr uint8_t  TOPO_MAX_TRIES = 30;
  if (g_topoCleanup.tries > 0 && (uint16_t)((uint16_t)millis() - g_topoCleanup.refusedMs) < TOPO_RETRY_MS) return;

  const bool staleIsLegacy = (g_topoCleanup.mode == TOPO_CLEANUP_MODE_CLEAR_LEGACY);
  bool ok = true;
  uint8_t cleared = clearTopologyDiscoveryForOTId(
    static_cast<uint8_t>(otId),
    staleIsLegacy,
    CSTR(settings.mqtt.sHaprefix),
    CSTR(settings.mqtt.sUniqueid),
    settings.mqtt.bSeparateSources,
    &ok);

  if (!ok && ++g_topoCleanup.tries < TOPO_MAX_TRIES) { g_topoCleanup.refusedMs = (uint16_t)millis(); return; }
  if (!ok) DebugTf(PSTR("[TASK-648] OT ID %d refused %u times, stale configs may remain\r\n"), (int)otId, (unsigned)g_topoCleanup.tries);
  g_topoCleanup.tries = 0;
  // This ID is finished; cleared==0 means that it had no topic under the stale scheme.
  g_topoCleanup.bitmap[otId >> 5] &= ~(1UL << (otId & 31));
  if (cleared > 0) feedWatchDog();
}

// ============================================================================
// TASK-1201: one-time clear of the duplicate thermostat_ discovery configs
// ============================================================================
// Firmware before TASK-1201 announced each sensor and binary sensor of a real
// OT ID (0..127) twice in the modern topology, on boiler_<label> and on
// thermostat_<label> with one uniq_id. Home Assistant keeps the config that
// arrives first (boiler_, which was always published first) and logs a
// unique-ID error for the other one at every start. doAutoConfigureMsgid() now
// announces boiler_ only; the thermostat_ configs stay retained on the broker
// until they are emptied.
//
// The clear runs once per device. settings.mqtt.bThermostatDupsCleared stays
// false until a walk over OT IDs 0..127 has emptied every thermostat_ topic the
// old code could have published (clearThermostatDupDiscoveryForOTId() in
// MQTTHaDiscovery.cpp); then it is set and persisted. A new settings file starts
// with the flag false as well, because a filesystem flash resets the settings
// but not the broker. The walk position is RAM-only: after a reboot the walk
// starts again at ID 0, and emptying a topic twice is a no-op on the broker.
//
// The walk rides the discovery drip. loopMQTTDiscovery() calls this step only
// on a tick with no discovery publish pending, after the drip's connection,
// heap, burst and cooldown gates (ADR-088), so it runs at the drip's 1 s / 10 s
// cadence. A step empties the topics of one OT ID; IDs without sensor or
// binary-sensor rows are passed in the same step. A failed publish leaves the
// walk on that ID, and the next step sends all of its topics again.
//
// When the walk ends it queues a full discovery republish
// (markSeenMQTTConfigPending(), the same call as the daily re-announce). It
// re-sends the boiler_ configs with their normal payloads and empties nothing.
// For an entity that Home Assistant bound to its boiler_ config the clear
// changes nothing. An entity bound to its thermostat_ config instead (its first
// boiler_ publish had failed) is removed by the clear; the republish of its
// boiler_ config creates it again.
// ----------------------------------------------------------------------------
static uint8_t  g_thermostatDupNextId  = 0;  // next OT ID of the walk; 128 = walk done
static uint16_t g_thermostatDupCleared = 0;  // topics emptied by this walk (log only)

static void runThermostatDupCleanupStep() {
  if (settings.mqtt.bThermostatDupsCleared) return;
  if (!canPublishMQTT()) return;

  while (g_thermostatDupNextId <= 127) {
    uint8_t cleared = 0;
    if (!clearThermostatDupDiscoveryForOTId(g_thermostatDupNextId,
                                            CSTR(settings.mqtt.sHaprefix), NodeId,
                                            &cleared)) {
      return;  // a publish failed: retry this OT ID on the next tick
    }
    g_thermostatDupCleared += cleared;
    g_thermostatDupNextId++;
    if (cleared > 0) {
      MQTTDebugTf(PSTR("[TASK-1201] OT ID %u: %u thermostat_ configs emptied\r\n"),
                  (unsigned)(g_thermostatDupNextId - 1), (unsigned)cleared);
      return;  // one OT ID's publishes per tick
    }
  }

  // Walk complete: set and persist the flag, then re-announce discovery.
  settings.mqtt.bThermostatDupsCleared = true;
  writeSettings(false);
  DebugTf(PSTR("[TASK-1201] done: %u thermostat_ discovery configs emptied; republishing discovery\r\n"),
          (unsigned)g_thermostatDupCleared);
  markSeenMQTTConfigPending();  // TASK-3582: not the never-seen IDs, so this walk does not undo the orphan cleanup
}

// ============================================================================
// TASK-3582 (2.x port of 1.x TASK-3577, GH #711): one-time clear of the retained discovery configs
// of real OT IDs this bus never carried. Firmware before TASK-3579 re-announced every table row (the
// daily heal, explicit republish), so HA shows entities that never get a state. The cleanup sends a
// zero-byte retained config to every topic of such an ID (clearTopologyDiscoveryForOTId(), the
// TASK-648 per-ID clear, for the topology in use), one ID per drip tick and only on a tick with no
// discovery publish pending. Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable
// 1.x fix); the 1.x decisions were "once automatically after the upgrade (marker file), plus a manual
// trigger" (Robert, interactive 20:48 UTC 2026-12-18: "1. A / 2. A"). An ID that shows up later is
// announced again by JIT discovery (ADR-100): its done bit is not set.
// ============================================================================
static const char kOrphanCleanupMarker[] PROGMEM = "/disc-cleanup.done";
constexpr uint32_t ORPHAN_CLEANUP_UPTIME_WITH_MAP_S = 3600UL;    // bus map read from file at boot
constexpr uint32_t ORPHAN_CLEANUP_UPTIME_FRESH_S    = 86400UL;   // bus map built from scratch this run
static bool     sOrphanCleanupActive  = false;
static uint8_t  sOrphanCleanupCursor  = 1;
static uint16_t sOrphanCleanupTopics  = 0;
static uint16_t sOrphanCleanupIds     = 0;
static int8_t   sOrphanCleanupMarker  = -1;    // -1 unknown, 0 absent, 1 present (read once per boot)

// The OT IDs the cleanup may remove: a real OT ID with discovery rows that this bus never carried,
// that is not announced now and not queued. ID 0 (climate) and ID 27 (number plus Toutside) are always
// announced by queueNonOTDiscoveryIds(), so they are never removed.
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

// RAM only: the REST handler runs on the async_tcp task and must not touch LittleFS (TASK-3612). The marker is
// read on the loop task by checkOrphanCleanupAutoStart() from the first drip tick on, so this is -1 (false)
// only in the first moments after boot.
bool orphanCleanupDoneCached() { return sOrphanCleanupMarker == 1; }

static void writeOrphanCleanupMarker()
{
  char path[24];
  strlcpy_P(path, kOrphanCleanupMarker, sizeof(path));
  char body[96];
  snprintf_P(body, sizeof(body), PSTR("{\"fw\":\"%s\",\"ids\":%u,\"topics\":%u}\n"),
             _VERSION, (unsigned)sOrphanCleanupIds, (unsigned)sOrphanCleanupTopics);
  File f = LittleFS.open(path, "w");
  if (f) {
    f.print(body);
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
  (void)orphanCleanupDoneMarker();   // TASK-3612: read the marker on the loop task now, so REST serves it from RAM
  const uint32_t need = otSupportMapLoadedAtBoot() ? ORPHAN_CLEANUP_UPTIME_WITH_MAP_S
                                                   : ORPHAN_CLEANUP_UPTIME_FRESH_S;
  if (state.uptime.iSeconds < need) return;
  sChecked = true;
  if (orphanCleanupDoneMarker()) return;
  if (!startOrphanDiscoveryCleanup(false)) sChecked = false;   // MQTT down: try again later
}

// One step of the cleanup: at most one OT ID per call. Returns true when it used this drip tick.
static bool orphanCleanupStep()
{
  if (!sOrphanCleanupActive) return false;
  if (!MQTTclient.connected() || !canPublishMQTT()) return false;   // resume where it stopped
  while (sOrphanCleanupCursor < OTGWpictempid) {
    const uint8_t id = sOrphanCleanupCursor;
    if (!isOrphanCleanupCandidate(id)) { sOrphanCleanupCursor++; continue; }
    bool ok = true;
    const uint8_t n = clearTopologyDiscoveryForOTId(id, settings.mqtt.bLegacyMode,
                                                    CSTR(settings.mqtt.sHaprefix),
                                                    CSTR(settings.mqtt.sUniqueid),
                                                    settings.mqtt.bSeparateSources, &ok);
    sOrphanCleanupTopics += n;   // a retry empties the same topics again: a no-op on the broker
    if (!ok) {
      MQTTDebugTf(PSTR("[cleanup] OT ID %u failed, retry next tick\r\n"), id);
      return true;
    }
    sOrphanCleanupIds++;
    sOrphanCleanupCursor++;
    MQTTDebugTf(PSTR("[cleanup] OT ID %u: %u retained configs cleared\r\n"), id, (unsigned)n);
    return true;
  }
  sOrphanCleanupActive = false;
  writeOrphanCleanupMarker();
  MQTTDebugTf(PSTR("[cleanup] done: %u OT IDs, %u retained configs cleared\r\n"),
              (unsigned)sOrphanCleanupIds, (unsigned)sOrphanCleanupTopics);
  return false;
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
***************************************************************************/
