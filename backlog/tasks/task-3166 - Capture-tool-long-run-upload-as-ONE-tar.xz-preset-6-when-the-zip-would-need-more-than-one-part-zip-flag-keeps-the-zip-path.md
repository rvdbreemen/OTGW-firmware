---
id: TASK-3166
title: >-
  Capture tool: long-run upload as ONE tar.xz (preset 6) when the zip would need
  more than one part, --zip flag keeps the zip path
status: Done
assignee:
  - '@otgw-poc-dev'
created_date: '2026-11-28T21:09:00Z'
updated_date: '2026-12-10T19:37:41Z'
labels:
  - tools
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1202000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-28 'improve the compression on the capture script'. Measured on the real 24 h beta.474 run (208.3 MB raw, today 2 zip parts of 24.08 MB): tar.xz preset 6 = 13.38 MB (-44.5 %, 143 s CPU, 116 MB RAM once at stop); deflate 9 only -3.4 % (skipped, decision coordinator 2026-11-28); xz preset 9 not worth 724 MB RAM; bzip2/LZMA zips do not open in Windows Explorer. Report: OTGW-field-data/_comms/capture_compression_2026-11-28.md. Decision (coordinator 22:58): long-run upload becomes ONE tar.xz preset 6 when the zip would need more than one part (the short-run path already has this fallback, otgw_capture.py write_tar_xz_verified); keep the zip path behind a flag --zip for testers who cannot open tar.xz; the stop message says the xz step takes about 2-3 minutes so nobody thinks it hangs; tester text: 7-Zip (Windows) or tar -xf (Linux/macOS/Windows 10 1803+ tar.exe). otframes.csv and mqtt.csv stay in the upload (CSV readers and analyze-capture rely on them). ADR-202: standard library only. Scripts only: no firmware change, no bump. Not before beta.503 is out and the machine is quiet.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Tool test with a synthetic multi-hour folder: the old code gives 2 parts, the new code 1 tar.xz of about the measured size ratio; red on the old code, green on the new
- [x] #2 analyze-capture skill opens a .tar.xz upload (check its unpack step and fix its docs if needed)
- [x] #3 --zip flag still produces the previous zip parts and its test passes
- [x] #4 Stop message names the xz step duration; tester text in the README/capture docs names 7-Zip and tar -xf
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

Finding (otgw-poc-dev, 2026-12-07): build_upload_zip (TASK-1986) already fell back to .tar.xz when the zip was too big, but a long run puts hours/YYYYMMDD-HH.zip in as stored blobs (they are already deflated), so xz could not shrink them and the result was still two parts. The 13.4 MB of the report comes from the RAW hour files. Fix: write_tar_xz_verified(expand_hours=True) streams every hours/<hour>.zip into hours/<hour>/<files> (zipfile member to tarfile.addfile, no temporary files, sizes read back); build_upload_zip tries ONE expanded tar.xz first for a long run, and only splits (essentials first, expanded rest in part 2) when that is still too big; --zip (zip_only) keeps the earlier build unchanged. Scripts only, standard library only (ADR-202), no firmware change, no bump.

