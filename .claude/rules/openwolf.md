---
description: OpenWolf protocol enforcement — active on all files
globs: **/*
---

- Check .wolf/do-not-repeat.md before generating code
- The hooks maintain .wolf/anatomy.md and .wolf/memory.md: do not update them by hand; reading anatomy.md or cerebrum.md is optional (grep cerebrum.md on demand)
- After receiving a user correction, update .wolf/cerebrum.md immediately (Preferences or Learnings) or .wolf/do-not-repeat.md (Do-Not-Repeat)
- LEARN from every interaction: if you discover a convention, user preference, or project pattern, add it to .wolf/cerebrum.md. Low threshold — when in doubt, log it.
- BEFORE fixing any bug or error: read .wolf/buglog.json for known fixes
- AFTER fixing any bug, error, failed test, failed build, or user-reported problem: ALWAYS log to .wolf/buglog.json with error_message, root_cause, fix, and tags
- If you edit a file more than twice in a session, that likely indicates a bug — log it to .wolf/buglog.json
- When the user asks to check/evaluate UI design: run `openwolf designqc` to capture screenshots, then read them from .wolf/designqc-captures/
- When the user asks to change/pick/migrate UI framework: read .wolf/reframe-frameworks.md, ask decision questions, recommend a framework, then execute with the framework's prompt
