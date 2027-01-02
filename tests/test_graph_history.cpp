// TASK-1296 - device-side Monitor graph history.
//
// Includes the REAL src/OTGW-firmware/graphHistoryStuff.h and the REAL
// src/OTGW-firmware/jsonEmit.h (only Arduino.h / platform.h are stubbed, see
// tests/stubs). The same checks run for BOTH ring configurations the firmware uses:
//   small (no PSRAM): 126 slots of 30 s,  120 emitted = 1 h
//   large (PSRAM):    5046 slots of 120 s, 5040 = 7 days (TASK-1963, ADR-245); a response holds at
//                     most 1008 slots: 24 h by default (720 x 2 min), ?hours= up to 7 d thinned (1008 x 10 min)
// Covers: ring wrap, commit with gap fill, flag accumulation, encoders (rounding,
// sentinels, NaN), the emit cap, the JSON shape (exact string compare, interval_s per
// config), null for no value, the empty ring, and chunked reassembly over 1460 B windows
// the way restSendChunked does it, with commits landing between windows (the determinism
// contract and the margin: MARGIN commits identical, MARGIN+1 differs).
//
// NOT covered here: the glue in graphHistoryStuff.ino (graphHistoryTick(), sendGraphHistory(),
// the PSRAM-or-static choice in graphHistoryInit()): the presence rule (getMsgLastUpdated), the
// outside-temperature source, the flag OR from the 1 Hz tick, the mutex and the REST handler.
// Those are checked on the bench.
//
// Build (MSVC): cl /std:c++17 /EHsc /I tests\stubs /I src\OTGW-firmware tests\test_graph_history.cpp /Fe:tests\test_graph_history.exe
// Build (g++):  g++ -std=c++17 -I tests/stubs -I src/OTGW-firmware tests/test_graph_history.cpp -o tests/test_graph_history.out
// Run: exit 0 = pass.

#include "Arduino.h"
#include "jsonEmit.h"
#include "graphHistoryStuff.h"

#include <iostream>
#include <string>
#include <vector>
#include <memory>

static int g_failures = 0;
static void check(bool pass, const std::string& what) {
  std::cout << (pass ? "PASS: " : "FAIL: ") << what << "\n";
  if (!pass) g_failures++;
}

struct StringSink : Print {
  std::string s;
  size_t write(uint8_t b) override { s.push_back((char)b); return 1; }
};

// Ring plus its backing storage (a local array stands in for the static array / PSRAM block).
struct RingBox {
  std::vector<GraphHistSlot> mem;
  GraphHistRing r;
  GraphHistClock c;
  RingBox(uint16_t cap, uint16_t ivS) : mem(cap) { graphHistInit(r, c, mem.data(), cap, ivS); }
  void copyStateFrom(const RingBox& o) { mem = o.mem; r.slot = mem.data(); r.head = o.r.head; r.count = o.r.count; r.total = o.r.total; c = o.c; }
};

static GraphHistSlot slotWithFlow(int16_t flow) {
  GraphHistSlot s = graphHistEmptySlot();
  s.flow = flow;
  return s;
}

static std::string emit(const GraphHistRing& r, const GraphHistSnapshot& s) {
  StringSink out;
  JsonEmit je(out);
  graphHistEmitJson(je, r, s);
  return out.s;
}

// Tokens of "key":[...] (text, "null" kept).
static bool column(const std::string& json, const std::string& key, std::vector<std::string>& out) {
  out.clear();
  size_t p = json.find("\"" + key + "\":[");
  if (p == std::string::npos) return false;
  p += key.size() + 4;
  size_t e = json.find(']', p);
  if (e == std::string::npos) return false;
  std::string body = json.substr(p, e - p);
  size_t i = 0;
  while (i < body.size()) {
    size_t c = body.find(',', i);
    if (c == std::string::npos) c = body.size();
    out.push_back(body.substr(i, c - i));
    i = c + 1;
  }
  return true;
}

static bool numberField(const std::string& json, const std::string& key, long& v) {
  size_t p = json.find("\"" + key + "\":");
  if (p == std::string::npos) return false;
  v = std::stol(json.substr(p + key.size() + 3));
  return true;
}

// Copy of RestChunkWindow from src/OTGW-firmware/jsonChunked.h (that header needs ESPAsyncWebServer).
class RestChunkWindow : public Print {
public:
  RestChunkWindow(uint8_t* out, size_t cap, size_t winStart)
    : _out(out), _cap(cap), _start(winStart), _pos(0), _written(0) {}
  size_t write(uint8_t b) override {
    if (_pos >= _start && _written < _cap) _out[_written++] = b;
    _pos++;
    return 1;
  }
  size_t write(const uint8_t* buf, size_t size) override {
    for (size_t i = 0; i < size; ++i) {
      if (_pos >= _start && _written < _cap) _out[_written++] = buf[i];
      ++_pos;
    }
    return size;
  }
  using Print::write;
  size_t written() const { return _written; }
private:
  uint8_t* _out; size_t _cap; size_t _start; size_t _pos; size_t _written;
};

// What restSendChunked does: one window per pass, re-running the emit closure from byte 0 each
// time. between(pass) runs after each window, where the loop task could commit slots.
template <class F>
static std::string reassemble(const GraphHistRing& r, const GraphHistSnapshot& snap, F between) {
  std::string out;
  size_t index = 0;
  for (int pass = 0; pass < 1000; pass++) {
    uint8_t buf[1460];
    RestChunkWindow win(buf, sizeof(buf), index);
    JsonEmit je(win);
    graphHistEmitJson(je, r, snap);
    if (win.written() == 0) break;
    out.append((const char*)buf, win.written());
    index += win.written();
    between(pass);
  }
  return out;
}

