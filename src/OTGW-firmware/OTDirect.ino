/*
***************************************************************************
**  Program  : OTDirect.ino
**  Version  : v2.1.0-beta.15
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Direct GPIO OpenTherm driver for OTGW32 (ESP32-S3, no PIC).
**  Uses the project-pinned OpenTherm.h library to drive the OT bus via
**  GPIO interrupts and hardware-timer Manchester encoding. This module
**  requires support for async/non-blocking requests and slave mode.
**
**  Frame bridge pattern: 32-bit OT frames are formatted as 9-char text
**  strings (e.g. "B%08lX") and fed into processOT(), reusing the entire
**  existing parser/MQTT/REST/WebSocket stack unchanged.
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.
***************************************************************************
*/

#if HAS_DIRECT_OT

#include <OpenTherm.h>
#include <new>                // placement new for the OT line objects (otdBindLinePins, TASK-3524)

// ---------------------------------------------------------------------------
// Per-module conditional debug — toggle with key '6' in telnet debug menu
// ---------------------------------------------------------------------------
#define OTDDebugTf(fmt, ...)  DEBUG_GATED(bOTDirect, DBGREC_OTDIRECT, DebugTfX, fmt,  ##__VA_ARGS__)
#define OTDDebugTln(s)        DEBUG_GATED(bOTDirect, DBGREC_OTDIRECT, DebugTlnX, s)
#define OTDDebugf(fmt, ...)   DEBUG_GATED(bOTDirect, DBGREC_OTDIRECT, DebugfX, fmt,   ##__VA_ARGS__)

// ---------------------------------------------------------------------------
// OT line GPIOs of the active board profile (ADR-357, TASK-3524): the OTGW32 board, or the DIYLESS OpenTherm
// shields stacked on a LOLIN S3 Mini (boardmode 4). Fixed boards: the compile-time pins.
// ---------------------------------------------------------------------------
static int otdMasterInPin() {
#if HAS_RUNTIME_HW_DETECT
  return boardProfileAt(comboActivePinMap()).otMasterIn;
#else
  return PIN_OT_MASTER_IN;
#endif
}
static int otdMasterOutPin() {
#if HAS_RUNTIME_HW_DETECT
  return boardProfileAt(comboActivePinMap()).otMasterOut;
#else
  return PIN_OT_MASTER_OUT;
#endif
}
static int otdSlaveInPin() {
#if HAS_RUNTIME_HW_DETECT
  return boardProfileAt(comboActivePinMap()).otSlaveIn;
#else
  return PIN_OT_SLAVE_IN;
#endif
}
static int otdSlaveOutPin() {
#if HAS_RUNTIME_HW_DETECT
  return boardProfileAt(comboActivePinMap()).otSlaveOut;
#else
  return PIN_OT_SLAVE_OUT;
#endif
}

// ---------------------------------------------------------------------------
// OpenTherm interface instances — master talks to boiler, slave listens to thermostat
// ---------------------------------------------------------------------------
// TASK-1980: the library itself keeps the boiler line usable without a valid answer (pinned to
// rvdbreemen/opentherm_library fix-timer-wrap, upstream PR Phunkafizer/opentherm_library#1), so a plain
// OpenTherm instance is enough.
// The line GPIOs follow the board profile, which is known only after settings and board detection, and the
// library keeps its pins const. So both lines live in static storage: built on the OTGW32 pins at start-up and
// rebuilt on the active profile's pins by otdBindLinePins() in initOTDirect(), before the first begin().
// Line binding design: Crash-Evans, rvdbreemen/OTGW-firmware#716 (TASK-3524).
alignas(OpenTherm) static unsigned char otMasterStore[sizeof(OpenTherm)];
static OpenTherm& otMaster = *new (otMasterStore) OpenTherm(PIN_OT_MASTER_IN, PIN_OT_MASTER_OUT);
// TASK-3522: OT timing statistics, a measuring tool with no behaviour change, prerelease builds only. otMaster stays a
// plain library OpenTherm (TASK-1980). OTDTimingAccess is never instantiated: a derived class may name the library's
// protected TX timer, TX index and TX callback, and a pointer to member taken through it applies to the plain object
// (no library change; the three names exist in library 51aa68e and e150abf). otdTimingHook() puts txIsr in front of
// the library's own callback: it records how late the interrupt was entered, then calls the library callback unchanged.
// Limits: it measures interrupt ENTRY, not the line (output stage and rise time are not in it), on the unit's own clock,
// so it is a relative tool. A line that sends with RMT has no interrupt per edge: its histogram stays empty, and its frames,
// gaps, stalls and relay latency are counted by the loop task (otdTimingNoteRmtFrame below).
#if defined(_VERSION_PRERELEASE)
#include "OTTimingStats.h"
static OTTimingStats otdTiming = {};              // written in the TX interrupt (timer line) or by the loop task (RMT line)
static volatile bool otdTimingRelayPending = false;
static volatile uint32_t otdTimingRelayFromUs = 0;
static volatile uint8_t otdTimingHookErr = 9;     // 0 = hooked; 1 = no TX timer; 2 = the driver refused the callback; 9 = never hooked
static volatile uint32_t otdTimingAcceptedUs = 0; // stop bit of the thermostat frame that waits to be relayed
#endif
#if defined(_VERSION_PRERELEASE) && defined(SOC_GPTIMER_SUPPORTED) && SOC_GPTIMER_SUPPORTED
struct OTDTimingAccess : public OpenTherm {
  static gptimer_handle_t timerOf(OpenTherm& line) { return line.*(&OTDTimingAccess::txTimer); }
  static bool txIsr(gptimer_handle_t timer, const gptimer_alarm_event_data_t* eData, void* uData);
};
// In the TX interrupt: integer only, no logging, no allocation, no lock; the record functions are forced inline (IRAM).
// The library callback runs FIRST, so the edge is on the pad before any bookkeeping: code in front of it would delay
// the edge, and by a different amount on the first edge of a frame. Only the frame index is read before it (one load,
// the same on every edge). The lateness comes from the count the driver latched, so it does not move with this order.
bool IRAM_ATTR OTDTimingAccess::txIsr(gptimer_handle_t timer, const gptimer_alarm_event_data_t* eData, void* uData) {
  OpenTherm* line = static_cast<OpenTherm*>(uData);
  const bool frameStart = (line->*(&OTDTimingAccess::txIndex) == 0);   // first edge of a master frame
  const bool yield = OpenTherm::onTxTimer(timer, eData, uData);
  otTimingRecordEdge(otdTiming, otTimingLateUs(eData->count_value));
  if (frameStart) {
    const uint32_t nowUs = (uint32_t)esp_timer_get_time();
    otTimingRecordFrame(otdTiming, nowUs);
    if (otdTimingRelayPending) { otdTimingRelayPending = false; otTimingRecordRelay(otdTiming, otTimingElapsedUs(nowUs, otdTimingRelayFromUs)); }
  }
  return yield;
}
// After otMaster.begin(): a new timer, not started, with the library callback registered. Replacing the callback is
// allowed on an enabled timer once the driver has its interrupt (IDF gptimer.c: the state check sits in the lazy install
// only), so the timer is not disabled here: no step of this hook can leave the line without a working timer. If the
// driver refuses, the library callback stays, the bus works as before and the endpoint shows hook = 2.
static void otdTimingHook() {
  gptimer_handle_t tmr = OTDTimingAccess::timerOf(otMaster);
  otTimingForgetLastFrame(otdTiming);             // a restart of the line is not a stall
  otdTimingRelayPending = false;
  if (tmr == NULL) { otdTimingHookErr = 1; return; }
  gptimer_event_callbacks_t cbs = { .on_alarm = OTDTimingAccess::txIsr };
  otdTimingHookErr = (gptimer_register_event_callbacks(tmr, &cbs, &otMaster) == ESP_OK) ? 0 : 2;
}
#else
static inline void otdTimingHook() {}
#endif
// TASK-3522 RMT frame count begin
// TASK-3339 (register entry 703): millis() of the first message to the boiler that is the gateway's own, since the boot; 0 = none
// yet. In every build, a stable one too: SAT counts its silence after a boot from here. A frame of the thermostat that is passed
// on does not count. Written and read by the loop task only (setup() runs in the same task), on a timer line and on an RMT line.
static uint32_t otdOwnFirstMs = 0;
static void otdNoteOwnFrame(uint32_t sentMs) { if (otdOwnFirstMs == 0) otdOwnFirstMs = sentMs ? sentMs : 1; }
#if defined(_VERSION_PRERELEASE)
// The interrupt above never runs for a frame that RMT plays, so the task that sends the frame counts it. sentUs is taken just
// before the send; the start bit follows after the lead-in (RMT_LEAD_IN_US, OpenTherm.cpp:27, not exported). Limits: a task
// that is held up between the stamp and the send makes the frame look that much earlier, so a gap is good to well under a
// millisecond only while the task runs on; it is not a measurement of the line.
// The record runs with the interrupts masked, like otdTimingClear(): the POST that clears comes from async_tcp, which runs on the
// same core with a higher priority and could otherwise clear in the middle of it (a false stall and a huge gap).
// The first frame since boot is noted here for both transmitters; on a timer line its start is good to about 1 ms.
static void otdTimingNoteRmtFrame(uint32_t sentUs) {
  const uint32_t startUs = sentUs + 200U;
  otTimingNoteFirstFrame(otdTiming, startUs);
#if defined(OPENTHERM_TX_RMT) && defined(SOC_RMT_SUPPORTED) && SOC_RMT_SUPPORTED
  if (!otMaster.rmtTxActive()) return;            // a timer line is counted in its interrupt
  noInterrupts();
  otTimingRecordFrame(otdTiming, startUs);
  if (otdTimingRelayPending) { otdTimingRelayPending = false; otTimingRecordRelay(otdTiming, otTimingElapsedUs(startUs, otdTimingRelayFromUs)); }
  interrupts();
#endif
}
#endif
// One blocking request of the boot handshake. A frame that did not start is not counted.
static unsigned long otdBootSend(unsigned long request) {
  const uint32_t sentMs = millis();
  bool started = otMaster.isReady();                // a timer line refuses only when it is not ready
#if defined(OPENTHERM_TX_RMT) && defined(SOC_RMT_SUPPORTED) && SOC_RMT_SUPPORTED
  const uint32_t doneBefore = otMaster.rmtTxFramesDone();
  if (otMaster.rmtTxActive()) started = false;      // RMT can refuse after that too: its frame counter tells
#if defined(_VERSION_PRERELEASE)
  const uint32_t sentUs = (uint32_t)esp_timer_get_time();
#endif
#endif
  const unsigned long response = otMaster.sendRequest(request);
#if defined(OPENTHERM_TX_RMT) && defined(SOC_RMT_SUPPORTED) && SOC_RMT_SUPPORTED
  if (otMaster.rmtTxFramesDone() != doneBefore) started = true;
#if defined(_VERSION_PRERELEASE)
  if (started) otdTimingNoteRmtFrame(sentUs);
#endif
#endif
  if (started) otdNoteOwnFrame(sentMs);
  return response;
}
// TASK-3522 RMT frame count end
// TASK-1848: the thermostat side exposes its two Smart Power idle levels for PR=P. The library's own
// getSmartPowerState() (OpenTherm.cpp:540-544) returns LOW or HIGH and never MEDIUM, so it cannot give the
// PIC's three levels; the levels are protected members, read here without changing the library.
// TASK-3950 (GitHub #754): a closed port (never opened, or after end()) stays closed. The library's process() takes it for a broken
// reception, as it has no last edge, and makes it ready; otdCloseThermostatPort() then closed it again on every pass, and each end()
// writes the output pin, which the Arduino core answers with an error line on USB while that pin was never set as an output.
class OTDSlaveLine : public OpenTherm {
public:
  using OpenTherm::OpenTherm;
  bool isOpen() const { return rxStatus != OpenThermRxStatus::NOT_INITIALIZED; }
  void process() { if (isOpen()) OpenTherm::process(); }
  void end() { if (isOpen()) OpenTherm::end(); }
  bool txRaised()   const { return txIdleLevel; }   // PIC TransmitMode: raised idle current to the thermostat
  bool rxInverted() const { return rxIdleLevel; }   // PIC ReceiveModeT: thermostat line voltage inverted
  uint32_t lastRxEdgeUs() const { return (uint32_t)responseTimestamp; }   // TASK-3522: last edge of the thermostat frame (its stop bit)
};
alignas(OTDSlaveLine) static unsigned char otSlaveStore[sizeof(OTDSlaveLine)];
static OTDSlaveLine& otSlave = *new (otSlaveStore) OTDSlaveLine(PIN_OT_SLAVE_IN, PIN_OT_SLAVE_OUT, true);  // true = slave mode

// Rebuilds both lines on the GPIOs of the active board profile. Only before the lines are begun (no interrupt
// attached yet), so the start-up objects need no end(); the OTGW32 pins keep the start-up objects as they are.
static void otdBindLinePins() {
  if (otdMasterInPin() == PIN_OT_MASTER_IN && otdMasterOutPin() == PIN_OT_MASTER_OUT &&
      otdSlaveInPin() == PIN_OT_SLAVE_IN && otdSlaveOutPin() == PIN_OT_SLAVE_OUT) return;
  if (otdMasterInPin() < 0 || otdSlaveInPin() < 0) return;   // a board without OT-Direct lines: keep the start-up objects
  new (otMasterStore) OpenTherm(otdMasterInPin(), otdMasterOutPin());
  new (otSlaveStore) OTDSlaveLine(otdSlaveInPin(), otdSlaveOutPin(), true);
}

// TASK-3651: the pad capture is a bench tool, compiled only with -DOTGW_PAD_CAPTURE (a bench build:
// PLATFORMIO_BUILD_FLAGS=-DOTGW_PAD_CAPTURE). It links the RMT RX driver interrupt code into IRAM (about 1.2 KB) plus
// its buffers (about 0.5 KB) on every board, also where it never runs: on beta.704 that moved the internal heap start
// far enough that a Classic with PSRAM (.63) had a largest free block of 7668 B, under the 8192 B floor of
// /api/v2/device/info (restAPI.ino DEVICE_INFO_MIN_HEAP_BLOCK), so device/info answered 503 on every call.
#if defined(_VERSION_PRERELEASE) && defined(OTGW_PAD_CAPTURE) && defined(SOC_RMT_SUPPORTED) && SOC_RMT_SUPPORTED
#define OTD_PAD_CAPTURE 1
#else
#define OTD_PAD_CAPTURE 0
#endif

#if OTD_PAD_CAPTURE
// TASK-3522 pad capture begin (AC7)
// An RMT RX channel listens on the pad of the boiler-side TX pin and timestamps the edges of a transmitted frame in
// hardware (0.25 us ticks). The pad stays an output: the channel only adds an input path to it. The capture is the same
// for a frame sent from the timer interrupt and for one sent by RMT. The interrupt of the capture only notes that a
// capture is complete; the loop task turns it into mid-bit periods (OTTimingStats.h) and arms the next one, so a frame
// that starts before the loop has armed again is missed or cut (counted as bad), never measured wrong.
// Limits: the pad as the chip sees it, not the bus behind the output stage; the unit's own clock; not every frame.
// The capture is not free: the RMT driver copies symbols inside short critical sections that also hold off the TX
// timer interrupt (in the middle of a long frame, 3 ms after a frame, and when the next capture is armed). The edge
// that triggers the copy is the master line's own, so its next edge is 500 us away; an edge of the thermostat-side
// line can fall inside. Compare late_bins of a run with and without the capture before reading small differences.
#include <driver/rmt_rx.h>
#include <driver/gpio.h>
#define OTD_PAD_SYMBOLS 48                         // one RMT memory block: 96 levels, a frame has at most 68
static rmt_channel_handle_t otdPadRx = NULL;
static rmt_symbol_word_t otdPadSym[OTD_PAD_SYMBOLS];
static volatile uint32_t otdPadSymCount = 0;
static volatile bool otdPadDone = false;
static OTPadStats otdPad = {};
static volatile uint32_t otdPadSeq = 0;           // odd while the loop task updates otdPad (the only writer of otdPad)
static volatile bool otdPadClearReq = false;      // the endpoint asks, the loop task clears
static bool otdPadArmed = false;                  // a capture is waiting for a frame
static uint32_t otdPadArmRetryMs = 0;
static uint8_t otdPadErr = 9;                     // 0 = capturing; 1 new channel, 2 callback, 3 enable failed; 9 = never started
static uint32_t otdPadArmFail = 0;                // rmt_receive() refused
static uint32_t otdPadLastLevels = 0;             // the last capture, raw: number of levels and the first and last lengths
static uint16_t otdPadLastHead[4] = {0, 0, 0, 0};
static uint16_t otdPadLastTail = 0;
static bool IRAM_ATTR otdPadRxDone(rmt_channel_handle_t, const rmt_rx_done_event_data_t* e, void*) {
  otdPadSymCount = (uint32_t)e->num_symbols;
  otdPadDone = true;
  return false;
}
static void otdPadArm() {
  // Input path of the pad on again before every capture (one register bit, the output is not touched): a later
  // routing of an output signal to the pad (the RMT TX build does that per frame) is not proven to leave it on.
  gpio_input_enable((gpio_num_t)otdMasterOutPin());
  rmt_receive_config_t rc = {};
  rc.signal_range_min_ns = 2000;                  // shorter is a glitch (the filter holds at most 3187 ns)
  rc.signal_range_max_ns = 3000000;               // 3 ms without an edge ends the capture: longer than any level of a frame
  otdPadArmed = (rmt_receive(otdPadRx, otdPadSym, sizeof(otdPadSym), &rc) == ESP_OK);
  if (!otdPadArmed) otdPadArmFail++;
  otdPadArmRetryMs = millis();
}
// After otMaster.begin(): the pin is an output already. Once per boot; a restart of the line keeps the channel.
static void otdPadStart() {
  if (otdPadRx != NULL) return;
  const int pin = otdMasterOutPin();
  rmt_rx_channel_config_t cfg = {};
  cfg.gpio_num = (gpio_num_t)pin;
  cfg.clk_src = RMT_CLK_SRC_DEFAULT;
  cfg.resolution_hz = 1000000UL * OT_PAD_TICKS_PER_US;
  cfg.mem_block_symbols = OTD_PAD_SYMBOLS;
  if (rmt_new_rx_channel(&cfg, &otdPadRx) != ESP_OK) { otdPadRx = NULL; otdPadErr = 1; return; }
  gpio_pullup_dis((gpio_num_t)pin);               // the driver switched the pull-up on; the pad had none before
  rmt_rx_event_callbacks_t cbs = {};
  cbs.on_recv_done = otdPadRxDone;
  if (rmt_rx_register_event_callbacks(otdPadRx, &cbs, NULL) != ESP_OK) { otdPadErr = 2; return; }
  if (rmt_enable(otdPadRx) != ESP_OK) { otdPadErr = 3; return; }
  otdPadErr = 0;
  otdPadArm();
}
// Loop task: clear on request, one finished capture into the statistics, then arm the next.
static void otdPadLoop() {
  if (otdPadClearReq) {
    otdPadSeq = otdPadSeq + 1;
    otPadReset(otdPad);
    otdPadSeq = otdPadSeq + 1;
    otdPadClearReq = false;
  }
  if (!otdPadDone) {
    // An arm that was refused would leave the capture dead: try again once a second.
    if (otdPadErr == 0 && !otdPadArmed && (uint32_t)(millis() - otdPadArmRetryMs) >= 1000UL) otdPadArm();
    return;
  }
  otdPadDone = false;
  otdPadArmed = false;
  uint16_t dur[2 * OTD_PAD_SYMBOLS];
  const uint32_t syms = otdPadSymCount > OTD_PAD_SYMBOLS ? OTD_PAD_SYMBOLS : otdPadSymCount;
  const uint32_t n = otPadUnpack((const uint32_t*)otdPadSym, syms, dur, 2 * OTD_PAD_SYMBOLS);
  otdPadSeq = otdPadSeq + 1;
  otPadProcessFrame(otdPad, dur, n);
  otdPadLastLevels = n;
  for (uint32_t i = 0; i < 4; i++) otdPadLastHead[i] = (i < n) ? dur[i] : 0;
  otdPadLastTail = n ? dur[n - 1] : 0;
  otdPadSeq = otdPadSeq + 1;
  otdPadArm();
}
// Endpoint side (another task): ask the loop task to clear and wait for it, at most 50 ms. False = not cleared yet.
static bool otdPadClear() {
  otdPadClearReq = true;
  for (uint8_t i = 0; i < 50 && otdPadClearReq; i++) delay(1);
  return !otdPadClearReq;
}
// A copy that belongs together: retried while the loop task is in the middle of an update. False = may be torn.
// (void*: the build tool hoists a prototype of every function above the include that declares OTPadStats.)
static bool otdPadCopy(void* out) {
  for (uint8_t tries = 0; tries < 5; tries++) {
    const uint32_t before = otdPadSeq;
    memcpy(out, &otdPad, sizeof(otdPad));
    if ((before & 1U) == 0U && before == otdPadSeq) return true;
    delay(1);
  }
  return false;
}
// TASK-3522 pad capture end
#else
static inline void otdPadStart() {}
static inline void otdPadLoop() {}
#endif

#if defined(_VERSION_PRERELEASE)
// TASK-3522 timing endpoint begin
static uint32_t otdTimingSinceMs = 0;             // millis() of the last reset of the statistics (0 = since boot)
// Copy or clear with the interrupts masked for the length of a 160 byte copy (about a microsecond), so the numbers of
// one answer belong together. Loop task or async_tcp only, never from an interrupt.
static void otdTimingCopy(void* out) {
  noInterrupts();
  memcpy(out, &otdTiming, sizeof(otdTiming));
  interrupts();
}
static void otdTimingClear() {
  noInterrupts();
  otTimingReset(otdTiming);
  interrupts();
  otdTimingSinceMs = millis();
}
// max_relay_us runs from the stop bit of the thermostat frame to the first edge of the frame to the boiler, so it
// includes the time the frame waited for a busy bus. edges counts interrupt entries: 69 per frame, 0 on a
// line that sends with RMT; frames, max_gap_us, stalls and max_relay_us count on both. first_frame_ms is the time from the start
// of the application to the first master frame (ROM and bootloader time not in it; 0 = no frame yet), POST does not clear it. Reading or clearing
// masks the TX interrupt for the length of the copy: an edge that falls in it is that much late and is measured as
// such, so do not poll inside a measuring window.
// GET /api/v2/debug/ottiming: the OT timing statistics. POST clears them (start of a bench run). Prerelease builds only;
// a stable build has no such route. Limits of the tool: it measures the ENTRY of the TX timer interrupt, not the line
// (output stage and rise time are not in it), on the clock of the unit under test, so it is a relative tool: absolute
// claims need a logic analyzer or the PIC diagnostic. late_bins[i] counts entries that were i*10 to i*10+9 us late, the
// last bin takes everything from 310 us up; p50 and p99 are the upper edge of their bin. hook is 0 when the statistics
// are in front of the TX callback (1 = no TX timer, 2 = the driver refused the callback, 9 = never hooked); a build that sends with RMT has no edge interrupts.
void handleDebugOtTiming(HTTPMethod method)
{
  if (!checkHttpAuth()) return;
  if (method != HTTP_GET && method != HTTP_POST) { sendApiMethodNotAllowed(F("GET, POST")); return; }
  bool padCleared = true;
  if (method == HTTP_POST) {
    otdTimingClear();
#if OTD_PAD_CAPTURE
    padCleared = otdPadClear();
#endif
  }
  (void)padCleared;
  OTTimingStats s;
  otdTimingCopy(&s);
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();
    je.beginObject(F("ottiming"));
    je.field(F("hook"), (uint32_t)otdTimingHookErr);
    je.field(F("window_ms"), (uint32_t)(millis() - otdTimingSinceMs));
    je.field(F("bin_us"), (uint32_t)OT_TIMING_BIN_US);
    je.field(F("edges"), otTimingEdges(s));
    je.field(F("max_late_us"), s.maxLateUs);
    je.field(F("p50_late_us"), otTimingPercentileUs(s, 50));
    je.field(F("p99_late_us"), otTimingPercentileUs(s, 99));
    je.field(F("frames"), s.frames);
    je.field(F("max_gap_us"), s.maxGapUs);
    je.field(F("max_relay_us"), s.maxRelayUs);
    je.field(F("stalls"), s.stalls);
    je.field(F("first_frame_ms"), (uint32_t)((s.firstFrameUs + 999U) / 1000U));
    je.beginArray(F("late_bins"));
    for (uint32_t b = 0; b < OT_TIMING_BINS; b++) je.value(s.bins[b]);
    je.endArray();
    je.endObject();
#if !OTD_PAD_CAPTURE
    // TASK-3651: a build without -DOTGW_PAD_CAPTURE says so instead of leaving the object out silently.
    je.beginObject(F("pad"));
    je.field(F("compiled"), false);
    je.endObject();
#else
    // The pad capture (AC7): mid-bit periods of whole captured frames. period_bins[i] counts periods of 900 + i*10 us
    // up to the next bin, the last bin includes 1150 us; below and above are outside that window. Times in ticks of
    // 1/ticks_per_us us, mean and sd in 0.01 us. last_* is the newest capture, raw, to see why frames are bad.
    {
      OTPadStats p;
      const bool whole = otdPadCopy(&p);
      char num[24];
      je.beginObject(F("pad"));
      je.field(F("compiled"), true);
      je.field(F("err"), (uint32_t)otdPadErr);
      je.field(F("torn"), (uint32_t)(whole ? 0 : 1));              // 1 = the copy may mix two states, read again
      je.field(F("clear_pending"), (uint32_t)(padCleared ? 0 : 1)); // 1 = the loop task has not cleared yet
      je.field(F("arm_fail"), otdPadArmFail);
      je.field(F("ticks_per_us"), (uint32_t)OT_PAD_TICKS_PER_US);
      je.field(F("frames"), p.frames);
      je.field(F("bad_frames"), p.badFrames);
      je.field(F("periods"), p.periods);
      je.field(F("below"), p.below);
      je.field(F("above"), p.above);
      je.field(F("min_ticks"), p.minTicks);
      je.field(F("max_ticks"), p.maxTicks);
      je.field(F("mean_cus"), otPadMeanCentiUs(p));
      je.field(F("sd_cus"), otPadStdDevCentiUs(p));
      snprintf_P(num, sizeof(num), PSTR("%lld"), (long long)p.sumDev);
      je.field(F("sum_dev_ticks"), num);
      snprintf_P(num, sizeof(num), PSTR("%llu"), (unsigned long long)p.sumSqDev);
      je.field(F("sumsq_dev_ticks"), num);
      je.field(F("last_levels"), otdPadLastLevels);
      je.field(F("last_tail"), (uint32_t)otdPadLastTail);
      je.beginArray(F("last_head"));
      for (uint32_t i = 0; i < 4; i++) je.value((uint32_t)otdPadLastHead[i]);
      je.endArray();
      je.beginArray(F("period_bins"));
      for (uint32_t b = 0; b < OT_PAD_BINS; b++) je.value(p.bins[b]);
      je.endArray();
      je.endObject();
    }
#endif
    // Which transmitter each line uses, and the RMT transmitter's own counters (0 on a line that sends with the timer).
    je.beginObject(F("tx"));
#if defined(OPENTHERM_TX_RMT) && defined(SOC_RMT_SUPPORTED) && SOC_RMT_SUPPORTED
    je.field(F("rmt_compiled"), true);
    for (uint8_t line = 0; line < 2; line++) {
      OpenTherm& ot = (line == 0) ? (OpenTherm&)otMaster : (OpenTherm&)otSlave;
      je.beginObject(line == 0 ? F("master") : F("slave"));
      je.field(F("rmt"), ot.rmtTxActive());
      je.field(F("frames_done"), ot.rmtTxFramesDone());
      je.field(F("alloc_fail"), ot.rmtTxAllocFailures());
      je.field(F("transmit_fail"), ot.rmtTxTransmitFailures());
      je.field(F("stall_aborts"), ot.rmtTxStallAborts());
      je.field(F("late_pad_switch"), ot.rmtTxLatePadSwitches());
      je.field(F("recover_fail"), ot.rmtTxRecoverFailures());
      je.endObject();
    }
#else
    je.field(F("rmt_compiled"), false);
#endif
    je.endObject();
    je.endObject();
  }
  restFinalize();
}
// Telnet state dump (handleDebug.ino): one line with the longest gap and the stall count, one with the transmitter in use.
void otdTimingTelnetLine()
{
  OTTimingStats s;
  otdTimingCopy(&s);
  Debugf(PSTR("ot_timing: frames=%lu max_gap_us=%lu stalls=%lu max_late_us=%lu max_relay_us=%lu first_frame_ms=%lu hook=%lu (own clock, relative)\r\n"),
         (unsigned long)s.frames, (unsigned long)s.maxGapUs, (unsigned long)s.stalls, (unsigned long)s.maxLateUs,
         (unsigned long)s.maxRelayUs, (unsigned long)((s.firstFrameUs + 999U) / 1000U), (unsigned long)otdTimingHookErr);
#if defined(OPENTHERM_TX_RMT) && defined(SOC_RMT_SUPPORTED) && SOC_RMT_SUPPORTED
  for (uint8_t line = 0; line < 2; line++) {
    OpenTherm& ot = (line == 0) ? (OpenTherm&)otMaster : (OpenTherm&)otSlave;
    Debugf(PSTR("ot_tx: %s tx=%s frames=%lu alloc_fail=%lu transmit_fail=%lu stall_aborts=%lu late_pad_switch=%lu recover_fail=%lu\r\n"),
           line == 0 ? "master" : "slave", ot.rmtTxActive() ? "rmt" : "timer", (unsigned long)ot.rmtTxFramesDone(),
           (unsigned long)ot.rmtTxAllocFailures(), (unsigned long)ot.rmtTxTransmitFailures(), (unsigned long)ot.rmtTxStallAborts(),
           (unsigned long)ot.rmtTxLatePadSwitches(), (unsigned long)ot.rmtTxRecoverFailures());
  }
#else
  Debugf(PSTR("ot_tx: timer transmitter on both lines (RMT transmitter not compiled in)\r\n"));
#endif
}
// TASK-3522 timing endpoint end
#endif

#if defined(OTGW_HOLD_TRACE)
// TASK-3920 hold trace begin (bench build only, OTHoldTraceHook.h)
// Two protected stamps of the library, on the same clock as esp_timer_get_time(). requestTimestamp is the start of a frame while it
// goes out and its end after that. Since TASK-4030 the library sets it just after the frame has started, no longer just before: a
// hold-up at that point now makes a frame look later than it was, before it made it look earlier.
struct OTDHoldAccess : public OpenTherm {
  static uint32_t stampUs(OpenTherm& line) { return (uint32_t)(line.*(&OTDHoldAccess::requestTimestamp)); }
  static uint32_t answerUs(OpenTherm& line) { return (uint32_t)(line.*(&OTDHoldAccess::responseTimestamp)); }
};
// Right after the send. When the frame is already over (the loop was held up for 34 ms just here) the start stamp is gone; then the
// stamp from before the send is used, and the record says so.
static void otdHoldSent(uint32_t endUs, uint32_t beforeSendUs, uint32_t doneBefore) {
  uint32_t startUs = OTDHoldAccess::stampUs(otMaster);
  const bool haveStart = otMaster.rmtTxFramesDone() == doneBefore;
  if (!haveStart) startUs = beforeSendUs;
  if (otHoldFrame(endUs, startUs, haveStart)) {
#if defined(_VERSION_PRERELEASE)
    otdTimingClear();   // a stable build has no ottiming counters
#endif
    state.heapdiag.iMaxLoopGapMs = 0;
  }
}
// POST /api/v2/debug/othold?act=start[&pause=<ms>] opens a window at the next frame, and clears ottiming and the longest loop gap with
// it. POST ?act=stop closes it. GET answers the closed window in binary (OtHoldHead, then the records); tools/bench/othold.py reads it.
void handleDebugOtHold(HTTPMethod method)
{
  if (!checkHttpAuth()) return;
  if (method == HTTP_POST) {
    const bool start = hasArgCompat("act") && strcasecmp_P(argCompat("act"), PSTR("start")) == 0;
    const bool stop = hasArgCompat("act") && strcasecmp_P(argCompat("act"), PSTR("stop")) == 0;
    const uint32_t pauseMs = hasArgCompat("pause") ? strtoul(argCompat("pause"), nullptr, 10) : 0;
    if ((!start && !stop) || pauseMs > 100) { webSend(400, F("text/plain"), F("act=start[&pause=0..100] or act=stop")); return; }
    if (!otHoldAsk(start, pauseMs)) { sendApiBusyLowHeap(); return; }
    webSend(200, F("text/plain"), F("at the next frame"));
    return;
  }
  if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET, POST")); return; }
  if (otHoldBusy()) { webSend(409, F("text/plain"), F("the window is open")); return; }
  AsyncWebServerResponse* resp = currentRequest->beginChunkedResponse(
      String(F("application/octet-stream")), [](uint8_t* buf, size_t maxLen, size_t index) -> size_t { return otHoldRead(buf, maxLen, index); });
  if (!resp) { sendApiBusyLowHeap(); return; }
  webApplyHeaders(resp);
  currentRequest->send(resp);
  g_responseSent = true;
}
// TASK-3920 hold trace end
#endif

// ADR-355: the RMT transmitter is compiled in with -DOPENTHERM_TX_RMT (set for esp32-combo in platformio.ini) and is used only on a
// board profile with BOARD_CAP_OT_TX_RMT (the OTGW32). DIYLESS and the PIC boards stay on the GPTimer path. A failed channel
// allocation keeps the GPTimer path and is logged; the counters of the OpenTherm object (rmtTx*()) are on the prerelease debug
// endpoint /api/v2/debug/ottiming ("tx") and in the telnet state dump (ot_tx lines).
// "static inline void": three words in front of the name keep the build tool from hoisting a prototype above the include of OpenTherm.h.
static inline void otdEnableRmtTx(OpenTherm& ot) {
#if defined(OPENTHERM_TX_RMT)
  if (boardProfileHas(comboActivePinMap(), BOARD_CAP_OT_TX_RMT)) {
    const bool wasActive = ot.rmtTxActive();
    const bool ok = ot.beginRmtTx();
    if (!wasActive) {
      OTDDebugTf(PSTR("OT-direct: RMT TX %s (core %d)\r\n"), ok ? "active" : "not available, GPTimer path stays", (int)xPortGetCoreID());
    }
  }
#else
  (void)ot;
#endif
}
// A line that sent with RMT and no longer does changed transmitter at run time (the library gave the channel up after failed
// stall recoveries): say so once per change. A line that was stopped on purpose (end()) has no new recovery failure and stays
// silent. Called from the OT-direct loop; cheap (a few reads per line).
static inline void otdRmtTxWatch() {
#if defined(OPENTHERM_TX_RMT)
  static bool was[2] = {false, false};
  static uint32_t seenFail[2] = {0, 0};
  for (uint8_t line = 0; line < 2; line++) {
    OpenTherm& ot = (line == 0) ? (OpenTherm&)otMaster : (OpenTherm&)otSlave;
    const bool now = ot.rmtTxActive();
    const uint32_t fails = ot.rmtTxRecoverFailures();
    if (was[line] && !now && fails != seenFail[line]) {
      OTDDebugTf(PSTR("OT-direct: %s line left the RMT transmitter, GPTimer path takes over (stall_aborts=%lu recover_fail=%lu)\r\n"),
                 line == 0 ? "master" : "slave", (unsigned long)ot.rmtTxStallAborts(), (unsigned long)ot.rmtTxRecoverFailures());
    }
    was[line] = now;
    seenFail[line] = fails;
  }
#endif
}

// ISR handlers — must be free functions for attachInterrupt
static void IRAM_ATTR masterISR() { otMaster.handleInterrupt(); }
static void IRAM_ATTR slaveISR()  { otSlave.handleInterrupt(); }


// Forward declarations for static helpers defined later in this file.
// ctags does not evaluate #if guards, so it may not generate these
// declarations when scanning a single-TU build (PlatformIO Arduino builder).
static unsigned long buildOTResponse(uint8_t type, uint8_t msgId, uint16_t data);
// TASK-1665/TASK-2984: true while a port 25238 bridge line is handed to sendPICSerial(), so the recorder logs it once,
// as EV_BRIDGE_IN, and not again as an OT-Direct command.
static volatile bool otdBridgeLine = false;
static unsigned long otdRelayedStatusFrame(unsigned long frame);
static uint16_t otdStatusReplyData(uint16_t thermostatData, uint16_t boilerData);
static unsigned long applyResponseModifiers(unsigned long response);
// TASK-466: TT=/TC= remote-override state machine helpers
static void setRemoteOverride(OTRemoteOverrideMode mode, float celsius);
static void applyOTDirectMode(OTDirectMode newMode, bool keepState = false);
static void otdApplyChosenMode(OTDirectMode newMode);   // TASK-3775
static OTDirectMode otdModeToRun(OTDirectMode chosen);
static void clearRemoteOverride();
static void onThermostatMsgID16(uint8_t msgType, uint16_t f88);
static uint16_t otdOperModeData(bool);                               // TASK-1906, defined with the MsgID 99 state
static bool otdRelayRead99(unsigned long, unsigned long &);           // TASK-1906, otdOper99 block
static unsigned long otdReply99(unsigned long);                       // TASK-1906, otdOper99 block
static void otdOnThermostatWrite99(uint16_t);                         // TASK-1906, otdOper99 block
static bool otdRelayRewrite(unsigned long, unsigned long &);          // TASK-1803, otdRelayRw block

// ---------------------------------------------------------------------------
// Master request scheduler — periodic polls and writes to the boiler
// ---------------------------------------------------------------------------
// TASK-3774 (ADR-378): as master about one frame per second, as the PIC without a thermostat. The entries share those turns, see
// scheduleMasterRequest(); an interval is what an entry gets when there are turns enough.
static constexpr uint32_t OT_FRAME_GAP_MS         = 1000;   // the default gap, and the longest: the spec wants a frame within 1.15 s (v4.2 :1101)
static constexpr uint32_t OT_FLOOD_GAP_MS         = 500;    // during SAT's start-up flood
static constexpr uint32_t OT_STATUS_INTERVAL_MS   = 2000;   // MsgID 0 (status): SAT sees the flame through it
static constexpr uint32_t OT_STATUS_FIRST_MS      = 3000;   // MsgID 0: at this age it goes first; also its interval until the unknown Data-IDs are known
static constexpr uint32_t OT_TEMP_INTERVAL_MS     = 10000;  // MsgID 25, the flow temperature: SAT hands back after 60 s without it
static constexpr uint32_t OT_MID_INTERVAL_MS      = 15000;  // return temperature, modulation and the WRITE of MsgID 1
static constexpr uint32_t OT_WRITE_INTERVAL_MS    = 30000;  // the other writes (keep boiler values alive) and the water pressure
static constexpr uint32_t OT_READ_INTERVAL_MS     = 60000;  // the other temperatures and measurements
static constexpr uint32_t OT_SLOW_INTERVAL_MS     = 600000; // configuration, counters, diagnostics
static constexpr uint32_t OT_UNKNOWN_RETRY_MS     = 30000;  // an ID answered Unknown-DataID once or twice is asked again after this

// Status flags to send in MsgID 0 (master status byte)
static uint8_t otMasterStatusFlags = 0x01;  // bit0=CH enable: board default on; in master mode buildStatusRequest() decides what the boiler sees
// CH= state, mirrors the PIC's CHModeOff: set by CH=0, cleared by CH=1, persists until the next CH=.
// It only reaches bit0 of MsgID 0 while a CS override is active (otdEffectiveMasterFlags).
static bool otChModeOff = false;

// Current operating mode (gateway/monitor/bypass/master)
static OTDirectMode otCurrentMode = OTD_MODE_GATEWAY;

// Inline mode checks — single source of truth is otCurrentMode
#define IS_BYPASS_MODE()   (otCurrentMode == OTD_MODE_BYPASS)
#define IS_MONITOR_MODE()  (otCurrentMode == OTD_MODE_MONITOR)
#define IS_MASTER_MODE()   (otCurrentMode == OTD_MODE_MASTER)
#define IS_LOOPBACK_MODE() (otCurrentMode == OTD_MODE_LOOPBACK)

// Set by the settings path when OTDmode is written (TASK-1702); loopOTDirect() applies it on
// the loop task. The settings POST runs on the async_tcp task, so it only raises this flag.
// The release store publishes settings.otd.iMode, written just before, to the acquiring loop.
static bool otdModeSettingPending = false;

void otdModeSettingChanged() { __atomic_store_n(&otdModeSettingPending, true, __ATOMIC_RELEASE); }
void otdModeSettingCancel()  { __atomic_store_n(&otdModeSettingPending, false, __ATOMIC_RELEASE); }

// otdModeFromSetting: the mode the bus runs for a stored OTDmode value. Bypass needs the
// relay on the board and enabled in the settings; without it the gateway runs Gateway.
static OTDirectMode otdModeFromSetting(int iMode) {
  OTDirectMode mode = static_cast<OTDirectMode>(constrain(iMode, 0, 4));
#if !HAS_BYPASS_RELAY
  if (mode == OTD_MODE_BYPASS) mode = OTD_MODE_GATEWAY;
#else
  if (mode == OTD_MODE_BYPASS && !settings.otd.bHasBypassRelay) {
    OTDDebugTln(F("OT-direct: Bypass relay not enabled in settings, using gateway mode"));
    mode = OTD_MODE_GATEWAY;
  }
#endif
  return mode;
}

// ---------------------------------------------------------------------------
// Parity helper — sets bit 31 to make total number of 1-bits even
// ---------------------------------------------------------------------------
static inline void setOTParityBit(unsigned long &frame) {
  frame &= 0x7FFFFFFFUL;
  uint32_t p = frame;
  p ^= (p >> 16); p ^= (p >> 8); p ^= (p >> 4); p ^= (p >> 2); p ^= (p >> 1);
  if (p & 1) frame |= 0x80000000UL;
}

// Thermostat connectivity tracking — detect disconnect (checkThermostatTimeout)
static bool     otThermostatSeen    = false;   // at least one frame received since boot
static uint32_t otLastThermostatMs  = 0;       // millis() of last thermostat frame

// Phase 1: Additional master status flags (moved here: used before original definition)
static bool otSummerMode       = false;     // SM= summer mode (bit5 of MsgID 0 master status)

// Phase 4: Message interval: the MI= gap is settings.otd.iMsgInterval, read at every turn, so the settings page works at once as well.
// The page writes it on another task. That is safe without a lock: one aligned 16 bit number, limited to 100..1275 before the write.
static uint32_t otLastAnySendMs  = 0;       // timestamp of last frame sent
// TASK-1954: the master waits 100 ms (MWT) from the END of the previous conversation before it starts a new one
// (OT spec v4.2 :1100). MI= counts from the start of the previous send, so with a late boiler answer it alone could
// start the next frame inside the MWT. handleMasterResponse() stamps the end of every real bus conversation.
static constexpr uint32_t OTD_MWT_MS = 100;
static uint32_t otdLastConvEndMs = 0;

// FS= stored and answered like the PIC (gateway.asm 6.6 SetFailSafety :5252-5259: the PIC's fail-safe start in
// monitor mode after a watchdog reset); it has no effect on OT-Direct (TASK-1950)
static bool otFailSafeEnabled    = true;    // default: enabled

// TASK-1845: manual DHW push (HW=P) as the PIC 6.8 (gateway.asm: StartDHWPush/PushOperModes 3270-3288, MessageID99
// 3218-3262, readstatus 2720-2747, statusreturn/dhwpushcheck 2753-2797). The flags carry the PIC names. Declared here
// because otdRelayedStatusFrame() and buildStatusRequest() read otPushSpoof before the push functions.
static bool    otPushManual  = false;   // manualdhwpush (operatingmode1 bit 4): a push is requested or running
static bool    otPushPending = false;   // dhwpushpending: WRITE 99 with the push bit sent, no boiler answer yet
static bool    otPushSpoof   = false;   // dhwpushspoof: the boiler refused or lacks the push, the gateway forces DHW enable
static bool    otPushStarted = false;   // dhwpushstarted (spoof path): flame on with DHW mode seen
static uint8_t otPushFails   = 0;       // dhwpushflags bits 0..2: boiler status answers with the flame off before the start

// Phase 10: PS= summary mode (moved here: used before original definition)
static bool otHideReports     = false;      // PS=1: T/B/R/A reports hidden until PS=0 (PIC HideReports)
static bool otSummaryPending  = false;      // PS=1 asked for one summary line (PIC SummaryRequest)

// Schedule table: supports both reads and periodic writes.
// Write entries periodically re-send a cached value to keep the boiler in sync.
// Entries with `disabled = true` are skipped (auto-set on UNKNOWN_DATA_ID response).
// TASK-3742: 8 B per entry in internal RAM (it was 20 B, plus 1 B in a second array). The interval is one of
// the six above, in 3 bits (TASK-3774). The flags share one byte, so a write of one flag rewrites the others: every writer runs on the
// loop task (or in setup() before it). Commands of other tasks arrive through the OT-Direct text ring (TASK-1761).
struct OTScheduleEntry {
  uint32_t lastSentMs;
  uint16_t cachedValue;           // f8.8 or raw value for writes
  uint8_t  msgId;
  uint8_t  intervalIdx      : 3;
  bool     disabled         : 1;  // self-disabling: set true when boiler returns UNKNOWN_DATA_ID
  bool     isWrite          : 1;  // true = send WRITE_DATA with cachedValue instead of READ_DATA
  bool     valueSet         : 1;  // true = cachedValue has been set at least once
  bool     thermostatWrites : 1;  // the thermostat writes this Data-ID itself, see otdAltScheduleIndex()
  static constexpr uint8_t idxOf(uint32_t ms) {
    return ms == OT_STATUS_INTERVAL_MS ? 0 : ms == OT_TEMP_INTERVAL_MS ? 1 : ms == OT_MID_INTERVAL_MS ? 2 : ms == OT_WRITE_INTERVAL_MS ? 3
         : ms == OT_READ_INTERVAL_MS ? 4 : ms == OT_SLOW_INTERVAL_MS ? 5 : 255;
  }
  template <uint32_t MS> static constexpr uint8_t rowIdx() {
    static_assert(idxOf(MS) < 6, "a row of otSchedule uses one of the six intervals");
    return idxOf(MS);
  }
  uint32_t intervalMs() const {
    return intervalIdx == 0 ? OT_STATUS_INTERVAL_MS : intervalIdx == 1 ? OT_TEMP_INTERVAL_MS : intervalIdx == 2 ? OT_MID_INTERVAL_MS
         : intervalIdx == 3 ? OT_WRITE_INTERVAL_MS : intervalIdx == 4 ? OT_READ_INTERVAL_MS : OT_SLOW_INTERVAL_MS;
  }
};
static_assert(sizeof(OTScheduleEntry) == 8, "otSchedule has over 100 entries in internal RAM");

// R = read-only entry, W = periodic write entry (inactive until value set by command)
#define R_ENTRY(id, interval) { 0, 0, id, OTScheduleEntry::rowIdx<interval>(), false, false, false, false }
#define W_ENTRY(id, interval) { 0, 0, id, OTScheduleEntry::rowIdx<interval>(), false, true,  false, false }

static OTScheduleEntry otSchedule[] = {
  // === Fast poll — essential for control loop and dashboard ===
  R_ENTRY( 0, OT_STATUS_INTERVAL_MS),   // Status (mandatory); the cachedValue of a read holds the last data sent

  // === Periodic writes: keep boiler setpoints alive ===
  // Write entries are inactive until a value is set by a command.
  W_ENTRY( 1, OT_MID_INTERVAL_MS),      // Control setpoint (TSet): CS=/TC=
  W_ENTRY( 7, OT_WRITE_INTERVAL_MS),    // Cooling control signal — CC=
  W_ENTRY( 8, OT_WRITE_INTERVAL_MS),    // Control setpoint CH2 (TsetCH2) — C2=
  W_ENTRY(14, OT_WRITE_INTERVAL_MS),    // Max relative modulation — MM=
  W_ENTRY(16, OT_WRITE_INTERVAL_MS),    // Room setpoint (TrSet) — TT=
  W_ENTRY(24, OT_WRITE_INTERVAL_MS),    // Room temperature (Tr)
  W_ENTRY(27, OT_WRITE_INTERVAL_MS),    // Outside temperature (Toutside) — OT=
  W_ENTRY(56, OT_WRITE_INTERVAL_MS),    // DHW setpoint (TdhwSet) — SW=
  W_ENTRY(57, OT_WRITE_INTERVAL_MS),    // Max CH water setpoint (MaxTSet) — SH=
  W_ENTRY(71, OT_WRITE_INTERVAL_MS),    // Ventilation setpoint (Vset) — VS= (TASK-1831)

  // === Temperature & modulation reads ===
  R_ENTRY(25, OT_TEMP_INTERVAL_MS),     // Boiler flow temp (Tboiler)
  R_ENTRY(28, OT_MID_INTERVAL_MS),      // Return water temp (Tret)
  R_ENTRY(26, OT_READ_INTERVAL_MS),     // DHW temp (Tdhw)
  R_ENTRY(17, OT_MID_INTERVAL_MS),      // Relative modulation level
  R_ENTRY(18, OT_WRITE_INTERVAL_MS),    // CH water pressure
  R_ENTRY(19, OT_READ_INTERVAL_MS),     // DHW flow rate
  R_ENTRY(29, OT_READ_INTERVAL_MS),     // Solar storage temperature
  R_ENTRY(30, OT_READ_INTERVAL_MS),     // Solar collector temperature (s16)
  R_ENTRY(31, OT_READ_INTERVAL_MS),     // Flow temp CH2
  R_ENTRY(32, OT_READ_INTERVAL_MS),     // DHW2 temperature
  R_ENTRY(35, OT_READ_INTERVAL_MS),     // Fan speed setpoint/actual
  R_ENTRY(36, OT_READ_INTERVAL_MS),     // Flame current (µA)
  R_ENTRY(38, OT_READ_INTERVAL_MS),     // Relative humidity

  // === Slow poll: config/diagnostics ===
  // All entries auto-disable if boiler responds UNKNOWN_DATA_ID.
  R_ENTRY( 3, OT_SLOW_INTERVAL_MS),     // Slave configuration / member ID
  R_ENTRY( 5, OT_SLOW_INTERVAL_MS),     // ASF flags / OEM fault code
  R_ENTRY( 6, OT_SLOW_INTERVAL_MS),     // Remote boiler parameter flags
  R_ENTRY( 9, OT_SLOW_INTERVAL_MS),     // Remote override room setpoint
  R_ENTRY(15, OT_SLOW_INTERVAL_MS),     // Max boiler capacity & min modulation
  // Date/time (read from boiler, slow poll)
  R_ENTRY(20, OT_SLOW_INTERVAL_MS),     // Day of week / time of day
  R_ENTRY(21, OT_SLOW_INTERVAL_MS),     // Date (month + day)
  R_ENTRY(22, OT_SLOW_INTERVAL_MS),     // Year
  R_ENTRY(33, OT_SLOW_INTERVAL_MS),     // Exhaust temperature (s16)
  R_ENTRY(34, OT_SLOW_INTERVAL_MS),     // Boiler heat exchanger temp
  R_ENTRY(37, OT_SLOW_INTERVAL_MS),     // Room temperature CH2
  R_ENTRY(39, OT_SLOW_INTERVAL_MS),     // Remote override room setpoint 2
  // Bounds (s8+s8)
  R_ENTRY(48, OT_SLOW_INTERVAL_MS),     // TdhwSet upper/lower bounds
  R_ENTRY(49, OT_SLOW_INTERVAL_MS),     // MaxTSet upper/lower bounds
  R_ENTRY(50, OT_SLOW_INTERVAL_MS),     // OTC heat curve ratio bounds
  R_ENTRY(51, OT_SLOW_INTERVAL_MS),     // Remote param 4 bounds
  R_ENTRY(52, OT_SLOW_INTERVAL_MS),     // Remote param 5 bounds
  R_ENTRY(53, OT_SLOW_INTERVAL_MS),     // Remote param 6 bounds
  R_ENTRY(54, OT_SLOW_INTERVAL_MS),     // Remote param 7 bounds
  R_ENTRY(55, OT_SLOW_INTERVAL_MS),     // Remote param 8 bounds
  // Remote parameters (f8.8, R/W)
  R_ENTRY(58, OT_SLOW_INTERVAL_MS),     // OTC heat curve ratio (Hcratio)
  R_ENTRY(59, OT_SLOW_INTERVAL_MS),     // Remote parameter 4
  R_ENTRY(60, OT_SLOW_INTERVAL_MS),     // Remote parameter 5
  R_ENTRY(61, OT_SLOW_INTERVAL_MS),     // Remote parameter 6
  R_ENTRY(62, OT_SLOW_INTERVAL_MS),     // Remote parameter 7
  R_ENTRY(63, OT_SLOW_INTERVAL_MS),     // Remote parameter 8
  // Ventilation / heat-recovery
  R_ENTRY(70, OT_SLOW_INTERVAL_MS),     // V/H status (flag8+flag8)
  R_ENTRY(71, OT_SLOW_INTERVAL_MS),     // V/H control setpoint
  R_ENTRY(72, OT_SLOW_INTERVAL_MS),     // V/H ASF flags / fault code
  R_ENTRY(73, OT_SLOW_INTERVAL_MS),     // V/H OEM diagnostic code
  R_ENTRY(74, OT_SLOW_INTERVAL_MS),     // V/H config / member ID
  R_ENTRY(75, OT_SLOW_INTERVAL_MS),     // V/H OpenTherm version
  R_ENTRY(76, OT_SLOW_INTERVAL_MS),     // V/H product version
  R_ENTRY(77, OT_SLOW_INTERVAL_MS),     // Relative ventilation level
  R_ENTRY(78, OT_SLOW_INTERVAL_MS),     // Relative humidity exhaust air
  R_ENTRY(79, OT_SLOW_INTERVAL_MS),     // CO2 level exhaust air (ppm)
  R_ENTRY(80, OT_SLOW_INTERVAL_MS),     // Supply inlet temperature
  R_ENTRY(81, OT_SLOW_INTERVAL_MS),     // Supply outlet temperature
  R_ENTRY(82, OT_SLOW_INTERVAL_MS),     // Exhaust inlet temperature
  R_ENTRY(83, OT_SLOW_INTERVAL_MS),     // Exhaust outlet temperature
  R_ENTRY(84, OT_SLOW_INTERVAL_MS),     // Exhaust fan speed (rpm)
  R_ENTRY(85, OT_SLOW_INTERVAL_MS),     // Supply fan speed (rpm)
  R_ENTRY(86, OT_SLOW_INTERVAL_MS),     // V/H remote parameter flags
  R_ENTRY(87, OT_SLOW_INTERVAL_MS),     // Nominal ventilation value
  R_ENTRY(88, OT_SLOW_INTERVAL_MS),     // V/H TSP count
  R_ENTRY(89, OT_SLOW_INTERVAL_MS),     // V/H TSP entry
  R_ENTRY(90, OT_SLOW_INTERVAL_MS),     // V/H fault buffer size
  R_ENTRY(91, OT_SLOW_INTERVAL_MS),     // V/H fault buffer entry
  // Brand info (u8+u8, index-based — will get index 0 only)
  R_ENTRY(93, OT_SLOW_INTERVAL_MS),     // Brand name (index 0)
  R_ENTRY(94, OT_SLOW_INTERVAL_MS),     // Brand version (index 0)
  R_ENTRY(95, OT_SLOW_INTERVAL_MS),     // Brand serial number (index 0)
  // Counters and special
  R_ENTRY(96, OT_SLOW_INTERVAL_MS),     // Cooling operation hours
  R_ENTRY(97, OT_SLOW_INTERVAL_MS),     // Power cycles
  R_ENTRY(98, OT_SLOW_INTERVAL_MS),     // Remote parameter 4 bounds (s8+s8)
  R_ENTRY(99, OT_SLOW_INTERVAL_MS),     // Remote parameter 5 bounds (s8+s8)
  R_ENTRY(100, OT_SLOW_INTERVAL_MS),    // Remote override function
  // Solar storage
  // Not 101 (solar storage status): its request carries the solar mode the master asks for, and 0 is "completely off" (spec v4.2 6.7).
  R_ENTRY(102, OT_SLOW_INTERVAL_MS),    // Solar storage ASF flags
  R_ENTRY(103, OT_SLOW_INTERVAL_MS),    // Solar storage config / member ID
  R_ENTRY(104, OT_SLOW_INTERVAL_MS),    // Solar storage product version
  R_ENTRY(105, OT_SLOW_INTERVAL_MS),    // Solar storage TSP count
  R_ENTRY(106, OT_SLOW_INTERVAL_MS),    // Solar storage TSP entry
  R_ENTRY(107, OT_SLOW_INTERVAL_MS),    // Solar storage fault buffer size
  R_ENTRY(108, OT_SLOW_INTERVAL_MS),    // Solar storage fault buffer entry
  // Electricity producer
  R_ENTRY(109, OT_SLOW_INTERVAL_MS),    // Electricity producer starts
  R_ENTRY(110, OT_SLOW_INTERVAL_MS),    // Electricity producer hours
  R_ENTRY(111, OT_SLOW_INTERVAL_MS),    // Electricity production (W)
  R_ENTRY(112, OT_SLOW_INTERVAL_MS),    // Cumulative electricity production (kWh)
  // Burner diagnostics
  R_ENTRY(113, OT_SLOW_INTERVAL_MS),    // Unsuccessful burner starts
  R_ENTRY(114, OT_SLOW_INTERVAL_MS),    // Flame signal too low count
  R_ENTRY(115, OT_SLOW_INTERVAL_MS),    // OEM diagnostic code
  // Starts & operation hours counters
  R_ENTRY(116, OT_SLOW_INTERVAL_MS),    // Burner starts
  R_ENTRY(117, OT_SLOW_INTERVAL_MS),    // CH pump starts
  R_ENTRY(118, OT_SLOW_INTERVAL_MS),    // DHW pump/valve starts
  R_ENTRY(119, OT_SLOW_INTERVAL_MS),    // DHW burner starts
  R_ENTRY(120, OT_SLOW_INTERVAL_MS),    // Burner operation hours
  R_ENTRY(121, OT_SLOW_INTERVAL_MS),    // CH pump operation hours
  R_ENTRY(122, OT_SLOW_INTERVAL_MS),    // DHW pump/valve operation hours
  R_ENTRY(123, OT_SLOW_INTERVAL_MS),    // DHW burner operation hours
  // OT version & product info
  R_ENTRY(125, OT_SLOW_INTERVAL_MS),    // OpenTherm version slave
  R_ENTRY(127, OT_SLOW_INTERVAL_MS),    // Slave product type/version
};

#undef R_ENTRY
#undef W_ENTRY

static constexpr uint8_t OT_SCHEDULE_SIZE = sizeof(otSchedule) / sizeof(otSchedule[0]);

// TASK-583: fast ventilation poll interval — 10s when slave app is vent/HRV.
// Only MsgIDs 70 (V/H status) and 71 (V/H setpoint) move to this tier;
// diagnostic MsgIDs 72-76 remain in the 60s slow-poll tier.
// See OT spec: slave config HB bits 6-7 = 0b10 indicates ventilation/HRV.
// We also accept the cached MsgID 3 HB as a fallback if explicit bits differ.
static constexpr uint32_t OT_VENT_FAST_INTERVAL_MS = 10000;  // 10s fast vent poll

// Raw boiler response cache — forward-declared here so otIsVentSlave() can use
// them; defined with initializers further below.
static uint16_t otBoilerCache[128];
static bool     otBoilerCacheValid[128];

// otIsVentSlave() — true when the boiler slave reports a ventilation/HRV
// application type in its slave configuration (MsgID 3).
//
// OT spec: slave config byte (MsgID 3 high byte) bits 6-7:
//   00 = boiler/CH  01 = solar collector  10 = heat pump  11 = ventilation/HRV
// Interpretation varies by implementation; bit 1 of the low byte (member ID)
// being non-zero is treated as an additional heuristic.
// Primary check: bits 6-7 = 0b11 (0xC0 mask) in the slave config HB.
static inline bool otIsVentSlave() {
  if (!otBoilerCacheValid[3]) return false;
  uint8_t slaveCfgHB = (otBoilerCache[3] >> 8) & 0xFF;
  // bits 6-7 == 0b11 → ventilation/HRV application per OT spec
  return ((slaveCfgHB & 0xC0) == 0xC0);
}

// TASK-795 §4.2: real boiler-slave presence on the OT-direct bus. A boiler is
// "present" once it has answered MsgID 3 (Slave Config/MemberID) — otBoilerCache[3]
// valid. Loopback mode synthesises that cache entry, so it is explicitly excluded:
// the availability gate must read a signal that synthetic-online does NOT set,
// otherwise enabling simulation would immediately disable itself. Called cross-file
// from satBoilerHardwarePresent() in SATcontrol.ino.
// TASK-1138: this exclusion is local to the SAT gate. The generic presence flag
// state.otBus.bBoilerState (stamped in processOT, OTGW-Core.ino) deliberately
// DOES count loopback B-frames, so a bench rig in loopback reports
// boiler_connected. The asymmetry is by decision, not drift.
// TASK-1856: the MsgID 3 entry of the cache is filled by real boiler answers and, in loopback,
// by the synthetic ones, and the cache survives a mode switch. A presence that read the entry
// alone took the loopback boiler for a real one right after loopback -> master/gateway, and the
// SATcontrol.ino backstop then switched SAT simulation off for good (re-enable refused until a
// reboot emptied the cache). The marker says who stored MsgID 3 last.
// --- otdBoilerPresence begin
static bool otdMsgId3FromBoiler = false;   // MsgID 3 in the cache came from a real boiler answer
static void otdNoteMsgId3Source(unsigned long response, bool realBoiler) {
  if (((response >> 16) & 0xFF) == 3) otdMsgId3FromBoiler = realBoiler;
}
bool otDirectBoilerPresent() {
  if (IS_LOOPBACK_MODE()) return false;   // synthetic responses are not a real boiler
  return otBoilerCacheValid[3] && otdMsgId3FromBoiler;
}
// --- otdBoilerPresence end

// Command ring buffer — queues frames from handleOTDirectCommand() and
// the various per-channel input paths (MQTT, REST, WebUI, telnet serial).
// This is the FAN-IN convergence point per the OTDirect architecture: the
// channel of origin does not matter, every command lands here.
//
// Sizing rationale (intentional, do not bump): in normal operation the
// queue should never approach capacity. If drops occur, the producer rate
// is the problem, not the queue size. See TASK-494 / TASK-466 / ADR-064
// for the architectural model.
static constexpr uint8_t OT_CMD_QUEUE_SIZE = 12;
static uint32_t otCmdQueue[OT_CMD_QUEUE_SIZE];
static uint8_t  otCmdHead = 0;   // next write position
static uint8_t  otCmdTail = 0;   // next read position
static uint8_t  otCmdQueueHighWater = 0;  // TASK-494: peak depth observed
// Flush request from resetTransientState(). The consumer applies it (otCmdApplyPendingFlush), so otCmdTail keeps a single
// writer. Both run on the loop task since TASK-1761 (setOTDirectMode() is only called by handleOTDirectCommand()).
static uint8_t  otCmdFlushHead = 0;      // otCmdHead when the flush was requested
static bool     otCmdFlushPending = false;

static bool otCmdQueueEmpty() { return otCmdHead == otCmdTail; }
static bool otCmdQueueFull()  { return ((otCmdHead + 1) % OT_CMD_QUEUE_SIZE) == otCmdTail; }

static uint8_t otCmdQueueDepth() {
  return (otCmdHead + OT_CMD_QUEUE_SIZE - otCmdTail) % OT_CMD_QUEUE_SIZE;
}

// The ring is flushed by its consumer, so otCmdTail keeps a single writer; frames queued before a
// mode switch or GW=R never go out under the new mode (ADR-223). The tail moves forward to the
// head snapshot taken at the reset, never past the current head and never backwards: frames
// enqueued after the reset stay, and a consumer that already drained past the snapshot is left alone.
static uint8_t otCmdTailAfterFlush() {
  const uint8_t snap = __atomic_load_n(&otCmdFlushHead, __ATOMIC_RELAXED);
  const uint8_t dSnap = (uint8_t)((snap + OT_CMD_QUEUE_SIZE - otCmdTail) % OT_CMD_QUEUE_SIZE);
  return (dSnap <= otCmdQueueDepth()) ? snap : otCmdTail;
}
static void otCmdApplyPendingFlush() {
  if (!__atomic_exchange_n(&otCmdFlushPending, false, __ATOMIC_ACQ_REL)) return;
  otCmdTail = otCmdTailAfterFlush();
}

// TASK-1992: a cleared command (CS=0, SW=0, MM=T, TT=0 ...) must not leave its old WRITE in the ring: while the SAT
// simulation blocks TX the ring kept a stale CS 61.3 / MM 100 / TT 20.5 for minutes and sent them when it ended. The
// pending entry becomes a tombstone that the consumers drop without sending. No compaction: otdFlushCmdQueue() can run
// on another task and snapshots otCmdHead, which a moved head would break. Loop task only (ADR-242), as the producer.
static constexpr uint32_t OTD_CMD_TOMBSTONE = 0xFFFFFFFFUL;
static void otCmdDropPendingWrite(uint8_t msgId) {
  for (uint8_t i = otCmdTail; i != otCmdHead; i = (uint8_t)((i + 1) % OT_CMD_QUEUE_SIZE)) {
    const uint32_t f = otCmdQueue[i];
    if (f != OTD_CMD_TOMBSTONE && ((f >> 16) & 0xFF) == msgId && ((f >> 28) & 0x07) == 1 /* WRITE_DATA */) {
      otCmdQueue[i] = OTD_CMD_TOMBSTONE;
    }
  }
}
static void otCmdSkipTombstones() {
  while (otCmdTail != otCmdHead && otCmdQueue[otCmdTail] == OTD_CMD_TOMBSTONE) {
    otCmdTail = (uint8_t)((otCmdTail + 1) % OT_CMD_QUEUE_SIZE);
  }
}

// The slot of a waiting frame with this MsgID, or OT_CMD_QUEUE_SIZE when none waits. TASK-3860: a flush that was asked for
// but not applied yet counts as done: a new value put into a slot from before it would be thrown away with that slot. The
// search only skips those slots; the tail stays with the consumer, which may be between its peek and its own advance.
static uint8_t otCmdFindWaiting(uint8_t msgId) {
  uint8_t i = __atomic_load_n(&otCmdFlushPending, __ATOMIC_RELAXED) ? otCmdTailAfterFlush() : otCmdTail;
  for (; i != otCmdHead; i = (uint8_t)((i + 1) % OT_CMD_QUEUE_SIZE)) {
    if (otCmdQueue[i] != OTD_CMD_TOMBSTONE && ((otCmdQueue[i] >> 16) & 0xFF) == msgId) return i;
  }
  return OT_CMD_QUEUE_SIZE;
}

// TASK-3860: does the ring take a frame for both MsgIDs now? One that waits already is replaced in place and needs no slot.
static bool otCmdTakesBoth(uint8_t idA, uint8_t idB) {
  const uint8_t need = (otCmdFindWaiting(idA) == OT_CMD_QUEUE_SIZE ? 1 : 0) + (otCmdFindWaiting(idB) == OT_CMD_QUEUE_SIZE ? 1 : 0);
  return otCmdQueueDepth() + need < OT_CMD_QUEUE_SIZE;
}

// TASK-494: enqueue with coalesce-by-MsgID.
//
// If a frame for the SAME OT MsgID is already pending in the queue, replace
// its data16 field in place and return success without growing the queue
// depth. Otherwise add to the head as a normal ring-buffer push.
//
// Coalescing key: MsgID only (not full frame). Multiple producers issuing
// the SAME MsgID with different data values within one OT cycle (~115 ms)
// would otherwise consume one slot per call — wasteful, since the boiler
// only acts on the most recent WRITE_DATA value per MsgID anyway.
//
// Position-preserving: the existing entry stays in its slot; only the data
// is replaced. Order across DIFFERENT MsgIDs is preserved.
//
// Sequences like `set MsgID 100=X` then `set MsgID 100=Y` within one OT
// cycle collapse to "Y" reaching the bus — intentional PIC-parity
// semantics, self-consistent with the override-table state which is also
// updated to the latest value on each call.
//
// Safe for the entire current producer set (MsgIDs 1, 4, 7, 8, 14, 16,
// 56, 57, 99, 100, 116-123). If a future producer adds an order-sensitive
// MsgID (each value must reach the bus distinctly), it must filter
// upstream; the helper does not whitelist.
static bool otCmdEnqueue(uint32_t frame) {
  const uint8_t newMsgId = (frame >> 16) & 0xFF;

  // Replace a waiting frame with the same MsgID in place.
  const uint8_t i = otCmdFindWaiting(newMsgId);
  if (i != OT_CMD_QUEUE_SIZE) {
    otCmdQueue[i] = frame;
    OTDDebugTf(PSTR("OTD: queue coalesced MsgID %u -> 0x%08lX\r\n"),
               (unsigned)newMsgId, (unsigned long)frame);
    return true;
  }

  if (otCmdQueueFull()) return false;
  otCmdQueue[otCmdHead] = frame;
  otCmdHead = (otCmdHead + 1) % OT_CMD_QUEUE_SIZE;

  // Track peak depth for diagnostic visibility. Normal operation should
  // keep this well below OT_CMD_QUEUE_SIZE; if it climbs, the producer
  // rate is the issue (not size).
  uint8_t depth = otCmdQueueDepth();
  if (depth > otCmdQueueHighWater) {
    otCmdQueueHighWater = depth;
    OTDDebugTf(PSTR("OTD: queue high-water=%u (capacity=%u)\r\n"),
               (unsigned)depth, (unsigned)OT_CMD_QUEUE_SIZE);
  }
  return true;
}

// RR= (MsgID 4, the high byte is the request code). The PIC repeats the request until the boiler answers (INITRR, cleared in MessageID4,
// gateway.asm 6.8:2866). Here it goes out three times at most: a boiler that is away must not get a lock-out reset much later (TASK-3878).
// --- otdRemoteRequest begin
static constexpr uint8_t OTD_RR_TRIES = 3;
static uint8_t otdRrCode = 0, otdRrLeft = 0;   // left = sends without an answer that may still follow, 0 = nothing waits for an answer
static uint32_t otdRrFrame(uint8_t code) {
  return OpenTherm::buildRequest(OpenThermMessageType::WRITE_DATA, static_cast<OpenThermMessageID>(4), (uint16_t)(code << 8));
}
static bool otdRemoteRequest(uint8_t code) {   // false: no room in the queue, a request from before goes on
  const unsigned long frame = otdRrFrame(code);
  if (!otCmdEnqueue(frame)) { OTDDebugTf(PSTR("OTD: queue full, dropped frame %08lX\r\n"), frame); return false; }
  otdRrCode = code;
  otdRrLeft = OTD_RR_TRIES;
  return true;
}
// An own request has ended: answered = a valid answer came. Accepted (Write-Ack with this code), Data-Invalid and Unknown-DataID end it.
static void otdRemoteRequestDone(uint32_t sent, bool answered, uint32_t response) {
  if (otdRrLeft == 0 || ((sent >> 16) & 0xFF) != 4) return;
  const uint32_t own = otdRrFrame(otdRrCode);
  if (((sent ^ own) & 0x70FFFF00UL) == 0) {   // the request itself: type, MsgID and code. A PM=4 read or an older RR= is no try of this one
    const uint8_t type = (response >> 28) & 0x07;
    if (answered && (type == 6 || type == 7 || (type == 5 && ((response >> 8) & 0xFF) == otdRrCode))) { otdRrLeft = 0; return; }
    if (--otdRrLeft == 0) {
      DebugTf(PSTR("OTD: RR=%u: the boiler did not answer with this code, sent %u times\r\n"), (unsigned)otdRrCode, (unsigned)OTD_RR_TRIES);
      return;
    }
  }
  if (otCmdFindWaiting(4) != OT_CMD_QUEUE_SIZE) return;   // a newer RR= or a PM=4 read waits and goes first
  if (!otCmdEnqueue(own)) {
    otdRrLeft = 0;
    DebugTf(PSTR("OTD: RR=%u: the queue is full, not sent again\r\n"), (unsigned)otdRrCode);
  }
}
// --- otdRemoteRequest end

static bool     otSlaveFramePending = false;
static unsigned long otSlaveFrame = 0;

// ---------------------------------------------------------------------------
// Frame override table — repeater mode (selective thermostat frame modification)
// When thermostat sends a frame for a MsgID with an active override,
// the data value is replaced before forwarding to the boiler.
// ---------------------------------------------------------------------------
struct OTFrameOverride {
  uint8_t  msgId;
  bool     active;
  uint16_t overrideValue;  // f8.8 or raw data to inject
};

static OTFrameOverride otOverrides[] = {
  {  1, false, 0 },   // TSet — CS= override
  {  7, false, 0 },   // CoolingControl — CC= override
  {  8, false, 0 },   // TsetCH2 — C2= override
  { 14, false, 0 },   // MaxRelModLevelSetting — MM= override
  { 16, false, 0 },   // TrSet — BS= / MQTT room_setpoint override
  { 24, false, 0 },   // Tr — RT= / MQTT room_temp override (TASK-1842)
  { 56, false, 0 },   // TdhwSet — SW= override
  { 57, false, 0 },   // MaxTSet — SH= override
  { 71, false, 0 },   // Vset — VS= override (TASK-1831)
};
static constexpr uint8_t OT_OVERRIDE_COUNT = sizeof(otOverrides) / sizeof(otOverrides[0]);

// TASK-466: PIC-style TT=/TC= remote-override state machine (see OTDirecttypes.h
// for the enum + struct). Single file-static instance: only one TT/TC override
// is active at a time, second command replaces the first. Not persisted: PIC
// resets these on power cycle / heartbeat reset, and so do we.
// TASK-1718: set by clearRemoteOverride(); the next thermostat MsgID 9 read answers READ_ACK 0 once.
static bool otRemoteOverrideClearPending = false;
static OTRemoteOverrideState otRemoteOverride = {
  OT_OVERRIDE_NONE,  // mode
  0,                 // f88Value
  0,                 // setAtMs
  0,                 // lastThermostatMs
  0,                 // lastThermostatVal (only valid when bHaveLastThermostat=true)
  false,             // bHaveLastThermostat — TASK-498 (1A-M2)
  0,                 // mismatchCount
  false,             // bAccepted
  false              // bMsgId9Answered
};

// TASK-3571 (Robert, interactive 2026-12-18 12:29: "2.0.0: opties werken in master"; ADR-360): in master mode a TT=/TC=
// override is answer state only while a thermostat is served, and is written to the boiler (MsgID 16 + 100, TASK-500) only
// while none is. otRemoteOvrWritten says that the boiler writes of the current override are in place (set by
// otdWriteRemoteOverride, cleared by otdReleaseRemoteWrites), so a clear or an edge only undoes what was done. After a clear it
// stays true until the queue has taken the MsgID 100 = 0 (otdQueueOverrideClear(), TASK-3860).
// Served = state.otd.bThermostatConnected (a thermostat frame within 3 s, checkThermostatTimeout(), loop task). When it is lost
// clearRemoteOverride() forgets the override (TASK-1804 A3, PIC parity), so nothing is written to the boiler after a loss.
// --- otdThermostatServed begin
// Both change only with frames and in checkThermostatTimeout(); a reset leaves them alone (TASK-1728).
static bool otdThermostatServed() { return state.otd.bThermostatConnected && otThermostatSeen; }
// --- otdThermostatServed end
static bool otRemoteOvrWritten = false;

// MsgID 9 / 100 are never an alternative slot in gateway mode: the thermostat always gets READ_ACK
// (0 or the override) from replyToThermostat() via otdRemoteOverrideReply, as on the PIC
// (gateway.asm SendAltResponse :2463-2472, MessageID9/MessageID100 :2932-2938, :3271-3283).
static bool otdRemoteOverrideHoldsSlot(uint8_t msgId) {
  return msgId == 9 || msgId == 100;
}

// ADR-223: tunables for the TT=/TC= release rule (gateway.asm roomsetptdiff). A thermostat
// MsgID 16 within 0.25 C of the override is a match. The value is a multiple of 1/256, so the
// (uint16_t) cast of the float is exact.
static constexpr uint16_t OT_OVERRIDE_HONOR_DELTA_F88   = (uint16_t)(0.25f * 256.0f); // 0x0040
static constexpr uint8_t  OT_OVERRIDE_RELEASE_MISMATCHES = 4;  // mismatching frames that release a not yet accepted override

// TASK-497 (4A-M1): single canonical float-to-f8.8 cast with the same
// `-40..127` clamp that TASK-495 added to setRemoteOverride(). f8.8 is a
// 16-bit signed two's-complement fixed-point format; converting from
// float to int16_t outside `[-128, 127]` is C/C++ undefined behaviour.
// Every OTDirect call site that emits an f8.8 value to the bus must
// route through this helper so the contract is checked exactly once.
//
// -40..127 covers all realistic OT v4.2 setpoints (room, flow, DHW)
// including the negative outliers a frost-protect or freezer-room
// deployment would emit.
static inline uint16_t floatToF88(float celsius) {
  if (celsius < -40.0f) celsius = -40.0f;
  if (celsius > 127.0f) celsius = 127.0f;
  return (uint16_t)((int16_t)(celsius * 256.0f));
}

// TASK-442: PIC parity for CS/C2 heartbeat-driven expiry.
// gateway.asm CommandExpiry invalidates OverrideCH/OverrideCH2 when the
// CS/C2 heartbeat flags have not been refreshed within ~60s. The
// underlying intent is safety: a stale flow setpoint should not stay
// active forever. Track last-command timestamp per command; the periodic
// task in loopOTDirect() clears the override when stale.
// 0 means "no expiry": no override, or one below 8 C (TASK-1917, otdCsc2ExpiryStamp).
static uint32_t otCSLastCommandMs = 0;
static uint32_t otC2LastCommandMs = 0;
// TASK-1834: the PIC counts 121 Timer-1 overflows of 524.288 ms (gateway.asm:157-158, StartTimer :4233-4239,
// CommandExpiry :1623-1646); a single CS=/C2= lives 120..121 ticks, 62.9..63.4 s by tick phase, a refresh inside a running
// window up to ~126.9 s. OT-Direct keeps 63.5 s from the last command (the SC= window, OT_SC_EXPIRY_MS), never shorter
// than the PIC, so a client refreshing every 60 s never lapses. Checked once a second below.
static constexpr uint32_t OT_CSC2_EXPIRY_MS = 63500;
// TASK-1917: the PIC keeps a CS=/C2= whose integer part is below 8 for good: CommandExpiry masks the integer byte with
// b'11111000' and skips the release when it is 0 (gateway.asm:1626-1639; tests/control-4.stc; command reference "Values
// below 8 are maintained without the need to be repeated", PIC 6.5 changelog). Returns the expiry stamp for a new
// CS/C2 value: 0 (no expiry) below 8, else now (never 0, the sentinel). The last value sent decides, as on the PIC.
static uint32_t otdCsc2ExpiryStamp(uint16_t f88) {
  if (((f88 >> 8) & 0xF8) == 0) return 0;
  uint32_t now = millis();
  return now == 0 ? 1 : now;
}
// TASK-733, TASK-1840: SC= stores the time for the thermostat's MsgID 20 only; nothing goes to
// the boiler (PIC SetClock, gateway.asm:4331-4388). The value is valid until CommandExpiry sets
// InvalidTime (gateway.asm:1623-1646): at least 121 Timer-1 overflows of 524.288 ms = 63.4 s
// after the last SC= (gateway.asm:157-158; tests/thermostat-2.stc: SC= at 2 s still answered at 66 s).
// otSCLastCommandMs == 0 means no valid time.
static uint32_t otSCLastCommandMs = 0;
static constexpr uint32_t OT_SC_EXPIRY_MS = 63500;
static uint16_t otSCClockData = 0;   // MsgID 20 data: HB = day of week << 5 | hours, LB = minutes

// TASK-1840: the gateway's answer to a thermostat MsgID 20 frame, as the PIC's MessageID20 and
// missingclock (gateway.asm:3048-3056, :2694-2706). With a valid SC= time the request becomes the
// matching acknowledgement (messageack, :2676-2679) with that time, whatever the boiler answered.
// Without one, a boiler Data-Invalid or Unknown-DataID becomes Data-Invalid for a READ (messageinv
// changes only the type, :2674-2675) and WRITE_ACK with the thermostat's own data for a WRITE
// (datarestore, :2699-2701); any other boiler answer passes. Other frames are returned unchanged.
// --- otdClockReply begin
static unsigned long otdClockReply(unsigned long thermostatReq, unsigned long reply,
                                   bool clockValid, uint16_t clockData) {
  if (((thermostatReq >> 16) & 0xFF) != 20) return reply;
  const uint8_t reqType = (uint8_t)((thermostatReq >> 28) & 0x07);
  if (reqType != 0 && reqType != 1) return reply;           // READ_DATA, WRITE_DATA
  const uint8_t ackType = (uint8_t)(reqType | 0x04);         // READ_ACK, WRITE_ACK
  if (clockValid) return buildOTResponse(ackType, 20, clockData);
  const uint8_t replyType = (uint8_t)((reply >> 28) & 0x07);
  if (replyType != 6 && replyType != 7) return reply;        // the boiler's own answer
  if (reqType == 0) return buildOTResponse(6, 20, (uint16_t)(reply & 0xFFFF));
  return buildOTResponse(5, 20, (uint16_t)(thermostatReq & 0xFFFF));
}
// --- otdClockReply end

// TASK-1844: answers the PIC always gives the thermostat for MsgID 6, 125 and an unsupported 56/57, whatever the
// boiler answered (gateway.asm 6.8, MsgUnknown = byte1 bit 5 = Data-Invalid or Unknown-DataID, :298):
// - MsgID 6 (remote-parameter flags): READ_ACK, the transfer-enable bits 0 and 1 of the HB set, "the gateway will
//   simulate read access" (MessageID6 :2900-2918).
// - MsgID 125 (OpenTherm version of the slave): READ_ACK 3.0 when the boiler gave none or one below 3.0, 4.51 when it
//   gave 5.0 or higher, else the boiler's version (MessageID125 :3327-3344; tests/otversion-1/2/4.stc AC07D0300,
//   A407D0433).
// - MsgID 56 (DHW setpoint) answered Unknown-DataID: acknowledged with the SW= value, without one with the upper bound
//   (hotwaterreturn :3149-3161). dhwF88 is that value. MsgID 57 (max CH setpoint): with the upper bound (maxchsetptret
//   :3185-3197). A rewritten frame is answered by buildOverriddenReply() instead.
// MsgID 2 (master configuration, Smart Power) is not rewritten here: see TASK-1844 notes.
// --- otdPicAnswer begin
static unsigned long otdPicAnswer(unsigned long thermostatReq, unsigned long reply,
                                  uint16_t dhwF88, uint16_t chUpperF88) {
  const uint8_t id = (uint8_t)((thermostatReq >> 16) & 0xFF);
  const uint8_t reqType = (uint8_t)((thermostatReq >> 28) & 0x07);
  if (reqType != 0 && reqType != 1) return reply;          // READ_DATA, WRITE_DATA
  const uint8_t replyType = (uint8_t)((reply >> 28) & 0x07);
  const bool unknown = (replyType & 0x02) != 0;             // MsgUnknown: Data-Invalid or Unknown-DataID
  const uint16_t data = (uint16_t)(reply & 0xFFFF);
  if (id == 6 && reqType == 0) {
    return buildOTResponse(4, 6, (uint16_t)(data | 0x0300));
  }
  if (id == 125 && reqType == 0) {
    const uint8_t major = (uint8_t)(data >> 8);
    uint16_t v = data;
    if (unknown || major < 3) v = 0x0300;
    else if (major >= 5) v = 0x0433;
    return buildOTResponse(4, 125, v);
  }
  if ((id == 56 || id == 57) && replyType == 7) {
    return buildOTResponse((uint8_t)(reqType | 0x04), id, id == 56 ? dhwF88 : chUpperF88);
  }
  // TASK-1804 A1: MsgID 16 (room setpoint) is always acknowledged, "we don't want an überclever thermostat to stop
  // sending these messages" (MessageID16 :2984-2987 -> missingdata :2696-2701): a WRITE gets WRITE_ACK with the
  // thermostat's own value, a READ gets Data-Invalid with its own data, whatever the boiler answered.
  if (id == 16) {
    return buildOTResponse(reqType == 1 ? 5 : 6, 16, (uint16_t)(thermostatReq & 0xFFFF));
  }
  return reply;
}
// --- otdPicAnswer end
static uint16_t otdDhwSetF88 = 0;   // the SW= value, dhwsetpoint1/2 of the PIC; 0 = none
// The upper bounds otdPicAnswer() uses: the boiler's MsgID 48/49 upper bound (HB) when it gave one, else the PIC
// defaults 80 and 90 (MAX_DHWSETPOINT, MAX_CHSETPOINT, gateway.asm:262-265).
static uint16_t otdUpperBoundF88(uint8_t boundId, uint8_t fallback) {
  const uint8_t hb = otBoilerCacheValid[boundId] ? (uint8_t)(otBoilerCache[boundId] >> 8) : 0;
  return (uint16_t)((hb ? hb : fallback) << 8);
}

// TASK-1859: the PIC's SW=/SH= range check (SetHotWaterTemp :4164-4177, SetHeatingTemp :4191-4204, Compare
// :5227-5232): the integer byte at least the lower bound, and below the upper bound or equal to it with no
// fraction; unsigned bytes, so a negative value is above any bound below 128. The bounds are the boiler's
// MsgID 48/49 bytes (HB upper, LB lower, MessageID48/49 :3110-3131), else the PIC defaults (MIN/MAX_DHWSETPOINT
// 20/80, MIN/MAX_CHSETPOINT 10/90, :262-265). As otdUpperBoundF88(), a cached upper byte of 0 counts as no bound:
// the cache also holds a Data-Invalid reply, which the PIC ignores.
static bool otdPicInBounds(uint8_t boundId, uint8_t defMin, uint8_t defMax, uint16_t f88) {
  uint8_t lo = defMin, hi = defMax;
  if (otBoilerCacheValid[boundId] && (otBoilerCache[boundId] >> 8) != 0) {
    hi = (uint8_t)(otBoilerCache[boundId] >> 8);
    lo = (uint8_t)(otBoilerCache[boundId] & 0xFF);
  }
  const uint8_t ip = (uint8_t)(f88 >> 8);
  if (ip < lo) return false;
  return ip < hi || (ip == hi && (f88 & 0xFF) == 0);
}

// Set an override value for a MsgID (activates repeater modification for that ID)
static void setOverride(uint8_t msgId, uint16_t value) {
  for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) {
    if (otOverrides[i].msgId == msgId) {
      otOverrides[i].active = true;
      otOverrides[i].overrideValue = value;
      return;
    }
  }
}

// Clear an override for a MsgID (stop modifying thermostat frames for this ID)
static void clearOverride(uint8_t msgId) {
  for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) {
    if (otOverrides[i].msgId == msgId) {
      otOverrides[i].active = false;
      return;
    }
  }
}

// ---------------------------------------------------------------------------
// PIC-compat state variables — declared early because ESP32's Arduino core
// processes auto-prototypes before variable definitions, unlike ESP8266.
// ---------------------------------------------------------------------------
static float   otSetbackTemp     = 16.0f;   // SB= setback temperature
#define OTD_PIC_COMPAT_VERSION "6.8"   // PIC firmware whose command set OT-Direct implements (PR=A); 6.8 since RT= (TASK-1842) and the MsgID 125 clamp (TASK-1844)
// TASK-1860: the same version for the REST API (device/info "otdpiccompat") without depending on the .ino order.
const char* otdPicCompatVersion() { return OTD_PIC_COMPAT_VERSION; }
static uint8_t otIgnoreTransitions = 1;      // IT= (1=ignore, PIC default)
static uint8_t otOverrideHB      = 0;        // OH= override high byte flag
static char    otGpioFunctions[3] = "00";    // GA=/GB= function codes
static char    otLedFunctions[7]  = "FXOMPC";// LA=-LF= config chars, PIC default (gateway.asm 6.8:5462-5468, TASK-1848)
static uint8_t otVoltageRef      = 5;        // VR= voltage reference digit
static char    otTempSensor      = 'O';      // TS= temp sensor function
static char    otForceThermostat = 'D';      // FT= thermostat model, as PR=R prints it (D = auto-detect, PIC default)

// --- otdPrHelpers begin
// TASK-1848: PR=P text of PrintPowerlevel (gateway.asm 6.8:2262-2268, strings :5499-5502): no raised
// transmit level is Low, raised transmit with a normal receive level is Medium, both is High.
static const char* otdPowerLevelText(bool txRaised, bool rxInverted) {
  if (!txRaised) return PSTR("Low power");
  return rxInverted ? PSTR("High power") : PSTR("Medium power");
}
// TASK-1848: the model letter PR=R prints for an FT= argument (SetTStatModel gateway.asm 6.8:4705-4727,
// PrintRemeha :2270-2280). C, I and S are set by hand; any other letter means auto-detect, printed as D.
// OT-Direct has no Remeha detection, so R never appears.
static char otdThermostatModelChar(char c) {
  return (c == 'C' || c == 'I' || c == 'S') ? c : 'D';
}
// TASK-1848: PR=B in the PIC's build stamp format "HH:MM DD-MM-YYYY" (otgw-6.8 tools/build.tcl:83),
// from the compiler's __DATE__ ("Nov 14 2026", day space-padded) and __TIME__ ("14:05:33").
static void otdPicBuildStamp(const char* date, const char* time, char* out, size_t n) {
  static const char months[] = "JanFebMarAprMayJunJulAugSepOctNovDec";
  int mon = 0;
  for (int i = 0; i < 12; i++) {
    if (strncmp(date, months + 3 * i, 3) == 0) { mon = i + 1; break; }
  }
  snprintf_P(out, n, PSTR("%.5s %02d-%02d-%.4s"), time, atoi(date + 4), mon, date + 7);
}
// --- otdPrHelpers end
static uint8_t otDHWOverride     = 0xFF;     // HW state: 0='0', 1='1', 0xFF='A' (auto)
static bool    otDHWBlocking     = false;    // BW= DHW blocking (bit6, not persisted); read by otdRelayedStatusFrame (ADR-229)
// TASK-1833: CE= and H2= as the PIC's CoolModeOff/CH2ModeOff, clear at reset (gateway.asm 6.8:1178-1188): while a CL= or
// C2= value is held, the relayed MsgID 0 has bit 2 / bit 4 set until CE=0 / H2=0 (readstatus, gateway.asm:2720-2747).
static bool    otCoolingEnable   = true;     // CE= cooling enable (bit2, not persisted); read by otdRelayedStatusFrame (ADR-229)
static bool    otCH2Enable       = true;     // H2= CH2 enable for the relayed status (bit4, not persisted)

// BS= fake room setpoint: intercepts thermostat MsgID 16 WRITE_DATA frames
// and replaces the data bytes with the fake setpoint before forwarding to boiler.
// 0.0 = disabled (BS=0 clears the fake). Mirrors PIC gateway.asm:3019-3024.
static float otFakeRoomSetpoint = 0.0f;

// TASK-1751: what BS= and an MQTT room_setpoint put in the MsgID 16 slot, kept apart from TT=/TC=. In master
// mode TT=/TC= write the same slot (write cache and frame override); TT=0 or a release puts this back instead of
// clearing the slot, as the PIC's TT=0 never touches the BS= value (ClearSetPoint gateway.asm 6.8:4144-4153 leaves
// fakesetpoint1/2, written only by SetFakeSetpoint :4289-4298).
static bool     otdRoom16CacheSet = false;   // MQTT room_setpoint: the periodic WRITE 16 value
static uint16_t otdRoom16CacheF88 = 0;
static bool     otdRoom16OvrSet   = false;   // BS= or MQTT room_setpoint: the thermostat frame override value
static uint16_t otdRoom16OvrF88   = 0;

// SR/CR response override table
static constexpr uint8_t OT_RESPONSE_OVERRIDE_MAX = 16;
struct OTResponseOverride {
  uint8_t  msgId;
  bool     active;
  uint16_t value;
};
static OTResponseOverride otResponseOverrides[OT_RESPONSE_OVERRIDE_MAX];

// --- otdSrReply begin
// TASK-1804 A6: SR= rewrites the answer on its way to the thermostat, as on the PIC; it never answers locally. The PIC
// forwards the request (CreateRequest, gateway.asm 6.6 :2384-2414, no SR lookup) and its response handlers put the SR
// bytes in (WordResponse/ByteResponse :3612-3643) with the request's own ack type (messageack :2668-2678), whatever the
// boiler answered. It applies to the Data-IDs whose TreatMessage entry is WordResponse, MandatoryWord or ByteResponse
// (dispatch table :2537-2664) and to those whose own handler jumps to WordResponse for every answer to the thermostat:
// MessageID5 :2879, MessageID8 :2922, MessageID48/49 :3094-3111, TSPBufferSize (10 12 88 90 105 107) :3338-3340.
// ByteResponse (70, 101) keeps the request's high byte ORed with the SR high byte (it clears databyte2 only; databyte1 is
// the request's byte3, StoreDataBytes :2421-2422). Recorded differences (TASK-1804 notes): MessageID100 calls
// WordResponse only with an override request or a bad answer (:3272-3283) and is left out; the PIC also takes SR for
// vendor IDs 128-255 (:2533-2534), which SR= here does not store.
// bit n = Data-ID n (0-127) gets the SR bytes; tests/test_otd_sr_reply_pic.py recomputes it from gateway.asm
static const uint32_t otdPicSrIds[4] = {   // const: in flash rodata on the ESP32-S3
  0xE7EE9528UL,   //   0- 31: 3 5 8 10 12 15 17-19 21-26 29-31
  0xFCFFFFFFUL,   //  32- 63: 32-55 58-63
  0x15FFFF7FUL,   //  64- 95: 64-70 72-88 90 92
  0x9FFFEBE7UL    //  96-127: 96-98 101-105 107 109-124 127
};
static bool otdPicSrApplies(uint8_t id) {
  if (id >= 128) return false;   // SR= stores Data-IDs 1-127 only
  return (otdPicSrIds[id >> 5] >> (id & 31)) & 1;
}
static unsigned long otdSrReply(unsigned long sentReq, unsigned long reply) {
  const uint8_t id = (uint8_t)((reply >> 16) & 0xFF);
  if (!otdPicSrApplies(id)) return reply;
  for (uint8_t i = 0; i < OT_RESPONSE_OVERRIDE_MAX; i++) {
    if (!otResponseOverrides[i].active || otResponseOverrides[i].msgId != id) continue;
    uint16_t data = otResponseOverrides[i].value;
    if (id == 70 || id == 101) data |= (uint16_t)(sentReq & 0xFF00);   // ByteResponse: the request's high byte stays
    const unsigned long ackType = ((sentReq >> 28) & 0x07) | 0x04;       // messageack: READ -> READ_ACK, WRITE -> WRITE_ACK
    unsigned long r = (ackType << 28) | ((unsigned long)id << 16) | data;
    setOTParityBit(r);
    return r;
  }
  return reply;
}
// --- otdSrReply end

// UI/KI unknown-ID table
static constexpr uint8_t OT_UNKNOWN_ID_MAX = 16;
static uint8_t otUnknownIds[OT_UNKNOWN_ID_MAX];
static uint8_t otUnknownIdCount = 0;

static bool isUnknownId(uint8_t msgId) {
  for (uint8_t i = 0; i < otUnknownIdCount; i++) {
    if (otUnknownIds[i] == msgId) return true;
  }
  return false;
}

// RM/CM response-path modifier table
struct OTResponseModify {
  uint8_t  msgId;
  bool     active;
  uint16_t value;
};
static constexpr uint8_t OT_RESPONSE_MODIFY_MAX = 8;
static OTResponseModify otResponseModifiers[OT_RESPONSE_MODIFY_MAX];

// Phase 8: Unknown ID 3-strike auto-blacklist counters (2 bits per MsgID).
// They cover MsgIDs 0-127, the range otSchedule polls. The helpers ignore
// 128-255, the OT Test & Diagnostic area (spec v4.2 section 5.1), such as
// Remeha 131-133. A reply can still carry one: the thermostat pass-through
// relays them, and nothing checks a reply's MsgID against the request.
static uint8_t otUnknownCounters[32] = {0}; // 128 MsgIDs × 2 bits = 32 bytes

static uint8_t getUnknownCount(uint8_t msgId) {
  uint8_t byteIdx = msgId >> 2;
  if (byteIdx >= sizeof(otUnknownCounters)) return 0;
  uint8_t bitShift = (msgId & 0x03) * 2;
  return (otUnknownCounters[byteIdx] >> bitShift) & 0x03;
}
static void incUnknownCount(uint8_t msgId) {
  uint8_t byteIdx = msgId >> 2;
  if (byteIdx >= sizeof(otUnknownCounters)) return;
  uint8_t bitShift = (msgId & 0x03) * 2;
  uint8_t count = (otUnknownCounters[byteIdx] >> bitShift) & 0x03;
  if (count < 3) {
    otUnknownCounters[byteIdx] &= ~(0x03 << bitShift);
    otUnknownCounters[byteIdx] |= ((count + 1) << bitShift);
  }
}
static void clearUnknownCount(uint8_t msgId) {
  uint8_t byteIdx = msgId >> 2;
  if (byteIdx >= sizeof(otUnknownCounters)) return;
  uint8_t bitShift = (msgId & 0x03) * 2;
  otUnknownCounters[byteIdx] &= ~(0x03 << bitShift);
}

// Apply an active override to a thermostat frame before it goes to the boiler.
// Only a WRITE-DATA is substituted, and only when the override value differs
// from the thermostat's own (the PIC's setbyte3/setbyte4 rule, gateway.asm:2680-2697).
// A READ-DATA passes unchanged, so the thermostat gets the boiler's own answer
// to its read. The one exception is the thermostat's MsgID 0 in gateway mode
// (ADR-229, superseding ADR-208): bits 0, 1, 2, 4, 5 and 6 of its master status
// follow CH=, HW=, CE=, H2=, SM= and BW= by the PIC readstatus rule
// (gateway.asm:2712-2742, otdRelayedStatusFrame). Returns the frame to send;
// modified is true when the data was replaced.
static unsigned long applyOverrides(unsigned long frame, bool &modified) {
  modified = false;
  uint8_t msgType = (frame >> 28) & 0x07;
  uint8_t msgId   = (frame >> 16) & 0xFF;
  uint16_t origData = frame & 0xFFFF;

  if (msgType == 0 /* READ_DATA */ && msgId == 0 && otCurrentMode == OTD_MODE_GATEWAY) {
    unsigned long rewritten = otdRelayedStatusFrame(frame);
    if (rewritten != frame) {
      modified = true;
      OTDDebugTf(PSTR("OTD: status rewrite MsgID=0 orig=0x%04X new=0x%04X\r\n"),
                 origData, (unsigned)(rewritten & 0xFFFF));
    }
    return rewritten;
  }

  // TASK-1831: with VS= held, a thermostat READ of MsgID 71 goes to the boiler as a WRITE of the VS value, as
  // the PIC does (MessageID71 sets MsgWriteOp, gateway.asm 6.8:3210-3217).
  if (msgType == 0 /* READ_DATA */ && msgId == 71) {
    for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) {
      if (otOverrides[i].active && otOverrides[i].msgId == 71) {
        frame = (1UL << 28) | (frame & 0x00FF0000UL) | otOverrides[i].overrideValue;   // WRITE_DATA, MsgID 71
        setOTParityBit(frame);
        modified = true;
        return frame;
      }
    }
  }
  // TASK-1906: a thermostat READ 99 becomes the gateway's operating mode WRITE while one is pending (ID99ReadData).
  unsigned long rewritten;
  if (otCurrentMode == OTD_MODE_GATEWAY && otdRelayRead99(frame, rewritten)) { modified = true; return rewritten; }
  // TASK-1803: a thermostat READ 27 carries the OT= value, a READ 56/57 the new SW=/SH= value once. TASK-3878: a WRITE 27 carries
  // the OT= value too, like the writes in the table below also when master mode relays it.
  if ((otCurrentMode == OTD_MODE_GATEWAY || msgType == 1) && otdRelayRewrite(frame, rewritten)) { modified = true; return rewritten; }
  if (msgType != 1 /* WRITE_DATA */) return frame;

  for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) {
    if (otOverrides[i].active && otOverrides[i].msgId == msgId) {
      if (otOverrides[i].overrideValue == origData) break;  // already the override value
      // Replace data value (lower 16 bits) while keeping msg type + data-id
      frame = (frame & 0xFFFF0000UL) | otOverrides[i].overrideValue;
      setOTParityBit(frame);
      modified = true;
      OTDDebugTf(PSTR("OTD: override MsgID=%u orig=0x%04X new=0x%04X\r\n"),
                 msgId, origData, otOverrides[i].overrideValue);
      break;
    }
  }
  return frame;
}

// Update the write cache in the schedule table for a given MsgID
static void updateWriteCache(uint8_t msgId, uint16_t value) {
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    if (otSchedule[i].isWrite && otSchedule[i].msgId == msgId) {
      otSchedule[i].cachedValue = value;
      otSchedule[i].valueSet = true;
      return;
    }
  }
}

// TASK-1855: a one-shot WRITE from the command ring that carries the value of a write schedule entry counts as that
// entry's send, so the schedule's refresh follows after its interval instead of repeating the same WRITE at once
// (a new entry has lastSentMs 0 and is due immediately). The PIC sends one frame per command.
static void otdNoteCmdSent(uint32_t frame, uint32_t now) {
  if (((frame >> 28) & 0x07) != 1) return;   // WRITE_DATA only
  const uint8_t id = (uint8_t)((frame >> 16) & 0xFF);
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    if (otSchedule[i].isWrite && otSchedule[i].msgId == id && otSchedule[i].cachedValue == (uint16_t)(frame & 0xFFFF)) {
      otSchedule[i].lastSentMs = now;
      return;
    }
  }
}

// Async state tracking for non-blocking OT requests
static bool     otMasterRequestActive = false;   // true while waiting for boiler response
static unsigned long otLastSentRequest = 0;      // frame we sent (for bridge logging)
static OTDirectRequestOrigin otLastRequestOrigin = OT_DIRECT_ORIGIN_GATEWAY;
// The thermostat's own frame behind the request in flight, as it arrived before
// applyOverrides(). otSlaveFrame can take the next thermostat frame before the
// boiler answers, so the reply to an overridden frame is built from this copy.
static unsigned long otLastThermostatRequest = 0;
// ADR-223: the gateway loop hands each received thermostat frame to the TT=/TC= release rule once,
// before the alternative-slot, UI= and SR= branches (gateway.asm TreatMessage runs before them),
// although it may take several loop passes before the frame is forwarded.
static bool otSlaveFrameNoted = false;
// TASK-1812 (ADR-241): a master-mode relay of a thermostat write answers only its own request. Every received
// thermostat frame counts up otdSlaveFrameSeq; the relay keeps the count of its frame and the time it was sent.
// The relay waits the master wait time like the scheduler: OTD_MWT_MS from otdLastConvEndMs (TASK-1954, declared
// next to otLastAnySendMs, stamped by handleMasterResponse()).
static uint32_t otdSlaveFrameSeq = 0;
static uint32_t otdRelaySeq = 0;
static uint32_t otdRelaySentMs = 0;

// TASK-1798: an answer to the thermostat goes out once the slave side is ready. The library refuses a
// slave send for RESPONSE_TIME (50 ms) after a received frame (OpenTherm.cpp:443, sendResponse() returns
// false while isReady() is false), and the gateway makes some answers itself in the same loop pass
// (master mode, UI=, SR=, the alternative and MsgID 28 slots). A refused answer is kept here and sent
// from loopOTDirect() as soon as the gate opens; it is dropped, and logged, when the next thermostat
// frame arrives or after OTD_REPLY_DEADLINE_MS. OT spec v4.2: a slave answers 20-400 ms after the master frame
// (:1093-1095), a slave that is a gateway waits for the next slave in line and has no maximum (:1097-1098); the 800 ms
// in the library comment (OpenTherm.cpp:8) is not in v4.2. 750 ms bounds how long a held answer is still useful.
static constexpr uint32_t OTD_REPLY_DEADLINE_MS = 750;
static unsigned long otdReplyFrame = 0;
static uint32_t otdReplySinceMs = 0;
static bool otdReplyPending = false;
static OTDirectMode otdReplyMode = OTD_MODE_GATEWAY;   // a mode switch drops a held answer
static bool otdReplyLogA = false;   // log the held answer as A once it leaves (relayed path only)
static void bridgeFrameToParser(char, unsigned long);   // defined below; host tests cut the definition by its signature

static void otdReplyDrop(const char* why) {
  if (!otdReplyPending) return;
  otdReplyPending = false;
  OTDDebugTf(PSTR("OTD: reply to thermostat dropped (%s), MsgID=%u\r\n"), why,
             (unsigned)((otdReplyFrame >> 16) & 0xFF));
}

// Send now, or keep it for otdReplyService(). Returns true when it went out now.
static bool otdSendReply(unsigned long reply) {
  otdReplyDrop("replaced");
  if (otSlave.sendResponse(reply)) return true;
  otdReplyFrame = reply;
  otdReplySinceMs = millis();
  otdReplyMode = otCurrentMode;
  otdReplyLogA = false;
  otdReplyPending = true;
  return false;
}

static void otdReplyService() {
  if (!otdReplyPending) return;
  if (otCurrentMode != otdReplyMode) { otdReplyDrop("mode switch"); return; }
  // the deadline first: after a stalled loop the thermostat no longer waits for this answer
  if ((uint32_t)(millis() - otdReplySinceMs) >= OTD_REPLY_DEADLINE_MS) { otdReplyDrop("too late"); return; }
  if (otSlave.sendResponse(otdReplyFrame)) {
    otdReplyPending = false;
    if (otdReplyLogA) bridgeFrameToParser('A', otdReplyFrame);
  }
}

static void handleSlaveRequest(unsigned long request, OpenThermResponseStatus status) {
  otdReplyDrop("next thermostat frame");   // any received frame, also an invalid one, ends the old request
  otdSlaveFrameSeq++;   // TASK-1812: also an invalid frame starts a new conversation
  if (status == OpenThermResponseStatus::SUCCESS) {
    otSlaveFrame = request;
    otSlaveFramePending = true;
#if defined(_VERSION_PRERELEASE)
    otdTimingAcceptedUs = otSlave.lastRxEdgeUs();   // TASK-3522: its stop bit, taken now, before a later edge moves the stamp
#endif
    otSlaveFrameNoted = false;
  }
}

// ---------------------------------------------------------------------------
// OTDirect bridge log helper — mirrors the PIC ser2net command log shape.
// ---------------------------------------------------------------------------
static void otDirectBridgeEvent(char prefix, const char* msg, size_t len) {
  ClrLog();
  AddLog(getOTLogTimestamp());
  AddLogf_P(PSTR(" %c "), prefix);
  if (msg && len > 0) {
    AddLogf_P(PSTR("%.*s"), static_cast<int>(len), msg);
  }
  AddLogln();
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryMute(true);    // ADR-302 decision 8: the bridge command echo stays out of the recorder, telnet unchanged
#endif
  Debug(ot_log_buffer);
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryMute(false);
#endif
  sendLogToWebSocket(ot_log_buffer);
  ClrLog();
}

// ---------------------------------------------------------------------------
// otDirectBridgeWriteLine — fan OT-direct bridge output to TCP port 25238.
// Mirrors dispatchOTGWInputLine(): write payload, then CRLF, no heap.
// ---------------------------------------------------------------------------
static void otDirectBridgeWriteLine(const char* line, size_t len) {
  if (!line || len == 0) return;
  if (!settings.mqtt.bLegacyPort25238Enabled) return;
  OTGWstream.write(reinterpret_cast<const uint8_t*>(line), len);
  OTGWstream.write('\r');
  OTGWstream.write('\n');
}

// TASK-1804 B3a: the PIC prints the command's two letters and ": " as soon as the header checks pass (SerialCmdSub,
// gateway.asm 6.6 :3695-3703) and the error code after them (:1425-1431), so an error after a valid header reads
// "CH: BV"; only the header failures stay a bare SE. handleOTDirectCommand() sets this prefix once buf[2] is '='
// (OtdCmdPrefixScope). This is wire parity with the PIC; pyotgw handles both forms (commandprocessor.py:54-58, :66-71).
static char otdCmdPrefix[3] = {0, 0, 0};

struct OtdCmdPrefixScope {
  char saved[3];
  OtdCmdPrefixScope() { memcpy(saved, otdCmdPrefix, sizeof(saved)); otdCmdPrefix[0] = 0; }
  void set(char c0, char c1) { otdCmdPrefix[0] = c0; otdCmdPrefix[1] = c1; otdCmdPrefix[2] = 0; }
  ~OtdCmdPrefixScope() { memcpy(otdCmdPrefix, saved, sizeof(saved)); }
};

static bool otdIsCmdErrorCode(const char* s) {
  static const char codes[] PROGMEM = "NGSEBVORNSNF";
  for (size_t i = 0; i + 1 < sizeof(codes); i += 2) {
    if (s[0] == (char)pgm_read_byte(&codes[i]) && s[1] == (char)pgm_read_byte(&codes[i + 1])) return true;
  }
  return false;
}

static void otDirectBridgeProcessStatus(const char* status) {
  if (!status) return;
  if (otdCmdPrefix[0] && otdIsCmdErrorCode(status)) {
    const char line[7] = { otdCmdPrefix[0], otdCmdPrefix[1], ':', ' ', status[0], status[1], '\0' };   // processOT logs it as a C string
    otDirectBridgeWriteLine(line, 6);
    processOT(line, 6);
    return;
  }
  otDirectBridgeWriteLine(status, 2);
  processOT(status, 2);
}

// ---------------------------------------------------------------------------
// handleOTDirectBridgeStream — line-buffered TCP bridge input for OTGW32
// Recreates the command-line behavior of the PIC-backed 25238 bridge, but
// routes complete lines to the OTDirect command path instead of OTGWSerial.
// ---------------------------------------------------------------------------
void handleOTDirectBridgeStream() {
  if (!isOTDirectEnabled()) return;
  if (!settings.mqtt.bLegacyPort25238Enabled) return;

  static constexpr size_t kMaxBridgeWrite = 128;
  // Bound dispatched commands per call so a flooded TCP client on port 25238
  // cannot starve the rest of doBackgroundTasks(). Pending bytes drain on the
  // next call. (HTTP now serves on the AsyncTCP task; this bound protects the
  // cooperative loop, not handleClient().)
  static constexpr size_t kMaxLinesPerDrain = 4;
  static char sWrite[kMaxBridgeWrite];
  static size_t bytes_write = 0;
  static bool discardCurrentWriteLine = false;
  static uint32_t droppedWriteLines = 0;
  size_t cmdsProcessed = 0;

  while (OTGWstream.available() && cmdsProcessed < kMaxLinesPerDrain) {
    int inByte = OTGWstream.read();
    if (inByte < 0) break;
    otgwStreamRxNote();   // TASK-1450: LAN witness for the WiFi dead-link check

    char outByte = static_cast<char>(inByte);
    if (outByte == '\r') {
      if ((bytes_write == 0) && !discardCurrentWriteLine) continue;

      sWrite[bytes_write] = '\0';
      if (discardCurrentWriteLine) {
        droppedWriteLines++;
        OTDDebugTf(PSTR("OTDirect bridge line dropped after overflow. Dropped lines total: %lu\r\n"),
                   static_cast<unsigned long>(droppedWriteLines));
      } else {
#if HAS_REMOTE_TELEMETRY
        remoteTelemetryMute(true);    // ADR-302 decision 8: the bridge command text stays out of the stream
#endif
        OTDDebugTf(PSTR("OTDirect bridge: Sending [%s] (%d)\r\n"), sWrite, static_cast<int>(bytes_write));
#if HAS_REMOTE_TELEMETRY
        remoteTelemetryMute(false);
#endif
        if (bytes_write > 0) {
          otDirectBridgeEvent('>', sWrite, bytes_write);
#if HAS_REMOTE_TELEMETRY
          remoteTelemetryEvBridge(sWrite, bytes_write, false);   // TASK-1473: a bridge command line
#endif
          otdBridgeLine = true;
          sendPICSerial(sWrite, static_cast<int>(bytes_write));
          otdBridgeLine = false;
        }
      }

      bytes_write = 0;
      discardCurrentWriteLine = false;
      cmdsProcessed++;
    } else if (outByte == '\n') {
      continue;
    } else if (bytes_write < (kMaxBridgeWrite - 1)) {
      if (!discardCurrentWriteLine) {
        sWrite[bytes_write++] = outByte;
      }
    } else {
      OTDDebugTf(PSTR("OTDirect bridge buffer overflow! Discarding %d bytes. Total overflows: %lu\r\n"),
                 static_cast<int>(bytes_write), static_cast<unsigned long>(droppedWriteLines + 1));
      discardCurrentWriteLine = true;
      bytes_write = 0;
    }
  }
}

// ---------------------------------------------------------------------------
// bridgeFrameToParser — format a 32-bit OT frame and feed to processOT()
// ---------------------------------------------------------------------------
static void otdPsNoteFrame(char prefix, unsigned long frame);   // TASK-1800, PS=1 store below
static void bridgeFrameToParser(char prefix, unsigned long frame) {
  otdPsNoteFrame(prefix, frame);
  // TASK-293: always feed the frame into processOT() so state, decoded
  // values, and connected-state flags stay fresh. In PS=1 mode, pass
  // suppressOutput=true so the per-frame raw "otmessage" publish and the
  // auto-leave-PS heuristic are skipped. Previously we early-returned here,
  // which froze the whole ESP32 OT-direct pipeline while PS=1 was active.
  char buf[10];
  snprintf_P(buf, sizeof(buf), PSTR("%c%08lX"), prefix, frame);
  // TASK-1800: while PS=1 is on the PIC prints no T/B/R/A reports (PrintMessage, gateway.asm:1921-1922)
  if (!otHideReports) otDirectBridgeWriteLine(buf, 9);
  // TASK-865.5: OTDirect producer. Enqueue the 9-char frame instead of calling
  // processOT() inline; the consumer (drainOTFrameQueue) parses it in loop()
  // context. otDirectBridgeWriteLine above already does the OTDirect ser2net
  // mirror producer-side, so tag source=OTDIRECT: the consumer must NOT mirror
  // it again to 25238 (TASK-865.6). suppressOutput rides the queue item as
  // otHideReports (PS=1 raw-frame suppression).
  //
  // TASK-1086: a frame this gateway made itself goes out as
  // OTFRAME_SRC_OTDIRECT_LOCAL, and processOT() does not count it as boiler
  // evidence in the unsupported bitmaps. Every 'A' is one: master mode, the
  // UI= and SR= tables and replyToThermostat() answer the thermostat
  // themselves. In loopback mode every 'B' is taken as one
  // (simulateLoopbackResponse). That also tags the few real boiler replies
  // loopback mode sees (the boot probe and handshake in initOTDirect(), a
  // reply still in flight at GW=L): an observation lost, never a fake one
  // counted. The tag is fixed when the frame is made, so a frame still queued
  // across a GW= mode switch keeps it.
  const bool localAnswer = (prefix == 'A') || (prefix == 'B' && IS_LOOPBACK_MODE());
  enqueueOTFrame(buf, 9, otHideReports, localAnswer ? OTFRAME_SRC_OTDIRECT_LOCAL : OTFRAME_SRC_OTDIRECT);
}

// ---------------------------------------------------------------------------
// buildStatusRequest — construct MsgID 0 master request with current flags
// ---------------------------------------------------------------------------
// TASK-1346: true while the CS= override for MsgID 1 is in force. CS=0, the TASK-442
// heartbeat expiry and satDisable() all clear it through clearWriteOverride(1).
static bool otdCsOverrideActive() {
  for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) {
    if (otOverrides[i].msgId == 1) return otOverrides[i].active;
  }
  return false;
}

// TASK-1346: bit0 of the MsgID 0 master status the boiler sees. PIC semantics
// (gateway.asm:53 "CH=1 Override the CH enable bit when CS != 0"; pyotgw/pyotgw.py:602-603):
// CH= takes effect only while a CS override is active; otherwise the board's own bit0 stands.
// --- otdEffectiveMasterFlags begin
static uint8_t otdEffectiveMasterFlags(uint8_t boardFlags, bool chModeOff, bool csOverrideActive) {
  if (!csOverrideActive) return boardFlags;
  return chModeOff ? (uint8_t)(boardFlags & ~0x01) : (uint8_t)(boardFlags | 0x01);
}
// --- otdEffectiveMasterFlags end

// ADR-229 (supersedes ADR-208): the thermostat's relayed MsgID 0 READ_DATA gets bits 0, 1, 2, 4,
// 5 and 6 of its master status (high byte) by the PIC readstatus rule (gateway.asm:2712-2742):
// per bit a mask (the command is in force) and a value. Bit 0 keeps the ADR-208 rule (CH= while a
// CS override is active, otdEffectiveMasterFlags). Bits 3 and 7 and the low byte pass unchanged;
// parity is recomputed only when the frame changed. No command in force: unchanged.
// --- otdRelayedStatus begin
static uint8_t otdRelayedStatusHB(uint8_t hb, const OtdStatusCmd& c) {
  uint8_t mask = 0, val = 0;
  if (c.dhwSwitch)   { mask |= 0x02; if (c.dhwEnable)  val |= 0x02; }
  if (c.coolHeld)    { mask |= 0x04; if (c.coolEnable) val |= 0x04; }
  if (c.ch2Held)     { mask |= 0x10; if (c.ch2Enable)  val |= 0x10; }
  if (c.summer)      { mask |= 0x20; val |= 0x20; }
  if (c.dhwBlocking) { mask |= 0x40; val |= 0x40; }
  hb = (uint8_t)((hb & (uint8_t)~mask) | val);
  return otdEffectiveMasterFlags(hb, c.chModeOff, c.csOverride);
}

static bool otdWriteOverrideActive(uint8_t msgId) {
  for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) {
    if (otOverrides[i].msgId == msgId) return otOverrides[i].active;
  }
  return false;
}

// The commands in force, for the thermostat's status and for the gateway's own (buildStatusRequest).
static OtdStatusCmd otdStatusCmdNow() {
  const bool push = otPushSpoof;   // TASK-1845: DHW enable is forced only while the gateway spoofs the push
  OtdStatusCmd c;
  c.csOverride  = otdCsOverrideActive();
  c.chModeOff   = otChModeOff;
  c.dhwSwitch   = (otDHWOverride != 0xFF) || push;
  c.dhwEnable   = (otDHWOverride == 1) || push;
  c.coolHeld    = otdWriteOverrideActive(7);    // CL= (and CC=) write MsgID 7
  c.coolEnable  = otCoolingEnable;
  c.ch2Held     = otdWriteOverrideActive(8);    // C2= writes MsgID 8
  c.ch2Enable   = otCH2Enable;                 // TASK-1833: on until H2=0
  c.summer      = otSummerMode;
  c.dhwBlocking = otDHWBlocking;
  return c;
}

static unsigned long otdRelayedStatusFrame(unsigned long frame) {
  const uint8_t hb = (uint8_t)((frame >> 8) & 0xFF);
  const uint8_t eff = otdRelayedStatusHB(hb, otdStatusCmdNow());
  if (eff == hb) return frame;
  frame = (frame & 0xFFFF00FFUL) | ((unsigned long)eff << 8);
  setOTParityBit(frame);
  return frame;
}

// Reply data for a rewritten MsgID 0: the boiler's slave status (low byte) with the
// thermostat's original master status (high byte), as the PIC statusreturn (gateway.asm:2745-2750).
static uint16_t otdStatusReplyData(uint16_t thermostatData, uint16_t boilerData) {
  return (uint16_t)((thermostatData & 0xFF00) | (boilerData & 0x00FF));
}
// --- otdRelayedStatus end

// TASK-1701, TASK-1707: whether the gateway may send frames of its own between the thermostat's.
// In gateway mode with a thermostat on the bus the boiler gets one frame per thermostat frame, as
// on the PIC (gateway.asm:2384-2414, HandleRequest/CreateRequest): the thermostat's own frame, with
// the ADR-208 bit 0 rule applied to its MsgID 0 in applyOverrides, or a request of the gateway's own
// in an alternative slot (otdAltSlotTaken). The PIC generates frames on its own timer only
// without a thermostat (gateway.asm:1770-1816, StandAloneMsg). A second MsgID 0 with the
// gateway's own CH enable made the boiler follow whichever status came last (tjfs, 2026-11-07).
// --- otdOwnStatusAllowed begin
static bool otdOwnFramesAllowed(bool gatewayMode, bool thermostatConnected) {
  return !(gatewayMode && thermostatConnected);
}
// --- otdOwnStatusAllowed end

static unsigned long buildStatusRequest() {
  // Build a complete READ_DATA request so message type, data-id and parity are correct.
  // MsgID 0: Master status flags in data-value HB (bits 15-8), LB = 0 (slave fills it)
  // One rule with the thermostat's status, as on the PIC (readstatus, ADR-229): a held CL= or C2= sets cooling or CH2 enable until
  // CE=0 / H2=0. The base is otMasterStatusFlags, so CE=1 or H2=1 alone keeps its bit here.
  uint8_t flags = otdRelayedStatusHB(otMasterStatusFlags, otdStatusCmdNow());
  // Master mode: CH enable (bit 0) stays on while SAT is enabled, also during its hand-back or before
  // its first CS. Without SAT and without a CS override (an external CS= or a thermostat write on the
  // slave interface) nothing sets a flow setpoint, so bit 0 is off. DHW and the other bits are unchanged.
  // TASK-1806: the same in gateway mode, where the scheduler sends a status of its own only once the thermostat is
  // gone (otdOwnFramesAllowed; the alternative slots never carry MsgID 0). Like the PIC's standalone status: CH enable
  // only with a CS= in force (readstatus, gateway.asm 6.6 :2712-2742), not the board default that the 16 C setback
  // used to pair with a flow setpoint.
  const bool ownStatusRule = IS_MASTER_MODE() || otCurrentMode == OTD_MODE_GATEWAY;
  if (ownStatusRule && !otdCsOverrideActive() && !satOwnsControlSetpoint()) flags &= (uint8_t)~0x01;
  return OpenTherm::buildRequest(
    OpenThermMessageType::READ_DATA,
    OpenThermMessageID::Status,
    ((unsigned int)flags << 8)
  );
}

// ---------------------------------------------------------------------------
// enableStepUp — enable 24V step-up converter for OT slave bus
// ---------------------------------------------------------------------------
static void enableStepUp() {
  // ADR-357: only a board with a step-up has it on PIN_STEPUP_ENABLE (on a LOLIN S3 Mini GPIO10 is the D8 hole).
  if (!boardProfileHas(comboActivePinMap(), BOARD_CAP_STEPUP)) {
    OTDDebugTln(F("OT-direct: no step-up on this board"));
    return;
  }
  pinMode(PIN_STEPUP_ENABLE, OUTPUT);
  digitalWrite(PIN_STEPUP_ENABLE, HIGH);
  delay(50);  // Allow voltage to stabilize
  OTDDebugTln(F("OT-direct: 24V step-up enabled"));
}

// ---------------------------------------------------------------------------
// probeOTBus — check if OT master input shows idle (HIGH) state
// ---------------------------------------------------------------------------
static bool probeOTBus() {
  const int inPin = otdMasterInPin();
  pinMode(inPin, INPUT);
  // Manchester idle = line HIGH. Sample a few times to confirm stable.
  int highCount = 0;
  for (int i = 0; i < 10; i++) {
    if (digitalRead(inPin) == HIGH) highCount++;
    delayMicroseconds(100);
  }
  return (highCount >= 7);  // ≥70% HIGH = likely idle OT bus
}

// ---------------------------------------------------------------------------
// otdBootHandshake — boot status request and protocol handshake to the boiler (master mode only, TASK-1835)
// Blocking calls are acceptable: it runs from initOTDirect() in setup(), before the cooperative loop.
// ---------------------------------------------------------------------------
static void otdBootHandshake() {
  // 7. Send initial status request to boiler to check connectivity
  // Blocking calls are acceptable during setup() — not yet in cooperative loop
  unsigned long request = buildStatusRequest();
  unsigned long response = otdBootSend(request);
  if (otMaster.isValidResponse(response)) {
    state.otBus.bOnline = true;
    OTDDebugTln(F("OT-direct: Boiler responded — OT bus online"));
    sendWebSocketJSON("{\"type\":\"status\",\"msg\":\"OTDirect: connected\"}");
    bridgeFrameToParser('R', request);
    bridgeFrameToParser('B', response);
  } else {
    state.otBus.bOnline = false;
    DebugTln(F("OT-direct: No valid boiler response — OT bus offline (will retry in loop)"));
  }

  // 8. OT protocol handshake — identify ourselves to the boiler.
  //    MsgID 2: Master config flags (HB) + MemberID (LB). We set Smart Power bit if available.
  //    MsgID 124: OpenTherm version we speak (f8.8, 2.2 = 0x0233).
  //    MsgID 126: Master product type (HB) + version (LB).
  //    These are one-time WRITE_DATA, not polled.
  if (state.otBus.bOnline) {
    unsigned long handshake;

    // MsgID 2: Master config (HB=flags bit0=SmartPower, LB=MemberID 0)
    handshake = OpenTherm::buildRequest(
      OpenThermMessageType::WRITE_DATA,
      OpenThermMessageID::MConfigMMemberIDcode,
      0x0100  // HB=0x01 (Smart Power supported), LB=0x00 (MemberID)
    );
    response = otdBootSend(handshake);
    bridgeFrameToParser('R', handshake);
    if (otMaster.isValidResponse(response)) bridgeFrameToParser('B', response);

    // MsgID 3: Read slave config to learn what the boiler supports
    handshake = OpenTherm::buildRequest(
      OpenThermMessageType::READ_DATA,
      OpenThermMessageID::SConfigSMemberIDcode,
      0
    );
    response = otdBootSend(handshake);
    bridgeFrameToParser('R', handshake);
    if (otMaster.isValidResponse(response)) {
      bridgeFrameToParser('B', response);
      uint8_t slaveConfig = (response >> 8) & 0xFF;
      OTDDebugTf(PSTR("OT-direct: Slave config=0x%02X (DHW=%d ModCtrl=%d Cool=%d CH2=%d)\r\n"),
        slaveConfig,
        (slaveConfig & 0x01) ? 1 : 0,  // DHW present
        (slaveConfig & 0x02) ? 0 : 1,  // 0=modulating, 1=on-off
        (slaveConfig & 0x04) ? 1 : 0,  // Cooling supported
        (slaveConfig & 0x10) ? 1 : 0); // CH2 present
    }

    // MsgID 124: OT protocol version (f8.8: 2.2 = 0x0233 ≈ 2.20)
    handshake = OpenTherm::buildRequest(
      OpenThermMessageType::WRITE_DATA,
      OpenThermMessageID::OpenThermVersionMaster,
      0x0233  // 2.2 in f8.8 (2 + 51/256 ≈ 2.20)
    );
    response = otdBootSend(handshake);
    bridgeFrameToParser('R', handshake);
    if (otMaster.isValidResponse(response)) bridgeFrameToParser('B', response);

    // MsgID 126: Master product type=0 (gateway), version=1
    handshake = OpenTherm::buildRequest(
      OpenThermMessageType::WRITE_DATA,
      OpenThermMessageID::MasterVersion,
      0x0001  // HB=type 0, LB=version 1
    );
    response = otdBootSend(handshake);
    bridgeFrameToParser('R', handshake);
    if (otMaster.isValidResponse(response)) bridgeFrameToParser('B', response);

    OTDDebugTln(F("OT-direct: Protocol handshake complete"));
  }
}

// ---------------------------------------------------------------------------
// initOTDirect — called from setup() on OTGW32 builds
// ---------------------------------------------------------------------------
static void otdRestoreStored();   // TASK-3775, defined with the command handlers
void initOTDirect() {
  DebugTln(F("OT-direct: Initializing direct GPIO OpenTherm..."));

  // 1. Restore operating mode from persistent settings
  otCurrentMode = otdModeFromSetting(settings.otd.iMode);
  // Initialize bypass relay hardware
#if HAS_BYPASS_RELAY
  pinMode(PIN_BYPASS_RELAY, OUTPUT);
  digitalWrite(PIN_BYPASS_RELAY, IS_BYPASS_MODE() ? HIGH : LOW);
  OTDDebugTf(PSTR("OT-direct: Bypass relay initialized (%s)\r\n"),
          IS_BYPASS_MODE() ? "BYPASS mode" : "off");
#elif HAS_OTGW32_RELAY_DRIVE
  // TASK-3450: the OTGW32 relay on GPIO47 stays released unless the pin is driven. HIGH = relay
  // energised = normal pass-through (OT Thing otcontrol.cpp:314 drives HIGH in every mode but bypass).
  // Bypass is not reachable on this path (otdModeFromSetting maps it to gateway), so one write at boot
  // is enough. The combo reaches this code only on an OT-Direct boot, never on a PIC (Classic) boot.
  // ADR-357: only on a board profile with the relay (on a LOLIN S3 Mini GPIO47 is the RGB status pixel).
  if (boardProfileHas(comboActivePinMap(), BOARD_CAP_BYPASS_RELAY)) {
    pinMode(PIN_BYPASS_RELAY, OUTPUT);
    digitalWrite(PIN_BYPASS_RELAY, HIGH);
    OTDDebugTln(F("OT-direct: GPIO47 bypass relay driven HIGH (pass-through)"));
  } else {
    OTDDebugTln(F("OT-direct: No bypass relay on this board"));
  }
#else
  OTDDebugTln(F("OT-direct: No bypass relay on this board"));
#endif

  // TASK-184: initialize flame ratio ring buffers
  initFlameRatio();

  // Restore persisted settings to local variables
  otSetbackTemp     = settings.otd.fSetbackTemp;
  otSummerMode      = settings.otd.bSummerMode;
  otFailSafeEnabled = settings.otd.bFailSafe;
  if (otSummerMode) otMasterStatusFlags |= 0x20;


  {
    const char* modeNames[] = { "bypass", "gateway", "monitor", "master" };
    uint8_t modeIdx = (uint8_t)otCurrentMode;
    OTDDebugTf(PSTR("OT-direct: Mode=%d (%s)\r\n"), modeIdx,
            modeIdx <= 3 ? modeNames[modeIdx] : "unknown");
  }

  // Bind the OT lines to the active board profile before anything drives them (ADR-357, TASK-3524).
  otdBindLinePins();
  DebugTf(PSTR("OT-direct: pin map %s (master in %d out %d, slave in %d out %d)\r\n"),
#if HAS_RUNTIME_HW_DETECT
          boardProfileAt(comboActivePinMap()).name,
#else
          "OTGW32",
#endif
          otdMasterInPin(), otdMasterOutPin(), otdSlaveInPin(), otdSlaveOutPin());

  // 2. Enable step-up converter
  enableStepUp();

  // 3. Probe OT master input for idle bus
  bool busPresent = probeOTBus();
  if (busPresent) {
    OTDDebugTln(F("OT-direct: OT bus idle detected on master input"));
  } else {
    DebugTln(F("OT-direct: WARNING — OT master input not idle, boiler may be disconnected"));
  }

  // 4. Start OpenTherm master (talks to boiler)
  otMaster.begin(masterISR);
  otdEnableRmtTx(otMaster);
  otdTimingHook();   // TASK-3522, prerelease only: timing statistics in front of the TX callback
  otdPadStart();     // TASK-3522 AC7, prerelease only: hardware capture of the TX pad
  OTDDebugTln(F("OT-direct: Master interface started"));

  // 5. Start OpenTherm slave (listens to thermostat)
  //    In master mode with slave disabled, skip starting the slave interface.
  bool startSlave = true;
  if (IS_MASTER_MODE() && !settings.otd.bEnableSlave) {
    startSlave = false;
    OTDDebugTln(F("OT-direct: Slave interface DISABLED (master mode, bEnableSlave=false)"));
  }
  if (startSlave) {
    otSlave.begin(slaveISR, handleSlaveRequest);
    otdEnableRmtTx(otSlave);
    OTDDebugTln(F("OT-direct: Slave interface started"));
  }

  // 6. Set OT_DIRECT mode — unless a PIC was already detected on a combo board
  //    (ADR-127): do NOT clobber HW_MODE_PIC in that case. On the fixed OTGW32
  //    isPICEnabled() is always false, so this is unconditional there.
  //    Bus liveness is tracked via state.otBus.bOnline, not eMode; the
  //    OT-direct loop must keep running so it can retry/recover.
  if (!isPICEnabled()) {
    state.hw.eMode = HW_MODE_OT_DIRECT;
    OTDDebugTln(F("OT-direct: Hardware mode set to OT_DIRECT"));
  } else {
    OTDDebugTln(F("OT-direct: PIC already active — leaving HW_MODE_PIC (combo board)"));
  }

  if (!busPresent) {
    DebugTln(F("OT-direct: WARNING — OT bus not idle, boiler may be disconnected"));
  }

  // 9. Auto-detect thermostat presence (if enabled and mode is gateway)
  //    Wait a few seconds to see if any thermostat frames arrive on the slave bus.
  //    OpenTherm thermostats send MsgID 0 every ~1 second, so 5 seconds gives
  //    high confidence. If none seen, switch to master (standalone) mode.
  if (settings.otd.bAutoDetect && otCurrentMode == OTD_MODE_GATEWAY) {
    OTDDebugTln(F("OT-direct: Auto-detecting thermostat (5 second window)..."));
    uint32_t detectStart = millis();
    bool thermostatFound = false;
    while ((millis() - detectStart) < 5000UL) {
      otSlave.process();
      if (otSlaveFramePending) {
        thermostatFound = true;
        OTDDebugTln(F("OT-direct: Thermostat detected!"));
        otLastThermostatMs = millis();
        otThermostatSeen = true;
        state.otd.bThermostatConnected = true;
        break;
      }
      feedWatchDog();
      delay(50);
    }
    if (!thermostatFound) {
      OTDDebugTln(F("OT-direct: No thermostat detected — switching to master (standalone) mode for this boot"));
      applyOTDirectMode(OTD_MODE_MASTER);   // not persisted: the next boot detects again
    } else {
      OTDDebugTln(F("OT-direct: Thermostat present — staying in gateway mode"));
    }
  }

  // TASK-1944: the persisted command state is restored after the auto-detect, so the full reset of its switch into master
  // (applyOTDirectMode -> resetTransientState) cannot wipe it again.
  otdRestoreStored();   // HW, SW, SH, IT, OH, the UI= list (TASK-1836) and VS (TASK-584)

  // 10. TASK-1835 (PIC 6.8 parity audit N5): the boot status request and the protocol handshake go out only when the
  //     gateway is the master, i.e. in master mode, also when the auto-detect above just chose it for this boot. In
  //     gateway, monitor and bypass mode the gateway sends nothing of its own at boot, as the PIC (own frames only
  //     without a thermostat: gateway.asm 6.8 StandAloneMsg :1797-1820, HandleRequest :2388-2407). Gateway mode
  //     without a thermostat gets its own frames from the scheduler (otdOwnFramesAllowed, TASK-1701).
  if (IS_MASTER_MODE()) otdBootHandshake();
}

// ---------------------------------------------------------------------------
// otdActiveOverrideCount — write-override slots in use, plus 1 while a TT=/TC=
// remote override is active (TASK-1749: in gateway mode ADR-223 keeps TT=/TC= out
// of the otOverrides write table, so the count adds it for overrides_active and
// the web UI badge). In master mode TT=/TC= write MsgID 16 only while no thermostat is served (TASK-3571): then the
// write slot already shows it and the remote entry is not listed or counted twice; a served one is answer state only and
// is listed here like in gateway mode.
// ---------------------------------------------------------------------------
static bool otdRemoteOverrideListed() {
  return otRemoteOverride.mode != OT_OVERRIDE_NONE && !otRemoteOvrWritten;   // TASK-3571: written overrides show as the write slot
}
static uint8_t otdActiveOverrideCount() {
  uint8_t overrides = 0;
  for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) {
    if (otOverrides[i].active) overrides++;
  }
  if (otdRemoteOverrideListed()) overrides++;
  return overrides;
}

// ---------------------------------------------------------------------------
// updateOTDirectStatus — refresh state.otd with current schedule/override stats.
// Called from loopOTDirect() once per second so REST/MQTT always have fresh data.
// ---------------------------------------------------------------------------
void updateOTDirectStatus() {
  uint8_t total = OT_SCHEDULE_SIZE;
  uint8_t disabled = 0;
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    if (otSchedule[i].disabled) disabled++;
  }
  uint8_t overrides = otdActiveOverrideCount();
  state.otd.iScheduleTotal    = total;
  state.otd.iScheduleActive   = total - disabled;
  state.otd.iScheduleDisabled = disabled;
  state.otd.iOverrideCount    = overrides;
  state.otd.bBypassActive     = IS_BYPASS_MODE();
  state.otd.bStepUpEnabled    = boardProfileHas(comboActivePinMap(), BOARD_CAP_STEPUP) &&
                                (digitalRead(PIN_STEPUP_ENABLE) == HIGH);   // ADR-357: GPIO10 is no step-up pin elsewhere
  state.otd.bMonitorMode      = IS_MONITOR_MODE();
  state.otd.bMasterMode       = IS_MASTER_MODE();
  state.otd.eMode             = otCurrentMode;
  state.otd.iLastThermostatMs = otLastThermostatMs;
}

// ---------------------------------------------------------------------------
// sendOTDirectOverridesJSON — emit all active overrides as a JSON response.
// ADR-141 revert / TASK-885: streaming JsonEmit replaces the JsonDocument path
// (emits field-by-field directly into the AsyncResponseStream). Called from
// restAPI.ino. Caller must set CORS headers before calling this function.
// ---------------------------------------------------------------------------
void sendOTDirectOverridesJSON() {
  // Bounded JSON into the per-request response stream (TASK-865.9). The caller
  // (restAPI handleOTDirect) has already queued the CORS header via
  // sendCorsOriginHeader() before calling this.
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                  // root {
    je.beginObject(F("overrides"));    // "overrides":{

    // All four arrays are emitted unconditionally so empty tables still
    // serialize as [] — preserving the exact structure the JsonDocument path
    // (and the original hand-rolled stream before it) emitted.
    je.beginArray(F("write"));
    for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) {
      if (!otOverrides[i].active) continue;
      je.beginObject();
      je.field(F("msgid"), (uint32_t)otOverrides[i].msgId);
      je.field(F("value"), (uint32_t)otOverrides[i].overrideValue);
      je.endObject();
    }
    je.endArray();

    je.beginArray(F("response"));
    for (uint8_t i = 0; i < OT_RESPONSE_OVERRIDE_MAX; i++) {
      if (!otResponseOverrides[i].active) continue;
      je.beginObject();
      je.field(F("msgid"), (uint32_t)otResponseOverrides[i].msgId);
      je.field(F("value"), (uint32_t)otResponseOverrides[i].value);
      je.endObject();
    }
    je.endArray();

    je.beginArray(F("modify"));
    for (uint8_t i = 0; i < OT_RESPONSE_MODIFY_MAX; i++) {
      if (!otResponseModifiers[i].active) continue;
      je.beginObject();
      je.field(F("msgid"), (uint32_t)otResponseModifiers[i].msgId);
      je.field(F("value"), (uint32_t)otResponseModifiers[i].value);
      je.endObject();
    }
    je.endArray();

    je.beginArray(F("unknown"));
    for (uint8_t i = 0; i < otUnknownIdCount; i++) {
      je.value((uint32_t)otUnknownIds[i]);
    }
    je.endArray();

    // TASK-1681: while SAT is enabled the firmware refuses the heating commands (satBlocksExternalCommand) from
    // every other channel (TASK-1695), so the web UI shows why such a write override has no Clear.
    je.field(F("sat_owns"), satOwnsControlSetpoint());

    // TASK-1749: the TT=/TC= remote override (ADR-223 answer state, not a write override) as its
    // own entry; null when none is active. msgid9_answered: the thermostat read MsgID 9 since it
    // was set. accepted: a thermostat MsgID 16 frame matched it. mismatches: frames that did not.
    if (otdRemoteOverrideListed()) {
      je.beginObject(F("remote"));
      je.field(F("mode"), otRemoteOverride.mode == OT_OVERRIDE_TEMPORARY ? F("temporary") : F("constant"));
      je.field(F("value"), (float)((int16_t)otRemoteOverride.f88Value / 256.0f), (uint8_t)2);
      je.field(F("msgid9_answered"), otRemoteOverride.bMsgId9Answered);
      je.field(F("accepted"), otRemoteOverride.bAccepted);
      je.field(F("mismatches"), (uint32_t)otRemoteOverride.mismatchCount);
      je.endObject();
    } else {
      je.fieldRaw(F("remote"), "null");
    }

    je.endObject();                    // close "overrides"

    // TASK-498 (4B-M2): expose queue depth + high-water-mark so non-telnet
    // clients (web UI, MQTT-driven dashboards) can monitor the OT command
    // queue load. "queue" is a sibling of "overrides", not nested under it.
    // Normal operation should keep highWater well below capacity; climbing
    // values indicate a producer-rate problem worth investigation.
    je.beginObject(F("queue"));        // "queue":{
    je.field(F("depth"),     (uint32_t)otCmdQueueDepth());
    je.field(F("highWater"), (uint32_t)otCmdQueueHighWater);
    je.field(F("capacity"),  (uint32_t)OT_CMD_QUEUE_SIZE);
    je.endObject();                    // close "queue"

    je.endObject();                    // close root
  }
  restFinalize();
}

// ---------------------------------------------------------------------------
// Loopback test mode — simulated boiler data table
// Provides realistic OT values so the full stack (parser, MQTT, WebSocket,
// REST, HA discovery) can be exercised without any boiler hardware.
// Table indexed by MsgID; 0xFFFF = not supported (reply UNKNOWN_DATA_ID).
// Values are f8.8 or raw uint16 depending on the MsgID data type.
// ---------------------------------------------------------------------------
static const uint16_t PROGMEM otLoopbackData[128] = {
  // MsgID  0: Status — slave flags: flame=1, CH=1, DHW=0 → 0x0A (bits: flame+CH mode)
  0x000A,
  // MsgID  1: TSet (control setpoint) — 45.0°C → 0x2D00
  0x2D00,
  // MsgID  2: Master config / member ID
  0x0000,
  // MsgID  3: Slave config / member ID — DHW present, modulating
  0x000B,
  // MsgID  4: Remote command — not supported
  0xFFFF,
  // MsgID  5: Application-specific flags
  0x0000,
  // MsgID  6: Remote param flags
  0x0000,
  // MsgID  7: Cooling control signal — not supported
  0xFFFF,
  // MsgID  8: TsetCH2 — not supported
  0xFFFF,
  // MsgID  9: Remote override room setpoint — 0
  0x0000,
  // MsgID 10: TSP count
  0x0000,
  // MsgID 11: TSP entry — not supported
  0xFFFF,
  // MsgID 12: FHB size — 0
  0x0000,
  // MsgID 13: FHB entry — not supported
  0xFFFF,
  // MsgID 14: Max relative modulation — 80%
  0x5000,
  // MsgID 15: Max boiler capacity / min modulation
  0x1E14,   // 30kW / 20%
  // MsgID 16: TrSet (room setpoint) — 20.5°C
  0x1480,
  // MsgID 17: Relative modulation level — 55.0%
  0x3700,
  // MsgID 18: CH water pressure — 1.5 bar
  0x0180,
  // MsgID 19: DHW flow rate — 0.0 (no DHW active)
  0x0000,
  // MsgID 20: Day of week / time
  0x0000,
  // MsgID 21: Date
  0x0000,
  // MsgID 22: Year
  0x07E8,   // 2024
  // MsgID 23: Second setpoint room — not supported
  0xFFFF,
  // MsgID 24: Room temperature — 20.2°C → 0x1433
  0x1433,
  // MsgID 25: Boiler flow temperature — 42.5°C
  0x2A80,
  // MsgID 26: DHW temperature — 48.0°C
  0x3000,
  // MsgID 27: Outside temperature — 8.5°C
  0x0880,
  // MsgID 28: Return water temperature — 35.0°C
  0x2300,
  // MsgID 29: Solar storage temperature — not supported
  0xFFFF,
  // MsgID 30: Solar collector temperature — not supported
  0xFFFF,
  // MsgID 31: Flow temperature CH2 — not supported
  0xFFFF,
  // MsgID 32: DHW2 temperature — not supported
  0xFFFF,
  // MsgID 33: Exhaust temperature (s16) — 120°C → 0x0078
  0x0078,
  // MsgID 34-47: reserved / not supported
  0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,
  0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,
  // MsgID 48: DHW setpoint upper/lower bounds
  0x3C1E,   // 60°C / 30°C
  // MsgID 49: Max CH water setpoint upper/lower bounds
  0x5A14,   // 90°C / 20°C
  // MsgID 50-55: not supported
  0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,
  // MsgID 56: DHW setpoint — 50.0°C
  0x3200,
  // MsgID 57: Max CH water setpoint — 65.0°C
  0x4100,
  // MsgID 58-115: not supported
  0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,  // 58-65
  0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,  // 66-73
  0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,  // 74-81
  0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,  // 82-89
  0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,  // 90-97
  0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,  // 98-105
  0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,  // 106-113
  0xFFFF, 0xFFFF,                                                    // 114-115
  // MsgID 116: Burner starts — 1234
  0x04D2,
  // MsgID 117: CH pump starts — 567
  0x0237,
  // MsgID 118: DHW pump/valve starts — 89
  0x0059,
  // MsgID 119: DHW burner starts — 45
  0x002D,
  // MsgID 120: Burner hours — 5678
  0x162E,
  // MsgID 121: CH pump hours — 4321
  0x10E1,
  // MsgID 122: DHW pump/valve hours — 876
  0x036C,
  // MsgID 123: DHW burner hours — 234
  0x00EA,
  // MsgID 124: OT version master — 2.2
  0x0202,
  // MsgID 125: OT version slave — 2.2
  0x0202,
  // MsgID 126: Master product — type 1, version 1
  0x0101,
  // MsgID 127: Slave product — type 4, version 5
  0x0405,
};

// ---------------------------------------------------------------------------
// simulateLoopbackResponse — generate a fake boiler response for a request.
// Looks up the MsgID in otLoopbackData[]; 0xFFFF → UNKNOWN_DATA_ID.
// WRITE_DATA requests are accepted (WRITE_ACK) and update the table cache.
// ---------------------------------------------------------------------------
static unsigned long simulateLoopbackResponse(unsigned long request) {
  uint8_t msgId = (request >> 16) & 0xFF;
  uint8_t reqType = (request >> 28) & 0x07;

  // WRITE_DATA (type 1) — accept the write, echo data back as WRITE_ACK.
  // Answered before the table lookup: a write never reads otLoopbackData, so it
  // stays valid across the whole 0-255 id range.
  if (reqType == 1) {
    uint16_t writeData = request & 0xFFFF;
    return buildOTResponse(5, msgId, writeData);  // type 5 = WRITE_ACK
  }

  // TASK-1072: msgId spans 0-255 but the table holds 128 entries. Reading past
  // the end is a valid flash access on ESP32 so it does not fault; it silently
  // fabricates a value from whatever PROGMEM follows and returns it as a
  // READ_ACK. That range is the OEM/vendor area, which includes the Remeha ids
  // 131-133 that TASK-1068 made decodable, so an unguarded lookup can feed the
  // decoder invented Remeha data. An id the table does not cover is simply one
  // this simulated boiler does not implement, which is what UNKNOWN_DATA_ID says.
  constexpr uint8_t kLoopbackTableEntries =
      (uint8_t)(sizeof(otLoopbackData) / sizeof(otLoopbackData[0]));
  if (msgId >= kLoopbackTableEntries) {
    return buildOTResponse(7, msgId, 0);  // type 7 = UNKNOWN_DATA_ID
  }

  // READ_DATA (type 0) — look up simulated value
  uint16_t data = pgm_read_word(&otLoopbackData[msgId]);
  if (data == 0xFFFF) {
    return buildOTResponse(7, msgId, 0);  // type 7 = UNKNOWN_DATA_ID
  }
  return buildOTResponse(4, msgId, data);   // type 4 = READ_ACK
}

// ---------------------------------------------------------------------------
// buildOverriddenReply: the reply to a thermostat WRITE-DATA whose data an
// override replaced. As the PIC builds it (gateway.asm:2456-2472, CreateMessage
// :3464-3471): the acknowledgement that matches the request type, with the
// thermostat's own Data-ID and data, whatever the boiler answered. MsgID 56/57
// (SW=/SH=) have one rule of their own, whatever the frame's parity bit: a
// boiler WRITE-ACK returns the value the boiler echoed, a boiler UNKNOWN-DATAID
// the override value, and a DATA-INVALID the thermostat's own value. The PIC
// gives these answers for a frame with parity bit 0 (gateway.asm:3128-3147,
// :3164-3182). For parity bit 1 its setbyte1 (:2672-2677) marks the frame
// rewritten, so a boiler WRITE-ACK gets WRITE-ACK(SW/SH) and a DATA-INVALID
// gets WRITE-ACK with the MsgID 48/49 upper bound (:2416-2418, :2463-2473).
// ---------------------------------------------------------------------------
static unsigned long buildOverriddenReply(unsigned long thermostatReq, unsigned long sentReq,
                                          unsigned long boilerResp) {
  const uint8_t msgId = (thermostatReq >> 16) & 0xFF;
  const uint8_t type  = ((thermostatReq >> 28) & 0x07) | 0x04;   // request type + response bit: WRITE_DATA -> WRITE_ACK
  uint16_t data = thermostatReq & 0xFFFF;
  if (msgId == 0) {
    // ADR-208: a rewritten MsgID 0 READ_DATA. A boiler READ_ACK gives the slave status;
    // any other boiler answer goes back to the thermostat as it came.
    if (((boilerResp >> 28) & 0x07) != 4) return boilerResp;
    return buildOTResponse(type, msgId, otdStatusReplyData(data, (uint16_t)(boilerResp & 0xFFFF)));
  }
  if (msgId == 27) {
    // TASK-1803: the thermostat gets the OT= value back with the ack of its request (UserOutsideTemp, gateway.asm
    // 6.8:3078-3088), whatever the boiler answered.
    return buildOTResponse(type, msgId, (uint16_t)(sentReq & 0xFFFF));
  }
  if (msgId == 99) {
    // TASK-1906: the rewritten READ 99 is answered with the gateway's operating modes (OperModeAck/OperModeData,
    // gateway.asm 6.8:3245-3250), whatever the boiler answered.
    return buildOTResponse(type, msgId, otdOperModeData(otPushManual));
  }
  if (msgId == 56 || msgId == 57) {
    const uint8_t boilerType = (boilerResp >> 28) & 0x07;
    if (boilerType == 5) data = boilerResp & 0xFFFF;         // WRITE_ACK: the value the boiler took
    else if (boilerType == 7) data = sentReq & 0xFFFF;      // UNKNOWN_DATA_ID: the override value
  }
  return buildOTResponse(type, msgId, data);
}

// TASK-1718: the thermostat READs MsgID 9 (TrOverride, remote override room setpoint) and
// MsgID 100 (remote override function flags) to learn about a TT=/TC= override (OT spec v4.2
// 5.3.9/5.3.10: MsgID 9 value != 0 = override active, 0 = none). Parity with the PIC
// (gateway.asm MessageID9 / MessageID100): an active override answers READ_ACK with the override
// setpoint / the flags (otdOverrideFlagsData); the first MsgID 9 read after a clear answers READ_ACK 0
// once; a boiler Data-Invalid / Unknown-DataID on either id becomes READ_ACK 0; a boiler
// READ_ACK passes through. Any other frame is returned unchanged.
// --- otdRemoteOverrideReply begin
// TASK-1750: the MsgID 100 data of a TT=/TC= override, as the PIC: TT= b'11' (manual and program change,
// SetTempSetPoint gateway.asm 6.8:4089-4092), TC= b'01' (manual only, SetContSetPoint :4084-4088) in the low
// byte; with OH=1 the low byte is copied into the high byte, else the high byte is 0 (MessageID100 :3303-3311).
static uint16_t otdOverrideFlagsData(bool temporary, bool overrideHigh) {
  const uint16_t f = temporary ? 0x0003 : 0x0001;
  return overrideHigh ? (uint16_t)((f << 8) | f) : f;
}
static unsigned long otdRemoteOverrideReply(unsigned long boilerResp, bool overrideActive,
                                            uint16_t f88Value, uint16_t flags, bool &clearPending) {
  const uint8_t msgId = (uint8_t)((boilerResp >> 16) & 0xFF);
  if (msgId != 9 && msgId != 100) return boilerResp;
  const uint8_t type = (uint8_t)((boilerResp >> 28) & 0x07);
  if (type != 4 && type != 6 && type != 7) return boilerResp;   // READ_ACK, DATA_INVALID, UNKNOWN_DATA_ID
  uint16_t data = 0;
  bool own = false;
  if (overrideActive) {
    data = (msgId == 9) ? f88Value : flags;
    own = true;
  } else if (msgId == 9 && clearPending) {
    clearPending = false;
    own = true;
  } else if (type != 4) {
    own = true;
  }
  if (!own) return boilerResp;
  unsigned long reply = (4UL << 28) | ((unsigned long)msgId << 16) | data;
  setOTParityBit(reply);
  return reply;
}
// --- otdRemoteOverrideReply end

// ---------------------------------------------------------------------------
// replyToThermostat: answer a forwarded thermostat frame once the boiler has
// replied (OT spec v4.2 section 4.3.2: the gateway forwards the next slave's
// answer to the master, or creates its own). A gateway request gets no reply.
// An overridden frame gets buildOverriddenReply(); an unchanged frame gets the
// boiler's reply, with the RM= response modifiers applied in gateway mode.
// ---------------------------------------------------------------------------
static void replyToThermostat(OTDirectRequestOrigin origin, unsigned long sentReq,
                              unsigned long boilerResp) {
  if (origin == OT_DIRECT_ORIGIN_GATEWAY) return;
  unsigned long reply = boilerResp;
  bool answersOverrideRead = false;
  if (origin == OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN) {
    reply = buildOverriddenReply(otLastThermostatRequest, sentReq, boilerResp);
  } else if (otCurrentMode == OTD_MODE_GATEWAY) {
    reply = applyResponseModifiers(boilerResp);
    reply = otdSrReply(sentReq, reply);   // TASK-1804 A6: SR= on the boiler's answer, as the PIC (not on an overridden request)
    reply = otdRemoteOverrideReply(reply, otRemoteOverride.mode != OT_OVERRIDE_NONE,
                                   otRemoteOverride.f88Value,
                                   otdOverrideFlagsData(otRemoteOverride.mode == OT_OVERRIDE_TEMPORARY,
                                                        otOverrideHB != 0),
                                   otRemoteOverrideClearPending);
    // TASK-1840: MsgID 20 is answered from the SC= time (sentReq is the thermostat's own frame here)
    reply = otdClockReply(sentReq, reply, otSCLastCommandMs != 0, otSCClockData);
    // TASK-1844: MsgID 6, 125 and an unsupported 56/57 get the PIC's own answer
    reply = otdPicAnswer(sentReq, reply, otdDhwSetF88 ? otdDhwSetF88 : otdUpperBoundF88(48, 80), otdUpperBoundF88(49, 90));
    reply = otdReply99(reply);   // TASK-1906: the push bit while the gateway spoofs a push (ID99ReadAck)
    // ADR-223: the release rule counts thermostat MsgID 16 frames only after this answer.
    if (otRemoteOverride.mode != OT_OVERRIDE_NONE && ((reply >> 16) & 0xFF) == 9
        && ((reply >> 28) & 0x07) == 4) {
      otRemoteOverride.bMsgId9Answered = true;
    }
  } else if (IS_LOOPBACK_MODE()) {
    reply = otdSrReply(sentReq, boilerResp);   // TASK-1804 A6: SR= also in loopback (the PIC ID set, as in gateway mode)
  }
  const bool sentNow = otdSendReply(reply);
  if (!sentNow) {
    OTDDebugTf(PSTR("OTD: reply to thermostat held, slave not ready yet, MsgID=%u\r\n"),
               (unsigned)((reply >> 16) & 0xFF));
  }
  // A reply that differs from the boiler's frame is the gateway's own answer,
  // logged as A so the parser keeps the boiler's B as the canonical value (ADR-096/103).
  // A held reply is logged when it leaves (otdReplyService); a dropped one never is.
  if (reply != boilerResp) {
    OTDDebugTf(PSTR("OTD: reply MsgID=%u boiler=0x%04X thermostat=0x%04X\r\n"),
               (unsigned)((reply >> 16) & 0xFF), (unsigned)(boilerResp & 0xFFFF),
               (unsigned)(reply & 0xFFFF));
    if (sentNow) bridgeFrameToParser('A', reply);
    else otdReplyLogA = true;
  }
}

// ---------------------------------------------------------------------------
// bridgeSentRequest: log a request as it goes to the boiler. An overridden
// thermostat frame logs as T (what the thermostat sent) followed by R (what
// the boiler gets), the pair the parser reads as a gateway substitution (ADR-096).
// ---------------------------------------------------------------------------
static void bridgeSentRequest(unsigned long request, OTDirectRequestOrigin origin) {
  if (origin == OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN) bridgeFrameToParser('T', otLastThermostatRequest);
  bridgeFrameToParser((origin == OT_DIRECT_ORIGIN_THERMOSTAT) ? 'T' : 'R', request);
}

// ---------------------------------------------------------------------------
// otBoilerCacheStore: keep a boiler reply for the master-mode slave handler and
// the other cache readers. The cache holds the OT spec's data-ids 0-127. A reply
// for an OEM data-id 128-255 is not stored: masking it with 0x7F would put it
// in another id's slot (MsgID 131 would land on MsgID 3). An UNKNOWN-DATA-ID
// reply carries no value, only "not supported", so it clears the id's slot
// instead of filling it with the reply's data bytes (a reader would take those
// as an outside temperature of 0.0 C).
// ---------------------------------------------------------------------------
static void otBoilerCacheStore(unsigned long response) {
  const uint8_t id = (response >> 16) & 0xFF;
  if (id >= sizeof(otBoilerCacheValid)) return;
  if (OpenTherm::getMessageType(response) == OpenThermMessageType::UNKNOWN_DATA_ID) {
    otBoilerCacheValid[id] = false;
    return;
  }
  // TASK-1925: a DATA-INVALID reply carries no value (spec v4.2 4.3): the slot keeps its previous value, the rule
  // handleMasterResponse already applies to a real boiler's DATA-INVALID (it never calls this for one).
  if (OpenTherm::getMessageType(response) == OpenThermMessageType::DATA_INVALID) return;
  otBoilerCache[id] = response & 0xFFFF;
  otBoilerCacheValid[id] = true;
}

// ---------------------------------------------------------------------------
// sendMasterRequestAsync — initiate an async OT request (non-blocking)
// ---------------------------------------------------------------------------
static bool sendMasterRequestAsync(unsigned long request, OTDirectRequestOrigin origin) {
  // Loopback mode: simulate response immediately, no bus activity
  if (IS_LOOPBACK_MODE()) {
    bridgeSentRequest(request, origin);
    unsigned long response = simulateLoopbackResponse(request);
    bridgeFrameToParser('B', response);
    state.otBus.bOnline = true;
    otLastAnySendMs = millis();   // TASK-3774: the same pace as with a boiler; without it a frame goes out at every call of the scheduler

    // Cache response for master mode slave handler (reuses same cache)
    otBoilerCacheStore(response);
    otdNoteMsgId3Source(response, false);   // TASK-1856: synthetic, never boiler presence

    // A forwarded thermostat frame is answered by the same rule as a real boiler reply
    replyToThermostat(origin, request, response);
    return true;  // "completed" instantly
  }

  // TASK-795 §4.1 paths (b)+(c): block the real boiler-side master TX when SAT
  // boiler sim (or legacy OTGW sim) is active. This single emitter is shared by
  // the gateway-origin path (sendMasterRequestAsync callers ~1357/1409) and the
  // thermostat pass-through/translation path (~1897/1937), so one gate covers
  // both — no separate path-(c) emitter exists. Loopback mode already returned
  // above (its synthetic responses never reach the bus). The shared helper also
  // captures the would-be frame for the §4.3 trace.
  {
    char otCmd[24];
    const uint8_t  mid = (uint8_t)((request >> 16) & 0xFF);
    const uint16_t val = (uint16_t)(request & 0xFFFF);
    snprintf_P(otCmd, sizeof(otCmd), PSTR("MID=%u VAL=%u"), mid, val);
    if (satSimulationBlocksBusTx(otCmd, F("otdirect-tx"))) { otLastAnySendMs = millis(); return false; }   // TASK-3774: held back, try again after the normal gap
  }

  if (!otMaster.isReady()) return false;  // bus busy — try again later
  otLastSentRequest = request;
  otLastRequestOrigin = origin;
#if defined(_VERSION_PRERELEASE)
  // TASK-3522: relay latency = thermostat stop bit to the first edge of the boiler frame, taken in the TX interrupt.
  if (origin == OT_DIRECT_ORIGIN_THERMOSTAT || origin == OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN) {
    otdTimingRelayFromUs = otdTimingAcceptedUs;
    otdTimingRelayPending = true;
  } else {
    otdTimingRelayPending = false;
  }
  const uint32_t otdSentUs = (uint32_t)esp_timer_get_time();
#endif
#if defined(OTGW_HOLD_TRACE)
  const uint32_t holdEndUs = OTDHoldAccess::stampUs(otMaster), holdDone = otMaster.rmtTxFramesDone();   // end of the last frame
  const uint32_t holdBeforeUs = otHoldSending();
#endif
  otMasterRequestActive = otMaster.sendRequestAsync(request);
#if defined(OTGW_HOLD_TRACE)
  if (otMasterRequestActive) otdHoldSent(holdEndUs, holdBeforeUs, holdDone);   // before the count below: a new window clears that too
#endif
#if defined(_VERSION_PRERELEASE)
  if (!otMasterRequestActive) otdTimingRelayPending = false;   // nothing was sent: the stamp must not reach a later frame
  else otdTimingNoteRmtFrame(otdSentUs);
#endif
  if (otMasterRequestActive) {
    if (origin == OT_DIRECT_ORIGIN_GATEWAY) otdNoteOwnFrame(millis());   // TASK-3339
    bridgeSentRequest(request, origin);
    otLastAnySendMs = millis();  // MI= gap tracking: covers thermostat-forward and gateway paths
  }
  return otMasterRequestActive;
}

// TASK-1801: the PIC never blacklists the Data-IDs it needs: MandatoryID (gateway.asm 6.8:3409-3416) unmarks
// 0 (readstatus :2720), 1 (MessageID1 :2806), 14 (MessageID14 :2967) and 3, 17, 25 (MandatoryWord :2544, :2558,
// :2566, :3651) on every request, "so even (accidental) manual action cannot blacklist the DataID". (27 only when
// an external sensor is used as an alternative, :3071-3075; OT-Direct has no such sensor.)
// otdNoteBoilerAnswer() is the 3-strike rule of handleMasterResponse(): an Unknown-DataID answer counts a strike
// for a non-mandatory ID and disables its schedule entry at 3; any other answer clears the strikes and enables an
// entry the strikes disabled again (a relayed success shows the boiler knows the ID).
// TASK-1804 Bug 5: the PIC's BoilerFault rule (statusreturn, gateway.asm 6.6 :2745-2758) on a valid MsgID 0 answer:
// slave status LB & 0x41 (fault bit 0 or diagnostic bit 6) clear forgets the fault; set, and not seen before, is a
// new fault: true once, so the caller reads MsgID 5.
// --- otdFaultEdge begin
static bool otdBoilerFault = false;
static bool otdFaultEdge(uint8_t slaveStatus) {
  if ((slaveStatus & 0x41) == 0) { otdBoilerFault = false; return false; }
  if (otdBoilerFault) return false;
  otdBoilerFault = true;
  return true;
}
// --- otdFaultEdge end
// --- otdUnknownStrike begin
static inline bool otdPicMandatoryId(uint8_t id) {
  return id == 0 || id == 1 || id == 3 || id == 14 || id == 17 || id == 25;
}

// ADR-422: Unknown-DataID answers in a row to MsgID 25, at most 3. The 3-strike counters leave 25 out (otdPicMandatoryId()); this count only
// stops the gateway's own read in a thermostat slot (otdRetWanted()).
static uint8_t otdFlowUnknownRow = 0;

static void otdNoteBoilerAnswer(uint8_t id, bool unknownDataId) {
  if (id == 25) otdFlowUnknownRow = !unknownDataId ? 0 : (otdFlowUnknownRow < 3 ? otdFlowUnknownRow + 1 : 3);
  if (otdPicMandatoryId(id)) return;
  if (unknownDataId) {
    incUnknownCount(id);
    if (getUnknownCount(id) < 3) return;
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
      if (otSchedule[i].msgId == id && !otSchedule[i].disabled) {
        otSchedule[i].disabled = true;
        OTDDebugTf(PSTR("OTD: MsgID %u disabled (3x UNKNOWN_DATA_ID)\r\n"), id);
        break;
      }
    }
  } else {
    // Only an entry the strikes disabled comes back (counter at 3); DA= and UI= disable on purpose and stay.
    const bool struck = getUnknownCount(id) >= 3;
    clearUnknownCount(id);
    if (!struck || isUnknownId(id)) return;
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
      if (otSchedule[i].msgId == id && otSchedule[i].disabled) {
        otSchedule[i].disabled = false;
        OTDDebugTf(PSTR("OTD: MsgID %u enabled again (boiler answered it)\r\n"), id);
      }
    }
  }
}
// --- otdUnknownStrike end

// TASK-1847: PM= reads the whole table or string, as the PIC (gateway.asm 6.8, repo 770aa45). SetPrioMessage
// (:5026-5038) takes a Data-ID of 0-255 and starts at index 0. The answer to a size ID (TSPBufferSize :3363-3378:
// 10, 12, 88, 90, 105, 107) that is valid (type bit 5 clear) with a count above 0 starts reads of ID + 1 with the
// index in the high byte; each answer to such an entry ID (TSPReadEntry :3389-3397) moves the index on while it is
// below the count; a string ID (StringCharacter :3399-3407: 93, 94, 95) takes its count from the high byte of each
// answer. Requests go out with data <index>:0 (SendPriorityMsg :3464-3470). tests/tsp-1.stc and str-1.stc show it.
// otdPmOnAnswer() returns the next request, or 0 when the chain ends.
// --- otdPmChain begin
static uint8_t otdPmId = 0, otdPmCount = 0, otdPmIndex = 0;
static bool otdPmActive = false;

static inline bool otdPmSizeId(uint8_t id)   { return id == 10 || id == 12 || id == 88 || id == 90 || id == 105 || id == 107; }
static inline bool otdPmEntryId(uint8_t id)  { return id == 11 || id == 13 || id == 89 || id == 91 || id == 106 || id == 108; }
static inline bool otdPmStringId(uint8_t id) { return id == 93 || id == 94 || id == 95; }

static uint32_t otdPmRequest(uint8_t id, uint8_t index) {
  return OpenTherm::buildRequest(OpenThermMessageType::READ_DATA, static_cast<OpenThermMessageID>(id), (uint16_t)(index << 8));
}

static void otdPmStart(uint8_t id) {
  otdPmId = id; otdPmCount = 0; otdPmIndex = 0; otdPmActive = true;
}

static uint32_t otdPmOnAnswer(uint8_t id, uint8_t type, uint16_t data) {
  if (!otdPmActive || id != otdPmId) return 0;
  const uint8_t hb = (uint8_t)(data >> 8);
  if (otdPmSizeId(id)) {
    if ((type & 0x02) || hb == 0) { otdPmActive = false; return 0; }   // Data-Invalid / Unknown, or no entries
    otdPmCount = hb; otdPmId = (uint8_t)(id + 1); otdPmIndex = 0;
    return otdPmRequest(otdPmId, 0);
  }
  if (otdPmEntryId(id) || otdPmStringId(id)) {
    otdPmIndex++;
    const uint8_t count = otdPmStringId(id) ? hb : otdPmCount;
    if (otdPmIndex < count) return otdPmRequest(id, otdPmIndex);
  }
  otdPmActive = false;
  return 0;
}
// --- otdPmChain end

// ---------------------------------------------------------------------------
// handleMasterResponse — process a completed async master request
// ---------------------------------------------------------------------------
static void otdRetNoteReply(OTDirectRequestOrigin origin, unsigned long request, unsigned long response,
                            uint32_t now);   // TASK-1759, otdRetSlot block below
static void otdZapInvalid(uint8_t msgId);   // TASK-1804 A2, defined after otdPersistFloat()


static void handleMasterResponse() {
  unsigned long response = otMaster.getLastResponse();
  OpenThermResponseStatus status = otMaster.getLastResponseStatus();

  // The library reports a boiler DATA-INVALID as INVALID, the status it also
  // gives a corrupt or partial frame (OpenTherm.cpp:444, :450-453). Even parity,
  // the DATA-INVALID type and the Data-ID of our request mark the genuine reply,
  // which is a legal slave answer (OT spec v4.2 sections 4.4.1 and 4.4.2).
  const bool boilerDataInvalid =
      status == OpenThermResponseStatus::INVALID &&
      !OpenTherm::parity(response) &&
      OpenTherm::getMessageType(response) == OpenThermMessageType::DATA_INVALID &&
      ((response >> 16) & 0xFF) == ((otLastSentRequest >> 16) & 0xFF);

  if (status == OpenThermResponseStatus::SUCCESS) {
    bridgeFrameToParser('B', response);
    if (!state.otBus.bOnline) {
      // Transition: was offline, now online
      OTDDebugTln(F("OTD: boiler responded — OT bus back online"));
      sendWebSocketJSON("{\"type\":\"status\",\"msg\":\"OTDirect: connected\"}");
    }
    state.otBus.bOnline = true;

    // Cache boiler response data for master mode slave responses
    otBoilerCacheStore(response);
    otdNoteMsgId3Source(response, true);    // TASK-1856: a real boiler answered
    otdRetNoteReply(otLastRequestOrigin, otLastSentRequest, response, millis());   // TASK-1759

    // TASK-795 §4.2: a real boiler answered on the OT-direct bus. If SAT
    // simulation is active, trip the edge hook (deferred auto-disable). Not in
    // loopback — loopback responses are synthesised in sendMasterRequestAsync
    // and never reach handleMasterResponse.
    satNotifyBoilerFrameSeen();

    // TASK-184: update flame ratio state from MsgID 0 slave status byte
    // Flame bit = bit 3 of slave status LB (bit 3 of response byte 0)
    if (((response >> 16) & 0xFF) == 0 && otBoilerCacheValid[0]) {
      bool flameOn = (otBoilerCache[0] & 0x08) != 0;  // bit 3 of LB = flame active
      flameRatioSet(flameOn);
    }
    // TASK-1804 Bug 5: a new fault or diagnostic indication reads the fault code (MsgID 5) at the first opportunity,
    // as the PIC's statusreturn -> SetPriorityMsg(MSG_FAULTCODE); the command ring is that opportunity here
    if (((response >> 16) & 0xFF) == 0 && otdFaultEdge((uint8_t)(response & 0xFF))) {
      const unsigned long read5 = OpenTherm::buildRequest(OpenThermMessageType::READ_DATA,
                                                          static_cast<OpenThermMessageID>(5), 0);
      if (!otCmdEnqueue(read5)) { OTDDebugTln(F("OTD: queue full, fault-code read dropped")); }
    }

    // 3-strike auto-blacklist (otdNoteBoilerAnswer): 3 Unknown-DataID answers disable a schedule entry, any
    // other answer enables it again; the PIC's mandatory IDs 0, 1, 3, 14, 17, 25 never count (TASK-1801).
    OpenThermMessageType respType = OpenTherm::getMessageType(response);
    uint8_t respMsgId = (response >> 16) & 0xFF;
    otdNoteBoilerAnswer(respMsgId, respType == OpenThermMessageType::UNKNOWN_DATA_ID);
    if (respType == OpenThermMessageType::UNKNOWN_DATA_ID && respMsgId != 56) otdZapInvalid(respMsgId);   // TASK-1804 A2; 56: only Data-Invalid

    // TASK-1845: the DHW push follows the boiler's answers, as the PIC (MessageID99, statusreturn).
    if (respMsgId == 99) otdPushOnBoiler99((uint8_t)respType, (uint16_t)(response & 0xFFFF));
    if (respMsgId == 0 && respType == OpenThermMessageType::READ_ACK) otdPushOnBoilerStatus((uint8_t)(response & 0xFF));

    // Log per-frame: MsgID, data value, override applied
    {
      uint8_t logMsgId = (response >> 16) & 0xFF;
      uint16_t logData = response & 0xFFFF;
      OTDDebugTf(PSTR("OTD: resp MsgID=%u data=0x%04X origin=%u\r\n"),
                 logMsgId, logData, (uint8_t)otLastRequestOrigin);
    }
  } else if (boilerDataInvalid) {
    // Logged like any boiler reply. Not cached: its data is not a boiler value.
    bridgeFrameToParser('B', response);
    // TASK-1804 E6: a Data-Invalid answer shows the boiler knows the ID. The PIC counts only Unknown-DataID answers and
    // resets the count on any other (HandleResponse / MsgSupported, gateway.asm 6.8 :2440-2455), so Unknown, Unknown,
    // Data-Invalid, Unknown does not blacklist the ID there either.
    otdNoteBoilerAnswer((response >> 16) & 0xFF, false);
    otdZapInvalid((uint8_t)((response >> 16) & 0xFF));   // TASK-1804 A2
    // TASK-1907: the PIC handles a Data-Invalid answer to MsgID 99 as Unknown-DataID (MessageID99: the Data-Invalid
    // entry is a nop that falls into ID99Unknown, gateway.asm:3227-3230), so a pending HW=P push is spoofed.
    if (((response >> 16) & 0xFF) == 99) otdPushOnBoiler99(6 /* DATA_INVALID */, (uint16_t)(response & 0xFFFF));
  } else {
    // Only mark offline on status request (MsgID 0) failures
    uint8_t msgId = (otLastSentRequest >> 16) & 0xFF;
    if (msgId == 0) {
      if (state.otBus.bOnline) {
        // Transition: was online, now offline
        sendWebSocketJSON("{\"type\":\"status\",\"msg\":\"OTDirect: disconnected\"}");
        OTDDebugTln(F("OTD: boiler no response — OT bus offline"));
      }
      state.otBus.bOnline = false;
    }
  }

  // TASK-1847: a PM= read of a TSP / fault-history size, entry or string goes on with the next entry (otdPmChain),
  // from the answers to the gateway's own requests only (the PIC's AlternativeUsed test).
  if ((status == OpenThermResponseStatus::SUCCESS || boilerDataInvalid) && otLastRequestOrigin == OT_DIRECT_ORIGIN_GATEWAY) {
    const uint32_t next = otdPmOnAnswer((uint8_t)((response >> 16) & 0xFF), (uint8_t)OpenTherm::getMessageType(response),
                                        (uint16_t)(response & 0xFFFF));
    if (next && !otCmdEnqueue(next)) OTDDebugTf(PSTR("OTD: queue full, PM chain stops at %08lX\r\n"), (unsigned long)next);
  }

  if (otLastRequestOrigin == OT_DIRECT_ORIGIN_GATEWAY) {
    otdRemoteRequestDone(otLastSentRequest, status == OpenThermResponseStatus::SUCCESS || boilerDataInvalid, response);   // TASK-3878
  }

  // A forwarded thermostat frame gets its one reply now. A timeout or a corrupt
  // reply gets none: the thermostat notes the incomplete conversation and
  // retries (OT spec v4.2 section 4.5), as it does behind a PIC gateway.
  // TASK-1812 (ADR-241): in master mode a relayed write answers only its own thermostat request (no newer frame
  // arrived, so a late answer can never reach a later request) and only within OTD_REPLY_DEADLINE_MS of the relay's
  // send; as a gateway the wait has no spec maximum (v4.2 :1097-1098). Otherwise the thermostat retries (4.5).
  bool relayCurrent = true;
  if (IS_MASTER_MODE() && otLastRequestOrigin != OT_DIRECT_ORIGIN_GATEWAY) {
    relayCurrent = otdRelaySeq == otdSlaveFrameSeq &&
                   (uint32_t)(millis() - otdRelaySentMs) < OTD_REPLY_DEADLINE_MS;
    if (!relayCurrent) OTDDebugTln(F("OTD: relayed write answered too late or superseded, no reply to the thermostat"));
  }
  if ((status == OpenThermResponseStatus::SUCCESS || boilerDataInvalid) && relayCurrent) {
    replyToThermostat(otLastRequestOrigin, otLastSentRequest, response);
    if (IS_MASTER_MODE() && otLastRequestOrigin != OT_DIRECT_ORIGIN_GATEWAY && otdReplyPending) {
      otdReplySinceMs = otdRelaySentMs;   // a held answer keeps the relay's deadline
    }
  }

  // TASK-1954: a received frame (an answer or an invalid one) ends the conversation now; the MWT counts from here.
  // A timeout does not: the bus has been quiet since our own frame (about 1 s), and an extra 100 ms would push the
  // next status request past the spec's 1.15 s master interval (v4.2 :1101) while the boiler is offline.
  if (status != OpenThermResponseStatus::TIMEOUT) otdLastConvEndMs = millis();
  otMasterRequestActive = false;
  otLastRequestOrigin = OT_DIRECT_ORIGIN_GATEWAY;
#if defined(OTGW_HOLD_TRACE)
  if (status != OpenThermResponseStatus::TIMEOUT) otHoldAnswer(OTDHoldAccess::answerUs(otMaster));   // TASK-3920, bench build only
#endif
}

// ---------------------------------------------------------------------------
// TASK-1812 (ADR-241): whether master mode relays this thermostat frame to the boiler. A WRITE_DATA of any ID
// except 1, 16 and 24 (they keep the local write-cache path, TASK-1150, TASK-1811) goes to the boiler; while SAT
// owns the setpoint, MsgID 8 and 14 (C2=, MM=, refused from outside by satBlocksExternalCommand) keep the local
// echo too. Nothing is relayed while the boiler is offline (TASK-1807). Reads stay cache-answered (ADR-066).
// --- otdMasterRelaysWrite begin
static bool otdMasterRelaysWrite(unsigned long frame) {
  if (((frame >> 28) & 0x07) != 1 /* WRITE_DATA */ || !state.otBus.bOnline) return false;
  const uint8_t id = (frame >> 16) & 0xFF;
  if (id == 1 || id == 16 || id == 24) return false;
  if ((id == 8 || id == 14) && satOwnsControlSetpoint()) return false;
  return true;
}
// --- otdMasterRelaysWrite end

// The data of a read of the gateway's own. Only MsgID 70 carries any: the master status in the high byte (spec v4.2 6.4).
// --- otdReadRequest begin
static uint16_t otdReadRequestData(uint8_t msgId) {
  if (msgId != 70) return 0;
  uint8_t hb = 0;
  if (settings.otd.bVentEnable)     hb |= 0x01;
  if (settings.otd.bOpenBypass)     hb |= 0x02;
  if (settings.otd.bAutoBypass)     hb |= 0x04;
  if (settings.otd.bFreeVentEnable) hb |= 0x08;
  return (uint16_t)(hb << 8);
}
// A setting changed since the last own read of MsgID 70. It then takes the next turn, because the interval can be 10 minutes.
static bool otdReadChanged(uint8_t idx) {
  const OTScheduleEntry &e = otSchedule[idx];
  return e.msgId == 70 && !e.isWrite && e.cachedValue != otdReadRequestData(70);
}
// --- otdReadRequest end

// ---------------------------------------------------------------------------
// scheduleMasterRequest — pick next scheduled message and send async
// ---------------------------------------------------------------------------
static void scheduleMasterRequest() {
  // Don't schedule if master is already busy (collision avoidance)
  if (otMasterRequestActive) return;
  // TASK-1812: a thermostat write waiting for the master port goes first, before the ring and the schedule
  if (IS_MASTER_MODE() && otSlaveFramePending && otdMasterRelaysWrite(otSlaveFrame)) return;

  // TASK-1707: with a thermostat in gateway mode the queue and the schedule go out only in
  // alternative slots (otdAltSlotTaken), never between the thermostat's frames.
  if (!otdOwnFramesAllowed(otCurrentMode == OTD_MODE_GATEWAY, state.otd.bThermostatConnected)) return;

  uint32_t now = millis();

  // MI= global minimum inter-message gap
  uint32_t gap = settings.otd.iMsgInterval < OT_FRAME_GAP_MS ? settings.otd.iMsgInterval : OT_FRAME_GAP_MS;
  if (gap > OT_FLOOD_GAP_MS && satNoReturnFloodActive()) gap = OT_FLOOD_GAP_MS;
  if ((now - otLastAnySendMs) < gap) return;
  // TASK-1954: and the MWT, 100 ms from the end of the previous conversation (spec v4.2 :1100)
  if ((now - otdLastConvEndMs) < OTD_MWT_MS) return;

  // When the bus is offline: only probe MsgID 0, no point cycling through the full schedule if nobody is home.
  // TASK-1802: at its normal interval, so the boiler sees a frame within the spec's 1.15 s (OT spec v4.2 :1101) after
  // a failed one, as on the PIC, which retries at the next 1 s tick (gateway.asm 6.6 :1490-1498). A 5 s retry left a
  // boiler 5-6 s without a frame, and the spec lets it treat 5 s without a valid frame as a short circuit (:1006-1016).
  bool busOffline = !state.otBus.bOnline;

  // TASK-3773: after a time without turns every value is far past its interval, and by age alone the 60 s group would keep MsgID 0 and 25 waiting
  // until it had all gone out. All entries then start level: due, and no more than that. Two signs of such a time: the boiler has been away for
  // 10 s, or the scheduler itself sent nothing for 10 s (monitor mode, a thermostat, a SAT simulation that holds the frames back). The age of an entry is no sign, also not that of MsgID 0: with
  // more to send than the gap allows it can pass 10 s, and levelling at every turn would then keep the end of the table waiting for good.
  // (A thermostat that leaves is handled in otdForgetThermostatWrites(): the values it read itself are young. An entry with lastSentMs 0 was
  // never asked, after a boot or a reset; it keeps that mark, and below it is due from the start of this first round on.)
  static constexpr uint32_t AWAY_MS = 10000;
  uint32_t youngest = UINT32_MAX;
  static uint32_t lastTurnMs = 0;
  bool away = lastTurnMs == 0 || (now - lastTurnMs) > AWAY_MS;
  bool firstRound = false, learning = false;   // learning: some IDs have not had their answer, or not yet three times Unknown-DataID
  static uint32_t roundStartMs = 0;            // when the entries that were never asked became due; 0 = there are none
  bool anyNew = false;
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    const OTScheduleEntry &e = otSchedule[i];
    if (e.disabled) continue;
    if (e.lastSentMs == 0 && (!e.isWrite || e.valueSet)) anyNew = true;
    if (e.isWrite) continue;
    const uint32_t age = now - e.lastSentMs;
    if (e.msgId == 0) { if (e.lastSentMs == 0) away = true; continue; }   // a boot or a reset: the first round starts now, also halfway another one
    if (age < youngest) youngest = age;
    // An ID can count as unknown before its first turn here (the read of MsgID 5 at a fault goes through the queue). It waits for the end of the
    // round like the others, so it must not keep that round open.
    const uint8_t strikes = getUnknownCount(e.msgId);
    if (e.lastSentMs == 0 && strikes == 0) firstRound = learning = true;
    else if (strikes > 0 && strikes < 3) learning = true;
  }
  // The unknown IDs waited for the end of the first round. That wait gives them no priority: they are just due now, or ten of them would go
  // out in a row before the next status.
  static bool wasFirstRound = false;
  if (wasFirstRound && !firstRound) {
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
      OTScheduleEntry &e = otSchedule[i];
      if (!e.isWrite && e.msgId != 0 && getUnknownCount(e.msgId) > 0 && (e.lastSentMs == 0 || (now - e.lastSentMs) > e.intervalMs())) e.lastSentMs = now - e.intervalMs();
    }
  }
  wasFirstRound = firstRound;
  if (!anyNew) roundStartMs = 0;
  else if (roundStartMs == 0) roundStartMs = now ? now : 1;
  if (away || (busOffline && youngest > AWAY_MS)) {
    if (anyNew) roundStartMs = now ? now : 1;
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
      if (otSchedule[i].lastSentMs != 0 && (now - otSchedule[i].lastSentMs) > otSchedule[i].intervalMs()) otSchedule[i].lastSentMs = now - otSchedule[i].intervalMs();
    }
  }

  // TASK-3773: fair turns. Of the entries that are due, the one furthest past its interval goes out (largest age / interval), MsgID 0
  // included, as otdAltScheduleIndex() does for a free slot in gateway mode. A short interval ages faster, so MsgID 0 (TASK-1804) and MsgID 25
  // (TASK-1981) still pass the slow group. Before this MsgID 0 went first whenever it was due: from MI=800 up that was at every turn, and nothing
  // else in the table was sent. When there is more to send than the gap allows, every interval stretches by about the same factor.
  // After a boot (TASK-3774) an entry that was never asked is due at once, and its age counts from there: with a fixed place behind every
  // overdue value it would never get a turn on a boiler that answers every ID. An ID that answered Unknown-DataID is not asked again in
  // that first round; after it, it is due again after 30 s and counts as just due (age / interval 1) until its own interval has passed.
  const unsigned long status = buildStatusRequest();
  OTScheduleEntry *entry = nullptr;
  uint32_t entryAge = 0, entryInterval = 1;
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    OTScheduleEntry &e = otSchedule[i];
    if (e.disabled) continue;                       // boiler doesn't support this MsgID
    if (busOffline && e.msgId != 0) continue;       // the online/offline probe only
    if (e.isWrite && !e.valueSet) continue;         // write entries only go out when a command has set a value

    // TASK-583: promote MsgID 70 (V/H status) and 71 (V/H setpoint) to fast-poll
    // when the slave configuration (MsgID 3 HB bits 6-7 == 0b11) indicates a
    // ventilation/HRV application.  MsgIDs 72-76 remain in the slow-poll tier.
    const uint32_t interval = ((e.msgId == 70 || e.msgId == 71) && otIsVentSlave()) ? OT_VENT_FAST_INTERVAL_MS
                              : (e.msgId == 0 && learning) ? OT_STATUS_FIRST_MS : e.intervalMs();
    const bool unknown = !e.isWrite && e.msgId != 0 && getUnknownCount(e.msgId) > 0;
    if (unknown && firstRound) continue;
    uint32_t age = e.lastSentMs == 0 ? interval + (now - roundStartMs) : now - e.lastSentMs;
    // A changed master status bit (heating, hot water, cooling) takes the next turn of the table
    if (e.msgId == 0 && e.lastSentMs != 0 && e.cachedValue != (uint16_t)(status & 0xFFFF)) { entry = &e; break; }
    // The longest wait of the status is 3 s: from then on it takes the next turn of the table. That is at most one turn in three.
    if (e.msgId == 0 && e.lastSentMs != 0 && age >= OT_STATUS_FIRST_MS) { entry = &e; break; }
    if (otdReadChanged(i)) { entry = &e; break; }
    if (age < interval) {
      if (!unknown || age < OT_UNKNOWN_RETRY_MS) continue;
      age = interval;
    }
    if (!entry || (uint64_t)age * entryInterval > (uint64_t)entryAge * interval) {
      entry = &e; entryAge = age; entryInterval = interval;
    }
  }

  // Commands and table take turns when both have work: SAT's start-up flood fills the queue every second, and with the queue always first
  // the status would not go out. A command alone never waits. Peek first: only dequeue after successful async send (Codex P1 fix).
  otCmdApplyPendingFlush();
  otCmdSkipTombstones();   // TASK-1992
  static bool tableTurn = false;   // a queued command went out last
  if (!otCmdQueueEmpty() && !(tableTurn && entry)) {
    uint32_t cmdFrame = otCmdQueue[otCmdTail];
    if (sendMasterRequestAsync(cmdFrame, OT_DIRECT_ORIGIN_GATEWAY)) {
      otdNoteCmdSent(cmdFrame, now);   // TASK-1855: the schedule refresh waits its interval
      otCmdTail = (otCmdTail + 1) % OT_CMD_QUEUE_SIZE;  // consume on success
      otCmdApplyPendingFlush();  // a reset during the send flushes now; a stale snapshot is rejected
      tableTurn = true;
      lastTurnMs = now ? now : 1;
    }
    return;
  }

  // Nothing due: MsgID 0 fills the turn when the last frame is a second old, so the boiler always has a frame within the 1.15 s of the spec,
  // also while it does not answer.
  if (!entry && (now - otLastAnySendMs) >= OT_FRAME_GAP_MS) {
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE && !entry; i++) if (otSchedule[i].msgId == 0 && !otSchedule[i].disabled) entry = &otSchedule[i];
  }
  if (!entry) return;

  unsigned long request;
  if (entry->msgId == 0) {
    request = status;
  } else {
    // Periodic write: WRITE_DATA with the cached value
    request = OpenTherm::buildRequest(
      entry->isWrite ? OpenThermMessageType::WRITE_DATA : OpenThermMessageType::READ_DATA,
      static_cast<OpenThermMessageID>(entry->msgId),
      entry->isWrite ? entry->cachedValue : otdReadRequestData(entry->msgId)
    );
  }
  if (sendMasterRequestAsync(request, OT_DIRECT_ORIGIN_GATEWAY)) {   // a refused send keeps its turn
    entry->lastSentMs = now;
    if (!entry->isWrite) entry->cachedValue = (uint16_t)(request & 0xFFFF);
    tableTurn = false;
    lastTurnMs = now ? now : 1;
  }
}

// ---------------------------------------------------------------------------
// TASK-1707: alternative slots in gateway mode, as on the PIC. With a thermostat
// on the bus the PIC sends the boiler one frame per thermostat frame. When the
// thermostat asks a Data-ID the boiler does not support (three consecutive
// Unknown-DataID answers, HandleResponse gateway.asm:2437-2449; UI= marks the same
// map) the PIC sends a request of its own in that slot (CreateRequest/SendAltRequest
// :2396-2414, Alternative :3390-3461) and answers the thermostat Unknown-DataID
// (SendAltResponse :2464-2473, CreateMessage :3464-3471). Here the thermostat gets
// that answer at once and the gateway's request goes to the boiler in the same slot. Data-IDs 128-255 are never marked
// unsupported (UnknownMask :3491-3498; getUnknownCount() covers 0-127).
// ---------------------------------------------------------------------------
// --- otdAltSlot begin
static bool otdResponseOverrideActive(uint8_t msgId) {
  for (uint8_t i = 0; i < OT_RESPONSE_OVERRIDE_MAX; i++) {
    if (otResponseOverrides[i].active && otResponseOverrides[i].msgId == msgId) return true;
  }
  return false;
}

// A thermostat Data-ID whose slot the gateway may use: one the UI= table marks
// unknown, or one the boiler answered Unknown-DataID three times in a row, also when SR=
// holds a value for it (TASK-1804 A6: the PIC blacklists an SR ID like any other, UnknownMask,
// gateway.asm 6.6 :2397-2399, and still answers SR through SendAltResponse; otdAltSlotTaken does the same).
// MsgID 0 is never counted (handleMasterResponse).
// MsgID 9 and 100 are no slot (otdRemoteOverrideHoldsSlot): the thermostat gets READ_ACK
// from replyToThermostat() (otdRemoteOverrideReply, TASK-1718), not Unknown-DataID.
static bool otdRemoteOverrideHoldsSlot(uint8_t msgId);
static bool otdIsAltSlot(uint8_t msgId) {
  if (otdRemoteOverrideHoldsSlot(msgId)) return false;
  if (otdPicMandatoryId(msgId)) return false;   // TASK-1801: MandatoryID, also against a UI= mark
  if (isUnknownId(msgId)) return true;
  return getUnknownCount(msgId) >= 3;
}

// The schedule entry for an alternative slot: of the entries that may go out, the
// one furthest past its interval (largest age / interval), so a slot is used while
// any entry qualifies. MsgID 0 stays out: the boiler's status request is the
// thermostat's. Returns its index, OT_SCHEDULE_SIZE when no entry qualifies.
// Schedule write entries whose Data-ID the thermostat writes itself (TSet 1, 16, 24 ...).
// Such an entry never goes out in a slot: the thermostat's own write reaches the boiler,
// with an override applied in applyOverrides(), so a slot write would be a second master
// writing the same value (the TASK-1701 defect for MsgID 1). Flag thermostatWrites, cleared when the thermostat drops.

static uint8_t otdAltScheduleIndex(uint32_t now) {
  uint8_t best = OT_SCHEDULE_SIZE;
  uint64_t bestAge = 0, bestInterval = 1;
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    const OTScheduleEntry &e = otSchedule[i];
    if (e.msgId == 0 || e.disabled || e.thermostatWrites || (e.isWrite && !e.valueSet)) continue;
    if (otdReadChanged(i)) return i;
    uint32_t interval = e.intervalMs();
    if ((e.msgId == 70 || e.msgId == 71) && otIsVentSlave()) interval = OT_VENT_FAST_INTERVAL_MS;
    // TASK-3774: an entry that was never asked counts as due, or the 600 s group would wait half an hour for its first slot
    const uint64_t age = (uint64_t)(uint32_t)(now - e.lastSentMs) + (e.lastSentMs == 0 ? interval : 0);
    if (best == OT_SCHEDULE_SIZE || age * bestInterval > bestAge * interval) {
      best = i; bestAge = age; bestInterval = interval;
    }
  }
  return best;
}

// Uses the slot of a pending thermostat frame for the gateway's own request: the
// oldest queued command first, as scheduleMasterRequest() sends them, then the
// schedule. The thermostat gets Unknown-DataID; a sent command leaves the queue and
// a sent schedule entry restarts its timer, a refused send leaves both for the next
// slot. Returns false, with nothing answered or sent, when the frame is no slot,
// nothing waits or the master bus is not ready: the caller then handles the frame
// as before.
static void otdNoteThermostatFrame(unsigned long frame, uint32_t now);
static bool otdAltSlotTaken(unsigned long thermostatFrame) {
  if (otCurrentMode != OTD_MODE_GATEWAY) return false;
  if (!otdIsAltSlot((uint8_t)((thermostatFrame >> 16) & 0xFF))) return false;
  if (!otMaster.isReady()) return false;
  const uint32_t now = millis();
  otdNoteThermostatFrame(thermostatFrame, now);
  uint8_t idx = OT_SCHEDULE_SIZE;   // OT_SCHEDULE_SIZE: the queued command
  unsigned long request;
  otCmdApplyPendingFlush();
  otCmdSkipTombstones();   // TASK-1992
  if (!otCmdQueueEmpty()) {
    request = otCmdQueue[otCmdTail];
  } else {
    idx = otdAltScheduleIndex(now);
    if (idx == OT_SCHEDULE_SIZE) return false;
    const OTScheduleEntry &e = otSchedule[idx];
    request = OpenTherm::buildRequest(
      e.isWrite ? OpenThermMessageType::WRITE_DATA : OpenThermMessageType::READ_DATA,
      static_cast<OpenThermMessageID>(e.msgId),
      e.isWrite ? e.cachedValue : otdReadRequestData(e.msgId));
  }
  // Unknown-DataID with the thermostat's own Data-ID and data bytes, as CreateMessage builds it
  unsigned long unknownResp = buildOTResponse(7, (uint8_t)((thermostatFrame >> 16) & 0xFF),
                                              (uint16_t)(thermostatFrame & 0xFFFF));
  // TASK-1804 A6: an SR= value still answers the thermostat: SendAltResponse runs TreatMessage on the fake
  // Unknown-DataID with BoilerResponse cleared (gateway.asm 6.6 :2463-2473), so WordResponse/ByteResponse put the SR
  // bytes in with the request's ack type, as on the boiler-answer path (replyToThermostat, before the clock answer)
  unknownResp = otdSrReply(thermostatFrame, unknownResp);
  // TASK-1840: a blacklisted MsgID 20 still gets the PIC's clock answer (TreatMessage runs MessageID20
  // on the fake Unknown-DataID, gateway.asm:2467-2477, :3048-3056)
  unknownResp = otdClockReply(thermostatFrame, unknownResp, otSCLastCommandMs != 0, otSCClockData);
  unknownResp = otdPicAnswer(thermostatFrame, unknownResp, otdDhwSetF88 ? otdDhwSetF88 : otdUpperBoundF88(48, 80), otdUpperBoundF88(49, 90));   // TASK-1844
  bridgeFrameToParser('T', thermostatFrame);
  bridgeFrameToParser('A', unknownResp);
  otdSendReply(unknownResp);
  if (sendMasterRequestAsync(request, OT_DIRECT_ORIGIN_GATEWAY)) {
    if (idx < OT_SCHEDULE_SIZE) {
      otSchedule[idx].lastSentMs = now;
      if (!otSchedule[idx].isWrite) otSchedule[idx].cachedValue = (uint16_t)(request & 0xFFFF);
    } else {
      otdNoteCmdSent((uint32_t)request, now);   // TASK-1855: the schedule refresh waits its interval
      otCmdTail = (otCmdTail + 1) % OT_CMD_QUEUE_SIZE;
      otCmdApplyPendingFlush();  // a reset during the send flushes now; a stale snapshot is rejected
    }
  }
  return true;
}

// A thermostat READ-DATA refreshes that value as a gateway read does, so the
// alternative slots go to values the thermostat does not read. A thermostat WRITE-DATA
// marks the write entry of that Data-ID as the thermostat's (thermostatWrites). So does its read of MsgID 70, which carries
// commands for the ventilation unit: the gateway then sends none of its own.
static void otdNoteThermostatFrame(unsigned long frame, uint32_t now) {
  const uint8_t type  = (frame >> 28) & 0x07;
  const uint8_t msgId = (frame >> 16) & 0xFF;
  if (type != 0 && type != 1) return;   // READ_DATA, WRITE_DATA
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    if (otSchedule[i].msgId != msgId) continue;
    if (type == 0 && !otSchedule[i].isWrite) otSchedule[i].lastSentMs = now;
    if (otSchedule[i].isWrite ? type == 1 : (type == 0 && msgId == 70)) otSchedule[i].thermostatWrites = true;
  }
}
// The thermostat is gone and the gateway sends by itself again: its writes are ours, and the values nobody read meanwhile start level with the
// others (due, not hours late), so that they do not go before MsgID 0 and 25 (TASK-3773, scheduleMasterRequest()).
static void otdForgetThermostatWrites() {
  const uint32_t now = millis();
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    otSchedule[i].thermostatWrites = false;
    if ((now - otSchedule[i].lastSentMs) > otSchedule[i].intervalMs()) otSchedule[i].lastSentMs = now - otSchedule[i].intervalMs();
  }
}
// ---------------------------------------------------------------------------
// TASK-1759, ADR-224 (Sergeant D entries 287 and 291; Robert entry 290): the return temperature
// (MsgID 28) for SAT when the thermostat never reads it and offers no unsupported slot (tjfs,
// 2026-11-09: IDs 0, 1, 16, 17, 24, 25, all supported). Every 30 s, while SAT is on and no valid
// MsgID 28 arrived for 30 s, the gateway takes the slot of one supported thermostat READ (the
// "candidate"), sends READ_DATA MsgID 28 to the boiler there, and answers the thermostat READ_ACK
// with the boiler's cached value for the ID it asked. The boiler still gets one frame per
// thermostat frame (TASK-1707). A deliberate deviation from the PIC model (ADR-224, ADR-223).
// The candidate is the first eligible thermostat READ answered READ_ACK by the boiler, unmodified;
// its stamp is the cache age (one stamp, ADR-224's 8 B variant). A candidate not answered for
// longer than the interval is replaced by the next eligible read.
// TASK-3779, ADR-383: the same slot also reads the flow temperature (MsgID 25), which SAT cannot do without. 25 goes before 28, and each
// has its own 30 s: with one shared 30 s, 25 would come once per 60 s and SAT would hand the boiler back again and again.
// ADR-422: for 25 the thermostat goes first (no read of our own while it asked 25 in the last 45 s), a read without a valid value is tried
// again after 10 s while SAT still has a usable flow temperature, and only three Unknown-DataID answers in a row stop it, not the stored mark.
// --- otdRetSlot begin
static constexpr uint32_t OTD_RET_SLOT_INTERVAL_MS = 30000UL;   // entry 291: every 30 s, while no valid MsgID 28 for 30 s
static constexpr uint32_t OTD_FLOW_THERMOSTAT_MS   = 45000UL;   // ADR-422: a thermostat that asked MsgID 25 in this time reads it itself
static constexpr uint32_t OTD_FLOW_RETRY_MS        = 10000UL;   // ADR-422: MsgID 25 again, while SAT still has a usable value
static uint8_t  otdRetCandidateId = 0;   // 0 = none yet
static uint32_t otdRetCandidateMs = 0;   // millis() of the candidate's last unmodified boiler READ_ACK
static uint32_t otdRetLastSlotMs  = 0;   // millis() of the last frame replaced for MsgID 28, 0 = never
static uint32_t otdFlowLastSlotMs = 0;   // the same for MsgID 25

// A thermostat Data-ID whose read may be answered from the cache: never MsgID 0 (status, CH enable),
// never 9/100 (remote override, ADR-223), never an ID the UI=/SR= tables answer, never an
// unsupported (TASK-1707) slot, never MsgID 28 itself, and only the OT spec's 1-127. Never a question with an index in its data bytes
// (which entry, which character): the cache holds one value per Data-ID, so the thermostat could get another entry (ADR-422). Never 70 or 101
// either: as in MsgID 0 the thermostat sends flags of its own in the question, and a changed flag must reach the boiler at once (ADR-422).
static bool otdRetEligibleId(uint8_t id) {
  if (id == 0 || id == 28 || id == 70 || id == 101 || id >= 128) return false;
  switch (id) { case 11: case 13: case 89: case 91: case 93: case 94: case 95: case 106: case 108: return false; }
  if (otdRemoteOverrideHoldsSlot(id)) return false;
  if (isUnknownId(id) || otdResponseOverrideActive(id)) return false;
  return !otdIsAltSlot(id);
}

// handleMasterResponse() only (never the loopback path): an unmodified thermostat READ answered READ_ACK
// stamps the candidate. Any other reply for the candidate ID (Data-Invalid, a WRITE_ACK echo, Unknown-DataID),
// from any origin, clears the stamp: otBoilerCacheStore() keeps that reply's value, so a stamp from an
// earlier READ_ACK would otherwise let otdRetSlotTaken() answer the thermostat with it (audit 1795 area E).
static void otdRetNoteReply(OTDirectRequestOrigin origin, unsigned long request, unsigned long response,
                            uint32_t now) {
  if (otdRetCandidateId != 0 && (uint8_t)((response >> 16) & 0xFF) == otdRetCandidateId &&
      OpenTherm::getMessageType(response) != OpenThermMessageType::READ_ACK) {
    otdRetCandidateMs = 0;
    return;
  }
  if (origin != OT_DIRECT_ORIGIN_THERMOSTAT) return;
  if (OpenTherm::getMessageType(request) != OpenThermMessageType::READ_DATA) return;
  if (OpenTherm::getMessageType(response) != OpenThermMessageType::READ_ACK) return;
  const uint8_t id = (uint8_t)((request >> 16) & 0xFF);
  if ((uint8_t)((response >> 16) & 0xFF) != id || !otdRetEligibleId(id)) return;
  if (otdRetCandidateId == 0 || (uint32_t)(now - otdRetCandidateMs) > OTD_RET_SLOT_INTERVAL_MS) otdRetCandidateId = id;
  if (id == otdRetCandidateId) otdRetCandidateMs = now ? now : 1;
}

// ADR-422: the thermostat goes first. Never asked: the time counts from the start of the gateway.
static bool otdFlowThermostatAsks(uint32_t now) {
  const uint32_t t = state.otBus.pm25.t25ReadMs;   // 0 = not since the start, or too long ago (satPm25PollStep() clears it)
  return t != 0 ? (uint32_t)(now - t) < OTD_FLOW_THERMOSTAT_MS : platformUptimeSeconds() < OTD_FLOW_THERMOSTAT_MS / 1000UL;
}

// want = 25 or 28. Gateway mode with a thermostat, SAT on, want supported, not fresh, and at least one interval since the last frame
// replaced for it. "On" is for MsgID 28: SAT regulates now. For MsgID 25 it is: SAT is enabled, so that the read goes on while SAT has
// handed the boiler back for a missing flow temperature (bActive false then); without it SAT could not come back.
// "Supported" is here: no three Unknown-DataID answers in a row since the start. The stored mark comes at the first one and only an answer
// takes it away, so with that mark a read that nobody else sends would stop for good (ADR-422).
static bool otdRetWanted(uint8_t want, uint32_t now) {
  if (otCurrentMode != OTD_MODE_GATEWAY || !state.otd.bThermostatConnected) return false;
  if (!satIsEnabled() || settings.sat.bSimulation || (want == 28 && !state.sat.bActive)) return false;
  if ((want == 25 ? otdFlowUnknownRow : getUnknownCount(want)) >= 3) return false;
  if (want == 25 && otdFlowThermostatAsks(now)) return false;
  if (satFeedFresh(want == 25 ? state.otBus.feedTboiler : state.otBus.feedTret, now, OTD_RET_SLOT_INTERVAL_MS)) return false;
  const uint32_t last = want == 25 ? otdFlowLastSlotMs : otdRetLastSlotMs;
  return last == 0 || (uint32_t)(now - last) >= (want == 25 && satFlowUsable() ? OTD_FLOW_RETRY_MS : OTD_RET_SLOT_INTERVAL_MS);
}

// Takes the slot of a pending thermostat frame for `want` (25 or 28) when all of the above hold, the frame is
// a READ of the candidate with a cached answer younger than the interval, and no override applies
// to it. Returns false, with nothing sent or answered, otherwise: the caller relays the frame.
static bool otdRetSlotTaken(uint8_t want, unsigned long thermostatFrame) {
  const uint32_t now = millis();
  if (!otdRetWanted(want, now)) return false;
  const uint8_t id = (uint8_t)((thermostatFrame >> 16) & 0xFF);
  if (((thermostatFrame >> 28) & 0x07) != 0) return false;            // READ_DATA only, never a write
  if (id == want || id != otdRetCandidateId || !otdRetEligibleId(id)) return false;   // never the ID that the thermostat asks itself
  if (!otBoilerCacheValid[id] || (uint32_t)(now - otdRetCandidateMs) >= OTD_RET_SLOT_INTERVAL_MS) return false;
  bool modified = false;
  (void)applyOverrides(thermostatFrame, modified);
  if (modified) return false;                                          // an override applies: relay it as usual
  if (!otMaster.isReady()) return false;
  const unsigned long reply = applyResponseModifiers(buildOTResponse(4 /* READ_ACK */, id, otBoilerCache[id]));
  bridgeFrameToParser('T', thermostatFrame);
  bridgeFrameToParser('A', reply);
  otdSendReply(reply);
  uint32_t &last = want == 25 ? otdFlowLastSlotMs : otdRetLastSlotMs;
  last = now ? now : 1;
  const unsigned long request = OpenTherm::buildRequest(OpenThermMessageType::READ_DATA,
                                                        static_cast<OpenThermMessageID>(want), 0);
  if (sendMasterRequestAsync(request, OT_DIRECT_ORIGIN_GATEWAY)) {
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
      if (otSchedule[i].msgId == want && !otSchedule[i].isWrite) otSchedule[i].lastSentMs = now;
    }
  }
  OTDDebugTf(PSTR("OTD: MsgID %u read in the slot of thermostat MsgID %u (answered from cache 0x%04X)\r\n"),
             (unsigned)want, (unsigned)id, (unsigned)otBoilerCache[id]);
  return true;
}

// ADR-383, "No repeated read": a thermostat that asks nothing which may be replaced, or asks it less than once per 30 s, leaves no slot.
// True when no read of MsgID 25 went to the boiler for two minutes, neither ours nor the thermostat's. SAT's status then says why it cannot
// regulate. A read that went out counts, whatever the boiler answered: then the slot is not the problem.
bool otdFlowReadHasNoSlot() {
  if (otCurrentMode != OTD_MODE_GATEWAY || !state.otd.bThermostatConnected || otdFlowUnknownRow >= 3) return false;
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    if (otSchedule[i].msgId == 25 && !otSchedule[i].isWrite) return (uint32_t)(millis() - otSchedule[i].lastSentMs) >= 120000UL;
  }
  return false;
}
// --- otdRetSlot end
// --- otdAltSlot end

// ---------------------------------------------------------------------------
// PS=1 summary (TASK-1800): the PIC's value store and print routines, so the line is byte for byte the
// PIC's (Robert 2026-11-11: identical to the PIC's answers).
// Store (StoreValue, gateway.asm:3574-3609, table :3530-3572): the raw data word of 34 Data-IDs, taken
// from a thermostat WRITE_DATA request (HandleRequest :2384-2385, before any override), from the
// gateway's own WRITE_DATA without a thermostat (StandAloneMsg :1806-1808) and from a boiler READ_ACK
// (HandleResponse :2434-2436). Data-Invalid, Unknown-DataID and Data-IDs >= 128 are not stored.
// Print (StoreProcTable :1978-2012): one field per Data-ID in this order, separated by ','.
// ---------------------------------------------------------------------------
enum : uint8_t { PS_STATUS, PS_FLOAT, PS_BYTES, PS_SIGNED, PS_SIGSHORT, PS_LOWBYTE, PS_SHORT };
static const uint8_t PROGMEM otdPsIds[] = { 0, 1, 6, 7, 8, 14, 15, 16, 17, 18, 19, 23, 24, 25, 26, 27, 28,
                                            31, 33, 48, 49, 56, 57, 70, 71, 77,
                                            116, 117, 118, 119, 120, 121, 122, 123 };
static const uint8_t PROGMEM otdPsKinds[] = {
  PS_STATUS, PS_FLOAT, PS_STATUS, PS_FLOAT, PS_FLOAT, PS_FLOAT, PS_BYTES, PS_FLOAT, PS_FLOAT, PS_FLOAT,
  PS_FLOAT, PS_FLOAT, PS_FLOAT, PS_FLOAT, PS_FLOAT, PS_SIGNED, PS_FLOAT, PS_FLOAT, PS_SIGSHORT, PS_BYTES,
  PS_BYTES, PS_FLOAT, PS_FLOAT, PS_STATUS, PS_LOWBYTE, PS_LOWBYTE,
  PS_SHORT, PS_SHORT, PS_SHORT, PS_SHORT, PS_SHORT, PS_SHORT, PS_SHORT, PS_SHORT };
static constexpr uint8_t OTD_PS_FIELDS = sizeof(otdPsIds);   // SUMMARYFIELDS = 34 (:3572)
static_assert(sizeof(otdPsKinds) == sizeof(otdPsIds), "one print kind per summary Data-ID");
static uint16_t otdPsValues[OTD_PS_FIELDS];   // zero at boot, as the PIC's cleared RAM

static void otdPsNoteFrame(char prefix, unsigned long frame) {
  const uint8_t type = (uint8_t)((frame >> 28) & 0x07);
  const bool keep = (prefix == 'T' && type == 1) || (prefix == 'B' && type == 4) ||
                    (prefix == 'R' && type == 1 && !state.otd.bThermostatConnected);
  if (!keep) return;
  const uint8_t id = (uint8_t)((frame >> 16) & 0xFF);
  for (uint8_t i = 0; i < OTD_PS_FIELDS; i++) {
    if (pgm_read_byte(&otdPsIds[i]) == id) { otdPsValues[i] = (uint16_t)(frame & 0xFFFF); return; }
  }
}

// TASK-1846: OT= stores the outside temperature in the summary slot of MsgID 27, as the PIC's SetOutsideT ->
// StoreOutTemp (gateway.asm 6.8 :4256-4287, outsideval1 = valuestorage+30 :568-569), with or without a thermostat.
// OT=- only clears the PIC's OutsideTemp flag, so the slot keeps its last value; a boiler READ_ACK still overwrites it.
static void otdPsStoreOutside(uint16_t f88) {
  for (uint8_t i = 0; i < OTD_PS_FIELDS; i++) {
    if (pgm_read_byte(&otdPsIds[i]) == 27) { otdPsValues[i] = f88; return; }
  }
}

// Append one field in the PIC's format. Returns the new length.
static int otdPsAppend(char* line, int pos, int size, uint8_t kind, uint16_t v) {
  char* out = line + pos;
  const int room = size - pos;
  int n = 0;
  switch (kind) {
    case PS_STATUS:                                   // PrintStatus: 8 bits '/' 8 bits
      for (int b = 15; b >= 0; b--) {
        if (b == 7) out[n++] = '/';
        out[n++] = ((v >> b) & 1) ? '1' : '0';
      }
      out[n] = '\0';
      break;
    case PS_BYTES:                                    // PrintBytes: HB '/' LB
      n = snprintf_P(out, room, PSTR("%u/%u"), (unsigned)(v >> 8), (unsigned)(v & 0xFF));
      break;
    case PS_LOWBYTE:                                  // PrintLowByte
      n = snprintf_P(out, room, PSTR("%u"), (unsigned)(v & 0xFF));
      break;
    case PS_SIGSHORT:                                 // PrintSigShort: '-' and the magnitude
    case PS_SHORT:                                    // PrintShort: unsigned 16 bit
      if (kind == PS_SIGSHORT && (v & 0x8000)) { out[n++] = '-'; v = (uint16_t)(0u - v); }
      n += snprintf_P(out + n, room - n, PSTR("%u"), (unsigned)v);
      break;
    default: {                                        // PS_FLOAT, PS_SIGNED: PrintFloat (:2047-2059)
      if (kind == PS_SIGNED && (v & 0x8000)) { out[n++] = '-'; v = (uint16_t)(0u - v); }   // PrintNegative
      uint8_t hi = (uint8_t)(v >> 8), lo = (uint8_t)(v & 0xFF);
      if (lo == 0xFF) { hi = (uint8_t)(hi + 1); lo = 0; }   // .996 rounds up to the next integer
      const uint16_t prod = (uint16_t)lo * 100u;             // Multiply: the high byte is the fraction
      uint8_t frac = (uint8_t)(prod >> 8);
      if (prod & 0x80) frac++;                               // rounding
      n += snprintf_P(out + n, room - n, PSTR("%u.%02u"), (unsigned)hi, (unsigned)frac);
      break;
    }
  }
  return pos + n;
}

static void emitSummaryLine() {
  static char line[420];
  int pos = 0;
  for (uint8_t i = 0; i < OTD_PS_FIELDS; i++) {
    if (i) line[pos++] = ',';
    pos = otdPsAppend(line, pos, (int)sizeof(line), pgm_read_byte(&otdPsKinds[i]), otdPsValues[i]);
  }
  line[pos] = '\0';
  otDirectBridgeWriteLine(line, (size_t)pos);   // port 25238, as the PIC's serial line
  processOT(line, pos);
}

// ===========================================================================
// TASK-184: Flame ratio tracking
// ===========================================================================

// Ring buffer: 180 slots x 1 slot/minute = 180 minutes (3h rolling window)
static constexpr uint8_t FLAME_BUF_SIZE = 180;

struct FlameRatioBuf {
  uint8_t buf[FLAME_BUF_SIZE];
  uint32_t sum;
  uint8_t  current;   // accumulator for current minute
};

// Forward declaration — prevents ESP32 auto-prototype conflict (type not yet visible at sketch top)
static void flameRatioBufCommit(FlameRatioBuf &b);

static struct {
  FlameRatioBuf on;      // seconds of flame-on per minute
  FlameRatioBuf cycles;  // flame-on transitions per minute
  uint8_t  idx;          // current ring buffer index
  bool     currentFlame; // last observed flame state
  bool     init;         // true once first minute completes
  uint32_t lastEdge;     // millis() of last flame transition
  uint32_t lastInc;      // millis() of last 1-minute increment
} otFlame;

// Call once from init — zero the buffers
static void initFlameRatio() {
  memset(&otFlame, 0, sizeof(otFlame));
}

// flameRatioAccum — add elapsed on-time since lastEdge to current accumulator.
// Called on flame transitions and at the end of each minute slot.
static void flameRatioAccum() {
  if (otFlame.currentFlame) {
    uint32_t diff = (millis() - otFlame.lastEdge) / 1000;
    if (diff > 60) diff = 60;  // clamp to one minute slot
    otFlame.on.current += (uint8_t)diff;
    OTDDebugTf(PSTR("OTD: flame-accum on+%lus cur=%us cycles=%u\r\n"),
               diff, (unsigned)otFlame.on.current, (unsigned)otFlame.cycles.current);
  }
  otFlame.lastEdge = millis();
}

// Commit current minute into ring buffer, advance index
static void flameRatioBufCommit(FlameRatioBuf &b) {
  uint8_t prev = b.buf[otFlame.idx];
  b.sum -= prev;
  b.buf[otFlame.idx] = b.current;
  b.sum += b.current;
  OTDDebugTf(PSTR("OTD: flame-commit idx=%u prev=%u cur=%u sum=%lu\r\n"),
             (unsigned)otFlame.idx, (unsigned)prev, (unsigned)b.current, b.sum);
  b.current = 0;
}

// Called when flame state changes (from MsgID 0 response)
static void flameRatioSet(bool flame) {
  if (otFlame.currentFlame != flame) {
    if (!otFlame.init) {
      // First transition: pre-fill on-time buffer with 60 so duty starts sensibly
      // (first incomplete minute)
      memset(otFlame.on.buf, 60, sizeof(otFlame.on.buf));
      otFlame.on.sum = (uint32_t)FLAME_BUF_SIZE * 60UL;
      otFlame.init = true;
    }
    if (flame) otFlame.cycles.current++;  // rising edge = one cycle
    flameRatioAccum();                    // account for time in previous state
    otFlame.currentFlame = flame;
  }
}

// Return flame duty cycle 0-100%
uint8_t getFlameRatioDuty() {
  if (!otFlame.init) return 0;
  return (uint8_t)(100UL * otFlame.on.sum / FLAME_BUF_SIZE / 60);
}

// Return flame cycle frequency (cycles/h, one decimal)
float getFlameRatioFreq() {
  if (!otFlame.init) return 0.0f;
  // sum of cycles over FLAME_BUF_SIZE minutes = FLAME_BUF_SIZE/60 hours
  return otFlame.cycles.sum / (FLAME_BUF_SIZE / 60.0f);
}

// Called every second — advance ring buffer every 60s, publish MQTT
static void loopFlameRatio() {
  if ((millis() - otFlame.lastInc) >= 60000UL) {
    flameRatioAccum();  // finalize on-time for this minute slot
    flameRatioBufCommit(otFlame.on);
    flameRatioBufCommit(otFlame.cycles);
    otFlame.idx = (otFlame.idx + 1) % FLAME_BUF_SIZE;
    otFlame.lastInc = millis();
    otFlame.init = true;

    // Publish to MQTT using sendMQTTData (prepends MQTTPubNamespace/)
    if (state.mqtt.bConnected) {
      char val[12];
      snprintf_P(val, sizeof(val), PSTR("%u"), getFlameRatioDuty());
      sendMQTTData(F("otgw32/flame_duty_pct"), val);
      dtostrf(getFlameRatioFreq(), 1, 1, val);
      sendMQTTData(F("otgw32/flame_cycles_per_hour"), val);
    }
  }
}

// ===========================================================================
// TASK-185: MQTT-sourced room temp/setpoint routing to OT bus
// Public API callable from MQTTstuff.ino
// ===========================================================================

// --- otdRoom24 begin
// TASK-3771: a room temperature over MQTT counts for 5 minutes (Robert, 2026-12-24), then the same as RT=0. A value of RT= has no
// limit, and the last sender counts.
static constexpr uint32_t OTD_ROOM24_MQTT_MAX_MS = 300000UL;
static uint32_t otdRoom24MqttMs = 0;   // when the MQTT value came in; 0 = MsgID 24 holds no MQTT value
static uint32_t otdRoom24EndMs  = 0;   // when the last value was taken away; 0 = nothing to clean up

static uint32_t otdRoom24Now() { const uint32_t t = millis(); return t ? t : 1; }

static void otdRoom24OnRt(bool cleared) {
  otdRoom24MqttMs = 0;
  otdRoom24EndMs = cleared ? otdRoom24Now() : 0;
}

// Once per second. 5 seconds after the end the value also leaves Tr, when no thermostat ever sent one: SAT would go on with it as the
// room of a thermostat, without an age. Not at once: the decoder runs one frame behind and could store the last write again.
// If the time between two frames ever grows above about 2 s, look at these 5 seconds again.
static void otdRoom24Expire() {
  if (otdRoom24MqttMs != 0 && (uint32_t)(millis() - otdRoom24MqttMs) > OTD_ROOM24_MQTT_MAX_MS) {
    OTDDebugTln(F("OTD: MQTT room temperature is older than 5 minutes, clearing MsgID 24 override"));
    clearWriteOverride(24);
    otdRoom24OnRt(true);
  }
  if (otdRoom24EndMs != 0 && (uint32_t)(millis() - otdRoom24EndMs) > 5000UL) {
    if (state.otBus.iTrThermostatMs == 0) OTcurrentSystemState.Tr = NAN;
    otdRoom24EndMs = 0;
  }
}
// --- otdRoom24 end

// Route room temperature from MQTT into MsgID 24 write cache
void otdMqttSetRoomTemp(float tempC) {
  if (!isOTDirectEnabled()) return;
  if (tempC < -40.0f || tempC > 127.0f) return;  // sanity range — drop, don't clamp
  if (!enqueueWriteCommand(24, floatToF88(tempC), "MQTT-room_temp")) return;   // not taken: the time of the value before goes on
  otdRoom24MqttMs = otdRoom24Now();
  otdRoom24EndMs = 0;
}

// Route room setpoint from MQTT into MsgID 16 write cache
void otdMqttSetRoomSetpoint(float tempC) {
  if (!isOTDirectEnabled()) return;
  if (tempC < -40.0f || tempC > 127.0f) return;  // sanity range — drop, don't clamp
  const uint16_t f88 = floatToF88(tempC);
  // TASK-1751: in master mode a running TT=/TC= keeps the MsgID 16 slot; the room value is stored and written at TT=0.
  if (otCurrentMode == OTD_MODE_MASTER && otRemoteOverride.mode != OT_OVERRIDE_NONE && otRemoteOvrWritten) {
    otdRoom16CacheSet = true;  otdRoom16CacheF88 = f88;
    otdRoom16OvrSet   = true;  otdRoom16OvrF88   = f88;
    return;
  }
  if (enqueueWriteCommand(16, f88, "MQTT-room_setpoint")) {   // TASK-1751: kept for TT=0 in master mode
    otdRoom16CacheSet = true;  otdRoom16CacheF88 = f88;
    otdRoom16OvrSet   = true;  otdRoom16OvrF88   = f88;
  }
}

// ---------------------------------------------------------------------------
// loopOTDirect — called from doBackgroundTasks() on OTGW32 builds
// Non-blocking: uses async requests, never blocks for OT response.
// ---------------------------------------------------------------------------
// --- otdMasterStatus begin
// TASK-1966: the in-flight flag goes to state.otd for /api/v2/device/info (otdrequestactive).
static void otdMasterStatus() {
  state.otd.bMasterRequestActive = otMasterRequestActive;
}
// --- otdMasterStatus end

// --- otdBetweenFrames begin
// What other tasks asked for and what may only run without a master request in flight: a saved mode, then their commands.
static void otdBetweenFrames() {
  if (otMasterRequestActive) return;
  // TASK-1702: a saved OTDmode takes effect at once. Compared with the running mode, not
  // the stored one, so choosing Gateway after the boot auto-detect picked Master switches back.
  if (__atomic_exchange_n(&otdModeSettingPending, false, __ATOMIC_ACQ_REL)) {
    OTDirectMode wanted = otdModeToRun(otdModeFromSetting(settings.otd.iMode));
    if (wanted != otCurrentMode) otdApplyChosenMode(wanted);
  }
  otdCmdTextDrain();   // TASK-1761: commands from other tasks, in order
}
// --- otdBetweenFrames end

// TASK-1728 (ADR-376): with OTDenableslave off master mode does not hear the thermostat. A frame can still be pending from
// before the port closed: no answer, no switch. The port is still open when the setting goes off while master mode runs
// (and after GW=R): it closes here. A closed port is never ready, so end() runs once; it opens when a mode starts it again.
// Every pass of loopOTDirect(), and before a TT=/TC= (TASK-3860): right after a GW=2 the thermostat still counted as served,
// so the override was taken as an answer for it and the loss then cleared it.
static void otdCloseThermostatPort() {
  if (!IS_MASTER_MODE() || settings.otd.bEnableSlave) return;
  otSlaveFramePending = false;
  if (otSlave.isReady()) otSlave.end();
  if (state.otd.bThermostatConnected) {   // lost at the change itself: the loss code runs now, not after its 3 s
    otLastThermostatMs = millis() - 3000UL;
    checkThermostatTimeout();
  }
}

void loopOTDirect() {
  // Apply a pending command-ring flush every pass, also in modes where no consumer runs.
  otCmdApplyPendingFlush();
#if defined(OTGW_HOLD_TRACE)
  otHoldPass(OTDHoldAccess::stampUs(otMaster));
#endif

  otdBetweenFrames();
  otdRemoteWriteStep();   // TASK-3571: a thermostat appears while a master-mode TT=/TC= is written to the boiler (a lost one clears it, A3)

  // Process OpenTherm library state machines (drives ISR-based TX/RX)
  otMaster.process();
  otdPadLoop();        // TASK-3522 AC7, prerelease only (empty otherwise)
  otdMasterStatus();
  otdRmtTxWatch();
  otSlave.process();
  otdReplyService();   // TASK-1798: a held answer leaves once the slave gate opens

  // Check if an async master request has completed
  if (otMasterRequestActive && otMaster.isReady()) {
    handleMasterResponse();
    // TASK-3774: here as well as at the start of the pass. A missing answer takes 1000 ms, as long as the gap, so the next frame can start further
    // down in this same pass; with a silent boiler a request would then be in flight at the start of every pass and nothing above would ever run.
    otdBetweenFrames();
  }

  otdCloseThermostatPort();

  // Track thermostat connectivity — any pending frame means thermostat is alive
  if (otSlaveFramePending) {
    otLastThermostatMs = millis();
    otThermostatSeen = true;
    otdFollowLateThermostat();
    // TASK-1728: in gateway mode the thermostat counts as connected at its first frame, not at the next one-second tick, so no
    // own frame goes out in between. The function reports the return itself (PIC line, WebSocket).
    if (otCurrentMode == OTD_MODE_GATEWAY && !state.otd.bThermostatConnected) checkThermostatTimeout();
  }

  // Forward pending thermostat frame when master bus is idle.
  // Master mode: respond directly with cached boiler values (we ARE the boiler).
  // Monitor mode: forward all frames unmodified — skip UI/SR/override tables.
  // Gateway mode: check UI (unknown-ID) and SR (response override) tables first,
  // then apply repeater-mode value overrides before forwarding to boiler.
  if (otSlaveFramePending && IS_MASTER_MODE() && otdMasterRelaysWrite(otSlaveFrame)) {
    // TASK-1812 (ADR-241): a thermostat write goes to the boiler in the next free master slot, through the
    // gateway-mode override rule (a user write override replaces the data), and the boiler's answer goes back
    // through replyToThermostat(). It waits for a frame already in flight and then the MWT (OTD_MWT_MS).
    if (!otMasterRequestActive && (uint32_t)(millis() - otdLastConvEndMs) >= OTD_MWT_MS) {
      bool modified = false;
      unsigned long frameToSend = applyOverrides(otSlaveFrame, modified);
      otLastThermostatRequest = otSlaveFrame;
      if (sendMasterRequestAsync(frameToSend,
            modified ? OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN : OT_DIRECT_ORIGIN_THERMOSTAT)) {
        otSlaveFramePending = false;
        otdRelaySentMs = millis();
        otdRelaySeq = otdSlaveFrameSeq;
      }
    }
  }
  else if (otSlaveFramePending && IS_MASTER_MODE()) {
    // Master mode: we are the sole OT master — respond to thermostat ourselves.
    // If a thermostat reconnects while in master mode, we serve it cached data.
    handleMasterModeSlaveFrame(otSlaveFrame);
    otSlaveFramePending = false;
    // Not reached any more: the frame has already switched to gateway mode (otdFollowLateThermostat, TASK-1728). ADR-376
    // removes this code and the relay above in a commit of its own.
  }
  else if (!otMasterRequestActive && otSlaveFramePending) {

    if (IS_MONITOR_MODE()) {
      // Monitor mode: transparent pass-through — no overrides, no interception
      if (sendMasterRequestAsync(otSlaveFrame, OT_DIRECT_ORIGIN_THERMOSTAT)) {
        otSlaveFramePending = false;
      }
    }
    else {
      // Gateway mode: full override processing
      uint8_t slaveMsgId = (otSlaveFrame >> 16) & 0xFF;
      if (!otSlaveFrameNoted) {
        otSlaveFrameNoted = true;
        if (slaveMsgId == 16) onThermostatMsgID16((uint8_t)((otSlaveFrame >> 28) & 0x07), (uint16_t)(otSlaveFrame & 0xFFFF));
        // TASK-1906: a thermostat WRITE 99 sets the operating modes (ID99WriteData, gateway.asm:3268-3279)
        if (slaveMsgId == 99 && ((otSlaveFrame >> 28) & 0x07) == 1) otdOnThermostatWrite99((uint16_t)(otSlaveFrame & 0xFFFF));
      }

      // TASK-1707: the slot of a Data-ID the boiler does not support carries the gateway's own request
      if (otdAltSlotTaken(otSlaveFrame)) {
        otSlaveFramePending = false;
      }
      // TASK-1759, ADR-224 and ADR-383: MsgID 25 or 28 in the slot of a supported read, answered from the cache
      else if (otdRetSlotTaken(25, otSlaveFrame) || otdRetSlotTaken(28, otSlaveFrame)) {
        otSlaveFramePending = false;
      }
      // TASK-1804 A5: a UI= ID whose slot found no alternative is forwarded unchanged and the boiler's answer goes back,
      // as on the PIC: Alternative finds no candidate, RestoreRequest/CreateMessage restore the thermostat's frame and
      // SendAltRequest falls into SendDefaultMsg (gateway.asm 6.8 :2404-2414, :3475-3500). The slot with a candidate is
      // taken above (otdAltSlotTaken), and the reply path gives the clock (UI=20) and PIC answers (replyToThermostat).
      // TASK-1804 A6: an SR= Data-ID is forwarded like any other; the SR bytes go into the boiler's answer in
      // replyToThermostat() (otdSrReply), as the PIC. Before, it was answered here at once and never reached the boiler.
      else {
        const bool srHandled = false;
        // Normal path: apply value overrides and forward to boiler. The
        // thermostat is answered when the boiler replies (replyToThermostat).
        if (!srHandled) {
          bool modified = false;
          unsigned long frameToSend = applyOverrides(otSlaveFrame, modified);
          otLastThermostatRequest = otSlaveFrame;
          if (sendMasterRequestAsync(frameToSend,
                modified ? OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN : OT_DIRECT_ORIGIN_THERMOSTAT)) {
            otSlaveFramePending = false;
            if (otCurrentMode == OTD_MODE_GATEWAY) otdNoteThermostatFrame(otSlaveFrame, millis());
          }
        }
      }
    }
  }

  // Schedule periodic master requests (non-blocking, skips if bus busy)
  // In monitor mode the gateway must not inject its own frames — transparent pass-through only.
  otdSimExitFlush();   // TASK-1992
  // TASK-3774: every 10 ms (was 100): the gap is 1000 ms and the spec allows 1150, so a turn may not wait another 100 ms for this timer.
  DECLARE_TIMER_MS(timerOTSchedule, 10, SKIP_MISSED_TICKS);
  if (DUE(timerOTSchedule) && !IS_MONITOR_MODE()) {
    scheduleMasterRequest();
  }

  // PS=1 summary emission
  if (otSummaryPending) {
    otSummaryPending = false;
    emitSummaryLine();
  }

  // Refresh state.otd stats once per second for REST/MQTT
  DECLARE_TIMER_SEC(timerOTDStatus, 1, SKIP_MISSED_TICKS);
  if (DUE(timerOTDStatus)) {
    updateOTDirectStatus();
    checkThermostatTimeout();
    // TASK-184: flame ratio — update every second, publish every 60s
    loopFlameRatio();
    // TASK-442: expire CS/C2 overrides if not refreshed within heartbeat window.
    uint32_t nowExp = millis();
    // TASK-1150: the heartbeat guards against an external actor that set CS= and then
    // vanished. SAT is not that actor: it refreshes on change or every
    // SAT_CMD_REFRESH_MS (300 s), five times this window, so expiring its override
    // handed TSet back to the thermostat for the remainder of every quiet stretch —
    // exactly during the ADR-150 cold cutoff and while DHW is active, when SAT
    // deliberately holds a stable setpoint. While SAT owns the setpoint the override
    // stays; SAT itself clears it on satDisable().
    if (otCSLastCommandMs != 0 && !satOwnsControlSetpoint() &&
        (uint32_t)(nowExp - otCSLastCommandMs) > OT_CSC2_EXPIRY_MS) {
      OTDDebugTln(F("OTD: CS heartbeat expired, clearing MsgID 1 override"));
      clearWriteOverride(1);
      otCSLastCommandMs = 0;
    }
    if (otC2LastCommandMs != 0 && (uint32_t)(nowExp - otC2LastCommandMs) > OT_CSC2_EXPIRY_MS) {
      OTDDebugTln(F("OTD: C2 heartbeat expired, clearing MsgID 8 override"));
      clearWriteOverride(8);
      otC2LastCommandMs = 0;
    }
    otdRoom24Expire();   // TASK-3771
    // TASK-733, TASK-1840: the SC= time becomes invalid (PIC CommandExpiry sets InvalidTime)
    if (otSCLastCommandMs != 0 && (uint32_t)(nowExp - otSCLastCommandMs) > OT_SC_EXPIRY_MS) {
      OTDDebugTln(F("OTD: SC time expired, MsgID 20 answers follow the boiler again"));
      otSCLastCommandMs = 0;
    }
  }

  // Periodic state log — every 30s for diagnostics
  DECLARE_TIMER_SEC(timerOTDStateLog, 30, SKIP_MISSED_TICKS);
  if (DUE(timerOTDStateLog)) {
    bool flameOn = otBoilerCacheValid[0] && ((otBoilerCache[0] & 0x08) != 0);
    float flowTemp = otBoilerCacheValid[25] ? (int16_t)otBoilerCache[25] / 256.0f : 0.0f;
    const char* modeStr = IS_BYPASS_MODE() ? "bypass" :
                          IS_MONITOR_MODE() ? "monitor" :
                          IS_MASTER_MODE()  ? "master" : "gateway";
    OTDDebugTf(PSTR("OTD: state online=%d mode=%s flow=%.1f flame=%s thermostat=%d\r\n"),
               (int)state.otBus.bOnline, modeStr, flowTemp,
               flameOn ? "on" : "off",
               (int)state.otd.bThermostatConnected);
  }
}

// --- otdSimExitFlush begin
// TASK-1992: while a simulation blocks TX (satSimulationBlocksBusTx(): SAT simulation or the OTGW simulation) the
// ring keeps filling; when the block ends, nothing queued under it may reach the real boiler, so the ring is flushed
// (the same flush as a mode switch). SAT, if still on, sends its current CS= again on its next send (ADR-235).
static void otdSimExitFlush() {
  static bool simWasBlocking = false;
  const bool simBlocking = state.debug.bOTGWSimulation || settings.sat.bSimulation;
  if (simWasBlocking && !simBlocking) {
    otdFlushCmdQueue();
    OTDDebugTln(F("OTD: simulation ended, command queue flushed"));
  }
  simWasBlocking = simBlocking;
}
// --- otdSimExitFlush end

// ---------------------------------------------------------------------------
// enqueueWriteCommand — build frame, enqueue, update write cache + override
// Helper to reduce repetition in handleOTDirectCommand.
//
// Returns true iff the frame was successfully enqueued (cache + override table
// updated). Callers that own extra-state outside the override table (e.g.
// setRemoteOverride writing otRemoteOverride.* and state.otd.*) MUST sequence
// their state-write AFTER a successful return so the queue is the single
// source of truth — TASK-500 (1A-M1).
// ---------------------------------------------------------------------------
// TASK-1593: set when enqueueWriteCommand() could not enqueue (ring full). handleOTDirectCommand() clears it on
// entry and reports it to its caller, so a refused write is not mistaken for a delivered one.
static bool otdWriteRefused = false;

static bool enqueueWriteCommand(uint8_t msgId, uint16_t dataValue, const char* label) {
  unsigned long frame = OpenTherm::buildRequest(
    OpenThermMessageType::WRITE_DATA,
    static_cast<OpenThermMessageID>(msgId),
    dataValue
  );
  if (!otCmdEnqueue(frame)) {
    DebugTf(PSTR("OT-direct: %s command dropped (queue full)\r\n"), label);
    otdWriteRefused = true;
    return false;
  }
  // Update periodic write cache so the scheduler keeps refreshing this value
  updateWriteCache(msgId, dataValue);
  // Activate repeater override so thermostat frames for this MsgID get modified
  setOverride(msgId, dataValue);
  OTDDebugTf(PSTR("OTD: %s -> MsgID %u frame 0x%08lX\r\n"), label, msgId, frame);
  return true;
}

// ---------------------------------------------------------------------------
// synthesizeResponse — format a PIC-style "XX: value" response and feed it
// into processOT(). This makes the command queue clearing, MQTT confirmations,
// WebSocket events, and PR= settings updates work identically whether a real
// PIC or OT-direct is handling commands.
// ---------------------------------------------------------------------------
static void synthesizeResponse(char c0, char c1, const char* value) {
  char buf[48];
  snprintf_P(buf, sizeof(buf), PSTR("%c%c: %s"), c0, c1, value);
  size_t respLen = strlen(buf);
  otDirectBridgeWriteLine(buf, respLen);
  processOT(buf, respLen);
}

// Convenience: synthesize from the original command buffer (first 2 chars)
static void synthesizeResponse(const char* cmd, const char* value) {
  synthesizeResponse(cmd[0], cmd[1], value);
}

static void otDirectBridgeProcessPRResponse(const char* prLine) {
  if (!prLine) return;
  size_t prLen = strlen(prLine);
  otDirectBridgeWriteLine(prLine, prLen);
  processOT(prLine, prLen);
}

// checkBoolean — PIC-compatible strict 0/1 validation. Returns true if valid.
static inline bool checkBoolean(const char* value) {
  return (value[0] == '0' || value[0] == '1') && value[1] == '\0';
}

// PIC-compat + Phase 1-10 state variables and tables: moved to top of file.
// Remaining state variables that are only used after this point:
static uint8_t otOperModeDHW   = 0;         // MW= MsgID 99 HB bits 0..3
static uint8_t otOperModeCH1   = 0;         // MH= MsgID 99 LB bits 0..3
static uint8_t otOperModeCH2   = 0;         // M2= MsgID 99 LB bits 4..7
static bool    otOperModeWrite = false;     // TASK-1906: the PIC's opermodewrite (otdOper99 block)
// TASK-1832: MsgID 99 data as the spec (v4.2 MsgID 99) and the PIC (OperModeData, gateway.asm 6.8:3247-3250) lay it out:
// HB = DHW operating mode (bits 0..3) + manual DHW push (bit 4), LB = HC1 (bits 0..3) + HC2 (bits 4..7).
static uint16_t otdOperModeData(bool push) {
  return (uint16_t)(((otOperModeDHW & 0x0F) | (push ? 0x10 : 0)) << 8) | (uint16_t)((otOperModeCH1 & 0x0F) | ((otOperModeCH2 & 0x0F) << 4));
}

// TASK-1845: the manual DHW push, as the PIC 6.8 (see the flags at the top of the file).
// --- otdPush begin
static void otdPushEnd() {   // dhwpushdone / abort: clrf dhwpushflags, bcf manualdhwpush (gateway.asm:2795-2796, 4398-4399)
  otPushManual = otPushPending = otPushSpoof = otPushStarted = false;
  otPushFails = 0;
}
// --- otdPushOperModes begin
// TASK-1804 ID-99: the PIC's PushOperModes (gateway.asm 6.8 :3281-3288) writes MsgID 99 only when the boiler is not known
// to reject it. The PIC's unknown map holds both the UI= marks and the three-strike blacklist (UnknownMask :3519-3538), so
// "known unsupported" is either here. Recorded differences (TASK-1804 notes): PushOperModes calls UnknownMask, which reads
// byte2 (the last frame's Data-ID), not UnknownMask2 with W = 99, so the PIC's check does not test ID 99; and it sets
// dhwpushpending, which makes ID99WriteAck (:3233-3237) spoof a DHW push after an MH=/MW=/M2= whose WRITE_ACK carries no
// push bit. Here the check tests ID 99 and only HW=P starts a push.
static bool otdId99Unsupported() {
  return isUnknownId(99) || getUnknownCount(99) >= 3;
}
// MH=/MW=/M2=: the nibble is already stored. Returns false only when the ring refused the frame (TASK-1804 B3e: no echo).
static bool otdPushOperModes() {
  if (otdId99Unsupported()) return true;   // stored, nothing to send (PushOperModes returns)
  otOperModeWrite = true;   // TASK-1906: PushOperModes, a thermostat READ 99 carries it too
  unsigned long frame99 = OpenTherm::buildRequest(OpenThermMessageType::WRITE_DATA, static_cast<OpenThermMessageID>(99),
                                                  otdOperModeData(otPushManual));   // TASK-1845: the push bit stays while a push runs
  if (!otCmdEnqueue(frame99)) { OTDDebugTf(PSTR("OTD: queue full, dropped frame %08lX\r\n"), frame99); return false; }
  return true;
}
// --- otdPushOperModes end
// HW=P: StartDHWPush (gateway.asm:3270-3288). A push in progress is left alone. The HW= state is not touched. When the
// boiler is known not to support MsgID 99 the gateway spoofs the push at once, else it writes MsgID 99 with the push bit.
static void otdPushStart() {
  if (otPushManual) return;
  otPushManual = true;
  if (otdId99Unsupported()) { otPushSpoof = true; return; }
  otPushPending = true;
  otOperModeWrite = true;   // TASK-1906: PushOperModes (gateway.asm:3281-3288)
  unsigned long frame99 = OpenTherm::buildRequest(OpenThermMessageType::WRITE_DATA,
                                                  static_cast<OpenThermMessageID>(99), otdOperModeData(true));
  if (!otCmdEnqueue(frame99)) { OTDDebugTf(PSTR("OTD: queue full, dropped frame %08lX\r\n"), frame99); }
}
// The boiler's answer to MsgID 99 (MessageID99, gateway.asm:3218-3262): Unknown-DataID or Data-Invalid (TASK-1907: the
// Data-Invalid entry falls through into ID99Unknown, :3227-3230) during a push, or a WRITE_ACK
// without the push bit to the push request, makes the gateway spoof it. Otherwise the push bit follows the boiler, so
// a push the boiler ran ends when it clears the bit.
static void otdPushOnBoiler99(uint8_t type, uint16_t data) {
  const bool boilerPush = (data & 0x1000) != 0;
  if (type == 5 /* WRITE_ACK */) otOperModeWrite = false;   // TASK-1906: OperModeBoiler (gateway.asm:3239)
  if (type == 7 /* UNKNOWN_DATA_ID */ || type == 6 /* DATA_INVALID */) { if (otPushManual) otPushSpoof = true; return; }
  if (type == 5 /* WRITE_ACK */ && otPushPending && !boilerPush) { otPushSpoof = true; otPushPending = false; return; }
  if (type != 4 /* READ_ACK */ && type != 5 /* WRITE_ACK */) return;
  // A READ_ACK while the push WRITE is still on its way answers an earlier READ 99 (the gateway's poll or the
  // thermostat's); the PIC turns such reads into writes while opermodewrite is set (ID99ReadData, gateway.asm:3253-3257).
  if (type == 4 && otPushPending) return;
  otPushPending = false;
  if (otPushSpoof) return;                       // the gateway runs this push (ID99ReadAck keeps it)
  if (otPushManual && !boilerPush) otdPushEnd(); // the boiler finished its push
  else if (boilerPush) otPushManual = true;
}
// A boiler MsgID 0 READ_ACK while the gateway spoofs the push (statusreturn -> dhwpushcheck, gateway.asm:2753-2797):
// before the start, flame on with DHW mode starts it and 8 answers with the flame off end it; once started it ends when
// the boiler leaves DHW mode. No wall-clock timeout.
static void otdPushOnBoilerStatus(uint8_t slaveLB) {
  if (!otPushSpoof) return;
  if (!otPushStarted) {
    if (slaveLB & 0x08) { if (slaveLB & 0x04) otPushStarted = true; return; }
    if (++otPushFails >= 8) otdPushEnd();
    return;
  }
  if (!(slaveLB & 0x04)) otdPushEnd();
}
// --- otdPush end

// TASK-1906: the thermostat's own MsgID 99 in gateway mode, as the PIC 6.8 MessageID99 (gateway.asm:3219-3279).
// otOperModeWrite is the PIC's opermodewrite: set when the gateway has operating modes to write (MW=/MH=/M2=, HW=P;
// PushOperModes :3281-3288), cleared by the boiler's WRITE_ACK 99 (OperModeBoiler :3239).
//  - a thermostat READ 99 goes to the boiler as a WRITE 99 with the gateway's modes while one is pending
//    (ID99ReadData :3252-3256); the thermostat gets the ack with those modes (OperModeData :3247-3250);
//  - a thermostat WRITE 99 sets the stored modes, and a push bit in it starts a push (ID99WriteData :3268-3279);
//  - a boiler READ_ACK 99 without the push bit goes to the thermostat with the bit set while the gateway spoofs a push
//    (ID99ReadAck :3258-3265).
// --- otdOper99 begin
static bool otdRelayRead99(unsigned long frame, unsigned long &out) {
  if (!otOperModeWrite || ((frame >> 28) & 0x07) != 0 || ((frame >> 16) & 0xFF) != 99) return false;
  out = (1UL << 28) | (99UL << 16) | otdOperModeData(otPushManual);   // WRITE_DATA 99
  setOTParityBit(out);
  return true;
}

static void otdOnThermostatWrite99(uint16_t data) {
  otOperModeDHW = (uint8_t)((data >> 8) & 0x0F);
  otOperModeCH1 = (uint8_t)(data & 0x0F);
  otOperModeCH2 = (uint8_t)((data >> 4) & 0x0F);
  if ((data & 0x1000) && !otPushManual) {          // StartDHWPush; the thermostat's own write carries the push bit
    otPushManual = true;
    if (otdId99Unsupported()) otPushSpoof = true;   // TASK-1804 ID-99: UI= mark or three strikes, as the PIC unknown map
    else otPushPending = true;
  }
}

static unsigned long otdReply99(unsigned long boilerResp) {
  if (((boilerResp >> 16) & 0xFF) != 99 || ((boilerResp >> 28) & 0x07) != 4) return boilerResp;   // READ_ACK 99 only
  if ((boilerResp & 0x1000) || !otPushSpoof) return boilerResp;
  unsigned long r = (4UL << 28) | (99UL << 16) | otdOperModeData(true);
  setOTParityBit(r);
  return r;
}
// --- otdOper99 end

// TASK-1803: a thermostat with a supported Data-ID in every slot leaves no alternative slot, so OT=, SW= and SH= must
// ride on the thermostat's own frames, as on the PIC (gateway.asm 6.8, repo 770aa45):
//  - MessageID27 / UserOutsideTemp (:3071-3088): while an OT= value is set (OutsideTemp) any thermostat request for
//    MsgID 27, a read or a write, goes to the boiler as a WRITE with that value; the thermostat gets the ack with the value;
//  - MessageID56 / MessageID57 (:3135-3148, :3171-3184): a thermostat READ 56/57 becomes a WRITE of the SW=/SH= value
//    once after the command (INITSW / INITSH), which SW=/SH= set only when the boiler allows the write (MsgID 6
//    LB bit 0 dhwupdate / bit 1 maxchupdate, HotWaterTempOK :4181, HeatingTempOK :4208). A thermostat WRITE 56/57
//    already carries the value through the otOverrides table.
// --- otdRelayRw begin
static bool     otdOutsideSet = false;                 // OutsideTemp
static uint16_t otdOutsideF88 = 0;                     // outside1/outside2
static bool     otdInitSW = false, otdInitSH = false;  // INITSW / INITSH
static uint16_t otdMaxChSetF88 = 0;                    // maxchsetpoint1/2 (dhwsetpoint1/2: otdDhwSetF88, higher up)

static bool otdBoilerAllowsWrite(uint8_t ld6Bit) {     // MsgID 6 LB: bit 0 DHW setpoint, bit 1 max CH setpoint
  return otBoilerCacheValid[6] && (otBoilerCache[6] & ld6Bit) != 0;
}

static bool otdRelayRewrite(unsigned long frame, unsigned long &out) {
  const uint8_t type = (frame >> 28) & 0x07;
  const uint8_t id = (uint8_t)((frame >> 16) & 0xFF);
  if (type == 1) {                                     // WRITE_DATA: only 27, and only when the thermostat's value is another one
    if (id != 27 || !otdOutsideSet || (uint16_t)(frame & 0xFFFF) == otdOutsideF88) return false;
  } else if (type != 0) return false;                  // READ_DATA
  uint16_t v;
  if (id == 27 && otdOutsideSet) v = otdOutsideF88;
  else if (id == 56 && otdInitSW && otdDhwSetF88) { v = otdDhwSetF88; otdInitSW = false; }
  else if (id == 57 && otdInitSH && otdMaxChSetF88) { v = otdMaxChSetF88; otdInitSH = false; }
  else return false;
  out = (1UL << 28) | ((unsigned long)id << 16) | v;  // WRITE_DATA
  setOTParityBit(out);
  return true;
}
// --- otdRelayRw end

// ---------------------------------------------------------------------------
// clearWriteOverride — helper to clear both write cache and repeater override
// for a MsgID (used by TT=0, CS=0, etc.)
// ---------------------------------------------------------------------------
static void clearWriteOverride(uint8_t msgId) {
  clearOverride(msgId);
  otCmdDropPendingWrite(msgId);   // TASK-1992: its old value must not go out after the clear
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    if (otSchedule[i].isWrite && otSchedule[i].msgId == msgId) {
      otSchedule[i].valueSet = false;
      break;
    }
  }
}

// ---------------------------------------------------------------------------
// TT=/TC= remote-override state machine (TASK-466, ADR-223)
// ---------------------------------------------------------------------------
// Gateway mode: TT=/TC= is answer state only, like the PIC (gateway.asm SetSetPoint).
// The thermostat's READ of MsgID 9 is answered with the setpoint and its READ of
// MsgID 100 with the flags (otdRemoteOverrideReply). Nothing is written to the
// boiler: the thermostat's own WRITE 16 passes unchanged.
// Master mode, no thermostat served: TT=/TC= writes TrSet (MsgID 16) and the flags
// (MsgID 100) to the boiler through the write queue.
// Master mode, thermostat served: answer state only, as in gateway mode (TASK-3571, ADR-360).
//
// setRemoteOverride / clearRemoteOverride deliberately do NOT touch the
// TASK-442 CS/C2 expiry timestamps (otCSLastCommandMs / otC2LastCommandMs).
// TT/TC and CS/C2 are independent state machines.
// ---------------------------------------------------------------------------
// TASK-3571: the boiler side of a master-mode TT=/TC= (TASK-500): MsgID 16 (TrSet) and MsgID 100 (flags) through the queue.
// Both frames or none: with only MsgID 16 in the queue the command was answered Dropped while its override was in force.
// false when they do not fit: nothing is written or marked, the caller keeps its state and the command is refused.
static bool otdWriteRemoteOverride(OTRemoteOverrideMode mode, uint16_t f88) {
  if (!otCmdTakesBoth(16, 100)) {
    OTDDebugTln(F("OTD: TT/TC refused (queue full); state unchanged"));
    otdWriteRefused = true;
    return false;
  }
  // TASK-500 (1A-M1): "queue is the channel, no side-channels". The primary frame (MsgID 16, TrSet) first, unless a
  // MsgID 100 = 0 still waits: the new flags take that place, ahead of MsgID 16.
  enqueueWriteCommand(16, f88, mode == OT_OVERRIDE_TEMPORARY ? "TT" : "TC");
  // MsgID 100: low byte = priority bits.
  enqueueWriteCommand(100, otdOverrideFlagsData(mode == OT_OVERRIDE_TEMPORARY, otOverrideHB != 0), "OVR-flags");   // TASK-1750
  otRemoteOvrWritten = true;
  return true;
}

// TASK-3860: a clearing MsgID 100 = 0 frame, a one-shot WRITE_DATA and not a sticky override. otRemoteOvrWritten is true
// until the queue has taken it (the flags are at the boiler until then); otdRemoteWriteStep() tries this frame alone again.
static void otdQueueOverrideClear() {
  otRemoteOvrWritten = !otCmdEnqueue(OpenTherm::buildRequest(
    OpenThermMessageType::WRITE_DATA, static_cast<OpenThermMessageID>(100), 0));
}

// TASK-3571: undo the boiler writes of a master-mode TT=/TC= (the answer state is not touched).
// TASK-1751: TT=0 clears only what TT= set. A BS= or MQTT room_setpoint value on MsgID 16 goes back into the slot and
// is written at once (one WRITE 16, then the 15 s schedule), as TT= itself was: otherwise the boiler keeps the TT value
// (bench 09 .61 beta.341: no WRITE 16 for 360 s after TT=0). With no room value the writes stop; OpenTherm has no
// clear for MsgID 16, so the boiler keeps the last value it got.
static void otdReleaseRemoteWrites() {
  clearWriteOverride(16);
  if (otdRoom16CacheSet && !enqueueWriteCommand(16, otdRoom16CacheF88, "TT=0 room")) {
    updateWriteCache(16, otdRoom16CacheF88);   // queue full: the schedule sends it
    otdWriteRefused = false;                   // so a TT=0 is not refused: the override ends and both writes follow
  }
  if (otdRoom16OvrSet) setOverride(16, otdRoom16OvrF88);
  clearWriteOverride(100);
  otdQueueOverrideClear();
}

// TASK-3571: a thermostat appears while a master-mode override is written to the boiler (set while none was served). Drop the
// boiler writes (queued ones too: clearWriteOverride; room value back, one WRITE 100=0), keep the override as answer state and
// restart the accept counters so the release rule counts again after the next MsgID 9 answer. Called every pass of
// loopOTDirect() (loop task, the one writer of the override state, ADR-242). No command-queue flush: that stays for a mode
// change and GW=R (ADR-223). The other direction needs nothing: a lost thermostat clears the override (A3).
// An override that ended while the queue was full still owes the boiler its MsgID 100 = 0: that goes out here.
// --- otdRemoteWriteStep begin
static void otdRemoteWriteStep() {
  if (otCurrentMode != OTD_MODE_MASTER || !otRemoteOvrWritten) return;
  if (otRemoteOverride.mode == OT_OVERRIDE_NONE) {
    otdQueueOverrideClear();
  } else if (otdThermostatServed()) {
    otdReleaseRemoteWrites();
    otRemoteOverride.mismatchCount       = 0;
    otRemoteOverride.bAccepted           = false;
    otRemoteOverride.bMsgId9Answered     = false;
    otRemoteOverride.bHaveLastThermostat = false;
  }
}
// --- otdRemoteWriteStep end

static void setRemoteOverride(OTRemoteOverrideMode mode, float celsius) {
  // TASK-497 (4A-M1): cast through the canonical floatToF88 helper which
  // includes the -40..127 clamp formerly inlined here (TASK-495).
  uint16_t f88 = floatToF88(celsius);

  if (otCurrentMode == OTD_MODE_MASTER) {
    // TASK-3571: a served thermostat gets the override as answer state only (MsgID 9 / 100 reads); the boiler gets the
    // MsgID 16 / 100 writes only while no thermostat is served (TASK-500). A new set first undoes writes of an older one.
    if (otdThermostatServed()) {
      if (otRemoteOvrWritten) otdReleaseRemoteWrites();
    } else if (!otdWriteRemoteOverride(mode, f88)) {
      return;   // queue full: otRemoteOverride.* and state.otd.* stay untouched
    }
  }

  otRemoteOverride.mode               = mode;
  otRemoteOverride.f88Value           = f88;
  otRemoteOverride.setAtMs            = millis();
  otRemoteOverride.lastThermostatVal  = 0;       // value undefined until bHaveLastThermostat flips
  otRemoteOverride.bHaveLastThermostat = false;  // TASK-498 (1A-M2): reset history
  otRemoteOverride.mismatchCount      = 0;
  otRemoteOverride.bAccepted          = false;
  otRemoteOverride.bMsgId9Answered    = false;
  otRemoteOverrideClearPending        = false;
  state.otd.eOverrideMode             = mode;
  state.otd.iOverrideF88              = f88;
}

static void clearRemoteOverride() {
  const bool atBoiler = otRemoteOvrWritten && otRemoteOverride.mode != OT_OVERRIDE_NONE;   // not a clear that still waits for room
  otRemoteOverride.mode                = OT_OVERRIDE_NONE;
  otRemoteOverride.f88Value            = 0;
  otRemoteOverride.lastThermostatVal   = 0;
  otRemoteOverride.bHaveLastThermostat = false;  // TASK-498 (1A-M2)
  otRemoteOverride.mismatchCount       = 0;
  otRemoteOverride.bAccepted           = false;
  otRemoteOverride.bMsgId9Answered     = false;
  state.otd.eOverrideMode              = OT_OVERRIDE_NONE;
  state.otd.iOverrideF88               = 0;
  otRemoteOverrideClearPending         = true;   // TASK-1718

  // Gateway mode: answer state only. A BS= or MQTT room_setpoint override on MsgID 16 stays.
  if (otCurrentMode != OTD_MODE_MASTER) return;
  // TASK-3571: a master-mode override that was only answer state (a thermostat was served) wrote nothing to undo.
  if (atBoiler) otdReleaseRemoteWrites();
}

// TT=0 / TC=0 as a command. In master mode with nobody served it always sends one MsgID 100 = 0, also when no override is
// marked as written (ADR-360, TASK-3860): the first one can be lost on the wire, or the gateway restarted in between. MsgID 16
// is left alone then. After a release the frame waits in the queue already and is only replaced.
static void otdClearOverrideCommand() {
  clearRemoteOverride();
  if (otCurrentMode == OTD_MODE_MASTER && !otdThermostatServed()) otdQueueOverrideClear();
}

// Hook into the thermostat-side MsgID 16 inbound path (called from
// applyOverrides). Release rule of the PIC (gateway.asm roomsetptdiff),
// the same for TT and TC:
//   - frames count only after the gateway answered a MsgID 9 read with the override;
//   - a frame within OT_OVERRIDE_HONOR_DELTA_F88 of the override is a match and
//     marks the override accepted;
//   - before acceptance the OT_OVERRIDE_RELEASE_MISMATCHES-th mismatch releases it,
//     after acceptance the first mismatch does.
// A thermostat that never reads MsgID 9 never releases the override.
static void onThermostatMsgID16(uint8_t msgType, uint16_t f88) {
  // OT v4.2: thermostat-originated MsgID 16 frames are WRITE_DATA (type 1)
  // carrying TrSet. Other types (READ_DATA queries) carry no setpoint. Filter strictly.
  if (msgType != 1 /* WRITE_DATA */) return;

  uint32_t now = millis();
  otRemoteOverride.lastThermostatMs = now;
  otRemoteOverride.lastThermostatVal   = f88;
  otRemoteOverride.bHaveLastThermostat = true;

  if (otRemoteOverride.mode == OT_OVERRIDE_NONE) return;
  if (!otRemoteOverride.bMsgId9Answered) return;

  // f8.8 is two's-complement signed: sign-extend through int16_t before widening.
  int32_t signedDelta = (int32_t)(int16_t)f88 - (int32_t)(int16_t)otRemoteOverride.f88Value;
  uint32_t delta = (signedDelta < 0) ? (uint32_t)(-signedDelta) : (uint32_t)signedDelta;

  if (delta < OT_OVERRIDE_HONOR_DELTA_F88) {
    otRemoteOverride.bAccepted = true;
    return;
  }
  if (otRemoteOverride.bAccepted || ++otRemoteOverride.mismatchCount >= OT_OVERRIDE_RELEASE_MISMATCHES) {
    OTDDebugTln(F("OTD: TT/TC released (thermostat setpoint differs)"));
    clearRemoteOverride();
    controlBump();   // TASK-3852: no command ended it, so nothing else counts this
  }
}

// ---------------------------------------------------------------------------
// otdFlushCmdQueue — flush the command ring at a mode change or GW=R: a frame queued under the
// previous mode (a WRITE 16/100 from TT= in master mode) must not reach the boiler after the
// switch (ADR-223). The consumer applies the flush; frames queued after this point are kept.
// otCmdQueueHighWater stays: it is a diagnostic peak, not queue content.
// ---------------------------------------------------------------------------
static void otdFlushCmdQueue() {
  otdRrLeft = 0;   // TASK-3878: RR= is not repeated under another mode
  __atomic_store_n(&otCmdFlushHead, otCmdHead, __ATOMIC_RELAXED);
  __atomic_store_n(&otCmdFlushPending, true, __ATOMIC_RELEASE);
}

// ---------------------------------------------------------------------------
// resetTransientState — clear all transient state: GW=R, and a mode change into or out of master,
// loopback or bypass (applyOTDirectMode). Mirrors the PIC's reset clearing all RAM, except
// persisted settings. A switch between gateway and monitor keeps the state (TASK-1839).
// ---------------------------------------------------------------------------
static void resetTransientState() {
  otdFlushCmdQueue();
  // Operating mode overrides
  otOperModeDHW = 0;
  otOperModeCH1 = 0;
  otOperModeCH2 = 0;
  otOperModeWrite = false;   // TASK-1906
  // DHW push (TASK-1845)
  otdPushEnd();
  // PS=1 is not touched here: a GW= mode switch leaves HideReports alone on the PIC (gateway.asm:4690-4733);
  // only PS=0 and GW=R clear it (TASK-1800).
  // The thermostat's connection is not touched (TASK-1728): it is a fact of the bus, not a command. Clearing otThermostatSeen
  // here stopped checkThermostatTimeout(), so bThermostatConnected stayed true for a thermostat that was gone, and gateway
  // mode then never sent a frame of its own again.
  // Force all schedule entries to poll immediately on next cycle
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    otSchedule[i].lastSentMs = 0;
  }
  // Status bit overrides (non-persisted) — reset to CH enable only (boot default)
  otDHWBlocking = false;
  otCoolingEnable = true;      // TASK-1833: PIC CoolModeOff/CH2ModeOff clear at reset
  otCH2Enable = true;
  otMasterStatusFlags = 0x01;  // CH enable only; summer mode re-applied below if persisted
  otChModeOff = false;         // PIC boots with CHModeOff clear
  if (settings.otd.bSummerMode) otMasterStatusFlags |= 0x20;
  // DHW override
  otDHWOverride = 0xFF;  // auto
  // 3-strike unknown counters
  memset(otUnknownCounters, 0, sizeof(otUnknownCounters));
  // Clear all schedule disable flags (re-enable all MsgIDs)
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    otSchedule[i].disabled = false;
  }
  // Clear unknown ID list
  otUnknownIdCount = 0;
  // Clear response overrides
  for (uint8_t i = 0; i < OT_RESPONSE_OVERRIDE_MAX; i++) {
    otResponseOverrides[i].active = false;
  }
  // Clear write caches (stop periodic writes)
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
    otSchedule[i].valueSet = false;
  }
  // Clear repeater overrides
  for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) {
    otOverrides[i].active = false;
  }
  // TASK-466: clear TT/TC remote-override state machine. Mirrors PIC
  // behaviour where a hardware reset wipes setpoint1/2 + OverrideReq.
  otRemoteOverride.mode                = OT_OVERRIDE_NONE;
  otRemoteOverrideClearPending         = false;
  otRemoteOvrWritten                   = false;   // TASK-3571
  otRemoteOverride.f88Value            = 0;
  otRemoteOverride.mismatchCount       = 0;
  otRemoteOverride.bAccepted           = false;
  otRemoteOverride.bMsgId9Answered     = false;
  otRemoteOverride.lastThermostatVal   = 0;
  otRemoteOverride.bHaveLastThermostat = false;  // TASK-498 (1A-M2)
  state.otd.eOverrideMode              = OT_OVERRIDE_NONE;
  state.otd.iOverrideF88               = 0;
  // Clear response modifiers
  clearAllResponseModifiers();
  // BS= fake room setpoint — clear on reset
  otFakeRoomSetpoint = 0.0f;
  otdRoom16CacheSet = false;   // TASK-1751
  otdRoom16OvrSet   = false;
  // TASK-1807: the boiler value cache holds only answers given after the reset. A synthetic loopback answer or one
  // from a boiler that has since gone kept otDirectBoilerPresent() and otIsVentSlave() true across GW=R and a switch
  // into or out of master, loopback or bypass. A gateway <-> monitor switch does not come here (TASK-1839).
  memset(otBoilerCache, 0, sizeof(otBoilerCache));
  memset(otBoilerCacheValid, 0, sizeof(otBoilerCacheValid));
  otdMsgId3FromBoiler = false;
}

// Between gateway and monitor the command state stays (TASK-1839); every other mode change clears it.
static bool otdModeKeepsState(OTDirectMode from, OTDirectMode to) {
  return (from == OTD_MODE_GATEWAY && to == OTD_MODE_MONITOR) || (from == OTD_MODE_MONITOR && to == OTD_MODE_GATEWAY);
}

// ---------------------------------------------------------------------------
// applyOTDirectMode — switch operating mode with hardware reconfiguration, in RAM only.
// The boot auto-detect uses it directly, so the mode it picks is decided again on every
// boot (TASK-1694). setOTDirectMode() below also persists the mode for user changes.
// ---------------------------------------------------------------------------
// keepState: only for a switch the firmware makes itself (otdFollowLateThermostat). The stored mode cannot tell that apart in
// here: a mode saved on the settings page is stored before the switch runs.
static void applyOTDirectMode(OTDirectMode newMode, bool keepState) {
  // TASK-1839 (Robert, DM 1570230662743592961, answer A to 1570229987825418384): a real switch between
  // gateway and monitor keeps all command state, as on the PIC (SetGatewayMode only switches the
  // comparators, gateway.asm 6.8 :4729-4774); only the queue is flushed (ADR-223). A CS= keeps its
  // expiry clock (loopOTDirect, every mode). Monitor mode applies none of it (transparent relay, no
  // own frames). The PIC has no master, loopback or bypass mode; a switch into or out of one of
  // those still clears the transient state.
  if (otdModeKeepsState(otCurrentMode, newMode)) otdFlushCmdQueue();
  else if (!keepState) resetTransientState();
  const bool modeChanged = newMode != otCurrentMode;
  otCurrentMode  = newMode;
  if (modeChanged) controlBump();

  switch (newMode) {
    case OTD_MODE_BYPASS:
#if HAS_BYPASS_RELAY
      digitalWrite(PIN_BYPASS_RELAY, HIGH);
      OTDDebugTln(F("OTD: mode -> bypass (thermostat direct to boiler)"));
      sendWebSocketJSON("{\"type\":\"status\",\"msg\":\"OTDirect: mode bypass\"}");
#endif
      break;

    case OTD_MODE_GATEWAY:
#if HAS_BYPASS_RELAY
      digitalWrite(PIN_BYPASS_RELAY, LOW);
#endif
      // Ensure slave interface is running (may have been stopped in master mode)
      otSlave.begin(slaveISR, handleSlaveRequest);
      otdEnableRmtTx(otSlave);
      OTDDebugTln(F("OTD: mode -> gateway (OT-direct active, overrides enabled)"));
      sendWebSocketJSON("{\"type\":\"status\",\"msg\":\"OTDirect: mode gateway\"}");
      break;

    case OTD_MODE_MONITOR:
#if HAS_BYPASS_RELAY
      digitalWrite(PIN_BYPASS_RELAY, LOW);
#endif
      // Ensure slave interface is running (may have been stopped in master mode)
      otSlave.begin(slaveISR, handleSlaveRequest);
      otdEnableRmtTx(otSlave);
      OTDDebugTln(F("OTD: mode -> monitor (transparent pass-through)"));
      sendWebSocketJSON("{\"type\":\"status\",\"msg\":\"OTDirect: mode monitor\"}");
      break;

    case OTD_MODE_MASTER:
#if HAS_BYPASS_RELAY
      digitalWrite(PIN_BYPASS_RELAY, LOW);
#endif
      // Start or stop slave interface based on bEnableSlave setting
      if (settings.otd.bEnableSlave) {
        otSlave.begin(slaveISR, handleSlaveRequest);
        otdEnableRmtTx(otSlave);
        OTDDebugTln(F("OTD: mode -> master (slave enabled for thermostat)"));
      } else {
        otSlave.end();
        OTDDebugTln(F("OTD: mode -> master (pure standalone, no slave)"));
      }
      sendWebSocketJSON("{\"type\":\"status\",\"msg\":\"OTDirect: mode master\"}");
      break;

    case OTD_MODE_LOOPBACK:
#if HAS_BYPASS_RELAY
      digitalWrite(PIN_BYPASS_RELAY, LOW);
#endif
      OTDDebugTln(F("OTD: mode -> loopback (simulated boiler responses)"));
      sendWebSocketJSON("{\"type\":\"status\",\"msg\":\"OTDirect: mode loopback\"}");
      break;
  }

}

// otdFollowLateThermostat (TASK-1728): master mode runs, chosen by the boot auto-detect or by the user, and a valid
// thermostat frame is pending. Switch to gateway mode before master mode handles that frame: the frame stays pending and
// is relayed, and a first WRITE of MsgID 1 does not become a CS= override. The user's command state, the
// queued commands (RR=, TP=, the MsgID 99 of HW=P live only there) and the boiler cache stay.
// The stored mode is not changed, so the next boot starts from it again. A mode saved a moment ago is applied after this, at
// the head of a later pass, by the rule of otdModeToRun(). Loop task only.
static void otdFollowLateThermostat() {
  if (!IS_MASTER_MODE()) return;
  OTDDebugTln(F("OTD: thermostat appeared after boot, following it in gateway mode"));
  if (otRemoteOvrWritten && otRemoteOverride.mode != OT_OVERRIDE_NONE) {
    // A TT=/TC= written to the boiler becomes answer state. The release queues MsgID 16 and 100 again; both are dropped,
    // because gateway mode writes neither for an override (ADR-223).
    otdReleaseRemoteWrites();
    otCmdDropPendingWrite(16);
    otRemoteOverride.mismatchCount       = 0;
    otRemoteOverride.bAccepted           = false;
    otRemoteOverride.bMsgId9Answered     = false;
    otRemoteOverride.bHaveLastThermostat = false;
  }
  // TASK-3860: nothing for MsgID 100 goes out after the switch (ADR-376), also not the clear of a TT=0 from just before this
  // frame, whether it waits in the queue or still for room in it.
  otCmdDropPendingWrite(100);
  otRemoteOvrWritten = false;
  applyOTDirectMode(OTD_MODE_GATEWAY, true);
}

// otdModeToRun (TASK-1728): the mode that runs for a mode the user chose. Master mode is for a gateway without a thermostat:
// while one is served the choice is only stored and gateway mode runs, else the change would clear all command state and the
// next thermostat frame would switch back. With OTDenableslave off master mode closes the thermostat port, so it is applied.
static OTDirectMode otdModeToRun(OTDirectMode chosen) {
  return (chosen == OTD_MODE_MASTER && settings.otd.bEnableSlave && otdThermostatServed()) ? OTD_MODE_GATEWAY : chosen;
}

// otdApplyChosenMode (TASK-3775): a mode the user chose, on the settings page or with GW=/REST. A switch into or out of master,
// loopback or bypass clears the running state; what is stored (HW, SW, SH, UI, VS) is applied again, as after a boot, else it
// was gone until the next restart. Not in applyOTDirectMode(): the boot calls that before its own restore, so SW and SH would go
// out twice.
static void otdApplyChosenMode(OTDirectMode newMode) {
  const bool kept = otdModeKeepsState(otCurrentMode, newMode);
  applyOTDirectMode(newMode);
  if (!kept) otdRestoreStored();
}

// setOTDirectMode — a mode change chosen by the user (command, REST): apply it and persist it
// via the public updateSetting() API, which handles the dirty flag and the debounce timer.
static void setOTDirectMode(OTDirectMode newMode) {
  // TASK-1839 (PIC 6.8 parity audit N7): a GW= for the mode already running changes nothing, as on the PIC
  // (SetGatewayMode only switches the comparators and saves the mode: gateway.asm 6.8 :4729-4747, :4749-4774).
  // Before, every GW= reset the transient state, so a client sending PS=0;GW=1 lost CS, HW, MM, SR= and UI=.
  // The setting is still written: after a boot auto-detect the running mode and the stored one can differ.
  const OTDirectMode run = otdModeToRun(newMode);
  if (run != otCurrentMode) otdApplyChosenMode(run);
  char modeBuf[4];
  snprintf_P(modeBuf, sizeof(modeBuf), PSTR("%d"), (int)newMode);
  updateSetting("OTDmode", modeBuf);
}

// --- otdOwnFirstFrameMs begin
// When the gateway itself first spoke to the boiler since the boot, in ms on the clock of millis(); 0 = not yet, or a thermostat is served.
// Always 0 on a PIC board: OT-Direct sends nothing there.
uint32_t otdOwnFirstFrameMs() { return otdThermostatServed() ? 0 : otdOwnFirstMs; }
// --- otdOwnFirstFrameMs end

// ---------------------------------------------------------------------------
// checkThermostatTimeout — detect thermostat disconnect and apply setback
// Called once per second from loopOTDirect().
// ---------------------------------------------------------------------------
static void checkThermostatTimeout() {
  // TASK-1850: the PIC's own lines on loss and return (gateway.asm 6.8 TDisconnect/TConnect), to port 25238 and
  // processOT() like every PIC line. At boot a present thermostat gets no line, as on the PIC.
  static uint8_t picLineState = 0;   // 0 boot, 1 connected, 2 disconnected (reported)
  auto picLine = [](PGM_P text, bool toBridge) {
    char buf[32];
    strlcpy_P(buf, text, sizeof(buf));
    const size_t n = strlen(buf);
    if (toBridge) otDirectBridgeWriteLine(buf, n);
    processOT(buf, (int)n);
  };
  // TASK-1802 bug 9 (Robert 2026-11-15: A): the thermostat counts as lost after about 3 s without a frame, so the
  // boiler gets the gateway's own frames within seconds; the old 30 s setback-timeout setting left it without frames
  // that long. A thermostat sends at least every 1.15 s (spec v4.2 :1101), so 3 s is two to three missed frames. The PIC
  // sees the open line within tens of ms (gateway.asm 6.6 CheckThermostat :1728-1816); OT-Direct has no line sense.
  static constexpr uint32_t timeoutMs = 3000;

  // No frame ever received: nothing to time out, but the PIC reports it once. The PIC does so tens of ms after its own
  // reset (RAM cleared, so NoThermostat = 0 and the first CheckThermostat on an open line runs Disconnect: gateway.asm
  // 6.6 :1175-1185, :1741-1773), long before any port 25238 client can exist. Here loopOTDirect() starts after the
  // network, so the same line would land ~19 s after boot inside a client's connect handshake (pyotgw takes it as the
  // PS=1 answer, TASK-1999). So this boot line goes to processOT() only (the event, as handlePICStatusToken() makes it
  // on a PIC), not to the bridge; every later transition goes to both.
  if (!otThermostatSeen) {
    if (picLineState == 0 && millis() > timeoutMs) { picLineState = 2; picLine(PSTR("Thermostat disconnected"), false); }
    return;
  }

  uint32_t elapsed = millis() - otLastThermostatMs;

  if (elapsed >= timeoutMs) {
    if (picLineState != 2) { picLineState = 2; picLine(PSTR("Thermostat disconnected"), true); }
    // Thermostat disconnected
    if (state.otd.bThermostatConnected) {
      state.otd.bThermostatConnected = false;
      otdForgetThermostatWrites();   // TASK-1707: standalone writes its own values again
      // TASK-1804 A3: the PIC forgets a TT=/TC= override with the thermostat (Disconnect, gateway.asm 6.8 :1786-1788)
      if (otRemoteOverride.mode != OT_OVERRIDE_NONE) {
        clearRemoteOverride();
        controlBump();   // TASK-3852: the thermostat took the override with it
      }
      OTDDebugTf(PSTR("OTD: thermostat disconnected (no frame for %lus)\r\n"),
              elapsed / 1000UL);
      sendWebSocketJSON("{\"type\":\"status\",\"msg\":\"OTDirect: disconnected\"}");
    }
    // TASK-1806 (Robert 2026-11-11, "Like the PIC"): no setback flow setpoint. The gateway's own frames carry CH off
    // and no TSet unless a CS= is in force (buildStatusRequest), as the PIC's standalone frames (gateway.asm 6.6
    // Disconnect :1770-1789, readstatus :2712-2742, MessageID1 :2796-2820).
  } else {
    if (picLineState == 2) picLine(PSTR("Thermostat connected"), true);   // independent of the setback
    picLineState = 1;
    // The return is reported on the transition, as the setback release did before (it ran on every return in gateway
    // mode with the default FS on).
    if (!state.otd.bThermostatConnected) {
      OTDDebugTln(F("OTD: thermostat reconnected"));
      sendWebSocketJSON("{\"type\":\"status\",\"msg\":\"OTDirect: connected\"}");
    }
    state.otd.bThermostatConnected = true;
  }
}

// ---------------------------------------------------------------------------
// handleMasterModeSlaveFrame — respond to thermostat as if we ARE the boiler.
// In master mode (standalone), the gateway is the sole OT master. If a
// thermostat is connected anyway (or reconnects), we respond with cached
// boiler values from OTcurrentSystemState so the thermostat sees valid data.
// ---------------------------------------------------------------------------
// Helper: build an OT response frame with parity (no library buildResponse needed)
// type: 4=READ_ACK, 5=WRITE_ACK, 6=DATA_INVALID, 7=UNKNOWN_DATAID
static unsigned long buildOTResponse(uint8_t type, uint8_t msgId, uint16_t data) {
  unsigned long resp = ((unsigned long)type << 28) | ((unsigned long)msgId << 16) | data;
  setOTParityBit(resp);
  return resp;
}

static void handleMasterModeSlaveFrame(unsigned long frame) {
  // TASK-1807: while the boiler is offline (its last MsgID 0 failed) the thermostat gets no answer, as from a
  // boiler that is gone, instead of READ_ACKs with its last cached status (flame on, CH active). The frame is
  // still logged. Offline ends at the next good MsgID 0, about 1 s later (TASK-1802).
  if (!state.otBus.bOnline) { bridgeFrameToParser('T', frame); return; }

  uint8_t msgId = (frame >> 16) & 0xFF;
  uint8_t msgType = (frame >> 28) & 0x07;

  unsigned long response;

  if (msgType == 0) {
    // READ_DATA: respond with the cached boiler value. The cache holds data-ids
    // 0-127 only (otBoilerCacheStore), so an OEM id 128-255 is always unknown.
    // TASK-1808 (ADR-066, spec v4.2 4.3): an id without a cached value yet is answered
    // Data-Invalid ("supported, no value now"); Unknown-DataID only when the boiler's
    // last answer for it was Unknown-DataID (otUnknownCounters, cleared by any other answer).
    if (msgId >= sizeof(otBoilerCacheValid)) {
      response = buildOTResponse(7, msgId, 0);  // 7 = UNKNOWN_DATAID
    } else if (otBoilerCacheValid[msgId]) {
      response = buildOTResponse(4, msgId, otBoilerCache[msgId]);  // 4 = READ_ACK
    } else if (getUnknownCount(msgId) > 0) {
      response = buildOTResponse(7, msgId, 0);  // 7 = UNKNOWN_DATAID (the boiler said so)
    } else {
      response = buildOTResponse(6, msgId, 0);  // 6 = DATA_INVALID (not polled yet)
    }
    // TASK-3571 (Robert, interactive 2026-12-18 12:29: "2.0.0: opties werken in master"): a served thermostat learns about a
    // TT=/TC= override as it does in gateway mode (replyToThermostat): MsgID 9 / 100 answer the override, a boiler
    // Data-Invalid / Unknown-DataID on them becomes READ_ACK 0, the first MsgID 9 read after a clear answers 0 once.
    // This is how SAT's pushed setpoint shows on the thermostat in master mode.
    response = otdRemoteOverrideReply(response, otRemoteOverride.mode != OT_OVERRIDE_NONE,
                                      otRemoteOverride.f88Value,
                                      otdOverrideFlagsData(otRemoteOverride.mode == OT_OVERRIDE_TEMPORARY, otOverrideHB != 0),
                                      otRemoteOverrideClearPending);
    // ADR-223: the release rule counts thermostat MsgID 16 frames only after this answer.
    if (otRemoteOverride.mode != OT_OVERRIDE_NONE && msgId == 9 && ((response >> 28) & 0x07) == 4) {
      otRemoteOverride.bMsgId9Answered = true;
    }
  }
  else if (msgType == 1) {
    // WRITE_DATA — accept and echo back as WRITE_ACK
    uint16_t dataVal = frame & 0xFFFF;
    response = buildOTResponse(5, msgId, dataVal);  // 5 = WRITE_ACK
    // Apply thermostat's TSet as our write cache so scheduler sends it to boiler.
    // TASK-1150: not while SAT owns the control setpoint — a thermostat writing MsgID 1
    // in master mode would otherwise silently replace SAT's setpoint. The WRITE_ACK is
    // still echoed above so the thermostat sees a well-formed exchange. A write of MsgID 1 > 0
    // sets the CS override, which enables CH in buildStatusRequest().
    // TASK-1811 (Robert 2026-11-11, "Expiry + TSet=0 respected"): the thermostat's TSet gets the CS
    // expiry window (OT_CSC2_EXPIRY_MS) whatever its value, so a thermostat that goes silent never
    // leaves a stuck setpoint; the below-8 permanence of a user CS= (otdCsc2ExpiryStamp, TASK-1917)
    // does not apply to a thermostat write. A TSet of 0 releases the override like CS=0.
    if (msgId == 1 && !satOwnsControlSetpoint()) {
      if (dataVal == 0) {
        clearWriteOverride(1);
        otCSLastCommandMs = 0;
      } else {
        setOverride(1, dataVal);
        updateWriteCache(1, dataVal);
        uint32_t now = millis();
        otCSLastCommandMs = now == 0 ? 1 : now;   // always expires: not otdCsc2ExpiryStamp()
      }
    }
    // Apply thermostat's room setpoint
    if (msgId == 16) {
      updateWriteCache(16, dataVal);
      onThermostatMsgID16(msgType, dataVal);   // TASK-3571: the PIC release rule (accept / release the TT=/TC= override), as in gateway mode
    }
    // Apply thermostat's room temperature
    if (msgId == 24) {
      updateWriteCache(24, dataVal);
    }
  }
  else {
    // Anything else — respond UNKNOWN_DATAID
    response = buildOTResponse(7, msgId, 0);  // 7 = UNKNOWN_DATAID
  }

  // Bridge the thermostat frame + our response for logging
  bridgeFrameToParser('T', frame);
  bridgeFrameToParser('A', response);
  otdSendReply(response);
}

// ---------------------------------------------------------------------------
// Response-path modifier functions (struct/array declared at top of file)
// ---------------------------------------------------------------------------
static void setResponseModifier(uint8_t msgId, uint16_t value) {
  // Find existing or free slot
  int8_t slot = -1;
  for (uint8_t i = 0; i < OT_RESPONSE_MODIFY_MAX; i++) {
    if (otResponseModifiers[i].active && otResponseModifiers[i].msgId == msgId) {
      slot = i; break;
    }
  }
  if (slot < 0) {
    for (uint8_t i = 0; i < OT_RESPONSE_MODIFY_MAX; i++) {
      if (!otResponseModifiers[i].active) { slot = i; break; }
    }
  }
  if (slot < 0) return;  // table full
  otResponseModifiers[slot].msgId = msgId;
  otResponseModifiers[slot].value = value;
  otResponseModifiers[slot].active = true;
}

static void clearResponseModifier(uint8_t msgId) {
  for (uint8_t i = 0; i < OT_RESPONSE_MODIFY_MAX; i++) {
    if (otResponseModifiers[i].active && otResponseModifiers[i].msgId == msgId) {
      otResponseModifiers[i].active = false;
      return;
    }
  }
}
static void clearAllResponseModifiers() {
  for (uint8_t i = 0; i < OT_RESPONSE_MODIFY_MAX; i++) otResponseModifiers[i].active = false;
}

// Apply response-path modifications to a boiler response frame before
// forwarding to thermostat. Returns the (potentially modified) frame.
static unsigned long applyResponseModifiers(unsigned long response) {
  uint8_t msgId = (response >> 16) & 0xFF;
  for (uint8_t i = 0; i < OT_RESPONSE_MODIFY_MAX; i++) {
    if (otResponseModifiers[i].active && otResponseModifiers[i].msgId == msgId) {
      response = (response & 0xFFFF0000UL) | otResponseModifiers[i].value;
      setOTParityBit(response);
      break;
    }
  }
  return response;
}

// TASK-1842, TASK-1859: the PIC 6.8 number parsers (gateway.asm, repo 770aa45) as f8.8 values, so a command
// stores the same two bytes the PIC stores.
//   GetFloat :5118-5185: an optional '-' or '+', an integer part of 0-255 (GetDecimal :5045-5069: no digit = SE,
//     above 255 = OR), then only a '.' and digits (anything else SE). The first two fraction digits are kept, the
//     third rounds (:5138-5159), further digits are checked but ignored. The hundredths become 1/256 steps
//     (Divide100 :5211-5225, carry into the integer at 100) rounded UP when not exact (:5172-5175, "the honeywell
//     thermostat always rounds down"). A negative value inverts the integer byte and takes 100 - hundredths, or
//     adds 1 to the inverted byte when there is no fraction (:5160-5167, :5183-5184). The bytes wrap as on the PIC.
//   GetPosFloat :5114-5117: a '-' is not a sign, so it reaches GetDecimal and is SE.
//   GetPercent :5099-5112: GetPosFloat, then above 100.00 is OR. Parse errors and the range error differ for
//     CL= (SetCoolLevel :4454-4462 clears on a parse error, answers OR on the range error): *parseErr tells them apart.
// Returns nullptr on success, else the PIC error code.
// TASK-1804 B8: the PIC GetDecimalArg (gateway.asm 6.6 :5002-5025): the first character must be a digit (else SE),
// digits are read up to the first non-digit (the rest is not checked here; a caller that wants the end checks
// it itself, as SetPrioMessage does), and a value above 255 is OR.
// --- otdPicDecimal begin
static const char* otdPicDecimalArg(const char* s, uint8_t &out, const char** end = nullptr) {
  if (!isdigit((unsigned char)*s)) return "SE";
  unsigned v = 0;
  while (isdigit((unsigned char)*s)) {
    v = v * 10 + (unsigned)(*s - '0');
    if (v > 255) return "OR";
    s++;
  }
  out = (uint8_t)v;
  if (end) *end = s;   // the first character after the number
  return nullptr;
}
// TASK-3876: the Data-ID of UI=, KI=, CR=, CM=, AA=, DA= and of the REST overrides: the number, its range, then the end of the
// text, in the order of the PIC. With atoi() "abc" was 0, "5x" was 5 and 261 was 5, so a typing error changed another Data-ID.
const char* otdPicDataIdArg(const char* s, uint8_t lowest, uint8_t &id) {
  const char* end = nullptr;
  uint8_t n = 0;
  if (const char* err = otdPicDecimalArg(s, n, &end)) return err;
  if (n < lowest || n > 127) return "BV";
  if (*end) return "SE";
  id = n;
  return nullptr;
}
// --- otdPicDecimal end
// --- otdPicFloat begin
// uint8_t, not an enum: the Arduino prototype generator puts the prototype above any type declared in this file.
static constexpr uint8_t OTD_PIC_FLOAT = 0, OTD_PIC_POSFLOAT = 1, OTD_PIC_PERCENT = 2;

static const char* otdPicFloatF88(const char* s, uint8_t kind, uint16_t &out, bool* parseErr = nullptr) {
  if (parseErr) *parseErr = true;
  bool neg = false;
  if (*s == '-' && kind == OTD_PIC_FLOAT) { neg = true; s++; }
  else if (*s == '+') s++;
  if (*s < '0' || *s > '9') return "SE";
  unsigned ip = 0;
  while (*s >= '0' && *s <= '9') { ip = ip * 10 + (unsigned)(*s - '0'); if (ip > 255) return "OR"; s++; }
  unsigned h = 0;
  if (*s == '.') {
    s++;
    for (uint8_t n = 0; *s; s++) {
      if (*s < '0' || *s > '9') return "SE";
      if (n == 0) h = (unsigned)(*s - '0') * 10;       // tenths (Multiply10, :5144-5145)
      else if (n == 1) h += (unsigned)(*s - '0');      // hundredths
      else if (n == 2 && *s >= '5') h++;               // the third digit rounds
      if (n < 3) n++;
    }
  } else if (*s) {
    return "SE";
  }
  uint8_t hi = (uint8_t)ip;
  if (neg) {
    hi = (uint8_t)~hi;                                // comf temp
    if (h == 0) hi++;                                 // GetFloatNegInt
    else h = 100 - h;
  }
  if (h >= 100) { hi++; h -= 100; }                   // Divide100 carry
  const unsigned frac = (h * 256u + 99u) / 100u;      // round up when not exact
  if (parseErr) *parseErr = false;
  if (kind == OTD_PIC_PERCENT && (hi > 100 || (hi == 100 && frac > 0))) return "OR";   // above 100.00
  out = (uint16_t)((hi << 8) | frac);
  return nullptr;
}

// TASK-1957: the commands that parse an empty value like the PIC: GetPercent/GetPosFloat/GetFloat refuse it with SE
// (CS=, C2=, BS=, CC=, RT=, TT=, TC=, SB=, SW=, SH=; tests/command-4.stc 'CS=' -> SE), and OT=, MM=, CL= clear on
// it (ClrOutsideT :4263, ClrMaxModLevel :4806, ClrCoolLevel :4463: "XX: -").
// TASK-3876: also the commands that start with a decimal number (GetDecimalArg, gateway.asm 6.8:5044): AA=, DA=, UI=, KI=, CR=, TP=, and CM=.
static inline bool otdPicBareValueCmd(char c0, char c1) {
  switch (c0) {
    case 'A': return c1 == 'A';
    case 'C': return c1 == 'S' || c1 == '2' || c1 == 'C' || c1 == 'L' || c1 == 'R' || c1 == 'M';
    case 'D': return c1 == 'A';
    case 'K': case 'U': return c1 == 'I';
    case 'B': return c1 == 'S';
    case 'R': return c1 == 'T';
    case 'T': return c1 == 'T' || c1 == 'C' || c1 == 'P';
    case 'S': return c1 == 'B' || c1 == 'W' || c1 == 'H';
    case 'O': return c1 == 'T';
    case 'M': return c1 == 'M';
    default:  return false;
  }
}

static inline const char* otdPicPercentF88(const char* s, uint16_t &out) {
  return otdPicFloatF88(s, OTD_PIC_PERCENT, out);
}

// The PIC's CommandFloat reply, PrintSigned :2043-2064: a negative value is negated and gets a '-'; a fraction
// byte of 0xFF prints as the next integer; else the hundredths are frac * 100 / 256, rounded half up (float2
// bit 7). Two decimals, no leading zeros on the integer.
static void otdPicPrintF88(uint16_t f88, char* buf, size_t len) {
  const bool neg = (f88 & 0x8000u) != 0;
  if (neg) f88 = (uint16_t)(0u - f88);
  unsigned hi = f88 >> 8, lo = f88 & 0xFFu;
  if (lo == 0xFFu) { hi = (hi + 1u) & 0xFFu; lo = 0; }
  const unsigned p = lo * 100u;
  const unsigned hund = (p >> 8) + ((p & 0x80u) ? 1u : 0u);
  snprintf_P(buf, len, PSTR("%s%u.%02u"), neg ? "-" : "", hi, hund);
}
// --- otdPicFloat end

// TASK-1761: every OT-Direct state change runs on the loop task. A command from another task (the REST and
// settings handlers run on async_tcp) is copied into this ring in arrival order and run by otdCmdTextDrain():
// from loopOTDirect() between frames (no master request in flight, like the TASK-1702 pending mode), and by
// addCommandToQueue()/sendPICSerial() on the loop task before their own command, so a loop-task command never
// overtakes an older queued one (otdCmdTextMustWait() makes it queue too while a request is in flight).
// 8 slots, one kept free to tell full from empty: 7 commands. Several producers: the portMUX guards head and
// tail; one consumer, the loop task.
// --- otdCmdTextRing begin
struct OtdCmdText { uint8_t len; bool satOwn; bool bridge; char text[PIC_CMD_MAX_LEN + 1]; };   // bridge: the line came from port 25238 (ADR-302 decision 8)
static constexpr uint8_t OTD_CMD_TEXT_SLOTS = 8;
static OtdCmdText otdCmdText[OTD_CMD_TEXT_SLOTS];
static uint8_t otdCmdTextHead = 0;   // next slot to write
static uint8_t otdCmdTextTail = 0;   // next slot to read
static uint32_t otdCmdTextDropped = 0;
static portMUX_TYPE otdCmdTextMux = portMUX_INITIALIZER_UNLOCKED;

bool otdCmdTextPush(const char* buf, int len, bool satOwn) {
  if (buf == nullptr || len <= 0 || len > PIC_CMD_MAX_LEN) return false;
  bool ok = false;
  portENTER_CRITICAL(&otdCmdTextMux);
  const uint8_t next = (uint8_t)((otdCmdTextHead + 1) % OTD_CMD_TEXT_SLOTS);
  if (next != otdCmdTextTail) {
    OtdCmdText& e = otdCmdText[otdCmdTextHead];
    memcpy(e.text, buf, (size_t)len);
    e.text[len] = '\0';
    e.len = (uint8_t)len;
    e.satOwn = satOwn;
    e.bridge = otdBridgeLine;   // set by handleOTDirectBridgeStream() around sendPICSerial(); the drain runs later, when the flag is gone
    otdCmdTextHead = next;
    ok = true;
  } else {
    otdCmdTextDropped++;
    state.otd.iCmdRingDropped++;   // TASK-1966: shown in /api/v2/device/info
  }
  portEXIT_CRITICAL(&otdCmdTextMux);
  return ok;
}

// The pop lives inside the drain: a function with an OtdCmdText parameter would get an Arduino-generated prototype
// above the struct (test_ino_prototype_hoisting).
void otdCmdTextDrain() {
  OtdCmdText c;
  for (;;) {
    bool ok = false;
    portENTER_CRITICAL(&otdCmdTextMux);
    if (otdCmdTextTail != otdCmdTextHead) {
      c = otdCmdText[otdCmdTextTail];
      otdCmdTextTail = (uint8_t)((otdCmdTextTail + 1) % OTD_CMD_TEXT_SLOTS);
      ok = true;
    }
    portEXIT_CRITICAL(&otdCmdTextMux);
    if (!ok) break;
    // The bridge flag is per entry: a drain called from the bridge path (flag on) must not mark an older REST command as bridge.
    const bool prevBridge = otdBridgeLine;
    otdBridgeLine = c.bridge;
    const bool accepted = handleOTDirectCommand(c.text, c.len, c.satOwn);   // outside the lock: the handler can take its own locks
    otdBridgeLine = prevBridge;
    if (accepted) {
      otOverrideNoteCommand(c.text, c.len);   // TASK-3033: only an accepted command is noted
      if (!(c.text[0] == 'P' && (c.text[1] == 'R' || c.text[1] == 'M'))) clearCommandDropped();   // TASK-3904
    } else if (!c.bridge && !c.satOwn) {
      reportCommandDropped(c.text);   // TASK-3904: REST/MQTT command refused when it ran
    }
  }
}

// A queued command (a GW=R or GW= from REST) must not run while a master request is in flight: GW= calls
// setOTDirectMode() at once, not through the TASK-1702 pending mode. So while commands wait and a request is in
// flight, a loop-task command queues behind them too (the order stays; it answers Queued instead of Sent/Dropped,
// as a command to the PIC does). Loop task only.
bool otdCmdTextMustWait() {
  portENTER_CRITICAL(&otdCmdTextMux);
  const bool queued = otdCmdTextHead != otdCmdTextTail;
  portEXIT_CRITICAL(&otdCmdTextMux);
  return queued && otMasterRequestActive;
}
// --- otdCmdTextRing end

// ---------------------------------------------------------------------------
// handleOTDirectCommand — translate PIC-style commands to OT frames
// Called from sendPICSerial() when HAS_DIRECT_OT is enabled.
//
// Full PIC command emulation: all commands that the PIC firmware supports
// are handled here — either translated to OpenTherm frames, applied to
// local state, or acknowledged with a valid response.
// ---------------------------------------------------------------------------
// TASK-1836: the commands whose state the PIC keeps in EEPROM (SaveConfig: HW gateway.asm:4408,
// SW/SH :4187-4188 and :4214-4215, IT/OH :4959-4965, UI/KI :4900-4905, SM, SB, MI, FS) write it to
// settings.otd and mark the settings dirty; the deferred flush writes settings.ini, and
// otdRestorePersistedCommands() applies it again at boot (the PIC restores it at reset, :1205-1240,
// :1298-1324). A value that did not change marks nothing.
// --- otdPersist begin
static void otdPersistBool(bool &field, bool v) {
  if (field != v) { field = v; settingsMarkDirty(); }
}
static void otdPersistFloat(float &field, float v) {
  if (field != v) { field = v; settingsMarkDirty(); }
}
static void otdPersistU16(uint16_t &field, uint16_t v) {
  if (field != v) { field = v; settingsMarkDirty(); }
}
// HW=0, 1 or A (any other character). HW=P is a one-off push and leaves the stored state (gateway.asm:4410-4412).
static void otdPersistHW(char v) {
  const uint8_t s = (v == '0') ? 0 : (v == '1') ? 1 : 0xFF;
  if (settings.otd.iDhwOverride != s) { settings.otd.iDhwOverride = s; settingsMarkDirty(); }
}
// The UI= list as "5 6 70"; 16 Data-IDs of at most 3 digits fit sUnknownIds[64].
static void otdPersistUnknownIds() {
  char list[sizeof(settings.otd.sUnknownIds)];
  size_t n = 0;
  list[0] = '\0';
  for (uint8_t i = 0; i < otUnknownIdCount; i++) {
    const int w = snprintf(list + n, sizeof(list) - n, n ? " %u" : "%u", (unsigned)otUnknownIds[i]);
    if (w < 0 || (size_t)w >= sizeof(list) - n) break;
    n += (size_t)w;
  }
  if (strcmp(list, settings.otd.sUnknownIds) != 0) {
    strlcpy(settings.otd.sUnknownIds, list, sizeof(settings.otd.sUnknownIds));
    settingsMarkDirty();
  }
}
// --- otdPersist end

// --- otdZapInvalid begin
// TASK-1804 A2 (Q-1804a = A, decided 2026-11-15 under Robert's directive, docs/sat/open-questions.md): a boiler that answers
// Data-Invalid or Unknown-DataID to the gateway's control setpoint drops that value, as the PIC: ctrlsetptreturn sets
// SysCtrlSetpoint, so the thermostat's own setpoint goes to the boiler again (gateway.asm 6.6 :2822-2825). The DHW setpoint
// (MsgID 56) is dropped on Data-Invalid only: InvalidHotWater clears dhwsetpoint1/2 and the stored value (:3141-3147), and on
// Unknown-DataID hotwaterreturn keeps it (:3129-3140); the caller leaves 56 out there. SAT sends CS= and SW= again on its
// next send (ADR-235). SH= (MsgID 57) stays as it is (entry 252).
static void otdZapInvalid(uint8_t msgId) {
  if (msgId == 1 && otdCsOverrideActive()) {
    clearWriteOverride(1);
    otCSLastCommandMs = 0;
    OTDDebugTln(F("OTD: boiler refused CS, control setpoint override dropped"));
  } else if (msgId == 56 && otdDhwSetF88 != 0) {
    otdDhwSetF88 = 0;
    otdInitSW = false;
    clearWriteOverride(56);
    otdPersistFloat(settings.otd.fDhwSetpoint, 0.0f);
    OTDDebugTln(F("OTD: boiler refused SW, DHW setpoint dropped"));
  }
}
// --- otdZapInvalid end

// TASK-1836: apply the stored command state at boot, as the PIC does after a reset. SW/SH are
// re-sent to the boiler (gateway.asm:1218-1229) through the same write path as the commands;
// HW=A keeps the boot default; the UI= list marks its Data-IDs unknown again and disables their
// schedule entries, as the UI= handler does.
// --- otdRestorePersistedCommands begin
static void otdRestorePersistedCommands() {
  if (settings.otd.iDhwOverride == 1) { otMasterStatusFlags |= 0x02;  otDHWOverride = 1; }
  else if (settings.otd.iDhwOverride == 0) { otMasterStatusFlags &= ~0x02; otDHWOverride = 0; }
  if (settings.otd.fDhwSetpoint > 0.0f) {
    otdDhwSetF88 = floatToF88(settings.otd.fDhwSetpoint);   // as the PIC (gateway.asm:1218-1223): a refused value is cleared after a restart too
    enqueueWriteCommand(56, otdDhwSetF88, "SW-boot");
  }
  if (settings.otd.fMaxChSetpoint > 0.0f) enqueueWriteCommand(57, floatToF88(settings.otd.fMaxChSetpoint), "SH-boot");
  otIgnoreTransitions = settings.otd.bIgnoreTransitions ? 1 : 0;
  otOverrideHB        = settings.otd.bOverrideHB ? 1 : 0;
  const char* p = settings.otd.sUnknownIds;
  while (*p && otUnknownIdCount < OT_UNKNOWN_ID_MAX) {
    char* end = nullptr;
    const long id = strtol(p, &end, 10);
    if (end == p) { p++; continue; }
    p = end;
    if (id < 0 || id > 127 || otdPicMandatoryId((uint8_t)id) || isUnknownId((uint8_t)id)) continue;   // TASK-3876: an older version stored 0 as well
    otUnknownIds[otUnknownIdCount++] = (uint8_t)id;
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
      if (otSchedule[i].msgId == (uint8_t)id) { otSchedule[i].disabled = true; break; }
    }
  }
}
// --- otdRestorePersistedCommands end

// Everything that is stored, applied to the running state: at boot, and after a reset of that state (TASK-3775).
// Also while SAT is enabled: a stored value is a setting, not a command from outside (ADR-380). SAT then sends its own SH= again, when
// the user chose a maximum there, so SAT's value is the last one.
static void otdRestoreStored() {
  // TASK-584: the stored ventilation setpoint goes to the write cache, so the scheduler sends it without a new command.
  if (settings.otd.iVentSetpoint > 0) {
    uint16_t ventData = (uint16_t)settings.otd.iVentSetpoint;   // TASK-1831: MsgID 71 LB (spec v4.2 MsgID 71)
    updateWriteCache(71, ventData);
    setOverride(71, ventData);
    OTDDebugTf(PSTR("OT-direct: restored vent setpoint %u%% from settings\r\n"),
               settings.otd.iVentSetpoint);
  }
  otdRestorePersistedCommands();
  satMaxTSetSendAgain();
}

bool handleOTDirectCommand(const char* buf, int len, bool satOwn) {
  otdWriteRefused = false;
#if HAS_REMOTE_TELEMETRY
  if (!otdBridgeLine) remoteTelemetryEvOtdCmd(buf, (size_t)len);   // TASK-1473: bridge lines go as EV_BRIDGE_IN
#endif
  // TASK-1804 B3b: the PIC's header checks (SerialCmdSub, gateway.asm 6.6 :3686-3695) answer a too short command or one
  // without '=' as its third character with a bare SE, before the "XX: " prefix; OT-Direct stayed silent. The PIC's
  // length 4 counts the CR, so "XX=" (3 characters here) passes, as TASK-1957 found (command-4.stc).
  OtdCmdPrefixScope prefixScope;   // TASK-1804 B3a: the header SE stays bare, every later error gets "XX: "
  if (len < 3) { otDirectBridgeProcessStatus("SE"); return false; }

#if HAS_REMOTE_TELEMETRY
  if (otdBridgeLine) remoteTelemetryMute(true);    // ADR-302 decision 8: a bridge line is not recorded
#endif
  OTDDebugTf(PSTR("OTD: cmd \"%s\" (len=%d)\r\n"), buf, len);
#if HAS_REMOTE_TELEMETRY
  if (otdBridgeLine) remoteTelemetryMute(false);
#endif

  char cmd0 = buf[0];
  char cmd1 = buf[1];
  if (buf[2] != '=') { otDirectBridgeProcessStatus("SE"); return false; }
  prefixScope.set(cmd0, cmd1);
  // TASK-1957: a bare "XX=" reaches the commands whose PIC parser answers it (SE, or the clear of OT=, MM=, CL=);
  // any other bare command stays unanswered, as before.
  if (len == 3 && !otdPicBareValueCmd(cmd0, cmd1)) return false;
  const char* value = buf + 3;
  char rspBuf[16];  // scratch for formatting response values

  // TASK-1150 / ADR-179 / TASK-1695: while SAT is enabled, an EXTERNAL heating command (the list in satBlocksExternalCommand) is refused
  // rather than silently winning by being the last writer. Maintainer decision 2026-09-22: a visible refusal beats a race whose
  // outcome depends on timing. SAT's own commands arrive through the same queue with satOwn = true (TASK-1575); disable SAT to
  // control the boiler from outside.
  if (!satOwn && satOwnsControlSetpoint() && satBlocksExternalCommand(buf, len)) {
#if HAS_REMOTE_TELEMETRY
    if (otdBridgeLine) remoteTelemetryMute(true);    // ADR-302 decision 8: the refusal prints the command text, as on the Classic bridge
#endif
    satNoteExternalRefused(buf, len);
#if HAS_REMOTE_TELEMETRY
    if (otdBridgeLine) remoteTelemetryMute(false);
#endif
    otDirectBridgeProcessStatus("NG");
    return false;
  }

  // =====================================================================
  // Setpoint write commands (enqueue + write cache + override)
  // =====================================================================

  // CS=xx.x — Control setpoint (MsgID 1 = TSet). Value 0 clears override.
  if (cmd0 == 'C' && cmd1 == 'S') {
    // TASK-1859: parsed as the PIC's GetPercentArg (SetCtrlSetpoint gateway.asm 6.8:4218): SE/OR as on the PIC
    // (CS= with no value is SE, tests/command-4.stc), same f8.8 (CS=49.72 -> 0x31B9, control-1.stc).
    uint16_t f88 = 0;
    const char* err = otdPicFloatF88(value, OTD_PIC_PERCENT, f88);
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    bool enqueued = true;
    // TASK-1917: release when the f8.8 value is 0, as the PIC does (SetCtrlSetpoint tests the converted bytes,
    // gateway.asm:4218-4226): a CS=0.001 would otherwise be a permanent 0 C override under the below-8 rule.
    if (f88 == 0) {
      // CS=0 clears the flow setpoint override only and does not write bit0 (CH enable)
      // of MsgID 0. CH= overrides bit0 only while a CS override is active (gateway.asm:53;
      // pyotgw/pyotgw.py:602-603), so clearing the override hands bit0 back to the board's
      // own value (otdEffectiveMasterFlags).
      clearWriteOverride(1);
      otCSLastCommandMs = 0;  // TASK-442: explicit clear, no expiry
    } else {
      enqueued = enqueueWriteCommand(1, f88, "CS");
      if (enqueued) {
        otCSLastCommandMs = otdCsc2ExpiryStamp(f88);  // TASK-442 refresh; TASK-1917: below 8 never expires
      }
    }
    if (enqueued) {
      otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
      synthesizeResponse(buf, rspBuf);
    }
  }
  // TC=xx.x — Constant ("vacation") room temperature override.
  // ADR-223: gateway mode answers the thermostat's MsgID 9 / 100 reads with the
  // value and flags 0x01 (Manual override priority) and writes nothing to the
  // boiler; master mode writes MsgID 16 / 100. Ends at TC=0, a replacement TT=/TC=,
  // or the release rule of onThermostatMsgID16.
  //
  // TASK-500 (1A-M3): "clear" trigger is exact-zero (gateway.asm SetSetPoint parity). TASK-1859: the value is
  // parsed as the PIC's GetPosFloatArg (SetContSetPoint :4084, SetTempSetPoint :4089), so a negative value is SE
  // as on the PIC (the TASK-500 note that negatives set an override did not match gateway.asm). TC=16.2 -> 0x1034,
  // TT=16.1 -> 0x101A (tests/override-1.stc, override-2.stc). To clear, send TC=0 (or TT=0).
  else if (cmd0 == 'T' && cmd1 == 'C') {
    uint16_t f88 = 0;
    const char* err = otdPicFloatF88(value, OTD_PIC_POSFLOAT, f88);
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    otdCloseThermostatPort();   // TASK-3860: a thermostat whose port closes now is lost before "served" is judged
    if (f88 == 0) {
      otdClearOverrideCommand();
    } else {
      setRemoteOverride(OT_OVERRIDE_CONSTANT, (int16_t)f88 / 256.0f);
    }
    if (otdWriteRefused) return false;   // TASK-3860: queue full, nothing changed: no answer, as CS=
    otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
    synthesizeResponse(buf, rspBuf);
  }
  // TT=xx.x — Temporary room setpoint override.
  // ADR-223: gateway mode answers the thermostat's MsgID 9 / 100 reads with the
  // value and flags 0x02 (Program override priority) and writes nothing to the
  // boiler; master mode writes MsgID 16 / 100. Ends at TT=0, a replacement TT=/TC=,
  // or the release rule of onThermostatMsgID16.
  else if (cmd0 == 'T' && cmd1 == 'T') {
    uint16_t f88 = 0;
    const char* err = otdPicFloatF88(value, OTD_PIC_POSFLOAT, f88);   // TASK-1859: GetPosFloatArg, see TC=
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    otdCloseThermostatPort();   // TASK-3860, see TC=
    if (f88 == 0) {
      otdClearOverrideCommand();
    } else {
      setRemoteOverride(OT_OVERRIDE_TEMPORARY, (int16_t)f88 / 256.0f);
    }
    if (otdWriteRefused) return false;   // TASK-3860, see TC=
    otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
    synthesizeResponse(buf, rspBuf);
  }
  // BS=xx.x — Fake boiler room setpoint (MsgID 16 frame interception).
  // Intercepts the thermostat's own MsgID 16 WRITE_DATA and replaces the data bytes
  // with the fake setpoint before forwarding to the boiler. This is the same
  // mechanism as the PIC firmware (gateway.asm:3019-3024): the modified frame
  // is the thermostat's own request, not a separate WRITE_DATA from the gateway.
  // BS=0 clears the fake and restores the thermostat's original room setpoint.
  else if (cmd0 == 'B' && cmd1 == 'S') {
    // TASK-1859: parsed as the PIC's GetPercentArg (SetFakeSetpoint gateway.asm 6.8:4289-4298); BS=24.6 -> 0x189A
    // (control-5.stc).
    uint16_t f88 = 0;
    const char* err = otdPicFloatF88(value, OTD_PIC_PERCENT, f88);
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    // TASK-1751 (master mode): there is no thermostat frame to rewrite, so BS= is the room setpoint the gateway writes
    // itself (periodic MsgID 16, as the MQTT room_setpoint). A running TT=/TC= keeps the slot until TT=0; the BS value
    // waits and is written then. Gateway mode keeps the PIC's frame rewrite only (gateway.asm 6.6 :3019-3024).
    const bool master = (otCurrentMode == OTD_MODE_MASTER);
    const bool ttActive = (otRemoteOverride.mode != OT_OVERRIDE_NONE) && otRemoteOvrWritten;   // TASK-3571: a served override holds no slot
    if (f88 == 0) {
      otFakeRoomSetpoint = 0.0f;
      otdRoom16CacheSet = false;   // TASK-1751
      otdRoom16OvrSet   = false;
      if (!(master && ttActive)) clearWriteOverride(16);   // also an MQTT room_setpoint write; a running TT keeps its slot
    } else {
      // TASK-3862: a value that does not fit in the queue is refused before anything is kept, without an answer, as CS=. A kept
      // value would not be sent now, but a later TT=0 would put it on the boiler.
      const bool write = master && !ttActive;           // write cache + one WRITE 16 now
      if (write && !enqueueWriteCommand(16, f88, "BS")) return false;
      otFakeRoomSetpoint = f88 / 256.0f;
      otdRoom16OvrSet = true;  otdRoom16OvrF88 = f88;   // TASK-1751
      if (master) {
        otdRoom16CacheSet = true;  otdRoom16CacheF88 = f88;
      } else {
        setOverride(16, f88);
      }
    }
    otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
    synthesizeResponse(buf, rspBuf);
  }
  // RT=xx.xx — Room temperature for the boiler (MsgID 24 = Tr), PIC 6.8 (gateway.asm SetRoomTemp
  // :4300-4309, MessageID24 :3061-3068, tests/heatpump-1.stc RT=25.41 -> R10181969). Some heat pumps
  // control on room setpoint and room temperature. Like BS= for MsgID 16, nothing is sent at once:
  // the thermostat's own WRITE of MsgID 24 gets the RT value (applyOverrides; the thermostat gets
  // WRITE_ACK with its own data, buildOverriddenReply), and without a thermostat the schedule's
  // MsgID 24 write entry sends it. RT=0 stops it (NoFakeRoomTemp). Parsed as the PIC's
  // GetPercentArg (otdPicPercentF88); the reply prints the stored value with two decimals.
  else if (cmd0 == 'R' && cmd1 == 'T') {
    uint16_t f88 = 0;
    const char* err = otdPicPercentF88(value, f88);
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    otdRoom24OnRt(f88 == 0);   // TASK-3771
    if (f88 == 0) {
      clearWriteOverride(24);
    } else {
      setOverride(24, f88);
      updateWriteCache(24, f88);
    }
    otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
    synthesizeResponse(buf, rspBuf);
  }
  // C2=xx.x — Control setpoint CH2 (MsgID 8 = TsetCH2). Value 0 clears.
  else if (cmd0 == 'C' && cmd1 == '2') {
    // TASK-1859: parsed as the PIC's GetPercentArg (SetCtrlSetpt2 gateway.asm 6.8:5272); C2=45.6 -> 45.60 (command-2.stc).
    uint16_t f88 = 0;
    const char* err = otdPicFloatF88(value, OTD_PIC_PERCENT, f88);
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    bool enqueued = true;
    if (f88 == 0) {   // TASK-1917: release on a zero f8.8 value, as for CS=
      clearWriteOverride(8);
      otC2LastCommandMs = 0;  // TASK-442: explicit clear, no expiry
    } else {
      enqueued = enqueueWriteCommand(8, f88, "C2");
      if (enqueued) {
        otC2LastCommandMs = otdCsc2ExpiryStamp(f88);  // TASK-442 refresh; TASK-1917: below 8 never expires
      }
    }
    if (enqueued) {
      otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
      synthesizeResponse(buf, rspBuf);
    }
  }
  // CC=xx.x — Cooling control signal (MsgID 7, 0-100%)
  else if (cmd0 == 'C' && cmd1 == 'C') {
    // TASK-1859: no PIC command; parsed like its MsgID 7 sibling CL= (GetPercentArg), errors answered as SE/OR.
    uint16_t f88 = 0;
    const char* err = otdPicFloatF88(value, OTD_PIC_PERCENT, f88);
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    if (enqueueWriteCommand(7, f88, "CC")) {
      otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
      synthesizeResponse(buf, rspBuf);
    }
  }
  // SW=xx.x — DHW setpoint (MsgID 56 = TdhwSet). Value 0 clears.
  else if (cmd0 == 'S' && cmd1 == 'W') {
    // TASK-1859: as the PIC SetHotWaterTemp :4164-4189: GetFloatArg, 0 resets, else BV outside the MsgID 48 bounds.
    uint16_t f88 = 0;
    const char* err = otdPicFloatF88(value, OTD_PIC_FLOAT, f88);
    if (!err && f88 != 0 && !otdPicInBounds(48, 20, 80, f88)) err = "BV";
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    // TASK-1803: the value and the one-shot rewrite of the thermostat's next READ 56 (INITSW, only when MsgID 6
    // allows the write)
    otdDhwSetF88 = f88;
    otdInitSW = f88 != 0 && otdBoilerAllowsWrite(0x01);
    bool enqueued = true;
    if (f88 == 0) {
      clearWriteOverride(56);
    } else {
      enqueued = enqueueWriteCommand(56, f88, "SW");
    }
    if (enqueued) {
      otdPersistFloat(settings.otd.fDhwSetpoint, (int16_t)f88 / 256.0f);   // TASK-1836: SaveConfig, re-sent at boot
      otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
      synthesizeResponse(buf, rspBuf);
    }
  }
  // SH=xx.x — Max CH water setpoint (MsgID 57 = MaxTSet). Value 0 clears.
  else if (cmd0 == 'S' && cmd1 == 'H') {
    // TASK-1859: as the PIC SetHeatingTemp :4191-4216: GetFloatArg, 0 resets, else BV outside the MsgID 49 bounds.
    uint16_t f88 = 0;
    const char* err = otdPicFloatF88(value, OTD_PIC_FLOAT, f88);
    if (!err && f88 != 0 && !otdPicInBounds(49, 10, 90, f88)) err = "BV";
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    // TASK-1803: the value and the one-shot rewrite of the thermostat's next READ 57 (INITSH, only when MsgID 6
    // allows the write)
    otdMaxChSetF88 = f88;
    otdInitSH = f88 != 0 && otdBoilerAllowsWrite(0x02);
    bool enqueued = true;
    if (f88 == 0) {
      clearWriteOverride(57);
    } else {
      enqueued = enqueueWriteCommand(57, f88, "SH");
    }
    if (enqueued) {
      otdPersistFloat(settings.otd.fMaxChSetpoint, (int16_t)f88 / 256.0f);   // TASK-1836: SaveConfig, re-sent at boot
      otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
      synthesizeResponse(buf, rspBuf);
    }
  }
  // MM=xx — Max relative modulation level (MsgID 14). Non-numeric clears.
  else if (cmd0 == 'M' && cmd1 == 'M') {
    // TASK-1799: as the PIC SetMaxModLevel (gateway.asm 6.8:4794-4807): GetDecimalArg (:5045-5069); any parse error
    // (no digit first, MM=- and MM= included, or above 255) clears with the ValueCleared reply "MM: -"; characters
    // after the number are SE; above 100 is OR; the reply is the stored percentage (PrintByte).
    const char* p = value;
    unsigned mm = 0;
    bool parsed = isdigit((unsigned char)*p) != 0;
    while (parsed && isdigit((unsigned char)*p)) {
      mm = mm * 10 + (unsigned)(*p - '0');
      if (mm > 255) parsed = false;
      p++;
    }
    if (!parsed) {
      clearWriteOverride(14);
      synthesizeResponse(buf, "-");
    } else if (*p) {
      otDirectBridgeProcessStatus("SE");
      return false;
    } else if (mm > 100) {
      otDirectBridgeProcessStatus("OR");
      return false;
    } else if (enqueueWriteCommand(14, (uint16_t)(mm << 8), "MM")) {
      snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%u"), mm);
      synthesizeResponse(buf, rspBuf);
    }
  }
  // OT=xx.x — Outside temperature (MsgID 27 = Toutside). Non-numeric clears.
  else if (cmd0 == 'O' && cmd1 == 'T') {
    // TASK-1846, TASK-1859: as the PIC SetOutsideT (gateway.asm 6.8:4256-4270): the value is parsed by GetFloatArg;
    // any parse error clears (ClrOutsideT, OT=- included), and so does a value of 64.00-127.99 (integer byte bit 6
    // set, bit 7 clear; the OR return is commented out in the PIC), with the ValueCleared reply "OT: -". A positive
    // integer of 128-255 has bit 7 set and is stored as the PIC stores it (OT=200 is 0xC800, -56.00).
    // OT=-1.4 -> 0xFE9A (tests/command-7.stc), OT=9.999 -> 10.00, OT=-0.004 -> 0.00 (command-6.stc).
    uint16_t f88 = 0;
    const char* err = otdPicFloatF88(value, OTD_PIC_FLOAT, f88);
    if (err || ((f88 & 0x8000u) == 0 && (f88 & 0x4000u) != 0)) {
      clearWriteOverride(27);
      otdOutsideSet = false;   // TASK-1803: ClrOutsideT clears OutsideTemp
      synthesizeResponse(buf, "-");
    } else {
      otdOutsideSet = true;    // TASK-1803: StoreOutTemp sets OutsideTemp; the thermostat's READ 27 carries it
      otdOutsideF88 = f88;
      if (enqueueWriteCommand(27, f88, "OT")) {
        otdPsStoreOutside(f88);   // TASK-1846: the PS=1 line shows the OT= value, as on the PIC
        OTcurrentSystemState.Toutside = (int16_t)f88 / 256.0f;
        recordValueSource(27, OT_VALSRC_GATEWAY);   // TASK-1965: an OT= value, not the boiler's
        otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
        synthesizeResponse(buf, rspBuf);
      }
    }
  }
  // VS=xx — Ventilation setpoint (MsgID 71). Non-numeric clears.
  // TASK-584: accepted value is also written through to settings.otd.iVentSetpoint
  // so it survives a reboot without user re-applying the command.
  else if (cmd0 == 'V' && cmd1 == 'S') {
    // TASK-1804 B9: as the PIC SetVentSetpoint (gateway.asm 6.6, after GetDecimalArg): any parse error clears
    // (ClrVentSetpoint -> ValueCleared), characters after the number are SE, above 100 is OR (was a silent clamp)
    uint8_t vs = 0;
    const char* vsEnd = value;
    const bool vsParsed = otdPicDecimalArg(value, vs, &vsEnd) == nullptr;
    if (vsParsed && *vsEnd) { otDirectBridgeProcessStatus("SE"); return false; }
    if (vsParsed && vs > 100) { otDirectBridgeProcessStatus("OR"); return false; }
    if (!vsParsed) {
      clearWriteOverride(71);
      synthesizeResponse(buf, "-");   // TASK-1831: the PIC's ValueCleared reply
      // Clear persisted ventilation setpoint on explicit clear command
      if (settings.otd.iVentSetpoint != 0) {
        settings.otd.iVentSetpoint = 0;
        writeSettings(false);
      }
    } else {
      const int setpt = vs;
      uint16_t data = (uint16_t)(setpt & 0xFF);   // TASK-1831: LB, as the spec and the PIC (setbyte4)
      if (enqueueWriteCommand(71, data, "VS")) {
        snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), setpt);
        synthesizeResponse(buf, rspBuf);
        // TASK-584: persist across reboots
        if (settings.otd.iVentSetpoint != (uint8_t)setpt) {
          settings.otd.iVentSetpoint = (uint8_t)setpt;
          writeSettings(false);
        }
      }
    }
  }
  // SC=HH:MM/DOW — Time sync (MsgID 20 = day/time, ~61s expiry per PIC CommandExpiry)
  else if (cmd0 == 'S' && cmd1 == 'C') {
    // TASK-1908: parsed as the PIC SetClock (gateway.asm 6.8:4331-4370): the hours by GetDecimalArg (:5044-5069: no
    // digit first SE, above 255 OR), above 23 OR; then ':' or SE; the minutes by GetDecimal (any error SE), above 59
    // OR; then '/' or SE; the day of the week one character '1'-'7' (else BV, also for nothing after the '/');
    // anything after it SE. A refused value stores nothing.
    const char* p = value;
    unsigned hh = 0, mm = 0;
    if (!isdigit((unsigned char)*p)) { otDirectBridgeProcessStatus("SE"); return false; }
    while (isdigit((unsigned char)*p)) {
      hh = hh * 10 + (unsigned)(*p++ - '0');
      if (hh > 255) { otDirectBridgeProcessStatus("OR"); return false; }
    }
    if (hh > 23) { otDirectBridgeProcessStatus("OR"); return false; }
    if (*p++ != ':') { otDirectBridgeProcessStatus("SE"); return false; }
    if (!isdigit((unsigned char)*p)) { otDirectBridgeProcessStatus("SE"); return false; }
    while (isdigit((unsigned char)*p)) {
      mm = mm * 10 + (unsigned)(*p++ - '0');
      if (mm > 255) { otDirectBridgeProcessStatus("SE"); return false; }
    }
    if (mm > 59) { otDirectBridgeProcessStatus("OR"); return false; }
    if (*p++ != '/') { otDirectBridgeProcessStatus("SE"); return false; }
    if (*p < '1' || *p > '7') { otDirectBridgeProcessStatus("BV"); return false; }
    const unsigned dow = (unsigned)(*p++ - '0');
    if (*p) { otDirectBridgeProcessStatus("SE"); return false; }
    // TASK-1840: stored for the thermostat's MsgID 20 only, never written to the boiler
    otSCClockData = (uint16_t)((dow << 5 | hh) << 8) | mm;
    otSCLastCommandMs = millis();
    if (otSCLastCommandMs == 0) otSCLastCommandMs = 1;  // 0 sentinel reserved
    // TASK-1849: two-digit hours like the PIC (PrintDecimal, gateway.asm 6.8:4374-4388): "SC: 09:05/3"
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%02u:%02u/%u"), hh, mm, dow);
    synthesizeResponse(buf, rspBuf);
  }

  // =====================================================================
  // Status flag commands (immediate effect on MsgID 0 status byte)
  // =====================================================================

  // HW=0/1/A/P — DHW enable (bit1 of master status) + DHW push state machine
  else if (cmd0 == 'H' && cmd1 == 'W') {
    char v = value[0];
    if (v != 'P') otdPushEnd();   // TASK-1845: any other HW= aborts a manual push (gateway.asm:4398-4399)
    if (v == 'P') {
      otdPushStart();   // TASK-1845: the push leaves the HW= state alone (PIC SetHotWaterPush)
    } else if (v == '1') {
      otMasterStatusFlags |= 0x02;
      otDHWOverride = 1;
    } else if (v == '0') {
      otMasterStatusFlags &= ~0x02;
      otDHWOverride = 0;
    } else {
      // Any other char = auto (thermostat controls DHW). Without a thermostat hot water is off, before and after a restart, as
      // on the PIC: HW=A clears both HW bits (gateway.asm 6.8 :4400-4401) and its own status starts from zeros (TASK-3776).
      otMasterStatusFlags &= ~0x02;
      otDHWOverride = 0xFF;
      v = 'A';
    }
    if (v != 'P') otdPersistHW(v);   // TASK-1836: SaveConfig; HW=P leaves the stored state
    rspBuf[0] = v; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // CH=0/1 — CH enable override of bit0, applied only while a CS override is active (PIC CHModeOff)
  else if (cmd0 == 'C' && cmd1 == 'H') {
    if (!checkBoolean(value)) { otDirectBridgeProcessStatus("BV"); return false; }
    otChModeOff = (value[0] == '0');
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // H2=0/1 — CH2 enable (bit4 of master status)
  else if (cmd0 == 'H' && cmd1 == '2') {
    if (!checkBoolean(value)) { otDirectBridgeProcessStatus("BV"); return false; }
    if (value[0] == '1') {
      otMasterStatusFlags |= 0x10;
    } else {
      otMasterStatusFlags &= ~0x10;
    }
    otCH2Enable = (value[0] == '1');   // TASK-1833: the relayed status reads this one
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // SM=0/1 — Summer mode (bit5 of master status)
  else if (cmd0 == 'S' && cmd1 == 'M') {
    if (!checkBoolean(value)) { otDirectBridgeProcessStatus("BV"); return false; }
    if (value[0] == '1') {
      otMasterStatusFlags |= 0x20;
      otSummerMode = true;
    } else {
      otMasterStatusFlags &= ~0x20;
      otSummerMode = false;
    }
    otdPersistBool(settings.otd.bSummerMode, otSummerMode);   // TASK-1836: SaveConfig
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // BW=0/1 — DHW blocking (bit6 of master status, not persisted)
  else if (cmd0 == 'B' && cmd1 == 'W') {
    if (!checkBoolean(value)) { otDirectBridgeProcessStatus("BV"); return false; }
    if (value[0] == '1') {
      otMasterStatusFlags |= 0x40;
      otDHWBlocking = true;
    } else {
      otMasterStatusFlags &= ~0x40;
      otDHWBlocking = false;
    }
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // CE=0/1 — Cooling enable (bit2 of master status, not persisted)
  else if (cmd0 == 'C' && cmd1 == 'E') {
    if (!checkBoolean(value)) { otDirectBridgeProcessStatus("BV"); return false; }
    if (value[0] == '1') {
      otMasterStatusFlags |= 0x04;
      otCoolingEnable = true;
    } else {
      otMasterStatusFlags &= ~0x04;
      otCoolingEnable = false;
    }
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // CL=xx.x — Cooling level (PIC-compatible alias for CC=, MsgID 7)
  else if (cmd0 == 'C' && cmd1 == 'L') {
    // TASK-1833: as the PIC SetCoolLevel (gateway.asm 6.8:4454-4464): a number, 0 included, is held as the
    // cooling level; a value the PIC's GetPercentArg cannot parse clears it, with the ValueCleared reply "CL: -";
    // above 100.00 is OR (TASK-1859). CL=94.38 -> 0x5E62 (heatpump-2.stc).
    uint16_t f88 = 0;
    bool parseErr = false;
    const char* err = otdPicFloatF88(value, OTD_PIC_PERCENT, f88, &parseErr);
    bool enqueued = true;
    if (err && !parseErr) {
      otDirectBridgeProcessStatus(err);
      return false;
    } else if (err) {
      clearWriteOverride(7);
      synthesizeResponse(buf, "-");
    } else {
      enqueued = enqueueWriteCommand(7, f88, "CL");
      if (enqueued) {
        otdPicPrintF88(f88, rspBuf, sizeof(rspBuf));
        synthesizeResponse(buf, rspBuf);
      }
    }
  }

  // =====================================================================
  // Operating mode commands (MH, MW, M2) — MsgID 99
  // =====================================================================

  // MH=x — Remote override operating mode CH1 (LB bits 0..3)
  else if (cmd0 == 'M' && cmd1 == 'H') {
    // TASK-1804 B8: as the PIC SetOperModeHC1/DHW/HC2 (gateway.asm 6.6 :4424-4436, :4440, :5208): GetDecimalArg,
    // then above 15 is OR (was atoi: a non-number became 0, 256 wrapped to 0, and 16-255 answered BV)
    uint8_t val = 0;
    if (const char* err = otdPicDecimalArg(value, val)) { otDirectBridgeProcessStatus(err); return false; }
    if (val > 15) { otDirectBridgeProcessStatus("OR"); return false; }
    otOperModeCH1 = val;
    if (!otdPushOperModes()) { otdWriteRefused = true; return false; }   // TASK-1804 B3e: no echo for a dropped frame; ID-99: no frame when 99 is unsupported
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), val);
    synthesizeResponse(buf, rspBuf);
  }
  // MW=x — Remote override operating mode DHW (HB bits 0..3)
  else if (cmd0 == 'M' && cmd1 == 'W') {
    // TASK-1804 B8: as the PIC SetOperModeHC1/DHW/HC2 (gateway.asm 6.6 :4424-4436, :4440, :5208): GetDecimalArg,
    // then above 15 is OR (was atoi: a non-number became 0, 256 wrapped to 0, and 16-255 answered BV)
    uint8_t val = 0;
    if (const char* err = otdPicDecimalArg(value, val)) { otDirectBridgeProcessStatus(err); return false; }
    if (val > 15) { otDirectBridgeProcessStatus("OR"); return false; }
    otOperModeDHW = val;
    if (!otdPushOperModes()) { otdWriteRefused = true; return false; }   // TASK-1804 B3e: no echo for a dropped frame; ID-99: no frame when 99 is unsupported
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), val);
    synthesizeResponse(buf, rspBuf);
  }
  // M2=x — Remote override operating mode CH2 (LB bits 4..7)
  else if (cmd0 == 'M' && cmd1 == '2') {
    // TASK-1804 B8: as the PIC SetOperModeHC1/DHW/HC2 (gateway.asm 6.6 :4424-4436, :4440, :5208): GetDecimalArg,
    // then above 15 is OR (was atoi: a non-number became 0, 256 wrapped to 0, and 16-255 answered BV)
    uint8_t val = 0;
    if (const char* err = otdPicDecimalArg(value, val)) { otDirectBridgeProcessStatus(err); return false; }
    if (val > 15) { otDirectBridgeProcessStatus("OR"); return false; }
    otOperModeCH2 = val;
    if (!otdPushOperModes()) { otdWriteRefused = true; return false; }   // TASK-1804 B3e: no echo for a dropped frame; ID-99: no frame when 99 is unsupported
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), val);
    synthesizeResponse(buf, rspBuf);
  }
  // RR=x: remote request (MsgID 4, WRITE_DATA, repeated at most twice without an answer)
  else if (cmd0 == 'R' && cmd1 == 'R') {
    uint8_t code = 0;
    if (const char* err = otdPicDecimalArg(value, code)) { otDirectBridgeProcessStatus(err); return false; }   // TASK-3878: as RemoteRequest (gateway.asm 6.8:5287)
    if (!otdRemoteRequest(code)) { otdWriteRefused = true; return false; }   // TASK-1804 B3e: no echo for a dropped frame, as CS=/SW=
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), code);
    synthesizeResponse(buf, rspBuf);
  }

  // =====================================================================
  // Gateway control commands
  // =====================================================================

  else if (cmd0 == 'G' && cmd1 == 'W') {
    // TASK-438: PIC parity. gateway.asm: GW=0 = monitor, GW=1 = gateway,
    // GW=R = reset. Bypass moved to GW=P (OTDirect-only alias) so PIC
    // tooling sending GW=0 cannot accidentally engage bypass relay.
    // TASK-1946: one character only (else "GW: SE"), and a value outside 0, 1, R and the OT-Direct extensions
    // M, 2/S, P, L answers "GW: BV" and changes nothing, as the PIC: SerialCommand prints "GW: " first
    // (gateway.asm 6.6 :3695-3703), SetGatewayMode checks the length (:4687-4690, SyntaxError), CheckBoolean
    // accepts 0 and 1 (:4041-4051) and ResetGateway answers BadValue to anything but R (:4734-4738).
    if (value[0] == '\0' || value[1] != '\0') { synthesizeResponse(buf, "SE"); return false; }
    if (value[0] == '0' || value[0] == 'M') {
      // GW=0 / GW=M — Monitor mode: transparent pass-through.
      setOTDirectMode(OTD_MODE_MONITOR);
    } else if (value[0] == '1') {
      // GW=1 — Gateway mode: full override processing
      setOTDirectMode(OTD_MODE_GATEWAY);
    } else if (value[0] == '2' || value[0] == 'S') {
      // GW=2 or GW=S — Master/Standalone mode: sole OT master, no thermostat
      setOTDirectMode(OTD_MODE_MASTER);
    } else if (value[0] == 'P') {
      // TASK-438: GW=P — Bypass mode (OTDirect extension; thermostat -> boiler via relay).
#if HAS_BYPASS_RELAY
      if (!settings.otd.bHasBypassRelay) {
        OTDDebugTln(F("OTD: GW=P rejected (bypass relay not enabled in settings)"));
        otDirectBridgeProcessStatus("NG");
        return false;
      }
      setOTDirectMode(OTD_MODE_BYPASS);
#else
      OTDDebugTln(F("OTD: GW=P not supported (no bypass relay on this board)"));
      otDirectBridgeProcessStatus("NG");
      return false;
#endif
    } else if (value[0] == 'L') {
      // GW=L — Loopback test mode: simulated boiler, no hardware needed
      setOTDirectMode(OTD_MODE_LOOPBACK);
    } else if (value[0] == 'R') {
      // Full reset: clear all transient state (mirrors PIC hardware reset)
      OTDDebugTln(F("OTD: full gateway reset"));
      resetTransientState();
      controlBump();  // GW=R clears TT/TC without a mode change or a new boot ID.
      // TASK-1800: a PIC reset clears its RAM: the PS=1 store, the pending summary and HideReports
      memset(otdPsValues, 0, sizeof(otdPsValues));
      otHideReports = false;
      otSummaryPending = false;
      otdRestoreStored();   // TASK-3775: the PIC reads its stored values back at every reset (gateway.asm 6.8 :1205-1240)
      // Restart OT interfaces
      otMaster.end();
      otSlave.end();
      delay(100);
      otMaster.begin(masterISR);
      otdEnableRmtTx(otMaster);
      otdTimingHook();   // TASK-3522: end() deleted the timer, the new one needs the hook again
      otSlave.begin(slaveISR, handleSlaveRequest);
      otdEnableRmtTx(otSlave);
      // TASK-1728: the restart blocks about 2.1 s without hearing the thermostat. The 3 s count from here, else a thermostat
      // that is still there is reported as lost. One that is gone is still noticed, 3 s from now.
      if (state.otd.bThermostatConnected) otLastThermostatMs = millis();
      OTDDebugTln(F("OTD: OT interfaces restarted"));
      // TASK-1804 B4: after its reset the PIC greets with its banner (GreetingStr "OpenTherm Gateway ", version,
      // gateway.asm 6.6 :5435, printed at boot :1322). The same line, in the PR=A form, goes to the port 25238 bridge
      // only: Core reads a banner through processOT() as the PIC detection, which must not fire on OT-Direct.
      {
        char banner[48];
        snprintf_P(banner, sizeof(banner), PSTR("OpenTherm Gateway " OTD_PIC_COMPAT_VERSION " OTGW32"));
        otDirectBridgeWriteLine(banner, strlen(banner));
      }
    } else {
      synthesizeResponse(buf, "BV");
      return false;
    }
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }

  // =====================================================================
  // PR= queries — synthesize responses from OT-direct internal state
  // =====================================================================

  else if (cmd0 == 'P' && cmd1 == 'R') {
    char reg = value[0];
    char prBuf[48];
    // TASK-1804 B3c: as the PIC PrintSetting (gateway.asm 6.6 :2150-2186): exactly one letter (else SE), a letter
    // outside A-Z or one the PIC has no report for is BV (PrintTable). PR=E reports the PIC's external sensor; there
    // is none on OT-Direct, which is the PIC's '-' answer (PrintSettingE). PR=F reads the PIC's own configuration
    // word, which has no OT-Direct counterpart: BV (a recorded difference, TASK-1804).
    if (strlen(value) != 1) reg = 0;            // -> SE below, before the letter is looked at
    if (reg == 0) otDirectBridgeProcessStatus("SE");
    else if (reg == 'E') otDirectBridgeProcessPRResponse("PR: E=-");
    else switch (reg) {
      case 'A':
        // Banner "OpenTherm Gateway <version> OTGW32" (Robert, 2026-11-12): the PIC format (gateway.asm:5434-5435)
        // with the board after the version, a deliberate difference from the PIC. The version is the PIC command
        // set OT-Direct implements (OTD_PIC_COMPAT_VERSION) and must stay right after "OpenTherm Gateway ":
        // pyotgw reads int(ver[18]) (pyotgw.py:182) and OTmonitor takes the third word (otmonitor.tcl:552,
        // gui.tcl:1080 needs 6.2). The board name alone broke pyotgw / HA opentherm_gw (TASK-1797).
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: A=OpenTherm Gateway " OTD_PIC_COMPAT_VERSION " OTGW32"));
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'M':
        // Gateway mode: G=gateway, M=monitor, P=passthru (bypass), S=standalone, L=loopback
        {
          char modeChar = 'G';
          if (IS_BYPASS_MODE()) modeChar = 'P';
          else if (IS_MONITOR_MODE()) modeChar = 'M';
          else if (IS_MASTER_MODE()) modeChar = 'S';
          else if (IS_LOOPBACK_MODE()) modeChar = 'L';
          snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: M=%c"), modeChar);
          otDirectBridgeProcessPRResponse(prBuf);
        }
        break;
      case 'O': {
        // TASK-1848: the remote room setpoint override (TT=/TC=) as PrintOverride prints it (gateway.asm
        // 6.8:2201-2226): N for none, n while a clear still has to reach the thermostat, else T or C and the
        // setpoint, the letter in lowercase until the thermostat took the override over (OverrideSet,
        // set at :3016-3018 when its MsgID 16 matches; here bAccepted, ADR-223). CS= is not part of it on
        // the PIC (SetSetPoint :4095 only serves TT/TC), so a CS= override reports N.
        if (otRemoteOverride.mode == OT_OVERRIDE_NONE) {
          snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: O=%c"), otRemoteOverrideClearPending ? 'n' : 'N');
        } else {
          char letter = (otRemoteOverride.mode == OT_OVERRIDE_TEMPORARY) ? 'T' : 'C';
          if (!otRemoteOverride.bAccepted) letter = (char)(letter | 0x20);
          dtostrf((int16_t)otRemoteOverride.f88Value / 256.0f, 1, 2, rspBuf);
          snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: O=%c%s"), letter, rspBuf);
        }
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      }
      case 'S':
        dtostrf(otSetbackTemp, 1, 2, rspBuf);
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: S=%s"), rspBuf);
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'W':
        // DHW override state
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: W=%c"),
          (otDHWOverride == 0xFF) ? 'A' : (otDHWOverride ? '1' : '0'));
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'G':
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: G=%s"), otGpioFunctions);
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'I':
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: I=00"));
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'L':
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: L=%s"), otLedFunctions);
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'T':
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: T=%c%c"),   // two booleans, no separator (PrintTweaks, gateway.asm:2278-2285)
                   otIgnoreTransitions ? '1' : '0', otOverrideHB ? '1' : '0');
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'D':
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: D=%c"), otTempSensor);
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'P':
        // TASK-1848: the Smart Power level towards the thermostat, in the PIC's words.
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: P=%s"),
                   otdPowerLevelText(otSlave.txRaised(), otSlave.rxInverted()));
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'R':
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: R=%c"), otForceThermostat);  // TASK-1848: FT= model, D by default
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'B': {
        char stamp[20];   // "HH:MM DD-MM-YYYY" is 16 characters, longer than rspBuf
        otdPicBuildStamp(__DATE__, __TIME__, stamp, sizeof(stamp));   // TASK-1848: PIC format
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: B=%s"), stamp);
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      }
      case 'C':
        // TASK-1848: the PIC's "<n> MHz" (SpeedString gateway.asm 6.8:5506-5507) with the ESP32-S3's clock.
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: C=240 MHz"));
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'Q': {
        // PIC-compatible reset-cause code (P/C/W/B/E). The platform shim maps
        // esp_reset_reason() to the PIC vocabulary; see platform_esp32.h.
        char rc = platformGetResetReasonChar();
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: Q=%c"), rc);
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      }
      case 'N':
        // Message interval in centiseconds (10ms units), matching PIC PR=N format
        // TASK-440: report MI in milliseconds (PIC PrintInterval parity).
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: N=%u"), (unsigned)settings.otd.iMsgInterval);
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'V':
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: V=%d"), otVoltageRef);
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      case 'X':
        // TASK-1860 (Robert, 2026-11-12): an OT-Direct report the PIC does not have. The PIC 6.8 answers BV for
        // PR=H/J/K/U/X/Y/Z (gateway.asm:2163-2189), so a tool must not rely on PR=X on a PIC board; the PR=A
        // banner and /api/v2/device/info carry the same version on every board.
        snprintf_P(prBuf, sizeof(prBuf), PSTR("PR: X=" OTD_PIC_COMPAT_VERSION));
        otDirectBridgeProcessPRResponse(prBuf);
        break;
      default:
        OTDDebugTf(PSTR("OTD: PR=%c unknown register\r\n"), reg);
        otDirectBridgeProcessStatus("BV");   // TASK-1804 B3c: PrintTable's BadValue
        break;
    }
  }

  // =====================================================================
  // PS=0/1 — Print Summary, as the PIC (PrintSummary, gateway.asm:2341-2358)
  // PS=1: one summary line (SummaryReport, :1644-1658), T/B/R/A reports hidden until PS=0
  // PS=0: reports back. One character only (else "PS: SE"), 0 or 1 (else "PS: BV"): the PIC prints
  // "PS: " before it checks the value (SerialCommand, gateway.asm:3697-3704).
  // =====================================================================

  else if (cmd0 == 'P' && cmd1 == 'S') {
    if (value[0] == '\0' || value[1] != '\0') { synthesizeResponse(buf, "SE"); return false; }
    if (!checkBoolean(value)) { synthesizeResponse(buf, "BV"); return false; }
    otHideReports = (value[0] == '1');
    otSummaryPending = otHideReports;
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }

  // =====================================================================
  // Schedule management commands (AA, DA, PM)
  // =====================================================================

  // AA=MsgID — Add alternative: re-enable a disabled schedule entry.
  // PIC semantic: adds MsgID to a 32-slot EEPROM ring buffer (persistent, survives reboot).
  // OTDirect semantic: re-enables an existing otSchedule[] entry (RAM only, lost on restart).
  // Deliberate deviation: otSchedule already covers all relevant MsgIDs; EEPROM ring not needed.
  // If MsgID is not in otSchedule, returns "NF" (PIC would add it to the ring).
  else if (cmd0 == 'A' && cmd1 == 'A') {
    uint8_t msgId = 0;
    if (const char* err = otdPicDataIdArg(value, 1, msgId)) { otDirectBridgeProcessStatus(err); return false; }
    bool found = false;
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
      if (otSchedule[i].msgId == msgId) {
        otSchedule[i].disabled = false;
        found = true; break;
      }
    }
    if (!found) { otDirectBridgeProcessStatus("NF"); return false; }
    clearUnknownCount(msgId);  // Reset 3-strike counter so it doesn't re-disable immediately
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), msgId);
    synthesizeResponse(buf, rspBuf);
  }
  // DA=MsgID — Delete alternative: disable a schedule entry.
  // PIC semantic: removes MsgID from the EEPROM ring buffer.
  // OTDirect semantic: sets disabled=true in otSchedule[] (entry stays in table).
  else if (cmd0 == 'D' && cmd1 == 'A') {
    uint8_t msgId = 0;
    if (const char* err = otdPicDataIdArg(value, 1, msgId)) { otDirectBridgeProcessStatus(err); return false; }
    bool found = false;
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
      if (otSchedule[i].msgId == msgId) {
        otSchedule[i].disabled = true;
        found = true; break;
      }
    }
    if (!found) { otDirectBridgeProcessStatus("NF"); return false; }
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), msgId);
    synthesizeResponse(buf, rspBuf);
  }
  // PM=MsgID — Priority message: send immediately on next cycle
  else if (cmd0 == 'P' && cmd1 == 'M') {
    // TASK-1847: as the PIC SetPrioMessage (gateway.asm 6.8:5026-5038): GetDecimalArg, 0-255 (above 255 OR,
    // no digit first SE), characters after the number SE; a TSP / fault-history / string ID reads on (otdPmChain).
    const char* p = value;
    unsigned id = 0;
    if (!isdigit((unsigned char)*p)) { otDirectBridgeProcessStatus("SE"); return false; }
    while (isdigit((unsigned char)*p)) {
      id = id * 10 + (unsigned)(*p - '0');
      if (id > 255) { otDirectBridgeProcessStatus("OR"); return false; }
      p++;
    }
    if (*p) { otDirectBridgeProcessStatus("SE"); return false; }
    const uint8_t msgId = (uint8_t)id;
    otdPmStart(msgId);
    bool found = false;
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
      if (otSchedule[i].msgId == msgId) {
        // immediate on the next cycle: 16 intervals late, so before every other value; only a status that is 3 s old goes first (ADR-378). Not 0: that means never asked.
        otSchedule[i].lastSentMs = (millis() - 16UL * otSchedule[i].intervalMs()) | 1UL;
        otSchedule[i].disabled = false; // re-enable if it was disabled
        found = true; break;
      }
    }
    if (!found) {
      // MsgID not in schedule — build and enqueue a one-shot READ request
      unsigned long frame = OpenTherm::buildRequest(
        OpenThermMessageType::READ_DATA,
        static_cast<OpenThermMessageID>(msgId), 0);
      if (!otCmdEnqueue(frame)) { OTDDebugTf(PSTR("OTD: queue full, dropped frame %08lX\r\n"), frame); otdWriteRefused = true; return false; }   // TASK-1804 B3e: no echo for a dropped frame, as CS=/SW=
    }
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), msgId);
    synthesizeResponse(buf, rspBuf);
  }

  // =====================================================================
  // Override commands (SR, CR)
  // =====================================================================

  // SR=MsgID:lowByte  or  SR=MsgID:highByte,lowByte (PIC-compatible decimal byte syntax)
  // Legacy SR=MsgID:HHHH hex16 form retained for backward compatibility but
  // PIC-style comma syntax takes precedence.
  // TASK-441: gateway.asm SetResponse parses decimal bytes (0..255). Time/date
  // sync via networkStuff.ino sendtimecommand emits SR=21:month,day and
  // SR=22:yearHi,yearLo using PIC syntax, so OTDirect must accept it.
  else if (cmd0 == 'S' && cmd1 == 'R') {
    unsigned int msgId = 0;
    unsigned int dataVal = 0;
    const char* colon = strchr(value, ':');
    const char* comma = colon ? strchr(colon, ',') : NULL;
    if (!colon) { otDirectBridgeProcessStatus("BV"); return false; }
    if (comma) {
      // PIC byte-pair: SR=<msgId>:<highByte>,<lowByte> (decimal 0..255 each)
      unsigned int hiByte = 0, loByte = 0;
      if (siscanf(value, "%u:%u,%u", &msgId, &hiByte, &loByte) != 3 ||
          msgId > 127 || hiByte > 255 || loByte > 255) {
        otDirectBridgeProcessStatus("BV"); return false;
      }
      dataVal = (hiByte << 8) | loByte;
    } else {
      // Single argument after colon. PIC SetResponse: decimal byte (0..255)
      // for the low byte, high byte = 0. Try decimal byte first; if the value
      // is > 255 OR the string contains hex digits a-f/A-F, fall back to the
      // legacy hex16 form for backward compatibility with existing clients.
      unsigned int oneVal = 0;
      bool hasHexDigit = false;
      for (const char* p = colon + 1; *p; ++p) {
        if ((*p >= 'a' && *p <= 'f') || (*p >= 'A' && *p <= 'F')) { hasHexDigit = true; break; }
      }
      if (!hasHexDigit && siscanf(value, "%u:%u", &msgId, &oneVal) == 2 && oneVal <= 255) {
        if (msgId > 127) { otDirectBridgeProcessStatus("BV"); return false; }
        dataVal = oneVal & 0xFF;  // high byte = 0
      } else if (siscanf(value, "%u:%x", &msgId, &dataVal) == 2 && msgId <= 127) {
        // legacy hex16 form
      } else {
        otDirectBridgeProcessStatus("BV"); return false;
      }
    }
    // Find existing or free slot
    int8_t slot = -1;
    for (uint8_t i = 0; i < OT_RESPONSE_OVERRIDE_MAX; i++) {
      if (otResponseOverrides[i].active && otResponseOverrides[i].msgId == (uint8_t)msgId) {
        slot = i; break;
      }
    }
    if (slot < 0) {
      for (uint8_t i = 0; i < OT_RESPONSE_OVERRIDE_MAX; i++) {
        if (!otResponseOverrides[i].active) { slot = i; break; }
      }
    }
    if (slot < 0) { otDirectBridgeProcessStatus("NS"); return false; }  // table full
    otResponseOverrides[slot].msgId = (uint8_t)msgId;
    otResponseOverrides[slot].value = (uint16_t)dataVal;
    otResponseOverrides[slot].active = true;
    // TASK-1849: the stored value as the PIC prints it (UpdateResponse gateway.asm 6.8:4856-4859):
    // "<id>:<high byte>/<low byte>", e.g. "SR: 18:1/230", whatever form the argument had.
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%u:%u/%u"), msgId, (dataVal >> 8) & 0xFF, dataVal & 0xFF);
    synthesizeResponse(buf, rspBuf);
  }
  // CR=MsgID — Clear response override
  else if (cmd0 == 'C' && cmd1 == 'R') {
    uint8_t msgId = 0;
    if (const char* err = otdPicDataIdArg(value, 0, msgId)) { otDirectBridgeProcessStatus(err); return false; }
    bool found = false;
    for (uint8_t i = 0; i < OT_RESPONSE_OVERRIDE_MAX; i++) {
      if (otResponseOverrides[i].active && otResponseOverrides[i].msgId == msgId) {
        otResponseOverrides[i].active = false;
        found = true; break;
      }
    }
    if (!found) { otDirectBridgeProcessStatus("NF"); return false; }
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), msgId);
    synthesizeResponse(buf, rspBuf);
  }

  // UI=MsgID — Mark as unknown (gateway responds UNKNOWN_DATAID to thermostat)
  else if (cmd0 == 'U' && cmd1 == 'I') {
    uint8_t msgId = 0;
    if (const char* err = otdPicDataIdArg(value, 1, msgId)) { otDirectBridgeProcessStatus(err); return false; }
    // A mandatory Data-ID is answered and nothing changes: on the PIC such a mark never holds (MandatoryID, gateway.asm 6.8:3409-3416).
    if (!otdPicMandatoryId(msgId)) {
      if (!isUnknownId(msgId)) {
        if (otUnknownIdCount >= OT_UNKNOWN_ID_MAX) { otDirectBridgeProcessStatus("NS"); return false; }
        otUnknownIds[otUnknownIdCount++] = msgId;
        otdPersistUnknownIds();   // TASK-1836
      }
      // Also disable from schedule so we stop polling it
      for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
        if (otSchedule[i].msgId == msgId) { otSchedule[i].disabled = true; break; }
      }
    }
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), msgId);
    synthesizeResponse(buf, rspBuf);
  }
  // KI=MsgID — Mark as known again (restore normal forwarding)
  else if (cmd0 == 'K' && cmd1 == 'I') {
    uint8_t msgId = 0;
    if (const char* err = otdPicDataIdArg(value, 0, msgId)) { otDirectBridgeProcessStatus(err); return false; }
    for (uint8_t i = 0; i < otUnknownIdCount; i++) {
      if (otUnknownIds[i] == msgId) {
        otUnknownIds[i] = otUnknownIds[--otUnknownIdCount];
        otdPersistUnknownIds();   // TASK-1836
        break;
      }
    }
    clearUnknownCount(msgId);  // Reset 3-strike counter
    // Re-enable in schedule
    for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) {
      if (otSchedule[i].msgId == msgId) { otSchedule[i].disabled = false; break; }
    }
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), msgId);
    synthesizeResponse(buf, rspBuf);
  }

  // =====================================================================
  // Local storage commands (SB, IT, OH, RS)
  // =====================================================================

  // RM=MsgID:HHHH — Set response modifier (modify boiler→thermostat response data)
  else if (cmd0 == 'R' && cmd1 == 'M') {
    // The answer repeats the argument and is recorded (ADR-302): 1-3 decimal digits, ':' and 1-4 hex digits, nothing else.
    // No sign, 0x or space, which scanf takes and the PIC's own hex parser (GetHexDigit) refuses: -3C0 was stored as FC40.
    size_t idLen = 0, hexLen = 0;
    while (isdigit((unsigned char)value[idLen])) idLen++;
    const char* hex = (value[idLen] == ':') ? value + idLen + 1 : "";
    while (isxdigit((unsigned char)hex[hexLen])) hexLen++;
    const bool rmOk = idLen >= 1 && idLen <= 3 && hexLen >= 1 && hexLen <= 4 && hex[hexLen] == '\0';
    const unsigned long msgId = rmOk ? strtoul(value, nullptr, 10) : 0;
    const unsigned long dataVal = rmOk ? strtoul(hex, nullptr, 16) : 0;
    if (!rmOk || msgId > 127) {
      otDirectBridgeProcessStatus("BV"); return false;
    }
    setResponseModifier((uint8_t)msgId, (uint16_t)dataVal);
    synthesizeResponse(buf, value);
  }
  // CM=MsgID — Clear response modifier
  else if (cmd0 == 'C' && cmd1 == 'M') {
    uint8_t msgId = 0;
    if (const char* err = otdPicDataIdArg(value, 0, msgId)) { otDirectBridgeProcessStatus(err); return false; }
    clearResponseModifier(msgId);
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), msgId);
    synthesizeResponse(buf, rspBuf);
  }

  // SB=xx.x — Setback temperature (used when thermostat disconnects)
  else if (cmd0 == 'S' && cmd1 == 'B') {
    // TASK-1859: parsed as the PIC SetSetBack (gateway.asm 6.8:4155-4162): GetPosFloatArg, a zero value is SE;
    // SB=18.23 -> PR: S=18.23 (tests/gpio-5.stc). Stored and reported only: since TASK-1806 nothing writes the
    // setback (TASK-1950 decides whether it goes). The 1-30 C clamp it had as the old fail-safe TSet stays, so a
    // stored value never exceeds what that path once allowed; the reply prints the stored (clamped) value.
    uint16_t f88 = 0;
    const char* err = otdPicFloatF88(value, OTD_PIC_POSFLOAT, f88);
    if (!err && f88 == 0) err = "SE";
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    otSetbackTemp = constrain((int16_t)f88 / 256.0f, 1.0f, 30.0f);
    otdPersistFloat(settings.otd.fSetbackTemp, otSetbackTemp);   // TASK-1836: persist (marks dirty)
    otdPicPrintF88(floatToF88(otSetbackTemp), rspBuf, sizeof(rspBuf));
    synthesizeResponse(buf, rspBuf);
  }
  // IT=0/1 — Ignore transitions
  else if (cmd0 == 'I' && cmd1 == 'T') {
    if (!checkBoolean(value)) { otDirectBridgeProcessStatus("BV"); return false; }
    otIgnoreTransitions = (value[0] == '1') ? 1 : 0;
    otdPersistBool(settings.otd.bIgnoreTransitions, otIgnoreTransitions != 0);   // TASK-1836
    rspBuf[0] = '0' + otIgnoreTransitions; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // OH=0/1 — Override high byte
  else if (cmd0 == 'O' && cmd1 == 'H') {
    if (!checkBoolean(value)) { otDirectBridgeProcessStatus("BV"); return false; }
    otOverrideHB = (value[0] == '1') ? 1 : 0;
    otdPersistBool(settings.otd.bOverrideHB, otOverrideHB != 0);   // TASK-1836
    rspBuf[0] = '0' + otOverrideHB; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // RS=HBS/HBH/HPS/HPH/WBS/WBH/WPS/WPH — Reset boiler counter via WRITE_DATA
  else if (cmd0 == 'R' && cmd1 == 'S') {
    // Map 3-char counter code to MsgID. As the PIC (ResetCounter, gateway.asm 6.6:4942): exactly 3 characters, else SE.
    uint8_t targetMsgId = 0;
    if (strlen(value) == 3) {
      char c0 = value[0], c1 = value[1], c2 = value[2];
      if (c0 == 'H' && c1 == 'B' && c2 == 'S') targetMsgId = 116;
      else if (c0 == 'H' && c1 == 'P' && c2 == 'S') targetMsgId = 117;
      else if (c0 == 'W' && c1 == 'P' && c2 == 'S') targetMsgId = 118;
      else if (c0 == 'W' && c1 == 'B' && c2 == 'S') targetMsgId = 119;
      else if (c0 == 'H' && c1 == 'B' && c2 == 'H') targetMsgId = 120;
      else if (c0 == 'H' && c1 == 'P' && c2 == 'H') targetMsgId = 121;
      else if (c0 == 'W' && c1 == 'P' && c2 == 'H') targetMsgId = 122;
      else if (c0 == 'W' && c1 == 'B' && c2 == 'H') targetMsgId = 123;
    }
    if (targetMsgId == 0) { otDirectBridgeProcessStatus("SE"); return false; }
    // Send WRITE_DATA with value 0 to reset the counter
    unsigned long frame = OpenTherm::buildRequest(
      OpenThermMessageType::WRITE_DATA,
      static_cast<OpenThermMessageID>(targetMsgId), 0);
    if (!otCmdEnqueue(frame)) { OTDDebugTf(PSTR("OTD: queue full, dropped frame %08lX\r\n"), frame); otdWriteRefused = true; return false; }   // TASK-1804 B3e: no echo for a dropped frame, as CS=/SW=
    synthesizeResponse(buf, value);
  }
  // MI=nnn — Message interval (minimum gap between OT messages, 100-1275ms)
  else if (cmd0 == 'M' && cmd1 == 'I') {
    // TASK-1804 B9: as the PIC SetInterval (gateway.asm 6.6, before SaveConfig): the last character must be a digit
    // (else SE), a single digit is OR, the digits before it are GetDecimal (SE / OR, then SE on anything after them);
    // the value is rounded to 5 ms units in the PIC's 8-bit register (last digit 0-2 down, 3-7 to 5, 8-9 up), below
    // 100 ms is OR. MI=99 answers MI: 100 (tests/interval-1.stc); was atoi, so MI=99 gave OR and MI=abc gave OR.
    const size_t miLen = strlen(value);
    if (miLen == 0 || !isdigit((unsigned char)value[miLen - 1])) { otDirectBridgeProcessStatus("SE"); return false; }
    if (miLen == 1) { otDirectBridgeProcessStatus("OR"); return false; }
    unsigned tens = 0;
    for (size_t i = 0; i + 1 < miLen; i++) {
      if (!isdigit((unsigned char)value[i])) { otDirectBridgeProcessStatus("SE"); return false; }
      tens = tens * 10 + (unsigned)(value[i] - '0');
      if (tens > 255) { otDirectBridgeProcessStatus("OR"); return false; }
    }
    if (2 * tens > 255) { otDirectBridgeProcessStatus("OR"); return false; }
    const uint8_t last = (uint8_t)(value[miLen - 1] - '0');
    uint8_t ticks = (uint8_t)(2 * tens);           // the PIC's 8-bit temp: arg / 5
    if (last >= 8) ticks++;
    if (last > 2) ticks++;
    if (ticks < 100 / 5) { otDirectBridgeProcessStatus("OR"); return false; }
    const uint16_t val = (uint16_t)ticks * 5;
    otdPersistU16(settings.otd.iMsgInterval, val);   // TASK-1836: SaveConfig (gateway.asm:4610-4611)
    // TASK-440: PIC SetInterval/PrintInterval reports milliseconds, not
    // centiseconds. Internally PIC stores 5ms ticks but echoes ms.
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%u"), val);
    synthesizeResponse(buf, rspBuf);
  }
  // FS=0/1 — Fail safety: stored and answered like the PIC, no effect on OT-Direct (TASK-1950)
  else if (cmd0 == 'F' && cmd1 == 'S') {
    if (!checkBoolean(value)) { otDirectBridgeProcessStatus("BV"); return false; }
    otFailSafeEnabled = (value[0] == '1');
    otdPersistBool(settings.otd.bFailSafe, otFailSafeEnabled);   // TASK-1836: SaveConfig (gateway.asm:5300)
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // TP=MsgID:Index[=Value] — Thermostat slave parameters (TSP/FHB)
  else if (cmd0 == 'T' && cmd1 == 'P') {
    // TASK-3876: read as the PIC's SlaveParameter (gateway.asm 6.8:4496-4559), which refuses a wrong number and sends nothing.
    // With atoi() TP=11:5=abc wrote 0 into parameter 5 of the boiler.
    uint8_t tpMsgId = 0, tpIndex = 0, tpValue = 0;
    const char* p = value;
    const char* err = otdPicDecimalArg(p, tpMsgId, &p);
    const bool tpWritable = tpMsgId == 11 || tpMsgId == 89 || tpMsgId == 106;   // the parameters; 13, 91 and 108 are the fault history, read only
    if (!err && !tpWritable && tpMsgId != 13 && tpMsgId != 91 && tpMsgId != 108) err = "BV";
    if (!err && *p++ != ':') err = "SE";
    if (!err) err = otdPicDecimalArg(p, tpIndex, &p);
    const bool isWrite = !err && *p != '\0';
    if (isWrite) {
      err = (*p == '=' && tpWritable) ? otdPicDecimalArg(p + 1, tpValue, &p) : "SE";
      if (!err && *p) err = "SE";   // text after the value
    }
    if (err) { otDirectBridgeProcessStatus(err); return false; }
    // Build and queue the frame
    uint16_t tpData = ((uint16_t)tpIndex << 8) | (isWrite ? (uint16_t)tpValue : 0);
    OpenThermMessageType tpType = isWrite ?
      OpenThermMessageType::WRITE_DATA : OpenThermMessageType::READ_DATA;
    unsigned long tpFrame = OpenTherm::buildRequest(
      tpType, static_cast<OpenThermMessageID>(tpMsgId), tpData);
    if (!otCmdEnqueue(tpFrame)) { OTDDebugTf(PSTR("OTD: queue full, dropped frame %08lX\r\n"), tpFrame); otdWriteRefused = true; return false; }   // TASK-3862: no echo for a dropped frame, as RR=
    if (isWrite) {
      snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%u:%u=%u"), tpMsgId, tpIndex, tpValue);
    } else {
      snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%u:%u"), tpMsgId, tpIndex);
    }
    synthesizeResponse(buf, rspBuf);
  }

  // =====================================================================
  // No-op commands with valid responses (no hardware equivalent on OTGW32)
  // Store values locally for PR= queries but don't change hardware.
  // =====================================================================

  // GA=x / GB=x — GPIO function codes
  else if (cmd0 == 'G' && (cmd1 == 'A' || cmd1 == 'B')) {
    uint8_t idx = (cmd1 == 'A') ? 0 : 1;
    otGpioFunctions[idx] = value[0];
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // LA= through LF= — LED function config
  else if (cmd0 == 'L' && cmd1 >= 'A' && cmd1 <= 'F') {
    uint8_t idx = cmd1 - 'A';
    otLedFunctions[idx] = value[0];
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // VR=x — Voltage reference
  else if (cmd0 == 'V' && cmd1 == 'R') {
    otVoltageRef = atoi(value);
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%d"), otVoltageRef);
    synthesizeResponse(buf, rspBuf);
  }
  // TS=O/R — Temperature sensor function
  else if (cmd0 == 'T' && cmd1 == 'S') {
    otTempSensor = value[0];
    rspBuf[0] = value[0]; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // FT=x — Force thermostat detection
  else if (cmd0 == 'F' && cmd1 == 'T') {
    otForceThermostat = otdThermostatModelChar(value[0]);   // TASK-1848: stored as PR=R prints it
    // TASK-1849: the reply is the selected model as PrintRemeha prints it (gateway.asm 6.8:4727), not the argument
    rspBuf[0] = otForceThermostat; rspBuf[1] = '\0';
    synthesizeResponse(buf, rspBuf);
  }
  // DP=xx or DP=xxx: debug pointer (no-op, just acknowledge). As the PIC (SetDebugPtr, gateway.asm 6.6:4269): 2 or 3 hex
  // digits, else SE; the answer is the parsed address in 3 digits, never the typed text (it is recorded, ADR-302).
  else if (cmd0 == 'D' && cmd1 == 'P') {
    const size_t dpLen = strlen(value);
    bool dpOk = (dpLen == 2 || dpLen == 3);
    for (size_t i = 0; dpOk && i < dpLen; i++) dpOk = isxdigit((unsigned char)value[i]);
    if (!dpOk) { otDirectBridgeProcessStatus("SE"); return false; }
    snprintf_P(rspBuf, sizeof(rspBuf), PSTR("%03X"), (unsigned)strtoul(value, nullptr, 16));
    synthesizeResponse(buf, rspBuf);
  }
  // Unknown command
  else {
    OTDDebugTf(PSTR("OTD: unknown cmd %c%c= (rejected)\r\n"), cmd0, cmd1);
    otDirectBridgeProcessStatus("NG");  // No Good — unknown command code
    return false;
  }
  return !otdWriteRefused;
}

#endif // HAS_DIRECT_OT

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
