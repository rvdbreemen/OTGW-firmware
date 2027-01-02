# Changelog

All notable changes to OTGW-firmware are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

### Fixed

- **Gas use on MQTT** (`sat/consumption` and `sat/consumption_dhw`): a relative modulation outside 0 to 100 is no longer used. Some boilers send such a value; -100 gave a negative gas use and 126 gave more than the maximum. The last valid modulation now stays, and the minimum gas use counts as long as there was none (TASK-4074, GitHub #758).
- **Monitor > Graph history** (`/api/v2/graph/history`): `mod` is the relative modulation as the boiler sends it, also outside 0 to 100. Before, -100 became 0 and 126 became 100, while the live values and MQTT showed the real number (TASK-4074).

## [2.1.0-beta.12] - 2027-01-02

Third public beta of 2.1.0: three small changes on top of 2.1.0-beta.7. See `docs/releases/RELEASE_NOTES_2.1.0-beta.12.md`.

### Changed

- **Web UI, Monitor > OT Support**: the numbers in the matrix are 12 px at every width. They were 8.8 px, and 8 px on a narrow screen (TASK-3624).
- **Web UI Home**: ΔT has the word "measured" while Flow or Return shows an override and the boiler itself gave the value. The calculation of ΔT is the same (TASK-4009).

### Fixed

- **Frost protection with SAT on**: when frost protection ends during a heating pause, on an Original OTGW where the setpoint had not reached the boiler before, SAT sends the calculated setpoint at once. Before, it sent 10 °C for up to one control interval (TASK-3979).

## [2.1.0-beta.7] - 2027-01-02

Second public beta of 2.1.0: seven corrections on top of 2.1.0-beta.2. See `docs/releases/RELEASE_NOTES_2.1.0-beta.7.md`.

### Fixed

- **Flash tool and a fixed IP address**: choice 1 of `flash_otgw` (update over USB, settings kept) also looks for the gateway at the fixed address from its saved settings and at `otgw2.local`, and asks for the address when it does not find the gateway. It checks the MAC address each time it finds a gateway, so the settings do not go to another one. Tested only with a simulated gateway (TASK-4015).
- **REST API**: `POST /api/v2/sat/settings/<name>` answers the value that is stored, not the posted text. A value that was limited or ignored is now visible in the answer, and a long text or a text with a quote no longer gives broken JSON (TASK-3023).
- **Hot water total** (`dhw_water_total`): when the gateway cannot read its filesystem at start-up but can later in the same start, the stored total is no longer lost. The gateway then reads it, adds the water counted since the start, and publishes nothing before that (TASK-4056).
- **Web server**: an older admin route makes the same checks as the other admin routes. Without a web password the admin routes stay open, as before (TASK-4055).
- **Web server**: an answer without content, for example after the upload of a file, leaves at once. It could wait up to half a second (TASK-4054).
- **OpenTherm on a gateway without a PIC** (OTGW32, DIYLESS): a hold-up of more than 16 ms at the start of a message, for example a write to flash, no longer cuts off a good message (TASK-4030).
- **SAT confirmation timeout**: after a restart `confirm_state` says `waiting` from the start. In 2.1.0-beta.2 it could say `ok` in the first seconds while nobody had confirmed (TASK-4052).

## [2.1.0-beta.2] - 2027-01-02

First public beta of the minor release 2.1.0, on top of 2.0.4 (ESP32-S3 only): SAT can switch itself off when an outside controller goes silent, corrections in the web pages, a fix for the start-up, and less memory use for SAT over MQTT. See `docs/releases/RELEASE_NOTES_2.1.0-beta.2.md`.

### Added

- **SAT confirmation timeout** (`SATconfirmtimeout`, 0 = off by default, 2 to 240 minutes): with an outside controller that sets the target, SAT switches itself off and hands the boiler back to the thermostat when that controller no longer confirms over MQTT `sat/confirm` or `POST /api/v2/sat/confirm`. The SAT page shows the reason and a button to switch SAT on; MQTT gets `sat/confirm_state` and `sat/stop_reason`, Home Assistant a problem sensor (GH #757).

### Changed

- **SAT over MQTT**: the bookkeeping per value takes less memory on every board. An unchanged value is still repeated after a random 7 to 11 minutes, now rounded to a second. Topics and values are the same.
- **Web UI, list with the overrides** (the panel on Home and Monitor > Statistics): the names of the values are in the language of the web UI and are those of Monitor > Values; on an Original OTGW they were always in English. Some English names changed with it.
- **Web UI, list with the overrides**: a percentage reads 35% or 35.5% instead of 35.00 %, and a temperature 60.0° instead of 60.00 °C.

### Fixed

- **Web UI Statistics**: after an error answer, Boiler unsupported messages keeps the last list, or says Unknown when there was no list yet. Before, it then said that the boiler supports all observed messages.
- **Web UI Home**: while SAT controls the heating, the outside temperature is the one that SAT uses. On an Original OTGW an override with `OT=` took its place, also when SAT used another value. The label "Override" is there only when SAT uses the value of the override.
- **Web UI Home, At a glance**: on a narrow phone with a long status text, the status dot stays round and the override badge goes to its own line.
- **Web UI**: after a change of language, texts on the SAT page, Advanced > Debug, PIC, File System and Monitor, and the buttons of the remote telemetry question, are in the new language at once. A change of language no longer shows "Ready to flash" after a failed PIC firmware update.
- **Start-up**: a gateway that cannot read its filesystem no longer restarts without end. It starts with the default settings (no web password, no MQTT settings, no fixed IP address, SAT off). When the filesystem can be read later in the same start, the gateway does not overwrite `settings.ini`, and its file pages refuse to show, delete or replace it until it has been read. Remove the power for 10 seconds first; see section 7.6 of the manual. Not tested on a real gateway.

## [2.0.5] - 2027-01-02

### Fixed

- **Web server**: an older admin route makes the same checks as the other admin routes. Without a web password the admin routes stay open, as before (TASK-4055).

## [2.0.4] - 2027-01-01

Patch release on top of 2.0.3 (ESP32-S3 only): the web UI shows clearly when the gateway overrides a value, and the USB flash tools keep the settings by default. Changes in the web pages, the flash tools and the capture tool; the firmware itself behaves as in 2.0.3. See `docs/releases/RELEASE_NOTES_2.0.4.md`.

### Added

- **Web UI Home**: an overridden value has the label "Override", with the real value under it when that is known and different. An override not seen for 5 minutes is shown as "last seen" and the normal value comes back.
- **Flash tools** (`flash_otgw.bat`, `flash_otgw.sh`): an update that stopped half way can be finished with the settings saved before it; `--settings-from saved|unit` chooses which settings to keep.
- **Flash tools**: a factory reset names the USB port and the MAC address of the board first, and stops when more than one board is connected and `--port` is not given. `flash_esp.py` does the same, unless you choose the port from its list.
- **Flash tools and capture tool**: four things to try after a failed write over USB; the capture tool offers to open the folder with the file to upload.

### Changed

- **Web UI**: the override panel opens next to the label or badge that opened it, and says who gets each value.
- **Web UI Statistics**: the list of overrides is the same as on Home, also on an OTGW32, and is refreshed about every 15 seconds while the page is open.
- **Flash tools**: menu choice 1 (the default) and `--update --host <ip>` save the settings from the gateway and put them back. The menu has four choices; the factory reset moved from 2 to 4. A choice that resets the settings asks for the word `RESET`.
- **`flash_esp.py`**: asks for the word `RESET` before a write that resets the settings; `--yes` skips it.

### Fixed

- **Web UI**: Home and the graph could show an override as a value measured by the boiler.
- **Web UI Statistics**: an error answer no longer reads as "No active gateway overrides".
- **`flash_otgw.bat`**: a flash program that crashed was reported as a completed flash.

## [2.0.3] - 2026-12-31

Patch release on top of 2.0.2 (ESP32-S3 only): the OT log and the override list show the value of an override, with a clearer update notice. See `docs/releases/RELEASE_NOTES_2.0.3.md`.

- OT log: an override value from the gateway is shown with `*` instead of `>` and with its value (TASK-3981).
- Override list (`/api/v2/otgw/overrides`, `<name>/override` topics): always the value the gateway put in, so `TdhwSet` (`SW=`) and `MaxTSet` (`SH=`) can show another number than in 2.0.2. `Toutside` (`OT=`) and `TrOverride` (`TT=`, `TC=`) are now also there when the boiler does not answer the message. A temperature measured by a sensor on the PIC is no longer in the list (TASK-3981, ADR-438).
- Web UI: a clear bar at the top when a newer firmware is available (TASK-3999).
- Web UI Statistics reads the `*` marked value (TASK-3976 part 1).
- Web UI language packs: the 171 help texts on the Settings page that were still in English in 17 languages are translated (TASK-3985).
- Tests repaired: 3777, 3033, test_cmd_queue_drop (TASK-3982).

## [2.0.2] - 2026-12-30

Patch release on top of 2.0.1 (ESP32-S3 only): the rest of the EU web UI languages, fixes and small improvements. See `docs/releases/RELEASE_NOTES_2.0.2.md`.

**DIYLESS board mode: update over USB only, not via `/update`** (GH #738). A tester confirmed on a real board that v2.0.1 refuses the Reboot button of the web page; only that button was tested.

### Added

- **Web UI language packs**: 14 new EU packs (sv, fi, cs, sk, sl, hr, hu, ro, bg, et, lv, lt, mt, ga) plus es, pt, da, delivered as remote packs from GitHub Pages (TASK-3933, TASK-3934); nl, de and el move to GitHub Pages too (TASK-3969).
- **Web UI**: the heating curve card explains the self-tune and offers a reset (TASK-3949).
- **Web UI**: Home and the graph show the outside temperature that SAT uses while SAT is on (TASK-3917).
- **SAT**: the curve self-tune no longer counts no-demand ticks as too warm when the room is more than 0.3 C above the target (TASK-3948; register entries 718 and 719).
- **SAT**: PWM pause sends CH=0 with the calculated setpoint when it is not delivered (TASK-3945, option A for GH #709).
- **Registration**: explicit dialog per device with green "Akkoord met registratie" and grey "Nee, geen registratie voor statistieken"; only after green is registration sent; old answers from before 2.0.2 no longer count and every gateway is asked again (TASK-3955, ADR-430, ADR-431). Registrations from before 2.0.2 are removed from the server after 1 February 2027, unless you register again or ask for removal earlier. A registration from 2.0.2 or later is kept for 24 months after the last report (TASK-3963, ADR-437).

### Changed

- Board names read "Original OTGW" in all language packs (TASK-3953, TASK-3967).
- Two ambiguous English source texts are corrected, with all 22 language packs (TASK-3958).

### Fixed

- **USB-serial**: the `IO 11 is not set as GPIO` line flood from a closed thermostat port is gone (GH #754, TASK-3950).
- **Safeboot updater**: a failed upload reports bytes sent and duration (TASK-3379).
- **Filesystem update**: the restart counter and the restart log stay when the unit is short of memory during the update (TASK-3385).
- **SAT**: on the first start after the update the heating curve slope is reset once to its default 2.0 and the self-tune window is emptied (TASK-3984).

### Tooling

- The commit-msg gate requires the updated task markdown in the same commit (TASK-3972); undefined-test fix (TASK-3964); SAT loop research (TASK-3961, 3965, 3966); backlog guide (TASK-3962); ADR work (ADR-432, ADR-435, ADR-436, TASK-3891).

## [2.0.1] - 2026-12-29

Stable patch release of the 2.x line (ESP32-S3 only): bug fixes and small improvements, no new features, no breaking changes. See docs/releases/RELEASE_NOTES_2.0.1.md.

### Fixed

- **PS=1 summary**: updates the OT-bus liveness so the connected flags stay true (TASK-3938).
- **SAT**: warning when the thermostat stops sending MsgID 1 and the setpoint does not reach the boiler (TASK-3911).
- **TC=0 on push off** (TASK-3903).
- **32-bit flow delta** (TASK-3874).
- **GW= readback** (TASK-3919).
- **Refused commands** are reported (TASK-3904).
- **Home room temperature** (TASK-3826).
- **Setup wizard focus** (TASK-3830).
- **SAT**: beta notice and simulation question (TASK-3861).
- **build.bat** exit codes (TASK-3829).
- **Flash scripts**: Ethernet MAC (TASK-3814).

### Changed

- **Web UI**: the Remote telemetry and Gateway registration cards are one card and the "Experimental" label is gone (TASK-3940).
- **Gateway registration**: default on for all units, an opt-out dialog shown once ever (default on); doing nothing or accepting registers the unit now and on every later upgrade; only an active opt-out in the dialog or the switch in Settings stops it, and the switch can be turned back on (TASK-3941).

### Tooling

- Test tooling improvements (TASK-3888, TASK-3845).

## [2.0.0] - 2026-12-29

First stable release of the 2.x line (ESP32-S3 only); see the release notes of 2.0.0.

## [2.0.0-beta.1044] - 2026-12-28

Fifth release candidate (RC5) of 2.0.0.

### Added

- SAT, experimental: a setting for what happens after a heating stop that paused PWM. The default stays as it was: SAT continues in PWM. The other choice starts in continuous mode. It counts for every stop: no heat needed, valves closed, summer, a boiler fault, a missing temperature or a lost OpenTherm link (TASK-3738)
- API: `GET /api/v2/otgw/overrides` also returns `boot_id` and `control_revision`. `boot_id` is a random number for each start of the gateway. `control_revision` goes up when the gateway accepts a `TT`, `TC` or `GW` command, when the gateway changes mode, when the PIC restarts, and when the thermostat ends the setpoint, for example because somebody turns it. This works on the Original OTGW and on the OTGW32. A program that remembers what it set can compare both with its last answer: when one of them differs, it has to check again. The list `overrides` is unchanged. Made by @MrBambix. (GH #737, PR #750, TASK-3627, TASK-3852)

### Changed

- **More free memory:** the tables for the connection measurement take memory only while it measures, and the diagnostics of test builds take memory only while they are used (TASK-3755)
- **The frost protection message on the SAT page is easier to read.** Only its first sentence is bold, and there is some room above it, as on Home. The text is the same. (TASK-3910)
- Web page: a browser that is set to Italian now shows the page in Italian without a choice in the menu, as it already did for Dutch, German and Greek. The browser then fetches the Italian texts from GitHub at every visit. GitHub sees your internet address and the address of the gateway in your home network. If you do not want that, choose English in the language menu; the first request has been made by then. (TASK-3912)
- **Remote telemetry on now also means that your gateway is registered, without a question, also if you had turned the registration off earlier.** When you open the web page, your browser sends the firmware version, the board details, WiFi or cable, your location rounded to about 11 km if you set one, that remote telemetry is on, and the gateway ID to the firmware maker, and again after each firmware update. The server also sees your internet address. The page then shows once what was sent. To stop it, turn off remote telemetry in Settings > System, and check there that gateway registration is off too. When you turn telemetry on, the registration goes first, and the text beside the button says so. With telemetry off nothing changes: your own choice for the registration counts. (TASK-3913)

### Fixed

- SAT on the OTGW32 now also works with a thermostat that never asks the boiler for the flow temperature. The gateway asks it itself, in the place of a question that the thermostat repeats; that question gets the boiler's last answer, less than 30 seconds old. When no question can be used, the SAT page says so. (TASK-3779)
- Return temperature on the OTGW32: a question with an entry number, such as a fault history, always goes to the boiler. The gateway could answer it with the value of another entry. A question about a ventilation unit or a solar storage goes there too, because the thermostat sends its own on/off settings in it. (TASK-3779)
- The PIC page and `GET /api/v2/pic/settings` read the settings of the PIC again while a client, for example the OpenTherm Gateway integration of Home Assistant, is connected to port 25238. Before, they kept the old values until that client left. With a client connected a new readout starts at most once per 5 minutes; it takes about 45 seconds, and the client can then see answers it did not ask for. (GH #715, TASK-3908)
- Web page: the language you choose in the menu is always remembered in this browser, also when its texts could not be loaded at that moment. (TASK-3912)
- **SAT no longer warns about its setpoint while the boiler confirms each one.** When SAT changed the setpoint often, `sat/setpoint_mismatch` and `sat/setpoint_sync` could report a problem although the boiler had confirmed every setpoint. A confirmed setpoint now starts the 60 seconds again, on the Original OTGW and on the OTGW32. A setpoint that the boiler does not get still gives the warning after 60 seconds. Two smaller cases are repaired too: a period from before SAT was switched off no longer counts, and `sat/setpoint_sync` compares with the 30 °C that the frost protection sends. The heating itself does not change. Found and recorded by @dafik. (GH #751, PR #752, TASK-3911)
- Web page: while the page makes its first connection, or comes back on screen, the live link shows "Connecting" and not "Disconnected", and it does not count as a connection issue. When that attempt fails it shows "Disconnected", as before. The bar at the top shows "checking…" during the attempt, unless another part has a problem. (GitHub #746, TASK-3914)
- Web page, OT-Direct (the OTGW32, and a DIYLESS board): the connection map no longer shows the boiler as connected when only the thermostat talks. (GitHub #747, TASK-3915)

## [2.0.0-beta.1017] - 2026-12-27

Fourth release candidate (RC4) of 2.0.0.

### Fixed

- Web page, gateway registration: when the report does not reach the server, the page tries again after 1, 3, 5 and 10 minutes and then every 15 minutes while it is open, also in a hidden tab. Before, it waited until you opened the page again. When the server has the report but the gateway could not store that, your browser remembers it and only the storing is repeated (TASK-3870)
- A boiler that answers "I do not know this" to the status of a ventilation unit or a solar storage no longer gets a set of OFF values in MQTT for it. What the thermostat asks is still published, what the device does only after a real answer. (TASK-3879)
- The radio sensor status (message 98) and the stored ventilation setpoint (message 71) no longer change to 0 when the boiler only confirms the message. (TASK-3879)
- Summary mode (`PS=1`): the maximum boiler capacity and the lowest modulation now go to the same MQTT topics as in normal mode, `MaxCapacityMinModLevel_hb_u8` and `MaxCapacityMinModLevel_lb_u8`, so the Home Assistant entities follow them. They went to `..._value_hb` and `..._value_lb`. (TASK-3879)
- Home Assistant shows the type of the solar storage system as soon as the storage sends it (message 103). Before, it waited for message 113, which has nothing to do with it. (TASK-3879)
- SAT with "Push setpoint" on: when the thermostat was disconnected and comes back, SAT sends its target temperature to it once more. Before, the thermostat kept showing its own setpoint until somebody changed the target. A thermostat that refused the value before gets no second try. With "Follow thermostat" on as well, a setpoint that was changed on the thermostat while it was disconnected counts: SAT takes that value over and sends nothing (TASK-3777)
- A gateway that is almost out of memory keeps 4 KB free for its answers. It then closes the connection when a save does not fit, and nothing of that save is stored. Save again a little later. (TASK-3859)
- The room temperature errors that SAT collects during the day for the heating curve recommendation are no longer lost in a filesystem update. (TASK-3898)
- MQTT: a value that could not be sent, for example because memory was short, is now sent again soon. Before, it counted as sent and Home Assistant could show the old value for up to 11 minutes. This counts for the SAT values, wired temperature sensors, PIC settings, the list of IDs the boiler does not support, and the cleanup of old entities. (TASK-3705)
- WiFi that comes back while the gateway has its own access point open: a connection that is there again is now used at once, and an attempt that has joined your network but still waits for its address gets 30 seconds more. Before, such an attempt was broken off, and a connection could go unnoticed until the next attempt, up to 5 minutes later. A phone on the gateway's own access point loses that connection as soon as the gateway is back on your network. Checked with host tests, not yet on a gateway (TASK-3881)
- SAT with "Push setpoint" and "Follow thermostat" both on: switching SAT on takes over the setpoint of the thermostat. Before, SAT could send its old target to the thermostat first and then read that back, so the old target stayed. SAT now waits for the first setpoint of the thermostat, at most 5 minutes; when none comes it sends its own target. A target you set after the switch-on goes out as before (TASK-3900)
- A gateway with almost no free memory no longer risks a restart when a browser opens the live log: the lock of that connection now always has its own memory. Seen once on a test gateway; checked with a host test (TASK-3231)

### Changed

- **While SAT is on, the gateway refuses eight more commands from outside: `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=`.** This holds for MQTT, the REST API (answer 409), the stored boot commands and port 25238. The MQTT topic `otgw32/room_setpoint`, which sets the same value as `BS=`, is refused too. An automation that sends one of these must turn SAT off first. Hot water (`HW=`, `SW=`, `BW=`, `MW=`) stays free. A room setpoint from `BS=` or `otgw32/room_setpoint` that was set before SAT was turned on is cleared when SAT is turned on. The other values from before stay in force until SAT is off (TASK-3781)
- **Frost protection also works with a thermostat connected.** With SAT off and a room of 6 °C or colder, the gateway asks the boiler for heat until the room is 7 °C, unless the thermostat itself asks for heat. The room temperature of the thermostat now counts too, except a value of exactly 0.0. Before, a connected thermostat switched it off, also when that thermostat asked for no heat. A `CS=` below 8 no longer switches it off either; a `CS=` of 8 or higher still goes first (TASK-3772, ADR-379)
- The page says when frost protection is on, on Home and on the SAT page. The SAT page also says when the gateway has no room temperature for it. New REST fields: `frost_guard_state`, `frost_guard_room_temp` and `frost_guard_room_temp_source` (TASK-3772)
- Frost protection repeats its request for heating every 30 seconds, so a `CH=0` from somewhere else no longer leaves the boiler off while it is on (TASK-3772)
- **Frost protection also works with SAT on.** When the room is 6 °C or colder and SAT asks for no heat (a low target temperature, summer mode, or all valves closed), SAT now sends 30 °C to the boiler until the room is 7 °C. Before, SAT let the room go below 6 °C. While the boiler reports a fault it stays off, also when it freezes. After a safety stop of SAT the gateway itself takes over the frost protection. SAT does not learn from this heat. `frost_guard_active` in the REST API can now be true while SAT is on (TASK-3780, ADR-381)
- The self-tune of the SAT heating curve no longer learns right after you change the room temperature by 0.5 C or more, for example at a night setback. It waits until 2 hours have passed and the room is within 0.3 C of the new temperature, for at most 4 hours. Heating itself does not change. The hours that are left out are shown as "target changed recently". (TASK-3575)
- Remote telemetry, only when you have switched it on: when the gateway restarts itself, it now also sends why, for example "[nightly] scheduled restart" or "WiFi: connected but no traffic". These are fixed texts of the firmware, without a name, an address or a setting of yours (TASK-3901)

## [2.0.0-beta.999] - 2026-12-26

Third release candidate (RC3) of 2.0.0.

### Changed

- Web page: File Explorer asks before it clears the Wi-Fi network, restarts the gateway or deletes a file. Flashing a PIC asks in a dialog that names the file, the version on the PIC, the version in the file and the risk; before, that warning was only in a tooltip. (TASK-3840)
- **BREAKING (MQTT): `supports_pump_control` now says `ON` when the boiler allows it, and `supports_remote_reset` is now `supports_remote_water_filling`, `ON` when that function is available or unknown (TASK-3885, ADR-416).** In MsgID 3 a 1 in these bits means "not allowed" and "not available", so both topics said the opposite. Automations that use them must swap `ON` and `OFF`, and use the new name. The gateway removes the old Home Assistant entity. The names of 1.x (`master_low_off_pump_control_function`, `remote_water_filling_function`), `slave_configuration` and SAT are unchanged.
- SAT saves its learned PID state at most once every 15 minutes, and only when something changed; it was every 5 minutes. That spares the flash. A power cut can now cost up to 15 minutes of learning. (TASK-3872)
- SAT also saves its PID state when you restart the gateway from the web page, and no longer before the clock is set, so a good saved state cannot be overwritten just after a start. (TASK-3872)
- Remote telemetry: a record no longer holds the debug lines that say for every value whether it goes to MQTT. Those lines were most of the debug text, so a gateway now needs fewer uploads. Telnet still shows them. (TASK-3892)
- The gateway has almost 3 KB more free memory: SAT keeps the room temperature errors of a day in half the space, with the same precision. (TASK-3754)
- The gateway has about 1.7 KB more free memory from smaller buffers for the log, telnet, wired temperature sensors and SAT. A replay of a recording takes 0.5 KB of it back while it runs. (TASK-3767)
- The gateway keeps more internal memory free: about 3 KB on the Original OTGW and about 0.8 KB on the OTGW32. The Original OTGW keeps its graph history in the extra memory (PSRAM) of the ESP32-S3 module, but room for the small history of boards without PSRAM was still set aside there. And 0.8 KB for remote telemetry is now taken only when telemetry starts. If there is no memory for the graph history at the start, the gateway goes on without it (TASK-3769)
- OTGW32 without a thermostat: `CL=` now also switches cooling on, and `C2=` the second heating circuit, as they already did with a thermostat. Before, the boiler got only the value. `CE=0` and `H2=0` switch them off (TASK-3877)
- **BREAKING (OTGW32): the ventilation settings now reach the ventilation unit in the gateway's own message.** Before, they were stored but never sent. Check them before you update: a setting that is already on becomes a real command. The two bypass settings were hidden and now have a row under Settings, OT-Direct. Not tested on a real ventilation unit yet (TASK-3877)
- OTGW32: the gateway no longer asks for the solar storage status by itself, because that request also told the solar system to switch off. When a thermostat asks, the answer is still shown and published. Without a thermostat that asks, this status is no longer updated (TASK-3877)
- The gateway has about 9 KB more free internal memory: part of the code of the ESP32 framework now runs from flash, and drivers for flash chips that no supported board has are left out. Modules with octal flash (for example the ESP32-S3-WROOM-2) are not supported. (TASK-3745, ADR-392)

### Fixed

- Web page: the room temperature and the outside temperature no longer jump to 0.0 when a boiler confirms the message with an empty value. (TASK-3880)
- Web page: the boiler fault that was called "Air Temperature" is now called "Air Pressure Fault", in all languages. The name in the REST API stays `airtemp`. (TASK-3880)
- Web page, gateway registration: the card behind "Register gateway" keeps the switch off when you close it and open it again, or when the gateway could not save your choice. Before, it went back to on, and OK would then have registered the gateway (TASK-3835)
- Web page, gateway registration: when you switch it off just as the page is about to send its report, that report is no longer sent (TASK-3835)
- **OTGW32: a boiler that does not know the hot water setpoint no longer clears it (TASK-3886).** When the boiler answered MsgID 56 with Unknown-DataID, the gateway dropped the `SW=` value, also the stored one. It now keeps the value, as the PIC does, and a thermostat that reads MsgID 56 gets that value instead of the upper bound. Data-Invalid still clears the value, now also after a restart. `CS=` (MsgID 1) is unchanged.
- Remote telemetry: a slow or hanging upload should no longer cost records (tested on a computer, not with a hanging upload on a gateway). A finished record now goes into the large buffer straight away, also while an upload is still waiting for an answer. A record that cannot be stored at that moment is kept and tried again. (TASK-3890)
- Remote telemetry: a record now leaves the gateway's buffer only when the collection point confirms that it is stored. If a record is refused, the gateway tries the same record again after about 5 minutes and once more after about 10. Only a third refusal drops it, and the loss is counted. A short failure of the collection point therefore costs nothing. (TASK-3893)
- Remote telemetry: after a failed upload the gateway now waits at most 10 minutes before it tries again, whatever the reason. Until now that could grow to 4 hours when the collection point did not answer. A gateway that was stopped or paused on the server also notices within 10 minutes that it may go on; that was 15. (TASK-3895)
- **OT-Direct: "Set stored response" now sets a stored response.** On the OTGW32 the web page and `POST /api/v2/otdirect/overrides?action=sr` set a response modifier (`RM=`) instead (TASK-3868).
- **OTGW32: a typing error in `UI=`, `KI=`, `CR=`, `CM=`, `AA=`, `DA=` or `TP=` is now refused and changes nothing.** Before, a text counted as 0: `TP=11:5=abc` wrote 0 into boiler parameter 5, and after `UI=abc` a gateway without a thermostat no longer asked the boiler for its status. `UI=` also no longer marks the message IDs that every boiler must know (0, 1, 3, 14, 17 and 25), and the gateway skips such a mark that an older version stored (TASK-3876)
- OTGW32: "Set stored response" on the web page and `POST /api/v2/otdirect/overrides?action=sr` now give the thermostat the hex value that you typed. Before, a value without a letter was read as decimal, so `0100` became `0064`. A message ID that is not a number from 0 to 127 is refused (TASK-3876)
- Restoring a `settings.ini` that the gateway cannot read no longer resets every setting without a word. A file with everything on one line, an empty file or a file that is not a `settings.ini` is now refused, the page says why, and your settings stay as they were (TASK-3865).
- Settings: a wrong address for the Bluetooth room sensor is now refused with a message. Before, the gateway stored it, and SAT then got no temperature from that sensor. An empty field still clears the choice. The sensors of the averaged room temperature get the same check (TASK-3850)
- Temperature sensors: switching the sensor simulation on with telnet key `d` while the gateway starts can no longer hang the gateway and lose the names of the sensors. A name longer than 23 characters is no longer cut when a new sensor gets its default name (TASK-3817)
- File explorer: an uploaded file with sensor names or SAT markers is no longer replaced by the older names or markers that the gateway was writing at that moment. Also repaired: after such an upload the names or markers could be gone until the next restart, because the gateway read the file before the upload was complete (TASK-3817)
- OTGW32: `UI=`, `KI=`, `CR=`, `CM=`, `AA=`, `DA=` and `TP=` with nothing behind them now get the answer `SE`, as on the Original OTGW. Before, they got no answer at all (TASK-3876)
- The telnet keys `u` and `o` (GPIO output on and off) no longer write a pin that the board uses itself. On the OTGW32 that was the reset line of the network chip. The keys now do nothing when the board has no output pin, when the pin is not free or when the output is off in the settings, and the console says why (TASK-3884)
- OTGW32: with an `OT=` value set, an outside temperature that the thermostat itself sends is replaced by that value too. Before, the boiler got the value of the thermostat again (TASK-3878)
- OTGW32: `RR=` (remote request, for instance a boiler reset) answers `SE` for text and `OR` above 255. Before, `RR=abc` sent request 0 and `RR=257` sent request 1. A request without an answer from the boiler is sent again, three times in all, and then the log says so (TASK-3878)

### Removed

- Prerelease builds only: the debug switch `wsnagle` and its counter `ws_txpbuf_max` are gone. The live web connection works as before: small messages still go out at once (TASK-3849)
- SAT: a step that could send a fixed setpoint of 45 °C after 2 hours without a new room temperature is gone. It did not run in practice: only a room sensor that reported exactly -10.0 or 50.0 °C for 2 hours, while SAT had taken over after a loss of MQTT, could reach it. SAT now treats such a reading as any other. (TASK-3871)

### Added

- Web page, Advanced > Debug: a line says whether the gateway has a Wi-Fi network stored, also while it is on a cable. It does not name the network. (TASK-3791)
- Web page, graph: a page in a background tab keeps collecting values, about every 45 seconds, those of the connected sensors too. Before, the SAT lines stopped after 2.5 minutes. After sleep, the page fills the gap from the history of the gateway where it can; the gateway keeps no history of Dallas sensors and of the hot water temperature. (TASK-3854)

## [2.0.0-beta.934] - 2026-12-26

### Added

- OTGW32 on a network cable: `/api/v2/device/info` shows with `eth_traffic_log` how many seconds ago MQTT was connected, an API request came in, a client on port 25238 sent something and the router last answered. It also keeps the longest time in which the router answered while the other three were silent. The gateway only shows this and does nothing with it. After a reset of the network chip because the cable had a link but no address, `eth_chip_bad` now shows which registers were wrong just before it; until now such a reset did not change it. And `eth_link_log` has a new value, `reset_low_heap`: at how many checks, 5 s apart, such a reset had to wait because less than 8192 bytes of memory were free, and when that was last so (TASK-3790)
- `/api/v2/device/info` shows with `wifi_stored` whether the gateway has stored a WiFi network, also while it is on a network cable. A network that you type on the setup page now counts at once, also when the gateway does not restart after it: before, a gateway that went back to its cable and then got no answer from the router any more could restart first instead of trying that network. The name and the password are not shown (TASK-3791)

### Changed

- **OTGW32 without a thermostat (master mode): the gateway sends about one OpenTherm message per second; it was up to 10.** Every value still comes in, but less often: the boiler status every 2 to 4 seconds, the flow temperature about every 10 to 15 seconds, most other temperatures about once a minute, and settings and counters of the boiler about every 10 minutes. A switch of heating, hot water or cooling still goes out in the next message. The default message interval is now 1000 ms; a stored 100, the old default, becomes 1000 once at the update. Set it back to 100 to send faster (TASK-3774, ADR-378)
- A gateway on WiFi that is almost out of memory and no longer answers its web page now connects to WiFi again, or restarts, only when it cannot send values over MQTT either. In beta.883 a dead web page alone was enough. Web requests that are refused for lack of memory now count too. A gateway that can still send values over MQTT is left alone; its web page can then stay away until memory comes back (TASK-2038, ADR-403)

### Fixed

- **`flash_esp.py --download` can flash a 2.x release again.** It stopped because it looked for an image that 2.x releases no longer have. The script now also says before it writes that the WiFi login, the settings or both are lost (TASK-3866).
- OTGW32 without a thermostat: a message interval (`MI=`) of 800 ms or more no longer stops the reading of everything except the boiler status. Before, no flow temperature came in, and SAT gave the boiler back (TASK-3773)
- OTGW32: values that you stored stay in force when you change the gateway mode, and after a gateway reset (`GW=R`). The hot-water choice, the hot-water setpoint, the maximum heating temperature, the ventilation setpoint and the list of unknown IDs came back only after a restart. When you chose a maximum in SAT, SAT sends that one again (TASK-3775)
- OTGW32 without a thermostat: `HW=A` switches hot water off at once. Before, it stayed on until the next restart and was off after it. Use `HW=1` to keep hot water on (TASK-3776)
- What the gateway keeps in memory during a restart, such as the reason of that restart, now has a fixed place in every version. Before, a new version could put it somewhere else, and then it was lost at the update. Nothing moves compared with beta.861 and beta.883 (TASK-3848)
- The outside temperature from the weather service is no longer shown as valid when the gateway cannot fetch a new one for an hour. `outside_temperature.valid` and the other places that report it then say so; the last value and its age stay visible in the REST answer, and MQTT no longer repeats an old weather value (TASK-3856)
- The graph history on the gateway no longer stores values of a simulation or of a replayed recording. The time a simulation ran stays empty in the graphs, and values that a replay left behind come back only after the thermostat or boiler sent them again (TASK-3855)
- A Bluetooth temperature sensor that has only sent its humidity or battery so far no longer counts as 0.0 °C, and such messages no longer keep an old temperature valid. SAT, the web page, MQTT and REST show no temperature until the sensor sends one. A sensor must send a temperature at least every 5 minutes; the manual says so (TASK-3858)
- Two settings that are saved at the same moment, for example from two browser tabs or by a script, can no longer mix. Before, one save could be refused, or a setting could get the value of the other one while the gateway answered that all was well. When there is no memory for a request, the gateway breaks the connection off and stores nothing (TASK-3859)
- A Bluetooth sensor that has sent no humidity yet no longer shows 0 %, and an old humidity no longer stays. Without a humidity of the last 5 minutes, the web page, MQTT and the REST API show none; before, 0 % or an old value. A sensor that really measures 0 % still shows 0 % (TASK-3863)
- A Bluetooth sensor that has sent no battery level yet no longer shows a battery of 0 %. Until its first battery message MQTT, so also Home Assistant, and the REST API give no level. After that the last level stays until the sensor sends a new one (TASK-3864)
- OTGW32 with a network cable: after a frame with an impossible length the driver of the network chip no longer keeps reading the same data without end, which stopped all reception. The firmware now has its own copy of that driver file, from ESP-IDF v5.5.6 with one extra line. Tested on a simulated chip, not yet on a gateway with a cable. It is not known whether this ever happened to a user (TASK-3846, ADR-402)
- An OTGW32 on a network cable that is almost out of memory, answers no web request and cannot send values over MQTT either now restarts by itself after about 10 minutes, at most three times in a row. It does not leave the cable for WiFi and does not reset the network chip for this, because the cable works. A gateway that gets no web requests is left alone. Checked with host tests, not yet on a gateway with a cable (TASK-3838, ADR-399)
- Remote telemetry: with the setting for the legacy topic format on (it is off by default), the gateway writes the serial number of a wired temperature sensor in a short form. That short form is now also removed from the diagnostic text, for every sensor the gateway found. The filter now also runs before a long text is cut, so the first part of an address or a name at the end of such a text is removed too (TASK-3820)
- OTGW32 with a network chip: the one restart that beta.883 gives when a cable is back without an address now also follows when the gateway had given up on the cable, somebody pulls it out and puts it back, and the cable still gets no address while the saved WiFi network cannot be reached. Before, the gateway then stayed off the cable until somebody restarted it. Checked with host tests, not yet on a gateway with a cable (TASK-3851, ADR-404)
- OTGW32 without a thermostat: a room setpoint (`TT=` or `TC=`) that does not fit in the queue to the boiler is now refused in full, without an answer. Before, the gateway answered it as done, or kept half of it. SAT sends its own setpoint again at its next step (TASK-3860)
- OTGW32 without a thermostat: every `TT=0` and `TC=0` now tells the boiler that the room setpoint override has ended. Before, a second one did nothing, and with a full queue to the boiler the message was lost (TASK-3860)
- OTGW32: a `TT=` or `TC=` right after `GW=2` or `GW=R` is no longer confirmed and then lost (TASK-3860)
- OTGW32 without a thermostat: a room setpoint sent with `BS=` that does not fit in the queue to the boiler is now refused. Before, it was confirmed but not sent, and a later `TT=0` could still put it on the boiler (TASK-3862)
- OTGW32: a boiler parameter command (`TP=`) that does not fit in the queue to the boiler is no longer confirmed as if it was sent. SAT, which uses it for Immergas boilers, now sends it again at its next step (TASK-3862)

## [2.0.0-beta.895] - 2026-12-25

### Added

- The web page can register your gateway: once, and again after each firmware update. It asks first, in the first-run wizard or with "Register gateway" at the top of the page. In the wizard the switch is on; you can turn it off there, and later in Settings > System. The browser then sends the firmware version, the type of board and its ESP32-S3 chip and memory, Wi-Fi or cable, whether the board has a network port, your location rounded to about 11 km if you set one, whether remote telemetry is allowed, and the gateway ID. The server also sees your internet address, operating system, and the type, version and language of your browser. No heating data is sent (TASK-3835)

### Changed

- **For API users:** `/api/v2/settings` has three new keys for the registration of a gateway: `statistics`, `statisticsasked` and `statisticsreported`. A POST needs `source`; see the API reference (TASK-3835)

## [2.0.0-beta.883] - 2026-12-25

### Added

- OTGW32 with a network chip: `/api/v2/device/info` shows with `eth_cable_log` whether the network cable has an address, when it was lost, and the link and speed as the network chip reports them. It works also while the gateway uses WiFi. Nothing else changes (TASK-3831)

### Changed

- **A room temperature that you send over MQTT or REST is valid for 5 minutes; it was 6 hours.** SAT no longer goes on with an old temperature when a sensor stops, and the frost protection no longer starts on one. **Let your sensor repeat its value, for example every minute, also when it did not change:** a sensor that sends only on a change loses its place while the room is steady. The manual has a Home Assistant example. The update changes the old default of 6 hours to 5 minutes once; any other time you chose stays, and you can choose a longer one with "Sensor max age". The SAT page says when the temperature is too old (TASK-3771)
- The frost protection goes on when the room temperature falls away while it is heating, until 6 hours after the last reading. A new reading of 7 °C or more stops it, and so does switching that sensor off in the settings. A room temperature that the MQTT broker sends again after a reconnect (a retained message) does not start it or make it last longer (TASK-3771)
- The solar surplus keeps its 6 hours and has its own setting, "Surplus max age". At the update it takes the time your gateway had (TASK-3771)
- **OTGW32: a room temperature sent to `otgw32/room_temp` goes to the boiler for 5 minutes at most.** After that the thermostat's own value goes to the boiler again; without a thermostat the gateway sends none. A value set with `RT=` stays until `RT=0`, and `otgw32/room_setpoint` has no time limit, as before. A retained `otgw32/room_temp`, which the broker sends again after every reconnect, is ignored: after a restart the first new message counts (TASK-3771)
- Every gateway now makes its gateway ID (the telemetry ID) at the first start, also a board without extra memory (PSRAM) and a gateway that does not use remote telemetry. Making the ID sends nothing and does not switch remote telemetry on. A gateway that already has an ID keeps it. **For API users:** it is the field `id` under `health.remote_telemetry` in `GET /api/v2/health` (TASK-3833)
- Web page: the notice about a new version and the update page can name a release candidate, for example "RC3" next to the version number, for releases that are published with such a name. Before, they showed only the version number (TASK-3824)
- OTGW32: at a start the gateway first looks for a network cable, for at most 5 seconds, and then waits at most 10 seconds for an address. With a cable that works, WiFi does not start. The boiler control runs during the wait. An OTGW32 without the Ethernet chip and the Original OTGW do not wait (TASK-3339)

### Fixed

- OTGW32 with a network chip: a cable that worked, was out for a moment and gets no address when it is back, now leads to one restart of the gateway before its own WiFi network opens. First the gateway resets the network chip, after about 1 minute; the restart follows about 2 to 3 minutes after the cable came back. Until then the gateway can be out of reach, and a router that needs longer than that to start can cause one needless restart. No restart when the cable stays out, when WiFi is connected, or after three such restarts. Checked with host tests, not yet on a gateway with a cable (TASK-3832, ADR-400)
- OTGW32 with a network chip: an address that the router takes back while the cable stays in is now noticed at once instead of after 2 minutes, so the check for a dead cable starts in time (TASK-3832)
- Original OTGW, SAT: after SAT has given the boiler back to the thermostat because a temperature was missing or the boiler did not answer, it no longer sends the old boiler temperature again while hot water runs (TASK-3813)
- SAT: after a restart with a missing temperature, a boiler fault during hot water no longer leaves SAT's limit on the burner power in force after the fault. The boiler goes back to the thermostat in full (TASK-3807)
- Web page: a page or request no longer hangs when the browser uses the port of a connection that was closed less than two minutes ago. The gateway now opens a new connection at once, as long as the browser numbers its connections upwards, which Windows and Linux did in our test. This was one cause of a page that now and then did not load, not the only one (TASK-3812)
- Settings page: when the settings could not be loaded, the page now says "The settings could not be loaded." with a **Try again** button. Values that were already shown and changes you did not save yet stay on the page (TASK-3822)
- SAT Settings page: the same message and the same **Try again** button when the settings could not be loaded (TASK-3823)
- Web page, for keyboard users: the focus goes back to the remote telemetry switch after your choice is saved, and to the button of the Location card after you save, cancel or choose not to give a location. Before, it could be lost (TASK-3819)
- SAT Settings: when the boiler stops reporting its power while **Boiler capacity** or **Boiler minimum power** is not on the screen, that setting later shows the value that the gateway saved. Before, it could show the old value (TASK-3795)
- A gateway on WiFi that is almost out of memory and no longer answers its web page now recovers by itself, also when the router still answers it: after about 8 to 10 minutes it connects to WiFi again, and if that does not help it restarts about 8 minutes later. A gateway that gets no web requests is left alone. On a network cable nothing changes yet (TASK-2038)

## [2.0.0-beta.861] - 2026-12-25

### Removed

- Prerelease builds only: the debug route `POST /api/v2/debug/psrammalloc` and the field `psram_malloc_limit` in the answer of `debug/restgate`. The measurement they were made for is finished. The limit stays at its default of 4096 (TASK-3692)

### Fixed

- Remote telemetry: a sensor serial number that has only digits is now also removed from the diagnostic text, for a wired temperature sensor and for a Bluetooth sensor the gateway knows. It is also no longer sent as the setting of a room sensor. Before, such a number stayed readable (TASK-3793)
- Web page: when there is no memory left for a new connection, the gateway refuses that connection instead of restarting. A connection that is broken off early no longer keeps memory until the next restart (TASK-3235)

## [2.0.0-beta.855] - 2026-12-24

Public beta of 2.0.0. RC2 (beta.835) stays the latest release candidate.

### Changed

- **Bluetooth sensors: the gateway searches only when you ask for it.** On a board with extra memory (PSRAM), such as an OTGW Classic with a LOLIN S3 Mini, Bluetooth started at every restart, also without a Bluetooth sensor. It now starts at a restart only when you have chosen a sensor: as the room sensor, for an area, or by giving it a name or a key. To find a new sensor, press **Rescan** on the Sensors page; the search then runs until the next restart. Without a chosen sensor, Home Assistant counts 0 Bluetooth sensors, and about 46 kB more memory stays free (measured on one unit with test build beta.840) (TASK-3691, ADR-365)
- A search for Bluetooth sensors that starts later, for example with **Rescan**, needs 72,000 B of free memory. With less, the gateway tries again every minute (TASK-3691, ADR-395)
- The Bluetooth card on the Sensors page says why a search does not run: too little memory, a failed start, Bluetooth switched off, or no sensor chosen. **For API users:** `GET /api/v2/sat/ble/discovery` has two new fields, `scanning` and `scan_state` (TASK-3691)
- OTGW32: the gateway no longer reserves memory for a PIC, which this board does not have. About 10 kB more stays free (measured on one unit with test build beta.840) (TASK-3688, ADR-366)
- The OTmonitor values of the gateway go to the browser one by one, not from one large piece of memory. When memory is short, a web answer goes out in smaller pieces (TASK-3788)
- Web page: the keyboard focus stays on a visible button after you save a location in the first setup, and on "Try again" after a save that failed. The remote telemetry switch follows your answer at once, and a screen reader reads the notice about the board type (TASK-3819)

### Fixed

- OTGW32 with a network chip: a gateway that crashes twice in a row, each time within two minutes after a start, leaves Ethernet off and uses WiFi until the power was off, instead of restarting again and again. The telnet log says so when you connect (TASK-3339)
- OTGW32 with a fixed address for the cable: the start no longer waits up to 3 seconds for a cable that is not there. It starts on WiFi first and goes to the cable some seconds later, as a gateway without a fixed address already does (TASK-3339)
- OTGW32 with a network cable that makes bad contact: after a lost cable the gateway goes back to it only when it has been good for 30 seconds, so a short return no longer closes the WiFi setup page. A cable that is lost three times in 30 seconds is left for WiFi or the setup page (TASK-3485)

## [2.0.0-beta.835] - 2026-12-24

Second release candidate (RC2) of 2.0.0.

### Changed

- **A whole-number setting refuses text that is not a whole number and keeps its value.** Before, an empty value or letters were stored as 0 or as the lowest allowed value: an empty control interval became 10 seconds. The web page already refused this. **For API users:** `POST /api/v2/settings`, `POST /api/v2/sat/settings/<name>` and `POST /api/v2/otdirect/settings` now answer 400. `5.0` is accepted as 5; `5.7` (it was read as 5) and `1.000` are refused. Over MQTT such a value is ignored without an answer. A damaged line in `settings.ini` leaves that setting at its default (TASK-3782)
- **SAT routes of the REST API:** a quoted value with a decimal comma, `{"value":"0,69"}`, is now read in full; it was cut off at the comma. `POST /api/v2/sat/settings/<name>` stores 0.69. The routes for the target, the room, outdoor and area temperature and the PV surplus answer 400 for a comma, as they already did for plain text (a target of `"20,5"` was stored as 20). A quoted value without its closing quote gets 400 (TASK-3782)
- The firmware uses less memory: SAT shares one text buffer, and unused and double buffers are gone (TASK-3741, TASK-3742)
- Boards without extra memory (PSRAM) give the memory that was reserved for Bluetooth back to the rest of the firmware. Bluetooth does not run on these boards (TASK-3743)

### Fixed

- **OTGW32: a text sent over MQTT is no longer read as a room temperature of 0 °C.** `otgw32/room_temp` and `otgw32/room_setpoint` turned a text such as `unavailable`, which Home Assistant can send when a sensor drops out, into 0 and sent that to the boiler. Now a message that is not one number is ignored: the value you sent before stays in force, and the MQTT debug log names the command. **Check your automations:** `20,5` was read as 20 and `21.5 °C` as 21.5; both are ignored now, so send only the number, with a decimal point (TASK-3808)
- Boards without extra memory: MQTT could be out of service for minutes after a page load, while there was enough free memory in total. The gateway now looks at the total free memory and the size of the message (TASK-3703)
- Web UI: a setting that you change again while the page is saving is no longer lost: it stays unsaved, and the next save writes it. When the gateway gives no answer within 12 seconds the page says "Save failed", and everything that was not confirmed stays unsaved (TASK-3795)
- Web UI on the OTGW32: the line "Running now" at the OT-Direct mode follows the running mode without loading the page again (TASK-3778)
- Web UI on the OTGW32: when master mode cannot start because a thermostat is connected, the page says so and tells what to do. Before, it showed a "Switch to master" button that did nothing (TASK-3778)

## [2.0.0-beta.823] - 2026-12-24

### Changed

- OpenTherm Gateway OTGW32: master mode is now only for a boiler without a thermostat, also when you chose that mode yourself. When a thermostat is connected the gateway runs in gateway mode. Choosing master mode while a thermostat is connected stores the choice and does not start it. To keep master mode with a thermostat wired, first switch off "Enable slave (thermostat) passthrough" and then choose master mode; the thermostat then gets no answer. When master mode already runs, switching it off works at once (TASK-1728)
- SAT: the figures over the last 4 hours use at most the newest 240 cycles; the duty ratio still counts all. The firmware uses about 7 kB less fixed memory (TASK-3741)

### Fixed

- OpenTherm Gateway OTGW32: a thermostat that is powered or connected after the gateway has started is now followed at its first message. Before, the gateway kept sending its own messages to the boiler and answered the thermostat itself until a restart. Commands you gave before that moment stay in force; a room setpoint from `TT=` or `TC=` is from then on passed to the thermostat and no longer written to the boiler (TASK-1728)
- OpenTherm Gateway OTGW32: after a reset command (`GW=R`) or a change of mode at the moment the thermostat went away, the gateway could stay silent towards the boiler. It now sends its own messages again after about 3 seconds (TASK-1728)
- OTGW32 on a cable without a saved WiFi network: when the cable is lost, the WiFi setup page opens after 5 to 10 seconds. Before, the gateway opened its own access point after about a minute. An open setup page no longer holds back the restart that repairs a dead network chip (at most three); a device that is connected to it, or was in the last 60 seconds, does (TASK-3485)
- SAT on an OTGW32: the 60 seconds without commands after a start count only from a message of the gateway itself. In 2.0.0-beta.813 they could end too early when a thermostat sent a message first and went away within that minute (TASK-3339)
- `sat/4h_cycles` no longer starts again at 0 after 255 (TASK-3741)

## [2.0.0-beta.813] - 2026-12-24

### Added

- `/api/v2/device/info` shows how many answers did not fit in memory since the start (`hd_web_cut`), and the free memory at the last one (TASK-3710)
- OTGW32 on a cable: `/api/v2/device/info` shows how often the network chip was reset since the start (`eth_chip_resets`), how many of those resets worked (`eth_chip_resets_ok`), what started the last one (`eth_chip_reset_trigger`) and which chip registers were wrong (`eth_chip_bad`) (TASK-3740)
- OTGW32 on a cable: `/api/v2/device/info` shows when the network router last answered over the cable, how low the memory got (`eth_link_log`) and which parts of the network chip still move (`eth_chip_log`). Useful in a report after the cable went silent (TASK-3740)

### Changed

- SAT: the maximum and minimum power that the boiler reports (MsgID 15) win over the typed values, the other way around than in 2.0.0-beta.777. The gateway also saves them in Boiler capacity and Boiler minimum power, at most once an hour. An unknown minimum stays 20 % of the maximum. This is for power, energy and the gas estimate only, not for the heating control. If your boiler reports a minimum and gives its modulation as a percentage of its maximum, these figures read too high at low fire; a typed minimum of 0.1 no longer corrects that (TASK-3784)
- Web UI: a boiler power that the boiler reports is read-only in the SAT setup and the SAT settings. When the boiler reports no minimum and "I don't know" is ticked in the setup, 20 % of the maximum is stored (TASK-3783)
- SAT on an OTGW32 without a thermostat: the 60 seconds after a start in which SAT sends no command now count from the first message to the boiler. A slow start therefore no longer makes them longer (TASK-3339)
- **For API users:** `POST /api/v2/settings` and `POST /api/v2/sat/settings/<name>` now answer 400 for a decimal setting when the value is not one number, such as `55 C`, `55abc` (it was read as 55) or an empty value (it was read as 0). Over MQTT such a value is ignored without an answer and the old one stays (TASK-3733)
- **For API users:** the answer of `GET /api/v2/settings` is broken off when a setting changes while it is being sent, instead of holding a wrong character. Ask again (TASK-3698)
- **For API users:** when an answer does not fit in memory, a read now gets 503 and an action gets 500, or the connection is closed. Before, both could get a 200 with half an answer or an empty one. After a 500 the action may already have been done (TASK-3710)
- Web UI: a read whose answer breaks off or cannot be read is asked again. A command or a save is sent once and is never repeated by itself (TASK-3710)
- The firmware uses about 1 kB less fixed memory (TASK-3787)

### Fixed

- SAT controls again when it is switched on after 25 to 49 days off without a restart of the gateway. The same counting fault is repaired in other timers, and the frost guard no longer pauses for a minute once every 49.7 days (TASK-3786)
- A setting typed with a decimal comma on the settings pages is stored as typed: `0,69` is now 0.69. The same goes for a setting sent over MQTT or with `POST /api/v2/settings`. The web page refuses text that is not a number and names the field; a whole-number setting takes whole numbers only. A number with a comma in a JSON body on the `/api/v2/sat/` routes is still cut off at the comma, and SAT temperatures and the location over MQTT still need a point (TASK-3733)
- `/api/v2/sat/status`: the answer is no longer damaged when a value changes while it is being sent (TASK-3698)
- `/api/v2/device/info`: the answer is no longer damaged when a number in it becomes longer while it is being sent. Before, one character could be sent twice (TASK-3698)
- Web UI: when the page Monitor > OT Support cannot load the stored data about the thermostat and the boiler, it says so and shows a "Try again" button (TASK-3710)
- Clearing the stored WiFi should no longer crash a gateway that runs on WiFi (tested on a test build with the same change, beta.803). WiFi stays on until the restart, and a busy connection attempt cannot keep the old network stored: the gateway tries the erase up to five times and logs one line when it fails (TASK-3759).
- OTGW32 on a cable: when the network chip stops working while the link still shows as up, the gateway now resets that chip and goes on over the cable, without a restart. A chip that lost its setup is found within about 15 seconds; a chip that stops receiving is found by extra pings to the router. Before, the gateway waited 8 minutes and then moved to WiFi or restarted (TASK-3740). Tested with the real code on a computer, not yet with a real cable
- OTGW32: when the cable has a link but the gateway gets no address, while it runs on WiFi or on its own access point, it now resets the network chip after a minute, at most once in 15 minutes. If that does not help, the chip is bad and WiFi is not connected, the gateway restarts, at most three times (TASK-3740)
- OTGW32 on a cable: the check for a silent cable now also works on a network whose router does not answer ping, while memory is low, and directly after the cable was pulled and put back (TASK-3740)

## [2.0.0-beta.777] - 2026-12-24

### Added

- Web UI, SAT: Boiler capacity and Boiler minimum power show the value in use and where it comes from; the minimum now has its own row with a name, unit and help text. The SAT wizard has a step for both. A decimal comma in these two fields is saved as a decimal point (TASK-3730)

### Fixed

- Web UI: the header stays at "checking…" until the first health answer. In 2.0.0-beta.774 it could show "1 connection issue" for a few seconds after the page loaded, although nothing was wrong (TASK-3731)
- Web UI on the OTGW32: the Dutch page says "niet verwacht" for a thermostat that does not have to be there, and the icon in the legend of the connection diagram is round again (TASK-3732)
- SAT heating curve self-tune: the parts of the day now follow the time zone of the gateway. Before, they followed UTC, so in the Netherlands every part started 1 hour late in winter and 2 hours late in summer. Hours that were already counted keep their old part and are replaced by the next 12 counted hours. In SAT simulation the coldest hour of the day moves in the same way (TASK-3694)

## [2.0.0-beta.774] - 2026-12-23

### Added

- Web UI: the simulation and telemetry labels in the header open their explanation on a tap; a tap outside or Escape closes it (TASK-3623)
- SAT: new setting for the lowest output of the boiler in kW (`satboilerminpower`, 0 = unknown; REST `boiler_min_power`, MQTT `sat/boiler_min_power`). When it is unknown the gateway uses the minimum the boiler reports, or else 20 % of the maximum as an estimate. The SAT status shows the minimum and maximum in use and where they come from. If your boiler reports the modulation as a percentage of its maximum, set it to 0.1 (TASK-3730)

### Changed

- SAT power and energy: from this build SAT counts the heat of a boiler that burns at its minimum. Before, 0 % modulation counted as 0 kW, while the boiler does burn then. The energy counters and the gas estimate rise faster, often several times. Their totals are not reset, and the days before the update stay too low. When the boiler capacity is still at the default of 24 kW, the maximum the boiler reports is used (TASK-3730)
- Web UI: every run of the first-time setup has a location step; switching remote telemetry on asks for a location first, and "Do not use a location" can only be chosen while remote telemetry is off. This is enforced in the web page only, not in the API (TASK-3342, ADR-336)

### Fixed

- SAT: `sat/power` becomes 0 when SAT stops controlling. Before, it kept its last value. The time SAT stood still is no longer added to the energy counters, and neither is the heat of a simulation (TASK-3736)
- Web UI: the live link reconnects as soon as the page is visible again, for example after unlocking a phone, and its status no longer waits for the next health poll (TASK-3731, GitHub #746)
- Web UI on the OTGW32: the thermostat link in the connection diagram reads the thermostat's own state instead of the boiler's. A missing thermostat shows as disconnected in gateway and monitor mode, and grey in master, bypass and loopback mode (TASK-3732, GitHub #747, ADR-155 amendment)

## [2.0.0-beta.767] - 2026-12-23

First release candidate for 2.0.0.

### Added

- Wired Ethernet: the check for a link that is up but passes no traffic now also runs on the wire. It writes one telnet line and a record that survives a power cycle, readable in `/api/v2/device/info` as `eth_dead_first`, `eth_dead_latest` and `eth_dead_check`. `eth_dead_chip` shows the state of the network chip at the first verdict of a boot, or why it was not read. After the verdict the unit switches to the stored WiFi and stays there until the cable is replugged or the unit restarts (`eth_wire_held`). Without stored WiFi, or when that WiFi cannot be reached, it restarts, at most three times without an hour of a live wire in between (`eth_dead_restarts`). The network chip now gets a full reset pulse at every boot. The verdict takes 7 to 10 minutes in our simulation, so leave a hung unit alone for 15 minutes before a power cycle. Host tests only; no cabled unit on our bench (TASK-3628).

### Fixed

- OTGW32 on a cable: the gateway could crash a while after the cable was pulled. The name service (mDNS) kept using WiFi parts that were removed when WiFi was switched off, and used them again when the access point opened or WiFi connected. The name service now stops before WiFi goes off and starts again after it (TASK-3723). Tested with the real code on a computer, not yet with a real cable
- OTGW32 on a cable without a working WiFi network: the access point of the gateway now opens about a minute after every loss of the cable. Before, it opened the first time only, and after some short losses it opened too early (TASK-3724)
- MQTT: `otgw-firmware/network/mode` now also becomes `wifi` after a switch from the cable to WiFi. Before, that message was sent over the cable that was just pulled and never arrived (TASK-3724)
- OTGW32: when the network cable was put in while the WiFi setup page was open, the WiFi radio stayed on and the gateway kept showing its own open WiFi network. WiFi now goes off, and the gateway no longer stands still for a second (TASK-3725)
- WiFi setup page: "Exit" closed the page and the WiFi network of the gateway, so it could not be reached until the power was removed. The setup page now opens again. A network cable that is put in after "Exit" no longer closes the page a second time, which could crash the gateway (TASK-3711)
- OTGW32 with a fixed WiFi address: when the network cable is pulled and the gateway goes back to WiFi, it uses the fixed address again. Before, it asked the router for an address until the next restart (TASK-3713)
- The setup network of the gateway appears again when the hostname has more than 14 characters. The network name then starts with the first 14 characters of the hostname, followed by the MAC address (TASK-3720)
- Webhook: a message is no longer lost when the network drops and comes back during the third send attempt, or when the gateway moves from WiFi to Ethernet at that moment; the current state is sent again once the link is up (TASK-3696).
- OTGW32: a possible crash right after the switch from WiFi to the cable. The WiFi radio now stops without removing the network objects that a connection still uses (TASK-3718). Tested on a computer only, not with a real cable
- Update page: on a cabled unit it now says that without saved WiFi a second device with WiFi, or USB, is needed to finish the update (TASK-3726).

## [2.0.0-beta.750] - 2026-12-23

### Changed

- Boards without PSRAM create the webhook and weather task only when one of the two is switched on; about 10 kB more free memory while both are off (measured on one OTGW32, 6 minutes after a start). `device/info` gains `webhook_task_failed` (TASK-3690).
- SAT with appliance type heat pump or hybrid: when no more heat is needed, SAT now keeps the appliance on until it has burned for its minimum time (heat pump 10 minutes, hybrid 3 minutes, counted from the moment it reports flame or compressor on). It can deliver a little more heat than needed during that time. A gas boiler, and "Auto", which counts as a gas boiler, stops at once as before; a boiler fault, a hot-water draw or closed valves still end the run earlier (TASK-3502).
- SAT solar gain: the boiler now counts as doing little when its flame is off, or when it burns at a reported modulation of 20 % or less. Before, only a modulation below 20 % counted, so a high last value blocked solar gain while the flame was off, and a boiler that never reports its modulation always counted. Solar gain is off by default (TASK-3455).
- SAT after a lost OpenTherm connection: when SAT was in PWM (on/off) mode it now goes on in PWM once the boiler answers again. Before, it went back to continuous mode. During the loss `sat/mode` stays `pwm`; the boiler gets the same hand-back as before and no other command (TASK-3426).

### Fixed

- DIYLESS shields on a LOLIN S3 Mini (board mode 4): the gateway no longer restarts by software and no longer takes an update over WiFi, because on a tester's unit such a restart left it silent until the power was removed (GitHub #738). To restart, remove the power for 10 seconds; to update, use USB. Every other board works as before (TASK-3709). Also: `device/info` gains `restart_needs_power_cut`, and a fixed WiFi address is kept when the setup portal ends without a restart. The cause of GitHub #738 is not solved.
- SAT: a boiler fault now also stops the frost guard when both the flow temperature and the outside temperature are missing. Before, with no thermostat connected and a room at 6 °C or lower, the frost guard could keep asking for 30 °C while the fault stop asked for 10 °C and heating off (TASK-3424).

## [2.0.0-beta.736] - 2026-12-22

### Added

- `/api/v2/device/info`: `dram_free`, the free internal heap without the RTC FAST RAM (about 7.7 kB). Diagnostics only: the memory checks keep using `freeheap` and `maxfreeblock` (TASK-3693).
- Prerelease builds only: `POST /api/v2/debug/psrammalloc?limit=N` (1024 to 4096, default 4096) sets the size up to which malloc prefers internal RAM, on boards with PSRAM. A restart or an OTA upload sets the default back (TASK-3692).
- Prerelease builds only: the debug switch `wsnagle` (default 0) turns Nagle on for new `/ws` connections, and `ws_txpbuf_max` reports the longest `/ws` send queue (TASK-2999).

### Changed

- SAT: the daily heating curve median sorts its sample ring in place, so every unit has 5760 bytes more internal RAM. The result is the same (TASK-3687).

## [2.0.0-beta.732] - 2026-12-22

### Added

- Prerelease builds only: telnet key `M` prints a map of the internal heap; it takes memory only while it runs (TASK-3329).

### Changed

- Web UI, DHW box: when a boiler never sends the DHW temperature (msgID 26), the box now shows the flow temperature while hot water runs, labelled "boiler flow (no DHW sensor)", instead of a dash. It is not a tank temperature. Graphs and history are unchanged (TASK-3489).
- Web UI, SAT page: the message panel now shows the most severe message first (TASK-3605).
- Web UI, SAT page: the setup wizard moved from the page header ("Re-run setup") to SAT Settings, and the tab icons are drawn icons instead of emoji (TASK-3607).
- Web UI, Home: the second line of the room display reads "thermostat reads 20.9° · via BLE sensor", so the measured room temperature is no longer mistaken for a setpoint; a wide font no longer clips the line (TASK-3608).
- OT-Direct: `DP=` (MQTT `debugptr`) now takes 2 or 3 hex digits like the PIC, so use `DP=00` instead of `DP=0`; the answer is always 3 digits (`DP: 000`). `RS=` (MQTT `resetcounter`) with a wrong counter code answers `SE` instead of `BV`, and text behind a valid code is refused. `RM=` takes an ID of 1 to 3 digits and a value of 1 to 4 hex digits; anything else (more digits, a sign, `0x`, a space, text behind it) is refused with `BV`. Before, `RM=1:3C00F` stored `C00F` and `RM=1:-3C0` stored `FC40` without a warning. Valid `RS=` and `RM=` commands answer as before (TASK-3210).

### Fixed

- Webhook: when the network drops during the third and last attempt, or while the name of the webhook server is looked up, the current state is now sent once the network is back; before, it was lost. A very short drop inside one attempt can still be missed. A name that cannot be looked up is tried three times, like a server that does not answer (TASK-3617).
- SAT self-tune: the history of the last 16 curve steps (`/sat_tune_steps.json`) now survives a filesystem update, over the web page and with the flash scripts; before, every filesystem update erased it (TASK-3508).
- Wired Ethernet DNS at boot comes back faster. The gateway now keeps the DNS server from the moment its wired address is assigned, so a failing WiFi reconnect that wipes the DNS table before the switch to the wire no longer leaves it without DNS: the server is put back at the switch itself. When nothing was kept, the gateway asks the DHCP server for the same lease at the switch and then once per 5 s check for 60 s, then at most 3 more times a minute apart (15 requests per switch on a network that hands out no DNS server; beta.706 asked 3 times, a minute apart). This brings DNS back within 60 s only when the DHCP server answers; with no answer at all the unit stays without DNS, and `/api/v2/device/info` shows it (`eth_dns_renews`, `eth_current_dns` 0.0.0.0). New in device/info: `eth_dns_from_gotip` and `eth_dns_restore_ms` (TASK-3649). Host tests only; not yet confirmed on a wired unit.
- Prerelease builds only: on a board that sends OpenTherm frames with RMT, `ottiming` now counts frames, the longest gap, stalls and the relay latency (they stayed 0 before), and it reports `first_frame_ms`, the time from the start of the firmware to the first master frame. The lateness histogram stays empty there: RMT has no interrupt per edge. (TASK-3522)
- OT-Direct in master mode with a thermostat connected: Push setpoint and Follow thermostat setpoint now work. The thermostat gets the pushed setpoint when it asks for it, a setpoint dialled on the thermostat ends the push, and the boiler gets only the setpoint of the thermostat instead of two values in turn. Without a thermostat nothing changes (TASK-3571).
- Web UI settings: the help of the hardware board setting is correct for a LOLIN module without a PIC, and every settings control has a name for screen readers (TASK-3525).
- Remote telemetry on an OT-Direct board (OTGW32): a setpoint command that you type on port 25238 while SAT is on is refused, and the text of that refused command is no longer recorded. The answers to `DP=`, `RS=` and `RM=` no longer repeat free text either (TASK-3210).
- Filesystem update over the web page: on a board with PSRAM the kept files (self-tune window and steps, Dallas sensor names, SAT markers, PWM flag, reboot counter and log) are now copied to PSRAM first; before, they were lost when the internal memory was fragmented. The firmware that is running makes the copy, so this helps from the first filesystem update after the new firmware has started. A board without PSRAM is unchanged: these files are still lost when its largest free block is smaller than 8192 bytes plus the file (TASK-3508). Checked on a bench unit with PSRAM; the board without PSRAM with host tests only.

## [2.0.0-beta.706] - 2026-12-21

Builds in this beta: beta.706 (previous public beta: beta.694; builds beta.695 to beta.705 were not public). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.706.md`. Soak shortened to 15 minutes by the maintainer's decision.

### Added

- OTGW32: OpenTherm transmit frames are played by the RMT peripheral instead of per-edge timer interrupts. Built in with `-DOPENTHERM_TX_RMT` and used only on a board with the RMT capability (the OTGW32); every other board, and a channel that cannot be allocated, stays on the timer transmitter, which remains the fallback (TASK-3522). Bench: one unit without a boiler, sending only, no frame rejected. Not shown: the absolute bit time on the wire, reception, a boiler answering a frame sent this way, load.
- Prerelease builds only: `GET /api/v2/debug/ottiming` reports the lateness of the transmit interrupt as a histogram, frame gaps and stalls, which transmitter each line uses and the RMT counters; `POST` clears them. The telnet state dump gets `ot_timing` and `ot_tx` lines (TASK-3522). The tool that records the transmit pad is a bench build option (`-DOTGW_PAD_CAPTURE`) and is compiled out of the release image; the endpoint then reports `pad.compiled` as false. `scripts/check_static_ram.py` checks the static memory of an image against a baseline (TASK-3651).

### Changed

- Boot order, groundwork for wired Ethernet first (ADR-363): on a board that can be an OTGW32 the hardware mode is resolved before WiFi starts; a Classic keeps WiFi first. No wired probe runs before WiFi yet. One edge: an OTGW Classic with an ESP32-S3 module that is not a LOLIN S3 Mini, in automatic board mode, has its PIC probed before the WiFi setup portal on its first boot only; after that the board mode is stored and WiFi comes first again. Host tests only, not yet checked on hardware (TASK-3339).
- The check for a WiFi link that is up but passes no traffic is one block of rules, called by the WiFi supervisor. No change in behaviour is intended; first step of the work on the wired network hang. Host tests only (TASK-3628).

### Fixed

- Device info page: on some boots of a Classic with an S3 module, /api/v2/device/info answered "busy, low memory" on every call although the gateway had enough free memory. Its memory check asked for one free block of 8192 bytes; it now asks for what the page really needs (about 7 KB: its snapshot and one send buffer, plus a margin), which those boots have. On such a boot the gateway still admits only one web API request at a time (the rule for a second request is unchanged): the web UI follows the number the gateway reports and a second request in parallel gets the usual short busy answer. The largest free block at two boot points is now shown in the telnet banner and in device/info (TASK-3652).
- Wired Ethernet: the Ethernet DNS server is kept across the switch away from WiFi and written back when it is lost, so a unit with stored but unreachable WiFi no longer runs without a DNS server until the next renewal. Host tests only; not yet confirmed on a wired unit (TASK-3629).
- Wired Ethernet: one bad link reading no longer throws the gateway off the wire. It falls back to WiFi only when the link reads down at two 5 s checks in a row, so a real cable pull now switches at most 5 s later. A single down reading is counted in `/api/v2/device/info` as `eth_link_blips` (TASK-3641). This is not a fix for the network hang that was reported on wired units. Host tests only; not yet confirmed on a wired unit.
- Wired Ethernet at boot: the gateway no longer releases its DHCP lease and asks again a few seconds after the first answer. The DHCP client is started once; the 5 s check only looks whether link and address are there, and no loop pass waits on DHCP anymore (TASK-3641, TASK-3634). When the unit runs on the wire with DNS 0.0.0.0 and no server remembered, it asks the DHCP server for the same lease again (at most 3 times per switch to the wire, a minute apart); the address stays in use. `/api/v2/device/info` shows what happened since boot: `eth_begins` (1 on a healthy boot), `eth_dns_renews` and `eth_dns_lost_at_switch`. Host tests only; not yet confirmed on a wired unit.

## [2.0.0-beta.694] - 2026-12-21

Builds in this beta: beta.694 (previous public beta: beta.642; builds beta.643 to beta.693 were not public). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.694.md`. Soak shortened to 15 minutes by a one-time decision of the maintainer.

### Added
- Setting "HA force_update" (default off): adds `force_update: true` to the Home Assistant discovery configs of the room (ID 24) and outside (ID 27) temperature sensors. Meant for Home Assistant consumers outside this firmware (TASK-3581).
- SAT self-tune step history, diagnostics only: REST `/api/v2/sat` `curve_tune.steps`, MQTT `sat/curve_tune/steps/{count,run,sign_flips,history,confidence}`, log lines SATTUNES and SATTUNEC (TASK-3508, TASK-3518).
- The board-mode setting is "Hardware board" with an option for DIYLESS shields on a LOLIN S3 Mini (value 4); the unit then reports hardware type `diyless-s3mini` (TASK-3525, TASK-3524, TASK-3523, TASK-3531).
- Italian web UI, fetched from GitHub Pages after you pick it in the language menu; machine translated (TASK-3565, TASK-3566).
- Device info shows `chip_model` and `chip_model_est` from the chip's eFuse (TASK-3521, TASK-3528).
- SAT warns when its control setpoint does not reach the boiler (TASK-3601, GitHub issue 709): on a PIC board in gateway mode, when SAT is active with heating on and a control setpoint of 8 C or more, and no OpenTherm MsgID 1 frame goes to or comes from the boiler for 120 s, the new MQTT topic `sat/cs_not_delivered` turns `true` and the web UI shows a warning that the thermostat sends no control setpoint the gateway can replace, so SAT can only switch heating on and off. The PIC acknowledges `CS=` on the serial link in that case too, which is why this is detected from the bus. Host tests only, not tried on a bench.
- Remote telemetry: the maintainer can stop and resume one gateway from the server (TASK-3213, ADR-317 part B). A stopped gateway keeps logging in and polling about every 15 minutes but captures nothing for the upload and sends nothing. Records captured before the stop are sent after the resume; records captured during the stop are not. A block beats a stop. `GET /api/v2/device/health` gains `stopped`, `blocked` and `poll_minutes`. The web UI does not show the stopped or blocked state yet (TASK-3591). Host tests only, not tried on a bench.
- Orphan Home Assistant discovery configs are cleaned up once after boot (TASK-3582, TASK-3612): retained configs for OpenTherm IDs your bus never carried are cleared, paced one at a time, with a marker file so it runs once. `POST /api/v2/discovery/cleanup` starts it by hand and `GET /api/v2/discovery` reports a `cleanup` object. Ported from the 1.x fix.

### Changed
- SAT lifts the control setpoint to the pre-flame floor (the higher of the cold setpoint and the minimum start setpoint, capped at the maximum setpoint) in the no-return start-up window before the flame (TASK-3563).
- The daily discovery heal announces only OpenTherm IDs seen on the bus (TASK-3579).
- The thermostat flags (ID 6) are republished about 5 seconds after their discovery config and after every republish-all (TASK-3580).
- Remote telemetry: a paused or blocked gateway backs off up to 15 minutes between retries instead of 60 (TASK-3213, ADR-317).
- Remote telemetry uploads a catch-up burst on ONE reused TLS connection instead of opening a connection per record (TASK-3615, ADR-353 rule 7), after the scheduled catch-up tokens of TASK-3516: a burst of 5 records at least 300 ms apart, then a fixed 2.5 s gap, at most 24 a minute. Host tests only; the field check of the reused connection is still open.
- On a board without PSRAM the settings and the health report read the remote telemetry opt-in back as off, also when an older stored value is on (TASK-3214).
- The T/R and B/A pairing survives a PIC answer line between the two frames (TASK-3578).
- The firmware's own PR= polling pauses while a client is connected on port 25238 (TASK-3584).
- Board detection reads the module type from the eFuse instead of using extra memory as the sign of a LOLIN (TASK-3528).
- The board-mode hint is kept in RTC memory and no flash is touched on the boot path (TASK-3537).
- Web UI fonts load from the OTGW site with system fonts as fallback (TASK-3570); Settings > System hides the raw location rows (TASK-3484); the Monitor OT support grid prints the message ID on every cell (TASK-3488); the Home schematic puts the setpoint line on its own row (TASK-3520).
- The legacy PIC 4.3 hex image is removed from the file system image (TASK-3568).
- Every beta body tells units on beta.504 or older to do the one-time USB step first (TASK-3573).
- The OT-Direct engine keeps running when the network is down (TASK-3521). Host tests only.
- MQTT, WebSocket and webhook handling stop when the link drops and stay silent in the access point fallback; the web server keeps serving over the access point (TASK-3617). Host tests only.
- Boot no longer waits for WiFi or the setup portal; the reconnect runs from the main loop (TASK-3618). Host tests only.
- OT-Direct transmit edges are written from IRAM and the GPTimer interrupt runs at priority 3 (TASK-3620, OpenTherm library). Host tests only.
- Remote telemetry backs off up to half of the unit's buffer time (15 to 240 minutes) when the service is silent, resets only on a stored record, and sends catch-up bursts of at most 5 records, then one every 2.5 seconds (TASK-3516).
- The update page warns a unit on Ethernet before the safe-mode jump: the safe-mode updater has no Ethernet driver (TASK-3631).

### Removed
- BREAKING: the 7-day curve advice: REST `curve_tune.advice_7d` in `/api/v2/sat`, the MQTT topics `sat/curve_tune/advice_7d/{state,days_with_data,coeff}`. The firmware no longer writes `/sat_advice7d.json`; a leftover copy (at most 448 B) stays on flash unused (TASK-3483). A sensor of your own on those topics shows unavailable. Host tests only.

### Fixed
- A unit that fell back to the access point and then switched to Ethernet no longer reports AP Mode in device info, REST and on the display (TASK-3630). Host test only; the check on a unit is open.
- PIC boot commands such as C2= and H2= are no longer skipped as invalid (TASK-3480).
- A PS=1 summary field outside the f8.8 range is rejected instead of overrunning a buffer (TASK-3114).

### Internal
- No change in behaviour, code or tests: TASK-3513, TASK-3514, TASK-3517, TASK-3509, TASK-3515, TASK-3529, TASK-3530, TASK-3538, TASK-3572.
- Task files, notes, closures and documents only: TASK-1740, TASK-3215, TASK-3482, TASK-1984, TASK-2002, TASK-3170, TASK-3291, TASK-3388, TASK-3450, TASK-3499, TASK-3500, TASK-3507, TASK-3510, TASK-3511, TASK-3512, TASK-3519, TASK-3526, TASK-3534, TASK-3567, TASK-3574, TASK-3575, TASK-3588.
- Renumbered: the subject of the self-tune confidence commit carries TASK-3516; that work is TASK-3518. The TASK-3516 lines above are the upload schedule.
- 1.x line only (shipped in v1.8.0-beta.1): TASK-3222, TASK-3444, TASK-3474, TASK-3475, TASK-3476, TASK-3477, TASK-3577, TASK-3478.
- New or follow-up tasks, nothing built yet: TASK-3522, TASK-3536, TASK-3560, TASK-3561, TASK-3562, TASK-3569, TASK-3571.

### Known issues
- Nothing in this range was run on a real boiler; the SAT start-up floor has host tests only.
- The DIYLESS option, the eFuse module detection and the unit start after TASK-3537 are not tried on real hardware yet.
- A board without extra memory can answer HTTP 503 for about half of a burst of requests although it reported it could take 4 at once (TASK-3506, open).
- OT-Direct, gateway mode: a thermostat that never asks for or writes ID 56 or ID 57 and leaves no free slot never passes SW= or SH= to the boiler (one tester report, TASK-3569); Data-IDs the thermostat never asks, such as ID 18 and ID 26, can stay empty (TASK-3560); a slave reply can be dropped when the loop runs within 500 microseconds of sending it, found by code review only (TASK-3536).

## [2.0.0-beta.642] - 2026-12-17

Builds in this beta: beta.642 (previous public beta: beta.641). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.642.md`.

### Changed
- SAT: the "Minimum start setpoint" now also applies in three pre-flame situations that had no start value: PWM idle without a flow temperature, the PWM ON phase with overshoot protection off, and continuous mode with overshoot protection off. Before the flame lights SAT sends the higher of the cold setpoint and the minimum start setpoint there; the floor ends at flame-on. The two start-up situations after boot with an unknown return temperature are unchanged (TASK-3269).

### Internal
- Notes, checks, tests, scripts, decision records and task closures without a change in behaviour (since beta.641: 40 commits, 39 of them without a change in firmware behaviour; the one source file that changed apart from the version banner is SATcontrol.ino).

### Known issues
- The SAT change was proven by host tests and one 60 minute bench run, not by a unit in the field and not on a real boiler.
- On that bench run the first SAT status request got one brief HTTP 503 and the counter of lost upload data cuts rose from 0 to 7; the cause of both is not established.
- A board without extra memory can answer HTTP 503 for about half of a burst of requests although it reported it could take 4 at once (TASK-3506, open).
- The known issues of beta.641 stay open, see its notes.

## [2.0.0-beta.641] - 2026-12-17

Builds in this beta: beta.641 (previous public beta: beta.637). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.641.md`.

### Added
- SAT: new setting "Minimum start setpoint" (10 to 80 degrees C, default 22; REST `min_start_setpoint`, MQTT `sat/min_start_setpoint`). It sets a lowest start setpoint for SAT and applies only until the flame lights (TASK-3269).

### Changed
- SAT: the end-of-cycle overshoot check no longer counts the seconds in which heating is switched off (cold cutoff, summer simmer, valves closed) (TASK-3311).
- With uploading on and extra memory present, the data waiting to be uploaded sits in one buffer instead of two; what is uploaded and how often stays the same (TASK-3217).

### Internal
- TASK-3429: a prerelease-only debug route for the memory bench and a health field for the largest free memory block. Internal only, not in the release notes.
- Notes, checks and task records without a change in behaviour: 8 task ids (TASK-3416, TASK-1740, TASK-3210, TASK-3299, TASK-3299.1, TASK-3490, TASK-3491, TASK-3492).

### Known issues
- On units without extra memory the lowest free memory seen since boot was very low once; under investigation.
- The SAT changes were not run on a real boiler (host tests and a simulation soak only).
- The known issues of beta.637 stay open, see its notes.

## [2.0.0-beta.637] - 2026-12-16

Builds in this beta: beta.637 (previous public beta: beta.636; beta.638 builds are not public). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.637.md`.

### Changed
- SAT: while SAT is on and the boiler reports a fault, SAT pauses PWM and sends the configured maximum modulation (MM) together with CS=10 and CH=0; before, the PWM state was left as it was. The pause ends at the first control pass after the fault bit is gone (TASK-3386).

### Known issues
- The fault scenarios of this change have host tests but were not run on hardware with a real boiler fault (waived by the maintainer).
- The known issues of beta.636 stay open, see its notes.

## [2.0.0-beta.636] - 2026-12-16

Builds in this beta: beta.636 (previous public beta: beta.635). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.636.md`.

### Changed
- The Credits page splits the card "Built on" into two cards. "OTGW makers" lists Schelte Bron, Tim Steele (tjfs), George Ntellas (Sergeant D), Alex Wijn (Alexwijn), Nodo Shop and Ihor Melnyk, in that order. "Software we build upon" lists Bert Melis, Jens Fleischer, RobR and the line about the open-source libraries. The text key `about_credits` is replaced by `about_otgw`, `about_software` and `about_tim` in the built-in English text and the nl, de and el packs. The Greek wording has not been reviewed by a native speaker (TASK-3461).

### Known issues
- Five brief uploads to the remote service failed on a bench unit running beta.635; each one recovered and the unit counted no dropped or evicted data. Cause unknown.
- Updating from beta.629 to beta.635 with the GitHub option on the update page can stop after the restart with the web files not installed (the page says the unit is busy, HTTP 503). A web-files-only update recovered the unit; the zip route works. Under investigation, one run each so far. Not a change made in beta.636.
- One tester reported that updating from beta.629 with the GitHub option stopped on the first step of the update page and needed a power cycle; the zip route worked for them. Not reproduced on our bench yet.

## [2.0.0-beta.635] - 2026-12-16

Builds in this beta: beta.630 to beta.635 (previous public beta: beta.629, whose block was not rolled up; its items are in this block). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.635.md`.

### Added
- Settings > SAT is a rail of six topics with an unsaved dot per topic; the pointer card on Settings names the SAT Settings tab and opens it (TASK-3345).
- Follow thermostat: when you switch SAT on, or switch follow thermostat on, SAT adopts the current thermostat setpoint at once; later changes keep the two equal readings in a row rule. The default of follow thermostat is unchanged (TASK-3340).
- Every beta draft carries the capture tools as loose assets, equal to the members of the flash zip; `otgw_capture.py` finds the paho wheel next to itself (TASK-3371).
- The update page offers "Repair web files (<version>)" when the unit runs the newest release but its web files do not match its firmware (an update whose second step never finished). It saves the settings, downloads only the web files image, checks its size and SHA-256 and runs the web files step; no firmware is uploaded. The web UI banner for that mismatch says what is wrong and links to it (English and Dutch). A page opened by host name can no longer start an update that needs the updater (TASK-3383, ADR-341).

### Changed
- SAT Kp now uses a fixed factor of 2 instead of the heating curve coefficient (Sergeant D, register entry 666, TASK-3438). Kp = (2 x curve value) / divisor, divisor 3 for radiators and 4 for underfloor heating; Ki and Kd follow from Kp as before. The curve value still follows the coefficient, so a self-tune step still moves the gains, only without the second coefficient factor. At coefficient 2.0 nothing changes; at any other coefficient Kp, Ki and Kd change by a factor 2 / coefficient (radiators at coefficient 2.2 and the same curve value: Kp 26.693 before, 24.267 now). A unit that stores a coefficient other than 2.0 gets different gains after the update; there is no migration. The room zone PIDs use the same formula, one Kp formula for every room (Robert, register entries 668, 670 and 671); the zone Kp and Ki are now rounded to 6 decimals like the main Kp and Ki, Ki taken from the rounded Kp. REST kp, ki, kd and MQTT sat/kp, sat/ki, sat/kd show the new values.
- A boiler fault stops the boiler: while MsgID 0 slave status bit 0 is set, SAT sends CS=10 and CH=0 until the bit is gone, instead of skipping its control step. Not yet seen on a real boiler fault (TASK-3328).
- On a board without PSRAM the Remote telemetry card is not shown at all (TASK-3369).
- Remote telemetry: a record the collection point refused stays queued and is given up, counted in `refused_lost`, after the third refusal (TASK-3363).
- The flash tool menu says option 1 keeps the WiFi login and resets the settings, and the docs say the same (TASK-3374).
- Release tooling: `scripts/check_pages_release.py` checks the Pages side of a 2.x release (TASK-3364); `scripts/beta_publish.py` pushes the Pages commit as a default step, refuses to move the Pages channel backwards (`--allow-pages-downgrade` overrides) and writes the Pages check results into the build ledger (TASK-3370).
- After a restart with the outside temperature missing, a boiler fault that clears now gets its hand-back sent (CS=0, CH=1, MM=T). Before, the boiler stayed on CS=10 and CH=0 while the SAT text said it was handed back. Tested on the real control loop on the host; not seen on a real boiler fault (TASK-3402, follow-up of TASK-3328).
- The frost guard also acts during an outside-temperature hand-back without a thermostat: SAT sends nothing then, so the guard acts as with SAT off. Only the outside-temperature hand-back is covered (TASK-3336, ADR-334).
- A settings change posted while the previous change is still being written to flash is no longer lost: two changes about 2 seconds apart followed by a reboot kept only the first. The check that skips a save when nothing changed now compares a 64-bit fingerprint of the settings instead of a shared byte copy; a collision (about 2 to the power minus 64 for a change spread over several words) would cost one save (TASK-3405).
- The four SAT view tabs wrap into two rows under 720 px, so the SAT Settings tab is no longer off screen on a phone at 320, 375 and 390 px (TASK-3347).
- The rail items of the SAT Settings rail and of the Settings page are at least 44 px high on a phone (under 720 px); tablet and desktop keep their height (TASK-3415).
- Max flow setpoint: after you move the slider on the SAT page, the row in SAT Settings (System & boiler) shows the new value, and typing the old value counts as a change again. The hint lists only the accepted values, 0 or 20 to 80; 0 sends no SH= and the boiler keeps its last value (TASK-3414).
- The header chips (host name, version, IP) fill from any successful device info answer, also a later one. After a failed start they show the host name and no version, and retry after 4, 8, 16 and 32 seconds, then every 60 seconds (not in a hidden tab), instead of staying at three dots until a reload (TASK-3335).
- At page load the OT-Direct status rows retry a refused request (HTTP 503) instead of staying empty until the next 15 second poll (TASK-3333).
- The update page is readable in the dark theme (contrast was 1.48:1 to 2.05:1), follows the same theme setting as the web UI, and shows a failed read of the unit as a warning with a "Try again" button that keeps the focus. It says what to do on a login answer or an answer that is not JSON (TASK-3334).
- The update page says what the wait after the settle countdown waits for (the last answer of the unit, or the login dialog), and a boot timeout advises "Try again" instead of a page reload. A reload forgets the web files step and leaves the unit on new firmware with old web files (TASK-3384).
- Remote telemetry: the name of the unit's own fallback access point (OTGW- plus the last three MAC bytes) is masked in the recorded text, like the WiFi name and password already were. Tested on the host, red before and green after; the check on a unit and the rescan of field data are still open (TASK-3413).
- SAT hands the boiler back to the thermostat when the boiler flow temperature (MsgID 25) is Data-Invalid or has not been updated for 60 seconds: CS=0, CH=1, MM=T once, then nothing until the flow is fresh again. It replaces the old keep-control rule. A unit that never received a flow temperature since boot waits 360 seconds first. SAT resumes in the mode it had; a boiler fault wins over this hand-back. `flow_temp_missing` in `/api/v2/sat/status` and the retained MQTT topic `sat/flow_temp_missing` show it. Host-tested; no hardware scenario run (TASK-3036, ADR-333).
- An outside-temperature hand-back from PWM pauses PWM and resumes in PWM instead of restarting in continuous; the OpenTherm-loss hand-back, the restart hand-back and switch-off still end PWM. Host-tested (TASK-3312, ADR-338).
- The frost guard also acts during a flow-temperature hand-back without a thermostat, like the outside-temperature hand-back already did. Host-tested (TASK-3336, ADR-334).
- A boiler fault that starts during a standing outside-temperature or flow hand-back ends the hand-back and the fault stop takes over (CS=10, CH=0); when the fault clears with the temperature still missing, SAT hands back again. Host-tested; not seen on a real boiler fault (TASK-3386, ADR-344).
- The SAT flame status counts the five minutes without flame inside the current heat request, so STUCK_OFF is no longer published at the start of nearly every PWM on phase. Diagnostic only; the PWM schedule and the CS and MM output are unchanged (TASK-3440).
- On one board variant the OT-Direct start drives a hardware output high once at boot; no setting, no web UI. Host-tested; not tried on real hardware with that output fitted (TASK-3450).

### Back-filled from the beta.629 release notes (missing from [Unreleased] on dev)
- Location is now a general setting (`settings.location`, TASK-3341). The weather latitude and longitude moved out of the SAT settings; the old `settings.ini` names still load and the REST and MQTT names are unchanged. A change applies at once. Opting out of a location and having a place stored never exist together.
- Every location change reaches the remote telemetry device record, with latitude and longitude at 0.1 degree (TASK-3341). Retries of an unanswered update are bounded at three in a row.
- The location is stored in `settings.ini` with 4 decimals (TASK-3341).
- A new Location card in Settings, and a pointer row in SAT Weather (TASK-3346).
- Saving a location clears the opt-out first, and the opt-out reads the settings back (TASK-3427).
- One rounding rule for the weather location in every recorded output, at 0.1 degree, also on the text paths and through the float32 (TASK-3423).
- The sun elevation records "set" and its trace line stays off the recorder (TASK-3430).
- The file explorer opens in the theme chosen in v2 (TASK-3330).

### Documentation
- Which way to send us data: on a board with PSRAM remote telemetry is the preferred way (optional, off until you say yes) and the capture script stays possible; on a board without PSRAM there is no remote telemetry option, so the capture script is the way. The REST answer HTTP 409 on switching remote telemetry on without PSRAM is in the API docs (TASK-3367).

### Known issues
- When memory is almost gone, refusing a new live web UI connection (WebSocket) can still crash and restart the gateway on some builds; the proper fix (TASK-3231) is not in yet. If you keep several browser tabs open on the gateway, close the extra ones (TASK-3119).
- While a boiler fault stands, SAT sends CS=10 and CH=0 and leaves the PWM state as it was; the fault stop does not pause PWM in this build.

## [2.0.0-beta.584] - 2026-12-10

Builds in this beta: beta.582, beta.583 and beta.584 (previous public beta: beta.581; beta.582 and beta.583 were internal builds). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.584.md`.

### Added
- Board without PSRAM: the recording card on the Sensors page says "Recording is not available on this board" and the Start button is disabled; en, nl, de, el (TASK-3350).
- `DIAG_REFUSED_NO_PSRAM` start result: `POST /api/v2/diag/recording/start` names the missing PSRAM in its refusal (TASK-3350).

### Changed
- `POST /api/v2/settings` with `remotetelemetry` true on a board without PSRAM answers HTTP 409 instead of a 200 that echoed true; Off is unchanged (TASK-3350).
- The local recorder does not start on a board without PSRAM even when the heap would fit; the TASK-3026 heap-ring start path is removed (TASK-3350, TASK-3026).
- Remote telemetry codec: a SAT record stamped earlier than the previous time is stored at the previous time (delta 0) instead of wrapping to 2^64-1; `tools/remote-telemetry/otrec.py` reads old wrapped deltas as signed (TASK-3359).

### Known issues
- A board without PSRAM can answer 503 for a moment when many requests arrive at once; the page retries (more 503 counters after page loads seen on a bench unit, cause open).
- When the boiler reports a fault, SAT skips its control step and sends nothing, so the last setpoint stays in force; this is being looked at (also in earlier betas) (SATcontrol.ino:8618-8623).
- A unit with little free memory can fail to load the SAT page for a while (cause open).
- The debug line records of the remote telemetry codec still compute their time delta without a clamp (TASK-3359 covers the SAT records).

## [2.0.0-beta.581] - 2026-12-10

Build in this beta: beta.581 (previous public beta: beta.574; beta.575 to beta.580 were internal or alpha builds). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.581.md`.

### Added
- SAT page: card "Extra rooms (zones)" in the Technical view, one row per zone with room, target and active state, hidden at none; en, nl, de, el (TASK-3019).
- `sat/status` field `sh_write` shows "unsupported" when the boiler answers Unknown-DataID to the SH= write (TASK-3003).
- Capture upload: a long-run capture that needs more than one zip part becomes ONE tar.xz with the hours unpacked, `--zip` keeps the old build (TASK-3166).

### Changed
- SAT cold cutoff: underfloor has no hysteresis (heating resumes above the cold setpoint), radiators keep 0.5 C (TASK-3253, ADR-322).
- `sat/sh_rejected` is true only when the boiler answers Data-Invalid to SH=, no longer on Unknown-DataID (TASK-3003).
- Web UI: a SAT room and target older than 150 s are not drawn as live after failed `sat/status` polls (TASK-3321).
- `/update` reads device/info up to 3 times, keeps the file picker and names the cause when the unit cannot be read (TASK-3320).
- Monitor graph asks for the device history again after a failed load: 4, 8, 16, 30 and 30 s, at most 5, only while the Graph tab is shown (TASK-3323).
- Telnet debug: prefix and body of a DebugTf/DebugTln line go out in one buffer with one print, a long line is cut with `~` and keeps CRLF (TASK-3107).
- `flash_esp.py` prints the partition-table refusal on stdout and stderr and names `--migrate` (TASK-3145).

### Known issues
- A board without PSRAM can answer 503 for a moment when many requests arrive at once; the page retries.
- A unit with little free memory can fail to load the SAT page for a while (cause open).
- An empty Monitor graph that does not recover was seen once on a bench unit; cause not proven (TASK-3323).

## [2.0.0-beta.574] - 2026-12-07

Build in this beta: beta.574 (previous public beta: beta.558; beta.559 to beta.573 were internal or alpha builds). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.574.md`.

### Added
- SAT page: fourth tab "SAT Settings" with all SAT settings in groups by purpose, one Location & weather card, one simulation switch, and a device-location tab in the location dialog (secure connection only) (TASK-3284).
- First-time wizard: last step asks whether to turn SAT on; Yes and No are equal, focus starts on No, SAT switches on only when the SAT setup finishes (TASK-3282).
- Self-tune card: texts in en, nl, de and el for the reasons few_parts, parts_disagree, pending and no_clock_legacy (TASK-3238).
- SAT page says why there is no status (low memory, or location 0,0 with self-tune on) (TASK-3179); `sat/status` asks for a 6144 B largest free block instead of 8192 B (TASK-3277).
- Heating failure flag stays raised through a tolerance-band pause (TASK-3298); one SAT echo per short MQTT reconnect while SAT is held back, spaced 60 s (TASK-3259).
- Debug output: `parse_refused` in the restgate telnet line and `/api/v2/debug/restgate`, `hd_parse_refused` in the health debug block (TASK-3285).

### Changed
- ESPAsyncWebServer request parse refuses the connection while the largest free block is under 2048 B and the parse is before the body, instead of risking a restart (TASK-3285; bench check open).
- Stacked charts: y-axis labels are bare numbers 6 units from the axis, the unit moves into the title of each temperature panel (TASK-3052).
- Contrast of legend glyphs, chip texts, language code and menu caret; seven small texts raised to 11 px (TASK-3049).
- Connection pill wraps at 320 px in de and el instead of widening the page (TASK-3262).
- Weather credit links are a 44 px touch target without a layout change (Home and SAT Outside tile), and on the SAT weather card with 8 px more space above; the credit in the location dialog stays small by decision (TASK-3295).
- German: infinitive in the SAT stopped texts, "das Thermostat" in otd_remote_waiting (TASK-3264).

### Known issues
- A unit with little free memory can fail to load the SAT page for a while: `sat/status` answers 503 "low heap" (TASK-3179 and TASK-3277 reduce it, cause open).

## [2.0.0-beta.558] - 2026-12-05

Build in this beta: beta.558 (previous public beta: beta.537; beta.538 to beta.557 were internal or alpha builds). Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.558.md`.

### Added
- Web page asks for the location (GeoJS from the internet address, place search, typed coordinates; 2 decimals), as a dialog on first load and as a wizard step, a Settings row and a SAT hint button; "Do not use a location" is stored as `ui_locationoptout` on the gateway; Open-Meteo and GeoNames credits (TASK-3227).
- Separate Credits page with all attribution (TASK-3272); Open-Meteo credit on the Home and SAT Outside tiles (TASK-3249).
- `sat/outside_src` (sensor, weather, none) in `/api/v2/sat/status` and as a retained MQTT topic (TASK-3254).
- The self-tune card says it needs a location when latitude and longitude are 0,0, with a Set location button (TASK-3179).

### Changed
- An IP-based location is a rough guess unless its radius is known and under 50 km (TASK-3273).
- REST admission by measured memory need, up to 4 requests in flight; `rest_max_inflight` in `/api/v2/health` reports what the memory rule admits at that moment and the web page follows every health answer (TASK-3230, TASK-3109, ADR-300).
- OpenTherm log: each frame is stamped with its own arrival time and non-frame lines keep their order (TASK-3234).
- Settings help of the self-tune shortened to under 300 characters, nl/de/el follow (TASK-3275).
- Remote telemetry card on a phone: one row pattern, 12 px badge, 44 px link (TASK-3225).
- SAT keeps the PWM flag file over a filesystem update and logs which of three restart cases it was (TASK-3178).
- SAT keeps PWM paused through a full heating-off (cold cutoff, all valves closed, summer simmer) and continues it with the next ON phase after the off time, instead of restarting in continuous; a restart of the gateway inside such a pause still comes back in continuous. The end-of-cycle verdict can still end the pause in continuous, as in SAT 5.1.0 (TASK-3255).
- While SAT is held back (first 60 s after a boot, no boiler reply, no recent outside temperature) the static `sat/*` settings are published once, so Home Assistant sees them too; run-time values stay unpublished until SAT controls (TASK-3129).
- SAT: the PWM pause of a full heating-off saves the PWM flag as off in the pause pass itself, and its narration says "first ON phase" when PWM was entered just before (TASK-3260).
- `flash_otgw --migrate --host` checks that the board on USB has the MAC address of the unit at `--host` and refuses before any write when it differs, when esptool sees more than one candidate USB port and no `--port` was given, or when the unit reports no MAC; the write is pinned to the verified port (TASK-3258).
- `flash_otgw.bat` downloads esptool without PowerShell (`curl.exe`, `certutil.exe`, `tar.exe`; Windows 10 1803 or later) and both flash tools check the download against a pinned SHA-256 (trust on first use: the pin is the hash of the archive as first fetched, it does not prove the archive is the one upstream intended). `--migrate` also saves and restores `/sat_pwm_state.json` (TASK-2966, TASK-3178).

### Known issues
- A unit with little free memory can fail to load the SAT page for a while: `sat/status` answers 503 "low heap" (TASK-3179, open). Four browser tabs at once are not yet verified (TASK-3109).

### Removed
- SAT Thermal comfort model removed (TASK-3180): setting SATthermalcomfort, sat/thermal_comfort, the humidity input (MQTT sat/humidity, REST POST /api/v2/sat/humidity, SAThumiditytimeout, sat/humidity_timeout_s, state.sat.humidity, state.sat.humidity_valid) and the topics sat/summer_simmer_index and sat/summer_simmer_perception. SAT regulates on the measured room temperature in every path. A stored thermal-comfort value in settings.ini is ignored. The summer cutoff and sat/ble_humidity stay.

## [2.0.0-beta.537] - 2026-12-04

Builds in this beta: beta.536 (internal, never published) and beta.537 (previous public beta: beta.535). One change, in SAT: the heating curve self-tune. Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.537.md`.

### Changed
- SAT heating curve self-tune: every counted hour is put in night, morning, afternoon or evening (by the middle of the hour); a decision needs 12 counted hours from at least 2 parts of the day and the parts weigh equally; the step is sized to the offset, 0.05 to 0.20 (before: always 0.05); the count starts again after every step. Without a valid clock the old rule stays (TASK-3237).
- The stored self-tune hours use a new file format (version 4); the tuner counts 12 hours again once after the upgrade (TASK-3237).
- New log line SATTUNEP per self-tune decision, and the help text of the setting is rewritten (TASK-3237).

### Known issues
- On a board without PSRAM, repeat tests with 8 web clients at once stopped the unit answering in 11 of 12 bench rounds; it recovered by itself after about 1 to 5 minutes; the cause is not found (TASK-3230).

## [2.0.0-beta.535] - 2026-12-04

Builds in this beta: beta.524, beta.525, beta.526, beta.531, beta.534 and beta.535 (previous public beta: beta.522). Nothing changes in how SAT controls the boiler. Full notes: `docs/releases/RELEASE_NOTES_2.0.0-beta.535.md`.

### Added
- Update chip: an "Install" link that opens `/update` (TASK-3242).
- `/update` has an "Update from GitHub" section; nothing is live behind it in this beta (TASK-3241).
- Flash tool (`flash_otgw.bat`, `flash_otgw.sh`): a menu on a bare run (update by default, factory reset, quit) and a typed ERASE confirmation before a factory flash (TASK-2968).

### Changed
- The Monitor graph is readable on a phone: axis text is 10.5 px from 320 to 667 px, and the 4 hour and 24 hour time axes print fewer labels on a narrow card (TASK-3125, TASK-3248).
- The setting "Also tell about beta versions" reads "Show beta releases" in English, Dutch, German and Greek (TASK-3242).
- Remote telemetry card on a board without PSRAM shows only the reason it is unavailable; the header chip is hidden there (TASK-3214).
- Dutch, German and Greek texts for the Remote telemetry card, its header badge, status and error texts (TASK-3211).
- Em dashes removed from the web page texts in English, Dutch, German and Greek (TASK-3127).
- The setup network is named `OTGW2-<MAC address>` in the flash tool closing text (TASK-2968).

### Fixed
- `flash_otgw.bat` unpacks esptool when started from PowerShell 7 and reports a failed unpacking correctly (TASK-3220).
- `flash_otgw.bat` returns its error code when called through `cmd /c` (TASK-2996).

### Known issues
- On a board without PSRAM, 8 web clients at once made the unit stop answering web requests in some test runs; the cause is not found (TASK-3230).

## [2.0.0-beta.522] - 2026-12-03

Build in this beta: beta.522 only (previous public beta: beta.504; beta.505 to beta.521 were internal builds and were never published). Remote telemetry and the new flash layout are the content of this beta. No change to how SAT controls the boiler; its debug lines and readings now also feed the recorder.

### BREAKING
- The flash layout changes: the firmware slot grows from 2240 KB to 2368 KB and the file system shrinks from 768 KB to 640 KB. Every unit set up before this beta needs ONE USB flash with `flash_otgw --migrate --host <ip>`; there is no route over WiFi for this step. Save your settings first. Steps and what is kept: `docs/guides/USB_MIGRATION_PARTITION_LAYOUT.md` (TASK-2980, TASK-3195).

### Added
- Remote telemetry, optional and off unless the user says yes: a consent question, a card under Settings > System, the REST fields `remotetelemetry` and `remotetelemetryresetid` and `health.remote_telemetry`. No `settings.ini` key. Needs PSRAM. Dialog and card are in English in every language for now (TASK-2937, TASK-3092, TASK-3133, TASK-3135, TASK-3137, TASK-3192, TASK-3010).

### Changed
- The local diagnostic recording (`/api/v2/diag/recording*`) runs on the telemetry recorder; on a board without PSRAM a start is refused before any memory is taken unless it fits (TASK-2984, TASK-1991, TASK-3026).
- The settings call answers 409 "settings.ini was replaced by an upload; reboot to apply it" while an uploaded `settings.ini` waits for a restart; a USB migration keeps the uploaded `settings.ini` and creates `/sat` on upload (TASK-3195).
- `flash_otgw --migrate` waits until the unit has settled, retries the upload of `settings.ini` up to 5 times, checks that the settings hold after the restart and otherwise prints the command to restore them by hand (TASK-3219).
- Smaller update pages and favicon (885 bytes instead of 3627) to fit the larger firmware slot (TASK-2980).
- Release tooling: per-build ledger scripts, `scripts/buildledger.py` (open, add, check, archive), a build line from `build.py`, a ledger gate and publish lines in `scripts/beta_publish.py` and `scripts/discord-post-build.sh` (TASK-3176). Nothing for a user to do.

### Documentation
- The build-ledger rule is in the release skills, `implement-next-task` and the build guide (TASK-3175); the tracking task of beta.504 is TASK-3174.
- `docs/api/MQTT.md`: the `advice_7d` MQTT topics are published only while SAT is enabled and the self-tune is on; the REST value is also there with SAT off.

## [2.0.0-beta.504] - 2026-11-29

Build in this beta: beta.504 only (previous public beta: beta.503). The firmware ran a 1 hour soak on a bench unit: restart counter constant in 58 of 58 samples, MQTT connected, no crash log, free memory flat. The bench unit used a real update and a simulation window, no real boiler.

### Changed
- SAT: for underfloor heating the cold setpoint is 22.0 C (it was 21.0 C): a request of 22 C or lower sends no heating request, as SAT 5.1.0; radiators stay at 28.2 C and the 0.5 C hysteresis is unchanged (TASK-3167). Host tests and a bench simulation window; the exact 22.0 against 22.1 border is covered by the host test only.
- SAT: new read-only 7-day advice for the heating curve, `curve_tune.advice_7d` in REST (`state`, `days_with_data`, `coeff`) and `sat/curve_tune/advice_7d/state`, `days_with_data` and `coeff` on MQTT; it never feeds the self-tune or the boiler control. A new file `/sat_advice7d.json` (about 320 bytes) is kept across a filesystem update (TASK-3163). Not checked against real days of counted hours.
- The crash-log route (`/api/v2/device/crashlog`) answers from a copy in memory (about 400 bytes) that the main loop fills at boot and after the log file changes, instead of reading the file system on the web task; this lowers the chance of the restart seen in one 24 hour capture, it does not prove it is gone (TASK-3168).
- Capture tool: it reads the crash log at the start, when the restart counter changes and at the stop, not every 30 seconds; `--crashlog-always` brings the old polling back (TASK-3169).

### Known issues
- Memory dips on a board without extra memory (TASK-3024) are still being investigated; details in the release notes.
- `GET /reboot_log.txt`, `/crashlog.log` and `/api/v2/device/coredump` still read the file system on the web task (TASK-3168 residual).
- The other known issues of beta.503 still apply.

## [2.0.0-beta.503] - 2026-11-28

Build in this beta: beta.503 only (previous public beta: beta.496; beta.497 to beta.502 were internal builds and were never published). The final build ran a 60 minute soak on a test unit: no restart, MQTT connected, no crash log, free memory flat. The 2 hour SAT simulation window ran on an earlier candidate build (beta.502) on a second test unit.

### Changed
- SAT: PWM waits up to 10 minutes for the flame before it starts the burn timer anyway (it was 3 minutes); the minimum burn after ignition stays 3 minutes (10 for a heat pump) (TASK-3155).
- SAT: the underheat exit (flow 3.0 C or more under the request for 180 seconds) counts only after the flame has burned for 3 minutes; on a cold start the exit for a PWM without off time (300 seconds) still comes first (TASK-3154).
- SAT: the switch from continuous to PWM after a held overshoot is ignored while the flame is out (TASK-3156).
- SAT: a PWM burn shorter than 3 minutes that stayed 3 C or more under the request is classed "uncertain" (class 5) and no longer makes SAT leave PWM (TASK-3160).
- SAT: a return temperature of exactly 0.0 counts as missing, so the flow-based hold and start-up apply; the wait of 5 minutes after boot with the previous setpoint stays (TASK-3152, TASK-3157).
- SAT: the heating-curve self-tune counts an hour at very low power when the room is more than 0.1 C below the target (TASK-3106). Host tests only: not run on a unit with real low-power hours.
- SAT: on purpose different from SAT 5.1.0: the live flow in the duty, the overshoot test against the request of this moment, PWM ends when heating demand stops, a plain restore after a restart, the margin as a setting (default 3.0).

### Known issues
- Memory dips on a board without extra memory (TASK-3024): 4080 bytes about 7 minutes and 624 bytes about 49 minutes after the start in the soak of beta.496, one critical state, recovered within a minute each time, no restart or crash; the same unit dipped to 2852 bytes in the soak of beta.474; cause not explained. A second unit with the same kind of board reached a lowest free memory of 524 bytes (right after a burst of settings changes; earlier 1548 and 1484 bytes) in the 2 hour simulation window of this beta, one critical state per episode, no restart, back to normal at once; still being investigated.
- A restart after reading the crash log (TASK-3168): in one 24 hour capture on an earlier beta, a restart (task watchdog) happened while the capture tool asked for the crash log; the code path is found, the same path exists in this beta, it is rare (one restart in 23 hours of polling every minute), and it will be fixed in a later beta.
- The retained state echo of the SAT settings topics is published only once SAT is not held back by its start gates; setting them over MQTT or REST still works.
- On a unit without a boiler, a retained margin topic stays stale until SAT is active.

## [2.0.0-beta.496] - 2026-11-28

Build in this beta: beta.496 only (previous public beta: beta.474; beta.475 to beta.495 were internal builds and were never published). The exact build (2.0.0-beta.496+313c4ba) ran 72 minutes on a board without a PIC and 63 minutes on a Classic with an S3 module and extra memory, without a restart, crash or watchdog and with MQTT connected in every sample; the free space of the filesystem was not measured. The release image is soaked for one hour on a test unit before it is published; the result is in the release post.

### Changed
- SAT: switching between continuous and PWM follows the original design. Every heating run starts in continuous mode; PWM starts only when the flow stays at least the switch margin above the request for 60 seconds; PWM ends after 180 seconds with the flow 3.0 C below the request (no flame-age wait), after 300 seconds without off time, when the request reaches the maximum setpoint, or when heating ends. The flame-out fail-safe, the limit of one PWM entry per flame, the 60 second start gate and the wait for the boiler's configuration reply are gone (TASK-3151).
- SAT: the setting "PWM switch margin" (`satpwmswitchmargin`) defaults to 3.0 C (it was 2.0 C) and is the only overshoot margin, also for the cycle class OVERSHOOT; a stored 1.5 or 2.0 is moved once to 3.0, a value you set yourself stays; the setting "Overshoot margin" (`satovershootmargin`), the topic `sat/overshoot_margin` and the Home Assistant entity "SAT Overshoot Margin" are removed (TASK-3151).
- SAT: hot water no longer pauses the PWM clock, a PWM start is no longer held back by a burning hot-water flame, the PWM ON time starts over when PWM ends, and a request that falls to the cold setpoint switches heating off at once, without waiting for 180 seconds of flame (TASK-3151).
- SAT, MQTT: the command `sat/control_mode` is ignored and only writes a log line; `off` still switches SAT off (TASK-3151).
- SAT: no `MM=T` while PWM runs; a gas boiler gets modulation 0 in PWM and the configured maximum in continuous mode; `MM=T` goes out only when SAT is switched off or after a restart (TASK-3143).
- SAT: the heating-failure 15 minute window restarts in a tolerance-band pause, so the warning stays silent there (TASK-3112).
- Web UI, graph: the Monitor graph and the CSV show the room temperature SAT controls on as its own series (TASK-3007).
- Web UI: settings help in Dutch, German and Greek (166 texts per language, TASK-2927); boards without a PIC hide the rows that do not apply, the LED setting says what it does, an S0 pin of -1 shows an empty field with a hint (TASK-3121).
- Update safety: `GET /api/v2/device/info` shows `partition_layout`; the update page and `ota_flash.py` refuse an image built for another flash layout, `flash_esp` refuses to write the firmware or filesystem image without a partition table, the USB update of `flash_otgw` tells the layout from the size of the first app slot, and a refused filesystem upload leaves the filesystem mounted (TASK-3128, TASK-2980).
- Capture tool: the browser capture re-attaches after a DevTools connection error, and a silent telnet or WebSocket stream is reconnected (TASK-2979, TASK-3009).
- Documentation: manual, API reference and SAT specification follow the new mode switching; a 3.3 V warning for the DI and 1-wire pads of boards with a terminal block.
- Internal: 87 changes in tests, documentation and decisions, task administration and tooling; nothing to do for users.

### Known issues
- The retained state echo of the SAT settings topics (`sat/weather_lat`, `sat/weather_lon`, `sat/zone_count` and the other static `sat/*` settings) is published only once SAT is not held back by its start gates; setting them over MQTT or REST still works.
- On a unit without a boiler, a retained margin topic stays stale until SAT is active.
- On a unit without extra memory, two web pages open at the same time plus other requests can bring the memory low for a moment.
- **Memory dips on a board without extra memory, seen again in the soak of this build** (TASK-3024). On a board without extra memory the lowest free memory fell to 4080 bytes about 7 minutes after the start and to 624 bytes about 49 minutes after the start, with one critical memory state. The unit recovered within a minute each time, with no restart and no crash; the code is the same as in the benched build. This is similar to the earlier dip described under the known issue of beta.474 (648 bytes in the beta.452 soak). The same unit showed a dip to 2852 bytes with one critical state about 42 minutes after the start in the soak of beta.474, so a later dip is not new either. The cause is not explained yet and the dips vary from start to start.

## [2.0.0-beta.474] - 2026-11-27

Build in this beta: beta.474 only (previous public beta: beta.458; beta.459 to beta.473 were internal builds and were never published). The exact build (2.0.0-beta.474+7d20639) ran 62 minutes on a Classic with an S3 module and extra memory and 60 minutes on an OT-Direct board without extra memory, without a restart or a crash; a first run on the board without extra memory, overlapped by two web page sessions of our tester, reached a critical memory state once and recovered by itself.

### Changed
- SAT: a thermostat setpoint change that equals one of the SAT presets selects that preset; this changes the thermostat path only, `sat/target` over MQTT works as before (TASK-3032). Host tests, and the MQTT steps ran on a test unit; not run with a real thermostat.
- SAT, MQTT: the weather location can be set over MQTT with `sat/weather_lat` (-90 to 90) and `sat/weather_lon` (-180 to 180); a value out of range, or not one number, is ignored. The retained state echo on the same topics has a known limit, see Known issues (TASK-3016). Host tests only; the state echo was verified on a test unit with SAT simulation on (not a real boiler): the topics appeared within seconds.
- MQTT: new retained topic `otgw-firmware/thermostat/override_refused`: "false" when the thermostat's setpoint follows a `TT=` or `TC=` override within 0.25 C, "true" when it still differs 300 seconds after the command (TASK-3033). Host tests only; not run with a real thermostat.
- SAT: new and reset installations start with 0 extra rooms (the old default 1 counted the main room); an installation that already saved the zone count keeps it, and an older settings file keeps 1. Zone topics `sat/zone/<n>/active|output|error` are published only for an extra room that has received data, `sat/zone_count` is retained (with the limit in Known issues), and `/api/v2/sat/status` has a `zones` array (TASK-3102). Host tests only.
- OTGW32: Dallas sensors start on GPIO 4 and the S0 counter on GPIO 5, the DI pin of the terminal block; an installation that still holds an old default is moved once, a pin you chose yourself is never changed; the GPIO output has no pad on this board and is hidden and refused; the S0 counter does not start on the pin that enabled 1-wire sensors use (TASK-3120). Counting S0 pulses on the DI pin is untested.
- Web UI: the page reconnects with a growing wait (5, 10, 20, 40, then 60 seconds, with jitter) and pauses after repeated short-lived connections; a Reconnect button resumes (TASK-3124). Tried in headless Chrome only. Also: help popover stays inside its card (TASK-3058), chart axis label no longer touches the axis (TASK-3052), clearer English settings help (TASK-3118), the File System table fits a 375 px screen (TASK-2926).
- Release files: the GitHub release has no loose `.ino.bin` or `.littlefs.bin` file and `SHA256SUMS` lists none; the images stay inside the `-flash.zip` (TASK-3116).
- Manual: rows for the new MQTT topics, the zone changes and the OTGW32 pins.
- Internal: 28 changes in documentation and decisions, task administration, bench test keys (beta builds only) and tooling; nothing to do for users.

### Known issues
- The retained state echo of the SAT settings topics (`sat/weather_lat`, `sat/weather_lon`, `sat/zone_count` and the other static `sat/*` settings) is published only once SAT is not held back by its start gates: the first 60 seconds after boot, a lost OpenTherm link, or a missing outside temperature. On a unit where SAT is held back, those topics stay empty; setting them over MQTT or REST still works. Same as in earlier betas.
- On a unit without extra memory, two web pages open at the same time plus other requests can bring the memory low for a moment; in our test the unit recovered by itself without a restart (one test run; the web UI reconnect backoff in this beta reduces repeated reconnects).
- The issues of beta.458 are still open: BLE scanning WiFi loss and failing filesystem updates (TASK-3126), the web interface unreachable for up to about 3 minutes after a severe low-memory event (TASK-3025, TASK-3119), repeated reconnecting on a board without extra memory (TASK-3123) and the memory dip after a start (TASK-3024). See the release notes.

## [2.0.0-beta.458] - 2026-11-27

Build in this beta: beta.458 only (previous public beta: beta.452; beta.453 to beta.457 were internal test builds and were never published). The exact build (2.0.0-beta.458+3f91762) ran 61 minutes on a Classic with an S3 module and 71 minutes on a unit without extra memory, without a restart or a crash.

### Changed
- Web UI live connections: when memory is almost out, the gateway drops the browser connections of the live log at once instead of asking each tab to close; a tab connects again by itself (about 5 seconds in the bench with the fix alone; after a forced severe low-memory event the web interface and telnet were unreachable for 54 seconds up to almost 10 minutes in our tests on internal builds, see Known issues) (TASK-3025, ADR-295). New counter `hd_ws_recovery_abort` in `GET /api/v2/device/info`.
- Fixed a crash in the live-log sending on boards without extra memory: when memory ran out the unit restarted; now that log line is dropped and counted (`hd_ws_alloc_fail` in `GET /api/v2/device/info`) (TASK-3122). A test build (a9aa6a9, never published) crashed there in a forced low-memory test.
- Web UI live connections: a new connection is refused at the handshake while memory is almost gone, so the gateway no longer builds a connection it cannot close safely; a bench build panicked in 1 of 2 runs without this (TASK-3119). Checked with scripted stand-ins for browser tabs on a test unit (3 of 3 runs without a panic on beta.455, an internal build); not proven in real browsers.
- Manual: new chapters 11 and 12 on hardware configurations; README says which release file to download (TASK-3115).
- Internal: 63 changes in documentation and decisions, task administration, bench test keys (beta builds only) and tooling; nothing to do for users.

### Known issues
- On a Classic with an S3 module, BLE scanning can cause WiFi packet loss; in our tests (one unit, one run per state) a filesystem update over WiFi failed 5 of 5 times while BLE was on and worked at the first try with BLE off. If an update fails, turn off the SAT BLE setting ("Enable BLE sensors" under Settings, Sensors), reboot the gateway and repeat the update; turn it back on afterwards. Switching it off takes effect after a reboot: in our test the scan kept running until the reboot. (TASK-3126)
- After a severe low-memory event (free memory under about 3 KB) the web interface (port 80) and telnet can be unreachable for up to about 3 minutes in our tests, once for almost 10 minutes (internal builds: 455 54 seconds to 2.6 minutes on the unit with extra memory; a test image with the early refusal on 130, 160 and 2 minutes 40 seconds; 456 55 seconds and 4 minutes 21 seconds on the unit with extra memory and 9 minutes 55 seconds on the unit without; this beta 92 seconds to 3 minutes in 3 runs, once about 6 minutes); the unit then normally recovers without a restart. The crash in the live-log sending on a board without extra memory is fixed in this beta (TASK-3122; 3 of 3 test holds without a panic on the unit without extra memory, the build without the catch restarted in 2 of 3); closing a live-log connection, or cleaning up connections, under the same low memory can still fail, and other places in the main loop that ask for memory were not checked (the sending of log lines is covered). On a board without extra memory, open web UI tabs can reconnect repeatedly under very low memory and keep the unit unreachable for several minutes; in the bench the unit recovered after the scripted tabs were stopped (bench: 3 low-memory events in 10 minutes with two reconnecting scripted stand-ins for browser tabs, driven by a test tool heavier than the web UI; real browsers not verified). Needs nearly empty memory, forced on the bench with a test key; no user report. MQTT, the OpenTherm link and SAT were not measured during these gaps. What to do: if the web UI stops answering, close other browser tabs that show the gateway and give it up to about 15 minutes to recover (15 minutes is our estimate, not a guarantee); in our tests it came back within 10 minutes. If it is still dark after 15 minutes, power-cycle the gateway and tell us. (TASK-3025, TASK-3119, TASK-3122, TASK-3123).
- Memory dip in the first minutes after a start on a unit without PSRAM (the OTGW32): in the release soak of beta.452 the lowest free memory dropped to 648 bytes about 5 minutes after the start and the unit reported a critical memory state once. It did not restart or crash and the memory recovered to about 46 KB. The same unit showed a similar dip on beta.418, so it is not new in beta.452. Open (TASK-3024).

## [2.0.0-beta.452] - 2026-11-27

Build in this beta: beta.452 only (previous public beta: beta.451). It is the build that was tested overnight on a test unit.

### Changed
- SAT: a hot-water tap late in a heating burst no longer makes the next pause longer than needed. SAT now keeps the flow temperature from just before the tap for the rest of that burst. Checked with automatic tests; not seen with a real hot-water tap or a real boiler yet (TASK-3099).
- Internal: 32 changes in documentation and decisions, the release publishing tool and task administration; nothing to do for users.

## [2.0.0-beta.451] - 2026-11-26

### Added
- MQTT: Nagle for the broker connection (TASK-2949.3, ADR-266).
- MQTT: a shared pacer for SAT topics, discovery, connect steps, override clean-up and hourly statistics (TASK-2949.6, TASK-2949.7, TASK-2949.8, TASK-2949.9, ADR-265); its minimum free block is 17408 bytes and its wait for SAT topics ends in time (TASK-3105).
- MQTT: the PIC settings topics are retained and no longer republished every 5 minutes (TASK-2949.11).
- Beta builds: runtime switches and `hd_pace_*` counters for the pacer, and the REST in-flight cap override `restcap` (TASK-2949.6, TASK-3091).

### Changed
- Home Assistant: 44 protocol-internal sensors are disabled and diagnostic, 21 SAT tuning sensors are diagnostic, for new registrations (TASK-2971.3).
- Internal: evaluate gates for the pacer, tests for the pacer with and without a prerelease build, the discovery payload diff test, release-note fragments in the backlog (TASK-2949.x).

## [2.0.0-beta.438] - 2026-11-26

### Added
- SAT: a fixed frost guard for a gateway without a thermostat: with SAT off and no thermostat on the OpenTherm bus, a room at or below 6 C (from the chosen BLE sensor or the external room temperature) gets a 30 C flow request with heating on until the room is back at 7 C. No setting; both board types; REST SAT state `frost_guard_active`. A `CS=` value you send yourself wins, the guard is released when the room temperature goes away, it does nothing in the first 60 s after boot, and with SAT on it stays off. Bench-tested on the OTGW Classic only; not tested with a thermostat on the bus, on the direct OpenTherm board or on a real boiler (TASK-3021).
- Home Assistant: the entities of a paired BLE probe carry the gateway availability and expire after 21 minutes without a value (TASK-2971.1).

### Changed
- Home Assistant: 25 OpenTherm binary sensors get device classes (running, problem, connectivity), so flame, central heating, hot water, cooling, faults and connected states show readable words; the state values stay on and off (TASK-2971.2).
- Web UI: the PIC firmware file table stays readable at 390 px (TASK-3051).
- Docs: frost guard in the SAT chapter, the SAT specification and the REST description (TASK-3021).
- Internal: comment-only change in the SAT code naming the overshoot switch margin `fPwmSwitchMargin` and the 3.0 C flame-out fail-safe (beta.437).
- Internal: release and test tooling in scripts/ changed (publishing, load test sweep, replay fixtures); none of it is part of the firmware image.

### Removed
- SAT: the setting `satzoneheadroom` is removed (TASK-3089). It had no effect: with at most 4 zones the zones ask for the highest zone output whatever its value. SAT behaviour is unchanged. The key is gone from `GET /api/v2/settings` and `POST /api/v2/settings` answers 400 "Unknown setting name" for it; an old `settings.ini` that still has the key loads without error and drops it on the next save.

## [2.0.0-beta.432] - 2026-11-25

### Changed
- Web UI: contrast of the SIMULATION badges, titles, hints, placeholders, toast and connection badge reaches 4.5:1, a skipped heading level is fixed, the rail focus ring sits inside its item, and the wizard uses defined colour tokens (TASK-2997).
- Web UI: the help text of the SAT room source setting is 287 characters instead of 304.
- Docs: README Quick Start steps 1, 3 and 4 for a first-time owner (TASK-3044); SAT chapters of the manual in plain words (TASK-3055); `sat/room_source` in the SAT command tables; how a cold start leaves PWM (TASK-3053).
- SAT: the one PWM ON clock per flame was bench-tested on the SAT simulator and ADR-296 is Accepted (TASK-3039).
- SAT: the central heating enable decision has no default for the tolerance band flag, so a caller that omits it does not compile (TASK-3054).
- Internal: bound on the BLE pin notice text (TASK-3056); duplicate backlog task ids renumbered and a pre-commit check against new ones (TASK-3042).

## [2.0.0-beta.428] - 2026-11-25

### Changed
- SAT: PID values are rounded like thermo-nova: kp, ki and kd to 6 decimals, the PID output and the Summer Simmer index to 1 decimal, ties like Python (TASK-3050).
- SAT: the Kd factor is 0.04 instead of 0.05, so Kd = 336 x Kp (TASK-3041).
- SAT: PWM switches to continuous only when the flow stays 3.0 C under the request for 180 s after 180 s of flame; at the maximum setpoint it still ends after the 60 s start gate (TASK-3008, ADR-236, ADR-297).
- SAT: one PWM ON clock per flame: a switch to continuous freezes it, a PWM re-entry resumes it, the minimum burn counts from the real flame-on (TASK-3039, ADR-296).
- Web UI: the room temperature labels and graph series say whose room temperature they show while SAT is on (TASK-3035).
- Web UI: SAT page and Home polish: no repeated pause message, chart note off the axis, no modulation or PID history while SAT is paused, badge accessible name (TASK-3012).
- Web UI: edge fades on the scroll strips at 390 px, one-line Settings rail items, Network reboot dot (TASK-2960).

### Fixed
- SAT: the No-ignition diagnostic no longer counts a tolerance-band pause as heating asked for (TASK-3034).
- Capture tool: a failing output folder (for example a network share) no longer loses a long capture. A write error reopens the stream, unwritable lines are kept in memory (8 MiB) and saved to a local fallback folder, a write that hangs is given up after 10 s, a stream that stays silent for 10 minutes is reported (`--stream-silent-minutes`), the tool asks the computer not to sleep, short-run MQTT lines are converted to `csv/mqtt.csv`, and `summary.txt` has a STREAM INTEGRITY block with the lines received, saved, in memory, in fallback and lost (TASK-3006).

## [2.0.0-beta.418] - 2026-11-22

### Added
- MQTT: two retained topics with the OpenTherm support table that `GET /api/v2/otgw/ot-support` shows, in the format of `boiler/unsupported_msgids` (`<id>R` per read MsgID, then `<id>W` per write MsgID): `otgw-firmware/boiler/supported_msgids` (the MsgIDs the boiler acknowledged) and `otgw-firmware/thermostat/sent_msgids` (the MsgIDs the thermostat sent). Published at connect and within a minute of a change; an empty list is not published (TASK-3000, beta.411).
- SAT: new setting "Primary room source" (`SATroomsource`: auto, thermostat, external, ble, areas; default auto = the previous order: pinned BLE, averaged room sensors, external MQTT sensor, thermostat). An explicit value puts that source first; a stale primary falls back along the auto order, then to the heating curve only. REST, web UI, MQTT `set/<node>/sat/room_source` and retained `sat/room_source` (TASK-3011, ADR-293, beta.416).
- SAT: retained MQTT topic `sat/room_temp_source` (ble, areas, external, thermostat, simulation, estimate, none), status field `room_temp_source` and Home Assistant diagnostic sensor `SAT_Room_Temp_Source` (TASK-3015, beta.416).
- Diagnostics: `device/info` lists the live-log (/ws) clients with status, queue length and ages, plus `hd_ws_disconnects`; discarded live-log messages count in `ws_drops` (TASK-3017, beta.417/418).

### Changed
- SAT: a Bluetooth room sensor feeds SAT only when it is pinned by the user; the no-pin path and the auto-select of the only fresh sensor are removed, and BLE sensor-to-sensor failover is off by default (only to an area-assigned sensor). A one-time migration keeps a stored pin and shows a "confirm or change" notice (TASK-3011, ADR-293, beta.416).
- Web UI: the SAT page shows one status per state, with paused, waiting and stopped markers and an "Off" burner-cycle text (TASK-2957, beta.412).
- Web UI: clearer copy and empty/error states: the Home page shows live data before the first health answer, simulation dialog errors, shorter setting hints, chart notes, the weather link without HTTPS (TASK-2959, beta.413/414).
- Web UI: SAT settings show "Averaged room sensors" and "Zones" as two groups, sensors numbered 1-4; setting keys, MQTT and REST unchanged (TASK-3014, beta.415).

### Fixed
- Web UI live log: a browser connection that received nothing could stay open for hours. Every /ws connection now gets a 70 s receive timeout and the ADR-189/ADR-216 send cap and ack-timeout abort, and the web UI reconnects after 90 s of silence (about 150 s in a background tab) (TASK-3017, beta.417/418).

## [2.0.0-beta.410] - 2026-11-21

### Changed
- SAT: the PWM duty cycle, (requested setpoint - base) / (flow - base), uses the live flow temperature during the PWM ON phase instead of a boiler temperature held from 180 s after ignition; only the first 30 s after ignition use the smoothed flow (EMA 0.3/0.7), including the tick 30 s after ignition with 1 s slack for tick jitter. In the PWM OFF phase the flow of the last ON tick is frozen and the duty is recomputed with the current request, so a cooling flow does not shorten the pause. MM=T (full modulation) is sent only when the raw duty is above 1.03, no longer as soon as the duty reaches the top range. Reverses the entry-64 choice to keep thermo-nova's held temperature, with Robert's OK (Sergeant D's entries 436 to 447; TASK-2993, TASK-2992, beta.410).
- Web UI: contrast tokens per context in light and dark theme (accent, active main-nav item, text on accent fills, warning text, SAT pill, "SAT -> boiler" tag), with a contrast regression test over every visible text (TASK-2956, beta.408); the wizard buttons and the injected-values chip pass contrast again, with a gate on inline accent styles (TASK-2998, beta.409).
- Capture and flash tools: `capture-mqtt-debug.bat` and `flash_otgw.bat` keep their window open after a double-click ("Press any key to close this window.", exit code kept); the interactive capture asks how long to record (until Q, 24 h, 3 days), saved as the next default (TASK-2965).

### Fixed
- SAT: the switching between continuous and PWM within one burn that came from the held boiler temperature: during warm-up the duty hit the top range and asked for full modulation while the flow was already above the request (indigo_light, 19 November; TASK-2993, beta.410).
- Web UI: after Enter or Space on a Settings rail button the keyboard focus stays on that button instead of falling back to the page body (TASK-2991, beta.407).

## [2.0.0-beta.405] - 2026-11-21

### Changed
- Web UI: with SAT on, the Home room temperature readouts show the room temperature SAT regulates on (sat/status room_temp); the thermostat's MsgID 24 goes in a tooltip, only when the thermostat reports one (TASK-2946, beta.402 and beta.403).
- Web UI: the About screen at the end of Settings is three cards, Makers, Credits and Community, in the settings row type, with a link to CONTRIBUTORS.md (TASK-2948, beta.403).
- Web UI: accessibility structure: a skip link, one h1, labelled main and Settings navigation, a hidden heading per page, aria-current on the active page, SAT view, Monitor tab and Advanced tab (also on first load), the SAT switch named "SAT", one disabled look, one focus ring (also inside the scrolling page switcher), Settings rail items as buttons (TASK-2958, beta.404; TASK-2982, beta.405).

## [2.0.0-beta.401] - 2026-11-20

### Changed
- Web UI: the one-time question whether to check GitHub for new versions (ADR-262) is a header chip "Check for new versions?" instead of a modal that opened over the current page about 30 s after page load; the explanation and No / "Yes, check" open in a popover only on a click, closing it is "not now", and the answers still write `updatecheck` then `updatecheckasked` (TASK-2918, beta.393).
- Web UI: in the Monitor graph legend, dashed series (control setpoint, thermostat setpoint, SAT target) get a dashed swatch, on screen and in the PNG export (TASK-2037, beta.396).
- Web UI: the Settings SAT category names SAT the Smart Autotune Thermostat, like the SAT page and the manual (EN, NL, DE, EL) (TASK-2928, beta.399).
- WiFi: the fallback access point is part of stable builds too (boot fallback, runtime fallback after 2 failed attempts, not with wifinoportal or a starved heap); log lines lose the BETA prefix (TASK-2931, beta.401; Robert's decision).
- Capture tool: a sleep of the capture computer is recorded as a capture-host gap in gaps.log (TASK-2922).
- OLED: the device page no longer prints the bare _VERSION_PRERELEASE token in a stable build (TASK-2932, beta.400).

### Fixed
- Web UI: the "New version available" notice (beta.387) was never visible on a phone or in a window 480 px wide or less, because it sat in the header group that is hidden at that width; the notice and the new chip now sit right after that group (TASK-2918, beta.393).
- WiFi (beta builds only): the beta's own WiFi access point fallback is no longer started while memory is critically low (free memory under 8 KB or the largest free block under 4 KB), because starting it then crashed the gateway; the gateway logs the skip, keeps retrying the saved network and restarts after 10 failed attempts, as a stable build does. Stable builds have no such fallback (TASK-2923, beta.394).

### Diagnostics (prerelease builds only)
- The telnet heap-hold test hook keeps the memory starved for the whole hold (topped up every 5 s, floor checked every loop pass) and prints its summary at the release and three more times one minute apart; not in stable builds, no effect unless a developer starts it (TASK-2026, beta.394).

## [2.0.0-beta.392] - 2026-11-19

### Changed
- SAT: during one flame SAT enters PWM at most once and stays continuous until the flame goes out; the only way back to PWM is the fail-safe, now flow - request >= 3.0 C for 30 s (was 3.5 C); one counted PWM start per flame (TASK-2913, beta.391; entries 428, 429, 430).
- SAT: PID derivative gain factor 0.05 instead of 0.063 (TASK-2043, beta.386; entries 425, 427).
- Web UI: SAT is no longer called experimental; it stays opt-in, off by default, with the wizard confirmation (TASK-2909, beta.390).
- Web UI: optional "new version available" notice from the GitHub releases API, checked in the browser, off until the user agrees, 6 h cache, no cookies or referrer; the gateway makes no outbound request (TASK-2023, beta.387, ADR-262).
- WiFi: a link probe that cannot run for lack of memory counts as dead when the largest free block is under 4 KB (TASK-2026, beta.383, ADR-258); the dead-link streak is kept across a re-association while the heap is starved, with a log line (TASK-2026, beta.385/388, ADR-261; host-proven only).

### Fixed
- REST: the busy-503 path closes the connection on a starved heap instead of building a response, which could crash the gateway when two requests arrived at once (TASK-2910, beta.389).
- Web UI: a connection reset on the overrides poll keeps the injected-override badge, like a busy 503 (TASK-2914, beta.392).
- Capture tool: the flash zip packs the scripts/ modules otgw_capture.py imports (sat_log_to_csv.py), so the telnet.log CSV conversion works again (TASK-2917).

## [2.0.0-beta.382] - 2026-11-19

### Changed
- BLE: on boards without PSRAM BLE can no longer be switched on; a stored "on" is cleared at the first start, the switch is greyed out ("BLE needs PSRAM"), REST answers 409 and MQTT refuses it (TASK-2025, beta.375, ADR-257).
- SAT: when the room leaves the 0.1 C band the PID integral is halved once and held instead of reset to 0, for the main and the zone PIDs (TASK-1890, beta.376; entries 333, 414).
- SAT: no continuous to PWM switch while the tolerance band pauses heating; both switch rules only run while heating is allowed (TASK-1887, beta.377; entries 410, 417).
- Web UI: the Monitor graph, its 24 h history and the CSV show the SAT target as its own series while SAT is enabled; the capture tool writes it (TASK-2018, beta.378, ADR-256).
- SAT: the heating curve self-tune decides every counted hour on a 12-counted-hour window with a 0.05 step (TASK-1889, beta.379, ADR-260; entries 423, 424). BREAKING: MQTT `sat/curve_tune/window_hours` replaces `sat/curve_tune/days` and `sat/curve_tune/clean_hours_today`; REST `curve_tune.window_hours` and `window_hours_needed` replace `days`, `days_needed`, `clean_hours_today`, `clean_hours_needed` and `hours_today`; saved tuner progress of an older build is dropped once.
- Web UI: the SAT hand-back hints read "SAT paused: ..." (EN, NL, DE, EL) (TASK-2036, beta.382).

### Fixed
- SAT: the weather is fetched before the boiler's or Home Assistant's outside temperature turns one hour old, so the sources no longer go stale together and SAT no longer hands the boiler back mid-burn (TASK-2039, beta.380).
- SAT: an `OT=` outside temperature answered by the PIC with its own A frames now counts as a fresh outside source (TASK-2040, beta.381; entries 330, 331).

## [2.0.0-beta.374] - 2026-11-18

### Changed
- SAT: continuous to PWM only when flow - request stays >= `satpwmswitchmargin` (default 2.0 C, a stored old default 1.5 migrates once) for 60 s, was 1.5 C / 30 s; the 3.5 C / 30 s fail-safe is unchanged (TASK-2005, Sergeant D entry 407, ADR-254 Proposed).
- Home Assistant: the SAT Simulation switch is unavailable while a real boiler answers (HA 2021.2+) (TASK-2014, ADR-255).
- SAT web UI: the weather card uses `sat/sun_elevation` while a value younger than 1 hour is published and then asks for no location (TASK-2015).
- OT-Direct: command errors read like the PIC's (`CH: BV`); MsgID 99 skip for `MH=`/`MW=`/`M2=`/`HW=P` and `SR=` blacklist like the PIC (TASK-1804).

### Fixed
- SAT: the thermal drop learning runs only while SAT controls the boiler; reset `SATthermalcoeff` after long runs without a boiler (TASK-2010).
- SAT: a settings re-read keeps the active preset; the capture tool no longer sends `q` at start or after a reconnect (TASK-2013).
- MQTT: a gateway-override topic (`<label>/override`) that was retained before a reboot is now cleared within a few seconds after the gateway connects to the broker, so Home Assistant no longer keeps showing an override that ended. An override that is still active is published again within a minute (TASK-1991).
- SAT state files: a save that arrives while a filesystem update starts is no longer lost, and nothing is written while the filesystem is being replaced. A state file that does not fit is refused with a telnet line instead of being cut, and the write queue uses less memory (TASK-2007).
- Main loop: the minute LittleFS checks run on the file-writer task, not the loop task (TASK-1995 Step B).
- Health check: no periodic flash write; an unwritable filesystem shows DEGRADED after the next SAT state-file write, only while SAT is on (TASK-2020).
- Capture tool: runs on Python 3.9 (macOS built-in) again (TASK-2016); a 503 for absent hardware counts as not on this board (TASK-2012).

### Added
- Diagnostics: telnet `[fs-slow]` (TASK-1995 Step A) and `[HEAP] sat-takeover-probe` (TASK-2019), no change in behaviour.

## [2.0.0-beta.360] - 2026-11-17

### Changed
- SAT: the tolerance band restarts heating as soon as the room is below the target + 0.1 C (was target - 0.1 C), after at least 10 minutes with CH off, counted from the moment the band turns CH off; a band decision while CH was already off starts no pause, and a lost room temperature ends the pause (Sergeant D entries 401-403; entries 405, 406; ADR-253; TASK-1887).
- SAT: PWM ON phases that start during a band pause no longer count toward the hourly start limit, and the narration names the value that decided a band stop or restart (Sergeant D entry 398; entry 400; TASK-1887).
### Fixed
- SAT: the SAT state files are written by a background writer task instead of on the main loop, so a slow flash write no longer stalls the control loop (TASK-1989).
- The hourly `otgw-firmware/stats/*` MQTT topics go out one at a time, at least 100 ms apart, instead of 26 at once. On a board without PSRAM the free heap fell by about 55 KB inside that burst, every hour on the hour. The topics and their values are unchanged (TASK-2004).
- OT-Direct master mode (no thermostat): the room setpoint now reaches the boiler. `BS=` writes MsgID 16 itself, and after `TT=0` the `BS=` or MQTT room setpoint is written again at once, so the boiler no longer keeps the old TT value. A running TT/TC override is not overwritten by them (TASK-1751).
- OT-Direct: Home Assistant (pyotgw) no longer fails to connect to port 25238 right after a reboot on a board without a thermostat. The one-time 'Thermostat disconnected' line at boot is no longer sent to port 25238, where it landed in the middle of the connect handshake; a real loss or return of the thermostat is still reported there (TASK-1999).

### Added
- Diagnostic recording: the recording status (`/api/v2/diag/recording/status`) reports what one record costs: `append_count`, `append_max_us` and `append_avg_us` of the current recording (TASK-1665).

## [2.0.0-beta.351] - 2026-11-16

### Changed
- SAT: every heating start runs in PWM first, with the first phase ON, also when SAT is set to manual continuous. SAT chooses PWM or continuous only after the flame has burned for 60 s; during those 60 s no switch to continuous happens (Sergeant D entries 385, 387, 389, 391, 394; TASK-1942).
- SAT: a tolerance band around the room target. At target + 0.1 C SAT sends CH off while PWM keeps its ON/OFF rhythm; a continuous burn still runs at least 180 s first. With zones, eco lets the main room decide and comfort keeps heating while any room is more than 0.1 C below its target (Sergeant D entries 376, 378, 384; TASK-1887).
- SAT: continuous switches to PWM when the flow stays at or above the request + 1.5 C for 30 s. The margin is a new setting, "PWM switch margin" (`satpwmswitchmargin`, 0.5 to 5.0 C, default 1.5), separate from the overshoot margin; the 3.5 C / 30 s fail-safe stays (Sergeant D entries 327, 379; ADR-249; TASK-1888).
- SAT: the boiler's slave configuration (MsgID 3) no longer stops PWM. A boiler that reports "master low-off not allowed" (MsgID 3 bit 4, for example a Viessmann Vitodens 100-W) and a gateway that has not seen a MsgID 3 reply yet can both use PWM again, as Sergeant D decided (entries 392 and 393). The bit is still shown in the SAT status (TASK-2000).
- SAT: after a reboot SAT sends no command at all for the first 60 seconds (no hand-back, no setpoint), as Sergeant D asked (entry 388). After that it steers on the heating curve only until the first room temperature arrives. REST `sat/status` has a new field `pid_curve_only`, and the web UI marks the I term as not applied during that time (TASK-1866, TASK-1874).
- SAT: during a PWM ON phase the modulation suppression setpoint follows the latest boiler flow temperature again, as thermo-nova does. The 2 minute flow average (introduced in beta.330, public in beta.339) is removed: Sergeant D confirmed that no average is needed, because the 180 s flame-on rule already covers the light-off (entry 383, TASK-1990).
### Fixed
- OT-Direct: `SR=` rewrites the boiler's answer for that Data-ID to the thermostat, as the PIC does, instead of answering the thermostat locally (TASK-1804 A6).
- PIC: after a boot the PIC settings panel fills within about a minute again. The settings readout no longer waits 4 to 5 minutes for the MQTT discovery run to finish; it now sends its next query right after a discovery step instead of waiting for the next 3-second tick, and stays at least 3 seconds between queries (TASK-1971).
- Diagnostic recording: on a board with PSRAM, Stop no longer throws the recording away. It stays in memory and downloads in full until the next Start; the status keeps `has_data` true. Boards without PSRAM still free the ring on Stop, as the web UI warns (TASK-1960).
### Added
- REST: `/api/v2/device/info` reports `appelfsha256`, the full ELF sha256 of the running firmware, and the core-dump download carries it as `X-Running-App-Sha256`; the capture tool uses it to say whether a stored core dump belongs to the running build (TASK-1983).
- SAT: two diagnostic events that change nothing in what SAT sends. *No ignition*: CH asked (a PWM ON phase, or a setpoint above the cold cutoff) for 180 s with the flow below the setpoint and no flame. *Heating failure*: SAT at its maximum (setpoint or PWM duty) for 15 min and the room rose less than 0.5 °C; a slow house can show it on a cold morning. Both show as a warning on the SAT page, in REST `sat/status` (`no_ignition`, `heating_failure`, counters, the last window's room start and end), on MQTT `sat/no_ignition` and `sat/heating_failure` with Home Assistant problem sensors, and as a telnet `SATEVENT` line with the numbers (Robert, DM 1570699094622470167; TASK-1882).

## [2.0.0-beta.339] - 2026-11-16

### Changed
- SAT: during a PWM ON phase the modulation suppression setpoint is now the average boiler flow temperature of the last 2 minutes minus the suppression offset, instead of the latest flow reading. Only readings taken with the flame on, since the current ignition and outside hot water count, so standing water read before the burner lit does not enter it. In the first 2 minutes after the ignition, while the window fills, the setpoint follows the latest flow, so it keeps up with a rising flow (entries 151, 336); SAT simulation also uses the latest flow. The start-up flood and the continuous mode keep the latest flow. This follows Sergeant D's answer (entry 364) and deliberately differs from thermo-nova, which takes the latest flow (TASK-1990).
- OT-Direct master mode: a thermostat on the thermostat port that writes a value (any Data-ID except 1, 16 and 24, and 8/14 while SAT owns the setpoint) now has that write sent to the boiler in the next free master slot, and gets the boiler's own answer back (WRITE-ACK, Data-Invalid or Unknown-DataID) instead of a local acknowledgement. Reads stay answered from the boiler cache. The thermostat interface is on by default in master mode (Robert, DM 1571427398485024889; ADR-241, ADR-243; TASK-1812).
- Home Assistant: the thermostat card follows SAT while SAT is on (TASK-1979, ADR-248). Its target temperature sets SAT's target, it shows SAT's target and the room temperature SAT regulates on, and it offers the SAT presets (comfort, eco, away, sleep, activity, home). With SAT off it works as before (`TT=`, thermostat setpoint and room temperature). The entity and its id stay the same; the lowest target on the card is now 5 C. New MQTT topics: `sat/climate_target` (command and state) and `sat/climate_current`.
- OT-Direct: the OpenTherm library is pinned to a fork that carries its own fix for the boiler line falling silent without a valid boiler answer (submitted upstream as Phunkafizer/opentherm_library#1); the gateway's own workaround is gone. The fork also brings four newer upstream library changes, among them one that changes how the boiler line is read: the idle-level detection (the line level the gateway takes as idle after 5 ms of a non-idle line) now also runs without Smart Power. `/api/v2/device/info` no longer reports `otdlinestalefixes` and `otdlinetxrestarts`; `otdrequestactive` and `otdcmdringdropped` stay (TASK-1980).
- SAT: a 60 minute heating-curve self-tune hour counts when at least 90 % of its expected ticks are clean (108 of 120 at 30 s; a gap counts against the hour). Ticks left out for hot water, sun or other per-tick reasons only lower that share and stay out of the hour's mean and phase sums, instead of dropping the whole hour. On five of gruijter's runs this counts 10 hours instead of 8, with the same votes (Sergeant D entries 340 and 343; ADR-234 Proposed; TASK-1932).
- Capture tool: it records only this gateway's own MQTT topics and its Home Assistant discovery configs, instead of everything on the broker; `--mqtt-all-topics` records everything, with a warning on the console and in the summary (TASK-1988).
- Capture tool: `summary.txt` and the crash log are in every upload; an upload over 24 MB is packed as `.tar.xz`, and when that is still too big the essentials go first and the rest into `-upload-part2.tar.xz` (TASK-1986).
- Capture tool: a downloaded core dump is labelled latest, old or unknown against the newest crash in the reboot log, and the summary says so; the graph CSV matches the web UI export again (TASK-1972).

### Fixed
- OT-Direct: after the SAT simulation (or the OTGW simulation) is turned off, no command that was queued while it ran reaches the real boiler any more, and a cleared value (`CS=0`, `SW=0`, `MM=T`, `TT=0`) no longer goes out afterwards when its old write was still waiting in the queue. Before, the boiler could get a stale control setpoint (61.3 on the bench) right after the simulation ended (TASK-1992).
- SAT: the pressure-drop alarm no longer fires after a normal pump stop. Pressure readings taken in the 600 s after the CH mode changes are no longer used for the drop rate; the pump-stop step used to fall inside that window and read as a fast drop. After such a change the drop rate waits until the fresh readings span 600 s, so a single step cannot read as a fast drop either (Robert, entry 372). A real pressure loss right after a CH mode change is seen about 10 minutes later than before (TASK-1867, Sergeant D entry 362).
- SAT: when the boiler flow temperature went stale during a PWM ON phase, the 3-second suppression refresh sent the minimum control setpoint (`CS=10`) while heating stayed on, until the next control tick. It now leaves the setpoint as it is without a flow temperature, as thermo-nova does (TASK-1412.18.1).
- MQTT: the retained `<label>/override` topic (for example `TSet/override`) is removed from the broker when the override ends, so Home Assistant no longer keeps showing an old override value. The gateway counts an override as ended when no override frame came for 10 minutes (ADR-118), so the topic goes away up to about 11 minutes after the last one (TASK-1985).
- OT-Direct: when the command queue is full, `MH=`, `MW=`, `M2=`, `RR=`, `RS=` and `PM=` no longer answer as if the command was sent; they get no answer and count as dropped, as `CS=` and `SW=` already did (TASK-1804).
- OT-Direct: when the boiler answers the gateway's control setpoint (`CS=`, MsgID 1) or DHW setpoint (`SW=`, MsgID 56) with Data-Invalid or Unknown-DataID, the gateway drops that value, as the PIC does: for `CS=` the thermostat's own setpoint goes to the boiler again, for `SW=` the stored value is cleared too. SAT sends `CS=`/`SW=` again on its next send. `SH=` is unchanged (TASK-1804).
- OT-Direct: once a minute the flow temperature (MsgID 25) was read up to about 19 s apart instead of every 10 s, because the 10 s reads waited behind the 60 s slow-poll burst (since beta.307). The faster reads now go first; a `PM=25` goes out within about one second also during the burst. The OTGW Classic (PIC) was not affected (TASK-1981).
- OT-Direct now answers more commands as the PIC does (TASK-1804): a too short command or one without `=` gets `SE`; `PR=` with more than one letter is `SE`, an unknown letter `BV` (was no answer), `PR=E` answers `E=-` (no external sensor), `PR=F` stays `BV`; after `GW=R` the PIC's greeting line goes to port 25238; `MH=`, `MW=`, `M2=` read their value like the PIC; `VS=` above 100 is refused instead of capped and `MI=` rounds to 5 ms like the PIC; the thermostat's MsgID 16 is always acknowledged; a `TT=`/`TC=` override is cleared when the thermostat is lost; `SR=` on a thermostat write answers WRITE-ACK; a Data-Invalid answer resets the unsupported-ID count; a new boiler fault reads the fault code (MsgID 5) at once.
- The `Error 01` counter of the PIC (MQTT, web UI) now counts: the matcher looked for a CR/LF that the serial reader had already removed (TASK-1804).
- OTA: an image that fails its first boot goes back to the safeboot updater at once. With one OTA slot the second boot record still pointed at the same image, so a failing image was started a second time; the gateway now removes that stale record right after the filesystem mounts (TASK-1919).
- Filesystem update: the RTC snapshot keeps the reboot log's newest whole lines that fit, instead of the whole log or nothing, so a crash during the write no longer loses the log next to a large `settings.ini`; the keep-list caps come from one source (ADR-246; TASK-1931).

## [2.0.0-beta.323] - 2026-11-15

### Added
- Monitor > Graph: on a board with PSRAM the gateway keeps 7 days of graph history instead of 24 h (about 70 KB of PSRAM, still RAM only), and the graph gets a 7 days window. `GET /api/v2/graph/history` serves 24 h by default as before; `?hours=N` (1 to 168) asks for another window, and a window of more than 1008 slots is thinned (7 days: 10 minute slots, the newest value per slot, flame/DHW/CH set when any part of the slot had them). The chip shows only on boards with PSRAM. The CSV export covers the window shown (TASK-1963, ADR-245).
- Monitor > Graph and its CSV export: a DHW temperature line (MsgID 26) from the moment the page opens; the device history does not hold it, so after a reload the earlier part of the window has no DHW line (TASK-1776).
- Capture tool: `capture-mqtt-debug` also saves the device state (read-only diagnostic REST routes and state files at start and stop, hourly in a long run, secrets redacted, `settings.ini` excluded), the graph history (24 h, plus 7 days where the firmware answers `?hours=168`) as JSON and CSV, and a diagnostic recording the device holds, all into the upload zip; GETs only, one request at a time; `--skip-device-state`, `--skip-graph-history`, `--skip-diag-recording` (TASK-1964).
- REST: `otgw/messages` and `otgw/label` add a `source` field (none, boiler, gateway, thermostat, summary, replay): where the served value came from (TASK-1965).

### Changed
- A freshly flashed unit now starts with the normal defaults (MQTT on, new topic names, setup wizard) instead of looking like a 1.x upgrade: the filesystem image no longer contains a default `settings.ini`, so the first boot writes the firmware's own defaults. A filesystem update still puts your own settings back (TASK-1920).
- Firmware size: the settings help texts and the built-in test replay are stored compressed in the firmware (about 22 KB less flash). The help is sent to the browser compressed; the replay is unpacked in memory only while a built-in test replay runs (ADR-247, TASK-1955).
- OT-Direct: `OH=` (copy the MsgID 100 override flags into the high byte) is on by default, like the PIC. Every OT-Direct board switches to `OH=1` once at its first boot on this version, whatever it had stored (since beta.203 every settings save stored `OH=0` without anyone choosing it); a marker in `settings.ini` (`OTDohpicdefault`) makes sure it happens once, so an `OH=0` sent afterwards stays. A thermostat that reads MsgID 100 during a `TT=`/`TC=` override then sees the flags in both bytes (Robert, DM 1571441135526875227; TASK-1961).
- OT-Direct: during a `TT=` override the thermostat's MsgID 100 read is answered with the PIC's flags `0x03` (manual and program change; was `0x02`), `TC=` stays `0x01`, and with `OH=1` the flags are copied into the high byte. In master mode the MsgID 100 write to the boiler carries the same value (Robert, DM 1571426506259963986; TASK-1750).
- OT-Direct master mode: `TT=0` (or a release of the override) puts a `BS=` or MQTT `room_setpoint` value back on MsgID 16 instead of clearing it, as the PIC's `TT=0` never touches `BS=` (Robert, DM 1571426506259963986; TASK-1751).
- REST: a control command that SAT refuses answers 409 "Command refused: SAT is in control of the boiler" instead of 503 "queue full"; 503 stays for a full queue (TASK-1970).

### Removed
- **BREAKING (REST, OT-Direct):** the setback fields that no longer do anything are gone: `setback_active` (device info `otdirect_status`, the flat `state.otd.setback_active` and `otdsetback` fields), `setback_timeout` (`otdirect_settings`, `settings.otd.setback_timeout`) and the `otdsetbacktimeout` setting with its web UI rows. Since TASK-1806 there is no setback, and since TASK-1802 a thermostat counts as lost after a fixed 3 s. An old `settings.ini` with `OTDsetbacktimeout` still loads; the key is ignored and dropped at the next save. `SB=` and `FS=` stay: they are PIC commands, stored and answered like the PIC (`PR=S` unchanged), with no effect on OT-Direct (TASK-1950).

### Fixed
- OT-Direct: the scheduler waits the OpenTherm master wait time of 100 ms after the end of a conversation before its next own frame; after a late boiler answer the next frame used to follow at once (spec v4.2 :1100; TASK-1954).
- OT-Direct gateway mode: a lost thermostat counts as lost after about 3 s instead of 30 s, so the boiler gets the gateway's own frames within the spec's 5 s (Robert, DM 1571431149795024929; TASK-1802).
- OT-Direct: the boiler line no longer falls silent for 36 minutes when the boiler has given no valid answer for 36 minutes (no boiler connected, boiler off). A timer wrap in the OpenTherm library kept the line "busy": no frames went out and commands from the web UI and REST were queued but not run (503 "queue full"). The gateway now keeps that timer current and restarts the line if a transmit stalls; `/api/v2/device/info` reports `otdrequestactive`, `otdlinestalefixes`, `otdlinetxrestarts` and `otdcmdringdropped` (TASK-1966).
- OT-Direct `SC=`: a time or day the PIC refuses is refused the same way (hours above 23 or minutes above 59 `OR`, a missing `:` or `/` or extra characters `SE`, a day outside 1-7 `BV`) instead of being stored with the bits masked; `SC=12:30` without a day is no longer accepted (TASK-1908).
- SAT: when a simulation run ends, the real PID state and heating-curve data are reloaded from the filesystem, so SAT does not go on with the values learned on the simulated room (TASK-1952).
- OT-Direct gateway mode: `OT=`, `SW=` and `SH=` reach the boiler also when the thermostat leaves no free slot, as the PIC: with an `OT=` value set every thermostat read of MsgID 27 goes to the boiler as a write of that value and the thermostat reads the value back; after `SW=`/`SH=` the thermostat's next read of MsgID 56/57 is turned into one write, when the boiler's MsgID 6 allows it (TASK-1803).
- OT-Direct gateway mode handles the thermostat's own MsgID 99 as the PIC: while an `MW=`/`MH=`/`M2=` or `HW=P` write is pending, a thermostat read of MsgID 99 goes to the boiler as that write; a thermostat write of MsgID 99 sets the stored operating modes (its push bit starts a push); while the gateway runs a push itself, the boiler's MsgID 99 answer to the thermostat carries the push bit (TASK-1906).
- OT-Direct `PM=`: takes Data-IDs 0-255 (was BV above 127, and above 255 wrapped around) and, as the PIC, reads a whole TSP or fault-history table after its size (10, 12, 88, 90, 105, 107) and every character of a string (93, 94, 95); before, only the first read went out (TASK-1847).
- OT-Direct: a command without a value (`CS=`, `TT=`, `SW=` ...) answers `SE` like the PIC, and `OT=`, `MM=` and `CL=` without a value clear like the PIC (`XX: -`); they used to get no answer at all. Other commands without a value stay unanswered (TASK-1957).
- Web UI: the cooling level Clear sends `CL=-`; it sent `CL=0`, which holds a level of 0 (TASK-1958).
- Web UI: the PIC panel shows a pending (`t`/`c`) or a clearing (`n`) setpoint override as text instead of the raw value such as `t20.50` (TASK-1939).
- REST: `GET /api/v2/sat/weather/needs-setup` gives its own answer; the route never matched and returned the full weather status (TASK-1969).
- PIC: during a SAT simulation the `PR=` report commands reach the PIC again, so the PIC settings fill (ADR-244; TASK-1943).
- Web server: a connection without payload that is not established no longer counts towards the connection cap, so a page load no longer gets 503 answers (TASK-1947).
- OT-Direct: `PR=M` accepts the mode letters S, L and P (TASK-1951).

## [2.0.0-beta.294] - 2026-11-15

### Added
- PIC Classic: the temperature sensor wired to the PIC can reach MQTT and Home Assistant, as on the 1.x line (1.x TASK-1147). A new setting, PIC temperature sensor (off by default, `PICtempsensor` in `settings.ini`, `pictempsensor` in the REST settings), makes the gateway read it with `PR=E` every 3 minutes and publish it to `otgw-pic/temperature_reading`, with a Home Assistant temperature sensor PIC_Temperature_Reading on the Sensors device. The entity is announced on the first valid reading only; a PIC without a sensor answers `-`, and then nothing is published. While the return water readout of TASK-1314 runs (sensor function `R`) its once-a-minute `PR=E` serves both, so no second poll is sent. OT-Direct boards read no PIC and never send it (Robert, 2026-11-14; TASK-1940).
- Monitor > Graph: the dashed live-connection marks get a legend line and a tooltip that say they are the live connection dropping or coming back, not a restart; a real restart of the gateway (its boot counter went up, read from device/info when the live connection returns) is drawn as a solid amber "gateway restarted" mark (TASK-1914).
- `/api/v2/device/info` reports the IPC task stack low points taken after hardware detection (TASK-1870.1).
- Tools: `build.py` writes its own build log, child tools included, to `build/logs/build-<time>.log` and copies it to `build/logs/latest.log` (TASK-1894).

### Changed
- OT-Direct: `PR=` reports use the PIC 6.8 text. `PR=P` reports the real Smart Power level towards the thermostat (`Low power`, `Medium power`, `High power`); `PR=R` reports the `FT=` model (`D` by default); `PR=C` is `240 MHz`, `PR=B` the build time as `HH:MM DD-MM-YYYY`, and the `PR=L` default is `FXOMPC` (Robert, DM 1571191256833331375). `PR=O` covers only the `TT=`/`TC=` room setpoint override, with the lowercase `t`/`c` until the thermostat accepts it and `n` while a clear is pending. An active `CS=` (also the one SAT sends) now reports `N` instead of `C<flow temperature>`, so `otgw-pic/settings/setpoint_override`, the Home Assistant sensor PIC_Setpoint_Override, REST `/api/v2/pic/settings` `setpoint_override` and the web UI PIC panel show "no override" there (Robert, DM 1571191595498340544; TASK-1848).
- OT-Direct: the replies to `SC=`, `SR=` and `FT=` use the PIC 6.8 text: `SC: 09:05/3` with two-digit hours, `SR: <id>:<high>/<low>` (e.g. `SR: 18:1/230`) whatever form the argument had, and `FT:` the selected model (`C`, `I`, `S` or `D`) instead of the argument (TASK-1849).
- OT-Direct: the thermostat lost and back events print the PIC 6.8 lines `Thermostat disconnected` and `Thermostat connected`, also to port 25238 (TASK-1850).
- Web server: the WEB CONN CAP refusal line splits the counted port-80 connections by state and shows the queued bytes; the limit itself is unchanged (TASK-1947).
- OT-Direct: a switch between gateway and monitor mode keeps the command state (HW, SR=, CS=, UI= and the other overrides) and flushes only the command queue, as on the PIC; a switch into or out of master, loopback or bypass and `GW=R` still clear it (TASK-1839).
- OT-Direct: on a thermostat loss the gateway no longer writes the 16 C setback temperature as a flow setpoint; its own frames carry CH off unless a `CS=` is in force, like the PIC. `OTDsetbacktemp` and the `FS=` flag are still stored but have no effect, `setback_active` stays false (TASK-1806).
- SAT continuous mode: a CH flame-on start runs the PWM start sequence first (flame-off hold at return + 18 C, a 20 s hold, then the 60 s follow), as a fail-safe (Sergeant D entry 348, TASK-1942).
- SAT: PWM ends for continuous when the flame is on and the request stays above the flow for 60 s, instead of the flow at 3 C below the request for 180 s (Sergeant D entries 342, 350, ADR-236, TASK-1933).
- OT-Direct: `CS=`, `C2=`, `BS=` and `CL=` parse their value as the PIC 6.8 GetPercentArg does: an empty, negative or malformed value is `SE` and above 100.00 is `OR`, where it used to clear (`CS=` with no value) or pass through; `CL=` with a value that is not a number still clears. The stored f8.8 value rounds like the PIC instead of truncating (`CS=49.72` sends 0x31B9, was 0x31B8), and the replies print that stored value as the PIC's PrintSigned does (TASK-1859).
- OT-Direct: `TT=`, `TC=` and `SB=` parse their value as the PIC 6.8 GetPosFloatArg does: a negative or malformed value is `SE` (a negative `TT=`/`TC=` used to set an override), `SB=0` is `SE` (`SB=` keeps its 1-30 clamp); the stored value rounds like the PIC (`TT=16.1` is 0x101A, was 0x1019) and the reply prints it like the PIC (TASK-1859).
- OT-Direct: `SW=`, `SH=` and `OT=` parse their value as the PIC 6.8 GetFloatArg does. `SW=`/`SH=` answer `BV` outside the boiler's MsgID 48/49 bounds (20-80 and 10-90 until the boiler reports them), as the PIC; `OT=` clears on any value it cannot parse and on 64.00-127.99 (`OT=99` clears) and answers `OT: -`; the stored values round like the PIC (`OT=9.999` is 10.00, was 0x09FF; `SW=55.7` is 0x37B4). `CC=` parses like `CL=` (TASK-1859).

### Fixed
- Web UI: a fresh page load no longer gets 503 answers from the web connection cap because of closing or half-open connections. A port-80 connection that is not ESTABLISHED and holds no payload (only its FIN or its SYN-ACK queued) no longer counts towards the cap of 4; ESTABLISHED connections still count, so the storm protection stays (Robert, ADR-240; TASK-1947).
- OT-Direct: `PR=M` answers with the OT-Direct modes `S` (standalone) and `L` (loopback) now set the gateway mode to on and `P` (bypass) to off, instead of logging `PR=M unexpected value` and leaving the state as it was (Robert, DM 1571428391457005750; TASK-1951).
- PIC Classic: with the SAT simulation on (a bench without a boiler) the `PR=` report commands reach the PIC again, so `/api/v2/pic/settings`, the gateway mode and the `PR=E` return-water reading fill; every other PIC command stays held back during the simulation (Robert, ADR-244; TASK-1943).
- OT-Direct: commands from the REST API and the settings page run on the loop task in arrival order (a text ring, ADR-242 Proposed), so a `GW=R` or mode switch over REST no longer resets the state while a frame is in flight and a `CS=` sent right after it is no longer wiped; a command that does not fit in the ring gets HTTP 503 instead of 202 (TASK-1761).
- OT-Direct: Unknown-DataID answers never disable MsgIDs 1, 3, 14, 17 and 25 or turn them into alternative slots, as the PIC's MandatoryID (MsgID 0 already was exempt); a later valid answer enables an ID the 3-strike rule disabled, while a `DA=` or `UI=` stays (TASK-1801).
- OT-Direct `MM=`: a value the PIC cannot parse (`MM=-`, `MM=`, a minus or above 255) clears the maximum modulation override and answers `MM: -`, as the PIC SetMaxModLevel; `MM=-` used to write 0 % to MsgID 14. Characters after the number are `SE` and above 100 is `OR` (TASK-1799).
- OT-Direct `RT=`: a value with one decimal is tenths, as on the PIC (`RT=25.4` sends 0x1967); it was read as hundredths (TASK-1859).
- Home Assistant discovery: the DHW flow rate sensor (MsgID 19, `DHWFlowRate`) announces the unit `L/min`; Home Assistant rejected `l/min` for device class `volume_flow_rate` and did not create the sensor (PR #702 by justink0k; TASK-1949).
- Monitor > Graph: the 24 h history stores the weather outside temperature only while it is fresh (younger than 1 h) and falls back to MsgID 27, instead of repeating the last value after the weather fetch stopped (TASK-1937).
- MQTT: a SUBSCRIBE that the MQTT library refused during the connect burst (low free block on a board without PSRAM) is retried until it is accepted, so MQTT commands no longer stay dead until the next reconnect (TASK-1778).
- MQTT: a planned reboot publishes the retained `offline` status and disconnects cleanly before the restart (TASK-1780).
- REST: `GET /api/v2/settings` advertises the same min/max as the setter clamps for ten SAT settings (a flow offset of 0 was silently stored as 0.5) (TASK-1941).
- SAT: the help text of Heating curve self-tune states the real cadence: one 0.1 step when 3 counted days agree, so two steps are at least 3 counted days apart; behaviour unchanged (TASK-1792).
- Web UI: on a phone the language button and the Light/Dark switch have the same height (TASK-1873).
- Web UI: Home > Mission control follows the light and dark theme instead of keeping a fixed dark palette (TASK-1863).
- Simulation replay: a replayed thermostat MsgID 16 no longer reaches SAT's follow-thermostat (it could overwrite the stored SAT target), and a replayed PIC banner no longer re-enables the PIC or stores a PIC board mode on a unit without a PIC (TASK-1901, TASK-1902).
- The DHW flow rate unit reads `L/min` in the OT log, the web UI message table and the MQTT docs too (follow-up of PR #702).
- OT-Direct loopback and simulation replay: a synthetic or replayed MsgID 3 no longer sets SAT's slave configuration (PWM permission), detected heating source or manufacturer (TASK-1857, TASK-1903).
- OT-Direct: the persisted HW, SW, SH, IT, OH, UI= list and vent setpoint survive the boot auto-detect switch to master mode; they were restored before the switch and wiped by it (TASK-1944, TASK-1760).
- OT-Direct: `GW=` with an unsupported value answers `GW: BV` and a value longer than one character `GW: SE`, as the PIC; before, `GW=10` switched to gateway and `GW=RR` ran a full reset (TASK-1946).
- OT-Direct master mode: after a failed MsgID 0 the boiler gets the next status request within about 1 s instead of 5 to 6 s, inside the OpenTherm 1.15 s master interval (TASK-1802).
- OT-Direct master mode: a thermostat on the slave port gets no answer while the boiler is offline, instead of the last cached boiler status; `GW=R` and a switch into or out of master, loopback or bypass clear the boiler value cache, so boiler presence and the ventilation detection only count answers given after the switch (TASK-1807).
- OT-Direct: a boiler Data-Invalid reply never becomes a cached value; the slot keeps its previous value (TASK-1925).
- SAT simulation no longer saves the PID state or the heating-curve recommendation to the filesystem, so the next boot does not restore values learned on a simulated room (TASK-1900).
- The OT support files of the thermostat and the boiler and the boot-detect log are written to a temporary file and renamed over the live file without removing it first, so a reset during the write keeps the previous file (TASK-1916).
- REST `/api/v2/device/info` no longer sends a second closing `}` under load: the heap values it reports are read once per response instead of on every chunk (TASK-1910).
- SAT calibration markers are served from a RAM copy of `/sat_markers.json`; the file is written on the loop task, so the markers request makes no LittleFS call; a request during a write gets a 503; braces in a label are removed like other unsafe characters (TASK-1911).
- REST `/api/v2/settings`: a minimum or maximum below 0.01 is printed with 3 decimals instead of as `0`, so `satthermalcoeff` reports its real lower bound (TASK-1941).

## [2.0.0-beta.250] - 2026-11-14

### Added
- REST `/api/v2/health`: `simulation_active` and `simulation_source`, from loop-task state without a LittleFS call; the web UI SIMULATION badge reads them and the web UI no longer polls `/api/v2/simulate` every 15 s; `/api/v2/simulate` is unchanged (TASK-1915).
- Reboot log: the boot line carries the raw reset code of both cores (`[rst 0xNN/0xNN]`), and a reset by the external 0x26 watchdog gets its own line; `device/info` adds `resetraw`, `resetrawlabel` and `extwdreset`; a log line may be 160 characters (was 140) and a cut-off line still ends with CRLF (TASK-1904).

### Changed
- SAT: `CS=` is sent when the 0.1-rounded value changes and an unchanged `CS=` is repeated every 30 s instead of every 5 s; a `CS=` the queue dropped is retried after 5 s with the dropped value; the no-return start-up keeps its 2 s cadence; `MM=`, `TP=` and `CH=` unchanged (ADR-235 Proposed; TASK-1924).
- SAT: the `CS=` loop repeat and the PIC keepalive wait 31 s after the last accepted `CS=`, so an old value no longer goes out just before a control tick brings a new one (TASK-1924).
- SAT continuous mode: for 60 s after a CH flame-on edge the control setpoint is at least the flow temperature minus 1.0 °C, recalculated every 5 s; after that the existing flow clamp (offset 2.0 °C), also recalculated every 5 s while the flame is on; a DHW flame-on does not open the window (TASK-1924).
- WiFi: three resets in a row, by the reset button or a power-on, each within 10 s of boot, clear the stored WiFi credentials and open the setup portal again on the ESP32-S3; software, USB, watchdog and crash resets never count; a power supply that drops out three times that quickly does the same; OLED hint `3x reset/power=config` (ADR-238 Proposed, supersedes ADR-043; TASK-1930).
- File paths are normalised before the access check (TASK-1934).
- Build: the `buildfs` step of `build.py` runs in its own `.pio/build-fs`, so the firmware objects survive between builds (TASK-1921).

### Fixed
- `settings.ini`, the reboot counter and the reboot log survive a reset or panic during a filesystem OTA: an RTC snapshot is restored at boot, and a half-written image is formatted first and the user is asked to upload the filesystem again; a power cut is not covered; `scripts/ota_flash.py` refuses a missing or empty image before the safeboot handover (ADR-233 Proposed; TASK-1774).
- The RTC records start at 0x50000220, out of the 32 B the safeboot updater overwrites, so the reboot log keeps `[OTA] handover to safeboot`; the build fails when a record lands below 0x50000220 (ADR-239 Proposed; TASK-1918).
- OT-Direct master mode: a thermostat read of an id without a cached boiler value is answered Data-Invalid instead of Unknown-DataID; Unknown-DataID stays for an id the boiler last answered Unknown-DataID and for ids 128-255 (TASK-1808).
- The file handler serves existing files when the web UI files are missing; only a missing path gets the upload prompt (TASK-1926).
- The root route uses an exact matcher, so only `/` itself gets the index page and other paths reach the file handler (TASK-1936).
- Web UI: the weather-derived outside value is dropped from the Monitor graph when a hidden tab stops the weather poll or the weather answer is invalid, and showing the tab fetches the weather again (TASK-1875).
- Capture tool: frames that arrive together with the WebSocket upgrade are kept, so the first frames of a capture are no longer lost on a busy PC (TASK-1922).

## [2.0.0-beta.237] - 2026-11-14

### Added
- SAT heating curve self-tune progress, telemetry only (decision, thresholds and window file unchanged): every hour that does not count is counted per reason; REST `/api/v2/sat/status` object `curve_tune`; with curve self-tune on, 17 flat MQTT topics `sat/curve_tune/{running,days,clean_hours_today,last_decision,last_reason}` and `sat/curve_tune/excluded_hours/<reason>` (not retained, no discovery); the heating curve card shows the progress (TASK-1881).
- SAT simulation prints one note per run when the default simulated house puts thermal learning out of range, and names the recipe `satsimcoolrate 0.016` and `satsimheatrate 0.08`; the recipe is in the manual (TASK-1891).

### Changed
- SAT: the gateway's own MsgID 27 Write-Data (a PIC with a DS18B20 or an `OT=` value on a boiler without MsgID 27) now counts as a fresh outside temperature source, with the 1-hour validity of entry 57 and the order of entry 139 (Robert entry 330, Sergeant D entry 331; TASK-1896). A replayed line, a parity error, an A frame, the PS=1 summary and a gateway-made loopback B Read-Ack 27 never stamp.
- SAT: the weather fetch is skipped only for a fresh boiler MsgID 27 value that is not 0.0, no longer for any non-zero outside value in the OpenTherm state (TASK-1897).
- Web UI: the SAT control loop chart panel titles read Modulation and Flame, with their own texts in en, nl, de and el; the Monitor graph is unchanged (TASK-1885).
- Build: AsyncTCP 3.4.10 gets upstream commit 7befe25 (an aborted connection in the accept callback is reported as ERR_ABRT) through the pre-build library patch, hash-checked (ADR-232; TASK-1746.1).
- `settings.ini`, `reboot_count.txt` and the reboot log are written to a temporary file and committed with a size check and a rename; a short write or a failed rename keeps the old file, and a save needs room for both files. A stale `/settings.tmp` is removed at boot and is behind the admin password in the file explorer (TASK-1913).
- OT-Direct: a `CS=` or `C2=` override lives 63.5 s like the PIC, not 60 s (TASK-1834). A `CS=` or `C2=` below 8 C does not expire, as on the PIC (TASK-1917).
- OT-Direct master mode: a thermostat MsgID 1 write above 0 expires after the same 63.5 s window, whatever its value, and a write of 0 releases the override like `CS=0`; the latest write wins between `CS=` and the thermostat, so a thermostat TSet of 0 also ends a `CS=` set by hand; nothing changes while SAT owns the setpoint (TASK-1811).

### Fixed
- `/api/v2/simulate` and `device/info` no longer call LittleFS on the async_tcp task; the two file flags are refreshed on the loop task every 10 s, and a test fails on any LittleFS call in a REST handler that is not on the counted list (TASK-1899).
- A filesystem update that starts during `setup()` no longer loses the reboot counter and the boot line: both are written before the web server starts, and the LittleFS mount callers skip while an image is being written (TASK-1909).
- Auto board mode on an OTGW Classic keeps the PIC UART open after a missed boot probe, so the per-minute `PR=A` probe can find a PIC that comes up late; the UART is closed only right before OT-Direct starts (ADR-201 unchanged; TASK-1790).
- The first Dallas reading after boot, and after a sensor brown-out, no longer publishes the power-on value 85.0 (TASK-1824).
- `GET` and `POST /api/v2/sensors/labels` work on a copy in memory and the loop task writes `/dallas_labels.ini`, so a save no longer makes the next `GET` answer 503; an upload or delete of that file in the file explorer reloads the copy (TASK-1912).
- OT-Direct: `CS=0` and `C2=0` release, and so does a value that rounds to zero in the OpenTherm format (`CS=0.001`), instead of becoming a permanent 0 C override (TASK-1917).
- OT-Direct: a boiler Data-Invalid answer to MsgID 99 starts a pending `HW=P` push, as on the PIC (TASK-1907).

## [2.0.0-beta.224] - 2026-11-13

### Added
- REST `/api/v2/otgw/messages/<id>` and `/api/v2/otgw/label/<label>`: `status` (`never_seen`, `ack`, `unknown_dataid`, `data_invalid`, the boiler's latest answer since boot; gateway-made and replayed answers do not count) and `last_seen_age_s` (`-1` when never seen) (TASK-1871).
- REST `/api/v2/sat/status`: `flow_temp`, `return_temp`, `flame_on`, `room_temp_age_s` and `outside_temp_age_s` (TASK-1885).
- SAT telemetry per PWM ON phase (asked and final ON time, length, ignition delay, CH flame seconds, lit or not, ended off or cut): the last 8 phases and counters in `/api/v2/sat/status`, a `SATPWMPHASE` telnet line, MQTT `sat/pwm_last_cmd_on_s`, `sat/pwm_last_ignition_delay_s`, `sat/pwm_last_flame_on_s`, `sat/pwm_last_ignited`, `sat/pwm_phases_not_ignited` with Home Assistant diagnostic sensors, and a PWM ON phases card in SAT > Technical; no control path reads it (TASK-1880).
- Web UI: the SAT page explains its state: a why-line, a messages button and panel, the fallback reason as text, a room trend arrow, the curve advice and a 24 h burner cycles card, from the existing status poll (TASK-1884).
- Web UI: an About card and a Contributors card in Settings (TASK-1893).

### Changed
- IPC task stack (ipc0 and ipc1) 1280 B instead of the prebuilt 1024 B, through our own copy of ESP-IDF `esp_ipc.c`, gated by `tests/test_esp_ipc_override_gate.py` and `scripts/check_esp_ipc_override.py` (ADR-225; TASK-1870).
- Web UI: the SAT control loop chart plots the measured boiler flow next to the setpoint, the heating curve as its own dashed line, and modulation and flame panels; the outside and room tiles show the age of the reading (TASK-1885).
- Web UI: Monitor > Connection draws the OT bus as Thermostat, OTGW, Boiler in one column, with MQTT and live leaving the router at top and bottom; the Home schematic room readout and SPACE HEATING label are clear of the pipes; the footer copyright line moves to the Settings About card (TASK-1893).
- Thermostat support file `/ot-thermo.json` format 3: a format 2 file is dropped once at boot and relearned; `/ot-boiler.json` unchanged (TASK-1895).

### Fixed
- The port-80 listener stops before a planned restart, so no new connection is accepted during the teardown (TASK-1746).
- `/ReBoot` and the wireless reset log their own reboot reason instead of `Reboot after upgrade` (TASK-1868).
- SAT: a simulation run no longer saves the learned thermal coefficient, and the real learned values return when simulation ends (TASK-1869).
- A replayed OpenTherm log no longer marks thermostat messages in the support map (TASK-1895).

## [2.0.0-beta.218] - 2026-11-12

### Added
- `device/info` fields `hd_ipc0_stack_min` and `hd_ipc1_stack_min`: the lowest free stack of the two IPC system tasks since boot (TASK-1865).
- OT-Direct: `RT=` sets the room temperature for the boiler, as on the PIC 6.8; the MQTT `room_temp` command also replaces a thermostat's MsgID 24 write (TASK-1842). `PR=X` and the `device/info` field `otdpiccompat` report the PIC command set OT-Direct follows (TASK-1860).
- Diagnostics: connect-window heap probes between the loop steps (TASK-1757).

### Changed
- SAT heating curve self-tune: on a gas boiler, and with the heat source on AUTO, PWM ticks count for the warm-up phase; heat pumps and hybrids keep leaving PWM hours out (ADR-231; Sergeant D entries 316, 318, 319, 322, 323; TASK-1817).
- MQTT: after a connect the remaining connect messages leave in four portions behind the outbox depth and the largest free block, the discovery drip waits while more than 8 messages are queued, and the SAT state messages wait until those portions are done, at most 60 s (TASK-1757).
- Web UI: Home shows the appliance type as a label instead of a switch (TASK-1837); Home Mission control and the SAT control loop chart use the Monitor > Graph panel style (TASK-1841); Advanced hides the PIC firmware tab on a unit without a PIC (TASK-1843); the footer is the 1.x copyright line (TASK-1838).
- OT-Direct: the thermostat gets the PIC's own answers for MsgID 6, 125 and an unsupported 56 or 57, and `PR=A` reports version 6.8 followed by the board name (TASK-1844).

### Fixed
- `/api/v2/health` no longer runs filesystem operations on the web task; the mount check and the write probe run on the main loop (TASK-1865).
- OT-Direct: a write command puts one WRITE on the bus (TASK-1855); `PS=1` shows the `OT=` value in the MsgID 27 field and `OT=-` clears it (TASK-1846).

## [2.0.0-beta.203] - 2026-11-12

### Added
- SAT on a PIC board asks for the return temperature itself with `PM=28` when no valid MsgID 28 came for 30 s; it shares the PIC's priority slot with `PM=25` (Sergeant D entry 296; TASK-1759). REST SAT status: `pm28_sent`, `pm28_answered`, `pm28_unanswered`.
- OT-Direct gateway mode reads MsgID 28 in a supported thermostat slot while SAT is on (ADR-224; TASK-1759).
- `device/info` field `firmware_ota` (`direct`, `safeboot` or `usb`) (TASK-1819).
- Web UI: Monitor > Graph in stacked panels like the 1.x graph, with switchable disconnect markers (TASK-1821); Monitor > Values grid view (TASK-1823); Light/Dark switch in the header (TASK-1830).

### Changed
- SAT heating curve self-tune: warm-up and floating phases, the coefficient changes only when both agree (ADR-228; Sergeant D entries 302-307; TASK-1796); the signal is clamped at the effective maximum, boiler MaxTSet included (entry 317; TASK-1815); the floating phase votes only with at least 1 hour of data over the counted days, `SATTUNED` gets `fvote=` (ADR-230; entries 313, 315; TASK-1816).
- Web UI: the SAT Settings card no longer shows the target temperature; set it on the Home dial, MQTT or REST (entry 311; TASK-1814).
- OT-Direct: `PR=A`, `PR=T` and `PS=1` answer in the PIC format (TASK-1797, TASK-1800); `HW=`, `CE=`, `H2=`, `SM=`, `BW=` set their bits in the relayed MsgID 0 (ADR-229; TASK-1805); `CE=`/`H2=` default on and `CL=0` holds 0 % (TASK-1833); `HW=P` as the PIC (TASK-1845); the PIC's EEPROM command state survives a reboot (TASK-1836).

### Fixed
- SAT: an early filesystem update no longer wipes the active preset, the energy total and the tune window (TASK-1771); the self-tune narration line fits its buffer (TASK-1796).
- Web UI: Monitor > Values names follow a language switch (TASK-1820); Monitor > Graph axis in °C, translated window chips, Greek lane labels (TASK-1828).
- OT-Direct: answers the gateway makes itself wait for the OpenTherm slave gate (TASK-1798); MsgID 99 byte order (TASK-1832); `VS=` in the low byte of MsgID 71 and kept as an override (TASK-1831); no own frames at boot outside master mode (TASK-1835); `GW=` for the running mode keeps the state (TASK-1839); `SC=` never writes MsgID 20 to the boiler (TASK-1840); loopback answers never count as a real boiler for SAT (TASK-1856).

## [2.0.0-beta.174] - 2026-11-11

### Added
- Diagnostics: connect-window heap trace at boot, printed as `[HEAP] connect-trace` telnet lines when the MQTT connect phase ends (TASK-1757).

### Fixed
- Web UI: one Hot water card; the SAT settings no longer repeat the hot-water controls (TASK-1779).
- Web UI: translate the hard-coded DHW in the Home chips and cell grid (TASK-1777) and the Monitor graph axis labels DHW and CH (TASK-1791).

## [2.0.0-beta.170] - 2026-11-10

### Changed
- Boot: install the GPIO interrupt service before WiFi starts, to lower the chance of the ipc1 stack overflow at boot (TASK-1763 (b), mitigation; the larger IPC stack follows).

### Fixed
- Web UI: translate the webhook on/off word, the Home LCD abbreviations and the plural change/override counts (TASK-1775).
- Web UI: Greek wording reviewed by Sergeant D (hot water title, switch, room cell, slider label and hint) (TASK-1777).

## [2.0.0-beta.167] - 2026-11-10

### Changed
- SAT: switch from continuous to PWM when the flow stays 3.5 °C above the requested setpoint for 30 s, beside the unchanged 60 s rule (flame-out protection; Sergeant D's decisions 288/289; TASK-1762).
- Web UI in English, Dutch, German and Greek with a flag language menu; English default, browser language on first visit; firmware, MQTT, API and telnet stay English (TASK-1764). beta.167 fixes the beta.166 translation regressions on the SAT page, the Monitor > Graph readout and the Monitor > OT support table, and the cut-off "Board mode" choice (TASK-1768).

### Fixed
- OT-Direct gateway mode: an active `TT=`/`TC=` shows in the override list and `GET /api/v2/otdirect/overrides` again (`overrides.remote`), and counts in `overrides_active` (TASK-1749).
- OT-Direct: a queued boiler write no longer goes out after a mode switch or `GW=R` (TASK-1752).

## [2.0.0-beta.162] - 2026-11-09

### Changed
- **OT-Direct gateway mode: `TT=` and `TC=` are answer state only, like the PIC** (TASK-1733, ADR-223, reported by tjfs). No gateway WRITE 16/100 to the boiler, the thermostat's own MsgID 16 passes unchanged, and the override is released by the PIC rule once the thermostat has read MsgID 9 (0.25 C match, the 4th mismatch before acceptance, the first after). `TC=` follows the same rule (Sergeant D, entry 286). MsgID 9 and 100 are never alternative slots. Row 16 Clear in the web UI sends `BS=0`, which also clears the MQTT `room_setpoint` write; row 100 is removed. Master mode keeps writing TrSet. Test `tests/test_otd_tt_pic_parity.py` on the real sliced code (40/40; 16 of 27 red on the old code).

### Fixed
- **Web UI: the pollers are spread per tab and pause in a hidden tab** (TASK-1741). Each tab gets a random 0-15 s phase with fixed offsets per poller; a hidden tab skips its polls and refreshes once, staggered, when shown again after 15 s or more. Bench .61, two tabs: 15.6 to 1.9 REST 503s per minute. Test `tests/webui/poll-spread-hidden.test.mjs` (old 0/5, fix 5/5).
- **Web UI: one health follow-up request at a time; a busy 503 keeps the override list** (TASK-1747). fetchConn chains overrides, otdirect/status (OT-Direct) and simulate instead of firing them together. Bench .61, two tabs: 1.9 to 0.5 REST 503s per minute. Test `tests/webui/health-chain-one-in-flight.test.mjs` (old 0/2, fix 2/2).
- **Web UI: the startup settings fetch retries after a busy 503** (TASK-1743). Up to 5 tries, 400-3200 ms apart, one at a time; only the newest answer applies, so a late retry never undoes a save. Test `tests/webui/settings-fetch-retry.test.mjs`.

### Documentation
- **SAT chapter: while SAT is enabled, SAT's `CH=` decides CH enable** (TASK-1755, ADR-208, ADR-199, ADR-179). The Known limitations said the wall thermostat still decides it.

## [2.0.0-beta.158] - 2026-11-09

### Changed
- **SAT page: with SAT off every SAT setting is greyed out and locked** (TASK-1737, Robert's decision). Robert: "No setting should be editable when SAT is turned off. It should be grayed out. ... Only when it's enabled it should be editable." and "The SAT switch should always be usable." With SAT off the SAT fields under Control and Technical and the page's own controls (target +/-, DHW, max flow, max modulation, presets, the curve, Detect location, simulation) are disabled, the page says "SAT is off: the SAT settings are locked. Switch SAT on (top right) to change them.", and a SAT setting is never saved while SAT is off. The Enable switch, which saves at once, and Re-run setup stay usable: switching SAT on unlocks the fields as soon as the switch has saved, and a not yet set-up SAT still starts the setup wizard. During a SAT fallback takeover (Enable switch off) the settings stay locked: they follow the switch, while the home dial keeps setting the SAT target (Robert). An edit made while SAT was on is not saved once SAT has gone off, and a toast names it. Settings outside SAT stay editable. Test `tests/webui/sat-settings-locked-when-off.test.mjs`.

### Fixed
- **Web UI: water pressure shown as the boiler reports it** (TASK-1734, Robert's decision). The TASK-1682 0.1 bar "switch?" mark (a 10-minute window, then a suffix and a tooltip) is removed; the home view, the boiler readout, the mobile chip and the value grid show the decoded MsgID 18 value, as MQTT, REST and Home Assistant do.
- **Web UI: a busy 503 keeps the shown state** (TASK-1741). After good data the SAT page keeps its body and data on a failed poll (the banner stays for the first paint and a 404); the SAT wizard health rows say 'Unknown' in grey when /health or /sat/status failed instead of 'Offline' / 'Not connected'; a 503 on /v2/simulate leaves the SIMULATION badge as it is.
- **Web UI: no 'Settings saved' toast when a save posted nothing** (TASK-1732). Switching BLE on alone now waits for the stability warning.
- **Web UI: the OT-Direct 'Switch to' mark survives a settings refetch** (TASK-1731).
- **Home dial: temperature controls only with SAT on; with SAT off it shows the thermostat's values** (TASK-1735, Robert's decision; supersedes TASK-1717, which sent `TT=` from the dial in the beta.146 alpha build only). Robert: "SAT enabled: the UI is responsive, the set temperature is for SAT, and SAT sets the boiler values. SAT disabled: the UI only shows what the real thermostat has set." With SAT off (`enabled` and `fallback_active` both false in `GET /api/v2/sat/status`) the +/- buttons of the home dial (design b) are hidden, a press sends nothing (no `TT=`, no SAT target), and the dial says "SAT is off: the thermostat controls the temperature"; the dial shows the thermostat's room setpoint (MsgID 16) and the room temperature (MsgID 24). With SAT on, or during a SAT fallback takeover, the dial sets the SAT target as before; presses before the SAT status is known ask for it once. Test `tests/webui/home-dial-sat-only.test.mjs` (replaces `home-dial-tt-when-sat-off.test.mjs`).
- **SAT: the 5 s repeat no longer sends a control setpoint 0.1 °C above the one just sent** (TASK-1738, found in the TASK-1412.5 field-capture triage). SAT built the `CS=` text with `%.1f` from the raw value, but remembered the "last sent" value with a different rounding. For a value just below x.x5 (45.5499992, from a flow of 46.55 minus the 1.0 offset) the text said 45.5 and the memory 45.6, so the next 5 s repeat sent 45.6 and the 3 s suppression refresh put 45.5 back a second later. The capture showed this twice in 12.8 h. Every `CS=` and `TC=` sender now rounds once and uses that value for both the text and the memory. The PIC path and OT-Direct both go through these senders. Test `tests/test_sat_cs_wire_matches_cache.py` on the real senders (old code: 5 of 5 fail).
- **Home dial: with SAT off the +/- buttons send a thermostat override instead of a SAT target that does nothing** (TASK-1717, reported by tjfs, Robert's decision). The dial on the home view (design b) always POSTed `/api/v2/sat/target` and said "target set", also with SAT off, when the SAT target does not reach the boiler. With SAT off it now sends `TT=` (a temporary room setpoint override) over `POST /api/v2/otgw/commands`, starting from the thermostat's room setpoint (or the last override it sent), and says "thermostat override X° until its next program change". With SAT on (or its MQTT-loss fallback) it keeps setting the SAT target, because the firmware refuses `TT=` from other channels then (TASK-1695). `TT=` reaches the thermostat on OT-Direct since TASK-1718 and on PIC boards already. Test `tests/webui/home-dial-tt-when-sat-off.test.mjs`.
- **An OTGW Classic whose PIC is not detected no longer probes the Ethernet chip or starts OT-Direct** (TASK-1730, reported by crashevans, Robert 2026-11-08). The Ethernet (W5500) probe clocks GPIO12, which on a Classic with an S3 module is the PIC reset line; crashevans's Classic went into a restart loop with a task watchdog in `w5500_tsk`. The only gate was "no PIC enabled", which also holds for a Classic whose PIC is dead. The combo now probes the W5500 only on a confirmed OTGW32: board mode not 1 or 3, no PIC, OT-Direct running, no S3 Mini Pro IMU and no PSRAM. The LOLIN S3 Mini and Mini Pro in a Classic socket have PSRAM, the OTGW32 module has none. In auto mode, OT-Direct starts only when the same hardware terms hold, so a Classic whose PIC did not answer leaves the OT-Direct pins alone. An OTGW32 keeps OT-Direct and Ethernet as before. Test `tests/test_w5500_otdirect_only_on_otgw32.py` on the real detection block and gate (old code: 4 of 6 fail, including a plain S3 Mini Classic in auto mode with a dead PIC, which is crashevans's unit).

### Changed
- **BLE starts off on boards without PSRAM and warns when the user enables it** (TASK-1693, ADR-222, supersedes ADR-169). No consent dialog after boot; the warning shows once on enable. PSRAM boards and stored values are unchanged.
- **Polled REST stream responses are presized** (TASK-1736). `otmonitor`, the BLE roster and the weather answer reserve 4096 / 3072 / 2048 B upfront instead of growing the 1460 B buffer on every write (kept at 1460 B when the largest free block is below presize + 4 KB).
- **Web UI language mechanism, phase 1** (TASK-1689, ADR-219/220/221). A `t()` helper, the browser language with an English fallback, and gzipped NL/DE packs on LittleFS (`i18n/<lang>.json.gz`); the packs translate the five main tabs so far.
- **OT-Direct mode selector: gateway, monitor and master only** (TASK-1716, small variant, Robert 2026-11-08 after Sergeant D asked why OT-Direct has more modes than the PIC). Bypass and loopback are service modes now: the settings page no longer offers them, REST and commands still set them. A unit that runs one of them keeps showing it, selected, as "Bypass (service mode)" or "Loopback (service mode)", so a stored mode never silently reads as another one. No firmware or stored-value change. Test `tests/webui/otd-mode-selector-service-modes.test.mjs` (old UI: 0 of 4; new: 4 of 4).

## [2.0.0-beta.144] - 2026-11-08

### Added
- **Web UI: start, stop and download the diagnostic recording** (TASK-1700). Advanced > Debug Information has a Diagnostic recording card with a status line, Start, Stop and Download (`otgw-recording.bin`); a refused start shows the firmware's reason, and a board without PSRAM warns that Stop clears the 4 KB ring. One diagnostic call at a time (ADR-165). Test `tests/webui/diag-recording-controls.test.mjs` (old: 0 of 2; fix: 3 of 3). Bench: a recording started, downloaded and stopped from the page decoded with `scripts/diag_decode.py` (15 records over 11 s).

### Fixed
- **OT-Direct gateway mode: `TT=`/`TC=` now reach the thermostat** (TASK-1718, reported by tjfs). `TT=20` wrote the room setpoint (MsgID 16) and the override flags (MsgID 100) to the boiler, but nothing answered the thermostat's read of MsgID 9 (remote room setpoint override), so the thermostat never learned the new setpoint and never raised its heat demand. While an override is active the gateway now answers the thermostat's read of MsgID 9 with the override value and its read of MsgID 100 with the flags (TT 0x02, TC 0x01); after `TT=0` the next MsgID 9 read is answered once with 0, then goes to the boiler again. With no override, a boiler answer of Data-Invalid or Unknown-DataID on MsgID 9 or 100 becomes a READ-ACK 0 to the thermostat (gateway.asm:2932-2944, 3270-3290). While an override is active (or its clear is pending) MsgID 9 and 100 are not taken as alternative slots (TASK-1707). Test `tests/test_otd_gateway_alt_slots.py` through the real gateway path (old code: 0 of 18 reads answered 20.0; fix: 18 of 18) and `tests/test_otd_remote_override_msgid9.py` (old: 10 fail). Bench: `TT=20` and `TT=0` accepted and cleared; the thermostat side waits for a field check.
- **OT-Direct overrides panel: each write override names its command and can be cleared, or says why not** (TASK-1681, reported by tjfs). Monitor > Connection listed every write override as `Write · MsgID N` without a way to clear it, so a value such as MsgID 1 = 45.0 C on a fresh unit looked like a stray injection (that one came from the OT-Thing controller, removed in TASK-1684). Each row now names its command: CS control setpoint (1), CC/CL cooling control (7), C2 CH2 setpoint (8), MM max modulation (14), room setpoint (16; set by `TT=`/`TC=`, `BS=` or the MQTT room_setpoint route), TT/TC override flags (100), SW DHW setpoint (56), SH max CH setpoint (57). Clear sends the firmware's own clear command over `POST /api/v2/otgw/commands`: `CS=0`, `CL=0` (clears 7), `C2=0`, `MM=T` (a non-numeric `MM=` clears), `TT=0` (clears 16 and 100), `SW=0`, `SH=0`; a refused command shows a message, and the list is read again after 0.4 s and 2 s because the command is only queued. While SAT owns the heating commands (SAT enabled or its MQTT-loss fallback) the firmware refuses `CS=`, `MM=`, `C2=`, `TT=` and `TC=` from other channels (TASK-1695), so those rows say that SAT controls them instead of offering a Clear that would be refused; `CL=`, `SW=` and `SH=` stay clearable. New: `overrides.sat_owns` in `GET /api/v2/otdirect/overrides` (`satOwnsControlSetpoint()`, including the MQTT-loss fallback). Test `tests/webui/otd-override-clear.test.mjs` (headless Chrome on the real v2.js).

### Changed
- **Per-board S0 and output pin defaults on an OTGW Classic with an S3 module** (TASK-1698). The 1.x defaults (S0 GPIO 12, output GPIO 16) are board pins, which `initS0Count()` and `validateGPIOOutputsConfig()` refuse (TASK-1552), so S0 and the output did nothing. `applyLegacyPinDefaults()` runs in `setup()` after `readSettings()` and moves a stored default to a free hole and saves it once: S3 Mini S0 13 (D6) and output 11 (D7); S3 Mini Pro S0 39 (D6) and output 37 (D8; its D7 hole is the TFT MOSI). A pin the user chose stays, a target another feature holds is skipped, and PIC-less hardware keeps 12/16. The output validator capped the pin at 16, which refused the Pro holes 37 to 39; it now uses `settingGpioInRange()`. Test `tests/test_legacy_pin_defaults.py` (old: 3 of 3 fail; fix: 3 of 3). Bench on a Classic with an S3 Mini: the settings diff was exactly `s0counterpin` 12 to 13 and `gpiooutputspin` 16 to 11; the S3 Mini Pro and S0 pulse counting with a meter were not tested.
- **`/favicon.ico` is served from app flash** (TASK-1696). `scripts/gen_favicon_header.py` writes `faviconData.h` (3627 bytes, the bytes of `data/favicon.ico`); the route answers with an explicit length and an ETag, `304` to a repeated request, and neither opens LittleFS nor takes a web file-gate slot. Test `tests/test_favicon_flash.py` (old: 2 fail and 1 error; fix: 3 OK). Bench two-tab load (5 runs, reboot each): lowest free heap 9.6 KB at the deepest, median about 26 KB, 0 timeouts in 500 requests.
- **Settings help: the S0 counter and GPIO output pins say GPIO number, not the hole** (TASK-1688). Like the sensor pin, their help now says so, next to the per-board defaults of TASK-1698 (S0 on D6 = GPIO 13, output on D7 = GPIO 11 on the S3 Mini). The help text budget is 24 KB instead of 18 KB: the texts are a PROGMEM string in the app slot streamed from flash (ADR-194), not a LittleFS file. Test `tests/webui/settings-help.test.mjs` (old help: 1 failure; new: 29 of 29).
- **Dallas sensor pin after a Wemos to S3 swap explained** (TASK-1662). The hardware chapter of the manual (EN and NL) has a table of the socket holes with their GPIO numbers on the Wemos D1 mini, the S3 Mini and the S3 Mini Pro, and which are free for a sensor on the Classic; the settings help for the sensor pin says it is a GPIO number, not a hole (D7 is GPIO 11 on the S3 Mini).
- **Web UI: the pump in the home schematic is a pump symbol, not a pie chart** (TASK-1705, reported by tjfs). The three spinning wedges became the common circulation-pump symbol: a triangle in the circle, pointing along the return flow. Idle it is grey, while CH runs it is blue and pulses gently instead of spinning. Test `tests/test_webui_pump_icon.py` (old: 4 of 5 fail; new: 5 of 5).
- **Web UI: a boiler that reports a fixed 0.1 bar is flagged as a probable pressure switch** (TASK-1682, reported by tjfs, Robert's choice to flag). Some boilers (Ideal Logic) have only a low-pressure switch and report CH pressure 0.10 bar. When the pressure has stayed at 0.10 bar (±0.005) for 10 minutes, the pressure on the home page, the boiler chip and the grid reads `0.10 bar · switch?` with a tooltip, and the red low-pressure colour is dropped. Any other value clears the flag at once. MQTT, REST and Home Assistant keep the raw value. Test `tests/webui/pressure-switch-flag.test.mjs` (old: 0 of 7; new: 7 of 7).
- **No OT-Direct settings or elements in the web UI in PIC mode** (TASK-1719, Robert 2026-11-08). On an OTGW Classic with an S3 module (board mode 1 = S3 Mini, 3 = S3 Mini Pro, or a live PIC) the Settings page showed the OT-Direct category, because the combo image always links OT-Direct in. `/api/v2/settings` now leaves the 14 `otd*` keys out in PIC mode, also when the forced PIC turns out dead; in board mode 0 or 2 running OT-Direct they are sent as before. Device info no longer shows an "OT-Direct (otd*)" group in PIC mode; the Monitor OT-Direct panels were already hidden there. `settings.ini` keeps the OT-Direct values and a POST still accepts them. A JSON snapshot of `/api/v2/settings` taken in PIC mode has no `otd*` keys, so restoring that snapshot on an OT-Direct board leaves its OT-Direct settings at their defaults. Tests `tests/test_otd_settings_hidden_in_pic_mode.py` on the real emission block (old code: 14 `otd*` keys in PIC mode) and `tests/webui/otd-hidden-in-pic-mode.test.mjs` (old UI: OT-Direct group in Device info).
- **Home Assistant discovery after boot goes out one config per second** (TASK-1699, Robert 2026-11-07). The discovery drip sent one whole OpenTherm ID per tick; ID 0 alone streamed about 40 configs at once. It now sends one config per second (`DISCOVERY_INTERVAL_NORMAL` 2 -> 1 s; 10 s under heap pressure, ADR-088 burst windows unchanged), through a per-entity cursor kept per ID. A config that cannot be sent because the broker, the publish gate or the heap is down is retried, not skipped; IDs 244 and 255 stay all-or-nothing. The full device block (ADR-140) rides only the first config. Bench after a reboot: beta.128 sent 193 configs in 32 s with a peak of 39 per second and an MQTT outbox high-water of 49; beta.131 sends the same 193 configs over 206 s with at most 1 per second and a high-water of 17. Test `tests/test_discovery_drip_per_entity.py` on the real composers (old code: 39-40 configs in one drip tick).
- **The update page opens the web UI by itself after a successful update** (TASK-1703, asked by tjfs). The one-action update on `/update` used to stop at "Done" with an "Open web UI" link. It now opens the web UI 3 s after the update engine has seen the unit back (health up, filesystem hash and version as expected), keeping an HA-ingress or proxy prefix; the link stays for anyone who wants to go sooner. A failed update still stays on the page with the error. Test `tests/webui/update-auto-return.test.mjs` (old page: 2 of 4 fail; new: 4 of 4).
- **OT-Direct gateway mode with a thermostat: one boiler frame per thermostat frame, as on the PIC** (TASK-1707, Robert's decision). With a thermostat connected the gateway sends nothing of its own between the thermostat's frames (tjfs's log had 634 own frames against 369 thermostat frames in 6 minutes). Its own reads and queued commands use only the slot of a thermostat request for a Data-ID the boiler does not support (the `UI=` table, or three Unknown-DataID answers in a row and no `SR=` entry); the thermostat gets Unknown-DataID with its own Data-ID and data, as the PIC's CreateMessage builds it (gateway.asm:2384-2414, 3390-3471). A slot never carries a write for a Data-ID the thermostat writes itself (TSet and the like), and releasing the fail-safe setback now also clears its cached TSet write. Without a thermostat the gateway runs its own schedule as before. Consequence, as on the PIC: values the thermostat does not read itself (return temperature, pressure, DHW temperature, counters) update only when a slot comes by (with tjfs's thermostat about once per 30 s for all of them together), commands such as `MM=` wait for a slot, and a thermostat that never asks an unsupported Data-ID gives no slots at all. Differences with the PIC: the thermostat gets the slot answer at once instead of after the boiler's answer, and `SR=` Data-IDs are still answered locally. Test `tests/test_otd_gateway_alt_slots.py` (old code: 1109 boiler frames for 360 thermostat frames, a cached TSet written 23 times next to the thermostat's; fix: 360 for 360, 0 stale writes, standalone sequence byte-identical).

## [2.0.0-beta.130] - 2026-11-07

### Added
- **Host tools for diagnostic recordings and OTA** (TASK-1667, TASK-1687). `scripts/diag_decode.py` decodes a `GET /api/v2/diag/recording` download (ADR-213, ADR-214), exports its OpenTherm frames as replay lines for `POST /api/v2/simulate`, merges `since=` downloads and diffs two recordings (round trip tested against the real encoder, `tests/test_diag_decode.py`). `scripts/ota_flash.py` now also requires the `v2.html.gz` ETag after a filesystem OTA, so the gzipped FSexplorer recovery page no longer passes as a complete filesystem, as in PR #698.
- **`/api/v2/device/info`: what MQTT and the web file sends hold at the heap low** (TASK-1679). Diagnostics only, no behaviour change. `hd_dip_mqtt_queue` and `hd_dip_mqtt_tx_bytes` record the MQTT outbox entries and the unsent bytes on the broker connection at the loop-sampled dip, `hd_mqtt_queue_hwm` the largest outbox since the reset. `hd_ack_low_min`, `hd_ack_low_free_before`, `hd_ack_low_hits` and `hd_ack_low_files` record the lowest heap window seen inside a web file send (`_ack`), which the loop sample misses.
- **Sensor, S0 and output pins accept every ESP32-S3 GPIO** (TASK-1686). The pin settings kept the ESP8266 range 0-16, so on an OTGW Classic with a LOLIN S3 Mini Pro the free holes D6-D8 (GPIO 39, 38, 37) could not be chosen for the 1-Wire bus. They now accept 0-21 and 26-48 (`settingGpioInRange()`; 22-25 do not exist), and REST announces a maximum of 48, which the settings page uses. Pins the board itself uses stay refused (`isBoardReservedPin`, TASK-1552); the defaults are unchanged. Test `tests/test_setting_gpio_range.py` (the S3 Mini Pro case fails on the old code).
- **Capture tool: Safari browser capture on macOS** (TASK-1708, PR #699 by Crash-Evans). On a Mac without Edge, Chrome or Chromium, `otgw_capture.py` now records the browser side through Apple's built-in `safaridriver` (W3C WebDriver, standard library only) instead of `Browser capture: skipped`. `--browser auto|chromium|safari` (`-Browser`; default `auto`: Chromium-family first, Safari only on macOS). Safari has no pre-load script, so a hook is injected after the page loads (and again after a reload): console output, errors, fetch/XHR timings and WebSocket events; earlier requests come from Resource Timing as `[res]` lines. Only requests to the gateway are listed. One-time Mac setup: Safari > Settings > Advanced > "Show features for web developers", Develop > Developer Settings > "Allow remote automation", and `safaridriver --enable`. Tested by the author on macOS 27.3 / Safari 27.3; not run on Windows (Robert, 2026-11-07).
- **Capture tool: it finds the gateways on the network and lets you pick one** (TASK-1690). Started without `--device`, `otgw_capture.py` sends one mDNS query for `_http._tcp` on every IPv4 interface (the firmware announces it in `startMDNS()`; WSL, Hyper-V and VPN adapters no longer hide the LAN), keeps the responders whose `GET /api/v2/device/info` answers like an OTGW and drops printers and smart plugs. Several gateways give a numbered list with hostname, IP, firmware and the hardware (`otgw32 OT-Direct`, `otgw-classic PIC`, or the PIC type on 1.x); the last-used host is the default and a typed host still works. One gateway is used without a prompt, but only after a second mDNS query also finds no other (on the bench 2 of 10 three-second rounds missed gateways, once leaving 1 of 4); the same second query runs when none answered. None found: the message `No OTGW answered on the network (mDNS)` and the manual host prompt with the saved host. `--discover` (`-Discover`) prints the list and exits without a capture (exit 1 when none answered); `--discover-seconds` sets the wait (default 3). `--device` and `--no-prompt` never search. The MQTT password: the REST API reports only its length (`password=N`), so with `N = 0` nothing is asked, and with `N > 0` the tool reads it from the gateway's own `/settings.ini` (the firmware serves it behind the admin password, ADR-056) when the length matches; a 401 or a length mismatch falls back to a saved password of that length or the prompt. The password is never printed or written into a capture. Standard library only: python-zeroconf 0.154.0 needs Python 3.11 and has no pure-Python wheel. Live on the bench LAN: 4 of 4 gateways (two 1.x, two 2.x) out of 10 `_http._tcp` responders. Dev only; the 1.x capture scripts are unchanged (Robert, 2026-11-07).

### Fixed
- **Web UI: the theme toggle says what it does** (TASK-1692). The toggle keeps its action label but drops `aria-pressed`, which told screen readers the opposite; its label and tooltip now say `Switch to light theme` or `Switch to dark theme`. The `darktheme` setting is hidden from the settings page, because the v2 UI never read it (the theme comes from the toggle or the OS); the key stays in REST and `settings.ini`. Test `tests/webui/theme-toggle-labels.test.mjs`.
- **REST: `C2=` and `H2=` are accepted on `/api/v2/otgw/command(s)`** (TASK-1709). The shape check demanded two letters before `=`, so the PIC commands `C2=` (CH2 setpoint) and `H2=` (CH2 enable) got HTTP 400 `Invalid command format`. The check is now `otgwCommandFormatOk()`: a letter, then a letter or a digit, then `=`. Digit-first and other prefixes stay rejected. Test `tests/test_rest_command_format.py` (20 cases; old code fails).
- **Capture tool (Windows): the launcher no longer uses PowerShell, which Windows Defender quarantined as a Trojan** (TASK-1711). A tester's Defender flagged `capture-mqtt-debug.bat` as "Trojan, Severe". When no Python 3.9+ is installed, the launcher downloads a portable Python; it did that with an inline PowerShell command (`-ExecutionPolicy Bypass`, `Net.WebClient`), the download-and-run pattern Defender inspects. It now uses the `curl.exe`, `certutil -hashfile` and `tar.exe` that ship with Windows 10 1803 and later (from System32, so Git's `tar` without zip support is never picked), and still checks the SHA-256 before unpacking; a mismatch deletes the zip and exits 1. Older Windows without `curl.exe` gets the advice to install Python. New host test `tests/test_capture_launcher_bat.py`. Dev only (Robert, 2026-11-07).
- **OT-Direct: a mode chosen in the settings takes effect at once** (TASK-1702, reported by tjfs). Before, a saved `OTDmode` only changed the stored value and the bus kept its mode until a reboot, so the monitor still showed `MODE: MASTER` after choosing Gateway. Every write of `OTDmode` (web UI, REST, MQTT) now sets the stored mode live on the loop task, through the same path as the `GW=` command; also when the value equals the stored one, so re-saving Gateway turns a boot auto-detected Master back into Gateway (Robert, 2026-11-07). The settings page shows `Running now: Master (no thermostat seen at boot)` with a `Switch to gateway` button when the bus runs another mode than the stored one. Tests `tests/test_otd_mode_live_apply.py` (old code: 5 of 7 fail; fix: OK) and `tests/webui/otd-mode-running-note.test.mjs` (old: 4 of 5 fail; fix: 5 of 5).
- **OT-Direct gateway mode: the gateway no longer sends a status message of its own while a thermostat is connected** (TASK-1701, reported by tjfs). The scheduler polled MsgID 0 every 800 ms with CH enable on between the thermostat's frames; with the thermostat sending CH off, the boiler followed whichever status came last and switched between heat demand and standby. As on the PIC, the boiler now gets only the thermostat's status (the `CH=` override of ADR-208 still applies to it). Without a thermostat, and in master mode, the gateway keeps its own MsgID 0. Test `tests/test_otd_gateway_own_status.py` (replay of the report: old code 568 CH changes in 6 minutes, fix 0).
- **OT-Direct auto-detect no longer saves the master mode it picks at boot** (TASK-1694, Robert's decision). With no thermostat heard in the 5 s boot window the unit runs in master mode for that boot only (`applyOTDirectMode()`); a user mode change still persists (`setOTDirectMode()`). Before, the saved master mode skipped auto-detect on every later boot, so a thermostat connected later was never relayed. A unit on which an older build saved master mode this way stays in master mode until the OT-Direct mode is set to gateway once. Test `tests/test_otd_autodetect_no_persist.py` (old code: 2 failures, 1 error; fix: OK).

### Changed
- **While SAT is enabled, no other channel may send central heating control commands** (TASK-1695, Robert's rule). Refused: `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=` and `TC=` (case-insensitive) from MQTT, REST, the boot commands and the OT-Direct command path, on the PIC command queue and on the OT-Direct handler alike. Free: `HW=`, `SW=`, `SH=` and every other command. SAT's own sends pass (every `addCommandToQueue()` call in `SAT*.ino` carries `satOwn = true`). With SAT off, everything is accepted again, also in OT-Direct master mode. "SAT enabled" is the existing rule `satOwnsControlSetpoint()`: the setting on, or the MQTT-loss fallback active. A refusal is logged on telnet (`CmdQueue: <command> refused, SAT is enabled ...`), counted in `GET /api/v2/sat/status` as `ext_cmd_refused` (since boot) and shown as `ext_cmd_last_refused` (last command text, at most 12 characters). Before, only `CS=` was refused. Port 25238 on the OTGW Classic is filtered per line while SAT is enabled (ADR-217): the bridge holds each inbound line until its CR, drops a blocked command, any line with a non-text byte (outside printable ASCII, CR and LF) and any line longer than 127 characters, and forwards every other line byte-identical; dropped lines are logged on telnet, blocked commands count in `ext_cmd_refused`, binary and overlong lines in the new `ext_bridge_dropped` of `GET /api/v2/sat/status`. With SAT off the port stays byte-transparent. A CR LF line end (Home Assistant, pyotgw) is handled like CR: the LF is forwarded at once and never starts a line. After one line is dropped as binary, the rest of that connection is dropped until it disconnects. A connection that sent binary data while SAT was off stays transparent until it disconnects, so a PIC upgrade already running is not cut into pieces when SAT turns on (for example through the MQTT fallback). A line the PIC transmit queue refuses counts as dropped. A binary PIC upgrade through OTmonitor over port 25238 therefore needs SAT disabled first. Gate test `tests/test_bridge25238_sat_filter.py` (old code: 12 of 15 cases fail; fix: all pass). Host test `tests/test_sat_command_delivery.py` (class `ExternalCvCommandsRefused`: the old code accepts `CH=0` on the PIC queue; the new code refuses all seven on both paths, and SAT's own, the free set and SAT-off pass).
- **OT-Direct master mode: central heating stays off until SAT or a `CS=` command sets a flow setpoint** (TASK-1684, Robert's decision). Master mode has no thermostat. In master mode the MsgID 0 master status the gateway sends to the boiler has CH enable (bit 0) off only when no CS override is active and SAT is not enabled; while SAT is enabled, bit 0 stays on, also during SAT's hand-back or before its first `CS=`. The DHW enable bit and the other bits are unchanged. When SAT, an external `CS=` or a thermostat write of MsgID 1 > 0 on the slave interface sets the override, bit 0 follows `CH=` as before; a later thermostat write of 0 is ignored. An external `CS=` must be repeated within 60 s: the master-mode override expires after 60 s (`OT_CSC2_EXPIRY_MS`), and then CH goes off when SAT is off. Gateway mode is unchanged, and so are auto-detect, the thermostat-timeout setback, and the MQTT commands `otgw32/room_temp` and `otgw32/room_setpoint`. Host test `test/host/test_override_reply.py` (suite 1684: the old code enqueues 12 MsgID 1 writes in 12 minutes and sends CH enable on, the new code neither).

### Removed
- **OT-Direct: the OT-Thing standalone controller is gone; SAT is the only temperature controller** (TASK-1684, Robert's decision; the controller came with TASK-183 and TASK-582). The fixed flow, the heating curve, the PI room compensation and the CH hysteresis only ran in master mode with SAT off: with the defaults they wrote a constant MsgID 1 = 45.0 C every 60 s (the injected `0x2D00` override of TASK-1681). Removed: the settings `OTDchmode`, `OTDflowtemp`, `OTDflowmax`, `OTDroomsetpoint`, `OTDgradient`, `OTDexponent`, `OTDoffset`, `OTDroomcomp`, `OTDkp`, `OTDki`, `OTDkboost`, `OTDhysteresisenable` and `OTDhysteresis` (REST `otdchmode` ... `otdhysteresisenable` in `/api/v2/settings`, the matching fields of `/api/v2/otdirect/settings` and `/api/v2/debug`, the Web UI fields and help texts), the field `ch_suspended` of `/api/v2/otdirect/status` and the retained MQTT topic `<prefix>/otgw32/ch_suspended`. An old `settings.ini` that still holds the keys loads without error; they drop out at the next save. `POST /api/v2/settings` with a removed name now answers 400 (unknown setting name); `POST /api/v2/otdirect/settings` ignores the removed arguments as it ignores any unknown one. The device empties the old retained `ch_suspended` topic on every discovery pass. `flash_otgw --migrate` accepts the 13 keys as missing after the restore. Kept: the ventilation settings, the fail-safe setback, `otgw32/room_temp`, `otgw32/room_setpoint` and the flame ratio metrics. Downgrade note: an older 2.x build falls back to its defaults (fixed flow 45 C) when the keys are not in `settings.ini`.

## [2.0.0-beta.118] - 2026-11-07

### Added
- **Diagnostic recorder (opt-in, off by default)** (TASK-1665, TASK-1666, ADR-213, ADR-214). A bounded ring in RAM (PSRAM when present) records OpenTherm frames, PIC and OT-Direct commands, MQTT, REST, weather, BLE, NTP and boot events. `POST /api/v2/diag/recording/start` and `/stop` control it, `GET /api/v2/diag/recording/status` reports it, and `GET /api/v2/diag/recording[?since=N]` downloads it as a binary file whose block range is fixed when the request starts. Secrets never enter the ring: passwords, keys, tokens, MQTT credentials, webhook URLs and BLE MAC addresses are recorded as set or empty, location is rounded to 0.1 degree, and secret-looking keys inside free-text values such as a webhook payload are blanked.
- **Heap dip snapshot in `/api/v2/device/info`** (TASK-1673). The loop task records, at each new lowest free heap, what holds memory: `hd_dip_free_heap`, `hd_dip_max_block`, `hd_dip_tx_bytes` and `hd_dip_tx_pcbs` (bytes and port-80 connections in the lwIP send queues, summed over the unsent and unacknowledged segments), `hd_dip_active_pcbs`, `hd_dip_timewait_pcbs`, `hd_dip_files` (admitted file streams), `hd_dip_rest` and `hd_dip_ws`.

### Changed
- **Web server: file requests wait in a bounded queue instead of being refused** (TASK-1659, ADR-212, PR #697 by André Brait). When both file-stream slots are busy, up to four file requests wait in arrival order for up to 10 s instead of getting 503; a fifth request, or one whose 10 s run out, gets 503 with `Retry-After: 1`. Limits are unchanged: two file streams, the REST gate and the connection cap. New counters in `/api/v2/device/info` and telnet: `hd_webfile_queued`, `hd_webfile_admitted`, `hd_webfile_cancelled`, `hd_webfile_timeout`, `hd_webfile_max_wait_ms`, `hd_webfile_pending`, `hd_webfile_pending_hwm`. PR #697 also made the page load its stylesheet, script and fonts natively (beta.109); the single gzipped page below replaced that page side in beta.111, and the queue stays as a safety net.
- **Web UI: each page is one gzipped file, so the UI loads in well under half the time** (TASK-1640, ADR-215, GitHub #692, by André Brait). The build inlines the stylesheets, `v2.js` and the fonts into `v2.html` and gzips it (`v2.html.gz`, 171 KB); FSexplorer becomes `FSexplorer.html.gz` (6 KB) with its own stylesheet inlined. Together they replace about 475 KB of separate minified files on LittleFS. The firmware update pages are gzipped into app flash (17 KB instead of 55 KB). Every page is served with `Content-Encoding: gzip` and an ETag, so a reload gets 304 and transfers only headers. Measured on an ESP32-S3 Combo (PR #697, before the send cap below): first load about 1.1 to 1.4 s instead of 2.9 to 4.2 s, no file 503s with two tabs open, and more free heap during the load. The page loaders (the sequential JavaScript loader and the native-loading diagnostics) are gone, and so are the routes `/v2.js`, `/v2-bundle.css`, `/fsexplorer.css`, `/fonts/*` and `/FSexplorer.png`; the server-side file queue (ADR-212) stays as a safety net. New firmware on a filesystem from before this change serves the plain `/v2.html` and `/FSexplorer.html` without `Content-Encoding`, and the upload prompt only appears when neither FSexplorer page exists, so `settings.ini` stays readable for `flash_otgw --migrate` (TASK-1674). Developers push changed pages to a running unit with `scripts/ota_flash.py --webui`; after such a push, reload with the cache bypassed (the ETag only changes with a filesystem image).
- **Web server: less heap per file stream, and each web connection's lwIP send queue capped at 2 x MSS** (TASK-1673, ADR-216). Two browser tabs loading at once drove the free heap of a bench unit without PSRAM to about 3 KB: two port-80 connections each held a full lwIP send queue (2 x 5,744 bytes). Each served file now opens with a 512-byte stdio buffer instead of the 4,096-byte LittleFS block; the file gate admits one stream instead of two when the free heap is below 24,000 bytes (besides the existing largest-block rule, which now only ever lowers the cap); and `webBeginRequest()` lowers each port-80 connection's `snd_buf` to `WEB_TCP_SEND_CAP` = 2,872 bytes through `platformTcpCapSendBuffer()`, under the TCP/IP core lock and only before anything is queued. Bench (two-tab load, reboot per run): median lowest free heap about 3.3 KB to about 14.5 KB, runs below 4 KB 2 of 3 to 1 of 6. Cost: page loads about 0.3 s slower (p50 1.4 to 1.5 s against 1.1 to 1.3 s). The worst case is not bounded (one run 3,252 bytes); the remaining transient is TASK-1679.
- **Capture tool: the MQTT broker comes from the gateway** (TASK-1677). `otgw_capture.py` reads `mqttenable`, `mqttbroker`, `mqttbrokerport` and `mqttuser` from `GET /api/v2/settings` and uses them without a prompt, printing `MQTT broker read from the gateway: ...`. An explicit `--broker` that differs from the gateway's is kept and reported with a WARNING; MQTT off or no broker on the gateway skips the MQTT stream with a message; a 401 (admin password), no answer or an unreadable answer falls back to the old prompt with a note. `--broker-port` defaults to the gateway's port, else 1883. The firmware never returns the MQTT password, so the tool still asks for it. A typed broker address that differed from the gateway's had left a 24 h field capture without MQTT data.

### Fixed
- **Free heap no longer drops about 470 bytes per hour while weather data is on** (TASK-1669). Each Open-Meteo fetch created and deleted its own FreeRTOS task, which lost about 130 bytes per fetch below our code. The fetch now runs on the persistent webhook task (`weatherWorkerPoll()` between queue waits of at most 500 ms), so no task is created per fetch; the webhook job moved off the task stack so the shared 8,192-byte stack keeps room for the fetch (+632 bytes .bss). Overnight on an OTGW Classic with an S3 Mini (beta.106): 14 h without a reboot, free heap slope -24 B/h (beta.95: about -470 B/h over 21 h).
- **OLED dark during the first-boot WiFi setup portal on a board without a PIC** (TASK-1678, reported by tjfs). On the combo image in auto board mode the pin map is the Classic one until the PIC probe after `startWiFi()`, so the 0x3C probe before the blocking setup portal looked only on the Classic I2C pins. `setup()` now calls `initOLEDBeforeDetect()`: when no display answers there, it looks once on the OT-Direct I2C pins (SDA 18, SCL 17), drives a display found there without its button (the Classic button pin is SDA on that bus), and otherwise puts Wire back on the live map. `applyResolvedComboPins()` re-inits the OLED with its button after detection. Nothing is persisted (ADR-201). Host test on the real code: red on the old code, green on the fix, red on a mutant that attaches the button. Not yet seen on a board with a display.

## [2.0.0-beta.105] - 2026-11-06

### Changed
- **SAT: a lit burner runs at least 180 s before the cold cutoff stops it** (TASK-1652, Sergeant D's choice). The latched cold cutoff is deferred while a lit PWM ON phase is younger than 180 s since ignition; other stop reasons act at once. Host test `tests/test_sat_cold_cut_min_burn.py` (old code: 4 failures). Bench: cutoff 180.04 s after PWM ON. Not tested with a real boiler or a heat pump.

### Fixed
- **MQTT: keep the last good broker address per name when a lookup fails, and close the old session on a failed rename** (TASK-1451, port of 1.x TASK-1250). Host test `test/host/test_mqtt_broker_address.py` (old code fails H2/H3/H5/H7). Bench: fallback within one 42 s cycle; a rename leaves no publish to the old broker.
- **MQTT: a publish refused while connected is logged as `packet not queued`, not as a false `TCP disconnected`** (TASK-1664). Host test `test/host/test_mqtt_print_error.py` (old code fails P1). Bench: an MQTT off/on cycle logs the real disconnect reason and no false `TCP disconnected`; the refused-publish line itself was not provoked on the bench.
- **Web UI: live values show a dash instead of invented sample values when data is missing** (TASK-1670). `v2.html` no longer ships mockup numbers, and the system-view ΔT falls back to a dash when flow or return is unknown. Test `tests/webui/no-sample-values.test.mjs` (old code: 2 failures).
- **SAT narration lines are no longer cut off** (TASK-1663). `SAT_NARRATE_BUF` 96 to 128; `tests/test_sat_narrate_fits.py` checks every narration format against the buffer (old code: two lines of 102 characters did not fit).

## [2.0.0-beta.99] - 2026-11-05

### Added
- **SAT asks the PIC for the boiler flow temperature when the thermostat never reads it** (TASK-1653). On a PIC board whose thermostat never reads MsgID 25, SAT sends `PM=25` itself: only after 300 s without a thermostat read of 25, when the flow value is at least 20 s old, when the PIC has a free slot, with at most one request outstanding and at least 20 s between requests. New MQTT topic `sat/pm25_no_slot` and new `pm25_*` fields in `GET /api/v2/sat/status` report a request the PIC did not answer. Host test `tests/test_sat_pm25_poll.py` (old code: 11 failures). Not verified with a thermostat that skips MsgID 25.

### Changed
- **SAT: derivative gain factor 0.063 instead of 0.07** (TASK-1656, decided by Sergeant D). `kd` is about 10 % lower at the same `kp`, so the derivative pull during a warm-up is about 10 % smaller. Deliberate deviation from the SAT reference code (0.07). Bench: `kd` 11854.08 at `kp` 22.4.

### Fixed
- **"No setup portal when Wi-Fi is down" also keeps the beta fallback access point closed** (TASK-1645). With `wifinoportal` on, the prerelease rule in `loopWifi()` that starts the fallback access point after 2 failed retries is skipped. Host test `tests/test_wifi_skip_portal.py` (old code: the access point opened with the setting on). Bench: no OTGW SSID for 5 minutes with the setting on; with it off the fallback access point appeared after about 2 minutes.

## [2.0.0-beta.95] - 2026-11-05

### Added
- **The gateway recovers from a WiFi link that stays connected but passes no traffic** (TASK-1450, port of 1.x TASK-1248, GH #682). The WiFi supervisor only acted when the link dropped, so a station that stayed associated with an IP while the access point or router dropped its traffic stayed off the network. The gateway now pings its default gateway (the router) three times every minute. When no ping is answered for 8 probes in a row (about 8 minutes), it forces a WiFi reconnect with the stored credentials, and if traffic still does not pass after another 8 probes, it restarts with the reason `WiFi: connected but no traffic` in `reboot_log.txt`. Guards: the check only arms once the router has answered a ping (a router that blocks ping never triggers it, a changed gateway address disarms it); no action while MQTT is connected, a REST request arrived within the last minute, or a port 25238 client sent data within the last minute; no probe while the heap is not healthy or a probe buffer cannot be allocated; off while Ethernet is the active link. After 3 such restarts it stops restarting and forces at most one reconnect every 15 minutes, until the link has stayed up for an hour; the count survives software restarts only. Prerelease builds that cannot reconnect go to their AP fallback as before. Host test `tests/test_wifi_deadlink.py` (drives the real `loopWifi()`; old code: no reconnect and no restart over 40 simulated minutes of a dead link).
- **Telnet and `/api/v2/device/info` show why and when WiFi dropped** (TASK-1446, TASK-1444, 1.x outage record port, GH #682). Until now a drop was only noticed by polling the link, with no reason, access point or duration. The gateway now records the WiFi connect and disconnect events: the access point and channel it joined, outages and disconnect events since boot, and for the last drop the first and last reason code with its name (e.g. `2 AUTH_EXPIRE`, `200 BEACON_TIMEOUT`), the access point and channel left, the number of events, how long it lasted and how long ago it started. Repeated disconnect events while the driver retries count as one outage. Drops the firmware causes itself (switching to Ethernet, the dead-link reconnect, the beta AP fallback retry timeout) are marked as self-caused and not counted as outages. The telnet banner gets a `Link :` and a `Drop :` line, the log gets `WiFi: link lost, reason ...` and `WiFi: joined AP ... after N s` lines, and device/info gets 14 always-present keys (`wifi_ap_bssid`, `wifi_ap_channel`, `wifi_outages`, `wifi_disconnect_events` and ten `wifi_drop_*` keys). Host test `tests/test_wifi_link_record.py` (compiles the real record; old code: all 15 cases fail).
- **After a WiFi restart the gateway no longer waits in the config portal for an access point that is still away** (TASK-1455, ADR-211, 1.x skip-portal port). When the WiFi supervisor restarted the gateway (`WiFi: too many reconnect failures` or `WiFi: connected but no traffic`) and the access point was still away after the 120 s connect window, a release build opened the WiFiManager config portal for 240 s. WiFiManager switches the station off while the portal runs, so the gateway could not rejoin a returning access point until the portal timed out and restarted it again. A prerelease build went to its AP fallback, which retries the saved network only every 5 minutes. Now such a restart leaves a one-boot mark in RTC memory (no flash write). On that boot the gateway skips the portal and the AP fallback, finishes start-up without WiFi (log line `skipping the config portal; loopWifi keeps retrying`) and retries the saved network every 30 s. A prerelease build still starts its AP fallback after 2 failed retries. A power cycle, a first install without credentials, the triple reset and every other restart still open the portal. Units with Ethernet as the active link are unchanged. Host test `tests/test_wifi_skip_portal.py` (compiles the real `startWiFi()` and `loopWifi()`; old code: the marked boot opens the portal and restarts, and the restarts leave no mark).
- **Setting to switch the telnet debug console (port 23) off** (TASK-1644, GitHub #154). New setting `telnetenabled` (Settings, System: "Telnet debug console"), on by default. Port 23 has no login and its keys can switch the GPIO output. Off closes the port at once and drops a connected client, without a reboot. Switching it on again re-opens port 23; because the network stack can hold the closed port for about 2 minutes (TIME_WAIT, the async TCP server binds without address reuse), the gateway retries the listen every 10 s for up to 3 minutes after such a re-enable. Host test `tests/test_telnet_console_setting.py` (old code: the TIME_WAIT cases fail).
- **Opt-in setting: no WiFi setup portal at boot when the saved WiFi is only unreachable** (TASK-1645, GitHub #154, #131). New setting `wifinoportal` (settings.ini `WifiNoPortal`; Settings, Network, Wi-Fi: "No setup portal when Wi-Fi is down"), off by default, applied from the next boot. With it on, every boot that has saved credentials but cannot reach the network skips the WiFiManager portal and the beta boot-time AP fallback, finishes start-up offline and retries every 30 s; the OLED shows "Triple reset to reconfigure WiFi" while offline. No saved credentials and the triple reset still open the portal. Known limit in this build: a prerelease build still starts its AP fallback after 2 failed retries in `loopWifi()`.

### Changed

- **Home Assistant: the SAT zone and PV-boost entities get readable names** (TASK-1608, PR #693 by André Brait). Names are spaced and no longer carry the hostname, for example `SAT Zone 1 Active`; entity ids, unique ids and topics are unchanged, only the display name in HA changes.
- **About 9 KB smaller firmware** (TASK-1639, GitHub #694 by André Brait). The 19 `sscanf` calls, all with integer formats, use newlib's integer-only `siscanf`, so the floating point scanner is no longer linked. App image 2,158,720 -> 2,149,424 B at beta.89 (that build also holds TASK-1645). Host test `tests/test_no_float_sscanf.py` (red on the old code); on the bench the PIC frame decode, the PIC version and the boot counter are unchanged.
- **Settings help texts trimmed to fit their flash budget** (TASK-1646). 18,939 -> 18,365 B, under the 18 KB guard of `tests/webui/settings-help.test.mjs`; all 180 settings keep a help text.

### Fixed

- **Web UI: the flow dots on the Connection map loop without a jump** (TASK-1609, PR #695 by André Brait). They use their own keyframes matched to their dash pattern.
- **Web UI: no unstyled first paint** (TASK-1643, reported by André Brait). `v2-bundle.css` is now a render-blocking `<link>` in the head, with an `onerror` re-add (8 retries, 200 to 1600 ms) and `v2.js` started from the stylesheet's `onload`. Before, the script-inserted stylesheet let the browser paint the page unstyled first. Test `tests/webui/v2-css-render-blocking.test.mjs` (old `v2.html`: the render-blocking check fails).
- **Web UI: the graph keeps history from before a device reboot** (TASK-1306). A reload of the graph history (every 10 minutes) replaced all earlier records with the device response; after a device reboot the device holds only the slots since that reboot, so an open Graph page lost everything older. History that ends before the oldest slot of the response now stays. Test `tests/webui/graph-history-merge.test.mjs`.
- **OpenTherm support maps count only real boiler and thermostat frames** (TASK-1391, TASK-1612). A PIC-built `A` frame (the PIC's own answer to the thermostat, for a request the boiler may never have seen) counted as boiler evidence, and the gateway's own `R` requests counted as thermostat requests, so a msgid could be marked unsupported by a boiler that never received it. Only `B` frames feed the boiler maps and only `T` frames the thermostat maps now. Host test `tests/test_boiler_support_bitmap_b_only.py` (2 of 8 red on the old code). The boiler file `ot-boiler.json` moves to format 3 and the thermostat file `ot-thermo.json` to format 2; files in the old formats are not loaded, so both maps start empty once after the update and relearn from live traffic, and the retained `otgw-firmware/boiler/unsupported_msgids` value topic is republished empty until then.
- **Telnet action keys wait until setup() is done** (TASK-1395). The telnet input callback runs on the async TCP task; a key such as `q` (reload settings) ran next to `setup()` and interleaved its output with the boot log. Until `Setup finished!` action keys are refused with a one-line message; the debug toggles and `h` still work.
- **Replay: a replayed MsgID 27 no longer stamps the boiler outside temperature age** (TASK-1649). SAT treats the boiler's outside temperature as fresh only after a live Read-Ack; the replayed value itself is still published. Host test `test/host/test_replay_frame_guards.py`.
- **Replay on OT-Direct: a replayed PIC start-up banner no longer calls `satNotifyPicRestart()`** (TASK-1650). There is no PIC on OT-Direct, so SAT no longer resends its `MM=`/`CH=` for such a line; on a PIC board a banner still triggers the resend. Same host test.

### Clarified (no code change)

- **SAT cycle statistics: hot-water flame cycles count in the 4 h and 24 h windows** (TASK-1512). This matches thermo-nova and Sergeant D's decision (entry 268); the field numbers that raised the question are the intended behaviour. Test `tests/test_sat_telemetry_wire.py`.

## [2.0.0-beta.77] - 2026-11-04

### Added

- **Replay honours the recorded frame gaps of `otframes.log`** (TASK-1508, ADR-209). A line of `/otgw_simulation.log` in the `otframes.log` layout (host time, device time, source letter, frame; tab separated) is dispatched once the recorded device-time gap to the previous line has elapsed (clamped to 0..60 s) instead of every 750 ms. Bare-frame files and the built-in fixture keep the 750 ms interval; `#` note lines are skipped; `GET /api/v2/simulate` reports `timing` (`timed` or `fixed`). Host test `tests/test_replay_timing.py` (old code: timed cases fail with 750 ms and an unparsed tab line; new: all pass).
- **`GET /api/v2/device/coredump` downloads the stored ESP32 core dump** (TASK-1560, ADR-210). A field tester can fetch the ELF core dump from the coredump partition without USB and send it for an offline decode with `esp-coredump` against the matching `.elf`. Admin route (HTTP Basic Auth plus the same-origin check, ADR-056; open while no admin password is set). Streamed from flash in the server's chunks, no RAM copy; 404 when no valid dump is stored. The attachment is named after the dump's own app ELF SHA256 (`otgw-coredump-app-<first 9 hex>.bin`, plus an `X-Coredump-App-Sha256` header), because the stored dump is usually from an older build than the running one; the matching `.elf` is the one whose `sha256sum` starts with that prefix. The capture tool (`otgw_capture.py`) fetches the dump at the end of a capture into `coredump-<run>.bin` (skip with `--skip-coredump`).

### Fixed

- **A gateway with no internet access could restart every few minutes; it no longer does** (TASK-1605). With the internet blocked but the local DNS server still answering, bench unit .63 crashed every 5 minutes. The first hostname lookup after boot (SAT weather, MQTT broker by name, PIC update check, webhook by name) went through the framework's `hostByName()`, which clears the DNS cache without the network stack's lock. A pending lookup of the NTP server then ran its callback on the wrong task and the stack's own check stopped the firmware. Hostnames are now resolved with a new platform shim `platformResolveHost()` (IPv4, `lwip_getaddrinfo`, which takes the lock and never clears the cache), and each HTTP request connects to that IP before it is sent; the `Host:` header still carries the name. A failed lookup still waits for the DNS timeouts, about 7 s per configured DNS server. The webhook now connects to the exact address its local-network check approved. Gate test `tests/test_no_hostbyname.py` (old code: the source gate and the weather connect-order cases fail; new: all pass).
- **The SAT weather fetch no longer stalls the loop task, and the PIC refresh stops after a failed update check** (TASK-1604, TASK-1471 R1 and R2). With the internet blocked, the Open-Meteo GET ran on the loop task and blocked it for the DNS lookup plus a 5 s connect timeout at +300/360/480/720/1200 s after boot. The GET, the parse and the DNS lookup now run on a one-shot worker task (8 KB stack, as the webhook task), with a 2 s connect timeout; the loop task only starts it (never a second one, never at critical heap) and copies the finished result into the SAT weather state on its next pass. The first-fetch backoff (60 s, doubling to the poll interval) and the published topics are unchanged. `refreshpic()` returned a GET after a failed HEAD (empty version) and could stall the loop a second time, up to the 30 s watchdog; it now stops with one log line. Host test `tests/test_weather_worker_handoff.py` (old code: all 10 cases fail; new: all pass).
- **SAT: all state topics reach Home Assistant again right after its restart** (TASK-1603). The non-retained SAT topics (`window_open`, `pressure_drop_rate`, `requested_setpoint` and about 55 more) showed `unknown` in HA for up to the ~5 minute heartbeat, because the ADR-174 republish on `homeassistant/status` online only reset the retained core shadows. Every SAT change-shadow now carries an epoch; `satRepublishCoreState()` increments it and each helper sends its topic once on the next pass (the outbox gate still applies). Topics stay `retain=false`; the shadows do not grow.
- **SAT: the unchanged MM=/CH= (and Immergas TP=) repair resend now goes out once a minute, not every 90 s** (TASK-1602, entry 239). The send stamp is taken a few ms after the 30 s control tick, so the 60 s tick saw 59 99x ms and the repair waited for the 90 s tick. The repair is now due from 59 s on, so the first tick at or after 60 s sends it; the on-change send is unchanged.
- **PIC command queue: a client that repeats a command faster than its delay is no longer starved, and `PR=A` / `PR=B` both go out** (TASK-1571, Robert 2026-11-04). A command whose two-letter prefix was already queued replaced the entry and re-armed its due time, so 120 x `PR=A` every 200 ms produced one send in total. The updated entry now keeps the earliest due time (the newest text still wins), so the same command reaches the PIC about once per second. `PR=` is unique per value like `PM=` and `TP=`: only an exact repeat coalesces.
- **The PIC-flash progress LEDs now light during a PIC flash on the ESP32-S3 boards** (TASK-1218). The firmware drove the LEDs with `digitalWrite`, but their pins are attached to LEDC, and arduino-esp32 3.x refuses `digitalWrite` on such a pin (`IO n is not set as GPIO`), so the LEDs never changed. LED1 at flash start now goes through `setLed()` (`ledcWrite` on LEDC boards, `digitalWrite` elsewhere), and `OTGWSerial` has a new optional `registerLedCallback()` that routes its progress-LED writes to the same `setLed()`; without a callback it still uses `digitalWrite`. Host test `test/host/test_pic_led_ledc.py` (old code: LEDC cases L1 and L2 fail with refused writes, plain-GPIO control passes; new: all pass).
- **Combo: forced OT-Direct on an S3 Mini Pro resets the PIC on GPIO 40, not GPIO 12** (TASK-1402). Mode 2 resolved the OTGW32 pin map, so the TASK-1031 recovery probe pulsed GPIO 12 (the Pro's I2C SDA). It now uses the Pro reset pin when the IMU probe found a Pro. Other modes unchanged. Host test `tests/test_pic_rst_pin.py`.

### Changed

- **SAT: a flame that already burns when SAT starts has an unknown first off gap, left out of the 4 h average off gap and the duty EMA** (TASK-1412.15, Robert's decision, entry 266). Before, the first cycle stored the time since start as its off gap, as if the flame had been out that long; thermo-nova uses `None` (`cycles/tracker.py:144-145`). With the flame off at start the measured lower bound stays.
- **SAT: `mod_suppressed` is true while SAT suppresses modulation** (TASK-1412.15, Robert's decision, entry 267). It follows the PWM ON phase after the hold (CS = flow minus the suppression offset) in MQTT, REST and the debug output; before, it was only ever false.
- **SAT: the 4 h and 24 h duty is flame-on seconds divided by the window length** (TASK-1412.15, Robert's decision, entry 268, as thermo-nova `cycles/history.py:209-216`). Every flame counts, hot water included, and SAT running for less than the window still divides by the full window, so the first hours read low. Before: on / (on + off gap) over the cycles.
- **SAT: `current_modulation` shows 100 while the last MM sent is `MM=T`** (TASK-1412.15, Robert's decision, entry 269). At the maximum PWM duty SAT sends `MM=T`; the published value used to be the 0 that `satComputeMM()` gives a gas boiler in PWM. No new topic.
- **OT-Direct gateway mode: a held CS override now also sets the CH enable bit of the thermostat's relayed MsgID 0** (TASK-1600, ADR-208). The gateway's own status frame already followed `CH=`; the thermostat's frame reached the boiler with the thermostat's own bit, so SAT's CH=0 (cold cutoff, PWM OFF) was not reliably honoured with a thermostat attached. While any `CS=` override is held, bit 0 of the relayed master status follows `CH=` (parity recomputed, other bits and the low byte unchanged), and the thermostat gets the boiler's slave status with its own master status back, as the PIC does. Without a CS override nothing changes. Host test `tests/test_otd_status_relay.py` (old code: 4 of 9 fail; new: all pass). Not yet seen on a bench with a thermostat.
- **SAT: a cold-cutoff tick no longer counts a phantom PWM start** (TASK-1515, Robert's decision, entry 260). While the cold cutoff is latched the PWM schedule is skipped, as thermo-nova's heater-OFF branch makes no `pwm.update` (`heating_control.py:202-234`). Before, a boiler with a cool flow could begin an ON phase on that tick and put a start into the sliding-hour ring, which then blocked a real start (the ring itself is still not cleared, entry 127). Host test `tests/test_sat_pwm_start_limit.py` (old code: an ON phase and 2 counted starts at a requested setpoint of 28.0; new: none; a normal PWM tick unchanged).
- **PIC boards: the boot PM chain (PM=3/15/48) runs at every boot, also with SAT disabled** (TASK-1384, Robert's decision, entry 261). MsgID 3 (the low-load permission) is now known before SAT is enabled later or an MQTT takeover, as thermo-nova asks all three at coordinator load (`opentherm.py:166-172`). OT-Direct is unchanged (it polls these IDs itself). Host test `tests/test_pic_pm_chain.py` (old code: PIC with SAT disabled sends nothing).
- **SAT: in the first minutes without a return temperature the flame-off hold keeps the previous CS** (TASK-1412.12, Conf-1371, Robert's decision, entry 263). Until a MsgID 28 answer or a board reading arrives, and for the first 5 minutes after boot, the hold was the return temperature 0 + 18, floored to the cold setpoint (28.2 or 21), which hit every boiler. It now keeps the previous CS as thermo-nova does (`heating_control.py:392-395`). The 5-minute rule for a boiler without a return temperature (entry 217) and the `MI=500` debounce (entry 141) are unchanged. Host test `tests/test_sat_no_return_startup.py` (old code: 28.2 instead of the previous CS).
- **Heating curve rounded to 0.1 C** (TASK-1360, entry 257). `satCalcHeatingCurve()` and the v2 UI copy round the curve value to one decimal as thermo-nova `heating_curve.py:39`; zones use the same. The effect on the requested setpoint is at most 0.05 C. Host test `tests/test_sat_status_display.py` (old code: 2 failures).
- **Boiler status `stalled_ignition` forgets a last cycle older than 6 h and compares with `>=`** (TASK-1356, entry 258). The stall threshold max(600 s, 3 x last cycle) uses the last cycle only while it ended less than 6 h ago, as thermo-nova `device/status.py:157-168` and `cycles/history.py:48-57`. Display only (`sat/boiler_status`). Host test `tests/test_sat_status_display.py` (old code: 2 failures).
- **Boiler status `overshoot_cooling` follows thermo-nova's flame-off latch** (TASK-1361, entry 259). The status is latched at the flame-off edge when the flow was at least 3.0 C above the setpoint (skipped when that setpoint was below the cold setpoint) and shows while the flow stays above the setpoint. Before, a live test flow > setpoint + 2.0 showed `overshoot_cooling` in every PWM OFF phase and in the cold cutoff (setpoint 10) and hid `post_cycle`, `anti_cycling` and `stalled_ignition`. Display only (`sat/boiler_status`, REST, telnet); control does not read it. Host test `tests/test_sat_status_display.py` (old code: 3 failures).

## [2.0.0-beta.62] - 2026-11-04

### Added

- **reboot_log.txt names why the gateway restarted itself** (TASK-1447, port of 1.x TASK-1247, GH #682). Every planned restart was logged as the same `reboot cause: Software reset (3)`, because `doRestart()` threw its reason away. The reason is now kept in RTC memory (`RTC_NOINIT_ATTR`, no flash write) and the next boot appends it: `reboot cause: Software reset (3) - [nightly] scheduled restart`. The record is taken and cleared at the top of `setup()`, so a reason is reported once; it counts only when the reset was a software restart, so a power-on, panic or watchdog reset shows none. A config-portal timeout passes on the reason of the restart that started the chain instead of overwriting it. Line format unchanged. After an OTA handover through the safeboot app the reason may be absent (never wrong). Host test `tests/test_reboot_reason.py` (old code: the reason store does not exist, the test errors).

### Changed

- **BLE discovery: RSSI has a unit and `sat/ble_temp_valid` is a binary sensor** (TASK-1462). `sat/ble_sensor_rssi` is announced with unit `dBm` and device_class `signal_strength`. `sat/ble_temp_valid` (published `true`/`false`) is announced as a `binary_sensor` instead of a sensor, and the retained config of the old sensor entity (`sensor/<node>/sat_sat_ble_temp_valid`) is emptied. In Home Assistant the old `sensor` entity disappears and a new `binary_sensor` appears (new entity id and history; automations on the old sensor need the new entity). The MQTT state topics are unchanged. Host test `tests/test_ble_discovery_1462.py` (old code: 4 failures, new: 0).

## [2.0.0-beta.60] - 2026-11-03

### Changed

- **SAT: PWM ends and goes continuous when the request reaches the maximum it is clamped to** (TASK-1591, Sergeant D entry 256). The rule compared with the user ceiling, so an installer MaxTSet below it (for example 55 against a default 62) never ended PWM at the maximum. It now compares with `satEffectiveMaxSetpoint()`. The curve-tune clamp is unchanged (entry 256, open). Host test `test_1591_*` in `tests/test_sat_max_tset.py`.
- **Monitor graph: after a reload the 24 h device history shows the room-temperature dropout** (TASK-1578). A history slot taken while SAT reports `room_temp_lost`, or while MsgID 24 has been silent for more than 270 s, now stores no value for the room (JSON `null`, same slot format, 14 B) instead of the last reading; the v2 UI draws those slots as the TASK-1546 interruption. Host test `tests/test_graph_history.cpp` (old code: does not compile, no `graphHistEncRoom`), browser test `tests/webui/graph-room-dropout.test.mjs` scenario 5 (old v2.js: 2 failures).
- **SAT log: SATTICK shows the return source** (TASK-1590). New field `rsrc=OT|BRD|-` after `rage`: `OT` a fresh MsgID 28 feed, `BRD` only the PIC board sensor (PR=E), `-` none. A boiler that answers MsgID 28 Unknown-DataID no longer reads as having no return in the log (`rc=U rage=4294967295` while the board sensor supplies `ret`). Logging only, no control change. `scripts/sat_log_to_csv.py` and `docs/sat/sat-log-format.md` updated; host test `tests/test_sat_flow_return_validity.py` `test_return_source_*`.
- **SAT: a missing flow temperature clears the sustained overshoot and underheat starts inside the switches** (TASK-1428, Sergeant D entry 218; thermo-nova `heating_control.py:284-286`, `:333-335`). `satCycleCheckPwmExits()` counted the 0.0 of a missing flow (never received, Data-Invalid, Unknown-DataID or older than 60 s) as a very low flow and kept the 180 s underheat timer running on it; it now clears the start, and `satCycleCheckOvershootSwitch()` clears its start explicitly. In the control loop the PWM schedule already reset PWM on a missing flow, so the observable behaviour of a running unit is unchanged; the fix closes the gap for any caller of the exits. Host tests `tests/test_sat_overshoot_sustain.py` `test_missing_flow_*` (the old code: 3 failures, new: 0).
- **SAT: the sustained-switch timing contract is tested at every control tick from 10 s to 300 s** (TASK-1412.8, entries 86, 88, 95, 109, 134). LL-004 and LL-020b in `tests/test_sat_lowload_contract.py` now check the overshoot (60 s), underheat (180 s) and saturation (300 s) switches against the elapsed-time contract at 10, 30, 60, 90, 120 and 300 s, with delayed ticks and a millis() wrap inside the timer; `tests/test_sat_pwm_override.py` checks that the switch or exit tick sends the new mode's setpoint at 10 s to 120 s ticks. No firmware behaviour change.
- **SAT shows whether the boiler accepted its Max flow setpoint (`SH=`)** (TASK-1412.13, Sergeant D entry 252). The boiler's answer to the MsgID 57 write is observed: Write-Ack is accepted, Data-Invalid or Unknown-DataID is rejected. New diagnostic MQTT topic `sat/sh_rejected` (Home Assistant binary_sensor, problem) and `sh_write` (`unknown`, `accepted`, `rejected`) in `GET /api/v2/sat/status`. SAT keeps sending `SH=` as before; the verdict is not stored.
- **SAT: the cycle verdict switches PWM on or off at flame off, as thermo-nova `on_cycle_end`** (TASK-1331, Sergeant D entries 15 and 18). A completed continuous cycle classified OVERSHOOT (margin 2.0) now enters PWM at once instead of waiting for 60 s of sustained overshoot, and a completed PWM cycle classified underheat returns to continuous (`pwm.py:219-227`). The setting-free switch goes through the same boiler permission as every other PWM entry (MsgID 3 HB bit 4): a refusal keeps SAT in continuous and shows as `pwm_veto_path` 5. Start limits, heat-pump minimum OFF, hot-water pause and cold cutoff apply as for any PWM entry.
- **SAT cycle classifier: a flame with fewer than 3 samples is not a cycle, and the flame-on sample counts, as thermo-nova** (TASK-1588, Sergeant D entry 249). A 1 or 2 second flame no longer produces an `insufficient` cycle: it is not recorded (`tracker.py:98-100`), so the cycle count (`cycle_count`), the last cycle values (`sat/cycle_class`, kind, duration, fractions), the EMA fractions and the 4 h / 24 h windows stay as they were. The `insufficient` value of `sat/cycle_class` therefore no longer appears for short flames. The flame-on second is now the first sample of the burn (`tracker.py:71-72`), which shifts the 80 % CH/DHW kind fractions, the 3-sample minimum and the warm-up exclusion by one sample.
- **SAT cycle classifier: the tail percentiles interpolate between the two neighbouring values, as thermo-nova** (TASK-1586, Sergeant D entry 248). The control-setpoint error p50/p90, the requested-setpoint p50 and the p90 of the requested-setpoint error over the tail, and the tail flow p10/p50/p90 now follow `percentile_interpolated` (`helpers.py:185-202`) instead of taking the lower neighbour, so a verdict on a tail whose p90 falls between two values can change (for example a p90 of 2.15 instead of 1.5 against the 2.0 margin). One shared helper, no extra RAM; the int16 rings keep their hundredths resolution.
- **SAT cycle classifier: the requested setpoint is recorded per tail second, as thermo-nova** (TASK-1585, Sergeant D entry 245). The PWM underheat test uses the p90 of flow minus the requested setpoint over the tail, and the cold check of a PWM or continuous underheat uses the tail median (p50) of the requested setpoint (`tracker.py:273-277`, `classifier.py:81-86`), instead of one snapshot at flame-off. A requested setpoint raised, lowered or lost in the last minutes of a burn no longer decides the class alone. Costs 360 B of static RAM (one `int16` per tail sample).
- **SAT sends `MM=T` at the maximum PWM duty** (TASK-1581, Sergeant D entries 242, 243, 246). While the PWM duty is at its maximum (range 5) SAT releases its own max-modulation override as the step into continuous mode (an Immergas gets `TP=11:12=80` before it); below the maximum it sends its own `MM=` again. The `SATTICK` log line shows `mm=T`.
- **SAT cycle classifier: the tail percentiles skip the warm-up of the burn, as thermo-nova** (TASK-1584, Sergeant D entry 244). The tail starts after `min(60 s, 25 % of the burn)` and is the last 180 s after that (`tracker.py:113-116`), so the first seconds of a burn shorter than 240 s no longer count as overshoot or underheat. No extra RAM (the tail ring is trimmed at flame-off). Host tests `tests/test_sat_cycle_classifier.py` (old code: 1 failure, new: 0) and `tests/test_sat_classifier_parity.py` (old: 3 failures, new: 0; scenario `warmup_high_flow_short_cycle` now agrees with the real thermo-nova).
- **WiFi: every connect and reconnect joins the strongest access point of the SSID** (TASK-1397). The default fast scan joined the first AP it found, so a unit could stay at -84 dBm next to a stronger AP of the same SSID. `platformWifiPreferStrongestAp()` now sets an all-channel scan sorted by signal before each `WiFi.begin()` and in the stored driver config, so SDK auto-reconnect uses it too. A (re)connect takes about 1-2 s longer. No roaming while connected. Host test `tests/test_wifi_strongest_ap.py` (old code: 3 failures, new: 0).
- **Switching SAT off gives the boiler its own max CH and DHW setpoints back and clears a pushed room setpoint** (TASK-1541, Sergeant D entry 240). After `CS=0`, `CH=1`, `MM=T` the hand-back sends `SH=` and `SW=` with the values the boiler showed before SAT's first `SH=`/`SW=`, then `TC=0` when SAT pushed a thermostat setpoint. Applies to a user switch-off, a lifted MQTT takeover and a safety trip; an OpenTherm loss, a missing outside temperature and a flash keep SAT enabled and restore nothing. `TP=` and `MI=` stay as SAT left them. Host test `tests/test_sat_disable_handback.py` (the old code: 11 failures).
- **SAT checks the age and validity of the boiler flow and return temperature** (TASK-1412.5; Sergeant D entries 217, 218, 241). A flow temperature (MsgID 25) without a valid boiler reply for 60 s (Data-Invalid, Unknown-DataID, no reply, or older) now counts as missing: PWM goes idle and SAT sends the continuous setpoint, even while the link is alive. A return temperature (MsgID 28) invalid or absent for 5 minutes counts as no return temperature, so the flow + 18 start-up of a boiler without a return applies. Both on the PIC and on OT-Direct; the SAT log line `SATTICK` gets `fc=`, `fage=`, `rc=` and `rage=` (class and sample age). Host test `tests/test_sat_flow_return_validity.py` (the old code keeps a stale flow). The 60 / 180 / 300 s sustained-switch timers already reset on a missing flow through the tick order (TASK-1428 adds the check inside the timers).

### Fixed

- **REST: a POST without a raw body no longer reads the previous request's body** (TASK-1565). A form-encoded POST (curl `-d` default) right after a JSON POST got the earlier body (`POST /api/v2/sat/settings/control_mode` with `pwm` returned value `18.5`): the async server parses a form-encoded body as parameters and never captures it, and the next request allocated at the freed address of the previous one passed the owner check. The captured body is now released when its request ends. Such a form-encoded call gets `400 Missing value`; raw `application/json` and plain `text/plain` bodies work as before. beta.60: the body is released from the same disconnect callback as the REST/file gate slots (the gate replaced the beta.58 callback on the device).
- **OT-Direct: a write the command ring refused is no longer reported as delivered** (TASK-1593, Robert 2026-11-03). `handleOTDirectCommand()` now returns whether it accepted the command and `addCommandToQueue()` answers `Dropped` instead of an unconditional `Sent`. With the 12-slot ring full, SAT's `CS=` or `MM=` was cached as delivered and only recovered by the 5 s CS resend or the 60 s MM repair; now SAT keeps its cache uncommitted and retries on the next tick. A pending frame for the same MsgID is still replaced in place and accepted. Host tests `tests/test_sat_command_delivery.py` `OtDirectRefusal` on the real ring, CS=/MM= branches and queue code (old code: 2 failures, `Sent` with the cache committed; new: 0); the LL-013b contract test passes.
- **MQTT `MaxRelModLevelSetting/override` shows the active `MM=` value, as a percentage in Home Assistant** (TASK-1389). The topic published `0.00` every minute, also after `MM=100`: the Write-Ack data byte of MsgID 14 (undefined by the spec) was stored over the real value, and the substituted write was never read. It now carries the value the PIC applies (e.g. `100.00`), and its discovery declares unit `%` instead of device class temperature and `°C`. The Home Assistant entity changes unit, so its long-term statistics history may reset.
- **Web UI Monitor > Connection: node text stays inside its box** (TASK-1427). The Thermostat and Boiler boxes are wider, so "master · seen 125s ago" no longer runs past them, and the "Broker → HA" and "This browser" labels are right-aligned inside the diagram instead of being cut off at its edge. The MQTT and live link labels move clear of their links. Browser test `tests/webui/connection-map-text-fits.test.mjs` (1343, 1280 and 375 px).
- **Web UI Home: neutral wording for heat pumps and tanks** (TASK-1392). With heating source heat pump, or a boiler reporting a DHW storage tank (MsgID 3 HB bit 3), the status line reads "Hot water demand · charging the tank" (the At-a-glance state reads "charging") instead of "Hot water running · tap open"; gas boilers keep the old text. The "RADIATORS" label under the room is now "SPACE HEATING". Browser test `tests/webui/home-heatpump-wording.test.mjs`.
- **Web UI Settings: the REBOOT badge explains itself and no longer looks clickable** (TASK-1398). The orange badge on reboot-sensitive categories (Network) has a tooltip and aria-label ("Changes in this category take effect after a reboot") and a default cursor. Rail and cards are unchanged. Browser test `tests/webui/settings-reboot-badge.test.mjs`.

## [2.0.0-beta.38] - 2026-11-03

### Changed

- **PIC command queue: a command the bench simulation holds back is no longer reported as dropped** (TASK-1580). With `satsimulation` or the OTGW serial replay on, `sendPICSerial()` keeps every command off the PIC, but the queue still retried the once-a-minute `PR=M` five times and published `command_dropped` every minute, which latched `command_retry_exceeded` ON; the held-back command also blocked the echo-paced queue until the echo timeout. `sendPICSerial()` now returns false when it held a command back and the queue consumes the entry without retry, drop report or flag change. Host test `tests/test_pic_pm_chain.py` (old code: 2 failures, new: 0 of 32). Simulation off is unchanged.
- **Home Assistant: SAT health, sync, window and fault flags become entities** (TASK-1490, TASK-1486 audit sections 1 and 2). New binary sensors `sat/device_health`, `cycle_health`, `pressure_health`, `setpoint_sync`, `modulation_sync`, `ch_sync` (problem, diagnostic, ON = problem), `sat/window_open` (window) and `sat/fallback_active`, `room_temp_lost`, `ot_link_lost`, `push_refused` (problem, diagnostic). New sensors `sat/requested_setpoint` (°C), `sat/heating_curve_recommendation`, `sat/manufacturer` and `sat/pressure_drop_rate` (bar/h). New switch `sat_enabled` (SAT on/off) and select `sat_preset`. Also fixes a missing `break` that made the curve self-tune switch also announce the fireplace switch. Host test `tests/test_sat_health_discovery.py` (old code: 18 failures, new: 0).
- **Web UI graph: a room temperature dropout is an interruption line, not a held value** (TASK-1546). While the room temperature is not valid (SAT on: `sat/status` `room_temp_lost`; SAT off: no MsgID 24 for 270 s) the Monitor > Graph room line stops and a dotted pink line runs along the bottom of the plot; the CSV export writes an empty room value for those samples. Before, the graph kept drawing the last reading (gruijter's unplugged thermostat showed 19.34 C for an hour). The 24 h history the gateway keeps on its own is unchanged and still holds the last value. Browser test `tests/webui/graph-room-dropout.test.mjs` (old page: 6 failures, new: 0).
- **SAT page: one "PWM cycle length" field in minutes for every appliance type** (TASK-1550). Gas and Auto choose 20 min (3 per hour, default) or 15 min (4 per hour), heat pumps 30 (default), 40 or 60 min, hybrids 30 or 40 min; the tooltip names the range of the chosen type, and the old "minimum on time" hint is gone. Stored settings, REST and settings.ini are unchanged (`satcyclesperhour`, `sathpcycle`). Browser test `tests/webui/v2-settings-sat-followups.test.mjs` (old page: 5 failures, new: 0 of 50).
- **SAT heat pumps: 60 min as a selectable PWM period** (TASK-1557, Sergeant D entry 228, Q-1527c C). `sathpcycle` now also accepts 3600 s (1 start per hour) next to 1800 s (default, unchanged), 2400 s and the experimental 10800 s; the setter snaps to the nearest of the four. The SAT settings offer "3600 s (1 per hour, heat pump only)" for a heat pump. A hybrid keeps 1800 or 2400 s (entry 188): it never gets 3600 s. Simulation (round 23): 9.9 starts per day against 17.0 at 1800 s, comfort 0.163 against 0.162 C.
- **SAT no longer enters PWM when the boiler does not allow master low-off** (TASK-1412.4; Sergeant D entries 213-215). OpenTherm MsgID 3 (slave configuration) HB bit 4 = 1 means "master low-off and pump control not allowed". SAT now needs a valid MsgID 3 reply with that bit clear before any PWM entry: the 60 s overshoot switch, PWM restored after a restart, the manual `pwm` command and any other caller. Without a reply SAT stays continuous; a PWM flag saved before a restart is kept and restored on the first valid reply with bit 4 clear. If the bit turns 1 while PWM runs, PWM ends in that control tick and the continuous setpoint goes out. The SAT status shows `slave_cfg_valid`, `slave_low_off_denied`, `pwm_veto_reason` and `pwm_veto_path`. Host test `tests/test_sat_slave_lowload.py` (the old code enters PWM in every case).
- **An external CS= can no longer pass as SAT's own** (TASK-1575). SAT marked its own CS= with a global flag set around the enqueue; a CS= from another task (REST on async_tcp) that arrived at that moment was let through while SAT owns the control setpoint (ADR-179). The origin is now an argument of `addCommandToQueue()` and `handleOTDirectCommand()`. Host test `tests/test_pic_pm_chain.py` (the old code lets the external CS= through).
- **SAT curve self-tune: heat pumps log the PWM ticks of each hour** (TASK-1551, Sergeant D entry 205, Q-1527e C). For `satsource` = heat pump the `SATTUNEH` log record gets a `pwm=<ticks>` field, so the mean curve signal of PWM hours can be read in a field test; the tuner still excludes those hours, gas boilers and hybrids keep the old record. Host test `tests/test_sat_curve_selftune.py`.
- **SAT curve self-tune: an hour without a room temperature is not counted** (TASK-1559, Sergeant D entry 225, Q-1525a A). Such an hour only carries the curve signal (0), which diluted the hourly mean. It is now excluded with reason `no_room` in the `SATTUNEH` record; the build switch `SAT_CT_EXCLUDE_ROOM_LOST` is gone. Host test `tests/test_sat_curve_selftune.py`.
- **SAT restores the whole saved PID state at any age, as thermo-nova** (TASK-1415; Sergeant D entry 74, Q24). The saved integral, last error, raw derivative, last room temperature and derivative time (as wall-clock time) come back after a restart whatever the age of the file; the 30-minute limit is gone. A last error that is not held (no room reading) is saved as `null` and restored as not held. The restore still waits for the clock (entry 140); the write cadence is unchanged.

### Fixed

- **SAT hot-water guard: a draw between two control ticks arms the 300 s guard, counted from the real end of the draw** (TASK-1429; Sergeant D entries 108, 131, thermo-nova `device/__init__.py:223-224`). Before, only a control tick that saw the boiler DHW-active bit armed the guard, so a short draw never did, and the guard counted from the last such tick, up to one control interval before the draw really ended. Every loop pass now reads the bit, and the pass that sees it drop sets the end of the draw.

- **SAT sets MM to the maximum during a hot-water draw** (TASK-1539; Sergeant D entry 220, Q-1539a B; the 30 s PIC CS keepalive keeps running, entry 232; no 5 s resend, entry 221). Before, the hot-water tick sent no MM, so an MM=0 from PWM stayed for the whole draw. Now each hot-water tick sends the maximum relative modulation (a heat pump never 0, Geminox at least 10, Immergas TP first) through the on-change sender; the next regulating tick sends its own value.

- **SAT Immergas TP=11:12 only when "Immergas" is chosen explicitly** (TASK-1537, 2.0.0-beta.16; Robert's decision, entry 235). OpenTherm MemberID 27 is shared by Immergas and Sime, so the Auto manufacturer detection sent the Immergas TP=11:12 boiler-parameter write to Sime boilers too (up to beta.14 with the flow setpoint as value). Now `satImmergasTpActive()` reads only the explicit manufacturer setting; Auto still shows the detected name. thermo-nova makes the user confirm the manufacturer in its config step. Immergas owners on Auto: select Immergas under SAT settings (new hint). Host test `tests/test_sat_immergas_tp.py` (Auto/MemberID 27 and Sime send no TP).

### Fixed

- **SAT Immergas quirk: TP=11:12 carries min(MM, 80) right before every MM=, MM itself uncapped** (TASK-1537, 2.0.0-beta.15; Sergeant D entry 233, Q-1537a A). Before, the control tick sent `TP=11:12=<flow setpoint>` after CS/MM/CH, writing a flow temperature into the boiler's max-modulation parameter, and capped MM itself at 80. Now `satSendMM()` sends `TP=11:12=<min(mm, 80)>` before every `MM=` (tick, 5 s resend, hot-water and cutoff paths), as thermo-nova (coordinator/mqtt/opentherm.py:216-219). Known limit, seen on the bench (beta.17): the PIC command queue keeps one slot per command and updates it in place, and MM= holds the earlier slot, so at the PIC MM= arrives first and TP= up to about 1 s later (PM=/TP= spacing, TASK-1315). Both are resent every 5 s. thermo-nova on an OTGW behaves the same; put to Sergeant D as Q-1537b. Host test `tests/test_sat_immergas_tp.py` (old code: 3 of 4 fail).

### Changed

- **SAT sends MM, the Immergas TP and CH only on change** (TASK-1570, 2.0.0-beta.18 or later; Sergeant D entry 237, replaces entry 44 for MM and CH). Before, every control tick sent CS, MM and CH (and the Immergas `TP=11:12`) with unchanged values included, and the 5 s resend repeated all three. Now MM (with the Immergas `TP=11:12=min(MM, 80)` right before it, only when the manufacturer is explicitly Immergas) and CH go out only when the value changed, for every boiler. An unchanged value is still sent after a command-cache reset (SAT takes control or hands back, the OpenTherm link comes back, boot, and a runtime PIC restart seen as the "OpenTherm Gateway" banner) and as a repair resend once the value is 60 s old (`SAT_MMCH_REPAIR_MS`; Sergeant D entries 238 and 239). CS is unchanged: it is sent on every control tick, repeated by the 5 s resend (which now repeats CS only) and kept alive by the 30 s PIC keepalive. Effect: far fewer PIC commands on a steady boiler. Covered by the host test `tests/test_sat_cmd_cache.py` (18 tests; the beta.17 code fails 9 of them plus 1 error).

- **The REST debug-flag API also switches the two simulations** (TASK-1561, 2.0.0-beta.14; Robert's choice when reviewing ADR-206). `sensorsim` (telnet `d`) and `otgwsim` (telnet `s`/`S`) are in the shared table; their side effects (sensor re-init and poll, replay start/stop) run only when the value changes. The telnet keys go through the same table. Host test `tests/test_debug_flags_api.py` 8/8 (beta.13: 4 fail).

### Changed

- **SAT PWM: the start hold while a hot-water flame still burns also applies without overshoot protection** (TASK-1562, 2.0.0-beta.13; Sergeant D entry 234, Q-1412.6a B, changes entry 133). `satPwmHoldForDhwFlame()` no longer checks the option itself: since beta.11 every OFF phase stops the boiler without protection too (entry 230), so the hot-water flame goes out and the start follows, as with protection on. Host test `tests/test_sat_pwm_anchors.py` k3 (beta.12: start at 1230 s, fix: 1350 s).

### Added

- **REST API for the telnet debug log flags** (TASK-1561, 2.0.0-beta.12; ADR-206 Proposed). `GET /api/v2/debug/flags` lists the flags by name (otmsg, restapi, mqtt, sensors, sat, otdirect, satble, sattrace, mqttgate, ntp); `POST /api/v2/debug/flags` with `{"name":"sat","value":false}` (or `/api/v2/debug/flags/sat/off`) sets one to a value, so scripts no longer flip a flag by accident with a toggle key. One table (`debugFlags.h`) serves the telnet keys and the API; the telnet text is unchanged; the simulation switches (`d`, `s`) stay telnet-only. Admin route (ADR-056). Host test `tests/test_debug_flags_api.py` (set twice gives the same state, unknown name/value refused, drift guard against a flag outside the table).

## [2.0.0-beta.11] - 2026-11-02

### Changed

- **SAT PWM: the OFF phase sends CS=10 and CH=0 also with overshoot protection off** (TASK-1412.6; Sergeant D entry 230, QD-4 B; readings in entry 231). `satApplyPWM()` returns 10 in the OFF phase whatever `bOvershootProtection` is, and `satPwmDrivesSetpoint()` is true in the OFF phase, so `satChEnableDecide()` gives CH=0. Without the option the ON phase keeps the previous CS (no ignition hold, no suppression, no no-return flood), as before. A deliberate deviation from thermo-nova, which actuates the OFF phase only with the option on (heating_control.py:385). The hot-water-flame start hold stays gated on the option (entry 133; Q-1412.6a asks whether it should follow). Graph lane "CH mode" renamed "boiler CH mode" (it is MsgID 0 slave bit 1; entry 219). LL-017 host tests in `tests/test_sat_pwm_anchors.py` (old code: 4 fail) and `tests/test_sat_pwm_override.py` (old code: 2 fail).

## [2.0.0-beta.10] - 2026-11-02

### Fixed

- **The crash-log "Core dump:" line keeps all 16 backtrace frames** (TASK-1538). `updateRebootLog()` gave `platformResetRegisterDump()` a 120-char buffer, so only about 6 of the up to 16 PCs of the ESP-IDF core-dump summary fit (the ipc1 panic Sergeant D reported on alpha.566 lost its application caller). `REBOOT_LOG_LINE_MAX` (240, OTGW-firmware.h) now sizes the writer, `readLatestCrashLog()`, the copy of older reboot-log lines and the `/api/v2/device/crashlog` buffer, so a 16-frame line (236 chars max) stays whole. Also removes a latent overflow: the "External Reason:" line was written with length 140 into the 120-char buffer. Host test `tests/test_crashlog_coredump.py` (old code: 6 frames, reader and copy cut a 16-frame line). The full dump stays in the coredump partition (USB `esptool read_flash 0x3F0000 0x10000`); a REST download is TASK-1560.

## [2.0.0-beta.9] - 2026-11-02

### Fixed

- **SAT PWM: the 180 s minimum burn after a hot-water draw protects a burning CH flame only, and a CH flame after a draw always gets it** (TASK-1518, TASK-1558; Sergeant D entries 158, 211). `satPwmDhwResume()`: without a CH flame after the draw the hold anchor is cleared, so the ON phase ends on its normal ON time (before, the frozen rest of the hold kept it on without a flame: 390 s instead of 270 s in the test case). A later draw in the same phase does not give a relit flame a fresh hold (`_pwm_dhwHoldLapsed`, entry 103 B). When the first-flame wait had timed out before the draw (no anchor yet), the CH flame after the draw starts the 180 s hold, at the resume or after the 180 s fallback (before, no hold: the phase ended at 330 s instead of 480 s). thermo-nova anchors the hold at the first flame of the ON phase (pwm.py:144-146, :201-203). Host test `tests/test_sat_pwm_anchors.py` (old code fails m4, m5, m6; controls m5b, m5c and the TASK-1502 cases stay green).

## [2.0.0-beta.8] - 2026-11-02

### Fixed

- **A write into a full PIC command queue takes the slot of an unsent read** (TASK-1555). `addCommandToQueue()` dropped every new command when the 20-slot queue was full, so a burst of reads (`PR=`, `PM=`, `TP=<id>:<entry>`) could make a write (`HW=`, `CS=`, `TT=`, `PS=`, ...) disappear. A write now replaces the newest queued read that was never sent (retrycnt 0), in its own slot (no shift, the call can run on async_tcp). A read into a full queue, or a write when no unsent read is queued, is still dropped. `TP=<id>:<entry>=<value>` counts as a write (OTGW-Commands.md). Host test `test/host/test_cmd_queue_drop.py --old-rev` (old code fails Q1-Q3 and Q7); bench: a `PS=0` after 25 `PM=` was dropped on beta.7 and sent and confirmed on beta.8.

## [2.0.0-beta.7] - 2026-11-02

Same firmware code as the dev build 2.0.0-beta.6; it collects the dev builds 2.0.0-beta.2 to beta.6.

### Added

- **SAT heat pumps: at least 10 minutes on and 10 minutes off, and an experimental on/off heat-pump type with a 3-hour cycle** (TASK-1542, 2.0.0-beta.4; Sergeant D entries 195, 197, 198; entries 202-204). A heat pump in SAT PWM now runs at least 600 s per ON phase (was 180 s, the gas value) and stays off at least 600 s after a stop, also when the demand asks for continuous ON; gas boilers and hybrids keep 180 s and no minimum OFF. New appliance type "On/off heat pump, 3 h cycle (experimental)" in the SAT settings: stored as heat pump with a 10800 s PWM cycle (`sathpcycle` 10800; the setter now snaps to 1800, 2400 or 10800); it can be chosen with any heating system (Sergeant D entries 202, 203) and always shows Robert's warning (entry 204): "Experimental. Only for on/off heat pumps with a large thermal mass (underfloor heating or a buffer tank). Long runs of up to 3 hours."; on radiators a second warning must be confirmed: "Not recommended without a buffer tank: the room may overheat." A hybrid never gets the 3-hour cycle. Host tests: `tests/test_sat_hp_pwm.py` (old code: 20 failures, fix 33/33), browser test `tests/webui/v2-settings-sat-followups.test.mjs`.

- **PM= and TP= commands sent right after each other all reach the PIC** (TASK-1315, 2.0.0-beta.3). The command queue replaced a queued command by the next one with the same two letters, so PM=3, PM=15, PM=48 sent in a row (REST, MQTT) ended as PM=48 only. PM= and TP= are now unique per value: each different value gets its own queue entry and is sent and echoed on its own; only an exact repeat refreshes the queued entry. TP= was append-only (TASK-1439) and follows the same rule now. Both commands load the PIC's single priority-message slot (otgw-6.6 gateway.asm SetPrioMessage, SlaveParameter), so SAT's own boot chain still waits for the boiler's answer before the next PM=, and since 2.0.0-beta.5 the queue sends at most one PM= or TP= per second, so three in a row go out one second apart (Robert). Host test: `tests/test_pic_pm_chain.py` (old code: 3 PM= leave 1 entry, a TP= repeat is queued twice).

- **SAT's cold cutoff no longer flips every minute on mild days** (TASK-1547, Sergeant D entries 199, 200). With the room on target the requested setpoint sits near the heating curve, and on a mild day that is right on the cold setpoint (28.2 C radiators, 21 C underfloor). The cutoff was a bare "at or below" test every 30 s tick, so it switched heating off and on again every minute and lit the boiler for about 60 s each time (reported on alpha.597). The cutoff is now latched with a 0.5 C band: heating stops at or below the cold setpoint as before, and starts again only above the cold setpoint + 0.5 C. The CS override, the CH bit, the PWM gates, the overshoot switch, the PWM exits and the 3 s suppression refresh all read the same latched state. The thresholds stay as Sergeant D chose them; thermo-nova's 22 C was a mistaken request (entry 200). Host tests: `tests/test_sat_cold_hysteresis.cpp`, `tests/test_sat_cold_hysteresis_source.py`.
- **SAT pressure health no longer resets on every PWM OFF phase** (TASK-1480, entry 201). The pressure drop rate pauses for 600 s and clears its samples when central heating starts or stops. "Central heating active" is now the boiler's CH-mode bit (MsgID 0 slave bit 1, pump including overrun), as thermo-nova's MQTT coordinator reads it, instead of the master CH enable bit that SAT itself clears in every PWM OFF phase. On a synthetic series shaped like gruijter's field capture the false `sat/pressure_alarm` episodes drop from 7 to 0; on the real capture the earlier replay counted 9 against 5 (TASK-1480 notes). Host test: `tests/test_sat_pressure_health.py` (4 of 7 fail on the old bit, 7/7 on the fix).

### Fixed

- **SAT: every repeated CS and the thermal-safe CS respect the effective max setpoint** (TASK-1536, 2.0.0-beta.6). The 5 s resend and the 30 s PIC keepalive repeated the last CS without the ceiling, so a maximum lowered after the control tick was exceeded until the next tick (up to the control interval); the thermal-safe fallback (CS 45 after 2 h without a room temperature) was capped by the user max flow setpoint only, not by the boiler's own MaxTSet. Both now use `satEffectiveMaxSetpoint()` (boiler MaxTSet, the user or default cap of Sergeant D entries 148/152, the hard ceiling). Host test `tests/test_sat_cs_ceiling_1536.py` (old code: 4 of 5 fail); bench: with the ceiling lowered 62 -> 50, beta.5 kept sending CS=62.0 every 5 s, beta.6 sent CS=50.0 one second later.
- **S0 counter, relay output and Dallas sensors refuse a pin the board itself drives** (TASK-1552, 2.0.0-beta.2). The 1.x Wemos defaults (S0 GPIO 12, output GPIO 16) hit the PIC reset and LED1 on an S3 Mini and the I2C bus on an S3 Mini Pro. `boardPinReserved()` (OTGW-firmware.h) refuses such a pin for the active board map; the function stays off and one line is logged (the output logs once per pin, not every OT frame). Do: check the pin of S0, the relay output or Dallas under Settings if you use them. Web UI, REST and flash-tool texts are board-neutral. Host test `tests/test_board_pin_reserved.py`.

## [2.0.0-beta.1] - 2026-11-01

### Changed

- **`sat/cycles_this_hour` is announced to Home Assistant with `state_class` `measurement`** (TASK-1463). It counts PWM starts in the rolling hour and falls as starts leave it, so `total_increasing` made HA read every drop as a meter reset. Topic, entity name and unique_id are unchanged.
- **SAT gas consumption is split in CH and DHW** (TASK-1506, Sergeant D entries 144, 145). `sat/consumption` is now the central-heating value only: flame on, the boiler in CH mode and not making hot water. A new topic `sat/consumption_dhw` carries the same formula (`satminconsumption` + modulation/100 × (`satmaxconsumption` − `satminconsumption`), m³/h) while the flame is on and the boiler reports hot-water active. Both read 0 with the flame off and are published only when both consumption settings are above 0. Home Assistant discovers two sensors on the SAT device, `SAT CH Gas Consumption` and `SAT DHW Gas Consumption` (`volume_flow_rate`, m³/h). thermo-nova has a single sensor; the split follows Sergeant D.
- **SAT PID values are rounded to 3 decimals, and a Ki of 0 still clamps the integral** (TASK-1423, Sergeant D entry 95, Q28a and Q28b). The gains (Kp, Ki, Kd), P, I, D, the raw derivative and the output are rounded to 3 decimals as he decided (thermo-nova rounds the gains to 6 and the output to 1; P, I, D and the raw derivative to 3 as here). The held integral and raw derivative stay unrounded, as in thermo-nova. Ki and Kd derive from the rounded Kp, so Ki = Kp / 8400 rounded to 3 decimals is 0 when Kp is below about 4.2 (a low heating curve coefficient), and the integral then adds nothing. The firmware-only `Ki < 1e-9` shortcut that skipped the integral clamp is gone: a Ki of 0 adds nothing and the integral is still clamped to the curve value, as in thermo-nova. Host test: `tests/test_sat_pid_rounding.py`.
- **SAT resets its PID integral and raw derivative where thermo-nova does** (TASK-1414, Sergeant D entry 73), main and zone PIDs: on a target that really changes (REST, MQTT, the thermostat), a preset change or clear, the window switch and restore, the SAT off to on switch, the `reset_integral` command, and for one zone when its setpoint changes. Only the integral and the raw derivative are zeroed; the update timers and the start-up state stay, so SAT still sends a computed setpoint on the first tick. Before, a target or preset change left the integral in place, a window change and `reset_integral` cleared the integral only, and the zone integrals were never reset by them.
- **SAT summer simmer cutoff resets PWM like the cold cutoff** (TASK-1362, ADR-199 open question 2). The firmware-only summer simmer path now switches PWM off, resets its phase, ignition wait and hold, clears the overshoot/underheat/saturation timers and returns the modulation to the maximum, as the cold cutoff and the valves-closed path do. Before, PWM state stayed as it was and one odd PWM period followed when summer mode ended.
- **SAT Fireplace mode** (TASK-1374, Sergeant D entry 49). A new switch, setting `satfireplace` (default off; REST `sat/fireplace_mode`, MQTT `sat/fireplace_mode`, Home Assistant switch `SAT Fireplace Mode`, a toggle in the SAT page System settings). While it is on, SAT sends only the heating curve value to the control loop, with P, I and D at 0, exactly as when the room temperature is missing, so a stove or air conditioner heating the room with the sensor no longer stops the heating of the rest of the house. The room temperature stays shown and published, but SAT does not regulate on it, learn from it or start a PV boost from it. Switching it off lets the normal PID control resume. A new SAT switch is added at the end of the Home Assistant switch table; existing entities keep their ids.
- **SAT leaves PWM for continuous in the same tick the underheat or saturation exit fires** (TASK-1468, Sergeant D entry 134, Q47b A). The control tick now runs the PWM schedule, then the two exits, then the control setpoint, as thermo-nova does (`heating_control.py:211-228`). Before, the exits ran after the setpoint, so the exit tick still sent a PWM ON-phase CS and the continuous CS came one control tick (default 30 s) later; CH was already 1 on that tick. Exit timing is unchanged (180 s underheat, 300 s saturation); only the CS of the exit tick changes.
- **SAT PWM: a hot-water draw during the wait for the first flame, and during the 180 s minimum burn, are handled as Sergeant D decided** (TASK-1502, entry 132). A draw that interrupts the ON phase before its first central-heating flame no longer counts that wait as used ON time: the ON time and the 180 s minimum burn start at the first central-heating flame after the draw, or the ON time starts 180 s after the draw ends when no flame comes (no new boiler-temperature measurement). A short draw inside the 180 s minimum burn no longer drops the rest of it: the remaining part (draw time excluded) still applies after the draw.
- **SAT classifies a cycle's tail against the control setpoint of each second** (TASK-1405, Sergeant D entry 36), as thermo-nova, instead of the one setpoint taken at flame-on. A continuous cycle whose control setpoint changes during the last 180 s is no longer labelled OVERSHOOT or GOOD against a stale value; seconds without a control setpoint are left out, and a tail without any is UNCERTAIN. Needs 360 bytes of static RAM (int16 per tail sample). Prerequisite for the end-of-cycle mode switch (TASK-1331).
- **SAT page: "Central Heating Settings" card with a Max relative modulation slider** (TASK-1514, Sergeant D entry 153). The card that held the Max flow setpoint slider is renamed and gets a second slider, 0 to 100 %, for the existing `satmaxmodulation` setting (default 100 = no cap), which already caps every `MM=` SAT sends. Home Assistant discovers it as the number entity `SAT Max Relative Modulation`, set with `set/<node>/sat/max_modulation`; its state is `sat/max_modulation`. Control behaviour is unchanged.
- **A max flow setpoint the user chose is the only cap** (TASK-1513, Sergeant D entry 152). Once the slider holds a value, `SH=` carries it and SAT caps every CS at it, without the global 65 °C SAT ceiling (within the boiler's MsgID 49 range, underfloor at most 50). Without a chosen value the defaults stay 62 radiators / 50 underfloor and the 65 ceiling still applies. For a heat-pump source the default cap without a chosen value is 40 °C on CS (still no `SH=`); a chosen value replaces it, exactly as for a boiler: `SH=` carries it and it is the CS cap (Sergeant D entry 155; before, 40 °C also cut a chosen value).
- **SAT ignites a boiler without a return temperature from the flow temperature** (TASK-1371, Sergeant D entries 45, 135, 141, 142, 149, 151). When the boiler answers MsgID 28 with Unknown-DataID and no board return sensor (`R`) has given a reading in the last 5 minutes, the PWM start-up hold is flow + 18 (the flame-off offset, clamped between the cold setpoint and the maximum setpoint) instead of a return-based hold that fell back to the floor. For the first 20 s after every central heating ignition, the relight after a hot-water draw included, SAT alternates `CS=` (even seconds) and `PM=25` (odd seconds), then hands over at once to flow - 1 suppression. The flood length follows the suppression-delay setting (default 20 s). All of this applies only to a boiler without a return temperature, in the PWM ON phase with overshoot protection on. "Without a return temperature" needs evidence from the current boot: a boiler frame that said Unknown-DataID for MsgID 28 and, on a PIC with a return sensor poll, at least one poll result with no valid reading in the last 5 minutes, so a restored file verdict alone does not count while the sensor is still being read. `PM=25` waits while the boot `PM=3/15/48` chain is pending. `MI=500` is now sent once per boot, on PIC boards only, for such a boiler (after 5 minutes of continuous detection) and at once for the Ideal, Intergas and Nefit quirk; it was sent at boot on OT-Direct boards too and almost never saw the manufacturer. Boilers with a return temperature are unchanged.
- **SAT sends the hot-water setpoint when it changes** (TASK-1376, Sergeant D entries 33, 53, 150). With SAT on and DHW control on, `SW=<setpoint>` goes out at once when the setpoint changes and once after a restart, no longer at the start of every hot-water draw.
- **SAT sends CS, MM and CH every control tick and repeats them every 5 s** (TASK-1370, Sergeant D entry 44, ADR-203), as thermo-nova, instead of only on change or every 5 min. The repeat pauses during hot water and a boiler fault.

### Changed (breaking)

- **`sat/weather/snowfall` is announced in cm** (TASK-1464). The Home Assistant discovery declared mm while Open-Meteo sends the snowfall amount in cm; the value itself is unchanged. Home Assistant may report a unit change for the long-term statistics of `SAT Weather Snowfall`.
- **SAT heating curve self-tune is on by default** (TASK-1525, ADR-205). With SAT enabled, the heating curve coefficient can now change by 0.1 at most once a day (see Added). Switch off "Heating curve self-tune" (`satcurveselftune`) to keep a fixed coefficient.
- **SAT no longer rewrites the heating curve coefficient by itself** (TASK-1413, Sergeant D entry 72 Q22). The firmware-only hourly auto-tune is removed: thermo-nova has no such step, and it silently changed Kp, Ki and Kd. BREAKING: the settings `satautotune` and `satautotunerate`, the REST fields `auto_tune`, `auto_tune_active`, `auto_tune_cycles`, `auto_tune_score` and `auto_tune_rate` (`sat`, `sat/status`, `device/debug`), the MQTT command topics `set/<node>/sat/auto_tune` and `sat/auto_tune_rate`, the state topics `sat/auto_tune`, `sat/auto_tune_enable`, `sat/auto_tune_rate`, `sat/auto_tune_score` and `sat/auto_tune_active`, and the Home Assistant switch `SAT Auto Tune` are gone. The firmware empties the retained discovery config and state topics on every SAT discovery pass. An old `settings.ini` with the two keys loads without error and keeps `SATcoefficient`. The coefficient changes only through the settings, REST, MQTT and the wizard; `satautogains` and the curve recommendation stay.
- **SAT PWM cycles per hour is 3 or 4 only, default 3** (TASK-1375, Sergeant D entries 30, 52, 99). Gas boilers and hybrids, radiators and underfloor alike; the Settings page shows a choice. This narrows an accepted range: a stored 2 becomes 3, a stored 5 or 6 becomes 4 (a settings file with such a value is corrected on the next deferred write), and the same snap applies to REST and MQTT writes. Heat pumps are unchanged (heat-pump PWM cycle, no hourly limit).
- **SAT MQTT contract cleanup** (TASK-1485, Robert's decisions 2-5 in TASK-1466). Home Assistant automations or templates that read these topics need an update:
  - `sat/heating_curve_recommendation` is all lower case: `increase` / `decrease` / `hold` / `insufficient` (was `INCREASE` / `DECREASE` / `HOLD` / `insufficient`). The REST/WS field `heating_curve_recommendation` changes with it. `sat/curve_recommendation` is unchanged.
  - `sat/ssi` is removed; read `sat/summer_simmer_index` (same value, one decimal). The firmware empties the retained `sat/ssi` topic on every SAT discovery pass.
  - `sat/pressure_health` is ON on a pressure problem (was: ON = healthy), as thermo-nova and the other `*_health` topics.
  - `sat/device_health` is ON while the boiler status has not been evaluated yet since boot (thermo-nova `INSUFFICIENT_DATA`), no longer described as "boiler off". The evaluator never reports `off` after its first run, so the payloads on the wire do not change.
  - The MQTT command `set/<node>/sat/heating_curve` is renamed `set/<node>/sat/heating_curve_coeff`, without an alias: the old command is ignored. The state topic `sat/heating_curve` stays the computed curve value. The REST setting name follows (TASK-1496): `POST /api/v2/sat/settings/heating_curve_coeff`, and `heating_curve` is no longer accepted there (404, no alias). The REST `detail=full` health JSON follows the MQTT contract too: `flame_health`, `device_health` and `cycle_health` are true = problem with the MQTT meaning (they were true = healthy, with other meanings), and `flame_health` is `null` while the flame status is insufficient data. Update scripts that read them or post the old setting name.

### Added

- **SAT heating curve self-tune** (TASK-1525, ADR-205). SAT evaluates every clean hour (SAT in control, no hot water, no PWM, flame on while CH is enabled, modulation above the boiler minimum, sun elevation below 12 degrees, coefficient unchanged) and averages the PID output minus the curve over that hour. Once a day, when the last 3 counted days (at least 6 clean hours each) give a mean above +1.0 C or below -1.0 C, it raises or lowers the heating curve coefficient by 0.1, clamped to 0.1-5.0, and writes it to settings.ini. The PID integral and derivative are left as they are. A manual coefficient change empties the window. Every hour and every daily decision is logged in the SAT log (`SATTUNEH`, `SATTUNED`). One setting, `satcurveselftune`, on by default (Settings, SAT, Curve).
- **The crash log reports an ESP32 panic or watchdog reset** (TASK-1479). After such a reset `GET /api/v2/device/crashlog` holds a `Core dump:` line with the task, the program counter and a short backtrace, read from the core dump partition.
- **Max flow setpoint slider** (TASK-1373, Sergeant D entries 48, 51, 54, 67, 100, 110, 148). The SAT page has a new slider, **Max flow setpoint**, with the boiler's own range (MsgID 49) or 20 to 80 °C when the boiler reports none. SAT never sends a flow setpoint above it, the ignition hold of PWM included. A value you choose is also sent to the boiler as `SH=` (MsgID 57) when it changes and once after a restart. Until you move the slider SAT uses 62 °C (radiators) or 50 °C (underfloor) and sends nothing to the boiler, so the installer's setting stays. New setting `satmaxsetpoint` (0 = not chosen), REST `POST /api/v2/sat/settings/max_setpoint`, MQTT command `set/<node>/sat/max_setpoint` and a Home Assistant number entity `SAT Max Flow Setpoint`. Contract change: `sat/max_setpoint` (and `max_setpoint_system` in the SAT status) now reports this ceiling instead of the fixed 62 / 45 / 40 table (underfloor default 50, was 45); the SAT status gains `max_setpoint_user`. A value above 65 is still cut to 65 by the old global ceiling (the value sent to the boiler as `SH=` is cut the same way, so they agree); a value from 1 to 19 is refused as a typo.
- **SAT gas consumption in m³/h** (TASK-1484). Two new SAT settings, `satminconsumption` and `satmaxconsumption` (gas use at minimum and maximum modulation, 0 to 8 m³/h, under SAT > Technical > Boiler), make `sat/consumption` real: minimum + modulation/100 × (maximum − minimum) while the boiler reports CH mode and the flame is on, else 0 (so a hot-water draw reads 0). This follows thermo-nova's Current Consumption sensor with the CH-mode bit its OpenTherm Gateway (MQTT) coordinator reads; in simulation the simulated flame stands in for CH mode. The topic is published only when both settings are above 0 (default 0 = off). No Home Assistant entity yet.
- **A command the PIC never confirms is now reported on MQTT and in Home Assistant** (TASK-1439, port of 1.x TASK-1431). After 5 tries the gateway drops a command, and until now only the debug log and the web log said so. The dropped command is now published on `otgw-firmware/command_dropped` (for example `TT=22.0`, not retained), `otgw-firmware/command_retry_exceeded` turns `ON` (retained) until the next confirmed command, and `/api/v2/device/info` counts the drops in `cmd_dropped`. Home Assistant gets a "Last Dropped Command" sensor and a "Command Dropped" binary sensor on the Gateway device. The gateway's own `PR=` readouts and the SAT `PM=` messages are reported when they fail, but do not clear the flag. OT-Direct boards (OTGW32) answer each command at once and never drop one. Same topics and payloads as 1.7.8-beta.8.
- **`TP=` commands are no longer replaced in the command queue** (TASK-1439). A new command replaces a waiting one with the same two-letter code, so only the last `TT=` is sent. For `TP=` that lost all but the last one; each `TP=` now waits its turn behind the others.

- **The web UI works behind a reverse proxy, including a Home Assistant sidebar panel** (TASK-1377.5). Every address the v2 UI, FSexplorer and the update page use is now relative to the page, so the gateway works under a path such as Home Assistant ingress (`/api/ingress/otgw/`, with the open-source hass_ingress integration) or `https://example.lan/otgw/` on nginx. The live OpenTherm log comes along: it is the `/ws` WebSocket on the same port, opened on the proxy's path (`wss://` on an HTTPS page). The single-flight API gate (ADR-165) now recognises the API under a proxy path too, and the update page warns instead of refusing when it is opened through a proxy. Bench (alpha.505 vs alpha.507, HA 2026.10.4 over HTTP and HTTPS, nginx): before, 13 requests per page went to the proxy root and nothing loaded; after, none do, settings, upload and the live log work, at most 2 API calls stay in flight. Firmware updates through the HA panel completed in 2 of 3 runs (one 502 during the upload, recovered by updating by IP), so update by IP when you can. Guide: `docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md`.

- **Home Assistant shows a "Visit" link to the gateway's web UI** (TASK-1377.1). The MQTT discovery device block carries `configuration_url` = `http://<gateway IP>/` (Ethernet address when wired). A full discovery republish compared before and after: 402 configs, no other field changed.

- **Return water temperature refreshes every minute from a wired sensor** (TASK-1314). On a PIC gateway with firmware 6.6 or later and the wired temperature sensor set to return water (`TS=R`), the firmware asks the gateway for the sensor value every minute (`PR=E`, a serial command, no OpenTherm traffic) and uses it as the return water temperature. Tret now refreshes about every 60 s instead of whenever the thermostat asks (about 5 minutes on a Honeywell Round). When the gateway has no reading, the last value stays. Boards without the sensor send nothing extra.
- **The Monitor graph opens with the history the gateway kept** (TASK-1296): the last hour on every board, the last 24 hours on boards with PSRAM. The graph and its CSV export used to hold only what the browser had collected since the page was opened, so the 1 h, 4 h and 24 h windows were mostly empty after a refresh. The gateway now keeps its own history of flow, return, control setpoint, thermostat setpoint, room, outside, modulation, flame, DHW and CH in a ring and serves it from the new `GET /api/v2/graph/history`. Every board has a static ring of 126 slots of 30 s (1.8 KB of internal RAM, 1 hour served). A board with PSRAM instead allocates one 10 KB PSRAM block at boot (726 slots of 2 minutes, 24 hours served) and leaves the 1.8 KB array unused; internal RAM is not used for the big ring. The v2 UI loads it when the Graph tab opens (again after 10 minutes) and merges it by time into its own 5-second samples, so holes from a sleeping laptop or a dropped WebSocket are filled too. A graph line now breaks where more than 2.5 minutes of data are missing, instead of drawing across the hole. The history lives in RAM, so it starts empty after a reboot and fills at one slot per 30 s (or 2 minutes with PSRAM); a pause for a firmware flash leaves empty slots, not a stretched timeline. Dallas sensors stay live-only: their lines start at page load. Older firmware answers 404 and the graph keeps working as before.
- **Help text for every setting in the v2 web UI** (TASK-1281). An **i** button after each setting label shows a one- or two-sentence explanation: hover or keyboard focus shows it, a click or tap pins it, **Esc** closes it. The texts are in the new `settings-help.json` next to `v2.js` (181 settings, loaded on first use). The explanation of the SAT setting `Use MQTT/REST as indoor temp source` moved from an inline block into its popup.
- **Home Assistant discovers the SAT power and energy topics** (TASK-1276). Three new sensors on the SAT device: `SAT Power` (`sat/power`, kW, `power` / `measurement`), `SAT Energy Total` (`sat/energy_total`, kWh, `energy` / `total_increasing`) and `SAT Estimated Gas Input` (`sat/energy_estimated_kwh`, kWh, `energy` / `total_increasing`), so the two energy sensors can feed the Home Assistant Energy dashboard. The manuals already listed them, but discovery never announced them. The estimated gas input stays `unknown` until `satboilerratedkw` is above 0, because the topic is only published then.
- **One-action firmware update over WiFi** (TASK-1283). On ESP32-S3 boards with 4 MB flash the `/update` page takes the release zip (or the `.ino.bin` and `.littlefs.bin` files) and a single press on **Update** runs the whole sequence in the browser: hand over to the safeboot updater, upload the firmware, wait for the new firmware, wait 35 s, upload the filesystem, verify version and filesystem hash. The page recognises the files by content and refuses USB images, the updater itself, a lone file and mismatched pairs; it reads the zip in the browser (`DecompressionStream`, no library) and falls back to "choose the two .bin files" where that is missing. It detects a rolled-back firmware, a connection that drops after a complete upload, a `Flash error` from the filesystem step, and resumes with the filesystem step when only that is missing. It warns about Ethernet units, a board type that does not match the files and files from different builds. The page states before the update that settings and sensor names are kept and what starts fresh (files uploaded in the File Explorer, the boot detection log, the MQTT topic cleanup state). The default-checked "Download backups" box and its mid-update prompt are gone; **Download a settings backup** is a separate link. The old forms stay under "Advanced". Safeboot and the OTA endpoints are unchanged (ADR-191). The first install of the release that introduces this page is still the two-step flow, because the page is served by the unit before the update. The names the page depends on are listed in `docs/guides/WIFI_FIRMWARE_UPDATE.md` and guarded by `tests/webui/update-orchestrator.test.mjs`. Thanks to gruijter for the feedback.
- **SAT MQTT state stays correct while SAT is disabled or tripped** (TASK-1284). `sat/enabled`, `sat/active`, `sat/mode`, `sat/safety_tripped`, `sat/control_mode`, `sat/preset` and `sat/fallback_active` are retained and are published when SAT is disabled, when a safety trip disables it and when it is re-enabled. A broker no longer keeps `sat/active` `true` and `sat/mode` `continuous` after SAT is off. New retained state topics: `sat/enabled`, `sat/control_mode` (the requested `auto`/`continuous`/`pwm`; `sat/mode` stays the actual mode), `sat/preset`, `sat/fallback_active`, `sat/external_temp_enable`. `sat/safety_tripped` is now retained. New command `sat/external_temp` (setting `SATexternaltemp`, REST `sat/settings/external_temp`) and Home Assistant switch `SAT_External_Temp`. Thanks to gruijter.
- **SAT target follows the thermostat setpoint** (TASK-1259). New setting `satfollowthermostat` (REST `sat/follow_thermostat`, MQTT `sat/follow_thermostat`, Home Assistant switch `SAT_Follow_Thermostat`, v2 UI). A room setpoint change on the thermostat (MsgID 16 Write-Data, edge-triggered, 0.1 C or more, no minimum time) becomes the SAT target and clears an active preset without restoring the earlier temperature. With push-setpoint on, a new setpoint within 0.25 C of the last TC= SAT pushed is the SAT echo and is ignored, a change needs two consecutive frames, and with push on it is adopted only when the previous thermostat value was within 0.25 C of the last TC=. Units with no stored value get the push-setpoint value; a stored value wins. CH enable is unchanged: SAT keeps control while enabled.
- **SAT `DHW capacity` setting** (TASK-1258). `sat/power` uses it while the boiler reports DHW active (0 = boiler capacity). The estimated gas input is now `sat/power` / efficiency; `Boiler rated input` only enables and caps it. Both values change magnitude during DHW; existing energy totals are not reset.
- **Firmware updates over WiFi on ESP32-S3 boards with 4 MB flash** (TASK-1223, ADR-191). A small updater ("safeboot") now lives next to the firmware. On `/update`, "Restart into the firmware updater" restarts the unit into it, at the same address with the stored WiFi credentials. Upload the `.ino.bin` there; the unit then restarts into the new firmware (about 15 s for 2 MB). If an upload is incomplete or interrupted, or a new firmware crashes during its first 30 seconds, the unit returns to safeboot and stays reachable over WiFi. The bootloader's app rollback handles the crash case. Safeboot asks for the admin password when one is set.
- **One-time USB migration** (`flash_otgw.bat` / `flash_otgw.sh --migrate --host <ip>`). It saves `settings.ini`, writes the new flash layout while keeping the WiFi credentials, then restores and checks the settings. See `docs/guides/WIFI_FIRMWARE_UPDATE.md`.
- v2 web UI (TASK-1223.14 to .18), ported from the classic UI:
  - a live value table with every OpenTherm, 1-Wire and S0 value, which keeps updating in PS=1 mode;
  - Dallas sensor label editing;
  - an OT-Direct status panel;
  - all 15 PIC gateway settings;
  - every device-info field on the Debug page.

- **Cumulative DHW water total for the Home Assistant Energy dashboard** (TASK-1123, TASK-1189, TASK-1190, ADR-176, ADR-181, ADR-182; GH #675). The gateway integrates MsgID 19 (DHW flow rate) into `dhw_water_total`, an auto-discovered sensor with `device_class: water`, unit `L` and `state_class: total_increasing`: the same topic and fields as the 1.x line, under faux discovery id 241. Only boiler Read-Ack frames count. The summary line a PIC sends in PS=1 mode does not (ADR-181): the PIC builds it from stored values without their age, so a stale flow would keep counting; a PIC gateway in PS=1 mode adds no water, as on the 1.x line. Answers the gateway builds itself, including OT-Direct master mode replaying cached boiler values to a thermostat, do not count, and neither does the OT-Direct PS=1 summary echo. An interval longer than 60 s between two samples adds nothing, and so does a reading no MsgID 19 frame can carry (not a number, infinite, above 128 L/min). The entity is announced just in time, as on the 1.x line: the first 60 s publish after a MsgID 19 frame has decoded on the current boot queues its discovery config and sends its value (ADR-182), so a gateway without MsgID 19 traffic shows no water entity. `POST /api/v2/otgw/reset_water_total`, or the MQTT command `set/<node_id>/otgw/reset_water_total` (a copy that arrives as a retained message after a reconnect is ignored), sets the total to 0 in RAM and in its file together and publishes 0 while MQTT can publish; during a firmware, filesystem or PIC upgrade, or while LittleFS is unavailable, the reset waits until the file can be written. Unlike the 1.x line the total survives a reboot: it is kept in `/dhw_water.json`, written when 10 L are unsaved or 15 minutes after the last write, and on every orderly restart; a power cut loses under 10 L plus up to one minute of flow, and while the total is below 100 L Home Assistant can take that drop for a meter reset and count the restored total again. The number is an estimate from sparse samples, not a metrologically valid water meter (`docs/api/MQTT.md`, DHW Water Total).

- **OTDirect TT=/TC= PIC-style remote-override semantics** (TASK-466). TT (temporary) and TC (constant) commands now write both MsgID 16 (TrSet) and MsgID 100 (RemoteOverrideFunction) flag bits, distinguishing program-priority from manual-priority overrides. TT carries an auto-clear honour-state machine that releases the override once the thermostat program resumes; TC persists indefinitely. Behaviour matches the legacy PIC firmware. User-visible: TT and TC are no longer functionally identical. Fixture rows added in `tests/otdirect_pic_parity_fixture.md`.
- **BLE temperature-sensor support on ESP32-S3 OTGW32** (TASK-487 NimBLE port + TASK-494 continuous-scan + TASK-488 HA discovery). Replaces the classic Bluedroid stack with NimBLE-Arduino 2.x (~400 KB flash freed). Async continuous scan matches the OT-Thing reference: sensors are discovered within seconds of boot. Per-MAC MQTT topics under `<TopTopic>/sat/ble/<mac>/{temp,rh,bat,rssi}` plus retained Home Assistant auto-discovery configs. Supports ATC/pvvx custom firmware (UUID `0x181A`) and BTHome v2 (UUID `0xFCD2`). ADR-092 covers the dependency adoption.
- **OTDirect command-queue coalesce-by-MsgID** (TASK-494). Multi-channel fan-in (MQTT/REST/WebUI/serial) now collapses repeated WRITE_DATA commands targeting the same MsgID into the latest value, matching PIC's "latest WRITE_DATA per MsgID wins" semantics on the OT bus. High-water mark counter exposed via telnet debug for diagnostic visibility. ADR-068 amended.

- **SAT hands the boiler back when OpenTherm is lost, and resumes by itself** (TASK-1365; Sergeant D entries 39, 47, 79). After 30 s without a boiler reply SAT sends `CS=0`, `CH=1`, `MM=T` once, then nothing until the boiler answers again; `sat/ot_link_lost` shows the state, and a loss right after boot no longer wipes the saved PID state.

### Changed
- **SAT pressure drop rate follows thermo-nova** (TASK-1480). `sat/pressure_drop_rate` and the drop-rate part of `sat/pressure_alarm` keep pressure samples for up to one hour (was about 10 minutes), as thermo-nova's pressure health sensor does (`binary_sensor.py:357-365`). The 600 s pause and the sample reset now follow the master CH enable bit (the CH request sent to the boiler) instead of SAT on/off (`binary_sensor.py:335-345`, serial coordinator), and the pause also holds across the `millis()` wrap. SAT clears CH enable in every PWM OFF phase, so in PWM every phase change pauses the drop rate and restarts the window; the full hour is reached only while CH enable stays unchanged. This is parity, not a fix for the alarm flood of TASK-1474: replaying that capture gives 9 alarm episodes (was 11, the field saw 10), the same as thermo-nova with this signal. A pump-head step of 0.3 bar after the pump stops still raises the alarm, as it does in thermo-nova; whether it should, and whether SAT means the boiler's CH-mode bit instead (thermo-nova's MQTT coordinator, 5 episodes on that capture), are open questions. Display only: the alarm sends no command. `sat/pressure_health` keeps its polarity.
- **SAT outside temperature: the external value wins for its whole valid hour** (TASK-1501, Sergeant D entry 139). An MQTT/REST outside temperature younger than 1 hour now beats the boiler MsgID 27 and the weather value; before, it lost priority after 10 minutes. Validity is unchanged (1 hour).
- **SAT zones follow thermo-nova's area aggregation** (TASK-1440; Sergeant D entry 116, ADR-199). The requested setpoint is now the higher of the main PID output and the zones output for every zone count, and a zone more than 0.3 C over its target caps it at the cold setpoint + 10 - 4 per degree over (ECO follows the main PID only). The setting `satzoneheadroom` now means the most the zones may ask above their 75th-percentile output (no effect with 4 zones or fewer); a setup without zone data is unchanged.
- **SAT PWM: the hourly start limit counts only PWM's own ON phases, and the first phase after PWM is entered is ON** (TASK-1401, TASK-1369; Sergeant D entries 43 and 59). Hot-water ignitions and relights no longer count against cycles per hour, so a shower no longer blocks heating. When SAT switches into PWM the first phase starts ON without waiting an off time; a burner that is already burning keeps burning for its ON time instead of being cut on the next tick. `cycles_this_hour` (REST, MQTT, SAT page) now shows PWM ON-phase starts only: it reads 0 in continuous mode and can drop as starts leave the rolling hour (its Home Assistant `state_class` is `measurement`, TASK-1463).
- **SAT switches PWM off on the cold cutoff and when all valves are closed** (TASK-1327; Sergeant D, 2026-10-23, as thermo-nova heating_control.py:229-234). When the requested setpoint drops to the cold setpoint or below (28.2 radiators, 21 underfloor), or all valves close, SAT resets the PWM phase, the overshoot/underheat/saturation guards and the remembered setpoint (10), sends the maximum relative modulation, and leaves PWM mode. Before, it stayed in PWM and could resume with an old setpoint such as 45.
- **SAT follows thermo-nova for the solar offset, the CH bit and the integral freeze** (TASK-1323). The solar setpoint offset now lowers the requested setpoint before the PWM or continuous step, so the PWM ignition hold is no longer reduced by it. CH is 0 with CS=10 when the requested setpoint is at or below the cold setpoint (28.2 radiators, 21 underfloor) or while the PWM OFF phase drives the CS, otherwise 1, so a held CS below the cold setpoint no longer clears CH. The PID integral freezes during solar gain only when the freeze setting is on, and then skips its reset as well.
- **Settings is back to the left rail with card panels** (TASK-1326). The collapsible-group layout of TASK-1312 is reverted for Settings only: the rail of categories (a scrolling row on a narrow screen) and the selected category's cards are back, one category at a time, with the search as before. Links into Settings (BLE Assign, the sensor roster) and a refused IP save select the right category and scroll to it, also when the settings load slowly. Monitor tab memory and the SAT page changes stay.
- **SAT page: the Continuous/PWM buttons are gone** (TASK-1322). The Burner cycle mode card on the Control view now only shows the active mode, because SAT decides when each mode is in charge. The Force PWM setting was removed again in TASK-1332 (see Removed); the `POST /api/v2/sat/mode` endpoint is unchanged for API users.
- **SAT chart renamed 'SAT control loop', with a link to the boiler history** (TASK-1311). The chart on the SAT page stays because it shows what the Monitor graph does not (SAT target and PID output); a line under it explains that and opens Monitor > Graph for the full boiler history.
- **SAT page: end-user controls first** (TASK-1310). The Thermostat view now shows the dial, presets, status and the temperature history; Hot water sits below it in a group you fold open (remembered in the browser), and Burner cycle mode moved to the Control view. The view buttons stay a level selector. The controls send exactly the same commands as before.
- **SAT turns CH off below the cold setpoint** (TASK-1316). SAT sent `CH=1` for any setpoint above 10 degrees. Rule agreed with Sergeant D: PWM ON phase keeps `CH=1` whatever CS is sent; PWM OFF sends `CS=10` and `CH=0`; continuous mode sends `CH=0` below the per-system cold setpoint (28.2 radiators, 21.0 underfloor), else `CH=1`; CH is decided before the solar offset is subtracted. The flame-off hold of a cold start never goes below the cold setpoint, so CH stays on while the boiler ignites.
- **Settings is one page of collapsible groups; Monitor remembers its tab** (TASK-1312). The left rail on the Settings page is gone: every category (System, Network, MQTT, ...) is a group you fold open and closed, with its field count, all closed by default and remembered in the browser. Search opens every group with a match and clearing it restores your own choice. Links into Settings (BLE Assign, the sensor roster) open and scroll to that group for that visit only. Monitor now remembers the tab you picked, like Advanced. The navigation concept for the whole UI is in docs/design/v2-navigation-concept.md; the SAT page follows in TASK-1310/1311.

- **Setting help texts and the replay fixture now live in the firmware image, not on the filesystem** (TASK-1294). `/settings-help.json` is served from flash (same URL, `Cache-Control: no-cache`, ETag from the firmware build, 304 on a match), and the OpenTherm replay (`POST /api/v2/simulate/start`) uses a fixture built into the firmware when LittleFS holds no `/otgw_simulation.log`; an uploaded file still takes precedence. `GET /api/v2/simulate` now always reports `available: true` and has a new `source` field (`file` or `builtin`); the `reason` field and the 409 for an unmounted filesystem are gone. This frees about 20 KiB of LittleFS (the help JSON took 5 blocks) on the 4 MB boards.
- **Default hostname is now `OTGW2`** (TASK-1293). The 1.x firmware keeps `OTGW`, so a 2.0.0 gateway and a 1.x gateway on one network no longer claim the same name in mDNS (`otgw.local`) and DHCP; with equal names one of them was renamed by the mDNS conflict check and `.local` lookups broke. A new 2.0.0 install is reachable as `http://otgw2.local/`, and its WiFi setup network is `OTGW2-<MAC>`. A unit that already has a `settings.ini` keeps the hostname saved there, usually `OTGW`: nothing is renamed on upgrade, and an over-the-air filesystem update keeps the settings. The new default applies to new installs and to any reset that discards `settings.ini` (a factory reset, or a USB filesystem flash without restoring the saved settings). On such a unit the Home Assistant device name becomes `OpenTherm Gateway (OTGW2)`. The MQTT top topic default (`OTGW`), the MQTT client id, the unique id (`otgw-<MAC>`) and the Home Assistant device identifiers are unchanged.
- **New flash layout on 4 MB ESP32-S3 boards** (ADR-191): safeboot 960 KB, firmware 2240 KB, filesystem 768 KB. **Every unit needs one USB migration** (see above). `flash_otgw --update` refuses a unit that has not been migrated yet.
- **The classic web UI is removed; v2 is the only web UI** (ADR-192). The UI switch and the classic-only `ui_*` settings are gone; older settings files still load. The File Explorer has its own small stylesheet and is shown at `/` when the web UI file is missing, so a broken UI can be repaired over WiFi.
- **Web files are minified at build time** (ADR-190), still as plain text (no gzip). The web UI files now need 620 KiB of filesystem space instead of 1460 KiB.

- **Project relicensed from MIT to GNU GPLv3.** Applies to the project's own code (Robert van den Breemen, sole copyright holder), including the root LICENSE and every source file that previously carried an MIT header/footer. Third-party vendored libraries (`src/libraries/OpenTherm`: (c) Ihor Melnyk, `src/libraries/OTGWSerial`: (c) Schelte Bron) and the LGPL-2.1-licensed portions of `FSexplorer.ino` (c) Jens Fleischer keep their original licenses and copyright notices unchanged.
- **MQTT on-change publishing is now the default** (TASK-791, ADR-116). New setting `MQTTonChangePublishing` defaults to `true`, and the publish interval defaults to `60` seconds: changed OpenTherm values publish immediately, unchanged values refresh once per minute. On upgrade, a config that still has `MQTTinterval=0` is migrated once to `60` (persisted via the deferred settings write, no boot-time rewrite). Untick "MQTT Publish On-Change" (or set `MQTTonChangePublishing=false`) to restore legacy publish-every-message behaviour. The TASK-400 status-bit heartbeat is independent and unchanged.
- **`settings.sat.iBleInterval` semantics** (TASK-494). Repurposed from "BLE scan rate" to "publish/state-update cadence". The BLE radio scans continuously on ESP32 since this release; existing user configs continue to load and round-trip cleanly. WebUI tooltip updated.
- **MQTT `resetgateway` command** now requires payload `"1"` (matching the HA-discovery `payload_press` value already shipped) and is rate-limited to one PIC reset per 5 seconds. Non-matching payloads are logged and ignored; rapid retries inside the cooldown window are silently dropped with a log line. Closes the unauthenticated-LAN reset-storm path raised by the dev review (TASK-668, port of dev TASK-661).

- **The SAT PID steps on its own 60 s timer, as thermo-nova** (TASK-1368, TASK-1270; Sergeant D entries 42, 111, 115). Before, every 30 s control tick stepped the PID, so the integral grew twice as fast; the first tick after enabling SAT now sends a computed setpoint instead of `CS=10`.

### Removed

- **SAT: the PID deadband is a fixed 0.1 °C** (TASK-1417; Sergeant D, 2026-10-27, entry 76, Q26: "fixed 0.1"). thermo-nova uses the constant `DEADBAND = 0.1` (`const.py:16`). The setting `satdeadband` (`SATdeadband` in settings.ini), the REST settings field and its `settings.sat.deadband` / SAT status `deadband` read-outs, the MQTT command and state topic `sat/deadband` and the v2 Settings control are removed. The widening of the deadband by 0.5 °C per hour while the room temperature is estimated (MQTT takeover) is gone too. A `SATdeadband` value left in settings.ini is ignored and dropped at the next save; the retained `sat/deadband` topic is cleared at the next discovery publish. The curve recommendation threshold is now a fixed 0.2 °C (thermo-nova `_ERROR_THRESHOLD = DEADBAND * 2`, `sensor.py:301`).
- **SAT: the Force PWM option is gone** (TASK-1332; Sergeant D, 2026-10-23). thermo-nova stores the option but never reads it, so SAT chooses PWM or continuous itself. The setting `satforcepwm`, the REST field `force_pwm`, the MQTT command `sat/force_pwm`, the state topic `sat/force_pwm_enable` and the Home Assistant switch `SAT Force PWM` are removed. On the first discovery pass after the update the device clears the old retained Home Assistant discovery config and state topic, so the entity disappears from Home Assistant. A settings file that still holds `SATforcepwm` loads without error; the key is ignored and dropped at the next save.
- **SAT: the PWM auto switch setting is gone** (TASK-1341; Sergeant D, 2026-10-24). thermo-nova has no such setting, so the three runtime switches always run: continuous to PWM after 60 s of overshoot, PWM to continuous after sustained underheat, and PWM to continuous on saturation. The firmware used to skip all three when the setting was off; it was on by default. The setting `satpwmautoswitch`, the REST field `pwm_auto_switch`, the MQTT command `sat/pwm_auto_switch`, the state topic `sat/pwm_auto_switch_enable` and the Home Assistant switch `SAT PWM Auto Switch` are removed. On the first discovery pass after the update the device clears the old retained Home Assistant discovery config and state topic. A settings file that still holds `SATpwmautoswitch` loads without error; the key is ignored and dropped at the next save.
- **SAT: the humidity comfort adjust is gone** (TASK-1282; Sergeant D, 2026-10-28, entry 114). thermo-nova has no such feature; humidity is only used through Thermal comfort (Summer Simmer Index). The settings `satcomfortadjust`, `satcomforthumidity` and `satcomfortmaxoffset`, the REST/MQTT fields and commands `comfort_adjust`, `comfort_humidity`, `comfort_max_offset`, `comfort_offset`, `comfort_ref_humidity` and the Home Assistant switch `SAT_Comfort_Adjust` are removed. Home Assistant drops the old switch after the next discovery pass. An old `settings.ini` that still holds the keys loads without error.
- **SAT: the unused auto-gain setting is gone** (TASK-1357). `satautogains` (`auto_gains_value`) was stored and published but the PID never read it, and the manual-gain switch (`auto_gains`, `kp_manual`, `ki_manual`, `kd_manual`) had no way to be turned on. Both are removed from the settings, REST, MQTT, the Web UI and the onboarding wizard. The PID always uses the automatic gains from the heating curve, unchanged. An old `settings.ini` that still holds `SATautogains` loads without error.

These classic web UI features are not in v2 (details in `docs/history/2026-10-15-retired-classic-web-ui-features.md`):
- the UI switch button;
- the heap footer;
- log persistence across page reloads;
- resizable table columns;
- the 8-option graph window list;
- graph disconnect markers;
- auto-hiding the log on small screens;
- the `otgwDebug` console helper;
- the design showcase page;
- WiFi network scan;
- the classic display preferences;
- weather location auto-fill and the OpenWeatherMap key wizard.

- **OpenWeatherMap option and the `SATweatherapikey` setting** (TASK-1280). Open-Meteo is now the only weather source. OpenWeatherMap replaced Open-Meteo whenever a key was set instead of backing it up, parsed only the temperature, and the web UI kept showing Open-Meteo as the source. Open-Meteo needs no key and returns humidity, wind and the 24-hour forecast. A stored `SATweatherapikey` in an older `settings.ini` is ignored and dropped on the next settings save; `GET /api/v2/settings` no longer lists it, and `GET /api/v2/sat/weather/needs-setup` no longer returns `has_key`.

### Fixed

- **SAT: hybrid systems take the heat-pump PWM cycle** (TASK-1531), and the SAT page PWM card shows only the cycle setting of the selected appliance type (TASK-1529); Max modulation is edited only on the Central Heating Settings card (TASK-1530).
- **SAT: a heat pump gets the configured max modulation outside PWM too** (TASK-1426).
- **SAT: `cycles_this_hour` no longer stops at 6**; the rolling-hour ring holds 16 starts (TASK-1425).
- **SAT: a target change of exactly 0.05 C resets the PID** (TASK-1517); the float comparison used to miss it.
- **SAT: zone diagnostics publish on change** through the ADR-111 shadows instead of retained on every pass (TASK-1465).
- **SAT: heating curve coefficient range 0.1-5.0** in the REST metadata and the setup wizard slider, matching the setting clamp (TASK-1359).
- **SAT simulation** (bench only) models a normal 24 kW combi boiler with water mass and emitter output, so it burns steadily at the curve setpoint (TASK-1532, TASK-1535).
- **Web UI: GPIO output and webhook trigger-bit selects offer all 16 status bits** by their OpenTherm names (TASK-1358, ADR-200).
- **Web UI: the Monitor log with auto-scroll off keeps the shown lines in place** (TASK-1533). The `/update` page links back to the web UI (TASK-1534).
- **File Explorer reboot redirects and helper forms are page-relative**, so they work behind a reverse-proxy prefix (TASK-1445).
- **Uptime comes from the 64-bit boot clock** and no longer wraps (TASK-1449).
- **`reboot_log.txt` names the ESP-IDF reset reasons 11-15**, among them 0xb (USB reset by the host) (TASK-1438).
- **`flash_otgw` USB auto-detect also finds a fresh S3 enumerating as 303A:4001** (TASK-1394), and `--migrate` compares the restored settings key by key, so new keys and number precision no longer report an error (TASK-1388).
- **A dropped filesystem update no longer loses your settings** (TASK-1495). When the upload stops part-way, the filesystem is left in a state that accepts no writes, so the settings were lost at the next reboot. The gateway now formats the filesystem after an incomplete image, then writes back the settings, the kept files, the OT profiles and the SAT state from memory. The web UI files are gone until the filesystem is uploaded again; the gateway then serves its fallback page with the Flash Utility / FSexplorer upload, and `device/info` reports `fsupdateincomplete`.

- **A SAT preset and a window switch survive a reboot, and a settings save keeps your own target** (TASK-1487). The active preset, the temperature from before the preset and the window pre-target were kept in RAM only, and settings.ini stored the preset temperature as `SATtargettemp`: after a reboot the preset was gone and its temperature had become your own target. They are now kept in `/sat/sat_preset.json` (written when they change, restored at boot, kept over a filesystem update), and settings.ini always stores your own target, as thermo-nova restores preset, pre-custom and pre-activity temperature after a restart (climate.py:176-194). A window that switched to the activity preset before a reboot is restored when it closes. A preset you choose while the window switch holds the activity preset (also `none`) ends the switch and stays when the window closes; the close restores the earlier target only while activity is still the preset, as in thermo-nova (climate.py:830-832). A manual target that really changes now clears an active preset, as in thermo-nova (climate.py:567); a settings save that carries the same target keeps it.

- **A weather fetch no longer blocks the main loop for about 5 seconds** (TASK-1478; reported from a gruijter alpha.527 capture: 5.15 to 5.43 s per fetch, every `[loop-stall]` of 1 s or more fell inside a fetch). The fetch used a keep-alive connection, so the socket stayed open after the last JSON byte and the parser waited for its 5 s idle timeout. The request is now HTTP/1.0 (no keep-alive, no chunked encoding) and the parser stops when the top-level JSON object closes. That needed a second fix: skipping an unused array also swallowed the byte after its closing bracket, which for the last hourly array was the closing brace of `hourly`. Host test: the real parser on an open stream now spends 0 ms after the last byte, against 5002 ms before.
- **The SAT PV boost switch keeps its state after a reboot when set over MQTT** (TASK-1459). `set/<node>/sat/pv_boost_enabled` changed the setting in memory only, so the switch fell back after a restart; the REST API and the web UI already saved it. It now goes through the same settings path as the other SAT switches, which saves the change and still stops a running boost when it is switched off. Payloads are unchanged (`1`, `0`, `true`).
- **The old SAT "OVP Enabled" switch disappears from Home Assistant** (TASK-1460). The overshoot-protection-value calibration was removed in TASK-891.6, but its switch `sat_ovp_enabled` was not added to the list of retired SAT entities, so brokers kept its retained discovery config and Home Assistant kept showing an unavailable switch. The SAT discovery pass now empties that config and the retained `sat/ovp_enabled` and `sat/ovp_value` state topics, like the other removed SAT switches.
- **A command the PIC refuses is reported instead of being taken as confirmed** (TASK-1457, port of 1.x TASK-1442). The PIC answers a command it does not accept with an error code, such as `ZZ: NG` for an unknown command or `PR: BV` for a register an older PIC does not have. The gateway took that answer as a confirmation, so nothing was reported and `command_retry_exceeded` went back to `OFF`. A refused command is now published on `otgw-firmware/command_dropped` with the code, for example `ZZ=1 (NG)`, counts in `cmd_dropped`, turns `command_retry_exceeded` `ON` and is not retried; this includes the SAT `PM=` and `CS=` commands. Checked with the host harness on the real queue code (the old code fails the four refusal cases, the new code passes all ten).

- **The PIC reset cause is valid text again after a PIC firmware update** (TASK-1406). After a PIC reprogram the PIC can answer its reset-cause query with the single byte `0xFF`. The gateway stored and published that byte as is, so `otgw-pic/settings/reset_cause` and `/api/v2/pic/settings` carried a byte that is not valid UTF-8: a strict JSON parser rejected the whole settings reply and the v2 PR= table showed a replacement character. An answer that is not plain text is now stored as hex, here `0xFF`; normal answers such as `P` or `E` are unchanged, and the v2 table shows `0xFF`. Checked with a host harness on the real `handlePRresponse()` (the old code fails it, the new code passes); not reproduced on a gateway, because that needs a PIC in this state. Same representation as 1.x TASK-1430 (GH #688).
- **SAT's push setpoint no longer flaps the thermostat override** (TASK-1272; Sergeant D, entries 14 and 16). With push setpoint on, SAT re-sent TC= every 5 minutes; on a thermostat that refuses a remote override (a Honeywell Round) the gateway dropped it after a few mismatches, so the override went on and off every few minutes. SAT now sends TC= only when the target changes, as thermo-nova does, and never sends back a setpoint it adopted from the thermostat. Turning the thermostat dial back after an adopt is now followed again.
- **A telnet debug session no longer drains the heap** (TASK-1333). The telnet library sent every small fragment of a log line as its own network packet, so a burst of debug output (all debug switches on, as the capture script does) held about 40 KB of memory in send buffers; the lowest free heap dropped to about 1 KB. The debug console now lets the network stack bundle small writes (Nagle). In the same test the lowest free heap stayed at 24 KB. A key press on the console is now answered after about 0.1-0.2 s. The serial bridge on port 25238 is unchanged.
- **SAT on PIC boards now really asks the boiler for its member ID (MsgID 3), capacity (15) and hot-water bounds (48) at start** (TASK-1315). The three requests were queued back to back, and the command queue merged commands with the same first two letters, so only the last one reached the PIC; MsgID 3, which SAT uses to recognise the boiler brand and its quirks, was never asked. On PIC boards the requests now go one at a time, each after the boiler answered the previous one (or after 60 s), with one more try for an ID that got no answer. OT-Direct boards send all three directly as before.
- **SAT's cycle analysis no longer writes outside its memory on long cycles** (TASK-1338). The sort behind the end-of-cycle percentile used an 8-bit signed index; from 129 samples on (a continuous cycle with more than about 2 minutes of tail) it wrote before the start of its array on the stack and returned a wrong value (p90 of 19 instead of 162 in the test). The index is now 16-bit. Today that value only feeds the cycle label, auto-tune and status.
- **SAT log lines no longer get written into the web log from two tasks at once** (TASK-1337). SAT status lines (for example "Control mode: PWM") triggered from the web interface or a settings save were written into the shared WebSocket log buffer from the network task while the main loop wrote other lines into it. They now go through a small queue that the main loop sends; when more than 4 lines are waiting, the oldest is dropped and a "lines dropped" note follows.
- **Weather location and two SAT tuning values keep their precision in the settings file** (TASK-1336). Every decimal setting was saved with 2 decimals, so a weather location of 52.1355 became 52.14 (about 1 km off) on the next save, and the thermal coefficient and auto-tune rate lost their small values. The location is now saved with 5 decimals and those two values with 4; every other setting is saved as before.
- **SAT resends CH, MM and the setpoint after its command cache is reset, also early after boot** (TASK-1324). A reset (for example after the OpenTherm link comes back) was meant to force a resend, but in the first 5 minutes of uptime a value equal to the cached one was skipped, so the boiler could miss `CH=1` after an early offline-online edge. The reset now marks every cached command as stale. The values SAT sends are unchanged.
- **OTGW simulation start/stop no longer writes the log buffer from the web server task** (TASK-1321). The REST `/simulate` handler and the telnet `s` key run on the async network task and wrote the shared WebSocket log buffer while the main loop wrote OT log lines into it, so a line could be mixed into another. They now hand the event to the main loop, which sends it. Other async writers of that buffer remain (TASK-1337).
- **Weather data arrives about 5 minutes after a reboot instead of about 15** (TASK-1319; reported by gruijter). The first weather fetch waited for the 15-minute poll timer, which runs from boot. It now happens right after the 5-minute start-up wait; a failed try is retried after 60 s, then with a doubling wait up to the poll interval. On a bench unit the weather became valid after 313 s instead of 911 s.
- **A link into Settings no longer drops unsaved edits in the v2 web UI** (TASK-1318). Following a BLE **Assign** or a sensor-roster link while a Settings or SAT field was edited but not saved refetched the settings and cleared the edit. The refetch now keeps the unsaved edits and their save bar; a save or **Discard** still clears them, and the setup wizards' own answers replace an older unsaved edit of the same setting.
- **An unreachable MQTT broker no longer freezes the main loop for 3 s per attempt** (TASK-1325). The MQTT TCP connect now times out after 300 ms instead of the network library's 3000 ms default (patch in the vendored espMqttClient, build flag EMC_CONNECT_TIMEOUT_MS). With the broker down, the longest loop gap went from 3037 ms to 425 ms on a bench unit; when the broker comes back the gateway connects as before.
- **The browser's live log no longer drops its WebSocket on a non-UTF-8 byte** (TASK-1300). A PIC line with a byte above 0x7F, or a log line cut inside a multi-byte character, made Chrome close `/ws` with "Could not decode a text frame as UTF-8". The WebSocket copy of such a line now shows `?` for each bad byte; serial, telnet, port 25238 and the raw diagnose path keep the PIC bytes verbatim. Thanks to gruijter.
- **Web UI follows the minute return-water refresh** (TASK-1314 follow-up). The live graph and Home readouts took Tret only from the thermostat's own frames (about every 5 minutes), so the new minute refresh from the gateway's wired sensor showed up in MQTT but not in the browser. The page now also reads the gateway's PR: E= replies that already reach it, for a sensor set to return water only.

- **Trigger-bit options for the GPIO output and the webhook were labelled the wrong way round** (TASK-1295). The stored value is the bit number of the OpenTherm status (boiler status byte: 0 = fault, 1 = CH active, 2 = DHW active, 3 = flame), which the firmware, the 1.x UI and the REST API have always used. The v2 settings page offered that number as "Flame" for 0 and "Fault" for 3, so choosing Flame gave an output or webhook that followed the fault bit. The labels and the help texts now name the bits correctly; stored values are unchanged, so check the select after the update: a unit configured through the v2 page as "Flame" holds 0 (fault) and one configured as "Fault" holds 3 (flame), select the intended option again. An untouched GPIO output keeps its default 0 (fault); the webhook default 1 (CH active) is unaffected. The REST settings list now advertises 0 to 15 for `gpiooutputstriggerbit` (was 16), the range the firmware has always stored.
- **SAT PWM duty cycle now uses the real boiler flow temperature** (TASK-1273). The duty formula used a fixed boiler temperature of base + 20 (47.2 °C for radiators) until a learned value had passed base + 5. That value started at 0 after every boot and took samples only inside a 30 s window. The boiler temperature is now seeded from the flow temperature at the first flame, at the first ignition of each ON phase and at an ON start with the flame already burning. It is smoothed (0.3 new, 0.7 old) during the 180 s after that, held until the next ON phase seeds it, and floored at base + 1 against a division by zero, as in thermo-nova. A relight after a flame-out inside the same ON phase keeps the value. Without a flow temperature PWM stays idle and the continuous setpoint is used. A mode change or disabling SAT clears the value. Sergeant D confirmed the 180 s window. Example: requested 40 °C with a 60 °C boiler gave a duty of 0.64 and now gives 0.39.

- **SAT follows a thermostat setpoint change again on thermostats that do not mirror the remote override** (TASK-1298). With `satpushsetpoint` on, a dial change on a Honeywell Round (which reports its own setpoint, not the accepted override, and drops the override again) was only recorded, never adopted, because the rule required the previous thermostat value to match SAT's last push. A confirmed change is now adopted once SAT has pushed since boot, unless it echoes the last push. Bench: the replayed dial sequence 15 -> 19.5 -> 20 -> 19.5 moved the SAT target on the new build and not on the old.

- **SAT hot water card shows that the setpoint needs standalone DHW control** (TASK-1279; reported by gruijter). The slider only had an effect when `dhw_enabled` (Standalone DHW control) was on, and gave no hint. The card now has that toggle with a one-line explanation, and the slider is disabled while it is off. A setpoint below 30 shows as "off" with the thumb at the minimum instead of "0 C". The slider range, the settings clamp and the control code now share one range, 30 to 60 C (`SAT_DHW_SETPOINT_MIN` / `SAT_DHW_SETPOINT_MAX`); SAT control behaviour is unchanged. The boiler's MsgID 48 range is intersected with it. `GET sat/status` also reports `dhw_enabled`.
- **Monitor > Graph PNG export shows the axis labels and the legend, and the graph has a time axis** (TASK-1267; reported by gruijter). The Y-axis labels were exported black on the dark canvas because an SVG drawn as an image cannot load the page stylesheet; the legend sat outside the SVG and was never exported. The PNG now carries the labels in the colours of the current theme, the legend of the visible series and a time axis, at 2x resolution. The graph itself gets a time axis with 4 to 8 ticks on round clock times (HH:MM, dd-mm at midnight) and faint vertical gridlines; no extra API calls.
- **A filesystem update kept only the settings and the sensor names; SAT's learned values restarted at every update** (TASK-1286). With the one-action update every release rewrites the filesystem, so the SAT energy totals (`sat_energy.json`, `sat_energy_estimate.json`), the PID state, the heating-curve data and the OpenTherm profiles were lost each time. After the remount the firmware now writes the SAT state and the OpenTherm profiles back from RAM (so the energy counted since the last hourly save is kept) and restores `sat_markers.json`, `reboot_log.txt`, `reboot_count.txt` and `dallas_labels.ini` from a heap copy (2 to 3 KB per file, 8 KB in total, skipped when the heap is low; the copies are also freed when the upload fails). The `/update` page and the update guide list what is kept. The heating-curve file `/sat/sat_hcr.json` also never survived a restart on a unit that started from a fresh filesystem image: the writer and the migration did not create the `/sat` folder, which a fresh image lacks, so the write failed silently. Both now create it.
- **Home Assistant PV-boost switch and numbers were dead** (TASK-1284). Discovery pointed at `sat/boost_*`, while the firmware publishes and accepts `sat/pv_boost_*`. The state and command topics now match. Entity ids are unchanged. Run discovery again (or restart Home Assistant) to pick it up.
- **SAT log flood during a burn** (TASK-1269). Once the per-cycle flow ring was full, the 'SAT sample' debug line fired on every loop (about 3300 lines a minute, 94 % of a field capture), and the ring filled at loop rate so it covered only about 0.5 s (p90 = p10). The ring now samples at 1 Hz like the tail ring (last 256 s of a cycle) and the line is written once every 30 s. The cycle classifier keeps using the 180 s tail; the 4 h average flow (`sat/4h_avg_flow_temp`) now reflects the last 256 s of each cycle instead of its last half second.

- **Monitor > Graph plots the control setpoint the boiler was sent** (TASK-1271). MsgID 1 is taken only from Write-Data frames, because the boiler's Write-Ack echo carries no data under the spec. The gateway's R frame wins over the thermostat's T frame for 30 s. With SAT or a `CS=` override the graph now shows what the boiler got, not the thermostat's own request.
- **SAT no longer adds the +18 C flame-off offset outside the PWM ON hold, and PWM suppression is a setting** (TASK-1268). Before, every mode added `flame_off_offset` (18 C) to the setpoint while the flame was off, so PWM OFF sent CS=28 with CH=1 and the boiler relit at once (about 20 CH bursts per hour against 3 cycles per hour), and continuous start-up jumped to PID+18. Now the offset applies only while PWM waits for the flame (return + offset), as in thermo-nova. New setting `overshoot_protection` (`SATovershootprotection`, MQTT `sat/overshoot_protection`, HA switch, default on, all heating sources): with it on, PWM OFF sends CS=10 and CH=0, PWM ON holds return + offset, then sets flow - `mod_sup_offset` and refreshes it about every 3 s; with it off, PWM sends no CS override (CS keeps its previous value and CH stays on; only MM=0 acts). MM is 0 in both PWM phases; heat pumps and hybrid keep the configured maximum modulation (never 0); Geminox gets MM=10 instead of 0. The continuous-to-PWM auto-switch now compares the flow temperature with the requested (PID) setpoint, and the overshoot margin default is 2.0 C (was 3.0 C; stored values are kept).
- **SAT on Classic (PIC) boards: the boiler setpoint no longer lapses between SAT updates** (TASK-1236). The PIC drops a `CS=` override about 63 to 126 seconds after the last one, while SAT only sent a new setpoint every few minutes, so the boiler fell back to the thermostat's setpoint in between. SAT now re-sends its setpoint every 30 seconds on PIC boards. While SAT is enabled it owns the control setpoint: a `CS=` from MQTT, REST or the serial bridge is refused, as on OT-Direct boards. Bench: 22 acknowledgements in 660 s with the longest gap 34 s (before: one in 330 to 400 s).
- **The v2 heating colour was missing** (TASK-1225). A CSS comment closed early and dropped the `--hot` colour token.
- **The File Explorer fallback now also works when the web UI file is lost at runtime.** Before, `/` only fell back when the file was missing at boot.
- **The File Explorer's Update Firmware button was hidden on narrow screens.** It is now shown on phones too.
- **`flash_otgw.bat` returned exit code 0 on some errors** inside a block.

- **Answers the gateway made itself counted as boiler evidence** (TASK-1185, follow-up of TASK-1086). An OT-Direct answer the gateway built (SR= table, master-mode WRITE-ACK echo or cache replay, loopback mode) no longer marks a message id as acknowledged in `GET /api/v2/otgw/ot-support`, and its type-7 OT log line reads `(gateway answer)` instead of `(boiler does not implement)` or `(boiler rejected write)`. A loopback B frame no longer switches SAT simulation off, and on a combo board running OT-Direct in loopback the SAT availability gate no longer reports a real boiler, so the simulation enable is not refused with HTTP 409 (ADR-117 section 2). PIC frames, the PIC's proxy answers (ADR-103) and genuine boiler frames count as before. Lines the `/otgw_simulation.log` replay injects are no boiler evidence either: they are decoded and published and keep `boiler_connected` up, but set no verdict or acknowledged bit and no longer switch SAT simulation off. `/ot-boiler.json` moves to format 2: the first boot on this version ignores a format-1 file once, so false verdicts and acknowledged bits from older builds disappear, and live OpenTherm traffic relearns the real ones within minutes.
- **Telnet and ser2net discarded client payload at accept, teardown and slot release** (TASK-1145, SimpleTelnet `260aca5`). The vendored SimpleTelnet submodule moves off the diverged `123106f` (GPLv3 relicense, no fixes) onto upstream `main`, which carries the relicense *and* the fixes. Two are behavioural. `_flushTx(idx)` now runs before `_tx` is cleared on slot release, so bytes that `write()` already reported as accepted get one bounded chance to leave instead of being destroyed along with our own ring buffer ahead of lwIP. The unconditional inbound-discard loop at accept and teardown is gone: it could not tell an IAC sequence from payload, so a client that pipelined a command with `connect()` lost it, and on the raw ser2net/OTmonitor bridge (ADR-143) (where there is no negotiation to strip at all) it could only destroy user data. Telnet negotiation remains handled per byte by `_filterByte()` on the read path. The third change replaces the deprecated `AsyncClient::close(bool)` with `close()` (the parameter is documented "ignored" and the overload forwards to `close()`), removing ~27 deprecation-warning instances per build.

- **HA `DHW Control` / `Thermostat` / SAT / sensor entities flapping `unavailable`** (TASK-608, ADR-102; 2.0.0 port of dev TASK-607/ADR-074, PR #583). HA entity availability (`avty_t` = the base `<toptopic>/value/<nodeid>` topic) now reflects only the ESP↔MQTT link (birth/LWT) instead of OpenTherm-bus liveness: `publishOTGWConnectedState()` no longer overwrites the base topic with the `state.otBus.bOnline` 30 s wall-clock window, which flapped every HA entity when OT traffic was bursty or the clock unstable. OT-bus liveness remains on the dedicated `otgw_connected` sensor (unchanged). ESP32-S3's faster NTP makes the trigger rarer than on ESP8266, but the defect/fix are platform-independent. **Contract change:** consumers that read the base topic as OT-bus liveness must migrate to the `otgw_connected` sensor.

- **`bleSensorPublishHaDiscovery` sticky on transient failure** (TASK-489 + TASK-493). The per-MAC `bDiscoveryPublished` flag was set to `true` even when MQTT was not yet connected at first BLE scan, permanently silencing HA discovery for that sensor. Helper now returns `bool`; caller gates the flag on success and retries on the next iBleInterval cycle. Slot-recycling reset added so a recycled slot for a new MAC re-publishes discovery.
- **`setRemoteOverride()` float-narrowing UB on out-of-range setpoints** (TASK-491 sign-extend + TASK-495 clamp). Cast through `(int16_t)` to preserve f8.8 sign; range-clamp `celsius` to `-40..127` before the cast.
- **`feedWatchDog()` only on success path in BLE HA-discovery** (TASK-496). The 16-publish first-scan burst could starve the watchdog when broker timeouts piled up. Watchdog now fed before every `return false` after a network attempt.
- **NimBLE `_bleSensors[]` cross-task data race on ESP32-S3** (TASK-497). BLE scan callback (BLE host task on core 0) and Arduino loop task (core 1) accessed shared slot data without synchronisation. Added `portMUX_TYPE` snapshot pattern: scan callback locks during slot updates, loop task takes a snapshot under the lock and processes outside. Critical sections stay short (one struct copy ~ 40 bytes). ADR-090 amended for the FreeRTOS cross-task case.
- **`platformio.ini` auto-format scope creep** (TASK-494 / 1B-H1). The build-rationale prose-rich layout was restored after an inadvertent auto-formatter pass erased ~90 lines of comments and silently bumped `tool-esptoolpy` from `~1.30000.0` to `^2.41100.0`. Original pin restored.
- **`evaluate.py` PROGMEM gate false positives** (TASK-482). The gate now skips lines following backslash-continued `#define` macros and excludes the auto-generated `*.ino.cpp` (Arduino preprocessor concatenation). Baseline drops from 15 to 14 violations and is now stable across builds.
- **`bleMacToCompact` dead duplicate consolidated** (TASK-492). The parallel-agent execution left two implementations of the same MAC-compact helper; the canonical one in MQTTstuff.ino is now exported via `OTGW-firmware.h` and the duplicate in SATble.ino is removed.
- **WiFi association without DHCP/IP after reboot** (TASK-432, ported from `dev`). Removed three `platformRestartDHCP()` call sites in `networkStuff.ino` (startWiFi catch-all, WIFI_RECONNECTED, startNTP) and the function itself from `platform_esp8266.h` and `platform_esp32.h`. Calling `wifi_station_dhcpc_stop/start` while the station is connected takes DHCP ownership away from the SDK and breaks subsequent `setAutoReconnect()`-driven DHCP. Returns to v1.2.0 baseline pattern: SDK manages DHCP autonomously.
- **MQTT publish gating per source topic** (TASK-478, ported from `dev`). Implements ADR-066: the base topic `{prefix}/value/{id}/{label}` publishes only thermostat-side intent (Read-Ack and Write-Data); slave Write-Ack values no longer flow to the base topic. The `/boiler` subtopic (when `bSeparateSources=true`) is gated by a per-MsgID `bSlaveEchoesValue` flag for the six OpenTherm v4.2 messages whose slave Write-Ack data byte is per-spec undefined (`Tr` 24, `TrSet` 16, `MaxRelModLevelSetting` 14, `TrSetCH2` 23, `TRoomCH2` 37, `RFstrengthbatterylevel` 98). Spec-audit covering all OT v4.2 MsgIDs lives in `docs/api/MQTT-message-id-echo-audit.md`.

- **SAT no longer detects solar gain without a valid sun elevation** (TASK-1408). With no elevation, or one older than 1 hour, solar gain stays off and its hold is cleared; before, the indoor rise rate alone could switch it on.

### Added

- ADR-066 documenting the source-aware MQTT publish gating decision (ported verbatim from `dev`)
- `docs/api/MQTT-message-id-echo-audit.md` spec-audit reference per OpenTherm v4.2 (ported from `dev`)
- `bSlaveEchoesValue` field on `OTlookup_t` populated for every MsgID
- Added .github/workflows/dependency-scan.yml weekly outdated-deps visibility job (TASK-501 4B-M3)
- Added tools/generate_release_sha256sums.py + docs/MANUAL.md release-verification section (TASK-501 4B-M4)
- Added docs/templates/hardware-verification-log.md template for AC evidence capture (TASK-501 4B-M5)
- Polished 8 comment / `static_cast` / named-constant Lows from Phase 1-4 review (TASK-502): BLE_STALE_MS static_assert tripwire, malformed-MAC debug log in satBLEMacToCompact, NimBLE 0.625 ms tick conversion comment, OT_OVERRIDE_*_DELTA_F88 float-truncation foot-gun note, satBLEPublishHaDiscovery / OTGW-firmware.h "publish cycle vs scan" wording refresh, named BLE_SCAN_INTERVAL_TICKS / BLE_SCAN_WINDOW_TICKS / BLE_SCAN_MAX_RESULTS constants, static_cast<int8_t> for getRSSI(), shared BLE_MAC_COMPACT_SIZE constant.

### Documentation

- **The SAT manual chapters and the MQTT guides match the code again** (TASK-1368, TASK-1365, TASK-1282, TASK-1454). The manuals describe the 60 s PID timer and the OpenTherm-loss hand-back, and MQTT_LWT.md now says that a command sent while the gateway reconnects is lost.

## [2.0.0-beta] - 2026-04-11

### Added

- **Dual-platform support**: Single codebase targeting both ESP8266 and ESP32 with a unified platform abstraction layer (`platform.h`, `platform_esp8266.h`, `platform_esp32.h`).
- **OTDirect (OTGW32)**: Direct GPIO OpenTherm bus communication on ESP32 using the Phunkafizer OT library, bypassing the PIC controller. Full OT-Thing parity including protocol handshake, `CC=` command support, self-disabling poll, and command ring buffer.
- **W5500 Ethernet support (OTGW32)**: Hardware Ethernet with automatic WiFi/Ethernet failover. Unified network access via `isNetworkUp()`, `getActiveIP()`, `getActiveMAC()` helpers.
- **SAT (Smart Autotune Thermostat)**: Embedded heating controller with PID control, heating curve advisor (INCREASE/DECREASE/HOLD), adaptive stalled-ignition thresholds, multi-zone PID with MQTT room sensor inputs, DHW setpoint slider, boiler gas consumption estimation, Summer Simmer Index thermal comfort calculation, and MQTT humidity input.
- **OLED display module**: SSD1306 OLED support with hardware platform info display in UI and MQTT.
- **BLE (Bluetooth Low Energy)**: SAT BLE interface for wireless configuration and status.
- **AP fallback mode** (beta builds): When no configured WiFi is available, the device opens a fallback access point (`OTGW-<MAC>`, IP `192.168.4.1`, password `otgw123`) rather than going offline.
- **WiFi signal quality bars**: Visual signal strength indicator in the Web UI header using quadratic RSSI-to-percentage mapping.
- **WiFi SSID display and Reset WiFi button**: Settings page now shows the connected SSID and provides a one-click Reset WiFi button.
- **SAT WebSocket status events**: WebSocket events for flame, mode, and curve changes.
- **SAT opt-in browser console logging**: `window.SAT_DEBUG` flag enables verbose SAT diagnostics in the browser console.
- **Full OpenTherm MsgID coverage**: Extended message ID handling and protocol handshake support.
- **OTGW32 REST/MQTT parity**: OTGW32-specific endpoints matching PIC-based API surface.
- **ELF file in build artifacts**: `.elf` output included in CI artifacts for crash debugging.
- **PlatformIO support**: `platformio.ini` added for ESP32 builds alongside Arduino CLI builds.

### Fixed

- **OTGW Answer Thermostat MQTT routing**: Messages were published to the wrong source topic; now correctly routed to the boiler source topic.
- **NTP last-sync guard**: `NtpLastSync` now ignores bogus SDK initial time value on first boot.
- **ESP8266 and ESP32 compilation**: Multiple compilation errors resolved; ESP32 compatibility fixes in OTDirect and SATble.
- **SAT LittleFS migration**: `satMigrateFile()` was passing PROGMEM pointers to LittleFS, causing Exception 3 crash.
- **SAT stack pressure**: Stacked 556-byte local buffers in weather JSON function flattened to reduce stack pressure.
- **collectHeaders compile error**: `#ifdef` guard restored for `collectHeaders` on ESP8266 Core 3.x.

### Changed

- **Settings/state architecture**: 62+ flat globals replaced with `OTGWSettings` and `OTGWState` structs (ADR-051).
- **Network abstraction**: All code uses `isNetworkUp()`/`getActiveIP()` rather than direct `WiFi.*` calls.
- **SAT subsystem**: Reorganized LittleFS layout under `/sat/`, added timestamps and stale detection.
- **SAT window ring buffer**: Reduced to 30 slots on ESP8266 to save 720 bytes SRAM; expanded on ESP32.
- **Version**: Bumped to `2.0.0-beta`.

---

## [1.3.5] - 2026-04-06

### Added

- **MQTT uptime and version publishing**: Firmware publishes uptime and version info to MQTT on connect for better device visibility.

### Fixed

- **WiFi reconnection regression** (#530): The WiFi state machine timeout (5 s) was too short for ESP8266 association (5-10 s+), causing repeated connection cancellations. Timeout increased to 30 s, restoring the behavior of v1.2.0. Devices that went offline periodically since v1.3.0 should now stay connected.

---

## [1.3.4] - 2026-04-01

### Added

- **Thermostat-only MQTT support**: OTGW now stays online via MQTT when only a thermostat is connected; a boiler is no longer required.

### Fixed

- **MQTT throttle slot suppression**: Stable values such as Room Temperature could become permanently suppressed after a transient publish failure. The throttle slot is now only updated after a successful publish.
- **Debug Information page tooltips**: Tooltips were defined but never wired up to the device info labels; now visible on hover.

### Changed

- **Renamed "OTGW Connected" to "OpenTherm Active"**: Clearer label with updated tooltip.

---

## [1.3.3] - 2026-03-31

### Added

- **PIC-less OTGW support**: All PIC functions are automatically disabled when no PIC is detected at boot, with auto-recovery if the PIC appears later. REST API returns 503 and the UI hides PIC-specific elements.

### Fixed

- **Dashboard showing unsupported OT values**: Empty or zero values for message IDs the boiler does not support are no longer displayed; only valid responses are tracked and shown.
- **Gateway mode detection**: Non-gateway PIC firmware now correctly shows "N/A" instead of continuously polling.
- **"Home Assistant Integration" label**: Renamed to "OTGW Connected" with an accurate tooltip describing OTGW online status.

---

## [1.3.2] - 2026-03-29

### Fixed

- **File delete reliability**: The delete handler used the global `cMsg` buffer shared with MQTT, webhooks, and settings. Background tasks could overwrite it mid-operation, causing "Failed to delete file" errors and unresponsive behavior. Now uses a dedicated local buffer with proper HTTP status codes.
- **File listing**: Replaced the RAM-heavy `dirMap[]` array and bubble sort with direct LittleFS streaming. Sorting and size formatting moved to the frontend. Hidden files (`.` prefix) are now filtered out.

### Changed

- MQTT LWT developer documentation added.

---

## [1.3.1] - 2026-03-28

### Fixed

- **CS override interference**: Setpoint commands (`CS=`) from Home Assistant/MQTT are no longer intermittently overridden by the thermostat's lower setpoint. PIC settings readout triggers are now whitelisted to specific commands only.
- **PR command queue matching**: Responses like `PR: S=16.00` now correctly remove `PR=S` from the queue instead of the first `PR=` entry found, preventing unnecessary retries and queue slot waste.
- **PR=A banner dequeue**: The PIC banner response is now properly detected and removes `PR=A` from the command queue, preventing 5 unnecessary retries.
- **`strstr_P` crash**: Inverted PROGMEM/RAM arguments in the PIC settings trigger check caused an Exception (2) crash.
- **SC= time-sync bypassed queue**: The time synchronization command now goes through the command queue like all other PIC commands, preventing serial bus collisions.
- **UI footer overlap**: The log window no longer overlaps the status bar in Firefox/LibreWolf when stretched to the bottom of the screen.

### Added

- **Ser2net awareness**: The command queue detects traffic from port 25238 (OTmonitor) and pauses queue processing for 2 seconds to avoid conflicting commands. Conflicting queue entries are automatically removed.

### Changed

- **Non-blocking PIC queries**: `PR=` settings and gateway mode queries are now fully asynchronous, no longer blocking the HTTP server.
- **Queue code**: Deduplicated queue removal logic into a single `removeFromCmdQueue()` helper.

---

## [1.3.0] - 2026-03-26

### Added

- **PIC gateway settings panel**: All 15 PIC configuration registers (setpoint override, GPIO, LEDs, tweaks, smart power, thermostat detection, voltage reference, etc.) exposed via REST API (`/api/v2/pic/settings`), MQTT (`otgw-pic/settings/*`), and a new "Gateway Settings" section in the Web UI. Human-readable formatting, color-coded live/cached indicators, and browser localStorage caching per hostname for up to 7 days.
- **Single-click GitHub release OTA**: The update page lists GitHub releases with Installed/Update/Rollback badges. One-click download and flash with semver-aware version comparison including pre-release tags and Intel HEX integrity validation for PIC firmware.
- **Optional HTTP Basic Auth**: Settings, maintenance, file-management, reboot, and OTA routes can be protected with an admin password via the Protected Endpoints Password setting.
- **Configurable MQTT publish gating**: OpenTherm and `PS=1` summary data can be rate-limited to reduce MQTT broker load and WiFi chatter, with automatic status republish after boot and reconnect.
- **Full `PS=1` summary integration**: `PS=1` output is now parsed into the normal data pipeline, published to MQTT, and exposed through Home Assistant discovery.
- **Monitor-page command bar**: Send one-shot OTGW PIC commands (`TT=20.5`, `GW=R`, etc.) directly from the Web UI with command/response/error feedback in the log.
- **Light/dark theme toggle button**: Switch between themes with a single click; preference persists across sessions.
- **Triple-reset WiFi recovery**: Three quick hardware resets reopen the captive portal and clear stale WiFi credentials without requiring a reflash.
- **Safer OTA/LittleFS flashing**: Reboot verification via `/api/v2/health`, browser backups of `settings.ini` and `dallas_labels.ini`, WiFi reconnect suppressed during flash writes, full partition erase before write.
- **OTGW simulation mode**: Test firmware and Web UI without physical hardware. SIMULATION badge shown in the monitor header.
- **Crash log endpoint**: `/api/v2/device/crashlog` exposes ESP8266 crash information for diagnostics.
- **OTGW event reporting**: PIC restart, serial overrun, and RX errors forwarded via MQTT and WebSocket.
- **Heap memory in status**: Free heap and fragmentation shown in the Web UI footer and device info API.
- **GPIO conflict detection**: Conflicting GPIO pin assignments detected and warned about at boot.

### Fixed

- **ESP hostname reverting to ESP-XXXXXX**: Deep audit and fix of all hostname code paths; hostname now set before `WiFi.begin()`, before/after `configTime()`, and after SDK auto-connect.
- **OTA filesystem corruption**: WiFi reconnect suppressed during flash writes; full LittleFS partition erased before writing.
- **IP validation**: Only `255.255.255.255` is now rejected; valid addresses containing a `255` octet are no longer blocked.
- **Boot-time restart cleanup**: Prevents spurious service restarts immediately after startup.
- **Webhook payload truncation**: Buffer widened to accommodate full webhook payloads after reboot.
- **File Explorer delete**: File deletion works consistently again.
- **NTP hostname**: `startNTP()` moved after `startWiFi()` so the configured hostname is active.
- **MQTT subscription truncation**: Buffer size increased for long topic strings.
- **WiFi portal false trigger**: Stale RTC data after USB flash no longer triggers triple-reset detection.

### Changed

- **ArduinoJson removed**: All JSON paths use bounded manual handling, reducing flash and RAM usage.
- **Settings/state reorganized**: 62+ flat globals replaced with `OTGWSettings` and `OTGWState` structs.
- **String class eliminated from hot paths**: Protocol, settings, and HTTP handlers use `char[]` buffers, reducing heap fragmentation.
- **MQTT autodiscovery optimized**: Streaming template rendering and in-place line parsing replace bulk buffer allocation.
- **Non-blocking WiFi reconnect**: State machine replaces the blocking 30-second reconnect loop.
- **REST API v2 completed**: Dispatch table routing; all remaining v1 calls migrated.
- **Security hardening**: Centralized auth for all POST/PUT in API dispatcher; CORS wildcard replaced with dynamic origin; webhook SSRF prevention via DNS resolution; CSRF validation rewritten without String class; XSS fix in statistics table.
- **Dead code removal**: ~450 lines of legacy v1 JSON functions, unused helpers, dead enums, and stale CSS removed.
- **Stack pressure**: ~1,400 bytes freed via centralized `otTopic` buffer and static local buffers in hot-path functions.
- **WiFiManager**: Upgraded from 2.0.15-rc.1 to stable 2.0.17.

---

## [1.2.0] - 2026-03-02

### Added

- **Comprehensive Home Assistant auto-discovery**: All OpenTherm message types automatically exposed to Home Assistant, 309 discovery configurations across 80+ message IDs covering heating, cooling, solar thermal, DHW, ventilation/heat recovery, CH2, relative humidity, operational counters, and system status. No manual YAML required.
- **Webhook support**: Configurable outbound HTTP call triggered on any OpenTherm status bit change (e.g. flame on/off). Separate URL, payload, and content type for on/off events. Restricted to local network URLs; disabled by default.
- **Source-separated MQTT topics**: Optional `mqttseparatesources` setting publishes per-source topics (`<metric>/thermostat`, `<metric>/boiler`, `<metric>/gateway`) alongside the existing unsuffixed topics for backward compatibility.
- **OpenTherm v4.2 protocol alignment**: Added missing message IDs 39 and 93-97; corrected direction flags, type semantics, and units for several IDs; added legacy ID compatibility profile (`AUTO` / `V4X_STRICT` / `PRE_V42_LEGACY` modes) for IDs 50-55 and 58-63.

### Fixed

- **`MQTTseparatesources` not persisted**: Setting was written to `settings.ini` but never read back on boot, silently resetting to `false` after every reboot.
- **Gateway mode parsing**: Fixed `PR=M` response parsing (`M=G`/`M=M`); added explicit detecting/unknown state.
- **MQTT/HA topic typos**: `eletric_production` → `electric_production`, `solar_storage_slave_fault_incidator` → `solar_storage_slave_fault_indicator`, and several `vh_*_ventilation_*` spelling fixes.
- **HA discovery mismatches**: `vh_configuration_*` now keyed to correct message ID 74; `Hcratio` discovery `stat_t` corrected; `FanSpeed` split into `FanSpeed_setpoint_hz` and `FanSpeed_actual_hz` (Hz).
- **MQTT autoconfig re-entry**: Shared static buffer workspace and scoped re-entry lock prevent buffer clobbering during concurrent auto-configuration runs.

### Changed

- **REST API v0 and v1 removed**: All `/api/v0/` and `/api/v1/` endpoints now return **410 Gone**. Only `/api/v2/` remains.
- **ArduinoJson dependency removed**: Settings I/O replaced with lightweight streaming helpers (`wStrF`, `wBoolF`, `wIntF`, `parseSettingsLine()`), reducing flash and RAM.
- **Device info API key renames**: `gatewaymode`/`mode` → `otgwmode`; `wifiqualitytldr` → `wifiquality_text`.
- **Runtime safety hardening**: OT map bounds checks in parser and REST paths; safe fallback metadata for unknown IDs; `sendOTGWvalue()` validates message ID range before map access.
- **Serial line buffer**: Increased to 512 bytes (PS=1 summary lines can exceed 256 bytes).

### Removed

- **REST API v0 and v1**: Removed (see above). Requests to these paths return 410 Gone.

### Breaking Changes

- REST API v0 and v1 endpoints removed: migrate to `/api/v2/`.
- MQTT topic renames (OpenTherm v4.2 alignment): delete orphaned Home Assistant entities after upgrading. See [docs/fixes/opentherm-v42-mqtt-breaking-changes.md](docs/fixes/opentherm-v42-mqtt-breaking-changes.md).
- `FanSpeed` (rpm) split into `FanSpeed_setpoint_hz` + `FanSpeed_actual_hz` (Hz).
- Source-specific MQTT topics changed from underscore-separated (`TSet_thermostat`) to path-separated (`TSet/thermostat`).

---

## [1.1.0] - 2026-02-22

### Added

- **Dallas sensor custom labels**: Inline non-blocking label editor in Web UI. Labels stored in `/dallas_labels.ini` on LittleFS with zero backend RAM usage (max 16 characters per label). Automatic backup/restore during filesystem flash.
- **Dallas sensor graph visualization**: DS18x20 sensors automatically appear in the real-time temperature graph with a 16-color palette. Sensor labels displayed in graph legend.
- **Dallas sensor REST API**: `GET /api/v2/sensors/labels` and `POST /api/v2/sensors/labels` for bulk label management.
- **RESTful API v2**: 13 new `/api/v2/` endpoints with consistent JSON error responses (`{"error":{"status":N,"message":"..."}}`), proper HTTP status codes (202 Accepted for async operations), CORS support, OPTIONS preflight, and RESTful resource naming. Full OpenAPI 3.0 specification in `docs/api/openapi.yaml`. API compliance score improved from 5.4 to 8.5/10.
- **WebUI data persistence**: Automatic log data persistence to browser `localStorage` with debounced 2-second saves, dynamic buffer sizing, and auto-restore on page load. Log buffer cleared automatically after firmware/filesystem flash.
- **Browser debug console (`otgwDebug`)**: Full diagnostic toolkit in the browser JavaScript console: `status()`, `info()`, `settings()`, `wsStatus()`, `wsReconnect()`, `otmonitor()`, `logs()`, `api()`, `health()`, `sendCmd()`, `exportLogs()`, `exportData()`, `persistence()`.
- **Non-blocking modal dialogs**: Custom HTML/CSS modals replace blocking `prompt()`/`alert()` calls; WebSocket data flow continues uninterrupted while a modal is open.
- **PS mode detection**: Automatic detection of `PS=1` from the OTGW PIC. When active, hides the OT log section, disables WebSocket OT streaming, and suppresses time-sync commands (improves Domoticz compatibility). WebSocket events broadcast on PS mode transitions.
- **Gateway mode overhaul**: Complete refactor of detection and display logic. REST API field renamed from `mode` to `otgwmode`. Gateway mode polling limited to once per minute.
- **Heap memory health system**: 4-level monitoring (CRITICAL <3 KB, WARNING 3-5 KB, LOW 5-8 KB, HEALTHY >8 KB) with adaptive throttling and WebSocket backpressure control.
- **ADR-030 through ADR-035**: Six new Architecture Decision Records covering heap memory monitoring, two-microcontroller coordination, no-auth LAN security model, Dallas sensor labels, non-blocking modals, and RESTful API compliance.

### Fixed

- **MQTT auth after upgrade from v0.10.x**: MQTT credentials are now automatically whitespace-trimmed on boot and on change. Invisible trailing spaces from text editor copy/paste no longer cause authentication failures.
- **Slow Web UI** (index.html loaded into RAM): Replaced full-file-to-RAM loading (`readString()`) with streaming chunked transfer encoding. 95% reduction in RAM used for file serving.
- **Settings reverting to defaults**: Settings now written to flash synchronously before HTTP confirmation. ArduinoJson replaces fragile string-split parsing.
- **Serial buffer**: `MAX_BUFFER_READ` increased to 512 bytes; overflow now discards the corrupt partial line entirely rather than processing it.
- **Out-of-bounds write on message ID 255**: `msglastupdated` array enlarged from `[255]` to `[256]`.
- **Wrong MQTT hour bitmask**: Mask `0x0F` truncated hours 16-23, corrupting night setpoint schedules. Fixed to `0x1F`.
- **`is_value_valid()` wrong data source**: Function used global `OTdata` instead of the passed parameter.
- **ISR race conditions in S0 pulse counter**: TOCTOU races, missing `volatile`, and `uint8_t` overflow on high pulse rates fixed.
- **Reflected XSS**: Request URI injected into HTML error page without escaping. Added HTML entity escaping.
- **GPIO outputs non-functional**: Feature was gated by a debug flag, making it completely non-functional in production builds.
- **750 ms blocking Dallas sensor read**: Replaced with async non-blocking mode.
- **Disconnected sensor publishing -127°C**: Added `DEVICE_DISCONNECTED_C` guard to suppress publishing.
- **File descriptor leak**: File opened before existence check; reordered to check existence first.
- **Null pointer crash on malformed MQTT topics**: Added `strtok()` null guards throughout MQTT callback.
- **Settings flash wear**: 20 separate flash writes per save operation reduced to 1 via 2-second debounce.
- **Year overflow**: Year stored in `int8_t` (overflows at year 2128 and cannot represent 2026). Changed to `int16_t`.
- **Dark mode PIC firmware icons**: Black icons invisible in dark mode; fixed with `filter: invert(1)` in dark mode CSS.
- **Settings persistence**: Deferred save timer could be lost before firing on reboot; now synchronous write before HTTP 200.

### Changed

- **Frontend fully migrated to v2 API**: Zero legacy API calls remain in `index.js`.
- **OTmonitor refresh interval**: Improved from 5 s to 1 s for more responsive UI.
- **`getOTGWValue()` refactored**: Eliminates `String` allocations; uses C-string buffers.
- **Build system**: `version.hash` always generated; centralized `config.py`; reusable GitHub Actions composite actions; automated release workflow publishing `.elf`, `.bin`, and `.littlefs.bin` artifacts.
- **CI/CD**: New ADR Compliance workflow to detect architectural file changes and validate ADR references.
- **Documentation**: OpenTherm v4.2 specification converted to searchable Markdown.

### Deprecated

- REST API v0 and v1 endpoints deprecated; scheduled for removal in v1.3.0 (removed in v1.2.0). Migrate to `/api/v2/`.

### Breaking Changes

- Gateway mode field in REST API response renamed from `mode` to `otgwmode`. Update any custom integrations that read this field directly.

---

## [1.0.0] - 2026-02-08

### Added

- **Real-time graphing**: ECharts-based interactive graphs for OpenTherm data (temperatures, setpoints, pressure) with adjustable time windows directly in the Web UI.
- **Statistics dashboard**: Dedicated tab with session and long-term heating system statistics.
- **WebSocket architecture**: Moved from HTTP polling to WebSockets for live data (logs, status, updates). Significantly reduces network overhead and latency.
- **Dark mode**: Fully integrated dark theme that respects system preferences or can be toggled manually; state saved across sessions.
- **Live log viewer**: Re-engineered with WebSockets for true real-time streaming. Includes filtering, pausing, and raw message decoding.
- **File System Explorer**: Redesigned file manager with upload/download/delete capabilities.
- **MQTT Auto Discovery**: Enhanced Home Assistant integration with improved stability, reliable reconnections, and cleaner entity naming.
- **Stream logging**: Ability to stream OpenTherm logs to files on the file system for troubleshooting.
- **Interactive flash tool**: Improved `flash_esp.py` script for firmware updates.
- **PIC firmware upgrade**: Safer PIC controller flashing from the Web UI with binary data validation.
- **Live OTA progress**: Real-time progress bars and status messages during firmware updates via WebSocket.
- **Settings preservation**: Smart preservation of configuration during firmware upgrades.
- **Evaluation tool**: `evaluate.py` for code quality checks (PROGMEM usage, unsafe patterns).
- **Architecture Decision Records (ADRs)**: ADR system established in `docs/adr/`.
- **Legacy Dallas sensor format**: Added setting for legacy Dallas sensor ID format.

### Fixed

- **PIC flashing crashes**: Fixed critical crashes during PIC firmware updates due to binary data handling.
- **MQTT buffer fragmentation**: Improved reconnection logic and buffer management.
- **Timezone initialization**: Fixed timezone initialization issues.
- **CSRF protection**: Added CSRF protection and better input sanitization.
- **Multiple Exception (2) and Exception (28) crashes**: Related to memory access patterns.

### Changed

- **Build system**: Removed `make` dependency; fully integrated `arduino-cli`.
- **Log viewer**: Switched from HTTP polling to WebSockets.
- **Memory**: Aggressive optimization of string literals using `F()` and `PSTR()`.
- **Responsive design**: Improved settings pages and controls for mobile/desktop.

### Removed

- **HTTP polling for logs**: Replaced by WebSocket streaming.
- **Legacy commented-out code and unused libraries**.

### Breaking Changes

- Default GPIO for Dallas sensors changed to GPIO 10 to match standard hardware.
- Some settings may need re-verification due to new preservation logic (auto-migration attempted).

---

## [0.10.3] - 2024-04-17

Legacy release. See git history for details.

## [0.10.x] and earlier

Legacy releases. See git history for details.

[Unreleased]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.1.0-beta.12...HEAD
[2.1.0-beta.12]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.1.0-beta.7...v2.1.0-beta.12
[2.1.0-beta.7]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.1.0-beta.2...v2.1.0-beta.7
[2.1.0-beta.2]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.4...v2.1.0-beta.2
[2.0.5]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.4...v2.0.5
[2.0.4]: https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4
[2.0.1]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0...v2.0.1
[2.0.0]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.1044...v2.0.0
[2.0.0-beta.1044]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.1017...v2.0.0-beta.1044
[2.0.0-beta.1017]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.999...v2.0.0-beta.1017
[2.0.0-beta.999]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.934...v2.0.0-beta.999
[2.0.0-beta.934]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.895...v2.0.0-beta.934
[2.0.0-beta.895]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.883...v2.0.0-beta.895
[2.0.0-beta.883]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.861...v2.0.0-beta.883
[2.0.0-beta.861]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.855...v2.0.0-beta.861
[2.0.0-beta.855]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.835...v2.0.0-beta.855
[2.0.0-beta.835]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.823...v2.0.0-beta.835
[2.0.0-beta.823]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.813...v2.0.0-beta.823
[2.0.0-beta.813]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.777...v2.0.0-beta.813
[2.0.0-beta.777]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.774...v2.0.0-beta.777
[2.0.0-beta.774]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.767...v2.0.0-beta.774
[2.0.0-beta.767]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.750...v2.0.0-beta.767
[2.0.0-beta.750]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.736...v2.0.0-beta.750
[2.0.0-beta.736]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.732...v2.0.0-beta.736
[2.0.0-beta.732]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.706...v2.0.0-beta.732
[2.0.0-beta.706]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.694...v2.0.0-beta.706
[2.0.0-beta.694]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.642...v2.0.0-beta.694
[2.0.0-beta.642]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.641...v2.0.0-beta.642
[2.0.0-beta.641]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.637...v2.0.0-beta.641
[2.0.0-beta.637]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.636...v2.0.0-beta.637
[2.0.0-beta.636]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.635...v2.0.0-beta.636
[2.0.0-beta.584]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.581...v2.0.0-beta.584
[2.0.0-beta.581]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.574...v2.0.0-beta.581
[2.0.0-beta.574]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.558...v2.0.0-beta.574
[2.0.0-beta.558]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.537...v2.0.0-beta.558
[2.0.0-beta.537]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.535...v2.0.0-beta.537
[2.0.0-beta.535]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.522...v2.0.0-beta.535
[2.0.0-beta.522]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.504...v2.0.0-beta.522
[2.0.0-beta.504]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.503...v2.0.0-beta.504
[2.0.0-beta.503]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.496...v2.0.0-beta.503
[2.0.0-beta.496]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.474...v2.0.0-beta.496
[2.0.0-beta.474]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.458...v2.0.0-beta.474
[2.0.0-beta.458]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.452...v2.0.0-beta.458
[2.0.0-beta.452]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.451...v2.0.0-beta.452
[2.0.0-beta.451]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.438...v2.0.0-beta.451
[2.0.0-beta.438]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.432...v2.0.0-beta.438
[2.0.0-beta.432]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.428...v2.0.0-beta.432
[2.0.0-beta.428]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.418...v2.0.0-beta.428
[2.0.0-beta.418]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.410...v2.0.0-beta.418
[2.0.0-beta.410]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.405...v2.0.0-beta.410
[2.0.0-beta.405]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.401...v2.0.0-beta.405
[2.0.0-beta.401]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.392...v2.0.0-beta.401
[2.0.0-beta.392]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.382...v2.0.0-beta.392
[2.0.0-beta.382]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.374...v2.0.0-beta.382
[2.0.0-beta.374]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.360...v2.0.0-beta.374
[2.0.0-beta.339]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.323...v2.0.0-beta.339
[2.0.0-beta.323]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.294...v2.0.0-beta.323
[2.0.0-beta.294]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.250...v2.0.0-beta.294
[2.0.0-beta.250]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.237...v2.0.0-beta.250
[2.0.0-beta.237]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.224...v2.0.0-beta.237
[2.0.0-beta.224]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.218...v2.0.0-beta.224
[2.0.0-beta.218]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.203...v2.0.0-beta.218
[2.0.0-beta.203]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.174...v2.0.0-beta.203
[2.0.0-beta.174]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.170...v2.0.0-beta.174
[2.0.0-beta.170]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.167...v2.0.0-beta.170
[2.0.0-beta.167]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.162...v2.0.0-beta.167
[2.0.0-beta.162]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.158...v2.0.0-beta.162
[2.0.0-beta.158]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.144...v2.0.0-beta.158
[2.0.0-beta.144]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.130...v2.0.0-beta.144
[2.0.0-beta.130]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.118...v2.0.0-beta.130
[2.0.0-beta.118]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.105...v2.0.0-beta.118
[2.0.0-beta.105]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.99...v2.0.0-beta.105
[2.0.0-beta.99]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.95...v2.0.0-beta.99
[2.0.0-beta.95]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.77...v2.0.0-beta.95
[2.0.0-beta.77]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.62...v2.0.0-beta.77
[2.0.0-beta.62]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.60...v2.0.0-beta.62
[2.0.0-beta.60]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.38...v2.0.0-beta.60
[2.0.0-beta.38]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.11...v2.0.0-beta.38
[2.0.0-beta.11]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.10...v2.0.0-beta.11
[2.0.0-beta.10]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.9...v2.0.0-beta.10
[2.0.0-beta.9]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.8...v2.0.0-beta.9
[2.0.0-beta.8]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.7...v2.0.0-beta.8
[2.0.0-beta.7]: https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.0-beta.1...v2.0.0-beta.7
[2.0.0-beta.1]: https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.1
[2.0.0-beta]: https://github.com/rvdbreemen/OTGW-firmware/compare/v1.3.5...HEAD
[1.3.5]: https://github.com/rvdbreemen/OTGW-firmware/compare/v1.3.4...v1.3.5
[1.3.4]: https://github.com/rvdbreemen/OTGW-firmware/compare/v1.3.3...v1.3.4
[1.3.3]: https://github.com/rvdbreemen/OTGW-firmware/compare/v1.3.2...v1.3.3
[1.3.2]: https://github.com/rvdbreemen/OTGW-firmware/compare/v1.3.1-fix...v1.3.2
[1.3.1]: https://github.com/rvdbreemen/OTGW-firmware/compare/v1.3.0...v1.3.1-fix
[1.3.0]: https://github.com/rvdbreemen/OTGW-firmware/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/rvdbreemen/OTGW-firmware/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/rvdbreemen/OTGW-firmware/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.0.0
