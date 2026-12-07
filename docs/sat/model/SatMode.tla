------------------------------ MODULE SatMode ------------------------------
(***************************************************************************)
(* Abstract model of the SAT control-mode state machine of the 2.x         *)
(* firmware (TASK-2978), code at origin/dev 0758b2330.                    *)
(*                                                                         *)
(* One Step is 60 s: the boiler, the rooms and the PID request change      *)
(* nondeterministically, the end-of-cycle verdict runs on a flame-off      *)
(* edge, and then the control tick does what the firmware does. The rows   *)
(* R01-R37 named in the comments are the transition table in README.md.    *)
(*                                                                         *)
(* The state holds only what the firmware remembers between ticks. The     *)
(* inputs of a step are bound by \E and never stored, which keeps the      *)
(* state space small.                                                      *)
(*                                                                         *)
(* The recorded rules are checked inside the step with Assert, one rule    *)
(* set per run, chosen by the constant Check. TLC stops at the first step  *)
(* that breaks the chosen rule and prints the trace. Rules name register   *)
(* entries by number only.                                                  *)
(*                                                                         *)
(* Timers are saturating counters in steps of 60 s (the firmware ticks     *)
(* every 30 s; 60 s keeps every timer a whole number of steps):            *)
(* 60 s = 1, 180 s = 3, 300 s = 5, 600 s = 10. A sustained rule fires on   *)
(* the first tick at least its length after the first qualifying tick, so  *)
(* it needs length/60 + 1 qualifying steps.                                *)
(***************************************************************************)
EXTENDS Naturals, TLC

CONSTANTS
  Check,          \* set of rule names to check in this run (see Rules)
  BandMinBurnHP   \* band minimum burn for a heat pump, in steps: 3 (180 s) or 10 (600 s)

(* Register entries per rule (README.md, Properties): C2P_1 517 522 523  *)
(* 525 131 545 410 417 86 19; BAND_7 410 417; START_4 426 56 57; COLD_2  *)
(* 592; COLD_3 519 520 521; BAND_2 376 275; BAND_3 197 376 479; BAND_4   *)
(* 402 403 412 406; BAND_5 401 402 403 328; DHW_1 131 517; P2C_1 448 456 *)
(* 523 545 599 131 86.                                                     *)
Rules == {"C2P_1", "BAND_7", "START_4", "COLD_2", "COLD_3", "BAND_2",
          "BAND_3", "BAND_4", "BAND_5", "DHW_1", "P2C_1", "NONE"}

Cap(x, m) == IF x >= m THEN m ELSE x

\* Assert the rule only in the run that checks it.
Rule(name, cond, msg) == IF name \in Check THEN Assert(cond, msg) ELSE TRUE

ASSUME Check \subseteq Rules /\ BandMinBurnHP \in {3, 10}

VARIABLES
  floor, hp,               \* underfloor heating, heat pump (fixed at boot)
  mode, prevMode, offKind, \* control mode; mode and reason of the last switch-off
  phaseOn,                 \* PWM ON phase
  flame, flameAge,         \* burner lit; steps since flame-on (cap 10)
  dhw, guard,              \* DHW bit; steps since the DHW bit dropped (cap 5)
  coldCut, bandOff, offFor, chSent,
  ovCnt, uhCnt, satCnt     \* sustain counters: overshoot, underheat, saturation

vars == <<floor, hp, mode, prevMode, offKind, phaseOn, flame, flameAge, dhw,
          guard, coldCut, bandOff, offFor, chSent, ovCnt, uhCnt, satCnt>>

\* R01: boot restores CONTINUOUS, or PWM from the saved flag; SAT may be off.
Init ==
  /\ floor \in BOOLEAN /\ hp \in BOOLEAN
  /\ mode \in {"OFF", "CONT", "PWM"} /\ prevMode = "OFF" /\ offKind = "none"
  /\ phaseOn = (mode = "PWM")
  /\ flame = FALSE /\ flameAge = 0 /\ dhw = FALSE /\ guard = 5
  /\ coldCut = FALSE /\ bandOff = FALSE /\ offFor = 0 /\ chSent = FALSE
  /\ ovCnt = 0 /\ uhCnt = 0 /\ satCnt = 0

