/*
***************************************************************************
**  File     : OTHoldTrace.h
**
**  TASK-3920: arithmetic of the hold trace (pure, no Arduino dependency, so the host test
**  tests/test_ot_hold_trace_3920.py compiles this very file). A bench tool: the trace itself is compiled only with
**  -DOTGW_HOLD_TRACE and is not in a normal image.
**
**  Question it answers: a frame of the gateway to the boiler goes out late. What held it between the moment it was due
**  and the moment it went out?
**    freeze   the flash chip erases or writes: the cache is off and both cores stand still. No task can run, at any
**             priority. It belongs to the task that started it.
**    handler  async_tcp is inside a web handler (upload, REST call), so the loop does not get the core.
**    call     the loop itself is inside a named call (the settings save).
**
**  All times are the low 32 bits of esp_timer_get_time(), one clock for both cores. (The cycle counter is not: each core
**  has its own.) Differences are correct across the wrap as long as they stay under 35 minutes.
***************************************************************************
*/
#ifndef OT_HOLD_TRACE_H
#define OT_HOLD_TRACE_H

#include <stdint.h>

#if defined(__GNUC__)
  #define OT_HOLD_INLINE static inline __attribute__((always_inline))   // used in the wrapper around the flash calls: IRAM
  #define OT_HOLD_BARRIER() __asm__ __volatile__("" ::: "memory")       // the compiler may not move a write across it
#else
  #define OT_HOLD_INLINE static inline
  #define OT_HOLD_BARRIER() do {} while (0)
#endif

#define OT_HOLD_LIMIT_US 1150000UL         // OpenTherm v4.2: a master frame at least every 1 s + 15 %
#define OT_HOLD_GAP_US 1000000UL           // the sender waits this long after the start of its last frame (OT_FRAME_GAP_MS)
#define OT_HOLD_ANSWER_WAIT_US 1000000UL   // an answer is missing this long after the end of the frame (responseTimeoutUs)
#define OT_HOLD_AFTER_ANSWER_US 100000UL   // wait after an answer (OTD_MWT_MS)
// Spans per ring, powers of two. Only the part of a gap after its first second counts. In the longest gap of the logs (2.4 s) an
// upload makes about 315 writes and 40 erases there, in about 110 pieces of a file.
#define OT_HOLD_FREEZES 512U
#define OT_HOLD_HANDLERS 256U
#define OT_HOLD_CALLS 32U
#define OT_HOLD_SHORT_US 1000U             // a freeze shorter than this is only summed, it gets no span

// Who started a freeze: the tag of a freeze span.
#define OT_HOLD_BY_LOOP 0
#define OT_HOLD_BY_ASYNC 1
#define OT_HOLD_BY_OTHER 2
// What was open: the tag of a handler span and of a call span, as bits.
#define OT_HOLD_H_UPLOAD 1
#define OT_HOLD_H_API 2                    // a REST call; the delete of the load script comes in here too
#define OT_HOLD_H_LIST 4                   // apilistfiles(): delete a file, then list them all
#define OT_HOLD_C_SAVE 1                   // writeSettings()
#define OT_HOLD_C_RESTART 2                // the service restarts after it in flushSettings()

struct OtHoldSpan { uint32_t fromUs, toUs; uint8_t tag; };

// ---------------------------------------------------------------------------------------------------------------
// One ring per producer: the freezes, the handlers of async_tcp, the calls of the loop. The producer writes the span first
// and then moves head; only the loop moves tail.
template <uint32_t N> struct OtHoldRing {
  OtHoldSpan span[N];
  volatile uint32_t head;
  volatile uint32_t tail;
};

