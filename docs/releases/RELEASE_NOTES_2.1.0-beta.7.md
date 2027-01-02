# OTGW-firmware v2.1.0-beta.7

> **This is a beta of v2.1.0, not a stable release.** The stable release is [v2.0.4](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4). This build ran for about 15 minutes on two gateways without a real thermostat or boiler; see "Tested" and "Not tested" below. Save your settings before you update, and keep the flash zip of the version you run now.

**OTGW-firmware v2.1.0-beta.7** is the second public beta of v2.1.0 (ESP32-S3 only), published on 2027-01-02. It has all of [v2.1.0-beta.2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.1.0-beta.2), with remote SAT control as the main new feature, and adds seven corrections. There are no new settings since beta.2, and existing MQTT topics stay the same. One thing to check: do you have a script that changes SAT settings over the REST API? Then read the part about its answer. For the main features of the 2.x firmware, see the [v2.0.0 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0).

## What changed since v2.1.0-beta.2

- **Remote SAT control**: after a restart the status says `waiting` from the start.
- **Flash tool**: an update over USB can follow a gateway that has a fixed IP address.
- **REST API**: the answer to a changed SAT setting shows the value that is stored.
- **Hot water total**: it is no longer lost after a start with filesystem trouble.
- **OpenTherm on a gateway without a PIC**: a good message is no longer cut off.
- **Web server**: an answer without content leaves at once, and an older admin route makes the same checks as the others.

The sections below give the details.

## Fixed: the status of remote SAT control after a restart

With the setting **Confirmation timeout** on, SAT waits after a restart for the first confirmation of your controller. In beta.2, `sat/confirm_state` and the REST status of SAT could say `ok` in the first seconds, while nobody had confirmed yet. They now say `waiting` from the start. What SAT does has not changed.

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

## Already in v2.1.0-beta.2

Do you come from v2.0.4? Then these are new for you too. The [notes of beta.2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.1.0-beta.2) describe them in full:

- Remote SAT control: when another controller decides for SAT, SAT can switch itself off when that controller goes silent. This is off by default. Read "Before you use it" in those notes first, and keep a thermostat connected.
- While SAT is on, Home shows the outside temperature that SAT uses.
- The list with the overrides has names in your language, and percentages and temperatures as on Home.
- The status line of At a glance fits on a narrow phone, and texts change at once when you choose another language.
- A gateway that cannot read its filesystem no longer restarts without end.
- SAT over MQTT uses less memory.
- **Boiler unsupported messages** keeps its list after an error answer.

How to set up remote SAT control is in section 5.21 of the [manual](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.1.0-beta.7/docs/manuals/en/ch05-sat-thermostat.md).

## Known limits

- The gateway does not tell the web page which source SAT uses for the outside temperature. The page compares the two values: when the override is less than 0.25° from the value that SAT uses, the label is there, also when that is a coincidence.
- On an Original OTGW, a value that you can override only with a stored answer (`SR=`) keeps its English name in the list.
- A window that is open while a language pack is still loading can keep the old language until you open it again.
- The limits in the [v2.0.4 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4) still apply.

## Upgrade

Upgrade from v2.0.2, v2.0.3, v2.0.4 or v2.1.0-beta.2 via `http://<device-ip>/update`; your settings stay. Install both files, the firmware and the filesystem: the changes are in both, and both must have the same version. From v2.0.1 or older, read the [v2.0.2 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.2) first: the first start resets the heating curve slope to 2.0, and the gateway asks the registration question again.

**DIYLESS board mode: update over USB only, not via `/update`.** This has not changed. In the flash tool, use choice 1, and remove the power for 10 seconds when the tool asks for it. The reason is in the [v2.0.4 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4).

Assets: the `esp32-combo` flash zip and filesystem are in the release assets.

## Tested

- **This build on an Original OTGW with an ESP32-S3 module**, without a real thermostat or boiler:
  - Update over the network from v2.0.4, firmware and filesystem: all 224 settings were the same before and after.
  - It ran for 17 minutes: no errors, no restarts, and MQTT stayed connected.
- **This build on a new OTGW32 with an ESP32-S3 module of the type N8R8**, without a thermostat or boiler. The firmware was written over USB to an empty module. It started, was recognised as an OTGW32, showed its web page and ran for 15 minutes without errors or restarts. MQTT was not connected. The extra memory of this module is not used.
- **The corrections on a gateway with this build**:
  - The status of remote SAT control: `waiting` in the first answer after a restart, 8 seconds after the start, and in every answer after it. SAT was in simulation.
  - The answer when a script changes a SAT setting: `99` for `flow_offset` gave `10.0`, and an unknown word for `room_source` gave the stored value.
  - The hot water total: it was the same after normal restarts. The case that was corrected, a filesystem that becomes readable late, was tested only on a computer.
- The flash tool with a fixed IP address, on Windows and with the shell script: only with a simulated gateway.
- The OpenTherm message and the late answers of the web server: with tests on a computer.
- What was already in beta.2, including the stop of remote SAT control on two gateways: see "Tested" in the [notes of beta.2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.1.0-beta.2).

## Not tested

- A long run: beta.2 ran for 75 minutes, this build for about 15.
- Remote SAT control with a real controller, a real thermostat and a real boiler, and with a broker that is away for longer than the setting.
- The new problem sensor in Home Assistant.
- A real thermostat, a real boiler, and commands to a real PIC.
- The flash tool with a real gateway, and a DIYLESS board.
- On the OTGW32 with the N8R8 module: an update over the network, Ethernet and a display.
- A real gateway whose filesystem does not mount, or mounts late.
- The web pages on a real gateway with this build, and other browsers than Chrome.
- The translations: no native speaker has read them.

## How to report

Found a problem? Open an [issue on GitHub](https://github.com/rvdbreemen/OTGW-firmware/issues) with the version, your gateway (OTGW32 or Original OTGW) and what you saw. Do you use remote SAT control at home? Then we like to hear how the stop and the restart went, for example in [#757](https://github.com/rvdbreemen/OTGW-firmware/issues/757).
