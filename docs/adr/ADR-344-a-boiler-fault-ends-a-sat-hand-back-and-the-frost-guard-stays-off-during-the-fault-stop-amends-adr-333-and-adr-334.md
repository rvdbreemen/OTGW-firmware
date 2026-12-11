---
id: "ADR-344"
title: "A boiler fault ends a SAT hand-back, and the frost guard stays off during the fault stop (amends ADR-333 and ADR-334)"
status: "Proposed"
date: "2026-12-11"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-333"
  - "ADR-334"
  - "ADR-338"
topics:
  - "sat"
  - "fault stop"
  - "frost guard"
  - "hand-back"
  - "boiler fault"
aliases:
  - "entry 658"
  - "Q-FAULTORDER2"
  - "fault during a hand-back"
  - "fault stop over frost guard"
components:
  - "satRestartStep"
symbols:
  - "satRestartStep"
  - "satFrostGuardService"
  - "satFrostOwnerInput"
  - "bOutsideTempMissing"
  - "bFlowTempMissing"
  - "_sat_quietHandedBack"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-344 A boiler fault ends a SAT hand-back, and the frost guard stays off during the fault stop (amends ADR-333 and ADR-334)

## Status

Proposed, 2026-12-11. Guideline-level per ADR-080: the host test named under Verification checks it once TASK-3386 adds it; it is not wired into evaluate.py. This ADR amends ADR-333 (the flow hand-back of SAT (Smart Autotune Thermostat)) and ADR-334 (the frost guard during a hand-back) in one point: a boiler fault that starts while SAT is handed back for a missing outside temperature or flow ends that hand-back, and the frost guard does not act while the fault stop runs. adr-kit has no amend form, so the front-matter `supersedes` list stays empty and both ADRs stay Accepted for everything else.

## Status History

```yaml
status_history:
  - date: 2026-12-11
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
```

## Context

Terms: CH (central heating enable, MsgID 0 master status bit 0), CS (control setpoint, MsgID 1), MM (maximum relative modulation, MsgID 14), the boiler fault bit (MsgID 0 slave status bit 0). A hand-back is `satDisable()`: SAT sends CS=0, CH=1, MM=T once, stays enabled and lets the thermostat control the boiler until the cause is gone.

SAT hands the boiler back when no outside temperature younger than 1 h exists (`SATcontrol.ino:4564-4578`, flag `state.sat.bOutsideTempMissing`) and, by ADR-333, when the flow temperature is missing (flag `state.sat.bFlowTempMissing`, TASK-3036, not on origin/dev). Code line numbers here are at origin/dev `a89ccd838`; its `src/` is the same as at `5c6883443`.

The fault stop (TASK-3328; register entries 606, 623, 625): while the fault bit is set, `satControlLoopRun()` sends CS=10 and CH=0 every control tick and returns (`:8660-8670`). It runs only when the pass gets past the gates. A fault that is there before the hand-back already wins: the outside-temperature branch returns false while the bit is set, so the pass reaches the fault stop and the flag stays false (`:4565-4569`, entry 629); ADR-333 `:97` says the same for the flow (entry 623). A fault that starts after the hand-back is not reached: with the flag set, `satRestartStep()` returns true (`:4578`) and the pass ends at `:8483`, before `:8660`. Entry 656 (Q-FAULTORDER2, answered A by Robert) decides that SAT then takes control again and stops the boiler.

The frost guard (ADR-294, amended by ADR-334) runs after the control pass (`:8258`). Its owner input is "SAT enabled and not handed back" (ADR-334 `:94`; code `:2909-2910` and `:2838-2841`). During a hand-back with no thermostat on the bus and a measured room at or below 6.0 C it sends CS=30.0 and CH=1 (`:2914-2915`) and repeats CS=30.0 every 30 s (`:2922-2923`). ADR-334 contains no fault term.

