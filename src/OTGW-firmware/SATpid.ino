/*
***************************************************************************
**  Module   : SATpid.ino
**  Description: PID controller for the SAT (Smart Autotune Thermostat)
**
**  Ported from SAT Python custom component (releases/thermo-nova) pid.py
**  Original SAT component by Alex Wijnholds (https://github.com/Alexwijn/SAT)
**  SAT concept and algorithm design by George Dellas
**
**  PID version 3 with automatic gain calculation, temperature-based
**  derivative (not error-based), deadband mode switching, and single
**  low-pass filtered derivative with magnitude cap.
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**  TERMS OF USE: GNU GPLv3. See bottom of OTGW-firmware.h
***************************************************************************
*/

// --- PID Constants ---
// SAT_PID_DEADBAND (0.1, thermo-nova const.py:16) lives in SATtypes.h: SATcontrol.ino (the zone PID, the curve
// recommendation) is concatenated before this file and reads it too.
static const float SAT_PID_UPDATE_INTERVAL      = 60.0f;   // seconds (pid.py:20, PID_UPDATE_INTERVAL)
// Derivative alpha is now adaptive: alpha = dt / (PID_UPDATE_INTERVAL + dt)
static const float SAT_PID_DERIVATIVE_CAP       = 5.0f;    // Max raw derivative magnitude
// The gain constants are double: the gains are computed and rounded in double, as pid.py does, and stored as float (entry 490).
static const double SAT_PID_AGGRESSION_V3       = 8400.0;
// Kd factor 0.04: Sergeant D decided it (entry 477, which amends 425/427; 0.05 since entry 425, 0.063 before, entry 279). Deliberate
// deviation from thermo-nova pid.py:93, which uses 0.07.
static const double SAT_PID_KD_FACTOR           = 0.04;

// Underfloor divisor=4, radiator divisor=3 for Kp calculation
static const float SAT_PID_KP_DIVISOR_FLOOR     = 4.0f;
static const float SAT_PID_KP_DIVISOR_RAD       = 3.0f;

// --- PID Internal State (static, not exposed) ---
static float  _pid_lastError          = 0.0f;
static float  _pid_previousError      = 0.0f;
static float  _pid_integral           = 0.0f;
static bool   _pid_inBand             = true;   // TASK-1890: the previous integral update was inside the deadband
static float  _pid_rawDerivative      = 0.0f;
static float  _pid_lastRoomTemp       = 0.0f;
static float  _pid_lastCurveValue     = 0.0f;
static uint32_t _pid_lastDerivativeMs = 0;
static bool   _pid_initialized        = false;

// The PID moves on its own 60 s timer, not on the control tick (Sergeant D entry 42; thermo-nova
// climate.py:712-716, PID_UPDATE_INTERVAL = pid.py:20), plus one start-up step (climate.py:137, :143).
// The type is explicit: nothing re-sets this timer, and an untyped CHANGE_INTERVAL_SEC would turn it into
// SKIP_MISSED_TICKS (entry 109). SKIP_MISSED_TICKS: a loop stall gives one step, never a catch-up burst.
DECLARE_TIMER_SEC(timerSATPid, 60, SKIP_MISSED_TICKS);
// Set by satPidReset(): the next satPidService() call takes the start-up step and restarts the timer.
static bool   _pid_startupPending     = true;
// Set at boot and by satPidReset(): the first satPidOutput() leaves the D term out (entry 95 Q39b: D = 0 on the
// first tick after boot or SAT enable), also when satPidRestoreState() pre-loaded a raw derivative.
static bool   _pid_firstOutputPending = true;
// False at boot and after satPidReset(), true from the first valid room temperature on (entry 115). While it is
// false a missing room temperature keeps the restored integral and raw derivative (satPidCurveOnly()).
static bool   _pid_roomSeen           = false;
bool satPidRoomSeen() { return _pid_roomSeen; }
// TASK-1866: true while the PID output is the heating curve alone (satPidCurveOnly(): no room temperature since the boot,
// or it was lost); fPidI may then show the restored integral (entry 115), which is not applied. REST pid_curve_only.
bool satPidCurveOnlyActive() { return isnan(_pid_lastError); }

