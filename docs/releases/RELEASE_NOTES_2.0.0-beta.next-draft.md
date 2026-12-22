# OTGW-firmware v2.0.0-beta.NEXT Release Notes (draft: everything on dev since the last public beta, beta.706)

Not a release yet. This draft lists what changed on dev after the public beta.706 (tag v2.0.0-beta.706). One line per change a tester or user can see, each with its TASK number. Cross-check at compose time against `git log v2.0.0-beta.706..origin/dev -- src/ scripts/ build.py platformio.ini`. Lines marked [BENCH-TBD] are filled from the bench of the build that ships, or cut. Public text: English, no names. The previous draft (beta.642 to beta.706) became `RELEASE_NOTES_2.0.0-beta.706.md`.

## What is new in this beta, in plain words

(nothing yet)

## Left out of the lines above, and why

(nothing yet)

## Not verified yet, in plain words

(nothing yet)

## Known issues

- **DIYLESS shields on a LOLIN S3 Mini (OT-Direct, board mode DIYLESS): a restart can leave the gateway unresponsive** (TASK-3650, open, under investigation). On one tester's unit, a restart from the web interface, or the restart at the end of a web update, can leave the gateway unresponsive until the power is removed and restored. A start after power-on works normally. While the gateway is unresponsive it sends nothing to the boiler, so the boiler runs on its own built-in logic. On that unit the boiler showed a communication fault and fired on its own. Restarts also happen without you: the nightly restart (a setting), saving some settings, and an automatic restart after WiFi trouble; you cannot prevent the last one. Until this is understood on a DIYLESS board: turn the nightly restart off, and restart or update only while you can watch the boiler. If a restart from the web interface does not bring the gateway back within a few minutes, remove the power for a few seconds and plug it back in. A web update is different: in one report a web update left the unit dead and it had to be recovered over USB, so a power cycle may not be enough. On a DIYLESS unit do not update over the web unless you can reach its USB port. If your boiler can fall back on its own thermostat input, keep that as a backup. We are investigating.
- The other known issues of beta.706 stay open, see its notes.
