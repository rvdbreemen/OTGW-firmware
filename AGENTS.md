# OTGW-firmware, branch `otgw-1.x.x`: agent instructions

This branch is the 1.x maintenance line for the **ESP8266** (NodeMCU / Wemos D1 mini, Arduino Core 2.7.4, ~40KB usable RAM). `dev` is the 2.x line (ESP32-S3 only); its rules and ADR numbers do not apply here. **CLAUDE.md is the full rule set: read it before firmware work. It wins when instruction files disagree.**

Hard rules:

- String literals stay in flash: `F()`, `PSTR()`, the `_P` functions (ADR-009). Compare binary data with `memcmp_P`, never `strncmp_P` or `strstr_P`.
- No `String` in hot paths (ADR-049), no ArduinoJson (ADR-042).
- HTTP and WS only, never HTTPS or WSS (ADR-003). REST endpoints only under `/api/v2/` (ADR-096).
- Stream files above 2 KB, never load them into RAM (ADR-028).
- `Serial` belongs to the PIC. Debug output goes to telnet (`DebugTln()`, `DebugTf()`).
- Send gateway commands only through `addOTWGcmdtoqueue()`. Never flash PIC firmware over WiFi with OTmonitor: it can brick the PIC.
- Read the relevant ADRs in `docs/adr/` before architecture changes. Accepted and Deprecated ADRs are immutable. A new ADR stays Proposed until the user approves it.
- Bug fixes: reproduce first, then prove the fix by running the same reproduction on the old code (fails) and on the fix (passes).
- Work in a worktree on `otgw-1.x.x` or a lane branch made from it. Never switch the branch of another worktree and do not touch other sessions' worktrees.

Push policy:

- `origin/otgw-1.x.x`: allowed once the task is committed, the state is clean, no review is pending, the full build is proven and `python evaluate.py --quick` shows no new failure. Docs-only commits (`*.md`, `docs/**`, `backlog/**`, `.claude/**`) skip the build and evaluator gates. Mention the push in the summary.
- `origin/main`, any other remote branch and any force-push: only with the maintainer's explicit yes for that one action. Force-push to `main` is forbidden. When in doubt, ask.

<!-- PROJECT VERSIONING GUIDELINES START -->
# Project Versioning

Do not bump the version in ordinary commits. `version.h` always carries the next unpublished prerelease number; `/beta-prerelease` publishes that number and bumps once, afterwards. Bump by hand only when the user asks: one number up.

Examples:

- `beta.13` becomes `beta.14`
- `alpha.3` becomes `alpha.4`
- `rc.1` becomes `rc.2`

Do not change the prerelease channel name unless the user explicitly asks for that. Bump only with `bin/bump-prerelease.sh`: it rewrites `version.h`, `data/version.hash` and the version banners, and stages nothing. Stage the rewritten files by explicit path. Never edit the version strings by hand.

The active git hooks can be those of `dev` (shared `core.hooksPath`), which demand a bump on a firmware commit. When that check refuses a commit here, stop and ask the maintainer: do not bump or bypass a hook to get past it.

<!-- PROJECT VERSIONING GUIDELINES END -->

<!-- PROJECT BUILD GUIDELINES START -->
# Project Build Rules

When building release or validation artifacts, never build firmware-only. Any firmware build must also build the filesystem image in the same validation pass so firmware and LittleFS assets stay in sync.

Build with `build.bat` (Windows, from PowerShell) or `./build.sh`, without flags. Use `python build.py` directly only when the wrapper is unavailable, and never with `--firmware` alone.

Exit code 0 is no proof. A build is proven when `build/*.ino.bin` and `build/*.littlefs.bin` both have an mtime from this run and the log contains `Build completed successfully`. Then run `python evaluate.py --quick` and the tests that touch your change (CLAUDE.md, Testing model).

<!-- PROJECT BUILD GUIDELINES END -->

<!-- BACKLOG.MD GUIDELINES START -->
<!-- DO NOT regenerate this block via `backlog agents --update-instructions`. -->
<!-- The full Backlog CLI reference is intentionally extracted to -->
<!-- .claude/backlog-cli-reference.md to keep this file focused. -->

# Task Management (MANDATORY)

**Every piece of work must have a backlog task before any code or project-file edits are made. No exceptions.**

# Backlog.md task management

Use only the **`backlog` CLI** (Backlog.md 2.0.5) for every task read and write: no backlog MCP server, no hand edits of task files. The CLI owns file naming, frontmatter and AC indexing.

- **Commit task files yourself.** The CLI does not commit (`auto_commit: false`). Stage the task file by explicit path and commit it together with the change it belongs to.
- **Create new tasks on the `dev` line**, from your own worktree made from an up-to-date `origin/dev`, and follow the CLAUDE.md there: the CLI here hands out numbers `dev` already uses. Reading and editing existing tasks works on this branch.
- `Task not found` usually means the task file is on the other line: run the command from your own worktree of that line. Older finished tasks are in `backlog/completed/`; many Done tasks are still in `backlog/tasks/`. Go by the status, not by the folder.
- **Commit-msg hook of this branch:** a commit that touches `src/OTGW-firmware/`, `src/libraries/`, `docs/` or `backlog/` names a TASK-NNN, or uses `[no-task]` or a `chore(housekeeping|release|meta|daily-report):` subject. Every TASK-NNN in the message must have its file tracked or staged in `backlog/tasks/`, also next to an exemption. Name a task that is only on `dev` or in `backlog/completed/` as plain text ("dev task 1596") and use `[no-task]`. Never use `--no-verify`.

The pickup command is below. Read `.claude/backlog-cli-reference.md` when you need a command that is not shown here.

## Task pickup (MANDATORY)

When Codex picks up a newly created or existing task, its first action before code, research, or project-file reading is:

```powershell
backlog task edit <id> -s "In Progress" -a '@codex'
```

Add an implementation plan only after the task is active and assigned. Share it with the user and wait for approval before coding, unless the user says to skip the review.

If Codex discovers in-flight work that was started without a task, stop further edits, create a follow-up task on `dev` or pick up an existing one immediately, and document the gap plus the existing implementation and validation evidence there.

## Autonomous task completion

Set the task to **Done** immediately when every acceptance criterion and Definition-of-Done item is ticked with evidence from this session (the command and its result), required validation is green, the implementation notes include branch and coding-agent metadata, and the final summary names the evidence and what was not verified.

Then commit the task file together with the change, and push only as the push policy above allows. Keep commits narrow: stage only files that belong to the completed task and leave unrelated local changes untouched.

Leave a task at **In Progress** only when an acceptance criterion cannot be self-verified, a required validation or Definition-of-Done item is unmet, or coordinated sibling work requires the transition to wait. Record the blocker in the task notes or final summary.
<!-- BACKLOG.MD GUIDELINES END -->
