# DIYLESS field test protocol (TASK-3526, ADR-357 Verification)

For the contributor's rig: DIYLESS OpenTherm shields on a LOLIN S3 Mini, running
the esp32-combo image with the setting **Hardware board = DIYLESS shields on
LOLIN S3 Mini** (`boardmode` 4). It produces the evidence ADR-357 asks for: a
boot capture that settles Decision 7 (does the board mode have to move to NVS?)
and a 24 h soak without OpenTherm bus loss.

Not in scope: the LOLIN S3 Mini **Pro** (other D1/D2/D7 GPIOs, ADR-357
Consequences), and gateway mode with a real thermostat on the Slave shield
unless the rig already runs that way (ADR-357 Open Question 4).

## 1. Preconditions

1. Firmware 2.0.0-beta.653 or later from branch `claude/modest-ramanujan-njefug`
   (PR 721), or from `dev` once that PR has landed. Firmware and filesystem
   both flashed.
2. Shields: Master shield on D1/D2 (out D1 = GPIO36, in D2 = GPIO35), Slave
   shield on D6/D7 (in D6 = GPIO13, out D7 = GPIO11), as in PR 716.
3. `GET /api/v2/device/info` shows `module_kind` = `flash-psram` and
   `chip_model` = `ESP32-S3FH4R2` (a LOLIN S3 Mini). Any other value: stop and
   report it; boardmode 4 falls back to auto-detect on any other module
   (`isDiylessModulePossible()`, `src/OTGW-firmware/OTGW-firmware.h`).
4. Settings > System > Hardware board = "DIYLESS shields on LOLIN S3 Mini",
   saved, then a reboot.
5. Telnet (port 23) shows after the reboot:
   `OT-direct: pin map diyless-s3mini (master in 35 out 36, slave in 13 out 11)`.
   Save that log line with its timestamp.

## 2. Boot capture (Decision 7)

### What the firmware does on these pins before OpenTherm starts

Read from the code at beta.653, in time order. The capture checks this and shows
what the boiler and the thermostat make of it.

| # | Step | Pins touched | Source |
|---|------|--------------|--------|
| 1 | Reset: the GPIOs are inputs, nothing drives the shields | all | ESP32-S3 reset state |
| 2 | Probe for a LOLIN S3 Mini Pro IMU: two zero-length I2C address probes (0x6A, 0x6B), NACKed on this rig | SCL = GPIO11 (**D7, Slave out, thermostat side**), SDA = GPIO12 | `OTGW-firmware.ino:227`, called at `:304` |
| 3 | Settings not read yet, so I2C goes to the Classic pins; the 0x26 watchdog disarm and its status read, both NACKed | SCL = GPIO36 (**D1, Master out, boiler side**), SDA = GPIO35 (D2, Master in) | `OTGW-firmware.ino:316-318`, `OTGW-Core.ino:1708`, `:1717` |
| 4 | Settings read (`boardmode` 4); I2C moves off the OT pins (the DIYLESS profile has no I2C pins, so `Wire.begin(-1,-1)` takes the esp32s3 variant default 8/9) | GPIO8/9 | `OTGW-firmware.ino:379`, `boards.h` DIYLESS row |
| 5 | WiFi connects; with no known network the config portal blocks here for up to 240 s | none on the OT pins | `OTGW-firmware.ino:403` |
| 6 | Board mode 4 branch: PIC probe on UART0 (no PIC on this rig), then `initOTDirect()` | UART0 43/44, GPIO12 | `OTGW-firmware.ino:421-443` |
| 7 | `OpenTherm::begin()` sets the idle level on the out pins and waits 1 s | D1, D7 | `OpenTherm.cpp:125`, `:191-195` |
| 8 | First request frame to the boiler | D1 | |

Two consequences for the capture:

- The I2C bursts of steps 2 and 3 are short (one address byte at 100 kHz is
  about 0.1 ms), but they put clock pulses on the two **out** lines, D7 and D1.
- From step 1 to step 7 nobody drives D1 or D7. That window includes the WiFi
  connect (step 5), so it lasts seconds, and up to 240 s when the portal opens.
  On an OTGW32 the bypass relay connects thermostat and boiler during that
  time; a DIYLESS stack has no relay. The OpenTherm specification v4.2, §3.5
  ("Special Installation Short-Circuit Feature"), says a boiler may treat a
  low-voltage line with no valid frame for at least 5 s as a heat demand
  (`docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md`,
  section 3.5). What the boiler sees in this window depends on the Master
  shield's input with D1 floating; that is not known from the code, so the
  capture measures it.

