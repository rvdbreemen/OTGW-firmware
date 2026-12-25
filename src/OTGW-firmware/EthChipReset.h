/*
***************************************************************************
*  Program  : EthChipReset.h
*  Purpose  : TASK-3740 (ADR-372): reset the W5500 and set it up again in place, while the ESP-IDF driver stays installed
*             and OpenTherm keeps running. The two detectors, the limits, the state machine and what follows a failure.
*             Pure rules: no Arduino, no clock, no driver, so the host test (tests/test_eth_chip_reset_3740.py) compiles
*             this file as it is. Ethernet.ino supplies the driver steps, networkStuff.ino the pings and the follow-up.
*  Times    : choices of ADR-372, not measured.
***************************************************************************
*/
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>

// What started a reset. 0 = none yet; the numbers are in device/info.
#define ETH_RESET_BY_REGISTERS  1            // the chip lost its setup, or does not answer
#define ETH_RESET_BY_SILENCE    2            // good registers, and nothing comes in
#define ETH_RESET_BY_VERDICT    3            // the 8 minute check of ADR-364

// ---- the register check ---------------------------------------------------------------------------------------------
// One bit per register that does not hold what the driver wrote.
#define ETH_CHIP_BAD_VERSIONR   0x01
#define ETH_CHIP_BAD_PHYCFGR    0x02
#define ETH_CHIP_BAD_MAC        0x04
#define ETH_CHIP_BAD_SN_MR      0x08
#define ETH_CHIP_BAD_SN_RXBUF   0x10
#define ETH_CHIP_BAD_SIMR       0x20
#define ETH_CHIP_BAD_SN_SR      0x40
#define ETH_CHIP_BAD_READ       0x80         // the library reported an error
#define ETH_CHIP_BAD_LINK_ONLY  (ETH_CHIP_BAD_SIMR | ETH_CHIP_BAD_SN_SR)   // set up by the driver at link-up

#define ETH_CHIP_SAMPLE_GAP_MS  4000UL       // two samples closer together are one moment: the 5 s timer catches up missed ticks

struct EthChipSample {
  uint8_t bad;                               // ETH_CHIP_BAD_*, 0 = good
  bool    linkUp;                            // the view of the driver, not the PHY bit: the driver opens the socket on its own poll
  uint8_t versionr, phycfgr, snMr, snRxBuf, simr, snSr;
};

// read(offset, control, data, length) returns true on an error; control = block << 3 (0 common, 8 socket 0). Offsets from the
// W5500 datasheet. Sn_SR is 0x0003; the ESP-IDF driver header says 0x0004, which is wrong.
template <typename ReadFn>
static inline EthChipSample ethChipSample(ReadFn read, const uint8_t *mac, bool linkUp)
{
  EthChipSample s = {};
  s.linkUp = linkUp;
  bool err = false;
  auto one = [&](uint32_t offset, uint32_t control) -> uint8_t {
    uint8_t b = 0;
    if (read(offset, control, &b, 1)) err = true;
    return b;
  };
  s.versionr = one(0x39, 0x00);
  s.phycfgr  = one(0x2E, 0x00);
  s.snMr     = one(0x00, 0x08);
  s.snRxBuf  = one(0x1E, 0x08);
  uint8_t chipMac[6] = {0};
  if (read(0x09, 0x00, chipMac, sizeof(chipMac))) err = true;
  if (s.versionr != 0x04)                         s.bad |= ETH_CHIP_BAD_VERSIONR;
  if (!(s.phycfgr & 0x40))                        s.bad |= ETH_CHIP_BAD_PHYCFGR;   // OPMD: the driver sets it at every start
  if (memcmp(chipMac, mac, sizeof(chipMac)) != 0) s.bad |= ETH_CHIP_BAD_MAC;
  if ((s.snMr & 0x0F) != 4)                       s.bad |= ETH_CHIP_BAD_SN_MR;     // MACRAW
  if (s.snRxBuf != 16)                            s.bad |= ETH_CHIP_BAD_SN_RXBUF;
  if (linkUp) {
    s.simr = one(0x18, 0x00);
    s.snSr = one(0x03, 0x08);
    if (s.simr != 0x01) s.bad |= ETH_CHIP_BAD_SIMR;
    if (s.snSr != 0x42) s.bad |= ETH_CHIP_BAD_SN_SR;
  }
  if (err) s.bad |= ETH_CHIP_BAD_READ;
  return s;
}

struct EthChipWatch {
  bool     have;                             // there is a sample before this one
  bool     lastLinkUp;
  uint8_t  lastBad;
  uint32_t lastMs;
};