// When the PID first saw the current room temperature (TASK-1195). It stands in
// for HA's last_changed, by which pid.py times the derivative (climate.py:314).
// satPidReset() leaves it alone: it describes the sensor, not the controller,
// and pid.py's reset() keeps its timers as well.
static float    _pid_roomTempSeen      = NAN;
static uint32_t _pid_roomTempChangedMs = 0;

//=== PID error ===
// target - room, rounded to 3 decimals the way pid.py rounds TemperatureState.error
// (temperature/state.py). Unrounded, 21.0f - 20.9f is 0.1000004 and an error of 0.1
// falls just outside the 0.1 deadband, where pid.py keeps it inside (TASK-1195).
// The zone PID (satZonePidAdvance) uses it too.
float satPidError(float target, float room)
{
  return roundf((target - room) * 1000.0f) / 1000.0f;
}

//=== PID rounding (entries 95, 482, 490) ===
// The roundings are thermo-nova's: kp, ki and kd to 6 decimals (pid.py:71, :82, :93), P, I, D and the raw derivative
// to 3 (:101, :106, :114, :119), the output to 1 (:132). Entry 95 (Q28a) had every value at 3 decimals; entry 482
// amended that for Ki (otherwise Ki rounds to 0 for a small Kp) and entry 490 for kp, kd and the output, "all roundings
// like thermo-nova", with ties like Python as far as float32 allows. As in pid.py the rounding is on read: the held
// integral and raw derivative stay unrounded (pid.py:191-192, :229-230), the integral step uses the rounded Ki.
//
// Python round(x, n) rounds the exact binary value of x and sends an exact tie to the even neighbour: round(45.25, 1)
// = 45.2, round(0.125, 2) = 0.12, but round(2.675, 2) = 2.67 because 2.675 is stored as 2.67499999999999982. The scaled
// product v * 10^n is rounded once by the multiplication, so it can land exactly on .5 when v was just below it;
// fma() returns the exact error of that product and settles the question. The work is done on |v| (round-half-even is
// symmetric), where p - floor(p) and its distance to 0.5 are exact. decimals is 0..6; a non-finite v, or one whose scaled
// value is 2^52 or more, is returned as it is. Values go through double: a float32 input is widened exactly, and a result
// is the double nearest to the decimal, which the caller stores as float (kd of about 1e4 keeps about 3 decimals in float32).
double satRoundHalfEvenDecimals(double v, int decimals)
{
  static const double scales[] = { 1.0, 10.0, 100.0, 1000.0, 10000.0, 100000.0, 1000000.0 };
  if (decimals < 0 || decimals > 6 || !isfinite(v)) return v;
  const double scale = scales[decimals];
  const double a     = fabs(v);
  const double p     = a * scale;
  if (p >= 4503599627370496.0) return v;            // 2^52: already a whole number of units
  const double err   = fma(a, scale, -p);           // a * scale = p + err, exactly
  const double f     = floor(p);
  const double d     = (p - f) - 0.5;               // exact; the sign of d + err is the sign of d, or of err when d is 0
  double n;
  if (d > 0.0 || (d == 0.0 && err > 0.0))      n = f + 1.0;
  else if (d < 0.0 || (d == 0.0 && err < 0.0)) n = f;
  else                                         n = (fmod(f, 2.0) == 0.0) ? f : f + 1.0;   // exact tie: even
  const double r = n / scale;
  return (v < 0.0) ? -r : r;
}

float satPidRound3(float v)
{
  return (float)satRoundHalfEvenDecimals((double)v, 3);
}

//=== Restore PID internal state from persistence (Task #589) ===
// Called from satLoadPidState() after staleness validation.
// Sets _pid_integral and _pid_rawDerivative directly so the very next
// satPidStep() call warm-starts instead of cold-starting from zero.
// satPidReset() leaves _pid_initialized false, so the first step after it still initialises
// timestamps and lastRoomTemp from live data — we only pre-load the
// accumulated values that take many minutes to rebuild.
void satPidRestoreState(float integral, float rawDerivative)
{
  _pid_integral      = integral;
  _pid_rawDerivative = rawDerivative;
  _pid_inBand        = true;   // TASK-1890: the next update outside the band halves the restored value once
  _pid_firstOutputPending = true;   // a restore landing after the first output still gives D = 0 on the next one (entry 95 Q39b)
  // A restore that lands late overwrites the live integral and raw derivative; it does not wait for a reset.
  state.sat.fPidI    = satPidRound3(integral);
  state.sat.fRawDerivative = satPidRound3(rawDerivative);
  SATDebugTf(PSTR("SAT: PID internal state pre-loaded (I=%.4f rawD=%.4f)\r\n"),
             integral, rawDerivative);
}

