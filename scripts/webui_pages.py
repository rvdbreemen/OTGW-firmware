#!/usr/bin/env python3
"""Build the web pages as single gzipped files (TASK-1640, ADR-215).

Each page in PAGES keeps its stylesheets, scripts and fonts as separate files
in src/OTGW-firmware/data/ for editing. This module inlines them into the page
(<link rel="stylesheet"> -> <style>, <script src> -> <script>, CSS url() ->
data: URI) and gzips the result. build.py ships only the gzipped pages in the
filesystem image; scripts/ota_flash.py --webui pushes the same files to a live
board. progmem_header() turns the firmware update pages into gzipped PROGMEM
arrays (scripts/platformio_webui.py runs it before every PlatformIO build).

Standard library only, so every build and developer script can import it.
"""
import base64
import gzip
import json
import re
import zlib
from pathlib import Path

# LittleFS pages: source name in data/ -> gzipped file name in the image.
PAGES = {"v2.html": "v2.html.gz", "FSexplorer.html": "FSexplorer.html.gz"}

MIME = {".woff2": "font/woff2", ".png": "image/png", ".ico": "image/x-icon", ".svg": "image/svg+xml"}

_STYLESHEET = re.compile(r'<link\b[^>]*\brel="stylesheet"[^>]*>', re.I)
_SCRIPT = re.compile(r'<script\b[^>]*\bsrc="([^"]+)"[^>]*>\s*</script>', re.I)
_HREF = re.compile(r'\bhref="([^"]+)"', re.I)
_CSS_URL = re.compile(r"""url\(\s*(['"]?)([^'")]+)\1\s*\)""")


def _local(ref):
    """A relative reference to a file next to the page (not a URL, anchor or data: URI)."""
    return not re.match(r"^([a-z][a-z0-9+.-]*:|//|/|#|\?)", ref, re.I)


def _read(base, ref, used):
    path = base / ref
    if not path.is_file():
        raise FileNotFoundError(f"{ref} is referenced but missing from {base}")
    used.add(path.relative_to(base).as_posix())
    return path


def _inline_css(base, ref, used):
    css = _read(base, ref, used).read_text(encoding="utf-8")
    css_dir = (base / ref).parent

    def data_uri(m):
        target = m.group(2)
        if not _local(target):
            return m.group(0)
        rel = (css_dir / target).relative_to(base).as_posix()
        path = _read(base, rel, used)
        mime = MIME.get(path.suffix.lower())
        if mime is None:
            raise ValueError(f"no MIME type for {rel} (referenced from {ref})")
        return f"url(data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()})"

    css = _CSS_URL.sub(data_uri, css)
    if re.search(r"</style", css, re.I):
        raise ValueError(f"{ref} contains </style and cannot be inlined")
    return css


def inline_page(base, page):
    """Return (html, used) for one page: html with every local stylesheet and
    script inlined, used the set of inlined file names relative to base."""
    base = Path(base)
    used = set()
    html = _read(base, page, used).read_text(encoding="utf-8")

    def style(m):
        href = _HREF.search(m.group(0))
        if not href or not _local(href.group(1)):
            return m.group(0)
        return "<style>" + _inline_css(base, href.group(1), used) + "</style>"

    def script(m):
        if not _local(m.group(1)):
            return m.group(0)
        js = _read(base, m.group(1), used).read_text(encoding="utf-8")
        if "<!--" in js:
            raise ValueError(f"{m.group(1)} contains <!-- and cannot be inlined safely")
        # "</script" would end the inline element early; "<\/script" is the same string in JS.
        return "<script>" + re.sub(r"</(script)", r"<\\/\1", js, flags=re.I) + "</script>"

    html = _STYLESHEET.sub(style, html)
    html = _SCRIPT.sub(script, html)
    return html, used


def gzip_bytes(data):
    """Reproducible gzip: fixed mtime, maximum compression."""
    return gzip.compress(data, compresslevel=9, mtime=0)


