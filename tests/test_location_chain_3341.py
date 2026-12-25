#!/usr/bin/env python3
"""TASK-3341 AC10 (and the snapshot part of AC5): a place written through each path reaches the telemetry device record as ONE chain.

Until now the pieces were tested apart: tests/test_location_setting_3341.py (the real setter lines bump a counter) and
tests/test_location_devicerecord_3341.py (a hand-fed bump gives a PATCH). This file compiles them into ONE host program:
  real setter lines of updateSetting() (settingStuff.ino) -> real locationChangedApply() -> real remoteTelemetryLocationChanged()
  (RemoteTelemetryDevice.h, the generation) -> real remoteTelemetryLocSyncSend() with the real PATCH body and echo check
  (RemoteTelemetryLocSync.h), with only the transport (remoteTelemetryWriteJson / ReadStatus) scripted;
and the real settings-file writer lines (settingStuff.ino) -> the real snapshot hold-back (RemoteTelemetrySnapshot.h).
Per path (web UI / REST new key, REST alias in lower case, MQTT command name, settings file load) a place change must give: the generation
moves, one PATCH ?fields=id,lat,lon with 1 decimal goes out, and it is confirmed. Opt-out gives a PATCH with null. The snapshot of the file
the writer wrote carries exactly one pair under the old wire names.
NOT host-provable here (bench AC8/AC14): the settings.ini upload plus reboot, boot with a changed ini (LittleFS, the boot), the real REST handler,
the telemetry task loop. All places are made up (an ocean position).
Mutants (each must fail): a path that skips the bump (locationChangedApply without remoteTelemetryLocationChanged()); a device that never sends
after a bump (locDue ignored); the snapshot without its hold-back.
Run: python tests/test_location_chain_3341.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_location_setting_3341 as ls  # noqa: E402
import test_location_devicerecord_3341 as dr  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

EARLY = r"""
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#define __ATOMIC_ACQUIRE 2
#define __atomic_load_n(p, order) (*(p))
#endif
#include "%POLICY%"
#include "%LOCREC%"
#include "%HDR%"
#include "%SNAP%"
#define snprintf_P snprintf
static void remoteTelemetryMute(bool) {}
struct RemoteTelemetryTls {};
static char remoteTelemetryDevId[16] = "abcdefghijklmno";
static char remoteTelemetryToken[300] = "TOK";
static char remoteTelemetryResp[2048];
static bool remoteTelemetryFwSynced = false;
static const char _VERSION[] = "2.0.0-test";
static volatile bool remoteTelemetryWanted = true;
static rtel::LocSync remoteTelemetryLoc = {1, 0, false, 0};
static std::string g_method, g_path, g_body;
static int g_writes = 0;
static int g_status = 200;
static std::string g_reply;
static void remoteTelemetryWriteJson(RemoteTelemetryTls&, const char* method, const char* path, const char* body, bool) {
  g_method = method; g_path = path; g_body = body; g_writes++;
}
static int remoteTelemetryReadStatus(RemoteTelemetryTls&, char* body, size_t cap, bool* = nullptr) {   // TASK-3615: reuse flag
  if (body && cap) { strncpy(body, g_reply.c_str(), cap - 1); body[cap - 1] = 0; }
  return g_status;
}
void remoteTelemetryLocationChanged();
"""

CHAIN_MAIN = r"""
static std::string g_snap;
static void snapEmit(const char* k, const char* v) { g_snap += std::string(rtel::locationWireName(k)) + "=" + v + ";"; }
static void show(const char* tag) {
  printf("S tag=%s lat=%.4f lon=%.4f optout=%d gen=%u synced=%u writes=%d method=%s body=%s moved=%d snap=[%s]\n", tag,
         (double)settings.location.fLat, (double)settings.location.fLon, (int)settings.ui.bLocationOptOut, (unsigned)remoteTelemetryLoc.gen,
         (unsigned)remoteTelemetryLoc.synced, g_writes, g_method.c_str(), g_body.c_str(), g_moved, g_snap.c_str());
  g_snap.clear();
}
int main(int argc, char** argv) {
  RemoteTelemetryTls c;
  for (int i = 1; i < argc; i++) {
    std::string a = argv[i];
    if (a == "reset") { g_sawLocationLat = false; g_sawLocationLon = false; g_loadingSettingsFile = false; continue; }
    if (a == "send") { remoteTelemetryLocSyncSend(c); show("send"); continue; }
    if (a == "off") { remoteTelemetryWanted = false; show("off"); continue; }
    if (a == "on") { remoteTelemetryWanted = true; show("on"); continue; }
    if (a == "snap") {   // the writer's file, then the snapshot loop of remoteTelemetrySettingsSnapshot()
      File file; g_ini.clear();
%WRITER%
      rtel::SnapshotLocation loc; std::string s = g_ini; size_t pos = 0;
      while (pos < s.size()) {
        size_t e = s.find(';', pos); if (e == std::string::npos) e = s.size();
        std::string kv = s.substr(pos, e - pos); size_t q = kv.find('=');
        if (q != std::string::npos) { std::string k = kv.substr(0, q), v = kv.substr(q + 1); if (!loc.hold(k.c_str(), v.c_str())) snapEmit(k.c_str(), v.c_str()); }
        pos = e + 1;
      }
      loc.release([](const char* k, const char* v) { snapEmit(k, v); });
      show("snap"); continue;
    }
    if (a.rfind("reply=", 0) == 0) { std::string r = a.substr(6); size_t b = r.find('|'); g_status = atoi(r.substr(0, b).c_str()); g_reply = r.substr(b + 1); continue; }
    size_t c2 = a.find(':'), q = a.find('=');
    std::string mode = a.substr(0, c2), key = a.substr(c2 + 1, q - c2 - 1), val = a.substr(q + 1);
    g_loadingSettingsFile = (mode == "load");
    updateLocation(key.c_str(), val.c_str());
    g_loadingSettingsFile = false;
    show(a.c_str());
  }
  return 0;
}
"""

ECHO = 'reply=200|{"id":"abcdefghijklmno","lat":12.3,"lon":-45.6}'
ECHO_NULL = 'reply=200|{"id":"abcdefghijklmno","lat":null,"lon":null}'
_tmp = None
_n = [0]


def build(mutate_apply=None, mutate_dev=None, mutate_snap=None):
    base = ls.build_p1(mutate=(lambda c, w, a: (c, w, mutate_apply(a))) if mutate_apply else None)
    stub = "static void remoteTelemetryLocationChanged() { g_bumps++; }"
    assert base.count(stub) == 1
    snap = ls.SNAP
    if mutate_snap:
        _n[0] += 1
        snap = _tmp / ("snap%d.h" % _n[0])
        snap.write_text(mutate_snap(ls.read(ls.SNAP)), encoding="utf-8")
    early = (EARLY.replace("%POLICY%", dr.POLICY.as_posix()).replace("%LOCREC%", dr.locrec_path().as_posix())
             .replace("%HDR%", dr.HDR.as_posix()).replace("%SNAP%", snap.as_posix()))
    base = base.replace(stub, early)
    # the host main of the setting test is replaced by the chain main; the real device functions go in front of it
    i = base.index("static void state(const char* tag)")
    j = base.index("static void writeIni()")
    k = base.index("int main(int argc")
    writer = ls.lines_with(ls.read(ls.SS), r'writeJsonFloatKV\(file, F\("%s"\)' % ls.LOC_KEYS)
    head = base[:i] + "\n" + dr.dev_code(mutate_dev) + "\n"
    return head + CHAIN_MAIN.replace("%WRITER%", writer)


def compile_(src, tag):
    cpp = _tmp / (tag + ".cpp")
    cpp.write_text(src, encoding="utf-8")
    return compile_cpp(cpp, _tmp / (tag + (".exe" if sys.platform.startswith("win") else "")))


def run(exe, *tokens):
    r = subprocess.run([str(exe), *tokens], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return [dict(re.findall(r"(\w+)=([^\s\[]*)", l[2:])) | {"snap": re.search(r"snap=\[([^\]]*)\]", l).group(1)}
            for l in r.stdout.splitlines() if l.startswith("S ")]


_exe = None


def setUpModule():
    global _tmp, _exe
    _tmp = Path(tempfile.mkdtemp(prefix="locchain3341_"))
    _exe = compile_(build(), "chain")
    if _exe is None:
        raise unittest.SkipTest("no host C++ compiler")


PATHS = {
    "web UI and REST, the new keys": ("set:locationlat=12.3", "set:locationlon=-45.6"),
    "REST alias in lower case": ("set:satweatherlat=12.3", "set:satweatherlon=-45.6"),
    "MQTT command (the name it calls)": ("set:SATweatherlat=12.3", "set:SATweatherlon=-45.6"),
    "settings file load (new keys)": ("load:locationlat=12.3", "load:locationlon=-45.6"),
    "settings file load (old keys only)": ("load:SATweatherlat=12.3", "load:SATweatherlon=-45.6"),
}


class Chain(unittest.TestCase):
    def test_every_path_gives_one_generation_move_per_axis_and_one_confirmed_patch(self):
        for name, toks in PATHS.items():
            # a unit at boot is unsynced (gen 1, synced 0): sync that first with the null record, so the PATCH counted below is the place's
            s = run(_exe, ECHO_NULL, "send", *toks, ECHO, "send", "send")
            self.assertEqual((s[0]["writes"], s[0]["synced"]), ("1", "1"), name)
            self.assertEqual(s[-3]["gen"], "3", name)                 # 1 at boot + one bump per changed axis
            self.assertEqual(s[-2]["writes"], "2", name)              # the send after the change PATCHes once more
            self.assertEqual(s[-2]["method"], "PATCH", name)
            self.assertEqual(s[-2]["body"], '{"lat":12.3,"lon":-45.6}', name)   # one decimal
            self.assertEqual(s[-2]["synced"], "3", name)              # confirmed by the echo, the generation read before the send
            self.assertEqual(s[-1]["writes"], "2", name)              # nothing more is due: no second PATCH

    def test_a_write_that_changes_nothing_sends_nothing(self):
        s = run(_exe, ECHO_NULL, "send", "set:locationlat=0", "set:locationlon=0", ECHO_NULL, "send")
        self.assertEqual((s[-1]["gen"], s[-1]["writes"]), ("1", "1"))

    def test_opt_out_after_a_place_sends_null(self):
        s = run(_exe, ECHO_NULL, "send", "set:locationlat=12.3", "set:locationlon=-45.6", ECHO, "send", "set:ui_locationoptout=true", ECHO_NULL, "send")
        self.assertEqual(s[-1]["body"], '{"lat":null,"lon":null}')
        self.assertEqual(s[-1]["writes"], "3")

    def test_telemetry_off_sends_nothing_but_the_generation_still_moves(self):
        s = run(_exe, "off", "set:locationlat=12.3", "set:locationlon=-45.6", ECHO, "send")
        self.assertEqual((s[-1]["writes"], s[-1]["gen"]), ("0", "3"))   # and no PATCH ever went out while it was off

    def test_the_snapshot_of_the_written_file_carries_one_pair_under_the_old_names(self):
        s = run(_exe, "set:locationlat=12.3", "set:locationlon=-45.6", "snap")
        snap = s[-1]["snap"].rstrip(";").split(";")
        self.assertEqual(len(snap), 2)
        self.assertEqual(sorted(x.split("=")[0] for x in snap), ["SATweatherlat", "SATweatherlon"])

    def test_a_place_changed_while_telemetry_is_off_is_the_one_in_the_next_snapshot(self):   # AC5, second half
        s = run(_exe, "set:locationlat=1.5", "set:locationlon=2.5", "off", "set:locationlat=12.3", "set:locationlon=-45.6", ECHO, "send", "snap")
        self.assertEqual(s[-1]["writes"], "0")   # nothing was sent while it was off
        snap = dict(x.split("=") for x in s[-1]["snap"].rstrip(";").split(";"))
        self.assertEqual({k: float(v) for k, v in snap.items()}, {"SATweatherlat": 12.3, "SATweatherlon": -45.6})

    def test_the_first_sync_after_switching_on_sends_the_place_of_now(self):   # AC5, second half
        first = 'reply=200|{"id":"abcdefghijklmno","lat":1.5,"lon":2.5}'
        s = run(_exe, "set:locationlat=1.5", "set:locationlon=2.5", first, "send", "off", "set:locationlat=12.3", "set:locationlon=-45.6", ECHO, "send", "on", "send")
        sends = [x for x in s if x["tag"] == "send"]
        self.assertEqual([x["writes"] for x in sends], ["1", "1", "2"])   # on, off, on again
        self.assertEqual((sends[2]["body"], sends[2]["synced"]), ('{"lat":12.3,"lon":-45.6}', sends[2]["gen"]))


class Mutants(unittest.TestCase):
    def build_run(self, tag, *tokens, **kw):
        exe = compile_(build(**kw), tag)
        return run(exe, *tokens)

    def test_a_path_that_skips_the_bump_is_caught(self):
        def skip(apply_fn):
            self.assertEqual(apply_fn.count("remoteTelemetryLocationChanged();"), 1)
            return apply_fn.replace("remoteTelemetryLocationChanged();", "// mutant: no bump")
        s = self.build_run("mut_nobump", ECHO_NULL, "send", "set:locationlat=12.3", "set:locationlon=-45.6", ECHO, "send", mutate_apply=skip)
        self.assertEqual(s[-1]["writes"], "1")   # only the boot sync: the place is never sent (the chain test above expects 2)

    def test_a_device_that_never_sends_after_a_bump_is_caught(self):
        def never(dev):
            self.assertEqual(dev.count("if (!rtel::locDue(remoteTelemetryLoc, remoteTelemetryWanted)) return false;"), 1)
            return dev.replace("if (!rtel::locDue(remoteTelemetryLoc, remoteTelemetryWanted)) return false;", "return false;")
        s = self.build_run("mut_nosend", ECHO_NULL, "send", "set:locationlat=12.3", ECHO, "send", mutate_dev=never)
        self.assertEqual(s[-1]["writes"], "0")

    def test_a_place_that_is_dropped_while_telemetry_is_off_is_caught(self):
        def drop(dev):
            old = "if (!rtel::locDue(remoteTelemetryLoc, remoteTelemetryWanted)) return false;"
            self.assertEqual(dev.count(old), 1)
            return dev.replace(old, "if (!remoteTelemetryWanted) remoteTelemetryLoc.synced = remoteTelemetryLocRead().gen;\n  " + old)
        s = self.build_run("mut_dropoff", "set:locationlat=12.3", "set:locationlon=-45.6", "off", "send", ECHO, "on", "send", mutate_dev=drop)
        self.assertEqual(s[-1]["writes"], "0")   # with the real code the place goes out after "on"

    def test_a_snapshot_without_the_hold_back_gives_two_pairs(self):
        def nohold(h):
            self.assertEqual(h.count("bool hold(const char *key, const char *val) {"), 1)
            i = h.index("bool hold(const char *key, const char *val) {")
            j = h.index("{", i)
            return h[:j + 1] + " return false;" + h[j + 1:]
        s = self.build_run("mut_nohold", "set:locationlat=12.3", "set:locationlon=-45.6", "snap", mutate_snap=nohold)
        self.assertGreater(len(s[-1]["snap"].rstrip(";").split(";")), 2)


def tearDownModule():
    import shutil
    if _tmp:
        shutil.rmtree(_tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
