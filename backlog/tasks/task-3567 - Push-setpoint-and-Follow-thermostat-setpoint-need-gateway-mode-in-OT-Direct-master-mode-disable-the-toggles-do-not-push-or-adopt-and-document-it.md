---
id: TASK-3567
title: >-
  Push setpoint and Follow thermostat setpoint need gateway mode: in OT-Direct
  master mode disable the toggles, do not push or adopt, and document it
status: To Do
assignee: []
created_date: '2026-12-18T09:17:06Z'
updated_date: '2026-12-18T09:54:14Z'
labels:
  - docs
  - sat
  - ot-direct
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1463000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester berserker_4e4c (OTGW32, OT-Direct master mode, beta.642, thermostat on the slave side, otenableslave true) reports that the SAT settings Push setpoint to thermostat (satpushsetpoint) and Follow thermostat setpoint (satfollowthermostat) do not work in master mode. Both work only where the gateway sits between thermostat and boiler: the PIC, or OT-Direct gateway mode. In OT-Direct master mode the thermostat is not served. No firmware behaviour change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 SAT settings help text (v2.js labels and help for satpushsetpoint and satfollowthermostat) and the user docs say both work only in gateway mode (PIC, or OT-Direct gateway mode); in OT-Direct master mode the thermostat is not served
- [ ] #2 Web UI: in OT-Direct master mode both toggles are disabled with a one-line hint 'needs gateway mode', and the push-refused hint (satPushRefused) is never shown there
- [ ] #3 Firmware: in OT-Direct master mode SAT does not enqueue TC= for push (no MsgID 16 and 100 writes to the boiler from push), does not adopt a thermostat setpoint, and push_refused stays false; the stored setting values are kept untouched, so switching back to gateway mode restores the behaviour
- [ ] #4 Host tests red first on the current code (TC= enqueued in master mode; push_refused true after 300 s; a thermostat setpoint change adopted), then green after the fix; the same tests show PIC and OT-Direct gateway mode unchanged
- [ ] #5 One Opus refute review of the firmware gate and the UI change; findings fixed or accepted with a reason
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Decision, Robert, interactive CLI 2026-12-18 10:13 (via the coordinator), verbatim: "Nee, in master mode mag een thermostaat volledig genegeerd worden." So: no TC= or MsgID 9 answer path in master mode, no ADR amendment, no firmware change. This task is documentation only.

Fact (capture of the tester, local, not published): 55 of 55 thermostat READs of MsgID 9 were answered Unknown-DataID (data 0000). Code: the master-mode answer comes from the boiler cache (OTDirect.ino handleMasterModeSlaveFrame, around :3712-3781); the PIC-style override answer otdRemoteOverrideReply (:1964-1985) is only called in gateway mode (replyToThermostat, :2002-2005).

Fact: in master mode TC= writes MsgID 16 and 100 to the boiler (setRemoteOverride, OTDirect.ino:3354-3386) and tells the thermostat nothing. The boiler saw MsgID 16 alternate between 21.0 (our TC=) and 16.0 (the thermostat's own write, stored by updateWriteCache(16), :3764-3766). MsgID 100 (0x0101) got Unknown-DataID from the boiler 6 of 6 times.

Fact: SAT pushed TC=21.0 six times, 30 s apart, in 5 minutes (csv/sattc.csv of the capture). TC= is event-driven (satEnqueueIfChangedTC, SATcontrol.ino:924-927), so a repeat needs a bTCAccountedValid reset (satResetCmdCache, SATcontrol.ino:656-666). Cause of the 30 s repeat NOT found; no separate task, because it cannot be stated in one line with file:line. It needs the SAT telnet debug of the same run.

Not verified: Follow thermostat setpoint in master mode. The code path looks intact (OTGW-Core.ino:6347-6349 calls satOnThermostatSetpoint) but the capture holds no thermostat setpoint change (7 thermostat MsgID 16 writes, all 16.0). Under the decision above it is documented as gateway mode only.

Scope widened 2026-12-18 10:33 by the coordinator, under Robert's rule (interactive 10:13): "Nee, in master mode mag een thermostaat volledig genegeerd worden." Trigger: the tester reports that in master mode both toggles stay switchable and the SAT Thermostat page shows "The thermostat refuses the pushed setpoint (it keeps its own value)." Priority medium. Class B for the UI; the firmware gate is small but touches SAT, so one Opus refute review. No build and no push without the coordinator's slot.

Plan (otgw-poc-dev), nothing coded yet. Step 1, tests first: a host test that drives the existing pure functions and the push gate with a master-mode flag, red on current code: TC= is enqueued (SATcontrol.ino:9486-9487, boot :4669), satPushRefusedDecide reports refused after 300 s (:2505-2512, called from satOnThermostatSetpoint :2541), a thermostat setpoint change is adopted (:2523-2531). Step 2, firmware: one helper that says whether the thermostat is served (false only in OT-Direct master mode; IS_MASTER_MODE is defined at OTDirect.ino:145, the single translation unit sees it in SATcontrol.ino). Use it at the three places: the push gate (treat as push off without changing settings.sat.bPushSetpoint), satOnThermostatSetpoint (active=false, push_refused false), and the boot push. Step 3, UI: the toggles and satPushRefused (v2.js:8449) read the mode from the existing otdmode field and disable with the hint; i18n key for the hint. Step 4, docs and help text.

Open question for the coordinator (not decided): if a TC= override is already active when the unit is switched from gateway to master mode, the master-mode state machine (OTDirect.ino:3359-3373) keeps writing MsgID 16 and 100. The gate stops new pushes, but an active override stays until TC=0 or a mode switch clears it. Proposal: SAT sends TC=0 once on entering master mode if its own push is the owner (_sat_tcPushed), not touching a user-set TC=.

Coordinator decision 2026-12-18 10:51 on the open question: yes, SAT sends TC=0 once on entering OT-Direct master mode, only when its own push owns the override (_sat_tcPushed, SATcontrol.ino:931); a user-set TC= is not touched. Added to the plan as step 2b: the firmware gate also releases SAT's own TC= once on the gateway-to-master edge. Red-first test: gateway mode, SAT pushed TC=21.0 (_sat_tcPushed true), mode switches to master: on current code no TC=0 is enqueued (and the override keeps writing MsgID 16 and 100); after the fix exactly one TC=0 is enqueued, and none when _sat_tcPushed is false (user TC=) and none on a second master tick.
<!-- SECTION:NOTES:END -->
