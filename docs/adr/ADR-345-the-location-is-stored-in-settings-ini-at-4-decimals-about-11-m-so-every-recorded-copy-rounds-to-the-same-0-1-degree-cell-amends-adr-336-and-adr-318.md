---
id: "ADR-345"
title: "The location is stored in settings.ini at 4 decimals, about 11 m, so every recorded copy rounds to the same 0.1-degree cell (amends ADR-336 and ADR-318)"
status: "Proposed"
date: "2026-12-12"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
format: "canonical"
topics:
  - "location"
  - "settings-storage"
  - "remote-telemetry"
  - "privacy"
aliases:
  - "4 decimals"
  - "locationlat precision"
  - "settings.ini location decimals"
  - "one 0.1-degree cell"
components:
  - "Location precision in settings.ini"
symbols:
  - "writeJsonFloatKV"
  - "diagRoundLocationText"
  - "diagLocationTenth"
  - "remoteTelemetrySettingsSnapshot"
context_scope: "selective"
---

<!-- markdownlint-disable MD025 -->

# ADR-345 The location is stored in settings.ini at 4 decimals, about 11 m, so every recorded copy rounds to the same 0.1-degree cell (amends ADR-336 and ADR-318)

## Status

Proposed, 2026-12-12. Guideline-level per ADR-080: checked by the host tests named under Verification, not wired into evaluate.py. Amends ADR-336 Decision 1 (2 decimals for `locationlat`/`locationlon`) and ADR-318 Decision 5 with its Must line "Store only the chosen coordinates (2 decimals)". Decision maker: the coordinator, 2026-12-12, after the architect's second read of TASK-3423; Robert accepts or rejects (morning items, 2026-12-12).

## Status History

```yaml
status_history:
  - date: 2026-12-12
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
```

## Context

The gateway keeps the location as a float32 in RAM (random-access memory) and as text in `settings.ini`. Remote telemetry
must never carry it finer than 0.1 degree (ADR-302:123, ADR-318 Decision 7, ADR-337). Four recorded outputs carry it, each
rounded to 0.1 degree by the recorder:

1. the EV_SETTING item of a change, from the text the writer posted (`settingStuff.ino:1612` at lane/poc-locleak 85d495b30);
2. the settings snapshot at session start and at midnight, from the text in `settings.ini`
   (`RemoteTelemetryDevice.h:1611-1625`, `diagRedactSetting` at `:765`);
3. EV_MQTT_PUB of `sat/weather_lat|lon`, from the float printed with 4 decimals (`SATcontrol.ino:5897-5898`);
4. debug lines, from the float through `diagLocationTenth` (`SATweather.ino:339`, `:397`).

Two records that fall in different 0.1-degree cells tell together where the boundary lies, so they pin the location
much finer than 0.1 degree. The architect's second read of TASK-3423 (2026-12-12) found two such cases at 85d495b30:

- `settings.ini` held `SATweatherlat|lon` at 5 decimals (`settingStuff.ino:445-446`). For a longitude of 128.15 or more
  (positive or negative) a UI value such as 146.15 is the float32 146.149994 and was written "146.14999". The snapshot
  rounded that to 146.1 while every other record said 146.2: the pair shows the saved value is exactly 146.15, about
  1 km instead of 11 km, every day. 208 of the 54,002 values the UI can save (2 decimals) did this.
- A writer that posts more than 4 decimals (the MQTT command `sat/weather_lat|lon`, `MQTTstuff.ino:662-674`, or REST):
  "44.149979" gave 44.1 on the text paths and 44.2 on the float paths, a band of about 6 m. 113 of 200,000 random
  6-decimal inputs.

Fix (a) of TASK-3423 (commit 676f0f544, lane/poc-locleak) makes every text path round through the float32 as well
(`diagRoundLocationText`: grammar check, `strtof`, "%.4f", `diagRoundTenth`). After it, the file text is the last
source of disagreement: a 5-decimal text is a second rounding of the float, and a 2-decimal text is a coarser one.

The Accepted text and the code did not agree before this ADR. ADR-336 Decision 1 names 2 decimals for `locationlat` and
`locationlon` "as in ADR-318 Decision 5", and ADR-318's Must says "Store only the chosen coordinates (2 decimals)". The
web UI does round to 2 decimals (ADR-318 Decision 5, ADR-327), but the firmware stored what it received (ADR-318
Context, `:88`) and wrote 5 decimals to the file. A value from REST or MQTT was therefore kept to about 1 m.

