---
id: "ADR-370"
title: "A DIYLESS board gets no software restart and no web update until the cause of its restart hang is known (amends ADR-357)"
status: "Accepted"
date: "2026-12-22"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-387"
topics:
  - "software restart"
  - "web update"
  - "diyless board"
aliases:
  - "restart needs power cut"
  - "boardmode 4 restart hang"
components:
  - "restart rule of the DIYLESS board"
symbols:
  - "restartNeedsPowerCut"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-370 A DIYLESS board gets no software restart and no web update until the cause of its restart hang is known (amends ADR-357)

## Status

Accepted, 2026-12-22.

Guideline-level per ADR-080: guarded by host tests, no `evaluate.py` gate (`binding: false`).

**Decision Maker:** Robert decided the behaviour on 2026-12-22 (quoted below) and accepted this ADR the same day. The technical rules are choices by Agent: Claude (otgw-dev and otgw-architect).

## Status History

```yaml
status_history:
  - date: 2026-12-22
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-22
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 18:44 on 2026-12-22, in the coordinator session, relayed by the coordinator, to the question whether he accepts ADR-370: \"Ja, accepteren (Recommended)\"."
    changed_via: adr-kit lifecycle
```

## Context

A DIYLESS board is a LOLIN S3 Mini with OpenTherm shields, chosen by the user as board mode 4 (ADR-357). In every case that its reporter logged, a software restart left the board silent until the power was removed; after a power-on it always worked (GitHub #738, TASK-3650). During that silence the boiler can fire, because the OpenTherm (OT) line carries no messages. The cause is not known, and we have no such board.

The firmware restarts by itself in several cases: the nightly restart, a WiFi link that passes no traffic, and WiFi that does not reconnect. The user can start one from the web page, and every update over the network ends in one.

Robert chose on 2026-12-22 (question 11, interactive, 12:35, relayed by the coordinator): "A. Beveiligen, stable wacht niet (Recommended)". So the board is protected in 2.0.0, and the stable release does not wait for the cause.

This needs a decision record for two reasons. Until now a board profile decided pins and hardware functions; now it also decides whether the firmware may restart. And the REST interface gets a new field and new answers.

## Decision

A board that runs on, or is about to start on, the DIYLESS profile does not restart by software and is not updated over the network, until the cause of the hang is known and removed.

**1. One rule decides,** `restartNeedsPowerCut()`. It is true when:

- OpenTherm runs on the DIYLESS pins in this boot, also after the user picked another board; or
- board mode 4 is set, or stands in a `settings.ini` that was uploaded in this boot, and the module can be a DIYLESS board, and no PIC (the processor of a Classic gateway) answers.

The uploaded file counts because it only takes effect at the next start: the memory still holds the old mode, and the restart that applies the file is the one that hangs.

**2. What changes while the rule is true:**

| Path | Every other board | This board |
|---|---|---|
| Nightly restart | restarts | one log line, no restart |
| WiFi without traffic | reconnect, then restart, at most 3 | reconnect only, at most once per 15 minutes |
| WiFi does not reconnect | restarts | keeps trying |
| End of the first WiFi setup | restarts | goes on without a restart |
| `/ReBoot` | restarts | 409 with the text "remove the power for 10 seconds" |
| `/ResetWireless` | clears the WiFi, restarts | with `?powercut=1`: clears the WiFi, no restart; without it: 409, nothing changes |
| `GET /update` | upload page | a short page: update over USB |
| `POST /update` | writes, restarts | 409, before anything is written |
| `POST /safeboot` | hands over, restarts | 409, before the boot partition changes |

**3. The interface.** `/api/v2/device/info` gets the field `restart_needs_power_cut` (true or false). `ota_flash.py` reads it and stops before it sends anything. The web page and `flash_otgw` get the same in separate changes (lane/task-3709-ui and lane/ux-3394). The three belong in one release: without them the user sees a refusal but no instruction.

After an uploaded `settings.ini`, `POST /api/v2/settings` already answers 409 on every board. That stays; on this board the text says "remove the power for 10 seconds to apply it" instead of "reboot to apply it".

**4. One way to restart stays for tests:** `/ReBoot?force=1`, with the same login and origin check as `/ReBoot`. It is not in the web page or the manual.

**5. End of this rule.** When the cause is known and a fix is proven on a DIYLESS board, a new ADR removes the rule. A deeper reset and the power-on path are test ideas for later and not part of this decision.

## What this amends

- **ADR-357:** the DIYLESS profile now also decides whether the firmware may restart. Its pins, detection and identity do not change.
- **ADR-191 and ADR-134:** their update routes answer 409 on this board. On every other board they do not change.
- **ADR-258 and ADR-261:** on this board the check for a WiFi link without traffic acts as if the restart cap were reached. The rules that judge the link do not change.
- **ADR-056:** the protection of `/ReBoot` does not change; `force=1` gets the same protection.

## Decision Contract

### Must

- Ask `restartNeedsPowerCut()` before every planned software restart, and before a web update writes to flash or RTC (real-time clock) memory or unmounts the file system.
- Refuse an upload before the unit marks itself as flashing.
- Check `POST /update` again in its final handler, because a request without a file never reaches the upload handler.
- Let the user know what to do in every refusal: remove the power, or update over USB.
- Give the same behaviour as before on every other board.
- Keep a test that lists every caller of a restart function and goes red on a new one.

### Must Not

- Restart this board from a timer or a supervisor.
- Clear the WiFi settings for a page that did not tell the user about the power cut.
- Show the test restart in the web page or the manual.
- Lower the heat demand or change SAT (Smart Autotune Thermostat) behaviour under this ADR.

### Exceptions

- The board-mode fallback in `resolveHardwareMode()` still restarts. It only runs when the module cannot be a DIYLESS board.
- A crash, a watchdog reset or a brownout cannot be refused.
- Single files can still be uploaded through the file manager (`/upload`); that does not restart the unit. The user needs it to put `settings.ini` back.

### Verification

Host tests on the real code, red before the change and green after it (TASK-3709): one per path of the table; the rule for board modes 0 to 4, with and without a PIC, per module; the uploaded `settings.ini`; and the same runs on the OTGW32, the Classic S3 Mini and the S3 Mini Pro with equal results on the old and the new code.

Bench: .63 and .76 restart and update as before. The WiFi setup without a restart runs on .63 with the rule forced to true.

We have no DIYLESS board. The behaviour on the real board can only be shown by the reporter.

## Alternatives Considered

- **Wait for the cause and hold the stable release.** Not chosen by Robert. The release would depend on the time of one reporter.
- **Only a warning.** Rejected: a WiFi fault or the nightly restart can still leave the boiler firing with nobody there.
- **A deeper reset for this board.** Not chosen now: nobody has shown that it brings the board back. It needs a test build at the reporter.
- **The task watchdog earlier in the boot.** Rejected: its reset is again a software reset, so one hang can become an endless loop.
- **No restart on any board.** Rejected: on the other boards the restart is a working way back, and updates over WiFi need it.
- **A new setting for the user.** Rejected: the board choice already tells what is needed, and a wrong setting would bring the danger back.

## Consequences

**Positive:**

- The known triggers no longer start the hang, so the boiler does not fire because of them.
- OpenTherm and SAT go on when the WiFi is lost.

**Negative:**

- Updates need a USB cable, and the unit must be reachable for a power cut.
- The unit can stay off WiFi until somebody removes the power.
- A power cut skips the clean-up of a normal restart. Settings of the last few seconds, sensor labels and the hot water total can be lost. *Mitigation:* the text asks for 10 seconds of waiting after a change.
- A crash or a watchdog reset can still end in the hang. *Mitigation:* the warning stays.
- A DIYLESS board that was started in board mode 0 to 3 is not recognised, because it looks like a Classic with a dead PIC. A USB update of the web files clears the board choice and causes this. *Mitigation:* the page and the manual say "choose DIYLESS again first, then remove the power".
- The WiFi library restarts the unit itself for three pages of the setup portal that our menu does not show (`/restart`, `/erase`, `/u`).
- `flash_otgw` ends with a reset over USB. Nobody has checked that this board comes back from it.

## Open Questions

None.

## Related Decisions

- **ADR-357** (Accepted): amended as listed above.
- **ADR-134, ADR-191, ADR-258, ADR-261** (Accepted): one exception each, for this board only.
- **ADR-056** (Accepted): login and origin check of the admin routes.
- **ADR-211** (Accepted): the mark for the boot after a WiFi supervisor restart is not set on this board, because that restart does not happen.
- **ADR-364** (Accepted): its restart cannot happen here; a DIYLESS board has no Ethernet chip.

## References

- GitHub #738; TASK-3650 (analysis), TASK-3702, TASK-3709 (implementation).
- Read at commit 32e49e03f (lane/task-3709) on 2026-12-22; its host tests pass, no firmware build or bench run yet: `src/OTGW-firmware/OTGW-firmware.h` (`restartNeedsPowerCut()`), `FSexplorer.ino` (`reBootESP()`, `resetWirelessButton()`, `noteUploadedBoardMode()`), `networkStuff.ino` (`loopWifiPortal()`, `handleWifiProbeVerdict()`, `wifiDeadLinkFailedRetry()`), `OTGW-ModUpdateServer-esp32.h`, `restAPI.ino` (`sendDeviceInfoV2()`).
- All restarts before the change, at f3b0cc6f7: `OTGW-firmware.ino:322`, `:1090`; `networkStuff.ino:317`, `:877`, `:1102`; `FSexplorer.ino:893`; `OTGW-ModUpdateServer-esp32.h:552`, `:572`; `helperStuff.ino:880`.
- WiFiManager 2.0.17, `WiFiManager.cpp:651-659`, `:2352`, `:2387`, `:4012`.
