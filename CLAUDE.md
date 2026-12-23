# OpenWolf

@.wolf/OPENWOLF.md

OpenWolf is optional: `.wolf/` is local only and gitignored. When it is absent in this checkout, skip the OpenWolf steps.

# OTGW-firmware: Claude Instructions

This file is the full rule set for branch `otgw-1.x.x` (1.x, ESP8266). It wins when another instruction file on this branch disagrees.

## Task Management (MANDATORY)

**Every piece of work needs a backlog task before code is written. No exceptions.**

<!-- BACKLOG.MD GUIDELINES START -->
<!-- DO NOT regenerate this block via `backlog agents --update-instructions`. -->
<!-- The full Backlog CLI reference is intentionally extracted to -->
<!-- .claude/backlog-cli-reference.md to keep this file focused on project-specific context. -->

# Backlog.md task management

Use only the **`backlog` CLI** (Backlog.md 2.0.5) for every task read and write: no backlog MCP server, no hand edits of task files. The CLI owns file naming, frontmatter and AC indexing.

- **Commit task files yourself.** The CLI does not commit (`auto_commit: false`). Stage the task file by explicit path and commit it together with the change it belongs to.
- **Create new tasks on the `dev` line**, from your own worktree made from an up-to-date `origin/dev`, and follow the CLAUDE.md there: the CLI here hands out numbers `dev` already uses. Reading and editing existing tasks works on this branch.
- The CLI reads only the worktree you are in. `Task not found` usually means the task file is on the other line: run the command from your own worktree of that line.
- Older finished tasks are in `backlog/completed/`; many Done tasks are still in `backlog/tasks/`. Go by the status, not by the folder.
- No `backlog` on PATH: use `npx -y backlog.md@2.0.5 ...`. If that fails too, tell the user.

Full CLI reference: `.claude/backlog-cli-reference.md`. Read it when you need a command that is not shown here.

**Commit-msg hook of this branch.** A commit that touches `src/OTGW-firmware/`, `src/libraries/`, `docs/` or `backlog/` names a TASK-NNN, or uses `[no-task]` or a `chore(housekeeping|release|meta|daily-report):` subject. Every TASK-NNN in the message is checked, also next to an exemption: its file must be tracked or staged in `backlog/tasks/`. Name a task that exists only on `dev`, or one in `backlog/completed/`, as plain text ("dev task 1596") and use `[no-task]`.

## Task pickup (MANDATORY)

Pick up any task — new or existing — **first** action before code, research, file read:

```bash
backlog task edit <id> -s "In Progress" -a @claude
```

This makes the task visible on the board. For a task that is only on `dev`, run it from your own worktree of the `dev` line.

Then add the plan (`--plan`), share it with the user and wait for approval before coding, unless the user says to skip the review.

## Autonomous task completion (project policy)

Set the task to **Done** right away when every AC and Definition-of-Done item is ticked with evidence from this session (the command and its result), the build and evaluator gates are green for code changes, there is no regression, and the Final Summary names the evidence and what was not verified. Do not leave it at "In Progress" waiting for the user: the user audits afterwards through the Final Summary and the git log.

**Exceptions** (leave "In Progress" only if):
- AC genuinely not self-verifiable (hardware-specific tester feedback, explicit user sign-off as policy, third-party integration approval) — document blocking AC in Final Summary.
- DoD item unmet (build failed, regression, missing test).
- Coordinated set where status waits on sibling.

Unsure if AC self-verifiable: prefer **attempt** verify over preempt defer. Trust AC list; truly unverifiable AC shouldn't be AC.
<!-- BACKLOG.MD GUIDELINES END -->

---

## Design Principles

