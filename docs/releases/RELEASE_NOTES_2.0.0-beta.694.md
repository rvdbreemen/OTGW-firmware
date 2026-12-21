# OTGW-firmware v2.0.0-beta.694

> **Disclaimer: this is a beta of 2.0.0.** It is not a stable release. The soak of this beta is shortened to 15 minutes on one bench unit, a one-time decision of the maintainer on 2026-12-21 (normally it is 60 minutes); the result is posted with the release. Not tested: anything in this beta on a real boiler, the capture scripts on Windows, Linux or macOS with this build, a soak longer than 15 minutes, and a real customer unit. Several changes below have tests on the computer only and are marked as such. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the 2.0.0 build you run now.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. In this beta SAT gets one change in how it controls the boiler (a higher start value in the start-up window before the flame, TASK-3563), one new warning (TASK-3601), a diagnostics-only addition to the self-tune (TASK-3508, TASK-3518) and one removal: the 7-day curve advice is gone again (TASK-3483). SAT was not run on a real boiler with this build. If you do not use SAT, none of the SAT lines touch you.

## In short

- **What this is:** the first public beta after beta.642. It collects everything that landed on the development line since then, builds beta.643 to beta.694. Builds beta.643 to beta.693 were never public.
- **Who it is for:** anyone who runs the 2.0.0 betas on the OTGW Classic with an ESP32-S3 module.
- **How to update:** a unit that already runs beta.574 or newer updates through `/update` with the zip, as before. Save your settings first. Updating through `/update` with the flash zip keeps your settings. A USB flash that writes the filesystem resets every setting, and SAT is then off until you switch it on again, unless you save `settings.ini` first and use the `--migrate` step of the flash tool (`flash_otgw.bat --migrate --host <ip>`, or `flash_otgw.sh --migrate --host <ip>`).
- **Running beta.504 or older?** Do the one-time USB step first (`flash_otgw --migrate`, see the beta.522 notes). The update page refuses the image otherwise (TASK-3573).
- **Update page and Ethernet:** the safe-mode updater has no Ethernet driver. A unit that runs on a wired connection now gets a clear warning before it jumps into safe mode (TASK-3631).

## Which builds are in this beta

Beta.694 is the build you flash. The previous public beta is beta.642. Builds beta.643 to beta.693 were development builds and were not published. The 15 minute soak runs on the binary that is published. No overnight run is claimed for any build of this range.

## What is new, in plain words

Every change you or a tester can notice, since beta.642. One line each, with its task number.

### SAT

- **SAT lifts the control setpoint in the start-up window before the flame** (TASK-3563). Before the flame lights, while no return temperature is known yet, SAT now sends at least a pre-flame floor: the higher of the cold setpoint of your heating system and your "Minimum start setpoint", capped at the maximum setpoint. It only raises, and the floor ends when the flame lights. Hot water, the cold cutoff and the fault stop are unchanged. Tests on the computer only, not seen on a real boiler.
- **SAT warns when its control setpoint does not reach the boiler** (TASK-3601, GitHub issue 709). On a PIC board, a thermostat that sends no control setpoint gives SAT nothing to replace, although the PIC still accepts the command. When SAT is on, heating is on, the setpoint is 8 C or more and no such message passes for 120 seconds, a new MQTT topic `sat/cs_not_delivered` turns `true` and the web UI shows a warning. SAT then can only switch heating on and off. Tests on the computer only.
- **Self-tune keeps a history of its steps, for diagnosis only** (TASK-3508, TASK-3518). It records its last 16 steps, how many steps went the same way, the number of steps and direction changes, and a confidence value. You see it in `/api/v2/sat` under `curve_tune.steps`, on the MQTT topics under `sat/curve_tune/steps/`, and in the log. The tuner never reads these values. A manual change of the heating curve resets the run and the confidence, also when the tuner is off.
- **BREAKING: the 7-day curve advice is removed** (TASK-3483). The advice that came in with beta.504 is gone: the REST object `curve_tune.advice_7d` in `/api/v2/sat` and the MQTT topics `sat/curve_tune/advice_7d/state`, `days_with_data` and `coeff` are no longer published. A sensor of your own on those topics shows unavailable. The firmware created no Home Assistant entity for them, so nothing there needs cleaning up. The hourly self-tune stays as it is. Tests on the computer only.

