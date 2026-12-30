#!/usr/bin/env python3
"""TASK-3777: after the thermostat was lost and is back, SAT sends its pushed setpoint (TC=) once more, without a change of the target.

The gateway forgets a TC= when it loses the thermostat (PIC: Disconnect, gateway.asm 6.8 :1776-1789; OT-Direct: checkThermostatTimeout()).
SAT sent TC= only when its target changed, so the returned thermostat showed its own setpoint until then.
With follow thermostat on, a setpoint the user changed on the thermostat meanwhile wins: SAT takes it over and sends nothing (criterion 3).

REAL code: OTDirect.ino as tests/test_otd_follow_after_switch_3571.py cuts it (bus loop, relay, answers, loss and return of the thermostat,
the release rule of an override); the table of status lines and handlePICStatusToken() from OTGW-Core.ino; from SATcontrol.ino the Push and
Follow functions, satNotifyThermostat(), satPushWaits(), satPushAgainStep() and the push block of the control tick.
STUBBED: the two ports, the boiler, the thermostat, millis(), the frame queue, the text parser of TC=, the SAT loop (here the new step on
every pass and the push block once per 30 s, both only while SAT is on), the TC= part of satDisable(), settings, MQTT, logs. processOT() here is only: a status line goes to handlePICStatusToken().
The PIC scenes give the same two lines to the same function; the PIC itself is not simulated.
NOT covered: a real thermostat, the PIC firmware, the gates of satLoop() in front of the step (checked as source text only).

Old code:  OTGW_SAT_INO=<older SATcontrol.ino> OTGW_CORE_INO=<older OTGW-Core.ino> python tests/test_sat_push_after_return_3777.py
Run:       python tests/test_sat_push_after_return_3777.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_otd_follow_after_switch_3571 as joined  # noqa: E402  (module imports: their TestCases are not collected here)

late, alt, dial, follow, swap = joined.late, joined.alt, joined.dial, joined.follow, joined.swap
CORE_INO = Path(os.environ.get("OTGW_CORE_INO", dial.SRC / "OTGW-Core.ino"))

NOTIFY = "void satNotifyThermostat(bool connected) {"
WAITS = "static bool satPushWaits() {"
STEP = "static void satPushAgainStep() {"
VERDICT = "  if (_sat_tcAgain == 2 && settings.sat.bPushSetpoint && tr >= 5.0f && tr <= 30.0f &&\n"
OWN = "(adopted || !_sat_tcPushed || (!hadBaseline && fabsf(tr - state.sat.fLastSentTC) > 0.25f))"

# name: (anchor in the SAT part, replacement). Each one breaks one rule; the anchor must occur exactly once.
WRONG = {
    "only_at_the_control_tick": ("  if ((_sat_tcAgain != 2 && _sat_tcAgain != 3) || satPushWaits()) return;\n", "  return;\n"),
    "also_after_a_refusal": (" && !state.sat.bPushRefused;", ";"),
    "also_an_adopted_value": (" && state.sat.iTCPushMs != 0 && !", " && !"),
    "sent_at_the_loss": ("    _sat_tcAgain = pushed ? 1 : 0;\n", "    if (pushed) { _sat_tcAgain = 3; state.sat.bTCAccountedValid = false; }\n"),
    "push_setting_not_read": ("  if (!settings.sat.bPushSetpoint || ", "  if ("),
    "again_and_again": (" _sat_tcAgain = 4;\n", " state.sat.bTCAccountedValid = false;\n"),
    "no_limit_on_extra_pushes": (" _sat_tcAgain = 4;\n", " _sat_tcAgain = 0;\n"),
    "limit_never_lifted": ("  if (_sat_tcAgain == 4 && fabsf(", "  if (false && fabsf("),
    # two guards since TASK-3900: the wait after a switch-on of SAT holds the old target back as well, so this variant takes both away
    "mark_survives_sat_off": (" || !_sat_tcPushed || state.", " || state.", "  return (back || switchedOn) && ", "  return back && "),
    "mark_kept_at_a_later_loss": ("    _sat_tcAgain = pushed ? 1 : 0;\n", "    if (pushed) _sat_tcAgain = 1;\n"),
    "second_loss_drops_the_push": ("_sat_tcAgain == 3) {\n    _sat_tcAgain                = 1;", "_sat_tcAgain == 3) {\n    _sat_tcAgain = 0;"),
    "loss_after_the_verdict_drops_the_push": ("(_sat_tcAgain == 2 || _sat_tcAgain == 3) {", "(_sat_tcAgain == 2) {"),
    # with follow thermostat on
    "tick_sends_during_a_second_loss": ("    state.sat.bTCAccountedValid = _sat_tcPushed;   // but not", "    // but not"),
    "second_loss_remembers_a_released_push": ("    state.sat.bTCAccountedValid = _sat_tcPushed;   // but not", "    state.sat.bTCAccountedValid = true;   // but not"),
    "sent_without_looking": ("  const bool back = _sat_tcAgain == 2 && ", "  const bool back = false && "),
    "tick_sends_during_the_wait": ("if (!satPushWaits()) satEnqueueIfChangedTC(", "satEnqueueIfChangedTC("),
    "wait_counts_from_the_push": ("    state.sat.iTCPushMs         = millis() ? millis() : 1;", "    "),
    "wait_without_an_end": (" < SAT_TC_RETURN_WAIT_MS", " < 0xFFFFFFFFUL"),
    "waits_for_a_thermostat_that_never_writes": ("settings.sat.bFollowThermostat && state.sat.bThermostatTrSetValid;", "settings.sat.bFollowThermostat;"),
    "own_setpoint_not_compared": ("fabsf(tr - _sat_tcOwn * 0.01f) < 0.095f || ", ""),
    "pushed_setpoint_not_compared": (" || fabsf(tr - state.sat.fLastSentTC) <= 0.25f)) {", ")) {"),
    "own_setpoint_is_an_echo": (OWN, "true"),
    "own_setpoint_not_from_an_adoption": (OWN, OWN.replace("adopted || ", "")),
    "own_setpoint_not_from_before_the_push": (OWN, OWN.replace("!_sat_tcPushed || ", "")),
    "own_setpoint_not_from_a_late_first_value": (OWN, "(adopted || !_sat_tcPushed)"),
    "own_setpoint_is_a_late_echo": (OWN, "(adopted || !_sat_tcPushed || !hadBaseline)"),
    "no_new_baseline": ("    state.sat.fThermostatTrSet = tr;\n    _sat_tcAgain = 3;\n", "    _sat_tcAgain = 3;\n"),
    "zero_is_a_value": (VERDICT, VERDICT.replace(" && tr >= 5.0f && tr <= 30.0f", "")),
    "verdict_with_push_off": (VERDICT, VERDICT.replace(" && settings.sat.bPushSetpoint", "")),
    "mark_survives_an_adoption": ("    adopted      = true;\n    _sat_tcAgain = 0; ", "    adopted      = true;\n"),
}

TOKEN_STUBS = r"""
#define PROGMEM
typedef const char* PGM_P;
#define pgm_read_ptr(p) (*(p))
#define pgm_read_byte(p) (*(p))
#define strcmp_P strcmp
#define Debugln(x) ((void)0)
class __FlashStringHelper;
static void reportOTGWEvent_P(const char*, char, bool) {}
"""

MAIN = r"""
// The model thermostat writes its own setpoint in MsgID 16 every 6 s. One that honours the override takes a new MsgID 9 value over as its
// own setpoint. After a loss it is back with its own 18.0 C.
static bool g_honours = false;
static uint16_t g_taken = 0, g_last9 = 0;
static size_t g_frameAt = 0, g_replyAt = 0;
static uint32_t g_satAt = 0;
static bool g_open = true;             // the gates of satLoop() in front of the new step
static void setDial(uint16_t f88) { for (auto& f : g_stream) if (idOf(f) == 16) f = frameOf(1, 16, f88); }
static void followStep() {
  for (; g_frameAt < g_log.size(); g_frameAt++) {
    char line[16]; snprintf(line, sizeof line, "%c%08lX", g_log[g_frameAt].prefix, g_log[g_frameAt].frame);
    satpart::coreDecode(line);
  }
  for (; g_replyAt < otSlave.sent.size(); g_replyAt++) {
    const unsigned long a = otSlave.sent[g_replyAt];
    if (idOf(a) != 9 || typeOf(a) != 4) continue;
    g_last9 = (uint16_t)(a & 0xFFFF);
    if (g_honours && g_last9 != g_taken) { g_taken = g_last9; if (g_last9) setDial(g_last9); }
  }
  if (!satpart::settings.sat.bEnabled || !g_open) return;
  satpart::everyPass();
  if (g_now - g_satAt >= 30000) { g_satAt = g_now; satpart::controlTick(); }   // SAT's default interval
}
static int f88ToTenths(uint16_t v) { return (int)lroundf((int16_t)v / 25.6f); }

