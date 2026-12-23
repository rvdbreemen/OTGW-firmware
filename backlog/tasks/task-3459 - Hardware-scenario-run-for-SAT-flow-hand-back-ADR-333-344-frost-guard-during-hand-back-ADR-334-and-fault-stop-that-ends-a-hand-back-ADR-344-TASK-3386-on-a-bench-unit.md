---
id: TASK-3459
title: >-
  Hardware scenario run for SAT flow hand-back (ADR-333/344), frost guard during
  hand-back (ADR-334) and fault stop that ends a hand-back (ADR-344, TASK-3386)
  on a bench unit
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-16T11:44:30Z'
updated_date: '2026-12-23T06:44:31Z'
labels:
  - sat
  - bench
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1378000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of the 2.0.0 beta that carries TASK-3036 (flow temperature hand-back, ADR-333), TASK-3312 (outside temperature hand-back from PWM pauses PWM, ADR-338), TASK-3336 (frost guard during a hand-back, ADR-334) and TASK-3386 (a boiler fault during a hand-back ends it, ADR-344). Robert waived the hardware scenario runs for that beta (DM 1582723689647046702, quoted verbatim by the bench-tester in the build ledger). The behaviours are proven only by host tests so far, not on hardware. This task runs them on a bench unit with real data. References: TASK-3036, TASK-3312, TASK-3336, TASK-3386 and the waiver above. ADR-347 PWM pause is not in beta.635, check it here once built. No code in this task: a bug found becomes its own task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Scenario plan written and agreed with Robert for each run before it starts (one run per behaviour: invalid or stale flow temperature, fault bit set during a hand-back, outside temperature source missing during PWM)
- [x] #2 Run on a bench unit with real data and a capture per run (telnet log and MQTT or REST read-back), unit and build githash named in the notes
- [x] #3 Flow hand-back (ADR-333) seen: SAT hands control back when ID25 is Data-Invalid or older than 60 s and resumes in the mode it had; or a bug is filed
- [x] #4 Frost guard during a hand-back (ADR-334) seen: it acts when no thermostat is on the bus; or a bug is filed
- [x] #5 Fault stop that ends a hand-back (ADR-344, TASK-3386) seen: a fault during a hand-back ends it, the fault stop takes over (CS=10, CH=0) and the hand-back returns when the bit clears; or a bug is filed
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16 otgw-dev: ADR-347 PWM pause is not in beta.635, check it here once built. The fault stop at SATcontrol.ino:8818-8831 (39dd86b78) sends CS=10 and CH=0 only; it does not call satPwmPauseOnHeaterOff() and sends no configured maximum modulation. Only ADR-344 is built (TASK-3386).

AC1 (2026-12-22): scenario plan written and agreed. Plan per run: OTGW-field-data/_comms/task-3459-run-plan/ (0-common.md, run-1.md flow hand-back and frost guard, run-2.md fault during PWM, during the flow hand-back and with the frost guard on, run-3.md outside temperature missing during PWM, a fault in that hand-back, a lost link during PWM), written by otgw-dev against the code of the SAT build; first recipe by the bench-tester in OTGW-field-data/bench-76/sat-2026-12-22/recipe.md. Robert, 21:36, verbatim: 'Ik ben akkoord met 3459 plan.' Known limits of unit .76, stated before the runs: no boiler, the boiler side is replay; a flow temperature that is Data-Invalid or older than 60 s cannot be made (the flow feed ignores replayed frames), only 'never received 360 s after boot'; commands are shown as issued (OTD: cmd line), not as delivered. Robert, interactive 22:19, on AC2 and AC3, option chosen: 'Bench met replay accepteren (Recommended)': both are ticked on the replay run with this limit in the result line and the ledger, and the task then goes to In Review with a remote-telemetry row. The both-flags case of TASK-3424 cannot be made on .76 and stays host proof.

AC2 to AC5 ticked for the bench-tester on its tick list of 2026-12-23 00:20 (the bench-tester decides the evidence, the keystroke is mine, agreed by the coordinator); typed at 00:19. Build 2.0.0-beta.750+16e6e08 on units .63 (PIC path) and .76 (OTGW32, OT-Direct), telnet capture per run, ledger OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md. AC2: lines 2026-12-22 23:45 (run 1, .63), 23:56 (run 3, .76), 2026-12-23 00:12 (run 3C, .63) and 00:14 (run 2 B and C, .63); 'real data' is replay and SAT simulation without a boiler, accepted by Robert (interactive, 2026-12-22 22:19: 'Bench met replay accepteren (Recommended)'). AC3: line 23:45, run 1: 16 of 17 steps; the invalid flow was made by switching the SAT simulation off, so no fresh ID25; PWM before and after. Limit: Data-Invalid and 'older than 60 s' as such are host only (tests/test_sat_flow_missing_handback_3036.py, 15 OK on 5b9005d93), and the resume in continuous mode is host only. AC4: line 23:45, run 1: 'frost guard on: room 5.0 C <= 6.0 C, no thermostat, SAT off: CS=30 CH=1', the command in the capture as CmdQueue insert cmd[CS=30.0], repeated about every 30 s; the one miss of the run was the search pattern, re-read from the same capture, not re-run. AC5: lines 23:56 (run 3 B, .76) and 00:14 (run 2 B and C, .63). Run 2 part A (fault during PWM) is INVALID (line 00:12: SAT was in continuous at the fault) and proves nothing here; it belongs to TASK-3425 AC5 and is re-run. Limits for all: issued, not delivered on .76; replay; no boiler; 1 run each; both hand-back flags at once is host only (tests/test_sat_fault_frost_3424.py).

Correction 00:20 (coordinator): AC2 is unticked again. The agreed plan holds run 2 part A (fault during PWM), which is INVALID in the ledger (2026-12-23 00:12); AC2 waits until the repeat of that part has its ledger line. Wording for AC3, from run 1 on .63: control_mode 2 (PWM) before the loss and 2 after it, 'PWM resumes' at 23:30:46; the flow loss was made by switching the simulated flow off ('never received after boot'), not by Data-Invalid and not by an age above 60 s. End status of this task is In Review, not Done: the option Robert chose at 22:19 says the task goes to In Review with a remote-telemetry row after the replay run.

Field row: F5 in TASK-3482 (2026-12-23 00:23): remote telemetry of a unit with a real boiler on a public beta that carries 16e6e0871, 14 days (coordinator), one event that behaves as decided is quoted, one that does not becomes a bug task, no event is not a pass.

AC2 ticked again at 00:30: the repeat of the fault-during-PWM part has its ledger line (OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md, 2026-12-23 00:30, .63, PIC path, replay: fault during PWM, CS=10 CH=0, MM=100, PWM paused and resumed). AC2 was on the bench-tester's tick list of 00:20; the coordinator's condition (the repeat in the ledger) is met. Units .63 and .76, build 2.0.0-beta.750+16e6e08, telnet capture per run. All five ACs are ticked; the task goes to In Review, not Done, and waits for field row F5 of TASK-3482.

2026-12-23: public in 2.0.0-beta.750, 2026-12-23 07:03. No acceptance criterion ticked from this.
<!-- SECTION:NOTES:END -->
