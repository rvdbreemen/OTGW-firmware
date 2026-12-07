---
id: TASK-3317
title: >-
  SAT satTarget stayed 20 while the thermostat setpoint was 19 for 12 h with
  Follow thermostat on (Marcel, beta.558): analysis only
status: Done
assignee:
  - '@claude'
created_date: '2026-12-07T08:49:56Z'
updated_date: '2026-12-07T18:54:52Z'
labels:
  - sat
  - analysis
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1284000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Report of Marcel (beta 558, heating mode Eco, Follow thermostat setpoint ON, Push setpoint OFF): satTarget 20 against thermostat 19 for more than 12 h. Evidence: OTGW-field-data/_comms/marcel_2026-12-07/ (otgw-graph-20261207-080555.csv, 433 rows 06 Dec 17:56 to 07 Dec 08:05, no gap above 400 s; image.png). ANALYSIS ONLY: no behaviour proposal without Sergeant D. Findings are in the task notes.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 10:0x (otgw-dev), ANALYSIS, all locations opened this session in wt-lowheap = origin/dev 8b81828cd. DATA (marcel_2026-12-07/otgw-graph-20261207-080555.csv, 433 rows, 2-min samples, no gap above 400 s): satTarget is empty until 06 Dec 18:18 (SAT not active), then 20 while the thermostat setpoint (roomSet) is 19; 18:42 satTarget 19, 18:44 20 again; roomSet shows 20 at 18:46 and 18:52 and 19 at 18:48 and 18:54; from 18:54 roomSet stays 19 and satTarget stays 20 (394 of 433 rows carry satTarget 20); 07 Dec 07:28 satTarget 19.5, 07:30 19, then 19 until the end; room 19.2 to 20.1, CH off with chSet 10 from 07:28. CODE FACTS: (1) the default target is 20.0 (SATtypes.h:546 fTargetTemp), so a unit that never adopted a thermostat value shows exactly 20. (2) The follow path only reacts to a CONFIRMED EDGE of the thermostat's MsgID 16 T frame: satOnThermostatSetpoint() (SATcontrol.ino:2407) calls satFollowThermostatDecide() (:2379-2396): not active (SAT off or option off) forgets the baseline and adopts nothing; the first value after boot or after the option is switched on is only RECORDED (haveLast false, :2385); a change below 0.095 C is ignored; a new value must be seen in two consecutive frames within 0.05 C (debounce); with push off every confirmed edge is adopted (:2391). So a thermostat that sits at 19 and does not change gives NO edge: after a boot (or enable) the target stays at the stored/default 20 until the thermostat setpoint changes. (3) Adoption goes through satAdoptThermostatSetpoint() (:2318): updateSetting(SATtargettemp) and, when the value equals a preset value (satPresetForValue, within 0.05 C), that preset becomes active. (4) Other writers of fTargetTemp: preset handler (:2277, :2285), window restore (:2462), activity preset (:2490), a restart restore of a held preset (:2149), updateSetting SATtargettemp from REST/MQTT/UI (settingStuff.ino:1251-1261, satHandleTargetTemp SATcontrol.ino:3898; a target that matches a preset value activates that preset, :3890-3896). Heating mode Eco is the zone-decision mode (ADR-250 reading), NOT a writer of the target: I found no code path in which Eco writes satTarget (not verified against every UI file). NOT FOUND IN THE CODE: any periodic re-sync of the target to the current thermostat setpoint; any rule that resolves 'target 20 vs thermostat 19' without a thermostat edge. WHAT THE DATA CANNOT SHOW (needs the telnet/SAT narration around 06 Dec 18:40-18:56 and 07 Dec 07:25-07:32 from Marcel: SATFOLLOW recorded=.. adopted=.. lines, 'SAT: follow thermostat: target' lines, preset topic, reboot/uptime): (a) why the 20 -> 19 thermostat edge at about 18:52-18:54 did not adopt (debounce of two frames, SAT disabled for a moment, a reboot between: the first value after boot only records), (b) what wrote 19.5 and 19 at 07:28-07:30 (a person, a preset, HA, or a thermostat edge). HYPOTHESIS (not established): the unit rebooted or SAT was re-enabled after the last 20 edge, so the first thermostat value 19 only recorded and the stored target 20 stayed. NO behaviour proposal: if this is wanted (adopt at boot / first frame), that is a SAT behaviour change for Sergeant D (entries on follow thermostat and TASK-1259 first). Next: ask Marcel for the debug capture of those two windows (or his uptime/boot counter and the SAT narration).

2026-12-07 10:3x (otgw-dev), follow-lag answers for the coordinator's questions on the new CSV otgw-graph-20261207-100616.csv (09:06-10:06, ~10 s rows): roomSet 19->20 09:54:45, satTarget ->20 09:57:55 (190 s); roomSet 20->19 09:59:10, satTarget ->19 10:03:35 (265 s); one row with satTarget empty at 09:37:00 (looks like a restart, not proven). There is NO timer in the follow path: OTGW-Core.ino:6335-6338 passes every thermostat T frame MsgID 16 Write-Data to satOnThermostatSetpoint() (SATcontrol.ino:2407); satFollowThermostatDecide() (:2379-2396) makes a new value a candidate on its first frame (:2388) and adopts it on the next frame with the same value within 0.051 C (:2389-2391, push off: return true); a different value in between restarts the candidate, a value within 0.095 C of the baseline cancels it. So lag = time between two consecutive MsgID 16 frames of his thermostat (+ up to 10 s graph sample): 190 s and 265 s fit if his thermostat repeats MsgID 16 about every 3 to 4.5 minutes; the code gives no upper bound (the earlier '1.5 min best, 3 min worst' had no code basis). 12 h stuck 06->07 Dec: the code can explain it (first value after boot or enable only records, :2385-2386; target stays the stored/default 20.0, SATtypes.h:546, while the thermostat does not change) but the data cannot prove it: the 2-min CSV would miss a restart of about a minute (a restart is one empty 10 s row in the new CSV). Debounce restarts with a thermostat flipping 20/19 every 2-4 min (18:42-18:54) are a second possible cause. NOT FOUND in the code: a periodic re-sync of satTarget to the thermostat, adoption of the first value after boot. Evidence needed: SATFOLLOW debug lines (SATcontrol.ino:2423-2425) with timestamps or an otframes capture of T frames MsgID 16 around 06 Dec 18:40-19:10, plus bootcount/uptime. No behaviour proposal.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Analysis delivered, no code changed, no behaviour proposal (needs Sergeant D). Findings in the task notes with file:line opened in wt-lowheap at origin/dev 8b81828cd: the follow path reacts only to a confirmed edge of thermostat MsgID 16 (satOnThermostatSetpoint SATcontrol.ino:2407, satFollowThermostatDecide :2379-2396); the first value after boot or enable is only recorded, so a stored or default target 20.0 (SATtypes.h:546) stays while the thermostat sits at 19; follow lag equals the time between two consecutive MsgID 16 frames (190 s and 265 s fit), there is no timer. NOT established: why the 12 h case stuck (reboot or SAT re-enable vs debounce flip 20/19; the 2-min CSV cannot show a restart of about a minute) and what wrote 19.5 and 19 at 07:28-07:30. Needed to settle it: Marcel's SATFOLLOW debug lines and uptime or bootcount around 06 Dec 18:40-19:10 and 07 Dec 07:25-07:32. Follow-up: none opened; if the capture confirms adopt-at-boot is missing, a new task and a question to Sergeant D follow (entries on follow thermostat, TASK-1259). Robert, 2026-12-07 19:52 (interactive): close it.
<!-- SECTION:FINAL_SUMMARY:END -->
