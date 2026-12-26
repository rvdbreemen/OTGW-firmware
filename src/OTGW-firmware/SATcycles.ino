/*
***************************************************************************
**  Module   : SATcycles.ino
**  Description: Cycle tracker and classifier for SAT
**
**  Ported from SAT Python custom component (releases/thermo-nova) cycles/
**  Original SAT component by Alex Wijnholds (https://github.com/Alexwijn/SAT)
**  SAT concept and algorithm design by George Dellas
**
**  Monitors flame ON/OFF transitions, builds per-cycle metrics,
**  and classifies each completed cycle to drive PWM auto-switching.
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**  TERMS OF USE: GNU GPLv3. See bottom of OTGW-firmware.h
***************************************************************************
*/

// Per-module conditional debug — toggle with key '5' in telnet debug menu
#define SATDebugTf(fmt, ...)  DEBUG_GATED(bSAT, DBGREC_SAT, DebugTfX, fmt,  ##__VA_ARGS__)
#define SATDebugTln(s)        DEBUG_GATED(bSAT, DBGREC_SAT, DebugTlnX, s)
#define SATDebugf(fmt, ...)   DEBUG_GATED(bSAT, DBGREC_SAT, DebugfX, fmt,   ##__VA_ARGS__)
// High-volume SAT trace (per pass, PID detail), key '8', default off (TASK-1521)
#define SATTraceTf(fmt, ...)  DEBUG_GATED(bSATTrace, DBGREC_SATTRACE, DebugTfX, fmt, ##__VA_ARGS__)
#define SATTraceTln(s)        DEBUG_GATED(bSATTrace, DBGREC_SATTRACE, DebugTlnX, s)

// --- Cycle Kind & Phase enums are in OTGW-firmware.h ---

// --- Cycle Constants ---
static const uint32_t SAT_CYCLE_MIN_SAMPLES        = 3;       // a cycle with fewer 1 Hz samples is not recorded (tracker.py:98-100, minimum_samples_per_cycle, TASK-1588)
// The one overshoot margin is settings.sat.fPwmSwitchMargin (default 3.0C = Python OVERSHOOT_MARGIN_CELSIUS, ADR-306): the switch to PWM,
// the end-of-cycle OVERSHOOT verdict and the overshoot seconds of the cycle statistics all use it
static const float    SAT_OVERSHOOT_SUSTAIN_SEC     = 60.0f;   // Sustained overshoot (cycle classifier streak)
// TASK-2005, Sergeant D entry 407 (supersedes entry 327's 1.5 C / 30 s; thermo-nova 3.0 C / 60 s, cycles/const.py:10,
// const.py:21): continuous -> PWM when flow - requested >= settings.sat.fPwmSwitchMargin (default 3.0 since TASK-3151.3, ADR-306) for 60 s.
static const uint32_t SAT_OVERSHOOT_SUSTAIN_MS      = 60000UL;  // Sustained overshoot before PWM switch (satCycleCheckOvershootSwitch)
static const float    SAT_UNDERSHOOT_MARGIN_C       = 3.0f;    // Below-setpoint margin for underheat (Python UNDERSHOOT_MARGIN_CELSIUS=-3.0, cycles/const.py:11)
// TASK-3008 (Sergeant D entry 448, replaces entry 342): the PWM -> continuous underheat exit is thermo-nova's own: the flow at least
// SAT_UNDERSHOOT_MARGIN_C under the requested setpoint for 180 s (heating_control.py:330-344, UNDERHEAT_SUSTAIN_SECONDS const.py:22).
// The same margin feeds the cycle classifier.
static const uint32_t SAT_UNDERHEAT_SUSTAIN_MS      = 180000UL; // Flow <= request - 3.0 C before the continuous switch
// TASK-3151.4 point a (Robert 2026-11-28 "align to 5.1.0"; Alexwijn/SAT 5.1.0 heating_control.py:446, :481-486, HEATER_STARTUP_TIMEFRAME
// const.py:17): the underheat count only runs once the flame has burned this long, so the flow reflects the burner's output and the cool
// water at the start of every PWM ON phase is not read as underheat. Earliest underheat exit: about 360 s after ignition. This is the gate
// TASK-3008 (entry 456, Sergeant D, 2026-11-21) had and ADR-305 removed on 2026-11-28 to follow 7beaaf5; it comes back with 5.1.0.
static const uint32_t SAT_UNDERHEAT_FLAME_MIN_MS    = 180000UL;
static const uint32_t SAT_SATURATION_SUSTAIN_MS     = 300000UL; // Sustained saturation before continuous switch
// TASK-3151.4 point k (Alexwijn/SAT 5.1.0 cycles/classifier.py:47-49, HEATER_STARTUP_TIMEFRAME const.py:17): a PWM cycle shorter than this with an
// underheat verdict is UNCERTAIN, not UNDERHEAT: the water had no time to warm up, so it is no reason to end PWM. The continuous branch has no such test.
static const float    SAT_UNDERHEAT_VERDICT_MIN_SEC = 180.0f;
static const uint32_t SAT_DHW_OVERSHOOT_GUARD_MS    = 300000UL; // 300s guard: no overshoot count and no PWM exit count during/after DHW (heating_control.py:272-274, :313-315)

// --- Per-hour PWM start counter (rolling 60-minute window, Task #203, TASK-1401) ---
// Holds PWM's own ON-phase starts only (thermo-nova pwm.py:159-160; Sergeant D entry 59): hot-water
// ignitions and relights are not recorded. The gas limit is 3 or 4 per hour, but a heat pump has none (entry 81)
// and PWM entries are never held, so the ring holds 16 (TASK-1425): cycles_this_hour reports up to 16.
static const uint8_t SAT_MAX_CYCLES_PER_HOUR = 16;
static uint32_t _hourCycleTs[SAT_MAX_CYCLES_PER_HOUR]; // millis() of each PWM ON-phase start
static uint8_t  _hourCycleHead  = 0;  // next write position
static uint8_t  _hourCycleCount = 0;  // valid entries (0..SAT_MAX_CYCLES_PER_HOUR)

// --- Rolling 4-hour cycle window (Task #227) ---
// SAT_WIN4H_SIZE and SATWindowRecord are defined ahead of all .ino files
// (the size in boards.h, the record struct in SATtypes.h).
static const uint32_t SAT_WIN4H_SPAN_MS = 4UL * 3600UL * 1000UL; // 4 hours in ms

static SATWindowRecord _win4h[SAT_WIN4H_SIZE];
static SAT_RING_IDX_T  _win4hHead  = 0;   // next write position
static SAT_RING_IDX_T  _win4hCount = 0;   // valid entries (0..SAT_WIN4H_SIZE)
static volatile bool   _win4hFlushPending = false;   // satFlushCycleWindow() asked for an empty window; the loop task empties it

// --- Rolling 24-hour DAILY window (TASK-891.4, Python DAILY_WINDOW_SECONDS) ---
// HEAP DISCIPLINE (AC#6): a full per-cycle 24h ring at 4h-window density would be
// ~6x the 4h ring (~52 KB on ESP32) and blow the 40k heap floor. Instead the daily
// window is a REDUCED-RESOLUTION aggregate: 24 coarse hourly buckets holding running
// counts/sums only. Duty and the overshoot/underheat/long-cycle fractions are exact
// from these sums; per-cycle percentiles and the true median-on-duration are DROPPED
// (documented reduction — the 4h window still carries full-depth percentiles).
// Cost: SAT_DAILY_BUCKETS * sizeof(SATDailyBucket) = 24 * 16 = 384 bytes static DRAM.
static const uint32_t SAT_DAILY_BUCKET_MS = 3600UL * 1000UL; // 1-hour bucket granularity
static const uint8_t  SAT_DAILY_BUCKETS   = 24;              // 24 buckets => 24h rolling window
static const float    SAT_LONG_CYCLE_SEC  = 600.0f;         // >= this on-time counts as a "long" cycle (Python TARGET_MIN_ON_TIME_SECONDS)

struct SATDailyBucket {
  uint32_t bucketIdx;    // millis()/SAT_DAILY_BUCKET_MS this bucket represents (0 = empty slot)
  uint16_t nCycles;      // cycles ending in this bucket-hour
  uint16_t nOvershoot;   // of which classified OVERSHOOT
  uint16_t nUnderheat;   // of which UNDERHEAT or UNDERHEAT_PWM
  uint16_t nLong;        // of which on-time >= SAT_LONG_CYCLE_SEC
  uint32_t sumOnMs;      // total flame-on ms
};
static SATDailyBucket _daily[SAT_DAILY_BUCKETS];
static uint8_t        _dailyHead  = 0;   // next write position
static uint8_t        _dailyCount = 0;   // valid buckets (0..SAT_DAILY_BUCKETS)

// Forward decl: satGetColdSetpoint() is static in SATcontrol.ino (compiled before
// this file in the single-TU concatenation). Declared here so a linkage surprise
// surfaces at compile time rather than silently.
static float satGetColdSetpoint();

// TASK-891.4 classifier / shape-metric constants
static const float SAT_IN_BAND_MARGIN_C     = 1.0f;   // |flow - control_sp| <= this => in-band (Python IN_BAND_MARGIN_CELSIUS)
static const float SAT_SHAPE_WARMUP_SEC     = 60.0f;  // shape metrics ignore the first N s of a cycle (Python effective_warmup cap = min(60, 0.25*duration); streaming approx uses the 60s cap)

// Accumulator for flow-return delta during active cycle
static float    _cycle_sumFlowRetDelta = 0.0f;
static uint16_t _cycle_deltasamples   = 0;

// --- Per-cycle flow temperature sample buffer (Task #225, p90/p10 classifier) ---
// SAT_FLOW_SAMPLE_SIZE is board-defined in boards.h (64 on ESP8266, 256 on ESP32).
static float    _flow_samples[SAT_FLOW_SAMPLE_SIZE];
static SAT_RING_IDX_T _flow_sampleHead  = 0;  // next write position (ring)
static SAT_RING_IDX_T _flow_sampleCount = 0;  // valid sample count (0..SAT_FLOW_SAMPLE_SIZE)
static uint8_t  _flow_logTick = 0;            // rate limit of the 'SAT sample' debug line

// --- Tail ring buffer for end-of-cycle 180s classification window ---
// Sampled at 1Hz for a true time-based window, independent of loop rate.
// SAT_TAIL_SAMPLE_SIZE is board-defined in boards.h (64 on ESP8266, 180 on ESP32).
// The flow of these seconds is the newest part of _flow_samples[] (TASK-3741): both rings take their sample at the same two
// places, so the k-th newest entry of one is the k-th newest of the other. _tailFlow() reads it.
static_assert(SAT_TAIL_SAMPLE_SIZE <= SAT_FLOW_SAMPLE_SIZE, "the tail is read from the flow ring");
static uint8_t  _tail_sampleHead  = 0;
static uint8_t  _tail_sampleCount = 0;
static uint32_t _tail_lastSampleMs = 0;
// Control-setpoint error per tail sample (TASK-1405, entry 36), one slot per tail second:
// flow minus the control setpoint (state.sat.fFinalSetpoint) at that second, as thermo-nova's
// flow_control_setpoint_error (cycles/tracker.py:267-271, sample.control_setpoint from
// heating_control.py:255). int16 hundredths of a degree (+-327 C), 2 bytes per sample;
// SAT_TAIL_CTRL_ERR_NONE marks a second without a control setpoint (thermo-nova: None, left out
// of the percentile, tracker.py:243-250).
static const int16_t SAT_TAIL_CTRL_ERR_NONE = INT16_MIN;
static int16_t  _tail_ctrlErr[SAT_TAIL_SAMPLE_SIZE];
// PID requested setpoint per tail sample (TASK-1585, entry 245, Q-PARITY-5 A), one slot per tail second:
// _sat_requestedSetpoint at that second, as thermo-nova's sample.requested_setpoint (cycles/tracker.py:
// 273-277, :279-283). int16 hundredths of a degree, 2 bytes per sample (180 slots = 360 B, static);
// SAT_TAIL_CTRL_ERR_NONE marks a second without a requested setpoint (value <= 0; thermo-nova: None,
// left out of the percentile, tracker.py:243-250).
static int16_t  _tail_reqSp[SAT_TAIL_SAMPLE_SIZE];

// --- Current Cycle State ---
static bool     _cycle_flameOn          = false;
static uint32_t _cycle_flameOnStartMs   = 0;
static uint32_t _cycle_flameOffStartMs  = 0;
static float    _cycle_maxFlowTemp      = 0.0f;
static float    _cycle_minFlowTemp      = 999.0f;
static float    _cycle_setpointAtStart  = 0.0f;
static float    _cycle_overshootSec     = 0.0f;
static uint32_t _cycle_lastSampleMs     = 0;
// Cycle kind and hot-water-in-tail inputs, counted at 1 Hz in satCycleSample() (TASK-1387).
// uint32_t: a cycle of more than 65535 s (18 h of continuous burn) must not wrap the counters.
static uint32_t _cycle_dhwSamples       = 0;   // samples with DHW active (Statusflags bit 2), tracker.py:103
static uint32_t _cycle_chSamples        = 0;   // samples with CH enabled and no DHW, tracker.py:104
static uint32_t _cycle_totalSamples     = 0;   // total 1 Hz samples this cycle (tracker.py sample_count)
static uint32_t _cycle_lastDhwMs        = 0;   // time of the last DHW sample, ms after flame-on (DHW-in-tail test; valid while _cycle_dhwSamples > 0)
static SATCyclePhase _cycle_phase       = SAT_CP_IDLE;
static uint32_t _cycle_phaseStartMs     = 0;

