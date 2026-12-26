#!/usr/bin/env python3
"""TASK-3817: the sensor labels and the SAT markers: no log line under the lock, and an uploaded file is never lost.

The test compiles the real code (labels block, default labels, markers block, fsCommitTempFile(), and the end of
handleFileUpload()) against a small LittleFS that behaves like the real one where it matters:
  * open(path, "w") empties the file at once, the new content is there only after close();
  * rename() over a file that is open is refused (esp_littlefs: 'Cannot rename; dst "%s" is open.').
The mutex is a real one, and one case runs the upload in its own thread, as async_tcp does.

AC1  no log line while a lock is held: telnet key d holds the telnet lock and then takes the labels lock.
AC2  the default labels reach flash through the temp file; a full flash keeps the old labels.
AC3  an upload that ends while the loop task writes its older copy is kept, on flash and in memory:
     between    the upload comes between the last byte of the temp file and the rename;
     rename     the upload ends at the very moment of the rename;
     early      the loop task runs between the report of the upload and the close of the file;
     restart    doRestart() writes the older copy before the loop task has read the upload.

OTGW_FW_DIR points at another copy of src/OTGW-firmware (the old code must be red).

Run: python tests/test_labels_markers_locks_3817.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FW = Path(os.environ.get("OTGW_FW_DIR", REPO / "src" / "OTGW-firmware"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402
from test_rest_no_littlefs_on_async_tcp import function_body  # noqa: E402

STUBS = r"""
#include <atomic>
#include <chrono>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
struct __FlashStringHelper;
#ifndef __GNUC__                                        // stand-ins for the GCC builtins (MSVC); the test has two threads
static std::mutex g_atomicM;
template <typename T> static T atomicLoad(T* p) { std::lock_guard<std::mutex> l(g_atomicM); return *p; }
template <typename T> static T atomicSwap(T* p, T v) { std::lock_guard<std::mutex> l(g_atomicM); T o = *p; *p = v; return o; }
#define __atomic_load_n(p, o) atomicLoad(p)
#define __atomic_store_n(p, v, o) ((void)atomicSwap((p), (v)))
#define __atomic_exchange_n(p, v, o) atomicSwap((p), (v))
#endif
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))
#define PSTR(s) (s)
#define snprintf_P snprintf
#define strcmp_P strcmp
#define strlcpy tst_strlcpy
#define strlcpy_P tst_strlcpy
static size_t tst_strlcpy(char* d, const char* s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memmove(d, s, c); d[c] = 0; } return l; }
static thread_local int t_held = 0;                    // locks of this thread
static std::atomic<int> g_logs{0}, g_logsUnderLock{0};
static void logLine() { g_logs++; if (t_held > 0) g_logsUnderLock++; }
#define DebugTf(...) logLine()
#define DebugTln(x) logLine()
#define DebugT(x) logLine()
#define Debugln(x) logLine()
static std::atomic<uint32_t> g_ms{100000};
static uint32_t millis() { return g_ms; }
static bool LittleFSmounted = true;
static void* platformPsramAllocOnce(size_t) { return nullptr; }

struct Mx { std::mutex m; std::atomic<int> waiting{0}; };
typedef Mx* PlatformMutex;
static std::atomic<int> g_waiting{0};
static PlatformMutex platformMutexCreate() { return new Mx; }
static bool platformMutexLock(PlatformMutex x, uint32_t = 0) { if (!x) return true; if (!x->m.try_lock()) { g_waiting++; x->m.lock(); g_waiting--; } t_held++; return true; }
static void platformMutexUnlock(PlatformMutex x) { if (!x) return; t_held--; x->m.unlock(); }

