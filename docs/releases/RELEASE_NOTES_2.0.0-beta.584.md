# OTGW-firmware v2.0.0-beta.584 Release Notes

**Release date:** set when the beta is published
**Branch:** dev
**Build:** 2.0.0-beta.584 (the githash is in the asset names)
**Compare:** [v2.0.0-beta.581...v2.0.0-beta.584](https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.581...v2.0.0-beta.584)

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release and it has had no long field runs. This build had the one-hour soak of the beta process on one bench unit and nothing more: no 24 hour soak, and no run on macOS. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This beta has no SAT behaviour change: the SAT behaviour is the same as in beta.581.

## In short

- **What this is:** the beta after beta.581. It is a small one. A board without extra memory (PSRAM) now says plainly that remote telemetry and the local recorder are not available on it, and the recorder cannot be started there at all. Remote telemetry timestamps can no longer step backwards inside one SAT record.
- **Who it is for:** anyone who runs the 2.0.0 betas on the OTGW Classic with an ESP32-S3 module.
- **How to update:** a unit that already runs beta.574 or newer updates through `/update` with the zip, as before. If you run beta.504 or older, the USB step of the beta.522 notes still applies first. Save your settings first. Updating through `/update` with the flash zip keeps your settings. A USB flash that writes the filesystem resets every setting, and SAT is then off until you switch it on again, unless you save `settings.ini` first and use the `--migrate` step of the flash tool (`flash_otgw.bat --migrate --host <ip>`, or `flash_otgw.sh --migrate --host <ip>`).
- **What is not tested:** see "Not verified yet, in plain words".

## Which builds are in this beta

This beta is **build beta.584**. The previous public beta was beta.581. The builds beta.582 and beta.583 were internal builds; their changes are all in this beta. Each of the three builds carries one firmware change: beta.582 the plain "not available" answers on a board without PSRAM, beta.583 the recorder closed on such a board and beta.584 the remote telemetry time fix.

---

## What is new in this beta, in plain words

### Remote telemetry and the local recorder

Remote telemetry is optional and off until you say yes, and it works on boards with PSRAM only. The local recorder is the recording card on the Sensors page.

- **A board without PSRAM says that remote telemetry is not available.** Before, switching remote telemetry on through the REST API on such a board answered "OK" and echoed `true`, while the setting stayed off. Now the unit answers with an error (HTTP 409, "remote telemetry needs PSRAM: not available on this board"). Switching it off is unchanged. (ref: TASK-3350)
- **A board without PSRAM says that the local recorder is not available, and the Start button is off.** On the Sensors page, the recording card shows "Recording is not available on this board: it needs a board with PSRAM (extra memory)" and the Start button cannot be pressed. The start request through the REST API is refused with a reason that names the missing PSRAM, not only a free memory rule. The text is in English, Dutch, German and Greek. (ref: TASK-3350)
- **The local recorder is closed on a board without PSRAM, also when memory would be enough.** Beta.581 could still start a small recording ring in normal memory on such a board when enough memory was free. That path is removed (maintainer decision of 10 December). A board with PSRAM is not affected. (ref: TASK-3350, TASK-3026)
- **Remote telemetry timestamps can no longer step backwards inside one record.** A SAT record stamped earlier than the one before it is now stored at the previous time. This covers the SAT records only; the debug line records are not changed in this build. (ref: TASK-3359)

### Everything else

- Another 13 task numbers in this range are documentation, tests, backlog task files and maintainer tooling (decision records of the SAT and release process, the build ledger check, the cleanup of test browser profiles, the prerelease re-bump script). None of them needs an action from you, and nothing from the new design answers of Sergeant D of 10 December is built into this beta.

---

## Breaking changes

- **The local recorder cannot be started on a board without PSRAM any more**, not even when memory would be enough (see above). A board with PSRAM is not affected.
- None other in this range. The changes of earlier betas (for example `sat/sh_rejected` in beta.581) still apply if you update from an older beta; see the beta.581 notes.

---

## Known issues

- **A board without PSRAM can answer 503 for a moment when many requests arrive at once.** The web page retries; the cause is not closed, and some 503 answers after page loads on such a unit are not explained yet.
- **When the boiler reports a fault, SAT skips its control step and sends nothing, so the last setpoint stays in force; this is being looked at.** This is also the case in earlier betas.
- **A unit with little free memory can fail to load the SAT page for a while.** `sat/status` answers 503 "low heap" and the page shows "Couldn't load SAT status". The cause is still open.
- Memory dips and web socket or MQTT keepalive trouble on a board without extra memory, a rare restart after reading the crash log, and a web interface that can be unreachable for up to about 3 minutes after a severe low-memory event stay as in beta.574.
- **An empty Monitor graph that does not recover.** One bench unit showed a graph without lines while the unit held the history. The cause is not proven; the retry of beta.581 covers the failed-load case only. If you see it, please report it with a browser capture of the `graph/history` request.
- **The backward time step of TASK-3359:** the clamp covers SAT records. The way a SAT record can get such a time is shown in a host test (a task that waited for a lock gets a time older than the new record start); the bench unit never reached that path.
- **Translations:** the Dutch, German and Greek wording of the new "not available" texts was written by hand and has not been reviewed by native speakers.

## Not verified yet, in plain words

- **No soak of 24 hours** and no run on macOS. The release build had the one-hour soak of the beta process on one unit: 62 minutes, no restart, no crash log, and the remote telemetry counter showed 215 batches sent and 0 failed. The free memory trend is not proven flat: it was measured on one unit only and fell by about 21 bytes per minute over the 62 minutes.
- **Remote telemetry consent was not exercised.** The consent dialog from the Settings row and the first-run question (the second opt-in ask) were not tried on this build.
- **Not tried on the bench:** the back-off when the collection point is blocked, and that switching remote telemetry off stops it at once. The receiving side was not counted against the unit's own counter for this build.
- **Nothing from Sergeant D's design answers of 10 December is in this build.** SAT behaviour is unchanged from beta.581.
- **The "not available" answers on a board without PSRAM (TASK-3350)** were checked on a bench unit without PSRAM running this build (beta.584) for a few minutes: the 409 answer when switching remote telemetry on, the recorder refusal that names PSRAM, the counters at 0, and the recording card without a switch and with a disabled Start button in English, Dutch, German and Greek. The step that closes the recorder even when memory would be enough is covered by a host test that fails on the old code and passes now, plus that run.
- **The remote telemetry time fix (TASK-3359)** is proven by host tests that call the real encoder: the old code writes the enormous number, the new code writes 0. The bench unit never reached the path that produces an early time, so the proof of the fix is the host test, not a unit.
- **The web page changes** were not confirmed by eye on a phone by the writer of these notes.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.
