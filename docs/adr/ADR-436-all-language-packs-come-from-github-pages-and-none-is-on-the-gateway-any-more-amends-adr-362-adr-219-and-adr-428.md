---
id: "ADR-436"
title: "All language packs come from GitHub Pages and none is on the gateway any more (amends ADR-362, ADR-219 and ADR-428)"
status: "Accepted"
date: "2026-12-30"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-219"
  - "ADR-362"
  - "ADR-428"
topics:
  - "web-ui"
  - "i18n"
  - "littlefs"
  - "privacy"
aliases:
  - "all language packs remote"
  - "Dutch, German and Greek from GitHub Pages"
components:
  - "Web UI language loader"
  - "Build staging of language packs"
  - "Release flow Pages step"
symbols:
  - "I18N_REMOTE"
  - "i18nSafeRemotePack"
  - "stage_i18n_packs"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-436 All language packs come from GitHub Pages and none is on the gateway any more (amends ADR-362, ADR-219 and ADR-428)

## Status

Accepted, 2026-12-30.

## Status History

```yaml
status_history:
  - date: 2026-12-30
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-30
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, Discord DM 1587859088040271885, 2026-12-30T15:45:07Z: \"ADR-436 c33d8067e Accepted, en de links in ADR-219, ADR-248, ADR-362 en ADR-428 mogen\""
    changed_via: adr-kit lifecycle
```

## Context

Terms: LittleFS (the flash filesystem that holds the web page), pack (the file with the texts of one language), KiB (1024 bytes), GitHub Pages (the website of the firmware repository).

The web page has English built in and 21 packs. Dutch, German and Greek are on LittleFS, the other 18 come from GitHub Pages (ADR-362). ADR-362 looked at moving all packs and did not choose that, because the Dutch users, then the largest group, would lose Dutch when the browser has no internet.

Robert asked on 2026-12-30 to move these three as well (TASK-3969). OMP-Coordinator put the consequences to him: about 140 KB less on LittleFS, only English without internet, also on the emergency access point, and GitHub sees the internet address of these users. His answer, interactive at 16:19 and passed on by OMP-Coordinator: "ja, akkoord met gevolgen en met de adr-362".

Measured on origin/dev e5896ecf7:

- The three packs take 140,081 bytes on LittleFS (nl 43,093, de 44,412, el 52,576). The last builds need 484 to 488 KiB plus the reserve of 96 KiB, of the 640 KiB there is.
- The staging step works with an empty local list: `stage_i18n_packs()` then stages nothing.
- The check on packs from another origin (`i18nSafeRemotePack()`) drops a few texts that the gateway serves today: 3 of 2213 in Dutch, 2 in German, 3 in Greek. All are help texts of settings. English shows for those.
- On GitHub Pages the two releases there now (v2.0.1 and v2.0.0-beta.1044) hold only the Italian pack.

## Decision

Every language pack is published on GitHub Pages and fetched by the browser, and the gateway holds no pack: `i18n/packs.json` has an empty `local` list.

**Decision Maker:** Robert van den Breemen, 2026-12-30, with the words above. The order of the release steps and the repair of the dropped texts are a proposal by Agent: Claude (otgw-architect), the new key for texts of consent is one by Claude-webui.

1. **Dutch, German and Greek move** from `local` to `remote` in `i18n/packs.json`, are added to `I18N_REMOTE` in `v2.js`, and get the mark "online" in the menu.
2. **The choice of the user stays.** It is in the browser (`otgw.lang`, ADR-428) and does not say where the pack is. Who chose Dutch keeps Dutch after the update, and who chose nothing keeps following the browser.
3. **The packs are online first.** A release that has no Dutch, German and Greek on the gateway is made public only after its packs are on GitHub Pages. Otherwise those users get English.
4. **The dropped texts are repaired in the packs,** by writing them without `<`, `>` and straight double quotes. The check itself does not change.
5. **The mechanism for local packs stays** in the build and in the firmware. A pack can go back to LittleFS with one line in `i18n/packs.json` and the matching entries in the page.

## What this changes in earlier decisions

