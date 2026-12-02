# Capture tool notes (scripts/otgw_capture.py)

Notes for testers and for the people who read their captures. The tool is the one Python program behind `capture-mqtt-debug.bat`, `capture-mqtt-debug.sh` and `capture-mqtt-debug-macos.sh` (ADR-202).

## Crash log reads (TASK-3169)

- The tool reads the crash log at the start of a run, at the stop and after the boot counter of the unit changed. It does not read it every 30 seconds.
- Between those moments it only polls `GET /api/v2/device/info`, which is answered from RAM and does not touch the flash. A restart of the unit is seen because the boot counter changes; the transcript then shows `[crashlog start CHANGED]` and the new record is read once.
- Why: the old tool read the crash log and `/reboot_log.txt` every 30 seconds, about 5,760 flash reads per day, and kept a unit that was already short of memory busy for no reason.
- This protects only runs started with the updated script. A run that was started with an older copy keeps polling the old way until it is stopped and started again with the new copy. Ask a tester to download the script again before a long run.
- Bench evidence on the bench unit (2026-11-29, beta.504 candidate): 20 polls, 2 crash-log reads, and `[crashlog start CHANGED]` seen once.
