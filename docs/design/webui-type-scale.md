# Type scale of the v2 web UI

Status: written by the UX designer, reviewed by the architect (TASK-2961, 2026-12-31). The work on the page is TASK-3996.
Origin: finding F14 of `docs/reviews/2026-11-20_ux-heuristic-v2-webui/README.md`.

## Why

`v2.css` sets a font size in 231 places, with 50 different values. 66 of them are below 12 px, the smallest is 8 px
(counted on `dev`, 2026-12-31). `v2.js` sets a size in 113 more places, 21 of them below 12 px, the smallest
9.5 px. Most of those are in the SAT setup steps, which a new user has to read.

WCAG sets no minimum size, so this is not a WCAG failure. It is a choice for people who read the page on a phone and
for older users.

`ds-tokens.css` already has a type scale, `--fs-display` to `--fs-caption`. No rule uses it. So this is no new
scale: it keeps those names and sizes, adds a floor, and says when each step is used.

## The scale

| Token | Size | Use |
|---|---|---|
| `--fs-display` | 1.75rem (28 px) | the main number of a card |
| `--fs-h2` | 1.375rem (22 px) | page title, second number of a card |
| `--fs-h3` | 1.125rem (18 px) | card title |
| `--fs-body`, `--fs-input` | 1rem (16 px) | body text, input fields |
| `--fs-sm` | .875rem (14 px) | text in cards and tables, buttons, labels of settings |
| `--fs-xs` | .8125rem (13 px) | hints and help text |
| `--fs-xxs` | .75rem (12 px) | **the floor**: labels, tags, badges, units, times, table heads |
| `--fs-caption` | .6875rem (11 px) | only for the exceptions below |

There are four steps below body size: `sm`, `xs`, `xxs` and `caption`.

Rules:

1. Text that a user must read is at least 12 px. When in doubt, it is text that a user must read.
2. Sizes are in `rem`, not in `px`. A `px` size ignores the font size that a user sets in the browser. The tokens
   are in `px` today and change to the `rem` values above.
3. A rule in `v2.css` and a style that `v2.js` writes take their size from a token. A larger number than
   `--fs-display` (the dial on Home, the temperature in System view) may have its own size.
4. A smaller size is no way to make text fit. Shorten the text, let it wrap, or give it more room.
5. An input field is 16 px. Safari on iOS zooms the page when a smaller field gets the focus.
6. Uppercase, muted colour and the mono font make small text harder to read. Do not use them below `--fs-xxs`, except
   for the text of a drawing in the table below.

## What may stay below 12 px

| What | Smallest | Why |
|---|---|---|
| A sign that is not read as text: the `i` in the help button, the dot of a changed setting, the arrow of a menu or a sorted column, the sign in a legend dot | none | It is a drawing. The button or the row has its own name, for a screen reader too. |
| Text inside a drawing that scales with the screen (System view, connection map, graphs) | 11 px **as shown on the screen** | The size in the file says nothing: System view is 800 units wide, so 20 units are about 8 px on a phone. When it gets smaller than this, the same value has to be on the page as normal text. On Home the row of chips under the drawing does that for six values, but not yet for modulation, the room setpoint and ΔT. |

The graph on the Monitor page is at 10.5 px on a phone today (`GPHONE.px` in `v2.js`). It goes to 11 px. The numbers in
the message matrix are no exception: with 8 columns on a phone, 12 px should fit in a cell. TASK-3624 measures that at
320 px before this scale is applied.

Nothing else is an exception. In particular these are text that a user must read, although they look like
decoration: the source tag on a SAT tile ("SAT → boiler"), the REBOOT badge, the tag and the address of a BLE
sensor, the counts in the settings menu, and `v2` next to the name of the gateway.

## How to get there

Two steps, each a change of its own:

1. **The floor.** All sizes below 12 px, in `v2.css` and in `v2.js`, go to `--fs-xxs`, or to `--fs-caption` when they are
   in the table above. The search field of the language menu and the select of the BLE sensors go to `--fs-input`.
   This is the step that helps users. Check at 320, 375, 768 and 1280 px, in English, German and Greek, and once with
   a browser font size of 20 px instead of 16, that nothing is cut off and that the page does not scroll sideways.
   It also adds modulation, the room setpoint and ΔT to the chips on Home.
2. **The other sizes.** The rules from 12 px up go to the nearest step. Exactly between two steps (55 places,
   mostly 12.5 px) means up: the text must not get smaller. This makes the page calmer and `v2.css` simpler. It can wait.

## The check

The drift gate of ADR-091 does not look at sizes: it only reports a class without a CSS rule. It stays green when
somebody writes `font-size:8px`. So step 1 also adds a check to `evaluate.py`, with its own function and its own list.
The class check and ADR-091 do not change.

- it fails on a font size below `.75rem` or `12px` in `v2.css`, in a `style=` of `v2.html` and in HTML that
  `v2.js` makes, in `font-size:` as well as in the short form `font:`;
- it fails on a font size in `em`, because the file does not say how large that is;
- it has a list of exceptions, each with a reason from the table above;
- it is first shown red on the old `v2.css`.

A size inside a drawing (also the attribute `font-size="11"`) cannot be judged from the file. For those the browser test
measures the size on the screen.
