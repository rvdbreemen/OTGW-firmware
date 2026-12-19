/*
***************************************************************************
**  Program  : RecRing.h
**  TASK-2907 (branch research/cloud-recording only): the local sink of the one recorder. A byte ring of closed
**  records, each stored as it would be sent (fmt 4, or fmt 5 when LZ-coded), so a local download and the upload
**  carry the same records and one decoder reads both. No Arduino or platform include: tests/test_rec_ring.py
**  compiles this header as it is.
**
**  ENTRY (little endian): magic 0xA5 | fmt u8 | len u16 | seq u64 | t0 i64 | payload (len bytes). An entry may
**  wrap around the end of the ring. When a new entry does not fit, the oldest entries are dropped until it does;
**  the count of dropped entries is kept.
**
**  DOWNLOAD FILE: "OTGWMIX1" | version u16 (1) | header length u16 | u8-length texts: firmware version, githash,
**  uid | then the entries, oldest first, in the entry layout above. The caller holds the ring's lock around every
**  call; nothing here blocks or allocates.
***************************************************************************
*/
#pragma once

#include <stddef.h>
#include <stdint.h>

namespace rtel {

static const uint32_t RING_HDR = 20;
static const uint8_t RING_MAGIC = 0xA5;

struct RecRing {
  uint8_t *m = nullptr;
  uint32_t cap = 0;
  uint32_t head = 0;          // offset of the oldest entry
  uint32_t used = 0;          // bytes in use
  uint32_t entries = 0;
  uint32_t evicted = 0;       // entries dropped to make room
  uint32_t w = 0;             // write offset of the entry being written
  uint32_t wLen = 0;
  // A download that has sent part of an entry pins it, so it cannot be dropped in the middle (the file would get a
  // cut entry). The pin lapses after PIN_MS without a new read, so an abandoned download never blocks the ring.
  static const uint32_t PIN_MS = 10000;
  bool pinned = false;
  uint64_t pinSeq = 0;
  uint32_t pinMs = 0;
  uint32_t pinRefused = 0;    // records refused because a download pinned the oldest entry of a full ring

  // TASK-3217 / ADR-315: the uploader is the second reader. upSeq is the next seq to send. upLoad() copies that entry
  // out of the ring and the copy is held (up) until an outcome releases it, so nothing the ring does afterwards
  // changes what is on the wire. No pin is used: a pin would make begin() refuse records during a slow send.
  struct UpCopy { uint8_t fmt = 0; uint16_t len = 0; uint64_t seq = 0; int64_t t0 = 0; bool held = false; };
  bool upOn = false;          // the upload reader is on (consent Yes); evictions of unsent entries count as lost
  uint64_t upSeq = 0;
  uint32_t lostUnsent = 0;    // unsent entries evicted since the caller last cleared it (goes into SEC_LOST)
  UpCopy up;
  // TASK-3213 (ADR-317 part B): seq windows [from, to) the uploader skips: records captured while the maintainer had the
  // gateway stopped (a local recording the user made). Records from before the stop stay unsent and go out after the
  // resume. Four windows; a fifth merges the two oldest, so a stopped record is never sent (the merge may skip a few
  // unsent ones instead).
  struct Skip { uint64_t from = 0, to = 0; };
  Skip skip[4];
  uint8_t nskip = 0;

  // The local download serves only the seq window of the last local recording of this boot (ADR-315 decision 6).
  bool winSet = false;        // a local recording ran
  bool winOpen = false;       // and is still running: the window has no end
  uint64_t winFrom = 0, winTo = 0;

  void init(uint8_t *mem, uint32_t size) {
    m = mem; cap = size; head = used = entries = evicted = 0;
    pinned = false;
    pinRefused = 0;
    upOn = false; upSeq = 0; lostUnsent = 0; up = UpCopy(); nskip = 0;
    winSet = winOpen = false; winFrom = winTo = 0;
  }
  bool ready() const { return m != nullptr && cap > RING_HDR; }

  uint8_t get(uint32_t off) const { return m[off % cap]; }
  void put(uint32_t off, uint8_t b) { m[off % cap] = b; }
  uint64_t getLe(uint32_t off, int n) const {
    uint64_t v = 0;
    for (int k = 0; k < n; k++) v |= (uint64_t)get(off + (uint32_t)k) << (8 * k);
    return v;
  }
  void putLe(uint32_t off, uint64_t v, int n) {
    for (int k = 0; k < n; k++) put(off + (uint32_t)k, (uint8_t)(v >> (8 * k)));
  }

