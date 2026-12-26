// Host harness for TASK-3280.1 (U2 of the telemetry text whitelist, ADR-312 condition 3, ADR-326): does text that lives in RAM reach the
// recording? Compiled by tests/test_remote_telemetry_ram_text_real.py, which cuts the REAL text of the recorder out of
// RemoteTelemetryDevice.h (from remoteTelemetryNowUs() to remoteTelemetryEvResponse(), one contiguous piece) and writes it to
// real_pieces.inc next to this build. Real here: the printf capture remoteTelemetryPrintf() with its token and raw branches, the tee
// (RemoteTelemetryTee::write -> remoteTelemetryTeeBytes -> chunk sink), the text events (remoteTelemetryEvPicCmd / EvOtdCmd /
// EvResponse), the scrub (localRecording.h, diagScrubAll) and the encoder and record (RemoteTelemetryCodec.h, rtel::Recorder).
// Stubs: the recorder lock, the task mute, the telnet sink, the slot queue head, the clock. NOT run: the DEBUG macros (GNU statement
// expressions), the upload, the PIC and OT-Direct writers (the harness calls the same functions they call).
//
// Memory map, so that the REAL address checks run. The ESP32-S3 shares one virtual range between flash .rodata and PSRAM data
// (soc.h SOC_DROM and SOC_EXTRAM_DATA, 0x3C000000 to 0x3E000000); remoteTelemetryInFlash() tests the 16 MB window above 0x3C000000.
//   FAKE_RODATA  0x3C000000, 1 MB   literals: format strings, function names, F() text, flash %s arguments
//   FAKE_PSRAM   0x3C800000, 64 KB  inside the 16 MB window, OUTSIDE the fake .rodata bounds: a PSRAM heap string
//   FAKE_DRAM    0x3FC80000, 64 KB  internal RAM: stack and heap buffers, as sendPICSerial/handlePRresponse use them
// The fake .rodata bounds are RODATA_LOW and RODATA_HIGH below: the whitelist (TASK-3280.2) reads the linker symbols of the .rodata
// section on a unit, and on the host reads these two constants through the stub block marked BOUNDS.
//
// Output, one line per case: "<NAME> ok" or "<NAME> FAIL <what>".
//   SETUP_*         the harness is sound (fake map, token branch)
//   CONTROL_*       the scan sees text that must stay (literal text, a fixed-shape answer); they pass today and after the whitelist
//   *_HANDLED       text that lives in RAM (or in the PSRAM-like range) is not in the recording AND the loss is visible: either the item
//                   was counted as lost (remoteTelemetryDroppedItems) or a literal neighbour of the same line or event is still there
//                   (the RAM part became the marker). A silent drop satisfies neither and fails. FAIL today, green after TASK-3280.2.
// Both ways of handling RAM text pass the same predicate, so TASK-3280.2 may pick the marker (Q1, Q5 of the design) or a counted drop
// per scenario without editing an expectation.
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
#include "RemoteTelemetryPolicy.h"   // rtel::Slot and stageFree, used by remoteTelemetryCloseLocked()
#include "RemoteTelemetryTee.h"
#include "localRecording.h"

#define HAS_REMOTE_TELEMETRY 1
#define PSTR(x) x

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
static const char *inPsram(const char *s) { return put(g_psram, g_psramUsed, s); }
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
static inline bool remoteTelemetryMuted() { return false; }   // the mute has its own test (test_remote_telemetry_bridge_mute_real.py)

