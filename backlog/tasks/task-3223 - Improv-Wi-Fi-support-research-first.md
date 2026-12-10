---
id: TASK-3223
title: Improv Wi-Fi support (research first)
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-03T16:02:00Z'
updated_date: '2026-12-10T19:31:50Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1227000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tjfs asked on 30 Nov: does the firmware support the Improv Wi-Fi protocol? None today (grep of src/ finds no Improv code). Robert approved the research (DM 16:13, answer A). Research only, no firmware work in beta.522. Question to answer: should 2.x offer Improv over USB serial and/or BLE as a way to provision Wi-Fi next to the config portal?
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Research record in the task notes: Improv over USB serial and over BLE, which library options exist (licence, size, maintenance, release activity per the reuse-open-source rule), and what we would build ourselves
- [ ] #2 Flash and RAM cost in numbers: the image is at 94 percent of the app slot (2368K after TASK-3218); cost on boards with and without PSRAM
- [x] #3 Interplay checked against the safeboot updater (ADR-191) and the Wi-Fi config portal (ADR-211): who owns Wi-Fi provisioning on which boot
- [ ] #4 A go/no-go with the numbers, put to Robert by DM
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Research record, otgw-docs, 2026-12-03 (research only; nothing built, nothing flashed). F = fact checked on a primary source this session, I = inference, N = not checked.

1. What Improv Wi-Fi is
- F: an open standard to give a device Wi-Fi credentials from a browser or phone; spec pages improv-wifi.com/serial and /ble (repo improv-wifi/website, src/pages/serial.md and ble.md). Two transports: Improv over serial and Improv over BLE. Same RPC set: send Wi-Fi settings (0x01), identify/current state (0x02), device info (0x03), scan Wi-Fi networks (0x04), hostname (0x05), device name (0x06).
- F, serial: packet "IMPROV" + version 1 + type + length + data + checksum, sent over a USB/UART port; states stopped, ready, provisioning, provisioned. No authorization step: whoever can talk to the port can set the network. Clients: ESP Web Tools / improv-wifi sdk-serial-js (Web Serial, so desktop Chrome or Edge).
- F, BLE: GATT service 00467768-6228-2272-4663-277478268000 with characteristics state, error, RPC command, RPC result, capabilities; service data 0x4677 in the advertisement (spec 2.0); optional physical authorization (a button) with a suggested 1 minute timeout, and a gadget without authorization starts "authorized". Client: sdk-ble-js (Web Bluetooth, Chrome or Edge, not Firefox or Safari: I, from how Web Bluetooth is generally supported, not checked this session). Home Assistant has an integration "Improv via BLE" (core/homeassistant/components/improv_ble/manifest.json: matches that service UUID and service data 4677, py-improv-ble-client 2.0.1), so a BLE-capable HA host offers provisioning when it sees such a device (F for the manifest, I for the user experience).
- F: nothing in our src/ speaks Improv today (task description; grep found no Improv code).

2. What it needs from our unit, and the Serial rule
- F: on the S3 builds the Arduino console `Serial` is routed to the native USB-Serial-JTAG port (platformio.ini:173-174 OTGW32 target, :271-272 and :302-303 the other two envs; comment at :266-270 says this is done so boot output does not go to UART0 GPIO43/44, which on the Classic socket are the PIC link). The PIC link is the class OTGWSerial, a HardwareSerial on UART0 (src/libraries/OTGWSerial/OTGWSerial.cpp:874-889), constructed in OTGW-firmware.h:85/87. Nothing in src/OTGW-firmware calls Serial.print/read/begin (grep over .ino/.h/.cpp: no hit outside the OpenTherm library examples).
- So the coordinator's premise "serial Improv is probably out because Serial is the PIC link" does not hold for the 2.x S3 images: the rule text (CLAUDE.md AGENT-CORE, .claude/rules/firmware-coding.md:141, debugStuff.h:25-26) is the 1.x ESP8266 wording. I: on dev the rule protects the OTGWSerial/UART0 link, not `Serial`. Needs a decision from otgw-architect before anyone relies on it; I propose the rule text is corrected in a separate docs task.
- N: which physical USB connector each carrier exposes (OTGW32, OTGW Classic with S3 module) and whether the Classic carrier routes the S3 native USB to a connector the user can reach; N: whether Web Serial opening the port toggles DTR/RTS and resets the S3 (esptool style) and so interrupts the Improv conversation; that needs a bench test.
- F: BLE today is NimBLE-Arduino 2.5.1 (platformio.ini:192), observer-only. ADR-185 (Accepted) turns the peripheral and broadcaster roles OFF in include/sdkconfig.h, sets MAX_CONNECTIONS 1, MAX_CCCDS 0 and shrinks the connection pools (ACL 24 to 2, MSYS_1 12 to 6, MSYS_2 24 to 6); measured gain +17.5 KB internal heap and +16-19 KB largest block (ADR-185 header reason line 57). An Improv BLE service is a GATT server that advertises and notifies, so it needs the peripheral role, CCCDs and the connection pools, which reverts part of that gain. ADR-185 itself says the heap low-water mark once fell to 504 bytes under overload (TASK-1162). F for the ADR text, I for "reverts part of it" (nobody measured an Improv build).
- F: ADR-257 (supersedes ADR-222): on a board without PSRAM BLE cannot be switched on. So BLE Improv would not exist on exactly the boards with the least memory. F: ADR-222 is Superseded; the coordinator brief named it, ADR-257 is the live one.
- F (my own doc work, beta.522 notes): the image is 2,279,776 B = 94.0 % of the 2368K slot, 145,056 B free; a unit showed a heap low mark of 15.9 KB (hd_min 15868).

