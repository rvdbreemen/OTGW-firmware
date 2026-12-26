/*
***************************************************************************
**  Program  : RemoteTelemetryDevice.h
**  (Implementation in a header: the Arduino builder generates prototypes for every .ino function before the
**  includes, which breaks on the RemoteTelemetryTls and rtel types. RemoteTelemetry.ino only includes this file.)
**  The remote telemetry recorder (TASK-2901, product feature TASK-2937, ADR-218, ADR-263).
**
**  Records the OT frames, the SATTICK lines and the debug output into one mix record (RemoteTelemetryCodec.h, 4 KB),
**  closes it every 60 s or when a section is full, and sends it from its own task as an HTTPS POST to the
**  PocketBase collection point (tools/remote-telemetry/pocketbase). Certificate verification against four
**  pinned roots (RemoteTelemetryRoots.h, DER). Off unless the user opted in (TASK-2937): NVS namespace "telemetry",
**  key "optin" = 1, set from the onboarding question or Settings > General. /telemetry.cfg on LittleFS only
**  overrides the collection point for the bench (host=..., port=...).
**  The same recorder's local ring serves /api/v2/diag/recording (ADR-268), with or without the opt-in.
**
**  TASK-2903: the gateway enrolls itself with its unique id (otgw-<MAC hex>) and a random secret that it keeps
**  in NVS (survives a filesystem flash), then logs in with those. While the upload is paused (service unreachable,
**  or the maintainer blocked the gateway: 403 "otgw-blocked", TASK-2904) capture goes on into the send queue, a full
**  queue gives up its oldest record, and the next attempt waits the backoff of RemoteTelemetryPolicy.h (up to
**  15 min unreachable, 60 min blocked).
**
**  Built in the esp32-combo env (HAS_REMOTE_TELEMETRY): the stock Arduino libraries (esp-tls on mbedTLS, as
**  ESPHome uses it), with remoteTelemetryInstallTlsAllocator() putting EVERY mbedTLS block (minimum size 0, for all mbedTLS users incl. the WiFi
**  supplicant) in PSRAM first (S7: ADR-263 "Must Not: buffers of other features in PSRAM" is open for this, decision with Robert).
**  The remote telemetry upload runs only on a board with PSRAM (Robert, 2026-11-18: no PSRAM, no TLS).
**  A capture point waits at most 10 ms for the recorder; an item or record that is still lost is counted and
**  reported in the next record (SEC_LOST, TASK-2904), so a gap in the data is never silent.
**  Not recorded: output that bypasses the Debug* macros (e.g. the telnet banner).
***************************************************************************
*/

#pragma once

#include <Stream.h>
#include "esp_tls.h"
#include "esp_heap_caps.h"
#include "mbedtls/platform.h"
#include "mbedtls/sha256.h"   // TASK-3010: the telemetry ID
#include "nvs.h"               // TASK-3833: tells "no salt yet" from "the salt cannot be read"
#include "esp_app_desc.h"
#include <sys/time.h>
#include <new>                        // placement new for RemoteTelemetryBufs (TASK-2901 poc.19)
#include "RemoteTelemetryCodec.h"
#include "RemoteTelemetryPolicy.h"
#include "RemoteTelemetryTee.h"
#include "RemoteTelemetrySnapshot.h"
#include "RemoteTelemetryLocSync.h"
#include "RemoteTelemetryClaim.h"
#include "RemoteTelemetryHeapGate.h"
#include "RecRing.h"

// Roots that sign the certificates Cloudflare serves for a proxied hostname (Google Trust Services, Let's
// Encrypt). SHA-256 fingerprints checked against the system store on 2026-11-15:
//   GTS Root R1  D9:47:43:2A:BD:E7:B7:FA:90:FC:2E:6B:59:10:1B:12:80:E0:E1:C7:E4:E4:0F:A3:C6:88:7F:FF:57:A7:F4:CF
//   GTS Root R4  34:9D:FA:40:58:C5:E2:63:12:3B:39:8A:E7:95:57:3C:4E:13:13:C8:3F:E6:8F:93:55:6C:D5:E8:03:1B:3C:7D
//   ISRG Root X1 96:BC:EC:06:26:49:76:F3:74:60:77:9A:CF:28:C5:A7:CF:E8:A3:C0:AA:E1:1A:8F:FC:EE:05:C0:BD:DF:08:C6
//   ISRG Root X2 69:72:9B:8E:15:A8:6E:FC:17:7A:57:AF:B7:17:1D:FC:64:AD:D2:8C:2F:CA:8C:F1:50:7E:34:45:3C:CB:14:70
#include "RemoteTelemetryRoots.h"
#include "mbedtls/ssl.h"
#include "mbedtls/x509_crt.h"

// TASK-2980: the roots are DER, and esp-tls's cacert_buf takes one DER certificate only, so esp-tls hands us its
// mbedTLS config through crt_bundle_attach instead. The four roots are parsed once into one chain (through the TLS
// allocator above, so in PSRAM) and kept for every later connection; a root that does not parse is skipped, no root
// at all fails the connection. The server certificate must verify against this chain (VERIFY_REQUIRED).
// The chain head itself is allocated at the first connect through the same allocator, not as a static: a 408 B
// static took internal RAM on every board, also with remote telemetry off (bench .63 2026-11-21).
static mbedtls_x509_crt *remoteTelemetryCaChain = nullptr;
// The verify flags of the last handshake, collected here because esp-tls reports none on the crt_bundle_attach path
// (bench .63 2026-11-21: "cert flags 0x0" next to MBEDTLS_ERR_X509_CERT_VERIFY_FAILED). The callback only reads the
// flags; mbedTLS still fails the handshake on any flag (VERIFY_REQUIRED).
static uint32_t remoteTelemetryVerifyFlags = 0;
static int remoteTelemetryVerifyCb(void *, mbedtls_x509_crt *, int, uint32_t *flags) {
  if (flags) remoteTelemetryVerifyFlags |= *flags;
  return 0;
}
static esp_err_t remoteTelemetryAttachRoots(void *conf) {
  if (!remoteTelemetryCaChain) {
    mbedtls_x509_crt *chain = (mbedtls_x509_crt *)mbedtls_calloc(1, sizeof(mbedtls_x509_crt));
    if (!chain) return ESP_FAIL;
    mbedtls_x509_crt_init(chain);
    int ok = 0;
    for (size_t i = 0; i < REMOTE_TELEMETRY_ROOT_COUNT; i++)
      if (mbedtls_x509_crt_parse_der(chain, REMOTE_TELEMETRY_ROOTS_DER[i].der, REMOTE_TELEMETRY_ROOTS_DER[i].len) == 0) ok++;
    if (!ok) { mbedtls_x509_crt_free(chain); mbedtls_free(chain); return ESP_FAIL; }
    remoteTelemetryCaChain = chain;
  }
  mbedtls_ssl_config *c = (mbedtls_ssl_config *)conf;
  mbedtls_ssl_conf_authmode(c, MBEDTLS_SSL_VERIFY_REQUIRED);
  mbedtls_ssl_conf_ca_chain(c, remoteTelemetryCaChain, nullptr);
  mbedtls_ssl_conf_verify(c, remoteTelemetryVerifyCb, nullptr);
  return ESP_OK;
}

