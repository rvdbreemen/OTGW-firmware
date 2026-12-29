/*
***************************************************************************
**  Module   : SATble.ino
**  Description: BLE temperature sensor support for SAT (ESP32 only)
**
**  Part of SAT (Smart Autotune Thermostat) firmware port.
**  Original SAT component by Alex Wijnholds (https://github.com/Alexwijn/SAT)
**  SAT concept and algorithm design by George Dellas
**
**  Scans for BLE advertisements from common temperature/humidity sensors
**  (Xiaomi LYWSD03MMC with ATC/pvvx custom firmware, BTHome v2 protocol, and
**  Xiaomi MiBeacon 0xFE95 for stock Mijia sensors — plaintext (TASK-930 Phase 1)
**  and encrypted v4/v5 via a per-slot AES-CCM bindkey (TASK-930 Phase 2, ADR-154)).
**  Provides room temperature input for SAT control loop.
**
**  TASK-487 / ADR-092: built on NimBLE-Arduino 2.x rather than the classic
**  Bluedroid stack. Async-by-default scanning means loop() is never blocked;
**  std::string service-data avoids the Arduino-String heap churn that the
**  hot-path scan callback used to cause (ADR-004).
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**  TERMS OF USE: GNU GPLv3. See bottom of OTGW-firmware.h
***************************************************************************
*/

#if HAS_SAT_BLE

#include <NimBLEDevice.h>
#include <mbedtls/ccm.h>   // TASK-930 Phase 2: AES-CCM for encrypted Xiaomi MiBeacon v4/v5

// --- Switchable debug-trace macros (telnet key '7' toggles state.debug.bSATBLE) ---
// Init meldingen blijven ongewrapt zodat boot-time visibility behouden blijft.
#define SATBLEDebugTln(s)        DEBUG_GATED(bSATBLE, DBGREC_SATBLE, DebugTlnX, s)
#define SATBLEDebugTf(fmt, ...)  DEBUG_GATED(bSATBLE, DBGREC_SATBLE, DebugTfX, fmt, ##__VA_ARGS__)
#define SATBLEDebugln(s)         DEBUG_GATED(bSATBLE, DBGREC_SATBLE, DebuglnX, s)
#define SATBLEDebugf(fmt, ...)   DEBUG_GATED(bSATBLE, DBGREC_SATBLE, DebugfX, fmt, ##__VA_ARGS__)

// --- BLE Sensor Constants ---
// TASK-508: roster size moved to SATtypes.h (SAT_BLE_MAX_ROSTER = 8) so
// settings.sat.sBleMac/sBleLabel can be sized symmetrically with the
// runtime slot table below. Old SAT_BLE_MAX_SENSORS=4 retired.
static const uint32_t BLE_STALE_MS          = 300000;   // 5 min stale timeout

// Compile-time guard: BLE_STALE_MS must comfortably exceed one scan window so
// the staleness check cannot evict a slot the radio just refreshed. Tripwire
// for any future re-tuning that mixes the _MS / _SEC constant suffixes.
static_assert(BLE_STALE_MS > 60000UL, "BLE_STALE_MS must be > 60 s; see SATble.ino BLE_STALE_MS / BLE_SCAN_INTERVAL_MS");

// ATC/pvvx custom firmware service data UUID: 0x181A (Environmental Sensing)
static const uint16_t ATC_SERVICE_UUID_16    = 0x181A;
// BTHome v2 service data UUID: 0xFCD2
static const uint16_t BTHOME_SERVICE_UUID_16 = 0xFCD2;
// Xiaomi MiBeacon service data UUID: 0xFE95 (stock Mijia sensors, e.g. MJ_HT_V1,
// unencrypted LYWSD03MMC). TASK-930 Phase 1 decodes plaintext frames only.
static const uint16_t MIBEACON_SERVICE_UUID_16 = 0xFE95;

// BTHome v2 device-info / flag byte
//   bit6 = version 2 (must be 1)
//   bit0 = encryption (1 = encrypted, we skip those)
static const uint8_t BTHOME_V2_FLAG_VERSION_BIT = 0x40;
static const uint8_t BTHOME_V2_FLAG_ENCRYPTED   = 0x01;

// BTHome v2 object IDs
static const uint8_t BTHOME_OBJ_TEMPERATURE_S16 = 0x02;  // sint16, factor 0.01
static const uint8_t BTHOME_OBJ_HUMIDITY_U16    = 0x03;  // uint16, factor 0.01
static const uint8_t BTHOME_OBJ_HUMIDITY_U8     = 0x2E;  // uint8, factor 1
static const uint8_t BTHOME_OBJ_BUTTON_EVENT    = 0x3A;  // uint8 event, ignored
static const uint8_t BTHOME_OBJ_TEMPERATURE_TENTH = 0x45; // sint16, factor 0.1
// BTHome v2 object length by object id (0x00..0x67); 0 = variable or unknown.
static const uint8_t BTHOME_OBJ_LEN[0x68] PROGMEM = {
  1, 1, 2, 2, 3, 3, 2, 2, 2, 1, 3, 3, 2, 2, 2, 1,
  1, 1, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
  1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 2, 2, 4, 2,
  2, 2, 3, 2, 2, 2, 1, 2, 2, 2, 2, 3, 4, 4, 4, 4,
  4, 2, 2, 0, 0, 4, 2, 1, 1, 1, 2, 4, 4, 2, 2, 2,
  1, 2, 4, 4, 1, 1, 2, 1,
};
static const uint8_t BTHOME_OBJ_BATTERY_U8      = 0x01;  // uint8, factor 1

// NimBLE scan tuning, in milliseconds: NimBLE-Arduino 2.x setInterval()/setWindow()
// take ms and convert to 0.625 ms BLE ticks themselves (NimBLEScan.cpp, ms * 16 / 10).
// 50 % duty (window/interval) keeps the radio active half the time without
// starving the WiFi/BT coexistence on a single-radio ESP32-S3. These are the values
// the scan has run with in the field (TASK-1207); only their unit was mislabelled.
static constexpr uint16_t BLE_SCAN_INTERVAL_MS = 160;
static constexpr uint16_t BLE_SCAN_WINDOW_MS   = 80;
// Magic-zero NimBLE idiom: callback-only mode, library never builds a result list.
static constexpr uint16_t BLE_SCAN_MAX_RESULTS    = 0;
// NimBLE rejects window > interval at runtime; catch it at compile time so
// any future re-tune flagging the wrong constant fails the build instead of
// silently disabling the scan.
static_assert(BLE_SCAN_WINDOW_MS <= BLE_SCAN_INTERVAL_MS,
              "BLE_SCAN_WINDOW_MS must be <= BLE_SCAN_INTERVAL_MS");

// TASK-508: transient runtime data, parallel to settings.sat.sBleMac[i] /
// sBleLabel[i]. Slot is "in use" iff settings.sat.sBleMac[i][0] != '\0';
// data is "fresh" iff iLastSeenMs > 0 AND (now - iLastSeenMs) <= BLE_STALE_MS.
// Hot-path BLE callback only touches this struct under _bleSensorsMux —
// labels live in settings (loop-task only) so the critical section stays
// short.
struct BLERuntime {
  float    fTemperature;        // 2 decimal precision
  float    fHumidity;
  uint32_t iTempMs;              // TASK-3858: when the sensor last reported a temperature; 0 = never or too long ago, then fTemperature means nothing
  uint32_t iHumMs;               // TASK-3863: the same for the humidity
  uint8_t  iBattery;
  bool     bBattery;             // TASK-3864: the sensor reported its battery, so iBattery means something
  int8_t   iRssi;
  uint32_t iLastSeenMs;          // 0 = never seen since boot
  bool     bDiscoveryPublished;  // TASK-488: HA-discovery sent at least once for this MAC
  bool     bDiscoveryDirty;      // TASK-508: label changed → re-publish on next cycle
  char     sName[32];            // TASK-895: advertised BLE local name (runtime-only, never persisted; "" = unknown)
};

// Own declarations: the Arduino builder would otherwise put these prototypes above the type (test_ino_prototype_hoisting.py).
static float bleTempOrNan(const BLERuntime& s);
static uint8_t bleBattOrNone(const BLERuntime& s);
static float bleHumOrNan(const BLERuntime& s);
static BLERuntime         _bleRuntime[SAT_BLE_MAX_ROSTER] = {};
// TASK-3858: the temperature has a time of its own; an advert with only humidity or battery does not make an old one new.
static bool  bleRecent(uint32_t at) { return at != 0 && (uint32_t)(millis() - at) <= BLE_STALE_MS; }
static float bleTempOrNan(const BLERuntime& s) { return bleRecent(s.iTempMs) ? s.fTemperature : NAN; }
static uint8_t bleBattOrNone(const BLERuntime& s) { return s.bBattery ? s.iBattery : BLE_BATT_NONE; }   // TASK-3864: no age limit, a battery is reported rarely
static float bleHumOrNan(const BLERuntime& s)  { return bleRecent(s.iHumMs)  ? s.fHumidity    : NAN; }   // TASK-3863: the humidity too
static NimBLEScan*        _pBLEScan          = nullptr;
static uint32_t           _bleLastPublishMs  = 0;
static bool               _bleInitialized    = false;
static volatile bool      _bleSearchWanted   = false;  // the user started a search (REST rescan, async_tcp); lasts until the restart
static uint32_t           _bleStartRetryMs   = 0;      // millis() of the last late start refused for lack of heap, 0 = none
static bool               _bleStartFailed    = false;  // NimBLE did not start; it cannot be started again before a restart
static bool               _bleFailoverActive = false;  // TASK-762: pinned sensor stale, running on a fallback slot
// TASK-508: BLE host task sets this when it allocates a new roster slot;
// satBLELoop() drains it (loop task) and triggers settingsDirty=true.
// Avoids cross-task flash writes from the BLE callback.
static volatile bool      _bleRosterDirty    = false;
// TASK-508: counts ads dropped because roster is at SAT_BLE_MAX_ROSTER.
// Surfaced in /api/v2/sat/ble/discovery so the UI can warn the user.
static volatile uint32_t  _bleRosterFullCount = 0;