// A span that ended at or before keepFromUs cannot lie after "due" of the frame that is waited for, so it is not kept.
template <uint32_t N> OT_HOLD_INLINE void otHoldRingPush(OtHoldRing<N>& r, uint32_t fromUs, uint32_t toUs, uint8_t tag, uint32_t keepFromUs)
{
  if ((int32_t)(toUs - keepFromUs) <= 0) return;
  const uint32_t h = r.head;
  OtHoldSpan& s = r.span[h & (N - 1U)];
  s.fromUs = fromUs; s.toUs = toUs; s.tag = tag;
  OT_HOLD_BARRIER();
  r.head = h + 1U;
}

// Take every span up to head (read by the caller together with what else belongs to that moment). out has N places. False
// when the ring was overrun: some spans are lost, so the frame cannot be judged. The ring is empty after both.
template <uint32_t N> static inline bool otHoldRingTake(OtHoldRing<N>& r, uint32_t head, OtHoldSpan* out, uint32_t* count)
{
  const uint32_t n = head - r.tail;
  *count = 0;
  const bool ok = !(n > N);
  if (ok) {
    for (uint32_t i = 0; i < n; i++) out[i] = r.span[(r.tail + i) & (N - 1U)];
    *count = n;
  }
  r.tail = head;
  return ok;
}

// ---------------------------------------------------------------------------------------------------------------
// When the next frame was due. Only from stamps that a loop that stands still cannot move: the start of the last frame, its
// end (stamped in the interrupt) and the receive stamp of an answer. Else the trace would hide the delay it looks for.
static inline uint32_t otHoldDueUs(uint32_t prevStartUs, uint32_t prevEndUs, bool answered, uint32_t answerUs)
{
  const uint32_t bySend = prevStartUs + OT_HOLD_GAP_US;
  const uint32_t byBus = answered ? answerUs + OT_HOLD_AFTER_ANSWER_US : prevEndUs + OT_HOLD_ANSWER_WAIT_US;
  return (int32_t)(byBus - bySend) > 0 ? byBus : bySend;
}

// How long a freeze that ran at "due" still took: the lateness a task of its own would have had as well. 0 when none ran.
static inline uint32_t otHoldFreezeLeftUs(const OtHoldSpan* freeze, uint32_t n, uint32_t dueUs)
{
  uint32_t left = 0;
  for (uint32_t i = 0; i < n; i++) {
    const int32_t a = (int32_t)(freeze[i].fromUs - dueUs), b = (int32_t)(freeze[i].toUs - dueUs);
    if (a <= 0 && b > 0) left = (uint32_t)b;
  }
  return left;
}

// No task of any priority could have kept 1.15 s for this frame. dueOffUs is "due" minus the start of the last frame.
static inline bool otHoldNoTaskInTime(uint32_t dueOffUs, uint32_t freezeLeftUs)
{
  return dueOffUs + freezeLeftUs > OT_HOLD_LIMIT_US;
}

// ---------------------------------------------------------------------------------------------------------------
// The time from due to sent, in parts that do not overlap and add up to it.
struct OtHoldParts {
  uint32_t asyncFreezeUs;    // freezes that async_tcp started, inside a handler or not
  uint32_t handlerUs;        // a handler open, no freeze, no call open
  uint32_t callFreezeUs;     // freezes that the loop started inside a named call
  uint32_t callUs;           // a call open, no freeze, no handler open
  uint32_t sharedUs;         // both open, no freeze: one waits for the file system lock of the other, and it does not show which
  uint32_t loopFreezeUs;     // freezes that the loop started outside a named call
  uint32_t otherFreezeUs;    // freezes of another task
  uint32_t restUs;           // none of these
};

struct OtHoldCut { int32_t a, b; };   // a span inside the window, counted from "due"; empty when b <= a

static inline OtHoldCut otHoldClip(const OtHoldSpan& s, uint32_t dueUs, int32_t windowUs)
{
  OtHoldCut c = { (int32_t)(s.fromUs - dueUs), (int32_t)(s.toUs - dueUs) };
  if (c.a < 0) c.a = 0;
  if (c.b > windowUs) c.b = windowUs;
  return c;
}

