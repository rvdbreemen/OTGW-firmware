// Host harness for the location leak in the remote telemetry debug-token path (ADR-302 Must "round to 0.1 degree", ADR-318 Must Not):
// the token encoder stored the float32 of the FULL value for "%.1f" and the whole text for "%.Ns", because dbgConv() dropped the
// precision. Compiled by tests/test_remote_telemetry_location_leak.py, which cuts the REAL text of the recorder out of
// RemoteTelemetryDevice.h (remoteTelemetryNowUs() to remoteTelemetryEvResponse()) and builds it with the REAL RemoteTelemetryCodec.h
// (rtel::dbgPrintfTokens, DbgArgs, dbgConv) and localRecording.h. Stubs and the fake memory map are those of
// tests/remote_telemetry_ram_text_real.cpp (lock, mute, telnet sink, slot queue head, clock).
// Output, one line per case: "<NAME> ok" or "<NAME> FAIL <what>". All coordinates here are synthetic.
//   LOC_*      the leak: the full-precision value is absent from the record and the 0.1-degree value is present
//   ROUND_*    the stored number is the number printf prints, over a sweep of values and precisions
//   STR_*      "%.Ns" stores at most N bytes
//   CONTROL_*  hold before and after the fix
//   P4_*       TASK-3423 P4: one rounding rule. A debug line and the text paths (diagRoundTenth) give the same 0.1 degree value over the whole
//              2-decimal UI grid. -DNO_HELPER builds the code from before the task (the line gets the raw float): the red run.
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winsock2.h>
#else
#include <sys/mman.h>
#include <sys/time.h>
#ifndef MAP_FIXED_NOREPLACE
#define MAP_FIXED_NOREPLACE 0x100000   // Linux 4.17; an older kernel takes it as a hint and the address check in place() catches a different address
#endif
#endif

#include "RemoteTelemetryCodec.h"
#ifdef _MSC_VER   // RemoteTelemetryPolicy.h uses two GCC builtins
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#endif
#include "RemoteTelemetryPolicy.h"   // rtel::Slot and slotForNew, used by remoteTelemetryCloseLocked()
#include "RemoteTelemetryTee.h"
#include "localRecording.h"

#ifdef NO_HELPER
static float locTenth(float v) { return v; }   // the code before TASK-3423 P4: the debug line is handed the raw float
#else
static float locTenth(float v) { return diagLocationTenth(v); }
#endif

#define HAS_REMOTE_TELEMETRY 1
#define PSTR(x) x

// the settings: the real recorder text reads the BLE fields, the real settings.ini writer below reads the location fields
#define SAT_BLE_MAX_ROSTER 8   // SATtypes.h; the known BLE sensors are words of the filter (TASK-3793), none here
static int DallasrealDeviceCount = 0; static struct { uint8_t addr[8]; } DallasrealDevice[16];   // TASK-3820: the wired sensors, none here
static struct { struct { float fLat, fLon; } location; struct { float fWeatherLat, fWeatherLon; char sBleMAC[18], sBleMac[SAT_BLE_MAX_ROSTER][18]; } sat; } settings;
#ifdef WITH_REAL_WRITER
// TASK-3423 P4c: the REAL settings.ini writer. tests/test_remote_telemetry_location_leak.py cuts three real pieces into real_writer.inc:
// dtostrf() of the Arduino-ESP32 core (cores/esp32/stdlib_noniso.c; it is NOT printf: it adds half a unit of the last decimal and truncates),
// writeJsonFloatKV() of settingStuff.ino, and the writeJsonFloatKV(...) lines of writeSettings() whose key ends in lat or lon, unchanged.
// Stubbed here: File (collects the text printf_P would write; %S is the flash string format and becomes %s), F(), PGM_P, the separator
// and the settings struct (only the fields those lines may read; a line that reads another one does not compile and the harness is red).
typedef const char *PGM_P;
struct __FlashStringHelper;
#define F(x) reinterpret_cast<const __FlashStringHelper *>(x)
struct File {
  std::string out;
  void printf_P(const char *fmt, ...) {
    std::string f(fmt);
    for (size_t i = 0; (i = f.find("%S", i)) != std::string::npos; i += 2) f[i + 1] = 's';
    char buf[160];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof buf, f.c_str(), ap);
    va_end(ap);
    out += buf;
  }
};
static const char *settingsJsonSeparator() { return "\n"; }
using std::isinf;
using std::isnan;
#include "real_writer.inc"
#endif

// ---- memory map -----------------------------------------------------------------------------------------------------------------
static const uintptr_t RODATA_LOW = 0x3C000000u, RODATA_HIGH = 0x3C100000u;   // BOUNDS: the fake .rodata
static const uintptr_t PSRAM_AT = 0x3C800000u, DRAM_AT = 0x3FC80000u;
static const size_t REGION = 0x10000;
static char *g_rodata = nullptr, *g_psram = nullptr, *g_dram = nullptr;
static size_t g_rodataUsed = 0, g_psramUsed = 0, g_dramUsed = 0;