// True at the second bad sample in a row.
static inline bool ethChipWatchAdd(EthChipWatch &w, uint32_t nowMs, const EthChipSample &s)
{
  if (w.have && (uint32_t)(nowMs - w.lastMs) < ETH_CHIP_SAMPLE_GAP_MS) return false;
  const uint8_t counts = (w.lastLinkUp && s.linkUp) ? 0xFF : (uint8_t)~ETH_CHIP_BAD_LINK_ONLY;
  const bool twice = w.have && (w.lastBad & counts) && (s.bad & counts);
  w.have       = true;
  w.lastLinkUp = s.linkUp;
  w.lastBad    = s.bad;
  w.lastMs     = nowMs;
  return twice;
}

// ---- the silent wire ------------------------------------------------------------------------------------------------
// The driver writes the receive read pointer Sn_RX_RD after every frame it takes or throws away. A pointer that stands still
// while the gateway does not answer means that nothing comes in.
#define ETH_CHIP_RX_POINTER     0x28         // socket 0, two bytes, high byte first
#define ETH_SILENT_STILL_MS     20000UL      // this long still: ping now instead of at the next minute
#define ETH_SILENT_PROBES       3            // so many probes without any reply

struct EthSilentWatch {
  bool     have;
  uint8_t  missed;                           // probes without a reply since the pointer stands still
  uint16_t pointer;
  uint32_t stillMs;                          // since when it stands still
};

static inline void ethSilentPointer(EthSilentWatch &w, uint32_t nowMs, uint16_t pointer)
{
  if (w.have && pointer == w.pointer) return;
  w.have    = true;
  w.missed  = 0;
  w.pointer = pointer;
  w.stillMs = nowMs;
}

static inline bool ethSilentWantsProbe(const EthSilentWatch &w, uint32_t nowMs)
{
  return w.have && (uint32_t)(nowMs - w.stillMs) >= ETH_SILENT_STILL_MS;
}

// A probe that started at startMs has ended. True when the wire is silent. A probe counts only when the pointer already stood
// still for ETH_SILENT_STILL_MS at its start.
static inline bool ethSilentProbeEnded(EthSilentWatch &w, uint32_t nowMs, uint32_t startMs, bool answered)
{
  if (answered) { w.missed = 0; w.stillMs = nowMs; return false; }
  if (!w.have || (int32_t)(startMs - w.stillMs) < (int32_t)ETH_SILENT_STILL_MS) return false;
  if (w.missed < 0xFF) w.missed++;
  return w.missed >= ETH_SILENT_PROBES;
}

// ---- the limits -----------------------------------------------------------------------------------------------------
#define ETH_RESET_MAX_FAILED       3         // resets without success; cleared after an hour of a working wire
#define ETH_RESET_MAX_SILENT       4         // resets for a silent wire per hour, successful ones included
#define ETH_RESET_HOUR_MS          3600000UL

struct EthResetLimits {
  uint8_t  failed;
  bool     streakUsed;                       // a silent or verdict reset ran, and the gateway has not answered since
  uint8_t  silentCount;                      // of silentMs in use
  uint8_t  silentNext;                       // the oldest one, replaced by the next
  uint32_t silentMs[ETH_RESET_MAX_SILENT];
  uint32_t troubleMs;                        // the last sign that the wire does not work
};

static inline bool ethResetAllowed(const EthResetLimits &l, uint8_t trigger, uint32_t nowMs)
{
  if (l.failed >= ETH_RESET_MAX_FAILED) return false;
  if (trigger == ETH_RESET_BY_REGISTERS) return true;
  if (l.streakUsed) return false;
  if (trigger != ETH_RESET_BY_SILENCE || l.silentCount < ETH_RESET_MAX_SILENT) return true;
  return (uint32_t)(nowMs - l.silentMs[l.silentNext]) >= ETH_RESET_HOUR_MS;
}

static inline void ethResetCounted(EthResetLimits &l, uint8_t trigger, uint32_t nowMs)
{
  if (trigger == ETH_RESET_BY_REGISTERS) return;
  l.streakUsed = true;
  if (trigger != ETH_RESET_BY_SILENCE) return;
  l.silentMs[l.silentNext] = nowMs;
  l.silentNext = (uint8_t)((l.silentNext + 1) % ETH_RESET_MAX_SILENT);
  if (l.silentCount < ETH_RESET_MAX_SILENT) l.silentCount++;
}

// ---- the sequence ---------------------------------------------------------------------------------------------------
// One step per loop pass and at most one driver call in it; nothing here waits.
enum EthResetState : uint8_t {
  ETH_RESET_IDLE, ETH_RESET_STOP, ETH_RESET_REPAIR, ETH_RESET_WAIT_STOP, ETH_RESET_SETTLE, ETH_RESET_SET_UP, ETH_RESET_START,
  ETH_RESET_WAIT_UP, ETH_RESET_CLEAN_STOP, ETH_RESET_CLEAN_POST,
  ETH_RESET_PARKED                           // the driver or the chip is dead and there is no other way out: try again later
};

