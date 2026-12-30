---
id: "ADR-362"
title: "Language packs that do not fit on LittleFS are fetched by the browser from GitHub Pages, after the user chooses them (amends ADR-219 and ADR-318)"
status: "Accepted"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-219"
  - "ADR-220"
  - "ADR-221"
  - "ADR-262"
  - "ADR-318"
  - "ADR-321"
  - "ADR-401"
  - "ADR-428"
  - "ADR-436"
topics:
  - "web-ui"
  - "i18n"
  - "littlefs"
  - "privacy"
  - "third-party-services"
aliases:
  - "remote language packs"
  - "online language packs"
  - "i18n packs on GitHub Pages"
  - "TASK-3566"
components:
  - "Web UI language loader"
  - "Build staging of language packs"
  - "Release flow Pages step"
symbols:
  - "I18N_REMOTE"
  - "I18N_PAGES"
  - "i18nInitialLang"
  - "loadRemotePack"
  - "read_pack_list"
  - "read_remote_packs"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-362 Language packs that do not fit on LittleFS are fetched by the browser from GitHub Pages, after the user chooses them (amends ADR-219 and ADR-318)

## Status

Numbering: written and accepted as ADR-360; renumbered to ADR-362 on 2026-12-18 before its first push, because origin/dev had meanwhile used ADR-360 for another decision (930271532). Robert's acceptance below refers to this decision.

Accepted, 2026-12-18.

Amended by ADR-428 (Accepted 2026-12-27): point 4 changes; without an own choice the page follows the browser language, also for a remote pack, and an own choice is stored at once.

Decision maker: Robert van den Breemen (maintainer). His answers, quoted verbatim, both interactive in the session that
wrote this ADR (TASK-3565 and TASK-3566 notes):
- 2026-12-18, interactive, 01:00: "C", to the question how to make room for language packs. Option C (paraphrased
  here): packs not on LittleFS, fetched by the browser from GitHub Pages as in ADR-321, no offline use. Rejected: A (repartition, needs a full USB reflash of every unit), B (a smaller runtime reserve without a measurement),
  D (hold Italian until there is room).
- 2026-12-18, interactive, 01:08: "A", to the consent question and to the plan. Option A (paraphrased here): only after
  a deliberate choice in the language menu; the automatic choice uses local packs only; the menu marks Italian as
  online. Rejected: B (also automatic
  for an Italian browser), C (only while the update check is on).

This ADR records the design built on those two answers.
- 2026-12-18, interactive, 10:04: "Ja", to the question "Zet ik ADR-362 op Accepted?". Accepted on that answer.

## Status History

```yaml
status_history:
  - date: 2026-12-18
    status: Proposed
    changed_by: "Agent: Claude (session 'Remote Telemetry landen en vertalingen')"
    reason: "TASK-3566, from Robert's interactive answers 'C' (01:00) and 'A' (01:08) on 2026-12-18"
    changed_via: adr-kit
  - date: 2026-12-18
    status: Accepted
    changed_by: "Agent: Claude (session 'Remote Telemetry landen en vertalingen')"
    reason: "Robert, interactive 10:04: 'Ja' to 'Zet ik ADR-362 op Accepted?'"
    changed_via: adr-kit
```

## Context

Terms: LittleFS (the flash filesystem that holds the web UI), KiB (1024 bytes), CORS (Cross-Origin Resource Sharing),
ACAO (the `Access-Control-Allow-Origin` header), UI (user interface), OTA (over-the-air update).

ADR-219 ships English built into `v2.js` and every other language as a pack on LittleFS; ADR-221 lets those packs be
gzipped. The LittleFS partition is 640 KiB (`partitions_otgw_esp32.csv`, `spiffs 0x350000 0xA0000`), and `build.py`
refuses an image whose assets plus a 96 KiB runtime reserve exceed it (`build.py:1022`, `FS_RUNTIME_RESERVE_KIB = 96`).

Measured on 2026-12-18:
- every dev build since 2026-12-07 logs `LittleFS minimum image size: 540 KiB` (`build/logs/latest.log` of 12 worktrees,
  githashes fcf71e6 to 886f93f). 540 + 96 = 636 of 640 KiB: 4 KiB headroom;
