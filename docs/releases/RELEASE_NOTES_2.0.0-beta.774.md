# OTGW-firmware v2.0.0-beta.774

> **This is a beta, not the stable release.** It follows the first release candidate (beta.767) and brings four changes in the web page, two of them repairs of problems reported on GitHub, and a better calculation of the boiler power and energy in SAT. The known problems of the release candidate are still there, listed below. This build ran twice for 60 minutes on one OTGW Classic S3 without a restart. In the first run 2 of 121 requests got no answer and we do not know why. In the second run all requests were answered, but our memory check gave a warning, see "What was tested". A long run has not been done. Nothing in this build was tested on a gateway with a network cable. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the build you run now. If your 1.x gateway does what you need, stay on 1.x.

**Do you use SAT? The energy counters and the gas estimate can rise faster from this build, often several times.** SAT now also counts the heat of a boiler that burns at its lowest output. Your boiler does not use more because of this. The old totals are not reset, so you cannot compare the days before and after the update.

Two hardware configurations are supported, with one flash zip: the OTGW Classic with an ESP32-S3 module (LOLIN S3 Mini), and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field.

**DIYLESS shields on a LOLIN S3 Mini: do not update over the web, also not for the step to this version.** The build you run now may not stop you. Read "DIYLESS boards" below first.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. This build changes no SAT control rule. It does change the power and energy figures that SAT reports, see "SAT: boiler power and energy" below.

## What we ask you to try

- **The web page on a phone or tablet:** lock the phone or switch to another app, come back after a minute: is the live link back at once? Tell us the phone and the browser.
- **OTGW32:** does the connection diagram show your thermostat the way it really is connected? Tell us the mode your gateway runs in.
- **First-time setup and remote telemetry:** is it clear why the page asks for a location, and could you say no?
- Run it as your normal gateway for some days and tell us if it restarts, drops off the network or stops talking to the boiler.
- **OTGW32 on a network cable:** does the gateway stay reachable for days? Pull the cable and put it back: does it come back, on WiFi and then on the cable? If it went silent, wait at least 15 minutes before you remove the power, then save the page `/api/v2/device/info` and send us only the lines that start with `eth_`, by direct message.
- **OTGW32 or another board without extra memory:** load the web page a few times after a restart: is the gateway unreachable, and for how long?
- **SAT users:** look at the SAT power while the boiler burns low: is it close to the lowest output in the data sheet of your boiler? Tell us the boiler type and both numbers.
- **SAT users:** watch whether the boiler flow temperature follows what SAT asks.
- **Updating:** tell us which way you updated and whether your settings were still there.

## What is new since beta.767

**SAT: boiler power and energy.** With SAT off you notice nothing of this.

- **SAT now counts the heat of a boiler that burns at its lowest output.** Many boilers report 0 % there, and SAT counted that as 0 kW, although the boiler was burning. From this build the energy counters and the gas estimate rise faster, often several times. The totals are not reset, and the days before the update stay too low. So a higher number after the update does not mean that your boiler uses more (ref: TASK-3730).
- **SAT uses the lowest and highest output that the boiler itself reports.** Did you fill in a boiler capacity other than 24 kW, then your value stays in use. When the boiler reports no lowest output, SAT estimates it at 20 % of the highest (ref: TASK-3730).
- **New setting for the lowest output of your boiler in kW.** 0 means unknown. You do not have to fill it in. You find it in the SAT settings under "Extras", in the card "Other", as "Boilerminpower", for now without a unit or a help text. Saving it and loading the page again keeps the value. Anything outside 0 to 100 is changed without a message: 150 becomes 100 and -5 becomes 0, and the page shows that only after you load it again. Over MQTT and the API it is called `boiler_min_power`. For an on/off boiler, set it equal to the highest output. Some boilers may report the modulation as a percentage of their maximum; the new figure is then too high. For such a boiler, set it to 0.1 (ref: TASK-3730).
- **The SAT power goes to 0 when SAT stops.** Before, it kept its last value. The time that SAT stood still, and the heat of a simulation, are no longer added to the energy counters (ref: TASK-3736).

**Web page.**