// The STOP event that belongs to the last START. lwIP asserts "netif already added" on a second START without one.
enum EthStopEvent : uint8_t { ETH_STOP_OWED, ETH_STOP_POSTED, ETH_STOP_HANDLED };

#define ETH_RESET_GOES_ON         0
#define ETH_RESET_DONE            1
#define ETH_RESET_FAILED_STOPPED  2          // before the wait for the link: the driver is stopped now
#define ETH_RESET_FAILED_RUNNING  3          // no address or no answer in time: the driver runs

#define ETH_RESET_REPAIR_MS       1000UL
#define ETH_RESET_WAIT_STOP_MS    5000UL
#define ETH_RESET_SETTLE_MS       200UL      // a link poll, a send or the receive task that is still busy
#define ETH_RESET_WAIT_UP_MS      60000UL
#define ETH_RESET_PROBE_GAP_MS    10000UL
#define ETH_RESET_CHECK_GAP_MS    1000UL
#define ETH_RESET_RETRY_MS        (15UL * 60000UL)

struct EthResetMachine {
  EthResetState state;
  EthStopEvent  stopEvent;                   // OWED since the boot: the driver was started there
  uint8_t       trigger;
  uint8_t       deadProbes;                  // for the record: 0 registers, 3 silent, 8 verdict
  bool          linkWasDown;                 // the link read down when the trigger fired (the pulled cable case of ADR-363)
  bool          armed;                       // the gateway has answered before, so only its answer is success
  bool          answered;                    // it did, over the wire that was set up again
  bool          ready;                       // link and address are there
  bool          downPosted;
  bool          markerPosted;
  bool          retry;                       // a new try of ETH_RESET_PARKED
  bool          probed;                      // probeMs is valid
  uint32_t      marker;                      // number of our event behind STOP; a late one of an earlier try does not match
  uint32_t      sinceMs;                     // start of this state
  uint32_t      beginMs;                     // start of this reset or retry
  uint32_t      probeMs;
  uint32_t      checkMs;
};

static inline void ethResetGo(EthResetMachine &m, EthResetState next, uint32_t nowMs)
{
  m.state        = next;
  m.sinceMs      = nowMs;
  m.downPosted   = false;
  m.markerPosted = false;
  if (next == ETH_RESET_WAIT_STOP) m.marker++;
}

static inline void ethResetStart(EthResetMachine &m, uint8_t trigger, uint8_t deadProbes, bool linkUp, bool armed, uint32_t nowMs)
{
  m.trigger     = trigger;
  m.deadProbes  = deadProbes;
  m.linkWasDown = !linkUp;
  m.armed       = armed;
  m.answered    = false;
  m.ready       = false;
  m.retry       = false;
  m.probed      = false;
  m.beginMs     = nowMs;
  ethResetGo(m, ETH_RESET_STOP, nowMs);
}

static inline void ethResetPark(EthResetMachine &m, uint32_t nowMs) { ethResetGo(m, ETH_RESET_PARKED, nowMs); }

// The caller may start a probe now: link and address are there. At once, then every 10 s.
static inline bool ethResetWantsProbe(EthResetMachine &m, uint32_t nowMs)
{
  if (m.state != ETH_RESET_WAIT_UP || !m.armed || !m.ready || m.answered) return false;
  if (m.probed && (uint32_t)(nowMs - m.probeMs) < ETH_RESET_PROBE_GAP_MS) return false;
  m.probed  = true;
  m.probeMs = nowMs;
  return true;
}

// A failure before the driver runs again. One cleanup, so that no half started driver is left; its own failure ends it as well.
static inline uint8_t ethResetFail(EthResetMachine &m, uint32_t nowMs)
{
  if (m.stopEvent == ETH_STOP_OWED && m.state != ETH_RESET_CLEAN_POST) {
    ethResetGo(m, ETH_RESET_CLEAN_STOP, nowMs);
    return ETH_RESET_GOES_ON;
  }
  m.state = ETH_RESET_IDLE;
  return ETH_RESET_FAILED_STOPPED;
}

