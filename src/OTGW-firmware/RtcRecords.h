/*
***************************************************************************
*  Program  : RtcRecords.h
*  Purpose  : TASK-3848: the records that survive a restart in RTC slow memory, each at a fixed place.
*             No Arduino, no clock: the host tests compile this file as it is.
*  The linker chose the order of the seven separate variables before, and it changed from build to build. New firmware rejects a
*  record that moved (its magic word is not there), so what the old firmware kept was lost at the update. In one struct the source
*  sets the order. It is the order of the last public release before this file, so nothing moves at that update.
*
*  Rules, checked by the compiler here and against the last public release by scripts/check_rtc_layout.py:
*   - a new record goes behind the last one, never in between;
*   - a record that is no longer used keeps its member and its RTC_RECORD line; only the code that uses it goes;
*   - a record never changes size. A field that gets another meaning needs a new magic word.
*  The memory is garbage after a power-on, so every record starts with a magic word that its user checks.
***************************************************************************
*/
#pragma once
#include <stddef.h>
#include <stdint.h>
#include "BootEarlyPath.h"            // BootEarlyGuard

struct BoardHintRtc { uint32_t magic; uint8_t mode; };   // OTGW-firmware.ino

#define FS_OTA_RTC_DATA_BYTES 7424    // RTC slow 7680 B, minus the other records, safeboot's 32 B and a margin
#define FS_OTA_RTC_SLOTS      3
struct FsOtaRtcSnapshot {             // OTGW-ModUpdateServer-esp32.h
  uint32_t magic;
  uint32_t crc;                       // over len[] and the used part of data[]
  uint16_t len[FS_OTA_RTC_SLOTS];     // 0 = slot empty
  uint16_t consistent;                // 1 = the partition holds a complete image or a fresh format again
  uint8_t  data[FS_OTA_RTC_DATA_BYTES];
};

struct RebootReasonRtc {              // helperStuff.ino
  uint32_t magic;
  char     reason[48];
};

struct EthDeadRtc {                   // networkStuff.ino
  uint32_t magic;
  uint32_t count;
  uint32_t gateway;
};

struct WifiDeadRestartRtc {           // networkStuff.ino
  uint32_t magic;
  uint32_t count;
};

struct WifiSkipPortalRtc {            // networkStuff.ino
  uint32_t magic;
  uint32_t marked;                    // 1: the previous run ended in a WiFi supervisor restart
};

struct RtcRecords {
  BoardHintRtc       boardHint;
  FsOtaRtcSnapshot   fsOta;
  RebootReasonRtc    rebootReason;
  EthDeadRtc         ethDead;
  WifiDeadRestartRtc wifiDeadRestarts;
  WifiSkipPortalRtc  wifiSkipPortal;
  BootEarlyGuard     bootGuard;       // Ethernet.ino
};
static RTC_NOINIT_ATTR RtcRecords g_rtcRecords;

// One line per record: type, name in the code, member, place in the struct, size. scripts/check_rtc_layout.py reads these lines.
#define RTC_RECORD(type, name, member, place, bytes) \
  static_assert(offsetof(RtcRecords, member) == (place), #name " moved: the update would lose what the old firmware kept"); \
  static_assert(sizeof(RtcRecords::member) == (bytes), #name " changed size"); \
  static type& name = g_rtcRecords.member
RTC_RECORD(BoardHintRtc,       g_rtcBoardHint,        boardHint,        0x0000, 8);
RTC_RECORD(FsOtaRtcSnapshot,   g_fsOtaRtc,            fsOta,            0x0008, 7440);
RTC_RECORD(RebootReasonRtc,    g_rtcRebootReason,     rebootReason,     0x1D18, 52);
RTC_RECORD(EthDeadRtc,         g_rtcEthDead,          ethDead,          0x1D4C, 12);
RTC_RECORD(WifiDeadRestartRtc, g_rtcWifiDeadRestarts, wifiDeadRestarts, 0x1D58, 8);
RTC_RECORD(WifiSkipPortalRtc,  g_rtcWifiSkipPortal,   wifiSkipPortal,   0x1D60, 8);
RTC_RECORD(BootEarlyGuard,     g_rtcBootGuard,        bootGuard,        0x1D68, 8);
#undef RTC_RECORD
static_assert(sizeof(RtcRecords) == 0x1D70, "a new record needs its own RTC_RECORD line");
