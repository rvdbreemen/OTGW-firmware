// TASK-1774 host harness driver: the RTC snapshot that carries settings.ini, reboot_count.txt and
// reboot_log.txt across a reset during a filesystem OTA (ADR-233). Built by test_fs_ota_rtc_snapshot.py,
// which extracts the code under test from the revision into generated *.inc files (never copied):
//  - the fsOtaRtcSnapshot block (OTGW-ModUpdateServer-esp32.h), absent before the fix (then stubs);
//  - the fsCommitTempFile block (helperStuff.ino);
//  - writeSettings() (settingStuff.ino) with its key lines replaced by a stub body;
//  - updateRebootCount() (helperStuff.ino);
//  - _restoreRuntimeFiles() and the KEEP_LIST code with its heap copies (OTGW-ModUpdateServer-esp32.h, TASK-3385).
// The driver plays the upload server's order of calls (fill before the unmount, arm at the first chunk,
// the image replacing the partition, the restore at the end, the boot restore before readSettings()); the
// Python side checks on the source text that the upload server and setup() call them in that order.
//
// LittleFS model as in test_settings_atomic_write.cpp (esp_littlefs 1.20.3: open "w" truncates at once,
// content commits at close, rename replaces in one commit). RTC_NOINIT memory survives the modelled reset
// because the driver keeps the process alive; only the filesystem and the RAM settings are reset.
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <memory>
#include <string>
#include <vector>

class __FlashStringHelper;
#define F(s) (reinterpret_cast<const __FlashStringHelper *>(s))
#define PSTR(s) (s)
#define DebugTf(...) ((void)0)
#define DebugTln(...) ((void)0)
#define DebugT(...) ((void)0)
#define Debugln(...) ((void)0)
#define RTC_NOINIT_ATTR

struct FsModel {
  std::map<std::string, std::string> files;
  std::map<std::string, int> openCount;
  // A half-written image (a reset in the middle of the image write, 09 on .63 2026-11-14): it mounts and
  // reads, but it is full (freeBytes 0); only a write that fits a littlefs inline entry still lands. A
  // format makes it a clean, empty, writable filesystem again.
  bool broken = false;
  int formats = 0;
  std::string failWrites;   // TASK-3385: every write to this one path fails, the rest of the filesystem works
};
static const size_t kInlineMax = 256;   // model of littlefs inline data; reboot_count.txt (4 B) fits, settings.ini does not
static FsModel fs;

struct Handle {
  std::string path;
  bool writing = false;
  bool open = false;
  std::string buf;
  size_t pos = 0;
};

class File {
 public:
  File() {}
  explicit File(std::shared_ptr<Handle> h) : h_(std::move(h)) {}
  explicit operator bool() const { return h_ && h_->open; }
  size_t write(const uint8_t *p, size_t n) {
    if (!h_ || !h_->open || !h_->writing) return 0;
    if (h_->path == fs.failWrites) return 0;
    if (fs.broken && h_->buf.size() + n > kInlineMax) {   // no free block on the half-written image
      size_t room = h_->buf.size() < kInlineMax ? kInlineMax - h_->buf.size() : 0;
      h_->buf.append(reinterpret_cast<const char *>(p), room);
      return room;
    }
    h_->buf.append(reinterpret_cast<const char *>(p), n);
    return n;
  }
  size_t print(const char *s) { return write(reinterpret_cast<const uint8_t *>(s), strlen(s)); }
  size_t print(const __FlashStringHelper *s) { return print(reinterpret_cast<const char *>(s)); }
  size_t printf_P(const char *fmt, ...) {
    char tmp[512];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(tmp, sizeof(tmp), fmt, ap);
    va_end(ap);
    return print(tmp);
  }
  size_t printf(const char *fmt, ...) {
    char tmp[512];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(tmp, sizeof(tmp), fmt, ap);
    va_end(ap);
    return print(tmp);
  }
  size_t println(uint32_t v) {
    char tmp[16];
    snprintf(tmp, sizeof(tmp), "%u\r\n", static_cast<unsigned>(v));
    return print(tmp);
  }
  size_t position() const { return h_ ? (h_->writing ? h_->buf.size() : h_->pos) : 0; }
  size_t size() const { return h_ ? h_->buf.size() : 0; }
  int available() const { return (h_ && h_->open && !h_->writing) ? static_cast<int>(h_->buf.size() - h_->pos) : 0; }
  int read() {
    if (!available()) return -1;
    return static_cast<unsigned char>(h_->buf[h_->pos++]);
  }
  size_t read(uint8_t *p, size_t n) {
    size_t i = 0;
    for (; i < n && available(); i++) p[i] = static_cast<uint8_t>(read());
    return i;
  }
  size_t readBytesUntil(char term, char *p, size_t n) {
    size_t i = 0;
    while (i < n && available()) {
      int c = read();
      if (c == term) break;
      p[i++] = static_cast<char>(c);
    }
    return i;
  }
  void close() {
    if (!h_ || !h_->open) return;
    if (h_->writing) fs.files[h_->path] = h_->buf;
    fs.openCount[h_->path]--;
    h_->open = false;
  }
 private:
  std::shared_ptr<Handle> h_;
};