// Ops: bool stop(), postDown(), postStop(), postMarker(nr), markerHandled(nr), setUp(), start(), ready(), registersGood().
template <class Ops>
static inline uint8_t ethResetTick(EthResetMachine &m, Ops &op, uint32_t nowMs)
{
  const uint32_t age = nowMs - m.sinceMs;
  switch (m.state) {
    case ETH_RESET_IDLE:
      return ETH_RESET_GOES_ON;

    case ETH_RESET_STOP:
      if (op.stop()) m.stopEvent = ETH_STOP_POSTED;
      ethResetGo(m, m.stopEvent == ETH_STOP_OWED   ? ETH_RESET_REPAIR
                  : m.stopEvent == ETH_STOP_POSTED ? ETH_RESET_WAIT_STOP : ETH_RESET_SETTLE, nowMs);
      return ETH_RESET_GOES_ON;

    case ETH_RESET_REPAIR:        // the driver stopped half way and did not post its events: DISCONNECTED first, a STOP on an
    case ETH_RESET_CLEAN_POST:    // interface that is still up wipes a fixed address
      if (!m.downPosted) m.downPosted = op.postDown();
      else if (op.postStop()) {
        m.stopEvent = ETH_STOP_POSTED;
        if (m.state == ETH_RESET_CLEAN_POST) return ethResetFail(m, nowMs);
        ethResetGo(m, ETH_RESET_WAIT_STOP, nowMs);
        return ETH_RESET_GOES_ON;
      }
      return (age >= ETH_RESET_REPAIR_MS) ? ethResetFail(m, nowMs) : (uint8_t)ETH_RESET_GOES_ON;

    case ETH_RESET_WAIT_STOP:     // our event stands behind STOP in the same queue: handled means every STOP handler has run
      if (!m.markerPosted) m.markerPosted = op.postMarker(m.marker);
      else if (op.markerHandled(m.marker)) {
        m.stopEvent = ETH_STOP_HANDLED;
        ethResetGo(m, ETH_RESET_SETTLE, nowMs);
        return ETH_RESET_GOES_ON;
      }
      return (age >= ETH_RESET_WAIT_STOP_MS) ? ethResetFail(m, nowMs) : (uint8_t)ETH_RESET_GOES_ON;

    case ETH_RESET_SETTLE:
      if (age >= ETH_RESET_SETTLE_MS) ethResetGo(m, ETH_RESET_SET_UP, nowMs);
      return ETH_RESET_GOES_ON;

    case ETH_RESET_SET_UP:
      if (!op.setUp()) return ethResetFail(m, nowMs);
      ethResetGo(m, ETH_RESET_START, nowMs);
      return ETH_RESET_GOES_ON;

    case ETH_RESET_START:
      if (m.stopEvent != ETH_STOP_HANDLED) return ethResetFail(m, nowMs);
      m.stopEvent = ETH_STOP_OWED;             // before the call: it can fail after it posted START
      if (!op.start()) return ethResetFail(m, nowMs);
      ethResetGo(m, ETH_RESET_WAIT_UP, nowMs);
      return ETH_RESET_GOES_ON;

    case ETH_RESET_WAIT_UP: {
      m.ready = op.ready();
      bool ok = m.answered;
      if (!m.armed && m.ready && (uint32_t)(nowMs - m.checkMs) >= ETH_RESET_CHECK_GAP_MS) {
        m.checkMs = nowMs;
        ok = op.registersGood();
      }
      if (ok) { m.state = ETH_RESET_IDLE; return ETH_RESET_DONE; }
      if (age < ETH_RESET_WAIT_UP_MS) return ETH_RESET_GOES_ON;
      m.state = ETH_RESET_IDLE;
      return ETH_RESET_FAILED_RUNNING;
    }

    case ETH_RESET_CLEAN_STOP:
      if (op.stop()) m.stopEvent = ETH_STOP_POSTED;
      if (m.stopEvent != ETH_STOP_OWED) return ethResetFail(m, nowMs);
      ethResetGo(m, ETH_RESET_CLEAN_POST, nowMs);
      return ETH_RESET_GOES_ON;

    case ETH_RESET_PARKED:
      if (age < ETH_RESET_RETRY_MS) return ETH_RESET_GOES_ON;
      m.retry    = true;
      m.answered = m.ready = m.probed = false;
      m.beginMs  = nowMs;
      ethResetGo(m, ETH_RESET_STOP, nowMs);
      return ETH_RESET_GOES_ON;
  }
  return ETH_RESET_GOES_ON;
}

// ---- after a failure (ADR-372 section 3) ----------------------------------------------------------------------------
#define ETH_NEXT_WATCH     0                 // back to watching: the 8 minute check goes on
#define ETH_NEXT_STEP      1                 // the step of ADR-364: the stored WiFi, else a counted restart, else nothing
#define ETH_NEXT_PARK      2                 // no step is left: keep the interface and try again in 15 minutes, no access point
#define ETH_NEXT_LINK_LOST 3                 // the cable may be out: what a lost link does without this file (ADR-363)