//=== Controller state for persistence (round 3) ===
// The held state itself, not the published copies: satPidOutput() publishes I = 0 and D = 0 while no error is held,
// which must never reach the file. lastError is 0 while none is held (NAN). D is kd * raw derivative, the term a
// restored state resumes from.
void satPidGetPersistState(float* integral, float* d, float* rawDerivative, float* lastError)
{
  *integral      = _pid_integral;
  *rawDerivative = _pid_rawDerivative;
  *d             = state.sat.fKd * _pid_rawDerivative;
  *lastError     = isnan(_pid_lastError) ? 0.0f : _pid_lastError;
}

//=== The rest of the persisted controller state (TASK-1415, entry 74) ===
// thermo-nova persists five values (pid.py:243-249): integral, last error, raw derivative, last temperature and the
// derivative time. satPidGetPersistState() gives the first three (the last error as 0 while none is held); this gives
// the other two and whether the last error is held. The derivative time is an uptime stamp (millis()); the caller
// stores it as wall-clock time.
void satPidGetPersistLast(bool* errorHeld, bool* tempHeld, float* lastTemp, uint32_t* derivativeMs)
{
  *errorHeld    = !isnan(_pid_lastError);
  *tempHeld     = _pid_initialized;
  *lastTemp     = _pid_lastRoomTemp;
  *derivativeMs = _pid_lastDerivativeMs;
}

// Restore of the last error, the last temperature and the derivative time (pid.py:150-152). The derivative time
// arrives as an uptime stamp, already converted from the saved wall-clock time. Setting _pid_initialized lets the
// first live step compute its derivative from the restored temperature and time, as thermo-nova does after a
// restart. Once a live step has run (a restore that lands late, after NTP) the live values are newer and stay.
void satPidRestoreLast(bool errorHeld, float lastError, bool tempHeld, float lastTemp, uint32_t derivativeMs)
{
  if (_pid_roomSeen) return;
  _pid_lastError     = errorHeld ? lastError : NAN;
  _pid_previousError = errorHeld ? lastError : 0.0f;
  if (!tempHeld) return;
  _pid_lastRoomTemp     = lastTemp;
  _pid_lastDerivativeMs = derivativeMs;
  _pid_initialized      = true;
}

//=== Reset of the integral and the raw derivative (thermo-nova PID.reset(), pid.py:134-137) ====
// Zeroes exactly what thermo-nova zeroes and nothing else: the last error, the last room temperature, the
// timers, _pid_initialized and the start-up flags stay, so the next PID step is a normal step and the
// TASK-1270 first-tick failure cannot come back (satPidReset() is the broad reset and is not used here).
void satPidResetTerms()
{
  _pid_integral      = 0.0f;
  _pid_inBand        = true;   // TASK-1890: a reset starts as if inside the band (halving 0 changes nothing)
  _pid_rawDerivative = 0.0f;
  state.sat.fPidI          = 0.0f;
  state.sat.fPidD          = 0.0f;
  state.sat.fRawDerivative = 0.0f;
  SATDebugTln(F("SAT: PID integral and raw derivative reset"));
}

//=== PID Reset ===
void satPidReset()
{
  _pid_lastError          = 0.0f;
  _pid_previousError      = 0.0f;
  _pid_integral           = 0.0f;
  _pid_inBand             = true;   // TASK-1890
  _pid_rawDerivative      = 0.0f;
  _pid_lastRoomTemp       = 0.0f;
  _pid_lastCurveValue     = 0.0f;
  _pid_lastDerivativeMs   = millis();
  _pid_initialized        = false;
  _pid_startupPending     = true;     // the next satPidService() call takes the start-up step (TASK-1368)
  _pid_firstOutputPending = true;     // the first output after the reset has D = 0
  _pid_roomSeen           = false;

  state.sat.fPidP = 0.0f;
  state.sat.fPidI = 0.0f;
  state.sat.fPidD = 0.0f;
  state.sat.fPidOutput = 0.0f;
  state.sat.fKp = 0.0f;
  state.sat.fKi = 0.0f;
  state.sat.fKd = 0.0f;
  state.sat.fRawDerivative = 0.0f;
}

