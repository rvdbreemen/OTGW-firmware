# Git hooks (OTGW dev)

This directory holds the project's git hooks. They are NOT active by default
in a fresh clone — git looks at `.git/hooks/` unless told otherwise. Activate
once per clone:

```
git config core.hooksPath .githooks
```

## Hooks

### `pre-commit`

Two passes:

1. **adr-kit gate** — runs `bin/adr-judge` against the staged diff to enforce
   `## Enforcement` blocks in Accepted ADRs. Degrades gracefully (logs and
   continues) when `adr-judge` is not installed. See `.claude/adr-kit-guide.md`.
   Bypass: `ADR_KIT_HOOK_DISABLE=1 git commit ...`

2. **bump-prerelease check** (TASK-560) — if the staged set includes paths
   under `src/OTGW-firmware/` (excluding `version.h` itself) or
   `src/libraries/`, the same commit must change `_VERSION_PRERELEASE` in
   `src/OTGW-firmware/version.h` (both a `+` and a `-` line on that
   `#define`). Run `bin/bump-prerelease.sh` and stage `version.h` +
   `data/version.hash` alongside your code change.
   Maintainer-only bypass: `OTGW_BUMP_HOOK_DISABLE=1`; the rejection text does not name it (TASK-3306).

3. **Backlog task id check** (TASK-3042) - if the staged set includes `backlog/**/*.md`, `scripts/check_backlog_task_ids.py` fails the commit when a staged task file shares its id with another backlog task file (the CLI refuses such an id as ambiguous). Duplicates that the commit does not touch do not block it. Test: `tests/test_backlog_task_id_check.py`. Bypass: `OTGW_TASKID_HOOK_DISABLE=1 git commit ...`

### Gitlink guard in `pre-commit` (TASK-3460)

Section 0 of `pre-commit` runs `scripts/check_push_hygiene.py --staged` and refuses a commit that stages ANY submodule pointer change (mode 160000), for example `docs/sat/decisions` slipping into a script commit (commit e7a5b55d0, 2026-12-16). Only the coordinator's register pointer commit sets the variable `OTGW_GITLINK_ALLOW=1` for that one commit: `OTGW_GITLINK_ALLOW=1 git commit -m "docs(sat): register pointer to <sha>, entry <n> [no-task]"`. The same script runs in CI (`.github/workflows/push-hygiene.yml`) over the range a push adds on `dev` and `lane/**`: dashes, gitlinks (the register pointer is allowed only in a commit whose subject says "register pointer"), unit ids, IPv4 addresses and the bump; locally: `python scripts/check_push_hygiene.py --range origin/dev..HEAD`.

Second pointer that may move (TASK-3643, approved by Robert 2026-12-21): the OpenTherm library `src/libraries/OpenTherm`. The range checks (CI above and the push gate below) allow it only when it is the ONLY gitlink line in the commit and the subject contains the words "library pointer" (case ignored); another submodule, a second gitlink, the library path without the words or the words without the path stay refused. The pre-commit guard cannot read the subject (the message does not exist yet), so the library pointer commit sets `OTGW_GITLINK_ALLOW=1` for that one commit, like the register pointer commit, and the range checks enforce the words: `OTGW_GITLINK_ALLOW=1 git commit -m "fix(ot): library pointer to <sha> (TASK-NNN)"`. A pointer under `src/libraries/` counts as a firmware change, so the same commit carries its `_VERSION_PRERELEASE` bump. `commit-msg` pass 0 checks only `docs/sat/decisions` and does not block it.

### Rule changes in `commit-msg` (TASK-3671)

Pass 1c runs `scripts/check_rule_change.py`: a commit that changes the AGENT-CORE block, a file under `.claude/rules/` or a hook names a `TASK-NNN`, or adds a row to `docs/process/directive-changelog.md`; `[no-task]` is not enough. Warning only; a person switches it to refuse with `ENFORCE = True` in the script. Test: `tests/test_rule_change.py`.

### Hard stops in `pre-push` (TASK-3670)

`scripts/check_protected_push.py` refuses a push to any `release/*` branch (`release/1.x`, `release/2.x`), and a force-push or delete of `dev`, `otgw-1.x.x` or `release/*`. After Robert's yes for that one action: `OTGW_HARDSTOP_OK="<his words>" git push ...`. GitHub branch protection on `dev` and `otgw-1.x.x` is the second line; check that `release/1.x` (renamed from `main`, 2026-12-29) carries the same protection after its rename. Test: `tests/test_protected_push.py`.

### The ADR judge: which copy

The hook uses the newest installed adr-kit plugin. CI and a machine without the plugin use `bin/adr-judge`, an older copy with the same declarative rules (`scripts/ci_instruction_gates.py`). When they disagree, the plugin leads and `bin/` is updated (TASK-3676).

### `pre-push` (TASK-3096)

Reads the pushed ref lines and runs `scripts/check_backlog_task_ids.py --pre-push`: every task file ADDED in the pushed range is compared with `git ls-tree -r origin/dev backlog/`; the same id under another file name (another title) blocks the push, because two worktrees that do not see each other's file pick the same next id and a rebase runs no pre-commit hook. The same file name, or a file the range itself deletes or renames, is fine. `origin/dev` not fetched: warns and skips. Test: `tests/test_backlog_prepush_task_id.py`. Bypass: `OTGW_TASKID_HOOK_DISABLE=1 git push ...`

