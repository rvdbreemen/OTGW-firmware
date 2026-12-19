# OTGW-firmware v2.0.0-beta.637

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release. This is a small beta: it changes what SAT does while the boiler reports a fault, and nothing else. Soak: this binary ran 60 minutes on one bench unit without a restart, a crash entry or a dropped web or MQTT connection. Not tested: the fault scenarios of this change on real hardware (they have host tests only, the maintainer waived the hardware run), a longer soak, other operating systems (macOS, Windows), and a real customer unit. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This beta changes one SAT behaviour, only while SAT is on and the boiler reports a fault (see below). For the other SAT changes, see the notes of beta.635.

## In short

- **What this is:** the beta after beta.636. It carries one firmware change, the fault stop of SAT (TASK-3386). Nothing else rides along.
- **Who it is for:** anyone who runs the 2.0.0 betas on the OTGW Classic with an ESP32-S3 module and has SAT switched on.
- **How to update:** a unit that already runs beta.574 or newer updates through `/update` with the zip, as before. Save your settings first. Updating through `/update` with the flash zip keeps your settings. A USB flash that writes the filesystem resets every setting, and SAT is then off until you switch it on again, unless you save `settings.ini` first and use the `--migrate` step of the flash tool (`flash_otgw.bat --migrate --host <ip>`, or `flash_otgw.sh --migrate --host <ip>`).

## What changed since beta.636

Builds in this beta: beta.637 (previous public beta: beta.636; beta.638 builds are not public). Counted with `git log v2.0.0-beta.636..origin/dev`: 36 commits, of which 1 changes firmware code (TASK-3386), 1 changes only tests (a second read of the same task) and 34 change only documents, task files and decision records.

### SAT

- **A boiler fault now pauses PWM and sends the configured maximum modulation** (TASK-3386). While SAT is on and the boiler reports a fault (the fault bit of the slave status), SAT stops the boiler as before with CS=10 and CH=0 every tick. New: it also sends MM with the maximum modulation you configured, like the other stops of SAT, and it pauses PWM instead of leaving the PWM state as it was (with the same step that the other heating-off stops use). The pause ends at the first control pass after the fault bit is gone; there is no debounce on the fault bit. While a fault stands and hot water is drawn: the code is written so that the hot-water branch keeps priority; this was not run on hardware in this beta.
- In beta.636 a standing fault left the PWM state as it was; that known issue is gone with this change.

### Everything else

- Plus the version bump of this build. No MQTT, REST or web interface change.

## Breaking changes

- None known in this range.

## Known issues

- **Five brief uploads to the remote service failed on a bench unit running beta.635**, each one recovered at a later upload, and the unit counted no dropped or evicted data. The cause is not known yet. Two of the five ended as HTTP 0 after about 20 seconds.
- **Updating from beta.629 to beta.635 with the GitHub option on the update page can stop after the restart, with the web files not installed.** The page then says the unit is busy (HTTP 503). A web-files-only update recovered the unit; updating with the zip file works. Under investigation. We saw it in one run each so far, and we do not know yet whether it affects every unit. It happened on a unit with extra memory (PSRAM). It is not a change made in beta.636 or beta.637.
- One tester reported that updating from beta.629 with the GitHub option stopped on the first step of the update page ("The updater did not answer at this address within a minute") and needed a power cycle; updating with the zip file worked for them. Not reproduced on our bench yet, under investigation.
- **The Follow thermostat row in Settings may show the old value until you reopen Settings.**
- Memory dips and web socket or MQTT keepalive trouble on a board without extra memory (PSRAM), and a web interface that can be unreachable for a while after a severe low-memory event, stay as in the earlier betas.
- A board without PSRAM can answer 503 for a moment when many requests arrive at once. The web page retries.
- Still open for the fault stop (not part of this change, no decision yet): which modulation value the stop sends in the two older rules that name one, the order in which a fault and the other stops are handled when they coincide, what happens at boot when the fault bit is already set, and which mode SAT resumes in after the OT link was lost.
- The free-memory low-water mark since boot (the lowest value seen) differs a lot from boot to boot on a bench unit without extra memory (PSRAM): with this beta's code it read about 21.0 kB on one boot, about 3.5 kB on a second and about 12.7 kB on a third. The unit did not restart, crash or drop a connection in any of them. The cause is not known; we read it as variation between boots and have not proven that.

## Not verified yet, in plain words

- **Fault stop:** there are host tests for it (a new file `tests/test_sat_fault_pause_3386.py`, red on the code before the change with 5 failures and green on the change with 9 mutants red; second-read tests added in the second commit). No hardware scenario with a real boiler fault was run in this beta; the maintainer waived that run (Robert, DM 1582723689647046702). The normal path (no fault) was benched on one unit.
- **Soak:** 60 minutes on one bench unit without extra memory (PSRAM): no restart, no crash entry, the web interface and MQTT stayed up in all 62 minute-by-minute reads. One more normal restart was watched for 12 minutes. The free-memory low-water mark was about 3.5 kB after the soak boot, which is low; see Known issues. Not run on a unit with extra memory.
- **Not tested:** other operating systems (macOS, Windows; the macOS capture run is waived as in beta.636), a soak longer than 60 minutes, a real customer unit.
- **Everything from beta.635 that was not verified there stays not verified:** the flow hand-back, the frost guard during a hand-back and the fault stop that ends a hand-back have host tests but no hardware scenario run, and the hardware output at boot is untested on real hardware with that output fitted.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.
