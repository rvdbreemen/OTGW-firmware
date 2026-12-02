#!/usr/bin/env python3
"""TASK-2949.10 (ADR-265 step 5): only mqttPaceAllows() compares the MQTT outbox depth, apart from the named sites.

mqtt_pace_single_owner_findings() in evaluate.py is the REAL function the evaluator runs. These tests feed it the real
firmware sources (migrated code: must PASS) and mutants of them (must FAIL):
  - a new raw comparison in another function, forward and reversed, with queueSize() and with mqttOutboxDepth()
  - a listed hard-AND site whose comparison disappeared (the list must shrink with the migration)
  - the owner losing its comparison
  - a comment that only mentions the call is not a comparison.
Old-vs-fix: on evaluate.py before TASK-2949.10 the module has no mqtt_pace_single_owner_findings (AttributeError).
Run: python tests/test_mqtt_pace_single_owner_2949_10.py
"""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import evaluate  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
MQTT = "src/OTGW-firmware/MQTTstuff.ino"
SATPUB = "src/OTGW-firmware/SATmqttPublish.cpp"


def real_sources():
    out = {}
    for pat in ("*.ino", "*.cpp", "*.h"):
        for p in sorted(FW.glob(pat)):
            out[p.relative_to(REPO).as_posix()] = p.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
    return out


def mutate(src, rel, old, new):
    assert src[rel].count(old) == 1, (rel, old, src[rel].count(old))
    out = dict(src)
    out[rel] = src[rel].replace(old, new)
    return out


class MqttPaceSingleOwner(unittest.TestCase):
    def test_the_migrated_code_passes(self):
        self.assertEqual(evaluate.mqtt_pace_single_owner_findings(real_sources()), [])

    def test_a_new_forward_comparison_with_the_depth_helper_fails(self):
        src = dict(real_sources())
        src[MQTT] += "\nvoid someNewProducer() {\n  if (mqttOutboxDepth() > 8) return;\n}\n"
        p = evaluate.mqtt_pace_single_owner_findings(src)
        self.assertEqual(len(p), 1, p)
        self.assertIn("someNewProducer()", p[0])

    def test_a_new_comparison_with_queuesize_in_another_file_fails(self):
        src = dict(real_sources())
        src["src/OTGW-firmware/OTGW-Core.ino"] += "\nstatic void burstThing() {\n  if (MQTTclient.queueSize() >= MAX_THING) return;\n}\n"
        p = evaluate.mqtt_pace_single_owner_findings(src)
        self.assertEqual(len(p), 1, p)
        self.assertIn("burstThing()", p[0])

    def test_a_reversed_comparison_fails(self):
        src = dict(real_sources())
        src[MQTT] += "\nbool reversedGate() {\n  return 4 < (uint32_t)MQTTclient.queueSize();\n}\n"
        p = evaluate.mqtt_pace_single_owner_findings(src)
        self.assertEqual(len(p), 1, p)
        self.assertIn("reversedGate()", p[0])

    def test_a_listed_site_that_stopped_comparing_fails(self):
        src = mutate(real_sources(), MQTT,
                     "if ((uint32_t)MQTTclient.queueSize() > CONN_STAGE_MAX_OUTBOX) return;\n  if (kMqttPaceTailOn",
                     "if (kMqttPaceTailOn")
        p = evaluate.mqtt_pace_single_owner_findings(src)
        self.assertEqual(len(p), 1, p)
        self.assertIn("staleOverrideClearTick()", p[0])
        self.assertIn("remove it from the list", p[0])

    def test_the_sat_site_is_listed_too(self):
        src = mutate(real_sources(), SATPUB, "mqttOutboxDepth() <= SAT_MQTT_OUTBOX_LIMIT", "true")
        p = evaluate.mqtt_pace_single_owner_findings(src)
        self.assertEqual(len(p), 1, p)
        self.assertIn("satOutboxFull()", p[0])

    def test_the_owner_losing_its_comparison_fails(self):
        src = mutate(real_sources(), MQTT,
                     "if ((uint32_t)MQTTclient.queueSize() > MQTT_PACE_MAX_OUTBOX) return false;", "")
        p = evaluate.mqtt_pace_single_owner_findings(src)
        self.assertTrue(any("single owner is gone" in x for x in p), p)

    def test_a_function_with_its_brace_on_the_next_line_is_its_own_function(self):
        # Placed right after the owner: with the brace-on-the-header-line pattern its comparison was charged to
        # mqttPaceAllows() and passed silently.
        src = mutate(real_sources(), MQTT, "  return true;\n}\n\n/*\n  topic:",
                     "  return true;\n}\n\nvoid nextLineBrace()\n{\n  if (mqttOutboxDepth() > 8) return;\n}\n\n/*\n  topic:")
        p = evaluate.mqtt_pace_single_owner_findings(src)
        self.assertEqual(len(p), 1, p)
        self.assertIn("nextLineBrace()", p[0])

    def test_a_one_line_function_after_the_owner_is_its_own_function(self):
        # The header pattern used to need the "{" at the end of the header line; a one-line body was not seen as a
        # function, so its comparison was charged to the function above (here the owner) and passed silently.
        src = mutate(real_sources(), MQTT, "  return true;\n}\n\n/*\n  topic:",
                     "  return true;\n}\nbool oneLiner() { return mqttOutboxDepth() > 8; }\n\n/*\n  topic:")
        p = evaluate.mqtt_pace_single_owner_findings(src)
        self.assertEqual(len(p), 1, p)
        self.assertIn("oneLiner()", p[0])

    def test_a_comment_that_names_the_call_is_not_a_comparison(self):
        src = dict(real_sources())
        src[MQTT] += "\nvoid quietProducer() {\n  // old: mqttOutboxDepth() > 8 was here\n}\n"
        self.assertEqual(evaluate.mqtt_pace_single_owner_findings(src), [])

    def test_passing_the_depth_to_a_function_is_not_a_comparison(self):
        src = dict(real_sources())
        src[MQTT] += "\nvoid passer() {\n  report(mqttOutboxDepth());\n}\n"
        self.assertEqual(evaluate.mqtt_pace_single_owner_findings(src), [])

    def test_every_listed_site_has_a_reason_and_a_removal_condition(self):
        for site in evaluate.MQTT_PACE_RAW_OUTBOX_SITES:
            self.assertEqual(len(site), 4)
            self.assertTrue(all(site), site)
            self.assertIn("TASK-2949", site[2] + site[3])


if __name__ == "__main__":
    unittest.main(verbosity=2)