static char *place(uintptr_t at, size_t size) {
#ifdef _WIN32
  void *p = VirtualAlloc((LPVOID)at, size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
#else
  void *p = mmap((void *)at, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
  if (p == MAP_FAILED) p = nullptr;
#endif
  if (!p || (uintptr_t)p != at) { printf("SETUP_FAIL cannot place the fake memory region at 0x%08lX\n", (unsigned long)at); exit(2); }
  memset(p, 0, size);
  return (char *)p;
}
static const char *put(char *base, size_t &used, const char *s) {   // copy a string into a region, return its address there
  char *d = base + used;
  strcpy(d, s);
  used += strlen(s) + 1;
  return d;
}
static const char *inRodata(const char *s) { return put(g_rodata, g_rodataUsed, s); }
static const char *inDram(const char *s) { return put(g_dram, g_dramUsed, s); }

// ---- stubs ------------------------------------------------------------------------------------------------------------------------
#ifdef _MSC_VER   // the real code uses the GCC atomics; the harness is single threaded
#define __ATOMIC_RELAXED 0
template <class T> static T __atomic_fetch_add(T *p, T v, int) { T o = *p; *p += v; return o; }
template <class T> static T __atomic_exchange_n(T *p, T v, int) { T o = *p; *p = v; return o; }
#endif
#ifdef _WIN32
static int gettimeofday(struct timeval *tv, void *) {
  FILETIME ft; GetSystemTimeAsFileTime(&ft);
  unsigned long long t = (((unsigned long long)ft.dwHighDateTime << 32) | ft.dwLowDateTime) / 10ULL - 11644473600000000ULL;   // microseconds since 1970
  tv->tv_sec = (long)(t / 1000000ULL); tv->tv_usec = (long)(t % 1000000ULL);
  return 0;
}
#endif

typedef int PlatformMutex;
static PlatformMutex remoteTelemetryLock = 0;
static bool platformMutexLock(PlatformMutex &, int) { return true; }
static void platformMutexUnlock(PlatformMutex &) {}
static const uint32_t REMOTE_TELEMETRY_LOCK_WAIT_MS = 10;
static volatile bool remoteTelemetryActive = true;
static bool g_muted = false;
static inline bool remoteTelemetryMuted() { return g_muted; }   // the mute itself: test_remote_telemetry_bridge_mute_real.py; here the muted echo lines

static rtel::Recorder g_rec;
#define remoteTelemetry g_rec
static const int REMOTE_TELEMETRY_SLOTS = 128;
static rtel::Slot remoteTelemetrySlot0 = {};
static rtel::Slot *remoteTelemetrySlots = &remoteTelemetrySlot0;
static int remoteTelemetrySlotCount = 1;
static volatile uint64_t remoteTelemetrySendingSeq = 0;
static uint32_t remoteTelemetryEvictedRecords = 0;
// ADR-315 (lane ring): the real recorder text closes a record into a staging slot and counts records lost, as in tests/remote_telemetry_ram_text_real.cpp.
static uint8_t remoteTelemetryStageBuf[rtel::REC_MAX_BYTES];
static rtel::Slot remoteTelemetryStage[1] = {{remoteTelemetryStageBuf}};
static int remoteTelemetryStageCount = 1;
static uint32_t remoteTelemetryRecordLossPending = 0;
static uint64_t remoteTelemetrySeqNext = 0;
static uint32_t remoteTelemetryDroppedItems = 0, remoteTelemetryDroppedRecords = 0;

static bool recBolPending = false;
static const char *recBolFn = nullptr;
static int recBolLine = 0;
static int64_t recBolUs = 0;
static uint32_t recHeap = 0, recBlock = 0;
static rtel::TeeLine<256> recTee;

static std::string telnet;                    // what debugTelnet got
struct TelnetSink {
  void write(uint8_t c) { telnet.push_back((char)c); }
  void write(const uint8_t *b, size_t n) { telnet.append((const char *)b, n); }
} debugTelnet;

struct RemoteTelemetryTee {
  size_t write(uint8_t c);
  size_t write(const uint8_t *buf, size_t size);
};
struct RemoteTelemetryRecOnly {
  size_t write(uint8_t c);
  size_t write(const uint8_t *buf, size_t size);
};
RemoteTelemetryTee remoteTelemetryTee;
static uint32_t remoteTelemetryLocalLost = 0;             // ADR-417: counted where a record finds no staging slot

// ---- the REAL recorder text -------------------------------------------------------------------------------------------------------
#include "real_pieces.inc"

// ---- harness helpers -----------------------------------------------------------------------------------------------------------------
static std::string g_closed;   // every byte of the records closed since reset()

static void closeRecord() {
  static uint8_t out[rtel::REC_MAX_BYTES];
  remoteTelemetryTeeFlush();
  size_t n = remoteTelemetry.close(out, sizeof out);
  g_closed.append((const char *)out, n);
  remoteTelemetry.begin(1000);
}
static void reset() {
  g_closed.clear();
  telnet.clear();
  remoteTelemetry.begin(1000);
  recTee = rtel::TeeLine<256>();
  recBolPending = false;
  remoteTelemetryDroppedItems = 0;
  g_rodataUsed = g_psramUsed = g_dramUsed = 0;
}
static void report(const char *name, bool ok, const char *what) { printf("%s %s%s%s\n", name, ok ? "ok" : "FAIL", ok ? "" : " ", ok ? "" : what); }

// One debug printf line, the way _debugTfX() hands it to the recorder: prefix first, then the format with its arguments.
static void dbgLine(const char *fn, int line, const char *fmt, ...) {
  va_list ap, rec;
  va_start(ap, fmt);
  va_copy(rec, ap);
  char buf[320];
  int w = vsnprintf(buf, sizeof buf, fmt, ap);
  va_end(ap);
  remoteTelemetryBol(fn, line, 1700000000000000LL, 40000, 20000);
  remoteTelemetryPrintf(fmt, rec, buf, strlen(buf), w >= (int)sizeof buf);
  va_end(rec);
}
static void teeWrite(const char *p) { remoteTelemetryTee.write((const uint8_t *)p, strlen(p)); }

static std::string bytesOf(float f) { std::string s(4, '\0'); memcpy(&s[0], &f, 4); return s; }
static bool recordHasFloat(float f) { closeRecord(); return g_closed.find(bytesOf(f)) != std::string::npos; }
static bool recordHasText(const char *t) { closeRecord(); return g_closed.find(t) != std::string::npos; }
// the float32 a reader gets from the text a printf printed: the stored value must equal this
static float floatOfPrinted(const char *fmt, double v) {
  char t[64];
  snprintf(t, sizeof t, fmt, v);
  return strtof(t, nullptr);
}

int main() {
  g_rodata = place(0x3C000000u, 0x100000);
  g_psram = place(PSRAM_AT, REGION);
  g_dram = place(DRAM_AT, REGION);
  char why[240];

  // ---- the leak itself: SATweather.ino:395 prints the request location with %.1f (a float32 setting, promoted to double) ------------
  const float LAT = 54.123457f, LON = 3.987654f;               // synthetic, open sea
  const char *wfmt = "Weather: fetching, location %.1f, %.1f (0.1 degree)\r\n";
  reset();
  dbgLine(inRodata("weatherFetch"), 395, inRodata(wfmt), (double)LAT, (double)LON);
  {
    const bool leaked = recordHasFloat(LAT) || recordHasFloat(LON);
    report("SETUP_WEATHER_LINE_TAKES_THE_TOKEN_BRANCH", g_closed.find("Weather: fetching") == std::string::npos,
           "the literal text is in the record: the line went through the raw branch, not the token branch");
    snprintf(why, sizeof why, "the record holds the float32 of the full-precision latitude or longitude (finer than the 0.1 degree the line prints)");
    report("LOC_WEATHER_FETCH_FULL_PRECISION_ABSENT", !leaked, why);
  }
  {
    const bool ok = recordHasFloat(floatOfPrinted("%.1f", (double)LAT)) && recordHasFloat(floatOfPrinted("%.1f", (double)LON));
    report("LOC_WEATHER_FETCH_STORES_THE_PRINTED_VALUE", ok, "the record does not hold the float32 of the text the line printed (the 0.1 degree value)");
  }

  // TASK-3423 AC1: the synthetic coordinate of the task, 4 decimals; the exact float32 of each full input must not be in the record
  reset();
  dbgLine(inRodata("weatherFetch"), 395, inRodata(wfmt), (double)10.1234f, (double)20.5678f);
  report("LOC_AC1_SYNTHETIC_FULL_INPUT_ABSENT", !recordHasFloat(10.1234f) && !recordHasFloat(20.5678f),
         "the record holds the float32 of 10.1234 (10.123400) or of 20.5678 (20.567801)");
  report("LOC_AC1_SYNTHETIC_STORES_THE_ZERO_POINT_ONE_VALUE", recordHasFloat(10.1f) && recordHasFloat(20.6f),
         "the record does not hold the float32 of 10.1 and 20.6, which the line prints");
  report("LOC_AC1_SYNTHETIC_STAYS_ON_THE_TOKEN_PATH", g_closed.find("Weather: fetching") == std::string::npos,
         "the line went raw: the literal text of the format is in the record");

  // ---- the stored number equals the printed number, over a sweep ----------------------------------------------------------------
  {
    unsigned seed = 12345u, bad = 0, total = 0;
    double firstBad = 0; int firstPrec = -1;
    auto step = [&seed]() { seed = seed * 1664525u + 1013904223u; return seed; };
    std::vector<double> vals = {0.25, 0.35, 0.05, 0.15, 12.5, -0.5, 0.5, 1.5, 2.5, -2.25, 54.125, 3.95, 0.0, -0.04, 99.95};
    for (int i = 0; i < 400; i++) vals.push_back((double)(int)(step() % 40000) / 100.0 - 200.0 + (double)(step() % 1000) / 100000.0);
    for (int prec = 0; prec <= 4; prec++) {
      char fmt[24];
      snprintf(fmt, sizeof fmt, "v=%%.%df\r\n", prec);
      for (double d : vals) {
        const float v = (float)d;
        reset();
        dbgLine(inRodata("sweep"), 1, inRodata(fmt), (double)v);
        char rfmt[8];
        snprintf(rfmt, sizeof rfmt, "%%.%df", prec);
        total++;
        if (!recordHasFloat(floatOfPrinted(rfmt, (double)v))) { if (!bad) { firstBad = (double)v; firstPrec = prec; } bad++; }
      }
    }
    snprintf(why, sizeof why, "%u of %u cases store a float32 other than the one printf printed (first: precision %d, value %.9g)", bad, total, firstPrec, firstBad);
    report("ROUND_STORED_EQUALS_PRINTED_SWEEP", bad == 0, why);
  }

  // ---- TASK-3423 P4: one rounding rule for a location. The text paths round the decimal text with diagRoundTenth() (half away from zero on
  // the second decimal); the debug line used to hand the raw float32 to the encoder (rint, half to even). Over every 2-decimal value the UI can
  // save (latitude -90..90, longitude -180..180: 54,002 values) the 0.1-degree value a line records must be the one the text rule gives, both
  // for the UI text ("52.05") and for the text MQTT publishes ("%.4f" of the float32, "52.0500").
  {
    unsigned total = 0, badLine = 0, badText = 0, badSign = 0;
    float firstBad = 0;
    const int spans[2][2] = {{-9000, 9000}, {-18000, 18000}};
    for (auto &sp : spans) {
      for (int i = sp[0]; i <= sp[1]; i++) {
        char ui[24], pub[24], r1[24], r2[24];
        snprintf(ui, sizeof ui, "%.2f", i / 100.0);
        if (!strcmp(ui, "-0.00")) strcpy(ui, "0.00");
        const float v = strtof(ui, nullptr);
        snprintf(pub, sizeof pub, "%.4f", (double)v);
        if (!diagRoundTenth(ui, r1, sizeof r1) || !diagRoundTenth(pub, r2, sizeof r2)) { badText++; continue; }
        const float want = strtof(r1, nullptr);
        if (strtof(r2, nullptr) != want) badText++;
        reset();
        dbgLine(inRodata("p4"), 1, inRodata("loc %.1f\r\n"), (double)locTenth(v));
        total++;
        if (!recordHasFloat(want)) {
          if (!badLine) firstBad = v;
          badLine++;
          if (want == 0.0f && recordHasFloat(-0.0f)) badSign++;   // same number, but a minus zero in the record
        }
      }
    }
    snprintf(why, sizeof why, "the text paths disagree with each other on %u of %u values", badText, total);
    report("P4_UI_TEXT_AND_PUBLISH_TEXT_AGREE", badText == 0, why);
    snprintf(why, sizeof why, "%u of %u values record a 0.1-degree value other than the text rule's: %u rounding differences and %u that differ only in the sign of zero (first: %.9g)",
             badLine, total, badLine - badSign, badSign, firstBad);
    report("P4_DEBUG_LINE_MATCHES_THE_TEXT_RULE_ON_THE_UI_GRID", badLine == 0, why);
  }
  {
    // the cases that pin a location when the two rules differ, and the edges of the helper itself
    const float t1 = locTenth(52.05f), t2 = locTenth(-52.05f), t3 = locTenth(0.05f), t4 = locTenth(-0.04f), t5 = locTenth(52.0449f);
    snprintf(why, sizeof why, "52.05 -> %.9g, -52.05 -> %.9g, 0.05 -> %.9g (half away from zero expected: 52.1, -52.1, 0.1)", t1, t2, t3);
    report("P4_X_X5_VALUES_ROUND_AWAY_FROM_ZERO", t1 == strtof("52.1", nullptr) && t2 == strtof("-52.1", nullptr) && t3 == strtof("0.1", nullptr), why);
    report("P4_MINUS_ZERO_IS_GONE", t4 == 0.0f && !std::signbit(t4), "-0.04 must give +0.0, a minus zero tells which side of the equator or Greenwich the cell is on");
    report("P4_JUST_BELOW_THE_TIE_ROUNDS_DOWN", t5 == strtof("52.0", nullptr), "52.0449 must give 52.0");
    report("P4_NAN_AND_INF_PASS_THROUGH", std::isnan(locTenth(NAN)) && std::isinf(locTenth(INFINITY)), "NaN and infinity carry no location and are returned as they are");
  }

  // ---- TASK-3423 P4b (architect second read, 2026-12-12): one rule on the TEXT paths too. The helper above rounds the float32 the setting
  // holds ("%.4f", then the text rule). The text paths used to round their own text: settings.ini holds the float at 5 decimals (dtostrf), and
  // for |v| >= 128 a UI value such as 146.15 (float32 146.149994) is written "146.14999", which the old text rule rounded DOWN to 146.1 while the
  // helper, MQTT publish and EV_SETTING of the typed text say 146.2; a pair that differs pins the value to exactly x.x5. A command with more than
  // 4 decimals ("44.149979") splits the same way between the raw text and "%.4f" of the stored float. All paths must now start from the stored
  // float32 (strtof of the text, as clampSettingFloat does) and give the helper's answer:
  //   FILE     diagRedactSetting() of the settings.ini text "%.5f" (the snapshot, EV_SETTING and the settings echo all call it)
  //   TYPED    diagRedactSetting() and diagRoundLocationPad() of the text as typed or posted (UI text; 6 decimals)
  //   PUBLISH  diagRoundLocationPad() of the MQTT text "%.4f" (EV_MQTT_PUB, and a settings body)
#ifndef NO_HELPER
  {
    auto viaSetting = [](const char *txt) { char o[40]; diagRedactSetting("weather_lat", txt, o, sizeof o); return strtof(o, nullptr); };
    auto viaPad = [](const char *txt) { char b[40]; const size_t n = strlen(txt); memcpy(b, txt, n + 1); diagRoundLocationPad(b, n); return strtof(b, nullptr); };
    unsigned total = 0, badFile = 0, badTypedSetting = 0, badTypedPad = 0, badPublish = 0;
    double firstFile = 0;
    const int spans[2][2] = {{-9000, 9000}, {-18000, 18000}};
    for (auto &sp : spans) {
      for (int i = sp[0]; i <= sp[1]; i++) {
        char ui[24], file[32], pub[24];
        snprintf(ui, sizeof ui, "%.2f", i / 100.0);
        if (!strcmp(ui, "-0.00")) strcpy(ui, "0.00");
        const float v = strtof(ui, nullptr);
        snprintf(file, sizeof file, "%.5f", (double)v);
        snprintf(pub, sizeof pub, "%.4f", (double)v);
        const float want = diagLocationTenth(v);
        total++;
        if (viaSetting(file) != want) { if (!badFile) firstFile = (double)v; badFile++; }
        if (viaSetting(ui) != want) badTypedSetting++;
        if (viaPad(ui) != want) badTypedPad++;
        if (viaPad(pub) != want) badPublish++;
      }
    }
    snprintf(why, sizeof why, "%u of %u UI values: the settings.ini text (5 decimals) gives another 0.1 degree value than the helper (first: %.5f)", badFile, total, firstFile);
    report("P4B_FILE_TEXT_MATCHES_THE_RULE_ON_THE_UI_GRID", badFile == 0, why);
    snprintf(why, sizeof why, "%u of %u UI values differ on diagRedactSetting, %u on diagRoundLocationPad", badTypedSetting, total, badTypedPad);
    report("P4B_TYPED_TEXT_MATCHES_THE_RULE_ON_THE_UI_GRID", badTypedSetting == 0 && badTypedPad == 0, why);
    snprintf(why, sizeof why, "%u of %u UI values: the MQTT publish text gives another value than the helper", badPublish, total);
    report("P4B_PUBLISH_TEXT_MATCHES_THE_RULE_ON_THE_UI_GRID", badPublish == 0, why);

    // 6-decimal inputs (a REST or MQTT client may send any precision), fixed seed, latitude and longitude range. The file text is tried at
    // 5 decimals (what settings.ini holds today, dtostrf) and at 4 decimals (the MQTT publish text, the format the architect proposes and the
    // coordinator chose for the file): a 5-decimal text is a lossy copy of the float32 for |v| >= 64 (float32 steps of 7.6e-6 and more are
    // finer than 1e-5 only below 64), so reading it back can land on the other side of an x.x5 tie; a 4-decimal text cannot (half a float32
    // step is at most 7.6e-6, below half a 4-decimal step of 5e-5).
    uint32_t rnd = 12345u;
    auto next = [&rnd]() { rnd = rnd * 1664525u + 1013904223u; return rnd >> 8; };
    unsigned n6 = 200000, bad6 = 0, bad6Typed = 0, bad6File4 = 0, bad6Pub = 0, bad6File5 = 0;
    char first6[32] = "";
    for (unsigned k = 0; k < n6; k++) {
      const double x = ((double)next() / 16777216.0) * 360.0 - 180.0;
      char t6[32], file5[32], pub[24];
      snprintf(t6, sizeof t6, "%.6f", x);
      const float v = strtof(t6, nullptr);
      snprintf(file5, sizeof file5, "%.5f", (double)v);
      snprintf(pub, sizeof pub, "%.4f", (double)v);               // the 4-decimal file text is this text
      const float want = diagLocationTenth(v);
      const bool a = viaSetting(t6) != want, b = viaPad(t6) != want, c4 = viaSetting(pub) != want, d = viaPad(pub) != want;
      if (viaSetting(file5) != want) bad6File5++;
      if (a || b) bad6Typed++;
      if (c4) bad6File4++;
      if (d) bad6Pub++;
      if ((a || b || c4 || d) && !bad6) snprintf(first6, sizeof first6, "%s", t6);
      if (a || b || c4 || d) bad6++;
    }
    snprintf(why, sizeof why, "%u of %u six-decimal inputs give different values on different paths (typed %u, file at 4 decimals %u, publish %u; first: %s)", bad6, n6, bad6Typed, bad6File4, bad6Pub, first6);
    report("P4B_SIX_DECIMAL_INPUT_AGREES_ON_EVERY_PATH", bad6 == 0, why);
    // the 5-decimal file text (what settings.ini held before TASK-3341 slice B) is a lossy copy: bad6File5 counts the inputs it reads back on
    // the other side of a tie. It is information only; the text the real writer writes is tested under P4C below, on the real function.
    (void)bad6File5;

    const char *t = "44.149979";
    const float w = diagLocationTenth(strtof(t, nullptr));
    snprintf(why, sizeof why, "44.149979: helper %.1f, settings text %.1f, pad text %.1f (the stored float32 is 44.14997864, so every path says 44.2)", (double)w, (double)viaSetting(t), (double)viaPad(t));
    report("P4B_44_149979_IS_ONE_VALUE_ON_EVERY_PATH", w == strtof("44.2", nullptr) && viaSetting(t) == w && viaPad(t) == w, why);

    // the grammar check is kept: not a plain decimal is "set" (setting) or masked (pad), and a text beyond float32 range cannot overflow anything
    char o1[40], o2[40], o3[40], pad[24];
    diagRedactSetting("weather_lat", "12.3abc", o1, sizeof o1);
    diagRedactSetting("weather_lat", "1e5", o2, sizeof o2);
    diagRedactSetting("weather_lat", "99999999999999999999999999999999999999999.9", o3, sizeof o3);
    snprintf(pad, sizeof pad, "12.3abc");
    diagRoundLocationPad(pad, strlen(pad));
    snprintf(why, sizeof why, "setting texts: [%s] [%s] [%s], pad: [%s]", o1, o2, o3, pad);
    report("P4B_NOT_A_PLAIN_NUMBER_STAYS_SET_OR_MASKED", !strcmp(o1, "set") && !strcmp(o2, "set") && !strcmp(o3, "set") && !strcmp(pad, "*******"), why);
  }
#endif

  // ---- "%.Ns" ---------------------------------------------------------------------------------------------------------------------
  reset();
  dbgLine(inRodata("bleName"), 853, inRodata("ble [%.8s]\r\n"), inRodata("ABCDEFGHIJKLMNOPQRST"));
  {
    const bool keptFirst = recordHasText("ABCDEFGH"), cut = !recordHasText("ABCDEFGHI");
    snprintf(why, sizeof why, "%s", !keptFirst ? "the first 8 characters are not in the record" : "the record holds more than the 8 characters the line prints");
    report("STR_PRECISION_CUTS_A_FLASH_STRING", keptFirst && cut, why);
  }
  reset();
  dbgLine(inRodata("satLog"), 4655, inRodata("id [%.4s]\r\n"), inDram("ZYXWVUTSRQPONMLK"));
  report("STR_PRECISION_CUTS_A_RAM_STRING", !recordHasText("ZYXWV"), "the record holds more than the 4 characters the line prints");

  // ---- TASK-3423 AC2, recorder side only: this case STUBS the mute (g_muted) and compiles none of MQTTstuff.ino, so it is green on the old
  // code as well. It shows what the recorder keeps when the task is muted. Whether the real echo sites mute is in
  // tests/test_mqtt_echo_mute_real.py, which cuts the real MQTTstuff.ino blocks (red on the old file). With the task
  // muted, neither the token line "MQTT SAT cmd: %s [%s]" nor the tee segments of "Message arrived on topic [..] = [..]" reach the record.
  // The record is as short as an empty one; unmuted, the same line makes it longer, so the scan sees the lines.
  reset();
  closeRecord();
  const size_t emptySize = g_closed.size();
  reset();
  dbgLine(inRodata("handleMQTTcallback"), 939, inRodata("MQTT SAT cmd: %s [%s]\r\n"), inDram("weather_lat"), inDram("10.1234"));
  teeWrite(inRodata("Message arrived on topic [")); teeWrite(inDram("set/x/sat/weather_lat")); teeWrite(inRodata("] = [")); teeWrite(inDram("10.1234")); teeWrite(inRodata("]\r\n"));
  closeRecord();
  const size_t unmutedSize = g_closed.size();
  reset();
  g_muted = true;
  dbgLine(inRodata("handleMQTTcallback"), 939, inRodata("MQTT SAT cmd: %s [%s]\r\n"), inDram("weather_lat"), inDram("10.1234"));
  teeWrite(inRodata("Message arrived on topic [")); teeWrite(inDram("set/x/sat/weather_lat")); teeWrite(inRodata("] = [")); teeWrite(inDram("10.1234")); teeWrite(inRodata("]\r\n"));
  g_muted = false;
  closeRecord();
  const size_t mutedSize = g_closed.size();
  report("SETUP_ECHO_LINES_ARE_SEEN_WHEN_UNMUTED", unmutedSize > emptySize, "the unmuted echo lines leave the record as short as an empty one: the scan sees nothing");
  snprintf(why, sizeof why, "a muted echo left %zu bytes in the record, an empty record is %zu", mutedSize, emptySize);
  report("ECHO_MUTED_LINES_LEAVE_NOTHING_IN_THE_RECORD", mutedSize == emptySize && !recordHasText("10.1234"), why);

  // ---- controls: hold before and after the fix -------------------------------------------------------------------------------------
  reset();
  dbgLine(inRodata("ctl"), 1, inRodata("room %.1f\r\n"), (double)21.5f);
  report("CONTROL_ONE_DECIMAL_VALUE_ON_THE_GRID_IS_STORED", recordHasFloat(21.5f), "a value that needs one decimal must be stored as it is");
  reset();
  dbgLine(inRodata("ctl"), 2, inRodata("pid %f\r\n"), (double)21.5f);
  report("CONTROL_NO_PRECISION_STORES_THE_VALUE", recordHasFloat(21.5f), "%f (6 decimals) of a float32 must be stored as it is");
  reset();
  dbgLine(inRodata("ctl"), 3, inRodata("flow %.3f\r\n"), (double)21.4567f);
  report("ROUND_THREE_DECIMALS_ARE_STORED_AT_THREE", recordHasFloat(floatOfPrinted("%.3f", (double)21.4567f)), "the value printed with 3 decimals must be stored with 3 decimals");
  reset();
  dbgLine(inRodata("ctl"), 7, inRodata("pid %f\r\n"), (double)0.12345679f);   // no precision: C prints 6 decimals, the record holds 6
  report("ROUND_NO_PRECISION_MEANS_SIX_DECIMALS", recordHasFloat(floatOfPrinted("%f", (double)0.12345679f)) && !recordHasFloat(0.12345679f),
         "a %f without precision must be stored at the six decimals it prints");
  reset();
  dbgLine(inRodata("ctl"), 4, inRodata("mode [%s]\r\n"), inRodata("KEEPWHOLE"));
  report("CONTROL_STRING_WITHOUT_PRECISION_IS_WHOLE", recordHasText("KEEPWHOLE"), "a %s without precision must be stored whole");
  reset();
  dbgLine(inRodata("ctl"), 5, inRodata("x %.1f\r\n"), (double)NAN);
  {
    const unsigned char nanq[4] = {0x00, 0x00, 0xC0, 0x7F};
    closeRecord();
    report("CONTROL_NAN_IS_NOT_ROUNDED_AND_STAYS_A_TOKEN", g_closed.find(std::string((const char *)nanq, 4)) != std::string::npos, "NaN must be stored as a float32 NaN token");
  }
  reset();
  dbgLine(inRodata("ctl"), 6, inRodata("d %.1f\r\n"), 54.12345678901234);   // a double that is not exact as float32: a raw line, printed at 0.1
  report("CONTROL_NON_FLOAT32_DOUBLE_GOES_RAW_AT_THE_PRINTED_PRECISION", !recordHasFloat((float)54.12345678901234) && recordHasText("54.1"),
         "a double that is not a float32 must go as raw text at the printed precision, with no float token");

#ifdef WITH_REAL_WRITER
  // ---- TASK-3423 P4c: the text the REAL settings.ini writer writes, read back by the REAL diagRedactSetting() ---------------------------
  // Every written location line (key ending in lat or lon) of one writeSettings() pass is parsed as `"key": text`; diagRedactSetting() is
  // called with that key and text, and the value it returns must be the helper's: diagLocationTenth() of the float32 the setting holds.
  // Zero mismatches are required, on the UI grid and on 200,000 six-decimal inputs (fixed seed). A file at 5 decimals fails here.
  {
    struct Written { std::string key, text; };
    auto writeAll = [](float v) {
      settings.location.fLat = settings.location.fLon = settings.sat.fWeatherLat = settings.sat.fWeatherLon = v;
      File f;
      realLocationWriterLines(f);
      std::vector<Written> w;
      size_t at = 0;
      while (at < f.out.size()) {
        size_t nl = f.out.find('\n', at);
        if (nl == std::string::npos) nl = f.out.size();
        const std::string line = f.out.substr(at, nl - at);
        at = nl + 1;
        const size_t q1 = line.find('"'), q2 = q1 == std::string::npos ? q1 : line.find('"', q1 + 1), colon = q2 == std::string::npos ? q2 : line.find(": ", q2);
        if (colon != std::string::npos) w.push_back({line.substr(q1 + 1, q2 - q1 - 1), line.substr(colon + 2)});
      }
      return w;
    };
    auto viaKey = [](const std::string &key, const std::string &text) {
      char o[40];
      diagRedactSetting(key.c_str(), text.c_str(), o, sizeof o);
      char *e = nullptr;
      const float r = strtof(o, &e);
      return (e == o || *e) ? std::nanf("") : r;   // "set" or anything else that is not a number is never a match
    };
    auto decimalsOf = [](const std::string &t) { const size_t d = t.find('.'); return d == std::string::npos ? 0u : (unsigned)(t.size() - d - 1); };

    const std::vector<Written> probe = writeAll(52.05f);
    bool hasLat = false, hasLon = false;
    std::string keys;
    for (auto &w : probe) { hasLat |= w.key == "locationlat"; hasLon |= w.key == "locationlon"; keys += (keys.empty() ? "" : ", ") + w.key; }
    snprintf(why, sizeof why, "the writer lines found are [%s]; locationlat and locationlon must both be written (ADR-336)", keys.c_str());
    report("P4C_WRITER_WRITES_THE_LOCATION_KEYS", hasLat && hasLon, why);

    unsigned total = 0, bad = 0, textDiffers = 0, maxDec = 0;
    std::string firstBad;
    auto probeOne = [&](float v) {
      const float want = diagLocationTenth(v);
      for (auto &w : writeAll(v)) {
        total++;
        if (decimalsOf(w.text) > maxDec) maxDec = decimalsOf(w.text);   // not std::max: windows.h defines a max macro
        char ref[40];
        snprintf(ref, sizeof ref, "%.*f", (int)decimalsOf(w.text), (double)v);
        if (w.text != ref) textDiffers++;
        if (viaKey(w.key, w.text) != want) { if (!bad) firstBad = w.key + " " + w.text; bad++; }
      }
    };
    const int spans[2][2] = {{-9000, 9000}, {-18000, 18000}};
    for (auto &sp : spans)
      for (int i = sp[0]; i <= sp[1]; i++) {
        char ui[24];
        snprintf(ui, sizeof ui, "%.2f", i / 100.0);
        if (!strcmp(ui, "-0.00")) strcpy(ui, "0.00");
        probeOne(strtof(ui, nullptr));
      }
    snprintf(why, sizeof why, "%u of %u written lines read back to another 0.1 degree value than the helper over the UI grid (first: %s)", bad, total, firstBad.c_str());
    report("P4C_WRITER_TEXT_MATCHES_THE_RULE_ON_THE_UI_GRID", bad == 0 && total > 0, why);

    const unsigned totalGrid = total, differsGrid = textDiffers;
    total = bad = textDiffers = 0;
    firstBad.clear();
    uint32_t rnd = 12345u;
    auto next = [&rnd]() { rnd = rnd * 1664525u + 1013904223u; return rnd >> 8; };
    for (unsigned k = 0; k < 200000; k++) {
      char t6[32];
      snprintf(t6, sizeof t6, "%.6f", ((double)next() / 16777216.0) * 360.0 - 180.0);
      probeOne(strtof(t6, nullptr));
    }
    snprintf(why, sizeof why, "%u of %u written lines read back to another 0.1 degree value than the helper over 200,000 six-decimal inputs (first: %s)", bad, total, firstBad.c_str());
    report("P4C_WRITER_TEXT_MATCHES_THE_RULE_ON_SIX_DECIMAL_INPUT", bad == 0 && total > 0, why);

    // Exhaustive where it can go wrong: a text that differs from the helper's by one step of its last decimal only changes the 0.1 degree
    // value when it falls on the other side of a tie (x.x5), so every float32 within 2e-4 of every tie in -180..180 is written and read back.
    // The random inputs above reach few of them (that is why 8 of 200,000 showed up with the 5-decimal text); this row reaches all.
    const unsigned totalSix = total, differsSix = textDiffers;
    total = bad = textDiffers = 0;
    firstBad.clear();
    for (int k = -1800; k < 1800; k++) {
      const double tie = (k + 0.5) / 10.0;
      const float hi = (float)(tie + 2e-4);
      for (float v = (float)(tie - 2e-4); v <= hi; v = std::nextafter(v, 1e9f)) probeOne(v);
    }
    snprintf(why, sizeof why, "%u of %u written lines near a tie read back to another 0.1 degree value than the helper (3,600 ties, every float32 within 2e-4; first: %s)", bad, total, firstBad.c_str());
    report("P4C_WRITER_TEXT_MATCHES_THE_RULE_AT_EVERY_FLOAT_NEAR_A_TIE", bad == 0 && total > 0, why);
    const unsigned totalTie = total, differsTie = textDiffers;

    snprintf(why, sizeof why, "the writer writes up to %u decimals", maxDec);
    report("P4C_WRITER_TEXT_HAS_AT_MOST_FOUR_DECIMALS", maxDec <= 4, why);
    // what limits the number: how often the real dtostrf text differs from printf at the same number of decimals (information, not a claim)
    printf("P4C_WRITER_TEXT_DIFFERS_FROM_PRINTF ok %u of %u (UI grid), %u of %u (six-decimal input), %u of %u (near a tie)\n", differsGrid, totalGrid, differsSix, totalSix, differsTie, totalTie);
  }
#endif
  return 0;
}
