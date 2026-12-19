// module_kind.h: what the ESP32-S3 eFuse says is inside the chip package (TASK-3529, ADR-357 item 8).
//
// The chip records in eFuse BLOCK1 its in-package flash and PSRAM. A module with external flash (a WROOM-1)
// reads "no flash" here; an ESP32-S3R8 in a WROOM-1 N8R8 reads "8 MB PSRAM"; the ESP32-S3FH4R2 of a
// LOLIN S3 Mini reads "4 MB flash, 2 MB PSRAM". That tells the boards apart where psramFound() cannot.
//
// Codes as decoded by esptool (esptool/targets/esp32s3.py get_chip_features, espefuse efuse_defs/esp32s3.yaml):
//   FLASH_CAP     0 none, 1 8 MB, 2 4 MB
//   PSRAM_CAP     (PSRAM_CAP_3 << 2) | PSRAM_CAP: 0 none, 1 8 MB, 2 2 MB, 3 16 MB, 4 4 MB
//   PSRAM_VENDOR  1 AP_3v3, 2 AP_1v8 (the 1.8 V parts carry a V in the name: S3R8V, S3R16V)
//   PKG_VERSION   0 QFN56, 1 PICO-1 (LGA56)
// A code outside these tables is "unknown", never guessed.
//
// Pure decode, no ESP includes: the host test compiles this file (tests/test_platform_module_kind.py).
// platform_esp32.h reads the fields (platformReadModuleEfuse) and caches the result.
#pragma once

#include <stdint.h>
#include <stddef.h>
#include <stdio.h>

enum PlatformModuleKind : uint8_t {
  MODULE_KIND_UNKNOWN     = 0,  // a code outside the known tables
  MODULE_KIND_BARE        = 1,  // nothing in the package: external flash, no PSRAM (WROOM-1 N4/N8), or eFuse not burned
  MODULE_KIND_FLASH       = 2,  // in-package flash, no PSRAM (ESP32-S3FN8)
  MODULE_KIND_FLASH_PSRAM = 3,  // in-package flash and PSRAM (ESP32-S3FH4R2: LOLIN S3 Mini, S3 Mini Pro)
  MODULE_KIND_PSRAM       = 4,  // in-package PSRAM, external flash (ESP32-S3R2/R8/R8V/R16V: WROOM-1 N8R8 and the like)
};

struct PlatformModuleEfuse {
  uint8_t pkg;          // PKG_VERSION
  uint8_t flashCap;     // FLASH_CAP
  uint8_t flashVendor;  // FLASH_VENDOR (1 XMC, 2 GD, 3 FM, 4 TT, 5 BY)
  uint8_t psramCap;     // (PSRAM_CAP_3 << 2) | PSRAM_CAP
  uint8_t psramVendor;  // PSRAM_VENDOR
};

// 0 for "none" and for a code outside the table.
inline uint8_t platformModuleFlashMB(const PlatformModuleEfuse& e) {
  switch (e.flashCap) { case 1: return 8; case 2: return 4; default: return 0; }
}

inline uint8_t platformModulePsramMB(const PlatformModuleEfuse& e) {
  switch (e.psramCap) { case 1: return 8; case 2: return 2; case 3: return 16; case 4: return 4; default: return 0; }
}

inline bool platformModuleEfuseKnown(const PlatformModuleEfuse& e) {
  return e.pkg <= 1 && e.flashCap <= 2 && e.psramCap <= 4;
}

inline PlatformModuleKind platformModuleKindFrom(const PlatformModuleEfuse& e) {
  if (!platformModuleEfuseKnown(e)) return MODULE_KIND_UNKNOWN;
  const bool flash = e.flashCap != 0;
  const bool psram = e.psramCap != 0;
  if (flash && psram) return MODULE_KIND_FLASH_PSRAM;
  if (flash)          return MODULE_KIND_FLASH;
  if (psram)          return MODULE_KIND_PSRAM;
  return MODULE_KIND_BARE;
}

// TASK-3528: in-package PSRAM of 8 MB or more is Octal SPI (ESP32-S3 datasheet, Table 1-1: R8, R8V, R16V); 2 MB
// (R2, RH2, FH4R2) is Quad SPI. Octal PSRAM uses GPIO33-37 as its upper data lines and DQS (datasheet section 2.3.5).
inline bool platformModulePsramOctal(const PlatformModuleEfuse& e) {
  return platformModuleEfuseKnown(e) && platformModulePsramMB(e) >= 8;
}

// TASK-3528: is this the module of a LOLIN S3 Mini or S3 Mini Pro (ESP32-S3FH4R2: flash and PSRAM in the package)?
// 1 yes, 0 no, -1 the eFuse codes are outside the table (then the caller keeps its old test). A Classic always
// carries such a module; an OTGW32 never does (FN4/bare today, N8R8 or N8R2 planned).
inline int8_t platformModuleLolinVerdict(const PlatformModuleEfuse& e) {
  const PlatformModuleKind k = platformModuleKindFrom(e);
  if (k == MODULE_KIND_UNKNOWN) return -1;
  return k == MODULE_KIND_FLASH_PSRAM ? 1 : 0;
}

inline const char* platformModuleKindSlug(PlatformModuleKind k) {
  switch (k) {
    case MODULE_KIND_BARE:        return "bare";
    case MODULE_KIND_FLASH:       return "flash";
    case MODULE_KIND_FLASH_PSRAM: return "flash-psram";
    case MODULE_KIND_PSRAM:       return "psram";
    default:                      return "unknown";
  }
}

// The Espressif part name the eFuse describes: ESP32-S3, ESP32-S3FN8, ESP32-S3FH4R2, ESP32-S3R8, ESP32-S3R8V,
// ESP32-S3-PICO-1, or "unknown". The FN/FH letter (temperature grade) is not in eFuse: Espressif sells
// in-package flash without PSRAM as FN and with PSRAM as FH, so the name follows that.
inline void platformModuleNameFrom(const PlatformModuleEfuse& e, char* buf, size_t n) {
  if (buf == nullptr || n == 0) return;
  if (!platformModuleEfuseKnown(e)) { snprintf(buf, n, "%s", "unknown"); return; }
  if (e.pkg == 1) { snprintf(buf, n, "%s", "ESP32-S3-PICO-1"); return; }
  const unsigned f = platformModuleFlashMB(e);
  const unsigned p = platformModulePsramMB(e);
  const char* v = (p != 0 && e.psramVendor == 2) ? "V" : "";
  if (f && p)  snprintf(buf, n, "ESP32-S3FH%uR%u%s", f, p, v);
  else if (f)  snprintf(buf, n, "ESP32-S3FN%u", f);
  else if (p)  snprintf(buf, n, "ESP32-S3R%u%s", p, v);
  else         snprintf(buf, n, "%s", "ESP32-S3");
}
