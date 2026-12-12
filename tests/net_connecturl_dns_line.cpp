// Host harness for TASK-3423 P1 (ADR-302: a precise location is never collected). Compiled by
// tests/test_net_connecturl_dns_line.py around the REAL netUrlHostSpan(), netResolveUrlHost() and netConnectUrl() cut out of
// networkStuff.ino (real_pieces.inc). Stubs: the resolver (always fails, like a DNS error or a sinkhole answer), the TCP connect,
// IPAddress, WiFiClient and the debug sink, which records the line netConnectUrl() prints. Output, one line per case:
//   <NAME> ok | <NAME> FAIL <what was found>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#ifdef _MSC_VER
#define strncasecmp _strnicmp
#else
#include <strings.h>
#endif

#define PSTR(x) x
#define strncasecmp_P strncasecmp
#define snprintf_P snprintf

struct IPAddress {
  uint32_t v;
  IPAddress() : v(0) {}
  IPAddress(uint32_t x) : v(x) {}
  uint8_t operator[](int i) const { return (uint8_t)((v >> (8 * (3 - i))) & 255u); }
};
struct WiFiClient {};

static std::string g_line;
static void dbgf(const char *fmt, ...) {
  char buf[512];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(buf, sizeof buf, fmt, ap);
  va_end(ap);
  g_line += buf;
}
#define DebugTf(...) dbgf(__VA_ARGS__)

static bool platformResolveHost(const char *, IPAddress &ip) { ip = IPAddress(0u); return false; }
static bool netConnectIp(WiFiClient &, const IPAddress &, uint16_t, uint32_t, uint32_t) { return false; }

#include "real_pieces.inc"

static const char *WEATHER = "http://api.example.test/v1/forecast?latitude=10.1234&longitude=20.5678&forecast_days=1&current=temperature_2m";

static std::string run(const char *url) {
  g_line.clear();
  WiFiClient c;
  const bool r = netConnectUrl(c, url, 1000, 1000);
  return r ? std::string("CONNECTED") : g_line;
}
static void row(const char *name, bool ok, const std::string &seen) {
  if (ok) printf("%s ok\n", name);
  else printf("%s FAIL %s\n", name, seen.c_str());
}
static bool has(const std::string &s, const char *t) { return s.find(t) != std::string::npos; }

int main() {
  const std::string w = run(WEATHER);
  row("CONTROL_LINE_NAMES_THE_HOST", has(w, "api.example.test"), w);
  row("NO_LATITUDE_VALUE", !has(w, "10.1234"), w);
  row("NO_LONGITUDE_VALUE", !has(w, "20.5678"), w);
  row("NO_QUERY_KEYS", !has(w, "latitude") && !has(w, "longitude"), w);
  row("NO_PATH", !has(w, "forecast"), w);

  const std::string t = run("http://hook.example.test:8080/path/secret-token?key=abc123");
  row("PORT_URL_HOST_ONLY", has(t, "hook.example.test") && !has(t, "secret-token") && !has(t, "abc123"), t);

  const std::string f = run("ftp://files.example.test/x?latitude=11.2233");
  row("NOT_HTTP_NO_VALUE", !has(f, "11.2233") && !has(f, "latitude"), f);

  const std::string e = run("http:///x?latitude=12.3456");
  row("EMPTY_HOST_NO_VALUE", !has(e, "12.3456") && !has(e, "latitude"), e);

  const std::string n = run("http://a-very-long-host-name-that-is-longer-than-the-host-buffer-of-sixty-four.example.test/?latitude=13.4567");
  row("LONG_HOST_NO_VALUE", !has(n, "13.4567") && !has(n, "latitude"), n);
  return 0;
}
