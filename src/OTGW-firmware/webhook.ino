/*********
**  Program  : webhook.ino
**  Version  : v2.0.0-beta.1008
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Sends an HTTP GET request to a configured URL when an OpenTherm
**  status bit changes state (ON or OFF).  The trigger bit uses the
**  same Statusflags layout as the GPIO outputs feature:
**    Bits 0-7  : Slave status  (bit 1 = CH mode / central heating active)
**    Bits 8-15 : Master status (bit 8 = CH enable)
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.
*********/

static bool webhookLastState = false;
static bool webhookInitialized = false;

//=======================================================================
// Validate that a webhook URL targets a local-network host.
// Enforces the ADR-003/ADR-032 security model: the device is local-only
// and must not make outbound calls to public Internet addresses.
//
// Rules:
//  - Scheme must be http:// (ADR-003: no HTTPS on ESP8266)
//  - Dotted-decimal IPv4 host must be RFC1918 or link-local; loopback
//    and public IPs are rejected
//  - Hostnames (letters/digits/dashes/dots) are allowed — local DNS
//    is trusted on a private network (ADR-032 trust model)
//  - TASK-1605: the host is resolved once (platformResolveHost, via
//    netResolveUrlHost) and the caller connects to exactly that IP, so the
//    address that passed this check is the one that gets the request.
//=======================================================================
// lookupFailed: the URL is well formed but its host gave no address. That is a network fault, not a policy block (TASK-3617);
// a malformed URL (host too long, bad port) stays a block, so it is not tried again.
static bool isLocalUrl(const char* url, IPAddress& ip, uint16_t& port, bool& lookupFailed) {
  lookupFailed = false;
  // Scheme must be http://
  if (strncasecmp_P(url, PSTR("http://"), 7) != 0) {
    DebugTln(F("Webhook: URL rejected (scheme must be http://)"));
    return false;
  }

  if (!netResolveUrlHost(url, ip, port)) {
    lookupFailed = port != 0;
    DebugTln(F("Webhook: URL rejected (invalid host or port, or DNS lookup failed)"));
    return false;
  }
  unsigned int o1 = ip[0], o2 = ip[1], o3 = ip[2], o4 = ip[3];
  DebugTf(PSTR("Webhook: host resolved to %u.%u.%u.%u:%u\r\n"), o1, o2, o3, o4, port);

  if (o1 == 10)                            return true;  // 10.0.0.0/8
  if (o1 == 172 && o2 >= 16 && o2 <= 31)  return true;  // 172.16.0.0/12
  if (o1 == 192 && o2 == 168)             return true;  // 192.168.0.0/16
  if (o1 == 169 && o2 == 254)             return true;  // link-local
  // 127.x.x.x loopback excluded: calling self could create a feedback loop

  DebugTf(PSTR("Webhook: URL rejected (non-local IP %u.%u.%u.%u)\r\n"),
          o1, o2, o3, o4);
  return false;
}

