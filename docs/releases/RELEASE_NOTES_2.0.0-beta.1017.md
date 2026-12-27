# OTGW-firmware v2.0.0-beta.1017

> **This is the fourth release candidate (RC4) for 2.0.0. It is still a beta, not the stable release.** Since RC3 (beta.999) frost protection also works with a thermostat connected and with SAT on, SAT no longer sends the thermostat an old target temperature when you switch it on with "Push setpoint" and "Follow thermostat" both on, values that MQTT refused are sent again soon, and the gateway uses a WiFi connection that comes back at once while its own WiFi network is open. It still has known problems, listed below. This build ran for 15 minutes with the web page open, without a restart, on one Original OTGW with an ESP32-S3 module and on two OTGW32 gateways without extra memory. That is short. We did not test it with a network cable, a real thermostat or a real boiler. Expect bugs, and keep a way back: save your settings, and keep the flash zip of the build you run now. If your 1.x gateway does what you need, stay on 1.x.

**Do you let your house get colder than 6 °C on purpose, for example a holiday home? The gateway can now start the heating there, also with a thermostat connected.** Until now frost protection worked only without a thermostat and with SAT off. It needs a room temperature, starts at 6 °C and stops at 7 °C. There is no setting to switch it off. See "Breaking changes".

**Do you use SAT and does an automation or OTmonitor send commands to the gateway? While SAT is on, eight more commands are refused.** See "Breaking changes".

**Do you come from RC2 (beta.835) or older? More changes for you.** A room temperature that you send yourself is valid for 5 minutes instead of 6 hours, an OTGW32 without a thermostat asks the boiler less often, `HW=A` switches hot water off there, and ventilation settings that were never sent now reach the ventilation unit. Read "From RC2 or an older version" under "Breaking changes" before you update.

**Do you use SAT and come from beta.767 or older? The energy counters and the gas estimate can rise faster, often several times.** Since beta.774 SAT also counts the heat of a boiler that burns at its lowest output. Your boiler does not use more because of this. The old totals are not reset, so you cannot compare the days before and after the update.

Two hardware configurations are supported, with one flash zip: the Original OTGW with an ESP32-S3 module (LOLIN S3 Mini), and the OpenTherm Gateway OTGW32. The OTGW32 is a new device that still has to prove itself in the field.

**DIYLESS shields on a LOLIN S3 Mini: do not update over the web, also not for the step to this version.** The build you run now may not stop you. Read "DIYLESS boards" below first.

## SAT is off by default

SAT (the Smart Autotune Thermostat) is an optional mode that sets the boiler flow temperature for you. It is off by default and stays off until you switch it on. What changed in SAT since RC3 is in the list below. We did not test SAT with a real boiler on this build.

## What we ask you to try

- **Updating from RC3:** tell us which way you updated and whether your settings were still there.
- **Frost protection:** do Home and the SAT page show a room temperature that is right? If your house gets close to 6 °C, does the page say that frost protection is on, and does it stop at 7 °C or when the thermostat asks for heat?
- **SAT with "Push setpoint" on:** disconnect the thermostat for a minute and connect it again. Does it show SAT's target temperature again within some minutes? Tell us the type of the thermostat.
- **SAT with "Push setpoint" and "Follow thermostat" both on:** switch SAT off, change the setpoint on the thermostat, and switch SAT on. Does SAT take over the setpoint of the thermostat?
- **WiFi:** after your router was off for more than a few minutes, how long does it take before the gateway is back?
- **A room temperature that you send yourself:** does SAT keep it while the room is steady? If the SAT page says that the temperature is too old, your sensor does not repeat its value often enough.
- **OTGW32 without a thermostat:** do all values come in, and is the pace good enough for you? Does your boiler behave normally? Tell us the type of the boiler.
- **OTGW32 with your own commands (`TT=`, `TC=`, `BS=`, `TP=`):** do you now and then get no answer where you got one before? Then the queue to the boiler was full. Tell us how often that happens.
- **A Bluetooth sensor:** after a restart, do the page and Home Assistant show no value until the sensor has sent one? Does the temperature go away when the sensor is silent for more than 5 minutes?
- **OTGW32 on a network cable:** does it start on the cable after a restart, and how long does that take? Pull the cable: does the gateway go on over WiFi, or does the WiFi setup page open when no WiFi is saved? Put the cable back and wait a minute: does it come back on the cable? Does it stay reachable for days?
- **OTGW32 on a network cable, when it went silent:** wait at least 15 minutes before you remove the power. Then save the page `/api/v2/device/info` and send us only the lines that start with `eth_`, by direct message.
- **OTGW32 with a thermostat:** start the gateway without the thermostat, wait a minute and then connect or power the thermostat. Does the page change to gateway mode, and does your thermostat work normally? Tell us the type of the thermostat.
- **SAT users:** watch whether the boiler flow temperature follows what SAT asks.
- Run it as your normal gateway for some days and tell us if it restarts, drops off the network or stops talking to the boiler.

## Which builds are in this release candidate

RC4 holds the changes of the test builds beta.1000 to beta.1017. There was no public beta between RC3 and RC4. The build you download is beta.1017+322dde9, the same file that ran in the test. The version on your gateway shows the same letters and digits after the plus sign.

## What is new since RC3 (beta.999)

**Frost protection**