// --- TASK-891.4: per-cycle shape metrics (AC#4) + off-with-demand (AC#5) ---
// Accumulated in satCycleSample() (post-warmup), snapshotted to state.sat at flame-off.
static float    _cycle_timeInBandSec    = 0.0f;   // sum of intervals with |flow - control_sp| <= SAT_IN_BAND_MARGIN_C
static float    _cycle_totalOvershootSec = 0.0f;  // sum of intervals with (flow - control_sp) >= overshoot margin
static float    _cycle_overshootStreakSec = 0.0f; // current contiguous overshoot run length
static float    _cycle_timeToFirstOvershootSec = -1.0f;     // -1 = none yet
static float    _cycle_timeToSustainedOvershootSec = -1.0f; // -1 = none yet
static uint32_t _cycle_lastFlameOffMs   = 0;      // millis() of the previous flame-off edge (for off-with-demand gating)
// false from satCycleInit() until a flame-off sample or a flame-off edge is seen: a flame already burning when SAT starts has an
// unknown first off gap, as thermo-nova's None (tracker.py:144-145); that gap is left out of the 4 h average and the duty EMA.
static bool     _cycle_offGapKnown      = false;
static const uint32_t SAT_OFF_GAP_UNKNOWN = 0x1FFFFFFFUL;   // offDurationMs (29 bits) of a cycle whose preceding off gap is unknown

// --- Sustained State Detection ---
// The three sustained timers (overshoot -> PWM, underheat and saturation -> continuous) each hold a running flag
// and the start of the first qualifying sample, in the time base of the control tick (tickMs, one millis() read per
// tick; Sergeant D entries 86 Q46 B, 95 Q46b, 109): millis() is never read here. They are counted as thermo-nova
// sustained_runtime() does (helpers.py:51-56; entry 41): the first sample only starts the timer.
static bool     _sustain_overshootRunning = false;
static uint32_t _sustain_overshootStartMs = 0;
static bool     _sustain_underheatRunning = false;
static uint32_t _sustain_underheatStartMs = 0;
static bool     _sustain_saturationRunning = false;
static uint32_t _sustain_saturationStartMs = 0;
// Entry 428 (changes entry 89): at most one PWM ON start counts per flame. A PWM ON that begins with the flame off is a start
// attempt and always counts; one that begins with the flame burning (a PWM re-entry inside a burn) counts only when no start
// was counted for that flame yet (satCycleCountPwmStartThisFlame, called from satPwmBeginOn).
static bool     _cycle_burnPwmCounted = false;

// Public: the flame went out (satCycleOnFlameChange): the next flame's first PWM ON counts toward the hourly limit.
void satCycleNoteBurnEnd()
{
  _cycle_burnPwmCounted = false;
}

// Public (entry 428): true when this PWM ON start counts toward the hourly limit.
bool satCycleCountPwmStartThisFlame(bool flameOn)
{
  if (flameOn && _cycle_burnPwmCounted) return false;
  _cycle_burnPwmCounted = true;
  return true;
}
// End of the last draw: the loop pass that saw the boiler DHW-active bit drop, or the tick time of the last control
// tick with the bit set; only meaningful once a draw has been seen (_sustain_dhwSeen), so the guard is inactive from
// boot until the first draw.
static uint32_t _sustain_dhwEndMs       = 0;
static bool     _sustain_dhwSeen        = false;
static bool     _sustain_dhwBitPrev     = false;  // the DHW-active bit at the previous loop pass (satCycleNoteDhwBit)

// thermo-nova sustained_runtime() (helpers.py:51-56): a timer that is not running, or whose start lies after the
// tick (clock went back), starts at tickMs with elapsed 0 and never fires on that sample. Otherwise the elapsed
// time is tickMs - start, and the condition has been sustained once it reaches limitMs. No dt and no gap
// bail-out: a long gap between two ticks counts in full.
static bool satSustainedFor(bool &running, uint32_t &startMs, uint32_t tickMs, uint32_t limitMs)
{
  if (!running || (int32_t)(tickMs - startMs) < 0) {
    running = true;
    startMs = tickMs;
    return false;
  }
  return (uint32_t)(tickMs - startMs) >= limitMs;
}

// Hot water now, or within 300 s of its end (heating_control.py:272-274 for the overshoot switch, :313-315 for
// the PWM exits; entry 108). Measured on the tick clock, like the timers.
static bool satDhwGuardActive(uint32_t tickMs)
{
  return state.sat.bDhwActive ||
         (_sustain_dhwSeen && (uint32_t)(tickMs - _sustain_dhwEndMs) < SAT_DHW_OVERSHOOT_GUARD_MS);
}

// thermo-nova HeatingDemand.heater_state == ON (heating_control.py:64-72) and a request above the cold setpoint (:281-283 for the
// switch, :317-319 for the exits): the valves are open, there is no summer-simmer pause (the firmware's own heater-off path) and the
// requested setpoint is above the cold threshold, the per-system cold setpoint plus its hysteresis (ADR-199; thermo-nova's fixed 22).
// Both sustained rules ask it themselves (TASK-3151.1, Robert 2026-11-28), so they hold whoever calls them. hvac_mode OFF has no
// counterpart: SAT off, a trip and an OpenTherm loss are the OFF control mode, which both rules refuse.
static bool satHeatingDemandOn(float requestedSetpoint)
{
  if (!state.sat.bValvesOpen) return false;
  if (state.sat.bSummerActive && settings.sat.bSummerSimmer) return false;
  return requestedSetpoint > satColdThreshold();
}

// --- EMA Fractions (lightweight sliding window) ---
static float _ema_dutyRatio       = 0.0f;  // fraction of time flame is on
static float _ema_overshootFrac   = 0.0f;  // fraction of cycles with overshoot
static float _ema_underheatFrac   = 0.0f;  // fraction of cycles with underheat
static float _ema_longCycleFrac   = 0.0f;  // fraction of cycles > 600s
static const float EMA_ALPHA      = 0.15f; // decay factor per cycle

// thermo-nova _reset_pwm_disable_guards() (heating_control.py:525-528): clear the sustained overshoot,
// underheat and saturation timers.
void satCycleResetSustainGuards()
{
  _sustain_overshootRunning = false;
  _sustain_underheatRunning = false;
  _sustain_saturationRunning = false;
}

// A control tick without a qualifying sample, and every mode change, clears all three starts: the next
// qualifying sample counts its time from scratch. thermo-nova does the same for hot water (heating_control.py:
// :268-270, :313-315), the DHW guard (:272-274), heater off or a requested setpoint at or below the cold
// setpoint (:276-282, :317-319) and PWM enabled or not (:264-266, :308-311). The other callers are firmware
// choices without a thermo-nova counterpart: boiler fault, summer simmer, and SAT off /
// OT loss / re-enable (thermo-nova keeps the start there: climate.py:544-545 returns before update()). The exit
// starts are cleared here too: a start kept across a skipped tick would count the skipped time (TASK-1420).
void satCycleSkipAutoSwitch()
{
  satCycleResetSustainGuards();
}

// A hot-water tick (the DHW early return of the control loop): refreshes the end of the draw, which arms the
// 300 s guards of satDhwGuardActive(), and clears all three starts. Called with the tick time.
void satCycleNoteDhwTick(uint32_t tickMs)
{
  _sustain_dhwEndMs = tickMs;
  _sustain_dhwSeen = true;
  satCycleResetSustainGuards();
}

// The live boiler DHW-active bit, read on every loop pass before the control tick. When it drops, the end of the draw
// is that moment: thermo-nova stamps hot_water_off_since at the update that sees the transition (device/__init__.py:
// 223-224), so the 300 s guards count from the real end of the draw, also for a draw that began and ended between two
// control ticks (entry 108, TASK-1429). The control tick only refreshes the end while the bit is still set.
void satCycleNoteDhwBit(bool dhwBit, uint32_t nowMs)
{
  if (_sustain_dhwBitPrev && !dhwBit) {
    _sustain_dhwEndMs = nowMs;
    _sustain_dhwSeen = true;
  }
  _sustain_dhwBitPrev = dhwBit;
}

// --- Heating Curve Recommendation (HCR) — buffer declares (Task #228) ---
// Defined here so satCycleInit() can zero them before _hcrIntraMedian() is defined below.

// HCR_DAYS (daily-median ring) and HCR_INTRADAY_SIZE (intra-day sample ring) are
// board-defined in boards.h (ESP-abstraction Tier 3): 7/96 on ESP8266, 30/1440
// on ESP32.
static const float    HCR_THRESHOLD_C   = 0.5f;  // median error threshold (°C)
static const uint8_t  HCR_SUSTAIN_DAYS  = 3;     // consecutive days needed for a recommendation
static const char SAT_HCR_FILE_OLD[] PROGMEM = "/sat_hcr.json";
static const char SAT_HCR_FILE[]     PROGMEM = "/sat/sat_hcr.json";

// Ring buffer of daily median errors (oldest → newest)
static float    _hcr_dailyMedian[HCR_DAYS]; // raw daily medians
static uint8_t  _hcr_head   = 0;            // next write position (HCR_DAYS <= 30, fits uint8)
static uint8_t  _hcr_count  = 0;            // valid entries (0..HCR_DAYS)

// Intra-day sample accumulator: collect (room - target) readings until midnight.
// ESP8266: 96 samples at 15-min intervals = one day. ESP32: 1440 samples at 1-min intervals.
// Stored in thousandths of a degree (TASK-3754): half the RAM of a float, and exact for an error that satPidError() rounds.
static int16_t  _hcr_samples[HCR_INTRADAY_SIZE];
static SAT_RING_IDX_T _hcr_sHead    = 0;    // next write position
static SAT_RING_IDX_T _hcr_sCount   = 0;    // valid samples
static uint32_t _hcr_lastDayNum = 0;        // last calendar day that was committed (time/86400)

//--- Forward declarations for HCR functions ---
static float _hcrIntraMedian();
static int16_t _hcrToMilli(float degrees);
void satHCRSaveState();
void satHCRLoadState();

//=== Initialize cycle tracking ===
void satCycleInit()
{
  _cycle_flameOn = false;
  _cycle_flameOnStartMs = 0;
  _cycle_flameOffStartMs = millis();
  _cycle_maxFlowTemp = 0.0f;
  _cycle_minFlowTemp = 999.0f;
  _cycle_overshootSec = 0.0f;
  satCycleResetSustainGuards();
  // Per-hour counter
  memset(_hourCycleTs, 0, sizeof(_hourCycleTs));
  _hourCycleHead  = 0;
  _hourCycleCount = 0;
  state.sat.iCyclesThisHour = 0;
  // Per-cycle flow sample buffer
  memset(_flow_samples, 0, sizeof(_flow_samples));
  _flow_sampleHead  = 0;
  _flow_sampleCount = 0;
  // Tail ring buffer (180s window)
  memset(_tail_ctrlErr, 0, sizeof(_tail_ctrlErr));
  memset(_tail_reqSp, 0, sizeof(_tail_reqSp));
  _tail_sampleHead  = 0;
  _tail_sampleCount = 0;
  _tail_lastSampleMs = 0;
  // Rolling 4-hour window (Task #227)
  memset(_win4h, 0, sizeof(_win4h));
  _win4hHead  = 0;
  _win4hCount = 0;
  _cycle_sumFlowRetDelta = 0.0f;
  _cycle_deltasamples    = 0;
  state.sat.i4hCycles            = 0;
  state.sat.f4hAvgOnSec          = 0.0f;
  state.sat.f4hAvgOffSec         = 0.0f;
  state.sat.f4hAvgFlow           = 0.0f;
  state.sat.f4hDutyRatio         = 0.0f;
  state.sat.f4hOvershootFraction = 0.0f;
  state.sat.f4hUnderheatFraction = 0.0f;
  state.sat.f4hFlowRetDeltaP50   = 0.0f;
  state.sat.f4hFlowRetDeltaP90   = 0.0f;
  // Rolling 24-hour DAILY window (TASK-891.4)
  memset(_daily, 0, sizeof(_daily));
  _dailyHead  = 0;
  _dailyCount = 0;
  state.sat.i24hCycles            = 0;
  state.sat.f24hDutyRatio         = 0.0f;
  state.sat.f24hOvershootFraction = 0.0f;
  state.sat.f24hUnderheatFraction = 0.0f;
  state.sat.f24hLongCycleFraction = 0.0f;
  // Per-cycle shape metrics + off-with-demand (TASK-891.4)
  _cycle_timeInBandSec               = 0.0f;
  _cycle_totalOvershootSec           = 0.0f;
  _cycle_overshootStreakSec          = 0.0f;
  _cycle_timeToFirstOvershootSec     = -1.0f;
  _cycle_timeToSustainedOvershootSec = -1.0f;
  _cycle_lastFlameOffMs              = millis();
  _cycle_offGapKnown                 = false;
  state.sat.fCycleReqSetpointError        = 0.0f;
  state.sat.fCycleTimeInBandSec           = 0.0f;
  state.sat.fCycleTotalOvershootSec       = 0.0f;
  state.sat.fCycleTimeToFirstOvershoot    = -1.0f;
  state.sat.fCycleTimeToSustainedOvershoot = -1.0f;
  state.sat.fOffWithDemandSec             = 0.0f;
  // Daily median recommendation (Task #228): reset intra-day buffer, keep daily ring intact
  _hcr_sHead  = 0;
  _hcr_sCount = 0;
  strlcpy(state.sat.sHeatCurveRec, "insufficient", sizeof(state.sat.sHeatCurveRec));
}

//=== Per-hour PWM start counter helpers (Task #203, TASK-1401) ===
// Record a PWM ON-phase start timestamp in the rolling 60-minute window.
static void _hourCountRecord(uint32_t nowMs)
{
  _hourCycleTs[_hourCycleHead] = nowMs;
  _hourCycleHead = (_hourCycleHead + 1) % SAT_MAX_CYCLES_PER_HOUR;
  if (_hourCycleCount < SAT_MAX_CYCLES_PER_HOUR) _hourCycleCount++;
}

// Count how many recorded timestamps are still within the last 3600s.
// Walks newest to oldest (the entries are in time order) and evicts the first stale entry and all older
// ones by lowering _hourCycleCount, so after a millis() wrap an old timestamp cannot look recent again.
static uint8_t _hourCountGet(uint32_t nowMs)
{
  for (uint8_t i = 0; i < _hourCycleCount; i++) {
    uint8_t idx = (_hourCycleHead + SAT_MAX_CYCLES_PER_HOUR - 1 - i) % SAT_MAX_CYCLES_PER_HOUR;
    if ((nowMs - _hourCycleTs[idx]) >= 3600000UL) {
      _hourCycleCount = i;
      break;
    }
  }
  return _hourCycleCount;
}

