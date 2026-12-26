#!/usr/bin/env python3
"""TASK-3741 (c): one shared text buffer for the SAT texts, in place of five static buffers.

Compiles the real SatTextBufLock (SATcurveTune.h), the real self-tune blocks (SATcontrol.ino) and the real satHCRLoadState()
(SATcycles.ino) with a host compiler. Files are real files or an in-memory stub; nothing of the code under test is written again here.
Proves: a refused user (buffer in use, or a caller on another task) skips as a whole: no half file, no half state. A skipped save keeps
the old file byte for byte and a later save writes the full new text. And in the source: every user takes the guard, nothing else.
RED PROOF: OTGW_3741_SRC=<folder with the sources of 5d0cbb4da> runs the source checks on the old code; mutants of the guard go red too.
NOT COVERED: real tasks on an ESP32; the other task is a flag that the stub of platformOnLoopTask() returns.
Run: python tests/test_sat_shared_text_buffer_3741.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_curve_selftune as C  # noqa: E402

SRC = Path(os.environ.get("OTGW_3741_SRC", Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"))


def text(name):
    return (SRC / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def body(src, head):
    m = re.search(r"^%s[^\n]*\n?\{.*?^\}" % re.escape(head), src, re.S | re.M)
    assert m, head
    return m.group(0)


TOKENS = r"""
    else if (!strncmp(tok, "BUSY:", 5)) _sat_textBufBusy = atoi(tok + 5) != 0;   // another user holds the buffer
    else if (!strncmp(tok, "LOOP:", 5)) g_onLoopTask = atoi(tok + 5) != 0;       // the caller is (not) the loop task
    else if (!strcmp(tok, "HSAVE")) { satTuneHistAdd(_sat_tuneHist, 1700000000u, 1.0f, 1.05f); satTuneHistSave(); }
    else if (!strcmp(tok, "HLOAD")) { satTuneHistLoad(); g_logf("HFOR %d n=%u", (int)_sat_tuneHistFor, (unsigned)_sat_tuneHist.n); }
    else if (!strcmp(tok, "RESTORE")) { SatTune before = _sat_tune; satTuneRestoreWindow();
      g_logf("RESTORE same=%d days=%u", memcmp(&before, &_sat_tune, sizeof(before)) == 0, (unsigned)_sat_tune.winDays); }
    else if (!strcmp(tok, "DUMP")) { static char d[4096];
      d[0] = 0; satTuneFileRead(d, sizeof(d)); g_logf("WIN %s", d); d[0] = 0; satTuneHistFileRead(d, sizeof(d)); g_logf("HST %s", d); }
    else if (!strcmp(tok, "NEST")) { SatTextBufLock a; if (a.buf) strcpy(a.buf, "first"); int inner; { SatTextBufLock b; inner = b.buf != nullptr; if (b.buf) strcpy(b.buf, "second"); }
      SatTextBufLock c; g_logf("NEST a=%d inner=%d after=%d text=%s", a.buf != nullptr, inner, c.buf != nullptr, a.buf ? a.buf : ""); }
    else if (!strcmp(tok, "FREE")) { SatTextBufLock a; g_logf("FREE %d", a.buf != nullptr); }
"""
ANCHOR = '    else if (!strcmp(tok, "NC")) satCurveTuneNoteNotControlling();\n'

HCR = r"""
#include <string>
static float _hcr_dailyMedian[HCR_DAYS]; static uint8_t _hcr_count = 1, _hcr_head = 1;
static int16_t _hcr_samples[HCR_INTRADAY_SIZE]; static uint16_t _hcr_sHead = 0, _hcr_sCount = 0;
static const char* SAT_HCR_FILE = "f"; static const char* SAT_HCR_FILE_OLD = "o";
#define FPSTR(x) x
static std::string g_file;
struct File { size_t at = 0; explicit operator bool() const { return true; }
  size_t readBytes(char* b, size_t n) { size_t k = g_file.size() < n ? g_file.size() : n; memcpy(b, g_file.data(), k); return k; } void close() {} };
