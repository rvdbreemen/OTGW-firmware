# Remote telemetry consent: proposal for after the first beta

Author: otgw-ux-designer, 2026-12-02. For Robert (via the coordinator). Text of the consent is Robert's; nothing here changes it without his yes.

Already decided for beta 1 (not in this note): order masked before kept, "pseudonymous, not anonymous", retention sentence in the choice paragraph, re-ask sentence dropped.

## 1. Four-line summary layer

What changes: the dialog opens with four short lines in plain words, and the full text sits behind a "What exactly is sent" control (the Settings card already has that control, `rtel.what_is_sent`, and `showRtelInfo()`).

Draft summary (EN, for Robert to approve or rewrite):
- What: "Your gateway sends its heating measurements and diagnostic log to the firmware maker."
- Why: "So we can find and fix problems we cannot reproduce on a test bench."
- Who sees it: "The maintainer. Passwords and names are removed, but the data shows when your heating runs."
- Stop: "Off unless you say yes. Turn it off any time under Settings > System > Remote telemetry."

Pro: a non-technical tester can decide from 4 lines; nothing is hidden (full text one tap away, and still the text that was consented to). Con: two texts to keep in step; the drift test must pin the summary against the full text too. Risk: a summary that sounds friendlier than the full text is a dark pattern; keep "shows when your heating runs" in it.
Effort: small. One new key set, one render change in the dialog and the wizard step, one test; the full strings stay as they are. About half a day with the drift test.
Needs Robert: yes (it is new consent wording). Needs a CONSENT_VER decision: the summary adds no data category, so no raise is proposed.

## 2. Language packs (NL, DE, EL)

ADR-309 keeps English everywhere for beta 1 (Robert's decision). Proposal for the beta after: translate the same text, once the summary layer (item 1) is settled, so the translators work on the final text once. A tester who does not read English consents to text they may not read; for a consent that is the weakest point left.
Effort: three packs of about 25 keys; review by native readers (Robert for NL; DE and EL need a reviewer from the community). The "no scrub claim without a scrub" rule applies per language: the drift test must read each pack's `dlg_masked` for its claim phrases, or the packs must be generated from the English claims list.
Needs Robert: when, and who reviews DE and EL.

## 3. Button wording

Robert chose same-style buttons; the wording is his. Only for his information: "Yes, help out" is warm and slightly pushy; the neutral pair is "Yes, send data" / "No, keep it off". Nothing proposed unless he wants it.

## 4. Smaller open points

- The Settings card switch posts consent version 1 without showing the text (flip review S3). Cheapest honest fix: the switch first opens the same dialog. Robert's judgement stands; the stored consent record says "text seen" for a user who did not see it.
- Render check at 390 px with contrast (muted text, WCAG 4.5:1) and keyboard (radio cards, Esc, focus): after the flip build is on a bench unit, via the bench-tester.