// Public: record a PWM ON-phase start, once per ON phase (OFF->ON, duty range 5, the ON phase at PWM
// entry), at the start, lit or not (satPwmBeginOn() in SATcontrol.ino); a flame edge never adds a count. The only writer
// of the ring (Sergeant D entries 59, 90, 95, pwm.py:159-160).
void satCycleRecordPwmStart()
{
  uint32_t nowMs = millis();
  _hourCountRecord(nowMs);
  state.sat.iCyclesThisHour = _hourCountGet(nowMs);
}

// Public: return true if starting a new PWM ON cycle would exceed the limit. A heat pump has no hourly
// start limit (Sergeant D entry 81): its starts are still recorded and reported, never refused.
bool satCycleIsHourLimitReached()
{
  uint32_t nowMs = millis();
  uint8_t count = _hourCountGet(nowMs);
  state.sat.iCyclesThisHour = count;
  if (satGetEffectiveHeatingSource() == SAT_SRC_HEAT_PUMP) return false;
  return (count >= satGetMaxCyclesPerHour());
}

// Public: PWM ON-phase starts in the rolling hour (status JSON / MQTT cycles_this_hour).
uint8_t satCycleGetCyclesThisHour()
{
  uint32_t nowMs = millis();
  uint8_t count = _hourCountGet(nowMs);
  state.sat.iCyclesThisHour = count;
  return count;
}

// Loop task only: the head and the count of the 4 h ring have one writer (TASK-3741). Clears the flag first, so a flush asked for
// after that line is served at the next call and none is lost (same pattern as satApplyControlStateReset()).
static void _win4hApplyFlush()
{
  if (!_win4hFlushPending) return;
  _win4hFlushPending = false;
  _win4hHead  = 0;
  _win4hCount = 0;
}

//=== The temperatures of a 4-hour window record (TASK-3741) ===
// Degrees C to 1/256 degree in 16 bits, clamped to the range of OpenTherm f8.8; a value that is not a number becomes 0.
static int16_t _win4hTemp256(float t)
{
  if (!isfinite(t)) return 0;
  return (int16_t)lroundf(fmaxf(-127.0f, fminf(127.0f, t)) * 256.0f);
}

// The flow-return delta with this rank (0 = smallest) among the records in the window that have one, straight from the ring:
// the smallest stored value that more than `rank` records do not exceed. That is the value a sorted copy holds at [rank].
// 15 passes over the ring, no copy.
static float _win4hDeltaAtRank(uint32_t nowMs, uint16_t count, uint16_t rank)
{
  int32_t lo = 0, hi = INT16_MAX;
  while (lo < hi) {
    const int32_t mid = (lo + hi) / 2;
    uint16_t nAtMost = 0;
    for (uint16_t i = 0; i < count; i++) {
      const int16_t d = _win4h[i].avgFlowRetDelta256;
      if ((nowMs - _win4h[i].endMs) <= SAT_WIN4H_SPAN_MS && d >= 0 && d <= mid) nAtMost++;
    }
    if (nAtMost > rank) hi = mid; else lo = mid + 1;
  }
  return (float)lo / 256.0f;
}

// Flame-on time of all cycles that ended in the last 4 hours, from the hourly buckets of the 24 h window: they also hold the cycles
// the 4 h ring has already overwritten. The oldest hour lies partly outside the window and counts for the part inside.
static uint32_t _win4hOnMsFromBuckets(uint32_t nowMs)
{
  const uint32_t from   = (nowMs > SAT_WIN4H_SPAN_MS) ? nowMs - SAT_WIN4H_SPAN_MS : 0;
  const uint32_t first  = from / SAT_DAILY_BUCKET_MS;
  const uint32_t last   = nowMs / SAT_DAILY_BUCKET_MS;
  const float    inside = 1.0f - (float)(from % SAT_DAILY_BUCKET_MS) / (float)SAT_DAILY_BUCKET_MS;
  uint32_t sum = 0;
  for (uint8_t i = 0; i < _dailyCount; i++) {
    if (_daily[i].bucketIdx < first || _daily[i].bucketIdx > last) continue;
    sum += (_daily[i].bucketIdx == first) ? (uint32_t)((float)_daily[i].sumOnMs * inside) : _daily[i].sumOnMs;
  }
  return sum;
}

//=== Rolling 4-hour window statistics (Task #227) ===
// Iterates the ring buffer, filters entries within SAT_WIN4H_SPAN_MS of now,
// and computes: cycle count, avg on/off durations, avg p90 flow temp,
// duty ratio, overshoot/underheat fractions, and flow-return delta p50/p90.
// Results are written directly to state.sat.
void satGetWindow4hStats()
{
  uint32_t nowMs = millis();
  _win4hApplyFlush();
  const uint16_t count = _win4hCount;   // the ring fills from slot 0, so slots 0..count-1 hold the records

  uint32_t sumOnMs      = 0;
  uint32_t sumOffMs     = 0;
  uint16_t nGaps        = 0;      // cycles with a known off gap: the n of the average off gap (entry 266)
  float    sumP90Flow   = 0.0f;
  uint16_t nOvershoot   = 0;
  uint16_t nUnderheat   = 0;
  uint16_t nValid       = 0;

  uint16_t nDeltas      = 0;      // cycles with a flow-return delta

  for (uint16_t idx = 0; idx < count; idx++) {
    if ((nowMs - _win4h[idx].endMs) > SAT_WIN4H_SPAN_MS) continue; // outside 4h window
    sumOnMs    += _win4h[idx].onDurationMs;
    if (_win4h[idx].offDurationMs != SAT_OFF_GAP_UNKNOWN) { sumOffMs += _win4h[idx].offDurationMs; nGaps++; }
    sumP90Flow += (float)_win4h[idx].p90FlowTemp256 / 256.0f;
    if (_win4h[idx].eClass == (uint8_t)SAT_CYCLE_OVERSHOOT) nOvershoot++;
    // Both continuous and PWM underheat count toward the underheat fraction (TASK-891.4).
    if (_win4h[idx].eClass == (uint8_t)SAT_CYCLE_UNDERHEAT ||
        _win4h[idx].eClass == (uint8_t)SAT_CYCLE_UNDERHEAT_PWM) nUnderheat++;
    if (_win4h[idx].avgFlowRetDelta256 >= 0) nDeltas++;   // negative means no data
    nValid++;
  }

  state.sat.i4hCycles = nValid;

  if (nValid == 0) {
    state.sat.f4hAvgOnSec          = 0.0f;
    state.sat.f4hAvgOffSec         = 0.0f;
    state.sat.f4hAvgFlow           = 0.0f;
    state.sat.f4hDutyRatio         = 0.0f;
    state.sat.f4hOvershootFraction = 0.0f;
    state.sat.f4hUnderheatFraction = 0.0f;
    state.sat.f4hFlowRetDeltaP50   = 0.0f;
    state.sat.f4hFlowRetDeltaP90   = 0.0f;
    return;
  }

  float n = (float)nValid;
  state.sat.f4hAvgOnSec          = (float)sumOnMs  / (n * 1000.0f);
  state.sat.f4hAvgOffSec         = (nGaps > 0) ? ((float)sumOffMs / ((float)nGaps * 1000.0f)) : 0.0f;
  state.sat.f4hAvgFlow           = sumP90Flow / n;
  state.sat.f4hOvershootFraction = (float)nOvershoot / n;
  state.sat.f4hUnderheatFraction = (float)nUnderheat / n;

  // Duty: flame-on seconds of the cycles ending in the window / the window length, as thermo-nova _duty_ratio_since
  // (history.py:209-216, clamp 0..1); every flame counts, hot water too, and a history shorter than the window still
  // divides by the full window (entry 268, Q-TW-3). A full ring may have lost cycles of this window: then the hourly buckets tell.
  if (nValid == SAT_WIN4H_SIZE) {
    const uint32_t allOnMs = _win4hOnMsFromBuckets(nowMs);
    if (allOnMs > sumOnMs) sumOnMs = allOnMs;
  }
  float duty4 = (float)sumOnMs / (float)SAT_WIN4H_SPAN_MS;
  state.sat.f4hDutyRatio = (duty4 > 1.0f) ? 1.0f : duty4;

  // Percentiles of the flow-return delta: the element at rank p * (n - 1) / 100, rounded down
  if (nDeltas == 0) {
    state.sat.f4hFlowRetDeltaP50 = 0.0f;
    state.sat.f4hFlowRetDeltaP90 = 0.0f;
  } else {
    state.sat.f4hFlowRetDeltaP50 = _win4hDeltaAtRank(nowMs, count, (uint16_t)((uint32_t)50 * (nDeltas - 1) / 100));
    state.sat.f4hFlowRetDeltaP90 = _win4hDeltaAtRank(nowMs, count, (uint16_t)((uint32_t)90 * (nDeltas - 1) / 100));
  }

  SATTraceTf(PSTR("SAT 4h: n=%u avgOn=%.0fs avgOff=%.0fs flow=%.1f duty=%.2f overshoot=%.2f underheat=%.2f dP50=%.1f dP90=%.1f\r\n"),
          nValid,
          state.sat.f4hAvgOnSec, state.sat.f4hAvgOffSec,
          state.sat.f4hAvgFlow,
          state.sat.f4hDutyRatio,
          state.sat.f4hOvershootFraction, state.sat.f4hUnderheatFraction,
          state.sat.f4hFlowRetDeltaP50, state.sat.f4hFlowRetDeltaP90);
}

//=== Rolling 24-hour DAILY window (TASK-891.4) ===
// Record a completed cycle into the coarse hourly-bucket ring. Reuses the current
// bucket while the cycle-end falls in the same wall-clock hour, else opens a new one.
static void _dailyRecord(uint32_t nowMs, uint32_t onMs,
                         SATCycleClass cls, float durationSec)
{
  uint32_t bidx = nowMs / SAT_DAILY_BUCKET_MS;

  // Locate the most-recently-written bucket; reuse it if it is the same hour.
  uint8_t slot;
  if (_dailyCount > 0) {
    uint8_t last = (uint8_t)((_dailyHead + SAT_DAILY_BUCKETS - 1) % SAT_DAILY_BUCKETS);
    if (_daily[last].bucketIdx == bidx) {
      slot = last;   // same hour: accumulate into existing bucket
    } else {
      slot = _dailyHead;   // new hour: open a fresh bucket
      memset(&_daily[slot], 0, sizeof(_daily[slot]));
      _daily[slot].bucketIdx = bidx;
      _dailyHead = (uint8_t)((_dailyHead + 1) % SAT_DAILY_BUCKETS);
      if (_dailyCount < SAT_DAILY_BUCKETS) _dailyCount++;
    }
  } else {
    slot = _dailyHead;
    memset(&_daily[slot], 0, sizeof(_daily[slot]));
    _daily[slot].bucketIdx = bidx;
    _dailyHead = (uint8_t)((_dailyHead + 1) % SAT_DAILY_BUCKETS);
    _dailyCount = 1;
  }

  _daily[slot].nCycles++;
  if (cls == SAT_CYCLE_OVERSHOOT) _daily[slot].nOvershoot++;
  if (cls == SAT_CYCLE_UNDERHEAT || cls == SAT_CYCLE_UNDERHEAT_PWM) _daily[slot].nUnderheat++;
  if (durationSec >= SAT_LONG_CYCLE_SEC) _daily[slot].nLong++;
  _daily[slot].sumOnMs  += onMs;
}

// Aggregate the last 24h of hourly buckets into state.sat.f24h*. Reduced-resolution:
// counts/sums only (duty + fractions are exact; percentiles/median are not carried).
void satGetWindow24hStats()
{
  uint32_t bidx   = millis() / SAT_DAILY_BUCKET_MS;
  uint32_t cutoff = (bidx >= (uint32_t)SAT_DAILY_BUCKETS) ? (bidx - SAT_DAILY_BUCKETS + 1) : 0;

  uint32_t nC = 0, nO = 0, nU = 0, nL = 0;
  uint64_t sOn = 0;
  for (uint8_t i = 0; i < _dailyCount; i++) {
    if (_daily[i].nCycles == 0) continue;
    if (_daily[i].bucketIdx < cutoff || _daily[i].bucketIdx > bidx) continue; // outside 24h
    nC  += _daily[i].nCycles;
    nO  += _daily[i].nOvershoot;
    nU  += _daily[i].nUnderheat;
    nL  += _daily[i].nLong;
    sOn += _daily[i].sumOnMs;
  }

  state.sat.i24hCycles = (uint16_t)((nC > 0xFFFFu) ? 0xFFFFu : nC);
  if (nC == 0) {
    state.sat.f24hDutyRatio         = 0.0f;
    state.sat.f24hOvershootFraction = 0.0f;
    state.sat.f24hUnderheatFraction = 0.0f;
    state.sat.f24hLongCycleFraction = 0.0f;
    return;
  }
  float fn = (float)nC;
  // Duty: flame-on time of the cycles in the window / the 24 h window length (history.py:209-216, entry 268, Q-TW-3)
  float duty24 = (float)sOn / ((float)SAT_DAILY_BUCKETS * (float)SAT_DAILY_BUCKET_MS);
  state.sat.f24hDutyRatio         = (duty24 > 1.0f) ? 1.0f : duty24;
  state.sat.f24hOvershootFraction = (float)nO / fn;
  state.sat.f24hUnderheatFraction = (float)nU / fn;
  state.sat.f24hLongCycleFraction = (float)nL / fn;

  SATTraceTf(PSTR("SAT 24h: n=%lu duty=%.2f overshoot=%.2f underheat=%.2f long=%.2f\r\n"),
          (unsigned long)nC, state.sat.f24hDutyRatio,
          state.sat.f24hOvershootFraction, state.sat.f24hUnderheatFraction,
          state.sat.f24hLongCycleFraction);
}

