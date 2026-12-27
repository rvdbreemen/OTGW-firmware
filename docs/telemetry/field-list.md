# Remote telemetry: the field list (what is collected, what never is)

Status: draft for the otgw-architect review (TASK-3135, ADR-302 decision 2). Written by otgw-poc-dev on lane-poc-priv
(9616bfc57 and later) from the code, not from a running unit. Every item below says how it is redacted before it enters the
record, which sentence of the approved English consent text covers it, and what changed in the privacy fixes of 2026-11-27.
A field that is not in this file is not sent. A new category raises `consent_ver` (ADR-302 decision 1).
Version of this list: 2026-12-12, TASK-3341 (ADR-337) added the device record location (section 1). `consent_ver` does not move: same category, same rounding as the weather location.
Changed 2026-12-26, TASK-3901: the third field of EV_REBOOT holds the reason of a restart by the firmware itself; it was empty. `consent_ver` does not move: same event, same category.

Consent text: `OTGW-field-data/_comms/telemetry_optin_text.md`, draft 2, approved by Robert (relayed, 2026-11-26 ~23:30).
Sentences are quoted by their lead words: "What is sent", "Not removed today", "Removed or masked", "Where and how long".

## 1. Sections of a record

| Section | Content | Redaction | Consent sentence |
|---|---|---|---|
| OT frames | every OpenTherm frame as received (time, direction, message id, data, counters) | none needed: numbers | "What is sent: ... OpenTherm messages between thermostat and boiler (temperatures including the room temperature, setpoints, flame on or off)" |
| SAT state | SATTICK values, setpoints, PID terms, mode changes | none needed: numbers | "the decisions of the SAT control" |
| Debug text | tee of the firmware debug output, line by line | `remoteTelemetryScrub`: IPv4 and MAC/BSSID patterns, e-mail addresses, hostnames (known top-level domains and local suffixes), the joined SSID, the fallback AP password, the unit's own MAC (both cases) and host name, and the free-text settings the unit knows at run time: MQTT broker, MQTT user, MQTT topic prefix (factory `OTGW` stays readable), MQTT unique id, NTP server, Home Assistant discovery prefix (factory `homeassistant` stays readable) and the SAT preset-sync topic (12 words in all). Also the short number of every wired sensor that was found (TASK-3820) | "firmware error and debug lines"; "Removed or masked" |
| Events | the typed items of section 2 | per type, section 2 | "gateway events such as setting changes, MQTT and REST traffic, and weather and sensor readings" |
| Lost counts | items and records lost by reason (lock wait, buffer full, text cut) | numbers | not named; counts only, no content |
| Frame sequence | first and last OT frame sequence number of the record | numbers | not named; counters only |
| Device record location (`devices.lat`, `devices.lon`) | the gateway's own location, sent in its own PATCH after a batch and whenever it changes, only while remote telemetry is on | rounded to 0.1 degree by the one rule of the other location items; null when the location is not set (0,0) or the gateway is opted out; nulled on the collection point 30 days after the newest batch and on a deletion request (ADR-337) | "What is sent" (the location, rounded) |

## 2. Event types

Status words: SENT (as described), CHANGED (changed by the privacy fixes of 2026-11-27, wording below), NEVER WRITTEN (the
event type exists in the encoder but the firmware does not write it in the first beta).

