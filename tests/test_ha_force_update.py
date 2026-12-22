#!/usr/bin/env python3
"""TASK-3581 (2.x port of 1.x TASK-3222, GH #708): opt-in "force_update":true on the ID 24/27 sensor configs.

Behaviour part: cuts the real composeSensorPayload() and its JSON helpers out of MQTTHaDiscovery.cpp, compiles them
on the host with stubbed device/origin blocks, and composes the real ID 27 table row with the setting off and on: the
payload carries "force_update":true only with the setting on; a row without the flag (ID 28) never does.
Structural part:
1. the composer writes kFrcUpd ("force_update") only under ctx.forceUpdate && (cfg.flags & MQTT_HA_FLAG_FORCE_UPDATE),
   placed among the optional fields of composeSensorPayload();
2. exactly the ID 24 and ID 27 sensor rows (base and source variants) carry the 0x40 flag, and no other row does,
   and 0x40 does not collide with the other MQTT_HA_FLAG_* bits;
3. the setting is threaded end to end: settings struct default false, buildDiscoveryContext() copies it, settings.ini
   write and parse, REST GET settings + knownSettings, the v2 UI label, and a change re-queues only already-announced
   IDs 24/27.
On origin/dev before the fix none of this exists, so every check fails there (the behaviour part does not compile there). The HA-side effect is a bench check.
Run: python tests/test_ha_force_update.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))


def read(name):
    return (SRC / name).read_text(encoding="utf-8")


def fn(text, signature):
    i = text.index(signature)
    j = text.index("{", i)
    depth, k = 1, j + 1
    while depth:
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        k += 1
    return text[i:k]


class ForceUpdate(unittest.TestCase):
    def test_flag_bit_is_free(self):
        h = read("MQTTstuff.h")
        flags = {n: int(v, 16) for n, v in re.findall(r"constexpr uint8_t (MQTT_HA_FLAG_\w+)\s*=\s*(0x[0-9A-Fa-f]+)", h)}
        self.assertEqual(flags.get("MQTT_HA_FLAG_FORCE_UPDATE"), 0x40)
        for n, v in flags.items():
            if n not in ("MQTT_HA_FLAG_FORCE_UPDATE", "MQTT_HA_FLAG_ANY_SOURCE"):
                self.assertEqual(v & 0x40, 0, n)

    def test_composer_writes_force_update_only_when_opted_in(self):
        c = read("MQTTHaDiscovery.cpp")
        self.assertIn('kFrcUpd[]   PROGMEM = "force_update"', c)
        body = fn(c, "static bool composeSensorPayload(")
        m = re.search(r"if \(ctx\.forceUpdate && \(cfg\.flags & MQTT_HA_FLAG_FORCE_UPDATE\)\) \{\s*"
                      r"if \(!writeJsonComma\(w\)\) return false;\s*"
                      r"if \(!writeJsonKVBool\(w, kFrcUpd, true\)\) return false;", body)
        self.assertIsNotNone(m, "force_update not written under the opt-in condition")
        self.assertEqual(body.count("kFrcUpd"), 1)

    def test_only_rows_24_and_27_flagged(self):
        c = read("MQTTHaDiscovery.cpp")
        rows = re.findall(r"^\s*\{\s*(\d+),\s*(0x[0-9A-Fa-f]+),\s*(ha_lbl_\w+)", c, re.M)
        flagged = sorted({(int(i), lbl) for i, f, lbl in rows if int(f, 16) & 0x40})
        self.assertEqual(flagged, [(24, "ha_lbl_tr"), (27, "ha_lbl_toutside")])
        n = sum(1 for i, f, _ in rows if int(i) in (24, 27) and int(f, 16) & 0x40)
        self.assertEqual(n, 4)   # base + source-variant rows of both IDs

    def test_setting_threaded_end_to_end(self):
        h = read("MQTTstuff.h")
        self.assertRegex(h, r"bool\s+bHaForceUpdate = false;")
        self.assertRegex(h, r"bool\s+forceUpdate = false;")
        m = read("MQTTstuff.ino")
        self.assertIn("ctx.forceUpdate = settings.mqtt.bHaForceUpdate;", fn(m, "HaDiscoveryContext buildDiscoveryContext("))
        s = read("settingStuff.ino")
        self.assertIn('writeJsonBoolKV(file, F("MQTThaforceupdate"), settings.mqtt.bHaForceUpdate);', s)
        apply = s[s.index('PSTR("MQTThaforceupdate")'):]
        apply = apply[:apply.index("  else if")]
        self.assertIn("requeueMQTTConfigIfDone(24);", apply)
        self.assertIn("requeueMQTTConfigIfDone(27);", apply)
        self.assertNotIn("markAllMQTTConfigPending", apply)
        r = read("restAPI.ino")
        self.assertIn('addBool(F("mqtthaforceupdate"), settings.mqtt.bHaForceUpdate, "b");', r)
        self.assertRegex(r, r'"mqtthaforceupdate",')
        js = read("data/v2.js")
        self.assertIn('"mqtthaforceupdate":', js)
        self.assertRegex(js, r"mqtthaforceupdate:\s*\{ cat: 'mqtt'")

    def test_requeue_skips_unannounced_ids(self):
        body = fn(read("MQTTstuff.ino"), "void requeueMQTTConfigIfDone(const uint8_t MSGid)")
        self.assertIn("if (!getMQTTConfigDone(MSGid)) return;", body)
        self.assertLess(body.index("getMQTTConfigDone"), body.index("setMQTTConfigPending(MSGid)"))


sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ot_log_order import compile_cpp  # noqa: E402


def seg(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def row(c, idn, lbl):
    m = re.search(r"^\s*(\{\s*" + str(idn) + r",\s*0x[0-9A-Fa-f]+,\s*" + lbl + r",[^\n]*\}),", c, re.M)
    return m.group(1)


PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstring>
#define PROGMEM
#define PGM_P const char*
#define PSTR(x) x
#define F(x) x
#define memcpy_P memcpy
#define strlen_P strlen
#define snprintf_P snprintf
#ifdef _MSC_VER
// TASK-3645: MSVC has no strlcpy (glibc 2.38+ and the ESP32 libc have it); same contract: copy at most n-1, return strlen(s)
static size_t strlcpy(char* d, const char* s, size_t n) {
  size_t l = strlen(s);
  if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; }
  return l;
}
#endif
"""