//=== Per-cycle flow temperature p-percentile (Task #225) ===
// Compute approximate percentile from the current flow sample buffer: 1 Hz samples, so
// the last SAT_FLOW_SAMPLE_SIZE seconds of the cycle (TASK-1269).
// Uses insertion-sort on a local copy (SAT_FLOW_SAMPLE_SIZE floats on the stack).
static float _flowPercentile(uint8_t pct)
{
  if (_flow_sampleCount == 0) return 0.0f;

  // Copy to local buffer for sorting (avoids mutating the ring)
  float sorted[SAT_FLOW_SAMPLE_SIZE];
  uint16_t n = _flow_sampleCount;
  for (uint16_t i = 0; i < n; i++) {
    uint16_t src = (_flow_sampleHead + SAT_FLOW_SAMPLE_SIZE - n + i) % SAT_FLOW_SAMPLE_SIZE;
    sorted[i] = _flow_samples[src];
  }

  // Insertion sort — O(n^2) but n<=SAT_FLOW_SAMPLE_SIZE, runs once at cycle end
  for (uint16_t i = 1; i < n; i++) {
    float key = sorted[i];
    int16_t j = (int16_t)i - 1;
    while (j >= 0 && sorted[j] > key) {
      sorted[j + 1] = sorted[j];
      j--;
    }
    sorted[j + 1] = key;
  }

  // Index for requested percentile (0-based, clamped)
  uint16_t idx = (uint16_t)((uint32_t)pct * (n - 1) / 100);
  if (idx >= n) idx = n - 1;
  return sorted[idx];
}

//=== Interpolated percentile position (TASK-1586, entry 248, Q-PARITY-1 A) ===
// thermo-nova percentile_interpolated (helpers.py:185-202): position = (n - 1) * p, lower = int(position),
// upper = min(lower + 1, n - 1), the value is the lerp between the two sorted neighbours by the fraction
// (n == 1: the value itself). Every tail percentile below uses this one helper; the caller lerps in its own
// sample type (float, or int16 hundredths), so no buffer is added. Integer arithmetic: (n - 1) * pct is
// exact, position = that / 100.
static void _percentilePos(uint16_t n, uint8_t pct, uint16_t &lower, uint16_t &upper, float &frac)
{
  const uint32_t pos100 = (uint32_t)(n - 1) * pct;
  lower = (uint16_t)(pos100 / 100);
  upper = (lower + 1 < n) ? (uint16_t)(lower + 1) : (uint16_t)(n - 1);
  frac  = (float)(pos100 % 100) / 100.0f;
}

// The flow of tail sample i (0 = oldest of the _tail_sampleCount newest samples), read from the flow ring (TASK-3741)
static float _tailFlow(uint16_t i)
{
  return _flow_samples[(_flow_sampleHead + SAT_FLOW_SAMPLE_SIZE - _tail_sampleCount + i) % SAT_FLOW_SAMPLE_SIZE];
}

//=== Tail-window percentile (Task #590) ===
// Same insertion-sort approach as _flowPercentile(), but uses the 1Hz-gated
// tail ring buffer so only the final SAT_TAIL_SAMPLE_SIZE seconds of the
// cycle are considered. Interpolated between the two neighbours (TASK-1586).
static float _tailPercentile(uint8_t pct)
{
  if (_tail_sampleCount == 0) return 0.0f;

  float sorted[SAT_TAIL_SAMPLE_SIZE];
  uint16_t n = _tail_sampleCount;
  for (uint16_t i = 0; i < n; i++) {
    sorted[i] = _tailFlow(i);
  }

  for (uint16_t i = 1; i < n; i++) {
    float key = sorted[i];
    int16_t j = (int16_t)i - 1;
    while (j >= 0 && sorted[j] > key) {
      sorted[j + 1] = sorted[j];
      j--;
    }
    sorted[j + 1] = key;
  }

  uint16_t lo, hi; float frac;
  _percentilePos(n, pct, lo, hi, frac);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * frac;
}

//=== Tail warm-up exclusion (TASK-1584, entry 244, Q-PARITY-3 A) ===
// thermo-nova's tail starts at max(start + min(60, 0.25 * duration), end - 180) (tracker.py:113-116,
// :237-241): the first effective warm-up seconds of a burn are never in the tail. The ring already
// holds only the last SAT_TAIL_SAMPLE_SIZE s, so only a burn short enough to still have its warm-up in
// the ring needs trimming. The ring is filled at 1 Hz (>= 1000 ms apart; the flame-on sample is k = 0, so
// sample k lies at about k * duration / total_samples s after flame-on), the burn start is known, and the
// oldest samples are the ones to drop: no per-sample timestamp (360 B) and no new buffer, the ring's count
// is lowered before the percentiles read it. Samples with t < warm-up are dropped, t >= warm-up stays (">=").
static void _tailTrimWarmup(float durationSec)
{
  if (durationSec <= 0.0f || _cycle_totalSamples == 0) return;
  const float warmupSec = fminf(60.0f, 0.25f * durationSec);
  const float x = warmupSec * (float)_cycle_totalSamples / durationSec;   // warm-up in sample periods
  if (x <= 0.001f) return;
  const uint32_t drop = (uint32_t)ceilf(x - 0.001f);                      // samples k = 0 .. with k < x
  if (drop >= _cycle_totalSamples) { _tail_sampleCount = 0; return; }
  const uint32_t keep = _cycle_totalSamples - drop;                       // samples at or after the warm-up
  if (keep < _tail_sampleCount) _tail_sampleCount = (uint8_t)keep;
}

//=== Control-setpoint error percentile over the tail (TASK-1405) ===
// Percentile (interpolated as _tailPercentile, TASK-1586) of the per-sample flow-minus-control-setpoint
// errors of the tail ring; seconds without a control setpoint are left out. Returns false when no
// sample has one (thermo-nova: p50/p90 None, classifier.py:71-72).
static bool _tailCtrlErrPercentiles(float &p50, float &p90)
{
  int16_t sorted[SAT_TAIL_SAMPLE_SIZE];
  uint16_t n = 0;
  for (uint16_t i = 0; i < _tail_sampleCount; i++) {
    uint16_t src = (_tail_sampleHead + SAT_TAIL_SAMPLE_SIZE - _tail_sampleCount + i) % SAT_TAIL_SAMPLE_SIZE;
    if (_tail_ctrlErr[src] == SAT_TAIL_CTRL_ERR_NONE) continue;
    sorted[n++] = _tail_ctrlErr[src];
  }
  if (n == 0) return false;

  for (uint16_t i = 1; i < n; i++) {
    int16_t key = sorted[i];
    int16_t j = (int16_t)i - 1;
    while (j >= 0 && sorted[j] > key) {
      sorted[j + 1] = sorted[j];
      j--;
    }
    sorted[j + 1] = key;
  }
  uint16_t lo, hi; float frac;
  _percentilePos(n, 50, lo, hi, frac);
  p50 = ((float)sorted[lo] + ((float)sorted[hi] - (float)sorted[lo]) * frac) / 100.0f;   // hundredths in, degrees out
  _percentilePos(n, 90, lo, hi, frac);
  p90 = ((float)sorted[lo] + ((float)sorted[hi] - (float)sorted[lo]) * frac) / 100.0f;
  return true;
}

//=== Requested-setpoint metrics over the tail (TASK-1585, entry 245, Q-PARITY-5 A) ===
// thermo-nova builds both from the per-sample requested setpoint (tracker.py:273-277, :279-283):
//   spP50  = p50 of the requested setpoints (classifier.py:81-86, the effective setpoint of the cold check);
//   errP90 = p90 of flow - requested setpoint (classifier.py:45, the PWM underheat test).
// Seconds without a requested setpoint are left out of both; a non-finite flow is left out of errP90 only
// (the setpoint percentile does not need the flow). Percentiles are interpolated, as
// _tailCtrlErrPercentiles() (TASK-1586). spKnown / errKnown are false for "p50 / p90 missing" (thermo-nova: None).
static void _tailReqMetrics(bool &spKnown, float &spP50, bool &errKnown, float &errP90)
{
  spKnown = false; errKnown = false; spP50 = 0.0f; errP90 = 0.0f;
  float errs[SAT_TAIL_SAMPLE_SIZE];
  int16_t sps[SAT_TAIL_SAMPLE_SIZE];
  uint16_t ns = 0, ne = 0;
  for (uint16_t i = 0; i < _tail_sampleCount; i++) {
    uint16_t src = (_tail_sampleHead + SAT_TAIL_SAMPLE_SIZE - _tail_sampleCount + i) % SAT_TAIL_SAMPLE_SIZE;
    if (_tail_reqSp[src] == SAT_TAIL_CTRL_ERR_NONE) continue;
    sps[ns++] = _tail_reqSp[src];
    const float flow = _tailFlow(i);
    if (isfinite(flow)) errs[ne++] = flow - (float)_tail_reqSp[src] / 100.0f;
  }
  if (ns == 0) return;

  for (uint16_t i = 1; i < ns; i++) {
    int16_t key = sps[i];
    int16_t j = (int16_t)i - 1;
    while (j >= 0 && sps[j] > key) { sps[j + 1] = sps[j]; j--; }
    sps[j + 1] = key;
  }
  uint16_t lo, hi; float frac;
  _percentilePos(ns, 50, lo, hi, frac);
  spP50 = ((float)sps[lo] + ((float)sps[hi] - (float)sps[lo]) * frac) / 100.0f;
  spKnown = true;
  if (ne == 0) return;

  for (uint16_t i = 1; i < ne; i++) {
    float key = errs[i];
    int16_t j = (int16_t)i - 1;
    while (j >= 0 && errs[j] > key) { errs[j + 1] = errs[j]; j--; }
    errs[j + 1] = key;
  }
  _percentilePos(ne, 90, lo, hi, frac);
  errP90 = errs[lo] + (errs[hi] - errs[lo]) * frac;
  errKnown = true;
}

//=== Cycle kind (TASK-1387): thermo-nova cycles/tracker.py:101-108 and _determine_cycle_kind :314-324 ===
// Inputs are counted at 1 Hz in satCycleSample():
//   DHW = slave DHW-mode bit, Statusflags bit 2 (device_state.hot_water_active,
//         coordinator/serial/__init__.py:57-59), tracker.py:103;
//   CH  = master CH-enable bit, Statusflags bit 8 (device_state.central_heating = coordinator.active,
//         coordinator/__init__.py:136, serial/__init__.py:53-55), counted only without DHW, tracker.py:104.
// The integer cross-multiplication is the same strict comparison as tracker.py's float fractions.
static SATCycleKind _cycleDetectKind()
{
  const uint64_t n = _cycle_totalSamples;
  if (n == 0) return SAT_CK_UNKNOWN;
  const uint64_t dhw = _cycle_dhwSamples;
  const uint64_t ch  = _cycle_chSamples;
  if (dhw * 5 > n * 4 && ch * 5 < n) return SAT_CK_DHW;    // tracker.py:315-316 dhw > 0.8 and ch < 0.2
  if (ch * 5 > n * 4 && dhw * 5 < n) return SAT_CK_CH;     // tracker.py:318-319 ch > 0.8 and dhw < 0.2
  if (dhw * 10 > n && ch * 10 > n)   return SAT_CK_MIXED;  // tracker.py:321-322 dhw > 0.1 and ch > 0.1
  return SAT_CK_UNKNOWN;                                   // tracker.py:324
}

//=== Record a completed cycle into history ===
static void _cycleRecord(SATCycleClass cls, float durationSec, float maxFlow, float overshootSec)
{
  SATCycleKind kind = _cycleDetectKind();

  state.sat.iCycleCount++;
  state.sat.eLastCycleClass = cls;
  state.sat.iLastCycleEndMs = millis();
  state.sat.fCycleMaxFlow = maxFlow;
  state.sat.fCycleOvershootSec = overshootSec;
  state.sat.fLastCycleDuration = durationSec;
  state.sat.eLastCycleKind = kind;
  // CH/DHW fractions as tracker.py:106-107 (fraction_space_heating counts CH without DHW, so the two
  // need not add up to 1)
  if (_cycle_totalSamples > 0) {
    state.sat.fLastCycleFractionDHW = (float)_cycle_dhwSamples / (float)_cycle_totalSamples;
    state.sat.fLastCycleFractionCH  = (float)_cycle_chSamples  / (float)_cycle_totalSamples;
  } else {
    state.sat.fLastCycleFractionDHW = 0.0f;
    state.sat.fLastCycleFractionCH  = 0.0f;
  }

  // Update EMA fractions
  _ema_overshootFrac = EMA_ALPHA * (cls == SAT_CYCLE_OVERSHOOT ? 1.0f : 0.0f)
                     + (1.0f - EMA_ALPHA) * _ema_overshootFrac;
  _ema_underheatFrac = EMA_ALPHA * ((cls == SAT_CYCLE_UNDERHEAT || cls == SAT_CYCLE_UNDERHEAT_PWM) ? 1.0f : 0.0f)
                     + (1.0f - EMA_ALPHA) * _ema_underheatFrac;
  _ema_longCycleFrac = EMA_ALPHA * (durationSec > 600.0f ? 1.0f : 0.0f)
                     + (1.0f - EMA_ALPHA) * _ema_longCycleFrac;

  // Duty ratio: flame-on time / total time since the previous flame-off edge. _cycle_flameOffStartMs is
  // already this cycle's own flame-off here, so the previous edge comes from _cycle_lastFlameOffMs
  // (updated only after the cycle is recorded, TASK-1409).
  // A cycle whose off gap is unknown (flame already burning when SAT started, entry 266) is left out of the EMA.
  const bool gapKnown = _cycle_offGapKnown && _cycle_lastFlameOffMs > 0 &&
                        (int32_t)(_cycle_flameOnStartMs - _cycle_lastFlameOffMs) >= 0;
  if (gapKnown) {
    const float totalTime = (float)(millis() - _cycle_lastFlameOffMs) / 1000.0f;
    float dutyThis = (totalTime > 0.0f) ? (durationSec / totalTime) : 0.0f;
    if (dutyThis > 1.0f) dutyThis = 1.0f;
    _ema_dutyRatio = EMA_ALPHA * dutyThis + (1.0f - EMA_ALPHA) * _ema_dutyRatio;
  }

  // Expose to state
  state.sat.fDutyRatio = _ema_dutyRatio;
  state.sat.fOvershootFraction = _ema_overshootFrac;
  state.sat.fUnderheatFraction = _ema_underheatFrac;
}

