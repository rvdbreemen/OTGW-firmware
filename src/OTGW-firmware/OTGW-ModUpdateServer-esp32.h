/*
***************************************************************************
**  Program  : OTGW-ModUpdateServer-esp32.h
**  Version  : v2.1.0-beta.12
**
**  ESP32 OTA update server — functional equivalent of the ESP8266
**  OTGW-ModUpdateServer with Nodoshop hardware watchdog feeding.
**
**  TASK-865.11 (ADR-123 Phase 3): rewritten against ESPAsyncWebServer.
**  The OTA endpoint moved from the synchronous upload model (the
**  START/WRITE/END/ABORTED lifecycle polled by the loop() client pump) onto
**  the AsyncWebServer onUpload(filename,index,data,len,final) callback. The
**  callback runs on the single AsyncTCP service task; handlers are serialized
**  on that task, so the per-request member state below is safe (no concurrency,
**  no overlap between two uploads). The load-bearing flash logic — merged-binary
**  app-slot extraction, the I2C hardware-watchdog feed per write chunk, the
**  filesystem-vs-firmware target split, and the deferred-reboot-from-loop()
**  contract — is carried over unchanged; only the argument plumbing differs.
**
**  Async vs sync mapping notes:
**    - index==0 is UPLOAD_FILE_START; final==true is UPLOAD_FILE_END. The final
**      chunk carries BOTH data and final==true, so we write first, then finalize.
**    - There is no UPLOAD_FILE_ABORTED callback. request->onDisconnect() runs the
**      abort cleanup, guarded so it does not double-act after a clean upload.
**    - The async upload callback delivers the UPLOADED FILE's name (firmware.bin /
**      littlefs.bin), NOT the multipart form-field name the sync server exposed via
**      upload.name. Target detection therefore keys off the `cmd` query param the
**      form posts (cmd=0 firmware, cmd=100 filesystem) — reliably present at
**      index==0 — instead of the field name. The uploaded filename's
**      ".littlefs.bin" suffix is used as a fallback signal.
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.
***************************************************************************
*/

#ifndef OTGW_MOD_UPDATE_SERVER_ESP32_H
#define OTGW_MOD_UPDATE_SERVER_ESP32_H

#include <ESPAsyncWebServer.h>
#include <Update.h>
#include <esp_ota_ops.h>       // esp_ota_get_running/next_update_partition — single-app-slot OTA guard
#include <esp_partition.h>     // esp_partition_find_first — full LittleFS partition size
#include <StreamString.h>
#include <atomic>
#include <LittleFS.h>
#include <Preferences.h>       // ADR-191: hostname/password mirror for the safeboot updater
#include "Wire.h"
#include <esp_rom_crc.h>     // TASK-1774: CRC32 of the RTC snapshot (ROM, no flash cost)
#include "webServerCompat.h"   // webBeginRequest / webSendP / webSend / g_responseSent

// External declarations (same as the sync variant)
extern OTGWState state;
extern std::atomic<bool> LittleFSmounted;
extern bool updateLittleFSStatus(const char *probePath);
extern bool updateLittleFSStatus(const __FlashStringHelper *probePath);
extern bool writeSettings(bool show);
extern void settingsMarkClean();
extern void settingsMarkDirty();
extern bool settingsFileUnread();          // TASK-4019: settings.ini is on flash, but RAM holds defaults
extern void satPersistAllToFs();           // TASK-1286: SAT learned state, RAM -> LittleFS
extern bool satStateLoaded();              // TASK-1771: initSAT() has loaded the SAT files into RAM
extern void saveOtSupportFilesForced();    // TASK-1286: OT profile files, RAM -> LittleFS
extern void blinkLEDnow(uint8_t);
extern bool checkHttpAuth();
extern void requestDeferredReboot(const char *reason);

#ifndef Debug
  #define Debug(...)      ({ OTGWSerial.print(__VA_ARGS__); })
  #define Debugln(...)    ({ OTGWSerial.println(__VA_ARGS__); })
  #define Debugf(...)     ({ OTGWSerial.printf_P(__VA_ARGS__); })
#endif

// TASK-959 guard: true only when a second OTA app slot exists that is not the
// running one, so the running firmware can write a firmware image itself.
// Every 4MB table we ship has one OTA app slot (app0 = ota_0): the old table
// (app0 only) and the ADR-191 safeboot table (safeboot = factory + app0). With
// one OTA slot, IDF esp_ota_get_next_update_partition(NULL) returns that slot
// even though it is running (esp_ota_ops.c: default_ota = the first OTA slot),
// so Update.begin() would pick it and the writes after it would erase the
// running firmware (Updater.cpp: begin() picks the slot, writing erases it). _handleUploadStart checks
// this before any write; it is the safety boundary, the /update page hint is not.
inline bool hasSpareAppOtaSlot() {
  const esp_partition_t *running  = esp_ota_get_running_partition();
  const esp_partition_t *nextSlot = esp_ota_get_next_update_partition(nullptr);
  return nextSlot != nullptr && nextSlot != running;
}

// ---------------------------------------------------------------------------
// ADR-191: firmware updates over WiFi on 4MB boards through the safeboot
// updater in the app/factory partition (safeboot/src/main.cpp).
// ---------------------------------------------------------------------------

// NVS namespace shared with the safeboot updater.
static const char SAFEBOOT_NVS_NS[] = "otgw-sb";

inline const esp_partition_t *safebootPartition() {
  return esp_partition_find_first(ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_APP_FACTORY, nullptr);
}

// True when a factory partition holds a safeboot app and we are not running
// from it. Checks the app descriptor (magic word), so the handover never sends
// the bootloader to an empty factory partition.
inline bool hasSafeboot() {
  const esp_partition_t *sb = safebootPartition();
  if (sb == nullptr || sb == esp_ota_get_running_partition()) return false;
  esp_app_desc_t desc;
  return esp_ota_get_partition_description(sb, &desc) == ESP_OK;
}

// TASK-1819: how a firmware (app) image reaches this unit over WiFi, for
// device/info "firmware_ota":
//   "direct"   a spare OTA app slot: upload the .ino.bin to /update here (no 4MB table has one).
//   "safeboot" ADR-191 layout: POST /safeboot, then upload the .ino.bin to the
//              safeboot updater's /update at the same address.
//   "usb"      old table without a safeboot app: migrate once over USB
//              (flash_otgw --migrate --host <ip>); after that the path is "safeboot".
// The filesystem image goes over WiFi in every case (POST /update?cmd=100 here).
inline const char *firmwareOtaPathFor(bool spareAppSlot, bool safeboot) {
  return spareAppSlot ? "direct" : (safeboot ? "safeboot" : "usb");
}
inline const char *firmwareOtaPath() { return firmwareOtaPathFor(hasSpareAppOtaSlot(), hasSafeboot()); }

// ADR-298 (amends ADR-191): which partition table the unit runs, told by the size of app0 and not by the partition
// names (the +64K table keeps them). device/info "partition_layout":
//   "legacy"    no safeboot app (the table before ADR-191)
//   "safeboot"  app0 2240K (0x230000), LittleFS 768K
//   "safeboot2" app0 2304K (0x240000), LittleFS 704K (ADR-298)
//   "safeboot3" app0 2368K (0x250000), LittleFS 640K
//   "unknown"   any other app0 size
// "partition_layout_expected" is the table this firmware is built for (partitions_otgw_esp32.csv); a unit on another
// one needs the one-time USB migration, and the /update page blocks the one-action update until then.
inline const char *partitionLayoutFor(bool safeboot, uint32_t app0Size) {
  if (!safeboot) return "legacy";
  if (app0Size == 0x230000u) return "safeboot";
  if (app0Size == 0x240000u) return "safeboot2";
  if (app0Size == 0x250000u) return "safeboot3";
  return "unknown";
}
inline const char *partitionLayout() {
  const esp_partition_t *app0 = esp_partition_find_first(ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_APP_OTA_0, nullptr);
  return partitionLayoutFor(hasSafeboot(), app0 ? static_cast<uint32_t>(app0->size) : 0u);
}
// The table this firmware is built for (partitions_otgw_esp32.csv; tests/test_partition_mirrors.py checks it). The same
// word is in the app image as "otgw-layout=<word>": the /update page and scripts/ota_flash.py read it from the IMAGE
// before they send it, so an image for another table is refused while an older running app cannot know about it.
#define OTGW_PARTITION_LAYOUT "safeboot3"
static const char kPartitionLayoutMarker[] __attribute__((used)) = "otgw-layout=" OTGW_PARTITION_LAYOUT;
// Returns the word behind the marker, so the marker is referenced and survives the linker's section gc.
inline const char *partitionLayoutExpected() { return kPartitionLayoutMarker + (sizeof("otgw-layout=") - 1); }