static std::recursive_mutex g_fsM;
static std::map<std::string, std::string> g_fs;
static std::map<std::string, int> g_open, g_opensW;
static bool g_noOpen = false;                           // no memory: a file that is there cannot be opened
static bool g_full = false;                             // no room on flash: a write stores nothing
static std::function<void()> g_beforeClose, g_afterClose, g_onRename;   // each runs once
static std::string g_closePath;
static void once(std::function<void()>& h) { if (h) { auto f = h; h = nullptr; f(); } }
struct Fd { std::string path, data; bool w; size_t pos = 0; bool open = true; };
struct File {
  std::shared_ptr<Fd> d;
  explicit operator bool() const { return d && d->open; }
  const char* path() const { return d->path.c_str(); }
  size_t size() const { return d->data.size(); }
  int read() { return d->pos < d->data.size() ? (unsigned char)d->data[d->pos++] : -1; }
  size_t read(uint8_t* b, size_t n) { size_t c = d->data.size() - d->pos; if (c > n) c = n; memcpy(b, d->data.data() + d->pos, c); d->pos += c; return c; }
  size_t write(const uint8_t* b, size_t n) { if (g_full) return 0; d->data.append((const char*)b, n); return n; }
  size_t print(const char* s) { return write((const uint8_t*)s, strlen(s)); }
  size_t print(const __FlashStringHelper* s) { return print((const char*)s); }
  size_t print(char c) { return write((const uint8_t*)&c, 1); }
  void close() {
    if (!d || !d->open) return;
    const bool hook = d->w && d->path == g_closePath;
    if (hook) once(g_beforeClose);
    { std::lock_guard<std::recursive_mutex> l(g_fsM); if (d->w) g_fs[d->path] = d->data; g_open[d->path]--; d->open = false; }
    if (hook) once(g_afterClose);
  }
};
struct FSStub {
  File open(const char* p, const char* m) { std::lock_guard<std::recursive_mutex> l(g_fsM); File f;
    if (m[0] == 'w') { g_fs[p] = ""; g_opensW[p]++; } else if (g_noOpen || !g_fs.count(p)) return f;
    f.d = std::make_shared<Fd>(); f.d->path = p; f.d->w = m[0] == 'w'; f.d->data = g_fs[p]; g_open[p]++; return f; }
  File open(const __FlashStringHelper* p, const char* m) { return open((const char*)p, m); }
  bool exists(const char* p) { std::lock_guard<std::recursive_mutex> l(g_fsM); return g_fs.count(p) > 0; }
  bool rename(const char* a, const char* b) { once(g_onRename); std::lock_guard<std::recursive_mutex> l(g_fsM);
    if (!g_fs.count(a) || g_open[a] || g_open[b]) return false; g_fs[b] = g_fs[a]; g_fs.erase(a); return true; }
  bool remove(const char* p) { std::lock_guard<std::recursive_mutex> l(g_fsM); return g_fs.erase(p) > 0; }
} LittleFS;

#define MAXDALLASDEVICES 16
typedef uint8_t DeviceAddress[8];
static int DallasrealDeviceCount = 0;
static struct { DeviceAddress addr; } DallasrealDevice[MAXDALLASDEVICES];
static struct { struct { bool bSensorSim = false; } debug; struct { uint16_t iWebCutCount = 0, iWebCutLastFree = 0, iWebCutLastDramBlock = 0; } heapdiag; } state;
static char* getDallasAddress(DeviceAddress a) { static char s[17]; for (int i = 0; i < 8; i++) snprintf(s + 2 * i, 3, "%02X", a[i]); return s; }
static char unescapeJsonChar(char c) { return c; }
static void writeEscapedJsonStringContent(File& f, const char* s) { for (; *s; s++) { if (*s == '"' || *s == '\\') f.print('\\'); f.print(*s); } }
"""

REST = r"""
struct WebHeapNow { uint32_t freeHeap = 0, block = 0, dramBlock = 0; };
static int16_t restResponseStatus = 0;
static bool g_noMemory = false; static std::string g_answer;
#define httpMethodToStr(m) ""
void webNoteCut(size_t stored, const WebHeapNow& heap);
static void sendApiError(int, const __FlashStringHelper*) {}
static void webSend(int, const __FlashStringHelper*, const char* b) { if (g_noMemory) { WebHeapNow h; h.freeHeap = 9000; webNoteCut(0, h); } else g_answer = b; }
%s
"""

UPLOAD = r"""
#define SETTINGS_UPLOAD_FILE "/settings.upl"
#define HAS_REMOTE_TELEMETRY 0
struct String { String(size_t) {} };
struct Req { File _tempFile; };
static bool s_uploadOk = false;
static void crashLogCacheFileChanged(const char*) {}
static bool settingsUploadCommit(bool, size_t) { return false; }
static void noteUploadedBoardMode() {}
static void uploadEnd(Req* request, size_t index, size_t len, bool final) {
%s
}
static void upload(const char* path, const char* text) {
  Req r; r._tempFile = LittleFS.open(path, "w"); s_uploadOk = true;
  r._tempFile.write((const uint8_t*)text, strlen(text));
  uploadEnd(&r, 0, strlen(text), true);
}
"""

MAIN = r"""
struct Unit { const char* name; const char* file; const char* tmp; const char* up; void (*edit)(); void (*loop)(); const char* (*copy)(); void (*flush)(); };
static void editL() { dallasLabelsLock(100); dallasLabelsReplaceLocked("{\"28AA\":\"edit\"}", 15); dallasLabelsUnlock(); }
static void editM() { satMarkersLock(100); satMarkersAppendLocked("{\"id\":1}", 0); satMarkersUnlock(); }
static Unit U[2] = {
  {"labels", "/dallas_labels.ini", "/dallas_labels.tmp", "{\"28AA\":\"uploaded\"}", editL, loopDallasLabels, dallasLabelsJson, flushDallasLabels},
  {"markers", "/sat_markers.json", "/sat_markers.tmp", "[{\"id\":7}]", editM, loopSatMarkers, satMarkersJsonLocked, flushSatMarkers}};
