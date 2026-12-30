---
id: "ADR-428"
title: "Without an own choice the web page follows the browser language, also for a pack from GitHub Pages, and an own choice is always kept (amends ADR-362)"
status: "Accepted"
date: "2026-12-27"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-219"
  - "ADR-318"
  - "ADR-362"
  - "ADR-436"
topics:
  - "web-ui"
  - "i18n"
  - "privacy"
  - "third-party-services"
aliases:
  - "automatic Italian"
  - "language follows the browser"
components:
  - "Web UI language loader"
symbols:
  - "i18nInitialLang"
  - "setLang"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-428 Without an own choice the web page follows the browser language, also for a pack from GitHub Pages, and an own choice is always kept (amends ADR-362)

## Status

Accepted, 2026-12-27.

## Status History

```yaml
status_history:
  - date: 2026-12-27
    status: Proposed
    changed_by: "Agent: Claude (otgw-webui)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-27
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert accepted it, interactive in the coordinator session on 2026-12-27 at 11:22 (2026-12-27T10:22:36Z): 'Accepteren (Recommended)'. The option said: with one more sentence, about the address of the gateway in the home network; that sentence is in chapter 3 of the manual. Robert has not read the text of this ADR"
    changed_via: adr-kit lifecycle
```

## Context

The web page exists in five languages. Dutch, German and Greek are on the gateway and English is in the page itself. Italian does not fit on the gateway, so the browser fetches it from GitHub Pages (ADR-362).

ADR-362 point 4 allows that only after the user picks Italian in the menu. An Italian browser therefore starts in English, while a Dutch, German or Greek browser gets its own language at once. The page also keeps a choice from the menu only when the language pack loads at that moment. Who picks Italian while the internet is down has made no choice, as far as the page knows.

Robert decided on 2026-12-27, in the coordinator session:

- Interactive, 10:34: "Ja, automatisch, nog in RC5" (yes, automatically, still in RC5), to the question whether an Italian browser gets Italian by itself.
- Typed: "Dus in het browser lokale opslag sla je de echte gewenste taal op van de gebruiker als die het zelf instelt. Anders volg je de browsertaal." (so you keep the language the user really wants in the local storage of the browser when they set it themselves; otherwise you follow the browser language).
- Interactive, 10:54: "Ja, toch automatisch" (yes, automatically all the same), after the question named what GitHub then sees: the public internet address and the address of the gateway in the home network.

## Decision

Without an own choice the page shows the first language of the browser that it has, wherever the pack comes from, and an own choice from the menu is stored at once and always goes first.

**Decision Maker:** Robert van den Breemen, 2026-12-27, with the words above. Storing the choice before the pack has loaded is a proposal of otgw-webui; the coordinator agreed on 2026-12-27.

1. **Own choice first.** `localStorage` key `otgw.lang` holds the language that the user picked in the menu.
2. **Otherwise the browser.** The page takes the first entry of `navigator.languages` that is one of its languages, else English. For Italian the browser then fetches the pack from GitHub Pages by itself, at every page load.
3. **Only an own choice is stored.** The language that the page picked by itself is never written to `localStorage`. When the user changes the language of the browser, the page follows.
4. **The choice is stored when it is made,** not when the pack has loaded. When the pack cannot be loaded, the page keeps the language it shows and tries the chosen one again at the next page load.

The rest of ADR-362 stays: where the packs are, the order in which they are tried, no cookies and no referrer, and the check of the text.

## What GitHub sees

With an Italian browser the first request goes out when the page opens, so before the user can choose. ADR-362 point 5 says what GitHub receives: the public internet address, the type of browser, the time and, in the `Origin` header, the address of the gateway in the home network. No heating data and no ID of the gateway is sent.

Choosing English in the menu stops the requests for the language from the next page load on. It cannot undo the first one. The manual says this in chapter 3.

## Decision Contract

### Must

- Let an own choice go before the browser language, also when that choice is English.
- Keep the page in English and working when there is no internet.

### Must Not

- Write the automatic choice to `localStorage`.
- Fetch a pack from GitHub Pages when the own choice, or else the browser language, is one that the gateway has.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080): no gate of its own. `tests/webui/i18n-remote-packs-3566.test.mjs` tests the choice, and `tests/webui/lang-menu.test.mjs` tests the page in a browser: an Italian browser with and without internet, an own choice after that, and a choice whose pack does not load.

## Alternatives Considered

- **Stay with ADR-362 point 4: only after a choice in the menu.** No request without a choice, but an Italian user first sees English and has to find the menu. Replaced by Robert's decision.
- **Ask first, with a bar in Italian.** No request without consent. Not chosen: one more question at the first visit, for a request that carries no heating data.
- **Store the automatic choice as well.** Not chosen: the page can then no longer tell an own choice from its own guess, and does not follow a change of the browser.
- **Put Italian on the gateway.** It does not fit (ADR-362).

## Consequences

**Benefits**

- An Italian user sees Italian at the first visit, like the Dutch, German and Greek users.
- A choice made while the internet was down is not lost.

**Trade-offs**

- An Italian browser contacts GitHub without asking. This drops the consent rule of ADR-362 for the language pack only.
- The page is English for a moment until the pack is there.

**Risks and mitigations**

- *Risk:* a pack that cannot be loaded is asked for again at every page load. *Mitigation:* it is a few small requests per page load, and the page works in English meanwhile.

## Open Questions

None.

## Related Decisions

- **ADR-362**: amended. Points 1 to 4 replace its point 4.
- **ADR-318**: the list of outside services does not change.
- **ADR-219**: the per-key fallback to English is unchanged.

## References

- TASK-3912.
- `src/OTGW-firmware/data/v2.js`: `i18nInitialLang()`, `initI18n()`, `setLang()`, `loadRemotePack()`.