### Home Assistant and MQTT

- **The daily discovery heal announces only OpenTherm IDs that were seen on your bus** (TASK-3579). Before, it re-created retained Home Assistant configs for IDs your bus never carried. "Republish all" still announces everything.
- **Orphan discovery configs are cleaned up once after boot** (TASK-3582, TASK-3612). Retained Home Assistant configs for IDs your bus never carried are cleared, one at a time, and it runs once. `POST /api/v2/discovery/cleanup` starts it by hand and `GET /api/v2/discovery` shows the state.
- **Thermostat flags (ID 6) are published again after their discovery config exists** (TASK-3580). Most thermostats read ID 6 only around boot, so the first value went out before Home Assistant knew the entity. The stored value is now sent about 5 seconds after the config and after every republish-all.
- **New setting "HA force_update" for the room and outside temperature sensors, off by default** (TASK-3581). When on, Home Assistant records a steady value as a fresh reading. It is meant for Home Assistant consumers outside this firmware; the built-in SAT does not need it.

### Remote telemetry

- **The maintainer can stop and resume one gateway from the server** (TASK-3213). A stopped gateway keeps polling about every 15 minutes, captures nothing for the upload and sends nothing. Records captured before the stop are sent after the resume. A paused or blocked gateway retries up to every 15 minutes instead of every 60. The health report (`/api/v2/health`) gains `stopped`, `blocked` and `poll_minutes` in its remote telemetry part. The web UI does not show the stopped state yet (TASK-3591). Tests on the computer only.
- **A long outage backs off longer, and catch-up is paced** (TASK-3516). When the service does not answer, the retry wait grows up to half of the unit's buffer time (between 15 and 240 minutes), and only a stored record resets it. After a pause the unit sends at most 5 records at once, then one every 2.5 seconds. Every unit draws its own random wait.
- **A catch-up burst uses one TLS connection** (TASK-3615). Five records go over one reused connection instead of five handshakes. Tests on the computer only; a field check of the reuse is still open.
- **On a board without extra memory (PSRAM) the upload opt-in reads back as off** (TASK-3214). Settings and the health report no longer show it as on there.

### OpenTherm and the PIC

- **The OT-Direct engine keeps running when the network is down** (TASK-3521). On an OT-Direct unit a WiFi loss used to stop every master frame for about a minute (or until WiFi returned, with the setup portal switched off). The engine now runs without a network. Tests on the computer only: the bench run with the network switched off is still open.
- **MQTT, WebSocket and webhooks go silent when the link drops, and in the access point fallback** (TASK-3617). Data is only sent over a real connection through WiFi or Ethernet. When the link drops MQTT is disconnected and open WebSocket connections are closed; a webhook send cut off by the link loss is sent again with the current state when the link is back. The web server keeps serving over the access point. Tests on the computer only; still in progress.
- **Boot no longer waits for WiFi** (TASK-3618). After a power cut the unit no longer waits for a router that is not back yet, so the OT-Direct engine can start at once; the WiFi connection continues in the background and the setup portal no longer blocks the start. Tests on the computer only; still in progress.
- **OT-Direct transmit edges are timed from fast memory** (TASK-3620). The transmit timer writes the pin and reads the time without calling code from flash, and its interrupt runs at a higher priority, to tighten the spread of the transmit bit time. A flash write or a masked interrupt can still delay an edge. Tests on the computer only; the bench measurement is still open.
- **The thermostat's own TSet is no longer shown as the canonical TSet when a PIC answer arrives between a request and its reply** (TASK-3578). The pairing now survives a line such as the answer to a CS= refresh.
- **The firmware's own PR= polling pauses while a client is connected on port 25238** (TASK-3584). Those answers broke the command matching of tools such as pyotgw. The first PR=M still runs, and the cycle resumes when the client leaves.
- **Configured PIC boot commands such as C2= and H2= are no longer skipped as invalid** (TASK-3480, GitHub issue 713).
- **A malformed PS=1 summary field no longer overruns a buffer** (TASK-3114). Values outside the range -128 up to, not including, 128, nan and inf are rejected.

