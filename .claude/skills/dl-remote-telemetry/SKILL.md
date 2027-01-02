---
name: dl-remote-telemetry
description: Download a time window of remote telemetry for one unit by its telemetry id, decode it locally with the dashboard decoder, store raw + decoded + charts in OTGW-field-data/remote-telemetry, and make the top 3 charts (room vs setpoint, modulation vs max modulation, flow vs control setpoint) plus a short summary. Use this whenever Robert or the coordinator gives a telemetry id (10 characters like abcdef2345, or the old otgw-<12 hex>) and wants to see what that unit did in the last hours or days, says "haal de telemetrie op", "download remote telemetry", "wat deed unit X vandaag", or asks for a chart from remote telemetry, even if he does not name the skill.
---

# dl-remote-telemetry

Pulls what one opted-in unit uploaded, decodes it on this laptop, and leaves a local bundle you can
analyse. The skill ends at the local folder.

**The data is pseudonymous consent data (the opt-in contract). Keep it local. Never post it, its
numbers per unit, its charts or the id to Discord or any public place. Never commit it. The analyze-capture
webhook step is not for telemetry.** Server retention is 30 days, so the local copy may be the only copy:
if an owner blocks or deletes their data, delete the unit's local folder too (a recommendation to
Robert, not a recorded decision). Legacy `otgw-<12 hex>` ids embed a MAC: more sensitive, never copy them
into INDEX.md or task notes.

## Usage

```bash
python -I .claude/skills/dl-remote-telemetry/scripts/dl_telemetry.py abcdef2345             # last 24 h
python -I .claude/skills/dl-remote-telemetry/scripts/dl_telemetry.py abcdef2345 6h          # 15m, 6h, 72h, 7d, ... (max 8 days)
python -I .claude/skills/dl-remote-telemetry/scripts/dl_telemetry.py abcdef2345 --from 2026-12-03T21:00 --to 2026-12-04T03:00   # UTC
```

Options: `--source auto|batches|pb|dashboard` (auto = pb with a token, else batches, else the dashboard series), `--debug keep|strip`,
`--image <firmware.bin>` (repeatable), `--scan`, `--tz`, `--token-file`, `--step <s>`, `--index` (append one row to
OTGW-field-data/INDEX.md), `--pb-url`, `--dash-url`, `--dash-app`, `--field-data`.

**Set the URLs first (no host is stored in this repo, dev is public).** The dashboard URL is required for every run, the
PocketBase URL only for tier B (`--source pb`). Pass `--dash-url` / `--pb-url`, or set them once in your own shell profile
or a local, untracked env file:

```bash
export OTGW_DASH_URL=http://<dashboard-host>:<port>      # PowerShell: $env:OTGW_DASH_URL = "..."
export OTGW_PB_URL=http://<pocketbase-host>:<port>        # tier B only
```

Without them the script refuses (exit 2) with a message naming the variable and writes nothing. Ask the coordinator
where the two addresses are kept; never paste them into a commit, a task note, a chat post or a chart.

The script refuses (exit 2, nothing written) when the id is not 10 lowercase `[a-z2-7]` characters or the old
`otgw-<12 hex>` form, when the window is longer than 8 days, ends in the future, or has an offset instead of UTC,
when the unit is `blocked`, when the run folder exists already, or when the token file is inside the repo or
OTGW-field-data. It sends GET requests only, creates files with exclusive create (never overwrites, never
deletes), and every path is checked to stay under `OTGW-field-data/remote-telemetry/`.

## Steps (what it does)

1. **Check the unit**: `GET <dashboard>/api/units/<id>` (no login). A blocked unit stops the run. A 404 only means
   the dashboard's hourly job has not listed it yet; it is not proof the unit is absent.
