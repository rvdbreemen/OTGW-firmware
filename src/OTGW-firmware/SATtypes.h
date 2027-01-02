/*
***************************************************************************
**  Program  : SATtypes.h
**  Version  : v2.1.0-beta.15
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Per-component types header for the SAT (Smart Autotune Thermostat)
**  subsystem. Extracted from OTGW-firmware.h per ADR-079. Bundles every
**  SAT type declaration in one place so contributors see settings and
**  state together (they are tightly coupled: SATSection default values
**  reference SAT_HSYS_AUTO and SAT_MFR_AUTO enums declared here):
**
**    - SAT runtime enums (SATHeatingSystem, SATControlMode, SATPreset,
**      SATCycleClass, SATManufacturer, SATFlameStatus, SATBoilerStatus,
**      ...)
**    - SAT manufacturer quirk-flag defines (buffer sizes live in boards.h)
**    - SATWindowRecord, SATZoneState (helper structs)
**    - SATRuntimeSection    (state.sat — transient runtime state)
**    - SATSection           (settings.sat — persisted configuration)
**
**  Naming and Hungarian-prefix conventions come from ADR-051 (unchanged).
**  Accessors still use state.sat.<field> / settings.sat.<field>; this
**  file only controls where the types are declared.
**
**  TERMS OF USE: GNU GPLv3. See OTGW-firmware.h for the full notice.
***************************************************************************
*/

#pragma once

#include <Arduino.h>
#include "SATcurveTune.h"   // TASK-1525: self-tune types must precede the Arduino-generated prototypes

//====================================================================
//=== SAT runtime enums ===
//====================================================================

// Heating SYSTEM = heat distribution (drives base offset + COLD_SETPOINT). Orthogonal to the
// heating source. (TASK-891.8)
enum SATHeatingSystem : uint8_t {
  SAT_HSYS_AUTO       = 0,  // No OT detection for distribution; defaults to radiators
  SAT_HSYS_RADIATORS  = 1,  // Radiators or mixed system
  SAT_HSYS_UNDERFLOOR = 2   // Underfloor heating
};
// Heating SOURCE = energy device (drives min-on / cycles / max-setpoint timing + MM=100% for
// heat pumps). Orthogonal to the heating system. (TASK-891.8, George+Robert 2026-06-20)
enum SATHeatingSource : uint8_t {
  SAT_SRC_AUTO       = 0,  // Default: control uses gas-boiler timing; detection is a non-control hint only (TASK-943)
  SAT_SRC_GAS_BOILER = 1,  // Gas/oil boiler
  SAT_SRC_HEAT_PUMP  = 2,  // Heat pump
  SAT_SRC_HYBRID     = 3   // Heat pump + separate gas boiler (manual; coordination = TASK-892)
};
enum SATControlMode : uint8_t { SAT_MODE_OFF = 0, SAT_MODE_CONTINUOUS, SAT_MODE_PWM };
enum SATPreset : uint8_t {
  SAT_PRESET_NONE = 0, SAT_PRESET_AWAY, SAT_PRESET_ECO,
  SAT_PRESET_COMFORT, SAT_PRESET_SLEEP, SAT_PRESET_ACTIVITY,
  SAT_PRESET_HOME
};
enum SATFallbackReason : uint8_t {
  SAT_FB_NONE = 0, SAT_FB_THERMOSTAT_LOST, SAT_FB_MQTT_LOST
};
enum SATCycleClass  : uint8_t {
  SAT_CYCLE_NONE = 0, SAT_CYCLE_GOOD, SAT_CYCLE_OVERSHOOT,
  SAT_CYCLE_UNDERHEAT, SAT_CYCLE_SHORT, SAT_CYCLE_UNCERTAIN,
  // TASK-891.4 classifier-depth parity: split UNDERHEAT into continuous
  // (SAT_CYCLE_UNDERHEAT) vs PWM (SAT_CYCLE_UNDERHEAT_PWM), and add an
  // explicit no-confident-data class. Both new values follow their sibling
  // everywhere: UNDERHEAT_PWM is an underheat outcome (fraction counters,
  // health), INSUFFICIENT is a no-classification outcome (like UNCERTAIN).
  // Python parity: cycles/classifier.py (_classify_pwm / _classify_continuous)
  // — Python has a single UNDERHEAT; the firmware keeps them distinct.
  SAT_CYCLE_UNDERHEAT_PWM, SAT_CYCLE_INSUFFICIENT
};
enum SATCycleKind : uint8_t {
  SAT_CK_UNKNOWN = 0, SAT_CK_CH, SAT_CK_DHW, SAT_CK_MIXED
};
enum SATCyclePhase : uint8_t {
  SAT_CP_IDLE = 0, SAT_CP_STARTUP, SAT_CP_STEADY, SAT_CP_COOLDOWN
};
enum SATCurveRecommendation : uint8_t {
  SAT_CR_INSUFFICIENT = 0, SAT_CR_INCREASE, SAT_CR_DECREASE, SAT_CR_HOLD
};
// Manufacturer enum — indices must match satManufacturerTable[] in SATcontrol.ino
enum SATManufacturer : uint8_t {
  SAT_MFR_AUTO = 0,   // Auto-detect from OT MemberID (may be ambiguous)
  SAT_MFR_ATAG,       SAT_MFR_BAXI,      SAT_MFR_BROTGE,
  SAT_MFR_DEDIETRICH, SAT_MFR_FERROLI,   SAT_MFR_GEMINOX,
  SAT_MFR_IDEAL,      SAT_MFR_IMMERGAS,  SAT_MFR_INTERGAS,
  SAT_MFR_ITHO,       SAT_MFR_NEFIT,     SAT_MFR_RADIANT,
  SAT_MFR_REMEHA,     SAT_MFR_SIME,      SAT_MFR_VAILLANT,
  SAT_MFR_VIESSMANN,  SAT_MFR_WORCESTER, SAT_MFR_OTHER,
  SAT_MFR_COUNT
};
// Manufacturer quirk flags
#define SAT_QUIRK_MIN_MOD_10     0x01  // Geminox: minimum modulation 10%
#define SAT_QUIRK_IMMERGAS_TP    0x02  // Immergas: TP=11:12=min(MM,80) right before every MM= (entry 233)
#define SAT_QUIRK_NO_REL_MOD     0x04  // Ideal/Intergas/Geminox/Nefit: no relative modulation support
#define SAT_QUIRK_MI_500_BOOT    0x08  // Ideal/Intergas/Nefit: send MI=500 on boot
enum SATFlameStatus : uint8_t {
  SAT_FS_INSUFFICIENT_DATA = 0, SAT_FS_HEALTHY, SAT_FS_IDLE_OK,
  SAT_FS_STUCK_ON, SAT_FS_STUCK_OFF, SAT_FS_PWM_SHORT, SAT_FS_SHORT_CYCLING
};
enum SATBoilerStatus : uint8_t {
  SAT_BS_OFF = 0, SAT_BS_IDLE, SAT_BS_PREHEATING, SAT_BS_AT_SETPOINT,
  SAT_BS_MODULATING_UP, SAT_BS_MODULATING_DOWN, SAT_BS_IGNITION_SURGE,
  SAT_BS_STALLED_IGNITION, SAT_BS_ANTI_CYCLING, SAT_BS_PUMP_STARTING,
  SAT_BS_WAITING_FLAME, SAT_BS_OVERSHOOT_COOLING, SAT_BS_POST_CYCLE,
  SAT_BS_HEATING, SAT_BS_COOLING, SAT_BS_HEATING_HOT_WATER
};

// SAT rolling 4-hour window buffer size (Task #227/#236) is defined per board in
// boards.h (ESP-abstraction Tier 3, TASK-743): 30 slots on ESP8266, 360 on ESP32.

//====================================================================
//=== SAT helper structs ===
//====================================================================

