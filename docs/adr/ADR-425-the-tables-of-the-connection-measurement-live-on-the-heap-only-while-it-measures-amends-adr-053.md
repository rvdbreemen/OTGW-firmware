---
id: "ADR-425"
title: "The tables of the connection measurement live on the heap only while it measures (amends ADR-053)"
status: "Accepted"
date: "2026-12-27"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-053"
format: "canonical"
topics: ["internal memory", "MQTT connection", "diagnostics", "heap"]
aliases: ["connection measurement on the heap", "connect probe tables"]
components: ["src/OTGW-firmware/MQTTstuff.ino", "src/OTGW-firmware/restAPI.ino"]
symbols: ["sConnProbe", "sConnTrace", "g_restRows"]
context_scope: "selective"
---

<!-- markdownlint-disable MD025 -->

# ADR-425 The tables of the connection measurement live on the heap only while it measures (amends ADR-053)

## Status

Accepted, 2026-12-27.

## Status History

```yaml
status_history:
  - date: 2026-12-27
    status: Proposed
    changed_by: "Agent: Claude (otgw-heap)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-27
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert accepted it, interactive in the coordinator session on 2026-12-27 at 11:22 (2026-12-27T10:22:36Z): 'Accepteren (Recommended)'. The question named both parts, the tables of the connection measurement and, in test builds, the table of the REST requests, and the 984 B that is measured in the build and not yet on a unit. Robert is told when a measurement on a unit shows nothing. Robert has not read the text of this ADR"
    changed_via: adr-kit lifecycle
```

## Context

The firmware can measure what happens to the free memory while the MQTT connection is made. It keeps 32 records of single calls (`sConnProbe`) and 16 records of new low points (`sConnTrace`) in `src/OTGW-firmware/MQTTstuff.ino`. It measures at the first MQTT connection after a start, and for a few seconds each time after SAT takes over the control. Together the tables take 992 B of internal memory all the time, also when nothing is measured. On the ESP32-S3 that memory comes straight out of what the web page and MQTT can use.

ADR-053 says that large buffers of a feature are static, so that a feature cannot fail or break up the memory while it runs. ADR-421 made one exception, for the line buffer of the replay, and allows no other buffer to use it.

Robert chose on 2026-12-27, interactively in the session of The Boss at 09:30: "Ja, in RC5 (Recommended)". The option said: a commit of its own that can be taken out, the same output, and he accepts the ADR later. When he does not accept it, the commit goes out.

## Decision

The two tables of the connection measurement are allocated on the heap when a measurement starts and freed after its result is printed.

**Decision Maker:** Robert van den Breemen chose the change (quote above). The shape is a proposal of Agent: Claude (otgw-heap).

1. Each table is taken once per measurement, not per record, and keeps its size.
2. The table of the calls is taken before the first reading of the free memory, so the measurement does not count its own table as a loss.
3. When there is no memory for a table, the measurement runs on, counts the calls and prints its end line without records.

This adds an exception to ADR-053 for these two tables.

**A separate point, not part of the choice quoted above: the table of the REST requests.** `g_restRows` in `src/OTGW-firmware/restAPI.ino` counts requests per address, in test builds only. Since beta.1021 (TASK-3755, the other part of the same task) it is made at the first question for it and never freed. Robert asked for TASK-3755 on 2026-12-27 at 09:15 ("En taak 3755"), but nobody put this exception to ADR-053 to him as a question. By accepting this record he accepts it as well. When he does not, the table becomes static again, 224 B, without the rest of beta.1021 changing.

**Gain:** 984 B of internal memory on every board while nothing is measured, measured on the builds of beta.1023 and beta.1025. The firmware file grows by 96 B.

## Decision Contract

### Must

- Check the pointer at every place that reads or writes a record.
- The two tables of the connection measurement: free each one only after the last line of its result is printed, and set the pointer to null and the count to 0.
- The table of the REST requests: make it once, never free it, and only in test builds.

### Must Not

- Allocate per record.
- Use these exceptions for another buffer.

### Exceptions

- None.

### Verification

- `tests/test_mqtt_connect_probe.py`: one block during a measurement, none before and after; the measurement ends as usual without memory; the printed lines are the same as before.
- `tests/test_rest_gate_diag.py`: the table of the REST requests exists only after the first question for it.

## Alternatives Considered

- **A. Keep the tables static.** This is ADR-053 as it stands. Rejected: 992 B is gone all the time for something that runs only while a connection is made.
- **B. Leave the measurement out of the firmware.** The largest gain. Rejected: these lines were used to find the memory dips at a new MQTT connection.
- **C. Smaller tables.** Rejected: the printed result would change.

## Consequences

**Benefits**

- 984 B more free internal memory while nothing is measured.

**Trade-offs**

- During a measurement the free memory is up to about 1 kB lower than without it, at a moment when memory is short. Before, that memory was gone all the time, so the lowest point does not get worse.
- With very little memory a measurement has no records.

**Risks and mitigations**

- *Risk*: a record is written after the table is freed. *Mitigation*: the pointer is checked at each write, and a test counts the blocks.
- *Risk*: the blocks break up the free memory. *Mitigation*: there are two, they are small, and both go back within the same measurement.

## Related Decisions

- **ADR-053 (static buffers for features)**: this adds an exception.
- **ADR-421 (the line buffer of the replay)**: the same reasoning for another buffer.

## References

- TASK-3755, criterion 5. `src/OTGW-firmware/MQTTstuff.ino`, `src/OTGW-firmware/restAPI.ino`.