That is why this protocol records **until the first complete OT frame**, not
only the first 2 s that ADR-357 Verification names.

### Set-up

- Logic analyser, at least 1 MS/s (to resolve the 100 kHz I2C clock), 6
  channels if available:

  | Channel | Signal |
  |---------|--------|
  | CH0 | D1 = GPIO36, Master out (to the boiler shield) |
  | CH1 | D2 = GPIO35, Master in |
  | CH2 | D7 = GPIO11, Slave out (to the thermostat shield) |
  | CH3 | D6 = GPIO13, Slave in |
  | CH4 | EN (reset) or 3V3, as trigger |
  | CH5 | optional: GPIO12 |

- Trigger on the rising edge of EN (or 3V3). Record at least 30 s; for case C
  below record until the first OT frame.
- Keep the telnet log running in parallel (it shows when WiFi is up and when
  OT-Direct starts).
- Watch the boiler display during each boot: a burner start, a heat demand
  symbol or a fault code in the window is the main thing to note. Note the
  thermostat display too (communication error or not).

### Cases

| Case | How | Why |
|------|-----|-----|
| A | Power on (unplug USB/power, wait 10 s, plug in) | Cold reset state of the pins |
| B | Software reboot (the reboot button in the web UI, or `/ReBoot`) | The normal update and restart path |
| C | Reboot with the WiFi access point switched off for 60 s, then on again | A long window between reset and OpenTherm start |

Run each case twice. Case C deliberately makes the window long; do it while
heating is allowed to run, and switch the access point back on after 60 s.

### What to report per run

- The capture file (`.sal`, `.sr` or `.csv`) and a screenshot of the first
  second and of the window up to the first OT frame.
- Time from EN high to the first edge on D1, to the first I2C burst on D1 and
  on D7, and to the first complete OT frame on D1.
- The level of D1 and D7 between the I2C bursts and `initOTDirect()` (high,
  low or floating).
- What the boiler and the thermostat did in that window.

### How Decision 7 is judged

- **No reaction** from boiler and thermostat in all runs (no burner start, no
  fault code, no communication error beyond what a normal thermostat restart
  shows): Decision 7 stays as it is; the board mode stays in settings.
- **A reaction** to the I2C bursts (steps 2 and 3): the board mode moves to NVS
  so the firmware can skip those probes on a DIYLESS board (ADR-357 Decision 7).
- **A reaction** to the long undriven window (steps 1-7, mostly WiFi): moving
  the board mode to NVS alone does not fix that, because OpenTherm starts after
  WiFi. That needs a separate decision (for example drive the out pins to idle,
  or start OT-Direct before WiFi, on a DIYLESS board); report it, do not fix it
  in this task.

## 3. 24 h soak

Run after the boot capture, on the same build, in normal heating use.

- Poll `GET /api/v2/health` every 60 s and keep every response with its time,
  for example:

  ```bash
  while true; do printf '%s ' "$(date -u +%FT%TZ)"; curl -s --max-time 5 http://<gateway-ip>/api/v2/health; echo; sleep 60; done >> diyless-soak-health.jsonl
  ```

- Keep the telnet log for the whole run.
- Pass criteria:
  - `boilerconnected` true in at least 99 % of the samples, and `boiler_age_s`
    never above 5 s (a request about every second, OpenTherm v4.2 §4.3.1:
    1.15 s maximum between messages).
  - No reboot: `uptime` keeps rising and `bootcount` (device/info) does not
    change.
  - The status pixel on GPIO47 shows the normal status colours (a photo is
    enough).
  - If the Slave shield is in use: `thermostatconnected` true in at least 99 %
    of the samples.
- Report: the poll file, the telnet log, the sample count, the number of
  samples with `boilerconnected` false (with their times), and the uptime at
  the start and the end.

## 4. Where the evidence goes

The contributor sends the files (PR 716 or a link to a share). The coordinator
adds the results to the build ledger of the tested build
(`OTGW-field-data/_builds/<build>.md`): the boot capture as a `bench` line, the
24 h run as a `field` line (runs longer than 60 min are field rows, see
`docs/guides/agent-build-and-bench.md`, Build ledger). TASK-3526 AC #1 is ticked
from those lines.