static inline OtHoldCut otHoldBoth(OtHoldCut x, OtHoldCut y)
{
  if (y.a > x.a) x.a = y.a;
  if (y.b < x.b) x.b = y.b;
  return x;
}

static inline uint32_t otHoldLen(OtHoldCut c) { return c.b > c.a ? (uint32_t)(c.b - c.a) : 0U; }

// The spans of one kind never overlap each other: one freeze at a time (the flash driver holds a lock), one task per ring.
static inline OtHoldParts otHoldSplit(const OtHoldSpan* freeze, uint32_t nFreeze, const OtHoldSpan* handler, uint32_t nHandler,
                                      const OtHoldSpan* call, uint32_t nCall, uint32_t dueUs, uint32_t sentUs)
{
  OtHoldParts p = { 0, 0, 0, 0, 0, 0, 0, 0 };
  const int32_t win = (int32_t)(sentUs - dueUs);
  if (win <= 0) return p;
  uint32_t frozen = 0;
  for (uint32_t i = 0; i < nFreeze; i++) {
    const OtHoldCut f = otHoldClip(freeze[i], dueUs, win);
    const uint32_t len = otHoldLen(f);
    if (len == 0) continue;
    frozen += len;
    uint32_t inCall = 0;
    switch (freeze[i].tag) {
      case OT_HOLD_BY_ASYNC: p.asyncFreezeUs += len; break;
      case OT_HOLD_BY_LOOP:
        for (uint32_t k = 0; k < nCall; k++) inCall += otHoldLen(otHoldBoth(f, otHoldClip(call[k], dueUs, win)));
        p.callFreezeUs += inCall; p.loopFreezeUs += len - inCall; break;
      default: p.otherFreezeUs += len; break;
    }
  }
  for (uint32_t h = 0; h < nHandler; h++) {
    const OtHoldCut c = otHoldClip(handler[h], dueUs, win);
    if (otHoldLen(c) == 0) continue;
    uint32_t open = otHoldLen(c), both = 0;
    for (uint32_t i = 0; i < nFreeze; i++) open -= otHoldLen(otHoldBoth(c, otHoldClip(freeze[i], dueUs, win)));
    for (uint32_t k = 0; k < nCall; k++) {
      const OtHoldCut hc = otHoldBoth(c, otHoldClip(call[k], dueUs, win));
      uint32_t len = otHoldLen(hc);
      if (len == 0) continue;
      for (uint32_t i = 0; i < nFreeze; i++) len -= otHoldLen(otHoldBoth(hc, otHoldClip(freeze[i], dueUs, win)));
      both += len;
    }
    p.sharedUs += both;
    p.handlerUs += open - both;
  }
  for (uint32_t k = 0; k < nCall; k++) {
    const OtHoldCut c = otHoldClip(call[k], dueUs, win);
    uint32_t open = otHoldLen(c);
    if (open == 0) continue;
    for (uint32_t i = 0; i < nFreeze; i++) open -= otHoldLen(otHoldBoth(c, otHoldClip(freeze[i], dueUs, win)));
    p.callUs += open;                                   // the shared time is still in it
  }
  p.callUs -= p.sharedUs;
  p.restUs = (uint32_t)win - frozen - p.handlerUs - p.sharedUs - p.callUs;
  return p;
}

// ---------------------------------------------------------------------------------------------------------------
// Which cause explains a late frame: a cause explains it when the gap without that cause is 1150 ms or less.
enum OtHoldClass : uint8_t {
  OT_HOLD_ON_TIME = 0,
  OT_HOLD_UPLOAD,            // the upload work alone is enough, the call is not
  OT_HOLD_CALL,              // the call alone is enough, the upload work is not
  OT_HOLD_EITHER,            // each of the two is enough
  OT_HOLD_BOTH,              // only together
  OT_HOLD_NEITHER,           // not even together: unexplained
  OT_HOLD_UNDECIDED          // it depends on who gets the shared time
};

