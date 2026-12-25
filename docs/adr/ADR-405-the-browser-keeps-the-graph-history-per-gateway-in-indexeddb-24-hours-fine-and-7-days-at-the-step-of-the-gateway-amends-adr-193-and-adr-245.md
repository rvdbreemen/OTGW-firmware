---
id: "ADR-405"
title: "The browser keeps the graph history per gateway in IndexedDB, 24 hours fine and 7 days at the step of the gateway (amends ADR-193 and ADR-245)"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-193"
  - "ADR-218"
  - "ADR-245"
  - "ADR-256"
  - "ADR-291"
topics:
  - "web-ui"
  - "graph-history"
  - "browser-storage"
aliases:
  - "IndexedDB"
  - "TASK-3855"
components:
  - "Store of the graph history in the browser"
symbols:
  - "mergeGraphHistory"
  - "graphTrim"
  - "pushGraphSlot"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-405 The browser keeps the graph history per gateway in IndexedDB, 24 hours fine and 7 days at the step of the gateway (amends ADR-193 and ADR-245)

## Status

Accepted, 2026-12-25.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive in the coordinator session, 2026-12-25 12:26 (2026-12-25T11:26:14Z), on ADR-405, with the hardware address of Bluetooth sensors in the browser named in the question: 'Accepteren (Recommended)'. On the empty steps during a simulation (point 9), same time: 'Ja, leeg opslaan (Recommended)'."
    changed_via: adr-kit lifecycle
