#!/usr/bin/env python3
"""TASK-1899 gate: no LittleFS call in a REST handler that runs on the async_tcp task.

Every function in restAPI.ino runs from the ESPAsyncWebServer callbacks, so on the async_tcp task. A LittleFS call
there is a cross-core flash read (or write): when it hangs, the loop task on the same core starves into the task
watchdog (TASK-1865 health crash, beta.182; TASK-1899 /api/v2/simulate crash, gruijter 13 Nov 04:00:54). File work
belongs on the loop task; REST reads what the loop task prepared.

The scanner blanks comments and string literals, maps every `LittleFS.<call>` to the top-level function around it, and
compares the count per function with ALLOWED. A function that is not listed, or a listed one with more calls than its
entry, fails the gate. The entries are known handlers that still do file work on async_tcp; each names the follow-up
task that moves it to the loop task and removes the entry.

OTGW_RESTAPI_INO=<copy of an older restAPI.ino> runs the gate against other code (red on the code before TASK-1899).

TASK-3168 (second part): the scan above only sees `LittleFS.` written inside restAPI.ino. gruijter's beta.474 task watchdog came from
sendDeviceCrashLog() calling readLatestCrashLog() (helperStuff.ino), which opens /reboot_log.txt: a flash read on async_tcp through a
helper. The second part indexes every function of the firmware sources, marks the ones whose own body calls `LittleFS.<call>`, and fails
when a function of restAPI.ino calls one of those helpers directly (one level; name based, so it can over-report a name that is also a
method: the entry then names the reason). ALLOWED_VIA_HELPER lists the known cases, each with the follow-up task that removes it.

Run: python tests/test_rest_no_littlefs_on_async_tcp.py
"""
import os
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REST_INO = Path(os.environ.get("OTGW_RESTAPI_INO", REPO / "src" / "OTGW-firmware" / "restAPI.ino"))

# function -> (LittleFS calls allowed, follow-up task that removes the entry)
ALLOWED = {
}


def blank_comments_and_strings(code: str) -> str:
    """Replace comments, string and char literals by spaces; newlines and offsets stay."""
    out, i, n = [], 0, len(code)
    while i < n:
        c = code[i]
        if code.startswith("//", i):
            j = code.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif code.startswith("/*", i):
            j = code.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", code[i:j])); i = j
        elif c in "\"'":
            j = i + 1
            while j < n and code[j] != c:
                j += 2 if code[j] == "\\" else 1
            j += 1
            out.append(c + " " * max(0, j - i - 2) + c); i = j
        else:
            out.append(c); i += 1
    return "".join(out)


_HEAD = re.compile(r"([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:const\s*)?$")


def littlefs_calls(src: str):
    """[(function, line, call)] for every LittleFS.<name> outside comments and strings."""
    s = blank_comments_and_strings(src.replace("\r\n", "\n"))
    depth, cur, found = 0, None, []
    for m in re.finditer(r"[{}]|\bLittleFS\.\w+", s):
        t = m.group(0)
        if t == "{":
            if depth == 0:
                h = _HEAD.search(s[max(0, m.start() - 300):m.start()].rstrip())
                cur = h.group(1) if h else "?"
            depth += 1
        elif t == "}":
            depth -= 1
            if depth == 0:
                cur = None
        else:
            found.append((cur or "<file scope>", s.count("\n", 0, m.start()) + 1, t))
    return found


def violations(src: str):
    per = {}
    for fn, line, call in littlefs_calls(src):
        per.setdefault(fn, []).append((line, call))
    bad = []
    for fn, calls in sorted(per.items()):
        allowed = ALLOWED.get(fn, (0, None))[0]
        if len(calls) > allowed:
            where = ", ".join("%d %s" % c for c in calls)
            bad.append("%s: %d LittleFS call(s), %d allowed (%s)" % (fn, len(calls), allowed, where))
    return bad, per


def function_body(src: str, name: str) -> str:
    s = src.replace("\r\n", "\n")
    m = re.search(r"\b" + re.escape(name) + r"\s*\([^;{}]*\)\s*\{", s)
    if not m:
        raise AssertionError(name + " not found in " + str(REST_INO))
    blank = blank_comments_and_strings(s)
    i, depth = m.end() - 1, 0
    for j in range(i, len(blank)):
        if blank[j] == "{":
            depth += 1
        elif blank[j] == "}":
            depth -= 1
            if depth == 0:
                return s[i:j + 1]
    raise AssertionError("unbalanced braces in " + name)


# TASK-3168: REST handlers that reach LittleFS through a helper, still on async_tcp today. handler -> (helpers allowed, follow-up).
# Filled from the first run of the helper scan on origin/dev 5b97013ea (2026-11-29); each line is work for the follow-up task.
ALLOWED_VIA_HELPER = {
    "handleFilesystem":        ({"apilistfiles"},        "TASK-3171"),   # directory listing
    "handleFirmware":          ({"apifirmwarefilelist"}, "TASK-3171"),   # directory listing + GetVersion reads
    "handleSAT":               ({"writeSettings"},       "TASK-3171"),   # BLE roster routes: settings.ini WRITE on async_tcp
    "sendFilesystemHashCheck": ({"getFilesystemHash"},   "TASK-3171"),   # reads the filesystem hash file
}

