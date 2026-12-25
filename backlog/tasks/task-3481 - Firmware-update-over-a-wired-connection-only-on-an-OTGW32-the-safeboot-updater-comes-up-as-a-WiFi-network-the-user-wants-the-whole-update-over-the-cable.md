---
id: TASK-3481
title: >-
  Firmware update over a wired connection only on an OTGW32: the safeboot
  updater comes up as a WiFi network, the user wants the whole update over the
  cable
status: To Do
assignee: []
created_date: '2026-12-16T18:38:59Z'
updated_date: '2026-12-25T20:15:11Z'
field_updated_at:
  content: '2026-12-25T20:15:11.167Z'
labels:
  - needs-maintainer-ok
  - otgw32
  - update
  - enhancement
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1391000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Request from a tester in #beta-testing, message 1582828602062536785: 'It would also be nice if one could push firmware updates through a hardwired ethernet connection only.' On an OTGW32 with the WiFi network removed, the update page hands over to the safeboot updater, which comes up as its own WiFi network; the user wants the whole update (firmware and web files) over the cable. Robert decides scope (needs-maintainer-ok). Priority low. Separate from TASK-3338 (AP flag) and TASK-3339 (cable, no stored WiFi). Plan only, no code.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Tester's flow (his words relayed by the coordinator, not verified by me): OTGW32, WiFi network removed; update page offers GitHub or the ino.bin file; unit boots into safe mode with a WiFi he has to join; he uploads ino.bin there; after the restart the page says the web files do not match; he then uploads ino.bin and littlefs together over the wired connection. Agent: Claude (otgw-architect), 2026-12-16. Every statement below is CODE READ, NOT RUN, at origin/dev b635ba852 unless it says otherwise.

Q1 Does the safeboot image bring up Ethernet? Code read, not run: NO. safeboot/src/main.cpp:19 includes only WiFi.h; setup() does WiFi.mode(WIFI_STA), WiFi.begin() with the credentials in NVS and waits 30 s (:197-201); if not connected it starts an AP named '<host>-safeboot' with WiFi.softAP (:205-209). No Ethernet call exists in that file (grep for eth, ETH_ found nothing). safeboot/platformio.ini:20-40 lists only Update, WebServer, Preferences as libraries. The file header says 'joins WiFi with the credentials the main firmware stored in NVS' (:5-7). So an OTGW32 on a cable with no stored WiFi always lands in the safeboot AP; this matches the tester's flow.

ADR-191 (WiFi-only safeboot, 946,327 B updater, ADR-191 context) and ADR-316 (layout safeboot3; line 71 calls safeboot 'the WiFi updater in the factory slot') both describe safeboot as WiFi. ADR-335 (Proposed, advisory) covers only the MAIN firmware boot: an OTGW32 without stored WiFi tries Ethernet before the setup portal (initEthernet at OTGW-firmware.ino:587 per its text); it does not mention safeboot. The safeboot size cap is 960K (safeboot/platformio.ini:3-4, comment); a wired stack in safeboot has to fit that cap; not measured.

