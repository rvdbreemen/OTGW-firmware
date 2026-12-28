# Breaking Changes Log

This document is the cumulative log of breaking changes from **v1.0.0** onwards. Always check this file before upgrading your firmware if you skip versions, especially if you rely heavily on custom automations via MQTT or precise data structure parsing directly from the REST API endpoints.

---

## 2.0.0

### Coming from 1.x (v1.7.9): what changes

Checked against the last 1.x release, v1.7.9. MQTT on-change publishing, the `resetgateway` payload `"1"` with its 5 s limit, the base-topic rules of ADR-066, and the Home Assistant availability (the birth/LWT pair on the base topic) are the same in v1.7.9 and 2.0.0, so they are not breaking for a 1.x user.

- **Hardware: ESP32-S3 only.** 2.0.0 does not run on the ESP8266 (Wemos D1 mini, NodeMCU). Replace the module with a LOLIN S3 Mini; the OTGW board and the PIC stay. We do not advise the S3 Mini Pro: its display does not work. Going back to 1.x means putting the Wemos back.
- **First flash over USB.** The S3 is flashed once with `flash_otgw`; after that updates go over WiFi. A 1.x zip does not run on the S3 and a 2.0.0 zip does not run on the ESP8266.
- **GPIO numbers differ.** A GPIO setting from a 1.x `settings.ini` points to another hole on the S3. Set the Dallas, S0 and output pins again after restoring the settings.
- **Home Assistant makes new entities, always.** 2.0.0 gives every entity another internal id than 1.x: `otgw-<MAC>-<name>` became `otgw-<MAC>-pic_<name>`, or `esp_`, `sensors_`, `sat_` or `otd_` in place of `pic_` (ADR-140). So this also happens when you restore your 1.x `settings.ini`. The old entities stay in Home Assistant next to the new ones, and the new ones can get a name that ends in `_2`. Older notes said that a restored `settings.ini` keeps your entities; that was wrong. To clean up, delete the OTGW device in Home Assistant, restart the gateway, and give the new entities their old names where needed: see "Notes When Upgrading from v1.x" in [chapter 2 of the manual](manuals/en/ch02-hardware-setup.md). We read this in the code of both versions and did not try it with a real Home Assistant.
- **MQTT topics and the unique id.** The default unique id, a part of every topic, is `otgw-` plus the MAC address, and the S3 has another MAC address. Restore the 1.x `settings.ini` (or copy the Unique id) to keep the topics for your own automations. With a restored 1.x `settings.ini` the 37 OpenTherm on/off values also keep their 1.x topic names. A fresh start gets the new names; **Legacy OT topic layout** in Settings > MQTT switches back.
- **Default hostname `OTGW2`** for a fresh install (1.x: `OTGW`). A restored `settings.ini` keeps its hostname.
- **Web UI.** The v2 web UI replaces the classic web UI of 1.x (ADR-192); the File Manager stays as the recovery page.
- **SAT is new and off by default.** While SAT is enabled, the gateway refuses `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`, `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=` from MQTT, REST and the serial bridge (see below). With SAT off, the gateway behaves as in 1.x.
- **The gateway pauses most of its own `PR=` queries while a client is connected to port 25238** (GH #715). In that time it does not refresh the gateway mode, the PIC temperature sensor and the PIC settings by itself. Opening the PIC page or `GET /api/v2/pic/settings` still reads the PIC settings, at most once per 5 minutes; during such a readout the client can see answers it did not ask for.
- **Your own scripts: check the status code.** When an answer does not fit in memory, a read gets status 503 and an action gets status 500, or the connection is closed (see below).
- **Your own scripts: send a plain number for a decimal setting.** A value with a unit or other text gets status 400 (see below).
- **Licence:** GNU GPLv3 (1.x: MIT).

The entries below this one were written during the 2.0.0 alphas and betas. Those about SAT and OT-Direct matter only to users of those builds or of that hardware.

### Behaviour change: remote telemetry on also means that the gateway is registered (TASK-3913, ADR-429)

Until now these were two separate choices. When remote telemetry is on, the browser now registers the gateway the next time somebody opens its page, without a question, and again after each update. This also goes for a gateway whose registration was turned off before. The page shows once what was sent. With remote telemetry off nothing changes.

**Who is affected:** users with remote telemetry on who turned the registration off.

**What to do:** nothing, if that is fine. If you do not want to be registered, turn off remote telemetry in Settings > System before the update, and check there that gateway registration is off too.

### Behaviour change: frost protection also works with a thermostat connected and with SAT on (TASK-3772, TASK-3780)

When the room is 6 °C or colder and nobody asks the boiler for heat, the gateway asks for water of 30 °C until the room is 7 °C. Before, it did so only with SAT off and without a thermostat. The room temperature of the thermostat now counts too. A `CS=` below 8 no longer switches frost protection off; a `CS=` of 8 or higher still goes first. There is no setting to switch it off.

**Who is affected:** users who let a house get colder than 6 °C on purpose, and scripts that expect `frost_guard_active` to be false while SAT is on or a thermostat is connected.

**Migration:** none in the gateway: there is no setting for it. It does nothing without a room temperature.

### Changed: MQTT topics of the maximum boiler capacity in summary mode (TASK-3879)

With `PS=1` the gateway published message 15 on `MaxCapacityMinModLevel_value_hb` and `MaxCapacityMinModLevel_value_lb`. It now uses `MaxCapacityMinModLevel_hb_u8` and `MaxCapacityMinModLevel_lb_u8`, the same topics as in normal mode.

**Who is affected:** only users who run the gateway in summary mode and read one of the two old topics in their own automation.

**What to do:** read the new topics. The Home Assistant entities already use them.

### Removed: support for ESP32-S3 modules with octal flash (TASK-3745, ADR-392)

The firmware no longer contains the driver for octal flash chips. That leaves more internal memory free.

**Who is affected:** only a gateway with a module that has octal flash, such as the ESP32-S3-WROOM-2. No board that we support has one: the LOLIN S3 Mini in the Original OTGW and the module of the OTGW32 have quad flash.

**Migration:** do not install this version on such a module. Use a supported module.

### Changed: `supports_pump_control` is the other way round, and `supports_remote_reset` is now `supports_remote_water_filling` (TASK-3885, ADR-416)

Both MQTT topics come from the boiler's configuration, MsgID 3. There a 1 means that the boiler does **not** allow the pump control function, or does **not** have the remote water filling function. The topics gave the bit itself, so they said the opposite of their name.

| Old topic | Old meaning of `ON` | New topic | New meaning of `ON` |
| --------- | ------------------- | --------- | ------------------- |
| `supports_pump_control` | Not allowed | `supports_pump_control` | Allowed |
| `supports_remote_reset` | Not available | `supports_remote_water_filling` | Available or unknown |

"Unknown", because a boiler with OpenTherm 2.2 or older cannot tell. The gateway removes the old topic and the old Home Assistant entity `supports_remote_reset` from the broker by itself.

**Who is affected:** automations and dashboards that use these two topics or their Home Assistant entities.

**Migration:** swap `ON` and `OFF`, and replace `supports_remote_reset` with `supports_remote_water_filling`. The history of the old entity does not move to the new one. With `mqttuselegacyottopics = true` the values do not change: `master_low_off_pump_control_function` and `remote_water_filling_function` still give the bit itself, as in 1.x.

### Changed: an OTGW32 refuses a wrong number in eight commands (TASK-3876, TASK-3878)

`UI=`, `KI=`, `CR=`, `CM=`, `AA=`, `DA=` and `TP=` refuse a text or a number out of range and change nothing. Before, a text counted as 0. `RR=` now also refuses a text and a number above 255; before, `RR=257` sent request 1. `POST /api/v2/otdirect/overrides?action=sr` always reads the value as hexadecimal and refuses a message ID that is not a number from 0 to 127. Before, a value without a letter was read as decimal.

**Who is affected:** scripts and automations that send these commands to an OTGW32.

**Migration:** send only the number. Write the value of a stored response in hexadecimal: `0100` is now 0x0100.

### Behaviour change: an OTGW32 now sends cooling, the second heating circuit and the ventilation settings (TASK-3877)

Without a thermostat `CL=` now also switches cooling on, and `C2=` the second heating circuit; before, the boiler got only the value. The ventilation settings now reach the ventilation unit; before, they were stored but never sent. The gateway no longer asks for the solar storage status by itself, because that request also told the solar system to switch off.

**Who is affected:** users of an OTGW32 who use `CL=` or `C2=` without a thermostat, who have a ventilation unit, or who read the solar storage status.

**Migration:** check the ventilation settings before the update: a setting that is already on sends a real command after the update. The two bypass settings are not on the page of an older version: read all four with `GET /api/v2/otdirect/settings` (`vent_enable`, `open_bypass`, `auto_bypass` and `free_vent_enable`), or check them under Settings, OT-Direct, right after the update. They are off by default, and with all four off nothing changes. Send `CE=0` or `H2=0` to switch cooling or the second circuit off. The solar storage status is updated only when a thermostat asks for it.

### Behaviour change: a room temperature sent over MQTT or REST is valid for 5 minutes (TASK-3771)

It was valid for 6 hours. After the last value SAT now goes on for 5 minutes and then takes the next room source; the frost guard no longer starts on an old value. The update changes a stored "Sensor max age" of 6 hours (21600), the old default, to 5 minutes (300) once; every other value stays. The solar surplus keeps its 6 hours and has its own setting, `pv_surplus_max_age`. On the OTGW32 a value sent to `otgw32/room_temp` goes to the boiler for 5 minutes at most, and a retained message on that topic is ignored.

**Who is affected:** users who send a room temperature only when it changes.

**Migration:** repeat the value, for example every minute, also when it did not change. The manual has a Home Assistant example. Or choose a longer "Sensor max age".

### Changed: an OTGW32 no longer confirms a command that does not fit in the queue to the boiler (TASK-3860, TASK-3862)

`TT=`, `TC=`, `BS=` and `TP=` get no answer when the queue to the boiler is full, and nothing is sent. Before, they were confirmed and could be lost.

**Who is affected:** scripts and automations that send these commands to an OTGW32. `TT=`, `TC=` and `BS=` only without a thermostat.

**Migration:** when no answer comes, send the command again after a few seconds.

### Changed: a sensor value that is missing or too old is left out (TASK-3856, TASK-3858, TASK-3863, TASK-3864)

`temp`, `hum` and `battery` are left out of `GET /api/v2/sat/ble/discovery` when the sensor has not sent them, and `temp` and `hum` also when they are older than 5 minutes. Before, they were 0 or old. `outside_temperature.valid` becomes false when the value of the weather service is an hour old.

**Who is affected:** scripts that read these fields.

**Migration:** treat a missing field as "no value".

### Changed: three new keys in the settings for the registration of a gateway (TASK-3835)

`GET /api/v2/settings` also gives `statistics`, `statisticsasked` and `statisticsreported`. A POST of `statistics` or `statisticsreported` needs `source`; without it the answer is status 400.

**Who is affected:** scripts that read all settings and send them back.

**Migration:** leave these three keys out.

### Changed: Bluetooth searches only when a sensor is chosen or after a Rescan (TASK-3691)

On a board with extra memory (PSRAM) Bluetooth started at every restart. It now starts at a restart only when a sensor is chosen: as the room sensor, for an area, or with a name or a key. Without a chosen sensor `sat/ble_sensor_count` is 0 and `GET /api/v2/sat/ble/discovery` gives no fresh values, until a search is started. The new fields `scanning` and `scan_state` in that answer say whether the search runs, and if not, why.

**Who is affected:** users who have Bluetooth sensors but never chose one, and scripts that read the list of sensors.

**Migration:** press **Rescan** on the Sensors page and choose the sensor. A script sends `POST /api/v2/sat/ble/rescan` once after each restart. The search starts only with 72,000 B of free memory.

### Behaviour change: an OTGW32 without a thermostat sends about one OpenTherm message per second (ADR-378, TASK-3774)

In standalone master mode the OTGW32 sent up to 10 messages per second. It now sends one per second, like the PIC. Every value still comes in, but less often: boiler status every 2 to 4 s, flow temperature about every 10 to 15 s, return temperature and modulation about every 15 to 23 s, the other temperatures about once a minute, and configuration and counters about every 10 minutes. After a restart the last values can take some minutes to appear.

The message interval (`MI=`, setting `OTDmsginterval`) has a new default of 1000 ms. A stored 100, the old default, becomes 1000 once at the first start; every other value stays. A value above 1000 works as 1000.

**Who is affected:** OTGW32 units in standalone master mode, and automations that expect a new value every few seconds.

**Migration:** none needed. Set the message interval back to 100 after the update to send faster; that value then stays.

### Behaviour change: `HW=A` on an OTGW32 without a thermostat switches hot water off (TASK-3776)

`HW=A` gives the choice for hot water back to the thermostat. Without a thermostat it switched hot water on until the next restart, and off after it. It is now off at once, as on the gateway with a PIC.

**Who is affected:** users of an OTGW32 without a thermostat who send `HW=A` to get hot water.

**Migration:** send `HW=1` to keep hot water on, `HW=0` to switch it off.

### Changed: a whole-number setting refuses other text (TASK-3782)

`POST /api/v2/settings`, `POST /api/v2/sat/settings/<name>` and `POST /api/v2/otdirect/settings` answer with status 400 when a whole-number setting gets a value that is not a whole number. `5.0` is accepted as 5. `5.7`, which was read as 5, and `1.000` are refused. Before, an empty value or letters were stored as 0 or as the lowest allowed value. Over MQTT such a value is ignored without an answer, and the old value stays.

**Who is affected:** scripts and automations that send an empty value, a unit or a number with decimals to a whole-number setting.

**Migration:** send only the whole number.

### Changed: SAT temperatures and the PV surplus over REST refuse a decimal comma (TASK-3782)

The SAT routes for the target, the room, outdoor and area temperature and the PV surplus answer with status 400 for a quoted value with a comma. Before, `"20,5"` for the target was stored as 20.

**Who is affected:** scripts that send these values with a comma.

**Migration:** send a decimal point: `20.5`.

### Changed: OTGW32 `room_temp` and `room_setpoint` over MQTT take only a number (TASK-3808)

`otgw32/room_temp` and `otgw32/room_setpoint` ignore a message that is not one number. Before, a text such as `unavailable` was read as 0 and sent to the boiler, `20,5` was read as 20 and `21.5 °C` as 21.5. The value that was sent before stays in force.

**Who is affected:** users of an OTGW32 with automations that send these values with a comma, a unit or a text.

**Migration:** send only the number, with a decimal point.

### Behaviour change: OTGW32 master mode is only for a boiler without a thermostat (TASK-1728)

When a thermostat sends its first valid message, an OTGW32 in master mode changes to gateway mode, also when you chose master mode yourself. Choosing master mode while a thermostat is connected stores the choice and does not start it.

**Who is affected:** users of an OTGW32 who run master mode with a thermostat on the wires.

**Migration:** none needed when the thermostat may be in control. To keep master mode, first switch off "Enable slave (thermostat) passthrough" (`OTDenableslave`). Then choose master mode, or press "Switch to master" when master mode is already chosen, and save. The thermostat then gets no answer.

### Behaviour change: the power that the boiler reports replaces "Boiler capacity" and "Boiler minimum power" (TASK-3784)

When the boiler reports its maximum power and its lowest level (MsgID 15), SAT uses those values before your own settings, and the gateway saves them in `SATboilercapacity` and `SATboilerminpower`, at most once an hour, also while SAT is off. On the web page these fields are read-only while the boiler reports them. This changes the figures for power, energy and gas, not how SAT controls the heating.

**Who is affected:** users who typed their own power values and have a boiler that reports MsgID 15.

**Migration:** none needed. Write down your own values before the update if you want to compare. A typed minimum of 0.1, used to correct figures that were too high at a low flame, no longer works on such a boiler.

### Changed: a decimal setting refuses a value that is not a number (TASK-3733)

`POST /api/v2/settings` and `POST /api/v2/sat/settings/<name>` answer with status 400 when the value for a decimal setting is not one number, for example `55abc`, `55 C` or an empty value. Before, `55abc` was read as 55 and an empty value as 0. Over MQTT such a value is ignored without an answer, and the old value stays.

**Who is affected:** scripts and automations that send a unit or other text behind the number, or an empty value.

**Migration:** send only the number, with a decimal point.

### Changed: a web answer that does not fit in memory is refused, not sent half (TASK-3710)

When the gateway has no memory for the whole answer, a read (`GET`) gets status 503 and an action (`POST`, `PUT`, `DELETE`) gets status 500, or the gateway closes the connection. Until 2.0.0-beta.777 both could get status 200 with half an answer or an empty one.

**Who is affected:** your own scripts and programs that use the REST API.

**Migration:** repeat a read after a 503 or a closed connection, with a short pause. Do not repeat an action blindly after a 500 or a closed connection: it may already have been done, so read the state first.

### Behaviour change: on OT-Direct in gateway mode `TT=` and `TC=` no longer write MsgID 16 and MsgID 100 to the boiler (ADR-223, TASK-1733)

On an OT-Direct board with a thermostat (gateway mode), `TT=` and `TC=` now work like on the PIC: the value is only an answer to the thermostat. The thermostat has to read MsgID 9 (remote override room setpoint) and MsgID 100 (flags) to see it; the gateway writes nothing to the boiler for it and no longer rewrites the thermostat's own MsgID 16. Before, `TT=21.5` put WRITE 16 = 21.5 and a WRITE 100 on the bus every 15 s. The override now ends at `TT=0` / `TC=0`, at a replacement, or by the PIC rule: after the thermostat has read MsgID 9, the 4th differing MsgID 16 frame releases it (the first one, once the thermostat showed the override value). `TC=` is released by the same rule (it ran until `TC=0` before). `TT=0` / `TC=0` no longer clear a `BS=` or MQTT `room_setpoint` write on MsgID 16; use `BS=0` for that. In OT-Direct master mode (no thermostat) `TT=` / `TC=` still write MsgID 16 and MsgID 100.

**Who is affected:** OT-Direct units with a thermostat that used `TT=` / `TC=` (also through SAT's push-setpoint) to set the room setpoint seen by the boiler, and automations that clear a `room_setpoint` write with `TT=0`.

**Migration:** to write the room setpoint (TrSet) to the boiler, publish it to `otgw32/room_setpoint` (MQTT) or send `BS=<v>`; clear it with `BS=0`. A thermostat that never reads MsgID 9 never shows a `TT=` / `TC=` value.

### Changed: while SAT is enabled, external `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=` are refused too (TASK-3781)

These eight join the seven of the section below, on every channel (MQTT, REST, the stored boot commands, port 25238) and on both boards. REST answers 409. Hot water (`HW=`, `SW=`, `BW=`, `MW=`), `OT=`, `VS=`, `SC=`, `RT=`, `SB=` and everything that reads or services the gateway still pass. SAT sends its own `SH=` as before. With SAT off, nothing changes.

The MQTT topic `otgw32/room_setpoint` sets the same value as `BS=` and is refused too.

While SAT is on, a message holds one command. A message with more than one is refused as a whole, so send each command by itself.

**Who is affected:** automations and tools that send one of the eight while SAT is on. Example: a Home Assistant automation that publishes `60` to `maxchsetpt` at night. It sends `SH=60`, which has no effect any more while SAT is on.

**Migration:** set the highest flow temperature with SAT's own setting **Max flow setpoint** instead of `SH=`, or turn SAT off before you send the command. A room setpoint from `BS=` or `otgw32/room_setpoint` that was set before SAT was turned on is cleared when SAT is turned on; send it again after you turn SAT off. Every other value from before, such as summer mode or cooling, stays in force and can only be changed with SAT off.

### Changed: while SAT is enabled, external `CH=`, `MM=`, `C2=`, `H2=`, `TT=` and `TC=` are refused too (TASK-1695)

Until now only `CS=` was refused while SAT is enabled. Now `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=` and `TC=` from MQTT (the command, setpoint, constant and control-setpoint topics), REST (`POST /api/v2/otgw/commands`), the boot commands and the OT-Direct command path are refused, on the PIC and on OT-Direct boards. `HW=`, `SW=` and the other commands still pass (`SH=` and seven more are refused since TASK-3781, see above). Home Assistant automations or scripts that send one of the refused commands while SAT is on get no effect; disable SAT to control the boiler from outside. With SAT off, nothing changes. Refusals show in `GET /api/v2/sat/status` (`ext_cmd_refused`, `ext_cmd_last_refused`) and on telnet. Port 25238 on the Original OTGW (ADR-217): while SAT is enabled the bridge holds each inbound line until its CR and drops a refused command, a line with a non-text byte and a line longer than 127 characters (counted in `ext_cmd_refused` and the new `ext_bridge_dropped`); other lines pass unchanged. With SAT off the port is byte-transparent as before. A PIC firmware upgrade through OTmonitor over port 25238 (binary data) needs SAT disabled first, otherwise the data is dropped and the PIC is untouched; after one dropped binary line the rest of that connection is dropped until the client reconnects. An upgrade that has already started with SAT off stays transparent until the connection ends, also if SAT turns on meanwhile (for example through the MQTT fallback). The user boot commands (`settings.picBoot.sCommands`) are filtered like every other channel: a `MM=`, `CH=`, `CS=`, `C2=`, `H2=`, `TT=` or `TC=` among them is refused at every boot while SAT is enabled.

### Removed: the OT-Direct standalone controller (fixed flow, heating curve, PI room compensation, CH hysteresis) (TASK-1684)

SAT is now the only temperature controller on OT-Direct. The OT-Thing controller (TASK-183, TASK-582) only acted in OT-Direct master mode with SAT off. With its defaults it wrote a constant flow setpoint of 45.0 C (MsgID 1 = `0x2D00`) every 60 s.

**Master mode without SAT:** no MsgID 1 is written. CH enable (bit 0) in the MsgID 0 master status is cleared only when the unit is in master mode, no CS override is active and SAT is not enabled; while SAT is enabled it stays on, also during SAT's hand-back or before its first `CS=`. Without SAT, central heating stays off until an external `CS=` command (REST, MQTT, Home Assistant, port 25238) sets a setpoint. That `CS=` must be repeated within 63.5 s: in master mode the override expires after 63.5 s (`OT_CSC2_EXPIRY_MS` in OTDirect.ino, the PIC's window, TASK-1834), and then CH goes off again when SAT is off. A `CS=` below 8 C does not expire, as on the PIC (TASK-1917). A thermostat that writes MsgID 1 > 0 on the slave interface also sets the override and so enables CH. That thermostat TSet expires after the same 63.5 s window unless the thermostat writes it again, whatever its value (also below 8 C), so a thermostat that goes silent never leaves a stuck setpoint; a thermostat write of MsgID 1 = 0 ends the override at once, like `CS=0` (TASK-1811). The latest write wins: a thermostat TSet replaces an override set with `CS=`, and a thermostat TSet of 0 also ends it. While SAT owns the control setpoint the thermostat write changes nothing (TASK-1150). Gateway mode (the thermostat controls the boiler) is unchanged. A gateway-mode unit whose thermostat is silent at boot runs in master mode for that boot (auto-detect, `OTDautodetect`); the mode is not saved, so every boot detects again (TASK-1694). A unit on which an older build already saved master mode this way stays in master mode until you set the OT-Direct mode to gateway once. If a thermostat later writes MsgID 1 > 0 on the slave interface, CH is enabled.

**Removed settings:** `OTDchmode`, `OTDflowtemp`, `OTDflowmax`, `OTDroomsetpoint`, `OTDgradient`, `OTDexponent`, `OTDoffset`, `OTDroomcomp`, `OTDkp`, `OTDki`, `OTDkboost`, `OTDhysteresisenable`, `OTDhysteresis`.

**REST:** `GET /api/v2/settings` no longer lists `otdchmode`, `otdflowtemp`, `otdflowmax`, `otdroomsetpoint`, `otdgradient`, `otdexponent`, `otdoffset`, `otdkp`, `otdki`, `otdkboost`, `otdhysteresis`, `otdroomcomp` and `otdhysteresisenable`, and `POST /api/v2/settings` with one of these names answers 400. `GET /api/v2/otdirect/settings` loses `ch_mode`, `flow_temp`, `flow_max`, `room_setpoint`, `gradient`, `exponent`, `offset`, `room_comp`, `kp`, `ki`, `kboost`, `hysteresis_enable` and `hysteresis`; `POST /api/v2/otdirect/settings` ignores the matching arguments. `GET /api/v2/otdirect/status` loses `ch_suspended`. `GET /api/v2/debug` loses the `settings.otd.*` controller fields.

**MQTT:** the retained topic `<prefix>/otgw32/ch_suspended` is gone. The device empties it on every discovery pass. `otgw32/room_temp` and `otgw32/room_setpoint` stay.

**Who is affected:** OT-Direct units without a thermostat and without SAT (master mode, including units that auto-detect switched to master), and scripts or automations that read or write the removed keys.

**Migration:** enable SAT, or send `CS=<temperature>` from your own automation. Old `settings.ini` files load without error. If you downgrade to an older 2.x build, it falls back to its defaults (fixed flow 45 C) because the keys are no longer in `settings.ini`.

### Behaviour change: a WiFi link without traffic triggers a reconnect, then a restart (TASK-1450)

The gateway pings its default gateway once a minute. After 8 unanswered probes in a row it forces a WiFi reconnect (stored credentials are kept), and after 8 more it restarts with `WiFi: connected but no traffic` in `reboot_log.txt`. This only happens after the router has answered a ping once, and never while MQTT is connected, a REST client or a port 25238 tool sent traffic in the last minute, or Ethernet is the active link. Exception from 2.0.0-beta.862: when the largest free memory block is under 4 KB and web requests come in but nothing is answered or handled for two minutes, the check counts as failed, also when the router answers; the restart reason is then `WiFi: app starved, no progress`. An OTGW32 on a network cable does not reconnect first and restarts with `Ethernet: app starved, no progress`, at most 3 times in a row. After 3 such restarts on WiFi it only reconnects, at most once per 15 minutes.

**Who is affected:** installations whose router answers ping and that have no MQTT, REST or port 25238 client. A reconnect closes every open web, WebSocket, telnet and port 25238 connection.

**Migration:** none.

### Behaviour change: MQTT on-change publishing is the default (ADR-116)

On-change publishing is now enabled by default. Fresh installs use `MQTTonChangePublishing=true` with `MQTTinterval=60`, so changed OpenTherm values still publish immediately while unchanged values refresh once per minute instead of on every repeated frame.

During the first settings load after upgrade, a config that still has `MQTTinterval=0` (the previous publish-every-frame default) is migrated once to `60` and persisted via the deferred settings write; the new `MQTTonChangePublishing` key defaults to `true` when absent.

**Who is affected:** users or custom consumers that relied on every repeated OpenTherm frame being republished to MQTT.

**Migration:** none needed for the new default. To keep legacy every-message publishing, untick **MQTT Publish On-Change** in Settings > MQTT (or set `MQTTonChangePublishing=false`), which also sets the interval to `0`. The TASK-400 status-bit heartbeat is independent and unaffected.

---

## 🛑 v1.4.2

### Breaking: heap diagnostic MQTT topic split from one JSON blob into 17 individual retained topics

In v1.4.1 the hourly heap diagnostic was published as a single retained JSON blob on:

```
<topTopic>/value/<uniqueid>/otgw-firmware/stats/heap
```

That topic is **removed** in v1.4.2. The same 17 metrics are now published as individual retained topics under:

```
<topTopic>/value/<uniqueid>/otgw-firmware/stats/<metric>
```

Each topic carries a plain ASCII decimal number. Metrics: `ws_drops`, `mqtt_drops`, `enter_low`, `enter_warning`, `enter_critical`, `drip_burst_skip`, `drip_cooldown_skip`, `drip_slowmode`, `free_heap`, `max_block`, `frag_pct`, `disc_verify_runs`, `disc_republish_triggered`, `disc_last_missing`, `disc_last_orphan`, `disc_published_topics`, `disc_last_verify_epoch`.

**Action required when upgrading from v1.4.1:**

- If your Home Assistant or Grafana setup subscribed to `<topTopic>/value/<uniqueid>/otgw-firmware/stats/heap` and used a `value_template` / JSON path to extract a field, replace that with a direct subscription to the corresponding `<topTopic>/value/<uniqueid>/otgw-firmware/stats/<metric>` topic. No JSON parsing needed.
- The old `.../stats/heap` topic is no longer published. If it still sits on your broker as a retained message, clear it manually or wait for broker expiry: the firmware will not overwrite it.
- Subscribe to `<topTopic>/value/<uniqueid>/otgw-firmware/stats/+` to receive all 17 metrics in one wildcard subscription.

### Additive: retained hostname-to-uniqueid mapping topic

A new retained topic exposes the human-readable hostname for each device:

```
<topTopic>/value/<uniqueid>/otgw-firmware/hostname
```

Published on MQTT (re)connect. This lets broker-explorers, multi-device dashboards, and troubleshooting scripts map a cryptic `<uniqueid>` (e.g. `otgw-a1b2c3`) back to the user-visible hostname (e.g. `zolder-otgw`). Additive only: no existing topic changes behavior.

---

## 🛑 v1.4.1

v1.4.1 is the first public release in the 1.4.x series (v1.4.0 was an internal development milestone that was never published).

### Breaking: LittleFS partition size changed from 1 MB to 2 MB

The upgrade to Arduino Core 3.1.2 changes the LittleFS partition size from 1 MB to 2 MB. **You must flash both the firmware binary and the filesystem binary in the same session.**

**Upgrading from v1.3.x (Arduino Core 2.7.4):**

If you flash only the firmware binary without flashing the filesystem binary, the OTGW will detect a stale 1 MB filesystem at the wrong partition offset. It will spend approximately 5 to 10 minutes reformatting the new 2 MB partition on first boot. During this time the device is unresponsive: the web UI is unreachable and MQTT stays offline. After the reformat completes, all settings are gone. MQTT broker, credentials, hostname, and every other setting resets to factory defaults. You must re-enter all settings manually after the first boot.

**Upgrading from v1.4.x (already on Arduino Core 3.1.2):**

If you skip the filesystem flash, the OTGW can still read existing settings but any setting change will silently fail to persist across reboots. Recovering from this state requires flashing the filesystem image.

**Correct upgrade procedure (applies to all upgrades):**
1. Download both `OTGW-firmware-*.ino.bin` and `OTGW-firmware-*.littlefs.bin` from the release.
2. Flash the **filesystem binary first** via the Web UI update page. Doing this before the firmware flash preserves your existing settings and avoids the first-boot reformat.
3. Flash the **firmware binary second**, immediately after, via the same update page.
4. Hard-refresh the browser (Ctrl+F5) after flashing.

**Recovery: if you already flashed in the wrong order (firmware before filesystem):**
The device spends approximately 5 to 10 minutes reformatting the 2 MB partition on first boot. It is unresponsive during that time. The web UI is unreachable and MQTT stays offline. After the reformat, settings reset to factory defaults. Flash the filesystem binary once the device becomes responsive again, hard-refresh the browser, and re-enter your settings manually via the Web UI.

### No other breaking changes

All MQTT topics, REST API endpoints, and settings format remain identical to `v1.3.5`. New additions are purely additive:

- `<topTopic>/value/<uniqueid>/otgw-firmware/stats/heap` is a new retained topic (additive). The `<uniqueid>` segment is automatically inserted by the publish namespace so multiple OTGWs on one broker cannot overwrite each other.
- Three new REST endpoints (`GET /api/v2/discovery`, `POST /api/v2/discovery/verify`, `POST /api/v2/discovery/republish`) do not replace or alter any existing endpoint.
- `MQTTdiscoveryAutoVerify` is a new setting (default `true`). On shared brokers or brokers with tight wildcard ACLs, set it to `false`.

See [RELEASE_NOTES_1.4.1.md](releases/archive/RELEASE_NOTES_1.4.1.md) for the complete changelog covering all changes since `v1.3.5`.

---

## 🛑 v1.3.5

There are **no breaking changes** in `v1.3.5`. This release fixes the WiFi reconnection regression from v1.3.0 and adds MQTT uptime/version publishing. All MQTT topics, REST API endpoints, settings format, and ser2net behavior remain identical to `v1.3.4`.

---

## 🛑 v1.3.4

There are **no breaking changes** in `v1.3.4`. This release fixes MQTT throttle slot suppression, adds Debug Info tooltips, renames "OTGW Connected" to "OpenTherm Active", and adds thermostat-only MQTT support. All MQTT topics, REST API endpoints, settings format, and ser2net behavior remain identical to `v1.3.3`.

---

## 🛑 v1.3.3

There are **no breaking changes** in `v1.3.3`. This release adds PIC-less OTGW support and fixes dashboard display of unsupported OT values. All MQTT topics, REST API endpoints, settings format, and ser2net behavior remain identical to `v1.3.2`.

---

## 🛑 v1.3.2

There are **no breaking changes** in `v1.3.2`. This is a bugfix release for the file explorer. All MQTT topics, REST API endpoints, settings format, and ser2net behavior remain identical to `v1.3.1`.

---

## 🛑 v1.3.1

There are **no breaking changes** in `v1.3.1`. This is a stability and bugfix release. All MQTT topics, REST API endpoints, settings format, and ser2net behavior remain identical to `v1.3.0`.

---

## 🛑 v1.3.0

There are **no new breaking changes** in `v1.3.0` regarding external behaviors, MQTT topics, REST endpoints, or settings format.

What changed in `v1.3.0` without breaking existing `v1.2.0` setups:

1. **Optional protected admin endpoints:** HTTP Basic Auth can now protect settings and maintenance routes, but it is disabled by default until a password is configured.
2. **Manual JSON serialization:** ArduinoJson was removed from firmware-side JSON generation to reduce RAM pressure, but the external JSON contract remains the same for supported clients.
3. **Additive `PS=1` coverage:** More `PS=1` summary data is translated into the normal publish/discovery path, but no existing topic renames or API removals were introduced in this release.

> **Important:** The significant migration items still belong to `v1.2.0`. If you are upgrading from older than `v1.2.0`, review the v1.2.0 and v1.0.0 sections below before flashing `v1.3.0`.

## 🛑 v1.2.0

`v1.2.0` includes significant behavioral updates to MQTT and topics structure. It aligned the gateway firmware to **OpenTherm specification v4.2**, fixing historically incorrect data topics.

1. **MQTT Topics Renames:**
   - Typo `eletric_production` renamed to `electric_production`.
   - Typo `solar_storage_slave_fault_incidator` renamed to `solar_storage_slave_fault_indicator`.
   - Typo `CumulativElectricityProduction` renamed to `CumulativeElectricityProduction`.
   - Typo `vh_free_ventlation_mode` renamed to `vh_free_ventilation_mode`.
   - Typo `vh_ventlation_mode` renamed to `vh_ventilation_mode`.
   - Typo `vh_tramfer_enble_nominal_ventlation_value` renamed to `vh_transfer_enable_nominal_ventilation_value`.
   - Typo `vh_rw_nominal_ventlation_value` renamed to `vh_rw_nominal_ventilation_value`.
   - `RelativeHumidity_hb_u8` & `RelativeHumidity_lb_u8` (formerly ID 38 misdecoded as `u8/u8`) is now `RelativeHumidity` publishing a v4.2 standard `f8.8` value.
2. **Legacy IDs 50-55 and 58-69 (Auto Suppression):** For v4.x compliant systems (most common setups), OpenTherm IDs `50-55` and `58-69` are now strictly defined as reserved and suppressed by default in `AUTO` mode. IDs `56` (TdhwSet) and `57` (MaxTSet) are **not** suppressed. They are valid in OpenTherm v4.2.
3. **Advanced `FanSpeed` translation:** Standard HA discovery no longer parses `FanSpeed` natively in `rpm`: it creates the dual entities `FanSpeed_setpoint_hz` and `FanSpeed_actual_hz` (`Hz`).
4. **Device Info Payload (`GET /api/.../device/info`):** Keys in the custom JSON body have been renamed.
   - `mode` or `gatewaymode` is now explicitly **`otgwmode`** (`ON`, `OFF` or `detecting`).
   - `wifiqualitytldr` is explicitly renamed to **`wifiquality_text`**.
5. **REST API v0 and v1 API explicit deprecation warning:** Started returning `410 Gone`, moving all focus into `/api/v2/`.

> **Action required when upgrading**: Remove stale Home Assistant entities, clear retained MQTT topics in your broker for this device's specific prefix before re-triggering MQTT Discovery. Fix any custom NodeRed/HA automations relying on the old `otgwmode` map name inside generic REST sensors.

## 🛑 v1.1.0

There are **no breaking changes** in `v1.1.0`. All prior `v1.0.0` integrations remain valid.

## 🛑 v1.0.0

The `v1.0.0` milestone stabilized the core code of this custom firmware versus the historical versions. It includes fundamental architectural lock-ins.

1. **GPIO Defaults Adjustments (Dallas Sensors):** The default GPIO for the Dallas temperature sensors changed globally to GPIO 10 to officially match standard hardware specifications across devkit board revisions. Upgraders migrating from `<= v0.10.x` have to manually migrate their pin setups or allow `auto-migration` (which attempts it but explicitly suggests reviewing the setup page).
2. **Live log transport changed to WebSocket:** Legacy polling for live log frames over HTTP was removed. External solutions wanting real-time message-frame data must attach to the WebSocket endpoint instead of the old polling approach.
3. **Configuration should be re-verified after upgrade:** Settings preservation and migration behavior changed significantly in the v1.0.0 milestone. Existing users upgrading from pre-1.0 builds should review their configuration after flashing, especially Dallas-sensor-related settings.

---
