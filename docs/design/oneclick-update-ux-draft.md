# One-click upgrade from GitHub releases plus "Show beta releases": UX draft (inventory and states)

Author: otgw-ux-designer, 2026-12-03 23:xx. Status: DRAFT, spec only, no code. The final spec follows the architect's plan (options, integrity, beta channel); every place that depends on it says so. Mockup: `oneclick-update/mockup.html` (`?theme=dark`), sheets at 320 (light), 375 and 1100 (dark). Synthetic data, version numbers are examples.

## 1. Inventory of today's update UI (read at origin/dev, line numbers of that tree)

| What | Where | What the user sees |
|---|---|---|
| "Update Firmware" button | `data/v2.html:922` (Advanced > System Actions), note `:929`, key `h_set.act_update`, `h_set.act_update_desc` ("OTA sketch / filesystem upload", v2.js:773); click handler `v2.js:7163` (`window.location.href = BASE + 'update'`) | A button. No hint that a newer version exists. |
| The /update page | firmware route in `OTGW-ModUpdateServer-esp32.h:488` (setup), GET page `:506-514`, POST `:517`; page source `webui/update.html` (gzipped into the image), success page `webui/update-success.html` | English only (no i18n code in the page). Title "Update to a new release" (:85), "Choose the release zip and press Update", warning that heating control stops 1 to 2 minutes (:87-88), unit info line "Unit ... runs ... Its web files match the firmware" (:89, filled at :660-680), details "what is kept, what to expect" (:91), drop zone for the release zip or the two .bin files (:104), stepper (:111-115): Switch to the firmware updater, Install the firmware, Restart and check the new firmware, Install the web files, Final check; then "Open web UI"; optional "Download a settings backup" (:125); "Advanced: update by hand" (:128). |
| What the page already refuses | `update.html:660-680` | Blocks the one-action update with a plain reason: unit unreadable, partition layout needs a one-time USB migration (with `flash_otgw --migrate`), unit with direct slots (manual forms), no firmware updater (use USB), page opened by hostname instead of IP, reverse proxy; notes for Ethernet and for web files that do not match the firmware. |
| Failure texts of the stepper | `update.html:372-526` | Per step: refused request (HTTP code), updater did not start, connection broke while sending, new firmware failed to start and the updater took over, unit did not come back within two minutes, web files did not mount, version not reported. Each says whether to press Try again. |
| ADR-262 "new version" hint | `v2.js:363-368` (keys `conn.upd_new`, `upd_dismiss`, `upd_ask_*`), `updShowNotice` `:9276` (header chip `#hdrUpd`, a link to the GitHub release page, with a dismiss x), `updAsk` `:9311` (one-time question as a popover), `maybeUpdateCheck` `:9359`, scheduled at `:9862`; pick logic `updParse`, `updPickNewer` `:9243-9275`; API `UPD_API` `:9239` (browser asks api.github.com, cached 6 h, `credentials: omit`, `no-referrer`) | A small header chip "New version available: vX". Click opens the GitHub page in a new tab. Nothing else. |
| Settings | `v2.js:4592-4593` (rows in Settings > Behavior), labels `:1230-1231`; help `settingsHelp.h:69-70`; REST `restAPI.ino:4334-4336`, POST whitelist `:4677`; hidden flag `updatecheckasked` (`v2.js:4790`) | `updatecheck` "Check GitHub for new versions" (off until the one-time question is answered yes) and **`updatecheckbeta` "Also tell about beta versions"**, which already exists. |

Findings that matter for the design:
- The page already has the whole install flow (switch to updater, install firmware, restart and check, install web files, final check) with failure texts, kept/fresh lists, layout and USB refusals. The one-click feature should be a new source for the same flow, not a second UI.
- The beta setting already exists as `updatecheckbeta`. Recommendation: reuse the key, rename the label to "Show beta releases", no new setting (architect decides).
- `/update` is English only; v2 is translated.

## 2. Surfaces

