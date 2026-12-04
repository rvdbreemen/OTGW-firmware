# OTGW-firmware v1.7.11 Release Notes

**Release date:** 2026-12-04
**Previous release:** v1.7.10
**Platform:** ESP8266 (1.x maintenance line)
**Compare:** [v1.7.10...v1.7.11](https://github.com/rvdbreemen/OTGW-firmware/compare/v1.7.10...v1.7.11)

## Overview

v1.7.11 is a maintenance release for the 1.x (ESP8266) line with one fix in the OpenTherm log. It removes a
long-standing bug: the timestamps in the OT log were off by one frame. With this fix the log timestamps are correct.
Everything else is unchanged from v1.7.10.

No breaking changes versus v1.7.10.

## Bug fixes

### OT log lines carry their own arrival time and stay in PIC order (TASK-3233)

The gateway holds each OpenTherm frame back by one frame, to check the request/answer override. The log line was
stamped before that delay, so every line showed the arrival time of the frame after it. Lines that are no OT frame
(Error 01 to 04, command responses, the banner, PS lines) were decoded at once and could show up before the frame
that came in front of them.

- Every OT log line now shows the time its own frame arrived.
- A held-back frame is printed before any line that is no OT frame, so the log keeps the order the PIC sent.
- Decoding, MQTT and the data objects are unchanged; only the log time and the log order differ.

Recommended for everyone who reads the OT log to follow timing or the order of errors.

## Thanks

Thanks to Schelte Bron (author of the OpenTherm Gateway and its PIC firmware) for reporting the odd timing in the
log. His report exposed this long-standing bug.

## Upgrade

Flash both firmware and filesystem. Settings are preserved.
