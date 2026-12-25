---
id: "ADR-335"
title: "An OTGW32 without stored WiFi tries Ethernet before the WiFi setup portal (amends ADR-127)"
status: "Accepted"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-127"
  - "ADR-201"
  - "ADR-357"
  - "ADR-363"
  - "ADR-369"
topics:
  - "ethernet"
  - "boot-order"
  - "wifi-portal"
  - "otgw32"
aliases:
  - "Ethernet first"
  - "Ethernet without WiFi"
  - "portal-first exception"
  - "a tester's Ethernet proposal"
components:
  - "Boot network choice before the WiFi setup portal"
symbols:
  - "startWiFi"
  - "initEthernet"
  - "isOtgw32HardwarePossible"
  - "isConfirmedOtgw32"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-335 An OTGW32 without stored WiFi tries Ethernet before the WiFi setup portal (amends ADR-127)

## Status

Accepted, 2026-12-18.

## Status History

```yaml
status_history:
  - date: 2026-12-09
    status: Proposed
    changed_by: Claude (otgw-architect)
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-18
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 09:41 on 2026-12-18, verbatim: \"Accepteren, na tweede lezer (Aanbevolen)\" (relayed by the coordinator). Second reader: a fresh Opus reviewer on 2026-12-18 read the ADR against the code of origin/dev a8c046adc, the lane bb0ef86d6 and the specification; no blocker, seven should-fix and nit findings applied (stale lane, board mode 4, PIC-answers case, 120 s period limit, RTC survival of system resets, RTC layout check, portal citation). Release stays 2.1.0."
    changed_via: adr-kit lifecycle
```

## Context

A new OTGW32 (the OT-Direct board with a W5500 Ethernet chip) that has never had WiFi set up does not use its Ethernet
cable. A tester reported it on beta.580: "If you don't configure the wifi and plug in the ethernet nothing
happens". The firmware has no Ethernet on/off setting; the switch he read as one is "Use static IP" (`v2.js:4792`,
`Networktypes.h:47-48`). Code read on origin/dev 56548a581 (v2.0.0-beta.580); line numbers cited in this ADR for files in this repository were refreshed on 2026-12-18 against origin/dev a8c046adc. The implementation lane (commit bb0ef86d6, TASK-3339) is not on origin/dev: citations marked "lane" point at that commit and cannot be opened on dev.
Three independent readers checked the claims (TASK-3338 notes and the workflow record of 2026-12-09); nothing was run on
hardware.

What happens today, in time order:

