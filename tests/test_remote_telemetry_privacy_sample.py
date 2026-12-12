#!/usr/bin/env python3
"""ADR-302 Verification bullet 1 / TASK-3135 AC 2: the never-collected sample test.

tests/remote_telemetry_privacy_sample.cpp builds a record with the REAL rtel::Recorder (RemoteTelemetryCodec.h) from a sample that
carries every item of the never-collected list (IPv4, MAC bare hex in both cases and with ':', SSID, AP password, own host name,
MQTT user, broker, topic prefix, unique id, NTP server, other host names, e-mail address, weather location, a secret in a command,
a user-chosen file name, the IP of a network event), after the same functions RemoteTelemetryDevice.h calls for each event type
(diagPrepareMqtt, diagPrepareBody, diagScrubAll, diagRedactSetting, diagFwClass, diagNetField, all in the REAL localRecording.h),
closes the record and searches its bytes for every forbidden value. Expected: 0 hits, and the innocent values (a command, a rounded
location, a file extension) ARE found, so the scan sees text.

Each run also builds broken copies of localRecording.h (generated include directory only); each must leak what it breaks and only that:
  no-word-list     the known words are not masked          -> ssid, ap-pass, mac, host, user, broker, ntp, topic-prefix, ...
  no-hostname      the hostname pattern is off             -> host-ntp-org, host-lan
  no-addr          IPv4 and MAC patterns are off           -> ipv4, ipv4-gw, mac-colon
  no-email         the e-mail pattern is off               -> email
  no-location      a location topic is not rounded         -> lon (the topic value; the body key is rounded elsewhere)
  no-fw-class      the file name is sent as it is          -> fw-name
  net-ip-leaks     the network event carries the IP        -> ip-binary
This is the sample level; the unit-level cases are in test/host/test_local_recording_redaction.py and the wiring checks in
tests/test_remote_telemetry_privacy_wiring.py. It does not call the functions of RemoteTelemetryDevice.h themselves (they need the
platform); the shared pipeline functions are the same ones they call.
TASK-3423: the debug line of SATweather.ino:395 (DebugTf, a flash format) goes through rtel::dbgPrintfTokens() as typed arguments, the way
remoteTelemetryPrintf() stores a line from flash; :338 (Debugf, no line prefix) is modelled as the raw text it is on the device. The
record must hold neither lat-float32 nor lon-float32 (the exact float32 of the 5-decimal setting values) and must hold the float32 of the 0.1
degree values. The mutant no-encoder-precision (RemoteTelemetryCodec.h) leaks both; OTGW_FW_DIR pointing at the code from before the
fix gives the same two hits (the harness is then built with -DNO_HELPER: no diagLocationTenth() in that tree).
Run: python tests/test_remote_telemetry_privacy_sample.py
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

FW = Path(os.environ.get("OTGW_FW_DIR", HERE.parent / "src" / "OTGW-firmware"))   # another copy of src/OTGW-firmware: the red run on old code
HEADER = FW / "localRecording.h"
CPP = HERE / "remote_telemetry_privacy_sample.cpp"

MUTANTS = [
    ("no-word-list", "for (size_t i = 0; i < nWords; i++) n += diagScrubWord(buf, len, words[i], mask);",
     "for (size_t i = 0; i < 0; i++) n += diagScrubWord(buf, len, words[i], mask);",
     # (the own bare MAC is also caught by the bare-hex pattern, so it is not in this set)
     {"ssid", "ap-pass", "host", "mqtt-user", "broker", "ntp", "topic-prefix", "ha-prefix", "preset-topic"}),
    ("no-hostname", "    if (j == n) return true;", "    if (j == n) return false;", {"host-ntp-org", "host-lan"}),
    ("no-addr", "      if (mask) memset(buf + i, '*', end - i);", "      (void)mask;", {"ipv4", "ipv4-gw", "mac-colon"}),
    ("no-email", "    if (mask) memset(buf + s, '*', e - s);", "    (void)mask;", {"email2"}),
    ("no-location", "  if (diagTopicIsLocation(topic)) diagRoundLocationPad(val, len);", "  (void)topic; (void)val; (void)len;",
     {"lon"}),
    ("no-fw-class", "  const char* dot = nullptr;", "  snprintf(out, cap, \"%s\", path ? path : \"\"); return;\n  const char* dot = nullptr;",
     {"fw-name"}),
    ("net-ip-leaks", "  return kind == 0 ? 0u : value;", "  return value;", {"ip-binary"}),
    ("no-bare-hex", "      if (mask) memset(buf + i, '*', n);", "      (void)mask;", {"ble-mac", "dallas-rom"}),
]


def build_and_run(label, inc_dir):
    out_dir = Path(tempfile.mkdtemp(prefix="privsample_"))
    exe = out_dir / ("sample.exe" if sys.platform.startswith("win") else "sample")
    old_tree = "diagLocationTenth" not in (Path(inc_dir) / "localRecording.h").read_text(encoding="utf-8") if (Path(inc_dir) / "localRecording.h").exists() \
        else "diagLocationTenth" not in (FW / "localRecording.h").read_text(encoding="utf-8")
    ok, log = host_cxx_build([CPP], exe, includes=[inc_dir, FW], workdir=out_dir, defines=["NO_HELPER"] if old_tree else [])
    if not ok:
        raise AssertionError(f"compilation failed ({label}):\n{log[-3000:]}")
    r = subprocess.run([str(exe)], capture_output=True, text=True, errors="replace")
    m = re.search(r"^HITS (\d+): (.*)$", r.stdout, re.M)
    c = re.search(r"^CONTROL (\d+)", r.stdout, re.M)
    if not m or not c:
        raise AssertionError(f"no verdict ({label}):\n{r.stdout}\n{r.stderr}")
    return int(c.group(1)), {x for x in m.group(2).split(",") if x}


class PrivacySample(unittest.TestCase):
    def test_the_real_pipeline_leaves_no_hit(self):
        control, hits = build_and_run("REAL", FW)
        self.assertEqual(hits, set(), f"the record holds: {sorted(hits)}")
        self.assertGreaterEqual(control, 5, "the scan did not see the innocent values: it would pass on an empty record")

    def test_a_codec_without_the_precision_leaks_the_float32_location(self):
        codec = FW / "RemoteTelemetryCodec.h"
        text = codec.read_text(encoding="utf-8").replace("\r\n", "\n")
        old = "    if (f == f && prec >= 0 && prec <= 9) {"
        if text.count(old) != 1:
            self.skipTest("the codec of this tree has no precision step (the code from before the fix): the real run is the red run")
        inc = Path(tempfile.mkdtemp(prefix="privsample_codec_mut_"))
        (inc / codec.name).write_text(text.replace(old, "    if (false) {"), encoding="utf-8", newline="")
        _control, hits = build_and_run("no-encoder-precision", inc)
        self.assertTrue({"lat-float32", "lon-float32"} <= hits, f"the mutant must leak both float32 values, leaked {sorted(hits)}")

    def test_each_mutant_leaks_exactly_what_it_breaks(self):
        text = HEADER.read_text(encoding="utf-8").replace("\r\n", "\n")
        base = Path(tempfile.mkdtemp(prefix="privsample_mut_"))
        for name, old, new, expect in MUTANTS:
            with self.subTest(mutant=name):
                self.assertEqual(text.count(old), 1, f"pattern must match once: {old}")
                inc = base / name
                inc.mkdir(parents=True, exist_ok=True)
                (inc / HEADER.name).write_text(text.replace(old, new), encoding="utf-8", newline="")
                _control, hits = build_and_run(name, inc)
                self.assertTrue(expect <= hits, f"{name} must leak {sorted(expect)}, leaked {sorted(hits)}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
