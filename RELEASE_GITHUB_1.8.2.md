**OTGW-firmware v1.8.2 (ESP8266, 1.x maintenance line)**

**One older admin route now makes the same checks as the other admin routes.**

v1.8.2 is a small maintenance release for the 1.x (ESP8266) line. It closes one gap found in the web server's request checks on existing behaviour. No breaking changes. Without a web password the admin routes stay open, as before.

### Fixed

- **One older admin route now makes the same request checks as the other admin routes.** With a web password set, it requires the same authentication as the other admin routes. Without a web password, the admin routes stay open, as before.

### Tested

- Host tests for the request checks (red on the old code, green with the change).
- Bench test on an ESP8266 gateway: 10 of 10 checks passed.

### Upgrade notes

- From v1.8.1: update over WiFi with the filesystem and firmware files from the release zip; your settings stay (save them first anyway).
- From 1.7.x or earlier: use the flash tools from v1.8.0 or later, which always download the newest stable 1.x release. A USB flash erases your settings and the WiFi login.

**ESP32-S3 gateways** use the 2.x firmware line; v1.8.2 is for the ESP8266 gateways only.

Full release notes: RELEASE_NOTES_1.8.2.md
Compare: v1.8.1...v1.8.2
