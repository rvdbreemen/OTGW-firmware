---
id: "ADR-101"
title: "Pause the firmware's own PR= queries while a client is connected to port 25238 (amends ADR-037 and ADR-058)"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: null
documents_shipped: true
verified_in:
  - "tests/test_pr_polling_stream_guard.py"
  - "tests/test_pic_settings_on_request.py"
supersedes: []
superseded_by: null
related:
  - "ADR-037"
  - "ADR-058"
  - "ADR-059"
  - "ADR-100"
topics:
  - "port-25238"
  - "pic-polling"
  - "gateway-mode"
aliases:
  - "PR=M polling paused"
  - "unsolicited PR answers"
  - "pyotgw retries"
components:
  - "Own PR= queries of the firmware to the PIC"
symbols:
  - "otgwStreamClientHoldsPIC"
  - "requestPICsettingsReadout"
context_scope: "selective"
format: "madr"
---

<!-- markdownlint-disable MD025 -->

# ADR-101 Pause the firmware's own PR= queries while a client is connected to port 25238 (amends ADR-037 and ADR-058)

## Status

Accepted, 2026-12-25.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (lane-1x)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive, 2026-12-25 about 09:36, passed on by The Boss: 'Ja, na de architect (Recommended)'; otgw-architect read e411c54d3 and advised to accept"
    changed_via: adr-kit lifecycle
```

## Context and Problem Statement

The firmware asks the PIC (the microcontroller on the gateway board) for its state
with `PR=` commands: the gateway mode (`PR=M`, at most once per 60 s, ADR-037), 15
settings in a cycle (ADR-058) and the optional PIC temperature sensor (`PR=E`,
every 3 minutes). Every answer also goes to the clients on port 25238 (ADR-095).

A client such as pyotgw matches each answer to the command it sent itself. An
answer it did not ask for makes it retry or time out (GH #715).

## Decision Drivers

* A client on port 25238 must see only answers to its own commands.
* The bridge must not hide or change bytes (ADR-095).
* Someone who opens the PIC page still wants current settings.

## Considered Options

* **Option A: pause the firmware's own queries while a client is connected.**
* **Option B: keep asking and hide those answers from the client.**
* **Option C: keep asking and showing them** (as in 1.7.11).

## Decision Outcome

Chosen option: **Option A**, because it needs no filter in the serial bridge.
Robert chose it on 2026-12-18 at 20:17 UTC: "3. Alleen pauzeren en hele regels
laten vallen in 1.7.12", and moved it to 1.8.0 at 20:26 UTC ("Ik wil alles in
1.8.0"). On 2026-12-23 he added the readout on request: "Reparatie nu, rest later
(Recommended)".

This amends ADR-037 and ADR-058:

1. While at least one client is connected to port 25238, the firmware sends no
   `PR=` query by itself, except as in point 2. The polling starts again when the last client leaves.
2. Two queries are still sent: `PR=M` while the gateway mode is not known yet, and
   `PR=A` every 60 seconds while the PIC itself is unknown. The second one is the
   only automatic way back after a failed probe at boot.
3. A readout that somebody asks for (the PIC page or
   `GET /api/v2/pic/settings`) does run, at most once per 5 minutes while a client
   is connected, because an open page repeats that request every 3 seconds.
4. Answers to the client's own `PR=` queries still update the state of the
   firmware.

### Confirmation

`tests/test_pr_polling_stream_guard.py` and
`tests/test_pic_settings_on_request.py` fail on the old source and pass on the
new one. A simulation with a bare ESP8266 and a script that plays the PIC gave no
`PR=` command in 3 minutes with a client connected, and all 15 settings in about
90 seconds after one request. A test with a real PIC had not been done when this
ADR was written.

## Decision Contract

### Must

* Check `otgwStreamClientHoldsPIC()` before every automatic `PR=` query, except the
  two under Exceptions.
* Keep the limit of one readout per 5 minutes while a client is connected.

### Must Not

* Add an automatic `PR=` query without that check.

### Exceptions

* `PR=M` as long as the gateway mode is unknown.
* `PR=A` as long as the PIC is unknown.
* A readout on request.

### Verification

* The two tests above and the Enforcement block below.

## Consequences

### Positive

* A client normally sees only answers to its own commands.
* No filter is needed in the byte stream.

### Negative

* While a client is connected, a change of the gateway mode can go unnoticed, and
  the PIC settings and the PIC temperature are not refreshed by themselves. With a
  client that is always connected, such as the Home Assistant integration, this
  lasts as long as the connection.
* After a command that changes a PIC setting (`GW=`, `SB=` and the others in the
  list at `src/OTGW-firmware/OTGW-Core.ino:3228`), the new readout waits until the
  client has left. REST and MQTT keep the old value until then, or until somebody
  asks for a readout.
* During a readout on request, about 45 to 90 seconds, the client can see answers
  it did not ask for. Hiding them is TASK-3794, after 1.8.0.

## Pros and Cons of the Options

### Option A

* Good, because it is a check in three places.
* Bad, because the state of the PIC can become old.

### Option B

* Good, because the state stays current.
* Bad, because the bridge must then know which answer belongs to whom, and hide
  bytes against ADR-095.

### Option C

* Good, because nothing changes.
* Bad, because the fault of GH #715 stays.

## Open Questions

None.

## Related Decisions

* ADR-037: gateway mode detection by polling. Amended.
* ADR-058: `PR=` queries through the command queue. Amended: the queue is kept,
  the automatic queries are paused.
* ADR-059: the queue pauses for 2 seconds after a client command. Not changed.
* ADR-095 and ADR-100: the byte stream to the client.

## References

* TASK-3444, TASK-3794, GH #715.
* `src/OTGW-firmware/OTGW-Core.ino:606` (`otgwStreamClientHoldsPIC`), `:632`,
  `:679` (`requestPICsettingsReadout`), `:734` and `:786`.
* `src/OTGW-firmware/restAPI.ino:1518`; `src/OTGW-firmware/OTGW-firmware.ino:335`
  (`PR=A`).

## Enforcement

```json
{
  "forbid_pattern": [],
  "forbid_import": [],
  "require_pattern": [
    {
      "pattern": "otgwStreamClientHoldsPIC",
      "path_glob": "src/OTGW-firmware/OTGW-Core.ino",
      "message": "Automatic PR= queries wait while a port 25238 client is connected (ADR-101)."
    }
  ],
  "llm_judge": false,
  "llm_judge_reason": "The named symbol is the whole gate; the semantic pass is off in this project (docs/adr/.adr-kit.json)."
}
```