// Record for each completed flame cycle stored in the rolling 4-hour window
// 16 bytes per cycle (TASK-3741). Temperatures are in 1/256 degree C, the step of OpenTherm f8.8, so a boiler value stays exact.
struct SATWindowRecord {
  uint32_t endMs;               // millis() when flame went OFF (cycle end)
  uint32_t onDurationMs;        // flame-ON duration for this cycle
  uint32_t offDurationMs : 29;  // flame-OFF gap that preceded this cycle, at most 6.2 days; SAT_OFF_GAP_UNKNOWN = not known
  uint32_t eClass        : 3;   // SATCycleClass (8 values)
  int16_t  p90FlowTemp256;      // 90th percentile flow temp during this cycle
  int16_t  avgFlowRetDelta256;  // average (Tboiler - Tret) during this cycle; <0 if no data
};
static_assert(sizeof(SATWindowRecord) == 16, "SATWindowRecord must stay 16 bytes");
static_assert((uint8_t)SAT_CYCLE_INSUFFICIENT <= 7, "eClass has 3 bits in SATWindowRecord");

// Per-zone state for multi-zone PID heating control (Task #233)
// Kept compact: 4 zones × ~21 bytes ≈ 84 bytes total on BSS
struct SATZoneState {
  float    fRoomTemp     = 0.0f;   // Last received room temperature (°C)
  float    fSetpoint     = 0.0f;   // Last received zone setpoint (°C)
  float    fPidOutput    = 0.0f;   // Zone PID output (CH setpoint requested by this zone)
  float    fPidIntegral  = 0.0f;   // Zone PID integral accumulator
  bool     bPidInBand    = true;   // TASK-1890: the previous integral update was inside the deadband
  float    fPrevError    = 0.0f;   // Previous PID error (for derivative)
  uint32_t iLastUpdateMs = 0;      // millis() of last room_temp or setpoint update
  bool     bRoomValid    = false;  // Room temp has been received at least once
  bool     bSpValid      = false;  // Setpoint has been received at least once
  bool     bOff          = false;  // TASK-593: zone thermostat is in HVACMode.OFF.
                                   // Excluded from PID + P75 aggregation while true.
                                   // Mirrors SAT Python PR #172 (area.py returns None
                                   // for state/error/weight when HVACMode.OFF).
};

// TASK-3730: the burner output range in kW behind sat/power and the origin of each value (satBoilerPowerRange(), SATcontrol.ino)
enum SatPowerSrc : uint8_t { SAT_PSRC_SETTING = 0, SAT_PSRC_BOILER = 1, SAT_PSRC_ESTIMATE = 2 };
struct SatPowerRange { float minKw; float maxKw; SatPowerSrc minSrc; SatPowerSrc maxSrc; float boilerMinKw; float boilerMaxKw; };

// TASK-1882: one control tick's input to satDiagEventsStep() (SATcontrol.ino). In this header, not in the .ino:
// the Arduino prototype of satDiagEventsStep(const SatDiagIn&) sits above every .ino definition.
struct SatDiagIn {
  uint32_t now;          // the tick time
  uint32_t intervalMs;   // the control tick interval
  bool chAsked;          // CH=1 goes out this tick
  bool bandOff;          // the tolerance band holds CH off (a band pause; not a PWM OFF phase), Q-428a / entry 501
  bool flame;            // flame on
  bool flowAboveCs;      // the boiler flow is at or above the CS of this tick
  bool atMax;            // the requested setpoint is clamped to the maximum, or PWM runs at its maximum duty
  bool roomValid;
  float room;            // the room temperature SAT regulates on
  float cs;              // this tick's CS (for the log line)
  float maxSetpoint;     // for the log line
  float duty;            // PWM duty (for the log line)
};

//====================================================================
//=== state.sat — transient SAT runtime state ===
//====================================================================

// TASK-3021: the frost guard's decision (satFrostGuardDecide() in SATcontrol.ino). Here so the Arduino prototype pass sees them.
// --- satFrostTypes begin
enum SatFrostAction : uint8_t { SAT_FROST_NONE = 0, SAT_FROST_ENTER, SAT_FROST_REPEAT, SAT_FROST_RELEASE, SAT_FROST_DROP };

// What the page says about the guard (ADR-379 point 6), REST field frost_guard_state.
enum SatFrostState : uint8_t { SAT_FROST_ST_OFF = 0, SAT_FROST_ST_ACTIVE, SAT_FROST_ST_ACTIVE_NO_ROOM, SAT_FROST_ST_READY, SAT_FROST_ST_NO_ROOM };

struct SatFrostIn {
  bool     active;        // the guard holds CS=30 now
  float    room;          // a measured room temperature, NaN when none
  bool     mayAct;        // past the boot wait, not in monitor mode, not flashing
  bool     thermostatAsks;   // a connected thermostat asks for heat, or what it asks is not known yet (satFrostThermostatAsks())
  bool     otherOwner;    // a user CS= of 8 C or more is in force
  bool     satControls;   // SAT controls the setpoint (ADR-381): the guard only keeps its state, SAT sends
  bool     fault;         // the boiler reports a fault; counts only while SAT controls
  bool     hold;          // nobody can send now (a hand-back waits, or SAT is on but has had no tick yet): keep the state
  bool     userLowCs;     // a user CS= below 8 C is in force: it overrules the thermostat, and the guard overrules it
  bool     csReplaced;    // a user CS= came in after the guard's last CS=30
  uint32_t sinceSendMs;   // time since the guard's last CS=30
  uint32_t sinceRoomMs;   // time since the last evaluation with a valid room temperature; counts only while active
};

// What a connected thermostat itself sends (ADR-379 points 1, 2 and 4): from its own frames, never from the stored bus values, which can
// hold what the gateway sent instead (CS=, RT=). satFrostOnThermostatFrame() writes it, the guard reads it.
struct SatFrostThermostat {
  volatile bool     statusSeen = false;     // MsgID 0
  volatile bool     chOn = false;           // CH enable, bit 0 of the master status
  volatile bool     setpointSeen = false;   // MsgID 1
  volatile bool     roomSeen = false;       // MsgID 24
  volatile float    setpoint = 0.0f;
  volatile float    room = 0.0f;
  volatile uint32_t roomMs = 0;
};
// --- satFrostTypes end