// Minimal JSON validator for the response shape: objects, arrays, quoted keys, integers, null.
static bool jsonValue(const std::string& s, size_t& i);
static bool jsonValid(const std::string& s) { size_t i = 0; return jsonValue(s, i) && i == s.size(); }
static bool jsonValue(const std::string& s, size_t& i) {
  if (i >= s.size()) return false;
  if (s[i] == '{') {
    i++;
    if (i < s.size() && s[i] == '}') { i++; return true; }
    for (;;) {
      if (i >= s.size() || s[i] != '"') return false;
      i++;
      while (i < s.size() && s[i] != '"') i++;
      if (i >= s.size()) return false;
      i++;
      if (i >= s.size() || s[i] != ':') return false;
      i++;
      if (!jsonValue(s, i)) return false;
      if (i < s.size() && s[i] == ',') { i++; continue; }
      if (i < s.size() && s[i] == '}') { i++; return true; }
      return false;
    }
  }
  if (s[i] == '[') {
    i++;
    if (i < s.size() && s[i] == ']') { i++; return true; }
    for (;;) {
      if (!jsonValue(s, i)) return false;
      if (i < s.size() && s[i] == ',') { i++; continue; }
      if (i < s.size() && s[i] == ']') { i++; return true; }
      return false;
    }
  }
  if (s.compare(i, 4, "null") == 0) { i += 4; return true; }
  size_t st = i;
  if (s[i] == '-') i++;
  size_t d = i;
  while (i < s.size() && s[i] >= '0' && s[i] <= '9') i++;
  return i > d && i > st;
}

static void runCommon() {
  check(sizeof(GraphHistSlot) == 18, "slot is 18 bytes (TASK-3007, ADR-291: satRoom column after ADR-256's satTarget)");
  check(GRAPH_HIST_SMALL_SLOTS * sizeof(GraphHistSlot) == 2268, "small ring is 2268 B (+252 B, ADR-291)");
  check(GRAPH_HIST_LARGE_SLOTS * sizeof(GraphHistSlot) == 90828, "large ring is 90828 B (+10092 B, ADR-291)");
  check((GRAPH_HIST_SMALL_SLOTS - GRAPH_HIST_MARGIN) * GRAPH_HIST_SMALL_INTERVAL_S == 3600, "small ring emits exactly 1 h");
  check((GRAPH_HIST_LARGE_SLOTS - GRAPH_HIST_MARGIN) * GRAPH_HIST_LARGE_INTERVAL_S == 7 * 24 * 3600, "large ring holds exactly 7 days (TASK-1963)");

  // TASK-1578: a slot taken during a room dropout stores no value for the room (live-graph rule, TASK-1546).
  check(graphHistEncRoom(19.3f, true, false, 10) == 193, "room: current reading is stored");
  check(graphHistEncRoom(19.3f, true, false, 270) == 193, "room: 270 s silent is still a reading (limit is above 270 s)");
  check(graphHistEncRoom(19.3f, true, false, 271) == GRAPH_HIST_NO_TEMP, "room: MsgID 24 silent 271 s -> no value");
  check(graphHistEncRoom(19.3f, true, true, 5) == GRAPH_HIST_NO_TEMP, "room: SAT room_temp_lost -> no value even with a fresh MsgID 24");
  check(graphHistEncRoom(0.0f, false, false, 0) == GRAPH_HIST_NO_TEMP, "room: never reported -> no value");
  check(graphHistEncRoom(0.0f, true, false, 5) == 0, "room: a real 0.0 reading is not a dropout");
  {
    RingBox rb(8, 30); graphHistIntervalsDue(rb.r, rb.c, 0);
    GraphHistSlot ok = graphHistEmptySlot(); ok.room = graphHistEncRoom(20.0f, true, false, 5);
    GraphHistSlot lost = graphHistEmptySlot(); lost.room = graphHistEncRoom(20.0f, true, false, 600);
    graphHistCommit(rb.r, rb.c, graphHistIntervalsDue(rb.r, rb.c, 30000), ok);
    graphHistCommit(rb.r, rb.c, graphHistIntervalsDue(rb.r, rb.c, 60000), lost);
    GraphHistSnapshot sn = graphHistMakeSnapshot(rb.r, rb.c, rb.c.lastCommitMs);
    std::vector<std::string> col;
    check(column(emit(rb.r, sn), "room", col) && col.size() == 2 && col[0] == "200" && col[1] == "null", "GET history: room 200 then null for the dropout slot");
  }

  check(graphHistEncTemp(21.54f, true) == 215, "21.54 -> 215");
  check(graphHistEncTemp(21.56f, true) == 216, "21.56 -> 216");
  check(graphHistEncTemp(-3.26f, true) == -33, "-3.26 -> -33 (round half away from zero)");
  check(graphHistEncTemp(0.0f, true) == 0, "0.0 -> 0 (a real zero is not 'no value')");
  check(graphHistEncTemp(50.0f, false) == GRAPH_HIST_NO_TEMP, "not present -> no value");
  check(graphHistEncTemp(NAN, true) == GRAPH_HIST_NO_TEMP, "NaN -> no value");
  check(graphHistEncTemp(INFINITY, true) == GRAPH_HIST_NO_TEMP, "Inf -> no value");
  check(graphHistEncTemp(5000.0f, true) == 32767, "huge value clamps high");
  check(graphHistEncTemp(-5000.0f, true) == -32767, "huge negative clamps above the sentinel");
  check(graphHistEncMod(37.4f, true) == 37, "mod 37.4 -> 37");
  check(graphHistEncMod(37.6f, true) == 38, "mod 37.6 -> 38");
  // TASK-4074: what the boiler sends stays, also outside 0..100
  check(graphHistEncMod(-100.0f, true) == -100, "mod -100 -> -100");
  check(graphHistEncMod(126.0f, true) == 126, "mod 126 -> 126");
  check(graphHistEncMod(-2.6f, true) == -3, "mod -2.6 -> -3");
  check(graphHistEncMod(0.0f, true) == 0 && graphHistEncMod(-0.3f, true) == 0 && graphHistEncMod(100.0f, true) == 100, "mod 0, -0.3 and 100");
  check(graphHistEncMod(127.99609375f, true) == 127, "the highest f8.8 value -> 127");
  check(graphHistEncMod(-128.0f, true) == -127 && GRAPH_HIST_NO_MOD != -127, "the lowest f8.8 value clamps above the sentinel");
  check(graphHistEncMod(130.0f, true) == 127 && graphHistEncMod(-120.0f, true) == -120, "mod 130 -> 127 and -120 -> -120");
  check(graphHistEncMod(NAN, true) == GRAPH_HIST_NO_MOD, "mod NaN -> no value");
  check(graphHistEncMod(10.0f, false) == GRAPH_HIST_NO_MOD, "mod not present -> no value");
  char fb[8];
  check(std::string(graphHistFmtInt(fb, 0)) == "0", "fmt 0");
  check(std::string(graphHistFmtInt(fb, -33)) == "-33", "fmt -33");
  check(std::string(graphHistFmtInt(fb, 32767)) == "32767", "fmt 32767");
  check(std::string(graphHistFmtInt(fb, -32767)) == "-32767", "fmt -32767");
}