// linkDown, chipBad: after the failure. stopped: the driver does not run any more. mayRestart: under the restart cap.
static inline uint8_t ethResetNext(const EthResetMachine &m, bool linkDown, bool stopped, bool chipBad, bool wifiStored, bool mayRestart)
{
  if (m.linkWasDown) return (!wifiStored && chipBad && mayRestart) ? ETH_NEXT_STEP : ETH_NEXT_LINK_LOST;
  const bool dead = stopped || chipBad;
  if (dead && !wifiStored && !mayRestart) return ETH_NEXT_PARK;
  if (!dead && m.trigger != ETH_RESET_BY_VERDICT) return ETH_NEXT_WATCH;   // a time-out alone: the router may still be booting
  if (!dead && linkDown) return ETH_NEXT_LINK_LOST;                        // the cable went during the reset: no restart for that
  return ETH_NEXT_STEP;
}

// ---- the wire is not in use (ADR-382 section 1) ---------------------------------------------------------------------
// WiFi or the access point is in use, the link of the wire is up, and it gets no address: nothing else looks at the chip then.
#define ETH_RESET_BY_NO_ADDRESS   4          // outside the limits above: the 15 minutes are its limit
#define ETH_AWAY_NO_ADDRESS_MS    60000UL
#define ETH_AWAY_DEVICE_MS        60000UL      // ADR-386: a device that was on our access point this recently still counts
// ADR-400, counted from the return of the link or, when that is later, the end of the last WiFi connection that held for 60 s:
#define ETH_AWAY_WIFI_HELD_MS     60000UL
#define ETH_AWAY_LAST_RESET_MS    120000UL     // no chip reset starts after this
#define ETH_AWAY_RESTART_MS       180000UL     // the restart when no reset could start; and the end of the wait for a cable with an address
#define ETH_AWAY_NO_ADDRESS_SINCE 60000UL      // that restart also needs this long without any address
#define ETH_AWAY_WAIT_MARGIN_MS   15000UL      // the restart is looked at every 5 s; later than this the emergency network opens anyway

struct EthAwayWatch {
  uint32_t sinceMs;                          // start of the 60 s
  uint32_t endedMs;                          // end of the last reset
  bool     counting;
  bool     ended;                            // endedMs is valid
  bool     stopped;                          // the driver did not start again: its link reads down for ever, so do not wait for it
  bool     restart;                          // the last reset failed, the chip is bad and no WiFi is stored: a restart is due
  bool     stored;                           // the record of this boot has one of these resets
  bool     device;                           // deviceMs is valid
  bool     lowHeap;                          // TASK-3790: at the last check a reset was due and only the low memory held it back
  uint32_t deviceMs;                         // last time a device was connected to our access point or the portal
  // ADR-400. In RAM only: a restart clears it, so a cable without an address since that restart gets no second one.
  bool     left;                             // the wire was in use since the start and was left; a dead one counts once it is put back
  bool     back;                             // backMs is valid
  bool     resetCounts;                      // the present reset began while a restart may follow it
  bool     failed;                           // that reset did not help
  bool     addressSeen;                      // addressMs is valid
  bool     waits;                            // the emergency network is held back
  uint32_t backMs;
  uint32_t addressMs;                        // last check that found an address
  bool     wifiUp;                           // WiFi was connected at the last check, since wifiMs
  uint32_t wifiMs;
};

// Every 5 s. True: a device is connected or was in the last 60 s, so the restart waits. One that comes and goes between two
// calls is not seen.
static inline bool ethAwayDeviceNear(EthAwayWatch &w, uint32_t nowMs, bool connected)
{
  if (connected) { w.device = true; w.deviceMs = nowMs; }
  else if (w.device && (uint32_t)(nowMs - w.deviceMs) >= ETH_AWAY_DEVICE_MS) w.device = false;
  return w.device;
}

// ADR-400. Every 5 s. linkThere: the link counts as up, so one check without a link or our own reset does not start the clock
// again. A WiFi connection that has held for 60 s does: the gateway is in reach then, and a drop of a moment is no reason to
// restart. A WiFi that comes for a few seconds now and then changes nothing. A break between two checks is seen by nobody.
static inline void ethAwayTrack(EthAwayWatch &w, uint32_t nowMs, bool linkThere, bool wifiUp, bool hasAddress)
{
  if (wifiUp && !w.wifiUp) w.wifiMs = nowMs;
  w.wifiUp = wifiUp;
  const bool inReach = wifiUp && (uint32_t)(nowMs - w.wifiMs) >= ETH_AWAY_WIFI_HELD_MS;
  if (!linkThere || inReach) { w.back = w.resetCounts = w.failed = w.addressSeen = false; return; }
  if (!w.back) { w.back = true; w.backMs = nowMs; }
  if (hasAddress) { w.addressSeen = true; w.addressMs = nowMs; w.failed = false; }
}

