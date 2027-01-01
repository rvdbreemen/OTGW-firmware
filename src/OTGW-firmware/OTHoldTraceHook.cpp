// OTHoldTraceHook.cpp -- the stamps of the hold trace (TASK-3920, bench builds with -DOTGW_HOLD_TRACE only)
// Part of OTGW-firmware, GNU GPLv3
//
// Who writes what:
//   the wrapper   the ring of freezes and its counters. It writes only between the real disable and the real enable, so while
//                 it holds the flash lock and the other core stands still. The loop can never see half of it.
//   async_tcp     the ring of handlers. It has a higher priority than the loop on the same core, so the loop reads the head and
//                 the open handler with the interrupts masked.
//   the loop      the ring of calls, the steps, the records and every reset.
#include "OTHoldTraceHook.h"

#if defined(OTGW_HOLD_TRACE)
#include <Arduino.h>
#include <esp_flash.h>
#include <esp_heap_caps.h>
#include <esp_timer.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

#define OT_HOLD_RECORDS 200U
#define OT_HOLD_LEAD_IN_US 200U            // the start bit follows this long after the stamp (RMT_LEAD_IN_US, OpenTherm.cpp)

static volatile bool sArmed = false;
static TaskHandle_t sLoop = nullptr, sAsync = nullptr;
static volatile uint32_t sKeepFromUs = 0;  // start of the last frame + 1000 ms: a span that ended before it is of no use
static OtHoldRing<OT_HOLD_FREEZES> sFreeze;
static OtHoldRing<OT_HOLD_HANDLERS> sHandler;
static OtHoldRing<OT_HOLD_CALLS> sCall;

static OtHoldHead sHead;
static OtHoldRecord* sRec = nullptr;
#define OT_HOLD_TAKEN (OT_HOLD_FREEZES + OT_HOLD_HANDLERS + OT_HOLD_CALLS)
static OtHoldSpan* sTaken = nullptr;       // OT_HOLD_TAKEN places: a copy of the three rings, for one frame

// Forced inline: a call into flash from the wrapper would crash, the cache is off there.
OT_HOLD_INLINE uint32_t nowUs() { return (uint32_t)esp_timer_get_time(); }

// ---------------------------------------------------------------------------------------------------------------
// The freezes. In internal memory, code and data: the cache is off between the real disable and the real enable.
static uint32_t sDepth = 0, sFreezeFromUs = 0;
static uint8_t sFreezeBy = 0;
static uint32_t sFrameFreezes = 0, sFrameReady = 0, sFrameBlocked = 0, sFrameShortUs = 0;   // for this frame, from sKeepFromUs on

// Only the ready-made IDF libraries call the two wrappers, and link time optimisation does not see those calls: hence "used".
#define OT_HOLD_WRAPPER __attribute__((used, noinline)) IRAM_ATTR
extern "C" {
void __real_spi_flash_disable_interrupts_caches_and_other_cpu(void);
void __real_spi_flash_enable_interrupts_caches_and_other_cpu(void);

void OT_HOLD_WRAPPER __wrap_spi_flash_disable_interrupts_caches_and_other_cpu(void)
{
  // Read the tasks now, with the cache on and before this task may have to wait for the flash lock in the real function.
  const bool on = sArmed && !xPortInIsrContext();
  uint8_t by = OT_HOLD_BY_OTHER;
  bool ready = false, blocked = false;
  if (on) {
    const TaskHandle_t me = xTaskGetCurrentTaskHandle();
    if (me == sLoop) by = OT_HOLD_BY_LOOP;
    else {
      if (me == sAsync) by = OT_HOLD_BY_ASYNC;
      const eTaskState st = eTaskGetState(sLoop);
      ready = (st == eReady);
      blocked = (st == eBlocked);
    }
  }
  __real_spi_flash_disable_interrupts_caches_and_other_cpu();
  if (!on) return;
  if (sDepth++ != 0) return;               // a pair inside a pair is one freeze
  sFreezeBy = by;
  if (ready) sHead.loopReady++;
  if (blocked) sHead.loopBlocked++;
  const uint32_t from = nowUs();
  sFreezeFromUs = from;
  if ((int32_t)(from - sKeepFromUs) < 0) return;
  sFrameFreezes++;
  if (ready) sFrameReady++;
  if (blocked) sFrameBlocked++;
}

void OT_HOLD_WRAPPER __wrap_spi_flash_enable_interrupts_caches_and_other_cpu(void)
{
  if (sDepth != 0 && --sDepth == 0) {
    const uint32_t to = nowUs(), us = to - sFreezeFromUs;
    const uint8_t by = sFreezeBy;
    sHead.freezeN[by]++;
    sHead.freezeSumUs[by] += us;
    if (us > sHead.freezeMaxUs[by]) sHead.freezeMaxUs[by] = us;
    if (us >= OT_HOLD_SHORT_US) otHoldRingPush(sFreeze, sFreezeFromUs, to, by, sKeepFromUs);
    else {
      sHead.shortN++;
      if ((int32_t)(to - sKeepFromUs) > 0) sFrameShortUs += us;
    }
  }
  __real_spi_flash_enable_interrupts_caches_and_other_cpu();
}
}