struct SATRuntimeSection {         // state.sat — SAT thermostat controller state
  bool            bActive        = false;
  SATControlMode  eControlMode   = SAT_MODE_OFF;
  SATBoilerStatus eBoilerStatus  = SAT_BS_OFF;
  bool            bBoilerStatusKnown = false;  // set by the first satUpdateBoilerStatus(); false = thermo-nova INSUFFICIENT_DATA (TASK-1485)
  // One-byte fields of the parts below, together so that they need no padding (TASK-3780)
  bool  bHeatingOff              = false; // TASK-3311 (entry 604): fFinalSetpoint holds the heating-off 10 C of the last control tick (cold cutoff, summer simmer, valves closed); the end-of-cycle verdict leaves those seconds out
  SATCycleClass eLastCycleClass  = SAT_CYCLE_NONE;
  uint8_t  iCyclesThisHour       = 0;      // PWM ON-phase starts in the rolling 60-min window (TASK-1401; not flame-on edges)
  SATCycleKind eLastCycleKind    = SAT_CK_UNKNOWN; // Kind of last completed cycle
  bool     bExternalPvSurplusValid  = false;  // PV surplus value is fresh and valid
  bool     bPvBoostActive           = false;  // Boost currently applied
  bool     bPressureAlarm         = false;
  bool     bPressureHealthy       = true;  // binary sensor: true=healthy
  uint8_t  i4hCycles             = 0;      // Number of complete cycles in last 4h
  uint8_t  iPreWindowPreset       = 0;   // SATPreset before window opened
  bool     bSunElevationValid     = false; // Whether we have valid sun elevation data
  bool     bLastSentValid         = false;  // false until first emit, or after offline->online reset
  // Heating curve + PID
  float fHeatingCurveValue       = 0.0f;
  float fPidOutput               = 0.0f;  // = curve + P + I + D
  float fPidP                    = 0.0f;
  float fPidI                    = 0.0f;
  float fPidD                    = 0.0f;
  float fFinalSetpoint           = 0.0f;
  float fError                   = 0.0f;  // target - room temp
  float fKp                      = 0.0f;
  float fKi                      = 0.0f;
  float fKd                      = 0.0f;
  float fRawDerivative           = 0.0f;  // filtered derivative (for diagnostics)
  // Cycle tracking
  uint32_t iLastCycleEndMs       = 0;      // millis() when eLastCycleClass was recorded (TASK-1352)
  uint32_t iCycleCount           = 0;
  float    fCycleMaxFlow         = 0.0f;
  float    fCycleOvershootSec    = 0.0f;
  float    fLastCycleDuration     = 0.0f;   // Duration of last completed cycle (sec)
  float    fLastCycleFractionCH  = 0.0f;   // Fraction of last cycle that was CH (0-1)
  float    fLastCycleFractionDHW = 0.0f;   // Fraction of last cycle that was DHW (0-1)
  float    fDutyRatio            = 0.0f;   // EMA flame-on fraction
  float    fOvershootFraction    = 0.0f;   // EMA overshoot cycle fraction
  float    fUnderheatFraction    = 0.0f;   // EMA underheat cycle fraction
  // Rolling 4-hour cycle window statistics (Task #227)
  float    f4hAvgOnSec           = 0.0f;   // Average flame-on duration in last 4h (seconds)
  float    f4hAvgOffSec          = 0.0f;   // Average flame-off duration in last 4h (seconds)
  float    f4hAvgFlow            = 0.0f;   // Average p90 flow temp in last 4h (°C)
  float    f4hDutyRatio          = 0.0f;   // Windowed duty ratio in last 4h
  float    f4hOvershootFraction  = 0.0f;   // Fraction of overshoot cycles in last 4h
  float    f4hUnderheatFraction  = 0.0f;   // Fraction of underheat cycles in last 4h
  float    f4hFlowRetDeltaP50    = 0.0f;   // Median flow-return delta across last 4h cycles (°C)
  float    f4hFlowRetDeltaP90    = 0.0f;   // p90 flow-return delta across last 4h cycles (°C)
  // --- TASK-891.4: classifier-depth parity metrics (per last completed cycle) ---
  float    fCycleReqSetpointError = 0.0f;  // tail-P90 (flow - PID requested setpoint) °C — 2nd error metric, distinct from control-setpoint error (AC#1). Python flow_requested_setpoint_error.
  float    fCycleTimeInBandSec    = 0.0f;  // seconds where |flow - control_setpoint| <= 1.0 °C (AC#4)
  float    fCycleTotalOvershootSec = 0.0f; // seconds flow-control error >= overshoot margin, post-warmup (AC#4). Distinct from fCycleOvershootSec (whole-cycle, no warmup).
  float    fCycleTimeToFirstOvershoot = -1.0f;     // seconds from flame-on to first overshoot sample (-1 = none) (AC#4)
  float    fCycleTimeToSustainedOvershoot = -1.0f; // seconds from flame-on to first >=60s overshoot run (-1 = none) (AC#4)
  float    fOffWithDemandSec      = 0.0f;  // demand-gated flame-off duration before this cycle (0 = no demand present) (AC#5). Python off_with_demand_duration.
  // --- TASK-891.4: rolling 24h DAILY window (reduced-resolution aggregate; percentiles/median dropped vs 4h to stay within the 40k heap floor, AC#5/#6) ---
  uint16_t i24hCycles             = 0;     // Complete cycles in last 24h
  float    f24hDutyRatio          = 0.0f;  // Windowed duty ratio over last 24h
  float    f24hOvershootFraction  = 0.0f;  // Fraction of overshoot cycles in last 24h
  float    f24hUnderheatFraction  = 0.0f;  // Fraction of underheat cycles (both continuous + PWM) in last 24h
  float    f24hLongCycleFraction  = 0.0f;  // Fraction of cycles >= 600s on-time in last 24h (Python long_cycle_fraction)
  // PWM state
  float fPwmDutyCycle            = 0.0f;
  bool  bPwmFlameRequested       = false;
  // Preset
  SATPreset eActivePreset        = SAT_PRESET_NONE;
  // Control mode as REQUESTED by the control_mode command: 0=auto, 1=continuous, 2=pwm.
  // eControlMode is the actual mode (auto-switch moves it); sat/control_mode reads this back.
  uint8_t iRequestedControlMode  = 0;
  // Slave low-load permission: MsgID 3 (slave configuration) HB bit 4, "master low-off & pump control function"
  // [allowed, not allowed] (OT spec v4.2). 1 = not allowed. Recorded and shown only: since entry 392 (TASK-2000) bit 4
  // no longer blocks PWM, and entry 393 dropped the valid-reply wait (entry 215): MsgID 3 plays no part in PWM.
  bool     bSlaveCfgValid        = false;  // a valid MsgID 3 reply from the boiler was seen since the restart
  bool     bSlaveLowOffDenied    = false;  // HB bit 4 of the last valid reply
  uint16_t iLastModF88           = 0;      // gas use (TASK-4074): the last modulation within 0..100, f8.8. Here because it fills an alignment gap: 0 B of RAM
  uint32_t iSlaveCfgChangeMs     = 0;      // millis() when bSlaveCfgValid or bSlaveLowOffDenied last changed
  // Modulation control
  uint8_t iCurrentModulation     = 100;   // Last MM= value sent to boiler (0-100)
  // DHW state
  bool     bDhwActive               = false;  // DHW currently active (from OT status)
  // Modulation suppression
  bool     bModSuppressed           = false;
  uint32_t iModSuppressionSinceMs   = 0;
  // External inputs (MQTT/REST overrides)
  float fExternalTemp            = 0.0f;
  float fExternalOutdoor         = 0.0f;
  bool  bExternalTempValid       = false;
  bool  bExternalOutdoorValid    = false;
  uint32_t iLastControlMs        = 0;
  // PV-surplus boost runtime state (TASK-640)
  float    fExternalPvSurplusW      = 0.0f;   // Last received PV surplus power (W)
  uint32_t iExternalPvSurplusLastMs = 0;      // millis() of last PV surplus update
  uint32_t iPvBoostStartedMs        = 0;      // millis() when current hold/active period started
  float    fPvBoostAppliedC         = 0.0f;   // Current boost applied (0 when inactive)
  uint32_t iPvBoostCooldownMs       = 0;      // millis() when cooldown expires (0 = no cooldown)
  // Safety / fallback
  uint32_t iExternalTempLastMs   = 0;   // millis() when external indoor temp was last received
  uint32_t iExternalOutdoorLastMs = 0;  // millis() when external outdoor temp was last received
  bool     bSafetyTripped        = false; // true if safety forced satDisable()
  // Fallback mode
  bool     bFallbackActive       = false;
  bool     bFallbackSuppressed   = false; // TASK-1345: the user switched SAT off; no MQTT-loss takeover for the rest of this outage (cleared when MQTT is back)
  SATFallbackReason eFallbackReason = SAT_FB_NONE;
  // Heating system detection
  uint8_t  iDetectedHeatingSource  = SAT_SRC_GAS_BOILER; // NON-CONTROL hint from OT MsgID 3 HB bit2 (cooling-capable => heat pump). Telemetry only; control uses manual satsource (TASK-943).
  // Manufacturer detection
  uint8_t  iDetectedManufacturer  = SAT_MFR_OTHER;      // auto-detected from OT MsgID 3 valueLB
  uint8_t  iSlaveMemberID        = 0;                   // raw slave MemberID code from MsgID 3
  // TRV valve detection (Task #29)
  bool     bValvesOpen            = true;   // default true: assume heat demand when no TRV data
  // Window detection
  bool     bWindowOpen            = false;
  uint32_t iWindowOpenSinceMs     = 0;
  float    fPreWindowTarget       = 0.0f;
  // Pre-temperature tracking (Task #67)
  float    fPreCustomTemp         = 0.0f;  // target temp before last preset change (0 = not set)
  float    fPreActivityTemp       = 0.0f;  // target temp before last window-open event (0 = not set, mirrors fPreWindowTarget)
  // Pressure monitoring
  float    fSmoothedPressure      = 0.0f;
  float    fPressureDropRate      = 0.0f; // bar/hour (linear regression), negative when suspended
  uint32_t iPressureAlarmSinceMs  = 0;
  float    fLastPressure          = 0.0f;  // last raw pressure reading
  uint32_t iLastPressureMs        = 0;     // millis() of last pressure reading
  uint32_t iLastSeenPressureMs    = 0;     // millis() of last non-zero pressure seen
  // CH pressure health (Task #226): named fields for sat/ch_pressure + sat/ch_pressure_status
  float    fBoilerPressure        = 0.0f;  // raw OT MsgID 18 reading (bar)
  char     sPressureStatus[8]     = "ok";  // "ok", "low", or "high"
  // Modulation reliability
  bool     bModulationReliable    = true;
  uint8_t  iModChangeCount        = 0;   // changes observed in window
  // Heating curve recommendation + error statistics
  SATCurveRecommendation eCurveRecommendation = SAT_CR_INSUFFICIENT;
  float    fMeanError             = 0.0f;
  float    fErrorStdDev           = 0.0f;
  uint8_t  iErrorSampleCount      = 0;     // Number of samples in error ring buffer
  // Daily median recommendation (Task #228): "increase", "decrease", "hold" or "insufficient" (all lower case, TASK-1485)
  char     sHeatCurveRec[13]      = "insufficient";  // result string for MQTT / status JSON
  // Flame health (Task #70/#71)
  SATFlameStatus eFlameStatus     = SAT_FS_INSUFFICIENT_DATA;
  // OT setpoint sync
  bool     bSetpointMismatch      = false;
  uint32_t iMismatchSinceMs       = 0;
  // Weather data (Open-Meteo API) — expanded field set for SAT thermal calculations
  struct {
    // --- Current conditions ---
    float    fTemperature    = 0.0f;   // temperature_2m: outdoor temperature (°C)
    float    fApparentTemp   = 0.0f;   // apparent_temperature: "feels like" (°C) — wind chill / heat index
    float    fHumidity       = 0.0f;   // relative_humidity_2m (%)
    float    fWindSpeed      = 0.0f;   // wind_speed_10m (km/h)
    float    fWindDirection  = 0.0f;   // wind_direction_10m (°) — wind chill direction
    float    fWindGusts      = 0.0f;   // wind_gusts_10m (km/h)
    float    fCloudCover     = 0.0f;   // cloud_cover (%) — for solar gain decisions
    float    fPressureMsl    = 0.0f;   // pressure_msl (hPa) — mean sea level pressure
    float    fPrecipitation  = 0.0f;   // precipitation (mm/h) — total
    float    fRain           = 0.0f;   // rain (mm/h)
    float    fSnowfall       = 0.0f;   // snowfall (cm/h)
    uint16_t iWeatherCode    = 0;      // weather_code (WMO code) — for UI display
    bool     bIsDay          = true;   // is_day flag (1=day, 0=night) — solar gain
    // --- State ---
    bool     bValid          = false;  // the value is younger than 1 h, SAT's own limit, weather option on or off (TASK-3856); "ever fetched" is iLastUpdateMs != 0
    uint32_t iLastUpdateMs   = 0;      // millis() of last successful fetch
    uint16_t iFetchErrors    = 0;      // consecutive or total fetch error count
  } weather;
  // Power and energy (Task #45)
  float    fCurrentPower          = 0.0f;   // Current power in kW, between the boiler minimum and maximum (TASK-3730); 0 while SAT does not control (TASK-3736)
  float    fEnergyTotal           = 0.0f;   // Cumulative energy in kWh
  uint32_t iEnergyLastMs          = 0;      // Last energy integration timestamp
  // Gas consumption estimation (Task #232)
  float    fEnergyEstimatedKWh    = 0.0f;   // Cumulative estimated gas energy in kWh
  float    fEstEnergyLastSavedKWh = 0.0f;   // Value at last LittleFS save (for 0.1 kWh threshold)
  uint32_t iEstEnergyLastMs       = 0;      // Last integration timestamp for estimated energy
  // Simulation (Task #37)
  float    fSimRoomTemp           = 20.0f;
  float    fSimFlowTemp           = 20.0f;
  float    fSimOutdoorTemp        = 5.0f;
  uint32_t iSimLastUpdateMs       = 0;
  bool     bSimWarmupDone         = false;
  // Synthetic boiler-side model (TASK-795, plan §6). Declared inert in commit 1
  // so the simulation wrappers compile; commit 2 drives them via the boiler
  // model. The simulation-contract ADR is authored in commit 3 (plan §15).
  bool     bSimFlameOn            = false;
  uint8_t  iSimModulation         = 0;       // 0-100 %
  float    fSimReturnTemp         = 20.0f;   // °C
  uint32_t iSimFlameOnSinceMs     = 0;       // millis() of last synthetic flame-ON edge
  uint32_t iSimFlameOffSinceMs    = 0;       // millis() of last synthetic flame-OFF edge
  // Command trace (TASK-795 plan §4.3): last would-be boiler-side command the
  // SAT loop tried to emit while simulation blocked the bus. sLastBlockedCmd
  // remains the newest-entry alias for the MQTT single-slot + back-compat.
  char     sLastBlockedCmd[24]    = {0};
  uint32_t iLastBlockedCmdMs      = 0;
  // Command-trace ring (TASK-801 plan §12 F6): last SAT_SIM_TRACE_RING blocked
  // commands, newest-first when read out. ~16*(24+4)=448 B BSS. Head points at
  // the slot the NEXT push will write; iSimTraceCount caps at the ring size.
  char     sSimTraceCmd[16][24]   = {{0}};
  uint32_t iSimTraceMs[16]        = {0};
  uint8_t  iSimTraceHead          = 0;
  uint8_t  iSimTraceCount         = 0;
  // Availability gate (TASK-795 plan §4.2): set by the slave-frame edge hook
  // (interrupt-adjacent), consumed once in the SAT main loop so the heavy
  // writeSettings() teardown runs in cooperative context, not in the hook.
  bool     bBoilerDetectedFlag    = false;
  // Scenario injection (TASK-797 / plan §12 F2). Transient perturbations applied
  // to the synthetic room model via POST /api/v2/sat/sim/event; each expires at
  // its *ExpiryMs (0 = inactive). Only honoured while bSimulation is true.
  float    fSimWindowLossMult     = 1.0f;   // window_open: heat-loss multiplier (>1 = colder faster)
  uint32_t iSimWindowExpiryMs     = 0;      // millis() when window_open ends (0 = inactive)
  float    fSimSolarGainC         = 0.0f;   // solar_gain: additive room-warming °C/min
  uint32_t iSimSolarExpiryMs      = 0;      // millis() when solar_gain ends (0 = inactive)
  // Sensor noise + dropouts (TASK-799 / plan §12 F4). Opt-in via the F2
  // sensor_noise event. Noise is applied at the wrapper read (transient, never
  // written back into the model state, so it cannot accumulate/diverge).
  float    fSimNoiseAmplitudeC    = 0.0f;   // ± noise band on flow/return/room (°C); 0 = off
  uint32_t iSimNoiseExpiryMs      = 0;      // millis() when noise ends (0 = inactive)
  uint32_t iSimNoiseLcg           = 0x1234567U;  // LCG state for cheap deterministic noise
  // Sensor dropout (TASK-799 / plan §12 F4, 2b). During the window the room-temp
  // wrapper returns NAN — driving the real TASK-521/522 ghost-Tr / fallback path
  // — so stale-detection and thermal-estimate fallbacks exercise under sim.
  uint32_t iSimDropoutExpiryMs    = 0;      // millis() when sensor_dropout ends (0 = inactive)
  // DHW demand (TASK-800 / plan §12 F5). While active the synthetic boiler is in
  // DHW mode: bDhwActive is forced true (flame-steal — CH suppressed) so the
  // cycle classifier tags cycles SAT_CK_DHW / SAT_CK_MIXED. Triggered by the F2
  // dhw_demand event or a light periodic schedule.
  uint32_t iSimDhwExpiryMs        = 0;      // millis() when the DHW draw ends (0 = inactive)
  uint32_t iSimDhwNextSchedMs     = 0;      // millis() of the next scheduled light draw (0 = unseeded)
  // Thermal drop learning (Task #21)
  float    fEstimatedRoom         = 0.0f;   // Estimated room temp during fallback
  float    fLastKnownRoom         = 0.0f;   // Last valid room temp before fallback
  uint32_t iLastKnownRoomMs       = 0;      // When last valid room temp was recorded
  bool     bThermalModelValid     = false;   // True after sufficient learning data
  uint8_t  iId15Minute            = 0xFF;    // TASK-3784, in padding bytes: minute of the last MsgID 15 reading for satSyncBoilerLimitsFromId15()
  uint16_t iId15Last              = 0;       // TASK-3784: that reading
  float    fThermalDropRate       = 0.0f;    // Current drop rate sample (C/hr per C delta)
  // Solar gain (Task #23)
  bool     bSolarGainActive       = false;
  int8_t   iId15Count             = 0;     // TASK-3784, in a padding byte: equal MsgID 15 readings; below 0 = minutes until the next save is allowed
  uint16_t iId15Boiler            = 0;     // TASK-3784, in padding bytes: last MsgID 15 the boiler itself answered (processOT()); 0 = none since the restart
  float    fIndoorRiseRate        = 0.0f;  // Current indoor temp rise rate (C/hr)
  // TASK-1881: heating curve self-tune progress (counted hours, last decision, excluded hours per reason), copied on the loop task
  SatTuneProgress tuneProgress   = {};
  // Sun elevation (Task #68)
  float    fSunElevation          = 0.0f;  // Current sun elevation (degrees): external MQTT value, else computed (TASK-1410)
  uint32_t iSunElevLastMs         = 0;     // Timestamp of last sun elevation update
  uint32_t iSunElevExtMs          = 0;     // TASK-1410: time of the last external (MQTT) value; 0 = never
  bool     bSunElevationLocal     = false; // TASK-1410: fSunElevation was computed from lat/lon + NTP time
  // Summer simmer (Task #24)
  bool     bSummerActive          = false;  // Summer mode currently suppressing heating
  float    fSummerHoursAbove      = 0.0f;   // Hours outdoor temp has been above threshold
  // Multi-area room temperature (Task #25)
  float    fAreaTemp[4]           = {0};    // Temperature per area
  bool     bAreaValid[4]          = {false};// Area has valid reading
  uint32_t iAreaLastMs[4]         = {0};    // Last update per area
  // Last-sent OT command cache (TASK-565). Write-on-change for the
  // CS/MM/CH/TC commands the SAT loop emits every control cycle, so an
  // unchanged value is not re-enqueued every 30 s. Refreshed every
  // SAT_CMD_REFRESH_MS even when unchanged so a rebooted PIC / boiler
  // re-syncs to current SAT state. Transient runtime state per ADR-051.
  float    fLastSentCS            = 0.0f;   // CS=<float> last emitted (rounded to .1)
  uint8_t  iLastSentMM            = 0;      // MM=<uint> last emitted
  uint8_t  iLastSentCH            = 0;      // CH=<0|1> last emitted
  float    fLastSentTC            = 0.0f;   // TC=<float> last emitted (rounded to .1), or the thermostat value SAT adopted (TASK-1272)
  uint32_t iTCPushMs              = 0;      // millis() of the last TC= push (0 = none since boot/off/adopt), TASK-1343
  bool     bRoomTempLost          = false;  // the control tick sees no valid room temperature: heating on the curve only (TASK-1364)
  bool     bOtLinkLost            = false;  // no boiler reply for 30 s: SAT handed the boiler back once and sends nothing until a reply returns (TASK-1365)
  // TASK-1882: diagnostic events, no control action (satDiagEventsStep in SATcontrol.ino)
  bool     bNoIgnition            = false;  // CH asked (PWM ON phase or CS above the cold cutoff) for 180 s, flow below CS, no flame
  bool     bFrostGuardActive      = false;  // TASK-3021: the frost guard holds CS=30 (nobody asks for heat, room <= 6 C until 7 C)
  SatFrostState eFrostGuardState  = SAT_FROST_ST_OFF;   // TASK-3772 (ADR-379 point 6)
  uint8_t  iFrostGuardRoomSrc     = 0;      // SAT_ROOMSRC_*, 0 = no room temperature
  float    fFrostGuardRoom        = NAN;    // the room temperature the guard looks at
  bool     bNoHeatAsked           = false;  // TASK-3780 (ADR-381 point 2): the last control tick of SAT asked for no heat (cold cutoff, tolerance band, summer simmer, valves closed)
  bool     bHeatingFailure        = false;  // SAT at the maximum (setpoint or PWM duty) for 15 min while the room rose < 0.5 C
  float    fHfRoomStart           = 0.0f;   // last heating-failure window: room at its start
  float    fHfRoomEnd             = 0.0f;   //   and at its end (the window is 15 min)
  uint32_t iHfEvents              = 0;      // heating-failure hits since boot (field false-positive rate)
  uint32_t iNoIgnitionEvents      = 0;      // no-ignition hits since boot
  bool     bOutsideTempMissing    = false;  // no valid outside temperature (none younger than 1 h): SAT handed the boiler back once and sends nothing until one returns (TASK-1390, entries 56, 57)
  uint32_t iFlowHandBacks         = 0;      // flow hand-backs since boot (ADR-333): a rising count is a flow that comes and goes; narrated per hand-back
  bool     bFlowTempMissing       = false;  // boiler flow temperature (MsgID 25) not fresh: Data-Invalid or Unknown-DataID, or no valid sample for 60 s. SAT handed the boiler back once and sends nothing until it is fresh again (ADR-333, entries 471 point 2 and 472)
  bool     bConfirmWait           = false;  // SAT was on when the gateway started and waits for the first confirmation of the outside controller (ADR-439 point 11)
  bool     bConfirmHandedBack     = false;  // the boiler is handed back for that wait; false during a boiler fault, which gets its fault stop
  bool     bRestoredOutdoorValid  = false;  // fRestoredOutdoor came from the PID state file at boot (entry 126, TASK-1482)
  float    fRestoredOutdoor       = 0.0f;
  uint32_t iRestoredOutdoorMs     = 0;      // millis()-based measurement time of fRestoredOutdoor (may lie before boot, unsigned age maths)
  uint32_t iExtCmdRefused         = 0;      // TASK-1695: external CV control commands refused while SAT is enabled (since boot)
  char     sExtCmdLastRefused[13] = "";     // TASK-1695: text of the last refused command (first 12 characters)
  uint32_t iExtBridgeDropped      = 0;      // ADR-217: Classic port 25238 lines dropped whole while SAT is enabled because they were binary or too long (since boot)
  bool     bPushRefused           = false;  // the thermostat keeps its own setpoint >= 5 min after a TC= push (status only, TASK-1343)
  uint8_t  iShVerdict             = 0;      // the boiler's answer to SAT's MsgID 57 write (SH=): 0 unknown, 1 accepted (Write-Ack), 2 rejected (Data-Invalid), 3 unsupported (Unknown-DataID, TASK-3003); transient, never persisted (TASK-1412.13, entry 252)
  bool     bPm25NoSlot            = false;  // SAT needs MsgID 25 on a PIC board (the thermostat does not read it) but sees no alternative slot, or its last PM=25 went unanswered; on OT-Direct: otdFlowReadHasNoSlot() (ADR-383); status only, transient (TASK-1653)
  bool     bCsNotDelivered        = false;  // PIC board: SAT holds CH=1 and a CS of 8 C or more, but no MsgID 1 frame went to (R) or came from (B) the boiler for 120 s, so its setpoint does not reach the boiler (a thermostat that stops sending MsgID 1 while it still asks for heat, GH 709); transient; it also sets bCsNotDeliveredSeen (TASK-3601, TASK-3945)
  bool     bCsNotDeliveredSeen    = false;  // TASK-3945 (GH 709, register entry 708 option A): the delivery watch above fired at least once since SAT was enabled; the PWM pause then sends CH=0 with the calculated setpoint instead of CS=10; RAM only: cleared by a restart and when SAT stops for good (switched off, safety trip), kept through a hand-back that SAT resumes from
  uint32_t iCsBusFrameMs          = 0;      // TASK-3601: millis() of the last MsgID 1 R or B frame (processOT); 0 = none since boot
  uint32_t iCsWatchSinceMs        = 0;      // TASK-3601: millis() when the delivery watch started; 0 = not watching
  uint32_t iPm25Sent              = 0;      // PM=25 SAT queued itself for a thermostat that does not read MsgID 25 (TASK-1653)
  uint32_t iPm25Answered          = 0;      // of those, answered by a boiler reply for MsgID 25 (TASK-1653)
  uint32_t iPm25Unanswered        = 0;      // of those, the PIC priority slot came free without a boiler reply for MsgID 25 (TASK-1653)
  uint32_t iPm28Sent              = 0;      // PM=28 SAT queued itself for a missing return temperature (TASK-1759 part C, entry 296)
  uint32_t iPm28Answered          = 0;      // of those, answered by a boiler reply for MsgID 28
  uint32_t iPm28Unanswered        = 0;      // of those, the PIC priority slot came free without a boiler reply for MsgID 28
  bool     bTCAccountedValid      = false;  // fLastSentTC is the value the thermostat push has dealt with; false after boot, a cache reset or push off: the next tick sends TC= (TASK-1272)
  float    fThermostatTrSet       = 0.0f;   // last thermostat room setpoint seen for follow-thermostat (TASK-1259)
  float    fThermostatTrSetCand   = 0.0f;   // debounce: new thermostat setpoint seen once, waiting for its second frame
  bool     bThermostatTrSetCandValid = false;
  bool     bThermostatTrSetValid  = false;  // false until the first setpoint after boot / after SAT or the option was switched on
  bool     bFollowAdoptPending    = false;  // TASK-3340: armed by a switch-on of SAT or follow-thermostat (RAM only, false at boot): the next usable thermostat setpoint is adopted at once
  bool     bFollowAutoNarrPending = false;  // TASK-3340 AC4: the SATenabled setter switched follow-thermostat on by itself (RAM only): the loop task narrates it once
  uint32_t iLastSentCSMs          = 0;
  uint32_t iLastSentMMMs          = 0;
  uint32_t iLastSentCHMs          = 0;
  // BLE temperature sensor (Task #20). ESP-abstraction Tier 2 (TASK-742):
  // fields are unconditional so settings/state round-trip across platforms and
  // downstream code reads them without #ifdef. On ESP8266 they stay zero/false
  // (no BLE radio; SATble.ino is gated by HAS_SAT_BLE), which keeps every
  // BLE-dependent code path inert via the bBleTempValid / iBleSensorCount gates.
  float    fBleTemp               = 0.0f;   // BLE sensor temperature (0.01C precision)
  float    fBleHumidity           = 0.0f;   // BLE sensor humidity %
  bool     bBleTempValid          = false;  // BLE reading available and non-stale
  uint32_t iBleTempLastMs         = 0;      // Last BLE temperature update timestamp
  uint8_t  iBleSensorCount        = 0;      // Number of active BLE sensors seen
  uint8_t  iBleBattery            = 0;      // Battery level of primary BLE sensor; BLE_BATT_NONE = it has not sent one
  int8_t   iBleRssi               = 0;      // RSSI of primary BLE sensor
};

