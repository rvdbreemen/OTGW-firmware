---
id: "ADR-402"
title: "Our own copy of the W5500 driver of ESP-IDF, so one wrong frame length cannot stop reception on the cable"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: "tests/test_w5500_rx_loop.py"
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-225"
  - "ADR-364"
  - "ADR-372"
  - "ADR-382"
  - "ADR-387"
topics:
  - "ethernet"
  - "w5500"
  - "esp-idf"
  - "build"
aliases:
  - "W5500 receive loop"
  - "invalid frame length"
  - "esp-eth-drivers issue 200"
components:
  - "W5500 driver copy (src/OTGW-firmware/esp_eth_mac_w5500.c and w5500.h)"
symbols:
  - "esp_eth_mac_new_w5500"
  - "emac_w5500_task"
  - "emac_w5500_reset_rx_buffer"
  - "packets_remain"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-402 Our own copy of the W5500 driver of ESP-IDF, so one wrong frame length cannot stop reception on the cable

## Status

Accepted, 2026-12-25.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive in the coordinator session, 2026-12-25 07:35 (2026-12-25T06:35:10Z), on the repair of the W5500 driver: 'In 2.0.0 vóór RC3 (Recommended)'. For the text itself: typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' They did not read this text; the coordinator asked for the acceptance on 2026-12-25 07:36."
    changed_via: adr-kit lifecycle
  - date: 2026-12-25
    status: Accepted
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Added what else differs in the newer driver: the check before sending, which the simulation does not cover. Found by otgw-dev. Decision unchanged."
    changed_via: "edit by otgw-architect"
```

## Context

The W5500 is the chip for the network cable on the OTGW32 (OpenTherm Gateway with an ESP32-S3). Its driver is part of ESP-IDF (the Espressif IoT Development Framework). Our Arduino core brings it as a finished library, `libesp_eth.a`, built from commit 9bb7aa84fe.

**The fault.** The chip writes the length in front of every received frame. When the driver reads a wrong length, it can keep reading the same spot, or jump to a wrong spot and read nonsense as the next length. Its receive task then goes round without a pause, at priority 15.

**The repair of Espressif.** Commit b37764cd1a of 2026-07-10 refuses a length outside 60 to 1522 bytes and then skips everything that waits in the chip. It is in ESP-IDF v5.5.6 and not in v5.5.5. The first Arduino core with it is 3.3.13; we build on 3.3.5.

**What that repair misses.** When the chip is reset between two frames of one burst, nothing waits any more and nobody clears `packets_remain`. The task then goes round until the next frame comes. This is issue 200 of espressif/esp-eth-drivers, still open on 2026-12-25. Our own chip reset (ADR-372) can cause exactly this.

**Shown in a simulation.** `tests/test_w5500_rx_loop.py` runs the real driver source against a simulated chip, with 28 cases of a wrong length:

| Driver | Loop | Stands still | Goes on | Chip reset between two frames |
|---|---|---|---|---|
| In our core now | 19 | 2 | 7 | Loop |
| ESP-IDF v5.5.6 | 0 | 0 | 28 | Loop |
| v5.5.6 plus one line | 0 | 0 | 28 | Goes on |

**What our firmware does during such a loop (from reading).** ADR-372 does not touch the chip while the driver task uses more than 50 % of a core. So no chip reset starts.

- On core 1 the loop task gets no time, and the watchdog restarts the gateway after 30 s.
- On core 0 the check of the wire (ADR-364) ends after about 8 minutes in the stored WiFi or a restart.

**Not known.**

- Whether this fault causes any hang. Nothing shows it. On core 1 such a loop ends in a restart, and on core 0 ADR-364 can end it, so a gateway that stays silent for good does not fit well. Sending does not go through the receive task either.
- How often a wrong length happens on our board.
- What the real chip reports after a read pointer that went too far. The simulation holds a model of it.

## Decision

The firmware carries its own copy of the W5500 driver file of ESP-IDF v5.5.6, with one extra line that clears `packets_remain` at the start of every pass.

**Decision Maker:** Robert van den Breemen, interactive in the coordinator session, 2026-12-25 07:35 (2026-12-25T06:35:10Z). The question said that one packet with an impossible length can stop reception. The answer: "In 2.0.0 vóór RC3 (Recommended)" (in 2.0.0, before the third release candidate). The way of doing it, below, is a choice by Agent: Claude (otgw-architect).

**No proof on hardware before a user runs it.** Our test bench has no OTGW32 with a network cable. Robert, in the same dialog, to the question whether one can get a cable: "Nee". So the simulation is the only proof before the release. The first proof on a real chip comes from a tester who uses a cable. Until then nobody may say that this repairs a hang in the field.

**The newer driver also sends differently.** Before it sends, it now checks two bits of the chip: the wire has a link, and the chip is not in reset. The old code meant to check both, but in practice looked only at the link. The simulation covers only receiving. So a tester should also send a lot over the cable, for example download a large file from the gateway.

It works as in ADR-225, which does the same for `esp_ipc.c`:

- `src/OTGW-firmware/esp_eth_mac_w5500.c` is the copy. `w5500.h`, the private header of the driver, stands next to it unchanged.
- Our file defines `esp_eth_mac_new_w5500`, the only global symbol of that file in the library. The linker then does not take the file from `libesp_eth.a`.
- Our changes stand between `OTGW-PATCH-BEGIN` and `OTGW-PATCH-END`: a comment with the build stop below, and the one line.

**Licence.** Both files are Apache-2.0, copyright Espressif Systems (Shanghai) CO LTD. Their headers stay in place, and the marked block says what we changed.

**How we notice that the copy can go.** The build stops with an `#error` as soon as the core brings another version of ESP-IDF. That text says what to check:

