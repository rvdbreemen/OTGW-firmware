---
id: TASK-2980
title: >-
  2.0.0 flash trim before 29 Nov: measure the stable image, DER roots, debug
  port as its own feature, compile-time debug level (linked to the temporary
  99.5 % size gate)
status: To Do
assignee:
  - '@otgw-poc-dev'
  - '@otgw-dev'
created_date: '2026-11-20T17:04:00Z'
updated_date: '2026-11-21T17:58:00Z'
labels:
  - build
  - flash-size
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1112000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-11-20 (DM 'A1', relayed by the coordinator): the TASK-1993 size gate is temporarily raised to 99.5 % until 2026-11-29, so remote telemetry (recorder + TLS, about 113 KB; lane 1a0ea63 at 2,266,576 B = 98.8 %) can enter 2.0.0; this task brings the image back under 98 % (2,247,884 B) by the end date. Needed: about 18.7 KB below the lane figure, minus what the diagRec removal (ADR-268, about 4-9 KB, otgw-poc-dev) frees. Items, each measured before/after on the same commit base: (1) measure the stable image (_VERSION_PRERELEASE off drops prerelease-only code; guess 1-5 KB); (2) the 4 PEM roots (about 5.9 KB text) as DER (about 1.6 KB; estimate from otgw-poc-dev); (3) the debug port as its own feature that a release build can leave out (scope to define in the plan); (4) a compile-time debug level for our telnet/debug literals (part of about 134 KB of our string pool; measure the debug share first). The other levers stay in TASK-2981 (2.1.0). Builds only through build.bat / ./build.sh.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Stable-image size measured and recorded (githash, .ino.bin bytes, TASK-1993 build-log percentage), difference against the prerelease build of the same commit stated
- [ ] #2 DER roots, debug-port feature and compile-time debug level each landed or explicitly dropped, with before/after .ino.bin bytes per item and run_tests + evaluate --quick green
- [ ] #3 By 2026-11-29 the esp32-combo image with remote telemetry is at or below 98 % of app0 (2,247,884 B), and build.py's temporary 99.5 % gate is returned to 98 %
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-dev input (2026-11-20, relayed by otgw-poc-dev): the BOL+printf merge per debug call site is already on the telemetry lane (-5.5 KB measured), and the debug gate stays inline, so the compile-time debug level item has less left than first estimated; measure before choosing it. The build.py comment for the temporary 99.5 % gate references this task; the gate change itself is TASK-2983.

2026-11-21 otgw-poc-dev, DER roots (lane-5e-trim, from lane-5e-adr a20fd83ed, NOT on the .63 bench lane): RemoteTelemetryRoots.h now holds GTS Root R1, GTS Root R4, ISRG Root X1, ISRG Root X2 as DER byte arrays (3,830 B instead of 5,405 B of PEM text, expected flash saving ~1.6 KB, to be measured). esp-tls's cacert_buf takes one DER certificate only, so RemoteTelemetryDevice.h now passes cfg.crt_bundle_attach = remoteTelemetryAttachRoots: parses the four with mbedtls_x509_crt_parse_der once into a static chain (TLS allocator, PSRAM), sets MBEDTLS_SSL_VERIFY_REQUIRED + mbedtls_ssl_conf_ca_chain; no root parsed = ESP_FAIL. CONFIG_MBEDTLS_CERTIFICATE_BUNDLE is 1 in the esp32s3 libs, crt_bundle_attach is in esp_tls_cfg_t. tests/test_remote_telemetry_roots_der.py (SHA-256 of each array = the fingerprint in RemoteTelemetryDevice.h, DER well-formed, attach path with VERIFY_REQUIRED): old code FAILED (failures=4), change Ran 4 OK; remote telemetry tests 19 passed, 0 failed, 1 skipped. Also fixed the stale file header (opt-in is NVS, built in esp32-combo, blocked = backoff with capture on). OPEN: build for the byte count (heavy slot), bench on .63: (1) upload still works (TLS handshake to the collection point), (2) negative: an override host with a certificate outside these roots must be refused (proves verification is on, not only the chain loaded). Assumption to verify on the bench: esp-tls calls crt_bundle_attach when cacert_buf is not set (from reading the IDF API, not its source here).