// TASK-2901: mbedTLS allocates through this pair from the first line of setup(), for every user (esp-tls here,
// also the WiFi supplicant's crypto). On a board with PSRAM every block comes from PSRAM first (what ESP-IDF calls
// CONFIG_MBEDTLS_EXTERNAL_MEM_ALLOC), with internal RAM as the fallback; on a board without PSRAM the SPIRAM attempt
// fails and every block comes from internal RAM as with the stock allocator. heap_caps_free() frees a block of any
// heap, so blocks allocated before the switch are freed correctly too.
// poc.21: poc.20 still put every block up to 4 KB in internal RAM (parsed roots, the kept peer chain, the TLS
// context, ECDH/ECDSA bignums); with the 10 KB task stack that starved .63 with BLE on (09, 2026-11-19 20:18-20:29).
// Replaces poc.10's dynamic mbedTLS buffers, whose RX-buffer free panicked on .63 (core dump 2026-11-19).
// ADR-313: 0 sends every mbedTLS block, of every mbedTLS user, to PSRAM first on a board with PSRAM; internal RAM stays the fallback.
static const size_t REMOTE_TELEMETRY_TLS_PSRAM_MIN = 0;
static volatile uint32_t remoteTelemetryTlsRefused = 0;   // TASK-3001: large internal fallbacks refused (health)
static void *remoteTelemetryTlsCalloc(size_t n, size_t size) {
  size_t total;
  if (__builtin_mul_overflow(n, size, &total)) return nullptr;
  if (total > REMOTE_TELEMETRY_TLS_PSRAM_MIN) {
    void *p = heap_caps_calloc(1, total, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (p) return p;
  }
  // TASK-3001: a large block never pushes internal RAM below rtel::TLS_INTERNAL_FLOOR (that connection fails instead)
  if (!rtel::tlsInternalOk(total, heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT))) {
    remoteTelemetryTlsRefused = remoteTelemetryTlsRefused + 1;   // not "++": ++ on a volatile is deprecated (-Wvolatile); a health counter, a lost increment is harmless
    return nullptr;
  }
  return heap_caps_calloc(1, total, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
}
static void remoteTelemetryTlsFree(void *p) { heap_caps_free(p); }
void remoteTelemetryInstallTlsAllocator() { mbedtls_platform_set_calloc_free(remoteTelemetryTlsCalloc, remoteTelemetryTlsFree); }

// TASK-2905: the upload connection, on ESP-IDF's esp-tls. With CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS (not in
// the stock Arduino libraries) it resumes a TLS session from the ticket of the last good connection; a connect
// with it that fails is retried once with a full handshake. Without it every connection is a full handshake.
// A Stream, so the HTTP code reads and writes it as before.
#ifdef CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS
static esp_tls_client_session_t *remoteTelemetrySession = nullptr;
#endif
static uint32_t remoteTelemetryResumes = 0, remoteTelemetryFullHandshakes = 0;
// TASK-2980: why the last connect failed: the esp-tls / mbedTLS code and the certificate verify flags
// (MBEDTLS_X509_BADCERT_NOT_TRUSTED = 0x08: the chain does not end in one of the pinned roots). 0 = no detail.
static int remoteTelemetryTlsErr = 0, remoteTelemetryTlsFlags = 0;

class RemoteTelemetryTls : public Stream {
 public:
  ~RemoteTelemetryTls() { stop(); }
  bool connect(const char *host, uint16_t port) {
    for (int attempt = 0; attempt < 2; attempt++) {
      esp_tls_cfg_t cfg = {};
      cfg.crt_bundle_attach = remoteTelemetryAttachRoots;   // TASK-2980: the DER roots (above)
      cfg.timeout_ms = 10000;
#ifdef CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS
      cfg.client_session = remoteTelemetrySession;
#endif
      t_ = esp_tls_init();
      if (!t_) return false;
      remoteTelemetryVerifyFlags = 0;
      if (esp_tls_conn_new_sync(host, (int)strlen(host), port, &cfg, t_) == 1) {
#ifdef CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS
        if (remoteTelemetrySession) { remoteTelemetryResumes++; return true; }
#endif
        remoteTelemetryFullHandshakes++;
        return true;
      }
      esp_tls_error_handle_t eh = nullptr;
      remoteTelemetryTlsErr = remoteTelemetryTlsFlags = 0;
      if (esp_tls_get_error_handle(t_, &eh) == ESP_OK && eh)
        esp_tls_get_and_clear_last_error(eh, &remoteTelemetryTlsErr, &remoteTelemetryTlsFlags);
      if (!remoteTelemetryTlsFlags) remoteTelemetryTlsFlags = (int)remoteTelemetryVerifyFlags;   // esp-tls left them 0
      esp_tls_conn_destroy(t_);
      t_ = nullptr;
#ifdef CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS
      if (!remoteTelemetrySession) return false;
      esp_tls_free_client_session(remoteTelemetrySession);   // the server would not resume: once more in full
      remoteTelemetrySession = nullptr;
#else
      return false;
#endif
    }
    return false;
  }
  bool connected() const { return t_ != nullptr; }   // TASK-3615: a burst sends its next record on this open connection
  // keep: the exchange went well, so this connection's ticket is the one to resume next time.
  void stop(bool keep = false) {
    if (!t_) return;
#ifdef CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS
    if (keep) {
      esp_tls_client_session_t *ns = esp_tls_get_client_session(t_);
      if (ns) {
        if (remoteTelemetrySession) esp_tls_free_client_session(remoteTelemetrySession);
        remoteTelemetrySession = ns;
      }
    }
#else
    (void)keep;
#endif
    esp_tls_conn_destroy(t_);
    t_ = nullptr;
    rp_ = rn_ = 0;
  }
  size_t write(uint8_t b) override { return write(&b, 1); }
  size_t write(const uint8_t *buf, size_t n) override {
    size_t off = 0;
    uint32_t start = millis();
    while (t_ && off < n) {
      ssize_t r = esp_tls_conn_write(t_, buf + off, n - off);
      if (r > 0) { off += (size_t)r; continue; }
      if ((r == ESP_TLS_ERR_SSL_WANT_READ || r == ESP_TLS_ERR_SSL_WANT_WRITE) && millis() - start < 10000) continue;
      break;
    }
    return off;
  }
  int available() override {
    if (rp_ < rn_) return (int)(rn_ - rp_);
    if (!t_) return 0;
    ssize_t a = esp_tls_get_bytes_avail(t_);
    return a > 0 ? (int)a : 0;
  }
  int read() override { return fill() ? rb_[rp_++] : -1; }
  int peek() override { return fill() ? rb_[rp_] : -1; }
  void flush() override {}

 private:
  bool fill() {
    if (rp_ < rn_) return true;
    if (!t_) return false;
    ssize_t r = esp_tls_conn_read(t_, rb_, sizeof(rb_));
    if (r <= 0) return false;
    rp_ = 0;
    rn_ = (size_t)r;
    return true;
  }
  esp_tls_t *t_ = nullptr;
  uint8_t rb_[256];
  size_t rp_ = 0, rn_ = 0;
};

static const uint32_t REMOTE_TELEMETRY_INTERVAL_MS = 60000;
static const uint32_t REMOTE_TELEMETRY_TASK_STACK  = 10240;
static const uint32_t REMOTE_TELEMETRY_STORE_STACK = 4096;    // ADR-417: the store task codes a record and writes it into the ring, no more
static const uint32_t REMOTE_TELEMETRY_LOCK_WAIT_MS = 10;   // a capture point waits this long for the recorder (TASK-2904)

struct RemoteTelemetryConfig {
  bool enabled = false;
  char host[64] = "";
  uint16_t port = 443;
};

// Service state of the upload task. Capture (remoteTelemetryActive) is on only in SVC_UP.
enum RemoteTelemetrySvc : uint8_t { SVC_PROBE, SVC_UP, SVC_BACKOFF, SVC_UID_TAKEN, SVC_OFF };
static volatile RemoteTelemetrySvc remoteTelemetrySvc = SVC_OFF;   // SVC_PROBE once remoteTelemetrySetup() finds the opt-in on
static uint8_t  remoteTelemetryBackoffStep = 0;
static uint32_t remoteTelemetryNextProbe = 0;            // millis() of the next attempt in SVC_PROBE/BACKOFF/UID_TAKEN
static char remoteTelemetryUid[18] = "";                 // TASK-3010: the telemetry ID (10 base32 chars), not the MAC
static char remoteTelemetrySecret[33] = "";              // 128 bits, hex, from NVS
static bool remoteTelemetryFwSynced = false;             // label/fw/board sent this boot
static rtel::LocSync remoteTelemetryLoc = {1, 0, false, 0};   // ADR-337: the location in the device record; unequal at boot, nothing is stored
static volatile bool remoteTelemetryWanted = false;   // TASK-2937: the user's opt-in, as applied (remoteTelemetryApplyOptIn)

static RemoteTelemetryConfig remoteTelemetryCfg;
// TASK-2901 poc.19: the four large buffers (open record ~13.5 KB, send buffer ~4 KB, LZ work 3.2 KB, reply 1.5 KB) are
// one block allocated by remoteTelemetryInitCore() when the upload or local recording starts: from PSRAM when the
// board has it, else from the internal heap. As statics they held ~24 KB of internal DRAM on every boot, also with the
// feature off; poc.18 left .63 (BLE on) at ~8 KB free and hung it. Every user runs only after remoteTelemetryInitCore()
// (capture is gated on remoteTelemetryActive, the upload task is started there), so the names below stay valid.
struct RemoteTelemetryBufs {
  rtel::Recorder rec;
  uint8_t        sendBuf[rtel::REC_MAX_BYTES];
  rtel::LzWork   lz;
  char           resp[1536];                         // a login or refresh reply: the device record and the token
  bool           storeTask;                          // ADR-417: the store task runs and is the only one that empties staging
  uint32_t       storeMaxUs;                         // ADR-417: the longest time one record took to code and store, waits included
};
static RemoteTelemetryBufs *remoteTelemetryBufs = nullptr;
#define remoteTelemetry        (remoteTelemetryBufs->rec)
#define remoteTelemetrySendBuf (remoteTelemetryBufs->sendBuf)
#define remoteTelemetryLz      (remoteTelemetryBufs->lz)
#define remoteTelemetryResp    (remoteTelemetryBufs->resp)
// TASK-3217 (ADR-315): the PSRAM ring (RecRing.h) is the one outage buffer. A closed record waits in a staging slot, in
// memory of its own, until the store task has moved it into the ring (ADR-417): 4 slots (4 x REC_MAX_BYTES) on a PSRAM board,
// 1 without PSRAM (there the send buffer doubles as staging: nothing is uploaded). A slow or failed upload does not hold
// staging up; when no slot is free the new record is lost and counted. The upload reads the ring through its own
// cursor and sends a copy, held in the send buffer until an outcome releases it.
static const int REMOTE_TELEMETRY_STAGE = 4;
static rtel::Slot remoteTelemetryStage[REMOTE_TELEMETRY_STAGE] = {};
static int remoteTelemetryStageCount = 0;
// The ring takes what PSRAM has: the largest free block minus the TLS spare and the other PSRAM users of this feature
// (the recorder block ~22 KB, staging 16 KB, the task stacks 10 KB and 4 KB), at most REMOTE_TELEMETRY_RING_PSRAM, at least
// REMOTE_TELEMETRY_RING_MIN. The spare: bench f1f9bf5 with 64 KB spare left ~68 KB and one TLS connection took ~65 KB
// of it (conn_psram 3396 B), the rest spilled into internal RAM (min free 2664 B, below ADR-030's 3072). 160 KB keeps
// the connection and ~95 KB for everything else in PSRAM.
static const uint32_t REMOTE_TELEMETRY_PSRAM_SPARE = 160u * 1024u;
static const uint32_t REMOTE_TELEMETRY_RING_OTHERS = 64u * 1024u;
static const uint32_t REMOTE_TELEMETRY_RING_MIN = 256u * 1024u;
static uint32_t remoteTelemetryEvictedRecords = 0;          // unsent ring entries given up to make room (oldest first)
static uint32_t remoteTelemetryRecordLossPending = 0;      // records lost (evicted or refused) and not yet named in a SEC_LOST
static uint64_t remoteTelemetrySeqNext = 0;
static PlatformMutex remoteTelemetryLock = nullptr;
static volatile bool remoteTelemetryActive = false;
static char remoteTelemetryToken[400] = "";        // a PocketBase JWT is about 250 characters
static char remoteTelemetryDevId[24] = "";

// Counters for the status line.
static uint32_t remoteTelemetrySent = 0, remoteTelemetryFailed = 0, remoteTelemetryDroppedItems = 0, remoteTelemetryDroppedRecords = 0;
static uint32_t remoteTelemetryLocalLost = 0;       // records that did not get into the ring, since the local recording began
static uint32_t remoteTelemetryDuplicates = 0;      // TASK-3199
static bool remoteTelemetryRefusalLogged = false;   // TASK-3199: a refused 400 is logged once, with the collection point's reason
static uint32_t remoteTelemetryLastStatus = 0, remoteTelemetryLastMs = 0;
static uint32_t remoteTelemetryHeapLow = 0xFFFFFFFFu, remoteTelemetryBlockLow = 0xFFFFFFFFu;
// TASK-2901: internal free, largest internal block and PSRAM free right after the last connect, i.e. with the TLS
// session and both record buffers allocated: shows where remoteTelemetryTlsCalloc() put them.
static uint32_t remoteTelemetryConnHeap = 0, remoteTelemetryConnBlock = 0, remoteTelemetryConnPsram = 0;

// TASK-2901 (Robert 2026-11-20: "geen dubbele informatie"): a debug line that repeats what the stream already holds
// goes to telnet only. remoteTelemetryMute(true) marks the calling task; its lines skip the recorder until
// remoteTelemetryMute(false). One slot for the loop task, one for any other task (the telemetry task's own upload line).
static volatile TaskHandle_t remoteTelemetryMuteTask[2] = {nullptr, nullptr};
void remoteTelemetryMute(bool on) {
  remoteTelemetryMuteTask[platformOnLoopTask() ? 0 : 1] = on ? xTaskGetCurrentTaskHandle() : nullptr;
}
static inline bool remoteTelemetryMuted() {
  const TaskHandle_t cur = xTaskGetCurrentTaskHandle();
  return remoteTelemetryMuteTask[0] == cur || remoteTelemetryMuteTask[1] == cur;
}

// Pending line prefix (from _debugBOL) and the tee's copy of the current line.
static bool     recBolPending = false;
static const char *recBolFn = nullptr;
static int      recBolLine = 0;
static int64_t  recBolUs = 0;
static uint32_t recHeap = 0, recBlock = 0;
static rtel::TeeLine<256> recTee;          // M5: appended and flushed only under remoteTelemetryLock (RemoteTelemetryTee.h)

RemoteTelemetryTee remoteTelemetryTee;

static int64_t remoteTelemetryNowUs() {
  timeval tv;
  gettimeofday(&tv, nullptr);
  return (int64_t)tv.tv_sec * 1000000LL + tv.tv_usec;
}

static inline bool remoteTelemetryInFlash(const void *p) {
  uint32_t a = (uint32_t)(uintptr_t)p;
  return a >= rtel::DROM_BASE && a < rtel::DROM_BASE + 0x1000000u;
}

// Items lost while the recorder was not available; moved into the next record's SEC_LOST under the lock.
static uint32_t remoteTelemetryLostPending = 0;
// TASK-3363: queued records given up after the collection point refused them again and again. The pending count goes
// into the next record's SEC_LOST (remoteTelemetryCloseLocked); the total since boot is health refused_lost.
static uint32_t remoteTelemetryLostRecordsPending = 0;
static uint32_t remoteTelemetryRefusedLost = 0;
// ---- lose item begin (TASK-3092) ----
// Why an item was lost (counted per reason since boot, shown in /api/v2/health remote_telemetry.lost_*):
// LOSE_LOCK = the recorder lock was not free within REMOTE_TELEMETRY_LOCK_WAIT_MS, LOSE_FULL = no room in the buffer,
// LOSE_CUT = the text was longer than the buffer and was cut.
enum { LOSE_LOCK = 0, LOSE_FULL = 1, LOSE_CUT = 2, LOSE_REASONS = 3 };
static uint32_t remoteTelemetryLostBy[LOSE_REASONS] = {0, 0, 0};
static inline void remoteTelemetryLoseItem(uint8_t why) {
  __atomic_fetch_add(&remoteTelemetryLostPending, 1u, __ATOMIC_RELAXED);
  __atomic_fetch_add(&remoteTelemetryLostBy[why < LOSE_REASONS ? why : LOSE_CUT], 1u, __ATOMIC_RELAXED);
  remoteTelemetryDroppedItems++;
}
// ---- lose item end ----

// ---------------------------------------------------------------- record queue (caller holds remoteTelemetryLock)

static void remoteTelemetryCloseLocked(int64_t reopenMs) {
  remoteTelemetry.lostItems += __atomic_exchange_n(&remoteTelemetryLostPending, 0u, __ATOMIC_RELAXED);
  remoteTelemetry.lostRecords += __atomic_exchange_n(&remoteTelemetryLostRecordsPending, 0u, __ATOMIC_RELAXED);   // TASK-3363
  if (remoteTelemetry.open && !remoteTelemetry.empty()) {
    uint64_t seq = remoteTelemetrySeqNext++;
    // Records the ring gave up since the last close (unsent entries evicted, or refused behind a download pin) are named in this record.
    remoteTelemetry.lostRecords += __atomic_exchange_n(&remoteTelemetryRecordLossPending, 0u, __ATOMIC_RELAXED);
    rtel::Slot *f = rtel::stageFree(remoteTelemetryStage, remoteTelemetryStageCount);
    if (!f) {
      remoteTelemetryLocalLost++;
      remoteTelemetryDroppedRecords++;                     // every staging slot is waiting for the ring: this record is lost,
      remoteTelemetry.lostRecords++;                       // and the next record says so
    } else {
      f->t0 = remoteTelemetry.t0Ms;
      f->len = remoteTelemetry.close(f->buf, rtel::REC_MAX_BYTES);
      f->seq = seq;
      f->taken = f->discard = false;
      f->busy = f->len > 0;
    }
  }
  remoteTelemetry.begin(reopenMs);
}

template <typename F> static void remoteTelemetryAppend(int64_t tMs, F f) {
  if (!remoteTelemetryActive) return;
  if (!platformMutexLock(remoteTelemetryLock, REMOTE_TELEMETRY_LOCK_WAIT_MS)) { remoteTelemetryLoseItem(LOSE_LOCK); return; }
  if (!f()) {
    remoteTelemetryCloseLocked(tMs);
    if (!f()) remoteTelemetryLoseItem(LOSE_FULL);
  }
  platformMutexUnlock(remoteTelemetryLock);
}

// ---------------------------------------------------------------- capture points

struct RemoteTelemetryVaSrc {
  va_list *ap;
  int64_t sint(int l) { return l >= 2 ? (int64_t)va_arg(*ap, long long) : l == 1 ? (int64_t)va_arg(*ap, long) : (int64_t)va_arg(*ap, int); }
  uint64_t uint(int l) {
    return l >= 2 ? (uint64_t)va_arg(*ap, unsigned long long) : l == 1 ? (uint64_t)va_arg(*ap, unsigned long)
                                                                        : (uint64_t)va_arg(*ap, unsigned int);
  }
  double dbl() { return va_arg(*ap, double); }
  int chr() { return va_arg(*ap, int); }
  const char *str() { return va_arg(*ap, const char *); }
};

// TASK-2937: what never enters the stream as text: IPv4 and MAC/BSSID addresses, the joined SSID and the fallback
// AP's default password (networkStuff.ino). The SSID is cached by remoteTelemetryLoop() under remoteTelemetryLock.
static char remoteTelemetrySsid[33] = "";
static const char REMOTE_TELEMETRY_AP_PASS[] = "otgw1234";   // == WiFi.softAP() in networkStuff.ino
// TASK-3010 (Robert 2026-11-21: no MAC, no name): the gateway's own MAC as bare hex (MQTT unique ids and topics
// carry it without separators) and its hostname, cached by remoteTelemetryLoop() / remoteTelemetryIdentity().
static char remoteTelemetryMacLo[13] = "", remoteTelemetryMacUp[13] = "";
static char remoteTelemetryHost[41] = "";
// TASK-3413 (TASK-3010 AC5 finding): the fallback AP's own name, OTGW- plus the last three MAC bytes in upper-case hex, as startAPFallback()
// builds it (networkStuff.ino). Built from the eFuse MAC by remoteTelemetryScrubWordsInit(), not cached from the 10 s loop, so the first
// "WiFi AP: fallback started SSID=[...]" line is masked too.
static char remoteTelemetryApName[12] = "";
// Privacy review 2026-11-27 (F1): the free-text settings the unit knows at run time, cached by remoteTelemetryLoop() like the SSID.
static char remoteTelemetryMqttBroker[65] = "", remoteTelemetryMqttUser[41] = "", remoteTelemetryTopTopic[41] = "";
static char remoteTelemetryUniqueId[41] = "", remoteTelemetryNtpHost[65] = "";
// TASK-3135 AC4 (otgw-architect re-review O1, R1 and R2; coordinator 2026-11-28 21:20): the Home Assistant discovery prefix (settings.mqtt.sHaprefix, user-editable,
// factory "homeassistant") and the preset-sync topic (settings.sat.sPresetSyncTopic, a user-chosen topic printed in a SAT debug line).
static char remoteTelemetryHaPrefix[41] = "", remoteTelemetryPresetTopic[65] = "";
// The words the scrub masks, in one list (the recorder lock is held by the caller or the words are read for a detection only).
static size_t remoteTelemetryScrubWords(const char **w) {
  size_t n = 0;
  w[n++] = remoteTelemetrySsid;          w[n++] = REMOTE_TELEMETRY_AP_PASS;
  w[n++] = remoteTelemetryMacLo;         w[n++] = remoteTelemetryMacUp;      w[n++] = remoteTelemetryHost;
  w[n++] = remoteTelemetryMqttBroker;    w[n++] = remoteTelemetryMqttUser;   w[n++] = remoteTelemetryTopTopic;
  w[n++] = remoteTelemetryUniqueId;      w[n++] = remoteTelemetryNtpHost;
  w[n++] = remoteTelemetryHaPrefix;      w[n++] = remoteTelemetryPresetTopic;
  w[n++] = remoteTelemetryApName;
  // TASK-3793: the known BLE sensors, straight from the settings (no copy, no RAM). The BLE task fills a slot without this lock, but the last
  // byte of a slot is always 0, so a half-written address only fails to match; its topics are published after the slot is complete.
  w[n++] = settings.sat.sBleMAC;
  for (size_t i = 0; i < SAT_BLE_MAX_ROSTER; i++) w[n++] = settings.sat.sBleMac[i];
  return n;
}
static const size_t REMOTE_TELEMETRY_SCRUB_WORDS = 14 + SAT_BLE_MAX_ROSTER;
static void remoteTelemetryRefreshSettingWords();
// TASK-3820: the short number of every wired sensor that was found. It is too short for a pattern: counters are as long. Whatever the setting
// says now, because it can have been on a moment ago. Made here and not taken from getDallasAddress(), which has one buffer for all tasks.
// Every slot, not the first DallasrealDeviceCount: a sensor that did not answer in the search leaves a gap. An address never starts with 0.
// Also in lower case: somebody can have typed it.
static size_t remoteTelemetryScrubSensors(char *buf, size_t len, bool mask) {
  size_t found = 0;
  for (size_t i = 0; i < sizeof(DallasrealDevice) / sizeof(DallasrealDevice[0]); i++) {
    if (DallasrealDevice[i].addr[0] == 0) continue;
    char number[10];
    diagShortRomNumber(DallasrealDevice[i].addr, number);
    found += diagScrubWord(buf, len, number, mask);
    for (char *c = number; *c; c++) if (*c >= 'A') *c |= 0x20;
    found += diagScrubWord(buf, len, number, mask);
  }
  return found;
}
static size_t remoteTelemetryScrub(char *buf, size_t len, bool mask) {
  const char *w[REMOTE_TELEMETRY_SCRUB_WORDS];
  return diagScrubAll(buf, len, mask, w, remoteTelemetryScrubWords(w)) + remoteTelemetryScrubSensors(buf, len, mask);
}
// The buffer of a text event: REMOTE_TELEMETRY_EV_TEXT_MAX bytes, 64 more (the longest name that the filter knows) and a NUL, checked below
// where that constant is defined. A redaction
// that replaces the value (a sun elevation becomes "set", TASK-3430) may use all of it.
static const size_t REMOTE_TELEMETRY_MQTT_VAL_CAP = 321;
// An MQTT publish or command / a REST body as it enters the record, under the lock that guards the cached words. valLen is the value's
// length and can change (a sun elevation becomes "set").
static bool remoteTelemetryPrepareMqtt(bool isCommand, char *top, char *val, size_t &valLen, size_t valCap = REMOTE_TELEMETRY_MQTT_VAL_CAP) {
  if (!platformMutexLock(remoteTelemetryLock, REMOTE_TELEMETRY_LOCK_WAIT_MS)) return false;
  const char *w[REMOTE_TELEMETRY_SCRUB_WORDS];
  diagPrepareMqtt(isCommand, top, val, valLen, w, remoteTelemetryScrubWords(w), valCap);
  remoteTelemetryScrubSensors(top, strlen(top), true);
  remoteTelemetryScrubSensors(val, valLen, true);
  platformMutexUnlock(remoteTelemetryLock);
  return true;
}
static bool remoteTelemetryPrepareBody(char *body, size_t len) {
  if (!platformMutexLock(remoteTelemetryLock, REMOTE_TELEMETRY_LOCK_WAIT_MS)) return false;
  const char *w[REMOTE_TELEMETRY_SCRUB_WORDS];
  diagPrepareBody(body, len, w, remoteTelemetryScrubWords(w));
  remoteTelemetryScrubSensors(body, len, true);
  platformMutexUnlock(remoteTelemetryLock);
  return true;
}
// The same on a copy that the caller owns, from any task (takes remoteTelemetryLock for the cached values).
static bool remoteTelemetryScrubText(char *buf, size_t len) {
  if (!platformMutexLock(remoteTelemetryLock, REMOTE_TELEMETRY_LOCK_WAIT_MS)) return false;
  remoteTelemetryScrub(buf, len, true);
  platformMutexUnlock(remoteTelemetryLock);
  return true;
}

static void remoteTelemetryTeeChunkLocked(char *chunk, size_t n) {
  if (!n) return;
  remoteTelemetryScrub(chunk, n, true);   // TASK-2937: no address, SSID or AP password in a debug line
  if (recBolPending) {
    rtel::DbgState before = remoteTelemetry.dbgSt;
    size_t mark = remoteTelemetry.dbgMark();
    rtel::dbgHeap(remoteTelemetry.dbg, remoteTelemetry.dbgSt, recHeap, recBlock);
    rtel::dbgLineRaw(remoteTelemetry.dbg, remoteTelemetry.dbgSt, recBolUs, (uint32_t)(uintptr_t)recBolFn, recBolLine, chunk, n);
    if (!remoteTelemetry.dbgCommit(mark, before)) {
      remoteTelemetryCloseLocked(recBolUs / 1000);
      rtel::dbgHeap(remoteTelemetry.dbg, remoteTelemetry.dbgSt, recHeap, recBlock);
      rtel::dbgLineRaw(remoteTelemetry.dbg, remoteTelemetry.dbgSt, recBolUs, (uint32_t)(uintptr_t)recBolFn, recBolLine, chunk, n);
      if (remoteTelemetry.dbg.full) { remoteTelemetry.dbg.full = false; remoteTelemetryLoseItem(LOSE_FULL); }
    }
    recBolPending = false;
  } else {
    size_t mark = remoteTelemetry.dbgMark();
    rtel::dbgRaw(remoteTelemetry.dbg, chunk, n);
    if (remoteTelemetry.dbg.full) {
      remoteTelemetry.dbg.n = mark; remoteTelemetry.dbg.full = false;
      remoteTelemetryCloseLocked(remoteTelemetryNowUs() / 1000);
      rtel::dbgRaw(remoteTelemetry.dbg, chunk, n);
      if (remoteTelemetry.dbg.full) { remoteTelemetry.dbg.full = false; remoteTelemetryLoseItem(LOSE_FULL); }
    }
  }
}

static volatile bool recLostPending = false;   // set by a write that lost the lock, served under the lock by the next write
void remoteTelemetryTeeFlush() {
  if (!remoteTelemetryActive) return;
  if (!platformMutexLock(remoteTelemetryLock, REMOTE_TELEMETRY_LOCK_WAIT_MS)) { remoteTelemetryLoseItem(LOSE_LOCK); recLostPending = true; return; }
  if (recLostPending) { recLostPending = false; recTee.loseLine(); }
  recTee.flushAll([](char *chunk, size_t n) { remoteTelemetryTeeChunkLocked(chunk, n); });
  platformMutexUnlock(remoteTelemetryLock);
}

// M5: the byte is appended, and a full buffer or a newline is flushed, under remoteTelemetryLock (the buffer is shared by every task that prints
// a debug line). A busy lock loses the byte and counts it (LOSE_LOCK) instead of racing on the buffer.
// Second read of the flip fixes: the lock is taken ONCE per write (10 ms at most per write, ADR-302 decision 7), not once per byte. A write that
// loses the lock is lost whole and the line it belongs to is dropped from that point (recTee.loseLine() on the next write that gets the lock), because
// one lost byte inside a known word (SSID, broker) would leave two halves that the scrub cannot match.
static void remoteTelemetryTeeBytes(const uint8_t *buf, size_t size) {
  if (!remoteTelemetryActive || remoteTelemetryMuted() || !size) return;
  if (!platformMutexLock(remoteTelemetryLock, REMOTE_TELEMETRY_LOCK_WAIT_MS)) { remoteTelemetryLoseItem(LOSE_LOCK); recLostPending = true; return; }
  if (recLostPending) { recLostPending = false; recTee.loseLine(); }
  for (size_t i = 0; i < size; i++) recTee.put((char)buf[i], [](char *chunk, size_t n) { remoteTelemetryTeeChunkLocked(chunk, n); });
  platformMutexUnlock(remoteTelemetryLock);
}

size_t RemoteTelemetryTee::write(uint8_t c) {
  debugTelnet.write(c);
  remoteTelemetryTeeBytes(&c, 1);
  return 1;
}

size_t RemoteTelemetryTee::write(const uint8_t *buf, size_t size) {
  debugTelnet.write(buf, size);
  remoteTelemetryTeeBytes(buf, size);
  return size;
}

RemoteTelemetryRecOnly remoteTelemetryRecOnly;

size_t RemoteTelemetryRecOnly::write(uint8_t c) {
  remoteTelemetryTeeBytes(&c, 1);
  return 1;
}

size_t RemoteTelemetryRecOnly::write(const uint8_t *buf, size_t size) {
  remoteTelemetryTeeBytes(buf, size);
  return size;
}

void remoteTelemetryBol(const char *fn, int line, int64_t tUs, uint32_t heap, uint32_t block) {
  if (!remoteTelemetryActive || remoteTelemetryMuted()) return;
  remoteTelemetryTeeFlush();                               // a partial line before this prefix ends here
  recBolPending = true; recBolFn = fn; recBolLine = line; recBolUs = tUs; recHeap = heap; recBlock = block;
}

void remoteTelemetryPrintf(const char *fmt, va_list ap, const char *printed, size_t printedLen, bool truncated) {
  if (!remoteTelemetryActive || remoteTelemetryMuted()) return;
  remoteTelemetryTeeFlush();                               // text printed after the prefix and before this printf
  if (!platformMutexLock(remoteTelemetryLock, REMOTE_TELEMETRY_LOCK_WAIT_MS)) { remoteTelemetryLoseItem(LOSE_LOCK); recBolPending = false; return; }
  int64_t tUs = recBolPending ? recBolUs : remoteTelemetryNowUs();
  if (!strncmp(printed, "SATTICK ", 8)) {
    for (int fi = 0; fi < 2; fi++) {
      if (strcmp(fmt, rtel::SAT_FORMATS[fi])) continue;
      if (!remoteTelemetry.satTick(tUs / 1000, fi, printed)) {
        remoteTelemetryCloseLocked(tUs / 1000);
        if (!remoteTelemetry.satTick(tUs / 1000, fi, printed)) remoteTelemetryLoseItem(LOSE_FULL);
      }
      // TASK-2901: the tick is in the SAT section (or counted lost): not a second time as a debug line.
      recBolPending = false;
      platformMutexUnlock(remoteTelemetryLock);
      return;
    }
  }
  // TASK-2937: a line that prints an address, the SSID or the AP password goes the raw path below, where it is
  // masked; the token path would store the argument as it is. TASK-3820: so does a line that did not fit in the print buffer: the first part of an
  // address at its end is not recognised. That buffer is longer than recTee.buf, so the end falls off below.
  const bool hasAddr = remoteTelemetryScrub((char *)printed, printedLen, false) > 0;
  if (!hasAddr && recBolPending && remoteTelemetryInFlash(fmt) && remoteTelemetryInFlash(recBolFn) && !truncated) {
    for (int attempt = 0; attempt < 2; attempt++) {
      size_t mark = remoteTelemetry.dbgMark();
      rtel::DbgState before = remoteTelemetry.dbgSt;
      rtel::dbgHeap(remoteTelemetry.dbg, remoteTelemetry.dbgSt, recHeap, recBlock);
      va_list a2;
      va_copy(a2, ap);
      RemoteTelemetryVaSrc src{&a2};
      rtel::TokResult tr = rtel::dbgPrintfTokens(remoteTelemetry, tUs, (uint32_t)(uintptr_t)fmt, (uint32_t)(uintptr_t)recBolFn,
                                                 recBolLine, fmt, src, truncated);
      va_end(a2);
      if (tr == rtel::TOK_NO) {
        rtel::dbgLineRaw(remoteTelemetry.dbg, remoteTelemetry.dbgSt, tUs, (uint32_t)(uintptr_t)recBolFn, recBolLine, printed, printedLen);
        tr = remoteTelemetry.dbgCommit(mark, before) ? rtel::TOK_OK : rtel::TOK_FULL;
      } else if (tr == rtel::TOK_FULL) {
        remoteTelemetry.dbg.n = mark; remoteTelemetry.dbgSt = before;
      }
      if (tr == rtel::TOK_OK) break;
      if (attempt == 0) remoteTelemetryCloseLocked(tUs / 1000); else remoteTelemetryLoseItem(LOSE_FULL);
    }
    recBolPending = false;
  } else {
    // A carried part of an unfinished tee line goes out first (in order); then the printed text, on a copy, because the scrub works in place.
    // (A prefix whose function name is not a flash string takes this path too.)
    recTee.flushAll([](char *chunk, size_t n) { remoteTelemetryTeeChunkLocked(chunk, n); });
    const size_t n = printedLen <= sizeof(recTee.buf) ? printedLen : rtel::teeCutPoint(printed, sizeof(recTee.buf));   // never in the middle of a word
    memcpy(recTee.buf, printed, n);
    remoteTelemetryTeeChunkLocked(recTee.buf, n);
  }
  platformMutexUnlock(remoteTelemetryLock);
}

void remoteTelemetrySatTickf(const char *fmt, ...) {
  if (!remoteTelemetryActive) return;
  int fi = -1;
  for (int k = 0; k < 2; k++) if (!strcmp(fmt, rtel::SAT_FORMATS[k])) fi = k;
  if (fi < 0) return;
  char text[512];
  va_list ap;
  va_start(ap, fmt);
  int n = vsnprintf(text, sizeof(text), fmt, ap);
  va_end(ap);
  if (n < 0 || n >= (int)sizeof(text)) { remoteTelemetryLoseItem(LOSE_CUT); return; }
  int64_t tMs = remoteTelemetryNowUs() / 1000;
  remoteTelemetryAppend(tMs, [&] { return remoteTelemetry.satTick(tMs, fi, text); });
}

// ---------------------------------------------------------------- TASK-1473: events (SEC_EVT)

// A longer text is cut and the cut counted as a lost item. The event is built on the caller's stack (the WiFi event
// task, async_tcp, the PIC task...), so it stays small: 256 B per text, a buffer of N bytes per event kind.
static const size_t REMOTE_TELEMETRY_EV_TEXT_MAX = 256;
static_assert(REMOTE_TELEMETRY_MQTT_VAL_CAP == REMOTE_TELEMETRY_EV_TEXT_MAX + 65, "the buffer of a text event is EV_TEXT_MAX bytes, 64 more and a NUL");
// TASK-3820: a text on its way to the filter. The cut at REMOTE_TELEMETRY_EV_TEXT_MAX comes after the filter: no filter knows the first part of
// a sensor number, an address or a name.
static size_t remoteTelemetryCopy(char (&tmp)[REMOTE_TELEMETRY_MQTT_VAL_CAP], const char *text, size_t n) {
  const size_t k = !text ? 0 : n < sizeof(tmp) - 1 ? n : sizeof(tmp) - 1;
  if (k) memcpy(tmp, text, k);
  tmp[k] = 0;
  return k;
}
static const size_t REMOTE_TELEMETRY_EV_BIG = 2 * (REMOTE_TELEMETRY_EV_TEXT_MAX + 3) + 8;   // two texts and a few fields
static const size_t REMOTE_TELEMETRY_EV_SMALL = 48;                                 // numbers only

template <size_t N = REMOTE_TELEMETRY_EV_BIG> struct RemoteTelemetryEvN {
  uint8_t m[N];
  rtel::Buf b;
  RemoteTelemetryEvN() { b.init(m, sizeof(m)); }
  void text(const char *s, size_t n) {
    if (!s) n = 0;
    if (n > REMOTE_TELEMETRY_EV_TEXT_MAX) { n = REMOTE_TELEMETRY_EV_TEXT_MAX; remoteTelemetryLoseItem(LOSE_CUT); }
    b.leb(n);
    b.bytes(s, n);
  }
  void textz(const char *s) { text(s, s ? strlen(s) : 0); }
  void u8(uint8_t v) { b.put(v); }
  void u(uint64_t v) { b.leb(v); }
  void z(int64_t v) { b.leb(rtel::zz(v)); }
  void f(float v) { uint8_t x[4]; memcpy(x, &v, 4); b.bytes(x, 4); }
  void u32le(uint32_t v) { for (int k = 0; k < 4; k++) b.put((uint8_t)(v >> (8 * k))); }
  void send(uint8_t type) {
    if (!remoteTelemetryActive) return;
    if (b.full) { remoteTelemetryLoseItem(LOSE_FULL); return; }
    int64_t tMs = remoteTelemetryNowUs() / 1000;
    remoteTelemetryAppend(tMs, [&] { return remoteTelemetry.event(tMs, type, m, b.n); });
  }
};
typedef RemoteTelemetryEvN<> RemoteTelemetryEv;
typedef RemoteTelemetryEvN<REMOTE_TELEMETRY_EV_SMALL> RemoteTelemetryEvS;

static void remoteTelemetryEvText(uint8_t type, const char *text, size_t n) {
  if (!remoteTelemetryActive) return;
  char tmp[REMOTE_TELEMETRY_MQTT_VAL_CAP];
  size_t k = remoteTelemetryCopy(tmp, text, n);
  // privacy review 2026-11-27 (flag 6): the same scrub as an MQTT value (address, e-mail, hostname, SSID, own MAC and host)
  if (!remoteTelemetryScrubText(tmp, k)) { remoteTelemetryLoseItem(LOSE_LOCK); return; }
  if (text && n > REMOTE_TELEMETRY_EV_TEXT_MAX) remoteTelemetryLoseItem(LOSE_CUT);
  if (k > REMOTE_TELEMETRY_EV_TEXT_MAX) k = REMOTE_TELEMETRY_EV_TEXT_MAX;   // after the filter (TASK-3820)
  RemoteTelemetryEv e;
  e.text(tmp, k);
  e.send(type);
}
void remoteTelemetryEvPicCmd(const char *text, size_t n) { remoteTelemetryEvText(rtel::EV_PIC_CMD, text, n); }
void remoteTelemetryEvOtdCmd(const char *text, size_t n) { remoteTelemetryEvText(rtel::EV_OTD_CMD, text, n); }
void remoteTelemetryEvResponse(const char *text, size_t n) { remoteTelemetryEvText(rtel::EV_RESPONSE, text, n); }

void remoteTelemetryEvMqttPub(const char *topic, const char *value) {
  if (!remoteTelemetryActive) return;
  char tmp[REMOTE_TELEMETRY_MQTT_VAL_CAP];
  size_t n = value ? strlen(value) : 0;
  size_t k = remoteTelemetryCopy(tmp, value, n);
  char top[REMOTE_TELEMETRY_EV_TEXT_MAX + 1];
  strlcpy(top, topic ? topic : "", sizeof(top));
  // privacy review 2026-11-27 (F1, flag 2): weather_lat/weather_lon at 0.1 degree, a sun elevation as "set" (TASK-3430), then the scrub
  // of value and topic (address, e-mail, hostname, SSID, own MAC and host, MQTT broker, user, topic prefix, unique id, NTP server).
  // The cut is judged before the redaction: that can change k (a sun elevation of any length becomes "set", 3 bytes).
  const bool cut = n > REMOTE_TELEMETRY_EV_TEXT_MAX;
  if (!remoteTelemetryPrepareMqtt(false, top, tmp, k)) { remoteTelemetryLoseItem(LOSE_LOCK); return; }
  if (cut) remoteTelemetryLoseItem(LOSE_CUT);
  if (k > REMOTE_TELEMETRY_EV_TEXT_MAX) k = REMOTE_TELEMETRY_EV_TEXT_MAX;   // after the filter (TASK-3820)
  RemoteTelemetryEv e;
  e.textz(top);
  e.text(tmp, k);
  e.send(rtel::EV_MQTT_PUB);
}

void remoteTelemetryEvMqttIn(const char *topic, const char *value, size_t n) {
  if (!remoteTelemetryActive) return;
  char tmp[REMOTE_TELEMETRY_MQTT_VAL_CAP];
  size_t k = remoteTelemetryCopy(tmp, value, n);
  char top[REMOTE_TELEMETRY_EV_TEXT_MAX + 1];
  strlcpy(top, topic ? topic : "", sizeof(top));
  // the redaction of ADR-213 kept by ADR-268 (secret keys blanked), a location command at 0.1 degree, a sun elevation command as "set"
  // (TASK-3430), then the scrub (F1, flag 2). The cut is judged before the redaction: that can change k.
  const bool cut = n > REMOTE_TELEMETRY_EV_TEXT_MAX;
  if (!remoteTelemetryPrepareMqtt(true, top, tmp, k)) { remoteTelemetryLoseItem(LOSE_LOCK); return; }
  if (cut) remoteTelemetryLoseItem(LOSE_CUT);
  if (k > REMOTE_TELEMETRY_EV_TEXT_MAX) k = REMOTE_TELEMETRY_EV_TEXT_MAX;   // after the filter (TASK-3820)
  RemoteTelemetryEv e;
  e.textz(top);
  e.text(tmp, k);
  e.send(rtel::EV_MQTT_IN);
}

// body: nullptr or "" when the route's body must stay out (settings, secret-like route names).
void remoteTelemetryEvRestIn(uint8_t route, uint8_t method, const char *body, size_t n) {
  if (!remoteTelemetryActive) return;
  char tmp[REMOTE_TELEMETRY_MQTT_VAL_CAP];
  size_t k = remoteTelemetryCopy(tmp, body, n);
  if (!remoteTelemetryPrepareBody(tmp, k)) { remoteTelemetryLoseItem(LOSE_LOCK); return; }   // redaction by key, location at 0.1 degree, scrub
  if (body && n > REMOTE_TELEMETRY_EV_TEXT_MAX) remoteTelemetryLoseItem(LOSE_CUT);
  if (k > REMOTE_TELEMETRY_EV_TEXT_MAX) k = REMOTE_TELEMETRY_EV_TEXT_MAX;   // after the filter (TASK-3820)
  RemoteTelemetryEv e;
  e.u8(route);
  e.u8(method);
  e.text(tmp, k);
  e.send(rtel::EV_REST_IN);
}

// GETs answered 200 are counted per route and sent as one EV_REST_GETS item a minute (decision 2 A, TASK-2901).
static const uint8_t REMOTE_TELEMETRY_ROUTES_MAX = 96;
static uint32_t remoteTelemetryGets[REMOTE_TELEMETRY_ROUTES_MAX];

void remoteTelemetryEvRest(uint8_t route, uint8_t method, int status) {
  if (!remoteTelemetryActive) return;
  if (method == HTTP_GET && status == 200 && route < REMOTE_TELEMETRY_ROUTES_MAX) {
    __atomic_fetch_add(&remoteTelemetryGets[route], 1u, __ATOMIC_RELAXED);
    return;
  }
  RemoteTelemetryEvS e;
  e.u8(route);
  e.u8(method);
  e.u((uint64_t)(status < 0 ? 0 : status));
  e.send(rtel::EV_REST);
}

static void remoteTelemetryFlushGets() {
  RemoteTelemetryEv e;
  uint8_t n = 0;
  size_t at = e.b.n;
  e.u8(0);                                        // count, patched below
  for (uint8_t r = 0; r < REMOTE_TELEMETRY_ROUTES_MAX; r++) {
    uint32_t c = __atomic_exchange_n(&remoteTelemetryGets[r], 0u, __ATOMIC_RELAXED);
    if (!c) continue;
    e.u8(r);
    e.u(c);
    n++;
  }
  if (!n) return;
  e.m[at] = n;
  e.send(rtel::EV_REST_GETS);
}

void remoteTelemetryEvWeather(float temperature, float humidity, float wind) {
  if (!remoteTelemetryActive) return;
  RemoteTelemetryEvS e;
  e.f(temperature); e.f(humidity); e.f(wind);
  e.send(rtel::EV_WEATHER);
}

void remoteTelemetryEvBle(uint8_t slot, float temperature, float humidity, uint8_t battery, int8_t rssi) {
  if (!remoteTelemetryActive) return;
  RemoteTelemetryEvS e;
  e.u8(slot); e.f(temperature); e.f(humidity); e.u8(battery); e.z(rssi);
  e.send(rtel::EV_BLE);
}

void remoteTelemetryEvSetting(const char *field, const char *value) {
  if (!remoteTelemetryActive) return;
  field = rtel::locationWireName(field);   // TASK-3341 (ADR-336): the location keeps its old wire name; the one translation for both emit points
  char red[REMOTE_TELEMETRY_EV_TEXT_MAX + 1];
  diagRedactSetting(field, value ? value : "", red, sizeof(red));
  RemoteTelemetryEv e;
  e.textz(field);
  e.textz(red);
  e.send(rtel::EV_SETTING);
}

void remoteTelemetryEvTimeSync(uint32_t epoch) {
  if (!remoteTelemetryActive) return;
  RemoteTelemetryEvS e;
  e.u(epoch);
  e.send(rtel::EV_TIME_SYNC);
}

void remoteTelemetryEvDallas(uint8_t index, const char *address, float tempC) {
  if (!remoteTelemetryActive) return;
  RemoteTelemetryEv e;
  (void)address;                                  // privacy review 2026-11-27 (flag 4): the 1-wire ROM address is a hardware id; the index is enough
  e.u8(index);
  e.textz("");
  float x = tempC * 128.0f;                       // the DS18B20 steps are 1/128 degC: exact as an integer
  e.z((int64_t)(x < 0 ? x - 0.5f : x + 0.5f));
  e.send(rtel::EV_DALLAS);
}

void remoteTelemetryEvS0(uint32_t pulses, uint32_t total, uint32_t durationMs) {
  // otgw-architect 2026-11-27 (ADR-302 decision 2): the approved consent text does not name the energy-meter pulses (they show
  // when heat or hot water runs), so they are not sent in the first beta. The call site stays; EV_S0 is never written.
  (void)pulses; (void)total; (void)durationMs;
}

void remoteTelemetryEvNet(uint8_t kind, int8_t rssi, uint32_t ip) {
  if (!remoteTelemetryActive) return;
  RemoteTelemetryEvS e;
  e.u8(kind); e.z(rssi); e.u32le(diagNetField(kind, ip));   // privacy review 2026-11-27 (flag 1): kind 0 (WiFi up) never carries the IP
  e.send(rtel::EV_NET);
}

void remoteTelemetryEvMqttConn(bool up, uint8_t reason) {
  if (!remoteTelemetryActive) return;
  RemoteTelemetryEvS e;
  e.u8(up ? 1 : 0); e.u8(reason);
  e.send(rtel::EV_MQTT_CONN);
}

void remoteTelemetryEvTelnetKey(char key) {
  // privacy review 2026-11-27 (flag 5, coordinator decision): the telnet console is unauthenticated and its keys are raw user
  // input, so no key press is recorded. The call sites stay; EV_TELNET_KEY is never written.
  (void)key;
}

void remoteTelemetryEvWebhook(bool on, int status) {
  if (!remoteTelemetryActive) return;
  RemoteTelemetryEvS e;
  e.u8(on ? 1 : 0); e.z(status);
  e.send(rtel::EV_WEBHOOK);
}

void remoteTelemetryEvFw(uint8_t kind, int result, const char *text) {
  if (!remoteTelemetryActive) return;
  // privacy review 2026-11-27 (F2): a file name is user-chosen text; only its extension (".hex", ".bin") is sent, never the name or the directory
  char cls[8];
  diagFwClass(text, cls, sizeof(cls));
  RemoteTelemetryEv e;
  e.u8(kind); e.z(result); e.textz(cls);
  e.send(rtel::EV_FW);
}

void remoteTelemetryEvMode(uint8_t kind, uint32_t value) {
  if (!remoteTelemetryActive) return;
  RemoteTelemetryEvS e;
  e.u8(kind); e.u(value);
  e.send(rtel::EV_MODE);
}

// A command line from the port 25238 bridge (ADR decision 1 A, TASK-2901): recorded only while the collection pointd
// recorder logs; refused = dropped by the ADR-217 SAT filter (or another drop reason).
void remoteTelemetryEvBridge(const char *text, size_t n, bool refused) {
  // ADR-302 decision 8 (coordinator interim, reversible): port 25238 bridge traffic is out of the first beta in both
  // directions. The call sites stay; EV_BRIDGE_IN is never written.
  (void)text; (void)n; (void)refused;
}

// Once a minute from the upload task: health, and the GET counts.
static void remoteTelemetryEvMinute() {
  if (!remoteTelemetryActive) return;
  RemoteTelemetryEvS e;
  e.u(platformFreeHeap()); e.u(platformMaxFreeBlock()); e.u(platformMinFreeHeap());
  e.z(WiFi.isConnected() ? WiFi.RSSI() : 0);
  e.u(millis() / 1000u);
  e.send(rtel::EV_HEALTH);
  remoteTelemetryFlushGets();
}

// The reboot that started this session, once, at the first resume.
static bool remoteTelemetryRebootSent = false;
static void remoteTelemetryEvBoot() {
  if (remoteTelemetryRebootSent || !remoteTelemetryActive) return;
  remoteTelemetryRebootSent = true;
  char reason[48];
  platformResetReason(reason, sizeof(reason));
  RemoteTelemetryEv e;
  e.u(state.uptime.iRebootCount);
  e.textz(reason);
  e.textz("");
  e.send(rtel::EV_REBOOT);
}

// TASK-2901: every OT frame captured gets the next sequence number, also one the recorder then cannot hold, so a
// missing frame shows on the laptop as a hole in the numbers (each record carries its first and last, SEC_FSEQ).
static uint32_t remoteTelemetryFrameSeq = 0;

// TASK-2901 (Robert 2026-11-19): a capture session starts with a marker in real time, and every local midnight (and
// every session start) gets a date marker, so the decoder can cut exact day files that run 00:00:00-24:00:00.
static volatile bool remoteTelemetrySnapshotPending = false;   // TASK-2901: set by the date marker, served by remoteTelemetryLoop()
// The local day comes from AceTime with the gateway's timezone setting, as the debug prefix does (_debugBOL):
// localtime_r() knows no timezone on this firmware and gave UTC (poc.31 on .63: 00:22 CET on 20 Nov was marked
// 2026-11-19).
static volatile bool remoteTelemetryDateForce = false;        // set by the session marker, served on the loop task
static int32_t remoteTelemetryDateKey = -1;                    // year * 10000 + month * 100 + day of the last marker
static void remoteTelemetryEvDateIfNew(bool force) {
  if (!remoteTelemetryActive) return;
  static uint32_t lastCheckMs = 0;                           // S9 (second read): one ZonedDateTime conversion a second at most, not one per loop pass
  if (!force && lastCheckMs && millis() - lastCheckMs < 1000u) return;
  lastCheckMs = millis() | 1u;
  const time_t now = time(nullptr);
  static TimeZone tz;
  static time_t tzAt = 0;
  if (!tzAt || now - tzAt > 300) {                           // the setting can change; refresh every 5 min
    TimeZone t = timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
    if (!t.isError()) tz = t;
    tzAt = now;
  }
  const ZonedDateTime lt = ZonedDateTime::forUnixSeconds64((int64_t)now, tz);
  const int32_t key = (int32_t)lt.year() * 10000 + lt.month() * 100 + lt.day();
  if (!force && key == remoteTelemetryDateKey) return;
  remoteTelemetryDateKey = key;
  // otgw-architect 2026-11-27 (ADR-302 decision 2): the local midnight against UTC would show the time zone, which the approved
  // consent text does not name, so EV_DATE is not written in the first beta. The date still triggers the settings snapshot.
  remoteTelemetrySnapshotPending = true;                   // a settings snapshot with every date marker
}

// TASK-2901: one epoch <-> millis() anchor for replayed frames. Their ideal time is a millis() value; converting it
// through the wall clock on every frame (epoch us / 1000 minus a millis() delta) rounds two clocks apart and came out
// 1 ms early on half the frames (poc.27 on .63: 3891 of 7680). With one anchor the gaps are the replay's gaps exactly.
// Taken at the first replayed frame after a session start, and again when it is more than an hour away.
static bool remoteTelemetryAnchorSet = false;
static int64_t remoteTelemetryAnchorEpochMs = 0;
static uint32_t remoteTelemetryAnchorMillis = 0;

static void remoteTelemetryEvSession() {
  remoteTelemetryAnchorSet = false;          // a new session takes a new anchor at its first replayed frame
  RemoteTelemetryEv e;
  e.u((uint64_t)(remoteTelemetryNowUs() / 1000));
  e.u(remoteTelemetryFrameSeq + 1);
  e.textz(_VERSION);
  e.textz(remoteTelemetryUid);
  e.send(rtel::EV_SESSION);
  remoteTelemetryDateForce = true;                          // S9: AceTime is not thread safe; remoteTelemetryLoop() (loop task) writes the marker
}

void remoteTelemetryOtFrame(char letter, uint32_t frame) {
  if (!remoteTelemetryActive) return;
  int64_t tMs = remoteTelemetryNowUs() / 1000;
  // TASK-2901: a replayed frame carries the replay's ideal dispatch time (otFrameIdealMs, millis()): stamp it with that,
  // so the decoded download repeats the input file's gaps to the ms (Robert: output identical to the input).
  if (otFrameIdealMs) {
    int32_t d = (int32_t)(otFrameIdealMs - remoteTelemetryAnchorMillis);
    if (!remoteTelemetryAnchorSet || d > 3600000 || d < -3600000) {
      const uint32_t m = millis();
      remoteTelemetryAnchorEpochMs = tMs - (int64_t)(int32_t)(m - otFrameIdealMs);
      remoteTelemetryAnchorMillis = otFrameIdealMs;
      remoteTelemetryAnchorSet = true;
      d = 0;
    }
    tMs = remoteTelemetryAnchorEpochMs + d;
  }
  const uint32_t seq = ++remoteTelemetryFrameSeq;
  remoteTelemetryAppend(tMs, [&] { return remoteTelemetry.otFrame(tMs, letter, frame, seq); });
}

// ---------------------------------------------------------------- upload

// reuse (TASK-3615): set when the whole reply was read (by its Content-Length or its last chunk) and it did not say Connection:
// close, so the next request may follow on the same connection.
// ADR-418: also a chunked reply and one that ends when the connection closes are read; without the body the id of a stored
// record would be missed and the upload would offer that record for ever.
static int remoteTelemetryReadStatus(RemoteTelemetryTls &c, char *body, size_t bodyCap, bool *reuse = nullptr) {
  static const size_t replyMax = 16384;                    // a reply without a known length stops here
  char line[160];
  // One line without its '\n', cut at the buffer size. The rest of a longer line is dropped here: read as a line of its own, a rest
  // that is empty or only "\r" would look like the end of the headers, and header text would be taken for the body.
  auto readLine = [&]() -> size_t {
    const size_t len = c.readBytesUntil('\n', line, sizeof(line) - 1);
    line[len] = 0;
    if (len == sizeof(line) - 1) {
      char rest[32];
      while (c.readBytesUntil('\n', rest, sizeof(rest)) == sizeof(rest)) {}
    }
    return len;
  };
  size_t n = readLine();
  int status = 0;
  if (strncmp(line, "HTTP/1.", 7) == 0) status = atoi(line + 9);
  size_t contentLen = 0;
  bool lenSeen = false, closeSeen = false, chunked = false;
  for (;;) {
    n = readLine();
    if (n == 0 || (n == 1 && line[0] == '\r')) break;
    if (!strncasecmp(line, "Content-Length:", 15)) { contentLen = (size_t)atol(line + 15); lenSeen = true; }
    else if (!strncasecmp(line, "Connection: close", 17)) closeSeen = true;
    else if (!strncasecmp(line, "Transfer-Encoding: chunked", 26)) chunked = true;
  }
  size_t got = 0;
  auto take = [&](size_t len) -> bool {                    // len bytes of the body; false when the connection ends first
    for (; len; len--) {
      char ch;
      if (c.readBytes(&ch, 1) != 1) return false;
      if (body && got + 1 < bodyCap) body[got] = ch;
      got++;
    }
    return true;
  };
  bool whole = false;
  if (chunked) {
    while ((n = readLine()) > 0) {
      char *end;
      const unsigned long len = strtoul(line, &end, 16);
      if (end == line || len > replyMax - got) break;
      if (!len) {                                          // the last chunk: optional trailer lines, then an empty line
        while ((n = readLine()) > 1) {}
        whole = n == 1;
        break;
      }
      if (!take(len) || readLine() != 1) break;
    }
  } else if (lenSeen) {
    whole = take(contentLen);
  } else if (status >= 200 && status != 204 && status != 304) {
    while (got < replyMax && take(1)) {} // until the connection closes; never reusable
  }
  if (body && bodyCap) body[got < bodyCap ? got : bodyCap - 1] = 0;
  if (reuse) *reuse = status > 0 && !closeSeen && whole;
  return status;
}

static bool remoteTelemetryJsonString(const char *json, const char *after, const char *key, char *out, size_t cap) {
  const char *p = after ? strstr(json, after) : json;
  if (!p) return false;
  p = strstr(p, key);
  if (!p) return false;
  p += strlen(key);
  size_t i = 0;
  while (*p && *p != '"' && i + 1 < cap) out[i++] = *p++;
  out[i] = 0;
  return *p == '"';
}

static void remoteTelemetryWriteHead(RemoteTelemetryTls &c, const char *path, size_t len, bool auth) {
  char h[256];
  snprintf_P(h, sizeof(h), PSTR("POST %s HTTP/1.1\r\nHost: %s\r\nContent-Type: application/json\r\nContent-Length: %u\r\n"
                                "Connection: keep-alive\r\n"), path, remoteTelemetryCfg.host, (unsigned)len);
  c.print(h);
  if (auth) { c.print(F("Authorization: ")); c.print(remoteTelemetryToken); c.print(F("\r\n")); }
  c.print(F("\r\n"));
}

static void remoteTelemetryWriteJson(RemoteTelemetryTls &c, const char *method, const char *path, const char *body, bool auth) {
  char h[256];
  snprintf_P(h, sizeof(h), PSTR("%s %s HTTP/1.1\r\nHost: %s\r\nContent-Type: application/json\r\nContent-Length: %u\r\n"
                                "Connection: keep-alive\r\n"), method, path, remoteTelemetryCfg.host, (unsigned)strlen(body));
  c.print(h);
  if (auth) { c.print(F("Authorization: ")); c.print(remoteTelemetryToken); c.print(F("\r\n")); }
  c.print(F("\r\n"));
  c.print(body);
}

// remoteTelemetryResp: in RemoteTelemetryBufs (TASK-2901 poc.19)

// ---------------------------------------------------------------- TASK-2906: telemetry mode set centrally

static const uint32_t REMOTE_TELEMETRY_REFRESH_MS = 15UL * 60UL * 1000UL;   // token refresh: picks up a changed mode
static rtel::RemoteCfg remoteTelemetryRemote = {rtel::RM_DEFAULT, 0, 0, false};
// TASK-2901 (Robert 2026-11-20, full mode "alleen opnemen"): the mode sets the categories the recorder records; it
// never touches state.debug, so telnet shows only what the user switched on. Default = all but mqttgate (TASK-3892).
static volatile uint16_t remoteTelemetryRecMask = rtel::REMOTE_DEFAULT;
// TASK-3213 P4/P5 (ADR-317 part B): the maintainer stopped this gateway on its record. No capture for the upload and no send
// until the flag is cleared; the records captured before the stop stay in the ring and go out after the resume (Robert
// 2026-12-03, Q1 A).
static volatile bool remoteTelemetryStopped = false;
static volatile bool remoteTelemetryBlockedNow = false;   // ADR-317: set by the block handler, cleared by a successful login or the user's Off
static uint64_t remoteTelemetryStopSeq = 0;               // the first seq given after the stop; the resume skips from here
static void remoteTelemetryApplyStop();
static uint16_t remoteTelemetryRemoteApplied = rtel::REMOTE_DEFAULT;
static uint32_t remoteTelemetryLastRefresh = 0;

bool remoteTelemetryRecords(uint16_t bit) { return remoteTelemetryActive && (remoteTelemetryRecMask & bit); }

// Sets the recorded categories to what the mode asks at this moment.
static void remoteTelemetryApplyRemote() {
  remoteTelemetryApplyStop();
  uint16_t want = rtel::remoteEffective(remoteTelemetryRemote, (int64_t)time(nullptr));
  if (want == remoteTelemetryRemoteApplied) return;
  remoteTelemetryRecMask = want;
  remoteTelemetryRemoteApplied = want;
  remoteTelemetryEvMode(2, ((uint32_t)remoteTelemetryRemote.mode << 16) | want);   // TASK-1473: mode << 16 | log flags
  DebugTf(PSTR("telemetry: telemetry mode %u, log flags 0x%03x%s\r\n"), (unsigned)remoteTelemetryRemote.mode, (unsigned)want,
          remoteTelemetryRemote.untilEpoch ? " (until mode_until)" : "");
}

// ADR-337 decision 2: the location as it goes out. The generation is read first, then the coordinates, so a change that lands after the
// read leaves the generations unequal. The generation is an acquire load: a plain volatile read does not stop the compiler from moving the
// float loads of the coordinates above it. One rounding rule for a location in every output (diagLocationTenth, localRecording.h).
static rtel::LocNow remoteTelemetryLocRead() {
  rtel::LocNow n;
  n.gen = __atomic_load_n(&remoteTelemetryLoc.gen, __ATOMIC_ACQUIRE);
  const float la = settings.location.fLat, lo = settings.location.fLon;
  n.wantNull = rtel::locWantNull(settings.ui.bLocationOptOut, la, lo);
  n.lat = diagLocationTenth(la);
  n.lon = diagLocationTenth(lo);
  return n;
}

// Called by locationChangedApply() on every change of the location, whatever path wrote it (web UI, REST with the alias keys, MQTT command,
// settings file, opt-out). Telemetry off: it only counts; the first sync after a later switch-on sends the current location.
void remoteTelemetryLocationChanged() {
  rtel::locBump(remoteTelemetryLoc);
}

// Reads the token and the record id from a login reply.
static bool remoteTelemetryTakeAuth() {
  if (!remoteTelemetryJsonString(remoteTelemetryResp, nullptr, "\"token\":\"", remoteTelemetryToken, sizeof(remoteTelemetryToken))) return false;
  if (!remoteTelemetryJsonString(remoteTelemetryResp, "\"record\"", "\"id\":\"", remoteTelemetryDevId, sizeof(remoteTelemetryDevId))) return false;
  char fw[sizeof(_VERSION)];
  remoteTelemetryFwSynced = remoteTelemetryFwSynced ||
                     (remoteTelemetryJsonString(remoteTelemetryResp, "\"record\"", "\"fw\":\"", fw, sizeof(fw)) && !strcmp(fw, _VERSION));
  // ADR-337 decision 3: the record's lat and lon against the current values, at every login and every token refresh
  rtel::locOnAuth(remoteTelemetryLoc, remoteTelemetryLocRead(), rtel::locParse(remoteTelemetryResp, "\"record\""));
  return true;
}

// Logs in with uid + secret; enrolls the uid first when the server does not know it. Returns the HTTP status
// of the last step (200 = logged in); blocked is set when the reply says the maintainer blocked this gateway.
static int remoteTelemetryLogin(RemoteTelemetryTls &c, bool &blocked) {
  char body[200];
  blocked = false;
  snprintf_P(body, sizeof(body), PSTR("{\"identity\":\"%s\",\"password\":\"%s\"}"), remoteTelemetryUid, remoteTelemetrySecret);
  remoteTelemetryWriteJson(c, "POST", "/api/collections/devices/auth-with-password", body, false);
  int st = remoteTelemetryReadStatus(c, remoteTelemetryResp, sizeof(remoteTelemetryResp));
  if (st == 400) {                                // unknown uid (or a wrong secret): enroll
    snprintf_P(body, sizeof(body), PSTR("{\"uid\":\"%s\",\"password\":\"%s\",\"passwordConfirm\":\"%s\"}"),
               remoteTelemetryUid, remoteTelemetrySecret, remoteTelemetrySecret);
    remoteTelemetryWriteJson(c, "POST", "/api/collections/devices/records?fields=id", body, false);
    st = remoteTelemetryReadStatus(c, nullptr, 0);
    if (st == 400) return 409;                    // the uid is enrolled with another secret
    if (st != 200) return st;
    DebugTf(PSTR("telemetry: enrolled as %s\r\n"), remoteTelemetryUid);
    snprintf_P(body, sizeof(body), PSTR("{\"identity\":\"%s\",\"password\":\"%s\"}"), remoteTelemetryUid, remoteTelemetrySecret);
    remoteTelemetryWriteJson(c, "POST", "/api/collections/devices/auth-with-password", body, false);
    st = remoteTelemetryReadStatus(c, remoteTelemetryResp, sizeof(remoteTelemetryResp));
  }
  if (rtel::classifyReply(st, remoteTelemetryResp) == rtel::OUT_BLOCKED) { blocked = true; return st; }
  if (st != 200) return st;
  if (!remoteTelemetryTakeAuth()) return 0;
  remoteTelemetryRemote = rtel::parseRemote(remoteTelemetryResp);   // TASK-2906: the mode the maintainer set for this gateway
  remoteTelemetryApplyRemote();
  remoteTelemetryLastRefresh = millis();
  if (!remoteTelemetryFwSynced) {            // keep the register current: label, firmware, board
    char path[64];
    snprintf_P(path, sizeof(path), PSTR("/api/collections/devices/records/%s?fields=id"), remoteTelemetryDevId);
    // TASK-3010 (Robert 2026-11-21: no name in PocketBase): the label stays empty; fw and board only.
    snprintf_P(body, sizeof(body), PSTR("{\"label\":\"\",\"fw\":\"%s\",\"board\":\"%s\"}"),
               _VERSION, (const char *)hardwareTypeName());
    remoteTelemetryWriteJson(c, "PATCH", path, body, true);
    remoteTelemetryFwSynced = remoteTelemetryReadStatus(c, nullptr, 0) == 200;
  }
  return 200;
}

// Token refresh on a fresh connection (TASK-2906): a new token, and the device record with its current mode.
// Returns the HTTP status; blocked is set on a 403 otgw-blocked.
static uint32_t remoteTelemetryHeapSkips = 0;   // connects and token refreshes skipped by the low-heap gate
static bool remoteTelemetryLastSkipped = false;   // the last connect or refresh was skipped by the low-heap gate: a local condition, retried in 30 s
static int remoteTelemetryRefresh(bool &blocked) {
  blocked = false;
  RemoteTelemetryTls c;
  if (!rtel::heapGateOk(platformFreeHeap(), platformMaxFreeBlock())) { remoteTelemetryHeapSkips++; remoteTelemetryLastSkipped = true; return 0; }   // S6: same gate and same retry (30 s, no back-off step) as remoteTelemetryConnect()
  c.setTimeout(10000);
  if (!c.connect(remoteTelemetryCfg.host, remoteTelemetryCfg.port)) return 0;
  remoteTelemetryWriteJson(c, "POST", "/api/collections/devices/auth-refresh", "{}", true);
  int st = remoteTelemetryReadStatus(c, remoteTelemetryResp, sizeof(remoteTelemetryResp));
  c.stop(st > 0);
  if (rtel::classifyReply(st, remoteTelemetryResp) == rtel::OUT_BLOCKED) { blocked = true; return st; }
  if (st != 200 || !remoteTelemetryTakeAuth()) return st == 200 ? 0 : st;
  remoteTelemetryRemote = rtel::parseRemote(remoteTelemetryResp);
  remoteTelemetryApplyRemote();
  remoteTelemetryLastRefresh = millis();
  return 200;
}

// Base64 straight to the TLS client, one byte at a time; used as a rtel::Buf sink, so the LZ-coded record never
// needs its own buffer (TASK-2904).
struct RemoteTelemetryB64 {
  RemoteTelemetryTls *c;
  uint8_t q[3];
  uint8_t nq;
  size_t o;
  char out[256];
};

static void remoteTelemetryB64Emit(RemoteTelemetryB64 &s, int n) {
  static const char tab[] PROGMEM = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  uint32_t v = (uint32_t)s.q[0] << 16 | (n > 1 ? (uint32_t)s.q[1] << 8 : 0) | (n > 2 ? s.q[2] : 0);
  s.out[s.o++] = tab[(v >> 18) & 63];
  s.out[s.o++] = tab[(v >> 12) & 63];
  s.out[s.o++] = n > 1 ? tab[(v >> 6) & 63] : '=';
  s.out[s.o++] = n > 2 ? tab[v & 63] : '=';
  if (s.o + 4 > sizeof(s.out)) { s.c->write((const uint8_t *)s.out, s.o); s.o = 0; }
}

static void remoteTelemetryB64Put(void *ctx, uint8_t b) {
  RemoteTelemetryB64 &s = *(RemoteTelemetryB64 *)ctx;
  s.q[s.nq++] = b;
  if (s.nq == 3) { remoteTelemetryB64Emit(s, 3); s.nq = 0; }
}

static void remoteTelemetryB64End(RemoteTelemetryB64 &s) {
  if (s.nq) remoteTelemetryB64Emit(s, s.nq);
  if (s.o) s.c->write((const uint8_t *)s.out, s.o);
}

static void remoteTelemetryCountPut(void *, uint8_t) {}

// remoteTelemetryLz (3.2 KB, used only by the one task that empties staging, ADR-417): in RemoteTelemetryBufs (TASK-2901 poc.19)

// TASK-2901 poc.21: no connection attempt while the internal heap is low, so the upload can never starve the gateway
// (WiFi, web, MQTT). poc.22 limits: 12 KB free and a 4 KB largest block (WIFI_STARVED_MAXBLOCK, the firmware's own
// "starved" line). poc.21 used 16 KB / 8 KB, which blocked every upload on .63 under replay load although an upload had
// just succeeded at 14.4 KB free / 7.7 KB block (09, 2026-11-19 21:08:31). A skipped attempt is retried in 30 s
// without a backoff step: it is a local condition, not the server's.
static const uint32_t REMOTE_TELEMETRY_SKIP_RETRY_MS = 30000;
static uint32_t remoteTelemetryConnects = 0, remoteTelemetryConnectFails = 0;
static uint32_t remoteTelemetryReused = 0;          // TASK-3615: records sent on a connection a burst kept open (telnet only)
static uint32_t remoteTelemetryFailHeap = 0, remoteTelemetryFailBlock = 0;

static bool remoteTelemetryConnect(RemoteTelemetryTls &c) {
  c.setTimeout(10000);                              // Stream read timeout, ms
  const uint32_t heap0 = platformFreeHeap(), block0 = platformMaxFreeBlock();
  if (!rtel::heapGateOk(heap0, block0)) {
    remoteTelemetryHeapSkips++;
    remoteTelemetryLastSkipped = true;
    DebugTf(PSTR("telemetry: heap too low to connect (heap %u, block %u); skipped\r\n"), (unsigned)heap0, (unsigned)block0);
    return false;
  }
  remoteTelemetryConnects++;
  if (!c.connect(remoteTelemetryCfg.host, remoteTelemetryCfg.port)) {
    remoteTelemetryConnectFails++;
    remoteTelemetryFailHeap = platformFreeHeap();
    remoteTelemetryFailBlock = platformMaxFreeBlock();
    DebugTf(PSTR("telemetry: connect to %s:%u failed (heap %u, block %u, tls -0x%04x, cert flags 0x%x%s)\r\n"), remoteTelemetryCfg.host,
            (unsigned)remoteTelemetryCfg.port, (unsigned)remoteTelemetryFailHeap, (unsigned)remoteTelemetryFailBlock,
            // esp-tls hands the mbedTLS code over as a positive number (bench: 0x2700 printed as -0xffffd900)
            (unsigned)(remoteTelemetryTlsErr < 0 ? -remoteTelemetryTlsErr : remoteTelemetryTlsErr), (unsigned)remoteTelemetryTlsFlags,
            (remoteTelemetryTlsFlags & MBEDTLS_X509_BADCERT_NOT_TRUSTED) ? ": certificate not trusted" : "");
    return false;
  }
  uint32_t heapTls = platformFreeHeap(), blockTls = platformMaxFreeBlock();
  remoteTelemetryConnHeap = heapTls;
  remoteTelemetryConnBlock = blockTls;
  remoteTelemetryConnPsram = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
  if (heapTls < remoteTelemetryHeapLow) remoteTelemetryHeapLow = heapTls;
  if (blockTls < remoteTelemetryBlockLow) remoteTelemetryBlockLow = blockTls;
  return true;
}

// ADR-337 decision 3: the location in its own PATCH on the upload connection, after the batch, never merged into the label PATCH. It counts as
// synced only when the reply echoes the sent values. Returns true when the reply says this gateway is blocked.
static bool remoteTelemetryLocSyncSend(RemoteTelemetryTls &c, bool *reuse = nullptr) {
  if (!rtel::locDue(remoteTelemetryLoc, remoteTelemetryWanted)) return false;
  const rtel::LocNow now = remoteTelemetryLocRead();
  char path[80], body[48], reply[160];
  snprintf_P(path, sizeof(path), PSTR("/api/collections/devices/records/%s?fields=id,lat,lon"), remoteTelemetryDevId);
  rtel::locBody(body, sizeof(body), now);
  remoteTelemetryWriteJson(c, "PATCH", path, body, true);
  const int st = remoteTelemetryReadStatus(c, reply, sizeof(reply), reuse);
  if (rtel::classifyReply(st, reply) == rtel::OUT_BLOCKED) return true;
  switch (rtel::locBound(remoteTelemetryLoc, rtel::locClassify(st, reply, now))) {
    case rtel::LOC_SYNCED:
      remoteTelemetryLoc.synced = now.gen;                // only the generation that was read before the send
      break;
    case rtel::LOC_FAIL:                                  // any other status, a 200 without the values, or the fourth unanswered PATCH in a row: not again before the next login or refresh
      remoteTelemetryLoc.failed = true;
      remoteTelemetryLoc.failCount++;
      remoteTelemetryMute(true);
      if (st == 200) DebugTf(PSTR("telemetry: location sync refused, HTTP 200: the reply does not echo the sent place (%u bytes read)\r\n"), (unsigned)strlen(reply));   // the reply holds the stored place: not logged
      else if (st <= 0) DebugTf(PSTR("telemetry: location sync: no answer %u times in a row, not again before the next login or refresh\r\n"), (unsigned)rtel::LOC_LATER_MAX + 1u);
      else DebugTf(PSTR("telemetry: location sync refused, HTTP %d: %.80s\r\n"), st, reply);
      remoteTelemetryMute(false);
      break;
    default:                                              // no answer, 5xx, 401: tried again with the next upload, at most LOC_LATER_MAX times in a row (locBound); the batch backoff does not see this PATCH
      if (st == 401) remoteTelemetryToken[0] = 0;        // log in again with the next upload
      break;
  }
  return false;
}

// Sends the copy held in the send buffer (ring.up, fmt 4 or 5 as the ring stores it). Returns the outcome; blocked is set
// when the server says this gateway is blocked. TASK-3615: c is the burst's connection; it connects when c is not open yet.
// reusable is set when the reply left the connection usable for a next request; otherwise c is closed here.
static rtel::Outcome remoteTelemetryUpload(const rtel::RecRing::UpCopy &u, bool &blocked, RemoteTelemetryTls &c, bool &reusable) {
  blocked = false;
  reusable = false;
  uint32_t t = millis();
  if (!c.connected() && !remoteTelemetryConnect(c)) { remoteTelemetryLastStatus = 0; return rtel::OUT_DOWN; }
  const size_t sendLen = u.len;
  // Read the full hash that esptool patches into the image. ESP-IDF's
  // formatted getter is limited by CONFIG_APP_RETRIEVE_LEN_ELF_SHA.
  const volatile uint8_t* elfSha = esp_app_get_description()->app_elf_sha256;
  const char* hex = "0123456789abcdef";
  char buildId[65];
  for (size_t i = 0; i < 32; i++) {
    const uint8_t byte = elfSha[i];
    buildId[2 * i] = hex[byte >> 4];
    buildId[2 * i + 1] = hex[byte & 0x0f];
  }
  buildId[64] = '\0';
  int st = 200;
  bool reuse = false, loginFailed = false;
  for (int attempt = 0; attempt < 2; attempt++) {
    if (!remoteTelemetryToken[0]) {
      st = remoteTelemetryLogin(c, blocked);
      if (st != 200 || blocked) { loginFailed = true; break; }
    }
    char head[240];
    int hl = snprintf_P(head, sizeof(head),
                        PSTR("{\"device\":\"%s\",\"stream\":\"mix\",\"seq\":%llu,\"t0\":%lld,\"fmt\":%d,\"build_id\":\"%s\",\"payload\":\""),
                        remoteTelemetryDevId, (unsigned long long)u.seq, (long long)u.t0, (int)u.fmt, buildId);
    size_t b64 = 4 * ((sendLen + 2) / 3);
    remoteTelemetryWriteHead(c, "/api/collections/batches/records?fields=id", (size_t)hl + b64 + 2, true);
    c.write((const uint8_t *)head, hl);
    RemoteTelemetryB64 s64{&c, {0, 0, 0}, 0, 0, {}};
    for (size_t k = 0; k < sendLen; k++) remoteTelemetryB64Put(&s64, remoteTelemetrySendBuf[k]);
    remoteTelemetryB64End(s64);
    c.print(F("\"}"));
    st = remoteTelemetryReadStatus(c, remoteTelemetryResp, sizeof(remoteTelemetryResp), &reuse);
    if (rtel::classifyReply(st, remoteTelemetryResp) == rtel::OUT_BLOCKED) { blocked = true; break; }
    if (rtel::classify(st) != rtel::OUT_AUTH) break;
    remoteTelemetryToken[0] = 0;                         // expired or revoked token: log in once more and resend
  }
  // ADR-418: the verdict comes from the answer to the record itself, before the location request below. A failed login says nothing
  // about the record: its 400 is no refusal, and a 409 (uid enrolled with another secret) is handled by the probe.
  rtel::Outcome o = loginFailed ? rtel::classifyReply(st, remoteTelemetryResp) : rtel::batchOutcome(st, remoteTelemetryResp);
  if (loginFailed && o == rtel::OUT_REFUSED) o = rtel::OUT_AUTH;
  if (o == rtel::OUT_OK && !blocked && remoteTelemetryLocSyncSend(c, &reuse)) blocked = true;   // ADR-337: the location, in its own PATCH after the batch, only to a server that proved to be the collection point
  remoteTelemetryLastStatus = (uint32_t)st;
  remoteTelemetryLastMs = millis() - t;
  reusable = reuse && !blocked;                    // the connection is usable; whether the burst goes on is rtel::burstMore's call
  if (!reusable) c.stop(st > 0);                    // an HTTP answer came back: keep this session's ticket
  if (o == rtel::OUT_OK) remoteTelemetrySent++;
  else if (o == rtel::OUT_DUPLICATE) remoteTelemetryDuplicates++;   // TASK-3199: stored earlier; the cursor moves on, nothing was sent
  else remoteTelemetryFailed++;
  // TASK-2901: telnet only; the upload's outcome reaches the collection point as the record itself.
  remoteTelemetryMute(true);
  DebugTf(PSTR("telemetry: seq %llu %u B fmt %u HTTP %d in %u ms; TLS resumed %u full %u reused %u, low %u/%u, min %u; conn heap %u/%u psram %u\r\n"),
          (unsigned long long)u.seq, (unsigned)sendLen, (unsigned)u.fmt, st, (unsigned)remoteTelemetryLastMs,
          (unsigned)remoteTelemetryResumes, (unsigned)remoteTelemetryFullHandshakes, (unsigned)remoteTelemetryReused, (unsigned)remoteTelemetryHeapLow,
          (unsigned)remoteTelemetryBlockLow, (unsigned)platformMinFreeHeap(), (unsigned)remoteTelemetryConnHeap,
          (unsigned)remoteTelemetryConnBlock, (unsigned)remoteTelemetryConnPsram);
  remoteTelemetryMute(false);
  if (o == rtel::OUT_REFUSED && !blocked && !remoteTelemetryRefusalLogged) {   // TASK-3199: once, with the reason
    remoteTelemetryRefusalLogged = true;
    remoteTelemetryMute(true);
    DebugTf(PSTR("telemetry: seq %llu refused, HTTP %d: %.120s\r\n"), (unsigned long long)u.seq, st, remoteTelemetryResp);
    remoteTelemetryMute(false);
  }
  return o;
}

// One login on a fresh connection: is the service there, and may this gateway log? Returns the HTTP status
// (200 logged in, 409 uid enrolled with another secret, 0 no answer).
static int remoteTelemetryProbe(bool &blocked) {
  blocked = false;
  RemoteTelemetryTls c;
  if (!remoteTelemetryConnect(c)) return 0;
  remoteTelemetryToken[0] = 0;
  int st = remoteTelemetryLogin(c, blocked);
  c.stop(st > 0);
  return st;
}

// ---------------------------------------------------------------- service state

// Stops capture. keep: the open record joins the send slot (or is counted lost when the slot is taken) and the
// queued record waits for the service; it is sent first after the next successful login. !keep (blocked): all
// of it goes.
// ---------------------------------------------------------------- TASK-2907: the local sink (one recorder, two sinks)
//
// The same closed records go to a local ring (RecRing.h) while local recording is on, and to the collection point
// while the collection point logs. Local recording (settings.diag.bRecordingOn, the /api/v2/diag/recording routes) drives
// this ring; it is the only local recorder (ADR-268). PSRAM boards: a 1.5 MB ring, allocated once.
// Boards without PSRAM: 8 KB of heap, refused when less than 5,120 B (ADR-030) would stay free.

static const uint32_t REMOTE_TELEMETRY_RING_PSRAM = 1536u * 1024u;
static const uint32_t REMOTE_TELEMETRY_RING_HEAP = 8192u;
static rtel::RecRing remoteTelemetryRing;
// TASK-3516, ADR-353 rule 1: bytes appended to the ring (entry header included), summed per minute into the append-rate
// average that sets the backoff cap of an unreachable service (half the buffer time, 15..240 min).
static uint32_t remoteTelemetryAppendBytes = 0;
static rtel::RateAvg remoteTelemetryRate;
static uint32_t remoteTelemetryCapMs() {
  return rtel::capFor(remoteTelemetryRing.cap, remoteTelemetryRate.perMin, rtel::rateReady(remoteTelemetryRate));
}
static PlatformMutex remoteTelemetryRingLock = nullptr;
static volatile bool remoteTelemetryLocalOn = false;
static uint8_t remoteTelemetryLocalLastStart = DIAG_START_OK;
static uint8_t *remoteTelemetryRingPsram = nullptr;      // allocated once, never freed
static uint32_t remoteTelemetryRingPsramCap = 0;
// Why the PSRAM ring is not there (health ring_refused): 0 none, 1 the free block leaves less than the floor, 2 the allocation failed.
enum { RING_WHY_NONE = 0, RING_WHY_FLOOR = 1, RING_WHY_ALLOC = 2 };
static uint8_t remoteTelemetryRingWhy = RING_WHY_NONE;
static uint8_t *remoteTelemetryRingHeap = nullptr;
static bool remoteTelemetryTaskStarted = false;

static void remoteTelemetryTask(void *);
static void remoteTelemetryStoreTask(void *);
static void remoteTelemetryIdentity();

static bool remoteTelemetryRingEnsure();

// The recorder itself: lock, first record, the staging slots, the task. Once.
static bool remoteTelemetryInitCore() {
  if (!remoteTelemetryBufs) {                              // TASK-2901 poc.19: PSRAM first, else the internal heap
    void *p = platformPsramAllocOnce(sizeof(RemoteTelemetryBufs));
    if (!p) p = heap_caps_malloc(sizeof(RemoteTelemetryBufs), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (!p) {
      DebugTf(PSTR("telemetry: no memory for the %u B buffers; off\r\n"), (unsigned)sizeof(RemoteTelemetryBufs));
      return false;
    }
    remoteTelemetryBufs = new (p) RemoteTelemetryBufs();
  }
  if (!remoteTelemetryStageCount) {                        // ADR-315 decision 2: staging in memory of its own, never the send buffer on a PSRAM board
    if (platformHasPsram()) {
      uint8_t *blk = (uint8_t *)platformPsramAllocOnce((size_t)REMOTE_TELEMETRY_STAGE * rtel::REC_MAX_BYTES);
      if (!blk) { DebugTln(F("telemetry: no PSRAM for the staging slots; off")); return false; }
      for (int i = 0; i < REMOTE_TELEMETRY_STAGE; i++) remoteTelemetryStage[i].buf = blk + (size_t)i * rtel::REC_MAX_BYTES;
      remoteTelemetryStageCount = REMOTE_TELEMETRY_STAGE;
    } else {
      remoteTelemetryStage[0].buf = remoteTelemetrySendBuf;      // no upload without PSRAM: the send buffer is free
      remoteTelemetryStageCount = 1;
    }
  }
  if (!remoteTelemetryRingLock) remoteTelemetryRingLock = platformMutexCreate();
  if (!remoteTelemetryLock) {
    remoteTelemetryLock = platformMutexCreate();
    remoteTelemetry.begin(remoteTelemetryNowUs() / 1000);
    remoteTelemetryIdentity();
  }
  // ADR-417: the store task before the telemetry task, so that only one of the two ever empties staging. Without room for its
  // stack in PSRAM it is not made: the telemetry task then empties staging between uploads, and health says so (store_stack_free 0).
  if (!remoteTelemetryTaskStarted && !remoteTelemetryBufs->storeTask && remoteTelemetryLock && remoteTelemetryRingLock && platformHasPsram()) {
    remoteTelemetryBufs->storeTask = platformTaskCreatePinnedPsramStackOnly(remoteTelemetryStoreTask, "telstore", REMOTE_TELEMETRY_STORE_STACK, nullptr, 1);
    if (!remoteTelemetryBufs->storeTask) DebugTln(F("telemetry: no store task (no PSRAM for its stack)"));
  }
  if (!remoteTelemetryTaskStarted) {
    // poc.23: the 10 KB stack in PSRAM (Robert 2026-11-19). The task writes no flash itself: the one config write
    // (blocked by the collection point) is handed to remoteTelemetryLoop() on the loop task.
    remoteTelemetryTaskStarted = platformTaskCreatePinnedPsramStack(remoteTelemetryTask, "telemetry", REMOTE_TELEMETRY_TASK_STACK, nullptr, 1);
    if (!remoteTelemetryTaskStarted) DebugTln(F("telemetry: task create failed"));
  }
  return remoteTelemetryLock && remoteTelemetryTaskStarted;
}

static const char *remoteTelemetryPauseWhy = nullptr;     // set just before a state change that pauses capture

// Capture runs while local recording is on or the collection point logs, once the clock is set (t0 and seq are epoch based).
// TASK-2901 poc.22: with the PSRAM queue it also runs before the first login and while the upload backs off, so a
// transient failure or a skipped attempt costs no data; a full queue still counts its losses (SEC_LOST in the next record).
static rtel::ClaimFlag remoteTelemetryUpdateClaim;   // M8: one task at a time through the check-then-set below
static void remoteTelemetryUpdateActive() {
  rtel::Claim claim(remoteTelemetryUpdateClaim);
  if (!claim.got()) return;                                // another task is in the transition; the next call re-evaluates
  // Robert 2026-11-20: while the upload is paused (backend unreachable, blocked, uid clash) capture goes on into the
  // ring; a full ring gives up its oldest record (RecRing::begin), it never stops
  // capture. Once the upload is back the ring drains oldest first, at most 30 a minute.
  const bool queued = platformHasPsram() && remoteTelemetryRingPsram && (remoteTelemetrySvc == SVC_PROBE || remoteTelemetrySvc == SVC_BACKOFF);
  bool want = (remoteTelemetryLocalOn || ((remoteTelemetrySvc == SVC_UP || queued) && !remoteTelemetryStopped)) && time(nullptr) >= 1700000000;
  if (want && !remoteTelemetryActive) {
    if (platformMutexLock(remoteTelemetryLock, 200)) {
      timeval tv;
      gettimeofday(&tv, nullptr);
      if (!remoteTelemetrySeqNext) remoteTelemetrySeqNext = (uint64_t)tv.tv_sec << 20;   // consecutive within a boot
      remoteTelemetry.begin(remoteTelemetryNowUs() / 1000);
      platformMutexUnlock(remoteTelemetryLock);
      remoteTelemetryActive = true;
      remoteTelemetryEvBoot();                           // TASK-1473: reset reason of this boot, once
      remoteTelemetryEvSession();                        // TASK-2901: session marker in real time + date marker
    }
  } else if (!want && remoteTelemetryActive) {
    // TASK-2901 (Robert 2026-11-19: signal back that the recording is paused): the last item before capture stops
    static const char *const why[] = {"probe", "up", "upload backs off", "uid enrolled with another secret", "upload off"};
    // Robert 2026-11-19 (final): a pause keeps the send queue as it is; it is delivered oldest first once the
    // collection point takes data again. The pause marker closes into the queue behind it.
    RemoteTelemetryEv e;
    e.u8(1);
    e.textz(remoteTelemetryPauseWhy ? remoteTelemetryPauseWhy : why[remoteTelemetrySvc < 5 ? remoteTelemetrySvc : 4]);
    e.send(rtel::EV_PAUSE);
    if (platformMutexLock(remoteTelemetryLock, 200)) {     // the pause marker closes into the queue
      remoteTelemetryCloseLocked(remoteTelemetryNowUs() / 1000);
      platformMutexUnlock(remoteTelemetryLock);
    }
    // TASK-2937: only a pause keeps the send queue; an off by the user dropped it (remoteTelemetryStop() says so next).
    DebugTf(PSTR("telemetry: capture paused (%s)%s\r\n"),
            remoteTelemetryPauseWhy ? remoteTelemetryPauseWhy : why[remoteTelemetrySvc < 5 ? remoteTelemetrySvc : 4],
            remoteTelemetrySvc == SVC_OFF ? "" : "; the ring is kept");
    remoteTelemetryPauseWhy = nullptr;
    remoteTelemetryActive = false;
  }
}

static void remoteTelemetryRingPut(void *, uint8_t b) { remoteTelemetryRing.byte(b); }

// Allocates the PSRAM ring once (ADR-263, ADR-315 decision 9) and creates its lock. The heap ring of a board without PSRAM
// belongs to a local recording (remoteTelemetryLocalStart). The ring comes before the recorder block and the TLS
// connection take their share (TASK-3031), so it is sized to what is left after the spare and the other users.
static bool remoteTelemetryRingEnsure() {
  if (!remoteTelemetryRingLock) remoteTelemetryRingLock = platformMutexCreate();
  if (!remoteTelemetryRingLock) return false;
  if (!platformHasPsram() || remoteTelemetryRingPsram) return true;
  const size_t big = heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM);
  const size_t reserve = (size_t)REMOTE_TELEMETRY_PSRAM_SPARE + REMOTE_TELEMETRY_RING_OTHERS;
  size_t cap = big > reserve ? big - reserve : 0;
  if (cap > REMOTE_TELEMETRY_RING_PSRAM) cap = REMOTE_TELEMETRY_RING_PSRAM;
  cap &= ~(size_t)15u;
  if (cap < REMOTE_TELEMETRY_RING_MIN) {
    remoteTelemetryRingWhy = RING_WHY_FLOOR;
    DebugTf(PSTR("telemetry: PSRAM largest block %u B leaves %u B for the ring, below the %u B floor; no ring\r\n"),
            (unsigned)big, (unsigned)cap, (unsigned)REMOTE_TELEMETRY_RING_MIN);
    return false;
  }
  uint8_t *mem = (uint8_t *)platformPsramAllocOnce(cap);
  if (!mem) { remoteTelemetryRingWhy = RING_WHY_ALLOC; return false; }
  if (!platformMutexLock(remoteTelemetryRingLock, 200)) return false;
  remoteTelemetryRingWhy = RING_WHY_NONE;
  remoteTelemetryRingPsram = mem;
  remoteTelemetryRingPsramCap = (uint32_t)cap;
  remoteTelemetryRing.init(mem, (uint32_t)cap);
  platformMutexUnlock(remoteTelemetryRingLock);
  DebugTf(PSTR("telemetry: %u KB ring in PSRAM (largest block %u KB)\r\n"), (unsigned)(cap / 1024), (unsigned)(big / 1024));
  return true;
}

// The next seq to be given (the newest + 1), read under the recorder lock (a 64-bit value on a 32-bit core). False when the
// lock is not free in 50 ms: the caller fails CLOSED and never substitutes a seq (0 would open the upload and the LAN window
// over every entry in the ring).
static bool remoteTelemetrySeqPeek(uint64_t &out) {
  if (!remoteTelemetryLock || !platformMutexLock(remoteTelemetryLock, 50)) return false;
  out = remoteTelemetrySeqNext;
  platformMutexUnlock(remoteTelemetryLock);
  return true;
}

// The upload cursor starts at the newest seq + 1, so nothing captured before the Yes is sent (ADR-302 decision 1, ADR-315
// decision 7); the ring is not cleared. False, with the cursor untouched, when a lock is not free.
static bool remoteTelemetryUpStartFresh() {
  if (!remoteTelemetryRingLock || !platformMutexLock(remoteTelemetryRingLock, 200)) return false;
  uint64_t next = 0;
  const bool ok = remoteTelemetrySeqPeek(next);
  if (ok) remoteTelemetryRing.upStart(next);
  platformMutexUnlock(remoteTelemetryRingLock);
  return ok;
}

// Moves one staged record into the ring, LZ-coded when that is smaller, exactly as it will be sent. Only the task that empties
// staging (ADR-417). A record that finds neither a user of the ring (upload on, local recording on) nor a ring is dropped here:
// after the user's Off nothing captured before it stays in memory (M6). A busy lock or a ring held by a download is no loss:
// the record stays in its slot and is tried again.
static rtel::StoreResult remoteTelemetryRingStore(rtel::Slot &q) {
  rtel::Buf cnt;
  cnt.initSink(remoteTelemetryCountPut, nullptr);
  rtel::lzEncode(q.buf, q.len, cnt, remoteTelemetryLz);
  const bool lz = cnt.n < q.len;
  const size_t n = lz ? cnt.n : q.len;
  rtel::StoreResult r = rtel::STORE_DISCARD;
  if (!platformMutexLock(remoteTelemetryRingLock, 200)) return rtel::STORE_RETRY;
  // Wanted is read before discard: a Start marks the slot first and then sets Wanted, so an old record never enters after it.
  if (remoteTelemetryRing.ready() && (remoteTelemetryWanted || remoteTelemetryLocalOn) && !q.discard) {
    if (!remoteTelemetryRing.begin(lz ? 5 : 4, (uint32_t)n, q.seq, q.t0, millis())) {   // a record always fits, so this is the download's pin
      r = rtel::STORE_RETRY;
    } else {
      if (lz) {
        rtel::Buf b;
        b.initSink(remoteTelemetryRingPut, nullptr);
        rtel::lzEncode(q.buf, q.len, b, remoteTelemetryLz);
      } else {
        for (size_t k = 0; k < q.len; k++) remoteTelemetryRing.byte(q.buf[k]);
      }
      remoteTelemetryRing.commit();
      r = rtel::STORE_DONE;
      __atomic_fetch_add(&remoteTelemetryAppendBytes, (uint32_t)n + rtel::RING_HDR, __ATOMIC_RELAXED);   // TASK-3516: the append rate
    }
    const uint32_t lost = remoteTelemetryRing.lostUnsent;   // unsent entries the ring evicted to make room (ADR-315 decision 5)
    if (lost) {
      remoteTelemetryRing.lostUnsent = 0;
      remoteTelemetryEvictedRecords += lost;
      __atomic_fetch_add(&remoteTelemetryRecordLossPending, lost, __ATOMIC_RELAXED);
    }
  }
  platformMutexUnlock(remoteTelemetryRingLock);
  return r;
}

// Staging to ring, oldest first (ADR-417). A slot is freed once its record is in the ring or given up on purpose. A record that
// could not be stored ends the round: a later one must not pass it, the upload reads forward only. False when a record waits
// for another try.
static bool remoteTelemetryDrainStage() {
  for (int guard = 0; guard < REMOTE_TELEMETRY_STAGE; guard++) {
    if (!platformMutexLock(remoteTelemetryLock, 200)) return false;
    rtel::Slot *q = rtel::stageTake(remoteTelemetryStage, remoteTelemetryStageCount);
    platformMutexUnlock(remoteTelemetryLock);
    if (!q) return true;
    const uint32_t t = micros();
    const rtel::StoreResult r = remoteTelemetryRingStore(*q);
    const uint32_t us = micros() - t;
    if (us > remoteTelemetryBufs->storeMaxUs) remoteTelemetryBufs->storeMaxUs = us;
    while (!platformMutexLock(remoteTelemetryLock, 200)) {}   // blocks, does not spin: without the lock the slot would stay taken
    rtel::stageGiveBack(*q, r);
    platformMutexUnlock(remoteTelemetryLock);
    if (r == rtel::STORE_RETRY) return false;
  }
  return true;
}

// TASK-3890, ADR-417: empties staging, also while an upload hangs. It opens no connection and writes no flash (its stack is in
// PSRAM), and it waits for nothing but the two locks. Four slots last about 12 s on the busiest unit, so 100 ms is soon enough.
static void remoteTelemetryStoreTask(void *) {
  for (;;) platformTaskDelay(remoteTelemetryDrainStage() ? 100 : 500);
}

uint8_t remoteTelemetryLocalStart() {
  if (remoteTelemetryLocalOn) return DIAG_START_ALREADY;
  if (!remoteTelemetryRingLock) remoteTelemetryRingLock = platformMutexCreate();
  // TASK-3350 (Robert, 2026-12-10 07:17: hard closed in firmware; ADR-302 PSRAM gate): without PSRAM the recorder is unavailable, also when the
  // heap would fit. Nothing is allocated before this refusal.
  if (!platformHasPsram()) return remoteTelemetryLocalLastStart = DIAG_REFUSED_NO_PSRAM;
  uint8_t *mem = nullptr;
  uint32_t cap = 0;
  if (platformHasPsram()) {
    // TASK-3031: on PSRAM the ring first, so the recorder block and the TLS spare come out of what it leaves (.63, f74dba3).
    // The PSRAM ring is allocated once and is also the upload's outage buffer (ADR-315).
    if (!remoteTelemetryRingEnsure()) return remoteTelemetryLocalLastStart = DIAG_REFUSED_ALLOC;
    mem = remoteTelemetryRingPsram;
    cap = remoteTelemetryRingPsramCap;
    if (!mem) return remoteTelemetryLocalLastStart = DIAG_REFUSED_ALLOC;
    if (!remoteTelemetryInitCore()) return remoteTelemetryLocalLastStart = DIAG_REFUSED_ALLOC;
  } else {
    // Without PSRAM the recorder first, the ring after it: a refused start then holds no ring.
    if (!remoteTelemetryInitCore()) return remoteTelemetryLocalLastStart = DIAG_REFUSED_ALLOC;
    mem = (uint8_t *)malloc(REMOTE_TELEMETRY_RING_HEAP);
    cap = REMOTE_TELEMETRY_RING_HEAP;
    if (!mem) return remoteTelemetryLocalLastStart = DIAG_REFUSED_ALLOC;
    remoteTelemetryRingHeap = mem;
  }
  if (!platformMutexLock(remoteTelemetryRingLock, 200)) {
    if (remoteTelemetryRingHeap) { free(remoteTelemetryRingHeap); remoteTelemetryRingHeap = nullptr; }
    return remoteTelemetryLocalLastStart = DIAG_REFUSED_ALLOC;
  }
  uint64_t from = 0;
  if (!remoteTelemetrySeqPeek(from)) {                     // fail closed: a window from a guessed seq serves upload-only entries (decision 6)
    platformMutexUnlock(remoteTelemetryRingLock);
    if (remoteTelemetryRingHeap) { free(remoteTelemetryRingHeap); remoteTelemetryRingHeap = nullptr; }
    return remoteTelemetryLocalLastStart = DIAG_REFUSED_ALLOC;
  }
  // ADR-315 decision 8: a ring that holds unsent records for the upload is not re-initialised by a local recording.
  if (!remoteTelemetryRing.upOn || !platformHasPsram()) remoteTelemetryRing.init(mem, cap);
  remoteTelemetryRing.localStart(from);                    // the download serves this recording only (decision 6)
  remoteTelemetryLocalLost = 0;
  platformMutexUnlock(remoteTelemetryRingLock);
  remoteTelemetryLocalOn = true;
  DebugTf(PSTR("telemetry: local recording on, %u KB ring in %s\r\n"), (unsigned)(cap / 1024),
          remoteTelemetryRingPsram && mem == remoteTelemetryRingPsram ? "PSRAM" : "heap");
  return remoteTelemetryLocalLastStart = DIAG_START_OK;
}

bool remoteTelemetryLocalStop() {
  if (!remoteTelemetryRingLock) { remoteTelemetryLocalOn = false; return true; }   // nothing was ever started: nothing to stop
  if (!platformMutexLock(remoteTelemetryRingLock, 200)) return false;   // nothing changes: still on, the caller can retry
  remoteTelemetryLocalOn = false;
  uint8_t *toFree = remoteTelemetryRingHeap;
  remoteTelemetryRingHeap = nullptr;
  if (toFree) {
    remoteTelemetryRing.init(nullptr, 0);
  } else {                                            // a PSRAM ring keeps its records; the window closes with the last seq
    uint64_t next = 0, last = 0;
    if (remoteTelemetrySeqPeek(next)) last = next ? next - 1 : 0;
    else if (!remoteTelemetryRing.newestSeq(last)) last = 0;   // the ring's own newest entry: a window never closes wider than what was written
    remoteTelemetryRing.localStop(last);
  }
  platformMutexUnlock(remoteTelemetryRingLock);
  if (toFree) free(toFree);
  DebugTln(F("telemetry: local recording off"));
  return true;
}

void remoteTelemetryHealthRead(RemoteTelemetryHealth &h) {   // TASK-2901 poc.21, for /api/v2/health
  h.enabled = remoteTelemetrySvc != SVC_OFF;
  h.svc = (uint8_t)remoteTelemetrySvc;
  h.capturing = remoteTelemetryActive;
  h.connects = remoteTelemetryConnects;
  h.connectFails = remoteTelemetryConnectFails;
  h.heapSkips = remoteTelemetryHeapSkips;
  h.sent = remoteTelemetrySent;
  h.failed = remoteTelemetryFailed;
  h.duplicates = remoteTelemetryDuplicates;
  h.lastStatus = remoteTelemetryLastStatus;
  h.connHeap = remoteTelemetryConnHeap;
  h.connBlock = remoteTelemetryConnBlock;
  h.connPsram = remoteTelemetryConnPsram;
  h.failHeap = remoteTelemetryFailHeap;
  h.failBlock = remoteTelemetryFailBlock;
  h.evicted = remoteTelemetryEvictedRecords;
  h.dropped = remoteTelemetryDroppedRecords;
  const int32_t storeFree = remoteTelemetryBufs && remoteTelemetryBufs->storeTask ? platformIpcStackHighWater("telstore") : 0;   // ADR-417
  h.storeStackFree = storeFree > 0 ? (uint32_t)storeFree : 0;
  h.storeMaxUs = remoteTelemetryBufs ? remoteTelemetryBufs->storeMaxUs : 0;
  h.refusedLost = remoteTelemetryRefusedLost;                // TASK-3363
  h.tlsRefused = remoteTelemetryTlsRefused;
  strlcpy(h.id, remoteTelemetryUid, sizeof(h.id));   // TASK-3010; TASK-3833: made at boot, empty only when NVS fails
  h.ringWhy = remoteTelemetryRingWhy;
  h.stopped = remoteTelemetryStopped;
  h.blocked = remoteTelemetryBlockedNow;
  h.pollMinutes = (uint32_t)(REMOTE_TELEMETRY_REFRESH_MS / 60000UL);
  h.ringCap = remoteTelemetryRing.cap;                      // ADR-315 decision 12: replaces queue_slots
  h.ringEntries = h.ringUnsent = 0;
  if (remoteTelemetryRingLock && platformMutexTryLock(remoteTelemetryRingLock)) {
    h.ringEntries = remoteTelemetryRing.entries;
    h.ringUnsent = remoteTelemetryRing.unsentCount();
    platformMutexUnlock(remoteTelemetryRingLock);
  }
  h.optin = rtel::effectiveOptin(remoteTelemetryOptIn(), platformHasPsram());   // TASK-2937: 0 off, 1 on, 2 never asked; TASK-3214: off without PSRAM
  h.ask = remoteTelemetryAsk();                             // TASK-3092 (ADR-299)
  h.consentVer = remoteTelemetryConsentVersion();           // ADR-302 decision 1: 0 = never agreed
  h.consentAt = remoteTelemetryConsentEpoch();              // unix seconds of that Yes, 0 = unknown
  h.lostLock = __atomic_load_n(&remoteTelemetryLostBy[LOSE_LOCK], __ATOMIC_RELAXED);   // TASK-3092: lost items by reason
  h.lostFull = __atomic_load_n(&remoteTelemetryLostBy[LOSE_FULL], __ATOMIC_RELAXED);
  h.lostCut = __atomic_load_n(&remoteTelemetryLostBy[LOSE_CUT], __ATOMIC_RELAXED);
  h.locSyncFail = remoteTelemetryLoc.failCount;              // TASK-3341 (ADR-337): location PATCHes the collection point refused
  h.psram = platformHasPsram();
}

void remoteTelemetryLocalStatusRead(RemoteTelemetryLocalStatus &st) {
  st.active = remoteTelemetryLocalOn;
  st.lastStart = remoteTelemetryLocalLastStart;
  st.psram = platformHasPsram();
  st.exact = remoteTelemetryRingLock && platformMutexTryLock(remoteTelemetryRingLock);
  uint32_t wBytes = 0;
  st.entries = 0;
  if (remoteTelemetryRing.ready()) remoteTelemetryRing.windowStats(st.entries, wBytes);   // the local window only (ADR-315 decision 6)
  st.capBytes = remoteTelemetryRing.cap;
  st.dropped = remoteTelemetryRing.evicted + remoteTelemetryLocalLost;
  uint64_t o = 0, nw = 0;
  st.hasData = remoteTelemetryRing.ready() && remoteTelemetryRing.windowRange(o, nw);
  st.oldest = o;
  st.newest = nw;
  if (st.exact) platformMutexUnlock(remoteTelemetryRingLock);
}

// One chunk of the download (async_tcp): never waits for the lock. DIAG_FILL_TRY_AGAIN when busy, 0 at the end.
size_t remoteTelemetryLocalFill(rtel::RingCursor &c, uint8_t *buf, size_t cap) {
  if (!remoteTelemetryRingLock) return 0;
  if (!platformMutexTryLock(remoteTelemetryRingLock)) return DIAG_FILL_TRY_AGAIN;
  size_t n = remoteTelemetryRing.ready() ? rtel::ringFill(remoteTelemetryRing, c, buf, cap, millis()) : 0;
  if (!n) rtel::ringFillDone(remoteTelemetryRing);
  platformMutexUnlock(remoteTelemetryRingLock);
  return n;
}

const char *remoteTelemetryUidText() { return remoteTelemetryUid; }

// ---------------------------------------------------------------- service state

// Stops the upload side's capture (local recording keeps capturing). The open record closes into staging and so into the ring.
static void remoteTelemetryPause(bool keep) {
  (void)keep;                                           // a pause always keeps the ring, the cursor and the held copy (ADR-315 decision 7)
  if (platformMutexLock(remoteTelemetryLock, 200)) {
    remoteTelemetryCloseLocked(remoteTelemetryNowUs() / 1000);
    platformMutexUnlock(remoteTelemetryLock);
  }
}

// TASK-2901 (Robert 2026-11-19: "signal back that the recording is paused"): capture no longer stops while the upload
// waits, so the stream marks the upload state itself: EV_PAUSE 2 = upload paused (with the reason), 0 = resumed.
// Once per change.
static bool remoteTelemetryUploadPaused = false;
static void remoteTelemetryEvUploadPause(bool paused, const char *why) {
  if (paused == remoteTelemetryUploadPaused) return;
  remoteTelemetryUploadPaused = paused;
  RemoteTelemetryEv e;
  e.u8(paused ? 2 : 0);
  e.textz(why);
  e.send(rtel::EV_PAUSE);
}

// TASK-3213: the stop and the resume always write their marker, whatever the shared pause latch says (a stop learnt during a
// backoff finds it set, and the Resume after a login would clear it while the unit is still stopped). The latch follows them.
static void remoteTelemetryEvStop(bool stopped, const char *why) {
  remoteTelemetryUploadPaused = stopped;
  RemoteTelemetryEv e;
  e.u8(stopped ? 2 : 0);
  e.textz(why);
  e.send(rtel::EV_PAUSE);
}

// The record's stopped flag changed (read at a login or a refresh; the task loop applies it every 500 ms while the upload
// is up). Blocked beats stopped: the block clears the record and applies it before it pauses, so a stop ends through the
// resume path below and its skip window holds (Robert 2026-12-03, Q2 A).
static void remoteTelemetryApplyStop() {
  const bool want = remoteTelemetryRemote.stopped && remoteTelemetryWanted;
  if (want == remoteTelemetryStopped) return;
  if (want) {
    // The boundary is read first. When the recorder lock is busy nothing changes and the next call tries again: a boundary of 0
    // would make the resume skip every record from before the stop, which are kept and sent (Robert 2026-12-03, Q1 A).
    uint64_t before = 0;
    if (!remoteTelemetrySeqPeek(before)) return;
    remoteTelemetryStopped = true;
    remoteTelemetryEvStop(true, "stopped by the collection point");
    remoteTelemetryPauseWhy = "stopped by the collection point";
    remoteTelemetryUpdateActive();                       // closes the capture with a pause marker unless a local recording keeps it on
    if (remoteTelemetryActive && platformMutexLock(remoteTelemetryLock, 200)) {   // the record that was open belongs before the stop
      remoteTelemetryCloseLocked(remoteTelemetryNowUs() / 1000);
      platformMutexUnlock(remoteTelemetryLock);
    }
    uint64_t s = 0;
    if (!remoteTelemetrySeqPeek(s)) s = before;          // after the marker; if that read fails the first one stays (never later than the true boundary: a stopped record is still never sent)
    remoteTelemetryStopSeq = s;
    DebugTln(F("telemetry: stopped by the collection point; nothing is captured or sent until it is cleared"));
    return;
  }
  uint64_t now = 0;
  if (!remoteTelemetrySeqPeek(now)) return;               // fail closed: stay stopped, the next call tries again
  if (!remoteTelemetryRingLock || !platformMutexLock(remoteTelemetryRingLock, 200)) return;
  remoteTelemetryRing.upSkip(remoteTelemetryStopSeq, now);   // what a local recording captured meanwhile is never sent
  platformMutexUnlock(remoteTelemetryRingLock);
  remoteTelemetryStopped = false;
  remoteTelemetryUpdateActive();
  if (remoteTelemetryBlockedNow) remoteTelemetryUploadPaused = false;   // blocked beats stopped: no resume is claimed, the block writes its own marker
  else remoteTelemetryEvStop(false, "upload resumed after a stop");
  DebugTln(F("telemetry: stop cleared by the collection point; capture and upload resume"));
}

static void remoteTelemetryResume() {
  if (!remoteTelemetryWanted) return;                  // TASK-2937: switched off while a login was on the wire
  // TASK-3516, ADR-353 rule 3: a login 200 does not reset the backoff step; only a stored record does (remoteTelemetryUploadDone),
  // so a collection point whose login works while its batch route fails lets the wait climb.
  remoteTelemetryBlockedNow = false;
  remoteTelemetrySvc = SVC_UP;
  remoteTelemetryUpdateActive();
  if (!remoteTelemetryStopped) remoteTelemetryEvUploadPause(false, "upload resumed");   // a stopped unit stays paused until the flag is cleared
  DebugTf(PSTR("telemetry: logging as %s\r\n"), remoteTelemetryUid);
}

// TASK-3516, ADR-353 rule 5: one generator per unit for every backoff wait, seeded at the first wait after boot (the radio
// usually runs by then) from the factory MAC and one hardware random value. The state lives only here: never stored, sent
// or printed, and never the telemetry id (that is SHA-256 of the MAC with a secret, TASK-3010).
static uint32_t remoteTelemetryRng = 0;
static uint32_t remoteTelemetryRandom() {
  if (!remoteTelemetryRng) {
    uint8_t mac[6];
    platformGetMacAddress(mac);
    remoteTelemetryRng = rtel::prngSeed(mac, platformHardwareRandom());
    memset(mac, 0, sizeof(mac));
  }
  return rtel::prngNext(remoteTelemetryRng);
}

// o is what the collection point answered (ADR-353 rule 2): only a silent service (OUT_DOWN: no answer, timeout, 429, 5xx) may
// back off up to half the buffer time; an answer (401, 403, 400, a maintainer pause or stop at the gate), a uid clash (maxWait)
// and a unit that is stopped or blocked keep the 15 minute cap, so a resume or an unblock is seen within 15 minutes.
// refusedWait (ADR-418): the wait after a refused record, in ms. It has its own two steps, so it leaves the backoff step alone.
static void remoteTelemetryBackoff(const __FlashStringHelper *why, bool maxWait, rtel::Outcome o = rtel::OUT_DOWN, uint32_t refusedWait = 0) {
  if (!remoteTelemetryWanted) return;                  // TASK-2937: switched off meanwhile: no backoff, no capture
  remoteTelemetryPause(true);
  const bool skipped = remoteTelemetryLastSkipped && !maxWait && !refusedWait;   // poc.22: low local heap, not a server failure
  remoteTelemetryLastSkipped = false;
  // an unreachable backend: up to 15 min between attempts (Robert); a block too (remoteTelemetryBlocked, TASK-3213 P6)
  const bool silent = !maxWait && o == rtel::OUT_DOWN && !remoteTelemetryStopped && !remoteTelemetryBlockedNow;
  const uint32_t cap = silent ? remoteTelemetryCapMs() : rtel::BACKOFF_MAX_MS;
  uint32_t wait = refusedWait ? refusedWait
                : maxWait ? rtel::backoffMs(remoteTelemetryBackoffStep, remoteTelemetryRandom(), cap)
                : skipped ? REMOTE_TELEMETRY_SKIP_RETRY_MS
                          : rtel::backoffMs(remoteTelemetryBackoffStep, remoteTelemetryRandom(), cap);
  if (!skipped && !refusedWait && remoteTelemetryBackoffStep < 255) remoteTelemetryBackoffStep++;
  remoteTelemetryNextProbe = millis() + wait;
  remoteTelemetrySvc = SVC_BACKOFF;                       // also a uid clash: capture goes on into the queue
  remoteTelemetryUpdateActive();
  if (!skipped) remoteTelemetryEvUploadPause(true, (const char *)why);
  DebugTf(PSTR("telemetry: %s; %s, next attempt in %u s\r\n"), skipped ? "heap low" : (const char *)why,
          remoteTelemetryActive ? "capture goes on (queued)" : "capture paused", (unsigned)(wait / 1000));
}

static volatile bool remoteTelemetryCfgWritePending = false;
static void remoteTelemetryWriteConfig() {
  File f = LittleFS.open("/telemetry.cfg", "w");
  if (!f) return;
  f.printf_P(PSTR("enabled=%d\nhost=%s\nport=%u\n"), remoteTelemetryCfg.enabled ? 1 : 0, remoteTelemetryCfg.host, (unsigned)remoteTelemetryCfg.port);
  f.close();
}

// TASK-2901 (Robert 2026-11-19): the collection point can never turn remote telemetry off. "blocked" is only learnt from
// the reply to a delivery attempt and is handled like any delivery that does not get through: capture goes on into the
// send queue, the next attempt follows after the spread backoff (15 min cap, also while paused: TASK-3213 P6, ADR-317
// part A), nothing is thrown away, and /telemetry.cfg stays as the user set it on the device. Once the block is
// lifted the next attempt logs in, the queue goes out oldest first and capture resumes.
static void remoteTelemetryBlocked() {
  if (!remoteTelemetryWanted) return;                  // TASK-2937: switched off meanwhile: no backoff, no capture
  remoteTelemetryBlockedNow = true;
  remoteTelemetryRemote = {rtel::RM_DEFAULT, 0, 0, false};   // any central telemetry mode ends with it, and a stop (blocked beats stopped)
  remoteTelemetryApplyRemote();
  remoteTelemetryPause(true);                              // the open record joins the queue
  // a pause (the block) backs off to at most 15 min, spread at random (TASK-3213 P6; was 60 min)
  remoteTelemetryNextProbe = millis() + rtel::backoffMs(remoteTelemetryBackoffStep, remoteTelemetryRandom(), rtel::BACKOFF_PAUSE_MAX_MS);
  if (remoteTelemetryBackoffStep < 255) remoteTelemetryBackoffStep++;
  remoteTelemetrySvc = SVC_BACKOFF;                       // capture goes on into the queue; full = oldest out
  remoteTelemetryUpdateActive();
  remoteTelemetryEvUploadPause(true, "blocked by the collection point");
  DebugTf(PSTR("telemetry: %s is blocked by the collection point; next attempt in %u min, capture %s\r\n"), remoteTelemetryUid,
          (unsigned)((remoteTelemetryNextProbe - millis()) / 60000), remoteTelemetryActive ? "goes on (queued)" : "paused");
}

// From loop(): flash writes the telemetry task may not do itself (its stack is in PSRAM, poc.23).
// TASK-2901 (Robert 2026-11-19): a full snapshot of the settings once a day (at local midnight) and at every session
// start; a change between snapshots already goes out as it happens (remoteTelemetryEvSetting from settingStuff.ino).
// Read on the loop task: the telemetry task has a PSRAM stack and must not touch the flash. Secrets are redacted as
// for a change (diagRedactSetting). The snapshot sits between EV_SETTING "_snapshot"="begin" and "_snapshot"="end N".
static void remoteTelemetrySettingsSnapshot() {
  File f = LittleFS.open(SETTINGS_FILE, "r");
  if (!f) return;
  remoteTelemetryEvSetting("_snapshot", "begin");
  char line[192], key[64], val[REMOTE_TELEMETRY_EV_TEXT_MAX + 1];
  unsigned n = 0;
  size_t len;
  bool cut;
  // M7: a line longer than the buffer is read to its end (rtel::snapshotReadLine); its tail is never parsed as the next key.
  rtel::SnapshotLocation loc;   // TASK-3341 (ADR-336): the file holds both location pairs, the snapshot reports one
  while (rtel::snapshotReadLine([&f]() { return f.read(); }, line, sizeof(line), len, cut)) {
    if (!rtel::snapshotParseLine(line, cut, key, sizeof(key), val, sizeof(val))) continue;
    if (loc.hold(key, val)) continue;
    remoteTelemetryEvSetting(key, val);
    n++;
  }
  n += loc.release([](const char *k, const char *v) { remoteTelemetryEvSetting(k, v); });
  f.close();
  char end[16];
  snprintf_P(end, sizeof(end), PSTR("end %u"), n);
  remoteTelemetryEvSetting("_snapshot", end);
}

// ---------------------------------------------------------------- TASK-2937: the user's opt-in (Robert 2026-11-20)
//
// One NVS key, namespace "telemetry", key "optin" (u8): absent = never asked, 0 = off, 1 = on. NVS, not settings.ini,
// so the choice survives a settings reset and a filesystem flash; only a full flash erase clears it (then the
// onboarding asks again). Default off: without the key nothing connects, enrolls or captures. Off after on: every
// connection stops (at most the one upload already on the wire completes), the send queue and the open record are
// dropped, so a later "on" never sends data from before the "off". /telemetry.cfg only overrides the host (bench).
static const char REMOTE_TELEMETRY_DEFAULT_HOST[] = "telemetry.vandenbreemen.net";
// Unix seconds, or 0 while the clock is not set (before NTP).
static uint32_t remoteTelemetryEpochNow() {
  const time_t t = time(nullptr);
  return t > 1700000000 ? (uint32_t)t : 0u;
}
// ---- optin state begin (TASK-3092, ADR-299) ----
static int8_t remoteTelemetryOptInCache = -1;              // -1 not read yet; else 0 off, 1 on, 2 never asked
static uint8_t remoteTelemetryOffSrc = rtel::OFFSRC_NONE;  // who switched it off: 0 nobody/older firmware, 1 the dialog, 2 Settings (NVS telemetry/offsrc)
static char remoteTelemetryOffRel[rtel::RELEASE_ID_MAX] = "";   // the release that ran when it was switched off in Settings (NVS telemetry/offrel)
static uint8_t remoteTelemetryConsentVer = 0;              // the consent text version the user agreed to; 0 = never (NVS telemetry/consent_ver)
static uint32_t remoteTelemetryConsentAt = 0;              // unix seconds of that Yes; 0 = unknown (NVS telemetry/consent_at)
static rtel::OptInMailbox remoteTelemetryOptInMail;   // S9: set by the REST handler (source and value as one word), applied on the loop task
uint8_t g_remoteTelemetryPostSource = rtel::OFFSRC_SETTINGS;

#define RTEL_STR2(x) #x
#define RTEL_STR(x) RTEL_STR2(x)
// The release is the version without the build suffix: "2.0.0-beta.433", a stable build "2.0.0" (ADR-299).
static void remoteTelemetryReleaseId(char out[rtel::RELEASE_ID_MAX]) {
#ifdef _VERSION_PRERELEASE
  rtel::releaseId(out, _SEMVER_CORE, RTEL_STR(_VERSION_PRERELEASE));
#else
  rtel::releaseId(out, _SEMVER_CORE, "");
#endif
}

uint8_t remoteTelemetryOptIn() {
  if (remoteTelemetryOptInCache < 0) {
    Preferences prefs;
    int8_t v = 2;
    if (prefs.begin("telemetry", true)) {
      if (prefs.isKey("optin")) v = prefs.getUChar("optin", 0) ? 1 : 0;
      if (prefs.isKey("offsrc")) remoteTelemetryOffSrc = prefs.getUChar("offsrc", 0);
      if (prefs.isKey("offrel")) prefs.getString("offrel", remoteTelemetryOffRel, sizeof(remoteTelemetryOffRel));
      if (prefs.isKey("consent_ver")) remoteTelemetryConsentVer = prefs.getUChar("consent_ver", 0);   // ADR-302 decision 1
      if (prefs.isKey("consent_at")) remoteTelemetryConsentAt = prefs.getULong("consent_at", 0);
      prefs.end();
    }
    remoteTelemetryOptInCache = v;
  }
  return (uint8_t)remoteTelemetryOptInCache;
}

bool remoteTelemetryAsk() {
  char cur[rtel::RELEASE_ID_MAX];
  remoteTelemetryReleaseId(cur);
  // optin first, on its own line: remoteTelemetryOptIn() loads offsrc and offrel from NVS the first time, and the order in which
  // the arguments of one call are evaluated is not defined (GCC often goes right to left).
  // ADR-302 decision 1: opted in under an older consent text (or none): ask again, once; until then nothing is sent.
  const uint8_t optin = remoteTelemetryOptIn();
  return rtel::askNow(platformHasPsram(), optin, remoteTelemetryOffSrc, remoteTelemetryOffRel, cur) ||
         rtel::askAgainForConsent(platformHasPsram(), optin, remoteTelemetryConsentVer);
}

uint8_t remoteTelemetryConsentVersion() { (void)remoteTelemetryOptIn(); return remoteTelemetryConsentVer; }
uint32_t remoteTelemetryConsentEpoch() { (void)remoteTelemetryOptIn(); return remoteTelemetryConsentAt; }
bool remoteTelemetryConsentPostOk(bool on, int32_t postedVersion) { return rtel::consentPostOk(on, postedVersion); }

// A Yes is stored with the version of the consent text and the time (ADR-302 decision 1). Switching off keeps both.
static void remoteTelemetryStoreConsent() {
  Preferences prefs;
  const uint32_t at = remoteTelemetryEpochNow();
  if (prefs.begin("telemetry", false)) {
    prefs.putUChar("consent_ver", rtel::CONSENT_VER_CURRENT);
    prefs.putULong("consent_at", at);
    prefs.end();
  }
  remoteTelemetryConsentVer = rtel::CONSENT_VER_CURRENT;
  remoteTelemetryConsentAt = at;
}

void remoteTelemetryRequestOptIn(bool on, uint8_t source) {
  if (on && !platformHasPsram()) return;                    // ADR-299: REST cannot create "on but not running"
  remoteTelemetryOptInMail.post(source, on);
}
// ---- optin state end ----

// M6 (flip review 2026-12-02): both the off and the on of the upload forget what was captured so far: the recorder starts a
// fresh record and, unless a local recording needs them, the staged records are freed. Without it Start() kept up to ~60 s
// that was captured before the consent and uploaded it after the Yes. The ring itself is handled by Start (the cursor) and
// Stop (cleared when no local recording ran) (ADR-315 decision 7).
static void remoteTelemetryDropCaptured() {
  if (remoteTelemetryLock && platformMutexLock(remoteTelemetryLock, 500)) {
    if (!remoteTelemetryLocalOn)
      rtel::stageDiscardAll(remoteTelemetryStage, remoteTelemetryStageCount);   // ADR-417: a slot in use is only marked
    if (remoteTelemetryBufs) remoteTelemetry.begin(remoteTelemetryNowUs() / 1000);
    platformMutexUnlock(remoteTelemetryLock);
  }
}

static volatile bool remoteTelemetryStartRetry = false;   // a start that could not set its upload cursor is tried again by the loop
static void remoteTelemetryStart() {
  if (!platformHasPsram()) { DebugTln(F("telemetry: remote telemetry upload needs a board with PSRAM; off")); return; }
  if (remoteTelemetrySvc != SVC_OFF) return;
  if (!rtel::consentCurrent(remoteTelemetryConsentVer)) { DebugTln(F("telemetry: no consent for the current text version; nothing is sent")); return; }   // ADR-302 decision 1
  if (!remoteTelemetryRingEnsure()) { DebugTln(F("telemetry: no PSRAM ring; off")); return; }   // ring first (TASK-3031), ADR-315 decision 9
  if (!remoteTelemetryInitCore()) return;
  remoteTelemetryDropCaptured();                           // M6: nothing captured before the Yes is uploaded after it (the open record, staging)
  remoteTelemetryWanted = true;
  if (!remoteTelemetryUpStartFresh()) {                    // fail closed: no cursor, no upload; the loop retries (ADR-315 decision 7)
    remoteTelemetryWanted = false;
    remoteTelemetryStartRetry = true;
    DebugTln(F("telemetry: no upload cursor yet (a lock is busy); retrying"));
    return;
  }
  remoteTelemetryStartRetry = false;
  rtel::locBump(remoteTelemetryLoc);                       // ADR-337 decision 2: switching on counts as a location change, the first sync sends the current one
  remoteTelemetryBackoffStep = 0;
  remoteTelemetrySvc = SVC_PROBE;                          // the upload starts after the first login says it may
  remoteTelemetryNextProbe = millis();
  DebugTf(PSTR("telemetry: on, %s:%u as %s, %u KB ring, heap %u, block %u\r\n"), remoteTelemetryCfg.host,
          (unsigned)remoteTelemetryCfg.port, remoteTelemetryUid, (unsigned)(remoteTelemetryRing.cap / 1024), (unsigned)platformFreeHeap(),
          (unsigned)platformMaxFreeBlock());
}

static void remoteTelemetryStop() {
  remoteTelemetryWanted = false;
  remoteTelemetryStartRetry = false;
  remoteTelemetrySvc = SVC_OFF;
  remoteTelemetryDropCaptured();                           // nothing from before the off
  if (remoteTelemetryRingLock && platformMutexLock(remoteTelemetryRingLock, 200)) {
    remoteTelemetryRing.upStop();                          // the reader stops and its held copy goes (decision 7)
    if (!remoteTelemetryRing.winSet && remoteTelemetryRing.ready())
      remoteTelemetryRing.init(remoteTelemetryRing.m, remoteTelemetryRing.cap);   // no local recording ran: forget what was captured
    platformMutexUnlock(remoteTelemetryRingLock);
  }
  remoteTelemetryToken[0] = 0;
  remoteTelemetryUploadPaused = false;
  remoteTelemetryStopped = false;                          // TASK-3213: the user's Off forgets the collection point's stop and block;
  remoteTelemetryBlockedNow = false;                       // a later Yes reads the record again at its first login
  remoteTelemetryRemote.stopped = false;
  remoteTelemetryUpdateActive();
  DebugTln(F("telemetry: off by the user; captured data forgotten, nothing is sent"));
}

// ---- optin apply begin (TASK-3092, ADR-299) ----
static void remoteTelemetryApplyOptIn(bool on, uint8_t source) {
  // A write that does not change the state does nothing: a Save in Settings that sends remotetelemetry=false again must not
  // turn a final No of the dialog (offsrc 1) into a Settings switch-off that is asked again after the next release.
  // ADR-302 decision 1: opted in under an older consent text, the user answers Yes again: the consent is renewed, the state stays.
  if (on && remoteTelemetryOptIn() == 1 && !rtel::consentCurrent(remoteTelemetryConsentVer)) {
    remoteTelemetryStoreConsent();
    remoteTelemetryStart();
    return;
  }
  if (remoteTelemetryOptIn() == (on ? 1 : 0)) return;
  if (on) remoteTelemetryStoreConsent();                    // the Yes and the text version it was given for, before the upload may start
  uint8_t offsrc = rtel::OFFSRC_NONE;
  char offrel[rtel::RELEASE_ID_MAX] = "";
  if (!on) {
    offsrc = (source == rtel::OFFSRC_PROMPT) ? rtel::OFFSRC_PROMPT : rtel::OFFSRC_SETTINGS;
    if (offsrc == rtel::OFFSRC_SETTINGS) remoteTelemetryReleaseId(offrel);
  }
  Preferences prefs;
  if (prefs.begin("telemetry", false)) {
    prefs.putUChar("offsrc", offsrc);
    prefs.putString("offrel", offrel);
    prefs.putUChar("optin", on ? 1 : 0);
    prefs.end();
  }
  strlcpy(remoteTelemetryOffRel, offrel, sizeof(remoteTelemetryOffRel));   // before optin: ask() never sees a half state
  remoteTelemetryOffSrc = offsrc;
  remoteTelemetryOptInCache = on ? 1 : 0;
  if (on) remoteTelemetryStart(); else remoteTelemetryStop();
}

// The loop task applies what the REST handler asked for (remoteTelemetryRequestOptIn).
static void remoteTelemetryApplyPendingOptIn() {
  uint8_t src;
  bool on;
  if (remoteTelemetryOptInMail.take(src, on)) remoteTelemetryApplyOptIn(on, src);
}
// ---- optin apply end ----

// ---- reset id begin (ADR-302, otgw-dev 2026-11-27) ----
// The user asks for a new telemetry ID: the NVS salt and the login secret are dropped and made again, so the ID changes. Only while
// telemetry is off (a running upload would go on sending under the old ID). The old device record on the collection point is
// orphaned; its records and the device record go with the 30-day retention. Applied on the loop task, like the opt-in.
static volatile bool remoteTelemetryResetIdPending = false;
bool remoteTelemetryRequestResetId() {
  if (remoteTelemetryOptIn() == 1) return false;
  remoteTelemetryResetIdPending = true;
  return true;
}
static void remoteTelemetryApplyResetId() {
  if (!remoteTelemetryResetIdPending) return;
  remoteTelemetryResetIdPending = false;
  if (remoteTelemetryOptIn() == 1) return;
  // TASK-3835: first the registered release, then the ID. A power cut in between registers the old ID once more; the other way round
  // a new ID would count as registered, and the page would not register it until the next version.
  if (statshare::forgetReported() != ESP_OK) {
    DebugTln(F("telemetry: id not reset, the registered release could not be cleared"));
    return;
  }
  Preferences prefs;
  bool removed = false;
  if (prefs.begin("telemetry", false)) {
    removed = prefs.remove("idsalt");
    if (removed) prefs.remove("secret");                   // TASK-3833: an ID that stays keeps its secret, else the next login is refused
    prefs.end();
  }
  remoteTelemetryIdentity();
  if (!removed) { DebugTln(F("telemetry: id not reset, the store cannot be written")); return; }
  DebugTln(F("telemetry: id reset by the user; the old device record stays on the server until the retention deletes it"));
}
// ---- reset id end ----

void remoteTelemetryLoop() {
  { const bool force = remoteTelemetryDateForce; remoteTelemetryDateForce = false; remoteTelemetryEvDateIfNew(force); }   // S9: loop task only (AceTime)
  static uint32_t ssidAt = 0;
  if (remoteTelemetryLock && (!ssidAt || millis() - ssidAt >= 10000u)) {   // TASK-2937: the SSID to mask
    ssidAt = millis() | 1u;
    char s[sizeof(remoteTelemetrySsid)] = "";
    wifi_ap_record_t ap;                          // no Arduino String: nothing on the internal heap every 10 s
    if (isNetworkUp() && esp_wifi_sta_get_ap_info(&ap) == ESP_OK) strlcpy(s, (const char *)ap.ssid, sizeof(s));
    if (s[0] && strcmp(s, remoteTelemetrySsid) && platformMutexLock(remoteTelemetryLock, 50)) {
      strlcpy(remoteTelemetrySsid, s, sizeof(remoteTelemetrySsid));
      platformMutexUnlock(remoteTelemetryLock);
    }
    if (strcmp(settings.sHostname, remoteTelemetryHost) && platformMutexLock(remoteTelemetryLock, 50)) {   // TASK-3010
      strlcpy(remoteTelemetryHost, settings.sHostname, sizeof(remoteTelemetryHost));
      platformMutexUnlock(remoteTelemetryLock);
    }
    remoteTelemetryRefreshSettingWords();                   // F1: MQTT broker, user, topic prefix, unique id, NTP server
  }
  remoteTelemetryApplyPendingOptIn();
  if (remoteTelemetryStartRetry && remoteTelemetrySvc == SVC_OFF && remoteTelemetryOptIn() == 1) remoteTelemetryStart();
  remoteTelemetryApplyResetId();
  if (remoteTelemetrySnapshotPending && remoteTelemetryActive) {
    remoteTelemetrySnapshotPending = false;
    remoteTelemetrySettingsSnapshot();
  }
  if (!remoteTelemetryCfgWritePending) return;
  remoteTelemetryCfgWritePending = false;
  remoteTelemetryWriteConfig();
}

// ---- upload outcome begin (TASK-3363) ----
// What the upload task does with the copy on the wire after one upload attempt (a "blocked" reply is handled before it).
// true: the copy stays held, the cursor stays and the upload backs off; false: the cursor moves past it.
// A record the collection point did not store is never freed silently (Robert: never thrown away). A plain 400
// (rtel::OUT_REFUSED) can be a transient answer, for instance while the collection point restarts, so the record stays
// held and is offered again after rtel::refusedWaitMs (ADR-418); the third refusal of the same seq gives it up and counts it
// lost (SEC_LOST of the next record, health refused_lost), so a record the server can never take does not block the oldest-first upload.
static const uint8_t REMOTE_TELEMETRY_REFUSE_MAX = 3;
static uint64_t remoteTelemetryRefusedSeq = 0;             // the record the refusal run below belongs to
static uint8_t remoteTelemetryRefusedRun = 0;              // refusals of that seq in a row
static bool remoteTelemetryOutcomeKeeps(uint64_t seq, rtel::Outcome o) {
  if (o == rtel::OUT_DOWN || o == rtel::OUT_AUTH || o == rtel::OUT_BLOCKED || o == rtel::OUT_PAUSED) return true;
  if (o == rtel::OUT_REFUSED) {
    if (remoteTelemetryRefusedSeq != seq) { remoteTelemetryRefusedSeq = seq; remoteTelemetryRefusedRun = 0; }
    if (++remoteTelemetryRefusedRun < REMOTE_TELEMETRY_REFUSE_MAX) return true;
    remoteTelemetryRefusedLost++;
    __atomic_fetch_add(&remoteTelemetryLostRecordsPending, 1u, __ATOMIC_RELAXED);
  }
  return false;                                            // stored, a resend of a stored seq, or given up and counted
}
// ---- upload outcome end ----

// After one upload attempt of the held copy (TASK-3516): a block, a kept copy that backs off by its outcome, or a released copy;
// the backoff step goes back to 0 only when the record was stored (200, or a seq the collection point already holds), never at
// a login and never when the third refusal gives a record up (ADR-353 rule 3, TASK-3363).
static void remoteTelemetryUploadDone(uint64_t seq, rtel::Outcome o, bool blocked) {
  if (blocked) { remoteTelemetryBlocked(); return; }
  if (remoteTelemetryOutcomeKeeps(seq, o)) {
    // the copy stays held and the cursor stays (Robert: never thrown away); newer records wait in the ring
    if (o == rtel::OUT_REFUSED) remoteTelemetryBackoff(F("record refused"), false, o, rtel::refusedWaitMs(remoteTelemetryRefusedRun, remoteTelemetryRandom()));
    else remoteTelemetryBackoff(F("upload failed"), false, o);
    return;
  }
  if (o == rtel::OUT_OK || o == rtel::OUT_DUPLICATE) remoteTelemetryBackoffStep = 0;
  if (platformMutexLock(remoteTelemetryRingLock, 200)) {
    remoteTelemetryRing.upRelease();                       // stored, a resend of a stored seq, or given up after the third refusal and counted (TASK-3363)
    platformMutexUnlock(remoteTelemetryRingLock);
  }
}

// TASK-3516, ADR-353 rule 7: the catch-up is a scheduled token bucket (rtel::tokenMay/tokenSpend): up to BURST_B records at
// least 300 ms apart, then one every 2.5 s, the same for every unit. Any 60 s holds at most BURST_B - 1 + 24 = 28 uploads, under
// the 30 a minute of Robert 2026-11-19 (TASK-2901) and the 30 per 60 s per IP of the collection point.
static rtel::TokenBucket remoteTelemetryTokens;
static bool remoteTelemetryMayUpload(uint32_t now) {
  if (!rtel::tokenMay(remoteTelemetryTokens, now)) return false;
  // ADR-300: a web request in flight ends the burst; the next record waits for its own scheduled token.
  return restInFlightNow() == 0 || !remoteTelemetryTokens.any || now - remoteTelemetryTokens.last >= rtel::TOKEN_GAP_MS;
}

// TASK-3615, ADR-353 rule 7: one burst in one call, on one TLS connection that lives in this scope only. The token refresh,
// an Off, a stop or a lost network therefore never meet an open upload connection, and two TLS connections never overlap.
// Between records the task yields BURST_MIN_MS and checks again; any no closes the connection.
static void remoteTelemetrySendBurst() {
  RemoteTelemetryTls c;
  for (;;) {
    bool have = false;
    rtel::RecRing::UpCopy copy;
    if (platformMutexLock(remoteTelemetryRingLock, 200)) {   // the copy is made under the lock, sent without it
      have = remoteTelemetryRing.upLoad(remoteTelemetrySendBuf, rtel::REC_MAX_BYTES);
      copy = remoteTelemetryRing.up;
      platformMutexUnlock(remoteTelemetryRingLock);
    }
    if (!have) break;
    const bool reused = c.connected();
    rtel::tokenSpend(remoteTelemetryTokens, millis());
    bool blocked, reusable;
    rtel::Outcome o = remoteTelemetryUpload(copy, blocked, c, reusable);
    // No HTTP answer on a kept connection: the server closed it while idle. No outcome, so no backoff step; the record stays
    // held and goes with the next token on a fresh connection (a resend of a stored record is answered as a duplicate, TASK-3199).
    if (reused && remoteTelemetryLastStatus == 0 && !blocked) break;
    if (reused) remoteTelemetryReused++;
    remoteTelemetryUploadDone(copy.seq, o, blocked);
    if (!rtel::burstMore(o, reusable, remoteTelemetryTokens.run)) break;
    platformTaskDelay(rtel::BURST_MIN_MS);
    const uint32_t now = millis();
    if (!rtel::tokenMay(remoteTelemetryTokens, now) || restInFlightNow() != 0) break;   // ADR-300: a web request ends the burst
    if (!rtel::heapGateOk(platformFreeHeap(), platformMaxFreeBlock())) break;           // the same gate as before a connect
    if (remoteTelemetrySvc != SVC_UP || remoteTelemetryStopped || !isNetworkUp()) break;
  }
  c.stop(true);                                      // still open only after an HTTP answer that left it usable: keep this session's ticket
}

static void remoteTelemetryTask(void *) {
  uint32_t lastClose = millis();
  uint32_t lastRate = millis();
  for (;;) {
    platformTaskDelay(500);
    remoteTelemetryUpdateActive();                       // local recording on, or the clock just became valid
    if (millis() - lastRate >= 60000UL) {                // TASK-3516: one minute of appended bytes into the append-rate average
      lastRate = millis();
      const uint32_t b = __atomic_exchange_n(&remoteTelemetryAppendBytes, 0u, __ATOMIC_RELAXED);
      if (remoteTelemetryActive) rtel::rateUpdate(remoteTelemetryRate, b);
    }
    if (remoteTelemetryActive && millis() - lastClose >= REMOTE_TELEMETRY_INTERVAL_MS) {
      lastClose = millis();
      remoteTelemetryEvMinute();                         // TASK-1473: health and GET counts, then the record closes
      if (platformMutexLock(remoteTelemetryLock, 200)) {
        remoteTelemetryCloseLocked(remoteTelemetryNowUs() / 1000);
        platformMutexUnlock(remoteTelemetryLock);
      }
    }
    // Every closed record goes from staging into the ring; the upload reads the ring through its own cursor.
    if (!remoteTelemetryBufs->storeTask) remoteTelemetryDrainStage();   // ADR-417: the store task does it, also during an upload
    // TASK-2901 (Robert 2026-11-19): never more than 30 uploads a minute, so a ring that filled during a pause drips out
    // instead of hitting the collection point in one burst; TASK-3516 (ADR-353 rule 7): scheduled tokens, burst B = 5.
    if (remoteTelemetrySvc == SVC_UP && !remoteTelemetryStopped && isNetworkUp() && remoteTelemetryMayUpload(millis())) {
      remoteTelemetrySendBurst();                        // TASK-3615: up to BURST_B records on one connection, closed before the loop goes on
    }
    if (!remoteTelemetryWanted && remoteTelemetrySvc != SVC_OFF) remoteTelemetrySvc = SVC_OFF;   // TASK-2937
    if (remoteTelemetrySvc == SVC_OFF) continue;         // no upload: nothing to connect
    // TASK-3786: a probe that is due but cannot run (no network, no valid clock) stays due "now"; after 24.8 days its time would
    // look like a coming one. A planned time in the future is left alone, so the waits of ADR-353 do not change.
    if (remoteTelemetrySvc != SVC_UP && (int32_t)(millis() - remoteTelemetryNextProbe) >= 0) remoteTelemetryNextProbe = millis();
    if (!isNetworkUp()) {                         // own network down: pause, no backoff step
      if (remoteTelemetrySvc == SVC_UP) {
        remoteTelemetryPause(true); remoteTelemetrySvc = SVC_PROBE; remoteTelemetryNextProbe = millis(); remoteTelemetryUpdateActive();
        remoteTelemetryEvUploadPause(true, "own network down");
      }
      continue;
    }
    if (remoteTelemetrySvc != SVC_UP) {
      remoteTelemetryApplyStop();                        // TASK-3213: a stop change that met a busy lock (a block ends a stop) is retried here too
      if ((int32_t)(millis() - remoteTelemetryNextProbe) < 0 || time(nullptr) < 1700000000) continue;   // and wait for NTP
      if (!remoteTelemetrySecret[0]) continue;
      bool blocked;
      int st = remoteTelemetryProbe(blocked);
      if (blocked) remoteTelemetryBlocked();
      else if (st == 200) { remoteTelemetryResume(); }
      else if (st == 409) remoteTelemetryBackoff(F("uid enrolled with another secret (delete it on the server)"), true);
      else remoteTelemetryBackoff(F("service unreachable"), false, rtel::classify(st));   // ADR-353 rule 2: 401/403 keep 15 min
      continue;
    }
    remoteTelemetryApplyRemote();                        // a mode past its mode_until ends here, within a second
    if (millis() - remoteTelemetryLastRefresh >= REMOTE_TELEMETRY_REFRESH_MS) {
      bool blocked;
      int st = remoteTelemetryRefresh(blocked);
      if (blocked) { remoteTelemetryBlocked(); continue; }
      if (rtel::classify(st) == rtel::OUT_AUTH) remoteTelemetryToken[0] = 0;          // log in again at the next upload
      else if (rtel::classify(st) == rtel::OUT_DOWN) { remoteTelemetryBackoff(F("token refresh failed"), false); continue; }
      remoteTelemetryLastRefresh = millis();
    }
  }
}

// ---------------------------------------------------------------- setup

static void remoteTelemetryReadConfig() {
  File f = LittleFS.open("/telemetry.cfg", "r");
  if (!f) return;
  char line[160];
  while (f.available()) {
    size_t n = f.readBytesUntil('\n', line, sizeof(line) - 1);
    line[n] = 0;
    if (n && line[n - 1] == '\r') line[n - 1] = 0;
    char *eq = strchr(line, '=');
    if (!eq) continue;
    *eq = 0;
    const char *v = eq + 1;
    if (!strcmp_P(line, PSTR("enabled"))) remoteTelemetryCfg.enabled = atoi(v) == 1;
#ifdef OTGW_TELEMETRY_HOST_OVERRIDE                        // S8 / ADR-302 decision 6: the host is fixed in a normal build; a bench build sets this flag
    else if (!strcmp_P(line, PSTR("host"))) strlcpy(remoteTelemetryCfg.host, v, sizeof(remoteTelemetryCfg.host));
    else if (!strcmp_P(line, PSTR("port"))) remoteTelemetryCfg.port = (uint16_t)atoi(v);
#endif
  }
  f.close();
}

// The gateway's identity: uid from the factory MAC, and a secret that is made once and kept in NVS, so a
// filesystem flash does not cost the gateway its enrollment.
// TASK-3030: the own MAC (bare hex, both cases) and the hostname that remoteTelemetryScrub() masks, set by the recorder
// init before its first record. Before, the hostname was only set by the first telemetry loop, so a record made
// earlier kept it (.63, 464a188: the hostname 122 times in the recording). remoteTelemetryLoop() follows a change.
// Privacy review 2026-11-27 (F1): the free-text settings the unit knows at run time are masked like the SSID. The factory topic
// prefix "OTGW" is the firmware's own name and stays readable; a prefix the user chose is masked.
static void remoteTelemetryRefreshSettingWords() {
  const bool locked = remoteTelemetryLock && platformMutexLock(remoteTelemetryLock, 50);
  if (remoteTelemetryLock && !locked) return;
  strlcpy(remoteTelemetryMqttBroker, settings.mqtt.sBroker, sizeof(remoteTelemetryMqttBroker));
  strlcpy(remoteTelemetryMqttUser, settings.mqtt.sUser, sizeof(remoteTelemetryMqttUser));
  if (strcmp_P(settings.mqtt.sTopTopic, PSTR("OTGW"))) strlcpy(remoteTelemetryTopTopic, settings.mqtt.sTopTopic, sizeof(remoteTelemetryTopTopic));
  else remoteTelemetryTopTopic[0] = 0;
  strlcpy(remoteTelemetryUniqueId, settings.mqtt.sUniqueid, sizeof(remoteTelemetryUniqueId));
  strlcpy(remoteTelemetryNtpHost, settings.ntp.sHostname, sizeof(remoteTelemetryNtpHost));
  // R1: the factory discovery prefix "homeassistant" is the firmware's own default and stays readable, like the factory topic prefix "OTGW"; a prefix the user chose is masked.
  if (strcmp_P(settings.mqtt.sHaprefix, PSTR(HOME_ASSISTANT_DISCOVERY_PREFIX))) strlcpy(remoteTelemetryHaPrefix, settings.mqtt.sHaprefix, sizeof(remoteTelemetryHaPrefix));
  else remoteTelemetryHaPrefix[0] = 0;
  // R2: the preset-sync topic is user text; empty while the feature is not used (an empty word masks nothing).
  strlcpy(remoteTelemetryPresetTopic, settings.sat.sPresetSyncTopic, sizeof(remoteTelemetryPresetTopic));
  if (locked) platformMutexUnlock(remoteTelemetryLock);
}
static void remoteTelemetryScrubWordsInit() {
  uint8_t mac[6];
  platformGetMacAddress(mac);
  snprintf_P(remoteTelemetryMacLo, sizeof(remoteTelemetryMacLo), PSTR("%02x%02x%02x%02x%02x%02x"), mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  snprintf_P(remoteTelemetryMacUp, sizeof(remoteTelemetryMacUp), PSTR("%02X%02X%02X%02X%02X%02X"), mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  snprintf_P(remoteTelemetryApName, sizeof(remoteTelemetryApName), PSTR("OTGW-%02X%02X%02X"), mac[3], mac[4], mac[5]);   // == startAPFallback()
  strlcpy(remoteTelemetryHost, settings.sHostname, sizeof(remoteTelemetryHost));
  remoteTelemetryRefreshSettingWords();                     // F1: before the first record, like the MAC and the host name
}

// TASK-3833: the telemetry ID alone. Every gateway makes it at boot, also without PSRAM and without remote telemetry; it needs no
// recorder and no login secret, and opens no connection. False = the salt cannot be read or kept: the ID is empty then, never a
// different one at each boot. A salt that exists but cannot be read is not replaced.
static bool remoteTelemetryMakeId() {
  uint8_t mac[6];
  platformGetMacAddress(mac);
  // TASK-3010 (option B): the identity is not the MAC but SHA-256(MAC || a random 16-byte secret kept in NVS), first
  // 50 bits in base32 (rtel::telemetryIdFromDigest). A full flash erase drops the secret and so gives a new ID.
  uint8_t salt[16];
  size_t len = sizeof(salt);
  nvs_handle_t nvs;
  esp_err_t err = nvs_open("telemetry", NVS_READWRITE, &nvs);
  if (err == ESP_OK) {
    err = nvs_get_blob(nvs, "idsalt", salt, &len);
    if (err == ESP_ERR_NVS_NOT_FOUND) {
      for (size_t i = 0; i < sizeof(salt); i += 4) {
        const uint32_t r = platformHardwareRandom();
        memcpy(salt + i, &r, 4);
      }
      len = sizeof(salt);
      err = nvs_set_blob(nvs, "idsalt", salt, sizeof(salt));
      if (err == ESP_OK) err = nvs_commit(nvs);
    }
    nvs_close(nvs);
  }
  if (err != ESP_OK || len != sizeof(salt)) {
    remoteTelemetryUid[0] = 0;
    DebugTf(PSTR("telemetry: no ID, the store cannot be used (%d)\r\n"), (int)err);
    return false;
  }
  uint8_t in[sizeof(mac) + sizeof(salt)], digest[32];
  memcpy(in, mac, sizeof(mac));
  memcpy(in + sizeof(mac), salt, sizeof(salt));
  mbedtls_sha256(in, sizeof(in), digest, 0);
  rtel::telemetryIdFromDigest(digest, remoteTelemetryUid);
  return true;
}

// The ID plus what only remote telemetry and the recorder need: the words to mask and the login secret.
static void remoteTelemetryIdentity() {
  remoteTelemetryScrubWordsInit();
  Preferences prefs;
  if (!remoteTelemetryMakeId() || !prefs.begin("telemetry", false)) {
    remoteTelemetrySecret[0] = 0;                          // no login without an ID
    return;
  }
  // TASK-2901: getString() returns nvs_get_str's length, which counts the NUL (33 for the 32-character secret).
  // The old check against 32 failed on every boot, so each boot replaced the enrolled secret (409 on .63).
  size_t got = prefs.getString("secret", remoteTelemetrySecret, sizeof(remoteTelemetrySecret));
  if (got != sizeof(remoteTelemetrySecret) || strlen(remoteTelemetrySecret) != sizeof(remoteTelemetrySecret) - 1) {
    for (size_t i = 0; i < sizeof(remoteTelemetrySecret) - 1; i += 8)
      snprintf_P(remoteTelemetrySecret + i, 9, PSTR("%08lx"), (unsigned long)platformHardwareRandom());
    prefs.putString("secret", remoteTelemetrySecret);
  }
  prefs.end();
}

void remoteTelemetrySetup() {
  if (!remoteTelemetryUid[0]) remoteTelemetryMakeId();     // TASK-3833: always, before the opt-in; a resumed recording has made it already
  remoteTelemetryReadConfig();                             // TASK-2937: only a host override for the bench
  if (!remoteTelemetryCfg.host[0]) strlcpy(remoteTelemetryCfg.host, REMOTE_TELEMETRY_DEFAULT_HOST, sizeof(remoteTelemetryCfg.host));
  const uint8_t o = remoteTelemetryOptIn();
  if (o != 1) {
    DebugTf(PSTR("telemetry: remote telemetry off (%s); nothing is sent\r\n"), o == 2 ? "not chosen yet" : "switched off by the user");
    return;
  }
  remoteTelemetryStart();
}
