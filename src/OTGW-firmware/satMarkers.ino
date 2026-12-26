/*
***************************************************************************
**  Program  : satMarkers.ino
**  Version  : v2.0.0-beta.1012
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  RAM copy of the heating-curve calibration markers (/sat_markers.json, TASK-586) for
**  /api/v2/sat/markers, written to flash on the loop task (TASK-1911).
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.
***************************************************************************
*/

// --- satMarkers begin
// TASK-1911: the RAM copy of /sat_markers.json (TASK-586 heating-curve calibration markers), the TASK-1912 dallasLabels
// pattern. GET/POST/DELETE /api/v2/sat/markers work on the copy under a mutex (503 when busy, fetchWithRetry retries),
// so no LittleFS call runs on async_tcp. The loop task writes the file when the copy changed (temp file +
// fsCommitTempFile, so a power cut keeps the old file), never while flashing, and doRestart() flushes it. The loop
// flush holds the lock only to copy the next piece to the stack and for the rename; the text goes to flash without it.
// A generation counter keeps the copy dirty when an edit arrives during the write (TASK-3742: no second buffer). FSexplorer
// upload/delete of the file asks the loop task to reload it; the last action wins. The copy is the file's own text,
// "[{...},{...}]", at most SAT_MARKERS_MAX_BYTES: 20 markers of at most ~110 B. It comes from PSRAM when the board has it,
// otherwise from the internal heap (2561 B, allocated once at boot).
static const size_t  SAT_MARKERS_MAX_BYTES = 2560;           // = the FS-OTA keep-list cap of /sat_markers.json
static const int     SAT_MARKERS_MAX       = 20;
static const char    kSatMarkersFile[]     = "/sat_markers.json";
static const char    kSatMarkersTmp[]      = "/sat_markers.tmp";
static char*         s_smBuf      = nullptr;                 // the copy
static const size_t  SM_CHUNK = 128;                         // bytes the loop flush copies to the stack per piece
static uint32_t      s_smGen = 0;                            // counts changes of the copy
static bool          s_smReloadReq = false;                  // FSexplorer changed the file: reload on the loop task
static uint32_t      s_smReloadGen = 0;                      // s_smGen when that request was made
static bool          s_smDirty = false;                      // the copy differs from the file
static uint32_t      s_smRetryMs = 0;                        // a failed write waits before the next try
static PlatformMutex s_smMutex = nullptr;

static char* satMarkersAllocBuf() {
  void* p = platformPsramAllocOnce(SAT_MARKERS_MAX_BYTES + 1);
  if (p == nullptr) p = malloc(SAT_MARKERS_MAX_BYTES + 1);
  return static_cast<char*>(p);
}

// REST (async_tcp): false when busy or when the copy could not be allocated at boot.
bool satMarkersLock(uint32_t waitMs) {
  if (s_smMutex == nullptr || s_smBuf == nullptr) return false;
  return platformMutexLock(s_smMutex, waitMs);
}
void satMarkersUnlock() { platformMutexUnlock(s_smMutex); }
const char* satMarkersJsonLocked() { return s_smBuf; }

// The next flat object {...} at or after p; *end points past its '}'. nullptr when there is none.
static const char* satMarkersNextObj(const char* p, const char** end) {
  p = strchr(p, '{');
  if (p == nullptr) return nullptr;
  int depth = 0;
  for (const char* q = p; *q; ++q) {
    if (*q == '{') depth++;
    else if (*q == '}' && --depth == 0) { *end = q + 1; return p; }
  }
  return nullptr;
}

static int satMarkersObjId(const char* obj) {
  const char* idp = strstr(obj, "\"id\":");
  if (idp == nullptr) return 0;
  idp += 5;
  while (*idp == ' ') idp++;
  return atoi(idp);
}

// Caller holds the lock.
void satMarkersScanLocked(int& count, int& maxId) {
  count = 0; maxId = 0;
  const char* end = nullptr;
  for (const char* o = satMarkersNextObj(s_smBuf, &end); o != nullptr; o = satMarkersNextObj(end, &end)) {
    count++;
    const int id = satMarkersObjId(o);
    if (id > maxId) maxId = id;
  }
}

static void satMarkersChangedLocked() {
  s_smGen++;
  s_smDirty = true;
  s_smRetryMs = 0;
}

