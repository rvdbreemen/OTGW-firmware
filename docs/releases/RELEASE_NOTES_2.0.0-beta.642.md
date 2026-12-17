# OTGW-firmware v2.0.0-beta.642

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release. Soak: a build with identical code ran 60 minutes (62 reads) on one bench unit, a Classic with an S3 module: no restart, no crash log, MQTT connected the whole time, no WiFi outages. Not tested: the SAT change of this beta on a real boiler (SAT ran in simulation on that unit, the change has host tests only), a soak longer than 60 minutes, the capture scripts on Windows, Linux or macOS with this build, and a real customer unit. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. If you do not use SAT, the only functional change below does not touch you.

## In short

- **What this is:** the beta after beta.641. It carries one SAT change and nothing else that changes what the firmware does for you.
- **Who it is for:** anyone who runs the 2.0.0 betas on the OTGW Classic with an ESP32-S3 module.
- **How to update:** a unit that already runs beta.574 or newer updates through `/update` with the zip, as before. Save your settings first. Updating through `/update` with the flash zip keeps your settings. A USB flash that writes the filesystem resets every setting, and SAT is then off until you switch it on again, unless you save `settings.ini` first and use the `--migrate` step of the flash tool (`flash_otgw.bat --migrate --host <ip>`, or `flash_otgw.sh --migrate --host <ip>`).
- **Recovery updater:** not touched in this range: no file of the recovery updater changes since beta.641.

## Which builds are in this beta

Beta.642 is the only build in this beta. The previous public beta is beta.641. The 60 minute soak below ran on a build with identical code: the source files and tests of that build and of this beta do not differ.

## What changed since beta.641

Counted with `git log v2.0.0-beta.641..origin/dev` before the release commit of this beta: 40 commits, of which 1 changes what the firmware does for you (TASK-3269) and 39 are other work: documents, task files, tests, scripts, decision records and internal checks. Apart from the version header, one firmware source file changed (`SATcontrol.ino`); the other source files differ by their version banner line only.

### SAT

- **The "Minimum start setpoint" now also applies in three more pre-flame situations that had no start value** (TASK-3269). Before the flame lights, SAT sends the higher of the cold setpoint and your minimum start setpoint in these three cases: the PWM idle phase when there is no flow temperature, the PWM ON phase with overshoot protection switched off, and continuous mode with overshoot protection switched off. The floor ends when the flame lights; after that the values run as before. The cold cutoff, the PWM OFF phase and hot water are not lifted. The two start-up situations after boot with an unknown return temperature are unchanged and still without this floor. With the default of 22, normal running is not expected to change. In rare cases on radiator systems, for example when the heating system type is changed while heating runs, or when overshoot protection is switched off during a running PWM ON phase and the flame then drops, a start setpoint below the cold setpoint can now go out at the cold setpoint instead. This comes from reading the code; it has not been run on a unit.

### Everything else

- Internal, no change in behaviour: notes, checks, tests, scripts and task records (39 commits; the task ids are in the git log).

## Breaking changes

- None known in this range. No setting, REST key or MQTT topic is added, renamed or removed.

## Known issues

- **The SAT change above was proven by tests on the computer and one 60 minute run on a bench unit, not by a unit in the field.** The tests: 37 pass on the new code and 6 of them fail on the old code, six deliberately broken copies of the new code each fail. The bench run shows that the binary boots and runs 60 minutes with SAT active; it does not show the new floor on a real boiler.
- **On that bench run the first SAT status request, sent right after the flash, got one HTTP 503.** The cause is not established.
- **On that bench run the counter of upload data cuts that were lost rose from 0 to 7.** The upload counters for sent data stayed clean (nothing failed, nothing dropped or evicted). The cause is not established.
- On units without extra memory the lowest free memory seen since boot was very low once. The cause is under investigation and a diagnostic is planned.
- **Five brief uploads to the remote service failed on a bench unit running beta.635**, each one recovered at a later upload, and the unit counted no dropped or evicted data. The cause is not known yet. Carried over from beta.637; nothing in this range changes it.
- **Updating from beta.629 to beta.635 with the GitHub option on the update page can stop after the restart, with the web files not installed.** The page then says the unit is busy (HTTP 503). A web-files-only update recovered the unit; updating with the zip file works. Under investigation (TASK-3470, open). No change in this beta addresses it.
- One tester reported that updating from beta.629 with the GitHub option stopped on the first step of the update page and needed a power cycle; updating with the zip file worked for them. Not reproduced on our bench yet, under investigation.
- **The Follow thermostat row in Settings may show the old value until you reopen Settings** (planned for 2.1.0, TASK-3487; no change in this beta addresses it).
- Memory dips and web socket or MQTT keepalive trouble on a board without extra memory (PSRAM), and a web interface that can be unreachable for a while after a severe low-memory event, stay as in the earlier betas.
- **A board without PSRAM can answer 503 when many requests arrive at once.** On a bench unit without extra memory about half of a burst of 12 requests got HTTP 503 even though the unit had reported that it could take 4 at once. The web page retries. Under investigation (TASK-3506, open); nothing in this beta changes it.
- Still open for the fault stop of beta.637 (no decision yet, TASK-3386, open): which modulation value the stop sends in the two older rules that name one, the order in which a fault and the other stops are handled when they coincide, what happens at boot when the fault bit is already set, and which mode SAT resumes in after the OT link was lost.

Status of the tasks named above, read from the task files on 2026-12-17: TASK-3470, TASK-3386, TASK-3487 and TASK-3506 are open (To Do), and no firmware commit since beta.637 carries the ids of TASK-3470 and TASK-3386.

## Not verified yet, in plain words

- **Soak:** 60 minutes (62 reads) on one bench unit with a build of identical code, a Classic with an S3 module: no restart, no crash log, MQTT connected the whole time, no WiFi outages. The lowest free memory seen was 15.3 kB. The largest free block of memory was between 8.2 kB and 11.3 kB during the run.
- **SAT:** SAT ran in simulation on that unit. The change is covered by tests on the computer and is NOT confirmed on a real boiler.
- **Not tested:** a soak longer than 60 minutes, the capture scripts on Windows, Linux or macOS with this build, a real customer unit.
- **Everything from beta.635 and beta.637 that was not verified there stays not verified:** the flow hand-back, the frost guard during a hand-back and the fault stop (also the one that ends a hand-back) have host tests but no hardware scenario run (TASK-3459, open), and the hardware output at boot is untested on real hardware with that output fitted.

## Release binary soak

The published binary (githash cac1f86) ran its own 60 minute soak on a bench unit with extra memory, with one web UI client connected the whole hour: no restart, no crash log, MQTT connected, no WiFi outages. The only HTTP 503 answers came from the test scripts sending several requests in the same second. The remote service counters showed 1 failed upload (answered 200, cause not established) and 8 lost uploads during that hour.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.

Which way to send us data: on a board with extra memory (PSRAM), uploading to the remote service is the preferred way. It is optional and stays off until you say yes. The capture script from the flash zip also stays possible. On a board without extra memory there is no upload option and the capture script is the way. The capture tools are also loose downloads on the release page, next to the flash zip: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Put all the files in one folder: `otgw_capture.py` finds the wheel next to itself. They are the same files as in the flash zip, so the zip still works.

Please save your settings before you update.
