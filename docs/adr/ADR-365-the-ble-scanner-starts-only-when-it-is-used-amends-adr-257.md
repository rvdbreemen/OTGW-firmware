---
id: "ADR-365"
title: "The BLE scanner starts only when it is used (amends ADR-257)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-092"
  - "ADR-257"
  - "ADR-395"
topics:
  - "ble"
  - "heap"
  - "psram"
aliases:
  - "start BLE on use"
  - "bleNeeded"
components:
  - "BLE scanner activation gate (SATble)"
symbols:
  - "bleNeeded"
  - "satBLEInit"
  - "satBLELoop"
  - "satBLERescanRequest"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-365 The BLE scanner starts only when it is used (amends ADR-257)

## Status

Accepted, 2026-12-23.

Guideline-level per ADR-080: guarded by a host test on the real source, no `evaluate.py` gate (`binding: false`).

**Decision Maker:** User: Robert van den Breemen. Robert accepted this ADR on 2026-12-23, interactive, 19:29, in the coordinator session: "Ja, accepteren (Recommended)", for 2.0.0 and with a clear line in the release notes. The question was put to Robert by the coordinator, who passed on the answer word for word. Robert ordered the work on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit." The technical design is a proposal by Agent: Claude (otgw-heap).

## Status History

```yaml
status_history:
  - date: 2026-12-22
    status: Proposed
    changed_by: "Agent: Claude (heap lane)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive, 19:29 on 2026-12-23, in the coordinator session, passed on by the coordinator: \"Ja, accepteren (Recommended)\". In 2.0.0, with a clear line in the release notes. The question as sent to the coordinator named about 48 kB (measured as BLE on against off, not on this change) and what the user notices."
    changed_via: adr-kit lifecycle
```

## Context

BLE (Bluetooth Low Energy) reads wireless room sensors for SAT (Smart Autotune Thermostat, the heating control in this firmware). Since TASK-975 it is on by default on boards with PSRAM (extra memory on the module), so the scanner also runs in homes without a BLE sensor. The NimBLE stack lives in internal memory, also on a board with PSRAM. Two reboot comparisons, each on one image, give its cost:

| Unit | Build | Free internal heap, BLE on | BLE off | Largest block, on and off |
|---|---|---|---|---|
| bench .63, medians of 3 boots per arm | beta.706+b190fb2 | 19,952 B | 68,400 B | 7,924 B and 31,732 B |
| bench .63, one boot per arm | beta.453+564ac47 | 32,232 B | 78,496 B | 23,540 B and 36,852 B |

So BLE takes 46 to 48 kB, more than half of the free internal heap of such a board. On beta.706 the lowest free heap of a boot was 8,756 to 14,676 B with BLE on and 59,684 to 61,220 B with BLE off. This is the effect of BLE itself (switch on against off); this change has not been measured yet. No code calls `NimBLEDevice::deinit()`, so switching BLE off frees the memory only after a restart.

ADR-257 says in its contract: must not "Change BLE behaviour or defaults on boards with PSRAM". This decision changes that behaviour and therefore needs its own record.

## Decision

On a board with PSRAM the BLE scanner starts only when BLE is enabled and there is a reason to scan: the user chose a sensor, or started a search since the last restart.

1. "Chose a sensor" means one of: a selected sensor (`SATblemac`), a BLE address on a SAT area, or a roster sensor with a name or a bind key. A roster entry alone does not count, because the scan fills the roster by itself with any sensor nearby.
2. **Rescan** in the web UI and `POST /api/v2/sat/ble/rescan` start the scanner. It then runs until the next restart.
3. A start after boot needs at least 60,000 B of free internal heap: the measured cost plus about 11 kB. Below that the firmware logs the figure and tries again after 60 s. When NimBLE itself fails to start there is no second try before a restart, because it leaves the controller half started. The floor is needed because `NimBLEDevice::init()` (NimBLE-Arduino 2.5.1) ignores a failed port start and then waits for the host without a time limit.
4. `SATbleenable` keeps its default (on), its stored value and its refusal without PSRAM (ADR-257).
5. `GET /api/v2/sat/ble/discovery` reports `scanning` (it runs or not) and `scan_state` (why): `off`, `idle`, `starting`, `running`, `low_memory` or `failed`. `rescan` answers before the start is tried, so the web UI shows the user this state and never "scanning" for a search that does not run. Switching BLE off does not stop a running scanner: `scan_state` is then `off` while `scanning` stays true until the restart.