Evidence (synthetic data only, no tester capture, no unit): tests/test_capture_longrun_tarxz.py, 6 synthetic hours with a limit set to 70 % of the zip size. RED on the old code before the change: 3 FAIL (two parts instead of one file; hours not unpacked, 'hours/20261115-08/telnet.log' missing; summary text) and 2 ERROR (zip_only keyword). GREEN after: 5 of 5. The test compares a SHA-256 per file of every hour member against the unpacked tar member (byte-identical), checks one file and no part 2, the --zip flag still gives the old two parts, the summary says 'one file' and 'about 2-3 minutes', and capture_summary.unpack reads the new tar.xz and the old archive (hours/*.zip, from the --zip build) with the same frame files and hashes. Related tests after the change: test_capture_upload_size 3/3, test_capture_tool 63 OK (2 skipped), test_capture_device_data 24 OK, test_capture_py39_compat 3/3; python evaluate.py --quick Passed 104 Failed 0.

Who reads the archive: (1) the analyze-capture skill, scripts/capture_summary.py unpack(): extracts .tar.xz (and -part2), then reads hours/*.zip and now also hours/<hour>/ folders (copied to work/h/<hour>); frame_files and the telnet reader use work/h/*/otframes.log and telnet.log. (2) The tester handbook scripts/README.md (updated here: new format, about 2-3 minutes xz step, 7-Zip and tar -xf, --zip). (3) analyze-capture SKILL.md and references/capture-format.md (one line each, updated). (4) dl-remote-telemetry does NOT read capture uploads (it pulls telemetry batches), no change there. (5) Not checked and not changed: docs/sat/field-run-recipe-2.0.0.md still says hours/YYYYMMDD-HH.zip for the run folder, which stays true for the run folder; the Discord tester text is the coordinator's docs lane (do not hand the new format to a tester before the handbook is published). Open: CPU and RAM of the xz step on a synthetic 24 h set (number and spread) is measured after 23:00, not yet.

State at slowdown (otgw-poc-dev, 2026-12-07 22:4x): implementation and tests committed locally (lane/poc-3166, not pushed). AC1-3 ticked, AC4 open until the xz CPU/RAM measurement is in the notes. Next step after the coordinator's start: measure a synthetic 24 h set (3 runs, BelowNormal, commit charge < 82 % beforehand, no build running, number + spread + what limits the time from the run itself), write it here, tick AC4, then ask for the push slot together with TASK-3325 (cd6cc3e7c, 9e29df30b) and TASK-1412.26 (4ed9ad519). The TASK-3145 Done flip is already on origin/dev (89c2d16ed).

xz measurement, 2026-12-09, laptop on BelowNormal, commit charge 72-76 % at start, synthetic 24 h set (24 hour zips 32.8 MB, 209.6 MB raw; telnet text at realistic compressibility, no tester data). Three runs of build_upload_zip on the expanded tar.xz path: wall 291.7 s / 354.5 s / 284.0 s, CPU 248.2 s / 266.3 s / 258.2 s, peak working set 125 / 126 / 118 MB, 117 MB read, 51 MB written, result one file of 17.8-17.9 MB. Run 1 had no compiler process before or after. Runs 2 and 3 overlapped other sessions' esp32-combo builds (coordinator-reported 06:20-06:25, ~06:32-06:37, ~06:46-06:5x; run 2 was measured with 10 compiler processes at its end, run 3 with 12): treat them as contaminated, they cost +7 % CPU and +22 % wall at most.

Limiter: xz CPU, not disk. CPU time / wall time is 0.85, 0.75 and 0.91 and the whole run reads only 117 MB, which the laptop SSD serves in seconds; xz preset 6 is single-threaded, so wall time follows the CPU speed of the one core and grows when another process takes it (run 2). Spread of the clean figure: CPU 248-266 s (7 %), wall 284-354 s. For comparison the same set with --zip (old two-part route, no xz): 51.0 s wall, 48.3 s CPU, two files (32.1 MB + a small one). So the one-file route costs about 5-6 minutes more on this machine than the old two-part zip; on the field machine the earlier real 24 h figure was 143 s CPU, 116 MB (earlier note). What would have changed the decision: a wall time over 10 minutes on a clean machine. It is under 6 minutes, so the xz step stays default.

Follow-up point (coordinator OK 2026-12-09 06:37, text only after the measurement): when one tar.xz does not fit the 24 MB limit, build_upload_zip spends a full xz pass on it and then splits and compresses the data again. A first run with poorly compressible data showed 631 s wall / 519 s CPU and two files (24.2 MB + small): twice the work for a worse result. Needs its own code change with a red-then-green test on the real function, only after the coordinator agrees. Stop message text: change to 'about 2-3 minutes, up to about 10 minutes on a slow or busy PC' (text change, not yet made).

Stop message (coordinator OK 2026-12-09 06:37): the xz-step line now says 'about 2-3 minutes on a 24 h run, up to about 10 minutes on a slow or busy PC' (console and summary.txt), README updated. Red then green on the real function: test_summary_names_the_one_file_and_the_xz_duration asserts the new text and failed on the old text (1 failed), then tests/test_capture_longrun_tarxz.py 5 passed.

Double xz pass when one archive does not fit (follow-up point): recommendation is NOT to change code now. Reason: it needs data that compresses about twice as badly as the real 24 h set (real set 13.4 MB for the one file, limit 24 MB; the first synthetic set with poorly compressible text gave 24.2 MB), so it is a rare path, and the only cheap fixes are heuristic (a sample-based size prediction can mispredict at the border and then costs the same) or give a bigger part 2 (reuse of pass 1 as part 2 carries the essentials twice). The cost when it happens is bounded: 631 s wall on the loaded laptop, and the new message already says up to about 10 minutes. If a field upload ever hits it, revisit with that capture as the red case.

2026-12-10 backlog audit: all 4 ACs were ticked; code on origin/dev (189d6d46c, b27911888), first in beta.581 (git tag --contains).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All four ACs ticked with evidence in the notes: long-run capture upload as ONE tar.xz (synthetic multi-hour folder, old code 2 parts, new code 1 tar.xz), analyze-capture opens .tar.xz, --zip keeps the previous zip parts, stop message names the xz step and the tester text names 7-Zip and tar -xf. Code on dev, first in v2.0.0-beta.581. Nothing open, nothing forced.
<!-- SECTION:FINAL_SUMMARY:END -->