// PID deadband: fixed 0.1 C as thermo-nova DEADBAND (const.py:16, used at pid.py:187 and :205). No user setting and
// no widening during room-temperature estimation (Sergeant D entry 76, Q26, TASK-1417).
static const float SAT_PID_DEADBAND = 0.1f;
// Kp = (SAT_PID_KP_FACTOR x curve value) / divisor for the main PID (entry 666, Sergeant D) and for the room zone PIDs (entry 668, Robert), one formula for
// every room. Fixed 2.0 instead of the heating curve coefficient; the curve value still follows the coefficient (satCalcHeatingCurve), so a tune step
// still moves Kp, Ki and Kd.
static const float SAT_PID_KP_FACTOR = 2.0f;
// TASK-1517: a target change of 0.05 C or more is a real change (entry 157 reading). 0.0495 rather than 0.05,
// because a 0.05 step is stored as e.g. 21.0499992 and its float difference falls just under 0.05.
static const float SAT_TARGET_CHANGE_MIN_C = 0.0495f;

// thermo-nova drops the last cycle 6 h after it ended (cycles/history.py:48-57,
// LAST_CYCLE_MAX_AGE_SECONDS = 6*3600 in cycles/const.py:14). The firmware keeps
// state.sat.eLastCycleClass for the control paths; the reporting paths ask here.
// --- satLastCycleExpired begin
static const uint32_t SAT_LAST_CYCLE_MAX_AGE_MS = 6UL * 3600UL * 1000UL;
static inline bool satLastCycleExpired(uint32_t nowMs, uint32_t endMs, bool haveCycle)
{
  if (!haveCycle) return true;
  return (uint32_t)(nowMs - endMs) > SAT_LAST_CYCLE_MAX_AGE_MS;
}
// --- satLastCycleExpired end