// Mirror the hostname and the admin password into NVS for safeboot, which
// cannot read settings.ini (LittleFS). Writes only on change, so calling it on
// every settings write costs no flash wear. NVS is not encrypted; the password
// is already stored as plain text in settings.ini, so exposure does not grow.
inline void safebootSyncNvs(const char *host, const char *pw) {
  if (safebootPartition() == nullptr) return;   // old layout: nothing to mirror for
  Preferences prefs;
  if (!prefs.begin(SAFEBOOT_NVS_NS, false)) return;
  char cur[41];
  prefs.getString("host", cur, sizeof(cur));
  if (strcmp(cur, host) != 0) prefs.putString("host", host);
  cur[0] = '\0';
  prefs.getString("pw", cur, sizeof(cur));
  if (strcmp(cur, pw) != 0) prefs.putString("pw", pw);
  prefs.end();
}

// Hand over to safeboot: erase the WHOLE otadata partition, so the bootloader
// starts the factory app at the next boot. Erasing one sector is not enough:
// with a single OTA slot a leftover valid entry would point back at ota_0.
inline bool safebootHandover() {
  if (!hasSafeboot()) return false;
  const esp_partition_t *otadata = esp_partition_find_first(
      ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_OTA, nullptr);
  if (otadata == nullptr) return false;
  return esp_partition_erase_range(otadata, 0, otadata->size) == ESP_OK;
}

// --- otadataStale begin (TASK-1919, sliced by test/host/test_otadata_stale.py)
// With one OTA slot, esp_ota_set_boot_partition() writes the SAME seq into the other otadata sector
// (esp_ota_ops.c esp_rewrite_ota_data(): (0 + 1) % 1 + i * 1 with the smallest i >= seq), and the safeboot
// updater calls it twice per update (at its start and in Update.end()): 09's dumps on .61 show
// [0] seq 1 PENDING_VERIFY | [1] seq 1 NEW on the first boot of a new image. When that image fails, the
// bootloader marks [0] ABORTED and boots [1], the same image, a second time instead of the safeboot
// updater (ADR-191 wants the first failure to roll back). The other sector is never useful with one slot:
// the bootloader boots the active entry, and a valid other entry can only point back at the same ota_0.
// Which sector to erase, judged as the bootloader judges (bootloader_common_ota_select_valid() and
// bootloader_common_select_otadata(): highest seq, an equal seq picks sector 0); -1 = erase nothing.
inline bool otadataEntryValid(uint32_t seq, uint32_t state, bool crcOk) {
  return seq != UINT32_MAX && state != 3u /* INVALID */ && state != 4u /* ABORTED */ && crcOk;
}
inline int otadataStaleSector(const uint32_t seq[2], const uint32_t state[2], const bool valid[2]) {
  int active = -1;
  if (valid[0] && valid[1]) active = (seq[0] >= seq[1]) ? 0 : 1;
  else if (valid[0]) active = 0;
  else if (valid[1]) active = 1;
  if (active < 0) return -1;                    // nothing the bootloader boots from here: leave it all
  const int other = active ^ 1;
  if (seq[other] == UINT32_MAX && state[other] == UINT32_MAX) return -1;   // already erased: no flash wear
  // A VALID copy of the active entry is kept: safebootMarkAppValid() writes it before the confirm, so a power
  // loss during the confirm's own erase-then-write of the active sector still boots this image (95's review).
  if (valid[other] && state[other] == 2u /* VALID */ && seq[other] == seq[active]) return -1;
  return other;
}
// --- otadataStale end

// In setup() right after the LittleFS mount (not earlier: see the call site), on the safeboot layout: erase
// the stale other otadata sector, so a failure of this image rolls back to the safeboot updater at once. Writes one line into msg (empty when nothing is done).
inline void safebootDropStaleOtadata(char *msg, size_t msgSize) {
  if (msgSize) msg[0] = '\0';
  if (!hasSafeboot() || esp_ota_get_app_partition_count() != 1) return;
  const esp_partition_t *od = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_OTA, nullptr);
  if (od == nullptr || od->size < 2 * od->erase_size) return;
  esp_ota_select_entry_t e[2];
  if (esp_partition_read(od, 0, &e[0], sizeof(e[0])) != ESP_OK ||
      esp_partition_read(od, od->erase_size, &e[1], sizeof(e[1])) != ESP_OK) return;
  uint32_t seq[2], st[2];
  bool valid[2];
  for (int i = 0; i < 2; i++) {
    seq[i] = e[i].ota_seq;
    st[i] = e[i].ota_state;
    const bool crcOk = e[i].crc == esp_rom_crc32_le(UINT32_MAX, reinterpret_cast<const uint8_t *>(&e[i].ota_seq), 4);
    valid[i] = otadataEntryValid(seq[i], st[i], crcOk);
  }
  const int s = otadataStaleSector(seq, st, valid);
  if (s < 0) return;
  const esp_err_t err = esp_partition_erase_range(od, s * od->erase_size, od->erase_size);
  snprintf_P(msg, msgSize, PSTR("otadata: erased stale sector %d (seq %u state %u; active sector %d seq %u state %u): %s"),
             s, static_cast<unsigned>(seq[s]), static_cast<unsigned>(st[s]), s ^ 1, static_cast<unsigned>(seq[s ^ 1]),
             static_cast<unsigned>(st[s ^ 1]), err == ESP_OK ? "OK" : "FAILED");
}

// TASK-1919 (95's review): esp_ota_mark_app_valid_cancel_rollback() rewrites the active otadata sector in place
// (esp_ota_ops.c rewrite_ota_seq(): erase, then write). Before it, write the other sector as a VALID entry with
// the same seq: a power loss in that window then boots this (health-checked) image from the copy, instead of
// finding no valid otadata and starting the safeboot updater. Only on the one-slot safeboot layout, and only
// when the active entry is the one this image runs from.
inline void safebootWriteValidCopy() {
  if (!hasSafeboot() || esp_ota_get_app_partition_count() != 1) return;
  const esp_partition_t *od = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_OTA, nullptr);
  if (od == nullptr || od->size < 2 * od->erase_size) return;
  esp_ota_select_entry_t e[2];
  if (esp_partition_read(od, 0, &e[0], sizeof(e[0])) != ESP_OK ||
      esp_partition_read(od, od->erase_size, &e[1], sizeof(e[1])) != ESP_OK) return;
  uint32_t seq[2], st[2];
  bool valid[2];
  for (int i = 0; i < 2; i++) {
    seq[i] = e[i].ota_seq;
    st[i] = e[i].ota_state;
    valid[i] = otadataEntryValid(seq[i], st[i],
                                 e[i].crc == esp_rom_crc32_le(UINT32_MAX, reinterpret_cast<const uint8_t *>(&e[i].ota_seq), 4));
  }
  const int active = (valid[0] && valid[1]) ? (seq[0] >= seq[1] ? 0 : 1) : valid[0] ? 0 : valid[1] ? 1 : -1;
  if (active < 0 || st[active] != 1u /* PENDING_VERIFY */) return;
  esp_ota_select_entry_t copy = e[active];
  copy.ota_state = 2u;   // VALID; the CRC covers ota_seq only, so it stays the same
  const uint32_t at = (active ^ 1) * od->erase_size;
  if (esp_partition_erase_range(od, at, od->erase_size) == ESP_OK) esp_partition_write(od, at, &copy, sizeof(copy));
}

