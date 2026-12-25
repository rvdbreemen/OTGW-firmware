---
id: "ADR-357"
title: "Combo board: DIYLESS OpenTherm shields on a LOLIN S3 Mini as a selectable OT-Direct board profile (amends ADR-127, ADR-158 and ADR-201)"
status: "Accepted"
date: "2026-12-17"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-113"
  - "ADR-125"
  - "ADR-127"
  - "ADR-158"
  - "ADR-201"
  - "ADR-335"
  - "ADR-392"
topics:
  - "combo-board"
  - "board-detection"
  - "board-profile"
  - "ot-direct"
  - "diyless"
  - "lolin-s3-mini"
aliases:
  - "DIYLESS shields"
  - "third hardware board"
  - "otdpinmap"
  - "OT-Direct pin map"
  - "hardware board setting"
components:
  - "Combo board detection"
  - "Board pin maps (boards.h)"
  - "OT-Direct line binding"
  - "Settings: board mode"
symbols:
  - "comboActivePinMap"
  - "ComboPinMap"
  - "boardPinReserved"
  - "isOtgw32HardwarePossible"
  - "isConfirmedOtgw32"
  - "otdBindLinePins"
  - "settings.iBoardMode"
  - "hardwareTypeName"
context_scope: "selective"
---
# ADR-357 Combo board: DIYLESS OpenTherm shields on a LOLIN S3 Mini as a selectable OT-Direct board profile

## Status

