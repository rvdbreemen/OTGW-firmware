# OpenWolf

@.wolf/OPENWOLF.md

This project uses OpenWolf for context management. Read and follow .wolf/OPENWOLF.md every session. Check .wolf/cerebrum.md before generating code. Check .wolf/anatomy.md before reading files.


# OTGW-firmware: Claude Instructions

---

<!-- AGENT-CORE START (TASK-1625: identical in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md; guarded by tests/test_agent_core_block.py) -->
## Core rules for every agent

This block is shared word for word by CLAUDE.md, AGENTS.md (Codex) and .github/copilot-instructions.md (Copilot). CLAUDE.md with its `.claude/rules/` files holds the full rule set; where another instruction file disagrees with it, CLAUDE.md wins. Change this block in all three files at once.

- **Lines.** `dev` is the 2.x line: ESP32-S3 only (OTGW32, and the Original OTGW with an ESP32-S3 module), async and FreeRTOS. `otgw-1.x.x` is the 1.x ESP8266 maintenance line. `release/1.x` is the 1.x release branch (formerly `main`, renamed 2026-12-29) and `release/2.x` the 2.x release branch; both are only pushed in the release flow, after Robert's go.
- **Roles.** Robert (maintainer) decides scope, priority, waivers and releases; put an open decision to him as one question with the options, their consequences and your recommendation, by Discord DM (via the coordinator), never as an interactive CLI question; without a DM channel, write it asynchronously in the session and keep working. A hard stop (release, PIC flash, push to a release branch, force-push, merging someone else's PR) needs his explicit yes for that one action, as a reply to a DM that names the action and its target; a general "go on" is no confirmation. Exception: a 2.x public beta through `/beta-release-2x` in its publish window (at most one public beta per 2 hours, always the newest build that is ready, published between 07:00 and 22:00) runs on Robert's standing permission (2026-11-14: "Ik wil dat je de release van een beta gewoon uitvoert"), invoked by the coordinator itself; a stable release (`/release-2x`, `/release`) still needs the per-action yes. Sergeant D decides SAT behaviour; our own SAT implementation with his and Robert's recorded decisions is leading, and Alex Wijn's SAT is a reference only (2026-11-21, see the SAT ground truth block). Testers give input and evidence, never decisions: their requests become tasks labelled `needs-maintainer-ok`. Inside a task the coordinator chooses the technique and reports it afterwards; scope, priority, waivers and the hard stops are asked first. The comms session (`BlueFlame Communication Officer`) is the only one that writes in public and that asks Sergeant D: it posts text the coordinator approved, adds no fact, promises nothing and decides nothing. All session roles: `docs/guides/session-roles.md`.
- **DM default.** DM is the default channel for questions to Robert. When Robert asks in the coordinator session to be asked interactively, that applies to that batch only; the coordinator stamps each answer with `date` and records "interactive, HH:MM" next to his quoted words; the default does not change.
- **Tasks.** Every change starts from a Backlog.md task. Use the `backlog` CLI for every task read and write. Never use the backlog MCP server and never edit `backlog/tasks/*.md` directly.
- **Done needs evidence.** Tick an acceptance criterion only with evidence from the session that produced it: build output, a test run, a capture, a screenshot. For a bug fix, the same reproduction fails on the old code and passes on the fix. A waiver is the maintainer's own words, quoted in the Final Summary, together with the text of the waived AC, the risk that stays and a follow-up task id or "none". Field proof instead of a bench result (Robert, 2026-12-17 and 2026-12-22) needs all three: a red/green test that proves the change, a named public beta that carries the code, and a field signal of that beta that was read back (remote telemetry or a tester's report) and is quoted in the notes. No complaint is not a signal: without one the task stays In Review (`docs/guides/agent-build-and-bench.md`, "Field proof").
- **Build ledger.** Per build one ledger, `OTGW-field-data/_builds/<build>.md` (`scripts/buildledger.py`), is the single truth: a soak, bench result, test or waiver that has no line in it is not evidence, and a different binary than the soaked one needs its own soak line or a waiver line with Robert's words verbatim.
- **Flashing and bench tests.** Only the bench-tester agent (`otgw-bench-tester`) flashes a unit, over USB or OTA, and runs bench tests. It manages every hardware unit on the laptop and chooses the tests. Other agents never flash: the developer builds, then sends the bench request (githash, absolute artifact path, behaviour to check) straight to the bench-tester with a copy to the coordinator. The bench-tester records the evidence and ticks the bench ACs; the developer pushes after its OK.
- **Firmware rules.** No ArduinoJson (ADR-146). No inbound HTTPS or WSS, and outbound TLS only on boards with PSRAM (ADR-218). On 2.x `Serial` is the USB CDC port (every env keeps `ARDUINO_USB_CDC_ON_BOOT=1`) and the PIC link is OTGWSerial on UART0: never write to UART0 (`Serial0`) outside OTGWSerial; debug output goes to telnet. PIC commands only through `addCommandToQueue()`. String literals stay in flash (`F()`, `PSTR()`, the `_P` functions). No `String` class in hot paths (ADR-180). No raw `#ifdef ESP32`/`ESP8266` outside the Platform library: use the `platformXxx()` shims and `HAS_*` flags. The web UI keeps at most the number of API calls in flight that the device reports (`rest_max_inflight`), 2 when it reports none.
- **Versions and commits.** A commit that touches `src/OTGW-firmware/**` or `src/libraries/**` bumps `_VERSION_PRERELEASE` with `bin/bump-prerelease.sh`. Every `TASK-NNN` in a commit message needs its task file staged. The git hooks in `.githooks/` enforce both (`git config core.hooksPath .githooks`).
- **Finish every lane.** Push only after the gates and announced freezes allow it, then `git fetch --prune` and bring your own tree up to date with origin. Once `git cherry origin/dev <branch>` shows your work landed, delete your lane branch locally and on the remote and remove your worktree. Touch only your own branches and worktrees: another session's local commits, dirty tree or branch go to the coordinator. Leftover directories move to `RvdB/OTGW-worktree-leftovers/`, never a blind delete. Checklist: `docs/guides/worktrees.md` (Finish a lane).
- **Gates.** `python evaluate.py --quick` shows no new FAIL. Build only through `build.bat` / `./build.sh`, never `python build.py` directly. Run the tests with `python scripts/run_tests.py`.
- **Discord.** Answer in English (in #nederlandse-ondersteuning always in Dutch, Robert 2026-11-21), answer first, with the real `<@ID>` mention. OTGW32 (OpenTherm Gateway OTGW32) may be named in public and is one of the two supported hardware configurations for firmware 2.0 (Robert, 2026-11-22 and 2026-11-27: the sales start); never state a sales date, price or shop that Robert has not given. Every SAT correction or decision by Sergeant D goes into `docs/sat/decisions/sergeant-d-corrections.md` before it is implemented.
- **Status reports.** A status message that says committed, pushed or build started quotes the output of `git rev-parse --short HEAD` (or the first line of the build log) taken after the command returned, in the same call. Never report from the plan.
<!-- AGENT-CORE END -->

---

## Tasks (MANDATORY)

Every piece of work has a backlog task before any code is written. Use the `backlog` CLI for every read and write (`docs/guides/backlog-cli.md`); version 2.0.5, no MCP server; never a direct edit of a task file. Finished tasks are in `backlog/completed/`. On pickup run `backlog task edit <id> -s "In Progress" -a @claude` FIRST, before any reading or code; share the `--plan` with Robert and wait (not inside /implement-next-task); tick ACs with `--check-ac` as evidence arrives.

Enforced: `backlog-mcp-guard.py` blocks Edit/Write and shell writes (redirection, `sed -i`, `tee`, `cp`, inline scripts) on task files; `.githooks/commit-msg` rejects a `TASK-NNN` without its task file staged. **Windows:** `backlog.cmd` cuts multi-line arguments at the first newline (TASK-1635): call `node <npm-prefix>/node_modules/backlog.md/cli.js` directly or use one `--append-notes` per paragraph. SAT work under TASK-1412: read `docs/sat/sat-low-load-agent-handoff-2026-10-28.md` first.

**Done only with evidence.** Set Done when every AC and DoD item holds with evidence from this session and the Final Summary names it per AC (`docs/guides/pr-checklist.md` first). Leave a task In Progress only when an AC is genuinely not self-verifiable (name it), a DoD item is unmet or a sibling task gates it. **Auto-advance:** after a task take the highest-priority unblocked task; not when Robert asked to stop or the next task needs a plan checkpoint. PIC flash, release, push to `main` and force-push always stop the cycle.

## Design Principles

- **Open questions go to Robert by Discord DM, never as an interactive CLI question** (TASK-1829): one DM per question (his account `384411356616720384`, through the coordinator) with the options, their consequences and a weighed recommendation; never AskUserQuestion. A hard stop needs his explicit yes for that one action, as a reply to a DM naming the action and its target. SAT design questions go to Sergeant D (`.claude/rules/sat-ground-truth.md`).
- **Reuse open source before building your own** (2026-10-14): before writing a library, tool or non-trivial helper, compare at least two maintained, licence-compatible candidates on primary sources against our limits (RAM/flash, no ArduinoJson per ADR-146, no HTTPS, ESP32-S3); record why one won or lost in the task notes. Build it yourself only when none fits.
- **Explain the number** (2026-11-20): before a measurement write down which result would change the decision and the noise floor; after it, name what limits the number from counters or a profile taken during the run, and rule out errors, cached work, code that did not run, bench artefacts (telnet debug flags, loopback, replay) and noise. Keep run count, spread and limiter with the number.
- **Sequence verifiable units** (directive 2026-11-20): split multi-step work into small units that each end in a checkable state and start the next only when the current one is green: the failing test before the fix, the subtraction before the reshape, the baseline before the treatment. Every commit stands on its own.

## Project and firmware rules

Firmware for the NodoShop OpenTherm Gateway, Arduino C/C++, single translation unit. `dev` (2.x) is ESP32-S3 only: one esp32-combo image for the OTGW32 (OT-Direct) and the Original OTGW with an S3 module (PIC); `otgw-1.x.x` is the ESP8266 1.x maintenance line; `release/1.x` is the 1.x release branch (formerly `main`, renamed 2026-12-29) and `release/2.x` the 2.x release branch. Read the firmware rules (listed at the end) before planning firmware work; if you cannot name the C4 component that owns the code, read `docs/c4/c4-context.md`.

## ADR Guidelines

ADRs are in `docs/adr/`; read the relevant ones before changes to architecture, NFRs, API contracts or dependencies.

**Binding ADRs** are the Accepted ADRs with `binding: true` in their frontmatter (`grep -l '^binding: true' docs/adr/ADR-*.md`). ADR-080: a pattern-level ADR names its CI gate in the frontmatter `gate:` field or is labelled guideline-level; `python scripts/adr_governance.py lint` checks it; `tests/test_adr_governance.py` fails when this block differs between CLAUDE.md and AGENTS.md. Before architecture, NFR, API or dependency work run `/adr-kit:context <topic>`.

Accepted ADRs are binding; to reverse one write a superseding ADR. Create an ADR for architecture changes, a new or replaced dependency, an API contract change or build tooling; not for refactors, bug fixes or minor features within existing patterns.

## Build, flash and bench (hard rules)

- Build only with `build.bat` / `./build.sh`; never `python build.py`, `python flash_esp.py` or a direct `pio run`. One build at a time machine-wide, at most 6 compiler jobs (2026-12-19: plus a second heavy slot for one test sweep while Processor Time is below 60 % and free physical RAM above 16 GB, TASK-3590), `esp32-combo` only on `dev`; rebase onto origin/dev first and announce the build start and end to the coordinating 2.0.0 session.
- Only the bench-tester flashes (OTA first, USB only when OTA cannot work); developers send the bench request straight to the bench-tester with a copy to the coordinator, and push after its OK. A filesystem write resets settings: save `/api/v2/settings` first. Never flash PIC firmware over WiFi with OTmonitor (bricks the PIC).
- Commands, targets, per-task cadence, soak recipes: `docs/guides/agent-build-and-bench.md`.

## Bug fixing: reproduce, then prove (maintainer rule)

1. Every new bug is made reproducible: ask the reporter for captures (`capture-mqtt-debug.bat` / `capture-otgw.sh`, broker/HA log, device/info counters); a description alone is not enough.
2. Be very critical of your own fix and collect evidence (logs, captures, screenshots): prove it with real tests, do not believe it.
3. Best evidence is the real situation, else a faithful simulation, run on the OLD code (shows the failure) and on the FIX (shows it gone). A host test that re-implements the code under test proves nothing about it: say so and close the gap on the bench.

## Git push policy

Robert's standing permission: push to `origin/dev` and `origin/otgw-1.x.x` once the task is committed, the build verifies and `python evaluate.py --quick` shows no new failure; docs-only commits (`*.md`, `docs/**`, `backlog/**`, `.claude/**`) skip both gates. Hard stops, each needing explicit per-instance confirmation: any push to `origin/release/1.x`, `origin/release/2.x` or any other `release/*` branch (release flow only, after Robert's go), any force-push (forbidden on `dev`, `otgw-1.x.x` and `release/*`), and any other remote branch. When in doubt, ask.