So for the sequence "hand-back on, then the fault bit rises, no thermostat on the bus, measured room at or below 6.0 C", entry 656 asks for the fault stop and ADR-334 (`:86`, `:94`) asks for the frost guard. In today's code the guard wins, because the fault stop is never reached. Entry 639 (Q-FAULTFROST1 = A) already put the fault stop above the frost guard while SAT is in control, and left this sequence open. Robert decided on 2026-12-11 that the fault stop wins here too (entry 658, interactive, relayed by the coordinator). That narrows his own entry 608, the frost guard during a hand-back without a thermostat on which ADR-334 rests, for the case with the fault bit set; entry 609 (the 2.0.0 release of ADR-334) is untouched.

A second finding shapes the Must Not. If entry 656 were built with the hand-back flag kept set while the fault stop runs, both senders would run in one pass. The guard's commands bypass SAT's command cache (`satFrostSend()`, `:2891`). SAT sends CH only on a change, with a repair after about 59 s (`:609`, `:612`, `:792-794`), and an unchanged CS again after about 29 s (`:620-621`, `:712-713`). Read from the sender code only, not traced on a board: CH=1 would stand for up to about 59 s after the guard's first send, then CH=0, while CS alternates between 10 and 30 about every 30 s. Neither rule would hold.

The OpenTherm specification defines slave status bit 0 only as "fault indication" (`docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1442-1443`, MsgID 0, LB slave status); MsgID 5 tells the kinds of fault apart (`:1518-1529`). It does not say whether a boiler with bit 0 set can still heat. Sergeant D's statement in entry 639 that it cannot is his statement, not verified here.

## Decision

While SAT is enabled and the boiler fault bit is set, a running outside-temperature or flow hand-back ends: SAT takes control again and sends CH=0 and CS=10, the fault stop of entries 606 and 623, now also after a hand-back by entry 656. A fault stop is not a hand-back in the sense of ADR-334, so the frost guard counts SAT as the owner of the setpoint and does not act, also at a room of 6.0 C or lower (entry 658, the same direction as entry 639). When the bit clears and the outside temperature or flow is still missing, SAT hands back again (CS=0, CH=1, MM=T), and ADR-334 applies again.

The mechanism is the path that entry 629 already uses for a fault before the hand-back: the late fault clears the hand-back flag and lets the pass reach the fault stop; when the bit clears, the existing hand-back branch sends the hand-back again. The frost guard code and the owner-input wording of ADR-334 do not change.

Release: 2.0.0. Robert answered "A" to the option "Alles 2.0.0, zoals hem verteld" for the open fault-stop points of TASK-3386, Q-FAULTORDER2 among them (Discord DM 1580873730844794943, recorded in the TASK-3386 notes and as register entry 661), and the task moved to milestone 2.0.0 the same day; entry 625 releases the fault stop itself in 2.0.0. Decision on the behaviour: Robert (entries 656 and 658), in the direction of Sergeant D's entries 606, 623, 629 and 639.

## Decision Contract

### Must

- In `satRestartStep()`, when a hand-back flag is set (`state.sat.bOutsideTempMissing`, and `state.sat.bFlowTempMissing` once TASK-3036 lands) and the boiler fault bit is set, clear that flag and return false, so the pass reaches the fault stop (`SATcontrol.ino:8660-8670`) at the next control tick. One debug line and one narrate line say that a fault ended the hand-back.
- When the bit clears and the source is still missing, the hand-back goes out again through the existing branch (`:4565-4576`). The fault stop already clears `_sat_quietHandedBack` (`:8666`), so `satDisable()` sends CS=0, CH=1, MM=T.
- While this fault stop runs, the register entries on the fault stop apply unchanged: 641 (MM), 642 (PWM (pulse-width modulation) paused like a full heating-off), 643 (a hot-water draw keeps priority), 644 (resume on the first control tick that sees the bit clear) and 646 (the stop is refreshed while the bit is set).
- The frost guard keeps the owner input of ADR-334 `:94`. Because the flag is false during the fault stop, the guard sees SAT as the owner: an active guard ends without a CS=0 (`SAT_FROST_DROP`, `:2933-2935`; ADR-294 `:73`, ADR-334 `:97`).
- The code comment names entries 606, 623, 629, 639, 656 and 658 and this ADR.

