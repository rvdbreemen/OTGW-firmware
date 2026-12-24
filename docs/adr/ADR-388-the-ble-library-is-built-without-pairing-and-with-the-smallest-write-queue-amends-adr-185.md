---
id: "ADR-388"
title: "The BLE library is built without pairing and with the smallest write queue (amends ADR-185)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-185"
  - "ADR-390"
topics:
  - "bluetooth"
  - "firmware size"
  - "memory"
components:
  - "BLE"
symbols:
  - "MYNEWT_VAL_BLE_SM_LEGACY"
  - "MYNEWT_VAL_BLE_SM_SC"
  - "MYNEWT_VAL_BLE_ATT_SVR_MAX_PREP_ENTRIES"
  - "MYNEWT_VAL_BLE_GATT_MAX_PROCS"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-388 The BLE library is built without pairing and with the smallest write queue (amends ADR-185)

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. Robert approved the work (see Context), not this text"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive 2026-12-24 02:16 in the coordinator session: 'ADR-388 (Recommended)'"
    changed_via: adr-kit lifecycle
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Fourth value and a condition added, status unchanged. This text contradicted the decision with number 375, which Robert had accepted on 2026-12-23 and which was not on dev. Robert, interactive in the coordinator session, 2026-12-24 02:34 (2026-12-24T01:34:23Z): 'Samenvoegen in ADR-388 (Recommended)'. The option said that the missing value is added, that number 375 lapses and that it saves 936 bytes on every board (calculated); the question said that its condition stays"
    changed_via: "edit by otgw-architect"
```

## Context

The gateway only listens to BLE (Bluetooth Low Energy) sensors. It never connects to one, so it never pairs. The BLE library, NimBLE, still brings its pairing code (about 12.5 KB of the image, calculated) a queue of 64 entries for long writes over a connection (756 B of working memory too much) and 4 places for reading and writing data on a connected device, GATT (Generic Attribute Profile; 180 B too much).

ADR-185 made the library smaller through our own file `include/sdkconfig.h`. Its Must says that this file changes only names that start with `CONFIG_BT_NIMBLE_`. For these parts that does not work:

- `nimconfig.h:280-283` always switches pairing on, whatever we set.
- The queue has no `CONFIG_BT_NIMBLE_` name at all.
- `nimconfig.h:312` always sets the number of GATT places to 4.

The library does read four other names, and only sets them when we did not: `esp_nimble_cfg.h:549`, `:680`, `:920` and `:944`. It reads our file first (`esp_nimble_cfg.h:9`, `nimconfig.h:4`). A run of the preprocessor of the ESP32-S3 compiler over the library headers, on 2026-12-24, shows that all four values arrive and that no other setting changes. It was not a build.

Robert, interactive, 2026-12-24 02:05 (2026-12-24T01:05:36Z), approved the list with the pairing item: "Ja, na RC2 in 2.0.0 (Recommended)". The queue and the GATT places are part (d) of TASK-3742.

**The decision with number 375 lapses.** It decided on the queue and the GATT places a day earlier, with build flags in `platformio.ini`, and forbade these names in `include/sdkconfig.h`. Its reason was that ADR-185 and the check script did not allow them there; this ADR changes that. It never reached dev, so there is no file with that number, and the number is not used again.

**Check for other decisions on the same settings** (2026-12-24, 337 branches and all work folders, on ADR files that dev does not have): only number 375.

## Decision

`include/sdkconfig.h` may also set four named values of the library itself.

| Name | Library | Ours |
|---|---|---|
| `MYNEWT_VAL_BLE_SM_LEGACY` (older way of pairing) | 1 | 0 |
| `MYNEWT_VAL_BLE_SM_SC` (newer way of pairing) | 1 | 0 |
| `MYNEWT_VAL_BLE_ATT_SVR_MAX_PREP_ENTRIES` (queue for long writes) | 64 | 1 |
| `MYNEWT_VAL_BLE_GATT_MAX_PROCS` (places for data exchange with a connected device) | 4 | 1 |

**The new sentence in the Must of ADR-185.**

- Old: "After that it only `#undef`s and `#define`s host-side `CONFIG_BT_NIMBLE_*` macros, and removes the deprecated `CONFIG_NIMBLE_ROLE_*` alias of each role it turns off."
- New: the same sentence, with "and defines the four `MYNEWT_VAL_*` values that ADR-388 names" added.

Everything else in ADR-185 stays.

**What a user notices.** Nothing. Sensors that send encrypted messages keep working: our own code decrypts them, without pairing.

## Decision Contract

### Must

- Land the queue and the GATT places only after a good build and a BLE scan on a board with PSRAM (extra memory outside the chip).
- Keep the four names in one block with a comment that names this ADR.
- Let `scripts/check_nimble_overrides.py` check the four values, and refuse every other `MYNEWT_VAL_*` name.
- Show in the linker map that `bt.c.obj` is still the only part taken from the prebuilt `libbt.a`.

### Must Not

- Set any other `MYNEWT_VAL_*` value without a new decision.
- Set these values with build flags in `platformio.ini`: one place for all settings of the library.
- Edit the NimBLE library.

### Exceptions

- None.

### Verification

- The check script is red without the new values and green with them.
- A scan on the bench finds the same sensors as before, one with encrypted messages among them.
- `nm` on the new program file: 12 B for `ble_att_svr_prep_entry_mem` (was 768) and 60 B for `ble_gattc_proc_mem` (was 240).
- WiFi with WPA2 still connects. Its login shares a small cipher function (920 B) with the removed code; that function stays.

## Alternatives Considered

- **A. A patch of the library.** Works too, but is not needed: the names have a guard.
- **B. Leave out the whole connection part.** Saves about as much again. ADR-185 found that the link then fails. Not in this round.
- **C. Build flags for the queue and the GATT places (number 375).** Works too, but puts the settings in two places.
- **D. Set the queue and the GATT places to 0.** Saves 72 B more, but the library then skips the set-up of these pools, and what other code does with them was not examined.
- **E. Do nothing.** Rejected: code that can never run fills the image.

## Consequences

**Benefits**

- About 12.5 KB less image and 936 B more free working memory on every board (756 B queue, 180 B GATT), all calculated.

**Trade-offs**

- A later function that connects to a BLE device has to switch pairing on and make the queue and the GATT places larger again.

**Risks and mitigations**

- *Risk*: the linker takes the missing functions from the prebuilt library and the build fails or grows. *Mitigation*: the check on the linker map.
- *Risk*: a new version of NimBLE renames the values, and they stop working without an error. *Mitigation*: the check script.

## Open Questions

- [x] 1. Robert: accept this text? Answered interactive, 2026-12-24 01:16 UTC: "ADR-388 (Recommended)".

## Related Decisions

- **ADR-185**: one sentence of its Must is amended.
- **ADR-390**: the removed functions go on its list of forbidden symbols.

## Enforcement

Guideline-level (ADR-080). `scripts/check_nimble_overrides.py` checks the values.

## References

- `OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md` (local), item A3.
- TASK-3801 (pairing), TASK-3742 part (d) (queue and GATT places).