static void result(const Unit& u, const char* c) {
  for (int i = 0; i < 3; i++) { g_ms += 31000; u.loop(); }
  printf("%s_%s_file=%d\n%s_%s_copy=%d\n", u.name, c, g_fs[u.file] == u.up, u.name, c, !strcmp(u.copy(), u.up));
}
static void sensors(int n) { DallasrealDeviceCount = n; for (int i = 0; i < n; i++) { memset(DallasrealDevice[i].addr, 0, 8); DallasrealDevice[i].addr[0] = 0x28; DallasrealDevice[i].addr[7] = (uint8_t)(i + 1); } }
static const char* LF = "/dallas_labels.ini";
static void start(const char* text) { g_ms += 31000; if (text) g_fs[LF] = text; else g_fs.erase(LF); loadDallasLabels(); g_opensW.clear(); g_logs = 0; }
#define P(k) printf("%s=%s\n", k, g_fs.count(LF) ? g_fs[LF].c_str() : "-")
int main() {
  loadDallasLabels(); loadSatMarkers();
  for (Unit& u : U) {
    // between: the temp file is complete, the rename has not happened
    u.edit(); g_closePath = u.tmp; g_afterClose = [&] { upload(u.file, u.up); }; u.loop(); result(u, "between");
    // rename: the upload has written its data and ends while the loop task renames
    std::thread t; std::atomic<bool> done{false};
    u.edit();
    g_onRename = [&] { t = std::thread([&] { upload(u.file, u.up); done = true; });
      for (int i = 0; i < 3000 && !done && g_waiting == 0; i++) std::this_thread::sleep_for(std::chrono::milliseconds(1)); };
    u.loop(); if (t.joinable()) t.join(); printf("%s_rename_ran=%d\n", u.name, (int)done); result(u, "rename");
    // early: the loop task runs after the report of the upload and before the close
    g_fs.erase(u.file); g_closePath = u.file; g_beforeClose = [&] { u.loop(); }; upload(u.file, u.up); result(u, "early");
    // restart: the older copy waits for its write when the upload comes, and doRestart() writes before the loop task looked
    u.edit(); upload(u.file, u.up); u.flush(); result(u, "restart");
    upload(u.file, u.up); u.edit(); u.flush(); printf("%s_edit_flushed=%d\n", u.name, g_fs[u.file] != u.up && g_fs[u.file] == u.copy()); u.loop();
    // an edit after the upload is the last action and wins
    upload(u.file, u.up); u.edit(); u.loop(); printf("%s_edit_wins=%d\n", u.name, g_fs[u.file] != u.up && g_fs[u.file] == u.copy());
  }
  // the answer with the labels gets no memory: counted, and logged after the unlock
  g_logs = 0; getDallasLabels(); printf("rest_ok=%d\n", g_answer == dallasLabelsJson() && g_logs == 0);
  { const int before = (int)g_logsUnderLock; g_noMemory = true; getDallasLabels(); g_noMemory = false; printf("rest_cut=%d%d\n", (int)g_logs, (int)state.heapdiag.iWebCutCount); printf("rest_cut_under=%d\n", (int)g_logsUnderLock - before); }
  // default labels
  sensors(2); start(nullptr); ensureSensorDefaultLabels(); loopDallasLabels(); P("def_none"); printf("def_direct=%d\ndef_logs=%d\n", g_opensW[LF], (int)g_logs);
  start("{}"); ensureSensorDefaultLabels(); loopDallasLabels(); P("def_empty");
  start(""); ensureSensorDefaultLabels(); loopDallasLabels(); P("def_zero");
  start("{ \"2800000000000001\" : \"Name longer than the old limit of 23\" }"); ensureSensorDefaultLabels(); loopDallasLabels(); P("def_add");
  start(g_fs[LF].c_str()); ensureSensorDefaultLabels(); g_logs = 0; loopDallasLabels(); printf("def_again=%d\n", g_opensW["/dallas_labels.tmp"] + g_opensW[LF]);
  start("{\"2800000000000001\":\"Hall\"}"); g_full = true; ensureSensorDefaultLabels(); loopDallasLabels(); P("def_full"); g_full = false;
  g_ms += 31000; loopDallasLabels(); P("def_full_later");
  state.debug.bSensorSim = true; start(nullptr); ensureSensorDefaultLabels(); loopDallasLabels(); P("def_sim"); state.debug.bSensorSim = false;
  { std::string big = "{\"28AA\":\"" + std::string(2020, 'b') + "\"}"; start(big.c_str()); ensureSensorDefaultLabels(); loopDallasLabels(); printf("def_noroom=%d\n", g_fs[LF] == big); }
  { std::string big = "{\"28AA\":\"" + std::string(1995, 'b') + "\"}"; sensors(3); start(big.c_str()); ensureSensorDefaultLabels(); loopDallasLabels();
    const std::string& s = g_fs[LF]; printf("def_onefits=%d\n", s.size() <= 2048 && s.compare(0, big.size() - 1, big, 0, big.size() - 1) == 0 && s.substr(big.size() - 1) == ",\"2800000000000001\":\"Sensor 1\"}"); sensors(2); }
  // a file that is not loaded (hand made, a line end after the brace) is not thrown away for a default label
  { std::string odd = "{\"2800000000000001\":\"Hall\",\"2800000000000002\":\"Attic\"}\n"; start(odd.c_str()); ensureSensorDefaultLabels(); loopDallasLabels(); printf("def_odd=%d\n", g_fs[LF] == odd); }
  // an upload that the loop task has not read yet is not replaced by the older copy plus defaults
  start("{\"28AA\":\"old\"}"); upload(LF, "{\"28AA\":\"new\"}"); ensureSensorDefaultLabels(); loopDallasLabels(); printf("def_upload=%d\n", g_fs[LF].find("\"28AA\":\"new\"") != std::string::npos && !strstr(dallasLabelsJson(), "old"));
  { start("{\"2800000000000001\":\"Hall\"}"); g_noOpen = true; loadDallasLabels(); g_noOpen = false; ensureSensorDefaultLabels(); loopDallasLabels(); printf("def_noopen=%d\n", g_fs[LF] == "{\"2800000000000001\":\"Hall\"}"); }
  sensors(16); start(nullptr); ensureSensorDefaultLabels(); loopDallasLabels(); printf("def_sixteen=%d\n", g_fs[LF].find("\"2800000000000010\":\"Sensor 16\"}") != std::string::npos);
  printf("logs_under_lock=%d\nheld=%d\n", (int)g_logsUnderLock, t_held);
  return 0;
}
"""


def read(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(text, a, b):
    i = text.index(a)
    return text[i:text.index(b, i)]


def source():
    sens, js, up = read("sensors_ext.ino"), read("jsonStuff.ino"), function_body(read("FSexplorer.ino"), "handleFileUpload")
    helpers = cut(js, "bool readJsonStringPair(", "/****") if "bool readJsonStringPair(" in js else ""   # only the old code has them
    end = up[up.index("  if (final)"):up.rindex("}")]
    rest = read("restAPI.ino")
    a = rest.find("static WebHeapNow* s_cutLater")              # not in the old code
    a = a if a >= 0 else rest.index("void webNoteCut(")
    rest = rest[a:rest.index("\n}", rest.index("void webNoteCut(")) + 2] + "\nvoid getDallasLabels() " + function_body(rest, "getDallasLabels")
    return "\n".join([STUBS, cut(read("helperStuff.ino"), "bool fsCommitTempFile(", "// --- fsCommitTempFile end"), helpers,
                      cut(sens, "static const size_t   DALLAS_LABELS_MAX", "void initSimulatedDallasSensors()"),
                      cut(read("satMarkers.ino"), "static const size_t  SAT_MARKERS_MAX_BYTES", "// --- satMarkers end"),
                      REST.replace("%s", rest), UPLOAD % end, MAIN])


class LabelsAndMarkers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            cpp = Path(d) / "t.cpp"
            cpp.write_text(source(), encoding="utf-8")
            exe = hostcc.compile_cpp(cpp, Path(d) / "t.exe")
            if exe is None:
                raise unittest.SkipTest("no host C++ compiler")
            out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            if out.returncode:
                raise AssertionError(f"rc {out.returncode}: {out.stdout[-800:]} {out.stderr[-800:]}")
            cls.o = dict(x.split("=", 1) for x in out.stdout.splitlines() if "=" in x)

    def test_ac1_no_log_line_under_a_lock(self):
        self.assertGreater(int(self.o["def_logs"]), 0, "the new default labels are still reported")
        self.assertEqual(self.o["logs_under_lock"], "0", "telnet key d takes the same two locks in the other order")
        self.assertEqual(self.o["held"], "0")

    def test_ac1_an_answer_without_memory_is_logged_after_the_unlock(self):
        self.assertEqual((self.o["rest_ok"], self.o["rest_cut"]), ("1", "11"), "counted once and logged once")
        self.assertEqual(self.o["rest_cut_under"], "0", "logged while the labels lock was held")

    def test_ac2_default_labels_use_the_temp_file(self):
        self.assertEqual(self.o["def_direct"], "0", "the labels file was opened for writing")
        two = '{"2800000000000001":"Sensor 1","2800000000000002":"Sensor 2"}'
        self.assertEqual((self.o["def_none"], self.o["def_empty"], self.o["def_zero"]), (two, two, two))
        self.assertEqual(self.o["def_sim"], two.replace("Sensor", "Sim Sensor"))

    def test_ac2_a_failed_write_keeps_the_old_labels(self):
        self.assertEqual(self.o["def_full"], '{"2800000000000001":"Hall"}')
        self.assertEqual(self.o["def_full_later"], '{"2800000000000001":"Hall","2800000000000002":"Sensor 2"}')

    def test_default_labels_never_damage_what_is_there(self):
        self.assertIn('"Name longer than the old limit of 23"', self.o["def_add"])
        self.assertTrue(self.o["def_add"].endswith(',"2800000000000002":"Sensor 2"}'), self.o["def_add"])
        for k, want in (("def_again", "0"), ("def_noroom", "1"), ("def_onefits", "1"), ("def_odd", "1"), ("def_upload", "1"), ("def_sixteen", "1")):
            self.assertEqual(self.o[k], want, k)

    def check_upload(self, unit):
        self.assertEqual(self.o[f"{unit}_rename_ran"], "1")
        bad = [k for c in ("between", "rename", "early") for k in (f"{unit}_{c}_file", f"{unit}_{c}_copy") if self.o[k] != "1"]
        self.assertEqual(bad, [], "the uploaded file was lost")
        self.assertEqual(self.o[f"{unit}_edit_wins"], "1")

    def check_restart(self, unit):
        self.assertEqual((self.o[f"{unit}_restart_file"], self.o[f"{unit}_restart_copy"]), ("1", "1"), "the restart wrote the older copy over the uploaded file")
        self.assertEqual(self.o[f"{unit}_edit_flushed"], "1", "an edit after the upload was not written at the restart")

    def test_a_restart_keeps_uploaded_labels(self):
        self.check_restart("labels")

    def test_a_restart_keeps_uploaded_markers(self):
        self.check_restart("markers")

    def test_a_labels_file_that_cannot_be_opened_is_not_replaced(self):
        self.assertEqual(self.o["def_noopen"], "1", "default labels replaced the labels of the user")

    def test_ac3_uploaded_labels_are_kept(self):
        self.check_upload("labels")

    def test_ac3_uploaded_markers_are_kept(self):
        self.check_upload("markers")


if __name__ == "__main__":
    unittest.main(verbosity=2)
