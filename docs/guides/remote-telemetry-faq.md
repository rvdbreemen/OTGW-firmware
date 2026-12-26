# Remote telemetry: short answers for support

Source for every answer: [remote-telemetry.md](remote-telemetry.md) (with `file:line`). Written for 2.0.0-beta.522.

**Is it on by default?** No. It is off until you answer Yes in the dialog or switch it on under Settings > System > Remote telemetry.

**I answered No. Will it ask again?** No. A No in the dialog is final. If you switch it off in Settings instead, you may be asked once more after a new release.

**What does it send?** OpenTherm messages (temperatures, setpoints, flame on or off), SAT decisions, firmware debug lines, gateway events (setting changes, MQTT and REST traffic, commands to the boiler), weather and sensor readings, and your settings. It shows when your heating runs, so roughly when someone is home.

**Does it send my passwords, Wi-Fi name or IP address?** Passwords and tokens are masked. Wi-Fi name, the gateway MAC and host name, IP addresses, e-mail addresses, MQTT broker, user and topic prefix, and the NTP server name are removed from the diagnostic text. Text settings go only as "set" or "empty". The cleaning is pattern matching and not perfect, so an unusual name can still appear in a debug line.

**Is my location sent?** To the telemetry server: only if telemetry is on and you entered a location for the weather feature, and then rounded to 0.1 degree (about 11 km). Separately, the weather feature itself sends your saved location (4 decimals, not rounded) to Open-Meteo every 15 minutes or more; see the weather section of the SAT manual ("What is sent where").

**Is it anonymous?** Pseudonymous. The gateway ID cannot be traced back to the MAC address, but the ID, the rounded location and the heating times together can point to one household.

**Where does it go, and who can read it?** To a server of the firmware maker, a NAS at the maker's home. The connection is encrypted and passes through Cloudflare's tunnel, which can technically see it in transit. The server does not store your internet address.

**How long is it kept? Can it be deleted?** The recordings are deleted automatically after 30 days; the device record (gateway ID, firmware version, board, last login) stays until you ask for deletion. To have it removed sooner, first turn off remote telemetry and the gateway registration, then send the gateway ID (Settings > System) to the maintainer in a private message on Discord. All data under that ID, the registration included, is deleted within 7 days.

**Where do I find my gateway ID?** Settings > System > Remote telemetry, or `id` under `health.remote_telemetry` in `GET /api/v2/device/health`.

**Does a firmware update or the USB migration change the ID?** No. A full flash erase does, because it removes the secret the ID is made from. Note the old ID first if you want its data deleted.

**Which way should I send you data?** If your board has PSRAM (extra memory, for example the LOLIN S3 Mini), remote telemetry is the preferred way. It is optional and off until you say yes. You can also send a capture instead: run the capture script from the flash zip (`capture-mqtt-debug.bat`, `capture-mqtt-debug.sh` or `otgw_capture.py`) and attach the file to your report.

**My board has no PSRAM. What happens?** There is no remote telemetry option on a board without PSRAM. It cannot be switched on (the REST API answers HTTP 409), no recording is ever sent, and the question is not asked. The registration of a gateway is separate and works on this board too. The local recorder on the Sensors page is not available there either, since beta.583. Use the capture script instead (see the answer above). In beta.522 the settings page could still show the switch as on on such a board; that display was a known issue, not a sign that data left the unit.

**The server is down. Do I lose data?** The gateway queues records (up to 128 records, measured on one 2 MB board with local recording off; about 45 when local recording was started first; other PSRAM sizes are not measured; a later change merges both), drops the oldest when full, and retries with a growing wait of up to 10 minutes. A short outage costs nothing; a long one loses the oldest records. At one record per minute 128 records are about 2 hours, by arithmetic; no outage test has measured it.

**How do I see if it works?** The badge shows "Telemetry online" or "Telemetry paused". `state` in the health JSON reads `connected`, `connecting`, `error` or `off`; `sent` and `failed` count the uploads.

**Does it change how SAT controls my boiler?** No. SAT's debug lines and readings feed the recorder, nothing flows back.

**What is not tested yet?** The long run on the exact release build, the planned server outage test, and a full erase giving a new ID on a unit. See the guide, last section.

**I typed a command into port 25238. Can it end up in the recording?** The answer to it can, on both boards, until the whitelist exists (ADR-326, TASK-3280); it is cleaned like other text and normally holds values, not typed text. On an OT-Direct board two rare lines can carry the command text itself (guide, "What can still be in the data"). Nothing is promised about when this changes.