| Type | Fields | How it is redacted | Status | Consent sentence |
|---|---|---|---|---|
| EV_PIC_CMD 11, EV_OTD_CMD 12 | command text sent to the PIC / OT-Direct | the shared scrub (address, e-mail, hostname, SSID, own MAC and host), cut at the text limit | CHANGED (scrub added; port 25238 bridge text is never recorded here, but after a bridge settings command the firmware's own derived PR=<letter> read-back cycle appears: it shows that a command happened, not its text; the read-back itself shows the stored setting) | "gateway events" |
| EV_RESPONSE 13 | PIC response text | same scrub | CHANGED (scrub added) | "gateway events" |
| EV_MQTT_PUB 14 | topic text, value text | same scrub on both; a value whose topic ends in lat or lon (the weather location) is rounded to 0.1 degree | CHANGED (location rounding, hostname scrub) | "MQTT and REST traffic"; "Not removed today: ... topic names" |
| EV_MQTT_IN 16 | topic text, command text | `diagRedactBody` (values after secret-like keys blanked, lat/lon values rounded to 0.1 degree), same scrub | CHANGED (location rounding, hostname scrub) | "MQTT and REST traffic" |
| EV_REST_IN 17 | route number, method, body of a non-GET request | body dropped for `/settings`, the BLE bind key and roster routes and routes with a secret-like name; otherwise `diagRedactBody` and the scrub | CHANGED (lat/lon rounding in bodies, hostname scrub) | "MQTT and REST traffic" |
| EV_REST 34 | route number, method, status (every request except a GET answered 200) | numbers only | SENT | "REST traffic" |
| EV_REST_GETS 35 | per route number the count of GETs answered 200 since the last item | numbers only | SENT | "REST traffic" |
| EV_SETTING 20 | field name, value | `diagRedactSetting`: secret-named fields "set" or "empty"; fields ending in lat or lon rounded to 0.1 degree; every other value only when a plain number or a boolean, else "set" or "empty" | SENT (strict rule since TASK-3010) | "setting changes" |
| EV_WEATHER 18 | temperature, humidity, wind of the weather lookup | numbers; no coordinates | SENT | "weather ... readings" |
| EV_BLE 19 | roster slot number, temperature, humidity, battery, signal strength | no MAC address, only the slot number | SENT | "sensor readings" |
| EV_DALLAS 30 | sensor index, temperature | the 1-wire ROM address is NOT sent (was sent before 2026-11-27) | CHANGED (address removed) | "sensor readings" |
| EV_S0 31 | pulses, total, last pulse duration | NEVER WRITTEN: the energy-meter pulses show when heat or hot water runs and the approved consent text does not name them (otgw-architect, coordinator 2026-11-27, ADR-302 decision 2) | NEVER WRITTEN | not applicable |
| EV_NET 32 | kind (WiFi up or down), signal strength, u32 | kind 0 (up): the u32 is 0, the IP address is NOT sent (was sent before 2026-11-27); kind 1 (down): the disconnect reason | CHANGED (IP removed) | "gateway events" |
| EV_MQTT_CONN 33 | up or down, reason code | numbers | SENT | "MQTT ... traffic" |
| EV_WEBHOOK 37 | state, HTTP status | numbers; no URL | SENT | "gateway events" |
| EV_FW 38 | kind (PIC flash start or done, OTA start or end, file upload or delete), result, text = the file extension only (".hex", ".bin", else empty) | `diagFwClass`: the file name and the directory never leave (F2) | CHANGED (name removed) | "gateway events" |
| EV_REBOOT 21 | boot count, reset reason text (platform string), reason of a restart by the firmware itself: one of the fixed texts of the firmware (TASK-3901), empty after any other reset | none needed: no name, address or setting is in these texts | SENT | "gateway events" |
| EV_TIME_SYNC 23 | unix time | number | SENT | not named; time stamp |
| EV_HEALTH 39 | free heap, largest block, minimum free heap, signal strength, uptime | numbers | SENT | "diagnostic recording" |
| EV_MODE 40 | kind, value (simulation flags, central telemetry mode) | numbers | SENT | "gateway events" |
| EV_SESSION 42 | start time, next frame number, firmware version, telemetry ID | the ID is SHA-256(MAC and a random NVS salt), first 50 bits (TASK-3010) | SENT | "Your gateway is recognised by an ID that cannot be traced back to its MAC address" |
| EV_DATE 43 | local midnight time, date text | NEVER WRITTEN: the offset to UTC would show the time zone, which the approved consent text does not name (same decision). The date change still triggers the settings snapshot | NEVER WRITTEN | not applicable |
| EV_PAUSE 44 | reason text (fixed strings) | none needed | SENT | not named; capture pause |
| EV_TELNET_KEY 36 | one key byte | NEVER WRITTEN: the telnet console is unauthenticated and its keys are raw user input (privacy review flag 5) | NEVER WRITTEN | not applicable |
| EV_BRIDGE_IN 41 | port 25238 bridge command text | NEVER WRITTEN: the bridge command text is not recorded as this event (ADR-302 decision 8). The answer direction is not covered: the answer to a bridge command stays in the recording as EV_RESPONSE and a debug line until the whitelist (ADR-326, TASK-3280) | NEVER WRITTEN | not applicable |

## 3. Never collected (ADR-302 decision 3) and where the code enforces it

| Never collected | Enforced by |
|---|---|
| IP addresses | `diagScrubAddrs` on every text path; `diagNetField` sends 0 for the IP of EV_NET; tests: `test/host/test_local_recording_redaction.py` (cases A, N), `tests/test_remote_telemetry_no_addresses.py`, `tests/test_remote_telemetry_privacy_wiring.py` |
| MAC and BSSID addresses | `diagScrubAddrs` (six hex pairs with ':' or '-'), the unit's own MAC as bare hex by `diagScrubWord` (both cases); BLE roster by slot number only. A BLE sensor address without separators: 12 hex digits with a letter by `diagScrubBareHex`, only digits by `diagScrubWord` when the sensor is in the settings (TASK-3793, `tests/test_remote_telemetry_digit_serials_3793.py`) |
| WiFi name (SSID), AP password | `diagScrubWord` with the cached SSID and the AP default password (case W) |
| Host and gateway names | `diagScrubHostnames` (known top-level domains and local suffixes, cases H) and the unit's own host name by `diagScrubWord`; the 1-wire ROM address is not sent as a field (the settings SATsensorarea0 to 3, which hold one, are sent as "set" or "empty", TASK-3793), and in text its 16 characters are masked by `diagScrubBareHex`: with a letter always, with only digits when the family code and the Dallas CRC8 are right (TASK-3793); its short form of 8 or 9 characters (setting "Legacy topic format") for every sensor that was found, by `remoteTelemetryScrubSensors` (TASK-3820, `tests/test_remote_telemetry_short_sensor_number_3820.py`) |
| E-mail addresses | `diagScrubEmail` (cases E) |
| Passwords, tokens, keys, MQTT credentials | `diagNameIsSecret` word list (pass, key, token, secret, user, mac, url, psk, auth, sensorarea) in settings and bodies (cases S, B) |
| Free-text setting values | `diagRedactSetting`: only plain numbers and booleans pass (cases S14-S17, P) |
| A precise location | lat and lon rounded to 0.1 degree in settings, MQTT values, bodies (cases S8-S12, M, B5, B6) |
| Port 25238 bridge traffic and telnet key presses | the two events are never written (`tests/test_remote_telemetry_privacy_wiring.py` checks 5 and 7) |

## 4. What the approved consent text says that is no longer true, and what it must not promise

otgw-docs checks the approved text against this list (coordinator decision 2026-11-27: any change beyond this waits for Robert).

1. "Not removed today ... the local IP address of the gateway (sent when it connects to Wi-Fi)": no longer true, the IP is not sent.
2. "... the serial numbers of connected temperature sensors": no longer true, the 1-wire ROM address is not sent.
3. "... the MQTT broker name ... and NTP server name when they appear in diagnostic lines": now masked when the name ends in a
   known top-level domain or local suffix (for example `pool.ntp.org`, `homeassistant.local`, `mqtt.example.com`). A host name
   with another ending is not masked. Say "can appear" as today, or "mostly masked".
4. "MQTT user name" and "topic names" are unchanged: a user name inside a debug line is not recognised by the scrub; the
   topic text is sent (with the MAC and host name masked).
5. The text says what is sent includes "MQTT and REST traffic": port 25238 bridge traffic and telnet key presses are NOT
   sent. The text does not promise more than that, no change needed.
6. The weather location leaves rounded to 0.1 degree: already in the text (changes from draft 1, point 1); now true on every
   path, also in MQTT values and bodies.

## 5. Open items for the review

- A recorded sample from the real encoder with the zero-hit check of ADR-302 Verification (IPv4, MAC in any form, SSID, host
  name, e-mail) and a leaking mutant: today the pieces are tested one by one (the real `localRecording.h` harness, the
  wiring checks); the sample-level test is `tests/test_remote_telemetry_privacy_sample.py` (see F5 below).
- EV_DATE and EV_S0 are not written in the first beta (decided by the coordinator on the architect's advice). A later text v2
  that names them needs Robert's yes.
- F1 (architect review) is fixed in the follow-up commit: the MQTT broker, user, topic prefix (when it is not the factory "OTGW"), unique id
  and NTP server are cached at run time and masked like the SSID (`diagScrubAll` word list); the weather status dump and the weather fetch
  line no longer print the exact coordinates into the debug text (found by the sample test below).
- F2 (architect review) is fixed in the same commit: EV_FW sends the extension only.
- Nothing recorded before the Yes is uploaded (M6, TASK-3185; Robert 2026-12-04, DM reply 1578184127818113025 to question 1578183985706827847: option A, "opname van vóór de toestemming wordt weggegooid"): `remoteTelemetryStart()` calls `remoteTelemetryDropCaptured()` (the open record and the send queue) before the first record of the consent, the same as `remoteTelemetryStop()` does on a switch-off. The consent text needs no change: it promises collection from the Yes onwards, and nothing from before it leaves the gateway. Guarded by `tests/test_remote_telemetry_start_drops.py` (wiring, red on the old Start).
- F5 (architect review) is `tests/test_remote_telemetry_privacy_sample.py`: the sample test on a real encoder record (MAC bare hex and with ':', IPv4, SSID, host name, MQTT user,
  e-mail pattern, unique_id topic, lat/lon, zero hits, 7 leaking mutants red) is required by ADR-302 Verification. It exists now; the
  privacy AC of TASK-3135 closes after the review. It calls the shared pipeline functions, not the platform-bound Ev functions.
- A user name or a host name with an unknown ending inside a debug line is not recognised.
- Commands sent to the boiler are recorded from every source except port 25238 (the Classic bridge): the event `EV_BRIDGE_IN` is never written, and the bridge text never reaches `EV_PIC_CMD` or the queue lines (Classic: the bytes go to `enqueuePICTx()` only; OT-Direct: the line carries the bridge flag; `tests/test_bridge_line_never_queued_3194.py`, TASK-3194, architect verdict 2026-12-03 23:03). What does appear after a bridge settings command (GW=, SB=, VR=, TS=, IT=, OH=, GA/GB=, LA-LF=) is the firmware's own derived `PR=<letter>` read-back cycle, and the answers: they show which command was given and mostly its value (`SB: 15.00`). On OT-Direct the answers to RM=, RS= and DP= also repeat typed text, at most 43 characters, in public builds since 2.0.0-beta.522: a bug, repaired under TASK-3210 in beta.729 (note in TASK-3280.2). On OT-Direct some debug lines about a bridge command stay recorded on purpose, with letters and numbers of the command: they are the second table of ADR-367 ("What is still recorded on OT-Direct", accepted by Robert on 2026-12-23), mostly the same as the answer shows, plus commands that were refused or dropped. The mutes on OT-Direct are tested on the computer, not on a unit (TASK-3393). The response direction stays as ADR-326 says.
- IPv6 addresses (a token of hex and ':' with "::" or 8 groups) are masked like IPv4 since beta.508 (flip review M1, Robert 2026-12-02); `tests/test_remote_telemetry_scrub_vectors.py` has the vectors and the false positives (times, versions, C++ scopes). The consent text (`dlg_masked`, `dlg_kept` in v2.js) is pinned to the scrub by `tests/test_remote_telemetry_consent_scrub_drift.py`.
- ADR-302 point 3 says the telemetry ID is "derived from the MAC by a fixed one-way function"; it is SHA-256 of the MAC and a
  random 16-byte salt in NVS (TASK-3010 option B). Clearing NVS or the new reset action gives a new ID; deletion of old data then
  needs the old ID (otgw-architect, 2026-11-27).
- Nothing in this list was checked on a unit or on the server.

Known limit (TASK-3793): 12 digits without a letter have no checksum, so the address of a BLE sensor that is no longer in the settings stays readable when it is written without separators; with colons it is always masked. A 16 digit number that is not a sensor is masked when it starts with a 1-wire family code (10, 22, 28, 42) and has the right last two digits by chance, about 1 in 256 of the numbers that start that way.

Known limit (legacy topic format): with this setting on (it is off by default) the gateway writes the address of a wired sensor in a short form of 8 or 9 characters. The filter removes the short form of the sensors that were found at the last search (TASK-3820). The short form of a sensor that is no longer connected, or that the sensor simulation (a debug switch) replaced, stays readable, for example in a label that was saved earlier; it is too short to tell from a counter.

Known limit (name of a Bluetooth sensor): the settings SATblelabel0 to 7 hold a name that the user types. A name of only digits is sent, like every plain number.

Known limit (R4): a known word shorter than 3 characters is not masked (`diagScrubWord`), so an MQTT user name of 1 or 2 characters stays readable in debug text and MQTT payloads.
