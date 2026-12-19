---
id: "ADR-340"
title: "The 5.1.0 curve advice as built: about 630 B of RAM, a v2 file of closed days written on change, a reset that keeps the coefficient settle, and log and MQTT rules (amends ADR-310 and ADR-331)"
status: "Rejected"
date: "2026-12-16"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-090"
  - "ADR-101"
  - "ADR-310"
  - "ADR-331"
  - "ADR-352"
topics:
  - "sat"
  - "curve-advice"
  - "persistence"
  - "reset"
  - "logging"
aliases:
  - "TASK-3173"
  - "sat_advice7d.json v2"
  - "SATADVS"
  - "advice_reset settle"
components:
  - "SAT 5.1.0 curve advice store and file (SATcontrol.ino)"
symbols:
  - "satA5Save"
  - "satA5Restore"
  - "satA5ApplyReset"
  - "satA5Format"
  - "satA5Parse"
  - "SAT_A5_FILE_BUF"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-340 The 5.1.0 curve advice as built: about 630 B of RAM, a v2 file of closed days written on change, a reset that keeps the coefficient settle, and log and MQTT rules (amends ADR-310 and ADR-331)

## Status

Rejected, 2026-12-16.

User Decision: Robert van den Breemen rejected this ADR on 2026-12-16, interactive in the coordinator's CLI (register entry 674), together with dropping TASK-3173. In short (a paraphrase; the register entry is cited by number and not quoted): he dropped the 7-day advice option in the form of Alex Wijn's implementation and let this ADR lapse, so it is not accepted. Nothing in this ADR is built or in force. The advice that already shipped under ADR-310 (and the advice_reset command of ADR-331) is not decided by this rejection; that is an open question to Robert.

