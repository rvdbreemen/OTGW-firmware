---
id: "ADR-361"
title: "The web UI fonts load from the OTGW site, with the system fonts as fallback (amends ADR-318 and ADR-362)"
status: "Accepted"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-190"
  - "ADR-215"
  - "ADR-316"
  - "ADR-318"
  - "ADR-362"
topics:
  - "web-ui"
  - "littlefs"
  - "privacy"
  - "third-party-services"
  - "fonts"
aliases:
  - "web fonts from the OTGW site"
  - "remote fonts"
  - "TASK-3570"
components:
  - "Web UI design tokens (ds-tokens.css)"
  - "Web UI page harness (tests)"
symbols:
  - "--font-sans"
  - "--font-mono"
  - "FONT_ORIGIN"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-361 The web UI fonts load from the OTGW site, with the system fonts as fallback (amends ADR-318 and ADR-362)

## Status

Accepted, 2026-12-18 (Robert, interactive, 12:38: "Accept ADR-361").

Decision maker: Robert van den Breemen (maintainer), interactive in the session that wrote this ADR (TASK-3570 notes):

- 2026-12-18, interactive, 10:23: "Plaats de fonts eventueel op de GitHub page erbij, zodat die daar vandaan gehaald
  kan worden." and "Mijn laatste opmerking is bedoeld dus als onderdeel van de OTGW site. Verplaats de fonts daarheen
  als dat ruimte bespaart."
- 2026-12-18, interactive, 11:19, to the question "(a) ophalen van de OTGW-site, met een verzoek naar GitHub bij elke
  keer dat de UI opent, of (b) systeemlettertypes, zonder netwerkverkeer?": "A) ophalen van OTGW-site met een terugval
  optie naar b) als er geen extern netwerk verkeer mogelijk is."

The agent recommended (b) for privacy; Robert chose (a) with (b) as fallback, knowing the request goes out on every
page load. This ADR records the design built on that answer; Robert accepted it on 2026-12-18, interactive, 12:38: "Accept ADR-361".

## Status History

```yaml
status_history:
  - date: 2026-12-18
    status: Proposed
    changed_by: "Agent: Claude (session 'Remote Telemetry landen en vertalingen')"
    reason: "TASK-3570, Robert's interactive answer 'A) ... met een terugval optie naar b)' at 11:19 on 2026-12-18"
    changed_via: adr-kit
  - date: 2026-12-18
    status: Accepted
    changed_by: "Robert van den Breemen (maintainer)"
    reason: "Robert, interactive 12:38 on 2026-12-18: 'Accept ADR-361'"
    changed_via: adr-kit
```

## Context

Terms: LittleFS (the flash filesystem that holds the web UI), KiB (1024 bytes), WOFF2 (the compressed web font
format), CORS (Cross-Origin Resource Sharing), OFL (SIL Open Font License 1.1).

- LittleFS is full. The build of b67ee4df3 reported 544 KiB of assets plus the 96 KiB runtime reserve
  (`build.py` `FS_RUNTIME_RESERVE_KIB`) in the 640 KiB partition; after TASK-3568 it is 520 KiB. A larger partition
  is not an option: the 4 MB flash is full (app0 95.4 % of 2368 KiB, safeboot 94.7 % of 960 KiB, build of 3cfc7b052)
  and a new table needs a USB migration of every unit (ADR-316).
- The web UI uses three OFL fonts: Inter 400 and 700 and JetBrains Mono 400, 69188 B as WOFF2. ADR-215 inlines them
  as base64 into `v2.html.gz`. Measured on the staged page: 236 KiB gzipped with the fonts, 167 KiB without.
- The OTGW site (`https://otgw.vandenbreemen.net`, repository rvdbreemen/OTGW-site, GitHub Pages) answers with
  `Access-Control-Allow-Origin: *` (measured with `curl -sI` on 2026-12-18), which a cross-origin font request needs.
- `ds-tokens.css` already declares fallback stacks (`--font-sans: 'Inter', Arial, Helvetica, sans-serif`,
  `--font-mono: 'JetBrains Mono', "Courier New", Consolas, monospace`) and `font-display: swap` on each face.

## Decision

1. **The fonts live on the OTGW site**, at `https://otgw.vandenbreemen.net/fonts/inter-400.woff2`, `inter-700.woff2`
   and `jetbrains-mono-400.woff2`, with their copyright lines and the OFL. The firmware no longer ships them:
   `src/OTGW-firmware/data/fonts/` is removed, so nothing is inlined and nothing reaches LittleFS.
2. **`ds-tokens.css` loads them from there** with `font-display: swap`. The browser shows the text at once in the
   fallback font and swaps to Inter or JetBrains Mono when the file arrives.
3. **Fallback (Robert's option b):** without internet, or when the site is blocked, the request fails and the text
   stays in Arial/Helvetica and Courier New/Consolas. Nothing waits for the font; no script is involved.
4. **Privacy, accepted by Robert:** on every page load without a cached copy the browser asks the OTGW site (GitHub)
   for the fonts, unasked. GitHub sees the user's public IP address and, because a font request is a CORS request, an
   `Origin` header with the gateway's local address (for example `http://` followed by the gateway's IP address). No cookies go with it. The
   page keeps its referrer policy: the firmware reads `Referer` as a fallback for its origin check
   (`restAPI.ino:355`, `FSexplorer.ino:669`), so a page-wide `no-referrer` is not used.
5. **ADR-318 and ADR-362 are amended:** besides the location services and the language packs chosen in the menu, the
   web UI makes this one automatic request, to the OTGW site, for the fonts only.
6. **Tests do not use the internet.** `tests/webui/lib/page-harness.mjs` answers requests to the font origin from
   copies in `tests/webui/fonts/`, or fails them (`fonts: 'offline'`); `tests/webui/fonts-online-3570.test.mjs` checks
   both paths and `tests/test_webui_pages.py` checks that no font is inlined and none ships on LittleFS.

## Alternatives Considered

- **(b) System fonts only.** Same space gain and no request; the UI looks a little different. The agent's
  recommendation; Robert chose (a) with (b) as the fallback.
- **Keep the fonts on LittleFS.** No room: the next web UI change would fail the build.
- **Fonts from the firmware repository's GitHub Pages** (the ADR-362 host). Possible; Robert named the OTGW site.
- **A larger LittleFS.** No free flash on 4 MB, and a USB migration of every unit (ADR-316).

## Consequences

- LittleFS gains about 69 KiB (measured on the next build, TASK-3570).
- Users without internet, and the first second of a page load, see the fallback fonts.
- A change of the fonts is now a change in the OTGW-site repository, not in the firmware. The firmware depends on
  those three paths staying in place.
- Until the OTGW-site change is merged, every gateway shows the fallback fonts.

## Open Questions

- The OFL asks that the licence text goes with the font files. The site (PRs #29 and #30, live since 2026-12-18) carries
  the copyright lines and a link to the OFL in fonts/README.md; adding the full licence text is open (no local copy was
  found, and downloading one needs Robert's yes).

## Related Decisions

- ADR-215 (one gzipped page, fonts inlined): fonts are no longer part of it.
- ADR-316 (partition table): why the partition is not grown.
- ADR-318, ADR-362: the third-party requests of the web UI; amended by point 5.

## References

- TASK-3570, TASK-3568.
- `src/OTGW-firmware/data/ds-tokens.css`, `tests/webui/lib/page-harness.mjs`, `tests/webui/fonts-online-3570.test.mjs`,
  `tests/test_webui_pages.py`.