class ComposeBehaviour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c = read("MQTTHaDiscovery.cpp")
        h = read("MQTTstuff.h")
        types = seg(h, "#ifndef strlcpy_P", "// Binary sensor discovery config")
        dev = re.search(r"enum class HaDevice : uint8_t \{[^}]*\};", h).group(0)
        ctx = seg(h, "struct HaDiscoveryContext {", "// ----")
        writer = seg(h, "struct MqttJsonWriter {", "// Streaming discovery functions")
        helpers = seg(c, "static bool writeJsonKV(MqttJsonWriter &w, PGM_P key, const char *value)", "// Write a string to the JSON writer")
        helpers += fn(c, "static bool writeFriendlyName(MqttJsonWriter &w, const char *s)") + "\n"
        keys = seg(c, "static const char kAvtyT[]", "// Make a label safe")
        keys = "\n".join(l for l in keys.splitlines() if l.startswith("static const char k"))
        enumstr = "".join(fn(c, sig) + "\n" for sig in (
            "PGM_P haDeviceClassStr(HaDeviceClass dc)", "PGM_P haUnitStr(HaUnit u)",
            "PGM_P haStateClassStr(HaStateClass sc)", "PGM_P haIconStr(HaIcon ic)", "PGM_P haEntityCatStr(HaEntityCat ec)"))
        sanit = fn(c, "static void sanitizeHaObjectId(char *s)") + "\n"
        comp = fn(c, "static bool composeSensorPayload(MqttJsonWriter &w,") + "\n"
        r27 = row(c, 27, "ha_lbl_toutside")
        r28 = row(c, 28, r"ha_lbl_\w+")
        lbls = sorted(set(re.findall(r"\b(ha_(?:lbl|name)_\w+)", r27 + r28)))
        lbldefs = "".join(re.search(r"^(?:static )?const char " + n + r"\[\][^\n]*\n", c, re.M).group(0) for n in lbls)
        code = PRE + types + "\n" + dev + "\n" + ctx + "\n" + writer + r"""
const char kPicSubtreePrefix[] = "otgw-pic/";
static PGM_P haSourcePrefix(HaDevice, const HaDiscoveryContext&) { return "boiler_"; }
""" + enumstr + helpers + keys + "\n" + r"""
static bool writeDeviceBlock(MqttJsonWriter &w, const HaDiscoveryContext&) { return w.writeProgmem("\"dev\":{}"); }
static bool writeOriginBlock(MqttJsonWriter &w, const HaDiscoveryContext&) { return w.writeProgmem("\"o\":{}"); }
""" + sanit + lbldefs + comp + r"""
static void one(const MqttHaSensorCfg& cfg, bool force) {
  static char buf[2048];
  HaDiscoveryContext ctx{};
  ctx.nodeId = "otgw-1"; ctx.mqttPubTopic = "OTGW/value/otgw-1"; ctx.sourceSuffix = "";
  ctx.forceUpdate = force;
  MqttJsonWriter w(buf, sizeof(buf));
  bool ok = composeSensorPayload(w, cfg, ctx);
  printf("%d %.*s\n", ok ? 1 : 0, (int)w.byteCount, buf);
}
int main() {
  const MqttHaSensorCfg r27 = """ + r27 + r""";
  const MqttHaSensorCfg r28 = """ + r28 + r""";
  one(r27, false); one(r27, true); one(r28, true);
  return 0;
}
"""
        cls.code = code
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(code, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_force_update_only_with_setting_and_flag(self):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe)], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(len(out), 3, out)
        off27, on27, on28 = out
        for l in out:
            self.assertTrue(l.startswith("1 {"), l)
        self.assertNotIn("force_update", off27)
        self.assertIn('"state_class":"measurement","force_update":true', on27)
        self.assertNotIn("force_update", on28)


if __name__ == "__main__":
    unittest.main()
