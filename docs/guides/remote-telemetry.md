# Remote telemetry (optional, off unless you say yes)

Status: written for 2.0.0-beta.522 and refreshed on 2026-12-05 against origin/dev 91531a831 (firmware beta.558). Every claim below names its source as `file:line` in `src/OTGW-firmware/` (firmware) or `tools/remote-telemetry/` (server). The telemetry headers (`RemoteTelemetry*.h`, `localRecording.h`) and `tools/remote-telemetry/` did not change between beta.522 and that tip except the version banner, so their line numbers still hold; the line numbers into `v2.js`, `restAPI.ino` and `OTGW-Core.ino` were moved to the new tip. Facts that could not be verified are listed in [remote-telemetry-unverified.md](remote-telemetry-unverified.md), and short answers for support are in [remote-telemetry-faq.md](remote-telemetry-faq.md).

## What it is

With remote telemetry on, the gateway sends a diagnostic recording to a server of the firmware maker. It is the same kind of data as a capture you attach to a bug report, but sent automatically. The maker uses it to find problems that cannot be reproduced on a test bench: boilers that behave differently, unusual set-ups, rare errors. The text shown to you is in `src/OTGW-firmware/data/v2.js:196-226` (English; nl, de and el follow the same keys).

The recorder collects OpenTherm frames, SAT tick lines and the debug output into records, closes a record every 60 s or when a section is full, and posts it over HTTPS from its own task (`RemoteTelemetryDevice.h:8-10`, interval `RemoteTelemetryDevice.h:225`). It never sends more than 30 uploads a minute (`RemoteTelemetryDevice.h:1826`).

The feature used to be marked experimental: the Settings card carried an "Experimental" badge (`src/OTGW-firmware/data/v2.js:248`, shown at `src/OTGW-firmware/data/v2.js:10282`). For 2.0.1 the badge and the "Experimental. " wording are removed from the Remote telemetry card (Robert, 2026-12-29), and the Remote telemetry card and the Gateway registration card are one card when both are shown (the registration card stays alone on a board without PSRAM). The feature is still opt-in and off by default; ADR-302 still words it as experimental, so an ADR-302 amendment or superseding record is flagged to the architect (TASK-3940).

## Which way to send us data

- **Board with PSRAM (extra memory, for example the LOLIN S3 Mini):** remote telemetry is the preferred way. It is optional and off until you say yes. If you prefer, you can send a capture instead: run the capture script from the flash zip (`capture-mqtt-debug.bat` on Windows, `capture-mqtt-debug.sh` on Linux and macOS, or `otgw_capture.py`) and attach the file to your report.
- **Board without PSRAM:** there is no remote telemetry option. It cannot be switched on (the REST API answers HTTP 409), no recording is ever sent, and the local recorder on the Sensors page is not available either. Use the capture script. The registration of a gateway works on this board too, with its own switch: see "Gateway registration" in chapter 3 of the manual.

PSRAM is detected when the unit starts, not taken from a fixed list of boards (`platformio.ini:98-106`, `platformHasPsram()` at `src/libraries/Platform/src/platform_esp32.h:430`). `GET /api/v2/settings` reports `remotetelemetrypsram` so a client can tell (`restAPI.ino:4610`).

## Off by default, and the consent question

- It is off unless you opted in (`RemoteTelemetryDevice.h:11-12`). The choice is stored in NVS, namespace `telemetry`, key `optin`: 0 off, 1 on, 2 never asked (`restAPI.ino:3978`, the `optin` health field).
- The web UI asks once, in a dialog titled "Help improve the firmware? (optional)" (`src/OTGW-firmware/data/v2.js:197`). You answer Yes or No.
- **No is final**: the gateway does not ask again (`RemoteTelemetryPolicy.h:263-268`, `askNow`; dialog text `src/OTGW-firmware/data/v2.js:210`). If you turn it off in Settings instead, you may be asked once more after a new release (same function and text).
- A Yes counts only for the version of the text you saw. The consent text has version 1 (`RemoteTelemetryPolicy.h:275`). When the text changes, everyone who said Yes is asked again and no recording is sent until they answer (`RemoteTelemetryPolicy.h:278`, `mayUpload`).
- The REST API only accepts `remotetelemetry=true` together with the current `consentVersion`; otherwise it answers 400 (`restAPI.ino:5004-5012`). There is no `settings.ini` key for it (a `remotetelemetry` line in settings.ini is ignored and only logged, `settingStuff.ino:1101-1105`).

