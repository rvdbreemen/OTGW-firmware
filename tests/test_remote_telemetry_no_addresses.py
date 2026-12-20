#!/usr/bin/env python3
"""TASK-2937 AC #9 (Robert 2026-11-21): the remote telemetry stream carries no IP addresses and no MAC/BSSID.

The masking itself (diagScrubAddrs in localRecording.h) is tested on the real header by
test/host/test_local_recording_redaction.py (cases A1-A6, with mutants). This test checks that the recorder applies it
on every text path into the stream (RemoteTelemetryDevice.h):
  a  a raw debug line is masked before it is stored (remoteTelemetryTeeFlushLocked)
  b  a printf whose output holds an address skips the token path (which stores the arguments as they are) and goes
     the masked raw path
  c  MQTT publishes are masked (MQTT in and REST bodies go through diagRedactBody, which masks too)
  d  setting values go through diagRedactSetting -> diagRedactBody -> diagScrubAddrs
Bench 2026-11-21 (beta.408): the decoded download held ETHipaddress/ETHgateway/ETHsubnet/ETHdns, the MQTT broker IP,
the gateway IP and the AP's BSSID; before this change a, b, c and d fail.
Run: python tests/test_remote_telemetry_no_addresses.py
"""
import re
import unittest
from pathlib import Path

FW = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"


def body(src, start):
    i = src.index(start)
    return src[i:src.index("\n}\n", i)]