// Bootloader app rollback (ADR-191): a new image starts as PENDING_VERIFY
// (verifyRollbackLater() in OTGW-firmware.ino) and must confirm itself, or the
// next reset rolls back to safeboot. Called after the health gate and before any
// planned restart. A no-op when the image is already valid.
inline void safebootMarkAppValid() {
  esp_ota_img_states_t st;
  const esp_partition_t *running = esp_ota_get_running_partition();
  if (running && esp_ota_get_state_partition(running, &st) == ESP_OK &&
      st == ESP_OTA_IMG_PENDING_VERIFY) {
    safebootWriteValidCopy();   // TASK-1919: the fallback for the in-place rewrite below
    esp_ota_mark_app_valid_cancel_rollback();
  }
}

// --- fsOtaRtcSnapshot begin
// TASK-1774 / ADR-233: a filesystem OTA erases the LittleFS partition from its first chunk on, and the image
// it writes ships a default settings.ini. A reset before the restore at the end (a panic, a watchdog, a
// software reset) used to boot on that default and on a lost reboot counter. This snapshot keeps
// settings.ini, reboot_count.txt and reboot_log.txt in RTC slow memory, which survives such resets, the
// rollback to safeboot and the safeboot run (probe 2.0.0-probe1774+370b324 on .63, ADR-233 Evidence); not a
// power cut. Life cycle: filled before LittleFS.end() at upload start (unarmed), armed at the first written
// chunk, marked consistent once the partition holds a complete image or a fresh format again, the settings
// slot dropped by every successful writeSettings(), wiped after the restore and at every boot. A boot that
// finds it armed and not consistent formats the half-written image first: that image mounts but is full and
// takes no write (09 on .63, 2026-11-14). It holds the cleartext secrets of settings.ini (ADR-056): never
// printed, wiped as early as possible.
#define FS_OTA_RTC_MAGIC      0x46534F54UL   // "FSOT"
#define FS_OTA_RTC_MIN_ADDR   0x50000220UL   // the safeboot updater loads 0x20 B at 0x50000200 (TASK-1918)

// The record g_fsOtaRtc, its size and its number of slots are in RtcRecords.h.

// settings.ini first: it is the file that matters most, and the only one the image ships a default of.
static const char *const kFsOtaRtcPath[FS_OTA_RTC_SLOTS] = {"/settings.ini", "/reboot_count.txt", "/reboot_log.txt"};
static const char *const kFsOtaRtcTmp[FS_OTA_RTC_SLOTS]  = {"/settings.tmp", "/reboot_count.tmp", "/reboot_log.t.txt"};

inline bool fsOtaRtcPlaced() { return reinterpret_cast<uintptr_t>(&g_fsOtaRtc) >= FS_OTA_RTC_MIN_ADDR; }

inline size_t fsOtaRtcUsed() {
  size_t used = 0;
  for (size_t i = 0; i < FS_OTA_RTC_SLOTS; i++) used += g_fsOtaRtc.len[i];
  return used;
}

inline uint32_t fsOtaRtcCrc() {
  uint32_t c = esp_rom_crc32_le(0, reinterpret_cast<const uint8_t *>(g_fsOtaRtc.len), sizeof(g_fsOtaRtc.len));
  c = esp_rom_crc32_le(c, reinterpret_cast<const uint8_t *>(&g_fsOtaRtc.consistent), sizeof(g_fsOtaRtc.consistent));
  return esp_rom_crc32_le(c, g_fsOtaRtc.data, static_cast<uint32_t>(fsOtaRtcUsed()));
}

inline void fsOtaRtcWipe() {
  g_fsOtaRtc.magic = 0;
  memset(g_fsOtaRtc.data, 0, sizeof(g_fsOtaRtc.data));
  memset(g_fsOtaRtc.len, 0, sizeof(g_fsOtaRtc.len));
  g_fsOtaRtc.consistent = 0;
  g_fsOtaRtc.crc = 0;
}

inline bool fsOtaRtcArmed() { return g_fsOtaRtc.magic == FS_OTA_RTC_MAGIC; }

inline bool fsOtaRtcValid() {
  return fsOtaRtcArmed() && fsOtaRtcPlaced() && fsOtaRtcUsed() <= sizeof(g_fsOtaRtc.data) && g_fsOtaRtc.crc == fsOtaRtcCrc();
}

// Upload start, while LittleFS is still mounted: copy settings.ini and the counter whole, or not at all when they
// do not fit; the reboot log whole or, when it does not fit, its newest whole lines (ADR-246).
inline void fsOtaRtcFill() {
  fsOtaRtcWipe();
  if (!LittleFSmounted || !fsOtaRtcPlaced()) return;
  size_t used = 0;
  for (size_t i = 0; i < FS_OTA_RTC_SLOTS; i++) {
    File f = LittleFS.open(kFsOtaRtcPath[i], "r");
    if (!f) continue;
    const size_t n = f.size();
    if (n == 0) { f.close(); continue; }
    const size_t room = sizeof(g_fsOtaRtc.data) - used;
    if (n > room && i == FS_OTA_RTC_SLOTS - 1) {
      // ADR-246 (TASK-1931): the reboot log is newest-first, so its newest whole lines are a prefix. Keep the
      // longest prefix that fits and ends with a CRLF, never a partial line; an empty prefix keeps nothing.
      size_t keep = 0;
      const size_t got = f.read(g_fsOtaRtc.data + used, room);
      for (size_t k = got; k >= 2; k--) {
        if (g_fsOtaRtc.data[used + k - 2] == '\r' && g_fsOtaRtc.data[used + k - 1] == '\n') { keep = k; break; }
      }
      memset(g_fsOtaRtc.data + used + keep, 0, room - keep);
      if (keep > 0) {
        g_fsOtaRtc.len[i] = static_cast<uint16_t>(keep);
        used += keep;
      }
      DebugTf(PSTR("[OTA] %s (%u B) does not fit the RTC snapshot (%u B free): kept its newest %u B of whole lines\r\n"),
              kFsOtaRtcPath[i], static_cast<unsigned>(n), static_cast<unsigned>(room), static_cast<unsigned>(keep));
      f.close();
      continue;
    }
    if (n > room) {
      DebugTf(PSTR("[OTA] %s (%u B) does not fit the RTC snapshot (%u B free): not protected during this filesystem write\r\n"),
              kFsOtaRtcPath[i], static_cast<unsigned>(n), static_cast<unsigned>(sizeof(g_fsOtaRtc.data) - used));
      f.close();
      continue;
    }
    if (f.read(g_fsOtaRtc.data + used, n) == n) {
      g_fsOtaRtc.len[i] = static_cast<uint16_t>(n);
      used += n;
    } else {
      memset(g_fsOtaRtc.data + used, 0, n);   // a short read keeps nothing of this file
    }
    f.close();
  }
  DebugTf(PSTR("[OTA] RTC snapshot: %u B of settings, reboot counter and reboot log\r\n"), static_cast<unsigned>(used));
}

// First written chunk: from here the old filesystem is gone, so the snapshot becomes the one to restore.
inline void fsOtaRtcArm() {
  if (fsOtaRtcArmed() || fsOtaRtcUsed() == 0) return;
  g_fsOtaRtc.consistent = 0;
  g_fsOtaRtc.crc = fsOtaRtcCrc();
  g_fsOtaRtc.magic = FS_OTA_RTC_MAGIC;
}

// The partition holds a complete image (right after Update.end()) or a fresh format again: a reset from here on
// needs the restore, not a format.
inline void fsOtaRtcMarkConsistent() {
  if (!fsOtaRtcArmed() || g_fsOtaRtc.consistent) return;
  g_fsOtaRtc.consistent = 1;
  g_fsOtaRtc.crc = fsOtaRtcCrc();
}

// Every successful writeSettings(): settings.ini on flash is now newer than the snapshot's copy. Not while the
// partition still holds a half-written image: the boot formats that, so the snapshot's copy is the one left.
inline void fsOtaRtcDropSettings() {
  if (!fsOtaRtcArmed() || !g_fsOtaRtc.consistent || g_fsOtaRtc.len[0] == 0) return;
  const size_t n = g_fsOtaRtc.len[0];
  const size_t rest = fsOtaRtcUsed() - n;
  memmove(g_fsOtaRtc.data, g_fsOtaRtc.data + n, rest);
  memset(g_fsOtaRtc.data + rest, 0, n);
  g_fsOtaRtc.len[0] = 0;
  if (fsOtaRtcUsed() == 0) fsOtaRtcWipe();
  else g_fsOtaRtc.crc = fsOtaRtcCrc();
}