//=======================================================================
// Expand a payload template by replacing {variable} placeholders with
// current OpenTherm state values.
//
// Supported variables:
//   {state}      — "ON" or "OFF" (the current trigger-bit state)
//   {tboiler}    — boiler flow temperature (°C, 1 decimal)
//   {tr}         — room temperature (°C, 1 decimal), or the JSON literal
//                  null while no room temperature has ever been observed
//                  (OTcurrentSystemState.Tr is NAN-init per TASK-522)
//   {tset}       — CH water setpoint (°C, 1 decimal)
//   {tdhw}       — DHW temperature (°C, 1 decimal)
//   {relmod}     — relative modulation level (%, 0 decimals)
//   {chpressure} — CH circuit pressure (bar, 2 decimals)
//   {flameon}    — "true"/"false" — burner flame active (slave status bit 3)
//   {chmode}     — "true"/"false" — CH active (slave status bit 1)
//   {dhwmode}    — "true"/"false" — DHW active (slave status bit 2)
//
// Unknown {variables} are passed through unchanged.
//
// Note: HTTPS / public-internet targets (e.g. Discord) require a local
// relay such as a Node-RED flow or Home Assistant webhook automation, as
// this device only makes outbound HTTP calls to local-network hosts.
//=======================================================================
// ==== host-testable payload expander: BEGIN ==== (extracted verbatim by
// test/host/build_and_run.ps1 - do not remove or reword these two sentinels)
static bool expandPayload(const char* tmpl, char* out, size_t outLen, bool stateOn) {
  bool truncated = false;
  size_t di = 0;
  const char* p = tmpl;
  while (*p && di < outLen - 1) {
    if (*p != '{') { out[di++] = *p++; continue; }

    // Scan for the closing brace
    const char* end = strchr(p + 1, '}');
    if (!end) { out[di++] = *p++; continue; }   // no closing brace — literal '{'

    size_t nameLen = (size_t)(end - p - 1);
    if (nameLen == 0 || nameLen >= 20) { out[di++] = *p++; continue; }

    char varName[20];
    memcpy(varName, p + 1, nameLen);
    varName[nameLen] = '\0';

    char val[16] = "";
    if      (strcmp_P(varName, PSTR("state"))      == 0) { snprintf_P(val, sizeof(val), stateOn ? PSTR("ON") : PSTR("OFF")); }
    else if (strcmp_P(varName, PSTR("tboiler"))    == 0) { snprintf_P(val, sizeof(val), PSTR("%.1f"), OTcurrentSystemState.Tboiler); }
    // {tr} sits in a NUMERIC position in the documented template {"tr":{tr}},
    // so the "no reading yet" placeholder must be the JSON literal null. The
    // earlier "--" produced {"tr":--}, which no JSON parser accepts. Tr is the
    // ONLY NAN-initialised field in OTcurrentSystemState (OTGW-Core.h:73,
    // TASK-522); every other numeric variable below is 0.0f-init and never NAN.
    else if (strcmp_P(varName, PSTR("tr"))         == 0) { if (isnan(OTcurrentSystemState.Tr)) strlcpy_P(val, PSTR("null"), sizeof(val)); else snprintf_P(val, sizeof(val), PSTR("%.1f"), OTcurrentSystemState.Tr); }
    else if (strcmp_P(varName, PSTR("tset"))       == 0) { snprintf_P(val, sizeof(val), PSTR("%.1f"), OTcurrentSystemState.TSet); }
    else if (strcmp_P(varName, PSTR("tdhw"))       == 0) { snprintf_P(val, sizeof(val), PSTR("%.1f"), OTcurrentSystemState.Tdhw); }
    else if (strcmp_P(varName, PSTR("relmod"))     == 0) { snprintf_P(val, sizeof(val), PSTR("%.0f"), OTcurrentSystemState.RelModLevel); }
    else if (strcmp_P(varName, PSTR("chpressure")) == 0) { snprintf_P(val, sizeof(val), PSTR("%.2f"), OTcurrentSystemState.CHPressure); }
    else if (strcmp_P(varName, PSTR("flameon"))    == 0) { snprintf_P(val, sizeof(val), (OTcurrentSystemState.SlaveStatus & (1U << 3)) ? PSTR("true") : PSTR("false")); }
    else if (strcmp_P(varName, PSTR("chmode"))     == 0) { snprintf_P(val, sizeof(val), (OTcurrentSystemState.SlaveStatus & (1U << 1)) ? PSTR("true") : PSTR("false")); }
    else if (strcmp_P(varName, PSTR("dhwmode"))    == 0) { snprintf_P(val, sizeof(val), (OTcurrentSystemState.SlaveStatus & (1U << 2)) ? PSTR("true") : PSTR("false")); }
    else { out[di++] = *p++; continue; }  // unknown variable — pass '{' literally

    size_t valLen = strlen(val);
    size_t avail  = outLen - 1 - di;
    if (valLen > avail) {
      valLen = avail;
      truncated = true;
    }
    memcpy(out + di, val, valLen);
    di += valLen;
    p = end + 1;  // advance past '}'
  }
  if (*p != '\0') truncated = true;
  out[di] = '\0';
  return truncated;
}
// ==== host-testable payload expander: END ====