## What is sent

From the dialog text (`src/OTGW-firmware/data/v2.js:202`) and the code paths below:

- OpenTherm messages between thermostat and boiler, including temperatures, setpoints and flame state (`OTGW-Core.ino:6659`, `RemoteTelemetryEvents.h:21-40`).
- SAT decisions and SAT debug lines and readings.
- Firmware error and debug lines. Output that bypasses the `Debug*` macros, such as the telnet banner, is not recorded (`RemoteTelemetryDevice.h:28`).
- Gateway events: setting changes, MQTT publishes and incoming MQTT, REST calls, PIC and OT-Direct commands (also those typed into the network serial port), weather and sensor readings (`RemoteTelemetryEvents.h:21-40`).
- Your settings. Numbers and on/off values go as they are; any other text becomes `set` or `empty` (`localRecording.h:326-340`, `diagIsPlainValue`, and `diagRedactSetting` at `localRecording.h:342-368`).
- Heating times: the data shows when your heating runs, so roughly when someone is home (`src/OTGW-firmware/data/v2.js:202`).

## What is removed or masked

On the device, before a record is built:

- Setting names that contain `pass`, `key`, `token`, `secret`, `user`, `mac`, `url`, `psk`, `auth` or `sensorarea`: value becomes `set` or `empty` (`localRecording.h:67-72`, `localRecording.h:345-350`).
- Location (names ending in `lat` or `lon`): rounded to 0.1 degree, about 11 km (`localRecording.h:75-80`, `localRecording.h:84`, `localRecording.h:351-357`). MQTT topics ending in a location name get the same rounding (`localRecording.h:307-315`).
- In diagnostic text: IPv4 and IPv6 addresses, e-mail addresses, host names, bare hex strings, and the exact values of your Wi-Fi name, the AP password, the gateway MAC and host name, MQTT broker, user and top topic, unique id, NTP host, Home Assistant prefix and preset topic (`localRecording.h:412-418`, `RemoteTelemetryDevice.h:413-421`).
- The "WiFi up" network event sends 0 instead of the IP address (`localRecording.h:320-322`, `RemoteTelemetryDevice.h:786`).
- Debug text from the settings upload path goes through the same redaction (`restAPI.ino:4983`).

The cleaning is pattern matching and not perfect. A name the patterns do not recognise, such as a host name with an unusual ending or a one- or two-letter MQTT user name, can still appear in a diagnostic line (`src/OTGW-firmware/data/v2.js:204`). The data is pseudonymous, not anonymous: the ID, the rounded location and the heating times can together point to one household (`src/OTGW-firmware/data/v2.js:206`).

## What can still be in the data

Three leftovers are known and accepted by the maintainer. They are not hidden and none is fixed yet. There is no date for the fix and this guide makes no promise about one.

