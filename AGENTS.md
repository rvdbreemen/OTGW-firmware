# OTGW-firmware: Codex Agent Instructions

These instructions adapt the repository's Claude guidance for Codex agents. They are project-specific rules for this firmware repository and sit above the generic Backlog.md CLI reference below.

---

<!-- AGENT-CORE START (TASK-1625: identical in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md; guarded by tests/test_agent_core_block.py) -->
## Core rules for every agent

This block is shared word for word by CLAUDE.md, AGENTS.md (Codex) and .github/copilot-instructions.md (Copilot). CLAUDE.md with its `.claude/rules/` files holds the full rule set; where another instruction file disagrees with it, CLAUDE.md wins. Change this block in all three files at once.

- **Lines.** `dev` is the 2.x line: ESP32-S3 only (OTGW32, and the OTGW Classic with an ESP32-S3 module), async and FreeRTOS. `otgw-1.x.x` is the 1.x ESP8266 maintenance line. `main` is the latest public release and is only pushed in the release flow, after Robert's go.
- **Roles.** Robert (maintainer) decides scope, priority, waivers and releases; put an open decision to him as one question with the options, their consequences and your recommendation, by Discord DM (via the coordinator), never as an interactive CLI question; without a DM channel, write it asynchronously in the session and keep working. A hard stop (release, PIC flash, push to main, force-push, merging someone else's PR) needs his explicit yes for that one action, as a reply to a DM that names the action and its target; a general "go on" is no confirmation. Exception: a 2.x public beta through `/beta-release-2x` in its publish window (at most one public beta per 3 hours, published between 07:00 and 22:00) runs on Robert's standing permission (2026-11-14: "Ik wil dat je de release van een beta gewoon uitvoert"), invoked by the coordinator itself; a stable release (`/release-2x`, `/release`) still needs the per-action yes. Sergeant D decides SAT behaviour; our own SAT implementation with his and Robert's recorded decisions is leading, and Alex Wijn's SAT is a reference only (2026-11-21, see the SAT ground truth block). Testers give input and evidence, never decisions: their requests become tasks labelled `needs-maintainer-ok`.
- **DM default.** DM is the default channel for questions to Robert. When Robert asks in the coordinator session to be asked interactively, that applies to that batch only; the coordinator stamps each answer with `date` and records "interactive, HH:MM" next to his quoted words; the default does not change.
- **Tasks.** Every change starts from a Backlog.md task. Use the `backlog` CLI for every task read and write. Never use the backlog MCP server and never edit `backlog/tasks/*.md` directly.
- **Done needs evidence.** Tick an acceptance criterion only with evidence from the session that produced it: build output, a test run, a capture, a screenshot. For a bug fix, the same reproduction fails on the old code and passes on the fix. A waiver is the maintainer's own words, quoted in the Final Summary, together with the text of the waived AC, the risk that stays and a follow-up task id or "none".
- **Build ledger.** Per build one ledger, `OTGW-field-data/_builds/<build>.md` (`scripts/buildledger.py`), is the single truth: a soak, bench result, test or waiver that has no line in it is not evidence, and a different binary than the soaked one needs its own soak line or a waiver line with Robert's words verbatim.
- **Flashing and bench tests.** Only the bench-tester agent (`otgw-bench-tester`) flashes a unit, over USB or OTA, and runs bench tests. It manages every hardware unit on the laptop and chooses the tests. Other agents never flash: the developer builds, then asks the coordinator for a bench run with the githash, the absolute artifact path and the behaviour to check. The bench-tester records the evidence and ticks the bench ACs; the developer pushes after its OK.
- **Firmware rules.** No ArduinoJson (ADR-146). No inbound HTTPS or WSS, and outbound TLS only on boards with PSRAM (ADR-218). On 2.x `Serial` is the USB CDC port (every env keeps `ARDUINO_USB_CDC_ON_BOOT=1`) and the PIC link is OTGWSerial on UART0: never write to UART0 (`Serial0`) outside OTGWSerial; debug output goes to telnet. PIC commands only through `addCommandToQueue()`. String literals stay in flash (`F()`, `PSTR()`, the `_P` functions). No `String` class in hot paths (ADR-180). No raw `#ifdef ESP32`/`ESP8266` outside the Platform library: use the `platformXxx()` shims and `HAS_*` flags. The web UI keeps at most the number of API calls in flight that the device reports (`rest_max_inflight`), 2 when it reports none.
- **Versions and commits.** A commit that touches `src/OTGW-firmware/**` or `src/libraries/**` bumps `_VERSION_PRERELEASE` with `bin/bump-prerelease.sh`. Every `TASK-NNN` in a commit message needs its task file staged. The git hooks in `.githooks/` enforce both (`git config core.hooksPath .githooks`).
- **Finish every lane.** Push only after the gates and announced freezes allow it, then `git fetch --prune` and bring your own tree up to date with origin. Once `git cherry origin/dev <branch>` shows your work landed, delete your lane branch locally and on the remote and remove your worktree. Touch only your own branches and worktrees: another session's local commits, dirty tree or branch go to the coordinator. Leftover directories move to `RvdB/OTGW-worktree-leftovers/`, never a blind delete. Checklist: `docs/guides/worktrees.md` (Finish a lane).
- **Gates.** `python evaluate.py --quick` shows no new FAIL. Build only through `build.bat` / `./build.sh`, never `python build.py` directly. Run the tests with `python scripts/run_tests.py`.
- **Discord.** Answer in English (in #nederlandse-ondersteuning always in Dutch, Robert 2026-11-21), answer first, with the real `<@ID>` mention. OTGW32 (OpenTherm Gateway OTGW32) may be named in public and is one of the two supported hardware configurations for firmware 2.0 (Robert, 2026-11-22 and 2026-11-27: the sales start); never state a sales date, price or shop that Robert has not given. Every SAT correction or decision by Sergeant D goes into `docs/sat/decisions/sergeant-d-corrections.md` before it is implemented.
- **Status reports.** A status message that says committed, pushed or build started quotes the output of `git rev-parse --short HEAD` (or the first line of the build log) taken after the command returned, in the same call. Never report from the plan.
<!-- AGENT-CORE END -->

---

## Task Management

For SAT work under TASK-1412, read `docs/sat/sat-low-load-agent-handoff-2026-10-28.md` before selecting the next task. It links the current execution graph, PID writer order, open decision gates and bench-to-field validation sequence. Live Backlog dependencies take precedence over an older graph snapshot.

Every meaningful code or documentation change should be backed by a Backlog task before implementation work starts. Use the `backlog` CLI for reading, creating, updating, and completing tasks.

Codex agents must not edit files in `backlog/tasks/` directly, and must not use the backlog MCP server: it indexes only one worktree and serves stale cached task state across worktrees (verified 2026-05-05, see CLAUDE.md). The CLI reference below is the interface.

Before marking a task `Done`, run through `docs/guides/pr-checklist.md`. A clean build is the minimum bar; the checklist covers hardware, browser, MQTT, and smoke-test expectations that compile checks do not cover.

After marking a task `Done`, commit the completed task changes and push the branch to its configured upstream. Keep commits narrow: stage only files that belong to the completed task and leave unrelated local changes untouched.

`backlog task list` works (the old "returns empty" note did not reproduce, TASK-1635). Read task files directly only as a read-only fallback, never to modify them. On Windows, never pass a multi-line argument through `backlog.cmd`: cmd.exe cuts the argument list at the first newline and silently drops every later flag; call `node <npm-prefix>/node_modules/backlog.md/cli.js` directly instead.

---

## Design Principles

- KISS: choose the simplest solution that works and explain tradeoffs when complexity is optional.
- YAGNI: do not add behavior for hypothetical future needs.
- Minimal change surface: keep changes small, focused, and justified by the task.
- Comments describe the present system. Avoid defensive comments about hypothetical modes or future work; if the concern is real, create a Backlog task.
- Fix the documentation before renaming identifiers when the identifier is still semantically correct and only the comment or docstring is stale.
- Open questions go to Robert by Discord DM, never as an interactive CLI question, with a weighed recommendation (maintainer directive 2026-10-29, route changed 2026-11-12, TASK-1829): when a decision is open (scope, a trade-off, an AC that cannot be evidenced, a waiver, a priority, anything only the maintainer can weigh), put it to Robert by Discord DM (his account `384411356616720384`; the coordinator owns the DM channel and relays the answer): one question per message, the concrete options with their consequences, and your recommendation, critically weighed (what you considered, the trade-off, why it wins, the main risk). Never use AskUserQuestion or another blocking question: Robert, 2026-11-12: "Vragen die je wilt stellen aan mij mogen niet meer interactief via de CLI, maar mag je via DM aan mij voorleggen." Keep working on what is not blocked while you wait. Only when the DM channel is not available, write the question asynchronously as plain text in the session. Hard stops may be confirmed by DM too (Robert, DM 1570221009511125012, 2026-11-12: "B"), but only by an explicit yes for that one action, as a reply to a DM that names the action and its target (version, branch, unit). Do not decide it silently, do not leave it only in task notes, and do not bundle several open decisions in one message. SAT design questions still go to Sergeant D under the SAT ground truth rules.
- Explain the number (maintainer directive 2026-11-20): before a measurement, write down which result would change the decision and the noise floor; after it, name what limits the number from counters taken during the run and rule out errors, skipped or cached work, code that did not run, bench artefacts (telnet debug flags, loopback, replay) and noise. Keep the run count, the spread and the limiter with the number.
- Sequence verifiable units (maintainer directive 2026-11-20): split multi-step work into small units that each end in a checkable state, and continue only when the current unit is green. Deliver in the order that proves the work: failing test before the fix, subtraction before the reshape, baseline before the treatment; every commit stands on its own.

---

## Project Overview

This repository contains ESP8266 and ESP32 firmware for the NodoShop OpenTherm Gateway, including Web UI, MQTT, REST API, TCP serial bridge, Home Assistant integration, OTGW32 support, and SAT-related work.

- Platform: on `dev` (2.x) ESP32-S3 only (OTGW32, and the OTGW Classic with an ESP32-S3 module); the ESP8266 (NodeMCU/Wemos D1 mini, tight RAM budget) is the 1.x line on `otgw-1.x.x`.
- Language: Arduino C/C++ in `.ino` files, built as a single translation unit.
- Serial: on 2.x `Serial` is USB CDC (`ARDUINO_USB_CDC_ON_BOOT=1`); the PIC link is OTGWSerial on UART0. Never write to UART0 (`Serial0`) outside OTGWSerial.
- Debug: use `DebugTln()`, `DebugTf()`, and related debug helpers. They go to Telnet port 23; do not use `Serial.print()`.
- Branches (model changed 2026-06-20): `dev` is the DEFAULT line and carries the 2.0.0 ESP32-S3-only async + FreeRTOS firmware (epic TASK-865; ESP8266 dropped; former `feature-2.0.0-esp32s3-async`). `otgw-1.x.x` is the 1.5.x/1.6.x maintenance/LTS line (the former `dev`). `main` is ALWAYS the latest public release. Default to the current branch and port fixes between `dev` and `otgw-1.x.x` deliberately.

---

## Critical Coding Rules

### PROGMEM strings

Keep string literals in flash wherever practical:

```cpp
DebugTln(F("Message"));
DebugTf(PSTR("Value: %d\r\n"), value);
snprintf_P(buf, size, PSTR("fmt: %s"), str);
```

Use `strcmp_P()` and `strcasecmp_P()` with `PSTR()` for flash-resident string comparisons. Use `memcmp_P()` for binary data; do not use `strncmp_P()` or `strstr_P()` on binary payloads.

### JSON

Do not add ArduinoJson. This firmware builds JSON manually with `snprintf_P()` / `sendJsonMapEntry()` and parses with `parseJsonKVLine()`.

### String usage

Avoid Arduino `String` in hot paths, especially areas covered by ADR-180: SAT, MQTT, REST, OTGW-Core, and OTDirect. Prefer fixed buffers with `strlcpy()` and `snprintf_P()`. `String` is acceptable only in setup or one-off paths where the local pattern already allows it.

### File serving

Stream files instead of loading them into RAM. Files larger than roughly 2 KB should use `httpServer.streamFile()`. `index.html` is too large for `readString()` style handling.

### HTTP and WebSocket

Do not add HTTPS or WSS support in firmware. This project targets trusted LAN deployment; REST can sit behind an HTTPS reverse proxy, while WebSocket assumptions remain plain WS.

### ESP Platform Abstraction

The 2.0.0 branch carries an explicit platform abstraction. **No `#if(def) ESP8266`, `#if(def) ESP32`, `#if(def) ARDUINO_ARCH_ESP*`, or `#if(def) BOARD_NODOSHOP_ESP*` may appear outside the allowlisted abstraction files.** The allowlist is: `src/libraries/Platform/src/platform.h`, `platform_esp8266.h`, `platform_esp32.h`, `boards.h`, and the `OTGW-ModUpdateServer{.h,-esp32.h,-impl.h}` trio.

Application code must instead:

- Call `platformXxx()` shims from `platform_*.h` for any divergent API (heap, hostname, MAC, reset, NTP, LED, JSON tx, WiFi, BLE, ...). If the shim you need does not exist, **add it first** in both `platform_esp8266.h` and `platform_esp32.h` (use an inline no-op stub on the platform where the feature is absent), then call it unguarded from application code.
- Gate optional features with `HAS_*` capability flags from `boards.h` (`HAS_PIC`, `HAS_DIRECT_OT`, `HAS_ETH_CAPABLE`, `HAS_OLED_CAPABLE`, `HAS_SAT_BLE`, `HAS_WEATHER_FORECAST`, etc.). If your feature has no flag yet, add one to `boards.h` first.
- Never reference raw board macros (`BOARD_NODOSHOP_ESP32`, ...) outside `boards.h`. Those decide which `HAS_*` flags are set; the rest of the firmware sees only the `HAS_*` flags.
- Never call `ESP.getXxx()` directly when a `platformXxx()` shim exists (`platformFreeHeap`, `platformMinFreeHeap`, `platformMaxFreeBlock`, `platformHeapFragmentation`, `platformRestart`, `platformChipId`, `platformFlashChip*`, ...). Bypassing the shim is a quieter form of the same leak.

When adding a feature that diverges per platform, write the shim or the `HAS_*` flag first, the application code second. Platform headers are the public API of the abstraction; `.ino` files are clients.

`evaluate.py::check_esp_abstraction_boundary()` enforces this with a baseline-ratchet: FAIL on any new violation above `ESP_ABSTRACTION_BASELINE`, WARN while any pre-existing violation remains. The current baseline, full leak inventory, and tiered remediation plan live in `docs/audits/2026-05-28-esp-abstraction-leak-audit.md` (TASK-739) and tasks TASK-740..746. Every remediation tier task must lower `ESP_ABSTRACTION_BASELINE` in `evaluate.py` as part of its Definition of Done.

### Architecture rules

- PIC commands must go through `addCommandToQueue()`. Do not write command bytes directly to the PIC serial path.
- Timers should use `DECLARE_TIMER_SEC()` / `DECLARE_TIMER_MS()` plus `DUE()` from `safeTimers.h`.
- `doBackgroundTasks()` can re-enter, including while `doAutoConfigure()` is reading files. Shared scratch state needs an explicit acquisition contract, such as the ADR-090 RAII or in-use flag pattern.
- Prefer typed control flow with `enum class` or numeric IDs. Do not use string tokens as discriminators.
- Frontend JavaScript must support current Chrome, Firefox, and Safari plus two versions. Check element existence, use `try/catch` around `JSON.parse`, verify `response.ok`, and attach `.catch()` to async flows.
- Web UI assets live in `src/OTGW-firmware/data/` and ship as a LittleFS image. Use `python build.py`, not direct PlatformIO, when rebuilding firmware/filesystem artifacts.
- The log container contract is `.ot-log-content { white-space: pre; }`; `\n` is the line separator. Prefer `textContent` over `innerHTML` for plain log text.

### Naming conventions

- Variables and functions: camelCase, for example `settingHostname` and `startWiFi`.
- Constants: upper snake case, for example `CMSG_SIZE`.
- Persistent setting globals use the `setting` prefix when following existing legacy patterns.

---

## Settings and State Architecture

Follow ADR-051:

- `OTGWSettings settings` is persistent and serialized to LittleFS.
- `OTGWState state` is transient and must not be persisted.
- Settings/state use two-level subsections and Hungarian prefixes: `b` for bool, `s` for char arrays, `i` for integer, and `f` for float.
- Access should look like `settings.mqtt.sBroker` and `state.otgw.bOnline`.

---

## REST API

- `/api/v2/` is the current API surface.
- Dispatch lives in `kV2Routes[]` in `restAPI.ino`.
- Use `sendApiError(httpCode, F("message"))` for REST errors.

---

## ADR Guidelines

ADRs live in `docs/adr/`. Read relevant ADRs before architecture, NFR, API contract, dependency, build tooling, or shared pattern changes.

**Binding ADRs** (pattern-level, enforced by `evaluate.py` or tests — see ADR-080). The ADR frontmatter `binding: true` is the source of truth (TASK-1183): `scripts/adr_governance.py` reads it, and `tests/test_adr_governance.py` fails when this list differs from it or when this block differs between CLAUDE.md and AGENTS.md:
- **ADR-088**: MQTT status-burst windowing + post-burst cooldown (gated by `check_status_publishers_wrap_burst`, `check_status_burst_cooldown_bound`, `check_drip_consults_deferred` in evaluate.py)
- **ADR-091**: Design-system class drift gate (gated by `check_design_system_drift` in evaluate.py; WARN for one release, TASK-480 promotes to FAIL)
- **ADR-097**: MQTT publish gating by source and per-MsgID slave-echo classification (gated by `check_ps_summary_master_topic_gate` in evaluate.py)
- **ADR-101**: Flat per-value MQTT topics over aggregated JSON payloads (declared gate `bin/adr-judge`; the pre-commit hook that runs it is off by default since 2026-05-31, so no automatic gate runs today: checked at PR review)
- **ADR-146**: No ArduinoJson: the hand-rolled streaming JSON writer (JsonEmit) on the ESP32-S3 REST path (gated by `check_no_arduinojson` in evaluate.py)
- **ADR-177**: Keep the PIC byte stream verbatim from the serial task to every consumer (declared gate: the adr-judge declarative rules on the raw-path files; the pre-commit hook that runs adr-judge is off by default since 2026-05-31, so no automatic gate runs today: checked at PR review)
- **ADR-201**: Combo board detection persists only a positive PIC verdict and re-probes every boot (gated by `tests/test_board_detect_persist_gate.py`, which compiles the real detection blocks and fails on a mutant that persists a no-PIC verdict)
- **ADR-217**: While SAT is enabled the Classic port 25238 bridge filters inbound lines and drops CV control commands and binary data; byte-transparent with SAT off (gated by `tests/test_bridge25238_sat_filter.py`, which compiles the real `handlePICSerial()` and fails on the code from before the ADR)
- **ADR-239**: The first 32 bytes of RTC slow memory belong to the safeboot updater: the main firmware holds them with the `g_rtcSafebootGuard` guard in `.rtc.data` and keeps every RTC_NOINIT record at 0x50000220 or higher (gated by `scripts/check_rtc_layout.py`, which build.py runs on every ESP32 ELF, and `tests/test_rtc_layout_check.py`)
- **ADR-242**: OT-Direct state has one writer: a command from another FreeRTOS task (REST, settings) is not handled on that task but pushed to the ordered text ring `otdCmdTextRing` and run by `handleOTDirectCommand()` on the loop task (gated by `tests/test_otd_loop_task_commands.py`, which compiles the real ring and `addCommandToQueue()` path and fails on the code from before the ADR)

**Structural / architectural ADRs** (reviewed at PR, no automated gate — see ADR-080):
- **ADR-044**: Single-point-of-instantiation for globals
- **ADR-051**: Settings/State architecture (dual encapsulating structs, Hungarian prefix, two-level sections)
- **ADR-056**: Protected admin endpoint security and secret-handling contract (HTTP Basic Auth + CSRF same-origin enforcement on admin routes; supersedes ADR-054)
- **ADR-077**: Streaming MQTT HA discovery architecture
- **ADR-078**: MQTT sub-command dispatch tables (replaces chained `strcasecmp_P` blocks)
- **ADR-079**: Per-component type headers (`<Component>types.h` pattern, amendment to ADR-051)
- **ADR-080**: Binding ADR rules must have a CI gate (meta-rule)
- **ADR-081**: Types merge into `<Component>stuff.h` when both exist (amendment to ADR-079)
- **ADR-090**: Re-entrancy guard pattern for shared scratch buffers (guideline-level per ADR-080: 2 instances in MQTTstuff.ino, RAII `MQTTAutoConfigSessionLock` preferred for new code)
- **ADR-167**: Heap tier machine and per-consumer gating retired on this branch (supersedes ADR-089 and ADR-121). `getHeapHealth()` keeps ADR-030's 3072/5120/8192 ladder for emergency recovery and tier-entry telemetry only; `canSendWebSocket()` / `canPublishMQTT()` block on CRITICAL and nothing else. No CI gate: the four `evaluate.py` gates that enforced ADR-089/ADR-121 were removed with the code (TASK-1036)
- **ADR-180**: No `String` class in hot-path source files (SAT*, MQTTstuff, restAPI, OTGW-Core, OTDirect); guideline-level per ADR-080, `evaluate.py` reports WARN with call sites. Re-homes the rule from the superseded ADR-004

Accepted ADRs are binding. To reverse a decision, create a superseding ADR instead of editing the accepted ADR.

Create an ADR for architecture changes, new or replaced dependencies, API contract changes, and build tooling changes. Do not create ADRs for ordinary refactors, bug fixes, or small features that fit existing patterns.

New pattern-level ADRs must either reference their CI gate in `evaluate.py` or `tests/`, or explicitly mark themselves guideline-level in the status line.

This project also uses adr-kit. Use the repository's adr-kit workflow when authoring ADRs, follow its coding/review instructions during ADR-sensitive work, and keep ADRs in `docs/adr/ADR-XXX-title.md`. Status moves from `Proposed` to `Accepted`; accepted ADRs are immutable except through superseding ADRs.

---

## Build and Verification Commands

**Builds on this machine (maintainer directive, 2026-10-29): one build at a time across ALL agents and sessions, never two in parallel, also not in different worktrees; at most 4 compiler jobs (`build.py` caps `pio_jobs()` at 4, TASK-1456); on `dev` build `esp32-combo` only (the plain wrapper), no separate esp32 / esp32-classic builds, also not for `HAS_*`/platform changes.** A session announces its build to the coordinating 2.0.0 session before it starts and when it ends. **Enforced (TASK-1488):** `build.py` takes a machine-wide lock (`%LOCALAPPDATA%/OTGW-build/build.lock`, shared by every worktree and session); a second build waits until the first ends (it prints the holder), a dead holder's lock is taken over, and `OTGW_BUILD_LOCK_WAIT=<minutes>` bounds the wait (0 = refuse, exit 3). A worktree only gets the lock once its `build.py` contains it: rebase onto origin/dev before building. Direct `pio run` bypasses the lock and is not allowed for that reason.

**Per-task cadence (maintainer directive, 2026-10-30, replaces the 2026-10-29 batch of 4 tasks): every finished firmware task is bench-tested before its zip is published.** Per task: host tests red on the old code and green on the fix, `python evaluate.py --quick`, its own prerelease bump (the pre-commit hook enforces one tag per firmware commit, so testers keep their A/B signal) and a commit. Then the developer builds esp32-combo from that HEAD. The bench-tester agent (`otgw-bench-tester`, maintainer directive 2026-11-11) flashes that build on a bench unit, checks that the device reports the githash, bench-tests that task's behaviour with the tests it chooses, records the evidence and ticks the bench ACs. The developer requests the run through the coordinator (githash, absolute artifact path, behaviour to check, and for a bug the old-code reproduction), never flashes itself, and does not rebuild in that worktree until the bench-tester confirms the flash. Only after the bench-tester's passing report: push, `discord-post-build.sh`, the #alpha-testing note and the ledger rows. A failed bench test publishes nothing: fix it, build again and request a new bench run. Tasks that are ready at the same moment may share one build, but each task's behaviour is bench-tested before the zip is posted, and the post's `-m` names every covered tag. At most 3 hours between two builds while work lands. A rebase before the push means a rebuild from the rebased HEAD, because the post script refuses a zip whose githash is not HEAD; the bench-tester then flashes the rebuilt zip and checks its githash and health before it is posted. Docs-only commits may still push at any time, except while a build for a push is running. Independent tasks may be implemented in parallel in their own worktrees (agents edit and test, the lead merges, bumps and commits one at a time).

**Every alpha tag on `dev` is published (maintainer directive, 2026-10-29), also when another session or agent built it.** Protocol:
1. The session that pushes a firmware commit (new `_VERSION_PRERELEASE`) builds esp32-combo from its pushed HEAD (or from the committed HEAD it is about to push, after the final rebase) and runs `bash scripts/discord-post-build.sh -m "TASK-NNN: <one-line change>"` from that worktree. The script refuses unless the zip githash is HEAD and `src/` is clean, so a pre-rebase build cannot be posted: rebuild after the rebase.
2. When the build slot or memory does not allow a separate build, the next posted zip covers the tag; its post and `-m` line name every covered tag.
3. The pushing session messages the coordinating 2.0.0 session with tag, commit, tasks and evidence. The coordinator posts the plain-language report in #alpha-testing (several tags may share one message) and keeps the ledger `.claude/alpha-build-ledger.local.md` in the main dev tree (gitignored).
4. Before every post the coordinator compares the ledger with `git log -G"_VERSION_PRERELEASE" origin/dev -- src/OTGW-firmware/version.h`; any tag that is neither posted nor named as covered is published with the next zip.

Use `build.py` rather than calling PlatformIO directly:

```bash
python build.py             # firmware + filesystem, esp32-combo only (default)
python build.py --target all  # not used on dev: combo only (maintainer 2026-10-29)
python build.py --firmware
python build.py --clean
python evaluate.py
python evaluate.py --quick
```

Run the smallest verification that proves the change, then broaden when the change touches shared behavior, build tooling, network services, or public APIs.

---

## Important Constraints

- Never write to UART0 (`Serial0`) outside OTGWSerial; on 2.x it is the PIC serial link (`Serial` is USB CDC).
- Never flash PIC firmware over WiFi using OTmonitor; that can brick the PIC.
- Never add HTTPS or WSS support.
- Always use `addCommandToQueue()` for OTGW/PIC commands.
- Always validate buffer sizes before string operations.
- Always call `feedWatchDog()` in long-running loops.

---

## Project Navigation

Start with `docs/c4/c4-context.md` and `docs/c4/c4-component.md` when you do not already know the owning component.

Read these before touching specific areas:

| Scenario | Read before starting |
|---|---|
| MQTT publishing bug | `docs/c4/c4-component-integration-layer.md`, `docs/api/MQTT.md`, `docs/c4/c4-code-mqtt.md` |
| OpenTherm message parsing | `docs/c4/c4-component-opentherm-core.md`, OpenTherm spec v4.2, `docs/c4/c4-code-otgw-core.md` |
| Web UI bug | `docs/c4/c4-component-web-interface.md`, `docs/c4/c4-code-web-assets.md` |
| New REST endpoint | `docs/c4/c4-component-integration-layer.md`, `docs/c4/c4-code-rest-api.md` |
| New MQTT topic | `docs/api/MQTT.md`, `docs/c4/c4-code-mqtt.md`, relevant ADRs |
| Settings/config change | `docs/c4/c4-component-configuration-state.md`, ADR-051, `docs/c4/c4-code-settings.md` |
| Network/WiFi/OTA change | `docs/c4/c4-component-network.md`, `docs/c4/c4-code-network.md` |
| SAT/BLE feature | `docs/c4/c4-component-smart-thermostat.md`, `other-projects/SAT-develop/ (reference)`, `docs/sat/firmware-sat-spec.md`, `docs/sat/alex-sat-5.1.0-delta.md` (see "SAT ground truth" below) |
| ESP32 port/feature | `docs/c4/c4-container.md`, `other-projects/OT-Thing-OTGW32/`, relevant ADRs |
| OpenTherm protocol/message IDs | `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md` |
| MQTT/REST/WebSocket API change | `docs/api/MQTT.md`, `docs/api/WEBSOCKET_FLOW.md` |
| Architecture change | `docs/c4/c4-context.md`, `docs/c4/c4-component.md`, relevant ADRs, and a new ADR if needed |
| New dependency | Relevant ADRs, PROGMEM/RAM budget check, and a new ADR |

C4 component files in `docs/c4/`:

| File | Covers |
|---|---|
| `c4-component-opentherm-core.md` | OT protocol, OTGW-Core, OTDirect, PIC serial |
| `c4-component-integration-layer.md` | MQTT, REST API, WebSocket, Home Assistant auto-config |
| `c4-component-web-interface.md` | Web UI, FSexplorer, file serving |
| `c4-component-network.md` | WiFi, Ethernet, OTA, mDNS, NTP |
| `c4-component-smart-thermostat.md` | SAT, BLE, simulation mode |
| `c4-component-sensors-hardware.md` | Dallas, S0 pulse counter, OLED |
| `c4-component-configuration-state.md` | Settings persistence, `OTGWSettings`, `OTGWState` |

Code-level C4 docs are also in `docs/c4/` and cover MQTT, network, OTDirect, OTGW-Core, REST API, SAT, sensors, settings, utilities, and web assets.

Reference implementations in `other-projects/` are read-only references. Do not copy them verbatim:

| Directory | When to read |
|---|---|
| `other-projects/OT-Thing-OTGW32/` | ESP32 port, OTDirect, Ethernet, BLE |
| `other-projects/SAT-develop/ (reference)` | SAT subsystem and BLE protocol |
| `other-projects/otgw-6.6/` | PIC command set and response timing |
| `other-projects/otmonitor-6.6/` | How a mature client drives the PIC |

If you cannot name the C4 component that owns the code you are about to change, stop and read `docs/c4/c4-context.md` first.

---

<!-- SAT-GROUND-TRUTH START (identical in CLAUDE.md and AGENTS.md; tests/test_sat_ground_truth_block.py) -->
## SAT ground truth: our implementation is leading (maintainer directive, 2026-11-21; replaces the 2026-10-22 ranking)

SAT (Smart Autotune Thermostat) was designed on paper by Sergeant D (George) and first turned into code by Alex Wijn (Alexwijn) as a Python Home Assistant component. Our firmware started as a port of that code at commit `7beaaf531ee99dc74a19ac74f3c06ce7f2922cfb` (2026-03-18, then branch `releases/thermo-nova`). Since then Sergeant D and Robert have recorded hundreds of decisions and new rules that go beyond it. Robert, 2026-11-21: "De implementatie die wij hebben van SAT is leidend. En alle keuzes die George heeft gemaakt en ik heb gemaakt, zijn tezamen de SAT-implementatie." Alex's code "is niet langer de leidende implementatie, maar goede referentie en we willen uitgelijnd blijven met deze implementatie": we borrow from it when needed, learn from it and refer to it. Sergeant D stays the SAT designer and decides SAT behaviour.

**Ground truth, in this order:**
1. Sergeant D's recorded corrections and decisions, and Robert's SAT decisions, in `docs/sat/decisions/sergeant-d-corrections.md` (one numbered entry each, with date and Discord link).
   The register is private since 2026-11-21 (maintainer directive): it lives in the private repo rvdbreemen/OTGW-sat-decisions, mounted as the submodule `docs/sat/decisions/`; public files, commits, ADRs and Discord posts refer to entries by number and never quote them.
2. Our SAT implementation: `src/OTGW-firmware/SAT*.ino`, `SATtypes.h`, the SAT ADRs in `docs/adr/` and `docs/sat/firmware-sat-spec.md`. Where the code and a recorded decision disagree, the decision wins and the code is a bug.
3. The OpenTherm specification and the OpenTherm application notes (`docs/opentherm specification/`, `other-projects/OT-Spec/`), and field data from testers (captures, long-run recordings).
4. Reference, not leading: Alex Wijn's SAT at its latest 5.x release (maintainer directive 2026-11-28: "From now on always compare to latest SAT component from Alexwijm 5.x."), `https://github.com/Alexwijn/SAT/releases`, local snapshot `other-projects/SAT-develop/` at the commit in its `UPSTREAM_COMMIT` (release 5.1.0 = 9c2fad9, 2026-11-25; the folder name is historical). Comparisons with Alex's code use that release. Older citations at 7beaaf5 or at develop ba515c8 stay valid, and `docs/sat/thermo-nova-spec.md` describes 7beaaf5 and is historical (ADR-329); check them with `git -C ../OTGW-reference/SAT-git show <commit>:custom_components/sat/<file>` (full upstream clone next to the repo).

**Rules for every statement about SAT behaviour** (in a plan, task note, ADR, spec, Discord post or review):
- Always factual. Cite the source as `file:line` (our firmware, or `custom_components/sat/<file>:<line>` at a named commit of Alex's code) and open that location in the current session before citing it. No citation, no claim.
- Never fill a gap with plausible behaviour. If neither the code nor a recorded decision shows it, write "not found in the code" and ask Sergeant D.
- Describe behaviour in time order from the code (what happens first, what triggers the next step, which timers run). The start-up sequence and the suppression mechanism are the known hallucination hot spots: for those, trace every path and write a timeline.
- **When Sergeant D refers to thermo-nova or to Alex Wijn's SAT, treat it as a reason to look at that code, not as ground truth.** Compare our implementation with his: give Sergeant D the factual differences, the pros and cons of each, and a recommendation how to proceed. Base the comparison on every relevant recorded decision in `docs/sat/decisions/sergeant-d-corrections.md`, on our own rules, on the OpenTherm specification and the OpenTherm Application Functional Specification v1.1f (`other-projects/OT-Spec/`, the low-load application note Robert means, 2026-11-21), and where useful on internet research and simulations. The comparison follows the evidence both ways: it may conclude that Alex's way is better on a point, and then we borrow it through a normal decision.
- **Field data validates our implementation.** Use tester captures to check that our SAT does what the recorded decisions say, and replay the same data through both implementations to learn how each behaves.
- **Every correction or decision by Sergeant D is recorded in `docs/sat/decisions/sergeant-d-corrections.md`, in the same session and before the change it leads to is implemented** (maintainer directive, 2026-10-23). This covers corrections of our claims or code, answers to our questions, and choices between options, also when they arrive as a one-line reply on Discord. One numbered entry per item: date, his words quoted verbatim, the Discord message link, what it settles compared with our firmware and, where relevant, Alex's code (`file:line`), the task it drives, and what stays open. When a reply is short or ambiguous, record the reading you act on as an interpretation and say so. A later entry that changes an earlier one names the earlier entry; old entries are never rewritten. After adding an entry, refresh the provenance index with `python scripts/sat_corrections_index.py --update` (TASK-1630).
- **Every SAT decision is checked against Sergeant D's recorded decisions before it is taken** (maintainer directive, 2026-10-23). Read `docs/sat/decisions/sergeant-d-corrections.md` first. A plan, review, ADR, spec change or Discord answer about SAT names the entries it relies on and says, per relevant entry, whether it agrees. A conflict with an entry is never resolved silently: report it with the entry number and the citations, and put it to Sergeant D. A reviewer checks the same list and treats an unmentioned conflict as a finding.
- **Unclear SAT behaviour is resolved by questioning Sergeant D step by step, on facts** (maintainer directives, 2026-10-24 and 2026-11-21): discuss with him on the basis of the code, our rules, the specification and field data. Ask one question per Discord message, in plain English (he is a Greek native speaker), with the possible answers (A/B/C, each with its consequence and its citation) and our recommendation of the best one, and wait for his answer in the chat before the next question. Pace the questions to his presence (maintainer directive, 2026-10-25): while he is active (he just answered a question), post the next queued question at once, however little time has passed. Check the chat every hour. If he does not react within the first hour after a question, wait quietly: no post while he is away. As soon as he is back (any new message from him in the channel), ask the first open question again, short, with a link to the original; he may simply have forgotten it. Keep the queue and each question's status in `docs/sat/decisions/open-questions.md` (status words queued, asked, answered, dropped; refresh its Live queue with `python scripts/sat_open_questions.py --update`, TASK-1629); record every answer in `docs/sat/decisions/sergeant-d-corrections.md` before acting on it, and turn each decided answer into a backlog task that implements it. Take the time: an open question blocks the implementation, never a guess.
- Before changing how SAT controls the boiler, the plan quotes our current implementation of that area and the recorded decisions it rests on, names how Alex's code handles it where that helps (with citations), and waits for Sergeant D's OK (see `.claude/skills/implement-next-task/SKILL.md`, step 4). Arguments from memory do not count.
- A claimed difference between Alex's code and our firmware is published only after a second reader has opened both citations and tried to refute it.
- Refresh `other-projects/SAT-develop/` only on purpose, when a newer 5.x release is published: one commit that records the new release tag and commit in its `UPSTREAM_COMMIT` and in the other-projects README, and says what changed. Never update the local copy silently.
<!-- SAT-GROUND-TRUTH END -->

---

<!-- BACKLOG.MD GUIDELINES START -->
# Instructions for the usage of Backlog.md CLI Tool

## Backlog.md: Comprehensive Project Management Tool via CLI

### Assistant Objective

Efficiently manage all project tasks, status, and documentation using the Backlog.md CLI, ensuring all project metadata
remains fully synchronized and up-to-date.

### Core Capabilities

- ✅ **Task Management**: Create, edit, assign, prioritize, and track tasks with full metadata
- ✅ **Search**: Fuzzy search across tasks, documents, and decisions with `backlog search`
- ✅ **Acceptance Criteria**: Granular control with add/remove/check/uncheck by index
- ✅ **Definition of Done checklists**: Per-task DoD items with add/remove/check/uncheck
- ✅ **Board Visualization**: Terminal-based Kanban board (`backlog board`) and web UI (`backlog browser`)
- ✅ **Git Integration**: Automatic tracking of task states across branches
- ✅ **Dependencies**: Task relationships and subtask hierarchies
- ✅ **Documentation & Decisions**: Structured docs and architectural decision records
- ✅ **Export & Reporting**: Generate markdown reports and board snapshots
- ✅ **AI-Optimized**: `--plain` flag provides clean text output for AI processing

### Why This Matters to You (AI Agent)

1. **Comprehensive system** - Full project management capabilities through CLI
2. **The CLI is the interface** - All operations go through `backlog` commands
3. **Unified interaction model** - You can use CLI for both reading (`backlog task 1 --plain`) and writing (
   `backlog task edit 1`)
4. **Metadata stays synchronized** - The CLI handles all the complex relationships

### Key Understanding

- **Tasks** live in `backlog/tasks/` as `task-<id> - <title>.md` files
- **You interact via CLI only**: `backlog task create`, `backlog task edit`, etc.
- **Use `--plain` flag** for AI-friendly output when viewing/listing
- **Never bypass the CLI** - It handles Git, metadata, file naming, and relationships

---

# ⚠️ CRITICAL: NEVER EDIT TASK FILES DIRECTLY. Edit Only via CLI

**ALL task operations MUST use the Backlog.md CLI commands**

- ✅ **DO**: Use `backlog task edit` and other CLI commands
- ✅ **DO**: Use `backlog task create` to create new tasks
- ✅ **DO**: Use `backlog task edit <id> --check-ac <index>` to mark acceptance criteria
- ❌ **DON'T**: Edit markdown files directly
- ❌ **DON'T**: Manually change checkboxes in files
- ❌ **DON'T**: Add or modify text in task files without using CLI

**Why?** Direct file editing breaks metadata synchronization, Git tracking, and task relationships.

---

## 1. Source of Truth & File Structure

### 📖 **UNDERSTANDING** (What you'll see when reading)

- Markdown task files live under **`backlog/tasks/`** (drafts under **`backlog/drafts/`**)
- Files are named: `task-<id> - <title>.md` (e.g., `task-42 - Add GraphQL resolver.md`)
- Project documentation is in **`backlog/docs/`**
- Project decisions are in **`backlog/decisions/`**

### 🔧 **ACTING** (How to change things)

- **All task operations MUST use the Backlog.md CLI tool**
- This ensures metadata is correctly updated and the project stays in sync
- **Always use `--plain` flag** when listing or viewing tasks for AI-friendly text output

---

## 2. Common Mistakes to Avoid

### ❌ **WRONG: Direct File Editing**

```markdown
# DON'T DO THIS:

1. Open backlog/tasks/task-7 - Feature.md in editor
2. Change "- [ ]" to "- [x]" manually
3. Add notes or final summary directly to the file
4. Save the file
```

### ✅ **CORRECT: Using CLI Commands**

```bash
# DO THIS INSTEAD:
backlog task edit 7 --check-ac 1  # Mark AC #1 as complete
backlog task edit 7 --notes "Implementation complete"  # Add notes
backlog task edit 7 --final-summary "PR-style summary"  # Add final summary
backlog task edit 7 -s "In Progress" -a @agent-k  # Multiple commands: change status and assign the task when you start working on the task
```

---

## 3. Understanding Task Format (Read-Only Reference)

⚠️ **FORMAT REFERENCE ONLY** - The following sections show what you'll SEE in task files.
**Never edit these directly! Use CLI commands to make changes.**

### Task Structure You'll See

```markdown
---
id: task-42
title: Add GraphQL resolver
status: To Do
assignee: [@sara]
labels: [backend, api]
---

## Description

Brief explanation of the task purpose.

## Acceptance Criteria

<!-- AC:BEGIN -->

- [ ] #1 First criterion
- [x] #2 Second criterion (completed)
- [ ] #3 Third criterion

<!-- AC:END -->

## Definition of Done

<!-- DOD:BEGIN -->

- [ ] #1 Tests pass
- [ ] #2 Docs updated

<!-- DOD:END -->

## Implementation Plan

1. Research approach
2. Implement solution

## Implementation Notes

Progress notes captured during implementation.

## Final Summary

PR-style summary of what was implemented.
```

### How to Modify Each Section

| What You Want to Change | CLI Command to Use                                       |
|-------------------------|----------------------------------------------------------|
| Title                   | `backlog task edit 42 -t "New Title"`                    |
| Status                  | `backlog task edit 42 -s "In Progress"`                  |
| Assignee                | `backlog task edit 42 -a @sara`                          |
| Labels                  | `backlog task edit 42 -l backend,api`                    |
| Description             | `backlog task edit 42 -d "New description"`              |
| Add AC                  | `backlog task edit 42 --ac "New criterion"`              |
| Add DoD                 | `backlog task edit 42 --dod "Ship notes"`                |
| Check AC #1             | `backlog task edit 42 --check-ac 1`                      |
| Check DoD #1            | `backlog task edit 42 --check-dod 1`                     |
| Uncheck AC #2           | `backlog task edit 42 --uncheck-ac 2`                    |
| Uncheck DoD #2          | `backlog task edit 42 --uncheck-dod 2`                   |
| Remove AC #3            | `backlog task edit 42 --remove-ac 3`                     |
| Remove DoD #3           | `backlog task edit 42 --remove-dod 3`                    |
| Add Plan                | `backlog task edit 42 --plan "1. Step one\n2. Step two"` |
| Add Notes (replace)     | `backlog task edit 42 --notes "What I did"`              |
| Append Notes            | `backlog task edit 42 --append-notes "Another note"` |
| Add Final Summary       | `backlog task edit 42 --final-summary "PR-style summary"` |
| Append Final Summary    | `backlog task edit 42 --append-final-summary "Another detail"` |
| Clear Final Summary     | `backlog task edit 42 --clear-final-summary` |
| Add Comment (new v1.46) | `backlog task edit 42 --comment "Review note" --comment-author "@claude"` |
| Track modified file (new v1.45) | `backlog task edit 42 --modified-file src/OTGW-firmware/MQTTstuff.ino` |
| Add label (incremental) | `backlog task edit 42 --add-label backend` |
| Remove label            | `backlog task edit 42 --remove-label api` |
| Set milestone           | `backlog task edit 42 -m "2.0.0"` |
| Clear milestone         | `backlog task edit 42 --clear-milestone` |

---

## 4. Defining Tasks

### Creating New Tasks

**Always use CLI to create tasks:**

```bash
# Example
backlog task create "Task title" -d "Description" --ac "First criterion" --ac "Second criterion"
```

### Title (one liner)

Use a clear brief title that summarizes the task.

### Description (The "why")

Provide a concise summary of the task purpose and its goal. Explains the context without implementation details.

### Acceptance Criteria (The "what")

**Understanding the Format:**

- Acceptance criteria appear as numbered checkboxes in the markdown files
- Format: `- [ ] #1 Criterion text` (unchecked) or `- [x] #1 Criterion text` (checked)

**Managing Acceptance Criteria via CLI:**

⚠️ **IMPORTANT: How AC Commands Work**

- **Adding criteria (`--ac`)** accepts multiple flags: `--ac "First" --ac "Second"` ✅
- **Checking/unchecking/removing** accept multiple flags too: `--check-ac 1 --check-ac 2` ✅
- **Mixed operations** work in a single command: `--check-ac 1 --uncheck-ac 2 --remove-ac 3` ✅

```bash
# Examples

# Add new criteria (MULTIPLE values allowed)
backlog task edit 42 --ac "User can login" --ac "Session persists"

# Check specific criteria by index (MULTIPLE values supported)
backlog task edit 42 --check-ac 1 --check-ac 2 --check-ac 3  # Check multiple ACs
# Or check them individually if you prefer:
backlog task edit 42 --check-ac 1    # Mark #1 as complete
backlog task edit 42 --check-ac 2    # Mark #2 as complete

# Mixed operations in single command
backlog task edit 42 --check-ac 1 --uncheck-ac 2 --remove-ac 3

# ❌ STILL WRONG - These formats don't work:
# backlog task edit 42 --check-ac 1,2,3  # No comma-separated values
# backlog task edit 42 --check-ac 1-3    # No ranges
# backlog task edit 42 --check 1         # Wrong flag name

# Multiple operations of same type
backlog task edit 42 --uncheck-ac 1 --uncheck-ac 2  # Uncheck multiple ACs
backlog task edit 42 --remove-ac 2 --remove-ac 4    # Remove multiple ACs (processed high-to-low)
```

### Definition of Done checklist (per-task)

Definition of Done items are a second checklist in each task. Defaults come from `definition_of_done` in `backlog/config.yml` (or Web UI Settings) and can be disabled per task.

**Managing Definition of Done via CLI:**

```bash
# Add DoD items (MULTIPLE values allowed)
backlog task edit 42 --dod "Run tests" --dod "Update docs"

# Check/uncheck DoD items by index (MULTIPLE values supported)
backlog task edit 42 --check-dod 1 --check-dod 2
backlog task edit 42 --uncheck-dod 1

# Remove DoD items by index
backlog task edit 42 --remove-dod 2

# Create without defaults
backlog task create "Feature" --no-dod-defaults
```

**Key Principles for Good ACs:**

- **Outcome-Oriented:** Focus on the result, not the method.
- **Testable/Verifiable:** Each criterion should be objectively testable
- **Clear and Concise:** Unambiguous language
- **Complete:** Collectively cover the task scope
- **User-Focused:** Frame from end-user or system behavior perspective

Good Examples:

- "User can successfully log in with valid credentials"
- "System processes 1000 requests per second without errors"
- "CLI preserves literal newlines in description/plan/notes/final summary; `\\n` sequences are not auto‑converted"

Bad Example (Implementation Step):

- "Add a new function handleLogin() in auth.ts"
- "Define expected behavior and document supported input patterns"

### Task Breakdown Strategy

1. Identify foundational components first
2. Create tasks in dependency order (foundations before features)
3. Ensure each task delivers value independently
4. Avoid creating tasks that block each other

### Task Requirements

- Tasks must be **atomic** and **testable** or **verifiable**
- Each task should represent a single unit of work for one PR
- **Never** reference future tasks (only tasks with id < current task id)
- Ensure tasks are **independent** and don't depend on future work

---

## 5. Implementing Tasks

### 5.1. First step when implementing a task

The very first things you must do when you take over a task are:

* set the task in progress
* assign it to yourself

```bash
# Example
backlog task edit 42 -s "In Progress" -a @{myself}
```

### 5.2. Review Task References and Documentation

Before planning, check if the task has any attached `references` or `documentation`:
- **References**: Related code files, GitHub issues, or URLs relevant to the implementation
- **Documentation**: Design docs, API specs, or other materials for understanding context

These are visible in the task view output. Review them to understand the full context before drafting your plan.

### 5.3. Create an Implementation Plan (The "how")

Previously created tasks contain the why and the what. Once you are familiar with that part you should think about a
plan on **HOW** to tackle the task and all its acceptance criteria. This is your **Implementation Plan**.
First do a quick check to see if all the tools that you are planning to use are available in the environment you are
working in.
When you are ready, write it down in the task so that you can refer to it later.

```bash
# Example
backlog task edit 42 --plan "1. Research codebase for references\n2Research on internet for similar cases\n3. Implement\n4. Test"
```

## 5.4. Implementation

Once you have a plan, you can start implementing the task. This is where you write code, run tests, and make sure
everything works as expected. Follow the acceptance criteria one by one and MARK THEM AS COMPLETE as soon as you
finish them.

### 5.5 Implementation Notes (Progress log)

Use Implementation Notes to log progress, decisions, and blockers as you work.
Append notes progressively during implementation using `--append-notes`:

```
backlog task edit 42 --append-notes "Investigated root cause" --append-notes "Added tests for edge case"
```

```bash
# Example
backlog task edit 42 --notes "Initial implementation done; pending integration tests"
```

### 5.6 Final Summary (PR description)

When you are done implementing a task you need to prepare a PR description for it.
Because you cannot create PRs directly, write the PR as a clean summary in the Final Summary field.

**Quality bar:** Write it like a reviewer will see it. A one‑liner is rarely enough unless the change is truly trivial.
Include the key scope so someone can understand the impact without reading the whole diff.

```bash
# Example
backlog task edit 42 --final-summary "Implemented pattern X because Reason Y; updated files Z and W; added tests"
```

**IMPORTANT**: Do NOT include an Implementation Plan when creating a task. The plan is added only after you start the
implementation.

- Creation phase: provide Title, Description, Acceptance Criteria, and optionally labels/priority/assignee.
- When you begin work, switch to edit, set the task in progress and assign to yourself
  `backlog task edit <id> -s "In Progress" -a "..."`.
- Think about how you would solve the task and add the plan: `backlog task edit <id> --plan "..."`.
- After updating the plan, share it with the user and ask for confirmation. Do not begin coding until the user approves the plan or explicitly tells you to skip the review.
- Append Implementation Notes during implementation using `--append-notes` as progress is made.
- Add Final Summary only after completing the work: `backlog task edit <id> --final-summary "..."` (replace) or append using `--append-final-summary`.

## Phase discipline: What goes where

- Creation: Title, Description, Acceptance Criteria, labels/priority/assignee.
- Implementation: Implementation Plan (after moving to In Progress and assigning to yourself) + Implementation Notes (progress log, appended as you work).
- Wrap-up: Final Summary (PR description), verify AC and Definition of Done checks.

**IMPORTANT**: Only implement what's in the Acceptance Criteria. If you need to do more, either:

1. Update the AC first: `backlog task edit 42 --ac "New requirement"`
2. Or create a new follow up task: `backlog task create "Additional feature"`

---

## 6. Typical Workflow

```bash
# 1. Identify work
backlog task list -s "To Do" --plain

# 2. Read task details
backlog task 42 --plain

# 3. Start work: assign yourself & change status
backlog task edit 42 -s "In Progress" -a @myself

# 4. Add implementation plan
backlog task edit 42 --plan "1. Analyze\n2. Refactor\n3. Test"

# 5. Share the plan with the user and wait for approval (do not write code yet)

# 6. Work on the task (write code, test, etc.)

# 7. Mark acceptance criteria as complete (supports multiple in one command)
backlog task edit 42 --check-ac 1 --check-ac 2 --check-ac 3  # Check all at once
# Or check them individually if preferred:
# backlog task edit 42 --check-ac 1
# backlog task edit 42 --check-ac 2
# backlog task edit 42 --check-ac 3

# 8. Add Final Summary (PR Description)
backlog task edit 42 --final-summary "Refactored using strategy pattern, updated tests"

# 9. Mark task as done
backlog task edit 42 -s Done
```

---

## 7. Definition of Done (DoD)

A task is **Done** only when **ALL** of the following are complete:

### ✅ Via CLI Commands:

1. **All acceptance criteria checked**: Use `backlog task edit <id> --check-ac <index>` for each
2. **All Definition of Done items checked**: Use `backlog task edit <id> --check-dod <index>` for each
3. **Final Summary added**: Use `backlog task edit <id> --final-summary "..."`
4. **Status set to Done**: Use `backlog task edit <id> -s Done`

### ✅ Via Code/Testing:

5. **Tests pass**: Run test suite and linting
6. **Documentation updated**: Update relevant docs if needed
7. **Code reviewed**: Self-review your changes
8. **No regressions**: Performance, security checks pass

⚠️ **NEVER mark a task as Done without completing ALL items above**

---

## 8. Finding Tasks and Content with Search

When users ask you to find tasks related to a topic, use the `backlog search` command with `--plain` flag:

```bash
# Search for tasks about authentication
backlog search "auth" --plain

# Search only in tasks (not docs/decisions)
backlog search "login" --type task --plain

# Search with filters
backlog search "api" --status "In Progress" --plain
backlog search "bug" --priority high --plain
```

**Key points:**
- Uses fuzzy matching - finds "authentication" when searching "auth"
- Searches task titles, descriptions, and content
- Also searches documents and decisions unless filtered with `--type task`
- Always use `--plain` flag for AI-readable output

---

## 9. Quick Reference: DO vs DON'T

### Viewing and Finding Tasks

| Task         | ✅ DO                        | ❌ DON'T                         |
|--------------|-----------------------------|---------------------------------|
| View task    | `backlog task 42 --plain`   | Open and read .md file directly |
| List tasks   | `backlog task list --plain` | Browse backlog/tasks folder     |
| Check status | `backlog task 42 --plain`   | Look at file content            |
| Find by topic| `backlog search "auth" --plain` | Manually grep through files |

### Modifying Tasks

| Task          | ✅ DO                                 | ❌ DON'T                           |
|---------------|--------------------------------------|-----------------------------------|
| Check AC      | `backlog task edit 42 --check-ac 1`  | Change `- [ ]` to `- [x]` in file |
| Add notes     | `backlog task edit 42 --notes "..."` | Type notes into .md file          |
| Add final summary | `backlog task edit 42 --final-summary "..."` | Type summary into .md file |
| Change status | `backlog task edit 42 -s Done`       | Edit status in frontmatter        |
| Add AC        | `backlog task edit 42 --ac "New"`    | Add `- [ ] New` to file           |

---

## 10. Complete CLI Command Reference

### Task Creation

| Action           | Command                                                                             |
|------------------|-------------------------------------------------------------------------------------|
| Create task      | `backlog task create "Title"`                                                       |
| With description | `backlog task create "Title" -d "Description"`                                      |
| With AC          | `backlog task create "Title" --ac "Criterion 1" --ac "Criterion 2"`                 |
| With final summary | `backlog task create "Title" --final-summary "PR-style summary"`                 |
| With references  | `backlog task create "Title" --ref src/api.ts --ref https://github.com/issue/123`   |
| With documentation | `backlog task create "Title" --doc https://design-docs.example.com`               |
| With all options | `backlog task create "Title" -d "Desc" -a @sara -s "To Do" -l auth --priority high --ref src/api.ts --doc docs/spec.md` |
| With milestone   | `backlog task create "Title" -m "2.0.0"`                                            |
| With modified files | `backlog task create "Title" --modified-file src/OTGW-firmware/MQTTstuff.ino`    |
| Create draft     | `backlog task create "Title" --draft`                                               |
| Create subtask   | `backlog task create "Title" -p 42`                                                 |

### Task Modification

| Action           | Command                                     |
|------------------|---------------------------------------------|
| Edit title       | `backlog task edit 42 -t "New Title"`       |
| Edit description | `backlog task edit 42 -d "New description"` |
| Change status    | `backlog task edit 42 -s "In Progress"`     |
| Assign           | `backlog task edit 42 -a @sara`             |
| Add labels       | `backlog task edit 42 -l backend,api`       |
| Set priority     | `backlog task edit 42 --priority high`      |

### Acceptance Criteria Management

| Action              | Command                                                                     |
|---------------------|-----------------------------------------------------------------------------|
| Add AC              | `backlog task edit 42 --ac "New criterion" --ac "Another"`                  |
| Remove AC #2        | `backlog task edit 42 --remove-ac 2`                                        |
| Remove multiple ACs | `backlog task edit 42 --remove-ac 2 --remove-ac 4`                          |
| Check AC #1         | `backlog task edit 42 --check-ac 1`                                         |
| Check multiple ACs  | `backlog task edit 42 --check-ac 1 --check-ac 3`                            |
| Uncheck AC #3       | `backlog task edit 42 --uncheck-ac 3`                                       |
| Mixed operations    | `backlog task edit 42 --check-ac 1 --uncheck-ac 2 --remove-ac 3 --ac "New"` |

### Task Content

| Action           | Command                                                  |
|------------------|----------------------------------------------------------|
| Add plan         | `backlog task edit 42 --plan "1. Step one\n2. Step two"` |
| Add notes        | `backlog task edit 42 --notes "Implementation details"`  |
| Add final summary | `backlog task edit 42 --final-summary "PR-style summary"` |
| Append final summary | `backlog task edit 42 --append-final-summary "More details"` |
| Clear final summary | `backlog task edit 42 --clear-final-summary` |
| Add dependencies | `backlog task edit 42 --dep task-1 --dep task-2`         |
| Add references   | `backlog task edit 42 --ref src/api.ts --ref https://github.com/issue/123` |
| Add documentation | `backlog task edit 42 --doc https://design-docs.example.com --doc docs/spec.md` |

### Multi‑line Input (Description/Plan/Notes/Final Summary)

The CLI preserves input literally. Shells do not convert `\n` inside normal quotes. Use one of the following to insert real newlines:

- Bash/Zsh (ANSI‑C quoting):
  - Description: `backlog task edit 42 --desc $'Line1\nLine2\n\nFinal'`
  - Plan: `backlog task edit 42 --plan $'1. A\n2. B'`
  - Notes: `backlog task edit 42 --notes $'Done A\nDoing B'`
  - Append notes: `backlog task edit 42 --append-notes $'Progress update line 1\nLine 2'`
  - Final summary: `backlog task edit 42 --final-summary $'Shipped A\nAdded B'`
  - Append final summary: `backlog task edit 42 --append-final-summary $'Added X\nAdded Y'`
- POSIX portable (printf):
  - `backlog task edit 42 --notes "$(printf 'Line1\nLine2')"`
- PowerShell (backtick n):
  - `backlog task edit 42 --notes "Line1`nLine2"`

Do not expect `"...\n..."` to become a newline. That passes the literal backslash + n to the CLI by design.

Descriptions support literal newlines; shell examples may show escaped `\\n`, but enter a single `\n` to create a newline.

### Implementation Notes Formatting

- Keep implementation notes concise and time-ordered; focus on progress, decisions, and blockers.
- Use short paragraphs or bullet lists instead of a single long line.
- Use Markdown bullets (`-` for unordered, `1.` for ordered) for readability.
- When using CLI flags like `--append-notes`, remember to include explicit
  newlines. Example:

  ```bash
  backlog task edit 42 --append-notes $'- Added new API endpoint\n- Updated tests\n- TODO: monitor staging deploy'
  ```

### Final Summary Formatting

- Treat the Final Summary as a PR description: lead with the outcome, then add key changes and tests.
- Keep it clean and structured so it can be pasted directly into GitHub.
- Prefer short paragraphs or bullet lists and avoid raw progress logs.
- Aim to cover: **what changed**, **why**, **user impact**, **tests run**, and **risks/follow‑ups** when relevant.
- Avoid single‑line summaries unless the change is truly tiny.

**Example (good, not rigid):**
```
Added Final Summary support across CLI/MCP/Web/TUI to separate PR summaries from progress notes.

Changes:
- Added `finalSummary` to task types and markdown section parsing/serialization (ordered after notes).
- CLI/MCP/Web/TUI now render and edit Final Summary; plain output includes it.

Tests:
- bun test src/test/final-summary.test.ts
- bun test src/test/cli-final-summary.test.ts
```

### Task Operations

| Action             | Command                                      |
|--------------------|----------------------------------------------|
| View task          | `backlog task 42 --plain`                    |
| List tasks         | `backlog task list --plain`                  |
| Search tasks       | `backlog search "topic" --plain`              |
| Search with filter | `backlog search "api" --status "To Do" --plain` |
| Filter by status   | `backlog task list -s "In Progress" --plain` |
| Filter by assignee | `backlog task list -a @sara --plain`         |
| Filter by milestone (new v1.40) | `backlog task list -m "2.0.0" --plain` |
| Filter by priority (new v1.45) | `backlog task list --priority high --plain` |
| Filter by parent   | `backlog task list -p 865 --plain`           |
| Sort by priority   | `backlog task list --sort priority --plain`  |
| Search by file (new v1.45) | `backlog search --modified-file MQTTstuff --plain` |
| Search with limit  | `backlog search "heap" --limit 10 --plain`   |
| Archive task       | `backlog task archive 42`                    |
| Demote to draft    | `backlog task demote 42`                     |

---

## Common Issues

| Problem              | Solution                                                           |
|----------------------|--------------------------------------------------------------------|
| Task not found       | Check task ID with `backlog task list --plain`                     |
| AC won't check       | Use correct index: `backlog task 42 --plain` to see AC numbers     |
| Changes not saving   | Ensure you're using CLI, not editing files                         |
| Metadata out of sync | Re-edit via CLI to fix: `backlog task edit 42 -s <current-status>` |

---

## Remember: The Golden Rule

**🎯 If you want to change ANYTHING in a task, use the `backlog task edit` command.**
**📖 Use CLI to read tasks, exceptionally READ task files directly, never WRITE to them.**

Full help available: `backlog --help`

<!-- BACKLOG.MD GUIDELINES END -->
