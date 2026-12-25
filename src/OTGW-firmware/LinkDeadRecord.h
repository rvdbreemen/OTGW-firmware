/*
***************************************************************************
*  Program  : LinkDeadRecord.h
*  Purpose  : TASK-3628: the record of a dead wired link, kept over a power cycle, and the heartbeat of the lwIP thread.
*             Pure rules and layout: no Arduino, no clock, no storage, so the host test
*             (tests/test_link_dead_record_3628.py) compiles this file as it is. networkStuff.ino fills the record at a
*             dead verdict and stores it; device/info shows it.
*  Privacy  : no hardware address, network address or host name in here, on purpose.
***************************************************************************
*/
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define LINK_DEAD_RECORD_VERSION     2       // 1 = without the chip state at the end
#define LINK_DEAD_RECORD_SLOT        97      // platformRtcWrite() slot (NVS key "s97"); 96 is the portal state
#define LINK_DEAD_RECORD_MAX_WRITES  3       // records stored per boot: the storage is flash. Plus one write for the chip state

#define LINK_DEAD_AGE_NEVER   0xFFFF         // no such event since boot
#define LINK_DEAD_AGE_MAX     0xFFFE         // this many seconds or more

#define LINK_DEAD_F_LINK      0x01           // the interface reported link up
#define LINK_DEAD_F_ADDRESS   0x02           // the interface had an address
#define LINK_DEAD_F_WIRED     0x04           // Ethernet was the active transport
#define LINK_DEAD_F_POST_FAIL 0x08           // the last lwIP heartbeat was refused (queue full or no memory)

// The recovery step that follows the verdict (ADR-364 point 5). Builds without recovery steps always wrote 0.
#define LINK_DEAD_STEP_NONE    0             // none: no stored WiFi and the restart cap is reached
#define LINK_DEAD_STEP_WIFI    1             // hold the wire and switch to the stored WiFi
#define LINK_DEAD_STEP_RESTART 2             // no stored WiFi: restart
#define LINK_DEAD_STEP_CHIP    3             // TASK-3740: reset of the W5500. deadProbes tells why: 0 registers, 3 silent wire, 8 verdict
#define LINK_DEAD_STEP_APP     4             // TASK-3838 (ADR-399): restart, the wire works but no web request is answered for lack of memory

struct LinkDeadEntry {
  uint32_t uptimeS;        // since boot, at the verdict
  uint32_t epochS;         // wall clock, 0 = clock not set
  uint32_t bootCount;      // which boot, for a unit without a clock
  uint32_t freeHeap;
  uint32_t maxBlock;
  uint16_t mqttAgeS;       // the witnesses: seconds since each last showed traffic
  uint16_t restAgeS;
  uint16_t streamAgeS;
  uint16_t lwipStillS;     // seconds since the lwIP thread last answered the heartbeat
  uint16_t driverStillS;   // seconds since the run time of the Ethernet driver task last advanced
  uint16_t ethBegins;      // the counters of Ethernet.ino at the verdict
  uint16_t dnsRenews;
  uint16_t dnsLostAtSwitch;
  uint16_t linkBlips;
  uint8_t  deadProbes;
  uint8_t  flags;          // LINK_DEAD_F_*
  uint8_t  verdictNr;      // 1 = first dead verdict of the boot
  uint8_t  nextStep;       // LINK_DEAD_STEP_*
  uint16_t reserved;
};

// The state of the W5500 at the first dead verdict of a boot. Three registers separate the candidates: VERSIONR not 0x04
// = the chip or the bus is silent; Sn_MR low 4 bits not 4 = the chip lost its setup; Sn_SR 0x00 = the socket is closed.
// With Sn_SR 0x42 the socket is open, and Sn_CR, Sn_IR and Sn_TX_FSR tell whether a send is stuck.
enum LinkChipReg : uint8_t { LINK_CHIP_VERSIONR, LINK_CHIP_SN_MR, LINK_CHIP_SN_SR, LINK_CHIP_SN_CR, LINK_CHIP_SN_IR,
                             LINK_CHIP_SN_TX_FSR, LINK_CHIP_REGS };

