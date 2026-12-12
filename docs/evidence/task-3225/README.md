# TASK-3225 AC1 evidence: Remote telemetry card on a phone, before and after

AC1: "At 320 and 375 px the Status, Gateway ID and Consent rows use one layout pattern (screenshots before and after, en/de/nl)".

## What ran

One headless Chrome run, 2026-12-12, one page at a time through `tests/webui/lib/page-harness.mjs` (script: `shots3225.mjs`, in this folder). Start check: CPU 84 %, free RAM 6.4 GB, commit charge 53.8 %, no build lock, `chrome-run.lock` taken and removed. Each run opens Settings > System, scrolls to the Remote telemetry card with telemetry on and connected, and measures the three rows (Status, Gateway ID, Consent), the Experimental badge and the "What is sent" link.

- **before** = the current web UI data directory with only the TASK-3225 `v2.css` hunk of `ca7d0aa62` reversed. `diff -rq` of the whole data directory against the worktree shows `v2.css` as the only difference. The diff is `v2.css-before-vs-after.diff` (rows go from flex-wrap to a two-column grid, badge `.7rem` to `.75rem`, link `min-height` 36 to 44).
- **after** = the worktree data directory at `b131d2225` (contains `ca7d0aa62`).
- Seven pages per run: 320 px en, nl, de, 375 px en, nl, de, and 320 px en with a gateway ID shown (`k3x7qd2m4a`, synthetic). Each page in dark and light theme: 28 PNGs plus `before-facts.json` and `after-facts.json`.
- Data is synthetic (the harness mock API). No real device, no real telemetry id.

## Result

| Page | before: values start at x | before: badge px | before: link px | before pattern | after: values start at x | after: badge px | after: link px | after pattern |
|---|---|---|---|---|---|---|---|---|
| 320 en | 141, 33, 33 | 11.2 | 36 | fail | 141, 141, 141 | 12 | 44 | ok |
| 375 en | 141, 33, 33 | 11.2 | 36 | fail | 145, 145, 145 | 12 | 44 | ok |
| 320 nl | 141, 33, 33 | 11.2 | 36 | fail | 141, 141, 141 | 12 | 44 | ok |
| 375 nl | 141, 33, 33 | 11.2 | 36 | fail | 145, 145, 145 | 12 | 44 | ok |
| 320 de | 141, 33, 33 | 11.2 | 36 | fail | 141, 141, 141 | 12 | 44 | ok |
| 375 de | 141, 33, 33 | 11.2 | 36 | fail | 145, 145, 145 | 12 | 44 | ok |
| 320 en, ID shown | 141, 33, 33 | 11.2 | 36 | fail | 141, 141, 141 | 12 | 44 | ok |

"Values start at x" is the left edge of the Status, Gateway ID and Consent value, in that order. Before, Status sits beside its label while Gateway ID and Consent drop under theirs (the mixed pattern of the AC). After, all three sit at one x. `pattern` is the harness check: values right of label, same x, badge at least 12 px, link at least 44 px, no sideways scroll. Before: 0 of 7 pages ok. After: 7 of 7 ok. Page errors (exceptions): 0 in both runs. No sideways scroll in either run (scrollWidth equals viewport width, 305 and 360 with the headless scrollbar).

Screenshots looked at: `before-320-de-noid-dark.png` (Gateway ID text under its bare label, Status beside), `after-320-de-noid-dark.png` (the three labels in one column, values in one column, German text wraps inside the value column), `after-320-en-id-light.png` (ID and Copy button in the value column, light theme).

## NOT measured

- A real phone (touch targets, font rendering, real scrollbar width). Headless Chrome only.
- Greek: the three row labels in el were not in this run.
- Widths other than 320 and 375 px, and the bench unit's real data.
- Whether the nl and de wording reads well (no native review).