// Write the files of a valid snapshot back. The counter and the log only fill a missing or empty file (ADR-233);
// settings.ini, when asked for, replaces what is there. A skipped slot still counts for the offset of the next one.
inline void fsOtaRtcRestoreSlots(bool withSettings) {
  size_t off = 0;
  for (size_t i = 0; i < FS_OTA_RTC_SLOTS; i++) {
    const size_t n = g_fsOtaRtc.len[i];
    if (n == 0) continue;
    bool need = (i == 0) && withSettings;
    if (i > 0) {
      File cur = LittleFS.open(kFsOtaRtcPath[i], "r");
      need = !cur || cur.size() == 0;
      if (cur) cur.close();
    }
    if (need) {
      File t = LittleFS.open(kFsOtaRtcTmp[i], "w");
      const size_t w = t ? t.write(g_fsOtaRtc.data + off, n) : 0;
      if (t) t.close();
      const bool ok = fsCommitTempFile(kFsOtaRtcTmp[i], kFsOtaRtcPath[i], w == n ? n : 0);
      DebugTf(PSTR("[OTA] Restored %s from the RTC snapshot (%u B): %s\r\n"), kFsOtaRtcPath[i],
              static_cast<unsigned>(n), ok ? "OK" : "FAILED");
    }
    off += n;
  }
}

// setup(), after the mount and before readSettings(): an armed, valid snapshot means a filesystem write
// started and its restore never finished. When the write itself was cut off, the half-written image is formatted
// first and marked incomplete (TASK-1495: the web UI files are gone, the user uploads the filesystem again).
// settings.ini is always taken from the snapshot (the image's default must not win); the counter and the log only
// fill a missing or empty file. Then the snapshot is wiped, also on failure.
inline void fsOtaRtcRestoreAtBoot(bool mounted) {
  if (!fsOtaRtcArmed()) return;   // nothing armed; a power-on leaves garbage without the magic
  if (!fsOtaRtcValid()) {
    DebugTln(F("[OTA] RTC snapshot invalid: ignored"));
    fsOtaRtcWipe();
    return;
  }
  unsigned long formatMs = 0;
  if (!g_fsOtaRtc.consistent) {   // the reset came during the image write: that half image takes no write
    const unsigned long t0 = millis();
    LittleFS.end();
    const bool formatted = LittleFS.format();
    mounted = LittleFS.begin();
    LittleFSmounted = mounted;
    formatMs = millis() - t0;
    DebugTf(PSTR("[OTA] Half-written filesystem image after a reset: format %s, mount %s (%lu ms)\r\n"),
            formatted ? "OK" : "FAILED", mounted ? "OK" : "FAILED", formatMs);
  }
  if (!mounted) {
    DebugTln(F("[OTA] RTC snapshot not restored: LittleFS not mounted"));
    fsOtaRtcWipe();
    return;
  }
  if (!g_fsOtaRtc.consistent) {   // TASK-1495 marker: the web UI is gone until the filesystem is uploaded again
    File m = LittleFS.open(FS_UPDATE_INCOMPLETE_FILE, "w");
    if (m) {
      m.printf("reset during the filesystem write, formatted at boot in %lu ms\n", formatMs);
      m.close();
    }
  }
  fsOtaRtcRestoreSlots(true);
  fsOtaRtcWipe();
}
// --- fsOtaRtcSnapshot end

class OTGWUpdateServer {
public:
  enum class UploadTarget : uint8_t { None, Firmware, Filesystem };

  OTGWUpdateServer(bool serial_debug = false)
    : _serial_output(serial_debug), _server(nullptr), _authenticated(false),
      _routesRegistered(false), _updateFinalized(false),
      _serverIndex(nullptr), _serverIndexLen(0), _serverSuccess(nullptr), _serverSuccessLen(0),
      _uploadTarget(UploadTarget::None),
      _uploadExpectedBytes(0), _uploadWrittenBytes(0), _uploadBlockIndex(0) {
    _updaterError[0] = '\0';
  }

  void setup(AsyncWebServer *server) {
    setup(server, emptyString, emptyString);
  }

  void setup(AsyncWebServer *server, const String& path) {
    setup(server, path, emptyString, emptyString);
  }

  void setup(AsyncWebServer *server, const String& username, const String& password) {
    setup(server, "/update", username, password);
  }

  void setup(AsyncWebServer *server, const String& path, const String& username, const String& password) {
    _server = server;
    _username = username;
    _password = password;
    _resetUploadTracking();

    // Idempotent: AsyncWebServer::on() APPENDS handlers, so registering more than
    // once would stack duplicate /update routes (the wiring is re-touched on every
    // WiFi/Ethernet transition). Mirror startWebSocket(): register exactly once,
    // and let updateCredentials() carry credential changes on subsequent calls.
    if (_routesRegistered) return;
    _routesRegistered = true;

    AsyncWebServer &srv = *_server;

    // GET /update — serve the upload form page.
    srv.on(path.c_str(), HTTP_GET, [this](AsyncWebServerRequest *request) {
      webBeginRequest(request);
      if (_username.length() && _password.length() &&
          !request->authenticate(_username.c_str(), _password.c_str())) {
        webRequestAuth();
        return;
      }
      if (restartNeedsPowerCut()) {   // TASK-3709
        webSendP(200, PSTR("text/html; charset=UTF-8"),
                 PSTR("<!DOCTYPE html><html lang='en'><head><meta name='viewport' content='width=device-width'><title>Update over USB</title></head>"
                      "<body><h1>Update over USB</h1><p>On Wi-Fi: " POWER_CUT_UPDATE_TEXT "</p>"
                      "<ol><li>Save a copy of <a href='settings.ini' download>settings.ini</a>. It holds passwords.</li>"
                      "<li>Choose Update, not Factory reset. Updating the web files clears the settings and the board choice.</li>"
                      "<li>After the update, unplug the USB cable and remove the power for 10 seconds.</li>"
                      "<li>Choose the DIYLESS board again, save, wait 10 seconds and remove the power for 10 seconds again.</li></ol>"
                      "<p><a href='./'>Back</a></p></body></html>"));
        return;
      }
      webSendGzipPage(PSTR("text/html; charset=UTF-8"), _serverIndex, _serverIndexLen, "/update");
    });

    // POST /update — completion handler (runs after the upload finished) + the
    // per-chunk upload callback. Auth is re-checked independently in each: the
    // sync model's _authenticated handoff from END into the done-lambda does not
    // map onto the async ordering, so we follow FSexplorer's /upload pattern of
    // two independent checks.
    srv.on(path.c_str(), HTTP_POST,
      [this](AsyncWebServerRequest *request) {
        webBeginRequest(request);
        if (!_uploadAuthorized(request)) {
          webRequestAuth();
          return;
        }
        // TASK-3709: also here, because a POST without a file never reaches _handleUploadStart().
        if (restartNeedsPowerCut()) {
          webSendP(409, PSTR("text/plain"), PSTR("Flash error: " POWER_CUT_UPDATE_TEXT));
          return;
        }
        if (Update.hasError() || _updaterError[0] != '\0') {
          ::state.flash.bESPactive = false;
          _dropKeptFiles();   // clearing bESPactive disables the abort cleanup, so free the copies here
          ::state.flash.bFsImageWriting = false;   // TASK-1909: the write ended without a remount
          if (!LittleFSmounted && _uploadTarget == UploadTarget::Filesystem) {
            LittleFSmounted = LittleFS.begin();
          }
          char errMsg[192];
          snprintf_P(errMsg, sizeof(errMsg), PSTR("Flash error: %s"), _updaterError);
          webSend(200, F("text/html"), errMsg);
        } else {
          webSendGzipPage(PSTR("text/html; charset=UTF-8"), _serverSuccess, _serverSuccessLen);
          // Defer the reboot to the next loop() tick instead of calling doRestart()
          // directly from inside the async callback. Rationale (mirrors ESP8266 at
          // OTGW-ModUpdateServer-impl.h): doRestart() calls prepareForReboot()
          // which tears down MQTT/WS/OTGWstream while we are still inside the
          // request handler — and here we are on the AsyncTCP task, which must not
          // block. On slow/congested links the HTTP 200 success body may not have
          // fully drained. requestDeferredReboot() sets a flag that loop() observes
          // via isRebootPending() && !isFlashing() and then fires
          // performDeferredReboot() from the main loop — giving lwIP time to finish
          // the response before cleanup begins.
          logBootSignature("[OTA] pre-reboot");    // fourth/final OTA probe, parity with ESP8266
          requestDeferredReboot("[OTA] Rebooting...");
        }
      },
      [this](AsyncWebServerRequest *request, const String &filename,
             size_t index, uint8_t *data, size_t len, bool final) {
        _handleUpload(request, filename, index, data, len, final);
      });

    // ADR-191: POST /safeboot hands over to the safeboot updater, which then
    // serves the firmware upload page at the same address. Not under /update:
    // the /update handlers also match /update/... by prefix. Admin-protected
    // like every other side-effect route (ADR-056).
    srv.on("/safeboot", HTTP_POST, [](AsyncWebServerRequest *request) {
      webBeginRequest(request);
      if (!checkHttpAuth()) return;
      if (restartNeedsPowerCut()) {   // TASK-3709: before the boot partition changes
        webSendP(409, PSTR("text/plain"), PSTR("Flash error: " POWER_CUT_UPDATE_TEXT));
        return;
      }
      if (!safebootHandover()) {
        webSendP(409, PSTR("text/plain"), PSTR("No safeboot updater on this board"));
        return;
      }
      webSendP(200, PSTR("text/plain"), PSTR("Restarting into the firmware updater..."));
      requestDeferredReboot("[OTA] handover to safeboot");
    });
  }

