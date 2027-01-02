# OTGW-firmware v2.0.5

**OTGW-firmware v2.0.5** is a patch release on top of v2.0.4 (ESP32-S3 only). It closes one gap in the web server's request checks on existing behaviour. Without a web password the admin routes stay open, as before. The firmware behaves as in v2.0.4 for MQTT, Home Assistant and SAT.

## Fixed

- **Web server**: an older admin route now makes the same request checks as the other admin routes. With a web password set, it requires the same authentication as the others. Without a web password the admin routes stay open, as before.

## Tested

- Host tests for the request checks (red on the old code, green with the change).
- Bench test on the beta build (2.0.5-beta.2): 8 of 8 checks on one board and 9 of 9 on the other; the counter-check on 2.0.4 let it through as expected.
- The release build itself: the results of its bench check and its 75-minute soak are on the [GitHub page of this release](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.5).

## Not tested

- A real browser against a gateway with a web password set is not part of the bench result.

## Upgrade notes

- From v2.0.2, v2.0.3 or v2.0.4: update over WiFi via `http://<device-ip>/update` with the firmware and the filesystem file from the release zip; your settings stay (save them first anyway).
- From v2.0.1 or older: read the [v2.0.2 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.2) first. The first start resets the heating curve slope to 2.0, and the gateway asks the registration question again.
- **DIYLESS board mode: update over USB only, not via `/update`.** This has not changed. On that board a restart by software can leave the gateway silent until you remove the power (GH #738). The cause is not known yet, so the firmware refuses such a restart and an update from the web page. In the flash tool, use choice 1, and remove the power for 10 seconds when the tool asks for it: the settings apply only after that. Do not use choice 2: this board refuses the repair on the update page.
- ESP8266 gateways use the 1.x firmware line; v2.0.5 is for the ESP32-S3 gateways only.

Release type assessment: PATCH 2.0.5 (one fix in the web server; no API or MQTT change).

Compare: [v2.0.4...v2.0.5](https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.4...v2.0.5)