Second check (TASK-3306): `scripts/check_prerelease_bump.py --pre-push` refuses the push when a pushed commit changes `src/OTGW-firmware/` or `src/libraries/` (added, copied, modified or renamed; `version.h` and `data/version.hash` alone do not count) without adding a `#define _VERSION_PRERELEASE` line to `version.h` in that same commit. A rebase or restack runs no commit hooks and can drop a bump; this is where that is caught. Only commits not yet on `origin/dev` or the remote's old tip are checked; merge commits are skipped. Branches only: `main`, `release/*` (the stable release commit comments the define out) and tags are not checked. Test: `tests/test_prepush_bump_check.py`. Maintainer-only bypass: `OTGW_BUMP_HOOK_DISABLE=1`.

Third check (TASK-3331): `scripts/check_orphaned_test_refs.py --pre-push` looks for identifiers (6 or more characters, with an underscore, a digit or an inner capital) that a pushed commit removes or renames in `src/` and that are gone from `src/` at the tip, and lists the files in `tests/` and `test/host/` that still use them, unless the push touches that test file itself (the retro 2026-12-09 case: `SAT_L3` removed in 90b748952, three tests red for two days). Warn-only: the script prints and exits 0 until a person sets `ENFORCE = True` in it, after the overview of false alarms and the coordinator's confirmation (TASK-3664: before 2026-12-22 a date did it). Known blind spot: names that are one lowercase word (for example `process`) are not seen. False positives go into `scripts/orphaned_test_refs.allow` (one token per line, reason in a comment). Test: `tests/test_check_orphaned_test_refs.py`. Bypass: `OTGW_ORPHANREF_HOOK_DISABLE=1`.

Fifth check (TASK-3592, mechanical push gate): for a push to `dev`, `scripts/check_push_gate.py --pre-push` checks every pushed non-merge commit. Refused: a gitlink change (mode 160000) other than the register pointer `docs/sat/decisions` (exactly one gitlink line, other files in the same commit are fine) or the library pointer `src/libraries/OpenTherm` (exactly one gitlink line and the words "library pointer" in the subject, TASK-3643); in an ADDED line an en or em dash, an `otgw-<12 hex>` unit id, an IPv4 address (127.0.0.1, 0.0.0.0 and the gateway's own access point address 192.168.4.1 excepted) or a local path (the laptop user name, a Windows user-profile or app-data folder; the patterns are in the script); `src/` or `tests/` files in a commit whose subject starts with `docs(` or `backlog:` (the docs slot must not carry code). Binary files carry no added lines and are skipped. A named allow-list in the script (`ALLOW`) holds the paths that legitimately contain a pattern: `.wolf/` (generated, dash) and `i18n/` (typographic range dashes and example masks in translated help), plus the script and its test. A pass prints `[push-gate] ok: N commits checked, 0 findings` to stderr, so a silent hook cannot be mistaken for one that did not run. Override only with `OTGW_PREPUSH_SKIP=<reason>`: `[push-gate] skipped: <reason>` is printed to stderr and the push goes on. Measure it over history with `python scripts/check_push_gate.py --last 200` (counts per rule and every hit).

### `post-checkout` (TASK-1725)

On the first checkout of a new worktree (`git worktree add`; git passes the null ref as the previous
HEAD) it runs `git submodule update --init` for every submodule the commit records, borrowing objects
from the main worktree's full (not shallow) copy with `--reference ... --dissociate`. Normal branch
switches are left alone, and a failure never blocks the checkout (it prints the command to run).
Bypass: `OTGW_SUBMODULE_HOOK_DISABLE=1 git worktree add ...`

### `commit-msg` (TASK-659)

Three passes, plus a subject time check (TASK-3098): a subject that starts with `docs(adr)` or `docs(skill)` and contains `Robert` or `Accepted` may not carry a `YYYY-MM-DD HH:MM` or `YYYY-MM-DD ~HH:MM` time later than the commit's author date (read with its UTC offset from `git var GIT_AUTHOR_IDENT`; `scripts/check_commit_subject_time.py`, test `tests/test_commit_subject_time.py`). Past times and planned slots such as `08:00 beta` pass. Bypass: `OTGW_TASKID_HOOK_DISABLE=1`.

1. **Task reference required for firmware/docs commits** — if any staged path
   matches `src/OTGW-firmware/**`, `src/libraries/**`, `docs/**`, or
   `backlog/**`, the commit subject or body must reference at least one
   `TASK-NNN` identifier OR carry one of these exemption tags:

   - `[no-task]` anywhere in the message
   - Subject prefix `chore(housekeeping):`, `chore(release):`,
     `chore(meta):`, or `chore(daily-report):`

2. **Referenced tasks must have a record on disk** — every `TASK-NNN` named in
   the message must have a matching `backlog/tasks/task-NNN-*.md` file
   tracked or staged in this commit. Prevents commit messages from referring
   to backlog entries that never made it into git.

   Bypass: `OTGW_TASK_HOOK_DISABLE=1 git commit ...`
   or: `git commit --no-verify` (skips ALL hooks).

3. **The named task must be updated in the same commit** (TASK-3972, Robert 2026-12-30) - every `TASK-NNN` in the commit subject must have its `backlog/tasks/task-NNN-*.md` file added, modified or renamed in the same commit (checked with `git diff --cached --name-status -- backlog/tasks backlog/archive/tasks backlog/completed` as A/M/R). A `TASK-NNN` only in the body needs at least one task markdown A/M/R in the commit. Exemptions stay: `[no-task]` or a `chore(housekeeping|release|meta|daily-report):` subject prefix. Test: `tests/test_commit_msg_task_updated.py` (red on the old hook, green on the new).

## Why hooks live in `.githooks/` (not `.git/hooks/`)

`.git/hooks/` is a per-clone path that git creates fresh on every clone and
never tracks. Hooks committed under `.githooks/` are versioned with the
codebase — every contributor gets the same enforcement rules after the
one-time `git config core.hooksPath .githooks`.