1. Header chip (A1, A2): stays a chip, becomes a button that opens a small popover: version, stable or beta tag as text, "Update now", "What is new" (the GitHub release page, as the chip does today), "Hide until a newer version" (today's x). The chip text stays "New version available: {{ver}}"; a beta adds a text tag "beta" (never colour alone).
2. Advanced > System Actions (B): one line under the buttons: "New version available: {{ver}}". The existing button keeps its label and opens `/update` with the release ready (for example `/update?release=vX`, the form is the architect's).
3. Update page (C1 to H): a source card above the manual chooser. The manual zip chooser and the "Advanced: by hand" form stay exactly as they are (they are the fallback for every failure below).
4. Settings > Behavior (I): the beta row.

## 3. States (mockup letters)

- No update: no chip, no line in Advanced, the source card is not shown. The manual chooser stays. (The page can still show "Check for a new version" only if the architect adds a user-initiated check; not designed here.)
- A1 Update available, stable. A2 Beta available: only when Show beta releases is on, or when the gateway already runs a beta (today's rule in `updPickNewer`, kept).
- C1/C2 Source card on the update page: version, tag, size, source, "Install {{ver}} from GitHub", "What is new". Beta card: warning box, a required checkbox ("I understand and want to install this beta"), the button disabled until ticked. A stable card has no checkbox.
- D Confirm dialog (native `<dialog>`, focus on Cancel, Esc cancels): now and new version, size, one sentence who downloads what (the browser downloads from github.com, checks it, sends it to the gateway), the existing duration and "keep this tab open" sentences, the existing Kept and Starts fresh lists, the optional settings backup link (existing). The admin password prompt is the existing behaviour.
- E1 Downloading: stepper step 1, progress bar with real bytes ("0.6 of 1.4 MB") only when the server sends a length, else a bar without numbers and the words "Downloading". "Cancel the download" works until the download is finished.
- E2 Verifying: stepper step 2, one status line.
- E3 Installing and restarting: the existing steps 3 to 7 with their existing texts and failure texts. No Cancel here: after "Install the firmware" starts there is no safe way back (existing page behaviour).
- F1 Failed, checksum does not match. F2 Failed, no connection to GitHub. F3 Cancelled. All three say plainly "Nothing was installed and your gateway was not changed" (true only before step 4, so the text is only used for steps 1 to 3). Failures from step 4 on use the existing texts.
- G Needs USB: the source card is replaced by a plain notice (not red), no button, one reason, one link to the USB instructions. Reuses the existing refusal logic (layout mismatch, no safeboot, direct slots).
- H Done: all steps ticked, "The gateway runs {{ver}}", "Open web UI". Back in v2 the chip and the Advanced line disappear because the versions are equal.

Rules for every state: status lines use `role="status"`, errors `role="alert"`, buttons at least 44 px, no text below 12 px, steps are text and shape, not colour only, no horizontal scroll at 320 px.

## 4. Settings row "Show beta releases" (I)

- Off by default (the existing default of `updatecheckbeta`).
- Label and help (warns plainly, no invented claims):
  EN: Show beta releases / Beta versions are test builds. They can contain bugs that affect your heating control. Turn this on only if you want to help test. A gateway that already runs a beta always sees newer betas and stable releases.
- The last sentence is today's behaviour (`settingsHelp.h:70`, `updPickNewer`). The row sits next to "Check GitHub for new versions"; with that one off, the beta row is shown but has no effect, so the help adds nothing; recommend greying it out (disabled, with the reason "Needs Check GitHub for new versions") rather than hiding it.

## 5. Copy

New keys for the translated v2 surfaces (nl, de, el drafts; Greek for native review). The update page strings are English only today and stay English in this draft (open point 4).

| key | en | nl | de | el |
|---|---|---|---|---|
| conn.upd_now | Update now | Nu bijwerken | Jetzt aktualisieren | Ενημέρωση τώρα |
| conn.upd_notes | What is new | Wat is nieuw | Was ist neu | Τι νέο υπάρχει |
| conn.upd_tag_stable | stable | stabiel | stabil | σταθερή |
| conn.upd_tag_beta | beta | bèta | Beta | beta |
| conn.upd_running | You run {{ver}}. | Je draait {{ver}}. | Du nutzt {{ver}}. | Εκτελείτε την {{ver}}. |
| conn.upd_beta_note | A test version. It can have bugs. | Een testversie. Ze kan fouten bevatten. | Eine Testversion. Sie kann Fehler enthalten. | Δοκιμαστική έκδοση. Μπορεί να έχει σφάλματα. |
| h_set.upd_avail | New version available: {{ver}}. The update button opens the update page with it ready. | Nieuwe versie beschikbaar: {{ver}}. De updateknop opent de updatepagina met deze versie klaar. | Neue Version verfügbar: {{ver}}. Die Update-Schaltfläche öffnet die Update-Seite mit dieser Version. | Διαθέσιμη νέα έκδοση: {{ver}}. Το κουμπί ενημέρωσης ανοίγει τη σελίδα ενημέρωσης με αυτή την έκδοση έτοιμη. |
| settings.label.updatecheckbeta | Show beta releases | Bètaversies tonen | Beta-Versionen anzeigen | Εμφάνιση εκδόσεων beta |
| settings.help.updatecheckbeta | Beta versions are test builds. They can contain bugs that affect your heating control. Turn this on only if you want to help test. A gateway that already runs a beta always sees newer betas and stable releases. | Bètaversies zijn testversies. Ze kunnen fouten bevatten die je verwarmingsregeling raken. Zet dit alleen aan als je wilt helpen testen. Een gateway die al een bèta draait, ziet altijd nieuwere bèta's en stabiele versies. | Beta-Versionen sind Testversionen. Sie können Fehler enthalten, die deine Heizungsregelung betreffen. Schalte das nur ein, wenn du beim Testen helfen willst. Ein Gateway, das schon eine Beta nutzt, sieht immer neuere Betas und stabile Versionen. | Οι εκδόσεις beta είναι δοκιμαστικές. Μπορεί να έχουν σφάλματα που επηρεάζουν τον έλεγχο της θέρμανσης. Ενεργοποιήστε το μόνο αν θέλετε να βοηθήσετε στις δοκιμές. Μια πύλη που ήδη τρέχει beta βλέπει πάντα νεότερες beta και σταθερές εκδόσεις. |

English-only update page strings (new, `upd.*` in update.html): Install {{ver}} from GitHub; This is a beta. Beta versions are test builds. They can contain bugs that affect your heating control.; I understand and want to install this beta; Install {{ver}}?; Your browser downloads the release from github.com, checks it, then sends it to the gateway.; Downloading: {{done}} of {{total}} MB; Downloading; Cancel the download; Checking the download against the checksum published with the release.; The download does not match its checksum. Nothing was installed and your gateway was not changed. The file may be damaged. Try again. If it fails again, download the release by hand from the release page and choose the file below.; Could not reach github.com. Nothing was installed and your gateway was not changed. Check the internet connection of this computer, or a content blocker, and try again.; Update cancelled. Nothing was installed and your gateway was not changed.; This gateway cannot update itself over WiFi yet. It needs a one-time update over USB first. After that, updates from GitHub work.; The gateway runs {{ver}}.

## 6. Open points for the architect (the final spec depends on them)

1. Can the browser download a release asset at all? Release downloads on github.com redirect to another host; whether that host allows a cross-origin read from the gateway's page is not verified by me. If it does not, "one click" cannot download inside the page, and the UX falls back to: open the release page, download, then choose the file (the manual chooser, unchanged). The states E1 and E2 only exist if the download works.
2. Integrity: what is checked against what (a checksum published with the release, a signature)? The UI will say only what is really checked; state E2 and F1 use the words "checksum published with the release" and need to match the plan.
3. Beta setting: reuse `updatecheckbeta` (rename label, no new key, no firmware change) or a new key.
4. Translate the /update page? It is English only and has no i18n code; the new strings add about 15 sentences. A decision for Robert: stay English (small gzip), or add a pack loader (flash cost, ADR-219 pattern).
5. "Settings-saved note": today the page keeps settings by design and offers an optional backup link. Is an automatic settings backup before the update planned? If yes the confirm dialog gets a "Your settings are saved to your computer first" line; if not, the optional link stays. I wrote the optional link.
6. Downgrade: the draft offers only newer versions (as `updPickNewer` does). A beta to stable move is "newer" only when the stable number is higher; going from a beta to the stable of the same number counts as newer by `updCmp`. Settings written by a newer build and read by an older one is not covered by this draft.
7. USB instructions link: which page in the docs is the target (G).
8. If the page is reached through a reverse proxy or by hostname, the existing refusals apply to the GitHub source too (kept).

## 6b. Question for Robert (ready to send after the architect's plan; one question)

Q: The /update page is English only, and one-click adds about 15 new sentences. Which way?
- A (recommended): stay English for now. Consequence: no flash cost, no new code on the page; Dutch, German and Greek users see English on the update page only, as today. The v2 surfaces (chip, popover, Advanced line, settings row) are fully translated either way. Why it wins: the page is visited a few times a year, the texts are safety-critical and exact, and a pack loader needs its own bench and native review.
- B: add a pack loader to the update page (ADR-219 pattern). Consequence: flash and gzip cost on the safeboot-adjacent page, a second place to keep keys in step, and every error text needs a native review in three languages before it is safe to show during a firmware install. Gain: the whole update flow reads in the user's language.
Main risk of A: a non-English user misreads a failure text. Mitigation: texts are short and say "Nothing was installed" first.

## 7. Evidence and not verified

Read at origin/dev (23:2x laptop clock): v2.js, v2.html, settingsHelp.h, restAPI.ino, OTGW-ModUpdateServer-esp32.h, webui/update.html. Mockup rendered in headless Chrome at three widths (iframe widths for the phone sheets). Not verified: the real download path (CORS, redirect), any checksum source, the real update page in a browser, Greek and German by native readers, screen reader behaviour, real phone.