// TASK-506: aggregated scan-stats counters. Incremented on the BLE host
// task in onResult(); read+reset on the Arduino loop task in satBLELoop()
// once per iBleInterval. volatile (not atomic) is sufficient: a torn
// read or lost increment is invisible at logging granularity, and the
// codebase has no std::atomic precedent. uint32_t at ~200 ads/sec wraps
// in ~248d; window reset makes practical overflow impossible.
static volatile uint32_t _bleAdCount        = 0;
static volatile uint32_t _bleAcceptCount    = 0;
static volatile uint32_t _bleFilterRejCount = 0;
static volatile uint32_t _bleUnknownCount   = 0;
static volatile uint32_t _bleNoSlotCount    = 0;
static uint32_t          _bleStatsLastMs    = 0;

// TASK-895: scan stays PASSIVE-continuous, matching the proven OT-Thing
// reference (sensors.cpp: setActiveScan(false) + start(0,false,true), no
// active/passive flipping). Advertised names are read from passive
// advertisements via getName() — ATC/pvvx firmware puts "ATC_<mac>" in the
// primary advertisement, so passive capture is sufficient for the name
// filter. An earlier hybrid active-scan burst was removed: flipping the
// running NimBLE scan to active at runtime destabilised the radio on the
// ESP32-S3 (single-radio WiFi/BT coexistence). BTHome sensors that only carry
// their name in the scan-response stay nameless (admitted/shown per the
// empty-name rule).

// TASK-497 (cross-phase): NimBLE 2.x scan callback runs on a separate
// FreeRTOS task on ESP32-S3 (the BLE host task on core 0) while the
// Arduino loop task (core 1) reads _bleSensors[] in satBLEPublishMQTT()
// and satBLEUpdateState(). Without synchronisation, multi-byte fields
// (iLastSeenMs, fTemperature) can tear under concurrent access.
//
// Use portMUX to serialise: scan-callback writes hold the lock during the
// slot update; loop-task readers take a quick snapshot under the lock,
// then process the snapshot outside. Critical sections stay short (one
// struct copy or one slot-update block) to avoid blocking the BLE radio.
static portMUX_TYPE _bleSensorsMux = portMUX_INITIALIZER_UNLOCKED;

// --- Forward declarations ---
static bool parseBLEAtcFormat(const uint8_t* data, size_t len, float* temp, float* hum, uint8_t* batt);
static bool parseBLEBTHomeFormat(const uint8_t* data, size_t len, float* temp, float* hum, uint8_t* batt);
static bool parseBLEMiBeaconFormat(const uint8_t* data, size_t len, float* temp, float* hum, uint8_t* batt);  // TASK-930
// TASK-930 Phase 2 (encrypted MiBeacon):
static int  satBleHexNib(char c);
static bool satBleParseMacToOnAir(const char* macStr, uint8_t out6[6]);
static bool mibeaconDecryptInPlace(uint8_t* raw, size_t len, const char* bindkeyHex, const uint8_t addr6[6], size_t* plaintextLen);
bool        satBLERosterSetBindkey(const char* mac, const char* key);  // called from restAPI.ino
static int  bleFindOrAllocSlot(const char* mac);
static bool bleNameConfirmedMismatch(const char* name);  // TASK-895

//=====================================================================
// Parse ATC/pvvx custom firmware format from service data UUID 0x181A
// Format: MAC(6) + temp_s16(2) + hum_u16(2) + batt_pct(1) + batt_mv(2) + counter(1)
// Total: 14 bytes (some variants 13)
//=====================================================================
static bool parseBLEAtcFormat(const uint8_t* data, size_t len, float* temp, float* hum, uint8_t* batt)
{
  if (len < 13) return false;

  // Temperature: int16_t at offset 6, little-endian, / 100.0
  int16_t rawTemp = (int16_t)(data[6] | (data[7] << 8));
  *temp = rawTemp / 100.0f;

  // Humidity: uint16_t at offset 8, little-endian, / 100.0
  uint16_t rawHum = (uint16_t)(data[8] | (data[9] << 8));
  *hum = rawHum / 100.0f;

  // Battery: uint8_t at offset 10
  *batt = data[10];

  // Sanity checks
  if (*temp < -40.0f || *temp > 60.0f) return false;
  if (*hum < 0.0f || *hum > 100.0f) return false;

  return true;
}

//=====================================================================
// Parse BTHome v2 format from service data UUID 0xFCD2
// Format: flags(1) + [object_id(1) + value(variable)]+
// We look for temperature (0x02) and humidity (0x03) objects.
//=====================================================================
static bool parseBLEBTHomeFormat(const uint8_t* data, size_t len, float* temp, float* hum, uint8_t* batt)
{
  if (len < 3) return false;

  // First byte is device info / flags. BTHome v2 requires bit6 = 1 (version 2),
  // and we skip encrypted advertisements (bit0 = 1) since we have no key.
  uint8_t flags = data[0];
  if ((flags & BTHOME_V2_FLAG_VERSION_BIT) == 0) return false;
  if ((flags & BTHOME_V2_FLAG_ENCRYPTED) != 0)   return false;

  size_t pos = 1;
  bool gotTemp = false;
  bool gotHum = false;

  while (pos < len) {
    if (pos >= len) break;
    uint8_t objId = data[pos++];

    switch (objId) {
      case BTHOME_OBJ_TEMPERATURE_S16:
        if (pos + 2 > len) return gotTemp;
        // TASK-931: write only a VALID reading, so the per-field merge never
        // stores an out-of-range value (the caller leaves *temp at its sentinel).
        { float t = (int16_t)(data[pos] | (data[pos + 1] << 8)) / 100.0f;
          if (t >= -40.0f && t <= 60.0f) { *temp = t; gotTemp = true; }
        }
        pos += 2;
        break;

      case BTHOME_OBJ_HUMIDITY_U16:
        if (pos + 2 > len) return gotTemp;
        { float h = (uint16_t)(data[pos] | (data[pos + 1] << 8)) / 100.0f;
          if (h >= 0.0f && h <= 100.0f) { *hum = h; gotHum = true; }
        }
        pos += 2;
        break;

      case BTHOME_OBJ_BATTERY_U8:
        if (pos + 1 > len) return gotTemp;
        *batt = data[pos];
        pos += 1;
        break;

      case BTHOME_OBJ_HUMIDITY_U8:
        if (pos + 1 > len) return gotTemp;
        { uint8_t h = data[pos];
          if (h <= 100) { *hum = (float)h; gotHum = true; }
        }
        pos += 1;
        break;

      case BTHOME_OBJ_BUTTON_EVENT:
        if (pos + 1 > len) return gotTemp;
        pos += 1;
        break;

      case BTHOME_OBJ_TEMPERATURE_TENTH:
        if (pos + 2 > len) return gotTemp;
        { float t = (int16_t)(data[pos] | (data[pos + 1] << 8)) / 10.0f;
          if (t >= -40.0f && t <= 60.0f) { *temp = t; gotTemp = true; }
        }
        pos += 2;
        break;

      case 0x00:  // TASK-498 (2A-M3): BTHome v2 packet-id object — 1-byte payload, skip and continue
        if (pos + 1 > len) return gotTemp;
        pos += 1;
        break;

      default: {
        size_t skip = 0;
        if (objId == 0x53 || objId == 0x54) {          // text/raw: length byte + payload
          if (pos + 1 > len) return gotTemp;
          skip = 1 + data[pos];
        } else if (objId == 0x3B) {                     // command: length byte + opcode + args
          if (pos + 2 > len) return gotTemp;
          skip = 2 + (data[pos] & 0x1F);
        } else {
          uint8_t l = 0;
          if (objId < sizeof(BTHOME_OBJ_LEN)) l = pgm_read_byte(&BTHOME_OBJ_LEN[objId]);
          else if (objId == 0xF0) l = 2;
          else if (objId == 0xF1) l = 4;
          else if (objId == 0xF2) l = 3;
          if (l == 0) return gotTemp;                    // truly unknown: stop
          skip = l;
        }
        if (pos + skip > len) return gotTemp;
        pos += skip;
        break;
      }
    }
  }
  (void)gotHum;  // humidity is optional
  return gotTemp;
}