static inline uint8_t otHoldClassOf(uint32_t excess, uint32_t u, uint32_t l)
{
  if (u >= excess) return l >= excess ? OT_HOLD_EITHER : OT_HOLD_UPLOAD;
  if (l >= excess) return OT_HOLD_CALL;
  return u + l >= excess ? OT_HOLD_BOTH : OT_HOLD_NEITHER;
}

static inline uint8_t otHoldClass(uint32_t gapUs, const OtHoldParts& p)
{
  if (gapUs <= OT_HOLD_LIMIT_US) return OT_HOLD_ON_TIME;
  const uint32_t excess = gapUs - OT_HOLD_LIMIT_US;
  const uint32_t u = p.asyncFreezeUs + p.handlerUs, l = p.callFreezeUs + p.callUs;
  const uint8_t sharedToUpload = otHoldClassOf(excess, u + p.sharedUs, l);
  const uint8_t sharedToCall = otHoldClassOf(excess, u, l + p.sharedUs);
  return sharedToUpload == sharedToCall ? sharedToUpload : (uint8_t)OT_HOLD_UNDECIDED;
}

// ---------------------------------------------------------------------------------------------------------------
// Every frame goes in these, late or on time.
#define OT_HOLD_BINS 8U
static inline uint32_t otHoldBin(uint32_t us)
{
  static const uint32_t edge[OT_HOLD_BINS - 1U] = { 1000U, 5000U, 20000U, 50000U, 100000U, 150000U, 500000U };
  uint32_t b = 0;
  while (b < OT_HOLD_BINS - 1U && us >= edge[b]) b++;
  return b;
}

struct OtHoldSum { uint32_t bins[OT_HOLD_BINS]; uint32_t maxUs; uint32_t n; uint64_t sumUs; };
static inline void otHoldSumAdd(OtHoldSum& s, uint32_t us)
{
  s.bins[otHoldBin(us)]++; s.n++; s.sumUs += us;
  if (us > s.maxUs) s.maxUs = us;
}

// One late frame. The size is part of the binary answer that tools/bench/othold.py reads.
#define OT_HOLD_F_ANSWERED 1               // the last frame had an answer
#define OT_HOLD_F_NO_START 2               // the start stamp of the library was gone already; the stamp before the send is used
#define OT_HOLD_F_LOST 4                   // a ring was overrun: the parts of this frame are not complete
#define OT_HOLD_F_NO_TASK 8                // otHoldNoTaskInTime()
struct OtHoldRecord {
  uint32_t tMs;                            // since the start of the window
  uint32_t gapUs;                          // start of the last frame to the start of this one
  uint32_t dueOffUs;                       // start of the last frame to "due"
  int32_t  lateUs;                         // "due" to the start of this frame
  uint32_t freezeLeftUs;                   // otHoldFreezeLeftUs()
  uint32_t asyncFreezeUs, handlerUs, callFreezeUs, callUs, sharedUs, loopFreezeUs, otherFreezeUs;   // the rest is lateUs minus these
  uint16_t seq;                            // number of the frame in the window
  uint16_t asyncRun100us;                  // run time of async_tcp from the last loop pass before "due" to the send
  uint16_t lead100us;                      // how long before "due" that pass was
  uint16_t stepMs;                         // the longest step of the loop after "due" ...
  uint16_t shortFreeze10us;                // sum of the freezes under 1 ms: the error of the parts
  uint16_t freezes;                        // freezes that started after the first 1000 ms, the short ones too
  uint16_t loopReady, loopBlocked;         // state of the loop at the start of them: pushed aside / waiting (for the file system lock, or a delay)
  uint8_t  stepFrom, stepTo;               // ... and the two probes around that step (CPROBE_*); equal: open when the frame went out
  uint8_t  handlers, calls;                // which were open after "due" (OT_HOLD_H_*, OT_HOLD_C_*)
  uint8_t  flags, cls;
};

#endif // OT_HOLD_TRACE_H
