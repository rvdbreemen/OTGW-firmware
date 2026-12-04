# OTGW-firmware v2.0.0-beta.535 Release Notes

**Release date:** 2026-12-04
**Branch:** dev
**Build:** 2.0.0-beta.535 (the githash is in the asset names)
**Compare:** [v2.0.0-beta.522...v2.0.0-beta.535](https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.522...v2.0.0-beta.535)

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release and it has had no long field runs. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now, so you can flash it back over USB. A 1.x zip does not run on an S3 Mini.

> **SAT (the Smart Autotune Thermostat) is experimental and off by default.** This beta changes nothing in how SAT controls the boiler.

## In short

- **What this is:** a small beta after beta.522. Web page fixes for phones, Dutch, German and Greek texts for Remote telemetry, a new update chip link, and a safer flash tool for Windows, Linux and macOS.
- **Who it is for:** anyone who runs the 2.0.0 betas, most of all if you open the web page on a phone or use the USB flash tool.
- **How to update:** there is no new flash layout in this beta. A unit that already runs beta.522 updates through `/update` with the zip, as before. If you run beta.504 or older, the USB step of the beta.522 notes still applies first.
- **What is not tested:** see "Not verified yet, in plain words".

## Which builds are in this beta

This beta is **build beta.535**. The previous public beta was beta.522. Since then six builds changed firmware or web page files and are in this beta: beta.524, beta.525, beta.526, beta.531, beta.534 and beta.535. The other numbers in between were internal builds and were never published.

In all there are 130 commits since beta.522. Most are tests, tools, documentation and build checks and are not listed. What you can see or feel is listed below, each with its task number.

---

## What is new in this beta, in plain words

### Web page on a phone

- **Monitor graph is readable on a phone** (TASK-3125). On a card narrower than 700 px the axis text is now 10.5 px on the screen at any width from 320 to 667 px. Before, it shrank to about 4 px on a 375 px phone. The desktop view is unchanged.
- **No overlapping time labels** (TASK-3248). On a narrow card the time axis of the 4 hour and 24 hour windows prints fewer labels, so they no longer print on top of each other (checked at 320 px).

### Update chip and update page

- **The update chip has an Install link** (TASK-3242). When the header shows that a newer release exists, the chip now has an "Install" link that opens the update page (`/update`). The link only opens the page; it does not install anything by itself.
- **The setting reads "Show beta releases"** (TASK-3242, was "Also tell about beta versions"; Dutch "Bètaversies tonen", German and Greek too). It decides whether the chip also counts beta releases. The meaning is the same.
- **A new section on the update page** (TASK-3241). `/update` has an "Update from GitHub" section. Nothing is live behind it in this beta: no release is offered through it, so keep installing with the zip as before. It is mentioned here only so the new text on the page does not surprise you.

### Remote telemetry card

- **A board without extra memory (PSRAM) shows only the reason** (TASK-3214). The Remote telemetry card shows its title and one line saying why it is unavailable, and nothing else: no Experimental badge, no switch, no status, no ID. The header chip is hidden too, also when an earlier Yes was stored. The line is translated in Dutch, German and Greek.
- **Dutch, German and Greek texts** (TASK-3211). The Remote telemetry card, its header badge, status and error texts are translated. The question dialog itself and the full consent text stay in English in every language. The header badge keeps the words online and offline for the state of the upload.

### Texts

- **No em dashes in the web page texts** (TASK-3127). English, Dutch, German and Greek texts drop the long dash (the SAT title, the simulation badge, the file system usage line). The consent text is left as it was.

### Flash tool (`flash_otgw.bat` and `flash_otgw.sh`)

- **A bare run now asks first** (TASK-2968). Without a mode flag the tool shows a menu: 1 update (keeps WiFi and settings, the default on Enter), 2 factory reset, Q quit. Before, a bare run went straight to a factory erase. **A blank or new board needs choice 2.**
- **A factory flash asks you to type ERASE** (TASK-2968). Typing anything else cancels with nothing flashed. `--yes` skips only that question. `--update` and `--migrate` work as before; `--app` or `--fs` alone now count as an update. Without a terminal the tool refuses a factory flash instead of guessing.
- **The setup network is named in the closing text** (TASK-2968): `OTGW2-<MAC address>` (before it said OTGW-AP or OTGW-<MAC>).
- **Windows, PowerShell 7** (TASK-3220). `flash_otgw.bat` now unpacks esptool when started from PowerShell 7, and says "Could not extract esptool zip" when unpacking fails, not "did not contain esptool.exe". This is the item that was listed as a known issue in beta.522.
- **Windows exit code** (TASK-2996). `flash_otgw.bat` now returns its error code when it is called through `cmd /c`; before, a failure could return 0 there. Matters for scripts only.

### SAT

- **Nothing changed in SAT behaviour in this beta.** The 7-day advice and the underfloor idle stay as they were in beta.522. SAT is still off by default.

---

## Known issues

These stay as in beta.522 unless listed above:

- Memory dips, web socket and MQTT keepalive trouble on a board without extra memory, most on the OT-Direct bench unit; no restart or crash seen (TASK-3024, TASK-3200).
- On a board without extra memory the telemetry switch could show on although nothing is sent. The card now shows only the reason there (TASK-3214); the underlying stored value is not part of this fix (TASK-3027).
- On a board without extra memory (PSRAM), a test with 8 web clients at once made the unit stop answering web requests in some runs while the rest of the firmware kept running; the cause is not found and nothing in this beta changes it (TASK-3230).
- A rare restart after reading the crash log (TASK-3168). The web interface can be unreachable for up to about 3 minutes after a severe low-memory event (TASK-3025, TASK-3119, TASK-3123).

## Not verified yet, in plain words

- No soak longer than 1 hour on this build.
- The phone layout of the Monitor graph was checked on bench units in a test browser at several widths (TASK-3125 on one unit at 320 to 667 px, TASK-3248 on one unit at 320 and 375 px and desktop); neither on a real phone.
- The update page section (TASK-3241, beta.531, two bench units), the chip Install link and the setting text (TASK-3242, beta.534, one bench unit) were run on bench units and in a test browser. No published release has gone through the update page, because nothing is published for it.
- Dutch, German and Greek texts have not been read by a native speaker in this beta.
- The new flash tool menu and the ERASE question run in tests on Windows, Linux and macOS scripts; not tried on every computer set-up.
- SAT with a real boiler is still not seen.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.
