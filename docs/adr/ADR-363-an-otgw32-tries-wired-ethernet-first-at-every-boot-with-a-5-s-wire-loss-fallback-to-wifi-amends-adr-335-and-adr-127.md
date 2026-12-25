---
id: "ADR-363"
title: "An OTGW32 tries wired Ethernet first at every boot with a 5 s wire-loss fallback to WiFi (amends ADR-335 and ADR-127)"
status: "Accepted"
date: "2026-12-21"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-127"
  - "ADR-335"
  - "ADR-364"
  - "ADR-369"
  - "ADR-372"
  - "ADR-386"
  - "ADR-400"
topics:
  - "ethernet"
  - "boot-order"
  - "wifi-portal"
  - "otgw32"
  - "wire-loss-fallback"
aliases:
  - "Wired first at every boot"
  - "Ethernet first with stored WiFi"
components:
  - "Boot network choice: wired Ethernet before WiFi at every boot"
symbols:
  - "startWiFi"
  - "initEthernet"
  - "loopEthernet"
  - "isOtgw32HardwarePossible"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-363 An OTGW32 tries wired Ethernet first at every boot with a 5 s wire-loss fallback to WiFi (amends ADR-335 and ADR-127)

## Status

Accepted, 2026-12-21.

## Status History

```yaml
status_history:
  - date: 2026-12-20
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-21
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 10:41 on 2026-12-21, verbatim: \"Accepteerr ADR 363\" (relayed by the coordinator, who asked: ADR-363 accepteren, met de 10 s voor link up geen adres, advies 10 s te houden). Labelled interpretation the coordinator acts on: accepted as written, including the 10 s value for link up but no address. Open Question 1 (2.0.0, DM 1584236255607267372) and Open Question 2 (Optie 1, DM 1584250306970263703) were decided earlier. The architect set the status on the coordinator's order with these words. Evidence added 2026-12-21: BerserkeR capture, firmware 642, WiFi/AP starts before Ethernet DHCP."
    changed_via: adr-kit lifecycle
```

## Context

ADR-335 (Accepted 2026-12-18) lets an OTGW32 that has NO stored WiFi probe Ethernet before it opens the WiFi setup portal, and ships in 2.1.0. A unit with stored WiFi keeps WiFi first (ADR-335 Decision 1 and its Must Not: the early path does not run "on a unit with stored WiFi"). Robert's 2026-12-16 directive widens this: the wire is tried first at every boot, stored WiFi or not. Terms used below: Dynamic Host Configuration Protocol (DHCP) hands out the IP address; the physical-layer chip (PHY) of the Ethernet port reports the cable link; the Serial Peripheral Interface (SPI) is the bus to the Ethernet chip; the Espressif development framework (IDF) is the system layer under Arduino; LOLIN (a maker of ESP32 modules) names the boards without Ethernet.

**Source of the directive.** No DM id exists. Robert typed it in the coordinator's CLI session on 2026-12-16 and the coordinator relayed it; it is recorded verbatim in the task file of TASK-3339 (commit 4fa93e2cd, 2026-12-16 20:45 laptop time, by otgw-docs). The original session record is the coordinator's transcript, which the architect cannot read; nothing below is reconstructed from memory. His words, as relayed (spelling as relayed, the "knopje" is written with quote marks around "start wifi configuration"):

> Ik had het al eerder gehoord dat er nog steeds de kabel aansluiting niet by default zou werken als je het aansluiten bij first boot. Dat is vreemd, er zou altijd als er een ethernet module is, die een DHCP krijgt, dus een werkend IP, dat de voorrang moeten hebben boven WIFI configuratie. In principe mag je de wifi dan uitschakelen, en de instellingen wissen. Als een unit boot, moet altijd dezelfde controle uitgevoerd worden, eerst of er bekabelde ehternet is die werkt, als dat niet het geval is, dan configueer je wifi. Mocht bekabelde ethernet wegvallen, om wat voor reden dan ook, en het duurt langer dan 5 seconden, dan mag je omschakelen naar wifi instellingen, mits je een werkende configuratie van wifi hebt gehad. Na het aansluiten en configureren van bekabelde ethernet, hoeft je niet de wifi te gebruiken, het is wel fijn dat je de configuratie ermee kan doen. Dan in de boot sequentie, on first boot, zonder wifi credentials, kan het zijn dat dus wel de bekabelde ethernet werkt. Is dat het geval, dan als je de configuratie portal van wifi over. Handmatig configureren van wifi moet wel kunnen, echter, daar ontbreekt waarschijnlijk een knopje voor iets van "start wifi configuration". Onderzoek wat handig is, en maak het mogelijk.

