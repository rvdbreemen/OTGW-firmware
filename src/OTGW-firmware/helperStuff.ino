/* 
***************************************************************************  
**  Program  : helperStuff
**  Version  : v2.1.0-beta.14
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**     based on Framework ESP8266 from Willem Aandewiel
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.                                                            
***************************************************************************      
*/

#include <Arduino.h>  // for type definitions
// PROGMEM_readAnything template is defined in helperStuff.h (included via OTGW-firmware.h)

//===========================================================================================
// Get High Resolution Timestamp for Logs
//===========================================================================================
const char* getOTLogTimestamp() {
  static char timestamp[16]; // "HH:MM:SS.mmmmmm"
  timeval now;
  gettimeofday(&now, nullptr);
  // Default to UTC if not initialized, but typically settings.ntp.sTimezone is valid
  // Recreating the timezone object is what _debugBOL does, so we follow that pattern
  // assuming timezoneManager is available.
  TimeZone myTz = timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
  if (myTz.isError()) {
    // Fallback if generic name failed
    myTz = TimeZone::forTimeOffset(TimeOffset::forMinutes(0)); 
  }
  
  ZonedDateTime myTime = ZonedDateTime::forUnixSeconds64(now.tv_sec, myTz);

  // 6 digit subsecond resolution from microseconds (0..999999)
  const unsigned long subSeconds = (unsigned long)(now.tv_usec);

  snprintf_P(timestamp, sizeof(timestamp), PSTR("%02d:%02d:%02d.%06lu"),
           myTime.hour(), myTime.minute(), myTime.second(), subSeconds);

  return timestamp;
}

//===========================================================================================
// Note: This function returns a pointer to a substring of the original string.
// If the given string was allocated dynamically, the caller must not overwrite
// that pointer with the returned value, since the original pointer must be
// deallocated using the same allocator with which it was allocated.  The return
// value must NOT be deallocated using free() etc.
char *trimwhitespace(char *str)
{
  char *end;

  // Trim leading space
  while(isspace((unsigned char)*str)) str++;

  if(*str == 0)  // All spaces?
    return str;

  // Trim trailing space
  end = str + strlen(str) - 1;
  while(end > str && isspace((unsigned char)*end)) end--;

  // Write new null terminator character
  end[1] = '\0';

  return str;
}



//===========================================================================================
boolean isValidIP(IPAddress ip)
{
 /* Works as follows:
   *  example: 
   *  127.0.0.1 
   *   1 => 127||0||0||1 = 128>0 = true 
   *   2 => !(false || false) = true
   *   3 => !(false || false || false || false ) = true
   *   4 => !(true && true && true && true) = false
   *   5 => !(false) = true
   *   true && true & true && false && true = false ==> correct, this is an invalid addres
   *   
   *   0.0.0.0
   *   1 => 0||0||0||0 = 0>0 = false 
   *   2 => !(true || true) = false
   *   3 => !(false || false || false || false) = true
   *   4 => !(true && true && true && tfalse) = true
   *   5 => !(false) = true
   *   false && false && true && true && true = false ==> correct, this is an invalid addres
   *   
   *   192.168.0.1 
   *   1 => 192||168||0||1 =233>0 = true 
   *   2 => !(false || false) = true
   *   3 +> !(false || false || false || false) = true
   *   4 => !(false && false && true && true) = true
   *   5 => !(false) = true
   *   true & true & true && true && true = true ==> correct, this is a valid address
   *   
   *   255.255.255.255
   *   1 => 255||255||255||255 =255>0 = true 
   *   2 => !(false || false ) = true
   *   3 => !(true && true && true && true) = false  (all four octets are 255 => global broadcast)
   *   true && true && false = false ==> correct, this is an invalid address
   *   
   *   0.123.12.1       => true && false && true && true && true = false  ==> correct, this is an invalid address 
   *   10.0.0.0         => true && false && true && true && true = false  ==> correct, this is an invalid address 
   *   10.255.0.1       => true && true && true && true && true = true    ==> correct, this is a valid address 
   *   150.150.255.150  => true && true && true && true && true = true    ==> correct, this is a valid address 
   *   
   *   123.21.1.99      => true && true && true && true && true = true    ==> correct, this is a valid address 
   *   1.1.1.1          => true && true && true && true && true = true    ==> correct, this is a valid address 
   *   
   *   Some references on valid ip addresses: 
   *   - https://www.rfc-editor.org/rfc/rfc3986 (IPv4 octet range 0-255)
   *   - https://www.rfc-editor.org/rfc/rfc1123 (dotted-decimal host syntax)
   *   
   */
  boolean _isValidIP = false;
  _isValidIP = ((ip[0] || ip[1] || ip[2] || ip[3])>0);                             // if any bits are set, then it is not 0.0.0.0
  _isValidIP &= !((ip[0]==0) || (ip[3]==0));                                       // if either the first or last is a 0, then it is invalid
  _isValidIP &= !(ip[0]==255 && ip[1]==255 && ip[2]==255 && ip[3]==255);             // only reject global broadcast address 255.255.255.255
  _isValidIP &= !(ip[0]==127 && ip[1]==0 && ip[2]==0 && ip[3]==1);                 // if not 127.0.0.0 then it might be valid
  _isValidIP &= !(ip[0]>=224);                                                     // if ip[0] >=224 then reserved space  
  
  // DebugTf( PSTR("%d.%d.%d.%d"), ip[0], ip[1], ip[2], ip[3]);
  // if (_isValidIP) 
  //   Debugln(F(" = Valid IP")); 
  // else 
  //   Debugln(F(" = Invalid IP!"));
    
  return _isValidIP;
  
} //  isValidIP()


// --- fsCommitTempFile start
// TASK-1913: open(path, "w") commits the truncation to flash at once (esp_littlefs syncs a file
// opened for writing), and the new content only at close(). A reset in between leaves an empty
// file. So a writer writes a temp file, closes it, and calls this: the temp file replaces path
// only when it holds exactly `expected` bytes. lfs_rename() replaces an existing destination in
// one metadata commit, so path is always the old or the new file, never a short one. On a short
// write or a failed rename (EBUSY while path is open) the temp file goes and path stays as it was.
bool fsCommitTempFile(const char *tmpPath, const char *path, size_t expected)
{
  File check = LittleFS.open(tmpPath, "r");
  const size_t onFlash = check ? check.size() : 0;
  if (check) check.close();
  if (expected == 0 || onFlash != expected || !LittleFS.rename(tmpPath, path)) {
    if (LittleFS.exists(tmpPath)) LittleFS.remove(tmpPath);
    return false;
  }
  return true;
}
// --- fsCommitTempFile end


uint32_t updateRebootCount()
{
  //simple function to keep track of the number of reboots 
  //return: number of reboots (if it goes as planned)
  uint32_t _reboot = 0;
  #define REBOOTCNT_FILE "/reboot_count.txt"
  #define REBOOTCNT_TMP_FILE "/reboot_count.tmp"
  if (!state.flash.bFsImageWriting && LittleFS.begin()) {   // TASK-1909: never mount over an image being written
    //start with opening the file
    File fh = LittleFS.open(REBOOTCNT_FILE, "r");
    if (fh) {
      //read from file
      if (fh.available()){
        //read the first line — static char avoids heap allocation (ADR-004)
        char cntBuf[12] = {0};
        uint8_t n = fh.readBytesUntil('\n', cntBuf, sizeof(cntBuf) - 1);
        cntBuf[n] = '\0';
        _reboot = (uint32_t)strtoul(cntBuf, nullptr, 10);
      }
    }
    fh.close();
    //increment reboot counter
    _reboot++;
    //write back the reboot counter: temp file + rename, so a reset here cannot empty it (TASK-1913)
    size_t written = 0;
    fh = LittleFS.open(REBOOTCNT_TMP_FILE, "w");
    if (fh) {
      written = fh.println(_reboot);
      fh.close();
    }
    if (!fsCommitTempFile(REBOOTCNT_TMP_FILE, REBOOTCNT_FILE, written)) {
      DebugTln(F("Reboot count: write failed, file kept"));
    }
  }
  DebugTf(PSTR("Reboot count = [%d]\r\n"), _reboot);
  return _reboot;
}

// Maximum length for filesystem probe paths
#define FS_PROBE_PATH_MAX 32

bool updateLittleFSStatus(const char *probePath)
{
  // Default probe path stored in PROGMEM
  static const char defaultPath[] PROGMEM = "/.health";
  bool useDefault = (probePath == nullptr);
  
  LittleFSmounted = platformFSInfo(LittleFSinfo);
  if (!LittleFSmounted) {
    return false;
  }
  
  // Handle PROGMEM string for default path or use provided path
  char pathBuffer[FS_PROBE_PATH_MAX];
  const char *path;
  if (useDefault) {
    strncpy_P(pathBuffer, defaultPath, sizeof(pathBuffer) - 1);
    pathBuffer[sizeof(pathBuffer) - 1] = '\0';
    path = pathBuffer;
  } else {
    path = probePath;
  }
  
  File probe = LittleFS.open(path, "w");
  if (probe) {
    size_t written = probe.println(F("ok"));
    if (written == 0) {
      // Write failed (e.g. disk full or filesystem error)
      LittleFSmounted = false;
    } else {
      probe.flush();
    }
    probe.close();
  } else {
    LittleFSmounted = false;
  }
  return LittleFSmounted;
}