PACK_LIST = "packs.json"


def read_pack_list(i18n_dir):
    """TASK-3566 (ADR-362): i18n/packs.json names every language pack once, as
    {"local": [...], "remote": [...]}. Local packs go into LittleFS (none since ADR-436); remote packs
    are published on GitHub Pages by the release flow and fetched by the browser.
    Returns (local, remote) as lists; a missing, malformed or inconsistent list
    (a pack file not listed, a listed pack without its file, a pack listed twice)
    raises ValueError so the build fails."""
    i18n_dir = Path(i18n_dir)
    path = i18n_dir / PACK_LIST
    if not path.is_file():
        raise ValueError(f"{PACK_LIST} is missing in {i18n_dir}: list every pack as local or remote")
    listing = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(listing, dict) or set(listing) != {"local", "remote"}:
        raise ValueError(f'{PACK_LIST} must be {{"local": [...], "remote": [...]}}')
    local, remote = listing["local"], listing["remote"]
    if not all(isinstance(x, list) and all(isinstance(n, str) for n in x) for x in (local, remote)):
        raise ValueError(f"{PACK_LIST}: local and remote must be lists of language codes")
    listed = local + remote
    if len(set(listed)) != len(listed):
        raise ValueError(f"{PACK_LIST}: a language is listed twice")
    files = {src.stem for src in i18n_dir.glob("*.json") if src.name != PACK_LIST}
    if files != set(listed):
        raise ValueError(f"{PACK_LIST} does not match the pack files: "
                         f"not listed {sorted(files - set(listed))}, no file {sorted(set(listed) - files)}")
    return local, remote


def stage_i18n_packs(i18n_dir, staging_dir):
    """TASK-1689 (ADR-221): gzip each local language pack i18n/<lang>.json into
    staging_dir/i18n/<lang>.json.gz; the firmware serves it with
    Content-Encoding: gzip. TASK-3566 (ADR-362): only the packs listed as local
    in i18n/packs.json are staged; remote packs stay out of LittleFS. A pack that
    is not a JSON object fails the build. Returns {staged name: size}; an absent
    i18n_dir stages nothing."""
    i18n_dir, staged = Path(i18n_dir), {}
    if not i18n_dir.is_dir():
        return staged
    local, remote = read_pack_list(i18n_dir)
    for lang in local + remote:
        raw = (i18n_dir / f"{lang}.json").read_bytes().replace(b"\r\n", b"\n")
        try:
            pack = json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise ValueError(f"{lang}.json: {exc}") from exc
        if not isinstance(pack, dict):
            raise ValueError(f"{lang}.json: a language pack must be a JSON object")
    for lang in sorted(local):
        raw = (i18n_dir / f"{lang}.json").read_bytes().replace(b"\r\n", b"\n")
        name = f"i18n/{lang}.json.gz"
        out = Path(staging_dir) / name
        out.parent.mkdir(parents=True, exist_ok=True)
        data = gzip_bytes(raw)
        out.write_bytes(data)
        staged[name] = len(data)
    return staged


def build_pages(base):
    """Return ({gzipped name: bytes}, used) for every page in PAGES found in base."""
    out, used = {}, set()
    for page, gz_name in PAGES.items():
        if not (Path(base) / page).is_file():
            continue
        html, page_used = inline_page(base, page)
        out[gz_name] = gzip_bytes(html.encode("utf-8"))
        used |= page_used
    return out, used


def write_pages(staging_dir, keep=frozenset({"favicon.ico"})):
    """Replace the pages in staging_dir by their gzipped single-file builds and
    delete the inlined inputs. Returns {gzipped name: size}."""
    staging_dir = Path(staging_dir)
    pages, used = build_pages(staging_dir)
    for name, data in pages.items():
        (staging_dir / name).write_bytes(data)
    for rel in used - keep:
        (staging_dir / rel).unlink()
    for folder in sorted({(staging_dir / rel).parent for rel in used}, reverse=True):
        if folder != staging_dir and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    return {name: len(data) for name, data in pages.items()}


