/*
***************************************************************************
**  Module   : SATcontrol.ino
**  Description: SAT (Smart Autotune Thermostat) control loop
**
**  Ported from SAT Python custom component (releases/thermo-nova)
**  Original SAT component by Alex Wijnholds (https://github.com/Alexwijn/SAT)
**  SAT concept and algorithm design by George Dellas
**
**  Standalone smart heating controller embedded in OTGW firmware.
**  Uses OpenTherm data directly from OTcurrentSystemState.
**  Optional external sensor input via MQTT/REST.
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**  TERMS OF USE: GNU GPLv3. See bottom of OTGW-firmware.h
***************************************************************************
*/

// Per-module conditional debug — toggle with key '5' in telnet debug menu
#define SATDebugTf(fmt, ...)  DEBUG_GATED(bSAT, DBGREC_SAT, DebugTfX, fmt,  ##__VA_ARGS__)
#define SATDebugTln(s)        DEBUG_GATED(bSAT, DBGREC_SAT, DebugTlnX, s)
#define SATDebugf(fmt, ...)   DEBUG_GATED(bSAT, DBGREC_SAT, DebugfX, fmt,   ##__VA_ARGS__)
// SATTICK lines: to telnet with SAT debug on (as before); with SAT debug off, only to the remote telemetry recorder while it
// records (TASK-2905, PoC env only). Each argument is evaluated once on either path.
#if !HAS_REMOTE_TELEMETRY
#define remoteTelemetrySatTickf(fmt, ...)  do {} while (0)
#endif
#define SATTickTf(fmt, ...)   do { if (state.debug.bSAT) DebugTf(fmt, ##__VA_ARGS__); else remoteTelemetrySatTickf(fmt, ##__VA_ARGS__); } while(0)
// High-volume SAT trace (per pass, PID detail), key '8', default off (TASK-1521)
#define SATTraceTf(fmt, ...)  DEBUG_GATED(bSATTrace, DBGREC_SATTRACE, DebugTfX, fmt, ##__VA_ARGS__)
#define SATTraceTln(s)        DEBUG_GATED(bSATTrace, DBGREC_SATTRACE, DebugTlnX, s)

// --- SAT test-observability narration (TASK-815) ---
// Emits one plain-language line to BOTH sinks so Telnet and the Web UI live-log
// never drift. Always-on (NOT gated by state.debug.bSAT) but transition-only at
// the call sites, so volume stays low. Web UI lines carry prefix 'S'.
// 128: the longest line, the self-tune report with two 11-character coefficients, needs 103 characters
// (TASK-1663; tests/test_sat_narrate_fits.py checks every satNarrate*_P format against SAT_NARRATE_BUF - 1).
#define SAT_NARRATE_BUF 128

// TASK-1337: ot_log_buffer has one writer, the loop task. satNarrate*() is also reached from
// REST handlers and the settings POST (async_tcp task), so it never sends: it posts the line to
// a small ring and satWsEventDrain(), called from satControlLoop() on the loop task, sends it.
// The ring holds SAT_WS_RING_N lines; the producer side is a few memcpy under a portMUX spinlock
// (no heap, no String). When the ring is full the OLDEST line is dropped (the newest state
// matters most) and counted; the drain then logs one "dropped" line.
// SAT_WS_RING_BEGIN
#define SAT_WS_RING_N 4
struct SatWsEvent { char prefix; char msg[SAT_NARRATE_BUF]; };
static SatWsEvent g_satWsRing[SAT_WS_RING_N];
static uint8_t g_satWsHead = 0;     // oldest entry
static uint8_t g_satWsCount = 0;
static uint16_t g_satWsDropped = 0;
static portMUX_TYPE g_satWsMux = portMUX_INITIALIZER_UNLOCKED;

// Any task. msg is a DRAM string; it is truncated to SAT_NARRATE_BUF - 1.
static void satWsEventPost(char prefix, const char *msg) {
  if (!msg) return;
  portENTER_CRITICAL(&g_satWsMux);
  if (g_satWsCount == SAT_WS_RING_N) {              // full: drop the oldest
    g_satWsHead = (uint8_t)((g_satWsHead + 1) % SAT_WS_RING_N);
    g_satWsCount--;
    if (g_satWsDropped < 0xFFFF) g_satWsDropped++;
  }
  SatWsEvent &e = g_satWsRing[(g_satWsHead + g_satWsCount) % SAT_WS_RING_N];
  e.prefix = prefix;
  strlcpy(e.msg, msg, sizeof(e.msg));
  g_satWsCount++;
  portEXIT_CRITICAL(&g_satWsMux);
}

// Take the oldest entry; false when empty. Any task, normally the loop task.
static bool satWsEventTake(char &prefix, char *msg, size_t msgLen, uint16_t &dropped) {
  bool got = false;
  portENTER_CRITICAL(&g_satWsMux);
  dropped = g_satWsDropped;
  g_satWsDropped = 0;
  if (g_satWsCount > 0) {
    prefix = g_satWsRing[g_satWsHead].prefix;
    strlcpy(msg, g_satWsRing[g_satWsHead].msg, msgLen);
    g_satWsHead = (uint8_t)((g_satWsHead + 1) % SAT_WS_RING_N);
    g_satWsCount--;
    got = true;
  }
  portEXIT_CRITICAL(&g_satWsMux);
  return got;
}
// SAT_WS_RING_END

// Loop task only: the single writer of ot_log_buffer for SAT events.
static void satWsEventDrain() {
  // No struct type in the signature: the Arduino prototype generator would place its
  // prototype above the struct definition.
  char prefix;
  char msg[SAT_NARRATE_BUF];
  uint16_t dropped;
  while (satWsEventTake(prefix, msg, sizeof(msg), dropped)) {
    if (dropped) {
      char note[SAT_NARRATE_BUF];
      snprintf_P(note, sizeof(note), PSTR("SAT: %u log lines dropped"), (unsigned)dropped);
      sendEventToWebSocket('!', note);
    }
    sendEventToWebSocket(prefix, msg);
  }
}

void satNarrate_P(PGM_P msg_P) {
  if (!msg_P) return;
  char buf[SAT_NARRATE_BUF];
  snprintf_P(buf, sizeof(buf), PSTR("%s"), msg_P);
  DebugTf(PSTR("SAT: %s\r\n"), buf);          // Telnet sink
  satWsEventPost('S', buf);                   // Web UI live-log sink (prefix 'S'), sent by the loop task
}
void satNarratef_P(PGM_P fmt_P, ...) {
  if (!fmt_P) return;
  char buf[SAT_NARRATE_BUF];
  va_list args;
  va_start(args, fmt_P);
  vsnprintf_P(buf, sizeof(buf), fmt_P, args);
  va_end(args);
  DebugTf(PSTR("SAT: %s\r\n"), buf);          // Telnet sink
  satWsEventPost('S', buf);                   // Web UI live-log sink (prefix 'S'), sent by the loop task
}
// Called from settingStuff.ino (async_tcp task): the WS line of a rejected SATsimulation enable.
void satPostWsEvent_P(char prefix, PGM_P msg_P) {
  if (!msg_P) return;
  char buf[SAT_NARRATE_BUF];
  snprintf_P(buf, sizeof(buf), PSTR("%s"), msg_P);
  satWsEventPost(prefix, buf);
}

#include "SATchEnable.h"
#include "SATconfirm.h"

// --- Heating Curve Constants ---
static const float SAT_HC_BASE_OFFSET_FLOOR  = 20.0f;   // Underfloor base offset
static const float SAT_HC_BASE_OFFSET_RAD    = 27.2f;   // Radiator base offset
static const float SAT_HC_REF_TEMP           = 20.0f;   // Reference temperature

// --- Control Constants ---
static const float SAT_MIN_SETPOINT          = 10.0f;   // Minimum boiler setpoint °C
static const float SAT_COLD_SETPOINT_RAD     = 28.2f;   // Radiators: requested setpoint below this => no heating, boiler off (TASK-891.2)
static const float SAT_COLD_SETPOINT_FLOOR   = 22.0f;   // Underfloor: requested setpoint at or below this => no heating, boiler off (22 as thermo-nova and 5.1.0: Sergeant D entry 560, TASK-3167)
static const float SAT_COLD_HYSTERESIS_C     = 0.5f;    // Radiators: once cut off, heat again only above cold + 0.5 (TASK-1547, Sergeant D entry 199)
static const float SAT_COLD_HYSTERESIS_FLOOR_C = 0.0f;  // Underfloor: no hysteresis, heating resumes above the cold setpoint 22.0 as 5.1.0 (Sergeant D entry 592, TASK-3253, ADR-322)
static const float SAT_MAX_SETPOINT_DEFAULT  = 75.0f;   // Default max boiler setpoint °C
static const float SAT_FLOW_OFFSET_CONTINUOUS = 5.0f;   // Flow temp offset for continuous mode smoothing
static const float SAT_PWM_MIN_ON_SEC        = 180.0f;  // Min flame-on time in PWM mode (matches Python HEATER_STARTUP_TIMEFRAME = 180s)

// --- Safety Constants ---
static const float    SAT_HARD_MAX_FLOOR     = 50.0f;   // Absolute ceiling for underfloor heating
static const float    SAT_HARD_MAX_RAD       = 80.0f;   // Absolute ceiling for radiator heating
static const float    SAT_GLOBAL_MAX_SETPOINT = 65.0f;  // Python MAXIMUM_SETPOINT: global safety ceiling for all heating systems
static const uint32_t SAT_STALE_TEMP_BLE_MS  = 300000UL; // 5 min: BLE indoor temp considered stale
static const uint32_t SAT_STALE_TEMP_MS      = 300000UL; // 5 min: thermostat-sourced Tr older than this is stale for SAT (TASK-1157)
static const uint8_t  SAT_MAX_PIC_FAILS      = 5;        // Consecutive PIC comm failures before disable

// --- Thermal Drop Learning Constants (Task #21) ---
static const uint32_t SAT_THERMAL_SAMPLE_MS   = 300000UL; // 5 min between learning samples
static const uint32_t SAT_THERMAL_SAVE_MS     = 3600000UL; // 1 hour between settings saves
static const uint32_t SAT_THERMAL_VALID_MS    = 86400000UL; // 24h of data for model validity
static const float    SAT_THERMAL_MIN_DELTA   = 2.0f;    // Min indoor-outdoor delta for learning
static const float    SAT_THERMAL_MIN_DROP    = 0.05f;   // Min room temp drop per sample (C)
static const float    SAT_THERMAL_EMA_ALPHA   = 0.1f;    // EMA smoothing for coefficient
static const float    SAT_THERMAL_COEFF_MIN   = 0.005f;  // Minimum plausible coefficient
static const float    SAT_THERMAL_COEFF_MAX   = 0.3f;    // Maximum plausible coefficient
static const float    SAT_THERMAL_EST_MIN     = 5.0f;    // Minimum estimated room temp
static const float    SAT_THERMAL_EST_MAX     = 35.0f;   // Maximum estimated room temp

// --- Multi-area Constants (Task #25) ---
static const uint8_t  SAT_MAX_AREAS           = 4;         // Maximum number of temperature areas
static const uint32_t SAT_AREA_STALE_MS       = 300000UL;  // 5 min: area temp considered stale

// --- Simulation Constants (Task #37) ---
static const float    SAT_SIM_FLOW_HEAT_RATE = 2.0f;    // Flow temp rise rate C/s when heating
static const float    SAT_SIM_FLOW_COOL_RATE = 1.0f;    // Flow temp fall rate C/s when off
static const uint32_t SAT_SIM_WARMUP_MS      = 300000UL; // 5 min warmup period

// --- Synthetic boiler-model constants (TASK-795, plan §5.2-5.5) ---
static const float    SAT_SIM_FLAME_HYST_LO     = 0.5f;    // °C below setpoint to (re)ignite
static const uint32_t SAT_SIM_MIN_OFF_MS        = 60000UL; // anti-cycle floor between flame cycles
static const float    SAT_SIM_MOD_KP            = 20.0f;   // synthetic modulation %% per °C of error
// TASK-1532: the water of boiler and pipes holds heat, the emitters hand it to the room, and the house
// loses it to outside. With these values the boiler burns continuously at the SAT curve setpoint for
// outdoor 2-17 C (load 1.8-5.4 kW, above the 1.2 kW minimum of 5 % x 24 kW) and cycles only when the
// load drops below its minimum output, as a real boiler does.
static const float    SAT_SIM_WATER_KJ_PER_K    = 400.0f;  // heat capacity of the water (~100 l incl. boiler)
static const float    SAT_SIM_EMITTER_RAD_KW_K  = 0.33f;   // radiators: kW per K of flow above room (6.6 kW at 20 K)
static const float    SAT_SIM_EMITTER_UFH_KW_K  = 0.70f;   // underfloor: larger surface, lower flow (3.5 kW at 5 K)
static const float    SAT_SIM_EMITTER_REF_KW    = 15.0f;   // emitter output at which the room warms by fSimHeatRate °C/min
static const float    SAT_SIM_COOL_REF_K        = 10.0f;   // indoor-outdoor difference at which the room cools by fSimCoolRate °C/min
static const float    SAT_SIM_DHW_LOAD_KW       = 15.0f;   // heat taken by the hot-water coil during a draw
// TASK-1535: a normal combi boiler (Robert 2026-10-31): minimum output and its own switch-off hysteresis,
// independent of SAT's overshoot margin, so the flow overshoots after switch-off as on a real boiler.
static const uint8_t  SAT_SIM_MIN_MOD_PCT       = 20;      // % of fBoilerCapacity (estimate, typical combi)
static const float    SAT_SIM_BOILER_HYST_K     = 5.0f;    // the boiler stops at flow >= setpoint + 5 K (estimate)

// --- Synthetic diurnal outdoor-temperature model (TASK-796 / plan §12 F1) ---
// Triangle wave (no transcendental — cheap, and the params read directly):
// coldest at SAT_SIM_OUTDOOR_MIN_HOUR, warmest 12 h later, swinging
// MEAN ± AMPLITUDE. When the weather feed is valid it wins over the synthetic
// curve (mirrors the real satGetOutsideTemp() precedence).
static const float   SAT_SIM_OUTDOOR_MEAN      = 8.0f;   // °C, daily mean
static const float   SAT_SIM_OUTDOOR_AMPLITUDE = 6.0f;   // °C, peak deviation (2..14 °C swing)
static const uint8_t SAT_SIM_OUTDOOR_MIN_HOUR  = 5;      // hour-of-day of the coldest point (~05:00)

// --- Synthetic DHW-draw schedule (TASK-800 / plan §12 F5) ---
static const uint32_t SAT_SIM_DHW_PERIOD_MS = 1800000UL; // 30 min between light scheduled draws
static const uint32_t SAT_SIM_DHW_DRAW_MS   = 120000UL;  // 2 min draw length (default; F2 event can override)

// --- Manufacturer Table (PROGMEM) ---
struct SATMfrEntry {
  uint8_t  memberID;   // OT MemberID code (MsgID 3 valueLB)
  uint8_t  quirks;     // Bitmask of SAT_QUIRK_* flags
  char     name[12];   // Short display name
};
static const SATMfrEntry satManufacturerTable[] PROGMEM = {
  // Index must match SATManufacturer enum (skip AUTO=0)
  /*  1 ATAG       */ {   4, 0,                                              "Atag"       },
  /*  2 BAXI       */ {   4, 0,                                              "Baxi"       },
  /*  3 BROTGE     */ {   4, 0,                                              "Brotge"     },
  /*  4 DEDIETRICH */ {   4, 0,                                              "DeDietrich" },
  /*  5 FERROLI    */ {   9, 0,                                              "Ferroli"    },
  /*  6 GEMINOX    */ {   4, SAT_QUIRK_MIN_MOD_10 | SAT_QUIRK_NO_REL_MOD,   "Geminox"    },
  /*  7 IDEAL      */ {   6, SAT_QUIRK_NO_REL_MOD | SAT_QUIRK_MI_500_BOOT,  "Ideal"      },
  /*  8 IMMERGAS   */ {  27, SAT_QUIRK_IMMERGAS_TP,                          "Immergas"   },
  /*  9 INTERGAS   */ { 173, SAT_QUIRK_NO_REL_MOD | SAT_QUIRK_MI_500_BOOT,  "Intergas"   },
  /* 10 ITHO       */ {  29, 0,                                              "Itho"       },
  /* 11 NEFIT      */ { 131, SAT_QUIRK_NO_REL_MOD | SAT_QUIRK_MI_500_BOOT,  "Nefit"      },
  /* 12 RADIANT    */ {  41, 0,                                              "Radiant"    },
  /* 13 REMEHA     */ {  11, 0,                                              "Remeha"     },
  /* 14 SIME       */ {  27, 0,                                              "Sime"       },
  /* 15 VAILLANT   */ {  24, 0,                                              "Vaillant"   },
  /* 16 VIESSMANN  */ {  33, 0,                                              "Viessmann"  },
  /* 17 WORCESTER  */ {  95, 0,                                              "Worcester"  },
  /* 18 OTHER      */ {   0, 0,                                              "Other"      },
};
static const uint8_t SAT_MFR_TABLE_SIZE = sizeof(satManufacturerTable) / sizeof(satManufacturerTable[0]);

// Returns the effective manufacturer (resolves AUTO to detected)
static uint8_t satGetEffectiveManufacturer()
{
  if (settings.sat.iManufacturer == SAT_MFR_AUTO)
    return state.sat.iDetectedManufacturer;
  return settings.sat.iManufacturer;
}

// Returns the manufacturer name from PROGMEM table
static void satGetManufacturerName(char* buf, size_t bufLen)
{
  uint8_t mfr = satGetEffectiveManufacturer();
  if (mfr >= SAT_MFR_ATAG && mfr <= SAT_MFR_OTHER) {
    strncpy_P(buf, satManufacturerTable[mfr - 1].name, bufLen - 1);
    buf[bufLen - 1] = '\0';
  } else {
    strlcpy(buf, "Unknown", bufLen);
  }
}

// Returns the quirk flags for the effective manufacturer
static uint8_t satGetManufacturerQuirks()
{
  uint8_t mfr = satGetEffectiveManufacturer();
  if (mfr >= SAT_MFR_ATAG && mfr <= SAT_MFR_OTHER)
    return pgm_read_byte(&satManufacturerTable[mfr - 1].quirks);
  return 0;
}

// Immergas quirk active: TP=11:12=<min(MM, 80)> goes before every MM= (satSendMM, Sergeant D entry 233, TASK-1537).
// Only when the user chose "Immergas" explicitly: OT MemberID 27 is Immergas and Sime, so an Auto detection must not write a
// boiler parameter on a Sime (Robert 2026-11-02, entry 235). thermo-nova asks the user to confirm the manufacturer
// (config_flow.py:508-531); Auto here has no such step.
static bool satImmergasTpActive()
{
  return settings.sat.iManufacturer == SAT_MFR_IMMERGAS;
}

// Auto-detect manufacturer from OT MsgID 3 slave MemberID
// Note: some MemberIDs are shared (e.g. 4 = Atag/Baxi/Brotge/DeDietrich/Geminox)
// Returns first match; user should confirm via dropdown for ambiguous IDs
void satDetectManufacturer(uint8_t slaveMemberID)
{
  state.sat.iSlaveMemberID = slaveMemberID;
  for (uint8_t i = 0; i < SAT_MFR_TABLE_SIZE; i++) {
    if (pgm_read_byte(&satManufacturerTable[i].memberID) == slaveMemberID) {
      state.sat.iDetectedManufacturer = i + 1; // +1 because enum starts at ATAG=1
      char name[12];
      strncpy_P(name, satManufacturerTable[i].name, sizeof(name) - 1);
      name[sizeof(name) - 1] = '\0';
      SATDebugTf(PSTR("SAT: Detected manufacturer: %s (MemberID %d)\r\n"), name, slaveMemberID);
      return;
    }
  }
  state.sat.iDetectedManufacturer = SAT_MFR_OTHER;
  SATDebugTf(PSTR("SAT: Unknown manufacturer (MemberID %d)\r\n"), slaveMemberID);
}

// --- Heating System Helper Functions ---
// Returns the effective heating system (resolves AUTO to detected or fallback)
static uint8_t satGetEffectiveHeatingSystem()
{
  // System = distribution (radiators/underfloor). OT cannot detect this, so AUTO (and any
  // legacy persisted HEAT_PUMP, migrated away on load) defaults to radiators.
  if (settings.sat.iHeatingSystem == SAT_HSYS_AUTO)
    return SAT_HSYS_RADIATORS;
  return settings.sat.iHeatingSystem;
}

// Returns the effective heating source for CONTROL. The manual satsource setting is
// authoritative; AUTO resolves to a safe gas-boiler default. (TASK-943, supersedes the
// TASK-891.8 auto-detect-drives-control behaviour.) OpenTherm has no reliable source-class
// signal — the cooling-capable bit is a lossy proxy (heating-only heat pumps don't set it,
// hybrid is invisible on one bus) — so source selection is configuration, not detection.
// state.sat.iDetectedHeatingSource is kept as a non-control telemetry hint only.
static uint8_t satGetEffectiveHeatingSource()
{
  if (settings.sat.iHeatingSource == SAT_SRC_AUTO)
    return SAT_SRC_GAS_BOILER;
  return settings.sat.iHeatingSource;
}

// ADR-350 (TASK-3502; entries 667, 684): the sources whose cold cutoff waits for the minimum burn. A gas boiler and AUTO (mapped to
// a gas boiler above) act at once, as before.
static bool satColdCutSourceWaits()
{
  const uint8_t coldSrc = satGetEffectiveHeatingSource();
  return coldSrc == SAT_SRC_HEAT_PUMP || coldSrc == SAT_SRC_HYBRID;
}

// --- User Max flow setpoint (MaxTSet), TASK-1373, Sergeant D entries 48, 51, 54, 67, 100, 110, 148 ---
// The user picks one value on a slider; SAT caps every CS it sends at it (the PWM ignition hold included)
// and sends it to the boiler as SH= (MsgID 57). While the user has not chosen a value (stored 0) SAT uses
// a default ceiling and sends no SH=, so the installer's MaxTSet stays (entry 148).
static const float SAT_MAXTSET_DEFAULT_RAD   = 62.0f;   // not chosen, radiators (entry 67)
static const float SAT_MAXTSET_DEFAULT_FLOOR = 50.0f;   // not chosen, underfloor (entry 110)
static const float SAT_MAXTSET_HEAT_PUMP_CAP = 40.0f;   // heat pump source, not chosen (entry 155)

// Slider bounds from the boiler's MsgID 49 (high byte upper, low byte lower bound). Valid when the
// message was reported (raw != 0), upper > lower and upper <= 100; otherwise 20..80 (entry 100).
static void satMaxTSetBounds(uint16_t raw, float* lo, float* hi)
{
  const float ub = (float)((raw >> 8) & 0xFF), lb = (float)(raw & 0xFF);
  if (raw != 0 && ub > lb && ub <= 100.0f) { *lo = lb; *hi = ub; }
  else                                     { *lo = (float)SAT_MAXTSET_MIN; *hi = (float)SAT_MAXTSET_MAX; }
}

// The global SAT max setpoint (settings.sat.fMaxSetpoint, 65 when unset or out of range). It caps the CS
// SAT sends and, for boilers, the SH= value too, so the two never disagree.
static float satGlobalMaxSetpoint()
{
  float g = settings.sat.fMaxSetpoint;
  if (g < 30.0f || g > SAT_HARD_MAX_RAD) g = SAT_GLOBAL_MAX_SETPOINT;   // sanity
  return g;
}

// The value sent to the boiler as SH= and used as the CS cap of a boiler: the user value (or the default
// while not chosen), cut into the boiler bounds, then the hard ceiling of the heating system (underfloor 50,
// radiators 80). The global SAT max setpoint (65) caps only the default: a value the user chose is the only
// cap (Sergeant D entry 152). `chosen` tells whether the user picked a value. The heat-pump default 40 is
// not part of this value: it applies only while no value is chosen, and then no SH= is sent (entries 148, 155).
static float satMaxTSetBoilerValue(float user, bool underfloor, uint16_t rawBounds, float globalMax, bool* chosen)
{
  float lo, hi;
  satMaxTSetBounds(rawBounds, &lo, &hi);
  const bool isChosen = user > 0.0f;
  if (chosen) *chosen = isChosen;
  float v = isChosen ? user : (underfloor ? SAT_MAXTSET_DEFAULT_FLOOR : SAT_MAXTSET_DEFAULT_RAD);
  if (v < lo) v = lo;
  if (v > hi) v = hi;
  const float hard = underfloor ? SAT_HARD_MAX_FLOOR : SAT_HARD_MAX_RAD;
  if (v > hard) v = hard;
  if (!isChosen && v > globalMax) v = globalMax;
  return v;
}

// The value SAT works with as MaxTSet (the CS cap): the boiler value above. A heat pump without a chosen
// value gets the 40 default cap; a chosen value replaces it, as for a boiler (entry 155).
static float satMaxTSetCeiling(float user, bool underfloor, bool heatPump, uint16_t rawBounds, float globalMax, bool* chosen)
{
  bool isChosen = false;
  float v = satMaxTSetBoilerValue(user, underfloor, rawBounds, globalMax, &isChosen);
  if (chosen) *chosen = isChosen;
  if (heatPump && !isChosen && v > SAT_MAXTSET_HEAT_PUMP_CAP) v = SAT_MAXTSET_HEAT_PUMP_CAP;
  return v;
}

static float satUserMaxTSet(bool heatPump, bool* chosen)
{
  return satMaxTSetCeiling(settings.sat.fMaxTSetUser,
                           satGetEffectiveHeatingSystem() == SAT_HSYS_UNDERFLOOR,
                           heatPump,
                           OTcurrentSystemState.MaxTSetUBMaxTSetLB, satGlobalMaxSetpoint(), chosen);
}

// Returns the max boiler setpoint SAT works with: the user MaxTSet above (heat pump cap included).
static float satGetMaxSetpoint()
{
  return satUserMaxTSet(satGetEffectiveHeatingSource() == SAT_SRC_HEAT_PUMP, nullptr);
}

// Sends the user MaxTSet to the boiler as SH= (MsgID 57): once after a restart (the PIC skips an identical
// EEPROM byte, OT-Direct loses its override at a reboot) and whenever the value changes (slider, REST, MQTT,
// bounds that arrive later). Nothing while the user has not chosen a value (entry 148), also not after the
// value goes back to 0 (the boiler keeps the last user value); no MsgID 6 check (entry 100). Never per
// tick: only the first pass and a change send. A queued SH= the PIC drops is not retried until the next
// change or restart. The value is the boiler value (no heat pump cap), the same cap a boiler's CS gets.
static int16_t _sat_lastSentSH = -1;                        // -1 = nothing sent since boot
static bool satShCurrent();                                 // TASK-1541: SAT's SH= is on the boiler (defined with the hand-back)
static void satShNoteBeforeSend(float boilerValue);
void satMaxTSetSendAgain() { _sat_lastSentSH = -1; }         // TASK-3775: OT-Direct cleared its values (mode change, GW=R)
static void satMaxTSetSendStep()
{
  if (!satIsEnabled() || !hasOTCommandInterface()) return;
  bool chosen = false;
  const float v = satMaxTSetBoilerValue(settings.sat.fMaxTSetUser,
                                        satGetEffectiveHeatingSystem() == SAT_HSYS_UNDERFLOOR,
                                        OTcurrentSystemState.MaxTSetUBMaxTSetLB, satGlobalMaxSetpoint(), &chosen);
  if (!chosen) return;
  const int16_t iv = (int16_t)lroundf(v);
  if (iv == _sat_lastSentSH && satShCurrent()) return;     // after a hand-back (TASK-1541) the value goes out again
  char cmd[12];
  snprintf_P(cmd, sizeof(cmd), PSTR("SH=%d"), (int)iv);
  satShNoteBeforeSend(OTcurrentSystemState.MaxTSet);       // TASK-1541: remember the boiler value before SAT's first SH=
  addCommandToQueue(cmd, strlen(cmd), false, 0, true);
  _sat_lastSentSH = iv;
  state.sat.iShVerdict = 0;                                // TASK-1412.13 (entry 252): a new SH= waits for the boiler's answer
  SATDebugTf(PSTR("SAT: user MaxTSet, sent %s\r\n"), cmd);
}

// TASK-3781 (Robert 2026-12-26): a room setpoint from outside (BS= or MQTT otgw32/room_setpoint) that was set while SAT was off must not go on to
// the boiler: SAT refuses those commands while it is on, so nobody could change it. BS=0 clears both, on the PIC and on OT-Direct. Sent once each
// time SAT is switched on, and once after a restart with SAT on (normally not needed then: detectPIC() resets the PIC at start).
static bool _sat_outsideRoomCleared = false;
static void satClearOutsideRoomSetpointStep()
{
  if (_sat_outsideRoomCleared || !hasOTCommandInterface()) return;
  if (addCommandToQueue("BS=0", 4, false, 0, true) != CmdQueueResult::Dropped) _sat_outsideRoomCleared = true;   // full queue: again on the next pass
}

// Effective ceiling for the CS= the boiler is sent: the boiler's own MaxTSet, the system / source cap,
// the hard safety ceiling and, while the user has not chosen a max flow setpoint, the global cap (entry 152).
// Shared by the control tick and
// the 3 s PWM suppression refresh so both clamp identically.
static float satEffectiveMaxSetpoint()
{
  float maxSetpoint = OTcurrentSystemState.MaxTSet;
  if (maxSetpoint < 30.0f) maxSetpoint = SAT_MAX_SETPOINT_DEFAULT;
  bool chosen = false;
  float sysMax = satUserMaxTSet(satGetEffectiveHeatingSource() == SAT_SRC_HEAT_PUMP, &chosen);
  float hardMax = (satGetEffectiveHeatingSystem() == SAT_HSYS_UNDERFLOOR) ? SAT_HARD_MAX_FLOOR : SAT_HARD_MAX_RAD;
  if (maxSetpoint > sysMax) maxSetpoint = sysMax;
  if (maxSetpoint > hardMax) maxSetpoint = hardMax;
  const float globalMax = satGlobalMaxSetpoint();
  if (!chosen && maxSetpoint > globalMax) maxSetpoint = globalMax;
  return maxSetpoint;
}

// Returns heating curve base offset for the current heating system
static float satGetBaseOffset()
{
  // Base offset is heating-system-only (George 2026-06-20): underfloor vs radiators.
  return (satGetEffectiveHeatingSystem() == SAT_HSYS_UNDERFLOOR) ? SAT_HC_BASE_OFFSET_FLOOR   // 20.0
                                                                 : SAT_HC_BASE_OFFSET_RAD;    // 27.2
}

// Per-heating-system cold setpoint (TASK-891.2; George: radiators 28.2; underfloor 21 until entry 560, now 22: TASK-3167). Below
// this requested setpoint the home needs no heating and the boiler is commanded off.
static float satGetColdSetpoint()
{
  return (satGetEffectiveHeatingSystem() == SAT_HSYS_UNDERFLOOR) ? SAT_COLD_SETPOINT_FLOOR
                                                                 : SAT_COLD_SETPOINT_RAD;
}

// Per-heating-system hysteresis of the cold cutoff: radiators 0.5 C (entry 199), underfloor none (entry 592, TASK-3253).
// Every read of the hysteresis (threshold, latch, narration) goes through this function.
static float satGetColdHysteresis()
{
  return (satGetEffectiveHeatingSystem() == SAT_HSYS_UNDERFLOOR) ? SAT_COLD_HYSTERESIS_FLOOR_C
                                                                 : SAT_COLD_HYSTERESIS_C;
}

// Cold cutoff state, latched once per control tick by satColdCutoffLatched (TASK-1547, entry 199).
static bool _sat_coldCut = false;
// ADR-350 (TASK-3502; entries 667, 669, 682 to 688): the cold cutoff of a heat pump or a hybrid waits for the minimum burn. The latch
// above is not changed; these two flags decide whether its effects are taken. _sat_coldCutApplied: no wait may arm (the cutoff has
// taken effect, or none is owed: boot, SAT start, every resume, a hot-water draw); cleared only by a tick that reaches the latch with
// the latch clear. _sat_coldCutHeld: a wait is running, CS, PWM, the suppression and the CH bit are left alone.
static bool _sat_coldCutApplied = true;
static bool _sat_coldCutHeld = false;
// Tolerance band on the heating demand (TASK-1887, ADR-250; entries 326, 328, 361, 376, 378, 384). _sat_tolErr is the band input
// (target - room of the deciding rooms, NAN without one), set in the zone block of the tick; _sat_tolDemand the latched demand;
// _sat_tolBandOff the CH-off in force after the minimum burn (satMinBurnMs()). Demand starts on (entry 83: the first tick after boot or SAT
// enable sends a real setpoint).
static float _sat_tolErr = NAN;
static bool  _sat_tolDemand = true;
static bool  _sat_tolBandOff = false;
static uint32_t _sat_tolOffSinceMs = 0;   // entry 402: when CH last went off for the band (tick clock); read while _sat_tolBandOff holds
static bool  _sat_tolMinNarrated = false; // the entry-402 minimum line is written once per pause

// The cold cutoff in force: the latch. It acts at once, as thermo-nova (heating_control.py:229-234); the 180 s wait for the
// minimum burn of a lit PWM ON phase (entry 275) is gone (TASK-3151.4, ADR-305). The tolerance band keeps its own wait.
// Since ADR-350 (TASK-3502) its effects wait for the minimum burn of a heat pump or a hybrid: satColdCutHoldStep(). This function
// stays the bare latch; the tick combines it with the hold.
static bool satColdCutActive()
{
  return _sat_coldCut;
}

// Threshold every "requested setpoint at or below the cold setpoint" test compares against: the cold
// setpoint while heating and cold + satGetColdHysteresis() while cut off. After the tick's
// latch update, "requested <= satColdThreshold()" equals satColdCutActive(), so the CS override, the CH bit,
// the PWM gates, the overshoot switch, the PWM exits and the 3 s refresh all see the same state between ticks.
static float satColdThreshold()
{
  return satGetColdSetpoint() + (_sat_coldCut ? satGetColdHysteresis() : 0.0f);
}

// Returns max PWM cycles per hour for the current heating system
static uint8_t satGetMaxCyclesPerHour()
{
  // A heat pump has no hourly start limit (Sergeant D entry 81, satCycleIsHourLimitReached()); its PWM
  // period comes from iHpCycleSeconds (satGetPwmPeriodSec), a hybrid's too (entry 188). Gas boilers and
  // hybrids: hourly start limit 3 or 4, default 3, for radiators and underfloor alike (Sergeant D entries
  // 30 and 52, TASK-1375).
  return (settings.sat.iCyclesPerHour >= 4) ? 4 : 3;
}

// Returns the PWM minimum ON time in seconds: 180 s for a gas boiler and a hybrid (thermo-nova pwm.py:53),
// 600 s for a heat pump (TASK-1542; Robert and Sergeant D entry 197: a compressor must run at least 10 minutes).
// It is the mapper's minOnMs and the minimum burn hold after the first flame of an ON phase.
static uint32_t satGetMinOnTimeSec()
{
  return (satGetEffectiveHeatingSource() == SAT_SRC_HEAT_PUMP) ? 600UL : 180UL;
}

// Returns the PWM minimum OFF time in seconds: 600 s for a heat pump (TASK-1542, Sergeant D entry 198), 0 otherwise.
// Ranges 2-4 of the mapper already give an OFF time of at least the minimum ON time; it matters for range 5, which
// would start a new ON phase right after a stop.
static uint32_t satGetMinOffTimeSec()
{
  return (satGetEffectiveHeatingSource() == SAT_SRC_HEAT_PUMP) ? 600UL : 0UL;
}

// Returns the PWM cycle length (period) in seconds, thermo-nova's _on_time_upper_threshold
// (pwm.py:54). Heat pump and hybrid: iHpCycleSeconds, 1800 s (2 per hour, default) or 2400 s
// (1.5 per hour), Sergeant D entries 40, 50 and 188 (TASK-1531). A heat pump may also have 10800 s, the
// experimental on/off heat-pump cycle of 3 hours (entry 195, TASK-1542) or 3600 s (1 per hour, entry 228,
// TASK-1557); a hybrid never gets either (entry 188 names only 1800 or 2400 s), it falls back to 1800 s.
// Otherwise 3600 / cycles per hour.
static uint32_t satGetPwmPeriodSec()
{
  const uint8_t src = satGetEffectiveHeatingSource();
  if (src == SAT_SRC_HEAT_PUMP && settings.sat.iHpCycleSeconds == 10800) return 10800UL;
  if (src == SAT_SRC_HEAT_PUMP && settings.sat.iHpCycleSeconds == 3600) return 3600UL;
  if (src == SAT_SRC_HEAT_PUMP || src == SAT_SRC_HYBRID) {
    return (settings.sat.iHpCycleSeconds == 2400) ? 2400UL : 1800UL;
  }
  return 3600UL / satGetMaxCyclesPerHour();
}

// MM= value for the current mode (TASK-1268). Pure function of its arguments.
//  - PWM: 0 in both phases (thermo-nova RelativeModulationState.OFF); otherwise the configured maximum.
//  - Heat pump and hybrid never get 0 (a heat pump may stop on MM=0): they get the configured maximum,
//    in and outside PWM, or 100 when that is 0 (Sergeant D entries 21 and 113, TASK-1426).
//  - Geminox (SAT_QUIRK_MIN_MOD_10): floor of 10, MM=0 included. Immergas: no cap on MM (the 80 cap is on its TP=11:12,
//    satSendMM, Sergeant D entry 233).
static uint8_t satComputeMM(bool pwmMode, bool heatPump, bool heatPumpOrHybrid, uint8_t maxRelMod, uint8_t quirks)
{
  uint8_t mm;
  (void)heatPump;   // TASK-1426 (entry 113): no separate heat-pump case outside PWM any more
  if (pwmMode)               mm = heatPumpOrHybrid ? maxRelMod : 0;
  else                       mm = maxRelMod;
  if (heatPumpOrHybrid && mm == 0) mm = 100;
  if ((quirks & SAT_QUIRK_MIN_MOD_10) && mm < 10) mm = 10;
  return mm;
}

// Returns the name string for the current heating system.
// Kept available for future diagnostic endpoint exposing heating-system type.
__attribute__((unused))
static const char* satGetHeatingSystemName()
{
  switch (satGetEffectiveHeatingSystem()) {
    case SAT_HSYS_UNDERFLOOR: return "underfloor";
    case SAT_HSYS_RADIATORS:  return "radiators";
    default:                  return "auto";
  }
}

// Returns the name string for the current heating source. (TASK-891.8)
__attribute__((unused))
static const char* satGetHeatingSourceName()
{
  switch (satGetEffectiveHeatingSource()) {
    case SAT_SRC_HEAT_PUMP:  return "heat_pump";
    case SAT_SRC_HYBRID:     return "hybrid";
    case SAT_SRC_GAS_BOILER: return "gas_boiler";
    default:                 return "auto";
  }
}

static bool    _sat_fireplaceActive    = false;   // Fireplace mode narrated as on (TASK-1374)
static bool    _sat_roomLostActive     = false;   // room temperature lost: heating on the curve only (TASK-1364)
static bool    _sat_narrCold           = false;   // TASK-1521: last narrated cold-cutoff state (edge narration)
static bool    _sat_narrAtMax          = false;   // TASK-1521: last narrated max-clamp state (edge narration)
static bool    _sat_followNarrPending  = false;   // TASK-1521: follow-thermostat adoption to narrate on the loop task
static bool    _sat_bootBoilerLogged   = false;   // TASK-1521: SATBOOT phase=boiler logged this boot
static bool    _sat_bootOutsideLogged  = false;   // TASK-1521: SATBOOT phase=outside logged this boot
static uint8_t _sat_picFailCount      = 0;
static bool    _sat_prevDhwActive     = false;  // Track the DHW draw edges for the PWM ON clock (entries 95, 105, 106)
static bool    _sat_prevOTOnline      = false;  // Track OT-bus online edge for cache reset (TASK-565)
static int     _sat_lastSentSW        = 0;      // DHW setpoint last sent with SW= (TASK-1376)
static bool    _sat_swSentValid       = false;  // false: SW= still has to go out (restart, SAT switched on, DHW control switched on)

// --- SAT command cadence (TASK-1370, ADR-203; CS part changed by TASK-1924, entries 334, 335) ---
// Every control tick hands CS=, MM= and CH= to satSendCS/MM/CH(). CS= goes out when its value changes and is repeated
// every 30 s while unchanged (satCmdResend, SAT_CS_REPEAT_MS below); MM=/CH= go out on change plus a 60 s repair
// (entries 237, 239). thermo-nova sends all three on every 5 s update (climate.py:707-708, heating_control.py:236-238);
// entry 334 deviates from that on purpose. TC= is not in this list: it is event-driven (TASK-1272, see satEnqueueIfChangedTC).
// SAT_CMD_REFRESH_MS is the staleness window of the one change-checked sender left, satEnqueueIfChangedCS(), which the
// 3 s PWM suppression refresh uses (entry 23).
static const uint32_t SAT_CMD_REFRESH_MS = 300000UL; // 5 min
// TASK-1570, Sergeant D entry 237: MM= (with the Immergas TP=11:12) and CH= go out only when the value changes, for
// every boiler. The PIC keeps both until a new command (gateway.asm:4752-4764; only SC, CS and C2 expire, :493-496),
// OT-Direct expires only CS/C2/SC (OTDirect.ino:450-463). satResetCmdCache() clears these flags, so after a hand-back,
// an OpenTherm link that comes back, a PIC restart (satNotifyPicRestart) or a reboot the next send goes out again.
// Sergeant D entry 239 (with the maintainer): an unchanged MM=/TP=/CH= is resent once a minute, as a repair for a
// dropped enqueue or an external MM=/CH=.
static const uint32_t SAT_MMCH_REPAIR_MS = 60000UL;
// TASK-1602, entry 239: the send stamp is taken a few ms after the 30 s tick, so the 60 s tick sees 59 99x ms and the repair
// slipped to the 90 s tick. The repair is due from SAT_MMCH_REPAIR_MS - SAT_MMCH_REPAIR_SLACK_MS (slack well below the tick).
static const uint32_t SAT_MMCH_REPAIR_SLACK_MS = 1000UL;
static bool _sat_mmSentValid = false;
static bool _sat_chSentValid = false;
// TASK-1924, entries 334 (Robert, 30 s) and 335 (Sergeant D, "a fresh CS value every minute" at most): CS= goes out when
// its value (0.1) changes, and an unchanged CS= is repeated every SAT_CS_REPEAT_MS, well inside the PIC expiry window
// (~63 s, gateway.asm CommandExpiry; TASK-1834). The repeat runs on raw millis() in the loop (satCmdResend), not on the
// control tick, so it cannot slip to the next tick (the TASK-1602 lesson); a tick send counts as due from
// SAT_CS_REPEAT_MS - SAT_CS_REPEAT_SLACK_MS. A CS= that the queue dropped is tried again every SAT_CS_RETRY_MS (TASK-1574).
static const uint32_t SAT_CS_REPEAT_MS       = 30000UL;
static const uint32_t SAT_CS_REPEAT_SLACK_MS = 1000UL;
static const uint32_t SAT_CS_RETRY_MS        = 5000UL;
static bool     _sat_csRetryPending = false;   // the queue dropped the last tick CS=; _sat_csPendingCS is its value
static float    _sat_csPendingCS    = 0.0f;
static uint32_t _sat_csRetryMs      = 0;

// TASK-1738: one rounding for a CS=/TC= value. The wire text (%.1f) and the last-sent cache both come from this
// quantised value, so they cannot disagree. Before, the text used %.1f of the raw float and the cache used
// lroundf(x * 10.0f): for 45.5499992f (flow 46.55 - offset 1.0) the text said 45.5 and the cache 45.6, and the 5 s
// repeat then sent 45.6. %.1f of a value that is already a multiple of 0.1 always prints that tenth.
static inline float satQuantizeTenths(float v) {
  return (float)(int16_t)lroundf(v * 10.0f) / 10.0f;
}

// TASK-1536: a repeated CS (30 s repeat, PIC keepalive) is capped by the same ceiling as the control tick,
// satEffectiveMaxSetpoint() (boiler MaxTSet, user or default cap of entries 148/152, hard ceiling), so a limit
// lowered after the last tick holds from the next repeat on. The cache takes the capped value, and the caller
// sends that cached (quantised) value (TASK-1738).
static float satCapRepeatCS(float cs) {
  const float maxSp = satEffectiveMaxSetpoint();
  if (cs > maxSp) {
    state.sat.fLastSentCS = satQuantizeTenths(maxSp);
    return state.sat.fLastSentCS;
  }
  return cs;
}

// Reset the SAT last-sent OT command cache so the next call to
// satEnqueueIfChangedCS() always enqueues and satCmdResend() stays quiet until the next control tick sends. Used on offline->online edges,
// safety/disable paths, and at boot.
// bLastSentValid is shared by CS/MM/CH and the first helper to send sets it, so it
// cannot force the later ones. The per-command timestamps are therefore set one refresh
// window in the past: every command is stale (uint32_t arithmetic, also right when
// millis() < SAT_CMD_REFRESH_MS shortly after boot or across the 49-day wrap) and the
// next satEnqueueIfChangedCS() call resends even an unchanged value (TASK-1324).
static inline void satResetCmdCache() {
  const uint32_t stale = millis() - SAT_CMD_REFRESH_MS;
  state.sat.bLastSentValid = false;
  state.sat.iLastSentCSMs  = stale;
  state.sat.iLastSentMMMs  = stale;
  state.sat.iLastSentCHMs  = stale;
  state.sat.bTCAccountedValid = false;   // TC= is event-driven (TASK-1272): force the resend explicitly
  _sat_mmSentValid = false;              // TASK-1570: MM= and CH= are on-change; force the next one
  _sat_chSentValid = false;
  _sat_csRetryPending = false;           // TASK-1924: the stale stamp makes the next CS= go out anyway
}


// Every CS= that SAT itself sends goes through here, including the CS=0 releases in
// satDisable() and the boot-safety path. External CS= is refused while SAT owns the
// control setpoint, and SAT uses the same generic command queue as everyone else, so
// an unmarked SAT CS= is refused as if it were external. handleOTDirectCommand() runs
// synchronously from addCommandToQueue(), so the flag is set for exactly this call.
// TASK-1574 (commit-on-success): returns false when the PIC queue dropped the command, so the callers record it in the
// last-sent cache only when it was accepted and a dropped one is sent again.
static bool satEnqueueOwnCS(const char* cmd) {
  // TASK-1575: SAT's own CS= is marked by the satOwn argument of addCommandToQueue(); before, a global flag set around
  // this call let a CS= from another task (REST on async_tcp) that arrived at the same moment pass as SAT's.
  const CmdQueueResult r = addCommandToQueue(cmd, strlen(cmd), false, 0, true);
  return r != CmdQueueResult::Dropped;
}

// TASK-3780 (ADR-381, register entry 700): while the frost guard is on and SAT asks for no heat, SAT sends CS=30 and CH=1 instead of its own
// values. SAT stays the only sender: the values are raised in satSendCS(), satSendCH() and satEnqueueIfChangedCS(), so the repeats and the PIC
// keepalive carry them too. fFinalSetpoint, PWM and the PID keep SAT's own values.
static const float SAT_FROST_CS_C = 30.0f;
static bool satFrostLifts()
{
  return state.sat.bFrostGuardActive && state.sat.bNoHeatAsked && state.sat.bActive;
}
static float satFrostLiftCS(float own)
{
  if (!satFrostLifts() || own >= SAT_FROST_CS_C) return own;
  const float maxSp = satEffectiveMaxSetpoint();
  return (maxSp < SAT_FROST_CS_C) ? maxSp : SAT_FROST_CS_C;
}
// What SAT asks the boiler for now, to compare with MsgID 1 on the bus. TASK-3945 (entry 708, option A): on a marked gateway the PWM pause sends the
// calculated setpoint while fFinalSetpoint keeps the 10 of a pause, so there the last CS= that went out is compared. fFinalSetpoint > 0 means that SAT
// has not given the boiler back: satDisable() sets it to 0. Only for comparing, not for sending: while the frost guard is on, the last CS= is its 30.
static float satAskedCS()
{
  if (state.sat.bCsNotDeliveredSeen && state.sat.bLastSentValid && state.sat.fFinalSetpoint > 0.0f) return state.sat.fLastSentCS;
  return satFrostLiftCS(state.sat.fFinalSetpoint);
}
// The CH= of SAT itself: a CH=1 that only the frost guard asked for is not one.
static bool satOwnChOn() { return state.sat.iLastSentCH != 0 && !satFrostLifts(); }

// Enqueue CS=<setpoint> only if value changed (rounded to 0.1) or refresh
// window elapsed. Returns true when an enqueue happened.
static bool satEnqueueIfChangedCS(float setpoint) {
  setpoint = satFrostLiftCS(setpoint);
  uint32_t now = millis();
  int16_t newQ = (int16_t)lroundf(setpoint * 10.0f);
  int16_t oldQ = (int16_t)lroundf(state.sat.fLastSentCS * 10.0f);
  bool stale = (now - state.sat.iLastSentCSMs) >= SAT_CMD_REFRESH_MS;
  if (state.sat.bLastSentValid && newQ == oldQ && !stale) return false;
  const float sent = (float)newQ / 10.0f;   // TASK-1738: the text and the cache use this one value
  char buf[16];
  snprintf_P(buf, sizeof(buf), PSTR("CS=%.1f"), sent);
  if (!satEnqueueOwnCS(buf)) return false;   // TASK-1574 (commit-on-success): a dropped CS= stays out of the cache
  state.sat.fLastSentCS     = sent;
  state.sat.iLastSentCSMs   = now;
  state.sat.bLastSentValid  = true;
  _sat_csRetryPending       = false;         // TASK-1924: a newer CS= went out, an older dropped one is not retried
  return true;
}

// Control tick senders: satSendMM()/satSendCH() send on change plus a 60 s repair (entries 237, 239); satSendCS() sends on
// change plus the 30 s repeat (TASK-1924, entries 334, 335). Each one updates the last-sent cache that
// satEnqueueIfChangedCS(), satPicCSKeepalive() and satCmdResend() read.
// TASK-1924: force sends an unchanged value anyway; only the start-up flood uses it (one CS= every 2 s, entries 45, 142, 149, 151).
static bool _sat_cmdResendArmed = false;   // set by a tick send; the DHW and boiler-fault tick paths clear it
static void satSendCS(float setpoint, bool force = false) {
  _sat_cmdResendArmed = true;
  const float sent = satQuantizeTenths(satFrostLiftCS(setpoint));   // TASK-1738: the text and the cache use this one value
  const uint32_t now = millis();
  // TASK-1924: an unchanged CS= is not sent again until it is SAT_CS_REPEAT_MS old (a cache reset stamps it stale).
  if (!force && state.sat.bLastSentValid && lroundf(sent * 10.0f) == lroundf(state.sat.fLastSentCS * 10.0f) &&
      (uint32_t)(now - state.sat.iLastSentCSMs) < SAT_CS_REPEAT_MS - SAT_CS_REPEAT_SLACK_MS) {
    _sat_csRetryPending = false;
    return;
  }
  char buf[16];
  snprintf_P(buf, sizeof(buf), PSTR("CS=%.1f"), sent);
  if (!satEnqueueOwnCS(buf)) {   // TASK-1574 (commit-on-success): not cached; satCmdResend() retries this value in 5 s
    _sat_csRetryPending = true;
    _sat_csPendingCS    = sent;
    _sat_csRetryMs      = now;
    return;
  }
  state.sat.fLastSentCS     = sent;
  state.sat.iLastSentCSMs   = now;
  state.sat.bLastSentValid  = true;
  _sat_csRetryPending       = false;
}

// TASK-1236: the PIC drops a CS= of 8 C or more when no new CS= arrived within its
// expiry period (gateway.asm CommandExpiry, ~63 to ~126 s after the last CS=). On PIC boards the last CS is re-sent
// every SAT_PIC_CS_KEEPALIVE_MS, also while satCmdResend() pauses (hot water, boiler fault, a DHW or fault tick):
// entry 232. It shares iLastSentCSMs with the 30 s repeat of satCmdResend() (TASK-1924), so together they send at most
// one repeat per 30 s. OT-Direct does not need this: it skips its own CS expiry while SAT owns MsgID 1 (OTDirect.ino).
// TASK-1924: while a dropped CS= waits for its retry, the keepalive carries that value, not the older cached one.
// TASK-1924 Part 2: 31 s, like the loop repeat in satCmdResend(). On a PIC board this keepalive runs first in the loop, so at a
// 30 s control interval a 30 s keepalive fired just before the tick and sent the old CS= (09's bench, beta.242, 29 of 37 changes).
static const uint32_t SAT_PIC_CS_KEEPALIVE_MS = SAT_CS_REPEAT_MS + SAT_CS_REPEAT_SLACK_MS;

static void satPicCSKeepalive() {
  if (!isPICEnabled() || !state.sat.bLastSentValid) return;
  float cs = _sat_csRetryPending ? _sat_csPendingCS : state.sat.fLastSentCS;
  if (cs < 8.0f) return;  // the PIC never expires a CS below 8 C
  uint32_t now = millis();
  if ((now - state.sat.iLastSentCSMs) < SAT_PIC_CS_KEEPALIVE_MS) return;
  const float maxSp = satEffectiveMaxSetpoint();   // TASK-1536: the repeat is capped like the tick
  if (cs > maxSp) cs = satQuantizeTenths(maxSp);
  char buf[16];
  snprintf_P(buf, sizeof(buf), PSTR("CS=%.1f"), cs);
  if (!satEnqueueOwnCS(buf)) return;   // TASK-1574 (commit-on-success): a dropped keepalive is tried again on the next pass
  state.sat.fLastSentCS   = cs;
  state.sat.iLastSentCSMs = now;
  _sat_csRetryPending     = false;
}

// Immergas (SAT_QUIRK_IMMERGAS_TP): TP=11:12=<min(mm, 80)> goes right before every MM=, as thermo-nova does
// (coordinator/mqtt/opentherm.py:216-219); the TP writes the boiler's own max-modulation parameter, so the 80 cap is there
// and MM itself is not capped (Sergeant D entry 233, TASK-1537). The PIC queue spaces PM=/TP= by up to 1 s (TASK-1315) and
// MM= is not held, so right after another PM=/TP= the MM= can reach the PIC up to 1 s before this TP=.
// TASK-1581 (entries 242, 243, 246): at the maximum PWM duty (range 5) SAT sends MM=T, the step into continuous mode; below it
// its own MM= again. satSendMM() takes either a percentage (0-100) or this marker; the marker is kept in iLastSentMM, so the
// on-change rule, the 60 s repeat, the cache reset and commit-on-success treat MM=T as one more value.
static const uint8_t SAT_MM_T = 255;
// The percentage published as current_modulation (MQTT sat/current_modulation, REST, debug): 100 while the last MM sent is MM=T
// (maximum PWM duty, entry 269), else the value satComputeMM() gave.
static uint8_t satReportedModulation(bool sendingMmT, uint8_t computed) { return sendingMmT ? 100 : computed; }

static void satSendMM(uint8_t mm) {
  // TASK-1570: on change only (entry 237), plus a repair resend once the value is SAT_MMCH_REPAIR_MS (60 s, entry 239)
  // old, so a dropped enqueue (full queue, PIC reset in progress) or an external MM= is corrected within a minute.
  if (_sat_mmSentValid && mm == state.sat.iLastSentMM &&
      (uint32_t)(millis() - state.sat.iLastSentMMMs) < SAT_MMCH_REPAIR_MS - SAT_MMCH_REPAIR_SLACK_MS) return;
  char buf[16];
  bool accepted = true;   // TASK-1574 (commit-on-success): the flag is set only when the TP (Immergas) and the MM were both accepted
  if (satImmergasTpActive()) {
    // MM=T gives back the 100 % default, so the TP carries min(100, 80) = 80 (entry 246, Q-1581a A).
    snprintf_P(buf, sizeof(buf), PSTR("TP=11:12=%u"), (unsigned)((mm > 80) ? 80 : mm));   // 255 (SAT_MM_T) also gives 80
    if (addCommandToQueue(buf, strlen(buf), false, 0, true) == CmdQueueResult::Dropped) accepted = false;
  }
  if (mm == SAT_MM_T) snprintf_P(buf, sizeof(buf), PSTR("MM=T"));
  else                snprintf_P(buf, sizeof(buf), PSTR("MM=%u"), mm);
  if (addCommandToQueue(buf, strlen(buf), false, 0, true) == CmdQueueResult::Dropped) accepted = false;
  if (!accepted) return;   // the next tick sends the TP and the MM again
  state.sat.iLastSentMM     = mm;
  state.sat.iLastSentMMMs   = millis();
  state.sat.bLastSentValid  = true;
  _sat_mmSentValid          = true;
}

// ch is 0 or 1 (CH=0 / CH=1). Both string forms are 4 chars.
static void satSendCH(uint8_t ch) {
  if (satFrostLifts()) ch = 1;
  if (_sat_chSentValid && ch == state.sat.iLastSentCH &&             // TASK-1570: on change, repair as satSendMM
      (uint32_t)(millis() - state.sat.iLastSentCHMs) < SAT_MMCH_REPAIR_MS - SAT_MMCH_REPAIR_SLACK_MS) return;
  if (addCommandToQueue(ch ? "CH=1" : "CH=0", 4, false, 0, true) == CmdQueueResult::Dropped) return;   // TASK-1574 (commit-on-success)
  state.sat.iLastSentCH     = ch;
  state.sat.iLastSentCHMs   = millis();
  state.sat.bLastSentValid  = true;
  _sat_chSentValid          = true;
}

// TASK-1924 (entries 334, 335): between control ticks, SAT_CS_REPEAT_MS (30 s) after the last accepted CS= (a tick, the
// suppression refresh or the PIC keepalive), repeat the LAST SENT CS (not recomputed); a CS= the queue dropped is retried
// with its own value every SAT_CS_RETRY_MS. MM= and CH= are on-change since TASK-1570 (entry 237), so the resend does not
// repeat them. Gates: the callers' (SAT enabled, not tripped, OpenTherm
// link alive, restart and outside-temperature gates passed) plus bLastSentValid, which satResetCmdCache()
// clears on every hand-back, so nothing is repeated after SAT released the boiler. A tick that ends on hot
// water or on the boiler fault flag sends nothing and disarms the resend until a later tick sends again, and
// the live fault and DHW status bits (SlaveStatus & 0x05) pause it, so pre-draw values are never repeated.
// PIC boards reach their
// command queue, where a pending command with the same prefix is replaced, so resends do not pile up.
// Raw millis() window, not DECLARE_TIMER_MS/DUE(): it must restart on every CS send from any sender (tick, PWM refresh, PIC keepalive), like satPicCSKeepalive().
static void satCmdResend() {
  if (!_sat_cmdResendArmed || !state.sat.bLastSentValid || !state.sat.bActive || !hasOTCommandInterface()) return;
  if (OTcurrentSystemState.SlaveStatus & 0x05) return;
  const uint32_t now = millis();
  if (_sat_csRetryPending) {
    if ((uint32_t)(now - _sat_csRetryMs) < SAT_CS_RETRY_MS) return;
    float cs = _sat_csPendingCS;
    const float maxSp = satEffectiveMaxSetpoint();   // TASK-1536
    if (cs > maxSp) cs = maxSp;
    satSendCS(cs);   // differs from the cache, so it goes out; a new drop restarts the 5 s
    return;
  }
  // TASK-1924 Part 2 (09's bench finding on beta.242): at a 30 s control interval the tick itself repeats the CS (its send
  // counts as due from 29 s), so the loop repeat waits until 31 s and never sends the old value just before a tick brings a
  // new one; with a longer interval it is the repeat that keeps the CS fresh (largest gap 31 s, inside the ~63 s expiry).
  if ((uint32_t)(now - state.sat.iLastSentCSMs) < SAT_CS_REPEAT_MS + SAT_CS_REPEAT_SLACK_MS) return;
  satSendCS(satCapRepeatCS(state.sat.fLastSentCS));
}

// TASK-1570: a PIC banner line means the PIC (re)started and forgot MM= and CH= (gateway.asm:1281 clears the max
// modulation at start), so SAT sends them again on its next tick even if unchanged.
void satNotifyPicRestart() { satResetCmdCache(); }

// TASK-1574 (commit-on-success): the hand-back (CS=0, CH=1, MM=T) of satDisable() and of the restart hand-back. When the
// PIC queue drops one of the three, _sat_releasePending is set and satRetryRelease() sends all three again, once per loop
// pass, until the queue accepts them. volatile: satDisable() also runs on the async_tcp task, the loop task consumes it.
static volatile bool _sat_releasePending = false;

// TASK-1541, Sergeant D entry 240: when SAT is switched off, the hand-back also puts back what SAT changed on the boiler and
// the thermostat, after CS=0, CH=1, MM=T and in this order: SH= and SW= with the values read before SAT's first SH= / SW=
// (OTcurrentSystemState.MaxTSet = MsgID 57, .TdhwSet = MsgID 56; 0 means never read, then nothing is sent for that item),
// then TC=0 when SAT pushed a TC=. TP= (Immergas) and MI= stay as SAT left them (the old TP value is unknown). The flags say
// what SAT changed since the last restore; the pre-SAT values are kept for the next time SAT takes over. They live in RAM:
// a reboot with SAT enabled is not a switch-off and forgets them.
static int16_t _sat_preSH = -1;          // MsgID 57 value before SAT's first SH=; -1 = never read
static int16_t _sat_preSW = -1;          // MsgID 56 value before SAT's first SW=; -1 = never read
static bool    _sat_shChanged = false;   // SAT sent SH= since the last restore
static bool    _sat_swChanged = false;
static bool    _sat_tcPushed  = false;   // SAT pushed a TC= since the last restore
// The pending restore values also live in settings.sat.iPreSatMaxTSet / iPreSatDhwSet (settings.ini, 0 = nothing pending), so a
// reboot with SAT enabled does not lose them: they are written when SAT first changes the boiler, cleared by a successful restore,
// and loaded in initSAT(). The write is the deferred settings flush (settingsMarkDirty), never per tick.
static int16_t satPreSatPersisted(bool dhw);               // accessors of the two settings, defined after the hand-back code
static void satPreSatPersist(int16_t sh, int16_t sw);      // stores them, marks the settings dirty when they changed
static void satPreSatStore() {
  satPreSatPersist((_sat_shChanged && _sat_preSH > 0) ? _sat_preSH : 0, (_sat_swChanged && _sat_preSW > 0) ? _sat_preSW : 0);
}
static void satPreSatLoad() {
  const int16_t sh = satPreSatPersisted(false), sw = satPreSatPersisted(true);
  if (sh > 0) { _sat_preSH = sh; _sat_shChanged = true; }   // a stored value means SAT changed it and it is not restored yet
  if (sw > 0) { _sat_preSW = sw; _sat_swChanged = true; }
}
static volatile bool _sat_releaseRestore = false;   // the pending release must also restore (retry)
static bool satShCurrent() { return _sat_shChanged; }
static bool satSwCurrent() { return _sat_swChanged; }
static void satShNoteBeforeSend(float boilerValue) {   // boilerValue: OTcurrentSystemState.MaxTSet at the moment of the send
  const bool first = !_sat_shChanged;
  if (first && _sat_preSH < 0 && boilerValue >= 1.0f) _sat_preSH = (int16_t)lroundf(boilerValue);
  _sat_shChanged = true;
  if (first) satPreSatStore();
}
static void satSwNoteBeforeSend(float boilerValue) {   // boilerValue: OTcurrentSystemState.TdhwSet at the moment of the send
  const bool first = !_sat_swChanged;
  if (first && _sat_preSW < 0 && boilerValue >= 1.0f) _sat_preSW = (int16_t)lroundf(boilerValue);
  _sat_swChanged = true;
  if (first) satPreSatStore();
}
static bool satEnqueueRestoreValue(const char* name, int16_t value) {   // "SH" / "SW": one format, the senders keep their own
  char cmd[12];
  snprintf_P(cmd, sizeof(cmd), PSTR("%s=%d"), name, (int)value);
  return addCommandToQueue(cmd, strlen(cmd), false, 0, true) != CmdQueueResult::Dropped;
}
static bool satSendRestore() {
  bool ok = true;
  if (_sat_shChanged && _sat_preSH >= 0 && !satEnqueueRestoreValue("SH", _sat_preSH)) ok = false;
  if (_sat_swChanged && _sat_preSW >= 0 && !satEnqueueRestoreValue("SW", _sat_preSW)) ok = false;
  if (_sat_tcPushed && addCommandToQueue("TC=0", 4, false, 0, true) == CmdQueueResult::Dropped) ok = false;
  if (ok) { _sat_shChanged = false; _sat_swChanged = false; _sat_tcPushed = false; satPreSatStore(); }   // a Dropped one keeps the flags: the retry sends all again; the stored values go back to 0
  return ok;
}
static bool satSendRelease(bool restore) {
  bool ok = satEnqueueOwnCS("CS=0");
  if (addCommandToQueue("CH=1", 4, false, 0, true) == CmdQueueResult::Dropped) ok = false;   // CH override back to the default (TASK-1346)
  if (addCommandToQueue("MM=T", 4, false, 0, true) == CmdQueueResult::Dropped) ok = false;   // MM override cleared (TASK-1344)
  if (restore && !satSendRestore()) ok = false;
  return ok;
}
static void satRetryRelease() {
  if (!_sat_releasePending) return;
  if (state.sat.bActive) { _sat_releasePending = false; return; }   // SAT controls again: its own CS=/MM=/CH= replace the release
  if (satSendRelease(_sat_releaseRestore)) _sat_releasePending = false;
}

// TASK-1272, Sergeant D entry 14 and the maintainer decision of 2026-10-24: TC= is pushed when the
// target changes and not on a timer, exactly as thermo-nova (climate.py:641-657, command TC={value}
// in coordinator/mqtt/opentherm.py:206-209). There is no refresh and no re-push: a thermostat that
// refuses the remote override keeps its own setpoint and SAT does not keep asking. TC= also goes out
// once after satResetCmdCache() (boot, SAT enabled, OT bus back online) and when push setpoint is
// switched off and on again.
//
// A target taken over from the thermostat (follow thermostat) is already on the thermostat: no TC=
// goes back (climate.py:765, cascade=False). fLastSentTC is set to it too, so the follow-thermostat
// echo guard (satFollowThermostatDecide, entry 2) compares against what the thermostat shows now:
// dialling back to an earlier value is a change and is adopted. Called by satAdoptThermostatSetpoint().
static void satTCNoteAdopted(float target) {
  state.sat.fLastSentTC       = target;
  state.sat.bTCAccountedValid = true;
  state.sat.iTCPushMs         = 0;       // adopted, not pushed: nothing to be refused (TASK-1343)
  state.sat.bPushRefused      = false;
}

static bool satEnqueueIfChangedTC(float tc) {
  int16_t newQ = (int16_t)lroundf(tc * 10.0f);
  int16_t oldQ = (int16_t)lroundf(state.sat.fLastSentTC * 10.0f);
  if (state.sat.bTCAccountedValid && newQ == oldQ) return false;
  char buf[16];
  snprintf_P(buf, sizeof(buf), PSTR("TC=%.1f"), (float)newQ / 10.0f);   // TASK-1738: the text uses the cached value
  // TASK-3860: a push the queue did not take is not noted as sent, so the next control tick sends it, as CS= does (TASK-1574).
  // That is the first send and not a re-push: a thermostat that refused a push still gets no second one (entries 14 and 16).
  // Not seen here: a TC= that waits as text (Queued) and is refused when it runs. That needs a waiting REST command as well.
  if (addCommandToQueue(buf, strlen(buf), false, 0, true) == CmdQueueResult::Dropped) return false;
  _sat_tcPushed               = true;                      // TASK-1541: satDisable() clears it with TC=0
  state.sat.fLastSentTC       = (float)newQ / 10.0f;
  state.sat.bTCAccountedValid = true;
  state.sat.iTCPushMs         = millis() ? millis() : 1;   // 0 means "no push"
  state.sat.bPushRefused      = false;                     // a new push gets a fresh 5 minutes
  SATDebugTf(PSTR("SATTC push=%.1f\r\n"), state.sat.fLastSentTC);   // TASK-1521
  satNarratef_P(PSTR("Thermostat setpoint set to %.1f (push setpoint)"), state.sat.fLastSentTC);
  return true;
}

// Push setpoint switched off: forget the push, so switching it on again sends the current target.
static void satTCPushOff() {
  // TASK-3903: a TC= that SAT pushed stays in force on the thermostat when push setpoint is switched off; clear it once.
  if (_sat_tcPushed && hasOTCommandInterface() &&
      addCommandToQueue("TC=0", 4, false, 0, true) != CmdQueueResult::Dropped) {
    _sat_tcPushed = false;
  }
  state.sat.bTCAccountedValid = false;
  state.sat.iTCPushMs         = 0;
  state.sat.bPushRefused      = false;
}

// TASK-3777, entries 709 and 712, the one exception to "TC= only when the target changes" above: the gateway forgets a TC= when it loses the
// thermostat (PIC: Disconnect, gateway.asm 6.8 :1776-1789; OT-Direct: checkThermostatTimeout()), so the returned thermostat shows its own
// setpoint. Both report "Thermostat disconnected" and "Thermostat connected"; after such a pair SAT sends its target once more. Only for a
// value SAT pushed itself: not after a refusal (entry 16), and not for a value adopted from the thermostat (entry 14).
// With follow thermostat on, a setpoint the user changed on the thermostat meanwhile wins: the first MsgID 16 after the return decides
// (satOnThermostatSetpoint()). Still the thermostat's own setpoint from before: send. Another value: Follow adopts it, nothing is sent.
// Until then satPushWaits() also holds the push of the control tick. When no value comes the target goes out after 5 minutes: thermostats in
// our recordings write MsgID 16 at most 113 s apart, and Follow needs two of them.
// A thermostat that refuses is only known as such after 5 minutes. One that is lost sooner gets one extra push and no more, until it has
// shown a pushed value itself: else it would get one at every return.
// A TC= sent while the thermostat is away stays in force on both boards. satNotifyThermostat() and satOnThermostatSetpoint() run under
// processOT()'s lock, so they only set flags; satPushAgainStep() sends.
static const uint32_t SAT_TC_RETURN_WAIT_MS = 300000UL;
static uint8_t _sat_tcAgain = 0;   // 0 = nothing to do, 1 = the thermostat was lost with a pushed TC= in force, 2 = it is back, 3 = send, 4 = sent once more, not followed yet
static int16_t _sat_tcOwn   = 0;   // the thermostat's own setpoint in 0.01 C, not an echo of a TC=; 0 = not known
void satNotifyThermostat(bool connected) {
  if (connected) {
    if (_sat_tcAgain != 1) return;
    _sat_tcAgain                = 2;
    state.sat.bTCAccountedValid = false;
    state.sat.iTCPushMs         = millis() ? millis() : 1;   // the wait in satPushWaits() counts from here
  } else if (_sat_tcAgain == 2 || _sat_tcAgain == 3) {
    _sat_tcAgain                = 1;               // lost again before the push went out: it is still to be sent
    state.sat.bTCAccountedValid = _sat_tcPushed;   // but not by the control tick while it is away: that TC= would be in force at the return
  } else if (_sat_tcAgain != 4) {
    // Decided anew at every loss: an earlier loss may never have got its "connected" (a PIC restart).
    const bool pushed = state.sat.bTCAccountedValid && state.sat.iTCPushMs != 0 && !state.sat.bPushRefused;
    _sat_tcAgain = pushed ? 1 : 0;
  }
}
// TASK-3900 (entries 612 and 614): SAT is being switched on, and with follow thermostat on its target becomes the thermostat's setpoint. The
// control tick is due at once or one interval later, so without this SAT sent its old target first and then took that back from the thermostat.
// updateSetting() calls it before SAT is on, because the control loop runs on another task; it sets the pending flag for good afterwards.
void satPushHoldAtSwitchOn() {
  if (!state.sat.bTCAccountedValid) {
    state.sat.fLastSentTC = settings.sat.fTargetTemp;          // the old target: only that one waits, a target set after this goes out
    state.sat.iTCPushMs   = millis() ? millis() : 1;           // the wait in satPushWaits() counts from here
  }
  state.sat.bFollowAdoptPending = true;
  SATDebugTf(PSTR("SATTC hold=%.1f\r\n"), settings.sat.fTargetTemp);
}
// The thermostat's first setpoint is still to come: it is back (TASK-3777; no wait when Follow is off, or when it never wrote MsgID 16), or
// SAT was switched on (TASK-3900). At most 5 minutes, then the target goes out. That push ends the second wait: without a setpoint of the
// thermostat the pending flag stays set, and every later push would wait again.
static bool satPushWaits() {
  if (state.sat.bConfirmWait) return true;   // ADR-439: the thermostat of the user does not get the old target of a dead controller
  const bool back = _sat_tcAgain == 2 && settings.sat.bFollowThermostat && state.sat.bThermostatTrSetValid;
  const bool switchedOn = state.sat.bFollowAdoptPending && !_sat_tcPushed && fabsf(settings.sat.fTargetTemp - state.sat.fLastSentTC) < 0.05f;
  return (back || switchedOn) && (uint32_t)(millis() - state.sat.iTCPushMs) < SAT_TC_RETURN_WAIT_MS;
}
// satLoop(), past its gates: at once and not at the next control tick (10 to 300 s). A TC= the queue drops goes out at the control tick.
// Nothing is sent when Push setpoint is off, when SAT was switched off in between (its TC=0 cleared _sat_tcPushed), or when a TC= or an
// adopted value came first.
static void satPushAgainStep() {
  if ((_sat_tcAgain != 2 && _sat_tcAgain != 3) || satPushWaits()) return;
  _sat_tcAgain = 0;
  if (!settings.sat.bPushSetpoint || !_sat_tcPushed || state.sat.bTCAccountedValid) return;
  if (satEnqueueIfChangedTC(settings.sat.fTargetTemp)) _sat_tcAgain = 4;
}

// --- Thermal Drop Learning State (Task #21) ---
static float    _thermal_prevRoom     = 0.0f;
static uint32_t _thermal_prevMs       = 0;
static bool     _thermal_learning     = false;  // true when flame is off and measuring decay
static float    _thermal_coeffEma     = 0.05f;  // Running EMA of thermal coefficient
static bool     _thermal_lastPassControlled = false;  // TASK-2010: the previous pass got past every gate (_sat_tuneGatesPassed)
static uint32_t _thermal_lastSaveMs   = 0;
static uint32_t _thermal_totalLearnMs = 0;       // Accumulated learning time

// --- Boiler Status Tracking ---
static bool     _bs_prevFlame          = false;
static float    _bs_prevModulation     = 0.0f;
static float    _bs_prevBoilerTemp     = 0.0f;
static float    _bs_prevSetpoint       = 0.0f;   // setpoint of the previous tick: the overshoot test at flame-off uses the previous state (thermo-nova device/__init__.py:204-207)
static bool     _bs_overshootLatched   = false;  // flame went off with flow >= setpoint + BS_OVERSHOOT_DELTA (TASK-1361, entry 259)
static uint32_t _bs_stateEntryMs       = 0;
static uint32_t _bs_flameOnMs          = 0;
static uint32_t _bs_flameOffMs         = 0;

// --- Previous flame state for edge detection ---
static bool     _sat_prevFlameState = false;
// TASK-1924 Part 2 (Sergeant D entries 338, 344): millis() of the last CH flame-on edge (a hot-water flame does not count),
// 0 while the flame is off. Starts the 60 s window in which the continuous CS follows the rising flow.
static uint32_t _sat_chFlameOnMs = 0;
static const uint32_t SAT_CONT_STARTUP_MS = 60000UL;   // entry 344: the cycle tracker's 60 s warm-up (cycles/tracker.py:114)
// TASK-1942: the flame was seen off since SAT became active. A loop pass while SAT is off does not track the flame, so a boiler
// already burning when SAT is switched on gives a flame "edge" that is no ignition; the continuous start rule and its flood ignore it.
static bool _sat_flameOffSeen = false;
static float _sat_contFlameOffHold = 0.0f;   // TASK-1942: the flame-off CS of the continuous start (satContinuousSetpoint), 0 = none
static float satContinuousSetpoint(float pidOutput, float previousCS);   // TASK-1942: used by the no-return flood above its definition

// --- Timer for control loop (initial value, updated from settings in initSAT) ---
DECLARE_TIMER_SEC(timerSATControl, settings.sat.iControlInterval, CATCH_UP_MISSED_TICKS);
// Scheduled time of the control tick that is running (see satControlLoopRun()); the time base of the sustained
// switches in SATcycles.ino (Sergeant D entries 86 Q46 B, 95 Q46b).
static uint32_t _sat_tickMs = 0;
// --- Timer for 4-hour window stats (Task #227): update once per minute ---
DECLARE_TIMER_SEC(timerSAT4hStats, 60, SKIP_MISSED_TICKS);
// --- Timer for the PWM suppression CS refresh (TASK-1268): every 3 s, between control ticks ---
DECLARE_TIMER_SEC(timerSATSuppress, 3, SKIP_MISSED_TICKS);
// --- Timer for the continuous CS recompute (TASK-1924 Part 2, entry 337): every 5 s while the flame is on (climate.py:706-710) ---
DECLARE_TIMER_SEC(timerSATContClamp, 5, SKIP_MISSED_TICKS);
// --- Timer for the deferred SAT MQTT publish (TASK-1339): retry while the outbox gate skipped topics ---
DECLARE_TIMER_MS(timerSATPublishRetry, 500, SKIP_MISSED_TICKS);
// Set at the end of a satPublishMQTT() pass that skipped a topic; only such a pass starts a retry,
// so every SAT publish still follows a control tick (a core-state skip does not start one).
static bool _sat_publishRetryPending = false;

//=====================================================================
//=== Heating Curve Calculation ===
//=====================================================================
// The unscaled curve value ("shape"): the same formula as satCalcHeatingCurve() below (thermo-nova heating_curve.py:70-72), kept as a copy
// because several host tests cut satCalcHeatingCurve() out of this file by name.
// ADR-319 and ADR-320: the tuner sizes its step from the mean shape of the window hours (the h field of /sat_tune.json keeps it per hour).
static float satCurveShape(float targetTemp, float outsideTemp)
{
  float diff = outsideTemp - SAT_HC_REF_TEMP;
  return 4.0f * (targetTemp - SAT_HC_REF_TEMP)
       + 0.03f * diff * diff
       - 0.4f * diff;
}

static float satCalcHeatingCurve(float targetTemp, float outsideTemp)
{
  float baseOffset = satGetBaseOffset();
  float coeff = settings.sat.fHeatingCurveCoeff;
  float diff = outsideTemp - SAT_HC_REF_TEMP;

  // curve = 4*(target - 20) + 0.03*(outside - 20)^2 - 0.4*(outside - 20)
  float curveValue = 4.0f * (targetTemp - SAT_HC_REF_TEMP)
                   + 0.03f * diff * diff
                   - 0.4f * diff;

  float setpoint = baseOffset + (coeff / 4.0f) * curveValue;

  // Rounded to 0.1 C as thermo-nova heating_curve.py:39 round(..., 1); zones use the same (area.py:49, :200)
  // (entry 257, TASK-1360).
  setpoint = roundf(setpoint * 10.0f) / 10.0f;

  // No state write here: the zone steps call this too, and the published curve is the
  // main curve, stored by the control loop (TASK-1353).
  return setpoint;
}

//=====================================================================
//=== Boiler Status Evaluator ===
//=====================================================================
// SAT Python status.py timing constants
static const uint32_t BS_ANTI_CYCLE_MIN_OFF_MS    = 180000UL;  // 180s min OFF between cycles
static const uint32_t BS_STALLED_IGNITION_MIN_MS  = 600000UL;  // 600s floor (Python BOILER_STALL_IGNITION_MIN_OFF_SECONDS); threshold = max(600s, last_cycle * 3.0)
static const uint32_t BS_POST_CYCLE_SETTLE_MS     = 60000UL;   // 60s post-cycle settling
static const uint32_t BS_IGNITION_SURGE_WINDOW_MS = 30000UL;   // 30s window for ignition surge
static const float    BS_DEMAND_HYSTERESIS        = 0.7f;      // demand = setpoint > flow + 0.7C
static const float    BS_AT_SETPOINT_BAND         = 1.5f;      // +/- 1.5C at setpoint (Python BOILER_SETPOINT_BAND)
static const float    BS_PUMP_START_DELTA         = 6.0f;      // pump starting: temp drop > 6C
static const float    BS_PREHEAT_DELTA            = 6.0f;      // preheating: flow > 6C below setpoint (Python BOILER_PREHEAT_DELTA)
static const float    BS_IGNITION_SURGE_RATE      = 0.5f;      // 0.5C/s temp rise rate
static const float    BS_OVERSHOOT_DELTA          = 3.0f;      // overshoot at flame-off: flow >= setpoint + 3.0 (Python BOILER_OVERSHOOT_DELTA, device/const.py:8)

static void satUpdateBoilerStatus()
{
  bool flame = satIsFlameOn();
  float mod = OTcurrentSystemState.RelModLevel;
  float boilerTemp = satGetFlowTemp();
  float setpoint = satFrostLiftCS(state.sat.fFinalSetpoint);   // TASK-3780: what the boiler is asked
  uint32_t now = millis();
  SATBoilerStatus prev = state.sat.eBoilerStatus;

  // Track flame transitions for timing
  if (flame && !_bs_prevFlame) {
    _bs_flameOnMs = now;
  }
  if (!flame && _bs_prevFlame) {
    _bs_flameOffMs = now;
    // Latch the overshoot at the flame-off edge from the previous tick's flow and setpoint, skipped when that
    // setpoint is below the cold setpoint (strict <): thermo-nova device/__init__.py:204-207, device/status.py:121-124
    // (entry 259, TASK-1361). Display only: nothing in the control path reads eBoilerStatus.
    _bs_overshootLatched = !(_bs_prevSetpoint < satGetColdSetpoint()) &&
                           (_bs_prevBoilerTemp >= _bs_prevSetpoint + BS_OVERSHOOT_DELTA);
  }
  if (flame && !_bs_prevFlame) {
    _bs_overshootLatched = false;   // flame OFF -> ON clears the latch (device/__init__.py:212)
  }

  // Demand detection with hysteresis (SAT Python)
  bool hasDemand = (setpoint > boilerTemp + BS_DEMAND_HYSTERESIS);

  // Temperature rate of change (degrees per second)
  float tempRate = 0.0f;
  if (_bs_prevBoilerTemp > 0.001f) {
    // Approximate: we're called each control cycle
    float dt = (float)(now - _bs_stateEntryMs) / 1000.0f;
    if (dt > 0.5f) {
      tempRate = (boilerTemp - _bs_prevBoilerTemp);  // per call, not per second
    }
  }

  SATBoilerStatus newStatus = SAT_BS_OFF;

  if (flame && state.sat.bDhwActive) {
    // DHW takes priority while the flame is on (Python device/status.py: hot_water_active).
    newStatus = SAT_BS_HEATING_HOT_WATER;
  }
  else if (!flame && _bs_overshootLatched && boilerTemp > setpoint) {
    // Overshoot cooling: the flame went off on an overshoot and the flow is still above the setpoint
    // (device/status.py:201-209, checked first when the flame is off, status.py:40-48).
    newStatus = SAT_BS_OVERSHOOT_COOLING;
  }
  else if (!flame && !_bs_prevFlame) {
    // --- No flame, was already off ---
    uint32_t offDuration = (now - _bs_flameOffMs);

    if (_bs_flameOffMs > 0 && offDuration < BS_POST_CYCLE_SETTLE_MS &&
             (prev == SAT_BS_HEATING || prev == SAT_BS_AT_SETPOINT ||
              prev == SAT_BS_COOLING || prev == SAT_BS_POST_CYCLE)) {
      newStatus = SAT_BS_POST_CYCLE;
    }
    else if (hasDemand && _bs_flameOffMs > 0 && offDuration < BS_ANTI_CYCLE_MIN_OFF_MS) {
      newStatus = SAT_BS_ANTI_CYCLING;
    }
    else if (hasDemand && _bs_flameOffMs > 0) {
      // Stall threshold = max(600s, last_cycle_duration * 3.0) per Python
      // (BOILER_STALL_IGNITION_MIN_OFF_SECONDS=600, BOILER_STALL_IGNITION_OFF_RATIO=3.0).
      // Falls back to the 600s floor when no prior cycle duration is available (cold start) or the last cycle
      // ended more than 6 h ago (cycles/history.py:48-57, entry 258, TASK-1356).
      uint32_t stalledThreshold = BS_STALLED_IGNITION_MIN_MS; // 600s floor
      bool lastCycleFresh = satReportedLastCycleClass(state.sat, now) != SAT_CYCLE_NONE;
      if (lastCycleFresh && state.sat.fLastCycleDuration > 0.0f) {
        uint32_t adaptive = (uint32_t)(state.sat.fLastCycleDuration * 3000.0f); // * 1000 ms/s * 3.0
        if (adaptive > stalledThreshold) stalledThreshold = adaptive;          // max(600s, dur * 3.0)
      }
      if (offDuration >= stalledThreshold) {   // >= as device/status.py:168
        newStatus = SAT_BS_STALLED_IGNITION;
      } else {
        newStatus = SAT_BS_WAITING_FLAME;
      }
    }
    else {
      newStatus = SAT_BS_IDLE;
    }
  }
  else if (flame && !_bs_prevFlame) {
    // --- Flame just ignited ---
    if (boilerTemp < setpoint - BS_PUMP_START_DELTA) {
      newStatus = SAT_BS_PUMP_STARTING;
    } else {
      newStatus = SAT_BS_IGNITION_SURGE;
    }
  }
  else if (flame) {
    // --- Flame is on ---
    uint32_t flameDuration = (now - _bs_flameOnMs);

    // Check for ignition surge (within 30s, rapid temp rise)
    if (flameDuration < BS_IGNITION_SURGE_WINDOW_MS && tempRate >= BS_IGNITION_SURGE_RATE) {
      newStatus = SAT_BS_IGNITION_SURGE;
    }
    // Pump starting: early flame, temp dropping, large delta
    else if (flameDuration < BS_IGNITION_SURGE_WINDOW_MS &&
             tempRate < 0.0f && (setpoint - boilerTemp) > BS_PUMP_START_DELTA) {
      newStatus = SAT_BS_PUMP_STARTING;
    }
    // At setpoint band (1.5C)
    else if (fabsf(boilerTemp - setpoint) <= BS_AT_SETPOINT_BAND) {
      newStatus = SAT_BS_AT_SETPOINT;
    }
    else {
      // Not at-setpoint band: preheating (far below) or a modulation direction.
      // Modulation direction uses the modulation delta when reliable, else the flow-temperature
      // gradient (Python device modulation_direction with reliability fallback).
      int modDir = 0;
      if (state.sat.bModulationReliable) {
        if (mod > _bs_prevModulation + 1.0f)       modDir = 1;
        else if (mod < _bs_prevModulation - 1.0f)  modDir = -1;
      } else {
        if (tempRate > 0.1f)       modDir = 1;
        else if (tempRate < -0.1f) modDir = -1;
      }
      if ((setpoint - boilerTemp) > BS_PREHEAT_DELTA) {
        newStatus = SAT_BS_PREHEATING;        // flow > 6C below setpoint (Python BOILER_PREHEAT_DELTA)
      } else if (modDir > 0) {
        newStatus = SAT_BS_MODULATING_UP;
      } else if (modDir < 0) {
        newStatus = SAT_BS_MODULATING_DOWN;
      } else {
        newStatus = SAT_BS_HEATING;           // generic central-heating fallback
      }
    }
  }
  else {
    // --- Flame just turned off ---
    newStatus = SAT_BS_COOLING;
  }

  if (newStatus != prev) {
    _bs_stateEntryMs = now;
  }

  state.sat.eBoilerStatus = newStatus;
  state.sat.bBoilerStatusKnown = true;   // sat/device_health: no longer insufficient data (TASK-1485)
  _bs_prevFlame = flame;
  _bs_prevModulation = mod;
  _bs_prevBoilerTemp = boilerTemp;
  _bs_prevSetpoint = setpoint;
}

// String labels for boiler status (PROGMEM)
static const char _bsOff[]        PROGMEM = "off";
static const char _bsIdle[]       PROGMEM = "idle";
static const char _bsPreheat[]    PROGMEM = "preheating";
static const char _bsAtSetpoint[] PROGMEM = "at_setpoint";
static const char _bsModUp[]      PROGMEM = "modulating_up";
static const char _bsModDown[]    PROGMEM = "modulating_down";
static const char _bsSurge[]      PROGMEM = "ignition_surge";
static const char _bsStalled[]    PROGMEM = "stalled_ignition";
static const char _bsAntiCycle[]  PROGMEM = "anti_cycling";
static const char _bsPumpStart[]  PROGMEM = "pump_starting";
static const char _bsWaiting[]    PROGMEM = "waiting_flame";
static const char _bsOvershoot[]  PROGMEM = "overshoot_cooling";
static const char _bsPostCycle[]  PROGMEM = "post_cycle";
static const char _bsHeating[]    PROGMEM = "heating";
static const char _bsCooling[]    PROGMEM = "cooling";
static const char _bsHotWater[]   PROGMEM = "heating_hot_water";

static PGM_P const _bsNames[] PROGMEM = {
  _bsOff, _bsIdle, _bsPreheat, _bsAtSetpoint,
  _bsModUp, _bsModDown, _bsSurge, _bsStalled,
  _bsAntiCycle, _bsPumpStart, _bsWaiting, _bsOvershoot,
  _bsPostCycle, _bsHeating, _bsCooling, _bsHotWater
};

void satGetBoilerStatusName(char* buf, size_t bufLen)
{
  int idx = (int)state.sat.eBoilerStatus;
  if (idx < 0 || idx > (int)SAT_BS_HEATING_HOT_WATER) idx = 0;
  strncpy_P(buf, (PGM_P)pgm_read_ptr(&_bsNames[idx]), bufLen - 1);
  buf[bufLen - 1] = '\0';
}

//=====================================================================
//=== PWM Control Mode ===
//=====================================================================
// PWM state tracking for effective temperature and flame timing
static float    _pwm_effectiveBoilerTemp    = 0.0f;
static float    _pwm_lastOnFlowTemp         = 0.0f;  // TASK-2993 (entry 444): the flow the duty used on the last ON-phase tick; 0 = none yet
static uint32_t _pwm_flameOnMs             = 0;
static bool     _pwm_waitingForFlame       = false;
static float    _pwm_flameOffHoldSetpoint  = 0.0f;
static uint32_t _pwm_lastOffTimeMs         = 1;    // Last PWM off-phase duration (ms); 0 = saturation (duty wants continuous ON). Read by the off_time==0 saturation guard.
static bool     _pwm_atMaxDuty             = false; // TASK-1581: the last schedule pass was duty range 5 (the maximum duty); read by satPwmInMaxDutyRange()
static bool     _pwm_mmRelease             = false; // TASK-2992 (entries 436/440): range 5 with the raw duty above 1.03; read only by satPwmAtMaxDuty(), which has no caller since TASK-3143 (entry 505: no MM=T in PWM)
static bool     _pwm_idle                  = true; // thermo-nova PWMStatus.IDLE: no ON/OFF phase since the last reset (pwm.py:92, :122-128, :179-180). Read by the cycle classifier (classifier.py:28-29, TASK-1387).
// TASK-1581: PWM mode with the duty in range 5 (the maximum): SAT sent MM=T instead of its own MM= (entries 242, 243);
// TASK-2992 (entries 436/440): only while the raw duty is above SAT_PWM_MM_RELEASE_DUTY (1.03).
// TASK-3143 (entry 505) ended MM=T in PWM: this helper has no caller and satComputeMM() never returns SAT_MM_T; MM=T is sent only
// in the hand-back (satSendRelease). Kept as the record of the old rule (TASK-3513).
static bool satPwmAtMaxDuty() { return state.sat.eControlMode == SAT_MODE_PWM && _pwm_mmRelease; }
// PWM mode with the duty in range 5 (continuous ON, off time 0), whatever the MM release: the diagnostics' "at the maximum".
static bool satPwmInMaxDutyRange() { return state.sat.eControlMode == SAT_MODE_PWM && _pwm_atMaxDuty; }
static uint32_t _pwm_lastOnTimeMs          = 0;    // Last PWM on-phase duration (ms) = Python pwm_state.on_time_seconds. Read by the cycle classifier's SHORT_CYCLING threshold (TASK-891.4 AC#3).
static bool     _pwm_entryPending          = false; // PWM was just entered (satSetControlMode): the first schedule step starts ON without the off wait, as thermo-nova from IDLE (pwm.py:154-155; entry 43, TASK-1369)
static bool     _pwm_paused                = false; // TASK-3255 (entry 593, ADR-323): PWM is suspended through a full heating-off (cold cutoff, valves closed, summer simmer): the mode stays PWM, the schedule does not run, the saved flag is off (entry 594). Cleared by the first heating tick (satPwmResumeAfterHeaterOff()) and by satPwmReset().
static uint32_t _pwm_lastUpdateMs          = 0;    // thermo-nova _last_update: the one anchor of both phases. Set at reset (pwm.py:91), at OFF/IDLE->ON (:162), at the first ignition while waiting (:188) and at ON->OFF (:208); the ON time and the off wait count from it (:155, :205; entries 43, 80, 91, 92)
// TASK-1887 (entry 398): this ON phase started during a tolerance-band stop and is not in the hourly start count yet. If the band
// lets CH on again within the phase it is counted once then (our reading, TASK-1887 notes: entries 59, 90, 95 count every phase in
// which the burner may start). Cleared when the phase ends or is cut.
static bool        _pwm_onUncounted = false;
static float    _sat_requestedSetpoint      = 0.0f;  // Requested setpoint of the last control tick: PID output after the multi-zone block and the solar offset, clamped (thermo-nova requested_setpoint, climate.py:370-394). state.sat.fPidOutput stays the raw PID output.
static float    _sat_lastControlCS          = 0.0f;  // Control setpoint of the last control tick or refresh (the "previous CS": PWM keeps it without an override, satApplyContinuous() clamps against it, entry 112, TASK-1381)
// Python HEATER_STARTUP_TIMEFRAME 180 s (pwm.py const, const.py:17 at 5.1.0): the minimum flame-on hold and the start-up window.
static const uint32_t PWM_HEATER_STARTUP_MS = 180000UL;   // 180 s
// TASK-3151.4, point h (Robert 2026-11-28 "align to 5.1.0"; Alexwijn/SAT 5.1.0 pwm.py:262, PWM_IGNITION_TIMEOUT_SECONDS const.py:18):
// the ignition wait at the start of an ON phase before the ON timer runs anyway is 600 s, no longer the 180 s of HEATER_STARTUP_TIMEFRAME
// (entry 496, Q-456d A, asked 180 s: Sergeant D is told after the beta, entry 542). Nothing aborts the phase.
static const uint32_t PWM_IGNITION_WAIT_MS = 600000UL;    // 600 s
// TASK-2993 (Sergeant D entry 437; the 30 s start-up filter per entry 438): the PWM duty uses the live flow temperature, except
// for the first 30 s after the ignition of an ON phase, where the EMA 0.3/0.7 of the flow smooths the light-off (the flow can fall
// several degrees within 30 s, indigo_light 19 Nov 21:23). thermo-nova filters for 180 s and then holds the value until the next
// ON phase (pwm.py:144-149, 229-239); that held value pinned the duty at the maximum while the flow rose (indigo 21:27-21:33).
static const uint32_t SAT_PWM_BT_FILTER_MS = 30000UL;
// The control ticks run a few ms late or early against the ignition tick (bench .61: +30003 and +30023 ms), so the tick 30 s
// after the ignition is inside the window only with this slack (TASK-2993, entry 443: the window includes that tick).
static const uint32_t SAT_PWM_BT_FILTER_SLACK_MS = 1000UL;
// TASK-2992 (Sergeant D entries 436/440): SAT hands the modulation back (MM=T, entries 242/243) only above this raw duty, not at
// range 5 (dutyMax, 0.90 at 4 cycles/h). With the live-flow duty the value near 0.90 moves with every 0.3 C of flow; on
// indigo_light 19 Nov it flipped MM=T on and off per tick at 0.86-0.94 (TASK-2993 replay).
static const float SAT_PWM_MM_RELEASE_DUTY = 1.03f;

// Flame-off hold setpoint of the PWM ON phase (thermo-nova flame_off_hold_setpoint): return
// temperature + fFlameOffOffset, clamped to COLD_SETPOINT..max. The only place the flame-off
// offset is used (TASK-1268). A boiler without a return temperature (satNoReturnTemp(), entries 135, 149, 151) has the
// flow temperature in its place: flow + fFlameOffOffset, same clamp (thermo-nova keeps the previous CS there, heating_control.py:392-395).
static float satPwmFlameOffHold(float maxSetpoint)
{
  const float base = satNoReturnTemp() ? satGetFlowTemp() : satGetReturnTemp();
  float cs = base + settings.sat.fFlameOffOffset;
  if (cs < satGetColdSetpoint()) cs = satGetColdSetpoint();  // floor at the cold setpoint (28.2 rad / 22 floor): a cold start never sends a setpoint below it (TASK-891.2; Sergeant D 2026-10-23)
  if (cs > maxSetpoint) cs = maxSetpoint;
  return cs;
}

// TASK-3269 (Sergeant D entries 561, 595, 596, 640; entry 619 for the continuous start): the lowest control setpoint SAT sends to light the
// flame is the higher of the cold-setpoint floor of satPwmFlameOffHold() and the user's minimum start setpoint (max() reading, entry 640), so
// the user value can only raise it and the default 22 changes nothing. It is applied ONLY at the pre-flame call sites (!satIsFlameOn()), never
// inside satPwmFlameOffHold(): that function is called again after the flame lit (no-return boiler, the hold window) and the stored hold stays
// the unfloored one, so the floor ends at flame-on (entry 596) and the old hold goes on for fModSupDelay (entry 619). The ceiling stays the
// maximum setpoint (the caller's clamp and satEffectiveMaxSetpoint() at send time).
static float satMinStartFloor(float cs, float maxSetpoint)
{
  const float user = settings.sat.fMinStartSetpoint;
  if (cs < user) cs = user;
  if (cs > maxSetpoint) cs = maxSetpoint;
  return cs;
}

// TASK-3269 (Sergeant D entry 672, Q-MINSP3 answered A, 2026-12-16): the three pre-flame branches WITHOUT a start hold get the same floor as the
// hold paths: the higher of the cold setpoint and the user's minimum start setpoint (entries 640, 561). They are: PWM idle without a flow
// temperature (satApplyPWM, hands over to the continuous setpoint), the PWM ON phase with overshoot protection off (keeps the previous CS), and
// continuous mode with overshoot protection off. Unlike satMinStartFloor() the value coming in is a request or a previous CS that can lie below the
// cold setpoint, so the cold setpoint is part of the floor, and the floor only ever RAISES the value (a CS above the ceiling is left to the
// caller's clamp). It is applied only while the flame is off, with heating wanted and no hot water, so the cold cutoff (CS 10), the PWM OFF
// phase (CS 10) and hot water are never lifted (entries 12, 596, AC3). The two no-return start-up situations (the PWM ON start, entry 263, and the
// same in continuous mode) get the same floor since TASK-3563 (entry 680, a coordinator decision under the 24 h rule; entry 681, Robert's acceptance with interpretation 2; ADR-359; open to Sergeant D's
// correction): the previous CS (PWM) or the request (continuous) is lifted to it when it lies below the cold setpoint or the user value.
// The floor ends at flame-on (entry 596): the value BEFORE the lift is kept in _sat_carryUnfloored and the tick stores THAT as the previous CS, so
// the floor is not carried into the flame-on ticks that keep or clamp against the previous CS. 0 = nothing was lifted this call.
static float _sat_carryUnfloored = 0.0f;
static float satPreFlameCarryFloor(float cs, float maxSetpoint)
{
  float floorCs = satGetColdSetpoint();
  if (floorCs < settings.sat.fMinStartSetpoint) floorCs = settings.sat.fMinStartSetpoint;
  if (floorCs > maxSetpoint) floorCs = maxSetpoint;
  if (cs >= floorCs) return cs;
  _sat_carryUnfloored = cs;
  return floorCs;
}

// Modulation-suppression setpoint of the PWM ON phase after the hold: the latest flow temperature minus fModSupOffset,
// clamped to MINIMUM..max, as thermo-nova (heating_control.py:435-441). Sergeant D entry 383 (TASK-1990): no 2 minute
// flow average anywhere; the 180 s flame-on rule (entry 275) covers the light-off. Used by the 30 s control tick, the
// 3 s refresh and the flood hand-over.
static float satPwmSuppressionSetpoint(float maxSetpoint)
{
  float cs = satGetFlowTemp() - settings.sat.fModSupOffset;
  if (cs < SAT_MIN_SETPOINT) cs = SAT_MIN_SETPOINT;
  if (cs > maxSetpoint) cs = maxSetpoint;
  return cs;
}

// True once fModSupDelay has passed since the real flame-on time (thermo-nova elapsed_since_flame_on).
static bool satPwmHoldElapsed()
{
  return (millis() - satCycleGetFlameOnStartMs()) >= (uint32_t)(settings.sat.fModSupDelay * 1000.0f);
}

// OFF->ON: start a new ON phase (thermo-nova pwm.py:160-167). Used by the OFF branch of the state machine and
// by duty range 5, so both anchor the phase the same way. The phase is timed from now (_last_update, pwm.py:162;
// entries 80, 91, 92). Every start is counted once in the per-hour PWM start counter, lit or not, at this edge
// (pwm.py:159-160; entries 59, 90, 95); only an ON start counts, a flame edge never adds a count. An ON start right
// after a hot-water draw with the flame still lit counts as a normal start (entry 101, Q52 D). With the
// flame already burning the start-up window counts from now and BT is reseeded from the live flow (TASK-1273);
// with the flame off it waits for ignition (up to 180 s, pwm.py:186-199).
// Sergeant D, entry 93: each PWM edge goes to the SAT log with the ON and OFF times of the current step in seconds.
// --- TASK-1880: what each PWM ON phase asked for and what the boiler did (VTherm lesson 1, evidence for Q-P2) ---
// Telemetry only: REST, MQTT and the telnet log read it, no control path does. One record per ON phase: opened by
// satPwmBeginOn(), closed by satPwmEndOn() (the ON time ran out) or satPwmReset() (the phase was cut: mode change, heating
// off, SAT off, missing flow). "Lit" means a CH flame: the flame bit with the boiler's DHW-active bit clear, sampled on every
// loop pass (satPwmPhaseSample()), so a phase whose CS stayed high while the burner never lit reads ignited=0.
static const uint8_t  SAT_PWM_PHASE_HIST  = 8;
static const uint16_t SAT_PWM_NO_IGNITION = 0xFFFF;
static const uint8_t  SAT_PWM_PHASE_END_OFF = 0;   // the ON time ran out (ON->OFF)
static const uint8_t  SAT_PWM_PHASE_END_CUT = 1;   // the phase ended another way
struct SatPwmPhaseRec {
  uint32_t startMs;          // millis() at the ON start
  uint16_t cmdOnS;           // ON time asked at the ON start
  uint16_t finalOnS;         // ON time in force when the phase closed (the duty is re-evaluated every tick, entry 196)
  uint16_t lenS;             // ON start to close
  uint16_t ignitionDelayS;   // ON start to the first CH flame; 0 = already burning; SAT_PWM_NO_IGNITION = never lit
  uint16_t flameOnS;         // CH flame seconds inside the phase
  uint8_t  ignited;
  uint8_t  endReason;        // SAT_PWM_PHASE_END_*
};
struct SatPwmPhaseCounters { uint32_t phases, ignited, notIgnited, ignitionDelaySumS; uint16_t ignitionDelayMaxS; };
static SatPwmPhaseRec      _pwmPhHist[SAT_PWM_PHASE_HIST];
static uint8_t             _pwmPhHead = 0, _pwmPhCount = 0;   // next write slot, records held
static SatPwmPhaseCounters _pwmPhCnt = {};
static SatPwmPhaseRec      _pwmPhCur = {};
static bool                _pwmPhOpen = false;
static bool                _pwmPhLastLit = false;             // CH flame state at the last sample
static uint32_t            _pwmPhLastMs = 0, _pwmPhFlameMs = 0;
static uint32_t            _pwmPhSeq = 0;                     // bumped on every close (MQTT publishes on a change)

static uint16_t satPwmPhaseSec(uint32_t ms) { const uint32_t s = (ms + 500UL) / 1000UL; return (uint16_t)(s > 65534UL ? 65534UL : s); }

// Every loop pass: lit = CH flame now (flame bit and no DHW bit). Adds the lit time since the last sample, marks the ignition.
static void satPwmPhaseSample(bool lit, uint32_t nowMs)
{
  if (_pwmPhOpen) {
    if (_pwmPhLastLit) _pwmPhFlameMs += nowMs - _pwmPhLastMs;
    if (lit && !_pwmPhCur.ignited) {
      _pwmPhCur.ignited = 1;
      _pwmPhCur.ignitionDelayS = satPwmPhaseSec(nowMs - _pwmPhCur.startMs);
    }
  }
  _pwmPhLastLit = lit;
  _pwmPhLastMs  = nowMs;
}

static void satPwmPhaseClose(uint8_t reason, uint32_t onTimeMs, uint32_t nowMs)
{
  if (!_pwmPhOpen) return;
  satPwmPhaseSample(_pwmPhLastLit, nowMs);   // the lit time up to this moment
  _pwmPhOpen = false;
  _pwmPhCur.finalOnS  = satPwmPhaseSec(onTimeMs);
  _pwmPhCur.lenS      = satPwmPhaseSec(nowMs - _pwmPhCur.startMs);
  _pwmPhCur.flameOnS  = satPwmPhaseSec(_pwmPhFlameMs);
  _pwmPhCur.endReason = reason;
  _pwmPhHist[_pwmPhHead] = _pwmPhCur;
  _pwmPhHead = (uint8_t)((_pwmPhHead + 1) % SAT_PWM_PHASE_HIST);
  if (_pwmPhCount < SAT_PWM_PHASE_HIST) _pwmPhCount++;
  _pwmPhCnt.phases++;
  if (_pwmPhCur.ignited) {
    _pwmPhCnt.ignited++;
    _pwmPhCnt.ignitionDelaySumS += _pwmPhCur.ignitionDelayS;
    if (_pwmPhCur.ignitionDelayS > _pwmPhCnt.ignitionDelayMaxS) _pwmPhCnt.ignitionDelayMaxS = _pwmPhCur.ignitionDelayS;
  } else {
    _pwmPhCnt.notIgnited++;
  }
  _pwmPhSeq++;
  SATDebugTf(PSTR("SATPWMPHASE cmd_on=%u final_on=%u len=%u ignited=%u ign_delay=%d flame_on=%u end=%s\r\n"),
             (unsigned)_pwmPhCur.cmdOnS, (unsigned)_pwmPhCur.finalOnS, (unsigned)_pwmPhCur.lenS, (unsigned)_pwmPhCur.ignited,
             _pwmPhCur.ignited ? (int)_pwmPhCur.ignitionDelayS : -1, (unsigned)_pwmPhCur.flameOnS,
             reason == SAT_PWM_PHASE_END_OFF ? "off" : "cut");
}

static void satPwmPhaseOpen(uint32_t onTimeMs, bool lit, uint32_t nowMs)
{
  satPwmPhaseClose(SAT_PWM_PHASE_END_CUT, onTimeMs, nowMs);   // a phase still open ends here (no ON->OFF edge seen)
  _pwmPhCur = {};
  _pwmPhCur.startMs        = nowMs;
  _pwmPhCur.cmdOnS         = satPwmPhaseSec(onTimeMs);
  _pwmPhCur.ignitionDelayS = SAT_PWM_NO_IGNITION;
  _pwmPhFlameMs = 0;
  _pwmPhOpen    = true;
  _pwmPhLastLit = lit;
  _pwmPhLastMs  = nowMs;
  if (lit) { _pwmPhCur.ignited = 1; _pwmPhCur.ignitionDelayS = 0; }   // the burner was already lit at the ON start
}
// --- TASK-1880 end

static void satPwmNarrateEdge(bool on, uint32_t onTimeMs, uint32_t offTimeMs)
{
  const unsigned long onSec = (unsigned long)((onTimeMs + 500UL) / 1000UL);
  const unsigned long offSec = (unsigned long)((offTimeMs + 500UL) / 1000UL);
  const double duty = (double)state.sat.fPwmDutyCycle;
  if (on) satNarratef_P(PSTR("PWM ON: pwm_on=%lu s pwm_off=%lu s duty=%.2f"), onSec, offSec, duty);
  else    satNarratef_P(PSTR("PWM OFF: pwm_on=%lu s pwm_off=%lu s duty=%.2f"), onSec, offSec, duty);
}

static void satPwmBeginOn(bool flame, float boilerTemp, uint32_t onTimeMs, uint32_t offTimeMs)
{
  satPwmNarrateEdge(true, onTimeMs, offTimeMs);
  state.sat.bPwmFlameRequested = true;
  _pwm_lastUpdateMs = millis();
  satPwmPhaseOpen(onTimeMs, flame && !state.sat.bDhwActive, _pwm_lastUpdateMs);   // TASK-1880 telemetry: per segment, from the real start
  _pwm_lastOnFlowTemp = 0.0f;   // entries 444, 499: a new ON phase has no stored flow yet; a draw before its first tick leaves the live flow for its OFF phase
  // Entry 398: an ON phase that starts during a band stop (CH held at 0) does not count toward the hourly start limit.
  _pwm_onUncounted = _sat_tolBandOff;
  // Entry 428: with the flame burning, only the first PWM ON start of that flame counts (a re-entry inside a burn does not).
  if (!_pwm_onUncounted && satCycleCountPwmStartThisFlame(flame)) satCycleRecordPwmStart();
  if (flame) {
    _pwm_waitingForFlame = false;
    _pwm_flameOnMs = _pwm_lastUpdateMs;
    _pwm_effectiveBoilerTemp = boilerTemp;
  } else {
    _pwm_waitingForFlame = true;
    _pwm_flameOnMs = 0;                   // no ignition yet in this ON phase (pwm.py:164)
  }
}

// ADR-343 (entries 197, 479, 650): the minimum CH burn in ms. It is one figure for the PWM ON phase hold and for the tolerance-band
// stop, so the two cannot drift apart: the larger of satGetMinOnTimeSec() and PWM_HEATER_STARTUP_MS, that is 600 s for a heat pump
// and 180 s for a gas boiler, a hybrid and the AUTO source (satGetEffectiveHeatingSource() maps AUTO to the gas boiler).
static uint32_t satMinBurnMs()
{
  const uint32_t minOnMs = satGetMinOnTimeSec() * 1000UL;
  return (minOnMs > PWM_HEATER_STARTUP_MS) ? minOnMs : PWM_HEATER_STARTUP_MS;
}

// TASK-1887 (entry 376, ADR-250, ADR-343): once an ON phase has lit, a tolerance-band stop does not end it before the minimum burn
// (satMinBurnMs()) of flame since its ignition (the cold cutoff does not read this helper: TASK-3151.4; its own wait for a heat pump
// and a hybrid is satColdCutHoldStep(), ADR-350). True while PWM runs an ON phase whose flame burns, without hot water, and the ignition
// anchor _pwm_flameOnMs is younger than the minimum burn, or is not set yet but the schedule sets it on this tick (first ignition, or a first
// flame after the ignition wait timed out; satPwmSchedule()). A dark flame, hot water or an unlit phase
// give false, so the band acts at once. The other stop paths (cold cutoff, fault, DHW, SAT off, safety, valves, summer) never read this.
static bool satPwmColdCutWaitsForMinBurn()
{
  if (state.sat.eControlMode != SAT_MODE_PWM || !state.sat.bPwmFlameRequested) return false;
  if (!satIsFlameOn() || state.sat.bDhwActive) return false;
  if (_pwm_flameOnMs == 0) return true;   // no anchor yet: the schedule sets it on this tick (first ignition, or a first flame after the wait timed out)
  return (millis() - _pwm_flameOnMs) < satMinBurnMs();
}

// TASK-1887 (entries 275, 376, 650; Q-BAND5 A): a tolerance-band stop waits until the running CH burn has lasted the minimum burn
// (satMinBurnMs(): 600 s for a heat pump, 180 s for every other source). In PWM the minimum burn of the ON phase
// (satPwmColdCutWaitsForMinBurn(), entry 376's "the same minimum as a PWM ON phase"); in continuous mode a lit CH flame (no hot water)
// younger than that since its flame-on edge (entry 376). The wait guards the stop edge only: while a band pause is already running
// (_sat_tolBandOff, the result of the previous tick) a young flame never ends it.
static bool satBandWaitsForMinBurn()
{
  if (_sat_tolBandOff) return false;
  if (state.sat.eControlMode == SAT_MODE_PWM) return satPwmColdCutWaitsForMinBurn();
  if (!satIsFlameOn() || state.sat.bDhwActive) return false;
  return (uint32_t)(millis() - satCycleGetFlameOnStartMs()) < satMinBurnMs();
}

// ADR-350 (TASK-3502): a start, a resume or a hot-water draw. The cutoff counts as applied: a latch that is set on the next tick that
// reaches it acts at once (entries 686, 688), and a running wait ends.
static void satColdCutNoteApplied()
{
  _sat_coldCutApplied = true;
  _sat_coldCutHeld = false;
}

// ADR-350 (TASK-3502): called once per control tick, right after the cold cutoff latch. True while the effects of a latched cutoff are
// held. A wait arms only on the tick the latch sets after a tick that saw it clear (the stop edge), for a heat pump or a hybrid
// (sourceWaits, read at that edge only; entries 667, 684). It holds only while the last CH sent is 1, so the hold never raises CH from
// 0 to 1 after a fault stop, closed valves or the summer simmer, also when one of them interrupts a running wait (anything that
// sends CH 0 during the wait ends it). It holds while the flame burns, without hot water, and the flame is
// younger than satMinBurnMs() since the flame-on edge of the cycle tracker, in PWM and in continuous mode alike (entry 683): that
// clock does not depend on the PWM schedule, which is skipped while the latch is set. A dark flame or a draw ends it at once (entry
// 686, our advice under the 24 hour rule). No PWM ON-phase condition: no host case goes red without it (Robert, entry 691).
static bool satColdCutHoldStep(bool latched, bool sourceWaits, float requested)
{
  if (!latched) {
    _sat_coldCutApplied = false;
    _sat_coldCutHeld = false;
    return false;
  }
  const bool arming = !_sat_coldCutHeld;
  if (arming) {
    if (_sat_coldCutApplied) return false;
    if (!sourceWaits) { _sat_coldCutApplied = true; return false; }
  }
  // The last CH sent is read on every tick of the wait, not only when it arms: a fault stop, closed valves or the summer simmer that
  // sent CH 0 during a running wait return before this helper, and the next tick here must not raise CH again.
  const uint32_t burnMs = (uint32_t)(millis() - satCycleGetFlameOnStartMs());
  if (!satOwnChOn() || !satIsFlameOn() || state.sat.bDhwActive || burnMs >= satMinBurnMs()) {
    satColdCutNoteApplied();
    return false;
  }
  if (arming) {
    _sat_coldCutHeld = true;
    satNarratef_P(PSTR("Heating off waits for the %lu s minimum burn: requested %.1f is at or below the cold setpoint %.1f"),
                  (unsigned long)(satMinBurnMs() / 1000UL), requested, satGetColdSetpoint());
  }
  return true;
}

// ON->OFF (pwm.py:205-209): the ignition anchor goes with the phase and the off wait is timed from this edge
// (_last_update, pwm.py:208), whatever the boiler flame did before or since (entries 91, 92).
// TASK-1887 (entry 398 + our reading, TASK-1887 notes): an ON phase that began during a tolerance-band stop is not in the hourly
// start count; once CH is allowed again (bandOff false) while that phase still runs, it is counted once.
static void satPwmCountOnWhenChAllowed(bool bandOff)
{
  if (bandOff || !_pwm_onUncounted || !state.sat.bPwmFlameRequested) return;
  _pwm_onUncounted = false;
  if (satCycleCountPwmStartThisFlame(satIsFlameOn())) satCycleRecordPwmStart();   // entry 428: once per flame
}

static void satPwmEndOn(uint32_t onTimeMs, uint32_t offTimeMs)
{
  satPwmNarrateEdge(false, onTimeMs, offTimeMs);
  satPwmPhaseClose(SAT_PWM_PHASE_END_OFF, onTimeMs, millis());   // TASK-1880 telemetry
  state.sat.bPwmFlameRequested = false;
  _pwm_flameOffHoldSetpoint = 0.0f;
  _pwm_flameOnMs = 0;
  _pwm_onUncounted = false;
  _pwm_lastUpdateMs = millis();
}

// PWM schedule: duty cycle and the ON/OFF phase state machine. It only moves state
// (bPwmFlameRequested, ignition wait, durations); satApplyPWM() derives the control setpoint from it.
static void satPwmSchedule(float pidOutput)
{
  if (_pwm_paused) return;   // TASK-3255: the schedule does not run while PWM is paused
  // --- Duty cycle, thermo-nova pwm.py:229-239: (setpoint - base) / (BT - base) ---
  // BT is the filtered boiler (flow) temperature, seeded from the live flow at the first flame
  // (pwm.py:130-131), at an ON start with the flame already burning (pwm.py:164-167) and at the
  // first ignition of an ON phase (pwm.py:189-191) and filtered for the start-up window after that
  // flame-on (pwm.py:148-149). TASK-2993 (entries 437, 444): after that window an ON-phase tick uses the live flow, an OFF-phase tick the flow of the last ON tick. A relight inside
  // the same ON phase keeps BT and does not reopen the window (pwm.py:145-146, 206). Before any
  // seed the live flow is used (pwm.py:232). The floor base + 1 exists only against a division by
  // zero or a negative value (pwm.py:235; Sergeant D, docs/sat/sergeant-d-corrections.md entry 1).
  // `_pwm_flameOnMs == 0` means "no ignition in this ON phase" (thermo-nova `_flame_on_at is None`).
  float baseOffset = satGetBaseOffset();
  bool flame = satIsFlameOn();
  float boilerTemp = satGetFlowTemp();
  if (boilerTemp <= 0.0f) {
    // No flow temperature (MsgID 25 not seen yet, or never): thermo-nova sets PWM to IDLE and the
    // control mode reads as continuous (pwm.py:122-128, heating_control.py:149-150). Same here:
    // idle PWM state, no duty; satApplyPWM() then sends the continuous setpoint. The status stays IDLE
    // (pwm.py:123), so a pending PWM entry still skips the off wait once the flow arrives (entry 43).
    const bool entryKept = _pwm_entryPending;
    satPwmReset();
    _pwm_entryPending = entryKept;
    state.sat.fPwmDutyCycle = 0.0f;
    return;
  }
  // Past the flow check the step leaves IDLE: it starts an ON phase or turns IDLE into OFF
  // (pwm.py:154-180). The one exception, the hour-limit return below, restores the old value.
  const bool wasIdle = _pwm_idle;
  _pwm_idle = false;
  _pwm_atMaxDuty = false;   // TASK-1581: set again in the range 5 branch below
  _pwm_mmRelease = false;   // TASK-2992: idem
  // First step after PWM was entered (thermo-nova IDLE): it may start ON without the off wait (pwm.py:155).
  // Consumed here; only the hour-limit return below gives it back, as that return keeps IDLE (pwm.py:156-158).
  const bool entry = _pwm_entryPending;
  _pwm_entryPending = false;
  if (_pwm_effectiveBoilerTemp <= 0.0f && flame) _pwm_effectiveBoilerTemp = boilerTemp;
  // TASK-2993 (entry 437): the live flow, or the start-up EMA inside the 30 s window after this ON phase's ignition.
  const bool btFiltered = flame && !_pwm_waitingForFlame && _pwm_flameOnMs != 0 &&
                          (uint32_t)(millis() - _pwm_flameOnMs) <= SAT_PWM_BT_FILTER_MS + SAT_PWM_BT_FILTER_SLACK_MS && _pwm_effectiveBoilerTemp > 0.0f;
  float effectiveTemp = btFiltered ? _pwm_effectiveBoilerTemp : boilerTemp;
  // Entry 444 (Sergeant D, Q-438b B): the live flow counts only in the ON phase. In the OFF phase the duty uses the flow of the
  // last ON tick with the current request, so a cooling flow does not shorten the pause. Before any ON tick the live flow is used.
  // TASK-3151.4 (Robert 2026-11-28, ADR-305): no hot-water exception. Entry 499 (the stored flow stays the one of the last tick
  // before a draw) is replaced: the OFF phase uses the flow of the last ON tick, whatever a draw did to it.
  // thermo-nova (7beaaf5) cannot be moved by a late draw: its held temperature changes by EMA only while the flame is younger than the update
  // window (pwm.py:144-149) and the duty reads that held value (pwm.py:229-239); ours follows the live flow in ON (entries 437, 444).
  if (state.sat.bPwmFlameRequested) {
    _pwm_lastOnFlowTemp = effectiveTemp;
  } else if (_pwm_lastOnFlowTemp > 0.0f) effectiveTemp = _pwm_lastOnFlowTemp;
  if (effectiveTemp < baseOffset + 1.0f) effectiveTemp = baseOffset + 1.0f;

  float duty = (pidOutput - baseOffset) / (effectiveTemp - baseOffset);
  const float dutyRaw = duty;   // TASK-2992 (entries 436/440): before the [0, 1] cap, for the MM=T release below
  if (duty < 0.0f) duty = 0.0f;
  if (duty > 1.0f) duty = 1.0f;
  state.sat.fPwmDutyCycle = duty;

  // --- Time thresholds from heating system ---
  uint32_t minOnMs   = satGetMinOnTimeSec() * 1000UL;  // 180 s for a gas boiler and a hybrid (pwm.py:53), 600 s for a heat pump (entry 197)
  uint32_t upperMs   = satGetPwmPeriodSec() * 1000UL;  // period (pwm.py:54): e.g. 900 s at 4 cycles/hr, 1800/2400 s heat pump
  uint32_t maxMs     = upperMs * 2;                      // Max cycle time (pwm.py:55)

  // A first flame that appears after the ignition wait timed out still anchors the start-up window
  // (pwm.py:144-146 `_flame_on_at is None`); it does not move _last_update.
  if (flame && state.sat.bPwmFlameRequested && !_pwm_waitingForFlame && _pwm_flameOnMs == 0) {
    _pwm_flameOnMs = millis();
  }

  // --- Effective temperature: EMA 0.3/0.7 for SAT_PWM_BT_FILTER_MS (30 s, entries 437/438; thermo-nova and entry 1 as resolved
  // on 2026-10-22: 180 s, pwm.py:148-149) after flame-on. After the window the ON phase uses the live flow (above, entry 444).
  if (flame && !_pwm_waitingForFlame && _pwm_flameOnMs != 0) {
    uint32_t sinceFlamOn = millis() - _pwm_flameOnMs;
    if (sinceFlamOn <= SAT_PWM_BT_FILTER_MS + SAT_PWM_BT_FILTER_SLACK_MS) {   // <= as thermo-nova pwm.py:148: at the 30 s control tick the tick 30 s after the ignition is inside
      _pwm_effectiveBoilerTemp = 0.3f * boilerTemp + 0.7f * _pwm_effectiveBoilerTemp;
    }
  }

  // --- Flame sync (pwm.py:186-193): the first ignition of this ON phase moves _last_update and the
  // start-up window to now and reseeds BT from the live flow. A relight after a mid-phase flame-out
  // keeps all of it (pwm.py:144-146): there is no second wait ---
  bool syncedNow = false;
  if (flame && _pwm_waitingForFlame) {
    _pwm_waitingForFlame = false;
    _pwm_lastUpdateMs = millis();
    _pwm_flameOnMs = _pwm_lastUpdateMs;
    _pwm_effectiveBoilerTemp = boilerTemp;
    syncedNow = true;
  }

  // --- Duty cycle thresholds derived from cycles_per_hour (per SAT Python pwm.py) ---
  float dutyLower = (float)minOnMs / (float)upperMs;   // e.g. 180/900 = 0.20 at 4cph
  float dutyUpper = 1.0f - dutyLower;                  // e.g. 0.80
  float dutyMin   = dutyLower / 2.0f;                  // e.g. 0.10
  float dutyMax   = 1.0f - dutyMin;                    // e.g. 0.90

  // --- 5-range duty cycle mapper (SAT Python parity) ---
  uint32_t onTimeMs, offTimeMs;

  if (duty >= dutyMax) {
    // TASK-1581 (entry 242): MM=T while the duty stays here, whatever the phase. TASK-2992 (Sergeant D entries 436/440): only
    // when the raw duty is above 1.03, i.e. the request is clearly above what the flow delivers; range 5 itself (continuous ON,
    // off time 0) still starts at dutyMax.
    _pwm_atMaxDuty = true;
    _pwm_mmRelease = dutyRaw > SAT_PWM_MM_RELEASE_DUTY;
    // Range 5: Over-max - continuous ON (no CS startup sequence needed). Its OFF->ON start is a normal ON
    // start (pwm.py:160-167 with off_time 0, pwm.py:296-301): counted (entry 59) and anchored, so a later
    // drop into ranges 1-4 times the ON phase from this start, not from an older flame-on. It is not held
    // back by the hourly limit.
    if (!state.sat.bPwmFlameRequested) {
      if (!wasIdle && !entry && (millis() - _pwm_lastUpdateMs) < satGetMinOffTimeSec() * 1000UL) {
        // Heat pump: at least 600 s off after an ON phase ended, also when the duty asks for continuous ON
        // (TASK-1542, entry 198). The OFF anchor _pwm_lastUpdateMs is the ON->OFF switch (satPwmEndOn).
      } else {
        satPwmBeginOn(flame, boilerTemp, maxMs, 0);
      }
    }
    _pwm_lastOffTimeMs = 0;   // off_time==0: duty wants continuous ON (saturation signal)
    _pwm_lastOnTimeMs  = maxMs; // continuous ON: report the full period as on-time (TASK-891.4)
    return;
  } else if (duty < dutyMin) {
    // Range 1: Ultra-low - keep off or let existing flame finish min-on
    if (flame && !state.sat.bDhwActive) {
      // Flame already on: run minimum on-time, then long off
      onTimeMs  = minOnMs;
      offTimeMs = maxMs - minOnMs;
    } else {
      // No flame: stay off entirely
      onTimeMs  = 0;
      offTimeMs = maxMs;
    }
  } else if (duty <= dutyLower) {
    // Range 2: Low - on=min, off scaled by duty
    onTimeMs  = minOnMs;
    offTimeMs = (uint32_t)((float)minOnMs * (1.0f - duty) / duty);
    if (offTimeMs > maxMs - minOnMs) offTimeMs = maxMs - minOnMs;
  } else if (duty <= dutyUpper) {
    // Range 3: Mid - proportional split
    onTimeMs  = (uint32_t)(duty * (float)upperMs);
    offTimeMs = upperMs - onTimeMs;
    if (onTimeMs < minOnMs) onTimeMs = minOnMs;
  } else {
    // Range 4: High - on=min/(1-d)-min, off=min (SAT Python formula)
    onTimeMs  = (uint32_t)((float)minOnMs / (1.0f - duty)) - minOnMs;
    offTimeMs = minOnMs;
    if (onTimeMs < minOnMs) onTimeMs = minOnMs;
  }
  _pwm_lastOffTimeMs = offTimeMs;   // record for the off_time==0 saturation guard (Python pwm off_time)
  _pwm_lastOnTimeMs  = onTimeMs;    // record for the cycle-classifier SHORT threshold (Python pwm on_time, TASK-891.4)

  SATDebugTf(PSTR("SAT PWM: pwm_on=%lu s pwm_off=%lu s duty=%.2f %s\r\n"), (unsigned long)((onTimeMs + 500UL) / 1000UL),
             (unsigned long)((offTimeMs + 500UL) / 1000UL), (double)duty, state.sat.bPwmFlameRequested ? "ON" : "OFF");

  // --- PWM state machine (ON/OFF phase) ---
  // Both phases count from the one anchor _pwm_lastUpdateMs (thermo-nova _last_update).
  const uint32_t elapsedMs = millis() - _pwm_lastUpdateMs;
  if (state.sat.bPwmFlameRequested) {
    // ON phase (pwm.py:182-209)
    if (syncedNow) return;                 // synced to the ignition this step (pwm.py:187-193)
    if (_pwm_waitingForFlame) {
      // Waiting for ignition: the phase stays up to PWM_IGNITION_WAIT_MS 600 s from its start, then the timer runs anyway; no abort
      // (7beaaf5 pwm.py:194-199 with 180 s; 5.1.0 pwm.py:262-267 with PWM_IGNITION_TIMEOUT_SECONDS 600; entry 80, Q35 A, entry 496).
      if (elapsedMs < PWM_IGNITION_WAIT_MS) return;
      _pwm_waitingForFlame = false;
      SATDebugTln(F("SAT PWM: no flame within 600s, starting the ON timer anyway"));
    }
    // Minimum flame-on hold from the first flame of the phase: 180 s (pwm.py:201-203), 600 s for a heat pump (entry 197)
    const uint32_t minBurnMs = satMinBurnMs();   // one figure with the band wait (ADR-343)
    if (_pwm_flameOnMs != 0 && (millis() - _pwm_flameOnMs) < minBurnMs) return;
    if (elapsedMs >= onTimeMs) {
      // ON time expired: switch to OFF (pwm.py:205-209)
      satPwmEndOn(onTimeMs, offTimeMs);
      return;
    }
  } else {
    // OFF phase: clear hold setpoint, wait for the off duration from the ON->OFF switch, then restart
    // (pwm.py:154-155). The boiler's own flame-off (hot water included) does not move the anchor (entries 91, 92).
    _pwm_flameOffHoldSetpoint = 0.0f;
    // Entry 43 (TASK-1369): the first phase after PWM is entered is ON at once, as thermo-nova starts ON from
    // IDLE without the off wait, when the ON time is at least HEATER_STARTUP_TIMEFRAME 180 s (pwm.py:154-155,
    // const.py:18). Otherwise this step falls back to the OFF wait (pwm.py:179-180).
    const bool entryOn = entry && onTimeMs >= minOnMs;
    // The ON time must also reach HEATER_STARTUP_TIMEFRAME 180 s (pwm.py:155; Q38, TASK-1383).
    if (onTimeMs >= minOnMs && (entryOn || elapsedMs >= offTimeMs)) {
      // Per-hour start limit (Task #203, entry 59): suppress a new ON phase once the rolling hour holds
      // cycles-per-hour PWM starts. Sergeant D entry 89 (Q48 A): the ON phase at PWM
      // entry with the burner already burning counts but is never blocked, so the burner is not cut.
      static bool _hourLimitLogged = false;
      if (!(entryOn && flame) && satCycleIsHourLimitReached()) {
        // Stay in OFF until the oldest timestamp leaves the 60-minute window.
        // Log once per suppression event (guard against log spam via a latch).
        if (!_hourLimitLogged) {
          SATDebugTf(PSTR("SAT PWM: cycle limit %u/hr reached, suppressing new cycle\r\n"),
                  (unsigned)satGetMaxCyclesPerHour());
          _hourLimitLogged = true;
        }
        _pwm_idle = wasIdle;   // pwm.py:156-158: the max-cycles return leaves the status unchanged
        _pwm_entryPending = entryOn; // still IDLE only when the ON time passed :155; then the start once the limit clears skips the off wait (pwm.py:155-158)
        return;
      }
      _hourLimitLogged = false;  // reset latch when limit clears
      satPwmBeginOn(flame, boilerTemp, onTimeMs, offTimeMs);   // counted here, lit or not; a flame edge never counts (pwm.py:160; entries 90, 95, 101)
    }
  }
}

// PWM control setpoint, gated like thermo-nova _compute_pwm_control_setpoint (heating_control.py:385), with one deliberate
// deviation: the OFF phase (and IDLE, which is not ON) sends 10 whenever there is no DHW and the requested setpoint is above the
// cold setpoint, also with overshoot protection off (Sergeant D entry 230, QD-4 B); thermo-nova does that only with the option on.
// With DHW or a requested setpoint at or below the cold setpoint there is no override and CS keeps its previous control setpoint
// (the requested setpoint, which already includes the solar offset, when there is no heating CS to keep, so CH can still start).
// Without overshoot protection the ON phase has no override either: it keeps the previous control setpoint.
// Override on (protection on), ON phase (also duty range 5, status ON in thermo-nova):
//  - flame off -> return + offset (the hold, kept for fModSupDelay after ignition),
//  - flame on, no hold recorded and fModSupDelay not yet passed since the real flame-on time ->
//    pending, the previous control setpoint stays,
//  - after fModSupDelay -> flow - fModSupOffset (refreshed every 3 s by satPwmSuppressionRefresh()).
// True when satApplyPWM() returns its PWM ON/OFF setpoint, false when it returns prevCS or the
// continuous setpoint. Mirrors the early returns of satApplyPWM() exactly (TASK-1316, CH rule).
// The OFF phase drives it whatever overshoot protection is (Sergeant D entry 230, QD-4 B); the ON phase only with protection on.
static bool satPwmDrivesSetpoint(float pidOutput)
{
  return satGetFlowTemp() > 0.0f && !state.sat.bDhwActive && pidOutput > satColdThreshold()
         && (settings.sat.bOvershootProtection || !state.sat.bPwmFlameRequested);
}

// scheduleDone: the control tick runs satPwmSchedule() and the PWM exits itself, before this setpoint step (thermo-nova order,
// entry 134), and passes true. The default runs the schedule here, for callers that want both steps in one call.
static float satApplyPWM(float pidOutput, bool scheduleDone = false)
{
  state.sat.bModSuppressed = false;   // true only on the last return below: the PWM ON phase that suppresses modulation (entry 267, Q-TW-2)
  _sat_carryUnfloored = 0.0f;         // TASK-3269: set again by satPreFlameCarryFloor() when it lifts a value
  const float prevCS = (_sat_lastControlCS > SAT_MIN_SETPOINT) ? _sat_lastControlCS : pidOutput;
  if (!scheduleDone) satPwmSchedule(pidOutput);
  if (satGetFlowTemp() <= 0.0f) {
    const float contCS = satApplyContinuous(pidOutput, _sat_lastControlCS);   // PWM idle without a flow temperature (heating_control.py:149-150)
    // TASK-3269 (entry 672): before the flame, with heating wanted and no hot water, the same pre-flame floor as the hold paths
    if (!state.sat.bDhwActive && pidOutput > satColdThreshold() && !satIsFlameOn()) return satPreFlameCarryFloor(contCS, satGetMaxSetpoint());
    return contCS;
  }
  if (state.sat.bDhwActive || pidOutput <= satColdThreshold()) {
    return prevCS;
  }
  if (!state.sat.bPwmFlameRequested) {
    _pwm_flameOffHoldSetpoint = 0.0f;
    return SAT_MIN_SETPOINT;                                      // OFF phase: no relight, also without overshoot protection (entry 230)
  }
  // Without overshoot protection the ON phase has no override (no ignition hold, no suppression): it keeps the previous CS, as
  // thermo-nova does (heating_control.py:385). After an OFF phase prevCS is the requested setpoint (the 10 is not kept).
  // TASK-3269 (entry 672): before the flame lights this keep-the-previous-CS branch gets the pre-flame floor too; after flame-on it keeps prevCS.
  if (!settings.sat.bOvershootProtection) return satIsFlameOn() ? prevCS : satPreFlameCarryFloor(prevCS, satGetMaxSetpoint());
  const float maxSetpoint = satGetMaxSetpoint();
  if (!satIsFlameOn()) {                                          // waiting for ignition (also the ON-start tick)
    // No-return start-up window (TASK-1412.12, entry 263): the return temperature is not known yet (no MsgID 28 answer this boot, no
    // board reading) and the boiler does not count as a no-return boiler yet (satNoReturnTemp(): 5 minutes, or a confirmed
    // Unknown-DataID). The hold keeps the previous CS, as thermo-nova (heating_control.py:392-395: no return temperature, return).
    // TASK-3563 (entries 680 and 681, ADR-359): the flame is off here, so the previous CS is lifted to the pre-flame floor when it lies below it (entry 263 otherwise intact).
    if (satGetReturnTemp() <= 0.0f && !satNoReturnTemp()) return satPreFlameCarryFloor(prevCS, satGetMaxSetpoint());
    _pwm_flameOffHoldSetpoint = satPwmFlameOffHold(maxSetpoint);
    return satMinStartFloor(_pwm_flameOffHoldSetpoint, maxSetpoint);   // TASK-3269: pre-flame floor; the stored hold stays unfloored
  }
  if (!satPwmHoldElapsed()) {                                     // flame lit, inside the fModSupDelay hold
    if (_pwm_flameOffHoldSetpoint <= 0.0f) return prevCS;
    // No return temperature: the hold follows the rising flow, as the start-up flood does (TASK-1371, entry 45), so a tick CS
    // never lowers the flood's value to the one stored before ignition.
    return satNoReturnTemp() ? satPwmFlameOffHold(maxSetpoint) : _pwm_flameOffHoldSetpoint;
  }
  _pwm_flameOffHoldSetpoint = 0.0f;
  state.sat.bModSuppressed = true;    // ON phase, protection on, flame lit, hold elapsed: CS = flow - fModSupOffset (refreshed every 3 s)
  return satPwmSuppressionSetpoint(maxSetpoint);
}

// 3 s refresh of the suppression CS during the PWM ON phase after the hold (OpenTherm application
// text 2.1.1.2.5: CS = actual boiler temperature, or 1 K lower, updated every 2-3 s). Same formula and
// same change-checked CS helper, so it cannot fight the control tick or the 30 s repeat (both read fLastSentCS).
static void satPwmSuppressionRefresh()
{
  if (!DUE(timerSATSuppress)) return;
  if (!satIsEnabled() || !state.sat.bActive || state.sat.bSafetyTripped) return;
  if (satFrostLifts()) return;          // the flame is the frost guard's (TASK-3780)
  if (state.sat.eControlMode != SAT_MODE_PWM || !state.sat.bPwmFlameRequested) return;
  // Hot water is read live (the bit below; the simulation's draw through bDhwActive): bDhwActive is only refreshed by the control tick
  // and stays set after a draw until the next one, which kept the refresh out after a relight (TASK-1371).
  if (!settings.sat.bOvershootProtection || (settings.sat.bSimulation && state.sat.bDhwActive)) return;
  if (OTcurrentSystemState.SlaveStatus & 0x05) return;          // fault flag / DHW active: the control tick skips these too
  if (!state.sat.bValvesOpen || (state.sat.bSummerActive && settings.sat.bSummerSimmer)) return;
  if (!satIsFlameOn() || !satPwmHoldElapsed()) return;
  // No fresh flow temperature: no override, the setpoint stays (thermo-nova heating_control.py:435-437). Without this the
  // suppression clamped to the minimum and sent CS=10 with CH still on, until the next tick idled PWM (TASK-1412.18.1).
  if (satGetFlowTemp() <= 0.0f) return;
  if (_sat_requestedSetpoint <= satColdThreshold()) return;
  if (state.sat.fFinalSetpoint <= SAT_MIN_SETPOINT) return;       // last tick commanded heating off

  float cs = satPwmSuppressionSetpoint(satGetMaxSetpoint());
  float maxSetpoint = satEffectiveMaxSetpoint();
  if (cs > maxSetpoint) cs = maxSetpoint;
  _sat_lastControlCS = cs;                                        // the "previous CS" the next tick keeps
  state.sat.fFinalSetpoint = cs;                                  // before the command check: SAT simulation reads it too
  if (!hasOTCommandInterface()) return;
  satEnqueueIfChangedCS(cs);
}

// Start every PWM stint idle (thermo-nova pwm.reset()): clear the ON/OFF phase, the ignition wait and
// the hold. Called when the control mode changes and when SAT is disabled, so stale state of an earlier
// stint cannot drive the first ticks of the next one. The skip of the off wait at PWM entry is armed by
// satSetControlMode(), not here. The per-hour PWM start counter is kept (SATcycles.ino, TASK-1401).
void satPwmReset()
{
  satPwmPhaseClose(SAT_PWM_PHASE_END_CUT, _pwm_lastOnTimeMs, millis());   // TASK-1880 telemetry: an open ON phase was cut
  state.sat.bPwmFlameRequested = false;
  _pwm_onUncounted            = false;   // TASK-1887: a cut phase leaves nothing to count later
  _pwm_entryPending           = false;
  _pwm_paused                 = false;   // TASK-3255: a reset (mode change, SAT off) ends a pause
  _pwm_lastUpdateMs           = millis();   // pwm.reset(): _last_update = timestamp() (pwm.py:91)
  _pwm_waitingForFlame        = false;
  _pwm_flameOnMs              = 0;
  _pwm_flameOffHoldSetpoint   = 0.0f;
  _pwm_lastOffTimeMs          = 1;
  _pwm_effectiveBoilerTemp    = 0.0f;   // thermo-nova pwm.reset(): _effective_on_temperature = None (pwm.py:100)
  _pwm_lastOnFlowTemp         = 0.0f;   // TASK-2993 (entry 444)
  _pwm_idle                   = true;   // pwm.reset(): _status = PWMStatus.IDLE (pwm.py:92)
  _pwm_atMaxDuty              = false;  // TASK-1581
  _pwm_mmRelease              = false;  // TASK-2992
  state.sat.bModSuppressed    = false;  // no PWM stint, no suppression (entry 267)
  state.sat.iModSuppressionSinceMs = 0;
}

// Change the control mode; entering or leaving PWM resets the PWM state. Every mode change also clears the
// sustained-overshoot start, so no path (the control_mode command included) can carry a start from one
// continuous stint into the next. Firmware choice: thermo-nova has no mode command; it clears the start on
// the next update while PWM is enabled (heating_control.py:264-266).
// MsgID 3 plays no part in PWM (entries 392/393, ADR-251): there is no permission check.

static void satSetControlMode(SATControlMode m)
{
  if (m != state.sat.eControlMode) {
    // TASK-1521: every mode change in one place; the callers narrate their own reason
    SATDebugTf(PSTR("SATMODE from=%d to=%d\r\n"), (int)state.sat.eControlMode, (int)m);
    satPwmReset();
    satCycleSkipAutoSwitch();
    // thermo-nova runs pwm.update() in the same update() pass that enables PWM (heating_control.py:206-215),
    // so with a flow temperature the status leaves IDLE at once (pwm.py:154-180). The overshoot switch runs
    // before the mode step of its tick (entry 88), so the tick takes its first schedule step on the switch
    // tick; the flag is set here for the other mode changes (control_mode command), whose first step comes with
    // the next tick, and so that the cycle classifier never sees IDLE in between (classifier.py:28-29,
    // TASK-1387). Only the classifier reads the flag, so this does not change what the boiler is sent.
    if (m == SAT_MODE_PWM && satGetFlowTemp() > 0.0f) _pwm_idle = false;
    // Entry 43 (TASK-1369): the first schedule step in PWM starts ON without the off wait (pwm.py:154-155).
    _pwm_entryPending = (m == SAT_MODE_PWM);
  }
  state.sat.eControlMode = m;
}

// Heater state OFF (thermo-nova heating_control.py:66-72: requested setpoint <= COLD_SETPOINT, or the valves closed). The summer simmer
// path is a firmware feature without a thermo-nova counterpart and calls this too, as its heater state is OFF (TASK-1362). Sergeant D
// 2026-10-23, docs/sat/sergeant-d-corrections.md entry 12 (the guards, MINIMUM_SETPOINT and the maximum modulation of
// heating_control.py:229-234).
// TASK-3255 (entry 593 B, ADR-323, amends ADR-305): in PWM the mode STAYS PWM and the PWM is paused, as SAT 5.1.0 pwm.suspend()
// (heating_control.py:302, pwm.py:132-143): an ON phase becomes OFF with its anchor set to now, an OFF phase keeps its anchor, an idle PWM
// stays idle, the ignition wait and the flame hold are cleared. No satSetControlMode() and no _pwm_entryPending: when heating returns the
// normal schedule decides (off time since the anchor, per-hour limit, 180 s minimum ON). Called every tick while heating is off; only the
// first call changes the phase. While paused satPwmSaveStep() saves the flag as off (entry 594: a restart in a pause comes back continuous).
// In continuous mode nothing is paused: the PWM state is reset as before, a heating start runs in continuous (ADR-305). The sustained-overshoot
// re-enable (heating_control.py:280-304) is mirrored by satCycleCheckOvershootSwitch(); the second re-enable, on_cycle_end() after a
// continuous cycle classified OVERSHOOT (pwm.py:219-223), by satCycleApplyEndOfCycle() at flame off (TASK-1331).
static void satSavePwmEnabled(bool enabled);   // defined with the PWM flag below; the pause saves the flag itself (TASK-3260 L1)
static void satPwmPauseOnHeaterOff(bool handBack = false)
{
  // TASK-3311 (entry 604): the 10 C this heating-off tick writes into fFinalSetpoint is not a control error; the cycle tail leaves those
  // seconds out (SATcycles.ino _cycleTailSample()). Cleared by the first tick that writes a real control setpoint again.
  state.sat.bHeatingOff = true;
  if (state.sat.eControlMode == SAT_MODE_PWM) {
    if (!_pwm_paused) {
      _pwm_paused = true;
      satSavePwmEnabled(false);   // TASK-3260 L1: off in the same pass as the pause, not one pass later in satPwmSaveStep(): a gate between the two (OT link lost) cannot leave the flag at 1
      if (state.sat.bPwmFlameRequested) {
        satPwmPhaseClose(SAT_PWM_PHASE_END_CUT, _pwm_lastOnTimeMs, millis());   // TASK-1880 telemetry: the ON phase ends here
        state.sat.bPwmFlameRequested = false;
        _pwm_lastUpdateMs = millis();   // pwm.py:132-143: an ON phase becomes OFF with the anchor at the suspend time
      }
      if (settings.sat.iAfterStop == 1) satNarrate_P(PSTR("PWM paused (heating stop), SAT starts in continuous after it"));   // TASK-3738 (ADR-374)
      else if (handBack) satNarrate_P(PSTR("PWM paused (boiler handed back), resumes after its off time"));   // TASK-3312 (ADR-338)
      else satNarrate_P(_pwm_entryPending ? PSTR("PWM paused (heating off), the first ON phase follows when heating is back")   // TASK-3260 L2: entered just before, no off wait yet
                                          : PSTR("PWM paused (heating off), resumes after its off time"));
    }
    _pwm_onUncounted          = false;
    _pwm_waitingForFlame      = false;
    _pwm_flameOnMs            = 0;
    _pwm_flameOffHoldSetpoint = 0.0f;
    _pwm_atMaxDuty            = false;
    _pwm_mmRelease            = false;
    state.sat.bModSuppressed  = false;
    state.sat.iModSuppressionSinceMs = 0;
  } else {
    satPwmReset();                            // continuous: phase, ignition wait, hold
  }
  satCycleResetSustainGuards();
  _sat_lastControlCS = SAT_MIN_SETPOINT;      // so a later PWM tick without an override cannot return a stale held CS
  state.sat.iCurrentModulation = settings.sat.iMaxRelModulation;   // heating_control.py:234
}

// The first control tick with heating on again ends the pause (the heater-off paths above and the valves and summer returns come before it).
// TASK-3738 (entry 697, ADR-374, experimental): the setting "After a heating stop" is read here, at the end of the pause, for every stop that
// paused PWM. 1 = continuous: the mode change ends the pause (satPwmReset()), the caller skips the PWM schedule and this same tick sends the
// continuous setpoint. The per-hour PWM start counter is kept.
static void satPwmResumeAfterHeaterOff()
{
  if (!_pwm_paused) return;
  if (settings.sat.iAfterStop == 1) {
    satSetControlMode(SAT_MODE_CONTINUOUS);
    satNarrate_P(PSTR("Heating on after a stop: SAT starts in continuous (setting After a heating stop)"));
    return;
  }
  _pwm_paused = false;
  satNarrate_P(_pwm_entryPending ? PSTR("PWM resumes (heating on), the first ON phase starts at once")   // TASK-3260 L2: the entry skips the off wait (pwm.py:154-155)
                                 : PSTR("PWM resumes (heating on), the next ON phase follows the off time"));
}

// Last PWM off-phase duration in ms (0 = saturation: duty calc wants continuous ON).
// Read by satCycleCheckPwmExits() for the off_time==0 saturation guard (Python pwm off_time).
uint32_t satPwmLastOffTimeMs() { return _pwm_lastOffTimeMs; }

// Last PWM on-phase duration in ms (Python pwm_state.on_time_seconds).
// Read by the cycle classifier's PWM SHORT_CYCLING threshold (TASK-891.4 AC#3).
uint32_t satPwmLastOnTimeMs() { return _pwm_lastOnTimeMs; }

// PWM status IDLE (thermo-nova PWMStatus.IDLE): no ON/OFF phase since the last reset or since the flow
// temperature went missing. The end-of-cycle classifier returns UNCERTAIN for an idle PWM cycle
// (cycles/classifier.py:28-29, TASK-1387).
bool satPwmIsIdle() { return _pwm_idle; }

// Start-up flood for a boiler without a return temperature (TASK-1371, Sergeant D entries 45, 142, 149, 151). From every CH flame
// off->on in a PWM ON phase (the relight after a hot-water draw included), for fModSupDelay (20 s), one command per second:
// CS = the flame-off hold (flow + fFlameOffOffset, clamped to [cold setpoint, effective max]) at t = 0, 2, 4 ... and PM=25 (flow
// temperature, MsgID 25) at t = 1, 3, 5 ... After that the suppression CS = flow - fModSupOffset (satPwmSuppressionSetpoint()) takes over.
// The CS goes through satSendCS(), so the cache the 30 s satCmdResend() repeats always holds the last flood CS (never a stale tick value)
// and the 3 s suppression refresh only starts after the same delay. PM=25 is skipped while another PM= is pending (the boot chain, a
// user PM=): a PIC keeps one priority message and a second PM= would replace it.
static bool     _flood_active   = false;
static uint32_t _flood_startMs  = 0;
static int16_t  _flood_lastStep = -1;
bool satNoReturnFloodActive() { return _flood_active; }   // TASK-3774: OT-Direct sends twice as fast meanwhile

// Same gates as the 3 s suppression refresh, except the hot-water check: the relight after a draw can come before the control tick
// clears bDhwActive, so only the live boiler bits (fault, DHW active) count.
static bool satNoReturnFloodAllowed()
{
  if (!satIsEnabled() || !state.sat.bActive || state.sat.bSafetyTripped || satFrostLifts()) return false;
  // TASK-1942 (entry 348, open point 1 read as yes): a CH start in continuous mode floods too
  if (!((state.sat.eControlMode == SAT_MODE_PWM && state.sat.bPwmFlameRequested) ||
        state.sat.eControlMode == SAT_MODE_CONTINUOUS)) return false;
  if (!settings.sat.bOvershootProtection || (OTcurrentSystemState.SlaveStatus & 0x05)) return false;
  if (!state.sat.bValvesOpen || (state.sat.bSummerActive && settings.sat.bSummerSimmer)) return false;
  if (_sat_requestedSetpoint <= satColdThreshold() || state.sat.fFinalSetpoint <= SAT_MIN_SETPOINT) return false;
  return satGetFlowTemp() > 0.0f && hasOTCommandInterface();
}

// Flame edge from the control loop (after satCycleOnFlameChange()). dhwFlame: the boiler DHW-active bit is set, so the flame is a
// hot-water flame and no CH ignition.
static void satNoReturnFloodOnFlameEdge(bool flame, bool dhwFlame)
{
  _flood_active = false;
  if (!flame || dhwFlame || !satNoReturnTemp() || !satNoReturnFloodAllowed()) return;
  if (state.sat.eControlMode == SAT_MODE_CONTINUOUS && !_sat_flameOffSeen) return;   // TASK-1942: no ignition, SAT came on mid-burn
  _flood_active   = true;
  _flood_startMs  = millis();
  _flood_lastStep = -1;
  SATDebugTln(F("SAT: start-up flood (no return temperature): CS/PM=25 for the suppression delay"));
}

static void satNoReturnFloodStep()
{
  if (!_flood_active) return;
  const uint32_t sinceMs = millis() - _flood_startMs;
  if (!satIsFlameOn() || !satNoReturnFloodAllowed()) {
    _flood_active = false;
    return;
  }
  if (sinceMs >= (uint32_t)(settings.sat.fModSupDelay * 1000.0f)) {
    // Hand over to the suppression at once: one CS = flow - fModSupOffset through satSendCS(), so the cache the 30 s repeat repeats
    // holds the suppression value and never the last flood value (the flood re-armed the resend after a hot-water tick had
    // disarmed it, and the 3 s refresh stays out as long as the live DHW bit is set).
    // TASK-1942: in continuous mode the start sequence goes on with the follow of satContinuousSetpoint() (entries 344, 347, 348)
    float cs = (state.sat.eControlMode == SAT_MODE_CONTINUOUS)
               ? satContinuousSetpoint(_sat_requestedSetpoint, _sat_lastControlCS)
               : satPwmSuppressionSetpoint(satGetMaxSetpoint());
    const float maxSetpoint = satEffectiveMaxSetpoint();
    if (cs > maxSetpoint) cs = maxSetpoint;
    _pwm_flameOffHoldSetpoint = 0.0f;
    _sat_lastControlCS        = cs;
    state.sat.fFinalSetpoint  = cs;
    satSendCS(cs, true);   // TASK-1924: the flood keeps its own cadence
    _flood_active = false;
    return;
  }
  const int16_t step = (int16_t)(sinceMs / 1000UL);
  if (step == _flood_lastStep) return;
  _flood_lastStep = step;
  if ((step & 1) == 0) {
    const float cs = satPwmFlameOffHold(satEffectiveMaxSetpoint());
    _pwm_flameOffHoldSetpoint = cs;
    if (state.sat.eControlMode == SAT_MODE_CONTINUOUS) _sat_contFlameOffHold = cs;   // TASK-1942: the tick in the hold keeps it
    _sat_lastControlCS        = cs;            // the "previous CS" the next tick keeps
    state.sat.fFinalSetpoint  = cs;
    satSendCS(cs, true);                       // TASK-1924: every 2 s, also unchanged (entries 45, 142)
  } else if (!pmChainBusy()) {
    addCommandToQueue("PM=25", 5, false, 0, true);
  }
}

// MI=500 to the PIC, once per boot (Sergeant D entries 45, 141): for the manufacturer quirk (Ideal, Intergas, Nefit) at once, for a
// boiler without a return temperature only after satNoReturnTemp() has been true for SAT_NO_RETURN_MI_MS without a break, and only on
// a PIC board (never on OT-Direct, entry 141). Checked every pass, because both facts arrive after boot (MsgID 3 gives the
// manufacturer, MsgID 28 the Unknown-DataID verdict). No MI=1000 when SAT turns off: the PIC keeps MI in its EEPROM.
static const uint32_t SAT_NO_RETURN_MI_MS = 300000UL;   // our implementation choice, with the 5 min validity of a board sensor reading
static bool     _sat_miSent = false;
static uint32_t _sat_noReturnSinceMs = 0;               // 0 = satNoReturnTemp() is not true
static void satMiStep()
{
  if (_sat_miSent || !isPICEnabled() || !hasOTCommandInterface()) return;
  if (satNoReturnTemp()) {
    if (_sat_noReturnSinceMs == 0) _sat_noReturnSinceMs = millis() ? millis() : 1UL;   // 0 means "not true"
  } else {
    _sat_noReturnSinceMs = 0;
  }
  const bool noReturnLong = _sat_noReturnSinceMs != 0 && (uint32_t)(millis() - _sat_noReturnSinceMs) >= SAT_NO_RETURN_MI_MS;
  if (!(satGetManufacturerQuirks() & SAT_QUIRK_MI_500_BOOT) && !noReturnLong) return;
  addCommandToQueue("MI=500", 6, false, 0, true);
  _sat_miSent = true;
  SATDebugTln(F("SAT: MI=500 sent (no return temperature or manufacturer quirk)"));
}

// TASK-1653 (maintainer decision, entry 276): on a PIC board the flow temperature only arrives when the thermostat reads MsgID 25.
// When it does not (no thermostat read for 300 s) and the last valid sample is at least 20 s old, SAT asks for it with PM=25. The PIC
// serves PM=25 only in an alternative slot (SATpm25Poll.h), so SAT asks only when one was seen in the last 120 s; without one it
// sets bPm25NoSlot and sends nothing. At most one PM=25 is outstanding: SAT waits while the PIC's priority slot is taken
// (picPrioSlotBusy(): until a boiler reply for that DataID, or the 60 s PRIO_SLOT_TIMEOUT_MS in handleCommandQueue()), and while
// the boot PM chain runs (pmChainBusy()). No PM=25 for 10 s after a fault edge in MsgID 0: the PIC's own fault-code read uses
// the same slot (gateway.asm statusreturn ~2751-2759). The entry 45 start-up flood (satNoReturnFloodStep) is separate and unchanged.
// Two PM=25 are at least SAT_PM25_FLOW_AGE_MS apart, also when the boiler answers Data-Invalid (an answer that frees the slot but
// leaves the flow sample old). Rate as built: at most one PM=25 per 20 s, one per ~60 s while unanswered, none without a slot.
static uint32_t _sat_pm25SentMs = 0;          // millis() of the outstanding PM=25; 0 = none
static uint32_t _sat_pm25LastSentMs = 0;      // millis() of the last PM=25 SAT queued; 0 = none since boot
static bool     _sat_pm25Unanswered = false;  // the last PM=25 went unanswered and no valid flow sample came since
// Did this stamp (0 = never) come at or after sinceMs? It lies between sinceMs and now then. A signed difference took a stamp of
// 24.8 to 49.7 days before sinceMs for a later one, so an old boiler reply counted as the answer to a new PM= (TASK-3786).
static bool satStampSince(uint32_t stampMs, uint32_t sinceMs)
{
  return stampMs != 0 && (uint32_t)(stampMs - sinceMs) <= (uint32_t)(millis() - sinceMs);
}
static void satPm25PollStep()
{
  const uint32_t now = millis();
  // A read of MsgID 25 that is older than the quiet time says nothing any more. Forget it, or its age looks small again once
  // per 49.7 days and SAT stops asking for the quiet time (TASK-3786).
  const uint32_t t25 = state.otBus.pm25.t25ReadMs;
  if (t25 != 0 && (uint32_t)(now - t25) >= SAT_PM25_THERMOSTAT_QUIET_MS) state.otBus.pm25.t25ReadMs = 0;
#if HAS_DIRECT_OT
  // ADR-383: OT-Direct asks by itself, in the slot of a read that the thermostat repeats; here only: is there such a slot. Without SAT nobody
  // asks, so the two minutes of otdFlowReadHasNoSlot() count from the moment this step runs again. The two stamps of PM=25 hold that here.
  if (!isPICEnabled()) {
    if (_sat_pm25SentMs == 0 || (uint32_t)(now - _sat_pm25LastSentMs) > 10000UL) _sat_pm25SentMs = satFeedStamp(now);   // since when
    _sat_pm25LastSentMs = now;                                                                                        // the last pass
    state.sat.bPm25NoSlot = (state.sat.bActive || state.sat.bFlowTempMissing || state.sat.bConfirmWait) && !settings.sat.bSimulation &&
                            (uint32_t)(now - _sat_pm25SentMs) >= SAT_PM25_SLOT_WINDOW_MS && otdFlowReadHasNoSlot();
    return;
  }
#endif
  const SatBoilerFeed &feed = state.otBus.feedTboiler;
  if (_sat_pm25SentMs != 0) {
    if (satStampSince(feed.eventMs, _sat_pm25SentMs)) {   // a boiler reply for MsgID 25 (Data-Invalid too)
      state.sat.iPm25Answered++;
      _sat_pm25SentMs = 0;
      _sat_pm25Unanswered = false;
    } else if (!picPrioSlotBusy()) {             // the slot came free without a reply: the 60 s timeout, or a newer PM=/TP=
      if (!satStampSince(state.otBus.pm25.faultEdgeMs, _sat_pm25SentMs)) {   // not when the PIC's own fault-code read took the slot meanwhile
        state.sat.iPm25Unanswered++;
        _sat_pm25Unanswered = true;
      }
      _sat_pm25SentMs = 0;
    }
  }
  // bFlowTempMissing: the flow gate of satRestartStep() (ADR-333) hands the boiler back and clears bActive; on a board where the
  // thermostat never reads MsgID 25 this PM=25 is the only source of the flow, so it must keep asking while SAT is handed back.
  // bConfirmWait: the same in the wait of ADR-439, or SAT has no flow temperature yet when the confirmation comes.
  const bool gatesOk = isPICEnabled() && hasOTCommandInterface() && satIsEnabled() && (state.sat.bActive || state.sat.bFlowTempMissing || state.sat.bConfirmWait) &&
                       !settings.sat.bSimulation &&
                       state.otBus.bGatewayModeKnown && state.otBus.bGatewayMode && !state.otBus.bPSmode &&
                       !isBoilerMsgIdUnsupportedRead(25);
  const SatPm25Verdict v = satPm25Decide(state.otBus.pm25, now, platformUptimeSeconds(), satFeedAgeMs(feed, now), gatesOk);
  if (v == SatPm25Verdict::Idle) {
    _sat_pm25Unanswered = false;
    state.sat.bPm25NoSlot = false;
    return;
  }
  state.sat.bPm25NoSlot = (v == SatPm25Verdict::NoSlot) || _sat_pm25Unanswered;
  if (v != SatPm25Verdict::Send || _sat_pm25SentMs != 0) return;
  if (_sat_pm25LastSentMs != 0 && (uint32_t)(now - _sat_pm25LastSentMs) < SAT_PM25_FLOW_AGE_MS) return;
  if (picPrioSlotBusy() || pmChainBusy()) return;
  if (addCommandToQueue("PM=25", 5, false, 0, true) == CmdQueueResult::Dropped) return;
  _sat_pm25SentMs = satFeedStamp(now);
  _sat_pm25LastSentMs = _sat_pm25SentMs;
  state.sat.iPm25Sent++;
  SATDebugTln(F("SAT: PM=25 (the thermostat does not read the flow temperature)"));
}

// TASK-1759 part C (entry 296): on a PIC board SAT asks for the return temperature (MsgID 28) with PM=28 when no valid sample
// came for 30 s (satPm28Decide). It shares the PIC's one priority slot with PM=25 and the boot PM chain: it waits while that
// slot is taken or a PM= is queued (picPrioSlotBusy(), pmChainBusy()), so at most one priority message is outstanding and none
// replaces another. satPm25PollStep() runs first in the same pass; PM=25 sends at most one per 20 s and PM=28 at most one per
// 30 s, so a free slot between two PM=25 requests goes to PM=28. Rate as built: at most one PM=28 per 30 s, one per ~60 s while
// unanswered (the PRIO_SLOT_TIMEOUT_MS of handleCommandQueue()), none without a slot.
static uint32_t _sat_pm28SentMs = 0;          // millis() of the outstanding PM=28; 0 = none
static uint32_t _sat_pm28LastSentMs = 0;      // millis() of the last PM=28 SAT queued; 0 = none since boot
static void satPm28PollStep()
{
  const uint32_t now = millis();
  const SatBoilerFeed &feed = state.otBus.feedTret;
  if (_sat_pm28SentMs != 0) {
    if (satStampSince(feed.eventMs, _sat_pm28SentMs)) {   // a boiler reply for MsgID 28 (Data-Invalid too)
      state.sat.iPm28Answered++;
      _sat_pm28SentMs = 0;
    } else if (!picPrioSlotBusy()) {             // the slot came free without a reply: the 60 s timeout, or a newer PM=/TP=
      state.sat.iPm28Unanswered++;
      _sat_pm28SentMs = 0;
    }
  }
  const bool gatesOk = isPICEnabled() && hasOTCommandInterface() && satIsEnabled() && state.sat.bActive && !settings.sat.bSimulation &&
                       state.otBus.bGatewayModeKnown && state.otBus.bGatewayMode && !state.otBus.bPSmode &&
                       !isBoilerMsgIdUnsupportedRead(28);
  if (satPm28Decide(state.otBus.pm25, now, satFeedAgeMs(feed, now), gatesOk) != SatPm25Verdict::Send || _sat_pm28SentMs != 0) return;
  if (_sat_pm28LastSentMs != 0 && (uint32_t)(now - _sat_pm28LastSentMs) < SAT_PM28_RETURN_AGE_MS) return;
  if (picPrioSlotBusy() || pmChainBusy()) return;
  if (addCommandToQueue("PM=28", 5, false, 0, true) == CmdQueueResult::Dropped) return;
  _sat_pm28SentMs = satFeedStamp(now);
  _sat_pm28LastSentMs = _sat_pm28SentMs;
  state.sat.iPm28Sent++;
  SATDebugTln(F("SAT: PM=28 (no valid return temperature for 30 s)"));
}

//=====================================================================
//=== Preset Handling ===
//=====================================================================
static const char* satGetPresetName(SATPreset p)
{
  switch (p) {
    case SAT_PRESET_AWAY:     return "away";
    case SAT_PRESET_ECO:      return "eco";
    case SAT_PRESET_COMFORT:  return "comfort";
    case SAT_PRESET_SLEEP:    return "sleep";
    case SAT_PRESET_ACTIVITY: return "activity";
    case SAT_PRESET_HOME:     return "home";
    default:                  return "none";
  }
}

// The requested control mode by name: the topic sat/control_mode and the answer of POST /sat/settings/control_mode (TASK-3023)
static const char* satRequestedControlModeName()
{
  static const char* const names[] = { "auto", "continuous", "pwm" };
  const uint8_t idx = state.sat.iRequestedControlMode;
  return names[idx < 3 ? idx : 0];
}

// Sync the preset name to the secondary entity topic (Task #46)
static void satSyncPresetTopic(SATPreset p)
{
  if (settings.sat.bPresetSync && settings.sat.sPresetSyncTopic[0] != '\0') {
    const char* presetName = satGetPresetName(p);
    if (presetName && state.mqtt.bConnected) {
      sendMQTTData(settings.sat.sPresetSyncTopic, presetName, true);
      SATDebugTf(PSTR("SAT: Preset synced to %s: %s\r\n"), settings.sat.sPresetSyncTopic, presetName);
    }
  }
}

// --- satPresetPersist begin
// TASK-1487: the active preset, the temperature from before the preset (pre-custom) and the window
// pre-target survive a reboot. thermo-nova restores preset_mode, pre_activity_temperature and
// pre_custom_temperature after a restart (climate.py:187-188, :190-191, :193-194) and the target the
// climate had (climate.py:176-182). They stay in state (ADR-051) and are kept in their own LittleFS
// file, /sat/sat_preset.json, like the PID and energy state. settings.ini keeps the user's own
// target (satUserTargetTemp()), so a settings save never stores a preset temperature as the target.
// tests/test_sat_preset_persist.py compiles this block as it is.

// The user's own target: the temperature from before the preset or the window switch, else the target.
float satUserTargetTemp()
{
  if (state.sat.eActivePreset != SAT_PRESET_NONE && state.sat.fPreCustomTemp > 0.0f) return state.sat.fPreCustomTemp;
  if (state.sat.eActivePreset == SAT_PRESET_ACTIVITY && state.sat.fPreWindowTarget > 0.0f) return state.sat.fPreWindowTarget;
  return settings.sat.fTargetTemp;
}

// File contents for the preset state. "t" is the target only while a preset or a window switch holds
// it (0 otherwise), so a manual target change alone does not rewrite the file.
static size_t satPresetStateFormat(char* buf, size_t n)
{
  const bool held = (state.sat.eActivePreset != SAT_PRESET_NONE) || (state.sat.fPreWindowTarget > 0.0f);
  int len = snprintf_P(buf, n, PSTR("{\"p\":%u,\"t\":%.2f,\"pc\":%.2f,\"pw\":%.2f,\"pwp\":%u}"),
                       (unsigned)state.sat.eActivePreset, held ? settings.sat.fTargetTemp : 0.0f,
                       state.sat.fPreCustomTemp, state.sat.fPreWindowTarget,
                       (unsigned)state.sat.iPreWindowPreset);
  return (len > 0) ? (size_t)len : 0;
}

static float satPresetTempOrZero(float v) { return (v >= 5.0f && v <= 30.0f) ? v : 0.0f; }

// Restore the preset state from the file contents (initSAT(), after readSettings()). No age limit:
// thermo-nova restores these unconditionally. Returns false and changes nothing on bad contents.
static bool satPresetStateApply(const char* buf)
{
  const char* p = strstr(buf, "\"p\":");
  if (p == nullptr) return false;
  const unsigned long preset = strtoul(p + 4, nullptr, 10);
  if (preset > (unsigned long)SAT_PRESET_HOME) return false;
  float t = 0.0f, pc = 0.0f, pw = 0.0f;
  unsigned long pwp = 0;
  if ((p = strstr(buf, "\"t\":"))   != nullptr) t   = (float)atof(p + 4);
  if ((p = strstr(buf, "\"pc\":"))  != nullptr) pc  = (float)atof(p + 5);
  if ((p = strstr(buf, "\"pw\":"))  != nullptr) pw  = (float)atof(p + 5);
  if ((p = strstr(buf, "\"pwp\":")) != nullptr) pwp = strtoul(p + 6, nullptr, 10);
  t  = satPresetTempOrZero(t);
  pc = satPresetTempOrZero(pc);
  pw = satPresetTempOrZero(pw);
  if (pwp > (unsigned long)SAT_PRESET_HOME) pwp = SAT_PRESET_NONE;
  const bool held = (preset != SAT_PRESET_NONE) || (pw > 0.0f);
  if (held && t == 0.0f) return false;
  state.sat.eActivePreset    = (SATPreset)preset;
  state.sat.fPreCustomTemp   = pc;
  state.sat.fPreWindowTarget = pw;
  state.sat.fPreActivityTemp = pw;
  state.sat.iPreWindowPreset = (uint8_t)pwp;
  if (held) settings.sat.fTargetTemp = t;
  return true;
}

// A target that really changes is the user's own (updateSetting("SATtargettemp")): it clears an
// active preset, as a manual temperature does in thermo-nova (climate.py:567), and a window switch,
// whose close then has nothing to restore. A window that switched already does not switch again.
void satPresetClearForUserTarget()
{
  const bool hadPreset = (state.sat.eActivePreset != SAT_PRESET_NONE);
  if (state.sat.fPreWindowTarget > 0.0f) state.sat.iWindowOpenSinceMs = 0;
  state.sat.eActivePreset    = SAT_PRESET_NONE;
  state.sat.fPreCustomTemp   = 0.0f;
  state.sat.fPreWindowTarget = 0.0f;
  state.sat.fPreActivityTemp = 0.0f;
  if (hadPreset) satSyncPresetTopic(SAT_PRESET_NONE);
}
// --- satPresetPersist end

//=== Preset state file (TASK-1487) ===
static const char SAT_PRESET_FILE[] PROGMEM = "/sat/sat_preset.json";
static char _sat_presetSaved[96] = "";   // file contents last written or loaded

void satSavePresetState()
{
  char buf[sizeof(_sat_presetSaved)];
  satPresetStateFormat(buf, sizeof(buf));
  char path[sizeof(SAT_PRESET_FILE)];
  strncpy_P(path, SAT_PRESET_FILE, sizeof(path));
  File f = LittleFS.open(path, "w", true);   // create /sat when missing
  if (!f) return;
  f.print(buf);
  f.close();
  strlcpy(_sat_presetSaved, buf, sizeof(_sat_presetSaved));
  SATDebugTf(PSTR("SAT: preset state saved %s\r\n"), buf);
}

static void satLoadPresetState()
{
  char path[sizeof(SAT_PRESET_FILE)];
  strncpy_P(path, SAT_PRESET_FILE, sizeof(path));
  File f = LittleFS.open(path, "r");
  if (f) {
    char buf[sizeof(_sat_presetSaved)];
    size_t len = f.readBytes(buf, sizeof(buf) - 1);
    buf[len] = 0;
    f.close();
    if (satPresetStateApply(buf)) {
      SATDebugTf(PSTR("SAT: preset state restored (preset=%u target=%.1f user=%.1f)\r\n"),
                 (unsigned)state.sat.eActivePreset, settings.sat.fTargetTemp, satUserTargetTemp());
    }
  }
  satPresetStateFormat(_sat_presetSaved, sizeof(_sat_presetSaved));   // nothing to write until it changes
}

// Write the file when the preset state changed. Called on the loop task from satControlLoop(): the
// preset is changed from REST (AsyncTCP task), MQTT and processOT() (OT lock), where no file is written.
// satControlLoop() runs on every loop() pass, also while SAT is disabled; the check runs once a second.
DECLARE_TIMER_SEC(timerSATPresetPersist, 1, SKIP_MISSED_TICKS);
static void satPresetPersistIfChanged()
{
  if (!DUE(timerSATPresetPersist)) return;
  if (!LittleFSmounted || isFlashing()) return;
  char buf[sizeof(_sat_presetSaved)];
  satPresetStateFormat(buf, sizeof(buf));
  if (strcmp(buf, _sat_presetSaved) != 0) satSavePresetState();
}

void satResetControlState();   // defined after satZones

// thermo-nova resets the control state only when the target really changes (climate.py:643-644, :660).
// 0.05 C is the firmware's definition of a changed target (settingStuff.ino SATtargettemp).
static void satResetControlStateIfTargetChanged(float before)
{
  if (fabsf(settings.sat.fTargetTemp - before) >= SAT_TARGET_CHANGE_MIN_C) satResetControlState();
}

// The preset whose temperature equals `temp` (strictly within 0.05 C), else SAT_PRESET_NONE. One table for
// the MQTT/web target path (satHandleTargetTemp) and the thermostat path (satAdoptThermostatSetpoint), so
// both pick the same preset; when two presets hold the same value the first in this order wins.
static SATPreset satPresetForValue(float temp)
{
  const struct { SATPreset preset; float val; } presets[] = {
    { SAT_PRESET_COMFORT,  settings.sat.fPresetComfort  },
    { SAT_PRESET_ECO,      settings.sat.fPresetEco      },
    { SAT_PRESET_AWAY,     settings.sat.fPresetAway     },
    { SAT_PRESET_SLEEP,    settings.sat.fPresetSleep    },
    { SAT_PRESET_ACTIVITY, settings.sat.fPresetActivity },
    { SAT_PRESET_HOME,     settings.sat.fPresetHome     },
  };
  for (uint8_t i = 0; i < sizeof(presets) / sizeof(presets[0]); i++) {
    if (fabsf(temp - presets[i].val) < 0.05f) return presets[i].preset;
  }
  return SAT_PRESET_NONE;
}

void satHandlePreset(const char* value)
{
  SATPreset newPreset = SAT_PRESET_NONE;
  float newTarget = settings.sat.fTargetTemp;

  if (strcasecmp_P(value, PSTR("away")) == 0)          { newPreset = SAT_PRESET_AWAY;     newTarget = settings.sat.fPresetAway; }
  else if (strcasecmp_P(value, PSTR("eco")) == 0)      { newPreset = SAT_PRESET_ECO;      newTarget = settings.sat.fPresetEco; }
  else if (strcasecmp_P(value, PSTR("comfort")) == 0)  { newPreset = SAT_PRESET_COMFORT;  newTarget = settings.sat.fPresetComfort; }
  else if (strcasecmp_P(value, PSTR("sleep")) == 0)    { newPreset = SAT_PRESET_SLEEP;    newTarget = settings.sat.fPresetSleep; }
  else if (strcasecmp_P(value, PSTR("activity")) == 0) { newPreset = SAT_PRESET_ACTIVITY;  newTarget = settings.sat.fPresetActivity; }
  else if (strcasecmp_P(value, PSTR("home")) == 0)     { newPreset = SAT_PRESET_HOME;     newTarget = settings.sat.fPresetHome; }
  else if (strcasecmp_P(value, PSTR("none")) == 0)     { newPreset = SAT_PRESET_NONE; }
  else return; // Unknown preset

  // TASK-1487: a preset other than activity, chosen while the window switch holds the activity
  // preset, ends the window switch. thermo-nova restores the pre-activity target on a close only
  // while the preset is still ACTIVITY (climate.py:830-832), so the user's choice stays. The open
  // window does not switch again until it closes and opens (iWindowOpenSinceMs = 0).
  if (state.sat.fPreWindowTarget > 0.0f && newPreset != SAT_PRESET_ACTIVITY) {
    state.sat.fPreWindowTarget   = 0.0f;
    state.sat.fPreActivityTemp   = 0.0f;
    state.sat.iPreWindowPreset   = (uint8_t)SAT_PRESET_NONE;
    state.sat.iWindowOpenSinceMs = 0;
  }

  const float targetBefore = settings.sat.fTargetTemp;
  state.sat.eActivePreset = newPreset;
  if (newPreset != SAT_PRESET_NONE) {
    // Save pre-custom temperature before changing target (Task #67)
    if (state.sat.fPreCustomTemp == 0.0f) {
      state.sat.fPreCustomTemp = settings.sat.fTargetTemp;
    }
    settings.sat.fTargetTemp = newTarget;
    satResetControlStateIfTargetChanged(targetBefore);   // thermo-nova: preset -> async_set_target_temperature (climate.py:616, :660)
    SATDebugTf(PSTR("SAT: preset '%s' -> target %.1f\r\n"), satGetPresetName(newPreset), newTarget);
  } else {
    // Preset cleared: restore pre-custom temperature if one was saved (Task #219).
    // Mirrors Python climate.py:614-616: preset_mode=PRESET_NONE restores the temperature
    // that was active before the preset was activated, so the user's manual setpoint survives.
    if (state.sat.fPreCustomTemp > 0.0f) {
      settings.sat.fTargetTemp = state.sat.fPreCustomTemp;
      satResetControlStateIfTargetChanged(targetBefore);   // thermo-nova: preset none -> target change (climate.py:624, :660)
      SATDebugTf(PSTR("SAT: preset cleared, restored pre-custom target %.1f\r\n"), settings.sat.fTargetTemp);
      // Publish restored target immediately so MQTT stays in sync.
      // ADR-111 exception: event-driven echo on preset-clear (latency matters
      // for HA; cannot wait for satPublishMQTT()'s next 30s tick). The next
      // satPublishMQTT() pass will pick up the same value through its shadow
      // (sat/target uses SAT_EPS_TEMP=0.05) and either no-op or heartbeat.
      if (state.mqtt.bConnected) {
        char valBuf[12];
        dtostrf(settings.sat.fTargetTemp, 1, 1, valBuf);
        // ADR-111 exception: see block comment above — event-driven echo.
        sendMQTTData(F("sat/target"), valBuf, true);
      }
    }
    state.sat.fPreCustomTemp = 0.0f;
  }

  satSyncPresetTopic(newPreset);
}

// A thermostat setpoint change becomes SAT's target (TASK-1259). Called by satOnThermostatSetpoint()
// only. The thermostat change overrides any active preset ("the override happens for a reason",
// Sergeant D), so the preset becomes NONE WITHOUT the satHandlePreset("none") restore of
// fPreCustomTemp: that restore would put the old pre-preset temperature back over the value the
// user just chose. fPreCustomTemp is cleared so a later preset-none does not restore a stale value.
// The target itself goes through updateSetting("SATtargettemp"), the same code a REST/MQTT target
// change ends in (5-30 C clamp, deferred persist); a real change clears the preset and the window
// switch there. TASK-3032 (entry 465, amends entry 25 for this case only): when the thermostat value
// equals a preset value (satPresetForValue, within 0.05 C) that preset becomes active after the
// clear, with the thermostat value as target and fPreCustomTemp 0, so "preset off" later keeps the
// thermostat value. The preset topic is published once, with the final state. A value that matches no
// preset leaves the preset cleared.
static void satAdoptThermostatSetpoint(float tr)
{
  char valBuf[12];
  dtostrf(tr, 1, 1, valBuf);
  const bool hadPreset = (state.sat.eActivePreset != SAT_PRESET_NONE);
  const SATPreset matched = satPresetForValue(tr);
  state.sat.eActivePreset  = SAT_PRESET_NONE;
  state.sat.fPreCustomTemp = 0.0f;
  updateSetting("SATtargettemp", valBuf);
  if (matched != SAT_PRESET_NONE) {
    // A window switch that updateSetting() left standing (the value equals the current target) ends
    // here as it does for a preset chosen over MQTT, unless the thermostat chose the activity preset itself.
    if (state.sat.fPreWindowTarget > 0.0f && matched != SAT_PRESET_ACTIVITY) {
      state.sat.fPreWindowTarget   = 0.0f;
      state.sat.fPreActivityTemp   = 0.0f;
      state.sat.iPreWindowPreset   = (uint8_t)SAT_PRESET_NONE;
      state.sat.iWindowOpenSinceMs = 0;
    }
    state.sat.eActivePreset = matched;
  }
  _sat_followNarrPending = true;   // TASK-1521: narrated on the loop task (processOT holds the OT lock here)
  satTCNoteAdopted(settings.sat.fTargetTemp);   // the thermostat already has it: no TC= back (TASK-1272)
  SATDebugTf(PSTR("SAT: follow thermostat: target %.1f from thermostat setpoint%s\r\n"),
             settings.sat.fTargetTemp,
             (matched != SAT_PRESET_NONE) ? ", preset selected" : (hadPreset ? ", preset cleared" : ""));
  if (matched != SAT_PRESET_NONE || hadPreset) satSyncPresetTopic(matched);
}

// Edge detector for "SAT target follows the thermostat setpoint" (TASK-1259). Pure: every input is an
// argument, so tests/test_sat_follow_thermostat.py compiles this function as it is. Returns true when
// `seen` (the thermostat's own room setpoint, 5-30 C) must become SAT's target.
//  - not active (SAT disabled or option off): forget the last value and the candidate, adopt nothing.
//    The first value after SAT/the option is switched on therefore only records, as does the first
//    one after boot.
//  - a change below 0.1 C is ignored (0.095 absorbs the 2-digit rounding of f8.8 values) and cancels
//    a pending candidate; the baseline stays, so slow drift never adds up.
//  - debounce: a new value must be seen in two consecutive frames (within 0.05 C) before it counts. A
//    different value in between restarts the candidate. This covers a PIC clear-before-set (Remeha
//    iSense) and reset glitches.
//  - push-setpoint on: a confirmed edge is adopted once a TC= was sent since boot, unless it is SAT's
//    own echo: a value within 0.25 C of the last TC= (also when the thermostat rounds TC= to its 0.5 C
//    step). Echoes are recorded, not adopted. Before the first push (boot) it only records. A
//    thermostat that mirrors the override and still reports the older push after a newer one is no
//    edge: that older value is already the recorded one. TASK-1298 dropped the earlier rule that the
//    PREVIOUS thermostat value had to match the last TC=: thermostats such as the Honeywell Round never
//    mirror an accepted override in MsgID 16, so that rule blocked every dial change on them
//    (maintainer decision 2026-10-22, docs/sat/sergeant-d-corrections.md entry 2).
//  - push-setpoint off: every confirmed edge is adopted.
static bool satFollowThermostatDecide(float seen, bool active, bool pushOn, float lastSentTC,
                                      float &lastSeen, bool &haveLast, float &cand, bool &haveCand)
{
  if (!active) { haveLast = false; haveCand = false; return false; }
  if (seen < 5.0f || seen > 30.0f) return false;           // 0 = "no setpoint", not a usable value
  if (!haveLast) { lastSeen = seen; haveLast = true; haveCand = false; return false; }
  if (fabsf(seen - lastSeen) < 0.095f) { haveCand = false; return false; }
  if (!haveCand || fabsf(seen - cand) > 0.051f) { cand = seen; haveCand = true; return false; }
  lastSeen = seen;                                         // confirmed: second frame with the same new value
  haveCand = false;
  if (!pushOn) return true;
  const bool pushed = lastSentTC > 0.0f;                    // nothing sent since boot: the thermostat is on its own
  const bool echo   = fabsf(seen - lastSentTC) <= 0.25f;
  return pushed && !echo;
}

// TASK-3340 (register entries 611, 612, 614, 616, 617, release 2.0.0): follow-thermostat adopts the thermostat setpoint at once
// when the user switches it on. The switch-on is the event: SAT off -> on with follow on, or follow off -> on with SAT on
// (satFollowAdoptPendingNext, called by both settings setters). Any other start (a boot, a settings reload, a thermostat that
// appears later) arms nothing, so a restart keeps the stored target and the first reading is only the baseline (entry 616).
// pending is RAM only, false at boot.
//  - not armed: false; the debounce of satFollowThermostatDecide() applies unchanged (entry 617).
//  - armed and the first usable reading (5-30 C, 0 is "no setpoint"): true, that reading becomes the baseline, the flag is spent.
//  - SAT or follow off: the flag is cleared.
bool satFollowAdoptPendingNext(bool pending, bool satWas, bool satNow, bool followWas, bool followNow, bool setupComplete)
{
  if (!satNow || !followNow) return false;
  if (!setupComplete) return pending;                  // the boot-time file parse is not a switch-on
  if ((!satWas && satNow) || (!followWas && followNow)) return true;
  return pending;
}

// TASK-3340 AC4 (entries 648, 652, 653, 660, 663): "follow thermostat" switches on once, by itself, at the next SAT enable with a
// thermostat present. enabledOnce is the stored flag SATenabledonce: it is read here and then set at every real enable, so a unit
// that first enables SAT without a thermostat is never switched by a later enable. A real enable is a user's off -> on of SAT
// after setup: a boot parse, a settings reload, a repeated "on" (SAT already on, e.g. a retained MQTT message) and a repeated
// "off" are none. thermostatSeen is false until a thermostat line has been heard since boot (the boot window, or a Classic PIC
// that reports no raw T lines): an enable then decides nothing and leaves the flag free, so the next enable decides. A thermostat
// that was heard and has been silent for 30 s is "no thermostat" (entry 648, A2) and does spend the flag. The thermostatSeen
// part is option B, Robert's decision (entry 663): it also keeps the flag free for a unit that never hears a thermostat (an
// OTGW32 without one, a Classic that stays in PS=1), which narrows the last sentence of entry 648 A2.
// Returns true when follow-thermostat must go on. Nothing switches it off.
bool satEnabledOnceDecide(bool satWas, bool satNow, bool setupComplete, bool loadingFile, bool thermostatSeen, bool thermostatPresent, bool &enabledOnce)
{
  if (satWas || !satNow || !setupComplete || loadingFile) return false;
  if (!thermostatSeen) return false;
  const bool result = !enabledOnce && thermostatPresent;
  enabledOnce = true;
  return result;
}

static bool satFollowAdoptNow(float seen, bool active, bool &pending, float &lastSeen, bool &haveLast, bool &haveCand)
{
  if (!active) { pending = false; return false; }
  if (!pending) return false;
  if (seen < 5.0f || seen > 30.0f) return false;
  lastSeen = seen; haveLast = true; haveCand = false; pending = false;
  return true;
}

// --- satPushRefusedDecide begin
// Does the thermostat refuse the pushed setpoint (TASK-1343)? Pure: every input is an argument, so
// tests/test_sat_push_refused.py compiles this function as it is. Status only, SAT never re-pushes.
//  - push setpoint off, or no TC= pushed since boot/off/adoption: not refused.
//  - the thermostat's own setpoint (MsgID 16 T frame) is within 0.25 C of the push (also when it
//    rounds to its 0.5 C step): it follows, not refused.
//  - it still differs 300 s or more after the push: refused (gruijter's Honeywell Round keeps
//    its own 15.0 after TC=19.5 and the PIC cancels the override after about 3 minutes).
//  - otherwise (inside the 300 s window): keep the previous verdict.
static bool satPushRefusedDecide(bool pushOn, bool pushed, uint32_t sincePushMs, float thermostatTr,
                                 float pushedTC, bool prevRefused)
{
  if (!pushOn || !pushed) return false;
  if (fabsf(thermostatTr - pushedTC) <= 0.25f) return false;
  if (sincePushMs >= 300000UL) return true;
  return prevRefused;
}
// --- satPushRefusedDecide end

// Called from processOT() for every MsgID 16 Write-Data frame the thermostat sent (T frame), also when
// the gateway replaced it on the way to the boiler. OTcurrentSystemState.TrSet is not used: when the
// gateway replaces the frame (a BS= fake setpoint or an MQTT room_setpoint write) it holds the R frame,
// so a thermostat change would not show up there. A TT=/TC= override no longer replaces MsgID 16 on
// either board (ADR-223). The PS=1 summary carries no T frame and is not a source.
void satOnThermostatSetpoint(float tr)
{
  otOverrideOnThermostatSetpoint(tr);   // TASK-3033: also with SAT off (this runs for every thermostat T frame)
  const bool active = satIsEnabled() && settings.sat.bFollowThermostat;
  const bool hadBaseline = state.sat.bThermostatTrSetValid;
  const float baseline   = state.sat.fThermostatTrSet;
  if (_sat_tcAgain == 2 && settings.sat.bPushSetpoint && tr >= 5.0f && tr <= 30.0f &&
      (fabsf(tr - _sat_tcOwn * 0.01f) < 0.095f || fabsf(tr - state.sat.fLastSentTC) <= 0.25f)) {
    // TASK-3777: back, and nobody changed it: its own setpoint from before, or still the pushed one. It becomes the baseline, so Follow
    // does not take it for a change while the TC= is on its way.
    state.sat.fThermostatTrSet = tr;
    _sat_tcAgain = 3;
  }
  bool adopted = false;
  if (satFollowAdoptNow(tr, active, state.sat.bFollowAdoptPending, state.sat.fThermostatTrSet,
                        state.sat.bThermostatTrSetValid, state.sat.bThermostatTrSetCandValid) ||
      satFollowThermostatDecide(tr, active, settings.sat.bPushSetpoint, state.sat.fLastSentTC,
                                state.sat.fThermostatTrSet, state.sat.bThermostatTrSetValid,
                                state.sat.fThermostatTrSetCand, state.sat.bThermostatTrSetCandValid)) {
    satAdoptThermostatSetpoint(tr);
    adopted      = true;
    _sat_tcAgain = 0;                   // TASK-3777: the thermostat's value counts, SAT's old target is not sent any more
  } else if (active && state.sat.bThermostatTrSetValid &&
             (!hadBaseline || state.sat.fThermostatTrSet != baseline)) {
    // TASK-1521: a new thermostat value was recorded but not adopted (first value, echo of SAT's TC=, or no TC=
    // since boot). Telnet only: processOT() holds the OT lock, so no narration (WebSocket) from here.
    SATDebugTf(PSTR("SATFOLLOW recorded=%.1f adopted=0 last_tc=%.1f push=%d\r\n"), state.sat.fThermostatTrSet,
               state.sat.fLastSentTC, (int)settings.sat.bPushSetpoint);
  }
  // processOT() holds the OT lock: only a state flag is set here, no MQTT publish and no enqueue.
  if (_sat_tcAgain == 4 && fabsf(tr - state.sat.fLastSentTC) <= 0.25f) _sat_tcAgain = 0;   // TASK-3777: it follows, so a next return counts again
  // Its own setpoint, for the next loss: a value it wrote with no TC= in force, a changed one, or a first one that is no echo of the TC=.
  if (state.sat.bThermostatTrSetValid &&
      (adopted || !_sat_tcPushed || (!hadBaseline && fabsf(tr - state.sat.fLastSentTC) > 0.25f))) {
    _sat_tcOwn = (int16_t)lroundf(state.sat.fThermostatTrSet * 100.0f);
  }
  const bool wasRefused = state.sat.bPushRefused;
  state.sat.bPushRefused = satPushRefusedDecide(settings.sat.bPushSetpoint,
      state.sat.bTCAccountedValid && state.sat.iTCPushMs != 0 && state.sat.fLastSentTC > 0.0f,
      millis() - state.sat.iTCPushMs, tr, state.sat.fLastSentTC, state.sat.bPushRefused);
  if (state.sat.bPushRefused != wasRefused) {
    SATDebugTf(PSTR("SATTC refused=%d thermostat=%.1f pushed=%.1f\r\n"), (int)state.sat.bPushRefused, tr,
               state.sat.fLastSentTC);
  }
}

// --- satCsNotDeliveredDecide begin
// Does SAT's control setpoint reach the boiler (TASK-3601, GH 709)? On a PIC board the PIC answers CS= on the serial
// link, but it puts the value only into a MsgID 1 write the thermostat sends (gateway.asm:2799-2811). A thermostat that
// stops sending MsgID 1 while it still asks for heat (GH 709) leaves SAT with CH enable alone. Pure: every input is an argument and the
// watch start is an in/out argument, so tests/test_sat_cs_delivery.py compiles this function as it is. The result is a status, and
// since TASK-3945 it also marks the gateway for the PWM pause of option A (the send block of the control tick).
//  - not watching (the caller's gates: PIC board in gateway mode, SAT active, last CH=1, last CS 8 C or more): false,
//    and the watch start is cleared, so the next ON phase gets its own window.
//  - watching: the window starts at the later of the watch start and the last MsgID 1 frame to (R) or from (B) the
//    boiler; SAT_CS_DELIVERY_WINDOW_MS or more since then: true. The next frame moves the start, so it clears with it.
// sinceMs returns the time since that start (0 when not watching).
static const uint32_t SAT_CS_DELIVERY_WINDOW_MS = 120000UL;
static bool satCsNotDeliveredDecide(bool watching, uint32_t nowMs, uint32_t lastFrameMs, uint32_t &watchSinceMs,
                                    uint32_t &sinceMs)
{
  sinceMs = 0;
  if (!watching) { watchSinceMs = 0; return false; }
  if (watchSinceMs == 0) watchSinceMs = nowMs ? nowMs : 1;
  uint32_t ref = watchSinceMs;
  // The later of the two is the one with the smaller age; a signed difference failed after 24.8 days of watching (TASK-3786).
  if (lastFrameMs != 0 && (uint32_t)(nowMs - lastFrameMs) < (uint32_t)(nowMs - watchSinceMs)) ref = lastFrameMs;
  sinceMs = (uint32_t)(nowMs - ref);
  return sinceMs >= SAT_CS_DELIVERY_WINDOW_MS;
}
// --- satCsNotDeliveredDecide end

// TASK-3601: processOT() calls this for every MsgID 1 frame to the boiler (R, the gateway's write) or from it (B, the
// boiler's ack), not for replayed lines. processOT() holds the OT lock: only a timestamp is written here.
void satOnBoilerCsFrame()
{
  const uint32_t n = millis();
  state.sat.iCsBusFrameMs = n ? n : 1;
}

// TASK-3911 (GH 751, found and recorded by dafik): the two setpoint warnings (sat/setpoint_mismatch and sat/setpoint_sync) look at the bus only now
// and then. When SAT changes its setpoint often, every look can fall between a change and the next write, although the boiler
// confirmed each setpoint in between. So a confirmed write of the present setpoint starts both 60 s periods again.
static unsigned long _sat_syncMismatchSince = 0;   // sat/setpoint_sync, in satPublishMQTT()
static float _sat_csWritten = 0.0f;                // the last MsgID 1 value to the boiler that still waits for its answer
static void satClearSetpointMismatch()
{
  state.sat.iMismatchSinceMs = 0;
  state.sat.bSetpointMismatch = false;
  _sat_syncMismatchSince = 0;
}
// processOT(), under the OT lock, for each R and B frame of MsgID 1. The value comes from the write: a boiler need not repeat it (ADR-097).
void satOnBoilerCsWrite(bool write, bool ack, float value)
{
  if (ack && fabsf(satAskedCS() - _sat_csWritten) <= 0.5f)
    satClearSetpointMismatch();
  _sat_csWritten = write ? value : 0.0f;
}

// TASK-3601: the delivery watch, every loop pass while SAT is enabled. Gates as satPm25PollStep(): a PIC board in gateway
// mode without PS=1 (only then the individual frames arrive) and no simulation. One telnet line and one narration per
// change; while the setpoint does not arrive, a SATCSND line every 60 s, so remote telemetry carries the duration
// (SATDebugTf is recorded like SATTUNEH, without a change to the SATTICK format the recorder matches).
static uint32_t _sat_csndLogMs = 0;
static void satCsDeliveryWatch()
{
  const bool watching = isPICEnabled() && hasOTCommandInterface() && state.sat.bActive && !settings.sat.bSimulation &&
                        state.otBus.bGatewayModeKnown && state.otBus.bGatewayMode && !state.otBus.bPSmode &&
                        state.sat.bLastSentValid && _sat_chSentValid && state.sat.iLastSentCH == 1 &&
                        state.sat.fLastSentCS >= 8.0f;
  const uint32_t now = millis();
  uint32_t since = 0;
  const bool was = state.sat.bCsNotDelivered;
  state.sat.bCsNotDelivered = satCsNotDeliveredDecide(watching, now, state.sat.iCsBusFrameMs, state.sat.iCsWatchSinceMs, since);
  if (state.sat.bCsNotDelivered) state.sat.bCsNotDeliveredSeen = true;   // TASK-3945 (entry 708): the gateway stays marked for option A, also after CH goes off in a pause
  if (state.sat.bCsNotDelivered != was) {
    SATDebugTf(PSTR("SATCSND state=%d since=%lu cs=%.1f seen=%d\r\n"), (int)state.sat.bCsNotDelivered, (unsigned long)(since / 1000UL),
               state.sat.fLastSentCS, (int)state.sat.bCsNotDeliveredSeen);
    if (state.sat.bCsNotDelivered)
      satNarratef_P(PSTR("Control setpoint %.1f does not reach the boiler: no MsgID 1 on the bus for %lu s (the thermostat sends none)"),
                    state.sat.fLastSentCS, (unsigned long)(since / 1000UL));
    else
      satNarratef_P(PSTR("Control setpoint reaches the boiler again"));
    _sat_csndLogMs = now;
  } else if (state.sat.bCsNotDelivered && (uint32_t)(now - _sat_csndLogMs) >= 60000UL) {
    SATDebugTf(PSTR("SATCSND state=1 since=%lu cs=%.1f seen=1\r\n"), (unsigned long)(since / 1000UL), state.sat.fLastSentCS);
    _sat_csndLogMs = now;
  }
}

//=====================================================================
//=== Window Detection Handler ===
//=====================================================================
void satHandleWindow(bool isOpen)
{
  if (!settings.sat.bWindowDetection) return;

  if (isOpen && !state.sat.bWindowOpen) {
    // Window just opened - start timer
    state.sat.bWindowOpen = true;
    satNarrate_P(PSTR("Window open detected: heating paused"));
    state.sat.iWindowOpenSinceMs = millis();
    SATDebugTln(F("SAT: window opened, starting timer"));
  }
  else if (!isOpen && (state.sat.bWindowOpen || state.sat.fPreWindowTarget > 0.0f)) {
    // Window closed - restore previous state. A window switch restored after a reboot
    // (TASK-1487) has bWindowOpen false: the close still restores, as thermo-nova restores on
    // a close while the ACTIVITY preset is on (climate.py:830-832).
    if (state.sat.bWindowOpen) satNarrate_P(PSTR("Window closed: heating resumes"));
    state.sat.bWindowOpen = false;
    state.sat.iWindowOpenSinceMs = 0;
    if (state.sat.fPreWindowTarget > 0.0f && state.sat.eActivePreset != SAT_PRESET_ACTIVITY) {
      // The preset left ACTIVITY during the switch: nothing to restore (climate.py:830).
      state.sat.fPreWindowTarget = 0.0f;
      state.sat.fPreActivityTemp = 0.0f;
    }
    if (state.sat.fPreWindowTarget > 0.0f) {
      const float targetBefore = settings.sat.fTargetTemp;
      settings.sat.fTargetTemp = state.sat.fPreWindowTarget;
      state.sat.eActivePreset = (SATPreset)state.sat.iPreWindowPreset;
      if (state.sat.eActivePreset == SAT_PRESET_NONE) state.sat.fPreCustomTemp = 0.0f;  // back to the user's own target
      state.sat.fPreWindowTarget = 0.0f;
      state.sat.fPreActivityTemp = 0.0f;  // Task #67: clear MQTT-visible pre-activity temp
      satResetControlStateIfTargetChanged(targetBefore);   // climate.py:832 -> target-change reset
      SATDebugTf(PSTR("SAT: window closed, restored target %.1f\r\n"), settings.sat.fTargetTemp);
    }
  }
}

// Called from satControlLoop to apply window detection action after timer expires
static void _satCheckWindowTimer()
{
  if (!state.sat.bWindowOpen || state.sat.fPreWindowTarget > 0.0f) return;  // not open or already switched
  if (state.sat.iWindowOpenSinceMs == 0) return;

  uint32_t openDuration = (millis() - state.sat.iWindowOpenSinceMs) / 1000;
  if (openDuration >= settings.sat.iWindowMinOpenSec) {
    // Timer expired - switch to Activity preset
    state.sat.fPreWindowTarget = settings.sat.fTargetTemp;
    state.sat.fPreActivityTemp = settings.sat.fTargetTemp;  // Task #67: mirror for MQTT visibility
    state.sat.iPreWindowPreset = (uint8_t)state.sat.eActivePreset;
    // The switch is a preset change (climate.py:819 -> async_set_preset_mode): from no preset it
    // keeps the user's own target as the pre-custom temperature (climate.py:619-620, TASK-1487).
    if (state.sat.eActivePreset == SAT_PRESET_NONE) state.sat.fPreCustomTemp = settings.sat.fTargetTemp;
    const float targetBefore = settings.sat.fTargetTemp;
    state.sat.eActivePreset = SAT_PRESET_ACTIVITY;
    settings.sat.fTargetTemp = settings.sat.fPresetActivity;
    satResetControlStateIfTargetChanged(targetBefore);   // climate.py:819 -> target-change reset
    SATDebugTf(PSTR("SAT: window open > %us, switched to Activity (%.1f)\r\n"),
            settings.sat.iWindowMinOpenSec, settings.sat.fPresetActivity);
  }
}

//=====================================================================
//=== Continuous Control Mode ===
//=====================================================================
// previousCS: the last CS SAT sent (0 after enable or boot, SAT_MIN_SETPOINT after heater-off or the cold cutoff).
static float satApplyContinuous(float pidOutput, float previousCS)
{
  // Asymmetric setpoint clamping (Task #44, SAT Python heating_control.py):
  // minimum_allowed = boiler_temp - flow_offset (configurable, default 2.0C)
  // Prevents setpoint spikes on overheat and ensures smooth ramp-down.
  //
  // Task #194: Mirror Python _compute_continuous_control_setpoint() bypass cases.
  // Python bypasses the clamp in three situations; we must do the same or the clamp
  // incorrectly prevents the PID output from lowering the setpoint when flame is off:
  //   1. Flame is off  -- clamp would wrongly block setpoint from falling with PID
  //   2. boiler_temperature is invalid/unavailable (None in Python, 0 or out-of-range here)
  //   3. boilerTemp <= pidOutput -- setpoint already above boiler temp, no clamping needed

  // Case 1: flame is off -- return pidOutput directly
  bool flame = satIsFlameOn();
  if (!flame) {
    return pidOutput;
  }

  float boilerTemp = satGetFlowTemp();

  // Case 2: boilerTemp invalid / unavailable (sensor absent or not yet received)
  if (boilerTemp <= 0.0f || boilerTemp > 100.0f) {
    return pidOutput;
  }

  // Case 3: boilerTemp at or below the requested setpoint -- no asymmetric correction needed
  if (boilerTemp <= pidOutput) {
    return pidOutput;
  }

  // Entry 112 (TASK-1381), heating_control.py:485-489: the previous CS is the last CS SAT sent. A rising request
  // follows max(request, flow - offset); a falling or equal one keeps max(request, min(flow - offset, previous CS)),
  // so the CS does not chase a rising flow temperature.
  float flowOffset = settings.sat.fFlowOffset;
  float minAllowed = boilerTemp - flowOffset;

  if (pidOutput > previousCS) {
    return (pidOutput > minAllowed) ? pidOutput : minAllowed;
  }
  const float heldFloor = (minAllowed < previousCS) ? minAllowed : previousCS;
  return (pidOutput > heldFloor) ? pidOutput : heldFloor;
}

// TASK-1924 Part 2: the continuous CS. For SAT_CONT_STARTUP_MS after a CH flame-on the CS follows the flow without the
// previous-CS hold: max(request, flow - fModSupOffset) (Robert entry 338, Sergeant D entries 344: 60 s, 347: the suppression
// offset, 1.0 C, const.py:153; corrects entry 346), so a rising flow cannot pass the CS and trip the boiler hysteresis at
// start-up (entry 336). Outside that window the entry-112 clamp of satApplyContinuous() with fFlowOffset (unchanged here;
// its value is the open question Q-346a), whose hold never follows a rising flow at a constant request.
// The clamp's other bypass cases (flame off, flow invalid) apply in the window too.
// TASK-1942 (Sergeant D entry 348, "as a fail safe guard"): a heating start in continuous mode runs the PWM start sequence
// first, with the PWM ON gates (thermo-nova heating_control.py:384-389: hot water, request at or below the cold setpoint,
// overshoot protection off -> no override): flame off -> the flame-off hold satPwmFlameOffHold() (return + fFlameOffOffset; the
// flow for a boiler without a return temperature, entry 45), kept for fModSupDelay after the CH flame-on (:392-433); a flame
// that lit without a recorded hold keeps the previous CS (pending, :430-433); then the follow above. Thermo-nova has this in
// PWM only (:224-225); in continuous mode with the flame off it sends the request (:476-482): a deliberate deviation.
static float satContinuousSetpoint(float pidOutput, float previousCS)
{
  _sat_carryUnfloored = 0.0f;         // TASK-3269: set again by satPreFlameCarryFloor() when it lifts a value
  const bool startRule = settings.sat.bOvershootProtection && !state.sat.bDhwActive && pidOutput > satColdThreshold();
  if (startRule && !satIsFlameOn()) {
    // No return temperature yet at boot and not (yet) a no-return boiler: no hold; the request goes out with the pre-flame floor (entry 263 covers the PWM start only, entry 696)
    // TASK-3563 (entries 680 and 681, ADR-359): flame off, heating wanted, no hot water: the pre-flame floor (cold setpoint, user minimum start) also acts here.
    if (satGetReturnTemp() <= 0.0f && !satNoReturnTemp()) { _sat_contFlameOffHold = 0.0f; return satPreFlameCarryFloor(satApplyContinuous(pidOutput, previousCS), satGetMaxSetpoint()); }
    _sat_contFlameOffHold = satPwmFlameOffHold(satGetMaxSetpoint());
    return satMinStartFloor(_sat_contFlameOffHold, satGetMaxSetpoint());   // TASK-3269 (entry 619): the continuous start hold before the flame
  }
  const uint32_t sinceOn = (uint32_t)(millis() - _sat_chFlameOnMs);
  if (startRule && _sat_chFlameOnMs != 0 && sinceOn < (uint32_t)(settings.sat.fModSupDelay * 1000.0f)) {
    if (_sat_contFlameOffHold > 0.0f) return satNoReturnTemp() ? satPwmFlameOffHold(satGetMaxSetpoint()) : _sat_contFlameOffHold;
    return (previousCS > SAT_MIN_SETPOINT) ? previousCS : pidOutput;   // pending: the flame lit without a recorded hold
  }
  _sat_contFlameOffHold = 0.0f;
  if (_sat_chFlameOnMs != 0 && sinceOn < SAT_CONT_STARTUP_MS && satIsFlameOn()) {
    const float boilerTemp = satGetFlowTemp();
    if (boilerTemp > 0.0f && boilerTemp <= 100.0f) {
      const float follow = boilerTemp - settings.sat.fModSupOffset;   // entry 347
      return (pidOutput > follow) ? pidOutput : follow;
    }
  }
  // TASK-3269 (entry 672): continuous mode with overshoot protection off has no start rule and no hold; before the flame, with heating wanted and no
  // hot water, it gets the same pre-flame floor as the hold paths. With protection on and no return temperature the floor comes from TASK-3563 above.
  if (!settings.sat.bOvershootProtection && !state.sat.bDhwActive && pidOutput > satColdThreshold() && !satIsFlameOn())
    return satPreFlameCarryFloor(satApplyContinuous(pidOutput, previousCS), satGetMaxSetpoint());
  return satApplyContinuous(pidOutput, previousCS);
}

// TASK-1924 Part 2 (Sergeant D entry 337): while the flame is on in continuous mode, the CS is recomputed every 5 s from the
// last tick's requested setpoint, as thermo-nova's 5 s heating loop does (climate.py:706-710; clamp heating_control.py:485-489,
// previous CS = the last computed one, :454), and goes out through satSendCS() on change. Between ticks the request does
// not move, so outside the start-up window this changes the CS only when the clamp follows a falling flow or lets go.
// Gates as the 3 s PWM suppression refresh (satPwmSuppressionRefresh), for the continuous mode.
static void satContinuousClampRefresh()
{
  if (!DUE(timerSATContClamp)) return;
  if (!satIsEnabled() || !state.sat.bActive || state.sat.bSafetyTripped) return;
  if (satFrostLifts()) return;          // the flame is the frost guard's (TASK-3780)
  if (state.sat.eControlMode != SAT_MODE_CONTINUOUS) return;
  if (_flood_active) return;                                      // TASK-1942: the no-return start-up flood owns CS for its 20 s
  if (settings.sat.bSimulation && state.sat.bDhwActive) return;
  if (OTcurrentSystemState.SlaveStatus & 0x05) return;          // fault flag / DHW active: the control tick skips these too
  if (!state.sat.bValvesOpen || (state.sat.bSummerActive && settings.sat.bSummerSimmer)) return;
  if (!satIsFlameOn()) return;
  if (_sat_requestedSetpoint <= satColdThreshold()) return;
  if (state.sat.fFinalSetpoint <= SAT_MIN_SETPOINT) return;       // last tick commanded heating off

  float cs = satContinuousSetpoint(_sat_requestedSetpoint, _sat_lastControlCS);
  if (cs < SAT_MIN_SETPOINT) cs = SAT_MIN_SETPOINT;
  const float maxSetpoint = satEffectiveMaxSetpoint();
  if (cs > maxSetpoint) cs = maxSetpoint;
  _sat_lastControlCS = cs;                                        // the "previous CS" of the next recompute and tick
  state.sat.fFinalSetpoint = cs;                                  // before the command check: SAT simulation reads it too
  if (!hasOTCommandInterface()) return;
  satSendCS(cs);                                                  // on change, plus the 30 s repeat (TASK-1924, entries 334, 335)
}

//=====================================================================
//=== Get Room Temperature (OT bus or external) ===
//=====================================================================
// A room temperature the control loop can use: a number inside -10..50 C.
// Plain types on purpose: the 60 s PID service (entry 42) calls it as well as the control tick.
static bool satRoomTempValid(float roomTemp)
{
  return !isnan(roomTemp) && roomTemp >= -10.0f && roomTemp <= 50.0f;
}

// A room temperature SAT may regulate on. Fireplace mode (TASK-1374, entry 49) makes it unusable although the sensor
// works: SAT then runs the same curve-only path as for a missing sensor (entries 38, 46). The reading itself stays
// shown, published and recorded.
static bool satRoomTempUsable(float roomTemp)
{
  return !settings.sat.bFireplaceMode && satRoomTempValid(roomTemp);
}

// TASK-3015: which source the last satGetRoomTemp() used: S simulation, B BLE (pinned sensor), A areas (weighted average),
// E external (MQTT/REST), T thermostat (MsgID 24), F fallback estimate, N none. Same pattern as
// _sat_outsideSrc: the loop task and the REST snapshot both call the resolver, the last call wins (one byte, no tearing).
static char _sat_roomSrc = 'N';

const char* satRoomSourceName()
{
  switch (_sat_roomSrc) {
    case 'S': return "simulation";
    case 'B': return "ble";
    case 'A': return "areas";
    case 'E': return "external";
    case 'T': return "thermostat";
    case 'F': return "estimate";
    default:  return "none";
  }
}

// TASK-3011: the thermostat's room temperature (MsgID 24), NaN when it never arrived or went stale.
// TASK-522: OTcurrentSystemState.Tr is NAN until a MsgID 24 arrives (OTDirect / master configs without a thermostat keep it
// NAN). TASK-1157: Tr never expires on its own, so once the thermostat has reported it, a reading it has not refreshed within
// SAT_STALE_TEMP_MS counts as never observed (room lost, curve only, TASK-1364). A Tr that never came from a thermostat
// (a TR= feed) keeps its previous behaviour.
static float satThermostatRoomTemp()
{
  float tr = OTcurrentSystemState.Tr;
  if (state.otBus.iTrThermostatMs != 0 &&
      (millis() - state.otBus.iTrThermostatMs) > SAT_STALE_TEMP_MS) {
    tr = NAN;
  }
  return tr;
}

// TASK-3771: takes the valid flag from an external room temperature older than SATsensormaxage. The frost guard calls it on every evaluation:
// a value that nobody asks for would look new again when millis() is back at its time, 49.7 days later.
static void satEndOldExternalTemp()
{
  if (!state.sat.bExternalTempValid) return;
  const uint32_t last = state.sat.iExternalTempLastMs;   // read before millis(): a REST request on another task can store a newer time
  if ((uint32_t)(millis() - last) <= ((uint32_t)settings.sat.iSensorMaxAgeS * 1000UL)) return;
  state.sat.bExternalTempValid = false;
  SATDebugTln(F("SAT: external indoor temp stale, falling back to the next source"));
}

// TASK-3011: one non-thermostat room source; true with *out set (and _sat_roomSrc) when it has a valid value now.
// BLE (Task #20, TASK-742: inert without a BLE radio): only the pinned sensor reaches bBleTempValid (TASK-3011); stale after 5 min.
// Areas (Task #25): the weighted average, NaN when no area is valid. External (MQTT/REST): stale after iSensorMaxAgeS
// (default 5 minutes, TASK-3771, entry 698).
static bool satTryRoomSource(uint8_t src, float* out)
{
  switch (src) {
    case SAT_ROOMSRC_BLE:
      if (!settings.sat.bBleEnable || !state.sat.bBleTempValid) return false;
      if ((millis() - state.sat.iBleTempLastMs) > SAT_STALE_TEMP_BLE_MS) {
        state.sat.bBleTempValid = false;
        SATDebugTln(F("SAT: BLE temp stale, falling back to next source"));
        return false;
      }
      _sat_roomSrc = 'B';
      *out = state.sat.fBleTemp;  // BLE has 0.01C precision
      return true;
    case SAT_ROOMSRC_AREAS: {
      if (!settings.sat.bMultiArea || settings.sat.iMultiAreaCount == 0) return false;
      const float weighted = satGetWeightedRoomTemp();
      if (isnan(weighted)) return false;
      _sat_roomSrc = 'A';
      *out = weighted;
      return true;
    }
    case SAT_ROOMSRC_EXTERNAL: {
      if (!settings.sat.bUseExternalTemp) return false;
      satEndOldExternalTemp();
      if (!state.sat.bExternalTempValid) return false;
      _sat_roomSrc = 'E';
      *out = state.sat.fExternalTemp;
      return true;
    }
    default:
      return false;
  }
}

float satRoomForHistory();   // TASK-3007 (ADR-291): the graph history samples the room SAT regulates on
static float satGetRoomTemp()
{
  // Simulation mode overrides all other sources
  if (settings.sat.bSimulation) {
    // TASK-799 F4 (2b): sensor_dropout window — return NAN so the real
    // ghost-Tr / fallback path (TASK-521/522) exercises under simulation.
    if (state.sat.iSimDropoutExpiryMs != 0 &&
        (int32_t)(millis() - state.sat.iSimDropoutExpiryMs) < 0) {
      _sat_roomSrc = 'N';
      return NAN;
    }
    _sat_roomSrc = 'S';
    return state.sat.fSimRoomTemp;
  }
  // TASK-3011 (Robert, follow-up A): the primary room source (SATroomsource) goes first; the other sources follow in the
  // auto order (pinned BLE > areas > external), the thermostat (MsgID 24) last, then the heating curve only (NaN).
  // auto = that order unchanged. A primary thermostat with a fresh reading skips the other sources.
  const uint8_t primary = settings.sat.iRoomSource;
  const bool thermostatFirst = (primary == SAT_ROOMSRC_THERMOSTAT) && satRoomTempValid(satThermostatRoomTemp());
  if (!thermostatFirst) {
    float v;
    if (primary != SAT_ROOMSRC_AUTO && primary != SAT_ROOMSRC_THERMOSTAT && satTryRoomSource(primary, &v)) return v;
    static const uint8_t kAutoOrder[3] = { SAT_ROOMSRC_BLE, SAT_ROOMSRC_AREAS, SAT_ROOMSRC_EXTERNAL };
    for (uint8_t k = 0; k < 3; k++) {
      if (kAutoOrder[k] != primary && satTryRoomSource(kAutoOrder[k], &v)) return v;
    }
  }
  float otRoom = satThermostatRoomTemp();  // OT message ID 24, NaN when never seen or stale
  const bool trGhost = isnan(otRoom);

  // Task #21: If in fallback mode and OT room temp is invalid, use thermal estimation
  if (state.sat.bFallbackActive && (otRoom < -10.0f || otRoom > 50.0f)) {
    if (state.sat.iLastKnownRoomMs > 0) {
      float outside = satGetOutsideTemp();
      _sat_roomSrc = 'F';
      return satEstimateRoomTemp(outside);
    }
    // No last-known data either -- nothing valid to return.
    _sat_roomSrc = 'N';
    return NAN;
  }

  // TASK-521: ghost-Tr final guard. If no other source returned, and Tr has never been
  // observed as non-zero, return NAN so the control loop treats the room temperature as lost
  // (curve only) instead of driving the PID against a bogus 0.0 reading.
  if (trGhost) { _sat_roomSrc = 'N'; return NAN; }

  _sat_roomSrc = 'T';
  return otRoom;
}

// TASK-3007 (ADR-291): the same value /api/v2/sat/status reports as room_temp, NAN when no source has a usable reading.
float satRoomForHistory()
{
  const float v = satGetRoomTemp();
  if (_sat_roomSrc == 'T' && otValueReplayed(24)) return NAN;   // TASK-3855: the room of a recording is not stored
  return satRoomTempUsable(v) ? v : NAN;
}

// TASK-3021 (entries 460, 461, 485), TASK-3772 (ADR-379, entry 699): the frost guard. When the room is at or below 6.0 C and no request for
// heat reaches the boiler, the gateway asks for heat itself, CS=30 with CH=1, until the room is back at 7.0 C. "No request" means: SAT is off
// or has handed the boiler back, no user CS= of 8 C or more is in force, and a connected thermostat asks for no heat or is overruled by a user
// CS= below 8 C. While SAT controls, the guard only keeps its state and SAT sends the 30 C (ADR-381, entry 700: satFrostLifts()).
// It never starts without a valid room temperature; when that falls away, a guard that is on goes on until 6 hours after the
// last reading (ADR-379 point 8).
// One output for both boards: the CS=/CH= commands through addCommandToQueue(), which the
// PIC (gateway.asm 6.6 readstatus :2712-2742, CH enable only while a CS= is in force) and OT-Direct (otdEffectiveMasterFlags,
// the MsgID 1 override) both turn into CH enable on with a 30 C flow setpoint. Fixed values without a setting (entry 485).
// Implementation choices (NOT in the register; ours, TASK-3021): monitor mode does nothing; a 60 s grace after boot for a
// thermostat to show itself (with SAT on its own boot silence); a user CS= of 8 C or more wins for 130 s; no action while a hand-back
// is pending or while flashing; evaluation every 5 s; CS=30 and CH=1 repeated about every 30 s.
static const float    SAT_FROST_ON_C          = 6.0f;
static const float    SAT_FROST_OFF_C         = 7.0f;
static const float    SAT_FROST_ASK_C         = 10.0f;     // a thermostat that wants nothing sends 10 C or less, or CH enable off (ADR-379 point 1)
static const uint32_t SAT_FROST_BOOT_GRACE_MS = 60000UL;   // a thermostat that is there gets 60 s to show itself after boot
static const uint32_t SAT_FROST_USER_CS_MS    = 130000UL;  // a user CS= of 8 C or more counts this long (PIC expiry is up to ~126 s)
static const uint32_t SAT_FROST_EVAL_MS       = 5000UL;
// ADR-379 points 4 and 8 (TASK-3771): a reading counts for 5 minutes. When it falls away, a guard that is on goes on until 6 hours
// after the last reading; that is 5 h 55 min after the last evaluation with a valid temperature, which can be 5 minutes old by then.
static const uint32_t SAT_FROST_READING_MS    = 300000UL;
static const uint32_t SAT_FROST_HOLD_MS       = 21600000UL - SAT_FROST_READING_MS;

// --- satFrostGuard begin
// The hysteresis: on at room <= 6.0, off at room >= 7.0, in between it keeps its state; no room temperature means off.
static bool satFrostGuardStep(bool active, float room)
{
  if (isnan(room)) return false;
  if (room <= SAT_FROST_ON_C) return true;
  if (room >= SAT_FROST_OFF_C) return false;
  return active;
}

// Whether a CS= of 8 C or more from someone else (REST, MQTT, telnet) is in force now: SAT_FROST_USER_CS_MS after it was sent (it
// expires on both boards unless it is repeated).
static bool satFrostUserCsInForce(bool seen, float value, uint32_t ageMs)
{
  return seen && value >= 8.0f && ageMs < SAT_FROST_USER_CS_MS;
}

// A user CS= below 8 C asks for no heat and never expires (PIC gateway.asm CommandExpiry, OT-Direct otdCsc2ExpiryStamp); a CS=0 ends it.
// It does not keep the guard out, and the guard puts it back when it stops (ADR-379 point 5).
static bool satFrostUserCsLow(bool seen, float value)
{
  return seen && value > 0.0f && value < 8.0f;
}

// Whether SAT controls the setpoint (ADR-334, entries 608/609, TASK-3336): it is enabled and has not handed the boiler back (outside
// temperature missing, or flow temperature missing since TASK-3036). During a hand-back SAT sends nothing, so the guard acts as with SAT off.
// A safety stop counts as handed back too (TASK-3780): SAT sent CS=0 and sends nothing until it is switched on again.
// The OpenTherm-loss hand-back is not part of this (ADR-334 OQ5): without a link a CS=30 cannot reach the boiler.
static bool satFrostOwnerInput(bool satOwns, bool handedBack)
{
  return satOwns && !handedBack;
}

// Whether a connected thermostat asks for heat (ADR-379 point 1): CH enable on and a setpoint above 10.0 C. While one of the two has not
// come in since it appeared, it counts as asking, so the guard keeps its hands off.
static bool satFrostThermostatAsks(bool connected, bool statusSeen, bool chOn, bool setpointSeen, float setpoint)
{
  if (!connected) return false;
  if (!statusSeen || !setpointSeen) return true;
  return chOn && setpoint > SAT_FROST_ASK_C;
}

// One decision per evaluation, for SAT on, SAT off and handed back. While SAT controls, ENTER and DROP only change the state: SAT sends
// (ADR-381 point 5); a boiler fault ends it, and what a thermostat asks does not count. When SAT is turned on or off or hands back, a guard
// that is on stays on (point 8). A user CS= of 8 C or more owning the setpoint ends the guard without a command, so that setpoint stays.
// A thermostat that asks for heat, a room back at 7 C or a room temperature lost for SAT_FROST_HOLD_MS end it with a release.
// A user CS= that took the place of our CS=30 is answered here, so at most once per evaluation.
static SatFrostAction satFrostGuardDecide(const SatFrostIn& in)
{
  const bool cold = (in.active && isnan(in.room)) ? in.sinceRoomMs < SAT_FROST_HOLD_MS : satFrostGuardStep(in.active, in.room);
  if (in.satControls) {
    if (!in.mayAct || in.fault) return in.active ? SAT_FROST_DROP : SAT_FROST_NONE;
    if (in.hold || cold == in.active) return SAT_FROST_NONE;
    return cold ? SAT_FROST_ENTER : SAT_FROST_DROP;
  }
  if (in.otherOwner) return in.active ? SAT_FROST_DROP : SAT_FROST_NONE;
  if (in.hold) return SAT_FROST_NONE;
  const bool want = in.mayAct && (!in.thermostatAsks || in.userLowCs) && cold;
  if (!in.active) return want ? SAT_FROST_ENTER : SAT_FROST_NONE;
  if (!want) return SAT_FROST_RELEASE;
  return (in.csReplaced || in.sinceSendMs >= SAT_CS_REPEAT_MS) ? SAT_FROST_REPEAT : SAT_FROST_NONE;
}

// What the page shows (ADR-379 point 6), after the decision; active = the guard is on now. A thermostat that asks for heat does not count
// as "off": the guard is ready for the moment it stops asking.
static SatFrostState satFrostGuardStateOf(bool active, const SatFrostIn& in)
{
  if (active) return isnan(in.room) ? SAT_FROST_ST_ACTIVE_NO_ROOM : SAT_FROST_ST_ACTIVE;
  if (in.otherOwner || !in.mayAct || in.hold || (in.satControls && in.fault)) return SAT_FROST_ST_OFF;
  return isnan(in.room) ? SAT_FROST_ST_NO_ROOM : SAT_FROST_ST_READY;
}
// --- satFrostGuard end

static const char* satFrostStateName(SatFrostState st)
{
  switch (st) {
    case SAT_FROST_ST_ACTIVE:         return "active";
    case SAT_FROST_ST_ACTIVE_NO_ROOM: return "active_no_room_temp";
    case SAT_FROST_ST_READY:          return "ready";
    case SAT_FROST_ST_NO_ROOM:        return "no_room_temp";
    default:                          return "off";
  }
}

static const char* satFrostRoomSourceName(uint8_t src)
{
  switch (src) {
    case SAT_ROOMSRC_BLE:        return "ble";
    case SAT_ROOMSRC_EXTERNAL:   return "external";
    case SAT_ROOMSRC_THERMOSTAT: return "thermostat";
    default:                     return "none";
  }
}

static volatile bool     _sat_frostUserCsSeen     = false;
static volatile float    _sat_frostUserCsValue    = 0.0f;
static volatile uint32_t _sat_frostUserCsMs       = 0;
static volatile bool     _sat_frostUserCsReplaced = false;   // it came in after the guard's last CS=30, or SAT let go of the setpoint
static SatFrostThermostat _sat_frostTh;

// Called by addCommandToQueue() for every CS= that is not SAT's own (any task; single-word stores).
void satNoteExternalCS(const char* value)
{
  _sat_frostUserCsValue    = (value != nullptr) ? strtof(value, nullptr) : 0.0f;
  _sat_frostUserCsMs       = millis();
  _sat_frostUserCsSeen     = true;
  _sat_frostUserCsReplaced = true;
}

// Called by processOT() for a MsgID 0, 1 or 24 frame of the thermostat itself (a T line; ADR-379 point 2). It also arrives while the
// gateway sends something else to the boiler.
void satFrostOnThermostatFrame(uint8_t id, uint8_t type, uint16_t value)
{
  const float f88 = (float)(int16_t)value / 256.0f;
  if (id == OT_Statusflags && type == OT_READ_DATA) {
    _sat_frostTh.chOn       = (value & 0x0100) != 0;
    _sat_frostTh.statusSeen = true;
  } else if (id == OT_TSet && type == OT_WRITE_DATA) {
    _sat_frostTh.setpoint     = f88;
    _sat_frostTh.setpointSeen = true;
  } else if (id == OT_Tr && type == OT_WRITE_DATA && value != 0) {   // exactly 0.0 can be a thermostat that measured nothing (ADR-398)
    _sat_frostTh.room     = f88;
    _sat_frostTh.roomMs   = millis();
    _sat_frostTh.roomSeen = true;
  }
}

// TASK-3771: the guard's own copy of the external room temperature. Only a live message writes it: REST, or MQTT without the retained flag. A
// retained value can be of any age, so it does not start the guard, does not renew its 6 hours and does not take the place of a live one.
static volatile bool     _sat_frostExtSeen = false;
static volatile float    _sat_frostExtTemp = 0.0f;
static volatile uint32_t _sat_frostExtMs   = 0;
static uint8_t           _sat_frostRoomSrc = 0;   // SAT_ROOMSRC_* of the last valid room temperature

// The user switched off the source of the last valid room temperature: then a guard that is on stops at once instead of after 6 hours
// (ADR-396, Robert 2026-12-24). Another choice of room source or of BLE sensor is not "switched off".
static bool satFrostRoomSourceOff()
{
  return (_sat_frostRoomSrc == SAT_ROOMSRC_EXTERNAL && !settings.sat.bUseExternalTemp) ||
         (_sat_frostRoomSrc == SAT_ROOMSRC_BLE      && !settings.sat.bBleEnable);
}

// The room temperature the guard uses (ADR-379 point 4): the source the user chose, if that is BLE, external or thermostat, then the
// chosen BLE sensor, the external value, the thermostat's own MsgID 24. A measured value without simulation or fallback estimate, and
// without changing _sat_roomSrc (sat/room_temp_source reports SAT's own choice). The first valid one counts, not the coldest. No averaged
// areas: an average can hide a cold room. NAN with *srcOut 0 when there is none: the guard does not start. Each counts for 5 minutes, the
// external value also when SATsensormaxage is longer. Every time is checked on every evaluation, also when another source is first: a value
// that nobody asks for would look new again when millis() is back at its time, 49.7 days later.
static float satFrostRoomTemp(uint8_t* srcOut)
{
  const char keepSrc = _sat_roomSrc;
  float v = NAN;
  *srcOut = 0;
  satEndOldExternalTemp();                 // SAT's value
  const uint32_t extMs    = _sat_frostExtMs;   // the guard's own; read before millis(), see satExternalTempExpired()
  const uint32_t extMaxMs = (settings.sat.iSensorMaxAgeS < SAT_FROST_READING_MS / 1000UL) ? settings.sat.iSensorMaxAgeS * 1000UL : SAT_FROST_READING_MS;
  if (_sat_frostExtSeen && (uint32_t)(millis() - extMs) > extMaxMs) _sat_frostExtSeen = false;
  const uint32_t thMs = _sat_frostTh.roomMs;
  if (_sat_frostTh.roomSeen && (uint32_t)(millis() - thMs) > SAT_FROST_READING_MS) _sat_frostTh.roomSeen = false;
  auto tryFresh = [&v](uint8_t src) {
    if (src == SAT_ROOMSRC_THERMOSTAT) {
      if (!_sat_frostTh.roomSeen) return false;
      v = _sat_frostTh.room;
    } else if (src == SAT_ROOMSRC_EXTERNAL) {
      if (!settings.sat.bUseExternalTemp || !_sat_frostExtSeen) return false;
      v = _sat_frostExtTemp;
    } else if (!satTryRoomSource(src, &v)) {
      return false;
    }
    return v > -50.0f && v <= 50.0f;   // wider than satRoomTempValid(): a room below -10 C is no reason to stay off
  };
  const uint8_t order[4] = { settings.sat.iRoomSource, SAT_ROOMSRC_BLE, SAT_ROOMSRC_EXTERNAL, SAT_ROOMSRC_THERMOSTAT };
  for (uint8_t k = 0; k < 4 && *srcOut == 0; k++) {
    const uint8_t src = order[k];
    if (src != SAT_ROOMSRC_BLE && src != SAT_ROOMSRC_EXTERNAL && src != SAT_ROOMSRC_THERMOSTAT) continue;   // auto or areas chosen
    if (tryFresh(src)) *srcOut = src;
  }
  _sat_roomSrc = keepSrc;
  return *srcOut ? v : NAN;
}

static bool     _sat_frostActive  = false;
static uint32_t _sat_frostSendMs  = 0;
static uint32_t _sat_frostRoomMs  = 0;   // last evaluation with a valid room temperature
static uint32_t _sat_frostEvalMs  = 0;

static bool satFrostSend(const char* cmd)
{
  return addCommandToQueue(cmd, strlen(cmd), false, 0, true) != CmdQueueResult::Dropped;
}

// CH=1 goes with every CS=30 (ADR-379 point 9): a CH=0 from someone else stays in force on both boards until a CH=1.
static bool satFrostSendHeat()
{
  _sat_frostUserCsReplaced = false;   // before the send: a CS= that comes in meanwhile sets it again
  if (satFrostSend("CS=30.0") && satFrostSend("CH=1")) return true;
  _sat_frostUserCsReplaced = true;    // one of the two was refused (queue full): again at the next evaluation, not after the 30 s repeat
  return false;
}

// TASK-3945 (entry 708, ADR-433): the PWM pause that sends the calculated setpoint with CH=0; request is that setpoint. bHeatingOff: the cold
// cutoff, summer simmer, closed valves and a boiler fault keep their 10. One rule for the control tick and for satFrostSatEdge() (TASK-3979).
static bool satOptionAPause(float request)
{
  return state.sat.bCsNotDeliveredSeen && !settings.sat.bSimulation && !satFrostLifts() && !state.sat.bHeatingOff &&
         state.sat.eControlMode == SAT_MODE_PWM && !state.sat.bPwmFlameRequested && satPwmDrivesSetpoint(request);
}

// The guard went on or off while SAT controls: SAT sends its values again now, raised or not, instead of at its next tick. Same gates as
// satCmdResend(). In the four states without a request SAT's own CS is fFinalSetpoint and its own CH is 0, except in the pause of satOptionAPause().
static void satFrostSatEdge()
{
  if (!state.sat.bNoHeatAsked || !_sat_cmdResendArmed || !state.sat.bLastSentValid || !state.sat.bActive || !hasOTCommandInterface()) return;
  if (OTcurrentSystemState.SlaveStatus & 0x05) return;
  if (satOptionAPause(_sat_requestedSetpoint)) {
    satSendCH(0);   // TASK-3979: before the CS, as in the control tick
    satSendCS(fminf(fmaxf(_sat_requestedSetpoint, SAT_MIN_SETPOINT), satEffectiveMaxSetpoint()));
    return;
  }
  satSendCS(satCapRepeatCS(state.sat.fFinalSetpoint));
  satSendCH(0);
}

static bool satBootSilenceOver();   // defined in the satRestart block below
static bool satBoilerFaultNow() { return (OTcurrentSystemState.SlaveStatus & 0x01) != 0; }

// Loop task, every satControlLoop() pass; evaluates every 5 s, and at once when the thermostat starts asking for heat while the guard is on.
static void satFrostGuardService()
{
  static bool prevAsks = false;
  const uint32_t now = millis();
  if (!state.otBus.bThermostatState) _sat_frostTh.statusSeen = _sat_frostTh.setpointSeen = false;   // gone: what it asked is forgotten
  const bool asks = satFrostThermostatAsks(state.otBus.bThermostatState, _sat_frostTh.statusSeen, _sat_frostTh.chOn,
                                           _sat_frostTh.setpointSeen, _sat_frostTh.setpoint);
  const bool startsAsking = asks && !prevAsks;
  prevAsks = asks;
  // SAT sends its own CS= (or a CS=0 at a hand-back), so a user CS= from before is not in force any more.
  if (satOwnsControlSetpoint()) _sat_frostUserCsSeen = false;
  if (!(startsAsking && _sat_frostActive) && _sat_frostEvalMs != 0 && (uint32_t)(now - _sat_frostEvalMs) < SAT_FROST_EVAL_MS) return;
  _sat_frostEvalMs = (now == 0) ? 1 : now;

  SatFrostIn in;
  uint8_t roomSrc = 0;
  in.active      = _sat_frostActive;
  in.room        = satFrostRoomTemp(&roomSrc);
  const bool monitorMode = state.otBus.bGatewayModeKnown && !state.otBus.bGatewayMode;
  // The boot clock, not millis(): that starts again at 0 every 49.7 days and paused a running guard for 60 s (TASK-3786).
  // With SAT enabled its own silence counts, from the first message to the boiler (entries 388 and 703; TASK-3780 AC5).
  const bool satOn = satOwnsControlSetpoint();
  const bool bootGraceOver = satOn ? satBootSilenceOver() : platformUptimeSeconds() >= SAT_FROST_BOOT_GRACE_MS / 1000UL;
  in.mayAct      = bootGraceOver && !monitorMode && !isFlashing();
  in.satControls = satFrostOwnerInput(satOn, state.sat.bOutsideTempMissing || state.sat.bFlowTempMissing || state.sat.bConfirmHandedBack || state.sat.bSafetyTripped);
  in.fault       = satBoilerFaultNow();
  in.hold        = _sat_releasePending || (in.satControls && !state.sat.bActive);
  static bool prevSatControls = false;
  if (prevSatControls && !in.satControls) _sat_frostUserCsReplaced = true;   // SAT let go: a guard that is on sends at once
  prevSatControls = in.satControls;
  in.thermostatAsks = asks;
  const float userCs = _sat_frostUserCsValue;
  in.otherOwner  = satFrostUserCsInForce(_sat_frostUserCsSeen, userCs, now - _sat_frostUserCsMs);
  in.userLowCs   = satFrostUserCsLow(_sat_frostUserCsSeen, userCs);
  in.csReplaced  = _sat_frostUserCsReplaced;
  in.sinceSendMs = now - _sat_frostSendMs;
  if (!isnan(in.room)) { _sat_frostRoomMs = now; _sat_frostRoomSrc = roomSrc; }
  in.sinceRoomMs = satFrostRoomSourceOff() ? SAT_FROST_HOLD_MS : now - _sat_frostRoomMs;   // switched off: the hold is over

  switch (satFrostGuardDecide(in)) {
    case SAT_FROST_ENTER:
      if (in.satControls || satFrostSendHeat()) {
        _sat_frostActive = true;
        _sat_frostSendMs = now;
        SATDebugTf(PSTR("SAT: frost guard on: room %.1f C (%s) <= %.1f C, %s asks for heat: CS=30 CH=1\r\n"),
                   in.room, satFrostRoomSourceName(roomSrc), SAT_FROST_ON_C, in.satControls ? "when SAT does not" : "nobody");
      }
      break;
    case SAT_FROST_REPEAT:
      if (satFrostSendHeat()) _sat_frostSendMs = now;   // CS= expires on both boards unless repeated
      break;
    case SAT_FROST_RELEASE: {
      char cmd[12] = "CS=0";                             // a user CS= below 8 C goes back, so "off" stays off; cut to tenths, 7.99 must not become 8.0
      if (in.userLowCs) snprintf_P(cmd, sizeof(cmd), PSTR("CS=%.1f"), floorf(userCs * 10.0f) / 10.0f);
      if (satFrostSend(cmd)) {
        _sat_frostActive = false;
        if (asks && !in.userLowCs) SATDebugTf(PSTR("SAT: frost guard off: the thermostat asks for heat, %s\r\n"), cmd);
        else if (isnan(in.room)) SATDebugTf(PSTR("SAT: frost guard off: no room temperature, %s\r\n"), cmd);
        else SATDebugTf(PSTR("SAT: frost guard off: room %.1f C, %s\r\n"), in.room, cmd);
      }
      break;
    }
    case SAT_FROST_DROP:
      _sat_frostActive = false;
      if (in.satControls) SATDebugTf(PSTR("SAT: frost guard off: room %.1f C, fault=%d\r\n"), in.room, (int)in.fault);
      else SATDebugTln(F("SAT: frost guard off: a user CS= controls the setpoint (no CS=0)"));
      break;
    default:
      break;
  }
  const bool shown = _sat_frostActive && !(in.satControls && state.sat.bOtLinkLost);   // no link: nobody can send CS=30, so it is not shown as on
  const bool edge = in.satControls && state.sat.bFrostGuardActive != shown;
  state.sat.bFrostGuardActive  = shown;
  if (edge) satFrostSatEdge();
  state.sat.eFrostGuardState   = satFrostGuardStateOf(shown, in);
  state.sat.fFrostGuardRoom    = in.room;
  state.sat.iFrostGuardRoomSrc = roomSrc;
}

// TASK-3011: SATroomsource as a name (MQTT state sat/room_source, REST) and back. A number 0..4 or a name is accepted;
// anything else keeps the current value.
const char* satPrimaryRoomSourceName(uint8_t src)
{
  switch (src) {
    case SAT_ROOMSRC_THERMOSTAT: return "thermostat";
    case SAT_ROOMSRC_EXTERNAL:   return "external";
    case SAT_ROOMSRC_BLE:        return "ble";
    case SAT_ROOMSRC_AREAS:      return "areas";
    default:                     return "auto";
  }
}

uint8_t satRoomSourceParse(const char* v, uint8_t current)
{
  if (v == nullptr) return current;
  while (*v == ' ') v++;
  if (*v >= '0' && *v <= '9') {
    const int n = atoi(v);
    return (n >= 0 && n <= SAT_ROOMSRC_MAX) ? (uint8_t)n : current;
  }
  for (uint8_t i = 0; i <= SAT_ROOMSRC_MAX; i++) {
    if (strcasecmp(v, satPrimaryRoomSourceName(i)) == 0) return i;
  }
  return current;
}

// --- satOutside begin
//=== Get Outside Temperature (external, OT bus, weather, restored) ===
// TASK-1390 / TASK-1482 / TASK-1501, Sergeant D entries 56, 57, 126, 139: an outside temperature is valid while it
// is younger than 1 hour, whatever its source; with none SAT hands back (satRestartOutsideStep()). The external
// value (MQTT/REST) wins for its whole valid hour. Order, first match wins:
//   1. external (MQTT/REST) younger than 1 h;
//   2. MsgID 27 stamped less than 1 h ago (state.otBus.iToutsideBoilerMs), when not 0.0: a live boiler Read-Ack or the
//      gateway's own R Write-Data 27 (TASK-1896, otFrameIsFreshOutsideTemp() in OTGW-Core.ino);
//   3. weather fetched less than 1 h ago;
//   4. MsgID 27 0.0 stamped less than 1 h ago (a real 0 C reading);
//   5. the value restored from the PID state file at boot, measured less than 1 h ago (entry 126).
// Simulation comes before all of them.
// A PS=1 summary repeats stored values with no age (ADR-181), so it never stamps MsgID 27.
// No side effects: the REST snapshot (async_tcp) and the MQTT publish call this too.
// Returns false with the bus value (0.0 without a sensor) when no source is valid.
static const uint32_t SAT_OUTSIDE_VALID_MS = 3600000UL;   // entry 57: old after 1 hour
// TASK-1521: which source the last resolve used, for the SATTICK osrc field: S simulation, E external (MQTT/REST),
// O OpenTherm MsgID 27, W weather service, R restored from flash, N none valid.
static char _sat_outsideSrc = 'N';

// MsgID 27 counts as an outside temperature only while it was stamped less than 1 h ago. otFrameIsFreshOutsideTemp()
// (OTGW-Core.ino, TASK-1896) stamps iToutsideBoilerMs on a boiler Read-Ack 27 and on the gateway's own R Write-Data 27
// (a PIC DS18B20 or OT= value), never on an A frame, a replay, a parity error or a PS=1 summary. Shared by
// satResolveOutsideTemp() and weatherLoop() (TASK-1897), so the weather fetch is skipped only when SAT really uses MsgID 27.
static bool satOtOutsideFresh(uint32_t nowMs)
{
  return state.otBus.iToutsideBoilerMs != 0 &&
         (uint32_t)(nowMs - state.otBus.iToutsideBoilerMs) < SAT_OUTSIDE_VALID_MS;
}

// The weather fallback is fetched before MsgID 27 runs out (marceld beta.361, 2026-11-17): weatherLoop() skipped every
// fetch while MsgID 27 was fresh, so the weather value was stale or never fetched when the MsgID 27 stamp reached 1 h,
// all sources expired together and SAT handed the boiler back mid-burn, to resume 0.4 s later on the first weather
// fetch. True while the stamp stays fresh for at least SAT_OUTSIDE_PREFETCH_MS more; in that last stretch
// weatherLoop() fetches as usual, so entry 57's "no fresh value from any source" only holds when no source is fresh.
static const uint32_t SAT_OUTSIDE_PREFETCH_MS = 600000UL;   // 10 min before MsgID 27 expires
static bool satOtOutsideFreshAhead(uint32_t nowMs)
{
  return state.otBus.iToutsideBoilerMs != 0 &&
         (uint32_t)(nowMs - state.otBus.iToutsideBoilerMs) < SAT_OUTSIDE_VALID_MS - SAT_OUTSIDE_PREFETCH_MS;
}

static bool satResolveOutsideTemp(float* out, uint32_t* sampleMs)
{
  const uint32_t nowMs = millis();
  *sampleMs = nowMs;
  if (settings.sat.bSimulation) { *out = state.sat.fSimOutdoorTemp; _sat_outsideSrc = 'S'; return true; }
  const bool extSet = state.sat.bExternalOutdoorValid;
  const uint32_t extAge = (uint32_t)(nowMs - state.sat.iExternalOutdoorLastMs);
  const float otVal = OTcurrentSystemState.Toutside;
  const bool otFresh = satOtOutsideFresh(nowMs);
  const bool wxFresh = state.sat.weather.bValid && state.sat.weather.iLastUpdateMs != 0 &&
                       (uint32_t)(nowMs - state.sat.weather.iLastUpdateMs) < SAT_OUTSIDE_VALID_MS;
  if (extSet && extAge < SAT_OUTSIDE_VALID_MS) { *out = state.sat.fExternalOutdoor; *sampleMs = state.sat.iExternalOutdoorLastMs; _sat_outsideSrc = 'E'; return true; }
  if (otFresh && otVal != 0.0f) { *out = otVal; *sampleMs = state.otBus.iToutsideBoilerMs; _sat_outsideSrc = 'O'; return true; }
  if (wxFresh) { *out = state.sat.weather.fTemperature; *sampleMs = state.sat.weather.iLastUpdateMs; _sat_outsideSrc = 'W'; return true; }
  if (otFresh) { *out = otVal; *sampleMs = state.otBus.iToutsideBoilerMs; _sat_outsideSrc = 'O'; return true; }
  if (state.sat.bRestoredOutdoorValid &&
      (uint32_t)(nowMs - state.sat.iRestoredOutdoorMs) < SAT_OUTSIDE_VALID_MS) {
    *out = state.sat.fRestoredOutdoor; *sampleMs = state.sat.iRestoredOutdoorMs; _sat_outsideSrc = 'R'; return true;
  }
  *out = otVal;
  _sat_outsideSrc = 'N';   // none valid
  return false;
}

static bool satOutsideTempFresh()
{
  float v; uint32_t ms;
  return satResolveOutsideTemp(&v, &ms);
}

// TASK-3254: where the outside temperature of the last resolve came from, for sat/outside_src and /api/v2/sat/status. A value
// that a person or a sensor supplied (simulation, external push, OpenTherm MsgID 27) is "sensor"; the weather fetch is
// "weather" (the only source the web UI credits to Open-Meteo); "none" when no source is valid. A value restored from flash
// after a restart (R) is "none": its original source is not kept, so nothing is credited to the weather service for it.
static const char* satOutsideSourceName()
{
  switch (_sat_outsideSrc) {
    case 'S': case 'E': case 'O': return "sensor";
    case 'W': return "weather";
    default:  return "none";
  }
}

static float satGetOutsideTemp()
{
  float v; uint32_t ms;
  satResolveOutsideTemp(&v, &ms);
  return v;
}

// Entry 126 (TASK-1482): satSavePidState() appends the last valid outside temperature and the wall-clock time
// it was measured, so a restart within the hour resumes without waiting for a new weather fetch. Only with a
// set clock and outside simulation. Returns the new length; buf keeps room for the closing brace.
static int satPidStateAppendOutside(char* buf, int n, size_t size, time_t ts)
{
  float outside; uint32_t sampleMs;
  if (n <= 0 || ts < 1000000L || settings.sat.bSimulation || !satResolveOutsideTemp(&outside, &sampleMs)) return n;
  const unsigned long measuredTs = (unsigned long)ts - (unsigned long)((uint32_t)(millis() - sampleMs) / 1000UL);
  int m = snprintf_P(buf + n, size - n - 1, PSTR(",\"ot\":%.2f,\"ots\":%lu"), outside, measuredTs);
  if (m > 0 && (size_t)(n + m) < size - 2) return n + m;
  buf[n] = '\0';
  return n;
}
// --- satOutside end

//=====================================================================
//=== SAT boiler-side wrappers (TASK-795: simulation contract) ===
//=== Return synthetic state when bSimulation, otherwise the real OT bus. ===
//=== Mirrors the satGetRoomTemp()/satGetOutsideTemp() pattern above.     ===
//=== The simulation-contract ADR is authored in commit 3 (plan §15).    ===
//=====================================================================

// Sensor noise (TASK-799 / plan §12 F4). Returns a ± noise offset in °C when the
// sensor_noise scenario is active, else 0. Applied at the wrapper read so it is
// transient per-read and never written back into the model (cannot accumulate).
// Cheap deterministic LCG (Numerical Recipes constants) — no heavy RNG lib.
static float satSimNoiseOffset()
{
  if (!settings.sat.bSimulation || state.sat.iSimNoiseExpiryMs == 0) return 0.0f;
  state.sat.iSimNoiseLcg = state.sat.iSimNoiseLcg * 1664525U + 1013904223U;
  // top 16 bits -> [-1, +1)
  float u = ((float)(state.sat.iSimNoiseLcg >> 16) / 32768.0f) - 1.0f;
  return u * state.sat.fSimNoiseAmplitudeC;
}

// Flow (MsgID 25) and return (MsgID 28) feed validity (TASK-1412.5). The boiler replies stamp state.otBus.feedTboiler / feedTret in
// processOT() (SATboilerFeed.h); these windows decide how old a valid sample may be.
//  - flow: a flow temperature invalid or stale for 60 s counts as missing (Sergeant D entry 218, QD-6 A, with N set to 60 s by entry 241,
//    QD-6b A: a field capture shows MsgID 25 gaps up to 40.8 s). Missing is the 0.0 sentinel the PWM and control code already
//    reads as "no flow temperature": PWM idle, the continuous setpoint (thermo-nova pwm.py:122-128, heating_control.py:149-150).
//  - return: a return temperature invalid or absent for 5 minutes counts as no return temperature (entry 217, QD-5 A), so the
//    flow + 18 start-up of entries 45 and 149 applies (thermo-nova only knows "missing": no flame-off hold, heating_control.py:393-395).
//    A valid board return sensor reading ('R', PR=E) counts as a return temperature for the same 5 minutes.
// A live link does not make a feed fresh: iBoilerLastSeenMs is whole-link liveness and plays no part here.
static const uint32_t SAT_FLOW_VALID_MS   = 60000UL;
// A boot whose MsgID 25 was never received counts as missing only after this long from the boot: SAT's own PM=25 (SATpm25Poll.h) can
// start at SAT_PM25_THERMOSTAT_QUIET_MS = 300 s on a PIC board whose thermostat never reads it and needs one valid sample (60 s) to be
// class fresh. tests/test_sat_flow_missing_handback_3036.py guards that this stays at least the sum of both.
static const uint32_t SAT_FLOW_NEVER_GRACE_MS = 360000UL;
static const uint32_t SAT_RETURN_VALID_MS = 300000UL;

static SatFeedClass satFlowFeedClass()
{
  if (settings.sat.bSimulation) return SatFeedClass::Valid;   // the simulation models both temperatures
  return satFeedClassify(state.otBus.feedTboiler, millis(), SAT_FLOW_VALID_MS, isBoilerMsgIdUnsupportedRead(25),
                         OTcurrentSystemState.Tboiler);
}

bool satFlowUsable() { return satFeedClassIsFresh(satFlowFeedClass()); }

static SatFeedClass satReturnFeedClass()
{
  if (settings.sat.bSimulation) return SatFeedClass::Valid;
  return satFeedClassify(state.otBus.feedTret, millis(), SAT_RETURN_VALID_MS, isBoilerMsgIdUnsupportedRead(28),
                         OTcurrentSystemState.Tret);
}

// The OpenTherm MsgID 28 feed is fresh or the board sensor gave a reading in the last 5 minutes.
static bool satReturnFresh()
{
  return satFeedClassIsFresh(satReturnFeedClass()) || picBoardTretValid();
}

// TASK-1590: where the return temperature of satGetReturnTemp() comes from, for the SATTICK rsrc field. The same two
// tests as satReturnFresh(), in the same order: OT = a fresh MsgID 28 feed, BRD = only the PIC board sensor (PR=E), - = none.
static const char *satReturnSourceText()
{
  if (satFeedClassIsFresh(satReturnFeedClass())) return "OT";
  return picBoardTretValid() ? "BRD" : "-";
}

// Not fresh, and for long enough: 5 minutes since the last valid sample, or since boot when there never was one.
static bool satReturnMissingLong()
{
  if (satReturnFresh()) return false;
  const SatBoilerFeed &f = state.otBus.feedTret;
  return satFeedAgeMs(f, millis()) >= SAT_RETURN_VALID_MS;
}

// Age (ms) of the last valid sample for the SAT log; 0xFFFFFFFF = none since boot.
static uint32_t satFlowSampleAgeMs()
{
  if (settings.sat.bSimulation) return 0;
  return state.otBus.feedTboiler.sampleMs ? satFeedAgeMs(state.otBus.feedTboiler, millis()) : 0xFFFFFFFFUL;
}

static uint32_t satReturnSampleAgeMs()
{
  if (settings.sat.bSimulation) return 0;
  return state.otBus.feedTret.sampleMs ? satFeedAgeMs(state.otBus.feedTret, millis()) : 0xFFFFFFFFUL;
}

// 0.0 when the flow temperature is missing (never received, Data-Invalid, Unknown-DataID or older than SAT_FLOW_VALID_MS).
static float satGetFlowTemp()
{
  if (settings.sat.bSimulation) return state.sat.fSimFlowTemp + satSimNoiseOffset();
  return satFeedClassIsFresh(satFlowFeedClass()) ? OTcurrentSystemState.Tboiler : 0.0f;     // OT MsgID 25 (flow water temp)
}

// 0.0 when there is no return temperature to use (see satReturnFresh()); the stored Tret may hold a value from either source.
static float satGetReturnTemp()
{
  if (settings.sat.bSimulation) return state.sat.fSimReturnTemp + satSimNoiseOffset();
  return satReturnFresh() ? OTcurrentSystemState.Tret : 0.0f;        // OT MsgID 28 (return water temp) or the board sensor
}

// A boiler without a return temperature (TASK-1371, Sergeant D entries 84, 135, 217): no return temperature to use, from either
// source (satReturnFresh()), AND one of
//  (1) MsgID 28 was answered Unknown-DataID (provisional, "for now") and it is settled that no board sensor gives a reading, at
//      once, or
//  (2) the return temperature has been invalid or absent for 5 minutes (entry 217, QD-5 A): Data-Invalid, no reply, or the last
//      valid sample or board reading older than 5 minutes (satReturnMissingLong()).
// Only this boiler type gets the flow-based start-up hold, the CS/PM=25 flood and MI=500; every other boiler keeps thermo-nova's
// hold from the return temperature. The simulation models a return temperature, so it never counts.
// Path (1) needs evidence from THIS boot (our implementation choice: entry 84 open point 1, whether the PIC or OT-Direct reads
// MsgID 28 at all, is not settled; points 2 and 3 are settled by entries 135 and 217):
// the Unknown-DataID verdict is restored from /ot-boiler.json at boot, but the sensor readout (PR=D, PR=E every 60 s) is not,
// so a restored verdict alone would wrongly count a board with an 'R' sensor for its first minutes.
// Until path (1) or (2) holds, and while there is no return temperature at all (the first 5 minutes after boot, before a MsgID 28
// answer), the flame-off hold keeps the previous CS (entry 263, satApplyPWM(); thermo-nova heating_control.py:392-395).
//  (a) a boiler frame of this boot confirmed Unknown-DataID for MsgID 28 (boilerMsgId28UnknownConfirmed()),
//  (b) it is settled that no board sensor gives a reading: no valid reading in the last 5 minutes and, when the PR=E poll runs,
//      at least one poll result of this boot (picBoardTretAbsent()).
static bool satNoReturnTemp()
{
  if (settings.sat.bSimulation) return false;
  // TASK-3151.4 point i (Sergeant D entry 532, Q-216a A; Alexwijn/SAT 5.1.0 heating_control.py:605-613): a MsgID 28 reply that reads exactly
  // 0.0 counts as missing, so the flame-off hold and the start-up use the flow temperature. A board sensor reading (PR=E) still counts.
  if (satReturnFeedClass() == SatFeedClass::FreshZero && !picBoardTretValid()) return true;
  if (satReturnFresh()) return false;
  if (isBoilerMsgIdUnsupportedRead(28) && boilerMsgId28UnknownConfirmed() && picBoardTretAbsent()) return true;
  return satReturnMissingLong();
}

static bool satIsFlameOn()
{
  if (settings.sat.bSimulation) return state.sat.bSimFlameOn;
  return (OTcurrentSystemState.Statusflags & 0x08) != 0;  // status bit 3 = flame
}

static uint8_t satGetActualModulation()
{
  if (settings.sat.bSimulation) return state.sat.iSimModulation;
  return (uint8_t)OTcurrentSystemState.RelModLevel;  // OT MsgID 17 (rel. modulation %)
}

//=====================================================================
//=== Bus-transmit gate (TASK-795 plan §4.1 + §4.3) ===
//=== Returns true when the caller must NOT emit on the boiler-side bus. ===
//=== Side effect (idempotent): records the would-be command for the    ===
//=== §4.3 trace (telnet + state) so the user sees what the regulator    ===
//=== decided even though nothing physically left the device.            ===
//=====================================================================
// cmd:    short ASCII of what would have gone out (e.g. "CS=42.5" or
//         "MID=24 VAL=4200"); caller formats, helper does not allocate.
// source: PROGMEM literal naming the call site ("loop", "gateway", "probe"...).
// Non-static + prototyped in OTGW-firmware.h: called cross-file from
// OTDirect.ino / OTGW-Core.ino, which concatenate ahead of this file.
bool satSimulationBlocksBusTx(const char* cmd,
                              const __FlashStringHelper* source)
{
  if (!(state.debug.bOTGWSimulation || settings.sat.bSimulation)) return false;
  const char* tag = settings.sat.bSimulation ? "SAT-SIM" : "OTGW-SIM";
  SATTraceTf(PSTR("%s trace: %s (src=%S)\r\n"), tag, cmd ? cmd : "", source);
  // TASK-818: no per-tx WS event here — it fired ~10x/sec and flooded the
  // live-log. Isolation is already visible via the telnet trace above, the
  // last-blocked-cmd + trace ring below (SAT dashboard), and the TASK-815
  // sim-start narration ("no bus traffic").
  if (settings.sat.bSimulation && cmd) {
    strlcpy(state.sat.sLastBlockedCmd, cmd, sizeof(state.sat.sLastBlockedCmd));
    state.sat.iLastBlockedCmdMs = millis();
    // TASK-801 F6: also push into the trace ring (newest at head).
    const uint8_t ring = (uint8_t)(sizeof(state.sat.iSimTraceMs) / sizeof(state.sat.iSimTraceMs[0]));
    strlcpy(state.sat.sSimTraceCmd[state.sat.iSimTraceHead], cmd, sizeof(state.sat.sSimTraceCmd[0]));
    state.sat.iSimTraceMs[state.sat.iSimTraceHead] = state.sat.iLastBlockedCmdMs;
    state.sat.iSimTraceHead = (uint8_t)((state.sat.iSimTraceHead + 1) % ring);
    if (state.sat.iSimTraceCount < ring) state.sat.iSimTraceCount++;
  }
  return true;
}

//=====================================================================
//=== Availability gate (TASK-795 plan §4.2) ===
//=== Simulation requires boiler-absence. A standalone bench rig with  ===
//=== no boiler is the intended use case. The moment a real boiler     ===
//=== answers the bus, simulation is forcibly disabled.                ===
//=====================================================================
// Real boiler-slave presence. Reads a DIFFERENT signal than the synthetic
// boilerOnline that probeOTBus()/loopback raise during simulation, so
// synthetic-online cannot feed back and self-disable sim (plan §4.2 dual-signal
// rule). PIC path: otRealBoilerSeenRecently() (a boiler B frame within 30 s that
// is neither an OT-direct loopback answer nor a replayed /otgw_simulation.log
// line, OTGW-Core; bBoilerState counts both, TASK-1138 and TASK-1185), read only
// while OT-direct is not the transport. OT-direct path: otDirectBoilerPresent()
// (boiler answered MsgID 3, loopback excluded).
// Capability-gated via HAS_* flags per the ESP abstraction rules — no raw
// platform ifdefs.
// Non-static + prototyped in OTGW-firmware.h: the REST 409 guard and the MQTT
// enable-reject (both concatenated ahead of this file) call it cross-file.
// TASK-802 F7 path A: test-only override so the §4.2 availability gate is
// self-verifiable on the bench WITHOUT a physical boiler. There is no software
// path from the network into otBoilerCacheValid[]/bBoilerState (the TCP bridge
// relays to the PIC, it does not inject boiler responses), so a host emulator
// cannot trip the gate over the wire. This flag lets a REST call assert
// "a real boiler is present" so TASK-795 AC#8/#9/#10 (edge auto-disable, REST
// 409, MQTT enable-reject) can be exercised. Transient (never persisted); a
// reboot clears it. Trusted-LAN only, like the rest of the admin surface.
static bool satDebugForceBoilerPresent = false;

bool satBoilerHardwarePresent()
{
  if (satDebugForceBoilerPresent) return true;  // TASK-802 F7-A test override
#if HAS_PIC
  // Not bBoilerState: it counts loopback and replayed B frames, and simulation
  // must not switch itself off on those (TASK-1185). On a combo board running
  // OT-direct, otDirectBoilerPresent() below decides alone.
  if (!isOTDirectEnabled() && otRealBoilerSeenRecently()) return true;
#endif
#if HAS_DIRECT_OT
  if (otDirectBoilerPresent()) return true;
#endif
  return false;
}

// TASK-802 F7 path A setter. When asserting presence, also trip the §4.2 edge
// (satNotifyBoilerFrameSeen raises the deferred flag iff sim is active), so the
// "boiler appeared -> simulation off" teardown runs within ~1s exactly as a
// real boiler frame would. Clearing the flag just removes the override.
void satSetDebugForceBoilerPresent(bool on)
{
  satDebugForceBoilerPresent = on;
  if (on) satNotifyBoilerFrameSeen();
}

// Complete teardown when a real boiler appears while sim is active. One-way:
// re-enabling needs boiler-absence again (reboot with no boiler, or the bus
// layer clears its presence signal). Deferred out of the slave-RX edge hook
// (which is interrupt-adjacent) into satControlLoop via bBoilerDetectedFlag, so
// the heavy writeSettings() flush runs in cooperative context. Idempotent.
static void satOnBoilerDetected()
{
  if (!settings.sat.bSimulation) return;  // already off — nothing to tear down

  settings.sat.bSimulation = false;
  writeSettings(false);                   // LittleFS flush — survives reboot

  // Tear down synthetic boiler state; adopt the real readings.
  state.sat.bSimFlameOn        = false;
  state.sat.iSimModulation     = 0;
  state.sat.fSimFlowTemp       = OTcurrentSystemState.Tboiler;
  state.sat.fSimReturnTemp     = OTcurrentSystemState.Tret;
  state.sat.iSimFlameOnSinceMs = 0;
  state.sat.iSimFlameOffSinceMs = 0;
  state.sat.iSimLastUpdateMs   = 0;       // forces re-init if user re-enables later
  state.sat.sLastBlockedCmd[0] = '\0';    // the §4.3 trace's meaning ends with sim
  state.sat.iLastBlockedCmdMs  = 0;
  state.sat.iSimTraceHead      = 0;       // TASK-801 F6: trace ring meaning ends with sim too
  state.sat.iSimTraceCount     = 0;

  OTDebugTln(F("SAT-SIM: boiler appeared on bus — simulation disabled completely"));
  sendEventToWebSocket_P('!', PSTR("SAT-SIM: boiler appeared, simulation off"));
  satNarrate_P(PSTR("Real boiler detected on bus: simulation disabled"));
  // MQTT state topic flips OFF on the next sat-publisher tick (shadow detects it).
}

// Edge hook — called from the slave-frame RX path of both transports. Cheap and
// interrupt-safe: just raises a flag if sim is active. Defers the real work
// (writeSettings) to satConsumeBoilerDetected() in the cooperative SAT loop.
void satNotifyBoilerFrameSeen()
{
  if (settings.sat.bSimulation) state.sat.bBoilerDetectedFlag = true;
}

// Drains the edge-hook flag in cooperative context (called from satControlLoop).
static void satConsumeBoilerDetected()
{
  if (!state.sat.bBoilerDetectedFlag) return;
  state.sat.bBoilerDetectedFlag = false;
  satOnBoilerDetected();
}

//=====================================================================
//=== External Input Handlers (called from MQTT/REST) ===
//=====================================================================
// retained: the MQTT broker sent it again after a reconnect and does not say how old it is. SAT uses it as a new value (Robert, 2026-12-24);
// the frost guard does not get it (ADR-396).
bool satHandleExternalTemp(const char* value, bool retained)
{
  if (!value || !*value) return false;
  char* endp = nullptr;
  float temp = strtof(value, &endp);
  if (endp == value || *endp != '\0') return false;  // non-numeric input
  if (temp > -50.0f && temp < 100.0f) {
    state.sat.fExternalTemp = temp;
    state.sat.iExternalTempLastMs = millis();
    state.sat.bExternalTempValid = true;   // after the time: the loop task may look in between
    if (!retained) {
      _sat_frostExtTemp = temp;
      _sat_frostExtMs   = millis();
      _sat_frostExtSeen = true;            // last, for the same reason
    }
    SATTraceTf(PSTR("SAT: external indoor temp set to %.1f°C\r\n"), temp);
    return true;
  }
  return false;
}

// --- PV-surplus boost handlers (TASK-640) ---
bool satHandlePvSurplus(const char* value)
{
  if (!value || !*value) return false;
  char* endp = nullptr;
  float w = strtof(value, &endp);
  if (endp == value || *endp != '\0') return false;  // non-numeric input
  if (w < 0.0f || w > 50000.0f) return false;
  state.sat.fExternalPvSurplusW = w;
  state.sat.bExternalPvSurplusValid = true;
  state.sat.iExternalPvSurplusLastMs = millis();
  SATTraceTf(PSTR("SAT: PV surplus set to %.0fW\r\n"), w);
  return true;
}

// satUpdatePvBoost — TASK-640. Called once per control cycle BEFORE the
// heating-curve calculation. Owns activation/deactivation logic including:
//   - stale-input expiry (iPvSurplusMaxAgeS)
//   - hold-time before activation
//   - 20% hysteresis on deactivation
//   - safety guards (safety_tripped, window_open, dhw_active)
//   - indoor temp ceiling
//   - max continuous duration + 30-min cooldown
// Never mutates settings.sat.fTargetTemp; only sets state.sat.fPvBoostAppliedC
// which is added to effectiveTarget by the caller.
static void satUpdatePvBoost()
{
  if (!settings.sat.bPvBoostEnabled) {
    state.sat.bPvBoostActive = false;
    state.sat.fPvBoostAppliedC = 0.0f;
    state.sat.iPvBoostStartedMs = 0;
    return;
  }

  uint32_t now = millis();

  // Stale-input expiry: its own limit since TASK-3771
  if (state.sat.bExternalPvSurplusValid &&
      (now - state.sat.iExternalPvSurplusLastMs) > (settings.sat.iPvSurplusMaxAgeS * 1000UL)) {
    state.sat.bExternalPvSurplusValid = false;
    SATDebugTln(F("SAT: PV surplus stale, deactivating boost"));
  }

  // Cooldown guard (30-min cooldown after max-duration reached). The end lies at most one cooldown ahead; any other value has
  // passed, also over the wrap of millis() and after weeks without a call (TASK-3786).
  static const uint32_t PV_BOOST_COOLDOWN_MS = 1800000UL;
  if (state.sat.iPvBoostCooldownMs != 0) {
    const uint32_t ahead = state.sat.iPvBoostCooldownMs - now;
    if (ahead != 0 && ahead <= PV_BOOST_COOLDOWN_MS) {
      state.sat.bPvBoostActive = false;
      state.sat.fPvBoostAppliedC = 0.0f;
      return;
    }
    state.sat.iPvBoostCooldownMs = 0;  // cooldown expired
  }

  // Safety guards: no boost when safety tripped, window open, or DHW priority
  if (state.sat.bSafetyTripped || state.sat.bWindowOpen || state.sat.bDhwActive) {
    state.sat.bPvBoostActive = false;
    state.sat.fPvBoostAppliedC = 0.0f;
    state.sat.iPvBoostStartedMs = 0;
    return;
  }

  float surplus = state.sat.bExternalPvSurplusValid ? state.sat.fExternalPvSurplusW : 0.0f;
  float threshold = (float)settings.sat.iPvBoostThresholdW;
  float roomTemp = satGetRoomTemp();
  bool atCeiling = (!isnan(roomTemp) && roomTemp >= settings.sat.fPvBoostMaxIndoorC);
  bool roomLost  = !satRoomTempUsable(roomTemp);   // no new boost without a room temperature (TASK-1364)

  if (!state.sat.bPvBoostActive) {
    // Deactivated: check if conditions are met to start the hold-time
    if (surplus >= threshold && !atCeiling && !roomLost) {
      if (state.sat.iPvBoostStartedMs == 0)
        state.sat.iPvBoostStartedMs = now;
      if ((now - state.sat.iPvBoostStartedMs) >= ((uint32_t)settings.sat.iPvBoostHoldS * 1000UL)) {
        state.sat.bPvBoostActive = true;
        state.sat.fPvBoostAppliedC = settings.sat.fPvBoostDeltaC;
        SATDebugTf(PSTR("SAT: PV boost activated (+%.1fC, surplus=%.0fW)\r\n"),
                   settings.sat.fPvBoostDeltaC, surplus);
      }
    } else {
      state.sat.iPvBoostStartedMs = 0;  // surplus dropped, reset hold-time
    }
  } else {
    // Active: deactivate if surplus dropped below 80% threshold or ceiling reached
    if (surplus < (threshold * 0.8f) || atCeiling) {
      state.sat.bPvBoostActive = false;
      state.sat.fPvBoostAppliedC = 0.0f;
      state.sat.iPvBoostStartedMs = 0;
      SATDebugTln(F("SAT: PV boost deactivated"));
    } else {
      // Max-duration cap
      uint32_t maxMs = (uint32_t)settings.sat.iPvBoostMaxDurationMin * 60000UL;
      if ((now - state.sat.iPvBoostStartedMs) >= maxMs) {
        state.sat.bPvBoostActive = false;
        state.sat.fPvBoostAppliedC = 0.0f;
        state.sat.iPvBoostCooldownMs = now + PV_BOOST_COOLDOWN_MS;
        if (state.sat.iPvBoostCooldownMs == 0) state.sat.iPvBoostCooldownMs = 1;   // 0 means "no cooldown"
        state.sat.iPvBoostStartedMs = 0;
        SATDebugTln(F("SAT: PV boost max-duration reached, 30-min cooldown"));
      }
    }
  }
}

bool satHandleExternalOutdoor(const char* value)
{
  if (!value || !*value) return false;
  char* endp = nullptr;
  float temp = strtof(value, &endp);
  if (endp == value || *endp != '\0') return false;  // non-numeric input
  if (temp > -50.0f && temp < 100.0f) {
    state.sat.fExternalOutdoor = temp;
    state.sat.bExternalOutdoorValid = true;
    state.sat.iExternalOutdoorLastMs = millis();
    SATTraceTf(PSTR("SAT: external outdoor temp set to %.1f°C\r\n"), temp);
    return true;
  }
  return false;
}

// --- Sun elevation handler (Task #68) ---
bool satHandleSunElevation(const char* value)
{
  if (!value || !*value) return false;
  char* endp = nullptr;
  float elev = strtof(value, &endp);
  if (endp == value || *endp != '\0') return false;
  if (elev < -90.0f || elev > 90.0f) return false;
  state.sat.fSunElevation = elev;
  state.sat.bSunElevationValid = true;
  state.sat.iSunElevLastMs = millis();
  state.sat.iSunElevExtMs = state.sat.iSunElevLastMs ? state.sat.iSunElevLastMs : 1;   // TASK-1410: external wins while fresh
  state.sat.bSunElevationLocal = false;
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryMute(true);    // telnet only: the sun elevation locates a unit to tens of metres; the EV_MQTT_IN event of this command holds "set" (ADR-302, TASK-3430)
#endif
  SATTraceTf(PSTR("SAT: sun elevation set to %.1f deg\r\n"), elev);
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryMute(false);
#endif
  return true;
}

// --- satSunElevation begin
// TASK-1410 (gruijter 2026-10-26, Robert's OK, entry 178): sun elevation computed from latitude, longitude and UTC
// time with NOAA's solar calculator algorithm (Meeus, "Astronomical Algorithms", low-precision sun: mean longitude,
// mean anomaly, equation of centre, apparent longitude, obliquity, then declination, equation of time and hour
// angle). Accurate to about 0.01 degree for this century, no atmospheric refraction. thermo-nova reads HA's sun.sun
// instead (climate.py:504-506). Pure: tests/test_sat_sun_elevation.py compiles it as it is.
static float satSunElevationDeg(float latDeg, float lonDeg, int64_t utcEpoch)
{
  const double PI_ = 3.14159265358979323846, D2R = PI_ / 180.0;
  const double jd = (double)utcEpoch / 86400.0 + 2440587.5;
  const double T = (jd - 2451545.0) / 36525.0;                                               // Julian centuries J2000
  const double L0 = fmod(280.46646 + T * (36000.76983 + T * 0.0003032), 360.0);              // mean longitude
  const double M = 357.52911 + T * (35999.05029 - 0.0001537 * T);                            // mean anomaly
  const double e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);                       // eccentricity
  const double C = sin(M * D2R) * (1.914602 - T * (0.004817 + 0.000014 * T))
                 + sin(2 * M * D2R) * (0.019993 - 0.000101 * T) + sin(3 * M * D2R) * 0.000289;  // equation of centre
  const double omega = 125.04 - 1934.136 * T;
  const double lambda = L0 + C - 0.00569 - 0.00478 * sin(omega * D2R);                      // apparent longitude
  const double eps0 = 23.0 + (26.0 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60.0) / 60.0;
  const double eps = eps0 + 0.00256 * cos(omega * D2R);                                      // corrected obliquity
  const double decl = asin(sin(eps * D2R) * sin(lambda * D2R));                              // radians
  const double y = tan(eps * D2R / 2.0) * tan(eps * D2R / 2.0);
  const double eqTime = 4.0 / D2R * (y * sin(2 * L0 * D2R) - 2 * e * sin(M * D2R)
                        + 4 * e * y * sin(M * D2R) * cos(2 * L0 * D2R)
                        - 0.5 * y * y * sin(4 * L0 * D2R) - 1.25 * e * e * sin(2 * M * D2R)); // minutes
  double secOfDay = fmod((double)utcEpoch, 86400.0);
  if (secOfDay < 0) secOfDay += 86400.0;
  const double tst = secOfDay / 60.0 + eqTime + 4.0 * lonDeg;                                 // true solar time, minutes
  const double ha = (tst / 4.0 - 180.0) * D2R;                                                // hour angle
  const double lat = latDeg * D2R;
  double cz = sin(lat) * sin(decl) + cos(lat) * cos(decl) * cos(ha);
  if (cz > 1.0) cz = 1.0;
  if (cz < -1.0) cz = -1.0;
  return (float)(90.0 - acos(cz) * 180.0 / PI_);
}
// --- satSunElevation end

// TASK-1410: keep state.sat.fSunElevation current. An external MQTT value younger than 1 h wins; otherwise, with a
// location set and NTP time, the elevation is computed here. Called on every control pass (the self-tune of
// TASK-1525 needs it also when solar gain is off).
// --- satSunElevationStep begin
// The step with its inputs given, so tests/test_sat_sun_elevation.py compiles it as it is. The staleness rule lives here
// and not in satUpdateSolarGain(), which returns early (solar gain off, room invalid) before it: an external value older
// than 1 h that cannot be replaced by a local computation (no NTP time, or latitude and longitude both 0) is invalid.
// TASK-2015: the one freshness rule for an external (MQTT sat/sun_elevation) value, shared by this step and the SAT
// status JSON (sun_elevation_source), so the web UI and the controller agree at the 1 h boundary.
static bool satSunElevationExternalFresh(uint32_t extMs, uint32_t now)
{
  return extMs != 0 && (uint32_t)(now - extMs) < 3600000UL;
}
// 0 = none, 1 = computed here from latitude/longitude, 2 = external and fresh
static uint8_t satSunElevationSource(uint32_t extMs, bool valid, bool local, uint32_t now)
{
  if (satSunElevationExternalFresh(extMs, now)) return 2;
  return (valid && local) ? 1 : 0;
}
static void satSunElevationStepAt(uint32_t now, bool ntpSet, int64_t epoch)
{
  if (satSunElevationExternalFresh(state.sat.iSunElevExtMs, now)) return;   // external wins while fresh
  if (!ntpSet || (settings.location.fLat == 0.0f && settings.location.fLon == 0.0f)) {
    if (state.sat.bSunElevationValid && (uint32_t)(now - state.sat.iSunElevLastMs) > 3600000UL) state.sat.bSunElevationValid = false;
    return;
  }
  state.sat.fSunElevation = satSunElevationDeg(settings.location.fLat, settings.location.fLon, epoch);
  state.sat.bSunElevationValid = true;
  state.sat.bSunElevationLocal = true;
  state.sat.iSunElevLastMs = now ? now : 1;
}
// --- satSunElevationStep end

static void satSunElevationStep()
{
  satSunElevationStepAt(millis(), isNTPtimeSet(), (int64_t)time(nullptr));
}

// Float variant for sensor polling path (TASK-587)
void satSetAreaTemp(uint8_t area, float temp)
{
  if (area >= SAT_MAX_AREAS) return;
  if (temp > -50.0f && temp < 100.0f) {
    state.sat.fAreaTemp[area] = temp;
    state.sat.bAreaValid[area] = true;
    state.sat.iAreaLastMs[area] = millis();
    SATTraceTf(PSTR("SAT: area %u temp set to %.1f (sensor)\r\n"), area, temp);
  }
}

// --- Multi-area room temperature handler (Task #25) ---
bool satHandleAreaTemp(uint8_t area, const char* value)
{
  if (area >= SAT_MAX_AREAS) return false;
  if (!value || !*value) return false;
  char* endp = nullptr;
  float temp = strtof(value, &endp);
  if (endp == value || *endp != '\0') return false;  // non-numeric input
  if (temp > -50.0f && temp < 100.0f) {
    state.sat.fAreaTemp[area] = temp;
    state.sat.bAreaValid[area] = true;
    state.sat.iAreaLastMs[area] = millis();
    SATTraceTf(PSTR("SAT: area %u temp set to %.1f\r\n"), area, temp);
    return true;
  }
  return false;
}

// Returns weighted average of valid, non-stale area temperatures.
// Returns NAN if no valid areas are available.
static float satGetWeightedRoomTemp()
{
  float sumWeightedTemp = 0.0f;
  float sumWeight = 0.0f;
  uint32_t now = millis();
  uint8_t count = settings.sat.iMultiAreaCount;
  if (count > SAT_MAX_AREAS) count = SAT_MAX_AREAS;

  for (uint8_t i = 0; i < count; i++) {
    if (!state.sat.bAreaValid[i]) continue;
    // Stale check: mark invalid if no update for 5 min
    if ((now - state.sat.iAreaLastMs[i]) > SAT_AREA_STALE_MS) {
      state.sat.bAreaValid[i] = false;
      SATDebugTf(PSTR("SAT: area %u temp stale\r\n"), i);
      continue;
    }
    float w = settings.sat.fAreaWeight[i];
    if (w <= 0.0f) continue;
    sumWeightedTemp += state.sat.fAreaTemp[i] * w;
    sumWeight += w;
  }
  if (sumWeight <= 0.0f) return NAN;
  return sumWeightedTemp / sumWeight;
}

//=====================================================================
//=== Multi-zone PID support (Task #233) ===
//=====================================================================

// Static zone state array — BSS, not stack. 4 zones × 28 bytes ≈ 112 bytes.
static SATZoneState satZones[4];

// thermo-nova reset_control_state(): the main PID and every area PID (climate.py:461-464, area.py:335-338).
// Callable from any task: REST handlers and updateSetting() run on the async_tcp task, while the PID read-modify-writes
// run on the loop task, so a direct zeroing from REST could be lost in the middle of an update. The caller only raises
// this flag; satControlLoopRun() applies it on the loop task (same pattern as g_mqttRepublishAllPending, TASK-1176).
// One producer-side byte store, one consumer; volatile keeps the loop task from caching it.
static volatile bool _sat_resetControlStatePending = false;

void satResetControlState()
{
  _sat_resetControlStatePending = true;
}

// Loop task only. Clears the flag first: a request raised after that line is served on the next pass, so no request
// is lost. An area PID has no raw derivative here; its held error (fPrevError) stays, like _last_error.
static void satApplyControlStateReset()
{
  if (!_sat_resetControlStatePending) return;
  _sat_resetControlStatePending = false;
  satPidResetTerms();
  for (uint8_t i = 0; i < sizeof(satZones) / sizeof(satZones[0]); i++) satZones[i].fPidIntegral = 0.0f;
}

// Maximum number of zones supported
static const uint8_t SAT_MAX_ZONES = 4;

uint8_t satGetMaxZones()
{
  return SAT_MAX_ZONES;
}

bool satShouldDiscoverZone(uint8_t zoneIndex)
{
  if (zoneIndex >= SAT_MAX_ZONES) return false;

  uint8_t zoneCount = settings.sat.iZoneCount;
  if (zoneCount > SAT_MAX_ZONES) zoneCount = SAT_MAX_ZONES;
  if (zoneIndex < zoneCount) return true;

  const uint32_t timeoutMs = static_cast<uint32_t>(settings.sat.iZoneTimeoutS) * 1000UL;
  const SATZoneState& z = satZones[zoneIndex];
  return z.bRoomValid &&
         z.bSpValid &&
         z.iLastUpdateMs != 0 &&
         ((millis() - z.iLastUpdateMs) <= timeoutMs);
}

// Handler: push room temperature for zone n (1-based)
bool satHandleZoneRoomTemp(uint8_t zone, const char* value)
{
  if (zone < 1 || zone > SAT_MAX_ZONES) return false;
  if (!value || !*value) return false;
  char* endp = nullptr;
  float temp = strtof(value, &endp);
  if (endp == value || *endp != '\0') return false;
  if (temp < -10.0f || temp > 50.0f) return false;
  uint8_t idx = zone - 1;
  satZones[idx].fRoomTemp     = temp;
  satZones[idx].bRoomValid    = true;
  satZones[idx].iLastUpdateMs = millis();
  SATTraceTf(PSTR("SAT zone %u: room_temp=%.1f\r\n"), zone, temp);
  return true;
}

// Handler: push setpoint for zone n (1-based)
bool satHandleZoneSetpoint(uint8_t zone, const char* value)
{
  if (zone < 1 || zone > SAT_MAX_ZONES) return false;
  if (!value || !*value) return false;
  char* endp = nullptr;
  float sp = strtof(value, &endp);
  if (endp == value || *endp != '\0') return false;
  if (sp < 5.0f || sp > 30.0f) return false;
  uint8_t idx = zone - 1;
  // A changed setpoint resets that area's PID (climate.py:785-795); the first one has nothing to compare with (:788).
  if (satZones[idx].bSpValid && fabsf(satZones[idx].fSetpoint - sp) >= SAT_TARGET_CHANGE_MIN_C) satZones[idx].fPidIntegral = 0.0f;
  satZones[idx].fSetpoint     = sp;
  satZones[idx].bSpValid      = true;
  satZones[idx].iLastUpdateMs = millis();
  SATTraceTf(PSTR("SAT zone %u: setpoint=%.1f\r\n"), zone, sp);
  return true;
}

// Reset a zone's PID memory so re-activation starts from a clean integral.
// Called on every early-return (OFF / invalid / stale) so an excluded zone does
// not carry a stale integral when it later returns to HEAT. Zeroing an already-
// zero integral is a no-op, so this is safe to call unconditionally (TASK-593).
static inline float satZonePidExclude(SATZoneState& z)
{
  z.fPidIntegral = 0.0f;
  z.fPrevError   = 0.0f;
  z.fPidOutput   = SAT_MIN_SETPOINT;  // diagnostics reflect the excluded state
  return SAT_MIN_SETPOINT;
}

// A zone whose inputs can drive its PID: not OFF, room and setpoint received, not stale, both in range.
static bool satZoneUsable(const SATZoneState& z, uint32_t now)
{
  uint32_t timeoutMs = (uint32_t)settings.sat.iZoneTimeoutS * 1000UL;
  if (z.bOff) return false;                               // TASK-593: HVACMode.OFF (area.py returns None)
  if (!z.bRoomValid || !z.bSpValid) return false;
  if ((now - z.iLastUpdateMs) > timeoutMs) return false;
  if (z.fRoomTemp < -10.0f || z.fRoomTemp > 50.0f) return false;
  if (z.fSetpoint < 5.0f || z.fSetpoint > 30.0f) return false;
  return true;
}

// Kp of a zone: the same auto-gain formula as the main PID, with the fixed factor SAT_PID_KP_FACTOR (entries 666 and 668), rounded to 6 decimals; zone Ki = this Kp / 8400, rounded to 6 decimals too.
// Constants mirror SATpid.ino: KP_DIVISOR_FLOOR=4, KP_DIVISOR_RAD=3. Underfloor takes the floor
// divisor, radiators and AUTO the radiator one, as in _pidCalculateGains() and pid.py kp() (TASK-1197).
static float satZoneKp(float curveValue)
{
  float divisor = (satGetEffectiveHeatingSystem() == SAT_HSYS_UNDERFLOOR) ? 4.0f : 3.0f;
  // Entries 666 and 668: one Kp formula for every room; entry 670 (Robert, interactive 21:07 on 2026-12-12): rounded to 6 decimals like the main Kp (SATpid.ino).
  return (float)satRoundHalfEvenDecimals(((double)SAT_PID_KP_FACTOR * (double)curveValue) / (double)divisor, 6);
}

// Zone PID step, run on the 60 s PID timer (TASK-1368, entries 42 and 111; thermo-nova area.py:183-190,
// :202-208 steps every area PID on its own 60 s timer, plus one call at start-up). Moves the zone's held
// state once: integral and error. An unusable zone is excluded and its PID memory reset (TASK-593).
// Integral only inside the deadband, clamped to the curve only (TASK-588; pid.py:192 via area.py:208). The
// firmware's +-20 cap is gone: entry 75 (Q25), read for zones as for the primary PID (TASK-1416).
static void satZonePidAdvance(uint8_t idx, float outsideTemp)
{
  SATZoneState& z = satZones[idx];
  if (!satZoneUsable(z, millis())) { satZonePidExclude(z); return; }

  float curveValue = satCalcHeatingCurve(z.fSetpoint, outsideTemp);
  // Ki = round(rounded Kp / 8400, 6) like the main Ki (SATpid.ino) and pid.py:97 of 5.1.0 (entry 671, Robert 21:13 on 2026-12-12: round to 6 decimals like Alex; entries 668 and 670).
  float ki       = (float)satRoundHalfEvenDecimals((double)satZoneKp(curveValue) / 8400.0, 6);   // SAT_PID_AGGRESSION_V3
  float error    = satPidError(z.fSetpoint, z.fRoomTemp);   // rounded like pid.py, so 0.1 stays inside the deadband (TASK-1195)
  const float deadband = SAT_PID_DEADBAND;   // entry 76 (TASK-1417)

  // Integral: only inside deadband (matches SAT Python convention).
  // Symmetric clamp [-curveValue, +curveValue] mirrors primary PID (TASK-588).
  // Negative accumulation is needed when the zone overshoots its setpoint.
  // TASK-1890 (entries 329 and 333, ADR-259): outside the deadband the integral is halved once when the error leaves
  // the band and then held, as the main PID (_pidUpdateIntegral()); thermo-nova resets it to 0 (pid.py:187-189, the
  // zones use the same PID class, area.py:50).
  if (fabsf(error) <= deadband) {
    z.bPidInBand = true;
    z.fPidIntegral += ki * error * 60.0f;   // SAT_PID_UPDATE_INTERVAL = 60s
    if (z.fPidIntegral < -curveValue) z.fPidIntegral = -curveValue;
    if (z.fPidIntegral >  curveValue) z.fPidIntegral =  curveValue;
  } else {
    if (z.bPidInBand) z.fPidIntegral *= 0.5f;
    z.bPidInBand = false;
  }
  z.fPrevError = error;   // the held error: satZonePidOutput() reads it until the next step (pid.py:100)
}

// All zone steps; the PID service calls it on the 60 s timer, in the same pass as the main PID step.
// Every configured zone steps, also at zone count 1: the zone block counts a single zone too
// (TASK-1440, thermo-nova aggregates any number of areas), and a zone without usable inputs is excluded.
void satZonePidAdvanceAll()
{
  uint8_t zoneCount = settings.sat.iZoneCount;
  if (zoneCount > SAT_MAX_ZONES) zoneCount = SAT_MAX_ZONES;
  float outsideTemp = satOutsideTempOrDefault(satGetOutsideTemp());
  for (uint8_t z = 0; z < zoneCount; z++) satZonePidAdvance(z, outsideTemp);
}

// Zone PID output, computed on every control tick from the CURRENT zone curve (pid.py:126-132):
// curve + kp(curve) * held error + held integral, clamped. Returns SAT_MIN_SETPOINT (10°C) if the zone is
// OFF (HVACMode.OFF), inactive, or its inputs are invalid. Such a zone is not usable, so
// satAggregateZoneSetpoint() leaves it out of the zones output and the overshoot cap (TASK-1440),
// so excluded zones contribute neither output nor overshoot (TASK-593, ports SAT Python PR #172
// which returns None for OFF zones in area.py). Zones have no D term here, unlike thermo-nova areas (outside TASK-1368).
static float satZonePidOutput(uint8_t idx, float outsideTemp)
{
  SATZoneState& z = satZones[idx];
  if (!satZoneUsable(z, millis())) return satZonePidExclude(z);

  float curveValue = satCalcHeatingCurve(z.fSetpoint, outsideTemp);
  float output = curveValue + satZoneKp(curveValue) * z.fPrevError + z.fPidIntegral;
  float sysMax = satGetMaxSetpoint();
  if (output < SAT_MIN_SETPOINT) output = SAT_MIN_SETPOINT;
  if (output > sysMax)           output = sysMax;

  z.fPidOutput = output;
  return output;
}

// Requested setpoint with the zones (secondary rooms, thermo-nova "areas") folded in, as thermo-nova
// requested_setpoint (climate.py:369-394) with area.py at 7beaaf5; entry 116 (Q18 A, "port as it is").
// Per zone i: zoneOut[i] its PID output, zoneErr[i] target - room rounded to 3 (satPidError),
// zoneUsable[i] its inputs are usable (area.pid.available). zoneOut is used as scratch and reordered.
// - ECO follows the primary PID only (climate.py:377-379).
// - A zone counts when it is usable and its output is above the cold setpoint (requires_heat,
//   area.py:166-175; the firmware has no per-zone valve position, so only the output test applies).
// - Zones output (area.py:286-301): the counted outputs sorted, baseline = outputs[int(N * 0.75)],
//   chosen = min(highest, baseline + 5.0), rounded to 1 decimal; no counted zone gives
//   SAT_MIN_SETPOINT (area.py:291-292). With at most SAT_MAX_ZONES (4) zones the baseline is always the
//   highest output, so the 5.0 headroom only binds with more zones than the firmware has.
// - setpoint = max(primary, zones output): the zones only raise the primary (climate.py:385-386).
// - Overshoot cap (area.py:303-333): a counted zone more than 0.3 above its target gives
//   cold + 10 - 4 * degrees over; the lowest wins, floored at cold, rounded to 1 decimal, applied as
//   min(setpoint, cap) (climate.py:388-389). The cap can lower the primary, as in thermo-nova.
// The cold setpoint is the per-system one (28.2 radiators, 22.0 underfloor), not thermo-nova's
// COLD_SETPOINT 22: ADR-199, Robert's decision of 2026-10-24 for area.py:175, :322 and :331.
static float satAggregateZoneSetpoint(float primary, float *zoneOut, const float *zoneErr,
                                      const bool *zoneUsable, uint8_t zoneCount,
                                      float coldSp, bool eco)
{
  if (eco) return primary;

  const float overshootMargin = 0.3f;    // area.py:33 OVERSHOOT_MARGIN
  const float coolingHeadroom = 10.0f;   // area.py:34 COOLING_HEADROOM
  const float coolingSlope    = 4.0f;    // area.py:32 COOLING_SLOPE
  const float zoneHeadroom    = 5.0f;    // area.py:267 _PIDs headroom: a constant, no user setting (TASK-3089)

  uint8_t n = 0;
  bool  haveCap = false;
  float cap = 0.0f;
  for (uint8_t i = 0; i < zoneCount; i++) {
    if (!zoneUsable[i] || !(zoneOut[i] > coldSp)) continue;   // area.py:279, :309, :175
    if (zoneErr[i] < -overshootMargin) {                      // area.py:315
      float c = coldSp + coolingHeadroom - coolingSlope * (-zoneErr[i]);   // area.py:319-322
      if (!haveCap || c < cap) cap = c;                       // area.py:328
      haveCap = true;
    }
    zoneOut[n++] = zoneOut[i];                                // compact the counted outputs
  }

  float zonesOut = SAT_MIN_SETPOINT;                          // area.py:291-292
  if (n > 0) {
    for (uint8_t i = 1; i < n; i++) {                         // insertion sort, ascending (area.py:294)
      float v = zoneOut[i];
      uint8_t j = i;
      while (j > 0 && zoneOut[j - 1] > v) { zoneOut[j] = zoneOut[j - 1]; j--; }
      zoneOut[j] = v;
    }
    uint8_t idx = (uint8_t)((float)n * 0.75f);               // area.py:295 int(len * percentile)
    if (idx > n - 1) idx = n - 1;
    float allowed = zoneOut[idx] + zoneHeadroom;                  // area.py:298
    float chosen  = (zoneOut[n - 1] < allowed) ? zoneOut[n - 1] : allowed;   // area.py:299
    zonesOut = roundf(chosen * 10.0f) / 10.0f;                // area.py:301
  }

  float setpoint = (zonesOut > primary) ? zonesOut : primary; // climate.py:385-386
  if (haveCap) {
    if (cap < coldSp) cap = coldSp;                           // area.py:331
    cap = roundf(cap * 10.0f) / 10.0f;                        // area.py:333
    if (setpoint > cap) setpoint = cap;                       // climate.py:388-389
  }
  if (n > 0) {   // only when a zone counts: no line per tick for single-room setups
    SATTraceTf(PSTR("SAT: zones %u counted, zones out=%.1f cap=%.1f -> %.1f (primary %.1f)\r\n"),
               n, zonesOut, haveCap ? cap : 0.0f, setpoint, primary);
  }
  return setpoint;
}

// Publish per-zone diagnostics to MQTT (retained).
// Topics: sat/zone/<n>/output, sat/zone/<n>/error, sat/zone/<n>/active  (n is 1-based)
static void satPublishZoneDiagnostics()
{
  static SATShadowB s_zoneActive[SAT_MAX_ZONES];
  static SATShadowF s_zoneOutput[SAT_MAX_ZONES], s_zoneError[SAT_MAX_ZONES];
  char topicBuf[48];
  uint8_t zoneCount = settings.sat.iZoneCount;
  if (zoneCount > SAT_MAX_ZONES) zoneCount = SAT_MAX_ZONES;
  uint32_t timeoutMs = (uint32_t)settings.sat.iZoneTimeoutS * 1000UL;
  uint32_t now = millis();

  for (uint8_t i = 0; i < zoneCount; i++) {
    feedWatchDog();
    SATZoneState& z = satZones[i];
    if (z.iLastUpdateMs == 0) continue;   // TASK-3102: a zone that never received data publishes nothing (TASK-1440: no retained traffic for a single-room install)
    // TASK-593: an OFF zone (HVACMode.OFF) reports inactive, matching its exclusion
    // from the zone PID and satAggregateZoneSetpoint().
    bool active = !z.bOff && z.bRoomValid && z.bSpValid && ((now - z.iLastUpdateMs) <= timeoutMs);

    // TASK-1465 (ADR-111): publish on change through per-zone shadows, as every other sat/* topic,
    // instead of a retained publish of all three topics on every pass.
    // sat/zone/<n>/active
    snprintf_P(topicBuf, sizeof(topicBuf), PSTR("sat/zone/%u/active"), i + 1);
    publishIfChangedB(topicBuf, active, s_zoneActive[i], true);

    // sat/zone/<n>/output
    snprintf_P(topicBuf, sizeof(topicBuf), PSTR("sat/zone/%u/output"), i + 1);
    publishIfChangedF(topicBuf, z.fPidOutput, s_zoneOutput[i], SAT_EPS_PID_OUTPUT, 1, true);

    // sat/zone/<n>/error (target - room_temp)
    snprintf_P(topicBuf, sizeof(topicBuf), PSTR("sat/zone/%u/error"), i + 1);
    publishIfChangedF(topicBuf, z.fSetpoint - z.fRoomTemp, s_zoneError[i], SAT_EPS_ERROR, 2, true);
  }
}

bool satHandleTargetTemp(const char* value)
{
  if (!value || !*value) return false;
  char* endp = nullptr;
  float temp = strtof(value, &endp);
  if (endp == value || *endp != '\0') return false;  // non-numeric input
  if (temp >= 5.0f && temp <= 30.0f) {
    // Auto-map to preset if temperature exactly matches a preset value (Task #218).
    // Mirrors Python climate.py:562-568 behaviour: set_temperature auto-activates the preset
    // so that HA preset display and MQTT preset topic stay in sync.
    const SATPreset matched = satPresetForValue(temp);   // the table the thermostat path uses too (TASK-3032)
    if (matched != SAT_PRESET_NONE) {
      SATDebugTf(PSTR("SAT: target %.1f matches preset '%s', activating preset\r\n"), temp, satGetPresetName(matched));
      satHandlePreset(satGetPresetName(matched));
      return true;
    }
    // No preset match: go through updateSetting() to persist via deferred flush
    updateSetting("SATtargettemp", value);
    SATDebugTf(PSTR("SAT: target temp set to %.1f°C\r\n"), temp);
    return true;
  }
  return false;
}

// The one place a safety trip is cleared (TASK-1159). Called from the SATenabled
// false->true transition in updateSetting() (settings page, settings POST) and from
// satHandleEnabled() (SAT pages, MQTT), where an enable is an explicit resume even if
// SAT was already enabled. No-op when nothing is tripped, so a caller that reaches it
// twice for one action narrates once.
void satClearSafetyTrip()
{
  if (!state.sat.bSafetyTripped) return;
  state.sat.bSafetyTripped = false;
  satNarrate_P(PSTR("Safety cleared: SAT may resume"));
  state.sat.bRoomTempLost = false;
  _sat_roomLostActive = false;
  _sat_fireplaceActive = false;
  _sat_picFailCount = 0;
}

//=== Confirmation timeout of an outside controller (ADR-439) ===
static SatConfirmTimes _sat_confirm;
// TASK-4052: setup() starts the web server before initSAT(), so the REST status and MQTT are served while bConfirmWait is not set
// yet. Until initSAT() has read the settings, a start counts as the wait of ADR-439 (waiting when SAT is on, inactive or off otherwise).
static bool _sat_confirmBooted = false;

// A confirmation from REST or MQTT, on their task: it only writes the time, the loop task decides. False while SATenabled is off, also
// during the takeover of SATmqttfallback: a confirmation never switches SAT on.
bool satConfirmReceived()
{
  if (!settings.sat.bEnabled) return false;
  satConfirmNote(_sat_confirm, millis());
  SATDebugTln(F("SAT: confirmation of the outside controller"));
  return true;
}

// A new full period, for a real switch-on and for a timeout that leaves 0. Call it before the setting changes: the loop task may decide at once.
void satConfirmStartPeriod()
{
  state.sat.bConfirmWait = false;   // ADR-439: a new act of the user, no wait any more
  _sat_confirm.startMs = millis();
  _sat_confirm.confirmedMs = 0;   // an old one can look fresh again after the wrap of the clock
}

// After a stop SATmqttfallback may not start SAT again, or a dead broker would first stop SAT and then start it. Ends at a switch-on and with timeout 0.
static bool satConfirmBlocksTakeover() { return settings.sat.iStopReason != 0 && settings.sat.iConfirmTimeoutMin != 0; }

// What the REST status, MQTT and Home Assistant show, from any task. The stored reason comes first: after the stop SAT is off, and satConfirmDecide()
// alone would say "inactive". "expired" stays until somebody switches SAT on or the timeout goes to 0, also after a restart.
static SatConfirmView satConfirmView()
{
  if (settings.sat.iStopReason != 0 && settings.sat.iConfirmTimeoutMin != 0) return { SAT_CONFIRM_EXPIRED, 0 };
  return satConfirmDecide(settings.sat.iConfirmTimeoutMin, settings.sat.bEnabled, state.sat.bConfirmWait || !_sat_confirmBooted, _sat_confirm, millis);
}
static const char* satStopReasonName() { return settings.sat.iStopReason != 0 ? "confirmation_missing" : ""; }

// Loop task, once per pass while SAT is on. When the period is over SAT is switched off the way the user does it (satDisable() hands back).
// True: SAT is off now, the pass must end here, or it goes on to send for a SAT that is off.
static bool satConfirmStep()
{
  if (satConfirmDecide(settings.sat.iConfirmTimeoutMin, settings.sat.bEnabled, false, _sat_confirm, millis).state != SAT_CONFIRM_EXPIRED) return false;
  settings.sat.iStopReason = 1;   // first, so that it is saved together with the switch-off
  updateSetting("SATenabled", "0");
  satNarratef_P(PSTR("Switched off: no confirmation of the outside controller for %u minutes"), (unsigned)settings.sat.iConfirmTimeoutMin);
  return true;
}

void satHandleEnabled(const char* value)
{
  if (!value || !*value) return;
  bool enabled = EVALBOOLEAN(value);
  // Route through updateSetting() so the change persists to flash
  updateSetting("SATenabled", enabled ? "1" : "0");
  if (enabled) satClearSafetyTrip();
  SATDebugTf(PSTR("SAT: %s\r\n"), enabled ? "enabled" : "disabled");
}

//=== SAT LittleFS file paths (Task #237) ===
// Defined in SATcontrol.ino so they are visible to SATcycles.ino (alphabetically later).
static const char SAT_CYCLES_FILE[]    PROGMEM = "/sat/sat_cycles.json";

//=== File migration helper (Task #237): move a file from old to new path if old exists ===
// Both paths are PROGMEM pointers (PGM_P). Copy to RAM before passing to LittleFS,
// which internally calls strlen() and expects a RAM pointer. Passing a flash pointer
// directly causes Exception 3 (LoadStoreAlignmentCause).
static void satMigrateFile(PGM_P oldPath, PGM_P newPath)
{
  char oldBuf[32], newBuf[32];
  strncpy_P(oldBuf, oldPath, sizeof(oldBuf) - 1); oldBuf[sizeof(oldBuf) - 1] = '\0';
  strncpy_P(newBuf, newPath, sizeof(newBuf) - 1); newBuf[sizeof(newBuf) - 1] = '\0';
  if (!LittleFS.exists(oldBuf)) return;
  if (LittleFS.exists(newBuf)) { LittleFS.remove(oldBuf); return; } // new already present
  // rename() does not create the target folder (TASK-1286); a fresh image has no /sat.
  char dirBuf[32];
  strlcpy(dirBuf, newBuf, sizeof(dirBuf));
  char* slash = strrchr(dirBuf, '/');
  if (slash != nullptr && slash != dirBuf) {
    *slash = '\0';
    if (!LittleFS.exists(dirBuf)) LittleFS.mkdir(dirBuf);
  }
  LittleFS.rename(oldBuf, newBuf);
  SATDebugTf(PSTR("SAT: migrated %s -> %s\r\n"), oldBuf, newBuf);
}

//=== PID State Persistence (Tasks #6, #49, #222) ===
static const char* SAT_PID_STATE_FILE PROGMEM = "/sat_pid_state.json";
static uint32_t _pidLastSaveMs = 0;
static bool _pidFileWaitsForClock = false;   // TASK-3872: a saved state is on flash, not read back yet because the clock was not set

// The saved PID state has no age limit (entry 74, Q24: thermo-nova restores whatever is stored, pid.py:141-157, and
// only "no stored data" skips the restore, pid.py:147-148). A long gap shows as a large derivative delta time on the
// first live step, as in thermo-nova.

// The five values of thermo-nova (pid.py:243-249) as the opening of the JSON object, without the closing brace.
// TASK-1415 (entry 74): the last error is null while none is held (it is NAN, which is not valid JSON); the last
// temperature and the derivative time are stored as wall-clock time (uptime does not survive a restart). Without a set
// clock the derivative time cannot be stored, so the last temperature goes with it. Returns the length written.
static int satPidStateBuild(char* buf, size_t size, time_t ts)
{
  float i, d, rd, err;
  satPidGetPersistState(&i, &d, &rd, &err);   // the held controller state, not the published copies (round 3)
  bool errHeld, tempHeld; float lastTemp; uint32_t derivMs;
  satPidGetPersistLast(&errHeld, &tempHeld, &lastTemp, &derivMs);
  char errTxt[16];
  if (errHeld) snprintf_P(errTxt, sizeof(errTxt), PSTR("%.3f"), err); else snprintf_P(errTxt, sizeof(errTxt), PSTR("null"));
  int n = snprintf_P(buf, size, PSTR("{\"i\":%.4f,\"d\":%.4f,\"rd\":%.4f,\"err\":%s,\"ts\":%lu"),
                     i, d, rd, errTxt, (unsigned long)ts);
  if (n > 0 && (size_t)n < size - 2 && tempHeld && ts >= 1000000L) {
    const unsigned long derivTs = (unsigned long)ts - (unsigned long)((uint32_t)(millis() - derivMs) / 1000UL);
    int m = snprintf_P(buf + n, size - n - 1, PSTR(",\"lt\":%.3f,\"dts\":%lu"), lastTemp, derivTs);
    if (m > 0 && (size_t)(n + m) < size - 2) n += m; else buf[n] = '\0';
  }
  return n;
}

void satSavePidState()
{
  // TASK-1900: a SAT simulation run learns on the simulated room only, so the real PID state on flash stays as it was
  // (the TASK-1869 rule). This covers every caller: the periodic save, satPidSaveForRestart, satDisable and the flush.
  if (settings.sat.bSimulation) return;
  char buf[256];
  time_t ts = time(nullptr);
  int n = satPidStateBuild(buf, sizeof(buf), ts);
  // A clamp, not a guard: the file is always written (the forced write of satPidSaveForRestart() relies on it).
  n = (n > 0 && (size_t)n < sizeof(buf) - 2) ? n : 0;
  n = satPidStateAppendOutside(buf, n, sizeof(buf), ts);   // entry 126 (TASK-1482)
  buf[n] = '}';
  buf[n + 1] = '\0';
  // TASK-1989: written by the fsWriter task, not on the loop task (a LittleFS write here was a 250-410 ms stall about
  // every 6th time); the queue keeps the order of every write of this file.
  if (!fsWriterSubmit(SAT_PID_STATE_FILE, buf, strlen(buf))) return;
  _pidLastSaveMs = millis();
}

// Restore the PID state, and the outside temperature saved with it (entry 126). Returns SAT_PIDLOAD_RESTORED when
// the PID state was restored, SAT_PIDLOAD_WAIT_NTP when a file exists but the clock is not set yet (the control
// loop retries after NTP), else SAT_PIDLOAD_NONE (no file or no time stamp). There is no age check (entry 74).
static const uint8_t SAT_PIDLOAD_NONE     = 0;
static const uint8_t SAT_PIDLOAD_RESTORED = 1;
static const uint8_t SAT_PIDLOAD_WAIT_NTP = 2;
uint8_t satLoadPidState()
{
  _pidFileWaitsForClock = false;
  File f = LittleFS.open(FPSTR(SAT_PID_STATE_FILE), "r");
  if (!f) return SAT_PIDLOAD_NONE;
  char buf[256];
  size_t len = f.readBytes(buf, sizeof(buf) - 1);
  buf[len] = 0;
  f.close();
  // Simple parse: extract values from {"i":X,"d":Y,"rd":Z,"err":W|null,"ts":N[,"lt":T,"dts":N][,"ot":..,"ots":..]}
  float i = 0, d = 0, rd = 0, err = 0, lastTemp = 0;
  unsigned long savedTs = 0, derivTs = 0;
  bool errHeld = false;
  char* p;
  if ((p = strstr(buf, "\"i\":"))   != nullptr) i      = atof(p + 4);
  if ((p = strstr(buf, "\"d\":"))   != nullptr) d      = atof(p + 4);
  if ((p = strstr(buf, "\"rd\":"))  != nullptr) rd     = atof(p + 5);
  if ((p = strstr(buf, "\"err\":")) != nullptr && p[6] != 'n') { err = atof(p + 6); errHeld = true; }   // null: none held
  const bool hasLast = (p = strstr(buf, "\"lt\":")) != nullptr;   // a file from before TASK-1415 has no last temperature
  if (hasLast) lastTemp = atof(p + 5);
  if ((p = strstr(buf, "\"dts\":")) != nullptr) derivTs = strtoul(p + 6, nullptr, 10);
  if ((p = strstr(buf, "\"ts\":"))  != nullptr) savedTs = strtoul(p + 5, nullptr, 10);
  float outside = 0.0f;
  unsigned long outsideTs = 0;
  const bool hasOutside = (p = strstr(buf, "\"ot\":")) != nullptr;   // a file from before TASK-1482 has none
  if (hasOutside) outside = atof(p + 5);
  if ((p = strstr(buf, "\"ots\":")) != nullptr) outsideTs = strtoul(p + 6, nullptr, 10);

  // NTP guard (Task #222): the saved wall-clock times need a set clock.
  time_t nowTs = time(nullptr);
  if (nowTs < 1000000L) {
    // NTP not yet synced at boot — skip restore; PID starts from zero.
    SATDebugTln(F("SAT: PID state skipped (NTP not synced yet)"));
    _pidFileWaitsForClock = true;
    return SAT_PIDLOAD_WAIT_NTP;
  }
  // Entry 126: the saved outside temperature counts while it was measured less than 1 hour ago. Restored apart
  // from the PID staleness check, so after a longer stop it still bridges the wait for a new weather fetch.
  if (hasOutside && outsideTs != 0 && (time_t)outsideTs <= nowTs &&
      (uint32_t)(nowTs - (time_t)outsideTs) < SAT_OUTSIDE_VALID_MS / 1000UL &&
      outside > -50.0f && outside < 100.0f) {
    const uint32_t ageS = (uint32_t)(nowTs - (time_t)outsideTs);
    state.sat.fRestoredOutdoor      = outside;
    state.sat.iRestoredOutdoorMs    = millis() - ageS * 1000UL;
    state.sat.bRestoredOutdoorValid = true;
    SATDebugTf(PSTR("SAT: outside temperature restored (%.1f C, age=%lus)\r\n"), outside, (unsigned long)ageS);
  }
  if (savedTs == 0) {
    SATDebugTln(F("SAT: PID state discarded (no time stamp)"));
    return SAT_PIDLOAD_NONE;
  }
  const uint32_t ageS = (time_t)savedTs <= nowTs ? (uint32_t)(nowTs - (time_t)savedTs) : 0;
  state.sat.fPidD  = d;
  state.sat.fError = err;
  // satPidRestoreState() sets _pid_integral and _pid_rawDerivative directly
  // so the next satPidStep() warm-starts instead of cold-starting at zero.
  satPidRestoreState(i, rd);
  // The derivative time back from wall-clock to uptime; the age is capped so the uptime stamp cannot wrap past itself.
  uint32_t derivAgeS = (derivTs != 0 && (time_t)derivTs <= nowTs) ? (uint32_t)(nowTs - (time_t)derivTs) : 0;
  if (derivAgeS > 4000000UL) derivAgeS = 4000000UL;
  satPidRestoreLast(errHeld, err, hasLast && derivTs != 0, lastTemp, millis() - derivAgeS * 1000UL);
  SATDebugTf(PSTR("SAT: PID state restored (I=%.4f D=%.4f rd=%.4f err=%.3f age=%lus)\r\n"),
          i, d, rd, err, (unsigned long)ageS);
  return SAT_PIDLOAD_RESTORED;
}

// --- satPwmFlag begin
// Entry 121 (TASK-1482): whether PWM was enabled survives a restart, as thermo-nova restores
// pulse_width_modulation_enabled (pwm.py:111-114, via heating_control.py:181-182 from climate.py:169-174).
// Only the flag: the phase and its timers start fresh (satPwmReset()). Written when the mode changes between
// continuous and PWM, never for OFF, so a switch-off, trip or hand-back (satDisable()) keeps the flag. While PWM is paused through a
// full heating-off the flag is saved as off (TASK-3255, entry 594: a restart in a pause comes back in continuous). Saved from
// satControlLoopRun() on the loop task (satRestartStep() passed), so a REST mode change never writes the flash itself.
static const char SAT_PWM_STATE_FILE[] PROGMEM = "/sat_pwm_state.json";
static int8_t _sat_pwmSavedFlag = -1;   // -1 = not read yet
static struct {
  bool fileFound      : 1;   // TASK-3178: the flag file existed at the restart (for the narration)
  bool openFailLogged : 1;   // TASK-3392: the open failure is in the log already; satPwmSaveStep() tries again on every pass
} _sat_pwmFlagNote = { false, false };   // one byte together

static bool satLoadPwmEnabled()
{
  if (_sat_pwmSavedFlag < 0) {
    _sat_pwmSavedFlag = 0;
    File f = LittleFS.open(FPSTR(SAT_PWM_STATE_FILE), "r");
    if (f) {
      _sat_pwmFlagNote.fileFound = true;
      char buf[24];
      size_t len = f.readBytes(buf, sizeof(buf) - 1);
      buf[len] = 0;
      f.close();
      const char* p = strstr(buf, "\"pwm\":");
      if (p != nullptr && atoi(p + 6) == 1) _sat_pwmSavedFlag = 1;
    }
  }
  return _sat_pwmSavedFlag == 1;
}

static void satSavePwmEnabled(bool enabled)
{
  if (_sat_pwmSavedFlag == (enabled ? 1 : 0)) return;   // unchanged: no flash write
  File f = LittleFS.open(FPSTR(SAT_PWM_STATE_FILE), "w");
  if (!f) {
    if (!_sat_pwmFlagNote.openFailLogged) SATDebugTf(PSTR("SAT: PWM flag NOT saved, file open failed (pwm=%d)\r\n"), enabled ? 1 : 0);
    _sat_pwmFlagNote.openFailLogged = true;
    return;
  }
  const size_t written = f.print(enabled ? F("{\"pwm\":1}") : F("{\"pwm\":0}"));
  f.close();
  _sat_pwmSavedFlag = enabled ? 1 : 0;
  _sat_pwmFlagNote.openFailLogged = false;
  // TASK-3392: one line per write of the file, so the flash writes per heating-off can be counted in a telnet log.
  if (written == sizeof("{\"pwm\":0}") - 1) SATDebugTf(PSTR("SAT: PWM flag saved to flash (pwm=%d)\r\n"), enabled ? 1 : 0);
  else SATDebugTf(PSTR("SAT: PWM flag NOT saved, %u of 9 bytes written (pwm=%d)\r\n"), (unsigned)written, enabled ? 1 : 0);
}
// --- satPwmFlag end

// The control mode SAT starts in. Entry 121 (TASK-1482): PWM enabled before the restart comes back at once, as thermo-nova
// pwm.restore() (pwm.py:111-115, climate.py:169-176). Plain restore (TASK-3151.2, ADR-305): no wait for a MsgID 3 reply, a running
// heater or a known flow temperature. The phase starts fresh (satPwmReset()), so PWM is IDLE and sends the plain request until the
// first control tick with a flow temperature starts the ON phase (heating_control.py:149-150, pwm.py:154-155); a tick with the heater OFF
// pauses PWM like thermo-nova's pwm.suspend() (satPwmPauseOnHeaterOff(), TASK-3255, entry 593), which also saves the flag as off.
static void satRestoreControlMode()
{
  state.sat.eControlMode = SAT_MODE_CONTINUOUS;
  const bool pwm = satLoadPwmEnabled();
  if (pwm) satSetControlMode(SAT_MODE_PWM);
  // TASK-3178: say once which of the three starts this is; the change used to be silent (a lost flag looked like "SAT chose continuous").
  satNarrate_P(pwm ? PSTR("Restart: saved PWM flag, PWM resumed")
                   : _sat_pwmFlagNote.fileFound ? PSTR("Restart: saved PWM flag off, continuous")
                                       : PSTR("Restart: no saved PWM flag, continuous"));
}

// Control loop, once per pass: the PWM-enabled flag follows the mode (entry 121).
static void satPwmSaveStep()
{
  if (state.sat.eControlMode != SAT_MODE_OFF) satSavePwmEnabled(state.sat.eControlMode == SAT_MODE_PWM && !_pwm_paused);   // TASK-3255 (entry 594): paused saves as off
}

//=== Energy State Persistence (Task #196) ===
static const char* SAT_ENERGY_FILE PROGMEM = "/sat_energy.json";
static uint32_t _energyLastSaveMs = 0;

// Save interval: every hour. Energy changes slowly; hourly saves balance
// data loss vs. LittleFS write wear (rated ~100k cycles per sector).
static const uint32_t SAT_ENERGY_SAVE_INTERVAL_MS = 3600000UL; // 1 hour

void satSaveEnergyState()
{
  char buf[64];
  snprintf_P(buf, sizeof(buf), PSTR("{\"kwh\":%.3f}"), state.sat.fEnergyTotal);
  if (!fsWriterSubmit(SAT_ENERGY_FILE, buf, strlen(buf))) return;   // TASK-1989: off the loop task
  _energyLastSaveMs = millis();
  SATDebugTf(PSTR("SAT: energy saved (%.3f kWh)\r\n"), state.sat.fEnergyTotal);
}

void satLoadEnergyState()
{
  File f = LittleFS.open(FPSTR(SAT_ENERGY_FILE), "r");
  if (!f) return;
  char buf[64];
  size_t len = f.readBytes(buf, sizeof(buf) - 1);
  buf[len] = 0;
  f.close();
  // Simple parse: extract value from {"kwh":X.XXX}
  char* p;
  float kwh = 0.0f;
  if ((p = strstr(buf, "\"kwh\":")) != nullptr) kwh = atof(p + 6);
  if (kwh >= 0.0f) {
    state.sat.fEnergyTotal = kwh;
    SATDebugTf(PSTR("SAT: energy restored (%.3f kWh)\r\n"), state.sat.fEnergyTotal);
  }
}

//=== Estimated Gas Energy Persistence (Task #232) ===
static const char* SAT_EST_ENERGY_FILE PROGMEM = "/sat_energy_estimate.json";

static void satSaveEstimatedEnergy()
{
  char buf[48];
  snprintf_P(buf, sizeof(buf), PSTR("{\"kwh\":%.3f}"), state.sat.fEnergyEstimatedKWh);
  if (!fsWriterSubmit(SAT_EST_ENERGY_FILE, buf, strlen(buf))) return;   // TASK-1989: off the loop task
  state.sat.fEstEnergyLastSavedKWh = state.sat.fEnergyEstimatedKWh;
  SATTraceTf(PSTR("SAT: estimated energy saved (%.3f kWh)\r\n"), state.sat.fEnergyEstimatedKWh);
}

static void satLoadEstimatedEnergy()
{
  File f = LittleFS.open(FPSTR(SAT_EST_ENERGY_FILE), "r");
  if (!f) return;
  char buf[48];
  size_t len = f.readBytes(buf, sizeof(buf) - 1);
  buf[len] = 0;
  f.close();
  char* p;
  float kwh = 0.0f;
  if ((p = strstr(buf, "\"kwh\":")) != nullptr) kwh = atof(p + 6);
  if (kwh >= 0.0f) {
    state.sat.fEnergyEstimatedKWh    = kwh;
    state.sat.fEstEnergyLastSavedKWh = kwh;
    SATDebugTf(PSTR("SAT: estimated energy restored (%.3f kWh)\r\n"), kwh);
  }
}

//=== Write the SAT learned state to LittleFS from RAM (TASK-1286) ===
// A filesystem update writes a fresh image over the whole partition, so every file
// below is gone afterwards. The update server calls this right after the remount
// (next to writeSettings()), on the AsyncTCP task while the update flag keeps the
// control loop idle. It calls the regular savers directly: their "due" guards (the
// hourly energy timer, the 0.1 kWh estimate boundary, the 5 min PID timer) live in
// the callers, so nothing here can skip a write. RAM is fresher than the files
// were: energy is only saved hourly.
// What it does not cover: /sat_markers.json (its RAM copy, TASK-1911, is written by loopSatMarkers(); the update server
// keeps it on the heap) and /sat/sat_cycles.json is never written by the firmware.
// TASK-1771: true once initSAT() has loaded the SAT state files into RAM. setup() starts the web
// server before initSAT(), so a filesystem upload or a reboot request can arrive while RAM still holds
// the defaults; writing those would overwrite the files (an active preset came back as none after an
// OTA). Until then the update server's heap copies (KEEP_LIST) carry the files over a new image.
static bool _sat_stateLoaded = false;
bool satStateLoaded() { return _sat_stateLoaded; }   // read by the update server when a filesystem write starts

// --- satPidSave begin
// TASK-3872 (Robert, 2026-12-25): no save before the clock is set, so a good file is not overwritten before it was read back.
// Not for satDisable() and the flush: they store zeros on purpose, and a skipped save would bring the old state back later.
static bool satPidClockReady() { return !_pidFileWaitsForClock && time(nullptr) >= 1000000L; }

// A planned restart (doRestart()) and a filesystem update save at once.
void satPidSaveForRestart()
{
  if (!LittleFSmounted || !_sat_stateLoaded) return;
  if (satPidRoomSeen() && satPidClockReady()) satSavePidState();   // entry 115: a restored state with no room reading yet stays on flash
}

// The periodic save: at most once per 15 minutes, and only when a stored value changed (Robert, 2026-10-28, TASK-1415: wear of
// the flash). A power cut costs at most the last 15 minutes. The save time itself is no change, and neither are the derivative and
// outside times as text: they are computed from the save time and can differ by 1 s. Their uptime stamps count instead.
static const uint32_t SAT_PID_SAVE_MS        = 900000UL;
static const uint32_t SAT_PID_SAVE_OUTSIDE_MS = 1800000UL;   // an equal outside temperature, measured this much later, is saved again: the restore takes it for 1 hour (entry 126)
static uint32_t _pidSavedSum = 0;         // FNV-1a over the stored values of the last periodic save
static uint32_t _pidSavedOutsideMs = 0;   // when the outside temperature in it was measured

static void satPidPeriodicSave()
{
  // Entry 115: not while no room temperature has been seen since boot or reset, so a restored state stays on flash.
  if ((uint32_t)(millis() - _pidLastSaveMs) < SAT_PID_SAVE_MS || !satPidRoomSeen() || !satPidClockReady() || settings.sat.bSimulation) return;
  char buf[160];
  int n = satPidStateBuild(buf, sizeof(buf), 0);   // time 0: the integral, both derivatives and the error, without a time
  if (n < 0 || (size_t)n >= sizeof(buf)) n = 0;
  bool errHeld, tempHeld; float lastTemp; uint32_t derivMs;
  satPidGetPersistLast(&errHeld, &tempHeld, &lastTemp, &derivMs);
  float outside = 0.0f; uint32_t outsideMs = 0;
  const bool hasOutside = satResolveOutsideTemp(&outside, &outsideMs);
  snprintf_P(buf + n, sizeof(buf) - n, PSTR("%d%.3f,%lu,%d%.2f"), (int)tempHeld, lastTemp, (unsigned long)derivMs, (int)hasOutside, hasOutside ? outside : 0.0f);
  uint32_t sum = 2166136261u;
  for (const char* p = buf; *p; p++) sum = (sum ^ (uint8_t)*p) * 16777619u;
  if (sum == _pidSavedSum && !(hasOutside && (int32_t)(outsideMs - _pidSavedOutsideMs) >= (int32_t)SAT_PID_SAVE_OUTSIDE_MS)) return;
  const uint32_t before = _pidLastSaveMs;
  satSavePidState();
  if (_pidLastSaveMs == before) return;   // the queue refused it: the next tick tries again
  _pidSavedSum = sum;
  _pidSavedOutsideMs = outsideMs;
}
// --- satPidSave end

void satPersistAllToFs()
{
  if (!LittleFSmounted || !_sat_stateLoaded) return;
  satPidSaveForRestart();
  satSaveEnergyState();
  satSaveEstimatedEnergy();
  satSavePresetState();      // TASK-1487
  satHCRSaveState();
  SATDebugTln(F("SAT: learned state written to the filesystem"));
}

//=== Does SAT own the control setpoint (MsgID 1)? — TASK-1150 / ADR-179 ===
//
// Keyed on SAT being ENABLED, deliberately not on state.sat.bActive. A safety trip
// clears bActive but leaves the user's intent (settings.sat.bEnabled) untouched, and
// the boot window before the first control tick has the same shape. Keying on bActive
// would release the setpoint to other MsgID 1 writers in exactly those windows: SAT and
// another writer would take turns on TSet (the conflict sergeantd reported).
//
// One documented exception, decided by the maintainer 2026-09-22: the thermostat-timeout
// setback (OTDirect.ino) is a fail-safe and deliberately outranks this ownership. If the
// thermostat goes quiet AND SAT is not commanding, something must still keep the house
// from freezing.
// satIsEnabled(): does SAT control the boiler right now? The user's setting, or the MQTT-loss
// takeover (state.sat.bFallbackActive, TASK-1345), which never touches the setting.
static int16_t satPreSatPersisted(bool dhw) { return dhw ? settings.sat.iPreSatDhwSet : settings.sat.iPreSatMaxTSet; }
static void satPreSatPersist(int16_t sh, int16_t sw)
{
  if (settings.sat.iPreSatMaxTSet == sh && settings.sat.iPreSatDhwSet == sw) return;
  settings.sat.iPreSatMaxTSet = sh;
  settings.sat.iPreSatDhwSet  = sw;
  settingsMarkDirty();   // TASK-1541: the deferred flush (loop task) writes settings.ini; this only sets a flag, so any task may call it
}

// TASK-1541: SAT was switched off (or the unit rebooted with SAT off) while a restore was still pending: send it now,
// retried every 5 s until the queue accepts it. Runs on the loop task while SAT is disabled.
static void satRestoreLeftover()
{
  static uint32_t lastMs = 0;
  if (!(_sat_shChanged || _sat_swChanged || _sat_tcPushed) || !hasOTCommandInterface()) return;
  if (lastMs != 0 && (uint32_t)(millis() - lastMs) < 5000UL) return;
  lastMs = millis() ? millis() : 1;
  satSendRestore();
}

bool satIsEnabled()
{
#if defined(HAS_SAT) && HAS_SAT
  return settings.sat.bEnabled || state.sat.bFallbackActive;
#else
  return false;
#endif
}

bool satOwnsControlSetpoint()
{
#if defined(HAS_SAT) && HAS_SAT
  return satIsEnabled();
#else
  return false;
#endif
}

//=== Cleanly disable SAT and release boiler control ===
// persistPid=false skips the PID file write: satOtLinkStep() passes it when the OpenTherm loss comes before
// the first room reading, so a restored (or not yet restored) saved PID state stays on flash (entry 115).
static void satDiagEventsReset();   // TASK-1882: defined in the satDiagEvents block below
void satDisable(bool persistPid, bool keepPwm)
{
  SATDebugTf(PSTR("SAT: satDisable called (safety=%d fallback=%d)\r\n"),
             (int)state.sat.bSafetyTripped, (int)state.sat.bFallbackActive);
  if (!satPushWaits()) state.sat.iTCPushMs = 0;   // TASK-3900: a hand-back during the wait for the thermostat does not end it
  state.sat.bPushRefused = false;
  state.sat.iShVerdict   = 0;          // TASK-1412.13: a switched-off SAT has no SH= verdict
  state.sat.bPm25NoSlot  = false;      // TASK-1653: a switched-off SAT asks for nothing
  state.sat.bCsNotDelivered = false;   // TASK-3601: a switched-off SAT sends no setpoint
  state.sat.iCsWatchSinceMs = 0;
  _sat_pm25Unanswered    = false;
  state.sat.bRoomTempLost = false;     // narration and status start clean after a re-enable (TASK-1364)
  _sat_roomLostActive = false;
  _sat_fireplaceActive = false;
  // TASK-1365: during an OpenTherm loss the hand-back below already went out once (the loss path's own
  // satDisable() call, made with the flag still false). A user switch-off or the MQTT-takeover lift during
  // the loss only ends the loss state; the commands are not sent a second time.
  const bool handedBack = state.sat.bOtLinkLost || state.sat.bOutsideTempMissing || state.sat.bFlowTempMissing || state.sat.bConfirmHandedBack;   // ADR-439: the wait; TASK-1390: the outside-missing hand-back counts too
  // TASK-1541 (entry 240): SAT stops for good (switched off, MQTT takeover lifted, safety trip): SH=, SW= and TC=0 go back too.
  // Not for a pause with SAT still enabled (OpenTherm loss, outside temperature missing, flash): SAT resumes by itself.
  const bool restore = !satIsEnabled() || state.sat.bSafetyTripped;
  // TASK-3945 (entry 708): the option-A mark says that the setpoint did not reach the boiler on this gateway before. It ends only when SAT stops
  // for good (and with a restart, RAM only), not at a pause that SAT resumes from by itself.
  if (restore) state.sat.bCsNotDeliveredSeen = false;
  state.sat.bOutsideTempMissing = false;   // the outside-temperature gate sets it again after this call (TASK-1390)
  state.sat.bFlowTempMissing = false;      // the flow-temperature gate sets it again after this call (ADR-333)
  state.sat.bConfirmHandedBack = false;    // satRestartStep() sets it again; bConfirmWait stays, an OpenTherm loss does not end the wait (ADR-439)
  state.sat.bOtLinkLost = false;       // a switch-off ends the OpenTherm-loss state; the loss path sets it again after this call (TASK-1365)
  satDiagEventsReset();                // TASK-1882: and the no-ignition / heating-failure events (defined in the satDiagEvents block)
  _sat_flameOffSeen = false;           // a pause (OpenTherm loss, trip, fallback lift) does not track the flame: a boiler burning on resume is no ignition (entries 385/387, TASK-1942)
  // TASK-3312 (entries 622 and 626, ADR-338): an outside-temperature hand-back from PWM pauses PWM like a full heating-off (ADR-323) and keeps
  // the mode PWM; the first tick with the outside temperature back ends the pause and the normal schedule decides. The flow hand-back (ADR-338) and the
  // OpenTherm-loss hand-back (ADR-371, entry 657) do the same. Every other caller (switch-off, safety trip, fallback lift) ends PWM.
  const bool pausePwm = keepPwm && state.sat.eControlMode == SAT_MODE_PWM;
  if (pausePwm) satPwmPauseOnHeaterOff(true);
  else satSetControlMode(SAT_MODE_OFF);
  satCycleSkipAutoSwitch();            // no overshoot start survives a switch-off, trip or OT loss (TASK-1367; firmware choice: thermo-nova keeps it, climate.py:544-545 returns before update())
  if (!pausePwm) satPwmReset();        // also when the mode was not PWM: a safety trip must leave no stale PWM state
  _sat_lastControlCS = 0.0f;
  _sat_requestedSetpoint = 0.0f;
  state.sat.bActive = false;
  state.sat.bNoHeatAsked = false;
  state.sat.fFinalSetpoint = 0.0f;
  state.sat.bHeatingOff = false;       // TASK-3311: no control setpoint, no marker
  satResetControlState();              // zone integrals too (thermo-nova HVAC OFF, climate.py:583), applied on the loop task: satDisable() also runs on the async_tcp task (updateSetting)
  satPidReset();
  if (persistPid) satSavePidState();   // Persist zeros after reset so next boot cold-starts (AC #5)
  satSaveEnergyState();      // Persist energy total before reset (Task #196)
  satSaveEstimatedEnergy();  // Persist estimated gas energy before reset (Task #232)
  satHCRReset();        // Reset daily-median recommendation (Task #228)
  // Intentional: when SAT is DISABLED, release boiler control to the thermostat (CS=0) so the
  // physical thermostat resumes authority -- OTGW is a gateway between thermostat and boiler.
  // (This is the disabled-handover only; while SAT is ENABLED it implements a per-heating-system
  // COLD_SETPOINT cold-cutoff that commands the boiler off on low demand -- see ADR-150 / TASK-891.2.)
  // TASK-3813 (ADR-344 Verification 6): the CS= from before the hand-back is forgotten here. A hot-water tick after it sends MM= (entry 220), which
  // makes the shared cache valid again, and satPicCSKeepalive() then repeated the old CS=. Not in satResetCmdCache(): that also runs after a PIC
  // restart, where the keepalive of a draw must go on (entry 232).
  state.sat.fLastSentCS = 0.0f;
  if (handedBack) {
    satResetCmdCache();
    SATDebugTln(F("SAT: disabled during an OpenTherm loss, hand-back already sent"));
    if (restore) {                         // TASK-1541: the loss hand-back did not restore SH=, SW=, TC=
      _sat_releaseRestore = true;
      if (!satSendRestore()) _sat_releasePending = true;
    }
    return;
  }
  // TASK-1346: CH=1 also hands back the CH override. CH= only counts while a CS override is
  // active (gateway.asm:53, pyotgw.py:602-603), but the flag itself stays: when a
  // later CS= sets an override, SAT's last CH=0 would switch central heating off again. CH=1 restores the default state of that flag.
  // TASK-1344: MM=T releases SAT's MM override (MM=0 in PWM). A non-numeric value clears it on
  // the PIC (gateway.asm:4752 SetMaxModLevel -> ClrMaxModLevel; pyotgw.py:542-543) and on
  // OT-Direct (MM= handler, clearWriteOverride(14)); otherwise the thermostat gets the
  // boiler back with maximum modulation 0 %.
  _sat_releaseRestore = restore;
  if (!satSendRelease(restore)) _sat_releasePending = true;   // TASK-1574 (commit-on-success): satRetryRelease() repeats it
  // TASK-565: clear the last-sent cache so the next satControlLoop
  // (re-enable, fallback, or recommissioning) re-emits all four SAT commands.
  satResetCmdCache();
  SATDebugTln(F("SAT: disabled, sent CS=0 to release boiler control"));
  // No MQTT publish here: satDisable() and satClearSafetyTrip() are also reached from the
  // async_tcp task (REST, settings POST) and the loop task owns the MQTT publish state
  // (TASK-1176). satControlLoop() publishes the new state on its next pass (TASK-1284).
}

// --- satOtLink begin
// TASK-1365, Sergeant D entries 39 and 47: when SAT sees no valid OpenTherm it hands the boiler back
// once, with the same commands as a user switch-off (satDisable(): CS=0, CH=1, MM=T), and then sends
// nothing to the boiler until a boiler reply arrives again. SAT stays enabled; settings are untouched.
// Decided: what counts as "no valid OpenTherm" is Q33 A (Robert, 2026-10-26) and the automatic resume
// is Q34 A (Sergeant D, entry 79; docs/sat/open-questions.md).
// Rule: no boiler reply (B frame) for 30 s. Any B frame counts, a Data-Invalid reply
// included (OTDirect.ino bridges it as 'B'; the PIC prints it as a B line). Measured with millis()
// (state.otBus.iBoilerLastSeenMs), because time() jumps at NTP sync. Silence is measured from the
// later of the last B frame and _sat_otLinkBaseMs: SAT's first pass after boot, the last pass on
// which SAT was disabled or a flash ran, or the last exempt pass. A slow boot, a flash, a switch-off
// or an exempt period therefore does not count as silence.
// Resume: the first B frame stamped after the hand-back (a changed stamp, so a millis() wrap during
// a long loss cannot fake one). The hand-back is satDisable(), which also resets the PID and the
// curve recommendation, pauses PWM when SAT was in PWM (ADR-371, entry 657: the mode stays PWM, the off
// time counts from the hand-back, a restart during the loss comes back in continuous) and persists
// the zeroed PID, except for a loss before the first room reading
// (entry 115, TASK-1365 AC#4: the saved PID state stays on flash); SAT stays enabled and keeps owning MsgID 1.
// Exempt: SAT simulation (satSimulationBlocksBusTx() keeps every SAT command off the bus, so a
// simulation started during a loss leaves the loss state) and PIC PS=1 summary mode (the PIC
// prints no B lines; the loss state is held, so only a boiler reply resumes). OT-Direct in PS=1
// still bridges every B frame and is checked normally. With no command interface at all (no PIC,
// not OT-Direct) the check is skipped, so the existing 5-tick interface trip still latches.
// A user switch-off or the MQTT-takeover lift during a loss does not send the hand-back again
// (satDisable() checks the flag). A safety trip rebases the window like a switch-off.
// Runs from satControlLoopRun() on the loop task, never from processOT().
static const uint32_t SAT_OT_LINK_LOST_MS = 30000UL;
static const uint8_t  SAT_OTLINK_NONE   = 0;
static const uint8_t  SAT_OTLINK_LOST   = 1;
static const uint8_t  SAT_OTLINK_RESUME = 2;
static uint32_t _sat_otLinkBaseMs = 0;     // seeded on SAT's first pass (satOtLinkStep)
static uint32_t _sat_otLinkLostStamp = 0;  // iBoilerLastSeenMs at the hand-back

static uint8_t satOtLinkDecide(uint32_t nowMs, uint32_t lastBoilerMs, uint32_t baseMs, bool lost, uint32_t lostStamp)
{
  if (lost) return (lastBoilerMs != lostStamp) ? SAT_OTLINK_RESUME : SAT_OTLINK_NONE;   // only a new boiler reply resumes
  const bool alive = (lastBoilerMs != 0) && ((uint32_t)(nowMs - lastBoilerMs) < SAT_OT_LINK_LOST_MS);
  const bool quiet = !alive && ((uint32_t)(nowMs - baseMs) >= SAT_OT_LINK_LOST_MS);
  return quiet ? SAT_OTLINK_LOST : SAT_OTLINK_NONE;
}

// Returns true while the link is lost: the caller ends the pass before any sender runs.
static bool satOtLinkStep()
{
  static bool seeded = false;              // silence counts from SAT's first pass, not from the ESP boot
  const uint32_t nowMs = millis();
  if (!seeded) { seeded = true; _sat_otLinkBaseMs = nowMs; }
  if (!hasOTCommandInterface()) {          // no PIC, no OT-Direct: the 5-tick interface trip (SAT_MAX_PIC_FAILS) handles it
    _sat_otLinkBaseMs = nowMs;
    return state.sat.bOtLinkLost;          // a loss entered earlier is held
  }
  const bool picSummary = state.otBus.bPSmode && isPICEnabled();
  if (settings.sat.bSimulation || picSummary) {
    _sat_otLinkBaseMs = nowMs;             // leaving the exemption starts a fresh 30 s window
    if (!settings.sat.bSimulation || !state.sat.bOtLinkLost) return state.sat.bOtLinkLost;   // PIC PS=1 holds
  }
  uint8_t action = SAT_OTLINK_RESUME;      // simulation during a loss: no bus traffic, leave the loss state
  if (!settings.sat.bSimulation) {
    action = satOtLinkDecide(nowMs, state.otBus.iBoilerLastSeenMs, _sat_otLinkBaseMs,
                             state.sat.bOtLinkLost, _sat_otLinkLostStamp);
  }
  if (action == SAT_OTLINK_LOST) {
    DebugTln(F("SAT: no boiler reply for 30 s, boiler handed back (CS=0, CH=1, MM=T)"));
    // Read before satDisable(): its satPidReset() clears the flag. No room reading yet (entry 115) or no NTP
    // time yet leaves the saved PID file alone (TASK-1365 AC#4): before NTP the NTP-gated satLoadPidState()
    // has not run, and zeros stamped with an unsynced time would make that restore discard the file.
    const bool persistPid = satPidRoomSeen() && isNTPtimeSet();
    satDisable(persistPid, true);          // the one hand-back of a loss: CS=0, CH=1, MM=T, cache reset; PWM is paused, not ended (ADR-371, entry 657)
    state.sat.bOtLinkLost = true;          // after satDisable(), which clears it
    _sat_otLinkLostStamp = state.otBus.iBoilerLastSeenMs;
    satNarrate_P(PSTR("OpenTherm lost: boiler handed back"));
  } else if (action == SAT_OTLINK_RESUME) {
    state.sat.bOtLinkLost = false;
    satResetCmdCache();                    // the next control tick re-sends CS, MM and CH
    DebugTln(F("SAT: boiler reply seen again, SAT resumes"));
    satNarrate_P(PSTR("OpenTherm back: SAT resumes"));
  }
  return state.sat.bOtLinkLost;
}
// --- satOtLink end

// --- satRestart begin
// TASK-1482 / TASK-1390, Sergeant D entries 121, 126, 129 (restart) and 56, 57 (outside temperature), with the
// hand-back of entry 47 and the resume of entry 79. Runs from satControlLoopRun() right after satOtLinkStep(),
// before every SAT sender; returns true while SAT must send nothing of its own. In time order after a boot:
//   1. initSAT() sends no SAT command (the boot CS=0 is gone, entry 129), and satBootSilenceStep() keeps SAT silent for
//      the first 60 s after the boot (entry 388); the steps below start after that.
//   2. Decide once whether the restored state is valid: the PID state restored (satLoadPidState(), which needs
//      the clock) and a valid outside temperature (restored or live, < 1 h). While the PID file waits for NTP SAT
//      sends nothing, at most SAT_BOOT_DECIDE_MS; after that the state counts as not valid.
//      - valid: nothing is sent; the PIC keeps SAT's last CS for about a minute (entry 129).
//      - not valid: the entry-47 hand-back once (CS=0, CH=1, MM=T), then quiet (entry 121).
//      - the timeout of ADR-439 is set and nobody has confirmed yet: also the hand-back, with a valid state too. Then quiet until the first
//        confirmation; only the frost guard, the fault stop of a boiler fault and PM=25 go on. After it the steps below decide as always.
//   3. SAT also waits for a boiler reply after boot (entry 121), except in simulation.
//   4. While no valid outside temperature exists: the hand-back once (satDisable(), as an OpenTherm loss), then
//      quiet; the first pass with a valid one resumes (entries 56, 57, 79). Status: state.sat.bOutsideTempMissing.
//   5. The first pass through all gates after a boot makes the control tick due at once, so SAT takes over within
//      a pass and not one interval later: OT-Direct boards have no PIC that holds the last CS.
// thermo-nova skips a control pass while the outside temperature is None (climate.py:544-545); it has no gateway
// boot and restores only the PWM flag, setpoint and modulation value at a Home Assistant restart
// (heating_control.py:181-191).
static const uint32_t SAT_BOOT_DECIDE_MS = 60000UL;   // longest wait for NTP before the restored state counts as not valid
static uint8_t  _sat_bootPidLoad      = SAT_PIDLOAD_NONE;
static bool     _sat_bootDecided      = false;
static bool     _sat_bootTakeover     = false;   // first pass through the gates after boot still to come
static bool     _sat_quietHandedBack  = false;   // the boot hand-back is on the bus and SAT sent nothing of its own since
static uint32_t _sat_bootStartMs      = 0;

// Entry 388 (Sergeant D 2026-11-16, Q-357a: "Wait 60 seconds ( don't send any commands ) and then B"): after a boot SAT sends
// nothing of its own for 60 s, counted from satBootCountStartMs(). The gate sits in satControlLoopRun() before satOtLinkStep() and
// satRestartStep(), so the OpenTherm-loss hand-back, the restart hand-back, the TC= push, the mode logic and every sender wait
// too. It changes no SAT state: when it opens, satRestartStep() decides the boot as before, and until the first room
// temperature the output is the heating curve only (satPidCurveOnly(), option B; entry 357's curve + P + I + D is for 2.1.0).
// Boot only: enabling SAT later is not delayed. thermo-nova has no gateway boot (see above), so this is a firmware rule.
static const uint32_t SAT_BOOT_SILENCE_MS = 60000UL;
static bool _sat_bootSilenceDone = false;
static bool satBootSilenceOver() { return _sat_bootSilenceDone; }   // TASK-3780: the frost guard waits with SAT

// Entry 703 (TASK-3339): without a thermostat the 60 s count from our first message to the boiler. The gateway may wait up to 15 s for the
// network cable before initSAT() (ADR-369) and already talks to the boiler then. The earlier of the two moments counts, so the silence is never
// longer than 60 s from initSAT(). Milliseconds, because the 32 bit us clock wraps after 71.6 minutes.
static uint32_t satBootCountStartMs()
{
#if HAS_DIRECT_OT
  const uint32_t frameMs = otdOwnFirstFrameMs();
  if (frameMs != 0 && (int32_t)(frameMs - _sat_bootStartMs) < 0) return frameMs;
#endif
  return _sat_bootStartMs;
}

static bool satBootSilenceStep()
{
  if (_sat_bootSilenceDone) return false;
  const uint32_t nowMs = millis();
  if ((uint32_t)(nowMs - satBootCountStartMs()) < SAT_BOOT_SILENCE_MS) return true;
  _sat_bootSilenceDone = true;
  SATDebugTf(PSTR("SATBOOT phase=silence_end ms=%lu\r\n"), (unsigned long)nowMs);
  return false;
}

static void satRestartNotePidLoad(uint8_t result)
{
  if (!_sat_bootDecided) _sat_bootPidLoad = result;
}

// ADR-338 decision point 5 (OQ6, Sergeant D chose option A, entry 638): a flame the thermostat lit during the flow hand-back does not move the
// paused PWM cycle. The pause keeps its OFF phase and its off time, so the flame is cut (CS=10, CH=0, no relight) until the off time is over.
// This function only narrates it; the behaviour is the existing OFF phase. The test that pins it:
// tests/test_sat_flow_resume_3036.py, test_flame_lit_during_hand_back_follows_option_a.
static void satFlowResumeWithFlame()
{
  if (state.sat.eControlMode != SAT_MODE_PWM || !_pwm_paused) return;
  if (settings.sat.iAfterStop == 1) return;                  // TASK-3738: the pause ends in continuous, there is no off time to wait for
  if (!(OTcurrentSystemState.SlaveStatus & 0x08)) return;   // MsgID 0 slave status, bit 3: flame on
  satNarrate_P(PSTR("Flame burning at the takeover: the paused PWM cycle decides, its off time still applies"));
}

static bool satRestartStep()
{
  const uint32_t nowMs = millis();
  const bool waits = state.sat.bConfirmWait && _sat_confirm.confirmedMs == 0 && settings.sat.iConfirmTimeoutMin != 0;
  if (!waits && (state.sat.bConfirmWait || state.sat.bConfirmHandedBack)) {   // confirmed, switched off and on, or the timeout went to 0
    state.sat.bConfirmWait = false;
    if (_sat_bootDecided) {                  // before the decision nothing was held back yet
      state.sat.bConfirmHandedBack = false;
      if (settings.sat.bPushSetpoint && !satPushWaits()) satEnqueueIfChangedTC(settings.sat.fTargetTemp);   // the push of the boot decision
      satNarrate_P(PSTR("Wait for the outside controller is over"));   // the gates below decide; _sat_bootTakeover makes the first tick due at once
    }
  }
  if (!_sat_bootDecided) {
    const bool waitNtp = (_sat_bootPidLoad == SAT_PIDLOAD_WAIT_NTP) &&
                         (uint32_t)(nowMs - satBootCountStartMs()) < SAT_BOOT_DECIDE_MS;
    if (waitNtp) return true;
    const bool valid = !waits && (_sat_bootPidLoad == SAT_PIDLOAD_RESTORED) && satOutsideTempFresh();
    if (!valid && !hasOTCommandInterface()) return true;   // the hand-back goes out once an interface is ready
    _sat_bootDecided = true;
    _sat_bootTakeover = true;
    if (valid) {
      DebugTln(F("SAT: restored state valid, SAT takes over on its first tick (nothing sent at boot)"));
      satNarrate_P(PSTR("Restart: restored state valid, SAT resumes"));
    } else {
      _sat_releaseRestore = false;         // TASK-1541: a restart hand-back is not a switch-off, SAT takes over after it
      if (!satSendRelease(false)) _sat_releasePending = true;   // TASK-1574 (commit-on-success): satRetryRelease() repeats it
      satResetCmdCache();
      _sat_quietHandedBack = true;
      if (waits) {
        DebugTln(F("SAT: boiler handed back (CS=0, CH=1, MM=T) until the outside controller confirms"));
        satNarrate_P(PSTR("Restart: boiler handed back until the outside controller confirms"));
      } else {
        DebugTln(F("SAT: no valid restored state, boiler handed back (CS=0, CH=1, MM=T) until a boiler reply and an outside temperature"));
        satNarrate_P(PSTR("Restart: boiler handed back until OpenTherm and outside temperature are valid"));
      }
    }
    // TASK-1520 (maintainer decision 2026-10-31): push SAT's target to the thermostat at the boot decision, not at
    // the first control tick, which waits for a boiler reply and an outside temperature (gruijter: 5 min). Follow
    // thermostat adopts a dial change only after a TC= since boot (entry 2), so a change in that wait was lost.
    // TASK-3900: not when SAT is switched on for the first time since the boot and the thermostat's setpoint is still to come.
    if (settings.sat.bPushSetpoint && !satPushWaits()) satEnqueueIfChangedTC(settings.sat.fTargetTemp);
    // TASK-1521: boot milestone, ms since boot (parsed by scripts/sat_log_to_csv.py)
    SATDebugTf(PSTR("SATBOOT phase=decide ms=%lu valid=%d pidload=%u ntp=%d tc=%d\r\n"), (unsigned long)nowMs,
               (int)valid, (unsigned)_sat_bootPidLoad, (int)isNTPtimeSet(), (int)settings.sat.bPushSetpoint);
  }
  if (waits) {
    if (satBoilerFaultNow()) {             // ADR-439, ADR-344: the pass goes on to the fault stop (CS=10, CH=0), which clears _sat_quietHandedBack
      state.sat.bConfirmHandedBack = false;
      return false;
    }
    if (!state.sat.bConfirmHandedBack) {
      if (!_sat_quietHandedBack) {           // a fault stop is on the bus
        satDisable(satPidRoomSeen() && isNTPtimeSet(), true);   // not satSendRelease(): that leaves bActive on, and then satRetryRelease() drops a retry
        _sat_quietHandedBack = true;
        satNarrate_P(PSTR("Boiler fault gone: boiler handed back until the outside controller confirms"));
      }
      state.sat.bConfirmHandedBack = true;   // after satDisable(), which clears it
    }
    satPm25PollStep();   // the pass ends here, before its own call
    return true;
  }
  if (!settings.sat.bSimulation && state.otBus.iBoilerLastSeenMs == 0) return true;   // no boiler reply since boot
  if (!_sat_bootBoilerLogged) {            // TASK-1521: boot milestone, first pass with a boiler reply
    _sat_bootBoilerLogged = true;
    SATDebugTf(PSTR("SATBOOT phase=boiler ms=%lu\r\n"), (unsigned long)nowMs);
  }
  if (!satOutsideTempFresh()) {
    // TASK-3424 (ADR-344, entries 606, 623, 629, 639, 656 and 658): this gate returns before the flow gate below, so a boiler fault ends a standing flow
    // hand-back here too. With that flag left set the frost guard would send CS=30 against the fault stop. The flow gate hands back again after the fault.
    if (OTcurrentSystemState.SlaveStatus & 0x01) state.sat.bFlowTempMissing = false;
    if (!state.sat.bOutsideTempMissing) {
      // TASK-3328 (entries 606, 623, 625, 629): a boiler fault wins over this hand-back. While the fault bit is set the pass goes on to the
      // fault stop in satControlLoopRun() (CS=10, CH=0); bOutsideTempMissing stays false, so when the fault is gone and the outside
      // temperature is still missing the next pass hands the boiler back here.
      if (OTcurrentSystemState.SlaveStatus & 0x01) return false;
      if (!_sat_quietHandedBack) {
        const bool persistPid = satPidRoomSeen() && isNTPtimeSet();   // as the OpenTherm loss (entry 115, TASK-1365 AC#4)
        satDisable(persistPid, true);      // the one hand-back: CS=0, CH=1, MM=T, cache reset; PWM is paused, not ended (TASK-3312)
      }
      state.sat.bOutsideTempMissing = true;   // after satDisable(), which clears it
      DebugTln(F("SAT: no outside temperature younger than 1 h, boiler handed back (CS=0, CH=1, MM=T)"));
      satNarrate_P(PSTR("Outside temperature missing: boiler handed back"));
    } else if (OTcurrentSystemState.SlaveStatus & 0x01) {
      // TASK-3386 (ADR-344, entries 656 and 658): a boiler fault that starts DURING this hand-back ends it. The flag goes, the pass goes on to the fault stop in
      // satControlLoopRun() (CS=10, CH=0), which also clears _sat_quietHandedBack. When the bit clears and the outside temperature is still missing, the hand-back
      // branch above sends CS=0, CH=1, MM=T again.
      state.sat.bOutsideTempMissing = false;
      DebugTln(F("SAT: boiler fault during the outside-temperature hand-back, hand-back ended, fault stop takes over"));
      satNarrate_P(PSTR("Boiler fault: outside-temperature hand-back ended, fault stop"));
      return false;
    }
    return true;
  }
  if (state.sat.bOutsideTempMissing) {
    state.sat.bOutsideTempMissing = false;
    satResetCmdCache();                    // the next control tick re-sends CS, MM and CH
    DebugTln(F("SAT: outside temperature valid again, SAT resumes"));
    satNarrate_P(PSTR("Outside temperature back: SAT resumes"));
#ifdef OTGW_SAT_HEAP_TRACE
    OTGW_SAT_HEAP_TRACE();                 // TASK-2019 diagnostics: heap trace of the passes that follow (MQTTstuff.ino)
#endif
  }
  // Flow temperature gate (ADR-333, Sergeant D entry 471 point 2 and entry 472 = Q-471a A; it replaces the keep-control rule of
  // entries 218 and 241). A flow that satFlowFeedClass() does not class as fresh (Data-Invalid or Unknown-DataID, or no valid
  // sample for SAT_FLOW_VALID_MS = 60 s) hands the boiler back once, through the same pause as the missing outside
  // temperature, and SAT sends nothing until the flow is fresh again. The 60 s is the one inside the feed class: no second timer.
  // A boot whose ID25 was never received waits SAT_FLOW_NEVER_GRACE_MS (360 s) from the boot before it counts as missing, so SAT's own
  // PM=25 gets its chance (entry 620); the PM=25 read goes on during the hand-back (entry 621). The resume is in the mode SAT had before
  // (entries 471, 472, 624): from PWM the paused PWM continues after its off time (satDisable keepPwm, ADR-338), from continuous it is the
  // normal start. A boiler fault wins over the hand-back (entry 623, below).
  {
    const SatFeedClass flowClass = satFlowFeedClass();
    const bool bootGrace = flowClass == SatFeedClass::NeverReceived &&
                           (uint32_t)(nowMs - _sat_bootStartMs) < SAT_FLOW_NEVER_GRACE_MS;
    if (!satFeedClassIsFresh(flowClass) && !bootGrace) {
      if (!state.sat.bFlowTempMissing) {
        // Entry 623 (Q-FAULTSTOP1 = A), ADR-333 OQ6: a boiler fault wins over this hand-back. While the fault bit is set the pass goes on to the
        // fault stop in satControlLoopRun() (CS=10, CH=0); bFlowTempMissing stays false, so when the fault is gone and the flow is still not
        // fresh the next pass hands the boiler back here. A fault that appears during a hand-back ends it (TASK-3386, ADR-344, entries 656 and 658; the branch below).
        if (OTcurrentSystemState.SlaveStatus & 0x01) return false;
        if (!_sat_quietHandedBack) {
          const bool persistPid = satPidRoomSeen() && isNTPtimeSet();
          satDisable(persistPid, true);      // the one hand-back: CS=0, CH=1, MM=T, cache reset; PWM is paused, not ended (ADR-338, entries 622 and 626)
        }
        state.sat.bFlowTempMissing = true;   // after satDisable(), which clears it
        state.sat.iFlowHandBacks++;          // counted so a flow that flaps (answer, 60 s silence, answer) shows in the telnet narration
        DebugTln(F("SAT: boiler flow temperature not valid, boiler handed back (CS=0, CH=1, MM=T)"));
        satNarratef_P(PSTR("Flow temperature missing: boiler handed back (hand-back %lu since boot)"), (unsigned long)state.sat.iFlowHandBacks);
      } else if (OTcurrentSystemState.SlaveStatus & 0x01) {
        // TASK-3386 (ADR-344, entries 656 and 658): the same for the flow hand-back; the fault stop sends CS=10, CH=0, and when the bit clears with the flow still
        // not fresh the branch above hands back again (a new hand-back, counted).
        state.sat.bFlowTempMissing = false;
        DebugTln(F("SAT: boiler fault during the flow hand-back, hand-back ended, fault stop takes over"));
        satNarrate_P(PSTR("Boiler fault: flow hand-back ended, fault stop"));
        return false;
      }
      satPm25PollStep();   // the loop returns here, before its own call: SAT's PM=25 must still run (PIC board, thermostat never reads MsgID 25)
      return true;
    }
    if (state.sat.bFlowTempMissing) {
      state.sat.bFlowTempMissing = false;
      satResetCmdCache();                    // the next control tick re-sends CS, MM and CH
      timerSATControl_due = nowMs;           // the first control tick of the resume comes at once, not one control interval later
      DebugTln(F("SAT: boiler flow temperature valid again, SAT resumes"));
      satNarrate_P(PSTR("Flow temperature back: SAT resumes"));
      satFlowResumeWithFlame();              // ADR-338 OQ6: the flame the thermostat lit during the hand-back
    }
  }
  if (!_sat_bootOutsideLogged) {           // TASK-1521: boot milestone, first pass with a valid outside temperature
    _sat_bootOutsideLogged = true;
    SATDebugTf(PSTR("SATBOOT phase=outside ms=%lu\r\n"), (unsigned long)nowMs);
  }
  _sat_quietHandedBack = false;
  if (_sat_bootTakeover) {
    _sat_bootTakeover = false;
    timerSATControl_due = nowMs;           // takeover in this pass, not one control interval after boot
    SATDebugTf(PSTR("SATBOOT phase=takeover ms=%lu since_sat_start_ms=%lu\r\n"), (unsigned long)nowMs,
               (unsigned long)(nowMs - _sat_bootStartMs));
#ifdef OTGW_SAT_HEAP_TRACE
    OTGW_SAT_HEAP_TRACE();                 // TASK-2019 diagnostics (a second call while armed does nothing)
#endif
  }
  return false;
}
// --- satRestart end

//=== Flush short-lived SAT data (Task #237) ===
// Clears PID integral and cycle window from both memory and LittleFS.
// Called on manual flush (MQTT sat/flush or REST POST /api/v2/sat/flush).
void satFlushShortLivedData()
{
  // Reset PID integral (only the integral — P and D terms don't need clearing)
  state.sat.fPidI = 0.0f;
  satPidReset();
  satSavePidState();         // Persist zeros so next boot does not restore stale integral (AC #5)
  // Flush cycle window (in-memory and file)
  satFlushCycleWindow();
  SATDebugTln(F("SAT: short-lived data flushed (PID integral + cycle window)"));
}

//=====================================================================
//=== Handle SAT heating_mode payload ===
//=====================================================================
// Map "eco"/"comfort" string aliases to the numeric SATheatingmode setting
// (1=eco, 0=comfort); passthrough any other payload so REST/MQTT callers can
// still send a bare number. Kept here alongside the other satHandle* helpers
// so MQTT/REST transport layers stay free of SAT-specific string tokens
// (ARCH-L3 2026-04-18 review).
void satHandleHeatingMode(const char* value)
{
  if (!value || !*value) return;
  if (strcasecmp_P(value, PSTR("eco")) == 0) {
    updateSetting("SATheatingmode", "1");
  } else if (strcasecmp_P(value, PSTR("comfort")) == 0) {
    updateSetting("SATheatingmode", "0");
  } else {
    updateSetting("SATheatingmode", value);
  }
}

void satHandleControlMode(const char* value)
{
  if (!value || !*value) return;
  // TASK-1265: "off" switches SAT off, the same as sat/enabled 0. Without this,
  // atoi("off") == 0 selected auto below and SAT kept running.
  if (strcasecmp_P(value, PSTR("off")) == 0) {
    satHandleEnabled("0");
    return;
  }
  // TASK-3151.4 (ADR-305 decision 8, entry 519): the mode command is ignored. SAT chooses between continuous and PWM by itself,
  // as thermo-nova, which has no mode command (climate.py: only HEAT and OFF). The endpoint stays so that Home Assistant
  // automations that send it do not break; it answers with a log line and changes nothing (sat/control_mode stays 0 = auto).
  // "off" above is not a mode: it is the SAT switch-off and stays. Removal of the endpoint comes in a later release.
  SATDebugTf(PSTR("SAT: control_mode '%s' ignored, control_mode is no longer used\r\n"), value);
  satNarratef_P(PSTR("control_mode '%.16s' is no longer used: SAT switches between continuous and PWM by itself"), value);   // the value comes from outside: bounded
}

//=====================================================================
//=== Send SAT Status as JSON (for REST API) ===
//=====================================================================
// TASK-1695: one refused external CV control command: counted, remembered (bounded) and logged to telnet.
void satNoteExternalRefused(const char* buf, int len)
{
#if defined(HAS_SAT) && HAS_SAT
  state.sat.iExtCmdRefused++;
  const int cap = (int)sizeof(state.sat.sExtCmdLastRefused) - 1;
  const int n = (buf == nullptr || len < 0) ? 0 : (len < cap ? len : cap);
  if (n > 0) memcpy(state.sat.sExtCmdLastRefused, buf, n);
  state.sat.sExtCmdLastRefused[n] = 0;
  DebugTf(PSTR("CmdQueue: %s refused, SAT is enabled (disable SAT to control the boiler from outside)\r\n"), state.sat.sExtCmdLastRefused);
#else
  (void)buf; (void)len;
#endif
}

// ADR-217: one line of the Classic port 25238 bridge dropped whole while SAT is enabled (non-text byte or longer than the line buffer).
void satNoteBridgeDropped(const char* reasonP)
{
#if defined(HAS_SAT) && HAS_SAT
  state.sat.iExtBridgeDropped++;
  DebugTf(PSTR("Net2Ser: line dropped (%s), SAT is enabled (disable SAT for binary data such as a PIC upgrade)\r\n"), reasonP);
#else
  (void)reasonP;
#endif
}

// begin sat-status-live record
// TASK-1885: the boiler's actual flow, return and flame, and the age of the room and outside temperature, for
// /api/v2/sat/status. Filled once in the snapshot, never inside the emit closure.
struct SatStatusLive {
  float   flowTemp;      // NAN when SAT has no flow temperature (the 0.0 "missing" of satGetFlowTemp())
  float   returnTemp;    // NAN when SAT has no return temperature (satReturnFresh() false)
  bool    flameOn;
  int32_t roomAgeS;      // -1: no age known
  int32_t outsideAgeS;   // -1: no valid outside temperature
};

// Age in whole seconds of a sample taken at sampleMs, -1 when there is none (the convention of last_seen_age_s in
// GET /api/v2/otgw/messages/<id>, TASK-1871). Unsigned difference, so a millis() wrap gives the right age.
static int32_t satSampleAgeS(bool have, uint32_t sampleMs, uint32_t nowMs)
{
  return have ? (int32_t)((uint32_t)(nowMs - sampleMs) / 1000UL) : -1;
}

// The same values as satGetFlowTemp()/satGetReturnTemp() without satSimNoiseOffset(): that call advances the
// simulation's noise sequence, so a REST poll must not make it.
static float satStatusFlowTemp()
{
  if (settings.sat.bSimulation) return state.sat.fSimFlowTemp;
  return satFeedClassIsFresh(satFlowFeedClass()) ? OTcurrentSystemState.Tboiler : NAN;
}

static float satStatusReturnTemp()
{
  if (settings.sat.bSimulation) return state.sat.fSimReturnTemp;
  return satReturnFresh() ? OTcurrentSystemState.Tret : NAN;
}

// When the room temperature that satGetRoomTemp() just returned was measured. TASK-3011: read from the source that call
// recorded (_sat_roomSrc), so the age follows the primary room source setting without repeating the source order. The age
// of a multi-area average is that of its oldest area. false: no age known (no reading, the fallback estimate, or a Tr
// that did not come from a thermostat frame, e.g. a TR= feed).
static bool satRoomTempSampleMs(float roomTemp, uint32_t nowMs, uint32_t* sampleMs)
{
  if (isnan(roomTemp)) return false;
  switch (_sat_roomSrc) {
    case 'S': *sampleMs = nowMs; return true;
    case 'B': *sampleMs = state.sat.iBleTempLastMs; return true;
    case 'A': {
      uint8_t count = settings.sat.iMultiAreaCount;
      if (count > SAT_MAX_AREAS) count = SAT_MAX_AREAS;
      bool any = false;
      uint32_t oldestAge = 0;
      for (uint8_t i = 0; i < count; i++) {
        if (!state.sat.bAreaValid[i] || settings.sat.fAreaWeight[i] <= 0.0f) continue;
        const uint32_t age = (uint32_t)(nowMs - state.sat.iAreaLastMs[i]);
        if (!any || age > oldestAge) oldestAge = age;
        any = true;
      }
      if (!any) return false;
      *sampleMs = nowMs - oldestAge;
      return true;
    }
    case 'E': *sampleMs = state.sat.iExternalTempLastMs; return true;
    case 'T':
      if (state.otBus.iTrThermostatMs == 0) return false;
      *sampleMs = state.otBus.iTrThermostatMs;
      return true;
    default:  return false;   // 'F' the thermal estimate, 'N' none
  }
}

// Plain parameters, not the struct: the Arduino builder hoists a prototype of every function above the struct.
static void satEmitStatusLive(JsonEmit& je, float flowTemp, float returnTemp, bool flameOn, int32_t roomAgeS,
                              int32_t outsideAgeS)
{
  je.field(F("flow_temp"),          flowTemp);
  je.field(F("return_temp"),        returnTemp);
  je.field(F("flame_on"),           flameOn);
  je.field(F("room_temp_age_s"),    roomAgeS);
  je.field(F("outside_temp_age_s"), outsideAgeS);
}
// end sat-status-live record

// TASK-883: per-response snapshot for the chunked /v2/sat/status stream. Same
// DETERMINISM CONTRACT as DeviceInfoSnap (jsonChunked.h): the closure re-runs per
// TCP window, so every AUTONOMOUS input is frozen ONCE here — the full state copy
// freezes all state.sat.* (incl. the volatile PID/cycle/sim floats and the
// sim-trace ring), and the captured fields freeze the external OT-bus globals
// (OTcurrentSystemState.*), the millis() clock used for sim-trace ages, the BLE
// failover flag, and the results of the computed/side-effecting helpers
// (satGetRoomTemp/OutsideTemp/MaxSetpoint, satCycleGet*, satBoilerHardwarePresent,
// satGet*Name). settings.sat.* stays live (event-driven).
// begin sat-status-zones record
// TASK-3102 (entry 459): the extra rooms for /api/v2/sat/status, index 1-based, so the web UI rows of TASK-3019 can read them.
// Plain parameters, not a struct, for the same reason as satEmitStatusLive(): the Arduino builder hoists prototypes.
// A zone is active when it has had data, is not OFF, has a valid room temperature and setpoint, and is not older than the timeout.
static bool satZoneStatusActive(bool hasData, bool off, bool roomValid, bool spValid, uint32_t lastMs, uint32_t nowMs, uint32_t timeoutMs)
{
  return hasData && !off && roomValid && spValid && ((uint32_t)(nowMs - lastMs) <= timeoutMs);
}

static void satEmitStatusZones(JsonEmit& je, uint8_t n, const bool* hasData, const bool* active, const float* roomTemp, const float* setpoint)
{
  je.beginArray(F("zones"));
  for (uint8_t i = 0; i < n; i++) {
    je.beginObject();
    je.field(F("index"),     (int32_t)(i + 1));
    je.field(F("room_temp"), hasData[i] ? roomTemp[i] : NAN);   // null until the zone has received data
    je.field(F("setpoint"),  hasData[i] ? setpoint[i] : NAN);
    je.field(F("active"),    active[i]);
    je.endObject();
  }
  je.endArray();
}
// end sat-status-zones record

// TASK-3730: the lowest and highest burner output in kW, and where each value comes from. OpenTherm MsgID 17 is a percentage between that
// minimum and maximum (specification v4.2, MsgID 17), and MsgID 15 gives both: HB = maximum in kW, LB = minimum in % of it.
// Per value (Robert, 2026-12-23, TASK-3784: "nee, MsgID 15 moet winnen."): MsgID 15 when that byte is not 0, then the typed setting, then
// the default maximum or an estimated minimum of 20 % of the maximum, never 0 kW ("minimum = 20% van het maximum vermogen, niet 0").
// Only the power, energy and gas figures use this. The self-tune keeps reading the raw low byte of MsgID 15.
// enum SatPowerSrc, struct SatPowerRange: SATtypes.h (the Arduino prototypes need them above the .ino code)
static const float SAT_BOILER_CAPACITY_DEFAULT_KW = 24.0f;   // SATtypes.h fBoilerCapacity: this value counts as not typed
static const float SAT_MIN_POWER_EST_FRACTION     = 0.20f;   // estimate, typical combi boiler (as SAT_SIM_MIN_MOD_PCT)

static SatPowerRange satBoilerPowerRange()
{
  const uint8_t repMaxKw  = (uint8_t)(OTcurrentSystemState.MaxCapacityMinModLevel >> 8);
  const uint8_t repMinPct = (uint8_t)(OTcurrentSystemState.MaxCapacityMinModLevel & 0xFF);
  SatPowerRange r;
  r.boilerMaxKw = (float)repMaxKw;
  r.boilerMinKw = (repMinPct > 0 && repMinPct <= 100) ? (repMinPct / 100.0f) * (repMaxKw > 0 ? (float)repMaxKw : settings.sat.fBoilerCapacity) : 0.0f;   // % of the maximum the boiler itself reports

  r.maxKw = settings.sat.fBoilerCapacity;
  if (repMaxKw > 0) { r.maxKw = (float)repMaxKw;                                       r.maxSrc = SAT_PSRC_BOILER; }
  else if (fabsf(settings.sat.fBoilerCapacity - SAT_BOILER_CAPACITY_DEFAULT_KW) >= 0.05f) r.maxSrc = SAT_PSRC_SETTING;
  else                                                                                 r.maxSrc = SAT_PSRC_ESTIMATE;

  if (r.boilerMinKw > 0.0f) {
    r.minKw = r.boilerMinKw;
    r.minSrc = SAT_PSRC_BOILER;
  } else if (settings.sat.fBoilerMinPower > 0.0f) {
    r.minKw = settings.sat.fBoilerMinPower;
    r.minSrc = SAT_PSRC_SETTING;
  } else {
    r.minKw = SAT_MIN_POWER_EST_FRACTION * r.maxKw;
    r.minSrc = SAT_PSRC_ESTIMATE;
  }
  if (r.minKw > r.maxKw) r.minKw = r.maxKw;
  return r;
}

// TASK-3784, Robert 2026-12-23: "En als er na de onboarding dus msgid 15 voorkomt, en dat is anders dan het ingestelde, dan pas je het aan
// aan wat de ketel zelf via ID15 kenbaar maakt." (choice: overwrite the setting). Per byte that is not 0: the high byte becomes
// satboilercapacity, the low byte (% of that maximum) becomes satboilerminpower in kW. Every save wears the flash, so: only after the same
// value stood for 3 looks in 3 different minutes (one frame is enough: a PIC board may see MsgID 15 once per restart), only when a value differs by 0.5 kW or more, and then no other save for an hour. The power figures do
// not wait for this: satBoilerPowerRange() reads MsgID 15 itself. id15 is state.sat.iId15Boiler: never a replayed, loopback or SR= value. Loop task. The counters sit in padding bytes of state.sat.
static const int8_t SAT_ID15_SYNC_STABLE      = 3;
static const int8_t SAT_ID15_SYNC_HOLD_MIN    = 60;
static const float  SAT_ID15_SYNC_MIN_DIFF_KW = 0.5f;
static const float  SAT_ID15_SYNC_MAX_KW      = 100.0f;   // upper limit of both settings: a higher value would be saved again after every restart
void satEchoRearm();

static void satId15SettingEvent(const char* key, float kw)   // updateSetting() is not used here: remote telemetry has to see the change too
{
  char val[12];
  dtostrf(kw, 1, 2, val);
  remoteTelemetryEvSetting(key, val);
}

static bool satSyncBoilerLimitsFromId15(uint16_t id15, uint32_t nowMs)
{
  const uint8_t minute = (uint8_t)(nowMs / 60000UL);
  if (minute == state.sat.iId15Minute) return false;
  state.sat.iId15Minute = minute;
  if (state.sat.iId15Count < 0) { state.sat.iId15Count++; return false; }   // the hour after a save
  if (id15 == 0 || id15 != state.sat.iId15Last) {
    state.sat.iId15Last  = id15;
    state.sat.iId15Count = (id15 != 0) ? 1 : 0;
    return false;
  }
  if (state.sat.iId15Count < SAT_ID15_SYNC_STABLE && ++state.sat.iId15Count < SAT_ID15_SYNC_STABLE) return false;

  const uint8_t hb = (uint8_t)(id15 >> 8);
  const uint8_t lb = (uint8_t)(id15 & 0xFF);
  bool changed = false;
  if (hb > 0) {
    const float maxKw = fminf((float)hb, SAT_ID15_SYNC_MAX_KW);
    if (fabsf(settings.sat.fBoilerCapacity - maxKw) >= SAT_ID15_SYNC_MIN_DIFF_KW) {
      settings.sat.fBoilerCapacity = maxKw; changed = true;
      satId15SettingEvent("SATboilercapacity", maxKw);
    }
  }
  if (lb > 0 && lb <= 100) {
    const float base  = (hb > 0) ? (float)hb : settings.sat.fBoilerCapacity;
    const float minKw = fminf(roundf(base * (float)lb) / 100.0f, SAT_ID15_SYNC_MAX_KW);   // two decimals, as in settings.ini (25 % of 35 kW = 8.75)
    if (settings.sat.fBoilerMinPower <= 0.0f || fabsf(settings.sat.fBoilerMinPower - minKw) >= SAT_ID15_SYNC_MIN_DIFF_KW) {   // 0 = unknown, not 0 kW
      settings.sat.fBoilerMinPower = minKw; changed = true;
      satId15SettingEvent("SATboilerminpower", minKw);
    }
  }
  if (!changed) return false;
  state.sat.iId15Count = -SAT_ID15_SYNC_HOLD_MIN;
  settingsMarkDirty();
  satEchoRearm();   // updateSetting() is not used here: without this the broker keeps the old values while SAT is held back (TASK-3129)
  DebugTf(PSTR("[SAT] MsgID 15 %u kW / %u %%: boiler settings now max %.1f kW, min %.1f kW\r\n"), hb, lb,
          settings.sat.fBoilerCapacity, settings.sat.fBoilerMinPower);
  return true;
}

static const char* satPowerSrcName(SatPowerSrc src)
{
  return (src == SAT_PSRC_SETTING) ? "setting" : (src == SAT_PSRC_BOILER) ? "boiler" : "estimate";
}

// TASK-3771: a room temperature came in over MQTT or REST, SAT may use it, and it is too old. By its age as well: the valid flag only
// falls when SAT asks for this source, and another source can be first.
static bool satExternalTempExpired() {
  const uint32_t last = state.sat.iExternalTempLastMs;   // read before millis(): a REST request on another task can store a newer time
  if (!settings.sat.bUseExternalTemp || last == 0) return false;
  return !state.sat.bExternalTempValid || (uint32_t)(millis() - last) > settings.sat.iSensorMaxAgeS * 1000UL;
}

struct SatStatusSnap {
  OTGWState st;                       // frozen copy of every state.* the emit reads
  float    otToutside;                // OTcurrentSystemState.Toutside
  uint16_t otSlaveConfigMemberIDcode; // OTcurrentSystemState.SlaveConfigMemberIDcode
  float    roomTemp;
  const char* roomSrc;     // TASK-3015: satRoomSourceName() of that same resolve
  float    outsideTemp;
  const char* outsideSrc;  // TASK-3254: satOutsideSourceName() of that same resolve
  float    maxSetpoint;
  bool     boilerHwPresent;
  uint8_t  cyclesThisHour;
  uint32_t phaseDurationSec;
  uint32_t nowMs;                     // millis() frozen for all sim-trace age maths
  bool     bleFailoverActive;
  SatStatusLive live;                 // TASK-1885
  char     boilerStatus[20];
  char     manufacturer[12];
  char     phaseName[24];
  SatPwmPhaseRec      pwmPh[SAT_PWM_PHASE_HIST];   // TASK-1880: oldest first, pwmPhCount valid
  uint8_t             pwmPhCount;
  SatPwmPhaseCounters pwmPhCnt;
  uint8_t  zoneN;                    // TASK-3102: extra rooms in the zones array
  bool     zoneHas[SAT_MAX_ZONES], zoneActive[SAT_MAX_ZONES];
  float    zoneRoom[SAT_MAX_ZONES], zoneSp[SAT_MAX_ZONES];
  // Settings the firmware changes by itself (thermostat, window, preset, MsgID 15 sync, self-tune), and what is worked out from live
  // values: read once, or a change between two pieces of the answer moves the rest of it and breaks the JSON.
  bool     setEnabled, setSimulation, pidCurveOnly, pm25Unanswered;
  bool     extTempExpired;           // TASK-3771
  uint8_t  setHeatingMode;
  float    setTargetTemp, setCurveCoeff, setThermalCoeff, setBoilerCapacity, setBoilerMinPower;
  SatPowerRange power;
  SatConfirmView confirm;            // ADR-439
  const char* stopReason;
};

static const char* satTuneReasonName(uint8_t r);   // TASK-1881: defined in the satCurveTune block below
static const SatTuneStep& satTuneHistAt(const SatTuneHist& h, uint8_t i);   // TASK-3508: defined in the satCurveTune block below
static void satTuneHistFormat(const SatTuneHist& h, char* out, size_t n);       // TASK-3508
static float satTuneConfidence(const SatTuneHist& h, float& settled, float& stable);   // TASK-3518

// TASK-3277: the largest free block /api/v2/sat/status needs to start: the per-response snapshot SatStatusSnap (2800 B, DWARF of the
// beta.805 image, plus 56 B since; the whole OTGWState copy is 2480 B of it) plus the chunked response object and one ~1.4 KB TCP window. Estimated need
// about 4.5 KB, not measured on a unit; the floor keeps ~1.5 KB above it and stays above REST_BUSY_MIN_MAXBLOCK (4096), below which the
// 503 itself cannot be built (sendApiBusy aborts the connection).
static const uint32_t SAT_STATUS_MIN_BLOCK = 6144;

void satSendStatusJSON()
{
  const uint32_t startMs = millis();
  restPerfBegin(REST_PERF_SAT_STATUS);
  // TASK-885: emit the full SAT status field-by-field through the embedded-robust
  // JsonEmit streaming writer (no JsonDocument, no whole-response buffer). The
  // writer serialises NaN/Inf as null (matching the old satSendJsonFloat null
  // handling) and uses the default 3-decimal float width; per-field decimal
  // precision is intentionally not reintroduced. satBLESendStatusJSON() appends
  // its ble_* fields into the same open root object before the final endObject().
  // The chunked path allocates only the small fixed snapshot (no whole-response
  // cbuf); guard the snapshot alloc against a fragmented heap. TASK-3277: the floor is what this handler needs
  // (SAT_STATUS_MIN_BLOCK), not the 8192 of device/info: with a largest block of 7-8 KB the SAT page got no status for a minute.
  if (platformMaxFreeBlock() < SAT_STATUS_MIN_BLOCK) { sendApiBusyLowHeap(); return; }

  // Freeze every volatile input ONCE (see SatStatusSnap above). Helpers are called
  // in their original relative order so any side-effects (satGetOutsideTemp resolves
  // its own staleness AFTER satGetRoomTemp) match the pre-chunked behaviour.
  auto snap = std::make_shared<SatStatusSnap>();
  snap->st            = state;                          // en-bloc freeze of all state.*
  satGetBoilerStatusName(snap->boilerStatus, sizeof(snap->boilerStatus));
  snap->roomTemp      = satGetRoomTemp();
  snap->roomSrc       = satRoomSourceName();   // TASK-3015: right after the resolve it describes
  {
    // TASK-1885: the sample times come from the same resolve, right after it (satResolveOutsideTemp() is what
    // satGetOutsideTemp() calls).
    const uint32_t liveNow = millis();
    uint32_t roomMs = 0, outsideMs = 0;
    const bool roomHave = satRoomTempSampleMs(snap->roomTemp, liveNow, &roomMs);
    const bool outsideHave = satResolveOutsideTemp(&snap->outsideTemp, &outsideMs);
    snap->outsideSrc = satOutsideSourceName();   // TASK-3254: right after the resolve it describes
    snap->live.roomAgeS    = satSampleAgeS(roomHave, roomMs, liveNow);
    snap->live.outsideAgeS = satSampleAgeS(outsideHave, outsideMs, liveNow);
    snap->live.flowTemp    = satStatusFlowTemp();
    snap->live.returnTemp  = satStatusReturnTemp();
    snap->live.flameOn     = satIsFlameOn();
  }
  snap->cyclesThisHour   = satCycleGetCyclesThisHour();
  strlcpy(snap->phaseName, satCycleGetPhaseName(), sizeof(snap->phaseName));
  snap->phaseDurationSec = satCycleGetPhaseDurationSec();
  satGetManufacturerName(snap->manufacturer, sizeof(snap->manufacturer));
  snap->maxSetpoint   = satGetMaxSetpoint();
  snap->boilerHwPresent = satBoilerHardwarePresent();
  snap->otToutside    = OTcurrentSystemState.Toutside;
  snap->otSlaveConfigMemberIDcode = OTcurrentSystemState.SlaveConfigMemberIDcode;
  snap->nowMs         = millis();
  snap->extTempExpired = satExternalTempExpired();
  snap->setEnabled        = settings.sat.bEnabled;
  snap->setSimulation     = settings.sat.bSimulation;
  snap->setHeatingMode    = settings.sat.iHeatingMode;
  snap->setTargetTemp     = settings.sat.fTargetTemp;
  snap->setCurveCoeff     = settings.sat.fHeatingCurveCoeff;
  snap->setThermalCoeff   = settings.sat.fThermalCoeff;
  snap->setBoilerCapacity = settings.sat.fBoilerCapacity;
  snap->setBoilerMinPower = settings.sat.fBoilerMinPower;
  snap->pidCurveOnly      = satPidCurveOnlyActive();
  snap->pm25Unanswered    = _sat_pm25Unanswered;
  snap->confirm = satConfirmView();
  snap->stopReason = satStopReasonName();
  snap->power             = satBoilerPowerRange();
  snap->bleFailoverActive = satBLEFailoverActive();
  snap->pwmPhCount    = _pwmPhCount;               // TASK-1880: copy the ring oldest first
  for (uint8_t k = 0; k < _pwmPhCount; k++) {
    snap->pwmPh[k] = _pwmPhHist[(uint8_t)((_pwmPhHead + SAT_PWM_PHASE_HIST - _pwmPhCount + k) % SAT_PWM_PHASE_HIST)];
  }
  snap->pwmPhCnt      = _pwmPhCnt;
  {   // TASK-3102: the extra rooms, frozen with the rest
    uint8_t zc = settings.sat.iZoneCount;
    if (zc > SAT_MAX_ZONES) zc = SAT_MAX_ZONES;
    snap->zoneN = zc;
    const uint32_t zNow = millis(), zTimeoutMs = (uint32_t)settings.sat.iZoneTimeoutS * 1000UL;
    for (uint8_t i = 0; i < zc; i++) {
      const SATZoneState& z = satZones[i];
      snap->zoneHas[i]    = z.iLastUpdateMs != 0;
      snap->zoneRoom[i]   = z.fRoomTemp;
      snap->zoneSp[i]     = z.fSetpoint;
      snap->zoneActive[i] = satZoneStatusActive(snap->zoneHas[i], z.bOff, z.bRoomValid, z.bSpValid, z.iLastUpdateMs, zNow, zTimeoutMs);
    }
  }

  // DETERMINISM GATE (TASK-883): this closure reads ONLY snap->*, those settings.sat.* that only a user or MQTT changes,
  // and F()/PSTR literals. No live state.*, OTcurrentSystemState.*, millis(), or
  // satGet*()/satCycleGet*() — those would shift a field's text width between
  // window passes and corrupt the wire JSON.
  restSendChunked("application/json", [snap](JsonEmit& je) {
    je.beginObject();
    je.field(F("enabled"),              snap->setEnabled);
    je.field(F("active"),               snap->st.sat.bActive);
    je.field(F("control_mode"),         (int32_t)snap->st.sat.eControlMode);
    // MsgID 3 HB bit 4 permission and the last PWM refusal (TASK-1412.4): reason 0 none, 1 no valid reply yet, 2 bit 4 = 1;
    // path 0 other, 1 overshoot switch, 2 restart restore, 3 control_mode command, 4 PWM left while running
    je.field(F("slave_cfg_valid"),      snap->st.sat.bSlaveCfgValid);
    je.field(F("slave_low_off_denied"), snap->st.sat.bSlaveLowOffDenied);
    je.field(F("boiler_status"),       snap->boilerStatus);
    je.field(F("target_temp"),          snap->setTargetTemp);
    je.field(F("room_temp"),            snap->roomTemp);
    je.field(F("room_temp_source"),     snap->roomSrc);     // TASK-3015
    // TASK-886 review M1: distinguish "no reading" from a real 0 °C. room_temp
    // already arrives as NaN->null when no thermostat exists; mirror that for the
    // other two no-source-prone tiles so the UI shows "--" instead of a misleading
    // "0.00°C". The outside-temp helper was called FIRST at snapshot time (it
    // resolves its own staleness side-effects), then if no live source remains AND it fell
    // through to the bare OT-bus 0.0f (the firmware's own no-sensor convention, see
    // line ~1113) it is emitted as null. final_setpoint is only meaningful active.
    {
      float outsideDisp = snap->outsideTemp;
      bool outsideHasSource = snap->setSimulation || snap->st.sat.bExternalOutdoorValid ||
                              (snap->st.sat.weather.bValid && snap->otToutside == 0.0f);
      if (!outsideHasSource && outsideDisp == 0.0f) outsideDisp = NAN;
      je.field(F("outside_temp"),       outsideDisp);
    }
    je.field(F("outside_src"),          snap->outsideSrc);  // TASK-3254: sensor / weather / none
    je.field(F("heating_curve"),        snap->st.sat.fHeatingCurveValue);
    je.field(F("pid_output"),           snap->st.sat.fPidOutput);
    je.field(F("final_setpoint"),       snap->st.sat.bActive ? snap->st.sat.fFinalSetpoint : NAN);
    je.field(F("error"),                snap->st.sat.fError);
    je.field(F("pid_p"),                snap->st.sat.fPidP);
    je.field(F("pid_i"),                snap->st.sat.fPidI);
    je.field(F("pid_d"),                snap->st.sat.fPidD);
    je.field(F("pid_curve_only"),       snap->pidCurveOnly);   // TASK-1866: true = pid_i is shown, not applied
    je.field(F("kp"),                   snap->st.sat.fKp, 6);
    je.field(F("ki"),                   snap->st.sat.fKi, 6);
    je.field(F("kd"),                   snap->st.sat.fKd, 6);
    je.field(F("raw_derivative"),       snap->st.sat.fRawDerivative);
    je.field(F("coefficient"),          snap->setCurveCoeff);
    je.field(F("pwm_switch_margin"),    settings.sat.fPwmSwitchMargin);   // TASK-1888
    je.field(F("cycle_count"),          snap->st.sat.iCycleCount);
    je.field(F("cycles_this_hour"),     (int32_t)snap->cyclesThisHour);
    // TASK-1880: commanded vs realised per PWM ON phase, newest first; ignition_delay_s null = never lit
    je.field(F("pwm_phases_total"),       snap->pwmPhCnt.phases);
    je.field(F("pwm_phases_ignited"),     snap->pwmPhCnt.ignited);
    je.field(F("pwm_phases_not_ignited"), snap->pwmPhCnt.notIgnited);
    je.field(F("pwm_ignition_delay_max_s"), (int32_t)snap->pwmPhCnt.ignitionDelayMaxS);
    if (snap->pwmPhCnt.ignited) je.field(F("pwm_ignition_delay_avg_s"), (float)snap->pwmPhCnt.ignitionDelaySumS / (float)snap->pwmPhCnt.ignited, 1);
    else                        je.field(F("pwm_ignition_delay_avg_s"), NAN);
    je.beginArray(F("pwm_phases"));
    for (int k = (int)snap->pwmPhCount - 1; k >= 0; k--) {
      const SatPwmPhaseRec& ph = snap->pwmPh[k];
      je.beginObject();
      je.field(F("age_s"),            (uint32_t)((snap->nowMs - ph.startMs) / 1000UL));
      je.field(F("cmd_on_s"),         (int32_t)ph.cmdOnS);
      je.field(F("final_on_s"),       (int32_t)ph.finalOnS);
      je.field(F("len_s"),            (int32_t)ph.lenS);
      je.field(F("ignited"),          ph.ignited != 0);
      if (ph.ignited) je.field(F("ignition_delay_s"), (int32_t)ph.ignitionDelayS);
      else            je.field(F("ignition_delay_s"), NAN);
      je.field(F("flame_on_s"),       (int32_t)ph.flameOnS);
      je.field(F("end"),              ph.endReason == SAT_PWM_PHASE_END_OFF ? F("off") : F("cut"));
      je.endObject();
    }
    je.endArray();
    satEmitStatusZones(je, snap->zoneN, snap->zoneHas, snap->zoneActive, snap->zoneRoom, snap->zoneSp);   // TASK-3102
    je.field(F("last_cycle_class"),     (int32_t)satReportedLastCycleClass(snap->st.sat, snap->nowMs));
    je.field(F("cycle_max_flow"),       snap->st.sat.fCycleMaxFlow);
    je.field(F("cycle_overshoot_sec"),  snap->st.sat.fCycleOvershootSec);
    je.field(F("duty_ratio"),           snap->st.sat.fDutyRatio);
    je.field(F("overshoot_fraction"),   snap->st.sat.fOvershootFraction);
    je.field(F("underheat_fraction"),   snap->st.sat.fUnderheatFraction);
    // TASK-891.4 classifier-depth parity metrics
    je.field(F("cycle_req_setpoint_error"),  snap->st.sat.fCycleReqSetpointError);
    je.field(F("cycle_time_in_band_sec"),    snap->st.sat.fCycleTimeInBandSec);
    je.field(F("cycle_total_overshoot_sec"), snap->st.sat.fCycleTotalOvershootSec);
    je.field(F("cycle_t_first_overshoot"),   snap->st.sat.fCycleTimeToFirstOvershoot);
    je.field(F("cycle_t_sustained_overshoot"), snap->st.sat.fCycleTimeToSustainedOvershoot);
    je.field(F("off_with_demand_sec"),       snap->st.sat.fOffWithDemandSec);
    je.field(F("24h_cycles"),                (int32_t)snap->st.sat.i24hCycles);
    je.field(F("24h_duty_ratio"),            snap->st.sat.f24hDutyRatio);
    je.field(F("24h_overshoot_fraction"),    snap->st.sat.f24hOvershootFraction);
    je.field(F("24h_underheat_fraction"),    snap->st.sat.f24hUnderheatFraction);
    je.field(F("24h_long_cycle_fraction"),   snap->st.sat.f24hLongCycleFraction);
    je.field(F("cycle_phase"),          snap->phaseName);
    je.field(F("phase_duration_sec"),   (int32_t)snap->phaseDurationSec);
    je.field(F("pwm_duty"),             snap->st.sat.fPwmDutyCycle);
    je.field(F("pwm_flame_req"),        snap->st.sat.bPwmFlameRequested);
    je.field(F("active_preset"),        (int32_t)snap->st.sat.eActivePreset);
    je.field(F("mod_suppressed"),       snap->st.sat.bModSuppressed);
    je.field(F("dhw_active"),           snap->st.sat.bDhwActive);
    je.field(F("dhw_setpoint"),         settings.sat.fDhwSetpoint);
    // TASK-1279: standalone DHW control switch; SAT sends dhw_setpoint (SW=) only while it is on.
    je.field(F("dhw_enabled"),          settings.sat.bDhwEnabled);
    // TASK-516: boiler-gated master DHW enable. dhw_config_tank is derived from
    // MsgID 3 HB3 (bit 11 of the uint16 SlaveConfigMemberIDcode); the UI uses it to
    // decide whether to render the toggle. dhw_enable mirrors the user setting; only
    // acted on (HW=) when dhw_config_tank=true.
    je.field(F("dhw_config_tank"),      (bool)(snap->otSlaveConfigMemberIDcode & 0x0800));
    je.field(F("dhw_enable"),           settings.sat.bDhwEnable);
    je.field(F("control_interval_sec"), (int32_t)settings.sat.iControlInterval);
    je.field(F("confirm_timeout_min"),  (int32_t)settings.sat.iConfirmTimeoutMin);   // ADR-439
    je.field(F("confirm_state"),        satConfirmStateName(snap->confirm.state));
    je.field(F("confirm_remaining_s"),  (int32_t)snap->confirm.remainingS);
    je.field(F("stop_reason"),          snap->stopReason);
    je.field(F("fallback_active"),      snap->st.sat.bFallbackActive);
    je.field(F("push_refused"),         snap->st.sat.bPushRefused);
    je.field(F("ext_cmd_refused"),      snap->st.sat.iExtCmdRefused);          // TASK-1695
    je.field(F("ext_cmd_last_refused"), snap->st.sat.sExtCmdLastRefused);
    je.field(F("ext_bridge_dropped"),   snap->st.sat.iExtBridgeDropped);           // ADR-217
    je.field(F("sh_write"),             snap->st.sat.iShVerdict == 1 ? "accepted" : (snap->st.sat.iShVerdict == 2 ? "rejected" : (snap->st.sat.iShVerdict == 3 ? "unsupported" : "unknown")));   // TASK-1412.13, entry 252
    je.field(F("pm25_no_slot"),         snap->st.sat.bPm25NoSlot);       // TASK-1653
    je.field(F("pm25_last_unanswered"), snap->pm25Unanswered);           // TASK-3779: PIC, a slot was there but PM=25 got no answer
    je.field(F("cs_not_delivered"),     snap->st.sat.bCsNotDelivered);   // TASK-3601
    je.field(F("pm25_sent"),            snap->st.sat.iPm25Sent);
    je.field(F("pm25_answered"),        snap->st.sat.iPm25Answered);
    je.field(F("pm25_unanswered"),      snap->st.sat.iPm25Unanswered);
    je.field(F("pm28_sent"),            snap->st.sat.iPm28Sent);         // TASK-1759 part C
    je.field(F("pm28_answered"),        snap->st.sat.iPm28Answered);
    je.field(F("pm28_unanswered"),      snap->st.sat.iPm28Unanswered);
    je.field(F("room_temp_lost"),       snap->st.sat.bRoomTempLost);
    je.field(F("ot_link_lost"),         snap->st.sat.bOtLinkLost);
    je.field(F("no_ignition"),          snap->st.sat.bNoIgnition);         // TASK-1882, diagnostic only
    je.field(F("no_ignition_events"),   snap->st.sat.iNoIgnitionEvents);
    je.field(F("heating_failure"),      snap->st.sat.bHeatingFailure);     // TASK-1882, diagnostic only
    je.field(F("heating_failure_events"), snap->st.sat.iHfEvents);
    je.field(F("frost_guard_active"),   snap->st.sat.bFrostGuardActive);   // TASK-3021
    je.field(F("frost_guard_state"),    satFrostStateName(snap->st.sat.eFrostGuardState));   // TASK-3772 (ADR-379 point 6), these three from one evaluation
    je.field(F("frost_guard_room_temp"), snap->st.sat.fFrostGuardRoom);      // null when there is none
    je.field(F("frost_guard_room_temp_source"), satFrostRoomSourceName(snap->st.sat.iFrostGuardRoomSrc));
    je.field(F("heating_failure_room_start"), snap->st.sat.fHfRoomStart);  // the last 15 min window
    je.field(F("heating_failure_room_end"),   snap->st.sat.fHfRoomEnd);
    je.field(F("outside_temp_missing"), snap->st.sat.bOutsideTempMissing);   // TASK-1390
    je.field(F("flow_temp_missing"),    snap->st.sat.bFlowTempMissing);      // ADR-333
    je.field(F("fallback_reason"),      (int32_t)snap->st.sat.eFallbackReason);
    je.field(F("max_rel_modulation"),   (int32_t)settings.sat.iMaxRelModulation);
    je.field(F("current_modulation"),   (int32_t)snap->st.sat.iCurrentModulation);
    satEmitStatusLive(je, snap->live.flowTemp, snap->live.returnTemp, snap->live.flameOn, snap->live.roomAgeS,
                      snap->live.outsideAgeS);   // TASK-1885: flow_temp, return_temp, flame_on, room/outside_temp_age_s
    je.field(F("heating_system"),      (int32_t)settings.sat.iHeatingSystem);
    je.field(F("room_source"),         satPrimaryRoomSourceName(settings.sat.iRoomSource));   // TASK-3011
    je.field(F("heating_source"),          (int32_t)settings.sat.iHeatingSource);
    je.field(F("heating_source_detected"), (int32_t)snap->st.sat.iDetectedHeatingSource);
    je.field(F("manufacturer"),         snap->manufacturer);
    je.field(F("manufacturer_setting"), (int32_t)settings.sat.iManufacturer);
    je.field(F("manufacturer_detected"), (int32_t)snap->st.sat.iDetectedManufacturer);
    je.field(F("slave_memberid"),       (int32_t)snap->st.sat.iSlaveMemberID);
    je.field(F("max_setpoint_system"),  snap->maxSetpoint);
    je.field(F("max_setpoint_user"),    settings.sat.fMaxTSetUser);   // TASK-1373: 0 = not chosen (default in use)
    je.field(F("external_temp_valid"),  snap->st.sat.bExternalTempValid && !snap->extTempExpired);
    je.field(F("external_temp_expired"), snap->extTempExpired);   // TASK-3771
    je.field(F("external_outdoor_valid"), snap->st.sat.bExternalOutdoorValid);
    // PV-surplus boost (TASK-640)
    je.field(F("pv_surplus_w"),         snap->st.sat.fExternalPvSurplusW);
    je.field(F("pv_surplus_valid"),     snap->st.sat.bExternalPvSurplusValid);
    je.field(F("pv_boost_active"),      snap->st.sat.bPvBoostActive);
    je.field(F("pv_boost_applied_c"),   snap->st.sat.fPvBoostAppliedC);
    je.field(F("pv_boost_enabled"),     settings.sat.bPvBoostEnabled);
    je.field(F("safety_tripped"),       snap->st.sat.bSafetyTripped);
    je.field(F("valves_open"),          snap->st.sat.bValvesOpen);
    je.field(F("window_open"),          snap->st.sat.bWindowOpen);
    je.field(F("window_detection"),     settings.sat.bWindowDetection);
    je.field(F("push_setpoint"),        settings.sat.bPushSetpoint);
    je.field(F("flame_off_offset"),     settings.sat.fFlameOffOffset);
    je.field(F("min_start_setpoint"),   settings.sat.fMinStartSetpoint);   // TASK-3269 (entry 561)
    je.field(F("overshoot_protection"),  settings.sat.bOvershootProtection);
    je.field(F("follow_thermostat"),    settings.sat.bFollowThermostat);
    je.field(F("curve_self_tune"),      settings.sat.bCurveSelfTune);   // TASK-1525
    { // TASK-1881: self-tune progress and the hours each reason kept out of the window (telemetry, satCurveTuneGetProgress)
      const SatTuneProgress& tp = snap->st.sat.tuneProgress;
      je.beginObject(F("curve_tune"));
      je.field(F("running"),           tp.running);
      // TASK-1889 (ADR-260): the window counts hours; the old days/days_needed/clean_hours_* /hours_today fields are gone
      je.field(F("window_hours"),        (uint32_t)tp.days);
      je.field(F("window_hours_needed"), (uint32_t)SAT_CT_WINDOW_DAYS);
      je.field(F("last_decision"),     !tp.haveLast ? "none" : (tp.lastDecision > 0 ? "raise" : (tp.lastDecision < 0 ? "lower" : "hold")));
      je.field(F("last_reason"),       (const char*)tp.lastReason);
      { // TASK-3508: step history, diagnostics only (the decision never reads it); oldest step first
        const SatTuneHist& sh = tp.hist;
        je.beginObject(F("steps"));
        je.field(F("count"),      (uint32_t)sh.steps);
        je.field(F("run"),        (int32_t)sh.run);          // +k: the last k steps were raises, -k: lowers, 0: none or manual change since
        je.field(F("sign_flips"), (uint32_t)sh.flips);
        { float st = 0.0f, sb = 0.0f; const float conf = satTuneConfidence(sh, st, sb);   // TASK-3518
          je.field(F("band_hours"), (uint32_t)sh.bandHours);
          je.field(F("settled"),    st, 2);
          je.field(F("stable"),     sb, 2);
          je.field(F("confidence"), conf, 2); }
        je.beginArray(F("history"));
        for (uint8_t i = 0; i < sh.n; i++) {
          const SatTuneStep& st = satTuneHistAt(sh, i);
          je.beginObject();
          if (st.at) je.field(F("at"), (uint32_t)st.at); else je.field(F("at"), NAN, 0);   // null: no clock at that step
          je.field(F("old"),  (float)st.oldC100 / 100.0f, 2);
          je.field(F("new"),  (float)st.newC100 / 100.0f, 2);
          je.field(F("step"), ((float)st.newC100 - (float)st.oldC100) / 100.0f, 2);
          je.field(F("dir"),  st.newC100 > st.oldC100 ? "raise" : "lower");
          je.endObject();
        }
        je.endArray();
        je.endObject();
      }
      je.beginObject(F("excluded_hours"));
      for (uint8_t r = SATT_NONE + 1; r < SATT_COUNT; r++) je.field(satTuneReasonName(r), tp.exclHours[r]);
      je.endObject();
      je.endObject();
    }
    je.field(F("fireplace_mode"),       settings.sat.bFireplaceMode);
    je.field(F("flow_offset"),          settings.sat.fFlowOffset);
    je.field(F("pressure"),             snap->st.sat.fSmoothedPressure);
    je.field(F("pressure_drop_rate"),   snap->st.sat.fPressureDropRate);
    je.field(F("pressure_alarm"),       snap->st.sat.bPressureAlarm);
    je.field(F("modulation_reliable"),  snap->st.sat.bModulationReliable);
    je.field(F("setpoint_mismatch"),    snap->st.sat.bSetpointMismatch);
    { static const char* const crNames[] = { "insufficient", "increase", "decrease", "hold" };
      int crIdx = (int)snap->st.sat.eCurveRecommendation;
      if (crIdx < 0 || crIdx > 3) crIdx = 0;
      je.field(F("curve_recommendation"), crNames[crIdx]); }
    je.field(F("heating_curve_recommendation"), snap->st.sat.sHeatCurveRec);
    je.field(F("mean_error"),           snap->st.sat.fMeanError);
    je.field(F("error_stddev"),         snap->st.sat.fErrorStdDev);
    je.field(F("target_temp_step"),     settings.sat.fTargetTempStep);
    je.field(F("power_kw"),             snap->st.sat.fCurrentPower);
    je.field(F("energy_kwh"),           snap->st.sat.fEnergyTotal);
    je.field(F("boiler_capacity"),      snap->setBoilerCapacity);
    je.field(F("dhw_capacity"),         settings.sat.fDhwCapacity);
    // TASK-3730: the setting, and the range the power figure uses with the origin of each value (setting, boiler = MsgID 15, estimate)
    je.field(F("boiler_min_power"),     snap->setBoilerMinPower);
    { const SatPowerRange& pr = snap->power;
      je.field(F("power_min_kw"),         pr.minKw);
      je.field(F("power_max_kw"),         pr.maxKw);
      je.field(F("power_min_source"),     satPowerSrcName(pr.minSrc));
      je.field(F("power_max_source"),     satPowerSrcName(pr.maxSrc));
      je.field(F("power_min_boiler_kw"),  pr.boilerMinKw);   // what the boiler reports (MsgID 15), 0 = not reported; shown next to a typed value
      je.field(F("power_max_boiler_kw"),  pr.boilerMaxKw); }
    // Gas consumption estimation (Task #232)
    je.field(F("boiler_rated_kw"),      settings.sat.fBoilerRatedKW);
    je.field(F("boiler_efficiency"),    settings.sat.fBoilerEfficiency);
    je.field(F("energy_estimated_kwh"), snap->st.sat.fEnergyEstimatedKWh);
    // Preset sync (Task #46)
    je.field(F("preset_sync"),          settings.sat.bPresetSync);
    // Thermal drop learning (Task #21)
    je.field(F("thermal_coeff"),        snap->setThermalCoeff);
    je.field(F("thermal_drop_rate"),    snap->st.sat.fThermalDropRate);
    je.field(F("thermal_model_valid"),  snap->st.sat.bThermalModelValid);
    je.field(F("estimated_room"),       snap->st.sat.fEstimatedRoom);
    je.field(F("last_known_room"),      snap->st.sat.fLastKnownRoom);
    // Solar gain (Task #23)
    je.field(F("solar_gain_active"),    snap->st.sat.bSolarGainActive);
    // TASK-2015: where the sun elevation comes from (the step's freshness rule), so the web UI asks for a location only
    // when no fresh sat/sun_elevation arrives from Home Assistant
    {
      const uint8_t sunSrc = satSunElevationSource(snap->st.sat.iSunElevExtMs, snap->st.sat.bSunElevationValid,
                                                   snap->st.sat.bSunElevationLocal, snap->nowMs);
      je.field(F("sun_elevation_source"), sunSrc == 2 ? F("external") : (sunSrc == 1 ? F("local") : F("none")));
      if (sunSrc != 0) je.field(F("sun_elevation"), snap->st.sat.fSunElevation, 1);
    }
    je.field(F("indoor_rise_rate"),     snap->st.sat.fIndoorRiseRate);
    // Summer simmer (Task #24)
    je.field(F("summer_simmer"),        settings.sat.bSummerSimmer);
    je.field(F("summer_active"),        snap->st.sat.bSummerActive);
    je.field(F("summer_hours_above"),   snap->st.sat.fSummerHoursAbove);
    je.field(F("summer_threshold"),     settings.sat.fSummerThreshold);
    je.field(F("summer_min_hours"),     (int32_t)settings.sat.iSummerMinHours);
    // Simulation (Task #37 + TASK-795)
    je.field(F("simulation"),           snap->setSimulation);
    // §4.2: mirrors the inverse of the boiler-hardware-present check (frozen above)
    // so the Web UI can hide the simulation card when a real boiler is attached.
    je.field(F("sim_available"),        !snap->boilerHwPresent);
    if (snap->setSimulation) {
      je.field(F("sim_room_temp"),       snap->st.sat.fSimRoomTemp);
      je.field(F("sim_flow_temp"),       snap->st.sat.fSimFlowTemp);
      je.field(F("sim_outdoor_temp"),    snap->st.sat.fSimOutdoorTemp);
      je.field(F("sim_return_temp"),     snap->st.sat.fSimReturnTemp);
      je.field(F("sim_flame_on"),        snap->st.sat.bSimFlameOn);
      je.field(F("sim_modulation"),      (int32_t)snap->st.sat.iSimModulation);
      // §4.3 command trace
      je.field(F("last_blocked_cmd"),    snap->st.sat.sLastBlockedCmd);
      je.field(F("last_blocked_cmd_age_ms"),
                       snap->st.sat.iLastBlockedCmdMs == 0 ? (int32_t)0
                         : (int32_t)(snap->nowMs - snap->st.sat.iLastBlockedCmdMs));
      // TASK-801 F6: last_blocked_cmds[] ring, newest-first. Each element
      // {"cmd":"..","age_ms":N}. JsonEmit nested array-of-object (no manual buffer).
      {
        const uint8_t ring  = (uint8_t)(sizeof(snap->st.sat.iSimTraceMs) / sizeof(snap->st.sat.iSimTraceMs[0]));
        const uint8_t count = snap->st.sat.iSimTraceCount;
        const uint32_t nowMs = snap->nowMs;
        je.beginArray(F("last_blocked_cmds"));
        for (uint8_t k = 0; k < count; k++) {
          // newest-first: head-1-k, wrapping
          uint8_t idx = (uint8_t)((snap->st.sat.iSimTraceHead + ring - 1 - k) % ring);
          uint32_t age = (snap->st.sat.iSimTraceMs[idx] == 0) ? 0 : (nowMs - snap->st.sat.iSimTraceMs[idx]);
          je.beginObject();
          je.field(F("cmd"),    snap->st.sat.sSimTraceCmd[idx]);
          je.field(F("age_ms"), age);
          je.endObject();
        }
        je.endArray();
      }
    }
    // SAT Python parity settings (Task #82)
    je.field(F("sensor_max_age"),       (int32_t)settings.sat.iSensorMaxAgeS);
    je.field(F("pv_surplus_max_age"),   (int32_t)settings.sat.iPvSurplusMaxAgeS);   // TASK-3771
    je.field(F("error_monitoring"),     settings.sat.bErrorMonitoring);
    je.field(F("heating_mode"),         snap->setHeatingMode == 1 ? "eco" : "comfort");
    je.field(F("cycles_per_hour"),      (int32_t)settings.sat.iCyclesPerHour);
    je.field(F("after_stop"),           (int32_t)settings.sat.iAfterStop);   // TASK-3738: 0 = PWM, 1 = continuous
    je.field(F("valve_offset"),         settings.sat.fValveOffset);
    je.field(F("solar_freeze_integral"), settings.sat.bSolarFreezeIntegral);
    // Multi-area (Task #25)
    je.field(F("multi_area"),           settings.sat.bMultiArea);
    je.field(F("multi_area_count"),     (int32_t)settings.sat.iMultiAreaCount);
    if (settings.sat.bMultiArea && settings.sat.iMultiAreaCount > 0) {
      uint8_t cnt = settings.sat.iMultiAreaCount;
      if (cnt > SAT_MAX_AREAS) cnt = SAT_MAX_AREAS;
      for (uint8_t i = 0; i < cnt; i++) {
        // Dynamic per-area keys (area_0_temp ...): the key is formatted at
        // runtime, so F() cannot be used. The key buffer is passed to je.field().
        char nameBuf[20];
        // area_N_temp
        snprintf_P(nameBuf, sizeof(nameBuf), PSTR("area_%u_temp"), i);
        je.field(nameBuf, snap->st.sat.fAreaTemp[i]);
        // area_N_valid
        snprintf_P(nameBuf, sizeof(nameBuf), PSTR("area_%u_valid"), i);
        je.field(nameBuf, snap->st.sat.bAreaValid[i]);
        // area_N_weight
        snprintf_P(nameBuf, sizeof(nameBuf), PSTR("area_%u_weight"), i);
        je.field(nameBuf, settings.sat.fAreaWeight[i]);
      }
    }
    // BLE sensor status (Task #20). Appends ble_* fields from the frozen snapshot.
    satBLESendStatusJSON(je, snap->st.sat, snap->bleFailoverActive);
    je.endObject();
  });
  const uint32_t totalMs = millis() - startMs;
  restPerfCommit(REST_PERF_SAT_STATUS, totalMs);
  if (state.debug.bRestAPI) {
    DebugTf(PSTR("REST PERF sat/status total=%lums send=%lums render=%lums chunks=%lu\r\n"),
            (unsigned long)state.restperf.satStatus.iLastTotalMs,
            (unsigned long)state.restperf.satStatus.iLastSendMs,
            (unsigned long)state.restperf.satStatus.iLastRenderMs,
            (unsigned long)state.restperf.satStatus.iLastChunkCount);
  }
}

//=====================================================================
//=== MQTT Publishing ===
//=====================================================================
// TASK-1284: the always-on SAT state set. Published whether SAT is enabled or not, so an
// integration that reads the retained topics after a reboot sees "disabled" or "tripped"
// instead of the last value from before the disable. Called once per satControlLoop() pass
// (loop task only, enabled, disabled and tripped alike); the on-change shadows keep it cheap and
// the ADR-111 heartbeat keeps the retained values fresh. A REST or settings disable therefore
// reaches the broker on the next loop pass. Shadows are file-scope so satRepublishCoreState()
// can reset them.
static SATShadowB s_core_enabled, s_core_active, s_core_safety_tripped, s_core_fallback_active, s_core_push_refused, s_core_sh_rejected, s_core_pm25_no_slot, s_core_cs_not_delivered, s_core_room_temp_lost, s_core_ot_link_lost, s_core_no_ignition, s_core_heating_failure, s_core_outside_temp_missing, s_core_flow_temp_missing, s_core_external_temp_enable, s_core_simulation_available;
static SATShadowS s_core_mode, s_core_preset, s_core_control_mode, s_core_confirm_state, s_core_stop_reason;
static SATShadowS s_core_room_source;   // TASK-3011: the SATroomsource setting, retained for MQTT clients (entries 452/454)
// TASK-3736: sat/power. The control tick sends it (satPublishMQTT()), the core state sends the 0 after a stop. Not reset by
// satRepublishCoreState(): the epoch bump there sends it again, and valid must keep saying that a value went out before.
static SATShadowF s_powerShadow;

static void satPublishCoreState()
{
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return;

  publishIfChangedB(F("sat/enabled"),          settings.sat.bEnabled,       s_core_enabled,          true);
  publishIfChangedB(F("sat/active"),           state.sat.bActive,           s_core_active,           true);
  publishIfChangedB(F("sat/safety_tripped"),   state.sat.bSafetyTripped,    s_core_safety_tripped,   true);
  publishIfChangedB(F("sat/fallback_active"),  state.sat.bFallbackActive,   s_core_fallback_active,  true);
  publishIfChangedB(F("sat/push_refused"),     state.sat.bPushRefused,      s_core_push_refused,     true);
  publishIfChangedB(F("sat/sh_rejected"),      state.sat.iShVerdict == 2,   s_core_sh_rejected,      true);   // TASK-1412.13, entry 252
  publishIfChangedB(F("sat/pm25_no_slot"),     state.sat.bPm25NoSlot,       s_core_pm25_no_slot,     true);   // TASK-1653
  publishIfChangedB(F("sat/cs_not_delivered"), state.sat.bCsNotDelivered,   s_core_cs_not_delivered, true);   // TASK-3601
  publishIfChangedB(F("sat/room_temp_lost"),   state.sat.bRoomTempLost,     s_core_room_temp_lost,   true);
  publishIfChangedB(F("sat/ot_link_lost"),     state.sat.bOtLinkLost,       s_core_ot_link_lost,     true);
  publishIfChangedB(F("sat/no_ignition"),      state.sat.bNoIgnition,       s_core_no_ignition,      true);   // TASK-1882
  publishIfChangedB(F("sat/heating_failure"),  state.sat.bHeatingFailure,   s_core_heating_failure,  true);   // TASK-1882
  publishIfChangedB(F("sat/outside_temp_missing"), state.sat.bOutsideTempMissing, s_core_outside_temp_missing, true);   // TASK-1390
  publishIfChangedB(F("sat/flow_temp_missing"),    state.sat.bFlowTempMissing,    s_core_flow_temp_missing,    true);   // ADR-333
  publishIfChangedS(F("sat/confirm_state"), satConfirmStateName(satConfirmView().state), s_core_confirm_state, true);   // ADR-439; the seconds are only in REST
  publishIfChangedS(F("sat/stop_reason"), settings.sat.iStopReason != 0 ? satStopReasonName() : "none", s_core_stop_reason, true);   // an empty retained message removes the topic
  publishIfChangedB(F("sat/external_temp_enable"), settings.sat.bUseExternalTemp, s_core_external_temp_enable, true);
  // TASK-2014 / ADR-255: second availability topic of the HA simulation switch, the rule of the web UI switch (v2.js
  // satRenderSim: disabled while REST sim_available is false and simulation is off). Enabling simulation is refused
  // while a boiler answers (settingStuff.ino, TASK-795); while it is on it stays available so it can be switched off.
  publishIfChangedB(F("sat/simulation_available"), settings.sat.bSimulation || !satBoilerHardwarePresent(), s_core_simulation_available, true);

  // sat/mode is the ACTUAL control mode; sat/control_mode is the one the control_mode command
  // REQUESTED (auto/continuous/pwm). "auto" is not a mode of its own: it leaves the mode as it is (a heating start enters PWM,
  // entries 385/387) and lets the auto-switches move eControlMode, so it is kept as a separate requested value.
  static const char* const modeNames[] = { "off", "continuous", "pwm" };
  uint8_t modeIdx = (uint8_t)state.sat.eControlMode;
  if (!satIsEnabled() || state.sat.bSafetyTripped) modeIdx = 0;   // disabled or tripped: off, whatever a late command did
  publishIfChangedS(F("sat/mode"), modeNames[modeIdx < 3 ? modeIdx : 0], s_core_mode, true);
  publishIfChangedS(F("sat/control_mode"), satRequestedControlModeName(), s_core_control_mode, true);
  publishIfChangedS(F("sat/preset"), satGetPresetName(state.sat.eActivePreset), s_core_preset, true);
  // TASK-3011: the primary room source setting (the state of the MQTT command sat/room_source). In the core set so the
  // retained value is on the broker after every boot and reconnect, also while SAT is off or not yet controlling.
  publishIfChangedS(F("sat/room_source"), satPrimaryRoomSourceName(settings.sat.iRoomSource), s_core_room_source, true);
  // TASK-3736: satPublishMQTT() does not run once SAT stopped. Only after a value went out: a unit that never ran SAT gets no topic.
  if (!state.sat.bActive && s_powerShadow.valid) publishIfChangedF(F("sat/power"), 0.0f, s_powerShadow, SAT_EPS_POWER, 2, false);
}

// requestMQTTRepublishAll() (MQTT reconnect after a long outage, Home Assistant back online,
// ADR-174) calls this: zeroed shadows read as first-seen, so the next pass re-publishes.
void satRepublishCoreState()
{
  memset(&s_core_enabled, 0, sizeof(s_core_enabled));
  memset(&s_core_active, 0, sizeof(s_core_active));
  memset(&s_core_safety_tripped, 0, sizeof(s_core_safety_tripped));
  memset(&s_core_fallback_active, 0, sizeof(s_core_fallback_active));
  memset(&s_core_push_refused, 0, sizeof(s_core_push_refused));
  memset(&s_core_sh_rejected, 0, sizeof(s_core_sh_rejected));
  memset(&s_core_pm25_no_slot, 0, sizeof(s_core_pm25_no_slot));
  memset(&s_core_cs_not_delivered, 0, sizeof(s_core_cs_not_delivered));
  memset(&s_core_room_temp_lost, 0, sizeof(s_core_room_temp_lost));
  memset(&s_core_ot_link_lost, 0, sizeof(s_core_ot_link_lost));
  memset(&s_core_no_ignition, 0, sizeof(s_core_no_ignition));
  memset(&s_core_heating_failure, 0, sizeof(s_core_heating_failure));
  memset(&s_core_room_source, 0, sizeof(s_core_room_source));   // TASK-3011
  memset(&s_core_outside_temp_missing, 0, sizeof(s_core_outside_temp_missing));
  memset(&s_core_flow_temp_missing, 0, sizeof(s_core_flow_temp_missing));
  memset(&s_core_external_temp_enable, 0, sizeof(s_core_external_temp_enable));
  memset(&s_core_simulation_available, 0, sizeof(s_core_simulation_available));
  satClimateBridgeForce();   // TASK-1979 / ADR-248: the HA thermostat card's two scalar topics go out again too
  memset(&s_core_mode, 0, sizeof(s_core_mode));
  memset(&s_core_control_mode, 0, sizeof(s_core_control_mode));
  memset(&s_core_preset, 0, sizeof(s_core_preset));
  memset(&s_core_confirm_state, 0, sizeof(s_core_confirm_state));
  memset(&s_core_stop_reason, 0, sizeof(s_core_stop_reason));
  // TASK-1603: every other SAT shadow (function-static ones too) re-publishes on its next pass.
  // A uint8_t wrap is harmless: shadows compare with !=, and only a shadow that missed exactly 256 bumps
  // would skip one redundant resend; its normal change and heartbeat publishing is unaffected.
  g_satShadowEpoch++;
}

// TASK-1979 / ADR-248: the two state topics of the HA thermostat card. While SAT owns the control setpoint they carry
// SAT's target and the room temperature SAT regulates on; while it is off they carry the thermostat setpoint (TrSet) and
// room temperature (Tr), which the card showed before. Separate from satPublishMQTT(), which returns while SAT is off.
// Loop task only (satControlLoop() runs it every pass); other tasks only raise the force flag.
static SATShadowF s_climate_target, s_climate_current;
static volatile bool s_climateForce = false;
// Heartbeat as hvac_mode/hvac_action (OTGW-Core.ino, TASK-1061): both topics go out at least every
// HVAC_HEARTBEAT_INTERVAL_SEC (300 s) even when unchanged. The stamp moves only on a confirmed send.
static uint16_t s_climateTargetSent  = TRACKED_TIME_UNSEEN;
static uint16_t s_climateCurrentSent = TRACKED_TIME_UNSEEN;

// Any task: updateSetting("SATenabled") and satRepublishCoreState() ask for both topics to go out on the next pass.
void satClimateBridgeForce()
{
  s_climateForce = true;
}

static void satPublishClimateBridge()
{
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return;
  if (s_climateForce) {
    s_climateForce = false;   // cleared first; a request raised after this line is served next pass
    memset(&s_climate_target, 0, sizeof(s_climate_target));
    memset(&s_climate_current, 0, sizeof(s_climate_current));
  }
  // A due heartbeat makes the shadow read as unseen: the helper sends, or leaves it unseen when the outbox is full (retry next pass)
  if (hvacHeartbeatDue(s_climateTargetSent))  s_climate_target.valid = false;
  if (hvacHeartbeatDue(s_climateCurrentSent)) s_climate_current.valid = false;
  const bool satOn = satOwnsControlSetpoint();
  const float target  = satOn ? settings.sat.fTargetTemp : OTcurrentSystemState.TrSet;
  const float current = satOn ? satGetRoomTemp()         : OTcurrentSystemState.Tr;
  // ADR-088: one burst window around the two publishes, so the discovery drip does not allocate on top of them
  beginStatusBurst();
  bool sent = false;
  if (!isnan(target) && publishIfChangedF(F("sat/climate_target"), target, s_climate_target, SAT_EPS_TEMP, 2, true)) {
    s_climateTargetSent = currentTrackedSeconds();
    sent = true;
  }
  if (!isnan(current) && publishIfChangedF(F("sat/climate_current"), current, s_climate_current, SAT_EPS_TEMP, 2, true)) {
    s_climateCurrentSent = currentTrackedSeconds();
    sent = true;
  }
  if (sent) incrementStatusBurstPublishCount();
  endStatusBurst();
}

// TASK-3129: while true, satPublishMQTT() publishes only the settings echo and skips every topic whose value comes from the control loop
// (set around the call by satGatedEchoStep(), which owns the retry of such a pass: _sat_echoRetry).
static bool _sat_publishStaticOnly = false;
static bool _sat_echoRetry = false;

void satPublishMQTT()
{
  const bool rt = !_sat_publishStaticOnly;   // run-time topics
  // TASK-1339: each pass starts clean; a helper that meets a full outbox sets the flag again,
  // and satControlLoopRun() then repeats this publish every 500 ms. Cleared before the gates
  // below so a disabled SAT or a lost broker ends the retries (the shadows stay unpublished).
  _sat_publishRetryPending = false;
  satPublishDeferredClear();
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return;
  if (!satIsEnabled()) return;

  SATTraceTln(F("SAT: publishing MQTT state (ADR-111 on-change + heartbeat)"));
#ifdef OTGW_CONN_PROBE
  // TASK-1995: a [loop-stall] inside the SAT status burst names this function (step SAT_PUB_BEGIN -> SAT_PUB_END)
  OTGW_CONN_PROBE(CPROBE_SAT_PUB_BEGIN);
  struct SatPubEndProbe { ~SatPubEndProbe() { OTGW_CONN_PROBE(CPROBE_SAT_PUB_END); } } satPubEndProbe;
#endif

  // ---------------------------------------------------------------------------
  // ADR-111: per-topic shadows.
  // All shadows are BSS zero-initialised on first call to this function; the
  // helpers publish on first-seen, on change (with per-field tolerance), or
  // when the per-topic heartbeat (uniform random 7-11 min) is due.
  // ---------------------------------------------------------------------------
  static SATShadowS s_boiler_status, s_cycle_class, s_cycle_phase;
  static SATShadowS s_flame_status, s_manufacturer, s_heating_curve_rec;
  static SATShadowS s_room_temp_source;   // TASK-3015
  static SATShadowS s_outside_src;        // TASK-3254
  static SATShadowS s_curve_recommendation, s_modulation_state, s_pwm_state;
  static SATShadowB s_heating_mode, s_after_stop;   // two values each, so a yes/no record is enough (TASK-3738)
  static SATShadowF s_setpoint, s_heating_curve, s_pid_output, s_target;
  static SATShadowF s_error, s_pid_p, s_pid_i, s_pid_d, s_raw_derivative;
  static SATShadowF s_pwm_duty, s_duty_ratio, s_overshoot_fraction;
  static SATShadowF s_4h_avg_on, s_4h_avg_off, s_4h_avg_flow, s_4h_duty_ratio;
  static SATShadowF s_4h_overshoot, s_4h_underheat, s_4h_delta_p50, s_4h_delta_p90;
  static SATShadowF s_pwm_switch_margin, s_room_temp, s_outside_temp;
  static SATShadowF s_kp, s_ki, s_kd;
  static SATShadowF s_pre_custom_temp, s_pre_activity_temp;
  static SATShadowF s_pv_surplus_w, s_pv_boost_applied_c, s_pv_boost_delta_c;
  static SATShadowF s_pv_boost_max_indoor_c;
  static SATShadowF s_pressure, s_pressure_drop_rate;
  static SATShadowF s_error_mean, s_error_stddev;
  static SATShadowF s_energy_total, s_energy_estimated_kwh;   // sat/power: s_powerShadow
  static SATShadowF s_thermal_coeff, s_thermal_drop_rate, s_estimated_room;
  static SATShadowF s_indoor_rise_rate, s_sun_elevation;
  static SATShadowF s_summer_hours_above;
  static SATShadowF s_valve_offset;
  static SATShadowF s_area_0, s_area_1, s_area_2, s_area_3;
  static SATShadowF s_dhw_setpoint, s_max_setpoint, s_requested_setpoint, s_consumption, s_consumption_dhw;
  static SATShadowF s_heating_curve_coeff;
  static SATShadowF s_flame_off_offset, s_flow_offset, s_mod_sup_delay, s_mod_sup_offset;
  static SATShadowF s_min_start_setpoint;   // TASK-3269
  static SATShadowF s_boiler_capacity, s_dhw_capacity, s_boiler_min_power, s_boiler_rated_kw, s_boiler_efficiency;
  static SATShadowF s_summer_threshold, s_target_temp_step;
  static SATShadowF s_min_pressure, s_max_pressure, s_max_pressure_drop;
  static SATShadowF s_weather_lat, s_weather_lon;   // TASK-3016
  static SATShadowF s_preset_comfort, s_preset_eco, s_preset_away;
  static SATShadowF s_preset_sleep, s_preset_activity, s_preset_home;
  static SATShadowI s_cycles_this_hour, s_4h_cycles, s_current_modulation;
  static SATShadowI s_pwm_ph_not_ignited, s_pwm_ph_last_cmd_on, s_pwm_ph_last_ign_delay, s_pwm_ph_last_flame_on, s_pwm_ph_last_ignited;   // TASK-1880
  static SATShadowI s_pv_boost_threshold_w, s_pv_boost_hold_s, s_pv_boost_max_duration_min;
  static SATShadowI s_sensor_max_age, s_pv_surplus_max_age, s_cycles_per_hour;
  static SATShadowI s_zone_count;   // TASK-3102
  static SATShadowI s_control_interval, s_max_modulation;
  static SATShadowI s_heating_system, s_manufacturer_id;
  static SATShadowB s_flame_health, s_valves_open;
  static SATShadowB s_window_open;
  static SATShadowB s_pv_surplus_valid, s_pv_boost_active, s_pv_boost_enabled;
  static SATShadowB s_pressure_alarm, s_pressure_health;
  static SATShadowB s_modulation_reliable, s_setpoint_mismatch;
  static SATShadowB s_thermal_model_valid;
  static SATShadowB s_solar_gain_active, s_summer_active;
  static SATShadowB s_simulation;
  static SATShadowS s_sim_last_cmd;  // TASK-795 §4.3: sat/sim/last_cmd trace
  static SATShadowB s_error_monitoring, s_solar_freeze_integral;
  static SATShadowB s_device_health, s_cycle_health;
  static SATShadowB s_setpoint_sync, s_modulation_sync, s_ch_sync;
  static SATShadowB s_solar_gain_enable, s_summer_simmer_enable;
  static SATShadowB s_multi_area_enable;
  static SATShadowB s_simulation_enable, s_window_detection_enable, s_overshoot_protection_enable, s_follow_thermostat_enable, s_curve_self_tune_enable, s_fireplace_mode;
  static SATShadowB s_push_setpoint_enable, s_preset_sync_enable;
  static SATShadowB s_dhw_enabled, s_dhw_enable;
  // JSON-blob heartbeat counters (BSS zero-init == first-seen sentinel).
  static uint32_t s_pid_attrs_hb        = 0;
  static uint32_t s_cycle_attrs_hb      = 0;
  static uint32_t s_curve_rec_attrs_hb  = 0;
  static uint32_t s_climate_attrs_hb    = 0;
  // Local "last cycle count" tracker — when iCycleCount changes a new cycle
  // finished, which is the natural trigger for cycle_attributes republish.
  static uint32_t s_last_cycle_count    = 0;

  // enabled / active / mode / control_mode / preset / safety_tripped / fallback_active /
  // external_temp_enable: published once per satControlLoop() pass by the core-state publisher.

  if (rt) {   // TASK-3129 run-time topics (setpoint, PID, boiler status, cycles, 4h statistics)
  // ---------------------------------------------------------------------------
  // Key temperatures + PID state
  // ---------------------------------------------------------------------------
  publishIfChangedF(F("sat/setpoint"),       state.sat.fFinalSetpoint,    s_setpoint,      SAT_EPS_TEMP,        1, true);
  publishIfChangedF(F("sat/heating_curve"),  state.sat.fHeatingCurveValue,s_heating_curve, SAT_EPS_TEMP_COARSE, 1, true);
  publishIfChangedF(F("sat/pid_output"),     state.sat.fPidOutput,        s_pid_output,    SAT_EPS_PID_OUTPUT,  1, true);
  publishIfChangedF(F("sat/target"),         settings.sat.fTargetTemp,    s_target,        SAT_EPS_TEMP,        1, true);

  bool pidChanged = false;
  pidChanged |= publishIfChangedF(F("sat/error"), state.sat.fError, s_error,       SAT_EPS_ERROR,    2, false);
  pidChanged |= publishIfChangedF(F("sat/pid_p"), state.sat.fPidP,  s_pid_p,       SAT_EPS_PID_TERM, 2, false);
  pidChanged |= publishIfChangedF(F("sat/pid_i"), state.sat.fPidI,  s_pid_i,       SAT_EPS_PID_TERM, 2, false);
  pidChanged |= publishIfChangedF(F("sat/pid_d"), state.sat.fPidD,  s_pid_d,       SAT_EPS_PID_TERM, 2, false);

  // PID JSON attributes (Task #55) — coherent with the 4 individual publishes above.
  {
    char jsonBuf[128];
    snprintf_P(jsonBuf, sizeof(jsonBuf),
      PSTR("{\"error\":%.2f,\"proportional\":%.2f,\"integral\":%.2f,\"derivative\":%.2f}"),
      state.sat.fError, state.sat.fPidP, state.sat.fPidI, state.sat.fPidD);
    publishJsonAttrIfChanged(F("sat/pid_attributes"), jsonBuf, s_pid_attrs_hb, pidChanged, false);
  }

  publishIfChangedF(F("sat/raw_derivative"), state.sat.fRawDerivative, s_raw_derivative, SAT_EPS_DERIVATIVE, 4, false);

  feedWatchDog();

  // ---------------------------------------------------------------------------
  // Boiler status, cycle class + JSON, PWM duty, cycle metrics, 4h stats
  // ---------------------------------------------------------------------------
  { char bsName[20]; satGetBoilerStatusName(bsName, sizeof(bsName));
    publishIfChangedS(F("sat/boiler_status"), bsName, s_boiler_status, false); }

  {
    static const char* const ccNames[] = {
      "none", "good", "overshoot", "underheat", "short", "uncertain",
      "underheat_pwm", "insufficient"
    };
    int ccIdx = (int)satReportedLastCycleClass(state.sat, millis());
    if (ccIdx < 0 || ccIdx > 7) ccIdx = 0;
    publishIfChangedS(F("sat/cycle_class"), ccNames[ccIdx], s_cycle_class, false);
  }

  // Cycle attributes JSON — re-publish on cycle-count change (a new cycle
  // finished) or heartbeat. Source values are not all individually published,
  // so we track iCycleCount locally as the "anything new?" signal.
  {
    bool cycleAdvanced = ((uint32_t)state.sat.iCycleCount != s_last_cycle_count);
    s_last_cycle_count = (uint32_t)state.sat.iCycleCount;

    static const char* const ckNames[] = {
      "UNKNOWN", "CENTRAL_HEATING", "DOMESTIC_HOT_WATER", "MIXED"
    };
    int ckIdx = (int)state.sat.eLastCycleKind;
    if (ckIdx < 0 || ckIdx > 3) ckIdx = 0;
    char jBuf[200];
    snprintf_P(jBuf, sizeof(jBuf),
      PSTR("{\"kind\":\"%s\",\"sample_count\":%u,\"duration_seconds\":%.1f,\"max_flow_temperature\":%.1f,\"fraction_space_heating\":%.2f,\"fraction_domestic_hot_water\":%.2f}"),
      ckNames[ckIdx],
      (unsigned)state.sat.iCycleCount,
      state.sat.fLastCycleDuration,
      state.sat.fCycleMaxFlow,
      state.sat.fLastCycleFractionCH,
      state.sat.fLastCycleFractionDHW);
    publishJsonAttrIfChanged(F("sat/cycle_attributes"), jBuf, s_cycle_attrs_hb, cycleAdvanced, false);
  }

  publishIfChangedF(F("sat/pwm_duty"),           state.sat.fPwmDutyCycle,      s_pwm_duty,           SAT_EPS_FRACTION, 2, false);
  publishIfChangedF(F("sat/duty_ratio"),         state.sat.fDutyRatio,         s_duty_ratio,         SAT_EPS_FRACTION, 3, false);
  publishIfChangedF(F("sat/overshoot_fraction"), state.sat.fOvershootFraction, s_overshoot_fraction, SAT_EPS_FRACTION, 3, false);

  publishIfChangedS(F("sat/cycle_phase"),       satCycleGetPhaseName(),                            s_cycle_phase,       false);
  publishIfChangedI(F("sat/cycles_this_hour"),  (int32_t)satCycleGetCyclesThisHour(),              s_cycles_this_hour,  false);
  if (_pwmPhCount) {   // TASK-1880: the last closed PWM ON phase; ignition delay -1 = the burner never lit
    const SatPwmPhaseRec& ph = _pwmPhHist[(uint8_t)((_pwmPhHead + SAT_PWM_PHASE_HIST - 1) % SAT_PWM_PHASE_HIST)];
    publishIfChangedI(F("sat/pwm_phases_not_ignited"),    (int32_t)_pwmPhCnt.notIgnited,                 s_pwm_ph_not_ignited,    false);
    publishIfChangedI(F("sat/pwm_last_cmd_on_s"),         (int32_t)ph.cmdOnS,                            s_pwm_ph_last_cmd_on,    false);
    publishIfChangedI(F("sat/pwm_last_ignition_delay_s"), ph.ignited ? (int32_t)ph.ignitionDelayS : -1, s_pwm_ph_last_ign_delay, false);
    publishIfChangedI(F("sat/pwm_last_flame_on_s"),       (int32_t)ph.flameOnS,                          s_pwm_ph_last_flame_on,  false);
    publishIfChangedI(F("sat/pwm_last_ignited"),          (int32_t)ph.ignited,                           s_pwm_ph_last_ignited,   false);
  }

  publishIfChangedI(F("sat/4h_cycles"),               (int32_t)state.sat.i4hCycles,             s_4h_cycles,     false);
  publishIfChangedF(F("sat/4h_avg_on_sec"),           state.sat.f4hAvgOnSec,                    s_4h_avg_on,     SAT_EPS_DURATION, 1, false);
  publishIfChangedF(F("sat/4h_avg_off_sec"),          state.sat.f4hAvgOffSec,                   s_4h_avg_off,    SAT_EPS_DURATION, 1, false);
  publishIfChangedF(F("sat/4h_avg_flow_temp"),        state.sat.f4hAvgFlow,                     s_4h_avg_flow,   SAT_EPS_TEMP_COARSE, 1, false);
  publishIfChangedF(F("sat/4h_duty_ratio"),           state.sat.f4hDutyRatio,                   s_4h_duty_ratio, SAT_EPS_FRACTION, 3, false);
  publishIfChangedF(F("sat/4h_overshoot_fraction"),   state.sat.f4hOvershootFraction,           s_4h_overshoot,  SAT_EPS_FRACTION, 3, false);
  publishIfChangedF(F("sat/4h_underheat_fraction"),   state.sat.f4hUnderheatFraction,           s_4h_underheat,  SAT_EPS_FRACTION, 3, false);
  publishIfChangedF(F("sat/4h_flow_ret_delta_p50"),   state.sat.f4hFlowRetDeltaP50,             s_4h_delta_p50,  SAT_EPS_TEMP_COARSE, 1, false);
  publishIfChangedF(F("sat/4h_flow_ret_delta_p90"),   state.sat.f4hFlowRetDeltaP90,             s_4h_delta_p90,  SAT_EPS_TEMP_COARSE, 1, false);

  feedWatchDog();

  }
  // ---------------------------------------------------------------------------
  // Overshoot margin, active, temps, gains, safety, flame
  // ---------------------------------------------------------------------------
  publishIfChangedF(F("sat/pwm_switch_margin"), settings.sat.fPwmSwitchMargin, s_pwm_switch_margin, SAT_EPS_TEMP_COARSE, 1, true);   // TASK-1888

  if (rt) {   // TASK-3129 run-time topics (room, outside, gains, flame, valves, window)
  publishIfChangedF(F("sat/room_temp"),    satGetRoomTemp(),    s_room_temp,    SAT_EPS_TEMP, 1, false);
  // TASK-3015: the source of that value (ble, areas, external, thermostat, simulation, estimate, none), retained for MQTT clients.
  publishIfChangedS(F("sat/room_temp_source"), satRoomSourceName(), s_room_temp_source, true);
  publishIfChangedF(F("sat/outside_temp"), satGetOutsideTemp(), s_outside_temp, SAT_EPS_TEMP, 1, false);
  // TASK-3254: the source of that value (sensor, weather, none), retained; run-time region, so not part of the held-back echo.
  publishIfChangedS(F("sat/outside_src"), satOutsideSourceName(), s_outside_src, true);

  publishIfChangedF(F("sat/kp"), state.sat.fKp, s_kp, SAT_EPS_KP, 4, false);
  publishIfChangedF(F("sat/ki"), state.sat.fKi, s_ki, SAT_EPS_KI, 6, false);
  publishIfChangedF(F("sat/kd"), state.sat.fKd, s_kd, SAT_EPS_KD, 2, false);

  // Flame Status (Task #70)
  {
    static const char* const fsNames[] = {
      "INSUFFICIENT_DATA", "HEALTHY", "IDLE_OK", "STUCK_ON",
      "STUCK_OFF", "PWM_SHORT", "SHORT_CYCLING"
    };
    int fsIdx = (int)state.sat.eFlameStatus;
    if (fsIdx < 0 || fsIdx > 6) fsIdx = 0;
    publishIfChangedS(F("sat/flame_status"), fsNames[fsIdx], s_flame_status, false);
  }

  // Flame Health binary sensor (Task #71). Skipped entirely when status is
  // INSUFFICIENT_DATA — that intentional "no publish at all" path means HA
  // shows the sensor as unavailable rather than incorrectly healthy.
  {
    SATFlameStatus fs = state.sat.eFlameStatus;
    if (fs != SAT_FS_INSUFFICIENT_DATA) {
      bool problem = (fs == SAT_FS_STUCK_ON || fs == SAT_FS_STUCK_OFF ||
                      fs == SAT_FS_PWM_SHORT || fs == SAT_FS_SHORT_CYCLING);
      publishIfChangedBStr(F("sat/flame_health"), problem, s_flame_health, "ON", "OFF", true);
    }
  }

  publishIfChangedB(F("sat/valves_open"), state.sat.bValvesOpen, s_valves_open, false);

  // Pre-temperature tracking (Task #67) — only published when > 0.
  if (state.sat.fPreCustomTemp > 0.0f) {
    publishIfChangedF(F("sat/pre_custom_temperature"), state.sat.fPreCustomTemp, s_pre_custom_temp, SAT_EPS_TEMP, 1, false);
  }
  if (state.sat.fPreActivityTemp > 0.0f) {
    publishIfChangedF(F("sat/pre_activity_temperature"), state.sat.fPreActivityTemp, s_pre_activity_temp, SAT_EPS_TEMP, 1, false);
  }

  publishIfChangedB(F("sat/window_open"), state.sat.bWindowOpen, s_window_open, false);
  }

  // ---------------------------------------------------------------------------
  // PV-surplus boost (TASK-640). Runtime telemetry only when feature enabled.
  // ---------------------------------------------------------------------------
  if (rt && settings.sat.bPvBoostEnabled) {
    publishIfChangedF(F("sat/pv_surplus_w"),       state.sat.fExternalPvSurplusW,     s_pv_surplus_w,       SAT_EPS_PV_W, 0, true);
    publishIfChangedB(F("sat/pv_surplus_valid"),   state.sat.bExternalPvSurplusValid, s_pv_surplus_valid,   true);
    publishIfChangedB(F("sat/pv_boost_active"),    state.sat.bPvBoostActive,          s_pv_boost_active,    true);
    publishIfChangedF(F("sat/pv_boost_applied_c"), state.sat.fPvBoostAppliedC,        s_pv_boost_applied_c, SAT_EPS_TEMP, 1, true);
  }
  // PV-boost settings always published so HA discovery entities have a state topic.
  // pv_boost_enabled historically uses "1"/"0" payload (not true/false).
  publishIfChangedBStr(F("sat/pv_boost_enabled"), settings.sat.bPvBoostEnabled, s_pv_boost_enabled, "1", "0", true);
  publishIfChangedI(F("sat/pv_boost_threshold_w"),    (int32_t)settings.sat.iPvBoostThresholdW,    s_pv_boost_threshold_w,    true);
  publishIfChangedI(F("sat/pv_boost_hold_s"),         (int32_t)settings.sat.iPvBoostHoldS,         s_pv_boost_hold_s,         true);
  publishIfChangedF(F("sat/pv_boost_delta_c"),        settings.sat.fPvBoostDeltaC,                 s_pv_boost_delta_c,        SAT_EPS_TEMP, 1, true);
  publishIfChangedF(F("sat/pv_boost_max_indoor_c"),   settings.sat.fPvBoostMaxIndoorC,             s_pv_boost_max_indoor_c,   SAT_EPS_TEMP, 1, true);
  publishIfChangedI(F("sat/pv_boost_max_duration_min"), (int32_t)settings.sat.iPvBoostMaxDurationMin, s_pv_boost_max_duration_min, true);
  publishIfChangedI(F("sat/pv_surplus_max_age"),      (int32_t)settings.sat.iPvSurplusMaxAgeS,     s_pv_surplus_max_age,      true);   // TASK-3771

  if (rt) {   // TASK-3129 run-time topics (pressure, curve, self-tune, power, thermal, solar)
  // ---------------------------------------------------------------------------
  // Pressure monitoring + ch_pressure delegate
  // ---------------------------------------------------------------------------
  publishIfChangedF(F("sat/pressure"),           state.sat.fSmoothedPressure, s_pressure,           SAT_EPS_PRESSURE, 2, false);
  publishIfChangedF(F("sat/pressure_drop_rate"), state.sat.fPressureDropRate, s_pressure_drop_rate, SAT_EPS_FRACTION, 3, false);
  publishIfChangedB(F("sat/pressure_alarm"),     state.sat.bPressureAlarm,    s_pressure_alarm,     false);
  // pressure_health: ON = pressure problem, as thermo-nova binary_sensor.py:239 (PROBLEM) and :293-295 (TASK-1485).
  publishIfChangedBStr(F("sat/pressure_health"), !state.sat.bPressureHealthy, s_pressure_health, "ON", "OFF", true);
  satPressureHealthPublish();

  // ---------------------------------------------------------------------------
  // Modulation + setpoint sync
  // ---------------------------------------------------------------------------
  publishIfChangedI(F("sat/current_modulation"),  (int32_t)state.sat.iCurrentModulation,   s_current_modulation,    false);
  publishIfChangedB(F("sat/modulation_reliable"), state.sat.bModulationReliable,           s_modulation_reliable,   false);
  publishIfChangedB(F("sat/setpoint_mismatch"),   state.sat.bSetpointMismatch,             s_setpoint_mismatch,     false);

  // ---------------------------------------------------------------------------
  // Heating curve recommendation + JSON attributes
  // ---------------------------------------------------------------------------
  bool curveRecChanged = false;
  {
    static const char* const crNames[] = { "insufficient", "increase", "decrease", "hold" };
    int crIdx = (int)state.sat.eCurveRecommendation;
    if (crIdx < 0 || crIdx > 3) crIdx = 0;
    curveRecChanged = publishIfChangedS(F("sat/curve_recommendation"), crNames[crIdx], s_curve_recommendation, false);
  }
  {
    char jBuf[180];
    snprintf_P(jBuf, sizeof(jBuf),
      PSTR("{\"error_threshold\":%.2f,\"daily_mean_error\":%.2f,\"daily_sample_count\":%u,\"recent_mean_error\":%.2f}"),
      SAT_PID_DEADBAND * 2.0f,
      state.sat.fMeanError,
      (unsigned)state.sat.iErrorSampleCount,
      state.sat.fError);
    publishJsonAttrIfChanged(F("sat/curve_recommendation_attributes"), jBuf, s_curve_rec_attrs_hb, curveRecChanged, false);
  }

  publishIfChangedS(F("sat/heating_curve_recommendation"), state.sat.sHeatCurveRec, s_heating_curve_rec, true);

  // TASK-1881: heating curve self-tune progress, flat topics (ADR-101), on change + heartbeat, not retained. Only while the
  // self-tune is on; the values change once an hour at most. No discovery entity (MQTT.md, SAT diagnostics without one).
  if (settings.sat.bCurveSelfTune) {
    static SATShadowB s_ct_running;
    static SATShadowI s_ct_window_hours;
    static SATShadowS s_ct_last_decision, s_ct_last_reason;
    static SATShadowI s_ct_excl[SATT_COUNT - 1];   // TASK-3575: SATT_NONE has no topic, so no slot
    const SatTuneProgress& tp = state.sat.tuneProgress;
    publishIfChangedB(F("sat/curve_tune/running"),           tp.running,                s_ct_running,      false);
    // TASK-1889 (ADR-260): counted hours in the window; replaces sat/curve_tune/days and .../clean_hours_today
    publishIfChangedI(F("sat/curve_tune/window_hours"),      (int32_t)tp.days,          s_ct_window_hours, false);
    publishIfChangedS(F("sat/curve_tune/last_decision"),
                      !tp.haveLast ? "none" : (tp.lastDecision > 0 ? "raise" : (tp.lastDecision < 0 ? "lower" : "hold")),
                      s_ct_last_decision, false);
    publishIfChangedS(F("sat/curve_tune/last_reason"),       tp.lastReason,             s_ct_last_reason,  false);
    {   // TASK-3508: step history, diagnostics only. Flat counters on change; the history as one JSON text (same text as the file)
      static SATShadowI s_ct_steps, s_ct_run, s_ct_flips;
      static uint32_t s_ct_hist_hb = 0;
      bool histChanged = publishIfChangedI(F("sat/curve_tune/steps/count"),      (int32_t)tp.hist.steps, s_ct_steps, false);
      histChanged |= publishIfChangedI(F("sat/curve_tune/steps/run"),        (int32_t)tp.hist.run,   s_ct_run,   false);
      histChanged |= publishIfChangedI(F("sat/curve_tune/steps/sign_flips"), (int32_t)tp.hist.flips, s_ct_flips, false);
      {   // TASK-3518: confidence (diagnostics only)
        static SATShadowF s_ct_conf;
        float st = 0.0f, sb = 0.0f;
        histChanged |= publishIfChangedF(F("sat/curve_tune/steps/confidence"), satTuneConfidence(tp.hist, st, sb), s_ct_conf, 0.005f, 2, false);
      }
      SatTextBufLock lk;
      if (lk.buf) {
        satTuneHistFormat(tp.hist, lk.buf, SAT_CT_HIST_BUF);
        publishJsonAttrIfChanged(F("sat/curve_tune/steps/history"), lk.buf, s_ct_hist_hb, histChanged, false);
      }
    }
    char topic[56];
    for (uint8_t r = SATT_NONE + 1; r < SATT_COUNT; r++) {
      snprintf_P(topic, sizeof(topic), PSTR("sat/curve_tune/excluded_hours/%s"), satTuneReasonName(r));
      publishIfChangedI(topic, (int32_t)tp.exclHours[r], s_ct_excl[r - 1], false);
    }
  }

  publishIfChangedF(F("sat/error_mean"),   state.sat.fMeanError,   s_error_mean,   SAT_EPS_ERROR,    2, false);
  publishIfChangedF(F("sat/error_stddev"), state.sat.fErrorStdDev, s_error_stddev, SAT_EPS_FRACTION, 3, false);

  // ---------------------------------------------------------------------------
  // Power + energy + manufacturer + thermal model
  // ---------------------------------------------------------------------------
  publishIfChangedF(F("sat/power"),        state.sat.fCurrentPower, s_powerShadow,   SAT_EPS_POWER,  2, false);
  publishIfChangedF(F("sat/energy_total"), state.sat.fEnergyTotal,  s_energy_total, SAT_EPS_ENERGY, 3, true);

  if (settings.sat.fBoilerRatedKW > 0.0f) {
    publishIfChangedF(F("sat/energy_estimated_kwh"), state.sat.fEnergyEstimatedKWh, s_energy_estimated_kwh, SAT_EPS_ENERGY, 3, true);
  }

  { char mfrName[12]; satGetManufacturerName(mfrName, sizeof(mfrName));
    publishIfChangedS(F("sat/manufacturer"), mfrName, s_manufacturer, true); }

  publishIfChangedF(F("sat/thermal_coeff"),       settings.sat.fThermalCoeff,    s_thermal_coeff,       SAT_EPS_DERIVATIVE,  4, true);
  publishIfChangedF(F("sat/thermal_drop_rate"),   state.sat.fThermalDropRate,    s_thermal_drop_rate,   SAT_EPS_DERIVATIVE,  4, false);
  publishIfChangedB(F("sat/thermal_model_valid"), state.sat.bThermalModelValid,  s_thermal_model_valid, true);
  publishIfChangedF(F("sat/estimated_room"),      state.sat.fEstimatedRoom,      s_estimated_room,      SAT_EPS_TEMP,        1, false);

  // ---------------------------------------------------------------------------
  // Solar gain + summer
  // ---------------------------------------------------------------------------
  publishIfChangedB(F("sat/solar_gain"),      state.sat.bSolarGainActive, s_solar_gain_active, false);
  publishIfChangedF(F("sat/indoor_rise_rate"), state.sat.fIndoorRiseRate, s_indoor_rise_rate,  SAT_EPS_FRACTION, 2, false);
  if (state.sat.bSunElevationValid) {
    publishIfChangedF(F("sat/solar_gain_sun_elevation"), state.sat.fSunElevation, s_sun_elevation, SAT_EPS_TEMP_COARSE, 1, false);
  }

  publishIfChangedB(F("sat/summer_active"),       state.sat.bSummerActive,    s_summer_active,       false);
  publishIfChangedF(F("sat/summer_hours_above"),  state.sat.fSummerHoursAbove, s_summer_hours_above,  SAT_EPS_DURATION, 1, false);


  }
  // ---------------------------------------------------------------------------
  // Simulation. It uses "ON"/"OFF" payloads historically.
  // ---------------------------------------------------------------------------
  publishIfChangedBStr(F("sat/simulation"), settings.sat.bSimulation, s_simulation, "ON", "OFF", true);
  // TASK-795 §4.3: surface the last would-be (blocked) command while simulating.
  // Publish-on-change, NOT retained — its meaning is transient and ends with sim.
  if (rt && settings.sat.bSimulation) {
    publishIfChangedS(F("sat/sim/last_cmd"), state.sat.sLastBlockedCmd, s_sim_last_cmd, false);
  }

  // ---------------------------------------------------------------------------
  // SAT Python parity settings (Task #82)
  // ---------------------------------------------------------------------------
  publishIfChangedI(F("sat/sensor_max_age"),       (int32_t)settings.sat.iSensorMaxAgeS,  s_sensor_max_age,       true);
  publishIfChangedB(F("sat/error_monitoring"),     settings.sat.bErrorMonitoring,         s_error_monitoring,     true);
  publishIfChangedBStr(F("sat/heating_mode"),      settings.sat.iHeatingMode == 1, s_heating_mode, "eco", "comfort", true);
  publishIfChangedI(F("sat/cycles_per_hour"),      (int32_t)settings.sat.iCyclesPerHour,  s_cycles_per_hour,      true);
  publishIfChangedBStr(F("sat/after_stop"),        settings.sat.iAfterStop == 1, s_after_stop, "1", "0", true);   // TASK-3738: 0 = PWM, 1 = continuous
  publishIfChangedI(F("sat/zone_count"),           (int32_t)settings.sat.iZoneCount,      s_zone_count,           true);   // TASK-3102: retained state of the zone_count command
  publishIfChangedF(F("sat/valve_offset"),         settings.sat.fValveOffset,             s_valve_offset,         SAT_EPS_FRACTION, 2, true);
  publishIfChangedB(F("sat/solar_freeze_integral"), settings.sat.bSolarFreezeIntegral,    s_solar_freeze_integral, true);

  if (rt) {   // TASK-3129 run-time topics (areas, health sensors, simmer, modulation and PWM state)
  // ---------------------------------------------------------------------------
  // Multi-area (Task #25). Hard-coded fan-out for up to 4 areas (SAT_MAX_AREAS
  // is the upper bound; helpers require compile-time F() topics). Each area
  // shadow is independent, so per-area on-change + heartbeat works naturally.
  // ---------------------------------------------------------------------------
  if (settings.sat.bMultiArea && settings.sat.iMultiAreaCount > 0) {
    uint8_t cnt = settings.sat.iMultiAreaCount;
    if (cnt > SAT_MAX_AREAS) cnt = SAT_MAX_AREAS;
    if (cnt > 0) publishIfChangedF(F("sat/area/0"), state.sat.fAreaTemp[0], s_area_0, SAT_EPS_TEMP, 1, false);
    if (cnt > 1) publishIfChangedF(F("sat/area/1"), state.sat.fAreaTemp[1], s_area_1, SAT_EPS_TEMP, 1, false);
    if (cnt > 2) publishIfChangedF(F("sat/area/2"), state.sat.fAreaTemp[2], s_area_2, SAT_EPS_TEMP, 1, false);
    if (cnt > 3) publishIfChangedF(F("sat/area/3"), state.sat.fAreaTemp[3], s_area_3, SAT_EPS_TEMP, 1, false);
  }

  // ---------------------------------------------------------------------------
  // Device + Cycle health binary sensors ("ON"/"OFF" payloads, ON = problem).
  // ---------------------------------------------------------------------------
  // device_health is ON while the boiler status has not been evaluated yet, as thermo-nova
  // binary_sensor.py:404-406 (BoilerStatus.INSUFFICIENT_DATA, device/__init__.py:44-49) (TASK-1485).
  publishIfChangedBStr(F("sat/device_health"),
                       !state.sat.bBoilerStatusKnown,
                       s_device_health, "ON", "OFF", true);
  {
    const SATCycleClass lcc = satReportedLastCycleClass(state.sat, millis());
    bool cycleProb = (lcc == SAT_CYCLE_OVERSHOOT ||
                      lcc == SAT_CYCLE_UNDERHEAT ||
                      lcc == SAT_CYCLE_UNDERHEAT_PWM ||
                      lcc == SAT_CYCLE_SHORT);
    publishIfChangedBStr(F("sat/cycle_health"), cycleProb, s_cycle_health, "ON", "OFF", true);
  }

  // ---------------------------------------------------------------------------
  // Modulation state + PWM state (string enums)
  // ---------------------------------------------------------------------------
  {
    const char* modState = "OFF";
    if (state.sat.bActive) {
      if (state.sat.bDhwActive) {
        modState = "HOT_WATER";
      } else if (state.sat.eControlMode == SAT_MODE_PWM && !state.sat.bPwmFlameRequested) {
        modState = "PWM_OFF";
      } else if (satGetFlowTemp() < 22.0f) {
        modState = "COLD";
      } else {
        modState = "ACTIVE";
      }
    }
    publishIfChangedS(F("sat/modulation_state"), modState, s_modulation_state, false);
  }
  {
    const char* pwmState = "IDLE";
    if (state.sat.eControlMode == SAT_MODE_PWM) {
      pwmState = state.sat.bPwmFlameRequested ? "ON" : "OFF";
    }
    publishIfChangedS(F("sat/pwm_state"), pwmState, s_pwm_state, false);
  }

  }
  // ---------------------------------------------------------------------------
  // DHW + max setpoint + requested setpoint + (optional) gas consumption.
  // ---------------------------------------------------------------------------
  publishIfChangedF(F("sat/dhw_setpoint"), settings.sat.fDhwSetpoint, s_dhw_setpoint, SAT_EPS_TEMP, 1, true);
  if (rt) publishIfChangedF(F("sat/max_setpoint"), satGetMaxSetpoint(),       s_max_setpoint, SAT_EPS_TEMP_COARSE, 1, true);
  if (rt) {   // TASK-3129 run-time topics (requested setpoint, consumption, sync sensors)

  {
    float reqSp = _sat_requestedSetpoint;   // includes the solar offset, as thermo-nova requested_setpoint
    float sysMax = satGetMaxSetpoint();
    if (reqSp < SAT_MIN_SETPOINT) reqSp = SAT_MIN_SETPOINT;
    if (reqSp > sysMax)           reqSp = sysMax;
    publishIfChangedF(F("sat/requested_setpoint"), reqSp, s_requested_setpoint, SAT_EPS_TEMP_COARSE, 1, false);
  }

  // Gas consumption m3/h (Task #52), split in CH and DHW (TASK-1506, Sergeant D entries
  // 144/145). Both come from the satminconsumption / satmaxconsumption settings, thermo-nova
  // "Current Consumption (Device)" formula: published only when both are > 0 (sensor.py:62-66);
  // 0 while the flame is off, else min + modulation/100 * (max - min), 3 decimals
  // (sensor.py:252-259). thermo-nova has one sensor, so the split is ours:
  //   sat/consumption     flame on AND boiler CH-mode bit (status bit 1, thermo-nova's `active`,
  //                       coordinator/mqtt/opentherm.py:60-61) AND NOT the DHW-active bit (bit 2);
  //   sat/consumption_dhw flame on AND the DHW-active bit.
  // A hot-water draw therefore reads 0 on the CH topic and the full value on the DHW topic.
  // Simulation has no boiler status: its flame stands in for CH mode (as the thermo-nova
  // simulator, coordinator/simulator/__init__.py:58-63) and it has no DHW draw.
  // TASK-4074: a modulation outside 0..100 (or NaN) is unknown, seen in the field: -100, 105 and 126. The last valid one
  // stays, also one that came with the flame off, and 0 % (the minimum) as long as there was none.
  {
    const float relMod = OTcurrentSystemState.RelModLevel;
    if (relMod >= 0.0f && relMod <= 100.0f) state.sat.iLastModF88 = (uint16_t)(relMod * 256.0f + 0.5f);   // false for NaN
    float minCons = settings.sat.fMinConsumption;
    float maxCons = settings.sat.fMaxConsumption;
    if (minCons > 0 && maxCons > 0) {
      float chConsumption = 0.0f;
      float dhwConsumption = 0.0f;
      bool flame = satIsFlameOn();
      if (flame) {
        bool sim = settings.sat.bSimulation;
        bool dhwActive = !sim && isDomesticHotWaterActive();
        bool chActive = sim ? true : (isCentralHeatingActive() && !dhwActive);
        float flow = minCons + (state.sat.iLastModF88 / 25600.0f * (maxCons - minCons));
        if (dhwActive)    dhwConsumption = flow;
        else if (chActive) chConsumption = flow;
      }
      publishIfChangedF(F("sat/consumption"),     chConsumption,  s_consumption,     SAT_EPS_FRACTION, 3, false);
      publishIfChangedF(F("sat/consumption_dhw"), dhwConsumption, s_consumption_dhw, SAT_EPS_FRACTION, 3, false);
    }
  }

  // ---------------------------------------------------------------------------
  // Sync binary sensors (Tasks #56/#57/#58). The 60-second mismatch debounce
  // is unchanged — only the publish itself goes through the helper.
  // ---------------------------------------------------------------------------
  {
    {
      float satSetpoint = satAskedCS();   // what SAT sends, also while the frost guard lifts it
      float boilerSetpoint = OTcurrentSystemState.TSet;
      bool mismatch = (fabsf(satSetpoint - boilerSetpoint) > 0.5f) && state.sat.bActive;
      if (!mismatch) _sat_syncMismatchSince = 0;
      else if (_sat_syncMismatchSince == 0) _sat_syncMismatchSince = millis();
      bool problem = mismatch && _sat_syncMismatchSince > 0 &&
                     (millis() - _sat_syncMismatchSince >= 60000UL);
      publishIfChangedBStr(F("sat/setpoint_sync"), problem, s_setpoint_sync, "ON", "OFF", true);
    }

    static unsigned long syncModulationMismatchSince = 0;
    {
      int satMod = (int)settings.sat.iMaxRelModulation;
      int boilerMod = (int)OTcurrentSystemState.MaxRelModLevelSetting;
      bool mismatch = (satMod != boilerMod) && state.sat.bActive;
      if (!mismatch) syncModulationMismatchSince = 0;
      else if (syncModulationMismatchSince == 0) syncModulationMismatchSince = millis();
      bool problem = mismatch && syncModulationMismatchSince > 0 &&
                     (millis() - syncModulationMismatchSince >= 60000UL);
      publishIfChangedBStr(F("sat/modulation_sync"), problem, s_modulation_sync, "ON", "OFF", true);
    }

    static unsigned long syncCHMismatchSince = 0;
    {
      bool boilerActive = (OTcurrentSystemState.SlaveStatus & 0x02) != 0;
      bool satHeating = state.sat.bActive;
      bool mismatch = (satHeating != boilerActive);
      if (!mismatch) syncCHMismatchSince = 0;
      else if (syncCHMismatchSince == 0) syncCHMismatchSince = millis();
      bool problem = mismatch && syncCHMismatchSince > 0 &&
                     (millis() - syncCHMismatchSince >= 60000UL);
      publishIfChangedBStr(F("sat/ch_sync"), problem, s_ch_sync, "ON", "OFF", true);
    }
  }

  }
  feedWatchDog();

  // ---------------------------------------------------------------------------
  // SAT settings as individual HA-entity state topics (Task #81)
  // ---------------------------------------------------------------------------
  publishIfChangedF(F("sat/heating_curve_coeff"), settings.sat.fHeatingCurveCoeff, s_heating_curve_coeff, SAT_EPS_TEMP_COARSE, 1, true);
  publishIfChangedI(F("sat/control_interval"),    (int32_t)settings.sat.iControlInterval, s_control_interval, true);
  publishIfChangedI(F("sat/max_modulation"),      (int32_t)settings.sat.iMaxRelModulation, s_max_modulation, true);
  publishIfChangedF(F("sat/flame_off_offset"),    settings.sat.fFlameOffOffset,    s_flame_off_offset,    SAT_EPS_TEMP_COARSE, 1, true);
  publishIfChangedF(F("sat/min_start_setpoint"),  settings.sat.fMinStartSetpoint,  s_min_start_setpoint,  SAT_EPS_TEMP_COARSE, 1, true);   // TASK-3269
  publishIfChangedF(F("sat/flow_offset"),         settings.sat.fFlowOffset,        s_flow_offset,         SAT_EPS_TEMP_COARSE, 1, true);
  publishIfChangedF(F("sat/mod_sup_delay"),       settings.sat.fModSupDelay,       s_mod_sup_delay,       SAT_EPS_TEMP_COARSE, 1, true);
  publishIfChangedF(F("sat/mod_sup_offset"),      settings.sat.fModSupOffset,      s_mod_sup_offset,      SAT_EPS_TEMP_COARSE, 1, true);
  publishIfChangedF(F("sat/boiler_capacity"),     settings.sat.fBoilerCapacity,    s_boiler_capacity,     SAT_EPS_POWER,       1, true);
  publishIfChangedF(F("sat/dhw_capacity"),        settings.sat.fDhwCapacity,       s_dhw_capacity,        SAT_EPS_POWER,       1, true);
  publishIfChangedF(F("sat/boiler_min_power"),    settings.sat.fBoilerMinPower,    s_boiler_min_power,    SAT_EPS_POWER,       1, true);
  publishIfChangedF(F("sat/boiler_rated_kw"),     settings.sat.fBoilerRatedKW,     s_boiler_rated_kw,     SAT_EPS_POWER,       1, true);
  publishIfChangedF(F("sat/boiler_efficiency"),   settings.sat.fBoilerEfficiency,  s_boiler_efficiency,   SAT_EPS_FRACTION,    2, true);
  publishIfChangedF(F("sat/summer_threshold"),    settings.sat.fSummerThreshold,   s_summer_threshold,    SAT_EPS_TEMP_COARSE, 1, true);
  publishIfChangedF(F("sat/target_temp_step"),    settings.sat.fTargetTempStep,    s_target_temp_step,    SAT_EPS_TEMP_COARSE, 1, true);
  publishIfChangedF(F("sat/min_pressure"),        settings.sat.fMinPressure,       s_min_pressure,        SAT_EPS_PRESSURE,    1, true);
  publishIfChangedF(F("sat/max_pressure"),        settings.sat.fMaxPressure,       s_max_pressure,        SAT_EPS_PRESSURE,    1, true);
  publishIfChangedF(F("sat/max_pressure_drop"),   settings.sat.fMaxPressureDrop,   s_max_pressure_drop,   SAT_EPS_PRESSURE,    2, true);
  // TASK-3016: the weather location as retained state (Robert 2026-11-21). Personal data: the coordinates sit on the broker; docs/api/MQTT.md says so.
  publishIfChangedF(F("sat/weather_lat"),         settings.location.fLat,          s_weather_lat,         SAT_EPS_COORD,       4, true);
  publishIfChangedF(F("sat/weather_lon"),         settings.location.fLon,          s_weather_lon,         SAT_EPS_COORD,       4, true);
  publishIfChangedF(F("sat/preset_comfort"),      settings.sat.fPresetComfort,     s_preset_comfort,      SAT_EPS_TEMP,        1, true);
  publishIfChangedF(F("sat/preset_eco"),          settings.sat.fPresetEco,         s_preset_eco,          SAT_EPS_TEMP,        1, true);
  publishIfChangedF(F("sat/preset_away"),         settings.sat.fPresetAway,        s_preset_away,         SAT_EPS_TEMP,        1, true);
  publishIfChangedF(F("sat/preset_sleep"),        settings.sat.fPresetSleep,       s_preset_sleep,        SAT_EPS_TEMP,        1, true);
  publishIfChangedF(F("sat/preset_activity"),     settings.sat.fPresetActivity,    s_preset_activity,     SAT_EPS_TEMP,        1, true);
  publishIfChangedF(F("sat/preset_home"),         settings.sat.fPresetHome,        s_preset_home,         SAT_EPS_TEMP,        1, true);
  publishIfChangedI(F("sat/heating_system"),      (int32_t)settings.sat.iHeatingSystem,  s_heating_system,    true);
  publishIfChangedI(F("sat/manufacturer_id"),     (int32_t)settings.sat.iManufacturer,   s_manufacturer_id,   true);

  publishIfChangedB(F("sat/solar_gain_enable"),       settings.sat.bSolarGainEnable,  s_solar_gain_enable,       true);
  publishIfChangedB(F("sat/summer_simmer_enable"),    settings.sat.bSummerSimmer,     s_summer_simmer_enable,    true);
  publishIfChangedB(F("sat/multi_area_enable"),       settings.sat.bMultiArea,        s_multi_area_enable,       true);
  publishIfChangedB(F("sat/simulation_enable"),       settings.sat.bSimulation,       s_simulation_enable,       true);
  publishIfChangedB(F("sat/window_detection_enable"), settings.sat.bWindowDetection,  s_window_detection_enable, true);
  publishIfChangedB(F("sat/overshoot_protection_enable"), settings.sat.bOvershootProtection, s_overshoot_protection_enable, true);
  publishIfChangedB(F("sat/push_setpoint_enable"),    settings.sat.bPushSetpoint,     s_push_setpoint_enable,    true);
  publishIfChangedB(F("sat/follow_thermostat_enable"), settings.sat.bFollowThermostat, s_follow_thermostat_enable, true);
  publishIfChangedB(F("sat/curve_self_tune_enable"), settings.sat.bCurveSelfTune, s_curve_self_tune_enable, true);   // TASK-1525
  publishIfChangedB(F("sat/fireplace_mode"),          settings.sat.bFireplaceMode,    s_fireplace_mode,          true);   // TASK-1374
  publishIfChangedB(F("sat/preset_sync_enable"),      settings.sat.bPresetSync,       s_preset_sync_enable,      true);
  publishIfChangedB(F("sat/dhw_enabled"),             settings.sat.bDhwEnabled,       s_dhw_enabled,             true);
  publishIfChangedB(F("sat/dhw_enable"),              settings.sat.bDhwEnable,        s_dhw_enable,              true);

  if (rt) {   // TASK-3129 run-time topics (climate attributes, weather, BLE)
  // ---------------------------------------------------------------------------
  // Climate entity extra_state_attributes JSON blob (Task #72). Aggregates 13
  // fields; we don't try to track individual change — heartbeat-only suffices.
  // ---------------------------------------------------------------------------
  {   // TASK-3741: the buffer is given back right after this text
  SatTextBufLock lk;   // TASK-3741: refused = nothing sent, the topic stays due for the next pass
  if (lk.buf) {
    constexpr size_t climAttrLen = 512;   // same limit as before TASK-3741
    static_assert(climAttrLen <= SAT_TEXT_BUF, "climate attributes");
    char* const climAttrBuf = lk.buf;
    char fBuf[16];
    int pos = 0;
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR("{"));
    dtostrf(settings.sat.fHeatingCurveCoeff, 1, 2, fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR("\"optimal_coefficient\":%s"), fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"coefficient_derivative\":0.0"));
    dtostrf(SAT_MIN_SETPOINT, 1, 1, fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"minimum_setpoint\":%s"), fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"boiler_flame_timing\":%.1f"), state.sat.fLastCycleDuration);
    dtostrf(satGetFlowTemp(), 1, 1, fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"boiler_temperature_cold\":%s"), fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"boiler_temperature_tracking\":false"));
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"boiler_temperature_derivative\":0.0"));
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"error_source\":\"main\""));
    dtostrf(state.sat.fError, 1, 2, fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"error_pid\":%s"), fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"integral_enabled\":true"));
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"derivative_enabled\":true"));
    dtostrf(state.sat.fRawDerivative, 1, 4, fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"derivative_raw\":%s"), fBuf);
    dtostrf(state.sat.fKp, 1, 4, fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"current_kp\":%s"), fBuf);
    dtostrf(state.sat.fKi, 1, 6, fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"current_ki\":%s"), fBuf);
    dtostrf(state.sat.fKd, 1, 2, fBuf);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos, PSTR(",\"current_kd\":%s"), fBuf);
    bool relModEnabled = !(satGetManufacturerQuirks() & SAT_QUIRK_NO_REL_MOD);
    pos += snprintf_P(climAttrBuf + pos, climAttrLen - pos,
                      PSTR(",\"relative_modulation_enabled\":%s}"),
                      relModEnabled ? "true" : "false");
    publishJsonAttrIfChanged(F("sat/climate_attributes"), climAttrBuf, s_climate_attrs_hb, /*anyChanged=*/false, false);
  }
  }

  // Weather data (Task #50) — uses its own helpers internally.
  weatherPublishMQTT();

  // BLE sensor data (Task #20) — uses its own helpers internally.
  // TASK-742: satBLEPublishMQTT() is a no-op stub on ESP8266.
  satBLEPublishMQTT();

  }
  _sat_publishRetryPending = satPublishDeferred();   // TASK-1339: a topic of this pass was skipped
  if (_sat_publishStaticOnly) { _sat_echoRetry = _sat_publishRetryPending; _sat_publishRetryPending = false; }   // TASK-3129: the gated echo has its own retry
}

// TASK-3129: the static sat/* settings echo (sat/zone_count, sat/weather_lat, sat/weather_lon, presets, ...) lives in satPublishMQTT(), which the
// control tick calls. While a gate holds SAT back (boot silence, OpenTherm link, outside temperature: state.sat.bActive stays false) the tick never
// gets there, so the retained topics stayed absent. This step publishes that block ONCE while SAT is enabled and not active, and again only when
// a SAT setting changed (satEchoRearm()) or the broker side asked for a full republish (g_satShadowEpoch, ADR-174). It is never a periodic republish:
// the shadows inside satPublishMQTT() keep every later call quiet, and an outbox that cut the pass short is finished by this step's own 500 ms retry.
// The pass is static-only: topics whose value comes from the control loop (setpoint, PID, flame, room, cycles, ...) are skipped, they would carry
// zeros and defaults. It sends no command to the boiler and writes no SAT state, so what SAT sends is unchanged.
static volatile bool _sat_echoRearm = true;
static uint8_t _sat_echoEpoch = 0;
void satEchoRearm() { _sat_echoRearm = true; }
// TASK-3259: a broker that restarts WITHOUT persistence in 5 minutes or less (MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS) loses every retained
// topic, the echo included, and nothing told SAT: the connect path only requests the full republish after a longer outage. The connect
// path now notes each real reconnect here (loop task). The echo step answers it with satRepublishCoreState(), which zeroes the core
// shadows and bumps g_satShadowEpoch (a plain rearm would publish nothing: the shadows keep unchanged values quiet), and then runs its
// existing static-only pass, paced by the outbox and mqttPaceAllows(). At most one per SAT_RECONNECT_ECHO_MIN_MS; a reconnect inside
// that spacing is kept as pending and served when the spacing is over, never dropped (a flapping broker makes no storm, the last
// reconnect still gets its echo). Only while SAT is held back: a controlling unit publishes from its tick.
static const uint32_t SAT_RECONNECT_ECHO_MIN_MS = 60000UL;
static volatile bool _sat_reconnectPending = false;
static uint32_t _sat_reconnectLastMs = 0;
void satNoteMqttReconnect() { _sat_reconnectPending = true; }
static void satGatedEchoStep()
{
  if (state.sat.bActive || !satIsEnabled()) { _sat_echoRetry = false; _sat_reconnectPending = false; return; }   // the control tick publishes the full block from here on
  if (!settings.mqtt.bEnable || !state.mqtt.bConnected) return;   // not consumed: it goes out when the broker is there
  if (_sat_reconnectPending && (_sat_reconnectLastMs == 0 || (uint32_t)(millis() - _sat_reconnectLastMs) >= SAT_RECONNECT_ECHO_MIN_MS)) {
    _sat_reconnectPending = false;
    _sat_reconnectLastMs = millis();
    if (_sat_reconnectLastMs == 0) _sat_reconnectLastMs = 1;   // 0 means "none yet"
    satRepublishCoreState();   // epoch bump: the echo pass below runs even though no setting changed
  }
  const bool again = _sat_echoRetry && DUE(timerSATPublishRetry);
  if (!again && !_sat_echoRearm && _sat_echoEpoch == g_satShadowEpoch) return;
  _sat_echoRearm = false;
  _sat_echoEpoch = g_satShadowEpoch;
  _sat_echoRetry = false;
  _sat_publishStaticOnly = true;
  satPublishMQTT();
  _sat_publishStaticOnly = false;
}

//=====================================================================
//=== Power & Energy Tracking (Task #45) ===
//=====================================================================
// Persist the energy totals when due. Called right after satUpdatePowerEnergy(), before
// the DHW and summer-simmer early returns, so energy counted on those paths is saved too
// (TASK-1258).
static void satPersistEnergyIfDue()
{
  // Energy total: every hour (Task #196)
  if ((millis() - _energyLastSaveMs) >= SAT_ENERGY_SAVE_INTERVAL_MS) {
    satSaveEnergyState();
  }
  // Estimated gas energy: on every 0.1 kWh boundary crossed (Task #232)
  if (settings.sat.fBoilerRatedKW > 0.0f &&
      floorf(state.sat.fEnergyEstimatedKWh * 10.0f) != floorf(state.sat.fEstEnergyLastSavedKWh * 10.0f)) {
    satSaveEstimatedEnergy();
  }
}

// TASK-3736: power and energy are computed in the control tick only. When SAT does not control (switched off, tripped, handed back) the
// last value must not stay: the power is 0 and the time without a tick is not counted later. Loop task, every pass.
static void satPowerIdleStep()
{
  if (state.sat.bActive) return;
  state.sat.fCurrentPower    = 0.0f;
  state.sat.iEnergyLastMs    = 0;
  state.sat.iEstEnergyLastMs = 0;
}

static void satUpdatePowerEnergy()
{
  const bool flame = satIsFlameOn();

  if (!flame) {
    state.sat.fCurrentPower = 0.0f;
  } else if (settings.sat.bSimulation) {
    // The simulated modulation is a percentage of the maximum (satUpdateSimulation()), not a position between minimum and maximum
    state.sat.fCurrentPower = (state.sat.iSimModulation / 100.0f) * settings.sat.fBoilerCapacity;
  } else {
    // The same burner heats the hot water: the same minimum in kW, its own maximum when that is set (fDhwCapacity, 0 = the boiler maximum)
    const SatPowerRange r = satBoilerPowerRange();
    const float maxKw = (state.sat.bDhwActive && settings.sat.fDhwCapacity > 0.0f) ? settings.sat.fDhwCapacity : r.maxKw;
    const float minKw = (r.minKw < maxKw) ? r.minKw : maxKw;
    // 0 % is the lowest burning, not off. A boiler that never reports MsgID 17 reads 0 % too and counts its minimum.
    float rel = OTcurrentSystemState.RelModLevel;
    if (!(rel > 0.0f)) rel = 0.0f;
    if (rel > 100.0f)  rel = 100.0f;
    state.sat.fCurrentPower = minKw + (rel / 100.0f) * (maxKw - minKw);
  }

  // Simulated heat is shown, never counted: the counters are saved and published retained as real energy. A stamp of 0
  // makes the first real tick start fresh, so the simulated time is not added afterwards.
  if (settings.sat.bSimulation) {
    state.sat.iEnergyLastMs    = 0;
    state.sat.iEstEnergyLastMs = 0;
    return;
  }

  // Integrate energy (kWh = kW * hours)
  uint32_t now = millis();
  if (state.sat.iEnergyLastMs > 0) {
    float dtHours = (float)(now - state.sat.iEnergyLastMs) / 3600000.0f;
    if (dtHours > 0.0f && dtHours < 1.0f) { // Sanity: max 1 hour gap
      state.sat.fEnergyTotal += state.sat.fCurrentPower * dtHours;
    }
  }
  state.sat.iEnergyLastMs = now;

  // --- Gas consumption estimation (Task #232, TASK-1258) ---
  // Gas input = heat output / efficiency. fBoilerRatedKW > 0 switches the estimate
  // on and is the upper limit of the gas input; it is not the multiplier.
  if (settings.sat.fBoilerRatedKW > 0.0f && flame && settings.sat.fBoilerEfficiency > 0.0f) {
    float estPowerKW = state.sat.fCurrentPower / settings.sat.fBoilerEfficiency;

    // The gas input never exceeds the rated input.
    if (estPowerKW < 0.0f)  estPowerKW = 0.0f;
    if (estPowerKW > settings.sat.fBoilerRatedKW) estPowerKW = settings.sat.fBoilerRatedKW;

    if (state.sat.iEstEnergyLastMs > 0) {
      float dtHours = (float)(now - state.sat.iEstEnergyLastMs) / 3600000.0f;
      if (dtHours > 0.0f && dtHours < 1.0f) {
        state.sat.fEnergyEstimatedKWh += estPowerKW * dtHours;
      }
    }
  }
  state.sat.iEstEnergyLastMs = now;
}

//=====================================================================
//=== Pressure Monitoring (Task #10, enhanced Task #39, Task #59) ===
//=====================================================================

// --- Pressure sample FIFO for the least-squares drop rate (TASK-1480) ---
// thermo-nova keeps every sample for max(pressure_max_value_age, 3600 s) (binary_sensor.py:357-365);
// the firmware has no max-age setting, so the window is 3600 s. One sample per >= 30 s gives at most
// 3600 / 30 + 1 = 121 samples inside the window, so the FIFO never overwrites a sample that is still
// in the window (8 bytes per slot, ~1 KB static RAM).
static const uint32_t PRESS_WINDOW_MS     = 3600000UL;
static const uint32_t PRESS_SAMPLE_MS     = 30000UL;
static const uint32_t PRESS_SETTLE_MS     = 600000UL;   // binary_sensor.py:25 SETTLE
static const uint32_t PRESS_MIN_SPAN_MS   = 300000UL;   // binary_sensor.py:28 MIN_WINDOW
static const uint8_t  PRESS_RING_SIZE     = (uint8_t)(PRESS_WINDOW_MS / PRESS_SAMPLE_MS + 1);
struct PressSample { uint32_t ms; float val; };
static PressSample _press_ring[PRESS_RING_SIZE];
static uint8_t  _press_ringCount = 0;
static uint8_t  _press_ringTail  = 0;                // oldest sample; slot i is (tail + i) % size
static uint32_t _press_lastSampleMs = 0;

// --- CH active tracking for the 600 s suspension (thermo-nova binary_sensor.py:335-345) ---
// coordinator.active = master CH enable for the OTGW serial coordinator
// (coordinator/serial/__init__.py:53-55): Statusflags bit 8, as in SATcycles.ino (TASK-1387).
static bool     _press_lastActive     = false;
static bool     _press_lastActiveInit = false;
static bool     _press_suspended      = false;
static uint32_t _press_suspendStartMs = 0;            // elapsed-time test, safe across the millis() wrap
static bool     _press_postSettle     = false;        // set at a CH-mode change, cleared once the fresh samples span PRESS_SETTLE_MS

static void satUpdatePressure()
{
  float raw = OTcurrentSystemState.CHPressure;
  uint32_t now = millis();

  // --- Track CH active transitions: suspend the drop rate 600 s and clear the samples ---
  // "CH active" is the boiler's CH-mode bit (MsgID 0 slave bit 1, pump incl. overrun), as thermo-nova's MQTT
  // coordinator maps coordinator.active (coordinator/mqtt/opentherm.py:60-61); Robert, entry 201. The master CH
  // enable (0x0100) is cleared by SAT in every PWM OFF phase and would reset the pressure window each time.
  bool active = (OTcurrentSystemState.Statusflags & 0x0002) != 0;
  if (!_press_lastActiveInit) {
    _press_lastActive = active;
    _press_lastActiveInit = true;
  } else if (_press_lastActive != active) {
    _press_suspended      = true;
    _press_suspendStartMs = now;
    _press_postSettle     = true;
    _press_ringCount = 0;
    _press_ringTail  = 0;
    _press_lastSampleMs = 0;
  }
  _press_lastActive = active;

  // No pressure reading available
  if (raw < 0.01f) return;

  state.sat.iLastSeenPressureMs = now;

  // --- EMA smoothing (alpha=0.05) ---
  if (state.sat.fSmoothedPressure < 0.01f) {
    state.sat.fSmoothedPressure = raw;  // Initialize
  } else {
    state.sat.fSmoothedPressure = 0.05f * raw + 0.95f * state.sat.fSmoothedPressure;
  }
  float smoothed = state.sat.fSmoothedPressure;

  // TASK-1867 / entry 362: samples taken while the drop rate is suspended (600 s after a CH-mode change) are thrown
  // away. The pump-stop pressure step falls inside that settle window; recorded, it would sit in the fresh ring when
  // the suspension ends and the fit would read it as a fast drop (false alarm). The ring refills from the end of the
  // suspension; the >= 3 samples rule below then applies, with the span rule of choice A.
  bool dropRateSuspended = (_press_suspended && (now - _press_suspendStartMs) < PRESS_SETTLE_MS);

  // --- Record a raw pressure sample at most every 30 s, keep the last 3600 s ---
  if (!dropRateSuspended && (_press_lastSampleMs == 0 || (now - _press_lastSampleMs) >= PRESS_SAMPLE_MS)) {
    _press_lastSampleMs = now;
    if (_press_ringCount == PRESS_RING_SIZE) {               // cannot happen at >= 30 s spacing
      _press_ringTail = (_press_ringTail + 1) % PRESS_RING_SIZE;
      _press_ringCount--;
    }
    uint8_t w = (_press_ringTail + _press_ringCount) % PRESS_RING_SIZE;
    _press_ring[w].ms  = now;
    _press_ring[w].val = raw;
    _press_ringCount++;

    // Evict samples older than the window (binary_sensor.py:364-365, strict >)
    while (_press_ringCount > 0 && (now - _press_ring[_press_ringTail].ms) > PRESS_WINDOW_MS) {
      _press_ringTail = (_press_ringTail + 1) % PRESS_RING_SIZE;
      _press_ringCount--;
    }
  }

  // --- Least-squares drop rate: >= 3 samples spanning >= 300 s (binary_sensor.py:367-388) ---
  float dropRate = -1.0f;  // sentinel: not calculated

  if (!dropRateSuspended && _press_ringCount >= 3) {
    uint8_t oldestIdx = _press_ringTail;
    uint8_t newestIdx = (_press_ringTail + _press_ringCount - 1) % PRESS_RING_SIZE;
    uint32_t elapsed = _press_ring[newestIdx].ms - _press_ring[oldestIdx].ms;

    // TASK-1867 / entry 362, choice A (coordinator 2026-11-15): thermo-nova keeps recording during its settle, so its
    // first fit after the settle spans ~600 s. Ours starts with an empty ring (readings in the settle are dropped), so
    // after a CH-mode change the fit waits for fresh samples spanning PRESS_SETTLE_MS; one 0.027 bar step in a 300 s
    // window would read as 0.32-0.38 bar/h. Without a CH-mode change the minimum stays 300 s.
    if (_press_postSettle && elapsed >= PRESS_SETTLE_MS) _press_postSettle = false;
    if (elapsed >= (_press_postSettle ? PRESS_SETTLE_MS : PRESS_MIN_SPAN_MS)) {
      // Time from the oldest sample and pressure from the oldest value: the slope is the same as
      // thermo-nova's absolute-time sums, and float32 keeps its precision over 121 samples.
      float sum_t = 0.0f, sum_p = 0.0f, sum_tp = 0.0f, sum_t2 = 0.0f;
      uint8_t n = _press_ringCount;
      uint32_t t0 = _press_ring[oldestIdx].ms;
      float    p0 = _press_ring[oldestIdx].val;

      for (uint8_t i = 0; i < n; i++) {
        uint8_t idx = (oldestIdx + i) % PRESS_RING_SIZE;
        float t = (float)(_press_ring[idx].ms - t0) / 1000.0f;
        float p = _press_ring[idx].val - p0;
        sum_t  += t;
        sum_p  += p;
        sum_tp += t * p;
        sum_t2 += t * t;
      }

      float denom = (float)n * sum_t2 - sum_t * sum_t;
      if (denom > 0.001f || denom < -0.001f) {
        float slope = ((float)n * sum_tp - sum_t * sum_p) / denom;
        dropRate = -slope * 3600.0f;  // bar/hour, positive = dropping
      }
    }
  }

  // Update state drop rate
  if (dropRateSuspended) {
    state.sat.fPressureDropRate = 0.0f;
  } else if (dropRate >= 0.0f) {
    state.sat.fPressureDropRate = dropRate;
  }

  // Clear suspension once expired
  if (_press_suspended && !dropRateSuspended) {
    _press_suspended = false;
  }

  // --- Update last pressure tracking ---
  state.sat.fLastPressure    = raw;
  state.sat.iLastPressureMs  = now;

  // --- Alarm conditions with 120s confirmation ---
  bool dropRateHigh = (!dropRateSuspended && dropRate >= 0.0f &&
                       dropRate > settings.sat.fMaxPressureDrop);
  bool alarmCond = (smoothed < settings.sat.fMinPressure ||
                    smoothed > settings.sat.fMaxPressure ||
                    dropRateHigh);

  if (alarmCond) {
    if (state.sat.iPressureAlarmSinceMs == 0) {
      state.sat.iPressureAlarmSinceMs = now;
    }
    // 120s confirmation window before declaring problem
    if ((now - state.sat.iPressureAlarmSinceMs) >= 120000UL) {
      if (!state.sat.bPressureAlarm) {
        state.sat.bPressureAlarm = true;
        state.sat.bPressureHealthy = false;
        SATDebugTf(PSTR("SAT: PRESSURE ALARM (smoothed=%.2f drop=%.3f bar/hr)\r\n"),
                smoothed, state.sat.fPressureDropRate);
      }
    }
  } else {
    state.sat.iPressureAlarmSinceMs = 0;
    if (state.sat.bPressureAlarm) {
      state.sat.bPressureAlarm = false;
      state.sat.bPressureHealthy = true;
      SATDebugTln(F("SAT: Pressure alarm cleared"));
    }
  }
}

//=====================================================================
//=== Heating Curve Recommendation (Task #11) ===
//=====================================================================
static const uint8_t  CR_BUFFER_SIZE = 24;
static float    _cr_errorBuffer[CR_BUFFER_SIZE];
static uint8_t  _cr_bufferCount  = 0;
static uint8_t  _cr_bufferIdx    = 0;
static uint32_t _cr_lastSampleMs = 0;
static const uint32_t CR_SAMPLE_INTERVAL_MS = 3600000UL;  // 1 sample per hour

static void satUpdateCurveRecommendation()
{
  uint32_t now = millis();

  // Sample every hour
  if (_cr_lastSampleMs != 0 && (now - _cr_lastSampleMs) < CR_SAMPLE_INTERVAL_MS) return;
  _cr_lastSampleMs = now;

  // Only sample when actively controlling
  if (!state.sat.bActive) return;

  // Store error sample in ring buffer
  _cr_errorBuffer[_cr_bufferIdx] = state.sat.fError;
  _cr_bufferIdx = (_cr_bufferIdx + 1) % CR_BUFFER_SIZE;
  if (_cr_bufferCount < CR_BUFFER_SIZE) _cr_bufferCount++;

  state.sat.iErrorSampleCount = _cr_bufferCount;

  // Need at least 6 samples
  if (_cr_bufferCount < 6) {
    state.sat.eCurveRecommendation = SAT_CR_INSUFFICIENT;
    state.sat.fMeanError = 0.0f;
    return;
  }

  // Calculate mean error
  float sum = 0.0f;
  for (uint8_t i = 0; i < _cr_bufferCount; i++) {
    sum += _cr_errorBuffer[i];
  }
  float mean = sum / (float)_cr_bufferCount;
  state.sat.fMeanError = mean;

  // Standard deviation
  float sumSq = 0.0f;
  for (uint8_t i = 0; i < _cr_bufferCount; i++) {
    float d = _cr_errorBuffer[i] - mean;
    sumSq += d * d;
  }
  state.sat.fErrorStdDev = sqrtf(sumSq / (float)_cr_bufferCount);

  // Compare with 2*deadband threshold
  float threshold = SAT_PID_DEADBAND * 2.0f;   // thermo-nova _ERROR_THRESHOLD = DEADBAND * 2 (sensor.py:301)
  if (mean > threshold) {
    state.sat.eCurveRecommendation = SAT_CR_INCREASE;  // Room too cold
  } else if (mean < -threshold) {
    state.sat.eCurveRecommendation = SAT_CR_DECREASE;  // Room too warm
  } else {
    state.sat.eCurveRecommendation = SAT_CR_HOLD;
  }
}

//=====================================================================
//=== Modulation Reliability Tracker (Task #33) ===
//=====================================================================
// Python device/modulation.py parity: collect relative-modulation samples while the flame is
// on, and mark modulation reliable only when at least MOD_REL_MIN_SAMPLES (8) samples have
// accumulated AND >= max(2, 40% of the window) of the last 8 are >= the delta threshold (3%).
// This separates boilers that report real, meaningful modulation from those stuck at a fixed
// value (always 0/100). When unreliable, the device-status machine falls back to the flow
// gradient for MODULATING_UP/DOWN (see satUpdateBoilerStatus).
static const uint8_t MOD_REL_MIN_SAMPLES   = 8;      // Python BOILER_MODULATION_RELIABILITY_MIN_SAMPLES
static const float   MOD_REL_DELTA_THRESH  = 3.0f;   // Python BOILER_MODULATION_DELTA_THRESHOLD
static float   _mod_window[MOD_REL_MIN_SAMPLES] = {0};  // ring of the last 8 flame-on modulation values
static uint8_t _mod_windowHead  = 0;
static uint8_t _mod_windowCount = 0;

static void satUpdateModulationReliability()
{
  // Only sample while the flame is on (Python gates on flame_active).
  if (!satIsFlameOn()) return;
  float mod = OTcurrentSystemState.RelModLevel;
  if (isnan(mod) || mod < 0.0f) return;

  _mod_window[_mod_windowHead] = mod;
  _mod_windowHead = (uint8_t)((_mod_windowHead + 1) % MOD_REL_MIN_SAMPLES);
  if (_mod_windowCount < MOD_REL_MIN_SAMPLES) {
    _mod_windowCount++;
    return;  // need a full window of 8 before judging (Python: < MIN_SAMPLES -> not reliable yet)
  }

  // Reliable when >= max(2, int(8*0.4)=3) of the last 8 are at/above the delta threshold.
  uint8_t aboveThresh = 0;
  for (uint8_t i = 0; i < MOD_REL_MIN_SAMPLES; i++) {
    if (_mod_window[i] >= MOD_REL_DELTA_THRESH) aboveThresh++;
  }
  uint8_t required = (uint8_t)(MOD_REL_MIN_SAMPLES * 0.4f);  // int(8*0.4) = 3
  if (required < 2) required = 2;                            // max(2, ...)
  state.sat.bModulationReliable = (aboveThresh >= required);
  state.sat.iModChangeCount = aboveThresh;  // diagnostic: samples (of last 8) above the threshold
}

//=====================================================================
//=== OT Setpoint Sync Sensor (Task #40) ===
//=====================================================================
static void satCheckSetpointSync()
{
  // Compare what we sent (fFinalSetpoint, the CS of the frost guard or that of an option A pause) vs what boiler reports (Tset)
  float sent = satAskedCS();
  float reported = OTcurrentSystemState.TSet;
  uint32_t now = millis();

  if (sent < 1.0f) { satClearSetpointMismatch(); return; }  // not controlling: a period from before a pause must not count on

  // Mismatch if difference > 1.0C (allow rounding)
  bool mismatch = (fabsf(sent - reported) > 1.0f);

  if (mismatch) {
    if (state.sat.iMismatchSinceMs == 0) {
      state.sat.iMismatchSinceMs = now;
    }
    // Confirm after 60s delay
    if ((now - state.sat.iMismatchSinceMs) >= 60000UL) {
      state.sat.bSetpointMismatch = true;
    }
  } else {
    state.sat.iMismatchSinceMs = 0;   // not satClearSetpointMismatch(): sat/setpoint_sync has a smaller limit and its own period
    state.sat.bSetpointMismatch = false;
  }
}

//=====================================================================
//=== Flame Status Tracker (Task #70) ===
//=====================================================================
static uint32_t _flame_lastUpdateMs  = 0;
static uint16_t _flame_sampleCount   = 0;
// TASK-3440: the current heat request. It starts once SAT has commanded a CS above the cold cutoff with CH=1 (the
// last-sent cache, so this is the command on the bus) and ends with any other command, a hot-water draw (no tick,
// no command) or a reset. The 5 min no-flame test counts inside the request, never through a PWM OFF phase.
static uint32_t _flame_heatRequestStartMs = 0;
static bool     _flame_heatRequestActive  = false;

static void satFlameRequestBreak()
{
  _flame_heatRequestActive  = false;
  _flame_heatRequestStartMs = 0;
}

// True while the last command SAT put on the bus asks the boiler for CH heat. The band pause and every
// heater-off path send CH=0 or CS=10, so they end the request; hot water ends it through satFlameRequestBreak().
// _sat_chSentValid is the CH= this command cache owns: satResetCmdCache() clears it, while an MM= (or any other
// command) may set the shared bLastSentValid again, so a stale CH=1 from before a reset never counts as a request.
static bool satFlameHeatRequested()
{
  return state.sat.bLastSentValid && _sat_chSentValid && satOwnChOn() &&   // not the frost guard's heat (ADR-381 point 7)
         state.sat.fLastSentCS > satColdThreshold();
}

static void satUpdateFlameStatus()
{
  uint32_t now = millis();
  // Update every 10 seconds
  if (_flame_lastUpdateMs != 0 && (now - _flame_lastUpdateMs) < 10000UL) return;
  _flame_lastUpdateMs = now;

  // TASK-3440: start the request clock on the first sample of a heat request, drop it on the first sample without
  // one. It runs during the warm-up too, so a request present at boot is timed from its first sample.
  if (!state.sat.bActive || !satFlameHeatRequested()) {
    satFlameRequestBreak();
  } else if (!_flame_heatRequestActive) {
    _flame_heatRequestActive  = true;
    _flame_heatRequestStartMs = now;
  }

  if (_flame_sampleCount < 6) {
    _flame_sampleCount++;
    state.sat.eFlameStatus = SAT_FS_INSUFFICIENT_DATA;
    return;
  }

  bool flame = satIsFlameOn();  // Bit 3 = flame

  if (!state.sat.bActive) {
    state.sat.eFlameStatus = SAT_FS_IDLE_OK;
    return;
  }

  // Safety tripped = flame not responding to commands
  if (state.sat.bSafetyTripped) {
    state.sat.eFlameStatus = SAT_FS_STUCK_OFF;
    return;
  }

  // Short cycling detection from last completed cycle
  if (satReportedLastCycleClass(state.sat, millis()) == SAT_CYCLE_SHORT) {
    state.sat.eFlameStatus = SAT_FS_SHORT_CYCLING;
    return;
  }

  // Stuck ON: flame on when setpoint is very low (below 5C means we want off)
  if (flame && state.sat.fFinalSetpoint < 5.0f) {
    state.sat.eFlameStatus = SAT_FS_STUCK_ON;
    return;
  }

  // Stuck OFF: the current heat request has had no flame for 5 min. TASK-3440: count from the later of the request
  // start and the last flame-off edge (wrap-safe ages), so an ON phase that follows a long OFF phase starts a fresh
  // 5 min instead of inheriting the OFF phase's time; a flame-out inside the request still counts from that edge.
  if (!flame && _flame_heatRequestActive) {
    const uint32_t requestAge  = now - _flame_heatRequestStartMs;
    const uint32_t flameOffAge = now - satCycleGetFlameOffStartMs();
    const uint32_t noFlameAge  = (requestAge < flameOffAge) ? requestAge : flameOffAge;  // the later of the two stamps
    if (noFlameAge > 300000UL) {
      state.sat.eFlameStatus = SAT_FS_STUCK_OFF;
      return;
    }
  }

  // PWM short: in PWM mode with very short flame-on bursts
  if (state.sat.eControlMode == SAT_MODE_PWM && state.sat.fPwmDutyCycle < 0.05f && flame) {
    state.sat.eFlameStatus = SAT_FS_PWM_SHORT;
    return;
  }

  state.sat.eFlameStatus = SAT_FS_HEALTHY;
}

//=====================================================================
//=== Initialize SAT ===
//=====================================================================
// TASK-1384 (entry 261): whether initSAT() starts the boot PM chain. A PIC board always; an OT-Direct board only with SAT enabled
// (nothing else on OT-Direct needs the chain, and the SAT-off boot stays as it was).
static bool satBootPmChainWanted()
{
  return hasOTCommandInterface() && (isPICEnabled() || settings.sat.bEnabled);
}

void initSAT()
{
  satPidReset();
  satPreSatLoad();          // TASK-1541: a restore still pending from before the reboot (settings are read before initSAT())
  satRestartNotePidLoad(satLoadPidState());   // Restore PID state (and the outside temperature, entry 126) after reset (Task #222)
  satLoadEnergyState();     // Restore energy total from LittleFS after reset (Task #196)
  satLoadEstimatedEnergy();  // Restore estimated gas energy from LittleFS (Task #232)
  satLoadPresetState();      // Restore preset + window target after readSettings() (TASK-1487)
  satHCRLoadState();         // Restore daily-median recommendation ring from LittleFS (Task #228)
  // TASK-1771: from here satPersistAllToFs() writes RAM, which now holds the files. TASK-3872: not when a filesystem image is being
  // written: the files could not be read, and a save at the restart would put the defaults over the files the update puts back.
  if (!::state.flash.bFsImageWriting) _sat_stateLoaded = true;
  satCycleInit();
  satPwmReset();
  state.sat.bActive = false;
  state.sat.eControlMode = SAT_MODE_OFF;
  state.sat.bSafetyTripped = false;
  satFlameRequestBreak();   // TASK-3440: no heat request survives a reset; the first tick after enable starts one
  _sat_roomLostActive = false;
  _sat_fireplaceActive = false;
  _sat_picFailCount = 0;
  _sat_prevOTOnline = false;
  // TASK-565: cache starts invalid; first send
  // will always emit. Defensive reset in case the struct's default
  // initialiser is bypassed by a non-zero state.sat memcpy somewhere.
  satResetCmdCache();

  // Entries 121, 126, 129 (TASK-1482): no SAT command at boot. satRestartStep() decides on the control loop
  // whether the restored state is valid (takeover on the first tick) or SAT hands back and stays quiet.
  _sat_bootStartMs = millis();
  state.sat.bConfirmWait = settings.sat.bEnabled && settings.sat.iConfirmTimeoutMin != 0;   // ADR-439: only a start with SAT on
  _sat_confirmBooted = true;   // TASK-4052: from here the wait comes from the settings; before it satConfirmView() counts the start as a wait

  // Initialize BLE sensor scanning (Task #20).
  // TASK-742: satBLEInit() is a no-op stub on ESP8266 (no BLE radio).
  satBLEInit();

  // Sync timer to configured interval
  CHANGE_INTERVAL_SEC(timerSATControl, settings.sat.iControlInterval);

  if (settings.sat.bEnabled) {
    // Entry 121: PWM enabled before the restart comes back as PWM, from a fresh phase (pwm.py:111-114).
    satRestoreControlMode();
    DebugTf(PSTR("SAT: initialized and enabled (%s mode)\r\n"),
            state.sat.eControlMode == SAT_MODE_PWM ? "PWM" : "continuous");
  } else {
    DebugTln(F("SAT: initialized but disabled"));
  }
  // Boot sequence: priority messages PM=3,15,48 (thermo-nova coordinator boot(), opentherm.py:166-172). On a PIC board at every
  // boot, SAT enabled or not (TASK-1384, entry 261), so MsgID 3 (shown in the status; no PWM permission since entry 393) is known before a later runtime
  // SAT enable or MQTT takeover. PIC: PM=3, then 15 and 48 as the boiler answers; OT-Direct (SAT enabled only; it polls these
  // IDs itself): all three directly (TASK-1315). MI=500 is sent by satMiStep() once the manufacturer or the missing return
  // temperature is known (TASK-1371, entry 141).
  if (satBootPmChainWanted()) pmChainStart();
}

//=====================================================================
//=== Simulation Mode (Task #37) ===
//=====================================================================
// Synthetic minimum modulation floor (TASK-1535): a normal 24 kW combi does not modulate below
// about 20 % (4.8 kW; an estimate for a typical boiler, not a per-brand value), so the simulated
// boiler meets low load the way real ones do. The Geminox floor of 10 % lies below it.
static uint8_t satSimMinMod()
{
  return SAT_SIM_MIN_MOD_PCT;
}

// Synthetic boiler model (TASK-795, plan §5.2-§5.6). Drives the boiler-side
// state that the satGetFlowTemp/satGetReturnTemp/satIsFlameOn/
// satGetActualModulation wrappers expose, so the cycle classifier, flame
// health, 4h stats, heating-curve recommendation and OPV calibration run under
// simulation. No bus traffic and no availability gate here — those land in
// commit 3 (plan §4).
// TASK-3694: hour and minute of a Unix time in the time zone of the settings. localtime_r() knows no time zone on this firmware and gives UTC.
// Loop task only: AceTime (timezoneManager) is not thread safe. An unknown zone name gives UTC, as the date marker of the remote telemetry does.
static void satLocalClock(int64_t unixS, uint8_t& hour, uint8_t& minute)
{
  TimeZone tz = timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
  if (tz.isError()) tz = TimeZone();   // UTC
  const ZonedDateTime lt = ZonedDateTime::forUnixSeconds64(unixS, tz);
  hour   = lt.hour();
  minute = lt.minute();
}

// Synthetic outdoor temperature (TASK-796 / plan §12 F1). Returns the weather
// feed when valid, otherwise a triangle-wave diurnal curve. Fractional
// hour-of-day comes from wall-clock when NTP is set; otherwise a free-running
// 24 h phase off millis() so a bench rig with no NTP still oscillates.
static float satSimOutdoorTemp()
{
  if (state.sat.weather.bValid) return state.sat.weather.fTemperature;

  float hod;  // hour-of-day in [0,24)
  if (isNTPtimeSet()) {
    uint8_t h = 0, m = 0;
    satLocalClock((int64_t)time(nullptr), h, m);   // TASK-3694
    hod = h + m / 60.0f;
  } else {
    // Free-running: map a 24 h period onto millis() so the curve still moves.
    hod = (float)((millis() / 1000UL) % 86400UL) / 3600.0f;
  }

  // Triangle wave: 0 at the coldest hour, peak 1 twelve hours later, back to 0.
  float ph = hod - (float)SAT_SIM_OUTDOOR_MIN_HOUR;   // hours past the coldest point
  while (ph < 0.0f)   ph += 24.0f;
  while (ph >= 24.0f) ph -= 24.0f;
  // tri in [-1, +1]: -1 at ph=0 (coldest), +1 at ph=12 (warmest), linear between
  float tri = (ph <= 12.0f) ? (-1.0f + ph / 6.0f) : (3.0f - ph / 6.0f);
  return SAT_SIM_OUTDOOR_MEAN + SAT_SIM_OUTDOOR_AMPLITUDE * tri;
}

static void satUpdateSimulation()
{
  if (!settings.sat.bSimulation) return;

  uint32_t now = millis();
  if (state.sat.iSimLastUpdateMs == 0) {
    // First call — initialize timestamp, skip delta calculation
    state.sat.iSimLastUpdateMs = now;
    state.sat.bSimWarmupDone = false;
    SATDebugTln(F("SAT SIM: simulation started"));
    satNarrate_P(PSTR("Simulation started: synthetic boiler, no bus traffic"));
    return;
  }

  float dtSec = (float)(now - state.sat.iSimLastUpdateMs) / 1000.0f;
  if (dtSec <= 0.0f || dtSec > 60.0f) dtSec = 1.0f; // clamp sanity
  state.sat.iSimLastUpdateMs = now;

  // TASK-796: drive the synthetic outdoor temperature (diurnal or weather feed)
  // before the room model consumes it below.
  state.sat.fSimOutdoorTemp = satSimOutdoorTemp();

  // TASK-800 F5: during a DHW draw the boiler targets the DHW setpoint, not the
  // CH setpoint — so synthetic flow climbs toward hot-water temp (AC#2). Use the
  // configured fDhwSetpoint when valid, else a sane 55 °C default. This effective
  // sp feeds the flame SM + modulation below, so the whole flow model follows it.
  const bool dhwDraw = (state.sat.iSimDhwExpiryMs != 0);
  float sp = satFrostLiftCS(state.sat.fFinalSetpoint);
  if (dhwDraw) {
    sp = (settings.sat.fDhwSetpoint >= (float)SAT_DHW_SETPOINT_MIN && settings.sat.fDhwSetpoint <= (float)SAT_DHW_SETPOINT_MAX)
           ? settings.sat.fDhwSetpoint : 55.0f;
  }

  // --- Flame state machine (plan §5.2) ---
  // An active DHW draw demands the flame regardless of CH demand (the boiler
  // fires for hot water), so cycles run even with no heat call.
  const bool heatRequested = dhwDraw ||
                             (state.sat.bActive && sp > (SAT_MIN_SETPOINT + 1.0f));
  const bool flowBelowSP   = state.sat.fSimFlowTemp <  (sp - SAT_SIM_FLAME_HYST_LO);
  const bool flowAboveSP   = state.sat.fSimFlowTemp >= (sp + SAT_SIM_BOILER_HYST_K);   // TASK-1535: the boiler's own hysteresis
  const bool offLongEnough = (now - state.sat.iSimFlameOffSinceMs) >= SAT_SIM_MIN_OFF_MS;
  if (!state.sat.bSimFlameOn) {
    if (heatRequested && flowBelowSP && offLongEnough) {
      state.sat.bSimFlameOn        = true;
      state.sat.iSimFlameOnSinceMs = now;
      satCycleOnFlameChange(true);
      SATTraceTln(F("SAT SIM: flame ON"));
    }
  } else {
    if (!heatRequested || flowAboveSP) {
      state.sat.bSimFlameOn         = false;
      state.sat.iSimFlameOffSinceMs = now;
      satCycleOnFlameChange(false);
      SATTraceTln(F("SAT SIM: flame OFF"));
    }
  }

  // --- Modulation (plan §5.3) ---
  if (state.sat.bSimFlameOn) {
    float mod = SAT_SIM_MOD_KP * (sp - state.sat.fSimFlowTemp);
    if (mod < satSimMinMod())                      mod = satSimMinMod();
    if (mod > settings.sat.iMaxRelModulation)      mod = settings.sat.iMaxRelModulation;
    state.sat.iSimModulation = (uint8_t)mod;
  } else {
    state.sat.iSimModulation = 0;
  }

  // --- Flow temperature (plan §5.4; TASK-1532: water mass and emitter output) ---
  // During a hot-water draw the diverter valve sends the water to the DHW coil instead of the emitters.
  const float power_in = ((float)state.sat.iSimModulation / 100.0f) * settings.sat.fBoilerCapacity;
  const float emitKwK  = (satGetEffectiveHeatingSystem() == SAT_HSYS_UNDERFLOOR) ? SAT_SIM_EMITTER_UFH_KW_K
                                                                                 : SAT_SIM_EMITTER_RAD_KW_K;
  float emitKw = emitKwK * (state.sat.fSimFlowTemp - state.sat.fSimRoomTemp);
  if (emitKw < 0.0f || dhwDraw) emitKw = 0.0f;
  const float heat_out = dhwDraw ? SAT_SIM_DHW_LOAD_KW : emitKw;
  state.sat.fSimFlowTemp += (power_in - heat_out) / SAT_SIM_WATER_KJ_PER_K * dtSec;
  if (state.sat.fSimFlowTemp < state.sat.fSimRoomTemp)   state.sat.fSimFlowTemp = state.sat.fSimRoomTemp;
  if (state.sat.fSimFlowTemp > settings.sat.fMaxSetpoint) state.sat.fSimFlowTemp = settings.sat.fMaxSetpoint;

  // --- Return temperature (plan §5.5) ---
  const float delta_tr = 5.0f + 15.0f * ((float)state.sat.iSimModulation / 100.0f);
  state.sat.fSimReturnTemp = state.sat.fSimFlowTemp - delta_tr;
  if (state.sat.fSimReturnTemp < state.sat.fSimRoomTemp) state.sat.fSimReturnTemp = state.sat.fSimRoomTemp;

  // --- Room temperature (plan §5.6; TASK-1532: heated by the emitter output, cooled toward outdoor) ---
  // fSimHeatRate: °C/min at SAT_SIM_EMITTER_REF_KW of emitter output. fSimCoolRate: °C/min per
  // SAT_SIM_COOL_REF_K of indoor-outdoor difference; window_open (TASK-797) multiplies it.
  const float dtMin = dtSec / 60.0f;
  float coolRate = settings.sat.fSimCoolRate;
  if (state.sat.iSimWindowExpiryMs != 0) coolRate *= state.sat.fSimWindowLossMult;
  state.sat.fSimRoomTemp += (settings.sat.fSimHeatRate * emitKw / SAT_SIM_EMITTER_REF_KW
                             - coolRate * (state.sat.fSimRoomTemp - state.sat.fSimOutdoorTemp) / SAT_SIM_COOL_REF_K) * dtMin;

  // --- Scenario injection (TASK-797 / plan §12 F2) ---
  // solar_gain: additive room warming, independent of flame, while active.
  if (state.sat.iSimSolarExpiryMs != 0) {
    state.sat.fSimRoomTemp += state.sat.fSimSolarGainC * dtMin;
  }
  // Expire elapsed perturbations (millis()-rollover-safe via signed diff).
  if (state.sat.iSimWindowExpiryMs != 0 &&
      (int32_t)(now - state.sat.iSimWindowExpiryMs) >= 0) {
    state.sat.iSimWindowExpiryMs = 0;
    state.sat.fSimWindowLossMult = 1.0f;
    SATDebugTln(F("SAT SIM: window_open expired"));
  }
  if (state.sat.iSimSolarExpiryMs != 0 &&
      (int32_t)(now - state.sat.iSimSolarExpiryMs) >= 0) {
    state.sat.iSimSolarExpiryMs = 0;
    state.sat.fSimSolarGainC = 0.0f;
    SATDebugTln(F("SAT SIM: solar_gain expired"));
  }
  if (state.sat.iSimNoiseExpiryMs != 0 &&
      (int32_t)(now - state.sat.iSimNoiseExpiryMs) >= 0) {
    state.sat.iSimNoiseExpiryMs = 0;
    state.sat.fSimNoiseAmplitudeC = 0.0f;
    SATDebugTln(F("SAT SIM: sensor_noise expired"));
  }
  if (state.sat.iSimDropoutExpiryMs != 0 &&
      (int32_t)(now - state.sat.iSimDropoutExpiryMs) >= 0) {
    state.sat.iSimDropoutExpiryMs = 0;
    SATDebugTln(F("SAT SIM: sensor_dropout expired"));
  }

  // --- DHW demand (TASK-800 F5): light periodic schedule + expiry ---
  // A short DHW draw every SAT_SIM_DHW_PERIOD_MS keeps the classifier seeing
  // DHW/MIXED cycles passively; the F2 dhw_demand event can also trigger one.
  if (state.sat.iSimDhwNextSchedMs == 0) {
    state.sat.iSimDhwNextSchedMs = now + SAT_SIM_DHW_PERIOD_MS;  // seed first draw
  }
  if (state.sat.iSimDhwExpiryMs == 0 &&
      (int32_t)(now - state.sat.iSimDhwNextSchedMs) >= 0) {
    state.sat.iSimDhwExpiryMs    = now + SAT_SIM_DHW_DRAW_MS;
    if (state.sat.iSimDhwExpiryMs == 0) state.sat.iSimDhwExpiryMs = 1;
    state.sat.iSimDhwNextSchedMs = now + SAT_SIM_DHW_PERIOD_MS;
    SATDebugTln(F("SAT SIM: scheduled DHW draw start"));
  }
  if (state.sat.iSimDhwExpiryMs != 0 &&
      (int32_t)(now - state.sat.iSimDhwExpiryMs) >= 0) {
    state.sat.iSimDhwExpiryMs = 0;
    SATDebugTln(F("SAT SIM: DHW draw end"));
  }

  // --- Multi-zone synthetic room model (TASK-798 / plan §12 F3) ---
  // Shared boiler/flow (plan default), per-zone room response, so the P75
  // aggregation (satControlLoop, iZoneCount>1) runs under simulation. OFF zones
  // (TASK-593 bOff) are left untouched so they stay excluded from P75.
  //
  // Scheme B (maintainer-confirmed), modelled on a real house: zone 1 is the
  // living room at the full target; zones 2+ are bedrooms/secondary rooms ~2 °C
  // lower with a small deterministic per-zone variation. Secondary rooms are
  // smaller (lower thermal mass) so they heat AND cool faster — they reach
  // target and switch off sooner, and drop quicker once the flame is off.
  if (settings.sat.iZoneCount > 1) {
    uint8_t zc = settings.sat.iZoneCount;
    if (zc > SAT_MAX_ZONES) zc = SAT_MAX_ZONES;
    for (uint8_t zi = 0; zi < zc; zi++) {
      SATZoneState& z = satZones[zi];
      if (z.bOff) continue;  // TASK-593: OFF zone stays excluded — do not synthesize
      // Deterministic per-zone variation (no RNG): -0.3/-0.6/-0.9 °C for zones
      // 2/3/4 on top of the 2 °C secondary-room drop. Reproducible per index.
      const float zoneVar = (float)zi * 0.3f;
      // Synthesize a setpoint if none was pushed externally.
      if (!z.bSpValid) {
        z.fSetpoint = (zi == 0)
                        ? settings.sat.fTargetTemp                       // living room
                        : settings.sat.fTargetTemp - 2.0f - zoneVar;     // secondary rooms ~2 °C lower
        z.bSpValid  = true;
      }
      // Smaller secondary rooms respond faster (lower thermal mass): scale the
      // shared heat/cool rates up for zones 2+ (1.0 / 1.3 / 1.6 / 1.9x).
      const float zoneRateMult = (zi == 0) ? 1.0f : (1.0f + 0.3f * (float)zi);
      // Seed room temp on first sim touch from the shared sim room temp.
      if (!z.bRoomValid) z.fRoomTemp = state.sat.fSimRoomTemp;
      // Drive room toward this zone's setpoint on the shared synthetic flame.
      if (state.sat.bSimFlameOn) {
        if (z.fRoomTemp < z.fSetpoint) {
          z.fRoomTemp += settings.sat.fSimHeatRate * zoneRateMult * dtMin;
          if (z.fRoomTemp > z.fSetpoint) z.fRoomTemp = z.fSetpoint;
        }
      } else {
        if (z.fRoomTemp > state.sat.fSimOutdoorTemp) {
          z.fRoomTemp -= settings.sat.fSimCoolRate * zoneRateMult * dtMin;
          if (z.fRoomTemp < state.sat.fSimOutdoorTemp) z.fRoomTemp = state.sat.fSimOutdoorTemp;
        }
      }
      z.bRoomValid    = true;
      z.iLastUpdateMs = now;  // keep fresh so the staleness gate does not drop it
    }
  }

  // --- Multi-area synthetic temps (TASK-798 / plan §12 F3, 1a) ---
  // The multi-AREA path (satGetWeightedRoomTemp) is distinct from multi-ZONE:
  // it weight-averages several room sensors into ONE PID input. Under sim with
  // no external area feed every area is invalid, so the weighted average returns
  // NAN and the multi-area code never runs. Synthesize area temps with the same
  // house model as zones (area 0 = living room at target, areas 1+ ~2 °C lower
  // with per-area variation and faster response) so satGetWeightedRoomTemp
  // exercises under simulation.
  if (settings.sat.bMultiArea && settings.sat.iMultiAreaCount > 0) {
    uint8_t ac = settings.sat.iMultiAreaCount;
    if (ac > SAT_MAX_AREAS) ac = SAT_MAX_AREAS;
    for (uint8_t ai = 0; ai < ac; ai++) {
      const float areaSp   = (ai == 0) ? settings.sat.fTargetTemp
                                       : settings.sat.fTargetTemp - 2.0f - (float)ai * 0.3f;
      const float rateMult = (ai == 0) ? 1.0f : (1.0f + 0.3f * (float)ai);
      if (!state.sat.bAreaValid[ai]) state.sat.fAreaTemp[ai] = state.sat.fSimRoomTemp;
      if (state.sat.bSimFlameOn) {
        if (state.sat.fAreaTemp[ai] < areaSp) {
          state.sat.fAreaTemp[ai] += settings.sat.fSimHeatRate * rateMult * dtMin;
          if (state.sat.fAreaTemp[ai] > areaSp) state.sat.fAreaTemp[ai] = areaSp;
        }
      } else {
        if (state.sat.fAreaTemp[ai] > state.sat.fSimOutdoorTemp) {
          state.sat.fAreaTemp[ai] -= settings.sat.fSimCoolRate * rateMult * dtMin;
          if (state.sat.fAreaTemp[ai] < state.sat.fSimOutdoorTemp) state.sat.fAreaTemp[ai] = state.sat.fSimOutdoorTemp;
        }
      }
      state.sat.bAreaValid[ai]  = true;
      state.sat.iAreaLastMs[ai] = now;  // keep fresh vs SAT_AREA_STALE_MS
    }
  }
}

//=====================================================================
//=== Heating curve self-tune (TASK-1525, ADR-205) ===
//=====================================================================
// Hourly evaluation, daily decision on the curve integral. Design: ADR-205, Sergeant D entries 160-180.
// Phase split and agreement rule (TASK-1796): ADR-228, entries 302-306. Each signal tick of a clean hour goes to the warm-up
// phase (|error| > SAT_CT_PHASE_BAND_C) or the floating phase (|error| <= it); each phase has its own tick-weighted mean
// over the 3 counted days with the ADR-205 +-1.0 C rule, and the coefficient moves only when both phases say the same way;
// a phase without data in the window does not veto, the other decides alone (entry 305).
// The tuner changes only settings.sat.fHeatingCurveCoeff; it never touches the PID terms (ADR-204).
//
// Signal variable (ADR-205 decision 1): signal = clamp(pidRaw, SAT_MIN_SETPOINT, satEffectiveMaxSetpoint()) - curveValue,
// the same ceiling SAT applies to the setpoint it sends (boiler MaxTSet MsgID 57 / SH=, user max, hard ceiling;
// Sergeant D entry 317, TASK-1815): above the boiler's own maximum the curve can add no heat, so the tuner does not count it.
// where pidRaw is curve + P + I + D straight from satPidOutput() (the SATTICK "praw" field). The SATTICK "pid" field
// is NOT used: it is the requested setpoint after zones, the solar offset and the MaxTSet clamp, so it carries more
// than what the PID adds on top of the curve. pidRaw is before the PWM override as well, because PWM acts on the
// control setpoint (finalSetpoint) later in the tick.
//
// Clock: an hour is a block of 3600 s on millis() (the tuner's own clock, not the wall clock); a "day" is a decision block
// of SAT_CT_HOURS_PER_DAY tuner hours, one hour since ADR-260 (TASK-1889), so the decision below runs after every hour.
// The clock starts when the tuner starts (boot, switch on, SAT enabled); the window is kept in /sat_tune.json.

// --- satCurveTune begin (pure: no settings, no state, no Arduino calls; tests/test_sat_curve_selftune.py compiles it as it is)
// Constants and types of the tuner: SATcurveTune.h (included from SATtypes.h, ahead of the Arduino prototypes).
static const char* satTuneReasonName(uint8_t r)
{
  switch (r) {
    case SATT_NONE:          return PSTR("none");
    case SATT_NOT_SAT:       return PSTR("not_sat");
    case SATT_DHW:           return PSTR("dhw");
    case SATT_NO_SUN:        return PSTR("no_sun");
    case SATT_SUN:           return PSTR("sun");
    case SATT_PWM:           return PSTR("pwm");
    case SATT_FLAME_OFF:     return PSTR("flame_off");
    case SATT_MIN_MOD:       return PSTR("min_mod");
    case SATT_COEFF_CHANGED: return PSTR("coeff_changed");
    case SATT_NOT_CONTROLLING: return PSTR("not_controlling");
    case SATT_FEW_TICKS:     return PSTR("few_ticks");
    case SATT_NO_ROOM:       return PSTR("no_room");
    case SATT_DIAG_EVENT:    return PSTR("diag_event");
    case SATT_TARGET_CHANGE: return PSTR("target_change");
    case SATT_NO_DEMAND:     return PSTR("no_demand");
    default:                 return PSTR("no_ticks");
  }
}

// First exclusion that applies to one tick, in the order of ADR-205 decision 2. SATT_NONE = the tick is clean.
// ADR-231 (entries 316, 322): a PWM tick on a gas boiler is not excluded for PWM, flame off or the minimum modulation
// (pulses and pauses are what PWM is); on a heat pump or a hybrid a PWM tick still excludes the hour (entries 205, 319).
static uint8_t satTuneTickReason(const SatTuneTickIn& in)
{
  const bool pwmGas = in.pwm && in.pwmGas;
  if (!in.satActive)                            return SATT_NOT_SAT;
  if (in.dhw)                                   return SATT_DHW;
  if (in.diagEvent)                             return SATT_DIAG_EVENT;   // entry 358 (Q-1882a A), TASK-1882
  if (!in.sunValid)                             return SATT_NO_SUN;
  if (in.sunElevation >= SAT_CT_SUN_MAX_DEG)  return SATT_SUN;
  if (in.pwm && !in.pwmGas)                     return SATT_PWM;
  if (!pwmGas && in.chOn && !in.flameOn)        return SATT_FLAME_OFF;
  const float minMod = (in.minMod > 0.0f) ? in.minMod : SAT_CT_DEFAULT_MIN_MOD;
  // TASK-3106 (Sergeant D entry 513 = B, ADR-308; Robert 2026-11-28 "ADD the auto tune counting at very low power now"): a very-low-power tick is not
  // excluded while the room is MORE than SAT_CT_PHASE_BAND_C (0.1 C) under the target (error = target - room). That per-tick reading of entry 513 is ours.
  // A NaN error (no room temperature) is not "under the target": the exclusion stays.
  if (!pwmGas && !(in.relMod > minMod) && !(isfinite(in.error) && in.error > SAT_CT_PHASE_BAND_C)) return SATT_MIN_MOD;   // also true when relMod is NaN
  if (in.roomLost)                              return SATT_NO_ROOM;   // Sergeant D entry 225 (Q-1525a A), TASK-1559
  if (in.settling)                              return SATT_TARGET_CHANGE;   // after the others: its counter shows only what this rule costs (TASK-3575)
  // TASK-3948 (ADR-434, register entries 714 and 718): the room is too warm and SAT asks for no heat (PWM pause, cold cutoff, band pause), as in a night setback.
  // The low request then comes from the room, not from the curve. Not on the flame: a PWM pulse that waits for its ignition is heat demand.
  if (!in.chOn && isfinite(in.error) && in.error < -SAT_CT_NO_DEMAND_C) return SATT_NO_DEMAND;   // last, for the same reason
  return SATT_NONE;
}

// ADR-228 phase of one tick: floating inside the deadband (thermo-nova pid.py:205 `<= DEADBAND`), warm-up outside it
// (pid.py:187 `> DEADBAND`). Returns SATP_COUNT when the tick has no phase (no room temperature: error NaN).
static uint8_t satTuneTickPhase(float error)
{
  if (!isfinite(error)) return SATP_COUNT;
  return (fabsf(error) <= SAT_CT_PHASE_BAND_C) ? SATP_FLOATING : SATP_WARMUP;
}

// TASK-3575 (ADR-412): true while the room settles after a change of the target. Called once per normal control tick, before
// satTuneAddTick(). A new change starts the time again. Changes below 0.5 C are measured per tuner hour, not added up for days.
static bool satTuneSettling(SatTune& t, float target, float error, uint32_t nowMs, uint32_t hourMs)
{
  if (!isfinite(t.settleRef)) t.settleRef = target;   // the first tick after a start is no change
  if (fabsf(target - t.settleRef) >= SAT_CT_SETTLE_STEP_C) {
    t.settleRef = target; t.settleSinceMs = nowMs; t.settling = true;
  } else if (t.settling) {
    const uint32_t age = nowMs - t.settleSinceMs;
    const bool roomNear = isfinite(error) && fabsf(error) <= SAT_CT_SETTLE_ERR_C;
    if ((roomNear && age >= SAT_CT_SETTLE_MIN_HOURS * hourMs) || age >= SAT_CT_SETTLE_MAX_HOURS * hourMs) t.settling = false;
  } else if (t.ticks == 0) {
    t.settleRef = target;
  }
  return t.settling;
}

static void satTuneClearDay(SatTune& t)
{
  t.hoursInDay = 0; t.cleanInDay = 0; t.cleanSumInDay = 0.0f;
  t.curPart = SAT_CT_PART_NONE; t.curShape = 0.0f;   // ADR-320: the glue sets the part again before the next close
  for (uint8_t p = 0; p < SATP_COUNT; p++) { t.phTicksInDay[p] = 0; t.phSumInDay[p] = 0.0f; }
}

static void satTuneClearHour(SatTune& t)
{
  t.ticks = 0; t.sigTicks = 0; t.sigSum = 0.0f; t.reason = SATT_NONE; t.coeffChanged = false; t.pwmTicks = 0;
  t.hourMarked = false; t.exclTicks = 0; t.cSigTicks = 0; t.cSigSum = 0.0f; t.cShapeTicks = 0; t.cShapeSum = 0.0f;
  for (uint8_t p = 0; p < SATP_COUNT; p++) { t.phTicks[p] = 0; t.phSum[p] = 0.0f; t.cPhTicks[p] = 0; t.cPhSum[p] = 0.0f; }
}

static void satTuneEmptyWindow(SatTune& t)
{
  t.winDays = 0;
  for (uint8_t r = 0; r < SATT_COUNT; r++) t.exclHours[r] = 0;   // TASK-1881: the counters cover the current window
  for (uint8_t i = 0; i < SAT_CT_WINDOW_DAYS; i++) {
    t.winClean[i] = 0; t.winSum[i] = 0.0f; t.winPart[i] = SAT_CT_PART_NONE; t.winShape[i] = 0.0f;
    for (uint8_t p = 0; p < SATP_COUNT; p++) { t.winPhTicks[i][p] = 0; t.winPhSum[i][p] = 0.0f; }
  }
  t.winSince = SAT_CT_PENDING_HOURS;   // an empty window has no step behind it: no pending gate (ADR-320 P11)
}

static void satTuneReset(SatTune& t)
{
  satTuneClearHour(t);
  satTuneClearDay(t);
  satTuneEmptyWindow(t);
  t.hourNo = 0; t.dayNo = 0;
  t.settleRef = NAN; t.settleSinceMs = 0; t.settling = false;   // TASK-3575
  t.curPart = SAT_CT_PART_NONE; t.curShape = 0.0f;
  t.haveLast = false; t.lastDay = 0; t.lastDecision = 0; t.lastReason = PSTR("none");   // TASK-1881
}

// Note one exclusion for the current hour. "First reason" means first in time: the earliest exclusion noted in the hour
// stays, later ones (also other kinds, such as a tick path against a service mark) do not replace it.
static void satTuneNoteReason(SatTune& t, uint8_t reason)
{
  if (t.reason == SATT_NONE) t.reason = reason;
}

// A whole-hour marker (service not_sat, not_controlling, coeff_changed, few_ticks, no_ticks): the hour does not count.
static void satTuneMarkReason(SatTune& t, uint8_t reason)
{
  satTuneNoteReason(t, reason);
  t.hourMarked = true;
}

// Add one control tick to the current hour. TASK-1932 (ADR-234): a tick a per-tick exclusion applies to counts against the
// clean share and stays out of the clean sums; the all-tick sums keep it for the record of a not-counted hour (TASK-1551).
static void satTuneAddTick(SatTune& t, const SatTuneTickIn& in)
{
  t.ticks++;
  if (in.pwm) t.pwmTicks++;   // TASK-1551: logged for heat pumps, the tuner still excludes their hour (reason pwm)
  const uint8_t r = satTuneTickReason(in);
  if (r != SATT_NONE) { satTuneNoteReason(t, r); t.exclTicks++; }
  if (in.satActive && !in.dhw && isfinite(in.signal)) {
    t.sigSum += in.signal; t.sigTicks++;
    if (r == SATT_NONE) {
      t.cSigSum += in.signal; t.cSigTicks++;
      if (in.shape > 0.0f) { t.cShapeSum += in.shape; t.cShapeTicks++; }   // ADR-319/320: the shape feeds the step size of the tuner
    }
    // inside the signal block: a hot-water tick never reaches a phase. ADR-231 (entry 318): a PWM tick on a gas boiler is
    // a warm-up tick whatever its PID error.
    const uint8_t ph = (in.pwm && in.pwmGas) ? (uint8_t)SATP_WARMUP : satTuneTickPhase(in.error);
    if (ph < SATP_COUNT) {
      t.phSum[ph] += in.signal; t.phTicks[ph]++;
      if (r == SATT_NONE) { t.cPhSum[ph] += in.signal; t.cPhTicks[ph]++; }
    }
  }
}

// A coefficient change: the current hour does not count. A manual change also empties the window and the clean-hour counters of
// the current day (ADR-205 decision 7);
// the tuner's own change empties it in satTuneCloseDay() instead.
static void satTuneNoteCoeffChange(SatTune& t, bool manual)
{
  t.coeffChanged = true;
  if (manual) {   // the day so far was on the old coefficient too
    satTuneEmptyWindow(t); t.cleanInDay = 0; t.cleanSumInDay = 0.0f;
    for (uint8_t p = 0; p < SATP_COUNT; p++) { t.phTicksInDay[p] = 0; t.phSumInDay[p] = 0.0f; }
  }
}

// Close the current hour and start the next. TASK-1932 (ADR-234, entries 340, 343): an hour counts when no whole-hour
// marker was set, its clean ticks are at least SAT_CT_MIN_CLEAN_PCT % of the expected ticks (108 of 120 at 30 s; a gap counts
// against the hour like an excluded tick, entry 343; whatever the hour logged, entry 369 Q-343a B), and a clean tick carried a signal.
// minTicks = the least control ticks the hour needs (SAT_CT_MIN_TICK_FRACTION of the expected number);
// expected = the control ticks a full hour has (hour length / control interval, 120 at 30 s).
static void satTuneCloseHour(SatTune& t, SatTuneHourOut& out, uint32_t minTicks, uint32_t expected)
{
  if (t.coeffChanged) satTuneMarkReason(t, SATT_COEFF_CHANGED);
  if (t.ticks == 0)   satTuneMarkReason(t, SATT_NO_TICKS);
  else if (t.ticks < minTicks) satTuneMarkReason(t, SATT_FEW_TICKS);
  const bool shareOk = ((uint64_t)(t.ticks - t.exclTicks) * 100u >= (uint64_t)SAT_CT_MIN_CLEAN_PCT * expected);   // integers; entry 369
  out.counted  = !t.hourMarked && shareOk && (t.cSigTicks > 0);
  out.reason   = out.counted ? (uint8_t)SATT_NONE : t.reason;
  // nothing excluded, but too few clean ticks against the expected number (a gap), or no clean signal at all
  if (!out.counted && out.reason == SATT_NONE) out.reason = shareOk ? (uint8_t)SATT_NO_TICKS : (uint8_t)SATT_FEW_TICKS;
  out.hour     = t.hourNo;
  out.ticks    = t.ticks;
  out.pwmTicks = t.pwmTicks;
  // a counted hour reports what the decision uses (clean ticks); a not-counted one all signal ticks, as before (TASK-1551)
  const uint32_t sTicks = out.counted ? t.cSigTicks : t.sigTicks;
  const float    sSum   = out.counted ? t.cSigSum   : t.sigSum;
  out.haveMean = (sTicks > 0);
  out.mean     = out.haveMean ? sSum / (float)sTicks : 0.0f;
  out.haveShape = out.counted && t.cShapeTicks > 0;   // ADR-319: a counted hour with a mean shape
  out.shape     = out.haveShape ? t.cShapeSum / (float)t.cShapeTicks : 0.0f;
  t.curShape    = out.shape;   // ADR-320: kept with the hour in the window (0 = no shape)
  // TASK-1881 telemetry: the hour that does not count adds one to its reason (the decision never reads these)
  if (!out.counted && out.reason < SATT_COUNT && t.exclHours[out.reason] < 0xFFFF) t.exclHours[out.reason]++;
  for (uint8_t p = 0; p < SATP_COUNT; p++) {
    const uint32_t pt = out.counted ? t.cPhTicks[p] : t.phTicks[p];
    const float    ps = out.counted ? t.cPhSum[p]   : t.phSum[p];
    out.phTicks[p]    = pt;
    out.phHaveMean[p] = (pt > 0);
    out.phMean[p]     = out.phHaveMean[p] ? ps / (float)pt : 0.0f;
  }
  if (out.counted) {
    t.cleanInDay++; t.cleanSumInDay += out.mean;
    for (uint8_t p = 0; p < SATP_COUNT; p++) { t.phTicksInDay[p] += t.cPhTicks[p]; t.phSumInDay[p] += t.cPhSum[p]; }
  }
  t.hoursInDay++;
  t.hourNo++;
  out.dayComplete = (t.hoursInDay >= SAT_CT_HOURS_PER_DAY);
  satTuneClearHour(t);
}

static float satTuneClampCoeff(float c)
{
  if (c < SAT_CT_COEFF_MIN) return SAT_CT_COEFF_MIN;
  if (c > SAT_CT_COEFF_MAX) return SAT_CT_COEFF_MAX;
  return c;
}

// ADR-228 verdict of one phase on its window mean: +1 says higher (above +SAT_CT_BAND_C), -1 says lower, 0 inside the band.
static int8_t satTunePhaseSay(bool haveMean, float mean)
{
  if (!haveMean) return 0;
  if (mean > SAT_CT_BAND_C)  return 1;
  if (mean < -SAT_CT_BAND_C) return -1;
  return 0;
}

// ADR-320 P3: day-part of a local hour: night 22-06 (0), morning 06-12 (1), afternoon 12-18 (2), evening 18-22 (3).
static uint8_t satTunePartOfHour(uint8_t localHour)
{
  if (localHour >= 22 || localHour < 6) return 0;
  if (localHour < 12) return 1;
  if (localHour < 18) return 2;
  return 3;
}

// Median of v[0..n-1] (n 1..SAT_CT_KEEP_HOURS), sorted in place on the caller's stack; even n = mean of the two middle values.
static float satTuneMedian(float* v, uint8_t n)
{
  for (uint8_t i = 1; i < n; i++) { const float x = v[i]; int8_t j = (int8_t)i - 1; while (j >= 0 && v[j] > x) { v[j + 1] = v[j]; j--; } v[j + 1] = x; }
  return (n & 1) ? v[n / 2] : 0.5f * (v[n / 2 - 1] + v[n / 2]);
}

// Window statistics over the kept hours first..first+count-1: the hour-weighted mean (logged) and, per phase, the tick-weighted
// mean and the ADR-228 verdict. Entries 313/315: the floating phase votes only with at least SAT_CT_FLOAT_MIN_MS of data;
// below that it counts as a phase without data, so the warm-up phase decides alone (entry 305). tickMs = one control tick.
static void satTuneWindowStats(const SatTune& t, uint8_t first, uint8_t count, uint32_t tickMs, SatTuneDayOut& out)
{
  float sum = 0.0f; uint32_t n = 0;
  for (uint8_t i = first; i < first + count; i++) { sum += t.winSum[i]; n += t.winClean[i]; }
  out.haveMean3 = (n > 0);
  out.mean3 = (n > 0) ? sum / (float)n : 0.0f;
  for (uint8_t p = 0; p < SATP_COUNT; p++) {
    float ps = 0.0f; uint32_t pn = 0;
    for (uint8_t i = first; i < first + count; i++) { ps += t.winPhSum[i][p]; pn += t.winPhTicks[i][p]; }
    out.phTicks3[p]    = pn;
    out.phHaveMean3[p] = (pn > 0);
    out.phMean3[p]     = (pn > 0) ? ps / (float)pn : 0.0f;
    out.phSay[p]       = satTunePhaseSay(out.phHaveMean3[p], out.phMean3[p]);
  }
  out.floatVotes = out.phHaveMean3[SATP_FLOATING] &&
                   (uint64_t)out.phTicks3[SATP_FLOATING] * (uint64_t)tickMs >= (uint64_t)SAT_CT_FLOAT_MIN_MS;
}

// ADR-320 AFTER-STEP RULE (P10), kept as one small block so a change of the rule (TASK-3236) touches only this function:
// after a step every kept hour stays and its offset becomes offset - step x g, g = that hour's shape / 4 (one coefficient unit
// moves the flow by shape/4 C, SATcontrol.ino satCurveShape()). Its phase sums move by the same amount per tick. step carries its sign.
static void satTuneShiftAfterStep(SatTune& t, float step)
{
#if SAT_CT_AFTER_SHIFT
  for (uint8_t i = 0; i < t.winDays; i++) {
    if (t.winShape[i] <= 0.0f) continue;   // no shape known for this hour: nothing to shift by
    const float d = step * t.winShape[i] * 0.25f;
    t.winSum[i] -= d * (float)t.winClean[i];
    for (uint8_t p = 0; p < SATP_COUNT; p++) t.winPhSum[i][p] -= d * (float)t.winPhTicks[i][p];
  }
  t.winSince = 0;
#else
  (void)step;
  satTuneEmptyWindow(t);   // ADR-319 option B: the window starts again; SAT_CT_MIN_HOURS new counted hours are the gate
#endif
}

// The decision with a valid clock (ADR-320 P1-P11, P14): the newest SAT_CT_KEEP_HOURS kept hours, grouped by day-part.
// Order of the holds: few_parts, pending, inside_band, parts_disagree, phases_disagree (the ADR-228 verdict stays a veto).
static void satTuneDecideClock(SatTune& t, float coeff, uint32_t tickMs, SatTuneDayOut& out)
{
  const uint8_t n = (t.winDays < SAT_CT_KEEP_HOURS) ? t.winDays : (uint8_t)SAT_CT_KEEP_HOURS;
  const uint8_t first = t.winDays - n;
  float pv[SAT_CT_PARTS][SAT_CT_KEEP_HOURS]; uint8_t pc[SAT_CT_PARTS] = {0, 0, 0, 0};
  float shapeSum = 0.0f; uint8_t shapeN = 0;
  for (uint8_t i = first; i < t.winDays; i++) {
    const uint8_t part = t.winPart[i];
    pv[part][pc[part]++] = t.winSum[i] / (float)t.winClean[i];
    if (t.winShape[i] > 0.0f) { shapeSum += t.winShape[i]; shapeN++; }
  }
  uint8_t used = 0;
  for (uint8_t q = 0; q < SAT_CT_PARTS; q++) if (pc[q] > 0) used++;
  out.clockPath = true; out.partHours = n; out.partsUsed = used; out.since = t.winSince;
  satTuneWindowStats(t, first, n, tickMs, out);
  out.daysInWindow = t.winDays;
  if (n < SAT_CT_MIN_HOURS || used < SAT_CT_MIN_PARTS) { out.reason = PSTR("few_parts"); return; }
  float eSum = 0.0f; float partMean[SAT_CT_PARTS];
  for (uint8_t q = 0; q < SAT_CT_PARTS; q++) {
    if (pc[q] == 0) { partMean[q] = 0.0f; continue; }
    float m = 0.0f; for (uint8_t k = 0; k < pc[q]; k++) m += pv[q][k];
    partMean[q] = m / (float)pc[q];
    out.partHave[q] = true;
    out.partMedian[q] = satTuneMedian(pv[q], pc[q]);
    eSum += out.partMedian[q];
  }
  const float E = eSum / (float)used;   // P4: mean over the day-parts of the per-part median
  out.offsetE = E;
  if (t.winSince < SAT_CT_PENDING_HOURS) { out.reason = PSTR("pending"); return; }   // P11
  if (fabsf(E) <= SAT_CT_BAND_C)         { out.reason = PSTR("inside_band"); return; }   // P5
  const int8_t sgn = (E > 0.0f) ? 1 : -1;
  for (uint8_t q = 0; q < SAT_CT_PARTS; q++)   // P6: every part with 2 or more hours leans the way of E
    if (pc[q] >= 2 && partMean[q] * (float)sgn <= 0.0f) { out.reason = PSTR("parts_disagree"); return; }
  const bool haveW = out.phHaveMean3[SATP_WARMUP], haveF = out.floatVotes;
  if (!haveW && !haveF) { out.reason = PSTR("no_phases"); return; }
  const int8_t w = haveW ? out.phSay[SATP_WARMUP]   : out.phSay[SATP_FLOATING];   // Q-1787e B, as the legacy path
  const int8_t f = haveF ? out.phSay[SATP_FLOATING] : out.phSay[SATP_WARMUP];
  if (w != f || w != sgn) { out.reason = PSTR("phases_disagree"); return; }       // P7: the verdict must have the sign of E; 0 holds
  const float g = (shapeN > 0) ? (shapeSum / (float)shapeN) * 0.25f : 0.0f;       // P8: one coefficient unit moves the flow g C
  float mag = (g > 0.0f) ? SAT_CT_DAMP * fabsf(E) / g : SAT_CT_STEP_MIN;
  if (mag < SAT_CT_STEP_MIN) mag = SAT_CT_STEP_MIN;
  if (mag > SAT_CT_STEP_CAP) mag = SAT_CT_STEP_CAP;                               // P9
  const float target = satTuneClampCoeff(floorf((coeff + (float)sgn * mag) * 100.0f + 0.5f) / 100.0f);
  if (target == coeff) { out.reason = PSTR("at_limit"); return; }                 // clamped: nothing to change, the window stays
  out.decision = sgn; out.newCoeff = target; out.step = target - coeff; out.reason = PSTR("phases_agree");
  satTuneShiftAfterStep(t, out.step);                                            // P10
}

// The decision without a valid clock (ADR-320 P12, entry 588 "tunen zoals nu"): the ADR-260 rule as it was. All SAT_CT_WINDOW_DAYS
// hours, the plain ADR-228 phase decision, a fixed step, the window emptied after a step.
static void satTuneDecideLegacy(SatTune& t, float coeff, uint32_t tickMs, SatTuneDayOut& out)
{
  out.reason = PSTR("few_days");
  if (t.winDays < SAT_CT_WINDOW_DAYS) { out.daysInWindow = t.winDays; return; }
  satTuneWindowStats(t, 0, SAT_CT_WINDOW_DAYS, tickMs, out);
  const bool haveW = out.phHaveMean3[SATP_WARMUP], haveF = out.floatVotes;
  // Q-1787e B: a phase without data takes the verdict of the phase with data (SAT_CT_MISSING_PHASE_VETO 0)
  const int8_t w = haveW ? out.phSay[SATP_WARMUP]   : out.phSay[SATP_FLOATING];
  const int8_t f = haveF ? out.phSay[SATP_FLOATING] : out.phSay[SATP_WARMUP];
  float target = coeff;
  if (!haveW && !haveF)                                 out.reason = PSTR("no_phases");     // no tick with a room temperature
  else if (SAT_CT_MISSING_PHASE_VETO && !haveW)         out.reason = PSTR("no_warmup");
  else if (SAT_CT_MISSING_PHASE_VETO && !haveF)         out.reason = PSTR("no_floating");
  else if (w == 0 && f == 0)                            out.reason = PSTR("inside_band");
  else if (w != f)                          out.reason = PSTR("phases_disagree");
  else if (w > 0)                           { target = coeff + SAT_CT_STEP; out.decision = 1; }
  else                                      { target = coeff - SAT_CT_STEP; out.decision = -1; }
  out.daysInWindow = t.winDays;
  if (out.decision != 0) {
    target = satTuneClampCoeff(floorf(target * 100.0f + 0.5f) / 100.0f);
    if (target == coeff) { out.decision = 0; out.reason = PSTR("at_limit"); }   // clamped: nothing to change, the window stays
    else { out.newCoeff = target; out.step = target - coeff; out.reason = SAT_CT_LEGACY_REASON; satTuneEmptyWindow(t); }
  }
}

// Close the day (= the counted hour, SAT_CT_HOURS_PER_DAY 1) and decide. A counted hour enters the ring with its day-part and shape. With a
// valid clock on the newest SAT_CT_KEEP_HOURS hours the decision is satTuneDecideClock() (ADR-320), otherwise satTuneDecideLegacy().
static void satTuneCloseDay(SatTune& t, float coeff, uint32_t tickMs, SatTuneDayOut& out)
{
  out.day = t.dayNo;
  out.clean = t.cleanInDay;
  out.counted = (t.cleanInDay >= SAT_CT_MIN_CLEAN_HOURS);
  out.decision = 0;
  out.newCoeff = coeff;
  out.haveMean3 = false;
  out.mean3 = 0.0f;
  for (uint8_t p = 0; p < SATP_COUNT; p++) { out.phTicks3[p] = 0; out.phHaveMean3[p] = false; out.phMean3[p] = 0.0f; out.phSay[p] = 0; }
  out.floatVotes = false;
  out.clockPath = false; out.offsetE = 0.0f; out.partHours = 0; out.partsUsed = 0; out.step = 0.0f; out.since = 0;
  for (uint8_t q = 0; q < SAT_CT_PARTS; q++) { out.partHave[q] = false; out.partMedian[q] = 0.0f; }
  out.reason = PSTR("day_not_counted");
  if (out.counted) {
    if (t.winDays >= SAT_CT_WINDOW_DAYS) {   // drop the oldest
      for (uint8_t i = 1; i < SAT_CT_WINDOW_DAYS; i++) {
        t.winClean[i - 1] = t.winClean[i]; t.winSum[i - 1] = t.winSum[i];
        t.winPart[i - 1] = t.winPart[i]; t.winShape[i - 1] = t.winShape[i];
        for (uint8_t p = 0; p < SATP_COUNT; p++) { t.winPhTicks[i - 1][p] = t.winPhTicks[i][p]; t.winPhSum[i - 1][p] = t.winPhSum[i][p]; }
      }
      t.winDays = SAT_CT_WINDOW_DAYS - 1;
    }
    t.winClean[t.winDays] = t.cleanInDay;
    t.winSum[t.winDays]   = t.cleanSumInDay;
    t.winPart[t.winDays]  = t.curPart;
    t.winShape[t.winDays] = t.curShape;
    for (uint8_t p = 0; p < SATP_COUNT; p++) { t.winPhTicks[t.winDays][p] = t.phTicksInDay[p]; t.winPhSum[t.winDays][p] = t.phSumInDay[p]; }
    t.winDays++;
    if (t.winSince < 255) t.winSince++;
    // the clock path needs a valid day-part on each of the newest hours; one hour without a clock sends the window the legacy way
    bool clock = (t.winDays > 0);
    const uint8_t n = (t.winDays < SAT_CT_KEEP_HOURS) ? t.winDays : (uint8_t)SAT_CT_KEEP_HOURS;
    for (uint8_t i = t.winDays - n; i < t.winDays; i++) if (t.winPart[i] >= SAT_CT_PARTS) clock = false;
    if (clock) satTuneDecideClock(t, coeff, tickMs, out);
    else       satTuneDecideLegacy(t, coeff, tickMs, out);
  } else {
    out.daysInWindow = t.winDays;
  }
  t.dayNo++;
  satTuneClearDay(t);
}

// Window file /sat_tune.json (item 4 of the TASK-1525 review, Sergeant D log entry 183): the counted hours of the window and the
// coefficient they belong to, written when a counted hour entered the window or a change emptied it. Hand-written JSON,
// version 4 (ADR-320; version 3 of ADR-260 plus the day-part and shape of each hour and the hours since the last step):
//   {"v":4,"coeff":2.10,"n":1,"k":2,"c0":1,"s0":1.50,"w0":100,"x0":150.0,"f0":10,"y0":15.0,"p0":1,"h0":17.4}
// per block i: c = counted hours (1), s = sum of their hour means, w/x = warm-up ticks/signal sum, f/y = floating ticks/sum,
// p = day-part 0..3 (255 = no clock), h = mean curve shape. k = counted hours since the last step.
// A version-1, -2 or -3 file is dropped on restore. The partial counters of the current day are not kept: at the decision they are zero.
#define SAT_CT_FILE_BUF 1280  // 12 one-hour blocks at the widest values are 1059 bytes (1 s tick interval, host test: round trip at the limits)
static_assert(SAT_CT_FILE_BUF <= SAT_TEXT_BUF, "the self-tune window file does not fit in the shared SAT text buffer");
static void satTuneFormat(const SatTune& t, float coeff, char* out, size_t n)
{
  int pos = snprintf_P(out, n, PSTR("{\"v\":%u,\"coeff\":%.2f,\"n\":%u,\"k\":%u"), (unsigned)SAT_CT_FILE_VERSION, (double)coeff,
                       (unsigned)t.winDays, (unsigned)t.winSince);
  for (uint8_t i = 0; i < t.winDays && pos > 0 && (size_t)pos < n; i++)
    pos += snprintf_P(out + pos, n - (size_t)pos, PSTR(",\"c%u\":%u,\"s%u\":%.2f,\"w%u\":%lu,\"x%u\":%.1f,\"f%u\":%lu,\"y%u\":%.1f,\"p%u\":%u,\"h%u\":%.1f"),
                      (unsigned)i, (unsigned)t.winClean[i], (unsigned)i, (double)t.winSum[i],
                      (unsigned)i, (unsigned long)t.winPhTicks[i][SATP_WARMUP], (unsigned)i, (double)t.winPhSum[i][SATP_WARMUP],
                      (unsigned)i, (unsigned long)t.winPhTicks[i][SATP_FLOATING], (unsigned)i, (double)t.winPhSum[i][SATP_FLOATING],
                      (unsigned)i, (unsigned)t.winPart[i], (unsigned)i, (double)t.winShape[i]);
  if (pos > 0 && (size_t)pos < n) snprintf_P(out + pos, n - (size_t)pos, PSTR("}"));
}

static bool satTuneJsonNum(const char* json, const char* key, double& v)
{
  char pat[16];   // TASK-3508: room for the longest key, "sign_flips" ("\"sign_flips\":" is 13 characters); 12 cut it off
  snprintf_P(pat, sizeof(pat), PSTR("\"%s\":"), key);
  const char* p = strstr(json, pat);
  if (!p) return false;
  v = atof(p + strlen(pat));
  return true;
}

// Restore the window from the file text. Only when the stored coefficient equals `coeff` (a manual change empties the window).
// Returns the number of days restored; 0 = nothing restored (t is left empty).
static uint8_t satTuneParse(const char* json, SatTune& t, float coeff)
{
  satTuneEmptyWindow(t);
  double c = 0, n = 0, v = 0;
  if (!satTuneJsonNum(json, "v", v) || (int)v != SAT_CT_FILE_VERSION) return 0;   // version 1: mixed-phase sums, dropped
  if (!satTuneJsonNum(json, "coeff", c) || !satTuneJsonNum(json, "n", n)) return 0;
  if (fabs(c - (double)coeff) > 0.005) return 0;
  if (n < 1 || n > SAT_CT_WINDOW_DAYS) return 0;
  for (uint8_t i = 0; i < (uint8_t)n; i++) {
    char kc[4], ks[4], kw[4], kx[4], kf[4], ky[4], kp[4], kh[4];
    snprintf_P(kc, sizeof(kc), PSTR("c%u"), (unsigned)i);
    snprintf_P(ks, sizeof(ks), PSTR("s%u"), (unsigned)i);
    snprintf_P(kw, sizeof(kw), PSTR("w%u"), (unsigned)i);
    snprintf_P(kx, sizeof(kx), PSTR("x%u"), (unsigned)i);
    snprintf_P(kf, sizeof(kf), PSTR("f%u"), (unsigned)i);
    snprintf_P(ky, sizeof(ky), PSTR("y%u"), (unsigned)i);
    snprintf_P(kp, sizeof(kp), PSTR("p%u"), (unsigned)i);
    snprintf_P(kh, sizeof(kh), PSTR("h%u"), (unsigned)i);
    double cv = 0, sv = 0, wv = 0, xv = 0, fv = 0, yv = 0, pv = SAT_CT_PART_NONE, hv = 0;
    if (!satTuneJsonNum(json, kc, cv) || !satTuneJsonNum(json, ks, sv) || cv < SAT_CT_MIN_CLEAN_HOURS || cv > SAT_CT_HOURS_PER_DAY ||
        !satTuneJsonNum(json, kw, wv) || !satTuneJsonNum(json, kx, xv) || !satTuneJsonNum(json, kf, fv) || !satTuneJsonNum(json, ky, yv) ||
        wv < 0 || fv < 0 || wv > 4294967295.0 || fv > 4294967295.0) {
      satTuneEmptyWindow(t);
      return 0;
    }
    satTuneJsonNum(json, kp, pv); satTuneJsonNum(json, kh, hv);   // ADR-320: absent in a file of the older timing = no clock, no shape
    t.winPart[i] = (pv >= 0 && pv < SAT_CT_PARTS) ? (uint8_t)pv : (uint8_t)SAT_CT_PART_NONE;
    t.winShape[i] = (hv > 0 && hv < 1000) ? (float)hv : 0.0f;
    t.winClean[i] = (uint8_t)cv;
    t.winSum[i] = (float)sv;
    t.winPhTicks[i][SATP_WARMUP]   = (uint32_t)wv; t.winPhSum[i][SATP_WARMUP]   = (float)xv;
    t.winPhTicks[i][SATP_FLOATING] = (uint32_t)fv; t.winPhSum[i][SATP_FLOATING] = (float)yv;
  }
  t.winDays = (uint8_t)n;
  double kv = SAT_CT_PENDING_HOURS;
  if (satTuneJsonNum(json, "k", kv) && kv >= 0 && kv < 255) t.winSince = (uint8_t)kv;   // absent = no pending gate
  return t.winDays;
}

// TASK-3508: step history (diagnostics only; nothing in the decision reads it).
static void satTuneHistClear(SatTuneHist& h)
{
  memset(&h, 0, sizeof(h));
}

// One step the tuner applied. Coefficients are the values before and after (the tuner rounds them to 2 decimals).
static void satTuneHistAdd(SatTuneHist& h, uint32_t at, float oldC, float newC)
{
  const int8_t sgn = (newC > oldC) ? 1 : -1;
  if (h.lastSign != 0 && h.lastSign != sgn && h.flips < 0xFFFFu) h.flips++;
  if (h.run != 0 && (h.run > 0) == (sgn > 0)) { if (h.run > -127 && h.run < 127) h.run = (int8_t)(h.run + sgn); }
  else h.run = sgn;
  h.lastSign = sgn;
  if (h.steps < 0xFFFFu) h.steps++;
  h.bandHours = 0;   // TASK-3518: the coefficient moved, settledness starts again
  SatTuneStep& s = h.s[h.head];
  s.at = at;
  s.oldC100 = (uint16_t)floorf(oldC * 100.0f + 0.5f);
  s.newC100 = (uint16_t)floorf(newC * 100.0f + 0.5f);
  h.head = (uint8_t)((h.head + 1) % SAT_CT_HIST_N);
  if (h.n < SAT_CT_HIST_N) h.n++;
}

// A manual coefficient change ends the run of same-direction steps; it is not a step and not a flip.
static void satTuneHistBreak(SatTuneHist& h)
{
  h.run = 0;
  h.bandHours = 0;   // TASK-3518
}

// TASK-3518: one counted-hour decision held inside the band (reason inside_band).
static void satTuneHistNoteBandHour(SatTuneHist& h)
{
  if (h.bandHours < 0xFFFFu) h.bandHours++;
}

// TASK-3518: confidence 0..1 = settled x stable (SATcurveTune.h). Diagnostics only.
static float satTuneConfidence(const SatTuneHist& h, float& settled, float& stable)
{
  settled = (float)h.bandHours / (float)SAT_CT_CONF_HOURS;
  if (settled > 1.0f) settled = 1.0f;
  const uint8_t k = (h.n < SAT_CT_CONF_STEPS) ? h.n : (uint8_t)SAT_CT_CONF_STEPS;
  uint8_t flips = 0;
  for (uint8_t i = 1; i < k; i++) {
    const SatTuneStep& a = h.s[(h.head + SAT_CT_HIST_N - k + i - 1) % SAT_CT_HIST_N];
    const SatTuneStep& b = h.s[(h.head + SAT_CT_HIST_N - k + i) % SAT_CT_HIST_N];
    if ((a.newC100 > a.oldC100) != (b.newC100 > b.oldC100)) flips++;
  }
  stable = (k >= 2) ? 1.0f - (float)flips / (float)(k - 1) : 1.0f;
  return settled * stable;
}

// The i-th step, oldest first (i < h.n).
static const SatTuneStep& satTuneHistAt(const SatTuneHist& h, uint8_t i)
{
  return h.s[(h.head + SAT_CT_HIST_N - h.n + i) % SAT_CT_HIST_N];
}

// One JSON text for the file and the MQTT topic: {"v":1,"steps":S,"run":R,"sign_flips":F,"last_sign":L,"history":[[at,old,new],...]},
// oldest step first, coefficients with 2 decimals, at = Unix time (0 = no clock).
static void satTuneHistFormat(const SatTuneHist& h, char* out, size_t n)
{
  float st = 0.0f, sb = 0.0f;
  const float conf = satTuneConfidence(h, st, sb);
  int pos = snprintf_P(out, n, PSTR("{\"v\":%u,\"steps\":%u,\"run\":%d,\"sign_flips\":%u,\"last_sign\":%d,\"band_hours\":%u,\"confidence\":%.2f,\"history\":["),
                       (unsigned)SAT_CT_HIST_VERSION, (unsigned)h.steps, (int)h.run, (unsigned)h.flips, (int)h.lastSign,
                       (unsigned)h.bandHours, (double)conf);
  for (uint8_t i = 0; i < h.n && pos > 0 && (size_t)pos < n; i++) {
    const SatTuneStep& s = satTuneHistAt(h, i);
    pos += snprintf_P(out + pos, n - (size_t)pos, PSTR("%s[%lu,%u.%02u,%u.%02u]"), i ? "," : "", (unsigned long)s.at,
                      (unsigned)(s.oldC100 / 100u), (unsigned)(s.oldC100 % 100u), (unsigned)(s.newC100 / 100u), (unsigned)(s.newC100 % 100u));
  }
  if (pos > 0 && (size_t)pos < n) snprintf_P(out + pos, n - (size_t)pos, PSTR("]}"));
}

// Restore from the file text; false (and an empty history) on a wrong version, a value out of range or a malformed list.
static bool satTuneHistParse(const char* json, SatTuneHist& h)
{
  satTuneHistClear(h);
  double v = 0, st = 0, r = 0, fl = 0, ls = 0, bh = 0;
  if (!satTuneJsonNum(json, "v", v) || (int)v != SAT_CT_HIST_VERSION) return false;
  if (!satTuneJsonNum(json, "steps", st) || !satTuneJsonNum(json, "run", r) || !satTuneJsonNum(json, "sign_flips", fl) ||
      !satTuneJsonNum(json, "last_sign", ls) || !satTuneJsonNum(json, "band_hours", bh)) return false;
  if (bh < 0 || bh > 65535) return false;
  if (st < 0 || st > 65535 || fl < 0 || fl > 65535 || r < -127 || r > 127 || ls < -1 || ls > 1) return false;
  const char* p = strstr(json, "\"history\":[");
  if (!p) return false;
  p += 11;
  SatTuneHist b; satTuneHistClear(b);
  while (*p == '[' || *p == ',') {
    if (*p == ',') { p++; continue; }
    char* e = nullptr;
    const double at = strtod(p + 1, &e);  if (!e || *e != ',') return false;
    const double oc = strtod(e + 1, &e);  if (!e || *e != ',') return false;
    const double nc = strtod(e + 1, &e);  if (!e || *e != ']') return false;
    if (at < 0 || at > 4294967295.0 || oc < SAT_CT_COEFF_MIN - 0.005 || oc > SAT_CT_COEFF_MAX + 0.005 ||
        nc < SAT_CT_COEFF_MIN - 0.005 || nc > SAT_CT_COEFF_MAX + 0.005 || b.n >= SAT_CT_HIST_N) return false;
    SatTuneStep& s = b.s[b.n++];
    s.at = (uint32_t)at;
    s.oldC100 = (uint16_t)floor(oc * 100.0 + 0.5);
    s.newC100 = (uint16_t)floor(nc * 100.0 + 0.5);
    p = e + 1;
  }
  if (*p != ']') return false;
  b.head = (uint8_t)(b.n % SAT_CT_HIST_N);
  b.steps = (uint16_t)st; b.run = (int8_t)r; b.flips = (uint16_t)fl; b.lastSign = (int8_t)ls; b.bandHours = (uint16_t)bh;
  h = b;
  return true;
}
// --- satCurveTune end (pure)

// File access for the window (LittleFS). Outside the extracted blocks: the host test stubs these three.
static const char SAT_CT_FILE[] PROGMEM = "/sat_tune.json";
static bool satTuneFileRead(char* buf, size_t n)
{
  File f = LittleFS.open(FPSTR(SAT_CT_FILE), "r");
  if (!f) return false;
  size_t len = f.readBytes(buf, n - 1);
  buf[len] = 0;
  f.close();
  return true;
}
static void satTuneFileWrite(const char* json)
{
  File f = LittleFS.open(FPSTR(SAT_CT_FILE), "w");
  if (!f) return;
  f.print(json);
  f.close();
}
static void satTuneFileRemove()
{
  if (LittleFS.exists(FPSTR(SAT_CT_FILE))) LittleFS.remove(FPSTR(SAT_CT_FILE));
}

// TASK-3508: the step history file and the wall clock of a step. Outside the extracted blocks: the host test stubs these.
static const char SAT_CT_HIST_FILE[] PROGMEM = "/sat_tune_steps.json";
static bool satTuneHistFileRead(char* buf, size_t n)
{
  File f = LittleFS.open(FPSTR(SAT_CT_HIST_FILE), "r");
  if (!f) return false;
  size_t len = f.readBytes(buf, n - 1);
  buf[len] = 0;
  f.close();
  return true;
}
static void satTuneHistFileWrite(const char* json)
{
  File f = LittleFS.open(FPSTR(SAT_CT_HIST_FILE), "w");
  if (!f) return;
  f.print(json);
  f.close();
}
// Unix time now, 0 while the clock is not set.
static uint32_t satTuneNowEpoch()
{
  if (!isNTPtimeSet()) return 0;
  const time_t ts = time(nullptr);
  struct tm lt;
  localtime_r(&ts, &lt);
  if (lt.tm_year < 120) return 0;   // before 2020: the clock is not set
  return (uint32_t)ts;
}

// --- satCurveTune glue begin (settings, state, logging; tests/test_sat_curve_selftune.py compiles it against stubs)
static SatTune  _sat_tune;
static volatile bool _sat_tuneRunning = false;
static uint32_t _sat_tuneHourStartMs = 0;
static uint32_t _sat_tuneHourS       = 3600;   // runtime only, never persisted; shortened only in simulation (sim event tune_hour)
// The tuner is writing the coefficient (loop task): that write is not a manual change. volatile because a REST/MQTT task reads it in
// satCurveTuneNoteManualChange(). Remaining window: a manual write from another task that lands exactly while the loop task is
// inside its own updateSetting() call (microseconds, once a day at most) is taken for the tuner's own and does not empty the window.
static volatile bool _sat_tuneApplying = false;
static bool     _sat_tuneBootRestoreTried = false;   // the window is read from flash once per boot
static bool     _sat_tuneSim         = false;        // settings.sat.bSimulation when the tuner started
static volatile bool _sat_tuneManualPending = false;  // set from any task (REST, MQTT), applied by satCurveTuneService() on the loop task
// TASK-3518: set while the tuner is off (self-tune or SAT off). Off means off: nothing of the tuner runs, the step history is
// not read or written. When the tuner starts again the settled count starts over, like the window, so a confidence from before
// the pause (perhaps for a coefficient changed meanwhile) never comes back. Robert, 2026-12-17.
static bool _sat_tuneWasOff = false;
// TASK-3508: step history (diagnostics only). Loop task only. Kept across a tuner restart and a manual change (it is history); its file
// is written on a step or a manual change, never in simulation. Simulated steps live in RAM only and go when simulation ends.
static SatTuneHist _sat_tuneHist;
static int8_t   _sat_tuneHistFor = -1;   // what the RAM history holds: -1 not loaded, 0 real steps (from flash), 1 simulated steps

// Hour length in ms. Outside simulation the hour is always 3600 s.
static uint32_t satTuneHourMs()
{
  uint32_t s = settings.sat.bSimulation ? _sat_tuneHourS : 3600UL;
  if (s < 60UL) s = 60UL;
  if (s > 3600UL) s = 3600UL;
  return s * 1000UL;
}

// Simulation-only bench hook (sim event tune_hour): hour length in seconds, 60..3600; 0 or more restores 3600.
// The tuner restarts with an empty window so hours of different lengths never mix.
void satCurveTuneSetHourS(uint32_t s)
{
  if (s == 0 || s > 3600UL) s = 3600UL;
  if (s < 60UL) s = 60UL;
  _sat_tuneHourS = s;
  _sat_tuneRunning = false;
}

// The window is discarded: the file goes too. Simulation never touches the file (its days are not real).
static void satTuneForgetFile()
{
  if (!settings.sat.bSimulation) satTuneFileRemove();
}

// Write the window after the daily decision (at most once a day). An empty window has no file.
static void satTuneSaveWindow()
{
  if (settings.sat.bSimulation) return;
  if (_sat_tune.winDays == 0) { satTuneFileRemove(); return; }
  SatTextBufLock lk;   // ADR-260: 1.25 KB, off the loop task stack
  if (!lk.buf) { SATDebugTln(F("SATTUNER save skipped: text buffer in use")); return; }
  satTuneFormat(_sat_tune, settings.sat.fHeatingCurveCoeff, lk.buf, SAT_CT_FILE_BUF);
  satTuneFileWrite(lk.buf);
}

// TASK-3508: (re)load the step history from flash; an absent or invalid file gives an empty history. In simulation the RAM
// history starts empty, so simulated steps never mix with real ones.
static void satTuneHistLoad()
{
  satTuneHistClear(_sat_tuneHist);
  _sat_tuneHistFor = settings.sat.bSimulation ? 1 : 0;
  if (settings.sat.bSimulation) return;
  SatTextBufLock lk;
  if (!lk.buf) { _sat_tuneHistFor = -1; return; }   // buffer in use: try again on the next pass
  if (!satTuneHistFileRead(lk.buf, SAT_CT_HIST_BUF)) return;
  if (!satTuneHistParse(lk.buf, _sat_tuneHist)) SATDebugTln(F("SATTUNES history file invalid, starting empty"));
}

static void satTuneHistSave()
{
  if (settings.sat.bSimulation) return;
  SatTextBufLock lk;
  if (!lk.buf) return;   // the next step or manual change writes the file again
  satTuneHistFormat(_sat_tuneHist, lk.buf, SAT_CT_HIST_BUF);
  satTuneHistFileWrite(lk.buf);
}

// Once per boot, when the tuner first starts outside simulation: take the window back from flash if it belongs to the
// current coefficient; otherwise the file is stale and goes.
static void satTuneRestoreWindow()
{
  SatTextBufLock lk;   // ADR-260: 1.25 KB, off the loop task stack
  if (!lk.buf) { SATDebugTln(F("SATTUNER restore skipped: text buffer in use")); return; }
  if (!satTuneFileRead(lk.buf, SAT_CT_FILE_BUF)) return;
  const uint8_t days = satTuneParse(lk.buf, _sat_tune, settings.sat.fHeatingCurveCoeff);
  SATDebugTf(PSTR("SATTUNER restored=%u coeff=%.2f\r\n"), (unsigned)days, (double)settings.sat.fHeatingCurveCoeff);
  if (days == 0) satTuneFileRemove();
}

// Tick paths that return early from the control loop (boiler fault, summer simmer, valves closed, OT link, restart
// hold, MQTT fallback, safety): SAT is not controlling, the hour does not count (ADR-205 decision 2, "for the whole hour").
static bool _sat_tuneGatesPassed = false;   // set by satControlLoopRun() once it is past its gates, read by satControlLoop()
static void satCurveTuneNoteNotControlling()
{
  if (_sat_tuneRunning) satTuneMarkReason(_sat_tune, SATT_NOT_CONTROLLING);
}

// A coefficient change that did not come from the tuner (REST, MQTT, UI, settings load): empties the window, the hour does not count.
void satCurveTuneNoteManualChange()
{
  if (_sat_tuneApplying) return;   // the tuner's own write (loop task)
  _sat_tuneManualPending = true;
}

static void satTuneCoeffStr(char* out, size_t n, float c)
{
  const float tenths = c * 10.0f;
  if (fabsf(tenths - floorf(tenths + 0.5f)) < 0.005f) snprintf_P(out, n, PSTR("%.1f"), (double)c);
  else                                                snprintf_P(out, n, PSTR("%.2f"), (double)c);
}

// Hand the tuner's new coefficient to the settings path: the same updateSetting() a manual change uses, so the range
// clamp, the debounced settings.ini write and the MQTT publish happen as for a manual change. Called only on a change.
static void satTuneApplyCoeff(float newCoeff)
{
  char buf[12];
  snprintf_P(buf, sizeof(buf), PSTR("%.2f"), (double)newCoeff);
  _sat_tuneApplying = true;
  updateSetting("SATcoefficient", buf);
  _sat_tuneApplying = false;
}

static void satTuneMeanStr(char* out, size_t n, bool have, float v)
{
  if (have) snprintf_P(out, n, PSTR("%.2f"), (double)v); else strlcpy(out, "na", n);
}

static const char* satTuneSayName(int8_t s)
{
  return s > 0 ? PSTR("higher") : (s < 0 ? PSTR("lower") : PSTR("hold"));
}

static void satTuneLogHour(const SatTuneHourOut& h)
{
  char m[12], wm[12], fm[12];
  satTuneMeanStr(m, sizeof(m), h.haveMean, h.mean);
  satTuneMeanStr(wm, sizeof(wm), h.phHaveMean[SATP_WARMUP], h.phMean[SATP_WARMUP]);
  satTuneMeanStr(fm, sizeof(fm), h.phHaveMean[SATP_FLOATING], h.phMean[SATP_FLOATING]);
  // TASK-1551 (Sergeant D entry 205, Q-1527e C): for a heat pump the record also carries the ticks spent in SAT PWM, so a
  // field test shows the curve signal of PWM hours; the tuner ignores those hours as before. Gas and hybrid unchanged.
  if (settings.sat.iHeatingSource == SAT_SRC_HEAT_PUMP)
    SATDebugTf(PSTR("SATTUNEH hour=%lu mean=%s ticks=%lu counted=%d reason=%s wmean=%s wticks=%lu fmean=%s fticks=%lu pwm=%lu\r\n"),
               (unsigned long)h.hour, m, (unsigned long)h.ticks, (int)h.counted, satTuneReasonName(h.reason),
               wm, (unsigned long)h.phTicks[SATP_WARMUP], fm, (unsigned long)h.phTicks[SATP_FLOATING], (unsigned long)h.pwmTicks);
  else
    SATDebugTf(PSTR("SATTUNEH hour=%lu mean=%s ticks=%lu counted=%d reason=%s wmean=%s wticks=%lu fmean=%s fticks=%lu\r\n"),
               (unsigned long)h.hour, m, (unsigned long)h.ticks, (int)h.counted, satTuneReasonName(h.reason),
               wm, (unsigned long)h.phTicks[SATP_WARMUP], fm, (unsigned long)h.phTicks[SATP_FLOATING]);
}

static void satTuneLogDay(const SatTuneDayOut& d)
{
  char m[12], wm[12], fm[12];
  satTuneMeanStr(m, sizeof(m), d.haveMean3, d.mean3);
  satTuneMeanStr(wm, sizeof(wm), d.phHaveMean3[SATP_WARMUP], d.phMean3[SATP_WARMUP]);
  satTuneMeanStr(fm, sizeof(fm), d.phHaveMean3[SATP_FLOATING], d.phMean3[SATP_FLOATING]);
  SATDebugTf(PSTR("SATTUNED day=%lu clean=%u counted=%d days_in_window=%u mean3=%s decision=%s reason=%s"
                  " wmean3=%s wticks3=%lu wsay=%s fmean3=%s fticks3=%lu fsay=%s fvote=%d\r\n"),
             (unsigned long)d.day, (unsigned)d.clean, (int)d.counted, (unsigned)d.daysInWindow, m,
             d.decision > 0 ? PSTR("raise") : (d.decision < 0 ? PSTR("lower") : PSTR("hold")), d.reason,
             wm, (unsigned long)d.phTicks3[SATP_WARMUP], satTuneSayName(d.phSay[SATP_WARMUP]),
             fm, (unsigned long)d.phTicks3[SATP_FLOATING], satTuneSayName(d.phSay[SATP_FLOATING]), (int)d.floatVotes);
  if (!d.clockPath) return;
  // ADR-320 P14: the clock path adds E, the median of each day-part (n night, m morning, a afternoon, e evening), the step and the
  // counted hours since the last step to every decision of its own
  char pm[SAT_CT_PARTS][12];
  for (uint8_t q = 0; q < SAT_CT_PARTS; q++) satTuneMeanStr(pm[q], sizeof(pm[q]), d.partHave[q] && d.partHours >= SAT_CT_MIN_HOURS, d.partMedian[q]);
  SATDebugTf(PSTR("SATTUNEP day=%lu reason=%s e=%+.2f pn=%s pm=%s pa=%s pe=%s hours=%u parts=%u step=%+.2f since=%u\r\n"),
             (unsigned long)d.day, d.reason, (double)d.offsetE, pm[0], pm[1], pm[2], pm[3], (unsigned)d.partHours, (unsigned)d.partsUsed,
             (double)d.step, (unsigned)d.since);
}

// Close one tuner hour: hourly record, and at the end of the day the daily record and, on a decision, the change.
static void satTuneRollHour(uint32_t startAgoMs)
{
  SatTuneHourOut h;
  const uint32_t intervalMs = (settings.sat.iControlInterval > 0 ? (uint32_t)settings.sat.iControlInterval : 1UL) * 1000UL;
  uint32_t minTicks = (uint32_t)ceilf((float)satTuneHourMs() / (float)intervalMs * SAT_CT_MIN_TICK_FRACTION);
  if (minTicks < 1) minTicks = 1;
  // TASK-1932 (entry 343, Q-340a B): the clean share is against the expected ticks (120 at 30 s, so 108 clean)
  uint32_t expected = satTuneHourMs() / intervalMs;
  if (expected < 1) expected = 1;
  satTuneCloseHour(_sat_tune, h, minTicks, expected);
  satTuneLogHour(h);
  if (!h.dayComplete) return;
  const float oldCoeff = settings.sat.fHeatingCurveCoeff;
  // ADR-320 P3/P15: the day-part is the local clock at the START of the hour (SAT_CT_PART_AT_START 0: its midpoint); simulation (hours of another length) and a clock that
  // is not set give no day-part, and the window decides on the legacy path
  uint8_t localHour = 0;
  const uint32_t partAgoMs = SAT_CT_PART_AT_START ? startAgoMs : startAgoMs - satTuneHourMs() / 2;   // age of the instant the day-part is read at
  _sat_tune.curPart = (!settings.sat.bSimulation && satTuneLocalHourOfStart(partAgoMs, localHour)) ? satTunePartOfHour(localHour)
                                                                                                    : (uint8_t)SAT_CT_PART_NONE;
  SatTuneDayOut d;
  satTuneCloseDay(_sat_tune, oldCoeff, intervalMs, d);
  satTuneLogDay(d);
  _sat_tune.haveLast = true; _sat_tune.lastDay = d.day; _sat_tune.lastDecision = d.decision; _sat_tune.lastReason = d.reason;   // TASK-1881
  // TASK-1889 (ADR-260): a decision block is one hour, so this runs hourly; write the file only when the window changed
  // (a counted hour entered it), not on every hour.
  if (d.decision == 0) {
    if (d.counted) satTuneSaveWindow();
    if (d.counted && d.reason && strcmp_P(d.reason, PSTR("inside_band")) == 0) {   // TASK-3518: diagnostics only
      satTuneHistNoteBandHour(_sat_tuneHist);
      float st = 0.0f, sb = 0.0f;
      const float conf = satTuneConfidence(_sat_tuneHist, st, sb);
      SATDebugTf(PSTR("SATTUNEC band_hours=%u settled=%.2f stable=%.2f confidence=%.2f\r\n"), (unsigned)_sat_tuneHist.bandHours,
                 (double)st, (double)sb, (double)conf);
      if (_sat_tuneHist.bandHours % 6u == 0u) satTuneHistSave();   // flash: at most every 6 counted hours, plus every step
    }
    return;
  }
  satTuneApplyCoeff(d.newCoeff);   // the one settings.ini write: only here, only on a change
  satTuneSaveWindow();
  // TASK-3508: diagnostics only, after the decision and its write
  satTuneHistAdd(_sat_tuneHist, satTuneNowEpoch(), oldCoeff, settings.sat.fHeatingCurveCoeff);
  satTuneHistSave();
  SATDebugTf(PSTR("SATTUNES old=%.2f new=%.2f step=%+.2f run=%d steps=%u flips=%u\r\n"), (double)oldCoeff,
             (double)settings.sat.fHeatingCurveCoeff, (double)(settings.sat.fHeatingCurveCoeff - oldCoeff), (int)_sat_tuneHist.run,
             (unsigned)_sat_tuneHist.steps, (unsigned)_sat_tuneHist.flips);
  char o[8], n[8];   // the coefficient is 0.1..5.0 (SAT_CT_COEFF_MIN/MAX): "5.00" at most; 7 keeps the narration line in its buffer
  satTuneCoeffStr(o, sizeof(o), oldCoeff);
  satTuneCoeffStr(n, sizeof(n), settings.sat.fHeatingCurveCoeff);
  SATDebugTf(PSTR("SATTUNE old=%s new=%s mean3=%.2f wmean3=%.2f fmean3=%.2f\r\n"), o, n, (double)d.mean3,
             (double)d.phMean3[SATP_WARMUP], (double)d.phMean3[SATP_FLOATING]);
  satNarratef_P(PSTR("Heating curve self-tune: coefficient %s -> %s (window warm-up %+.2f C and floating %+.2f C, both %s the curve)"),
                o, n, (double)d.phMean3[SATP_WARMUP], (double)d.phMean3[SATP_FLOATING], d.decision > 0 ? PSTR("above") : PSTR("below"));
}

// Called every pass of satControlLoopRun(), before any early return. Starts, stops and rolls the tuner clock.
static void satCurveTuneService(uint32_t nowMs)
{
  const bool want = settings.sat.bCurveSelfTune && satIsEnabled();
  if (!want) {                                        // off, or SAT off: nothing is evaluated, the coefficient stays
    if (_sat_tuneRunning) satTuneForgetFile();        // the window is gone, so is its file
    _sat_tuneRunning = false; _sat_tuneManualPending = false;
    _sat_tuneWasOff = true;                           // TASK-3518: the step history is not touched while off
    return;
  }
  // TASK-3508: the step history is loaded once per boot and again on every simulation switch, so simulated steps never mix with real ones
  if (_sat_tuneHistFor != (settings.sat.bSimulation ? 1 : 0)) satTuneHistLoad();
  if (_sat_tuneRunning && settings.sat.bSimulation != _sat_tuneSim) {   // simulated days never feed a real decision (and the reverse)
    _sat_tuneRunning = false;
    satTuneForgetFile();                              // no-op when entering simulation; leaving it drops the pre-simulation file
  }
  if (!_sat_tuneRunning && !satTextBufFree()) return;   // TASK-3741: the start reads the window file once per boot; without the buffer start on the next pass
  if (!_sat_tuneRunning) {                            // (re)start with an empty window
    satTuneReset(_sat_tune);
    _sat_tuneManualPending = false;
    _sat_tuneRunning = true;
    _sat_tuneSim = settings.sat.bSimulation;
    _sat_tuneHourStartMs = nowMs;
    if (_sat_tuneWasOff) {                            // TASK-3518: back from off: the settled count starts over, like the window
      _sat_tuneWasOff = false;
      if (_sat_tuneHist.run != 0 || _sat_tuneHist.bandHours != 0) { satTuneHistBreak(_sat_tuneHist); satTuneHistSave(); }
    }
    if (!_sat_tuneBootRestoreTried && !_sat_tuneSim) { _sat_tuneBootRestoreTried = true; satTuneRestoreWindow(); }
  }
  if (_sat_tuneManualPending) {                       // a manual coefficient change: this hour does not count, window and day counters empty
    _sat_tuneManualPending = false;
    satTuneNoteCoeffChange(_sat_tune, true);
    satTuneForgetFile();
    if (_sat_tuneHist.run != 0 || _sat_tuneHist.bandHours != 0) { satTuneHistBreak(_sat_tuneHist); satTuneHistSave(); }   // TASK-3508/3518: a manual change ends the run and the settled count
  }
  if (!state.sat.bActive || state.sat.bSafetyTripped) satTuneMarkReason(_sat_tune, SATT_NOT_SAT);
  const uint32_t hourMs = satTuneHourMs();
  uint8_t guard = 0;
  while ((uint32_t)(nowMs - _sat_tuneHourStartMs) >= hourMs) {
    if (++guard > 30) { _sat_tuneHourStartMs = nowMs; break; }   // a very long stall: resync, do not replay the hours
    const uint32_t startAgoMs = nowMs - _sat_tuneHourStartMs;   // age of the hour that closes now, at its start
    _sat_tuneHourStartMs += hourMs;
    satTuneRollHour(startAgoMs);
  }
}

// One control tick (normal or hot water) for the current hour.
static void satCurveTuneNoteTick(const SatTuneTickIn& in)
{
  if (!_sat_tuneRunning) return;
  SatTuneTickIn t = in;
  t.pwmGas = (satGetEffectiveHeatingSource() == SAT_SRC_GAS_BOILER);   // ADR-231 d1: the configured source, AUTO = gas (entry 323)
  // TASK-3575: a hot-water tick has no target (0) and must not look like a change of it
  if (t.satActive && !t.dhw) t.settling = satTuneSettling(_sat_tune, t.target, t.error, t.nowMs, satTuneHourMs());
  satTuneAddTick(_sat_tune, t);
}

// TASK-1881: the tuner state REST and MQTT show. Loop task only (it reads _sat_tune); satControlLoop() copies it into state.sat.
static void satCurveTuneGetProgress(SatTuneProgress& p)
{
  p.running      = _sat_tuneRunning;
  p.days         = _sat_tuneRunning ? _sat_tune.winDays : 0;
  p.haveLast     = _sat_tuneRunning && _sat_tune.haveLast;
  p.lastDay      = p.haveLast ? _sat_tune.lastDay : 0;
  p.lastDecision = p.haveLast ? _sat_tune.lastDecision : 0;
  strlcpy_P(p.lastReason, p.haveLast && _sat_tune.lastReason ? _sat_tune.lastReason : PSTR("none"), sizeof(p.lastReason));
  for (uint8_t r = 0; r < SATT_COUNT; r++) p.exclHours[r] = _sat_tuneRunning ? _sat_tune.exclHours[r] : 0;
  p.hist = _sat_tuneHist;     // TASK-3508: shown also while the tuner is off (it is history)
}
// --- satCurveTune glue end

// TASK-3984: the one-time reset of the slope (readSettings()): the window and the step history on flash go, so the self-tune starts from
// nothing. A tuner that already runs empties its window too and loads the history again, which is then empty.
void satCurveTuneForgetStored()
{
  satTuneFileRemove();
  if (LittleFS.exists(FPSTR(SAT_CT_HIST_FILE))) LittleFS.remove(FPSTR(SAT_CT_HIST_FILE));
  _sat_tuneHistFor = -1;
  _sat_tuneManualPending = true;
}

// ADR-320 P3: local hour (0-23) of the instant agoMs ago (the start, or the midpoint, of the tuner hour that closes now). False while the clock is not set.
static bool satTuneLocalHourOfStart(uint32_t agoMs, uint8_t& hour)
{
  if (!isNTPtimeSet()) return false;
  const int64_t ts = (int64_t)time(nullptr);
  if (ts < 1577836800LL) return false;   // before 2020: the clock is not set
  uint8_t minute = 0;
  satLocalClock(ts - (int64_t)(agoMs / 1000UL), hour, minute);   // TASK-3694: the time zone of the settings, was UTC
  return true;
}

// Scenario-event injector (TASK-797 / plan §12 F2). Called from the REST
// handler. Returns false on unknown event or when simulation is inactive.
// value/durationS are pre-parsed; durationS<=0 falls back to a default window.
bool satSimInjectEvent(const char* event, float value, int32_t durationS)
{
  if (!settings.sat.bSimulation || !event) return false;
  const uint32_t now = millis();
  const uint32_t durMs = (durationS > 0 ? (uint32_t)durationS : 600U) * 1000UL;  // default 10 min

  if (strcasecmp_P(event, PSTR("window_open")) == 0) {
    // value = loss multiplier (default 3x); clamp to a sane band.
    float m = (value > 0.0f) ? value : 3.0f;
    if (m < 1.0f) m = 1.0f;
    if (m > 20.0f) m = 20.0f;
    state.sat.fSimWindowLossMult = m;
    state.sat.iSimWindowExpiryMs = now + durMs;
    if (state.sat.iSimWindowExpiryMs == 0) state.sat.iSimWindowExpiryMs = 1;  // avoid the 0 sentinel
    SATDebugTf(PSTR("SAT SIM: window_open x%.1f for %lds\r\n"), m, (long)(durMs / 1000UL));
    satNarratef_P(PSTR("Scenario: window-open x%.1f for %lds"), m, (long)(durMs/1000UL));
    return true;
  }
  if (strcasecmp_P(event, PSTR("solar_gain")) == 0) {
    // value = additive warming °C/min (default 0.5); clamp.
    float g = (value != 0.0f) ? value : 0.5f;
    if (g < 0.0f) g = 0.0f;
    if (g > 5.0f) g = 5.0f;
    state.sat.fSimSolarGainC = g;
    state.sat.iSimSolarExpiryMs = now + durMs;
    if (state.sat.iSimSolarExpiryMs == 0) state.sat.iSimSolarExpiryMs = 1;
    SATDebugTf(PSTR("SAT SIM: solar_gain %.2fC/min for %lds\r\n"), g, (long)(durMs / 1000UL));
    satNarratef_P(PSTR("Scenario: solar gain %.2fC/min for %lds"), g, (long)(durMs/1000UL));
    return true;
  }
  if (strcasecmp_P(event, PSTR("sensor_noise")) == 0) {
    // value = ± noise amplitude °C on flow/return reads (default 0.5); clamp.
    // value 0 with an explicit event turns noise OFF immediately.
    float a = (value != 0.0f) ? value : 0.5f;
    if (a < 0.0f) a = 0.0f;
    if (a > 5.0f) a = 5.0f;
    state.sat.fSimNoiseAmplitudeC = a;
    if (a == 0.0f) {
      state.sat.iSimNoiseExpiryMs = 0;  // off
      SATDebugTln(F("SAT SIM: sensor_noise off"));
    } else {
      state.sat.iSimNoiseExpiryMs = now + durMs;
      if (state.sat.iSimNoiseExpiryMs == 0) state.sat.iSimNoiseExpiryMs = 1;
      SATDebugTf(PSTR("SAT SIM: sensor_noise +/-%.2fC for %lds\r\n"), a, (long)(durMs / 1000UL));
      satNarratef_P(PSTR("Scenario: sensor noise +/-%.2fC for %lds"), a, (long)(durMs/1000UL));
    }
    return true;
  }
  if (strcasecmp_P(event, PSTR("sensor_dropout")) == 0) {
    // TASK-799 F4 (2b): drop the room sensor for duration_s — satGetRoomTemp
    // returns NAN, exercising the ghost-Tr / fallback path. value 0 = cancel.
    if (value == 0.0f && durationS == 0) {
      state.sat.iSimDropoutExpiryMs = 0;
      SATDebugTln(F("SAT SIM: sensor_dropout off"));
    } else {
      state.sat.iSimDropoutExpiryMs = now + durMs;
      if (state.sat.iSimDropoutExpiryMs == 0) state.sat.iSimDropoutExpiryMs = 1;
      SATDebugTf(PSTR("SAT SIM: sensor_dropout for %lds\r\n"), (long)(durMs / 1000UL));
    }
    return true;
  }
  if (strcasecmp_P(event, PSTR("tune_hour")) == 0) {
    // TASK-1525 bench hook, runtime only: value = heating curve self-tune hour length in seconds (60..3600;
    // 0 or more restores 3600). Restarts the tuner with an empty window. Outside simulation the hour is 3600 s.
    satCurveTuneSetHourS((uint32_t)(value > 0.0f ? value : 0.0f));
    SATDebugTf(PSTR("SAT SIM: tune_hour %lu s\r\n"), (unsigned long)(value > 0.0f ? value : 0.0f));
    return true;
  }
  if (strcasecmp_P(event, PSTR("dhw_demand")) == 0) {
    // TASK-800 F5: trigger a DHW draw for duration_s (default 2 min). Forces
    // DHW-active in satControlLoop (flame-steal, CH suppressed) so the cycle
    // classifier sees DHW/MIXED. value 0 + no duration cancels an active draw.
    if (value == 0.0f && durationS == 0) {
      state.sat.iSimDhwExpiryMs = 0;
      SATDebugTln(F("SAT SIM: dhw_demand off"));
    } else {
      uint32_t d = (durationS > 0 ? (uint32_t)durationS * 1000UL : SAT_SIM_DHW_DRAW_MS);
      state.sat.iSimDhwExpiryMs = now + d;
      if (state.sat.iSimDhwExpiryMs == 0) state.sat.iSimDhwExpiryMs = 1;
      SATDebugTf(PSTR("SAT SIM: dhw_demand for %lds\r\n"), (long)(d / 1000UL));
      satNarrate_P(PSTR("Scenario: DHW draw simulated"));
    }
    return true;
  }
  // pressure_drop deferred (SATpressure coupling); pv_surplus already has its
  // own /api/v2/sat/pvsurplus endpoint. Unknown event -> false.
  return false;
}

//=====================================================================
//=== Thermal Drop Learning (Task #21) ===
//=====================================================================
static void satUpdateThermalLearning()
{
  if (!satIsEnabled()) return;

  uint32_t now = millis();
  bool flame = satIsFlameOn();
  float roomTemp = satGetRoomTemp();
  float outsideTemp = satGetOutsideTemp();
  bool roomValid = (roomTemp > -10.0f && roomTemp < 50.0f);
  bool outdoorValid = (outsideTemp > -40.0f && outsideTemp < 50.0f);

  // Always track last known good room temp for fallback estimation
  if (roomValid) {
    state.sat.fLastKnownRoom = roomTemp;
    state.sat.iLastKnownRoomMs = now;
  }

  // Initialize EMA from persisted coefficient on first call
  static bool _thermal_initialized = false;
  if (!_thermal_initialized) {
    _thermal_coeffEma = settings.sat.fThermalCoeff;
    _thermal_initialized = true;
  }

  // TASK-1869: a SAT simulation run learns on the simulated house only. Its coefficient is never saved (below), and the
  // real model is kept on entry and put back when the simulation ends, so a sim run leaves no trace in the real one.
  static bool     s_thermalSim     = false;
  static float    s_realCoeffEma   = 0.0f;
  static uint32_t s_realLearnMs    = 0;
  static bool     s_realModelValid = false;
  static bool     s_simRangeLogged = false;   // TASK-1891: the out-of-range note, once per simulation run
  if (settings.sat.bSimulation != s_thermalSim) {
    s_simRangeLogged = false;
    if (settings.sat.bSimulation) {
      s_realCoeffEma = _thermal_coeffEma; s_realLearnMs = _thermal_totalLearnMs; s_realModelValid = state.sat.bThermalModelValid;
    } else {
      _thermal_coeffEma = s_realCoeffEma; _thermal_totalLearnMs = s_realLearnMs; state.sat.bThermalModelValid = s_realModelValid;
    }
    s_thermalSim = settings.sat.bSimulation;
    _thermal_learning = false;   // a decay period never spans the switch
  }

  // TASK-2010: learn only while SAT controls the boiler (the previous pass got past every gate); otherwise the decay
  // period ends, so it never spans a stretch where the flame state was not known.
  if (!_thermal_lastPassControlled) {
    if (_thermal_learning) SATDebugTf(PSTR("SAT thermal: learning paused, SAT is not controlling the boiler\r\n"));
    _thermal_learning = false;
    return;
  }

  // Learning: only when flame is OFF, room temp valid, outdoor temp valid
  // AC#6: Learning only runs when SAT has valid room temp AND outside temp simultaneously
  if (!flame && roomValid && outdoorValid && !settings.sat.bFireplaceMode) {   // a stove heating the room would corrupt the learned coefficient (TASK-1374)
    float delta = roomTemp - outsideTemp;
    if (delta < SAT_THERMAL_MIN_DELTA) {
      // Indoor-outdoor delta too small for meaningful measurement
      _thermal_learning = false;
      return;
    }

    if (!_thermal_learning) {
      // Flame just turned off (or first valid reading) -- start learning period
      _thermal_learning = true;
      _thermal_prevRoom = roomTemp;
      _thermal_prevMs = now;
      return;
    }

    // AC#1: Track temperature drop rate during heating-off periods
    uint32_t elapsed = now - _thermal_prevMs;
    if (elapsed >= SAT_THERMAL_SAMPLE_MS) {
      float dtHours = (float)elapsed / 3600000.0f;
      float roomDrop = _thermal_prevRoom - roomTemp;

      // Only learn from actual temperature drops (building cooling down)
      if (roomDrop >= SAT_THERMAL_MIN_DROP) {
        float dropPerHour = roomDrop / dtHours;
        float sample = dropPerHour / delta;

        // Sanity check the sample
        if (sample >= SAT_THERMAL_COEFF_MIN && sample <= SAT_THERMAL_COEFF_MAX) {
          // AC#2: EMA update of thermal coefficient
          _thermal_coeffEma = SAT_THERMAL_EMA_ALPHA * sample + (1.0f - SAT_THERMAL_EMA_ALPHA) * _thermal_coeffEma;
          state.sat.fThermalDropRate = sample;

          // Track learning duration for validity (AC#7)
          _thermal_totalLearnMs += elapsed;
          if (_thermal_totalLearnMs >= SAT_THERMAL_VALID_MS) {
            state.sat.bThermalModelValid = true;
          }

          // AC#11: Save to settings periodically (every hour); never from a simulation run (TASK-1869)
          if (!settings.sat.bSimulation && (now - _thermal_lastSaveMs) >= SAT_THERMAL_SAVE_MS) {
            settings.sat.fThermalCoeff = _thermal_coeffEma;
            char coeffBuf[12];
            dtostrf(_thermal_coeffEma, 1, 4, coeffBuf);
            updateSetting("SATthermalcoeff", coeffBuf);
            _thermal_lastSaveMs = now;
            SATDebugTf(PSTR("SAT thermal: coeff updated %.4f\r\n"), _thermal_coeffEma);
          }
        } else if (settings.sat.bSimulation && sample > SAT_THERMAL_COEFF_MAX && !s_simRangeLogged) {
          // TASK-1891 (Robert's choice B): the fast sim house cools at 6 x satsimcoolrate per K per hour, so with the
          // default 0.1 every sample is 0.6, above the 0.3 limit, and thermal learning never runs. Say so once per run.
          // The value is the measured sample. The line must fit SAT_NARRATE_BUF (tests/test_sat_narrate_fits.py).
          s_simRangeLogged = true;
          satNarratef_P(PSTR("Sim: thermal learning skips samples (measured %.2f > %.2f); "
                             "test with satsimcoolrate 0.016 + satsimheatrate 0.08"),
                        (double)sample, (double)SAT_THERMAL_COEFF_MAX);
        }
      }

      _thermal_prevRoom = roomTemp;
      _thermal_prevMs = now;
    }
  } else {
    // Flame on or invalid readings -- stop learning
    _thermal_learning = false;
  }
}

// AC#3: Estimate room temperature during fallback when no valid sensor data
static float satEstimateRoomTemp(float outsideTemp)
{
  uint32_t now = millis();
  if (state.sat.iLastKnownRoomMs == 0) return 0.0f;  // No data at all

  float hoursElapsed = (float)(now - state.sat.iLastKnownRoomMs) / 3600000.0f;
  float lastRoom = state.sat.fLastKnownRoom;
  float coeff = _thermal_coeffEma;

  // estimated = lastKnown - coeff * (lastKnown - outdoor) * hoursElapsed
  float estimated = lastRoom - coeff * (lastRoom - outsideTemp) * hoursElapsed;

  // Clamp to reasonable range
  if (estimated < SAT_THERMAL_EST_MIN) estimated = SAT_THERMAL_EST_MIN;
  if (estimated > SAT_THERMAL_EST_MAX) estimated = SAT_THERMAL_EST_MAX;

  state.sat.fEstimatedRoom = estimated;
  return estimated;
}

//=====================================================================
//=== Solar Gain Compensation (Task #23) ===
//=====================================================================
static float    _solar_prevRoomTemp   = 0.0f;
static uint32_t _solar_prevMs         = 0;
static float    _solar_riseRateEma    = 0.0f;
static uint32_t _solar_conditionMs    = 0;  // How long condition has persisted
static bool     _solar_wasActive      = false; // Track previous state for hysteresis

static void satUpdateSolarGain()
{
  if (!settings.sat.bSolarGainEnable) {
    state.sat.bSolarGainActive = false;
    state.sat.fIndoorRiseRate = 0.0f;
    _solar_conditionMs = 0;
    _solar_wasActive = false;
    return;
  }

  float roomTemp = satGetRoomTemp();
  uint32_t now = millis();

  // TASK-521: NaN room temp means no valid source -- skip rate calc to avoid corrupting EMA.
  // TASK-1364: an out-of-range reading (a sensor fault such as 85 or -127) is skipped the same way.
  if (!satRoomTempUsable(roomTemp)) {   // fireplace mode: a stove heating the room is no solar gain (TASK-1374)
    state.sat.fIndoorRiseRate = _solar_riseRateEma;
    return;
  }

  // Calculate rise rate (EMA smoothed), minimum 30s between samples
  if (_solar_prevMs > 0 && (now - _solar_prevMs) > 30000UL) {
    float dtHours = (float)(now - _solar_prevMs) / 3600000.0f;
    float rawRate = (roomTemp - _solar_prevRoomTemp) / dtHours;
    _solar_riseRateEma = 0.3f * rawRate + 0.7f * _solar_riseRateEma;
    _solar_prevRoomTemp = roomTemp;
    _solar_prevMs = now;
  } else if (_solar_prevMs == 0) {
    _solar_prevRoomTemp = roomTemp;
    _solar_prevMs = now;
  }

  state.sat.fIndoorRiseRate = _solar_riseRateEma;

  // Sun elevation gate. Without a valid sun elevation solar gain is off and any hold is cleared, as in
  // thermo-nova (solar_gain.py:56-58; TASK-1408, maintainer override 2026-10-26). "Valid" means received
  // and not older than 1 hour. The rise-rate average above keeps updating either way.
  if (state.sat.bSunElevationValid && (now - state.sat.iSunElevLastMs) > 3600000UL) {
    state.sat.bSunElevationValid = false;
    SATDebugTln(F("SAT: sun elevation data stale, solar gain off"));
  }
  if (!state.sat.bSunElevationValid || state.sat.fSunElevation < settings.sat.fSolarMinElevation) {
    // No sun data, or the sun is too low: no solar gain regardless of rise rate
    state.sat.bSolarGainActive = false;
    _solar_wasActive = false;
    _solar_conditionMs = 0;
    return;
  }

  // Detect solar gain condition: rising fast + low boiler output + at least one valve open.
  // Python solar_gain.py ANDs valves_open into the detection; bValvesOpen defaults true when no
  // TRV data is available, so this only suppresses detection when valves are known to be closed.
  bool risingFast = (_solar_riseRateEma > settings.sat.fSolarMinRiseRate);
  // Low boiler output (TASK-3455, entry 673; Alexwijn/SAT 5.1.0 solar_gain.py:101-109): the flame is off, or the flame is
  // on and a reported modulation (MsgID 17) is 20 % or less. RelModLevel starts at 0.0, so a boiler that never reported
  // one must not count as 0 %: with the flame on, an unknown modulation is not low.
  const bool  simulated = settings.sat.bSimulation;   // satIsFlameOn() is then the simulated flame: take its modulation too
  const bool  modulationKnown = simulated || getMsgLastUpdated(OT_RelModLevel) != 0;
  const float modulation = simulated ? (float)state.sat.iSimModulation : OTcurrentSystemState.RelModLevel;
  bool lowModulation = !satIsFlameOn() || (modulationKnown && modulation <= 20.0f);
  bool valvesOpen = state.sat.bValvesOpen;

  if (!_solar_wasActive) {
    // Not yet active: require sustained rising + low boiler output + valves open for 10 min
    if (risingFast && lowModulation && valvesOpen) {
      if (_solar_conditionMs == 0) _solar_conditionMs = now;
      if ((now - _solar_conditionMs) > 600000UL) { // 10 min sustained
        state.sat.bSolarGainActive = true;
        _solar_wasActive = true;
        _solar_conditionMs = 0;
        SATDebugTln(F("SAT: solar gain detected"));
      }
    } else {
      _solar_conditionMs = 0;
    }
  } else {
    // Currently active: require rise rate below threshold for 10 min to clear
    if (!risingFast) {
      if (_solar_conditionMs == 0) _solar_conditionMs = now;
      if ((now - _solar_conditionMs) > 600000UL) { // 10 min below threshold
        state.sat.bSolarGainActive = false;
        _solar_wasActive = false;
        _solar_conditionMs = 0;
        SATDebugTln(F("SAT: solar gain cleared"));
      }
    } else {
      _solar_conditionMs = 0; // Still rising, stay active
    }
  }
}

//=====================================================================
//=== Summer Simmer (Task #24) ===
//=====================================================================
static uint32_t _summer_lastCheckMs = 0;
static const uint32_t SUMMER_CHECK_INTERVAL_MS = 300000UL; // Check every 5 min

static void satUpdateSummerSimmer()
{
  if (!settings.sat.bSummerSimmer) {
    state.sat.bSummerActive = false;
    state.sat.fSummerHoursAbove = 0.0f;
    _summer_lastCheckMs = 0;
    return;
  }

  uint32_t now = millis();
  if (_summer_lastCheckMs == 0) {
    _summer_lastCheckMs = now;
    return;
  }
  if ((now - _summer_lastCheckMs) < SUMMER_CHECK_INTERVAL_MS) return;

  float dtHours = (float)(now - _summer_lastCheckMs) / 3600000.0f;
  _summer_lastCheckMs = now;

  float outsideTemp = satGetOutsideTemp();
  float hysteresis = 2.0f; // Re-enable threshold is threshold - 2C

  if (!state.sat.bSummerActive) {
    // Not yet in summer mode: accumulate time above threshold
    if (outsideTemp >= settings.sat.fSummerThreshold) {
      state.sat.fSummerHoursAbove += dtHours;
      if (state.sat.fSummerHoursAbove >= (float)settings.sat.iSummerMinHours) {
        state.sat.bSummerActive = true;
        SATDebugTf(PSTR("SAT: summer simmer activated (outdoor=%.1f >= %.1f for %.1fh)\r\n"),
                outsideTemp, settings.sat.fSummerThreshold, state.sat.fSummerHoursAbove);
      }
    } else {
      // Below threshold: reset accumulator
      state.sat.fSummerHoursAbove = 0.0f;
    }
  } else {
    // Currently in summer mode: decay when temp drops below threshold - hysteresis
    if (outsideTemp < (settings.sat.fSummerThreshold - hysteresis)) {
      state.sat.fSummerHoursAbove -= dtHours;
      if (state.sat.fSummerHoursAbove <= 0.0f) {
        state.sat.fSummerHoursAbove = 0.0f;
        state.sat.bSummerActive = false;
        SATDebugTf(PSTR("SAT: summer simmer deactivated (outdoor=%.1f < %.1f)\r\n"),
                outsideTemp, settings.sat.fSummerThreshold - hysteresis);
      }
    } else {
      // Still warm enough: keep hours at max so deactivation requires sustained cold
      if (state.sat.fSummerHoursAbove < (float)settings.sat.iSummerMinHours)
        state.sat.fSummerHoursAbove = (float)settings.sat.iSummerMinHours;
    }
  }
}

// MQTT-loss takeover (Task #19, opt-in since TASK-1345). Lives in state only: it sets
// state.sat.bFallbackActive and never writes settings.sat.bEnabled, so a settings save during an
// outage cannot persist it. Returns true when the control loop must stop for this tick.
bool satMqttFallbackStep()
{
  // --- Fallback detection (Task #19): SAT takes over when external control is lost
  const bool mqttLost = settings.mqtt.bEnable &&
                        state.mqtt.iLastConnectedMs > 0 &&
                        !state.mqtt.bConnected &&
                        (millis() - state.mqtt.iLastConnectedMs > 300000UL); // 5 min MQTT loss
  // iLastConnectedMs == 0 means never connected (fresh boot or MQTT not configured): not a loss.
  if (state.mqtt.bConnected) state.sat.bFallbackSuppressed = false;   // a user switch-off holds for the rest of the outage only
  if (settings.sat.bMqttFallback && !settings.sat.bEnabled && !state.sat.bFallbackActive && !satConfirmBlocksTakeover() &&
      !state.sat.bFallbackSuppressed && mqttLost) {
    state.sat.bFallbackActive = true;
    state.sat.eFallbackReason = SAT_FB_MQTT_LOST;
    DebugTln(F("SAT FALLBACK: MQTT lost >5min, SAT takes over"));
  }
  // Lift when MQTT is back or switched off, the opt-in was switched off, the user enabled SAT
  // themselves, or the user switched SAT off during the takeover (bFallbackSuppressed).
  if (state.sat.bFallbackActive &&
      (state.mqtt.bConnected || !settings.mqtt.bEnable || !settings.sat.bMqttFallback ||
       settings.sat.bEnabled || state.sat.bFallbackSuppressed)) {
    state.sat.bFallbackActive = false;
    state.sat.eFallbackReason = SAT_FB_NONE;
    DebugTln(F("SAT FALLBACK: lifted"));
    if (!settings.sat.bEnabled) {
      satDisable();
      return true;
    }
  }
  return false;
  // --- end fallback detection
}

//=====================================================================
//=== PID inputs shared by the 60 s PID step and the control tick (TASK-1368) ===
//=====================================================================
// TASK-894 (George): EMA low-pass on the RAW room sensor before it drives control.
// Tames sensor jitter (e.g. BLE +-0.05 C) at the SOURCE so the controller sees a
// smooth signal and the PID D-term stops swinging on a stable temperature. The PID
// core is left untouched (George: "leave the pid untouched, add a filter to the raw
// sensor"); this keeps it byte-identical to pid.py, which is fed an already-smoothed
// HA sensor entity. Time-based EMA (tau ~45 s) so it is robust to variable control
// cadence and self-heals after a source gap (large dt -> alpha ~1 -> snaps to raw).
// The PID step and the control tick both call it: the filter advances by the time since its last
// call, so a second call in the same pass changes nothing and the value is never filtered twice.
// sat/room_temp MQTT still publishes the raw satGetRoomTemp() reading.
static float satRoomFiltered(float rawRoomTemp)
{
  static const float SAT_ROOM_FILTER_TAU_S = 45.0f;   // room temp is slow; ~45 s constant
  static float    _roomFiltered     = 0.0f;
  static uint32_t _roomFilterLastMs = 0;
  static bool     _roomFilterSeeded = false;
  uint32_t nowF = millis();
  if (!_roomFilterSeeded) {
    _roomFiltered = rawRoomTemp;          // seed from first valid reading (no ramp-from-zero)
    _roomFilterLastMs = nowF;
    _roomFilterSeeded = true;
  } else {
    float dtF = (float)(nowF - _roomFilterLastMs) / 1000.0f;
    _roomFilterLastMs = nowF;
    if (dtF > 0.0f) {
      float alphaF = dtF / (SAT_ROOM_FILTER_TAU_S + dtF);
      _roomFiltered += alphaF * (rawRoomTemp - _roomFiltered);
    }
  }
  return _roomFiltered;                   // the controller uses the smoothed value
}

// Target the PID regulates to: setpoint + PV boost (set by the control tick).
static float satEffectiveTarget()
{
  float effectiveTarget = settings.sat.fTargetTemp;
  if (state.sat.bPvBoostActive)
    effectiveTarget += state.sat.fPvBoostAppliedC;
  return effectiveTarget;
}

static float satOutsideTempOrDefault(float outsideTemp)
{
  if (outsideTemp < -40.0f || outsideTemp > 50.0f) return 10.0f;  // Safe fallback
  return outsideTemp;
}

// Inputs of one PID step: filtered room temperature, effective target and heating curve. Returns false when there is
// no valid room temperature (entries 38, 46); the curve is filled in then too. Called by satPidService(). The deadband
// widening during room-temperature estimation is gone (entry 76, TASK-1417).
bool satPidGatherInputs(float* room, float* target, float* curve)
{
  float rawRoom = satGetRoomTemp();
  const bool valid = satRoomTempUsable(rawRoom);
  *room = valid ? satRoomFiltered(rawRoom) : rawRoom;
  *target = satEffectiveTarget();
  *curve = satCalcHeatingCurve(*target, satOutsideTempOrDefault(satGetOutsideTemp()));
  return valid;
}

//=====================================================================
//=== Main Control Loop (called from doBackgroundTasks) ===
//=====================================================================
// TASK-1376 (Sergeant D entries 33, 53, 69, 121, 150; thermo-nova number.py:72-74 is its only SW sender): while SAT is
// enabled and DHW control is on with a valid setpoint, SW=<int> goes out at once when the DHW setpoint changes (REST,
// MQTT or the web UI) and once after a restart, after satRestartStep() has let SAT act. It runs every pass, not on the
// control tick, and not at the start of a hot-water draw.
static bool satSwCurrent();               // TASK-1541: SAT's SW= is on the boiler (defined with the hand-back)
static void satSwNoteBeforeSend(float boilerValue);
static void satDhwSetpointSync()
{
  const float sp = settings.sat.fDhwSetpoint;
  if (!settings.sat.bDhwEnabled || sp < (float)SAT_DHW_SETPOINT_MIN || sp > (float)SAT_DHW_SETPOINT_MAX) {
    _sat_swSentValid = false;   // switching DHW control on again sends the setpoint once more
    return;
  }
  if (!hasOTCommandInterface()) return;
  if (_sat_swSentValid && satSwCurrent() && (int)sp == _sat_lastSentSW) return;   // after a hand-back (TASK-1541) it goes out again
  char swCmd[16];
  snprintf_P(swCmd, sizeof(swCmd), PSTR("SW=%d"), (int)sp);
  satSwNoteBeforeSend(OTcurrentSystemState.TdhwSet);      // TASK-1541: remember the boiler value before SAT's first SW=
  addCommandToQueue(swCmd, strlen(swCmd), false, 0, true);
  _sat_lastSentSW = (int)sp;
  _sat_swSentValid = true;
  SATDebugTf(PSTR("SAT: DHW setpoint, sent %s\r\n"), swCmd);
}

// TASK-1284: every return path of the pass (enabled, disabled, tripped, fallback lift) ends in
// the one core-state publish, on the loop task.
static void satControlLoopRun();
void satControlLoop()
{
  satWsEventDrain();              // TASK-1337: SAT lines posted from any task, sent here (loop task)
  satPresetPersistIfChanged();    // TASK-1487: preset state file, written on the loop task
  satPowerIdleStep();             // TASK-3736: before the run, so the tick that takes control again starts from zero
  satSyncBoilerLimitsFromId15(state.sat.iId15Boiler, millis());   // TASK-3784: also while SAT is off
  _thermal_lastPassControlled = _sat_tuneGatesPassed;   // TASK-2010: the previous pass's gate result, read by this pass's thermal learning
  _sat_tuneGatesPassed = false;
  satControlLoopRun();
  satFrostGuardService();          // TASK-3021: also while SAT is off
#ifdef OTGW_CONN_PROBE
  OTGW_CONN_PROBE(CPROBE_SAT_RUN);   // TASK-1757 AC3 diagnostics (MQTTstuff.h); absent in host test harnesses
#endif
  satPublishCoreState();
  satPublishClimateBridge();   // TASK-1979 / ADR-248: also while SAT is off
#ifdef OTGW_CONN_PROBE
  OTGW_CONN_PROBE(CPROBE_SAT_CORE);  // TASK-1757 AC3: the first pass after a connect publishes the whole core set
#endif
  if (!_sat_tuneGatesPassed || satFrostLifts()) satCurveTuneNoteNotControlling();   // TASK-1525: a gate held SAT back this pass, or the frost guard heats (TASK-3780): the tuner hour does not count
  satCurveTuneGetProgress(state.sat.tuneProgress);   // TASK-1881: REST (state snapshot) and MQTT read this copy
}

// Hot-water tick: MM= to the maximum for the whole draw (Sergeant D entry 220, Q-1539a B; entry 21; thermo-nova
// relative_modulation_state is HOT_WATER, so _compute_relative_modulation_value() takes the maximum, heating_control.py:
// 136-137, :517-524). It is the value of a tick that does not regulate: satComputeMM() with pwmMode false, so the heat pump
// and Geminox rules of entry 21 apply as outside PWM. It goes through satSendMM(): on change, repaired every 60 s, Immergas TP
// included. Nothing else is sent in the draw: no CS/CH tick values and no 30 s repeat (entry 221), while the 30 s PIC CS keepalive
// keeps running (entry 232). After the draw the next tick sends its own MM= (0 in PWM), which differs from the maximum.
static void satSendMMDuringDhw() {
  const uint8_t src = satGetEffectiveHeatingSource();
  satSendMM(satComputeMM(false, src == SAT_SRC_HEAT_PUMP, src == SAT_SRC_HEAT_PUMP || src == SAT_SRC_HYBRID,
                         settings.sat.iMaxRelModulation, satGetManufacturerQuirks()));
}

// TASK-1952: when a SAT simulation run ends, the PID state and the heating-curve recommendation in RAM are the ones
// the run learned on the simulated room. The files were not written during the run (TASK-1900), so they hold the real
// state: reload both the way a boot does (satPidReset() then satLoadPidState(), which warm-starts the integral and raw
// derivative; satHCRLoadState() and a recomputed recommendation). Also right for a unit that booted with simulation on.
// RAM cost 0, against a 5.7 KB stash of the HCR intra-day ring. Runs every pass, before every early return.
// --- satSimEndRestore begin
static void satSimEndRestore()
{
  static bool s_wasSim = false;
  if (settings.sat.bSimulation == s_wasSim) return;
  if (!settings.sat.bSimulation && !satTextBufFree()) return;   // TASK-3741: satHCRLoadState() needs it; try again on the next pass, or simulated data stays in RAM
  s_wasSim = settings.sat.bSimulation;
  if (s_wasSim) return;   // entering a run: nothing to keep, the files stay untouched
  satPidReset();
  satLoadPidState();
  satHCRLoadState();
  satHeatingCurveRecommendation();
  SATDebugTln(F("SAT: simulation ended, real PID state and heating-curve data reloaded"));
}
// --- satSimEndRestore end

// TASK-1882: diagnostic events, no control action (Robert A, DM 1570699094622470167; the "high heat" definition is the
// coordinator's under Robert's delegation, 2026-11-15). Called once per control tick, after the tick has decided its CS,
// MM and CH; it only sets state.sat flags and logs. A tick that returned early (hot water, boiler fault, valves closed,
// SAT not in charge) does not reach it: a gap of more than 1.5 tick intervals since the previous call restarts both
// timers, so a stale start time never fires when the tick resumes.
//   no ignition: CH asked (PWM ON phase, or CS above the cold cutoff) for 180 s (thermo-nova HEATER_STARTUP_TIMEFRAME,
//                entry 80) with the flow below CS and no flame. Flow at or above CS is a boiler that rightly stays off.
//   heating failure: SAT at the maximum (requested setpoint clamped, or PWM at its maximum duty) for 15 min with a valid
//                room temperature all along, and the room rose < 0.5 C over those 15 min (VTherm, const.py:540-544).
// --- satDiagEvents begin
// struct SatDiagIn: SATtypes.h (the Arduino prototype of satDiagEventsStep needs it above the .ino code)
static constexpr uint32_t SAT_NO_IGNITION_MS     = 180000UL;
static constexpr uint32_t SAT_HF_WINDOW_MS       = 900000UL;
static constexpr float    SAT_HF_MIN_RISE_C      = 0.5f;
static uint32_t _sat_diagLastMs = 0, _sat_hfSinceMs = 0;
// no ignition: CH-asked time without a flame, added up over PWM ON phases (an OFF phase pauses it, it does not reset it);
// only a flame, a flow above CS or a SAT switch-off resets it (review of TASK-1882: a reset on every PWM OFF phase made
// the flag flap once per cycle and could miss the event when the ON phase lasted about 180 s)
static uint32_t _sat_noIgnAskedMs = 0, _sat_noIgnLastAskMs = 0;
static float    _sat_hfRoomStart = 0.0f;

// A SAT switch-off or hand-back ends both events, as it ends the OpenTherm-loss and outside-missing states
// (satDisable(), the disabled path of the control tick): otherwise a retained sat/no_ignition = true and the HA problem
// sensor stayed set while SAT was off (review of TASK-1882).
static void satDiagEventsReset()
{
  _sat_diagLastMs = 0; _sat_hfSinceMs = 0; _sat_noIgnAskedMs = 0; _sat_noIgnLastAskMs = 0;
  if (state.sat.bNoIgnition) {
    state.sat.bNoIgnition = false;
    DebugTln(F("SATEVENT no_ignition=0 reason=sat_off"));
  }
  if (state.sat.bHeatingFailure) {
    state.sat.bHeatingFailure = false;
    DebugTln(F("SATEVENT heating_failure=0 reason=sat_off"));
  }
}

static void satDiagEventsStep(const SatDiagIn& in)
{
  const bool gap = _sat_diagLastMs != 0 && (in.now - _sat_diagLastMs) > in.intervalMs + in.intervalMs / 2;
  _sat_diagLastMs = in.now;
  if (gap) _sat_hfSinceMs = 0;

  // no ignition
  if (in.flame || in.flowAboveCs) {
    _sat_noIgnAskedMs = 0; _sat_noIgnLastAskMs = 0;
    if (state.sat.bNoIgnition) {
      state.sat.bNoIgnition = false;
      DebugTf(PSTR("SATEVENT no_ignition=0 reason=%s\r\n"), in.flame ? "flame" : "flow_above_cs");
    }
  } else if (!in.chAsked) {
    _sat_noIgnLastAskMs = 0;                       // a PWM OFF phase or no demand: pause, keep the asked time
  } else {
    if (_sat_noIgnLastAskMs != 0 && (in.now - _sat_noIgnLastAskMs) <= in.intervalMs + in.intervalMs / 2) {
      _sat_noIgnAskedMs += in.now - _sat_noIgnLastAskMs;   // a tick after a hole adds nothing
    }
    _sat_noIgnLastAskMs = in.now;
    if (!state.sat.bNoIgnition && _sat_noIgnAskedMs >= SAT_NO_IGNITION_MS) {
      state.sat.bNoIgnition = true;
      state.sat.iNoIgnitionEvents++;
      DebugTf(PSTR("SATEVENT no_ignition=1 asked_s=%lu cs=%.1f duty=%.2f\r\n"),
              (unsigned long)(_sat_noIgnAskedMs / 1000UL), (double)in.cs, (double)in.duty);
      satNarratef_P(PSTR("No ignition: CH asked for %lu s with CS %.1f, no flame"),
                    (unsigned long)(_sat_noIgnAskedMs / 1000UL), (double)in.cs);
    }
  }

  // heating failure: back-to-back 15 min windows while SAT stays at the maximum
  // TASK-3298, entry 510 (Q-3112b A): a flag already raised stays until the next 15 min result through a band pause. In a pause the PID keeps
  // running and its request can fall below the maximum (atMax false); this clear then sat before the bandOff return below and lifted the flag
  // and the entry-358 self-tune exclusion (ti.diagEvent, SATcontrol.ino:8965 at TASK-3298). The window restarts either way; only the clear waits for the
  // pause to end. Outside a pause nothing changes.
  if (!in.atMax || !in.roomValid) {
    _sat_hfSinceMs = 0;
    if (state.sat.bHeatingFailure && !in.bandOff) {
      state.sat.bHeatingFailure = false;
      DebugTf(PSTR("SATEVENT heating_failure=0 reason=%s\r\n"), in.atMax ? "room_invalid" : "below_max");
    }
    return;
  }
  // Q-428a (maintainer entry 501, option A): the 15 min do not run through a tolerance-band pause (the band holds CH off). It restarts the window, so the room
  // rise never includes the cooling of a pause and a band pause is silent. A PWM OFF phase is not a band pause: it keeps counting. A flag
  // already set stays until the next full window gives its result. A failure that starts inside a pause is flagged 15 min after CH is asked again.
  if (in.bandOff) { _sat_hfSinceMs = 0; return; }
  if (_sat_hfSinceMs == 0) { _sat_hfSinceMs = in.now; _sat_hfRoomStart = in.room; return; }
  if ((in.now - _sat_hfSinceMs) < SAT_HF_WINDOW_MS) return;
  const float rise = in.room - _sat_hfRoomStart;
  state.sat.fHfRoomStart = _sat_hfRoomStart;
  state.sat.fHfRoomEnd   = in.room;
  const bool fail = rise < SAT_HF_MIN_RISE_C;
  DebugTf(PSTR("SATEVENT heating_failure=%d room_start=%.2f room_end=%.2f rise=%.2f window_s=%lu cs=%.1f max=%.1f duty=%.2f\r\n"),
          fail ? 1 : 0, (double)_sat_hfRoomStart, (double)in.room, (double)rise,
          (unsigned long)((in.now - _sat_hfSinceMs) / 1000UL), (double)in.cs, (double)in.maxSetpoint, (double)in.duty);
  if (fail && !state.sat.bHeatingFailure) {
    state.sat.iHfEvents++;
    satNarratef_P(PSTR("Heating failure? 15 min at the maximum and the room rose only %.2f C"), (double)rise);
  }
  state.sat.bHeatingFailure = fail;
  _sat_hfSinceMs = in.now; _sat_hfRoomStart = in.room;   // next window
}
// --- satDiagEvents end

static void satControlLoopRun()
{
  satApplyControlStateReset();    // TASK-1414: a reset requested from any task (REST, MQTT, SAT itself) is applied here, once
  satCurveTuneService(millis());  // TASK-1525: starts, stops and rolls the self-tune clock; before every early return
  satSimEndRestore();             // TASK-1952: the real learned state comes back when a simulation run ends
  // TASK-1574 (commit-on-success): before the enabled gate and every other early return, so a dropped hand-back is repeated
  // also while SAT is switched off (satDisable() then has no later pass of its own).
  satRetryRelease();
  // Deferred PID state restore (Task #222): satLoadPidState() is called at initSAT()
  // but NTP may not yet be synced at that point, so the restore is skipped there.
  // Retry here once after NTP becomes available so freshness can be verified.
  static bool _pidStateRestoreAttempted = false;
  if (!_pidStateRestoreAttempted && isNTPtimeSet()) {
    _pidStateRestoreAttempted = true;
    satRestartNotePidLoad(satLoadPidState());   // TASK-1482: satRestartStep() decides the boot on this result
  }

  // TASK-795 §4.2: drain the boiler-detected edge flag in cooperative context.
  // Runs the heavy writeSettings() teardown here, not in the RX edge hook. Also
  // a defensive backstop: re-checks presence each loop in case the edge hook was
  // missed (e.g. a frame type not routed through it).
  satConsumeBoilerDetected();
  if (settings.sat.bSimulation && satBoilerHardwarePresent()) satOnBoilerDetected();

  // TASK-565: detect OT-bus offline->online edge and reset the last-sent
  // cache so a recovering boiler immediately receives the current SAT state
  // (CS/MM/CH and TC) instead of waiting for the staleness window to expire.
  bool otOnline = state.otBus.bOnline;
  if (otOnline && !_sat_prevOTOnline) {
    satResetCmdCache();
  }
  _sat_prevOTOnline = otOnline;

  if (satMqttFallbackStep()) return;

  // Early bail when SAT is disabled or a flash update is in progress.
  // Simulation and thermal-learning are SAT-internal (their consumers all
  // live in SAT code paths) and only run past this gate. PERF-L2 2026-04-18.
  if (!satIsEnabled() || isFlashing()) {
    if (state.sat.bActive) {
      satDisable();
    } else if (!satIsEnabled() && !isFlashing()) {
      satRestoreLeftover();                // TASK-1541: a restore still pending from before a reboot with SAT off
    }
    _sat_otLinkBaseMs = millis();          // TASK-1365: a flash or a switch-off is not OpenTherm silence
    _sat_swSentValid = false;              // TASK-1376: SAT sends the DHW setpoint again when it is back
    if (!satIsEnabled()) state.sat.bOtLinkLost = false;
    if (!satIsEnabled()) state.sat.bOutsideTempMissing = false;   // TASK-1390: a switch-off ends the outside-missing state
    if (!satIsEnabled()) state.sat.bFlowTempMissing = false;      // ADR-333: and the flow-missing state
    if (!satIsEnabled()) state.sat.bConfirmWait = state.sat.bConfirmHandedBack = false;   // ADR-439: and the wait
    if (!satIsEnabled()) state.sat.bCsNotDeliveredSeen = false;   // TASK-3945: a switch-off from the web task can cross the delivery watch, which then marks once more
    if (!satIsEnabled()) _sat_outsideRoomCleared = false;         // TASK-3781: cleared again when SAT is switched on
    if (!satIsEnabled()) satDiagEventsReset();                   // TASK-1882: and both diagnostic events
    _sat_flameOffSeen = false;             // TASK-1942: a flame already burning when SAT comes back is no CH start
    return;
  }

  if (satConfirmStep()) return;            // ADR-439: before the return of a safety trip, the period runs on during a trip

  // TASK-1339: topics the outbox gate skipped go out between control ticks. Publish only
  // (satPublishMQTT() sends nothing to the boiler), so it sits before the trip and OT-loss
  // returns: a unit that lost its boiler still finishes the first full publish after boot.
  if (_sat_publishRetryPending && DUE(timerSATPublishRetry)) satPublishMQTT();

  // --- Simulation update (Task #37): model thermal behavior before PID ---
  satUpdateSimulation();
  // --- Thermal drop learning (Task #21): learn building thermal decay rate ---
  satUpdateThermalLearning();

  // If safety tripped, stay disabled until explicitly re-enabled
  if (state.sat.bSafetyTripped) _sat_otLinkBaseMs = millis();   // TASK-1365: a trip is a stop, not OpenTherm silence
  if (state.sat.bSafetyTripped) return;

  // TASK-1365: no boiler reply for 30 s -> one hand-back, then nothing to the boiler until a reply
  // returns. Placed before every SAT sender below (boot CS=0, PIC keepalive, PWM refresh, control tick).
  if (_sat_followNarrPending) {   // TASK-1521: set by satAdoptThermostatSetpoint() under the OT lock
    _sat_followNarrPending = false;
    satNarratef_P(PSTR("Target %.1f taken over from the thermostat (follow thermostat)"), settings.sat.fTargetTemp);
  }
  if (state.sat.bFollowAutoNarrPending) {   // TASK-3340 AC4: set by the SATenabled setter, which runs on another task
    state.sat.bFollowAutoNarrPending = false;
    satNarrate_P(PSTR("Follow thermostat switched on once: a thermostat is connected at this SAT start"));
  }
  if (satBootSilenceStep()) return;   // entry 388: no SAT command in the first 60 s after a boot (TASK-1866/1874)
  satClearOutsideRoomSetpointStep();  // TASK-3781
  satGatedEchoStep();                 // TASK-3129: the settings echo does not wait for the gates below (publish only, once)
  if (satOtLinkStep()) return;

  // TASK-1482 / TASK-1390: restart and outside-temperature gates (entries 121, 126, 129, 56, 57).
  if (satRestartStep()) return;
  _sat_tuneGatesPassed = true;   // TASK-1525: every gate above (disabled, flashing, MQTT fallback, safety, OT link, restart) let SAT control this pass
  satMaxTSetSendStep();   // TASK-1373: SH= on a change of the user MaxTSet and once after a restart
  satMiStep();            // TASK-1371: MI=500 once, PIC boards only
  satPushAgainStep();     // TASK-3777: TC= once more when the thermostat was lost and is back
  satPm25PollStep();      // TASK-1653: PM=25 when the thermostat does not read the flow temperature, PIC boards only
  satPm28PollStep();      // TASK-1759 part C (entry 296): PM=28 when no valid return temperature came for 30 s, PIC boards only
  satPwmSaveStep();       // TASK-1482, entry 121

  // Live boiler DHW-active bit (the control tick reads it later), read on every pass: a draw shorter than one tick still marks its
  // flame (entries 105, 106) and still arms the 300 s guard, counted from the pass that sees the bit drop (entry 108, TASK-1429).
  const bool dhwBitNow = (settings.sat.bSimulation && state.sat.iSimDhwExpiryMs != 0) || (OTcurrentSystemState.SlaveStatus & 0x04) != 0;
  if (dhwBitNow) satFlameRequestBreak();   // TASK-3440: a draw sends no CH command; seen on every pass, also between ticks
  satCycleNoteDhwBit(dhwBitNow, millis());

  // Flame edge detection — always process, independent of timer
  bool currentFlame = satIsFlameOn();
  if (!currentFlame) _sat_flameOffSeen = true;   // TASK-1942
  if (currentFlame != _sat_prevFlameState) {
    if (!currentFlame) state.sat.bModSuppressed = false;   // the suppression is a flame-on phase; the next tick sets it again (entry 267)
    satCycleOnFlameChange(currentFlame);
    satNoReturnFloodOnFlameEdge(currentFlame, dhwBitNow);   // TASK-1371: CH ignition of a boiler without a return temperature
    _sat_prevFlameState = currentFlame;
    if (currentFlame && !dhwBitNow && _sat_flameOffSeen) {   // TASK-1924 Part 2, 1942
      const uint32_t n = millis();
      _sat_chFlameOnMs = n ? n : 1;
    }
    else if (!currentFlame)         _sat_chFlameOnMs = 0;
  }
  satPwmPhaseSample(currentFlame && !dhwBitNow, millis());   // TASK-1880 telemetry: CH flame time of the open PWM ON phase

  // Sample cycle data frequently (every loop call)
  satCycleSample();

  // Update rolling 4-hour + 24-hour window statistics once per minute (Task #227, TASK-891.4)
  if (DUE(timerSAT4hStats)) {
    satGetWindow4hStats();
    satGetWindow24hStats();
  }

  // Keep the PIC's CS override alive between control ticks (TASK-1236)
  satPicCSKeepalive();

  // Does that CS reach the boiler: MsgID 1 frames to or from the boiler (TASK-3601, GH 709)
  satCsDeliveryWatch();

  // Start-up flood for a boiler without a return temperature, first suppression delay after a CH ignition (TASK-1371)
  satNoReturnFloodStep();

  // Refresh the PWM suppression CS between control ticks (TASK-1268)
  satPwmSuppressionRefresh();

  // Recompute the continuous CS every 5 s while the flame is on (TASK-1924 Part 2, entries 337, 338, 344, 346)
  satContinuousClampRefresh();

  // Repeat an unchanged CS every 30 s and retry a dropped one (TASK-1924, entries 334, 335)
  satCmdResend();

  // The PID steps on its own 60 s timer plus a start-up step (TASK-1368, entries 42, 111; thermo-nova
  // climate.py:712-716), whatever the control tick does: it sits before every return of the tick (hot
  // water, boiler fault, summer simmer, valves closed). It is reached only while SAT
  // is enabled (an MQTT takeover counts: satIsEnabled() is true then), not tripped, not flashing, with a live
  // OpenTherm link: the returns above end SAT's control (satDisable() resets the PID), so the PID has nothing to regulate.
  satPidService(millis());

  satDhwSetpointSync();   // TASK-1376: SW= on a DHW setpoint change and once after a restart, between the control ticks

  // Main control loop on timer
  if (!DUE(timerSATControl)) return;
  // One time for the whole tick, read once here: the sustained switches and the DHW guard all use it. The timer
  // skips missed ticks (initSAT() and settingStuff.ino call CHANGE_INTERVAL_SEC without a type, so the type is
  // SKIP_MISSED_TICKS), so two ticks are never closer than one interval, and a sustained timer fires on the first
  // tick at least its length after the first qualifying tick (Sergeant D entries 86 Q46 B, 95 Q46b, 109).
  _sat_tickMs = millis();

  if (!state.sat.bActive) satColdCutNoteApplied();   // ADR-350: boot, SAT start and every resume; a cold request on this tick acts at once (entry 688)
  state.sat.bActive = true;
  if (state.sat.eControlMode == SAT_MODE_OFF) {
    state.sat.eControlMode = SAT_MODE_CONTINUOUS;
    satCycleSkipAutoSwitch();   // back from satDisable() (switch-off, trip, fallback lift, a hand-back in continuous): no stale overshoot start (firmware choice, TASK-1367)
    _sat_tolDemand = true;      // TASK-1887: the band starts with demand on (entry 83: a real setpoint on the first tick)
    _sat_tolBandOff = false;
    _sat_tolErr = NAN;
  }

  // --- DHW detection (Task #3): skip CH control when DHW is active ---
  // TASK-800 F5: under simulation, a synthetic DHW draw (F2 dhw_demand event or
  // the light schedule, both managed in satUpdateSimulation) forces DHW-active
  // so CH is suppressed (flame-steal) and the cycle classifier sees DHW/MIXED.
  if (settings.sat.bSimulation && state.sat.iSimDhwExpiryMs != 0) {
    state.sat.bDhwActive = true;
  } else {
    state.sat.bDhwActive = (OTcurrentSystemState.SlaveStatus & 0x04) != 0; // Bit 2 = DHW active
  }
  // --- Power & energy tracking (Task #45): before any early return, so the DHW
  // phase (which returns right below) is counted with the DHW capacity (TASK-1258) ---
  satUpdatePowerEnergy();
  satPersistEnergyIfDue();

  if (state.sat.bDhwActive) {
    // DHW has priority - don't adjust CH setpoint, boiler manages itself.
    // The DHW setpoint goes out as SW= on a change, not here (TASK-1376, entry 150).
    _sat_cmdResendArmed = false;                   // nothing is sent on this tick: no resend of pre-draw values (TASK-1370)
    satColdCutNoteApplied();                       // ADR-350 (entry 686): a draw ends the cold cutoff wait; the first tick after it acts at once
    if (!_sat_prevDhwActive) {
      SATDebugTln(F("SATDHW start"));              // TASK-1521
      satNarrate_P(PSTR("Hot water: heating control paused"));
    }
    // thermo-nova runs pwm.update() on every pass, hot water included (heating_control.py:202-215, pwm.py:117-214): a phase change that
    // falls due during a draw (the ON time or the off time is over) is taken now. TASK-3151.4, ADR-305 decision 8, D4. The schedule
    // only moves the PWM phase; nothing is sent from here (no CS, CH or MM). The request is the one of the last control tick, and
    // only while that tick had heating demand (a restored PWM mode before the first tick has none).
    if (state.sat.eControlMode == SAT_MODE_PWM && _sat_requestedSetpoint > satColdThreshold()) satPwmSchedule(_sat_requestedSetpoint);
    {   // TASK-1525: a hot-water tick returns early below, so the tuner is told here that this hour had hot water
      SatTuneTickIn ti = {};
      ti.satActive = true; ti.dhw = true; ti.error = NAN;   // no phase: a hot-water tick carries no signal
      satCurveTuneNoteTick(ti);
    }
    _sat_prevDhwActive = true;
    SATTickTf(PSTR("SATTICK target=%.1f mode=%d flame=%d flow=%.1f ret=%.1f fc=%c fage=%lu rc=%c rage=%lu rsrc=%s dhw=1\r\n"),   // TASK-1521
               settings.sat.fTargetTemp, (int)state.sat.eControlMode, (int)satIsFlameOn(),
               satGetFlowTemp(), satGetReturnTemp(),   // TASK-1532: the simulated values in SAT simulation
               satFeedClassLetter(satFlowFeedClass()), (unsigned long)satFlowSampleAgeMs(),     // TASK-1412.5
               satFeedClassLetter(satReturnFeedClass()), (unsigned long)satReturnSampleAgeMs(), satReturnSourceText());   // TASK-1590
    // Hot water: refreshes the end of the draw (the 300 s guards, heating_control.py:272-274, :313-315) and
    // clears the overshoot, underheat and saturation starts (:268-270, :313-315; entry 108).
    satCycleNoteDhwTick(_sat_tickMs);
    if (hasOTCommandInterface()) satSendMMDuringDhw();   // MM to the maximum for the draw (entry 220, TASK-1539); CS/CH stay as they were, no resend (entry 221)
    if (hasOTCommandInterface()) _sat_quietHandedBack = false;   // TASK-3807 (entry 656): SAT sent something of its own, so the next hand-back must go out
    satPublishMQTT();   // sat/power carries the DHW-capacity value while DHW runs (TASK-1258)
    return;
  }
  // The branch above returns after running satPwmSchedule() for a PWM mode: the ON clock is millis()-based and a due phase change
  // is taken during the draw, as in thermo-nova, whose pwm.update() has no hot-water pause (pwm.py:154-214; heating_control.py:
  // 202-215). TASK-3151.4, ADR-305 decision 8: entries 95, 103, 132, 158, 211 (freeze, post-draw wait, resume, lapse) are gone.
  if (_sat_prevDhwActive) {
    SATDebugTln(F("SATDHW end"));                  // TASK-1521
    satNarrate_P(PSTR("Hot water done: heating control resumes"));
  }
  _sat_prevDhwActive = false;

  // --- Read inputs (staleness is checked inside these functions) ---
  float roomTemp = satGetRoomTemp();
  float outsideTemp = satGetOutsideTemp();
  float targetTemp = settings.sat.fTargetTemp;

  SATTraceTf(PSTR("SAT loop: room=%.1f target=%.1f mode=%d enabled=%d\r\n"),
             roomTemp, targetTemp, (int)state.sat.eControlMode, (int)satIsEnabled());
  const float rawRoom = roomTemp;   // TASK-1521: unfiltered room temperature for SATTICK

  // TASK-1364 (entries 38, 46): a lost or missing room temperature (NaN or outside -10..50 C)
  // is no fault. SAT keeps heating on the heating curve alone: P, I and D are 0 and the
  // normal pipeline (solar offset, clamps, cold cutoff, PWM, MM, CS/CH) runs as usual.
  // TASK-1374 (entry 49): Fireplace mode takes the same path with a working sensor: roomValid (regulate on it) is false,
  // roomPresent (the sensor works) is not, so room_temp_lost stays about the sensor and the reading keeps its smoothing.
  const bool roomPresent = satRoomTempValid(roomTemp);
  const bool roomValid = roomPresent && !settings.sat.bFireplaceMode;
  state.sat.bRoomTempLost = !roomPresent;
  if (!roomPresent && !_sat_roomLostActive) {
    _sat_roomLostActive = true;
    satNarrate_P(PSTR("Room temperature lost: heating on the heating curve only"));
  } else if (roomPresent && _sat_roomLostActive) {
    _sat_roomLostActive = false;
    satNarrate_P(PSTR("Room temperature back: regulation resumes"));
  }

  // TASK-894 (George): the room sensor goes through the time-based EMA before it drives control (satRoomFiltered()).
  // The PID step calls it too, so both see the same smoothed value. The tick also stamps the new temperature
  // for the PID derivative timer at tick resolution (satPidNoteRoom(), TASK-1195).
  if (roomPresent) {
    roomTemp = satRoomFiltered(roomTemp);
    satPidNoteRoom(roomTemp, _sat_tickMs);
  }

  // TASK-1374 (entry 49): the narration follows the switch, once per change.
  if (settings.sat.bFireplaceMode != _sat_fireplaceActive) {
    _sat_fireplaceActive = settings.sat.bFireplaceMode;
    satNarrate_P(_sat_fireplaceActive ? PSTR("Fireplace mode on: heating on the heating curve only")
                                      : PSTR("Fireplace mode off: regulation resumes"));
  }

  // Task #38 / TASK-3328, ADR-347 / TASK-3386 (entries 606, 623, 641 to 645; release 2.0.0 by entry 625): a boiler fault (MsgID 0 slave status
  // bit 0, and only that bit, entry 645) stops the boiler. Some boilers keep trying to ignite while the fault is present, which wears the gas
  // valve, so SAT sends CS=10, the configured maximum MM and CH=0 while the bit is set: every tick calls the senders, which send a changed value
  // at once and repeat an unchanged CS after about 30 s, MM and CH after about 60 s. When the bit is 0 the normal path below runs, with no
  // debounce (entry 644). The fault is a fourth full heating-off (ADR-347 amends ADR-323): PWM is paused, not ended (entry 642), through the
  // helper of the other three paths; the pause ends in satPwmResumeAfterHeaterOff() at the first pass that reaches the schedule. The hot-water
  // branch above keeps priority (entry 643).
  if (OTcurrentSystemState.SlaveStatus & 0x01) { // Bit 0 = fault indication
    SATDebugTln(F("SAT: boiler fault flag detected, stopping the boiler (CH=0, CS=10)"));
    satCurveTuneNoteNotControlling();   // TASK-1525
    satPwmPauseOnHeaterOff();   // ADR-347, TASK-3386 (entries 641, 642)
    state.sat.bNoHeatAsked = false;   // the fault stop wins over the frost guard (ADR-381 point 6)
    if (hasOTCommandInterface()) {
      satSendCS(10.0f);   // TASK-1370, TASK-1924: called every tick, an unchanged CS goes out again after about 30 s
      satSendMM(settings.sat.iMaxRelModulation);   // ADR-347 Decision 1 (entry 641): the configured maximum, like the other three stops
      satSendCH(0);
      _sat_quietHandedBack = false;   // TASK-3402: SAT sent something of its own, the boot hand-back no longer stands on the bus; the next hand-back (outside temperature, flow) must go out
    }
    _sat_cmdResendArmed = false;   // the sends above arm the resend: disarmed, so the stop values are not repeated after the fault is gone; the tick repeats CS every 30 s
    satCycleSkipAutoSwitch();   // a stopped tick is not a qualifying overshoot sample (firmware choice: no thermo-nova fault skip, TASK-1367)
    return; // Skip the rest of the control loop until the fault clears
  }

  outsideTemp = satOutsideTempOrDefault(outsideTemp);

  // --- Window detection timer check ---
  _satCheckWindowTimer();

  // --- Pressure monitoring ---
  satUpdatePressure();
  satPressureHealthUpdate();  // Task #226: update fBoilerPressure + sPressureStatus

  // --- Solar gain compensation (Task #23) ---
  satSunElevationStep();   // TASK-1410: local sun elevation when no fresh external value
  satUpdateSolarGain();

  // --- Summer simmer (Task #24): skip heating if summer mode active ---
  satUpdateSummerSimmer();
  if (state.sat.bSummerActive && settings.sat.bSummerSimmer) {
    state.sat.fFinalSetpoint = SAT_MIN_SETPOINT;
    state.sat.bNoHeatAsked = true;
    satPwmPauseOnHeaterOff();   // heater OFF like the cold cutoff and valves-closed paths: PWM paused, MM to max (TASK-1362, TASK-3255)
    _sat_lastControlCS = SAT_MIN_SETPOINT;   // the CS sent below is the previous CS (entry 112, TASK-1381)
    satCurveTuneNoteNotControlling();   // TASK-1525
    if (hasOTCommandInterface()) {
      // TASK-1370: sent every tick. Summer-simmer path.
      satSendCS(10.0f);
      satSendMM(settings.sat.iMaxRelModulation);
      satSendCH(0);
    }
    satCycleSkipAutoSwitch();   // summer simmer: no overshoot sample this tick (firmware-only path, TASK-1367)
    satPublishMQTT();   // power/energy keep moving here (DHW in summer), so publish them (TASK-1258)
    return; // Skip rest of control loop
  }

  // --- TRV valve detection (Task #29): skip heating when all valves closed ---
  if (!state.sat.bValvesOpen) {
    state.sat.fFinalSetpoint = SAT_MIN_SETPOINT;
    state.sat.bNoHeatAsked = true;
    satCurveTuneNoteNotControlling();   // TASK-1525
    satPwmPauseOnHeaterOff();   // heater state OFF in thermo-nova too (heating_control.py:69-70); PWM paused (TASK-3255)
    if (hasOTCommandInterface()) {
      // TASK-1370: sent every tick. Valves-closed path.
      satSendCS(10.0f);
      satSendMM(settings.sat.iMaxRelModulation);
      satSendCH(0);
    }
    // No PID output or error statistics this tick; the PID service keeps stepping the held state (entry 111)
    satPublishMQTT();
    return;
  }

  // --- Curve recommendation, daily median sample ---
  // They learn from the room error, so they stand still while the room temperature is lost.
  if (roomValid) {
    satUpdateCurveRecommendation();   // Heating curve recommendation
    satHCRAddSample();                // Task #228: collect intra-day sample
  }

  // --- Modulation reliability (skip if manufacturer doesn't support relative modulation) ---
  if (!(satGetManufacturerQuirks() & SAT_QUIRK_NO_REL_MOD))
    satUpdateModulationReliability();
  else
    state.sat.bModulationReliable = false; // Mark as unreliable so it's not used for decisions

  // --- OT setpoint sync ---
  satCheckSetpointSync();

  // --- Flame status (Task #70) ---
  satUpdateFlameStatus();

  // --- Update boiler status ---
  satUpdateBoilerStatus();

  // --- PV-surplus setpoint boost (TASK-640) ---
  // Run before heating-curve calc so the boost is reflected in this cycle.
  // satUpdatePvBoost() never mutates settings.sat.fTargetTemp; the boost is
  // additive on effectiveTarget only.
  satUpdatePvBoost();

  float effectiveTarget = satEffectiveTarget();

  // --- Calculate heating curve ---
  float curveValue = satCalcHeatingCurve(effectiveTarget, outsideTemp);
  state.sat.fHeatingCurveValue = curveValue;   // published curve = the main curve, also with zones on (TASK-1353)

  // --- Calculate PID output (includes heating curve value) ---
  // The tick only reads the PID: the output is the CURRENT curve + kp(curve) * held error + I + kd(curve) * held raw
  // derivative (thermo-nova pid.output, pid.py:126-132), while the 60 s satPidService() moves the held state (TASK-1368).
  // Without a room temperature there is no error: P, I and D are 0, the setpoint is the curve (entries 38, 46).
  float pidOutput = roomValid ? satPidOutput(curveValue)
                              : satPidCurveOnly(curveValue);
  const float pidRaw = pidOutput;   // TASK-1521: before zones, solar offset and clamps (SATTICK praw)

  // --- Multi-zone (secondary rooms) on the requested setpoint (thermo-nova climate.py:381-389, entry 116) ---
  // Every configured zone (zone count 0-4, extra rooms next to the main room) runs its PID output; satAggregateZoneSetpoint() keeps the
  // primary output, raises it to the zones output and applies the overshoot cap, or does nothing in ECO.
  // A zone without usable inputs counts as no zone, so a setup that pushes no zone data is unchanged.
  {
    uint8_t zoneCount = settings.sat.iZoneCount;
    if (zoneCount > SAT_MAX_ZONES) zoneCount = SAT_MAX_ZONES;
    float zoneOut[SAT_MAX_ZONES];
    float zoneErr[SAT_MAX_ZONES];
    bool  zoneUse[SAT_MAX_ZONES];
    const uint32_t zoneNow = millis();
    for (uint8_t z = 0; z < zoneCount; z++) {
      zoneOut[z] = satZonePidOutput(z, outsideTemp);
      zoneUse[z] = satZoneUsable(satZones[z], zoneNow);
      zoneErr[z] = satPidError(satZones[z].fSetpoint, satZones[z].fRoomTemp);   // area temperature_state.error
    }
    pidOutput = satAggregateZoneSetpoint(pidOutput, zoneOut, zoneErr, zoneUse, zoneCount,
                                         satGetColdSetpoint(),
                                         settings.sat.iHeatingMode == 1);   // 1 = ECO
    // TASK-1887 (entry 378): the band input from the PID's own room (filtered) and target; in COMFORT every usable zone counts too,
    // in ECO (iHeatingMode 1) only the main room.
    _sat_tolErr = satToleranceMaxError(roomValid, satPidError(effectiveTarget, roomTemp), zoneErr, zoneUse, zoneCount,
                                       settings.sat.iHeatingMode == 1);
    // Zone diagnostics run from one extra room (TASK-3102, entry 459); a zone that never received data publishes nothing
    // (inside satPublishZoneDiagnostics), so a single-room install with no extra room adds no retained MQTT traffic (TASK-1440).
    if (settings.sat.iZoneCount > 0) satPublishZoneDiagnostics();
  }

  // --- Solar gain compensation on the requested setpoint (thermo-nova climate.py:391-392) ---
  // The offset lowers the requested setpoint BEFORE the PWM/continuous step, the cold cutoff and the CH
  // rule, so every one of them sees the same value. The hold (heating_control.py:398) and the
  // suppression flow offset (:441) have no solar term. ECO (iHeatingMode 1) takes no solar offset:
  // thermo-nova returns before this step in ECO (climate.py:377-379), Sergeant D entry 118 (Q58 A).
  if (state.sat.bSolarGainActive && settings.sat.bSolarGainEnable && settings.sat.iHeatingMode != 1) {
    pidOutput -= settings.sat.fSolarSetpointOffset;
  }

  // --- Clamp to valid range ---
  // Ceiling: MaxTSet, system/source cap, hard safety ceiling, global cap (satEffectiveMaxSetpoint).
  float maxSetpoint = satEffectiveMaxSetpoint();

  // TASK-1521: narrate the edge into and out of the maximum clamp (the reason a CS stops rising)
  const bool atMax = (pidOutput > maxSetpoint);
  if (atMax != _sat_narrAtMax) {
    _sat_narrAtMax = atMax;
    if (atMax) satNarratef_P(PSTR("Setpoint limited to the maximum %.1f (SAT asked %.1f)"), maxSetpoint, pidOutput);
    else       satNarratef_P(PSTR("Setpoint below the maximum %.1f again"), maxSetpoint);
  }
  if (pidOutput < SAT_MIN_SETPOINT) pidOutput = SAT_MIN_SETPOINT;
  if (pidOutput > maxSetpoint) pidOutput = maxSetpoint;
  _sat_requestedSetpoint = pidOutput;   // thermo-nova requested_setpoint (climate.py:394), read by the 3 s refresh and the MQTT publish
  // Cold cutoff latch, once per tick before any user reads satColdThreshold() (TASK-1547, entry 199).
  _sat_coldCut = satColdCutoffLatched(pidOutput, satGetColdSetpoint(), _sat_coldCut, satGetColdHysteresis());
  // ADR-350 (TASK-3502): a heat pump or a hybrid holds the effects of the cutoff until the flame has burned its minimum; the latch and
  // every other reader of it stay as they are (the PWM schedule below is skipped, satApplyPWM returns the previous CS: entry 682).
  const bool coldCutHeld = satColdCutHoldStep(_sat_coldCut, satColdCutSourceWaits(), pidOutput);
  // TASK-1887 tolerance band (ADR-250): the latch from _sat_tolErr (set above), then the minimum burn, 600 s for a heat pump and 180 s otherwise (entries 275, 376, 650)
  // before a stop takes effect. The stop only clears the CH bit below; CS, PWM and the PID keep running (entries 361, 384).
  {
    const bool tolWas = _sat_tolDemand;
    _sat_tolDemand = satToleranceDemand(_sat_tolDemand, _sat_tolErr);
    // The narration names the value the band decided on: the largest target - room over the deciding rooms (the filtered room,
    // the same value as the PID error, entry 28), so the log can be checked against the band on its own. The lines follow CH
    // itself (off, held, back on), once each per pause, so a room that hovers at target + 0.1 does not repeat them every tick.
    const bool wasBandOff = _sat_tolBandOff;
    bool bandOff = !_sat_tolDemand && !satBandWaitsForMinBurn();
    // Entries 402/403 (minimum 600 s, counted from the moment CH went off): once CH is off for the band it stays
    // off for SAT_TOL_MIN_OFF_MS, also when a room falls far below the target in the meantime.
    const uint32_t tolNowMs = _sat_tickMs;   // the tick clock, read once per tick (TASK-1412.8)
    const uint32_t offForMs = (uint32_t)(tolNowMs - _sat_tolOffSinceMs);
    // Without a usable room temperature the band has no input and never blocks heating (entries 38, 46): no minimum then.
    const bool minHold = wasBandOff && !bandOff && offForMs < SAT_TOL_MIN_OFF_MS && !isnan(_sat_tolErr);
    if (minHold) bandOff = true;
    if (bandOff && !wasBandOff) {
      // The minimum counts from the moment the band turns CH off (entry 403). When CH was already off (boot, the cold cutoff,
      // heater OFF), the band turns nothing off and there is no burn to protect: the minimum counts as already passed
      // (our reading of entry 403, recorded as an interpretation).
      _sat_tolOffSinceMs = satOwnChOn() ? tolNowMs : (uint32_t)(tolNowMs - SAT_TOL_MIN_OFF_MS);
      _sat_tolMinNarrated = false;
      satNarratef_P(PSTR("Heating paused (CH off, PWM stays active): the rooms are at least %.2f above their target (band %.1f)"),
                    -_sat_tolErr, SAT_TOL_HOT_C);
    }
    _sat_tolBandOff = bandOff;
    if (minHold && !_sat_tolMinNarrated) {
      _sat_tolMinNarrated = true;
      satNarratef_P(PSTR("Heating pause minimum %lu s: a room is below target + %.1f, CH stays off %lu s more"),
                    (unsigned long)(SAT_TOL_MIN_OFF_MS / 1000UL), SAT_TOL_COLD_C,
                    (unsigned long)((SAT_TOL_MIN_OFF_MS - offForMs + 999UL) / 1000UL));
    }
    if (wasBandOff && !bandOff)
      satNarratef_P(PSTR("Heating resumes: target - room %.2f, below target + %.1f; CH was off %lu s"), _sat_tolErr, SAT_TOL_COLD_C,
                    (unsigned long)(offForMs / 1000UL));
    satPwmCountOnWhenChAllowed(_sat_tolBandOff);   // entry 398: an ON phase from the stop counts once CH is allowed again
    if (tolWas && !_sat_tolDemand && !_sat_tolBandOff) satNarratef_P(PSTR("Heating pause waits for the %lu s minimum burn"), (unsigned long)(satMinBurnMs() / 1000UL));
  }

  // AC#2: the request reaches the maximum it is clamped to (satEffectiveMaxSetpoint(), TASK-1591, entry 256):
  // use continuous mode instead of PWM, as thermo-nova requested_setpoint >= maximum_setpoint (heating_control.py:203-204).
  if (pidOutput >= maxSetpoint && state.sat.eControlMode == SAT_MODE_PWM) {
    satSetControlMode(SAT_MODE_CONTINUOUS);
    SATDebugTln(F("SAT: PID at the effective max, switching to continuous mode"));
    satNarrate_P(PSTR("Control mode: continuous (demand at the maximum setpoint)"));   // TASK-1521
  }

  // --- Sustained overshoot: continuous -> PWM (Tasks #42/#43) ---
  // Before the mode is applied, as thermo-nova (heating_control.py:206-215, Sergeant D entry 88, Q47 A): on the
  // switch tick satApplyPWM() below sends the first PWM CS. Delegated to satCycleCheckOvershootSwitch() in
  // SATcycles.ino: flow >= requested + settings.sat.fPwmSwitchMargin (default 3.0C), 60 s from the first
  // qualifying tick on the tick time (entries 41, 86, 109), 300 s DHW guard. It is the only way into PWM while the flame burns (TASK-3151.1,
  // entries 517, 519); the end-of-cycle verdict at flame off (satCycleApplyEndOfCycle()) and the restored flag at a restart are the others. Heat pumps enter PWM through
  // this switch like every other source: thermo-nova's _maybe_enable_pwm_on_sustained_overshoot
  // (heating_control.py:262-305) has no heat-pump case (entry 87, Q45 A).
  // Entry 410 (Q-1887c B): the switch only runs while heating is allowed, as thermo-nova skips it when the heater is not ON
  // (heating_control.py:276-278). A tolerance-band pause (CH off, _sat_tolBandOff set above in this tick) is heating not allowed:
  // the switch rule is skipped and its start cleared, so residual heat in a pause
  // (indigo 2026-11-16 16:00:58, flow 67.3 with flame and CH off) cannot switch to PWM.
  if (pidOutput > satColdThreshold() && !_sat_tolBandOff) {
    satCycleCheckOvershootSwitch(pidOutput, _sat_tickMs);
  } else {
    satCycleSkipAutoSwitch();   // requested <= cold setpoint (heating_control.py:280-282) or a band pause clears the start
  }

  // --- PWM schedule, then the PWM -> continuous exits, before the control setpoint ---
  // thermo-nova order (heating_control.py:211-228, Sergeant D entry 134, Q47b A): pwm.update, the underheat and saturation exits
  // (_maybe_disable_pwm_runtime), then the control setpoint of whichever mode is left. So on the tick an exit fires, the continuous
  // setpoint (and CH=1) goes out in that same tick, not one tick later. The schedule runs first: saturation reads this tick's off time.
  // Not while the cold cutoff holds (TASK-1515, entry 260): thermo-nova's heater-OFF branch skips pwm.update (heating_control.py:202-234),
  // so a cold-cutoff tick begins no ON phase and records no start in the sliding-hour ring (satPwmBeginOn; the ring stays, entry 127).
  if (state.sat.eControlMode == SAT_MODE_PWM && !satColdCutActive()) {
    satPwmResumeAfterHeaterOff();   // TASK-3255: heating is on again, the schedule below decides the next ON phase
    if (state.sat.eControlMode == SAT_MODE_PWM) satPwmSchedule(pidOutput);   // TASK-3738: not when the resume changed to continuous
  }

  // --- Sustained underheat and saturation: PWM -> continuous (Tasks #42/#43) ---
  // Delegated to satCycleCheckPwmExits() in SATcycles.ino (180 s underheat, 300 s saturation from the first
  // qualifying tick, entries 86, 95). At or below the cold setpoint the timers reset (heating_control.py:317-319).
  if (pidOutput > satColdThreshold()) {
    satCycleCheckPwmExits(pidOutput, _sat_tickMs);
  } else {
    satCycleResetSustainGuards();
  }

  // --- Apply control mode ---
  // Read after the exits: an exit that fired has left PWM, so the continuous rule computes this tick's CS from the previous CS.
  float finalSetpoint;
  const bool pwmMode = (state.sat.eControlMode == SAT_MODE_PWM);
  bool pwmDrivesSetpoint = false;
  bool pwmOn = false;
  if (pwmMode) {
    finalSetpoint = satApplyPWM(pidOutput, true);   // the schedule ran above
    pwmDrivesSetpoint = satPwmDrivesSetpoint(pidOutput);
    pwmOn = state.sat.bPwmFlameRequested;           // the phase that produced this tick's CS
  } else {
    finalSetpoint = satContinuousSetpoint(pidOutput, _sat_lastControlCS);   // previous CS: read before this tick overwrites it below (TASK-1924)
  }

  // Final clamp (including hard ceiling)
  if (finalSetpoint < SAT_MIN_SETPOINT) finalSetpoint = SAT_MIN_SETPOINT;
  if (finalSetpoint > maxSetpoint) finalSetpoint = maxSetpoint;

  _sat_lastControlCS = finalSetpoint;   // the "previous CS" a PWM tick without override keeps
  if (_sat_carryUnfloored > 0.0f) {      // TASK-3269 (entry 672): the pre-flame floor ends at flame-on (entry 596), so the previous CS is the value before the lift
    float keep = _sat_carryUnfloored;
    if (keep < SAT_MIN_SETPOINT) keep = SAT_MIN_SETPOINT;
    if (keep > maxSetpoint) keep = maxSetpoint;
    _sat_lastControlCS = keep;
  }
  state.sat.fFinalSetpoint = finalSetpoint;
  state.sat.bHeatingOff = false;        // TASK-3311: a real control setpoint; the cold cutoff below sets it again with its 10 C

  // Modulation suppression is the CS sequence of satApplyPWM() (PWM ON phase only): it sets state.sat.bModSuppressed on that path
  // (entry 267, Q-TW-2). Continuous mode never suppresses.
  if (!pwmMode) state.sat.bModSuppressed = false;

  // --- Compute modulation value based on mode, heating system, suppression, and quirks ---
  {
    const uint8_t src = satGetEffectiveHeatingSource();
    state.sat.iCurrentModulation = satComputeMM(state.sat.eControlMode == SAT_MODE_PWM,
                                                src == SAT_SRC_HEAT_PUMP,
                                                src == SAT_SRC_HEAT_PUMP || src == SAT_SRC_HYBRID,
                                                settings.sat.iMaxRelModulation,
                                                satGetManufacturerQuirks());
  }

  // --- COLD_SETPOINT cutoff (TASK-891.2, George): requested setpoint below the per-heating-system
  // cold setpoint => no heating needed; command the boiler OFF (CS=MINIMUM => CH=0, MM=100 restore).
  // At or below, like thermo-nova (heating_control.py:72, :385) and the satApplyPWM gate.
  const bool coldCutoff = satColdCutActive() && !coldCutHeld;   // the cutoff has taken effect: latched above and not held for the minimum burn of a heat pump or hybrid (ADR-350)
  state.sat.bNoHeatAsked = coldCutoff || _sat_tolBandOff;   // ADR-381 points 2 and 3: the off phase of PWM is not one of them
  if (coldCutoff != _sat_narrCold) {   // TASK-1521: narrate the edge, with the numbers that decided it
    _sat_narrCold = coldCutoff;
    if (coldCutoff) satNarratef_P(PSTR("Heating off: requested %.1f is at or below the cold setpoint %.1f"),
                                  pidOutput, satGetColdSetpoint());
    else if (satGetColdHysteresis() > 0.0f)
                    satNarratef_P(PSTR("Heating on: requested %.1f is above the cold setpoint %.1f + %.1f hysteresis"),
                                  pidOutput, satGetColdSetpoint(), satGetColdHysteresis());
    else            satNarratef_P(PSTR("Heating on: requested %.1f is above the cold setpoint %.1f"),
                                  pidOutput, satGetColdSetpoint());
  }
  if (coldCutoff) {
    finalSetpoint = SAT_MIN_SETPOINT;
    state.sat.fFinalSetpoint = finalSetpoint;
    satPwmPauseOnHeaterOff();   // PWM paused (entry 593), guards, MINIMUM_SETPOINT, max modulation (Sergeant D 2026-10-23, entry 12)
    state.sat.bModSuppressed = false;   // the cutoff overrides the CS of the suppression
  }
  if (state.sat.bModSuppressed) { if (state.sat.iModSuppressionSinceMs == 0) state.sat.iModSuppressionSinceMs = millis(); }
  else                          state.sat.iModSuppressionSinceMs = 0;

  // TASK-1882: diagnostic events from what this tick decided; reads only, sends nothing
  {
    SatDiagIn d;
    d.now = _sat_tickMs;
    d.intervalMs = (uint32_t)settings.sat.iControlInterval * 1000UL;
    d.chAsked = !coldCutoff && satChEnableDecide(pidOutput, satColdThreshold(), pwmDrivesSetpoint, pwmOn, _sat_tolBandOff, coldCutHeld);   // TASK-3034: the CH decision satSendCH sends, band included
    d.bandOff = _sat_tolBandOff;
    d.flame = satIsFlameOn();
    d.flowAboveCs = satGetFlowTemp() >= finalSetpoint;
    d.atMax = atMax || (pwmMode && satPwmInMaxDutyRange());   // TASK-2992: range 5, not the narrower MM=T release
    d.roomValid = roomValid;
    d.room = roomTemp;
    d.cs = finalSetpoint;
    d.maxSetpoint = maxSetpoint;
    d.duty = state.sat.fPwmDutyCycle;
    satDiagEventsStep(d);
  }

  // --- Send CS= and MM= commands to boiler when an OT command interface is available ---
  // TASK-3143 (Sergeant D entry 505): no MM=T while PWM runs, also not at the maximum duty. The MM sent is what satComputeMM() gave
  // (0 for a gas boiler in PWM, the configured maximum in continuous mode, during a hot-water draw and for a heat pump or hybrid).
  const uint8_t mmTarget = state.sat.iCurrentModulation;
  char mmTxt[4];
  if (mmTarget == SAT_MM_T) strlcpy(mmTxt, "T", sizeof(mmTxt));
  else                      snprintf_P(mmTxt, sizeof(mmTxt), PSTR("%u"), (unsigned)mmTarget);
  if (hasOTCommandInterface()) {
    // TASK-3945 (GH 709; Sergeant D register entry 708, option A, chosen by Robert 2026-12-29): on a PIC gateway where SAT's setpoint did not
    // reach the boiler before (bCsNotDeliveredSeen), the PWM pause sends the calculated setpoint with CH=0 instead of CS=10, so a pause made while the
    // thermostat sends no MsgID 1 cannot leave 10 C in the boiler. Entries 5 and 230 are amended for this one case. Only what goes out differs:
    // fFinalSetpoint, the previous CS and the PWM keep the 10 of a pause, as with the frost guard (ADR-381), whose CS=30 goes first here. The boiler-fault
    // stop (entry 606), the cold cutoff, summer simmer and closed valves keep their 10. Not in simulation, where the delivery watch does not run.
    const bool optionAPause = satOptionAPause(pidOutput);
    if (optionAPause) {
      satSendCH(0);   // before the CS, so the calculated setpoint does not go out while CH is still on
      satSendCS(fminf(fmaxf(pidOutput, SAT_MIN_SETPOINT), maxSetpoint));   // the clamps finalSetpoint had
    } else {
      // TASK-1370: sent every tick. Main control block.
      satSendCS(finalSetpoint);
    }
    satSendMM(mmTarget);   // the value above; never SAT_MM_T here since TASK-3143 (entry 505), see the comment before it (TASK-3513)
    // CH rule of Sergeant D 2026-10-23 (see satChEnableDecide in SATchEnable.h; in the PWM OFF phase of TASK-3945 with the calculated CS): CH=0 with CS=10 when the cold cutoff has taken effect (ADR-350: not while a heat pump or hybrid burns its minimum); that is when the
    // requested setpoint is at or below the cold setpoint or the PWM OFF phase drives the CS, else CH=1.
    satSendCH(satChEnableDecide(pidOutput, satColdThreshold(), pwmDrivesSetpoint, pwmOn, _sat_tolBandOff, coldCutHeld));   // TASK-1887: band; ADR-350: held
    // Immergas: its TP=11:12 goes with every MM= inside satSendMM() (entry 233, TASK-1537).
    // Push SAT target to thermostat display via TC= command (Task #31)
    if (settings.sat.bPushSetpoint) {
      // TASK-3777, TASK-3900: not before the thermostat's first setpoint
      if (!satPushWaits()) satEnqueueIfChangedTC(settings.sat.fTargetTemp);
    } else {
      satTCPushOff();
    }
    _sat_picFailCount = 0;
  } else {
    _sat_picFailCount++;
    if (_sat_picFailCount >= SAT_MAX_PIC_FAILS) {
      DebugTln(F("SAT SAFETY: PIC unavailable for too long, disabling"));
      state.sat.bSafetyTripped = true;
      satNarrate_P(PSTR("SAFETY TRIPPED: SAT regulation halted"));
      satDisable();
      return;
    }
  }

  state.sat.iLastControlMs = millis();

  satPidPeriodicSave();   // TASK-3872: at most once per 15 minutes, and only a change
  {   // TASK-1525: heating curve self-tune sample, see the satCurveTune block (signal = clamp(praw) - curve)
    SatTuneTickIn ti = {};
    ti.satActive = true; ti.dhw = false;
    ti.sunValid = state.sat.bSunElevationValid; ti.sunElevation = state.sat.fSunElevation;
    ti.pwm = pwmMode;
    ti.roomLost = !roomValid;
    ti.diagEvent = state.sat.bNoIgnition || state.sat.bHeatingFailure;   // TASK-1882: entry 358, the hour is left out
    ti.error = roomValid ? state.sat.fError : NAN;   // ADR-228 phase: the held PID error (target - room) the deadband acts on
    ti.chOn = satOwnChOn(); ti.flameOn = satIsFlameOn();
    ti.relMod = (float)satGetActualModulation();   // same source as satIsFlameOn(): the simulated value in SAT simulation
    ti.minMod = settings.sat.bSimulation ? (float)satSimMinMod()   // TASK-1532: the simulated boiler's minimum, not a replayed MsgID 15
                                         : (float)(OTcurrentSystemState.MaxCapacityMinModLevel & 0xFF);   // MsgID 15 low byte; 0 = never seen
    float sigPid = pidRaw;
    if (sigPid < SAT_MIN_SETPOINT) sigPid = SAT_MIN_SETPOINT;
    if (sigPid > maxSetpoint) sigPid = maxSetpoint;   // entry 317: the effective ceiling, not the SAT max alone
    ti.signal = sigPid - curveValue;
    ti.shape = satCurveShape(effectiveTarget, outsideTemp);   // ADR-319/320: feeds the tuner step size
    ti.target = effectiveTarget;   // TASK-3575: what the room is regulated to, presets, schedules and offsets included
    ti.nowMs = millis();
    satCurveTuneNoteTick(ti);
  }
  // TASK-1521: one key=value line per control tick (low volume), parsed by scripts/sat_log_to_csv.py.
  // praw = curve + p + i + d when rv=1 (p/i/d come from the last 60 s PID step); pid = requested setpoint after
  // zones, solar offset and clamps; osrc see _sat_outsideSrc. Hot-water ticks log a short SATTICK with dhw=1.
  // PWM, three separate outputs (TASK-1412.9): commanded = pwm (phase asked for), duty, pon / poff (mapped ON / OFF seconds, 0 outside PWM);
  // counted = starts (PWM ON-phase starts in the rolling hour); observed = flame (boiler flame bit).
  SATTickTf(PSTR("SATTICK room=%.2f raw=%.2f rv=%d target=%.1f out=%.1f osrc=%c curve=%.2f p=%.2f i=%.2f d=%.2f praw=%.2f pid=%.2f cs=%.1f mm=%s ch=%u mode=%d pwm=%d duty=%.2f pon=%lu poff=%lu starts=%u flame=%d flow=%.1f ret=%.1f fc=%c fage=%lu rc=%c rage=%lu rsrc=%s dhw=0\r\n"),
          roomTemp, rawRoom, (int)roomValid, targetTemp, outsideTemp, _sat_outsideSrc, curveValue,
          state.sat.fPidP, state.sat.fPidI, state.sat.fPidD, pidRaw,
          pidOutput, finalSetpoint, mmTxt, (unsigned)state.sat.iLastSentCH,
          (int)state.sat.eControlMode, (int)pwmOn, state.sat.fPwmDutyCycle,
          pwmMode ? (unsigned long)((satPwmLastOnTimeMs() + 500UL) / 1000UL) : 0UL, pwmMode ? (unsigned long)((satPwmLastOffTimeMs() + 500UL) / 1000UL) : 0UL,
          (unsigned)satCycleGetCyclesThisHour(), (int)satIsFlameOn(),
          satGetFlowTemp(), satGetReturnTemp(),   // TASK-1532: the simulated values in SAT simulation
          satFeedClassLetter(satFlowFeedClass()), (unsigned long)satFlowSampleAgeMs(),     // TASK-1412.5: class V/Z/S/I/N/U and sample age in ms (4294967295 = none)
          satFeedClassLetter(satReturnFeedClass()), (unsigned long)satReturnSampleAgeMs(),
          satReturnSourceText());   // TASK-1590: OT / BRD / - (rc/rage describe the MsgID 28 feed only)

  // --- Publish to MQTT ---
  satPublishMQTT();
}