struct LittleFSModel {
  bool begin() { return true; }
  void end() {}
  bool format() { fs.files.clear(); fs.openCount.clear(); fs.broken = false; fs.formats++; return true; }
  bool exists(const char *p) { return fs.files.count(p) != 0; }
  File open(const char *p, const char *mode, bool = false) {
    auto h = std::make_shared<Handle>();
    h->path = p;
    if (mode[0] == 'w') {
      fs.files[p] = "";
      h->writing = true;
    } else {
      if (!exists(p)) return File();
      h->buf = fs.files[p];
    }
    h->open = true;
    fs.openCount[p]++;
    return File(h);
  }
  bool remove(const char *p) { return fs.files.erase(p) != 0; }
  bool rename(const char *a, const char *b) {
    if (!exists(a) || fs.openCount[a] > 0 || fs.openCount[b] > 0) return false;
    fs.files[b] = fs.files[a];
    fs.files.erase(a);
    return true;
  }
};
static LittleFSModel LittleFS;
static bool LittleFSmounted = true;
static unsigned long millis() { return 0; }

// esp_rom_crc32_le() as in the ROM (the zlib CRC-32: reflected 0xEDB88320, ~crc in and out).
static uint32_t esp_rom_crc32_le(uint32_t crc, const uint8_t *buf, uint32_t len) {
  crc = ~crc;
  for (uint32_t i = 0; i < len; i++) {
    crc ^= buf[i];
    for (int k = 0; k < 8; k++) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
  }
  return ~crc;
}

struct { void write(int) {} } debugTelnet;
struct { struct { bool bFsImageWriting = false; } flash; } state;
struct { char sHostname[32] = "otgw"; char sHTTPpasswd[32] = ""; } settings;
static bool settingsJsonFirstEntry = true;
static bool settingsWriteBlocked() { return false; }   // TASK-3195 guard of settingStuff.ino: no upload is pending in this test; the guard itself is tested by tests/test_migrate_settings_upload_guard.py
static bool settingsNotRead = false;   // TASK-4019: cleared after a good write; tested by tests/test_read_settings_no_filesystem_4019.py
static void safebootSyncNvs(const char *, const char *) {}

#include "defines.inc"
#include "helper.inc"
#include "snapshot.inc"
#ifdef FS_OTA_RTC_MAGIC
#define FS_OTA_RTC_BUDGET_FOR_TEST sizeof(g_fsOtaRtc.data)   // TASK-1931: the snapshot's real data budget
#else
#define FS_OTA_RTC_BUDGET_FOR_TEST 0                         // before TASK-1774: no snapshot at all
#endif

#ifndef FS_OTA_RTC_MAGIC   // the revision has no snapshot (before the fix): the calls do nothing
static void fsOtaRtcFill() {}
static void fsOtaRtcArm() {}
static void fsOtaRtcWipe() {}
static void fsOtaRtcDropSettings() {}
static void fsOtaRtcRestoreAtBoot(bool) {}
static bool fsOtaRtcArmed() { return false; }
static void fsOtaRtcMarkConsistent() {}
#endif

// RAM settings: what writeSettings() writes. The body stands in for the ~200 key lines.
static std::string g_ramSettings = std::string(5600, 'u');
static void writeSettingsBody(File &file) { file.print(g_ramSettings.c_str()); }

#include "settings.inc"
#include "rebootcount.inc"