// TASK-1865: the LittleFS mount check and the write probe run here, on the loop task. They used to run in
// sendHealth() on async_tcp, where every health poll did two full lfs_fs_size() traversals (one cross-core flash
// read per block) only to refresh LittleFSmounted; a hang in such a flash read starved the loop task on the same core
// into the task watchdog (core dump beta.182). TASK-2020: one read-only mount check every 60 s, also while LittleFSmounted
// is false (the TASK-1205 recovery); the 5-min write probe is gone. The caller skips it while flashing.
// --- fsFileFlags begin
// TASK-1899: /api/v2/simulate and /api/v2/device/info report whether two files exist. Their handlers run on async_tcp,
// where LittleFS.exists() is a cross-core flash read; one of them hung there and starved the loop task into the task
// watchdog (gruijter, 13 Nov 04:00:54, core dump). The loop task now checks both files and the handlers read the flags.
void refreshLittleFSFileFlags() {
  LittleFSsimFilePresent   = LittleFSmounted && LittleFS.exists(F("/otgw_simulation.log"));
  LittleFSupdateIncomplete = LittleFSmounted && LittleFS.exists(F(FS_UPDATE_INCOMPLETE_FILE));
}
// --- fsFileFlags end

// TASK-1995: one telnet line when a LittleFS step of the loop takes 100 ms or more, so a [loop-stall] in the
// background step can be tied to its cause. Diagnostics only: no output below the threshold.
static void fsSlowNote(PGM_P step, uint32_t t0)
{
  const uint32_t dt = millis() - t0;
  if (dt >= 100) DebugTf(PSTR("[fs-slow] %s %lu ms\r\n"), step, (unsigned long)dt);
}

// TASK-1995 Step B: the mount check runs on the fsWriter task (core 0), not on the loop task. In 09's capture on .61
// (beta.366) it cost 103-179 ms every minute. loopLittleFSStatus() only raises a request; the writer task takes it
// between two writes (owner-task pattern).
// TASK-2020: the check only reads. The 5-min /.health write probe is gone: a flash write or erase over SPI1 stops the
// other core too (ESP-IDF v5.5.1 'Concurrency Constraints for Flash on SPI1', auto-suspend off), so its erase stalled
// the loop task whichever task wrote (09, .61, 370+ad83aff: probe 228 ms, stall 217 ms). The 60-s check also runs while
// LittleFSmounted is false, so a filesystem that reads again is reported mounted again within a minute (the TASK-1205
// recovery the probe did every 5 min). A filesystem that reads but no longer writes is reported by the writes through
// the writer task (fsWriterWriteFailed()).
// --- fsHealth begin
static std::atomic<bool> s_fsMountCheckRequest{false};
// A slow check measured on the writer task, in ms (0 = none). The loop task prints it: the writer task prints nothing,
// because _debugBOL() works in static buffers every caller shares (two tasks printing at once mix their lines; the
// telnet write itself is locked), and the formatting needs stack the writer task does not have.
static std::atomic<uint32_t> s_fsHealthNote{0};

// Runs on the writer task (fsWriterStep(), after its pause and image-write checks), or on the loop task when the
// writer task does not run. While flashing a request waits. Returns true when it ran a check. No Debug* or telnet
// output here.
bool fsHealthService()
{
  if (isFlashing()) return false;
  if (!s_fsMountCheckRequest.exchange(false)) return false;
  const uint32_t t0 = millis();
  LittleFSmounted = platformFSInfo(LittleFSinfo);
  const uint32_t dt = millis() - t0;
  if (dt >= 100) s_fsHealthNote = dt;
  return true;
}

// On the loop task: print the slow check the writer task measured, in the [fs-slow] format of fsSlowNote().
static void fsHealthPrintNote()
{
  const uint32_t ms = s_fsHealthNote.exchange(0);
  if (ms == 0) return;
  DebugTf(PSTR("[fs-slow] mount-check %lu ms%s\r\n"), (unsigned long)ms, fsWriterRunning() ? " (writer)" : "");
}

static void fsHealthRequest(std::atomic<bool>& request)
{
  request = true;
  if (!fsWriterRunning()) fsHealthService();   // no writer task: run it here, as before
}
// --- fsHealth end

void loopLittleFSStatus() {
  DECLARE_TIMER_SEC(fsMountCheck, 60, SKIP_MISSED_TICKS);
  DECLARE_TIMER_SEC(fsFileFlags, 10, SKIP_MISSED_TICKS);   // TASK-1899: a new or removed file shows within 10 s
  static bool fsFileFlagsRead = false;                      // the first loop pass reads them at once
  fsHealthPrintNote();   // TASK-1995: a slow check the writer task measured
  uint32_t t0 = millis();
  if (!fsFileFlagsRead || DUE(fsFileFlags)) {   // two cheap lookups: no own pass, the mount check keeps its rhythm
    fsFileFlagsRead = true;
    refreshLittleFSFileFlags();
    settingsFileUnread();   // TASK-4019: a filesystem that mounted late; one flag test on every other unit
    fsSlowNote(PSTR("file-flags"), t0);
  }
  t0 = millis();
  loopDallasLabels();   // TASK-1912: write a changed labels copy (cheap when nothing changed)
  fsSlowNote(PSTR("dallas-labels"), t0);
  t0 = millis();
  loopSatMarkers();     // TASK-1911: and a changed markers copy
  fsSlowNote(PSTR("sat-markers"), t0);
  // TASK-1995: the check is raised for the fsWriter task only now, after this pass's own LittleFS calls, so the writer
  // does not hold the LittleFS lock while they run in this pass. TASK-2020: also while unmounted (the recovery).
  if (DUE(fsMountCheck)) fsHealthRequest(s_fsMountCheckRequest);
}

// PROGMEM overload for updateLittleFSStatus
bool updateLittleFSStatus(const __FlashStringHelper *probePath)
{
  char pathBuffer[FS_PROBE_PATH_MAX];
  PGM_P p = reinterpret_cast<PGM_P>(probePath);
  strncpy_P(pathBuffer, p, sizeof(pathBuffer) - 1);
  pathBuffer[sizeof(pathBuffer) - 1] = '\0';
  return updateLittleFSStatus(pathBuffer);
}

// TASK-1447 begin (port of 1.x TASK-1247): the doRestart() reason survives the restart in RTC memory, so the
// next boot can write it into reboot_log.txt. Without it every planned restart reads "Software reset (3)".
// RTC_NOINIT_ATTR keeps its content over a software, panic and watchdog reset and is garbage after power-on,
// so the magic word is mandatory. No NVS or LittleFS write: a reboot loop would wear the flash and the
// write would sit in the shutdown path.
#define REBOOT_REASON_MAGIC     0x4F545252UL  // "OTRR"
// The record g_rtcRebootReason is in RtcRecords.h.

void storeRebootReason(const char *reason)
{
  g_rtcRebootReason.magic = REBOOT_REASON_MAGIC;
  strlcpy(g_rtcRebootReason.reason, reason ? reason : "?", sizeof(g_rtcRebootReason.reason));
}

// Copies the stored reason into out and clears the record. Returns false when no valid record is present
// (power-on, or a reset that did not pass through a store). Called once per boot, so a reason is never
// reported twice.
static bool takeRebootReason(char *out, size_t outSize)
{
  const bool valid = (g_rtcRebootReason.magic == REBOOT_REASON_MAGIC);
  if (valid) {
    g_rtcRebootReason.reason[sizeof(g_rtcRebootReason.reason) - 1] = '\0';
    strlcpy(out, g_rtcRebootReason.reason, outSize);
  }
  g_rtcRebootReason.magic = 0;
  return valid;
}

// Taken at the top of setup(), before startWiFi() can restart the board (the config-portal timeout), so each
// record belongs to the restart that wrote it.
static char g_bootRestartReason[48] = {0};
static bool g_bootRestartReasonValid = false;

void captureRebootReason()
{
  // Always take (and so clear) the record; it applies only to a software restart, not to a crash or
  // watchdog reset during doRestart()'s shutdown, nor to a power-on.
  g_bootRestartReason[0] = '\0';
  const bool taken = takeRebootReason(g_bootRestartReason, sizeof(g_bootRestartReason));
  g_bootRestartReasonValid = taken && platformResetWasSoftware();
  if (!g_bootRestartReasonValid) g_bootRestartReason[0] = '\0';   // so the text itself says whether there is a reason (bootRestartReason())
}

// The reason of the restart that started this boot; empty after a power-on, a crash or a watchdog reset. Stays the same until the next boot.
// Remote telemetry sends it (TASK-3901), so only fixed texts may go into doRestart() and requestDeferredReboot(): no name, address or setting.
const char *bootRestartReason() { return g_bootRestartReason; }

// For a restart that can happen before updateRebootLog() has run (the config-portal timeout in startWiFi()).
// If this boot took over a reason it has not logged yet, pass that one on: the restart that started the chain
// is the one worth knowing, and overwriting it would lose it. The intermediate restart itself is not logged,
// because its boot never reaches the log.
void storeRebootReasonUnlessPending(const char *reason)
{
  storeRebootReason(g_bootRestartReasonValid ? g_bootRestartReason : reason);
  g_bootRestartReasonValid = false;   // handed on: the next boot reports it, this boot must not
}
// TASK-1447 end

// A wall-clock time the reboot log may print: 2020-01-01 .. 2100-01-01 UTC (TASK-1452). Before NTP the clock
// counts seconds since boot, far below this range.
static bool rebootLogClockValid(int64_t now)
{
  return now >= 1577836800LL && now < 4102444800LL;
}

