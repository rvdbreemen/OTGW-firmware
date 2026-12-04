# OTGW-firmware v2.0.0-beta.537 Release Notes

**Release date:** 2026-12-04
**Branch:** dev
**Build:** 2.0.0-beta.537 (the githash is in the asset names)
**Compare:** [v2.0.0-beta.535...v2.0.0-beta.537](https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.535...v2.0.0-beta.537)

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release and it has had no long field runs. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

> **SAT (the Smart Autotune Thermostat) is experimental and off by default.** This beta changes one thing in SAT: how the heating curve self-tune decides. It only matters if you switched SAT on and left the self-tune on. Read "Heating curve self-tune" below before you update.

## In short

- **What this is:** a small beta after beta.535. It has one change: the heating curve self-tune now looks at the time of day and takes a step sized to how far off the room is.
- **Who it is for:** anyone who runs the 2.0.0 betas. It matters most if SAT is on and its heating curve self-tune is on.
- **How to update:** there is no new flash layout in this beta. A unit that already runs beta.535 (or beta.522) updates through `/update` with the zip, as before. If you run beta.504 or older, the USB step of the beta.522 notes still applies first. Save your settings first.
- **What is not tested:** see "Not verified yet, in plain words". The new self-tune is checked in a computer model and in host tests, not yet in a real house.

## Which builds are in this beta

This beta is **build beta.537**. The previous public beta was beta.535. One build in between, beta.536, was an internal build and was never published; its change is in this beta. Both builds carry the same single change (the heating curve self-tune, TASK-3237). Beyond that, nine more commits since beta.535 are tests and documentation and change nothing you can see.

---

## What is new in this beta, in plain words

### Heating curve self-tune (SAT)

SAT can correct its own heating curve slowly over time. Until now it took the plain average of the last 12 counted hours and moved the curve by a fixed small step. If most of those hours were night hours, the night decided for the whole day. This beta changes that (TASK-3237):

- **It looks at the time of day.** Every counted hour (a clean heating hour: sun low, no hot water) is put in night (22:00 to 06:00), morning (06:00 to 12:00), afternoon (12:00 to 18:00) or evening (18:00 to 22:00), by the middle of that hour. The parts of the day weigh equally, so a run of cold mornings or warm evenings cannot move the curve on its own.
- **It still waits for 12 counted hours**, and now they must come from at least 2 parts of the day.
- **The curve only moves when** the average room offset is more than 1.0 degree, every part of the day with enough hours leans the same way, and the warm-up and steady-state checks agree, as before.
- **The step is sized to the offset.** One step is 0.05 to 0.20 (before: always 0.05). It never goes above 0.20.
- **After a step the count starts again.** Two steps are therefore at least 12 counted hours apart.
- **Without a valid clock** (no internet time) the self-tune works as before: 12 hours, plain average, a step of 0.05.
- **A new log line, SATTUNEP**, shows each decision: the offset, the value per part of the day, the step and the reason. The help text of the setting is rewritten to match.
- **The stored hours start again once after the upgrade.** The file with the counted hours has a new format (version 4). The old file is dropped and the tuner counts 12 hours from zero. The curve setting itself is not touched.

What we expect, from a model and not from a real house: a house whose curve is 0.6 to 0.9 degrees off corrects in about 4 days (today about 19 days), with no overshoot beyond 0.2. The same model also moves a house that was already right in some runs (about 4 in 10 runs, for houses that react very slowly). Field data will tell. Tell us what you see, and attach a capture with the SATTUNEP lines. (ref: TASK-3237)

### Everything else

- **Nothing else changed for you.** There is no other firmware or web page change in this beta.

---

## Known issues

These stay as in beta.535 unless listed above:

- On a board without extra memory (PSRAM), repeat tests with 8 web clients at once made the unit stop answering, web page and network connection together, in 11 of 12 rounds on a bench unit: 6 of 6 on beta.535 and 5 of 6 on an earlier build that had an extra limit on parallel web requests, which is not part of this beta. After a stall the unit came back by itself after about 1 to 5 minutes. One round on the earlier build ended in a restart after an internal fault first. The extra limit did not reduce the stalls. The cause is not found and nothing in this beta changes it (TASK-3230).
- Memory dips, web socket and MQTT keepalive trouble on a board without extra memory, most on the OT-Direct bench unit; no restart or crash seen (TASK-3024, TASK-3200).
- On a board without extra memory the telemetry switch could show on although nothing is sent. The card shows only the reason there (TASK-3214); the underlying stored value is not part of that fix (TASK-3027).
- A rare restart after reading the crash log (TASK-3168). The web interface can be unreachable for up to about 3 minutes after a severe low-memory event (TASK-3025, TASK-3119, TASK-3123).

## Not verified yet, in plain words

- **The new self-tune has only been run in a computer model of a house and in host tests of the real tuner code.** It has not run in a real house. The model uses an assumed noise level and a house that reacts slowly (60 to 72 hours); the numbers above are model numbers, not field data. A field check follows (TASK-3239).
- **The bench could not show the new decision path.** On the bench unit with this build the tuner ran, but SAT was not controlling, so no hour was counted and no day-part value, sized step or SATTUNEP decision line appeared. The bench check covered the update itself: the new version, no crash log, and settings unchanged after the update. The path without a clock is the old one and the simulation uses the old path.
- **The file the tuner writes** (with the format change): the bench did show that a tuner file on the unit survives a filesystem update and is restored afterwards (the window went from 0 to 12 hours). That file was a synthetic seed made by the host test code, not written by the firmware. A tuner file written by the firmware itself on a unit that counted hours has not been seen.
- No soak longer than 1 hour on this build.
- SAT with a real boiler is still not seen on this build.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. For the self-tune, include the lines that start with SATTUNEP. Never paste `settings.ini`.