static void runConfig(const char* name, uint16_t CAP, uint16_t IVS) {
  const std::string tag = std::string("[") + name + "] ";
  const uint32_t IV = (uint32_t)IVS * 1000UL;
  // A default response covers the whole ring minus the margin, or 24 h when the ring holds more (TASK-1963).
  const int RINGEMIT = CAP - GRAPH_HIST_MARGIN, DAYEMIT = (int)(GRAPH_HIST_DEFAULT_WINDOW_S / IVS);
  const int EMIT = RINGEMIT < DAYEMIT ? RINGEMIT : DAYEMIT;
  const bool emitsWholeRing = (EMIT == RINGEMIT);
  auto ck = [&](bool ok, const std::string& what) { check(ok, tag + what); };

  // ---- clock ------------------------------------------------------------
  {
    RingBox b(CAP, IVS); GraphHistRing& r = b.r; GraphHistClock& c = b.c;
    ck(graphHistIntervalsDue(r, c, 5000) == 0 && c.started && c.slotStartMs == 5000, "first call starts the clock");
    ck(graphHistIntervalsDue(r, c, 5000 + IV - 1) == 0, "not due before one interval");
    ck(graphHistIntervalsDue(r, c, 5000 + IV) == 1, "due at one interval");
    graphHistCommit(r, c, 1, slotWithFlow(215));
    ck(r.count == 1 && r.total == 1 && r.head == 1, "one commit pushes one slot");
    ck(c.slotStartMs == 5000 + IV && c.lastCommitMs == 5000 + IV, "slot start advances by exactly one interval");
    ck(graphHistIntervalsDue(r, c, 5000 + IV + 800) == 0, "jitter does not make the next slot due");
  }

  // ---- gap fill ---------------------------------------------------------
  {
    RingBox b(CAP, IVS); GraphHistRing& r = b.r; GraphHistClock& c = b.c;
    graphHistIntervalsDue(r, c, 0);
    graphHistCommit(r, c, graphHistIntervalsDue(r, c, IV), slotWithFlow(100));
    uint32_t late = IV + 5 * IV + 1234;           // slot started at IV, now 5 intervals + 1.2 s later
    uint32_t k = graphHistIntervalsDue(r, c, late);
    ck(k == 5, "five intervals late -> k = 5");
    graphHistCommit(r, c, k, slotWithFlow(200));
    ck(r.count == 1 + 5 && r.total == 6, "k late pushes k-1 empty slots plus the real one");
    ck(r.slot[1].flow == GRAPH_HIST_NO_TEMP && r.slot[4].flow == GRAPH_HIST_NO_TEMP &&
       r.slot[1].mod == GRAPH_HIST_NO_MOD && r.slot[1].flags == 0, "gap slots hold no values and no flags");
    ck(r.slot[5].flow == 200, "real slot is last");
    ck(c.slotStartMs == 6 * IV, "slot start advanced by k intervals (no drift)");
    uint32_t k2 = graphHistIntervalsDue(r, c, c.slotStartMs + ((uint32_t)CAP + 100UL) * IV);   // longer than the ring
    graphHistCommit(r, c, k2, slotWithFlow(300));
    ck(r.count == CAP, "huge gap fills at most the ring");
    ck(r.slot[(r.head + CAP - 1) % CAP].flow == 300, "real slot still newest after a capped gap");
    ck(r.total == 6 + (uint32_t)CAP + 1, "total counts the capped gap pushes plus the real slot");
  }

  // ---- flag accumulation ----------------------------------------------
  {
    RingBox b(CAP, IVS); GraphHistRing& r = b.r; GraphHistClock& c = b.c;
    graphHistIntervalsDue(r, c, 0);
    c.flagsAcc |= GRAPH_HIST_FLAG_FLAME;
    c.flagsAcc |= GRAPH_HIST_FLAG_CH;
    c.flagsAcc |= GRAPH_HIST_FLAG_FLAME;
    GraphHistSlot v = graphHistEmptySlot(); v.flags = 0xFF;   // caller flags must be ignored
    graphHistCommit(r, c, graphHistIntervalsDue(r, c, IV), v);
    ck(r.slot[0].flags == (GRAPH_HIST_FLAG_FLAME | GRAPH_HIST_FLAG_CH), "flags are the OR of the interval, not the caller value");
    ck(c.flagsAcc == 0, "accumulator resets after a commit");
    graphHistCommit(r, c, graphHistIntervalsDue(r, c, 2 * IV), graphHistEmptySlot());
    ck(r.slot[1].flags == 0, "next slot starts with clean flags");
  }

  // ---- simulation (ADR-405, TASK-3855) ----------------------------------
  {
    RingBox b(CAP, IVS); GraphHistRing& r = b.r; GraphHistClock& c = b.c;
    graphHistIntervalsDue(r, c, 0);
    c.flagsAcc |= GRAPH_HIST_ACC_SIM | GRAPH_HIST_FLAG_FLAME;   // the simulation ran ...
    c.flagsAcc |= GRAPH_HIST_FLAG_CH;                           // ... and stopped before the interval ended
    graphHistCommit(r, c, graphHistIntervalsDue(r, c, IV), slotWithFlow(400));
    ck(r.count == 1 && r.slot[0].flow == GRAPH_HIST_NO_TEMP && r.slot[0].mod == GRAPH_HIST_NO_MOD, "an interval with a simulation is an empty slot, no missing one");
    ck(r.slot[0].flags == 0, "no flame, hot water or heating flag of a simulation");
    graphHistCommit(r, c, graphHistIntervalsDue(r, c, 2 * IV), slotWithFlow(410));
    ck(r.slot[1].flow == 410, "the next interval is stored as usual");
  }

  // ---- wrap, snapshot, emit cap ----------------------------------------
  {
    RingBox b(CAP, IVS); GraphHistRing& r = b.r; GraphHistClock& c = b.c;
    graphHistIntervalsDue(r, c, 0);
    for (int i = 1; i <= CAP + 10; i++) {
      graphHistCommit(r, c, graphHistIntervalsDue(r, c, (uint32_t)i * IV), slotWithFlow((int16_t)i));
    }
    ck(r.count == CAP, "count saturates at the capacity");
    ck(r.total == (uint32_t)CAP + 10, "total keeps counting");
    ck(r.head == 10, "head wrapped");
    GraphHistSnapshot s = graphHistMakeSnapshot(r, c, c.lastCommitMs + 7777);
    ck(s.n == EMIT, "snapshot emits capacity minus the margin");
    ck(s.newestAgeMs == 7777, "newest age = now - newest slot time");
    const int newest = CAP + 10;
    const int oldest = newest - (EMIT - 1);
    ck(r.slot[s.start].flow == (int16_t)oldest, "oldest emitted slot is the EMIT-th newest");
    std::string json = emit(r, s);
    std::vector<std::string> flow;
    ck(column(json, "flow", flow) && (int)flow.size() == EMIT, "emit-cap values in the flow column");
    ck(!flow.empty() && flow.front() == std::to_string(oldest) && flow.back() == std::to_string(newest), "flow column runs oldest to newest");
    long cnt = -1; ck(numberField(json, "count", cnt) && cnt == EMIT, "count field is the emit cap");
    long ivj = -1; ck(numberField(json, "interval_s", ivj) && ivj == IVS, "interval_s is this ring's interval");
  }

  // ---- JSON shape on a small fill --------------------------------------
  {
    RingBox b(CAP, IVS); GraphHistRing& r = b.r; GraphHistClock& c = b.c;
    graphHistIntervalsDue(r, c, 1000);
    GraphHistSlot a = graphHistEmptySlot();
    a.flow = 655; a.ret = 301; a.chSet = 700; a.roomSet = 205; a.room = 198; a.outside = -35; a.mod = 42;
    c.flagsAcc = GRAPH_HIST_FLAG_FLAME | GRAPH_HIST_FLAG_CH;
    graphHistCommit(r, c, graphHistIntervalsDue(r, c, 1000 + IV), a);
    graphHistCommit(r, c, graphHistIntervalsDue(r, c, 1000 + 2 * IV), graphHistEmptySlot());
    GraphHistSnapshot s = graphHistMakeSnapshot(r, c, c.lastCommitMs + 1500);
    std::string json = emit(r, s);
    const std::string expected =
      "{\"interval_s\":" + std::to_string(IVS) + ",\"newest_age_ms\":1500,\"count\":2,\"scale\":10,"
      "\"flow\":[655,null],\"ret\":[301,null],\"chSet\":[700,null],\"roomSet\":[205,null],"
      "\"room\":[198,null],\"outside\":[-35,null],\"mod\":[42,null],"
      "\"flame\":[1,0],\"dhw_on\":[0,0],\"ch\":[1,0]}";
    ck(json == expected, "exact JSON for a two-slot ring (integers x10, null for no value, flags 0/1)");
    if (json != expected) std::cout << "  got: " << json << "\n  exp: " << expected << "\n";
    ck(json.find('.') == std::string::npos, "no floats on the wire");
  }

  // ---- a modulation outside 0..100 goes out as it came in (TASK-4074) --
  {
    RingBox b(CAP, IVS); GraphHistRing& r = b.r; GraphHistClock& c = b.c;
    graphHistIntervalsDue(r, c, 1000);
    const float mods[] = { -100.0f, 126.0f, NAN, -128.0f };
    for (uint32_t i = 0; i < 4; i++) {
      GraphHistSlot a = graphHistEmptySlot();
      a.mod = graphHistEncMod(mods[i], true);
      graphHistCommit(r, c, graphHistIntervalsDue(r, c, 1000 + (i + 1) * IV), a);
    }
    std::string json = emit(r, graphHistMakeSnapshot(r, c, c.lastCommitMs));
    ck(json.find("\"mod\":[-100,126,null,-127]") != std::string::npos, "mod -100 and 126 in the JSON, null only for no value");
    if (json.find("\"mod\":[-100,126,null,-127]") == std::string::npos) std::cout << "  got: " << json << "\n";
  }

  // ---- empty ring -----------------------------------------------------
  {
    RingBox b(CAP, IVS);
    GraphHistSnapshot s = graphHistMakeSnapshot(b.r, b.c, 123456);
    ck(s.n == 0 && s.newestAgeMs == 0, "empty ring: n = 0, age = 0");
    std::string json = emit(b.r, s);
    const std::string expected =
      "{\"interval_s\":" + std::to_string(IVS) + ",\"newest_age_ms\":0,\"count\":0,\"scale\":10,"
      "\"flow\":[],\"ret\":[],\"chSet\":[],\"roomSet\":[],\"room\":[],\"outside\":[],\"mod\":[],"
      "\"flame\":[],\"dhw_on\":[],\"ch\":[]}";
    ck(json == expected, "count 0 gives empty arrays");
    if (json != expected) std::cout << "  got: " << json << "\n";
  }

  // ---- chunked re-run determinism (restSendChunked) ---------------------
  // Every ~1460 B window re-runs the emit closure from byte 0 and keeps [index, index + 1460).
  // The loop task may push slots between two windows. Margin rule: up to GRAPH_HIST_MARGIN pushed
  // slots during one stream do not change the bytes; one more does. Full wrapped ring, mixed gap
  // and real slots.
  {
    RingBox b(CAP, IVS); GraphHistRing& r = b.r; GraphHistClock& c = b.c;
    graphHistIntervalsDue(r, c, 0);
    uint32_t now = 0;
    const int fill = CAP + 200;
    for (int i = 1; i <= fill; i++) {
      uint32_t step = (i % 17 == 0) ? 4 : 1;                 // a late tick: 3 gap slots + the real one
      now += step * IV;
      GraphHistSlot v = graphHistEmptySlot();
      v.flow = (int16_t)(300 + (i * 37) % 500);
      v.ret = (i % 11 == 0) ? GRAPH_HIST_NO_TEMP : (int16_t)(280 + i % 90);
      v.chSet = (int16_t)(500 + i % 300);
      v.roomSet = (int16_t)(200 + i % 5);
      v.room = (i % 7 == 0) ? GRAPH_HIST_NO_TEMP : (int16_t)(190 + i % 30);
      v.outside = (int16_t)(-40 + i % 60);
      v.mod = (i % 5 == 0) ? GRAPH_HIST_NO_MOD : (int8_t)(i % 101);
      c.flagsAcc = (uint8_t)(i & 7);
      graphHistCommit(r, c, graphHistIntervalsDue(r, c, now), v);
    }
    ck(r.count == CAP && r.total > CAP, "determinism fixture: ring is full and wrapped");
    int gaps = 0;
    for (int i = 0; i < CAP; i++) if (r.slot[i].flow == GRAPH_HIST_NO_TEMP && r.slot[i].mod == GRAPH_HIST_NO_MOD) gaps++;
    ck(gaps > 0 && gaps < CAP / 2, "determinism fixture mixes gap slots and real slots");

    const GraphHistSnapshot snap = graphHistMakeSnapshot(r, c, c.lastCommitMs + 4321);
    const std::string single = emit(r, snap);
    ck(jsonValid(single), "single-pass body is valid JSON");

    int burstSeed = 0;
    auto commitOne = [&]() {
      GraphHistSlot v = graphHistEmptySlot();
      v.flow = v.ret = v.chSet = v.roomSet = v.room = v.outside = (int16_t)(9000 + ++burstSeed);
      v.mod = 99;
      graphHistPush(r, v);
    };
    RingBox fresh(CAP, IVS);
    fresh.copyStateFrom(b);   // every scenario starts from the same bytes
    auto restore = [&]() { b.copyStateFrom(fresh); };

    restore();
    ck(reassemble(r, snap, [&](int) {}) == single, "windows with no commit reassemble to the single-pass body");
    if (CAP > 200) ck(single.size() > 3 * 1460, "the body spans several windows");

    bool allSame = true, allValid = true;
    for (int m = 1; m <= GRAPH_HIST_MARGIN; m++) {
      restore();
      std::string burst = reassemble(r, snap, [&](int pass) { if (pass == 0) for (int k = 0; k < m; k++) commitOne(); });
      restore();
      std::string spread = reassemble(r, snap, [&](int pass) { if (pass < m) commitOne(); });
      allSame = allSame && burst == single && spread == single;
      allValid = allValid && jsonValid(burst) && jsonValid(spread);
    }
    ck(allSame, "1..MARGIN pushed slots between windows (burst or one per window): body equals the single pass");
    ck(allValid, "and every reassembled body is valid JSON");

    const int over = GRAPH_HIST_MARGIN + 1;
    restore();
    std::string burstOver = reassemble(r, snap, [&](int pass) { if (pass == 0) for (int k = 0; k < over; k++) commitOne(); });
    restore();
    std::string spreadOver = reassemble(r, snap, [&](int pass) { if (pass < over) commitOne(); });
    // The margin only binds when the response covers the whole ring. On the 7-day ring a default
    // (24 h) response leaves thousands of older slots between the writer and the oldest emitted slot,
    // so even MARGIN+1 pushes leave the stream byte-identical (TASK-1963).
    if (!emitsWholeRing) {
      ck(burstOver == single && spreadOver == single, "24 h response on the 7-day ring: MARGIN+1 pushes leave the stream identical");
    } else {
    ck(burstOver != single, "MARGIN+1 pushed slots in a burst change the stream (pins the margin)");
    // With a short body (small ring: about 5 windows) the spread variant lands its last push after the
    // stream ended, so only the burst is pinned there; the large ring pins both.
    if (single.size() > (size_t)(over + 1) * 1460) ck(spreadOver != single, "MARGIN+1 pushed slots spread over the windows change the stream (pins the margin)");
    }
    std::cout << "  (" << name << " body " << single.size() << " bytes in " << (single.size() + 1459) / 1460 << " windows)\n";
  }

  // ---- worst-case body size -------------------------------------------
  {
    RingBox b(CAP, IVS); GraphHistRing& r = b.r; GraphHistClock& c = b.c;
    graphHistIntervalsDue(r, c, 0);
    for (int i = 1; i <= CAP; i++) {
      GraphHistSlot v = graphHistEmptySlot();
      v.flow = 655; v.ret = 301; v.chSet = 700; v.roomSet = 205; v.room = -198; v.outside = -35; v.mod = 100;
      c.flagsAcc = 7;
      graphHistCommit(r, c, graphHistIntervalsDue(r, c, (uint32_t)i * IV), v);
    }
    GraphHistSnapshot s = graphHistMakeSnapshot(r, c, c.lastCommitMs);
    std::cout << "  (" << name << " dense body = " << emit(r, s).size() << " bytes)\n";
  }
}

