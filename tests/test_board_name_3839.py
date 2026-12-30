"""TASK-3839: the boards are called Original OTGW and OTGW32, never OTGW Classic.

Robert, 2026-12-25: 'In de handleidingen en uitingen moet je altijd the Orginal OTGW en OTGW32
gebruiken. Nooit "OTGW Classic".' A loose "a Classic" is wrong too. This test reads the text that
users read: manuals, README, guides, API docs, the web page in all five languages, the firmware
texts and the hardware definitions. The machine-readable hardware_type slug of the Original OTGW
is "otgw-original". It leaves alone: link targets, code identifiers such as esp32-classic and
bClassicPro, and "the classic UI", which is the old web page. ADRs and release notes up to
2.0.0-beta.855 are history.

Robert, 2026-12-28 (CLI): the slug "otgw-classic" becomes "otgw-original": "En ik wil het in de
2.0.0 release goed hebben. Daar mag 'Classic' of 'otgw-classic' niet meer voorkomen in API's of
hardware definities."
"""
import glob
import json
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAST_OLD_BETA = 855   # the last public beta that was published with the old name
SLUG = "otgw-original"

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
        for allowed in (OLD_PAGE, LINK_TARGET, CODE_SPAN, IDENTIFIER):
            rest = allowed.sub(" ", rest)
        if NAME.search(rest):
            hits.append((n, line.strip()[:110]))
    return hits


def offending_value(value):
    return bool(NAME.search(IDENTIFIER.sub(" ", OLD_PAGE.sub(" ", value))))