1. **Free text is cleaned by patterns, not by a whitelist.** A host name with an unusual ending, or a one- or two-letter MQTT user name, can still appear in a diagnostic line. The consent text says so (`src/OTGW-firmware/data/v2.js:204`). The maintainer accepted this for the beta releases (ADR-312, amends ADR-302 decision 3). A whitelist of known debug format strings is the follow-up and is required before the first stable 2.x release (ADR-312 condition 3); it is TASK-3280, status To Do, nothing built.
2. **The answer to a command typed into port 25238 stays in the recording, on both boards (ADR-326, Accepted 2026-12-05).** The gateway cannot tell the answer to a bridge command from the answer to any other command, so the answer is recorded as a gateway event and as a debug line (`OTGW-Core.ino:6659`, `OTGW-Core.ino:6665`), cleaned like any other text. ADR-302 decision 8 said bridge traffic is not recorded "in either direction"; ADR-326 changes that for the answer direction only, until the whitelist of point 1 exists. The answers carry values such as setpoints, ids and hex, not typed text; ADR-312 notes that this was not proven for every answer. The text of the command itself on an Original OTGW board is not recorded as a command event (ADR-312, second residual, point 2). The consent text already says that commands sent to the boiler, also those typed into the network serial port, are collected (`src/OTGW-firmware/data/v2.js:202`); ADR-326 needs no text change.
3. **Two lines on a board that runs OpenTherm itself (OT-Direct, the OTGW32) can carry the text of a bridge command** (ADR-312, second residual, points 3 and 4, accepted for the beta releases). The echo line printed for a bridge command (`OTDirect.ino:1024`) and the "text ring full" line (`OTGW-Core.ino:4572`) have no mute on origin/dev 91531a831. The ring-full line appears only when the 8-slot command ring is full, which is rare. The fix is TASK-3210, status To Do; a host test for it exists on a lane that is not on origin/dev, and the bench check of it is TASK-3279. Remote telemetry runs only on a board with PSRAM, so this matters only for an OT-Direct board that has PSRAM.

What is not affected: the Original OTGW bridge lines "Net2Ser: Sending to OTGW" and the OT-Direct lines "OTDirect bridge: Sending" and "OTD: cmd" are muted for bridge commands (ADR-312, second residual, points 1 and 2, read in the source and pinned by `tests/test_bridge_debug_not_recorded_3135.py` and `tests/test_otd_ring_bridge_flag_3135.py`; I did not run these tests today).

## Gateway ID

The ID is the first 50 bits of SHA-256(MAC + a random 16-byte secret kept in NVS), written as 10 lowercase base32 characters (`remoteTelemetryMakeId()` in `RemoteTelemetryDevice.h`, `telemetryIdFromDigest()` in `RemoteTelemetryPolicy.h`). Every gateway makes it at its first boot and keeps it, also a board without PSRAM and a gateway that never uses remote telemetry (TASK-3833); making it sends nothing. When the ID cannot be stored it stays empty. It cannot be traced back to the MAC without the secret. It stays the same over reboots, OTA, a filesystem flash and the USB migration. A full flash erase drops the secret and gives a new ID. If you want data of the old ID deleted, note the old ID (Settings > System > Remote telemetry) before you erase. You can also request a new ID while telemetry is off; while it is on the request answers 409. The old record stays on the server until the 30-day delete (`restAPI.ino:4996-5001`, `remotetelemetryresetid`).

## Where it goes and how long it stays

- A PocketBase server run by the maintainer on a NAS at home, in the EU and self-hosted (ADR-302 point 6, Accepted; the constraint is in ADR-290), reached over HTTPS through a Cloudflare tunnel. The page states the place from that decision; the live server was not inspected for this page. Cloudflare terminates TLS and can technically see the data in transit; the maintainer accepted that on 2026-11-15 (`tools/remote-telemetry/pocketbase/README.md:33-34`, `src/OTGW-firmware/data/v2.js:208`).
- The device checks the server certificate against four pinned roots (`RemoteTelemetryRoots.h`, list in `RemoteTelemetryDevice.h:50-58`).
- Retention: every hour at minute 17 all batches older than 30 days are deleted. It is fixed, not a setting (`tools/remote-telemetry/pocketbase/pb_hooks/retention.pb.js:2-3`). That makes the longest a stored record lives 30 days plus one hour.
- Deletion on request: first turn off remote telemetry and the gateway registration, then send the gateway ID (Settings > System) to the maintainer in a private message on Discord. Do not post the ID in public. The maintainer deletes all data under that ID, the registration included, within 7 days (`rtel.delete_hint` in `src/OTGW-firmware/data/v2.js`).
- The server does not store your internet address: new request-log rows hold no client IP, and the older rows that did were purged on 2 December 2026 (evidence in the register, item 1).
- Residuals, named openly: see "What can still be in the data" below.