// ---------------------------------------------------------------------------------------------------------------
// The run time of async_tcp, to see whether an open handler ran or waited. A sample is of use when it is from shortly before
// "due": the loop takes one at its passes, and async_tcp takes one at the start of each handler in the first second of a frame,
// because while files are uploaded the loop can stand still from long before "due".
struct OtHoldSample { uint32_t us, runUs; };
static OtHoldSample sPassSample = {0, 0};  // written by the loop
static OtHoldSample sOpenSample = {0, 0};  // written by async_tcp; the loop reads it with the interrupts masked
static uint32_t sSendRunUs = 0;            // the loop, just before it sends

static uint32_t taskRunUs(TaskHandle_t task)
{
  if (task == nullptr) return 0;
  TaskStatus_t st;
  vTaskGetInfo(task, &st, pdFALSE, eRunning);     // no stack scan, and a state that is given is not looked up
  return (uint32_t)st.ulRunTimeCounter;           // up to the last task switch
}

// ---------------------------------------------------------------------------------------------------------------
// The handlers of async_tcp and the named calls of the loop. The depth is kept outside a window too, so a window that opens
// halfway a handler knows since when it is open.
struct OtHoldOpen { volatile uint32_t depth; volatile uint32_t fromUs; volatile uint8_t bits; };
static OtHoldOpen sOpenHandler, sOpenCall;

static void openOne(OtHoldOpen& o, uint8_t bit)
{
  if (o.depth == 0) { o.fromUs = nowUs(); o.bits = 0; }
  o.bits = o.bits | bit;
  o.depth = o.depth + 1U;
}
template <uint32_t N> static void closeOne(OtHoldOpen& o, OtHoldRing<N>& r)
{
  if (o.depth == 0) return;
  if (o.depth == 1 && sArmed) otHoldRingPush(r, o.fromUs, nowUs(), o.bits, sKeepFromUs);
  o.depth = o.depth - 1U;
}

void otHoldHandlerOpen(uint8_t bit)
{
  if (sArmed && sOpenHandler.depth == 0 && (int32_t)(nowUs() - sKeepFromUs) <= 0) {
    // The counter of the running task stands still until a task switch. A yield books it, also when this task goes on, and it lets no
    // task of a lower priority in. Without it, time from before the sample would count as after "due".
    const uint32_t before = taskRunUs(sAsync);
    taskYIELD();
    sOpenSample = { nowUs(), taskRunUs(sAsync) };
    if (sOpenSample.runUs - before > sHead.bookedMaxUs) sHead.bookedMaxUs = sOpenSample.runUs - before;
  }
  openOne(sOpenHandler, bit);
}
void otHoldHandlerClose() { closeOne(sOpenHandler, sHandler); }
bool otHoldCallOpen(uint8_t bit)
{
  if (sLoop == nullptr || xTaskGetCurrentTaskHandle() != sLoop) return false;
  openOne(sOpenCall, bit);
  return true;
}
void otHoldCallClose() { closeOne(sOpenCall, sCall); }
void otHoldUploadStart() { if (sArmed) sHead.uploads++; }

