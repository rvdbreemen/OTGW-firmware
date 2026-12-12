// Host harness for TASK-3423 P3. Compiled by tests/test_clamp_setting_float_line.py around the REAL clampSettingFloat() cut out of
// settingStuff.ino (real_pieces.inc). The function also parses SATweatherlat and SATweatherlon; when a non-finite value is posted it
// printed the posted text and the CURRENT value at two decimals. Stubs: the debug sink and constrain(). Output, one line per case:
//   <NAME> ok | <NAME> FAIL <the line or the value seen>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <string>

#define PSTR(x) x
#define F(x) x
#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))

static std::string g_line;
static void dbgf(const char *fmt, ...) {
  char buf[256];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(buf, sizeof buf, fmt, ap);
  va_end(ap);
  g_line += buf;
}
#define DebugTf(...) dbgf(__VA_ARGS__)
#define DebugTln(...) dbgf("%s\n", __VA_ARGS__)

#include "real_pieces.inc"

static void row(const char *name, bool ok, const std::string &seen) {
  if (ok) printf("%s ok\n", name);
  else printf("%s FAIL %s\n", name, seen.c_str());
}
static bool has(const std::string &s, const char *t) { return s.find(t) != std::string::npos; }

int main() {
  const float cur = 52.0499992f;   // float32 of the 2-decimal UI value 52.05, the current latitude
  g_line.clear();
  float r = clampSettingFloat("nan", cur, -90.0f, 90.0f);
  const std::string nanLine = g_line;
  row("CONTROL_LINE_PRINTED_AND_CURRENT_KEPT", !nanLine.empty() && r == cur, nanLine);
  row("NO_CURRENT_VALUE_AT_TWO_DECIMALS", !has(nanLine, "52.05") && !has(nanLine, "52.04"), nanLine);
  row("NO_CURRENT_VALUE_AT_ANY_PRECISION", !has(nanLine, "52."), nanLine);

  g_line.clear();
  r = clampSettingFloat("inf52.1234", cur, -90.0f, 90.0f);
  row("POSTED_TEXT_WITH_DIGITS_NOT_ECHOED", !has(g_line, "52.1234") && r == cur, g_line);

  g_line.clear();
  r = clampSettingFloat("-inf", -3.5f, 0.0f, 30.0f);
  row("OTHER_SETTING_KEEPS_CURRENT", r == -3.5f, g_line);

  g_line.clear();
  r = clampSettingFloat("20.5678", cur, -90.0f, 90.0f);
  row("FINITE_VALUE_PASSES_SILENTLY", g_line.empty() && r > 20.567f && r < 20.568f, g_line);
  g_line.clear();
  r = clampSettingFloat("123.4", cur, -90.0f, 90.0f);
  row("FINITE_VALUE_IS_CLAMPED", g_line.empty() && r == 90.0f, g_line);
  return 0;
}