// TASK-3385: what the real _restoreRuntimeFiles() and _keepFiles() call. No PSRAM; the internal heap is one number,
// the largest free block. The OpenTherm profiles and the SAT state are written from RAM and are not in this test.
static uint32_t g_largestBlock = 40000;
static uint32_t platformMaxFreeBlock() { return g_largestBlock; }
static void *platformPsramAllocOnce(size_t) { return nullptr; }
static void settingsMarkClean() {}
static void settingsMarkDirty() {}
static void saveOtSupportFilesForced() {}
static void satPersistAllToFs() {}
struct UploadServer {
  bool _serial_output = true;
  bool _satLoadedAtFsStart = true;
#include "upload.inc"
};
static UploadServer g_upload;
static const uint32_t LOW_HEAP = 8180;   // the largest block of both captures: below 8192 B plus the smallest file

static const char *SET = "/settings.ini";
static const char *CNT = "/reboot_count.txt";
static const char *LOG = "/reboot_log.txt";
static const std::string IMAGE_DEFAULT = "{\n  \"hostname\": \"OTGW2\",\n  \"MQTTbroker\": \"homeassistant.local\"\n}\n";

// The unit before the filesystem OTA: the user's settings as the last save wrote them, a counter and a log.
static std::string g_userFile;
static void unitBefore(size_t settingsBytes = 5600) {
  fs = FsModel();
  LittleFSmounted = true;
  g_ramSettings = std::string(settingsBytes, 'u');
  writeSettings(false);
  g_userFile = fs.files[SET];
  fs.files[CNT] = "41\r\n";
  fs.files[LOG] = std::string(1450, 'L');
}

// The upload server's steps (OTGW-ModUpdateServer-esp32.h), in the order the Python side checks.
// between: what changes on the filesystem after the heap copies and before the snapshot, so that a test can tell
// the two copies apart.
static void uploadStart(void (*between)() = nullptr) {
  g_upload._keepFiles();
  if (between) between();
  fsOtaRtcFill();
  LittleFSmounted = false;
}
static void firstChunk() { fsOtaRtcArm(); }
// Update.end(true) of a complete image (the upload server marks the snapshot consistent there).
static void imageComplete() { fsOtaRtcMarkConsistent(); }
static void imageLanded() { fs = FsModel(); fs.files[SET] = IMAGE_DEFAULT; fs.files["/v2.html.gz"] = "ui"; }
// A reset in the middle of the image write: the half image mounts, shows a truncated settings.ini (here the
// first 600 B of the user's file, as on .63) and is full.
static void imageHalfWritten() {
  std::string prefix = g_userFile.substr(0, 600);
  fs = FsModel();
  fs.files[SET] = prefix;
  fs.files["/v2.html.gz"] = "u";
  fs.broken = true;
}
static void restoreAtEnd() {   // the end handler after the remount: the real _restoreRuntimeFiles()
  LittleFSmounted = true;
  g_upload._restoreRuntimeFiles();
}
static std::string onFlash(const char *p) { return fs.files.count(p) ? fs.files[p] : std::string("(missing)"); }
static std::string sizeOf(const char *p) {
  return fs.files.count(p) ? std::to_string(fs.files[p].size()) + " B" : std::string("missing");
}

// A reset: RAM is lost (settings come back from the file), RTC_NOINIT and the filesystem stay.
struct BootResult { std::string settingsFile; uint32_t count; std::string log; };
static BootResult rebootUnit() {
  LittleFSmounted = true;
  g_ramSettings.clear();
  fsOtaRtcRestoreAtBoot(LittleFSmounted);
  BootResult r;
  r.settingsFile = fs.files.count(SET) ? fs.files[SET] : std::string("(missing)");   // what readSettings() reads
  r.count = updateRebootCount();
  r.log = fs.files.count(LOG) ? fs.files[LOG] : std::string("(missing)");
  return r;
}

static std::string what(const std::string &s) {
  if (s == g_userFile) return "the user's settings";
  if (s == IMAGE_DEFAULT) return "the image's default settings.ini";
  return "other (" + std::to_string(s.size()) + " B)";
}

static int report(const char *id, bool ok, const char *title, const std::string &got) {
  printf("CASE %s %s\n     %s\n     got : %s\n", id, ok ? "pass" : "FAIL", title, got.c_str());
  return ok ? 0 : 1;
}

static bool rtcClean() {
#ifdef FS_OTA_RTC_MAGIC
  if (g_fsOtaRtc.magic != 0) return false;
  for (size_t i = 0; i < sizeof(g_fsOtaRtc.data); i++)
    if (g_fsOtaRtc.data[i] != 0) return false;
  for (size_t i = 0; i < FS_OTA_RTC_SLOTS; i++)
    if (g_fsOtaRtc.len[i] != 0) return false;
#endif
  return true;
}