  void updateCredentials(const String& username, const String& password) {
    _username = username;
    _password = password;
  }

  // TASK-1640: gzipped pages in app flash (updateServerHtml.h, generated by scripts/webui_pages.py).
  void setIndexPage(const uint8_t *gz, size_t len) { _serverIndex = gz; _serverIndexLen = len; }
  void setSuccessPage(const uint8_t *gz, size_t len) { _serverSuccess = gz; _serverSuccessLen = len; }

private:
  void _resetUploadTracking() {
    _uploadTarget = UploadTarget::None;
    _uploadExpectedBytes = 0;
    _uploadWrittenBytes = 0;
    _uploadBlockIndex = 0;
  }

  // Auth helper. Empty credentials == open (no auth configured).
  bool _uploadAuthorized(AsyncWebServerRequest *request) const {
    return (_username.length() == 0 || _password.length() == 0 ||
            request->authenticate(_username.c_str(), _password.c_str()));
  }

  // Total upload size, taken ONLY from the `size=<file.size>` query param the
  // form posts (see updateServerHtml.h). Do NOT fall back to
  // request->contentLength(): that is the whole multipart body length (file +
  // boundary/header bytes), which for a full-partition filesystem image exceeds
  // the partition and would trip a spurious "filesystem image too large". When
  // the param is absent, return 0 and let the target begin() size the region
  // from the partition itself — matching the 1.x ESP8266 path.
  size_t _parseUploadTotalSize(AsyncWebServerRequest *request) const {
    const AsyncWebParameter *p = request->getParam("size", false);  // query string
    if (p) {
      long parsedSize = p->value().toInt();
      if (parsedSize > 0) return static_cast<size_t>(parsedSize);
    }
    return 0;
  }

  // Target detection. The form action carries cmd=0 (firmware) / cmd=100
  // (filesystem) on the query string — reliably present at index==0, unlike the
  // multipart field name the async callback does not deliver. Fall back to the
  // uploaded filename's ".littlefs.bin" suffix when cmd is absent (e.g. a direct
  // curl upload without the form).
  bool _isFilesystemTarget(AsyncWebServerRequest *request, const String &filename) const {
    const AsyncWebParameter *p = request->getParam("cmd", false);  // query string
    if (p) return p->value().toInt() == 100;
    return filename.endsWith(F("littlefs.bin")) || filename.endsWith(F("filesystem.bin"));
  }

  // The async upload lifecycle dispatcher. Carries the START/WRITE/END logic of
  // the sync handler; abort is handled separately via request->onDisconnect().
  void _handleUpload(AsyncWebServerRequest *request, const String &filename,
                     size_t index, uint8_t *data, size_t len, bool final) {
    if (index == 0) {
      _handleUploadStart(request, filename);
    }

    // Stop early on auth failure or a sticky error from begin(); the completion
    // handler emits the 401 / error page.
    if (_authenticated && _updaterError[0] == '\0') {
      _handleUploadWrite(data, len);
    }

    if (final && _authenticated && _updaterError[0] == '\0') {
      _handleUploadEnd(index + len);
    }
  }

