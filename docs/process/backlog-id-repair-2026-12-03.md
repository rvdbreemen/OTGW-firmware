# Backlog task ID repair, November 2026 (TASK-3042)

On 2026-11-25 the CLI refused ID based commands because 29 task IDs existed twice (59 files: one in `backlog/archive/tasks`, one in `backlog/tasks`, and a stray `task-19 - test-task`). Commit `78571bc20` (TASK-3042, origin/dev) renumbered the archived side; `49e37bcdd` added the new id line and a note to each renamed file; `f00802fce` added a pre-commit check against a second backlog file with the same task id.

This page is the mapping table that the task promised. It is derived from the renames of `78571bc20` (`git show 78571bc20 --name-status -M`), not from memory.

## Rule used

The ID stays with the file that is referenced from outside the backlog; if neither is, with the file in `backlog/tasks` (the one the board shows). The other file gets the next free ID (3040 and up at the time). Sub tasks follow their parent. Details and the reference check are in the notes of TASK-3042.

## What did not change

The ID stays with the active file in `backlog/tasks` for TASK-1 to 26, TASK-242, TASK-243 and TASK-592. ADR, docs, test and commit references to those IDs therefore still point where they did. Notes inside old backlog files that say "TASK-14" and similar are history; most of them mean the active series B. If a reference to an old ID clearly meant the archived task, use the table below.

## Mapping (archived file: old ID to new ID)

| Old ID | New ID | Title (from the file name) |
|---|---|---|
| TASK-1 | TASK-3059 | Audit-and-fix-cMsg-shared-global-buffer-reentrancy-hazard |
| TASK-2 | TASK-3060 | Move-networkStuff.h-function-bodies-to-networkStuff.ino |
| TASK-3 | TASK-3061 | const-correctness-pass-on-MQTT-and-helper-functions |
| TASK-4 | TASK-3062 | Break-OTGW-Core.ino-into-named-logical-regions-with-section-headers |
| TASK-5 | TASK-3063 | Add-bounds-validation-to-all-numeric-settings-in-updateSetting |
| TASK-6 | TASK-3064 | Fix-MQTT-subscription-topic-truncation-and-byte-by-byte-streaming-write |
| TASK-7 | TASK-3065 | Eliminate-String-class-from-FSexplorer-HTTP-handlers |
| TASK-8 | TASK-3066 | Fix-undersized-buffers-overflowCountBuf-MQTT-payload-webhook-expansion |
| TASK-9 | TASK-3067 | Reduce-MQTT-callback-stack-pressure-and-protect-publishToSourceTopic-from-re-entrancy |
| TASK-10 | TASK-3068 | Harden-REST-API-input-validation-postSettings-field-whitelist-Dallas-labels |
| TASK-11 | TASK-3069 | Add-WebSocket-idle-timeout-and-Content-Length-headers-for-file-serving |
| TASK-12 | TASK-3070 | Fix-typos-and-minor-code-quality-issues-across-codebase |
| TASK-13 | TASK-3071 | Upgrade-WiFiManager-from-RC-to-stable-release |
| TASK-14 | TASK-3072 | Check-and-upgrade-WebSockets-DallasTemperature-and-OneWire-libraries |
| TASK-15 | TASK-3073 | Refactor-OTA-updater-flow |
| TASK-15.1 | TASK-3073.1 | Refactor-OTA-page-JavaScript |
| TASK-15.2 | TASK-3073.2 | Refactor-OTA-backend-handler |
| TASK-15.3 | TASK-3073.3 | Clarify-flash-mode-runtime-handling |
| TASK-16 | TASK-3074 | Fix-MQTT-status-first-publish-and-reconnect-republish |
| TASK-17 | TASK-3075 | Align-MQTT-publish-implementation-to-ADR-052 |
| TASK-18 | TASK-3076 | Reclaim-FSexplorer-static-HTML-streaming-buffers |
| TASK-19 | TASK-3077 | Replace-global-sMessage-scratch-buffer-with-smaller-status-representation |
| TASK-20 | TASK-3078 | Reduce-persistent-RAM-used-by-webhook-payload-expansion |
| TASK-21 | TASK-3079 | Compact-OT-MQTT-publish-tracking-tables |
| TASK-22 | TASK-3080 | Release-MQTT-autodiscovery-workspace-after-publish-sessions |
| TASK-22.1 | TASK-3080.1 | Implement-in-place-MQTT-autodiscovery-line-parsing |
| TASK-22.2 | TASK-3080.2 | Implement-streaming-MQTT-autodiscovery-template-rendering |
| TASK-22.3 | TASK-3080.3 | Integrate-and-validate-reduced-workspace-MQTT-autodiscovery |
| TASK-23 | TASK-3081 | Stream-PROGMEM-MQTT-payloads-and-remove-1200-byte-payload-scratch-buffer |
| TASK-24 | TASK-3082 | Convert-all-MQTT-publishes-to-chunked-beginPublish-flow-and-shrink-client-buffer |
| TASK-25 | TASK-3083 | Stream-mqttha.cfg-parsing-and-remove-persistent-MQTT-autodiscovery-workspace |
| TASK-26 | TASK-3084 | Replace-dense-MQTT-publish-tracking-table-with-bounded-sparse-tracking |
| TASK-242 | TASK-3085 | Fix-upgrade-to-v6.6-fails-reported-by-Tomba-on-Tweakers |
| TASK-243 | TASK-3086 | Investigate-Tado-X-DHW-control-not-reflecting-correctly-via-OTGW |
| TASK-592 | TASK-3087 | featmqtt-OT-Thing-SAT-interop-publish-nested-state-JSON-and-handle-OT-Thing-command-topics |

Count: 35 renamed files (35 parents and sub tasks).

## Deleted

- `backlog/archive/tasks/task-19 - test-task.md` (a leftover test task, To Do, no content; the active TASK-19 keeps its ID).

## Why 29 duplicate groups were reported again on 2026-12-03

The coordinator's main tree was 1490 commits behind origin/dev and had 238 uncommitted backlog files. It still held the pre-2026-11-25 archive files (`task-1` to `task-26`, `task-242`, `task-243`, `task-592` next to the active files), so `backlog task list` warned about 29 groups and 59 files and blocked ID based commands. A fresh worktree off origin/dev (`623db7608`) had none of that. Nothing was renumbered a second time.

Rule: agents work in fresh worktrees off origin/dev, never in the main tree. The main tree is only a base for `git worktree add`; do not create, edit or read backlog tasks in it (a stale tree gives stale answers and wrong ID choices for `backlog task create`).

## State checked on origin/dev (2026-12-03)

- 2150 task files under `backlog/`, no two with the same ID in the file name, none with the same `id:` in the front matter.
- `backlog task list --plain` prints no duplicate warning; `backlog task view 19` and `backlog task view 3223` work.
- A checkout that still shows duplicate groups is older than 2026-11-25: update it (fetch, then a fresh worktree off origin/dev) instead of renumbering again.
