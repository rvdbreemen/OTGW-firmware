# OTGW-firmware v2.0.5

**OTGW-firmware v2.0.5** is a patch release on top of v2.0.4 (ESP32-S3 only). It closes one gap in the web server's request checks on existing behaviour. Without a web password the admin routes stay open, as before. The firmware behaves as in v2.0.4 for MQTT, Home Assistant and SAT.

## Fixed

- **Web server**: an older admin route now makes the same request checks as the other admin routes. With a web password set, it requires the same authentication as the others. Without a web password the admin routes stay open, as before.

## Tested

- Host tests for the request checks (red on the old code, green with the change).
- Bench test on the beta build (2.0.5-beta.2): 8 of 8 checks on one board and 9 of 9 on the other; the counter-check on 2.0.4 let it through as expected.
- Final build: bench and a 75-minute soak on the release build (to be filled in from the ledger).

## Not tested

- A real browser against a gateway with a web password set is not part of the bench result.

## Upgrade notes

- From v2.0.4: update over WiFi with the filesystem and firmware files from the release zip; your settings stay (save them first anyway).
- ESP8266 gateways use the 1.x firmware line; v2.0.5 is for the ESP32-S3 gateways only.

Compare: [v2.0.4...v2.0.5](https://github.com/rvdbreemen/OTGW-firmware/compare/v2.0.4...v2.0.5)