//=====================================================================
// TASK-930 Phase 2: MiBeacon AES-CCM helpers (encrypted v4/v5).
// Recipe verified against the xiaomi-ble known-answer vector
// (test_Xiaomi_LYWSD03MMC_encrypted): nonce(12) = on-air MAC(6) +
// raw[2..5] (product-id 2 + counter 1) + ext-counter(3 @ len-7);
// AAD = {0x11}; AES-128-CCM with a 4-byte tag; ciphertext geometry by
// total size (19 -> @5 len 7; 22-24 -> @11 len size-18). The on-air MAC
// is the BLE source address in LSB-first order. See ADR-154.
//=====================================================================
static int satBleHexNib(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  c = (char)(c | 0x20);
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return -1;
}

// Parse "AA:BB:CC:DD:EE:FF" (display, MSB-first) into out6 in BLE on-air
// LSB-first order (FF EE DD CC BB AA) — the byte order the CCM nonce wants.
static bool satBleParseMacToOnAir(const char* macStr, uint8_t out6[6]) {
  if (!macStr) return false;
  uint8_t msb[6];
  for (int i = 0; i < 6; i++) {
    int hi = satBleHexNib(macStr[i * 3]);
    int lo = satBleHexNib(macStr[i * 3 + 1]);
    if (hi < 0 || lo < 0) return false;
    if (i < 5 && macStr[i * 3 + 2] != ':') return false;
    msb[i] = (uint8_t)((hi << 4) | lo);
  }
  for (int i = 0; i < 6; i++) out6[i] = msb[5 - i];
  return true;
}

// Decrypt an encrypted MiBeacon frame in place: overwrites the ciphertext
// region with the plaintext object-TLV bytes and clears the encryption bit,
// so the plaintext walker (parseBLEMiBeaconFormat) can read it. *plaintextLen
// is set to the index just past the plaintext objects so the walker does not
// run into the trailing counter+tag. Returns false on bad size, bad key, or
// CCM auth failure (wrong bindkey — a wrong key cannot forge a valid tag).
static bool mibeaconDecryptInPlace(uint8_t* raw, size_t len, const char* bindkeyHex,
                                   const uint8_t addr6[6], size_t* plaintextLen) {
  if (!(len == 19 || (len >= 22 && len <= 24))) return false;
  if (!bindkeyHex || strlen(bindkeyHex) != 32) return false;
  uint8_t key[16];
  for (int i = 0; i < 16; i++) {
    int hi = satBleHexNib(bindkeyHex[i * 2]);
    int lo = satBleHexNib(bindkeyHex[i * 2 + 1]);
    if (hi < 0 || lo < 0) return false;
    key[i] = (uint8_t)((hi << 4) | lo);
  }
  size_t cipherPos = (len == 19) ? 5 : 11;
  size_t dataSize  = (len == 19) ? 7 : (len - 18);
  uint8_t nonce[12];
  memcpy(nonce,     addr6,           6);    // on-air MAC
  memcpy(nonce + 6, raw + 2,         3);    // product id (2) + frame counter (1)
  memcpy(nonce + 9, raw + (len - 7), 3);    // 3-byte extended counter (precedes the tag)
  const uint8_t aad  = 0x11;
  const uint8_t* tag = raw + (len - 4);
  uint8_t pt[16];
  if (dataSize > sizeof(pt)) return false;

  mbedtls_ccm_context ctx;
  mbedtls_ccm_init(&ctx);
  bool ok = false;
  if (mbedtls_ccm_setkey(&ctx, MBEDTLS_CIPHER_ID_AES, key, 128) == 0) {
    ok = (mbedtls_ccm_auth_decrypt(&ctx, dataSize,
                                   nonce, sizeof(nonce),
                                   &aad, 1,
                                   raw + cipherPos, pt,
                                   tag, 4) == 0);
  }
  mbedtls_ccm_free(&ctx);
  if (!ok) return false;

  memcpy(raw + cipherPos, pt, dataSize);    // ciphertext -> plaintext objects
  raw[0] &= (uint8_t)~0x08;                 // clear the encryption bit
  *plaintextLen = cipherPos + dataSize;     // bound the TLV walk to the plaintext
  return true;
}

//=====================================================================
// Parse Xiaomi MiBeacon PLAINTEXT format from service data UUID 0xFE95
// (stock Mijia sensors: MJ_HT_V1, unencrypted LYWSD03MMC, MHO-C401, ...).
// Frame (service-data payload, offset 0 = after the UUID):
//   [0..1] frame control u16 LITTLE-ENDIAN
//          bit3=encrypted, bit4=mac-included, bit5=capability-included,
//          bit6=object-included, bits[15:12]=version.
//   [2..3] product id (u16 LE)   [4] frame counter (u8)
//   [opt]  MAC(6, byte-reversed) iff bit4; capability(1, +1 if cap&0x20) iff bit5
//   [end]  object TLV list iff bit6 — each: id(u16 LE) | len(u8) | value[len]
// Objects: 0x1004 temp s16/10, 0x1006 hum u16/10, 0x100A batt u8 %,
//          0x100D combined (s16 temp/10 + u16 hum/10).
// Encrypted frames (bit3) are SKIPPED here; TASK-930 Phase 2 (AES-CCM +
// per-slot bindkey) handles those. PHASE-1 CAVEAT: each advert is decoded in
// isolation, so a sensor that splits temp and humidity across separate adverts
// updates one field per advert (the other reflects the most recent frame).
// Refs: ESPHome xiaomi_ble.cpp, Bluetooth-Devices/xiaomi-ble parser.py (cross-verified).
//=====================================================================
static bool parseBLEMiBeaconFormat(const uint8_t* data, size_t len, float* temp, float* hum, uint8_t* batt)
{
  if (len < 5) return false;

  uint16_t frctrl = (uint16_t)(data[0] | (data[1] << 8));
  if (frctrl & 0x0008) return false;          // encrypted, no key here -> Phase 2
  if ((frctrl & 0x0040) == 0) return false;   // no object payload

  // Payload offset: frctrl(2)+productid(2)+counter(1)=5, then optional fields.
  size_t pos = 5;
  if (frctrl & 0x0010) pos += 6;              // mac-included (6 bytes, reversed)
  if (frctrl & 0x0020) {                      // capability-included
    if (pos >= len) return false;
    uint8_t cap = data[pos];
    pos += 1;
    if (cap & 0x20) {                         // I/O capability sub-field
      if (pos >= len) return false;
      pos += 1;
    }
  }

  // TASK-931: write ONLY validated fields (caller leaves the rest at its sentinel,
  // so a single-object advert does not clobber the slot's other readings) and
  // register on ANY decoded field, not temperature-only — stock Mijia emit temp /
  // humidity / battery in SEPARATE adverts.
  bool gotTemp = false, gotHum = false, gotBatt = false;
  // TLV walk: id(u16 LE) | len(u8) | value[len]. One advert may carry several.
  while (pos + 3 <= len) {
    uint16_t objId  = (uint16_t)(data[pos] | (data[pos + 1] << 8));
    uint8_t  objLen = data[pos + 2];
    size_t   val    = pos + 3;
    if (val + objLen > len) break;            // truncated value -> stop

    switch (objId) {
      case 0x1004:                            // temperature s16 / 10
        if (objLen >= 2) {
          float t = (int16_t)(data[val] | (data[val + 1] << 8)) / 10.0f;
          if (t >= -40.0f && t <= 60.0f) { *temp = t; gotTemp = true; }
        }
        break;
      case 0x1006:                            // humidity u16 / 10
        if (objLen >= 2) {
          float h = (uint16_t)(data[val] | (data[val + 1] << 8)) / 10.0f;
          if (h >= 0.0f && h <= 100.0f) { *hum = h; gotHum = true; }
        }
        break;
      case 0x100A:                            // battery percent u8
        if (objLen >= 1) { *batt = data[val]; gotBatt = true; }
        break;
      case 0x100D:                            // combined: s16 temp/10 + u16 hum/10
        if (objLen >= 4) {
          float t = (int16_t)(data[val] | (data[val + 1] << 8)) / 10.0f;
          float h = (uint16_t)(data[val + 2] | (data[val + 3] << 8)) / 10.0f;
          if (t >= -40.0f && t <= 60.0f) { *temp = t; gotTemp = true; }
          if (h >= 0.0f  && h <= 100.0f) { *hum  = h; gotHum = true; }
        }
        break;
      default:
        break;                                // unknown object: length-prefixed, skip
    }
    pos = val + objLen;
  }

  return gotTemp || gotHum || gotBatt;        // any decoded field registers the advert
}

//=====================================================================
// TASK-895: name-prefix filter rule. Returns true ONLY for a CONFIRMED
// mismatch — the prefix is non-empty AND the name is known (non-empty)
// AND it does not start with the prefix (case-insensitive). An empty
// prefix (filter off) or an empty/unknown name always returns false
// (= admit/show), so a sensor is never lost to a not-yet-captured name.
// Both operands live in RAM (settings + runtime), so plain strncasecmp.
//=====================================================================
static bool bleNameConfirmedMismatch(const char* name)
{
  const char* prefix = settings.sat.sBleNamePrefix;
  if (prefix[0] == '\0') return false;                    // filter off
  if (name == nullptr || name[0] == '\0') return false;   // name unknown → admit
  return (strncasecmp(name, prefix, strlen(prefix)) != 0);
}