### Hardware boards and Ethernet

- **The board-mode setting is now called "Hardware board" and has an option for DIYLESS shields on a LOLIN S3 Mini** (TASK-3525, TASK-3524, TASK-3523, TASK-3531). Options: Auto-detect, OTGW Classic (LOLIN S3 Mini), OTGW Classic Pro, the combined board, and DIYLESS shields. When auto-detect finds no PIC on a LOLIN S3 Mini, a note asks you to choose, because a silent Classic and DIYLESS shields look the same. A wrong choice leaves the gateway not working until you set it back; the change takes effect after a reboot. The DIYLESS option reports the hardware type `diyless-s3mini`. Not seen on real DIYLESS hardware.
- **The module type is read from the chip's eFuse, not guessed from extra memory** (TASK-3528, TASK-3521). `/api/v2/device/info` shows `chip_model` and `chip_model_est`.
- **Start-up: the board-mode hint no longer touches flash on the boot path** (TASK-3537). It sits in RTC memory now. This answers a silent start seen once on a bench build; the cause of that hang is not known. After a power-on the hint is empty, so a DIYLESS board runs its early probe once.
- **A unit that fell back to the access point and then moved to Ethernet no longer says "AP Mode"** (TASK-3630). Before, the device info, the REST answer and the display kept the access point state on a wired unit. Tests on the computer only; the check on a unit is still open.

### Web UI

- **The update page warns wired units before the safe-mode jump** (TASK-3631). The safe-mode updater joins the stored WiFi or opens its own access point after 30 seconds, and does not come up over Ethernet. A wired unit sees that on the Advanced restart box and its confirm; a WiFi unit does not. Tested against a simulated gateway in Chrome; not on a real wired unit.
- **Italian web UI** (TASK-3565, TASK-3566). Machine translated and not reviewed by a native speaker; consent texts stay English. It does not fit on the unit, so the browser fetches it from the project's GitHub Pages after you pick Italian in the language menu (marked "online"). Without internet the page stays in English. Dutch, German and Greek stay on the unit.
- **Fonts load from the OTGW site, with system fonts as fallback** (TASK-3570). The page asks the project site for Inter and JetBrains Mono; without internet it uses Arial/Helvetica and Courier New/Consolas. Your browser makes one automatic request to that site per page load.
- **The old PIC 4.3 image is gone from the unit's file system** (TASK-3568). It took 28 KiB and nothing used it.
- **Settings no longer shows "Locationlat" and "Locationlon" as raw rows** (TASK-3484). The Location card reads and writes the new location keys.
- **Every cell of the Monitor OT support grid prints its message ID** (TASK-3488), with readable contrast in each theme and a smaller font on narrow screens.
- **The Home schematic puts the setpoint line on its own row** (TASK-3520), so "set 20.5 (thermostat 20.5)" is no longer cut off.

<!-- SAT changes in this beta, register entries (internal): TASK-3563 entry 681; TASK-3483 entry 675; TASK-3601, TASK-3508, TASK-3518 none named in the commit bodies. -->

## Breaking changes

- **The 7-day curve advice is removed** (TASK-3483): REST `curve_tune.advice_7d` and the MQTT topics `sat/curve_tune/advice_7d/*`. See the SAT section.
- Otherwise none known in this range: no other setting, REST key or MQTT topic is removed or renamed. New: the setting "HA force_update" (off by default), the value 4 of "Hardware board", the REST fields `curve_tune.steps`, `stopped`, `blocked`, `poll_minutes` and `chip_model`, the MQTT topics under `sat/curve_tune/steps/` and `sat/cs_not_delivered`, and the endpoint `POST /api/v2/discovery/cleanup`.

