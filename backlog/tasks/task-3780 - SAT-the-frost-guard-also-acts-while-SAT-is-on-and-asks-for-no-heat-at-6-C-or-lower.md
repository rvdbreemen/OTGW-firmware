---
id: TASK-3780
title: >-
  SAT: the frost guard also acts while SAT is on and asks for no heat at 6 C or
  lower
status: In Review
assignee: []
created_date: '2026-12-23T18:30:22Z'
updated_date: '2026-12-27T04:27:21Z'
field_updated_at:
  content: '2026-12-27T04:27:21.585Z'
  status: '2026-12-27T04:27:21.585Z'
labels:
  - firmware
  - sat
milestone: 2.0.0
dependencies: []
priority: high
type: enhancement
ordinal: 3739000
workflow_history:
  - at: '2026-12-23T18:32:13Z'
    status: To Do
  - at: '2026-12-27T04:27:21Z'
    from: To Do
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:18: "Ja, ook met SAT aan (Recommended)". Today the guard does nothing while SAT owns the setpoint (SATcontrol.ino:3049, :3120 at deb2301e3). Calculated by the architect, not measured: target 5 C, radiators, 0 C outside: SAT starts to heat at a room of about 0.5 C; underfloor: never. A boiler fault keeps the boiler off. Follows TASK-3772.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With SAT on, a room of 6.0 C or lower and no heat asked by SAT, the boiler gets CS=30 with CH=1 until 7.0 C; red on the old code, green on the fix
- [x] #2 During a boiler fault stop the guard does nothing
- [x] #3 The web page says that frost protection is on
- [x] #4 ADR-381 is accepted by Robert, the register entry exists and Sergeant D has had the notice before the build
- [x] #5 After a restart the frost guard sends nothing while SAT is on and keeps its 60 s silence (register entries 388 and 703). When the silence is over and the room is still 6.0 C or lower, the guard starts at its next check, within 5 s. A host test shows both for an OTGW32 without a thermostat, with the first message to the boiler later than power-on; a version that counts 60 s from power-on is red. With SAT off the guard keeps its present wait of 60 s after power-on.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24: new AC5. Robert, interactive in the coordinator session, answer received 02:31 on 2026-12-24: "Ja, eis toevoegen (Recommended)".

Today the guard counts from power-on (SATcontrol.ino:3021 and :3118 at 14946fa53) and SAT from a later moment (:4759 to :4763). That gives no conflict now, because the guard does nothing while SAT owns the setpoint (:3120). With this task the guard also acts while SAT is on, and it could then send CS=30 inside the 60 s. Found by reading, not run.

Evidence per criterion. #1 (With SAT on, a room of 6.0 C or lower) and #2 (During a boiler fault stop the guard does nothing): test_sat_frost_sat_on_3780.py, 17 of 18 red on beta.1002, green on the new code, now 21 tests. The one that is green on both checks that a request of SAT itself is left alone. #3 (The web page says that frost protection is on): frost-protection-3772.test.mjs, test "with SAT on it shows too". #4 (ADR-381 is accepted by Robert): 2026-12-23 19:58, in the ADR; register entry 700; the notice was posted in #dev-sat-mqtt on 2026-12-24, message id 1585642590282326077, before the first build with this code. #5 (After a restart the frost guard sends nothing while SAT is on): class AfterARestart in the same file. A version that counts the 60 s from power-on turns this file red, run 2026-12-27 05:18 on f07e5796e: _evidence/task-3780/mut3780.py silence_from_power_on.

Bench on the Original OTGW with an S3 module (with PSRAM), beta.1014+f07e579, SAT and simulation on, seen in the command queue and not on the PIC: PASS. At a target of 5 and a room of 5.0 C, CS=30 and CH=1 came within 5 s. After the target went to 20 C, SAT's own values came after 32 s, because its PID step runs every 60 s; that is not a fault of the guard. At 7.0 C CS=10 and CH=0. After a restart nothing was sent in the first 62 s. Not tested on an OTGW32 with SAT on, nor with a real boiler.

Choices. A burn that is partly of the guard and partly of SAT is left out of the statistics as a whole. After a boiler fault with SAT on the guard starts again only at 6.0 C or lower. Known limit: during a pause in the band PWM keeps running, so a flame of the guard can end a wait for ignition of the PWM.

One wrong version, in which the guard itself does not wait for the silence of SAT, stays green: SAT sends nothing then anyway. Recorded as double safety, not as proof.

Safety stop of SAT, found by otgw-architect. Robert, interactive, 2026-12-26 21:27: "Nu repareren (Recommended)". After a safety stop SAT counts as having handed the boiler back; the gateway then sends CS=30 and CH=1 itself when it freezes. Two tests (AfterASafetyStop) are red on the code before the repair and green with it: _evidence/task-3780/trip.log.

Boiler fault after a safety stop. Robert, interactive in the session of otgw-dev-2, 2026-12-26 21:38: "Ja, warmte vragen (Recommended)". The gateway then keeps sending CS=30 and CH=1, as with SAT off.

2026-12-27, landed on origin/dev in cb46d74c6 (RC4, beta.1017). The bench ran on beta.1014+f07e579. The firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9). Full test round: OTGW-field-data/_evidence/rc4-full/result.txt and _evidence/rc4-1017/PROOF_RC4.md; five test files were stopped by Windows Defender and count as not run there (rc4-full/DEFENDER_BLOCKED.md).
<!-- SECTION:NOTES:END -->
