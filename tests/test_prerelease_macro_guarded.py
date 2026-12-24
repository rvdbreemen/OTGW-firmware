"""TASK-2932: _VERSION_PRERELEASE may only be used where it exists.

A stable release comments out `#define _VERSION_PRERELEASE` in version.h. Any use of the macro outside a
positive `#if defined(_VERSION_PRERELEASE)` / `#ifdef _VERSION_PRERELEASE` block then compiles to something
wrong without an error: OLED.ino:358 stringified the bare token and the device page read
'FW 2.0.0-_VERSION_PRERELEASE' (found by the TASK-2929 production dry run).

This test scans every source file in src/OTGW-firmware line by line, tracks the preprocessor block stack and
fails on a use of the macro that is not: inside a positive prerelease block (the #if branch, not its #else),
in a preprocessor condition (#if / #ifdef / #ifndef / #elif), in a comment, or the #define in version.h.
"""
import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
MACRO = "_VERSION_PRERELEASE"
POSITIVE = re.compile(r"^\s*#\s*(?:if\s+defined\s*\(\s*_VERSION_PRERELEASE\s*\)|ifdef\s+_VERSION_PRERELEASE(?!\w))")
COND = re.compile(r"^\s*#\s*(if|ifdef|ifndef|elif|else|endif)\b")


def strip_comments(line, in_block):
    out, i = [], 0
    while i < len(line):
        if in_block:
            j = line.find("*/", i)
            if j < 0:
                return "".join(out), True
            i, in_block = j + 2, False
            continue
        if line.startswith("//", i):
            break
        if line.startswith("/*", i):
            in_block = True
            i += 2
            continue
        out.append(line[i])
        i += 1
    return "".join(out), in_block


def unguarded_uses(text, name):
    stack, hits, in_block = [], [], False   # stack entries: True while inside a positive prerelease #if branch
    for no, raw in enumerate(text.splitlines(), 1):
        code, in_block = strip_comments(raw, in_block)
        m = COND.match(code)
        if m:
            kind = m.group(1)
            if kind in ("if", "ifdef", "ifndef"):
                stack.append(bool(POSITIVE.match(code)))
            elif kind in ("elif", "else"):
                if stack:
                    stack[-1] = False
            elif kind == "endif" and stack:
                stack.pop()
            continue
        if MACRO not in code:
            continue
        if name == "version.h" and re.match(r"^\s*#\s*define\s+_VERSION_PRERELEASE\b", code):
            continue
        if any(stack):
            continue
        hits.append("%s:%d: %s" % (name, no, raw.strip()))
    return hits


def split_stable(text):
    """(code of a stable build, code that only a prerelease has), without comments, strings and preprocessor lines."""
    stack, in_block, stable, only_pre = [], False, [], []   # stack entries: True while the branch exists only in a prerelease
    for raw in text.splitlines():
        code, in_block = strip_comments(re.sub(r'"(?:\\.|[^"\\])*"', '""', raw), in_block)
        m = COND.match(code)
        if m:
            kind = m.group(1)
            if kind in ("if", "ifdef", "ifndef"):
                stack.append(bool(POSITIVE.match(code)) and "||" not in code)
            elif kind in ("elif", "else") and stack:
                stack[-1] = False
            elif kind == "endif" and stack:
                stack.pop()
        elif not code.lstrip().startswith("#"):
            (only_pre if any(stack) else stable).append(code)
    return "\n".join(stable), "\n".join(only_pre)


# A name at the start of a line: a variable, a function or a type. Members and locals are indented.
DECLARED = re.compile(r"^(?:extern\s+|static\s+|inline\s+|volatile\s+|const\s+)*(?:struct|enum(?:\s+class)?|class|[A-Za-z_][\w:<>]*[\s*&]+)\s*"
                      r"([A-Za-z_]\w*)\s*(?=[;=({\[:])", re.M)
TYPE = re.compile(r"^(?:struct|enum(?:\s+class)?|class)\s+([A-Za-z_]\w*)", re.M)
SIGNATURE = re.compile(r"^[A-Za-z_][\w:<>*& ]*\(([^;{}()]*)\)\s*\{", re.M)
DEFINED = re.compile(r"^[A-Za-z_][\w:<>*& ]*?[\s*&]([A-Za-z_]\w*)\s*\([^;{}]*\)\s*\{", re.M)
KEYWORDS = {"if", "for", "while", "switch", "return", "operator", "sizeof"}


