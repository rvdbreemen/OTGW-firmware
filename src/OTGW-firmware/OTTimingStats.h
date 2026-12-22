/*
***************************************************************************
**  File     : OTTimingStats.h
**
**  TASK-3522: arithmetic of the built-in OpenTherm timing statistics (pure, no Arduino dependency, so the host test
**  tests/test_ot_timing_stats_3522.py compiles this very file). A measuring tool, no behaviour change.
**
**  What it holds: a histogram of how late the TX timer interrupt was entered (32 bins of 10 us, the last bin takes
**  everything from 310 us up, plus the maximum), the number of master frames, the longest gap between two master
**  frames, the longest relay latency (thermostat stop bit to boiler start bit) and the number of stalls.
**
**  Limits of the tool: it measures interrupt ENTRY, not the line (output stage and rise time are not in it), and it
**  uses the clock of the unit under test, so it is a relative tool. Absolute claims need a logic analyzer or the PIC
**  diagnostic.
**
**  The record functions run inside the TX interrupt: integer only, no logging, no allocation, forced inline so they
**  live in the caller's (IRAM) section.
***************************************************************************
*/
#ifndef OT_TIMING_STATS_H
#define OT_TIMING_STATS_H

#include <stdint.h>

#if defined(__GNUC__)
  #define OT_TIMING_INLINE static inline __attribute__((always_inline))
#else
  #define OT_TIMING_INLINE static inline
#endif

#define OT_TIMING_BINS 32U
#define OT_TIMING_BIN_US 10U
// A master frame at least every 1 s + 15 % (OpenTherm v4.2): a longer gap between two master frames is a stall.
#define OT_TIMING_STALL_GAP_US 1150000UL

struct OTTimingStats {
  uint32_t bins[OT_TIMING_BINS];   // lateness of the TX interrupt entry, 10 us per bin
  uint32_t maxLateUs;
  uint32_t firstFrameUs;           // start of the first master frame since boot (32 bit us clock, 0 = none yet); a reset keeps it
  uint32_t frames;                 // master frames started
  uint32_t maxGapUs;               // longest time between two master frame starts
  uint32_t maxRelayUs;             // longest thermostat stop bit to boiler start bit
  uint32_t stalls;                 // gaps longer than OT_TIMING_STALL_GAP_US
  uint32_t lastFrameUs;
  bool     haveFrame;
};

OT_TIMING_INLINE void otTimingReset(OTTimingStats& s)
{
  for (uint32_t b = 0; b < OT_TIMING_BINS; b++) s.bins[b] = 0;
  s.maxLateUs = 0; s.frames = 0; s.maxGapUs = 0; s.maxRelayUs = 0; s.stalls = 0;
  s.lastFrameUs = 0; s.haveFrame = false;
}

// The line was restarted on purpose (timer deleted and made again): the silence around it is not a stall.
OT_TIMING_INLINE void otTimingForgetLastFrame(OTTimingStats& s)
{
  s.haveFrame = false;
}

OT_TIMING_INLINE uint32_t otTimingBinIndex(uint32_t lateUs)
{
  const uint32_t b = lateUs / OT_TIMING_BIN_US;
  return b >= OT_TIMING_BINS ? OT_TIMING_BINS - 1U : b;
}

// Lateness of an interrupt entry from the timer count the driver latched at entry. The alarm reloads the count to 0
// in hardware at the alarm moment and stays off until the driver re-arms it, so the count at entry IS the lateness,
// also when the entry is later than one alarm period (IDF gptimer.c, gptimer_default_isr; library reload_count 0).
// Saturates at 2^32 - 1.
OT_TIMING_INLINE uint32_t otTimingLateUs(uint64_t count)
{
  return count > 0xFFFFFFFFULL ? 0xFFFFFFFFUL : (uint32_t)count;
}

// Elapsed microseconds on a 32 bit clock, correct across its wrap.
OT_TIMING_INLINE uint32_t otTimingElapsedUs(uint32_t nowUs, uint32_t thenUs)
{
  return (uint32_t)(nowUs - thenUs);
}

OT_TIMING_INLINE void otTimingRecordEdge(OTTimingStats& s, uint32_t lateUs)
{
  s.bins[otTimingBinIndex(lateUs)]++;
  if (lateUs > s.maxLateUs) s.maxLateUs = lateUs;
}

// Start of a master frame at nowUs. The first frame after a reset has no gap.
OT_TIMING_INLINE void otTimingRecordFrame(OTTimingStats& s, uint32_t nowUs)
{
  if (s.haveFrame) {
    const uint32_t gap = otTimingElapsedUs(nowUs, s.lastFrameUs);
    if (gap > s.maxGapUs) s.maxGapUs = gap;
    if (gap > OT_TIMING_STALL_GAP_US) s.stalls++;
  }
  s.lastFrameUs = nowUs;
  s.haveFrame = true;
  s.frames++;
}

