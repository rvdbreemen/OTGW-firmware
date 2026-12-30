# Backlog.md CLI Reference Guide

Full CLI reference for task management in this project. Read this when you need command details.

> CLI version: **backlog.md 2.0.5** (TASK-3739; the backlog MCP server is no longer used, Robert 2026-12-23).
> Install: `npm install -g backlog.md@2.0.5`. Built-in help: `backlog agent-instructions` and `backlog <command> --help`.

### What is different in 2.x

- Finished tasks are in `backlog/completed/`; `backlog/archive/tasks/` holds the tasks that were dropped.
- The first command in a tree with 1.x data, a read too, migrates that tree without a question: 1285 files moved, one line
  in `backlog/config.yml`, a new block in `AGENTS.md`. Rebase an old lane onto origin/dev BEFORE you run the CLI in it.
- `AGENTS.md` has no Backlog block on purpose: the block of 2.x holds em dashes, which the push gate refuses. If a migration
  puts it back, take the version of dev.
- Done with open criteria needs `--force`; the Done gate below still asks for the waiver line.
- Giving a task that has an assignee to somebody else needs `--take-over <revision>`. `task complete` does not exist any more.
  A finished task is read-only until it is restored.
- One lock for all worktrees of a clone: when a call says "already in progress", wait and try again.
- An edit also compares the other local branches. "has different text here. Edit the displayed version on branch ..." means that
  an unpushed edit of the same task is on that branch: its owner lands it or removes the branch. Nothing was changed.

### Tasks for the 1.x line

Create every new task on `dev`, also a task for the 1.x line (Robert, 2026-12-23, his tick "1.x-taken via dev"), from a worktree
on an up-to-date `origin/dev`. The CLI on the `otgw-1.x.x` branch hands out numbers that `dev` already uses. Reading and editing
an existing task works on both branches.

Way back, if 2.x has to go: `git revert` the migration commit of TASK-3739, then `npm install -g backlog.md@1.57.4`. Tested on a
copy: no conflicts after edits made with 2.x, and 1.57.4 reads and edits the files.

---

## The Golden Rule

**NEVER edit task files directly. ALL task operations use `backlog` CLI commands.**

Tasks live in `backlog/tasks/task-<id> - <title>.md`. The CLI handles Git, metadata, file naming, and relationships.

---

## Task Workflow

```bash
# 1. Find or create
backlog search "<topic>" --plain
backlog task create "Title" -d "Description" --ac "Criterion 1" --ac "Criterion 2"

# 2. Start work (do this FIRST before writing any code)
backlog task edit <id> -s "In Progress" -a @claude

# 3. Write implementation plan, share with user, wait for approval before coding
backlog task edit <id> --plan $'1. Analyze\n2. Implement\n3. Test'

# 4. During implementation: mark ACs done and append notes
backlog task edit <id> --check-ac 1 --check-ac 2
backlog task edit <id> --append-notes $'- Completed X\n- Next: Y'

# 5. Record files touched (new v1.45)
backlog task edit <id> --modified-file src/OTGW-firmware/MQTTstuff.ino

# 6. Finish
backlog task edit <id> --final-summary "PR description"
backlog task edit <id> -s Done
```

---

## Definition of Done

A task is Done only when ALL of:
- All ACs checked: `backlog task edit <id> --check-ac N`
- All DoD items checked: `backlog task edit <id> --check-dod N`
- Final summary written: `backlog task edit <id> --final-summary "..."`
- Status set to Done: `backlog task edit <id> -s Done`
- Tests pass, no regressions

---

## Test Plan Section (firmware changes)

For the full pre-merge checklist (build, lint, test, hardware/browser smoke tests), see `docs/guides/pr-checklist.md`. The Test Plan below is the task-level counterpart: the per-task steps that feed into the checklist.

Any task that changes firmware behaviour a human could only verify on real
hardware MUST include a `## Test Plan` section in the notes. Without it,
regressions surface weeks later as user reports on Discord or Tweakers rather
than as a failing AC.

Required for: OpenTherm pipeline changes, MQTT topic changes, OTA path
modifications, SAT control loop changes, BLE/SAT pairing, WiFi/Ethernet stack,
anything that flips a feature flag observed by Home Assistant.

Append to any task with:

```bash
backlog task edit <id> --append-notes $'## Test Plan\n- Precondition: ...\n- Step 1: ...\n- Expected MQTT topic/value: ...\n- How to roll back: ...'
```

