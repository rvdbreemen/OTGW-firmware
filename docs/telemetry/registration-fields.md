# Registration of a gateway: the field list

This is the list of what the web page sends when a gateway registers (ADR-401, TASK-3835, from v2.0.0-beta.895). It is separate from the recordings of remote telemetry, which have their own [field list](field-list.md).

Source: `regRecord()` and `regSend()` in `src/OTGW-firmware/data/v2.js`, read on 2026-12-25. A field that is not in this table is not in the record. ADR-401 asks for the step or card to be shown again before a new field, a finer location or a new receiver is used.

| Field | Content | Rule |
|---|---|---|
| `uid` | The gateway ID, the same as in remote telemetry | 10 characters; cannot be turned back into the MAC address |
| `fw` | Firmware version | Without the part after `+` |
| `board` | Board type | As `hardware_type` in `/api/v2/device/info` |
| `flash_mb` | Flash size | Whole MB |
| `psram_mb` | PSRAM size | Whole MB, 0 when there is none. When PSRAM is in the chip but did not start: the size the chip reports |
| `chip` | Type of the ESP32-S3 | As `chip_model` |
| `net` | Connection in use | `ethernet` or `wifi` |
| `wired` | Whether the board has a network port | `yes` or `no` |
| `consent` | Remote telemetry allowed | `yes`, `no`, `not_asked` or `not_possible` (no PSRAM). A yes to an older text counts as `not_asked` |
| `lat`, `lon` | Location | Rounded to 0.1 degree, about 11 km. Both empty when no location is set or the user chose not to use one |

When a value other than the location is missing, nothing is sent.

## What comes with it

- The server adds the time of the report.
- The server also sees the internet address, the operating system, and the type, version and language of the browser. The request log keeps the time, the browser text as sent and the result for about 7 days, without the internet address (read on the live server on 2026-12-25).
- The connection passes through Cloudflare, which can read it and sees the internet address. What Cloudflare keeps is not known.
- The page sends without cookies and without a referrer, from a worker without an address of its own, so that the address of the gateway in the home network is not sent.

## When, how long and how to remove it

Once after the user presses the button of the step or the card, and once after each change of the firmware version, as long as the switch is on. A registration stays until 24 months after the last report of the ID. How to have it removed earlier: "Gateway registration" in chapter 3 of the manual.
