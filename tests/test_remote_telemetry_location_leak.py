#!/usr/bin/env python3
"""Location leak in the remote telemetry debug-token path (ADR-302 Must "round to 0.1 degree", ADR-318 Must Not, ADR-337).

The token encoder stored a printf argument as the float32 of the FULL value, because dbgConv() skipped the precision of "%.1f", and the
whole text of a "%.Ns" argument. SATweather.ino prints the weather request location with "%.1f" (a float32 setting, 5 decimals saved),
so the record held the coordinate at full float32 precision while the telnet line shows 0.1 degree.

What runs: the REAL rtel::dbgPrintfTokens / DbgArgs / dbgConv (RemoteTelemetryCodec.h) and the REAL remoteTelemetryPrintf() with its token
and raw branches (cut out of RemoteTelemetryDevice.h, one contiguous piece, as test_remote_telemetry_ram_text_real.py does), on the fake
memory map of tests/remote_telemetry_location_leak.cpp. NOT run: the DEBUG macros, the upload, and the decoder
(tools/remote-telemetry/otrec.py is not exercised here; the decoder side is read on the bench from a downloaded recording).
P4 (one rounding rule) runs the real diagLocationTenth() and diagRoundTenth() of localRecording.h against the real encoder over the whole
2-decimal UI grid; with -DNO_HELPER the harness is the code from before P4 and must go red (class Mutants). All values are synthetic.

P4c (class TheRealSettingsWriter) runs the REAL settings.ini writer: dtostrf() of the Arduino-ESP32 core (cores/esp32/stdlib_noniso.c in the
PlatformIO packages; it is not printf, it adds half a unit of the last decimal and truncates), writeJsonFloatKV() and every writeJsonFloatKV(...)
line of settingStuff.ino whose key ends in lat or lon, cut out as they are. The text it writes is read back by the real diagRedactSetting() and
must give the helper's value: zero mismatches over the UI grid and 200,000 six-decimal inputs. STUBBED: File (collects what printf_P writes), F(),
the separator and the settings struct. NOT run: the file system, the parser of settings.ini. Without the core on the machine (the NAS image has no
PlatformIO packages) the class is skipped and says so; every other class needs no core.

Red/green on another tree: OTGW_FW_DIR points at another copy of src/OTGW-firmware (a git worktree of the old commit gives the red run);
OTGW_SETTING_INO points at another settingStuff.ino (the writer text), PLATFORMIO_CORE_DIR at another PlatformIO core.
Run: python tests/test_remote_telemetry_location_leak.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

FW = Path(os.environ.get("OTGW_FW_DIR", HERE.parent / "src" / "OTGW-firmware"))
CPP = HERE / "remote_telemetry_location_leak.cpp"
START = "static int64_t remoteTelemetryNowUs() {"
END = "void remoteTelemetryEvResponse(const char *text, size_t n) { remoteTelemetryEvText(rtel::EV_RESPONSE, text, n); }\n"
_cache = {}
SETTING_INO = Path(os.environ.get("OTGW_SETTING_INO", FW / "settingStuff.ino"))
WRITER_LINE = re.compile(r'^[ \t]*writeJsonFloatKV\(file, F\("[A-Za-z_]*(?:lat|lon)"\),[^;\n]*\);[^\n]*$', re.M)


def read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def core_dtostrf_source():
    """stdlib_noniso.c of the Arduino-ESP32 core in the PlatformIO packages, or None when this machine has none."""
    roots = []
    if os.environ.get("PLATFORMIO_CORE_DIR"):
        roots.append(Path(os.environ["PLATFORMIO_CORE_DIR"]))
    roots += [Path("D:/DevData/platformio"), Path.home() / ".platformio"]
    for r in roots:
        p = r / "packages" / "framework-arduinoespressif32" / "cores" / "esp32" / "stdlib_noniso.c"
        if p.is_file():
            return p
    return None


def cut_function(text, header_re):
    """The text of one function: from its header to the brace that closes it (these functions hold no brace in a string or comment)."""
    m = re.search(header_re, text, re.M)
    if not m:
        raise ValueError("function header not found: " + header_re)
    depth, i = 0, text.index("{", m.start())
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[m.start():j + 1]
    raise ValueError("no closing brace for " + header_re)


def real_writer_pieces():
    """real_writer.inc: dtostrf(), writeJsonFloatKV() and the location writer lines, as they are in the sources."""
    dtostrf = cut_function(read(core_dtostrf_source()), r"^char \*dtostrf\(")
    setting = read(SETTING_INO)
    writer = cut_function(setting, r"^static void writeJsonFloatKV\(")
    lines = WRITER_LINE.findall(setting)
    return ("// dtostrf() of the Arduino-ESP32 core, cut from stdlib_noniso.c\n" + dtostrf + "\n\n// writeJsonFloatKV() of settingStuff.ino\n" + writer +
            "\n\n// the location lines of writeSettings(), unchanged\nstatic void realLocationWriterLines(File &file) {\n" + "\n".join(lines) + "\n}\n")


def run_harness(defines=()):
    # a tree from before P4 has no diagLocationTenth(): build the harness as that code (the line is handed the raw float), so the old tree runs red
    if "NO_HELPER" not in defines and "diagLocationTenth" not in read(FW / "localRecording.h"):
        defines = tuple(defines) + ("NO_HELPER",)
    key = tuple(defines)
    if key in _cache:
        return _cache[key]
    device = read(FW / "RemoteTelemetryDevice.h")
    a = device.index(START)
    b = device.index(END, a) + len(END)
    out = Path(tempfile.mkdtemp(prefix="rtel_locleak_"))
    (out / "real_pieces.inc").write_text(device[a:b], encoding="utf-8")
    if "WITH_REAL_WRITER" in defines:
        try:
            (out / "real_writer.inc").write_text(real_writer_pieces(), encoding="utf-8")
        except (OSError, ValueError) as e:
            _cache[key] = (None, "the real writer could not be cut out: " + repr(e))
            return _cache[key]
    exe = out / ("locleak.exe" if sys.platform.startswith("win") else "locleak")
    ok, log = host_cxx_build([CPP], exe, includes=[out, FW], workdir=out, defines=list(defines))
    if not ok:
        _cache[key] = (None, log)
        return _cache[key]
    p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=300)
    if "SETUP_FAIL" in p.stdout:
        _cache[key] = (None, "SETUP_FAIL " + p.stdout.strip())
        return _cache[key]
    rows = {}
    for line in p.stdout.splitlines():
        name, _, rest = line.partition(" ")
        rows[name] = rest
    _cache[key] = (rows, p.stdout + (p.stderr or ""))
    return _cache[key]


class HarnessCase(unittest.TestCase):
    rows = None

    @classmethod
    def setUpClass(cls):
        cls.rows, cls.log = run_harness()
        if cls.rows is None:
            # a harness that cannot run is red, never a skip: a skip would read as green (architect second read, 2026-12-12)
            raise AssertionError("the harness did not build or could not set up its fake memory map:\n" + cls.log[-3000:])

    def case(self, name):
        self.assertIn(name, self.rows, f"case {name} missing from the harness output:\n{self.log}")
        self.assertTrue(self.rows[name].startswith("ok"), f"{name} FAIL: {self.rows[name]}")


class LocationLeak(HarnessCase):
    # the harness is sound
    def test_setup_the_weather_line_takes_the_token_branch(self):
        self.case("SETUP_WEATHER_LINE_TAKES_THE_TOKEN_BRANCH")

    # the leak
    def test_a_full_precision_coordinate_is_not_in_the_record(self):
        self.case("LOC_WEATHER_FETCH_FULL_PRECISION_ABSENT")

    def test_the_record_holds_the_value_the_line_printed(self):
        self.case("LOC_WEATHER_FETCH_STORES_THE_PRINTED_VALUE")

    def test_ac1_synthetic_full_input_is_absent(self):
        self.case("LOC_AC1_SYNTHETIC_FULL_INPUT_ABSENT")

    def test_ac1_synthetic_stores_the_zero_point_one_value(self):
        self.case("LOC_AC1_SYNTHETIC_STORES_THE_ZERO_POINT_ONE_VALUE")

    def test_ac1_synthetic_stays_on_the_token_path(self):
        self.case("LOC_AC1_SYNTHETIC_STAYS_ON_THE_TOKEN_PATH")

    def test_setup_the_unmuted_echo_lines_are_seen(self):
        self.case("SETUP_ECHO_LINES_ARE_SEEN_WHEN_UNMUTED")

    def test_ac2_recorder_side_a_muted_task_leaves_nothing_in_the_record(self):
        # stubbed mute: green on the old code too; the real echo sites are tests/test_mqtt_echo_mute_real.py
        self.case("ECHO_MUTED_LINES_LEAVE_NOTHING_IN_THE_RECORD")

    def test_stored_number_equals_printed_number_over_a_sweep(self):
        self.case("ROUND_STORED_EQUALS_PRINTED_SWEEP")

    def test_percent_dot_n_s_cuts_a_flash_string(self):
        self.case("STR_PRECISION_CUTS_A_FLASH_STRING")

    def test_percent_dot_n_s_cuts_a_ram_string(self):
        self.case("STR_PRECISION_CUTS_A_RAM_STRING")

    # controls
    def test_control_value_on_the_grid_is_stored(self):
        self.case("CONTROL_ONE_DECIMAL_VALUE_ON_THE_GRID_IS_STORED")

    def test_control_percent_f_stores_the_value(self):
        self.case("CONTROL_NO_PRECISION_STORES_THE_VALUE")

    def test_three_decimals_are_stored_at_three(self):
        self.case("ROUND_THREE_DECIMALS_ARE_STORED_AT_THREE")

    def test_no_precision_means_six_decimals(self):
        self.case("ROUND_NO_PRECISION_MEANS_SIX_DECIMALS")

    def test_control_percent_s_without_precision_is_whole(self):
        self.case("CONTROL_STRING_WITHOUT_PRECISION_IS_WHOLE")

    def test_control_nan_stays_a_token(self):
        self.case("CONTROL_NAN_IS_NOT_ROUNDED_AND_STAYS_A_TOKEN")

    def test_control_a_double_that_is_not_float32_goes_raw_at_the_printed_precision(self):
        self.case("CONTROL_NON_FLOAT32_DOUBLE_GOES_RAW_AT_THE_PRINTED_PRECISION")


class OneRoundingRule(HarnessCase):
    """TASK-3423 P4: a debug line and the text paths give the same 0.1 degree value."""

    def test_the_two_text_paths_agree_over_the_ui_grid(self):
        self.case("P4_UI_TEXT_AND_PUBLISH_TEXT_AGREE")

    def test_a_debug_line_records_the_text_rule_value_over_the_ui_grid(self):
        self.case("P4_DEBUG_LINE_MATCHES_THE_TEXT_RULE_ON_THE_UI_GRID")

    def test_values_ending_in_five_round_away_from_zero(self):
        self.case("P4_X_X5_VALUES_ROUND_AWAY_FROM_ZERO")

    def test_minus_zero_is_gone(self):
        self.case("P4_MINUS_ZERO_IS_GONE")

    def test_just_below_the_tie_rounds_down(self):
        self.case("P4_JUST_BELOW_THE_TIE_ROUNDS_DOWN")

    def test_nan_and_infinity_pass_through(self):
        self.case("P4_NAN_AND_INF_PASS_THROUGH")


class OneRuleOnTheTextPaths(HarnessCase):
    """TASK-3423 P4b (architect second read): the text paths start from the stored float32, like the helper. Red on the code before the fix."""

    def test_the_settings_ini_text_agrees_with_the_helper_over_the_ui_grid(self):
        self.case("P4B_FILE_TEXT_MATCHES_THE_RULE_ON_THE_UI_GRID")

    def test_the_typed_text_agrees_with_the_helper_over_the_ui_grid(self):
        self.case("P4B_TYPED_TEXT_MATCHES_THE_RULE_ON_THE_UI_GRID")

    def test_the_publish_text_agrees_with_the_helper_over_the_ui_grid(self):
        self.case("P4B_PUBLISH_TEXT_MATCHES_THE_RULE_ON_THE_UI_GRID")

    def test_six_decimal_input_agrees_on_every_path(self):
        self.case("P4B_SIX_DECIMAL_INPUT_AGREES_ON_EVERY_PATH")

    def test_one_value_on_every_path_for_44_149979(self):
        self.case("P4B_44_149979_IS_ONE_VALUE_ON_EVERY_PATH")

    def test_the_grammar_check_is_kept(self):
        self.case("P4B_NOT_A_PLAIN_NUMBER_STAYS_SET_OR_MASKED")


class TheRealSettingsWriter(unittest.TestCase):
    """TASK-3423 P4c: the text the REAL settings.ini writer writes (dtostrf of the core, writeJsonFloatKV and its location lines of
    settingStuff.ino), read back by the real diagRedactSetting(), gives the helper's value. Replaces the informational residual row of the
    5-decimal file text: since TASK-3341 slice B the file is written at 4 decimals, and 4 decimals must give exactly zero mismatches."""

    @classmethod
    def setUpClass(cls):
        if core_dtostrf_source() is None:
            raise unittest.SkipTest("the Arduino-ESP32 core (PlatformIO package framework-arduinoespressif32) is not on this machine: the real "
                                    "dtostrf() cannot be cut out; set PLATFORMIO_CORE_DIR to run this class")
        cls.rows, cls.log = run_harness(("WITH_REAL_WRITER",))
        if cls.rows is None:
            raise AssertionError("the WITH_REAL_WRITER harness did not build or set up (a writer line that reads a field the stub does not have "
                                 "ends here too):\n" + cls.log[-3000:])

    def case(self, name):
        self.assertIn(name, self.rows, f"case {name} missing from the harness output:\n{self.log}")
        self.assertTrue(self.rows[name].startswith("ok"), f"{name} FAIL: {self.rows[name]}")

    def test_the_writer_writes_locationlat_and_locationlon(self):
        self.case("P4C_WRITER_WRITES_THE_LOCATION_KEYS")

    def test_the_writer_text_has_at_most_four_decimals(self):
        self.case("P4C_WRITER_TEXT_HAS_AT_MOST_FOUR_DECIMALS")

    def test_the_writer_text_agrees_with_the_helper_over_the_ui_grid(self):
        self.case("P4C_WRITER_TEXT_MATCHES_THE_RULE_ON_THE_UI_GRID")

    def test_the_writer_text_agrees_with_the_helper_on_six_decimal_input(self):
        self.case("P4C_WRITER_TEXT_MATCHES_THE_RULE_ON_SIX_DECIMAL_INPUT")

    def test_the_writer_text_agrees_with_the_helper_at_every_float_near_a_tie(self):
        # exhaustive where a one-step text difference can change the 0.1 degree value: every float32 within 2e-4 of each of the 3,600 ties
        self.case("P4C_WRITER_TEXT_MATCHES_THE_RULE_AT_EVERY_FLOAT_NEAR_A_TIE")

    def test_the_information_row_is_there(self):
        # how often the real dtostrf() text differs from printf at the same decimals: what limits the number above, not a pass/fail
        self.assertTrue(self.rows.get("P4C_WRITER_TEXT_DIFFERS_FROM_PRINTF", "").startswith("ok"), self.log[-1500:])


class Mutants(unittest.TestCase):
    """The code before P4: the debug line is handed the raw float (the harness built with -DNO_HELPER). Red on the architect's emulation."""

    @classmethod
    def setUpClass(cls):
        cls.rows, cls.log = run_harness(("NO_HELPER",))
        if cls.rows is None:
            raise AssertionError("the NO_HELPER harness did not build:\n" + cls.log[-3000:])

    def test_without_the_helper_the_line_disagrees_with_the_text_rule_on_2700_values_plus_8_minus_zeros(self):
        """2700 rounding differences is the architect's emulation and mine (2,700 of 54,002); the 8 more are -0.01 to -0.04 as latitude and
        longitude, where the encoder records a minus zero and the text rule gives plus zero."""
        row = self.rows["P4_DEBUG_LINE_MATCHES_THE_TEXT_RULE_ON_THE_UI_GRID"]
        self.assertTrue(row.startswith("FAIL"), row)
        self.assertIn("2708 of 54002 values", row)
        self.assertIn("2700 rounding differences and 8 that differ only in the sign of zero", row)

    def test_without_the_helper_a_tie_value_is_rounded_the_other_way(self):
        self.assertTrue(self.rows["P4_X_X5_VALUES_ROUND_AWAY_FROM_ZERO"].startswith("FAIL"), self.rows["P4_X_X5_VALUES_ROUND_AWAY_FROM_ZERO"])


