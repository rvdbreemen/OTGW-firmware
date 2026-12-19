# OTGW-firmware v2.0.0-beta.636

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release. This is a small beta: it changes the Credits page of the web interface and nothing else. Soak: 62 minutes on one bench unit with this binary, no restart, no crash log, MQTT connected, free memory flat. Its free-memory low-water mark fell from about 22.4 kB to about 15.1 kB in the first half hour and then stayed there, cause not known. Not tested: a long soak, other operating systems (macOS, Windows), and a real customer unit. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This beta does not change SAT behaviour. For the SAT changes of the previous beta, see the notes of beta.635.

## In short

- **What this is:** the beta after beta.635, built from commit abcfb37. It splits the Credits page into two cards and names Tim Steele (tjfs) as one of the OTGW makers. Nothing else rides along.
- **Who it is for:** anyone who runs the 2.0.0 betas on the OTGW Classic with an ESP32-S3 module.
- **How to update:** a unit that already runs beta.574 or newer updates through `/update` with the zip, as before. Save your settings first. Updating through `/update` with the flash zip keeps your settings. A USB flash that writes the filesystem resets every setting, and SAT is then off until you switch it on again, unless you save `settings.ini` first and use the `--migrate` step of the flash tool (`flash_otgw.bat --migrate --host <ip>`, or `flash_otgw.sh --migrate --host <ip>`).

## What changed since beta.635

Builds in this beta: beta.636 (previous public beta: beta.635).

### Web interface

- **The Credits page now has two cards** (TASK-3461). The card "OTGW makers" lists, in this order: Schelte Bron, Tim Steele (tjfs), George Ntellas (Sergeant D), Alex Wijn (Alexwijn), Nodo Shop and Ihor Melnyk. Tim Steele designed the hardware of the OTGW Classic board from Nodo Shop. The card "Software we build upon" lists Bert Melis (espMqttClient), Jens Fleischer (FSexplorer), RobR (the S0 pulse counter) and the line about the open-source libraries. Before, one card, "Built on", held all of them.
- The page is available in English, Dutch, German and Greek. The old text key for the card title is gone; three new keys carry the titles and Tim Steele's line in the Dutch, German and Greek packs.

### Everything else

- Plus the version bump of this build. No SAT, MQTT, REST or firmware logic changed.

## Breaking changes

- None known in this range.

## Known issues

- **Five brief uploads to the remote service failed on a bench unit running beta.635**, each one recovered at a later upload, and the unit counted no dropped or evicted data. The cause is not known yet. Two of the five ended as HTTP 0 after about 20 seconds.
- **Updating from beta.629 to beta.635 with the GitHub option on the update page can stop after the restart, with the web files not installed.** The page then says the unit is busy (HTTP 503). A web-files-only update recovered the unit; updating with the zip file works. Under investigation. We saw it in one run each so far, and we do not know yet whether it affects every unit. It happened on a unit with extra memory (PSRAM). It is not a change made in beta.636.
- One tester reported that updating from beta.629 with the GitHub option stopped on the first step of the update page ("The updater did not answer at this address within a minute") and needed a power cycle; updating with the zip file worked for them. Not reproduced on our bench yet, under investigation.
- **The Follow thermostat row in Settings may show the old value until you reopen Settings.**
- Memory dips and web socket or MQTT keepalive trouble on a board without extra memory (PSRAM), and a web interface that can be unreachable for a while after a severe low-memory event, stay as in the earlier betas.
- A board without PSRAM can answer 503 for a moment when many requests arrive at once. The web page retries.
- The Greek wording of the new Credits texts has not been reviewed by a native speaker. The Dutch and German wording was written by hand and has not been reviewed either.
- While a boiler fault stands, SAT sends CS=10 and CH=0 and leaves the PWM state as it was. A fault stop does not pause PWM in this build.

## Not verified yet, in plain words

- **Credits page:** rendering was checked in English, Dutch, German and Greek on one unit. The tests for the Credits page (14) and for the language packs (6 and 3) are green on the host.
- **Soak:** one bench unit (an ESP32-S3 board with 4 MB flash and no extra memory), the binary of this release, flashed over WiFi, 62 minutes with only a once-a-minute status read: no restart, no crash log, MQTT connected, no busy answers, free memory flat (about 35 to 39 kB). The free-memory low-water mark of that unit went from about 22.4 kB to 17.5 kB and then to 15.1 kB, each step in the first half hour, and stayed there; no browser test ran. The cause of those steps is not known, and one run does not show whether it repeats.
- **Not tested:** other operating systems (macOS, Windows), a long-run soak, a real customer unit.
- **Everything from beta.635 that was not verified there stays not verified:** the flow hand-back, the frost guard during a hand-back and the fault stop that ends a hand-back have host tests but no hardware scenario run, and the hardware output at boot is untested on real hardware with that output fitted.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.