## How to opt in or out

- First run or after an update: answer the dialog.
- A Yes also registers the gateway, before telemetry is turned on (ADR-429). A gateway that had telemetry on already is registered by the browser at the next visit to the page, also after an earlier no to the registration, and the page then says once what was sent. The upload does not wait for the registration. To stop both, turn off remote telemetry first, then the gateway registration. See "Gateway registration" in chapter 3 of the manual.
- Later: Settings > System > Remote telemetry, switch "Send remote telemetry" (`src/OTGW-firmware/data/v2.js:211`). Turning it off drops what was captured but not yet sent, on both Off and On (`RemoteTelemetryDevice.h:1698-1706`, `remoteTelemetryDropCaptured`). The dialog says sending stops at once (`src/OTGW-firmware/data/v2.js:210`); an upload that is already in flight was not checked (register, item 13). The same switch is available over REST as `remotetelemetry` (`restAPI.ino:4581`).
- Data already on the server stays until the 30 days pass, or until you ask for deletion. The 30 days apply to the recordings. The device record (gateway ID, firmware version, board, last login, an empty label) stays on the server until you ask for deletion (register, item 15).

## Boards without PSRAM

Remote telemetry only runs on a board with PSRAM (`RemoteTelemetryDevice.h:25`, `RemoteTelemetryDevice.h:1709`, `RemoteTelemetryPolicy.h:263-266`). Without PSRAM the upload never starts, the consent question is not asked (`askNow` returns false) and a REST request to turn it on is refused with HTTP 409 and the body `{"error":"remote telemetry needs PSRAM: not available on this board"}` (`restAPI.ino:5035-5039`, beta.582 and later; before that the request answered 200 while the setting stayed off). The check comes before the consent version check. `GET /api/v2/settings` reports `remotetelemetrypsram` so a client can tell (`restAPI.ino:4610`).

The local diagnostic recorder (the recording card on the Sensors page) needs PSRAM as well since beta.583: on a board without PSRAM it is not available, also when enough heap is free (`RemoteTelemetryDevice.h:1403`, maintainer decision of 10 December 2026). The start request is refused with a reason that names the missing PSRAM (`localRecording.h:34`, `localRecording.h:43`), and the Sensors card says "Recording is not available on this board: it needs a board with PSRAM (extra memory)." with the Start button disabled (`src/OTGW-firmware/data/v2.js:6755`, `src/OTGW-firmware/data/v2.js:6760`). Beta.581 and older could still start a small 8 KB ring in internal RAM there. On a board with PSRAM the ring is 1.5 MB (`RemoteTelemetryDevice.h:1250`). Use the capture script on a board without PSRAM.

What the web page shows depends on the build:

- **beta.522 and older:** the card shows the label "Needs a board with PSRAM" (`rtel.needs_psram`, `src/OTGW-firmware/data/v2.js:216`), but the switch itself can still display as on on such a board. The upload is blocked anyway. The beta.522 release notes list this under Known issues.
- **Builds after beta.522 up to the build before TASK-3369 (commit 38b269b9f, TASK-3214; it is in beta.537 and so in beta.558):** on a board without PSRAM the Remote telemetry card showed its title and one sentence and nothing else: "Not available on this board: remote telemetry needs a board with PSRAM (extra memory). Nothing is ever sent." That text and its translations are removed from the web UI.
- **Builds with TASK-3369 (commit `fdd51b087` on `dev`, on the maintainer's request of 10 December 2026):** on a board without PSRAM there is no Remote telemetry card at all: no title, no notice, no switch, no gateway ID, no links. The Settings page does not render it (`rtelCardShown`, `src/OTGW-firmware/data/v2.js:10416`, used at `v2.js:5375`), and a card that was shown is removed as soon as the health answer reports `psram: false` (`refreshRtelCard`, `v2.js:10437`). The header badge stays hidden (`telBadgeState`, `v2.js:10287`), and the web UI does not offer the telemetry question there (`telAskNeeded`, `v2.js:10280`; `telOffered`, `v2.js:10276`, needs the setting `remotetelemetrypsram`). The local recorder card on the Sensors page is a separate card and is not changed by this. Which published build first contains TASK-3369 is not checked here. A bench check of the first-run question on a board without PSRAM is not done (TASK-3214, AC3).

## When the server is not reachable

- Capture goes on into the one PSRAM ring (ADR-315): the upload reads it through its own cursor, so the ring is also the outage buffer. A full ring gives up its oldest unsent record and counts it (`evicted`, `ring_unsent`). Measured by otgw-poc-dev on 5 of 12 field units over 24 h: 360 to 760 records an hour at 720 to 990 B per stored record, so the 1.5 MB ring holds about 2.8 to 5.2 hours; not measured by the docs lane.
- A full queue gives up its oldest record, never the one on the wire (`RemoteTelemetryDevice.h:352-355`). The count is `evicted`.
- A record the collection point did not store is never freed silently. Unreachable answers (no answer, a timeout, 404, 429, 5xx) and a rejected token keep the record queued. A plain 400 keeps it queued too, because it can be a transient answer while the collection point restarts; the third refusal of the same record gives it up and counts it: `refused_lost` in the health JSON, and the next record's lost section (SEC_LOST, TASK-3363). The same record is tried again after 5 to 6 minutes and after another 9 to 10 (ADR-418), so giving it up takes about a quarter of an hour. A 400 that says the batch is already stored counts as stored.
- Retries back off (ADR-353, ADR-419): about 1 minute after the first failure, doubling per failure, and never longer than 10 minutes, whatever the reason: no answer, a refused login, an id clash, a block or a pause on the server. A record that the server refuses has its own two waits, 5 to 6 and then 9 to 10 minutes (ADR-418). The ladder starts again only after a record was stored, not after a login. Each wait is spread randomly over 50 to 100 % of its base, drawn from a per-unit generator seeded at boot from the factory MAC and a hardware random value; the seed is never stored or sent and is not the telemetry ID (`RemoteTelemetryPolicy.h`, `remoteTelemetryBackoff` in `RemoteTelemetryDevice.h`).
- After an outage the backlog goes out with a token bucket: up to 5 records back to back, then one every 2.5 s, the same for every unit (24 a minute, at most 28 in any minute; ADR-353 rule 7). A web request on the gateway ends the burst.
- Records are sent oldest first after the next successful login (`RemoteTelemetryDevice.h:1241`).
- A capture point waits at most 10 ms for the recorder; an item or record that is still lost is counted and reported in the next record, so a gap is never silent (`RemoteTelemetryDevice.h:26-27`, `RemoteTelemetryDevice.h:227`).
- If the maintainer stops a gateway (the `stopped` flag on its record, TASK-3213, ADR-317 part B), the gateway keeps polling every 10 minutes, but captures nothing for the upload and sends no recording (`remoteTelemetryApplyStop` in `RemoteTelemetryDevice.h`). Records captured before the stop stay in the ring and are sent after the resume; records captured during the stop (for example by a local recording) are not sent (`RecRing::upSkip`). The stream carries a pause marker at the stop and one at the resume, so the seq gap is not loss. The consent text and the opt-in do not change, so nobody is asked again. The user's Off forgets the stop.
- If the maintainer blocks a gateway the server answers 403 `otgw-blocked`; a block beats a stop; the gateway pauses uploads, keeps capturing into the ring and backs off up to 10 minutes (`remoteTelemetryBlocked` in `RemoteTelemetryDevice.h`).
- How long the queue bridges an outage depends on slots and load. The code comment says about 20 minutes of records at one record per 11 s under debug load (`RemoteTelemetryDevice.h:261-263`). At the normal close interval of 60 s (`RemoteTelemetryDevice.h:225`) Up to 128 records, the count measured on a 2 MB board with local recording off, are about 2 hours at one record per minute; about 45 when local recording was started first. The slot count is measured; the duration is arithmetic from it, not an outage test (register, item 2). Draining runs at most 30 uploads a minute (`RemoteTelemetryDevice.h:1826`).

## Troubleshooting

- **Status badge** (Settings card and header): "Telemetry online", "Telemetry paused", or off (labels `src/OTGW-firmware/data/v2.js:226-228`, state `telBadgeState` at `src/OTGW-firmware/data/v2.js:10286`). On a board without PSRAM there is no card and the badge is hidden (see Boards without PSRAM). The `state` field in `health.remote_telemetry` reads `off`, `connected`, `error` or `connecting` (`restAPI.ino:3982`).
- **Health fields** under `GET /api/v2/device/health` (`restAPI.ino:3955-3990`): `enabled`, `svc`, `capturing`, `connects`, `connect_fails`, `sent`, `failed`, `last_status`, `evicted`, `dropped`, `refused_lost`, `tls_refused`, `id`, `ring_bytes`, `ring_entries`, `ring_unsent`, `ring_refused`, `stopped` (the maintainer stopped this gateway), `blocked` (the last login, refresh or upload answered 403 `otgw-blocked`; cleared by the next good login), `poll_minutes` (how often a paused, blocked or stopped unit asks again: 15), `optin`, `ask`, `consent_ver`, `consent_at`, `state`, `lost_lock`, `lost_full`, `lost_cut`, `loc_sync_fail`, `psram`, `maxblock`, `min_free`, plus connection memory counters (`conn_heap`, `conn_block`, `conn_psram`, `fail_heap`, `fail_block`, `heap_skips`).
- `last_status` is the HTTP status of the last attempt. `connect_fails` rising with `state: error` means the server or the network is unreachable. `tls_refused` rising means certificate verification failed.
- `optin: 1` and `consent_ver: 0` means "opted in under an older text": no recording is sent until you answer the dialog again (`RemoteTelemetryPolicy.h:272-285`).
- Telnet shows lines starting with `telemetry:` for each send and for refusals (`RemoteTelemetryDevice.h:1217`, `RemoteTelemetryDevice.h:1709-1711`).

## Not yet done or not yet tested

This list mirrors the beta.522 release notes, "Not verified yet" and "Known issues":

- No long run (8 hours) on the exact release build; the evidence is from the build just before it, with identical firmware source.
- The outage behaviour is only seen on one natural time-out and one short unplanned server restart; the planned outage test (R5) has not been run.
- A full erase gives a new ID: described from the code, not tested on a unit.
- No-PSRAM behaviour: since TASK-3369 there is no card (see Boards without PSRAM). TASK-3369 AC1 (ticked in that task) rests on a web UI test and screenshots with synthetic data; it has not been seen on a real unit. Onboarding on such a board and the firmware refusal of an old stored opt-in: TASK-3214 AC3 and AC1, still open.
- The web UI does not yet show the stopped or blocked state in the telemetry card: TASK-3591.
- nl, de and el texts of the dialog are not all complete: TASK-3211.
- The server dashboard: TASK-3212.

## Proposed changes, not in the firmware

Two decisions are written down as Proposed ADRs. Neither is accepted and neither is in the code on `dev`; everything above describes the code as it is. They may change before they are accepted.

- **One buffer for outages** (`docs/adr/ADR-315-*.md`): the PSRAM ring would become the only outage buffer for both the upload and the local download, and the send queue of up to 128 slots would be removed. Today the queue and the local recording ring exclude each other on a 2 MB board (see "When the server is not reachable").
- **Backoff while paused, and stop/resume of one gateway** (`docs/adr/ADR-317-*.md`): a paused or blocked gateway backs off to at most 10 minutes (ADR-419; 15 under ADR-317, 60 before it), and the maintainer could stop and resume one gateway from the server. The user's own choice and the consent text would not change. Robert decided the stop and resume behaviour on 2026-12-03 (ADR-317 part B): records kept from before a stop are sent after the resume, a block beats a stop, and records captured during a stop are not sent. Both parts are in the firmware since TASK-3213 (stop and resume through the `stopped` flag).