//=== PID without a room temperature (TASK-1364, entries 38 and 46) ===
// Lost or missing room temperature: no error, so P, I and D are 0 and the output is the
// heating curve. Integral and raw derivative are reset (thermo-nova pid.reset(),
// pid.py:134-137), not frozen. _pid_initialized stays set, so the first step after the
// loss is a normal one. _pid_lastError = NAN marks "no held error": satPidOutput() then
// returns the curve alone (never NaN) until the next step stores a real error.
// Exception (entry 115): while no valid room temperature has been seen since the boot or the last satPidReset(),
// the integral and raw derivative restored from flash are kept, and state.sat.fPidI still shows the restored integral,
// but none of P, I and D is in the output: the output is the curve alone (entries 115, 388 option B; entry 357's
// curve + P + I + D is for 2.1.0). satPidCurveOnlyActive() marks this (REST pid_curve_only, TASK-1866), so a client
// can tell the shown I from the applied one. satSavePidState() does not write (satPidRoomSeen()) so the restored
// state is not overwritten.
// state.sat.fError reads 0 meanwhile: no NaN reaches the publishers, the persisted state or the statistics.
float satPidCurveOnly(float heatingCurveValue)
{
  _pid_lastError     = NAN;
  if (_pid_roomSeen) {                  // a reading was lost: reset (entries 38, 46)
    _pid_integral      = 0.0f;
    _pid_rawDerivative = 0.0f;
    _pid_inBand        = true;   // TASK-1890
    state.sat.fPidI = 0.0f;
    state.sat.fRawDerivative = 0.0f;
  }
  state.sat.fPidP = 0.0f;
  state.sat.fPidD = 0.0f;
  state.sat.fError = 0.0f;
  const float output = (float)satRoundHalfEvenDecimals((double)heatingCurveValue, 1);   // pid.output with P, I and D at 0, 1 decimal (pid.py:132; entry 490)
  state.sat.fPidOutput = output;
  return output;
}

//=== Auto-Gain Calculation (Version 3) ===
// Kp = (SAT_PID_KP_FACTOR 2.0 x curve value) / divisor, entry 666 (Sergeant D): a decided deviation from pid.py:71, which multiplies by the user
// coefficient. The curve value already contains the coefficient (satCalcHeatingCurve), so a tune step still moves Kp, Ki and Kd, only without the
// second coefficient factor. The zone PIDs use the same factor (satZoneKp, entry 668).
// Automatic gains from the heating curve (thermo-nova pid.py automatic_gains=True), each rounded to 6 decimals like
// pid.py:71, :82, :93 (entry 482 for Ki, entry 490 for kp and kd; entry 95 Q28a had 3). Ki and Kd derive from the rounded
// Kp, as pid.py reads self.kp (:82, :93). Computed and rounded in double, then stored as float: kp (about 30) keeps its
// 6 decimals to within one float32 step (2e-6), Ki (about 3e-3) keeps them, Kd (about 1e4) keeps only about 3 decimals.
// A Kp below 0.0042 gives a Ki that rounds to 0 (kp / 8400 < 5e-7); the integral then adds nothing (entry 95 Q28b).
// Kd uses SAT_PID_KD_FACTOR 0.04 (entry 477), not the 0.07 of pid.py:93: kd = 0.04 * 8400 * kp = 336 * kp.
static void _pidCalculateGains(float curveValue)
{
  // Underfloor uses the floor divisor, radiators the radiator divisor. (TASK-891.8: was keyed
  // on '==1'/radiators, which inverted the mapping; now via the heating-system axis.)
  float divisor = (satGetEffectiveHeatingSystem() == SAT_HSYS_UNDERFLOOR) ? SAT_PID_KP_DIVISOR_FLOOR : SAT_PID_KP_DIVISOR_RAD;

  const double kp = satRoundHalfEvenDecimals(((double)SAT_PID_KP_FACTOR * (double)curveValue) / (double)divisor, 6);
  const double ki = satRoundHalfEvenDecimals(kp / SAT_PID_AGGRESSION_V3, 6);
  const double kd = satRoundHalfEvenDecimals(SAT_PID_KD_FACTOR * SAT_PID_AGGRESSION_V3 * kp, 6);

  state.sat.fKp = (float)kp;
  state.sat.fKi = (float)ki;
  state.sat.fKd = (float)kd;
}