static bool isRebootLogSummaryLine(const char* line)
{
  return (line != nullptr && strstr(line, " - reboot cause: ") != nullptr);
}

static bool isRebootLogDetailLine(const char* line)
{
  return (line != nullptr &&
          (strncmp_P(line, PSTR("ESP register contents:"), 22) == 0 ||
           strncmp_P(line, PSTR("External Reason:"), 16) == 0 ||
           strncmp_P(line, PSTR("Core dump:"), 10) == 0));   // ESP32 panic/watchdog (TASK-1479)
}

static void trimRebootLogLine(char* line)
{
  if (line == nullptr) return;

  size_t len = strlen(line);
  while (len > 0 && (line[len - 1] == '\r' || line[len - 1] == '\n')) {
    line[--len] = '\0';
  }
}

bool readLatestCrashLog(char* summary, size_t summarySize, char* details, size_t detailsSize)
{
  static const char rebootLogFile[] = "/reboot_log.txt";
  char pendingSummary[160] = {0};
  char line[REBOOT_LOG_LINE_MAX] = {0};   // a 16-frame core-dump line (TASK-1538)

  if (summary == nullptr || summarySize == 0 || details == nullptr || detailsSize == 0) {
    return false;
  }

  summary[0] = '\0';
  details[0] = '\0';

  // Use the existing LittleFSmounted flag rather than calling LittleFS.begin() again.
  // Calling begin() during or after OTA (when LittleFS.end() was invoked) is unsafe (K3).
  if (!LittleFSmounted) {
    return false;
  }

  File fh = LittleFS.open(rebootLogFile, "r");
  if (!fh) {
    return false;
  }

  while (fh.available()) {
    size_t n = fh.readBytesUntil('\n', line, sizeof(line) - 1);
    line[n] = '\0';
    trimRebootLogLine(line);

    if (line[0] == '\0') {
      continue;
    }

    if (isRebootLogSummaryLine(line)) {
      strlcpy(pendingSummary, line, sizeof(pendingSummary));
      continue;
    }

    if (pendingSummary[0] != '\0' && isRebootLogDetailLine(line)) {
      strlcpy(summary, pendingSummary, summarySize);
      strlcpy(details, line, detailsSize);
      fh.close();
      return true;
    }

    pendingSummary[0] = '\0';
  }

  fh.close();
  return false;
}

// TASK-3168: the latest crash-log pair in RAM. GET /api/v2/device/crashlog runs on the async_tcp task; a flash read there
// (readLatestCrashLog opens /reboot_log.txt) is a cross-core flash operation, and one of them stalled the loop task into a task
// watchdog (gruijter, beta.474, 28 Nov 2026: async_tcp inside spi_flash_disable_interrupts_caches_and_other_cpu, TASK-1865/1899 family).
// The loop task reads the file (crashLogCacheRefresh) at boot, after updateRebootLog(), and again when the file was changed through the
// file manager (crashLogCacheFileChanged -> crashLogCacheLoop); the REST handler only copies the RAM pair (crashLogCacheGet).
// Seqlock: the generation is odd while the loop task writes; a reader that sees it change retries and, when a refresh is still running
// after three tries, reports "none" instead of waiting (the handler never blocks on a flash read). Static RAM: 160 + REBOOT_LOG_LINE_MAX B.
static char              s_crashSummary[160];
static char              s_crashDetails[REBOOT_LOG_LINE_MAX];
static volatile uint32_t s_crashGen   = 0;       // odd: the loop task is writing the pair
static volatile bool     s_crashHas   = false;
static volatile bool     s_crashDirty = false;   // the file changed behind the cache: refresh on the loop task

// Loop task only (it reads flash): replace the cached pair with the newest crash entry of /reboot_log.txt.
void crashLogCacheRefresh()
{
  __atomic_fetch_add(&s_crashGen, 1, __ATOMIC_SEQ_CST);           // odd
  const bool has = readLatestCrashLog(s_crashSummary, sizeof(s_crashSummary), s_crashDetails, sizeof(s_crashDetails));
  s_crashHas = has;
  __atomic_fetch_add(&s_crashGen, 1, __ATOMIC_SEQ_CST);           // even
}

// Any task, no flash access: copy the cached pair. false = no crash entry (or a refresh is running right now).
bool crashLogCacheGet(char* summary, size_t summarySize, char* details, size_t detailsSize)
{
  if (summary == nullptr || summarySize == 0 || details == nullptr || detailsSize == 0) return false;
  for (uint8_t attempt = 0; attempt < 3; attempt++) {
    const uint32_t g1 = __atomic_load_n(&s_crashGen, __ATOMIC_SEQ_CST);
    if (g1 & 1u) continue;
    const bool has = s_crashHas;
    if (has) {
      strlcpy(summary, s_crashSummary, summarySize);
      strlcpy(details, s_crashDetails, detailsSize);
    } else {
      summary[0] = '\0';
      details[0] = '\0';
    }
    if (__atomic_load_n(&s_crashGen, __ATOMIC_SEQ_CST) == g1) return has;
  }
  summary[0] = '\0';
  details[0] = '\0';
  return false;
}

// Any task (the file manager runs on async_tcp): the reboot log was deleted or replaced; the loop task refreshes the cache.
void crashLogCacheFileChanged(const char* path)
{
  if (path == nullptr) return;
  while (*path == '/') path++;
  if (strcmp_P(path, PSTR("reboot_log.txt")) != 0) return;   // the literal stays in flash
  s_crashDirty = true;
}

// Loop task, once per pass: take a pending file change over.
void crashLogCacheLoop()
{
  if (!s_crashDirty) return;
  s_crashDirty = false;
  crashLogCacheRefresh();
}

// Copy up to maxLines older reboot-log lines from infh to outfh, each ending in "\r\n".
// A line ends at '\r' or '\n' ("\r\n" counts once), so a file written by older firmware,
// which dropped the '\n' of every copied line and left them joined by '\r' (TASK-1479),
// gets its line breaks back on the next write. Lines of 3 chars or less are skipped.
static void copyOlderRebootLogLines(File &infh, File &outfh, int maxLines)
{
  int copied = 0;
  while (infh.available() && copied < maxLines) {
    char line[REBOOT_LOG_LINE_MAX] = {0};   // keeps a 16-frame core-dump line whole (TASK-1538); no heap (ADR-004)
    int n = 0;
    while (infh.available() && n < (int)sizeof(line) - 1) {
      int c = infh.read();
      if (c == '\r' || c == '\n') {
        if (c == '\r' && infh.peek() == '\n') infh.read();
        break;
      }
      line[n++] = (char)c;
    }
    line[n] = '\0';
    if (n > 3) {
      outfh.print(line);
      outfh.print(F("\r\n"));
    }
    copied++;
  }
}

bool updateRebootLog(String text)
{
  #define REBOOTLOG_FILE "/reboot_log.txt"
  #define TEMPLOG_FILE "/reboot_log.t.txt"
  #define LOG_LINES REBOOT_LOG_LINES   // TASK-1931: one source with the keep-list cap (OTGW-firmware.h)
  #define LOG_LINE_LENGTH 160   // TASK-1904: the raw reset code added 16; worst case 157 incl. CRLF (host E4)

  char log_line[LOG_LINE_LENGTH] = {0};
  char log_line_regs[REBOOT_LOG_LINE_MAX] = {0};  // "Core dump: ..." with all 16 backtrace frames (TASK-1538)
  char log_line_excpt[64]  = {0}; // "- Access to invalid address (29)" = 32 chars max
  uint32_t errorCode = -1;

  //waitforNTPsync();
  loopNTP(); // make sure time is up to date (improved error logging)

  errorCode = platformResetCode();
  DebugTf(PSTR("reset reason: %x\r\n"), errorCode);

  platformResetRegisterDump(log_line_regs, sizeof(log_line_regs));
  if (log_line_regs[0] != '\0') Debugf(log_line_regs);

  // TASK-1904: the 0x26 flag is read in setup() before this (readExtWatchdogResetFlag()). The old gate here,
  // platformIsExternalReset(), is never true on the ESP32-S3 (its reset mapping has no ESP_RST_EXT), so the
  // external watchdog never reached the log. Its own line, so a core dump line before it stays whole.
  char log_line_extwd[64] = {0};
  if (g_extWdResetAtBoot) {
    strlcpy_P(log_line_extwd, PSTR("External watchdog 0x26 reset the ESP (status bit 0)\r\n"), sizeof(log_line_extwd));
    Debugf(log_line_extwd);
  }

  platformResetExceptionInfo(log_line_excpt, sizeof(log_line_excpt));
  if (log_line_excpt[0] != '\0') {
    Debugf(PSTR("Fatal exception: %s\r\n"), log_line_excpt);
  }

  // TASK-1447: the reason doRestart() stored. log_line_excpt is empty after a software reset on ESP32.
  if (g_bootRestartReasonValid && platformResetWasSoftware()) {
    snprintf_P(log_line_excpt, sizeof(log_line_excpt), PSTR("- %s"), g_bootRestartReason);
    DebugTf(PSTR("restart reason: %s\r\n"), g_bootRestartReason);
  }
  g_bootRestartReasonValid = false;   // logged (or not applicable): never pass it on again

  // Before NTP has synced, time() holds seconds since boot, which printed as a 1970 or 2106 date (TASK-1452,
  // port of 1.x TASK-1253). Say so instead. The reader still finds " - reboot cause: " in the line.
  const int64_t now = (int64_t)time(nullptr);
  if (rebootLogClockValid(now)) {
    TimeZone myTz =  timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
    ZonedDateTime myTime = ZonedDateTime::forUnixSeconds64(now, myTz);
    snprintf_P(log_line, LOG_LINE_LENGTH, PSTR("%d-%02d-%02d %02d:%02d:%02d - reboot cause: %s (%x) [rst %s] %s\r\n"), myTime.year(),  myTime.month(), myTime.day(), myTime.hour(), myTime.minute(), myTime.second(), CSTR(text), errorCode, lastResetRaw, log_line_excpt);
  } else {
    DebugTf(PSTR("reboot log: clock not set (time=%lld)\r\n"), (long long)now);
    snprintf_P(log_line, LOG_LINE_LENGTH, PSTR("time not set - reboot cause: %s (%x) [rst %s] %s\r\n"), CSTR(text), errorCode, lastResetRaw, log_line_excpt);
  }
  // A cut-off line lost its CRLF and ran into the next one in the file; end it properly (TASK-1904).
  const size_t lineLen = strlen(log_line);
  if (lineLen > 0 && log_line[lineLen - 1] != '\n') {
    log_line[LOG_LINE_LENGTH - 3] = '\r';
    log_line[LOG_LINE_LENGTH - 2] = '\n';
    log_line[LOG_LINE_LENGTH - 1] = '\0';
  }

  if (!state.flash.bFsImageWriting && LittleFS.begin()) {   // TASK-1909: never mount over an image being written
    //start with opening the file
    File outfh = LittleFS.open(TEMPLOG_FILE, "w");

    if (outfh) {
      //write to _reboot to file
      outfh.print(log_line);

      if (strlen(log_line_regs)>2) {
        outfh.print(log_line_regs);
      }
      if (log_line_extwd[0] != '\0') outfh.print(log_line_extwd);   // TASK-1904

      File infh = LittleFS.open(REBOOTLOG_FILE, "r");
      
      if (infh) {
        copyOlderRebootLogLines(infh, outfh, LOG_LINES - 1);
        infh.close();
      }
      outfh.close();

      // TASK-1913: rename replaces the old log in one commit; a remove first left no log at all
      // until the rename. A failed rename keeps the old log.
      if (!LittleFS.rename(TEMPLOG_FILE, REBOOTLOG_FILE)) {
        if (LittleFS.exists(TEMPLOG_FILE)) LittleFS.remove(TEMPLOG_FILE);
        return false;
      }

      return true; // succesfully logged
    }
  }
  
  return false; // logging unsuccesfull
}


