/*
***************************************************************************
*  Program  : BootEarlyPath.h
*  Purpose  : pure boot decisions of ADR-369 and ADR-335 (an OTGW32 waits for the cable before WiFi, and
*             the boot-loop guard). No Arduino, no globals: the host tests
*             (tests/test_boot_early_ethernet.py) compile this file as it is.
***************************************************************************
*/
#pragma once
#include <stdint.h>

// ADR-369 (amends ADR-363 and ADR-335): at boot an OTGW32 waits for the cable before it starts WiFi, with and without stored
// WiFi. Two waits: 5 s for the link, from the start of the W5500 (two readings of the PHY), and 10 s for the address, from the
// first moment the link was seen. Neither is measured on a unit yet. Nothing in this file reads a clock or waits: the caller
// passes the times and asks again on every pass.
#define BOOT_ETH_LINK_WAIT_MS 5000UL
#define BOOT_ETH_DHCP_WAIT_MS 10000UL

enum BootLinkOutcome : uint8_t {
  BOOT_LINK_WAIT = 0,             // ask again on the next pass
  BOOT_LINK_SKIP_PORTAL = 1,      // link and address: run on Ethernet, no WiFi association, no portal
  BOOT_LINK_PORTAL_NO_LINK = 2,   // no link at 5 s, or lost after that: startWiFi() (stored WiFi connects, none opens the portal)
  BOOT_LINK_PORTAL_NO_ADDRESS = 3 // link but no address 10 s after the link: startWiFi()
};

// waitedMs: since the start of the W5500. sinceLinkMs: since the link was first seen; a link that goes and comes back does not
// start it again.
static inline BootLinkOutcome bootLinkRule(bool linkUp, bool hasAddress, uint32_t waitedMs, uint32_t sinceLinkMs)
{
  if (!linkUp) return waitedMs < BOOT_ETH_LINK_WAIT_MS ? BOOT_LINK_WAIT : BOOT_LINK_PORTAL_NO_LINK;   // also with an address: a fixed address is there without a cable
  if (hasAddress) return BOOT_LINK_SKIP_PORTAL;
  return sinceLinkMs < BOOT_ETH_DHCP_WAIT_MS ? BOOT_LINK_WAIT : BOOT_LINK_PORTAL_NO_ADDRESS;
}

// ADR-335 Decision 5: boot-loop guard. The record lives in RTC slow memory (RTC_NOINIT, at 0x50000220 or higher per ADR-239);
// RTC_NOINIT holds random data after a power-on, so a power-on or a wrong magic value starts it again from zero.
// Only a crash counts (Robert, DM 1580900184504672380, option B): a software restart (portal timeout, OTA, REST reboot) or a
// USB reset neither counts nor clears, so crash, software restart, crash still closes the guard.
#define BOOT_GUARD_MAGIC          0x4F544542UL   // "OTEB"
#define BOOT_GUARD_MAX_CRASHES    2              // crashed early-path boots in a row, without a stable run between them
#define BOOT_STABLE_MS            120000UL       // stable = this much uptime on the early path (not the end of setup(): the TASK-1730 crash came later, in w5500_tsk)

// What this boot's reset reason says about the previous boot. powerOn is platformIsResetButtonOrPowerOn(): a power-on, a
// reset-button press and, on the ESP32-S3, a chip-level brown-out and a chip-level super watchdog (raw code 0x01, ADR-238).
// exccause is platformExccause(): 1 panic, 2 interrupt watchdog, 3 task watchdog, 4 other watchdog (main, RTC and the
// system-level super watchdog), 5 brown-out; 0 for everything else (software restart, USB, JTAG, deep sleep, unknown).
enum class BootResetKind : uint8_t {
  PowerOn = 0,   // clears the record
  Crash   = 1,   // adds one when the previous boot took the early path and had not run BOOT_STABLE_MS
  Other   = 2    // neither counts nor clears
};

static inline BootResetKind bootResetKind(bool powerOn, uint32_t exccause)
{
  if (powerOn) return BootResetKind::PowerOn;
  if (exccause >= 1 && exccause <= 5) return BootResetKind::Crash;
  return BootResetKind::Other;
}

struct BootEarlyGuard {
  uint32_t magic;
  uint8_t  crashed;   // early-path boots in a row that ended in a crash before a stable run
  uint8_t  pending;   // 1: the previous boot took the early path and had not reached a stable run (every boot consumes it)
  uint8_t  pad[2];
};
static_assert(sizeof(BootEarlyGuard) == 8, "BootEarlyGuard is an 8 byte RTC_NOINIT record (ADR-239 budget)");

// Call once per boot, before the decision, with the kind of THIS boot's reset reason.
static inline void bootGuardNormalise(BootEarlyGuard& g, BootResetKind kind)
{
  if (kind == BootResetKind::PowerOn || g.magic != BOOT_GUARD_MAGIC || g.crashed > BOOT_GUARD_MAX_CRASHES || g.pending > 1) {
    g.magic = BOOT_GUARD_MAGIC;
    g.crashed = 0;
    g.pending = 0;
    return;
  }
  if (kind == BootResetKind::Crash && g.pending && g.crashed < BOOT_GUARD_MAX_CRASHES) g.crashed++;
  g.pending = 0;   // the flag described the previous boot only
}
static inline bool bootGuardAllows(const BootEarlyGuard& g) { return g.crashed < BOOT_GUARD_MAX_CRASHES; }
// The boot takes the early path: until BOOT_STABLE_MS of uptime, a crash of this boot counts.
static inline void bootGuardEnterEarly(BootEarlyGuard& g) { g.pending = 1; }
// Uptime on the early path reached BOOT_STABLE_MS.
static inline void bootGuardStable(BootEarlyGuard& g) { g.crashed = 0; g.pending = 0; }
static inline bool bootGuardStableDue(uint32_t uptimeMs) { return uptimeMs >= BOOT_STABLE_MS; }