**Template** (keep it to 3-5 bullets):

```
## Test Plan
- Precondition: device state, settings, connected peripherals
- Steps: numbered actions that exercise the change
- Expected observable: MQTT topic/value, REST response, OLED text, log line
- Negative case: what SHOULDN'T happen (avoid silent regressions)
- Roll-back: how to revert if the change misbehaves in the field
```

Historic tasks (closed without Test Plan) should be retrofitted when reopened.

---

## Task Creation

| Action | Command |
|---|---|
| Basic | `backlog task create "Title"` |
| With description | `backlog task create "Title" -d "Description"` |
| With AC | `backlog task create "Title" --ac "Criterion 1" --ac "Criterion 2"` |
| With milestone | `backlog task create "Title" -m "2.0.0"` |
| With priority | `backlog task create "Title" --priority high` |
| With references | `backlog task create "Title" --ref src/api.ts --ref https://github.com/...` |
| With modified files | `backlog task create "Title" --modified-file src/OTGW-firmware/MQTTstuff.ino` |
| With documentation | `backlog task create "Title" --doc https://design-docs.example.com` |
| With custom order | `backlog task create "Title" --ordinal 5` |
| Create draft | `backlog task create "Title" --draft` |
| Create subtask | `backlog task create "Title" -p 42` |
| No DoD defaults | `backlog task create "Title" --no-dod-defaults` |

---

## Task Editing

| Action | Command |
|---|---|
| Edit title | `backlog task edit 42 -t "New Title"` |
| Edit description | `backlog task edit 42 -d "New description"` |
| Change status | `backlog task edit 42 -s "In Progress"` |
| Assign | `backlog task edit 42 -a @claude` |
| Set labels (replace all) | `backlog task edit 42 -l backend,api` |
| Add label | `backlog task edit 42 --add-label backend` |
| Remove label | `backlog task edit 42 --remove-label api` |
| Set priority | `backlog task edit 42 --priority high` |
| Set milestone | `backlog task edit 42 -m "2.0.0"` |
| Clear milestone | `backlog task edit 42 --clear-milestone` |
| Set ordinal | `backlog task edit 42 --ordinal 3` |
| Add plan | `backlog task edit 42 --plan $'1. Step one\n2. Step two'` |
| Add notes (replace) | `backlog task edit 42 --notes "What I did"` |
| Append notes | `backlog task edit 42 --append-notes $'- Did X\n- Did Y'` |
| Add final summary | `backlog task edit 42 --final-summary "PR description"` |
| Append final summary | `backlog task edit 42 --append-final-summary "More details"` |
| Add comment (new v1.46) | `backlog task edit 42 --comment "Review note"` |
| Add comment with author | `backlog task edit 42 --comment "Note" --comment-author "@claude"` |
| Track modified file (new v1.45) | `backlog task edit 42 --modified-file src/OTGW-firmware/MQTTstuff.ino` |
| Add dependencies | `backlog task edit 42 --dep task-1 --dep task-2` |

---

## Marking a wait

A task that cannot move until Robert decides, or until field evidence arrives, carries a marker. `scripts/agentic_throughput.py` dates each wait from the git history of the task file (TASK-1647), so set and clear the marker in its own edit, at the moment the wait starts and ends.

| Wait | Start | Stop |
|---|---|---|
| Maintainer decision | `--add-label needs-maintainer-ok` (older tasks: `needs-decision`) | `--remove-label needs-maintainer-ok`, in the edit that records the decision in the notes |
| Field evidence, whole task | `-s "In Review"` (only field validation is left) | `-s Done` when the evidence is in, or back to `To Do` / `In Progress` |
| Field evidence, one AC while other work goes on | `--add-label needs-field-data` (older tasks: `waiting-for-field`, `field-verification`) | `--remove-label needs-field-data` when the evidence is in |

- Setting a task to Done ends every wait, also when a stale marker stays behind.
- `field` and `field-report` say where a report came from; they are not waits.
- `auto_commit` is off: commit the task file soon after the edit. The script takes the time from `updated_date` in the commit, which is the last edit before that commit.

---

## Acceptance Criteria

| Action | Command |
|---|---|
| Add AC | `backlog task edit 42 --ac "New criterion" --ac "Another"` |
| Check AC #1 | `backlog task edit 42 --check-ac 1` |
| Check multiple | `backlog task edit 42 --check-ac 1 --check-ac 3` |
| Uncheck AC #2 | `backlog task edit 42 --uncheck-ac 2` |
| Remove AC #3 | `backlog task edit 42 --remove-ac 3` |
| Mixed | `backlog task edit 42 --check-ac 1 --uncheck-ac 2 --remove-ac 3 --ac "New"` |

