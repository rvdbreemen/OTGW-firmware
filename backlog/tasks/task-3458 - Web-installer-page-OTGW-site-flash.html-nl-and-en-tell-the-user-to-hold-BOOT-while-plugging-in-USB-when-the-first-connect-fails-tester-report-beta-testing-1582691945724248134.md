---
id: TASK-3458
title: >-
  Web installer page (OTGW-site flash.html, nl and en): tell the user to hold
  BOOT while plugging in USB when the first connect fails (tester report,
  #beta-testing 1582691945724248134)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T09:37:48Z'
updated_date: '2026-12-23T18:39:20Z'
field_updated_at:
  status: '2026-12-23T16:40:08.518Z'
  content: '2026-12-23T18:39:20.806Z'
labels:
  - docs
milestone: 2.0.0
dependencies: []
ordinal: 1370000
workflow_history:
  - at: '2026-12-23T16:40:08Z'
    from: In Progress
    status: Done
    checked: {ac: [2, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tester wrote in #beta-testing (message 1582691945724248134) that flashing only worked after holding the BOOT button while connecting the USB cable, and that the web installer page should say so. The live page and its source (repo rvdbreemen/OTGW-site, main 9f2340d: flash.html, nl/flash.html, el/flash.html; built by tools/build_flasher.py with an ESP Web Tools manifest) say nothing about BOOT or the bootloader: grep for 'boot' finds no hit in the three pages or in the builder. The OTGW-firmware docs do not say it either (README.md, docs/manuals/en/ch02-hardware-setup.md:154-180, FLASH_GUIDE.md). What is known: GPIO0 is the BOOT button on the OTGW32 (docs/hardware/PINOUT.md:85, schematic net BOOT :88); Espressif's esptool documentation says that holding BOOT (GPIO0 low) while resetting or powering enters the ROM download mode when the automatic reset does not work, and that after a manual entry through USB-Serial/JTAG the chip stays in download mode until a system reset (power-cycle or EN), because the default hard reset does not re-sample the strapping pin (esptool troubleshooting page 'Leaving Download Mode in USB-Serial/JTAG Mode'). Not verified: whether a first flash of an OTGW Classic with an S3 module or of an OTGW32 needs BOOT, or only sometimes; where the BOOT button sits on each board; what ESP Web Tools does after the install. Plan only: no edit of the site, no push. The site is a separate repo; Robert decides who edits it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A bench check on a real OTGW32 and a real OTGW Classic with an S3 module (run by the bench-tester) records whether the web installer connects without BOOT, and whether BOOT is needed for a first flash, with the commands and results as evidence
- [x] #2 flash.html in all five languages names the BOOT step for the OTGW32, as Robert reported it; nothing is claimed for the OTGW Classic with an S3 module
- [ ] #3 If the evidence shows the unit stays in download mode after the install, both pages say to unplug and replug the cable after the install; otherwise that sentence is left out
- [x] #4 The pages say where the BOOT button sits on each board only if a photo or a verified description exists (none found in the OTGW-firmware repo; the OTGW-site assets were not checked for a board photo); otherwise they name the button without a location
- [x] #5 No vendor claims, no shop named beyond what the page already has, no sales date; the change is a docs-only push to the OTGW-site repo after Robert's go, and docs/hardware/PINOUT.md or the manual gets a matching line if the evidence supports one
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: Robert reported in the session that the OTGW32 needs boot mode (BOOT, then reset) before the web installer can flash, and asked for short instructions on the page. Site commit on local branch claude/otgw32-boot-mode (OTGW-site) adds a BOOT step before Connect and a reset step after the install in en, nl, de, it, el. The reset after the install rests on the Espressif esptool page Leaving Download Mode in USB-Serial/JTAG Mode, not on a bench run. check_site.py: 24 pages, 2075 references, 0 problems. Not pushed yet. Open: AC1 bench check, and the OTGW Classic with an S3 module (page says nothing about it).

2026-12-23, added on Robert's request in the session: the site names http://otgw2.local for firmware 2.x next to http://otgw.local for 1.x (flash.html, index.html step 4, faq.html, five languages). Basis: default hostname OTGW2 at src/OTGW-firmware/OTGW-firmware.h:135, OTGW on otgw-1.x.x. Second local commit on claude/otgw32-boot-mode, check_site.py 0 problems, not pushed.

2026-12-23: live after Robert's go in the session (12:32, 'Zet maar live'): OTGW-site PR 40, merge a3fc0c4, Pages deploy success. Read back on the live site: BOOT step on flash.html and otgw2.local on flash, index and faq, in all five languages. Still open: AC1 bench check (OTGW32 and Classic with S3 module), incl. the reset after the install.

2026-12-23 13:11, Robert in the session, verbatim: 'Test zijn gedaan, het werkt goed!' Read as: flashing an OTGW32 with the steps on the live page works. Not stated: whether an OTGW Classic with an S3 module was tested, and whether the unit really stays in download mode without the reset after the install (AC1, AC3). AC4: the pages name the BOOT button without a location.

2026-12-23 otgw-docs: owner of the text and the remaining notes from now on (coordinator, 15:54). AC1 and AC3 need the bench; the request is below.

Bench request, unit: an OTGW Classic with an S3 module (LOLIN S3 Mini). Today the live page gives the boot mode step and the reset step for the OTGW32 only, so for this module it promises that no button is needed. The installer writes the complete image and offers to erase the module: settings and WiFi details can be lost. Save /api/v2/settings first and restore them afterwards. Use the live page flash.html in Chrome or Edge on a computer. The PIC is not part of this test.

Test A, module that already runs 2.x, no button touched: connect the USB cable, choose Connect, choose Install. Record: is the port listed, does the installer recognise the chip, does the install finish, the exact text of an error. Do it once with and once without the erase option.

Test B, straight after each install that finished, no button touched: wait 60 seconds. Record whether the new firmware starts by itself (setup network visible, or the web page answers with the new version). If it does not: press reset and wait 60 seconds; if that does not help either, unplug the cable and plug it in again. Record which step started it. This answers AC3.

Test C, first flash: erase the whole module, so that it holds no firmware, and repeat A and B. This stands for a new module; it is not the same as one from the shop, which can hold other firmware.

Test D, only when A or C cannot connect: hold BOOT, press reset briefly, let go of BOOT, then Connect. Record whether it works now, and also whether holding BOOT while plugging in the cable works (that is what the tester did).

OTGW32, for AC1 and AC3: Robert's test covers the steps on the page as a whole. Still unknown: whether it connects without boot mode, and whether it starts without the reset after the install. Run A and B on it when a unit is free. Record for every run: date and time, browser and version, firmware version before and after, result per step.

What the result changes: if A or C needs a button, the page gets the boot mode step for the S3 module too. If B needs a reset or a new plug-in, the page gets that step too. If neither is needed, the page stays as it is. A change of the site needs Robert's go.

2026-12-23 otgw-docs: AC2 has a new text. Old text: "flash.html and nl/flash.html (and el/flash.html if Robert wants Greek) name the BOOT step with exactly the wording the bench evidence supports, as an 'if the installer cannot connect' step; nothing is claimed that the evidence does not show". Robert, interactive, between 17:06 and 17:35, exact minute not recorded: "Ja, eis aanpassen (Recommended)". The option said: the page stays as it is, nothing is promised about the Classic, the task can be closed.

2026-12-23 otgw-docs: installer page changed after Robert's "Ja, live zetten (Recommended)" (interactive, between 16:36 and 16:56): it now says to expect every install to remove the settings and WiFi details, and to update from the gateway itself. OTGW-site PR 41, merge ced4050d9, all five languages, read back live. Read from the image file, not measured on a board. The German, Italian and Greek texts were not read by a native speaker. The page offers 2.0.0-beta.767 since the same deploy; the sha256 of its S3 image equals the one in the release's SHA256SUMS.

The bench request above is not run: Robert, interactive 16:34, on the test that would erase a bench unit: "dit werkt gewoon, klaar".

Waiver AC1 (Robert, interactive, between 16:36 and 16:56, exact minute not recorded): "Ja, sluiten (Recommended)" for "A bench check on a real OTGW32 and a real OTGW Classic with an S3 module (run by the bench-tester) records whether the web installer connects without BOOT, and whether BOOT is needed for a first flash, with the commands and results as evidence"

Waiver AC3 (Robert, interactive, between 16:36 and 16:56, exact minute not recorded): "Ja, sluiten (Recommended)" for "If the evidence shows the unit stays in download mode after the install, both pages say to unplug and replug the cable after the install; otherwise that sentence is left out"

Answers of Robert, interactive in the session that made the page, between 19:36 and 19:38 local 2026-12-23, passed on to otgw-docs by that session. They are options he chose; that session wrote the text. (1) Did you also test flashing with the web installer on an OTGW Classic with S3 module? "Ja, werkte zonder BOOT". (2) Did you have to reset the OTGW32 yourself after the install before the new firmware started? "Ja, reset was nodig". (3) How to finish what is still untested? "Zo laten, geen test meer"; the option said that he gives up the remaining tests, with the risk that a Classic user may miss the BOOT step. These are his own experience, not a bench run with commands, so AC1 stays waived. The live page fits these answers: BOOT and reset are named for the OTGW32 only. The bench request A to D is dropped.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The web installer page names the BOOT step and the reset step for the OTGW32, in five languages, and says what an install does to the settings (OTGW-site PR 40 and PR 41, both read back live).

AC2: flash.html in five languages has the step for the OTGW32 only; the Classic is not named there. AC4: the button is named without a location. AC5: only site pages changed, after Robert's go; no shop, no sales date; PINOUT.md already names the boot button on GPIO0.

AC1 and AC3 are waived by Robert, see the waiver lines in the notes. His own experience, 2026-12-23: the web installer worked on an OTGW Classic with S3 module without BOOT ("Ja, werkte zonder BOOT"), and the OTGW32 needed a reset after the install ("Ja, reset was nodig"). He wants no further test ("Zo laten, geen test meer").

Risk that stays: there is no bench run with commands. Not known: whether the Classic needed a reset after the install, whether its module was empty before, whether the OTGW32 also connects without the boot mode, and which browser was used. A Classic user may miss the BOOT step. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
