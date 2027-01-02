#!/usr/bin/env python3
"""TASK-3710 AC4: an answer that goes out in pieces, on a gateway that runs out of memory halfway.

Five answers are written again for each piece (restSendChunked(), jsonChunked.h): settings, device/info, sat/status, debug and the graph
history. The browser must get the complete answer or see that it is broken off, so that the page asks again. It must never get the
closing piece, which says "this is all", after content that is not the answer.

REAL code runs: restSendChunked() with jsonChunked.h and jsonEmit.h, the first lines of the settings answer (restAPI.ino, up to and
including the WiFi name) and the library's sending code with the core's cbuf.cpp, in the harness of test_rest_otmonitor_stream.py. Fake
are the heap (every allocation is counted and can be refused), the header text, the TCP client, and the other settings.

Three answers of about 8 KB:
  * settings: the WiFi name comes from WiFi.SSID(), a String. A name of 15 characters or more needs memory, and without it the String is
              empty (WString.cpp copy() and invalidate()). Before 6af51f1ec the name was read again for each piece: one refusal halfway
              shifted all that followed. Now it is read once, before the first piece;
  * reads:    a value that needs memory for each piece, as no answer does today. It stands for the next mistake: the check in
              RestPieces::fill() has to break the answer off;
  * snapshot: all values are taken before the first piece, as the other four answers do.

Each is sent with one refused allocation, for every allocation there is, and with all allocations refused from a certain one on, for
good or until a later round, with three sizes of the TCP window.

Red on 914e28fa8 (the parent of 6af51f1ec): settings and reads. The snapshot answer is green there as well: when the library gets no send
buffer it writes no closing piece, old or new. That part had no fault to repair.

Not judged, only printed (start=): no memory for the answer object itself. restSendChunked() does not catch that (TASK-3226).
What the page does with a broken answer is in tests/webui/rest-broken-body-3710.test.mjs. Not reached: lwIP, the real heap, a browser.

OTGW_SRC_DIR=<dir> tests other firmware sources, OTGW_ESPASYNCWS_DIR=<dir> names the library source directory. A skip is no evidence.

Run: python tests/test_rest_pieces_no_memory_3710.py
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402
import test_rest_cut_answer_3710 as cut  # noqa: E402
import test_rest_otmonitor_stream as stream  # noqa: E402

SRC, REPO, read, function = cut.SRC, cut.REPO, cut.read, cut.function
WIFI_NAME = "network-of-22-letters."      # longer than the 14 characters that fit in a String without memory

SCENES = r"""
static const char* const WIFI_NAME_TEXT = WIFI_NAME;
struct { String SSID() const { return String(WIFI_NAME_TEXT); } } WiFi;
#define CSTR(x) (x)
static size_t host_strlcpy(char* d, const char* s, size_t n) { if (n) snprintf(d, n, "%s", s); return strlen(s); }
#define strlcpy host_strlcpy
static int strcasecmp_P(const char*, const char*) { return 1; }      // only for the answer of one setting (TASK-3023)
static void filler(JsonEmit& je) {        // the other settings: fixed text, about 8 KB
  for (int i = 0; i < 110; i++) {
    char k[24]; snprintf(k, sizeof(k), "setting_%03d", i);
    je.beginObject(k); je.field(F("value"), "a fixed value"); je.field(F("type"), "s"); je.field(F("maxlen"), (int32_t)(100 + i)); je.endObject();
  }
}
#include "settings_head.inc"              // sendSettingsHead(): the real lines
static void sendReads() {
  restSendChunked("application/json", [](JsonEmit& je) {
    je.beginObject(); je.beginObject(F("settings"));
    { const String name = WiFi.SSID(); je.field(F("ssid"), name.c_str()); }
    filler(je);
    je.endObject(); je.endObject();
  });
}
static void sendSnapshot() {
  struct Snap { char name[33]; };
  auto snap = std::make_shared<Snap>();
  strlcpy(snap->name, WIFI_NAME_TEXT, sizeof(snap->name));
  restSendChunked("application/json", [snap](JsonEmit& je) {
    je.beginObject(); je.beginObject(F("settings"));
    je.field(F("ssid"), snap->name);
    filler(je);
    je.endObject(); je.endObject();
  });
}
static void (*g_handler)() = nullptr;
"""

MAIN = r"""
static int g_backAt = -1;
static void memoryBack(int round) { if (round == g_backAt) g_mode = NONE; }
static std::string without(std::string s, const char* what) { const size_t p = s.find(what); if (p != std::string::npos) s.erase(p, strlen(what)); return s; }