// TASK-1963 (ADR-245): the PSRAM ring holds 7 days; a response covers 24 h by default and up to 7 d on
// request, at most GRAPH_HIST_MAX_EMIT slots, a longer window thinned to groups aligned to the newest slot.
static void runSevenDay() {
  const uint32_t IV = GRAPH_HIST_LARGE_INTERVAL_S * 1000UL;
  RingBox rb(GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
  graphHistIntervalsDue(rb.r, rb.c, 0);
  const uint32_t N = GRAPH_HIST_LARGE_SLOTS + 20;   // fill past the capacity: the ring wraps
  for (uint32_t i = 1; i <= N; i++) {
    GraphHistSlot v = slotWithFlow((int16_t)(i % 30000));
    if (i % 5 == 3) rb.c.flagsAcc = GRAPH_HIST_FLAG_FLAME;   // one burning slot in every group of 5
    graphHistCommit(rb.r, rb.c, graphHistIntervalsDue(rb.r, rb.c, i * IV), v);
  }
  GraphHistSnapshot d = graphHistMakeSnapshot(rb.r, rb.c, rb.c.lastCommitMs);
  check(d.n == 720 && d.step == 1, "7 d ring: the default response is 720 slots of 120 s (24 h, as before)");
  GraphHistSnapshot w = graphHistMakeSnapshot(rb.r, rb.c, rb.c.lastCommitMs, 168UL * 3600UL);
  check(w.step == 5 && w.n == 1008, "7 d ring: ?hours=168 is 1008 groups of 5 slots (10 min each, Robert's A)");
  check((uint32_t)w.n * w.step * GRAPH_HIST_LARGE_INTERVAL_S == 7UL * 24 * 3600, "?hours=168 covers exactly 7 days");
  const std::string body = emit(rb.r, w);
  check(body.find("\"interval_s\":600") != std::string::npos, "thinned response reports interval_s 600");
  std::vector<std::string> flow, flame;
  check(column(body, "flow", flow) && flow.size() == 1008 && flow.back() == std::to_string(N % 30000),
        "thinned flow: 1008 values, the newest group shows the newest slot");
  check(column(body, "flame", flame) && flame.size() == 1008 && flame.front() == "1" && flame.back() == "1",
        "thinned flame: a group with one burning slot shows 1 (OR over the group)");
  GraphHistSnapshot big = graphHistMakeSnapshot(rb.r, rb.c, rb.c.lastCommitMs, 100000UL * 3600UL);
  check(big.n == w.n && big.step == w.step, "a window above 7 d is capped at 7 d");
  GraphHistSnapshot h1 = graphHistMakeSnapshot(rb.r, rb.c, rb.c.lastCommitMs, 3600UL);
  check(h1.n == 30 && h1.step == 1, "?hours=1 on the 7 d ring is 30 slots of 120 s");

  RingBox sb(GRAPH_HIST_SMALL_SLOTS, GRAPH_HIST_SMALL_INTERVAL_S);
  graphHistIntervalsDue(sb.r, sb.c, 0);
  for (uint32_t i = 1; i <= 400; i++)
    graphHistCommit(sb.r, sb.c, graphHistIntervalsDue(sb.r, sb.c, i * GRAPH_HIST_SMALL_INTERVAL_S * 1000UL), slotWithFlow(1));
  GraphHistSnapshot sd = graphHistMakeSnapshot(sb.r, sb.c, sb.c.lastCommitMs);
  GraphHistSnapshot sw = graphHistMakeSnapshot(sb.r, sb.c, sb.c.lastCommitMs, 168UL * 3600UL);
  check(sd.n == 120 && sd.step == 1 && sw.n == 120 && sw.step == 1,
        "no PSRAM: 120 slots of 30 s whatever the window (unchanged)");
}

// TASK-2018 (ADR-256): the SAT target column. The sampler writes it only while SAT is enabled; a response carries the
// satTarget array only when its window holds a SAT value, so a window without SAT keeps the body of ADR-193/245
// (the exact-JSON check in runConfig() is that guard: its slots have no SAT value).
static size_t g_bodyOff = 0, g_bodyOn = 0;
static void runSatTarget() {
  const uint32_t IV = (uint32_t)GRAPH_HIST_LARGE_INTERVAL_S * 1000UL;
  check(graphHistEmptySlot().satTarget == GRAPH_HIST_NO_TEMP, "SAT target: an empty slot has no SAT target");
  {  // two slots, the second with SAT on: column present, after outside, null for the slot without SAT
    RingBox b(GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
    graphHistIntervalsDue(b.r, b.c, 1000);
    GraphHistSlot a = graphHistEmptySlot(); a.outside = 50;
    GraphHistSlot s = graphHistEmptySlot(); s.outside = 50; s.satTarget = graphHistEncTemp(20.5f, true);
    graphHistCommit(b.r, b.c, graphHistIntervalsDue(b.r, b.c, 1000 + IV), a);
    graphHistCommit(b.r, b.c, graphHistIntervalsDue(b.r, b.c, 1000 + 2 * IV), s);
    GraphHistSnapshot sn = graphHistMakeSnapshot(b.r, b.c, b.c.lastCommitMs);
    const std::string json = emit(b.r, sn);
    std::vector<std::string> col;
    check(column(json, "satTarget", col) && col.size() == 2 && col[0] == "null" && col[1] == "205",
          "SAT target: the column holds null, then 205 for the slot with SAT on");
    check(json.find("\"outside\":[50,50],\"satTarget\":[null,205],\"mod\":") != std::string::npos,
          "SAT target: the array follows outside and precedes mod");
    check(jsonValid(json), "SAT target: the body is valid JSON");
  }
  {  // SAT values only before the served window: the array is omitted
    RingBox b(GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
    graphHistIntervalsDue(b.r, b.c, 0);
    for (uint32_t i = 1; i <= 100; i++) {
      GraphHistSlot v = slotWithFlow(400);
      if (i <= 50) v.satTarget = 210;   // SAT on during the first 50 slots (100 min), then off
      graphHistCommit(b.r, b.c, graphHistIntervalsDue(b.r, b.c, i * IV), v);
    }
    GraphHistSnapshot h1 = graphHistMakeSnapshot(b.r, b.c, b.c.lastCommitMs, 3600UL);   // the newest 30 slots
    check(emit(b.r, h1).find("satTarget") == std::string::npos, "SAT target: a window without a SAT value has no array");
    GraphHistSnapshot all = graphHistMakeSnapshot(b.r, b.c, b.c.lastCommitMs);
    std::vector<std::string> col;
    check(column(emit(b.r, all), "satTarget", col) && col.size() == 100 && col.front() == "210" && col.back() == "null",
          "SAT target: the 24 h window holds the SAT slots and the array runs oldest to newest");
  }
  {  // ?hours=168 groups of 5: the newest value of a group that is not empty, as for the other temperatures
    RingBox b(GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
    graphHistIntervalsDue(b.r, b.c, 0);
    const uint32_t N = GRAPH_HIST_LARGE_SLOTS - GRAPH_HIST_MARGIN;
    for (uint32_t i = 1; i <= N; i++) {
      GraphHistSlot v = slotWithFlow(1);
      if (i % 5 == 2) v.satTarget = (int16_t)(200 + (i / 5) % 50);   // one SAT value per group, not the newest slot
      graphHistCommit(b.r, b.c, graphHistIntervalsDue(b.r, b.c, i * IV), v);
    }
    GraphHistSnapshot w = graphHistMakeSnapshot(b.r, b.c, b.c.lastCommitMs, 168UL * 3600UL);
    std::vector<std::string> col;
    check(w.step == 5 && column(emit(b.r, w), "satTarget", col) && col.size() == 1008 &&
          col.back() == std::to_string(200 + ((N - 3) / 5) % 50),
          "SAT target: a thinned group shows its newest SAT value (1008 groups)");
  }
  {  // body size of a dense 24 h response with and without the column (ADR-256 estimate: +12 to 14 %)
    RingBox b(GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S), s(GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
    graphHistIntervalsDue(b.r, b.c, 0); graphHistIntervalsDue(s.r, s.c, 0);
    for (uint32_t i = 1; i <= 720; i++) {
      GraphHistSlot v = graphHistEmptySlot();
      v.flow = 655; v.ret = 301; v.chSet = 700; v.roomSet = 205; v.room = 198; v.outside = -35; v.mod = 42;
      graphHistCommit(b.r, b.c, graphHistIntervalsDue(b.r, b.c, i * IV), v);
      v.satTarget = 205;
      graphHistCommit(s.r, s.c, graphHistIntervalsDue(s.r, s.c, i * IV), v);
    }
    const size_t off = emit(b.r, graphHistMakeSnapshot(b.r, b.c, b.c.lastCommitMs)).size();
    const size_t on  = emit(s.r, graphHistMakeSnapshot(s.r, s.c, s.c.lastCommitMs)).size();
    g_bodyOff = off; g_bodyOn = on;   // printed at the end of main(): the runner shows the last 4000 chars
    check(on > off, "SAT target: the column adds bytes only when SAT values are in the window");
  }
}

// TASK-3007 (ADR-291): the satRoom column, the room SAT regulates on. Same rules as satTarget: the array appears only when the served
// window holds a value, no value is JSON null (never -1), a thinned group shows its newest value that is not empty, the array
// follows satTarget, and a window without SAT room values keeps the body of ADR-256 byte for byte.
static void runSatRoom() {
  const uint32_t IV = (uint32_t)GRAPH_HIST_LARGE_INTERVAL_S * 1000UL;
  check(graphHistEmptySlot().satRoom == GRAPH_HIST_NO_TEMP, "SAT room: an empty slot has no SAT room");
  {  // two slots, the second with SAT room: column present right after satTarget, null for the slot without
    RingBox b(GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
    graphHistIntervalsDue(b.r, b.c, 1000);
    GraphHistSlot a = graphHistEmptySlot(); a.outside = 50;
    GraphHistSlot s = graphHistEmptySlot(); s.outside = 50; s.satTarget = 210; s.satRoom = graphHistEncTemp(19.8f, true);
    graphHistCommit(b.r, b.c, graphHistIntervalsDue(b.r, b.c, 1000 + IV), a);
    graphHistCommit(b.r, b.c, graphHistIntervalsDue(b.r, b.c, 1000 + 2 * IV), s);
    GraphHistSnapshot sn = graphHistMakeSnapshot(b.r, b.c, b.c.lastCommitMs);
    const std::string json = emit(b.r, sn);
    std::vector<std::string> col;
    check(column(json, "satRoom", col) && col.size() == 2 && col[0] == "null" && col[1] == "198",
          "SAT room: the column holds null, then 198 for the slot with a SAT room");
    check(json.find("\"satTarget\":[null,210],\"satRoom\":[null,198],\"mod\":") != std::string::npos,
          "SAT room: the array follows satTarget and precedes mod");
    check(jsonValid(json), "SAT room: the body is valid JSON");
  }
  {  // satTarget present but no SAT room value in the window (room lost all the time): no satRoom array
    RingBox b(GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
    graphHistIntervalsDue(b.r, b.c, 0);
    for (uint32_t i = 1; i <= 10; i++) {
      GraphHistSlot v = slotWithFlow(400); v.satTarget = 210;
      graphHistCommit(b.r, b.c, graphHistIntervalsDue(b.r, b.c, i * IV), v);
    }
    const std::string json = emit(b.r, graphHistMakeSnapshot(b.r, b.c, b.c.lastCommitMs));
    check(json.find("satTarget") != std::string::npos && json.find("satRoom") == std::string::npos,
          "SAT room: a window without a SAT room value has no satRoom array (body as ADR-256)");
  }
  {  // SAT room values only before the served window: the array is omitted for the short window, present for the long one
    RingBox b(GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
    graphHistIntervalsDue(b.r, b.c, 0);
    for (uint32_t i = 1; i <= 100; i++) {
      GraphHistSlot v = slotWithFlow(400);
      if (i <= 50) v.satRoom = 205;
      graphHistCommit(b.r, b.c, graphHistIntervalsDue(b.r, b.c, i * IV), v);
    }
    GraphHistSnapshot h1 = graphHistMakeSnapshot(b.r, b.c, b.c.lastCommitMs, 3600UL);
    check(emit(b.r, h1).find("satRoom") == std::string::npos, "SAT room: a short window without a value has no array");
    std::vector<std::string> col;
    check(column(emit(b.r, graphHistMakeSnapshot(b.r, b.c, b.c.lastCommitMs)), "satRoom", col) && col.size() == 100 &&
          col.front() == "205" && col.back() == "null", "SAT room: the 24 h window holds the values oldest to newest");
  }
  {  // ?hours=168 groups of 5: the newest value of a group that is not empty
    RingBox b(GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
    graphHistIntervalsDue(b.r, b.c, 0);
    const uint32_t N = GRAPH_HIST_LARGE_SLOTS - GRAPH_HIST_MARGIN;
    for (uint32_t i = 1; i <= N; i++) {
      GraphHistSlot v = slotWithFlow(1);
      if (i % 5 == 2) v.satRoom = (int16_t)(190 + (i / 5) % 50);
      graphHistCommit(b.r, b.c, graphHistIntervalsDue(b.r, b.c, i * IV), v);
    }
    GraphHistSnapshot w = graphHistMakeSnapshot(b.r, b.c, b.c.lastCommitMs, 168UL * 3600UL);
    std::vector<std::string> col;
    check(w.step == 5 && column(emit(b.r, w), "satRoom", col) && col.size() == 1008 &&
          col.back() == std::to_string(190 + ((N - 3) / 5) % 50),
          "SAT room: a thinned group shows its newest SAT room value (1008 groups)");
  }
}

int main() {
  runCommon();
  runSatTarget();
  runSatRoom();
  runSevenDay();
  runConfig("small 126x30s", GRAPH_HIST_SMALL_SLOTS, GRAPH_HIST_SMALL_INTERVAL_S);
  runConfig("large 5046x120s", GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
  if (g_bodyOff) std::cout << "INFO: dense 24 h body without SAT " << g_bodyOff << " B, with SAT " << g_bodyOn
                           << " B (+" << (double)(g_bodyOn - g_bodyOff) * 100.0 / g_bodyOff
                           << " %), formatting work ratio (square rule) "
                           << (double)g_bodyOn * g_bodyOn / ((double)g_bodyOff * g_bodyOff) << "\n";
  std::cout << (g_failures ? "=== FAILED ===\n" : "=== ALL TESTS PASSED ===\n") << "failures=" << g_failures << "\n";
  return g_failures ? 1 : 0;
}