// Why there is, or is not, a chip state.
#define LINK_CHIP_NONE         0             // no dead verdict of a build that reads the chip
#define LINK_CHIP_STARTED      1             // stored before the read: found after a restart, the read never came back
#define LINK_CHIP_DONE         2             // read; the code per register says how it went
#define LINK_CHIP_DRIVER_DEAD  3             // not read: the driver task does not run, it may hold the SPI lock
#define LINK_CHIP_DRIVER_BUSY  4             // not read: the driver task runs without a pause, the loop could wait long

// Per register. The value counts only with OK or CHANGED.
#define LINK_CHIP_E_OK         0             // two reads gave the same value
#define LINK_CHIP_E_DRIVER     1             // the driver call reported an error
#define LINK_CHIP_E_CHANGED    2             // two reads differ, the value is the last one
#define LINK_CHIP_E_NOT_READ   3

struct LinkDeadChip {
  uint8_t  state;                    // LINK_CHIP_*
  uint8_t  driverBusyPct;            // share of the last second or so in which the driver task ran
  uint8_t  code[LINK_CHIP_REGS];     // LINK_CHIP_E_*
  uint16_t value[LINK_CHIP_REGS];
};

// One blob, so the pair is never half updated: the first dead verdict of a boot and the latest one. The chip state belongs
// to the first one. It stands last, so a stored version 1 record is the start of this one.
struct LinkDeadRecord {
  uint8_t       version;
  uint8_t       entrySize;
  uint16_t      reserved;
  LinkDeadEntry first;
  LinkDeadEntry latest;
  LinkDeadChip  chip;
};
#define LINK_DEAD_RECORD_SIZE_V1  offsetof(LinkDeadRecord, chip)
static_assert(sizeof(LinkDeadEntry) == 44, "stored layout: a change needs a new LINK_DEAD_RECORD_VERSION");
static_assert(sizeof(LinkDeadChip) == 20, "stored layout: a change needs a new LINK_DEAD_RECORD_VERSION");
static_assert(LINK_DEAD_RECORD_SIZE_V1 == 92, "a stored version 1 record has 92 bytes");
static_assert(sizeof(LinkDeadRecord) == 112, "stored layout: a change needs a new LINK_DEAD_RECORD_VERSION");

static inline void linkChipClear(LinkDeadChip &c, uint8_t state)
{
  memset(&c, 0, sizeof(c));
  c.state = state;
  for (uint8_t i = 0; i < LINK_CHIP_REGS; i++) c.code[i] = LINK_CHIP_E_NOT_READ;
}

// May the loop take the SPI lock now? That lock has no time limit and the driver task needs it at least once a second, so
// a driver task that ran a moment ago proves that nobody keeps it. A driver task that never pauses (it can loop on a
// corrupt frame length) takes the lock again and again at a higher priority than the loop.
#define LINK_CHIP_DRIVER_FRESH_S   5
#define LINK_CHIP_DRIVER_BUSY_PCT  50        // a choice, not measured: above half of a core is not normal traffic
static inline uint8_t linkChipMayRead(uint16_t driverStillS, uint8_t driverBusyPct)
{
  if (driverStillS >= LINK_CHIP_DRIVER_FRESH_S) return LINK_CHIP_DRIVER_DEAD;   // LINK_DEAD_AGE_NEVER as well
  if (driverBusyPct >= LINK_CHIP_DRIVER_BUSY_PCT) return LINK_CHIP_DRIVER_BUSY;
  return LINK_CHIP_DONE;
}

// Share of the time that a task ran: runUs is its run time in us, over elapsedMs.
static inline uint8_t linkBusyPct(uint32_t runUs, uint32_t elapsedMs)
{
  if (elapsedMs == 0) return 0;
  const uint32_t pct = runUs / 10UL / elapsedMs;
  return (pct > 100) ? 100 : (uint8_t)pct;
}