- **KISS**: Simplest solution that works. Share design choices so user decides complexity.
- **YAGNI**: No features for hypothetical future.
- **Minimal change surface**: Small, focused changes. Each change need concrete justification.
- **Comments about present only**: No defensive comments about hypothetical future ("if mode X ever added, revisit this"). Imply plan that not exist. Real concern belong in backlog task, not code comment.
- **Fix doc, not identifier**: Name correct but comment/docstring stale — fix comment. Rename touching N call sites rarely net win when name itself not bug.
- **Surface assumptions, don't hide confusion**: Request ambiguous or simpler path exists — say so before coding. No silent pick between interpretations — name them, ask.
- **Verifiable goals over vague intent**: Translate task into check before code ("add validation" → "tests for invalid inputs pass"; "fix bug" → "test reproduces it, then passes"). Backlog work: AC checkboxes are verification — AC too vague to verify, sharpen before implement.
- Deeper behavioural guardrails (anti-rationalisation, surgical-edit discipline): invoke `/andrej-karpathy-skills:karpathy-guidelines`.

---

# OTGW-firmware Project Guidelines

## Project Overview

ESP8266 firmware for NodoShop OpenTherm Gateway. Web UI, MQTT, REST API, TCP serial socket with Home Assistant integration focus.

- **Platform**: ESP8266 (NodeMCU / Wemos D1 mini), ~40KB usable RAM, Arduino Core 2.7.4 (pinned in `build.py`)
- **Language**: Arduino C/C++. All `.ino` files form one translation unit; `mqtt_configuratie.cpp` and `mqtt_discovery_verify.cpp` are separate units
- **Serial**: Reserved exclusively for PIC comm — never write Serial after init
- **Debug output**: Use `DebugTln()`, `DebugTf()`, etc. (telnet port 23), never Serial
- **This branch (`otgw-1.x.x`)** is the 1.x ESP8266 maintenance line. `dev` is the 2.x line (ESP32-S3 only) with its own CLAUDE.md; its rules and ADR numbers do not apply here. `main` is the latest public release. Port a fix between the lines only on purpose.

## Layout

- `src/OTGW-firmware/`: the firmware (`*.ino`, two `.cpp`), `version.h`, `OTGW-firmware.h` (settings and state structs)
- `src/OTGW-firmware/data/` — LittleFS web UI: `index.html`, `index.js`, `index.css`, `graph.js`, `FSexplorer.html/css`, fonts (shipped to device as filesystem image)
- `src/libraries/`: `OTGWSerial` (in this repo), `SimpleTelnet` and `OpenTherm` (git submodules; in a fresh worktree run `git submodule update --init src/libraries/SimpleTelnet src/libraries/OpenTherm`). All other libraries, such as WebSockets, are pinned in `build.py` and installed by the build
- `docs/adr/` — Architecture Decision Records
- `docs/guides/` — operational guides (BUILD, FLASH, MQTT_LWT, WIFI_RECOVERY, …)
- `backlog/`: Backlog.md data: `tasks/` (open and many finished), `completed/` (older finished), `archive/`, `docs/`, `milestones/`, `config.yml`
- `test/host/` and `tests/`: host tests (see Testing model)
- `.wolf/`: OpenWolf context cache, local only and gitignored
- `build.py`, `evaluate.py` — top-level Python build/QA scripts

## Runtime structure

Arduino concatenates every `.ino` in `src/OTGW-firmware/` into one compilation. The two `.cpp` files are compiled separately and reach the sketch only through headers and bridge functions such as `writeMqttChunkExt()`. Entry points live in **`OTGW-firmware.ino`**:

- `setup()`: strictly ordered (ADR-036): PIC probe, LittleFS, settings, WiFi, NTP, telnet, web server, WebSocket, MQTT, PIC reset, port 25238 stream, sensors. Read ADR-036 before you move a step.
- `loop()`: unless flashing, runs the timed tasks (1 s, including the PIC command queue; 3 s, 60 s, 5 min, 15 min), the minute/hour/day dispatch in `doTaskMinuteChanged()` (ADR-064), settings flush, sensors, MQTT discovery drip, outputs and webhook. Then it always calls `doBackgroundTasks()`, and last the deferred reboot.
- `doBackgroundTasks()`: services watchdog, WiFi, telnet, MQTT, PIC serial, WebSocket, HTTP, mDNS and NTP, then `delay(1)`. **Re-entrant** via `delayms()`, which spins it (see "Static buffers, cooperative scheduling" below). The timed tasks are not re-entered that way.

