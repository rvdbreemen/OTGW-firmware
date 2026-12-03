# One-click update from GitHub: reuse research (ESP Web Tools, esptool-js) and test plan

Author: otgw-ux-designer, 2026-12-03 (laptop clock 23:5x). Status: DRAFT for the architect (ADR-321 decisions stay with the architect). Companion of `oneclick-update-ux-draft.md`. Order from Robert via the coordinator: priority one is one-click upgrade from GitHub plus a "Show beta releases" setting; manual binary upload stays untouched; look at ESP Web Tools for ideas to improve the existing OTA method.

## 1. Answer first

Decided by Robert (DM "A", msg 1578183021792591953, via the coordinator, 2026-12-03 23:58): the release app image, the web files and a sha256 manifest are published to the GitHub Pages site of the repo; the browser fetches them there, verifies the sha256, and feeds the existing `/update` flow. Manual upload stays unchanged. Also decided (Robert, 23:57, verbatim): "De update pagina blijft altijd alleen engels."

1. **Why Pages:** a page cannot fetch a release file from GitHub release URLs. Confirmed in a real browser (section 2): `github.com/.../releases/download/...` and the API asset endpoint both fail with a CORS error after the redirect to `release-assets.githubusercontent.com`. `*.github.io`, `raw.githubusercontent.com`, the release list and release-by-tag answer with `Access-Control-Allow-Origin: *`.
2. **No `crypto.subtle` on the gateway page:** the page is plain `http://`, an insecure context; confirmed in Chrome 158 (section 3b). The sha256 check therefore needs JavaScript SHA-256. Recommendation: a short hand-written one (about 2.4 KB source, 1.2 KB gzipped, tested against NIST vectors and node `crypto`), not a library (section 3b).
3. **ESP Web Tools and esptool-js do not give us a WiFi one-click.** They flash over USB (Web Serial). Ideas taken: the manifest shape (with sha256 instead of md5) and, separately, an install page on GitHub Pages for the one-time USB migration (section 5).
4. **Manual upload is not touched:** a golden test pins today's endpoint contract and chooser texts first (M1 to M4 in section 7), red on a mutant, green on today's code, before any new code lands.
5. **The /update page stays English only** (Robert, quoted above): the new strings on that page are English, with no i18n keys and no pack loader. The settings toggle "Show beta releases" lives in the normal settings UI and follows the normal i18n rules.

## 2. Evidence: what a browser can fetch from GitHub (run 2026-12-03 23:4x)

Method: the Chrome extension is not connected in this session, so I used a real headless Google Chrome 158.0.8127.108 (own profile), loading a page from `http://127.0.0.1:8777` (an http origin like the gateway page) that calls `fetch()` with `credentials: 'omit'`, `referrerPolicy: 'no-referrer'`, `cache: 'no-store'`, as `updCheck` does (v2.js:9378). Release used: `v2.0.0-beta.522` (assets listed by the GitHub API). Raw output kept in my scratchpad; headers from `curl -I` with an `Origin: http://192.0.2.20` header.

| URL | Result in Chrome | Header evidence (curl) |
|---|---|---|
| `https://api.github.com/repos/rvdbreemen/OTGW-firmware/releases?per_page=1` | 200, type `cors`, 138 600 bytes | (same as ADR-262 check, v2.js:9239) |
| `.../releases/tags/v2.0.0-beta.522` | 200, `cors` | n/a |
| `https://raw.githubusercontent.com/rvdbreemen/OTGW-firmware/dev/README.md` | 200, `cors`, 30 202 bytes | `Access-Control-Allow-Origin: *` (favicon.ico checked by curl) |
| asset `browser_download_url` (SHA256SUMS) | **TypeError: Failed to fetch** | `github.com` answers 302 with no ACAO; final host `release-assets.githubusercontent.com` answers 200 with **no** ACAO |
| same, the `.ino.bin` with `Range: bytes=0-0` | **Failed to fetch** | same |
| asset `url` (API, `Accept: application/octet-stream`), SHA256SUMS and `.ino.bin` | **Failed to fetch** | the API answers 302 **with** `Access-Control-Allow-Origin: *`, but its redirect target is the same `release-assets` host without ACAO, so the browser blocks the read |
| `https://esphome.github.io/esp-web-tools/manifest.schema.json` (a GitHub Pages site) | not run in Chrome | `Access-Control-Allow-Origin: *`, 200 |