Flap addendum, same session, as relayed:

> Hou bij of de kabel verbinding flappert, als dat meer dan 5x binnen uit en aan gaat binnen de 5 seconden wachttijd, dan is je fallback wifi configuratie.

His selection of the options of the question set, 2026-12-16 20:48 (interactive in the coordinator's CLI; the wording is the coordinator's relay of the options he chose, not his typed words): Q1 milestone 2.0.0, which reverses his earlier "B: naar 2.1.0" of 2026-12-11 (question 14); Q2 the flap rule counted as down-and-up cycles in a fixed window from the first edge (see Open Questions, it cannot be observed as written); Q3 automatic return to the wire after 30 s of stable link, at most one switch per 30 s; Q4 "a working WiFi configuration" means stored credentials, no new persisted flag; Q5 an Advanced action "Start WiFi setup" (one-shot flag, portal at the next boot, credentials kept), "Reset WiFi" renamed so it says it erases, and a working wire never erases the stored WiFi. Cable bench waived, 2026-12-16 20:57 laptop time as relayed: "Kabel-eerst, ja, leuk, maar we hebben zelf geen bench unit met kabel. DUS push het, en vraag aan tester met kabel om test validaties."

**State of the record on 2026-12-20 (architect, read at origin/dev dc2866b85).** ADR-335 contains none of the 2026-12-16 answers. It says "without stored WiFi" and its acceptance reason (Robert, interactive 09:41 on 2026-12-18, verbatim "Accepteren, na tweede lezer (Aanbevolen)") says "Release stays 2.1.0". The text of the question he answered on 2026-12-18 was not found, so it is not known whether he had the 2026-12-16 scope in mind. TASK-3339 and its implementation plan (dev commit dc2866b85) already work to the wider scope and cite an "in-place amendment (Proposed)" of ADR-335 that was never written. An Accepted ADR is not edited in place, so this ADR carries the wider scope.

**What the code does today** (origin/dev dc2866b85, opened in this session): `isOtgw32HardwarePossible()` is the hardware predicate (`OTGW-firmware.h:951-956`); the link is read in `loopEthernet()` on a 5 s timer (`Ethernet.ino:176-188`); a link seen down switches to WiFi at once, there is no 5 s wait today. The plan of 2026-12-16 (architect, section 9, code read not run) found that `Ethernet.linkStatus()` is a software flag fed by the IDF driver, which polls the PHY every 2000 ms (`check_link_period_ms`, library `Ethernet.cpp:207`), so 6 down-and-up cycles in 5 s cannot be observed on the stock library.

## Decision

On a board with Ethernet capability (today only the OTGW32; a Classic and every LOLIN module never take the path, `isOtgw32HardwarePossible()`), every boot first looks for a working wire (link plus address within the bounded wait of ADR-335 Decision 3) and uses WiFi, or the setup portal when no WiFi is stored, only when there is no working wire. This amends ADR-335 Decision 1 and its release line; ADR-335 Decisions 2 to 5 stand. The release is 2.0.0, decided by Robert on 2026-12-20 (Open Question 1, DM 1584236255607267372).

Decision points, each from his words (labelled):