// Caller holds the lock. Appends entry (a flat object). 0 ok, 1 full (count), 2 no room (bytes).
int satMarkersAppendLocked(const char* entry, int count) {
  if (count >= SAT_MARKERS_MAX) return 1;
  const size_t len = strlen(s_smBuf), add = strlen(entry) + (count > 0 ? 1 : 0);
  if (len < 2 || s_smBuf[len - 1] != ']' || len + add > SAT_MARKERS_MAX_BYTES) return 2;
  char* tail = s_smBuf + len - 1;                             // the closing ']'
  if (count > 0) *tail++ = ',';
  strcpy(tail, entry);
  strcat(tail, "]");
  satMarkersChangedLocked();
  return 0;
}

// Caller holds the lock. Removes the marker with id and one separating comma. false when not found.
bool satMarkersDeleteLocked(int id) {
  const char* end = nullptr;
  for (const char* o = satMarkersNextObj(s_smBuf, &end); o != nullptr; o = satMarkersNextObj(end, &end)) {
    if (satMarkersObjId(o) != id) continue;
    char* from = const_cast<char*>(o);
    char* to = const_cast<char*>(end);
    if (*to == ',') to++;                                     // first or middle: drop the comma after it
    else if (from > s_smBuf + 1 && from[-1] == ',') from--;   // last: drop the comma before it
    memmove(from, to, strlen(to) + 1);
    satMarkersChangedLocked();
    return true;
  }
  return false;
}

// Read the file into buf (SAT_MARKERS_MAX_BYTES + 1); "[]" when it is missing, empty, too large or not an array.
// Returns the size of a file that was not loaded because it is empty or too large, else -1; the caller logs that after
// the unlock, because a log line takes the telnet lock.
static int32_t readSatMarkersFile(char* buf) {
  strlcpy(buf, "[]", SAT_MARKERS_MAX_BYTES + 1);
  if (!LittleFSmounted) return -1;
  File f = LittleFS.open(kSatMarkersFile, "r");
  if (!f) return -1;
  const size_t size = f.size();
  if (size == 0 || size > SAT_MARKERS_MAX_BYTES) {
    f.close();
    return (int32_t)size;
  }
  const size_t n = f.read(reinterpret_cast<uint8_t*>(buf), SAT_MARKERS_MAX_BYTES);
  f.close();
  buf[n] = '\0';
  if (n != size || buf[0] != '[' || buf[n - 1] != ']') strlcpy(buf, "[]", SAT_MARKERS_MAX_BYTES + 1);
  return -1;
}

static void logSatMarkersSkipped(int32_t size) {              // without the lock
  if (size >= 0) DebugTf(PSTR("SAT markers: %s has %u bytes, not loaded (max %u)\r\n"), kSatMarkersFile, (unsigned)size,
                         (unsigned)SAT_MARKERS_MAX_BYTES);
}

// Setup, loop task: allocate the copy and read the file once, before the web server starts.
void loadSatMarkers() {
  if (s_smMutex == nullptr) s_smMutex = platformMutexCreate();
  if (s_smBuf == nullptr) s_smBuf = satMarkersAllocBuf();
  if (s_smBuf == nullptr) {
    DebugTln(F("SAT markers: no memory for the RAM copy, the markers API answers 503"));
    return;                                                   // satMarkersLock() refuses without a copy
  }
  platformMutexLock(s_smMutex);
  const int32_t skipped = readSatMarkersFile(s_smBuf);
  s_smDirty = false;
  platformMutexUnlock(s_smMutex);
  logSatMarkersSkipped(skipped);
}