- **It also works with a thermostat connected.** With SAT off and a room of 6 °C or colder, the gateway asks the boiler for water of 30 °C until the room is 7 °C, unless the thermostat itself asks for heat. As soon as the thermostat asks for heat, the gateway lets go. Before, a connected thermostat switched frost protection off, also when that thermostat asked for no heat (ref: TASK-3772).
- **It also works with SAT on.** When SAT asks for no heat, for example because of a low target temperature, summer mode or valves that are all closed, SAT now sends 30 °C until the room is 7 °C. Before, SAT let the room go below 6 °C. SAT does not learn from this heat (ref: TASK-3780).
- **It also works after a safety stop of SAT.** SAT sends nothing until you switch it on again; the gateway then guards against frost itself (ref: TASK-3780).
- **While the boiler reports a fault, SAT keeps the boiler off,** also when it freezes (ref: TASK-3780).
- **The room temperature of the thermostat counts too,** next to a Bluetooth sensor and a temperature that you send. A value of exactly 0.0 from the thermostat does not count, because it can mean that nothing was measured (ref: TASK-3772).
- **The request is repeated every 30 seconds.** So a `CH=0` from somewhere else no longer leaves the boiler off. A `CS=` below 8 no longer switches frost protection off either; a `CS=` of 8 or higher still goes first (ref: TASK-3772).
- **The page says when frost protection is on,** on Home and on the SAT page. The SAT page also says when the gateway has no room temperature for it (ref: TASK-3772).

**SAT**

- **While SAT is on, eight more commands from outside are refused:** `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=`. The commands for hot water stay free. See "Breaking changes" (ref: TASK-3781).
- **An old room setpoint no longer stays in force.** A room setpoint from `BS=` or `otgw32/room_setpoint` that was set before you switched SAT on is cleared when SAT goes on (ref: TASK-3781).
- **With "Push setpoint" on: a thermostat that was disconnected and comes back gets SAT's target temperature once more.** Before, it kept showing its own setpoint until somebody changed the target. A thermostat that refused the value before gets no second try (ref: TASK-3777).
- **With "Follow thermostat" on as well, a setpoint that was changed on the thermostat meanwhile counts.** SAT takes that value over and sends nothing. A clock program that moved on meanwhile counts as a change too. When the setpoint is the same as before, the gateway cannot see that somebody turned it, and SAT sends its target (ref: TASK-3777).
- **With both on, SAT takes over the setpoint of the thermostat when you switch SAT on.** Before, SAT could send its old target to the thermostat first and then read that back, so the old target stayed. SAT now waits for the first setpoint of the thermostat, at most 5 minutes. When none comes, it sends its own target. A target that you set after switching SAT on goes out at once (ref: TASK-3900).
- **The self-tune of the heating curve no longer learns right after you change the room temperature** by 0.5 °C or more, for example at a night setback. It waits until 2 hours have passed and the room is within 0.3 °C of the new temperature, for at most 4 hours. The heating itself does not change. The page shows these hours as "target changed recently" (ref: TASK-3575).
- **The room temperature errors that SAT collects during the day are no longer lost in a filesystem update.** SAT uses them only for its advice about the heating curve (ref: TASK-3898).

**MQTT and Home Assistant**

- **A value that could not be sent, for example because memory was short, is sent again soon.** Before, it counted as sent, and Home Assistant could show the old value for up to 11 minutes. This goes for the SAT values, wired temperature sensors, PIC settings, the list of messages that the boiler does not support, and the clean-up of old entities (ref: TASK-3705).
- **No more false OFF values for ventilation and solar.** When a boiler answers "I do not know this" to the status of a ventilation unit or a solar storage, the gateway no longer publishes a set of OFF values. What the thermostat asks is still published (ref: TASK-3879).
- **Two values no longer change to 0 when the boiler only confirms a message:** the status of the radio sensors and the stored ventilation setpoint (ref: TASK-3879).
- **The type of the solar storage system appears in Home Assistant as soon as the storage sends it.** Before, it waited for another message that has nothing to do with it (ref: TASK-3879).
- **Summary mode (`PS=1`): the maximum boiler capacity and the lowest modulation go to the same MQTT topics as in normal mode,** so the Home Assistant entities follow them. See "Breaking changes" (ref: TASK-3879).

**WiFi, memory and web page**

- **WiFi that comes back while the gateway has its own WiFi network open is used at once.** Before, the gateway could miss such a connection until its next try, up to 5 minutes later. A try that has joined your network but still waits for its address now gets 30 seconds more; before, it was broken off. A phone on the gateway's own network loses that connection as soon as the gateway is back on yours. We tested this on a computer only (ref: TASK-3881).
- **A gateway that is almost out of memory keeps 4 KB free for its answers.** It then closes the connection when a save does not fit, and nothing of that save is stored. Save again a little later (ref: TASK-3859).
- **A browser that opens the live log can no longer restart a gateway with almost no free memory in one known way.** We saw this once on a test gateway and could not repeat it there. The repair was tested on a computer (ref: TASK-3231).

**Registration of your gateway**

- **A report that does not reach the server is tried again,** after 1, 3, 5 and 10 minutes and then every 15 minutes, as long as the page is open, also in a background tab. Before, it waited until you opened the page again. When the server has the report but the gateway could not store that, your browser remembers it, and the report is not sent twice (ref: TASK-3870).
- **When the gateway does not say whether you allow registration, nothing is sent.** Before, the page then went on with the last answer that it had (ref: TASK-3870).

**Remote telemetry (off unless you say yes)**

- **When the gateway restarts itself, it now also sends why,** for example "[nightly] scheduled restart" or "WiFi: connected but no traffic". These are fixed texts of the firmware, without a name, an address or a setting of yours (ref: TASK-3901).

**Manual**

