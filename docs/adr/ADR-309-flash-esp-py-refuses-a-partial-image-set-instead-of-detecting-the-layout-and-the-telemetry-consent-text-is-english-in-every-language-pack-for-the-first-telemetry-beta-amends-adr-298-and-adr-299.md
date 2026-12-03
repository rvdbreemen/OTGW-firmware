---
id: "ADR-309"
title: "flash_esp.py refuses a partial image set instead of detecting the layout, and the telemetry consent text is English in every language pack for the first telemetry beta (amends ADR-298 and ADR-299)"
status: "Accepted"
date: "2026-12-03"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
topics:
  - "partition-table"
  - "flash-tools"
  - "remote-telemetry"
  - "consent"
aliases:
  - "flash_esp full set"
  - "consent text English"
  - "ADR-298 Must 2 amendment"
components:
  - "USB flash tools"
  - "Remote telemetry consent dialog"
symbols:
  - "flash_esp.py"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-309 flash_esp.py refuses a partial image set instead of detecting the layout, and the telemetry consent text is English in every language pack for the first telemetry beta (amends ADR-298 and ADR-299)

## Status

Accepted, 2026-12-03.

## Status History

```yaml
status_history:
  - date: 2026-11-28
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. Coordinator order 2026-11-28 22:59 laptop time, after the flip ADR consistency check (OTGW-field-data/_comms/flip_adr_consistency_2026-11-28.md): record what the code does for flash_esp.py, and record ADR-302 decision 9 over ADR-299's translation Must."
    changed_via: adr-kit
  - date: 2026-11-29
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Correction by otgw-architect on re-reading flash_esp.py:584-603: the tool also refuses a firmware or file-system image without the table, so the 'firmware alone at 0x100000' risk does not exist; the test file is named. Still Proposed."
    changed_via: adr-kit
  - date: 2026-12-03
    status: Accepted
    changed_by: "Robert van den Breemen (interactive, otgw-architect session 2026-12-03 18:59), recorded by Agent: Claude (otgw-architect)"
    reason: Accepted by Robert in an interactive question in the otgw-architect session, 2026-12-03 18:59
    changed_via: adr-kit lifecycle
```

## Context

Terms: NAS (network-attached storage, the Synology that hosts the collection point), OTA (over-the-air update over WiFi), USB (Universal Serial Bus, the cable flash path).

Terms: the flip release is the first beta with the new partition table of ADR-298 (app0 2304K, LittleFS 704K, layout name `safeboot2`) and with remote telemetry (ADR-299, ADR-302). A partial image set means writing the firmware or the file-system image to a unit without the partition table that places them.

Two Accepted ADRs say something the release candidate does not do. Both were read on `lane/telemetry-flip-real` `530d17be5` (lane/telemetry-298 `3d127095f` plus origin/dev `c5843c07f`) by otgw-architect.

1. **ADR-298, Must 2.** It says that `flash_otgw.bat`, `flash_otgw.sh` and `flash_esp.py` detect the layout of a connected unit by the app0 size, and refuse `--update` when it differs.
   - *read:* the two `flash_otgw` scripts do this; they contain the `0x240000` / `safeboot2` checks.
   - *read:* `flash_esp.py` does not read the unit's table. It refuses to write a partition table without both the firmware and the file-system image, and it refuses a firmware or file-system image without the partition table (`components_without_table_problem`, `flash_esp.py:584-603` at origin/dev `fc46064ca`, the same on the flip lane). Its docstring sends an update that keeps the table to `flash_otgw --update`.
   - The coordinator judged the code's behaviour the safe one (2026-11-28 22:59): no detection is added.
