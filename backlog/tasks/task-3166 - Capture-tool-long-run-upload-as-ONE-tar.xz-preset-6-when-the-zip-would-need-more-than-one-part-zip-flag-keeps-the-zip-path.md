---
id: TASK-3166
title: >-
  Capture tool: long-run upload as ONE tar.xz (preset 6) when the zip would need
  more than one part, --zip flag keeps the zip path
status: To Do
assignee: []
created_date: '2026-11-28T21:09:00Z'
updated_date: '2026-12-05T08:10:00Z'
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
- [ ] #1 Tool test with a synthetic multi-hour folder: the old code gives 2 parts, the new code 1 tar.xz of about the measured size ratio; red on the old code, green on the new
- [ ] #2 analyze-capture skill opens a .tar.xz upload (check its unpack step and fix its docs if needed)
- [ ] #3 --zip flag still produces the previous zip parts and its test passes
- [ ] #4 Stop message names the xz step duration; tester text in the README/capture docs names 7-Zip and tar -xf
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.
<!-- SECTION:NOTES:END -->