SRC_DIR = REPO / "src" / "OTGW-firmware"
_KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof", "else", "catch", "defined"}


def function_index(rest_src: str):
    """{function: [(file, blanked body)]} over every firmware source file; restAPI.ino is taken from rest_src."""
    index = {}
    for f in sorted(list(SRC_DIR.glob("*.ino")) + list(SRC_DIR.glob("*.h")) + list(SRC_DIR.glob("*.cpp"))):
        text = rest_src if f.name == "restAPI.ino" else f.read_text(encoding="utf-8", errors="replace")
        s = blank_comments_and_strings(text.replace("\r\n", "\n"))
        depth, cur, start = 0, None, 0
        for m in re.finditer(r"[{}]", s):
            if m.group(0) == "{":
                if depth == 0:
                    h = _HEAD.search(s[max(0, m.start() - 300):m.start()].rstrip())
                    cur, start = (h.group(1) if h else None), m.start()
                depth += 1
            else:
                depth -= 1
                if depth == 0 and cur:
                    index.setdefault(cur, []).append((f.name, s[start:m.start() + 1]))
                    cur = None
    return index


def helper_violations(rest_src: str):
    """[(handler, helpers)]: functions of restAPI.ino that call a function whose own body touches LittleFS (beyond ALLOWED_VIA_HELPER)."""
    index = function_index(rest_src)
    touching = {n for n, lst in index.items() if any(re.search(r"\bLittleFS\.\w+", b) for f, b in lst if f != "restAPI.ino")}
    found = {}
    for name, lst in index.items():
        for f, body in lst:
            if f != "restAPI.ino":
                continue
            for c in set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", body)):
                if c in touching and c != name and c not in _KEYWORDS:
                    found.setdefault(name, set()).add(c)
    bad = []
    for name, helpers in sorted(found.items()):
        extra_helpers = helpers - set(ALLOWED_VIA_HELPER.get(name, (set(), None))[0])
        if extra_helpers:
            bad.append((name, sorted(extra_helpers)))
    return bad, found


class RestLittleFSGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = REST_INO.read_text(encoding="utf-8")

    def test_no_unlisted_littlefs_call_in_a_rest_handler(self):
        bad, _ = violations(self.src)
        self.assertEqual(bad, [], "LittleFS on the async_tcp task (move it to the loop task):\n  " + "\n  ".join(bad))

    def test_allow_list_is_not_stale(self):
        # an entry whose handler no longer touches LittleFS must go, so the list only names real exceptions
        _, per = violations(self.src)
        stale = [fn for fn in ALLOWED if fn not in per]
        self.assertEqual(stale, [], "remove these ALLOWED entries, their handlers no longer call LittleFS")

    def test_gate_fails_on_an_unlisted_call(self):
        # the gate itself: one LittleFS call added to a handler that is not listed must be reported
        body = function_body(self.src, "sendSimulationStatus")
        mutated = self.src.replace(body, body[:-1] + "  (void)LittleFS.exists(\"/x\");\n}", 1)
        bad, _ = violations(mutated)
        self.assertTrue(any(b.startswith("sendSimulationStatus:") for b in bad), bad)

    def test_no_rest_handler_reaches_littlefs_through_a_helper(self):
        # TASK-3168: red on 7d20639 (sendDeviceCrashLog -> readLatestCrashLog), green once the handler serves the RAM cache
        bad, _ = helper_violations(self.src)
        self.assertEqual(bad, [], "a REST handler reaches LittleFS through a helper on the async_tcp task (move the read to the loop task, "
                                  "serve RAM):\n  " + "\n  ".join("%s -> %s" % b for b in bad))

    def test_helper_allow_list_is_not_stale(self):
        _, found = helper_violations(self.src)
        stale = [h for h, (helpers, _task) in ALLOWED_VIA_HELPER.items() if not set(helpers) & found.get(h, set())]
        self.assertEqual(stale, [], "remove these ALLOWED_VIA_HELPER entries, the handler no longer calls those helpers")

    def test_helper_gate_fails_on_a_new_call(self):
        # the gate itself: a handler that starts calling readLatestCrashLog() must be reported
        body = function_body(self.src, "sendDeviceCrashLog")
        mutated = self.src.replace(body, body[:-1] + "  char s[8], d[8]; (void)readLatestCrashLog(s, 8, d, 8);\n}", 1)
        bad, _ = helper_violations(mutated)
        self.assertTrue(any(h == "sendDeviceCrashLog" and "readLatestCrashLog" in hs for h, hs in bad), bad)

    def test_gate_ignores_comments_and_strings(self):
        bad, _ = violations('void f() {\n  // LittleFS.exists("/a")\n  const char* t = "LittleFS.open";\n}\n')
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