// Reads the registers through read(offset, control, data, length), which returns true when the driver reported an error.
// offset and control are the two parts of a W5500 SPI frame: control = block << 3 (0 common, 1 socket 0), read, variable
// length. The whole set is read twice, so a register that moves, or a bus that gives noise, shows as CHANGED. A silent
// chip gives no error at all: the ESP32 drives the clock and every register then reads 0x00 or 0xFF.
// Offsets from the W5500 datasheet. Sn_SR is 0x0003 there (p. 49); the ESP-IDF driver header says 0x0004, which is Sn_PORT.
template <typename ReadFn>
static inline void linkChipRead(LinkDeadChip &c, ReadFn read)
{
  static const struct { uint8_t offset, control, size; } REGS[LINK_CHIP_REGS] = {
    { 0x39, 0x00, 1 }, { 0x00, 0x08, 1 }, { 0x03, 0x08, 1 }, { 0x01, 0x08, 1 }, { 0x02, 0x08, 1 }, { 0x20, 0x08, 2 } };
  for (uint8_t pass = 0; pass < 2; pass++) {
    for (uint8_t i = 0; i < LINK_CHIP_REGS; i++) {
      uint8_t b[2] = { 0, 0 };
      if (read(REGS[i].offset, REGS[i].control, b, REGS[i].size)) { c.code[i] = LINK_CHIP_E_DRIVER; continue; }
      if (c.code[i] == LINK_CHIP_E_DRIVER) continue;   // one failed read is enough to distrust the register
      const uint16_t v = (REGS[i].size == 2) ? (uint16_t)((b[0] << 8) | b[1]) : b[0];
      c.code[i]  = (pass == 0 || v == c.value[i]) ? LINK_CHIP_E_OK : LINK_CHIP_E_CHANGED;
      c.value[i] = v;
    }
  }
  c.state = LINK_CHIP_DONE;
}

// Seconds between two millis() values, saturating. seen=false: there was no such event since boot.
static inline uint16_t linkDeadAgeS(bool seen, uint32_t nowMs, uint32_t thenMs)
{
  if (!seen) return LINK_DEAD_AGE_NEVER;
  const uint32_t s = (uint32_t)(nowMs - thenMs) / 1000UL;
  return (s >= LINK_DEAD_AGE_MAX) ? (uint16_t)LINK_DEAD_AGE_MAX : (uint16_t)s;
}

static inline bool linkDeadRecordValid(const LinkDeadRecord &r)
{
  return r.version == LINK_DEAD_RECORD_VERSION && r.entrySize == sizeof(LinkDeadEntry) && r.first.verdictNr != 0;
}

// r starts with a record of version 1 (92 bytes read from flash): make it a version 2 record without a chip state.
static inline bool linkDeadRecordFromV1(LinkDeadRecord &r)
{
  if (r.version != 1) return false;
  r.version = LINK_DEAD_RECORD_VERSION;
  memset(&r.chip, 0, sizeof(r.chip));
  return linkDeadRecordValid(r);
}

// Adds an entry; verdicts numbers the entries of this boot. The first one replaces what an earlier boot left, later ones
// only move "latest". follow: the step after a chip reset that did not help, it keeps the number of that reset.
static inline void linkDeadRecordAdd(LinkDeadRecord &r, LinkDeadEntry e, uint8_t &verdicts, bool follow)
{
  if (!follow && verdicts < 0xFF) verdicts++;
  e.verdictNr = verdicts;
  if (verdicts == 1 && !follow) {
    memset(&r, 0, sizeof(r));
    r.version   = LINK_DEAD_RECORD_VERSION;
    r.entrySize = (uint8_t)sizeof(LinkDeadEntry);
    r.first     = e;
    linkChipClear(r.chip, LINK_CHIP_STARTED);
  }
  r.latest = e;
}

static inline int linkDeadAgeOut(uint16_t age) { return (age == LINK_DEAD_AGE_NEVER) ? -1 : (int)age; }

// One line of key=value for device/info; an age of -1 means never.
#define LINK_DEAD_TEXT_SIZE 320
static inline void linkDeadEntryText(char *buf, size_t size, const LinkDeadEntry &e)
{
  snprintf(buf, size,
           "nr=%u boot=%lu up=%lu t=%lu link=%u ip=%u wired=%u probes=%u lwip=%d post_fail=%u drv=%d mqtt=%d rest=%d "
           "stream=%d heap=%lu block=%lu begins=%u renews=%u dns_lost=%u blips=%u step=%u",
           (unsigned)e.verdictNr, (unsigned long)e.bootCount, (unsigned long)e.uptimeS, (unsigned long)e.epochS,
           (e.flags & LINK_DEAD_F_LINK) ? 1u : 0u, (e.flags & LINK_DEAD_F_ADDRESS) ? 1u : 0u,
           (e.flags & LINK_DEAD_F_WIRED) ? 1u : 0u, (unsigned)e.deadProbes, linkDeadAgeOut(e.lwipStillS),
           (e.flags & LINK_DEAD_F_POST_FAIL) ? 1u : 0u, linkDeadAgeOut(e.driverStillS), linkDeadAgeOut(e.mqttAgeS),
           linkDeadAgeOut(e.restAgeS), linkDeadAgeOut(e.streamAgeS), (unsigned long)e.freeHeap,
           (unsigned long)e.maxBlock, (unsigned)e.ethBegins, (unsigned)e.dnsRenews, (unsigned)e.dnsLostAtSwitch,
           (unsigned)e.linkBlips, (unsigned)e.nextStep);
}

