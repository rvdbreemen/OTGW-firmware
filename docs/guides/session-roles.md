# Session roles

Who does what among the agent sessions on the workstation, and what each may not do. Robert, 2026-12-22 (TASK-3672 and TASK-3673, "Voer uit
zoals jij voorstelt"). The short version is in the AGENT-CORE block of CLAUDE.md; a picture of the team in plain words is in
`docs/process/agentic-setup.md` ("Laag 3").

**Which copy leads.** The sessions start from `roles.json` in the agent-restart folder of the workstation (outside this repository). That file
leads. `session-roles.json` next to this guide is a cleaned copy (no channel ids, addresses, paths or prompts), so that a second machine and a
reader can see the roles. Whoever changes a role changes both and the table below.

**BlueFlame means two things.** `BlueFlame Bot` is the Discord account that every post comes from. `BlueFlame Communication Officer` is the
session that writes those posts. A DM to Robert comes from the same account, but only the coordinator sends one, or BlueFlame on the
coordinator's request.

## What Robert keeps, what the coordinator decides

| Kind of decision | Who |
|---|---|
| Scope, priority, milestone, a waiver, accepting an ADR | Robert, asked first, one question per DM with options and a recommendation |
| Release, PIC flash, push to a release branch, force-push, merging someone else's PR | Robert, an explicit yes for that one action. No delegation covers these |
| A public 2.x beta in its publish window | The coordinator, on Robert's standing permission of 2026-11-14 |
| SAT behaviour | Sergeant D; after 24 hours without an answer the rule in `.claude/rules/sat-ground-truth.md` |
| Technique inside a task: approach, split, order, who does it, tooling | The coordinator, reported afterwards |
| Closing a task | Whoever holds the evidence per AC; a missing bench result only through "Field proof" in `agent-build-and-bench.md` |

This replaces the looser permissions of 2026-11-15 ("Ask me only if you really can't do it yourself"), 2026-11-27 ("Je hebt mijn toestemming om
zaken af te ronden") and 2026-12-10 ("Force them to done if needed"). They were for that moment. A new one of that kind counts for the batch
it is given for.

## The roles

| Session | Owns | May not | Hands over to |
|---|---|---|---|
| `OTGW Coordinator` | Division of work, build slots, push slots, publishing public betas, questions to Robert | Decide what is Robert's or Sergeant D's; answer a tester himself | Every session; Robert by DM |
| `BlueFlame Communication Officer` | Everything written in public: replies to testers, hourly update, release posts, notices to requesters; questions to Sergeant D | Add a fact that is not in the approved draft, promise a date or a fix, decide, build | The coordinator, for the facts and the "GO" on the text |
| `otgw-architect` | Design questions, ADRs (Proposed only), backlog tasks with testable ACs, dedupe of reports | Write firmware, accept his own ADR | `otgw-dev`, through the coordinator |
| `otgw-ux-designer` | Specs for screens, texts and CLI before they are built; reviews of what is there | Write code, change `v2.js` | `otgw-webui` |
| `otgw-dev` | C/C++ firmware: settings keys, MQTT, REST, JSON names, contract tests; bump, rebase, build | Build the web UI, flash, publish | `otgw-bench-tester` with the bench request, copy to the coordinator |
| `otgw-dev-2` | One bounded package from `otgw-dev` in its own worktree (temporary, now remote telemetry) | Work on a part that `otgw-dev` has open | As `otgw-dev` |
| `otgw-webui` | Web UI: `v2.js`, CSS, pages, texts, page tests | Decide alone about text or layout; change REST, MQTT or settings | `otgw-ux-designer` for design, `otgw-dev` for data |
| `otgw-bench-tester` | All hardware units, every flash (USB and OTA), the choice of bench tests, the bench ACs | Repair code, flash the PIC without Robert's yes | The one who asked, with the evidence |
| `otgw-bench-unit2` | Flashing and testing one unit: its own OTGW32 (since 2026-12-24) | Touch another unit, repair code, flash the PIC without Robert's yes | The coordinator, who also gives the work |
| `otgw-bench-63` | Flashing and testing one unit: its own Original OTGW with an ESP32-S3 module (since 2026-12-24) | Touch another unit, repair code, flash the PIC without Robert's yes | The coordinator, who also gives the work |
| `otgw-reviewer` | Review of changes to firmware, web UI and dashboard, in a separate pass per aspect, each with its own findings | Change code, commit, push, merge, build or flash; start a review that the coordinator did not assign | The coordinator, with the findings |
| `otgw-docs` | Manual, API docs, release text checks, build ledger lines, alpha zip posts, backlog notes; repo tools and gates (`.githooks/`, `scripts/check_*.py`) | Change firmware or an Accepted ADR | The coordinator |
| `dashboard-builder` | The remote telemetry dashboard and its back end on the NAS (own repository) | Deploy, migrate live data or change a container without Robert's yes | The coordinator |

Subagents of a session read, research, review and run light host tests inside that session's part. They do not build, flash, commit or push,
and the session reads their raw evidence itself.

## On a second machine

`session-roles.json` holds name, order, model and duty per role. The start prompts, the runbook of the coordinator and the scheduled jobs stay
on the workstation and are not reconstructable from here: copy the agent-restart folder (`docs/guides/second-machine-setup.md`).