- **Corrected: after a move from 1.x Home Assistant makes new entities, also when you restore your 1.x settings.** The manual said that the old entities keep working. Chapter 2 now says how to clean up and when is the best moment. We did not try it with a real Home Assistant.
- **Corrected: a missing room temperature does not stop SAT.** SAT then goes on with the heating curve only.
- **We do not advise the LOLIN S3 Mini Pro any more:** its display does not work. Use the LOLIN S3 Mini.

There were also changes to our own tests and build tools; you do not notice those.

Do you come from RC3? Then these notes are enough. From RC2 (beta.835) up to beta.998, also read [the notes of RC3](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.999): that list is long. From an older version, also read [the notes of RC2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.835). From beta.750 or older, also read [the notes of RC1](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.767) (network cable, WiFi setup, update page).

## How to update

Save your settings first.

- **From RC3, RC2 or another 2.0.0 beta (beta.522 or later):** open `/update`, give it the flash zip and press **Update**. Your settings are kept. Not on a DIYLESS board. On a network cable, read the next section first. **With an ESP32-S3 module with extra memory:** RC2 and older search for Bluetooth sensors all the time, and the update of the web files can then fail. Switch BLE off, restart the gateway, update, and switch BLE on again if you use it.
- **From beta.504 or older:** one USB step first, `flash_otgw --migrate --host <ip>`. DIYLESS boards: see "DIYLESS boards".
- **From 1.x:** fit a LOLIN S3 Mini in place of the Wemos, then flash over USB with `flash_otgw`.
- **Over USB with the flash tool, option 1 (Update),** the WiFi login is kept and all other settings are reset. Put your `settings.ini` back afterwards.