// Arm D: an experiment, not a fix. async_tcp gives way after each written piece, so the loop gets the core.
static volatile uint32_t sPauseMs = 0;
void otHoldPause() { if (sPauseMs != 0) vTaskDelay(pdMS_TO_TICKS(sPauseMs)); }

// ---------------------------------------------------------------------------------------------------------------
// The loop: its steps, and its samples of the run time. One every 10 ms, from 100 ms after the start of a frame (it takes 34 ms).
static uint32_t sPrevStartUs = 0, sAnswerUs = 0, sWindowMs = 0;
static bool sAnswered = false;
static uint32_t sStepAtUs = 0, sStepUs = 0;
static uint8_t sStepTag = 0, sStepFrom = 0, sStepTo = 0;

void otHoldStep(uint8_t tag)
{
  if (!sArmed) return;
  const uint32_t t = nowUs();
  if (sStepTag != 0 && (int32_t)(t - sKeepFromUs) > 0 && t - sStepAtUs > sStepUs) { sStepUs = t - sStepAtUs; sStepFrom = sStepTag; sStepTo = tag; }
  sStepAtUs = t;
  sStepTag = tag;
}

void otHoldPass(uint32_t prevEndUs)
{
  if (!sArmed) return;
  const uint32_t t = nowUs();
  if (t - sPrevStartUs < 100000U) return;
  if (sPassSample.us != 0 && t - sPassSample.us < 10000U) return;
  if ((int32_t)(t - otHoldDueUs(sPrevStartUs, prevEndUs, sAnswered, sAnswerUs)) > 0) return;
  sPassSample = { t, taskRunUs(sAsync) };
}

// Read before the send: async_tcp can come in between the send and the record, and that time is not of this hold.
uint32_t otHoldSending()
{
  if (sArmed) sSendRunUs = taskRunUs(sAsync);
  return nowUs();
}

void otHoldAnswer(uint32_t answerUs) { sAnswered = true; sAnswerUs = answerUs; }

// ---------------------------------------------------------------------------------------------------------------
// The window. The web task asks, the loop does it at the next frame, so every counter starts at the same frame.
enum : uint8_t { ASK_NOTHING = 0, ASK_START, ASK_STOP };
static volatile uint8_t sAsk = ASK_NOTHING;
static volatile uint32_t sAskPauseMs = 0;

