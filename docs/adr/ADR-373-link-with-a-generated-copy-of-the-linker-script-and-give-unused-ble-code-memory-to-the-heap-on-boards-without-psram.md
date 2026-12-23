---
id: "ADR-373"
title: "Link with a generated copy of the linker script and give unused BLE code memory to the heap on boards without PSRAM"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-225"
  - "ADR-257"
topics:
  - "linker script"
  - "internal heap"
  - "ble memory"
aliases:
  - "sections.ld copy"
  - "ble iram release"
components:
  - "firmware link step"
  - "boot heap setup"
symbols:
  - "_otgw_btdm_iram_start"
  - "_otgw_btdm_iram_end"
  - "btInUse"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-373 Link with a generated copy of the linker script and give unused BLE code memory to the heap on boards without PSRAM

## Status

Accepted, 2026-12-23.

Guideline-level per ADR-080: guarded by a check on each built ELF (the linked program) file and by host tests, no `evaluate.py` gate (`binding: false`).

**Decision Maker:** User: Robert van den Breemen. Robert accepted this ADR on 2026-12-23, twice: interactive, 15:04, in the coordinator session, "3. ja", to the question "Accepteer je ADR-373 (ongeveer 16 KB extra geheugen op de OTGW32)?" (relayed by the coordinator), and interactive, 15:05, in the otgw-heap session (see the status history). Robert asked for the work on 2026-12-23 (interactive, 13:49): "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2." The technical design is a proposal by Agent: Claude (otgw-heap).

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (otgw-heap)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive, 15:05 on 2026-12-23, in the otgw-heap session: chose \"Ja, accepteren (Recommended)\". The question named the generated linker script, the BLE memory for the heap on boards without PSRAM, about 16 KB (calculated), the build that stops at every framework update, and that nothing is built or measured yet."
    changed_via: adr-kit lifecycle
