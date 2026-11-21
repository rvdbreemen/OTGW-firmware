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
//   A1-A6   addresses (TASK-2937, Robert 2026-11-21: no IP addresses in the stream): IPv4 and MAC/BSSID are masked
//           in debug text and in setting values; versions, times and a 5-part number stay as they are
//   W1-W3   known values (TASK-2937: no SSID): the SSID and the AP default password are masked, a value shorter
//           than 3 characters is left alone
//   L1-L2   location survives (TASK-2937, Robert C): a lat/lon setting keeps 0.1 degree, "52.1,5.1" text is kept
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

  char a1[] = "WiFi: joined AP 74:4D:28:C7:07:40 ch 1";
  diagScrubAddrs(a1, std::strlen(a1), true);
  caseResult("A1", std::strcmp(a1, "WiFi: joined AP ***************** ch 1") == 0, a1);
  char a2[] = "MQTT server is [192.168.88.36], IP[10.0.0.1]";
  diagScrubAddrs(a2, std::strlen(a2), true);
  caseResult("A2", std::strcmp(a2, "MQTT server is [*************], IP[********]") == 0, a2);
  char a3[] = "fw 2.0.0-beta.417 at 08:55:38, PS=1";
  const size_t f3 = diagScrubAddrs(a3, std::strlen(a3), true);
  caseResult("A3", f3 == 0 && std::strcmp(a3, "fw 2.0.0-beta.417 at 08:55:38, PS=1") == 0, a3);
  diagRedactSetting("ETHipaddress", "192.168.1.10", o, sizeof o);
  caseResult("A4", std::strpbrk(o, "0123456789") == nullptr && std::strlen(o) == 12, o);
  char a5[] = "id 1.2.3.4.5 kept";
  diagScrubAddrs(a5, std::strlen(a5), true);
  caseResult("A5", std::strcmp(a5, "id 1.2.3.4.5 kept") == 0, a5);
  char a6[] = "ble aa-bb-cc-dd-ee-ff";
  diagScrubAddrs(a6, std::strlen(a6), true);
  caseResult("A6", std::strcmp(a6, "ble *****************") == 0, a6);

  char w1[] = "   SSID HomeNet-5G   RSSI -61 dBm (78% good)   IP 10.0.0.2";
  diagScrubWord(w1, std::strlen(w1), "HomeNet-5G", true);
  caseResult("W1", std::strcmp(w1, "   SSID **********   RSSI -61 dBm (78% good)   IP 10.0.0.2") == 0, w1);
  char w2[] = "on air on";
  const size_t f2 = diagScrubWord(w2, std::strlen(w2), "on", true);
  caseResult("W2", f2 == 0 && std::strcmp(w2, "on air on") == 0, w2);
  char w3[] = "WiFi AP: fallback started pass=otgw1234";
  diagScrubWord(w3, std::strlen(w3), "otgw1234", true);
  caseResult("W3", std::strcmp(w3, "WiFi AP: fallback started pass=********") == 0, w3);
  diagRedactSetting("SATweatherlon", "5.1234", o, sizeof o);
  caseResult("L1", std::strcmp(o, "5.1") == 0, o);
  char l2[] = "weather at 52.1,5.1 ok";
  const size_t fl2 = diagScrubAddrs(l2, std::strlen(l2), true);
  caseResult("L2", fl2 == 0 && std::strcmp(l2, "weather at 52.1,5.1 ok") == 0, l2);

  std::printf("%s (%d failure(s))\n", g_fail ? "FAIL" : "PASS", g_fail);
  return g_fail ? 1 : 0;
}