//=====================================================================
// Find existing slot for MAC or allocate a new one in the roster
// Returns slot index (0..SAT_BLE_MAX_ROSTER-1) or -1 if full
// TASK-508: the roster is settings-backed — `settings.sat.sBleMac[i][0]`
// is non-zero iff that slot is in use. strcasecmp tolerates legacy
// lowercase entries written by older firmware via the generic settings
// POST path; new writes from onResult() are uppercased in advance.
//=====================================================================
static int bleFindOrAllocSlot(const char* mac)
{
  int emptySlot = -1;
  for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
    if (settings.sat.sBleMac[i][0] != '\0' &&
        strcasecmp(settings.sat.sBleMac[i], mac) == 0) {
      return i;  // Found existing roster entry
    }
    if (settings.sat.sBleMac[i][0] == '\0' && emptySlot < 0) {
      emptySlot = i;
    }
  }
  return emptySlot;
}

//=====================================================================
// NimBLE 2.x scan callback: parses advertisements for known sensor formats
//=====================================================================
class SATBLEScanCallbacks final : public NimBLEScanCallbacks {
  void onResult(const NimBLEAdvertisedDevice* dev) override
  {
    // TASK-931: sentinels mean "this advert did not carry the field". A parser
    // writes only the fields it actually decoded; the runtime merge below then
    // updates ONLY non-sentinel fields, so a single-object advert (e.g. a stock
    // Mijia humidity-only frame) never clobbers temperature to 0.
    float temp = NAN, hum = NAN;
    uint8_t batt = BLE_BATT_NONE;
    bool parsed = false;

    // TASK-506: count every ad; per-ad logging removed to cut spam.
    // Aggregated stats emitted by satBLELoop() once per iBleInterval.
    _bleAdCount += 1;

    // Try ATC/pvvx (UUID 0x181A) first.
    // NimBLE returns std::string by value; lifetime ends at end of this scope.
    {
      std::string atcData = dev->getServiceData(NimBLEUUID((uint16_t)ATC_SERVICE_UUID_16));
      if (atcData.length() >= 13) {
        parsed = parseBLEAtcFormat(reinterpret_cast<const uint8_t*>(atcData.data()),
                                    atcData.length(), &temp, &hum, &batt);
      }
    }

    // Fall through to BTHome v2 (UUID 0xFCD2) if ATC didn't match.
    if (!parsed) {
      std::string bthomeData = dev->getServiceData(NimBLEUUID((uint16_t)BTHOME_SERVICE_UUID_16));
      if (bthomeData.length() >= 3) {
        parsed = parseBLEBTHomeFormat(reinterpret_cast<const uint8_t*>(bthomeData.data()),
                                       bthomeData.length(), &temp, &hum, &batt);
      }
    }

    // TASK-930: fall through to Xiaomi MiBeacon (UUID 0xFE95) if BTHome didn't match.
    // Plaintext frames parse directly; encrypted frames (frame-control bit 3) are
    // decrypted first with the per-slot bindkey (provisioned via /sat/ble/bindkey).
    if (!parsed) {
      std::string mibData = dev->getServiceData(NimBLEUUID((uint16_t)MIBEACON_SERVICE_UUID_16));
      size_t mlen = mibData.length();
      if (mlen >= 5) {
        const uint8_t* md = reinterpret_cast<const uint8_t*>(mibData.data());
        uint16_t mfc = (uint16_t)(md[0] | (md[1] << 8));
        if (mfc & 0x0008) {                       // encrypted (Phase 2)
          char encMac[18];
          strlcpy(encMac, dev->getAddress().toString().c_str(), sizeof(encMac));
          for (int i = 0; encMac[i]; i++) encMac[i] = toupper((unsigned char)encMac[i]);
          int kslot = satBLERosterFindSlot(encMac);
          if (kslot >= 0 && settings.sat.sBleBindkey[kslot][0] != '\0' && mlen <= 24) {
            uint8_t buf[24];
            memcpy(buf, md, mlen);
            uint8_t addr6[6];
            size_t ptLen = 0;
            if (satBleParseMacToOnAir(encMac, addr6) &&
                mibeaconDecryptInPlace(buf, mlen, settings.sat.sBleBindkey[kslot], addr6, &ptLen)) {
              parsed = parseBLEMiBeaconFormat(buf, ptLen, &temp, &hum, &batt);
            }
          }
        } else {                                  // plaintext (Phase 1)
          parsed = parseBLEMiBeaconFormat(md, mlen, &temp, &hum, &batt);
        }
      }
    }

    if (!parsed) {
      // TASK-506: counted only; per-ad reject log removed (was main spam source).
      _bleUnknownCount += 1;
      return;
    }

    // Get MAC address — copy to fixed char buffer for storage
    char macBuf[18];
    strlcpy(macBuf, dev->getAddress().toString().c_str(), sizeof(macBuf));
    // Convert to uppercase AA:BB:CC:DD:EE:FF format
    for (int i = 0; macBuf[i]; i++) macBuf[i] = toupper((unsigned char)macBuf[i]);

    // TASK-895: capture the advertised local name. getName() is called only
    // here (after the temp-parse guard), so it runs for real sensors, not for
    // every ad — no heap churn on the high-rate reject path. May be empty on a
    // passive scan that carries no name; the boot/rescan active burst fills it.
    char nameBuf[32];
    {
      std::string nm = dev->getName();
      strlcpy(nameBuf, nm.c_str(), sizeof(nameBuf));
    }

    // TASK-508: NO filter check here — every format-pass MAC enters the
    // roster so the UI can offer self-discovery. The MAC filter
    // (settings.sat.sBleMAC) is applied later in satBLEUpdateState() to
    // pick which roster slot feeds state.sat.fBleTemp / SAT control.
    int slot = bleFindOrAllocSlot(macBuf);
    if (slot < 0) {
      _bleNoSlotCount     += 1;   // legacy counter from TASK-506
      _bleRosterFullCount += 1;   // TASK-508: surfaced via /api/v2/sat/ble/discovery
      return;                     // no per-ad log: aggregated by stats counter
    }

    // TASK-508: was-this-slot-empty determines whether we touch settings
    // (and thus need to schedule a flush). Read BEFORE entering the
    // critical section: settings.sat.sBleMac[i] is loop-task territory
    // for everything except this single onResult write, and the BLE host
    // task is the only writer to it under the mutex below.
    bool isNewSlot = (settings.sat.sBleMac[slot][0] == '\0');

    // TASK-895: ingestion gate applies to NEW admissions only. Block a brand-new
    // sensor whose name is already known AND mismatches the prefix. An existing
    // slot keeps updating (incl. its name below) so the loop-task prune
    // (satBLEPruneByNameFilter) can evict it once a passive ad reveals a
    // mismatching name. Empty/unknown name = admit — never lose a sensor before
    // its name is captured (passive getName() supplies names; the prune cleans up).
    if (isNewSlot && settings.sat.bBleNameFilterIngest && bleNameConfirmedMismatch(nameBuf)) {
      _bleFilterRejCount += 1;
      return;   // slot left empty; not admitted
    }

    // TASK-497/508: serialise slot updates against loop-task readers.
    // For a brand-new slot we also write `settings.sat.sBleMac[slot]`
    // here (loop task only reads outside the lock; writes are mutually
    // exclusive because there is exactly one BLE host task). The critical
    // section is bounded constant time (~30 stores) — microseconds.
    portENTER_CRITICAL(&_bleSensorsMux);
    if (isNewSlot) {
      strlcpy(settings.sat.sBleMac[slot], macBuf,
              sizeof(settings.sat.sBleMac[slot]));
      // Reset runtime defaults: a freshly-allocated slot must publish
      // HA discovery once before its first state update is meaningful.
      _bleRuntime[slot] = {};
    }
    // TASK-931: merge only the fields this advert decoded (sentinel = absent),
    // so a single-object frame keeps the slot's last value for the others.
    if (!isnan(temp)) {
      _bleRuntime[slot].fTemperature = temp;
      _bleRuntime[slot].iTempMs      = millis();
    }
    if (!isnan(hum)) {
      _bleRuntime[slot].fHumidity    = hum;
      _bleRuntime[slot].iHumMs       = millis();
    }
    if (batt != BLE_BATT_NONE) {
      _bleRuntime[slot].iBattery     = batt;
      _bleRuntime[slot].bBattery     = true;
    }
    _bleRuntime[slot].iRssi        = static_cast<int8_t>(dev->getRSSI());
    _bleRuntime[slot].iLastSeenMs  = millis();
    // TASK-895: only overwrite the cached name when this ad actually carried
    // one. A later passive ad with no name must not wipe the name captured
    // during the active burst.
    if (nameBuf[0] != '\0') {
      strlcpy(_bleRuntime[slot].sName, nameBuf, sizeof(_bleRuntime[slot].sName));
    }
    portEXIT_CRITICAL(&_bleSensorsMux);

    if (isNewSlot) {
      // TASK-508: defer settings.flushSettings() to the loop task — that
      // is where settingsDirty=true is allowed to be set safely. The
      // flag is read+cleared once per iBleInterval in satBLELoop().
      _bleRosterDirty = true;
    }

    _bleAcceptCount += 1;
    SATBLEDebugTf(PSTR("SAT BLE: sensor %s slot=%d temp=%.2f hum=%.2f batt=%u rssi=%d\r\n"),
                  macBuf, slot, temp, hum, (unsigned)batt,
                  (int)dev->getRSSI());
  }
};