Accepted, 2026-12-17 (TASK-3527). Robert chose options C, E1 and G3 and added
the eFuse read: "C + E1 + G3 en voeg eFuse uit lezing toe." (interactive,
21:52 UTC). F1 follows from G3 (the PR's line binding is taken over). E4 stays a
later, separate decision. Field verification on DIYLESS hardware and the eFuse
values per module type are still open (see Verification).

Amends ADR-127 (combo single binary, runtime detection), ADR-158 (third combo
pin map, S3 Mini Pro) and ADR-201 (persist only a positive PIC verdict).
Guideline-level per ADR-080: enforcement is the existing ESP-abstraction gate
(`evaluate.py::check_esp_abstraction_boundary`) plus the host tests named under
"Verification"; no new CI gate.

**Correction, 2026-12-24 (TASK-3529).** This record called the OTGW32 module an
"ESP32-S3FN4". That name came from an estimate by flash size, and the ESP32-S3
datasheet (v2.2, Table 1-1) has no such part. Two OTGW32 units, bench unit 2 and
.76, were read with espefuse: all package codes are 0 on both, so no flash and
no PSRAM in the chip package. Both report 4 MB of flash and no PSRAM. The module
name ESP32-S3-WROOM-1 comes from the schematic; the marking on the module itself
was not read. The decision does not change.

**Measured, 2026-12-24 (TASK-3529).** The ESP32-S3 module of bench unit .63, an
Original OTGW, was read with espefuse too: PKG_VERSION 0, FLASH_CAP 2 (4 MB),
FLASH_VENDOR 1 (XMC), PSRAM_CAP 2 (2 MB), PSRAM_CAP_3 0, PSRAM_VENDOR 1
(AP_3v3). The firmware reported the same codes and named the module
ESP32-S3FH4R2, kind `flash-psram`. This is the value this record expects for a
LOLIN S3 Mini. With the two OTGW32 units above, these are the three units on
the bench. A LOLIN S3 Mini Pro and an N8R8 module were not read. The decision
does not change.

## Status History

- 2026-12-17: Proposed (TASK-3527), from the analysis of
  rvdbreemen/OTGW-firmware#716 (Crash-Evans, "OT-Direct: selectable pin map for
  DIYLESS OpenTherm shields on a LOLIN S3 Mini").
- 2026-12-17: Robert added that an OTGW32 with an N8R8 module is planned
  (interactive, 21:51 UTC); the board key moved to the module type (TASK-3528).
- 2026-12-17: Accepted by Robert with C + E1 + G3 and the eFuse read
  (interactive, 21:52 UTC).
- 2026-12-25: status unchanged. The espefuse values of bench unit .63 added as a
  measured fact (edit by otgw-architect, TASK-3529).

## Context

### What PR 716 adds

PR 716 adds a runtime setting `otdpinmap` (0 = OTGW32, 1 = DIYLESS) that moves
only the four OpenTherm line GPIOs. With map 1 the OT-Direct engine binds the
boiler line to the DIYLESS Master shield (in D2 = GPIO35, out D1 = GPIO36) and
the thermostat line to the DIYLESS Slave shield (in D6 = GPIO13, out D7 =
GPIO11). Because the opentherm library keeps its pins `const`, the PR moves
`otMaster`/`otSlave` into static storage and rebuilds them with placement new in
`otdBindLinePins()` before the first `begin()`. It must be combined with
`boardmode` = 2 (forced OT-Direct). Field evidence in the PR: a LOLIN S3 Mini +
DIYLESS Master shield has driven an Ideal Logic Combi ESP1 35 in Master mode with
SAT since 2026-12-11 (37 h window on beta.629: 37 burner starts, 0 failed
starts, no OT bus loss), but with a compile-time `boards.h` patch, not with the
PR's runtime path. The Slave shield (gateway mode with a real thermostat) is
untested.

### How the combo resolves the board today

- `setup()` probes for a PIC (`OTGW-firmware.ino:405-510`). Auto (`iBoardMode`
  0) persists only a positive PIC verdict (ADR-201). With no PIC it starts
  OT-Direct only when `isOtgw32HardwarePossible()` holds
  (`OTGW-firmware.ino:487-500`).
- `isOtgw32HardwarePossible()` (`OTGW-firmware.h:939-943`) is false on any
  module with PSRAM (TASK-1730): the LOLIN S3 Mini/Mini Pro are ESP32-S3FH4R2
  with in-package PSRAM, the OTGW32 has a plain ESP32-S3 without PSRAM and with
  4 MB of flash outside the chip (an ESP32-S3-WROOM-1 module). So a LOLIN
  S3 Mini without a PIC is treated as "Classic whose PIC did not answer":
  OT-Direct is not started, the PIC UART stays open for the 60 s retry.
- The W5500 is probed only on a confirmed OTGW32 (`isConfirmedOtgw32()`,
  `OTGW-firmware.ino:587`), so it is not a discriminator for a LOLIN module at
  all: PSRAM already decides before the W5500 question arises.
- The pin maps are an enum with three values (`ComboPinMap`,
  `OTGW-firmware.h:970-974`), resolved by `comboActivePinMap()` from
  `settings.iBoardMode` and the IMU probe; `active*()` accessors,
  `boardPinReserved()` and `boardHasOutputPin()` switch on it.

### Planned hardware: an OTGW32 with an N8R8 module (PSRAM is no longer a board key)

Robert, 2026-12-17 (interactive, 21:51 UTC): "Ja er staat een otgw32 met N8P8 in
de planning." Read as ESP32-S3-WROOM-1-N8R8 (8 MB quad flash, 8 MB **octal**
PSRAM); to be confirmed, an N8R2 would have quad PSRAM. This breaks the premise
that PSRAM marks a LOLIN module:

- Every S3 env pins `board_build.arduino.memory_type = qio_qspi`
  (`platformio.ini:26`). The PSRAM type is a build-time choice in the Arduino
  core (`build.psram_type=qspi|opi`, arduino-esp32 `boards.txt`; the WROOM-1
  N8R8 row of the core's troubleshooting table lists "OPI"). One image cannot
  run both the LOLIN's quad PSRAM and the N8R8's octal PSRAM.
- With today's image an N8R8 most likely reports `psramFound()` false, so it is
  classified as an OTGW32 by accident and runs without its PSRAM. Not verified:
  the boot behaviour of a qspi build on octal PSRAM needs a bench check.
- With an OPI build the N8R8 reports PSRAM, and then every `psramFound()` rule
  misfires: `isOtgw32HardwarePossible()` returns false (OT-Direct is not
  started) and `startStatusPixel()` (`OTGW-firmware.ino:694`) drives WS2812 data
  into GPIO47, the OTGW32 bypass relay.
- Octal PSRAM occupies GPIO33-37 (ESP32-S3 datasheet; to be cited exactly in
  the follow-up task). The combo touches 35/36 before the board is known (0x26
  disarm on the Classic I2C pins, `OTGW-firmware.ino:300-320`), and the DIYLESS
  map uses 35/36. On an octal-PSRAM module neither may happen.

Consequence for this ADR: the board key becomes **the module type** (PSRAM
size and mode, flash size, from eFuse or the chip's own ID, independent of the
build's sdkconfig), not "PSRAM yes/no", and it must be known before the first
GPIO33-37 write. The N8R8 itself (one image or a separate OPI image) is a
separate decision, tracked in TASK-3528.

**Decided (TASK-3528).** Robert, 2026-12-17 (interactive, 23:52 UTC): "A +
stappen 1-3 (Recommended)". One qspi combo image stays; an N8R8 OTGW32 runs
without its PSRAM, like today's OTGW32 (needs the bench proof of
TASK-3528 AC#1 on a sample). The board key is the eFuse:

- `platformModuleLolinVerdict()` (Platform library, `module_kind.h`) is 1 for
  an ESP32-S3FH4R2 (flash and PSRAM in the package), 0 for any other known
  module, -1 when the codes are outside the table; `platformModulePsramOctal()`
  is true for 8 MB or more in-package PSRAM (ESP32-S3 datasheet Table 1-1:
  R8, R8V, R16V are Octal SPI; R2, RH2, FH4R2 Quad SPI).
- `isLolinModule()` uses that verdict and falls back to `psramFound()` only
  when it is -1. `isOtgw32HardwarePossible()` and `startStatusPixel()` use it.
- Before detection a module that is not a LOLIN gets the OTGW32 pin map, so
  neither the 0x26 disarm on 35/36 (octal PSRAM upper data lines and DQS,
  datasheet section 2.3.5) nor the S3 Mini Pro IMU probe on 11/12 runs there.

### Detection matrix

| Observation at boot | Board(s) it can be | Today |
|---|---|---|
| PIC answers | OTGW Classic (S3 Mini or, with IMU, S3 Mini Pro) | Classic, persisted |
| No PIC, no PSRAM | OTGW32 (with or without W5500) | OTGW32 / OT-Direct, this boot |
| No PIC, PSRAM, IMU found | Classic S3 Mini Pro with dead/absent PIC | Degraded, OT-Direct not started |
| No PIC, PSRAM, no IMU | Classic S3 Mini with dead/absent PIC **or** DIYLESS on S3 Mini | Degraded, OT-Direct not started |

The last row is the only ambiguous one, and it is exactly where the DIYLESS
board lands. No passive signal separates the two: both are the same module, and
GPIO35/36 read HIGH on both (Classic I2C pull-ups vs. an idle OT input).

### What forcing OT-Direct on an S3 Mini does today (PR 716 path)

`boardmode` 2 selects `COMBO_MAP_OTGW32`, so everything except the four OT lines
stays on the OTGW32 map:

1. **GPIO47 conflict.** On an OT-Direct boot `initOTDirect()` drives GPIO47 HIGH
   as the OTGW32 bypass relay (`OTDirect.ino:1416-1423`, TASK-3450). On the S3
   Mini GPIO47 is the RGB status pixel data line, which `startStatusPixel()`
   drives on every PSRAM module (`OTGW-firmware.ino:693-711`). Two owners of one
   pin.
2. **Step-up enable** GPIO10 (= D8 hole on the S3 Mini) is driven HIGH
   (`OTDirect.ino:1300`). Harmless if the shields leave D8 free; not verified.
3. **I2C/OLED** move to 18/17 (18 = D3 hole), LEDs to 2/8/48, button 0/9. None
   of these exist on the DIYLESS stack except GPIO0 (BOOT button).
4. **Pin reservation** (`boardPinReserved()`, `OTGW-firmware.h:1059-1095`)
   protects 21/1/6/7 and not 35/36: an S0 counter on GPIO35 replaces the boiler
   receive ISR (Codex review finding P2 on PR 716).
5. **Pre-settings transients.** Before `readSettings()` (line 360) the IMU
   probe runs I2C on 11/12 (`OTGW-firmware.ino:227-245`, called at 304), and the
   0x26 watchdog disarm runs I2C on 35/36 (Classic default). On a DIYLESS stack
   those are the slave out line (11) and the master in/out lines (35/36). The
   0x26 feed is unconditional on the combo (`boards.h` combo delta comment) and
   follows `activeI2c*()`, so it must never resolve to 35/36 on this board.
6. **Identity.** `hardwareTypeName()` reports `otgw32` and `boardName()` the
   combo name (`OTGW-firmware.h:821-827`); MQTT `hardware_type` and
   device/info would say OTGW32.

So the PR proves the OT engine runs on these pins, but it is a pin-map patch,
not a board: two settings must agree, and the rest of the board is wrong.

## Options

### Axis 1: how the board is configured

- **A. PR 716 as-is** (`otdpinmap` next to `boardmode` 2). Smallest change.
  Leaves conflicts 1-6, needs two settings that can disagree (Classic + DIYLESS
  map is a valid stored state), and does not scale to a fourth board.
- **B. A fourth board-mode value** (`boardmode` 4 = "DIYLESS shields on LOLIN
  S3 Mini") with its own `ComboPinMap` value. One setting, one truth; the
  `active*()`, reservation and output predicates learn the new map. Values 0-3
  keep their meaning, so the REST key and stored settings stay compatible.
- **C. B, plus a board-profile table.** Same user-facing setting as B, but the
  per-board facts move from `switch` statements into one `const` table in
  `boards.h` (pins, capability bits such as step-up, relay, W5500, status
  pixel, slug and display name). Every accessor reads the active profile.
  Adding a fifth board becomes a data change plus a detection rule.
- **D. A new separate "hardware board" setting** beside `boardmode`. Rejected:
  `boardmode` already is the board selector; a second key duplicates it and
  needs a migration.

### Axis 2: what happens on "no PIC, PSRAM, no IMU"

- **E1. Keep TASK-1730 (default).** OT-Direct is not started; the UI shows a
  banner "LOLIN S3 Mini without a PIC: choose DIYLESS in Hardware board, or
  check the PIC". Safe on a Classic with a dead PIC.
- **E2. Default to OTGW32** (the maintainer's first idea). On a LOLIN module
  this cannot work (the OTGW32 OT pins are not wired to anything there) and it
  reverses TASK-1730 (OTGW32 GPIOs driven on a Classic socket). The OTGW32
  default already applies where it is meaningful: no PIC and no PSRAM.
- **E3. Default to DIYLESS.** Works for DIYLESS users out of the box, but on a
  Classic with a dead or missing PIC it drives OT frames onto the Classic I2C
  bus (36 = SCL) next to the 0x26 watchdog.
- **E4. E1 plus a positive-only probe** (phase 2). In that row only: listen
  passively on GPIO13 (D6, Slave shield in) for a valid OT frame from a thermostat (the master must communicate at least every 1 s +15 %,
  `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1101`),
  and, if none, send one READ-DATA ID 0 on GPIO36 and wait for a valid response
  on GPIO35 (the slave answers within 20-400 ms, same file line 1094). A valid frame with correct parity cannot come from
  an I2C bus. Persist only a positive verdict, like ADR-201 does for the PIC.
  Needs a connected, powered boiler or thermostat; the effect of the active
  frame on a Classic I2C bus (SCL toggles with SDA released, so no START/STOP
  condition) must be measured on the bench before this ships.

### Axis 3: binding the OT lines to the selected pins

- **F1. Placement new on static storage** (PR 716, `otdBindLinePins()`), with
  its host test `tests/test_otd_diyless_pinmap.py`. No library change.
- **F2. A `setPins()` in our opentherm_library fork.** Cleaner call site, but a
  change to a vendored upstream we want to keep close to
  Phunkafizer/opentherm_library.

### Axis 4: what to do with PR 716

- **G1. Merge as-is, refactor after.** Ships conflicts 1-6 to testers.
- **G2. Ask the contributor to rework to B/C.** Slow; the remaining work is
  mostly in our detection code.
- **G3. Take the PR's core (F1 binding, pin constants, host test) into our own
  implementation with co-author credit**, close the PR with thanks and keep
  Crash-Evans as the field tester for the runtime path and the Slave shield.

## Decision

**C + E1 + G3 (with F1), plus the module type read from eFuse. E4 is a later, separate decision.**

1. `boardmode` gains value 4, "DIYLESS shields on LOLIN S3 Mini". In the UI the
   setting is labelled "Hardware board" with the options: Auto-detect, OTGW
   Classic (LOLIN S3 Mini), OTGW Classic (LOLIN S3 Mini Pro), OTGW32,
   DIYLESS shields on LOLIN S3 Mini. Today's UI shows only 0-2; it shows all
   five. The REST key `boardmode` and values 0-3 do not change.
2. `ComboPinMap` gains `COMBO_MAP_DIYLESS_S3MINI`; the per-board facts move into
   a `const` profile table in `boards.h` (Platform library). The DIYLESS
   profile: OT master 35/36, OT slave 13/11; no step-up, no bypass relay, no
   W5500, no PIC watchdog; status pixel GPIO47; button GPIO0; I2C/OLED none by
   default (D1/D2 are the master shield); free holes for Dallas and S0 to be
   taken from the DIYLESS shield schematics before they are offered.
3. The OTGW32-only drives (step-up GPIO10, relay GPIO47, W5500) are gated on the
   active profile's capability bits, not on "OT-Direct is running".
4. The "is this a LOLIN?" test moves from `psramFound()` to a module-type
   helper in the Platform library (`platformModuleKind()`: no PSRAM, quad
   PSRAM 2 MB with 4 MB flash = LOLIN FH4R2, octal PSRAM = WROOM-1 R8),
   read before any GPIO33-37 access. `isOtgw32HardwarePossible()`,
   `startStatusPixel()` and the early 0x26 disarm use it. A new
   `isOtDirectBoardSelected()` is true for a confirmed OTGW32 or for
   `boardmode` 4 on a LOLIN FH4R2 without IMU; `boardmode` 4 on any other
   module, or where a PIC answers, falls back like the TASK-1031 recovery does
   for `boardmode` 2.
5. Auto keeps the detection matrix above (E1). The UI banner names the
   ambiguous case. E4 is a separate later decision after a bench measurement.
6. Identity: slug `diyless-s3mini` (ADR-113 allowed new slugs, e.g.
   `ot-thing`), display name "DIYLESS OpenTherm shields (LOLIN S3 Mini)",
   `hardware_mode` stays `OT-Direct`.
7. Boot order: the pre-settings I2C uses (IMU probe on 11/12, 0x26 disarm on
   35/36) stay as they are for the Classic, and a bench capture on a DIYLESS
   stack measures what the boiler and thermostat see. If that disturbs either
   side, the board mode moves to NVS so it can be read before those probes.

8. **Module type from eFuse** (maintainer addition). `platformModuleKind()` in
   `src/libraries/Platform/src/platform_esp32.h` reads the chip's own eFuse
   description of in-package memory (ESP-IDF `esp_efuse_read_field_blob()` on
   the BLOCK1 fields for flash and PSRAM capacity and vendor, and the package
   version), not `psramFound()` and not `ESP.getFlashChipSize()`, which follow
   the build's sdkconfig and image header. eFuse is readable before any GPIO is
   touched, independent of whether PSRAM was initialised. Expected keys, to be
   confirmed per unit with `espefuse.py summary` before the code relies on them:
   LOLIN S3 Mini (ESP32-S3FH4R2) = in-package flash 4 MB + PSRAM 2 MB (quad);
   WROOM-1 N8R8 (ESP32-S3R8) = in-package PSRAM 8 MB (octal), external flash;
   today's OTGW32 = no in-package PSRAM. A chip without these fields burned
   (early wafer or BLK1 version) yields "unknown", and "unknown" keeps today's
   `psramFound()` rule plus no GPIO33-37 access before the PIC probe has run.
   The REST `chip_model_est` in device/info becomes the eFuse-based value.

## Decision Contract

- One setting (`boardmode`) selects the board; no second key can contradict it.
- On a module with PSRAM and no PIC, no OTGW32 GPIO is driven unless the user
  chose a board (TASK-1730 holds).
- Every GPIO the active board drives is reserved in `boardPinReserved()` for
  that board, so S0, Dallas and the output cannot take an OT line.
- Values 0-3 of `boardmode` keep their meaning; OTGW32 and Classic behaviour
  does not change.

## Consequences

- Positive: one combo image serves a third physical configuration; the
  hardware abstraction gets a data-driven profile table that makes a fourth
  board cheap; the GPIO47 and pin-reservation defects of the PR path are closed.
- Negative: more runtime indirection in `OTGW-firmware.h` (already the case
  for three maps); a fourth `boardmode` value that a user can choose wrongly
  (the existing confirm dialog applies); a board we cannot bench ourselves:
  the bench-tester has no DIYLESS stack, so runtime evidence comes from the
  contributor's rig until one is bought.
- Support: DIYLESS on a LOLIN S3 Mini **Pro** is out of scope (its D1/D2/D7
  holes are different GPIOs and D7 is the TFT MOSI).

## Verification

- eFuse: `espefuse.py summary` (read-only) on the bench LOLIN S3 Mini, S3 Mini
  Pro and OTGW32, and on an N8R8 sample when it arrives; the values go into the
  ADR and the helper's host test table.

- Host: extend `tests/test_otd_diyless_pinmap.py` (from PR 716) to the profile
  table; a reservation test that 35/36/13/11 are reserved on map 4 and 21/1/6/7
  are not; a test that relay and step-up are not driven on map 4.
- Bench (otgw-bench-tester): OTGW32 and Classic regression, OTA, same detection
  log lines as before.
- Field: the contributor's rig with `boardmode` 4: telnet pin-map line, boiler
  online, 24 h soak with no OT bus loss; the GPIO47 pixel works; a logic
  capture of the first 2 s of boot on D1/D2/D7.

## Open Questions

1. (answered: C) 2. (answered: E1; E4 is a later decision) 3. (answered: G3)
4. Should the DIYLESS profile be supported in gateway mode (Slave shield)
   before anyone has tested it with a real thermostat, or Master mode only at
   first?
5. Do we buy a DIYLESS Master + Slave shield set for the bench?
6. OTGW32 N8R8: confirm the module (N8R8 octal or N8R2 quad). (Image choice
   answered: one combo image, see "Planned hardware"; TASK-3528.)

## Related Decisions

- ADR-113: hardware-type slug contract (new slug `diyless-s3mini`).
- ADR-125/ADR-127: combo image and runtime detection; floating-PIC-RX handling.
- ADR-158: the third pin map and the IMU discriminator.
- ADR-201: persist only a positive verdict; re-probe every boot.

## References

- rvdbreemen/OTGW-firmware#716 and its Codex review comments (P1 version bump,
  P2 pin reservation).
- `src/libraries/Platform/src/boards.h` (OTGW32 base, combo delta, Classic and
  Pro maps).
- `src/OTGW-firmware/OTGW-firmware.h:917-1095`,
  `src/OTGW-firmware/OTGW-firmware.ino:227-245, 300-320, 405-510, 587, 693-711`,
  `src/OTGW-firmware/OTDirect.ino:1295-1423`.
- `docs/hardware/combo-esp32-s3-pinout.md` (D1-mini hole to S3 Mini GPIO).