//=== Classify a completed cycle (TASK-1387, Sergeant D entry 55: match classifier.py exactly) ===
// Port of thermo-nova cycles/classifier.py (pin 7beaaf5), rules in the same order; "cls:N" below is
// that file's line. Firmware deviations, each decided or planned:
//   - cold setpoint satGetColdSetpoint() (28.2 radiators / 22 underfloor, entries 7, 11 and 560), not
//     COLD_SETPOINT 22;
//   - overshoot margin settings.sat.fPwmSwitchMargin (default 3.0 = OVERSHOOT_MARGIN_CELSIUS, cycles/const.py:10, `>=`;
//     ADR-306 replaces the separate 2.0 of entries 15 and 37 for the verdict);
//   - PWM underheat is labelled SAT_CYCLE_UNDERHEAT_PWM, continuous underheat SAT_CYCLE_UNDERHEAT;
//   - a missing percentile (thermo-nova: p50/p90 None): the requested-setpoint metrics are missing when no
//     tail second has a requested setpoint (value <= 0, cls:42-43); the control-setpoint error is missing
//     when no tail second has a control setpoint (cls:71-72);
//   - the control-setpoint error comes per sample from the tail ring (_tail_ctrlErr, TASK-1405,
//     entry 36; tracker.py:267-271), as ctrlErrP50/ctrlErrP90 with ctrlErrKnown = false for "p50/p90
//     missing". The requested setpoint is per sample too (_tail_reqSp, TASK-1585, entry 245,
//     Q-PARITY-5 A; tracker.py:273-277): errP90 = p90 of flow - requested setpoint (cls:45) and the
//     effective setpoint of the cold check is the p50 of the requested setpoints (cls:48-49, :81-86),
//     both from _tailReqMetrics(). controlSp (state.sat.fFinalSetpoint at flame-on) is only the
//     continuous underheat fallback when no tail second has a requested setpoint (cls:81-83);
//     thermo-nova's own fallback, device_state.setpoint at flame-off, is not ported (Q-PARITY-6, refuted);
//   - a cycle with fewer than 3 samples never gets here: satCycleOnFlameChange() drops it as tracker.py:98-100
//     does (TASK-1588, entry 249), so INSUFFICIENT is only the duration <= 0 rule (cls:19-20);
//   - pwmIdle comes from satPwmIsIdle(), an approximation of pwm.py's IDLE status;
//   - the tail percentiles come from the last 180 s ring with tracker.py's warm-up exclusion
//     (tail_start = max(start + min(60, 0.25 * duration), end - 180), tracker.py:113-116, :237-241;
//     _tailTrimWarmup(), TASK-1584, entry 244), so a cycle shorter than 240 s does not have its
//     first min(60, 0.25 * duration) s in tailP50/tailP90.
// The kind is _cycleDetectKind(); dhwInTail is "a DHW sample in the tail" (tail_metrics.
// hot_water_active_fraction > 0, tracker.py:294-296), with the warm-up exclusion applied.
static SATCycleClass _cycleClassify(float durationSec, SATCycleKind kind,
                                    bool dhwInTail, bool pwmEnabled, bool pwmIdle, bool pwmOn,
                                    float onTimeSec, float tailP90, float tailP50,
                                    bool ctrlErrKnown, float ctrlErrP50, float ctrlErrP90,
                                    float controlSp, bool reqSpKnown, float reqSpP50,
                                    bool reqErrKnown, float reqErrP90)
{
  // cls:19-20
  if (durationSec <= 0.0f) return SAT_CYCLE_INSUFFICIENT;

  // cls:22-23
  if (kind == SAT_CK_UNKNOWN) return SAT_CYCLE_UNCERTAIN;

  // cls:25-26
  if (dhwInTail) return SAT_CYCLE_UNCERTAIN;

  // cls:28-29
  if (pwmEnabled && pwmIdle) return SAT_CYCLE_UNCERTAIN;

  const float coldSp = satGetColdSetpoint();

  // cls:31-32 -> _classify_pwm, cls:40-66
  if (pwmEnabled) {
    // cls:42-43: flow_requested_setpoint_error p50/p90 missing (a tail with no requested setpoint, or no
    // finite flow beside one)
    if (!reqErrKnown) return SAT_CYCLE_UNCERTAIN;
    // cls:45: p90 of the requested-setpoint error <= UNDERSHOOT_MARGIN_CELSIUS (-3.0)
    if (reqErrP90 <= -SAT_UNDERSHOOT_MARGIN_C) {
      // point k, 5.1.0 classifier.py:47-49: `duration_seconds < HEATER_STARTUP_TIMEFRAME` -> UNCERTAIN (7beaaf5 has no such test)
      if (durationSec < SAT_UNDERHEAT_VERDICT_MIN_SEC) return SAT_CYCLE_UNCERTAIN;
      // cls:48-49: the effective setpoint is the tail p50 of the requested setpoint (known whenever
      // reqErrKnown is: an error sample needs a requested setpoint)
      if (reqSpP50 < coldSp) return SAT_CYCLE_UNCERTAIN;     // cls:51-52
      return SAT_CYCLE_UNDERHEAT_PWM;                        // cls:54
    }
    // cls:56-64: the short-cycle test only while the PWM ON phase runs at cycle end
    if (pwmOn) {
      if (onTimeSec <= 0.0f) return SAT_CYCLE_SHORT;               // cls:57-61
      if (durationSec < onTimeSec * 0.8f) return SAT_CYCLE_SHORT;  // cls:63-64
    }
    return SAT_CYCLE_GOOD;                                         // cls:66 (no OVERSHOOT for PWM)
  }

  // cls:34-35 -> _classify_continuous, cls:69-90
  // cls:71-72: flow_control_setpoint_error p50/p90 missing
  if (!ctrlErrKnown) return SAT_CYCLE_UNCERTAIN;
  // cls:74, 77-78: overshoot is tested first
  if (ctrlErrP90 >= settings.sat.fPwmSwitchMargin) return SAT_CYCLE_OVERSHOOT;
  // cls:75, 80-88
  if (ctrlErrP50 <= -SAT_UNDERSHOOT_MARGIN_C) {
    // cls:81-83: tail p50 of the requested setpoint, else the device setpoint (the control setpoint at flame-on)
    const float effSp = reqSpKnown ? reqSpP50 : controlSp;
    if (effSp < coldSp) return SAT_CYCLE_UNCERTAIN;   // cls:85-86
    return SAT_CYCLE_UNDERHEAT;                       // cls:88
  }
  return SAT_CYCLE_GOOD;                              // cls:90 returns None -> cls:37 GOOD
}

//=== One 1 Hz tail sample (TASK-1588) ===
// The caller has just put flowTemp in _flow_samples[], where the tail reads it (TASK-3741). Here:
// the tail ring slot (control-setpoint error, requested setpoint) and the cycle kind / DHW-in-tail counters
// (TASK-1387; tracker.py:103-104 counts per sample). Taken by satCycleSample() in its 1 Hz gate and by the flame-on edge:
// thermo-nova appends the flame-on sample too (tracker.py:71-72, entry 249), so it is sample k = 0 of the burn.
static bool _cycle_frostHeat = false;   // TASK-3780 (ADR-381 point 7): the frost guard heated during this burn while SAT asked for no heat
static bool _cycleFrostHeats() { return state.sat.bFrostGuardActive && state.sat.bNoHeatAsked && state.sat.bActive; }

static void _cycleTailSample(uint32_t nowMs, float flowTemp)
{
  if (_cycleFrostHeats()) _cycle_frostHeat = true;
  {
    // Per-sample control setpoint error (TASK-1405); fFinalSetpoint <= 0 = no control setpoint, and a
    // non-finite flow is left out too (thermo-nova skips a sample without flow, tracker.py:268).
    // Percentiles interpolate as thermo-nova (helpers.py:185-202, TASK-1586).
    // TASK-3311 (Sergeant D entry 604, option C; a deliberate exception to entry 55): while the control tick has sent a heating-off
    // (state.sat.bHeatingOff: the 10 C of the cold cutoff, summer simmer or valves closed) the second is left out like a second without
    // a control setpoint. Flame seconds after the heating-off are not "flow far above the setpoint", so they must not make an OVERSHOOT
    // verdict. The edges are our reading of entry 604 (he gave none): from the first 1 Hz sample after the tick that sends the 10 C until
    // the end of the burn, or until a tick sends a real control setpoint again. A tail with nothing left is UNCERTAIN (ctrlErrKnown false).
    const float sp = state.sat.fFinalSetpoint;
    _tail_ctrlErr[_tail_sampleHead] = (sp > 0.0f && isfinite(flowTemp) && !state.sat.bHeatingOff)
        ? (int16_t)lroundf(fmaxf(-300.0f, fminf(300.0f, flowTemp - sp)) * 100.0f)
        : SAT_TAIL_CTRL_ERR_NONE;
  }
  {
    // Per-sample requested setpoint (TASK-1585); <= 0 or non-finite = no requested setpoint (thermo-nova None).
    const float rq = _sat_requestedSetpoint;
    _tail_reqSp[_tail_sampleHead] = (rq > 0.0f && isfinite(rq))
        ? (int16_t)lroundf(fminf(rq, 300.0f) * 100.0f)
        : SAT_TAIL_CTRL_ERR_NONE;
  }
  _tail_sampleHead = (_tail_sampleHead + 1) % SAT_TAIL_SAMPLE_SIZE;
  if (_tail_sampleCount < SAT_TAIL_SAMPLE_SIZE) _tail_sampleCount++;
  _tail_lastSampleMs = nowMs;

  // Cycle kind and DHW-in-tail inputs, counted in the same 1 Hz gate as the tail ring
  // (TASK-1387; tracker.py:103-104 counts per sample):
  // DHW = Statusflags bit 2 (slave DHW mode), CH = Statusflags bit 8 (master CH enable) without DHW.
  // SAT simulation has no OT status: the simulated DHW draw (bDhwActive, forced by the simulation)
  // stands in for bit 2, and the CH enable SAT commands stands in for bit 8 (CS above the minimum
  // setpoint: the CH rule sends CH=0 exactly with CS=10, satChEnableDecide; the simulated boiler
  // also only fires CH above it).
  bool dhwSample, chSample;
  if (settings.sat.bSimulation) {
    dhwSample = state.sat.bDhwActive;
    chSample  = state.sat.fFinalSetpoint > SAT_MIN_SETPOINT;
  } else {
    const uint16_t sf = OTcurrentSystemState.Statusflags;
    dhwSample = (sf & 0x0004) != 0;
    chSample  = (sf & 0x0100) != 0;
  }
  _cycle_totalSamples++;
  if (dhwSample) {
    _cycle_dhwSamples++;
    _cycle_lastDhwMs = nowMs - _cycle_flameOnStartMs;
  } else if (chSample) {
    _cycle_chSamples++;
  }
}

//=== End of cycle: the verdict switches PWM on or off (TASK-1331, Sergeant D entries 15, 18, 36, 37) ===
// thermo-nova PWM.on_cycle_end() (pwm.py:219-227), called for every completed cycle (heating_control.py:167, EVENT_SAT_CYCLE_ENDED).
// control_mode is the mode at the flame-off sample (tracker.py:129): PWM if PWM is enabled, else CONTINUOUS.
//   CONTINUOUS cycle classified OVERSHOOT   -> pwm.enable()  (pwm.py:221-223): continuous -> PWM
//   PWM cycle classified UNDERHEAT          -> pwm.disable() (pwm.py:225-227): PWM -> continuous; the firmware label
//                                              of the PWM UNDERHEAT is SAT_CYCLE_UNDERHEAT_PWM
// Not gated on a user setting (entry 18; the PWM auto switch setting no longer exists) and without a minimum length, cooldown or cold check, as in thermo-nova;
// the margin of the OVERSHOOT verdict is settings.sat.fPwmSwitchMargin with >= (ADR-306, in the classifier). The cold cutoff,
// the hot-water guards and the start limits act in the PWM schedule and the heater-off branch of the next control tick, as they
// do after the 60 s switch. A mode that is neither PWM nor continuous
// (OFF) is left alone. The classifier saw the per-sample control setpoint (entry 36), so a switch out of PWM in the middle of
// a burn does not make that burn an OVERSHOOT verdict that sends SAT straight back.
static void satCycleApplyEndOfCycle(SATCycleClass cls, bool pwmEnabled)
{
  if (!pwmEnabled && state.sat.eControlMode == SAT_MODE_CONTINUOUS) {
    if (cls != SAT_CYCLE_OVERSHOOT) return;
    SATDebugTln(F("SAT: continuous cycle classified overshoot, switching to PWM mode"));
    satSetControlMode(SAT_MODE_PWM);   // also clears the sustained-condition timers (satCycleSkipAutoSwitch)
    satNarrate_P(PSTR("Control mode: PWM (the last cycle overshot)"));
  } else if (pwmEnabled && state.sat.eControlMode == SAT_MODE_PWM) {
    if (cls != SAT_CYCLE_UNDERHEAT_PWM) return;
    SATDebugTln(F("SAT: PWM cycle classified underheat, switching to continuous mode"));
    satSetControlMode(SAT_MODE_CONTINUOUS);
    satNarrate_P(PSTR("Control mode: continuous (the last PWM cycle stayed under the setpoint, PWM ended)"));
  }
}

