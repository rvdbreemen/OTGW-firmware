//=======================================================================
// test_local_recording_redaction.cpp
//
// TASK-2984 host harness, driven by test_local_recording_redaction.py. It includes the REAL
// src/OTGW-firmware/localRecording.h and calls its redaction helpers (diagRedactSetting,
// diagRedactBody), which the remote telemetry recorder applies to settings and REST/MQTT bodies
// (RemoteTelemetryDevice.h). ADR-268 keeps the redaction as a Must: the download is open.
// The cases are the redaction checks of the retired ADR-213 harness (test_diag_recorder F10),
// one CASE line per check.
//
// Cases (CASE <id> pass|FAIL):
//   S1-S7   secret settings: a value becomes "set", an empty value "empty"
//   S8-S12  location settings round to 0.1 degree; a non-number becomes "set"
//   S13-S14 plain settings are kept as they are
//   P1-P2   a free-text setting (webhook payload) has an embedded token / form key blanked
//   B1-B3   bodies: a JSON secret and form secrets are blanked, a plain command is kept
//=======================================================================

#include <cstdio>
#include <cstring>
#include <string>

#include "localRecording.h"

static int g_fail = 0;
static void caseResult(const char* id, bool ok, const std::string& got) {
  std::printf("CASE %s %s%s%s\n", id, ok ? "pass" : "FAIL", ok ? "" : "  -- got: ", ok ? "" : got.c_str());
  if (!ok) g_fail++;
}

static void setting(const char* id, const char* field, const char* value, const char* want) {
  char o[64];
  diagRedactSetting(field, value, o, sizeof o);
  caseResult(id, std::strcmp(o, want) == 0, o);
}

int main() {
  setting("S1",  "httppasswd",       "hunter2",                          "set");
  setting("S2",  "MQTTpasswd",       "",                                 "empty");
  setting("S3",  "MQTTuser",         "bob",                              "set");
  setting("S4",  "SATblebindkey2",   "00112233445566778899aabbccddeeff", "set");
  setting("S5",  "SATblemac",        "AA:BB:CC:DD:EE:FF",                "set");
  setting("S6",  "WebhookURLon",     "http://x/hook?token=abc",          "set");
  setting("S7",  "SATweatherapikey", "k",                                "set");
  setting("S8",  "SATweatherlat",    "52.3702",                          "52.4");
  setting("S9",  "SATweatherlon",    "-4.8951",                          "-4.9");
  setting("S10", "SATweatherlat",    "52.349",                           "52.3");
  setting("S11", "SATweatherlat",    "-0.04",                            "0.0");
  setting("S12", "SATweatherlon",    "abc",                              "set");
  setting("S13", "SATtargettemp",    "20.5",                             "20.5");
  setting("S14", "hostname",         "OTGW",                             "OTGW");

  char o[64];
  diagRedactSetting("WebhookPayload", "{\"state\":\"on\",\"token\":\"abc123\"}", o, sizeof o);
  caseResult("P1", !std::strstr(o, "abc123") && std::strstr(o, "\"state\":\"on\""), o);
  diagRedactSetting("WebhookPayload", "msg=on&key=s3cr3t", o, sizeof o);
  caseResult("P2", !std::strstr(o, "s3cr3t") && std::strstr(o, "msg=on"), o);

  char b1[] = "{\"mqttpasswd\":\"hunter2\",\"x\":1}";
  diagRedactBody(b1, std::strlen(b1));
  caseResult("B1", !std::strstr(b1, "hunter2") && std::strstr(b1, "\"x\":1"), b1);
  char b2[] = "user=bob&password=hunter2&mode=1";
  diagRedactBody(b2, std::strlen(b2));
  caseResult("B2", !std::strstr(b2, "hunter2") && !std::strstr(b2, "bob") && std::strstr(b2, "mode=1"), b2);
  char b3[] = "TT=21.5";
  diagRedactBody(b3, std::strlen(b3));
  caseResult("B3", std::strcmp(b3, "TT=21.5") == 0, b3);

  std::printf("%s (%d failure(s))\n", g_fail ? "FAIL" : "PASS", g_fail);
  return g_fail ? 1 : 0;
}
