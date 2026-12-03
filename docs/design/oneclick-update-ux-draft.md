# One-click upgrade from GitHub releases plus "Show beta releases": UX draft (inventory and states)

Author: otgw-ux-designer, 2026-12-03 23:xx. Status: DRAFT v2, spec only, no code. Decisions since v1 (via the coordinator): files come from the GitHub Pages site of the repo with a sha256 manifest (Robert, DM "A", msg 1578183021792591953, 2026-12-03 23:58); manual upload stays unchanged; the /update page stays English only (Robert, 23:57, verbatim: "De update pagina blijft altijd alleen engels."). Reuse research and test plan: `oneclick-update-research-and-tests.md`. Mockup: `oneclick-update/mockup.html` (`?theme=dark`), sheets at 320 (light), 375 and 1100 (dark). Synthetic data, version numbers are examples.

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

Source of the files: the Pages site named by the manifest (decided). The page never reads release files from github.com (blocked by CORS, research section 2).

- A0a Checking: the update page shows "Checking for a newer version..." (`role="status"`) while the ADR-262 check runs or a cached answer is read (6 h cache, as today).
- A0b Up to date: "You are up to date." with the running version, a "Check again" button (bypasses the cache; counts against the GitHub rate limit, so one click, then disabled for 30 s). No source card.
- No update known, check switched off: the page shows only the manual chooser, as today. A single line "Automatic check is off. Turn it on in Settings." links to Settings > Behavior. Nothing is fetched from GitHub.
- A1 Update available, stable. A2 Beta available: only when Show beta releases is on, or when the gateway already runs a beta (today's rule in `updPickNewer`, kept).
- C1/C2 Source card on the update page: version, tag, size, source, "Install {{ver}} from GitHub", "What is new". Beta card: warning box, a required checkbox, button disabled until ticked. Stable has no checkbox.
- D Confirm dialog: now and new version, size, who downloads what (the browser downloads from the GitHub Pages site of the project, checks it, sends it to the gateway), duration and "keep this tab open", Kept and Starts fresh lists (existing), and **the settings backup**: a checkbox "Save a copy of my settings to this computer first", checked by default, with the plain line "The file contains your passwords. Keep it private." (the admin password is stored as plain text in settings.ini, OTGW-ModUpdateServer-esp32.h comment at the `safebootSyncNvs` block). Focus on Cancel, Esc cancels.
- Settings backup step (step 1 of 8 in the stepper): the page fetches `/settings.ini` from the gateway and saves it as a file named `otgw-settings-<version-running>.ini` (no date, no clock claim). If the fetch fails, a warning with two buttons, "Continue without a backup" and "Cancel"; never silent. Unchecked box: the step is skipped and not shown as done.
- E1 Downloading (step 2): real bytes ("0.6 of 1.4 MB") from the manifest size; the bar only moves with real bytes. "Cancel the download" until the download is complete.
- E2 Verifying (step 3): SHA-256 of each file against the manifest, and against the API digest when it answered. One status line.
- E3 Installing and restarting (steps 4 to 8): the existing steps and texts. No Cancel after "Install the firmware" starts.
- F1 Checksum mismatch. F2 No connection (GitHub unreachable). F3 Cancelled. F1 to F3 say plainly that nothing was installed and the gateway was not changed (true only before step 4).
- F4 Manifest missing or unreadable (404, bad JSON, wrong layout word): not an error wall. A warning-style notice, "Open the release page" as the primary button, the manual chooser stays. The gateway is untouched.
- G Needs USB: no button, plain reason, link to the USB instructions (existing refusal logic: layout mismatch, no safeboot, direct slots).
- H Done: all steps ticked, "The gateway runs {{ver}}", "Open web UI". Back in v2 the chip and the Advanced line disappear.

Rules for every state: status lines `role="status"`, errors `role="alert"`, buttons at least 44 px, no text below 12 px, steps are text and shape not colour only, no horizontal scroll at 320 px. All new strings on the update page are English literals, no `data-i18n`, no keys.

## 4. Settings row "Show beta releases" (I)

- Placement and key (decided via the coordinator): the existing `updatecheckbeta` row in Settings > Behavior, right under "Check GitHub for new versions". Only the label and help text change. This row lives in the normal settings UI and follows the normal i18n rules (en, nl, de, el).
- Off by default (the existing default of `updatecheckbeta`).
- Label and help (warns plainly, no invented claims):
  EN: Show beta releases / Beta versions are test builds. They can contain bugs that affect your heating control. Turn this on only if you want to help test. A gateway that already runs a beta always sees newer betas and stable releases.
- The last sentence is today's behaviour (`settingsHelp.h:70`, `updPickNewer`). The row sits next to "Check GitHub for new versions"; with that one off, the beta row is shown but has no effect, so the help adds nothing; recommend greying it out (disabled, with the reason "Needs Check GitHub for new versions") rather than hiding it.

## 5. Copy

New keys for the translated v2 surfaces (nl, de, el drafts; Greek for native review). The update page strings are English only today and stay English (decided, section 6b); they need no keys.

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

English-only update page strings (new literals in update.html, no keys, no i18n hook): Install {{ver}} from GitHub; This is a beta. Beta versions are test builds. They can contain bugs that affect your heating control.; I understand and want to install this beta; Install {{ver}}?; Your browser downloads the release from github.com, checks it, then sends it to the gateway.; Downloading: {{done}} of {{total}} MB; Downloading; Cancel the download; Checking the download against the checksum published with the release.; The download does not match its checksum. Nothing was installed and your gateway was not changed. The file may be damaged. Try again. If it fails again, download the release by hand from the release page and choose the file below.; Could not reach github.com. Nothing was installed and your gateway was not changed. Check the internet connection of this computer, or a content blocker, and try again.; Update cancelled. Nothing was installed and your gateway was not changed.; This gateway cannot update itself over WiFi yet. It needs a one-time update over USB first. After that, updates from GitHub work.; The gateway runs {{ver}}.

## 6. Open points for the architect (updated after the decisions)

1. Resolved: files come from GitHub Pages with a sha256 manifest. Browser fetch from release URLs fails with CORS (research section 2, real Chrome 158). The Pages layout (manifest path, how many versions kept) is the architect's.
2. Integrity: the manifest sha256, optionally also the API `digest`; two sources that must agree is my recommendation (architect decides whether the API answer is mandatory). JS SHA-256, hand-written (research section 3b).
3. Beta setting: reuse `updatecheckbeta` (decided via the coordinator).
4. Resolved: /update stays English only (6b).
5. Settings backup: designed as a default-on step with a plain password warning; whether it is default on and what the file is called is Robert's, one question, not asked by me.
6. Downgrade: the picker offers only newer versions (as `updPickNewer` does); what the page does with a manually chosen older file (block, warn, allow) is a decision for Robert, not asked by me.
7. USB instructions link: which docs page is the target (G).
8. If the page is reached through a reverse proxy or by hostname, the existing refusals apply to the GitHub source too (kept).

## 6b. Decided: the /update page stays English only

Robert (interactive, 2026-12-03 23:57, via the coordinator), verbatim: "De update pagina blijft altijd alleen engels." Consequence: no pack loader on /update, no i18n keys for the update page strings, the one-click strings on that page are English literals. The v2 surfaces (chip, popover, Advanced line, the Show beta releases setting) are translated as usual. Mitigation for the remaining risk (a non-English user misreading a failure text): every failure text starts with whether anything was installed.

## 7. Evidence and not verified

Read at origin/dev (23:2x laptop clock): v2.js, v2.html, settingsHelp.h, restAPI.ino, OTGW-ModUpdateServer-esp32.h, webui/update.html. Mockup rendered in headless Chrome at three widths (iframe widths for the phone sheets). Not verified: the real download path (CORS, redirect), any checksum source, the real update page in a browser, Greek and German by native readers, screen reader behaviour, real phone.
