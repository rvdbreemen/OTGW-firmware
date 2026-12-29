# OTGW-firmware v1.8.1 Release Notes

**Release date:** 2026-12-29
**Previous release:** v1.8.0
**Platform:** ESP8266 (1.x maintenance line)
**Compare:** [v1.8.0...v1.8.1](https://github.com/rvdbreemen/OTGW-firmware/compare/v1.8.0...v1.8.1)

## Overview

**The three connected flags stay true in PS=1 summary mode.**

v1.8.1 is a small maintenance release for the 1.x (ESP8266) line. It fixes one issue from your reports on v1.8.0 and changes nothing else.

## Fixed

### OpenTherm bus liveness in PS=1 summary mode (GH #753)

In PS=1 summary mode the PIC sends comma-separated summary lines instead of separate OpenTherm messages. The summary handler did not update the bus liveness, so `thermostatconnected`, `boilerconnected` and `otgwconnected` (the connected flags in the web UI and on MQTT) went false while the summary values kept updating.

A valid PS=1 summary line now marks both sides (boiler and thermostat) as seen and evaluates the liveness right away, so the connected flags stay true while summaries arrive. After 30 seconds without a summary the regular liveness check still clears them, as before. The path for normal OpenTherm messages is unchanged.

## Upgrade notes

- From v1.8.0: update over WiFi with the filesystem and firmware files from the release zip; your settings stay (save them first anyway).
- From 1.7.x or earlier: use the flash tools from v1.8.0 or later, which always download the newest stable 1.x release. A USB flash erases your settings and the WiFi login.
- No breaking changes versus v1.8.0. See [docs/BREAKING_CHANGES.md](docs/BREAKING_CHANGES.md).
