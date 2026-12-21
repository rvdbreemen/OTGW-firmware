# OTGW-firmware v2.0.0-beta.NEXT Release Notes (draft: everything on dev since the last public beta, beta.694)

Not a release yet. This draft lists what changed on dev after the public beta.694 (tag v2.0.0-beta.694, on commit b8f4f1c46). One line per change a tester or user can see, each with its TASK number. Cross-check at compose time against `git log v2.0.0-beta.694..origin/dev -- src/ scripts/ build.py platformio.ini`. Lines marked [BENCH-TBD] are filled from the bench of the build that ships, or cut. Public text: English, no names. The previous draft (beta.642 to beta.694) became `RELEASE_NOTES_2.0.0-beta.694.md`.

## What is new in this beta, in plain words

### Hardware boards and network

- **A wired unit keeps its DNS server when it moves away from WiFi** (TASK-3629). A unit with stored but unreachable WiFi that switched to Ethernet could run without a DNS server until the next DHCP renewal, so names (for example of the MQTT broker) did not resolve. The Ethernet DNS server is now kept and written back when it is lost. [BENCH-TBD: tests on the computer only, not confirmed on a cabled unit]

## Left out of the lines above, and why

- **Tools only, no change in the firmware:** TASK-3636 (`--soak-waiver` for the beta publish script).

## Not verified yet, in plain words

- TASK-3629 is tested on the computer only.

## Known issues

- The known issues of beta.694 stay open, see its notes.
