#!/usr/bin/env python3
"""A function that takes a type declared in an .ino needs its own prototype after that type.

The Arduino builder merges the .ino files (OTGW-firmware.ino first, then the others in
alphabetical order) into one OTGW-firmware.ino.cpp and inserts an auto-generated prototype of
every function just before the first function definition of the sketch. A function whose
parameter list or return type names a struct, class or enum (or a `typedef struct {...} Name;`) that an
.ino declares after that point gets a prototype above its type, and the build stops with "'<Type>' does not name a type". Host tests
compile slices without those prototypes, so only the real build saw it (TASK-1885: first build
of satEmitStatusLive(JsonEmit&, const SatStatusLive&)).

The builder leaves a function alone when the sketch already declares it, which is how the
firmware does it today (OTDirect.ino: struct FlameRatioBuf, then
`static void flameRatioBufCommit(FlameRatioBuf &b);`). This gate asks for exactly that: such a
function has an explicit declaration somewhere before its definition, or takes plain types.

Old-vs-fix: OTGW_FW_DIR=<a directory with the .ino files of another revision>.
Run: python tests/test_ino_prototype_hoisting.py
"""
import os
import re
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = Path(os.environ.get("OTGW_FW_DIR") or HERE.parent / "src" / "OTGW-firmware")
MAIN = "OTGW-firmware.ino"

TYPE_RX = re.compile(r"^(?:struct|class|enum(?:\s+class)?)\s+(\w+)\b[^;{]*\{", re.M)
# TASK-3494: `typedef struct {...} Name;` (also enum and class) declares Name after the closing brace.
TYPEDEF_RX = re.compile(r"^typedef\s+(?:struct|class|enum(?:\s+class)?)\b[^;{]*\{[^{}]*\}\s*(\w+)\s*;", re.M)
# A top-level function definition: return type (group 1), name (2), parameter list (3), then the body brace.
FUNC_RX = re.compile(r"^(?!\s)(?!(?:if|for|while|switch|return|else)\b)([\w:<>,\*&\s]*?)\b(\w+)\s*\(([^;{}()]*)\)\s*(?:const\s*)?\{", re.M)
KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof", "else"}