The update page already knows the gap: webui/update.html:436 (recSb) says a unit on Ethernet or with a fixed IP gets an address by DHCP over WiFi, or opens its own WiFi network '<host>-safeboot' (join it and open http://192.168.4.1/), then 'Upload the .ino.bin in the updater, then open this page again and choose the same files to finish the web files'. Handover code: update.html:489-496 (doHandover, POST /safeboot, 409 means no updater). Safeboot accepts ONE upload field 'firmware' and writes it to ota_0 (main.cpp:150-170 Update.begin U_FLASH); it has no filesystem upload.

Q2 Does ADR-341 explain his last step? Code read, not run: PARTLY. The 'web files do not match' page is the ADR-341 context banner, produced by checkFsMismatch() from GET /api/v2/filesystem/hash-check (ADR-341 context, v2.js:2454-2462, restAPI.ino:4414-4418 as quoted in that ADR; I did not reopen those lines). The cause in his flow is that safeboot writes only the app, so after the restart firmware and web files differ until the second step (web files) runs; update.html:436 says exactly that. ADR-341's NEW repair button is offered only on the GITHUB source when the unit already runs the newest listed release and the githash matches (ADR-341 Decision 1); he used the manual file route, so the button does not explain it. His manual 'ino.bin and littlefs together' step is the existing manual chooser (update.html:159, planFor from 'fs' at :409-426). Whether that final step needs Ethernet or works over any address was not checked.

Options for Robert (no recommendation made here, scope is his): A) do nothing; document that the safeboot step needs WiFi and say so on the update page. B) Add Ethernet to safeboot on an OTGW32 (needs: W5500 init in a 960K image, a way to tell safeboot the board is an OTGW32, an NVS flag; size and PIC-link safety not assessed). C) Skip safeboot on OTGW32 if a layout with two app slots is ever used there (not in scope of ADR-316's 4MB table; not assessed). Link: ADR-191, ADR-316, ADR-335, ADR-341, TASK-3338, TASK-3339.

RECOMMENDATION for Robert (DM rule: options, consequences, weighed recommendation). Agent: Claude (otgw-architect), 2026-12-16. Code read, not run, at origin/dev b635ba852. Context: one tester asked, priority low, nice-to-have; his flow works today with a WiFi hop.

Option A: do nothing in firmware; make the update page honest. Change: text only on update.html (and build.py instructions at build.py:1804/2108 already name the AP): say that the firmware step needs WiFi once, name the AP '<host>-safeboot' and http://192.168.4.1/, say the web files follow over any address. Consequence: no risk to the recovery path; no size question; the wired-only user still joins an AP with a phone or laptop for one upload. Cost: small, web-file only. Does not meet his wish.

Option B: bring Ethernet up inside safeboot on an OTGW32. Needs (all code read, not built): W5500 SPI init in safeboot (the main firmware does it in initEthernet, OTGW-firmware.ino:587, only after isConfirmedOtgw32(), OTGW-firmware.h:950); a way for safeboot to know it is an OTGW32 (an NVS flag written by the main firmware, or its own probe); the pins; a DHCP address and the same upload page over it. Consequences: meets his wish fully; the factory slot has no A/B rollback (ADR-316 line 71), so a bug in safeboot strands units until a USB flash; and the safeboot image sits in its own partition, so it only reaches units by a USB flash or a flash path I did not trace (NOT verified: whether the main firmware can replace the safeboot partition over WiFi). Cost: medium, hardware-touching, needs the bench-tester.

Option C: skip safeboot on OTGW32 by giving it a two-slot layout. Consequences: removes the problem for that board but changes the partition table, the flash tool and ADR-316/ADR-191; the OTGW32 flash size and fit were not assessed here. Cost: large. Not recommended at this priority.

UNKNOWN, stated as such: does Ethernet fit in the safeboot slot? Facts: the slot is 960K (partitions_otgw_esp32.csv: safeboot 0xF0000 = 983,040 B; the safeboot/platformio.ini header also says it must stay below 960K and that build.py checks it). The only size I have is ADR-191's 946,327 B for the first updater image (leaves 36,713 B), which is old; I did not read a current build artefact. I do not know what the Arduino ETH library plus W5500 driver add. How to measure (developer, in a lane, build slot from the coordinator): (1) read the size of the current safeboot image from a recent build (.pio/build/safeboot firmware.bin or the build.py size line); (2) build a throwaway safeboot env that adds ETH.h and the W5500 init with a stub, same flags (-Os, CORE_DEBUG_LEVEL=0), and read the new size and the headroom; (3) record both numbers in this task. Decision line: if the headroom after (2) is under a few KB, B is out; if it is comfortably inside, B is possible. Noise floor: none for a link size, it is deterministic for one toolchain pin.

RECOMMENDATION: A now, B only if the measurement in the unknown above fits and a second tester asks. Reasons: one request, low priority; A costs a text change and risks nothing; B puts new code in the one image that rescues a unit with no rollback, and its main cost (reaching units, bench time) is large next to the benefit; C is out of proportion. If Robert wants B, make the size measurement a first task with an AC, and treat any safeboot change as needing the bench-tester and a USB-recovery plan before the first flash. Robert decides; this is advice.

2026-12-16 Robert, interactive in the coordinator's CLI around 20:5x laptop time as relayed: chose option B of this task's recommendation, 'only build when the size fits and a second tester asks'. In public in #beta-testing (message id 1582847649701437623, reply to the tester), verbatim as relayed by the coordinator: "Safeboot works via Wifi only at this point. I have looked into this, never planned support for cabled upgrade to be honest, put it in the backlog. Please keep your feedback coming. Currently you are a rare exception, but future more wired units will appear, so lets get this write." Reading (ours): the task stays in the backlog at milestone 2.1.0, priority low; the first step stays the size measurement of Ethernet in the 960K safeboot slot (not measured), and a build only if it fits and a second wired tester asks. The Discord message was not read back by me; the id and words are the coordinator's relay.
<!-- SECTION:NOTES:END -->
