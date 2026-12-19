---
id: TASK-3003
title: >-
  SAT: skip boiler writes (SH=, MM=, SW=, TP=) whose MsgID the gateway already
  knows as unsupported (gruijter, Intergas)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-21T12:41:00Z'
updated_date: '2026-12-17T09:43:36Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1127000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
gruijter, #alpha-testing 2026-11-21 (msg 1573678885206364363), beta.408, Intergas + PIC: unsupported_msgids = 15R,28R,49R,57R,99R,117R,118R,119R,121R,122R,14W,57W. SAT still sends SH= (57W) after each restart and max-setpoint change, the boiler refuses, sat/sh_rejected stays true (a permanent SAT problem in HA/Homey); MM= (14W) silently does nothing. SAT already checks isBoilerMsgIdUnsupportedRead(25/28) (SATcontrol.ino:2172, 2213, 3061) but none of its writes check the unsupported list. His proposal: one helper for SAT's boiler commands that skips a known-unsupported MsgID (log once), keep sh_rejected false then, maybe publish sat/skipped_cmds. CONFLICT: entry 252 (Robert, 2026-11-03): a rejected SH= is observed and published and SAT keeps sending it by the normal rules. Skipping writes changes how SAT controls the boiler, so it needs Robert's release and, for the control part, Sergeant D's view (sat-ground-truth rules).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert's decision recorded (keep entry 252, or skip known-unsupported writes, or only change how sh_rejected is shown)
- [x] #2 If a behaviour change is chosen: Sergeant D's view recorded as an entry before the code changes
- [ ] #3 Host test on the real SAT command path red/green, and a check on gruijter's next capture
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-26 AC1 decision (Robert, interactive session, relayed by the coordinator): 'Alleen de weergave van sh_rejected aanpassen'. That is the third option of AC1: only change how sh_rejected is shown. Label needs-maintainer-ok removed.

2026-11-26 AC2 not needed: no SAT behaviour change (Robert 2026-11-26). SAT keeps sending SH= and the other boiler writes as entry 252 says, so there is no question for Sergeant D and no new entry. The AC text stays as written.

2026-11-26 owner: otgw-webui (SAT owner) plans it. Scope: sat/sh_rejected must no longer show a permanent problem for a MsgID the boiler always reports as unsupported (gruijter: 57W on Intergas). Read SATcontrol.ino:2172, 2213 and 3061 and every place where sh_rejected is set and published; check the HA and Homey consumers of that topic. Milestone 2.0.0 stays, size small. AC3 stays open: host test red/green on the real path plus a check on gruijter's next capture.

2026-12-07 07:xx (otgw-dev). State check before the restack: the lane code of 27 Nov (lane/ba-3003 363844d40) was NEVER on origin/dev (coordinator's premise was wrong; SATboilerFeed.h:92 on dev maps Data-Invalid AND Unknown-DataID to SatShVerdict::Rejected, the enum has no Unsupported). Restacked here on origin/dev as a firmware commit: SatShVerdict::Unsupported (iShVerdict 3), sat/sh_rejected true only for Data-Invalid (== 2), REST sh_write 'unsupported' for 3, docs/api/MQTT.md + docs/sat/firmware-sat-spec.md paragraph. RED on current origin/dev code: tests/test_sat_max_tset.py with the lane's extension: 3 failures (answers u -> '2' != '3'; rejected/sent-by-normal-rules case; topic/REST source check '"unsupported"' not found), OTGW-field-data/_comms/3003_red.txt; GREEN on the fix: 'Ran 38 tests OK' (3003_green.txt). AC2 reading (for the architect's confirmation via the coordinator): the change is display only (Robert 2026-11-26, AC1): SAT still sends SH= by its normal rules and nothing about CS/MM/CH/PWM changes, entry 252 'SAT keeps sending SH= by its normal rules (no stop after a rejection)' is unchanged. BUT entry 252's wording also says a Data-Invalid OR Unknown-DataID answer is recorded as 'rejected': this change reclassifies Unknown-DataID as 'unsupported', so entry 252's naming of the verdict is changed by Robert's 2026-11-26 decision. I found no register entry for that decision in the register copy at hand (80e9571, may lag): it has to be recorded in docs/sat/decisions/sergeant-d-corrections.md (private repo) by the register owner BEFORE this lands, quoting Robert's words and message id; I did not write it. AC3: host test red/green done above; the real-capture check on gruijter's next capture stays OPEN and is named as not verified.

2026-12-07 07:1x (otgw-dev): register entry 603 (OTGW-sat-decisions commit 2cc4bee, written by otgw-docs, relayed by the coordinator 07:09) records Robert's 2026-11-26 decision: it changes only the DISPLAY part of entry 252 (Unknown-DataID shown as unsupported, sat/sh_rejected true only for Data-Invalid); entry 370 stays; open in the entry: the gruijter capture check (AC3) and which topic HA/Homey read for 'unsupported'. This commit follows entry 603. Citation correction: on origin/dev the enum comment is at SATboilerFeed.h:82 and the rule line 'if (dataInvalid || unknownDataId) return SatShVerdict::Rejected' at :92 (I wrote :79 for the enum earlier; :79 is the enum declaration line). The submodule pointer to 2cc4bee goes through the coordinator's docs slot, not through this lane.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (54955e300), first in beta.581; AC1 (Robert's decision) ticked. AC2 ticked as not applicable on the coordinator's instruction (register entry 603, by number only): no Sergeant D entry is needed before code; I did not re-read the entry in this audit. Open AC3 (host test red/green on the real SAT command path and a check on gruijter's next capture) needs field data. SAT behaviour untouched by this audit.

Waiver AC3 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "Host test on the real SAT command path red/green, and a check on gruijter's next capture"

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Display-only change by Robert's decision (entry 603 by number); real-code SAT test red on old, green on fix, in beta.581.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code 54955e300, first published beta v2.0.0-beta.581. Host tests run this session by the otgw-architect analysis: tests/test_sat_max_tset.py: Ran 38 tests in 21.594s / OK (red on old: recorded: OTGW-field-data/_comms/3003_red.txt shows 3 failures (read), 3003_green.txt 'Ran 38 tests OK' (read)). Open ACs: AC3 waived (bench/field/build/decision AC, host test is the substitute). NOT shown: gruijter capture check not done (field observation). Which HA/Homey topic reads 'unsupported' stays open in entry 603 per notes. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