### Must Not

- No variant that keeps the hand-back flag set while the fault stop runs: the fault stop and the frost guard would then both send on MsgID 1 and CH (Context).
- No fault term in the frost guard, and no change to `satFrostOwnerInput()` or `satOwnsControlSetpoint()`.
- No change to the OpenTherm-loss hand-back (`satOtLinkStep()`, entry 647): it goes out whatever the fault bit says, and the fault stop comes back after the boiler answers.
- No change while SAT is switched off: the ADR-294 frost guard acts as before, also with the fault bit set (entry 639 left that case unasked).

### Exceptions

- The hot-water priority of entry 643, which applies to every fault stop: during a draw the pass ends in the hot-water branch before the fault stop (`:8659` comment).

### Verification

- Host test in TASK-3386, next to `tests/test_sat_frost_guard.py` and the fault-stop tests, on the real `satRestartStep()`, the real fault block of `satControlLoopRun()` and the real `satFrostGuardService()`:
  1. Outside-temperature hand-back on, frost guard active, room 5.9 C, no thermostat; the fault bit rises. Over 120 s exactly one sender writes MsgID 1 and CH: CS=10 and CH=0 from the fault stop, and the guard sends nothing after the fault (it ends without a CS=0). Red on origin/dev `a89ccd838` (the guard keeps CS=30 and CH=1, no CS=10) and red on the variant that keeps the flag set (two senders).
  2. The same with the flow hand-back flag, once TASK-3036 lands.
  3. The bit clears while the outside temperature is still missing: the hand-back goes out again (CS=0, CH=1, MM=T) and, with the room still at 5.9 C, the guard enters again.
  4. The bit clears and the outside temperature is back: SAT resumes control, no new hand-back.
  5. Unchanged paths: SAT off with the fault bit set, room 5.9 C, no thermostat: the guard enters (ADR-294). OpenTherm loss with the fault bit set: the loss hand-back goes out (entry 647).
  6. The pass that clears the flag: `satRestartStep()` (`SATcontrol.ino:8483`) runs before the control-tick gate (`:8546`), so the between-tick senders run first on that pass and on every pass until the next control tick (among them `satMaxTSetSendStep()` `:8485`, `satPicCSKeepalive()` `:8522`, `satCmdResend()` `:8534`). From the pass that clears the flag to the first fault-stop send, SAT sends no CS other than 10 and no CH=1. Not checked by reading; the test decides.
- Bench (otgw-bench-tester), when the bench simulator can set slave status bit 0 during an outside-temperature hand-back: CS=10 and CH=0 on the bus and no CS=30 at a room fed at 5.0 C.

## Alternatives Considered

- **B: the frost guard wins during a hand-back (CS=30 and CH=1 until 7.0 C, then the fault stop).** Rejected by Robert (entry 658). It would narrow entry 656, make the result depend on the order of events (with SAT in control, entry 639 stops the boiler at 5 C; with the outside temperature missing first, the guard would heat), and tie the control path to the guard's state, which is evaluated after the pass every 5 s (`:2900`, `:8258`).
- **Keep the flag set and add a fault term to the frost guard's owner input.** It keeps `sat/outside_temp_missing` true during the fault, but it changes the guard and the Must wording of ADR-334 and needs a change in two places instead of one. Not chosen: the entry-629 case already shows the flag false during a fault, so this buys only a status flag.
- **No ADR, code only in TASK-3386.** ADR-333 would still call this order open (`:159`) and ADR-334 would still say the guard acts during every hand-back (`:86`). Rejected: two Accepted ADRs would contradict the code.

## Consequences

**Positive:**

- One rule for every order of a fault and a hand-back: a fault before it (entry 629), a fault after it (entry 656) and a fault with SAT in control (entry 639) all end in the fault stop, with no frost guard action.
- One code site changes; the frost guard does not.
- Only one sender writes MsgID 1 and CH at a time.

