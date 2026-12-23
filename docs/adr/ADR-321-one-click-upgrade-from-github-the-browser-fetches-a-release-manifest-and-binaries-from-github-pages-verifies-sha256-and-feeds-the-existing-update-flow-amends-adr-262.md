---
id: "ADR-321"
title: "One-click upgrade from GitHub: the browser fetches a release manifest and binaries from GitHub Pages, verifies SHA-256 and feeds the existing /update flow (amends ADR-262)"
status: "Accepted"
date: "2026-12-03"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-262"
  - "ADR-341"
  - "ADR-362"
topics:
  - "firmware update"
  - "one-click upgrade"
aliases:
  - "one-click GitHub upgrade"
  - "release manifest"
components:
  - "web UI update page"
  - "release flow"
symbols:
  - "updPickNewer"
  - "run"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-321 One-click upgrade from GitHub: the browser fetches a release manifest and binaries from GitHub Pages, verifies SHA-256 and feeds the existing /update flow (amends ADR-262)

## Status

Accepted, 2026-12-03. Amends ADR-262 (the browser may also fetch release files, from the repository's GitHub Pages
site). Guideline-level (ADR-080): the checks are the web UI tests and the bench run of the implementation tasks; no
`evaluate.py` gate. Robert chose option A by DM on 2026-12-03: reply "A" (message 1578183021792591953) to the
question message 1578182078833360968, relayed by the coordinator at 23:58.

Requirements from Robert van den Breemen (maintainer), interactive, relayed by the coordinator on 2026-12-03:
- 23:19: "Can you make it so you can do an oneclick github upgrade? So when it detects there is a new release on
  Github? If so, than you should be able to do a one-click upgrade. Also in the settings there should be a option to
  enable beta releases too."
- 23:21: "Ik heb reeds een OTA upgrade methode, kijk vooral naar ESP web tools voor ideeen om mijn methode te
  verbeteren."
- 23:31: "Make sure you can do upgrade directly from github, but don't remove manual binary upload."
- 23:57: "De update pagina blijft altijd alleen engels."

## Status History

status_history:
  - date: 2026-12-03
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert's one-click upgrade request (23:19, 23:21, 23:31)"
    changed_via: adr-kit
  - date: 2026-12-03
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: Robert van den Breemen (maintainer), DM reply 'A' (1578183021792591953 to question 1578182078833360968), relayed by the coordinator 2026-12-03 23:58
    changed_via: adr-kit lifecycle

## Context

Terms: OTA (over-the-air update); CDN (content delivery network); ESP (Espressif, the chip maker; ESP Web Tools is its web flasher); POST (the HTTP POST method); RAM (random-access memory); RTC (real-time clock memory, which survives a reboot); CORS (Cross-Origin Resource Sharing, the browser rule that a page may read a response
from another site only when that site sends `Access-Control-Allow-Origin`); ACAO (that header); UI (user interface);
PSRAM (pseudo-static RAM, the external memory chip); TLS (Transport Layer Security); CSRF (cross-site request forgery);
SHA-256 (the hash in SHA256SUMS); USB (Universal Serial Bus).

What exists (2.x, origin/dev 70f0d17af; lines opened by the architect unless marked):
- ADR-262: the browser checks `api.github.com/.../releases` and shows a header chip that links to the release page
  (`src/OTGW-firmware/data/v2.js:9239-9296`, read by an Explore agent). The beta setting already exists:
  `updatecheckbeta` (`restAPI.ino:4336`, `settingsHelp.h:70`, off by default, Explore agent).
- The /update page runs one install flow: handover to the safeboot updater, upload, boot, settle, filesystem, verify
  (`src/OTGW-firmware/webui/update.html:366-368`; upload `:427-433` posts field `firmware` to `/update`). It reads a
  flash zip or two loose `.bin` files, checks image content and sizes (`:159`, `:190-212`) and refuses with a USB text
  when the partition layout differs or there is no safeboot (`:668-672`, Explore agent). It checks no SHA-256.