def stable_build_errors(files):
    """files: {name: text}. What a stable build does not compile, because the declaration exists only in a prerelease."""
    parts = {n: split_stable(t) for n, t in files.items()}
    stable_all = "\n".join(s for s, _p in parts.values())
    known = set(DECLARED.findall(stable_all)) | set(TYPE.findall(stable_all)) | set(re.findall(r"#\s*define\s+(\w+)", "\n".join(files.values())))
    hits = []
    only_pre = {d for _s, p in parts.values() for d in DECLARED.findall(p)} - known - KEYWORDS
    for n, (s, _p) in parts.items():
        for line in s.splitlines():
            for name in sorted(only_pre & set(re.findall(r"(?<![\w.>])[A-Za-z_]\w*", line))):
                hits.append("%s uses %s: %s" % (n, name, line.strip()))
    # declared for every build, but the body exists only in a prerelease: that compiles and does not link
    no_body = {d for _s, p in parts.values() for d in DEFINED.findall(p)} - set(DEFINED.findall(stable_all)) - only_pre - KEYWORDS
    for n, (s, _p) in parts.items():
        for line in s.splitlines():
            if line[:1].isspace():             # a call is indented, the declaration is not
                for name in sorted(no_body & set(re.findall(r"(?<![\w.>])([A-Za-z_]\w*)\s*\(", line))):
                    hits.append("%s calls %s, which has no body: %s" % (n, name, line.strip()))
    types = {t for _s, p in parts.values() for t in TYPE.findall(p)} - set(TYPE.findall(stable_all))
    for n, (_s, p) in parts.items():
        if not n.endswith(".ino"):
            continue                       # only for .ino files the Arduino build writes a prototype, outside the #if
        for args in SIGNATURE.findall(p):
            for t in sorted(types & set(re.findall(r"\w+", args))):
                hits.append("%s: the prototype of a function with (%s) needs %s" % (n, args.strip(), t))
    return hits


class DeclaredInAStableBuild(unittest.TestCase):
    """Three kinds stopped the stable trial builds of beta.819 on 2026-12-24 (TASK-3698 twice and TASK-3329). A quick scan, not a compiler:
    only a real stable build proves that a stable build compiles."""

    def test_firmware(self):
        files = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in sorted(SRC.rglob("*"))
                 if p.suffix in (".ino", ".h", ".cpp", ".c") and "libraries" not in p.parts}
        hits = stable_build_errors(files)
        self.assertEqual(hits, [], "a stable build does not compile:\n" + "\n".join(hits))

    def test_the_scan_catches_the_three_kinds(self):
        guard = "#if defined(_VERSION_PRERELEASE)\n%s\n#endif\n"
        var = guard % "extern uint32_t refused;"
        self.assertEqual(len(stable_build_errors({"a.ino": var + "struct Live {\n  const uint32_t r = refused;\n};\n"})), 1)
        self.assertEqual(stable_build_errors({"a.ino": var + guard % "void f() {\n  use(refused);\n}"}), [])
        self.assertEqual(stable_build_errors({"a.ino": "extern uint32_t refused;\nvoid f() {\n  use(refused);\n}\n"}), [])
        walk = guard % "static void walk(Map& m) { go(m); }"
        self.assertEqual(len(stable_build_errors({"m.h": guard % "struct Map {\n  int a;\n};", "a.ino": walk})), 1)
        self.assertEqual(stable_build_errors({"m.h": "struct Map;\n" + guard % "struct Map {\n  int a;\n};", "a.ino": walk}), [])
        note = guard % "void note(int n) {\n  count += n;\n}"
        use = "void note(int n);\nvoid f() {\n  note(1);\n}\n"
        self.assertEqual(len(stable_build_errors({"a.h": use, "a.ino": note})), 1)
        self.assertEqual(stable_build_errors({"a.h": use, "a.ino": "void note(int n) {\n  count += n;\n}\n"}), [])


class PrereleaseMacroGuarded(unittest.TestCase):
    def test_no_unguarded_use_in_firmware_sources(self):
        hits = []
        for p in sorted(SRC.rglob("*")):
            if p.suffix not in (".ino", ".h", ".cpp", ".c") or "libraries" in p.parts:
                continue
            hits += unguarded_uses(p.read_text(encoding="utf-8", errors="replace"), p.name)
        self.assertEqual(hits, [], "uses of %s that a stable build compiles wrong:\n%s" % (MACRO, "\n".join(hits)))

    def test_the_scanner_catches_the_known_patterns(self):
        bad = '#define S(x) #x\nconst char* v = "FW-" S(_VERSION_PRERELEASE);\n'
        self.assertEqual(len(unguarded_uses(bad, "x.ino")), 1)
        in_else = "#if defined(_VERSION_PRERELEASE)\nint a;\n#else\nconst char* v = S(_VERSION_PRERELEASE);\n#endif\n"
        self.assertEqual(len(unguarded_uses(in_else, "x.ino")), 1)
        ok = "#if defined(_VERSION_PRERELEASE)\nconst char* v = S(_VERSION_PRERELEASE); // fine\n#endif\n// _VERSION_PRERELEASE in a comment\n"
        self.assertEqual(unguarded_uses(ok, "x.ino"), [])


if __name__ == "__main__":
    unittest.main()