  void _handleUploadStart(AsyncWebServerRequest *request, const String &filename) {
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryEvFw(rtel_FW_OTA_START, 0, filename.c_str());   // TASK-1473
#endif
    _updaterError[0] = '\0';
    _resetUploadTracking();
    _updateFinalized = false;
    _authenticated = _uploadAuthorized(request);
    if (!_authenticated) {
      if (_serial_output) DebugTln(F("Unauthenticated Update"));
      return;
    }
    // TASK-3709: before bESPactive, the abort handler and anything that touches flash, RTC memory or LittleFS.
    if (restartNeedsPowerCut()) {
      strlcpy(_updaterError, POWER_CUT_UPDATE_TEXT, sizeof(_updaterError));
      if (_serial_output) DebugTln(F("[OTA] Refused: this board is updated over USB"));
      return;
    }

    if (_serial_output) {
      DebugTf(PSTR("[OTA] Flash start: %s\r\n"), filename.c_str());
    }

    logBootSignature("[OTA] pre-begin");    // first of four OTA lifecycle probes, parity with ESP8266
    ::state.flash.bESPactive = true;

    // Run the abort cleanup if the client disconnects before the upload finalizes.
    // onDisconnect fires on normal close too, so the handler guards on
    // _updateFinalized to avoid double-acting after a clean upload.
    request->onDisconnect([this]() { _handleUploadAbort(); });

    size_t uploadTotal = _parseUploadTotalSize(request);
    _uploadExpectedBytes = uploadTotal;

    if (_isFilesystemTarget(request, filename)) {
      _uploadTarget = UploadTarget::Filesystem;
      // Use the FULL LittleFS partition size, not LittleFS.totalBytes(): the
      // latter reports USABLE bytes (< partition — LittleFS reserves metadata
      // blocks), while a mklittlefs image always spans the WHOLE partition.
      // Comparing an image against totalBytes() spuriously rejects it, and
      // Update.begin() needs the full partition as its size budget so a
      // partition-spanning image is accepted (no UPDATE_ERROR_SPACE); the
      // Updater erases lazily per-sector as bytes are written. Mirrors the
      // 1.x ESP8266 path (`_FS_end - _FS_start`).
      const esp_partition_t *fsPart = esp_partition_find_first(
          ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_SPIFFS, nullptr);
      size_t fsSize = fsPart ? fsPart->size : LittleFS.totalBytes();
      if (_serial_output) {
        DebugTf(PSTR("[OTA] Target: filesystem (%u bytes)\r\n"), static_cast<unsigned>(fsSize));
      }
      // ADR-298 / TASK-2980: every refusal that needs only the query string and the partition size is decided HERE,
      // before the writer is paused, before the runtime files are copied, before the RTC snapshot and before
      // LittleFS.end(). Bench .76 (beta.482, old table): a refusal after LittleFS.end() left the filesystem
      // unmounted (the completion handler's remount is gated on LittleFSmounted, which the start keeps true), so the
      // web UI, version.hash and settings.ini were unreadable until a reboot. A refusal now touches nothing.
      const char *fsRefusal = nullptr;
      if (uploadTotal == 0) {
        // Without size= the image cannot be compared with this unit's partition before it is written, and an image
        // built for another table does not mount afterwards (settings.ini unreadable). The /update page, the
        // scripts and the documented curl calls send size=<bytes>.
        fsRefusal = "filesystem upload needs size=<bytes> in the query string (POST /update?cmd=100&size=<bytes>)";
      } else if (uploadTotal > fsSize) {
        fsRefusal = "filesystem image too large";
      } else if (uploadTotal < fsSize) {
        // A mklittlefs image spans the whole partition, so a smaller one was built for another table. Written
        // here it would not mount (littlefs checks the block count against the partition: lfs.c "Invalid block count"),
        // and the web files and settings.ini would be unreadable. Refuse before any write; the old filesystem stays.
        fsRefusal = "filesystem image does not match this unit's partition layout: migrate once over USB (flash_otgw --migrate)";
      } else if (settingsFileUnread()) {
        // TASK-4019: the restore below writes settings.ini from RAM, and RAM holds defaults. A filesystem that does not mount at
        // all is not refused: this upload is the way to repair it, and the settings on it are lost.
        fsRefusal = "settings.ini was not read at start-up; remove the power for 10 seconds, then update the filesystem";
      }
      if (fsRefusal) {
        strlcpy(_updaterError, fsRefusal, sizeof(_updaterError));
        if (_serial_output) DebugTf(PSTR("[OTA] Refused before touching LittleFS: %s\r\n"), fsRefusal);
      } else {
        // TASK-1771: RAM may replace the heap copies at the restore only when SAT had loaded its files before
        // this write. An upload that starts in setup() before initSAT() unmounts LittleFS below, so an
        // initSAT() during the write reads nothing and holds defaults (bench .61: preset and energy lost).
        _satLoadedAtFsStart = satStateLoaded();
        // TASK-1989/2007: queued state writes reach the files before they are copied to the heap. The writer stays
        // paused from here until bFsImageWriting holds it, so no write runs between the copy and LittleFS.end().
        if (!fsWriterPauseAndFlush(2000)) DebugTln(F("[OTA] fswriter: still busy after 2 s"));
        _keepFiles();   // TASK-1266/1286: the image lacks these files; copy them to the heap, restore after the remount
        fsOtaRtcFill();   // TASK-1774: survives a reset during the write; armed at the first chunk
        LittleFS.end();
        ::state.flash.bFsImageWriting = true;   // TASK-1909: no LittleFS.begin() elsewhere until the remount below
        fsWriterResume();   // TASK-2007: bFsImageWriting holds the writer from here; the remount pauses it again until the restore
        if (!Update.begin(fsSize, U_SPIFFS)) {  // U_SPIFFS covers LittleFS on ESP32
          _setUpdaterError();
          _dropKeptFiles();
          fsOtaRtcWipe();
        }
      }
    } else {
      _uploadTarget = UploadTarget::Firmware;
      // The running firmware can only write a firmware image into a second OTA
      // app slot. Our 4MB tables have one (app0 = ota_0, the running slot), so
      // writing here would erase the running firmware (see hasSpareAppOtaSlot,
      // TASK-959). Reject before any Update.begin() and name the path that works
      // (firmwareOtaPath): "safeboot" on the ADR-191 layout (POST /safeboot, then
      // the updater's /update; the /update page does this in one action), "usb"
      // on an old table (migrate once with flash_otgw --migrate, then safeboot).
      // A table with a spare OTA slot ("direct") passes this check unchanged.
      // A merged image (bootloader + table + apps) is never accepted over WiFi;
      // the only firmware upload is the plain .ino.bin app image.
      if (!hasSpareAppOtaSlot()) {
        const bool sb = hasSafeboot();
        strlcpy(_updaterError,
                sb ? "firmware goes through the safeboot updater here: POST /safeboot, then upload the .ino.bin there"
                   : "old partition table without safeboot: migrate once over USB (flash_otgw --migrate), then firmware OTA works",
                sizeof(_updaterError));
        if (_serial_output) {
          if (sb) DebugTln(F("[OTA] Firmware image refused here: it goes through the safeboot updater (POST /safeboot)"));
          else    DebugTln(F("[OTA] Firmware image refused: old partition table without safeboot, migrate once over USB"));
        }
        return;
      }
      uint32_t maxSketchSpace = (platformFreeSketchSpace() - 0x1000) & 0xFFFFF000;
      if (_serial_output) {
        DebugTf(PSTR("[OTA] Target: firmware (%u bytes)\r\n"), static_cast<unsigned>(maxSketchSpace));
      }
      if (!Update.begin(uploadTotal > 0 ? uploadTotal : maxSketchSpace, U_FLASH)) {
        _setUpdaterError();
      }
    }
  }

  void _handleUploadWrite(uint8_t *data, size_t len) {
    if (len == 0) return;
    if (_serial_output) blinkLEDnow(PIN_LED1);

    // Feed the SECONDARY external 0x26 watchdog (Classic PCB) per write chunk
    // through a multi-MB upload. The PRIMARY ESP32 TWDT (ADR-135) watches the
    // loop task, which keeps resetting via doBackgroundTasks()->feedWatchDog()
    // while this async chunk write runs, so the TWDT needs no reset here. Short
    // Wire transaction, safe on the AsyncTCP task; a NACKed no-op on an OTGW32
    // where the 0x26 pins float.
    Wire.beginTransmission(0x26);
    Wire.write(0xA5);
    Wire.endTransmission();

    size_t written = Update.write(data, len);
    if (written != len) {
      _setUpdaterError();
      _dropKeptFiles();   // the end handler does not run after a write error
      return;
    }
    _uploadBlockIndex++;
    _uploadWrittenBytes += written;
    if (_uploadTarget == UploadTarget::Filesystem) fsOtaRtcArm();   // TASK-1774: the old filesystem is being erased from here

    if (_serial_output && _uploadExpectedBytes > 0) {
      unsigned long pct = static_cast<unsigned long>((_uploadWrittenBytes * 100UL) / _uploadExpectedBytes);
      if (pct > 100UL) pct = 100UL;
      // TASK-1870: the IPC stack low points per chunk show whether the flash write path uses them (ADR-225).
      DebugTf(PSTR("[OTA] progress: %s block=%lu %u/%u (%lu%%) ipc0min=%ld ipc1min=%ld\r\n"),
              _uploadTargetStr(),
              static_cast<unsigned long>(_uploadBlockIndex),
              static_cast<unsigned>(_uploadWrittenBytes),
              static_cast<unsigned>(_uploadExpectedBytes), pct,
              (long)platformIpcStackHighWater("ipc0"), (long)platformIpcStackHighWater("ipc1"));
    }
  }