Reading: the architect's finding is right and now confirmed in a browser for four of the asset URL forms. The failure is the host that serves the bytes, not our code. `github.io` and `raw.githubusercontent.com` were checked by header (and `raw` by one real fetch); a real-browser fetch of a binary from each is still to do (test C1 below).

What the CORS-readable API does give us, for free, per asset: `size` and `digest` (`sha256:<hex>`, seen for every asset of the last six releases). The release also carries a `SHA256SUMS` asset (lines `<sha256> *<file>`, seen for beta.522; not CORS-readable, so the API `digest` is the browser-side source).

## 3. ESP Web Tools and esptool-js: primary sources

All facts below were read from the upstream repositories on 2026-12-03 (GitHub API and raw files). Not measured: bundle size of ESP Web Tools (the CDN lookup I tried returned nothing), real-device behaviour with our boards.

| | ESP Web Tools | esptool-js |
|---|---|---|
| What it is | `<esp-web-install-button>` web component: flash an ESP over USB from a browser page, auto-detects chip, reads a `manifest.json` | JavaScript port of esptool, Web Serial based; ESP Web Tools depends on it |
| Repo, licence | `esphome/esp-web-tools`, Apache-2.0 (GitHub API, LICENSE file) | `espressif/esptool-js`, Apache-2.0 |
| Latest release / activity | 10.5.2 (2026-11-12), `package.json` on main says 10.5.3; last push 2026-12-03; 58 open issues; not archived | v0.7.1 (2026-11-02); last push 2026-11-23; 37 open issues; not archived |
| Dependencies (from `package.json`) | `esptool-js ^0.7.0`, `@improv-wifi/serial-sdk 3.0.1`, `lit ^3`, `@material/web ^2.5` | `pako`, flasher stubs (inline in the bundle, README) |
| Browser support | Chrome and Edge desktop (Web Serial); esptool-js README: Chrome and Edge 89 or later, Chrome on Android 61 or later via WebUSB; Firefox and Safari have no Web Serial (from MDN compatibility tables, not re-fetched) | same |
| Where it must run | A page served from a secure context (HTTPS or localhost) for Web Serial: **my belief, not verified in this session**. Our gateway page is plain HTTP (ADR-003), so it cannot host this regardless. | same |
| Manifest | `name`, `version`, `builds[]` with `chipFamily`, optional `serialType` (`cdc` or `uart`, relevant to the ESP32-S3 USB port), `parts[]` with `path` and `offset`; `new_install_prompt_erase`; optional `ota` per build with `path` and **`md5`** (read by device firmware, ignored by the tool); `summary`, `release_url`. JSON Schema published | n/a |
| What it does for the user | Connect, pick port, optional erase, progress, then optional Improv Serial Wi-Fi provisioning | library only |

### What fits our constraints

| Constraint | Result |
|---|---|
| No inbound HTTPS or WSS (ADR-218, ADR-003) | OK: the install page is a separate static site (GitHub Pages), not served by the gateway. It could not be served by the gateway anyway (secure context). |
| Gateway outbound TLS only with PSRAM (ADR-218) | Not used by this path. Only option B (gateway downloads) would need it. |
| Browser-side GitHub check, gateway makes no outbound request (ADR-262) | Kept by options A and E. Option B contradicts the "no outbound request" sentence and needs an ADR-262 amendment. |
| Admin auth and CSRF (ADR-056) | The flash POSTs must come from the gateway's own page (same origin, with the browser's Basic Auth prompt, as today). A page on `github.io` cannot and must not POST to the gateway. So the WiFi one-click lives in the gateway's `/update` page; the GitHub Pages page is for USB only. |
| Safeboot updater is a second app (ADR-191) | The new page logic must work against both the main firmware `/update` and the safeboot `/update` exactly like today's page (update.html:948 `POST safeboot`). Nothing new is asked of the updater in options A and E. |

## 3b. SHA-256 in the browser (no `crypto.subtle` on `http://`)

