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
```

## Context

The gateway only listens to BLE (Bluetooth Low Energy) sensors. It never connects to one, so it never pairs. The BLE library, NimBLE, still brings its pairing code (about 12.5 KB of the image, calculated) and a queue of 64 entries for long writes over a connection (756 B of working memory).

ADR-185 made the library smaller through our own file `include/sdkconfig.h`. Its Must says that this file changes only names that start with `CONFIG_BT_NIMBLE_`. For these two parts that does not work:

- `nimconfig.h:280-283` always switches pairing on, whatever we set.
- The queue has no `CONFIG_BT_NIMBLE_` name at all.

The library does read three other names, and only sets them when we did not: `esp_nimble_cfg.h:549`, `:920` and `:944`.

Robert, interactive, 2026-12-24 02:05 (2026-12-24T01:05:36Z), approved the list with the pairing item: "Ja, na RC2 in 2.0.0 (Recommended)". The queue is part (d) of TASK-3742, which already asks for this amendment.

## Decision

`include/sdkconfig.h` may also set three named values of the library itself.

| Name | Library | Ours |
|---|---|---|
| `MYNEWT_VAL_BLE_SM_LEGACY` (older way of pairing) | 1 | 0 |
| `MYNEWT_VAL_BLE_SM_SC` (newer way of pairing) | 1 | 0 |
| `MYNEWT_VAL_BLE_ATT_SVR_MAX_PREP_ENTRIES` (queue for long writes) | 64 | 1 |

**The new sentence in the Must of ADR-185.**

- Old: "After that it only `#undef`s and `#define`s host-side `CONFIG_BT_NIMBLE_*` macros, and removes the deprecated `CONFIG_NIMBLE_ROLE_*` alias of each role it turns off."
- New: the same sentence, with "and defines the three `MYNEWT_VAL_*` values that ADR-388 names" added.

Everything else in ADR-185 stays.

**What a user notices.** Nothing. Sensors that send encrypted messages keep working: our own code decrypts them, without pairing.

## Decision Contract

### Must

- Keep the three names in one block with a comment that names this ADR.
- Let `scripts/check_nimble_overrides.py` check the three values.
- Show in the linker map that `bt.c.obj` is still the only part taken from the prebuilt `libbt.a`.

### Must Not

- Set any other `MYNEWT_VAL_*` value without a new decision.
- Edit the NimBLE library.

### Exceptions

- None.

### Verification

- The check script is red without the new values and green with them.
- A scan on the bench finds the same sensors as before, one with encrypted messages among them.
- WiFi with WPA2 still connects. Its login shares a small cipher function (920 B) with the removed code; that function stays.

## Alternatives Considered

- **A. A patch of the library.** Works too, but is not needed: the names have a guard.
- **B. Leave out the whole connection part.** Saves about as much again. ADR-185 found that the link then fails. Not in this round.
- **C. Do nothing.** Rejected: code that can never run fills the image.

## Consequences

**Benefits**

- About 12.5 KB less image and 756 B more working memory, both calculated.

**Trade-offs**

- A later function that connects to a BLE device has to switch pairing on again.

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
- TASK-3801 (pairing), TASK-3742 part (d) (queue).