  uint32_t entryBytes(uint32_t off) const { return RING_HDR + (uint32_t)getLe(off + 2, 2); }
  uint64_t entrySeq(uint32_t off) const { return getLe(off + 4, 8); }

  // Starts an entry of len payload bytes; drops the oldest entries until it fits. False if it never can, or when
  // the oldest entry is pinned by a download in progress (the caller counts the record as lost).
  bool begin(uint8_t fmt, uint32_t len, uint64_t seq, int64_t t0, uint32_t nowMs) {
    if (!ready() || len > 0xFFFF || RING_HDR + len > cap) return false;
    while (cap - used < RING_HDR + len && entries) {
      if (pinned && entrySeq(head) == pinSeq) {
        if (nowMs - pinMs <= PIN_MS) { pinRefused++; return false; }
        pinned = false;
      }
      const uint64_t dropSeq = entrySeq(head);
      uint64_t jump;
      if (upOn && dropSeq >= upSeq && !(up.held && dropSeq == up.seq) && !upSkipped(dropSeq, jump)) lostUnsent++;
      uint32_t l = entryBytes(head);
      head = (head + l) % cap;
      used -= l;
      entries--;
      evicted++;
    }
    w = (head + used) % cap;
    put(w, RING_MAGIC);
    put(w + 1, fmt);
    putLe(w + 2, len, 2);
    putLe(w + 4, seq, 8);
    putLe(w + 12, (uint64_t)t0, 8);
    w = (w + RING_HDR) % cap;
    wLen = len;
    return true;
  }
  void byte(uint8_t b) { put(w, b); w = (w + 1) % cap; }
  void commit() { used += RING_HDR + wLen; entries++; }

  // Offset of the first entry whose seq is >= seq, walking from the oldest; false when there is none.
  bool find(uint64_t seq, uint32_t &off) const {
    uint32_t o = head;
    for (uint32_t i = 0; i < entries; i++) {
      if (entrySeq(o) >= seq) { off = o; return true; }
      o = (o + entryBytes(o)) % cap;
    }
    return false;
  }
  // Upload reader. upStart: consent Yes, nextSeq is the newest seq + 1, so nothing older is sent; the ring is not
  // touched. upStop: the user's Off; the held copy is discarded.
  void upStart(uint64_t nextSeq) { upOn = true; upSeq = nextSeq; up.held = false; nskip = 0; }
  void upStop() { upOn = false; up.held = false; nskip = 0; }
  // True when seq lies in a skip window; jump is the first seq after it.
  bool upSkipped(uint64_t seq, uint64_t &jump) const {
    for (uint8_t i = 0; i < nskip; i++)
      if (seq >= skip[i].from && seq < skip[i].to) { jump = skip[i].to; return true; }
    return false;
  }
  // The resume after a stop: records with from <= seq < to were captured while stopped and are never sent.
  void upSkip(uint64_t from, uint64_t to) {
    if (to <= from) return;
    uint8_t k = 0;
    for (uint8_t i = 0; i < nskip; i++) if (skip[i].to > upSeq) skip[k++] = skip[i];   // a window the cursor has passed is done
    nskip = k;
    if (nskip == 4) { skip[0].to = skip[1].to; for (uint8_t i = 1; i < 3; i++) skip[i] = skip[i + 1]; nskip = 3; }
    skip[nskip].from = from; skip[nskip].to = to; nskip++;
  }
  // True when a copy is held in dst: the one kept from an earlier call (a retry sends the same bytes; dst must be the
  // same buffer), or else the first committed entry with seq >= upSeq, copied now. False when nothing is waiting.
  bool upLoad(uint8_t *dst, uint32_t dstCap) {
    if (!upOn) return false;
    if (up.held) return true;
    uint32_t off;
    while (find(upSeq, off)) {
      uint64_t jump;
      if (upSkipped(entrySeq(off), jump)) { upSeq = jump; continue; }   // captured while stopped: never sent, not a loss
      const uint32_t n = entryBytes(off) - RING_HDR;
      if (n > dstCap) { lostUnsent++; upSeq = entrySeq(off) + 1; continue; }   // cannot be sent: counted, skipped
      for (uint32_t i = 0; i < n; i++) dst[i] = get(off + RING_HDR + i);
      up.fmt = get(off + 1);
      up.len = (uint16_t)n;
      up.seq = entrySeq(off);
      up.t0 = (int64_t)getLe(off + 12, 8);
      up.held = true;
      return true;
    }
    return false;
  }
  // Released when the upload outcome says so (remoteTelemetryOutcomeKeeps false): the held copy is done and the cursor moves past it.
  void upRelease() {
    if (!up.held) return;
    upSeq = up.seq + 1;
    up.held = false;
  }

