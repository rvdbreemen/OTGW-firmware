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
python -I .claude/skills/dl-remote-telemetry/scripts/dl_telemetry.py abcdef2345 6h          # 15m, 6h, 7d, ... (max 8 days)
python -I .claude/skills/dl-remote-telemetry/scripts/dl_telemetry.py abcdef2345 --from 2026-12-03T21:00 --to 2026-12-04T03:00   # UTC
```

Options: `--source auto|pb|dashboard`, `--token-file`, `--step <s>`, `--index` (append one row to
OTGW-field-data/INDEX.md), `--pb-url`, `--dash-url`, `--dash-app`, `--field-data`.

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

## Credentials

Tier B needs a PocketBase token that can read `batches`: for example the `dashboard` service account.
The token comes from `--token-file`, env `OTGW_PB_TOKEN_FILE` (a file), or env `OTGW_PB_TOKEN`. A token file must
live outside the repo and outside OTGW-field-data (e.g. `%LOCALAPPDATA%\OTGW-capture\`). The token is never
printed, never written to pull.log, run_params.json or summary.md. No credential is in the repo; ask Robert (one DM
question, with the options) for a time-limited impersonate token only for a run that needs frame-level or SAT
evidence. Without a token the skill falls back to tier A.

## What the charts mean (top 3 of the chart spec, ranked by what Sergeant D asked for)

1. **Room temperature vs room setpoint**, flame band for central heating only (the flame lane is hidden while
   the boiler status says hot water, MsgID 0 slave bit 2). Does the room reach and hold the target, stall (his worry:
   around 20.2), overshoot or swing?
2. **Relative modulation (MsgID 17) vs max relative modulation command (MsgID 14)**, with the raw `pwm` value from
   the SAT ticks underneath. Does the boiler really modulate low, and what max did SAT command (MM=0 in PWM, MM=T in
   continuous)? The pwm lane is a raw integer (0 = no PWM); the dashboard does not interpret it.
3. **Boiler flow temperature vs control setpoint (CS)**, requested setpoint (SAT `out=`) and return temperature, flame
   band. Is CS sane next to the flow temperature, what did SAT ask for versus what was sent?

Lines join real samples only (nothing interpolated; a gap longer than 10 minutes or 12 steps breaks the line).
Flame and hot-water lanes hold the last boiler status sample for up to 120 s. Open the PNGs and look before you
report. For a short event rerun with a smaller window (1 h or 2 h windows read better than 24 h).

## Gotchas

- An empty dashboard answer does not prove the unit is absent: `/series` and `/frames` answer 200 with empty arrays for
  unknown ids, and `/api/units` stays empty until the hourly job (minute :27) has run. The skill therefore writes nothing
  and says "no data" instead of making empty charts.
- An anonymous PocketBase list of `batches` answers 200 with 0 items (not 403), so a missing or wrong token looks like an
  empty unit. The script reports "no such unit" in that case: check the token first.
- Windows are by `t0`, the unit's own clock; `created` (server time) can differ for units that flushed their ring later
  (ADR-315). Frames are trimmed to the window by their own time.
- A gap in `seq` is a record the server never stored; `decode_report.json` counts them (`seq_gaps_missing_records`)
  and the records the gateway itself lost (`gateway_lost_items`).
- `req`, `cs` and `mode` come from SAT ticks and are the dashboard's reading of the SATTICK format, not confirmed on a
  real boiler: say so, and prefer frame-level evidence for any SAT claim (and follow `.claude/rules/sat-ground-truth.md`).
- Return temperature needs MsgID 28 and the DHW flag needs MsgID 0; boilers that never answer them leave that line or
  band empty.
- Set `PYTHONIOENCODING=utf-8` on Windows consoles (the decoder prints a degree sign).
- Fmt 1 (separate OT stream) records are ignored by the dashboard decoder; units send `mix` (fmt 4/5).

## After the pull

Summarise to Robert in the terminal only, facts first, with what was not verified. For deeper frame-level analysis
point `capture_summary.py` at `decoded/` only after testing that it accepts the layout (not verified). Record counts
(not ids) in the backlog task with `--append-notes` if Robert agrees.
