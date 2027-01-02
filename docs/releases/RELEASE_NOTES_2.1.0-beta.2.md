# OTGW-firmware v2.1.0-beta.2

> **This is a beta of v2.1.0, not a stable release.** The stable release is [v2.0.4](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4). This build ran for 75 minutes on two gateways without a real thermostat or boiler; see "Tested" and "Not tested" below. Save your settings before you update, and keep the flash zip of the version you run now.

**OTGW-firmware v2.1.0-beta.2** is the first public beta of v2.1.0, on top of v2.0.4 (ESP32-S3 only), published on 2027-01-02. New is remote SAT control: when another controller decides for SAT, SAT can switch itself off when that controller goes silent. This is off by default. There are also corrections in the web pages, a fix for a gateway that cannot read its filesystem, and less memory use for SAT over MQTT. When you leave the new setting at 0, SAT controls the heating as in v2.0.4. Existing MQTT topics and the flash tools work as before. For the main features of the 2.x firmware, see the [v2.0.0 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0).

## New: remote SAT control

This is for a home where another controller, for example Home Assistant or a zone controller, sets the target of SAT, and a thermostat stays connected as a backup. Until now, SAT went on with the last target when that controller stopped. With the new setting **Confirmation timeout** on the SAT page (`SATconfirmtimeout`), the controller must say regularly that it still decides. When it does not, SAT switches itself off and the thermostat is in control. A user asked for this in [#757](https://github.com/rvdbreemen/OTGW-firmware/issues/757).

- **The setting**: 2 to 240 minutes. 0 is off, and that is the default. Good values to start with are 15 minutes, and a confirmation every 5 minutes.
- **The confirmation**: send `1`, not retained, to the MQTT command `sat/confirm`, or use `POST /api/v2/sat/confirm`. Nothing else counts: no new target, no room temperature, no repeated `sat/enabled`.
- **The stop**: SAT hands the boiler back to the thermostat, as when you switch SAT off yourself. The SAT page shows the reason and a button to switch SAT on. MQTT has the new topics `sat/confirm_state` and `sat/stop_reason`, and Home Assistant gets a problem sensor.
- **On again**: SAT stays off until somebody switches it on, also after a restart. While the setting is on, a retained `sat/enabled` does not switch SAT on. A controller that repeats `sat/enabled` by itself does, so let it send that only when you want SAT on.
- **After a restart of the gateway** with SAT on, SAT hands the boiler back and waits for the first confirmation. Without one within the set time, SAT switches itself off.

Before you use it:

- **Keep a thermostat connected.** Without one, nobody asks for heat after a stop, and only the frost guard is left. The frost guard needs a room temperature.
- A restart or an outage of the broker, the controller or the network that lasts longer than the setting switches SAT off.
- Let the controller send its target to `sat/target`, not to `sat/climate_target`. With SAT off, the second one goes to the thermostat.

More is in section 5.21 of the [manual](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.1.0-beta.2/docs/manuals/en/ch05-sat-thermostat.md).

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

## Fixed: Statistics after an error answer

After an error answer, **Boiler unsupported messages** in **Monitor > Statistics** keeps the last list, or says Unknown when there was no list yet. Before, it then said that the boiler supports all observed messages, which was not known.

## Translations

The names in the list with the overrides come from the language packs. Remote SAT control has nine new texts, in all 21 language packs. The packs are machine translated and not read by a native speaker.

## Known limits

- The gateway does not tell the web page which source SAT uses for the outside temperature. The page compares the two values: when the override is less than 0.25° from the value that SAT uses, the label is there, also when that is a coincidence.
- On an Original OTGW, a value that you can override only with a stored answer (`SR=`) keeps its English name in the list.
- In the first seconds after a restart, the REST status of SAT can say `ok` before a confirmation has arrived. This does not change what SAT does.
- A window that is open while a language pack is still loading can keep the old language until you open it again.
- The limits in the [v2.0.4 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4) still apply.

## Upgrade

Upgrade from v2.0.2, v2.0.3 or v2.0.4 via `http://<device-ip>/update`; your settings stay. Install both files, the firmware and the filesystem: the changes are in both, and both must have the same version. From v2.0.1 or older, read the [v2.0.2 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.2) first: the first start resets the heating curve slope to 2.0, and the gateway asks the registration question again.

**DIYLESS board mode: update over USB only, not via `/update`.** This has not changed. In the flash tool, use choice 1, and remove the power for 10 seconds when the tool asks for it. The reason is in the [v2.0.4 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4).

Assets: the `esp32-combo` flash zip and filesystem are in the release assets.

## Tested

- **This build on two gateways**, an OTGW32 and an Original OTGW with an ESP32-S3 module, without a real thermostat or boiler:
  - Update over the network from v2.0.4, firmware and filesystem: all 224 settings were the same before and after.
  - It ran for 75 minutes on both: no errors, no restarts, and MQTT stayed connected.
- **Remote SAT control on the same two gateways**, with SAT in simulation and a test script as the controller. This was done on the build just before this one, with the same firmware source. The setting was 2 minutes:
  - SAT switched itself off about 2 minutes after the last confirmation and gave the hand-back commands once. On the OTGW32 this was also done without simulation, with a boiler that the firmware imitates.
  - Late confirmations and a retained `sat/enabled` did not switch SAT on again, also after a restart.
  - After 5 restarts per gateway with a controller that confirmed about every 30 seconds, the first confirmation came within 49 seconds, and SAT stayed on.
- Remote SAT control: also with tests on a computer that run the real source code, and the SAT page in Chrome with a simulated gateway.
- The changes in the web pages, in Chrome with a simulated gateway. The change in Boiler unsupported messages was tested without a browser.
- The smaller bookkeeping for SAT values over MQTT: 77 minutes on an Original OTGW with an ESP32-S3 module, with an earlier test version of the firmware and SAT in simulation. Unchanged values came again after 7 to 11 minutes. Only the first repeat of a new value can come sooner, by design.
- The start on the default settings: only with tests on a computer that run the real source code.

## Not tested

- Remote SAT control with a real controller, a real thermostat and a real boiler, and with a broker that is away for longer than the setting.
- The new problem sensor in Home Assistant.
- A real thermostat, a real boiler, and commands to a real PIC.
- The web pages on a real gateway with this build.
- An update over USB with this build, and a DIYLESS board.
- A real gateway whose filesystem does not mount.
- Other browsers than Chrome.
- The translations: no native speaker has read them.

## How to report

Found a problem? Open an [issue on GitHub](https://github.com/rvdbreemen/OTGW-firmware/issues) with the version, your gateway (OTGW32 or Original OTGW) and what you saw. Do you use remote SAT control at home? Then we like to hear how the stop and the restart went, for example in [#757](https://github.com/rvdbreemen/OTGW-firmware/issues/757).
