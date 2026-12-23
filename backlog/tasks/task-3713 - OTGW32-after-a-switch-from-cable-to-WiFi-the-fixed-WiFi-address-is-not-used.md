---
id: TASK-3713
title: 'OTGW32: after a switch from cable to WiFi the fixed WiFi address is not used'
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-22T13:56:29Z'
updated_date: '2026-12-23T10:34:28Z'
labels:
  - bug
  - needs-maintainer-ok
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3684000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**Status of this finding:** found on 2026-12-22 by reading our code and the framework source. Not measured, and no user report is known.

**What goes wrong.** An OTGW32 with a fixed WiFi address runs on the cable. The cable is pulled and the unit switches to WiFi. It then probably asks the router for an address (DHCP) and does not use the fixed one. The user does not find the unit at the known address. A restart sets the fixed address again.

**Why, step by step** (our code at origin/dev, Arduino framework of platform 55.03.35):

1. `startWiFi()` sets the fixed address once per boot with `WiFi.config()` (`networkStuff.ino:350`).
2. `switchToEthernet()` sets `WiFi.mode(WIFI_OFF)` (`Ethernet.ino:249`). The framework then runs `STAClass::onDisable()` and `destroyNetif()`, which clears the mark for a fixed address (`NetworkInterface.cpp:277`).
3. `switchToWiFi()` (`Ethernet.ino`) calls `WiFi.mode(WIFI_STA)` and `WiFi.begin()`, without `WiFi.config()`.
4. `STAClass::connect()` finds no mark and calls `config()` without an address, which starts DHCP (`STA.cpp:340`).

**Who has it.** Only a unit with an Ethernet chip, a cable and a fixed WiFi address. DHCP on WiFi is not affected.

**Fix.** One call of `applyWifiStaticIp()` between `WiFi.mode(WIFI_STA)` and `WiFi.begin()` in `switchToWiFi()`. otgw-dev writes that function for TASK-3709, where the same fault appears after the setup portal on a DIYLESS board.

**Order.** This needs the TASK-3709 commit with `applyWifiStaticIp()` first. It lands with or before the recovery of ADR-364 (TASK-3628), because that recovery uses the same switch.

**Milestone.** Open: the coordinator asks Robert. Advice of otgw-architect: 2.0.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real switchToEthernet() and switchToWiFi(), with a WiFi stub that forgets the fixed address at WIFI_OFF as the framework does: red on dev (cable to WiFi, the fixed address is not set again), green with the call to applyWifiStaticIp()
- [x] #2 Same test: with DHCP on WiFi (no fixed address set) the switch does not call WiFi.config() and works as before
- [x] #3 Bench without a cable, with a throwaway test build that is not merged: it runs the radio steps of the switch (WiFi off, then switchToWiFi()) on a unit with a fixed WiFi address. Without the call the unit comes back on another address, with the call on the fixed address. This proves the radio steps, not the cable switch
- [ ] #4 Field proof of the cable switch itself, which cannot be tested here because there is no network cable for the OTGW32 on the bench: a named public beta carries the fix, and a tester with a cable and a fixed WiFi address reports that the unit answers on that address after the cable is pulled. The report is quoted in the notes. No complaint is not proof
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22, otgw-architect and otgw-dev, agreed by reading the code, nothing run yet: the bench test of AC 3 shares one bench-only image with the portal test of TASK-3709, on unit .63 (no Ethernet chip, no cable). otgw-dev writes the patch, it is never committed, it is kept as a patch file with its checksum next to the image, and otgw-architect reads it before the build.

Radio test: a telnet key asks for it and loopWifi() runs it in one go. It copies the start of switchToEthernet() (network mode NET_ETHERNET, auto-reconnect off, disconnect, WIFI_OFF), waits 2 s and calls the real switchToWiFi(). Key 1 runs the code as on dev and must end on the address of the router. Key 2 adds applyWifiStaticIp() and must end on the fixed address.

Order: key 1, restart, key 2, restart, portal without the call, restart, portal with the call. Each run starts from its own restart, because startWiFi() then sets the fixed address again. The portal tests come last, because they clear the WiFi settings.

Valid only when the fixed address differs from the address that the router gives this unit, and when both control runs go wrong. If a control run ends on the fixed address, the test proves nothing. The log names the variant of every run. Addresses are filled in locally by otgw-bench-tester and never go into a message, a commit or a note.

What this does not prove: the cable switch itself. That stays AC 4, field proof.

2026-12-23: the first release candidate waits for this task (Robert, DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).

2026-12-23, otgw-dev. In set 1 as beta.755, on top of TASK-3723, TASK-3724 and TASK-3725. The call stands before WiFi.begin() in switchToWiFi(), as in the earlier commit 26fb17c28, which is not used.
AC1 and AC2: tests/test_eth_to_wifi_static_ip_3713.py on this base: 4 of 4 green. With the Ethernet.ino of beta.754: test_fixed_address_is_set_again_before_every_connect red (the unit asks the router for an address).
AC3: bench runs A1 and A2 of 2026-12-22 on .63 (bench image bc0550300, boot 49 without the call: router address; boot 50 with the call: fixed address), raw files private with the bench-tester. The call and its place are the same here.
AC4: must be shown by a tester with a real cable. Robert, typed 20:05 on 2026-12-22 (relayed by the coordinator), asked whether a wired OTGW32 can go on our bench: "1. Nee. Dat moet een tester doen". So this task goes to In Review after the landing, not to Done.

2026-12-23, otgw-dev: in build beta.767+6b74042 (commit 6b7404298): build SUCCESS, evaluate.py --quick 120 checks, 0 failed, 0 warnings. The area tests of set 1 ran on this source (rc1_test.log, 45 files): all green after two repairs in tests only. OPEN: AC4, field proof of the cable switch with a fixed WiFi address from the public beta that carries this code.
<!-- SECTION:NOTES:END -->