The `.ino` files are organised by feature (`MQTTstuff.ino`, `restAPI.ino`, `OTGW-Core.ino`, `networkStuff.ino`, `settingStuff.ino`, …). Each contributes free functions; there are no class-based modules.

## Architecture Decision Records (ADRs)

ADRs live in `docs/adr/`. **Read relevant ADRs before changes affecting architecture.**

### When to create an ADR
Create one when change affects: architecture, NFRs (security/performance/availability), API contracts, new/replaced dependencies, or build/CI tooling.

Do NOT create ADRs for: pure refactors, bug fixes, minor features within existing patterns.

### ADR lifecycle

- **Proposed** → Draft; **Accepted** → Stands; **Deprecated** → No longer recommended; **Superseded** → Replaced

**CRITICAL: NEVER edit the content of an Accepted or Deprecated ADR**: no text, parameters or numbers, in any section. The only permitted change is the status and link metadata that `adr supersede` writes. Only **Proposed** ADRs may be edited freely.

To change a decision, write a NEW ADR. After the user has approved it, link both with `adr supersede ADR-OLD --by ADR-NEW --changed-by "User: <name>"` (run from the plugin cache, see ADR Kit below). That updates Status, frontmatter, Status History and the indexes together; do not edit the old ADR by hand.

### ADR creation workflow (human checkpoints required)

1. **Create** ADR file with `Status: Proposed`. Include Context, Decision, Consequences, Related sections.
2. **Stop and ask user to review.** Do not proceed until user explicitly approves or requests changes. Present key trade-offs, ask confirmation.
3. **Iterate** on feedback — edit Proposed ADR as needed.
4. **Only set `Status: Accepted` after user explicitly approves.** Never self-approve ADR. User must say ADR accepted before you change status.

Applies equally to new ADRs and ADRs that supersede existing ones.

### ADR format

New ADRs: MADR with frontmatter, as made by `adr new` from the adr-kit plugin; ADR-099 is a current example. At least two alternatives, Related Decisions and References are required. Older ADRs in another layout stay as they are. Index and guide: `docs/adr/README.md`.

<!-- ADR-KIT STUB START -->
<!-- DO NOT regenerate manually. Updated by `/adr-kit:init`, `/adr-kit:upgrade`, `/adr-kit:setup`. -->
## ADR Kit