// ---------------------------------------------------------------------------
// Reboot-process instrumentation helpers (TASK-396).
// ---------------------------------------------------------------------------
// Three concerns, one block:
//   1. Heap watermark — smallest freeHeap seen since boot, for slow-leak detection.
//   2. Deferred-reboot mechanism — move the actual reboot out of HTTP callback
//      context so the response can flush before service cleanup begins.
//   3. Flash-config sanity check — warn if hardware does not match the 4M2M DIO
//      build assumption (PUYA chips, NodeMCU/Wemos variants, flash-mode mismatch).
//
// All log output uses the "[reboot]" or "[flash]" prefix so the lifecycle is
// greppable across the telnet log. After debugTelnet.stop() runs inside
// prepareForReboot(), subsequent Debug* calls silently drop — we flush before
// that point so the last-seen state is always visible to an external logger.

// Deferred reboot pending-flag. Set by requestDeferredReboot() (typically
// from an HTTP or timer callback), observed by the main loop which fires
// performDeferredReboot() on the next tick when !isFlashing().
static volatile bool g_rebootPending = false;
static const char  *g_rebootReason   = "deferred reboot";
static uint32_t     g_rebootRequestMs = 0;

// Sample current free heap to update the min-free watermark. Thin wrapper
// over platformUpdateMinFreeHeap() so call-sites keep a semantically named
// entry point (call is in the hot loop path next to the deferred-reboot
// gate; the reader sees "watermark tick" rather than a generic platform call).
void rebootHeapWatermarkTick() {
  platformUpdateMinFreeHeap();
}

// Legacy name kept for back-compat with code that was written against the
// ESP8266-only dev implementation. Delegates to platformMinFreeHeap()
// which gives a native minimum-free-heap reading on ESP32 and a user-space
// watermark on ESP8266.
uint32_t getMinFreeHeap() {
  return platformMinFreeHeap();
}

#if defined(_VERSION_PRERELEASE)
// TASK-3119 follow-up (tcpRingDiag.h): one lwIP / heap sample per second into a RAM ring, printed to telnet on request (key 'T') by the
// loop task, so a stall after a memory emergency can be read once telnet answers again. Prerelease builds only, 1928 B of RAM.
static TcpRing g_tcpRing;
static volatile bool s_tcpRingDumpReq = false;
void tcpRingRequestDump() { s_tcpRingDumpReq = true; }
void tcpRingTick() {
  const PlatformTcpHoldSnapshot t = platformTcpHoldSnapshot(80);   // one walk of the pcb lists under the core lock per second
  tcpRingPush(g_tcpRing, state.uptime.iSeconds, platformFreeHeap(), platformMaxFreeBlock(), t.active, t.timeWait, t.txPcbs);
  if (!s_tcpRingDumpReq) return;
  s_tcpRingDumpReq = false;
  DebugTf(PSTR("tcpring: %u samples, min free %u B, armed %d (sec=free/maxblk/active/timewait/tx80, 4 per line, oldest first)\r\n"),
          (unsigned)g_tcpRing.count, (unsigned)(g_tcpRing.count ? tcpRingMinFree(g_tcpRing) : 0), (int)tcpRingArmed(g_tcpRing));
  uint32_t sec = tcpRingFirstSec(g_tcpRing);
  for (uint16_t i = 0; i < g_tcpRing.count; i += 4) {
    char line[160];
    int n = 0;
    for (uint16_t k = i; k < i + 4 && k < g_tcpRing.count; k++) {
      const TcpRingSample& x = tcpRingAt(g_tcpRing, k);
      if (k > 0) sec += x.dtSec;
      n += snprintf_P(line + n, sizeof(line) - n, PSTR("%lu=%u/%u/%u/%u/%u  "), (unsigned long)sec, (unsigned)x.freeQ * 16u,
                      (unsigned)x.maxBlockQ * 16u, (unsigned)x.active, (unsigned)x.timeWait, (unsigned)x.tx80);
      if (n >= (int)sizeof(line) - 1) break;
    }
    DebugTf(PSTR("tcpring %s\r\n"), line);
  }
}

