# TASK-3137 remote telemetry web UI (lane ba-rt2 on lane/telemetry-int): evidence, synthetic data

Screenshots from tests/webui/remote-telemetry-ui.test.mjs (OTGW_SHOT=<prefix>), headless Chrome against the fake device of tests/webui/lib/page-harness.mjs.

- question.png: the header question (chip, TASK-2937) opened, draft-2 approved text, No / Yes. Shown only when health.remote_telemetry.ask is true.
- card-on.png: Settings > System card: switch, status, last upload, gateway ID with Copy, consent date and text version, What is sent, deletion hint (fake ID a1B2c3D4e5; the red Telemetry offline chip is the fake health without svc).
- card-off.png: after the switch is turned off (source settings).
- nopsram-390.png: board without PSRAM at 390 px: disabled switch and the one-line reason.

Old vs new: `OTGW_DATA_DIR=<data dir of lane/telemetry-int 9fd3c6c12> node --test tests/webui/remote-telemetry-ui.test.mjs`: 4 fail, 1 pass; this tree: 5 pass. remote-telemetry-optin.test.mjs (15) and remote-telemetry-id-hint.test.mjs (4) pass with the new bodies (No: source prompt; Yes: consentVersion 1).
Not verified: a real device (firmware merge pending); NL, DE and EL carry the English consent text (only the English draft 2 is approved, ADR-302 decision 9).