//=== Integral Update ===
// Per sergeantd / SAT Python (pid.py): integral is ONLY active INSIDE the
// deadband as a smooth compensator for external heat sources (sun, cooking,
// activity). Outside the deadband, the heating curve replaces the integral
// role. Clamp to [-curveValue, +curveValue] — symmetric (Python: clamp_to_range).
static void _pidUpdateIntegral(float error, float curveValue, bool force)
{
  const float deadband = SAT_PID_DEADBAND;

  // Solar gain freeze (Task #23, TASK-1323): while solar gain is active and the freeze setting is on,
  // the whole integral update is skipped, including the reset outside the deadband. thermo-nova:
  // freeze_integral = solar_gain_snapshot.active and solar_gain.freeze_integral (climate.py:499-502),
  // pid.py:167-168 skips _update_integral(), whose reset is pid.py:187-189 (7beaaf5).
  if (state.sat.bSolarGainActive && settings.sat.bSolarFreezeIntegral) return;

  // Outside the deadband the heating curve takes over. TASK-1890 (entries 329 and 333, ADR-259): the integral is
  // halved once when the error leaves the band and then held; thermo-nova sets it to 0 here (pid.py:187-189),
  // a deliberate deviation. Back inside it accumulates from the held value.
  if (fabsf(error) > deadband) {
    if (_pid_inBand) _pid_integral *= 0.5f;
    _pid_inBand = false;
    return;
  }

  // Inside deadband: integral acts as compensator. No special case for a Ki of 0 (entry 95, Q28b): pid.py always
  // adds and clamps (pid.py:191-192), so a Ki that rounds to 0 adds nothing and the clamp below still applies.

  _pid_inBand = true;   // TASK-1890: back inside, the next exit halves again
  // Accumulate: Ki * error * PID_UPDATE_INTERVAL (fixed 60s per SAT Python)
  _pid_integral += state.sat.fKi * error * SAT_PID_UPDATE_INTERVAL;

  // Clamp integral symmetrically to [-curveValue, +curveValue].
  // Python reference: clamp_to_range(integral, curve_value) → [-curve_value, +curve_value].
  // Negative accumulation is required when room temp overshoots target (mild weather):
  // the integral must be able to nudge flow setpoint below the heating curve.
  if (_pid_integral < -curveValue) _pid_integral = -curveValue;
  if (_pid_integral >  curveValue) _pid_integral =  curveValue;
  // The curve value is the only bound (pid.py:192); the firmware's +-20 cap is gone (entry 75, Q25, TASK-1416).
}

