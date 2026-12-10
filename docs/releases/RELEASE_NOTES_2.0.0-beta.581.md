# OTGW-firmware v2.0.0-beta.581 Release Notes

**Release date:** set when the beta is published
**Branch:** dev
**Build:** 2.0.0-beta.581 (the githash is in the asset names)
**Compare:** [v2.0.0-beta.574...v2.0.0-beta.581](https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.574...v2.0.0-beta.581)

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release and it has had no long field runs. This build had the one-hour soak of the beta process on a bench unit and nothing more: no 24 hour soak, and no run on macOS. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. If you never switch SAT on, none of the SAT changes below affect your boiler.

## In short

- **What this is:** the beta after beta.574. It changes how SAT handles the cold cutoff on underfloor heating, shows the extra rooms (zones) on the SAT page, and makes three web page fixes: the update page, the Monitor graph and the SAT room value. Telnet debug lines stay in one piece. The capture upload tool and the USB flash tool say more.
- **Who it is for:** anyone who runs the 2.0.0 betas on the OTGW Classic with an ESP32-S3 module.
- **How to update:** a unit that already runs beta.574 updates through `/update` with the zip, as before. If you run beta.504 or older, the USB step of the beta.522 notes still applies first. Save your settings first.
- **What is not tested:** see "Not verified yet, in plain words".

## Which builds are in this beta

This beta is **build beta.581**. The previous public beta was beta.574. The builds beta.575 to beta.580 were internal or alpha builds; their changes are all in this beta. Each of the seven builds carries one firmware change: beta.575 the extra rooms on the SAT page, beta.576 the SAT answer from a boiler that does not know a message, beta.577 the telnet debug lines, beta.578 the stale SAT room, beta.579 the update page, beta.580 the Monitor graph retry and beta.581 the underfloor cold cutoff.

---

## What is new in this beta, in plain words

### SAT

- **Underfloor heating: the cold cutoff has no margin any more.** When the outdoor weather is warm enough, SAT stops asking for heat (the cold cutoff). On underfloor heating, heating now starts again as soon as the requested flow temperature is above the cold setpoint (22.0 by default). Before, it waited for 0.5 degrees more. Radiators keep the 0.5 degree margin, so they do not switch on and off around the limit. This follows ADR-322, which Robert accepted. (ref: TASK-3253)
- **The SAT page shows the extra rooms (zones).** On the Technical view of the SAT page, a new card "Extra rooms (zones)" shows one row per extra room: the room temperature, its target and whether that room is active. The card is hidden when the unit reports no extra rooms. The texts are in English, Dutch, German and Greek. (ref: TASK-3019)
- **`sat/sh_rejected` is only true when the boiler refuses the value.** The flag now turns true when the boiler answers "invalid data" to the maximum flow setpoint SAT sends. When the boiler does not know that message at all, the flag stays false and the SAT status in the REST API shows "unsupported". SAT still sends the setpoint by its normal rules; only the display changed. If an automation of yours reacted to `sat/sh_rejected` on a boiler that does not know the message, it will no longer fire. (ref: TASK-3003)
- **The room and target on the SAT views no longer look live when they are old.** The web page reads the SAT status every 30 seconds. When reads keep failing, a SAT room and SAT target older than 150 seconds now count as not available: the Monitor graph gets a gap instead of a flat line and the room tile falls back to the thermostat's own room reading, or shows a dash. Everything comes back by itself after the next good read. (ref: TASK-3321)

### Web page

- **The update page tries again and says why when it cannot read the unit.** Before the one-action update starts, `/update` reads the unit's device info. If that fails, the page now tries up to 3 times, keeps the file picker and the GitHub box on the page, and names the reason, for example "busy", "no answer in time", "the unit asks for the admin password" or "no connection". The one-action update stays off until the unit answers. (ref: TASK-3320)
- **The Monitor graph asks for the unit's history again by itself.** When the history failed to load, the graph used to stay empty until you left the Graph tab and came back. Now it asks again after 4, 8, 16, 30 and 30 seconds, at most 5 times, only while the Graph tab is shown and one request at a time. A missing history (404) or an empty answer is not retried. (ref: TASK-3323)

### Unit

- **Telnet debug lines stay in one piece.** Under load, the time stamp of a debug line could end up apart from the line itself when two tasks wrote at once. Each line now goes out in one piece. A line that is too long is cut off and ends with `~`, and it still ends with a line break. (ref: TASK-3107)