static SATBLEScanCallbacks _bleScanCallbacks;

// TASK-995: PSRAM-aware activation gate. BLE actually runs only when the user
// enabled it AND the board can carry the ~64 KB internal-DRAM footprint safely:
// either it has PSRAM (which frees the internal room the web stack needs), or the
// user has explicitly accepted the no-PSRAM instability risk in the Web UI. On a
// no-PSRAM board with bBleEnable=true but no risk-ack, BLE stays dormant — the UI
// shows the stability warning when the user switches BLE on, and a hint in the BLE card (TASK-1693). This replaces the bare bBleEnable check at every gate.
// TASK-2025 (ADR-257): without PSRAM the scanner never starts, risk-ack or not. On .61 (beta.370) it starved the
// heap within about 2 minutes (free 7-13 KB, max block 2-5 KB, minFree 520 B) and the unit then hung without a
// restart. bBleRiskAck is kept as a setting but no longer opens this gate.
static inline bool bleActive() {
  return settings.sat.bBleEnable && psramFound();
}

// bleNeeded: is there a reason to run the scanner? The BLE stack costs about 48 kB of internal heap and nothing frees it
// before a restart, so it starts only for a sensor the user chose, or for a search the user started. "Chosen" is a pin, a
// BLE MAC on an area (a DS18B20 address has no colons), or a roster sensor with a name or a key. A roster entry alone does
// not count: the scan fills the roster by itself with any sensor nearby.
static bool bleNeeded() {
  if (_bleSearchWanted || settings.sat.sBleMAC[0] != '\0') return true;
  for (int i = 0; i < 4; i++) {
    if (strchr(settings.sat.sSensorArea[i], ':') != nullptr) return true;
  }
  for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
    if (settings.sat.sBleMac[i][0] == '\0') continue;
    if (settings.sat.sBleLabel[i][0] != '\0' || settings.sat.sBleBindkey[i][0] != '\0') return true;
  }
  return false;
}

// A start after boot needs room. NimBLEDevice::init() ignores a failed nimble_port_init() and then waits for the host
// without a time limit, so a start without enough heap would hang the loop task. The floor (ADR-395) is the measured cost
// (46 to 48 kB, bench .63 on beta.706 and beta.840) plus 22528 B, what the REST rule asks for; that unit has about 92 kB free
// without BLE.
#define BLE_LATE_START_MIN_FREE  72000
#define BLE_LATE_START_RETRY_MS  60000UL

// Why the scanner runs or not, for scan_state in GET /api/v2/sat/ble/discovery: the web UI tells it to the user.
static const char* bleScanState() {
  if (!bleActive())         return "off";          // BLE is switched off, or the board has no PSRAM
  if (_bleInitialized)      return "running";
  if (_bleStartFailed)      return "failed";       // NimBLE did not start, only a restart helps
  if (!bleNeeded())         return "idle";         // no sensor chosen and no search started
  if (_bleStartRetryMs != 0) return "low_memory";  // refused for lack of heap, satBLELoop() tries again every 60 s
  return "starting";                               // satBLELoop() has not looked at it yet
}

//=====================================================================
void satBLEInit()
{
  if (_bleStartFailed || !bleActive() || !bleNeeded()) return;

  if (!NimBLEDevice::init("")) {
    // NimBLE leaves the controller half started, so a next init() fails as well
    _bleStartFailed = true;
    DebugTln(F("SAT BLE: the Bluetooth stack did not start, restart the gateway to try again"));
    return;
  }
  _pBLEScan = NimBLEDevice::getScan();
  // wantDuplicates=true: callback fires for every advertisement, not just first
  _pBLEScan->setScanCallbacks(&_bleScanCallbacks, true);
  _pBLEScan->setActiveScan(false);                    // Passive scan to save power
  _pBLEScan->setMaxResults(BLE_SCAN_MAX_RESULTS);     // see BLE_SCAN_MAX_RESULTS at top of file
  // NimBLE-Arduino 2.x setInterval/setWindow take milliseconds.
  _pBLEScan->setInterval(BLE_SCAN_INTERVAL_MS);       // 160 ms scan-interval
  _pBLEScan->setWindow(BLE_SCAN_WINDOW_MS);           //  80 ms scan-window (50 % radio duty)

  // TASK-494: Continuous-scan model — start the scan ONCE, run forever.
  // Args: (duration_seconds=0 means forever, is_continue=false, restart=true).
  // Callbacks fire on the BLE host task as advertisements arrive; loop() is
  // never blocked. Matches the OT-Thing reference implementation, which
  // discovers BLE sensors within seconds of boot. The earlier periodic
  // 3-s/30-s model created a 30-s startup blackout plus 90 % off-time —
  // sensors were rarely seen even when in range.
  _pBLEScan->start(0, false, true);

  _bleInitialized = true;
  DebugTln(F("SAT BLE: initialized (NimBLE 2.x, continuous scan)"));

  if (settings.sat.sBleMAC[0] != '\0') {
    DebugTf(PSTR("SAT BLE: bound to MAC %s\r\n"), settings.sat.sBleMAC);
  } else {
    DebugTln(F("SAT BLE: accepting all compatible sensors"));
  }
}

//=====================================================================
// POST /api/v2/sat/ble/rescan handler: the user looks for sensors. Without a
// chosen sensor the scanner is not running yet; satBLELoop() starts it on this
// flag (loop task, this handler runs on async_tcp). It then scans until the next
// restart; after that it runs only when a sensor was chosen. When the scanner
// already runs there is nothing to do: the scan is passive and continuous.
//=====================================================================
void satBLERescanRequest()
{
  _bleSearchWanted = true;
}

//=====================================================================
// TASK-895: ingest-filter eviction. With "restrict roster" on, drop roster
// slots whose captured advertised name is a CONFIRMED mismatch and which are
// not the selected sensor. Runs on the loop task (settings writes are safe
// here), so it prunes the neighbours that passive-first admission let in with
// an empty name — passive getName() supplies the names this acts on as ads
// arrive. NOTE: best-effort — a sensor whose name never appears in its
// advertisement (e.g. some BTHome configs put the name only in the
// scan-response) stays admitted under the empty-name rule.
//=====================================================================
static void satBLEPruneByNameFilter()
{
  if (!settings.sat.bBleNameFilterIngest) return;
  if (settings.sat.sBleNamePrefix[0] == '\0') return;
  for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
    if (settings.sat.sBleMac[i][0] == '\0') continue;
    // Never evict the user's selected sensor, whatever its name.
    if (settings.sat.sBleMAC[0] != '\0' &&
        strcasecmp(settings.sat.sBleMac[i], settings.sat.sBleMAC) == 0) continue;
    char nm[32];
    portENTER_CRITICAL(&_bleSensorsMux);
    strlcpy(nm, _bleRuntime[i].sName, sizeof(nm));
    portEXIT_CRITICAL(&_bleSensorsMux);
    if (bleNameConfirmedMismatch(nm)) {
      SATBLEDebugTf(PSTR("SAT BLE: prune slot=%d mac=%s name=\"%s\" (name-filter mismatch)\r\n"),
                    i, settings.sat.sBleMac[i], nm);
      satBLERosterForget(settings.sat.sBleMac[i]);  // loop-task settings mutation
    }
  }
}