//=======================================================================
// ADR-123 Phase-4 webhook sender task plumbing. WebhookJob (the value-copy
// queue item) is declared in Webhooktypes.h so the type precedes the Arduino
// auto-generated prototypes for the helpers below. The sender touches NOTHING
// but the job — no settings, no OTGWState, no lock — so it can block on the HTTP
// round-trip without stalling drainOTFrameQueue or the AsyncTCP task (the
// load-bearing rule: never hold the ADR-129 mutex across blocking I/O).
//=======================================================================
// Depth 2: at most one edge is ever "in flight" (the webhookInFlight gate in
// evalWebhook() enforces ADR-057 §5 one-pending-at-a-time), and the test
// endpoint may enqueue once independently. 2 leaves slack without retaining a
// backlog the best-effort contract never promised.
#define WEBHOOK_QUEUE_DEPTH 2
static PlatformQueue webhookQueue   = nullptr;  // loop/AsyncTCP producer -> webhook task
static PlatformTask  g_webhookTask  = nullptr;  // dedicated sender task handle
static volatile bool webhookInFlight = false;   // ADR-057 §5: one pending transition at a time
static bool webhookRedeliver = false;           // TASK-3617: set by the task when a link loss stopped a send (atomic access)
// TASK-1669: the job the sender task works on lives here, not on its stack, because the same
// 8192-byte stack also runs the weather fetch (weatherWorkerPoll) between jobs (ADR-053).
static WebhookJob    g_webhookJob;
// How long the sender task waits for a job before it looks for a weather request.
#define WEBHOOK_WEATHER_POLL_MS 500

//=======================================================================
// Build a WebhookJob for the given state. Reads settings + live OpenTherm
// state and expands the payload template HERE (at enqueue time) so the sender
// task never reads cross-task state. Returns false when there is nothing to
// send (no URL configured for this state) — a non-error "nothing to do".
//
// MUST be called with OpenTherm state reads consistent: loop context (where
// the OT consumer also runs) needs no lock; the AsyncTCP test endpoint wraps
// this in an OTStateLock. expandPayload() only READS OTcurrentSystemState.
//=======================================================================
static bool buildWebhookJob(bool stateOn, WebhookJob& job) {
  const char* url = stateOn ? settings.webhook.sURLon : settings.webhook.sURLoff;
  if (strlen(url) == 0) {
    DebugTf(PSTR("Webhook: no URL configured for state %s\r\n"), stateOn ? "ON" : "OFF");
    return false; // nothing to send
  }

  job.stateOn    = stateOn;
  strlcpy(job.sURL, url, sizeof(job.sURL));

  job.hasPayload = (settings.webhook.sPayload[0] != '\0');
  if (job.hasPayload) {
    bool wasTruncated = expandPayload(settings.webhook.sPayload,
                                      job.sPayloadExpanded, sizeof(job.sPayloadExpanded),
                                      stateOn);
    if (wasTruncated) {
      DebugTf(PSTR("Webhook: expanded payload truncated to %u bytes\r\n"),
              static_cast<unsigned int>(sizeof(job.sPayloadExpanded) - 1));
    }
    const char* ct = (settings.webhook.sContentType[0] != '\0')
                     ? settings.webhook.sContentType
                     : "application/json";
    strlcpy(job.sContentType, ct, sizeof(job.sContentType));
  } else {
    job.sPayloadExpanded[0] = '\0';
    job.sContentType[0]     = '\0';
  }
  return true;
}