//=== Called on each flame status change ===
void satCycleOnFlameChange(bool flameOn)
{
  uint32_t now = millis();

  if (flameOn && !_cycle_flameOn) {
    // Flame just turned ON — start new cycle
    // TASK-891.4 (AC#5): demand-gated off-with-demand duration. The flame-off gap that
    // just ended only counts if heat demand was present (CH on, not DHW, setpoint above
    // flow temp), mirroring Python CycleTracker._compute_off_with_demand_duration.
    {
      float offSec = (_cycle_offGapKnown && _cycle_lastFlameOffMs > 0) ? (float)(now - _cycle_lastFlameOffMs) / 1000.0f : 0.0f;
      bool demandPresent = (!state.sat.bDhwActive) && !_cycleFrostHeats()
                        && ((OTcurrentSystemState.Statusflags & 0x02) != 0)  // Bit 1 = CH active
                        && (state.sat.fFinalSetpoint > satGetFlowTemp());
      state.sat.fOffWithDemandSec = demandPresent ? offSec : 0.0f;
    }
    _cycle_flameOn = true;
    _cycle_flameOnStartMs = now;
    _cycle_maxFlowTemp = satGetFlowTemp();
    _cycle_minFlowTemp = satGetFlowTemp();
    _cycle_setpointAtStart = state.sat.fFinalSetpoint;
    _cycle_overshootSec = 0.0f;
    _cycle_frostHeat = false;
    _cycle_lastSampleMs = now;
    // A flame-on edge is not a PWM start: the per-hour counter holds PWM ON-phase starts only (TASK-1401)
    state.sat.iCyclesThisHour = _hourCountGet(now);
    SATDebugTf(PSTR("SAT cycle: flame ON flow=%.1f sp=%.1f pwm starts/hr=%u\r\n"),
               satGetFlowTemp(), _cycle_setpointAtStart,
               (unsigned)state.sat.iCyclesThisHour);
    satNarratef_P(PSTR("Flame lit: flow %.0f\xc2\xb0""C, setpoint %.0f\xc2\xb0""C"),
                  satGetFlowTemp(), state.sat.fFinalSetpoint);
    {
      char _wsMsg[80];   // textAll() copies the text
      snprintf_P(_wsMsg, sizeof(_wsMsg), PSTR("{\"type\":\"status\",\"msg\":\"Heating active, setpoint %.1f deg C\"}"), _cycle_setpointAtStart);
      sendWebSocketJSON(_wsMsg);
    }
    // Reset per-cycle flow sample buffer for p90/p10 classification (Task #225)
    _flow_sampleHead  = 0;
    _flow_sampleCount = 0;
    // Seed with current boiler temp so we have at least one sample
    _flow_samples[_flow_sampleHead] = satGetFlowTemp();
    _flow_sampleHead = (_flow_sampleHead + 1) % SAT_FLOW_SAMPLE_SIZE;
    _flow_sampleCount = 1;
    // Reset tail ring buffer (Task #590: 180s end-of-cycle window)
    memset(_tail_ctrlErr, 0, sizeof(_tail_ctrlErr));
    memset(_tail_reqSp, 0, sizeof(_tail_reqSp));
    _tail_sampleHead  = 0;
    _tail_sampleCount = 0;
    _tail_lastSampleMs = now;
    // Reset the cycle kind / DHW-in-tail counters (TASK-1387)
    _cycle_dhwSamples    = 0;
    _cycle_chSamples     = 0;
    _cycle_totalSamples  = 0;
    _cycle_lastDhwMs     = 0;
    // Reset flow-return delta accumulator (Task #227)
    _cycle_sumFlowRetDelta = 0.0f;
    _cycle_deltasamples    = 0;
    // Reset per-cycle shape accumulators (TASK-891.4 AC#4)
    _cycle_timeInBandSec               = 0.0f;
    _cycle_totalOvershootSec           = 0.0f;
    _cycle_overshootStreakSec          = 0.0f;
    _cycle_timeToFirstOvershootSec     = -1.0f;
    _cycle_timeToSustainedOvershootSec = -1.0f;
    // The flame-on sample counts, as thermo-nova (tracker.py:71-72, TASK-1588, entry 249): it is the first tail
    // sample and the first kind / DHW count. It also sets _tail_lastSampleMs, so the next sample is >= 1 s later.
    _cycleTailSample(now, _flow_samples[0]);   // the value the flow ring was seeded with above
  }
  else if (!flameOn && _cycle_flameOn) {
    // Flame just turned OFF — complete the cycle
    _cycle_flameOn = false;
    satCycleNoteBurnEnd();          // entry 428: the next flame's first PWM ON counts
    _cycle_flameOffStartMs = now;
    _cycle_phase = SAT_CP_COOLDOWN;
    _cycle_phaseStartMs = now;

    float durationSec = (float)(now - _cycle_flameOnStartMs) / 1000.0f;
    SATDebugTf(PSTR("SAT cycle: flame OFF dur=%.0fs maxFlow=%.1f\r\n"),
               durationSec, _cycle_maxFlowTemp);
    {
      char _wsMsg[72];
      if (isnan(OTcurrentSystemState.Tr)) {
        strlcpy_P(_wsMsg, PSTR("{\"type\":\"status\",\"msg\":\"Heating off, room temp unknown\"}"), sizeof(_wsMsg));
      } else {
        snprintf_P(_wsMsg, sizeof(_wsMsg), PSTR("{\"type\":\"status\",\"msg\":\"Heating off, room %.1f deg C\"}"), OTcurrentSystemState.Tr);
      }
      sendWebSocketJSON(_wsMsg);
    }
    // tracker.py:98-100 (TASK-1588, entry 249): a flame with fewer than SAT_CYCLE_MIN_SAMPLES 1 Hz samples is not a
    // cycle. Nothing is recorded: no history entry, count, class, kind, fractions, EMAs, duty, 4 h or daily window
    // entry and no last-cycle value; only this flame-off edge is remembered (tracker.py:106, _last_flame_off_timestamp
    // is set before the build), as the off gap of the next cycle.
    // TASK-3780 (ADR-381 point 7): the same for a burn in which the frost guard heated, also when SAT asked for heat in another part of it.
    if (_cycle_totalSamples < SAT_CYCLE_MIN_SAMPLES || _cycle_frostHeat) {
      SATDebugTf(PSTR("SAT cycle dropped: %lu samples (min %lu), frost=%d, dur=%.0fs\r\n"),
                 (unsigned long)_cycle_totalSamples, (unsigned long)SAT_CYCLE_MIN_SAMPLES, (int)_cycle_frostHeat, durationSec);
      _cycle_lastFlameOffMs = now;
      _cycle_offGapKnown = true;
      return;
    }
    // Compute p90/p10 from collected flow samples (Task #225)
    float p90 = (_flow_sampleCount >= 10) ? _flowPercentile(90) : _cycle_maxFlowTemp;
    float p10 = (_flow_sampleCount >= 10) ? _flowPercentile(10) : _cycle_minFlowTemp;
    _tailTrimWarmup(durationSec);   // TASK-1584: tail starts after the effective warm-up (tracker.py:113-116)
    // Task #590: tail-window percentiles (last 180s at 1Hz, or full buffer if shorter).
    // A cycle that self-corrected should not be classified OVERSHOOT from its early peak.
    float tailP90 = (_tail_sampleCount >= 10) ? _tailPercentile(90) : p90;
    float tailP10 = (_tail_sampleCount >= 10) ? _tailPercentile(10) : p10;
    float tailP50 = (_tail_sampleCount >= 10) ? _tailPercentile(50) : (p90 + p10) * 0.5f;
    SATTraceTf(PSTR("SAT cycle classify: fullP90=%.1f tailP90=%.1f tailP50=%.1f tailP10=%.1f tailN=%u\r\n"),
               p90, tailP90, tailP50, tailP10, (unsigned)_tail_sampleCount);
    // Classifier inputs (TASK-1387, cycles/classifier.py). The PID requested setpoint comes from the tail
    // ring per sample (TASK-1585; it drifts across a multi-minute cycle). pwm_state at cycle end: enabled = PWM mode,
    // status IDLE = satPwmIsIdle(), ON = the PWM ON phase (bPwmFlameRequested), on_time_seconds =
    // the last PWM on-time.
    // _sat_requestedSetpoint includes the solar offset, as thermo-nova requested_setpoint (TASK-1323)
    bool  reqSpKnown = false, reqErrKnown = false;
    float reqSpP50 = 0.0f, reqErrP90 = 0.0f;
    _tailReqMetrics(reqSpKnown, reqSpP50, reqErrKnown, reqErrP90);
    bool  pwmEnabled  = (state.sat.eControlMode == SAT_MODE_PWM);
    float onTimeSec   = (float)satPwmLastOnTimeMs() / 1000.0f;
    // hot_water_active_fraction > 0 over the tail (tracker.py:294-296). The tail is every sample at or
    // after tail_start = max(start + min(60, 0.25 * duration), end - 180) (tracker.py:113-116, :237-241),
    // so a DHW sample in the warm-up of a short cycle does not count. The tail is a suffix of the
    // cycle, so the last DHW sample decides. In seconds after flame-on: offset >= max(warm-up, dur - 180).
    const float tailStartSec = fmaxf(fminf(60.0f, 0.25f * durationSec), durationSec - 180.0f);
    bool  dhwInTail   = (_cycle_dhwSamples > 0) &&
                        ((float)_cycle_lastDhwMs / 1000.0f >= tailStartSec);
    float ctrlErrP50 = 0.0f, ctrlErrP90 = 0.0f;
    const bool ctrlErrKnown = _tailCtrlErrPercentiles(ctrlErrP50, ctrlErrP90);   // per-sample setpoints (TASK-1405)
    SATCycleClass cls = _cycleClassify(durationSec, _cycleDetectKind(),
                                       dhwInTail, pwmEnabled, satPwmIsIdle(),
                                       state.sat.bPwmFlameRequested, onTimeSec,
                                       tailP90, tailP50, ctrlErrKnown, ctrlErrP50, ctrlErrP90,
                                       _cycle_setpointAtStart, reqSpKnown, reqSpP50, reqErrKnown, reqErrP90);
    _cycleRecord(cls, durationSec, _cycle_maxFlowTemp, _cycle_overshootSec);

    // Expose the 2nd error metric (AC#1) + shape metrics (AC#4) for state/JSON.
    state.sat.fCycleReqSetpointError         = reqErrKnown ? reqErrP90 : 0.0f;
    state.sat.fCycleTimeInBandSec            = _cycle_timeInBandSec;
    state.sat.fCycleTotalOvershootSec        = _cycle_totalOvershootSec;
    state.sat.fCycleTimeToFirstOvershoot     = _cycle_timeToFirstOvershootSec;
    state.sat.fCycleTimeToSustainedOvershoot = _cycle_timeToSustainedOvershootSec;
    {
      // Map the cycle class enum to a plain word for the observer.
      static const char *const _satCycleWord[] = { "none", "GOOD", "overshoot",
                                                   "underheat", "short", "uncertain",
                                                   "underheat_pwm", "insufficient" };
      const char *verdict = ((uint8_t)cls < (sizeof(_satCycleWord)/sizeof(_satCycleWord[0])))
                            ? _satCycleWord[(uint8_t)cls] : "?";
      satNarratef_P(PSTR("Flame off: cycle %s, %.0fs on, peak flow %.0f\xc2\xb0""C"),
                    verdict, durationSec, _cycle_maxFlowTemp);
    }

    // Record completed cycle into the rolling 4-hour window (Task #227)
    {
      uint32_t onMs  = now - _cycle_flameOnStartMs;
      // The off gap before this cycle: previous flame-off edge to this flame-on (TASK-1409). Unknown when the flame already burned
      // at the first observation (entry 266, Q-TW-1): SAT_OFF_GAP_UNKNOWN, left out of the averages and the duty EMA.
      const bool offKnown = _cycle_offGapKnown && _cycle_lastFlameOffMs > 0 &&
                            (int32_t)(_cycle_flameOnStartMs - _cycle_lastFlameOffMs) >= 0;
      uint32_t offMs = offKnown ? (_cycle_flameOnStartMs - _cycle_lastFlameOffMs) : SAT_OFF_GAP_UNKNOWN;
      float avgDelta = (_cycle_deltasamples > 0)
                       ? (_cycle_sumFlowRetDelta / (float)_cycle_deltasamples)
                       : -1.0f;  // sentinel: no valid data
      _win4hApplyFlush();
      _win4h[_win4hHead].endMs          = now;
      _win4h[_win4hHead].onDurationMs   = onMs;
      // SAT_OFF_GAP_UNKNOWN when not known; a known gap is capped one below it, so a long summer gap never reads as unknown
      _win4h[_win4hHead].offDurationMs  = (offKnown && offMs >= SAT_OFF_GAP_UNKNOWN) ? SAT_OFF_GAP_UNKNOWN - 1 : (offKnown ? offMs : SAT_OFF_GAP_UNKNOWN);
      _win4h[_win4hHead].p90FlowTemp256 = _win4hTemp256(p90);
      _win4h[_win4hHead].avgFlowRetDelta256 = (avgDelta >= 0.0f) ? _win4hTemp256(avgDelta) : -1;   // a small negative must not round to 0
      _win4h[_win4hHead].eClass         = (uint8_t)cls;
      _win4hHead = (_win4hHead + 1) % SAT_WIN4H_SIZE;
      if (_win4hCount < SAT_WIN4H_SIZE) _win4hCount++;

      // Mirror into the reduced-resolution 24h daily window (TASK-891.4 AC#5)
      _dailyRecord(now, onMs, cls, durationSec);
    }

    // Remember this flame-off edge for the next cycle's off-with-demand gating (AC#5)
    _cycle_lastFlameOffMs = now;
    _cycle_offGapKnown = true;

    SATDebugTf(PSTR("SAT cycle #%d: class=%d dur=%.0fs maxFlow=%.1f p90=%.1f p10=%.1f overshoot=%.0fs totOvershoot=%.0fs inBand=%.0fs\r\n"),
            state.sat.iCycleCount, (int)cls, durationSec,
            _cycle_maxFlowTemp, p90, p10, _cycle_overshootSec, _cycle_totalOvershootSec, _cycle_timeInBandSec);

    satCycleApplyEndOfCycle(cls, pwmEnabled);   // last: the cycle is fully recorded (EVENT_SAT_CYCLE_ENDED, TASK-1331)
  }
}

