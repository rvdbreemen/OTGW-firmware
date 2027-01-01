"""TASK-2001: the settle rule under study as a replacement for satTuneSettling(), in memory only. Rule "min,band,hold,cap[,gap]":
after a target change of 0.5 C or more the self-tune counts again when min hours have passed and the room has been within band C
of the target for hold hours (breaks shorter than gap minutes are forgiven, default 0), or after cap hours. Today: 2,0.3,0,4."""
import re


def patch(source, rule):
    mn, band, hold, cap, gap = ([float(x) for x in rule.split(",")] + [0.0])[:5]
    new = """  static uint32_t nearMs = 0, lastNearMs = 0; static bool run = false;
  if (!isfinite(t.settleRef)) t.settleRef = target;
  if (fabsf(target - t.settleRef) >= SAT_CT_SETTLE_STEP_C) {
    t.settleRef = target; t.settleSinceMs = nowMs; t.settling = true; run = false;
  } else if (t.settling) {
    const uint32_t age = nowMs - t.settleSinceMs; const bool nr = isfinite(error) && fabsf(error) <= %ff + 1e-4f;
    if (nr) { if (!run) nearMs = nowMs; run = true; lastNearMs = nowMs; }
    else if (run && nowMs - lastNearMs >= (uint32_t)(%f * 60000.0f)) run = false;
    if ((nr && run && age >= (uint32_t)(%f * hourMs) && nowMs - nearMs >= (uint32_t)(%f * hourMs)) || age >= (uint32_t)(%f * hourMs)) t.settling = false;
  } else if (t.ticks == 0) { t.settleRef = target; }
  return t.settling;
}""" % (band, gap, mn, hold, cap)
    s, n = re.subn(r"(static bool satTuneSettling\(SatTune& t, float target, float error, uint32_t nowMs, uint32_t hourMs\)\n\{\n).*?\n\}", lambda m: m.group(1) + new, source, flags=re.S)
    assert n == 1, n
    return s
