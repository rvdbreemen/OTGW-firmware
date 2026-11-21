#!/usr/bin/env python3
"""TASK-2984 (ADR-268): one local recorder, and the shipped build keeps it.

ADR-268 retired the ADR-213 recorder (DiagRecorder / diagRec). The /api/v2/diag/recording* routes stay and are
served from the remote telemetry recorder's local ring, which exists only under HAS_REMOTE_TELEMETRY. Its Must Not:
no release in which neither recorder is present. Source-level checks:
  a  the esp32-combo env (the only image built on dev) sets -DOTGW_REMOTE_TELEMETRY_POC=1, and boards.h turns that
     into HAS_REMOTE_TELEMETRY 1, so the shipped image has the recorder and the routes
  b  the diag route is in the route table and handleDiag() serves recording, recording/status, start and stop only
     under HAS_REMOTE_TELEMETRY (404 without it, which the capture tool skips)
  c  no DiagRecorder / diagRec code is left in the firmware C++ (src/**/*.ino|h|cpp); the web UI ids of the
     Diagnostics panel (diagRecStart, ...) stay on purpose and are not checked here
  d  the redaction ADR-268 keeps lives in localRecording.h (tested in test/host/test_local_recording_redaction.py)

Before TASK-2984: c fails (diagRecorderStuff.h/.ino and 12 capture calls) and d fails (no localRecording.h).
Run: python tests/test_local_recording_one_recorder.py
"""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FW = REPO / "src" / "OTGW-firmware"


def env_block(ini, name):
    m = re.search(r"^\[env:" + re.escape(name) + r"\]\s*$(.*?)(?=^\[)", ini, re.S | re.M)
    return m.group(1) if m else ""


class OneRecorder(unittest.TestCase):
    def test_a_combo_build_has_the_recorder(self):
        ini = (REPO / "platformio.ini").read_text(encoding="utf-8")
        self.assertIn("-DOTGW_REMOTE_TELEMETRY_POC=1", env_block(ini, "esp32-combo"))
        boards = (REPO / "src" / "libraries" / "Platform" / "src" / "boards.h").read_text(encoding="utf-8")
        self.assertRegex(boards, r"#if defined\(OTGW_REMOTE_TELEMETRY_POC\) && OTGW_REMOTE_TELEMETRY_POC\s*\n"
                                 r"#define HAS_REMOTE_TELEMETRY 1")

    def test_b_routes_are_served_from_the_recorder(self):
        src = (FW / "restAPI.ino").read_text(encoding="utf-8")
        self.assertIn("{ kRouteDiag,       handleDiag }", src)
        i = re.search(r"^static void handleDiag\([^;]*?\)\s*\n\{", src, re.M).start()   # the definition, not the declaration
        body = src[i:src.index("\n}\n", i)]
        self.assertRegex(body, r"\{\s*\n#if HAS_REMOTE_TELEMETRY\s*\n\s*if \(wc > 4")
        for fn in ("sendDiagRecordingDownload();", "sendDiagRecordingStatus();", "sendDiagRecordingControl("):
            self.assertIn(fn, body)
        self.assertIn("sendApiNotFound(originalURI);", body)
        self.assertIn("sendRemoteTelemetryDownload(since);", src)
        self.assertIn("remoteTelemetryLocalStatusRead(c);", src)

    def test_c_no_adr213_recorder_code_left(self):
        hits = []
        for p in sorted(FW.rglob("*")):
            if p.suffix not in (".ino", ".h", ".cpp") or "data" in p.relative_to(FW).parts:
                continue
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if re.search(r"diagRec|DiagRecorder|diagRecorder", line):
                    hits.append(f"{p.relative_to(REPO)}:{n}: {line.strip()[:100]}")
        self.assertEqual(hits, [], "\n".join(hits))
        self.assertFalse((FW / "diagRecorderStuff.h").exists())
        self.assertFalse((FW / "diagRecorderStuff.ino").exists())

    def test_d_redaction_kept_in_local_recording_h(self):
        h = (FW / "localRecording.h").read_text(encoding="utf-8")
        for name in ("diagRedactSetting(", "diagRedactBody(", "diagNameIsSecret(", "enum DiagStartResult",
                     "struct DiagSettingsSection"):
            self.assertIn(name, h)
        self.assertIn('#include "localRecording.h"', (FW / "OTGW-firmware.h").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