### Tools for testers

- **The capture upload for a long run is one file.** When the zip of a long-run capture needs more than one part, the tool now makes one `.tar.xz` with the hours unpacked instead of several parts. The option `--zip` keeps the old way. The message says that packing can take up to about 10 minutes on a slow or busy PC. (ref: TASK-3166)
- **The USB flash tool says why it refuses a partition table.** The reason now shows in the normal output as well as in the error output, and the text names the `--migrate` option. Before, a log that only held the normal output ended at the header with no reason. (ref: TASK-3145)

### Everything else

- Another 79 task numbers in this range are documentation, tests, bench notes, release scripts, git hooks, maintainer tooling for the remote data feature and task administration. None of them needs an action from you. The documentation of the SAT page now describes the SAT Settings tab of beta.574 in the present tense.

---

## Breaking changes

- **`sat/sh_rejected` no longer turns true when the boiler answers "unknown data id"** to the SAT flow setpoint write (see "SAT" above). It turns true only on "invalid data". Check an automation that reads this flag.
- None other in this range. The SAT changes of beta.558 (the removed thermal comfort model, the removed settings and the removed `sat/humidity` command) still apply if you update from an older beta; see the beta.558 notes.

---

## Known issues

- **A board without PSRAM can answer 503 for a moment when many requests arrive at once.** The web page retries. It has been seen on a bench unit with several web page instances open, and a page that stopped answering for a few minutes was seen on such a board before. The cause is not closed.
- **A unit with little free memory can fail to load the SAT page for a while.** `sat/status` answers 503 "low heap" and the page shows "Couldn't load SAT status". The page says why and loads its status down to a 6 KB free block, but the cause is still open.
- Memory dips and web socket or MQTT keepalive trouble on a board without extra memory, a rare restart after reading the crash log, and a web interface that can be unreachable for up to about 3 minutes after a severe low-memory event stay as in beta.574.
- **An empty Monitor graph that does not recover.** One bench unit showed a graph without lines while the unit held the history. The cause is not proven; the retry of this beta covers the failed-load case only. If you see it, please report it with a browser capture of the `graph/history` request.
- **Translations:** the German and Greek wording of the new texts has not been reviewed by native speakers.

## Not verified yet, in plain words

- **No soak of 24 hours** and no run on macOS. The release build has had the one-hour soak of the beta process only.
- **SAT with a real boiler** is still not seen on this build. **The underfloor cold cutoff (TASK-3253)** was checked on a bench unit by forcing the sensor input: underfloor resumed at 22.2 and 22.1, a radiator did not resume at 28.4 and 28.7 and resumed at 28.9. What the old code did in that window comes from a host test that fails on the old code and passes now. Not measured: the pause and resume of PWM, a real flame, and a unit with the PIC.
- **The extra rooms card (TASK-3019)** was checked in a host test and on a bench unit. A unit with more than one extra room, the "inactive" state on a real unit, 375 px on a real phone and the native wording of Dutch, German and Greek were not checked.
- **`sat/sh_rejected` (TASK-3003)** was checked in host tests. A boiler that answers "unknown data id" has not been seen on this build; the check on a tester capture is still open.
- **The telnet debug lines (TASK-3107)**: a host test fails on the old code (many lines split or garbled) and passes now. The bench could not show the defect on the old code, so it shows no regression only.
- **The update page retry (TASK-3320)** was checked in page tests with a simulated unit and on a bench unit that answered normally. A real busy answer with a `Retry-After` header was not provoked.
- **The Monitor graph retry (TASK-3323)** is proven by a host test only; a real 503 answer was never provoked. **The stale SAT room (TASK-3321)** was checked in host tests and on a bench unit by blocking the SAT status; the drawn graph line on a real unit and the thermostat room fallback on a unit that reports it were not seen.
- **The capture upload and the USB flash tool** were checked with synthetic data and host tests.
- **The web page changes** were not confirmed by eye on a phone by the writer of these notes.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.

<!-- SAT changes in this beta, for the post to Sergeant D (entry numbers stay out of the public text):
- Underfloor cold cutoff without hysteresis, radiators keep 0.5 C: entry 592 (TASK-3253, ADR-322).
- sat/sh_rejected true only on Data-Invalid, Unknown-DataID shown as unsupported, display only: entry 603 and the display part of entry 252 (TASK-3003).
- SAT page shows the extra rooms: entry 459 (TASK-3019).
-->