//=== Called periodically to sample flow temp during active cycle ===
void satCycleSample()
{
  if (!_cycle_flameOn) {
    // A status frame with the flame off: from here the off gap runs from a seen moment (a lower bound at the first sample).
    // Statusflags is 0 until the first MsgID 0 frame arrives, so a pass before the boiler status is known proves nothing.
    if (OTcurrentSystemState.Statusflags != 0 || settings.sat.bSimulation) _cycle_offGapKnown = true;
    return;
  }

  uint32_t now = millis();
  float flowTemp = satGetFlowTemp();

  if (flowTemp > _cycle_maxFlowTemp) _cycle_maxFlowTemp = flowTemp;
  if (flowTemp < _cycle_minFlowTemp) _cycle_minFlowTemp = flowTemp;

  // Accumulate flow-return delta for 4-hour window record (Task #227)
  // Tret may be 0 when return temp sensor is absent; only accumulate when plausible.
  float retTemp = satGetReturnTemp();
  if (retTemp > 10.0f && retTemp < 100.0f) {
    _cycle_sumFlowRetDelta += (flowTemp - retTemp);
    _cycle_deltasamples++;
  }

  // Flow sample rings, both 1Hz-gated so they span time, not loop iterations:
  // the per-cycle p90/p10 ring (Task #225) covers the last SAT_FLOW_SAMPLE_SIZE s of the
  // cycle, the tail ring (Task #590) the last SAT_TAIL_SAMPLE_SIZE s (TASK-1269).
  uint32_t nowMs = millis();
  if (nowMs - _tail_lastSampleMs >= 1000UL) {
    _flow_samples[_flow_sampleHead] = flowTemp;
    _flow_sampleHead = (_flow_sampleHead + 1) % SAT_FLOW_SAMPLE_SIZE;
    if (_flow_sampleCount < SAT_FLOW_SAMPLE_SIZE) _flow_sampleCount++;

    _cycleTailSample(nowMs, flowTemp);

    if (++_flow_logTick >= 30) {   // one debug line per 30 samples (30 s)
      _flow_logTick = 0;
      SATTraceTf(PSTR("SAT sample: flow=%.1f n=%u sp=%.1f os=%.0fs\r\n"),
                 flowTemp, (unsigned)_flow_sampleCount, _cycle_setpointAtStart, _cycle_overshootSec);
    }
  }

  // Track overshoot seconds: time flow temp is above setpoint + margin
  float elapsed = (float)(now - _cycle_lastSampleMs) / 1000.0f;
  if (flowTemp > _cycle_setpointAtStart + settings.sat.fPwmSwitchMargin) {
    _cycle_overshootSec += elapsed;
  }

  // --- Shape metrics (TASK-891.4 AC#4) — accumulated over flow-control setpoint error,
  //     post-warmup (Python _build_cycle_shape_metrics uses observation_start after the
  //     effective warmup). Streaming approximation: skip the first SAT_SHAPE_WARMUP_SEC.
  float sinceOnSec = (float)(now - _cycle_flameOnStartMs) / 1000.0f;
  if (sinceOnSec >= SAT_SHAPE_WARMUP_SEC) {
    float ctrlErr = flowTemp - _cycle_setpointAtStart;
    if (fabsf(ctrlErr) <= SAT_IN_BAND_MARGIN_C) {
      _cycle_timeInBandSec += elapsed;               // time_in_band_seconds
    }
    if (ctrlErr >= settings.sat.fPwmSwitchMargin) {  // >= overshoot margin (Python OVERSHOOT_MARGIN_CELSIUS, >=3 to count)
      _cycle_totalOvershootSec += elapsed;           // total_overshoot_seconds
      if (_cycle_timeToFirstOvershootSec < 0.0f) {
        _cycle_timeToFirstOvershootSec = sinceOnSec; // time_to_first_overshoot
      }
      _cycle_overshootStreakSec += elapsed;
      if (_cycle_timeToSustainedOvershootSec < 0.0f &&
          _cycle_overshootStreakSec >= SAT_OVERSHOOT_SUSTAIN_SEC) {
        _cycle_timeToSustainedOvershootSec = sinceOnSec; // time_to_sustained_overshoot (first >=60s run)
      }
    } else {
      _cycle_overshootStreakSec = 0.0f;              // streak broken
    }
  }

  // Phase detection (Task #35)
  SATCyclePhase newPhase = _cycle_phase;
  float setpoint = _cycle_setpointAtStart;
  float band = 1.5f;  // at-setpoint band

  if (flowTemp < setpoint - band) {
    newPhase = SAT_CP_STARTUP;
  } else if (fabsf(flowTemp - setpoint) <= band) {
    newPhase = SAT_CP_STEADY;
  }
  // Cooldown is set on flame-off in satCycleOnFlameChange

  if (newPhase != _cycle_phase) {
    _cycle_phase = newPhase;
    _cycle_phaseStartMs = now;
  }

  _cycle_lastSampleMs = now;
}

//=== Slave configuration (MsgID 3) ===
// OT spec v4.2 (slave configuration flags, ID 3): bit 4 "Master low-off & pump control function" [allowed, not allowed].
// MsgID 3 plays no part in PWM (entries 392/393, ADR-251, as in thermo-nova, which only shows the bit,
// coordinator/serial/binary_sensor.py:54). The reply is only recorded and shown (REST slave_cfg_valid, slave_low_off_denied).
// The permission code itself (satPwmPermitted, satPwmEntryAllowed, satPwmNoteRefused, satCycleCheckLowLoadVeto) is gone (TASK-3151.4).
// Called from the OpenTherm frame decoder for a valid MsgID 3 READ-ACK from the boiler.
void satNoteSlaveConfig(uint8_t hb)
{
  const bool denied = (hb & 0x10) != 0;
  if (!state.sat.bSlaveCfgValid || denied != state.sat.bSlaveLowOffDenied) state.sat.iSlaveCfgChangeMs = millis();
  state.sat.bSlaveLowOffDenied = denied;   // before the valid flag: a reader on the other task never sees a valid reply with the old bit
  state.sat.bSlaveCfgValid     = true;
}

//=== Sustained overshoot: continuous -> PWM (thermo-nova _maybe_enable_pwm_on_sustained_overshoot, heating_control.py:262-305) ===
// Called from the control loop once per tick, before the control mode is applied (Q47 A, entry 88), with the
// tick time. Returns true if the mode was switched. Heat pumps use it too (entry 87).
// The test uses the requested (PID) setpoint, not the final one: the continuous clamp keeps the final setpoint
// within a few degrees of the flow, so comparing against it would almost never see an overshoot.
// flow >= requested + margin counts, equality included (Q43 A; thermo-nova resets only on flow < threshold,
// :288-291). The margin is settings.sat.fPwmSwitchMargin (default 3.0 as thermo-nova, ADR-306; entry 407 had 2.0) and the
// time 60 s (entry 407, as thermo-nova). The 60 s are tickMs - start (Q46 B), so the switch comes on the first tick at
// least 60 s after the first qualifying tick (ticks are never closer than one interval; entry 109). A tick outside CONTINUOUS (:264-266), or within the hot-water guard (:268-274),
// clears the start.
// The margin is settings.sat.fPwmSwitchMargin (thermo-nova's own is 3.0, cycles/const.py:10). TASK-3151.1 (entries 517, 519,
// ADR-305): this is the only way into PWM while the flame burns. Two other ways exist and both act at another moment: the end-of-cycle
// verdict at flame off (satCycleApplyEndOfCycle(): a continuous cycle classified OVERSHOOT, per sample control error) and the restored PWM
// flag at a restart (satRestoreControlMode()). The flame-out fail-safe (flow - request >= 3.0 C for 30 s) and the
// one-PWM-entry-per-flame rule are gone.
bool satCycleCheckOvershootSwitch(float requestedSetpoint, uint32_t tickMs)
{
  // thermo-nova's guards (heating_control.py:264-286): PWM not on yet (:264-266), no hot water now or within 300 s (:268-274), the
  // heater ON with a request above the cold setpoint (:276-283); a failing tick clears the start. A missing flow follows below.
  if (state.sat.eControlMode != SAT_MODE_CONTINUOUS || satDhwGuardActive(tickMs) || !satHeatingDemandOn(requestedSetpoint)) {
    _sustain_overshootRunning = false;
    return false;
  }
  // TASK-3151.4 point d1 (Alexwijn/SAT 5.1.0 heating_control.py:380-382): the switch needs a burning flame; a flame that is out clears the start.
  // Residual heat in a pause (flow high, flame out) is not an overshoot of the burner. Thermo-nova 7beaaf5 has no such condition.
  // Point d2 (5.1.0 :388, :407-415: the flow is compared with the highest request of the last 300 s) is NOT adopted: Sergeant D entry 497
  // (Q-456e A) keeps the comparison with THIS tick's request, below.
  if (!satIsFlameOn()) {
    _sustain_overshootRunning = false;
    return false;
  }
  const float flowTemp = satGetFlowTemp();
  // satGetFlowTemp() is 0.0 for a flow temperature that is missing: never received, Data-Invalid, Unknown-DataID or older than
  // 60 s (SATboilerFeed.h classes; entries 218, 241). Missing clears the start, as thermo-nova (heating_control.py:284-286).
  if (flowTemp <= 0.0f) {
    _sustain_overshootRunning = false;
    return false;
  }

  bool fireSwitch = false;
  if (flowTemp >= requestedSetpoint + settings.sat.fPwmSwitchMargin) {
    fireSwitch = satSustainedFor(_sustain_overshootRunning, _sustain_overshootStartMs, tickMs, SAT_OVERSHOOT_SUSTAIN_MS);
  } else {
    _sustain_overshootRunning = false;
  }
  if (!fireSwitch) return false;

  SATDebugTf(PSTR("SAT: sustained overshoot for %lus (flow=%.1f >= sp=%.1f + %.1f), switching to PWM mode\r\n"),
             (unsigned long)((uint32_t)(tickMs - _sustain_overshootStartMs) / 1000UL), flowTemp, requestedSetpoint,
             settings.sat.fPwmSwitchMargin);
  satNarratef_P(PSTR("Control mode: PWM (flow %.1f stayed above setpoint %.1f + %.1f for %lu s)"), flowTemp,
                requestedSetpoint, settings.sat.fPwmSwitchMargin,
                (unsigned long)(SAT_OVERSHOOT_SUSTAIN_MS / 1000UL));   // TASK-1521
  satSetControlMode(SAT_MODE_PWM);
  satCycleResetSustainGuards();   // _reset_pwm_disable_guards() after pwm.enable() (heating_control.py:304-305)
  return true;
}

//=== Sustained underheat and saturation: PWM -> continuous (thermo-nova _maybe_disable_pwm_runtime, heating_control.py:307-372) ===
// Called after satPwmSchedule() and before the control setpoint of the same tick (saturation reads this tick's off time; an exit
// that fires sends the continuous CS in that tick, entry 134), with the tick time (entry 95, Q46b). Returns true if the mode was switched.
// Both timers reset while PWM is not the mode (:308-311), during hot water and within 300 s after it (:313-315,
// entry 108), and outside the PWM ON phase (:321-323): in the OFF phase the flow is low by design.
// Underheat (TASK-3008, entry 448; thermo-nova heating_control.py:330-344) counts while the flow is at most the requested setpoint minus
// SAT_UNDERSHOOT_MARGIN_C (3.0 C) and resets otherwise; 180 s from the first qualifying tick, counted only once the flame has burned 180 s
// (point a, 5.1.0 heating_control.py:446: entry 456's gate is back; TASK-3151.3 had removed it to follow 7beaaf5, which has none).
// Saturation counts while the last PWM off time is 0, 300 s from the first such tick
// (:359-362), and is only looked at when underheat did not fire (:217-220, :325-329).
// TASK-3151.2 (ADR-305): no start gate; a heating start runs in continuous and both exits count from the first valid tick.
bool satCycleCheckPwmExits(float requestedSetpoint, uint32_t tickMs)
{
  // thermo-nova's guards (heating_control.py:307-328): PWM on (:308-311), no hot water now or within 300 s (:313-315), the heater
  // ON with a request above the cold setpoint (:317-319), PWM in its ON phase (:321-323); a failing tick clears both starts.
  if (state.sat.eControlMode != SAT_MODE_PWM || satDhwGuardActive(tickMs) || !satHeatingDemandOn(requestedSetpoint) ||
      !state.sat.bPwmFlameRequested) {
    _sustain_underheatRunning = false;
    _sustain_saturationRunning = false;
    return false;
  }
  const float flowTemp = satGetFlowTemp();

  // A missing flow temperature (0.0, see satCycleCheckOvershootSwitch) clears the underheat start instead of counting as a very
  // low flow (heating_control.py:333-335, entry 218). The saturation timer does not look at the flow (:353-367).
  // Point a (5.1.0 heating_control.py:446, :481-486 _flame_established): the flame must be lit and have burned 180 s since its flame-on edge
  // (the flame-on edge is processed earlier in the same satControlLoopRun() pass, satCycleOnFlameChange(), so satCycleGetFlameOnStartMs() is
  // the start of the burn now; a flame-off ends it); before that the underheat start is cleared. Saturation below has no such gate (entry 492).
  const bool flameEstablished = satIsFlameOn() &&
                                (uint32_t)(tickMs - satCycleGetFlameOnStartMs()) >= SAT_UNDERHEAT_FLAME_MIN_MS;
  if (flowTemp <= 0.0f || !flameEstablished) {
    _sustain_underheatRunning = false;
  } else if (flowTemp <= requestedSetpoint - SAT_UNDERSHOOT_MARGIN_C) {
    // Entry 492: on a cold start the saturation exit below fires first (about 300 s); this exit is reached when the flame
    // already burns with an off time above 0 and the request then steps up (mid-burn).
    if (satSustainedFor(_sustain_underheatRunning, _sustain_underheatStartMs, tickMs, SAT_UNDERHEAT_SUSTAIN_MS)) {
      SATDebugTf(PSTR("SAT: sustained underheat (flow %.1f <= request %.1f - %.1f for %lus), switching to continuous mode\r\n"),
                 flowTemp, requestedSetpoint, SAT_UNDERSHOOT_MARGIN_C, (unsigned long)(SAT_UNDERHEAT_SUSTAIN_MS / 1000UL));
      satSetControlMode(SAT_MODE_CONTINUOUS);
      satNarrate_P(PSTR("Control mode: continuous (flow stayed below the setpoint, PWM ended)"));   // TASK-1521
      satCycleResetSustainGuards();
      return true;
    }
  } else {
    _sustain_underheatRunning = false;
  }

  // satPwmLastOffTimeMs() is recorded by satPwmSchedule() earlier in the same control tick.
  // Entry 492: saturation is not flame-gated by design. On a cold start with real underheat the duty is above the range-5
  // limit from the first ON tick, so this exit ends PWM at about 300 s after ignition, ahead of the underheat exit above
  // (flame gate 180 s plus sustain 180 s = 360 s). Same end state: continuous, the flame stays continuous (entry 429).
  if (satPwmLastOffTimeMs() == 0) {
    if (satSustainedFor(_sustain_saturationRunning, _sustain_saturationStartMs, tickMs, SAT_SATURATION_SUSTAIN_MS)) {
      SATDebugTln(F("SAT: PWM saturation (off_time=0 sustained), switching to continuous mode"));
      satSetControlMode(SAT_MODE_CONTINUOUS);
      satNarrate_P(PSTR("Control mode: continuous (PWM had no off time left)"));   // TASK-1521
      satCycleResetSustainGuards();
      return true;
    }
  } else {
    _sustain_saturationRunning = false;
  }
  return false;
}

