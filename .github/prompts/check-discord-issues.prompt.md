---
name: check-discord-issues
description: Scan Discord for new OTGW-firmware issues, triage them, and hand them over as backlog tasks.
agent: agent
tools:
   - discord/*
argument-hint: Optional context, for example "focus on beta channels" or "only analyze, do not implement".
---

# Check Discord Issues

Scan the OTGW-firmware Discord server for new user-reported issues since the last check, analyze them and propose a fix. The result is a backlog task, not a code change.

## Important limitation

Only execute the Discord-reading steps if Discord tooling is actually available in this Copilot session.

If Discord tools are not available:

1. Stop before any Discord API action.
2. State clearly that the prompt is ready, but Discord access still needs to be configured in Copilot.
3. Tell the developer which tool capability is missing.
4. Offer a fallback where the developer pastes exported Discord messages for analysis.

## Workflow

Follow these phases strictly and in order.

### Phase 1: Login and read Discord messages

1. Login to Discord using the available Discord tool integration.
2. Read the last-checked timestamp from `.claude/discord_last_checked.txt`. If the file does not exist, default to messages from the last 7 days.
3. Read messages from these channels:
   - `#beta-testing` — channel ID `914498730001072149` — limit 50
   - `#devs-esp-firmware` — channel ID `924989767966425158` — limit 50
   - `#english-support` — channel ID `931267109726593116` — limit 50
   - `#nederlandse-ondersteuning` — channel ID `815561033036333076` — limit 50
4. Filter messages to only those posted after the last-checked timestamp.
5. Exclude messages from the maintainer with user ID `384411356616720384`, username `number3nl`, and exclude bot accounts.
6. Save the current timestamp to `.claude/discord_last_checked.txt` for the next run.

### Phase 2: Identify and triage issues

1. Classify each message as one of: bug report, feature request, question, general discussion, or not relevant.
2. Focus only on bug reports and actionable issues.
3. If no new issues are found, report `No new issues since last check` and stop.
4. Present a numbered list of identified issues with:
   - channel name
   - reporter username, with trailing 4-digit suffix stripped for display when applicable
   - short issue summary
   - relevant excerpts or reply context

Checkpoint: ask the developer which issue or issues to work on. Do not proceed until they select one.

### Phase 3: Analyze the selected issue

1. Read the related conversation or thread for full context.
2. Search the codebase for relevant code paths.
3. Draft a suggested solution with:
   - likely root cause
   - proposed fix
   - affected files
   - possible risks or side effects
   - testing approach
4. Present the plan to the developer.

Checkpoint: wait for developer approval before filing tasks. Do not edit code from this prompt.

### Phase 4: Hand over

This prompt does not branch, bump, build, flash or push. The fix runs through the normal task cycle.

1. Look for an existing task: `backlog search "<topic>" --plain`. If there is one, append the new evidence with `backlog task edit <id> --append-notes "..."`.
2. Otherwise create one task per issue with `backlog task create`: the message link, the reporter's words, the firmware line (1.x or 2.x), and acceptance criteria that can be checked. A wish or change request gets the label `needs-maintainer-ok`.
3. A bug without a capture is not ready: say so, and name the capture to ask for (`capture-mqtt-debug.bat` or `capture-otgw.sh`).
4. Report: issues found, task ids filed or updated, and what you did not check.

The rules for the fix itself are in `.github/copilot-instructions.md` and `AGENTS.md`: work on `dev`, build through `build.bat` / `./build.sh`, and only the bench-tester flashes.

## Rules

1. Never skip checkpoints.
2. Never push without explicit permission.
3. Never use destructive git commands.
4. Keep release-related text in English.
5. If Discord access is unavailable, stop early and explain the missing capability instead of pretending the scan succeeded.