2026-11-21 DER roots measured (AC2 item 1), nm -S on firmware ELFs: beta.408+810fac8 (PEM) REMOTE_TELEMETRY_ROOTS 5,406 B; beta.413+c106c63 (DER) REMOTE_TELEMETRY_ROOT0..3 = 1,371+525+1,391+543 = 3,830 B + REMOTE_TELEMETRY_ROOTS_DER 32 B + remoteTelemetryAttachRoots 97 B = 3,959 B -> net flash -1,447 B (estimate was ~1.6 KB). mbedTLS PEM/base64 code (mbedtls_pem_read_buffer 748, mbedtls_base64_decode 306, pem_aes_decrypt 310, mbedtls_x509_crt_parse 232) stays linked in both (other users), so no extra code saving. RAM: +408 B static internal RAM (remoteTelemetryCaChain in .bss); the parsed certificates go through the TLS allocator (PSRAM). Whole image c106c63: 2,261,248 B = 98.6 % (includes 45 newer dev commits, so not a clean before/after). Bench on .63 (handshake works, refused outside the roots, heap before/after) pending with otgw-bench-tester.

POINT OF CONCERN (coordinator 2026-11-21, for Robert): the esp32-combo app partition is 98.6 % full with remote telemetry (beta.413+c106c63: 2,261,248 of 2,293,760 B, 32,512 B free; below the temporary 99.5 % gate of TASK-2983, above the 98 % it returns to on 2026-11-30). Not a blocker, but every further 2.0.0 feature competes for these 32 KB, and TASK-2980 must bring the image to <= 98 % (2,247,884 B, i.e. ~13.4 KB more off) before 2026-11-29; DER roots gave -1.4 KB.

2026-11-21 trim TLS bench .63 (otgw-bench-tester, beta.413+c106c63, OTGW-field-data/bench-63/2026-11-21_trim-c106c63): upload via the DER bundle HTTP 200, 47 uploads in 10 min, failed 0; NEGATIVE host www.digicert.com (chain DigiCert Global Root G2) refused, no upload, but the log said only 'connect failed', which cannot tell a certificate rejection from TCP. Fix (lane-5e-trim): the connect failure line now carries the esp-tls/mbedTLS code and the certificate verify flags, read with esp_tls_get_error_handle + esp_tls_get_and_clear_last_error before the destroy, and names MBEDTLS_X509_BADCERT_NOT_TRUSTED (0x08). tests/test_remote_telemetry_roots_der.py test_e: old code FAILED, change OK; remote telemetry tests 16 passed. Needs a rebuild + a short negative re-bench to show flags 0x8. Heap: max free block 18,420 B on c106c63 vs 24,564 B on 810fac8, already before opt-in ON (so not TLS); attribution to the 45 newer dev commits vs this lane is open (needs a dev-image baseline).

2026-11-21 re-bench .63 beta.416+4bc2262 (otgw-bench-tester, OTGW-field-data/bench-63/2026-11-21_trim-4bc2262): idle max block 23,540 B with opt-in OFF (c106c63: 18,420; dev d61678e/810fac8: 24,564; ea0f5ea: 26,612), so removing the 408 B static chain recovered ~5 KB of max block: hypothesis H1 (the static chain shrank the max block) CONFIRMED for most of the gap; ~1-3 KB below dev remains, transient dips to 14,836 B, open. Opt-in ON: HTTP 200, failed 0. NEGATIVE (www.digicert.com): refused with mbedTLS 0x2700 = MBEDTLS_ERR_X509_CERT_VERIFY_FAILED, i.e. the certificate verification rejected the server (proof that verification is on); the log printed it as -0xffffd900 (esp-tls hands the code over positive) and 'cert flags 0x0' (esp-tls reports no flags on the crt_bundle_attach path). Fix: absolute code in the log, and a verify callback (mbedtls_ssl_conf_verify) that collects the flags without touching the verdict. test_e: old FAILED, new OK; telemetry tests 16/0.