**Negative:**

- A boiler whose fault bit does not stop the burner, in a house with no thermostat on the bus, during an outside-temperature or flow outage, gets no frost protection from the gateway for as long as the fault lasts. The OpenTherm specification cannot tell how often bit 0 means "cannot heat". Mitigation: the exposure needs all four conditions at once, and field captures with bit 0 and the MsgID 5 flags show which faults occur. Whether a boiler has a frost protection of its own is not traced (ADR-334 Context).
- `sat/outside_temp_missing` (and later `sat/flow_temp_missing`) reads false while the fault stop runs, although the value is still missing. The entry-629 case does this today (`:4566-4568`), so the behaviour of the flag does not change. The web UI follows the flag: its SAT card leaves "Paused: no outside temperature" (`data/v2.js:7804`) and shows the state the other status fields give; it has no fault state of its own.
- The thermostat loses control for the length of the fault, as entry 656 states for its own option.

## Open Questions

None. Robert's decision (entry 658) settles the conflict; acceptance follows the gates and is Robert's.

## Related Decisions

- **ADR-333 (Accepted)**: amended. Its `:159` says the order of "a fault that starts during a hand-back (Q-FAULTORDER2)" stays open; entry 656 answers it and this ADR settles how it is built. Its `:224` names TASK-3386 with "2.1.0", and its Open Question 8 answer (`:170`) says "milestone 2.1.0" for the same task; both predate Robert's "Alles 2.0.0" (DM 1580873730844794943, entry 661), and the task file on origin/dev `a89ccd838` says milestone 2.0.0. Its fault rule at the moment of the hand-back (`:97`, entry 623) stands.
- **ADR-334 (Accepted)**: amended. Its Decision (`:86`, the guard acts unchanged during an outside-temperature or flow hand-back) does not apply while a fault stop runs, because the fault stop ends the hand-back; its owner input (`:94`) stays word for word.
- **ADR-294 (Accepted)**: unchanged. SAT switched off with the fault bit set is not touched.
- **ADR-338 (Accepted)**: a takeover or resume after the second hand-back follows ADR-338 as for any outside-temperature or flow hand-back. Its `:192` calls two orders not decided: a fault against the OpenTherm-loss hand-back (Q-FAULTOTLOSS1) and a fault that starts after a hand-back (Q-FAULTORDER2). Entry 647 has since answered the first and entry 656 the second; this ADR builds the second. ADR-338 assumes neither answer, so it stands unchanged.
- **ADR-080**: guideline-level; the host test under Verification is the check.

## References

- Register entries 606, 608, 609, 623, 625, 629, 639, 641, 642, 643, 644, 646, 647, 656, 658 and 661 (private register, `docs/sat/decisions/`), cited by number only.
- `src/OTGW-firmware/SATcontrol.ino` at origin/dev `a89ccd838`: `:609`, `:612`, `:620-621`, `:712-713`, `:792-794`, `:2838-2841`, `:2891`, `:2900`, `:2909-2910`, `:2914-2915`, `:2922-2923`, `:2933-2935`, `:4564-4578`, `:8258`, `:8480-8483`, `:8656-8670`.
- ADR-334 `:86`, `:94`, `:97`; ADR-294 `:64`, `:73`; ADR-333 `:97`, `:159`, `:224` (line numbers as of this commit, which adds one `related` line to ADR-333 and to ADR-334).
- `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1442-1443` (MsgID 0, LB slave status, bit 0 "fault indication"; `:1465` is the same bit of MsgID 70, ventilation, and is not meant) and `:1520-1529` (MsgID 5, HB application-specific fault flags).
- Discord DM 1580873730844794943 (Robert, "A", the option "Alles 2.0.0, zoals hem verteld", for the TASK-3386 open points, as recorded in that task's notes and as register entry 661).
- TASK-3386 (fault-stop open points, milestone 2.0.0), TASK-3036 (flow hand-back), TASK-3328 (fault stop, built).
