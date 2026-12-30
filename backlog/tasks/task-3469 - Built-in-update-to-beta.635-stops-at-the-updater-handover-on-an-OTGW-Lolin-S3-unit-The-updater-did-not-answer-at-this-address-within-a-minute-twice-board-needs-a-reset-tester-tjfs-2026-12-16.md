---
id: TASK-3469
title: >-
  Built-in update to beta.635 stops at the updater handover on an OTGW + Lolin
  S3 unit: 'The updater did not answer at this address within a minute' twice,
  board needs a reset (tester tjfs, 2026-12-16)
status: To Do
assignee: []
created_date: '2026-12-16T14:09:23Z'
updated_date: '2026-12-29T23:26:14Z'
field_updated_at:
  content: '2026-12-29T23:26:14.333Z'
labels:
  - firmware
  - update
  - tester-report
milestone: 2.1.0
dependencies: []
priority: high
ordinal: 1379000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester report: the built-in update to beta.635 on an OTGW with a Lolin S3 stops at the updater handover, twice, and the board needs a reset before WiFi works again. Cause unknown; no capture yet. Facts from the coordinator, not re-verified by the architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 From the tester via BlueFlame: device/info (fwversion, partition_layout) and a log of the failed attempt; also the version before the update, zip or GitHub source, and the step shown
- [ ] #2 Reproduced on a bench unit through the same page and path (only the bench-tester flashes), or a stated reason it cannot be reproduced
- [ ] #3 A decision, fix or documentation, taken after the capture; no cause analysis before a capture
- [ ] #4 Reproduced or not reproduced on .76, with the differences from the tester's unit named (board, partition layout, source option, starting version)
- [ ] #5 Robert decides whether a hotfix beta is needed: the GitHub source option is the common tester route, so if it reproduces the next beta carries a fix first
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Report (tester tjfs, DM 1582760953341149246, verbatim): "Trying to update my OTGW+LolinS3 to beta.635 didn't go well. I use the built in update feature and it says 'The updater did not answer at this address within a minute.'. I have to reset the board before it will talk to me on wifi again. Tried a second time, same thing."

Code (coordinator): the message is in src/OTGW-firmware/webui/update.html l.496: doHandover posts /safeboot, then waitSafeboot(tSb) found no updater. The same tester reports the relay fix works on beta.635 on an OTGW32, so this is a different unit.

Unknown: version before the update, partition layout, zip or GitHub source, step shown, serial log. Hypotheses to test, NOT claims: (1) a layout older than beta.522 needs a USB flash first (needs_usb_from in the Pages manifest); (2) the safeboot partition does not join WiFi; (3) heap at the handover on a 4 MB or 8 MB Lolin. Created by the architect on the coordinator's order, plan only. Agent: Claude (otgw-architect), 2026-12-16.

Second report (tester tjfs, DM 1582762736855810262, verbatim): "I used the github option. It's on 629. Update page only gets as far as on step 1. If I update from the zip file it works. I can't reach the reset button so power cycle it is."

Facts (coordinator): the update went from beta.629 to beta.635 with the GitHub source option and stops at the first step (the handover, update.html l.489-496); the zip route works; recovery is a power cycle. No fwversion or partition_layout line and no log yet.

Bench order (coordinator): the bench-tester reproduces on .76: .76 on 629 from the public release assets, GitHub option to 635, the zip route for contrast, telnet listen-only. No cause claims in this task.

Related: TASK-3470 is expected as the id of the bench finding on .63 (GitHub route 629 to 635 stops at settle, device/info 503); a different symptom from this report, same route. Agent: Claude (otgw-architect), 2026-12-16.

2026-12-22 heap session, reading only: the tester's device info (private, sha256 f6cfcc481da9) shows the unit AFTER a successful update, not the stuck state. FACTS: beta.635, OTGW Classic ESP32-S3, 4 MB flash, 2 MB PSRAM, WiFi; partition_layout safeboot3 as expected; fsupdateincomplete false; last reset 0x0c (software); bootcount 9; up since 2026-12-16 about 15:14 or earlier (file posted 2026-12-22 10:58:52, uptime 5 d 19:44). Heap now 73776 B free, largest block 31732 B, lowest free 42564 B. WiFi since that start: 3 outages, 4705 disconnect events, last outage 68 s (AUTH_LEAVE, then NO_AP_FOUND).

Code at 39dd86b (safeboot and update.html are identical in beta.629): the updater waits 30 s for WiFi (safeboot/src/main.cpp:199-201), then opens its own network (:206-208) and never tries WiFi again (loop, :229). At its start it points the next boot back at a valid firmware that was not rolled back (:189-193), so a power cycle returns to the old firmware. It does not read the fixed IP setting (main firmware: networkStuff.ino:310-317). GitHub and zip use the same handover (update.html:432, :487, message :496).

Hypotheses. (1) Old layout: not supported, the layout is right and an update over WiFi cannot change it; open whether USB was used in between. (2) The updater did not join WiFi: best fit, NOT proven; inference from the message, the power cycle and the code. (3) Heap at the handover: cannot be judged from a file made after the update. Two failures and one success are too few to say that GitHub or zip makes the difference. Asked by the coordinator: reboot_log.txt (up to 20 lines, kept through a web files update), fixed IP or not, USB used or not. Useful at a next failure: is there a network <hostname>-safeboot before the power cycle.

Reading for a possible improvement (the updater keeps trying WiFi while its own network is open); no decision, no code. Size: the updater of beta.726 is 931648 B in a 983040 B partition, 51392 B left. Needed, only in safeboot/src/main.cpp: AP plus station mode, a non-blocking retry in loop(), and the right address in /info (it now reports the AP address whenever the AP is on, :133). Reach: the updater sits in the factory partition and the update over WiFi writes only app0 and the web files, so units in the field get a new updater only over USB.

Risk with a wrong WiFi login: one radio serves both networks, so a try can disturb somebody who is uploading through the updater's own network. Limits: no try while a client is connected or an upload runs, one short try per interval, auto-reconnect off (the library retries handshake timeouts by itself, STA.cpp:58-82 and :156), no try without stored credentials. With these limits a wrong login behaves as today: the own network stays open. Alternative without radio risk: restart into the old firmware after some minutes on the own network, only when that firmware is valid and no client is connected; the main firmware then handles WiFi with its own retry and portal.

Ruled out: a fixed IP address. tjfs answered "dhcp" (message 1585019382617079939, 2026-12-22 20:40, relayed by the coordinator). That the updater ignores a fixed address is a separate fault, read in the code; it does not explain this report by itself. The cause of this report is still unknown.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". The new milestone is no waiver of criterion 3 of TASK-1740 (open bugs with a high priority).

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