This project uses [adr-kit](https://github.com/rvdbreemen/adr-kit). All architectural decisions live as ADRs in `docs/adr/`. Full guide: @.claude/adr-kit-guide.md

Authoring: `/adr-kit:adr` (or the `adr-generator` subagent).
Pre-commit verification: `bin/adr-judge` runs declarative `Enforcement` rules at commit time. ADRs with `llm_judge: true` are reviewed in-session via `/adr-kit:judge`.
Lifecycle commands (`adr new|propose|accept|supersede|answer`) are NOT in repo `bin/` —
run them from the plugin cache: `python "$LOCALAPPDATA/adr-kit/marketplaces/<ver>/bin/adr"`.
`adr accept` refuses on the clarity gate: acronyms of 3 to 5 letters need `ACRO (expansion)`
on the same line, before first use. A title acronym can never satisfy that, so keep the
distinct undefined ones under three.
<!-- ADR-KIT STUB END -->

The commit check runs from `.githooks/pre-commit`, which takes `adr-judge` from the newest installed adr-kit plugin, not from this repo's `bin/`. Without the plugin the check is skipped with a message: a commit that passes is then no proof of ADR compliance.

## Naming Conventions

- **Variables**: camelCase (`lastReset`)
- **Constants/defines**: UPPER_CASE (`ON`, `OFF`, `CMSG_SIZE`)
- **Functions**: camelCase (`startWiFi`, `readSettings`)
- **Settings and state**: fields of `settings.<section>` / `state.<section>` with a type prefix (`settings.mqtt.sBroker`), see ADR-051 below; no new `settingXxx` globals

## Critical Coding Rules

### PROGMEM — MANDATORY (ESP8266 has ~40KB RAM)

All string literals MUST stay in flash, not RAM:
```cpp
DebugTln(F("Message"));                              // F() for functions supporting it
DebugTf(PSTR("Value: %d\r\n"), value);               // PSTR() for printf-style
snprintf_P(buf, size, PSTR("Format: %s"), str);      // snprintf_P for all formatting
const char myStr[] PROGMEM = "Long string";          // PROGMEM for string constants
```
String comparisons: use `strcmp_P()`, `strcasecmp_P()` with `PSTR()`.

**Post-mortem rule**: Bug involve `_P` helpers, `PGM_P`, or `__FlashStringHelper` — assume storage-domain mismatch until proven otherwise. RAM/flash domain must match helper — never pass PROGMEM pointer where RAM expected or vice versa.

### PROGMEM pointer safety
Standard C functions (`strstr`, `strncmp`, `strlen`) may use word-aligned reads internally.
On ESP8266, unaligned 32-bit reads from flash (0x402xxxxx) cause Exception (3).
Use `pgm_strncmp_PP()` and `pgm_read_char()` (defined in `MQTTstuff.h`) for safe byte access.
Never pass PROGMEM pointers to `printf %s`, `MQTTclient.write()`, or `writeMqttChunk()`.
Use `writeMqttProgmemChunk()` for PROGMEM data to MQTT.

### No String class in hot paths (ADR-049; ADR-004 is superseded by ADR-053)
- Use `char[]` buffers with `strlcpy`, `strncat`, `snprintf_P`
- `String` only acceptable in setup/init code or truly one-off contexts
- Heap fragmentation on ESP8266 is real stability concern

### No ArduinoJson — build JSON manually
JSON output uses `snprintf_P` and helpers like `sendJsonMapEntry`. Parsing uses `parseJsonKVLine()`. ArduinoJson allocator fragments heap and streaming-discovery code (ADR-042) explicitly avoids it. Don't introduce for new JSON paths.

### HA discovery table (mqtt_configuratie.cpp)
Rows of one ID must be contiguous; `mqttHaSensorIndex[id]` points to the first one.
- **New ID:** append the rows at the END of `mqttHaSensors[]`, bump `MQTT_HA_SENSOR_COUNT` and set the index.
- **Extra row for an existing ID:** insert it in that ID's block, bump the count and raise the index of every later block by one. A detached row at the end is never published.
- The same holds for `mqttHaBinSensors[]`. `python evaluate.py --quick` checks the index, not that rows are contiguous.

A table row is enough to publish: `markAllMQTTConfigPending()` marks every ID in the table except those with an explicit gate in `markMQTTConfigPendingImpl()` (water meter, PIC temperature, S0). An entity that must appear only on first data needs its gate THERE too, not only in its publisher (ADR-094). The daily heal uses `markSeenMQTTConfigPending()`, which also skips real OT IDs that carried no value on this bus (IDs 0 and 27 are still marked).

### Binary data: use memcmp_P, never strncmp_P/strstr_P (CRITICAL)
`strncmp_P`/`strstr_P` on binary data causes Exception (2) crashes. Use:
```cpp
if (memcmp_P(datamem + ptr, banner, bannerLen) == 0) { ... }  // CORRECT
```

### File serving — stream, never load into RAM
- Files above 2 KB: MUST use `httpServer.streamFile(f, mimeType)` or chunked transfer (ADR-028)
- Never call `f.readString()` on a web UI file: `index.html` is about 20 KB and `index.js` about 270 KB, loading them causes a crash

### Network — HTTP/WS only (no HTTPS/WSS)
This firmware uses plain HTTP and WS protocols only. **Never add HTTPS or WSS support.**
- Target environment: local network only, not internet-exposed
- Security model: trusted LAN; use VPN for remote access
- Reverse proxy: REST API works behind HTTPS proxy, but WebSocket (live OT log) assumes plain HTTP

### Typed internal control flow
Use `enum class`, numeric IDs, or flags for internal behavior selection — not string tokens. Internal discriminator strings fragile on ESP8266 and can hide RAM-vs-flash pointer bugs.

### Browser compatibility (frontend code)
All frontend JavaScript must work in Chrome, Firefox, Safari (latest + 2 versions back). Always check element existence before DOM access, wrap `JSON.parse()` in try-catch, check `response.ok` on fetch, add `.catch()` on all async operations.

**Log container contract:** `.ot-log-content` has `white-space: pre` (in `index.css`); `\n` is line separator. Prefer `textContent` over `innerHTML` for plain text — skips HTML parser and per-line escape, avoids accidental injection from log content.

### Static buffers, cooperative scheduling
- Re-entrancy: `doBackgroundTasks()` can be re-entered via `delayms()` (helperStuff.ino), which loops on
  `doBackgroundTasks()`. Live path: telnet debug key `b` → `handleDebugChar()` → `blinkLED()` → `delayms()`,
  reached from inside `doBackgroundTasks()`, nested for ~5 s. `feedWatchDog()` does NOT yield: its `yield()`
  is commented out, so older notes naming `feedWatchDog()` → `yield()` as the path are wrong (TASK-1155).
- Buffers shared across yield window must be local/static, not global scratch buffers
- `cMsg` (shared scratch) and `ot_log_buffer` (one shared log line) are global: never keep data in them across a call that can reach `doBackgroundTasks()`

### Timer management
Use `DECLARE_TIMER_SEC()` / `DECLARE_TIMER_MS()` macros and check with `DUE()`. See `safeTimers.h`.

### Command queue
Send gateway commands only through `addOTWGcmdtoqueue()`, never directly to the PIC serial port.
Three existing raw writers are deliberate, do not route them through the queue and do not add new ones: the port 25238 bridge (ADR-095, ADR-097), the diagnose endpoint in `restAPI.ino` and the `PR=A` probe.
Never flash PIC firmware over WiFi using OTmonitor — can brick PIC.

## Testing model

- **Host tests** in `test/host/` (MSVC, run with `test\run_tests.bat`; run `build.bat` once first, because two tests need the downloaded `libraries/PubSubClient`). `test_cmdQueueReject.py` and `test_fileAccessPath.py` in the same folder run separately. They compile the real source against a shim: emulate the platform, never the code under test.
- **Python tests** in `tests/` (no shared runner): run the ones that touch your change with `python tests/test_<name>.py`. A test skips when its host C++ compiler, node or operating system is missing: a skip is not a pass.

Validation pipeline:
1. The full build is proven (see Build Commands)
2. `python evaluate.py --quick` shows no new failures (PROGMEM/safety lint)
3. The tests that touch your change pass
4. Beta build deployed via OTA; field validation in Discord `#beta-testing`

There is no jest or pytest. Behaviour that these tests cannot reach is proven on hardware.

## Bug fixing: reproduce, then prove (maintainer rule, Robert)

1. **Every new bug is made reproducible.** No capture logs from the reporter →
   always ask for them (`scripts/capture-mqtt-debug.bat` / `scripts/capture-otgw.sh` transcript,
   plus whatever the symptom needs: broker log, HA log, device/info counters).
   A description alone is not enough to fix against.
2. **Read the code critically, and be very critical of your own proposed fix.**
   More important still: collect evidence (logging, captures, browser
   screenshots). Do not believe you fixed something; prove it, with real tests.
3. **Best evidence = the real situation**, else a faithful simulation or a test
   harness that reproduces the problem. Run it against the OLD code (shows the
   failure) and against the FIX (shows it gone). Old-vs-fix on the same
   reproduction is the proof; a green run on the fix alone is not.

A host test that re-implements the code under test instead of calling it proves
nothing about that code (TASK-1166: the desync test modelled the drop with the
same `disconnect()` that caused the bug). Say so when a test cannot reach the
real function, and close the gap on the bench.

## Build Commands

Build with `build.bat` (Windows) or `./build.sh` (macOS/Linux), without flags: both handle the venv, call `build.py` and build firmware + filesystem. Use `python build.py` directly only when the wrapper is unavailable.

**A build is proven only** when `build/*.ino.bin` and `build/*.littlefs.bin` both have an mtime from this run and the log contains `Build completed successfully`. Never go by the exit code alone: `build.py` can swallow a failed target and still exit 0. A firmware-only build (`--firmware`) is no gate for a push, release or validation, and it deletes the previous filesystem image.

```bash
./build.sh                   # Firmware + filesystem (build.bat on Windows)
./build.sh --clean           # Only deletes: build/, staging/, temp files and the downloaded arduino/ toolchain. Rarely needed
python evaluate.py           # Code quality check (PROGMEM, unsafe patterns)
python evaluate.py --quick   # Fast check
```

### Flashing & Windows quirks
- **Which build gets flashed:** `flash_otgw.bat` uses the highest core version (x.y.z) it finds next to itself or in `build\`. It ignores the beta number, so with more than one beta there the choice is not reliable. It downloads the newest stable v1 release only when the firmware or the filesystem file is missing there. To flash one exact build, name the files: `python flash_esp.py --firmware build/<..>.ino.bin --filesystem build/<..>.littlefs.bin --port COMx` (no `--erase` preserves WiFi creds).
- **CH340 flash failure:** every esptool stub upload failing on `0107 Checksum error` (RAM) while the MAC still reads = CH340 signal integrity, not a dead board. Call esptool directly with `--no-stub` to use the ROM loader (slow but reliable; `flash_esp.py` has no such option): `python -m esptool --port COMx --no-stub write_flash 0x0 <ino.bin> 0x200000 <littlefs.bin>`.
- **cp1252 console crash:** flash_esp.py/esptool die on `'charmap' codec can't encode 'ℹ'`; prefix `PYTHONIOENCODING=utf-8 PYTHONUTF8=1`.
- **build.bat on Windows:** run via PowerShell, not git-bash `cmd /c build.bat &` (swallows output, builds unreliably).

## Settings & State Architecture (ADR-051)

- `OTGWSettings settings` — persistent, serialized to LittleFS as JSON
- `OTGWState state` — transient runtime state, never persisted
- Both use two-level named sub-sections with Hungarian prefixes (b=bool, s=char[], i=int, f=float)
- Access as: `settings.mqtt.sBroker`, `state.otgw.bOnline`, etc.

## REST API Versioning

- `/api/v2/` is the only version served (ADR-096). `/api/v0/` and `/api/v1/` are removed: `processAPI()` in `restAPI.ino` answers 410 with "API version removed; use /api/v2". Do not add endpoints to them.
- Dispatch table in `restAPI.ino` (`kV2Routes[]`) — add new endpoints by adding one entry
- Always return JSON errors via `sendApiError(httpCode, F("message"))`

## Project skills

In `.claude/skills/`:

- **`adr`**: for authoring or reviewing an Architecture Decision Record (`docs/adr/`). Claude may invoke it.
- **User-only, typed as a slash command**: `/beta-prerelease`, `/release`, `/update-docs`, `/flash`. Do not use `/flash` until its hard-coded path is fixed: it enters the main tree, which is on `dev` (2.x), and builds and flashes there.

Generic skills under `.github/skills/` are for Copilot. Consult them only when the task is about that domain.

## Superpowers skills

**At the start of every conversation, before anything else, invoke `superpowers:using-superpowers` via the `Skill` tool** (when the plugin is installed). It sets up skill discovery: when an installed skill might apply, invoke it instead of paraphrasing it from memory. Once you pick up a task, the `backlog task edit` of "Task pickup" is the first action on that task.

Two superpowers skills particularly useful in this codebase:

- **`superpowers:verification-before-completion`**: invoke before claiming any work done (build green, fix shipped, regression resolved, push complete). It enforces *fresh* evidence: run the verification command again and read the output, do not rely on earlier runs. Especially before ticking AC checkboxes, marking tasks Done or pushing to `origin/otgw-1.x.x`.
- **`superpowers:brainstorming`**: invoke before plan mode for any non-trivial feature or refactor. Pairs well with the one-plan rule in "Work that touches both lines".

Others, such as `superpowers:systematic-debugging` and `superpowers:test-driven-development`: invoke when the task matches the skill's domain. The bar is low: a 1% chance that it fits means use it.

## Git push policy

Robert gave standing permission to push to **`origin/otgw-1.x.x`** when it is logical: clean working state, self-contained commits, no pending review checkpoint.

- **`origin/otgw-1.x.x`**: allowed once the task is committed, the full build is proven (see Build Commands) and `python evaluate.py --quick` shows no new failure. **Docs-only commits** (`*.md`, `docs/**`, `backlog/**`, `.claude/**`) skip both gates. Mention the push in the summary.
- **`origin/main`**: explicit confirmation for each push. Main is the latest public release and moves only in the release flow.
- **Force-push** to any branch: explicit confirmation each time. Force-push to `main` is forbidden.
- **Any other remote branch**: explicit confirmation each time. Work for `dev` follows the CLAUDE.md on `dev`.

When in doubt, ask: one extra prompt is cheap, an unwanted push is not.

## Versioning policy

Field testers identify issues by version string ("on beta.3 I see..."), so each published beta has its own prerelease tag (`_VERSION_PRERELEASE` in `src/OTGW-firmware/version.h`, form `<word>.<N>`) and a published number is never reused. The bump is **release work, not per-commit work**.

- **When**: once per beta, after publication. `/beta-prerelease` publishes the number already in `version.h` and bumps in its last phase, so the tree always carries an unpublished number. It bumps earlier only when that number turns out to be used already. Ordinary commits on `otgw-1.x.x` carry no bump.
- **How**: only with `bin/bump-prerelease.sh`. It adds one to the trailing number and rewrites `version.h`, `data/version.hash` and the version banners in the sources and web assets. It stages nothing: stage the rewritten files by explicit path. Never edit the version strings by hand.
- **Hooks**: this branch has no per-commit bump check, but `core.hooksPath` is shared by all worktrees and can point at the hooks of `dev`, which do demand a bump. Check `git config core.hooksPath`. When the `dev` bump check refuses a firmware commit here, stop and ask the maintainer how to commit: do not bump to get past it, do not change the shared setting, do not switch the hooks for one commit and never use `--no-verify`. Fresh clone: `git config core.hooksPath .githooks`.
- **Traceability**: each beta carries a small, testable set of changes. Do not batch many unrelated changes in one beta.
- **Announcements**: a Discord message holds at most 2000 characters. Draft, then count before sending.

## Worktrees

- 1.x work happens in its own worktree on `otgw-1.x.x`, or on a lane branch made from `origin/otgw-1.x.x`. The main tree is on `dev` (2.x) and has its own CLAUDE.md.
- Never switch the branch of a worktree to do work that belongs to the other line: it risks losing in-flight changes. The one exception is `/release`, which moves the 1.x worktree to `main` for a while and puts it back.
- Run `git rev-parse --abbrev-ref HEAD` before you edit, build, commit or tag. `git worktree list` shows the layout.
- Other worktrees belong to other sessions: do not touch them.

### Work that touches both lines

For every fix, feature or decision, ask whether it also belongs on the other line (1.x `otgw-1.x.x`, 2.x `dev`). The answer is usually yes for shared contracts (HA discovery, MQTT topics and retained behaviour, OpenTherm message IDs, the PIC) and for source files with the same name in both trees, and no for a feature that exists on one line only. Read the source of that line, do not assume parity: 1.x is ESP8266, 2.x is ESP32-S3 only, and ADR numbers differ per line.

If both need the change:

1. Write ONE plan that covers both lines: the outcome, the files on each line, the platform differences, the ACs and the order.
2. Share it with the user and get approval before you create tasks. That approval replaces the plan review per task.
3. Create one task per line, both on `dev`, and name the line (1.x or 2.x) in the title.
4. Do and verify each task in its own worktree, in parallel unless one really depends on the other. Report both results together.