// The first master frame since boot, noted by the task that sends it. Not in the interrupt: code there costs IRAM.
static inline void otTimingNoteFirstFrame(OTTimingStats& s, uint32_t startUs)
{
  if (s.firstFrameUs == 0) s.firstFrameUs = startUs ? startUs : 1U;
}

OT_TIMING_INLINE void otTimingRecordRelay(OTTimingStats& s, uint32_t relayUs)
{
  if (relayUs > s.maxRelayUs) s.maxRelayUs = relayUs;
}

// Interrupt entries recorded: 69 per frame (68 half bits and the closing entry); 0 on a line that sends with RMT. The sum of
// the bins, so it takes no field of its own. Not for use in the interrupt.
static inline uint32_t otTimingEdges(const OTTimingStats& s)
{
  uint32_t n = 0;
  for (uint32_t b = 0; b < OT_TIMING_BINS; b++) n += s.bins[b];
  return n;
}

// Percentile of the lateness from the bins: the upper edge of the bin in which pct percent of the entries is
// reached; for the last (open) bin the maximum. 0 when nothing was recorded. Not for use in the interrupt.
static inline uint32_t otTimingPercentileUs(const OTTimingStats& s, uint32_t pct)
{
  uint64_t total = 0;
  for (uint32_t b = 0; b < OT_TIMING_BINS; b++) total += s.bins[b];
  if (total == 0) return 0;
  const uint64_t need = (total * pct + 99U) / 100U;   // entries that must lie at or below the answer, rounded up
  uint64_t seen = 0;
  for (uint32_t b = 0; b < OT_TIMING_BINS; b++) {
    seen += s.bins[b];
    if (seen >= need) return (b == OT_TIMING_BINS - 1U) ? s.maxLateUs : (b + 1U) * OT_TIMING_BIN_US;
  }
  return s.maxLateUs;
}

// ---------------------------------------------------------------------------------------------------------------
// TASK-3522 AC7: the mid-bit period of a transmitted frame, from the level lengths a hardware capture of the TX pad
// gives (an RMT RX channel: the edges are timestamped by the peripheral, not by an interrupt). It measures the pad as
// the chip sees it, so it works the same for a frame sent from the timer interrupt and for one sent by RMT. Still the
// unit's own clock (relative), and still not the bus behind the output stage.
//
// A frame is 34 Manchester bits of 1000 us: every bit has an edge in its middle, and an edge on the bit boundary only
// between two equal bits. So every level lasts one or two half bits. The capture starts on the first edge (the start
// of the start bit); edges at an odd number of half bits are the mid-bit edges, and the time between two of them is
// the mid-bit period (1000 us nominal). None of this runs in an interrupt.
#define OT_PAD_TICKS_PER_US 4U                    // capture resolution 0.25 us
#define OT_PAD_HALF_TICKS (500U * OT_PAD_TICKS_PER_US)
#define OT_PAD_NOMINAL_TICKS (1000U * OT_PAD_TICKS_PER_US)
#define OT_PAD_WIN_LO_US 900U                     // the window of the PIC diagnostic: 900 to 1150 us, both included
#define OT_PAD_WIN_HI_US 1150U
#define OT_PAD_BIN_US 10U
#define OT_PAD_BINS 25U                           // (1150 - 900) / 10; a period of exactly 1150 us lands in the last bin
#define OT_PAD_FRAME_BITS 34U

struct OTPadStats {
  uint32_t bins[OT_PAD_BINS];   // mid-bit periods inside the window, 10 us per bin from 900 us
  uint32_t periods;             // all mid-bit periods of the accepted frames (inside and outside the window)
  uint32_t below;               // periods shorter than 900 us
  uint32_t above;               // periods longer than 1150 us
  uint32_t minTicks;
  uint32_t maxTicks;
  int64_t  sumDev;              // sum of (period - 1000 us), in ticks
  uint64_t sumSqDev;            // sum of (period - 1000 us) squared, in ticks squared
  uint32_t frames;              // captures that were one whole frame
  uint32_t badFrames;           // captures that were not (a level that is not 1 or 2 half bits, a missing mid-bit edge, not 34 bits)
};

static inline void otPadReset(OTPadStats& s)
{
  for (uint32_t b = 0; b < OT_PAD_BINS; b++) s.bins[b] = 0;
  s.periods = 0; s.below = 0; s.above = 0; s.minTicks = 0; s.maxTicks = 0; s.sumDev = 0; s.sumSqDev = 0;
  s.frames = 0; s.badFrames = 0;
}