3. Candidate libraries (primary sources: GitHub API and registry API, queried 2026-12-03)
- improv-wifi/sdk-cpp (official). F: Apache-2.0, v1.2.7 released 2026-08-27, last push 2026-11-17, 79 stars, 12 open issues (e.g. #32 Improv 2.4 commands, #24 WPA3 request), no security advisories, no dependencies (library.json "dependencies": {}), frameworks "*". Code is a protocol codec only: parse_improv_data, parse_improv_serial_byte, build_rpc_response, constants and the BLE UUIDs; improv.cpp 5,258 B + improv.h 6,231 B of source. No transport and no Wi-Fi calls, so it does not collide with WiFiManager. Used by ESPHome. On the PlatformIO registry as "Improv" 1.2.7. Uses std::vector/std::string (heap, transient).
- jnthas/Improv-WiFi-Library. F: MIT, last push 2025-12-30, 24 stars, 4 open issues, one GitHub release tag (v0.0.1, 2023-03-30) although library.json and the registry say 0.0.4; no advisories. Serial class (handleSerial(), takes a Stream) plus an optional BLE class on NimBLE-Arduino (README: needs h2zero/NimBLE-Arduino ^2.3.7 and -DIMPROV_WIFI_BLE_ENABLED, claims about 25 KB memory: the library's own number, not measured by us). It calls WiFi.begin/WiFi.scanNetworks itself and waits with delay() (ImprovWiFiLibrary.cpp:186-233); the BLE class calls NimBLEDevice::init and createServer (ImprovWiFiBLE.cpp:32-38) and WiFi.mode/begin (:108-118). Open issue #11 asks for a rewrite to the Arduino 3 BLE API. Fit with us: poor, it owns WiFi connection logic that WiFiManager owns here, and its BLE init would collide with our observer init.
- judge2005/ImprovWiFi 0.2.0 (registry, 2026-11-28; repo MIT, 2 stars, 2 releases): serial only, 11 days old. Not read in detail: N.
- jonnybergdahl JBImprov 1.0.0 (registry, 2026-11-18, serial and BLE): repo not found under that owner name; N (licence, size).
- ESPHome improv_serial / esp32_improv (esphome/components/improv_serial: improv_serial_component.cpp 16,918 B + .h 4,520 B): F: the C++ side of ESPHome is GPLv3 (esphome LICENSE), compatible with our GPLv3 but coupled to the ESPHome component model; a reference to read, not a drop-in. N: its exact behaviour on USB-Serial-JTAG.
- Not Improv, for completeness (I): Espressif's own provisioning manager (wifi_provisioning, SoftAP or BLE with protocomm) solves the same problem with a different, non-browser-standard protocol; N, not evaluated.
- Licence fit: we are GPLv3 (debugStuff.h header); Apache-2.0 and MIT inputs are compatible (I, standard reading; Apache-2.0 into GPLv3 is a one-way compatible).

4. Flash and RAM cost (numbers) 
- Serial Improv with the official codec: F source size 11.5 KB (above). I: compiled code in the order of 2 to 4 KB flash plus our glue of maybe 150 to 250 lines (estimate from similar parsers, not from a build; no build was made, per the order). Against 145,056 B free in the slot this is about 2 to 3 % of the headroom. Heap: no standing allocation needed beyond a line buffer; transient std::vector/std::string per packet (I, under 1 KB).
- BLE Improv: I: GATT server, peripheral role, CCCDs and connection pools: the ADR-185 arithmetic puts the connection pools at about 20.6 KB untrimmed (13.5 KB of it removed by the trims, arithmetic not measured) plus the server and characteristics; the library README says about 25 KB. Flash cost N (not measured). With PSRAM the large buffers may go to PSRAM, but NimBLE host pools are internal RAM (ADR-185). Without PSRAM: not allowed (ADR-257).
- N: no build of any variant was made, so all flash and RAM numbers for Improv itself are inference.

5. Who owns Wi-Fi provisioning on which boot (AC3)
- F: safeboot updater (safeboot/src/main.cpp:5-12,72-74) never provisions: it joins Wi-Fi with credentials the main firmware stored in NVS namespace "otgw-sb" and serves the upload page. Improv does not belong there (it must stay small and fixed).
- F: main firmware startWiFi() (networkStuff.ino:293-460) uses WiFiManager 2.0.17 (platformio.ini:34): connect with stored credentials, else the config portal (open AP named <host>-<MAC>), blocking inside setup() until success or timeout (restart on timeout), plus startAPFallback() for prerelease builds (:436, :505). F ADR-211: after a Wi-Fi supervisor restart the next boot opens neither portal nor AP fallback and retries every 30 s. Ethernet (OTGW32 W5500) needs no Wi-Fi provisioning.
- I: the only window where Improv makes sense is "no stored credentials", which is the portal window of startWiFi(). Serial Improv would have to be polled while WiFiManager blocks (WiFiManager has a non-blocking portal mode with process(), I, N: not verified in 2.0.17 here), or run from its own task; the Improv connect step would have to call the same WiFi/WiFiManager path so the credentials land in the place WiFi.persistent(true) and the safeboot NVS sync read from (N: how safebootSyncNvs() gets the SSID after an Improv connect). Skipped-portal boots (ADR-211) stay as they are.
- Security (I): serial Improv has no authorization, but it needs physical USB access, the same trust as flashing. BLE Improv "authorized by default" would let anyone in radio range set the network of an unprovisioned unit; it needs a physical authorization step, and N: whether every board has a button usable for it.

6. Recommendation (build / adopt / do not)
- Serial Improv: ADOPT the official improv-wifi/sdk-cpp codec (Apache-2.0, no dependencies, maintained, small) and BUILD a thin transport and glue ourselves; do NOT adopt jnthas (owns the Wi-Fi connect and BLE init, conflicts with WiFiManager and ADR-185). Worth doing only after two checks: (a) otgw-architect confirms the Serial rule means OTGWSerial/UART0 on the S3 builds; (b) a bench test shows the USB-Serial-JTAG port opened by Web Serial does not reset the unit. Value: configure Wi-Fi from the desktop browser right after a USB flash, without joining the portal AP; today's portal already works from a phone, so the gain is convenience, not a missing capability. Milestone 2.1.0 as the task says, not 2.0.0: the stable is close and a new input on the boot path is risk without a user complaint (tjfs asked a question; there is no failure report).
- BLE Improv: DO NOT now. It needs the peripheral role, which reverts part of the ADR-185 heap gain on a unit whose heap low mark is 15.9 KB, is impossible without PSRAM (ADR-257), and needs a physical authorization decision. Revisit only if Home Assistant auto-discovery of unprovisioned gateways becomes a stated goal, and then as a new ADR that amends ADR-185 with a measured heap and largest-block cost on a PSRAM board.
- Alternative to put to Robert (I): let flash_otgw pass Wi-Fi credentials during --migrate or first flash; no firmware change, but N: not designed and the tool does not do this today.
- Go/no-go to Robert by DM is the coordinator's step (AC4); this note is the input. Open: AC2 numbers are inference until a prototype is built (needs a firmware task and a build slot, not part of this research).

2026-12-10 backlog audit (otgw-docs, read-only check at origin/dev 8c44a9278): back to To Do. No code exists; research record (AC1, AC3) is done, AC2 numbers and AC4 go/no-go to Robert are open and nobody is working on them. In Progress was wrong.
<!-- SECTION:NOTES:END -->
