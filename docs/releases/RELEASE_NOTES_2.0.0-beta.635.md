# OTGW-firmware v2.0.0-beta.635

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release. This build was soaked for one hour on one bench unit, and the same unit kept running, about three hours in total, with no restart, no crash log, MQTT connected and no dropped or evicted data counted. Two small observations from that time are listed under Known issues. Not tested: a soak beyond one hour, other operating systems (macOS, Windows), and a real customer unit. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This beta changes some SAT behaviour: what SAT does when the boiler flow temperature is missing, how a paused PWM resumes after a hand-back, and what happens when a boiler fault starts during a hand-back. See below.

## In short

- **What this is:** the beta after beta.629, built from commit 39dd86b. It adds a hand-back to the thermostat when the boiler flow temperature is missing, lets a paused PWM continue after an outside temperature hand-back, lets the frost guard act during the flow hand-back, ends a hand-back when the boiler reports a fault, fixes the SAT flame status, and drives one hardware output at boot on one board variant.
- **Who it is for:** anyone who runs the 2.0.0 betas on the OTGW Classic with an ESP32-S3 module.
- **How to update:** a unit that already runs beta.574 or newer updates through `/update` with the zip, as before. Save your settings first. Updating through `/update` with the flash zip keeps your settings. A USB flash that writes the filesystem resets every setting, and SAT is then off until you switch it on again, unless you save `settings.ini` first and use the `--migrate` step of the flash tool (`flash_otgw.bat --migrate --host <ip>`, or `flash_otgw.sh --migrate --host <ip>`).

## What changed since beta.629

Builds in this beta: beta.630 to beta.635 (previous public beta: beta.629).

### SAT

- **When the boiler flow temperature (MsgID 25) is Data-Invalid or has not been updated for 60 seconds, SAT hands the boiler back to the thermostat** (TASK-3036). It sends CS=0, CH=1 and MM=T once, then sends nothing until the flow temperature is fresh again. Before, SAT kept control with a flow value it could not trust. A unit that has not received any flow temperature since boot waits 360 seconds before this counts as missing. When the flow is back, SAT resumes in the mode it had: a paused PWM continues after its off time, and continuous resumes in continuous. A boiler fault wins over this hand-back. Every hand-back is counted and narrated; `flow_temp_missing` in `/api/v2/sat/status` and the retained MQTT topic `sat/flow_temp_missing` show it.
- **An outside temperature hand-back from PWM pauses PWM and resumes in PWM** (TASK-3312). Before, every hand-back ended PWM and SAT restarted in continuous. Now a hand-back from PWM pauses the cycle like a full heating-off, and the normal schedule decides when the outside temperature is back (off time, per-hour limit, 180 seconds minimum on). The OpenTherm loss hand-back, the restart hand-back and switching SAT off still end PWM.
- **The frost guard also acts during a flow hand-back when no thermostat is on the bus** (TASK-3336). In beta.629 it covered only the outside temperature hand-back. With the flow hand-back, nobody owned the control setpoint; now the guard acts as with SAT off.
- **A boiler fault that starts during a hand-back ends the hand-back, and the fault stop takes over** (TASK-3386). Before, a fault bit that appeared during a standing outside temperature or flow hand-back was not seen, and the boiler stayed handed back. Now SAT sends CS=10 and CH=0 while the fault bit is set. When the bit clears and the temperature is still missing, SAT hands the boiler back again. A fault that comes before a hand-back is unchanged.
- **The SAT flame status no longer reports "stuck off" at the start of nearly every PWM on phase** (TASK-3440). The five minutes without flame are now counted inside the current heat request, and a hot water draw ends the request. This is a diagnostic fix: the PWM schedule, the CS and MM output and the per-hour start limiter are unchanged.

### Hardware

- **One board variant now drives a hardware output at boot** (TASK-3450). The output is set once, high, at an OT-Direct start. It does nothing on the OTGW Classic. There is no setting and no web UI part. It is tested on the host; it has not been tried on real hardware with that output fitted.

### Everything else

- Plus internal changes (commit hooks, build ledger tooling, host tests, task notes). None of them needs an action from you.

## Breaking changes

- **SAT no longer keeps control when the boiler flow temperature is Data-Invalid or stale.** It hands the boiler back (see above). A unit whose boiler never answers MsgID 25 hands back after the 360 second wait at boot and stays handed back until the flow temperature is valid.
- None other known in this range.

## Known issues

- **The Follow thermostat row in Settings may show the old value until you reopen Settings.**
- Memory dips and web socket or MQTT keepalive trouble on a board without extra memory (PSRAM), and a web interface that can be unreachable for a while after a severe low-memory event, stay as in the earlier betas.
- A board without PSRAM can answer 503 for a moment when many requests arrive at once. The web page retries.
- The Dutch, German and Greek wording of new texts was written by hand and has not been reviewed by native speakers.
- In the one hour soak, free memory on the bench unit stepped down by about 1.8 kB once and then stayed flat. While the same unit kept running (about three hours in total), five brief uploads to the remote service failed, none of them in the last three quarters of an hour, and two of the five ended as HTTP 0 after about 20 seconds. Each one recovered, and the unit counted no dropped or evicted data. The cause of neither observation is known yet.
- While a boiler fault stands, SAT sends CS=10 and CH=0 and leaves the PWM state as it was. A fault stop does not pause PWM in this build.

## Not verified yet, in plain words

- **Soak:** one hour on one bench unit, and the same unit kept running, about three hours in total: no restart, no crash log, MQTT connected throughout, no dropped or evicted data counted. Two observations without a known cause: five brief upload failures that each recovered by themselves (none in the last three quarters of an hour; two of them HTTP 0 after about 20 seconds), and one step down of about 1.8 kB in free memory that then stayed flat. No soak beyond that.
- **Not tested:** other operating systems (macOS, Windows), a long-run soak, a real customer unit.
- **Three SAT behaviours have host tests but no hardware scenario run:** the flow hand-back, the frost guard during a hand-back, and the fault stop that ends a hand-back. The maintainer accepted that they run on testers' units first.
- **The hardware output at boot is untested on real hardware with that output fitted:** the pin level and the effect on the connected part are not verified.
- The boiler reaction to CS=10 with CH=0 during a fault is not verified on hardware.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.
