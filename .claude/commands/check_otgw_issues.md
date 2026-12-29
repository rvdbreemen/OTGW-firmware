# /check_otgw_issues: sweep Discord, GitHub and Tweakers for user-reported issues

Run by the coordinator session. It scans the three sources for items since the last check, triages them and hands the work to the right session. It does not branch, bump, build or fix in the main tree: the main tree is read-only for the coordinator, fixes run as lanes of `otgw-dev` through the normal task cycle (`.claude/skills/implement-next-task/SKILL.md`).

## Who does what

| Step | Owner |
|---|---|
| Read the sources, triage, dedupe | coordinator (this command) |
| Answer a tester or reporter in public | `BlueFlame Communication Officer` posts; the coordinator approves the text first ("GO" with the exact wording) |
| File backlog tasks for new items | `otgw-architect` (backlog CLI is slow, never kill it) |
| Implement a fix | `otgw-dev` lane, after the task exists; flash and bench only through `otgw-bench-tester` |
| Sergeant D questions | BlueFlame only, one question per message (`.claude/rules/sat-ground-truth.md`) |

Never answer a tester yourself, never DM a tester, never promise a date or a release.

## Token-efficiency rules

- **O7 Early exit**: the stamp files are local, not in git; a missing one counts as 3 days ago. If all three stamp files (`.claude/discord_last_checked.txt`, `github_last_checked.txt`, `tweakers_last_checked.txt`) are younger than 2 hours, print "Nothing new since last check" and stop. A stamp older than 3 days counts as 3 days ago (BlueFlame has handled older Discord traffic); say so in the report.
- **O2** Discord: `limit=25` per channel, filter by message id or time after the stamp, drop the rest at once.
- **O3** GitHub: classify from the body in the list JSON; fetch comments (first 5) only for bug reports.
- **O4** Tweakers: triage on `<description>`; read `<content:encoded>` only for keyword hits.
- **O1** Attachments: metadata first. Never `Read` a whole log, `Grep` it. A screenshot a tester posted is private material: BlueFlame saves it under `OTGW-field-data/_comms/<name>/` unopened; open it only when the triage needs it. Device-info JSON (hostname, IP, MAC, SSID) stays private, never quoted.
- **O5** Backlog dedupe by URL, not by `#N`: `grep -rlF "github.com/rvdbreemen/OTGW-firmware/issues/<N>" backlog/` (also `/pull/<N>`); a hit means known, append a note instead of a new task.
- **O6** Write the triage to the scratchpad, present one line per item.

## Phase 1: read the sources

1. **Discord** (`mcp__discord-mcp__read_messages`, `limit=25`): `#beta-testing` 914498730001072149, `#alpha-testing` 1514720723980259460, `#devs-esp-firmware` 924989767966425158, `#english-support` 931267109726593116, `#nederlandse-ondersteuning` 815561033036333076. Exclude Robert (`384411356616720384`), bots and BlueFlame's own posts. BlueFlame already watches these channels and relays tester messages with their ids: use this sweep to catch what it did not relay, not to duplicate its answers.
2. **GitHub**: `gh issue list --repo rvdbreemen/OTGW-firmware --state open --limit 50 --json number,title,body,createdAt,updatedAt,labels,author,url` and `gh pr list ...` (step 0b of implement-next-task). Leave out `rvdbreemen` and `[bot]` accounts.
3. **Tweakers** (Dutch, summarise in English): RSS `https://gathering.tweakers.net/rss/list_messages/1653967`, saved as bytes then decoded with `errors='replace'`; leave out `number3` and `rvdbreemen`; keyword filter `werkt niet|niet meer|fout|crash|bug|error|probleem|kapot|broken|fails|issue|doesn't work`.
4. Note per source the UTC time at which its read STARTED. Write no stamp yet: that is the last step of Phase 3.

## Phase 2: triage

For each surviving item: source, reporter, one-line English summary, attachment finding, and the class: bug (priority high, needs a capture), feature or question (label `needs-maintainer-ok`, one DM question to Robert with options and a recommendation, never an interactive CLI question), already known (task id).

- A bug without a capture is not analysed: the answer asks for one (`capture-mqtt-debug.bat` / `capture-otgw.sh`, device info with addresses removed), via BlueFlame.
- Say which line the report is about (1.x ESP8266 on `otgw-1.x.x`, or 2.x on `dev`) from the version the reporter names; if unnamed, ask.
- **Do not pick a reading of an unclear sentence** (2026-12-16: our public reply stated the opposite of what a tester meant and needed a correction). Quote the tester's words, ask what they meant, and let BlueFlame flag the ambiguity.
- Check the OpenTherm gateway equipment matrix for boiler or thermostat questions (`.claude/rules/discord.md`).

## Phase 3: hand off

1. New items: message `otgw-architect` with the source URL or message id, the class, the line, and the dedupe result; it files one task per item (URL in the description, label `github` for GitHub items, `1.x` and the 1.x milestone for ESP8266-only reports, `2.0.0` for dev) and reports the ids. It reads the code on both lines when a report may exist on `dev` too (read only, labelled "code read, not run").
2. Known items: ask the architect or the owner to append the new evidence to the existing task (the reporter's own words and message ids, a private-data note where needed).
3. Replies: draft the text, check it against the facts you opened this session (task status, release notes, ADR status), then send BlueFlame "GO" with the exact wording. Public text: English (Dutch in `#nederlandse-ondersteuning`), answer first, real `<@ID>` mention taken from the message author field, no dash, no date, no promise, no task id, no timing of a fix, nothing about device details. Read it back and record the message id.
4. Fix work starts only from a task, as a lane, with the reproduce-then-prove rule of CLAUDE.md. A hard stop (release, PIC flash, push to a release branch, force-push, merging someone else's PR) needs Robert's yes for that action.

5. **Stamps, last.** Write the start time of Phase 1 to a source's stamp file only when that source was read in full and each of its items was handed off. A run that stops earlier leaves the old stamp, so nothing that was read and never filed is skipped.

## Report

End with one block: sources read (with the time range), items triaged, task ids filed or updated, replies sent (message ids), questions for Robert (one DM each), and what was NOT checked (a source skipped, an attachment not opened, a line not read in code).