The location step is 0.0001 degree at 4 decimals: about 11 m of latitude. The float32 spacing for any value up to 180
in magnitude is at most 2^-16 = 1.53e-5, so half a spacing (7.6e-6) is below half a 4-decimal step (5e-5): the
4-decimal text of a float32 reads back as a float32 whose 4-decimal text is the same text.

## Decision

`settings.ini` stores the location at 4 decimals on all four keys (`locationlat`, `locationlon` and the 2.0.x dual-write
keys `SATweatherlat`, `SATweatherlon`), so the file text reproduces the float32 in RAM at the precision every recorded
path rounds from, and every recorded copy of a location falls in the same 0.1-degree cell.

1. **Writer.** `writeJsonFloatKV(..., 4)` on the four lines (`settingStuff.ino:450-453` at lane/task-3341 6f68d7ba5,
   coordinator 2026-12-12). The reader is unchanged: it accepts any number of decimals, so a file written with 2 or 5
   decimals still loads; the next save writes 4.
2. **What the gateway keeps.** A location set in the web UI is 2 decimals (ADR-318 Decision 5 and ADR-327 stay for the
   web UI); its 4-decimal text ("52.0500") holds nothing more. A location from REST or MQTT is kept to 4 decimals, about
   11 m, on the gateway only. This replaces the "2 decimals" of ADR-336 Decision 1 and of ADR-318's Must line for the
   firmware; before this ADR the firmware kept 5 decimals.
3. **What leaves the gateway is unchanged.** Remote telemetry gets 0.1 degree (ADR-302, ADR-318 Decision 7, ADR-337);
   the MQTT state topics keep 4 decimals (`SATcontrol.ino:5897-5898`); REST GET returns the stored value.
4. **RAM is not rounded on write.** The float32 of what the writer sent stays in RAM until the next boot; after a boot
   it is the float32 of the 4-decimal text, which differs by less than 5e-5 degree (about 6 m) and falls in the same
   0.1-degree cell.

## Decision Contract

### Must

- Write `locationlat`, `locationlon`, `SATweatherlat` and `SATweatherlon` with 4 decimals.
- Keep reading a location text with any number of decimals.
- Round every recorded copy of the location through the float32 (`diagRoundLocationText` and `diagLocationTenth`).

### Must Not

- Write a location key with more than 4 decimals, or with fewer, while RAM keeps the writer's float32.
- Send a location finer than 0.1 degree into the remote telemetry stream (unchanged, ADR-318).

### Exceptions

- None.

### Verification

- Host test, `tests/remote_telemetry_location_leak.cpp` (P4B_ rows, commit 676f0f544): the real `diagRedactSetting`,
  `diagRoundLocationPad` and `diagLocationTenth` side by side over the whole UI grid and 200,000 six-decimal inputs; its
  file-text row moves from "5-decimal text, 50 or fewer disagreements" to "4-decimal text, 0" when the writer change lands.
- Host test on the writer, `tests/test_location_setting_3341.py` (commit 6f68d7ba5): the four lines carry 4 decimals.
- Emulation (architect, 2026-12-12, synthetic values, Python, not the firmware itself):
  `OTGW-architect-evidence/2026-12-12/p4-sim/file_precision_options.py`, output `file-precision-output.txt` (rc 0).
  With fix (a) in place, disagreeing records over 200,000 random 6-decimal inputs: 5 decimals 4, 2 decimals 9,868
  (4.93 %), round every write to 2 decimals 9,868, 4 decimals 0. Over all 54,002 UI values: 0 in every variant.
- Bench, not yet run: `settings.ini` read back from a unit after a save shows the four keys at 4 decimals. The
  writer's own rounding (`dtostrf` of the pinned core) is checked only there.

## Alternatives Considered

- **A. Keep 5 decimals.** With fix (a) in place the UI values agree (0 of 54,002), but 4 of 200,000 six-decimal inputs
  still disagree, each pinning the location to metres, and the gateway keeps about 1 m. Rejected: a residual leak and
  more precision kept than any user of the location needs (the weather model's grid and the sun elevation do not change
  at 11 m).