Guideline-level (ADR-080): verified by host tests on the real code of TASK-3173 and by the TASK-3173 bench run; no `evaluate.py` gate. The coordinator decided the four open choices (F1, F3, F5 and F7 of the architect's second read) on 2026-12-11. Acceptance is Robert's. Milestone 2.1.0, with TASK-3173.

## Status History

```yaml
status_history:
  - date: 2026-12-11
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-16
    status: Rejected
    changed_by: Robert van den Breemen
    reason: "Robert, interactive 2026-12-16: dropped the 7-day advice option and let this ADR lapse; not accepted (register entry 674, paraphrased, not quoted)"
    changed_via: adr-kit lifecycle
```

## Context

Terms: SAT (Smart Autotune Thermostat), RAM (random-access memory), DRAM (the static data RAM of a build), MQTT (Message Queuing Telemetry Transport), REST (the device's web API over HTTP), API (application programming interface), HTTP (Hypertext Transfer Protocol), HA (Home Assistant), OTA (over-the-air update), KISS (keep it simple).

ADR-310 (Accepted 2026-12-03) describes the read-only 7-day curve advice. Its decision 9 describes the Alexwijn SAT 5.1.0 method as an amendment draft, "not built". ADR-331 (Accepted 2026-12-10) adds the reset command. TASK-3173 built the advisor on `lane/task-3173`: commits 06b4194db (a), dc80d5246 (a2), 0cf8f5638 (b) and 7d7022443 (c).

The architect's second read of (a2), (b) and (c) on 2026-12-11 found five places where the Accepted text no longer matches the built code, and four open choices. FACT (lane at 7d7022443 unless named; ADR line numbers on origin/dev c4a6e6379):

- **RAM.** `sizeof(SatA5)` is 632 B on the host (commit 0cf8f5638 message). ADR-310 Must (line 162) still says "about 100 B". TASK-3173 AC3 sets a 600 B budget, net of the removed TASK-3163 ring.
- **Method.** The per-day value is the shape-weighted median from 0.05-wide bins, with approximations A1 to A10. A1 to A9 are in the port design note (`OTGW-field-data/_comms/curve_advisor_5x_port_design_2026-11-29.md`); TASK-3173 AC19 restates A6 and AC20 names A10. ADR-310 Verification (line 183) still lists "the weighted daily mean".
- **File.** `/sat_advice7d.json` is version 2: the closed days, the last-seen coefficient and the start of the 3 h coefficient settle (`SATcontrol.ino:7503-7505`, `satA5Format`). It is written when that content changes (`:8002`). The worst case, computed from the format, is about 242 B with today's 5-digit day numbers and 256 B at the parser's bounds; a host test asserts at most 448 B. The running day is not stored (`:7505`; approximation A8, design note `:86` and `:97`). A version-1 file is refused and removed (host test `test_missing_or_garbage_text_leaves_an_empty_store`). ADR-310 decision 5 (line 106) still says version 1, about 320 B, written at a day change or at most every 6 hours, so that a reboot loses at most 6 hours; Must line 162 and Verification line 186 ("an old-version file that keeps its window") say the same.
- **Buffer.** `satA5Save` and `satA5Restore` build the file text in a stack array of `SAT_A5_FILE_BUF` (448 B) on the loop task (`:7902`, `:7921`). There is no shared static buffer. ADR-310 decision 6 (line 114), Must line 165 and Verification line 188 still require an ADR-090 guard on a shared buffer. Nothing reports the loop task's stack high-water mark: `platformIpcStackHighWater()` is only called for `ipc0`, `ipc1` and `fswriter`.
- **Log lines.** ADR-310 decision 9 (line 152) names SATADVS (sample), SATADVD (day), SATADVE (evaluation) and SATADVX (hourly reject counts). The lane writes the sample as SATADVE (`:7571`), the evaluation as SATADVS (`:7584`), and SATADVX only at a day close (`:7589`, `:7994`). The TASK-3173 AC6 bench (at least 2 h) expects SATADVS lines and a reject reason.
- **Reset.** `satA5ApplyReset` (`:7933`) clears the whole store with `satA5Clear` (`:7281`, a `memset`), so it also clears the coefficient-settle state, and it zeroes the pending settle start. The next tick then writes the file again, with no days (`:8002`). ADR-331 decision 3 (line 75) only says a reset does not restart the settle. Its bench line (line 101) says the file is gone. Register entry 566 asks for no samples for 3 h after any coefficient change; neither entry 566 nor ADR-331 names the reset case.
- **MQTT.** `estimated`, `suggested`, `median_correction` and `daily/<n>` are published only while they exist, not retained (`SATcontrol.ino:5663` ff.). REST shows `null` for them.
- **5.1.0 reference.** Alexwijn SAT 5.1.0 (tag `9c2fad9`) stores every sample: `heating_curve.py:43` (save interval 300 s), `:225` (`_schedule_save`), `:240` (`"samples"` in the stored data).

Register entries this ADR relies on, by number: 564 and 565 (the 5.1.0 approach, with the output in the log), 566 (samples kept across coefficient changes, 3 h settle), 567 (the 5.1.0 tag), 568 and 569 (the rename and its change in meaning), 570 (daily log lines). The architect checked each against the lane code, with the register read up to entry 629, and found no conflict. The reset case of the settle is a gap that entry 566 does not cover.

## Decision

The 5.1.0 advisor as built on `lane/task-3173` is the contract of ADR-310 decision 9, with the seven rules below. They replace the ADR-310 and ADR-331 text they name; everything else in both ADRs stands.

1. **RAM.** The store costs about 630 B (632 B host `sizeof` at 0cf8f5638), plus the MQTT shadow values. This replaces "about 100 B" in the ADR-310 Must. The evidence is the static DRAM delta of the esp32-combo build (TASK-3173 AC3, 600 B net budget).
2. **Method.** ADR-310 decision 9 as built, with approximations A1 to A10 as TASK-3173 names them (AC8, AC19, AC20). The Verification item "the weighted daily mean" becomes the oracle match of TASK-3173 AC7, AC8, AC19 and AC20.
3. **File version 2.** `/sat_advice7d.json` holds `{"v":2,"lc":<coefficient x 100>,"cc":<epoch second the 3 h settle began, 0 = none>,"d":[[day,count,reliable,coeff100,corr20],...]}`, the closed days only. This replaces ADR-310 decision 5 and its write rule.
   - It is written when that content changes: a day closes, the coefficient changes, or a settle starts or ends. There is no 6-hour timer.
   - The running day is not stored: a reboot loses today's samples (approximation A8). This is a named deviation from 5.1.0, which stores every sample.
   - A version-1 file is not read. It is removed, and the 7 days start again: the stored values changed meaning (entry 569).
   - The `KEEP_LIST` entry stays 448 B, equal to `SAT_A5_FILE_BUF`, and `KEEP_TOTAL_MAX` does not change.
4. **Buffer.** The file text is built in a buffer on the loop task's stack, per call. No buffer is shared, so the ADR-090 guard of ADR-310 decision 6 no longer applies. Optional: one read of the loop task's stack high-water mark on the bench, on this build only, against the estimate of about 700 B at the deepest point. No build reports that mark today; the field or debug line for the loop task would be added by otgw-dev after the stable gates, with no task yet.
5. **Log lines** (decision F1: the names of ADR-310 decision 9 stand). Telnet only, `F()`/`PSTR()`, no `String`, parsed by `scripts/sat_log_to_csv.py`:
   - SATADVS: one line per accepted sample, at most one per minute;
   - SATADVD: one line per closed day;
   - SATADVE: the evaluation, once per boot with a valid clock and at every day close;
   - SATADVX: the rejected ticks per reason, every hour.
   The daily lines of entry 570 are SATADVD and SATADVE at the day close.
6. **Reset** (decisions F3 and F5). This amends ADR-331 decision 3, which says the reset calls `LittleFS.remove` on the file, and its bench line. Why: under F5 the reset keeps the last-seen coefficient in RAM, so a removed file would stay absent until the next day close, and a reboot in that window would lose the coefficient (TASK-3173 AC18).
   - A reset clears the samples, today's histograms and the closed days.
   - It keeps the coefficient-settle state: the last-seen coefficient, an active 3 h settle and its start. A reset neither restarts nor ends a settle. This closes the gap left by entry 566 and ADR-331; it is a decided gap, not a reading of entry 566.
   - In the same loop pass the file is rewritten without days, keeping `lc` and `cc`, instead of being removed. RAM and file agree after the reset, and the last-seen coefficient survives a reboot (TASK-3173 AC18: a coefficient change while the unit was off). When no coefficient has been seen yet (a reset before the first tick), there is nothing to keep, and the file is only removed. The lane implements this at 47a503cff (`satA5ApplyReset`), with host tests on the real glue.
   - The ADR-331 bench check "`/sat_advice7d.json` is gone" becomes "`/sat_advice7d.json` holds no days (`"d":[]`)".
   - The rest of ADR-331 stays: both surfaces, the REST handler only queues, the loop task does the work, a restore from a missing or empty file gives an empty store, `reset_integral` and `flush` never touch the advice, no HA row.
7. **Absent MQTT values** (decision F7). `estimated`, `suggested`, `median_correction` and `daily/<n>` are published only while they exist, and are not retained. When one stops existing (after a reset, or when a day leaves the window), nothing is published, so a subscriber keeps the last value. `docs/api/MQTT.md` says so: read `state` and `sample_days` first. REST shows `null`.

Decision maker: the coordinator decided F1, F3, F5 and F7 on 2026-12-11, on the architect's second read. Rule 6's rewrite of the file (instead of a remove) was proposed by the architect as the concrete form of F3 ("`lc` stays for AC18"); the coordinator confirmed it on 2026-12-11. Robert accepts or rejects this ADR.

## Decision Contract

### Must

- Keep the advice read-only: it never changes a setting, the coefficient, or what SAT sends to the boiler.
- Store only the closed days, the last-seen coefficient and the settle start in `/sat_advice7d.json` version 2, within `SAT_A5_FILE_BUF`, and write it only when that content changes.
- Keep the `KEEP_LIST` entry equal to `SAT_A5_FILE_BUF` and the sum within `KEEP_TOTAL_MAX`.
- Build the file text in a per-call buffer on the loop task.
- On a reset, clear the samples, the histograms and the closed days, keep the coefficient-settle state, and rewrite the file without days in the same loop pass (only remove it when no coefficient has been seen yet).
- Write SATADVS, SATADVD, SATADVE and SATADVX with the names and cadence of rule 5, on telnet only.

### Must Not

- Persist per-sample data or today's histograms.
- Read a version-1 file into the version-2 store.
- End or restart a coefficient settle from a reset.
- Publish a retained advice topic, or add an HA discovery row.

### Exceptions

- None.

### Verification

- TASK-3173 host tests on the real pure block: the oracle match (AC7, AC8, AC19, AC20); the worst-case file fits `SAT_A5_FILE_BUF`; version-1 and garbage text give an empty store.
- A host run of the real reset path with an in-memory LittleFS stub (TASK-3173 AC13), red on the pre-fix state and green on the fix:
  - a reset clears the days in RAM and in the file in one pass, and the file then holds no days;
  - a tick 2 h after a coefficient change and 1 h after a reset is still rejected by the settle;
  - a restore from a missing or an empty file gives an empty store.
- The log round trip (TASK-3173 AC4, AC15): the four lines from the real format code parse in `scripts/sat_log_to_csv.py`. A test asserts that SATADVS is the sample line, SATADVE the evaluation line, and that SATADVX is written every hour.
- The build (TASK-3173 AC3): the static DRAM and flash delta between the old and the new esp32-combo build; the `KEEP_LIST` `static_assert`.
- The bench (otgw-bench-tester, TASK-3173 AC6):
  - SATADVS lines appear per accepted sample, and SATADVX every hour;
  - after `POST /api/v2/sat/advice_reset`, the status shows `insufficient_samples` with `sample_count` 0, and `/sat_advice7d.json` holds no days;
  - a reboot keeps the closed days;
  - optional: the loop task's stack high-water mark, read once on this build (rule 4), against the estimate of about 700 B.

## Alternatives Considered

- **Change the code to match the ADR-310 text** (6-hour writes of the running day, a shared static buffer with an ADR-090 guard, a weighted daily mean). Rejected. Today's two histograms take 400 B and do not fit the 448 B entry next to the closed days in the worst case. Entry 564 replaced the method. A static 448 B buffer costs RAM all the time; a stack buffer costs it only during a save or restore.
- **Persist today's histograms sparsely, with a larger keep entry.** Rejected for now. It raises `KEEP_TOTAL_MAX`, against TASK-3173 AC3 ("KEEP_LIST total unchanged"). The cost of not doing it is one partial day per reboot.
- **Reset removes the file, as ADR-331 decision 3 says, while RAM keeps the settle.** Rejected. A reboot before the next save then loses the last-seen coefficient, so a coefficient change while the unit is off goes unseen. The file also returns at the next save, so the bench state depends on timing.
- **Reset clears the settle too** (the lane at 7d7022443). Rejected (F5). Samples from a system that is still settling after a coefficient change could enter after about 30 minutes instead of 3 hours (entry 566).
- **Keep the log names as built** (SATADVE for the sample, SATADVS for the evaluation, SATADVX per day). Rejected (F1). The Accepted ADR-310 and TASK-3173 AC6 both use SATADVS for the sample, and a per-day SATADVX gives a 2-hour bench no reject reason.
- **Publish an empty payload when an MQTT value stops existing.** Rejected (F7, KISS). The advice has no HA entity, and `state` and `sample_days` tell a consumer whether the values are current.

## Consequences

**Positive:**

- ADR-310 and ADR-331 match the code that ships with TASK-3173, so a reviewer checks the code against one text.
- A reset cannot shorten the 3 h settle, and the file and RAM agree after every step.
- A 2-hour bench sees samples and reject reasons in the log.

**Negative:**

- A reboot loses the running day's samples. A tester who takes every beta reboots several times a day (estimate, not measured), so a day may close with fewer than 60 samples. Mitigation: `sample_count` and SATADVX show it, and persisting the running day stays the named next step (Alternatives).
- The store costs about 630 B of RAM instead of about 100 B. Mitigation: AC3 measures it against the 600 B net budget.
- A save or restore puts 448 B on the loop task stack, next to about 176 B for a log line (estimate from the source). Mitigation: an optional one-off read of the loop task's stack high-water mark on this build (rule 4).
- An MQTT subscriber can keep a stale `estimated` after a reset. Mitigation: documented; `state` and `sample_days` are always published.
- A unit on beta.504 loses its stored version-1 days at the update. Mitigation: a line in `CHANGELOG.md` (TASK-3173).

## Open Questions

- [ ] Robert: accept this ADR (milestone 2.1.0, with TASK-3173).

## Related Decisions

- **ADR-310** (amended): decisions 5, 6 and 9, the Must lines on RAM, the file write and the buffer guard, and three Verification items.
- **ADR-331** (amended): decision 3 (a reset keeps the settle and rewrites the file without days) and its bench line.
- **ADR-090**: its re-entrancy guard no longer applies to this file buffer, which is not shared any more.
- **ADR-101**: flat MQTT topics, unchanged.

## References

- TASK-3173; `lane/task-3173` commits 06b4194db, dc80d5246, 0cf8f5638 and 7d7022443.
- The architect's second read of 2026-12-11 (findings F1 to F12), sent to otgw-dev and the coordinator.
- Port design note: `OTGW-field-data/_comms/curve_advisor_5x_port_design_2026-11-29.md:86`, `:97` (approximation A8).
- Alexwijn SAT 5.1.0, tag `9c2fad9` (https://github.com/Alexwijn/SAT/releases): `custom_components/sat/heating_curve.py:43`, `:225`, `:240` (local snapshot `other-projects/SAT-develop/`).
- `src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h:989` (`KEEP_LIST` entry, 448 B) and `:999` (`KEEP_TOTAL_MAX`).
- Register entries 564 to 570 (`docs/sat/decisions/sergeant-d-corrections.md`).