struct Tally { long runs = 0, complete = 0, noname = 0, cut200 = 0, broken = 0, bad = 0, start = 0, library = 0, shifts = 0, recovered = 0; char first[200] = ""; };
static void judge(Tally& t, Out o, const std::string& full, const std::string& noname, const char* mode, size_t k, size_t win) {
  t.runs++;
#if HAS_CHECK
  t.shifts += state.heapdiag.iWebShiftCount;
#endif
  if (o.threw) { t.start++; return; }         // no memory for the answer object (TASK-3226)
  if (o.libThrew) { t.library++; return; }    // the library adds headers after the handler and catches nothing: every answer has that
  bool whole; const std::string b = decode(o, whole);
  const char* what = nullptr;
  if (whole && b == full) { t.complete++; if (g_backAt >= 0) t.recovered++; }
  else if (whole && b == noname) t.noname++;  // valid and complete; only the name is empty
  else if (whole) { t.cut200++; what = "closing piece after wrong content"; }
  else if ((o.aborted || o.timedOut) && !o.live) t.broken++;
  else { t.bad++; what = "not complete, and the connection does not end or memory stays in use"; }
  if (what && !t.first[0]) snprintf(t.first, sizeof(t.first), "%s k=%zu back=%d window=%zu: %s, %zu of %zu B", mode, k, g_backAt, win, what, b.size(), full.size());
}
static void sweep(const char* name, void (*h)()) {
  g_handler = h; g_mode = NONE; g_backAt = -1;
  Out ref = run(5760); bool whole; const std::string full = decode(ref, whole), noname = without(full, WIFI_NAME_TEXT);
  printf("REF %s whole=%d pieces=%d live=%ld body=%s\n", name, (int)whole, ref.pieces, ref.live, full.c_str());
  Tally one, from;
  for (size_t win : {(size_t)2900, (size_t)4000, (size_t)5760}) {
    for (size_t k = 1; k < 2000; k++) { g_backAt = -1; g_mode = ONE; g_k = k; g_hit = false; Out o = run(win); g_mode = NONE; if (!g_hit) break; judge(one, o, full, noname, "one", k, win); }
    for (size_t k = 1; k < 2000; k++) {
      g_backAt = -1; g_mode = FROM; g_k = k; g_hit = false; Out o = run(win); g_mode = NONE; if (!g_hit) break; judge(from, o, full, noname, "from", k, win);
      for (g_backAt = 0; g_backAt < 10; g_backAt++) { g_mode = FROM; g_k = k; g_hit = false; Out d = run(win, memoryBack); g_mode = NONE; if (g_hit) judge(from, d, full, noname, "from", k, win); }
    }
  }
  for (const Tally* t : {&one, &from})
    printf("%s %s runs=%ld complete=%ld noname=%ld cut200=%ld broken=%ld bad=%ld start=%ld library=%ld shifts=%ld recovered=%ld first=%s\n", t == &one ? "ONE" : "FROM", name,
           t->runs, t->complete, t->noname, t->cut200, t->broken, t->bad, t->start, t->library, t->shifts, t->recovered, t->first);
}
int main() {
  sweep("settings", sendSettingsHead);
  sweep("reads", sendReads);
  sweep("snapshot", sendSnapshot);
  return 0;
}
"""


def once(text, old, new, what):
    if text.count(old) != 1:
        raise AssertionError(f"{what}: expected one time, found {text.count(old)}: {old}")
    return text.replace(old, new)


def settings_head(rest):
    """The settings answer from its first line up to the WiFi name, then the fixed settings and the end."""
    body = function(rest, "void sendDeviceSettings()\n{")
    call = "    emitDeviceSettings(je, live.get(), nullptr);\n"
    if call in body:                                                                           # TASK-3023: the list is a function of its own
        lines = function(rest, "static void emitDeviceSettings(JsonEmit& je, const struct DeviceSettingsLive* live, const char* only)\n{")
        body = body.replace(call, "    const char* only = nullptr;\n" + lines[lines.index("{\n") + 2:lines.rindex("}")])
    live = "  auto live = std::make_shared<const DeviceSettingsLive>();\n"
    b = body.index(live) if live in body else body.index('  restSendChunked("application/json", [](JsonEmit& je) {')
    m = re.search(r'^.*addStr\(F\("ssid"\).*\n', body[b:], re.M)
    if m is None:
        raise AssertionError("the settings answer has no line for the WiFi name")
    out = ""
    if live in body:
        s = rest.index("struct SsidText {")
        name = rest[s:rest.index("\n};", s) + 4]
        s = rest.index("struct DeviceSettingsLive {")
        if "  const SsidText ssid;\n" not in rest[s:rest.index("\n};", s)]:
            raise AssertionError("DeviceSettingsLive has no SsidText ssid")
        out = name + "struct DeviceSettingsLive {\n  const SsidText ssid;\n};\n"      # its other members are settings, not under test
    return out + "static void sendSettingsHead()\n{\n" + body[b:b + m.end()] + "    filler(je);\n    je.endObject();\n    je.endObject();\n  });\n}\n"


def has_check():
    return "sameStart" in read(SRC / "jsonChunked.h")


def build_and_run(chunked=None, head=None):
    """Compiles the harness with the sources of SRC, or with a changed jsonChunked.h or settings head, and gives the printed text."""
    lib, core = cut.find_lib(), cut.find_cbuf()
    if lib is None or core is None:
        raise unittest.SkipTest("needs the ESPAsyncWebServer source and the ESP32 core (one firmware build)")
    rest = read(SRC / "restAPI.ino")
    heap = cut.HARNESS[:cut.HARNESS.index("// ---- the library's response classes")]
    for a, b in (("static long g_live = 0;", "static long g_live = 0; static size_t g_bytes = 0, g_peak = 0; static uint32_t g_ms = 0;"),
                 ("if (h->mine) g_live++; return h + 1;", "h->pad = n; if (h->mine) { g_live++; g_bytes += n; if (g_bytes > g_peak) g_peak = g_bytes; } return h + 1;"),
                 ("if (h->mine) g_live--; std::free(h);", "if (h->mine) { g_live--; g_bytes -= h->pad; } std::free(h);")):
        heap = once(heap, a, b, "the heap of the 3710 harness")
    h = stream.HARNESS
    base = h[:h.index("// ---- the values ---")]
    base = once(base, "  AsyncWebServerResponse* resp = nullptr; Client c; bool sent = false;\n",
                '  AsyncWebServerResponse* resp = nullptr; Client c; bool sent = false; String _url = "/api/v2/x";\n  const String& url() const { return _url; }\n', "the request")
    base = once(base, "struct { struct { bool bEnabled = false; } s0;", 'struct { char sHostname[33] = "OTGW"; struct { bool bEnabled = false; } s0;', "the settings")
    runner = h[h.index("struct Out {"):h.index("static void show(const char* name, Out o) {")]
    runner = once(runner, "sendOTmonitorV2();", "g_handler();", "the handler call")
    decl, slices = stream.library_parts(lib)
    parts = [f"#define HAS_CHECK {int(has_check())}\n#define WIFI_NAME {json.dumps(WIFI_NAME)}\n", heap, stream.LIB_CLASSES, base,
             '#include "jsonChunked.h"          // the real firmware file\n', function(rest, "void webNoteShift(", optional=True),
             "static int g_locks = 0, g_held = 0;\n", SCENES, runner, MAIN]
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        fake = REPO / "test" / "host" / "fake_rtos"
        (d / "freertos").mkdir()
        for f in ("FreeRTOS.h", "ringbuf.h", "semphr.h"):
            (d / "freertos" / f).write_text(read(fake / "freertos" / f), encoding="utf-8")
        files = {"sdkconfig.h": read(fake / "sdkconfig.h"), "esp32-hal-log.h": cut.FAKE_LOG_H, "platform.h": "#pragma once\n", "Arduino.h": cut.ARDUINO_H,
                 "ESPAsyncWebServer.h": "#pragma once\n", "cbuf.cpp": read(core / "cbuf.cpp"), "cbuf.h": read(core / "cbuf.h"),
                 "jsonEmit.h": read(SRC / "jsonEmit.h"), "restGateDiag.h": read(SRC / "restGateDiag.h"),
                 "jsonChunked.h": chunked or read(SRC / "jsonChunked.h"), "settings_head.inc": head or settings_head(rest),
                 "heap_diag.inc": cut.heap_diag_struct(), "lib_impl.inc": decl, "lib_slices.inc": slices, "fw_slices.inc": cut.firmware_slices(),
                 "t.cpp": "\n".join(parts)}
        for name, text in files.items():
            (d / name).write_text(text, encoding="utf-8")
        exe = hostcc.compile_cpp(d / "t.cpp", d / "t.exe", gcc_flags=("-O1", "-w", "-I", str(d)), cl_flags=("/w", "/I.", "/utf-8"), tail=20000)
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        r = subprocess.run([str(exe)], capture_output=True, timeout=300)
    out = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
    if r.returncode != 0:
        raise AssertionError(f"harness ended with {r.returncode}: {r.stderr.decode('utf-8', 'replace')[-500:]}\n{out[-500:]}")
    return out


def numbers(out, mode, scene):
    m = re.search(rf"^{mode} {scene} (.*?) first=(.*)$", out, re.M)
    if m is None:
        raise AssertionError(f"no line {mode} {scene}")
    return dict({k: int(v) for k, v in (x.split("=") for x in m.group(1).split())}, first=m.group(2))


class PiecesWithoutMemory(unittest.TestCase):
    out = None

    @classmethod
    def setUpClass(cls):
        cls.out = build_and_run()
        print("\n".join(line[:260] for line in cls.out.split("\n")), file=sys.stderr)

    def both(self, scene):
        return [numbers(self.out, mode, scene) for mode in ("ONE", "FROM")]

    def test_the_answers_are_as_meant(self):
        for scene in ("settings", "reads", "snapshot"):
            m = re.search(rf"^REF {scene} whole=1 pieces=(\d+) live=0 body=(.*)$", self.out, re.M)
            self.assertIsNotNone(m, scene)
            self.assertGreaterEqual(int(m.group(1)), 3, "too few pieces to change halfway")
            s = json.loads(m.group(2))["settings"]
            self.assertEqual(s["ssid"]["value"] if scene == "settings" else s["ssid"], WIFI_NAME)
            self.assertEqual(sum(k.startswith("setting_") for k in s), 110)

    def test_settings_never_complete_with_wrong_content(self):
        for n in self.both("settings"):
            self.assertGreater(n["complete"] + n["noname"], 0, n)
            self.assertEqual(n["cut200"], 0, n)
        self.assertTrue(has_check(), "RestPieces has no check")
        # the name is read once, so nothing changes between two pieces and the check has nothing to do
        self.assertEqual([n["shifts"] for n in self.both("settings")], [0, 0])

    def test_a_value_that_needs_memory_per_piece_breaks_the_answer_off(self):
        for n in self.both("reads"):
            self.assertEqual(n["cut200"], 0, n)
            self.assertGreater(n["broken"], 0, n)
            self.assertGreater(n["shifts"], 0, n)

    def test_snapshot_answer(self):
        for n in self.both("snapshot"):
            self.assertEqual((n["cut200"], n["noname"], max(n["shifts"], 0)), (0, 0, 0), n)
        # one refused allocation: the library asks again in the next round, so the answer still arrives in full; it breaks off only when the memory stays away
        one, longer = (numbers(self.out, mode, "snapshot") for mode in ("ONE", "FROM"))
        self.assertEqual(one["runs"], one["complete"] + one["start"] + one["library"], one)
        self.assertGreater(one["complete"], 0, one)
        self.assertGreater(longer["broken"], 0, longer)

    def test_an_answer_that_is_not_complete_ends_the_connection(self):
        for scene in ("settings", "reads", "snapshot"):
            for n in self.both(scene):
                self.assertEqual(n["bad"], 0, n)

    def test_complete_when_the_memory_comes_back_in_time(self):
        for scene in ("settings", "snapshot"):
            self.assertGreater(numbers(self.out, "FROM", scene)["recovered"], 0)

    # the test must see the faults it is for
    def wrong(self, **changed):
        if not has_check():
            self.skipTest("sources from before the check: nothing to leave out")
        return build_and_run(**changed)

    def test_wrong_without_the_check(self):
        text = read(SRC / "jsonChunked.h")
        if has_check():
            text = once(text, "if (!win.sameStart(sent)) {", "if (false) {", "the check")
        self.assertGreater(numbers(self.wrong(chunked=text), "ONE", "reads")["cut200"], 0)

    def test_wrong_with_an_end_instead_of_a_break(self):
        text, n = re.subn(r"if \(request->client\(\)\) request->client\(\)->abort\(\);\n +return RESPONSE_TRY_AGAIN;[^\n]*(\n    \}\n    sent  = win\.sum\(\);)",
                          r"return 0;\1", read(SRC / "jsonChunked.h"))
        if has_check():
            self.assertEqual(n, 1, "the break is not found")
        self.assertGreater(numbers(self.wrong(chunked=text), "ONE", "reads")["cut200"], 0)

    def test_wrong_with_the_name_read_for_each_piece(self):
        head = settings_head(read(SRC / "restAPI.ino"))
        if has_check():
            head = once(head, "live->ssid.s", "SsidText().s", "the name")
        n = numbers(self.wrong(head=head), "ONE", "settings")
        self.assertEqual(n["cut200"], 0, n)
        self.assertGreater(n["shifts"], 0, n)


if __name__ == "__main__":
    unittest.main(verbosity=2)
