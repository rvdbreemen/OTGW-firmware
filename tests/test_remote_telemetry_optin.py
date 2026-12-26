#!/usr/bin/env python3
"""TASK-2937 (Robert 2026-11-20): remote telemetry is opt-in, default off, and "off" means nothing goes to the
collection point.

Source checks on RemoteTelemetryDevice.h, restAPI.ino, settingStuff.ino and platformio.ini:
  1. Setup starts nothing unless the NVS opt-in (namespace "telemetry", key "optin") is 1; no key = never asked = off.
     /telemetry.cfg no longer switches the upload on, it only overrides the host.
  2. "Off" stops the upload task's service, drops the send queue and the open record, and clears the token; a login
     or a failed upload that finishes after the "off" cannot bring the service or capture back.
  3. The REST settings path exposes remotetelemetry / remotetelemetryasked / remotetelemetrypsram and applies a POST
     on the loop task through remoteTelemetryRequestOptIn(); the choice is not written to settings.ini.
  4. The esp32-combo build carries the recorder (the beta image is a combo build).
Red on 96b02d614 (the merge before TASK-2937), green on the change. Run: python tests/test_remote_telemetry_optin.py
"""
import os
import re
import unittest
from pathlib import Path

ROOT = Path(os.environ.get("RTEL_ROOT", Path(__file__).resolve().parent.parent))
SRC = ROOT / "src" / "OTGW-firmware"


def text(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def body(src, start):
    i = src.index(start)
    return src[i:src.index("\n}\n", i)]


DEV = text(SRC / "RemoteTelemetryDevice.h")


class OptIn(unittest.TestCase):
    def test_setup_needs_the_nvs_opt_in(self):
        b = body(DEV, "void remoteTelemetrySetup() {")
        self.assertIn("remoteTelemetryOptIn()", b)
        self.assertRegex(b, r"if \(o != 1\) \{[^}]*return;")
        self.assertNotIn("remoteTelemetryCfg.enabled", b, "/telemetry.cfg must not switch the upload on")
        o = body(DEV, "uint8_t remoteTelemetryOptIn() {")
        self.assertIn('prefs.begin("telemetry", true)', o)
        self.assertIn('prefs.isKey("optin")', o)
        self.assertIn("int8_t v = 2;", o)                      # no key = never asked = off

    def test_off_drops_everything_and_stays_off(self):
        stop = body(DEV, "static void remoteTelemetryStop() {")
        for need in ("remoteTelemetryWanted = false;", "remoteTelemetrySvc = SVC_OFF;",
                     "remoteTelemetryDropCaptured();", "remoteTelemetryToken[0] = 0;",
                     "remoteTelemetryRing.upStop();"):          # ADR-315 decision 7: the reader and its held copy go at the Off
            self.assertIn(need, stop)
        drop = body(DEV, "static void remoteTelemetryDropCaptured() {")   # M6: one helper shared by Start and Stop
        for need in ("rtel::stageDiscardAll(remoteTelemetryStage, remoteTelemetryStageCount);", "remoteTelemetry.begin("):
            self.assertIn(need, drop)
        for fn in ("static void remoteTelemetryResume() {", "static void remoteTelemetryBlocked() {",
                   "static void remoteTelemetryBackoff(const __FlashStringHelper *why, bool maxWait, rtel::Outcome o = rtel::OUT_DOWN, uint32_t refusedWait = 0) {"):
            self.assertIn("if (!remoteTelemetryWanted) return;", body(DEV, fn), fn)
        task = body(DEV, "static void remoteTelemetryTask(void *) {")
        self.assertIn("if (!remoteTelemetryWanted && remoteTelemetrySvc != SVC_OFF) remoteTelemetrySvc = SVC_OFF;", task)
        apply_ = body(DEV, "static void remoteTelemetryApplyOptIn(bool on, uint8_t source) {")
        self.assertIn('prefs.putUChar("optin", on ? 1 : 0)', apply_)

    def test_off_log_does_not_claim_the_queue_is_kept(self):
        # TASK-2937 bench 2026-11-20: an off logged "capture paused (upload off); the send queue is kept" and then
        # "off by the user; queue dropped". The pause line says "kept" only while the service is not off.
        upd = body(DEV, "static void remoteTelemetryUpdateActive() {")
        self.assertNotIn('PSTR("telemetry: capture paused (%s); the ring is kept', upd)
        self.assertIn('remoteTelemetrySvc == SVC_OFF ? "" : "; the ring is kept"', upd)
        stop = body(DEV, "static void remoteTelemetryStop() {")
        self.assertLess(stop.index("remoteTelemetrySvc = SVC_OFF;"), stop.index("remoteTelemetryUpdateActive();"),
                        "the service is off before the pause line is written")
        self.assertIn("captured data forgotten, nothing is sent", stop)

    def test_rest_settings_path(self):
        rest = text(SRC / "restAPI.ino")
        for k in ("remotetelemetry", "remotetelemetryasked", "remotetelemetrypsram"):
            self.assertIn('addBool(F("%s")' % k, rest)
        self.assertIn('"remotetelemetry",', rest)            # POST whitelist
        st = text(SRC / "settingStuff.ino")
        # TASK-3135 (review M3): the opt-in is applied by postSettings() after the consent check, not by updateSetting() (settings.ini path)
        self.assertIn('remoteTelemetryRequestOptIn(EVALBOOLEAN(newValue), g_remoteTelemetryPostSource);', rest)
        self.assertNotIn('remoteTelemetryRequestOptIn(', st)
        self.assertNotRegex(st, r'writeJson\w*\(file, F\("remotetelemetry"\)', "the choice belongs in NVS, not settings.ini")
        self.assertIn("remoteTelemetryApplyPendingOptIn();", body(DEV, "void remoteTelemetryLoop() {"))
        self.assertIn("remoteTelemetryApplyOptIn(on, src);",
                      body(DEV, "static void remoteTelemetryApplyPendingOptIn() {"))   # TASK-3092 (ADR-299): the source travels with the write

    def test_combo_build_carries_the_recorder(self):
        ini = text(ROOT / "platformio.ini")
        combo = ini[ini.index("[env:esp32-combo]"):ini.index("[env:esp32-combo-tlsdyn]")]
        self.assertIn("-DOTGW_REMOTE_TELEMETRY_POC=1", combo)


if __name__ == "__main__":
    unittest.main(verbosity=2)