_INLINE_SCRIPT = re.compile(r"(<script(?![^>]*\bsrc=)[^>]*>)(.*?)(</script>)", re.S | re.I)
_INLINE_STYLE = re.compile(r"(<style[^>]*>)(.*?)(</style>)", re.S | re.I)
_HTML_COMMENT = re.compile(r"(<!--.*?-->)", re.S)


def inline_scripts(html):
    """The bodies of the inline <script> tags outside HTML comments, in page order."""
    parts = _HTML_COMMENT.split(html)
    return [m.group(2) for i, part in enumerate(parts) if not i % 2 for m in _INLINE_SCRIPT.finditer(part)]


def minify_inline(html):
    """TASK-2980: minify the inline <script> and <style> bodies of a page that goes into app flash (the update
    pages). Measured on webui/update.html: its 43,571 B of JS gzip to 13,447 B as written and to 10,949 B minified.
    rjsmin/rcssmin are the minifiers build.py already uses for data/ (TASK-1224)."""
    import rcssmin
    import rjsmin

    def code(part):
        part = _INLINE_SCRIPT.sub(lambda m: m.group(1) + rjsmin.jsmin(m.group(2)) + m.group(3), part)
        return _INLINE_STYLE.sub(lambda m: m.group(1) + rcssmin.cssmin(m.group(2)) + m.group(3), part)

    # Only outside HTML comments: a comment in update.html mentions "<script>" in prose, and a match starting there
    # would run the minifier over comment text and the real script after it (caught by test_webui_pages.py).
    parts = _HTML_COMMENT.split(html)
    return "".join(part if i % 2 else code(part) for i, part in enumerate(parts))


def progmem_header(pages, guard):
    """C header with one gzipped PROGMEM array per page: pages maps a C symbol
    to the HTML source path. Each array gets a <symbol>Len constant. Inline scripts
    and styles are minified first (TASK-2980)."""
    lines = [
        "// AUTO-GENERATED by scripts/webui_pages.py (TASK-1640). Do not edit:",
        "// edit the HTML source and rebuild.",
        f"#ifndef {guard}", f"#define {guard}", "", "#include <Arduino.h>", "",
    ]
    for symbol, path in pages.items():
        # LF only: a CRLF checkout (core.autocrlf) must give the same bytes as an LF one.
        html = Path(path).read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
        data = gzip_bytes(minify_inline(html).encode("utf-8"))
        lines.append(f"// {Path(path).as_posix()}: gzipped, {len(data)} bytes")
        lines.append(f"static const uint8_t {symbol}[] PROGMEM = {{")
        for i in range(0, len(data), 24):
            lines.append("  " + ",".join(f"0x{b:02x}" for b in data[i:i + 24]) + ",")
        lines.append("};")
        lines.append(f"static const size_t {symbol}Len = sizeof({symbol});")
        lines.append("")
    lines.append(f"#endif // {guard}")
    return "\n".join(lines) + "\n"


def write_if_changed(path, text):
    """Write text to path only when it differs, so unchanged builds stay incremental."""
    path = Path(path)
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8")
    return True


# Firmware update pages: C symbol -> HTML source, gzipped into updateServerHtml.h.
UPDATE_PAGES = {"UpdateServerIndex": "webui/update.html", "UpdateServerSuccess": "webui/update-success.html"}


def write_update_header(project_dir):
    """Regenerate src/OTGW-firmware/updateServerHtml.h from the update page sources."""
    fw = Path(project_dir) / "src" / "OTGW-firmware"
    text = progmem_header({sym: fw / rel for sym, rel in UPDATE_PAGES.items()}, "UPDATESERVERHTML_H")
    return write_if_changed(fw / "updateServerHtml.h", text)