  void _handleUploadEnd(size_t totalSize) {
    if (_serial_output) DebugTln(F("[OTA] End: finalizing flash..."));

    bool updateOk = Update.end(true);
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryEvFw(rtel_FW_OTA_END, updateOk ? (int)totalSize : -1, "");   // TASK-1473
#endif
    // TASK-1774: a complete image is on flash now; a reset from here needs the restore, not a format.
    if (updateOk && _uploadTarget == UploadTarget::Filesystem &&
        !(_uploadExpectedBytes > 0 && _uploadWrittenBytes != _uploadExpectedBytes)) {
      fsOtaRtcMarkConsistent();
    }
    if (updateOk) {
      if (_serial_output) DebugTf(PSTR("[OTA] End: success (%u bytes)\r\n"), static_cast<unsigned>(totalSize));
      logBootSignature("[OTA] post-end");    // second probe: after Update.end(true) commits the image
      if (_uploadTarget == UploadTarget::Filesystem) {
        // Update.end(true) finalizes even a truncated write (TASK-958). A short upload
        // leaves a filesystem that accepts no writes, so it is formatted before the
        // remount (TASK-1495); the restore below then puts the runtime files back.
        const bool shortUpload = _uploadExpectedBytes > 0 && _uploadWrittenBytes != _uploadExpectedBytes;
        LittleFSmounted = _remountAfterFsWrite(shortUpload);
        // TASK-958: a complete image always carries /version.hash; its absence after
        // remount means the write did NOT take. Surface it as an error instead of a
        // silent success. A short upload was formatted and has no version.hash.
        if (LittleFSmounted && !shortUpload && !LittleFS.exists(F("/version.hash"))) {
          strlcpy(_updaterError, "incomplete filesystem image (version.hash missing)", sizeof(_updaterError));
          if (_serial_output) DebugTln(F("[OTA] Error: filesystem image incomplete (no version.hash)"));
        } else if (LittleFSmounted) {
          updateLittleFSStatus(F("/.ota_post"));
          logBootSignature("[OTA] post-remount");    // third probe (FS-OTA only): after LittleFS.begin() remount
          _restoreRuntimeFiles();
          // TASK-1495: a short upload is an error and gets the marker.
          if (shortUpload) {
            strlcpy(_updaterError, "incomplete filesystem image (short upload)", sizeof(_updaterError));
            _markFsUpdateIncomplete();
          }
        } else {
          LittleFSmounted = false;
          if (_serial_output) DebugTln(F("[OTA] Error: LittleFS mount failed"));
        }
        fsWriterResume();   // TASK-2007: paused by _remountAfterFsWrite(); held saves now land after the restored copies
      }
      if (_serial_output) {
        DebugTln(F("[OTA] Preparing to reboot..."));
        DebugFlush();
      }
    } else {
      _setUpdaterError();
    }
    _dropKeptFiles();          // no-op after a restore; frees the copies on every other path
    _updateFinalized = true;   // suppress the onDisconnect abort cleanup on the clean close
    ::state.flash.bESPactive = false;
    _authenticated = false;  // force re-authentication on next upload
    _resetUploadTracking();
  }

  // Mount LittleFS after a filesystem write. The partition is unmounted here
  // (_handleUploadStart called LittleFS.end()). A partial image has no rollback for
  // U_SPIFFS and leaves a LittleFS that accepts no writes (bench 2026-10-30: "short
  // write (0 of 1512 bytes)"), so it is formatted first; the web UI files are gone
  // and the restore puts settings and the other runtime files back.
  bool _remountAfterFsWrite(bool partial) {
    // TASK-1909: LittleFS.begin() returns true without mounting when the partition is already mounted
    // (framework LittleFS.cpp:58-61). A begin() that ran during the write left a mount of the half-written
    // partition behind; the restore would then write the new image through that stale state. Drop any
    // such mount so the image just written is the one mounted.
    LittleFS.end();
    // TASK-2007: clearing the image flag releases the writer, but the heap copies are written back only in
    // _restoreRuntimeFiles(), later; a save held through the image write would land first and be overwritten
    // (bench 09, .63, beta.364). The writer stays paused until the caller's fsWriterResume() after the restore.
    fsWriterPause();
    ::state.flash.bFsImageWriting = false;
    if (partial) {
      if (_serial_output) DebugTln(F("[OTA] Filesystem image incomplete: formatting LittleFS"));
      unsigned long t0 = millis();
      bool formatted = LittleFS.format();
      if (formatted) fsOtaRtcMarkConsistent();   // TASK-1774: an empty, writable filesystem again
      if (_serial_output) {
        DebugTf(PSTR("[OTA] LittleFS format %s (%lu ms)\r\n"), formatted ? "OK" : "FAILED", millis() - t0);
      }
    }
    return LittleFS.begin();
  }

  // After a filesystem write (complete or aborted) and a successful remount: put
  // back what lives in RAM or in the heap copies, while bESPactive is still up so
  // the loop task stays off these files.
  void _restoreRuntimeFiles() {
    if (_serial_output) DebugTln(F("[OTA] Restoring settings to filesystem"));
    const bool snapshotValid = fsOtaRtcValid();   // before writeSettings(): that drops the settings slot and writes a new CRC
    bool saved = writeSettings(false);
    settingsMarkClean();           // no deferred service restarts in the reboot window
    if (!saved) settingsMarkDirty();  // TASK-1495: the next flush (at the latest the restart) tries again
    _restoreKeptFiles();           // TASK-1266/1286: files without a RAM copy, from the heap
    if (snapshotValid) fsOtaRtcRestoreSlots(false);   // TASK-3385: a counter or log that got no heap copy (low heap)
    saveOtSupportFilesForced();    // TASK-1286: the OT profiles live in RAM, so no heap copy is needed
    if (_satLoadedAtFsStart) satPersistAllToFs();   // TASK-1286: SAT state from RAM; TASK-1771: only a RAM loaded before the write
    if (saved) fsOtaRtcWipe();   // TASK-1774: restored; a failed settings write keeps the snapshot for the next boot
  }

  // TASK-1495: the filesystem was formatted after an incomplete image, so the web UI
  // files are missing. The marker is not in KEEP_LIST, so the next complete
  // filesystem image removes it.
  void _markFsUpdateIncomplete() {
    File f = LittleFS.open(FS_UPDATE_INCOMPLETE_FILE, "w");
    if (f) {
      f.printf("%u of %u bytes\n", static_cast<unsigned>(_uploadWrittenBytes),
               static_cast<unsigned>(_uploadExpectedBytes));
      f.close();
    }
    DebugTf(PSTR("[OTA] Filesystem update incomplete (%u of %u bytes): LittleFS was formatted and restored, the web UI files are missing: upload the filesystem again\r\n"),
            static_cast<unsigned>(_uploadWrittenBytes), static_cast<unsigned>(_uploadExpectedBytes));
  }

  // Abort path. Async has no UPLOAD_FILE_ABORTED; request->onDisconnect() drives
  // this. onDisconnect also fires on a normal close after a clean upload, so the
  // _updateFinalized guard makes this a no-op in that case.
  void _handleUploadAbort() {
    if (_updateFinalized) return;   // clean upload already finalized — nothing to abort
    if (!::state.flash.bESPactive) return;  // never started / already cleaned up

    Update.end();
    if (_serial_output) {
      DebugTf(PSTR("[OTA] Abort: after %u bytes\r\n"), static_cast<unsigned>(_uploadWrittenBytes));
    }
    // Remount LittleFS if a filesystem upload was aborted mid-flight (we called
    // LittleFS.end() at start). Written bytes mean a partial image: it is formatted
    // first. With 0 bytes written the old filesystem is intact and only remounts.
    // LittleFSmounted cannot gate this: the start keeps it true across LittleFS.end()
    // because isFlashing() relies on it.
    if (_uploadTarget == UploadTarget::Filesystem) {
      LittleFSmounted = _remountAfterFsWrite(_uploadWrittenBytes > 0);
      if (_serial_output) {
        DebugTf(PSTR("[OTA] Abort: LittleFS remount %s\r\n"), LittleFSmounted ? "OK" : "FAILED");
      }
      // TASK-1495: put the runtime files back from RAM and the heap copies, as the
      // end handler does, and mark a formatted (partial) filesystem as incomplete.
      if (LittleFSmounted) {
        _restoreRuntimeFiles();
        if (_uploadWrittenBytes > 0) _markFsUpdateIncomplete();
      }
      fsWriterResume();   // TASK-2007: paused by _remountAfterFsWrite() until the restore
    }
    _dropKeptFiles();          // no-op after a restore; frees the copies when there was none
    ::state.flash.bESPactive = false;
    _authenticated = false;  // force re-authentication on next upload
    _resetUploadTracking();
  }

  const char* _uploadTargetStr() const {
    switch (_uploadTarget) {
      case UploadTarget::Firmware:   return "firmware";
      case UploadTarget::Filesystem: return "filesystem";
      default:                       return "none";
    }
  }

  void _setUpdaterError() {
    StreamString str;
    Update.printError(str);
    strlcpy(_updaterError, str.c_str(), sizeof(_updaterError));
  }

