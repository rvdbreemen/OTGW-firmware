# OTGW32 web UI: PIC-only or confusing items, keep / hide / reword (TASK-3121, read-only spec)

Author: otgw-ux-designer, 2026-12-03 21:xx. Read at origin/dev 220b5796e. Earlier review: `OTGW-field-data/_comms/ux-webui-otgw32-newcomer-check.md` (2026-11-27, fake OT-Direct device). This list re-checks every item against the code now. No screen was run again; no real unit.

| # | Item | State at origin/dev | Recommendation |
|---|---|---|---|
| a | Bypass rows (open now, auto, relay fitted) | Hidden: `SET_HIDE_ROW` has `otdopenbypass`, `otdautobypass`, `otdhasbypassrelay` (v2.js:4790). Help texts reworded ("not the thermostat bypass relay"). | Keep as is. Close. Changed by TASK-3877 (Robert, 2026-12-26): the first two are shown, because the gateway now sends them; relay fitted stays hidden. |
| b | "PIC temperature sensor" | Hidden on a non-PIC board (`boardHidesKey`, v2.js:2241). | Keep hidden. |
| b2 | "Boot commands" rows (`otgwcommandenable`, `otgwcommands`) | Hidden on a non-PIC board (v2.js:2243). The task note from 2026-11-29 still lists this as open; the code and `otd-board-hints-3121.test.mjs:48` already cover it. | Keep hidden. Tick the AC. The task note is stale. |
| c | Command bar placeholder "Command, e.g. PS=1, TT=20.5, GW=1" (v2.html:527, `cmd_ph` v2.js:539) | Unchanged. My 2026-11-27 finding assumed PS=1 is PIC only. It is not: OT-Direct emulates the PS=1 summary (`OTDirect.ino:160-162, 1149-1159, 2601`, TASK-1800). | Keep the placeholder. Retract my earlier "reword" proposal. |
| d | Advanced nav subtitle "pic . debug . files . system" | Reworded on OT-Direct: key `h_home.nav_advanced_sub_otd` ("debug . files . system"). | Keep. |
| e | S0 counter, GPIO outputs, LED blink | GPIO outputs group hidden when `has_output_pin === false`; S0 pin shows "not set" (saved as -1); LED label "Blink status LED" with a board-specific help. | Keep. One check left: S0 group on a board with no S0 pad. Hide the group like outputs if the firmware reports no S0 pad, else keep "not set". Needs a `device/info` field from the firmware side; not worth a field for 2.0.0. Keep as is. |
| f | Nowhere says "not available on this board" | OT-Direct category line "Not available on this board: PIC firmware updates and Bluetooth sensors." exists. | Keep. |
| g | Monitor tab "OT Support" and the "PS=1 summary mode" chip | Chip hidden by default. Not seen as a screen on OT-Direct. | Keep; check with a real OT-Direct unit when the bench-tester has one up. |

Result: nothing left to change for 2.0.0 in TASK-3121 by this review. AC1 and AC2 can be ticked for b2 and c by the owner (otgw-webui) with the evidence above (code references, test name); the owner runs the tests for the tick. Not verified: screens (not run again), a real OTGW32.
