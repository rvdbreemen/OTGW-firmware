// Host harness for M1 (flip review 2026-12-02): the REAL localRecording.h scrub (diagScrubAll) on the stream's new vectors.
// Output: <NAME> ok | <NAME> FAIL <got>
#include <cstdio>
#include <cstring>
#include <string>
#include "localRecording.h"

static const char *WORDS[] = {"ab", "robbert", "HomeNet-5G"};   // 2-char user (never masked: W2 of test_local_recording_redaction), long MQTT user, SSID
static std::string scrub(const char *in) {
  char b[256];
  size_t n = strlen(in);
  memcpy(b, in, n + 1);
  diagScrubAll(b, n, true, WORDS, 3);
  return std::string(b, n);
}
static void expectMasked(const char *name, const char *in, const char *secret) {
  std::string out = scrub(in);
  if (out.find(secret) == std::string::npos && out.size() == strlen(in)) printf("%s ok\n", name);
  else printf("%s FAIL %s\n", name, out.c_str());
}
static void expectSame(const char *name, const char *in) {
  std::string out = scrub(in);
  if (out == in) printf("%s ok\n", name);
  else printf("%s FAIL %s\n", name, out.c_str());
}
int main() {
  expectMasked("V6_FULL", "gw 2001:0db8:85a3:0000:0000:8a2e:0370:7334 up", "2001:0db8");
  expectMasked("V6_COMPRESSED", "ip fe80::1c2d:3e4f:5a6b:7c8d ok", "fe80::");
  expectMasked("V6_LOOPBACK_STYLE", "bind ::1 done", "::1");
  expectSame("SHORT_USER_NOT_COVERED", "MQTT user ab connected");   // M9: stays open, a 2-char word would wipe ordinary words
  expectMasked("USER_LONG", "login robbert ok", "robbert");
  expectMasked("IPV4_STILL", "dns 192.168.1.1", "192.168");
  expectSame("FP_TIME", "at 08:55:38 tick");
  expectSame("FP_VERSION", "fw 2.0.0-beta.504 started");
  expectSame("FP_CPP_SCOPE", "call std::string and Wifi::begin now");
  expectSame("FP_WORD_WITH_SHORT_USER", "the table has labels");
  expectSame("FP_MAC_LIKE_TIME_PAIR", "ratio 12:34 done");
  return 0;
}