2026-11-21 trim plan, measured on f1f9bf5 (beta.419, app 2,263,104 B, 98.7 %; the 98 % gate is 2,247,884 B, so 15,220 B must go). Method: xtensa-esp32s3-elf-nm -S --size-sort on .pio/build/esp32-combo/firmware.elf (14,805 text/data symbols). Totals: remote telemetry own code (remoteTelemetry*, rtel::, RecRing) 28,561 B; mbedTLS 80,420 B (precompiled Arduino lib, no custom_sdkconfig in platformio.ini today).

Candidates A (code only, no build change): A1 update.html (UpdateServerIndex 16,132 B gzipped): its 43,571 B JS is not minified; rjsmin gives gzip 13,447 -> 10,949 B = -2.5 KB measured (+ CSS ~0.3 KB estimate). A2 FAVICON_ICO 3,627 B: a smaller icon (one 32x32 PNG in the .ico) is an estimate of -2.5 KB, not measured. A3 telemetry PoC leftovers (rtel::parseRemote 883 B, mode/flags policy paths, the slot-0 single-slot paths): estimate -2 to -4 KB, to be measured per removal. Sum A: ~7 to 9 KB, so A alone does NOT reach 15.2 KB.

Candidates B (mbedTLS config, needs custom_sdkconfig = hybrid compile of the IDF libs, a build-tooling change and an ADR): linked code of features the client never uses, measured symbol sums: TLS server handshake/parse 5,958 B; Camellia 2,556 B; ARIA 1,687 B; CCM 1,326 B; PKCS5/PKCS12 2,295 B; sum 13,822 B. Real saving after a rebuild is an estimate (some code stays referenced). Risk: the hybrid compile path (pioarduino) copies the libs only after a successful link and was unreliable on the tlsdyn PoC (memory: tlsdyn libs survive a stop); a different libmbedtls in every build. Not measured: HTTPClient total 23.9 KB is pre-existing (weather, webhook), not telemetry.

Assessment: 15 KB by Monday is realistic only with B (or A + part of B). Recommendation: A1 now-ish (cheap, measured), and put B to Robert as a decision: B = adopt custom_sdkconfig for esp32-combo (ADR, longer first build, ~14 KB) versus keeping the temporary 99.5 % limit past 29 Nov. Nothing implemented yet (coordinator: plan first, soak image first).

2026-11-21 A1 implemented on lane-5e-trim: scripts/webui_pages.py minify_inline() runs rjsmin/rcssmin (already pinned in requirements-build.txt, TASK-1224) over the inline <script>/<style> bodies of the PROGMEM update pages before gzip, outside HTML comments (the first version also matched '<script>' mentioned in a comment; caught by the new test). Measured: UpdateServerIndex 16,132 -> 13,543 B, UpdateServerSuccess 1,332 -> 1,160 B: -2,761 B flash. tests/test_webui_pages.py TestUpdatePagesMinified: every minified script of the real pages passes node --check, pages shrink, external script tags untouched; errors on the old code (no minify_inline). Real-device check needed: OTA upload through the minified update page (bench).

2026-11-21: deferred to 2026-11-25 (token budget, Robert via coordinator). Commits stay as they are, no builds, no new work until then. The .63 25 h soak of 464a188 runs unattended; 09 reads only the end result.

2026-11-21 Robert (interactive): flash trim via option B = mbedTLS trim through custom_sdkconfig (TLS server, Camellia, ARIA, CCM, PKCS5/12; ~13.8 KB measured code), after the soak, as its own change with an ADR; not an extension of the 99.5 % limit. Resume 2026-11-25.
<!-- SECTION:NOTES:END -->