def json_strings(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from json_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from json_strings(v)
    elif isinstance(obj, str):
        yield obj


def json_paths(obj, prefix=""):
    for k, v in obj.items():
        if isinstance(v, dict):
            yield from json_paths(v, prefix + k + ".")
        elif isinstance(v, str):
            yield prefix + k, v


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


class SlugInDocs(unittest.TestCase):
    """The machine-readable slug of the Original OTGW is otgw-original; the old token is gone."""

    def test_current_docs_use_the_new_slug(self):
        for rel in ("README.md", "docs/MANUAL.md",
                    "docs/api/MQTT.md", "docs/api/openapi.yaml", "docs/hardware/PINOUT.md",
                    "docs/manuals/en/ch09-api-reference.md", "docs/manuals/en/ch11-otgw32-hardware.md",
                    "docs/manuals/en/ch12-classic-vs-otgw32.md",
                    "docs/manuals/nl/h09-api-referentie.md", "docs/manuals/nl/h11-otgw32-hardware.md",
                    "docs/manuals/nl/h12-classic-versus-otgw32.md"):
            text = read(os.path.join(REPO, rel))
            self.assertIn(SLUG, text, rel + " must name hardware_type " + SLUG)
            self.assertNotIn("otgw-classic", text, rel + " still has the old hardware_type token")

    def test_api_and_hardware_definitions(self):
        for rel in ("docs/api/MQTT.md", "docs/api/openapi.yaml", "docs/manuals/en/ch09-api-reference.md",
                    "docs/manuals/nl/h09-api-referentie.md"):
            self.assertIn(SLUG, read(os.path.join(REPO, rel)), rel)
        files = [os.path.join(REPO, "README.md"), os.path.join(REPO, "docs", "MANUAL.md")]
        for pattern in ("docs/manuals/*/*.md", "docs/api/*", "docs/hardware/*.md", "docs/guides/*.md"):
            files += glob.glob(os.path.join(REPO, pattern))
        bad = [os.path.relpath(p, REPO) for p in files
               if os.path.isfile(p) and "otgw-classic" in read(p)]
        self.assertEqual(bad, [], "old slug in docs: %s" % bad)


class WebPage(unittest.TestCase):
    def test_texts_of_the_web_page(self):
        bad = []
        data = os.path.join(REPO, "src", "OTGW-firmware", "data")
        for path in [os.path.join(data, "v2.js")] + sorted(glob.glob(os.path.join(data, "**", "*.json"), recursive=True)):
            for n, line in enumerate(read(path).splitlines(), 1):
                for value in re.findall(r'"\w+"\s*:\s*"((?:[^"\\]|\\.)*)"', line):
                    if offending_value(value):
                        bad.append("%s:%d: %s" % (os.path.relpath(path, REPO), n, value[:110]))
        for path in sorted(glob.glob(os.path.join(REPO, "i18n", "*.json"))):
            for value in json_strings(json.loads(read(path))):
                if offending_value(value):
                    bad.append("%s: %s" % (os.path.relpath(path, REPO), value[:110]))
        page = re.sub(r"<!--.*?-->", " ", read(os.path.join(data, "v2.html")), flags=re.S)
        for value in re.findall(r">([^<]+)<", page):
            if offending_value(value):
                bad.append("v2.html: " + value.strip()[:110])
        self.assertEqual(bad, [], "write Original OTGW in the web page (%d values):\n%s" % (len(bad), "\n".join(bad[:200])))

    def test_board_choices_are_original_otgw(self):
        js = read(os.path.join(REPO, "src", "OTGW-firmware", "data", "v2.js"))
        self.assertIn('"enum_board_classic_mini": "Original OTGW (LOLIN S3 Mini)"', js)
        self.assertIn('"enum_board_classic_pro": "Original OTGW (LOLIN S3 Mini Pro)"', js)
        labels = {"Original OTGW (LOLIN S3 Mini)", "Original OTGW (LOLIN S3 Mini Pro)"}
        for pattern in ("i18n/*.json",):
            for path in sorted(glob.glob(os.path.join(REPO, pattern))):
                if os.path.basename(path) == "packs.json": continue
                vals = set(json_strings(json.loads(read(path))))
                self.assertTrue(labels <= vals, "%s lacks %s" % (os.path.basename(path), labels - vals))

    def test_running_text_has_the_name_too(self):
        """TASK-3967: Original OTGW is a name, so no pack translates it in a sentence either.
        The Dutch pack says which texts name the board. German may join the name in a compound."""
        packs = {os.path.basename(p)[:-5]: dict(json_paths(json.loads(read(p))))
                 for p in glob.glob(os.path.join(REPO, "i18n", "??.json"))}
        keys = [k for k, v in packs["nl"].items() if "Original OTGW" in v]
        self.assertIn("h_set.about_tim", keys)
        self.assertGreaterEqual(len(keys), 5)
        bad = ["%s %s: %s" % (lang, k, texts[k][:110]) for lang, texts in sorted(packs.items())
               for k in keys if k in texts and not re.search(r"Original[ -]OTGW", texts[k])]
        self.assertEqual(bad, [], "write Original OTGW, not a translation (%d texts):\n%s" % (len(bad), "\n".join(bad)))


class FirmwareTexts(unittest.TestCase):
    def test_hardware_definitions_and_api(self):
        boards = read(os.path.join(REPO, "src", "libraries", "Platform", "src", "boards.h"))
        self.assertIn('#define HW_TYPE_NAME      "%s"' % SLUG, boards)
        self.assertIn('#define BOARD_NAME        "Nodoshop OTGW Original (ESP32-S3)"', boards)
        self.assertIn('{ "%s", "Nodoshop OTGW Original (LOLIN S3 Mini)",' % SLUG, boards)
        self.assertIn('{ "%s", "Nodoshop OTGW Original (LOLIN S3 Mini Pro)",' % SLUG, boards)
        fw = read(os.path.join(REPO, "src", "OTGW-firmware", "OTGW-firmware.h"))
        self.assertIn('if (state.hw.eMode == HW_MODE_PIC) return F("%s");' % SLUG, fw)
        upd = read(os.path.join(REPO, "src", "OTGW-firmware", "webui", "update.html"))
        self.assertIn("hw === '%s'" % SLUG, upd)
        for rel in ("src/libraries/Platform/src/boards.h", "src/OTGW-firmware/OTGW-firmware.h",
                    "src/OTGW-firmware/webui/update.html", "src/OTGW-firmware/settingsHelp.h",
                    "src/OTGW-firmware/data/v2.js", "src/OTGW-firmware/data/v2.html"):
            text = read(os.path.join(REPO, rel))
            self.assertNotIn("otgw-classic", text, rel)
            self.assertNotIn("OTGW Classic", text, rel)
            self.assertNotIn("Nodoshop OTGW Classic", text, rel)

    def test_settings_help_says_original_otgw(self):
        help_h = read(os.path.join(REPO, "src", "OTGW-firmware", "settingsHelp.h"))
        self.assertIn("Auto-detect finds an Original OTGW by its PIC.", help_h)
        self.assertIn("Default on an Original OTGW:", help_h)
        hits = [(n, ln.strip()[:110]) for n, ln in enumerate(help_h.splitlines(), 1) if NAME.search(ln)]
        self.assertEqual(hits, [], "write Original OTGW in settingsHelp.h: %s" % hits)


class TheCheckItself(unittest.TestCase):
    def test_it_catches_the_name(self):
        for line in ("An OTGW Classic with a PIC.", "On a Classic, use the USB socket.", "the Classic socket",
                     "as a classic OTGW does", "| De Classic-print |", "OTGW Classic + LOLIN S3 Mini",
                     "Choose **OTGW Classic (LOLIN S3 Mini Pro)**.", "| OTGW Classic (LOLIN S3 Mini) |"):
            self.assertEqual(len(offending_lines(line)), 1, line)

    def test_it_leaves_the_rest_alone(self):
        for line in ("The Original OTGW and the OTGW32.", "`otgw-original` or `otgw32`", "build esp32-classic",
                     "The classic UI was removed.", "a link to the classic `/FSexplorer`",
                     "[Differences](docs/manuals/en/ch12-classic-vs-otgw32.md)",
                     "Choose **Original OTGW (LOLIN S3 Mini Pro)**.",
                     "```\nOTGW Classic\n```"):
            self.assertEqual(offending_lines(line), [], line)

    def test_it_catches_web_values(self):
        self.assertTrue(offending_value("OTGW Classic (LOLIN S3 Mini)"))
        self.assertTrue(offending_value("That is either an OTGW Classic whose PIC does not respond"))
        self.assertFalse(offending_value("Original OTGW (LOLIN S3 Mini)"))
        self.assertFalse(offending_value("Open classic /FSexplorer \u203a"))

    def test_which_release_notes_are_new(self):
        self.assertTrue(is_new_release_note("RELEASE_NOTES_2.0.0-beta.883.md"))
        self.assertTrue(is_new_release_note("RELEASE_NOTES_2.0.0.md"))
        for old in ("RELEASE_NOTES_2.0.0-beta.855.md", "RELEASE_NOTES_1.7.5.md", "RELEASE_NOTES_2.0.0-alpha.900.md"):
            self.assertFalse(is_new_release_note(old), old)


if __name__ == "__main__":
    unittest.main()
