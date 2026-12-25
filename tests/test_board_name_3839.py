"""TASK-3839: the boards are called Original OTGW and OTGW32, never OTGW Classic.

Robert, 2026-12-25: 'In de handleidingen en uitingen moet je altijd the Orginal OTGW en OTGW32
gebruiken. Nooit "OTGW Classic".' A loose "a Classic" is wrong too. This test reads the text that
users read. It leaves alone: code, identifiers (otgw-classic, esp32-classic), link targets, and
"the classic UI", which is the old web page. ADRs and release notes up to 2.0.0-beta.855 are history.
"""
import glob
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAST_OLD_BETA = 855   # the last public beta that was published with the old name

PATTERNS = [
    "README.md",
    "docs/MANUAL.md",
    "docs/manuals/en/*.md",
    "docs/manuals/nl/*.md",
    "docs/guides/*.md",
    "docs/hardware/*.md",
    "docs/api/*.md",
    "docs/api/openapi.yaml",
    "docs/BREAKING_CHANGES.md",
]

# The old web page, not a board.
OLD_PAGE = re.compile(r"classic (?:web )?(?:UI|interface)\b|classic display preferences|classic `?/FSexplorer", re.I)
# The choices of the setting Hardware board, quoted as the web page shows them. Goes out in the same
# commit that changes the web page (see WebPage below).
UI_LABEL = re.compile(r"OTGW Classic \(LOLIN S3 Mini(?: Pro)?\)")
LINK_TARGET = re.compile(r"\]\([^)]*\)|https?://\S+")
IDENTIFIER = re.compile(r"[\w.]+-classic\b|\bclassic[-_]\w[\w.-]*")   # lower case only: "Classic-print" is the board
CODE_SPAN = re.compile(r"`[^`]*`")
NAME = re.compile(r"\bclassic\b", re.I)


def offending_lines(text):
    hits, fence = [], False
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        rest = line
        for allowed in (OLD_PAGE, UI_LABEL, LINK_TARGET, CODE_SPAN, IDENTIFIER):
            rest = allowed.sub(" ", rest)
        if NAME.search(rest):
            hits.append((n, line.strip()[:110]))
    return hits


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def unreleased(text):
    m = re.search(r"^## \[Unreleased\].*?(?=^## \[|\Z)", text, re.M | re.S)
    return m.group(0) if m else None


def is_new_release_note(name):
    m = re.fullmatch(r"RELEASE_NOTES_(\d+)\.\d+\.\d+(?:-(alpha|beta)\.(\d+))?\.md", name)
    if not m or int(m.group(1)) < 2:
        return False
    if m.group(2) is None:
        return True
    return m.group(2) == "beta" and int(m.group(3)) > LAST_OLD_BETA


class BoardNameInDocs(unittest.TestCase):
    def check(self, paths):
        bad = []
        for path in paths:
            for n, line in offending_lines(read(path)):
                bad.append("%s:%d: %s" % (os.path.relpath(path, REPO), n, line))
        self.assertEqual(bad, [], "write Original OTGW, not Classic (%d lines):\n%s" % (len(bad), "\n".join(bad[:400])))

    def test_manuals_readme_and_guides(self):
        paths = []
        for pattern in PATTERNS:
            found = sorted(glob.glob(os.path.join(REPO, pattern)))
            self.assertTrue(found, "no file for " + pattern)
            paths += found
        self.check(paths)

    def test_new_release_notes(self):
        self.check([p for p in sorted(glob.glob(os.path.join(REPO, "docs/releases/*.md")))
                    if is_new_release_note(os.path.basename(p))])

    def test_changelog_unreleased(self):
        part = unreleased(read(os.path.join(REPO, "CHANGELOG.md")))
        self.assertIsNotNone(part, "CHANGELOG.md has no [Unreleased] part")
        self.assertEqual(offending_lines(part), [], "write Original OTGW in CHANGELOG [Unreleased]")


class WebPage(unittest.TestCase):
    # otgw-webui changes these texts. That commit removes this decorator and UI_LABEL above: the test
    # then passes, and an expected failure that passes makes the run red.
    @unittest.expectedFailure
    def test_texts_of_the_web_page(self):
        bad = []
        data = os.path.join(REPO, "src", "OTGW-firmware", "data")
        for path in [os.path.join(data, "v2.js")] + sorted(glob.glob(os.path.join(data, "**", "*.json"), recursive=True)):
            for n, line in enumerate(read(path).splitlines(), 1):
                for value in re.findall(r'"\w+"\s*:\s*"((?:[^"\\]|\\.)*)"', line):
                    if NAME.search(IDENTIFIER.sub(" ", OLD_PAGE.sub(" ", value))):
                        bad.append("%s:%d: %s" % (os.path.relpath(path, REPO), n, value[:110]))
        page = re.sub(r"<!--.*?-->", " ", read(os.path.join(data, "v2.html")), flags=re.S)
        for value in re.findall(r">([^<]+)<", page):
            if NAME.search(IDENTIFIER.sub(" ", OLD_PAGE.sub(" ", value))):
                bad.append("v2.html: " + value.strip()[:110])
        self.assertEqual(bad, [])


class TheCheckItself(unittest.TestCase):
    def test_it_catches_the_name(self):
        for line in ("An OTGW Classic with a PIC.", "On a Classic, use the USB socket.", "the Classic socket",
                     "as a classic OTGW does", "| De Classic-print |", "OTGW Classic + LOLIN S3 Mini"):
            self.assertEqual(len(offending_lines(line)), 1, line)

    def test_it_leaves_the_rest_alone(self):
        for line in ("The Original OTGW and the OTGW32.", "`otgw-classic` or `otgw32`", "build esp32-classic",
                     "The classic UI was removed.", "a link to the classic `/FSexplorer`",
                     "[Differences](docs/manuals/en/ch12-classic-vs-otgw32.md)", "Choose **OTGW Classic (LOLIN S3 Mini Pro)**.",
                     "```\nOTGW Classic\n```"):
            self.assertEqual(offending_lines(line), [], line)

    def test_which_release_notes_are_new(self):
        self.assertTrue(is_new_release_note("RELEASE_NOTES_2.0.0-beta.883.md"))
        self.assertTrue(is_new_release_note("RELEASE_NOTES_2.0.0.md"))
        for old in ("RELEASE_NOTES_2.0.0-beta.855.md", "RELEASE_NOTES_1.7.5.md", "RELEASE_NOTES_2.0.0-alpha.900.md"):
            self.assertFalse(is_new_release_note(old), old)


if __name__ == "__main__":
    unittest.main()