//=====================================================================
void satBLELoop()
{
  if (!bleActive()) return;

  // Late start: BLE was enabled, a sensor was chosen or a search was started after boot
  if (!_bleInitialized) {
    if (_bleStartFailed || !bleNeeded()) return;
    if (_bleStartRetryMs != 0 && (millis() - _bleStartRetryMs) < BLE_LATE_START_RETRY_MS) return;
    if (platformFreeHeap() < BLE_LATE_START_MIN_FREE) {
      DebugTf(PSTR("SAT BLE: not started, %lu B free and it needs %lu B, largest block %lu B, next try in 60 s\r\n"),
              (unsigned long)platformFreeHeap(), (unsigned long)BLE_LATE_START_MIN_FREE, (unsigned long)platformMaxFreeBlock());
      _bleStartRetryMs = millis();
      return;
    }
    satBLEInit();
    if (!_bleInitialized) return;
  }

  // TASK-494: scan runs continuously since satBLEInit(). Here we only
  // throttle the publish/state-update cadence so MQTT and state.sat.*
  // are refreshed every iBleInterval seconds rather than on every loop
  // iteration. Scan callbacks update _bleSensors[] in real time on the
  // BLE host task; satBLEUpdateState() picks the best slot and copies
  // it into state.sat.* for SAT control input + MQTT publishing.
  uint32_t interval = (uint32_t)settings.sat.iBleInterval * 1000UL;
  if ((millis() - _bleLastPublishMs) < interval) return;
  _bleLastPublishMs = millis();

  // TASK-506: emit aggregated scan-stats once per iBleInterval, then reset.
  // Replaces the per-ad SATBLEDebug spam in onResult(). Same gate
  // (state.debug.bSATBLE via SATBLEDebugTf macro) so toggling key '7'
  // still controls visibility, but at fixed volume regardless of RF traffic.
  uint32_t windowMs = millis() - _bleStatsLastMs;
  SATBLEDebugTf(PSTR("SAT BLE: %us window: %u ads, %u accepted, %u filter-rej, %u unknown, %u no-slot\r\n"),
                (unsigned)(windowMs / 1000),
                (unsigned)_bleAdCount, (unsigned)_bleAcceptCount,
                (unsigned)_bleFilterRejCount, (unsigned)_bleUnknownCount,
                (unsigned)_bleNoSlotCount);
  // C++20 deprecates chained assignment with a volatile-qualified left
  // operand (-Wvolatile). Reset each counter individually.
  _bleAdCount        = 0;
  _bleAcceptCount    = 0;
  _bleFilterRejCount = 0;
  _bleUnknownCount   = 0;
  _bleNoSlotCount    = 0;
  _bleStatsLastMs = millis();

  // TASK-508: drain roster-dirty flag set by onResult() on the BLE host
  // task when a NEW MAC was added. Recompute populated-slot count and
  // route through updateSetting() so the existing 2-s debounce flushes
  // /settings.ini exactly once per burst, regardless of how many new
  // MACs arrived. updateSetting() is the only public API that marks
  // the (file-static) settingsDirty flag.
  if (_bleRosterDirty) {
    _bleRosterDirty = false;
    uint8_t cnt = 0;
    for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
      if (settings.sat.sBleMac[i][0] != '\0') cnt++;
    }
    char cntBuf[8];
    snprintf_P(cntBuf, sizeof(cntBuf), PSTR("%u"), (unsigned)cnt);
    updateSetting("SATblerostercount", cntBuf);
    SATBLEDebugTf(PSTR("SAT BLE: roster updated, %u slot(s) in use\r\n"),
                  (unsigned)cnt);
  }

  // TASK-895: prune roster slots that the name filter rejects (ingest mode).
  // Runs before auto-select so a mismatched neighbour can never be auto-picked.
  satBLEPruneByNameFilter();

  // TASK-3011 (entry 451): no auto-select. TASK-508 pinned the only fresh sensor by itself, which could be a neighbour's;
  // BLE now feeds SAT only from a sensor the user pinned.
  satBLEUpdateState();
}

//=====================================================================
// Update global state from best available BLE sensor
//=====================================================================
void satBLEUpdateState()
{
  uint32_t now = millis();
  uint8_t sensorCount = 0;
  bool havePin = (settings.sat.sBleMAC[0] != '\0');
  int pinnedSlot = -1;      // fresh roster slot whose MAC matches the pin
  int firstFreshChosenSlot = -1;  // TASK-3011: first fresh slot the user assigned to an area (the only failover target)

  for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
    // TASK-508: roster-occupied test reads settings (loop-task only writer
    // outside this is via REST/Forget which also runs here). Skip empty
    // slots without taking the BLE mutex.
    if (settings.sat.sBleMac[i][0] == '\0') continue;

    // TASK-497: snapshot the runtime under the BLE mutex, then process
    // the local copy without the lock. Critical section is one struct
    // copy (~32 bytes).
    BLERuntime snap;
    portENTER_CRITICAL(&_bleSensorsMux);
    snap = _bleRuntime[i];
    portEXIT_CRITICAL(&_bleSensorsMux);

    snap.fTemperature = bleTempOrNan(snap);
    snap.fHumidity    = bleHumOrNan(snap);
    if ((snap.iTempMs != 0 && isnan(snap.fTemperature)) || (snap.iHumMs != 0 && isnan(snap.fHumidity))) {   // too old: forget the time, as below for the sensor itself
      portENTER_CRITICAL(&_bleSensorsMux);
      if (isnan(snap.fTemperature) && _bleRuntime[i].iTempMs == snap.iTempMs) _bleRuntime[i].iTempMs = 0;
      if (isnan(snap.fHumidity)    && _bleRuntime[i].iHumMs  == snap.iHumMs)  _bleRuntime[i].iHumMs  = 0;
      portEXIT_CRITICAL(&_bleSensorsMux);
    }

    // No sample yet (roster entry just allocated, ad never reseen),
    // or sample is stale beyond BLE_STALE_MS: the roster entry stays
    // (TASK-508: manual drop only via UI Forget) but data is not eligible
    // as a SAT input.
    if (snap.iLastSeenMs == 0) continue;
    if ((uint32_t)(millis() - snap.iLastSeenMs) > BLE_STALE_MS) {   // the time now, not `now`: an advert can come in after that was read
      // TASK-3771: forget the time, or this old reading looks new again when millis() is back at it, 49.7 days later.
      portENTER_CRITICAL(&_bleSensorsMux);
      if (_bleRuntime[i].iLastSeenMs == snap.iLastSeenMs) _bleRuntime[i].iLastSeenMs = 0;   // not when a new advert came in meanwhile
      portEXIT_CRITICAL(&_bleSensorsMux);
      continue;
    }

    sensorCount++;
    // TASK-1665: the loop-task side of the reader, slot number only (the MAC never enters the recorder)
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryEvBle((uint8_t)i, snap.fTemperature, snap.fHumidity, bleBattOrNone(snap), snap.iRssi);   // TASK-1473
#endif

    // TASK-1153: area fan-out. An area maps to exactly one sensor reference, so a
    // BLE MAC and a Dallas address can never claim the same area and each area keeps
    // a single writer. The Dallas poll loop does the mirror of this in sensors_ext.ino.
    if (!isnan(snap.fTemperature)) {
      for (uint8_t areaIdx = 0; areaIdx < 4; areaIdx++) {
        if (settings.sat.sSensorArea[areaIdx][0] == '\0') continue;
        if (strcasecmp(settings.sat.sSensorArea[areaIdx], settings.sat.sBleMac[i]) == 0) {
          satSetAreaTemp(areaIdx, snap.fTemperature);
          if (firstFreshChosenSlot < 0) firstFreshChosenSlot = i;   // TASK-3011: a sensor the user assigned to an area
        }
      }
    }
    if (havePin && pinnedSlot < 0 && !isnan(snap.fTemperature) &&
        strcasecmp(settings.sat.sBleMac[i], settings.sat.sBleMAC) == 0) {
      pinnedSlot = i;
    }
  }

  state.sat.iBleSensorCount = sensorCount;

  // TASK-762, TASK-3011 (entry 451 and Robert's Q2/Q3 answers): pick which fresh slot drives SAT. Only a sensor the user
  // chose drives it, never a roster sensor that merely advertises nearby (it could be a neighbour's).
  //  - no pin set:            none (BLE is shown and published, it does not drive SAT).
  //  - pin set and fresh:     the pinned slot (auto-recovery from failover).
  //  - pin set but stale:     with bBleFailover (default off), the first fresh sensor the user assigned to an area
  //                           (sSensorArea); else none, and satGetRoomTemp() falls back to the next source.
  int chosen = -1;
  bool failover = false;
  if (havePin && pinnedSlot >= 0) {
    chosen = pinnedSlot;
  } else if (havePin && settings.sat.bBleFailover && firstFreshChosenSlot >= 0) {
    chosen = firstFreshChosenSlot;
    failover = true;
  }

  // TASK-3011 (Q3 C): once per boot, the SAT log names the kept pin until the user confirms or changes it.
  static bool s_pinNoticeLogged = false;
  if (settings.sat.bBlePinNotice && havePin && !s_pinNoticeLogged) {
    s_pinNoticeLogged = true;
    satNarratef_P(PSTR("SAT uses BLE sensor %.17s: confirm or change it on the SAT page"), settings.sat.sBleMAC);   // TASK-3056: sBleMAC is char[18], at most 17 characters
  }

  if (chosen < 0) {
    if (state.sat.bBleTempValid) {
      SATBLEDebugTf(PSTR("SAT BLE: no valid sensor (count=%u, all stale or filter mismatch)\r\n"),
                    (unsigned)sensorCount);
    }
    state.sat.bBleTempValid = false;
    _bleFailoverActive = false;
    return;
  }

  BLERuntime snap;
  portENTER_CRITICAL(&_bleSensorsMux);
  snap = _bleRuntime[chosen];
  portEXIT_CRITICAL(&_bleSensorsMux);
  state.sat.fBleTemp       = snap.fTemperature;
  state.sat.fBleHumidity   = bleHumOrNan(snap);
  state.sat.iBleBattery    = bleBattOrNone(snap);
  state.sat.iBleRssi       = snap.iRssi;
  state.sat.bBleTempValid  = true;
  state.sat.iBleTempLastMs = snap.iTempMs;

  // Log failover/recovery transitions once, not every cycle.
  if (failover && !_bleFailoverActive) {
    _bleFailoverActive = true;
    SATBLEDebugTf(PSTR("SAT BLE: FAILOVER pinned %s stale -> slot=%d mac=%s temp=%.2f\r\n"),
                  settings.sat.sBleMAC, chosen, settings.sat.sBleMac[chosen], snap.fTemperature);
  } else if (!failover && _bleFailoverActive) {
    _bleFailoverActive = false;
    SATBLEDebugTf(PSTR("SAT BLE: RECOVERED to pinned %s slot=%d\r\n"),
                  settings.sat.sBleMAC, chosen);
  } else {
    SATBLEDebugTf(PSTR("SAT BLE: best sensor slot=%d mac=%s temp=%.2f age=%ums%s\r\n"),
                  chosen, settings.sat.sBleMac[chosen], snap.fTemperature,
                  (unsigned)(now - snap.iLastSeenMs), failover ? " (failover)" : "");
  }
}