// Last cycle class as the reporting paths (MQTT, REST, WS, debug, flame status) show it.
static inline SATCycleClass satReportedLastCycleClass(const SATRuntimeSection& s, uint32_t nowMs)
{
  return satLastCycleExpired(nowMs, s.iLastCycleEndMs, s.eLastCycleClass != SAT_CYCLE_NONE)
           ? SAT_CYCLE_NONE : s.eLastCycleClass;
}

//====================================================================
//=== settings.sat — persisted SAT configuration ===
//====================================================================

// TASK-508: BLE roster size — persistent storage for self-discovery + labels.
// 8 slots: typical setup is 1 active sensor + ~7 visible neighbours. See
// SATSection sBleMac/sBleLabel below and SATble.ino _bleRuntime[].
#define SAT_BLE_MAX_ROSTER 8
#define BLE_BATT_NONE 0xFF   // TASK-3864: a BLE sensor that has not sent its battery level; also in the remote telemetry

// TASK-3011 (Robert, follow-up A): the primary room temperature source (SATroomsource). auto = the fixed order
// pinned BLE > areas > external > thermostat; another value puts that source first, the rest follow in the auto order.
static const uint8_t SAT_ROOMSRC_AUTO       = 0;
static const uint8_t SAT_ROOMSRC_THERMOSTAT = 1;
static const uint8_t SAT_ROOMSRC_EXTERNAL   = 2;
static const uint8_t SAT_ROOMSRC_BLE        = 3;
static const uint8_t SAT_ROOMSRC_AREAS      = 4;
static const uint8_t SAT_ROOMSRC_MAX        = 4;