- **B. Round every write to 2 decimals (RAM and file), as ADR-336 Decision 1 and ADR-318's Must read literally.** The
  gateway would keep about 1.1 km for every writer. Rejected as built today: EV_SETTING records the text the writer
  posted, so a 6-decimal value and its 2-decimal stored value fall in different cells for 4.93 % of inputs (the same
  emulation). It becomes consistent only if EV_SETTING and the two echo lines (`settingStuff.ino:984`,
  `restAPI.ino:5013`, at 85d495b30) record the stored value instead of the posted text for the location keys, plus a rounding step
  in the location setter and a one-time move of up to 0.005 degree (about 550 m) for a stored 5-decimal value. That is
  a larger change for a gain on the gateway only: what leaves it is 0.1 degree either way. Open Question 1 puts this
  trade-off to Robert.
- **C. Write 2 decimals to the file only, RAM unchanged.** The file is then a coarser rounding of the float: 4.93 % of
  6-decimal inputs disagree, and the RAM value moves up to 0.005 degree at the next boot. Rejected.
- **D. Write round-trip precision (for example `%.9g`), so `strtof` gives back the exact float32.** Also 0 disagreements
  with fix (a), but it keeps the full float32 (better than 1 m) from REST and MQTT writers, further from ADR-318's
  2 decimals than today, and needs a writer other than `dtostrf(v, 1, n)`. Rejected: 4 decimals already gives exact
  agreement for every value up to 180, with less kept.

## Consequences

**Positive:**

- Every recorded copy of a location lies in one 0.1-degree cell: 0 disagreements in the emulation for UI values and for
  6-decimal inputs, so ADR-318's "never finer than 0.1 degree" holds for pairs of records too, not only per record.
- The gateway keeps less than before: 11 m instead of about 1 m for a location from REST or MQTT.
- One line per key; no change to the reader, the wire names (ADR-336 Decision 3) or the telemetry rounding.

**Negative:**

- The gateway keeps more than the 2 decimals that ADR-318 and ADR-336 name, for a location that a REST or MQTT client
  sent with more decimals. Mitigation: it never leaves the gateway finer than the MQTT state topic already carries
  (4 decimals, to the user's own broker), and Open Question 1 asks Robert.
- An existing file keeps its 5-decimal text until the next save, so the residual of Alternative A (4 in 200,000) stays
  on a unit until then. Mitigation: any settings save rewrites the file; the residual needs more than 4 decimals from a
  writer, which the web UI never sends.
- The emulation models the functions in Python; it does not call the firmware. Mitigation: the P4B_ host rows run the
  real recorder functions, and the bench step reads the real file.

## Open Questions

- [ ] Robert: keep up to 4 decimals on the gateway for a location from REST or MQTT (this Decision), or round every write
  to 2 decimals and record the stored value instead of the posted text in EV_SETTING and the echo lines
  (Alternative B: about 1.1 km kept, more code, the same 0.1 degree leaves the gateway)?

## Related Decisions

- ADR-336: amended. Decision 1's "2 decimals" for `locationlat`/`locationlon` becomes 4 decimals in `settings.ini`;
  Decisions 2 to 7 are unchanged.
- ADR-318: amended. Decision 5 and its Must line "Store only the chosen coordinates (2 decimals)" stay for what the web
  UI sends; the gateway keeps at most 4 decimals of what any writer sends. Decision 7 (0.1 degree in telemetry) is
  unchanged.
- ADR-327: unchanged; browser geolocation still rounds to 2 decimals.
- ADR-337: unchanged; the device record keeps 0.1 degree.
- ADR-302: unchanged; line 123 ("A precise location") is what this ADR protects.
- ADR-346: the location opt-out rule decided the same night, recorded on its own.

## References

- TASK-3423 (recorder rounding; fix (a) commit 676f0f544 on lane/poc-locleak), TASK-3341 (writer commit 6f68d7ba5 on
  lane/task-3341). Both local at the time of writing, not on origin/dev.
- `OTGW-architect-evidence/2026-12-12/task3423-second-read-verdict.md` (findings A and B, addendum on fix (a)).
- `OTGW-architect-evidence/2026-12-12/p4-sim/p4_rounding_emulation.py` and `run-output.txt`;
  `p4-sim/file_precision_options.py` and `file-precision-output.txt`.
- `src/OTGW-firmware/settingStuff.ino:445-446` (85d495b30, 5 decimals), `:450-453` (6f68d7ba5, 4 decimals),
  `:1612` (EV_SETTING); `src/OTGW-firmware/localRecording.h` (`diagRoundLocationText`, 676f0f544);
  `src/OTGW-firmware/RemoteTelemetrySnapshot.h:49-56`; `src/OTGW-firmware/SATcontrol.ino:5897-5898`.