```

## Context

The OTGW32 has no PSRAM (extra memory on the module). Its median free internal heap was 45.9 KB in a one-hour run with one web page open (120 samples, one run, beta.750). Page loads and network bursts must fit in that.

Part of the internal memory holds program code that must run fast or while the flash is being written. That part is called IRAM (instruction memory). On the ESP32-S3, IRAM and the heap come from the same memory chip area: every byte of code less is a byte of heap more.

One block there has no use on a board without PSRAM, measured in the linker map of beta.767 (6b7404298):

| Block | Size | Why it is not needed there |
|---|---|---|
| Bluetooth Low Energy (BLE) controller code, `libbtdm_app.a` | 17,098 B, one closed block | BLE never starts on a board without PSRAM (ADR-257) |

One firmware image serves boards with and without PSRAM, so the BLE code cannot be left out of the build. The place of the block is set by `sections.ld`, the linker script inside the prebuilt framework package. That package is shared by every worktree and every version we build, so we must not edit it there.

## Decision

The firmware links with a generated copy of the framework's `sections.ld` that has one small change; at boot, a board without PSRAM gives the BLE controller's memory to the heap.

**1. The copy is generated at each build.** A build script reads `sections.ld` from the pinned framework, checks its SHA-256 hash, applies the change below and writes the result in the build folder. The link step uses that file. An unknown hash stops the build. The hash of one file is not enough, so the script stops the build on these points too:

- another ESP-IDF version than 5.5.1, or another SHA-256 of `libbtdm_app.a`;
- `CONFIG_ESP_SYSTEM_MEMPROT_FEATURE` switched on: with that protection the processor stops the program when the heap uses instruction memory. It is off today.

The shared package is never changed, and the repository holds the change, not a copy of the 958 lines.

**2. The BLE block becomes the last code in IRAM and gets two names.** The `.iram1` code of `libbtdm_app.a` moves behind all other code of the IRAM section, between the symbols `_otgw_btdm_iram_start` and `_otgw_btdm_iram_end`. The linker stops with an error when the start lies below `_diram_i_start` (0x40378000). Memory below that address can hold code only and can never become heap. Today the block starts just 1,564 B above that line, by chance of the link order; other IRAM savings would push it below.

The last place matters for a second reason. The linker lets two functions share one constant, and it may keep that constant inside the BLE block. In beta.767 `coex_pti_v2` (from `libbtbb.a`, outside the block) reads such a constant at 0x4037acc0. That is harmless today, because only the BLE driver calls it. The instruction for such a read (`l32r`) can only look backwards, so code in front of the block cannot reach into it.

**3. The release at boot.** Once, at the start of `setup()`, and only when `psramFound()` is false:

- the block between the two symbols is added to the heap with `heap_caps_add_region()`, through a shim in the Platform library. The symbols are addresses for running code (0x4037...). The heap knows the same memory under its data address (0x3FC...), so the shim converts both with `MAP_IRAM_TO_DRAM()`; without that the call returns `ESP_ERR_NOT_FOUND`. ESP-IDF does the same for the ESP32-C2 (`CONFIG_BT_RELEASE_IRAM`); it has no such option for the ESP32-S3 in version 5.5.1;
- `btInUse()` returns `psramFound()`. The Arduino core then releases the small BLE data areas itself, with the official ESP-IDF call, before `setup()` runs.

Both are final until the next restart. A failed release is logged on telnet and stands in the telnet heap line, and the boot goes on.

**4. Every build is checked.** A script reads the ELF file and the linker map and fails the build on any point in the list under Verification.

Expected gain, computed and not yet built or measured:

| Part | OTGW32 without PSRAM | Board with PSRAM |
|---|---|---|
| BLE code block | about 16.3 KB, as one extra heap region | none, BLE keeps it |
| BLE data areas through `btInUse()` | up to 1.6 KB, in two small pieces; not sure until the bench shows it | none |

Moving the ring buffer code out of IRAM (4,202 B, all boards) is not part of this decision. It touches other boards, has another risk and gets its own ADR with TASK-3745; it can use the same mechanism.

## Decision Contract

### Must

- Generate the script from the pinned `sections.ld` with a hash check, in the build folder.
- Stop the build on another ESP-IDF version, another `libbtdm_app.a` or a switched-on memory protection.
- Keep the BLE block the last code in IRAM.
- Take the addresses of the BLE block from the two linker symbols, and convert them to data addresses for the heap call.
- Release only when `psramFound()` is false, once per boot, before any code can start BLE.
- Run the ELF check on every build before a bench request.
- Look at the change again when the pioarduino platform or the Arduino libraries move, and only then accept a new hash.

### Must Not

- Edit `sections.ld` in the shared PlatformIO packages.
- Write an address of the BLE block as a constant.
- Start BLE in a boot in which its memory was released.
- Allow BLE on a board without PSRAM without superseding this ADR as well as ADR-257.

### Exceptions

- The safeboot updater is a project of its own and keeps the framework's script.

### Verification

The check reads the ELF file and, for the question which library owns which bytes, the linker map. "BLE libraries" are `libbtdm_app.a` and the driver `libbt.a`; `libbtbb.a` is not one of them. The check goes red when:

- one of the symbols is missing, or the block lies below `_diram_i_start`;
- any code section follows the block in IRAM;
- code from another library lies in the block, or `.iram1` code of `libbtdm_app.a` lies outside it;
- code outside the BLE libraries refers to a symbol in the block. Today only `bt.c` in `libbt.a`, the BLE driver itself, does so, for two symbols;
- an `l32r` instruction outside the block reads an address inside it;
- a stored 32-bit value outside the BLE libraries points into the block, unless the data item that holds it is on a short reviewed list, by name (the block moves, so the value itself says nothing).

Host tests: an unknown hash, ESP-IDF version or library and a switched-on memory protection each stop the script; each rule of the ELF check goes red on a prepared bad example; `NimBLEDevice::init()` is called only behind `psramFound()`.

Bench on the OTGW32: three boots before and after, with free heap and largest free block. The gain must show there: a failed release is only a log line. Then: WiFi, setup portal, WiFi update, Ethernet; a heap integrity check during a run of at most 60 minutes.

Bench on a Classic with PSRAM: BLE scan as before and no release.

## Alternatives Considered

- **Do nothing.** Rejected: this is the largest single saving in the audit of beta.767 for the board that has the least memory.
- **Only the official release through `btInUse()`.** Not enough: it frees the data areas, at most 1.6 KB, and not the code block.
- **The flash version of the BLE controller** (`libbtdm_app_flash.a`, option `BT_CTRL_RUN_IN_FLASH_ONLY`). Its help text promises more than 20 KB on every board. Rejected for now: it needs a rebuild of the BLE driver, moves ROM (read-only memory) code into our app image as well, which is 96.5 % full, and the same help text warns that Bluetooth may not work properly during a flash erase.
- **A separate image without BLE for the OTGW32.** Rejected: it ends the single image for all boards and doubles builds, tests and the chance of flashing the wrong file.
- **Rebuild the libraries with `custom_sdkconfig`.** Rejected for the reasons in ADR-225: it rewrites the shared package for every worktree.
- **A full copy of `sections.ld` in the repository.** Rejected: a framework update could then leave an old script in use without anyone noticing.

## Consequences

**Positive:**

- About 16 KB more heap on the OTGW32, from boot and for good.
- The new region is a block of its own. ESP-IDF puts a new region first in line, so small requests land there and the large region stays whole for longer.
- Other placement changes can use the same mechanism, each with its own decision.

**Negative:**

- We now own a part of the link step. Every framework update needs a look at the change, because the build stops until somebody does.
- The gain comes as a separate region of about 16.3 KB. A single request larger than that cannot use it.
- The rule that admits a second web request at the same time (ADR-300) looks at the total free heap and at the largest block. The total grows, the largest block does not, so a second request is admitted more often. That is within the rule, and the bench run looks at it.

**Risks and mitigations:**

- *Something still runs code in the released block.* The unit would then crash at a random place. *Mitigation:* the ELF check covers links, shared constants and stored pointers. It cannot see a pointer that is computed while running; such a pointer is set when BLE starts, which does not happen on these boards. That last step is reasoning, so the bench run decides.
- *A crash at boot after an update.* *Mitigation:* a new image counts as good only after 30 seconds of healthy running; a crash before that returns the unit to the safeboot updater (ADR-191), on units with that partition layout.
- *The linker takes the framework's script after all.* *Mitigation:* the symbols are then missing and the ELF check stops the build.

## Open Questions

None that block the decision. Two points are settled by the first build, before the push: how the link step is pointed to the generated file (the framework passes `-T sections.ld` and a search path; replacing that name by a full path is planned and not tested yet), and whether the 1.6 KB of the data areas really shows up.

## Related Decisions

- **ADR-257** (Accepted): no BLE on boards without PSRAM. This ADR depends on it.
- **ADR-225** (Accepted): our own copy of one ESP-IDF file, with the same rule that a framework update must stop the build.
- **ADR-185** (Accepted): changes BLE settings through a header; does not reach the prebuilt controller.
- **ADR-191** (Accepted): the way back when a new image crashes early.
- **ADR-053** (Accepted): static buffers for features. Not touched: no buffer moves to the heap.
- **ADR-300** (Accepted): admission of web requests by free memory; see Consequences.
- **ADR-365** (Proposed, on the branch `lane/heap-pressure`, not on `dev` yet): start BLE only when it is used, on boards with PSRAM. Independent of this ADR.

## References

- TASK-3743.
- Review by otgw-architect of 2026-12-23: the address conversion, the shared constant and the wider guard come from it.
- Linker map and ELF of beta.767 (6b7404298), read on 2026-12-23: `libbtdm_app.a` at 0x4037861c to 0x4037c8e6, 98 sections, all `.iram1`, no other library inside.
- Framework: pioarduino 55.03.35, ESP-IDF 5.5.1 at 9bb7aa84fe. `esp32s3/qio_qspi/sections.ld`: `:209` (`.iram1` rule), `:845-853` (rounding of the end), SHA-256 fa9067eb49adc1a01d0998968572e7904c05826d320c4015c7b19f330312e3b2; `pioarduino-build.py:160`, `:537-541`.
- ESP-IDF: `heap_caps_init.c` (`heap_caps_add_region()`), `memory_layout.c` for the ESP32-S3 (0x3FC88000 and 0x40378000 are the same memory), `bt/controller/esp32c2/bt.c:1248-1250` (the same release for the ESP32-C2), `bt/controller/esp32c3/Kconfig.in:521-530`, `bt/controller/esp32c3/bt.c:1526-1558`.
- Arduino core: `esp32-hal-bt.c:26` (weak `btInUse()`), `esp32-hal-misc.c:312-313` (release in `initArduino()`), `:262-267` (PSRAM is set up earlier).
- Our code: `src/OTGW-firmware/SATble.ino`, `bleActive()` and `satBLEInit()`.