- POST `/update` needs Basic Auth only (`OTGW-ModUpdateServer-esp32.h:594-597`); a firmware upload is refused on the
  main app and goes through safeboot (`:742-746`). Settings survive a filesystem write through the ADR-233 RTC snapshot.
- `scripts/ota_flash.py` uses the same endpoints (Explore agent).
- Release assets: SHA256SUMS covers the flash zip, merged-full, elf and safeboot bin, not the loose `.ino.bin` and
  `.littlefs.bin`, which are not uploaded loose (`scripts/beta_publish.py:153-178`, TASK-3116; Explore agent).

Measured on 2026-12-03 23:2x-23:5x with curl and `Origin: http://192.168.1.20` on v2.0.0-beta.522:
- `github.com/.../releases/download/...`: 302, no ACAO.
- Its target `release-assets.githubusercontent.com`: 200, no ACAO.
- `api.github.com/.../releases/assets/<id>` with `Accept: application/octet-stream`: 302 with `ACAO: *`, to the same
  host without ACAO.
- GitHub Pages (`*.github.io`): `Access-Control-Allow-Origin: *` (esphome.github.io 200, rvdbreemen.github.io 404 page).
- jsDelivr: `access-control-allow-origin: *`.
So a page on the gateway cannot read a GitHub release asset; it can read a file on GitHub Pages. Confirmed in a real
browser by otgw-ux-designer (headless Chrome 158 from an http origin, `docs/design/oneclick-update-research-and-tests.md`,
commit 5f3542106): release URLs and the API asset endpoint fail; the release list, raw.githubusercontent.com and
github.io answer with ACAO *. A smoke test against the real Pages site stays an acceptance criterion (C1).

