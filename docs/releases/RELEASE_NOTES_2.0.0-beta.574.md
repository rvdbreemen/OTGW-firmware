# OTGW-firmware v2.0.0-beta.574 Release Notes

**Release date:** set when the beta is published
**Branch:** dev
**Build:** 2.0.0-beta.574 (the githash is in the asset names)
**Compare:** [v2.0.0-beta.558...v2.0.0-beta.574](https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.558...v2.0.0-beta.574)

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release and it has had no long field runs. This build had the one-hour soak of the beta process on a bench unit and nothing more: no 24 hour soak, and no run on macOS. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. New in this beta: the first-time wizard now asks once whether you want SAT, and the SAT page has a new tab with all SAT settings in one place. If you never switch SAT on, none of the SAT changes below affect your boiler.

## In short

- **What this is:** the beta after beta.558. It brings a fourth SAT tab with all SAT settings, a SAT question at the end of the first-time wizard, readable texts for four self-tune messages, a SAT page that says why it has no status, protection against a restart when memory runs very low, and several small readability and touch fixes in the web page.
- **Who it is for:** anyone who runs the 2.0.0 betas on the OTGW Classic with an ESP32-S3 module.
- **How to update:** a unit that already runs beta.558 updates through `/update` with the zip, as before. If you run beta.504 or older, the USB step of the beta.522 notes still applies first. Save your settings first.
- **What is not tested:** see "Not verified yet, in plain words".

## Which builds are in this beta

This beta is **build beta.574**. The previous public beta was beta.558. The builds from beta.559 to beta.573 were internal or alpha builds; their changes are all in this beta.

---

## What is new in this beta, in plain words

### SAT page and first-time wizard

- **The SAT page has a fourth tab, SAT Settings.** All SAT settings now sit together there, in groups by purpose, instead of being spread over two other tabs. You set the location with one Change location button, and on a secure connection you can also use your device's own location. The bench simulation switch moved into this tab, and the Technical tab links to it. (ref: TASK-3284)
- **The first-time wizard asks once whether you want SAT.** The question shows only on a unit where SAT was never set up. Yes and No look the same and neither is preselected; the keyboard focus starts on No, so a quick Enter or Escape keeps SAT off. Yes saves your first-time answers and opens the short SAT setup, and SAT only switches on when you finish that setup. SAT is off by default. (ref: TASK-3282)
- **The self-tune card shows readable texts** for four reasons the heating curve tuner can report, for example "window covers too few parts of the day" or "parts of the day disagree". Before, they showed as raw codes. The texts are in English, Dutch, German and Greek. (ref: TASK-3238)
- **The SAT page says why it has no status.** When the page cannot show a status, it now says that the unit is briefly short of memory and will retry. Separately, when SAT and self-tuning are on but the location is still 0,0, a note with a link to set the location appears. (ref: TASK-3179)
- **The SAT status loads in more low-memory situations.** The SAT page asked for 8 KB of contiguous free memory before it loaded its live status; it now asks for 6 KB, so it keeps updating in more tight moments. Below 6 KB it still shows no status. (ref: TASK-3277)
- **After a short MQTT broker restart the SAT settings come back by themselves.** When the broker restarts for up to 5 minutes and forgets its stored values, the SAT settings shown in MQTT and Home Assistant are published again, one time per reconnect and at least 60 seconds apart. This applies while SAT is switched on but not yet controlling the boiler. (ref: TASK-3259)
- **A heating failure warning stays on through a tolerance pause.** While SAT pauses heating because the room is within tolerance, a heating failure warning that was already raised now stays on during the pause instead of switching off. (ref: TASK-3298)
- **German wording:** the "SAT stopped" texts use the infinitive form, and one remote-connection text now says "das Thermostat". (ref: TASK-3264)

### Web page