def strip_comments(src):
    """Blank comments and string/char literals, keeping newlines. String-aware: a "/*" inside a
    literal (a route or MIME pattern) must not open a comment."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c == "/" and src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif c == "/" and src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", src[i:j]))
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            out.append(c + " " * max(0, min(j, n) - i - 1) + c)
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def merged_sketch(fw):
    names = [MAIN] + sorted(p.name for p in fw.glob("*.ino") if p.name != MAIN)
    return "\n".join(strip_comments((fw / n).read_text(encoding="utf-8")) for n in names)


def offending_functions(fw):
    text = merged_sketch(fw)
    first_func = FUNC_RX.search(text)
    hoist_at = first_func.start() if first_func else 0
    late_types = {m.group(1) for rx in (TYPE_RX, TYPEDEF_RX) for m in rx.finditer(text) if m.start() > hoist_at}
    headers = "\n".join(strip_comments(p.read_text(encoding="utf-8")) for p in fw.glob("*.h"))
    bad = []
    for m in FUNC_RX.finditer(text):
        ret, name, params = m.group(1), m.group(2), m.group(3)
        if name in KEYWORDS:
            continue
        # TASK-3494: the return type counts too (restHoldFill returned RestHoldResult, declared later in restAPI.ino)
        used = [t for t in late_types if re.search(r"\b" + t + r"\b", ret + " " + params)]
        if not used:
            continue
        decl = re.compile(r"\b" + name + r"\s*\([^;{}()]*\)\s*;")
        if decl.search(text, 0, m.start()) or decl.search(headers):
            continue
        line = text.count("\n", 0, m.start()) + 1
        bad.append(f"{ret.strip().splitlines()[-1].strip() if ret.strip() else ''} {name}({params.strip()}) uses {', '.join(sorted(used))} (merged line {line})")
    return bad


# TASK-3628: PROTOTYPE_RE of platformio/builder/tools/pioino.py (PlatformIO writes a prototype for every match)
PIO_RX = re.compile(r"^((?:template\<.*\>\s*)?([a-z_\d\&]+\*?\s+){1,2}([a-z_\d]+\s*)\([a-z_,\.\*\&\[\]\s\d]*\))\s*(\{|;)", re.M | re.I)


def mixed_linkage(text):
    """Names that get a static and a non-static prototype. The builder does not look at #if, so a stand-in for a build
    without some hardware counts too: "was declared 'extern' and later 'static'" (first build of beta.766)."""
    seen = {}
    for m in PIO_RX.finditer(text):
        seen.setdefault(m.group(3).strip(), set()).add(m.group(1).startswith("static"))
    return sorted(n for n, kinds in seen.items() if len(kinds) > 1)


class PrototypeHoisting(unittest.TestCase):
    def test_no_function_is_static_in_one_place_and_not_in_another(self):
        self.assertEqual(mixed_linkage(merged_sketch(FW)), [], "drop 'static' on the stand-in, or on both")

    def test_no_function_takes_a_late_ino_type_without_its_own_prototype(self):
        bad = offending_functions(FW)
        self.assertEqual(bad, [], "these functions need a prototype after their parameter type:\n  " + "\n  ".join(bad))

    def test_the_gate_sees_the_existing_pattern(self):
        # FlameRatioBuf is declared in OTDirect.ino and passed by reference; the explicit
        # prototype after it is what keeps the build working. Without it the gate must fire.
        text = merged_sketch(FW)
        self.assertIn("flameRatioBufCommit", text)
        self.assertRegex(text, r"static void flameRatioBufCommit\(FlameRatioBuf &b\);")



class Fixtures(unittest.TestCase):
    """TASK-3494: the gate on small sketches, one shape each (the TASK-3429 shape: parameter type and return type declared later)."""

    FIRST = "void setup() {\n}\n"

    def check(self, later, expect_bad):
        with tempfile.TemporaryDirectory() as d:
            Path(d, MAIN).write_text(self.FIRST, encoding="utf-8")
            Path(d, "zzz.ino").write_text(later, encoding="utf-8")
            bad = offending_functions(Path(d))
        self.assertEqual(bool(bad), expect_bad, bad)
        return bad

    def test_a_static_stand_in_for_a_real_function_is_flagged(self):
        real, stub = "#if A\nuint32_t gw() {\n  return 1;\n}\n#endif\n", "#if !A\n%suint32_t gw() { return 0; }\n#endif\n"
        self.assertEqual(mixed_linkage(real + stub % "static "), ["gw"])
        self.assertEqual(mixed_linkage(real + stub % ""), [])

    def test_parameter_type_declared_later_is_flagged(self):
        self.check("struct Pool { int a; };\nstatic void fill(Pool& p) {\n}\n", True)

    def test_return_type_declared_later_is_flagged(self):
        bad = self.check("enum Res { A = 0, B = 1 };\nstatic Res fill(bool x) {\n  return A;\n}\n", True)
        self.assertIn("Res", bad[0])

    def test_typedef_struct_return_and_parameter_are_flagged(self):
        self.check("typedef struct { int a; } Pool;\nstatic Pool make(int x) {\n  Pool p; return p;\n}\n", True)
        self.check("typedef struct { int a; } Pool;\nstatic void use(Pool *p) {\n}\n", True)

    def test_an_explicit_declaration_before_the_definition_clears_both(self):
        self.check("enum Res { A = 0 };\nstatic Res fill(bool x);\nstatic Res fill(bool x) {\n  return A;\n}\n", False)
        self.check("typedef struct { int a; } Pool;\nstatic void use(Pool *p);\nstatic void use(Pool *p) {\n}\n", False)

    def test_plain_types_pass_and_a_type_declared_before_the_first_function_is_not_late(self):
        self.check("static unsigned fill(bool x) {\n  return 1;\n}\n", False)
        with tempfile.TemporaryDirectory() as d:
            Path(d, MAIN).write_text("enum Early { E = 1 };\nvoid setup() {\n}\nstatic Early f(Early e) {\n  return e;\n}\n", encoding="utf-8")
            self.assertEqual(offending_functions(Path(d)), [])

if __name__ == "__main__":
    unittest.main(verbosity=2)
