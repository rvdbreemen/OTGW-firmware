# OTGW-firmware v2.0.0-beta.558 Release Notes

**Release date:** 2026-12-05
**Branch:** dev
**Build:** 2.0.0-beta.558 (the githash is in the asset names)
**Compare:** [v2.0.0-beta.537...v2.0.0-beta.558](https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.537...v2.0.0-beta.558)

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release and it has had no long field runs. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

> **SAT (the Smart Autotune Thermostat) is experimental and off by default.** This beta changes how SAT behaves in a few places (PWM pause, a removed comfort model) and removes some settings and MQTT topics. Read "Breaking changes" below before you update if SAT is on.

## In short

- **What this is:** the beta after beta.537. It brings location handling in the web page, a Credits page, a memory-aware limit on parallel web requests, three SAT changes, a removed SAT comfort model, and two flash tool changes.
- **Who it is for:** anyone who runs the 2.0.0 betas. The OTGW Classic with an ESP32-S3 module and the OpenTherm Gateway OTGW32 are the two supported hardware configurations. The OTGW32 is a new device that still has to prove itself in the field; hardware versions 1.0 and 1.1 are very similar.
- **How to update:** a unit that already runs beta.535 or beta.537 updates through `/update` with the zip, as before. If you run beta.504 or older, the USB step of the beta.522 notes still applies first. Save your settings first.
- **What is not tested:** see "Not verified yet, in plain words". There is no 24 hour soak of this release and no run on macOS.

## Which builds are in this beta

This beta is **build beta.558**. The previous public beta was beta.537. The builds from beta.538 to beta.557 were internal or alpha builds; their changes are all in this beta. Between the two tags the firmware and the web page changed in 16 tasks (listed below), the flash tools in 2. The rest of the work since beta.537 is tests, documentation and task notes.

---

## What is new in this beta, in plain words

### Web page

- **The page now asks for your location.** On first load (and as a step of the first-time wizard) a dialog lets you find your place from your internet address (rough), search a place name, or type coordinates. Saved values have 2 decimals. There is also a row in Settings, a "Set location" button where SAT needs one, and a choice "Do not use a location" that is remembered on the gateway so the page does not ask again. The dialog and the wizard step also switch language correctly when the language arrives late. (ref: TASK-3227)
- **An internet-address location is marked as a rough guess** unless it comes with a radius under 50 km. Before, an answer of exactly 50 km or with no radius got no warning. (ref: TASK-3273)
- **A new Credits page** holds all attribution in one place: makers, upstream authors and libraries, the community, and data services. The three cards moved there from Settings. (ref: TASK-3272)
- **Open-Meteo is credited** on the Home outside tile and on the SAT Outside tile, the SAT tile only when the outside temperature really came from the weather service. (ref: TASK-3249, TASK-3254)
- **The heating curve self-tune card says what it needs.** When latitude and longitude are both 0,0, the card tells you it needs your location and has a button that opens the dialog, also when the weather answer is missing. The settings help for the self-tune was shortened and now agrees in English, Dutch, German and Greek. (ref: TASK-3179, TASK-3275)
- **The Remote telemetry card is tidy on a phone:** one row layout, a 12 px badge and a 44 px "What is sent" link. Remote telemetry stays opt-in and only works on boards with extra memory. (ref: TASK-3225)
- **The page follows the unit's limit on parallel requests.** The unit reports how many requests it can take at once and the page keeps within that, at every health answer. (ref: TASK-3109)

### Unit and web interface

- **Parallel web requests are limited by memory, up to 4 at once.** The unit now checks free memory before it accepts a request and tells the page how many it can take at that moment (1 when memory is tight). This is meant to stop the stalls seen with 8 web clients at once on a board without extra memory. It is not proven to fix them (see Known issues). (ref: TASK-3230)
- **The OpenTherm log has the right time on every line.** Each frame now carries its own arrival time, and lines that are not frames (errors, command answers, banner) keep their place in order. Before, a frame showed the time of the next frame. (ref: TASK-3234)

### SAT (experimental)

