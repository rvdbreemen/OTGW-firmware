**Cleaner Home Assistant discovery, a quieter port 25238 for pyotgw, and safer flash tools.**

v1.8.0 is a release for the 1.x (ESP8266) line. Most changes come from your bug reports on 1.7.11.

Full release notes: [RELEASE_NOTES_1.8.0.md](https://github.com/rvdbreemen/OTGW-firmware/blob/main/RELEASE_NOTES_1.8.0.md) | [README](https://github.com/rvdbreemen/OTGW-firmware/blob/main/README.md) | [CHANGELOG](https://github.com/rvdbreemen/OTGW-firmware/blob/main/CHANGELOG.md) | [Breaking changes](https://github.com/rvdbreemen/OTGW-firmware/blob/main/docs/BREAKING_CHANGES.md)

## New

- **Optional force update for the outside and room temperature in Home Assistant.** Home Assistant ignores an update when the value did not change, so a steady outside temperature can look stale to an integration such as SAT. Turn on "HA Force Update (outside/room temperature)" (`MQTThaforceupdate`) to have every update recorded. It is off by default. With it on, Home Assistant stores more data for these two sensors. (#708)
- **One-time clean-up of Home Assistant entities your boiler never used.** Earlier versions could leave an entity for every OpenTherm ID the firmware knows, many of which never get a value. The firmware now removes the discovery messages of IDs that never carried a value on your bus, except for the status (ID 0) and the outside temperature (ID 27). (#711)

## Fixed

### Home Assistant and MQTT

- **The daily discovery check no longer brings back entities for IDs your bus never carried.** (#711)
- **No entities for an S0 counter that is switched off.** They are announced while the counter is on, and removed when you switch it off. (#711)
- **The RBP flags (ID 6) are sent again once Home Assistant can receive them.** They were published only once, before Home Assistant had the entities. (#712)
- **No more false `CS=0` and setpoint writes in the log and on MQTT with `GW=1`.** An error or command reply from the PIC could split a thermostat message from its answer, so 1.7.11 reported it as if it went to the boiler. (#710)

### Commands and port 25238

- **`C2=` and `H2=` are accepted** by the REST API, the boot commands and the command bar in the web interface. (#713)
- **pyotgw and other clients on port 25238 no longer see the firmware's own `PR=` queries.** The firmware pauses them while a client is connected. (#715)
- **Port 25238 sends each line from the gateway in one piece.** A slow client no longer gets half a line with the next one glued to it. A client that accepts nothing for 10 seconds is disconnected. A line longer than 128 characters can still be cut for a slow client. (#715)

### Flash tools: downloads are always 1.x

When they download the firmware, `flash_otgw.bat`, `flash_otgw.sh` and `flash_esp.py` now take the newest stable **1.x** release. Before, they took the release that GitHub marks as "Latest". Once 2.0.0 is out that will be a 2.x release, which is for another board and does not run on the ESP8266.

**Please use the flash tools from this release or later.** Older copies on your computer still follow "Latest".

Also fixed:

- `flash_otgw.sh` (macOS and Linux) can now download the firmware itself. Before, without firmware files next to it, it stopped without a message.
- `flash_otgw.bat` picks the newest version when several 1.x versions are next to it, and no longer mixes the files of two versions.
- `flash_otgw.bat` works when you start it from PowerShell 7. Before, it reported a wrong "SHA256 mismatch".
- `flash_otgw.bat` and `flash_otgw.sh` ask for the port when they are not sure. Before, they could pick another board.
- `flash_otgw.bat` stops when `esptool` or PowerShell crashes. Before, it could still say "Flash complete", or flash a damaged download.
- The tools check the SHA256 of the files they download before they flash them. Files you downloaded yourself are not checked.

**`flash_otgw.bat` and `flash_otgw.sh` erase everything,** including your settings and the WiFi login. `flash_esp.py` does that only with `--erase`, but your settings are also lost when it writes the filesystem. Save your settings first.

## Breaking changes

**None compared with v1.7.11.** No MQTT topics were renamed, nothing was removed from the REST API, and your settings file keeps working. There is one new setting, and it is off by default.

Some things do behave differently:

- **Entities can disappear from Home Assistant.** The one-time clean-up removes entities for OpenTherm IDs that never carried a value on your bus, and the entities of an S0 counter that is switched off. Check your dashboards and automations if they name such an entity.
- **While a client is connected to port 25238, the gateway sends no `PR=` queries of its own.** The optional PIC temperature sensor and the PIC settings are then not refreshed by themselves, and a change of gateway mode can go unnoticed. The queries start again when the last client disconnects. When you open the PIC page, or call `GET /api/v2/pic/settings`, the PIC settings are still read, at most once per 5 minutes. During that readout, about 45 to 90 seconds, the client can see answers it did not ask for.
- **A client on port 25238 that accepts nothing for 10 seconds is disconnected.**
- **The daily discovery check and `POST /api/v2/discovery/verify` only announce IDs that your bus carried.** `POST /api/v2/discovery/republish` still announces all IDs, so it brings the empty entities back.

New in the REST API: `POST /api/v2/discovery/cleanup`, and a `cleanup` part in `GET /api/v2/discovery`.

## Good to know

- **When the one-time clean-up runs.** It starts after 1 hour of uptime, or after 24 hours when the bus history file is missing, which is the case right after a filesystem flash. An ID that appears on your bus later is announced again by itself. You can start the clean-up by hand with `POST /api/v2/discovery/cleanup`.
- **After `POST /api/v2/discovery/republish`, the clean-up does not work straight away.** It skips every ID that is announced at that moment, so the empty entities stay. Restart the gateway first, wait until MQTT is connected, and then call `POST /api/v2/discovery/cleanup`. After the next daily discovery check it works too, without a restart.
- **With `PS=1`,** the clean-up can now and then remove an entity that does have a value. The next `PS=1` summary announces it again.
- **S0 counter:** if you switch it off while MQTT is not connected and then restart, its entities stay until you start that clean-up by hand.
- **Do not upgrade the PIC firmware with OTmonitor over the network: it can brick the PIC.** Use the "PIC firmware" page in the web interface.

## What we tested, and what we did not

Most of these tests were done with the 1.8.0 betas.

**On a gateway**

- `C2=`: a user confirmed on beta.1 that the REST API accepts it, the PIC confirms it and the boiler receives it. We saw the command bar send it with beta.2.
- With the S0 counter off, the four S0 entities are no longer announced.
- Port 25238 ran for 10 minutes with one normal client and one that had stopped reading. The normal client got no broken lines, and the other one was disconnected.
- One gateway ran beta.2 for almost 22 hours, with boiler, thermostat and MQTT connected each time we looked. It restarted once, after an update of the router, and came back by itself. Another gateway, on 1.7.11, did the same.
- On one of our gateways we saw hot water run, but not heating.
- In Home Assistant the owner sees the values update and no extra device. The one-time clean-up of old discovery messages in the broker has not been verified.
- The clean-up did run on one gateway, for 102 OpenTherm IDs, by the gateway's own counters.
- `flash_otgw.bat` downloaded and flashed the newest stable 1.x release (v1.7.11) on a bare ESP8266 module, twice.

**Only in a test on the computer, not on a gateway**

- The force update setting (#708), the false `CS=0` messages (#710), the daily discovery check (#711) and the RBP flags (#712).
- Whole lines for a slow client (#715). We could not reproduce the pyotgw error from that report on our gateway, not on 1.7.11 either.
- Switching the S0 counter on and off, and removing its old entities.
- Reading the PIC settings on request while a client is connected to port 25238 (#715). No public beta had this, so no user has tried it yet.
- `H2=`, and `C2=` and `H2=` as boot commands (#713).
- In `flash_otgw.bat`: starting it from PowerShell 7, the question for the port, picking the newest of several local versions, and stopping after a crash of `esptool` or PowerShell. No public beta had that last one.
- `flash_otgw.sh` and `flash_esp.py`. The port detection on macOS has not been tried on a Mac.

If you reported one of these issues, please tell us there whether 1.8.0 solves it for you, also when it does.

## Upgrade

Flash **both** the firmware and the filesystem: with an old filesystem you keep the previous web interface. A web update is meant to keep your settings, but save them first.

## Thank you

Thanks to **MarkC1210** (#708), **vrsf-nl** (#710), **the-cyberspace** (#711 and #712), **RonnyFranken** (#713) and **SergeyDenwer** (#715) for their reports, and to **TheCurly** for testing beta.1 on a real gateway.

Every change since v1.7.11: https://github.com/rvdbreemen/OTGW-firmware/compare/v1.7.11...v1.8.0

Join us on [Discord](https://discord.gg/zjW3ju7vGQ) for support and discussion.