//=======================================================================
// Send one already-built webhook job. Returns true on HTTP 2xx, false on any
// retryable error. Pure sender: reads only the job, no settings/OTGWState/lock.
//
// Runs ON THE WEBHOOK TASK, which MAY block freely now (ADR-123 Phase-4) — so
// the cooperative-era 500 ms loop-stall cap is gone; a 1000 ms timeout (the
// ADR-057 §4 contract value) is used, with the 3-attempt/30s backoff above it.
//
// Behaviour preserved from the cooperative path:
//   - hasPayload == false → HTTP GET  (Shelly-style URL-encoded command)
//   - hasPayload == true  → HTTP POST with the pre-expanded body
//   - isLocalUrl() enforced before EVERY send (ADR-003/ADR-032, ADR-057 §3);
//     a policy block is non-retryable and reported as success.
//   - ADR-004 error path: no String from http.errorToString().
//=======================================================================
static bool sendWebhookJob(const WebhookJob& job) {
  // Enforce local-network-only policy on every send (ADR-003/ADR-032, ADR-057 §3)
  IPAddress ip;
  uint16_t port = 80;
  bool lookupFailed = false;
  if (!isLocalUrl(job.sURL, ip, port, lookupFailed)) {
    if (lookupFailed) return false;   // TASK-3617: retry like a failed connect; a link loss then redelivers the state
    DebugTln(F("Webhook: blocked (must target local subnet; see ADR-032)"));
    return true; // policy block is not a retryable error
  }

  WiFiClient client;
  HTTPClient http;
  http.setTimeout(1000); // ADR-057 §4; the webhook task may block, no loop stall

  if (!http.begin(client, job.sURL)) {
    DebugTln(F("Webhook: http.begin() failed (invalid URL?)"));
    return false;
  }

  // TASK-1605: connect to the IP isLocalUrl() checked, after begin() and before the request,
  // so HTTPClient reuses this connection and never resolves the host through hostByName()
  // (see netConnectUrl()). Connect bound = the HTTPClient default the old path used.
  if (!netConnectIp(client, ip, port, HTTPCLIENT_DEFAULT_TCP_TIMEOUT, 1000)) {
    DebugTf(PSTR("Webhook: connect to %u.%u.%u.%u:%u failed\r\n"), ip[0], ip[1], ip[2], ip[3], port);
    http.end();
    return false;
  }

  int code;
  if (job.hasPayload) {
    DebugTf(PSTR("Webhook: POST (state=%s)\r\n"), job.stateOn ? "ON" : "OFF");
    http.addHeader(F("Content-Type"), job.sContentType);
    // HTTPClient::POST(uint8_t*, size_t) takes a non-const pointer but does not
    // modify the buffer; the cast is safe and mirrors the pre-Phase-4 cMsg path.
    code = http.POST(const_cast<uint8_t*>(reinterpret_cast<const uint8_t*>(job.sPayloadExpanded)),
                     strlen(job.sPayloadExpanded));
  } else {
    DebugTf(PSTR("Webhook: GET (state=%s)\r\n"), job.stateOn ? "ON" : "OFF");
    code = http.GET();
  }
  http.end();
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryEvWebhook(job.stateOn, code);   // TASK-1473
#endif

  if (code >= 200 && code < 300) {
    DebugTf(PSTR("Webhook: HTTP response code: %d\r\n"), code);
    return true;
  }
  // ADR-004 compliant: no String from http.errorToString()
  char errBuf[32];
  snprintf_P(errBuf, sizeof(errBuf), PSTR("HTTP error %d"), code);
  DebugTf(PSTR("Webhook: %s failed: %s\r\n"), job.hasPayload ? "POST" : "GET", errBuf);
  return false;
}