**Note:** `--check-ac` accepts multiple flags: `--check-ac 1 --check-ac 2`. No comma-separated or range syntax.

### AC Deviation Protocol

Not every AC survives contact with reality. When it becomes clear mid-task that an AC cannot be met as written, do NOT silently ship a partial Done. Instead:

1. **Record the deviation** in task notes before closing:
   ```bash
   backlog task edit 42 --append-notes $'AC<N> deviation: <why it could not be met as written>, <what was done instead>, <follow-up task id if any>.'
   ```
2. **Decide the label of the AC**:
   - If the AC was aspirational (e.g. "gate fails CI") and reality forced a softer version (WARN not FAIL), either leave it unchecked with a note, or mark checked and cite the softer form in the note. Be explicit about which.
   - If the AC can't be met because the work legitimately split into a follow-up task, create that task with `backlog task create` and cite its ID in the note.
3. **Request user sign-off for binding-rule deviations**: deviations on ACs tied to ADR-080 pattern-level rules need user approval before marking the task Done. Structural or scope-level deviations can usually be closed autonomously with a good note.
4. **Final summary must name the deviation** so it surfaces in the PR description, not buried in notes. A reviewer reading the commit should understand immediately which ACs were met literally and which were met by a written deviation.

**Prior art** (good examples of deviations documented correctly):

- TASK-296 (evaluate.py String class): widened regex and split reporting per spec, but the AC-2 promotion to FAIL was deferred because 19 existing hot-path violations would block every CI run. Note explained the deferral + follow-up for burning down the debt.
- TASK-294 (CSRF collectHeaders): code fix landed, but the AC-2 browser cross-origin proof was deferred to the pre-release smoke test (hardware required). Flagged in the final summary, not silently skipped.
- TASK-308 (build.py smoke tests): --help smoke shipped; AC-2 fixture-based `_parse_image_header` parser was deferred with a follow-up proposal, because extracting a pure parser was out of scope for the smoke test.

The rule of thumb: if a reviewer looking at your commit a year later can't tell which ACs were literal vs which were negotiated, your deviation isn't documented well enough.

---

## Definition of Done Items

| Action | Command |
|---|---|
| Add DoD | `backlog task edit 42 --dod "Run tests" --dod "Update docs"` |
| Check DoD #1 | `backlog task edit 42 --check-dod 1` |
| Uncheck DoD #1 | `backlog task edit 42 --uncheck-dod 1` |
| Remove DoD #2 | `backlog task edit 42 --remove-dod 2` |

---

## Task Comments (new v1.46)

Comments are timestamped entries appended to a task, separate from implementation notes. Use for review feedback, field observations, or async coordination.

```bash
# Append a comment
backlog task edit 42 --comment "Field test passed on LOLIN S3 Mini, log_e visible on USB CDC."

# Comment with explicit author
backlog task edit 42 --comment "Needs AC3 field validation." --comment-author "@sergeantd"

# Multiple comments in one call
backlog task edit 42 --comment "First note" --comment "Second note"
```

Comments appear in the task file under a `## Comments` section and are visible in `backlog task 42 --plain`.

---

## Modified File Tracking (new v1.45)

Record which source files a task touches. Enables file-based search across tasks.

```bash
# During or after implementation
backlog task edit 42 --modified-file src/OTGW-firmware/MQTTstuff.ino
backlog task edit 42 --modified-file src/OTGW-firmware/MQTTHaDiscovery.cpp

# Search tasks by file (useful for "what tasks touched this file?")
backlog search --modified-file MQTTstuff --plain
backlog search --modified-file platform.h --plain
```

---

## Viewing and Searching

| Action | Command |
|---|---|
| View task | `backlog task 42 --plain` |
| List tasks | `backlog task list --plain` |
| Filter by status | `backlog task list -s "In Progress" --plain` |
| Filter by assignee | `backlog task list -a @claude --plain` |
| Filter by milestone | `backlog task list -m "2.0.0" --plain` |
| Filter by priority | `backlog task list --priority high --plain` |
| Filter by parent | `backlog task list -p 865 --plain` |
| Sort by priority | `backlog task list --sort priority --plain` |
| Sort by id | `backlog task list --sort id --plain` |
| Search | `backlog search "auth" --plain` |
| Search tasks only | `backlog search "login" --type task --plain` |
| Search with status | `backlog search "api" --status "To Do" --plain` |
| Search by priority | `backlog search "mqtt" --priority high --plain` |
| Search by file | `backlog search --modified-file MQTTstuff.ino --plain` |
| Limit results | `backlog search "heap" --limit 10 --plain` |
| Archive | `backlog task archive 42` |