class LocationLinesUseTheHelper(unittest.TestCase):
    """A source-text check, said plainly: SATweather.ino cannot be compiled on the host. The two lines that print the weather location are
    the only debug statements that name a location float; every one of them must pass it through diagLocationTenth(). The behaviour of the
    helper and of the line the encoder stores is the harness above; the real lines are seen on the bench (the 'Weather: fetching' line)."""

    NAMES = ("fLat", "fLon", "fReqLat", "fReqLon")   # fLat/fLon: settings.location (TASK-3341) replaced fWeatherLat/fWeatherLon

    @staticmethod
    def debug_statements(text):
        out = []
        for m in re.finditer(r"\b(Debug[A-Za-z]*|MQTTDebug[A-Za-z]*|OTDebug[A-Za-z]*)\s*\(", text):
            j, depth = m.end() - 1, 0
            for k in range(j, len(text)):
                depth += (text[k] == "(") - (text[k] == ")")
                if depth == 0:
                    out.append(text[m.start():k + 1])
                    break
        return out

    @classmethod
    def unwrapped(cls, text):
        bad = []
        for st in cls.debug_statements(text):
            for n in cls.NAMES:
                for hit in re.finditer(r"\b" + n + r"\b", st):
                    if not st[:hit.start()].rstrip().endswith("diagLocationTenth(") and not re.search(r"diagLocationTenth\(\s*[\w.>-]*$", st[:hit.start()]):
                        bad.append(st.split("(")[0] + " ... " + n)
        return bad

    def test_every_debug_statement_that_prints_a_location_float_goes_through_the_helper(self):
        bad = []
        files = sorted(FW.glob("*.ino")) + sorted(FW.glob("*.h"))
        seen = 0
        for f in files:
            t = read(f)
            seen += sum(len(re.findall(r"\b" + n + r"\b", t)) for n in self.NAMES)
            bad += [f.name + ": " + b for b in self.unwrapped(t)]
        self.assertGreater(seen, 5, "the scan did not see the location floats")
        self.assertEqual(bad, [], "debug statements that print a location float without diagLocationTenth()")

    def test_the_two_weather_lines_are_wrapped(self):
        t = read(FW / "SATweather.ino")
        for needle in ("Coords        :", "Weather: fetching, location"):
            i = t.index(needle)
            st = t[i:t.index(";", i)]
            self.assertEqual(st.count("diagLocationTenth("), 2, needle)

    def test_mutant_a_line_without_the_helper_is_caught(self):
        t = read(FW / "SATweather.ino")
        bad = t.replace("diagLocationTenth(_wxWork.fReqLat)", "_wxWork.fReqLat", 1)
        self.assertNotEqual(bad, t)
        self.assertTrue(self.unwrapped(bad), "the scan missed a raw location float in a debug line")


