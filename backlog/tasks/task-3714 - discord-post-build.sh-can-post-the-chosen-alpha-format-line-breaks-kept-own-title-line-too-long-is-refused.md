---
id: TASK-3714
title: >-
  discord-post-build.sh can post the chosen alpha format: line breaks kept, own
  title line, too long is refused
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T15:55:11Z'
updated_date: '2026-12-22T16:06:57Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 3685000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert chose an alpha post format on 2026-12-22 (OTGW-field-data/_comms/alpha_post_format.md). The post script cannot send it: it strips every control character, so line breaks are lost, and it always puts a Build ready line in front. It must be on dev before the beta.737 alpha post. Found by otgw-dev-2 by reading the script.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A text that starts with the Alpha title line for the version of the zip is posted as it is, with its line breaks and without the Build ready line
- [x] #2 A title line for another version is refused
- [x] #3 A message over 2000 characters is refused, not cut
- [x] #4 Every other check stays and the post log still gets one line per post
- [x] #5 The new tests fail on the old script and pass on the new one; nothing is posted by a test
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Coordinator asked on 2026-12-22 for one more refusal: a text with an open marker of the form @@NAME@@ is not posted. New test red on commit 445b315c9, green after; tests 16 of 16 and payload test 2 of 2.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Host tests on 2026-12-22, nothing posted. tests/test_discord_post_build.py: new script 15 of 15 OK, old script 4 failures (AC5). AC1 own title line posted as it is with line breaks (test_alpha_title_of_this_version_is_posted_as_it_is, and a dry run of the beta.737 draft gave a payload equal to the draft). AC2 another version refused. AC3 2000 characters pass, 2001 refused. AC4 the other refusal tests pass unchanged and one post log line for a multi-line post (curl replaced by a shell function). One old assertion changed on purpose: line breaks now stay. Not checked: a real post to Discord. Not added: a refusal for a left-over @@ placeholder.
<!-- SECTION:FINAL_SUMMARY:END -->