  // A filesystem update writes a fresh image over the whole partition. Two kinds
  // of runtime file survive it:
  //  - files with a RAM model are written back from RAM after the remount:
  //    settings.ini (writeSettings), the SAT learned state (satPersistAllToFs,
  //    TASK-1286), the OpenTherm profiles (saveOtSupportFilesForced) and the DHW
  //    water total (flushDHWWaterMeter() in doRestart);
  //  - files without one are copied to the heap before the image is written and
  //    written back after the remount (KEEP_LIST below). dallas_labels.ini
  //    (TASK-1266) was the first; TASK-1286 added the rest.
  // A missing file, an oversized one, a low heap or a failed allocation only
  // skips that file's restore; the filesystem update itself goes on. The copy
  // is made and restored on the AsyncTCP task (the upload callbacks), which
  // serializes the uploads, so the per-instance buffers need no further guard.
  struct KeepEntry { const char *path; uint16_t maxLen; };
  // TASK-1771: the SAT state files come first. Their RAM model is loaded only in initSAT(), after
  // the web server started (OTGW-firmware.ino startWebserver() before initSAT()); an upload in that
  // window found the RAM still empty and satPersistAllToFs() wrote it over the files (preset lost).
  // satPersistAllToFs() now waits for initSAT(); until then these heap copies carry the files over.
  // Once SAT is loaded, satPersistAllToFs() runs after this restore and RAM, the fresher copy, wins.
  // /sat_tune.json has no RAM writer at all, so only this copy keeps the self-tune window.
  static constexpr KeepEntry KEEP_LIST[] = {
    {"/sat/sat_preset.json",       96},    // _sat_presetSaved[96]
    {"/sat_pid_state.json",       256},    // satSavePidState() buf[256]
    {"/sat_energy.json",           64},    // satSaveEnergyState() buf[64]
    {"/sat_energy_estimate.json",  48},    // satSaveEstimatedEnergy() buf[48]
    {"/sat/sat_hcr.json",        1280},    // HCR_DAYS (<= 30) medians + at most 96 samples, about 7 B each
    {"/sat_tune.json",           1280},    // SAT_CT_FILE_BUF (ADR-260/320: 12 one-hour blocks with day-part and shape, v4)
    {"/sat_tune_steps.json",      512},    // SAT_CT_HIST_BUF: the last 16 tuner steps (TASK-3508)
    {"/dallas_labels.ini", 2048},   // the user's Dallas sensor names
    {"/sat_markers.json",  2560},   // at most 20 heating-curve markers of at most 110 B
    {"/sat_pwm_state.json",        16},    // satSavePwmEnabled() {"pwm":0|1}, 9 B (TASK-3178): without it a unit in PWM restarts in continuous after a filesystem update
    {"/reboot_count.txt",    16},   // one decimal number
    {"/reboot_log.txt",    4780},   // REBOOT_LOG_FILE_MAX: 20 lines of at most 239 B (TASK-1931, asserted below)
  };
  static constexpr size_t   KEEP_COUNT        = sizeof(KEEP_LIST) / sizeof(KEEP_LIST[0]);
  // TASK-1931: all copies together. The maxima add up to 12956 B (TASK-3508: /sat_tune_steps.json 512; TASK-3237: /sat_tune.json 1280; TASK-3178: /sat_pwm_state.json 16; TASK-3483 removed the 448 B 7-day advice file); each copy is only made while the largest free
  // block stays KEEP_HEAP_RESERVE above it, so the higher total costs heap only when the files are that large.
  static constexpr size_t   KEEP_TOTAL_MAX    = 13120;
  // A lambda, not a member function: the class is still incomplete here, so a member could not be evaluated.
  static_assert(KEEP_LIST[KEEP_COUNT - 1].maxLen == REBOOT_LOG_FILE_MAX,
                "KEEP_LIST: the reboot_log.txt cap must follow REBOOT_LOG_FILE_MAX (OTGW-firmware.h)");
  static_assert([] { size_t s = 0; for (const KeepEntry &e : KEEP_LIST) s += e.maxLen; return s; }() <= KEEP_TOTAL_MAX,
                "KEEP_LIST: the per-file maxima exceed KEEP_TOTAL_MAX");
  static constexpr uint32_t KEEP_HEAP_RESERVE = 8192;   // largest free block must stay this far above a copy

  void _keepFiles() {
    _dropKeptFiles();
    if (!LittleFSmounted) return;
    size_t total = 0;
    for (size_t i = 0; i < KEEP_COUNT; i++) {
      File f = LittleFS.open(KEEP_LIST[i].path, "r");
      if (!f) continue;
      const size_t len = f.size();
      if (len == 0) {
        f.close();
        continue;
      }
      if (len > KEEP_LIST[i].maxLen) {
        if (_serial_output) {
          DebugTf(PSTR("[OTA] %s too large to keep (%u bytes, cap %u)\r\n"),
                  KEEP_LIST[i].path, static_cast<unsigned>(len), static_cast<unsigned>(KEEP_LIST[i].maxLen));
        }
        f.close();
        continue;
      }
      if (total + len > KEEP_TOTAL_MAX) {
        if (_serial_output) {
          DebugTf(PSTR("[OTA] %s not kept: total cap %u reached (%u kept, file %u)\r\n"),
                  KEEP_LIST[i].path, static_cast<unsigned>(KEEP_TOTAL_MAX), static_cast<unsigned>(total), static_cast<unsigned>(len));
        }
        f.close();
        continue;
      }
      // TASK-3508: PSRAM first. The reserve protects the internal heap only: with a largest block of 7668 B it refused
      // every file, also the reboot counter. free() takes a PSRAM block as well.
      uint8_t *buf = static_cast<uint8_t *>(platformPsramAllocOnce(len));
      if (buf == nullptr && platformMaxFreeBlock() < len + KEEP_HEAP_RESERVE) {
        if (_serial_output) {
          DebugTf(PSTR("[OTA] %s not kept: low heap (largest block %u)\r\n"),
                  KEEP_LIST[i].path, static_cast<unsigned>(platformMaxFreeBlock()));
        }
        f.close();
        continue;
      }
      if (buf == nullptr) buf = static_cast<uint8_t *>(malloc(len));
      if (buf != nullptr) {
        if (f.read(buf, len) == len) {
          _keepBuf[i] = buf;
          _keepLen[i] = static_cast<uint16_t>(len);
          total += len;
        } else {
          free(buf);
        }
      }
      f.close();
    }
    if (_serial_output) {
      DebugTf(PSTR("[OTA] kept %u bytes of runtime files in memory\r\n"), static_cast<unsigned>(total));
    }
  }

  void _restoreKeptFiles() {
    for (size_t i = 0; i < KEEP_COUNT; i++) {
      if (_keepBuf[i] == nullptr) continue;
      File f = LittleFS.open(KEEP_LIST[i].path, "w", true);   // create /sat, which the new image lacks
      const bool ok = f && f.write(_keepBuf[i], _keepLen[i]) == _keepLen[i];
      if (f) f.close();
      if (_serial_output) {
        DebugTf(PSTR("[OTA] Restoring %s (%u bytes): %s\r\n"),
                KEEP_LIST[i].path, static_cast<unsigned>(_keepLen[i]), ok ? "OK" : "FAILED");
      }
    }
    _dropKeptFiles();
  }

  void _dropKeptFiles() {
    for (size_t i = 0; i < KEEP_COUNT; i++) {
      free(_keepBuf[i]);
      _keepBuf[i] = nullptr;
      _keepLen[i] = 0;
    }
  }

  uint8_t *_keepBuf[KEEP_COUNT] = {};
  uint16_t _keepLen[KEEP_COUNT] = {};

  bool _serial_output;
  AsyncWebServer *_server;
  String _username;
  String _password;
  bool _authenticated;
  bool _routesRegistered;   // guard: register /update routes exactly once
  bool _updateFinalized;    // set in END; suppresses onDisconnect abort on clean close
  char _updaterError[128];
  UploadTarget _uploadTarget;
  bool _satLoadedAtFsStart = true;   // TASK-1771: SAT had loaded its files when this filesystem write started
  size_t _uploadExpectedBytes;
  size_t _uploadWrittenBytes;
  uint32_t _uploadBlockIndex;
  const uint8_t *_serverIndex;
  size_t _serverIndexLen;
  const uint8_t *_serverSuccess;
  size_t _serverSuccessLen;
};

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

#endif // OTGW_MOD_UPDATE_SERVER_ESP32_H
