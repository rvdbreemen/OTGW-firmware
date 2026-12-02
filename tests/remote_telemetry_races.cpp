// Host harness for flip review M7 (settings snapshot line reader) and M8 (one-at-a-time claim). Compiled by
// tests/test_remote_telemetry_races.py, also with mutants of the two REAL headers (the first versions).
// Output per case: <NAME> ok | <NAME> FAIL <what>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <atomic>
#include <vector>
#include "RemoteTelemetrySnapshot.h"
#include "RemoteTelemetryClaim.h"

static void report(const char *n, bool ok, const char *w) { if (ok) printf("%s ok\n", n); else printf("%s FAIL %s\n", n, w); }

// the file is parsed like remoteTelemetrySettingsSnapshot(): list of (key,value)
static std::vector<std::pair<std::string, std::string>> parse(const std::string &file) {
  std::vector<std::pair<std::string, std::string>> out;
  size_t pos = 0;
  char line[192], key[64], val[96];
  size_t len; bool cut;
  while (rtel::snapshotReadLine([&]() { return pos < file.size() ? (int)(unsigned char)file[pos++] : -1; }, line, sizeof(line), len, cut)) {
    if (!rtel::snapshotParseLine(line, cut, key, sizeof(key), val, sizeof(val))) continue;
    out.emplace_back(key, val);
  }
  return out;
}

int main() {
  // a long value whose tail looks like a key line: the first version read the tail as the next line
  std::string longv(300, 'a');
  std::string tail = "  \"fakekey\": \"leak\",\n";
  std::string file = "{\n  \"webhook\": \"" + longv + tail.substr(0, 0) + "\"" + ",\n  \"x\": \"1\",\n";
  // put a fake key INSIDE the long line, after 190 bytes, where the old reader cut
  std::string inner = "  \"long\": \"" + std::string(200, 'b') + "\", \"fakekey\": \"leak\", more\n  \"after\": \"2\",\n";
  auto kv = parse(inner);
  bool fake = false, after = false, longCut = false;
  for (auto &p : kv) { if (p.first == "fakekey") fake = true; if (p.first == "after") after = true; if (p.first == "long" && p.second == "(cut)") longCut = true; }
  for (auto &p : kv) if (p.first != "long" && p.first != "after") fake = true;   // any other key came out of a cut tail
  report("LONG_TAIL_NOT_A_KEY", !fake && kv.size() == 2,"the tail of a long line was parsed as a key");
  report("NEXT_LINE_KEPT", after, "the line after a long line was lost");
  report("LONG_MARKED", longCut, "a cut line did not give (cut)");
  auto kv2 = parse("  \"a\": \"1\",\n  \"b\": 22,\n");
  report("NORMAL", kv2.size() == 2 && kv2[0].second == "1" && kv2[1].second == "22", "normal lines changed");

  // M8: 8 threads race into the claim; the body must never run twice at the same time
  rtel::ClaimFlag fl;
  std::atomic<int> inside{0}, maxInside{0}, ran{0};
  std::vector<std::thread> ts;
  for (int t = 0; t < 8; t++) ts.emplace_back([&]() {
    for (int i = 0; i < 20000; i++) {
      rtel::Claim c(fl);
      if (!c.got()) continue;
      int now = ++inside;
      int m = maxInside.load(); while (now > m && !maxInside.compare_exchange_weak(m, now)) {}
      ran++;
      --inside;
    }
  });
  for (auto &t : ts) t.join();
  report("CLAIM_EXCLUSIVE", maxInside == 1 && ran > 0, "two tasks were inside the claim at once");
  { rtel::Claim a(fl); rtel::Claim b(fl); report("CLAIM_SECOND_REFUSED", a.got() && !b.got(), "a second claim got in"); }
  { rtel::Claim c(fl); report("CLAIM_RELEASED", c.got(), "the claim was not released"); }
  return 0;
}
