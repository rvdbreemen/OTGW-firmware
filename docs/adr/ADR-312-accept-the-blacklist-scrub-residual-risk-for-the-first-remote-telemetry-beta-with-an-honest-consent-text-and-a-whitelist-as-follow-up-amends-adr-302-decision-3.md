---
id: "ADR-312"
title: "Accept the blacklist-scrub residual risk for the first remote telemetry beta, with an honest consent text and a whitelist as follow-up (amends ADR-302 decision 3)"
status: "Accepted"
date: "2026-12-03"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-326"
  - "ADR-367"
  - "ADR-385"
topics:
  - "remote telemetry"
  - "privacy"
  - "scrub"
  - "consent text"
  - "debug text"
aliases:
  - "M9"
  - "blacklist scrub residual risk"
  - "telemetry whitelist follow-up"
components:
  - "diagScrubAll"
  - "telemetry consent text"
symbols:
  - "diagScrubAll"
  - "diagScrubWord"
  - "CONSENT_VER_CURRENT"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-312 Accept the blacklist-scrub residual risk for the first remote telemetry beta, with an honest consent text and a whitelist as follow-up (amends ADR-302 decision 3)

## Status

Accepted, 2026-12-03. Guideline-level per ADR-080: the gate is a drift test between the consent text and the scrub code (see Verification), not a ban on a code pattern.

## Status History

```yaml
status_history:
  - date: 2026-12-02
    status: Proposed
    changed_by: otgw-poc-dev (agent)
    reason: Robert decided 2026-12-02 (relayed by the coordinator, 12:23) to accept the M9 residual risk for the first beta with the honest text; draft from OTGW-field-data/_comms/telemetry_M9_proposed_adr_note_2026-12-02.md
    changed_via: adr-kit
  - date: 2026-12-02
    status: Proposed
    changed_by: otgw-poc-dev (agent)
    reason: Second residual rewritten after reading the flip tip 4bf290c67 (Robert chose option C, relayed by the coordinator 22:02; second reader otgw-architect confirmed the four read points, added the ring-full line). Still Proposed, Robert accepts.
    changed_via: adr-kit
  - date: 2026-12-03
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive 2026-12-03 23:35, in the otgw-architect session: 'Accepteren'"
    changed_via: adr-kit lifecycle
```

## Context

Terms: OTGW (OpenTherm Gateway), OTD (OT-Direct, the gateway talking OpenTherm without a PIC), PIC (the PIC
microcontroller of the classic gateway), SAT (Smart Autotune Thermostat), MQTT (Message Queuing Telemetry Transport),
NVS (non-volatile storage), NTP (Network Time Protocol), MAC (media access control address), USB (Universal Serial Bus),
POST (the HTTP POST method).

ADR-302 decision 3 lists what remote telemetry never collects: IP addresses, MAC addresses, the Wi-Fi name, host names, e-mail addresses, passwords and keys, free-text setting values and a precise location. The numeric streams (OpenTherm frames, SAT state) carry none of these. The debug text stream and the text of MQTT and REST traffic do carry free text, and the firmware masks it with a blacklist: a set of scrub functions that remove what they know.

`diagScrubAll` (`src/OTGW-firmware/localRecording.h:412`) removes IPv4 addresses and MAC/BSSID (`diagScrubAddrs`), IPv6 addresses (`diagScrubIPv6`, since beta.508, `localRecording.h:161`), e-mail addresses, host names with a known ending, bare hex such as sensor serial numbers, and a list of words the unit knows at run time (`diagScrubWord`, `localRecording.h:191`): the Wi-Fi name, the unit's own MAC and host name, the MQTT broker, user name, topic prefix and unique id, the NTP server, the Home Assistant discovery prefix and the SAT preset topic.

A blacklist masks only what it knows. The flip review of 2026-12-02 (finding M9) and `docs/telemetry/field-list.md:99,106` name the gaps that remain:

- a host name with an unknown ending (not a known top-level domain or local suffix) stays readable;
- a known word shorter than 3 characters is not masked (`diagScrubWord` leaves it alone, `localRecording.h:411`), so an MQTT user name of one or two characters stays readable in debug text and in MQTT payload text;
- any free text that the unit does not know at run time.

A 2-character whole-token mask was tried and reverted because it broke `test/host/test_local_recording_redaction.py` case W2.