//=== Accessors for cycle timing (used by SATcontrol.ino PWM mode) ===
uint32_t satCycleGetFlameOnStartMs()  { return _cycle_flameOnStartMs; }
uint32_t satCycleGetFlameOffStartMs() { return _cycle_flameOffStartMs; }

//=== Cycle phase name (Task #35) ===
const char* satCycleGetPhaseName()
{
  switch (_cycle_phase) {
    case SAT_CP_STARTUP:  return "startup";
    case SAT_CP_STEADY:   return "steady";
    case SAT_CP_COOLDOWN: return "cooldown";
    default:              return "idle";
  }
}

uint32_t satCycleGetPhaseDurationSec()
{
  if (_cycle_phaseStartMs == 0) return 0;
  return (millis() - _cycle_phaseStartMs) / 1000;
}

//=== Heating Curve Daily Median Recommendation (Task #228) ===
//
// Algorithm:
//   - Once per day: compute the median of intra-day (room - target) error samples.
//     Error = -(state.sat.fError)  because fError = target - room.
//   - Store the daily median for the last 7 days in a ring buffer (7 floats = 28 bytes).
//   - Recommendation:
//       INCREASE  if median < -0.5 C for 3+ consecutive days  (room too cold)
//       DECREASE  if median > +0.5 C for 3+ consecutive days  (room too warm)
//       HOLD      otherwise
//   - Resets to "insufficient" when SAT is disabled or room sensor unavailable.
//   - Daily error ring buffer persists to LittleFS (/sat_hcr.json) so the recommendation
//     survives reboots.

//--- A room error in thousandths of a degree, limited to what 16 bits hold (+/- 32.767 C) ---
static int16_t _hcrToMilli(float degrees)
{
  if (isnan(degrees)) return 0;   // a damaged file; the control loop adds no sample without a room temperature
  if (degrees >=  32.767f) return  32767;
  if (degrees <= -32.767f) return -32767;
  return (int16_t)lroundf(degrees * 1000.0f);
}

//--- Compute median of the intra-day sample buffer (insertion sort IN PLACE) ---
// Destroys the sample order: the caller must empty the ring (head and count to 0) right after it.
// A ring that is not full holds its samples in slots 0..n-1 (satHCRAddSample() keeps head equal to
// count until then) and a full ring is the whole array: sorting slots 0..n-1 covers every sample.
// No copy, because a copy costs 2880 bytes of internal RAM for a function that runs once a day.
static float _hcrIntraMedian()
{
  const uint16_t n = _hcr_sCount;   // read once: satHCRReset() can run on the web server task
  if (n == 0) return 0.0f;
  for (uint16_t i = 1; i < n; i++) {
    int16_t key = _hcr_samples[i];
    int16_t j  = (int16_t)i - 1;
    while (j >= 0 && _hcr_samples[j] > key) { _hcr_samples[j + 1] = _hcr_samples[j]; j--; }
    _hcr_samples[j + 1] = key;
  }
  // Median: upper-middle for even n
  return _hcr_samples[n / 2] / 1000.0f;
}

//--- Save HCR state to LittleFS (called on day-commit) ---
void satHCRSaveState()
{
  // TASK-1900: no save from a SAT simulation run; the real heating-curve recommendation on flash stays (TASK-1869 rule)
  if (settings.sat.bSimulation) return;
  // create=true makes the /sat folder: a fresh filesystem image has none, and without
  // it this open fails and the recommendation never survives a restart (TASK-1286).
  File f = LittleFS.open(FPSTR(SAT_HCR_FILE), "w", true);
  if (!f) return;
  // Format: {"ts":T,"n":N,"h":H,"d":[v0,...,vN-1],"sn":SC,"s":[s0,...,sSC-1]}
  // Written chunk-by-chunk to avoid a large stack buffer.
  time_t ts = time(nullptr);
  char hdr[48];
  snprintf_P(hdr, sizeof(hdr), PSTR("{\"ts\":%lu,\"n\":%u,\"h\":%u,\"d\":["),
             (unsigned long)ts, (unsigned)_hcr_count, (unsigned)_hcr_head);
  f.print(hdr);
  for (uint8_t i = 0; i < HCR_DAYS; i++) {
    char fBuf[8];
    dtostrf(_hcr_dailyMedian[i], 1, 2, fBuf);
    f.print(fBuf);
    if (i < HCR_DAYS - 1) f.print(F(","));
  }
  // Intraday samples: cap at 96 to bound file size on all platforms
  uint16_t saveSamples = (_hcr_sCount > 96) ? 96 : _hcr_sCount;
  char shdr[24];
  snprintf_P(shdr, sizeof(shdr), PSTR("],\"sn\":%u,\"s\":["), (unsigned)saveSamples);
  f.print(shdr);
  for (uint16_t i = 0; i < saveSamples; i++) {
    uint16_t src = (uint16_t)((_hcr_sHead + HCR_INTRADAY_SIZE - saveSamples + i) % HCR_INTRADAY_SIZE);
    char fBuf[8];
    dtostrf(_hcr_samples[src] / 1000.0f, 1, 2, fBuf);
    f.print(fBuf);
    if (i < saveSamples - 1) f.print(F(","));
  }
  f.print(F("]}"));
  f.close();
  SATDebugTf(PSTR("SAT HCR: saved %u days %u intraday samples\r\n"),
             (unsigned)_hcr_count, (unsigned)_hcr_sCount);
}

//--- Load HCR state from LittleFS (called from satCycleInit when NTP is valid) ---
void satHCRLoadState()
{
  satMigrateFile(SAT_HCR_FILE_OLD, SAT_HCR_FILE);
  // TASK-3741: the shared SAT text buffer. satSimEndRestore() checks that it is free first. At boot (initSAT()) nothing can hold it yet;
  // a refused load there would be serious: satPersistAllToFs() writes the empty data over the file from then on. Hence the log line.
  SatTextBufLock lk;
  if (!lk.buf) { SATDebugTln(F("SAT HCR: load skipped: text buffer in use")); return; }
  char* const buf = lk.buf;
  constexpr size_t bufLen = 960;   // same limit as before; the file with its intraday samples is at most about 878 bytes
  static_assert(bufLen <= SAT_TEXT_BUF, "heating-curve recommendation file");
  File f = LittleFS.open(FPSTR(SAT_HCR_FILE), "r");
  if (!f) return;
  size_t len = f.readBytes(buf, bufLen - 1);
  buf[len] = 0;
  f.close();

  char* p;
  unsigned n = 0, h = 0;
  if ((p = strstr(buf, "\"n\":")) != nullptr) n = (unsigned)atoi(p + 4);
  if ((p = strstr(buf, "\"h\":")) != nullptr) h = (unsigned)atoi(p + 4);
  if (n > HCR_DAYS) n = HCR_DAYS;
  if (h >= HCR_DAYS) h = 0;
  _hcr_count = (uint8_t)n;
  _hcr_head  = (uint8_t)h;

  // Parse daily median array
  p = strstr(buf, "\"d\":[");
  if (p) {
    p += 5;
    for (uint8_t i = 0; i < HCR_DAYS; i++) {
      _hcr_dailyMedian[i] = strtof(p, &p);
      if (*p == ',') p++;
    }
  }

  // Restore intraday samples (Task #237)
  unsigned sn = 0;
  if ((p = strstr(buf, "\"sn\":")) != nullptr) sn = (unsigned)atoi(p + 5);
  p = strstr(buf, "\"s\":[");
  if (p && sn > 0) {
    p += 5;
    uint16_t limit = (sn > HCR_INTRADAY_SIZE) ? HCR_INTRADAY_SIZE : (uint16_t)sn;
    _hcr_sHead  = 0;
    _hcr_sCount = 0;
    for (uint16_t i = 0; i < limit; i++) {
      float v = strtof(p, &p);
      _hcr_samples[_hcr_sHead] = _hcrToMilli(v);
      _hcr_sHead = (_hcr_sHead + 1) % HCR_INTRADAY_SIZE;
      if (_hcr_sCount < HCR_INTRADAY_SIZE) _hcr_sCount++;
      if (*p == ',') p++;
    }
  }

  SATDebugTf(PSTR("SAT HCR: loaded %u days, %u intraday samples\r\n"),
          (unsigned)_hcr_count, (unsigned)_hcr_sCount);
}

//--- Reset the daily median recommendation (called when SAT disabled) ---
void satHCRReset()
{
  memset(_hcr_dailyMedian, 0, sizeof(_hcr_dailyMedian));
  _hcr_head   = 0;
  _hcr_count  = 0;
  _hcr_sHead  = 0;
  _hcr_sCount = 0;
  strlcpy(state.sat.sHeatCurveRec, "insufficient", sizeof(state.sat.sHeatCurveRec));
}

//--- Collect an intra-day sample (call from control loop, ~every 15 min) ---
// room_error = room_temp - target_temp = -(state.sat.fError)
void satHCRAddSample()
{
  if (!state.sat.bActive) return;

  float roomError = -state.sat.fError;  // positive: room warmer than target

  // satHCRReset() can run on the web server task in the middle of this function and leave head and count out of step
  if (_hcr_sCount < HCR_INTRADAY_SIZE) _hcr_sHead = _hcr_sCount;
  _hcr_samples[_hcr_sHead] = _hcrToMilli(roomError);
  _hcr_sHead = (_hcr_sHead + 1) % HCR_INTRADAY_SIZE;
  if (_hcr_sCount < HCR_INTRADAY_SIZE) _hcr_sCount++;
  SATTraceTf(PSTR("SAT HCR: sample err=%.2f n=%u\r\n"),
             roomError, (unsigned)_hcr_sCount);

  // Check for day boundary: commit previous day's data
  time_t nowTs = time(nullptr);
  if (nowTs < 1000000L) return;  // NTP not synced yet
  uint32_t dayNum = (uint32_t)(nowTs / 86400UL);

  if (_hcr_lastDayNum == 0) {
    // First call after boot: just record which day we are on
    _hcr_lastDayNum = dayNum;
    return;
  }

  if (dayNum > _hcr_lastDayNum) {
    // New day: commit the accumulated intra-day samples as a daily median
    if (_hcr_sCount >= 2) {
      float med = _hcrIntraMedian();   // sorts the ring in place; it is emptied below
      _hcr_dailyMedian[_hcr_head] = med;
      _hcr_head = (_hcr_head + 1) % HCR_DAYS;
      if (_hcr_count < HCR_DAYS) _hcr_count++;
      SATDebugTf(PSTR("SAT HCR: day %lu committed median=%.2f (%u days stored)\r\n"),
              (unsigned long)dayNum, med, (unsigned)_hcr_count);
    }
    // Reset intra-day buffer for the new day
    _hcr_sHead  = 0;
    _hcr_sCount = 0;
    _hcr_lastDayNum = dayNum;

    // Compute and update the recommendation after each new day
    satHeatingCurveRecommendation();
    satHCRSaveState();
  }
}

//--- Compute the current heating curve recommendation from daily medians ---
// Returns a PSTR-safe const char* (stored in state.sat.sHeatCurveRec for MQTT/JSON).
const char* satHeatingCurveRecommendation()
{
  if (!state.sat.bActive) {
    strlcpy(state.sat.sHeatCurveRec, "insufficient", sizeof(state.sat.sHeatCurveRec));
    return state.sat.sHeatCurveRec;
  }

  if (_hcr_count < HCR_SUSTAIN_DAYS) {
    strlcpy(state.sat.sHeatCurveRec, "insufficient", sizeof(state.sat.sHeatCurveRec));
    return state.sat.sHeatCurveRec;
  }

  // Walk the last HCR_SUSTAIN_DAYS entries (newest-first) from the ring buffer
  // and count how many consecutive days exceed each threshold.
  uint8_t consecIncrease = 0;
  uint8_t consecDecrease = 0;
  for (uint8_t i = 0; i < HCR_SUSTAIN_DAYS; i++) {
    // Walk backwards from newest: index = (head - 1 - i) mod HCR_DAYS
    uint8_t idx = (_hcr_head + HCR_DAYS - 1 - i) % HCR_DAYS;
    float med   = _hcr_dailyMedian[idx];
    if (med < -HCR_THRESHOLD_C) consecIncrease++;  // room too cold
    if (med >  HCR_THRESHOLD_C) consecDecrease++;  // room too warm
  }

  const char* rec;
  if (consecIncrease == HCR_SUSTAIN_DAYS) {
    rec = "increase";
  } else if (consecDecrease == HCR_SUSTAIN_DAYS) {
    rec = "decrease";
  } else {
    rec = "hold";
  }

  strlcpy(state.sat.sHeatCurveRec, rec, sizeof(state.sat.sHeatCurveRec));
  SATDebugTf(PSTR("SAT HCR: recommendation=%s (inc=%u dec=%u n=%u)\r\n"),
          rec, (unsigned)consecIncrease, (unsigned)consecDecrease, (unsigned)_hcr_count);
  if (consecIncrease == HCR_SUSTAIN_DAYS || consecDecrease == HCR_SUSTAIN_DAYS) {
    char _wsMsg[80];
    snprintf_P(_wsMsg, sizeof(_wsMsg), PSTR("{\"type\":\"status\",\"msg\":\"Heating curve: %s gradient recommended\"}"), rec);
    sendWebSocketJSON(_wsMsg);
  }
  return state.sat.sHeatCurveRec;
}

//=== Flush of the 4 h cycle window (Task #237) ===
// The window lives in memory only: nothing writes /sat/sat_cycles.json, a flush removes the file an older version may have left.
// SAT_CYCLES_FILE is defined in SATcontrol.ino (compiled before SATcycles.ino).
static const uint32_t SAT_CYCLES_STALE_SEC = 14400UL; // 4h stale threshold

// Callable from any task (REST runs on async_tcp): it only raises the flag, the loop task empties the ring (_win4hApplyFlush()).
void satFlushCycleWindow()
{
  LittleFS.remove(FPSTR(SAT_CYCLES_FILE));
  _win4hFlushPending = true;
  SATDebugTln(F("SAT: cycle window flushed"));
}