# TASK-1955 (ADR-247): the two text assets that live in app flash, stored deflated. The readable sources stay in the
# repository: the raw JSON in settingsHelp.h (not compiled any more, only read by this generator and the tests) and the
# replay fixture log tests/fixtures/otgw_simulation.builtin.log.
HELP_SOURCE = "settingsHelp.h"
FIXTURE_SOURCE = Path("tests") / "fixtures" / "otgw_simulation.builtin.log"


def settings_help_json(fw_dir):
    """The JSON document of settingsHelp.h: the body of its R"json(...)json" raw string, LF line ends."""
    text = (Path(fw_dir) / HELP_SOURCE).read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index('R"json(') + len('R"json(')
    return text[start:text.index(')json"', start)].encode("utf-8")


def _byte_array(lines, symbol, data):
    lines.append(f"static const uint8_t {symbol}[] PROGMEM = {{")
    for i in range(0, len(data), 24):
        lines.append("  " + ",".join(f"0x{b:02x}" for b in data[i:i + 24]) + ",")
    lines.append("};")


def asset_headers(project_dir):
    """Return {header name: text} for settingsHelpGz.h (gzip, sent as is with Content-Encoding: gzip) and
    otgwSimulationFixtureZ.h (zlib stream, inflated on the device with the ROM tinfl)."""
    project_dir = Path(project_dir)
    fw = project_dir / "src" / "OTGW-firmware"
    help_json = settings_help_json(fw)
    gz = gzip_bytes(help_json)
    lines = ["// AUTO-GENERATED by scripts/webui_pages.py (TASK-1955, ADR-247). Do not edit:",
             "// edit the JSON in settingsHelp.h and rebuild.", "#ifndef SETTINGSHELPGZ_H", "#define SETTINGSHELPGZ_H",
             "", "#include <Arduino.h>", "", f"// settingsHelp.h: {len(help_json)} bytes of JSON, gzipped to {len(gz)}"]
    _byte_array(lines, "SETTINGS_HELP_GZ", gz)
    lines += ["static const size_t SETTINGS_HELP_GZ_LEN = sizeof(SETTINGS_HELP_GZ);", "", "#endif // SETTINGSHELPGZ_H"]
    out = {"settingsHelpGz.h": "\n".join(lines) + "\n"}

    raw = (project_dir / FIXTURE_SOURCE).read_bytes().replace(b"\r\n", b"\n")
    z = zlib.compress(raw, 9)
    lines = ["// AUTO-GENERATED by scripts/webui_pages.py (TASK-1955, ADR-247). Do not edit:",
             f"// edit {FIXTURE_SOURCE.as_posix()} and rebuild.", "#ifndef OTGWSIMULATIONFIXTUREZ_H",
             "#define OTGWSIMULATIONFIXTUREZ_H", "", "#include <Arduino.h>", "",
             "// The built-in OpenTherm replay fixture (TASK-1294) as a zlib stream; OTGW-Core.ino inflates it once",
             "// with the ROM tinfl while a built-in replay runs.",
             f"// {FIXTURE_SOURCE.as_posix()}: {len(raw)} bytes, deflated to {len(z)}"]
    _byte_array(lines, "OTGW_SIM_FIXTURE_Z", z)
    lines += ["static const size_t OTGW_SIM_FIXTURE_Z_LEN = sizeof(OTGW_SIM_FIXTURE_Z);",
              f"static const size_t OTGW_SIM_FIXTURE_RAW_LEN = {len(raw)};", "", "#endif // OTGWSIMULATIONFIXTUREZ_H"]
    out["otgwSimulationFixtureZ.h"] = "\n".join(lines) + "\n"
    return out


def write_asset_headers(project_dir):
    """Regenerate the two deflated asset headers (TASK-1955); True when one changed."""
    fw = Path(project_dir) / "src" / "OTGW-firmware"
    changed = False
    for name, text in asset_headers(project_dir).items():
        changed |= write_if_changed(fw / name, text)
    return changed