//=======================================================================
// The dedicated webhook sender task (ADR-123 Phase-4). Blocks on the job queue
// and, per job, runs the ADR-057 §5 retry contract: up to 3 attempts, 30 s
// backoff between them. Because the task blocks, the retry "wait" is a real
// vTaskDelay (platformTaskDelay), not a loop-spread WH_RETRY_WAIT state.
//
// "Latest-state-supersedes": a fresh edge that arrives while a retry is pending
// already replaced webhookLastState loop-side, and the in-flight gate keeps a
// second job out of the queue until this one finishes — so the device always
// ends in the most recently observed state without queueing a backlog.
//=======================================================================
static void webhookTaskBody(void *arg) {
  (void)arg;
  WebhookJob& job = g_webhookJob;
  for (;;) {
    // TASK-1669: wait for an edge at most WEBHOOK_WEATHER_POLL_MS, then run a requested
    // weather fetch, so the fetch needs no task of its own.
    const bool gotJob = platformQueueReceive(webhookQueue, &job, WEBHOOK_WEATHER_POLL_MS);
    weatherWorkerPoll();
    if (!gotJob) {
      continue;
    }
    bool sent = false;
    bool linkLost = false;
    for (uint8_t attempt = 1; attempt <= 3 && !sent; attempt++) {
      const uint32_t link = netLinkStamp();
      if (!isUplinkUp()) { linkLost = true; break; }   // TASK-3617
      sent = sendWebhookJob(job);
      if (sent) break;
      // TASK-3617: the link dropped during this attempt. Without this check a loss in attempt 3 counted as "giving up"
      // and the latched state was never sent again. TASK-3696: also when the link is back already, or on the other interface.
      if (!isUplinkUp() || netLinkStamp() != link) { linkLost = true; break; }
      if (attempt < 3) {
        DebugTf(PSTR("Webhook: send failed, retry %u/3 in 30s\r\n"), attempt);
        // 30 s backoff (ADR-057 §5) in 1 s steps, so a link loss stops the retry within a second (TASK-3617)
        for (uint8_t s = 0; s < 30 && isUplinkUp(); s++) platformTaskDelay(1000);
      } else {
        DebugTln(F("Webhook: max retries reached, giving up"));
      }
    }
    if (linkLost) {
      // TASK-3617: not sent because the link dropped. Ask evalWebhook() to deliver the then-current state once the
      // network is back (latest state supersedes); set before the gate opens so the loop sees both together.
      DebugTln(F("Webhook: network down, send stopped; the current state follows when the network is back"));
      __atomic_store_n(&webhookRedeliver, true, __ATOMIC_RELEASE);
    }
    webhookInFlight = false; // release the gate so the next edge can enqueue
  }
}

//=======================================================================
// startWebhookTask: create the job queue + sender task exactly once (ADR-044). The same
// task runs the SAT weather fetch. A board with PSRAM always creates it at boot. A board
// without PSRAM creates it only when the webhook or the weather fetch is switched on: with
// both off, the default, the task holds about 10 kB of internal RAM for nothing. Called
// from setup() and, when one of the two is switched on later, from its first use. Loop task
// only, so two calls never race. Every call is a real try: the caller spaces its own tries
// (webhookTaskReady() here, the fetch backoff in SATweather.ino). The task is never deleted
// (TASK-1669). True when the task exists.
//=======================================================================
#define WEBHOOK_TASK_RETRY_MS 60000UL
static uint32_t g_webhookTaskFailMs = 0;          // millis() of the last failed try by webhookTaskReady(), 0 = none
static bool     g_webhookTaskStartFailed = false; // the last start failed for lack of memory; written by the loop task only
bool webhookTaskAvailable() {
  return g_webhookTask != nullptr;
}

bool webhookTaskNeeded() {
  return settings.sat.bWeatherEnable ||
         (settings.webhook.bEnabled && (settings.webhook.sURLon[0] != '\0' || settings.webhook.sURLoff[0] != '\0'));
}

// device/info webhook_task_failed: the webhook or the weather is on, but its task could not start
bool webhookTaskStartFailed() {
  return g_webhookTaskStartFailed && webhookTaskNeeded();
}

