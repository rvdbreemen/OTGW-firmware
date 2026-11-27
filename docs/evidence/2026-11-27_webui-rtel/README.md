# TASK-3137 remote telemetry web UI (lane ba-rt2 on lane/telemetry-int): evidence, synthetic data

Screenshots from tests/webui/remote-telemetry-ui.test.mjs (OTGW_SHOT=<prefix>), headless Chrome against the fake device of tests/webui/lib/page-harness.mjs.

- question.png: the header question (chip, TASK-2937) opened, draft-2 approved text, No / Yes. Shown only when health.remote_telemetry.ask is true.
- card-on.png: Settings > System card: switch, status, last upload, gateway ID with Copy, consent date and text version, What is sent, deletion hint (fake ID a1B2c3D4e5; the red Telemetry offline chip is the fake health without svc).
- card-off.png: after the switch is turned off (source settings).
- nopsram-390.png: board without PSRAM at 390 px: disabled switch and the one-line reason.

Old vs new: `OTGW_DATA_DIR=<data dir of lane/telemetry-int 9fd3c6c12> node --test tests/webui/remote-telemetry-ui.test.mjs`: 4 fail, 1 pass; this tree: 5 pass. remote-telemetry-optin.test.mjs (15) and remote-telemetry-id-hint.test.mjs (4) pass with the new bodies (No: source prompt; Yes: consentVersion 1).
Not verified: a real device (firmware merge pending); NL, DE and EL carry the English consent text (only the English draft 2 is approved, ADR-302 decision 9).

## Added after otgw-ux-designer's review (telemetry_ux_review_2026-11-27.md)

- question-390-top.png, question-390-buttons.png, question-390-light.png: the open question at 390 px (starts at the top, scrolled to the buttons, light mode).
- card-light.png, nopsram-390-light.png: light mode. wizard-390.png: the wizard step at 390 px.
Fixed: question no longer opens scrolled to the bottom (focus preventScroll, scrollTop 0); dialog semantics (role, labelledby h3, aria-haspopup/controls); Esc and outside click close it as not now; Tab trap and focus return in "What is sent"; chip looks like a question (? mark, dotted underline); card title larger than the control label, Experimental badge; ISO consent date, hidden when off; Copy has an aria-label, 44 px and a status region; Telemetry offline is grey; disabled checkbox is described by the reason line.
Not changed (consent text, Robert's): the two optional text questions in the review go to Robert via the coordinator.