class NoAddresses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")
        cls.h = (FW / "localRecording.h").read_text(encoding="utf-8")

    def test_a_raw_debug_line_masked(self):
        f = body(self.dev, "static void remoteTelemetryTeeChunkLocked(char *chunk, size_t n) {")   # M5: the chunk the TeeLine hands over
        i = f.index("remoteTelemetryScrub(chunk, n, true);")
        self.assertLess(i, f.index("dbgLineRaw("), "masked before it is stored")
        self.assertLess(i, f.index("dbgRaw("))

    def test_b_printf_with_address_takes_the_raw_path(self):
        f = body(self.dev, "void remoteTelemetryPrintf(const char *fmt, va_list ap, const char *printed, size_t printedLen, bool truncated) {")
        self.assertIn("const bool hasAddr = remoteTelemetryScrub((char *)printed, printedLen, false) > 0;", f)
        self.assertRegex(f, r"if \(!hasAddr && recBolPending && remoteTelemetryInFlash\(fmt\)")
        self.assertIn("remoteTelemetryTeeChunkLocked(recTee.buf, n);", f)

    def test_c_mqtt_publish_masked(self):
        f = body(self.dev, "void remoteTelemetryEvMqttPub(const char *topic, const char *value) {")
        self.assertIn("remoteTelemetryPrepareMqtt(false, top, tmp, k)", f)    # diagPrepareMqtt: scrub of topic and value
        self.assertIn("e.text(tmp, k);", f)
        self.assertNotIn("e.textz(value);", f)
        # MQTT in and REST bodies go through diagRedactBody (which also masks addresses) and the scrub, in one pipeline function each
        self.assertIn("remoteTelemetryPrepareMqtt(true, top, tmp, k)", body(self.dev, "void remoteTelemetryEvMqttIn("))
        self.assertIn("remoteTelemetryPrepareBody(tmp, k)", body(self.dev, "void remoteTelemetryEvRestIn("))
        lh = (FW / "localRecording.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertIn("if (isCommand) diagRedactBody(val, valLen);", body(lh, "static inline void diagPrepareMqtt("))
        self.assertIn("diagRedactBody(body, len);", body(lh, "static inline void diagPrepareBody("))

    def test_e_ssid_and_ap_password_masked_on_every_path(self):
        # Bench c70c678 (09, 2026-11-21): the status banner put the SSID into the stream in plain text.
        s = body(self.dev, "static size_t remoteTelemetryScrub(char *buf, size_t len, bool mask) {")
        self.assertIn("diagScrubAll(buf, len, mask, w, remoteTelemetryScrubWords(w))", s)
        lh = (FW / "localRecording.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertIn("diagScrubAddrs(buf, len, mask)", body(lh, "static inline size_t diagScrubAll("))
        self.assertIn("diagScrubWord(buf, len, words[i], mask)", body(lh, "static inline size_t diagScrubAll("))
        sw = body(self.dev, "static size_t remoteTelemetryScrubWords(")
        for need in ("remoteTelemetrySsid", "REMOTE_TELEMETRY_AP_PASS"):
            self.assertIn(need, sw)
        self.assertIn("remoteTelemetryScrub(chunk, n, true);", self.dev)
        self.assertIn("const bool hasAddr = remoteTelemetryScrub((char *)printed, printedLen, false) > 0;", self.dev)
        self.assertIn("remoteTelemetryPrepareMqtt(false, top, tmp, k)", body(self.dev, "void remoteTelemetryEvMqttPub("))
        loop = body(self.dev, "void remoteTelemetryLoop() {")
        self.assertIn("esp_wifi_sta_get_ap_info(&ap) == ESP_OK", loop)
        self.assertNotIn("WiFi.SSID()", loop, "no String allocation every 10 s")
        self.assertIn("strlcpy(remoteTelemetrySsid, s, sizeof(remoteTelemetrySsid));", loop)
        net = (FW / "networkStuff.ino").read_text(encoding="utf-8")
        ap = re.search(r'WiFi\.softAP\(apSSID, "([^"]+)"\)', net).group(1)
        self.assertIn('REMOTE_TELEMETRY_AP_PASS[] = "%s";' % ap, self.dev, "the masked AP password matches softAP()")

    def test_f_ring_sized_to_free_psram_and_reported(self):
        # Bench c70c678: 2 MB PSRAM, the 1.5 MB ring first, the 526 KB queue did not fit -> one slot, silently.
        # TASK-3217 (ADR-315): the ring is the one buffer, sized to the largest free block minus the spare.
        ens = body(self.dev, "static bool remoteTelemetryRingEnsure() {")
        self.assertIn("heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM)", ens)
        self.assertIn("REMOTE_TELEMETRY_RING_MIN", ens)
        self.assertIn("below the %u B floor; no ring", ens)
        # Bench f1f9bf5: a 64 KB spare left too little for one TLS connection (~65 KB PSRAM) and internal RAM fell to
        # 2664 B free. The spare must hold the connection plus the other PSRAM users.
        m = re.search(r"REMOTE_TELEMETRY_PSRAM_SPARE = (\d+)u \* 1024u;", self.dev)
        self.assertIsNotNone(m)
        self.assertGreaterEqual(int(m.group(1)), 160, "spare in KB")
        rest = (FW / "restAPI.ino").read_text(encoding="utf-8")
        for f in ('F("ring_bytes")', 'F("ring_entries")', 'F("ring_unsent")', 'F("dropped")'):
            self.assertIn(f, rest)
        for gone in ('F("queue_slots_planned")', 'F("queue_slots")'):
            self.assertNotIn(gone, rest, "ADR-315 decision 12: renamed, not reused")

    def test_g_record_kept_until_uploaded_while_upload_on(self):
        # Code read 2026-11-21: with local recording on, a record was released before it was uploaded.
        # TASK-3217: a record stays in the ring until the cursor passes it; only 200 and 400 release the held copy.
        task = body(self.dev, "static void remoteTelemetryTask(void *) {")
        self.assertIn("remoteTelemetrySendBurst();", task)          # TASK-3615: the send step is one burst on one connection
        t = task + body(self.dev, "static void remoteTelemetrySendBurst() {")
        self.assertIn("remoteTelemetryRing.upLoad(remoteTelemetrySendBuf", t)
        # TASK-3516 moved the verdict into remoteTelemetryUploadDone(): the task hands it the seq and the outcome, and
        # UploadDone keeps the copy on a keeping outcome (or a block) and releases it only otherwise.
        self.assertIn("remoteTelemetryUploadDone(copy.seq, o, blocked)", t)
        d = body(self.dev, "static void remoteTelemetryUploadDone(uint64_t seq, rtel::Outcome o, bool blocked) {")
        keep = d.find("if (remoteTelemetryOutcomeKeeps(seq, o)) {")
        self.assertGreaterEqual(keep, 0)
        self.assertLess(d.find("if (blocked) { remoteTelemetryBlocked(); return; }"), keep, "a block keeps the copy")
        self.assertIn("return;", d[keep:d.find("}", keep)], "a keeping outcome returns before the release")
        self.assertGreater(d.find("remoteTelemetryRing.upRelease();"), keep, "the release comes only after the keep check")
        self.assertNotIn("remoteTelemetryLocalOn || remoteTelemetrySvc == SVC_OFF", t)

    def test_h_no_mac_hostname_or_email_on_any_path(self):
        # TASK-3010 (Robert 2026-11-21): no MAC, no name, no e-mail in PocketBase
        s = body(self.dev, "static size_t remoteTelemetryScrub(char *buf, size_t len, bool mask) {")
        lh = (FW / "localRecording.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertIn("diagScrubEmail(buf, len, mask)", body(lh, "static inline size_t diagScrubAll("))
        sw = body(self.dev, "static size_t remoteTelemetryScrubWords(")
        for need in ("remoteTelemetryMacLo", "remoteTelemetryMacUp", "remoteTelemetryHost"):
            self.assertIn(need, sw)
        for start in ("void remoteTelemetryEvMqttPub(", "void remoteTelemetryEvMqttIn("):
            f = body(self.dev, start)
            self.assertIn("e.textz(top);", f, start)           # the scrubbed copy (diagPrepareMqtt scrubs the topic), never the original
            self.assertNotIn("e.textz(topic);", f, start)
        self.assertIn("diagScrubAll(top, strlen(top), true, words, nWords);", body(lh, "static inline void diagPrepareMqtt("))
        self.assertIn("remoteTelemetryPrepareBody(tmp, k)", body(self.dev, "void remoteTelemetryEvRestIn("))
        self.assertIn('PSTR("{\\"label\\":\\"\\",', self.dev, "the device label carries no hostname")
        self.assertNotIn("settings.sHostname, _VERSION", self.dev)
        loop = body(self.dev, "void remoteTelemetryLoop() {")
        self.assertIn("strlcpy(remoteTelemetryHost, settings.sHostname, sizeof(remoteTelemetryHost));", loop)
        self.assertIn("diagScrubEmail(buf, len, true);", body(self.h, "static inline void diagRedactBody(char* buf, size_t len) {"))

    def test_d_settings_and_bodies_masked(self):
        b = body(self.h, "static inline void diagRedactBody(char* buf, size_t len) {")
        self.assertIn("diagScrubAddrs(buf, len, true);", b)
        s = body(self.h, "static inline void diagRedactSetting(const char* field, const char* value, char* out, size_t cap) {")
        self.assertIn("if (!diagIsPlainValue(value)) {", s)   # TASK-3010: free text never leaves
        self.assertIn("diagRedactSetting(field, value ? value : \"\", red, sizeof(red));", self.dev)


if __name__ == "__main__":
    unittest.main()