bool startWebhookTask() {
  if (g_webhookTask != nullptr) return true;            // create exactly once
  if (!platformHasPsram() && !webhookTaskNeeded()) return false;
  if (webhookQueue == nullptr) {
    webhookQueue = platformQueueCreate(WEBHOOK_QUEUE_DEPTH, sizeof(WebhookJob));
  }
  if (webhookQueue == nullptr) {
    DebugTln(F("ERROR: failed to create webhook queue"));
    g_webhookTaskStartFailed = true;
    return false;
  }
  // 8192-byte stack: the HTTPClient GET/POST + TLS-free WiFiClient chain is
  // deeper than the PIC task's shallow serial byte-I/O. The same stack runs the
  // weather fetch (TASK-1669, 512-byte URL buffer + HTTPClient GET + stream
  // parse), which had its own 8192-byte task before; the WebhookJob is global
  // (g_webhookJob) so the body frame stays small.
  g_webhookTask = platformTaskCreatePinned(
      webhookTaskBody, "webhook", 8192, nullptr, 1);
  if (g_webhookTask == nullptr) {
    DebugTln(F("ERROR: failed to create webhook task"));
    g_webhookTaskStartFailed = true;
    return false;
  }
  g_webhookTaskStartFailed = false;
  DebugTln(F("Webhook sender task started"));
  return true;
}

// evalWebhook() asks on every loop pass, so a failed start is tried again after 60 s.
static bool webhookTaskReady() {
  if (g_webhookTask != nullptr) return true;
  if (g_webhookTaskFailMs != 0 && (uint32_t)(millis() - g_webhookTaskFailMs) < WEBHOOK_TASK_RETRY_MS) return false;
  if (startWebhookTask()) return true;
  g_webhookTaskFailMs = millis();
  return false;
}

//=======================================================================
// Fire the webhook for a specific state on demand (for testing).
// Called from the AsyncTCP web-server task (restAPI test endpoint), so the
// OpenTherm-state read inside buildWebhookJob() is wrapped in an OTStateLock.
// Enqueues a job and returns immediately — the blocking send happens on the
// webhook task, never on the AsyncTCP task. Returns false when there is no sender
// task; it never creates one, because startWebhookTask() belongs to the loop task.
//=======================================================================
bool testWebhook(bool testOn) {
  DebugTf(PSTR("Webhook: test requested for state %s\r\n"), testOn ? "ON" : "OFF");
  if (!webhookTaskAvailable()) return false;
  WebhookJob job;
  bool built;
  {
    // TASK-879: bounded acquire (never the default 0 == portMAX_DELAY). testWebhook
    // runs on the async_tcp task (POST /api/v2/webhook/test); the loop-task writer
    // (processOT) holds otStateMutex across slow I/O, so an unbounded wait here can
    // wedge the WDT-subscribed service task. On timeout buildWebhookJob proceeds
    // unlocked — at worst a slightly-stale test payload.
    OTStateLock stateLock(OT_STATE_READ_LOCK_MS);
    built = buildWebhookJob(testOn, job);
  }
  if (built) {
    if (!platformQueueSend(webhookQueue, &job)) {
      DebugTln(F("Webhook: test enqueue dropped (queue full)"));
    }
  }
  return true;
}

//=======================================================================
// Evaluate trigger bit state from current OpenTherm status flags.
// Returns the boolean value of the configured trigger bit.
//=======================================================================
static bool evalTriggerBit() {
  int8_t rawTriggerBit = static_cast<int8_t>(settings.webhook.iTriggerBit);
  int8_t clampedTriggerBit = rawTriggerBit;
  if (clampedTriggerBit < 0) clampedTriggerBit = 0;
  else if (clampedTriggerBit > 15) clampedTriggerBit = 15;
  if (clampedTriggerBit != rawTriggerBit) {
    DebugTf(PSTR("Webhook: invalid trigger bit %d, clamped to %d\r\n"),
            rawTriggerBit, clampedTriggerBit);
    settings.webhook.iTriggerBit = clampedTriggerBit;
  }
  return (OTcurrentSystemState.Statusflags & (1U << static_cast<uint8_t>(clampedTriggerBit))) != 0;
}

