---
id: "ADR-341"
title: "The GitHub update source offers a web-files-only repair of the running release when the web files do not match the firmware (amends ADR-321 item 4)"
status: "Accepted"
date: "2026-12-11"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-233"
  - "ADR-262"
  - "ADR-321"
topics:
  - "firmware-update"
  - "web-ui"
  - "filesystem"
aliases:
  - "Repair web files"
  - "fs mismatch banner"
  - "TASK-3383"
components:
  - "GitHub update source repair offer (webui/update.html)"
symbols:
  - "ghChoose"
  - "planFor"
  - "checkFsMismatch"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-341 The GitHub update source offers a web-files-only repair of the running release when the web files do not match the firmware (amends ADR-321 item 4)

## Status

Accepted, 2026-12-11. Guideline-level (ADR-080): checked by the host and browser tests of TASK-3383, no `evaluate.py` gate.

Guideline-level (ADR-080): checked by the host and browser tests of TASK-3383, no `evaluate.py` gate. It amends ADR-321 (Accepted) for one case; ADR-321 is not edited. Draft by otgw-webui (TASK-3383 AC5), taken over and checked by the architect; the coordinator gave the go on 2026-12-11. Acceptance is Robert's, by DM (Discord direct message) through the coordinator, before any code is written.

## Status History

```yaml
status_history:
  - date: 2026-12-11
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-11
    status: Accepted
    changed_by: Robert van den Breemen
    reason: "Robert, \"A: ja, onder voorwaarden\" (2026-12-11, interactive in the coordinator session, question 20, batch returned fourteen twenty-six to fourteen thirty): Repair web files only on match=false with the exact version and githash of the newest Pages release of the channel"
    changed_via: adr-kit lifecycle
```

## Context

