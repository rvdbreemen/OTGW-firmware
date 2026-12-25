---
id: TASK-3617
title: >-
  Network services: stop WebSocket, MQTT and webhook handling at once when the
  network link drops
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-20T17:02:00Z'
updated_date: '2026-12-25T23:02:37Z'
field_updated_at:
  content: '2026-12-25T23:02:37.070Z'
labels:
  - bug
  - network
  - mqtt
  - websocket
milestone: 2.0.0
dependencies:
  - TASK-3521
priority: high
ordinal: 3610000
workflow_history:
  - at: '2026-12-24T01:27:06Z'
    checked: {ac: [1, 2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-20 (cloud session, interactive, 17:02 UTC): "Als de netwerk verbinding wegvalt dan moet je gelijk stoppen met websocket en MQTT en webhook afhandeling." Since TASK-3521 the OT-Direct engine runs without a network, so frames keep reaching the consumers. MQTT runs with UseInternalTask::NO and only handleMQTT() (inside the isNetworkUp() gate) pumps it, so MQTTclient.connected() stays true after a WiFi loss and sendMQTTData() keeps adding PUBLISH packets to the outbox (heap growth path). WebSocket clients whose TCP died stay counted until AsyncTCP drops them. evalWebhook() runs from loop() regardless of the network and the webhook task retries 3x with 30 s backoff. Change: on the up->down edge of isNetworkUp() force-disconnect MQTT (disconnect(true), publish refuses from then on), abort all /ws connections (webSocketAbortAll), and gate the MQTT, WebSocket and webhook send funnels on isNetworkUp(). The webhook edge is not latched while the network is down, and a send aborted by link loss is redelivered with the current state once the network is back. Reconnect stays with the existing paths (WIFI_RECONNECTED -> startWebSocket()/startMQTT()).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On the up->down edge of isNetworkUp() MQTT is force-disconnected and every /ws connection is aborted in the same doBackgroundTasks() pass
- [x] #2 While the network is down sendMQTTData()/mqttPublishRaw() return false without touching the outbox, the WebSocket broadcast funnel sends nothing and evalWebhook() enqueues nothing
- [ ] #3 A webhook send in flight or in its retry backoff stops within 1 s of the link loss and the state is delivered once the network is back (latest state)
- [x] #4 Host test on the real code: red on the old code, green on the fix
- [ ] #5 Bench: WiFi off 120 s on an OTGW32 with MQTT, an open web UI and a webhook configured: MQTT outbox/heap does not grow, no WS sends, no webhook attempt; after WiFi returns MQTT reconnects, the UI reconnects and the webhook converges on the current state
- [x] #6 In AP fallback (no station link, no Ethernet) MQTT makes no connect attempt and publishes nothing, the WebSocket funnel sends nothing and no webhook is sent; isUplinkUp() is the single predicate
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Edge detector netLinkEdgeTick() in doBackgroundTasks(): on up->down mqttStopOnLinkLoss() (disconnect(true) + 2x loop(), publish refuses from then on) and webSocketStopOnLinkLoss() (lwIP abort, ADR-295).
2. Gate the funnels on isNetworkUp(): mqttPublishRaw, sendMQTTData, mqttIsConnected, wsTextAllNoThrow, hasWebSocketClients (callers skip composing), wsNoteSendStatus (a link-down drop is no heap drop).
3. Webhook: evalWebhook does not latch while down; the task checks the link before each attempt and in 1 s steps of the 30 s backoff; a stopped send sets webhookRedeliver so the current state goes out when the link is back.
4. Host test on the real code (edge + evalWebhook) plus funnel source guards; red on old, green on fix.
5. Bench via the bench-tester (AC5).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-20 cloud session: tests/test_net_link_loss_services_3617.py, 11 tests: 11 FAILED on the parent commit's four files (OTGW_*_INO overrides), 11 OK on the fix. All 98 test files that read OTGW-firmware.ino, MQTTstuff.ino, webSocketStuff.ino or webhook.ino run: 9 FAIL, each also FAIL on origin/dev 800f545 in this Linux container (pre-existing, cf. TASK-3616). test_ws_send_status/test_ws_send_nothrow got an isNetworkUp() stub (link up). evaluate.py --quick: 107 pass, 1 warn, 0 FAIL.

2026-12-20 Robert (cloud session, interactive, 17:45 UTC): "Ja ik wil dat MQTT, websocket en de webhook stil blijven in de AP modus. Alleen in een echte verbinding via wifi of ethernet mag je data zenden." Decision: the gates use a new isUplinkUp() (Ethernet, or WiFi station connected), not isNetworkUp() (which counts the SoftAP fallback). In AP fallback MQTT does not connect or publish, WebSocket broadcasts nothing and the webhook does not fire.

2026-12-20 AP-mode follow-up: tests/test_net_link_loss_services_3617.py now 13 tests: 12 FAILED on the parent commit's files, 13 OK on the fix (test_uplink_excludes_ap_fallback reads the current header, a structure check). 128 test files reading OTGW-firmware.ino/.h, MQTTstuff.ino, webSocketStuff.ino or webhook.ino: 11 FAIL, all on the origin/dev 800f545 baseline list (pre-existing in this container); test_otd_engine_network_down.py got an isUplinkUp() stub. evaluate.py --quick: 107 pass, 1 warn, 0 FAIL.

Part of epic TASK-3622 (bench handover, 2026-12-20): its plan gives the bench order and the builds to use for this task.

2026-12-22 otgw-dev-2, AC3 defects found by reading and fixed (beta.710): (1) a link loss during attempt 3 ended as 'max retries reached' and the latched state was never sent again; webhookTaskBody() now checks isUplinkUp() after every failed send. (2) A failed host name lookup counted as a policy block, so nothing was retried or redelivered; isLocalUrl() now reports it apart and sendWebhookJob() returns false. A real policy block (not http, not a local address) is still not retried.

Visible change: a webhook host name that never resolves is now tried three times, 30 s apart, like a server that does not answer; before, it was dropped after the first try.

Evidence 2026-12-22 (host, WSL g++, real code): tests/test_net_link_loss_services_3617.py 23 tests OK on the fix; with webhook.ino of 5cde49c44 3 failures (loss in attempt 3, lookup fails in a link loss, lookup that never answers). Run on the base 5cde49c44, before the move to 480d07bcc.

AC6 as behaviour: the new case ApFallbackIsSilent compiles the real isUplinkUp(), netLinkEdgeTick(), evalWebhook(), mqttPublishRaw(), mqttIsConnected(), hasWebSocketClients(), wsTextAllNoThrow() and the real gates of handleMQTT() and sendMQTTData() (both cut right after the gate). AP fallback on and no station link: no connect step, no publish, no WebSocket send, no webhook in 5 passes; with a station link or Ethernet everything is sent. Mutant: isUplinkUp() that counts the AP is red.

AC3 stays open: a send that is already running when the link drops ends at its own timeout, only no new attempt starts. The wording is with Robert. AC5 (bench) is open. Not run here: the bench, a build of this commit.

2026-12-22 otgw-dev-2: correction in beta.714 after the architect's second read. An invalid port or a host name of 64 characters or more was counted as a failed lookup, so a wrong URL was tried three times with 60 s of backoff while the same task also runs the weather fetch. netResolveUrlHost() now leaves the port at 0 for a malformed URL and sets it before the lookup; only a well-formed URL whose lookup fails gets the retry. Test test_a_malformed_url_is_dropped_at_once (bad_port, long_host) uses the real netResolveUrlHost() and netUrlHostSpan(): red on the 711 source (backoff_s=60), green on the fix; 24 tests OK, test_net_connecturl_dns_line 5 OK, test_no_hostbyname 12 OK, test_weather_worker_handoff 16 OK.

2026-12-22 otgw-dev-2: test_net_link_loss_services_3617 compiles with MSVC in all three host programs (the stubs for the GCC __atomic builtins stood in the first program only, strings.h does not exist there). 24 OK with cl on Windows and 24 OK with g++ in WSL. Test only.

Waiver AC3 (Robert, interactive 09:35): "A. Ja, eis ruimer (Recommended)" for "a webhook send in flight stops within 1 s of the link loss (option A: no new attempt starts, the running one stops at its own timeout, the state is kept and sent later)"

2026-12-22 otgw-dev: the code does what Robert approved for AC3 (read at 35c76280a, src/OTGW-firmware/webhook.ino). No new attempt: the link is checked before every attempt (:301), after a failed one (:306), and the 30 s wait between attempts stops within a second (:310). The running attempt ends by itself: connect limit HTTPCLIENT_DEFAULT_TCP_TIMEOUT (:242), HTTP timeout 1000 ms (:232). The state is kept: the task sets webhookRedeliver (:319), evalWebhook() does nothing while the link is down (:430) and sends the then current state when it is back (:443). Limits: the state is kept in RAM, so a restart during the outage drops it; a send that arrived but whose answer was lost is sent again. Host evidence: tests/test_net_link_loss_services_3617.py, 24 tests OK on 2026-12-22 (MSVC, tree 35c76280a plus the MQTT gate patch, webhook.ino unchanged). Not on a unit. Open: AC1, AC2, AC5.

AC1 judged met by otgw-dev-2 on 2026-12-24 (host test plus reading, not on a unit). doBackgroundTasks() calls netLinkEdgeTick() on every pass, before the network gate (OTGW-firmware.ino:1292). That one call stops MQTT and aborts /ws (:1230-1238). Test test_edge_stops_once runs the real netLinkEdgeTick(): both are called once on the edge, not at boot, not again while the link stays down, again at a second outage. The two functions behind it are stubs in that test: that mqttStopOnLinkLoss() calls disconnect(true) is a check on the source text, that webSocketStopOnLinkLoss() calls webSocketAbortAll() was read (webSocketStuff.ino:475-478). Wording: the edge follows isUplinkUp(), not isNetworkUp(), by Robert's decision of 2026-12-20 (17:45 UTC) that the AP fallback counts as no connection. Limit: only IPv4 /ws clients are aborted (comment above wsAbortMatch(), webSocketStuff.ino); the firmware source has no enableIPv6 call. That the connections really close on a unit is AC5.

AC2 judged met by otgw-dev-2 on 2026-12-24 (host test plus reading, not on a unit). Test test_ap_fallback_sends_nothing runs the real isUplinkUp(), mqttPublishRaw(), wsTextAllNoThrow(), hasWebSocketClients() and evalWebhook() whole, and handleMQTT() and sendMQTTData() up to just behind their gate: in 5 passes without an uplink there is no publish, no WebSocket send and no webhook; with an uplink everything is sent. Test test_webhook_quiet_while_down covers evalWebhook() on its own. The return value false is read in the code (MQTTstuff.ino:354 and :2203), the test counts the publishes. The only publish outside mqttPublishRaw() is the 'offline' message at a reboot (MQTTstuff.ino:593), and it needs a live MQTT connection. That the outbox and the heap do not grow on a unit is AC5.

AC3 not ticked, its literal text is not met; it is covered by the waiver of Robert (interactive, 09:35 on 2026-12-22): 'A. Ja, eis ruimer (Recommended)', for 'no new attempt starts, the running one stops at its own timeout, the state is kept and sent later'. Judged by otgw-dev-2 on 2026-12-24: the link is checked before each attempt and after a failed one, the 30 s wait stops within 1 s, and the current state goes out when the link is back (webhook.ino:300-320). Tests: the class WebhookTaskLinkLoss and test_webhook_redelivery_after_stopped_send. Risk that stays: the state is kept in RAM, so a restart during the outage loses it; a send that arrived while its answer was lost is sent again. Follow-up task: none.

Waiver AC3 (Robert, interactive 09:35 on 2026-12-22): "A. Ja, eis ruimer (Recommended)" for "A webhook send in flight or in its retry backoff stops within 1 s of the link loss and the state is delivered once the network is back (latest state)"

Waiver AC3 (Robert, interactive 09:35): "A. Ja, eis ruimer (Recommended)" for "A webhook send in flight or in its retry backoff stops within 1 s of the link loss and the state is delivered once the network is back (latest state)"

This line repeats the waiver of 2026-12-22 in the form that the Done gate reads. AC3 stays unticked.

2026-12-26 otgw-docs, evidence for #5 opened and read back, #5 is not ticked. Bench .76 (OTGW32), 2.0.0-beta.895+ede7828, 2026-12-25, router block of 241 s, unit away 23:30:34 to 23:34:38, with MQTT, an open web page and a webhook.
Shown: after the return the page socket is open again at 23:34:41, the webhook sends the current state (OFF) once after 25.6 s, MQTT is connected at the check 90 s after the return, 0 MQTT drops, no restart, no crash log, settings equal.
Not shown:
- "No WS sends, no webhook attempt" during the outage was not seen on the unit itself. Only that nothing arrived is known. The host tests of #2 cover it in the code.
- "MQTT outbox/heap does not grow": the rule that the bench wrote down before the run failed, 90688 B in the first minute and 87696 B in the last. The values show one step of about 3 kB after about a minute and are flat after that. That this is the start of the own access point is inferred.
What would close it: a run in which the unit itself shows that nothing is tried, and that explains the step of 3 kB, or the words of Robert.
Evidence: OTGW-field-data/bench-76/2026-12-25/router/b2.out, ledger line of 23:36.
<!-- SECTION:NOTES:END -->