1. Does the driver of the new core refuse wrong lengths? From v5.5.6 it does.
2. Does it also clear `packets_remain` at every pass, or is issue 200 solved in another way? The test answers this: put the new upstream file in the fixtures and run it.

Two times yes: remove the copy, the header, and this gate. Otherwise copy the new file and keep the line. A core with the same version number but a new library shows in the test: it looks for the text of the repair in `libesp_eth.a`.

## Decision Contract

### Must

- Keep the copy equal to upstream outside the marked lines. The gate compares the hash.
- Keep the header with the licence in both files.
- Show in the linker map of the first build that `esp_eth_mac_w5500.c.obj` no longer comes from `libesp_eth.a`.
- Move the copy and `w5500.h` from `tests/fixtures/w5500_driver/` to `src/OTGW-firmware/` in the commit that starts to use them, so that there is one copy.

### Must Not

- Add other changes to the copy. A new need gets its own decision.
- Remove the 50 % rule of ADR-372 because of this. It still protects the loop task, see below.

### Exceptions

- None.

### Verification

- `tests/test_w5500_rx_loop.py`: red on the driver of our core, green on the copy. Run on 2026-12-25 with the Microsoft compiler. With the old driver in place of the copy it fails, and also when only our line is left out.
- The copy compiles against the headers of our core. Only this one file was compiled, not the firmware.
- Still to do on our own bench, without a cable: the gateway starts, and WiFi, the web page and MQTT (Message Queuing Telemetry Transport) work as before.
- Still to do by a tester with a cable, with a public beta: web page, MQTT and an update over the cable; cable out and in.
- Not planned, because it needs a cable on our bench: the chip reset of ADR-372 with this driver, and a bench-only image that reads one wrong length on command, with the old and the new driver.

## Can the 50 % rule still block the chip reset?

Yes, but no longer without an end, as far as reading and the simulation show. What is left:

| Cause | How long | Effect |
|---|---|---|
| Real traffic that takes more than half a core, for example a flood of broadcasts | As long as the traffic | No register check and no chip reset in that time. The read pointer moves, so the wire is not silent. |
| Noise on the SPI bus (the lines to the chip): the driver reads the received size twice until both are equal | Until two reads agree | Short, unless every read differs |
| A chip that answers only ones | The task tries again about once per second and sleeps between tries | Not busy, so the check of the registers can start a reset. In v5.5.6 without our line the task keeps going round here too, but asleep most of the time. |

The rule has a second half: a driver task that has not run for 5 s also blocks the reset. That is a task that waits for the SPI lock or gets no time, not a loop. This decision does not change it.

So the rule stays as it is. If a gateway with a cable shows that the task stays busy with the new driver, that is a new finding.

## Alternatives Considered

### A. A newer Arduino core

Rejected for 2.0.0. Core 3.3.13 has the repair, but it also changes WiFi, Bluetooth and the network code, and the line for issue 200 is still missing.

### B. A checked patch at build time (ADR-387)

Not possible. That way works for libraries that we build from source. This driver comes as a finished library.

### C. Recognise the loop in our own SPI read function

Rejected. It would guess from outside what the driver does, and is harder to understand and to test than the repair itself.

### D. Copy v5.5.6 without the extra line

Rejected. Our own chip reset can then start the loop that is left.

### E. Do nothing

The checks of ADR-364 and ADR-372 and the watchdog then limit the damage to about 30 s with a restart, or about 8 minutes without network.

## Consequences

**Benefits**

- A wrong length costs the frames that wait at that moment, not the connection.
- The repair is testable on a laptop.

**Trade-offs**

- The file is 340 bytes larger than the one it replaces (12949 against 12609, compiled alone with the same options). The real difference in the image has to come from a build. No static memory.
- We keep a file of about 1050 lines that is not ours, until the core has the repair.
- After a wrong length, good frames that wait in the chip at that moment are thrown away too. The senders repeat what matters.

**Risks and mitigations**

- *Risk:* the driver of v5.5.6 behaves differently on our older core in a way that the simulation does not show. *Mitigation:* none on a real chip before the release, see Decision. A tester with a cable gets it in a public beta first. A gateway with a stored WiFi network can still go on over WiFi (ADR-364).
- *Risk:* a wrong length between 60 and 1522 passes the check. *Mitigation:* one wrong frame can reach the network stack; the next wrong length is then caught (900 in the test).
- *Risk:* the copy stays after it is no longer needed. *Mitigation:* the build stop and the test above.

## Related Decisions

- ADR-225: the same way of replacing one file of a finished library.
- ADR-364, ADR-372, ADR-382: the check of the wire and the chip reset. Unchanged.
- ADR-387: patches of libraries, does not fit here.

## References

- `tests/test_w5500_rx_loop.py` and `tests/fixtures/w5500_driver/`.
- ESP-IDF commit b37764cd1a, `components/esp_eth/src/spi/w5500/esp_eth_mac_w5500.c`.
- https://github.com/espressif/esp-eth-drivers/issues/200
- `src/OTGW-firmware/LinkDeadRecord.h:109-116` (the 50 % rule) and `src/OTGW-firmware/networkStuff.ino:867`, lines of 85e6ff8d6.

## Enforcement

`tests/test_w5500_rx_loop.py` is the gate (ADR-080): it checks the copy against upstream, the build stop, and the behaviour on the simulated chip.