2. **Download the raw data.**
   - Tier B, `pb` (the right route for a 24 h analysis): PocketBase REST on the NAS LAN (`:8090`), collection
     `batches`, `stream="mix"`, window on `t0` (epoch ms, with 5 minutes look-back so a record that straddles
     the start is included whole), pages of 100. Needs a token (see Credentials).
   - Tier A, `dashboard` (no credential): the dashboard's decoded `series` for the window. Much less detail
     (no frames, SAT ticks, events or seq gaps, server-decoded, SAT field mapping unconfirmed). Used when no token is
     given; the summary says so.
3. **Store the raw download first** in `raw/` (`batches.jsonl` exactly as PocketBase returned the records, or
   the series reply), with `pull.log` (UTC time, URL without credentials, status, counts) and `SHA256SUMS.txt`.
4. **Decode locally** (tier B) with the dashboard's own decoder: `OTGW-dashboard/app/dashboard/decode.py`
   (`decode_record`, `describe`) and `stats.build_series`, loaded by path. The default location is
   `<parent of this repo>/OTGW-dashboard/app`; override with `--dash-app` or env `OTGW_DASHBOARD_APP`. Nothing is
   re-implemented here; the dashboard's vendored `otrec.py` does the unpacking. Frames, SAT ticks and events are
   trimmed to the window. Debug text is **not** decoded (needs the matching `firmware.bin`; use
   `tools/remote-telemetry/decode_all.py --image` for that).
5. **Charts** (matplotlib, Agg, same palette as analyze-capture) and `summary.md`.

## Where it lands

```
OTGW-field-data/remote-telemetry/README.md            (created on first use)
OTGW-field-data/remote-telemetry/<id>/<YYYY-MM-DD_HHMM>_<window>/     (UTC time of the pull)
  raw/       batches.jsonl | api_series_*.json, unit.json, pull.log, SHA256SUMS.txt
  decoded/   frames.csv, sat_ticks.log, events.log, series.csv, decode_report.json
  charts/    01_room_vs_setpoint.png, 02_modulation.png, 03_flow_vs_control_setpoint.png
  summary.md, run_params.json
```

Env `OTGW_FIELD_DATA` or `--field-data` changes the root (default `<parent of this repo>/OTGW-field-data`). The folder
is not under git and has no `.gitignore`: privacy is by location only. Do not copy the bundle into any repo.

## Tier B': raw batches through the dashboard route (no credential)

`--source batches` (and `auto` without a token) reads `GET /api/units/<id>/batches` on the dashboard, page by page, and decodes
here with the same decoder as tier B. No PocketBase token, no PocketBase URL. The route exists only in a dashboard that has the
lane `dash-batches` deployed (route spec: the dashboard repo `docs/api.md`); an older dashboard answers 404, and then `auto`
falls back to the series (tier A) and `--source batches` refuses. A blocked unit is refused (403). One page at a time on the
server: a busy answer (429) is retried after 3 s, 6 s and so on.

- `--debug keep` (default) returns the recorded debug text, which is where the self-tune lines live; `--debug strip` leaves it
  out (frames, SAT ticks and events are the same) and the self-tune section then says it is not available.
- The debug text is only readable with the firmware image of the build in the window: `--image path/to/firmware.bin`
  (repeat for several builds; the builds are in `decode_report.json`). A record is decoded with the image whose build id equals the record's `build_id`; a record of a build without an image is counted as not decodable, never decoded with another build's image. Without `--image` the self-tune and scan sections say so.
- `decoded/sat_behaviour.md` holds the SAT section from the ticks (control mode minutes, PWM ON-phase minutes, pid and cs
  ranges, starts) and the self-tune hours (`SATTUNEH`, `SATcontrol.ino:7527`). Facts only; the analysis in words is yours.
- `--scan` counts IP-, MAC-, SSID-, `.local`-host- and user/password-like patterns in the decoded debug text. Counts only:
  nothing matched is stored or printed. Run it on the first pull of a unit and report the counts to the coordinator before
  the text is shared anywhere; a non-zero count means the scrubbing on the unit missed something (ADR-312 lists the known gaps).

