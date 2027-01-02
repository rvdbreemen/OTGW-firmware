# OTGW-firmware v2.1.0

<!-- DRAFT for the stable release, not released. Written against 2.1.0-beta.12 (TASK-4079). BEFORE PUBLICATION: (1) check the scope again when other firmware goes along; (2) fill "Tested" and "Not tested" from the ledger of the build that is released; (3) a field report on #757, when there is one, changes the block "Not yet seen on a real installation"; (4) remove this comment. -->

**OTGW-firmware v2.1.0** is a minor release on top of v2.0.5 (ESP32-S3 only). New is remote SAT control: when another controller decides for SAT, SAT can switch itself off when that controller goes silent. This is off by default. There are also corrections in the web pages and the web server, a fix for a gateway that cannot read its filesystem, and less memory use for SAT over MQTT. When you leave the new setting at 0, SAT controls the heating as in v2.0.5, with one correction for when frost protection ends. Existing MQTT topics work as before. Over USB, the flash tool can now follow a gateway that has a fixed IP address. The REST API now answers the value of a SAT setting that is really stored. For the main features of the 2.x firmware, see the [v2.0.0 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0).

## New: remote SAT control

This is for a home where another controller, for example Home Assistant or a zone controller, sets the target of SAT, and a thermostat stays connected as a backup. Until now, SAT went on with the last target when that controller stopped. With the new setting **Confirmation timeout** on the SAT page (`SATconfirmtimeout`), the controller must say regularly that it still decides. When it does not, SAT switches itself off and the thermostat is in control. A user asked for this in [#757](https://github.com/rvdbreemen/OTGW-firmware/issues/757).

- **The setting**: 2 to 240 minutes. 0 is off, and that is the default. Good values to start with are 15 minutes, and a confirmation every 5 minutes.
- **The confirmation**: send `1`, not retained, to the MQTT command `sat/confirm`, or use `POST /api/v2/sat/confirm`. Nothing else counts: no new target, no room temperature, no repeated `sat/enabled`.
- **The stop**: SAT hands the boiler back to the thermostat, as when you switch SAT off yourself. The SAT page shows the reason and a button to switch SAT on. MQTT has the new topics `sat/confirm_state` and `sat/stop_reason`, and Home Assistant gets a problem sensor.
- **On again**: SAT stays off until somebody switches it on, also after a restart. While the setting is on, a retained `sat/enabled` does not switch SAT on. A controller that repeats `sat/enabled` by itself does, so let it send that only when you want SAT on.
- **After a restart of the gateway** with SAT on, SAT hands the boiler back and waits for the first confirmation. Without one within the set time, SAT switches itself off. Until then `sat/confirm_state` says `waiting`, from the first second.

> **Not yet seen on a real installation.** We tested the stop on two test gateways, with SAT in simulation. Nobody has reported yet that a real boiler follows the thermostat again after such a stop. Try it once while you are at home: stop your controller, and check that SAT goes off after the set time and that the boiler follows your thermostat. Tell us the result in [#757](https://github.com/rvdbreemen/OTGW-firmware/issues/757).

Before you use it:

- **Keep a thermostat connected.** Without one, nobody asks for heat after a stop, and only the frost guard is left. The frost guard needs a room temperature.
- A restart or an outage of the broker, the controller or the network that lasts longer than the setting switches SAT off.
- Let the controller send its target to `sat/target`, not to `sat/climate_target`. With SAT off, the second one goes to the thermostat.

More is in section 5.21 of the [manual](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.1.0/docs/manuals/en/ch05-sat-thermostat.md).

## Fixed: the outside temperature on Home while SAT is on

While SAT controls the heating, Home shows the outside temperature that SAT uses. Until now, on an Original OTGW, an override with `OT=` took its place, also when SAT used another value, for example from a sensor. Now:

- The tile always shows the value that SAT uses, or a dash when SAT has none.
- The label **Override** is there only when SAT uses the value of the override.
- When SAT uses another value, you still find the override through the badge, in the panel with all overrides.

When SAT is off, nothing changes.

## Fixed: frost protection that ends during a heating pause of SAT

This is only for an Original OTGW on which the setpoint of SAT did not reach the boiler earlier. In a heating pause, SAT then sends the calculated setpoint with the heating off. When frost protection ended in such a pause, SAT sent 10 °C instead, until its next control step. If the thermostat stopped sending its setpoint at that moment, the boiler could stay at 10 °C. SAT now switches the heating off and sends the calculated setpoint at once. We found this in a review of the code; nobody has reported it.

## Changed: Home says when ΔT is measured

ΔT on Home is the flow temperature minus the return temperature, as the boiler measured them. That is also so while **Flow** or **Return** shows an override. The three numbers then do not add up, and nothing told you why. Home now shows the word "measured" with ΔT while one of the two has an override. You see it in At a glance and Mission control, and in the System view on a screen of 720 px or wider. The calculation of ΔT has not changed.

## Changed: larger numbers in the matrix of OT Support

The numbers in the matrix of **Monitor > OT Support** are now 12 px on every screen. They were 8.8 px, and 8 px on a phone. The cells keep their size.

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

What the gateway stores has not changed, and the web pages do not use this value. More is in the [API description](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.1.0/docs/api/README.md).

## Fixed: the hot water total after a start with filesystem trouble

The gateway keeps the total of your hot water use (`dhw_water_total`) in a file. When it could not read its filesystem at the start, but could later in the same start, it began again at 0 and wrote that over the stored total. Now it reads the stored total first and adds the water counted since the start. Until then it publishes no total. We found this by reading the code; nobody has reported it.

## Fixed: a cut-off OpenTherm message on a gateway without a PIC

This is for the OTGW32 and for DIYLESS boards, where the ESP32 itself sends the OpenTherm messages. When something held the gateway up for more than 16 ms at the start of a message, for example a write to its flash memory, it could cut off a good message halfway. That no longer happens. In one of our measurements 1 of 5019 messages was cut off; we have not proven that this was the cause.

## Fixed: some answers of the web server came up to half a second late

An answer without content, for example after the upload of a file, could wait up to half a second before it left the gateway. It now leaves at once. In one measurement, 67 of 172 uploads got their answer more than a quarter of a second late.

## Fixed: Statistics after an error answer

After an error answer, **Boiler unsupported messages** in **Monitor > Statistics** keeps the last list, or says Unknown when there was no list yet. Before, it then said that the boiler supports all observed messages, which was not known.

## Translations

The names in the list with the overrides come from the language packs. Remote SAT control has nine new texts, in all 21 language packs. The packs are machine translated and not read by a native speaker.

## Known limits

- The gateway does not tell the web page which source SAT uses for the outside temperature. The page compares the two values: when the override is less than 0.25° from the value that SAT uses, the label is there, also when that is a coincidence.
- On an Original OTGW, a value that you can override only with a stored answer (`SR=`) keeps its English name in the list.
- A window that is open while a language pack is still loading can keep the old language until you open it again.
- With a browser font that is set about 17 percent larger or more, a number of three digits in the matrix of OT Support can lose its edges on some screen widths. We calculated this and did not measure it. Zooming the page does not cause it.
- A screen reader does not read the word "measured" in the System view.
- The limits in the [v2.0.4 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4) still apply.

## Upgrade

Upgrade from v2.0.2 to v2.0.5, or from a beta of v2.1.0, via `http://<device-ip>/update`; your settings stay. Install both files, the firmware and the filesystem: the changes are in both, and both must have the same version. From v2.0.1 or older, read the [v2.0.2 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.2) first: the first start resets the heating curve slope to 2.0, and the gateway asks the registration question again.

**DIYLESS board mode: update over USB only, not via `/update`.** This has not changed. In the flash tool, use choice 1, and remove the power for 10 seconds when the tool asks for it. The reason is in the [v2.0.4 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4).

Assets: the `esp32-combo` flash zip and filesystem are in the release assets.

## Tested

<!-- FILL from the ledger of the released build. Nothing from an earlier build goes in without the name of that build. -->

With earlier builds of 2.1.0, and named so:

- **Remote SAT control**, with 2.1.0-beta.2 on two test gateways (an Original OTGW with an ESP32-S3 module, and an OTGW32), SAT in simulation: with a timeout of 2 minutes the stop came 120 to 121 s after the last confirmation, the thermostat was in control again, and SAT sent nothing more. After a restart the first confirmation was accepted within 26.5 s and 48.5 s.
- **The status after a restart**, with 2.1.0-beta.7 on a test gateway: `waiting` in the first answer, 8 seconds after the start, and in every answer after it.
- **The smaller bookkeeping for SAT values over MQTT**, with a test version on an Original OTGW for 77 minutes: unchanged values came again after 7 to 11 minutes.
- **The late answers and the cut-off messages**, with 2.1.0-beta.7 on an OTGW32, 10 minutes of uploads one after the other: none of 107 answers was late, and none of 541 OpenTherm messages was cut off. The second is good evidence and no proof, because it was rare before.
- **Update over the network**, from v2.0.5 to 2.1.0-beta.12 on an Original OTGW: all 224 settings were the same before and after.

On a computer only:

- The web pages, in Chrome with a simulated gateway.
- The corrections of frost protection, the hot water total, the start on the default settings and the answer for a SAT setting: with tests that run the real source code.
- The flash tool with a fixed IP address, on Windows and with the shell script: with a simulated gateway.

## Not tested

<!-- CHECK against the ledger of the released build. -->

- Remote SAT control with a real controller, a real thermostat and a real boiler.
- A real gateway whose filesystem does not mount.
- The flash tool on a real gateway with a fixed IP address.
- The corrections of the hot water total and of frost protection on a real gateway. Our test gateways cannot show the situation of frost protection.
- The word "measured" with ΔT on a gateway while an override is active.
- The web pages on a real phone, and in other browsers than Chrome.
- The translations: no native speaker has read them.