struct { File open(const char*, const char*) { return File(); } } LittleFS;
static void satMigrateFile(const char*, const char*) {}
"""
HCR_MAIN = r"""
static void show(const char* what) { printf("%s count=%u head=%u n=%u m0=%.2f m2=%.2f s0=%.2f s95=%.2f\n", what, (unsigned)_hcr_count, (unsigned)_hcr_head,
  (unsigned)_hcr_sCount, _hcr_dailyMedian[0], _hcr_dailyMedian[2], _hcr_samples[0] / 1000.0f, _hcr_samples[95] / 1000.0f); }
int main() {
  g_file = "{\"ts\":1,\"n\":3,\"h\":3,\"d\":["; char t[16];
  for (int i = 0; i < HCR_DAYS; i++) { snprintf(t, sizeof(t), "%s%.2f", i ? "," : "", i < 3 ? -9.25f + i : 0.0f); g_file += t; }
  g_file += "],\"sn\":96,\"s\":["; for (int i = 0; i < 96; i++) { snprintf(t, sizeof(t), "%s%.2f", i ? "," : "", -10.0f - i * 0.01f); g_file += t; } g_file += "]}";
  _hcr_dailyMedian[0] = 7.5f; show("start");
  _sat_textBufBusy = true;  satHCRLoadState(); show("busy"); _sat_textBufBusy = false;
  g_onLoopTask = false;     satHCRLoadState(); show("other"); g_onLoopTask = true;
  satHCRLoadState(); show("free"); printf("released %d len %u\n", !_sat_textBufBusy, (unsigned)g_file.size());
}
"""

# guard mutants: the busy check gone, the task check gone, the release gone
MUTANTS = {"no_busy_check": ("platformOnLoopTask() && !_sat_textBufBusy", "platformOnLoopTask()"),
           "no_task_check": ("platformOnLoopTask() && !_sat_textBufBusy", "!_sat_textBufBusy"),
           "no_release": ("{ if (buf) _sat_textBufBusy = false; }", "{ }")}


class SourceChecks(unittest.TestCase):
    """Red on the code before the change."""

    def test_one_buffer_of_1280_bytes(self):
        h = text("SATcurveTune.h")
        self.assertEqual(re.findall(r"^static char (\w+)\[(\w+)\]", h, re.M), [("_sat_textBuf", "SAT_TEXT_BUF")])
        self.assertEqual(re.findall(r"^#define SAT_TEXT_BUF (\d+)", h, re.M), ["1280"])

    def test_the_five_users_have_no_static_buffer_and_take_the_guard(self):
        sat, cyc = text("SATcontrol.ino"), text("SATcycles.ino")
        for src, fn, locks in ((sat, "static void satTuneSaveWindow()", 1), (sat, "static void satTuneRestoreWindow()", 1),
                               (sat, "static void satTuneHistLoad()", 1), (sat, "static void satTuneHistSave()", 1),
                               (sat, "void satPublishMQTT()", 2), (cyc, "void satHCRLoadState()", 1)):
            with self.subTest(fn=fn):
                b = body(src, fn)
                self.assertNotRegex(b, r"static char \w+\[(?:\d{3,}|SAT_CT_\w+)\]")
                self.assertEqual(len(re.findall(r"\bSatTextBufLock lk;", b)), locks)
                self.assertEqual(len(re.findall(r"if \(!?lk\.buf\)", b)), locks, "a user does not look at the answer of the guard")

    def test_nobody_goes_around_the_guard(self):
        for p in sorted(SRC.glob("*")):
            if p.suffix in (".ino", ".h", ".cpp") and p.name != "SATcurveTune.h":
                self.assertNotRegex(p.read_text(encoding="utf-8"), r"\b_sat_textBuf(Busy)?\b", p.name)
        self.assertEqual(len(re.findall(r"\b_sat_textBuf\b", text("SATcurveTune.h"))), 2, "declaration and guard only")

    def test_the_climate_attributes_give_the_buffer_back_before_the_next_publisher(self):
        b = body(text("SATcontrol.ino"), "void satPublishMQTT()")
        part = b[b.rindex("SatTextBufLock lk;"):b.index("weatherPublishMQTT();")]
        self.assertIn("sat/climate_attributes", part)
        part = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*', "", part)
        self.assertLess(part.count("{") - part.count("}"), 0, "the guard lives on after the text")

    def test_no_user_keeps_the_pointer(self):
        for name in ("SATcontrol.ino", "SATcycles.ino"):
            self.assertNotRegex(text(name), r"static[^;\n]*=\s*lk\.buf")
        self.assertNotRegex(text("SATcontrol.ino"), r"fsWriterSubmit\([^;]*lk\.buf")


class Compiled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def exe(cls, name="ok", edit=None):
        cache = cls.__dict__.get("_exe") or {}
        cls._exe = cache
        if name not in cache:
            code = C.extract(text("SATcontrol.ino"))
            if edit:
                assert code.count(edit[0]) == 1, edit
                code = code.replace(*edit)
            assert C.MAIN.count(ANCHOR) == 1
            cpp = cls.dir / (name + ".cpp")
            cpp.write_text(C.STUBS + code + C.MAIN.replace(ANCHOR, ANCHOR + TOKENS), encoding="utf-8")
            cache[name] = C.compile_cpp(cpp, cls.dir / (name + ".exe"))
        if not cache[name]:
            raise unittest.SkipTest("no host C++ compiler")
        return str(cache[name])

    def go(self, tokens, exe=None, flash=None, start=("S",)):
        type(self).n += 1
        f = flash or self.dir / ("w%d" % self.n)
        env = dict(os.environ, SATTUNE_FILE=str(f) + ".win", SATTUNE_HIST_FILE=str(f) + ".hst")
        out = subprocess.run([exe or self.exe()], input="\n".join(["C:2.0", *start] + tokens), capture_output=True, text=True, check=True, env=env).stdout
        return out, [x[4:] for x in re.findall(r"^WIN .*$", out, re.M)], [x[4:] for x in re.findall(r"^HST .*$", out, re.M)], f

    HOURS = ["T:sig=0.2,err=0.0", "A:3600000"]   # one counted hour inside the band: the window grows and is saved

    def test_a_skipped_window_save_keeps_the_old_file_and_the_next_hour_writes_it(self):
        for block, free in (("BUSY:1", "BUSY:0"), ("LOOP:0", "LOOP:1")):
            with self.subTest(block=block):
                h = self.HOURS
                out, win, _, _ = self.go(h * 2 + ["DUMP", block] + h + ["DUMP", free] + h + ["DUMP"])
                _, ref, _, _ = self.go(h * 2 + ["DUMP"] + h + ["DUMP"] + h + ["DUMP"])
                self.assertTrue(win[0].endswith("}"))
                self.assertEqual(win[1], win[0], "the refused save touched the file")
                self.assertIn("save skipped", out)
                self.assertNotEqual(ref[1], ref[0])
                self.assertEqual(win[2], ref[2], "the next save is not the full window, the skipped hour included")

    def test_a_skipped_history_save_keeps_the_old_file_and_the_next_save_has_all_steps(self):
        for block, free in (("BUSY:1", "BUSY:0"), ("LOOP:0", "LOOP:1")):
            with self.subTest(block=block):
                _, _, hst, _ = self.go(["HSAVE", "DUMP", block, "HSAVE", "DUMP", free, "HSAVE", "DUMP"])
                _, _, ref, _ = self.go(["HSAVE", "DUMP", "HSAVE", "DUMP", "HSAVE", "DUMP"])
                self.assertTrue(hst[0].endswith("}"))
                self.assertEqual(hst[1], hst[0], "the refused save touched the file")
                self.assertNotEqual(ref[1], ref[0])
                self.assertEqual(hst[2], ref[2], "the next save misses a step")

    def test_a_refused_load_changes_nothing_and_the_history_is_read_on_the_next_pass(self):
        _, win, _, flash = self.go(self.HOURS * 2 + ["HSAVE", "DUMP"])
        out, win2, _, _ = self.go(["tune:0", "S", "BUSY:1", "RESTORE", "HLOAD", "BUSY:0", "HLOAD", "DUMP"], flash=flash)
        self.assertIn("RESTORE same=1", out)
        self.assertEqual(re.findall(r"^HFOR .*$", out, re.M), ["HFOR -1 n=0", "HFOR 0 n=1"])
        self.assertEqual(len(win2), 1)

    def test_a_held_buffer_at_the_first_start_loses_no_window(self):
        flash = self.go(self.HOURS * 2)[3]
        saved = Path(str(flash) + ".win").read_text()
        ref = self.go(self.HOURS + ["DUMP"], flash=flash)[1]
        Path(str(flash) + ".win").write_text(saved)
        out, win, _, _ = self.go(self.HOURS + ["DUMP"], flash=flash, start=("BUSY:1", "S", "S", "DUMP", "BUSY:0", "S"))
        self.assertEqual(win[0], saved)
        self.assertEqual(len(re.findall(r"^SATTUNER restored=2 ", out, re.M)), 1, out[:600])
        self.assertEqual(win[1], ref[0], "the window from before the restart is gone")

    def test_a_nested_user_is_refused_and_the_text_stays(self):
        out = self.go(["NEST", "FREE", "LOOP:0", "FREE", "LOOP:1", "FREE"])[0]
        self.assertIn("NEST a=1 inner=0 after=0 text=first", out)
        self.assertEqual(re.findall(r"^FREE \d$", out, re.M), ["FREE 1", "FREE 0", "FREE 1"])

    def test_mutants_of_the_guard_go_red(self):
        want = ("NEST a=1 inner=0 after=0 text=first", ["FREE 1", "FREE 0", "FREE 1"])
        for name, edit in MUTANTS.items():
            with self.subTest(mutant=name):
                out = self.go(["NEST", "FREE", "LOOP:0", "FREE", "LOOP:1", "FREE"], exe=self.exe(name, edit))[0]
                got = (re.search(r"^NEST .*$", out, re.M).group(0), re.findall(r"^FREE \d$", out, re.M))
                self.assertNotEqual(got, want)

    def test_a_refused_recommendation_load_changes_nothing(self):
        boards = (Path(__file__).resolve().parents[1] / "src/libraries/Platform/src/boards.h").read_text(encoding="utf-8")
        sizes = {k: set(re.findall(r"^#define %s\s+(\d+)" % k, boards, re.M)) for k in ("HCR_DAYS", "HCR_INTRADAY_SIZE")}
        self.assertTrue(all(len(v) == 1 for v in sizes.values()), "the boards differ, test each size: %r" % sizes)
        defs = "".join("#define %s %s\n" % (k, *v) for k, v in sizes.items())
        hdr = text("SATcurveTune.h").replace("#pragma once", "")
        cpp = self.dir / "hcr.cpp"
        cpp.write_text(C.STUBS + defs + hdr + HCR + body(text("SATcycles.ino"), "static int16_t _hcrToMilli(float degrees)\n") + "\n" + body(text("SATcycles.ino"), "void satHCRLoadState()")
                       + HCR_MAIN, encoding="utf-8")
        exe = C.compile_cpp(cpp, self.dir / "hcr.exe")
        if not exe:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(out[1].split(" ", 1)[1], out[0].split(" ", 1)[1])
        self.assertEqual(out[2].split(" ", 1)[1], out[0].split(" ", 1)[1])
        self.assertEqual(out[3], "free count=3 head=3 n=96 m0=-9.25 m2=-7.25 s0=-10.00 s95=-10.95")
        self.assertTrue(out[4].startswith("released 1"), out[4])


if __name__ == "__main__":
    unittest.main(verbosity=2)
