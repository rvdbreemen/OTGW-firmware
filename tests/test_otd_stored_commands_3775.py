#!/usr/bin/env python3
"""TASK-3775 and TASK-3776: what OT-Direct does with the stored commands after a mode change, after GW=R, and with HW=A.

TASK-3775. HW=, SW=, SH=, UI= and VS= are stored and applied at boot. A mode change into or out of master, loopback or bypass clears
them from the running state, and so does GW=R, and nothing applied them again until the next restart. The PIC reads its stored values
back at every reset (other-projects/otgw-6.8/gateway.asm :1205-1240). Robert, 2026-12-23: "JA, in 2.0.0.", and for GW=R "Ja, meenemen".

TASK-3776. HW=A switched hot water enable ON in the gateway's own status; after a restart it was OFF. The PIC clears both HW bits
(:4400-4401, :4408) and starts its own status frame with zeros (:1802): OFF. Robert, 2026-12-23: "Uit, zoals de PIC".

REAL code, cut from OTDirect.ino through tests/test_otd_late_thermostat_1728.py: the end of initOTDirect(), loopOTDirect(), the mode
change by both user paths (the settings page and GW=/REST), resetTransientState(), the restore, and here also the HW= branch and the
first part of the GW=R branch, up to the restart of the ports. The judge is the running state and the frames that reach the boiler port.
STUBBED: ports, boiler, timers, web socket, the restart of the ports in GW=R. NOT covered: a real bus and the stored settings file.

Old code:  OTGW_OTD_INO=<older OTDirect.ino> python tests/test_otd_stored_commands_3775.py
Run:       python tests/test_otd_stored_commands_3775.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_otd_gateway_alt_slots as alt  # noqa: E402
import test_otd_late_thermostat_1728 as late  # noqa: E402

BRANCHES = r"""
static void otdPushStart() {}
static void otdPersistHW(char v) { settings.otd.iDhwOverride = v == '1' ? 1 : v == '0' ? 0 : 0xFF; }
static void hwCommand(const char* value) {
  const char cmd0 = 'H', cmd1 = 'W'; const char* buf = "HW"; char rspBuf[24]; (void)buf;
  if (false) {}
  @HW@
}
static void gwResetState() {
  @GWR@
}
"""

MAIN = r"""
static int queued(uint8_t want) {
  int n = 0; for (uint8_t i = otCmdTail; i != otCmdHead; i = (uint8_t)((i + 1) % OT_CMD_QUEUE_SIZE)) if (otCmdQueue[i] != OTD_CMD_TOMBSTONE && idOf(otCmdQueue[i]) == want) n++;
  return n;
}
static int writes(size_t from, uint8_t id, uint16_t v) { int n = 0; for (size_t i = from; i < otMaster.sent.size(); i++) if (typeOf(otMaster.sent[i]) == 1 && idOf(otMaster.sent[i]) == id && (otMaster.sent[i] & 0xFFFF) == v) n++; return n; }
static int lastSh57(size_t from) { int v = 0; for (size_t i = from; i < otMaster.sent.size(); i++) if (typeOf(otMaster.sent[i]) == 1 && idOf(otMaster.sent[i]) == 57) v = (int)(otMaster.sent[i] & 0xFFFF); return v; }
static bool g_page = false;
// SAT with 60 C chosen: it sends SH=60 on its next tick when it was asked to (the real step: tests/test_sat_max_tset.py).
static void satTick() { static int seen = 0; if (g_satShAgain != seen) { seen = g_satShAgain; enqueueWriteCommand(57, 0x3C00, "SH"); } }
// The user chooses a mode. The state is read right after the pass that applies it; the first counts are of the queue.
static void choose(const char* name, OTDirectMode m) {
  if (g_page) { char b[4]; snprintf(b, sizeof b, "%d", (int)m); updateSetting("OTDmode", b); } else setOTDirectMode(m);
  while (otMasterRequestActive) { if (otMaster.isReady()) handleMasterResponse(); else delay(1); }
  const size_t n0 = otMaster.sent.size();
  loopOTDirect();
  printf("%s_mode=%d %s_state=%s %s_w56=%d %s_w57=%d ", name, (int)otCurrentMode, name, userState().c_str(), name, queued(56) + writes(n0, 56, 0x3700), name, queued(57) + writes(n0, 57, 0x4100));
}
int main(int argc, char** argv) {
  const std::string mode = argv[1]; g_page = argc > 2 && !strcmp(argv[2], "page");
  stream(); g_now = 1000; g_boiler = true; settings.otd.bAutoDetect = false;
  g_sat = argc > 3 && !strcmp(argv[3], "sat");          // SAT is enabled from before the boot
  if (mode != "nothing" && mode.rfind("hw", 0) != 0) {
    settings.otd.iDhwOverride = mode == "hw1stored" ? 1 : 0; settings.otd.fDhwSetpoint = 55; settings.otd.fMaxChSetpoint = 65; settings.otd.iVentSetpoint = 35;
    settings.otd.bIgnoreTransitions = false; settings.otd.bOverrideHB = false; strcpy(settings.otd.sUnknownIds, "33");
  }
  bootTail(); run(8000);
  printf("boot_state=%s ", userState().c_str());
  if (mode == "master" || mode == "nothing") { choose("in", OTD_MODE_MASTER); run(8000); choose("out", OTD_MODE_GATEWAY); run(8000); printf("late_state=%s ", userState().c_str()); }
  if (mode == "satmax") {
    satTick(); run(8000);
    enqueueWriteCommand(57, 0x3C00, "SH");              // an SH= of SAT still waits in the queue when the mode changes
    size_t n0 = otMaster.sent.size(); choose("in", OTD_MODE_MASTER); satTick(); run(40000); printf("in_last=%d ", lastSh57(n0));    // 40 s: with the refresh
    n0 = otMaster.sent.size(); choose("out", OTD_MODE_GATEWAY); satTick(); run(40000); printf("out_last=%d ", lastSh57(n0));
    n0 = otMaster.sent.size(); gwResetState(); satTick(); run(40000); printf("reset_last=%d ", lastSh57(n0));
  }
  if (mode == "loopback") { choose("in", OTD_MODE_LOOPBACK); run(3000); choose("out", OTD_MODE_GATEWAY); }
  if (mode == "monitor") { choose("in", OTD_MODE_MONITOR); run(3000); choose("out", OTD_MODE_GATEWAY); }
  printf("again1=%d ", g_satShAgain);
  if (mode == "reset") {
    enqueueWriteCommand(1, 0x2800, "CS"); otCSLastCommandMs = g_now; run(500);      // given, not stored: gone after a reset
    otHideReports = true; gwResetState(); printf("in_state=%s in_w56=%d in_w57=%d hide=%d ", userState().c_str(), queued(56) - 0, queued(57) - 0, (int)otHideReports);
    printf("again=%d ", g_satShAgain);
    const size_t n0 = otMaster.sent.size(); run(8000); printf("wire56=%d wire57=%d late_state=%s ", writes(n0, 56, 0x3700) > 0, writes(n0, 57, 0x4100) > 0, userState().c_str());
  }
  if (mode.rfind("hw", 0) == 0) {                       // hwA, hw1, hw0: the command, then a restart with only the settings kept
    if (mode == "hwA") hwCommand("1");                  // so that "off" is a change
    hwCommand(mode.substr(2).c_str());
    size_t n0 = otMaster.sent.size(); run(8000); int on = 0, all = 0;
    for (size_t i = n0; i < otMaster.sent.size(); i++) if (idOf(otMaster.sent[i]) == 0) { all++; if (otMaster.sent[i] & 0x0200) on++; }
    printf("flag=%d ovr=%d frames=%d on=%d ", (otMasterStatusFlags & 2) != 0, (int)otDHWOverride, all, on);
    otMasterStatusFlags = 0x01; otDHWOverride = 0xFF; otdRestorePersistedCommands();
    printf("boot_flag=%d ", (otMasterStatusFlags & 2) != 0);
  }
  printf("\n"); return 0;
}
"""


def source(ino):
    src = Path(ino).read_text(encoding="utf-8").replace("\r\n", "\n")
    whole = ("static void controlBump() {}\n" + late.source(ino))
    head = whole[:whole.index("int main(int argc, char** argv) {")]
    hw = alt.construct(src, r"^  else if \(cmd0 == 'H' && cmd1 == 'W'\) \{")
    a = src.index('      OTDDebugTln(F("OTD: full gateway reset"));')
    gwr = src[a:src.index("      // Restart OT interfaces", a)]
    parts = BRANCHES.replace("@HW@", hw).replace("@GWR@", gwr)
    for name, decl in (("otdPsValues", "static uint8_t otdPsValues[8];"), ("otHideReports", "static bool otHideReports = false;"),
                       ("otSummaryPending", "static bool otSummaryPending = false;")):
        if not re.search(r"\b%s\b[^;\n]*[;=\[{]" % name, head):
            parts = decl + "\n" + parts
    if not re.search(r"^static void synthesizeResponse\(", head, re.M):
        parts = "static void synthesizeResponse(const char*, const char*) {}\n" + parts
    if re.search(r"^static void otdPushStart\(", head, re.M):
        parts = parts.replace("static void otdPushStart() {}\n", "")
    return head + parts + MAIN


STORED = "CS:0,MM:0,SW:1,SH:1,VENT:1,HW:0,SR:0,UI:1,IT:0,OH:0"


class StoredCommands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(source(alt.OTD_INO), encoding="utf-8-sig")
        cls.exe = alt.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if cls.exe is None:
            raise unittest.SkipTest("no C++ compiler")

    def go(self, *args):
        p = subprocess.run([str(self.exe), *args], capture_output=True, text=True, timeout=60)
        if p.returncode:      # a crash is never a red result
            raise RuntimeError("harness exit %d: %s" % (p.returncode, p.stderr))
        r = dict(t.split("=", 1) for t in p.stdout.split() if "=" in t)
        return {k: int(v) if v.lstrip("-").isdigit() else v for k, v in r.items()}

    def test_control_the_boot_applies_what_is_stored(self):
        self.assertEqual(self.go("master")["boot_state"], STORED)

    def check_there_and_back(self, mode, *path):
        r = self.go(mode, *path)
        self.assertEqual((r["in_state"], r["out_state"]), (STORED, STORED), r)
        return r

    def test_3775_into_master_and_back_with_a_command(self):
        r = self.check_there_and_back("master")
        self.assertEqual((r["in_mode"], r["out_mode"], r["late_state"]), (3, 1, STORED), r)

    def test_3775_into_master_and_back_on_the_settings_page(self):
        r = self.check_there_and_back("master", "page")
        self.assertEqual((r["in_mode"], r["out_mode"], r["late_state"]), (3, 1, STORED), r)

    def test_3775_the_ventilation_setpoint_of_vs_comes_back(self):
        # VS= had its own restore at boot, next to the common one, and was lost at a mode change for the same reason as the others
        vent = lambda state: dict(x.split(":") for x in state.split(","))["VENT"]
        for mode in ("master", "loopback"):
            for path in ((), ("page",)):
                r = self.go(mode, *path)
                self.assertEqual([vent(r[k]) for k in ("boot_state", "in_state", "out_state")], ["1", "1", "1"], (mode, path, r))
        self.assertEqual(vent(self.go("reset")["in_state"]), "1", "GW=R")

    def test_3775_into_loopback_and_back(self):
        self.check_there_and_back("loopback")
        self.check_there_and_back("loopback", "page")

    def test_3775_each_stored_setpoint_goes_out_once(self):
        for path in ((), ("page",)):
            r = self.go("master", *path)
            self.assertEqual([r[k] for k in ("in_w56", "in_w57", "out_w56", "out_w57")], [1, 1, 1, 1], r)

    def test_3775_gateway_to_monitor_sends_nothing_extra(self):
        for path in ((), ("page",)):
            r = self.check_there_and_back("monitor", *path)
            self.assertEqual([r[k] for k in ("in_w56", "in_w57", "out_w56", "out_w57")], [0, 0, 0, 0], r)

    def test_3775_nothing_stored_nothing_sent(self):
        r = self.go("nothing")
        self.assertEqual([r[k] for k in ("in_w56", "in_w57", "out_w56", "out_w57")], [0, 0, 0, 0], r)
        self.assertEqual(r["in_state"], r["boot_state"], r)

    def test_3775_gw_r_applies_what_is_stored_and_drops_the_rest(self):
        r = self.go("reset")
        self.assertEqual((r["in_state"], r["late_state"]), (STORED, STORED), r)   # CS:0, the CS= was not stored
        self.assertEqual((r["wire56"], r["wire57"], r["hide"]), (1, 1, 0), r)

    def test_3775_with_sat_on_the_stored_sh_comes_back_too(self):
        # A stored value is a setting, not a command from outside (ADR-380). Without a maximum chosen in SAT, SAT sends no SH= itself, so the
        # stored limit has to be on the boiler again, for instance 45 C for floor heating.
        for path in ("command", "page"):
            for mode in ("master", "loopback"):
                r = self.go(mode, path, "sat")
                self.assertEqual((r["boot_state"], r["in_state"], r["out_state"]), (STORED,) * 3, (mode, path, r))
                self.assertEqual([r[k] for k in ("in_w56", "in_w57", "out_w56", "out_w57")], [1, 1, 1, 1], (mode, path, r))
        r = self.go("reset", "command", "sat")
        self.assertEqual((r["in_state"], r["late_state"], r["wire57"]), (STORED, STORED, 1), r)

    def test_3775_with_a_maximum_chosen_in_sat_the_last_sh_is_that_of_sat(self):
        for path in ("command", "page"):
            r = self.go("satmax", path, "sat")
            self.assertEqual([r[k] for k in ("in_last", "out_last", "reset_last")], [0x3C00] * 3, (path, r))

    def test_3775_sat_is_asked_at_every_restore_and_only_then(self):
        self.assertEqual((self.go("master")["again1"], self.go("reset")["again"], self.go("monitor")["again1"]), (3, 2, 1))   # the boot is one

    def test_3776_hw_a_without_a_thermostat_is_off_now_and_after_a_restart(self):
        r = self.go("hwA")
        self.assertGreaterEqual(r["frames"], 2, "ADR-378: the status goes out at least every 4 s, the run takes 8 s: %s" % r)
        self.assertEqual((r["flag"], r["on"], r["boot_flag"], r["ovr"]), (0, 0, 0, 255), r)

    def test_3776_control_hw_1_and_hw_0(self):
        r = self.go("hw1")
        self.assertEqual((r["flag"], r["on"], r["boot_flag"], r["ovr"]), (1, r["frames"], 1, 1), r)
        r = self.go("hw0")
        self.assertEqual((r["flag"], r["on"], r["boot_flag"], r["ovr"]), (0, 0, 0, 0), r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