- **ADR-362 point 1:** "Local packs (now nl, de, el)" becomes none. Its rejected alternative "All packs remote, none on LittleFS" is now the choice. Points 2, 3 and 5 to 8 stay.
- **ADR-219:** Dutch and German are no longer on LittleFS. English in the page and the fallback per text stay.
- **ADR-428:** its rules stay. They now also hold for Dutch, German and Greek: with a browser in one of these languages the page asks GitHub without a question first.

## Decision Contract

### Must

- Keep the page complete and working in English when a pack cannot be loaded.
- Keep a stored choice for Dutch, German or Greek, also when its pack does not load that time.
- Publish all packs of a release on GitHub Pages before that release is public.
- Give a text with which somebody agrees to something a new key when its meaning changes. A pack of another release then shows English for it, and never a text with another meaning.
- Keep `remote` in `i18n/packs.json`, `I18N_REMOTE` in `v2.js` and `data-remote` in `v2.html` the same list.

### Must Not

- Weaken `i18nSafeRemotePack()` to let the dropped texts through.
- Let the gateway fetch a pack itself.

### Exceptions

- A test build has no folder of its own on GitHub Pages, and a release that is no longer the newest of its channel loses its folder. Both take the pack of the newest beta, else of the newest stable release. That pack can be older or newer than the page. Until one of those releases has the three packs, a test build shows English.

### Verification

Guideline-level (ADR-080): no gate of its own. TASK-3969 holds the criteria:

- The build log lists no language pack and gives the new minimum size of LittleFS.
- A page test for Dutch, German and Greek: a choice stored by an older version gives that language from GitHub Pages; without internet the page is English and the choice is still stored.
- A test that the three lists are the same.
- A count of the texts that the check drops: none that has a translation.
- `scripts/check_pages_release.py` on the published release.

## Alternatives Considered

- **Leave the three on the gateway.** Works without internet, and there are 56 to 60 KiB left today. Not chosen: Robert wants the room.
- **Leave only Dutch on the gateway.** Keeps the largest group of 18 December offline and frees about 95 KiB. Not put to Robert as a separate option; he asked for all three.
- **Keep the last loaded pack in the browser.** The page would then also have its language without internet, after one visit with it, and would ask GitHub less often. It takes about 270 KB of browser storage and new code in the page. Not part of this decision; it can be added later without changing it.

## Consequences

**Benefits**

- About 137 KiB more room on LittleFS. The build has to confirm the number.
- One way for all languages, and a new text no longer costs room on the gateway.

**Trade-offs**

- Without internet in the browser the page is English for everybody, also on the emergency access point of the gateway.
- GitHub sees the internet address of these users and the address of the gateway in the home network, at every page load. The page already asks GitHub Pages for its fonts (ADR-361), so this is not a new party.
- The page shows English for a moment, until the pack is there.
- The app partition does not get smaller by this.

**Risks and mitigations**

- *Risk:* the firmware goes out before the packs, and Dutch users suddenly see English. *Mitigation:* point 3.
- *Risk:* a pack of another release has the same key with an older or newer meaning, and the page shows that text. This is already so for the 18 packs on GitHub Pages. *Mitigation:* a new key for texts of consent, see Must. For other texts the risk is accepted.
- *Risk:* GitHub Pages is down or blocked in a network. *Mitigation:* the page works in English and tries again at the next load.
- *Risk:* the manual still says that these three work without internet. *Mitigation:* `docs/MANUAL.md` chapter 3 changes together with the firmware, and the release notes name it.

## Open Questions

None.

## Related Decisions

- **ADR-362**, **ADR-219**, **ADR-428**: amended, see above.
- **ADR-221**: unchanged. Packs on LittleFS may be gzipped; there are none for now.
- **ADR-318** and **ADR-361**: unchanged. No new outside address.
- **ADR-321**: the release files on GitHub Pages, now with 21 packs.

## References

- TASK-3969.
- `src/OTGW-firmware/data/v2.js`: `I18N_REMOTE`, `i18nInitialLang()`, `loadRemotePack()`, `i18nSafeRemotePack()`.
- `scripts/webui_pages.py`: `read_pack_list()`, `stage_i18n_packs()`. `scripts/release_manifest.py`: `read_remote_packs()`.

## Enforcement

Guideline-level (ADR-080): no gate yet, see Verification.
