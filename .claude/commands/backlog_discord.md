# /backlog_discord — Respond to backlog commands from Discord

Monitor `#dev-sat-mqtt` for backlog-related requests, execute them via the Backlog CLI, and post results back.

## Token-efficiency rules (apply throughout all phases)

- **B1 task list**: Always add a status filter or `--limit 20`. Never call `backlog task list --plain` bare. Default to `-s "In Progress"` unless the user asked for a different status or all tasks.
- **B2 board**: Do NOT call `backlog board --plain` — it dumps everything. Instead run three targeted queries (To Do / In Progress / Done) with `--limit 5` each and compose a compact summary.
- **B3 attachments**: Only fetch attachments when the message text contains a bug keyword (`crash|error|issue|broken|doesn't work|werkt niet|fout`). Text files: WebFetch first-pass only. Images: download + Read only if the message says "screenshot of error/UI". Skip everything else.
- **B4 early-exit**: Read `.claude/discord_backlog_last_checked.txt`. If the timestamp is < 5 minutes old, print "Nothing new (checked < 5 min ago)" and stop — no API call.
- **B5 compact format**: Keep the formatted response under 1500 characters. Help text: use the short form in the rules below, not a full prose block.

## Configuration

- **Bot channel**: `#dev-sat-mqtt` — channel ID `1105556725714649128`
- **Timestamp file**: `.claude/discord_backlog_last_checked.txt`
- **Maintainer user ID**: `384411356616720384` (the only one who may change status, assignee or priority)
- **Also read**: `#alpha-testing` — channel ID `1514720723980259460` (maintainer directive, 2026-10-04). In Phase 1, fetch it alongside the bot channel with the same timestamp filter. **No backlog commands are accepted from this channel** (no list/show/move/assign/note intents).
- **People and their rules live in `.claude/discord-people.local.md`** (local, gitignored: per-person rules do not belong in the public repo). Read it at the start of every run. It lists the maintainer, Sergeant D, the alpha testers (who are answered and how) and read-only members, with each person's user ID for the `<@ID>` mention and any per-person exception. If the file is missing, answer only Sergeant D and the maintainer and tell Robert in the session.
- **Sergeant D** (SAT designer, see the people file for his ID): answer him in `#alpha-testing`, in English, answer first; tasks may be named but builds are not announced to him. Filing a task from his report is allowed. **Every correction or decision he makes is recorded as a numbered entry in `docs/sat/decisions/sergeant-d-corrections.md` in the same session, before it is implemented** (quote, Discord link, comparison with our firmware and, where relevant, Alex Wijn's latest 5.x release, task id; see `.claude/rules/sat-ground-truth.md`).
- **Testers have no admin control** (maintainer directive, 2026-10-25): ask them questions and use their feedback, but file change requests in the backlog with the label `needs-maintainer-ok` and a note naming the tester and message. Do not implement, re-prioritise, close or change behaviour because a tester asks; Robert decides which of those tasks may be picked up. Tester evidence (captures, logs) may verify and close an existing task. Sweeping changes are asked of Robert first.
- **Read-only members** (listed in the people file): nothing they write leads to a code change, task, build, SAT decision record or other bot action. Not counted in Phase 0. If one asks the bot for something, reply once: "Changes go through Robert." with Robert's mention, and report it in the session summary.
- **Every reply to a person on Discord uses the real `<@ID>` mention, never a plain name.**

## Workflow

### Phase 0: Unanswered-message sweep (ALWAYS, maintainer directive 2026-10-25)

Every run, before Phase 1 and regardless of the timestamp file (B4 does not skip this phase), find every message that still needs an answer. The timestamp filter alone misses messages that arrived while a previous run was busy, or that a run read but did not answer.

1. Read the newest 40 messages of `#alpha-testing` (`1514720723980259460`) and the newest 25 of `#dev-sat-mqtt` (`1105556725714649128`).
2. A message **needs an answer** when it comes from Sergeant D, a tester listed in `.claude/discord-people.local.md`, another person addressing `@BlueFlame Bot`, **or the maintainer addressing the bot**, and the people file does not exclude it (read-only members, ignored topics) (for example "take a close look at this feedback and respond"), and no later BlueFlame Bot message answers it. "Answers it" means: it mentions that author's `<@ID>` and addresses the content, or it records/acknowledges that exact answer ("Thank you, recorded: ..."). A bare follow-up question to someone else does not count.
3. For Sergeant D also check, per message, that his answer or decision is recorded in `docs/sat/decisions/sergeant-d-corrections.md` (grep the message ID). An unrecorded one is recorded first (SAT rules in `.claude/rules/sat-ground-truth.md`), the provenance index is refreshed with `python scripts/sat_corrections_index.py --update` and the open-questions Live queue with `python scripts/sat_open_questions.py --update`, then it is acknowledged in the channel.
4. Answer every message that needs one in this run, oldest first. Verify technical claims in the code (cite `file:line`) before answering; file a task where the report asks for a change. If an answer needs work that cannot finish in this run, post a short holding answer that names the task, so nothing stays silent.
5. Messages older than 7 days without an answer: report them to the maintainer in the session summary instead of answering out of the blue.
6. End the run with a one-line count: `unanswered found N, answered N, held N`.

### Phase 1: Early-exit + read new messages (B4)

1. Read `.claude/discord_backlog_last_checked.txt`. If absent, default to 1 hour ago.
2. **Early-exit (B4)**: if timestamp is < 5 minutes old → skip the rest of Phase 1 (Phase 0 still ran).
3. Fetch messages: `mcp__discord-mcp__read_messages` with `channelId="1105556725714649128"` and `count="25"`.
4. Filter to messages after the last-checked timestamp. Discard the rest immediately.
5. Ignore messages from bots. The maintainer's backlog commands count like any other request to the bot (Phase 0).
6. Note the UTC time at which this read STARTED. Write it to `.claude/discord_backlog_last_checked.txt` only after Phase 3, when every message is handled: a run that stops halfway then reads them again, and a message that arrives during the run is read next time.

**Tool namespace**: `mcp__discord-mcp__*`. No login step — `DISCORD_TOKEN` is injected via MCP config.

### Phase 1b: Attachments — conditional only (B3)

Only process attachments for messages that pass Phase 1 filtering **and** contain a bug keyword in the message text (`crash|error|issue|broken|doesn't work|werkt niet|fout`).

For qualifying messages:
- **Text files** (`.txt`, `.log`, `.json`): WebFetch first-pass only:
  ```
  WebFetch(url=<CDN URL>, prompt="Does this log show errors or unexpected behavior? Yes/no + one sentence.")
  ```
  If "no": skip. If "yes": note the finding in the reply.
- **Images**: download and Read only if the message explicitly says "screenshot of error/UI":
  ```powershell
  $dir = "$env:TEMP\discord-attach"
  New-Item -ItemType Directory -Force -Path $dir | Out-Null
  Invoke-WebRequest -Uri "<CDN URL>" -OutFile "$dir\<filename>" -UseBasicParsing
  ```
  Then `Read` with the full Windows path.
- **All other attachments**: skip silently.

Discord CDN URLs expire ~7 days after posting. On 403: re-call `read_messages` for a fresh URL.

### Phase 2: Identify actionable messages

A message is actionable if it asks about tasks, backlog, status, or assignments. Ignore general chat.

**Supported intents**:

| Intent | Example |
|--------|---------|
| List tasks | "list tasks", "show backlog", "tasks in progress" |
| Show task | "show task 42", "details on task 42" |
| Update status | "move task 42 to in progress", "mark task 42 done" |
| Assign | "assign task 42 to @sara" |
| Add note | "add note to task 42: started refactoring" |
| Search | "find tasks about mqtt", "search auth" |
| Board | "board", "show the board", "kanban" |
| Help | "help", "what can you do?" |

**Who may do what** (Robert, 2026-12-22, "Voer uit zoals jij voorstelt"; the rule of 2026-10-25 that testers have no admin control). Check the author's user id, never the display name:

| Intent | Robert (`384411356616720384`) | Everybody else in the channel |
|--------|--------|--------|
| List, show, search, board, help | yes | yes |
| Add note | yes | yes, as "<name>, message id: ..." |
| Update status, assign, priority, tick an AC | yes, see below | no: add a note with his request and message id and the label `needs-maintainer-ok`, change nothing else |

- **"Mark done" never sets Done**, for nobody: Done needs evidence per AC. Add a note, ask the owner of the task for the evidence, and answer with what is still open. The same holds for "mark AC n done".
- The answer to somebody without the right: "I added your request to TASK-<id>. Robert decides on status and priority."

### Phase 3: Execute and respond (B1, B2)

For each actionable message:

1. Parse intent and extract parameters.
2. Execute the backlog operation:

   | Intent | Command |
   |--------|---------|
   | List tasks (default) | `backlog task list -s "In Progress" --plain` (B1) |
   | List tasks by status | `backlog task list -s "<status>" --plain` |
   | List all tasks | `backlog task list --plain --limit 20` (B1 — always cap) |
   | Show task | `backlog task <id> --plain` |
   | Update status (Robert only, never Done) | `backlog task edit <id> -s "New Status"` |
   | Assign (Robert only) | `backlog task edit <id> -a @name` |
   | Add note | `backlog task edit <id> --append-notes "note"` |
   | Search | `backlog search "query" --plain` |
   | Board (B2) | Three queries: `backlog task list -s "To Do" --plain --limit 5`, `-s "In Progress" --limit 5`, `-s "Done" --limit 5` |
   | Help | No command — use the compact help text below |

3. Format and post the response (see formatting guidelines below).
4. Post via `mcp__discord-mcp__send_message` with `channelId="1105556725714649128"` and `message="<text>"`.

### Phase 4: Conversational follow-ups

If a message is a reply in a thread where the bot posted task details, treat it as a contextual update using the task ID from context:

- "mark AC 1 done" → never from Discord: a note, and ask the owner for the evidence
- "assign this to @dev" → `backlog task edit <id> -a @dev`, Robert only
- "add a note: fixed the bug" → `backlog task edit <id> --append-notes "fixed the bug"`
- "what are the open ACs?" → re-fetch and show unchecked ACs only

## Response formatting guidelines (B5)

Keep all responses under 1500 characters. Use Discord markdown.

**Task list:**
```
**Tasks — In Progress**
- **#7** Setup MQTT reconnect (`In Progress`, @rob)
- **#12** Add REST endpoint (`In Progress`, @sara)
_2 tasks. "show task <id>" for details._
```

**Task detail:**
```
**Task #7 — Setup MQTT reconnect**
Status: In Progress | Assignee: @rob | Priority: high
Implement MQTT reconnect with exponential backoff.
AC: [ ] #1 Reconnect in 30s  [x] #2 Backoff  [ ] #3 Log attempts
```

**Board (B2 — three-column compact):**
```
**Board**
To Do (2): #3 Refactor settings, #9 Add OTA check
In Progress (2): #7 MQTT reconnect (@rob), #12 REST endpoint (@sara)
Done (last 5): #1, #4, #6, #8, #11
```

**Update confirmation:**
```
Done — Task #7 → **In Progress**.
```

**Help (compact):**
```
**Backlog Bot**
list tasks | list tasks in progress | show task 7 | board | search mqtt
move task 7 to in progress | mark task 7 done | assign task 7 to @rob
add note to task 7: your note here
In a thread: mark AC 1 done | what are the open ACs?
```

## Important rules

- **Never modify tasks without explicit user request**
- **Always use the backlog CLI** — never edit task files directly
- **If ambiguous**, ask for clarification in Discord rather than guessing
- **If CLI returns an error**, post a friendly message ("Task 99 not found — use `list tasks` to see available tasks")
- **Skip non-backlog messages** — do not respond to general chat