// ADR-404. A cable that was judged dead was put back: from now on it is like any other cable that was out. The clock starts at
// the next ethAwayTrack(); it was running already when no check saw the link go down.
static inline void ethAwayPutBack(EthAwayWatch &w)
{
  w.left = true;
  w.back = w.resetCounts = w.failed = w.addressSeen = false;
}

static inline bool ethAwayAddressRecent(const EthAwayWatch &w, uint32_t nowMs)
{
  return w.addressSeen && (uint32_t)(nowMs - w.addressMs) < ETH_AWAY_NO_ADDRESS_SINCE;
}

// Is the restart due? Right after ethAwayTrack(), which has just seen the address of this moment. linkReads: the link is up at
// this very check, or the driver is stopped and cannot tell.
static inline bool ethAwayRestartDue(const EthAwayWatch &w, uint32_t nowMs, bool linkReads)
{
  if (!w.back || !linkReads) return false;
  return w.failed || ((uint32_t)(nowMs - w.backMs) >= ETH_AWAY_RESTART_MS && !ethAwayAddressRecent(w, nowMs));
}

// Does the emergency network still wait, given that a restart may follow? It always ends: at 3 minutes for a cable that has an
// address and is not in use again, and a little later whatever happened.
static inline bool ethAwayNetworkWaits(const EthAwayWatch &w, uint32_t nowMs, bool resetRuns, bool hasAddress)
{
  if (resetRuns || !w.back || (w.failed && !hasAddress)) return true;
  const uint32_t age = nowMs - w.backMs;
  if (age < ETH_AWAY_RESTART_MS) return true;
  return !hasAddress && !ethAwayAddressRecent(w, nowMs) && age < ETH_AWAY_RESTART_MS + ETH_AWAY_WAIT_MARGIN_MS;
}

// Every 5 s. True: reset the chip now. A closed gate only delays: the 60 s go on.
static inline bool ethAwayWantsReset(EthAwayWatch &w, uint32_t nowMs, bool linkUp, bool hasAddress, bool held,
                                     bool chipMayBeRead, bool lwipSlow, bool heapHealthy)
{
  w.lowHeap = false;
  if (held || hasAddress || (!linkUp && !w.stopped)) { w.counting = false; return false; }
  if (!w.counting) { w.counting = true; w.sinceMs = nowMs; }
  if ((uint32_t)(nowMs - w.sinceMs) < ETH_AWAY_NO_ADDRESS_MS) return false;
  if (w.ended && (uint32_t)(nowMs - w.endedMs) < ETH_RESET_RETRY_MS) return false;
  w.lowHeap = chipMayBeRead && !lwipSlow && !heapHealthy;
  return chipMayBeRead && !lwipSlow && heapHealthy;
}

// ---- what the chip and the check did, for device/info ----------------------------------------------------------------
// So that a report from the field shows which part went silent first. Sampled every 5 s, also while WiFi is in use. RAM only.
#define ETH_LOG_REGISTERS   7
#define ETH_LOG_LOW_HEAP    8192UL           // below this the heap does not count as healthy
#define ETH_LOG_TEXT_SIZE   176              // 7 x "tx_fsr=65535@4294967295 " and the end
#define ETH_LOG_TRAFFIC_KINDS  3             // TASK-3790: MQTT, web, port 25238
#define ETH_LOG_ANSWER_GAP_S   150           // one missed probe leaves 120 s between two answers

struct EthLog {
  uint32_t answeredS;                        // uptime of the last answered probe on the wire, 0 = none
  uint32_t lowHeapS;                         // uptime of the first free heap below ETH_LOG_LOW_HEAP, 0 = never
  uint32_t lowestHeap;                       // of the samples, 0 = none yet
  uint32_t toWifiS;                          // uptime of the last change from the wire to WiFi, 0 = never
  uint32_t resetHeldS;                       // TASK-3790: uptime of the last check at which low memory held a due reset back, 0 = never
  uint32_t changedS[ETH_LOG_REGISTERS];      // uptime of the last change of each value
  uint16_t value[ETH_LOG_REGISTERS];         // Sn_RX_RD, Sn_RX_RSR, Sn_TX_FSR, Sn_TX_RD, Sn_TX_WR, Sn_CR, Sn_IR of socket 0
  bool     read;                             // the registers were read at least once
  bool     hasAddress;                       // TASK-3831: the wire has an address now
  bool     phyKnown;                         // phycfgr is of the last look, from a chip that answered
  uint8_t  phycfgr;
  uint32_t addressLostS;                     // uptime of the last loss of the address, 0 = never
  uint32_t phyReadS;                         // uptime of the last good read of phycfgr, 0 = never
  uint32_t trafficMs[ETH_LOG_TRAFFIC_KINDS]; // TASK-3790: the time stamps at the last look, only to see that they changed
  uint32_t trafficS[ETH_LOG_TRAFFIC_KINDS];  // uptime of the last traffic on the wire, 0 = never
  uint32_t quietFromS;                       // the gateway answers and there is no traffic since then, 0 = not so now
  uint32_t quietS, quietEndS;                // the longest of those stretches, and the uptime of its last answer
  uint32_t readS;                            // only in the copy for device/info: the uptime of the reading
  uint16_t resetHeld;                        // the number of those checks, 5 s apart
  bool     mqttOn;                           // only in the copy too
};