Step ==
  \E f, am, s \in BOOLEAN,
     boil \in {"normal", "dhw", "fault"},           \* DHW bit (checked first) or fault bit
     room \in {"hot", "below", "lost"},             \* every deciding room >= target + 0.1; not; no room input
     flow \in {"over", "under", "near"},            \* flow >= request + 3.0; flow <= request - 3.0; neither
     req  \in {"low", "mid", "high"},               \* <= cold; in (cold, cold + 0.5]; > cold + 0.5
     evt  \in {"none", "handback", "useroff", "resume"},
     v    \in IF flame THEN {"over", "under", "none"} ELSE {"none"},   \* class of a finished cycle
     p    \in IF mode = "OFF" THEN {FALSE} ELSE BOOLEAN :             \* PWM schedule choice
  LET d   == boil = "dhw"
      flt == boil = "fault"
      rh  == room = "hot"
      rl  == room = "lost"
      o   == flow = "over"
      u   == flow = "under"
      oe  == IF evt \in {"handback", "useroff"} THEN evt ELSE "none"
      re  == evt = "resume"
      \* ---- inputs of this step ----
      fAge   == IF f /\ flame THEN Cap(flameAge + 1, 10) ELSE 0
      grd    == IF d THEN 0 ELSE Cap(guard + 1, 5)
      guardOK == grd >= 5 /\ ~d                   \* R27: 300 s after the DHW bit drops
      \* ---- end-of-cycle verdict at a flame-off edge (R06, R10, R37) ----
      \* no cold, band or DHW-guard gate; a DHW cycle has no verdict
      edge   == flame /\ ~f /\ mode # "OFF" /\ ~dhw /\ ~d
      vPwm   == edge /\ v = "over"  /\ mode = "CONT"
      vCont  == edge /\ v = "under" /\ mode = "PWM"
      m0     == IF vPwm THEN "PWM" ELSE IF vCont THEN "CONT" ELSE mode
      ph0    == IF vPwm THEN TRUE ELSE IF vCont THEN FALSE ELSE phaseOn
      \* ---- the control tick (code order) ----
      cold   == IF coldCut THEN req # "high" ELSE req = "low"   \* R21/R22: one 0.5 C band, every system
      demand == rl \/ ~rh                                       \* R23: lost room keeps demand on
      mbWait == f /\ (m0 = "CONT" \/ ph0) /\ fAge < 3           \* R23: fixed 180 s, every heat source
      cand   == ~demand /\ ~mbWait
      band   == IF bandOff /\ ~cand /\ offFor + 1 < 10 /\ ~rl THEN TRUE ELSE cand   \* R24
      stopE  == band /\ ~bandOff
      relE   == bandOff /\ ~band
      oFor   == IF stopE THEN (IF chSent THEN 0 ELSE 10)
                ELSE IF band THEN Cap(offFor + 1, 10) ELSE 0
      atMaxX == m0 = "PWM" /\ am                                \* R07: no gate
      m1     == IF atMaxX THEN "CONT" ELSE m0
      ovQ    == m1 = "CONT" /\ ~cold /\ ~band /\ guardOK /\ f /\ o   \* R05
      ov     == IF ovQ THEN Cap(ovCnt + 1, 2) ELSE 0
      ovX    == ov >= 2
      m2     == IF ovX THEN "PWM" ELSE m1
      exQ    == m2 = "PWM" /\ ~ovX /\ ~cold /\ guardOK /\ ph0  \* R08/R09: ON phase
      uhQ    == exQ /\ f /\ fAge >= 3 /\ u
      uh     == IF uhQ THEN Cap(uhCnt + 1, 4) ELSE 0
      uhX    == uh >= 4
      stQ    == exQ /\ ~uhX /\ s
      st     == IF stQ THEN Cap(satCnt + 1, 6) ELSE 0
      stX    == st >= 6
      m3     == IF uhX \/ stX THEN "CONT" ELSE m2
      ph3    == IF m3 # "PWM" \/ cold THEN FALSE ELSE IF ovX THEN TRUE ELSE p   \* R11-R19 abstracted
      ch3    == ~cold /\ ~band /\ (m3 # "PWM" \/ ph3)
      normal == mode # "OFF" /\ oe = "none" /\ ~d /\ ~flt
  IN
  /\ flame' = f /\ flameAge' = fAge /\ dhw' = d /\ guard' = grd
  /\ UNCHANGED <<floor, hp>>
  \* ---- rules on the verdict path ----
  /\ Rule("BAND_7", ~(vPwm /\ (bandOff \/ coldCut)),
          "BAND_7: the end-of-cycle verdict moved continuous to PWM while heating was not allowed")
  /\ CASE
        \* R30-R33: switch-off or hand-back
        mode # "OFF" /\ oe # "none" ->
           /\ mode' = "OFF" /\ prevMode' = m0 /\ offKind' = oe /\ phaseOn' = FALSE
           /\ ovCnt' = 0 /\ uhCnt' = 0 /\ satCnt' = 0
           /\ UNCHANGED <<coldCut, bandOff, offFor, chSent>>
        \* R03: the first due tick after OFF writes CONTINUOUS and resets the band
     [] mode = "OFF" /\ re ->
           /\ Rule("START_4", ~(offKind = "handback" /\ f /\ prevMode = "PWM"),
                   "START_4: resume after a hand-back with the flame lit did not keep PWM")
           /\ mode' = "CONT" /\ phaseOn' = FALSE /\ bandOff' = FALSE /\ offFor' = 0
           /\ ovCnt' = 0 /\ uhCnt' = 0 /\ satCnt' = 0
           /\ UNCHANGED <<prevMode, offKind, coldCut, chSent>>
     [] mode = "OFF" ->
           UNCHANGED <<mode, prevMode, offKind, phaseOn, coldCut, bandOff, offFor,
                       chSent, ovCnt, uhCnt, satCnt>>
        \* R26, R28: a DHW or fault tick returns early, sustain timers cleared
     [] mode # "OFF" /\ oe = "none" /\ (d \/ flt) ->
           /\ mode' = m0 /\ phaseOn' = ph0
           /\ ovCnt' = 0 /\ uhCnt' = 0 /\ satCnt' = 0
           /\ UNCHANGED <<prevMode, offKind, coldCut, bandOff, offFor, chSent>>
     [] normal ->
           /\ Rule("C2P_1", ovX => (~band /\ ~cold /\ guardOK /\ f /\ ov >= 2),
                   "C2P_1: overshoot switch without its conditions")
           /\ Rule("COLD_2", (floor /\ req # "low") => ~cold,
                   "COLD_2: underfloor kept the cold cutoff above 22.0")
           /\ Rule("COLD_3", cold => ~ch3, "COLD_3: CH on during a cold cutoff")
           /\ Rule("BAND_2", (stopE /\ m0 = "CONT" /\ f) => fAge >= 3,
                   "BAND_2: continuous band stop before 180 s of burn")
           /\ Rule("BAND_3", (stopE /\ hp /\ f /\ (m0 = "CONT" \/ ph0)) => fAge >= BandMinBurnHP,
                   "BAND_3: heat-pump band stop before its minimum burn")
           /\ Rule("BAND_4", (relE /\ ~rl) => offFor + 1 >= 10,
                   "BAND_4: CH back within 600 s of a band stop")
           /\ Rule("BAND_5", relE => (~rh \/ rl),
                   "BAND_5: CH back after a band stop while the room is still at target + 0.1")
           /\ Rule("DHW_1", (ovX \/ uhX \/ stX) => guardOK,
                   "DHW_1: sustained switch inside the DHW window")
           /\ Rule("P2C_1", uhX => (fAge >= 3 /\ uh >= 4),
                   "P2C_1: underheat exit without its burn time")
           /\ mode' = m3 /\ phaseOn' = ph3
           /\ coldCut' = cold /\ bandOff' = band /\ offFor' = oFor /\ chSent' = ch3
           /\ ovCnt' = (IF ovX THEN 0 ELSE ov)
           /\ uhCnt' = (IF uhX \/ m3 # "PWM" THEN 0 ELSE uh)
           /\ satCnt' = (IF stX \/ m3 # "PWM" THEN 0 ELSE st)
           /\ UNCHANGED <<prevMode, offKind>>

Spec == Init /\ [][Step]_vars

TypeOK ==
  /\ mode \in {"OFF", "CONT", "PWM"} /\ flameAge \in 0..10 /\ guard \in 0..5
  /\ offFor \in 0..10 /\ ovCnt \in 0..2 /\ uhCnt \in 0..4 /\ satCnt \in 0..6
=============================================================================
