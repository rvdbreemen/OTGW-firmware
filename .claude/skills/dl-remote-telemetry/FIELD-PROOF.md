# Field proof from remote telemetry (TASK-3387, pilot)

A bench check proves a build on one unit on a desk. The remote telemetry of the opted-in units shows what the same build did in
real houses. This pilot turns that into one line per build in the build ledger, for four acceptance criteria only: TASK-3277 AC2,
TASK-3010 AC4, TASK-3010 AC5 and TASK-3138 AC3. It never ticks an acceptance criterion and never replaces the bench check.

Decision, Robert, interactive 2026-12-10 23:00 (relayed by the coordinator): field acceptance criteria "A: ja, na een pilot". A field
AC may be ticked by a ledger line only for NEW tasks written as field ACs, and only after this pilot works.

## How it runs

```bash
# 1. the signals of one unit, from all its local run folders (overlapping pulls are merged by seq)
python -I .claude/skills/dl-remote-telemetry/scripts/field_facts.py --unit <telemetry id> [--images-dir <_builds> [--scan-debug]]
#    -> OTGW-field-data/remote-telemetry/_field-proof/<first 4 characters>/facts.json and facts.md (the same numbers)

# 2. the verdicts, dry run (prints, writes nothing); --exclude-unit leaves out a bench unit (4 characters, repeatable);
#    --spec-id limits the run and a later write to the named specs (repeatable, an unknown id is refused)
python -I .claude/skills/dl-remote-telemetry/scripts/field_proof.py --facts OTGW-field-data/remote-telemetry/_field-proof [--exclude-unit abcd] [--spec-id TASK-3010-AC4]

# 3. add the lines to the ledgers (each line once; a build without a ledger is reported, a ledger is never created)
python -I .claude/skills/dl-remote-telemetry/scripts/field_proof.py --facts <same> --write
```

`facts.json` carries `schema_version` 1; the evaluator refuses another version. Only the first 4 characters of a unit id appear in the
output, the ledger refuses a field line that holds a whole id (the names of the unit folders are the list of whole ids).
`--scan-debug` decodes the debug text with the firmware image of each build (minutes per unit) so that the privacy scan covers it.

## What a verdict means

| Verdict | Meaning |
|---|---|
| PASS | every minimum of the spec is met and no counterexample was seen. It says what was measured, not why. |
| FAIL | one counterexample is enough, whatever the minimums say. The cause is never in the event: look at it, do not read it as a diagnosis. |
| INSUFFICIENT | a minimum is not met (units, hours, days, samples, route names, githash, debug text). The bench AC stands. After `fallback_days` since the build first reported the line says so and the bench AC applies. |
| REVIEW | a human looks: words (ssid, user=, password=) were seen (counts only), or a 503 on the sat route had the block in the band on one side only. No PASS while it exists. |
| SKIP | the build does not contain the fix the spec is about. Printed on stdout only, never written to a ledger. |

The evaluator never prints PASS below the unit, unit-hour, day or sample minimums of the spec (`tests/test_field_proof.py` has a fixture
just below each minimum), and 9 mutants of it, each removing one rule, turn a test red.

## The specs (`proof-specs.json`)

One entry per task acceptance criterion. Each signal carries its noise floor and its sample size (explain the number).

**TASK-3277 AC2, sat/status answers 200 at a largest block of 6144 to 8191 B.** Fixed-in commit 5a5ab7d7d (`git merge-base --is-ancestor`
per build, so only builds that contain it can pass or fail). Signals: REST 503 on the route named `sat`, inside the band on both sides;
GET 200 counts of that route inside the band; unit-hours in the band per UTC day. PASS needs 2 units, each with 2 consecutive UTC days
of at least 8 h in the band, at least 30 GET 200 in the band on those units, and 0 counterexamples.
What limits the number:
- Health lines come once a minute. A 503 or a GET-minute only counts when the health line before it and the one after it, each at most
  90 s away, are both in the band. A 503 inside a hole in the health lines is "unbracketed" and never a counterexample.
- The route byte of a REST event is the index into `kV2Routes` of that build (`restAPI.ino`), so the names come from the build's own
  table at its githash (`git show <githash>:src/OTGW-firmware/restAPI.ino`, with the OT-Direct row kept as in the esp32-combo image).
  It identifies the first path segment only: the count is for all of `sat/*`, an upper bound for `sat/status`.
- Other 503 causes exist (connection cap `restAPI.ino:3077`, in-flight cap `:3082`, markers lock `:1893`); the event holds route, method
  and status only. A FAIL is a counterexample to look at.
- A 503 whose health line before it is in the band and the one after it is not (or the reverse) is not a both-sides counterexample, and
  is not hidden in "outside" either: it is counted as "on one side only" and turns the verdict into REVIEW (rexa, 8 Dec: block 7668 before a
  burst of 26 x 503 on route 12, 16372 after it, on build 558 that does not contain the fix).
- Builds without the fix are SKIPped with their baseline counts on stdout, for a before and after reading.