static rtel::Recorder g_rec;
#define remoteTelemetry g_rec
static const int REMOTE_TELEMETRY_SLOTS = 128;
static uint8_t remoteTelemetryStageBuf[rtel::REC_MAX_BYTES];
static rtel::Slot remoteTelemetryStage[1] = {{remoteTelemetryStageBuf}};   // the staging slot remoteTelemetryCloseLocked() closes into (ADR-315 decision 2)
static int remoteTelemetryStageCount = 1;
static uint32_t remoteTelemetryRecordLossPending = 0;
static uint32_t remoteTelemetryEvictedRecords = 0;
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
#define SAT_BLE_MAX_ROSTER 8   // SATtypes.h; the known BLE sensors are words of the filter (TASK-3793), none here
static int DallasrealDeviceCount = 0; static struct { uint8_t addr[8]; } DallasrealDevice[16];   // TASK-3820: the wired sensors, none here
static struct { struct { char sBleMAC[18], sBleMac[SAT_BLE_MAX_ROSTER][18]; } sat; } settings;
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
static bool recorded(const char *needle) { closeRecord(); return g_closed.find(needle) != std::string::npos; }
// RAM-origin text must be absent from the record and its loss must be visible: counted, or a literal neighbour still present.
static bool handled(const char *sentinel, const char *neighbour, char *why, size_t whySize) {
  closeRecord();
  if (g_closed.find(sentinel) != std::string::npos) { snprintf(why, whySize, "the RAM text is stored in the recording as it is"); return false; }
  if (remoteTelemetryDroppedItems >= 1 || g_closed.find(neighbour) != std::string::npos) return true;
  snprintf(why, whySize, "the RAM text is gone but nothing shows it: no lost item counted and the literal neighbour is gone too (a silent drop)");
  return false;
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

static const char SENT_RAM[] = "QZ7RAMSENTINEL", SENT_PSRAM[] = "QZ7PSRAMSENTINEL", SENT_TEE[] = "QZ7TEESENTINEL", SENT_TEE_PS[] = "QZ7TEEPSRAMSENTINEL";
static const char SENT_ANS[] = "QZ7ANSWERSENTINEL", SENT_CMD[] = "QZ7COMMANDSENTINEL";

int main() {
  g_rodata = place(0x3C000000u, 0x100000);
  g_psram = place(PSRAM_AT, REGION);
  g_dram = place(DRAM_AT, REGION);

  // the fake bounds really separate the three regions, and the REAL window check sees the PSRAM-like range as flash (the gap U3 closes)
  report("SETUP_WINDOW_SEES_PSRAM_AS_FLASH", remoteTelemetryInFlash(g_psram) && remoteTelemetryInFlash(g_rodata) && !remoteTelemetryInFlash(g_dram),
         "the window check must accept the rodata and the PSRAM-like range and refuse the RAM range");
  report("SETUP_PSRAM_OUTSIDE_RODATA_BOUNDS", (uintptr_t)g_psram >= RODATA_HIGH && (uintptr_t)g_rodata >= RODATA_LOW && (uintptr_t)g_rodata < RODATA_HIGH,
         "the PSRAM-like region must lie outside the fake .rodata bounds");

  // ---- T1: token lines (remoteTelemetryPrintf) ----------------------------------------------------------------------------------
  // the OTGW-Core.ino:1528 shape: handlePRresponse prints the PIC answer from a RAM buffer through %s; a second %s argument lives in
  // .rodata and is the literal neighbour that shows the line was not lost silently
  char why[200];
  reset();
  {
    const char *fmt = inRodata("handlePRresponse: PR=%c updated to [%s] source [%s]\r\n"), *fn = inRodata("handlePRresponse");
    char *ram = (char *)inDram(SENT_RAM);
    dbgLine(fn, 1528, fmt, 'A', ram, inRodata("NBRLITERALARG"));
    why[0] = 0;
    const bool ok = handled(SENT_RAM, "NBRLITERALARG", why, sizeof why);
    // a token line stores the format ADDRESS and the arguments, not the literal text around them (that comes from the firmware image);
    // the raw branch stores the whole printed line. No literal text in the record means this line took the token branch.
    report("SETUP_T1_TAKES_THE_TOKEN_BRANCH", g_closed.find("updated to [") == std::string::npos,
           "the literal text of the format is in the record: the line went through the raw branch, not the token branch");
    report("T1_RAM_STRING_HANDLED", ok, why);
  }
  reset();
  {
    const char *fmt = inRodata("handlePRresponse: PR=%c updated to [%s] source [%s]\r\n"), *fn = inRodata("handlePRresponse");
    char *ps = (char *)inPsram(SENT_PSRAM);   // inside the 16 MB window, outside the .rodata bounds: the window check takes it for a literal
    dbgLine(fn, 1528, fmt, 'A', ps, inRodata("NBRLITERALARG"));
    why[0] = 0;
    const bool ok = handled(SENT_PSRAM, "NBRLITERALARG", why, sizeof why);
    report("T1_PSRAM_RANGE_STRING_HANDLED", ok, why);
  }
  reset();
  {
    const char *fmt = inRodata("mode is [%s]\r\n"), *fn = inRodata("setMode");
    dbgLine(fn, 77, fmt, inRodata("KEEPLITERALARG"));
    report("CONTROL_T1_FLASH_LITERAL_ARG_KEPT", recorded("KEEPLITERALARG"), "a %s argument that lives in .rodata must stay in the recording");
  }

  // ---- T3: tee bytes, one write(buf,size) per segment, as Print hands them over ----------------------------------------------------
  reset();
  {
    teeWrite(inRodata("Connected to "));        // an F() literal: the original flash pointer reaches write(buf,size)
    teeWrite(inDram(SENT_TEE));                 // a RAM buffer (what Print::print(const char*) of a stack or heap string does)
    teeWrite(inRodata("\r\n"));
    why[0] = 0;
    report("T3_RAM_SEGMENT_HANDLED", handled(SENT_TEE, "Connected to", why, sizeof why), why);
  }
  reset();
  {
    teeWrite(inRodata("Connected to "));
    teeWrite(inPsram(SENT_TEE_PS));
    teeWrite(inRodata("\r\n"));
    why[0] = 0;
    report("T3_PSRAM_RANGE_SEGMENT_HANDLED", handled(SENT_TEE_PS, "Connected to", why, sizeof why), why);
  }
  reset();
  {
    teeWrite(inRodata("KEEPLITERALSEGMENT"));
    teeWrite(inDram(SENT_TEE));
    teeWrite(inRodata("\r\n"));
    report("CONTROL_T3_FLASH_LITERAL_SEGMENT_KEPT", recorded("KEEPLITERALSEGMENT"),
           "an F() literal segment must stay in the recording, also when another segment of the same line lives in RAM");
  }

  // ---- T4: text events (remoteTelemetryEvText through the three public functions) ----------------------------------------------------
  reset();
  {
    char *ans = (char *)inDram("PR: B=6.4");                       // a fixed shape: register letter, equals sign, number with a dot
    remoteTelemetryEvResponse(ans, strlen(ans));
    report("CONTROL_T4_VALID_PR_ANSWER_KEPT", recorded("PR: B=6.4"), "a valid PR answer must stay in the recording");
  }
  reset();
  {
    char *ans = (char *)inDram("CS: 45.5");
    remoteTelemetryEvResponse(ans, strlen(ans));
    report("CONTROL_T4_VALID_CS_ANSWER_KEPT", recorded("CS: 45.5"), "a valid CS answer must stay in the recording");
  }
  reset();
  {
    std::string t = std::string("PR: B=") + SENT_ANS;               // an answer that does not fit the PR shape
    char *ans = (char *)inDram(t.c_str());
    remoteTelemetryEvResponse(ans, strlen(ans));
    why[0] = 0;
    report("T4_INVALID_PR_ANSWER_HANDLED", handled(SENT_ANS, "PR: B=", why, sizeof why), why);
  }
  reset();
  {
    std::string t = std::string("TC=") + SENT_CMD;                  // an MQTT or REST command with letters where the number goes
    char *cmd = (char *)inDram(t.c_str());
    remoteTelemetryEvPicCmd(cmd, strlen(cmd));
    why[0] = 0;
    report("T4_TC_COMMAND_WITH_LETTERS_HANDLED", handled(SENT_CMD, "TC=", why, sizeof why), why);
  }
  reset();
  {
    char *cmd = (char *)inDram("TT=21.5");
    remoteTelemetryEvPicCmd(cmd, strlen(cmd));
    report("CONTROL_T4_VALID_COMMAND_KEPT", recorded("TT=21.5"), "a valid command must stay in the recording");
  }
  return 0;
}