// TASK-3329 (heapMapDiag.h): the internal heap block map, printed once per telnet key 'M' by the loop task. The map is allocated
// on the key press (PSRAM when present, internal otherwise) and freed after the print, so it costs no static RAM; heapMapDump()
// says so when the allocation fails. heap_caps_walk() holds the heap lock, so the callback only fills the map.
static volatile bool s_heapMapReq = false;
void heapMapRequestDump() { s_heapMapReq = true; }
static bool heapMapWalker(walker_heap_into_t h, walker_block_info_t b, void* ud) {
  heapMapBlock(*(HeapMap*)ud, (uint32_t)h.start, (uint32_t)h.end, (uint32_t)(uintptr_t)b.ptr, (uint32_t)b.size, b.used);
  return true;
}
static void* heapMapAlloc(size_t n, const char** where) {
  if (platformHasPsram()) {
    void* p = heap_caps_malloc(n, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (p != nullptr) { *where = "psram"; return p; }
  }
  *where = "internal";
  return heap_caps_malloc(n, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
}
static void heapMapRelease(void* p) { heap_caps_free(p); }
static void heapMapWalkInternal(HeapMap& m) { heap_caps_walk(MALLOC_CAP_INTERNAL, heapMapWalker, &m); }
static void heapMapEmit(const char* line) { DebugTf(PSTR("%s\r\n"), line); }
void heapMapTick() {
  if (!s_heapMapReq) return;
  s_heapMapReq = false;
  // ADR-373: the bench asks for this after a run in which the BLE memory was used as heap. IDF prints the address of a damaged block on the
  // serial port; telnet gets the verdict.
  DebugTf(PSTR("heap integrity: %S\r\n"), heap_caps_check_integrity(MALLOC_CAP_INTERNAL, true) ? PSTR("ok") : PSTR("DAMAGED"));
  const uint32_t free0 = platformFreeHeap(), block0 = platformMaxFreeBlock();
  heapMapDump(heapMapAlloc, heapMapRelease, heapMapWalkInternal, heapMapEmit);
  const uint32_t free1 = platformFreeHeap(), block1 = platformMaxFreeBlock();   // after the free and the last print: the dump's own effect
  DebugTf(PSTR("heapmap self effect: free %lu -> %lu B, largest block %lu -> %lu B (allocation, walk and prints included)\r\n"),
          (unsigned long)free0, (unsigned long)free1, (unsigned long)block0, (unsigned long)block1);
}
#endif

// TASK-934 soak instrumentation. Sampled once per second from doTaskEvery1s().
// platformMaxFreeBlock() is ESP.getMaxAllocHeap() on ESP32 (cheap, no umm free-list
// walk), so 1 Hz sampling is negligible. Pure observation: does NOT gate or alter
// behaviour. Captures the worst-case (smallest) contiguous block the hourly MQTT
// snapshot of max_block cannot see, plus a coarse histogram straddling the gating
// thresholds (1536 promote / 8192 emergency).
void sampleHeapWatermark() {
  uint32_t mb = platformMaxFreeBlock();
  if (mb < state.heapdiag.iMinMaxBlock) state.heapdiag.iMinMaxBlock = mb;
  uint8_t b;
  if      (mb <  2048) b = 0;
  else if (mb <  4096) b = 1;
  else if (mb <  8192) b = 2;
  else if (mb < 16384) b = 3;
  else                 b = 4;
  state.heapdiag.aMaxBlockBucket[b]++;
  // TASK-1017: lwIP active TCP PCB count, loop-task-only (see platformTcpActivePcbCount).
  state.heapdiag.iTcpActivePcbs = platformTcpActivePcbCount();
#if defined(_VERSION_PRERELEASE)
  tcpRingTick();   // TASK-3119 follow-up: the 1 Hz lwIP / heap ring
#endif
#if defined(_VERSION_PRERELEASE)
  heapMapTick();   // TASK-3329: the heap block map, only when the telnet key M asked for it
#endif
}

// TASK-1673: called every loop() iteration. Reading free heap is cheap; the TCP walk (core
// lock) runs only when a new minimum is seen, which settles after the first loads.
void sampleHeapDip() {
  const uint16_t q = mqttQueueNow();
  if (q > state.heapdiag.iMqttQueueHwm) state.heapdiag.iMqttQueueHwm = q;
  const uint32_t fh = platformFreeHeap();
  if (fh >= state.heapdiag.iDipFreeHeap) return;
  const PlatformTcpHoldSnapshot t = platformTcpHoldSnapshot(80);
  state.heapdiag.iDipFreeHeap     = fh;
  state.heapdiag.iDipMaxBlock     = platformMaxFreeBlock();
  state.heapdiag.iDipTxBytes      = t.txBytes;
  state.heapdiag.iDipTxPcbs       = t.txPcbs;
  state.heapdiag.iDipActivePcbs   = t.active;
  state.heapdiag.iDipTimeWaitPcbs = t.timeWait;
  state.heapdiag.iDipFiles        = webFileInFlightNow();
  state.heapdiag.iDipRest         = restInFlightNow();
  state.heapdiag.iDipWs           = (uint8_t)webSocketClientCount();
  state.heapdiag.iDipMqttQueue    = q;
  state.heapdiag.iDipMqttTxBytes  = platformTcpTxBytesToRemotePort(settings.mqtt.iBrokerPort);
}

// Zero the soak window: watermark, histogram, and the cumulative pressure counters,
// then re-seed the watermark so a publish/dump immediately after reset never shows
// the 0xFFFFFFFF sentinel. Intended to be used from a HEALTHY heap at the start of a
// soak: the tier-entry counters (iEntered*) are gated by getHeapHealth()'s internal
// lastLevel, which this deliberately does not touch (ADR-089 forbids changing
// getHeapHealth's parsed body), so if reset while already in a stricter tier they
// only resume counting once the heap returns to HEALTHY and re-enters that tier.
// Note: min_free_heap is the native ESP32 allocator watermark (ESP.getMinFreeHeap)
// and CANNOT be reset from user space — it stays since-boot.
void resetHeapWatermark() {
  state.heapdiag.iMqttQueueHwm = 0;
  state.heapdiag.iMinMaxBlock = 0xFFFFFFFF;
  for (uint8_t i = 0; i < 5; i++) state.heapdiag.aMaxBlockBucket[i] = 0;
  state.heapdiag.iWsDropsTotal             = 0;
  state.heapdiag.iMqttDropsTotal           = 0;
  state.heapdiag.iEnteredLowCount          = 0;
  state.heapdiag.iEnteredWarningCount      = 0;
  state.heapdiag.iEnteredCriticalCount     = 0;
  state.heapdiag.iEnteredFromWatermark     = 0;   // the since-boot watermark is not reset, so its tiers do not count again
  state.heapdiag.iDripActiveBurstSkipCount = 0;
  state.heapdiag.iDripCooldownSkipCount    = 0;
  state.heapdiag.iDripSlowModeCount        = 0;
  state.heapdiag.iMaxLoopGapMs             = 0;
  // TASK-1017 load-test instrumentation:
  state.heapdiag.iRestInflightHwm          = 0;
  state.heapdiag.iWebfileInflightHwm       = 0;
  state.heapdiag.iWebfileQueued            = 0;
  state.heapdiag.iWebfileAdmitted          = 0;
  state.heapdiag.iWebfileCancelled         = 0;
  state.heapdiag.iWebfileTimeout           = 0;
  state.heapdiag.iWebfileMaxWaitMs         = 0;
  state.heapdiag.iWebfilePendingHwm        = state.heapdiag.iWebfilePending;
  state.heapdiag.iRest503Count             = 0;
  state.heapdiag.iRestLowHeapCount         = 0;
  state.heapdiag.iRestLowHeapMinBlock      = 0xFFFF;
  state.heapdiag.iRestLowHeapLastBlock     = 0;
  state.heapdiag.iWebCutCount              = 0;   // TASK-3710
  state.heapdiag.iWebCutLastDramBlock      = 0;
  state.heapdiag.iWebCutLastFree           = 0;
  state.heapdiag.iWebfile503Count          = 0;
  state.heapdiag.iWebConn503Count          = 0;
  state.heapdiag.iWebAckAbortCount         = 0;
  state.heapdiag.iTcpActivePcbs            = 0;
  state.heapdiag.iDipFreeHeap              = 0xFFFFFFFF;   // TASK-1673
  state.heapdiag.iAckLowMin                = 0xFFFFFFFF;   // TASK-1679
  state.heapdiag.iAckLowHits               = 0;
  sampleHeapWatermark();   // re-seed iMinMaxBlock + first histogram tick (no 0xFFFFFFFF window) + tcp pcb count
}

bool isRebootPending() {
  return g_rebootPending;
}

void requestDeferredReboot(const char *reason) {
  if (g_rebootPending) {
    DebugTf(PSTR("[reboot] request IGNORED (already pending): was=\"%s\" new=\"%s\"\r\n"),
            g_rebootReason ? g_rebootReason : "?",
            reason ? reason : "?");
    return;
  }
  g_rebootReason = reason ? reason : "deferred reboot";
  g_rebootRequestMs = millis();
  DebugTf(PSTR("[reboot] deferred request: \"%s\" heap=%u minHeap=%u maxBlk=%u frag=%u flashing=%d\r\n"),
          g_rebootReason,
          (unsigned)platformFreeHeap(),
          (unsigned)platformMinFreeHeap(),
          (unsigned)platformMaxFreeBlock(),
          (unsigned)platformHeapFragmentation(),
          (int)state.flash.bESPactive);
  g_rebootPending = true;
}

void performDeferredReboot() {
  uint32_t deferredMs = millis() - g_rebootRequestMs;
  DebugTf(PSTR("[reboot] performing deferred reboot after %lums defer: \"%s\"\r\n"),
          (unsigned long)deferredMs, g_rebootReason);
  logBootSignature("[reboot] pre-doRestart");
  DebugFlush();
  doRestart(g_rebootReason);
  // doRestart() never returns. Guard against compiler "unreachable" on hosts
  // without [[noreturn]] inference through the call boundary.
  while (true) { delay(1000); }
}

// Warn at boot if the flash chip's real-size or mode doesn't match the 4M2M
// DIO build assumption. Fires at most three WARN lines; silent on matching
// hardware. Strictly informational — the firmware continues to run regardless.
// Catches: wrong partition config (4M1M image on 4M2M board or vice versa),
// PUYA chip with misdetected size, non-DIO flash mode (QIO/QOUT can change
// behaviour around OTA writes on some boards).
// Uses the platform abstraction so the same code compiles on ESP8266 and
// ESP32. On ESP32 platformFlashChipMode() returns 4 (unknown) — the DIO
// check is skipped in that case since the concept is ESP8266-specific.
void maybeWarnFlashMismatch() {
  const uint32_t real   = platformFlashChipRealSize();
  const uint32_t mapped = platformFlashChipSize();
  const uint8_t  mode   = platformFlashChipMode();  // FM_QIO=0 FM_QOUT=1 FM_DIO=2 FM_DOUT=3 FM_UNKNOWN=255; ESP32 stub returns 4
  if (real != mapped) {
    DebugTf(PSTR("[flash] WARN: real size %u != mapped size %u — wrong board config (expected 4M2M)\r\n"),
            (unsigned)real, (unsigned)mapped);
  }
  if (real < 4UL * 1024UL * 1024UL) {
    DebugTf(PSTR("[flash] WARN: real size %u < 4 MB — this build requires 4M2M (4 MB flash, 2 MB FS)\r\n"),
            (unsigned)real);
  }
  // Mode 4 (platform "unknown" on ESP32) skips the DIO/QIO check — that
  // distinction only matters on ESP8266 boards.
  if (mode != 4 && mode != 2 /* FM_DIO */ && mode != 0 /* FM_QIO */) {
    DebugTf(PSTR("[flash] WARN: flash mode %u (expected DIO=2 or QIO=0) — OTA writes may misbehave\r\n"),
            (unsigned)mode);
  }
}

// Explicit service cleanup required before ESP.restart() on Arduino Core 3.1.0+.
// PR esp8266/Arduino#8598 removed the implicit WiFiClient/WiFiUDP::stopAll() that
// used to run as part of the Update path. Without manual cleanup, TCP sockets
// linger in lwIP and the WiFi SDK state persists through the soft reset. The
// next boot ends up in a half-state: WiFi is still associated (leftover from
// before the restart) but telnet/HTTP/MQTT fail to bind their ports.
// Reported 2026-04-22 by andrebrait (Discord #beta-testing): force WiFi
// disconnect via AP -> services initialise -> alive. Root cause: Arduino
// Core 3.1.0 breaking change, not an OTGW-firmware regression.
static void prepareForReboot() {
  // Focus on TCP-based services — those are the ones whose lingering lwIP
  // state in Core 3.1.0+ blocks clean reboot. mDNS and LLMNR are UDP
  // responders whose stale state is harmless across a reset, so we do not
  // touch them (also avoids API compatibility issues across Core versions
  // where ESP8266mDNS::end() and LLMNRResponder::end() are not uniformly
  // exposed).
  const uint32_t tStart = millis();
  DebugTf(PSTR("[reboot] prepareForReboot begin, heap=%u maxBlk=%u\r\n"),
          (unsigned)platformFreeHeap(),
          (unsigned)platformMaxFreeBlock());

  // TASK-1746: stop accepting on port 80 first, so no tcp_accept arrives during the teardown and the
  // delay(2000) in doRestart() (09's beta.215 panic in tiT: AsyncTCP tcp_accept during the /ReBoot teardown).
  // AsyncWebServer::end() -> AsyncServer::end() (AsyncTCP 3.4.10) clears the accept callback and closes only
  // the listen pcb; open connections and their queued responses (the /ReBoot redirect page) are untouched.
  uint32_t t = millis();
  server.end();
  DebugTf(PSTR("[reboot]   web listener closed: %lums\r\n"), (unsigned long)(millis() - t));

  t = millis();
  doMqttDisconnect();     // clean disconnect to broker (file-static wrapper, see MQTTstuff.ino)
  DebugTf(PSTR("[reboot]   mqtt disconnect: %lums\r\n"), (unsigned long)(millis() - t));

  t = millis();
  doWebSocketClose();     // close all WebSocket clients (wrapper, see webSocketStuff.ino)
  DebugTf(PSTR("[reboot]   ws close: %lums\r\n"), (unsigned long)(millis() - t));

  // Final log line BEFORE debugTelnet.stop() kills our logging sink. Anything
  // after this is best-effort — still emitted but will not reach telnet.
  DebugTf(PSTR("[reboot]   stopping telnet+otgwstream, total=%lums heap=%u\r\n"),
          (unsigned long)(millis() - tStart),
          (unsigned)platformFreeHeap());
  DebugFlush();

  // debugTelnet.stop();     // port 23 debug telnet
  OTGWstream.stop();      // port 25238 OTGW stream

  // IMPORTANT: do NOT call WiFi.disconnect() here. On ESP8266 Arduino with
  // WiFi.persistent(true) (which networkStuff.ino startWiFi() sets, and is
  // the default), WiFi.disconnect() writes an EMPTY station_config to flash
  // NVRAM — wiping the stored SSID and password. The device then boots into
  // the captive portal with no credentials. Reference:
  // ESP8266WiFiSTA.cpp::disconnect() writes wifi_station_set_config(&conf)
  // with conf.ssid = 0 / conf.password = 0 when _persistent is true.
  // This was observed 2026-04-23 — reboot caused WiFi creds to be lost.
  //
  // We don't actually need WiFi.disconnect() here: ESP.reset() (our final
  // call below) is a bootrom jump that wipes all SDK state anyway, forcing
  // a fresh association on the next boot. Keeping WiFi up through this
  // cleanup phase is in fact necessary so the TCP FINs from the close/stop
  // calls above can reach their peers before the reset fires.
}

// One-line boot/runtime signature with platform, hardware, heap, and reset
// info. All fields are platform-abstracted so the same code works on ESP8266
// and ESP32. Pass a short phase label (e.g. "boot:", "[OTA] pre-begin") so
// the lifecycle is greppable across the telnet log. minHeap = min free heap
// observed since boot (ESP8266 maintains a user-space watermark; ESP32 uses
// the native esp_get_minimum_free_heap_size). exccause = 0 on normal reboot,
// non-zero on crash/WDT (ESP8266 raw exccause; ESP32 mapped reset-reason).
void logBootSignature(const char *phase) {
  char resetReason[48];
  platformResetReason(resetReason, sizeof(resetReason));
  const uint32_t freeHeap = platformFreeHeap();
  const uint32_t maxBlk   = platformMaxFreeBlock();
  DebugTf(PSTR("%s core=%s sdk=%s cpu=%u flashId=0x%08X flashReal=%u flashMap=%u flashSpeed=%u sketch=%u freeSketch=%u md5=%s heap=%u maxBlk=%u frag=%u minHeap=%u exccause=%u reset=[%s]\r\n"),
          phase ? phase : "boot:",
          platformCoreVersion(),
          platformSdkVersion(),
          (unsigned)platformCpuFreqMHz(),
          (unsigned)platformFlashChipId(),
          (unsigned)platformFlashChipRealSize(),
          (unsigned)platformFlashChipSize(),
          (unsigned)platformFlashChipSpeed(),
          (unsigned)platformSketchSize(),
          (unsigned)platformFreeSketchSpace(),
          ESP.getSketchMD5().c_str(),
          (unsigned)freeHeap,
          (unsigned)maxBlk,
          (unsigned)platformHeapFragmentation(),
          (unsigned)platformMinFreeHeap(),
          (unsigned)platformExccause(),
          resetReason);
}

// Central reboot wrapper. Every intentional reboot path in the firmware should
// go through this — direct ESP.restart()/ESP.reset() calls in application code
// are a bug (one documented exception: networkStuff.ino WiFi-portal timeout,
// where services are not yet up and cleanup would be a no-op).
// TASK-396: richly instrumented so every reboot leaves a breadcrumb trail in
// the telnet log. Each phase logs its duration and a heap snapshot, except the
// final "platformRestart() now" line which is emitted AFTER telnet is torn
// down and therefore only reaches a serial logger.
void doRestart(const char* str) {
  const uint32_t tStart = millis();
  DebugTf(PSTR("[reboot] doRestart(\"%s\") begin, heap=%u minHeap=%u maxBlk=%u frag=%u\r\n"),
          str ? str : "(null)",
          (unsigned)platformFreeHeap(),
          (unsigned)platformMinFreeHeap(),
          (unsigned)platformMaxFreeBlock(),
          (unsigned)platformHeapFragmentation());
  storeRebootReason(str);  // TASK-1447: reported in reboot_log.txt after the restart

  // ADR-191: a planned restart means this image ran; confirm it so the
  // bootloader does not roll it back to safeboot at the reset below.
  safebootMarkAppValid();

  uint32_t t = millis();
  flushSettings();        // persist any pending settings before reboot
  flushDallasLabels();    // TASK-1912: and a pending sensor label edit
  flushSatMarkers();      // TASK-1911: and a pending calibration marker edit
  DebugTf(PSTR("[reboot]   flushSettings: %lums\r\n"), (unsigned long)(millis() - t));

  flushDHWWaterMeter();   // TASK-1123: an orderly restart loses no litres of the DHW water total
  // TASK-3872: the periodic save is up to 15 minutes old. Not during a flash, and not when memory is nearly gone: the file on
  // flash is then the safer copy. After the settings and the water total, so it cannot cost those; the wait below has a limit.
  if (!isFlashing() && platformMaxFreeBlock() >= 4096) satPidSaveForRestart();
  if (!fsWriterDrain(2000)) DebugTln(F("[reboot]   fswriter: queue not empty after 2 s"));   // TASK-1989

  prepareForReboot();     // graceful shutdown: MQTT LWT, WS close frames, TCP FINs
  // NOTE: prepareForReboot() called debugTelnet.stop() near its end, so every
  // Debug* call from here on is silently dropped to telnet. Serial debug (if
  // enabled in the build) still captures them. DebugFlush() is defensive.

  delay(2000);            // let TCP FINs + WiFi disassoc propagate (~1-2s RTT budget)
  // platformRestart() on ESP8266 calls ESP.reset() (bootrom jump) to sidestep the
  // Core 3.1.0 WiFi-SDK-state regression; on ESP32 it calls ESP.restart().
  // Both never return, so no safety-tail delay after this line.
  DebugTf(PSTR("[reboot]   calling platformRestart() after %lums total (this line may not reach telnet)\r\n"),
          (unsigned long)(millis() - tStart));
  DebugFlush();
  platformRestart();
}

String upTime() 
{
  char    calcUptime[20];

  snprintf_P(calcUptime, sizeof(calcUptime), PSTR("%d(d)-%02d:%02d(H:m)")
                                          , int((state.uptime.iSeconds / (60 * 60 * 24)) % 365)
                                          , int((state.uptime.iSeconds / (60 * 60)) % 24)
                                          , int((state.uptime.iSeconds / (60)) % 60));

  return calcUptime;

} // upTime()

bool yearChanged(){
  static int16_t lastyear = -1;
  TimeZone myTz =  timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
  ZonedDateTime myTime = ZonedDateTime::forUnixSeconds64(time(nullptr), myTz);
  int16_t thisyear = myTime.year();
  bool _ret = (lastyear != thisyear); //year changed
  if (_ret) {
    //year changed
    lastyear = thisyear;
  }
  return _ret;
}

bool dayChanged(){
  static int8_t lastday = -1;
  TimeZone myTz =  timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
  ZonedDateTime myTime = ZonedDateTime::forUnixSeconds64(time(nullptr), myTz);
  int8_t thisday = myTime.day();
  bool _ret = (lastday != thisday);
  if (_ret) {
    //day changed
    lastday = thisday;
  }
  return _ret;
}

bool minuteChanged(){
  static int8_t lastminute = -1;
  TimeZone myTz =  timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
  ZonedDateTime myTime = ZonedDateTime::forUnixSeconds64(time(nullptr), myTz);
  int8_t thisminute = myTime.minute();
  bool _ret = (lastminute != thisminute);
  if (_ret){
    lastminute = thisminute;
  }
  return _ret;
}

bool hourChanged(){
  static int8_t lasthour = -1;
  TimeZone myTz = timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
  ZonedDateTime myTime = ZonedDateTime::forUnixSeconds64(time(nullptr), myTz);
  int8_t thishour = myTime.hour();
  bool changed = (lasthour != thishour);
  if (changed) {
    lasthour = thishour;
  }
  return changed;
}

// Path to the LittleFS file containing the build git hash (used by checklittlefshash and getFilesystemHash)
#define GITHASH_FILE "/version.hash"

/*
  check if the version githash is in the littlefs as version.hash

*/
bool checklittlefshash(){
  char _githash[16] = {0};  // git short hash is 7 chars; 16 is ample (ADR-004)
  if (!state.flash.bFsImageWriting && LittleFS.begin()) {   // TASK-1909: a telnet connect during an image write must not mount it
    //start with opening the file
    File fh = LittleFS.open(GITHASH_FILE, "r");
    if (fh) {
      //read from file
      if (fh.available()){
        uint8_t n = fh.readBytesUntil('\n', _githash, sizeof(_githash) - 1);
        _githash[n] = '\0';
        // Trim trailing \r (readBytesUntil drops \n but keeps \r on Windows-style lines)
        if (n > 0 && _githash[n-1] == '\r') _githash[n-1] = '\0';
      }
      fh.close();
    }
    bool match = (strcasecmp(_githash, _VERSION_GITHASH)==0);
    if (!match) {
      // TASK-683 port: print the FS vs FW hash pair only on mismatch (happy
      // path is silent). WARNING block + statusMessage update unchanged.
      DebugTf(PSTR("FS githash = [%s] | FW githash = [%s]\r\n"), _githash, _VERSION_GITHASH);
      DebugTf(PSTR("WARNING: Firmware version (%s) does not match filesystem version (%s)\r\n"),
              _VERSION_GITHASH, _githash);
      DebugTln(F("This may cause compatibility issues. Flash matching filesystem version."));
      state.statusMessage = StatusMessage::LittleFSMismatch;
    } else if (state.statusMessage == StatusMessage::LittleFSMismatch) {
      state.statusMessage = StatusMessage::None;
    }
    return match;
  }
  return false;
}

const __FlashStringHelper* getStatusMessageText()
{
  switch (state.statusMessage) {
    case StatusMessage::LittleFSMismatch:
      return F("Flash your littleFS with matching version!");
    case StatusMessage::PSModeActive:
      return F("PS=1 mode; decoded summary updates active.");
    case StatusMessage::None:
    default:
      return F("");
  }
}

/*
  Get filesystem version hash from /version.hash file
  Returns empty string if file not found or error
*/
const char* getFilesystemHash(){
  // Static char cache — avoids permanent heap String (ADR-004)
  static char _githash[16] = {0};

  // Return cached value if available
  if (_githash[0] != '\0') return _githash;

  if (!state.flash.bFsImageWriting && LittleFS.begin()) {   // TASK-1909: never mount over an image being written
    if (LittleFS.exists(GITHASH_FILE)) {
      File fh = LittleFS.open(GITHASH_FILE, "r");
      if (fh) {
        if (fh.available()){
          uint8_t n = fh.readBytesUntil('\n', _githash, sizeof(_githash) - 1);
          _githash[n] = '\0';
          if (n > 0 && _githash[n-1] == '\r') _githash[n-1] = '\0';
        }
        fh.close();
      }
    }
  }
  return _githash;
}


/*
  RSSI signal quality to percentage quad function
  https://www.intuitibits.com/2016/03/23/dbm-to-percent-conversion/#comment-9
  https://gist.github.com/senseisimple/002cdba344de92748695a371cef0176a
*/

int signal_quality_perc_quad(int rssi) {
  const int perfect_rssi = -50;
  const int worst_rssi = -85;
  int nominal_rssi = perfect_rssi - worst_rssi;
  int signal_quality = ceil(100 * nominal_rssi * nominal_rssi - (perfect_rssi - rssi) * (15 * nominal_rssi + 62 * (perfect_rssi - rssi))) / (nominal_rssi * nominal_rssi);
  if (signal_quality > 100) {
      signal_quality = 100;
  } else if (signal_quality < 1) {
      signal_quality = 0;
  }
  return signal_quality;
}



/*
  dBm to Quality statement TL:DR 
  --> https://support.randomsolutions.nl/827069-Best-dBm-Values-for-Wifi
  --> https://www.metageek.com/training/resources/wifi-signal-strength-basics/
  TL;DR strings on quality is based on this
*/
String dBmtoQuality(int dBm)
{
  String _ret="Amazing";
  if (dBm<=-67) { _ret = "Very good";}
  if (dBm<=-70) { _ret = "Okay";}
  if (dBm<=-80) { _ret = "Not good enough";}
  if (dBm<=-90) { _ret = "Unusable";}
  //if (dBm<=-30) { _ret = "Amazing";}

  return (_ret);
}//dBmtoQuality

//===========================================================================================
// Heap Monitoring and Backpressure Management
//===========================================================================================

// Heap thresholds for different severity levels (ADR-030's original ladder).
//
// ADR-167 retired ADR-089's re-baselined ESP8266 thresholds (1536/3072/5120)
// on this ESP32-S3-only branch: those numbers were tuned on the Crashevans
// ESP8266 field log (TASK-344) against a ~40KB heap, and are meaningless
// against the S3's DRAM. Two soak runs (TASK-956: a synthetic-extreme 6.7h
// run and a representative 10h run) recorded zero LOW/WARNING/CRITICAL
// entries and zero WS/MQTT drops, so the re-baselined ladder never engaged.
// What remains is ADR-030's original ladder, kept for one reason only: the
// emergency-recovery trigger in doBackgroundTasks() and the tier-entry
// telemetry. It is no longer a throttling gate.
#define HEAP_CRITICAL_THRESHOLD   3072   // Critical: emergency recovery + block non-essential traffic
#define HEAP_WARNING_THRESHOLD    5120   // Warning: observability tier only (no throttling)
#define HEAP_LOW_THRESHOLD        8192   // Low: observability tier only (no throttling)

// Drop accounting for the CRITICAL-only gates (ADR-167)
static uint32_t lastWebSocketWarningMs = 0;
static uint32_t lastMQTTWarningMs = 0;
static uint32_t webSocketDropCount = 0;
static uint32_t mqttDropCount = 0;

// Diagnostic logging intervals (milliseconds)
#define WARNING_LOG_INTERVAL_MS        10000  // Log warnings every 10 seconds
#define EMERGENCY_RECOVERY_INTERVAL_MS 30000  // Attempt recovery max once per 30 seconds

// HeapHealthLevel enum defined in OTGW-firmware.h

//===========================================================================================
// Check current heap health level.
//
// Single signal: platformFreeHeap() against ADR-030's ladder. ADR-167 removed
// the fragmentation-aware promotion ADR-089 added here (it consulted
// platformMaxFreeBlock() to promote LOW -> WARNING early, so an ESP8266
// umm_malloc allocation would back off before failing). ESP32-S3 does not
// share umm_malloc's no-compaction failure mode, and across two TASK-956 soak
// runs the promotion path never fired, so it was pure cost on this branch.
//
// The tier-entry counters stay. They are no longer a gate input: they are
// telemetry, published on otgw-firmware/stats/enter_{low,warning,critical},
// exposed as three HA diagnostic sensors, in state.heap.entered_* over REST
// and on the telnet heap page. Keeping them satisfies ADR-167's own
// observability mitigation and avoids breaking those published contracts.
//===========================================================================================
// --- heapWatermarkTiers begin
// TASK-1386 (maintainer decision 2026-10-31): the sampled tier entries below miss a short dip between two
// getHeapHealth() calls (bench: min free 2240 B with entered_critical 0). The allocator low-water mark sees every
// dip, so a tier threshold it crossed that was never counted counts one entry, once per tier per boot (the
// watermark never rises). Bit 0/1/2 = LOW/WARNING/CRITICAL already counted, by sampling or by the watermark.
// Pure: every input is an argument, tests/test_heap_tier_watermark.py compiles it as it is.
static uint8_t heapWatermarkTiers(uint32_t minFree, uint8_t seen, uint32_t &low, uint32_t &warn, uint32_t &crit,
                                  uint32_t &fromWatermark)
{
  if (minFree < HEAP_LOW_THRESHOLD      && !(seen & 1)) { seen |= 1; low++;  fromWatermark++; }
  if (minFree < HEAP_WARNING_THRESHOLD  && !(seen & 2)) { seen |= 2; warn++; fromWatermark++; }
  if (minFree < HEAP_CRITICAL_THRESHOLD && !(seen & 4)) { seen |= 4; crit++; fromWatermark++; }
  return seen;
}
// --- heapWatermarkTiers end

HeapHealthLevel getHeapHealth() {
  static HeapHealthLevel lastLevel = HEAP_HEALTHY;
  static uint8_t tiersSeen = 0;   // TASK-1386: tiers counted since boot (bit 0 LOW, 1 WARNING, 2 CRITICAL)
  uint32_t freeHeap = platformFreeHeap();

  HeapHealthLevel level;
  if (freeHeap < HEAP_CRITICAL_THRESHOLD) {
    level = HEAP_CRITICAL;
  } else if (freeHeap < HEAP_WARNING_THRESHOLD) {
    level = HEAP_WARNING;
  } else if (freeHeap < HEAP_LOW_THRESHOLD) {
    level = HEAP_LOW;
  } else {
    level = HEAP_HEALTHY;
  }

  // Track tier-entry transitions for cumulative diagnostics (TASK-346).
  // Only count when moving INTO a stricter tier than the previous call;
  // recovery back to HEALTHY is not counted (focus is on pressure events).
  if (level != lastLevel && level > lastLevel) {
    if (level == HEAP_LOW)      { state.heapdiag.iEnteredLowCount++;      tiersSeen |= 1; }
    if (level == HEAP_WARNING)  { state.heapdiag.iEnteredWarningCount++;  tiersSeen |= 2; }
    if (level == HEAP_CRITICAL) { state.heapdiag.iEnteredCriticalCount++; tiersSeen |= 4; }
  }
  lastLevel = level;
  if (tiersSeen != 7) {   // all three counted: the watermark can add nothing more this boot
    tiersSeen = heapWatermarkTiers(platformMinFreeHeap(), tiersSeen, state.heapdiag.iEnteredLowCount,
                                   state.heapdiag.iEnteredWarningCount, state.heapdiag.iEnteredCriticalCount,
                                   state.heapdiag.iEnteredFromWatermark);
  }
  return level;
}

//===========================================================================================
// Return heap fragmentation as a percentage (0 = no fragmentation, 100 = max).
// Delegates to platformHeapFragmentation() which on ESP8266 uses the native
// ESP.getHeapFragmentation() and on ESP32 computes 100 - (maxBlk*100/freeHeap).
// Observability only — not a gate.
//===========================================================================================
uint8_t getHeapFragmentation() {
  return platformHeapFragmentation();
}

//===========================================================================================
// Check if we can send a WebSocket message.
//
// ADR-167 removed ADR-121's per-consumer ladder and the LOW/WARNING throttle
// arms: across two TASK-956 soak runs neither tier was ever entered and
// ws_drops stayed at zero, so the rate limiting was cost without effect on
// ESP32-S3. What remains is the ADR-030 emergency behaviour: refuse to send
// while the heap is CRITICAL, so the live log cannot be the allocation that
// tips an already-starving device over. Callers are unchanged.
//===========================================================================================
bool canSendWebSocket() {
  if (getHeapHealth() != HEAP_CRITICAL) return true;

  webSocketDropCount++;
  state.heapdiag.iWsDropsTotal++;
  // Log periodically (use unsigned arithmetic for rollover safety)
  uint32_t now = millis();
  if ((uint32_t)(now - lastWebSocketWarningMs) > WARNING_LOG_INTERVAL_MS) {
    DebugTf(PSTR("HEAP-CRITICAL: Blocking WebSocket (dropped %u msgs, heap=%u, maxBlock=%u bytes)\r\n"),
            webSocketDropCount, platformFreeHeap(), platformMaxFreeBlock());
    lastWebSocketWarningMs = now;
    webSocketDropCount = 0;   // reset counter after reporting
  }
  return false;
}

//===========================================================================================
// Check if we can publish an MQTT message. Same ADR-167 reasoning as
// canSendWebSocket(): CRITICAL-only, no LOW/WARNING throttling.
//===========================================================================================
bool canPublishMQTT() {
  if (getHeapHealth() != HEAP_CRITICAL) return true;

  mqttDropCount++;
  state.heapdiag.iMqttDropsTotal++;
  // Log periodically (use unsigned arithmetic for rollover safety)
  uint32_t now = millis();
  if ((uint32_t)(now - lastMQTTWarningMs) > WARNING_LOG_INTERVAL_MS) {
    DebugTf(PSTR("HEAP-CRITICAL: Blocking MQTT (dropped %u msgs, heap=%u, maxBlock=%u bytes)\r\n"),
            mqttDropCount, platformFreeHeap(), platformMaxFreeBlock());
    lastMQTTWarningMs = now;
    mqttDropCount = 0;   // reset counter after reporting
  }
  return false;
}

//===========================================================================================
// Get heap statistics for debugging
//===========================================================================================
void logHeapStats() {
  uint32_t freeHeap = platformFreeHeap();
  uint32_t maxBlock = platformMaxFreeBlock();
  HeapHealthLevel level = getHeapHealth();
  
  const char* levelStr = "UNKNOWN";
  switch (level) {
    case HEAP_HEALTHY:  levelStr = "HEALTHY"; break;
    case HEAP_LOW:      levelStr = "LOW"; break;
    case HEAP_WARNING:  levelStr = "WARNING"; break;
    case HEAP_CRITICAL: levelStr = "CRITICAL"; break;
  }
  
  // TASK-2007: fsw_stack_free = the fswriter task's free stack at its low point (bytes, -1 = no task); its 4096 B
  // stack is only resized once field values exist. platformIpcStackHighWater() works for any task name.
  // wh_stack_free = the same for the webhook task, which also runs the weather fetch (8192 B stack, TASK-3690).
  DebugTf(PSTR("Heap: %u bytes free, %u max block, level=%s, WS_drops=%u, MQTT_drops=%u, fsw_stack_free=%ld, wh_stack_free=%ld\r\n"),
          freeHeap, maxBlock, levelStr,
          (uint32_t)state.heapdiag.iWsDropsTotal,
          (uint32_t)state.heapdiag.iMqttDropsTotal,
          (long)platformIpcStackHighWater("fswriter"),
          (long)platformIpcStackHighWater("webhook"));
}

//===========================================================================================
// Emergency heap recovery - called when heap is critically low.
// ADR-107: performs three concrete recovery actions in order:
//   1. Drop all WebSocket clients (browsers reconnect on their own): since ADR-295 their TCP connections are
//      aborted in lwIP, not closed with a WebSocket close frame (TASK-3025).
//   2. Stop+restart OTGWstream port 25238 (OTmonitor users reconnect manually).
//   3. Clear MQTT discovery pending bitmap (JIT path repopulates on next status burst).
// Telnet is intentionally NOT dropped (operators need live diagnostics).
// MQTT is intentionally NOT disconnected (reconnect cost exceeds heap recovered).
// 30-second rate-limit caps disruption frequency.
// Uses platformFreeHeap() so the same source compiles for ESP8266 and ESP32 targets.
//===========================================================================================
void emergencyHeapRecovery() {
  static uint32_t lastRecoveryMs = 0;
  uint32_t now = millis();

  // Only attempt recovery once per interval to avoid thrashing
  // Use unsigned arithmetic to handle millis() rollover correctly
  if ((uint32_t)(now - lastRecoveryMs) < EMERGENCY_RECOVERY_INTERVAL_MS) {
    return;
  }
  lastRecoveryMs = now;

  uint32_t heapBefore = platformFreeHeap();
  uint8_t actions = 0;

  // Action 1: drop all WebSocket clients (~2-4 KB lwIP buffer per client).
  // Wrapper lives in webSocketStuff.ino (same pattern as doWebSocketClose).
  // ADR-295 (TASK-3025): abort the tracked /ws connections, also one stuck outside WS_CONNECTED, which
  // hasWebSocketClients() does not count.
  const uint8_t wsTrackedBefore = webSocketTrackedCount();
  uint8_t wsAborted = 0;
  if (wsTrackedBefore > 0 && (wsAborted = doWebSocketDisconnectAll()) > 0) {
    actions |= 0x01;
    webSocketNoteRecoveryAbort();   // TASK-3123: no /ws handshake for 30 s after a recovery that aborted /ws clients
  }

  // Action 2: drop OTGWstream port 25238 clients by stop+restart of the listener.
  // startPICStream() is idempotent (calls WiFiServer::begin() on the same instance)
  // and allocation-neutral on restart — same pattern used by
  // applyLegacyPort25238Setting() at runtime. If the legacy port is disabled in
  // settings, startPICStream() leaves the listener stopped (correct behaviour).
  OTGWstream.stop();
  startPICStream();
  actions |= 0x02;

  // Action 3: clear MQTT discovery pending bitmap to stop drip allocations
  // during the critical window. JIT path re-arms on next status burst.
  clearMQTTConfigPending();
  actions |= 0x04;

  uint32_t heapAfter = platformFreeHeap();
  // ws_tracked_before / ws_aborted / ws_tracked_after (TASK-3025): the tracked rows are cleared by WS_EVT_DISCONNECT on
  // async_tcp, after the error event (tcp_abort, AsyncClient::_error, _discard_cb, _onDisconnect). This line is written in the
  // same pass as the abort, so ws_tracked_after normally still equals ws_tracked_before here: it is not leak evidence.
  // The leak check (a connection whose error event could not be allocated, new(nothrow) in the AsyncTCP error callback,
  // keeps its row) is /api/v2/device/info ws_clients[] about 5 s after this line.
  DebugTf(PSTR("[heap-recovery] before=%u after=%u delta=%+ld actions=0x%02X ws_tracked_before=%u ws_aborted=%u ws_tracked_after=%u\r\n"),
          (unsigned)heapBefore, (unsigned)heapAfter,
          (long)((int32_t)heapAfter - (int32_t)heapBefore),
          (unsigned)actions, (unsigned)wsTrackedBefore, (unsigned)wsAborted, (unsigned)webSocketTrackedCount());
}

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