**TASK-3010 AC5, a real download holds no IPv4, MAC, .local host or e-mail pattern.** The scan covers events (including REST request
bodies), SAT ticks, frames, series and, with `--scan-debug`, the debug text. Counts only; the matched text is never stored. A build
without scanned debug text is INSUFFICIENT: not scanned is not zero hits. The second half of the AC (the PocketBase device record holds
only the telemetry ID) is not in the download and is never checked here; a PASS line says so.

**TASK-3010 AC4, a real download holds the location only at 0.1 degree.** The generator counts the location values on the weather lat and
lon topics (`mqtt_pub`, `mqtt_in`) and the `SATweatherlat` and `SATweatherlon` settings by decimal digits once trailing zeros are dropped:
`values`, `finer` (more than one digit) and `not_numeric`. It never keeps a value. A rounded location is printed with four decimals on an
MQTT publish (`52.4000`), so the width of the printed number says nothing; the value does. One finer value is a FAIL. PASS needs 2 units
and 100 values and says its scope: events only. Frames, SAT ticks, the series, the debug text and free text are not read, and a facts.json
from before this spec has no location counts and gives INSUFFICIENT until it is regenerated.

**TASK-3138 AC3, a real download against the never-collected list.** The list is `docs/telemetry/field-list.md` section 3 (ADR-302
decision 3), nine rows. The spec checks what a download can show: rows 1, 2, 4 and 5 (IPv4, MAC, `.local`-style host name, e-mail) with the
privacy patterns of AC5 over every decoded text; rows 6 and 7 with a copy of the firmware rule `diagRedactSetting`: a setting whose field
name holds `pass`, `key`, `token`, `secret`, `user`, `mac`, `url`, `psk` or `auth` must carry only `set` or `empty`, every other setting a plain
number, a boolean, `set` or `empty` (counts `secret_named`, `secret_leak`, `setting_other`; a value is never kept); row 8 with the AC4
location count; row 9 with the count of the events `telnet_key`, `bridge_in` and `date`, which the firmware never writes. One finding in
any row is a FAIL. PASS needs 2 units, 1000 events, 50 setting values and debug text scanned for at least 2 units (the same number as the units rule: a PASS is never weaker than its first word), and it names what it
did not check: the SSID and AP password values (the download does not know them), host names with an ending the scrub does not know and a
user name inside a debug line (ADR-312), and the PocketBase record. Word hits (`ssid`, `user=`) and setting lines that cannot be read are a
REVIEW next to the PASS. A facts.json from before this spec has no `never_collected` counts and gives INSUFFICIENT until it is regenerated.
It does not replace the bench check of TASK-3138 AC3 (a sample recorded on the bench unit).

**BUILD-SILENT.** A unit whose last record lies at most 2 h after its first record on a build, while its newest pull window
(`to-` in the run folder name, else the pull stamp) ends more than 6 h after that last record, is a FAIL for that build (the 3sbc case after
the OTA to 581). Silence is only shown up to the end of the unit's own pull window; a unit pulled early is not called silent because
another unit has newer data. Without a window in the run names the newest data of any unit is used and the line says so. Measured only:
the reason is not in the data.

## Values that are decisions, not measurements

| Value | Status |
|---|---|
| 2 units, 8 unit-hours per day, 2 consecutive days, 0 counterexamples | from the coordinator plan, worked example 1 (opt_plan.md section 4) |
| the privacy patterns and REVIEW for words | from the same plan, worked example 2 |
| 2 units, 1000 events and 50 setting values for TASK-3138 AC3 | pilot proposals of the AC3 spec (the list itself and the setting rule come from ADR-302 and `diagRedactSetting`), tune after the first run |
| 2 units and 100 location values for AC4 | pilot proposals of the AC4 spec (the 0.1 degree rule itself is the acceptance criterion), tune after the first run |
| 30 GET 200 samples in the band, `fallback_days` 7, 1000 scanned lines, silence 2 h and gap 6 h | pilot defaults: proposed by the pilot author, confirmed by the coordinator on 2026-12-11, tune after the first run. A verdict line names the unit-days the 8 h rule left out. |

## Limits (also `limits` in the spec file)

- The fleet is 6 units; the bench units are excluded (they are not remote-telemetry units).
- A unit counts for a build only after its owner updates it; two units still ran build 574 and one ran 584 on 10 Dec 2026.
- Opt-in bias: only owners who enabled telemetry report.
- Retention is 30 days and a pull can hold less than asked; a missing day is not a quiet day.
- Telemetry cannot see the web UI, flash assets (LittleFS), PIC behaviour or a browser's `/ws` client.
- A quiet day proves absence only if the trigger occurred: every spec has a minimum number of trigger samples.
- Telemetry never proves a boot-time or flash-time defect before an owner updates, so the bench OTA githash check stays for every build.
- The evaluator reports what was measured, never why.

## Privacy

The run folders hold pseudonymous consent data and stay local. `facts.json` and `facts.md` hold the unit as 4 characters. The ledger
refuses a whole id. Debug text is scanned in memory and not written. Nothing here posts anywhere.
