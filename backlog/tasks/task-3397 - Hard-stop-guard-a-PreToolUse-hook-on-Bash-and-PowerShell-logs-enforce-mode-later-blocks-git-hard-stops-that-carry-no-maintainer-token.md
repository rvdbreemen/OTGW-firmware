---
id: TASK-3397
title: >-
  Hard-stop guard: a PreToolUse hook on Bash and PowerShell logs (enforce mode
  later blocks) git hard stops that carry no maintainer token
status: To Do
assignee: []
created_date: '2026-12-10T23:03:52Z'
updated_date: '2026-12-22T12:03:01Z'
labels:
  - tooling
milestone: 2.1.0
dependencies: []
ordinal: 1329000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The hard stops have no deterministic gate today:
- push to main, push to release/*, stable tag push;
- force-push;
- `git add -A`, `--no-verify` / `--no-gpg-sign`, `OTGW_BUMP_HOOK_DISABLE`;
- `git reset --hard`, `git checkout -- .`.

`.claude/settings.json` runs bypassPermissions with `Bash(*)`, and `.githooks/pre-push` does not check main, release/* or tags (its header, lines 8-9).

This task adds `.claude/hooks/hard-stop-guard.py`, a PreToolUse hook on `Bash|PowerShell`.
- It tokenizes the command (argv, not a regex on the raw text).
- It logs every hard stop to `%LOCALAPPDATA%\OTGW-capture\hardstop-guard.log` and exits 0 (log-only).
- Enforce mode (exit 2) exists behind a flag file that this task does not create.
- A one-shot token file written by the coordinator after Robert's explicit yes lets one named action through.

The design note by otgw-architect (rules, parsing, scope, token, log, release flows, replay numbers) is committed with the hook as `docs/guides/hard-stop-guard.md`. The reference prototype and its 62 cases (classify.py, cases.py, replay.py) are in `C:\Users\rvdbr\AppData\Local\OTGW-capture\hardstop-design\`. They are a reference, not the hook.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The hook is registered in `.claude/settings.json` under PreToolUse with matcher `Bash|PowerShell`, mirroring the backlog-mcp-guard entry. A test feeds `git push origin main` (OTGW-firmware remote) once as tool_name Bash and once as PowerShell; both are logged as would-deny.
- [ ] #2 Parsing is argv-based: - heredoc and PowerShell here-string bodies stripped; - shlex tokens, split on `&& || ; | & ( )`; - redirections dropped; - `bash -c` / `sh -c` recursed; - `cd` and `git -C` tracked; - `NAME=value` set earlier in the same command resolved. The prototype's 62 cases pass against the hook's own classify function, including the must-stay-clean cases: `git push origin HEAD:dev`, `git push -n`, `git merge -n`, `git checkout --ours -- "$f"`, `git add -A <paths>`, `git -c core.hooksPath=.githooks commit`, and grep/echo/commit-message text that only mentions hard-stop words.
- [ ] #3 Each rule has a test that goes red on a mutant with that rule removed and green with it, and the output of both runs is in the task notes. The rules are push-protected, push-tag, force-push, no-verify, add-all, add-dot, reset-hard and checkout-dot.
- [ ] #4 Log-only is the default. With no flag file, every hard stop exits 0 and writes one JSON line with: - ts, session_id, tool_name, cwd, rule, target, mode, decision; - cmd: at most 200 chars, with secrets masked. A test shows a `ghp_` token and an `https://user:secret@` URL masked.
- [ ] #5 Enforce runs only while `%LOCALAPPDATA%\OTGW-capture\hardstop-enforce` exists. It then exits 2 with a message that names the rule, the target and the token route. A test covers both states with a temp flag path. The enforce flag is OFF by default, and this task does not create the flag file. `docs/guides/hard-stop-guard.md` states that turning enforce on needs Robert's explicit yes.
- [ ] #6 Fail-open on any hook error: malformed payload JSON, an unparsable command and a missing git binary each exit 0 and log a parse-error or hook-error line. A test covers all three.
- [ ] #7 The token is `%LOCALAPPDATA%\OTGW-capture\hardstop-allow.json`, holding `set_by`, `robert_yes`, `expires` and a `grants` list of {rule, target}. Tests show: - a matching grant allows one action, and a second identical action is would-deny; - an expired token is ignored; - the file is renamed to `hardstop-allow.used-<ts>.json` when the last grant is used; - the read-modify-write takes an O_CREAT|O_EXCL lock; - every token use is logged with set_by and robert_yes.
- [ ] #8 Repo scope (R-A): push-protected and push-tag fire only when the remote resolves to `rvdbreemen/OTGW-firmware`. A test pushes `main` from a temp repo whose origin is another URL (the register-batch case) and finds it clean.
- [ ] #9 Main-worktree scope (R-B, coordinator decision A, 2026-12-11): add-all, add-dot, reset-hard and checkout-dot are would-deny only in the main worktree of OTGW-firmware (`git rev-parse --git-dir` equals `--git-common-dir`). Elsewhere they are logged as data for the review before enforce. A test with a linked worktree shows the log line without a would-deny.
- [ ] #10 Tag pushes: - `v<semver>-alpha.N` and `v<semver>-beta.N` tags are logged as exempt and never denied (Robert's standing permission of 2026-11-14); - a stable tag such as `v2.0.0` is push-tag; - `--tags` and `--follow-tags` are push-tag.
- [ ] #11 Release flows: a test runs the commands below through the hook. - **Needs token:** `/release-2x` (`git push origin "$CAND:refs/heads/release/2.x"`, `git push origin HEAD:release/2.x`, the stable tag push) and `/release` 1.x (`git push origin main` on the otgw-1.x.x line). - **Clean or exempt:** `/beta-release-2x` (`git push origin HEAD:dev`, the beta tag push) and the register `git push origin main`.
- [ ] #12 Replay on the real hook: - The replay is re-run with the real hook's classify function over the same two transcripts, 5b0fbbb7 and d09d8160, without repo or worktree resolution. - The counts per rule are within the prototype's numbers in the design note (§10), and every difference is explained in the task notes. The live transcript may have grown, so new commands are listed separately. - R-A and R-B are proven only by the temp-repo tests of AC 8 and AC 9, not by the replay.
- [ ] #13 Cost: a command without `git` and without `OTGW_BUMP_HOOK_DISABLE` starts no subprocess, and a test asserts it. The median wall time per call for 50 non-git and 50 git payloads is recorded in the notes. This AC has no threshold.
- [ ] #14 `tests/test_hard_stop_guard.py` runs inside `python scripts/run_tests.py`, one file per call while commit charge is high. `docs/guides/hard-stop-guard.md` is committed with the hook. This task does not change CLAUDE.md.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
