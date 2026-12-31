# OTGW-firmware v2.0.4

**OTGW-firmware v2.0.4** is a patch release on top of v2.0.3 (ESP32-S3 only): the web UI shows clearly when the gateway overrides a value, and the USB flash tools keep your settings by default. The changes are in the web pages, the flash tools and the capture tool. The firmware itself behaves as in v2.0.3, also for MQTT, Home Assistant and SAT. For the main features of the 2.x firmware, see the [v2.0.0 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0).

## New: Home shows which values are overridden

An override is a value that the gateway puts on the OpenTherm bus in place of the real one, for example an outside temperature that you set with `OT=`.

- **On the value itself.** The tile shows the override, with the label **Override**. Under it you see the real value when it is known and different, for example "measured 7.2°" or "thermostat asks 20.0°". This works in all three views.
- **On a phone**, the System view has the label in the row of values at the top, with the overridden values first. Tap one to see the details. The room setpoint and the modulation have no label there: tap the badge to see them.
- **After an override.** When the gateway has not seen the override for 5 minutes, the normal value comes back, with a note such as "Override 10.7°, last seen 6 min ago".
- **In plain words.** Click or tap the label, or the badge with the number of overrides, to see all active overrides. Each row says who gets the value: "Boiler gets ..." or "Thermostat sees ...".

## Changed: the panel with the overrides

- The panel opens next to the label or badge that you clicked. It opened at the top right before, and on a phone it covered the tabs and the tile.
- **Monitor > Statistics** shows the same list as Home, and on an OTGW32 too. The list is now refreshed about every 15 seconds while the page is open.

## Changed: the USB flash tools keep your settings

This is about `flash_otgw.bat` and `flash_otgw.sh`. **The numbers in the menu have changed: the factory reset is now 4. It was 2.**

1. **Update and keep my settings** (the default). The tool asks for the IP address of the gateway, saves the settings on your computer, updates, and puts them back. The gateway must be on your network. Does it have a password? Then start the tool with `--password <password>`. Before, this choice reset your settings.
2. **Update the firmware only.** Your settings stay. The web pages stay old until you repair them on the update page of the web UI.
3. **Update the firmware and the web pages, and reset the settings.** The WiFi login stays. You must type `RESET`.
4. **Factory reset.** Choose this for a new board. It erases everything. The tool shows the USB port and the MAC address of the board first, and you must type `ERASE`. If it finds more than one board, it stops: unplug the other board, or choose one with `--port`.

Do you use the tools in your own script?

- `--update --host <ip>` now saves the settings and puts them back.
- `--update` without `--host` still resets them, unless you write only the firmware (`--app`).
- `--settings-from saved` or `--settings-from unit` chooses which settings to keep after an update that did not finish. Without it the tool asks.
- `--factory --yes` with more than one board connected now needs `--port`.

`flash_esp.py` now asks you to type `RESET` before it writes an image that resets the settings. `--yes` skips that question.

When writing over USB fails, the flash tools now show four things to try. The capture tool now offers to open the folder with the file to upload.

## Fixed

- **An update over USB that stopped half way** can be finished. The tool tells you where your saved settings are. Remove the USB cable and all other power for 10 seconds, connect the gateway again, and run the tool again from the same folder with the same choices. If the gateway has other settings by then, the tool asks which ones to keep. The backup folder can contain passwords: do not share it.
- **Home and the graph** could show an override as if the boiler had measured it. When the boiler gives its own value, the graph now keeps that value.
- **Statistics** said "No active gateway overrides" when the gateway was too busy to answer or gave an error. The list now stays as it was.
- **`flash_otgw.bat`** could say that the flash was complete after the flash program had crashed.

## Translations

The new texts are in all 21 language packs. They are machine translated and not read by a native speaker.

## Known limits

- On an Original OTGW, the list holds only overrides with a number. Switches such as `CH=` and `HW=`, and `VS=`, are not in it.
- While SAT controls the boiler, the heating setpoint has no Override label on Home: that value is the work of SAT itself. A value that Home takes from another source, such as the weather service, has no label either. The badge does count the heating setpoint of SAT.
- An override of the maximum modulation (`MM=`), the hot water setpoint (`SW=`) or the maximum heating setpoint (`SH=`) is only in the list. Home has no label for it.
- The limits on overrides in the [v2.0.3 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.3) still apply, except the one about the Statistics panel.

## Upgrade

Upgrade from v2.0.2 or v2.0.3 via `http://<device-ip>/update`; your settings stay. Install both files, the firmware and the filesystem: the new web pages are in the filesystem. From v2.0.1 or older, read the [v2.0.2 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.2) first: the first start resets the heating curve slope to 2.0, and the gateway asks the registration question again.

**DIYLESS board mode: update over USB only, not via `/update`.** This has not changed. On that board a restart by software can leave the gateway silent until you remove the power (GH #738). The cause is not known yet, so the firmware refuses such a restart and an update from the web page. In the flash tool, use choice 1, and remove the power for 10 seconds when the tool asks for it: the settings apply only after that. Do not use choice 2: this board refuses the repair on the update page.

Assets: the `esp32-combo` flash zip and filesystem are in the release assets.

## Not covered by the automated tests

The new override display was tested in a browser with a simulated gateway. The automated tests do not cover:

- The final build on a real gateway.
- A real thermostat, a real boiler, and commands to a real PIC.
- A DIYLESS board.
- The changed flash tools on a real gateway, and on macOS or Linux.
- The translations: no native speaker has read them.

Results of tests on real gateways are on the [GitHub page of this release](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4).

Release type assessment: PATCH 2.0.4 (web UI display of overrides, flash tool defaults and fixes; no firmware code, API or MQTT change).
