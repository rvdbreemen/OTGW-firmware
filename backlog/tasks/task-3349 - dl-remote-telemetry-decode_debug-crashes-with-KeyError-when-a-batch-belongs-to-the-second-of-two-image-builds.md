---
id: TASK-3349
title: >-
  dl-remote-telemetry: decode_debug crashes with KeyError when a batch belongs
  to the second of two --image builds
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T01:32:44Z'
updated_date: '2026-12-10T01:59:00Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
ordinal: 1258000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
dl_telemetry.py decode_debug: with two --image arguments, a batch whose build is the other image makes esp_image.read_cstr raise KeyError. The except tuple (OSError, OverflowError, ValueError, IndexError) does not catch it, so the run crashes after the full download (seen 2026-12-10, qtoe pull, 8 min lost). Workaround so far: one matching image per unit. Fix: catch KeyError in decode_debug, keep the batch undecoded (count it) instead of aborting the run. Found during the first daily telemetry report.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A test with two images and a batch of the second build fails on origin/dev be2e31b21 (KeyError) and passes with the fix
- [x] #2 decode_debug counts the undecodable batches and the run finishes with the decoded rest
- [x] #3 tests/test_dl_remote_telemetry.py passes in full
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Cause: EspImage.read_cstr raises KeyError for an address outside the image; decode_debug caught OSError, OverflowError, ValueError, IndexError only, so a batch of the second --image build aborted the run after the full download (qtoe pull 2026-12-10, 8 min lost).

Measured on the real qtoe records (build 577, 12298 with debug text) decoded with the 574 image: KeyError 12013, IndexError 26, struct.error 1 and 258 decoded WITHOUT an error (wrong text). So adding KeyError alone is not enough: the next wrong-image record raised struct.error, and the 258 silent ones stay wrong. Every batch record carries build_id (64 hex) equal to EspImage.build_id (62176 real records: each matches exactly one image).

Fix: decode a record with the image whose build_id equals the record's build_id; a record of a build without an image is counted as not decodable; a record without build_id tries the images in order, catching KeyError, struct.error and the old set. Open source check: not applicable, about 8 lines in our own script.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
decode_debug now picks the firmware image by the record's build_id and no longer aborts on a record of the other build. AC1: tests/test_dl_remote_telemetry.py class DecodeDebugTwoImages (3 tests, synthetic images built with the real otrec.pack_mix and dbg_encode): on be2e31b21 3 of 3 fail (KeyError 'address 0x3c0000c5 not in the image', plus two wrong-text assertions), with a KeyError-only variant 2 of 3 still fail (silent wrong decode), on the fix 3 of 3 pass. AC2: test 1 asserts 'decoded from 2 records, 1 records not decodable'. Real data: qtoe (build 577, 12298 records with debug text) plus rexa (build 574, 12171) of the 2026-12-10 daily pull, both images in both orders: old code crashed with KeyError on qtoe, the fix decodes 24469 records, 0 not decodable, text identical (sha256 prefix 91a730c72c0c) to the two single-image decodes. AC3: python -I tests/test_dl_remote_telemetry.py ran 31 tests, OK (56 s). Not verified: python evaluate.py --quick not run and nothing pushed (local commit, coordinator's slot); the CLI itself was not run end to end with two images against the dashboard, only decode_debug on locally stored raw batches.
<!-- SECTION:FINAL_SUMMARY:END -->
