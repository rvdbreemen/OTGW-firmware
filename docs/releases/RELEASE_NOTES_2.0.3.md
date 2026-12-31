# OTGW-firmware v2.0.3

**OTGW-firmware v2.0.3** is a patch release on top of v2.0.2 (ESP32-S3 only): the OT log and the override list show the value of an override, and the notice of a new firmware is easier to see. For the main features of the 2.x firmware, see the [v2.0.0 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0).

## New: the OT log shows the value of an override

When the gateway puts its own value in a message, the OT log now marks that line with `*` instead of `>` and shows the value. Before, the line often showed only the name.

    Answer Thermostat  A401B0AB3  27 Read-Ack        * Toutside = 10.70 °C

- After `CS=`, `MM=`, `SW=`, `SH=` or `CH=` the mark is on the "Request Boiler" line.
- After `OT=`, `TT=` or `TC=` it is on the "Answer Thermostat" line. After `OT=` it can be on both, and also after `SW=` or `SH=` when the thermostat only reads that value.

The Statistics page reads these lines too. Do you read the OT log with your own script? Then let it accept `*` as well as `>`.

## Changed: the list of overrides shows the value that you set

This is about `/api/v2/otgw/overrides`, the `<name>/override` topics on MQTT and the override entities in Home Assistant. After the update these can show another number, or appear for the first time:

- **Hot water setpoint and maximum heating setpoint** (`TdhwSet` after `SW=`, `MaxTSet` after `SH=`): your value. Before, they showed the value that the thermostat asked for.
- **Outside temperature** (`Toutside` after `OT=`): now also there when the boiler has no outside sensor. In Home Assistant, "Outside Temperature Override" then shows your value.
- **Room setpoint** (`TrOverride` after `TT=` or `TC=`): now also there when the boiler does not answer this message itself. It then goes away shortly after the override ends (MQTT refreshes every 60 s).
- **A temperature measured by a sensor on the PIC** is no longer in the list. It is a measurement, not an override.

The override badge, the override panel and the marks on Home use this list, so a mark can appear there for the first time. A row named "(boiler rejected write)" is no longer shown in Statistics.

The main values on MQTT and in Home Assistant do not change, and neither does SAT.

## Changed: the notice of a new firmware is easier to see

When a newer firmware is available, the web UI now shows a clear bar at the top of the page with an Install button. It was a small grey label. Nothing installs by itself, and you can still hide the notice until the next version.

You see the bar for the first time with the release after 2.0.3, because the page of your current version announces 2.0.3 itself. The web UI only looks for a new version when you said yes to "Check for new versions?" or switched on "Check GitHub for new versions" in Settings.

## Translations

The 171 help texts on the Settings page that were still in English in 17 languages are now translated (machine translated, not read by a native speaker).

## Known limits

- Not every override gets a `*`. Examples: `SR=` when the boiler does not answer that message (except for messages 9 and 27), `SW=` or `SH=` when only the answer to the thermostat holds the value, and `SC=` or messages 99 and 100 when the boiler does not answer them.
- When the thermostat never asks for MsgID 27, 56 or 57, `OT=`, `SW=` or `SH=` gets no `*` and the value is not in the list. `CS=` without a thermostat gets no `*` but is in the list.
- `SW=` and `SH=` can leave the list after 10 minutes when the thermostat only reads the value and the boiler does not know the message. After `TT=0` the room setpoint can stay in the list for up to 10 minutes when the boiler answers that message itself.
- `OT=` gets no `*` and is not in the list when the PIC has its own outside sensor.
- The panel "Active gateway overrides" under Monitor > Statistics reads the list only when you open the page. Open the page again to refresh it. This was already so in 2.0.2.
- "Legacy TCP port 25238" is off by default. If you switched it on and a program is connected from the start, the gateway does not read the sensor settings of the PIC. Until it has read them, `OT=` gets no `*` and is not in the list, also when 2.0.2 did show it. To fix this, open Advanced > PIC firmware and wait about a minute.
- Also in 2.0.2: when frost protection ends during a heating pause of SAT, SAT restores the setpoint at its next control step. If the thermostat stops sending its setpoint (MsgID 1) at exactly that moment, the boiler can stay at 10 °C.

## Upgrade

Upgrade from v2.0.2 via `http://<device-ip>/update` (your settings stay). From v2.0.1 or older, read the [v2.0.2 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.2) first. The first start resets the heating curve slope to 2.0, also when you set it yourself: write down your own slope before the update and set it again after it. The gateway also asks the registration question again.

**DIYLESS board mode: update over USB only, not via `/update`.** On that board a restart by software can leave the gateway silent until you remove the power (GH #738), so the firmware refuses it.

Assets: the `esp32-combo` flash zip and filesystem are in the release assets.

## Not verified in this release

Tested: this release ran for about 75 minutes on an Original OTGW with an ESP32-S3 module and on an OTGW32, without an error or a restart. On the Original OTGW a recording of OpenTherm messages was played back: the `*`, the values in the log and the list of overrides were as expected.

Not tested:

- A real thermostat, a real boiler, and commands to a real PIC.
- The `*` and the list of overrides on the OTGW32.
- The new bar for a firmware update on a gateway; it was tested in a browser only.