1. **Every boot, one order.** Stored WiFi or not, the wire wins over stored WiFi. ADR-335's "no stored WiFi" term is dropped. A forced portal (triple reset or the new one-shot of point 6), the boot-loop guard (ADR-335 Decision 5) and the hardware predicate still apply.
2. **Wire lost for longer than 5 s:** switch to WiFi when credentials are stored; with none, open the setup portal after 5 s (his choice "Na 5 s de WiFi-setup-portal openen", as relayed).
3. **Unstable wire:** three ETH_DISCONNECTED events inside 30 s mean the wire is unstable and the WiFi path applies (Open Question 2, decided by Robert, DM 1584250306970263703: "Optie 1"). His typed rule (more than 5 cycles in 5 s) is restated to what the 2 s poll can observe; a very fast flap between two polls is missed, and a bench or tester may reopen it.
4. **Return to the wire** automatically after 30 s of stable link, at most one switch per 30 s. The 30 s is an estimate; the bench decides the value.
5. **"A working WiFi configuration"** means stored credentials; no new persisted flag.
6. **Manual WiFi setup stays possible:** an Advanced action "Start WiFi setup" (one-shot flag, portal at the next boot, credentials kept); "Reset WiFi" is renamed so that it says it erases; a working wire never erases the stored WiFi.

## Decision Contract

### Must

- Run the wired probe before `startWiFi()` on every boot of a unit that passes `isOtgw32HardwarePossible()`, with or without stored WiFi, unless a portal is forced or the boot-loop guard says portal first.
- Keep the stored WiFi untouched whenever the wire works.
- Keep the WiFi supervisor rules of ADR-211, ADR-258, ADR-261 and ADR-330 as they are; a unit that falls back from the wire to WiFi starts unarmed, so a WiFi that never connects ends in the existing reconnect states and the AP fallback, never in a supervisor restart (architect plan 2026-12-16 section 9, code read not run).

### Must Not

- Touch the W5500 or the OT-Direct pins on a board that cannot be an OTGW32 (ADR-335, TASK-1730).
- Erase stored WiFi because a wire works.
- Change the portal path of a unit without a cable.

### Exceptions

- None. Both open questions are decided by Robert (release 2.0.0, flap rule Option 1); only the acceptance of this ADR is open.

### Verification

- Host tests on the real decision code (ADR-335 Verification), widened with a stored-WiFi boot where the wire wins; red on dev before the change, green after.
- The cable bench is WAIVED by Robert (2026-12-16 20:57, quoted above). Validation on real cables by a tester (berserker_031 has a cabled OTGW32) and the field validation row TASK-3482. Stated plainly: nothing of the wired path has run on our own hardware.

## Alternatives Considered

- **Keep ADR-335 as it is (wired first only without stored WiFi).** Not chosen: Robert's 2026-12-16 directive says a working wire has priority over WiFi configuration at every boot.
- **Edit ADR-335 in place.** Not possible: it is Accepted; a change needs an amending ADR signed by Robert.
- **Erase stored WiFi when the wire works.** Not chosen: Robert said the WiFi may be switched off and the settings wiped, but his Q5 selection is that a working wire never erases it.

## Consequences

**Positive:**

- A wired OTGW32 with stored WiFi no longer waits for, or depends on, WiFi at boot; the wired first boot works the same with and without credentials.

**Negative:**

- Release 2.0.0 (chosen by Robert, 2026-12-20) puts the new boot order on every OTGW32 in the stable without our own cable test (waived). A wrong flap or DHCP case can cost a wired unit its network until the WiFi fallback acts. Mitigations: stored WiFi as fallback, the Start WiFi setup button, the boot-loop guard, TASK-3482 and a tester with a cable. No OTGW32 was in production on 2026-11-28 (entry 544, a remark of Robert, not a decision).
- Wire loss now has a 5 s wait that the code does not have today.

## State on 2026-12-21: non-blocking WiFi boot (TASK-3618)

