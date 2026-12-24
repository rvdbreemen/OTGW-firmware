#!/usr/bin/env python3
"""restSendChunked() (jsonChunked.h) writes the answer again for each piece. When a value changes in between, the client must never
get a complete answer with wrong bytes: the answer is either right, byte for byte, or broken off without the closing piece.

The real jsonChunked.h, jsonEmit.h and graphHistoryStuff.h run here; only the web server around them is a stand-in that calls the
filler as ESPAsyncWebServer 3.11.2 does (WebResponses.cpp: 0 = closing piece, RESPONSE_TRY_AGAIN = nothing sent). "The JSON can be
read" is not used as a check: an answer that moved one byte can still be valid JSON (seen on a unit: "perf_settinngs_total_ms").
OTGW_PIECE_REV=<sha> takes the headers from another revision (old code against the repair).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_published_curve import compile_cpp  # noqa: E402

REV = os.environ.get("OTGW_PIECE_REV")
HEADERS = ("jsonChunked.h", "jsonEmit.h", "graphHistoryStuff.h")

SERVER = r"""
#pragma once
#include "Arduino.h"
#include <functional>
#include <memory>
#define RESPONSE_TRY_AGAIN 0xFFFFFFFF
typedef std::function<size_t(uint8_t*, size_t, size_t)> AwsResponseFiller;
struct AsyncClient { int aborts = 0; void abort() { ++aborts; } };
struct AsyncWebServerResponse { AwsResponseFiller fill; };
struct AsyncWebServerRequest {
  AsyncClient tcp; bool gone = false; AsyncWebServerResponse resp; String path{"/api/v2/x"};
  AsyncClient* client() { return gone ? nullptr : &tcp; }
  const String& url() const { return path; }
  AsyncWebServerResponse* beginChunkedResponse(const char*, AwsResponseFiller f) { resp.fill = std::move(f); return &resp; }
  void send(AsyncWebServerResponse*) {}
};
"""

CPP = r"""
#define CONFIG_LWIP_TCP_MSS 1436   // the value of our sdkconfig; jsonChunked.h works out the smallest piece with it (TASK-3788)
#include "Arduino.h"
#include "platform.h"
#include "jsonChunked.h"
#include "graphHistoryStuff.h"
#include <string>
#include <vector>
AsyncWebServerRequest* currentRequest = nullptr;
bool g_responseSent = false;
void webApplyHeaders(AsyncWebServerResponse*) {}
static int g_noted = 0;
void webNoteShift(const char*) { ++g_noted; }
static int g_bad = 0;
static void check(bool ok, const char* what, const std::string& more = "") {
  if (!ok) { ++g_bad; if (g_bad < 40) printf("BAD %s %s\n", what, more.c_str()); }
}

struct Result { std::string body; bool complete = false; int aborts = 0, runs = 0, pieces = 0, noted = 0; size_t after = 0; };
static int g_runs = 0;
// Drives one answer; before(k) runs just before call k of the filler (0 = the first piece).
static Result drive(RestEmitFn emit, size_t first, size_t next, std::function<void(int)> before, bool gone = false) {
  AsyncWebServerRequest req; Result r; g_runs = 0; g_noted = 0;
  currentRequest = &req; g_responseSent = false;
  restSendChunked("application/json", [emit](JsonEmit& je) { ++g_runs; emit(je); });
  currentRequest = nullptr;                       // another request is being handled by the time a later piece is asked for
  req.gone = gone;
  std::vector<uint8_t> buf(next > first ? next : first);
  for (int k = 0; k < 400; ++k) {
    before(k);
    const size_t n = req.resp.fill(buf.data(), k ? next : first, r.body.size());
    if (n == RESPONSE_TRY_AGAIN) { r.after = req.resp.fill(buf.data(), next, r.body.size()); break; }
    if (n == 0) { r.complete = true; break; }
    r.body.append((const char*)buf.data(), n); ++r.pieces;
  }
  r.aborts = req.tcp.aborts; r.runs = g_runs; r.noted = g_noted;
  return r;
}

