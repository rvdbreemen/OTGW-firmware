#!/usr/bin/env python3
"""A template function in an .ino file is written as "template<", without a space.

PlatformIO puts a declaration of every .ino function at the top of the sketch. Its pattern (PROTOTYPE_RE in
platformio/builder/tools/pioino.py) knows a template only as "template<...>". With a space it declares the function without the
template line, and the build stops after minutes with "'V' has not been declared" (first build of beta.852, restAPI.ino).
"""
import pathlib
import re
import unittest

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
BAD = re.compile(r"^template\s+<", re.M)      # at the start of a line: a member template inside a struct gets no declaration


def bad_lines(text):
    return [text.count("\n", 0, m.start()) + 1 for m in BAD.finditer(text)]


class InoTemplates(unittest.TestCase):
    def test_no_space_after_template(self):
        files = sorted(SRC.glob("*.ino"))
        self.assertGreater(len(files), 10)
        found = [f"{f.name}:{n}" for f in files for n in bad_lines(f.read_text(encoding="utf-8"))]
        self.assertEqual(found, [], "write template<...> without a space, see the text at the top of this test")

    def test_the_pattern_sees_the_fault(self):
        self.assertEqual(bad_lines("int a;\ntemplate <typename V>\nstatic void f(V v)\n{\n}\n"), [2])
        self.assertEqual(bad_lines("template<typename V>\nstatic void f(V v)\n{\n}\n  template <int N> int g();\n"), [])


if __name__ == "__main__":
    unittest.main()