//=======================================================================
// Edge detection + enqueue (ADR-123 Phase-4; supersedes the cooperative
// WH_IDLE/WH_PENDING/WH_RETRY_WAIT state machine of ADR-048).
//
// What SURVIVES from ADR-048/057, here in the loop:
//   - evalTriggerBit() change detection (intrinsic, cheap, no I/O)
//   - edge-triggered semantics: fire only on OFF->ON / ON->OFF transitions
//   - latest-state-supersedes / convergence: webhookLastState is the last
//     state we ACTED on (enqueued), not merely the last bit observed. It is
//     latched ONLY when a job is enqueued — never while a send is in flight —
//     so once the in-flight gate clears the next tick re-detects the LIVE bit
//     and converges on it. This mirrors the old FSM, which assigned
//     webhookLastState only in WH_IDLE (never during PENDING/RETRY_WAIT).
//   - one-pending-transition-at-a-time (ADR-057 §5): the webhookInFlight gate
//     keeps a second job out of the queue until the task finishes the current
//     send+retry cycle; no backlog is built (best-effort contract).
//
// What COLLAPSED into the task (webhookTaskBody): the loop-spread retry/backoff
// and the blocking HTTP send. evalWebhook() no longer touches HTTPClient and
// never blocks; it runs in the same loop context as the OT consumer so its
// OpenTherm-state reads need no OTStateLock.
//=======================================================================
void evalWebhook() {
  if (!settings.webhook.bEnabled) return;
  if (strlen(settings.webhook.sURLon) == 0 && strlen(settings.webhook.sURLoff) == 0) return;
  const bool taskReady = webhookTaskReady();   // switched on after boot: this starts the task
  // TASK-3617: no webhook handling while the link is down. The edge is not latched, so when the network returns the
  // next tick compares the live bit with the last delivered state and sends only if they differ.
  if (!isUplinkUp()) return;

  bool bitState = evalTriggerBit();

  // Prime on first observation: latch the initial level without firing.
  if (!webhookInitialized) {
    webhookLastState = bitState;
    webhookInitialized = true;
    return;
  }

  // No sender task yet. The edge is not latched, so the then-current state goes out once the task runs.
  if (!taskReady) return;

  // TASK-3617: a send the task stopped at a link loss was never delivered. Un-latch it so the current state goes out,
  // even when the bit still reads the undelivered state. Only once the task released the gate (it sets the flag first).
  if (!webhookInFlight && __atomic_exchange_n(&webhookRedeliver, false, __ATOMIC_ACQ_REL)) webhookLastState = !bitState;

  // Compare against the last ACTED-ON state (not the last bit observed).
  if (bitState == webhookLastState) return;  // no edge vs last delivered state

  // A send+retry cycle is still running. Do NOT latch: leave webhookLastState at
  // the last acted state so that when the gate clears the next tick re-detects
  // the live bit and converges on it (handles a toggle during a long retry).
  if (webhookInFlight) return;

  // Free to act on this edge. Latch NOW (matches the old FSM, which latched on
  // the IDLE->PENDING transition). A missing URL for this state is "nothing to
  // send" — still latched, so it does not re-fire the same edge every tick.
  webhookLastState = bitState;

  WebhookJob job;
  if (!buildWebhookJob(bitState, job)) return;  // no URL configured for this state

  DebugTf(PSTR("Webhook: bit changed -> %s, queuing send\r\n"), bitState ? "ON" : "OFF");
  webhookInFlight = true;
  if (!platformQueueSend(webhookQueue, &job)) {
    DebugTln(F("Webhook: enqueue dropped (queue full)"));
    webhookInFlight = false;
  }
}

/***************************************************************************
*
* This program is free software: you can redistribute it and/or modify
* it under the terms of the GNU General Public License as published by
* the Free Software Foundation, either version 3 of the License, or
* (at your option) any later version.
*
* This program is distributed in the hope that it will be useful,
* but WITHOUT ANY WARRANTY; without even the implied warranty of
* MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
* GNU General Public License for more details.
*
* You should have received a copy of the GNU General Public License
* along with this program. If not, see <https://www.gnu.org/licenses/>.
*
****************************************************************************
*/