The choice is to close the gaps before the beta releases (a whitelist: only known format strings and argument types leave the unit) or to accept them for the beta releases (until the first stable 2.x). The beta releases are opt-in, off by default, a No is final (ADR-299), with 30-day retention and deletion on request (ADR-302).

## Decision

Accepting this ADR amends ADR-302 decision 3 ("never collected") for two cases, host names with an unknown ending and MQTT user names of one or two characters, and ADR-302 decision 8 (bridge traffic is not recorded) for three cases, the OT-Direct echo line of a port 25238 command, the OT-Direct ring-full line and the answers to bridge commands (second accepted residual below). Both are accepted for beta releases only: the decision is valid for beta releases only; the whitelist follow-up task must be Done before the first stable 2.x release (`/release-2x`), and this ADR is revisited at that point.

For the beta releases the residual risk of the blacklist scrub is accepted, on four conditions:

1. The consent text states the gaps in plain words. The approved text (`dlg_kept` in `src/OTGW-firmware/data/v2.js`) says that "a host name with an unusual ending or a one- or two-letter MQTT user name can still appear in a diagnostic line". `tests/test_remote_telemetry_consent_scrub_drift.py` ties every claim in `dlg_masked` to the scrub code and fails when a claimed scrub is dropped or a scrub is added without telling the user.
2. The text never promises more than the code masks. `CONSENT_VER_CURRENT` (`RemoteTelemetryPolicy.h:275`) is not raised for the IPv6 change, because the text now promises more removal, not less. Consent version 1 is not frozen until the first public beta ships (no Yes outside the bench); after that every text change raises the version.
   A Yes stored before the first public beta ships is a bench-only consent. The text of consent version 1 is final when the first public beta ships; after that every text change raises the version. The NVS keys `optin`, `consent_ver` and `consent_at` survive `flash_otgw.sh --migrate` and a plain USB flash without erase by design (ADR-299 Must Not: the opt-in lives in NVS, not in settings.ini; the migrate writes around NVS), so a bench unit that said Yes on 2026-11-27 comes up on with `consent_ver` 1 (seen on .63 after the USB `--migrate` to beta.516, 2026-12-02). No migrate or restore path enables telemetry on a unit that never said Yes: the only writer of `optin` is `remoteTelemetryApplyOptIn()`, reached from POST `remotetelemetry` with the current `consentVersion` (`restAPI.ino:4757-4770`).
3. A whitelist for the debug text stream (only known format strings and argument types leave the unit; free text never) is a follow-up task that must be done before the first stable 2.x release, and so before any rollout wider than the beta releases.
4. Every Yes path shows the current text first: the wizard step, the question chip and, since TASK-3192 (S3), the Settings switch (`showRtelConsent`, `tests/test_remote_telemetry_settings_switch_consent.py`).

### Second accepted residual: bridge-origin commands (ADR-302 decision 8)

ADR-302 decision 8 says bridge traffic (port 25238) is not recorded. The event `EV_BRIDGE_IN` is never written (`remoteTelemetryEvBridge()` is a no-op). The state below was read in the source of the flip tip `4bf290c67` on 2026-12-02 and checked with host tests; nothing was run on a unit. Points 1 and 2 stay "read, not run" until the bench decode named in Verification has been done. An earlier text of this ADR named the Classic bridge command and the ring gap as residuals; the source shows they are closed, and that text is replaced.

