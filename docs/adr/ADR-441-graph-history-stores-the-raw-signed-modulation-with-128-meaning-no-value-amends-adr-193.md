---
id: "ADR-441"
title: "Graph history stores the raw signed modulation (-100..126), with -128 meaning no value (amends ADR-193)"
status: "Accepted"
date: "2027-01-02"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-193"
  - "ADR-256"
  - "ADR-291"
  - "ADR-420"
topics:
  - "web-ui"
  - "v2"
  - "graph"
  - "history"
  - "rest-api"
  - "opentherm-core"
aliases:
  - "graph history modulation int8"
  - "raw modulation in graph history"
  - "-128 no value"
  - "TASK-4074"
components:
  - "graph history ring buffer"
  - "GraphHistSlot"
  - "GET /api/v2/graph/history"
  - "data/v2.js Monitor graph"
symbols:
  - "GraphHistSlot"
  - "GRAPH_HIST_NO_MOD"
  - "graphHistEncMod"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-441 Graph history stores the raw signed modulation (-100..126), with -128 meaning no value (amends ADR-193)

## Status

Accepted, 2027-01-02 (Robert, DM 1588990386410487923; option A chosen). Amends ADR-193 (Accepted) in its Storage rule for the modulation column; ADR-193's ring sizes, slot layout contract and REST shape otherwise stay as amended by ADR-245, ADR-256, ADR-291 and ADR-420.

## Status History

```yaml
status_history:
  - date: 2027-01-02
    status: Proposed
    changed_by: "Agent: OMP-architect"
    reason: "TASK-4074 point 2: raw modulation (-100..126) from the boiler must survive in the graph history; ADR-193 pins uint8_t 0..100 with 255 = no value"
    changed_via: adr-kit lifecycle
  - date: 2027-01-02
    status: Accepted
    changed_by: "Robert van den Breemen (via coordinator DM 1588990386410487923)"
    reason: "Robert chose option A: a new ADR with the signed slot (-128 = no value, slot 18 bytes), the API returns -100 and 126 faithfully"
    changed_via: adr-kit lifecycle
  - date: 2027-01-02
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Text correction only, the decision is unchanged: the OpenTherm range of MsgID 17 is 0..100 and not -100..126, and the place in the code is graphHistoryStuff.ino:79. Robert, DM 1588998710719815791: 'Ja, je macg de tekst corrigeren.'"
    changed_via: manual correction
```

## Context

The boiler's relative modulation level (MsgID 17) is an f8.8 value, and the OpenTherm specification gives it the range 0..100. Some boilers report values outside that range. The values -100, 105 and 126 in this ADR come from an Immergas boiler and are outside the specification (for example, smoth90's capture of 2027-01-02 reports 105 % 186 times and -100 repeatedly; issue #758). TASK-4074 requires the raw value to be displayed faithfully in MQTT, Home Assistant, REST, the webhook and the OLED, while the gas consumption calculation and the SAT code keep using only the valid 0..100 modulation (or hold the last valid value).

The graph history (ADR-193) clamps the modulation column: `graphHistEncMod()`, called in `graphHistoryStuff.ino:79`, rounds to 0..100 and stores `uint8_t`, with `GRAPH_HIST_NO_MOD = 255` meaning "no value". The Monitor graph and the CSV export therefore show -100 as 0 and 126 as 100; `GET /api/v2/graph/history` serves only the clamped value. An existing host test pins that clamp. Without changing this, TASK-4074 AC2 (raw display faithful) and AC4 (REST/history shows the raw value) cannot both hold.

## Decision

The modulation column of a graph history slot stores the **raw signed value** instead of a clamped percentage:

- The field becomes `int8_t`, holding the raw modulation as the boiler sends it, rounded to whole percents, in -127..127, also outside the OpenTherm range of 0..100, with **-128 meaning "no value"** (`GRAPH_HIST_NO_MOD = -128`). The range -128..127 is used as stored; a raw value outside -127..127 is clamped so it can never collide with the "no value" sentinel.
- The slot stays 18 bytes (`GraphHistSlot`, `static_assert(sizeof(GraphHistSlot) == 18)` of ADR-291): only the interpretation of the existing modulation byte changes; no RAM, PSRAM ring size or `GraphHistSlot` layout change beyond the field type.
- `GET /api/v2/graph/history` emits the stored raw value (-100..126; other raw values within -127..127) in the modulation array. A slot with no value is omitted/null exactly as today (the sentinel is never sent as a data value). The JSON shape and `interval_s` stay unchanged.
- The web UI (`data/v2.js`) is unchanged: it already draws the line clamped inside the chart area, so a value of -100 or 126 stays visible at the bottom/top edge while the CSV/API keep the raw value.
- The SAT and gas-consumption calculations are untouched by this ADR: TASK-4074 keeps the last valid modulation 0..100 for `sat/consumption` and leaves the SAT uses of `RelModLevel` waiting for Sergeant D (Q-IM17); this ADR concerns the graph history storage and REST output only.
- ADR-193's Storage bullet ("modulation as `uint8_t` percent, with 255 meaning 'no value'") is amended to: "modulation as `int8_t`, the raw signed modulation (-100..126 as received; -127..127 stored), with -128 meaning 'no value'". The code constant and encoder (`graphHistoryStuff.h`: `GRAPH_HIST_NO_MOD`, `graphHistEncMod`) follow in TASK-4074.

## Verification

- Host tests (TASK-4074; red first on the old clamp): -100, 126, 0 and 100 survive the sampler, the ring and `GET /api/v2/graph/history` unchanged; a value outside -100..126 (for example 130 or -120 as raw byte) is stored within -127..127 and never turned into -128; absent/NaN/Inf gives the no-value sentinel and the JSON omits the value as before; 0..100 values are unchanged; `static_assert(sizeof(GraphHistSlot) == 18)` holds; CSV export carries the raw value; the existing graph test that pinned the 0/100 clamp is updated to the new contract.
- `python evaluate.py --quick` shows no new FAIL; build through `build.bat`/`./build.sh` with the documented size check.
- Web UI: the Monitor graph still draws the line within the chart for -100/126 (no JS change); API docs/openapi updated for the signed range and the no-value rule.

## Alternatives

- **Keep the clamp in the history** and narrow TASK-4074 AC2/AC4 to display paths only: rejected because the graph and the CSV export would stay the only place that hides the raw boiler value, and AC4 explicitly includes the history endpoint.
- **Widen the slot or add a second field**: rejected; the 18-byte slot size is pinned by ADR-291 and RAM/PSRAM budget, and the existing modulation byte can hold the raw value with -128 as sentinel.

## Consequences

- Positive: the graph history, CSV export and REST API show the raw modulation the boiler sent, matching the other display paths; no RAM or protocol change.
- Negative: a consumer that assumed 0..100 in `/api/v2/graph/history` can now see -100..126; documented in the API docs and CHANGELOG; the web UI clamps only at drawing time.
- Risks: another value could collide with -128 if the raw range were ever stored as -128; the encoder clamps to -127..127 so the sentinel stays reserved. TASK-4074's gas-consumption/SAT behaviour is unchanged and remains separate from this storage change.

## Related Decisions

- **ADR-193 (Keep a bounded 24 h Monitor graph history on the device)**: amended here only in the Storage rule for the modulation column; ring sizes, margins, REST contract and web merge stay.
- **ADR-256 (satTarget in the slot) and ADR-291 (satRoom and the 18-byte slot)**: the slot layout and the 18-byte static assert stay; only the modulation field type changes from `uint8_t` to `int8_t`.
- **ADR-420 (ring storage without PSRAM)**: unaffected.
- **TASK-4074**: the non-SAT part of the relative modulation range; Q-IM17 (SAT uses of `RelModLevel`) waits for Sergeant D.
