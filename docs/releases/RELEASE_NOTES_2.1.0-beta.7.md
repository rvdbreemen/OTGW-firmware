# OTGW-firmware v2.1.0-beta.7

> **This is a beta of v2.1.0, not a stable release.** The stable release is [v2.0.4](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4). Save your settings before you update, and keep the flash zip of the version you run now.


**OTGW-firmware v2.1.0-beta.7** is the second public beta of v2.1.0, on top of v2.0.4 (ESP32-S3 only), published on 2027-01-02. It adds the fixes that landed since 2.1.0-beta.2 to the first beta. New is remote SAT control: when another controller decides for SAT, SAT can switch itself off when that controller goes silent. This is off by default. There are also corrections in the web pages, a fix for a gateway that cannot read its filesystem, and less memory use for SAT over MQTT. When you leave the new setting at 0, SAT controls the heating as in v2.0.4. Existing MQTT topics work as before. Over USB, the flash tool can now follow a gateway that has a fixed IP address. The REST API now answers the value of a SAT setting that is really stored. For the main features of the 2.x firmware, see the [v2.0.0 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0).

## New: remote SAT control

This is for a home where another controller, for example Home Assistant or a zone controller, sets the target of SAT, and a thermostat stays connected as a backup. Until now, SAT went on with the last target when that controller stopped. With the new setting **Confirmation timeout** on the SAT page (`SATconfirmtimeout`), the controller must say regularly that it still decides. When it does not, SAT switches itself off and the thermostat is in control. A user asked for this in [#757](https://github.com/rvdbreemen/OTGW-firmware/issues/757).

- **The setting**: 2 to 240 minutes. 0 is off, and that is the default. Good values to start with are 15 minutes, and a confirmation every 5 minutes.
- **The confirmation**: send `1`, not retained, to the MQTT command `sat/confirm`, or use `POST /api/v2/sat/confirm`. Nothing else counts: no new target, no room temperature, no repeated `sat/enabled`.
- **The stop**: SAT hands the boiler back to the thermostat, as when you switch SAT off yourself. The SAT page shows the reason and a button to switch SAT on. MQTT has the new topics `sat/confirm_state` and `sat/stop_reason`, and Home Assistant gets a problem sensor.
- **On again**: SAT stays off until somebody switches it on, also after a restart. While the setting is on, a retained `sat/enabled` does not switch SAT on. A controller that repeats `sat/enabled` by itself does, so let it send that only when you want SAT on.
- **After a restart of the gateway** with SAT on, SAT hands the boiler back and waits for the first confirmation. Without one within the set time, SAT switches itself off. Until then `sat/confirm_state` says `waiting`, from the first second.

Before you use it:

- **Keep a thermostat connected.** Without one, nobody asks for heat after a stop, and only the frost guard is left. The frost guard needs a room temperature.
- A restart or an outage of the broker, the controller or the network that lasts longer than the setting switches SAT off.
- Let the controller send its target to `sat/target`, not to `sat/climate_target`. With SAT off, the second one goes to the thermostat.

More is in section 5.21 of the [manual](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.1.0-beta.7/docs/manuals/en/ch05-sat-thermostat.md).

## Fixed: the outside temperature on Home while SAT is on

While SAT controls the heating, Home shows the outside temperature that SAT uses. In v2.0.4, on an Original OTGW, an override with `OT=` took its place, also when SAT used another value, for example from a sensor. Now:

- The tile always shows the value that SAT uses, or a dash when SAT has none.
- The label **Override** is there only when SAT uses the value of the override.
- When SAT uses another value, you still find the override through the badge, in the panel with all overrides.

When SAT is off, nothing changes.

## Changed: the list with the overrides

This is the list in the panel on Home and on **Monitor > Statistics**.

- **Names in your language.** On an Original OTGW the names of the values were always in English. They are now in the language of the web UI, in all 21 language packs. They are the names that you know from Monitor > Values, so some English names changed too. "Boiler water temperature" is now "Flow", the name of its tile on Home.
- **Percentages** read 35% or 35.5%. That was 35.00 %.
- **Temperatures** have one decimal, as on Home: 60.0°. That was 60.00 °C.

## Fixed: the status line of At a glance on a narrow phone

With a long status text, for example in German, the text broke in two next to the badge with the number of overrides. The round status dot became an oval, and on a very narrow screen the badge ran off the screen. The dot now stays round, and the badge goes to its own line when it does not fit.

## Fixed: some texts stayed in the old language

When you chose another language, some pages kept a part of their texts in the old one until new data came in, or until you opened the page again. This was on the SAT page, **Advanced > Debug**, the PIC and File System pages and Monitor. It could also happen just after you opened the page, while the language pack was still loading. These texts now change at once.

- The buttons, the link to the guide and the registration line of the question about remote telemetry change too. Its title and explanation are in English in every language, as before.
- After a failed PIC firmware update, a change of language could show "Ready to flash" in place of the error. The result now stays on the page.

## Fixed: endless restarts when the gateway cannot read its filesystem

A gateway that cannot read its filesystem no longer restarts without end. It starts with the default settings, so without your web password, MQTT settings and fixed IP address, and with SAT off. The gateway does not overwrite your saved settings, and its file pages refuse to show, delete or replace them while the gateway has not read them. Do not change settings in this state; remove the power for 10 seconds first. If your settings do not come back, install the release zip again on the `/update` page (on a DIYLESS board: over USB with `flash_otgw`). That replaces the settings on the gateway, so put back your copy of `settings.ini` afterwards, or enter your settings again. This has not been tested on a real gateway.

## Changed: less memory for SAT values over MQTT

The bookkeeping per SAT value takes less memory on every board. An unchanged value is still sent again after a random 7 to 11 minutes, now rounded to a second. Topics and values are the same.

## Fixed: the flash tool and a fixed IP address

When a gateway has a fixed IP address in its own settings, choice 1 of `flash_otgw` (update over USB, settings kept) could stop with "The unit did not come back". Until its settings are back, such a gateway can be on another address. The tool now also looks at the fixed address and at `otgw2.local`. If it does not find the gateway, it asks you for the address, which you can see in your router. Each time it finds a gateway, it checks the MAC address, so your settings do not go to another gateway. This has been tested only with a simulated gateway. An update via `/update` is still simpler, but not possible on a DIYLESS board.

## Fixed: the answer when a script changes a SAT setting

This is only for your own scripts that use `POST /api/v2/sat/settings/<name>`. The answer repeated the value that you sent, also when the gateway stored another one. Now `value` is the value that is stored:

- A value outside the range is limited: send `99` for `flow_offset`, and the answer is `10.0`. Before, it was `99`.
- An unknown word for `room_source` or `preset` changes nothing, and the answer shows the value that was already there.
- The form can differ from what you sent: `5` comes back as `5.0`. Does your script compare the answer with what it sent? Then compare the numbers, not the text.
- A long text, or a text with a quote, no longer gives broken JSON.

What the gateway stores has not changed, and the web pages do not use this value. More is in the [API description](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.1.0-beta.7/docs/api/README.md).

## Fixed: the hot water total after a start with filesystem trouble

The gateway keeps the total of your hot water use (`dhw_water_total`) in a file. When it could not read its filesystem at the start, but could later in the same start, it began again at 0 and wrote that over the stored total. Now it reads the stored total first and adds the water counted since the start. Until then it publishes no total. We found this by reading the code; nobody has reported it.

## Fixed: a cut-off OpenTherm message on a gateway without a PIC

This is for the OTGW32 and for DIYLESS boards, where the ESP32 itself sends the OpenTherm messages. When something held the gateway up for more than 16 ms at the start of a message, for example a write to its flash memory, it could cut off a good message halfway. That no longer happens. In one of our measurements 1 of 5019 messages was cut off; we have not proven that this was the cause.

## Fixed: some answers of the web server came up to half a second late

An answer without content, for example after the upload of a file, could wait up to half a second before it left the gateway. It now leaves at once. In one measurement, 67 of 172 uploads got their answer more than a quarter of a second late.

## Changed: an older admin route of the web server

An older admin route makes the same checks as the other admin routes. Without a web password the admin routes stay open, as before.

## Fixed: Statistics after an error answer

After an error answer, **Boiler unsupported messages** in **Monitor > Statistics** keeps the last list, or says Unknown when there was no list yet. Before, it then said that the boiler supports all observed messages, which was not known.

## Translations

The names in the list with the overrides come from the language packs. Remote SAT control has nine new texts, in all 21 language packs. The packs are machine translated and not read by a native speaker.

## Known limits

- The gateway does not tell the web page which source SAT uses for the outside temperature. The page compares the two values: when the override is less than 0.25° from the value that SAT uses, the label is there, also when that is a coincidence.
- On an Original OTGW, a value that you can override only with a stored answer (`SR=`) keeps its English name in the list.
- A window that is open while a language pack is still loading can keep the old language until you open it again.
- The limits in the [v2.0.4 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4) still apply.

## Upgrade

Upgrade from v2.0.2, v2.0.3 or v2.0.4 via `http://<device-ip>/update`; your settings stay. Install both files, the firmware and the filesystem: the changes are in both, and both must have the same version. From v2.0.1 or older, read the [v2.0.2 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.2) first: the first start resets the heating curve slope to 2.0, and the gateway asks the registration question again.

**DIYLESS board mode: update over USB only, not via `/update`.** This has not changed. In the flash tool, use choice 1, and remove the power for 10 seconds when the tool asks for it. The reason is in the [v2.0.4 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4).

Assets: the `esp32-combo` flash zip and filesystem are in the release assets.

## Tested

- The changes in the web pages, in Chrome with a simulated gateway. The change in Boiler unsupported messages was tested without a browser.
- The smaller bookkeeping for SAT values over MQTT: 77 minutes on an Original OTGW with an ESP32-S3 module, with a test version of the firmware and SAT in simulation. Unchanged values came again after 7 to 11 minutes. Only the first repeat of a new value can come sooner, by design.
- Remote SAT control: with tests on a computer that run the real source code, and the SAT page in Chrome with a simulated gateway. On two bench boards (one with an ESP32-S3 module, one OTGW32): the stop 120 s after the last confirmation, the hand-back of the thermostat and the silent period PASS; the restart check PASS (longest time to an accepted confirmation 26.5 s and 48.5 s, limit 90 s).
- The flash tool with a fixed IP address, on Windows and with the shell script: only with a simulated gateway.
- The answer when a script changes a SAT setting: only with tests on a computer that run the real source code.
- The hot water total, the OpenTherm message, the late answers of the web server and the older admin route: only with tests on a computer that run the real source code.
- The start on the default settings: with tests on a computer that run the real source code.
- This build (2.1.0-beta.7+1fb0be7) on a Classic with an ESP32-S3 module: update over the network from 2.0.4 of app and filesystem, 224 of 224 settings kept; soak of 16.9 minutes, 68 of 68 samples good, no restart, no crash log, MQTT connected, lowest free heap 71904 bytes. The same image ran 15.4 minutes on a new OTGW32 with an N8R8 module (choice A, PSRAM unused): 62 of 62 samples good, no restart, no crash log.
- The first beta of this release (2.1.0-beta.2+2ca9524) on two bench boards: update over the network from 2.0.4 of app and filesystem, 224 of 224 settings kept; soak of 76 minutes on each board, 301 of 301 samples good, no restart, no crash log, MQTT connected, lowest free heap 63892 and 109864 bytes.

## Not tested

- Remote SAT control on a real gateway, with a real controller and a real thermostat.
- The field part of remote SAT control (a public beta on a real gateway): still open.
- The web pages and the Home Assistant sensor of remote SAT control on a real unit (seen in Chrome with a simulated gateway only).
- A real thermostat, a real boiler, and commands to a real PIC (the SAT simulation and loopback were used on the bench boards).
- A real gateway whose filesystem does not mount.
- The flash tool on a real gateway with a fixed IP address, and the new answer for SAT settings on a real gateway.
- The fixes for the hot water total, the OpenTherm message, the web server and the older admin route, on a real gateway.
- Other browsers than Chrome.
- The translations: no native speaker has read them.