static inline void ethLogHeap(EthLog &l, uint32_t nowS, uint32_t freeHeap)
{
  if (l.lowestHeap == 0 || freeHeap < l.lowestHeap) l.lowestHeap = freeHeap;
  if (l.lowHeapS == 0 && freeHeap < ETH_LOG_LOW_HEAP) l.lowHeapS = nowS;
}

// b: the registers 0x20 to 0x29 of socket 0 (TX_FSR, TX_RD, TX_WR, RX_RSR, RX_RD, high byte first).
static inline void ethLogRegisters(EthLog &l, uint32_t nowS, const uint8_t *b, uint8_t command, uint8_t interrupts)
{
  const uint16_t now[ETH_LOG_REGISTERS] = {
    (uint16_t)(b[8] << 8 | b[9]), (uint16_t)(b[6] << 8 | b[7]), (uint16_t)(b[0] << 8 | b[1]),
    (uint16_t)(b[2] << 8 | b[3]), (uint16_t)(b[4] << 8 | b[5]), command, interrupts };
  for (uint8_t i = 0; i < ETH_LOG_REGISTERS; i++) {
    if (l.read && l.value[i] == now[i]) continue;
    l.value[i]    = now[i];
    l.changedS[i] = nowS;
  }
  l.read = true;
}

// "rx_rd=4660@120 ...": value and uptime of its last change.
static inline void ethLogRegisterText(char *out, size_t size, const EthLog &l)
{
  if (!l.read) { snprintf(out, size, "none"); return; }
  snprintf(out, size, "rx_rd=%u@%lu rx_rsr=%u@%lu tx_fsr=%u@%lu tx_rd=%u@%lu tx_wr=%u@%lu cr=%u@%lu ir=%u@%lu",
           (unsigned)l.value[0], (unsigned long)l.changedS[0], (unsigned)l.value[1], (unsigned long)l.changedS[1],
           (unsigned)l.value[2], (unsigned long)l.changedS[2], (unsigned)l.value[3], (unsigned long)l.changedS[3],
           (unsigned)l.value[4], (unsigned long)l.changedS[4], (unsigned)l.value[5], (unsigned long)l.changedS[5],
           (unsigned)l.value[6], (unsigned long)l.changedS[6]);
}

// TASK-3831: the address of the wire. Looked at every 5 s, so a loss that is over within one look is not seen.
static inline void ethLogAddress(EthLog &l, uint32_t nowS, bool has)
{
  if (l.hasAddress && !has) l.addressLostS = nowS;
  l.hasAddress = has;
}

// b: the common registers 0x2E (PHYCFGR) to 0x39 (VERSIONR). A chip that does not answer reads as all ones or all zeros, and
// then the version is not 4. answered = false: not read this time. Then the link is unknown, an old value would be a guess.
#define ETH_LOG_PHY_BYTES       12
#define ETH_LOG_CHIP_ID_OFFSET  11
static inline void ethLogPhy(EthLog &l, uint32_t nowS, const uint8_t *b, bool answered)
{
  if (answered && b[ETH_LOG_CHIP_ID_OFFSET] == 0x04) {
    l.phycfgr  = b[0];
    l.phyReadS = nowS;
    l.phyKnown = true;
    return;
  }
  l.phyKnown = false;
}

// "address=yes lost=0 link=up speed=100 duplex=full read=1234". PHYCFGR: bit 0 link, bit 1 100 Mbit/s, bit 2 full duplex.
static inline void ethLogCableText(char *out, size_t size, const EthLog &l)
{
  const char *link = "unknown", *speed = "unknown", *duplex = "unknown";
  if (l.phyKnown) {
    const bool up = l.phycfgr & 0x01;
    link   = up ? "up" : "down";
    speed  = !up ? "none" : (l.phycfgr & 0x02) ? "100" : "10";
    duplex = !up ? "none" : (l.phycfgr & 0x04) ? "full" : "half";
  }
  snprintf(out, size, "address=%s lost=%lu link=%s speed=%s duplex=%s read=%lu", l.hasAddress ? "yes" : "no",
           (unsigned long)l.addressLostS, link, speed, duplex, (unsigned long)l.phyReadS);
}

