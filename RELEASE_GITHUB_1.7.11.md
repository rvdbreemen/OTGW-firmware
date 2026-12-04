**Maintenance release: OT log lines carry their own arrival time and stay in PIC order.**

v1.7.11 is a maintenance release for the 1.x (ESP8266) line with a single fix: it removes a long-standing bug that put the OT log timestamps off by one frame. The log timestamps are now correct. No breaking changes versus v1.7.10.

Full release notes: [RELEASE_NOTES_1.7.11.md](https://github.com/rvdbreemen/OTGW-firmware/blob/main/RELEASE_NOTES_1.7.11.md) | [README](https://github.com/rvdbreemen/OTGW-firmware/blob/main/README.md) | [CHANGELOG](https://github.com/rvdbreemen/OTGW-firmware/blob/main/CHANGELOG.md)

## Fixed

- **OT log lines carry their own arrival time and stay in PIC order.** Each OT frame was stamped with the arrival time of the frame after it, and lines that are no OT frame (errors, command responses, banner) could show up before the frame that preceded them. Each frame now keeps its own time, and a held-back frame is printed before any line that is no frame. Decoding and MQTT are unchanged. (TASK-3233)

## Thanks

Thanks to **Schelte Bron** (author of the OpenTherm Gateway and its PIC firmware) for reporting the odd timing in the log, which exposed this long-standing bug.

## Upgrade

Flash both firmware and filesystem. Settings are preserved.

Join us on [Discord](https://discord.gg/zjW3ju7vGQ) for support and discussion.