Terms: UI (user interface), OTA (over-the-air update), USB (Universal Serial Bus), RTC (real-time clock slow memory of the ESP32-S3), API (application programming interface), REST (the gateway's web API), HTTP (Hypertext Transfer Protocol), GET (the HTTP read method), OTGW (OpenTherm Gateway, the product name in file names), SHA-256 (the hash ADR-321 uses to verify downloaded files), GitHub Pages (the static site of the repository that holds the release images and manifests, ADR-321 item 7).

A field report on 2026-12-10 (#beta-testing): after an update the main page showed the banner "firmware and filesystem do not belong together (firmware d4c9b7a, filesystem a16d813)". d4c9b7a is the firmware of public beta.584, a16d813 the filesystem of beta.581: the second step of an update, the web files, never finished. The tester recovered with a USB flash and a full erase. Facts from the code at origin/dev `8c029ba50` and from GitHub Pages:

- The banner comes from `checkFsMismatch()` (`src/OTGW-firmware/data/v2.js:2454-2462`), which shows it when `GET /api/v2/filesystem/hash-check` reports `filesystem_check.match === false`. Its link goes to `/update` with no hint what to do there.
- `hash-check` reports `fw_hash` (the running firmware's githash, `_VERSION_GITHASH`) and `fs_hash` (the githash stamped in the filesystem) (`restAPI.ino:4414-4418`). The update page stores the result as `s.fsMatch` and `s.fsHash` (`webui/update.html:392-393`).
- The one-click GitHub source picks a release with `ghChoose()` (`update.html:648-655`), which returns only a version newer than the running one (ADR-321 item 4). A unit that already runs the newest release reads "There is no newer release." (`:1020`), although the manifest of that release holds exactly the filesystem image it misses.
- The install engine can already write only the web files: `planFor()` sets `from: 'fs'` when the unit runs the release's version (`update.html:409-410`, "The unit already runs ... Only the web files will be installed."). Only the manual file chooser reaches that branch today. With `match === false` the page also shows a note that asks the user to choose the release files by hand (`:874`).
- The GitHub Pages manifest of beta.584 (`releases/v2.0.0-beta.584/manifest.json`, read 2026-12-11) has `githash` `d4c9b7a`, the reporter's firmware hash, channel `beta`, layout `safeboot3`, `needs_usb_from` 2.0.0-beta.522, and two files: `app.bin` 2,289,872 B and `fs.bin` 655,360 B. `channels.json` lists beta.584 as the newest beta and no stable release. So the reporter's unit met the githash, channel and `needs_usb_from` conditions of Decision 1 below; the layout fit is inferred (the unit reached beta.584 by OTA), not read from the unit.
- A filesystem write replaces `settings.ini` with the image's default. ADR-233 keeps `settings.ini`, the reboot counter and the reboot log in an RTC snapshot during every filesystem OTA, on the gateway (`OTGW-ModUpdateServer-esp32.h:303`). ADR-321 item 8 adds a browser download of the settings "before the handover"; a web-files-only run has no safeboot handover.

So a unit that runs the newest release with the web files of an older build has no one-click way back, although GitHub Pages holds the files it needs.

## Decision

The GitHub source on `/update` offers "Repair web files (<version>)" for exactly one case: the web files do not match and the unit runs the very build that GitHub Pages lists as the newest release of its channel. The repair writes only the web files, with the same confirm dialog and settings backup as a full update.

1. **When the offer appears.** All of these hold:
   - `ghChoose()` finds no newer release for the unit (item 4 unchanged: a newer release is offered as an update, which also repairs the web files);
   - `hash-check` reports `match === false`;
   - the newest release of the unit's channel (stable, or beta when betas are allowed by item 4) has the running version, and its manifest `githash` matches the running firmware's githash (`fw_hash`, the same value as the part after `+` in `fwversion`, for example `2.0.0-beta.593+da1afeb`, `version.h:16`, `restAPI.ino:3584`). The firmware hash has 7 characters and a manifest hash 7 to 40 (`scripts/release_manifest.py:74`), so they match when the shorter is a prefix of the longer. A build with the same version number but another githash (a local build) gets no offer;
   - the release fits the unit under the USB rules of item 4 (`needs_usb_from`, the partition layout).
2. **What Install does.** Only the web-files step of the existing engine (`planFor()` with `from: 'fs'`): no safeboot handover, no firmware upload. The SHA-256 of the downloaded image is checked as in ADR-321.
3. **When it is done.** Only when `hash-check` then reports `match === true` and `fs_hash` equals the manifest `githash`. A failure names the cause and offers Try again, like the other steps.
4. **Confirm and backup.** The confirm dialog of item 5 applies, with the size of the web-files image only. The settings download of item 8 runs before the web-files write (item 8 says "before the handover"; for the repair that moment is the web-files write). The ADR-233 snapshot protects `settings.ini` on the gateway as for every filesystem OTA.
5. **The banner.** The main-page banner link points to `update#github`, so the release check starts on arrival.
6. **Everything else in item 4 stays:** never an older version, betas only when allowed, and a unit with `match === true` and the newest version still reads "There is no newer release".

## Decision Contract

### Must

- Offer the repair only when all four conditions of Decision 1 hold, including the githash match.
- Write only the web files on that path, after the item 5 confirm dialog and the item 8 settings download.
- Report the repair as done only on `match === true` with `fs_hash` equal to the manifest `githash`.

### Must Not

- Offer an older version, or an equal version while `match === true`.
- Offer the repair when the running githash differs from the manifest `githash`.
- Start a safeboot handover or a firmware upload on the repair path.

### Exceptions

- None.

### Verification

- Host test in the style of the existing update-page tests (TASK-3383 AC4), red on origin/dev `8c029ba50` (no offer) and green on the fix:
  - `match === false`, same version and same githash: the offer appears, and `planFor()` gives `from: 'fs'`;
  - the same with another githash in the manifest: no offer;
  - `match === true` with the newest version: "There is no newer release";
  - a newer release exists: the normal update offer, not the repair;
  - on the repair path the item 5 confirm dialog and the item 8 settings read and download come before the `fs` phase starts; red when the repair goes straight to `from: 'fs'` without them (the bench line below cannot catch this, because ADR-233 restores `settings.ini` even when the browser download never ran).
- One browser test that asserts the offer text.
- Bench by otgw-bench-tester on a unit with a deliberately old filesystem: one click repairs it, `hash-check` reports `match === true`, and the settings survive.

## Alternatives Considered

- **Do nothing.** The user's way back stays the manual chooser or USB. Rejected: a half-finished update is the most likely way to meet this banner, and the tester ended at a USB flash with a full erase.
- **Keep item 4 and only improve the banner text**, so it tells the user to pick the web-files image of the release by hand (the note at `update.html:874` already says this on the update page). Smaller, no change to the offer logic. Rejected: the user has to find and download the right image, which is the step ADR-321 exists to remove.
- **Offer a reinstall on every equal version, also with `match === true`.** It would also cover a filesystem that is damaged but still reports a match. Rejected: it writes the filesystem when nothing is wrong, with the settings reset risk for no gain, and the page would offer it to every healthy unit.

## Consequences

**Positive:**

- A unit in the half-updated state recovers in one click, from the page that already verifies the SHA-256 of the files. No gateway change, no new endpoint.
- The repair downloads 655,360 B (`fs.bin` of beta.584, 0.63 MB) instead of 2,945,232 B (2.81 MB) for a full update (`app.bin` plus `fs.bin`), about 22 % of the download, and it skips the safeboot handover and its reboots.

**Negative:**

- One more offer state on the update page. Mitigation: the host tests of Verification cover each condition.
- The offer exists only while GitHub Pages still holds the running release (only the newest releases per channel are kept, ADR-321 item 6). Mitigation: a unit on an older build gets the normal update offer, which writes the web files as well.
- A repair is a filesystem write, with the same residual risk as any filesystem OTA: ADR-233 keeps `settings.ini` only when it fits the RTC snapshot. Mitigation: the item 8 browser download runs first.

## Open Questions

- [x] Robert: accept this amendment of ADR-321 item 4 (A), keep item 4 and only reword the banner (B), or offer a reinstall on every equal version (C). Answer "A: ja, onder voorwaarden" (2026-12-11, interactive in the coordinator session, question 20, batch returned between 14:26 and 14:30, relayed by the coordinator). The conditions are those of Decision 1: `match === false` and the exact version and githash of the newest Pages release of the channel. TASK-3383 AC1 now reads "version and githash" (2026-12-11). Builder: otgw-webui. The status change to Accepted is applied on its own with his words; no code is written before it (TASK-3383 AC5).

## Related Decisions

- **ADR-321** (amended): item 4 gets the repair as its one exception; item 8's download moment is the web-files write for the repair. Items 5, 6, 7 and 9 are unchanged.
- **ADR-262**: the release check from the browser, unchanged.
- **ADR-233**: the RTC snapshot that keeps `settings.ini` during a filesystem OTA.
- **ADR-056**: the admin protection of the install, unchanged.

## References

- TASK-3383 (update: a web-files-only repair through the GitHub source).
- Draft by otgw-webui, 2026-12-11 (facts read on its lane `wt-ba-3384` at 5ac5a97d6; re-read here on origin/dev `8c029ba50`).
- `src/OTGW-firmware/webui/update.html:392-393`, `:401-410`, `:648-655`, `:874`, `:1019-1020`; `src/OTGW-firmware/data/v2.js:2454-2462`; `src/OTGW-firmware/restAPI.ino:3584`, `:4414-4418`; `src/OTGW-firmware/version.h:16`; `src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h:303`; `scripts/release_manifest.py:74`.
- GitHub Pages documentation: https://docs.github.com/en/pages