**`backlog task list` works.** The old "returns empty" note did not reproduce on 2026-11-04 (TASK-1635): v1.55.3 on Windows listed 115 of 115 task files, and 35 with `-s "To Do"`; v1.46.1 on Linux listed all 115 too.

**Windows: no multi-line arguments through `backlog.cmd`.** cmd.exe cuts the argument list at the first newline inside an argument. A multi-line `-d`, `--notes` or `--plan` keeps only its first paragraph and every later flag is silently dropped. For multi-line text call `node <npm-prefix>/node_modules/backlog.md/cli.js ...` directly (on this machine `C:\nvm4w\nodejs\node_modules\backlog.md\cli.js`), or add paragraphs one by one with `--append-notes`.

---

## If the CLI hangs

Measured 2026-12-04 in a worktree with many active lanes: `backlog task create` ran into a 100 s timeout and printed nothing, while the process used 0.1 s of CPU. It was waiting, not computing. The cause is in the shared `backlog/config.yml`: `remote_operations: true` and `check_active_branches: true` make every call scan the remotes and every branch that was active in the last 30 days. With both set to `false` in that one worktree, the same `task create` took 13 s.

`check_active_branches` is also what keeps task ids from colliding across lanes. Never change it in the shared config and never commit a change to `backlog/config.yml`.

What to do:

1. Run one CLI call at a time, in the foreground, and call `node <npm-prefix>/node_modules/backlog.md/cli.js ...` directly (on this machine `C:/Users/rvdbr/AppData/Roaming/npm/node_modules/backlog.md/cli.js`). Do not start a second call while one hangs, and do not run it as a background command when memory is short: the harness stops background shells under memory pressure.
2. If it still times out, set both keys to `false` in your own worktree only (unstaged), run the one command, and restore the file at once with `git checkout backlog/config.yml`. Check `git status --short` before you commit: `backlog/config.yml` must not be listed.
3. With the check off, the new id is taken from the local files only. The duplicate-id guard of TASK-3042 still runs at commit; rebase onto origin/dev right before you create the task, and if the guard objects, renumber as the guard says.

---

## Multi-line Input

Shells do not convert `\n` in normal quotes. Use ANSI-C quoting:

```bash
# Bash/Zsh
backlog task edit 42 --plan $'1. Step one\n2. Step two\n3. Test'
backlog task edit 42 --append-notes $'- Completed login flow\n- Added tests\n- TODO: edge cases'
backlog task edit 42 --final-summary $'Implemented X.\n\nChanges:\n- Added Y\n- Fixed Z'

# POSIX portable
backlog task edit 42 --notes "$(printf 'Line1\nLine2')"

# PowerShell (shell completion available via: backlog completion powershell)
backlog task edit 42 --notes "Line1`nLine2"
```

---

## Final Summary Format

Write like a PR description. Include: what changed, why, user impact, tests run, risks/follow-ups.

```
Implemented pattern X because reason Y.

Changes:
- Added function foo() in bar.ino (handles edge case Z)
- Updated settings struct to include new field

Tests:
- Verified on ESP8266 NodeMCU with live OTGW hardware
- Checked MQTT discovery payloads in HA

No breaking changes to MQTT topics or REST API.
```

---

## Done gate (task files)

`.githooks/pre-commit` runs `scripts/check_done_gate.py` when a task file in `backlog/tasks`, `backlog/completed` or `backlog/archive/tasks` is staged (TASK-3332, TASK-3739). It looks at
every staged task file that goes to **Done** in this commit (status Done now, not Done in HEAD; a new file counts as not Done, a renamed file is compared with its old path).
A task that was already Done and only gets a note is never blocked.

An open AC is a `- [ ] #N` line between `<!-- AC:BEGIN -->` and `<!-- AC:END -->`. Definition of Done items are not ACs. For
every open AC the file needs one line in the maintainer's own words:

```
Waiver AC<N> (Robert, DM <id> | interactive HH:MM): "<his words>" for "<the waived AC text or the option he chose>"
```