// The chip state as one line for device/info. A value of -1 was not read or its read failed; *_e is the code.
static inline int linkChipOut(const LinkDeadChip &c, uint8_t reg)
{
  return (c.code[reg] == LINK_CHIP_E_OK || c.code[reg] == LINK_CHIP_E_CHANGED) ? (int)c.value[reg] : -1;
}
static inline void linkDeadChipText(char *buf, size_t size, const LinkDeadChip &c)
{
  snprintf(buf, size,
           "state=%u busy=%u ver=%d ver_e=%u mr=%d mr_e=%u sr=%d sr_e=%u cr=%d cr_e=%u ir=%d ir_e=%u fsr=%d fsr_e=%u",
           (unsigned)c.state, (unsigned)c.driverBusyPct,
           linkChipOut(c, LINK_CHIP_VERSIONR), (unsigned)c.code[LINK_CHIP_VERSIONR],
           linkChipOut(c, LINK_CHIP_SN_MR), (unsigned)c.code[LINK_CHIP_SN_MR],
           linkChipOut(c, LINK_CHIP_SN_SR), (unsigned)c.code[LINK_CHIP_SN_SR],
           linkChipOut(c, LINK_CHIP_SN_CR), (unsigned)c.code[LINK_CHIP_SN_CR],
           linkChipOut(c, LINK_CHIP_SN_IR), (unsigned)c.code[LINK_CHIP_SN_IR],
           linkChipOut(c, LINK_CHIP_SN_TX_FSR), (unsigned)c.code[LINK_CHIP_SN_TX_FSR]);
}

// The heartbeat of the lwIP thread. At most one is outstanding, so a stuck thread does not get its queue filled. The
// measure is "waiting for X ms", not "last answer X ms ago": a loop that stood still itself is no lwIP stall.
#define LINK_HB_INTERVAL_MS   1000UL
#define LINK_HB_SLOW_MS       250UL      // no call into lwIP while an answer is out this long
#define LINK_HB_STUCK_MS      5000UL     // this long: a probe that is due counts as unanswered
struct LinkHeartbeat {
  bool     waiting;        // asked and not answered
  bool     refused;        // the last post was refused
  bool     answered;       // answered at least once since boot
  uint32_t askedMs;        // the first ask of the run that waits
  uint32_t lastPostMs;     // 0 = never posted
  uint32_t answerMs;
  uint32_t ackSeen;        // answer counter at the last look
};

// Returns true when the caller must post now. ackCount is the counter the lwIP thread increments.
static inline bool linkHbTick(LinkHeartbeat &h, uint32_t nowMs, uint32_t ackCount)
{
  if (ackCount != h.ackSeen) {
    h.ackSeen  = ackCount;
    h.waiting  = false;
    h.refused  = false;
    h.answered = true;
    h.answerMs = nowMs;
  }
  if (h.waiting && !h.refused) return false;   // one outstanding, never more
  return h.lastPostMs == 0 || (uint32_t)(nowMs - h.lastPostMs) >= LINK_HB_INTERVAL_MS;
}

static inline void linkHbPosted(LinkHeartbeat &h, uint32_t nowMs, bool accepted)
{
  if (!h.waiting) h.askedMs = nowMs;
  h.waiting    = true;
  h.refused    = !accepted;
  h.lastPostMs = nowMs ? nowMs : 1;
}

static inline bool linkHbWaitsFor(const LinkHeartbeat &h, uint32_t nowMs, uint32_t ms)
{
  return h.waiting && (uint32_t)(nowMs - h.askedMs) >= ms;
}