## Left out of the lines above, and why

Every task id in `git log v2.0.0-beta.642..origin/dev -- src/ scripts/ build.py platformio.ini` is in a line above or named here.

- **Tests, scripts and checks only, no change in the firmware:** TASK-3460, TASK-3462, TASK-3513, TASK-3514, TASK-3509, TASK-3515, TASK-3529, TASK-3538, TASK-3590, TASK-3592, TASK-3593, TASK-3603, TASK-3610, TASK-3614, TASK-3493 and the status report script.
- **Code that is not wired in yet:** TASK-3339 (boot decisions for Ethernet first, header and host tests, no change in behaviour; the second step only moves code into one function).
- **Named in a commit text only, or carried by the lines above:** TASK-3521 and TASK-3617 (also named by the epic commit with TASK-3618 and TASK-3620), TASK-3583, TASK-3221, TASK-3445.

## Not verified yet, in plain words

- **Soak:** shortened to 15 minutes on one bench unit by a one-time decision of the maintainer on 2026-12-21, instead of 60. The result is posted with the release. No build of this range ran overnight.
- **Nothing in this beta was run on a real boiler.** The SAT start-up floor and the SAT warning have tests on the computer only.
- **Network loss, boot without WiFi, OT-Direct transmit timing, the stop and resume of a gateway, the reused upload connection and the Ethernet state after an access point start** are tested on the computer only. TASK-3521, TASK-3617, TASK-3618 and TASK-3620 are still in progress, TASK-3630 has its unit check open (acceptance criterion 2).
- **The update page warning for wired units** (TASK-3631) was tested in Chrome against a simulated gateway, not on a wired unit.
- **The DIYLESS option and the eFuse module detection** are not tried on real DIYLESS hardware, and a unit start after the board-mode hint change is not part of this beta's evidence.
- **The Italian pack** was not loaded from the live Pages site in a real browser by us.
- **Not tested:** the capture scripts on Windows, Linux or macOS with this build, a soak longer than 15 minutes, a real customer unit.

## Known issues

- On a unit without extra memory, two web pages open at the same time plus other requests can bring the memory low for a moment; the unit recovered by itself in our test.
- **A board without extra memory can answer 503 when many requests arrive at once** (TASK-3506, open). The web page retries.
- **OT-Direct, gateway mode:** a thermostat that never asks for or writes the hot water setpoint (ID 56) or the maximum flow setpoint (ID 57) and leaves no free slot never passes SW= or SH= to the boiler (TASK-3569). Data-IDs that the thermostat never asks, such as ID 18, can stay empty although they show in master mode; the discovery mode that would ask for them is decided but not built (TASK-3560).
- **OT-Direct:** a reply on the slave line can be dropped when the loop runs within 500 microseconds of sending it. Found by code review, not seen in the field (TASK-3536).
- The known issues of beta.642 stay open, see its notes: the update from beta.629 with the GitHub option, the Follow thermostat row (TASK-3487, planned for 2.1.0) and the fault stop decisions (TASK-3386).

## Release binary soak

The published binary runs a soak of 15 minutes on one bench unit with extra memory, shortened from 60 minutes by a one-time decision of the maintainer on 2026-12-21. The result is posted on the release page once the run has finished; this file does not claim one.

## How to report

A GitHub issue or the Discord support channel, with the version (`/api/v2/device/info`), what you did, what you saw and a capture. Never paste `settings.ini`.

Which way to send us data: on a board with extra memory (PSRAM), uploading to the remote service is the preferred way. It is optional and stays off until you say yes. The capture script from the flash zip also stays possible. On a board without extra memory there is no upload option and the capture script is the way. The capture tools are also loose downloads on the release page, next to the flash zip: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Put all the files in one folder: `otgw_capture.py` finds the wheel next to itself.

Please save your settings before you update.