Facts read at origin/dev a9a32daff, not run. TASK-3618 (97dccbaa1) made `startWiFi()` return at once (`OTGW-firmware.ino:447`). A saved network is handed to `loopWifi()` (`networkStuff.ino:439`); with no credentials a non-blocking WiFiManager portal without a timeout is serviced by `loopWifiPortal()` (`networkStuff.ino:300`), which stops the portal when `state.net.eMode == NET_ETHERNET` (`:303`). The premise of ADR-335's context (a blocking `startWiFi()` of 240 s followed by a restart) and of ADR-127 and ADR-036 is gone. ADR-335 Decisions 2 and 3 (probe before the portal, bounded wait) are still not implemented: TASK-3339 U1 (cded06252) added only pure functions, not wired into `setup()`.

What this changes for this ADR: "run the wired probe before `startWiFi()`" and "open the portal after 5 s without a wire" must be read for a `startWiFi()` that no longer waits. The wire can now win after `startWiFi()` returns, and the portal already yields to a wire. Where the wired probe sits relative to the new `startWiFi()` is an implementation question for TASK-3339 (U3 re-scope by otgw-dev), not a decision change; the decisions above stand. Source comments at `OTGW-firmware.ino:432-433` and `:439` still say the portal blocks `setup()`.


**Placement of the wired probe (otgw-dev proposal 2026-12-21, architect agrees; not run on hardware).** The probe runs before `startWiFi()` and is link-only: W5500 present and PHY link up, a few milliseconds, after the hardware-mode block is resolved (TASK-3339 U2, `resolveHardwareMode()`). Link up: skip the saved-WiFi association and the portal and hand over to `initEthernet()`, whose DHCP wait is the only wait. No link: `startWiFi()` as today (TASK-3618). The reason is TASK-3618's own: `setup()` must not wait on the network so that the OT engine is independent of WiFi (the source comment in `networkStuff.ino` quotes Robert, 2026-12-20; no message id found). A multi-second link wait before `startWiFi()`, as ADR-335 Decision 3 words it, would delay the OT engine on every OTGW32 without a cable. Placing the probe after `startWiFi()` returns was rejected: a unit with stored WiFi would associate first, which is not the order Decision point 1 asks for.

**Open value, proposed by the architect, not decided by Robert:** a link that is up but gives no address. ADR-335 Decision 3 already carries a starting value of 10 s (not measured; TASK-3411 measures link-up and DHCP time). This ADR keeps 10 s as that starting value for the DHCP wait: after it the unit falls back to the stored WiFi, or opens the setup portal when none is stored. The 5 s wire-loss rule and the flap rule apply once a wire has worked, not at this first wait (TASK-3485). The PHY link-up time after a cold W5500 init is unknown until a bench measures it.

**Clarification 2026-12-21 (by the architect on the coordinator's word; not Robert's words; no decision and no status changes).** The DHCP wait is non-blocking: neither `setup()` nor a loop pass waits on it. The reason is the one given above: the OT engine runs from `loop()` (`runOTDirectEngine()`, `OTGW-firmware.ino:1220`) and must not wait on the network. DHCP is started and the link and the address are checked on every loop pass against the 10 s deadline; an address in time takes the wire, the deadline passing gives the stored WiFi or the setup portal. Whether the Ethernet library keeps DHCP running after `begin()` returns was not read; the implementation (TASK-3339) must show it.

## Proposed amendment of ADR-335

ADR-335 is Accepted and is not edited. This section is the amendment text; it takes effect only when this ADR is Accepted by Robert's own yes.

- **ADR-335 Decision 1** ("an OTGW32 without stored WiFi probes Ethernet before the portal") is replaced by Decision point 1 above: the wire is probed first at every boot, with or without stored WiFi.
- **ADR-335 release line** ("Release stays 2.1.0") is replaced by: the wired-first boot ships in 2.0.0 (Robert, DM 1584236255607267372, "Ja in 2.0.0"). The W5500 bench of TASK-3411 stays a 2.1.0 item for ADR-335's other parts; the cable bench for the wired-first boot is waived (see Verification).
- **ADR-335 Decision 3** (bounded wait for link and address) is amended: the pre-`startWiFi()` probe is link-only, and the only wait is the DHCP wait of `initEthernet()` (starting value 10 s as in ADR-335, measured by TASK-3411); see the 2026-12-21 state section.
- **ADR-335 Decisions 2, 4 and 5** (hardware-mode block, no second run after the portal, boot-loop guard) stand unchanged.

