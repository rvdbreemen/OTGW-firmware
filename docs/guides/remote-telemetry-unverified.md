# Remote telemetry docs: facts not verified

For [remote-telemetry.md](remote-telemetry.md) and the FAQ. Written for 2.0.0-beta.521, checked against origin/dev at the tag commit. Nothing here was run on a unit by the documentation writer.

1. **No internet address stored on the server: verified by the bench-tester and the architect.** Robert chose option A (DM 2026-12-02 22:31); migration `1764700000_logs_ip_off.js` (on origin/dev, TASK-3216) set `logs.logIP` to false and the 6040 old rows with an IP were purged on 2 December 2026, 23:39 to 23:45. New request-log rows hold no client IP (checked with a test request); refusal and guard rows will hold none. Evidence: `OTGW-field-data/_comms/pocketbase_logip_off_2026-12-03/` (`summary.md`, `purge.md`, `SHA256SUMS`). Closed; I did not open the evidence files myself.
2. **Queue "about 2 hours".** The code comment says about 20 minutes at one record per 11 s under debug load (`RemoteTelemetryDevice.h:261-263`). 128 slots at 60 s per record is about 2 hours by arithmetic only (`RemoteTelemetryDevice.h:225`, `:267`). The real slot count depends on free PSRAM (`:271-280`). No outage measurement states a duration. The guide gives both and labels the 2-hour figure as arithmetic.
3. **Backoff values.** The header comment of `RemoteTelemetryPolicy.h:8-10` says 5 minutes first wait, cap 24 h; the constants say 1 minute, cap 15 minutes capturing and 60 minutes paused (`RemoteTelemetryPolicy.h:25-28`). The guide follows the constants. The stale header comment is for otgw-poc-dev.
4. **Retry wait spread.** Constants and function say 50 to 100 % of the base (`RemoteTelemetryPolicy.h:31-35`); the stale header says 0 to 20 % extra. Guide follows the function.
5. **Deletion within 7 days** is a promise in the dialog text (`src/OTGW-firmware/data/v2.js:137`), not something the server enforces. No procedure document found.
6. **Response-direction residual** (port 25238 bridge). Named in the release notes; the ADR that records the acceptance (ADR-312 item 5) is not on origin/dev. The guide points to the release notes only.
7. **Switch shows on without PSRAM.** From the Known issues of the release notes and the TASK-3214 gap list (otgw-poc-dev, 2026-12-03); not reproduced by me on a unit.
8. **A full erase gives a new ID.** From the code comment `RemoteTelemetryPolicy.h:60-63` and `RemoteTelemetryDevice.h:1969-1982`; not tested on a unit.
9. **nl, de, el dialog texts.** Not read for this guide; completeness is TASK-3211.
10. **Weather and sensor readings.** The event list names weather, BLE, Dallas and S0 capture points (`RemoteTelemetryEvents.h:28-37`), but the S0 and date events are not written in the first beta (`RemoteTelemetryDevice.h:779`, `:890`). I did not trace which of the others are written on every board.
11. **Cloudflare terminating TLS** is documented by the maintainer's acceptance (`tools/remote-telemetry/pocketbase/README.md:33-34`); I did not inspect the tunnel configuration.
12. **Retention job** is read from `retention.pb.js:2-3`; I did not check that it runs on the live server.
13. **Switch off while an upload is in flight.** The dialog says sending stops at once (`src/OTGW-firmware/data/v2.js:137`); the code drops captured data on Off and On (`RemoteTelemetryDevice.h:1698-1706`), but an upload already on the wire was not checked.
14. **Sensor serial numbers removed** (dialog text, `src/OTGW-firmware/data/v2.js:133`): masking of 1-wire addresses is not verified (release notes, Not verified yet), so the FAQ no longer lists it.