class MqttPayloadEchoWiring(unittest.TestCase):
    """The three debug lines of MQTTstuff.ino that carried the payload of a location command (weather_lat / weather_lon) as a RAM %s.
    A source-text check, not a behaviour run: MQTTstuff.ino cannot be compiled on the host (GNU statement expressions in the DEBUG macros,
    WiFi, FreeRTOS). The behaviour of the two echo sites is tests/test_mqtt_echo_mute_real.py (real MQTTstuff.ino blocks); the bench closes the rest
    (AC6: an MQTT weather_lat command with a synthetic value at four decimals, then the downloaded recording holds no such value). The EV_MQTT_IN event that holds the command at 0.1 degree is tested in
    test_remote_telemetry_privacy_sample.py."""

    @classmethod
    def setUpClass(cls):
        cls.src = read(FW / "MQTTstuff.ino")

    def muted(self, needle):
        i = self.src.index(needle)
        before = self.src.rfind("remoteTelemetryMute(true);", 0, i)
        off_before = self.src.rfind("remoteTelemetryMute(false);", 0, i)
        after = self.src.find("remoteTelemetryMute(false);", i)
        nxt_on = self.src.find("remoteTelemetryMute(true);", i)
        return before > off_before and after != -1 and (nxt_on == -1 or after < nxt_on) and i - before < 900 and after - i < 400

    def test_the_sat_command_echo_is_telnet_only(self):
        self.assertTrue(self.muted('MQTTDebugTf(PSTR("MQTT SAT cmd: %s [%s]'), "the MQTT SAT cmd line is not inside a remoteTelemetryMute pair")

    def test_the_arrival_echo_is_telnet_only(self):
        self.assertTrue(self.muted('DebugT(F("Message arrived on topic [")'), "the Message arrived line is not inside a remoteTelemetryMute pair")

    def test_the_coordinate_rejection_line_carries_no_value(self):
        i = self.src.index("static void _satSetCoordinate(")
        body = self.src[i:self.src.index("\n}\n", i)]
        line = next(l for l in body.splitlines() if "ignored" in l and "DebugTf" in l)
        self.assertNotIn("%s]", line.replace("%s ignored", ""), "the rejection line prints the received value")
        self.assertNotRegex(line, r"key,\s*v\b", "the rejection line passes the received value")


if __name__ == "__main__":
    unittest.main(verbosity=2)