- **PWM survives a filesystem update.** The small file that says PWM is on or off is kept and restored over a filesystem update, and at each start the log says which of three cases it was: saved flag PWM resumed, saved flag off, or no saved flag. (ref: TASK-3178)
- **PWM pauses through a full heating-off** (cold cutoff, all valves closed, summer simmer) and continues with the next ON phase after the off time, instead of restarting in continuous mode. A restart of the gateway inside such a pause still comes back in continuous. The end-of-cycle verdict can still end the pause in continuous. Follow-up: the pause saves the flag as off in its own pass, and the log says "first ON phase" when PWM was entered just before. (ref: TASK-3255, TASK-3260)
- **Home Assistant sees the SAT settings early.** While SAT is held back (first 60 s after a boot, no boiler reply, no outside temperature yet) the fixed `sat/*` settings are published once; run-time values stay unpublished until SAT controls. (ref: TASK-3129)
- **New topic `sat/outside_src`** (sensor, weather or none) in the SAT status and as a retained MQTT topic, so you can see where the outside temperature came from. No change to control. (ref: TASK-3254)

### Flash tools

- **`flash_otgw --migrate --host` checks the board.** It refuses before any write when the board on USB does not have the MAC address of the unit at `--host`, when more than one USB port is possible and none was named, or when the unit reports no MAC. The backup is taken before the check. (ref: TASK-3258)
- **The esptool download is checked.** `flash_otgw.bat` downloads esptool without PowerShell (`curl.exe`, `certutil.exe`, `tar.exe`; Windows 10 1803 or later) and both flash tools check the archive against a pinned SHA-256. The pin is the hash of the file as first downloaded (trust on first use): it catches a later swap, not a file that was wrong from the start. `--migrate` also saves and restores the PWM flag file. (ref: TASK-2966, TASK-3178)

### Everything else

- 32 more task numbers in this range are documentation, tests, bench notes, a read-only Discord watch script for the maintainers, and task administration. They change nothing you can see.

---

## Breaking changes

- **The SAT Thermal comfort model is removed** (ref: TASK-3180). SAT now regulates on the measured room temperature in every path. Removed: the settings `SATthermalcomfort` and `SAThumiditytimeout` (a stored value is ignored), the MQTT command `sat/humidity`, the REST route `POST /api/v2/sat/humidity`, the REST and status keys for thermal comfort and humidity input, the topics `sat/thermal_comfort`, `sat/humidity_timeout_s`, `sat/humidity`, `sat/humidity_valid`, `sat/summer_simmer_index` and `sat/summer_simmer_perception`, and the matching web labels. Retained copies of these topics on your broker are emptied. If a Home Assistant entity or an automation uses one of them, it goes unavailable. Kept: the summer cutoff, `sat/ble_humidity` and the weather humidity (display only).

---

## Known issues

- **A unit with little free memory (about 20 KB free, largest block under 8 KB) can fail to load the SAT page for a while.** `sat/status` answers 503 "low heap" and the page shows "Couldn't load SAT status". The fix is open (TASK-3179, AC5) and planned for the next beta.
- **Four browser tabs at once:** the page limit on parallel requests with four tabs open has not been verified (TASK-3109).
- **8 web clients at once** stalled a board without extra memory in 11 of 12 bench rounds on earlier builds. The new memory rule was checked on the bench for what it reports, not yet against the stall itself (TASK-3230).
- Memory dips, web socket and MQTT keepalive trouble on a board without extra memory (TASK-3024, TASK-3200), a rare restart after reading the crash log (TASK-3168), and a web interface that can be unreachable for up to about 3 minutes after a severe low-memory event (TASK-3025, TASK-3119, TASK-3123) stay as in beta.537.
- **Translations:** the German and Greek wording of the new texts has not been reviewed by native speakers.
- Remote telemetry: on a board without extra memory the switch can show on although nothing is sent; the card shows the reason (TASK-3214, TASK-3027).

## Not verified yet, in plain words

- **No soak of 24 hours** and no run on macOS. The release build has had the one-hour soak of the beta process only.
- **SAT with a real boiler** is still not seen on this build. The PWM pause and the PWM flag after a filesystem update were checked in host tests and on bench units without a boiler.
- **The self-tune from beta.537** still has no field data (TASK-3239).
- **The web page changes** have host tests that fail on the old code and pass now. Some were looked at on a bench unit (the location dialog, the Open-Meteo credit); the Credits page, the OpenTherm log time stamps and the phone layout of the telemetry card were not confirmed on a unit by the writer of these notes.
- **The Linux and macOS flash tool** was not run end to end, and the esptool pin is trust on first use.
- **The cap of 4 parallel requests:** on a unit with about 20 KB free the rule answers 1, so four at once is not shown on that unit.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.