**Was a filesystem update on RC2, beta.855 or an older beta cut off, and does the gateway now show the updater page?** Upload the firmware of the version it had there first, and leave the power on. That version then puts your settings back, and after that you can install this build. With this build at once, or after a power cut, the gateway can start with default settings. The firmware is the `.ino.bin` file in the flash zip of that version, on the [releases page](https://github.com/rvdbreemen/OTGW-firmware/releases). From beta.861 on every public version keeps your settings at the same place during an update, so this build can find them, as long as the power stays on. We compared those places in the program files; we have not tried it on a gateway.

Do not flash the PIC over WiFi with OTmonitor.

## A gateway on a network cable with no saved WiFi

The safe-mode updater has no Ethernet driver, so the update goes in two passes. You need a laptop or phone with WiFi that has the files. Without such a device, update over USB with `flash_otgw`.

1. Unpack the flash zip on that laptop or phone. Keep the zip too.
2. On the cable, open `/update`, choose the flash zip and press **Update**. The gateway goes into safe mode.
3. Wait about half a minute. The gateway opens its own WiFi network, named after the gateway with `-safeboot` at the end (by default `OTGW2-safeboot`). Join it and open `http://192.168.4.1/`.
4. **First pass:** choose the `.ino.bin` file there (not the zip, not the littlefs or merged image) and press **Upload**. If you set an admin password, the page asks for it. The gateway restarts with the new firmware.
5. **Second pass:** back on your normal network, open `/update` on the gateway's cable address again, choose the same flash zip and press **Update**. Now the web files are installed.

**With a saved WiFi network that is in range** there is no `-safeboot` network: the updater joins your WiFi at another address. Look that address up in your router, open it and do the first pass there.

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

Since RC3 (beta.999):

- **Frost protection can start the heating in a house with a thermostat, and in a house with SAT on.** It does so when the room is 6 °C or colder and nobody asks for heat, and it stops at 7 °C. There is no setting to switch it off. It does nothing without a room temperature (ref: TASK-3772, TASK-3780).
- **While SAT is on, the gateway also refuses `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=`,** and the MQTT topic `otgw32/room_setpoint`. This goes for MQTT, the REST API (status 409), the stored boot commands and port 25238. For a highest flow temperature, use SAT's own setting "Max flow setpoint" instead of `SH=`; for the other commands, turn SAT off first. `HW=`, `SW=`, `BW=` and `MW=` stay free. A value that you set before you switched SAT on, such as summer mode or cooling, stays in force until SAT is off; only a room setpoint is cleared (ref: TASK-3781).
- **While SAT is on, a message holds one command.** A message with more than one is refused as a whole; send each command by itself (ref: TASK-3781).
- **Summary mode (`PS=1`), your own automations:** `MaxCapacityMinModLevel_value_hb` and `MaxCapacityMinModLevel_value_lb` are now `MaxCapacityMinModLevel_hb_u8` and `MaxCapacityMinModLevel_lb_u8` (ref: TASK-3879).
- **Your own scripts:** `frost_guard_active` in the SAT status can now be true while SAT is on or a thermostat is connected. New fields are `frost_guard_state`, `frost_guard_room_temp` and `frost_guard_room_temp_source` (ref: TASK-3772, TASK-3780).

From RC2 or an older version:

- **A room temperature that you send over MQTT or REST is valid for 5 minutes; it was 6 hours.** Let your sensor repeat its value, for example every minute, also when it did not change. A sensor that sends only on a change loses its place while the room is steady. The manual has a Home Assistant example that also stops when the sensor itself is dead. Do not send the value retained. Did you choose 6 hours on purpose? The gateway cannot see that, so the update changes it once; set it again with "Sensor max age".
- **OTGW32: a room temperature sent to `otgw32/room_temp` goes to the boiler for 5 minutes at most.** Repeat it as well. A retained `otgw32/room_temp`, the copy the broker sends after every reconnect, is ignored: after a restart the first new message counts.
- **OTGW32 without a thermostat: values come in less often.** The gateway sends about one message per second. The message interval (`MI=`) has a new default of 1000 ms. A stored 100, the old default, becomes 1000 once at the update; any other value stays, and a value above 1000 works as 1000. Do your automations need new values faster? Set the interval back to 100 after the update.
- **OTGW32 without a thermostat: `HW=A` switches hot water off.** Send `HW=1` to keep it on.
- **OTGW32, your own scripts and automations:** `TT=`, `TC=`, `BS=` and `TP=` can now stay without an answer when the queue to the boiler is full. Send the command again after a few seconds.
- **Bluetooth sensors without a choice:** if you never chose a sensor, the gateway does not search after a restart. The Sensors page then shows no fresh values, and Home Assistant counts 0 Bluetooth sensors. Press **Rescan** and choose your sensor: as the room sensor, for an area, or by giving it a name.
- **Your own scripts that read `GET /api/v2/sat/ble/discovery`:** without a chosen sensor, send `POST /api/v2/sat/ble/rescan` once after each restart. The new field `scan_state` says whether the search runs, and if not, why. `temp`, `hum` and `battery` are left out when there is no valid value; before, they were 0.
- **Your own scripts for SAT:** `sensor_max_age` is 300 by default, was 21600, and now concerns only the room temperature. The solar surplus has its own value, `pv_surplus_max_age`, 21600 by default. New in the SAT status is `external_temp_expired`: true when the room temperature that you sent is too old.
- **Your own scripts that read the outside temperature:** `outside_temperature.valid` becomes false when the weather value is an hour old.
- **Your own scripts that copy settings:** `GET /api/v2/settings` has three new keys, `statistics`, `statisticsasked` and `statisticsreported`. A POST of the first or the last one needs `source`; without it the answer is status 400. So a copy of your settings that you send back cannot switch the registration on or off.
- **MQTT and Home Assistant: `supports_pump_control` now means what it says.** It was `ON` when the boiler does not allow it; it is now `ON` when the boiler allows it. The name stays the same, so an automation goes on without an error but works the other way round: swap `ON` and `OFF` (ref: TASK-3885).
- **MQTT and Home Assistant: `supports_remote_reset` is now `supports_remote_water_filling`,** and it is also turned around. It is about filling the heating system with water, not about a reset. `ON` now means that the function is available or that the boiler does not say; `OFF` means that it is not available. The gateway removes the old entity from Home Assistant; its history does not move to the new one. The old 1.x topic names (setting `mqttuselegacyottopics`) do not change, so they say the opposite of the new ones (ref: TASK-3885).
- **OTGW32, your own scripts:** `UI=`, `KI=`, `CR=`, `CM=`, `AA=`, `DA=` and `TP=` give an error for a text or a wrong number. The value for a stored response over REST (`action=sr`) is always read as hexadecimal.
- **OTGW32 without a thermostat: `CL=` and `C2=` now switch cooling and the second heating circuit on.** Before, the boiler got only the value.
- **OTGW32 with a ventilation unit: check the ventilation settings before you update.** A setting that is already on sends a real command to the ventilation unit after the update. The two bypass settings are not on the page of an older version: open `/api/v2/otdirect/settings` on your gateway to read all four (`vent_enable`, `open_bypass`, `auto_bypass` and `free_vent_enable`), or look under Settings, OT-Direct, right after the update. They are off by default, and with all four off nothing changes.
- **OTGW32 with a solar storage unit: the gateway no longer asks for its status by itself,** because that request also told it to switch off. Without a thermostat that asks for it, the status is no longer updated.
- **OTGW32, your own scripts:** `RR=` gives an error for a text or a number above 255.
- **Modules with octal flash (such as the ESP32-S3-WROOM-2) are not supported.** No board that we support has one (ref: TASK-3745).

From a version before RC2, also:

- **From beta.823 or older, your own scripts:** `POST /api/v2/settings`, `POST /api/v2/sat/settings/<name>` and `POST /api/v2/otdirect/settings` answer with status 400 when a whole-number setting gets other text. `5.0` is accepted as 5. `5.7` was read as 5 and is refused now; `1.000` is refused too. Over MQTT such a value is ignored without an answer. If you only use the web page you notice nothing.
- **From beta.823 or older, your own scripts for SAT:** the REST routes for the target, the room, outdoor and area temperature and the PV surplus answer with status 400 for a value with a comma. Before, `"20,5"` for the target was stored as 20. Send `20.5`.
- **From beta.823 or older, OTGW32, your own automations over MQTT:** `otgw32/room_temp` and `otgw32/room_setpoint` take only a number without a unit, such as `21` or `21.5`, with a point for the decimals. `20,5` was read as 20 and `21.5 °C` as 21.5; both are ignored now.
- **From beta.813 or older, OTGW32 in master mode with a thermostat on the wires:** the gateway now changes to gateway mode at the first message of the thermostat, also when you chose master mode yourself. To keep master mode, first switch off "Enable slave (thermostat) passthrough". Then choose master mode, or press "Switch to master" when master mode is already chosen, and save. The thermostat then gets no answer.
- **From beta.777 or older, your own scripts:** when an answer does not fit in memory, a read now gets status 503 and an action gets status 500, or the connection is closed. Before, both could get status 200 with half an answer. Ask again after a 503. After a 500 the action may already have been done, so check first.
- **From beta.777 or older, SAT boiler power:** a value that the boiler reports replaces your own "Boiler capacity" and "Boiler minimum power". You cannot change that value on the page while the boiler reports it.
- **From beta.777 or older, your own scripts:** `POST /api/v2/settings` and `POST /api/v2/sat/settings/<name>` now answer with status 400 when the value for a decimal setting is not a number. Before, `55abc` was accepted.
- **From beta.767 or older:** the SAT energy counters and the gas estimate rise faster since beta.774. In the energy graphs of Home Assistant you cannot compare the days before and after the update. The gas sensors in m3/h do not change.
- **From a beta older than beta.732:** the `DP=`, `RS=` and `RM=` commands changed, and the update can erase the SAT self-tune history once. Read the beta.732 notes.
- **From 1.x:**
  - ESP32-S3 only; first install over USB.
  - Pin numbers differ: set the Dallas, S0 and output pins again after you restore a 1.x `settings.ini`.
  - The default MQTT unique id contains the MAC address, and the new module has another one. Restore your 1.x `settings.ini`, or copy the unique id. Home Assistant still creates new entities after a move from 1.x, because 2.x builds the entity ids differently; the old ones stay until you remove them. We read this in the code and did not try it with a real Home Assistant.
  - The default hostname is `OTGW2` for new installs and after a settings reset.
  - The classic web interface is gone; the file explorer is the recovery page.
  - Port 25238 is off by default, as in 1.x. Switch it on if you use OTmonitor or the Home Assistant `opentherm_gw` integration.

The breaking changes since 1.x are in [BREAKING_CHANGES.md](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.0.0-beta.1017/docs/BREAKING_CHANGES.md).

## Known issues, most serious first

- **With the web page open, a request can be refused for lack of memory.** The page asks again, but it can still miss an answer. When memory stays short, the values on Monitor > Values can stand still for about 6 seconds. The gateway did not restart in our tests with RC2, and not in 15 minutes with this build (ref: TASK-3710, TASK-3788).
- **Now and then a request gets no answer for some seconds, and a new try works.** We repaired one cause, a port that your computer uses again within 2 minutes. The repair works only when your computer numbers its connections upwards. Windows and Linux did in our test. A Mac, a phone, a tablet and several devices behind one proxy were not tested. There can be other causes (ref: TASK-3812).
- **Boards without extra memory (no PSRAM): loading the web page can use almost all free memory.** Requests then fail and parts of the page can stay empty. The page now asks again and no longer takes half an answer for a complete one, but the memory is still tight (ref: TASK-3710).
- **Boards without extra memory: after a page load shortly after a start the gateway can answer nothing for a while and then come back.** In older betas this took 1 to 4 minutes. With test build beta.783 we saw it once on a second OTGW32, for 47 seconds, in 1 of 8 restarts. With RC3 we started one OTGW32 ten times with the same heavy page load, and the longest silence was 1.2 seconds; test build beta.723 was silent for 135 seconds in its one start. That does not prove that it is gone: the cause is not found, and we did not repeat the test with this build (ref: TASK-3704).
- **When all memory is used up, the gateway can still restart.** Boards without extra memory get there sooner. Two ways in which this could happen are repaired: a new web connection with no memory left (in RC3) and the live log (in this build). We cannot promise that no other way exists. In an earlier test, in which we kept almost all memory in use on purpose, a gateway with the repair for the live log restarted in 2 of 15 tries. The cause is not known (ref: TASK-3235, TASK-3231).
- **After the memory was almost all used up, the gateway can be silent for some minutes and then come back.** In a test on one OTGW32 we took away most of the memory on purpose, with a heavy web load. The gateway did not restart. Its log connection (telnet) then stayed silent for about 1.5 to 2 minutes after we gave the memory back: in 4 of 5 runs with beta.861 and in 2 of 5 runs with beta.855. In a like test on one Original OTGW with extra memory, with test build beta.1014, the gateway lost WiFi in 3 of 7 runs and was back about 3 to 3.5 minutes after we gave the memory back. Nothing in this build is meant to repair it. The cause is not found (ref: TASK-3704).
- **A gateway that runs out of memory again and again restarts each time.** The limit of three restarts in a row starts again after an hour of normal work. Do you see the restart reason "Ethernet: app starved, no progress" or "WiFi: app starved, no progress" more than once? Then please send us a capture. The restart on a cable was only checked in computer tests (ref: TASK-3838, TASK-2038).
- **After a longer WiFi outage the gateway can still come back late.** While its own WiFi network is open, it tries yours only once every 5 minutes. On one OTGW32 with beta.895 it answered again about 5 minutes after a block of 12 minutes was gone. This build no longer breaks off a connection that is almost there, and it sees a connection that came back by itself. We did not repeat the test with the router (ref: TASK-3881, TASK-3902).
- **Boards without extra memory: the free memory can become very low for a short time.** We saw this on one OTGW32, on beta.641 and again on beta.823, there during a test with small web requests. The gateway did not restart. The cause is not found.
- **Home Assistant can still show ventilation or solar entities that you do not have,** without a value from the boiler. They appear when the thermostat asks for them. The false OFF values are gone in this build (ref: TASK-3879).
- **OTGW32: a thermostat that is connected later is followed now, but we tested that on a computer only.** If the gateway stays in master mode with a thermostat connected, check the wiring and the power of the thermostat, and check that "Enable slave (thermostat) passthrough" is on. If it was off, switch it on and restart the gateway. If that does not help, restart the gateway with the thermostat connected and tell us (ref: TASK-1728).
- **OTGW32 on a cable: the gateway dropping off the network completely has been seen.** We could not repeat it. The reset of the network chip and the restart for a cable without an address may help, but we do not know that (ref: TASK-3740).
- **OTGW32 on a network cable: after the cable comes back without an address, the gateway can be out of reach for about 3 minutes,** because its own WiFi network opens only after the restart. A router that needs longer than 2 minutes to start can cause one needless restart. The heating control stops for about half a minute during a restart. We calculated these times from the code (ref: TASK-3832).
- **OTGW32 on a network cable: all network services can stop at the same moment,** the web page, MQTT and telnet, and the gateway does not come back by itself. There were reports of this on older betas. The cause is not known. RC3 repaired some causes that we found in the code, but we cannot say that this problem is gone (ref: TASK-3628).
- **Testers reported a gateway that became unreachable after hours, or after a settings change**, on older betas. The cause is not known (ref: TASK-3325, TASK-3515).
- **A gateway can stop during its start and then restart by itself.** We saw this twice. The cause is not known and there is no repair yet. If it happens to you, please send a capture (ref: TASK-3142).
- **DIYLESS boards: a restart can leave the gateway unresponsive**, see "DIYLESS boards" (ref: TASK-3650, GitHub #738).
- **OTGW32 on a network cable, without a saved WiFi network: the WiFi setup page closes when the cable has been good for 30 seconds, also when you are using it.** The gateway's own web page can then stay away for up to 2 minutes. Finish the setup with the cable unplugged. We found this in the code and in computer tests; nobody has seen it on a gateway (ref: TASK-3485).
- **OTGW32 with a network chip: after two crashes in a row the network cable stays off until you switch the power off and on.** Every crash within two minutes after a start counts, whatever its cause. A restart or an update does not switch the cable on again. A gateway without a saved WiFi network can then be reached only over its own WiFi setup network. The telnet log says `Ethernet is off` when you connect (ref: TASK-3339).
- **OTGW32 on a network cable: an update over USB with `--migrate --host` can be refused by the flash tool.** It then compares the address of the cable with that of the chip, and these are not the same. Nothing is written. We read this in the code and did not try it. From beta.522 or later, use the update on the web page instead. On a cable that takes two passes, see "A gateway on a network cable with no saved WiFi". For a gateway on a cable with an older build we have no tested way yet: ask us first (ref: TASK-3814).
- **Windows: `flash_otgw.bat` can say "Flash complete" while the flash failed.** This can happen when esptool, the program that writes the firmware, itself crashes. After a flash, always check that the gateway shows the new version. If it does not, flash again (ref: TASK-3789).
- **Original OTGW: the flow temperature that SAT asks does not always reach the boiler.** The gateway can only pass it on when the thermostat sends its own setpoint. With one user the thermostat stops sending it for long periods, and the boiler then very likely keeps the last value it received, which can be too high or too low. SAT shows a warning when this happens; the repair is not built. Watch your flow temperature when you start to use SAT (ref: TASK-3602, GitHub #709).
- **SAT cannot keep control of the boiler with some thermostats.** SAT needs the flow temperature of the boiler. When the thermostat never asks for it and leaves the gateway no room to ask, SAT gives the boiler back to the thermostat, normally within about 6 minutes after a start. This goes for the Original OTGW, and for the OTGW32 in gateway mode. We read this in the code (ref: TASK-3779).
- **OTGW32: after a room temperature from `otgw32/room_temp` has ended, the boiler may go on with the last value.** OpenTherm has no message to take a value back. We did not check what boilers do (ref: TASK-3771).
- **OTGW32 without a thermostat and without SAT: the Home page can keep showing an old room temperature.** A room temperature that you send over MQTT ends 5 minutes after the last message. The Home page then keeps showing the last value until you reload the page or open Monitor > Values. The graph and Monitor > Values do show that the value has ended. We read this in the code; it was not measured in a browser (ref: TASK-3826).
- **Frost protection needs a room temperature of at most 5 minutes old** to start: from the chosen Bluetooth sensor, over MQTT or REST, or from the thermostat. The average of Home Assistant areas does not count. When the temperature falls away while it is heating, it goes on until 6 hours after the last reading. It cannot help when the boiler has a fault. We did not test it with a thermostat that asks for heat or with a real boiler. Do not rely on it as your only protection (ref: TASK-3772, TASK-3780).
- **SAT after a boiler fault or a lost connection, and SAT with a heat pump, are new and not proven in a real house.** Keep an eye on it the first days.
- **When memory is short, a new entity can stay away from Home Assistant for about a day.** After five refused tries the gateway gives up announcing it until the daily round. A restart of the gateway announces it again. We read this in the code (ref: TASK-3705).
- **A request for the settings can fail when a setting changes at that moment.** The gateway then breaks the answer off on purpose, so that you do not read wrong settings. The settings page asks again by itself, so you should normally notice nothing there. Your own script gets a broken connection and has to ask again (ref: TASK-3698).
- **Did you type a decimal comma in an older beta? Check those settings.** Before beta.813 a value such as `0,69` was not stored as typed, without a message. This also concerns heating settings, such as the heating curve coefficient and the preset temperatures. The update does not correct a value that was stored wrong before (ref: TASK-3733).
- **Your own scripts: `POST /api/v2/sat/markers` still reads `5,5` as 5.** Use a decimal point there. The same goes for `POST /api/v2/sat/sim/event`, which only works while the SAT simulation is on (ref: TASK-3811).
- **Temperatures and the location over MQTT: use a decimal point; a value with a comma is ignored.** This goes for a room, outside or target temperature for SAT, for a latitude or longitude, and on the OTGW32 for `room_temp` and `room_setpoint`. The old value stays (ref: TASK-3811).
- **A filesystem update on RC2, beta.855 or older that was cut off: do not install this build at once.** Upload the firmware of the version it had first, see "How to update". Otherwise the gateway can start with default settings. We read this in the code.
- **With a fixed WiFi address, an update from the web page can stop after the restart.** The small updater program does not use the fixed address; it asks your router for one. The page then says "The updater did not answer at this address within a minute". Nothing has been written at that moment. Choose one:
  - Go back: remove the power and connect it again. The old firmware starts, on the fixed address.
  - Finish the update: look up the gateway's new address in your router and open it. You see a page named "OTGW safeboot". Unpack the flash zip and upload the `.ino.bin` file there, not the zip itself. The gateway then returns on its fixed address. Open `/update` there and choose the flash zip again; now only the web files are installed.
  - Update over USB.

  Do not remove the power while a file is being uploaded.
- **With a hostname longer than 23 characters, the updater's own WiFi network is expected not to appear.** You need that network when you update a gateway that has no saved WiFi or cannot reach it, for example with the cable steps above. We have not tested this. What to do: before you update, make the hostname 23 characters or shorter. The default name `OTGW2` is fine. Are you already waiting for that network, then remove the power and connect it again: the old firmware should start. Or update over USB (ref: TASK-3735).
- **OTGW32: a thermostat that sends nothing for more than 30 seconds** shows as disconnected in gateway and monitor mode, until its next message. We have not tried this with a real thermostat (ref: TASK-3732).
- **OTGW32: "OT bus offline" can appear and disappear many times an hour.** Two testers saw this in master mode. The gateway reports it after one missed answer of the boiler. The entity in Home Assistant can then go off and on (ref: TASK-3734).
- **OTGW32: when the WiFi was lost, the time between two messages to the boiler was once slightly too long.** In a test of 11 minutes without WiFi with beta.823 it was 1.193 seconds once; the OpenTherm specification allows 1.15 seconds. The cause is not known, and this build has no repair for it. The gateway kept talking to a simulated boiler and did not restart. In shorter tests without WiFi, of about 3 minutes, it did not happen.
- **OTGW32: the display can show the normal pages again while the WiFi setup page is still open.** The setup network still works. We read this in the code (ref: TASK-3728).
- **A saved setting may not be stored.** On a test OTGW32 1 of 71 saves in the SAT settings was not kept, about a minute after an update. The page showed the new value, the gateway kept the old one. We could not repeat it and do not know the cause. RC3 repaired one way in which a change could get lost, but we do not know if that was the cause here. After you save something important, load the page again and check the value (ref: TASK-3795).
- **The first setup can show that it is done while a setting was not saved,** and some screens wait without a message when the gateway does not answer. After the setup, load the page again and check your settings. We read this in the code (ref: TASK-3796).
- **With the keyboard only: at most steps of the first setup the focus still jumps to the top of the page.** We measured this in a browser with a simulated gateway (ref: TASK-3830).
- **The rule "location before remote telemetry" is in the web page only.** A program that uses the API can still switch remote telemetry on without a location (ref: TASK-3342).
- **When you plug in a network cable while the gateway runs on WiFi, it may restart once in rare cases.** After the restart it should come up on the cable.
- **Boards without extra memory: switching the weather fetch or a webhook on later can fail** when the free memory is too broken up. The gateway tries again every minute. If it still does not work, restart the gateway. `/api/v2/device/info` shows it as `webhook_task_failed` (ref: TASK-3690).
- **Opening a USB serial program can restart the gateway.** That is a reset over USB, not a crash. `/api/v2/device/info` then shows "USB reset (host)" as the last reset.
- **The built-in update from the web page can stop halfway.** If it does, upload the flash zip on `/update`, or flash over USB (ref: TASK-3469, TASK-3470).
- **While Bluetooth is searching, WiFi can lose packets** and an update of the web files can fail. RC2 and older search from every start on a board with extra memory. Since RC3 the gateway searches only when you chose a sensor or pressed **Rescan**. Before an update: switch BLE off, restart the gateway, then update, and switch BLE on again after it. The restart is needed: switching BLE off does not stop a search that already runs (ref: TASK-3126).
- **With remote telemetry on**, the answer to a command sent over port 25238 can be part of the recording (ref: TASK-3210).
- **With remote telemetry on, some sensor numbers can still be in a recording:** the number of a Bluetooth sensor that is no longer in your settings, when it is written without colons and has only digits, and a name of only digits that you give to a Bluetooth sensor yourself. Remote telemetry is off by default, and you can switch it off at any time (ref: TASK-3793, TASK-3827).
- **With remote telemetry on, a recording can have gaps.** On an Original OTGW with extra memory and a test load that is heavier than normal, 5 pieces were lost in about 3 minutes in which the server could not be reached, and a backlog did not get smaller. The gateway itself went on working.
- **Shortly after you fetch a newer PIC firmware file, the question before the flash can still show the old file version.** Reload the page first to see the right version. We read this in the code (ref: TASK-3840).

## What was tested, and what not

**With this build (beta.1017)**

- **Original OTGW with an ESP32-S3 module and extra memory, 15.8 minutes with the web page open:** no restart and no crash, and MQTT was connected at all 96 checks. All settings stayed the same. Remote telemetry sent its recordings without a failed upload. The lowest free memory was about 53 kB.
- **OTGW32 without extra memory, 15 minutes with the web page open and SAT with a simulated boiler:** no restart and no crash, no answer missed, and MQTT stayed connected. All settings stayed the same. The lowest free memory that we read was about 104 kB; the lowest since the start was about 87 kB.
- **A second OTGW32 without extra memory, 15.8 minutes with the web page open and SAT off:** no restart and no crash, and MQTT stayed connected. All settings stayed the same.
- **What 15 minutes does not show:** the work that the gateway does only after it has run for an hour. That was not tested on this build in these runs.
- **Update over WiFi:** the second OTGW32 went straight from beta.803 to this build. The other two came from test build beta.1014, and before that from RC3 to beta.1014. The settings were kept; only the changes under "Breaking changes" and the new settings were different.
- **Saving on the page:** a setting that was saved on the page was really stored in the gateway, on all three gateways.
- **The page in a background tab for 5 minutes, on one gateway of each kind:** no request for the settings, and never two requests at the same time on the Original OTGW. After coming back the graph was up to date at once on the OTGW32. On the Original OTGW we could check only the time axis, because it had no boiler or thermostat and so no values.
- **On a computer:** all 299 test files that we ran on this build were good, among them all 155 browser tests with a simulated gateway.

**With test build beta.1014, and not repeated with this build**

The gateway program of the two builds is the same, apart from the version, the date and the build number. The web page differs in one line.

- **Frost protection with SAT off, on one gateway of each kind, without a thermostat:** on at 5.0 °C, still on at 6.5 °C and off at 7.0 °C. A `CS=0` was replaced within 5 seconds. The page showed the text and the room temperature.
- **Frost protection with SAT on, on the Original OTGW, with SAT's simulation on:** on at a target of 5 °C and a room of 5.0 °C, off at 7.0 °C, and silent for the first minute after a restart.
- **The refused commands, on one gateway of each kind:** with SAT on, all eight were refused over MQTT, REST and port 25238; the hot water commands went through. With SAT off, the PIC of the Original OTGW confirmed seven of the eight; a PIC does not know `CC=`.
- **Switching SAT on with "Push setpoint" and "Follow thermostat" on, on both kinds, without a thermostat:** SAT waited 5 minutes and then sent its own target. A target set by hand went out within 0.1 second.
- **The self-tune, on one OTGW32 with a simulated boiler and a shortened hour:** the three hours after a change of the target did not count, and the page said why.
- **The room temperature errors of SAT, on one OTGW32:** a file with 40 values was still complete after a restart and a filesystem update.
- **Two large saves at the same moment, on one gateway of each kind:** good in 10 of 10 rounds.
- **The reason of a restart in remote telemetry:** the server received "User reboot (/ReBoot)" from the Original OTGW.
- **On a computer, without the browser tests:** 832 of 839 test files good. Two failed because of a fault in a test and in one of our build tools; both are repaired and good on this build. The virus scanner of our computer stopped the other five, so these did not run on this program: four about SAT and one about the question for remote telemetry. They were good on an earlier test build with the same text of the code under test. The browser tests found one fault in the web page; it is repaired in this build.

**With test build beta.1000, on one OTGW32 with a simulated boiler**

- **Refused and empty answers:** RC3 switched the ventilation status to all OFF again and again; the test build kept every value.

The tests of RC3 itself are in [its notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.999).

**Not tested on a real unit**

- A long run of this build, and real OpenTherm traffic with a real thermostat, boiler or heat pump. That goes for everything above that needs a thermostat: frost protection that lets go when the thermostat asks for heat, a thermostat that was away and comes back, and taking over its setpoint.
- WiFi that comes back after an outage of more than a few minutes, with this build.
- Registration: a report that fails and is tried again, with the real server; a report after a firmware update, the question in the first setup, and a phone.
- A boiler or ventilation unit that really refuses a message, and summary mode (`PS=1`).
- Everything with a network cable or a W5500 network chip: we have no gateway with a cable. That goes for the wait at the start, the restart for a cable without an address, a crash during the start of the cable, and the two-pass update.
- Bluetooth sensors: the limit of 5 minutes, a sensor that really measures 0 %, and what SAT does without a value.
- The outside temperature of the weather service that gets too old, and the recovery of a gateway that is almost out of memory.
- The repair for the live log on a gateway without free memory. In a separate test build with the same repair we kept almost all memory of an OTGW32 in use for a minute, three times. It did not restart and worked again afterwards, but no connection for the live log reached it in that minute. On an Original OTGW we could not keep the memory in use that long (ref: TASK-3231).
- A start with the WiFi itself switched off, and a Bluetooth start close to the limit of 72,000 bytes of free memory.
- What a boiler does when the gateway stops sending the room temperature.
- The advice for a filesystem update that was cut off.
- The DIYLESS protection on a real DIYLESS board, the WiFi setup page on a board without extra memory, the live link on a real phone, a real screen reader, and WiFi or MQTT that stays away for longer than 5 minutes with this build.
- The page in Firefox or Safari, and the display of the OTGW32 with this build.
- The Dutch, German, Italian and Greek texts were not read by a native speaker.
- We have no report from a user about this build yet.
- OTGW32: `SW=` with a boiler that does not know the hot water setpoint (TASK-3886), the new behaviour of `CL=`, `C2=` and the ventilation settings with a real boiler, ventilation unit or solar system (TASK-3877), and `OT=` with a thermostat that sends an outside temperature itself (TASK-3878).
- How Home Assistant itself shows the two MQTT values that changed in RC3 (TASK-3885).
- Remote telemetry with an upload that really hangs, on a gateway (TASK-3890), and switching it off (TASK-3769).
- This build after a power cut, and on an ESP32-S3 module with 8 MB of extra memory (TASK-3745).

## How to report

Open a GitHub issue or ask in the Discord support channel, with the version (only the version line from `/api/v2/device/info`; the rest of that page is private), what you did, what you saw and a capture. Never post your `settings.ini`. On a board with extra memory (PSRAM) remote telemetry is the preferred way; it stays off until you say yes. The capture script stays possible there. On a board without extra memory there is no telemetry option and the capture script is the way.

The capture tools are in the flash zip and are also separate downloads on the release page: `capture-mqtt-debug.bat` (Windows), `capture-mqtt-debug.sh` (Linux), `capture-mqtt-debug-macos.sh` (macOS), `otgw_capture.py`, `sat_log_to_csv.py` and the `paho_mqtt` wheel. Keep all these files in one folder.