1. `setup()` closes the UART (serial port) of the PIC (the Classic's OpenTherm gateway microcontroller) before the portal (ADR-125 field finding, `OTGW-firmware.ino:425-429`), then calls
   `startWiFi(CSTR(settings.sHostname), 240, forceWifiPortal)` (`OTGW-firmware.ino:447`).
2. With no stored WiFi, `startWiFi()` opens the WiFiManager setup portal (`networkStuff.ino:414-417`, `:447-448`; the skip-portal mark needs stored WiFi, `:597`). The 240 s is an
   inactivity timeout: every page request restarts it (WiFiManager 2.0.17, `WiFiManager.cpp:596`, `:1303`).
3. A timeout and the portal's Exit button both return false (`WiFiManager.cpp:787-792`, `WiFiManager.h:776-778`);
   `startWiFi()` then stores "WiFi: config portal timeout" and restarts (`networkStuff.ino:447-453`).
4. The hardware mode (PIC probe, `initOTDirect()`) is resolved only after `startWiFi()` returns
   (`OTGW-firmware.ino:454-590`, the TASK-853 order), and `initEthernet()` runs later still, only on a confirmed OTGW32:
   `if (isConfirmedOtgw32()) initEthernet();` (`OTGW-firmware.ino:667`). `isConfirmedOtgw32()` needs
   `state.hw.eMode == HW_MODE_OT_DIRECT` (`OTGW-firmware.h:973-975`), which only `initOTDirect()` sets.
5. So a wired-only unit without stored WiFi cycles portal, restart, portal, and never reaches step 4. With WiFi stored
   but out of reach, the AP fallback returns from `startWiFi()` (`networkStuff.ino:432-446`) and Ethernet takes over
   later; that path works.
6. A triple reset clears the stored WiFi (`networkStuff.ino:363-372`), and so does "Reset wireless" in the web UI
   (`FSexplorer.ino:835-841`, `networkStuff.ino:282-287`). Both strand a wired-only OTGW32 in the loop of step 5.

Why the order is what it is: ADR-127 (Accepted) keeps "WiFi provisioning runs before any PIC/OTDirect bring-up"
(`ADR-127:45`, `:87`), introduced by TASK-853 because a PIC probe or a starved UART blocked the captive portal on a
fresh flash. The W5500 probe may only run on a confirmed OTGW32, because its SPI (Serial Peripheral Interface) clock is GPIO12, the PIC reset pin on a
Classic (`OTGW-firmware.ino:660-667`, `src/libraries/Platform/src/boards.h:100`; TASK-1730 field crash loop).

Robert's decision: he was asked by DM (1580350159290769633 and 1580350163900170266, 2026-12-09) to choose between
A (Ethernet first on an OTGW32 without stored WiFi), B (the portal timeout no longer restarts) and C (document it, fix
later). He answered "A" (DM 1580352682034602107, 2026-12-09 23:37 local, reply to 1580350163900170266), against the
architect's advice for B. That answer carried no release. Robert set it on 2026-12-11: the change moves to 2.1.0
together with its W5500 bench ("B: naar 2.1.0", interactive, in the coordinator session; question 14, batch returned
14:25, relayed by the coordinator), so the earlier reading "A in 2.0.0" lapses. The 2.0.0 stable keeps the
portal-first order of ADR-127 on every unit.

## Decision

On an OTGW32 that has no stored WiFi, the boot resolves the hardware mode and probes Ethernet before the WiFi setup
portal; when the cable has a link and an address within a bounded wait, the boot skips the portal and runs on
Ethernet. Every other unit keeps the portal-first order of ADR-127. This ships in 2.1.0, not in 2.0.0 (Context).

1. **Who takes the early path.** Only a boot where all of these hold: no WiFi is stored (read after
   `WiFi.mode(WIFI_STA)`, because WiFiManager's saved-WiFi check reads the STA (station mode) config of the started driver), no forced
   portal (triple reset), the early-path guard of point 5 allows it, and the pre-probe
   `isOtgw32HardwarePossible()` is true (board mode not 1 or 3, no PIC enabled, no Classic Pro, and not a LOLIN (the module brand of the S3 Mini a Classic carries) module (the chip eFuse says so; PSRAM (external memory) decides only when the eFuse codes are unknown, TASK-3528);
   `OTGW-firmware.h:951-956`, `isLolinModule()` `:939-942`). Board mode 4 (DIYLESS shield, ADR-357) is excluded by the LOLIN term: a DIYLESS module is an ESP32-S3FH4R2, so `isLolinModule()` is true (`OTGW-firmware.h:960-965`). Every LOLIN Classic and every unit with stored WiFi keeps today's order. On an OTGW32-possible unit with stored WiFi
   and no forced portal the boot only adds the stored-WiFi check before `startWiFi()` (`WiFi.mode(WIFI_STA)`, the
   link-event hook, the DHCP-NTP rule and a WiFiManager read; `startWiFi()` repeats the first three; lane `bb0ef86d6`
   `networkStuff.ino:296-303` and `:306-315`).
2. **What it runs.** The existing hardware-mode block (PIC probe, then `initOTDirect()` when no PIC answers), moved into
   one function with one call site, and `applyResolvedComboPins()` before any LED (status light) blink. ADR-201 holds unchanged: only a
   positive PIC verdict is persisted. When no PIC answers, the UART is closed again before any portal, as today. When a PIC does answer on the early path (a misclassified unit, or board mode 2 with a live PIC), the boot persists the Classic verdict (ADR-201; `OTGW-firmware.ino:516-520`, `:555-558`) and closes the UART before the portal opens, so the portal never runs with the PIC UART open (the TASK-853 condition of ADR-127).
3. **Ethernet.** Only when `isConfirmedOtgw32()` is then true: the W5500 probe and start, with a bounded wait for link
   and address (at most 10 s as a starting value, not yet measured: the W5500 bench of the 2.1.0 release, TASK-3411,
   measures link-up and DHCP (Dynamic Host Configuration Protocol) time and may lower it). The wait is decided on the physical link first:
   - link and an address within the wait: set the network state to Ethernet without starting services twice (the state
     half of `switchToEthernet()`, a new helper), skip `startWiFi()`, and let `setup()` start the services once;
   - link but no address within the wait: open the portal as today, so the unit stays provisionable;
   - no link: open the portal as today.
4. **After the portal.** A boot that already ran the hardware block and the Ethernet probe does not run them again.
   `initEthernet()` keeps exactly one call site.
5. **Boot-loop guard.** A record in RTC (real-time clock) slow memory (RTC_NOINIT, at 0x50000220 or higher per ADR-239, 8 bytes) holds a
   magic value, the number of early-path boots that ended in a crash, and a flag that the previous boot took the early
   path and had not reached a stable run (a 32-bit magic, a count byte, a flag byte and two pad bytes). A boot that takes
   the early path sets the flag before the W5500 and OT-Direct start, so a crash in either counts. A boot is stable after 120 s of uptime on the early path, not at the end of
   `setup()` (TASK-1730: the crash was a task watchdog in `w5500_tsk`, which keeps running after `initEthernet()`
   returns); a stable run clears the count and the flag. Every boot first classifies its own reset reason in three
   classes:
   - (a) **Power-on:** a power-on, a reset-button press, a chip-level brown-out or a chip-level super watchdog (the
     ESP32-S3 reports all four as raw code 0x01, `ESP_RST_POWERON`, ADR-238): clears the record.
   - (b) **Crash:** panic, interrupt watchdog, task watchdog, other watchdog (`esp_reset_reason()` folds the main, RTC
     and system-level super watchdog causes into it: raw 0x09, 0x0B, 0x0D, 0x10, 0x11, 0x12) and brown-out (raw 0x0F),
     that is `platformExccause()` 1 to 5 (`src/libraries/Platform/src/platform_esp32.h:807-815`). A panic, software
     brown-out, task or interrupt watchdog arrives as a software reset (raw 0x03 or 0x0C) plus the stored reset hint;
     a task or interrupt watchdog can also arrive directly as raw 0x07 or 0x08. Either way it counts as a crash. The
     crash is counted at the next boot: that boot reads its reset reason and adds one to the count when the flag is
     set, up to two.
   - (c) **Anything else:** a software restart (portal timeout, OTA (over-the-air) update, REST or settings reboot), a USB (Universal Serial Bus) or JTAG (debug interface) reset, a
     deep-sleep wake, an unknown cause: neither adds nor clears.

   Every boot consumes the flag, so a crash is attributed only to the early-path boot directly before it. After two
   crashed early-path boots without a stable run in between (software restarts between them do not break the
   sequence) the next boot skips the early path and opens the portal, and every boot after it stays portal-first until
   a power-on. A power-on starts a new round of two early tries. A wrong magic value or an impossible field (a count above two, a flag
   above one) resets the record, which makes random RTC content harmless. The guard is needed because the triple reset of ADR-238 does not count panics or
   watchdog resets (`ADR-238`, Must Not), so a crash loop of the TASK-1730 kind would not reach the portal by itself.
   Decided by Robert, option B (DM 1580900184504672380 "B", 2026-12-11 10:52:55 UTC, the answer to question DM
   1580873965377683528; relayed by the coordinator and read back by the architect). Raw codes: ESP-IDF
   `components/soc/esp32s3/include/soc/reset_reasons.h:38-61` and `components/esp_system/port/soc/esp32s3/reset_reason.c:17-60`
   (PlatformIO package copy, the nearest readable source of the pinned libraries); the reset hint is read and cleared
   at every boot (`reset_reason.c:62-67`), and the firmware sets no hint of its own. Implementation:
   `src/OTGW-firmware/BootEarlyPath.h` (`bootResetKind()`, `bootGuardNormalise()`, `bootGuardAllows()`) on branch
   `lane/task-3339` at commit bb0ef86d6, not on origin/dev at a8c046adc (2026-12-18); TASK-3339. The lane is 502 commits behind dev (`git rev-list --count bb0ef86d6..a8c046adc`, 2026-12-18) and predates TASK-3528 (eFuse module verdict), TASK-3531 (early Pro probe before the portal) and ADR-357 (board mode 4): the implementation is rebased, and the hardware-mode block it moves into one function includes the board mode 4 branch (`OTGW-firmware.ino:465-500`). The lane code is evidence for the shape of the guard, not a block to merge.

Decision record (acceptance): Robert, interactive 09:41 on 2026-12-18, verbatim: "Accepteren, na tweede lezer (Aanbevolen)", relayed by the coordinator. Second reader: a fresh Opus reviewer on 2026-12-18 against the code of origin/dev a8c046adc, the lane commit bb0ef86d6 and the specification; it found no blocker and its should-fix findings are applied. His earlier choices stand: A (Ethernet first), 2.1.0, guard option B. The implementation (TASK-3339) does not start with this acceptance; the Implementation Gates section lists what it must show first.

## Decision Contract

### Must

- Take the early path only under all four conditions of Decision 1.
- Resolve the mode with the existing detection code in one function; persist only a positive PIC verdict (ADR-201).
- Probe the W5500 only after `isConfirmedOtgw32()` is true and after `applyResolvedComboPins()`.
- Skip the portal only with link plus address; open it on no link, or on link without address after the wait.
- Keep exactly one `initEthernet()` call site and one detection-block call site.
- Keep the boot-loop guard of Decision 5 in RTC_NOINIT at 0x50000220 or higher, with a magic value, in a record of
  8 bytes, reset on a power-on, and cleared only after 120 s of stable uptime on the early path.
- Classify the reset reason in a pure function; count only crashes; clear the record on a power-on, a wrong magic
  value or 120 s of stable uptime on the early path.

### Must Not

- Run the early path on a forced portal, on a unit with stored WiFi, or when `isOtgw32HardwarePossible()` is false.
- Probe the W5500 on an unconfirmed board.
- Start MQTT (Message Queuing Telemetry Transport), mDNS or the WebSocket twice in one boot.
- Persist a no-PIC verdict.
- Count a software restart, a USB reset or a portal-timeout restart as a crash, or clear the count on one.

### Exceptions

- None.

### Verification

- Host tests on the real boot-decision code (red on origin/dev, green on the fix): the four conditions of Decision 1,
  the three link outcomes of Decision 3, and the guard of Decision 5 (two early-path crashes, then portal-first; one case per raw
  reset code, so each `platformExccause()` 1 to 5 counts and a software restart or USB reset leaves the counter as it
  is; a stable run of 120 s clears it; a power-on or a wrong magic value resets it). Task: TASK-3339.
- `tests/test_w5500_otdirect_only_on_otgw32.py` and `tests/test_board_detect_persist_gate.py` (ADR-201) stay green,
  updated to the moved block with a red mutant each.
- `scripts/check_rtc_layout.py` (ADR-239) passes on the built ELF (executable and linkable format), and `nm` of the old and the new ELF (executable and linkable format) build output shows every existing RTC_NOINIT record at its old address (the script checks only `_rtc_noinit_start`, so a shifted record would otherwise lose its content once, for example the stored reboot reason); or that one-boot loss is accepted in the Consequences of the implementation task.
- Bench by the bench-tester before the change lands for 2.1.0: an OTGW32 without Ethernet (.76: portal, no crash
  loop); a Classic without stored WiFi (.63: portal, as today); a triple reset on each (portal). The W5500 part,
  TASK-3411 ("OTGW32 ethernet bench gaan we parkeren voor 2.1.0", Robert, 2026-12-11, interactive 12:26, relayed
  verbatim by the coordinator): an OTGW32 with W5500 and cable, without stored WiFi (real link and DHCP within the
  wait, online without the portal); the same without cable (portal, no link) and with link but no DHCP (portal, no
  address); the W5500 bring-up inside the early path after the early detection; the measurement of the 10 s wait of
  Decision 3.

## Alternatives Considered

- **B, the portal timeout no longer restarts.** After the portal the boot goes on and starts Ethernet. Smaller change
  and no conflict with ADR-127. Not chosen: Robert chose A. Its cost was at least 240 s of open setup AP and no
  OT-Direct on every boot of a wired-only unit without stored WiFi.
- **C, document it and fix it later.** A quick-start line "set up WiFi once, also for Ethernet". Not chosen: Robert
  chose A. A wired-only unit without stored WiFi would keep the portal loop, also after a triple reset.
- **An Ethernet on/off setting (a tester's literal proposal).** The firmware already starts Ethernet when the chip is found
  (`Ethernet.ino:148-165`); a setting does not get the boot past the portal. Folded into A as "the tester's proposal in the
  form the code allows".
- **Decision 5 option A: every restart counts**, and only a power-on or the reset button clears the counter. Not
  chosen: Robert chose B (DM 1580900184504672380). Read from the code, not seen on hardware: a unit without cable
  cycles through the portal, and two portal timeouts (`esp_restart()`) close the guard, after which the unit no longer
  tries Ethernet, also when the cable is plugged in later, until a power-on or the reset button. Two OTAs within 120 s
  on a fresh unit do the same.
- **Early path for every board.** Not chosen: on a Classic the PIC probe and an open UART before the portal bring back
  the TASK-853 failure, and the W5500 probe on GPIO12 is the PIC reset hazard.

## Consequences

**Positive:**

- A new OTGW32 on a cable is online within seconds of boot, without WiFi and without the portal.
- A triple reset or "Reset wireless" no longer strands a wired-only OTGW32.
- OT-Direct starts at once on such a unit instead of after the WiFi phase.
- The early decisions are taken before telnet exists, so the telnet connect banner reports them: path, stored WiFi,
  forced portal, guard state, OTGW32 possible, reset kind, exception cause, crashed early boots and the Ethernet
  outcome. A replay after `startTelnet()` would reach no client.
- Software restarts do not close the guard (Decision 5, option B). A unit without cable that cycles through portal
  timeouts, or a fresh unit that gets two OTAs within 120 s, keeps trying Ethernet on the next boot. Under option A
  both would have closed the guard until a power-on or the reset button.

**Negative:**

- **The 2.0.0 stable keeps the reported problem.** A fresh OTGW32 without stored WiFi on 2.0.0 still opens the WiFi
  setup portal and does not use its cable until WiFi is set up once (a tester's report, Context). *Mitigation:* none
  in this ADR; a quick-start line in the 2.0.0 docs (the text of option C) is possible and not decided here.
- **Boot path change.** *Mitigation:* the early path is limited to Decision 1; every other unit keeps today's order; the
  whole bench list of Verification, the W5500 part included, runs before the change lands for 2.1.0.
- **The crash counting of the guard cannot be shown on any unit.** The firmware has no command that crashes on purpose
  (grep of `handleDebug.ino`, `debugStuff.ino`, `restAPI.ino`, `OTGW-firmware.ino` and `helperStuff.ino`,
  2026-12-11), so that half rests on the host tests. *Mitigation:* the host tests drive the real decision code with a
  red mutant per rule; after two crashed early boots the guard opens the portal; a triple reset still opens the
  portal.
- **OT-Direct and the PIC probe run before the portal on a fresh OTGW32.** The PIC probe (about 3.4 s, ADR-201
  estimate, not measured here) and `initOTDirect()` (step-up, ISRs, a blocking 5 s thermostat auto-detect in gateway
  mode) add boot time; when the portal then opens, OT-Direct is started but not serviced until `setup()` ends. Today
  OT-Direct does not run during the portal either. *Mitigation:* bench check that the boiler side stays safe while the
  portal is open.
- **A misclassified unit** (a Classic carrier whose module the eFuse does not identify as a LOLIN module, and no PIC) would take the early path. The module
  rule is the eFuse verdict of TASK-3528, with PSRAM only as the fallback when the codes are unknown (`OTGW-firmware.h:935-942`). *Mitigation:* the boot-loop guard of Decision 5
  and the triple reset.
- **A wired-only unit has no stored WiFi.** No REST route sets WiFi; the way to add it is the portal after a triple reset.
  When the cable is pulled the unit falls back to the AP fallback after its WiFi attempts. This is reader evidence,
  checked again in the implementation task.
- **`startWiFi()` side effects are skipped on the early path** (hostname re-apply, the DHCP-NTP rule). *Mitigation:* the
  task checks each one on the Ethernet interface.
- **A loop of software restarts within 120 s of an early boot is not stopped** (the main risk of option B, named in the question to
  Robert). Each `esp_restart()` leaves the counter as it is, so such a loop never closes the guard. No such loop is
  known on an Ethernet unit. *Mitigation:* none in this ADR; `reboot_log.txt` (TASK-1447) shows the reason of each
  restart if one appears.
- **A crash loop whose period exceeds 120 s is not stopped by the guard.** The record is cleared after 120 s of stable uptime on the early path, so a later crash is not counted (lane `BootEarlyPath.h` `BOOT_STABLE_MS` 120000). *Mitigation:* the triple reset remains the way out.
- **A loop of resets reported as power-on is never stopped** (under option A and B alike). On the ESP32-S3 a chip-level
  brown-out, the chip-level super watchdog and the reset button report the raw reason power-on
  (`RESET_REASON_CHIP_POWER_ON`, mapped to `ESP_RST_POWERON` in ESP-IDF
  `components/esp_system/port/soc/esp32s3/reset_reason.c:20-21`, read in the PlatformIO package copy, the nearest
  readable source of the pinned libraries), so each such reset clears the counter. A system-level brown-out
  (`ESP_RST_BROWNOUT`, `:50-51`) and the system-level super watchdog (`ESP_RST_WDT`, `:44-48`) do count, provided RTC slow memory survives that reset (`reset_reasons.h:52-56` says these resets reach the digital core and the RTC module; not verified; a lost record fails open, it never locks the guard).
  *Mitigation:* none in this ADR; recorded as a limit.
- **ADR-036 (Accepted) puts hardware detection before the network (Phase 1); ADR-127 already deviates from it on 2.x.**
  This ADR moves one case back toward ADR-036 and does not resolve the older inconsistency.

## Open Questions

- [x] Robert: accept this ADR after the implementation task's host tests are green on the real code and the bench
  list of Verification, the W5500 part included, has passed (2.1.0).
  - **Answered 2026-12-18 by Agent: Claude (otgw-architect):** Robert chose to accept now, with a second reader first: interactive 09:41 on 2026-12-18, verbatim "Accepteren, na tweede lezer (Aanbevolen)" (relayed by the coordinator). The host tests and the bench list of Verification stay gates of the implementation task TASK-3339 and of the 2.1.0 release, not of this acceptance.
- [x] Robert: does TASK-3339 ship at 2.0.0 without the W5500 bench, or move to 2.1.0 together with that bench? Answer
  "B: naar 2.1.0" (2026-12-11, interactive, question 14, batch returned 14:25, relayed by the coordinator).

## Implementation Gates

Accepted with these gates for the implementation task and the 2.1.0 release; they are not open questions of the decision:

- The W5500 bench of Verification in the 2.1.0 release (TASK-3411), including the measurement of the 10 s wait of Decision 3, which is a starting value and not yet measured.
- The host tests of Verification, red on origin/dev and green on the fix, and the rebase of the lane onto current dev (Decision 5, implementation note).

## Related Decisions

- **ADR-127 (Accepted)**: amended for one case. The portal-first order (`ADR-127:45`, `:87`) stays for every unit outside
  Decision 1.
- **ADR-201 (Accepted, binding)**: unchanged. Its gate test moves with the detection block.
- **ADR-036 (Accepted)**: Phase 1 puts hardware detection first; see the last negative consequence.
- **ADR-017 (Accepted)**: the WiFiManager portal stays the way to set up WiFi.
- **ADR-238 (Accepted)**: the triple reset counts power-ons and reset presses, not panics; hence the guard of Decision 5.
- **ADR-239 (Accepted, binding)**: RTC slow memory layout for the guard counter.
- **ADR-357 (Accepted)**: board profiles and board mode 4 (DIYLESS); the early path excludes it through the LOLIN term (Decision 1).

## References

- DM question 1580350159290769633 and 1580350163900170266; Robert's answer "A", DM 1580352682034602107 (2026-12-09).
- Decision 5: DM question 1580873965377683528 (2026-12-11 09:08:44 UTC); Robert's answer "B", DM 1580900184504672380
  (2026-12-11 10:52:55 UTC).
- Release: Robert's answer "B: naar 2.1.0" (2026-12-11, interactive in the coordinator session, relayed by the
  coordinator); the W5500 bench "OTGW32 ethernet bench gaan we parkeren voor 2.1.0" (2026-12-11, interactive 12:26).
- TASK-3339 (the implementation of this ADR, a boot-path change with the full bench before any push).
- TASK-3338 (the web UI does not show a working Ethernet link; a separate bug, not part of this ADR).
- TASK-1730 (the w5500_tsk task-watchdog crash loop on a Classic; the reason for the guard of Decision 5).
- Code at origin/dev a8c046adc (first read at 56548a581): `OTGW-firmware.ino:425-429`, `:447`, `:454-590`, `:660-667`; `OTGW-firmware.h:935-975`;
  `networkStuff.ino:282-287`, `:363-372`, `:414-417`, `:432-453`; `Ethernet.ino:96-117`, `:148-165`;
  `FSexplorer.ino:835-841`; WiFiManager 2.0.17 `WiFiManager.cpp:596`, `:787-792`, `:1303`, `:2320-2332`.
- Tests: `tests/test_w5500_otdirect_only_on_otgw32.py`, `tests/test_board_detect_persist_gate.py`,
  `scripts/check_rtc_layout.py`.