// Loop task: write the copy when it changed, in pieces of SM_CHUNK bytes. The lock is held to copy one
// piece and for the rename, never across the write of the text. An edit between two pieces would make the file a mix of
// two versions: then the temp file goes and the next pass writes, without the 30 s wait of a failed write.
static void writeChangedSatMarkers() {
  if (!LittleFSmounted) return;
  uint8_t chunk[SM_CHUNK];
  uint32_t gen = 0;
  size_t len = 0, off = 0;
  bool changed = false;
  File f = LittleFS.open(kSatMarkersTmp, "w");
  while (f) {
    platformMutexLock(s_smMutex);
    if (off == 0) { gen = s_smGen; len = strlen(s_smBuf); }
    else changed = s_smGen != gen;
    const size_t n = len - off < sizeof(chunk) ? len - off : sizeof(chunk);
    if (!changed) memcpy(chunk, s_smBuf + off, n);
    platformMutexUnlock(s_smMutex);
    if (changed) break;
    f.write(chunk, n);
    off += n;
    if (off >= len) break;
  }
  if (f) f.close();
  // TASK-3817: the rename is under the lock. An upload reports itself under the same lock while its file is still open, so
  // it is either seen here, or the rename over the open file is refused, or it starts after the rename and wins.
  platformMutexLock(s_smMutex);
  if (__atomic_load_n(&s_smReloadReq, __ATOMIC_ACQUIRE)) changed = true;
  const bool ok = fsCommitTempFile(kSatMarkersTmp, kSatMarkersFile, changed ? 0 : len);   // 0: only remove the temp file
  platformMutexUnlock(s_smMutex);
  if (changed) return;
  if (!ok) DebugTln(F("SAT markers: write failed, the old file stays; retry in 30 s"));

  platformMutexLock(s_smMutex);
  if (!ok) s_smRetryMs = millis();
  else if (s_smGen == gen) s_smDirty = false;   // an edit after the last piece keeps the copy dirty for the next pass
  platformMutexUnlock(s_smMutex);
}

// Loop task, doRestart(): write a pending edit now. The lock stays taken during the write: there is no next pass, and an
// edit that arrives meanwhile gets a 503 in place of a lost write.
void flushSatMarkers() {
  if (s_smBuf == nullptr) return;
  bool failed = false;
  platformMutexLock(s_smMutex);
  const bool newer = s_smReloadReq && s_smReloadGen == s_smGen;   // the file is newer than the copy (TASK-3817)
  if (s_smDirty && LittleFSmounted && !newer) {
    const size_t len = strlen(s_smBuf);
    File f = LittleFS.open(kSatMarkersTmp, "w");
    if (f) {
      f.write(reinterpret_cast<const uint8_t*>(s_smBuf), len);
      f.close();
    }
    if (fsCommitTempFile(kSatMarkersTmp, kSatMarkersFile, len)) s_smDirty = false;
    else failed = true;
  }
  platformMutexUnlock(s_smMutex);
  if (failed) DebugTln(F("SAT markers: write failed, the old file stays"));
}

// Any task (FSexplorer runs on async_tcp): path was uploaded or deleted. Only the markers file asks for a reload.
void satMarkersFileChanged(const char* path) {
  if (path == nullptr) return;
  while (*path == '/') path++;
  if (strcmp(path, kSatMarkersFile + 1) != 0) return;
  platformMutexLock(s_smMutex);                                 // waits for a rename that is busy (TASK-3817)
  __atomic_store_n(&s_smReloadGen, __atomic_load_n(&s_smGen, __ATOMIC_ACQUIRE), __ATOMIC_RELAXED);
  __atomic_store_n(&s_smReloadReq, true, __ATOMIC_RELEASE);
  platformMutexUnlock(s_smMutex);
}

// Loop task: take the file over, unless an edit came after the request. The file is read into the copy itself, so the
// lock is held for that read: a REST call in that moment can get a 503 (only after an upload or delete of this file).
static void reloadSatMarkers() {
  const uint32_t gen = __atomic_load_n(&s_smReloadGen, __ATOMIC_RELAXED);
  int32_t skipped = -1;
  platformMutexLock(s_smMutex);
  if (s_smGen == gen) {
    skipped = readSatMarkersFile(s_smBuf);
    s_smDirty = false;
    s_smRetryMs = 0;
  }
  platformMutexUnlock(s_smMutex);
  logSatMarkersSkipped(skipped);
}

// Loop task, from loopLittleFSStatus() (so never while flashing).
void loopSatMarkers() {
  if (s_smBuf == nullptr) return;
  if (__atomic_exchange_n(&s_smReloadReq, false, __ATOMIC_ACQ_REL)) reloadSatMarkers();
  if (!__atomic_load_n(&s_smDirty, __ATOMIC_ACQUIRE)) return;   // a hint only: at worst the same text is written once more
  if (s_smRetryMs != 0 && (uint32_t)(millis() - s_smRetryMs) < 30000UL) return;
  writeChangedSatMarkers();
}
// --- satMarkers end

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