1. **OT-Direct, closed (read).** The "OTDirect bridge: Sending" line and the "OTD: cmd" line are muted for a bridge line (`dd78ec58b`, `OTDirect.ino` `handleOTDirectBridgeStream()` and `handleOTDirectCommand()`), `EV_OTD_CMD` is skipped for it, and a bridge line that waits in `otdCmdTextRing` keeps its origin flag until the drain (`c201a5e87`, `tests/test_otd_ring_bridge_flag_3135.py`, which runs the real ring: 3 of 3 OK on the flip tip).
2. **Classic, closed (read).** The "Net2Ser: Sending to OTGW" lines are muted (TASK-3135, `OTGW-Core.ino:6973-6978`, `tests/test_bridge_debug_not_recorded_3135.py`: 10 of 10 OK on the flip tip). The bridge bytes go to the PIC through `enqueuePICTx()` (`OTGW-Core.ino:6898`, `:6911`, `:6943`), not through `sendPICSerial()`, and `sendPICSerial()` is the only writer of `EV_PIC_CMD` (`OTGW-Core.ino:4630`). A Classic bridge command is therefore not recorded as a command event.
3. **Open, accepted for the beta releases: the OT-Direct echo line.** `otDirectBridgeEvent()` prints "> PR=A" with `Debug(ot_log_buffer)` (`OTDirect.ino:1024`) and is not muted, so the text of a bridge command reaches the recorder once, scrubbed like any text. It has one caller, the bridge stream. The fix is a mute around that one call.
4. **Open, accepted for the beta releases: the ring-full line (OT-Direct).** When `otdCmdTextRing` is full (8 slots), `sendPICSerial()` prints the command text, "sendPICSerial: OT-Direct command [..] dropped, text ring full" (`OTGW-Core.ino:4572`, `OTDebugTf`, recorder bit `DBGREC_OTMSG`, default mask `REMOTE_ALL`, `RemoteTelemetryDevice.h:998`). A bridge command reaches it only when the ring is full (rare), and a REST or SAT command reaches the same line. The fix mutes it for a bridge line only (`if (otdBridgeLine)`), so a REST or SAT command that finds the ring full stays visible. Points 3 and 4 are one small patch, about 12 lines in two files, with a source test that is red on the flip tip for both lines and green with the patch (`tests/test_remote_telemetry_bridge_text_not_recorded.py`); it ships in the next beta (task: see References). It was not compiled (the variable `otdBridgeLine` lives in `OTDirect.ino`, `OTGW-Core.ino` uses it; the build of the follow-up lane shows whether that is visible there).
5. **Open, accepted for the beta releases: the response direction, both boards.** ADR-302 decision 8 says "in either direction", so this point is a deviation from it, named here, not something the decision allows. The boiler's answer to a bridge command is recorded like any answer: `EV_RESPONSE` (`OTGW-Core.ino:6633`) and the debug line `Debugln(buf)` (`:6639`). The unit cannot tell it from an answer to another source, so it is not muted. The mute is one slot per task, not a counter (`RemoteTelemetryDevice.h:302-305`), and `checkCommandResponse()` clears it (`OTGW-Core.ino:4317`, `:4325`); a wider mute scope around the command would therefore end early and hide other commands that run in it. The answers carry values (setpoints, ids, hex), not typed text (command table of `handleOTDirectCommand()`, read 2026-12-02; not proven for every body).

The terms are those of the first residual: valid for the beta releases only; the follow-up task (mute the echo, decide the response direction, bench decode of a port 25238 command on one OT-Direct and one Classic unit) must be Done before the first stable 2.x release. The consent text is unchanged: it already says that commands sent to the boiler are collected, also those typed into the network serial port.

## Decision Contract

### Must

- Keep `dlg_masked` and `dlg_kept` true to the scrub code; a change to one changes the other in the same commit.
- Create the whitelist follow-up task and finish it before a rollout wider than the beta releases (until the first stable 2.x).
- Keep the beta releases opt-in, off by default, a No final, 30-day retention, deletion on request.

### Must Not

- Promise in the consent text a masking that `diagScrubAll` does not do.
- Widen the rollout beyond the beta releases (until the first stable 2.x) while the whitelist is not done.

### Exceptions

- None.

### Verification

- `python tests/test_remote_telemetry_consent_scrub_drift.py`: four tests, including a mutant that drops `diagScrubIPv6` and must report exactly the claim "IPv6" as lost.
- `python tests/test_remote_telemetry_scrub_vectors.py` for the masked vectors and the false positives.
- `docs/telemetry/field-list.md` lists the known gaps (lines 99 and 106).
- On the flip tip: `python tests/test_bridge_debug_not_recorded_3135.py` (10 OK), `python tests/test_otd_ring_bridge_flag_3135.py` (3 OK), `python tests/test_otd_loop_task_commands.py` (8 OK); they pin points 1 and 2 of the second residual in the source (not a bench proof).
- In the follow-up patch (not in the flip): `python tests/test_remote_telemetry_bridge_text_not_recorded.py`, a source check, red on the flip tip for the echo line and the ring-full line, green with the patch, with mutants; it does not see what a callee does to the one-slot mute.
- Bench decode (follow-up, bench-tester, one OT-Direct and one Classic unit; not yet run): with the stream on, type a port 25238 command, download the recording and decode it. Expect no "Sending", "OTD: cmd", "Net2Ser" or "> " line with the command text, no `EV_PIC_CMD` and no `EV_OTD_CMD` for it, and the answer line present (point 5). A REST command sent at the same time must still be recorded. This run turns points 1 and 2 from "read" into "run".
- Bench check (follow-up, for the bench-tester on .76; not yet run): read the unit's NVS `telemetry` keys first (does it hold a Yes?), then on a unit with no stored Yes (or with the `telemetry` namespace erased) run the USB `--migrate`; expect `optin` 2 (never asked), `consent_ver` 0, no upload, and `askNow` true (the dialog opens). A unit that already holds a Yes only proves the survival half, not this one.