## Release flows

2.x: `/beta-release-2x`, `/release-2x` (tag on `release/2.x`). 1.x: `/beta-prerelease`, `/release` (`otgw-1.x.x` to `release/1.x`). `dev` has no release CI: builds are local, assets go up with `gh`, draft first.

## Versions and worktrees

A commit that touches `src/OTGW-firmware/**` (except `version.h`) or `src/libraries/**` carries its own prerelease bump via `bin/bump-prerelease.sh` (never `--git`). Single-lane work commits straight on `dev`; never `git add -A` in a shared tree (`docs/guides/versioning-policy.md`, `worktrees.md`).

## Graph and where the rest lives

For firmware structure use the code graph first: `python scripts/graph.py affected|explain|path|query ...`. It covers `src/` with every `.ino` file and rebuilds itself when `src/` changed (about 5 s, no tokens). It is required in three places: before you change a function (`affected <name>`, all callers go in the plan), in the second read of a diff, and for a claim of "never" or "only" together with `git grep`, because calls through macros, pointers and strings are not in it. Never call `graphify` itself. Rules that load with the files they are about: `.claude/rules/sat-ground-truth.md` (SAT files), `.claude/rules/discord.md` (release and Discord files). **Read both at the start** when you are the coordinator or the comms session; **read the SAT rules first** before any statement about SAT without a SAT file open. On `src/` files: `.claude/rules/firmware-coding.md`, `.claude/rules/navigation.md`. Guides: `docs/guides/agent-build-and-bench.md`, `docs/guides/session-roles.md`, `docs/guides/discord-mcp-server.md`; directives: `docs/process/directive-changelog.md`.