```

## Context

The web page draws a graph of the heating. Its points come from two places:

- the page itself records one point every 5 seconds while it is open, for at most 24 hours (ADR-245);
- the gateway keeps its own history in memory: one hour in steps of 30 seconds on a board without PSRAM (extra memory), seven days in steps of 2 minutes on a board with PSRAM (ADR-193 and ADR-245).

Both are lost easily. The points of the page are gone after a reload. The history of the gateway is gone after a restart or an update. The gateway also does not keep the hot water temperature or the values of Dallas and Bluetooth sensors.

A browser has a database of its own, IndexedDB. It also works on a page without a secure connection (http), which is how the gateway serves its page (ADR-218).

The browser gives no guarantee. It keeps the data per address (scheme, name or IP address, and port), and it may delete everything of one address at once: when the disk is full, or in Safari after seven days of use without a visit. Asking the browser for permanent storage needs a secure connection, so this page cannot do that.

## Decision

The web page keeps the points of the graph and the last sensor values in IndexedDB, per gateway: 24 hours in steps of 5 seconds, and 7 days in the step of the gateway.

**Decision Maker:** Robert van den Breemen, in the coordinator session on 2026-12-25. He asked for the study at 11:21 (2026-12-25T10:21:01Z). At 11:30 (2026-12-25T10:30:35Z) he chose "In 2.0.0 vóór RC3" and, for the periods, "24 uur fijn + 7 dagen (Recommended)". At 11:30 (2026-12-25T10:30:47Z) he added: "Ook Dallas sensors en andere sensors uitlezen als die er zijn natuurlijk." (read the Dallas and other sensors too, when they are there). At 12:26 (2026-12-25T11:26:14Z) he accepted this record and chose for point 9 "Ja, leeg opslaan (Recommended)" (yes, store it empty). The other rules below are choices by Agent: Claude (otgw-architect), based on that study.

1. **A copy, never the source.** The history of the gateway stays the basis (ADR-193). When the store is blocked, full or empty, the page works as it does today and shows no error window.
2. **One set per gateway.** Every record carries the chip number of the gateway (`chipid`). The page stores and shows nothing from the store before it knows that number.
3. **Fine and coarse.**
   - Points of 5 seconds stay for 24 hours.
   - After that they are thinned to the step of the gateway and stay until they are 7 days old. A thinned point follows the rule of ADR-245: the newest value that is not empty, and a flame, hot water or heating flag that is set when it was set at any moment in the step.
   - The step is the one in the normal answer of that gateway: 30 seconds or 2 minutes. The 10-minute steps of the 7-day answer never replace finer points.
4. **Merge per value.** An empty value never hides or overwrites a known one. Where both have a value, the point of the page itself wins, as today. One exception: when the page recorded that the room temperature was lost, that is information and not an empty value. It is stored as such and never filled in.
5. **History of the gateway replaces itself.** The page calculates the time of those points from the clock of the browser, so it can shift a little per load. A new load therefore replaces the earlier points of the gateway for the same period.
6. **More than one tab.** Reading, merging and writing happen in one transaction. The browser runs such transactions one after the other, so two tabs should not erase each other's values. That this also holds between tabs follows from the standard but is not stated there, so the test of TASK-3855 has to show it.
7. **Clearing.** A button clears the history of this gateway in this browser, and says that the history in the gateway stays. The store remembers the time of clearing, and no tab writes its own older points after that. The points that the gateway still has come back when its history is loaded again.
8. **Last values.** The last value of each sensor is kept with its time. After a reload the page shows it with its age, until a new value comes in.
9. **Simulation.** The gateway puts an empty step in its history while a simulation runs: the replay of a recording or the simulated boiler of SAT. Today it stores those values like real ones, without a mark, so the page could not leave them out.
10. **The 7-day button.** It shows when the gateway or the store has points older than 24 hours. Until now it shows only on a board with PSRAM (ADR-245).

## Decision Contract

### Must

- Keep a written list of the fields that are stored, and store only those.
- Write in batches, at most once every 30 seconds, and once more when the page is hidden.
- Remove what is too old by time, not by count (ADR-245), when the page opens and every hour.
- Measure the size of one day and write it in the task.

### Must Not

- Store settings, passwords, keys, network names or addresses of the gateway.
- Store anything while one of the two simulations runs, or while the page does not know yet whether one runs.
- Send anything from the store to the gateway or to any other place.
- Use a restored value as a current one, for example in a warning or as the start value of a control.
- Add a request to the gateway for the store. Reading the sensors in a hidden tab belongs to TASK-3854.

### Exceptions

- The identification of a Dallas or Bluetooth sensor is stored with its values, because without it the lines cannot be told apart. For a Bluetooth sensor that is its hardware address. It stays in the browser of the user.

## Alternatives Considered

### A. Change nothing

Not chosen by Robert. The graph then starts again after every reload for the hot water temperature and the sensors, and after every restart of the gateway for all the rest.

### B. localStorage, which the page uses for its preferences

Not chosen. It holds about 5 MiB per address and blocks the page while it writes. The rough estimate for one gateway is 4 to 5 MB per day.

### C. A copy in the flash memory of the gateway

Not chosen. It would help every browser. But an update of the file system erases it, and a copy every 15 minutes means about 2,200 flash erases per day (comparison in TASK-3108). TASK-3108 itself stays open.

### D. A library

Compared: idb 8.0.4, idb-keyval 6.3.0, localForage 1.10.0 and Dexie 4.4.7. Not chosen. None of them merges points, limits the age or knows which gateway it talks to, so that code is needed anyway. idb (about 1.5 kB compressed) is the fallback when our own code gets too complicated.

## Consequences

**Benefits**

- After a reload, a restart of the browser or an update of the gateway the earlier graph is there again, in the same browser on the same address.
- Hot water and sensor lines get a history for the first time.
- A board without PSRAM can show more than one hour, up to 7 days.
- The gateway needs no extra memory and gets no extra requests. The web page in its file system gets larger.

**Trade-offs**

- Nothing is measured while the page is closed or stopped by the browser.
- Another browser, another device or another address of the same gateway starts empty. The IP address and the `.local` name are two addresses.
- Anybody who can use this browser can see the history: when the heating and the hot water were on. The button of point 7 removes it.
- During a simulation the graph has only the points of an open page. After a reload that part is empty.
- About 150 to 250 lines of our own code to maintain (an estimate).

**Risks and mitigations**

- *Risk:* another gateway gets the same address and shows the wrong history. *Mitigation:* the chip number of point 2. It is a short number, so two gateways with the same one are possible but very unlikely.
- *Risk:* steps that an older firmware recorded during a simulation are still stored as real ones. *Mitigation:* none needed after the update, because the history in the gateway starts empty after its restart.
- *Risk:* the clock of the browser changes, and points get a wrong time. *Mitigation:* points in the future are not used and are removed when cleaning up.
- *Risk:* a browser behaves differently. Nothing was tried in a browser when this was written. *Mitigation:* TASK-3855 asks for tests in Chrome, Firefox and Safari on iOS before it is done.

## Related Decisions

- ADR-193: amended. The browser keeps a copy, the page merges per value instead of per point, and the gateway stores an empty step during a simulation. The size and the steps of its history stay.
- ADR-245: amended. The periods of 24 hours and 7 days stay, and now also hold for the store. New is when the 7-day button shows (point 10).
- ADR-256 and ADR-291: the columns for the SAT target and the SAT room are stored like the others.
- ADR-218: the gateway serves no secure connection, which is why permanent storage cannot be asked for.

## References

- TASK-3855 (this work), TASK-3854 (a hidden tab keeps collecting, comes first), TASK-3108 (keep the history in the gateway over an update, still open).
- `src/OTGW-firmware/data/v2.js`: `pushGraphSlot()`, `mergeGraphHistory()`, `graphTrim()`, `loadGraphHistory()`.
- `src/OTGW-firmware/graphHistoryStuff.ino`: `graphHistoryTick()`, the history in the gateway.
- [MDN: storage limits and when a browser deletes data](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria)
- [MDN: features that need a secure connection](https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts/features_restricted_to_secure_contexts); IndexedDB is not in that list.
- [W3C: Indexed Database API 3.0, transaction scheduling](https://www.w3.org/TR/IndexedDB/)

## Enforcement

Guideline-level (ADR-080): no gate of its own. The web page tests of TASK-3855 check the rules.