// argv: push follow honours, then steps: run=<s> lose=<s> (away that long, then back) away=<s> back=<s> dial=<tenths> target=<tenths> push=<0|1>
//       line=<0|1> (only the PIC's status line, nothing on the bus) sat=<0|1> follow=<0|1> honours=<0|1> gates=<0|1> (of the SAT loop, 1 = open)
//       write16=<0|1> (does the thermostat write MsgID 16) mark=<name>
int main(int argc, char** argv) {
  g_sat = true;
  satpart::settings.sat.bEnabled = true; satpart::settings.sat.fTargetTemp = 21.0f;
  satpart::settings.sat.bPushSetpoint = atoi(argv[1]) != 0; satpart::settings.sat.bFollowThermostat = atoi(argv[2]) != 0;
  g_honours = atoi(argv[3]) != 0;
  const unsigned ids[][3] = { {0,0,0x0B00}, {0,9,0}, {1,16,0}, {0,25,0}, {1,1,0x2D00}, {0,17,0} };
  for (auto& e : ids) g_stream.push_back(frameOf(e[0], e[1], (uint16_t)e[2]));
  setDial(0x1200);
  g_now = 1000; g_boiler = true;
  g_thermostat = true; g_nextT = g_now + 700;          // the thermostat is there from the boot, so gateway mode
  bootTail();
  for (int i = 4; i < argc; i++) {
    const std::string a = argv[i]; const size_t eq = a.find('='); const std::string k = a.substr(0, eq), v = a.substr(eq + 1);
    const int n = atoi(v.c_str());
    if (k == "run") run((uint32_t)n * 1000u);
    else if (k == "lose" || k == "away") { g_thermostat = false; g_events.clear(); run((uint32_t)n * 1000u);
      if (k == "lose") { setDial(0x1200); g_taken = 0; g_last9 = 0; g_thermostat = true; g_nextT = g_now + 137; } }
    else if (k == "back") { setDial((uint16_t)(n * 256 / 10)); g_taken = 0; g_last9 = 0; g_thermostat = true; g_nextT = g_now + 137; }
    else if (k == "dial") setDial((uint16_t)(n * 256 / 10));
    else if (k == "target") satpart::settings.sat.fTargetTemp = n / 10.0f;
    else if (k == "honours") g_honours = n != 0;
    else if (k == "gates") g_open = n != 0;
    else if (k == "write16") { for (auto& f : g_stream) if (idOf(f) == (n ? 56 : 16)) f = frameOf(1, n ? 16 : 56, (uint16_t)(f & 0xFFFF)); }
    else if (k == "follow") {                           // the user switches Follow (its setter in settingStuff.ino)
      auto& s = satpart::state.sat; auto& c = satpart::settings.sat; const bool was = c.bFollowThermostat; c.bFollowThermostat = n != 0;
      s.bFollowAdoptPending = satpart::satFollowAdoptPendingNext(s.bFollowAdoptPending, c.bEnabled, c.bEnabled, was, c.bFollowThermostat, true); }
    else if (k == "sat") {                              // what satDisable() and satSendRestore() do with a pushed TC=, and the switch-on event of Follow
      auto& s = satpart::state.sat; auto& c = satpart::settings.sat;
      const bool was = c.bEnabled; c.bEnabled = g_sat = n != 0;
      s.bFollowAdoptPending = satpart::satFollowAdoptPendingNext(s.bFollowAdoptPending, was, c.bEnabled, c.bFollowThermostat, c.bFollowThermostat, true);
      if (!n) { s.iTCPushMs = 0; s.bPushRefused = false; s.bTCAccountedValid = false;
        if (satpart::_sat_tcPushed) { clearRemoteOverride(); satpart::_sat_tcPushed = false; } } }
    else if (k == "push") satpart::settings.sat.bPushSetpoint = n != 0;
    else if (k == "line") processOT(n ? "Thermostat connected" : "Thermostat disconnected", 0);
    else if (k == "mark") printf("%s mode=%d tc=%d shown=%d override=%d target=%d adopted=%d refused=%d lines=%d\n", v.c_str(), (int)otCurrentMode,
                                 satpart::g_tc, f88ToTenths(g_last9), (int)otRemoteOverride.mode, (int)lroundf(satpart::settings.sat.fTargetTemp * 10),
                                 satpart::g_adopt, (int)satpart::state.sat.bPushRefused,
                                 g_events == "Thermostat disconnected;Thermostat connected;" ? 2 : g_events == "Thermostat disconnected;" ? 1 : 0);
    else { fprintf(stderr, "unknown step %s\n", a.c_str()); return 4; }
  }
  return 0;
}
"""


def source(wrong=None):
    src, sat, core = dial.read(Path(alt.OTD_INO)), dial.read(follow.SAT_INO), dial.read(CORE_INO)
    has = NOTIFY in sat
    new = ""
    if has:                                     # the variables themselves are in the STUBS of the Follow test
        const = dial.span(sat, "static const uint32_t SAT_TC_RETURN_WAIT_MS", ";\n") if WAITS in sat else ""
        new = const + dial.fn(sat, NOTIFY) + (dial.fn(sat, WAITS) if WAITS in sat else "") + dial.fn(sat, STEP)
    tick = dial.span(sat, "    if (settings.sat.bPushSetpoint) {\n      ", "      satTCPushOff();\n    }\n")
    tokens = dial.span(core, "namespace {\n  const char picTok_NG[]", "\n}\n") + dial.fn(core, "static bool handlePICStatusToken(const char *buf) {")
    if has != ("satNotifyThermostat(" in tokens):
        raise RuntimeError("only one of SATcontrol.ino and OTGW-Core.ino has the repair")
    more = ("static void everyPass() { %s }\n" % ("satPushAgainStep();" if has else "")
            + "static bool hasOTCommandInterface() { return true; }\n"      # satTCPushOff() asks for it since TASK-3903
            + dial.fn(sat, "static void satTCPushOff() {")
            + "static void controlTick() {\n" + tick + "}\n" + TOKEN_STUBS + tokens + "void coreLine(const char* s) { handlePICStatusToken(s); }\n")
    part = joined.sat_part()
    end = part.rindex("}\n#undef F\n#undef PSTR\n")
    part = part[:end] + new.replace(NOTIFY, "static " + NOTIFY) + more + part[end:]
    if wrong:
        for i in range(0, len(WRONG[wrong]), 2):
            part = swap(part, *WRONG[wrong][i:i + 2])

    enums, statics, types = alt.lib_and_types()
    keep = ", bool keepState = false" if "bool keepState" in src else ""
    p = late.pre().replace("@APPLY@", "static void applyOTDirectMode(OTDirectMode newMode%s);" % keep)
    p = p.replace("@LIB_ENUMS@", enums).replace("@LIB_STATICS@", statics).replace("@TYPES@", types)
    p = swap(p, joined.STUB16, "static void onThermostatMsgID16(uint8_t msgType, uint16_t f88);\n")
    p = swap(p, 'static void processOT(const char* s, int) { g_events += s; g_events += ";"; }',
             'namespace satpart { void coreLine(const char*); }\nstatic void processOT(const char* s, int) { g_events += s; g_events += ";"; satpart::coreLine(s); }')
    s = alt.slices(src)
    rule = "" if joined.re.search(joined.RULE16, s, joined.re.M) else alt.construct(src, joined.RULE16) + "\n"
    world = swap(late.MAIN[:late.MAIN.index("int main(int argc")], "    if (id == 127) otMaster.response",
                 "    if (id == 127 || id == 9 || id == 100) otMaster.response")
    return p + s + late.extra(src, s) + rule + late.boot_tail(src) + part + joined.HOOK + world + MAIN


class PushAfterReturn(unittest.TestCase):
    """Temperatures in tenths: 210 is SAT's target, 180 the thermostat's own setpoint. shown = the last answer to MsgID 9, 0 = no override."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.fixed = WAITS in dial.read(follow.SAT_INO)
        cls.exe = cls.build("real")

    @classmethod
    def build(cls, name, wrong=None):
        cpp = Path(cls.tmp.name) / (name + ".cpp")
        cpp.write_text(joined.REVISION_INC + source(wrong), encoding="utf-8-sig")
        exe = alt.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if exe is None:
            raise unittest.SkipTest("no C++ compiler")
        return exe

    def go(self, steps, push=1, foll=0, honours=1, exe=None):
        p = subprocess.run([str(exe or self.exe), str(push), str(foll), str(honours)] + steps.split(), capture_output=True, text=True, timeout=120)
        if p.returncode:      # a crash is never a red result
            raise RuntimeError("harness exit %d: %s" % (p.returncode, p.stderr))
        rows = {}
        for line in p.stdout.splitlines():
            name, *rest = line.split()
            rows[name] = {k: int(v) for k, v in (t.split("=") for t in rest)}
        for r in rows.values():
            self.assertEqual(r["mode"], 1, "precondition: gateway mode: %s" % rows)
        return rows

    # --- red on the old code --------------------------------------------------------------------------------------------
    def check_return(self, exe=None):
        r = self.go("run=60 mark=before lose=20 run=20 mark=after run=600 mark=later", exe=exe)
        self.assertEqual((r["before"]["tc"], r["before"]["shown"], r["before"]["override"]), (1, 210, 2), "precondition: %s" % r)
        self.assertEqual(r["after"]["lines"], 2, "precondition: lost and back were both reported: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["shown"], r["after"]["target"]), (2, 210, 210), "back: the target once more, at once: %s" % r)
        self.assertEqual((r["later"]["tc"], r["later"]["shown"]), (2, 210), "and not again after that: %s" % r)

    def test_back_after_20_s_shows_the_target_of_sat_again(self):
        self.check_return()

    def check_long_absence(self, exe=None):
        r = self.go("run=60 lose=900 run=20 mark=after", exe=exe)
        self.assertEqual((r["after"]["tc"], r["after"]["shown"], r["after"]["refused"]), (2, 210, 0), "15 minutes away is no refusal: %s" % r)

    def test_back_after_15_minutes(self):
        self.check_long_absence()

    def test_each_loss_and_return_gives_one_push(self):
        r = self.go("run=60 lose=20 run=60 lose=20 run=60 lose=20 run=60 mark=end")
        self.assertEqual((r["end"]["tc"], r["end"]["shown"]), (4, 210), r)

    # --- with follow thermostat on: the thermostat decides. It writes MsgID 16 every 6 s, the control tick comes every 30 s: every phase
    #     between the two is tried, and one absence longer than the wait of 5 minutes.
    AWAY = tuple(range(20, 50)) + (400,)

    def check_not_changed(self, exe=None):
        for honours in (1, 0):
            for away in self.AWAY[::1 if honours else 5]:
                r = self.go("run=60 mark=before away=%d back=180 run=12 mark=after run=300 mark=later" % away, foll=1, honours=honours, exe=exe)
                self.assertEqual((r["before"]["tc"], r["before"]["adopted"]), (1, 0), "precondition: %s" % r)
                self.assertEqual((r["after"]["tc"], r["later"]["tc"], r["later"]["target"], r["later"]["adopted"]), (2, 2, 210, 0),
                                 "away %d s, nobody changed it: the target of SAT once more: %s" % (away, r))
                self.assertEqual(r["later"]["shown"], 210 if honours else r["later"]["shown"], r)

    def test_with_follow_on_and_nothing_changed_the_target_stays(self):
        self.check_not_changed()

    def check_changed(self, exe=None):
        for honours in (1, 0):
            for away in self.AWAY[::1 if honours else 5]:
                r = self.go("run=60 mark=before away=%d back=190 run=60 mark=after target=220 run=40 mark=next" % away, foll=1, honours=honours, exe=exe)
                self.assertEqual((r["before"]["tc"], r["before"]["adopted"]), (1, 0), "precondition: %s" % r)
                self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"], r["after"]["refused"]), (1, 190, 1, 0),
                                 "away %d s, the user changed it: that value counts and SAT sends nothing: %s" % (away, r))
                self.assertEqual(r["next"]["tc"], 2, "a target that changes after that is sent as always: %s" % r)

    def test_with_follow_on_a_change_during_the_loss_is_taken_over(self):
        self.check_changed()

    def test_with_follow_off_the_target_is_sent_also_after_a_change(self):
        r = self.go("run=60 away=20 back=190 run=20 mark=after")
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["shown"]), (2, 210, 210), r)

    def check_after_two_pushes(self, exe=None):
        r = self.go("run=60 target=220 run=60 mark=before away=20 back=180 run=60 mark=after", foll=1, exe=exe)
        self.assertEqual((r["before"]["tc"], r["before"]["shown"]), (2, 220), "precondition: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["shown"]), (3, 220, 220), "the pushed values are not its own setpoint: %s" % r)

    def test_after_two_pushes_its_own_setpoint_is_still_known(self):
        self.check_after_two_pushes()

    def check_after_an_adoption(self, exe=None):
        for back, want in ((190, (3, 220)), (180, (2, 180))):
            r = self.go("run=60 dial=190 run=60 mark=adopted target=220 run=60 mark=before away=20 back=%d run=60 mark=after" % back, foll=1, exe=exe)
            self.assertEqual((r["adopted"]["target"], r["before"]["tc"], r["before"]["shown"]), (190, 2, 220), "precondition: %s" % r)
            self.assertEqual((r["after"]["tc"], r["after"]["target"]), want, "since the user set 19.0 on it, 19.0 is its own setpoint: back with %d: %s" % (back, r))

    def test_a_setpoint_taken_over_earlier_is_its_own(self):
        self.check_after_an_adoption()

    def check_late_first_value(self, exe=None):
        # Its first MsgID 16 comes after the first TC= (our recordings have one with 113 s between two of them).
        r = self.go("write16=0 run=60 write16=1 run=20 mark=before away=20 back=180 run=30 mark=after", foll=1, honours=0, exe=exe)
        self.assertEqual((r["before"]["tc"], r["before"]["adopted"]), (1, 0), "precondition: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"]), (2, 210, 0), "a first value that is no echo is its own setpoint: %s" % r)

    def test_a_first_value_after_the_push(self):
        self.check_late_first_value()

    def check_late_echo(self, exe=None):
        # Its own setpoint was never seen: then the thermostat counts, as without the repair.
        r = self.go("write16=0 run=60 write16=1 dial=210 run=20 mark=before away=20 back=0 run=60 mark=zero dial=180 run=60 mark=after", foll=1, exe=exe)
        self.assertEqual((r["before"]["tc"], r["before"]["shown"], r["before"]["adopted"]), (1, 210, 0), "precondition: %s" % r)
        self.assertEqual((r["zero"]["tc"], r["zero"]["target"]), (1, 210), "0.0 is no setpoint, the wait goes on: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"]), (1, 180, 1), "own setpoint not known: its value is taken over: %s" % r)

    def test_a_first_value_that_is_an_echo(self):
        self.check_late_echo()

    def check_changed_to_an_old_echo(self, exe=None):
        # The first value it wrote was the 21.0 that SAT had pushed. SAT's target is 19.0 later, and during the loss somebody sets 21.0.
        r = self.go("write16=0 run=60 write16=1 dial=210 run=20 target=190 run=60 mark=before away=20 back=210 run=60 mark=after", foll=1, exe=exe)
        self.assertEqual((r["before"]["tc"], r["before"]["shown"], r["before"]["adopted"]), (2, 190, 0), "precondition: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"]), (2, 210, 1), "an echo is not its own setpoint: %s" % r)

    def test_a_change_to_a_value_that_was_an_echo_before(self):
        self.check_changed_to_an_old_echo()

    def check_changed_before_the_first_push(self, exe=None):
        # 19.0 is not the first value and was never adopted: nothing was pushed yet. It is its own setpoint all the same.
        r = self.go("run=12 dial=190 run=48 mark=before away=20 back=190 run=60 mark=after", foll=1, exe=exe)
        self.assertEqual((r["before"]["tc"], r["before"]["shown"], r["before"]["adopted"]), (1, 210, 0), "precondition: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"]), (2, 210, 0), "19.0 was its own setpoint before the push: %s" % r)

    def test_a_change_before_the_first_push(self):
        self.check_changed_before_the_first_push()

    def check_target_after_an_adoption(self, exe=None):
        # Taken over from the thermostat. A new target of the user goes out at the control tick, not after the next setpoint of the thermostat.
        r = self.go("run=60 away=20 back=160 run=10 mark=after write16=0 target=200 run=35 mark=new", foll=1, exe=exe)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"]), (1, 160, 1), "precondition: %s" % r)
        self.assertEqual((r["new"]["tc"], r["new"]["shown"]), (2, 200), "a target that changes after that goes out at the control tick: %s" % r)

    def test_a_new_target_right_after_an_adoption(self):
        self.check_target_after_an_adoption()

    def check_changed_and_lost_twice(self, exe=None):
        # Back for one second, so before its first setpoint, and lost again for longer than a control interval.
        r = self.go("run=60 away=20 back=180 run=1 mark=short away=40 mark=away back=160 run=60 mark=after", foll=1, exe=exe)
        self.assertEqual((r["short"]["tc"], r["away"]["tc"]), (1, 1), "nothing is sent while it is away again: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"]), (1, 160, 1), "the change counts: %s" % r)

    def test_changed_during_a_second_loss(self):
        self.check_changed_and_lost_twice()

    def check_sat_off_before_the_second_loss(self, exe=None):
        # SAT goes off while it waits for the first setpoint: its override is released. After that nothing is in force any more.
        r = self.go("run=60 away=20 back=180 run=1 sat=0 mark=off away=20 follow=0 sat=1 run=40 mark=on", foll=1, exe=exe)
        self.assertEqual((r["off"]["tc"], r["off"]["override"]), (1, 0), "precondition: %s" % r)
        self.assertEqual(r["on"]["tc"], 2, "SAT on again sends its target: %s" % r)

    def test_sat_off_before_the_second_loss(self):
        self.check_sat_off_before_the_second_loss()

    def check_kept_the_pushed_value(self, exe=None):
        for back in (210, 208):                 # 20.8: a thermostat that rounds
            r = self.go("run=60 away=20 back=%d run=20 mark=after run=60 mark=later" % back, foll=1, exe=exe)
            self.assertEqual((r["after"]["tc"], r["later"]["tc"], r["later"]["target"], r["later"]["adopted"]), (2, 2, 210, 0),
                             "it still shows the pushed value: sent once more, not taken over: %s" % r)

    def test_a_thermostat_that_kept_the_pushed_value(self):
        self.check_kept_the_pushed_value()

    def test_one_wrong_value_after_the_return_decides_nothing(self):
        r = self.go("run=60 away=20 back=50 run=6 mark=one dial=180 run=60 mark=after", foll=1)
        self.assertEqual((r["one"]["tc"], r["one"]["adopted"]), (1, 0), "precondition: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"]), (2, 210, 0), r)

    def check_no_value(self, exe=None):
        r = self.go("run=60 away=20 write16=0 back=180 run=290 mark=wait run=20 mark=sent run=300 mark=later", foll=1, exe=exe)
        self.assertEqual((r["wait"]["tc"], r["sent"]["tc"], r["later"]["tc"]), (1, 2, 2), "no setpoint in 5 minutes: the target goes out: %s" % r)

    def test_no_setpoint_after_the_return(self):
        self.check_no_value()

    def check_never_wrote_16(self, exe=None):
        r = self.go("write16=0 run=60 mark=before away=20 back=180 run=3 mark=after", foll=1, exe=exe)
        self.assertEqual((r["before"]["tc"], r["after"]["tc"]), (1, 2), "a thermostat that never wrote its setpoint: at once: %s" % r)

    def test_a_thermostat_that_never_writes_its_setpoint(self):
        self.check_never_wrote_16()

    def test_follow_switched_off_during_the_wait(self):
        r = self.go("run=60 away=20 write16=0 back=180 run=20 mark=wait follow=0 run=1 mark=off", foll=1)
        self.assertEqual((r["wait"]["tc"], r["off"]["tc"]), (1, 2), r)

    def test_follow_switched_on_during_the_loss_takes_the_thermostat(self):
        r = self.go("run=60 away=20 follow=0 follow=1 back=180 run=60 mark=after", foll=1)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"]), (1, 180, 1), r)

    def check_slow_to_follow(self, exe=None):
        # It showed 21.0 before; now it writes its own 18.0 a few times before (or without) following the new TC=.
        r = self.go("run=60 mark=before away=20 honours=0 back=180 run=60 mark=after", foll=1, exe=exe)
        self.assertEqual((r["before"]["tc"], r["before"]["shown"]), (1, 210), "precondition: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"]), (2, 210, 0), "its unchanged setpoint is no change by the user: %s" % r)

    def test_a_thermostat_that_is_slow_to_follow_is_not_taken_over(self):
        self.check_slow_to_follow()

    def check_push_off_during_the_loss(self, exe=None):
        # The second TC= is the TC=0 with which satTCPushOff() clears the pushed value once (TASK-3903): it goes out while the thermostat
        # is still away, and nothing more is sent when it is back.
        r = self.go("run=60 mark=on away=20 push=0 run=40 mark=off back=180 run=60 mark=after", foll=1, exe=exe)
        self.assertEqual((r["on"]["tc"], r["off"]["tc"]), (1, 2), "Push off clears the pushed TC= once: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"], r["after"]["shown"]), (2, 180, 1, 0),
                         "with Push off the thermostat leads, as before: %s" % r)

    def test_push_switched_off_during_the_loss_with_follow_on(self):
        self.check_push_off_during_the_loss()

    def check_loss_after_the_verdict(self, exe=None):
        r = self.go("run=60 gates=0 away=20 back=180 run=12 mark=held away=20 gates=1 run=3 mark=away back=180 run=12 mark=after", foll=1, exe=exe)
        self.assertEqual(r["held"]["tc"], 1, "precondition: SAT's loop held the push back: %s" % r)
        self.assertEqual(r["away"]["tc"], 1, "lost again: nothing is sent while the thermostat is away: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"]), (2, 210), "it still goes out, once: %s" % r)

    def test_lost_again_after_the_verdict(self):
        self.check_loss_after_the_verdict()

    def test_the_two_lines_of_the_pic(self):
        self.check_two_lines()

    def check_two_lines(self, exe=None):
        r = self.go("run=60 mark=before line=0 run=20 mark=lost line=1 run=1 mark=back run=600 mark=later", exe=exe)
        self.assertEqual([r[k]["tc"] for k in ("before", "lost", "back", "later")], [1, 1, 2, 2], "at once and once: %s" % r)

    # --- found by a second reader of the first version of the repair -----------------------------------------------------------
    def check_refusing_and_often_lost(self, exe=None):
        r = self.go("run=60 lose=20 run=60 mark=one lose=20 run=60 mark=two lose=20 run=60 mark=three", honours=0, exe=exe)
        self.assertEqual(r["one"]["refused"], 0, "precondition: lost before the 5 minutes of the verdict: %s" % r)
        self.assertEqual([r[k]["tc"] for k in ("one", "two", "three")], [2, 2, 2],
                         "a thermostat that never followed gets one extra push, not one at every return: %s" % r)

    def test_a_refusing_thermostat_that_is_often_lost_gets_one_extra_push(self):
        self.check_refusing_and_often_lost()

    def check_limit_lifted(self, exe=None):
        r = self.go("run=60 lose=20 run=60 lose=20 run=60 mark=no honours=1 target=220 run=60 mark=follows lose=20 run=20 mark=again",
                    honours=0, exe=exe)
        self.assertEqual((r["no"]["tc"], r["follows"]["tc"], r["follows"]["shown"]), (2, 3, 220), "precondition: %s" % r)
        self.assertEqual((r["again"]["tc"], r["again"]["shown"]), (4, 220), "it followed a push since, so the next return counts again: %s" % r)

    def test_after_it_followed_a_push_the_next_return_counts_again(self):
        self.check_limit_lifted()

    def check_sat_off_between(self, exe=None):
        # Off for less than one control interval: after a longer pause the control tick is due at once and sends TC= itself, repair or not.
        r = self.go("run=60 mark=before away=30 sat=0 back=180 run=5 mark=off sat=1 run=12 mark=on", foll=1, exe=exe)
        self.assertEqual((r["before"]["tc"], r["off"]["tc"], r["off"]["target"]), (1, 1, 210), "precondition: %s" % r)
        self.assertEqual((r["on"]["tc"], r["on"]["target"], r["on"]["adopted"]), (1, 180, 1),
                         "SAT was off in between: the setpoint of the thermostat counts, the old target is not sent: %s" % r)

    def test_sat_off_and_on_between_loss_and_return(self):
        self.check_sat_off_between()

    def check_later_loss(self, exe=None):
        r = self.go("run=60 line=0 run=400 mark=refused line=0 run=5 line=1 run=60 mark=after", honours=0, exe=exe)
        self.assertEqual((r["refused"]["tc"], r["refused"]["refused"]), (1, 1), "precondition: %s" % r)
        self.assertEqual(r["after"]["tc"], 1, "the first loss never got its return line; it does not count at the second: %s" % r)

    def test_a_loss_without_a_return_line_does_not_count_at_the_next(self):
        self.check_later_loss()

    def check_second_loss(self, exe=None):
        r = self.go("run=60 mark=before line=0 line=1 line=0 line=1 run=1 mark=after", exe=exe)
        self.assertEqual((r["before"]["tc"], r["after"]["tc"]), (1, 2), "lost again before the push went out: it still goes out, once: %s" % r)

    def test_a_second_loss_before_the_push_went_out(self):
        self.check_second_loss()

    # --- what must stay as it was ----------------------------------------------------------------------------------------
    def check_nothing_while_away(self, exe=None):
        r = self.go("run=60 away=300 mark=away", exe=exe)
        self.assertEqual((r["away"]["tc"], r["away"]["lines"]), (1, 1), "nothing is sent while the thermostat is away: %s" % r)

    def test_nothing_while_the_thermostat_is_away(self):
        self.check_nothing_while_away()

    def check_refused(self, exe=None):
        r = self.go("run=400 mark=before lose=20 run=600 mark=after", honours=0, exe=exe)
        self.assertEqual((r["before"]["tc"], r["before"]["refused"]), (1, 1), "precondition: refused after 5 minutes: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["refused"]), (1, 1), "a thermostat that refused gets no second push: %s" % r)

    def test_a_thermostat_that_refused_gets_no_second_push(self):
        self.check_refused()

    def test_a_refusal_is_forgotten_when_the_target_changes(self):
        r = self.go("run=400 lose=20 run=60 mark=before target=220 run=60 mark=after", honours=0)
        self.assertEqual((r["before"]["tc"], r["after"]["tc"]), (1, 2), "a new target still goes out: %s" % r)

    def check_adopted(self, exe=None):
        r = self.go("run=60 dial=190 run=60 mark=before lose=20 dial=190 run=300 mark=after", foll=1, exe=exe)
        self.assertEqual((r["before"]["tc"], r["before"]["target"], r["before"]["adopted"]), (1, 190, 1), "precondition: %s" % r)
        self.assertEqual((r["after"]["tc"], r["after"]["target"], r["after"]["adopted"]), (1, 190, 1), "a value taken from the thermostat is not sent back: %s" % r)

    def test_a_value_taken_from_the_thermostat_is_not_sent_back(self):
        self.check_adopted()

    def test_a_dial_change_after_the_return_is_still_taken_over(self):
        for honours in (1, 0):
            with self.subTest(honours=honours):
                r = self.go("run=60 lose=20 run=60 mark=back dial=190 run=60 mark=dialled", foll=1, honours=honours)
                self.assertEqual((r["back"]["target"], r["dialled"]["target"], r["dialled"]["adopted"]), (210, 190, 1), r)
                self.assertEqual(r["dialled"]["tc"], r["back"]["tc"], "no TC= goes back for it: %s" % r)

    def check_push_off(self, exe=None):
        r = self.go("run=60 mark=never", push=0, exe=exe)
        self.assertEqual(r["never"]["tc"], 0, "precondition: %s" % r)
        r = self.go("run=60 away=10 push=0 back=180 run=5 mark=off", exe=exe)
        self.assertEqual(r["off"]["tc"], 1, "Push setpoint was switched off while the thermostat was away: %s" % r)

    def test_push_off_sends_nothing(self):
        self.check_push_off()

    def test_a_target_that_changed_while_away_is_shown(self):
        r = self.go("run=60 away=60 target=220 run=60 mark=away back=180 run=60 mark=after run=600 mark=later")
        self.assertEqual((r["after"]["shown"], r["later"]["shown"]), (220, 220), r)
        self.assertEqual((r["away"]["tc"], r["after"]["tc"], r["later"]["tc"]), (2, 3, 3), r)

    def test_without_a_loss_nothing_is_repeated(self):
        r = self.go("run=1800 mark=end")
        self.assertEqual((r["end"]["tc"], r["end"]["shown"]), (1, 210), r)

    def test_the_step_runs_behind_the_gates_of_the_loop(self):
        sat = dial.read(follow.SAT_INO)
        if not self.fixed:
            self.skipTest("code from before the fix")
        at = [sat.index(t) for t in ("  if (satBootSilenceStep()) return;", "  if (satOtLinkStep()) return;", "  if (satRestartStep()) return;", "  satPushAgainStep(); ")]
        self.assertEqual(at, sorted(at))
        self.assertEqual(sat.count("satPushAgainStep();"), 1)
        self.assertLess(at[-1], sat.index("if (!satPushWaits()) satEnqueueIfChangedTC("), "the step has to run before the control tick of the same pass")

    # --- each rule above can go red ------------------------------------------------------------------------------------------
    def red(self, name, check, message):
        if not self.fixed:
            self.skipTest("code from before the fix")
        with self.assertRaisesRegex(AssertionError, message):
            check(self.build(name, name))

    def test_can_go_red_only_at_the_control_tick(self):
        self.red("only_at_the_control_tick", self.check_two_lines, "at once and once")

    def test_can_go_red_also_after_a_refusal(self):
        self.red("also_after_a_refusal", self.check_refused, "that refused gets no second push")

    def test_can_go_red_also_an_adopted_value(self):
        self.red("also_an_adopted_value", self.check_adopted, "is not sent back")

    def test_can_go_red_sent_at_the_loss(self):
        self.red("sent_at_the_loss", self.check_nothing_while_away, "nothing is sent while the thermostat is away")

    def test_can_go_red_push_setting_not_read(self):
        self.red("push_setting_not_read", self.check_push_off, "was switched off while the thermostat was away")

    def test_can_go_red_again_and_again(self):
        self.red("again_and_again", self.check_return, "back: the target once more, at once")

    def test_can_go_red_no_limit_on_extra_pushes(self):
        self.red("no_limit_on_extra_pushes", self.check_refusing_and_often_lost, "gets one extra push, not one at every return")

    def test_can_go_red_limit_never_lifted(self):
        self.red("limit_never_lifted", self.check_limit_lifted, "so the next return counts again")

    def test_can_go_red_mark_survives_sat_off(self):
        self.red("mark_survives_sat_off", self.check_sat_off_between, "the old target is not sent")

    def test_can_go_red_mark_kept_at_a_later_loss(self):
        self.red("mark_kept_at_a_later_loss", self.check_later_loss, "it does not count at the second")

    def test_can_go_red_second_loss_drops_the_push(self):
        self.red("second_loss_drops_the_push", self.check_second_loss, "it still goes out, once")

    def test_can_go_red_with_follow_on(self):
        cases = {
            "loss_after_the_verdict_drops_the_push": (self.check_loss_after_the_verdict, "nothing is sent while the thermostat is away"),
            "sent_without_looking": (self.check_changed, "that value counts and SAT sends nothing"),
            "tick_sends_during_the_wait": (self.check_changed, "that value counts and SAT sends nothing"),
            "wait_counts_from_the_push": (self.check_changed, "that value counts and SAT sends nothing"),
            "wait_without_an_end": (self.check_no_value, "no setpoint in 5 minutes"),
            "waits_for_a_thermostat_that_never_writes": (self.check_never_wrote_16, "at once"),
            "own_setpoint_not_compared": (self.check_not_changed, "the target of SAT once more"),
            "pushed_setpoint_not_compared": (self.check_kept_the_pushed_value, "sent once more, not taken over"),
            "own_setpoint_is_an_echo": (self.check_after_two_pushes, "the pushed values are not its own setpoint"),
            "own_setpoint_not_from_an_adoption": (self.check_after_an_adoption, "19.0 is its own setpoint"),
            "own_setpoint_not_from_before_the_push": (self.check_changed_before_the_first_push, "19.0 was its own setpoint before the push"),
            "own_setpoint_not_from_a_late_first_value": (self.check_late_first_value, "a first value that is no echo"),
            "own_setpoint_is_a_late_echo": (self.check_changed_to_an_old_echo, "an echo is not its own setpoint"),
            "no_new_baseline": (self.check_slow_to_follow, "is no change by the user"),
            "zero_is_a_value": (self.check_late_echo, "0.0 is no setpoint"),
            "verdict_with_push_off": (self.check_push_off_during_the_loss, "with Push off the thermostat leads"),
            "mark_survives_an_adoption": (self.check_target_after_an_adoption, "a target that changes after that"),
            "tick_sends_during_a_second_loss": (self.check_changed_and_lost_twice, "nothing is sent while it is away again"),
            "second_loss_remembers_a_released_push": (self.check_sat_off_before_the_second_loss, "SAT on again sends its target"),
        }
        for name, (check, message) in cases.items():
            with self.subTest(wrong=name):
                self.red(name, check, message)
        tested = set(cases) | {n for n in WRONG if hasattr(self, "test_can_go_red_" + n)}
        self.assertEqual(set(WRONG) - tested, set(), "a wrong variant without a test")


if __name__ == "__main__":
    unittest.main(verbosity=2)