//=====================================================================
// Publish BLE sensor data to MQTT
// (MAC compact-form helper satBLEMacToCompact() lives in MQTTstuff.ino;
//  declared in OTGW-firmware.h. TASK-492 consolidated the duplicate
//  bleMacCompactLocal helper that previously lived here.)
//=====================================================================
void satBLEPublishMQTT()
{
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return;
  if (!bleActive()) return;

  // ADR-111: on-change + jittered heartbeat. Shadows are BSS zero-init.
  static SATShadowF s_ble_temp, s_ble_humidity;
  static SATShadowI s_ble_rssi, s_ble_battery, s_ble_sensor_count;
  static SATShadowB s_ble_temp_valid;

  // --- Legacy flat topics (best/configured slot) — backwards compat ---
  if (state.sat.bBleTempValid) {
    publishIfChangedF(F("sat/ble_temp"),        state.sat.fBleTemp,             s_ble_temp,     SAT_EPS_TEMP, 2, false);
    if (!isnan(state.sat.fBleHumidity)) publishIfChangedF(F("sat/ble_humidity"), state.sat.fBleHumidity, s_ble_humidity, SAT_EPS_TEMP_COARSE, 2, false);
    publishIfChangedI(F("sat/ble_sensor_rssi"), (int32_t)state.sat.iBleRssi,    s_ble_rssi,     false);
    if (state.sat.iBleBattery != BLE_BATT_NONE) publishIfChangedI(F("sat/ble_battery"), (int32_t)state.sat.iBleBattery, s_ble_battery, false);
  }

  publishIfChangedI(F("sat/ble_sensor_count"), (int32_t)state.sat.iBleSensorCount, s_ble_sensor_count, false);
  publishIfChangedB(F("sat/ble_temp_valid"),   state.sat.bBleTempValid,             s_ble_temp_valid,  false);

  // --- TASK-488/508: per-MAC state topics + one-shot HA discovery ---
  // TASK-508 changes: publish ONLY for the user-selected MAC (one in the
  // roster). Other roster slots are visible in /api/v2/sat/ble/discovery
  // for the UI, but do not flood HA with passive entries the user never
  // configured. Forget-with-HA-cleanup (Block C) wipes the selected
  // sensor's retained discovery configs when removed.
  if (settings.sat.sBleMAC[0] == '\0') return;  // no selection → no publish

  int selectedSlot = -1;
  for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
    if (settings.sat.sBleMac[i][0] == '\0') continue;
    if (strcasecmp(settings.sat.sBleMac[i], settings.sat.sBleMAC) == 0) {
      selectedSlot = i;
      break;
    }
  }
  if (selectedSlot < 0) return;  // selected MAC not in roster (yet)

  // Snapshot runtime under the mutex; publish from the local copy so
  // network I/O never holds the BLE lock.
  BLERuntime snap;
  portENTER_CRITICAL(&_bleSensorsMux);
  snap = _bleRuntime[selectedSlot];
  portEXIT_CRITICAL(&_bleSensorsMux);

  if (snap.iLastSeenMs == 0) return;
  if ((millis() - snap.iLastSeenMs) > BLE_STALE_MS) return;

  char macCompact[BLE_MAC_COMPACT_SIZE];
  satBLEMacToCompact(settings.sat.sBleMac[selectedSlot], macCompact,
                     sizeof(macCompact));
  if (macCompact[0] == '\0') return;  // malformed MAC

  if (!snap.bDiscoveryPublished) {
    // TASK-493 (1A-H1): only mark discovery as published when the helper
    // actually succeeded. A transient first-scan failure (MQTT not yet
    // connected, low heap, broker hiccup) will retry on the next
    // iBleInterval cycle instead of permanently silencing HA discovery.
    // TASK-508: pass the user-set label (may be empty — falls back to
    // legacy "BLE <mac>" form inside satBLEPublishOneDiscovery).
    const char* lbl = settings.sat.sBleLabel[selectedSlot];
    if (satBLEPublishHaDiscovery(macCompact,
                                  settings.sat.sBleMac[selectedSlot],
                                  lbl)) {
      portENTER_CRITICAL(&_bleSensorsMux);
      _bleRuntime[selectedSlot].bDiscoveryPublished = true;
      _bleRuntime[selectedSlot].bDiscoveryDirty     = false;
      portEXIT_CRITICAL(&_bleSensorsMux);
    }
  }

  satBLEPublishStateTopics(macCompact,
                           bleTempOrNan(snap),
                           bleHumOrNan(snap),
                           bleBattOrNone(snap),
                           snap.iRssi);
}

//=====================================================================
// Send BLE status as part of SAT JSON status
//=====================================================================
// TASK-885: appends the ble_* fields into the caller's already-open SAT-status
// root object via the shared JsonEmit writer. Emits BARE fields only — does NOT
// open/close a container or finalise; satSendStatusJSON() owns the root object
// and the AsyncResponseStream, calling je.endObject() + restFinalize() once
// after this returns. JsonEmit serialises NaN/Inf as null natively, so the old
// raw-restSendContent scramble gotcha is gone.
// TASK-883: sat/status is now a true chunked/pull stream whose emit closure
// re-runs per TCP window and MUST be byte-deterministic (jsonChunked.h). The
// volatile BLE telemetry (state.sat.bBle*/fBle*/iBle*) and the autonomous
// _bleFailoverActive flag are frozen by the caller into its per-response snapshot
// and passed in here, so this helper reads only the frozen `sat` snapshot + the
// passed flag + request-stable settings.* — never live volatile state.
void satBLESendStatusJSON(JsonEmit& je, const SATRuntimeSection& sat, bool bleFailoverActive)
{
  je.field(F("ble_enable"),          settings.sat.bBleEnable);
  je.field(F("ble_failover"),        settings.sat.bBleFailover);
  // TASK-3011 (Q3 C): the upgrade kept a stored pin; the SAT page asks "SAT uses BLE sensor <name>: confirm or change"
  // until the user writes ble_mac (the same MAC confirms it).
  je.field(F("ble_pin_notice"),      settings.sat.bBlePinNotice);
  je.field(F("ble_failover_active"), bleFailoverActive);
  je.field(F("ble_temp_valid"),      sat.bBleTempValid);
  if (sat.bBleTempValid) {
    je.field(F("ble_temp"),     sat.fBleTemp);
    if (!isnan(sat.fBleHumidity)) je.field(F("ble_humidity"), sat.fBleHumidity);   // TASK-3863: left out when there is none
    je.field(F("ble_rssi"),     (int32_t)sat.iBleRssi);
    if (sat.iBleBattery != BLE_BATT_NONE) je.field(F("ble_battery"), (int32_t)sat.iBleBattery);   // TASK-3864
  }
  je.field(F("ble_sensor_count"), (int32_t)sat.iBleSensorCount);
  if (settings.sat.sBleMAC[0] != '\0') {
    je.field(F("ble_mac"), settings.sat.sBleMAC);
  }
}

// Accessor so satSendStatusJSON() (another translation unit) can freeze the BLE
// failover flag into its deterministic per-response snapshot (TASK-883).
bool satBLEFailoverActive() { return _bleFailoverActive; }

//=====================================================================
// TASK-508: BLE roster REST helpers
// All run on the Arduino loop task (called from handleSAT() in
// restAPI.ino). Settings mutations go through updateSetting() so the
// existing 2-s debounce / flushSettings() pipeline persists them.
//=====================================================================

// Find the slot index that contains `mac`, or -1 if not in roster.
static int satBLERosterFindSlot(const char* mac)
{
  if (!mac || !mac[0]) return -1;
  for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
    if (settings.sat.sBleMac[i][0] != '\0' &&
        strcasecmp(settings.sat.sBleMac[i], mac) == 0) {
      return i;
    }
  }
  return -1;
}