## Alternatives Considered

- **A. Whitelist before the beta releases.** Rejected for the beta releases (until the first stable 2.x): it changes how every debug and MQTT text is recorded, touches many call sites, and is not measured against the flash budget. It would delay the first real field data. It stays as the follow-up before wider rollout.
- **B. Drop the debug text stream from the beta releases.** Rejected: the debug text is what makes a field recording useful for diagnosis, and the opt-in dialog already tells the user what is sent.
- **C. Mask the configured user name as a whole word at any length.** This is the cheap alternative: one change in `diagScrubWord`, no whitelist. Rejected for the beta: masking a 2-character name wipes ordinary words (W2 "on air on", `test/host/test_local_recording_redaction.cpp:99-101`), so the price is false positives on short names; a 2-character whole-token mask was tried and reverted for that reason. It stays an option if Robert prefers it over accepting the 1-2 character gap.
- **D. Do nothing and say nothing.** Rejected: it breaks the honesty of the consent text and ADR-302 decision 3 without a record.

## Consequences

**Positive:**

- The beta releases can ship with a promise that matches the code, and a test keeps it that way.
- The remaining risk is stated to the user in the dialog, so a Yes is an informed one.

**Negative:**

- A host name with an unusual ending, or a 1-2 character name, can reach the collection point in debug text and in MQTT payload text. Mitigation: deletion on request and the 30-day retention (ADR-302), not prevention.
- The whitelist is not measured: its cost in flash and in call-site changes is unknown until it is tried.

## Open Questions

None open for the beta releases (until the first stable 2.x). The cost and feasibility of the whitelist are the content of the follow-up task.

## Related Decisions

- **ADR-302** (remote telemetry in the normal build): amends decision 3 for the beta releases; decision 1 (consent version) is unchanged; decision 8 (bridge traffic not recorded) is amended for the OT-Direct echo line, the ring-full line and the answers to bridge commands (second accepted residual).
- **ADR-299** (opt-in, off by default, a No is final): the beta releases stay inside it.
- **ADR-309** (English consent text for the beta releases): the text this ADR relies on is the English text.

## References

- Flip review `OTGW-field-data/_comms/telemetry_flip_review_2026-12-02.md`, finding M9.
- `docs/telemetry/field-list.md` lines 99 and 106; `src/OTGW-firmware/localRecording.h:161,191,411-415`; `src/OTGW-firmware/data/v2.js` (keys `dlg_kept`, `dlg_masked`, `dlg_choice`).
- `tests/test_remote_telemetry_consent_scrub_drift.py`, `tests/test_remote_telemetry_scrub_vectors.py`, `test/host/test_local_recording_redaction.py` (case W2).
- Follow-up task for the second residual (mute the echo and the ring-full line, decide the response direction, bench decode): TASK-3210. Ready patch, source plus test: `OTGW-field-data/_comms/telemetry_bridge_text_mute_patch_4bf290c67_2026-12-02.patch`, sha256 `d035103f1dacc98a492c30146a55c6fb1c6ae24b2119bb90e33ba04185100afa`, made against the flip tip `4bf290c67`.
- Source read for the second residual (all at `4bf290c67`): `OTDirect.ino:1016-1027`, `:1079-1144`, `:3855-3906`, `:4013-4030`; `OTGW-Core.ino:4562-4580`, `:4617-4632`, `:6633-6639`, `:6885-6978`; commits `dd78ec58b`, `c201a5e87`; tests `tests/test_bridge_debug_not_recorded_3135.py`, `tests/test_otd_ring_bridge_flag_3135.py`.
- Draft this ADR was made from: `OTGW-field-data/_comms/telemetry_M9_proposed_adr_note_2026-12-02.md`.
- Decision by Robert, 2026-12-02, relayed by the coordinator (message 12:23); not verified by me against his own words.