The web UI runs on `http://<gateway>`, not a secure context, so `crypto.subtle` (the browser's SHA-256) is missing: a
small JavaScript SHA-256 is needed (absent on http://LAN-IP, present on localhost, so tests must not run on localhost
only; otgw-ux-designer measured it). His reuse research compared js-sha256 1.1.0, @noble/hashes 2.4.0 and hash-wasm
4.13.0 (all MIT) with a hand-written streaming one (about 1.2 KB gzipped) checked against NIST vectors; the choice
is made in the UI task.

## Decision

Option A (Robert, DM reply "A"): every 2.x release also publishes, on the repository's GitHub Pages
site, the app image, the filesystem image and a small manifest; the web UI fetches them from there, checks each
file's SHA-256 against the manifest, and hands the bytes to the existing /update install flow. The gateway makes no
outbound request and its endpoint contract does not change.

1. **Manifest per release** (idea from ESP Web Tools' `manifest.json`): version, tag, prerelease flag, and per file the
   name, size, SHA-256 and role (`app`, `fs`), plus `partition_layout` and `needs_usb_from` (the oldest running version
   that cannot take this release over WiFi). A `channels.json` names the newest stable and the newest beta.
2. **The UI never guesses from file names:** it installs only what the manifest lists, after the size and SHA-256
   match. A mismatch stops before the handover, with the manual path offered.
3. **Same install flow:** the GitHub source fills the same `c.app` and `c.fs` buffers the file chooser fills today and
   calls the same `run()`. The manual zip and bin chooser, `ota_flash.py` and the curl path stay exactly as they are.
4. **Offer rules:** only a newer version of the running major line (ADR-262's `updPickNewer`); never an older one;
   betas only with `updatecheckbeta` on (label "Show beta releases") or when a beta runs; a release whose
   `needs_usb_from` or layout does not fit the unit is shown with the USB text and no install button.
5. **One confirm dialog** names the version, the download size and what is kept (settings, through ADR-233) before
   anything is sent; the install itself keeps ADR-056's admin protection.
6. **Release flow:** the publish script writes the files and manifest to the Pages branch and checks the published
   SHA-256 values before the release is announced; a release without them is refused by a gate in the script. Only
   the newest releases per channel are kept there.
7. **What Pages holds:** release images and manifests only. No settings, no secrets, no per-user or per-device data.
   Turning GitHub Pages on for the repository, or pushing its branch, is an outward-facing action on the public
   repository: it needs Robert's explicit yes for that one action, through the coordinator, before anyone does it.
8. **Settings backup:** before the handover the UI reads the settings once (`/api/v2/settings`) and offers them as a
   file download, kept in the browser only; the ADR-233 snapshot stays the mechanism that keeps them on the gateway.
9. **Fallback:** when the manifest is missing or unreadable, the UI shows option C (link to the release page, then the
   manual chooser).

## Alternatives Considered

- **B: the gateway downloads over HTTPS.** Rejected for now: TLS only on PSRAM boards (ADR-218); the main app cannot
  write its own app slot (`OTGW-ModUpdateServer-esp32.h:742-746`), so the safeboot updater would need a TLS client,
  which changes safeboot (one USB flash per unit); supersedes ADR-262; no-PSRAM units get nothing.
- **C: open the release page, the user downloads and chooses the file.** Kept as the fallback, but it is not "directly
  from GitHub" (Robert 23:31).
- **jsDelivr as the source.** Rejected: a third-party CDN, and it serves repository files, not release assets.
- **A USB flash page with Web Serial (ESP Web Tools / esptool-js).** Not part of this decision: a different route,
  Chromium browsers only; a possible second plan item for the "needs USB" case.

## Consequences

**Benefits**
- One click from the update notice to an installed, verified release on every unit, with no firmware change.
- SHA-256 is checked end to end, which today's manual path does not do.

**Trade-offs and risks**
- *Risk:* the Pages step is forgotten for a release. *Mitigation:* a gate in the publish script; the UI falls back to
  the release-page link (C).
- *Risk:* the manifest and the binaries come from the same GitHub account; the SHA-256 proves integrity, not origin.
  *Mitigation:* the same trust as today's release page; signing is out of scope.
- *Risk:* the JavaScript SHA-256 over about 3 MB is slow on a weak phone (estimate: seconds). *Mitigation:* progress
  shown; measured in the web UI test.
- *Cost:* GitHub Pages guidance (soft limits, not checked against GitHub's current page in this session): about 1 GB
  per site and 100 GB traffic a month; about 3 MB per release.
- *Estimate:* update.html grows by a few KB (manifest fetch, SHA-256, one dialog); no firmware RAM or flash change.

## Open Questions

- [x] Robert: option A, B or C. — **Answered** 2026-12-03 by Robert van den Breemen, DM reply "A"
  (1578183021792591953 to 1578182078833360968), relayed by the coordinator 23:58.
- [x] Language of the new /update sentences. — **Answered** 2026-12-03 by Robert van den Breemen, interactive 23:57,
  relayed by the coordinator: "De update pagina blijft altijd alleen engels." The /update page stays English only; the
  beta setting in the settings UI stays translatable (ADR-219).
- [x] Browser smoke test. — **Answered** 2026-12-03: moved to the UI task as an acceptance criterion (real-browser
  fetch() from a gateway page against Pages); the decision rests on the measured headers.

## Related Decisions

- **ADR-262**: amended; the browser also fetches release files from GitHub Pages. The gateway still makes no request.
- **ADR-191, ADR-233, ADR-056**: the safeboot route, the settings snapshot and the admin protection are reused as is.

## References

- Plan: `OTGW-field-data/_comms/oneclick_upgrade_plan_2026-12-03.md`.
- UX draft: `docs/design/oneclick-update-ux-draft.md` (otgw-ux-designer, 9a97810e7).
- ESP Web Tools: https://github.com/esphome/esp-web-tools (manifest idea; source not re-read by the architect).