// Stream the discovery roster as JSON (top-level meta fields plus a
// "sensors" array of per-slot objects). ADR-141 / TASK-885: streaming
// JsonEmit writer replaces the JsonDocument path — emitted field-by-field
// into the AsyncResponseStream with no materialised document. The label is
// a char[] so it binds to field(const char*), which escapes via
// jsonEscapeTo (replaces the old manual escapeJsonStringTo scaffolding).
void satBLERosterSendJSON()
{
  const uint32_t now = millis();

  uint8_t cnt = 0;
  for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
    if (settings.sat.sBleMac[i][0] != '\0') cnt++;
  }

  AsyncResponseStream* strm = restBeginStreamSized("application/json", REST_SIZE_BLE_ROSTER);
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                 // root {
    je.field(F("max_slots"),          (int32_t)SAT_BLE_MAX_ROSTER);
    je.field(F("populated_slots"),    (int32_t)cnt);
    je.field(F("roster_full"),        (cnt >= SAT_BLE_MAX_ROSTER));
    // TASK-995: PSRAM-aware BLE policy signals for the UI consent gate.
    // psram=1 -> BLE runs freely; psram=0 -> UI must obtain risk acknowledgement
    // before BLE actually scans (active reflects the runtime bleActive() decision).
    je.field(F("psram"),              (int32_t)(psramFound() ? 1 : 0));
    je.field(F("ble_enable"),         settings.sat.bBleEnable);
    je.field(F("risk_ack"),           settings.sat.bBleRiskAck);
    je.field(F("active"),             bleActive());
    je.field(F("scanning"),           _bleInitialized);   // false: BLE is allowed, but no sensor was chosen and no search was started
    je.field(F("scan_state"),         bleScanState());
    je.field(F("dropped_since_full"), (int32_t)_bleRosterFullCount);
    je.field(F("selected_mac"),       settings.sat.sBleMAC);
    je.field(F("name_prefix"),        settings.sat.sBleNamePrefix);    // TASK-895
    je.field(F("filter_ingest"),      settings.sat.bBleNameFilterIngest); // TASK-895

    je.beginArray(F("sensors"));      // "sensors":[
    for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
      if (settings.sat.sBleMac[i][0] == '\0') continue;

      BLERuntime snap;
      portENTER_CRITICAL(&_bleSensorsMux);
      snap = _bleRuntime[i];
      portEXIT_CRITICAL(&_bleSensorsMux);

      bool fresh      = (snap.iLastSeenMs > 0 &&
                         (now - snap.iLastSeenMs) <= BLE_STALE_MS);
      bool isSelected = (settings.sat.sBleMAC[0] != '\0' &&
                         strcasecmp(settings.sat.sBleMac[i],
                                    settings.sat.sBleMAC) == 0);

      je.beginObject();               // element {
      je.field(F("slot"),     (int32_t)i);
      je.field(F("mac"),      settings.sat.sBleMac[i]);
      je.field(F("label"),    settings.sat.sBleLabel[i]);
      je.field(F("has_key"),  settings.sat.sBleBindkey[i][0] != '\0');  // TASK-930: bindkey present? (never expose the key itself)
      je.field(F("name"),     snap.sName);          // TASK-895: advertised BLE name (runtime)
      const float temp = bleTempOrNan(snap);
      if (!isnan(temp)) je.field(F("temp"), temp);   // TASK-3858: left out when there is none
      const float hum = bleHumOrNan(snap);
      if (!isnan(hum)) je.field(F("hum"), hum);      // TASK-3863
      if (snap.bBattery) je.field(F("battery"), (uint32_t)snap.iBattery);   // TASK-3864
      je.field(F("rssi"),     (int32_t)snap.iRssi);
      je.field(F("age_ms"),   (uint32_t)(fresh ? (now - snap.iLastSeenMs) : 0));
      je.field(F("valid"),    fresh);
      je.field(F("selected"), isSelected);
      je.endObject();                 // close element
    }
    je.endArray();                    // close "sensors"
    je.endObject();                   // close root
  }
  restFinalize();
}

// Promote a roster MAC to the active SAT input. Returns false if mac
// is not in the roster.
bool satBLERosterSelect(const char* mac)
{
  if (!mac || !mac[0]) return false;
  int slot = satBLERosterFindSlot(mac);
  if (slot < 0) return false;

  // Canonicalise to uppercase before persisting (matches onResult form).
  char macUpper[18];
  strlcpy(macUpper, mac, sizeof(macUpper));
  for (int p = 0; macUpper[p]; p++) {
    macUpper[p] = toupper((unsigned char)macUpper[p]);
  }
  updateSetting("SATblemac", macUpper);

  // Force re-publish so HA discovery reflects the new selection
  // (label may have changed since this slot was last published).
  portENTER_CRITICAL(&_bleSensorsMux);
  _bleRuntime[slot].bDiscoveryPublished = false;
  _bleRuntime[slot].bDiscoveryDirty     = true;
  portEXIT_CRITICAL(&_bleSensorsMux);
  return true;
}

// Set or update the user-friendly label for a roster slot.
// Empty `label` clears the label. Returns false if mac is not in roster.
bool satBLERosterSetLabel(const char* mac, const char* label)
{
  if (!mac || !mac[0] || !label) return false;
  int slot = satBLERosterFindSlot(mac);
  if (slot < 0) return false;

  char keyBuf[20];
  snprintf_P(keyBuf, sizeof(keyBuf), PSTR("SATblelabel%d"), slot);
  updateSetting(keyBuf, label);

  // If this is the selected MAC, queue a HA-discovery refresh so the
  // friendly_name updates on the next publish cycle.
  bool isSelected = (settings.sat.sBleMAC[0] != '\0' &&
                     strcasecmp(settings.sat.sBleMac[slot],
                                settings.sat.sBleMAC) == 0);
  if (isSelected) {
    portENTER_CRITICAL(&_bleSensorsMux);
    _bleRuntime[slot].bDiscoveryPublished = false;
    _bleRuntime[slot].bDiscoveryDirty     = true;
    portEXIT_CRITICAL(&_bleSensorsMux);
  }
  return true;
}

// TASK-930 Phase 2: set (or clear) a roster slot's MiBeacon bindkey.
// Unlike label/select, this ALLOCATES a slot for a not-yet-seen MAC, because an
// encrypted sensor cannot self-announce into the roster until it has a key — the
// user provisions MAC + bindkey together (both come from the pvvx/Xiaomi-cloud
// tooling). Pass an empty key to clear. settingStuff validates empty|32-hex and
// lowercases. Returns false only if the roster is full (and the MAC is new).
bool satBLERosterSetBindkey(const char* mac, const char* key)
{
  if (!mac || !mac[0] || !key) return false;
  char macUp[18];
  strlcpy(macUp, mac, sizeof(macUp));
  for (int i = 0; macUp[i]; i++) macUp[i] = toupper((unsigned char)macUp[i]);

  int slot = satBLERosterFindSlot(macUp);
  if (slot < 0) {
    slot = bleFindOrAllocSlot(macUp);     // provision a new slot
    if (slot < 0) return false;           // roster full
    char k[20];
    snprintf_P(k, sizeof(k), PSTR("SATblemac%d"), slot);
    updateSetting(k, macUp);
  }
  char k[24];
  snprintf_P(k, sizeof(k), PSTR("SATblebindkey%d"), slot);
  updateSetting(k, key);                  // validated + lowercased in updateSetting
  return true;
}

// Drop a roster slot — clears persistent fields and runtime data.
// If the forgotten MAC was the active selection, also clears sBleMAC
// AND wipes its retained HA-discovery configs (Block C extension).
// Returns false if mac is not in roster.
bool satBLERosterForget(const char* mac)
{
  if (!mac || !mac[0]) return false;
  int slot = satBLERosterFindSlot(mac);
  if (slot < 0) return false;

  bool isSelected = (settings.sat.sBleMAC[0] != '\0' &&
                     strcasecmp(settings.sat.sBleMac[slot],
                                settings.sat.sBleMAC) == 0);

  // Snapshot publish state and reset runtime under the mutex.
  bool wasPublished;
  portENTER_CRITICAL(&_bleSensorsMux);
  wasPublished = _bleRuntime[slot].bDiscoveryPublished;
  _bleRuntime[slot] = {};
  portEXIT_CRITICAL(&_bleSensorsMux);

  // HA cleanup BEFORE clearing the MAC string — we still need it for
  // the topic path. Publishes 4 zero-byte retained payloads so HA
  // removes the device. Only relevant when the selected slot's
  // discovery configs were ever published; an unpublished slot has
  // nothing to wipe.
  if (isSelected && wasPublished) {
    char macCompact[BLE_MAC_COMPACT_SIZE];
    satBLEMacToCompact(settings.sat.sBleMac[slot], macCompact,
                       sizeof(macCompact));
    if (macCompact[0] != '\0') {
      satBLEUnpublishDiscovery(macCompact);
    }
  }

  // Clear persistent slot fields via updateSetting (settings.ini flush).
  char keyBuf[24];
  snprintf_P(keyBuf, sizeof(keyBuf), PSTR("SATblemac%d"), slot);
  updateSetting(keyBuf, "");
  snprintf_P(keyBuf, sizeof(keyBuf), PSTR("SATblelabel%d"), slot);
  updateSetting(keyBuf, "");
  snprintf_P(keyBuf, sizeof(keyBuf), PSTR("SATblebindkey%d"), slot);  // TASK-930 Phase 2
  updateSetting(keyBuf, "");

  if (isSelected) {
    updateSetting("SATblemac", "");
  }

  // Recompute populated count.
  uint8_t cnt = 0;
  for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
    if (settings.sat.sBleMac[i][0] != '\0') cnt++;
  }
  char cntBuf[8];
  snprintf_P(cntBuf, sizeof(cntBuf), PSTR("%u"), (unsigned)cnt);
  updateSetting("SATblerostercount", cntBuf);
  return true;
}

#endif // HAS_SAT_BLE