//=== Derivative Update ===
// Per sergeantd / SAT Python (pid.py): temperature-based derivative with
// negative sign (rising temp = negative derivative = damping). Uses adaptive
// alpha for low-pass filter that scales with sample rate.
// Inside deadband: derivative FREEZES at last calculated value (persists as
// heating curve offset). Outside deadband: derivative actively updates.
static void _pidUpdateDerivative(float roomTemp, float error)
{
  const float deadband = SAT_PID_DEADBAND;

  // The timer runs on when the room temperature changed, not on when the PID ran:
  // pid.py stamps every branch with the sensor's last_changed, so dt is the time
  // between two room-temperature changes however often the PID runs (TASK-1195).
  uint32_t changedMs = _pid_roomTempChangedMs;

  // Inside deadband: FREEZE derivative (keep last value), update timestamp only.
  // Uses the CURRENT error to exactly match Python pid.py:205 (abs(state.error) <= DEADBAND);
  // previously checked _pid_lastError, a 1-cycle lag at the deadband boundary. (TASK-893)
  if (fabsf(error) <= deadband) {
    // _pid_rawDerivative keeps its last value — intentional freeze
    _pid_lastDerivativeMs = changedMs;
    return;
  }

  // The previous temperature is the one of the last PID step, overwritten on every step (satPidStep(), as
  // pid.py:171), also when the change below is skipped for coming within 60 s (Sergeant D entry 77, Q27:
  // "match thermo-nova", TASK-1418; this undoes the separate reference of TASK-1195).
  // No temperature change, tested exactly as pid.py:211: just update the timestamp. pid.py checks this before
  // the interval (pid.py:209-213), so an idle call cannot push the next step out.
  float tempDelta = roomTemp - _pid_lastRoomTemp;
  if (tempDelta == 0.0f) {
    _pid_lastDerivativeMs = changedMs;
    return;
  }

  float deltaTime = (float)(changedMs - _pid_lastDerivativeMs) / 1000.0f;

  // A change within the interval of the timer: skip it (pid.py:215-218: delta_time <= PID_UPDATE_INTERVAL).
  // The timer stays put; the previous temperature still moves on at the end of the step (pid.py:171).
  if (deltaTime <= SAT_PID_UPDATE_INTERVAL) return;

  // Temperature-based derivative with NEGATIVE sign (SAT Python convention):
  // rising temp -> negative derivative -> reduces PID output (damping)
  float rawDeriv = -tempDelta / deltaTime;

  // Hard cap first (SAT Python applies cap before filter on extreme values)
  if (fabsf(rawDeriv) >= SAT_PID_DERIVATIVE_CAP) {
    if (rawDeriv > SAT_PID_DERIVATIVE_CAP)  rawDeriv = SAT_PID_DERIVATIVE_CAP;
    if (rawDeriv < -SAT_PID_DERIVATIVE_CAP) rawDeriv = -SAT_PID_DERIVATIVE_CAP;
    _pid_rawDerivative = rawDeriv;
    _pid_lastDerivativeMs = changedMs;
    return;
  }

  // Adaptive alpha low-pass filter (SAT Python: alpha = dt / (interval + dt))
  // Longer dt -> alpha closer to 1.0 (trusts new reading more)
  float alpha = deltaTime / (SAT_PID_UPDATE_INTERVAL + deltaTime);
  float filtered = alpha * rawDeriv + (1.0f - alpha) * _pid_rawDerivative;

  // Final cap
  if (filtered > SAT_PID_DERIVATIVE_CAP) filtered = SAT_PID_DERIVATIVE_CAP;
  if (filtered < -SAT_PID_DERIVATIVE_CAP) filtered = -SAT_PID_DERIVATIVE_CAP;

  _pid_rawDerivative = filtered;
  _pid_lastDerivativeMs = changedMs;
}

//=== Room temperature stamp ===
// Stamps the moment a new room temperature shows up. The control tick calls it every tick and the
// PID step calls it too, so the derivative timer keeps the resolution it had when the PID ran on the
// tick (TASK-1195); calls that see the same temperature leave the stamp alone.
void satPidNoteRoom(float roomTemp, uint32_t nowMs)
{
  if (!(fabsf(roomTemp - _pid_roomTempSeen) < 0.001f)) {   // true on the first call: Seen starts as NAN
    _pid_roomTempSeen      = roomTemp;
    _pid_roomTempChangedMs = nowMs;
  }
}

//=== One PID step (TASK-1368, entry 42) ===
// Moves the held state once: gains, integral, derivative, error. Run by satPidService() every 60 s
// and once at start-up, as thermo-nova pid.update() (pid.py:159-171): no time gate and no
// unchanged-error gate (entry 75 removes the 10 s gate, entry 42 the unchanged-error skip).
// Only the error, the integral, the raw derivative and the last temperature are held between steps;
// satPidOutput() builds the output from them.
void satPidStep(float roomTemp, float targetTemp, float heatingCurveValue, uint32_t nowMs)
{
  float error = satPidError(targetTemp, roomTemp);
  satPidNoteRoom(roomTemp, nowMs);
  // Marked here, not in satPidNoteRoom(): a reading the tick sees first must still trigger the immediate
  // first-reading step in satPidService() (entry 115).
  _pid_roomSeen = true;

  // Initialize on first step
  if (!_pid_initialized) {
    _pid_lastError        = error;
    _pid_previousError    = error;
    _pid_lastRoomTemp     = roomTemp;
    _pid_lastCurveValue   = heatingCurveValue;
    _pid_lastDerivativeMs = _pid_roomTempChangedMs;   // when the current temperature appeared
    _pid_initialized      = true;
  }

  // Calculate gains based on current heating curve
  _pidCalculateGains(heatingCurveValue);

  // Update integral (force update on each PID cycle)
  _pidUpdateIntegral(error, heatingCurveValue, true);

  // Update derivative (temperature-based); pass the current error for the deadband freeze
  _pidUpdateDerivative(roomTemp, error);

  state.sat.fError = error;
  state.sat.fPidI = satPidRound3(_pid_integral);
  state.sat.fRawDerivative = satPidRound3(_pid_rawDerivative);

  // Update tracking variables
  _pid_previousError  = _pid_lastError;
  _pid_lastError      = error;
  _pid_lastRoomTemp   = roomTemp;
  _pid_lastCurveValue = heatingCurveValue;
}