2. **ADR-299, Must.** "Show the dialog ... with the text Robert approved (decision 4) and its NL, DE and EL translations."
   - ADR-302 decision 9 (Accepted) already says: until Robert approves translations, the NL, DE and EL packs show the English consent text.
   - Robert answered "A" (DM 1576329710512775331, 2026-11-28 20:11:29 UTC) after two questions sent two seconds apart: the translation question (DM 1576329551020298331, option A: English in all languages for the first telemetry beta) and the NAS tunnel file question (DM 1576329557559091311).
   - Discord shows no reply reference. We read the "A" as his answer to the translation question: the tunnel question got its own "B" later (DM 1576332776590807173, 20:23:40 UTC), and the translation question said "Zonder antwoord blijft het A".
   - All four DMs were read back by otgw-architect. The reading is ours.

## Decision

1. **flash_esp.py.** It does not detect the unit's layout. It keeps one rule in two directions: a partition table is written only together with both the firmware and the file-system image, a firmware or file-system image only together with the table, or everything as a merged-full image (`flash_esp.py:584-603`). An update that keeps the unit's table goes through `flash_otgw --update`, which does detect the layout (ADR-298 Must 2, unchanged for the two scripts).
   - Why it is safe: a new table never lands without the images it places, and no image lands on a unit whose table this tool has not written in the same run. The tool never needs to know the unit's layout.
2. **Consent text.** For the first telemetry beta, every language pack shows the approved English consent text. NL, DE and EL translations come in a later beta, each after Robert approves it (ADR-302 decision 9). The NL, DE and EL part of ADR-299's Must is met when those translations ship, not before.

## Decision Contract

### Must

- `flash_esp.py` refuses a partition table without both the firmware and the file-system image, and an image without the table.
- The flip release shows the English consent text in every pack.

### Must Not

- Add layout detection to `flash_esp.py` because of ADR-298 Must 2 alone.
- Ship an NL, DE or EL consent text that Robert did not approve.

### Exceptions

- None.

### Verification

- `tests/test_flash_esp_table_guard.py` (TASK-2980) on origin/dev covers the rule. Not run by otgw-architect; whether it goes red on a mutant that allows a table alone is to be shown by otgw-dev.
- `tests/webui/remote-telemetry-ui.test.mjs` or a bench screenshot shows the English dialog with the NL UI language. Not run by otgw-architect.

## Alternatives Considered

- **Add layout detection to flash_esp.py.** Rejected (coordinator, 22:59). The full-set rule already blocks the dangerous case, and a second detection path in a third tool adds code to keep in step with the table.
- **Edit ADR-298 and ADR-299 in place.** Not allowed: Accepted ADRs are immutable.
- **NL and DE now, EL later.** Option B of the DM. Not chosen by Robert.

## Consequences

**Positive:**

- The ADR record says what the flip release does, so the release review finds no gap on these two points.

**Negative:**

- NL and DE testers see an English consent text in the first telemetry beta. Mitigation: the text is short and was approved in English; the translations follow.
- A `flash_esp.py` user cannot update only the firmware over USB and keep the unit's table; the tool refuses. Mitigation: the refusal text names `flash_otgw --update`, which reads the table first, and OTA covers the normal update.

## Open Questions

- [x] Robert: acceptance of this amendment. — **Answered 2026-12-03 by Robert van den Breemen (interactive, otgw-architect session 2026-12-03 18:59), recorded by Agent: Claude (otgw-architect):** Accepted (Robert, interactive 2026-12-03: 'Accepteren')

## Related Decisions

- **ADR-298**: amends Must 2 for `flash_esp.py` only; the rest stays.
- **ADR-299**: amends the translation part of its dialog Must; the rest stays.
- **ADR-302**: decision 9 is the rule this ADR applies to the first telemetry beta.

## References

- `OTGW-field-data/_comms/flip_adr_consistency_2026-11-28.md` (the check).
- `flash_esp.py:584-603` (`components_without_table_problem`) on origin/dev `fc46064ca` and `lane/telemetry-flip-real`; `tests/test_flash_esp_table_guard.py`.
- Robert DMs 1576329551020298331, 1576329557559091311, 1576329710512775331 and 1576332776590807173 (2026-11-28).
