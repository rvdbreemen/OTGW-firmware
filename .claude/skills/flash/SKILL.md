---
name: flash
description: Points to the bench-tester on the 2.x line; it does not flash. On dev only the otgw-bench-tester agent flashes a unit. Use it when someone types /flash
disable-model-invocation: true
---

# /flash: ask the bench-tester (2.x)

On `dev` only `otgw-bench-tester` flashes a unit (maintainer directive, 2026-11-11). This skill builds and flashes nothing itself (TASK-2962).

1. **Build** through the wrapper: `build.bat` (Windows) or `./build.sh`. Never `python build.py` or `python flash_esp.py`. One build at a time on the machine; announce it to the coordinating session.
2. **Send the bench request** straight to `otgw-bench-tester`, with a copy to the coordinator: the githash, the absolute path of the flash zip, the behaviour to check, and for a bug the reproduction on the old code.
3. **Wait** for its report before you rebuild in that worktree or push.

The bench-tester uses WiFi OTA first and USB only when OTA cannot work. Details: `docs/guides/agent-build-and-bench.md`, "Test automation".

A user who flashes his own gateway follows `docs/guides/FLASH_GUIDE.md`. For the 1.x line (ESP8266) work in the `otgw-1.x.x` worktree.