static uint32_t g_a, g_b; static float g_target; static bool g_flag; static std::string g_text;
static void answer(JsonEmit& je) {
  je.beginObject();
  je.field(F("head"), std::string(40, 'h').c_str());
  je.field(F("a"), g_a); je.field(F("target_temp"), g_target); je.field(F("flag"), g_flag); je.field(F("text"), g_text.c_str());
  je.field(F("mid"), std::string(60, 'm').c_str());
  je.field(F("b"), g_b);
  je.field(F("tail"), std::string(50, 't').c_str());
  je.endObject();
}
static void oldState() { g_a = 9; g_b = 9; g_target = 20.0f; g_flag = false; g_text = "abc"; }
static std::string whole() { return drive(answer, 4000, 4000, [](int) {}).body; }
static bool okEnd(const Result& r, const std::string& before, const std::string& after) {
  if (r.complete) return r.aborts == 0 && r.noted == 0 && (r.body == before || r.body == after);
  return r.aborts == 1 && r.noted == 1 && r.after == RESPONSE_TRY_AGAIN;       // never 0 after the break
}

int main() {
  oldState(); const std::string good = whole();
  // 1. nothing changes: right for each piece size, and the end needs no extra run
  for (size_t p = 7; p <= good.size() + 3; ++p) {
    Result r = drive(answer, p, p, [](int) {});
    check(r.complete && r.body == good && r.aborts == 0, "nothing changes");
    check(r.runs == r.pieces, "one run per piece, none for the end", std::to_string(r.runs) + " runs, " + std::to_string(r.pieces) + " pieces");
  }
  // 2. one value changes before piece k, for each piece size: longer, shorter, same length, text, all to nothing
  struct Change { const char* name; std::function<void()> from, to; };
  const std::vector<Change> changes = {
    {"9 to 10",        [] { g_a = 9; },       [] { g_a = 10; }},
    {"10 to 9",        [] { g_a = 10; },      [] { g_a = 9; }},
    {"12345 to 67890", [] { g_a = 12345; },   [] { g_a = 67890; }},
    {"late 9 to 10",   [] { g_b = 9; },       [] { g_b = 10; }},
    {"target 20 to 20.5", [] { g_target = 20.0f; }, [] { g_target = 20.5f; }},   // zeros at the end are left out (jsonEmit.h): two bytes more
    {"false to true",  [] { g_flag = false; }, [] { g_flag = true; }},
    {"text shorter",   [] { g_text = std::string(90, 'x'); }, [] { g_text = ""; }},
    {"text, one other letter", [] { g_text = "abcdef"; }, [] { g_text = "abXdef"; }},
  };
  int broken = 0, right = 0;
  for (const Change& c : changes) {
    int same = 0, off = 0, wrong = 0, valid = 0;   // valid: wrong, but as long as a right answer
    oldState(); c.from(); const std::string was = whole();
    c.to(); const std::string is = whole();
    for (size_t p = 7; p < was.size(); ++p) {
      const int last = (int)((was.size() + p - 1) / p);
      for (int k = 1; k <= last; ++k) {
        oldState(); c.from();
        Result r = drive(answer, p, p, [&](int i) { if (i == k) c.to(); });
        check(okEnd(r, was, is), c.name, "piece size " + std::to_string(p) + ", before piece " + std::to_string(k + 1) +
              (r.complete ? ", complete with wrong bytes" : ", ended in the wrong way"));
        if (k == last) check(r.complete && r.body == was, "a change after the last piece does no harm", c.name);
        if (!r.complete) { ++broken; ++off; }
        else { ++right; if (r.body == was || r.body == is) ++same; else { ++wrong; if (r.body.size() == was.size() || r.body.size() == is.size()) ++valid; } }
      }
    }
    printf("%-24s right %d, broken off %d, complete with wrong bytes %d (length of a right answer: %d)\n", c.name, same, off, wrong, valid);
  }
  check(broken > 0 && right > 0, "both ends are seen");
  // 3. the connection is gone already: no crash, and still no closing piece
  { oldState(); Result r = drive(answer, 80, 80, [](int i) { if (i == 1) g_a = 10; }, true); check(!r.complete && r.after == RESPONSE_TRY_AGAIN, "client gone"); }
  // 4. graph history: new samples during the answer, up to the margin, never break it off
  for (int extra = 1; extra <= GRAPH_HIST_MARGIN; ++extra) {
    std::vector<GraphHistSlot> mem(GRAPH_HIST_SMALL_SLOTS); GraphHistRing ring; GraphHistClock clk;
    graphHistInit(ring, clk, mem.data(), GRAPH_HIST_SMALL_SLOTS, GRAPH_HIST_SMALL_INTERVAL_S);
    GraphHistSlot v = graphHistEmptySlot();
    for (int i = 0; i < 300; ++i) { v.flow = (int16_t)(200 + i); graphHistCommit(ring, clk, 1, v); }
    const GraphHistSnapshot s = graphHistMakeSnapshot(ring, clk, clk.lastCommitMs);
    auto emit = [&](JsonEmit& je) { graphHistEmitJson(je, ring, s); };
    const std::string want = drive(emit, 60000, 60000, [](int) {}).body;
    Result r = drive(emit, 700, 700, [&](int i) { if (i >= 1 && i <= extra) { v.flow = 9; graphHistCommit(ring, clk, 1, v); } });
    check(want.size() > 2100 && r.pieces >= 3, "graph history has at least three pieces", std::to_string(want.size()));
    check(r.complete && r.body == want && r.aborts == 0, "graph history with new samples", std::to_string(extra));
  }
  // 5. graph history on a full ring, more new samples than the margin: right or broken off, never complete with wrong bytes
  int histOff = 0;
  for (int extra = GRAPH_HIST_MARGIN + 1; extra <= GRAPH_HIST_MARGIN + 40; ++extra) {
    std::vector<GraphHistSlot> mem(GRAPH_HIST_SMALL_SLOTS); GraphHistRing ring; GraphHistClock clk;
    graphHistInit(ring, clk, mem.data(), GRAPH_HIST_SMALL_SLOTS, GRAPH_HIST_SMALL_INTERVAL_S);
    GraphHistSlot v = graphHistEmptySlot();
    for (int i = 0; i < GRAPH_HIST_SMALL_SLOTS + 50; ++i) { v.flow = (int16_t)(200 + i % 300); graphHistCommit(ring, clk, 1, v); }
    const GraphHistSnapshot s = graphHistMakeSnapshot(ring, clk, clk.lastCommitMs, 7UL * 86400UL);
    auto emit = [&](JsonEmit& je) { graphHistEmitJson(je, ring, s); };
    const std::string want = drive(emit, 400000, 400000, [](int) {}).body;
    Result r = drive(emit, 700, 700, [&](int i) { if (i == 1) for (int n = 0; n < extra; ++n) { v.flow = 9; graphHistCommit(ring, clk, 1, v); } });
    check(okEnd(r, want, want), "graph history past the margin", std::to_string(extra) + (r.complete ? ", complete with wrong bytes" : ""));
    if (!r.complete) ++histOff;
  }
  check(histOff > 0, "graph history past the margin is broken off at least once");
  printf("graph history past the margin: broken off %d of 40\n", histOff);
  printf("right %d, broken off %d, bad %d\n", right, broken, g_bad);
  return g_bad ? 1 : 0;
}
"""


def header(name):
    path = f"src/OTGW-firmware/{name}"
    if REV is None:
        return (HERE.parent / path).read_text(encoding="utf-8")
    return subprocess.run(["git", "-C", str(HERE.parent), "show", f"{REV}:{path}"], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout


class PieceCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        t = Path(cls.tmp.name)
        for f in (HERE / "stubs").glob("*.h"):
            shutil.copy(f, t / f.name)
        for n in HEADERS:
            (t / n).write_text(re.sub(r"#include\s*<(Arduino|platform|ESPAsyncWebServer)\.h>", r'#include "\1.h"', header(n)), encoding="utf-8")
        (t / "ESPAsyncWebServer.h").write_text(SERVER, encoding="utf-8")
        (t / "t.cpp").write_text(CPP, encoding="utf-8")
        cls.exe = compile_cpp(t / "t.cpp", t / "t.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def test_an_answer_is_right_or_broken_off(self):
        r = subprocess.run([str(self.exe)], capture_output=True, text=True, timeout=120)
        print(r.stdout[-5000:])
        self.assertEqual(r.returncode, 0, r.stdout[-5000:] + r.stderr[-1000:])


if __name__ == "__main__":
    unittest.main(verbosity=2)
