---
id: TASK-3458
title: >-
  Web installer page (OTGW-site flash.html, nl and en): tell the user to hold
  BOOT while plugging in USB when the first connect fails (tester report,
  #beta-testing 1582691945724248134)
status: To Do
assignee: []
created_date: '2026-12-16T09:37:48Z'
labels:
  - docs
milestone: 2.0.0
dependencies: []
ordinal: 1370000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tester wrote in #beta-testing (message 1582691945724248134) that flashing only worked after holding the BOOT button while connecting the USB cable, and that the web installer page should say so. The live page and its source (repo rvdbreemen/OTGW-site, main 9f2340d: flash.html, nl/flash.html, el/flash.html; built by tools/build_flasher.py with an ESP Web Tools manifest) say nothing about BOOT or the bootloader: grep for 'boot' finds no hit in the three pages or in the builder. The OTGW-firmware docs do not say it either (README.md, docs/manuals/en/ch02-hardware-setup.md:154-180, FLASH_GUIDE.md). What is known: GPIO0 is the BOOT button on the OTGW32 (docs/hardware/PINOUT.md:85, schematic net BOOT :88); Espressif's esptool documentation says that holding BOOT (GPIO0 low) while resetting or powering enters the ROM download mode when the automatic reset does not work, and that after a manual entry through USB-Serial/JTAG the chip stays in download mode until a system reset (power-cycle or EN), because the default hard reset does not re-sample the strapping pin (esptool troubleshooting page 'Leaving Download Mode in USB-Serial/JTAG Mode'). Not verified: whether a first flash of an OTGW Classic with an S3 module or of an OTGW32 needs BOOT, or only sometimes; where the BOOT button sits on each board; what ESP Web Tools does after the install. Plan only: no edit of the site, no push. The site is a separate repo; Robert decides who edits it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A bench check on a real OTGW32 and a real OTGW Classic with an S3 module (run by the bench-tester) records whether the web installer connects without BOOT, and whether BOOT is needed for a first flash, with the commands and results as evidence
- [ ] #2 flash.html and nl/flash.html (and el/flash.html if Robert wants Greek) name the BOOT step with exactly the wording the bench evidence supports, as an 'if the installer cannot connect' step; nothing is claimed that the evidence does not show
- [ ] #3 If the evidence shows the unit stays in download mode after the install, both pages say to unplug and replug the cable after the install; otherwise that sentence is left out
- [ ] #4 The pages say where the BOOT button sits on each board only if a photo or a verified description exists (none found in the OTGW-firmware repo; the OTGW-site assets were not checked for a board photo); otherwise they name the button without a location
- [ ] #5 No vendor claims, no shop named beyond what the page already has, no sales date; the change is a docs-only push to the OTGW-site repo after Robert's go, and docs/hardware/PINOUT.md or the manual gets a matching line if the evidence supports one
<!-- AC:END -->