// Number of half bits a level of durTicks lasts, rounded to the nearest (0 = a glitch, 3 and up = not a frame level).
static inline uint32_t otPadHalfBits(uint32_t durTicks)
{
  return (durTicks + OT_PAD_HALF_TICKS / 2U) / OT_PAD_HALF_TICKS;
}

static inline void otPadRecordPeriod(OTPadStats& s, uint32_t ticks)
{
  if (s.periods == 0 || ticks < s.minTicks) s.minTicks = ticks;
  if (s.periods == 0 || ticks > s.maxTicks) s.maxTicks = ticks;
  s.periods++;
  const int64_t dev = (int64_t)ticks - (int64_t)OT_PAD_NOMINAL_TICKS;
  s.sumDev += dev;
  s.sumSqDev += (uint64_t)(dev * dev);
  if (ticks < OT_PAD_WIN_LO_US * OT_PAD_TICKS_PER_US) { s.below++; return; }
  if (ticks > OT_PAD_WIN_HI_US * OT_PAD_TICKS_PER_US) { s.above++; return; }
  const uint32_t b = (ticks - OT_PAD_WIN_LO_US * OT_PAD_TICKS_PER_US) / (OT_PAD_BIN_US * OT_PAD_TICKS_PER_US);
  s.bins[b >= OT_PAD_BINS ? OT_PAD_BINS - 1U : b]++;
}

// One capture: the lengths of the levels between the edges of a frame, first level first, without the idle level
// after the last edge. Returns true and adds its 33 mid-bit periods when it is one whole frame; else counts it as bad
// and adds nothing.
static inline bool otPadProcessFrame(OTPadStats& s, const uint16_t* durTicks, uint32_t n)
{
  uint32_t period[OT_PAD_FRAME_BITS];
  uint32_t np = 0, halfBits = 0, t = 0, tMid = 0, mids = 0;
  bool ok = (n > 0);
  for (uint32_t i = 0; ok && i < n; i++) {
    const uint32_t k = otPadHalfBits(durTicks[i]);
    if (k < 1U || k > 2U) { ok = false; break; }            // not a level of a Manchester frame
    if ((halfBits & 1U) == 0U && k == 2U) { ok = false; break; }   // would skip the edge in the middle of a bit
    halfBits += k;
    t += durTicks[i];
    if (halfBits & 1U) {                                    // an edge in the middle of a bit
      if (mids > 0) {
        if (np >= OT_PAD_FRAME_BITS - 1U) { ok = false; break; }
        period[np++] = t - tMid;
      }
      tMid = t;
      mids++;
    }
  }
  if (ok && mids != OT_PAD_FRAME_BITS) ok = false;
  if (!ok) { s.badFrames++; return false; }
  for (uint32_t i = 0; i < np; i++) otPadRecordPeriod(s, period[i]);
  s.frames++;
  return true;
}

// The level lengths of one capture out of the RMT symbol words (bits 0-14 the length of the first level, bits 16-30
// of the second; bits 15 and 31 are the levels and are not used). A length of 0 is the idle level after the last edge
// and ends the capture; words after it are stale. Returns the number of lengths written (at most maxDur).
static inline uint32_t otPadUnpack(const uint32_t* symWords, uint32_t nSym, uint16_t* dur, uint32_t maxDur)
{
  uint32_t n = 0;
  for (uint32_t i = 0; i < nSym; i++) {
    const uint16_t d0 = (uint16_t)(symWords[i] & 0x7FFFU);
    const uint16_t d1 = (uint16_t)((symWords[i] >> 16) & 0x7FFFU);
    if (d0 == 0 || n >= maxDur) break;
    dur[n++] = d0;
    if (d1 == 0 || n >= maxDur) break;
    dur[n++] = d1;
  }
  return n;
}

// Mean of the mid-bit period and its standard deviation, in units of 0.01 us (0 when nothing was recorded).
static inline uint32_t otPadMeanCentiUs(const OTPadStats& s)
{
  if (s.periods == 0) return 0;
  const double mean = (double)OT_PAD_NOMINAL_TICKS + (double)s.sumDev / (double)s.periods;
  return (uint32_t)(mean * 100.0 / (double)OT_PAD_TICKS_PER_US + 0.5);
}
static inline uint32_t otPadStdDevCentiUs(const OTPadStats& s)
{
  if (s.periods == 0) return 0;
  const double n = (double)s.periods;
  const double m = (double)s.sumDev / n;
  double var = (double)s.sumSqDev / n - m * m;
  if (var < 0.0) var = 0.0;
  double r = var;                                           // Newton square root: no libm needed on the host or the unit
  if (r > 0.0) { for (int i = 0; i < 60; i++) r = 0.5 * (r + var / r); }
  return (uint32_t)(r * 100.0 / (double)OT_PAD_TICKS_PER_US + 0.5);
}

#endif // OT_TIMING_STATS_H