bool otHoldAsk(bool start, uint32_t pauseMs)
{
  if (start) {
    if (!sRec) sRec = (OtHoldRecord*)heap_caps_malloc(OT_HOLD_RECORDS * sizeof(OtHoldRecord), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (!sTaken) sTaken = (OtHoldSpan*)heap_caps_malloc(OT_HOLD_TAKEN * sizeof(OtHoldSpan), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (!sRec || !sTaken) return false;
    sAskPauseMs = pauseMs;
  }
  sAsk = start ? ASK_START : ASK_STOP;
  return true;
}
bool otHoldBusy() { return sArmed || sAsk != ASK_NOTHING; }

// Between two frames. startUs is the start bit of the frame that just went out.
static void nextFrame(uint32_t startUs)
{
  sPrevStartUs = startUs;
  sKeepFromUs = startUs + OT_HOLD_GAP_US;
  sAnswered = false;
  sStepUs = 0; sStepFrom = 0; sStepTo = 0;
  sPassSample = { 0, 0 };
  sFrameFreezes = 0; sFrameReady = 0; sFrameBlocked = 0; sFrameShortUs = 0;
}

// The run time so far, taken off at the start of the window and added at its end.
static void addIpcRun(uint32_t sign)
{
  sHead.ipcRunUs[0] += sign * taskRunUs(xTaskGetHandle("ipc0"));
  sHead.ipcRunUs[1] += sign * taskRunUs(xTaskGetHandle("ipc1"));
}

static void openWindow(uint32_t startUs)
{
  sLoop = xTaskGetCurrentTaskHandle();
  sAsync = xTaskGetHandle("async_tcp");
  memset(&sHead, 0, sizeof(sHead));
  memcpy(sHead.magic, "OTHOLD1", 8);
  sHead.headBytes = sizeof(OtHoldHead);
  sHead.recordBytes = sizeof(OtHoldRecord);
  sPauseMs = sAskPauseMs;
  sHead.pauseMs = sPauseMs;
  uint32_t id = 0;
  if (esp_flash_read_id(esp_flash_default_chip, &id) == ESP_OK) sHead.flashId = id;
  sFreeze.tail = sFreeze.head; sHandler.tail = sHandler.head; sCall.tail = sCall.head;
  sStepTag = 0;
  nextFrame(startUs);
  addIpcRun(0U - 1U);
  sWindowMs = millis();
  sArmed = true;
}

static void closeWindow()
{
  sArmed = false;
  sPauseMs = 0;
  sHead.windowMs = millis() - sWindowMs;
  addIpcRun(1U);
}

static uint16_t cap16(uint32_t v) { return v > 0xFFFFU ? 0xFFFFU : (uint16_t)v; }

static uint8_t openBits(const OtHoldSpan* s, uint32_t n, uint32_t dueUs)
{
  uint8_t bits = 0;
  for (uint32_t i = 0; i < n; i++) if ((int32_t)(s[i].toUs - dueUs) > 0) bits |= s[i].tag;
  return bits;
}

static void recordFrame(uint32_t prevEndUs, uint32_t startUs, bool haveStart)
{
  OtHoldSpan *f = sTaken, *h = f + OT_HOLD_FREEZES, *c = h + OT_HOLD_HANDLERS;
  uint32_t nf = 0, nh = 0, nc = 0;
  // async_tcp can interrupt this function between any two lines, so what it writes is read as one.
  noInterrupts();
  const OtHoldSample o = sOpenSample;
  const uint32_t headH = sHandler.head;
  const bool handlerOpen = sOpenHandler.depth != 0;
  const OtHoldSpan openH = { sOpenHandler.fromUs, startUs, sOpenHandler.bits };
  interrupts();
  bool ok = otHoldRingTake(sFreeze, sFreeze.head, f, &nf);
  ok = otHoldRingTake(sHandler, headH, h, &nh) && ok;
  ok = otHoldRingTake(sCall, sCall.head, c, &nc) && ok;
  if (handlerOpen) { if (nh < OT_HOLD_HANDLERS) h[nh++] = openH; else ok = false; }
  if (sOpenCall.depth != 0) { if (nc < OT_HOLD_CALLS) c[nc++] = { sOpenCall.fromUs, startUs, sOpenCall.bits }; else ok = false; }
  otHoldStep(sStepTag);                                             // the step that is still open

  const uint32_t due = otHoldDueUs(sPrevStartUs, prevEndUs, sAnswered, sAnswerUs);
  const OtHoldParts p = otHoldSplit(f, nf, h, nh, c, nc, due, startUs);
  OtHoldRecord r;
  memset(&r, 0, sizeof(r));
  r.tMs = millis() - sWindowMs;
  r.gapUs = startUs - sPrevStartUs;
  r.dueOffUs = due - sPrevStartUs;
  r.lateUs = (int32_t)(startUs - due);
  r.freezeLeftUs = otHoldFreezeLeftUs(f, nf, due);
  r.asyncFreezeUs = p.asyncFreezeUs; r.handlerUs = p.handlerUs; r.callFreezeUs = p.callFreezeUs; r.callUs = p.callUs;
  r.sharedUs = p.sharedUs; r.loopFreezeUs = p.loopFreezeUs; r.otherFreezeUs = p.otherFreezeUs;
  r.seq = cap16(sHead.frames);
  OtHoldSample at = sPassSample;                                    // the one closest to "due"; that of a handler can be of an earlier frame
  if (o.us - sPrevStartUs <= due - sPrevStartUs && (at.us == 0 || (int32_t)(o.us - at.us) > 0)) at = o;
  if (at.us != 0) {
    r.asyncRun100us = cap16((sSendRunUs - at.runUs) / 100U);
    r.lead100us = cap16((int32_t)(due - at.us) > 0 ? (due - at.us) / 100U : 0U);
  }
  r.stepMs = cap16(sStepUs / 1000U); r.stepFrom = sStepFrom; r.stepTo = sStepTo;
  r.shortFreeze10us = cap16(sFrameShortUs / 10U);
  r.freezes = cap16(sFrameFreezes); r.loopReady = cap16(sFrameReady); r.loopBlocked = cap16(sFrameBlocked);
  r.handlers = openBits(h, nh, due); r.calls = openBits(c, nc, due);
  const bool noTask = otHoldNoTaskInTime(r.dueOffUs, r.freezeLeftUs);
  r.flags = (uint8_t)((sAnswered ? OT_HOLD_F_ANSWERED : 0) | (haveStart ? 0 : OT_HOLD_F_NO_START) | (ok ? 0 : OT_HOLD_F_LOST) | (noTask ? OT_HOLD_F_NO_TASK : 0));
  r.cls = otHoldClass(r.gapUs, p);

  sHead.frames++;
  if (r.cls != OT_HOLD_ON_TIME) sHead.lateFrames++;
  if (noTask) sHead.noTaskFrames++;
  if (!ok) sHead.ringLost++;
  const uint32_t over = r.dueOffUs > OT_HOLD_GAP_US ? r.dueOffUs - OT_HOLD_GAP_US : 0U;
  otHoldSumAdd(sHead.late, r.lateUs > 0 ? (uint32_t)r.lateUs : 0U);
  otHoldSumAdd(sHead.dueOver, over);
  otHoldSumAdd(sHead.left, r.freezeLeftUs);
  otHoldSumAdd(sHead.need, over + r.freezeLeftUs);
  if (r.cls != OT_HOLD_ON_TIME || noTask || !ok) {
    if (sHead.records < OT_HOLD_RECORDS) sRec[sHead.records++] = r;
    else sHead.recordsLost++;
  }
}

bool otHoldFrame(uint32_t prevEndUs, uint32_t startStampUs, bool haveStart)
{
  if (!sArmed && sAsk == ASK_NOTHING) return false;
  const uint32_t startUs = startStampUs + OT_HOLD_LEAD_IN_US;
  if (sArmed) {
    recordFrame(prevEndUs, startUs, haveStart);
    nextFrame(startUs);
  }
  const uint8_t ask = sAsk;
  if (ask == ASK_NOTHING) return false;
  if (sArmed) closeWindow();
  if (ask == ASK_START) openWindow(startUs);
  sAsk = ASK_NOTHING;
  return ask == ASK_START;
}

// The answer is the head and the records behind each other. Only with the window closed, so nothing changes under it.
size_t otHoldRead(uint8_t* buf, size_t maxLen, size_t index)
{
  const size_t total = sizeof(sHead) + sHead.records * sizeof(OtHoldRecord);
  size_t n = 0;
  while (n < maxLen && index + n < total) {
    const size_t at = index + n;
    const bool inHead = at < sizeof(sHead);
    const uint8_t* from = inHead ? (const uint8_t*)&sHead + at : (const uint8_t*)sRec + (at - sizeof(sHead));
    size_t k = (inHead ? sizeof(sHead) : total) - at;
    if (k > maxLen - n) k = maxLen - n;
    memcpy(buf + n, from, k);
    n += k;
  }
  return n;
}
#endif // OTGW_HOLD_TRACE
