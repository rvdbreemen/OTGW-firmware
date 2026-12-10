# TASK-3369: Remote telemetry card hidden on a board without PSRAM

Synthetic data only (no real telemetry id; the ID a1B2c3D4e5 on the PSRAM board is a made-up test value).
Settings > System, English, the web UI served by `tests/webui/lib/page-harness.mjs` against a fake device.

- `before-*` = origin/dev 034f45d48 (TASK-3214: the card shows its title and a no-PSRAM notice).
- `after-*` = this change (no card on a board without PSRAM).
- `*-nopsram-*` = health `remote_telemetry.psram:false`; `*-psram-*` = `psram:true` (nothing changes there).
- `before-facts.json` / `after-facts.json`: what the page holds, and a SHA-256 of the card's HTML on the PSRAM board
  (identical before and after at 390 dark, 390 light and 1280 dark).

Reproduce: `node docs/evidence/task-3369/shots.mjs <outdir> after`, and for "before"
`OTGW_DATA_DIR=<data dir of origin/dev 034f45d48> node docs/evidence/task-3369/shots.mjs <outdir> before`.