int main(int argc, char **argv) {
  const std::string c = argc > 1 ? argv[1] : "";
#ifdef FS_OTA_RTC_MAGIC
  memset(&g_fsOtaRtc, 0xA5, sizeof(g_fsOtaRtc));   // RTC garbage after power-on
#endif
  if (c == "T1") {   // a reset during the write, after the image replaced the partition
    unitBefore();
    uploadStart(); firstChunk(); imageLanded();
    BootResult r = rebootUnit();
    bool ok = r.settingsFile == g_userFile && r.count == 42 && r.log.size() >= 1450;
    return report("T1", ok, "a reset during the write keeps the user's settings, the counter (41 -> 42) and the log",
                  what(r.settingsFile) + ", count " + std::to_string(r.count) + ", log " + std::to_string(r.log.size()) + " B");
  }
  if (c == "T2") {   // a complete filesystem OTA, then a normal reboot
    unitBefore();
    uploadStart(); firstChunk(); imageLanded(); imageComplete();
    g_ramSettings = std::string(5600, 'u');
    restoreAtEnd();
    bool armed = fsOtaRtcArmed();
    BootResult r = rebootUnit();
    bool ok = !armed && rtcClean() && r.settingsFile == g_userFile && r.count == 42;
    return report("T2", ok, "a complete filesystem OTA restores from RAM and leaves no armed snapshot",
                  std::string(armed ? "armed after restore, " : "disarmed, ") + what(r.settingsFile) +
                  ", count " + std::to_string(r.count));
  }
  if (c == "T3") {   // the restore wrote settings.ini, then a reset before the wipe at its end
    unitBefore();
    uploadStart(); firstChunk(); imageLanded(); imageComplete();
    LittleFSmounted = true;
    g_ramSettings = std::string(5600, 'n');   // RAM is newer than the snapshot (the user changed a setting)
    writeSettings(false);
    std::string written = fs.files[SET];
    BootResult r = rebootUnit();
    bool ok = r.settingsFile == written;
    return report("T3", ok, "a reset after the restore's settings write keeps that write, not the older snapshot",
                  r.settingsFile == written ? "the restore's write" : what(r.settingsFile));
  }
  if (c == "T4") {   // a failed OTA (no restore), the user saves settings later, then a reset
    unitBefore();
    uploadStart(); firstChunk(); imageLanded();
    LittleFSmounted = true;
    g_ramSettings = std::string(5600, 'n');
    writeSettings(false);
    std::string later = fs.files[SET];
    BootResult r = rebootUnit();
    // The write never completed, so the boot formats the half image and the later save is gone with it; the
    // snapshot's copy (the settings before the OTA) is restored instead of the image's default.
    bool ok = r.settingsFile == g_userFile && r.count == 42;
    return report("T4", ok, "a settings save after a failed write does not drop the snapshot; the boot restores it",
                  (r.settingsFile == later ? std::string("the later save") : what(r.settingsFile)) +
                  ", count " + std::to_string(r.count));
  }
  if (c == "T5") {   // an upload refused before any byte (too large, Update.begin() failed): never armed
    unitBefore();
    uploadStart();
    fsOtaRtcWipe();
    LittleFSmounted = true;
    bool clean = rtcClean();
    BootResult r = rebootUnit();
    bool ok = clean && r.settingsFile == g_userFile && r.count == 42;
    return report("T5", ok, "an upload refused before the first chunk leaves nothing in RTC and nothing restored",
                  std::string(clean ? "RTC clean, " : "RTC holds data, ") + what(r.settingsFile));
  }
  if (c == "T6") {   // settings.ini larger than the snapshot: not protected, the counter and log still are
    unitBefore(7500);
    uploadStart(); firstChunk(); imageLanded();
    BootResult r = rebootUnit();
    // Not in the snapshot, so not protected: the half image is formatted and readSettings() finds no file
    // (the firmware's own defaults), never a partial copy of the user's file.
    bool ok = r.settingsFile == "(missing)" && r.count == 42 && r.log.size() >= 1450;
    return report("T6", ok, "a settings.ini that does not fit is not kept partly; the counter and log are kept",
                  what(r.settingsFile) + ", count " + std::to_string(r.count));
  }
  if (c == "T7") {   // a damaged snapshot is ignored
    unitBefore();
    uploadStart(); firstChunk();
#ifdef FS_OTA_RTC_MAGIC
    g_fsOtaRtc.data[10] ^= 0x40;
#endif
    imageLanded();
    BootResult r = rebootUnit();
    bool ok = r.settingsFile == IMAGE_DEFAULT && rtcClean();
    return report("T7", ok, "a snapshot with a bad CRC restores nothing and is wiped",
                  what(r.settingsFile) + (rtcClean() ? ", RTC clean" : ", RTC holds data"));
  }
  if (c == "T9") {   // a reset in the middle of the image write leaves a half-written, full filesystem
    unitBefore();
    uploadStart(); firstChunk(); imageHalfWritten();
    BootResult r = rebootUnit();
    bool ok = r.settingsFile == g_userFile && r.count == 42 && r.log.size() >= 1450 && !fs.broken;
    return report("T9", ok, "a reset mid-write: the half image is formatted and the user's settings, counter and log come back",
                  what(r.settingsFile) + ", count " + std::to_string(r.count) + ", log " + std::to_string(r.log.size()) +
                  " B, fs " + (fs.broken ? "still broken" : "writable") + ", formats " + std::to_string(fs.formats));
  }
  if (c == "T11" || c == "T12" || c == "T14") {
    // TASK-1904 cross-check of the budget (7424 B of data): T11 the worst case, a 5700 B settings.ini and a
    // reboot log of 20 full 160 B lines (3200 B, each ending CRLF): the log does not fit after the settings; since
    // ADR-246 (TASK-1931) its newest whole lines that fit come back (the longest CRLF-terminated prefix), settings
    // and counter too. T12 as measured on .63 (settings.ini 5659 B, log 1178 B) plus the 16 B the raw reset code
    // adds to each of the 20 boot lines: all three fit whole. T14 lines of varying length (60 to 239 B) and a cut
    // that falls inside a line: only whole lines, never the partial one.
    const bool partial = (c != "T12");
    const size_t wantSettings = (c == "T12") ? 5659 : 5700;
    std::string logText;
    if (c == "T12") {
      logText = std::string(1178 + 20 * 16, 'L');
    } else {
      for (int k = 0; k < 20; k++) {
        const size_t len = (c == "T11") ? 160 : 60 + (size_t)((k * 37) % 180);   // T14: 60..239 B incl. CRLF
        std::string line(len - 2, (char)('a' + k));
        logText += line + "\r\n";
      }
    }
    g_ramSettings.clear();
    fs = FsModel();
    writeSettings(false);
    const size_t overhead = fs.files[SET].size();
    unitBefore(wantSettings > overhead ? wantSettings - overhead : 0);
    fs.files[LOG] = logText;
    const size_t settingsSize = g_userFile.size();
    uploadStart(); firstChunk(); imageHalfWritten();
    BootResult r = rebootUnit();
    const bool settingsOk = r.settingsFile == g_userFile && r.count == 42;
    bool logOk;
    std::string logWhat;
    if (!partial) {
      logOk = r.log == logText;
      logWhat = logOk ? "restored whole" : std::to_string(r.log.size()) + " B";
    } else {
      // The expected prefix: the newest whole lines that fit next to settings.ini and the counter.
      const size_t room = FS_OTA_RTC_BUDGET_FOR_TEST - settingsSize - std::string("41\r\n").size();
      size_t want = 0;
      for (size_t k = 2; k <= logText.size() && k <= room; k++)
        if (logText[k - 2] == '\r' && logText[k - 1] == '\n') want = k;
      const std::string expect = logText.substr(0, want);
      logOk = want > 0 && r.log == expect;
      logWhat = r.log == "(missing)" ? std::string("not restored (skipped whole)")
                                     : std::to_string(r.log.size()) + " B (" +
                                           (r.log == expect ? "the newest whole lines that fit" : "NOT the expected prefix") +
                                           ", want " + std::to_string(want) + " B of " + std::to_string(logText.size()) + ")";
    }
    const bool ok = settingsOk && logOk;
    std::string got = "settings.ini " + std::to_string(settingsSize) + " B, log " + std::to_string(logText.size()) +
                      " B -> " + what(r.settingsFile) + ", count " + std::to_string(r.count) + ", log " + logWhat;
    return report(c.c_str(), ok,
                  c == "T11" ? "worst case: settings and counter come back, plus the log's newest whole lines that fit"
                  : c == "T14" ? "lines of varying length: only whole lines of the log come back, never a partial one"
                               : "the .63 sizes with the longer boot lines: settings, counter and log all fit and come back",
                  got);
  }
  if (c == "T13") {
    // TASK-1918 upgrade transition: the new firmware places its RTC records 0x20 B higher (the safeboot guard
    // takes 0x50000200-0x5000021f), so on its first boot g_fsOtaRtc holds the old firmware's bytes from offset
    // 0x20 on. Worst stale case: the old firmware left an armed, not consistent snapshot, while the filesystem
    // itself is intact (the app OTA does not touch it). The new firmware must not take that for a half-written
    // image: no format, no restore over the user's files. Control: the same snapshot unshifted IS acted on.
    auto run = [&](bool shifted, int &formats, std::string &settingsWhat) {
      unitBefore();
      const FsModel userFs = fs;
      uploadStart(); firstChunk(); imageHalfWritten();   // armed, not consistent, as the old firmware leaves it
      fs = userFs;                                        // the filesystem is intact
#ifdef FS_OTA_RTC_MAGIC
      if (shifted) {
        std::vector<uint8_t> raw(sizeof(g_fsOtaRtc));
        memcpy(raw.data(), &g_fsOtaRtc, raw.size());
        memset(&g_fsOtaRtc, 0xA5, sizeof(g_fsOtaRtc));    // past the old record: other data or garbage
        memcpy(&g_fsOtaRtc, raw.data() + 0x20, raw.size() - 0x20);
      }
#else
      (void)shifted;
#endif
      const int before = fs.formats;
      BootResult r = rebootUnit();
      formats = fs.formats - before;
      settingsWhat = what(r.settingsFile);
    };
    int fShift = 0, fCtl = 0;
    std::string sShift, sCtl;
    run(true, fShift, sShift);
    run(false, fCtl, sCtl);
    const bool ok = fShift == 0 && sShift == "the user's settings" && fCtl > 0;
    return report("T13", ok,
                  "old layout read 0x20 B higher is rejected (no format, user's files kept); unshifted it is acted on",
                  "shifted: " + std::to_string(fShift) + " formats, " + sShift + "; unshifted control: " +
                      std::to_string(fCtl) + " formats, " + sCtl);
  }
  if (c == "T10") {   // a reset between Update.end() of a complete image and the restore
    unitBefore();
    uploadStart(); firstChunk(); imageLanded(); imageComplete();
    BootResult r = rebootUnit();
    bool ui = fs.files.count("/v2.html.gz") != 0;
    bool ok = r.settingsFile == g_userFile && r.count == 42 && r.log.size() >= 1450 && fs.formats == 0 && ui;
    return report("T10", ok, "a reset after a complete image: no format (the web UI stays), settings, counter and log restored",
                  what(r.settingsFile) + ", count " + std::to_string(r.count) + ", formats " + std::to_string(fs.formats) +
                  (ui ? ", web UI kept" : ", web UI lost"));
  }
  if (c == "T8") {   // the counter and log on flash are not replaced; the snapshot is wiped after the boot
    unitBefore();
    uploadStart(); firstChunk(); imageLanded(); imageComplete();
    fs.files[CNT] = "77\r\n";
    fs.files[LOG] = std::string(30, 'N');
    BootResult r = rebootUnit();
    bool ok = r.count == 78 && r.log.size() == 30 && rtcClean();
    return report("T8", ok, "an existing counter and log are kept; the snapshot (with secrets) is wiped at boot",
                  "count " + std::to_string(r.count) + ", log " + std::to_string(r.log.size()) + " B" +
                  (rtcClean() ? ", RTC clean" : ", RTC holds data"));
  }
  // TASK-3385: the end of a filesystem OTA while the heap copies were refused (low heap, no PSRAM). The snapshot holds
  // the counter and the log; the old code wiped it without looking whether the two files were there.
  if (c == "T15" || c == "T19") {   // T15: the image has neither file. T19: both are there, but empty
    unitBefore();
    const std::string cnt = fs.files[CNT], log = fs.files[LOG];
    g_largestBlock = LOW_HEAP;
    uploadStart(); firstChunk(); imageLanded(); imageComplete();
    if (c == "T19") { fs.files[CNT] = ""; fs.files[LOG] = ""; }
    restoreAtEnd();
    const bool back = onFlash(CNT) == cnt && onFlash(LOG) == log;
    const std::string got = "counter " + sizeOf(CNT) + ", log " + sizeOf(LOG);
    const bool clean = rtcClean();
    BootResult r = rebootUnit();
    const bool ok = back && clean && r.settingsFile == g_userFile && r.count == 42 && r.log == log;
    return report(c.c_str(), ok,
                  c == "T15" ? "low heap, no heap copy: the counter and the log come back byte for byte from the snapshot"
                             : "low heap and two empty files: they are filled from the snapshot",
                  got + (clean ? ", RTC clean" : ", RTC holds data") + ", next boot count " + std::to_string(r.count) +
                      ", log " + std::to_string(r.log.size()) + " B");
  }
  if (c == "T16") {   // the heap copies were made: the snapshot must not write over them
    unitBefore();
    std::string log;
    for (int k = 0; k < 25; k++) log += std::string(158, (char)('a' + k)) + "\r\n";   // 4000 B: the snapshot holds a part
    fs.files[LOG] = log;
    uploadStart([] { fs.files[CNT] = "55\r\n"; });   // the heap copy says 41, the snapshot 55
    firstChunk(); imageLanded(); imageComplete();
    restoreAtEnd();
    const bool ok = onFlash(CNT) == "41\r\n" && onFlash(LOG) == log && rtcClean();
    return report("T16", ok, "a heap copy that was made is not replaced by the snapshot",
                  "counter " + onFlash(CNT).substr(0, 2) + " (heap 41, snapshot 55), log " + sizeOf(LOG) + " of 4000 B");
  }
  if (c == "T17") {   // the settings write fails: the snapshot stays for the next boot, slot 0 is still in it
    unitBefore();
    const std::string cnt = fs.files[CNT], log = fs.files[LOG];
    g_largestBlock = LOW_HEAP;
    uploadStart(); firstChunk(); imageLanded(); imageComplete();
    fs.failWrites = "/settings.tmp";
    restoreAtEnd();
    const bool back = onFlash(CNT) == cnt && onFlash(LOG) == log;
    const std::string got = "counter " + sizeOf(CNT) + ", log " + sizeOf(LOG);
    const bool kept = fsOtaRtcArmed() && onFlash(SET) == IMAGE_DEFAULT;
    fs.failWrites.clear();
    fs.files[CNT] = "90\r\n";   // written by the running unit after the restore
    BootResult r = rebootUnit();
    const bool ok = back && kept && r.settingsFile == g_userFile && r.count == 91 && r.log == log && rtcClean();
    return report("T17", ok, "a failed settings write: counter and log are back at once, the snapshot restores the settings at boot",
                  got + (kept ? ", snapshot kept" : ", snapshot gone") + ", next boot " + what(r.settingsFile) + ", count " +
                      std::to_string(r.count) + ", log " + std::to_string(r.log.size()) + " B");
  }
  if (c == "T18") {   // a counter and a log written after the restore are newer than anything in RTC
    unitBefore();
    g_largestBlock = LOW_HEAP;
    uploadStart(); firstChunk(); imageLanded(); imageComplete();
    restoreAtEnd();
    fs.files[CNT] = "90\r\n";
    fs.files[LOG] = std::string(30, 'N');
    BootResult r = rebootUnit();
    const bool ok = r.count == 91 && r.log == std::string(30, 'N') && rtcClean();
    return report("T18", ok, "a counter and a log written after the restore are not replaced at the next boot",
                  "count " + std::to_string(r.count) + ", log " + std::to_string(r.log.size()) + " B");
  }
  if (c == "T20") {   // damaged between the arming and the restore; writeSettings() itself computes a new CRC
    unitBefore();
    g_largestBlock = LOW_HEAP;
    uploadStart(); firstChunk(); imageLanded(); imageComplete();
#ifdef FS_OTA_RTC_MAGIC
    g_fsOtaRtc.data[fsOtaRtcUsed() - 10] ^= 0x40;   // in the log
#endif
    restoreAtEnd();
    const bool ok = onFlash(CNT) == "(missing)" && onFlash(LOG) == "(missing)" && onFlash(SET) == g_userFile && rtcClean();
    return report("T20", ok, "a damaged snapshot fills nothing at the end of the upload, and is wiped",
                  "counter " + sizeOf(CNT) + ", log " + sizeOf(LOG) + (rtcClean() ? ", RTC clean" : ", RTC holds data"));
  }
  printf("unknown case %s\n", c.c_str());
  return 2;
}
