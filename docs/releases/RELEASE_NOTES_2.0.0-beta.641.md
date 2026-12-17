# OTGW-firmware v2.0.0-beta.641

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release. Soak: this binary ran 61 minutes on one bench unit, a Classic with an S3 module: no restart, no crash log, MQTT connected the whole time, no WiFi outages. Not tested: the SAT changes of this beta on a real boiler (SAT ran in simulation on that unit, they have host tests only), a soak longer than 61 minutes, and a real customer unit. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. If you do not use SAT, the first two changes below do not touch you.

## In short

- **What this is:** the beta after beta.637 (no public beta in between). It carries two SAT changes and one change to the buffer that holds data waiting to be uploaded.
- **Who it is for:** anyone who runs the 2.0.0 betas on the OTGW Classic with an ESP32-S3 module.
- **How to update:** a unit that already runs beta.574 or newer updates through `/update` with the zip, as before. Save your settings first. Updating through `/update` with the flash zip keeps your settings. A USB flash that writes the filesystem resets every setting, and SAT is then off until you switch it on again, unless you save `settings.ini` first and use the `--migrate` step of the flash tool (`flash_otgw.bat --migrate --host <ip>`, or `flash_otgw.sh --migrate --host <ip>`).
- **Recovery updater:** the recovery updater (safeboot) is unchanged since beta.637: the diff of its source between the two versions is empty.

## What changed since beta.637

Counted with `git log v2.0.0-beta.637..origin/dev`: 25 commits, of which 3 change what the firmware does for you (TASK-3269, TASK-3311, TASK-3217) and 22 are other work: documents, task files, tests, decision records and internal checks.

### SAT

- **New setting "Minimum start setpoint"** (TASK-3269). Range 10 to 80 degrees C, default 22. It is in Settings, SAT, Your system, Boiler data. It sets a lowest start setpoint for SAT, and it applies only until the flame lights: at the start of a PWM ON phase and at the start of continuous mode. Once the flame is on, the hold values run as before. At the default of 22 it is not expected to change normal running. A few start-hold cases keep their old value; the help text of the setting names them. Also available through the REST setting `min_start_setpoint` and the MQTT topic `sat/min_start_setpoint`.
- **The end-of-cycle overshoot check no longer counts the seconds in which heating is switched off** (cold cutoff, summer simmer, valves closed) (TASK-3311). An overshoot before the cutoff still switches continuous to PWM. A high flow temperature that only comes after heating was switched off no longer does.

### Upload buffer

- **One buffer instead of two** (TASK-3217, first in beta.638). When you have switched uploading on and the unit has extra memory, the data waiting to be uploaded now sits in one buffer in that extra memory instead of two. What is uploaded and how often stays the same.

### Everything else

- Internal, no change in behaviour: notes, checks and task records (TASK-3416, TASK-1740, TASK-3210, TASK-3299, TASK-3299.1, TASK-3490, TASK-3491, TASK-3492).

## Breaking changes

- None known in this range. The new setting adds one REST setting and one MQTT topic; nothing is renamed or removed.

## Known issues

- On units without extra memory the lowest free memory seen since boot was very low once. The cause is under investigation and a diagnostic is planned.
- The SAT changes above were not run on a real boiler.
- **Five brief uploads to the remote service failed on a bench unit running beta.635**, each one recovered at a later upload, and the unit counted no dropped or evicted data. The cause is not known yet. Two of the five ended as HTTP 0 after about 20 seconds. Carried over from beta.637; nothing in this range changes it.
- **Updating from beta.629 to beta.635 with the GitHub option on the update page can stop after the restart, with the web files not installed.** The page then says the unit is busy (HTTP 503). A web-files-only update recovered the unit; updating with the zip file works. Under investigation (TASK-3470, open). We saw it in one run each so far, and we do not know yet whether it affects every unit. It happened on a unit with extra memory (PSRAM). No change in this beta addresses it.
- One tester reported that updating from beta.629 with the GitHub option stopped on the first step of the update page ("The updater did not answer at this address within a minute") and needed a power cycle; updating with the zip file worked for them. Not reproduced on our bench yet, under investigation.
- **The Follow thermostat row in Settings may show the old value until you reopen Settings** (TASK-3427, open; no change in this beta addresses it).
- Memory dips and web socket or MQTT keepalive trouble on a board without extra memory (PSRAM), and a web interface that can be unreachable for a while after a severe low-memory event, stay as in the earlier betas.
- A board without PSRAM can answer 503 for a moment when many requests arrive at once. The web page retries.
- Still open for the fault stop of beta.637 (no decision yet, TASK-3386, open): which modulation value the stop sends in the two older rules that name one, the order in which a fault and the other stops are handled when they coincide, what happens at boot when the fault bit is already set, and which mode SAT resumes in after the OT link was lost.

Status of the tasks named above, read from the task files on 2026-12-17: TASK-3470, TASK-3427 and TASK-3386 are open (To Do), and no firmware commit since beta.637 carries their ids.

## Not verified yet, in plain words

- **Soak:** 61 minutes on one bench unit with this binary, a Classic with an S3 module: no restart, no crash log, MQTT connected the whole time, no WiFi outages. The lowest free memory seen was 15.9 kB.
- **SAT:** SAT ran in simulation on that unit. The two SAT changes are covered by tests on the computer and are NOT confirmed on a real boiler.
- **Not tested:** a soak longer than 61 minutes, a real customer unit.
- **Everything from beta.635 and beta.637 that was not verified there stays not verified:** the flow hand-back, the frost guard during a hand-back and the fault stop (also the one that ends a hand-back) have host tests but no hardware scenario run (TASK-3459, open), and the hardware output at boot is untested on real hardware with that output fitted.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.

Please save your settings before you update.