- **Chart axes are easier to read.** The temperature charts on the Home page and in the SAT control loop view show plain numbers along the left side, a little further from the axis line, so the labels are less likely to touch it on a narrow phone screen. The unit now appears once in the title of each temperature chart, for example "(°C)", instead of after every number. (ref: TASK-3052)
- **Small texts are easier to read.** The values on the colored boxes of the heating diagram on the Home page now use dark text, most symbols in the connection legend on the Monitor page do too, the language code and the menu arrow are less faint, and seven tiny labels are slightly bigger. (ref: TASK-3049)
- **The connection badge no longer sticks out on a narrow screen.** On a 320 px wide phone, in German and Greek, a long label now wraps inside the badge, so the page does not scroll sideways. (ref: TASK-3262)
- **The weather credit links are easier to tap.** The credit link below the Change location button on the SAT weather card is a larger tap target, with a little more space above it. The weather credit link on the Home page and in the Outside tile of the SAT page also reacts on a larger area; nothing moves on screen. The credit link in the location dialog stays small on purpose. (ref: TASK-3295)

### Unit

- **Very low memory no longer risks a restart on an incoming web request.** When free memory is very low, the unit now turns away an incoming web page request instead of risking a restart, so a page may occasionally fail to load and work on a retry. This targets a restart seen on one bench unit and has not been confirmed on hardware yet (see "Not verified yet"). The count of refused requests shows in the debug output and in the health block for testers. (ref: TASK-3285)
- **Testers can see how often memory-low refusals happen.** The health block and the debug output count the web requests refused for low memory, and show the largest free memory block at the last and at the smallest such refusal. These counters change nothing about which requests are refused. They count only refusals by the low-memory floor of a request handler, not the earlier refusals of the request limit. (ref: TASK-3276)

### Everything else

- Another 117 task numbers in this range are documentation, tests, bench notes, release scripts, maintainer tooling, task administration and two small changes to the remote data feature (the counting of a resent batch, and a link in two of its dialogs). None of them needs an action from you.

---

## Breaking changes

- None in this range. The SAT changes of beta.558 (the removed thermal comfort model, the removed settings and the removed `sat/humidity` command) still apply if you update from an older beta; see the beta.558 notes.

---

## Known issues

- **A unit with little free memory (about 20 KB free, largest block under 8 KB) can fail to load the SAT page for a while.** `sat/status` answers 503 "low heap" and the page shows "Couldn't load SAT status". The page now says why (TASK-3179) and loads its status down to 6 KB of free block (TASK-3277), but the cause is still open.
- **8 web clients at once** stalled a board without extra memory in 11 of 12 bench rounds on earlier builds. The memory rule was checked on the bench for what it reports, not yet against the stall itself (TASK-3230).
- Memory dips and web socket or MQTT keepalive trouble on a board without extra memory (TASK-3024), a rare restart after reading the crash log (TASK-3168), and a web interface that can be unreachable for up to about 3 minutes after a severe low-memory event (TASK-3119) stay as in beta.558.
- **A web interface that stopped answering for about 3 minutes** was seen again on a bench unit without extra memory under a load of four web page instances; it recovered without a restart and its cause is not established (TASK-3119).
- **Translations:** the German and Greek wording of the new texts has not been reviewed by native speakers.

## Not verified yet, in plain words

- **No soak of 24 hours** and no run on macOS. The release build has had the one-hour soak of the beta process only.
- **SAT with a real boiler** is still not seen on this build. The new SAT tab and the first-time question were checked in host tests, not on a unit with a boiler.
- **The self-tune** still has no field data (TASK-3239).
- **The protection against a restart on low memory** (TASK-3285) was proven in a host test on the real request code, red on the old library and green on the patch. The bench check on a unit that showed the restart is still open.
- **SAT status at low memory (TASK-3277):** the case it was made for, a status answer with the largest free block between 6 KB and 8 KB, did not occur on the bench, so the gain is not shown on a unit. The two bench loads showed refusals only from the request limit.
- **The heating failure warning in a tolerance pause (TASK-3298)** was seen to stay on in a bench simulation for about 2.4 minutes on one unit; the pause itself was inferred from the boiler state and the old code was not run for comparison.
- **The SAT settings after a broker restart (TASK-3259)** and **the SAT page texts (TASK-3179)** were checked in host tests and by reading the code, not on a unit with a restarting broker.
- **Commands typed into the gateway network serial port** are kept out of the remote data recording (TASK-3210): checked in host tests; the bench decode of an uploaded recording was not done, because the local recording could not be started on the bench unit.
- **The web page changes** have host tests that fail on the old code and pass now. The tap targets and chart labels were measured in tests; they were not confirmed by eye on a phone by the writer of these notes.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.