// TASK-1279: SAT DHW setpoint range. A setpoint below SAT_DHW_SETPOINT_MIN means
// inactive (SAT sends no SW=); the settings clamp caps it at SAT_DHW_SETPOINT_MAX.
#define SAT_DHW_SETPOINT_MIN 30
#define SAT_DHW_SETPOINT_MAX 60
// TASK-1373: user Max flow setpoint (MaxTSet) slider. 0 = not chosen; the settings clamp caps it at
// SAT_MAXTSET_MAX, the slider falls back to MIN..MAX when the boiler reports no MsgID 49 bounds.
#define SAT_MAXTSET_MIN 20
#define SAT_MAXTSET_MAX 80
// A user value is 0 (not chosen) or at least SAT_MAXTSET_MIN; 1..19 is a typo and is rejected (NaN fails both tests).
static inline bool satMaxTSetInputOk(float v) { return v == 0.0f || v >= (float)SAT_MAXTSET_MIN; }
// TASK-3269 (Sergeant D entries 561, 595, 596): the minimum start setpoint, the lowest control setpoint at which the boiler starts. One value
// for every heating system. Range: SAT_MIN_SETPOINT (SATcontrol.ino) to SAT_MAXTSET_MAX, the bounds of the max flow setpoint setting; default 22.
#define SAT_MINSTART_MIN 10
#define SAT_MINSTART_MAX SAT_MAXTSET_MAX
#define SAT_MINSTART_DEFAULT 22.0f