- `<N>` is the plain integer of the AC in the task file. A letter suffix (`AC5b`) does not match: if a plan splits an AC, the
  split part gets its own number or the line names the whole AC (see "One half of an AC" below).
- `<id>` is the Discord message id (15 to 25 digits), or write `interactive HH:MM` for an answer given in the CLI (the clock time of
  the answer, from `date`). When that minute is not known, write `interactive, between HH:MM and HH:MM, exact minute not recorded`;
  never make up a minute.
- `<his words>` is Robert's text as he wrote it, 1 or more characters, no double quote inside it, all on one line. A bare
  `"A"` is fine: the for-text says what the A chose.
- `for "<...>"` is the text of the waived AC, or the option text he chose, 10 or more characters. Straight and curly double quotes both match.
- One line per open AC. The risk that stays and the follow-up task id (or "none") go in the Final Summary next to the line; the
  Final Summary points at the waiver line instead of repeating it.
- Without the line, the gate lists the AC numbers. Tick the AC with its evidence instead, or ask Robert for the waiver. A line that starts with `Waiver AC` but does not match the form is quoted back in the output (`line not accepted`; TASK-3497).

**Superseded form (TASK-3497; Robert approved it narrowly as "A ja", DM 1583012354218532888).** For an AC that is met elsewhere, because the task was superseded or the work landed in another task or commit, one line replaces the waiver:

```
Superseded AC<N>: TASK-<id> | <reason, 10 or more characters>        or        Superseded AC<N>: <githash, 7 to 40 hex> | <reason>
```

- The replacement task must exist as a task file with status Done or In Review; a hash must be an ancestor of HEAD (`git merge-base --is-ancestor`). Otherwise the line is refused and quoted with the reason.
- It records where the AC is met; it is not a waiver and has no quote of Robert. Use it only for superseded or landed-elsewhere tasks, never to skip evidence.
- The gate prints `SUPERSEDED AC<N> by <ref>` in every mode, so the use shows in the commit output.
- When every open AC of the task is superseded, the Final Summary must name each replacement (task id or hash), or the gate refuses.

One half of an AC: when Robert waives only one half of an AC, the line names the AC by its integer, the waived half goes in the
for-text (for example `for "the in-app GitHub button half of AC5"`), and the Final Summary says which half is met, with its
evidence, and which half is waived (TASK-3401).

What the gate does not do:

- It checks the format, not the source. It cannot tell whether the quote really is Robert's; reviewers read the quote.
- It does not require a Final Summary. A task whose ACs are all ticked can go to Done without one (known gap).
- It does not look at whether a ticked AC has evidence.

Mode: WARN since 2026-12-09, and it stays that way: Robert chose "B. Blijven waarschuwen" (interactive 09:40, 2026-12-22, TASK-3416). The
gate prints the list and the commit goes through, so whoever closes the task reads the warning and acts on it. Setting `ENFORCE` in the
script to `True` needs a new decision by Robert. There is no bypass variable. Tests: `python tests/test_done_gate.py` (runs the real
hook and script in a scratch repository).

---

## Common Issues

| Problem | Solution |
|---|---|
| Task not found | `backlog task list --plain` or check `backlog/tasks/` directory |
| AC won't check | `backlog task 42 --plain` to see correct AC index numbers |
| Changes not saving | Ensure using CLI, not editing files directly |
| Metadata out of sync | Re-edit via CLI: `backlog task edit 42 -s <current-status>` |
| Label replace vs add | `-l` replaces all labels; use `--add-label`/`--remove-label` for incremental changes |

---

## Editing a task under high load: scratch clone

When the main tree is busy (another agent is building or running a test sweep) the
Backlog CLI can take minutes per call or time out. A small scratch clone gives a
quiet tree for editing an existing task:

```bash
git clone --shared --no-checkout --single-branch -b <lane> <repo> /tmp/bl-scratch
cd /tmp/bl-scratch
git sparse-checkout set backlog .githooks scripts
echo "remote_operations: false" >> backlog/config.yml
backlog task edit <id> ...          # the CLI remains the only writer of backlog/tasks
git add backlog/tasks/<task>.md && git commit -m "backlog: ..."
```

Then fetch the commit (or just the task file) from the clone into your own lane and
commit it there; the real commit still goes through the repository hooks.

Limits:
- Do not use this for `task create` (the id counter and the index belong to the main
  tree).
- First check whether another branch already has a newer version of the same task.
- The CLI stays the only writer of `backlog/tasks`; never edit the task file by hand.