- **The live link comes back at once when you return to the page.** After you unlocked a phone or switched back to the browser, the page could show "Disconnected" for a while although the gateway was fine. It now reconnects as soon as the page is visible, and the status changes at the moment the connection changes (GitHub #746, ref: TASK-3731).
- **OTGW32: the connection diagram no longer shows a thermostat that is not there.** The thermostat link followed the boiler. It now looks at the thermostat itself. In gateway and monitor mode a missing thermostat shows as disconnected. In master, bypass and loopback mode it shows grey, "Not connected", and does not count as a problem. In bypass mode a thermostat can be wired straight to the boiler; the gateway cannot see it then. On the OTGW Classic nothing changes here (GitHub #747, ref: TASK-3732).
- **The first-time setup always has a location step, and remote telemetry asks for a location first.** Is a location already set, then you only confirm or change it. If you choose "Not now", remote telemetry stays off and you can still decide later. If remote telemetry is already on without a location, it keeps running and the page asks for one at each visit. "Do not use a location" can only be chosen while remote telemetry is off. Remote telemetry gets the location rounded to about 11 km (ref: TASK-3342).
- **Tap a label in the header to read what it means.** The simulation and telemetry labels only had a tooltip, which a touch screen never shows. A tap now opens the explanation. A tap next to it or Escape closes it (ref: TASK-3623).

Do you come from beta.750 or older? Then also read what the first release candidate changed, mostly for a network cable, WiFi setup and the update page: [notes of beta.767](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.767).

## How to update

Save your settings first.

- **From a 2.0.0 beta (beta.522 or later):** open `/update`, give it the flash zip and press **Update**. Your settings are kept. Not on a DIYLESS board. On a cable without saved WiFi, read the next section first.
- **From beta.504 or older:** one USB step first, `flash_otgw --migrate --host <ip>`. DIYLESS boards: see "DIYLESS boards".
- **From 1.x:** fit a LOLIN S3 Mini in place of the Wemos, then flash over USB with `flash_otgw`.
- **Over USB with the flash tool, option 1 (Update),** the WiFi login is kept and all other settings are reset. Put your `settings.ini` back afterwards.

Do not flash the PIC over WiFi with OTmonitor.

## A gateway on a network cable with no saved WiFi

The safe-mode updater has no Ethernet driver, so the update goes in two passes. You need a laptop or phone with WiFi that has the files. Without such a device, update over USB with `flash_otgw`.

1. Unpack the flash zip on that laptop or phone. Keep the zip too.
2. On the cable, open `/update`, choose the flash zip and press **Update**. The gateway goes into safe mode.
3. Wait about half a minute. The gateway opens its own WiFi network, named after the gateway with `-safeboot` at the end (by default `OTGW2-safeboot`). Join it and open `http://192.168.4.1/`.
4. **First pass:** choose the `.ino.bin` file there (not the zip, not the littlefs or merged image) and press **Upload**. If you set an admin password, the page asks for it. The gateway restarts with the new firmware.
5. **Second pass:** back on your normal network, open `/update` on the gateway's cable address again, choose the same flash zip and press **Update**. Now the web files are installed.

Do not remove the power while a file is being uploaded. We have not tried these steps on a gateway with a cable.

## DIYLESS boards

On board mode DIYLESS a software restart can leave the gateway unresponsive until you remove the power. While it is unresponsive the boiler no longer gets commands from the gateway and can heat by its own rules. The cause is not solved (GitHub #738). This build does not restart by itself on this board and refuses a restart or update from the web page.

To update, to this version and later:

1. Download `settings.ini` from the file explorer.
2. Run `flash_otgw` from the flash zip over USB and choose **1, Update**. On a board that already runs beta.522 or later, do not use `--migrate`: the tool then says that updates now work over WiFi, and that is not true for this board.
3. Unplug the USB cable and remove the power for 10 seconds. Without this step the gateway can stay silent after the flash.
4. Put `settings.ini` back, or choose DIYLESS again under Settings, and save. Until the board choice is back, the protection is off.
5. Wait 10 seconds, then remove the power for 10 seconds again. Now the choice counts.

A crash, a watchdog reset or the reset button can still leave the board hanging; remove the power for 10 seconds. The restart at the end of a USB flash is done by the flash tool, not by the gateway. The DIYLESS board choice exists since beta.651. If your LOLIN S3 Mini still runs beta.504 or older, run `flash_otgw --migrate --no-backup` over USB once. The WiFi login is kept, all settings go back to their defaults. Then follow steps 3 to 5: remove the power, choose DIYLESS under Settings, and remove the power again. We have not tested this protection on a real DIYLESS board.

## Breaking changes

Since beta.767: no setting or command changed, but the SAT energy counters and the gas estimate rise faster from this build, see "What is new". In the energy graphs of Home Assistant you cannot compare the days before and after the update. The gas sensors in m3/h do not change.

- **From a beta older than beta.732:** the `DP=`, `RS=` and `RM=` commands changed, and the update can erase the SAT self-tune history once. Read the beta.732 notes.
- **From 1.x:**
  - ESP32-S3 only; first install over USB.
  - Pin numbers differ: set the Dallas, S0 and output pins again after you restore a 1.x `settings.ini`.
  - The default MQTT unique id contains the MAC address, and the new module has another one. Restore your 1.x `settings.ini`, or copy the unique id, to keep your Home Assistant entities.
  - The default hostname is `OTGW2` for new installs and after a settings reset.
  - The classic web interface is gone; the file explorer is the recovery page.
  - Port 25238 is off by default, as in 1.x. Switch it on if you use OTmonitor or the Home Assistant `opentherm_gw` integration.

The full list is in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0-beta.774/docs/BREAKING_CHANGES.md).

## Known issues, most serious first

- **With the web page open, a request can be refused for lack of memory.** In a test of beta.767 on an OTGW Classic S3 with an extra page open, two requests were refused; in a repeat without that extra page none. The page can miss an answer at that moment; the gateway did not restart. This build uses 8 bytes less fixed memory than beta.767; that test was not repeated.
- **Boards without extra memory (no PSRAM): loading the web page can use almost all free memory.** Pages then stay empty or incomplete, requests fail, and the gateway can drop off the network for minutes (ref: TASK-3710).
- **Boards without extra memory: after a page load shortly after a start the gateway can answer nothing for 1 to 4 minutes and then come back.** The cause is not found (ref: TASK-3704).
- **OTGW32: connect the thermostat before you power the gateway.** A user reported on beta.750 that the communication does not start correctly when the thermostat is connected later. Without a thermostat at the start, the gateway chooses master mode by itself. If you connect a thermostat later, it stays in that mode and keeps sending its own messages next to those of the thermostat. This build does not change that. What to do: with the thermostat connected, remove the power of the gateway and connect it again. We expect that this helps when you did not choose master mode yourself; we have not tested it. You can also do it without removing the power: go to Settings > OT-Direct mode, press "Switch to gateway" and then "Save settings". If you chose master mode yourself, there is no such button: choose "Gateway" in the list and press "Save settings". The page can keep saying "Running now: Master" until you load it again, while gateway mode already runs. We tested these steps on a test gateway without a thermostat, not yet with a real one.
- **OTGW32 in master mode: keep the "Message interval" (`MI=`) at 795 or lower.** From 800 up the gateway only sends the status message. The boiler temperatures are then no longer read, and SAT stops after a minute. The default is 100, so this only concerns you if you changed it. We found this in a test on a computer with the real code and have not tried it on a gateway.
- **OTGW32 on a cable: one tester saw the gateway drop off the network completely** until the power was removed. We could not repeat it.
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. The cause is not known.
- **DIYLESS boards: a restart can leave the gateway unresponsive**, see "DIYLESS boards".
- **"Reset Wireless" can crash the gateway.** You clear the saved WiFi with this button in the web page while the gateway runs on WiFi, and the page stops answering. We saw this once, in one try. The gateway restarted by itself, the WiFi was cleared and the setup network came up. What to do: wait a minute, then look for the setup network. If it does not appear, remove the power for a few seconds and connect it again. On a DIYLESS board we expect that it can stay unresponsive until you do that (ref: TASK-3759).
- **OTGW32 on a cable with no saved WiFi: when the cable is lost, the WiFi setup page does not open.** The gateway opens its own access point instead. To get the setup page, restart the gateway without the cable (ref: TASK-3485).
- **SAT: a lower temperature asked by SAT does not always reach the boiler.** One user saw the boiler stay at the old, higher value on an early beta. A warning was added; the repair is not built. Watch your flow temperature when you start to use SAT.
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.
- **Type decimals with a point, not a comma.** A tester reported that a setting typed as `0,69` does not keep that value. You get no message, and the page can keep showing what you typed until you load it again. We expect that the gateway drops everything after the comma, or uses the lowest value it allows. This also concerns heating settings, such as the heating curve coefficient and the preset temperatures. What to do: type `0.69`, load the page again and check the value. Did you use a comma before, then check those settings now (ref: TASK-3733).
- **With a fixed WiFi address, an update from the web page can stop after the restart.** The small updater program does not use the fixed address; it asks your router for one. The page then says "The updater did not answer at this address within a minute". Nothing has been written at that moment. Choose one:
  - Go back: remove the power and connect it again. The old firmware starts, on the fixed address.
  - Finish the update: look up the gateway's new address in your router and open it. You see a page named "OTGW safeboot". Unpack the flash zip and upload the `.ino.bin` file there, not the zip itself. The gateway then returns on its fixed address. Open `/update` there and choose the flash zip again; now only the web files are installed.
  - Update over USB.

  Do not remove the power while a file is being uploaded.
- **With a hostname longer than 23 characters, the updater's own WiFi network is expected not to appear.** You need that network when you update a gateway that has no saved WiFi or cannot reach it, for example with the cable steps above. We have not tested this. What to do: before you update, make the hostname 23 characters or shorter. The default name `OTGW2` is fine. Are you already waiting for that network, then remove the power and connect it again: the old firmware should start. Or update over USB (ref: TASK-3735).
- **OTGW32: a thermostat that sends nothing for more than 30 seconds** shows as disconnected in gateway and monitor mode, until its next message. We have not tried this with a real thermostat (ref: TASK-3732).
- **SAT: the new setting "Boilerminpower" has no unit and no help text yet.** You find it under SAT > Settings > Extras. It is the lowest output of your boiler in kW; 0 means unknown. Type decimals with a point, not a comma (ref: TASK-3730).
- **Right after you open the page, the header can briefly say "1 connection issue" instead of "checking…".** This happens when the live connection does not succeed at the first try. The message goes away by itself as soon as the connection is made, usually after about 5 seconds. If it stays, the live connection really is down. We saw this in a browser test with a simulated connection, not on a real gateway (ref: TASK-3731).
- **The rule "location before remote telemetry" is in the web page only.** A program that uses the API can still switch remote telemetry on without a location (ref: TASK-3342).
- **OTGW32: when the gateway opened its own WiFi network and then takes over on a cable,** the display and the settings page can keep showing the old state, and the clock may not be set.
- **When you plug in a network cable while the gateway runs on WiFi, it may restart once in rare cases.** After the restart it should come up on the cable.
- **Boards without extra memory: switching the weather fetch or a webhook on later can fail** when the free memory is too broken up. The gateway tries again every minute. If it still does not work, restart the gateway. `/api/v2/device/info` shows it as `webhook_task_failed`.
- **Opening a USB serial program can restart the gateway.** That is a reset over USB, not a crash. `/api/v2/device/info` then shows "USB reset (host)" as the last reset.
- **The built-in update from the web page can stop halfway.** If it does, upload the flash zip on `/update`, or flash over USB.
- **With Bluetooth scanning on, WiFi can lose packets** and an update of the web files can fail. Switch BLE off while you update.
- **With remote telemetry on**, the answer to a command sent over port 25238 can be part of the recording.

## What was tested, and what not

- **This build** ran twice for 60 minutes on one OTGW Classic S3 with extra memory, without a restart or a crash. First run: 2 of 121 requests got no answer, more than 40 minutes apart; the cause is not known. MQTT was connected at every check that got an answer. Second run: all 120 requests were answered and MQTT stayed connected. In that run our memory check gave a warning: the largest free piece of memory became smaller for short moments. It came back to its normal size each time. Over both runs it never went below 12276 bytes; our limit is 8192. We think that a short remote telemetry connection, about once a minute, causes these dips, but we have not measured that.
- **SAT power and energy** were tested on a computer with the real code, and on a test OTGW32 with replayed boiler messages: at 0 % the power was the lowest output of the boiler, it went to 0 when SAT stopped, and the energy did not jump when SAT started again. That test had no real boiler. Hot water and the gas estimate were tested on a computer only, and Home Assistant itself was not tried.
- **The four changes in the web page** were tested with the real page code on a computer, partly in Chrome. On a test OTGW32 without extra memory they also ran in a browser: the live link was back within a tenth of a second after 72 seconds away, where the page of beta.767 took about 7 seconds; the connection diagram followed a replayed thermostat in gateway mode and stayed grey in master mode without one; the location question came before the telemetry question, with imitated answers from the gateway because that board has no remote telemetry; and the simulation label opened and closed on a tap. We tested these four on beta.772, the build before this one; its web page is the same apart from the version number. On an OTGW Classic S3 with remote telemetry on, the telemetry label opened and closed on a tap. The location question came first there too, but with imitated answers: we did not switch the telemetry of that gateway off.
- **Not tried:** the location question on a gateway that really has remote telemetry off, the live link on a real phone, the connection diagram with a real thermostat. The new Dutch, German, Italian and Greek texts were not read by a native speaker.
- **Not verified:** nothing in this build was tested on a gateway with a network cable. The recovery of a silent cable was tested on a computer only. We make no promise that it ends a hang.
- This build has not run at any user before this release.
- **Not tested:** a run longer than 60 minutes on the test bench, the DIYLESS protection on a real DIYLESS board, the two-pass update on a cable, SAT on a real boiler or heat pump with this build, and how the memory behaves over many hours.

## How to report

Open a GitHub issue or ask in the Discord support channel, with the version (only the version line from `/api/v2/device/info`; the rest of that page is private), what you did, what you saw and a capture. Never post your `settings.ini`. On a board with extra memory (PSRAM) remote telemetry is the preferred way; it stays off until you say yes. The capture script stays possible there. On a board without extra memory there is no telemetry option and the capture script is the way.

The capture tools are in the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder.