// TASK-3790: when was the last real traffic on the wire, and how long did the gateway answer the check without any? Count only,
// nothing acts on it. Every 5 s. stampsMs: the millis() of the last traffic of each kind. It is compared with the one of the last
// look and nothing else, so the end of millis() after 49 days plays no part. Traffic over WiFi is followed but does not count.
static inline void ethLogTraffic(EthLog &l, uint32_t nowS, const uint32_t *stampsMs, bool wired)
{
  bool traffic = false;
  for (uint8_t i = 0; i < ETH_LOG_TRAFFIC_KINDS; i++) {
    if (stampsMs[i] == l.trafficMs[i]) continue;
    l.trafficMs[i] = stampsMs[i];
    if (!wired) continue;
    l.trafficS[i] = nowS;
    traffic = true;
  }
  const bool answers = wired && l.answeredS != 0 && nowS - l.answeredS <= ETH_LOG_ANSWER_GAP_S;
  if (traffic || !answers) { l.quietFromS = 0; return; }
  if (l.quietFromS == 0) { l.quietFromS = nowS; return; }
  if (l.answeredS <= l.quietFromS || l.answeredS - l.quietFromS <= l.quietS) return;
  l.quietS    = l.answeredS - l.quietFromS;
  l.quietEndS = l.answeredS;
}

static inline void ethLogAgo(char (&out)[11], uint32_t nowS, uint32_t atS)
{
  if (atS == 0) snprintf(out, sizeof(out), "never");
  else snprintf(out, sizeof(out), "%lu", (unsigned long)(nowS - atS));
}

// "mqtt=2 web=never port25238=never answered=31 quiet=1840 ended=95": seconds ago, and quiet is a length in seconds.
static inline void ethLogTrafficText(char *out, size_t size, const EthLog &l)
{
  char mqtt[11], web[11], port[11], answered[11], ended[11];
  ethLogAgo(mqtt, l.readS, l.trafficS[0]);
  ethLogAgo(web, l.readS, l.trafficS[1]);
  ethLogAgo(port, l.readS, l.trafficS[2]);
  ethLogAgo(answered, l.readS, l.answeredS);
  ethLogAgo(ended, l.readS, l.quietEndS);
  snprintf(out, size, "mqtt=%s web=%s port25238=%s answered=%s quiet=%lu ended=%s", l.mqttOn ? mqtt : "off", web, port, answered,
           (unsigned long)l.quietS, ended);
}

static inline void ethLogResetHeld(EthLog &l, uint32_t nowS)
{
  if (l.resetHeld < 0xFFFF) l.resetHeld++;
  l.resetHeldS = nowS;
}

static inline void ethLogLinkText(char *out, size_t size, const EthLog &l)
{
  snprintf(out, size, "answered=%lu low_heap=%lu min_heap=%lu to_wifi=%lu reset_low_heap=%u@%lu", (unsigned long)l.answeredS,
           (unsigned long)l.lowHeapS, (unsigned long)l.lowestHeap, (unsigned long)l.toWifiS, (unsigned)l.resetHeld,
           (unsigned long)l.resetHeldS);
}

// ---- everything together, on the heap: once, at boot, and only when the chip was found ------------------------------
struct EthReset {
  EthResetMachine   m;
  EthResetLimits    limits;
  EthChipWatch      registers;
  EthSilentWatch    silent;
  volatile uint32_t markerHandled;           // written by the event task
  uint8_t           mac[6];
  bool              extraProbe;              // the probe that runs is one of the silent watch, not the one of the minute
  bool              earlyStored;             // an early reset of this boot is in flash
  uint8_t           resets, succeeded;       // since boot, for device/info; they stop at 255
  uint8_t           lastTrigger;
  uint8_t           badRegisters;            // of the last bad sample
  uint8_t           appStuck;                // TASK-3838: checks in a row with web requests, no answer and almost no memory
  bool              appNoted;                // the record of a stuck gateway that may not restart is written, once per boot
  EthAwayWatch      away;
  uint32_t          wifiDns;                 // the DNS server of the present WiFi connection, 0 = not seen yet
  uint32_t          lostGateway;             // it had answered when the link of the wire was lost
  EthLog            log;
};

struct EthResetInfo { uint8_t resets, succeeded, lastTrigger, badRegisters; };

static inline void ethResetWatchClear(EthReset &r)
{
  memset(&r.registers, 0, sizeof(r.registers));
  memset(&r.silent, 0, sizeof(r.silent));
}
