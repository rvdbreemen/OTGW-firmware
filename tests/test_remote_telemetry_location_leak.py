#!/usr/bin/env python3
"""Location leak in the remote telemetry debug-token path (ADR-302 Must "round to 0.1 degree", ADR-318 Must Not, ADR-337).

The token encoder stored a printf argument as the float32 of the FULL value, because dbgConv() skipped the precision of "%.1f", and the
whole text of a "%.Ns" argument. SATweather.ino prints the weather request location with "%.1f" (a float32 setting, 5 decimals saved),
so the record held the coordinate at full float32 precision while the telnet line shows 0.1 degree.

What runs: the REAL rtel::dbgPrintfTokens / DbgArgs / dbgConv (RemoteTelemetryCodec.h) and the REAL remoteTelemetryPrintf() with its token
and raw branches (cut out of RemoteTelemetryDevice.h, one contiguous piece, as test_remote_telemetry_ram_text_real.py does), on the fake
memory map of tests/remote_telemetry_location_leak.cpp. NOT run: the DEBUG macros, the upload, the decoder (the host decoder
tools/remote-telemetry/otrec.py is checked in test_remote_telemetry_location_leak_decode.py against the same encoder bytes is not part
of this file). All values are synthetic.

Red/green on another tree: OTGW_FW_DIR points at another copy of src/OTGW-firmware (a git worktree of the old commit gives the red run).
Run: python tests/test_remote_telemetry_location_leak.py
"""
import os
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


def read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def run_harness():
    if "r" in _cache:
        return _cache["r"]
    device = read(FW / "RemoteTelemetryDevice.h")
    a = device.index(START)
    b = device.index(END, a) + len(END)
    out = Path(tempfile.mkdtemp(prefix="rtel_locleak_"))
    (out / "real_pieces.inc").write_text(device[a:b], encoding="utf-8")
    exe = out / ("locleak.exe" if sys.platform.startswith("win") else "locleak")
    ok, log = host_cxx_build([CPP], exe, includes=[out, FW], workdir=out)
    if not ok:
        _cache["r"] = (None, log)
        return _cache["r"]
    p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    if "SETUP_FAIL" in p.stdout:
        _cache["r"] = (None, "SKIP " + p.stdout.strip())
        return _cache["r"]
    rows = {}
    for line in p.stdout.splitlines():
        name, _, rest = line.partition(" ")
        rows[name] = rest
    _cache["r"] = (rows, p.stdout + (p.stderr or ""))
    return _cache["r"]


class LocationLeak(unittest.TestCase):
    rows = None

    @classmethod
    def setUpClass(cls):
        cls.rows, cls.log = run_harness()
        if cls.rows is None and cls.log.startswith("SKIP "):
            raise unittest.SkipTest(cls.log[5:])
        if cls.rows is None:
            raise AssertionError("the harness did not build:\n" + cls.log[-3000:])

    def case(self, name):
        self.assertIn(name, self.rows, f"case {name} missing from the harness output:\n{self.log}")
        self.assertTrue(self.rows[name].startswith("ok"), f"{name} FAIL: {self.rows[name]}")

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

    def test_ac2_muted_echo_lines_leave_nothing_in_the_record(self):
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


class MqttPayloadEchoWiring(unittest.TestCase):
    """The three debug lines of MQTTstuff.ino that carried the payload of a location command (weather_lat / weather_lon) as a RAM %s.
    A source-text check, not a behaviour run: MQTTstuff.ino cannot be compiled on the host (GNU statement expressions in the DEBUG macros,
    WiFi, FreeRTOS). The behaviour is closed on the bench (TASK follow-up AC: an MQTT weather_lat command with a synthetic value at four
    decimals, then the downloaded recording holds no such value). The EV_MQTT_IN event that holds the command at 0.1 degree is tested in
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