## Open Questions

- [x] **Robert, Open Question 1, release. DECIDED 2026-12-20: A, 2.0.0.** Robert, DM 1584236255607267372 (REST 2026-12-20T15:49Z), verbatim: "Ja in 2.0.0". This is later than his "Release stays 2.1.0" acceptance of ADR-335 (2026-12-18), so the later answer stands for the wired-first boot. The options as asked stay below for the record.
  - **A) 2.0.0, as you decided on 2026-12-16 (Q1).** Consequence: every OTGW32 in the stable gets the new boot order without our own cable test (waived), field row TASK-3482 as safety net; TASK-3339 stays a 2.0.0 blocker; the release line "Release stays 2.1.0" of ADR-335 is amended. **Architect recommendation: A**, because it is his own recorded decision of 2026-12-16 and TASK-3339 is already planned to that scope.
  - **B) 2.1.0, as ADR-335 says, together with the W5500 bench (TASK-3411).** Consequence: no cable test gap in the stable, but a 2.0.0 OTGW32 with stored WiFi keeps WiFi first and the wired first boot stays as it is today; the plan on dev would have to be rescoped.
  - If the acceptance of ADR-335 on 2026-12-18 was meant to put it back to 2.1.0, then B stands.
- [x] **Robert, Open Question 2, the flap rule. DECIDED 2026-12-20: Option 1.** Robert, DM 1584250306970263703 (REST 2026-12-20T16:45Z), verbatim: "Optie 1". The rule is restated to what the 2 s link poll can see: three ETH_DISCONNECTED events inside 30 s mean the wire is unstable. No library patch. The options as asked stay below for the record. His sentence says "meer dan 5x ... binnen de 5 seconden" (see Context). The stock library polls the link every 2 s, so 6 down-and-up cycles in 5 s cannot be observed. The TASK-3339 file also states, without a message id, that three ETH_DISCONNECTED events inside 30 s mark the wire unstable and calls it his answer of the same evening; the architect found no original of that answer, so it was not taken as decided on its own; his "Optie 1" above now decides it.
  - **Option 1: restate the rule in what the stock library can see:** three ETH_DISCONNECTED events inside 30 s mean unstable. Consequence: no library change, cheap, observable on the stock 2 s poll; it is not the number he typed, and a very fast flap that fits between two polls is missed. **Architect recommendation: Option 1**, then patch the poll only if a bench or a tester shows real cables flapping faster.
  - **Option 2: keep his literal rule (more than 5 down-and-up cycles in 5 s)** and make the poll fast enough to count it: lower `check_link_period_ms` to about 100 ms by a build-time patch of the registry copy (the ADR-232 pattern, `scripts/patchpiolibs.py`) or a fork. Consequence: his exact rule, but a library patch with a PHY register read over SPI every 100 ms, whose cost is not measured, and it needs a W5500 bench we do not have.

## Related Decisions

- **ADR-335:** amended in Decision 1 and its release line; Decisions 2 to 5 stand.
- **ADR-127:** the portal-first order, amended for an OTGW32 as ADR-335 already does.
- **ADR-211, ADR-258, ADR-261, ADR-330:** the WiFi supervisor; unchanged (see Must).
- **ADR-201, ADR-357:** board detection and DIYLESS; unchanged.

## References

- Robert's directive and answers: backlog/tasks/task-3339 (commit 4fa93e2cd, 2026-12-16 20:45 laptop; answers 20:48; waiver 20:57), relayed from his CLI session, no DM id.
- ADR-335 acceptance: docs/adr/ADR-335 Status History, 2026-12-18 09:41, commit fc9638859.
- Plan with the link-poll finding: OTGW-architect-evidence/2026-12-16/plan-wired-ethernet-first.md section 9 (local, not in the repository); dev plan commit dc2866b85.
- Code: `src/OTGW-firmware/Ethernet.ino:176-203`, `src/OTGW-firmware/OTGW-firmware.h:951-956`.