//=== PID output (TASK-1368, entry 28) ===
// Computed on every read from the CURRENT curve, as thermo-nova pid.output (pid.py:126-132, read every
// loop at climate.py:375): curve + kp(curve) * held error + I + kd(curve) * held raw derivative.
// kp and kd follow the live curve (pid.py:60-93), so a changed target or outside temperature reaches the
// output on the next control tick, while error, integral and raw derivative stay as the last step left them.
// A held error of NAN (satPidCurveOnly(): no room temperature) gives the curve alone.
float satPidOutput(float heatingCurveValue)
{
  _pidCalculateGains(heatingCurveValue);
  // The terms are kept as doubles: each is the double nearest to its 3-decimal value, so the sum below is formed in
  // double as pid.py forms it (pid.py:132) and a tie at the 1-decimal rounding falls the way Python's does.
  double P = 0.0;
  double I = 0.0;
  double D = 0.0;
  if (!isnan(_pid_lastError)) {
    P = satRoundHalfEvenDecimals((double)state.sat.fKp * (double)_pid_lastError, 3);        // pid.py:101
    I = satRoundHalfEvenDecimals((double)_pid_integral, 3);                                   // pid.py:106
    if (!_pid_firstOutputPending) D = satRoundHalfEvenDecimals((double)state.sat.fKd * (double)_pid_rawDerivative, 3);   // pid.py:114; entry 95 Q39b: D = 0 on the first output with PID terms
    _pid_firstOutputPending = false;   // only an output that includes the PID terms counts; a curve-only output leaves it set
  }
  state.sat.fPidP = (float)P;
  state.sat.fPidI = (float)I;
  state.sat.fPidD = (float)D;
  state.sat.fRawDerivative = satPidRound3(_pid_rawDerivative);   // pid.py:119

  // PID output = heatingCurveValue + P + I + D (thermo-nova style): the sum of the rounded terms rounded to 1 decimal
  // (pid.py:132; entry 490, entry 95 Q28a had 3)
  float output = (float)satRoundHalfEvenDecimals((double)heatingCurveValue + P + I + D, 1);
  state.sat.fPidOutput = output;
  return output;
}

//=== PID service: the 60 s timer (TASK-1368, entry 42, entry 111) ===
// Called every loop pass of satControlLoopRun() while SAT is enabled and not tripped, flashing or
// waiting on a lost OpenTherm link. It sits before the control tick's early returns (hot water, boiler
// fault, thermal-safe fallback, summer simmer, valves closed): thermo-nova steps its PID on its own timer
// whatever the heating control does (climate.py:712-716), and Sergeant D chose the same (entry 111).
// It stops only when SAT stops; an OpenTherm loss turns SAT off (satDisable() -> satPidReset()), so the
// next pass after the link returns takes a start-up step again.
// Steps: one start-up step after satPidReset(), then one per timerSATPid expiry. No room temperature
// (entries 38, 46): no integration, curve only with P, I and D reset. The zone PIDs ride the same timer.
// The deadband is the fixed 0.1 for the main step and the zone steps alike, also while the room temperature is
// estimated (MQTT takeover): the widening is gone (entry 76, TASK-1417; pid.py:187, :205 use DEADBAND).
void satPidService(uint32_t nowMs)
{
  const bool startup = _pid_startupPending;
  const bool due = startup || DUE(timerSATPid);
  if (!due && _pid_roomSeen) return;
  if (startup) {
    _pid_startupPending = false;
    RESTART_TIMER(timerSATPid);
  }

  float room = 0.0f, target = 0.0f, curve = 0.0f;
  const bool roomValid = satPidGatherInputs(&room, &target, &curve);
  if (!due) {
    // Entry 115: no valid room temperature seen since the boot or reset, so the restored state is held. The first
    // valid reading takes a step at once, as the start-up step would, and restarts the timer; until then the pass
    // between two timer expiries does nothing.
    if (!roomValid) return;
    RESTART_TIMER(timerSATPid);
  }
  if (roomValid) satPidStep(room, target, curve, nowMs);
  else           satPidCurveOnly(curve);
  satZonePidAdvanceAll();
}