## Decision Contract

### Must

- Start the scanner at boot when BLE is allowed and a sensor was chosen as in point 1.
- Check the heap floor before every start after boot.

### Must Not

- Start the scanner because of a roster entry the user never named, selected or gave a key.
- Stop a running scanner to win memory: nothing is freed before a restart.
- Weaken ADR-257 on boards without PSRAM.

### Exceptions

- None.

### Verification

- `tests/test_ble_only_when_used.py` compiles the real `bleNeeded()` and the start path.
- Bench on .63, three boots per arm: free heap at least 40,000 B higher without a chosen sensor and a largest block of at least 20,480 B; a chosen sensor is read after a restart; Rescan on a running unit finds a sensor.
- That unit has a pinned sensor, so as it stands it gains nothing. For the run the pin, the BLE addresses on areas and the sensor names and keys are cleared, and put back afterwards.
- The same unit with a browser open and remote telemetry on, at least 10 minutes after boot: free heap and largest block before Rescan, `scan_state` and both figures after it. This shows whether the 60,000 B floor leaves room for a start in normal use; on beta.706 with BLE off it had 68,356 to 68,816 B free after 9 minutes, and the lowest values since boot were 59,684, 60,732 and 61,220 B.

## Alternatives Considered

### Alternative A: switch the default of `SATbleenable` to off

A stored setting wins over a default, so existing units would gain nothing, and a new user would have to find the switch before a search shows anything. Rejected.

### Alternative B: stop and restart the stack when needed (`NimBLEDevice::deinit()`)

Would also free memory without a restart. The firmware has never run a deinit, and a second start needs the same large blocks from a heap that is fragmented by then. More risk for the rare case. Not chosen now.

### Alternative C: move the BLE host memory to PSRAM

Not measured. It needs a build option of the prebuilt Bluetooth libraries or a hybrid build, and the controller part must stay in internal RAM. Not chosen for 2.0.0.

### Alternative D: do nothing

Units without a BLE sensor keep paying about 48 kB for a function they do not use. Rejected.

## Consequences

**Benefits**

- About 48 kB more free internal heap on boards with PSRAM without a chosen BLE sensor (BLE on against off on beta.706; not yet measured on this change).

**Trade-offs**

- Switching BLE on no longer starts the scanner by itself: the user also presses Rescan or has a chosen sensor.
- The margin above the floor is small (about 8 kB on bench .63). A busy unit can refuse the start; it then reports `low_memory` and tries again every 60 s. A restart with a chosen sensor starts BLE without the floor, as today.
- After a restart the roster of a unit without a chosen sensor stays as it was saved until the user presses Rescan.
- Home Assistant's BLE sensor count reports 0 on such a unit, where it counted any fresh sensor nearby.
- The card "new BLE sensor discovered" in the web UI appears only after Rescan.
- A unit that does use a BLE sensor gains nothing.
- The change is visible to users, so the release notes of 2.0.0 name it: new BLE sensors appear only after Rescan.

**Risks and mitigations**

- *Risk*: a late start on a fragmented heap hangs in the NimBLE start. *Mitigation*: the floor of point 3, and the bench run on a unit that has been up for a while. The floor looks at the total and not at the largest block, so this risk is reduced and not removed.
- *Risk*: a user with a sensor that was never named, selected or placed misses it. *Mitigation*: such a sensor does not drive SAT today either; Rescan shows it again.

## Related Decisions

- ADR-257 (no BLE without PSRAM): amended. Its "Must Not change BLE behaviour or defaults on boards with PSRAM" no longer covers when the scanner starts; everything else stays.
- ADR-092 (NimBLE as the BLE stack): unchanged.

## References

- `src/OTGW-firmware/SATble.ino`: `bleNeeded()`, `satBLEInit()`, `satBLERescanRequest()`, `satBLELoop()`.
- Bench run of 2026-12-22: build ledger `OTGW-field-data/_builds/2.0.0-beta.706+b190fb2.md`, raw data `bench-63/b706_heaplane_20261222/`.
- Bench data TASK-3104, `OTGW-field-data/bench-63/2026-11-26_rest-study/ble_ab/RESULT_ble_ab.txt`.
- NimBLE-Arduino 2.5.1, `NimBLEDevice::init()`.
