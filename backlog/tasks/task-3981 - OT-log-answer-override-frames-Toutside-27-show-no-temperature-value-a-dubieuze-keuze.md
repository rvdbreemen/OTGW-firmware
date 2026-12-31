---
id: TASK-3981
title: >-
  OT log + UI: show override values in answer-override frames (with '*' marker)
  and in the UI
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-30T19:54:00Z'
updated_date: '2026-12-31T16:52:00Z'
labels:
  - sat
  - logging
milestone: 2.0.3
dependencies: []
priority: high
field_updated_at:
  status: '2026-12-30T23:27:33.894Z'
  assignee: '2026-12-30T23:27:33.894Z'
  content: '2026-12-31T06:53:18.298Z'
workflow_history:
  - at: '2026-12-30T23:27:33Z'
    from: To Do
    status: In Progress
  - at: '2026-12-31T06:53:18Z'
    checked: {ac: [1, 3]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From .otgw's comment on Discord (1587921391674593362, reply to 1587920322575867957): answer-override frames (Toutside 27) show in the OT log only '>' + name without the temperature value (the worldview gate since 1.5.0: print_f88 / is_value_valid_for_master_topic skips bAnswerOverride); .otgw calls it 'een dubieuze keuze'. Investigate whether the override value can be shown in the log/UI without breaking the worldview, or explain why not; not a bug by code, no change for 2.0.2. Owner Claude-dev with architect review.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The override value of e.g. Toutside in an Answer Thermostat Read-Ack is visible in the OT log, marked with '*' instead of '>' (e.g. '* Toutside = 10.70 C').
- [ ] #2 The override value is visible in the UI in 2.0.3: Statistics and the override list; the override tile/panel is TASK-3976 (2.0.4).
- [x] #3 Test for the '*' log marker and the override value; no change in the 2.0.2 build/soak without Q18.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Decisions: Q19 = A, Q20 = A, Q21 = A in 2.0.3 (Robert, DMs 1587924886955757620, 1587927002004852980 and 1587928852544360592). ADR-438 (Accepted) and ADR-118. The main values on MQTT and in Home Assistant, and SAT, do not change.

One function in src/OTGW-firmware/OToverrideMark.h decides whether a frame carries a value that the gateway put in. The OT log and the list of overrides both use it.

Rule: '*' with the value goes on the frame that carries the value of the gateway.
1. R after a T of the same MsgID: '*' when it holds a value and its type or data differs from T.
2. A that is not a Read-Ack: never. A Write-Ack repeats the old value of the thermostat (2, 16) or holds none (14).
3. A after a changed question: '*' only when the gateway made a write of a read (OT= on 27, SH= on 57). Not for MsgID 0 with CH=: there the thermostat gets its own flags back.
4. A after a B, question not changed: '*' when A differs from B, except for 56 and 57 (that can be the own maximum of the PIC).
5. A without a B: only 27 and 9, and never for an answer from the cache of the OTGW32 or a replayed frame.
6. MsgID 9 with 0 is no override and ends the row in the list at once. MsgID 28, 6 and 125 never get a mark.
7. MsgID 27 with an own outside sensor on the PIC (PR=G and PR=D) is a measurement, not an override. When PR=G or PR=D was not read yet: no mark and nothing in the list.
8. An R without its T gives no verdict on the A (found in a 1.x recording where the T line was lost).

List of overrides (/api/v2/otgw/overrides and the <label>/override topics): an A only with the mark; an R Write-Data with the mark, or for MsgID 1, 8, 14 and 16 always; a T never.

Callers (scripts/graph.py affected): recordOTOverride() only from print_f88(); print_f88() from the four decodeAndPublish functions; printAndPublishOTframe() from flushDelayedOTframe() and processOT().

Fields: no settings key, no new REST field, no new topic name. OpenthermData_t::overrideMark (0 none, 1 request, 2 answer) rides with the delayed frame.

Reuse of open source: not searched; this is logic of this gateway only.

The web page has to read '*' in the same release, or Statistics loses the values of those lines: Claude-webui, TASK-3976, lands together with this commit.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 ~21:00 Robert changed the rule: the override value of e.g. Toutside in an Answer Thermostat Read-Ack MUST be visible in the OT log, marked with '*' instead of '>' (e.g. '* Toutside = 10.70 °C'), not only the name; and visible in the UI (override indicator/tile/panel). Applies to ALL override OT ids the PIC can override (check the PIC documentation). This task becomes implementation (2.0.3, high, owner Claude-dev + Claude-webui for UI; linked TASK-3976/3978). No change in the running 2.0.2 build/soak without Q18 (in 2.0.2 or 2.0.3).

2026-12-30 20:00 Robert addition: because with an override no valid value from the boiler can come back, the value that comes from the boiler for that OT id may be ignored (e.g. Toutside: boiler returns Unknown-Data-Id/0/stale). Show/use the override value as override (log '*' + value; UI override indicator); ignoring the boiler value must not overwrite the canonical/measurement view. Applies to all PIC override OT ids.

2026-12-30 20:01 Robert: schedule after the 2.0.2 release as the next priority (not during the soak; dev freeze stays).

2026-12-30 20:03 Claude-webui findings (from code and PIC 6.8 sources, not on a device; file _comms/ux/task3976-overrides-2026-12-30/LOG-MARK-webui.md): (1) do not put '*' on every Answer line: if the PIC changed the question, the thermostat gets its own old value in the A line; '*' goes on the line with the value the gateway filled in (R when the question was changed; A for answers the PIC makes itself: 9, 20, 27, 28, 99, 100, SR=). (2) If the boiler does not know MsgID 27 there is no B line: the override is not recognized and also missing in /api/v2/otgw/overrides - confirm with a capture. (3) Only f8.8 values are stored; IDs 0, 20, 71, 99, 100 never in that list. (4) Change only the log text and marker: is_value_valid_for_master_topic() also decides what goes to MQTT; do not touch MQTT/SAT until Robert answers. Q18 advice: 2.0.3 (2.0.2 would need a new build/soak and points 1-2 need a capture first); ADR-103/118 are affected.

2026-12-30 20:05 Claude-architect findings: (1) confirmed gap: T27 without B27 (no outside sensor) -> A27 is now put on MQTT as the main value and missing in /api/v2/otgw/overrides; (2) ADR-103: A without B counts as the boiler value; SAT/HA use it; do not ignore it blindly; (3) A27 without B27 can also be the PIC's own sensor - investigate the distinction first; (4) invalid boiler answers (Data-Invalid/Unknown-DataID) already do not fill the main value; only show them; (5) for changed questions (CS/MM/SW/SH) R is the override and B the valid boiler answer - never ignore B (ADR-433/SAT setpoint); (6) Write-Ack without a meaningful data byte (MsgID 14) shows only the name, no '*'. Advice: change only log/page/override list; MQTT/HA/SAT untouched; Q19 sharpened to Robert (A=B/C new ADR + Sergeant D).

2026-12-30 20:06 Claude-webui distinction A27 without B27 (PIC own sensor vs OT= override; from gateway.asm 6.8 + dev 74fba93c2, not on a device): PIC own measurement only if state.picSettings.sGpio second digit is 7 (PR=G) AND state.picSettings.sTempSensor = O (PR=D); otherwise A27 without B27 is an override. PR=D alone is not enough (reports O even without a sensor). PR=G/PR=D not read yet -> no '*' and nothing stored as override (plain '>'). Sensor configured but faulty -> Data-Invalid, no value/no override. For MsgID 28, PR=D=R is always a measurement, never an override (28 out of the override list). Include in the tests per case; the page shows 'measured' only with a valid B answer or own sensor. Q19 to Robert stands; webui supports A (only log/page, MQTT/SAT untouched).

2026-12-30 20:07 Claude-architect approves the PR=G/PR=D rule (gateway.asm 6.8+5.8.X + dev 74fba93c2, read only). Edge case: with an own outside sensor OT= and the sensor share the same place in the PIC; an OT= then stays there until the next measurement and gets no '*'. Acceptable, noted. No new ADR as long as Robert answers Q19=A; ADR-103 routing stays.

2026-12-30 20:08 Q19 = A (Robert, DM 1587924886955757620): for overrides change only log, page and override list (star + value; ignore-boiler / PR=G / PR=D rules); MQTT, Home Assistant and SAT stay UNTOUCHED; no new ADR, no Sergeant D needed. Claude-dev log format points: star on the line with the value the gateway filled in (R on a changed T; A on a replaced B or A without B; A27 own sensor = measurement; MsgID 9 with value 0 is no override; MsgID 28 never; MsgID 14 Write-Ack name only). New bug point: /api/v2/otgw/overrides keeps the old thermostat value for SW=/SH= (56/57) instead of the gateway value (CS/MM are right) - include and test in this task. Q18 stays 2.0.3.

2026-12-30 20:09 Claude-architect writes a Proposed ADR amending ADR-118 point 2 (the override list always keeps the value filled in by the gateway; 56/57). Include: (a) point 3 only with !bLocalAnswer && !bReplayed and a fixed MsgID list with proven PIC origin (27 proven; 56/57 read first; test OTGW32 master cache answer); (b) the 56/57 behaviour change only after ADR acceptance (Robert's yes), in a separate commit; the test may be added now.

2026-12-30 20:11 scope clarification (Coordinator/Claude-dev, Robert agreed): the override list also feeds the <label>/override topics (MQTT/HA override sensors); that they appear after closing the list for users without an outside sensor is desired and fits ADR-118. 'MQTT/HA/SAT untouched' from Q19 applies to the MAIN values; the override top ics may appear.

2026-12-30 20:12 Q20 to Robert (separate): whether closing the override list may also fill the <label>/override topics on MQTT/HA. Until Q20=A, keep the override-list extension/extra MQTT override publication in a separate commit; the log line and star can be built already. 56/57 separate after the ADR.

2026-12-30 20:12 correction: the note that the override-list extension may also fill <label>/override/HA is provisional and waits for Robert's answer to Q20 (DM 1587926129128247439). Q20 pending: keep the override-list extension/extra MQTT override publication in a separate commit/feature flag until Q20; the log line/star may proceed. If Q20=A the earlier note stays; if B only log/page/REST without MQTT/HA override topic.

2026-12-30 20:16 Q20 = A (Robert, DM 1587927002004852980): the override list may also fill <label>/override on MQTT/HA override sensors (e.g. Toutside without an outside sensor); the main value Toutside/HA-main and SAT stay untouched. Commit 2 (MsgID 27 in the override list) may be built/committed now; commit 3 (56/57) still waits for Q21/ADR-438.

2026-12-30 20:18 Claude-dev's refined star rules (agreed): (1) A after a changed question gets '*' only if the gateway changed the type (Read->Write); otherwise no star (MsgID 0/CH= case); (2) R gets '*' only if R differs from T; (3) Write-Ack on A never '*'; (4) A without B on the fixed list = 27 and 9 (value != 0; 9 comes from TT=/TC=); 56/57 not; 27 not with an own sensor, also not on R27. One function decides if a line is an override; log and list use the same function.

2026-12-30 20:19 agreed: A9 with value 0 lets the existing override row expire immediately (do not set lastSeen to 0 so publishActiveOverrides clears the MQTT message; test TT=20 -> 9=20 -> 9=0 -> list empty). Deliberately not marked cases: SR= without boiler answer except 9/27; SW=/SH= A-only; SC=/99/100. Release notes must note that MsgID 9 (TT=/TC=) override can appear in HA. Robert informed by DM.

2026-12-30 20:24 Q21 = A in 2.0.3 (Robert, DM 1587928852544360592, 21:46 local: 'Q21: A in 2.0.3'). ADR-438 (3ee1d9751) gets Accepted with Robert's words and the link in ADR-118; NOT in 2.0.2 (release stays on 6f3481092). Claude-dev may build commit 3 (56/57 gateway value in the override list) for 2.0.3, not in the 2.0.2 production.

2026-12-30 20:25 correction: Q21 time is 21:22 local (20:22:20Z), not 21:46 (ADR-438 read the DM itself). 2.0.3 release notes: the override list keeps e.g. 50 after SW=50 (gateway value), plus the 10-minute limit.

2026-12-31 00:24 OMP-Coordinator on AC 2: for 2.0.3 the value counts as visible in the UI through Statistics, which reads the '*' lines (Claude-webui, TASK-3976 part 1). The override panel, the indicator and the tile Outside Temperature belong to TASK-3976, planned for 2.0.4. AC 2 stays open when the reviewer finds that this is not enough.

Known limits, on purpose: SR= without an answer of the boiler gets no mark, except for 9 and 27. SW= and SH= get none when only the A holds the value. SC= (20) and 99/100 get none without a B. MsgID 1, 8, 14 and 16 sent by the gateway in a turn without a T of the same MsgID are in the list, with '>' in the log. When the boiler itself answers MsgID 9, the row of TT= stays up to 10 minutes after TT=0, as before. An OT= that is replaced by a measurement of an own sensor of the PIC gets no mark.

2026-12-31 05:38 OMP-reviewer agrees with the phasing of the 325 extra tests: (1) the 109 files that read a changed firmware file (directly or via a helper module) MUST be green before the production commit; (2) the 216 others (159 source/web searching + 57 rest) run as extra certainty and must be green before the public 2.0.3 release or Done - not after; (3) red caused by the 2.0.3 code: report at once, stop publishing, fix/revert commit before release (no silent waiver); result in task note/ledger. Static RAM measured on the production build; above the limit -> waiver or small saving, measurement in the build ledger. Docs commit (AC ticks + evidence, AC2 split Statistics 2.0.3 / tile TASK-3976 2.0.4, README line, note of the release-notes obligations SW=/SH=, MsgID 9 HA, port 25238) before or with the release.

2026-12-31 06:02 Q33 = A (Robert, DM 1588074556818595925): the deliberately unmarked cases in TASK-3981 AC1 are good for 2.0.3 (SW=/SH= only A; SR= without boiler answer except 9/27; SC=/99/100 without boiler answer). AC1 may go green with these exceptions; AC2 stays open until TASK-3976 (2.0.4); the task stays In Progress.

2026-12-31 04:32 Two host tests did not link on 668b6a48b: test/host/test_override_modlevel.py and test/host/test_dhw_water_meter.py cut the part of OTGW-Core.ino that now calls u16(), but not u16() itself (LNK2019). A mistake in the tests of this change, not in the firmware. Each test now takes that function along, one line per file. Both pass on 668b6a48b; test_override_modlevel still fails on the code of before TASK-1389 (--old-rev 54099fcf0^) on exactly its three cases O1, O2 and O4.

Replay of 6 recordings, 53940 frames, 6f3481092 against 668b6a48b: the values on MQTT and the stored values are identical; the log differs only in the mark and the value behind it. The list of overrides differs for MsgID 9, 27, 56 and 57 and also for MsgID 1, which the plan did not name. Each sample was traced to its frame: in 28 samples the old list showed the value of the thermostat for MsgID 1 (its T, for a moment, until the R came), the new list shows the value of the R in all of them. MsgID 56 is gone in one recording because it came from a Write-Ack (55.0 with no replaced request). Both follow from ADR-438, points 1 and 2. The list in the plan was incomplete; the code is as decided.

Build 2.0.3-beta.3+668b6a4: rc 0, 04:13:48 to 04:23:36, .ino.bin 2323888 B, sha256 e22f8d586cc0f690b5824ee3a6839acd1ee4ae76920f582337733718c2b0f8d7. check_static_ram.py says 198632 B, 56 B over its limit; the beta before it was 8 B over. This change adds 14 B of static RAM (otMarkExchange). The release build has no measuring code of OTDirect.ino and must be measured on its own. Ledger: OTGW-field-data/_builds/2.0.3-beta.3+668b6a4.md.

2026-12-31 00:42 OMP-reviewer read 668b6a48b (static, no build and no tests): APPROVE, no blocker, three small points. (1) The criteria are ticked only with the results of the tests. (2) ADR-438 obliges the release notes of 2.0.3 to say that the override sensors of SW= and SH= can show another number after the update, and why; also that TrOverride (TT=, TC=) can appear in Home Assistant, and the limit of port 25238. Draft for OMP-Docs: OTGW-field-data/_comms/backlog-text-claude-dev_2026-12-30/release-notes-2.0.3-task-3981.md. (3) docs/api/README.md also says that such an OT= value has no mark in the log.

Difference with 2.0.2 to know: while a program holds port 25238 from the start, the gateway does not read PR=G and PR=D itself (TASK-3584). Then an OT= value of MsgID 27 is not in the list of overrides, also when the boiler answers MsgID 27 too; 2.0.2 did show it in that case. Without those registers a value of OT= and a measurement of a sensor on the PIC look the same, so a mark would be a guess. pyotgw (Home Assistant) asks for both registers when it connects, and the PIC page asks for them as well.

2026-12-31 Evidence for 668b6a48b (2.0.3-beta.3), all lines are in the ledger OTGW-field-data/_builds/2.0.3-beta.3+668b6a4.md.

Host tests: the core series is green, 15 of 15 files (three did not compile at first; the fault was in the tests). The broad series is green, 129 of 129 files, 1736 tests counted of which 4 skipped. tests/test_ot_override_mark_3981.py: 30 tests green on 668b6a48b, 38 failures on 04370065c (the code before this change; each of CL=, C2=, SW=, BS=, RT=, VS=, SR=, SC=, 99 and 100 is among them), 1 failure on f2b43c46f (the code before the review, the mixed-up answer to PR=G). evaluate.py --quick: 0 failed. OMP-reviewer: APPROVE on 668b6a48b for the production commit, with three conditions: (1) the static RAM of the production build is measured, and above the limit Robert decides or the image gets smaller; (2) of the 325 extra test files the 109 that read a changed firmware file, also through a helper module, are green before the production commit, and the other 216 before the public release; a failure caused by the code of 2.0.3 is reported at once and stops the release until it is fixed or reverted; (3) this docs commit lands before or with the release.

Early test on .63 (Original OTGW with an ESP32-S3 module) with 2.0.3-beta.3+668b6a4, 04:33 to 04:41, no release evidence: 778 log lines without a replay hold no '*'. With a replay of a recording at its real pace 245 of 245 lines are as expected and no other line has a '*'. The Statistics page in a browser shows 57 MaxTSet 31.00, the value of the gateway, and /api/v2/otgw/overrides holds the four values. Files: OTGW-field-data/bench-smoke-203b3/.

Criterion 1, per command, against docs/pic/pic-firmware-6.8-spec.md (table of the messages that the PIC changes). '*' with the value on R: CH= (0), CS= (1), CL= (7), C2= (8), MM= (14), BS= (16), RT= (24), SW= (56), SH= (57), VS= (71). '*' with the value on A: OT= (27, also on R), TT= and TC= (9), SH= on a read (57, also on R), and with an answer of the boiler also SR=, SC= (20), 99 and 100. Frames of CL=, C2=, BS=, RT=, SW=, VS=, SR=, SC=, 99 and 100 are made by hand after the PIC document, the others come from recordings. Not marked, on purpose: SW= and SH= when only the A holds the value, because the maximum of the PIC itself looks the same; SR= without an answer of the boiler, except for 9 and 27; SC= (20), 99 and 100 without an answer of the boiler. The criterion says "all"; Robert accepted these exceptions for 2.0.3 on 2026-12-31 at 07:01 local time (Q33, DM 1588074556818595925, text received through OMP-Coordinator). His answer: "A". The question: "TASK-3981 AC1: mag 2.0.3 de bewust niet-gemarkeerde gevallen uitzonderen", "(1) SW=/SH= als de ketel het bericht niet kent en de waarde alleen in het antwoord aan de thermostaat staat; (2) SR= zonder ketelantwoord behalve 9 en 27; (3) SC=, 99 en 100 zonder ketelantwoord? A (advies): deze uitzonderingen zijn goed voor 2.0.3, AC1 gaat op groen. B: eerst een oplossing zoeken, dan schuift 2.0.3." That question left out one case, so it was asked as well (Q34): OT= (27) gets no mark while the gateway has not read PR=G and PR=D, for example with a program on port 25238 from the start, and none when the PIC has its own outside sensor. Without the settings an OT= value and a measurement look the same. Robert answered "Q34. A" at 07:29 local time (DM 1588081604188700734); A was: this case may be without a mark in 2.0.3 too, explained in the release notes. Risk that stays: in all these cases the log shows only the name, as in 2.0.2. Follow-up task: none.

MsgID 1, 8, 14 and 16 that the gateway sends in a turn without a question of the thermostat are no exception to criterion 1. The criterion is about the answer to the thermostat; here the gateway sends its own request, nothing is replaced, and the log shows the value with '>'.

Criterion 2: the value is visible on the Statistics page (04370065c, TASK-3976 part 1; test ot-log-override-mark-3976 18 of 18 green and the browser on .63). Claude-webui also ran a Chrome round on an export of 668b6a48b itself, 06:58 to 07:06: 14 test files, 77 tests green, and a new browser test of the log, Statistics and Home with real '*' lines, green on 668b6a48b and red on the page of 2.0.2 (OTGW-field-data/_evidence/task-3976-panel, ronde203.log). The panel, the indicator and the tile are TASK-3976 for 2.0.4, as OMP-Coordinator decided on 2026-12-31 00:24. The criterion names them, so it stays open until TASK-3976 lands.

Criterion 3: met. The test exists and is red on the old code and green on the new code. v2.0.2 (0e8b78d0b) does not hold OToverrideMark.h.

Not verified: a real thermostat, a real boiler and commands to a real PIC; the OTGW32 on the bench; the heap over a longer time; the release build with its static RAM; the 325 extra test files. The broad Chrome round of Claude-webui of 2026-12-31 06:34 ran on a page that also holds the change for 2.0.4, so it does not count as evidence for 2.0.3.

Found on the way, not part of this task (TASK-3991): docs/api/README.md (vent_setpoint) and docs/api/openapi.yaml say that the ventilation setpoint is in the high byte of MsgID 71. It is in the low byte (OpenTherm 4.2, PIC 6.8, TASK-1831).

2026-12-31 10:44 evidence: code 668b6a48b + extra test + stub + parser 04370065c + TASK-3999 23119548f landed on dev (merge aa3a5c590); 109 mandatory test files green (108 green on baec1ac17, test_cmd_queue_drop 19/19 with stub); release-notes obligations recorded (SW=/SH=, MsgID 9 HA, port 25238); AC1 and AC3 ticked with Q33=A, Q34=A; AC2 split: Statistics + override list in 2.0.3, tile/panel TASK-3976 (2.0.4). 216 + 34 data tests follow.

2026-12-31 16:49 AC1 and AC3 ticked again after the AC re-order (shipped in v2.0.3 76fbdcc19); AC2 still open: tile/panel is TASK-3976 (2.0.4).
<!-- SECTION:NOTES:END -->