Evidence: headless Chrome 158 loaded a page from `http://192.168.88.32:8778` (the laptop's LAN address, like a gateway): `window.isSecureContext` is `false` and `typeof crypto.subtle` is `undefined`. On `http://127.0.0.1` it exists (localhost counts as secure), so a test on localhost alone would hide the problem: the browser tests must run the page from a non-localhost http origin or force `crypto.subtle` to `undefined`.

Candidates (npm registry, read 2026-12-03):

| Candidate | Version, licence, last publish | Size | Fit |
|---|---|---|---|
| `@noble/hashes` | 2.4.0, MIT, 2026-08-27, no dependencies | 691 646 bytes unpacked (modular ESM) | audited, maintained; far more than we need, needs a bundling step the page does not have |
| `js-sha256` | 1.1.0, MIT, 2026-11-18, no dependencies | `build/sha256.min.js` 8 388 bytes, 3 352 gzipped (measured) | small and maintained, but includes SHA-224, HMAC and more; still 3x the hand-written size |
| `hash-wasm` | 4.13.0, MIT, 2026-11-07 | 1 802 642 bytes unpacked (WASM) | fast, but WASM and size are wrong for a page that lives in a 640K LittleFS |
| `sha256-uint8array` | 0.12.2, MIT, 2026-11-11 | 56 568 unpacked | small API, not measured further |
| Hand-written, streaming | FIPS 180-4, about 45 lines | 2 391 bytes, 1 174 gzipped (measured, unminified) | **chosen**: trivial algorithm, fixed spec, no dependency |

Decision (mine, per "build vs adopt" rule: trivial code needs no library when a fixed spec and a vector test exist): hand-written streaming SHA-256 inside `update.html`. Evidence from my draft implementation run in Node: NIST vectors (empty, "abc", the 448-bit message, one million "a") all match; every length 0 to 300 bytes matches `crypto.createHash`; a 2 279 776-byte random buffer (the size of the beta.522 app image) hashed in random chunk sizes from 1 to 70 000 bytes matches; single pass 64 ms in Node (browser speed not measured on a phone). The builder writes the production version; the test vectors above are the acceptance test and are part of N2/N3. Risk: a subtle bug gives a false mismatch (safe: the update refuses) or, worse, a false match; the vector and cross-check tests are there for the second case, and the API digest is a second independent source.

## 4. The decided path in detail

Options considered by the architect and me (gateway downloads itself over TLS, third-party proxy, extension, copy on a CORS-readable host): Robert chose the copy on GitHub Pages. What that means for the page:

| Step | What happens | Where it fails | What the user sees |
|---|---|---|---|
| Check | Existing ADR-262 check (release list from the API, cached 6 h) tells a newer version exists | no network, rate limit | nothing, as today |
| Manifest | The page fetches `manifest.json` from the Pages site for that version | 404 or network or invalid JSON | state "Manifest missing": fall back to opening the release page (the manual path), no error wall |
| Files | The page fetches the app image and the web files named in the manifest | network drop, size differs from the manifest | state "Download failed", nothing sent to the gateway |
| Verify | JS SHA-256 of each file against the manifest sha256, and the sha256 against the release API `digest` when the API answered | mismatch | state "Checksum does not match", **zero requests to the gateway** |
| Install | The existing flow: `POST safeboot`, `POST update`, `POST update?cmd=100&size=...` | existing failure texts | existing stepper |

Manifest proposal (architect owns the final shape; idea from ESP Web Tools, sha256 instead of md5):
`{ "version": "2.0.0-beta.530", "channel": "beta", "release_url": "...", "layout": "safeboot3", "files": { "app": {"path": "...ino.bin", "size": 2279776, "sha256": "..."}, "web": {"path": "...littlefs.bin", "size": 655360, "sha256": "..."} } }`.
Two integrity sources agree or the update does not start: the manifest (on Pages) and the API `digest` (on api.github.com). Two hosts that both have to be wrong at once is a real, cheap gain; whether Robert wants that strictness is the architect's call.

Publish side (for the builder, not designed here): the release script writes the manifest after the files exist, from the real file hashes; keeps only the latest N versions on the Pages branch; a script test checks that manifest hashes equal the hashes of the files (N10).

## 5. What we adopt, what we build

| Item | Adopt, base on, or build | Why |
|---|---|---|
| ESP Web Tools install button for the one-time USB migration (ADR-298/316) on a GitHub Pages page, manifest pointing at the published `merged-full.bin` (4 128 768 bytes in beta.522) | **Adopt** (Apache-2.0, maintained, no firmware cost) | Replaces `flash_otgw` for Chrome and Edge users. Caveat to check before building: a merged image resets settings (the host script `--migrate` keeps them), so the page must say so and the existing settings-backup step stays |
| Manifest idea (name, version, per-build file, checksum, summary, release_url) | **Base on** it: our own `manifest.json`, with `sha256` instead of `md5` | MD5 is not an integrity check we want to add in 2026; the schema idea is reusable, the field names stay ours |
| Stepper, progress, retry, recovery texts of the update page | **Keep what exists** (update.html:111-115, :372-526) | Already richer than ESP Web Tools; only new steps "Download" and "Check" are added |
| Improv Serial Wi-Fi provisioning | **Not now** | Needs serial firmware support we do not have; we have the config portal |
| esptool-js directly in our page | **Not adopted** | USB only and needs a secure context; ESP Web Tools already wraps it |
| The SHA-256 (hand-written, section 3b), the selection, the manifest and digest check, the downgrade rule, the settings backup step, the English page strings | **Build** | Project-specific glue: a few dozen lines on top of what the page already does |

## 6. Test plan (red first, then green)

Rule from CLAUDE.md applies: each new check shows red on the defect it targets, then green. Tests that re-implement the code under test prove nothing, so every web test below drives the real `update.html` and `v2.js` code in the existing headless harness (one file per `node --test`, Chrome count before and after).

### 6.1 Manual upload unchanged (written and run FIRST, on today's code)

| # | Check | Red on | Green |
|---|---|---|---|
| M1 | Endpoint contract golden: the requests the page makes for the manual path (`POST safeboot`, `POST update` with the firmware form field, `POST update?cmd=100&size=<n>` with the filesystem, the order, the form field names, headers) extracted from `update.html` against a fake device and compared with a golden file taken from origin/dev | a mutant that renames the field, drops `size=` or swaps the order | today's code |
| M2 | Chooser texts and refusals: the zip and two-file chooser produce the same refusal texts (update.html:161-321) for a bad zip, Zip64, wrong pair, other board, other layout | a mutant that changes one refusal | today's code |
| M3 | `scripts/ota_flash.py` and `curl` path: existing `tests/test_ota_flash.py` (FakeDevice, safeboot-only device, dropped response), `tests/test_firmware_ota_path.py`, `tests/test_fs_ota_refusal_before_unmount.py`, `tests/test_fs_update_keep.py`, `tests/test_flash_otgw_sh_update.py` stay green unchanged. No edits to these files in the feature commit (a test that checks the diff touches none of them) | n/a (guard) | all green before and after |
| M4 | Admin auth and CSRF: a write to `/update` and `/safeboot` without credentials, or with a foreign Origin, is refused exactly as today (host test against the real handler logic where it can be compiled, else the bench) | a mutant that skips the check | today's code |

### 6.2 New path

| # | Check | Red on | Green |
|---|---|---|---|
| N1 | Release pick: from a mocked API list (stable, beta, draft, other major) the page offers the right release; with Show beta releases off a beta build of the same major is never offered to a stable gateway; with it on it is; a beta gateway sees newer betas and stables (today's `updPickNewer` rule) | code before the setting rename | new code |
| N2 | SHA-256 correctness: NIST vectors, lengths 0 to 300, a 2.2 MB buffer in random chunks, all equal to a reference (Python `hashlib` in the test); run with `crypto.subtle` forced to `undefined` and from a non-localhost http origin | a mutant with a wrong rotation constant or padding | new code |
| N2b | Integrity, success: files whose sha256 equals the manifest and the API `digest` proceed to the first gateway request | n/a | new code |
| N3 | Integrity, failure: one flipped byte, a missing `digest`, a size that differs from the API `size`: **no request reaches the gateway** (the fake device counts requests: zero) and the failed state F1 is shown | a mutant that skips the compare (it sends the POST) | new code |
| N4 | Downgrade rule: a lower version is never offered by the picker; a manually chosen older file shows a clear warning (rule to be decided: block, warn, or allow) | no rule today | new code, rule per the architect |
| N5 | Settings backup: `/settings.ini` is fetched once before the first write; a failed fetch stops or warns per decision; the kept-files list text matches `docs` and the firmware's kept set (`tests/test_fs_update_keep.py` constants) | no backup step today | new code |
| N6 | Needs-USB: with `partition_layout` different from `partition_layout_expected`, no install button, the notice G is shown, the manual forms stay (update.html:660-680 logic reused) | a mutant that enables the button | new code |
| N7 | No outbound request from the gateway page except the named hosts: the test asserts every non-same-origin request goes to `api.github.com` and the chosen CORS-readable host, with `credentials: 'omit'` and `referrerPolicy: 'no-referrer'` (ADR-262 rule) | a mutant that adds another host | new code |
| N8 | Failure states: network down (F2), checksum mismatch (F1), user cancel during download (F3) leave the gateway untouched; a failure after "Install the firmware" starts uses the existing recovery texts | n/a | new code |
| N9 | i18n: the `/update` page is English only (Robert, 23:57): the test asserts the page has no `data-i18n` attributes and no pack loader call; the v2 surfaces (chip, popover, Advanced line, settings row `Show beta releases`) have keys in en, nl, de, el with identical placeholders and pass the existing no-hardcoded-text test; labels fit at 320 px without horizontal scroll | a key missing in one pack, or an i18n hook added to the page | new code |
| N11 | Manifest missing or invalid (404, bad JSON, missing field, wrong layout word): the page shows the fallback state (open the release page), makes **no** request to the gateway and leaves the manual chooser usable | a mutant that throws an error wall or proceeds | new code |
| N12 | Two-source check: manifest sha256 and API `digest` disagree: refuse before any gateway request; API unreachable: proceed on the manifest alone only if the architect allows it (decision) | a mutant that ignores the API value | new code |
| N10 | Release pipeline: the publish script writes `manifest.json` whose sha256 values equal the sha256 of the files and the API digests after upload (a script test with fixtures; red when one hash is wrong) | no script | new script |

### 6.3 Reality checks (not unit tests)

| # | Check | Who | Evidence |
|---|---|---|---|
| C1 | Real-browser CORS smoke test: a headless Chrome (own profile, page served from a non-localhost http origin) fetches `manifest.json`, the app image and the web files from the Pages site, with `credentials: 'omit'`, and gets 200 with the sizes and sha256 the manifest states. Red today (the Pages copy does not exist yet, and the `github.com` URLs fail, section 2); green after the first publish. Re-run after every publish-script change and once per release before the beta is announced | designer or bench-tester | the section 2 script with new rows, output in the build ledger |
| B1 | Bench: the new path updates `.63` (Classic S3) and `.76` (OTGW32) from a published test release; unit reports the githash; settings survive (`ota_flash.py` exit 0 semantics: settings unchanged); the same units are updated once by the manual path afterwards | otgw-bench-tester only (flashing rule) | build ledger line |
| B2 | Phone check at 320, 375 and 414 px of the source card, confirm dialog and the failure states with real data | bench-tester | screenshots, synthetic data |

## 7. Open points

1. Pages layout (architect): path of the manifest, how many releases are kept, whether the API `digest` is a mandatory second source.
2. Does safeboot's `/update` accept the same request when the page has fetched the files itself (it does for the manual path today, so yes in principle; N-tests cover it on the bench).
3. Downgrade rule and the settings-backup decision: Robert's, one question each, not asked by me. English-only `/update` is decided (section 1).
4. Greek and German strings need a native read.

## 8. Evidence and not verified

Verified: GitHub API facts (versions, licences, dates, digests), the browser fetch results in section 2 (real Chrome 158, http origin), ACAO headers by `curl`, `crypto.subtle` absent on a LAN http origin (section 3b), the hand-written SHA-256 against NIST vectors and node `crypto` (section 3b). Not verified: a real-browser fetch from `github.io` or `raw` of a binary (C1), ESP Web Tools bundle size, the claim that Web Serial needs a secure context, SHA-256 speed in a browser on a phone, safeboot TLS capability, any real device, any native language review, the Chrome extension (not connected, so no tabs of the user's Chrome were touched).