Tested against a local fake of the route (`tests/test_dl_remote_telemetry.py`, class `TierBPrime`), not yet against a deployed
dashboard with real stored batches.

## Credentials

Tier B needs a PocketBase token that can read `batches`: for example the `dashboard` service account.
The token comes from `--token-file`, env `OTGW_PB_TOKEN_FILE` (a file), or env `OTGW_PB_TOKEN`. A token file must
live outside the repo and outside OTGW-field-data (e.g. `%LOCALAPPDATA%\OTGW-capture\`). The token is never
printed, never written to pull.log, run_params.json or summary.md. No credential is in the repo; ask Robert (one DM
question, with the options) for a time-limited impersonate token only for a run that needs frame-level or SAT
evidence. Without a token the skill falls back to tier A.

Where the dashboard address, the token file path and the other places for this laptop are written down (no secrets):
`OTGW-field-data/_comms/where_things_are.md`.

## What the charts mean (top 3 of the chart spec, ranked by what Sergeant D asked for)

1. **Room temperature vs room setpoint**, flame band for central heating only (the flame lane is hidden while
   the boiler status says hot water, MsgID 0 slave bit 2). Does the room reach and hold the target, stall (his worry:
   around 20.2), overshoot or swing?
2. **Relative modulation (MsgID 17) vs max relative modulation command (MsgID 14)**, with the SAT tick `pwm=` flag
   underneath (the lane labelled "SAT mode flag"). Does the boiler really modulate low, and what max did SAT command
   (MM=0 in PWM, MM=T in continuous)? The flag is 1 only while SAT is in PWM mode and has commanded the ON phase
   (`SATcontrol.ino:8952-8958`, emitted at `:9091`). A 0 means continuous mode, the PWM OFF phase or SAT off, so it
   cannot tell the modes apart by itself.
3. **Boiler flow temperature vs control setpoint (CS)**, outside temperature and return temperature, flame band. Is CS
   sane next to the flow temperature? The pink low line is the outside temperature, not a requested setpoint: the
   dashboard series `req` is the SATTICK `out=` field, and the firmware prints `outsideTemp` there
   (`SATcontrol.ino:9087`, arguments at `:9088`). The requested setpoint after zones and clamps is `pid=` in the same
   tick, which tier A does not carry.

Lines join real samples only (nothing interpolated; a gap longer than 10 minutes or 12 steps breaks the line).
Flame and hot-water lanes hold the last boiler status sample for up to 120 s. Open the PNGs and look before you
report. For a short event rerun with a smaller window (1 h or 2 h windows read better than 24 h).

## Gotchas

- An empty dashboard answer does not prove the unit is absent: `/series` and `/frames` answer 200 with empty arrays for
  unknown ids, and `/api/units` stays empty until the hourly job (minute :27) has run. The skill therefore writes nothing
  and says "no data" instead of making empty charts.
- An anonymous PocketBase list of `batches` answers 200 with 0 items (not 403), so a missing or wrong token looks like an
  empty unit. The script reports "no such unit" in that case: check the token first.
- The batches route sometimes stalls: the reverse proxy in front then answers HTTP 502 after about 30 s, with an empty body
  and no Server header, and the same request succeeds minutes later (measured 2026-12-19). The script retries the same
  page on 502, 503, 504 and on a timeout, up to 5 times with waits of 10, 20, 40, 60 and 60 s, and logs each retry in
  the pull log. After the last retry it refuses and says how many attempts were made. `--strict` does not retry: it
  stops on the first non-200. 403, 404 and the 429 handling are unchanged.
- Windows are by `t0`, the unit's own clock; `created` (server time) can differ for units that flushed their ring later
  (ADR-315). Frames are trimmed to the window by their own time.
- `seq` is composite (a per-session part plus a counter), so max minus min means nothing. Inside one recording session
  every step is +1; a restart or a build change starts a new session with a jump. `decode_report.json` counts the steps
  that are not +1 (`seq_breaks`); one jump is a restart OR lost records, the seq alone cannot tell which. It also holds
  the records the gateway itself lost (`gateway_lost_items`).
- **A window can hold less than asked.** `decode_report.json` carries `first_t0`, `last_t0`, `span_hours` and `asked_hours`:
  read them before you quote a window. Measured 2026-12-06 on the batches route: asked 72 h, got 53.7 h (first record 18 h
  after the window start; the server side reason was not known at the time). Do not write "72 h" from the request.
- **72 h pull (measured 2026-12-06, one real unit):** 100 pages of 500 records, 49,635 records, 65.2 MB on the wire,
  437 s at a 4 s pause between pages; the time is the pause (92 %), not the laptop or the server. Estimate for a full
  72 h of one unit: about 70 000 records, 90 MB, 140 pages, about 10 minutes. The defaults are the polite ones: 500 per page,
  `--pause 4`, one request at a time, a busy 429 is waited out. `--strict` stops on the first non-200 (use it when someone
  watches the NAS). On Windows the pull also waits while the commit charge is above 98 %. Nothing from the records goes
  into a message or a post: counts only.
- Field meanings, checked in the firmware source (`SATcontrol.ino:9087-9099`) and the dashboard series builder
  (`OTGW-dashboard/app/dashboard/stats.py:187-196`): `req` = tick `out=` = outside temperature (osrc names its source);
  `cs` = tick `cs=` = the control setpoint SAT sent this tick; `mode` = tick `pwm=` = PWM ON phase commanded (1) or not
  (0), not the control mode (`mode=` in the tick is the control mode, 0 off, 1 continuous, 2 PWM, `SATtypes.h:54`, and
  tier A does not carry it). A value in `req` or `mode` at a sample means a SAT tick arrived then, so SAT was enabled (`cs` also comes from MsgID 1 frames and proves nothing alone).
  The dashboard UI still labels `req` "Requested" (`frontend/assets/device.js:70`): that label is wrong for this data.
  Prefer frame-level evidence for any SAT claim and follow `.claude/rules/sat-ground-truth.md`.
- Return temperature needs MsgID 28 and the DHW flag needs MsgID 0; boilers that never answer them leave that line or
  band empty.
- Set `PYTHONIOENCODING=utf-8` on Windows consoles (the decoder prints a degree sign).
- Fmt 1 (separate OT stream) records are ignored by the dashboard decoder; units send `mix` (fmt 4/5).

## Required in every delivery: SAT analysis and self-tune analysis (Robert, 2026-12-04 23:51)

Every time telemetry is pulled, the report holds both sections, even when the data is thin. Each behaviour statement
cites firmware `file:line` or a register entry by number only (never quote the private register), and says "not found"
when it is not found. Nothing from memory.

1. **SAT analysis.** How SAT behaved and how it works in this data: flow against CS, SAT enabled or not (ticks present),
   continuous or PWM, flame bands and central heating against hot water, short cycles, and what the room did. Explain
   the notable runs in plain words: the morning warm-up run, and the evening run when everybody is home. State the
   local time next to the UTC time, and say plainly when a run lies outside the window.
2. **Self-tune analysis.** State, decisions, step size and the confidence figures. Tier A carries none of these:
   say so in one line and list what tier B needs (the `SATTUNEH` lines are debug text, whether they reach the batches
   is not confirmed). Do not invent a self-tune reading from the room line.

Tier B' (`--source batches` with `--image`) supplies the `SATTUNEH` hours and the tick-based SAT numbers; read `decoded/sat_behaviour.md`
and say what the lines show, not what you expect. The tuner's step and decision are still not in a tick: say so.

Tier A supports only the SAT section, and only the part visible in `room`, `roomSet`, `cs`, `flow`, `ret`, `mod`, `flame`,
`req` (outside temperature) and the `pwm` flag. Write a short "what we can and cannot say" block for the rest.

## After the pull

Summarise to Robert in the terminal only, facts first, with what was not verified. For deeper frame-level analysis
point `capture_summary.py` at `decoded/` only after testing that it accepts the layout (not verified). Record counts
(not ids) in the backlog task with `--append-notes` if Robert agrees.

## Sensor statistics (TASK-4047)

`scripts/sensor_stats.py` answers "how quiet is each temperature SAT works with" for one run folder. It reads
`decoded/frames.csv` (MsgID 24 room, 25 flow, 27 outside, 28 return, at the full f8.8 resolution) and `decoded/sat_ticks.log`
(`raw=`, what SAT reads, and `room=`, what it regulates on, at 0.01 C) and writes `decoded/sensor_stats.json` and
`decoded/sensor_stats.md`. No network, standard library only, exclusive create (`--force` to write again).

```
python -I .claude/skills/dl-remote-telemetry/scripts/sensor_stats.py <run folder>
python -I .claude/skills/dl-remote-telemetry/scripts/sensor_stats.py --aggregate <run folder> <run folder> ...
```

Per series: sample count, covered hours, quantisation step, noise, the 95th and 99th percentile and maximum of the
change between two samples, spikes, jumps, reversals per hour between adjacent codes, and the median and maximum update
interval. Also what the room filter does (`raw=` against `room=`) and the difference between two sources of the same
quantity (MsgID 24 against `raw=`, MsgID 27 against the tick `out=`). The method of every figure is in the `methods`
block of the JSON and at the end of the markdown file.

How to read it:

- **Noise** is the robust standard deviation of the sample-to-sample differences divided by sqrt(2), measured in steps
  of the sensor, so a slowly drifting room does not count as noise. It is right within about 10 % from half a step
  upwards. When at least half of the differences are equal the report says "not measurable", never 0 and never a
  ceiling: either the sensor is quieter than its step, or the source updates slower than it is sampled (a room value
  that changes every few minutes, read every 30 s), and the repeats cannot tell which.
- **A spike** is one sample away from its neighbours; **a jump** is a value that moved more than 0.5 C (room) or 1.0 C
  (outside) between two samples and stayed there. A room cannot do that in 30 s: look for a source change or a
  thermostat that reports another sensor. Flow and return have no jump limit.
- For a value that moves about a step per sample (flow and return while the burner runs, a room that warms up on a
  0.01 C sensor) noise and spikes are an upper bound: they hold that movement too.
- **The filter ratio** on 30 s ticks is 3.2 for noise that differs per tick, 2.0 for a change that stays and 1 for a
  steady drift; near 2 or lower says `raw=` mostly moves for real.
- **A series with fewer than 50 samples is "not enough data"**, never a number. A boiler that answers MsgID 27 with
  data-invalid has no outside series.
- The tick does not name the room source (TASK-4048), so the noise of `raw=` cannot be assigned to BLE, areas, external
  or thermostat. Telemetry gives the difference between two sources, never the absolute error of one.

**The two files hold the figures of one unit: they stay in the run folder.** Only the `--aggregate` table may go into a
task note: it names the units A, B, C in the order given and prints no id, folder or time. Check the table for anything
that identifies a unit before you paste it. Test: `tests/test_sensor_stats.py` (synthetic series only).

## Field proof (TASK-3387, pilot)

`scripts/field_facts.py` turns the local run folders of a unit into `facts.json` (heap block histogram, REST results per route name,
privacy scan counts, per build) and `scripts/field_proof.py` reads those against `proof-specs.json` and prints PASS, FAIL, INSUFFICIENT
or REVIEW per build, with `--write` as a `field` line in the build ledger. Dry run by default, no network, never ticks an acceptance
criterion. Rules, limits and what each number is limited by: `FIELD-PROOF.md`.