- the Italian pack (TASK-3565), `it.json.gz`, is 38 565 bytes. The build at 4724e7f4c failed with
  `LittleFS budget exceeded: assets need 584 KiB + 96 KiB runtime reserve = 680 KiB, partition is 640 KiB (40 KiB over)`.

So every new language breaks the build, whatever its size. The app partition is at 94.7% (`Flash: 931247 bytes from
983040`), so there is nothing to move from the app to the filesystem, and a changed partition table needs a full USB
reflash of every unit (the table's own comment, `partitions_otgw_esp32.csv:15-16`).

The firmware repository already publishes every 2.x release on its GitHub Pages site (ADR-321): `channels.json` and
`releases/<tag>/` with the images and `manifest.json`, written by `scripts/beta_publish.py` and
`scripts/release_stable_manifest.py` through `scripts/release_manifest.py`. Only the newest release per channel is kept
(`release_manifest.py`, `publish`). GitHub Pages answers with `Access-Control-Allow-Origin: *` (ADR-321, measured
2026-12-03), so a page on `http://<gateway>` can read it.

Remote telemetry (opt-in beta units, 2026-12-18) shows units in NL (8), GB (2), DE (1) and IT (1). The Dutch units are
the largest group; their pack must keep working without internet.

## Decision

1. **Which packs are where.** `i18n/packs.json` lists every pack exactly once, as `{"local": [...], "remote": [...]}`.
   Local packs (now nl, de, el) stay on LittleFS as ADR-219 and ADR-221 say. Remote packs (now it) are not in the image.
   The build refuses a pack file that is not listed, a listed pack without a file and a pack listed twice
   (`scripts/webui_pages.py:101` `read_pack_list`, `:128` `stage_i18n_packs`). A new language starts as remote; moving
   one to local is a choice against the LittleFS budget.
2. **Where remote packs are published.** The release flow writes each remote pack, byte for byte as committed at the
   release's commit, to `releases/<tag>/i18n/<lang>.json` on the Pages branch, next to the images
   (`scripts/release_manifest.py:148` `read_remote_packs`, `:170` `publish`). The publish gate re-reads them and refuses
   a missing pack or one that is not a JSON object (`:200` `verify_published`). `scripts/check_pages_release.py` checks
   that the served pack equals the committed one (`:65` `remote_packs`, gate `MUT_I18N`).
3. **Which pack the browser fetches** (`v2.js:2182` `loadRemotePack`), in this order, stopping at the first that loads:
   - `https://rvdbreemen.github.io/OTGW-firmware/releases/v<running version>/i18n/<lang>.json`, the running version
     taken from `/api/v2/device/info` `fwversion` without its `+build` part;
   - the same path at the tags that `channels.json` names for beta, then stable (an alpha build, or a release that is no
     longer the newest, has no folder of its own);
   - none: English stays, as when a local pack fails to load today.
   Keys the pack lacks fall back to English one by one (ADR-219's `t()`), so a pack from a slightly different version
   shows English for new keys, never a raw key.
4. **Consent: only after the user chooses the language.** The automatic choice from the browser's languages picks local
   packs only (`v2.js:2126` `i18nInitialLang`): an Italian browser starts in English. The menu marks a remote language
   as online (`data-remote="1"`, label `lang.online`). The fetch happens when the user picks it in the menu; a pack that
   loaded is stored as the language override (`setLang`, `v2.js:2317`), and from then on that stored choice loads it
   again on every visit. This is the ADR-262 rule (nothing goes to GitHub until the user asks), not the ADR-318 rule for
   the location (an automatic first request).
5. **The request.** `credentials: 'omit'` and `referrerPolicy: 'no-referrer'`, as ADR-262 and ADR-318
   (`v2.js:2151` `i18nFetchPack`). GitHub receives the browser's public IP address, its User-Agent, the time and the
   `Origin` header with the gateway's LAN address (ADR-318 measured that `no-referrer` does not remove `Origin`).
6. **No markup from another origin.** Some `t()` output is written with `innerHTML` or into an attribute value, so a
   remote string keeps only the tags its English string has, the same tags in the same order, and no other `<`;
   outside those tags `"`, `>` and `&` appear at most as often as in the English string (a string that has fewer
   fits wherever the English one fits), and an apostrophe becomes the typographic `’`, so it cannot close an
   attribute. A key without English in `I18N_EN` (`settings.help.*`) counts as English without tags or those
   characters. Any other string is dropped and English shows for that key (`v2.js` `i18nSafeRemotePack`; raised by
   the automated security reviews of 2026-12-18). On the Italian pack this drops 2 of 2052 strings, both
   `settings.help.*` texts whose English comes from the firmware. A hash pinned in the firmware was not chosen:
   `crypto.subtle` is missing on `http://` (ADR-321), and an alpha build loads the pack of another release.
7. **ADR-318 is amended:** besides its two location services, the web UI may fetch language packs and `channels.json`
   from the firmware repository's GitHub Pages site, under rules 3 to 6. No other origin is added. The gateway itself
   still makes no outbound call for this (ADR-003).
8. **ADR-219 is amended:** "every other language is a pack on LittleFS" becomes "every other language is a pack on
   LittleFS or, when listed as remote, on GitHub Pages".

## Alternatives Considered

- **A. Repartition** (move flash from the app to LittleFS). The app is at 94.7%; a new table needs a full USB reflash
  of every unit in the field. Rejected by Robert ("C").
- **B. A smaller runtime reserve.** Nobody has measured how much of the 96 KiB the runtime files use; lowering it
  without that risks the settings and logs. Rejected by Robert.
- **D. Hold the language** until there is room. No unit would get Italian. Rejected by Robert.
- **All packs remote, none on LittleFS.** Frees about 125 KiB, but the Dutch units, the largest group, would lose Dutch
  whenever the browser has no internet. Not chosen: only packs that do not fit go remote.
- **jsDelivr or raw.githubusercontent.com, pinned to the githash.** Both answer with ACAO `*` (measured 2026-12-18) and
  would give every alpha build its exact pack without a publish step. jsDelivr is a new third party that gets the
  user's address; raw.githubusercontent.com serves `text/plain` and is not meant as a CDN. GitHub Pages is the origin
  ADR-321 already uses. Not chosen.
- **Automatic for a matching browser language** (consent option B), or tied to the update check (option C). Rejected by
  Robert ("A").

## Consequences

- The build fits again: with it remote the image is back at the size of the local packs (to be confirmed by the build
  of TASK-3566).
- A remote language works only with internet in the browser, and only from the first release published after this
  ADR: until then Pages holds no pack. An alpha build gets the pack of the newest published beta; keys added since then
  show in English.
- A user who picks a remote language while offline stays in English; nothing is stored, so the next visit does not try
  again until the user picks it again.
- A remote language shows English until the user chooses it in the menu, also when the browser asks for it.
- GitHub learns that a gateway with this UI is used from that IP address, but only after the user's own click; the menu
  says the language is online.
- The release flow publishes and checks one more kind of file. A release that is not the newest loses its folder on
  Pages (as its images do today) and its users get the newest pack of the channel.

## Open Questions

- Whether `de` and `el` should become remote later to make room for other assets is left to a later decision; it trades
  their offline use against LittleFS space.
- The menu shows no message when a remote pack cannot be loaded; the language simply stays English. If users find that
  confusing, a short notice can be added without changing this decision.

## Related Decisions

- ADR-219, ADR-220, ADR-221: the language mechanism, the pack format and gzipped packs on LittleFS (ADR-219 amended).
- ADR-262: the update check from the browser, the consent pattern this ADR follows.
- ADR-318: the third-party services the web UI may call (amended).
- ADR-321: the GitHub Pages release files this ADR adds to.

## References

- TASK-3565 (Italian pack), TASK-3566 (this mechanism), notes with the build log lines and Robert's answers.
- `tests/test_build_staging.py` (`TestLanguagePackStaging`), `tests/test_release_manifest.py` (`RemotePacks`),
  `tests/test_check_pages_release.py` (`RemoteLanguagePacks`), `tests/webui/i18n-remote-packs-3566.test.mjs`.