  // Local recording window. start: nextSeq is the next seq to be written; stop: lastSeq is the last one written.
  void localStart(uint64_t nextSeq) { winSet = true; winOpen = true; winFrom = nextSeq; winTo = 0; }
  void localStop(uint64_t lastSeq) { if (winSet) { winOpen = false; winTo = lastSeq; } }
  bool inWindow(uint64_t seq) const { return winSet && seq >= winFrom && (winOpen || seq <= winTo); }
  void windowStats(uint32_t &n, uint32_t &bytes) const {
    n = bytes = 0;
    uint32_t o = head;
    for (uint32_t i = 0; i < entries; i++) {
      if (inWindow(entrySeq(o))) { n++; bytes += entryBytes(o); }
      o = (o + entryBytes(o)) % cap;
    }
  }

  // Entries not yet sent (seq >= upSeq); 0 while the upload reader is off.
  uint32_t unsentCount() const {
    if (!upOn) return 0;
    uint32_t n = 0, o = head;
    for (uint32_t i = 0; i < entries; i++) {
      uint64_t j;
      if (entrySeq(o) >= upSeq && !upSkipped(entrySeq(o), j)) n++;
      o = (o + entryBytes(o)) % cap;
    }
    return n;
  }
  // First and last seq inside the local window; false when the ring holds none.
  bool windowRange(uint64_t &first, uint64_t &last) const {
    bool any = false;
    uint32_t o = head;
    for (uint32_t i = 0; i < entries; i++) {
      const uint64_t s = entrySeq(o);
      if (inWindow(s)) { if (!any) first = s; last = s; any = true; }
      o = (o + entryBytes(o)) % cap;
    }
    return any;
  }

  bool oldestSeq(uint64_t &seq) const {
    if (!entries) return false;
    seq = entrySeq(head);
    return true;
  }
  bool newestSeq(uint64_t &seq) const {
    if (!entries) return false;
    uint32_t o = head;
    for (uint32_t i = 0; i + 1 < entries; i++) o = (o + entryBytes(o)) % cap;
    seq = entrySeq(o);
    return true;
  }
};

// The download is read in chunks while the ring keeps changing: the cursor names the next entry by its seq and
// the bytes of it already sent. Fills buf from the ring and returns the bytes written (0 = done). An entry that
// was dropped before its turn is skipped: the gap shows in the seq numbers of the file.
struct RingCursor {
  uint64_t nextSeq = 0;
  uint32_t sentOfEntry = 0;
  bool started = false;
};

inline size_t ringFill(RecRing &r, RingCursor &c, uint8_t *buf, size_t cap, uint32_t nowMs) {
  size_t n = 0;
  if (!r.winSet) return 0;                    // no local recording this boot: nothing to download
  // A stop/reset or expired pin can remove the remainder of a partial entry.
  // End the file if that happened so later entries cannot become its payload.
  if (c.sentOfEntry && (!r.pinned || r.pinSeq != c.nextSeq)) return 0;
  r.pinned = false;
  while (n < cap) {
    uint32_t off;
    uint64_t want = c.nextSeq;
    if (!c.sentOfEntry && want < r.winFrom) want = r.winFrom;
    if (!r.find(want, off)) break;
    uint64_t seq = r.entrySeq(off);
    if (!c.sentOfEntry && !r.winOpen && seq > r.winTo) break;
    uint32_t total = r.entryBytes(off);
    while (n < cap && c.sentOfEntry < total) buf[n++] = r.get(off + c.sentOfEntry++);
    if (c.sentOfEntry < total) {               // part of this entry is out: pin it until the rest follows
      c.nextSeq = seq;
      r.pinned = true; r.pinSeq = seq; r.pinMs = nowMs;
      break;
    }
    c.nextSeq = seq + 1;
    c.sentOfEntry = 0;
  }
  return n;
}

// The download is over (finished or the client left): release the pin.
inline void ringFillDone(RecRing &r) { r.pinned = false; }

}  // namespace rtel