struct SATSection {
  bool     bEnabled           = false;
  uint8_t  iHeatingSystem     = SAT_HSYS_AUTO; // SATHeatingSystem: auto/radiators/underfloor (heat_pump=legacy, migrated to iHeatingSource)
  uint8_t  iHeatingSource     = SAT_SRC_AUTO;  // SATHeatingSource: auto/gas_boiler/heat_pump/hybrid (TASK-891.8)
  uint16_t iHpCycleSeconds    = 1800;          // Heat-pump PWM cycle length (period): 1800s=2/hr (default), 2400s=1.5/hr (entries 40/50, TASK-1366), 3600s=1/hr (entry 228, TASK-1557) or 10800s (entry 195)
  float    fTargetTemp        = 20.0f;  // Default room target °C
  float    fHeatingCurveCoeff = 2.0f;   // Heating curve coefficient; 2.0 as thermo-nova const.py:182 (Sergeant D entry 24, TASK-1347). A stored value is kept
  uint16_t iControlInterval   = 30;     // Control loop interval (seconds)
  bool     bUseExternalTemp   = false;  // Prefer MQTT-pushed indoor temp over OT msg 24
  float    fPresetComfort     = 21.0f;  // Preset: Comfort
  float    fPresetEco         = 18.0f;  // Preset: Eco
  float    fPresetAway        = 15.0f;  // Preset: Away
  float    fPresetSleep       = 16.0f;  // Preset: Sleep
  float    fPresetActivity    = 10.0f;  // Preset: Activity (used by window detection)
  float    fPresetHome        = 18.0f;  // Preset: Home (standard at-home temperature)
  uint8_t  iMaxRelModulation  = 100;    // Max relative modulation 0-100% (MM= command)
  int16_t  iPreSatMaxTSet     = 0;      // TASK-1541: boiler MsgID 57 value before SAT's first SH=, kept until SAT's switch-off restores it (0 = nothing pending); not a user setting
  int16_t  iPreSatDhwSet      = 0;      // TASK-1541: same for MsgID 56 / SW=
  float    fPwmSwitchMargin   = 3.0f;   // TASK-3151.3, Robert 2026-11-28 + ADR-306: continuous->PWM when flow - requested >= this for 60 s, and the end-of-cycle OVERSHOOT verdict; thermo-nova's 3.0 (cycles/const.py:10)
  float    fModSupDelay       = 20.0f;  // Modulation suppression delay (seconds)
  float    fModSupOffset      = 1.0f;   // Modulation suppression offset (°C below setpoint)
  float    fDhwSetpoint       = 0.0f;   // DHW setpoint (0=inactive, 30-60°C)
  float    fMaxTSetUser       = 0.0f;   // TASK-1373: user Max flow setpoint (MaxTSet) °C, 0 = not chosen (SAT uses its default and sends no SH=)
  float    fMinStartSetpoint  = SAT_MINSTART_DEFAULT;   // TASK-3269 (entries 561, 595, 596): lowest control setpoint at which the boiler starts, °C, 10-80, default 22; floors the CS only until the flame lights (used by satMinStartFloor() and satPreFlameCarryFloor() in SATcontrol.ino, TASK-3513)
  bool     bDhwEnabled        = false;  // Enable DHW control in standalone/fallback mode
  bool     bDhwEnable         = true;   // TASK-516: master DHW enable (HW= command). Only acted on when boiler reports MsgID 3 HB3=1 (storage tank). Default true keeps boiler-default DHW enabled.
  bool     bPushSetpoint      = false;  // Push SAT target to thermostat display (TC= command)
  bool     bFollowThermostat  = false;  // A thermostat room setpoint change (MsgID 16) becomes the SAT target (TASK-1259). Units with no stored SATfollowthermostat get bPushSetpoint (readSettings); a stored value wins, except once, at the next real SAT enable with a thermostat present (entry 648, bEnabledOnce)
  bool     bEnabledOnce       = false;  // TASK-3340 AC4 (entries 648, 652, 653, 660, 663): stored flag SATenabledonce, set at every SAT enable that hears a thermostat line (not in the boot window before the first one); the first enable with a thermostat present also switches follow-thermostat on. Internal: settings.ini only, not in REST, MQTT or the web UI
  bool     bCurveSelfTune     = true;   // TASK-1525 (ADR-205, entry 176): the heating curve self-tune may change fHeatingCurveCoeff; it decides after every counted hour (ADR-260, TASK-1889). With a valid clock the step is sized 0.05-0.20 on the day-part balanced offset of the last 12 counted hours (ADR-320, TASK-3237); without a clock it steps 0.05. A change empties the 12-counted-hour window (SATcontrol.ino satTuneCloseDay), so two changes are at least 12 counted hours apart. Default on
  bool     bFireplaceMode     = false;  // TASK-1374 (entry 49): SAT heats on the heating curve only, P/I/D 0, as with a missing room temperature. For a home whose sensor room has its own stove or air conditioner. Default off
  bool     bMqttFallback      = false;  // Opt-in (TASK-1345): SAT takes over (state.sat.bFallbackActive, never settings.sat.bEnabled) once MQTT has been lost for more than 5 minutes. Default off
  uint8_t  iConfirmTimeoutMin = 0;      // ADR-439: minutes without a confirmation of an outside controller before SAT is switched off, 0 = off, else 2 to 240
  uint8_t  iStopReason        = 0;      // ADR-439: why SAT is off, 1 = the confirmation was missing, 0 = none; not a user setting
  float    fFlameOffOffset    = 18.0f;  // Flame-off hold offset above return temp during PWM (Python flame_off_setpoint_offset_celsius=18.0): primes the boiler for fast, clean re-ignition
  bool     bWindowDetection   = false;  // Enable window open detection via MQTT
  uint16_t iWindowMinOpenSec  = 60;     // Minimum seconds window must stay open before action
  bool     bOvershootProtection = true; // PWM ON-phase CS override: return+offset hold then flow-offset (thermo-nova overshoot_protection; TASK-1268). The OFF phase sends CS=10 with or without it (Sergeant D entry 230, TASK-1412.6; one exception: bCsNotDeliveredSeen, TASK-3945)
  float    fFlowOffset        = 2.0f;   // Continuous mode: max setpoint drop from boiler temp
  float    fTargetTempStep    = 0.5f;   // Target temperature UI step size (0.1-1.0)
  float    fMinPressure       = 0.8f;   // Pressure alarm: minimum bar
  float    fMaxPressure       = 2.5f;   // Pressure alarm: maximum bar
  float    fMaxPressureDrop   = 0.3f;   // Pressure alarm: max bar/hour drop rate
  uint8_t  iManufacturer      = SAT_MFR_AUTO; // User-confirmed manufacturer (0=auto-detect)
  // Weather data (Open-Meteo API, Task #50)
  bool     bWeatherEnable     = false;  // Enable weather data fetching
  // Latitude and longitude moved to settings.location (Locationtypes.h, TASK-3341, ADR-336)
  uint16_t iWeatherInterval   = 900;    // Poll interval in seconds (default 15 min, min 5 min)
  // Power/energy (Task #45)
  float    fBoilerCapacity    = 24.0f;  // Boiler capacity in kW (for power calculation). 24.0 (the default) counts as not typed. A maximum in MsgID 15 wins and is saved here (TASK-3784)
  float    fDhwCapacity       = 0.0f;   // Capacity in kW while the boiler reports DHW active (0 = use fBoilerCapacity)
  float    fBoilerMinPower    = 0.0f;   // Lowest burner output in kW (TASK-3730). 0 = unknown: an estimate. A minimum in MsgID 15 wins and is saved here (TASK-3784)
  // Gas consumption estimation (Task #232)
  float    fBoilerRatedKW     = 0.0f;   // Rated boiler input in kW: enables the gas estimate (>0) and caps it (0=disabled)
  float    fBoilerEfficiency  = 0.92f;  // Boiler efficiency (0.0-1.0, default 0.92)
  // Gas consumption in m3/h at minimum and maximum modulation (TASK-1484). sat/consumption
  // is published only when both are > 0 (thermo-nova sensor.py:62-66).
  float    fMinConsumption    = 0.0f;   // m3/h at 0% modulation (0..8, 0 = off)
  float    fMaxConsumption    = 0.0f;   // m3/h at 100% modulation (0..8, 0 = off)
  // Preset sync (Task #46) — broadcast preset changes to secondary entities
  bool     bPresetSync        = false;         // Sync preset to secondary entities via MQTT
  char     sPresetSyncTopic[65] = "";          // MQTT topic for preset sync
  // Simulation mode (Task #37) — test SAT without a real boiler
  bool     bSimulation        = false;  // Enable simulation mode
  float    fSimHeatRate       = 0.5f;   // Room heating rate C/min
  float    fSimCoolRate       = 0.1f;   // Room cooling rate C/min
  // Thermal drop learning (Task #21) — learned building thermal decay coefficient
  float    fThermalCoeff      = 0.05f;  // Learned thermal drop coefficient (C/hr per C delta)
  // Solar gain compensation (Task #23)
  bool     bSolarGainEnable   = false;  // Enable solar gain compensation
  float    fSolarMinRiseRate  = 0.6f;   // Minimum indoor rise rate (C/hr) to trigger (Python CONF_SOLAR_GAIN_MIN_RISE_PER_HOUR=0.6)
  float    fSolarSetpointOffset = 2.0f; // Setpoint reduction during solar gain (C)
  float    fSolarMinElevation = 12.0f;  // Minimum sun elevation for solar gain activation (degrees, Task #68)
  // Summer simmer (Task #24) — auto-disable heating when outdoor temp stays warm
  bool     bSummerSimmer      = false;  // Enable summer simmer auto-disable
  float    fSummerThreshold   = 18.0f;  // Outdoor temp threshold for summer mode (C)
  uint8_t  iSummerMinHours    = 6;      // Consecutive hours above threshold to trigger
  // Multi-area room temperature (Task #25)
  bool     bMultiArea         = false;  // Enable multi-area weighted temperature
  uint8_t  iMultiAreaCount    = 0;      // Number of configured areas (0-4)
  float    fAreaWeight[4]     = {1.0f, 1.0f, 1.0f, 1.0f};  // Weight per area
  // SAT Python parity settings (Task #82)
  float    fMaxSetpoint        = 65.0f; // Global safety ceiling for all heating systems (Python MAXIMUM_SETPOINT)
  uint32_t iSensorMaxAgeS     = 300;   // TASK-3771: max age of the external (MQTT/REST) room temperature in seconds; was 21600
  uint32_t iPvSurplusMaxAgeS  = 21600; // TASK-3771: max age of the PV surplus in seconds (6 h), its own limit
  bool     bErrorMonitoring   = false; // Enable detailed error stats tracking
  uint8_t  iHeatingMode       = 0;     // 0=COMFORT, 1=ECO
  uint8_t  iCyclesPerHour     = 3;     // Target cycles per hour (3 or 4)
  uint8_t  iAfterStop         = 0;     // TASK-3738 (ADR-374), experimental: after a stop that paused PWM, 0 = continue in PWM, 1 = start in continuous
  float    fValveOffset       = 0.0f;  // Offset for TRV valve position detection (-1 to 1)
  bool     bSolarFreezeIntegral = true; // Freeze PID integral during solar gain compensation
  // LittleFS persistence (Task #237)
  uint16_t iSatFlushThresholdH = 24;   // Hours offline before short-lived SAT data is auto-flushed on next enable
  // Multi-zone PID (Task #233)
  uint8_t  iZoneCount          = 0;    // Number of EXTRA rooms next to the main room (0-4, default 0 = no extra rooms; entry 459, entry 503)
  uint16_t iZoneTimeoutS       = 300;  // Seconds without update before zone is considered inactive (default 5 min)
  // TASK-587: DS18B20 sensor-to-SAT-area mapping (area 0..3)
  // Area sensor reference: either a Dallas address (16 hex chars) or a BLE MAC
  // ("AA:BB:CC:DD:EE:FF", 17 chars), so the field is sized for the wider of the two.
  // Empty = unmapped. Widened from [17] for TASK-1153; Dallas-only values load
  // unchanged. Which source owns an area follows from the value's own shape, so an
  // area always has exactly one writer.
  char sSensorArea[4][18] = {{0}};
  // PV-surplus setpoint boost (TASK-640)
  bool     bPvBoostEnabled        = false;   // Enable PV-surplus boost
  uint16_t iPvBoostThresholdW     = 1500;    // Surplus threshold in W (100-10000)
  uint16_t iPvBoostHoldS          = 120;     // Hold-time before boost activates (30-600 s)
  float    fPvBoostDeltaC         = 1.5f;    // Temperature boost delta °C (0.5-5.0)
  float    fPvBoostMaxIndoorC     = 23.0f;   // Indoor max during boost (18.0-28.0 °C)
  uint16_t iPvBoostMaxDurationMin = 240;     // Max continuous boost (30-1440 min)
  // BLE temperature sensor (Task #20). ESP-abstraction Tier 2 (TASK-742):
  // persisted unconditionally so settings.json round-trips across platforms
  // (zero/empty on ESP8266, which has no BLE radio). ~360 B of settings/RAM on
  // ESP8266 — matches the already-unconditional remainder of SATSection.
  bool     bBleEnable         = true;          // TASK-975: BLE is allowed by default on boards with PSRAM; the scanner starts only when it is used (bleNeeded(), SATble.ino). Without PSRAM a fresh install starts with BLE off (TASK-1693, applyBleNoPsramDefault()). Existing installs keep their persisted value.
  bool     bBleRiskAck        = false;         // TASK-995: on a NO-PSRAM board, BLE only actually scans once the user has accepted the instability risk (PSRAM boards ignore this — psramFound() gates instead). See bleActive() in SATble.ino.
  bool     bBleFailover       = false;         // TASK-762, TASK-3011: when the pinned sensor (sBleMAC) goes stale, fall back to a fresh sensor the user assigned to an area. Default off (Robert, Q2 A)
  uint8_t  iRoomSource        = 0;             // TASK-3011: SAT_ROOMSRC_* primary room temperature source, default auto (0)
  bool     bBlePinNotice      = false;         // TASK-3011 (Q3 C): the pin was kept by the upgrade migration and the user has not confirmed it yet: SAT page + log show "SAT uses BLE sensor <name>: confirm or change". Internal, cleared by any SATblemac write.
  char     sBleMAC[18]        = "";            // The BLE sensor that drives SAT (TASK-3011: empty = no BLE sensor drives SAT)
  uint16_t iBleInterval       = 30;            // Publish/state-update cadence (sec, 10-300). NOT scan rate: TASK-494 made the BLE scan continuous to match OT-Thing.
  // TASK-895: BLE name picker + name-prefix filter. sBleNamePrefix narrows the
  // roster by advertised BLE name (empty = off, admit all = current behaviour).
  // bBleNameFilterIngest promotes the prefix from a UI-display filter to a
  // roster-ingestion gate. Only CONFIRMED mismatches (name known AND not a
  // prefix match) are rejected/hidden; an empty/unknown name is always
  // admitted/shown. The advertised names themselves are runtime-only
  // (SATble.ino BLERuntime.sName) and never persisted.
  char     sBleNamePrefix[24]   = "";          // Name-prefix filter (case-insensitive; empty = off)
  bool     bBleNameFilterIngest = false;       // false = display filter only; true = also gate roster ingestion
  // TASK-508: BLE sensor self-discovery roster (max SAT_BLE_MAX_ROSTER known
  // sensors). sBleMac/sBleLabel are persistent here; runtime data (temp,
  // rssi, age, discovery flags) lives in SATble.ino's _bleRuntime[] array
  // indexed by the same slot. The 'selected' sensor is sBleMAC above
  // (one of these 8 entries when set; kept for backward compatibility).
  char     sBleMac[SAT_BLE_MAX_ROSTER][18]   = {{0}};   // Known sensor MACs (uppercase AA:BB:..)
  char     sBleLabel[SAT_BLE_MAX_ROSTER][24] = {{0}};   // User-friendly names ("Woonkamer")
  char     sBleBindkey[SAT_BLE_MAX_ROSTER][33] = {{0}}; // TASK-930 Phase 2: per-slot Xiaomi MiBeacon v4/v5 bindkey (32 lowercase hex + NUL; empty = none). SECRET — masked in REST GET + logs, like httppasswd.
  uint8_t  iBleRosterCount                   = 0;       // Count of populated slots
  static_assert(sizeof(sBleLabel[0]) <= 100, "label too long for settingStuff line buffer");
  static_assert(sizeof(sBleBindkey[0]) == 33, "bindkey buffer must be 32 hex + NUL");
};
