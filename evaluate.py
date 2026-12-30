#!/usr/bin/env python3
"""
OTGW-firmware Workspace Evaluation Framework

This script performs comprehensive evaluation of the workspace including:
- Code quality metrics
- Build system validation
- Dependency health checks
- Documentation coverage
- Security analysis
- Memory and resource analysis
- Test coverage analysis
- Design-system CSS class drift analysis

Usage:
    python evaluate.py              # Full evaluation
    python evaluate.py --quick      # Quick check (essentials only)
    python evaluate.py --report     # Generate detailed report
    python evaluate.py --fix        # Auto-fix issues where possible
"""

import argparse
import io
import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Any, Set, Optional

# Ensure Unicode output works on Windows consoles (cp1252 etc.)
if sys.stdout.encoding and sys.stdout.encoding.lower().replace('-', '') != 'utf8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
if sys.stderr.encoding and sys.stderr.encoding.lower().replace('-', '') != 'utf8':
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import config

# ===== Module-level pure helpers (testable; used by WorkspaceEvaluator) =====

# Hot-path files per ADR-180: no String class allowed.
# Matched as filename-prefix tuples (e.g. 'SAT' matches SATble.ino, SATcontrol.ino, ...).
HOT_PATH_PREFIXES: Tuple[str, ...] = (
    'SAT', 'MQTTstuff', 'restAPI', 'OTGW-Core', 'OTDirect',
)

# String-class regex: declarations of the form "String name;", "String name = ...",
# "String name(arg)". Reference forms like "String&" and "const String&" are skipped
# because they do not allocate.
_STRING_DECL_RE = re.compile(r'\bString\s+\w+\s*[;=(]')

# Binary-safe compare: strncmp_P / strstr_P on binary buffers causes Exception(2) on
# ESP8266. Reported as INFO so each call site can be hand-verified to operate on
# null-terminated text. See MEMORY.md "Exception (2) foot-gun" note.
_BINARY_COMPARE_RE = re.compile(r'\b(?:strncmp_P|strstr_P)\s*\(')

# Design-system class drift helpers. These are intentionally regex-based: the
# firmware Web UI has no Node/AST toolchain, and ADR-091 only needs to catch
# literal class names emitted by HTML and JavaScript.
_DS_CLASS_TOKEN = r"[A-Za-z_][A-Za-z0-9_-]*"
_DS_CLASS_ATTR_RE = re.compile(r"""class\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_DS_CLASSLIST_API_RE = re.compile(
    r"""classList\s*\.\s*(?:add|remove|toggle|replace|contains)\s*\(([^)]*)\)""",
    re.IGNORECASE,
)
_DS_CLASSNAME_ASSIGN_RE = re.compile(r"""\.\s*className\s*=\s*["']([^"']+)["']""")
_DS_QUOTED_STRING_RE = re.compile(r"""["']([^"']+)["']""")
_DS_CSS_CLASS_RE = re.compile(rf"\.({_DS_CLASS_TOKEN})")
_DS_CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_DS_JS_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_DS_JS_LINE_COMMENT_RE = re.compile(r"//[^\n]*")

# Classes below are intentionally referenced without a CSS selector. Keep this
# grouped by reason so future additions are reviewable instead of becoming a
# silent dumping ground.
DESIGN_SYSTEM_CLASS_ALLOWLIST_BY_REASON: Dict[str, Tuple[str, ...]] = {
    "behavior/state hooks": (
        "FSexplorer",
        "adminSettings",
        "basicSettings",
        "btnSaveSettings",
        "home",
        "ot-command-capable",
        "otdirect-only",
        "page-nav-shell",
        "pic-only",
        "tabButton",
        "tabDeviceInfo",
        "tabPICflash",
        "tabSAT",
        "tabWebhook",
    ),
    "browser/native utility classes with deliberate no-op styling": (
        "button",
    ),
}

DESIGN_SYSTEM_CLASS_ALLOWLIST: Set[str] = {
    cls
    for classes in DESIGN_SYSTEM_CLASS_ALLOWLIST_BY_REASON.values()
    for cls in classes
}


def strip_css_comments(text: str) -> str:
    """Strip CSS block comments before selector scanning."""
    return _DS_CSS_COMMENT_RE.sub("", text)


def strip_js_comments(text: str) -> str:
    """Strip JavaScript block and line comments before class extraction."""
    no_block = _DS_JS_BLOCK_COMMENT_RE.sub("", text)
    return _DS_JS_LINE_COMMENT_RE.sub("", no_block)


def _looks_like_template_placeholder(token: str) -> bool:
    """Return True for dynamic template fragments that are not literal classes."""
    return token.startswith("$") or token.startswith("{") or token.endswith("}") or "{" in token


def extract_classes_from_html(content: str) -> List[Tuple[str, int]]:
    """Return (class_name, line_number) tuples from literal HTML class attributes."""
    hits: List[Tuple[str, int]] = []
    for i, line in enumerate(content.split("\n"), 1):
        for m in _DS_CLASS_ATTR_RE.finditer(line):
            for cls in m.group(1).split():
                if cls:
                    hits.append((cls, i))
    return hits


def extract_classes_from_js(content: str) -> List[Tuple[str, int]]:
    """Return (class_name, line_number) tuples from literal JavaScript class refs."""
    cleaned = strip_js_comments(content)
    hits: List[Tuple[str, int]] = []
    for i, line in enumerate(cleaned.split("\n"), 1):
        # class="..." inside strings and template literals.
        for m in _DS_CLASS_ATTR_RE.finditer(line):
            for cls in m.group(1).split():
                if cls and not _looks_like_template_placeholder(cls):
                    hits.append((cls, i))
        # classList.{add,remove,toggle,replace,contains}('x' [, ...])
        for m in _DS_CLASSLIST_API_RE.finditer(line):
            for arg in _DS_QUOTED_STRING_RE.findall(m.group(1)):
                for cls in arg.split():
                    if cls and not _looks_like_template_placeholder(cls):
                        hits.append((cls, i))
        # el.className = 'x y' literal assignments only.
        for m in _DS_CLASSNAME_ASSIGN_RE.finditer(line):
            for cls in m.group(1).split():
                if cls and not _looks_like_template_placeholder(cls):
                    hits.append((cls, i))
    return hits


def extract_class_definitions_from_css(content: str) -> Set[str]:
    """Return class names defined as CSS selectors, including compound selectors."""
    cleaned = strip_css_comments(content)
    return set(_DS_CSS_CLASS_RE.findall(cleaned))


def compute_drift(
    used: Dict[str, List[str]],
    defined: Set[str],
    allowlist: Optional[Set[str]] = None,
) -> Tuple[Dict[str, List[str]], Set[str], Dict[str, List[str]]]:
    """Return (missing, dead, allowlisted_missing) for design-system classes."""
    allowed = allowlist or set()
    used_set = set(used.keys())
    raw_missing = {cls: locs for cls, locs in used.items() if cls not in defined}
    allowlisted_missing = {cls: locs for cls, locs in raw_missing.items() if cls in allowed}
    missing = {cls: locs for cls, locs in raw_missing.items() if cls not in allowed}
    dead = defined - used_set
    return missing, dead, allowlisted_missing


def scan_design_system_workspace(data_dir: Path) -> Tuple[Dict[str, List[str]], Set[str], Dict[str, int]]:
    """Scan data/*.html, data/*.js, and data/*.css for class usage/definitions."""
    used: Dict[str, List[str]] = defaultdict(list)
    used_counts: Dict[str, int] = defaultdict(int)
    defined: Set[str] = set()

    for f in sorted(data_dir.glob("*.html")):
        text = f.read_text(encoding="utf-8", errors="replace")
        for cls, line in extract_classes_from_html(text):
            used[cls].append(f"{f.name}:{line}")
            used_counts[cls] += 1

    for f in sorted(data_dir.glob("*.js")):
        text = f.read_text(encoding="utf-8", errors="replace")
        for cls, line in extract_classes_from_js(text):
            used[cls].append(f"{f.name}:{line}")
            used_counts[cls] += 1

    for f in sorted(data_dir.glob("*.css")):
        text = f.read_text(encoding="utf-8", errors="replace")
        defined |= extract_class_definitions_from_css(text)

    return used, defined, used_counts


def is_hot_path_file(filename: str) -> bool:
    """Return True when the file is a known ADR-180 hot-path source file."""
    return any(filename.startswith(p) for p in HOT_PATH_PREFIXES)


def collect_firmware_source_files(
    src_dir: Path,
    *,
    include_ino: bool = True,
    include_cpp: bool = True,
    include_h: bool = True,
) -> List[Path]:
    """Collect firmware source files for static-analysis gates.

    Excludes auto-generated PlatformIO Arduino preprocessor output
    (``*.ino.cpp``), which is a single concatenation of every ``.ino`` and
    would otherwise inflate hit counts and make them depend on local build
    state. See TASK-482 / ADR notes.
    """
    files: List[Path] = []
    if include_ino:
        files.extend(src_dir.glob("*.ino"))
    if include_cpp:
        files.extend(f for f in src_dir.glob("*.cpp") if not f.name.endswith(".ino.cpp"))
    if include_h:
        files.extend(src_dir.glob("*.h"))
    return files


def _strip_line_comments(line: str) -> str:
    """Return the portion of the line before a // line-comment (if any)."""
    return line.split('//', 1)[0]


def _progmem_call_violates(line: str, open_paren_idx: int, arg_index) -> bool:
    """Decide whether a call (snprintf/strcmp/strcasecmp/DebugTln/DebugTf) on `line`
    has an unwrapped string literal as a DIRECT argument.

    `line[open_paren_idx]` is the '(' that opens the call's argument list. We walk
    forward, tracking paren depth. Only literals that appear at depth 1 (the call's
    own arg list, not a nested sub-call) and are not immediately preceded by `F(`
    or `PSTR(` count.

    `arg_index`:
      - None: any unwrapped literal at depth 1 is a violation. Used for DebugTln,
        DebugTf, strcmp, strcasecmp.
      - int N: only the Nth positional arg (0-based, separated by depth-1 commas)
        being an unwrapped literal counts. Used for snprintf where the format
        string is positional arg 1 (after the buffer at index 0).

    Limitation: scans a single line. Multi-line calls would need a multi-line
    join; for the firmware codebase, format strings and compare literals are
    on the same line as the call, so this is sufficient (matches the prior
    regex-only scan's reach).
    """
    if open_paren_idx < 0 or open_paren_idx >= len(line) or line[open_paren_idx] != '(':
        return False
    depth = 0
    pos = open_paren_idx
    current_arg = 0  # index of the positional arg we're currently inside (depth 1)
    n = len(line)
    while pos < n:
        ch = line[pos]
        if ch == '(':
            depth += 1
            pos += 1
            continue
        if ch == ')':
            depth -= 1
            if depth == 0:
                return False  # end of the call's argument list
            pos += 1
            continue
        if ch == ',' and depth == 1:
            current_arg += 1
            pos += 1
            continue
        if ch == '"' and depth == 1:
            # Found a string literal at depth 1. Is it wrapped in F(...) or PSTR(...)?
            # The wrapper would manifest as the immediately-preceding token being
            # `F(` or `PSTR(`, i.e. depth would have just incremented from 1 to 2
            # via that wrapper's '('. Since we're at depth 1 here, the literal is
            # NOT inside such a wrapper.
            if arg_index is None or current_arg == arg_index:
                # Skip the literal contents to keep parser sane (handles \" escapes).
                pos += 1
                while pos < n and line[pos] != '"':
                    if line[pos] == '\\' and pos + 1 < n:
                        pos += 2
                        continue
                    pos += 1
                return True
            # literal at depth 1 but not the arg index we care about -> ignore,
            # skip past it.
            pos += 1
            while pos < n and line[pos] != '"':
                if line[pos] == '\\' and pos + 1 < n:
                    pos += 2
                    continue
                pos += 1
            pos += 1
            continue
        if ch == '"':
            # Literal inside a sub-call (depth > 1) — not this call's concern.
            pos += 1
            while pos < n and line[pos] != '"':
                if line[pos] == '\\' and pos + 1 < n:
                    pos += 2
                    continue
                pos += 1
            pos += 1
            continue
        if ch == "'":
            # Char literal — skip past closing quote.
            pos += 1
            while pos < n and line[pos] != "'":
                if line[pos] == '\\' and pos + 1 < n:
                    pos += 2
                    continue
                pos += 1
            pos += 1
            continue
        pos += 1
    # Reached end of line without closing paren — be conservative, no violation.
    return False


def scan_string_usages_detailed(content: str, filename: str) -> List[str]:
    """Return "filename:lineno" entries for String-class declarations in content."""
    hits: List[str] = []
    for i, line in enumerate(content.split('\n'), 1):
        before_comment = _strip_line_comments(line)
        stripped = before_comment.lstrip()
        if stripped.startswith('/*') or stripped.startswith('*'):
            continue
        if _STRING_DECL_RE.search(before_comment):
            hits.append(f"{filename}:{i}")
    return hits


def scan_binary_compare_calls(content: str, filename: str) -> List[str]:
    """Return "filename:lineno" entries for strncmp_P / strstr_P call sites."""
    hits: List[str] = []
    for i, line in enumerate(content.split('\n'), 1):
        before_comment = _strip_line_comments(line)
        stripped = before_comment.lstrip()
        if stripped.startswith('/*') or stripped.startswith('*') or stripped.startswith('#define'):
            continue
        if _BINARY_COMPARE_RE.search(before_comment):
            hits.append(f"{filename}:{i}")
    return hits


# ADR-080 gate helpers. An Accepted ADR either references an automated gate
# (evaluate.py / tests/) or carries a classification label marking it as non-
# pattern-level. Otherwise it is a binding rule without enforcement -- the
# exact drift mode ADR-080 was written to prevent.
_ADR_CLASSIFICATION_LABELS: Tuple[str, ...] = (
    'guideline-level', 'structural', 'historical', 'policy', 'meta-level',
    'meta-rule', 'system-level',
)
_ADR_GATE_MARKERS: Tuple[str, ...] = (
    'evaluate.py', 'tests/test_', 'check_progmem', 'check_binary_safe',
    'check_coding_standards', 'check_no_arduinojson', 'check_adr_gates',
    'check_backlog_hygiene', 'check_stack_safety',
)


def adr_has_gate_or_label(text: str) -> bool:
    """True when the ADR text references a gate or carries a classification label."""
    lowered = text.lower()
    if any(label in lowered for label in _ADR_CLASSIFICATION_LABELS):
        return True
    if any(marker in text for marker in _ADR_GATE_MARKERS):
        return True
    return False


def adr_is_accepted(text: str) -> bool:
    """True when the ADR's Status section contains 'Accepted' (case-insensitive)."""
    # Only look at the first ~40 lines; Status sits near the top.
    head = '\n'.join(text.splitlines()[:40])
    return 'accepted' in head.lower()


# Backlog hygiene helpers (enforces the AC Deviation Protocol at task level).
_TASK_DEVIATION_MARKERS: Tuple[str, ...] = (
    'deviation', 'deferred', 'defer ', 'follow-up', 'followup',
    'hardware test', 'manual test', "won't fix", 'wont-fix', 'wont fix',
    'out of scope', 'out-of-scope', 'scope-out',
    'superseded', 'retrofit', 'retrofitted',
)


def task_has_deviation_note(text: str) -> bool:
    """True when the task notes/final-summary reference a recognized deviation marker."""
    # Only scan sections that live after the AC block (Implementation Notes / Final Summary).
    # Using the whole body is fine for our purposes; a marker in the description
    # usually implies the author was aware of the shape of the deviation too.
    lowered = text.lower()
    return any(marker in lowered for marker in _TASK_DEVIATION_MARKERS)


_TASK_AC_UNCHECKED_RE = re.compile(r'^\s*-\s*\[\s\]\s+#?\d+', re.MULTILINE)
_TASK_STATUS_RE = re.compile(r'^status:\s*(\S+)', re.MULTILINE)


def task_status(text: str) -> str:
    m = _TASK_STATUS_RE.search(text)
    return m.group(1).strip().strip("'\"") if m else ''


def task_unchecked_ac_count(text: str) -> int:
    """Count unchecked ACs (- [ ] #N ...) in task body."""
    return len(_TASK_AC_UNCHECKED_RE.findall(text))


# OTGWstream / OTDirect 25238 bridge regression helpers.
# These are intentionally text-based: the failure mode here is wiring drift,
# not semantic behavior that a compiler can see.
def otdirect_25238_bridge_regressions(
    handle_debug_text: str,
    firmware_text: str,
    otdirect_text: str,
) -> Dict[str, bool]:
    """Return the key ownership/fanout checks for the ESP32 25238 bridge.

    The result stays small and explicit so unit tests can pin the intended split:
    - `handleOTGWstream()` remains serviced from core/network code.
    - `handleOTDirectBridgeStream()` owns the no-PIC inbound TCP bridge.
    - `bridgeFrameToParser()` / `synthesizeResponse()` still fan out to TCP.
    - short PIC-style rejection statuses also fan out before `processOT()`.
    - synthesized PR= responses also fan out before `processOT()`.
    """
    direct_short_status_re = re.compile(r'processOT\("(?:NG|BV|OR|SE|NS|NF)",\s*2\)')
    direct_pr_response_re = re.compile(r'processOT\s*\(\s*prBuf\s*,\s*strlen\s*\(\s*prBuf\s*\)\s*\)')

    return {
        "service_loop": (
            "handleOTGWstream();" in firmware_text
            and "OTGWstream.loop();" in handle_debug_text
        ),
        "inbound_bridge": (
            "void handleOTDirectBridgeStream()" in otdirect_text
            and "OTGWstream.available()" in otdirect_text
            and "OTGWstream.read()" in otdirect_text
            and "sendPICSerial(" in otdirect_text
        ),
        "outbound_fanout": (
            "otDirectBridgeWriteLine(buf, 9);" in otdirect_text
            and "otDirectBridgeWriteLine(buf, respLen);" in otdirect_text
            and "OTGWstream.write(" in otdirect_text
        ),
        "short_error_fanout": (
            "static void otDirectBridgeProcessStatus(const char* status)" in otdirect_text
            and "otDirectBridgeWriteLine(status, 2);" in otdirect_text
            and "processOT(status, 2);" in otdirect_text
            and not direct_short_status_re.search(otdirect_text)
        ),
        "pr_response_fanout": (
            "static void otDirectBridgeProcessPRResponse(const char* prLine)" in otdirect_text
            and "otDirectBridgeWriteLine(prLine, prLen);" in otdirect_text
            and "processOT(prLine, prLen);" in otdirect_text
            and not direct_pr_response_re.search(otdirect_text)
        ),
        "ownership_split": (
            "handleOTDirectBridgeStream();" in firmware_text
            and "void handleOTDirectBridgeStream()" in otdirect_text
            and "handlePICSerial()" not in otdirect_text
        ),
    }


# === ESP abstraction boundary (TASK-739) =================================
#
# The 2.0.0 branch carries an explicit ESP8266/ESP32 abstraction layer. As of
# TASK-746 (ADR-119) its core lives in the src/libraries/Platform/ library
# (platform.h + platform_esp*.h + boards.h); the OTGW-ModUpdateServer trio
# remains in the application tier under src/OTGW-firmware/.
# Application code MUST NOT branch on raw ESP8266 / ESP32 / ARDUINO_ARCH_ESP*
# / BOARD_NODOSHOP_ESP* preprocessor symbols — that work belongs in the
# abstraction headers, called from application code via platformXxx() shims
# or gated by HAS_* capability flags from boards.h.
#
# Baseline ratchet: ESP_ABSTRACTION_BASELINE is the maximum tolerated count
# of violating sites. The gate FAILs above the baseline (regression) and
# WARNs while any violation remains. Each remediation tier task
# (TASK-740..746) must lower the baseline as part of its DoD.

ESP_ABSTRACTION_ALLOWED_FILES: Tuple[str, ...] = (
    "src/libraries/Platform/src/platform.h",
    "src/libraries/Platform/src/platform_esp32.h",
    "src/libraries/Platform/src/boards.h",
    "src/OTGW-firmware/OTGW-ModUpdateServer.h",
    "src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h",
)

# Independent, self-contained vendored libraries that manage their own platform
# support and are NOT OTGW application code. The ESP-abstraction boundary rule
# governs application code; these libraries are excluded from the scan because
# they are maintained as standalone upstreams (own repo, own portability layer).
ESP_ABSTRACTION_EXCLUDED_LIB_DIRS: Tuple[str, ...] = (
    "src/libraries/SimpleTelnet",
    # OTGWSerial is an independent vendored library (PIC serial driver) that
    # manages its own platform support. Maintainer directive (2026-05-30): it is
    # NOT part of the firmware platform abstraction — treat it like any third-
    # party upstream, so its internal #if defined(ESP8266/ESP32) are excluded.
    "src/libraries/OTGWSerial",
    # espMqttClient 1.7.2, vendored with one patched function (ADR-186, TASK-1213).
    # Third-party upstream with its own platform support, so its #if defined(ESP*) stay.
    "src/libraries/espMqttClient",
)

# Baseline as of 2026-05-28 / commit 9be88a0d. See
# docs/audits/2026-05-28-esp-abstraction-leak-audit.md.
# TASK-758: OLED button ISR/FreeRTOS moved behind a portable polled path,
# removing 5 raw ESP32 sites from OLED.ino (78 -> 73).
# TASK-741 (Tier 1): SATweather.ino (12), SATble.ino (1), restAPI.ino (1),
# handleDebug.ino (1) moved behind HAS_WEATHER_FORECAST / HAS_SAT_BLE flags
# and platform heap shims (73 -> 58).
# TASK-742 (Tier 2): SAT-BLE struct fields made unconditional + no-op ESP8266
# stubs; all BLE/weather raw defined(ESP32) call sites in SATtypes.h,
# settingStuff.ino, OTGW-firmware.{h,ino}, SATcontrol.ino, handleDebug.ino,
# networkStuff.ino, restAPI.ino, MQTTstuff.ino removed or moved behind
# HAS_SAT_BLE / HAS_WEATHER_FORECAST (58 -> 35).
# 2026-05-30: OTGWSerial added to the excluded vendored-lib list (maintainer
# directive — it is an independent library, not firmware abstraction), removing
# its 2 internal conditionals from the scan (35 -> 33).
# TASK-743 (Tier 3): per-platform tuning constants moved into boards.h (3a:
# SAT buffer sizes + SAT_RING_IDX_T typedef + MQTT heap/cooldown constants, 11
# sites) and shims added for the divergent runtime APIs (3b: platformWiFiIsEncrypted,
# platformGetResetReasonChar, platformNtpHostnameFix — restAPI/OTDirect/networkStuff
# callers de-ifdef'd, 4 sites). 33 -> 19. ADR-115 documents the boards.h home.
# TASK-854: boardName() collapsed onto boards.h BOARD_NAME and the ledc LED
# driver re-gated on HAS_LEDC_LED (boards.h flag) - 4 -> 1.
# TASK-865.2 (ADR-128, drop-esp8266 source-side): the ESP8266 port was removed
# (platform_esp8266.h + OTGW-ModUpdateServer-impl.h deleted, ESP8266 branches in
# platform.h/boards.h/OTGW-ModUpdateServer.h collapsed to ESP32-only, the last
# raw #ifdef ESP8266 site in helperStuff.ino dropped) - 1 -> 0.
ESP_ABSTRACTION_BASELINE: int = 0

_ESP_PLATFORM_PP_RE = re.compile(
    r'^\s*#\s*(?:if|ifdef|ifndef|elif)\b.*\b'
    r'(?:ESP8266|ESP32|ARDUINO_ARCH_ESP8266|ARDUINO_ARCH_ESP32'
    r'|BOARD_NODOSHOP_ESP[A-Za-z0-9_]*)\b'
)


def scan_esp_abstraction_violations(project_dir: Path) -> List[str]:
    """Return a sorted list of "<relpath>:<line>: <text>" entries for every
    preprocessor directive outside the abstraction allowlist that branches on
    a raw ESP platform symbol. Walks src/OTGW-firmware/ (*.ino, *.cpp, *.h
    excluding the auto-generated *.ino.cpp) and src/libraries/ (*.cpp, *.h)."""
    allowed = {(project_dir / p).resolve() for p in ESP_ABSTRACTION_ALLOWED_FILES}
    firmware = project_dir / "src" / "OTGW-firmware"
    libraries = project_dir / "src" / "libraries"

    files: List[Path] = []
    files.extend(firmware.glob("*.ino"))
    files.extend(f for f in firmware.glob("*.cpp") if not f.name.endswith(".ino.cpp"))
    files.extend(firmware.glob("*.h"))
    if libraries.exists():
        files.extend(libraries.rglob("*.cpp"))
        files.extend(libraries.rglob("*.h"))

    excluded_dirs = [(project_dir / d).resolve() for d in ESP_ABSTRACTION_EXCLUDED_LIB_DIRS]

    violations: List[str] = []
    for f in sorted(files):
        if f.resolve() in allowed:
            continue
        # Skip independent vendored libraries (own portability layer, not app code).
        if any(ex in f.resolve().parents for ex in excluded_dirs):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if _ESP_PLATFORM_PP_RE.match(line):
                rel = f.relative_to(project_dir).as_posix()
                violations.append(f"{rel}:{i}: {line.strip()[:80]}")
    return violations


# ===== STATUS BURST COOLDOWN BOUND (ADR-088, TASK-353/368/1171) =====
#
# STATUS_BURST_COOLDOWN_MS is defined once per board. TASK-743 moved the values
# out of MQTTstuff.ino into boards.h, and c880a0203 moved boards.h into the
# Platform library, so this is the one file the gate reads.
STATUS_BURST_COOLDOWN_SOURCE = "src/libraries/Platform/src/boards.h"
STATUS_BURST_COOLDOWN_LIMIT_MS = 3000

_STATUS_BURST_COOLDOWN_RE = re.compile(r"\bSTATUS_BURST_COOLDOWN_MS\s+(\d+)")


def status_burst_cooldown_findings(text: str) -> List[Tuple[int, int, bool]]:
    """Return ``(line, value, allowed)`` for every STATUS_BURST_COOLDOWN_MS
    declaration in ``text``, one per board.

    A value below STATUS_BURST_COOLDOWN_LIMIT_MS is allowed. A larger value is
    allowed only with a ``verified tuning`` marker on one of the five lines
    before it. Lines that are pure comments are skipped, so prose that names
    the constant does not count as a declaration.
    """
    lines = text.split("\n")
    findings: List[Tuple[int, int, bool]] = []
    for idx, line in enumerate(lines):
        if line.lstrip().startswith("//"):
            continue
        m = _STATUS_BURST_COOLDOWN_RE.search(line)
        if not m:
            continue
        value = int(m.group(1))
        allowed = value < STATUS_BURST_COOLDOWN_LIMIT_MS or (
            "verified tuning" in "\n".join(lines[max(0, idx - 5):idx])
        )
        findings.append((idx + 1, value, allowed))
    return findings


# ===== MQTT PACER WIRING (ADR-265, TASK-2949.6; guideline-level per ADR-080) =====
# Until the target after cut 4 only the narrow rule holds: each converted producer calls mqttPaceAllows(), and
# the three MQTT_PACE_* constants are defined once. The single owner rule (no queueSize()/mqttOutboxDepth() threshold
# outside the pacer, but the named hard-AND sites) is check_mqtt_pace_single_owner() below (TASK-2949.10).
MQTT_PACE_SOURCES = ("src/OTGW-firmware/SATmqttPublish.cpp", "src/OTGW-firmware/SATmqttPublish.h",
                     "src/OTGW-firmware/MQTTstuff.ino")
MQTT_PACE_CONSTANTS = ("MQTT_PACE_MAX_OUTBOX", "MQTT_PACE_MIN_BLOCK", "MQTT_PACE_MAX_WAIT_MS")
# (producer function in MQTTstuff.ino, the helper it must call): cut 2 the discovery drip, cut 3 the connect stages,
# cut 4 the stale override sweep and the hourly stats
MQTT_PACE_PRODUCERS = (("loopMQTTDiscovery", "dripPaceWait"), ("connStageTick", "connStagePaceReady"),
                       ("staleOverrideClearTick", "paceGateStep"), ("loopMQTTStatsPacer", "paceGateStep"))

# ===== MQTT PACE SINGLE OWNER (ADR-265 step 5, TASK-2949.10; guideline-level per ADR-080) =====
# After the migration only mqttPaceAllows() decides on the depth of the MQTT outbox. A comparison of
# MQTTclient.queueSize() or mqttOutboxDepth() against a number or a constant anywhere else FAILs, except the sites below.
# Every listed site is an old condition that the ADR-265 reviews of cuts 1 to 4 kept on purpose as a "hard AND" next to
# the pacer ("the pacer never lets more through than before"). Each entry names where it is, why it is allowed and the
# condition that removes it. A listed site that no longer compares the outbox also FAILs, so the list shrinks with the
# migration. Direct comparisons only: a value first copied to a local variable is not seen (heapBurstTick() does that
# for a diagnostic "non-empty" mark, not for pacing).
# Other limits: a client other than MQTTclient, or a local copy of the client, is not seen; a "//" inside a string literal
# drops the rest of that line from the scan; /* */ comments are not stripped, so a comparison written inside one is a
# false FAIL (the safe direction).
MQTT_PACE_OWNER = ("src/OTGW-firmware/MQTTstuff.ino", "mqttPaceAllows")
MQTT_PACE_RAW_OUTBOX_SITES = (
    # (file, function, why it is allowed, the condition that removes it)
    ("src/OTGW-firmware/MQTTstuff.ino", "staleOverrideClearTick",
     "ADR-265 cut 4 contract, TASK-2949.9: the old CONN_STAGE_MAX_OUTBOX condition stays a hard AND",
     "bulk producers are paced only by mqttPaceAllows() (ADR-265 target, TASK-2949.x)"),
    ("src/OTGW-firmware/MQTTstuff.ino", "mqttConnectPaceHold",
     "ADR-265 cut 3 contract, TASK-2949.8: the connect window hold keeps its CONN_STAGE_MAX_OUTBOX test",
     "the connect window asks only mqttPaceAllows() (ADR-265 target, TASK-2949.x)"),
    ("src/OTGW-firmware/SATmqttPublish.cpp", "satOutboxFull",
     "ADR-265 cut 1 contract, TASK-2949.6: SAT_MQTT_OUTBOX_LIMIT is the old gate next to the pacer",
     "SAT_MQTT_OUTBOX_LIMIT is removed (ADR-265 target, TASK-2949.x)"),
)
MQTT_PACE_DEPTH_CALL = r"(?:MQTTclient\s*\.\s*queueSize|mqttOutboxDepth)\s*\(\s*\)"
MQTT_PACE_COMPARE_RE = re.compile(
    r"(?:" + MQTT_PACE_DEPTH_CALL + r"\s*(?:>=|<=|==|!=|>|<)\s*[\w(]"
    r"|[\w)]\s*(?:>=|<=|==|!=|>|<)\s*(?:\(\s*\w+\s*\)\s*)?" + MQTT_PACE_DEPTH_CALL + r")")
# The brace may sit on the header line or on the next one ("void f()\n{"): a function whose brace is on its own line must
# not hand its comparisons to the function above it.
MQTT_PACE_FUNC_RE = re.compile(r"^[A-Za-z_][^\n;]*?\b(\w+)\s*\([^;{}]*\)\s*(?:const\s*)?\{", re.M)


def mqtt_pace_single_owner_findings(sources: Dict[str, str]) -> List[str]:
    """Problems with the ADR-265 single owner rule over {repo-relative path: text}, empty when it holds."""
    problems: List[str] = []
    allowed = {(f, fn): False for f, fn, _why, _until in MQTT_PACE_RAW_OUTBOX_SITES}
    owner_seen = False
    for rel, text in sorted(sources.items()):
        code = re.sub(r"//[^\n]*", "", text)           # keep offsets of lines: only the comment text goes
        headers = [(m.start(), m.group(1)) for m in MQTT_PACE_FUNC_RE.finditer(code)]
        for m in MQTT_PACE_COMPARE_RE.finditer(code):
            func = "?"
            for pos, name in headers:
                if pos <= m.start():
                    func = name
            line = code.count("\n", 0, m.start()) + 1
            if (rel, func) == MQTT_PACE_OWNER:
                owner_seen = True
            elif (rel, func) in allowed:
                allowed[(rel, func)] = True
            else:
                problems.append(f"{rel}:{line} {func}() compares the MQTT outbox depth against a limit: ask mqttPaceAllows(), "
                                "or list the site in MQTT_PACE_RAW_OUTBOX_SITES with its removal condition")
    if not owner_seen:
        problems.append(f"{MQTT_PACE_OWNER[1]}() in {MQTT_PACE_OWNER[0]} no longer compares the outbox depth: the single owner is gone")
    for (rel, func), seen in allowed.items():
        if not seen:
            problems.append(f"{func}() in {rel} is listed in MQTT_PACE_RAW_OUTBOX_SITES but no longer compares the outbox: "
                            "remove it from the list")
    return problems

# ===== SAT REFERENCE SNAPSHOT (TASK-3040) =====
# The SAT ground-truth rule names Alex Wijn's SAT at a release commit and says the local copy
# other-projects/SAT-develop/ sits at the commit in its UPSTREAM_COMMIT. A fresh checkout gets that copy through the
# other-projects submodule (git submodule update --init other-projects); this check reports a copy that is missing or
# at another commit than the rule names, so nobody cites file:line from the wrong source.
SAT_REFERENCE_UPSTREAM = "other-projects/SAT-develop/UPSTREAM_COMMIT"
SAT_REFERENCE_RULE = ".claude/rules/sat-ground-truth.md"


def sat_reference_findings(upstream_text: Optional[str], rule_text: str, quick: bool = False) -> Tuple[str, str]:
    """(status, message) for the local SAT reference copy: PASS, WARN (copy absent), FAIL (wrong commit).

    --quick is the push gate: a worktree whose submodule is merely stale must not block a push that has nothing to do
    with SAT, so there a wrong commit is a WARN too (maintainer's coordinator, architect read of TASK-3040). The full
    run FAILs it. A rule that names no commit is a repository defect and FAILs in both."""
    named = re.search(r"release\s+\d+\.\d+\.\d+\s*=\s*([0-9a-f]{7,40})", rule_text)
    if not named:
        return "FAIL", f"{SAT_REFERENCE_RULE} names no 'release X.Y.Z = <commit>' for the SAT reference copy"
    if upstream_text is None:
        return "WARN", ("other-projects/SAT-develop is not checked out; run: git submodule update --init other-projects "
                        f"(the rule names {named.group(1)})")
    have = re.match(r"\s*([0-9a-f]{40})\b", upstream_text)
    if not have:
        return "FAIL", f"{SAT_REFERENCE_UPSTREAM} does not start with a 40-character commit"
    if not have.group(1).startswith(named.group(1)):
        return ("WARN" if quick else "FAIL"), (
            f"other-projects/SAT-develop is at {have.group(1)[:7]} but {SAT_REFERENCE_RULE} names {named.group(1)}; "
            "update the submodule (git submodule update --init other-projects) or the rule")
    return "PASS", f"other-projects/SAT-develop is at {have.group(1)[:7]}, as the SAT ground-truth rule names"


def mqtt_pacer_findings(publish_cpp: str, publish_h: str, ino: str) -> List[str]:
    """Problems with the ADR-265 wiring, empty when it holds (cut 1: the SAT shadow gate)."""
    problems: List[str] = []
    m = re.search(r"static inline bool satOutboxFull\(\)\s*\{", publish_cpp)
    if not m:
        problems.append("satOutboxFull() not found in SATmqttPublish.cpp")
    else:
        depth, k = 0, m.end() - 1
        while k < len(publish_cpp):
            depth += publish_cpp[k] == "{"
            depth -= publish_cpp[k] == "}"
            k += 1
            if depth == 0:
                break
        if "mqttPaceAllows(" not in publish_cpp[m.end():k]:
            problems.append("satOutboxFull() does not call mqttPaceAllows()")
    if not re.search(r"^bool mqttPaceAllows\(\)\s*\{", ino, re.M):
        problems.append("mqttPaceAllows() is not defined in MQTTstuff.ino")
    everything = "\n".join((publish_cpp, publish_h, ino))
    for name in MQTT_PACE_CONSTANTS:
        n = len(re.findall(r"\bconstexpr\s+\w+\s+" + name + r"\s*=", everything))
        if n != 1:
            problems.append(f"{name} is defined {n} times (expected once)")
    # cuts 2 to 4 (TASK-2949.7 to .9): each converted producer asks the pacer through its own helper, which asks mqttPaceAllows()
    for producer, helper in MQTT_PACE_PRODUCERS:
        fm = re.search(r"^(?:static )?(?:void|bool) " + re.escape(producer) + r"\([^)]*\)\s*\{", ino, re.M)
        if not fm:
            problems.append(f"{producer}() not found in MQTTstuff.ino")
            continue
        depth, k = 0, fm.end() - 1
        while k < len(ino):
            depth += ino[k] == "{"
            depth -= ino[k] == "}"
            k += 1
            if depth == 0:
                break
        if helper + "(" not in ino[fm.end():k]:
            problems.append(f"{producer}() does not call {helper}()")
    for helper in sorted({h for _, h in MQTT_PACE_PRODUCERS}):
        hm = re.search(r"^static (?:void|bool) " + re.escape(helper) + r"\([^)]*\)\s*\{", ino, re.M)
        if not hm:
            problems.append(f"{helper}() is not defined in MQTTstuff.ino")
            continue
        depth, k = 0, hm.end() - 1
        while k < len(ino):
            depth += ino[k] == "{"
            depth -= ino[k] == "}"
            k += 1
            if depth == 0:
                break
        helper_body = ino[hm.end():k]
        if "mqttPaceAllows(" not in helper_body and "paceGateStep(" not in helper_body:
            problems.append(f"{helper}() does not ask the pacer")
    return problems


# ===== PIC-TASK FIRMWARE CALLBACK SEAM (ADR-130, TASK-1175) =====
#
# OTGWSerial calls the function registered with registerFirmwareCallback()
# from inside OTGWSerial::read(), which runs on the PIC UART task
# (picSerialDrainOnce). Task context may only raise flags; OTGWState writes,
# telnet, MQTT/WS publishes and the command queue belong to loop(). The upgrade
# callbacks (registerProgressCallback/registerFinishedCallback) are out of scope:
# the upgrade state machine drives them loop-side while the task is parked.
_FW_CALLBACK_REG_RE = re.compile(r'registerFirmwareCallback\s*\(\s*(\w+)\s*\)')
_PIC_TASK_FORBIDDEN_RE = re.compile(
    r'\bstate\s*\.|\bsendMQTT\w*|\b\w*Debug\w*\s*\(|\bString\b|ToString\s*\('
    r'|\bfeedWatchDog\b|WebSocket|\breportOTGWEvent\w*|\bcmdqueue\b|\bCmdQueue\w*')


def _strip_c_comments(text: str) -> str:
    text = re.sub(r'/\*.*?\*/', ' ', text, flags=re.S)
    return re.sub(r'//[^\n]*', '', text)


def _c_function_body(text: str, name: str) -> Optional[str]:
    """Body (braces included) of the first definition of ``name`` in ``text``."""
    m = re.search(r'(?:static\s+)?\w[\w:*&<> ]*\b' + re.escape(name) + r'\s*\([^;{]*\)\s*\{', text)
    if not m:
        return None
    i = text.index('{', m.start())
    depth = 0
    for j in range(i, len(text)):
        if text[j] == '{':
            depth += 1
        elif text[j] == '}':
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
    return text[i:]


def pic_task_callback_violations(sources: Dict[str, str]) -> Dict[str, object]:
    """Check every registerFirmwareCallback(<fn>) target against the ADR-130 seam.

    ``sources`` maps a file name to its text. Returns ``callbacks`` (the
    registered names), ``missing`` (names whose definition was not found) and
    ``violations`` ('<fn>: <token>' for each forbidden reference in a body,
    comments stripped).
    """
    callbacks: List[str] = []
    for text in sources.values():
        for m in _FW_CALLBACK_REG_RE.finditer(_strip_c_comments(text)):
            if m.group(1) not in callbacks:
                callbacks.append(m.group(1))
    missing: List[str] = []
    violations: List[str] = []
    for fn in callbacks:
        body = None
        for text in sources.values():
            body = _c_function_body(_strip_c_comments(text), fn)
            if body is not None:
                break
        if body is None:
            missing.append(fn)
            continue
        for tok in sorted({m.group(0).strip() for m in _PIC_TASK_FORBIDDEN_RE.finditer(body)}):
            violations.append(f"{fn}: {tok}")
    return {"callbacks": callbacks, "missing": missing, "violations": violations}


class Colors:
    """ANSI color codes"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

    @staticmethod
    def disable():
        # Suppress type checker warnings for intentional constant reassignment
        Colors.HEADER = Colors.OKBLUE = Colors.OKCYAN = ''  # type: ignore
        Colors.OKGREEN = Colors.WARNING = Colors.FAIL = Colors.ENDC = Colors.BOLD = ''  # type: ignore


class EvaluationResult:
    """Store evaluation results"""
    def __init__(self, category: str, name: str, status: str, message: str, details: str = ""):
        self.category = category
        self.name = name
        self.status = status  # PASS, WARN, FAIL, INFO
        self.message = message
        self.details = details
        self.timestamp = datetime.now()

    def __repr__(self):
        icon = {"PASS": "✓", "WARN": "⚠", "FAIL": "✗", "INFO": "ℹ"}.get(self.status, "?")
        color = {"PASS": Colors.OKGREEN, "WARN": Colors.WARNING, "FAIL": Colors.FAIL, "INFO": Colors.OKCYAN}.get(self.status, "")
        return f"{color}{icon} [{self.category}] {self.name}: {self.message}{Colors.ENDC}"


def webserver_listener_retry(fsexplorer_text: str, firmware_text: str) -> Dict[str, bool]:
    """TASK-1130: a refused port-80 bind is logged and retried, never silent.

    On the provisioning boot the WiFiManager config portal leaves its port-80
    connections in TIME_WAIT for 2*TCP_MSL (120 s). AsyncTCP binds without
    SOF_REUSEADDR and AsyncWebServer::begin() is void, so a failed bind used to
    leave the device without a web server until the next reboot, with nothing in
    the log. Three structural facts keep that fixed:
    - startWebserver() checks the listener state right after server.begin() and logs;
    - handleWebserverListener() re-binds until LISTEN and leaves a listening server alone;
    - doBackgroundTasks() fires it from its own timer.
    test/host/test_webserver_listener_retry.py exercises the runtime behaviour.
    """
    def _body(text: str, name: str) -> str:
        m = re.search(r"^void\s+" + re.escape(name) + r"\s*\(\s*\)\s*\{?\s*$", text, re.MULTILINE)
        if not m:
            return ""
        end = re.search(r"^\}", text[m.end():], re.MULTILINE)
        return text[m.start():m.end() + end.start()] if end else ""

    start = _body(fsexplorer_text, "startWebserver")
    retry = _body(fsexplorer_text, "handleWebserverListener")
    loop = _body(firmware_text, "doBackgroundTasks")
    after_begin = start.split("server.begin();", 1)[1] if "server.begin();" in start else ""
    code = [l.strip() for l in after_begin.splitlines() if l.strip() and not l.strip().startswith("//")]
    return {
        "startwebserver_checks_listener": len(code) > 1 and code[0].startswith("if (server.state() != LISTEN)")
                                          and code[1].startswith("Debug"),
        "retry_defined": bool(retry),
        "retry_leaves_listener_alone": "if (server.state() == LISTEN) return;" in retry,
        "retry_rebinds": "server.begin();" in retry,
        "loop_fires_retry": bool(re.search(r"DECLARE_TIMER_SEC\(\s*timerWebListener\s*,", loop))
                            and bool(re.search(r"if\s*\(\s*DUE\(\s*timerWebListener\s*\)\s*\)\s*"
                                               r"handleWebserverListener\(\);", loop)),
    }


def non_ot_discovery_single_source(mqtt_text: str) -> Dict[str, bool]:
    """ADR-171: boot and republish discovery queues must share one non-OT ID set.

    ``publishNonOTDiscoveryConfigs()`` (boot / top-topic change / broker restart)
    and ``markAllMQTTConfigPending()`` (force-republish, settings save, daily
    heal per ADR-170) both queue the non-bus-seen faux IDs. They drifted once:
    243/245/251/252/253/254/255 were missing from the boot path, so SAG/OTDirect/S0
    entities never announced on a clean boot. Rather than pin an ID list here
    (which would itself need maintaining), assert the structural property that
    makes re-drift impossible: exactly one helper owns the list and both entry
    points delegate to it.
    """
    def _body(name: str) -> str:
        m = re.search(r"^void\s+" + re.escape(name) + r"\s*\(\s*\)\s*\{", mqtt_text, re.MULTILINE)
        if not m:
            return ""
        depth, i = 0, m.end() - 1
        for j in range(i, len(mqtt_text)):
            if mqtt_text[j] == "{":
                depth += 1
            elif mqtt_text[j] == "}":
                depth -= 1
                if depth == 0:
                    return mqtt_text[i:j]
        return mqtt_text[i:]

    boot = _body("publishNonOTDiscoveryConfigs")
    mark = _body("markAllMQTTConfigPending")
    return {
        "helper_defined": bool(re.search(r"static\s+void\s+queueNonOTDiscoveryIds\s*\(\s*\)", mqtt_text)),
        "boot_found": bool(boot),
        "markall_found": bool(mark),
        "boot_delegates": "queueNonOTDiscoveryIds()" in boot,
        "markall_delegates": "queueNonOTDiscoveryIds()" in mark,
        # Neither entry point may hand-maintain its own list any more.
        "boot_no_direct_calls": "setMQTTConfigPending(" not in boot,
    }


def discovery_autoheal_shape(firmware_text: str, mqtt_text: str) -> Dict[str, bool]:
    """ADR-170: the daily auto-heal is a drip republish, never a verify readback.

    The regression this prevents is someone re-adding an automatic
    ``startDiscoveryVerification()`` trigger (that is exactly what killed a 1.x
    field device, via an hourly retry that re-armed on every false-missing).
    """
    return {
        "no_auto_verify_trigger": "startDiscoveryVerification()" not in firmware_text,
        # TASK-3579 (GH #711): the drip may mark only the bus-seen IDs (markSeenMQTTConfigPending).
        "daily_marks_all": ("markAllMQTTConfigPending()" in firmware_text
                            or "markSeenMQTTConfigPending()" in firmware_text),
        "daily_heap_gated": "discoveryDripHeapHealthy()" in firmware_text,
        # The wrapper must delegate, not declare a second heap threshold.
        "wrapper_delegates": bool(
            re.search(
                r"bool\s+discoveryDripHeapHealthy\s*\(\s*\)\s*\{\s*return\s+"
                r"discoveryDripIsHeapHealthyForRestore\s*\(\s*\)\s*;\s*\}",
                mqtt_text,
            )
        ),
    }


def api_rate_limit_alias_coverage(rest_text: str) -> Dict[str, object]:
    """ADR-172: an aliased endpoint must not bypass or split the poll budget.

    ``/api/v2/otgw/otmonitor`` and ``/api/v2/otgw/telegraf`` are served by one
    branch emitting identical bytes. On the 1.x line only ``otmonitor`` was in the
    rate-limit table, so a caller could route around the cap by alternating paths;
    giving the alias its OWN row would instead halve the protection. Both failure
    modes are the same bug, so this gate scans handlers for alias disjunctions of
    the form ``strcmp_P(words[4], PSTR("a")) == 0 || strcmp_P(words[4], PSTR("b")) == 0``
    and requires: if any member is rate-limited, all members are, with the SAME
    budget id. This also catches a future third alias added to the same branch.
    """
    # subresource -> budget id, from the PROGMEM route table.
    table = re.search(r"kApiRateLimitRoutes\[\]\s*PROGMEM\s*=\s*\{(.*?)\};", rest_text, re.DOTALL)
    limited: Dict[str, str] = {}
    if table:
        for res, sub, budget in re.findall(r"\{\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*\}", table.group(1)):
            name = re.search(r"" + re.escape(sub) + r"\[\]\s*PROGMEM\s*=\s*\"([^\"]+)\"", rest_text)
            if name:
                limited[name.group(1)] = budget

    alias_ok = True
    offenders = []
    disj = re.compile(
        r'strcmp_P\(\s*words\[4\]\s*,\s*PSTR\("(\w+)"\)\s*\)\s*==\s*0'
        r'(?:\s*\|\|\s*strcmp_P\(\s*words\[4\]\s*,\s*PSTR\("(\w+)"\)\s*\)\s*==\s*0)+'
    )
    for m in disj.finditer(rest_text):
        members = [g for g in m.groups() if g]
        budgets = {limited.get(x) for x in members}
        if any(b is not None for b in budgets) and len(budgets) != 1:
            alias_ok = False
            offenders.append("|".join(members))

    return {
        "hook_before_handler": bool(
            re.search(r"checkApiRateLimit\(words,\s*wc,\s*method\)[\s\S]{0,400}?r\.handler\(", rest_text)
        ),
        "table_present": bool(table),
        "alias_budgets_consistent": alias_ok,
        "problem_json": 'webSend(429, F("application/problem+json")' in rest_text,
        "headers_complete": all(
            h in rest_text for h in ('F("Retry-After")', 'F("Cache-Control")', 'F("RateLimit")', 'F("RateLimit-Policy")')
        ),
        "offenders": offenders,
    }


def poll_window_coupling(rest_text: str, ui_js_text: str) -> Dict[str, object]:
    """ADR-172/173: server rate-limit windows must track the shipped client periods.

    A window that creeps up to the client interval hands 429s to a well-behaved
    client; one that falls far below it leaves the limiter slack. 1.x recorded this
    coupling as a prose comment only, which is what let the two drift.

    The client is data/v2.js (the only Web UI since TASK-1223.12):
    - otmonitor: OTMON_POLL_MS. The window must sit at 50-90% of it.
    - device/time: DEVTIME_POLL_MS, the minimum gap of the PS=1 check. Only the
      90% ceiling applies. v2 polls device/time much more slowly than the window
      (10 s vs 4 s); the window is a fixed budget for Telegraf and scripts, sized
      when the classic UI polled every 5 s, so a 50% floor would force the limit
      for third-party callers to follow a UI that barely uses the endpoint.
    """
    def _js_const(name: str):
        m = re.search(r"\b(?:const|let|var)\s+" + re.escape(name) + r"\s*=\s*(\d+)", ui_js_text)
        return int(m.group(1)) if m else None

    windows = [int(w) for w in re.findall(r"\{\s*(\d+)UL,\s*0,\s*\d+,\s*false\s*\}", rest_text)]
    otmon, devtime = _js_const("OTMON_POLL_MS"), _js_const("DEVTIME_POLL_MS")

    bad = []
    if len(windows) >= 2 and otmon and devtime:
        if not (0.5 * otmon <= windows[0] <= 0.9 * otmon):
            bad.append(f"otmonitor: window {windows[0]}ms vs client {otmon}ms (needs 50-90%)")
        if not (windows[1] <= 0.9 * devtime):
            bad.append(f"device/time: window {windows[1]}ms vs client {devtime}ms (needs <= 90%)")

    return {
        "constants_found": bool(otmon and devtime and len(windows) >= 2),
        "ratios_ok": not bad,
        "offenders": bad,
    }


class WorkspaceEvaluator:
    """Main evaluation framework"""
    
    def __init__(self, project_dir: Path, verbose: bool = False):
        self.project_dir = project_dir
        self.verbose = verbose
        self.results: List[EvaluationResult] = []
        self.stats: Dict[str, int] = defaultdict(int)
        
    def add_result(self, result: EvaluationResult):
        """Add evaluation result and update stats"""
        self.results.append(result)
        self.stats[result.status] += 1
        if self.verbose or result.status in ["FAIL", "WARN"]:
            print(result)

    def run_command(self, cmd: List[str], capture: bool = True) -> Tuple[int, str, str]:
        """Run command and return (returncode, stdout, stderr)"""
        try:
            result = subprocess.run(
                cmd,
                cwd=self.project_dir,
                capture_output=capture,
                text=True,
                timeout=60
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "Command timeout"
        except Exception as e:
            return -1, "", str(e)

    # ===== CODE QUALITY CHECKS =====
    
    def check_code_structure(self):
        """Analyze code structure and organization"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Code Structure Analysis ==={Colors.ENDC}")
        
        # Check for required files
        required_files: List[Path] = [
            config.FIRMWARE_ROOT / "OTGW-firmware.ino",
            config.FIRMWARE_ROOT / "OTGW-firmware.h",
            config.FIRMWARE_ROOT / "version.h",
            Path("README.md"),
            Path("LICENSE")
        ]
        
        for file in required_files:
            file_path = self.project_dir / file
            if file_path.exists():
                self.add_result(EvaluationResult(
                    "Structure", f"Required file: {file}", "PASS",
                    f"Found ({file_path.stat().st_size} bytes)"
                ))
            else:
                self.add_result(EvaluationResult(
                    "Structure", f"Required file: {file}", "FAIL",
                    "Missing required file"
                ))

        # Check .ino file organization
        src_dir = config.FIRMWARE_ROOT
        ino_files = list(src_dir.glob("*.ino"))
        self.add_result(EvaluationResult(
            "Structure", "INO modules", "INFO",
            f"Found {len(ino_files)} Arduino modules",
            ", ".join([f.name for f in ino_files])
        ))

        # Check for proper header guards in .h files. Accept both the classic
        # #ifndef/#define idiom and the modern #pragma once (supported by every
        # compiler this project targets).
        h_files = list(src_dir.glob("*.h"))
        for h_file in h_files:
            with open(h_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                if '#pragma once' in content or ('#ifndef' in content and '#define' in content):
                    self.add_result(EvaluationResult(
                        "Structure", f"Header guard: {h_file.name}", "PASS",
                        "Has header guards"
                    ))
                else:
                    self.add_result(EvaluationResult(
                        "Structure", f"Header guard: {h_file.name}", "WARN",
                        "Missing or incomplete header guards"
                    ))

    def check_time_boundary_single_caller(self):
        """ADR-086 binding rule (originally ADR-064): each consume-on-read
        time-boundary helper (minuteChanged / hourChanged / dayChanged /
        yearChanged) must have exactly ONE call site firmware-wide. A second
        caller silently steals the event.

        Enforcement per ADR-080 meta-rule. Fails on >1 call site.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ADR-086 Time-Boundary Single-Caller ==={Colors.ENDC}")

        helpers = ["minuteChanged", "hourChanged", "dayChanged", "yearChanged"]
        src_dir = config.FIRMWARE_ROOT
        # Scan all C/C++ source files under firmware root (not library subtree).
        source_files = collect_firmware_source_files(src_dir)

        for helper in helpers:
            # Pattern: helper name followed by '(' — catches calls and declarations.
            # We subtract definitions (helperStuff.ino: 'bool <name>(){') from call count.
            call_pattern = re.compile(rf"\b{helper}\s*\(")
            definition_pattern = re.compile(rf"^\s*bool\s+{helper}\s*\(")

            call_sites: List[Tuple[str, int, str]] = []

            for src in source_files:
                try:
                    with open(src, 'r', encoding='utf-8', errors='ignore') as f:
                        for lineno, line in enumerate(f, 1):
                            stripped = line.lstrip()
                            # Skip pure comment lines so comments mentioning
                            # xChanged() aren't counted as calls.
                            if stripped.startswith(("//", "*", "/*")):
                                continue
                            # Skip the definition line itself so 'bool hourChanged(){'
                            # isn't counted as a call.
                            if definition_pattern.match(line):
                                continue
                            if call_pattern.search(line):
                                call_sites.append((src.name, lineno, line.rstrip()))
                except (OSError, UnicodeDecodeError):
                    continue

            if len(call_sites) == 1:
                loc = f"{call_sites[0][0]}:{call_sites[0][1]}"
                self.add_result(EvaluationResult(
                    "ADR-086", f"{helper}() single caller", "PASS",
                    f"Exactly 1 call site at {loc}"
                ))
            elif len(call_sites) == 0:
                self.add_result(EvaluationResult(
                    "ADR-086", f"{helper}() single caller", "WARN",
                    "No call sites found (dead code or helper removed)"
                ))
            else:
                detail = "; ".join(f"{n}:{ln}" for n, ln, _ in call_sites)
                self.add_result(EvaluationResult(
                    "ADR-086", f"{helper}() single caller", "FAIL",
                    f"Found {len(call_sites)} call sites — ADR-086 requires exactly 1",
                    detail
                ))

    # ---- Helpers for body extraction (shared by ADR-062 / TASK-354 gates) ----

    @staticmethod
    def _extract_function_body(source: str, signature_start: int) -> Tuple[str, int]:
        """Starting at ``signature_start`` (index of the signature's first char),
        walk forward to the first '{' and return (body, end_index) where body
        is the text enclosed in the outermost matching braces and end_index is
        the position just after the closing '}'. Returns ('', -1) if the body
        can't be delimited. Handles single-line // and /* */ comments and
        simple "..." / '...' string literals so that braces inside them are
        not counted.
        """
        i = source.find('{', signature_start)
        if i == -1:
            return '', -1
        depth = 0
        n = len(source)
        body_start = i
        while i < n:
            c = source[i]
            # // line comment
            if c == '/' and i + 1 < n and source[i + 1] == '/':
                nl = source.find('\n', i)
                if nl == -1:
                    return '', -1
                i = nl + 1
                continue
            # /* block comment */
            if c == '/' and i + 1 < n and source[i + 1] == '*':
                end = source.find('*/', i + 2)
                if end == -1:
                    return '', -1
                i = end + 2
                continue
            # string literal "..."
            if c == '"':
                i += 1
                while i < n and source[i] != '"':
                    if source[i] == '\\' and i + 1 < n:
                        i += 2
                        continue
                    i += 1
                i += 1
                continue
            # char literal '...'
            if c == "'":
                i += 1
                while i < n and source[i] != "'":
                    if source[i] == '\\' and i + 1 < n:
                        i += 2
                        continue
                    i += 1
                i += 1
                continue
            if c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
                if depth == 0:
                    return source[body_start:i + 1], i + 1
            i += 1
        return '', -1

    # ===== ADR-062 DISCOVERY COUNTER GATES (TASK-349/364) =====

    def check_discovery_counter_instrumented(self):
        """ADR-062 binding rule: every ``bool stream*Discovery(`` helper in
        ``mqtt_configuratie.cpp`` (dev/1.5.x) or ``MQTTHaDiscovery.cpp``
        (feature-dev-2.0.0, renamed per ADR-077) must contain at least one
        ``incPublishedTopicCount()`` call. Without this, a newly-added helper
        would silently under-count its retained-discovery publishes, causing
        the daily verify pass to see a false-missing state and republish the
        entire discovery set.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ADR-062 Discovery Counter Instrumented ==={Colors.ENDC}")

        # Try dev (1.5.x) name first, then 2.0.0 name (ADR-077 rename).
        cpp = config.FIRMWARE_ROOT / "mqtt_configuratie.cpp"
        if not cpp.exists():
            cpp = config.FIRMWARE_ROOT / "MQTTHaDiscovery.cpp"
        if not cpp.exists():
            self.add_result(EvaluationResult(
                "ADR-062", "Discovery counter instrumented", "WARN",
                "Neither mqtt_configuratie.cpp nor MQTTHaDiscovery.cpp found — cannot verify"
            ))
            return

        try:
            source = cpp.read_text(encoding='utf-8', errors='ignore')
        except OSError as e:
            self.add_result(EvaluationResult(
                "ADR-062", "Discovery counter instrumented", "FAIL",
                f"Could not read {cpp.name}: {e}"
            ))
            return

        # Find every "bool streamXxxDiscovery(" signature. Anchor to start of
        # line so forward declarations in .h headers (none today, but safe)
        # aren't mis-matched.
        sig_re = re.compile(r"^bool\s+(stream\w*Discovery)\s*\(", re.MULTILINE)
        matches = list(sig_re.finditer(source))

        if not matches:
            self.add_result(EvaluationResult(
                "ADR-062", "Discovery counter instrumented", "WARN",
                "No bool stream*Discovery( helpers found — file restructured?"
            ))
            return

        missing: List[str] = []
        covered: List[str] = []
        for m in matches:
            name = m.group(1)
            body, _ = self._extract_function_body(source, m.start())
            if not body:
                missing.append(f"{name} (body not parseable)")
                continue
            # Count inc calls inside body (tolerate comment stripping being
            # approximate — _extract_function_body already skipped comments
            # inside the body walk for brace matching, but the body text
            # itself may still contain // comments; a simple string search
            # is adequate for "at least one call").
            if re.search(r"\bincPublishedTopicCount\s*\(", body):
                covered.append(name)
            else:
                missing.append(name)

        detail = (
            f"covered={len(covered)}: " + ", ".join(covered) +
            (f"; missing: {', '.join(missing)}" if missing else "")
        )
        if missing:
            self.add_result(EvaluationResult(
                "ADR-062", "Discovery counter instrumented", "FAIL",
                f"{len(missing)} of {len(matches)} stream*Discovery helpers miss incPublishedTopicCount()",
                detail
            ))
        else:
            self.add_result(EvaluationResult(
                "ADR-062", "Discovery counter instrumented", "PASS",
                f"All {len(matches)} stream*Discovery helpers call incPublishedTopicCount()",
                detail
            ))

    def check_publishedtopic_counter_reset(self):
        """ADR-062 binding rule: ``iPublishedTopicCount`` must be reset to 0 at
        least once in the firmware, typically inside ``clearMQTTConfigDone``
        (or equivalent reset path). Without this, the counter would drift and
        make the verify-vs-publish comparison meaningless after a discovery
        bitmap clear.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ADR-062 PublishedTopic Counter Reset ==={Colors.ENDC}")

        src_dir = config.FIRMWARE_ROOT
        source_files = collect_firmware_source_files(src_dir)

        reset_re = re.compile(r"iPublishedTopicCount\s*=\s*0")
        hits: List[Tuple[str, int, str]] = []
        for src in source_files:
            try:
                with open(src, 'r', encoding='utf-8', errors='ignore') as f:
                    for lineno, line in enumerate(f, 1):
                        stripped = line.lstrip()
                        # Skip declarations of the form "uint32_t iPublishedTopicCount = 0;"
                        # inside the struct definition — those are default
                        # initialisers, not reset paths. Heuristic: skip lines
                        # that contain a type keyword before the identifier.
                        if re.search(r"\b(uint\d+_t|int|unsigned|long|size_t)\b[^;]*iPublishedTopicCount\s*=\s*0", line):
                            continue
                        if reset_re.search(stripped):
                            hits.append((src.name, lineno, stripped.rstrip()))
            except (OSError, UnicodeDecodeError):
                continue

        if not hits:
            self.add_result(EvaluationResult(
                "ADR-062", "PublishedTopic counter reset", "FAIL",
                "No reset path found — iPublishedTopicCount will drift after clearMQTTConfigDone()"
            ))
            return

        # Prefer a reset inside a clearMQTTConfigDone / markAllMQTTConfigPending
        # style function; flag WARN if the only reset lives somewhere unexpected.
        blessed: List[str] = []
        for name, lineno, _ in hits:
            if name.endswith((".ino", ".cpp")):
                try:
                    src_path = src_dir / name
                    text = src_path.read_text(encoding='utf-8', errors='ignore')
                    # Look backwards 40 lines for a function header.
                    lines = text.split('\n')
                    window = "\n".join(lines[max(0, lineno - 40):lineno])
                    if re.search(r"\b(clearMQTTConfigDone|markAllMQTTConfigPending|resetDiscovery\w*)\s*\(", window):
                        blessed.append(f"{name}:{lineno}")
                except OSError:
                    pass

        detail = "; ".join(f"{n}:{ln}" for n, ln, _ in hits)
        if blessed:
            self.add_result(EvaluationResult(
                "ADR-062", "PublishedTopic counter reset", "PASS",
                f"Reset found in blessed function(s): {', '.join(blessed)}",
                detail
            ))
        else:
            self.add_result(EvaluationResult(
                "ADR-062", "PublishedTopic counter reset", "WARN",
                f"Reset present ({len(hits)} site(s)) but not inside clearMQTTConfigDone / markAllMQTTConfigPending",
                detail
            ))

    # ===== HA DISCOVERY INDEX CONSISTENCY (TASK-392) =====

    def check_ha_sensor_index_consistency(self):
        """Verify that mqttHaSensorIndex[] points to the correct first-entry row
        for every OT ID that has entries in mqttHaSensors[], and 0xFFFF for IDs
        with no entries. A mismatch means discovery for that ID will either
        never publish (index=0xFFFF for an ID that has entries) or will publish
        the wrong rows (index points to a different ID's rows).

        TASK-392: catches the ID-247 class of bug where a pseudo-ID is added to
        mqttHaSensors[] but the sibling index table is not updated.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== HA Sensor Index Consistency ==={Colors.ENDC}")

        # The arrays live in mqtt_configuratie.cpp on dev (1.4.x line) and in
        # MQTTHaDiscovery.cpp on feature-dev-2.0.0 (renamed per ADR-077). Try
        # both so the gate runs on either branch without divergence.
        cpp = config.FIRMWARE_ROOT / "mqtt_configuratie.cpp"
        if not cpp.exists():
            cpp = config.FIRMWARE_ROOT / "MQTTHaDiscovery.cpp"
        if not cpp.exists():
            self.add_result(EvaluationResult(
                "HA-DISC", "Sensor index consistency", "WARN",
                "Neither mqtt_configuratie.cpp nor MQTTHaDiscovery.cpp found — cannot verify"
            ))
            return

        try:
            source = cpp.read_text(encoding='utf-8', errors='ignore')
        except OSError as e:
            self.add_result(EvaluationResult(
                "HA-DISC", "Sensor index consistency", "FAIL",
                f"Could not read {cpp.name}: {e}"
            ))
            return

        # --- Parse mqttHaSensors[] body ---
        sensors_block_re = re.compile(
            r"const\s+MqttHaSensorCfg\s+PROGMEM\s+mqttHaSensors\s*\[\s*\]\s*=\s*\{(.*?)\n\}\s*;",
            re.DOTALL,
        )
        m = sensors_block_re.search(source)
        if not m:
            self.add_result(EvaluationResult(
                "HA-DISC", "Sensor index consistency", "FAIL",
                "Could not locate mqttHaSensors[] array — file restructured?"
            ))
            return

        sensors_body = m.group(1)
        row_re = re.compile(r"\{\s*(\d+)\s*,")
        ids_in_order: List[int] = []
        for line in sensors_body.split('\n'):
            code = line.split('//', 1)[0]  # strip // comments to avoid matching digits in prose
            for rm in row_re.finditer(code):
                ids_in_order.append(int(rm.group(1)))

        if not ids_in_order:
            self.add_result(EvaluationResult(
                "HA-DISC", "Sensor index consistency", "WARN",
                "mqttHaSensors[] body parsed but no {id,...} rows matched"
            ))
            return

        # Build id -> (first_row_index, count)
        first_index: dict = {}
        count_per_id: dict = {}
        for row_idx, id_val in enumerate(ids_in_order):
            if id_val not in first_index:
                first_index[id_val] = row_idx
            count_per_id[id_val] = count_per_id.get(id_val, 0) + 1

        # --- Parse mqttHaSensorIndex[256] body ---
        index_block_re = re.compile(
            r"const\s+uint16_t\s+PROGMEM\s+mqttHaSensorIndex\s*\[\s*256\s*\]\s*=\s*\{(.*?)\n\}\s*;",
            re.DOTALL,
        )
        m2 = index_block_re.search(source)
        if not m2:
            self.add_result(EvaluationResult(
                "HA-DISC", "Sensor index consistency", "FAIL",
                "Could not locate mqttHaSensorIndex[256] array — file restructured?"
            ))
            return

        index_body = m2.group(1)
        # Comments are already stripped per line; match just the leading value.
        # Last array entry in C may omit the trailing comma.
        val_re = re.compile(r"^\s*(?:(0x[0-9A-Fa-f]+)|(\d+))\b")
        index_vals: List[int] = []
        for line in index_body.split('\n'):
            code = line.split('//', 1)[0]
            vm = val_re.match(code)
            if not vm:
                continue
            if vm.group(1):
                index_vals.append(int(vm.group(1), 16))
            else:
                index_vals.append(int(vm.group(2)))

        if len(index_vals) != 256:
            self.add_result(EvaluationResult(
                "HA-DISC", "Sensor index consistency", "FAIL",
                f"mqttHaSensorIndex[256] parsed {len(index_vals)} values; expected 256"
            ))
            return

        # --- Validate consistency ---
        MQTT_HA_INDEX_NONE = 0xFFFF
        mismatches: List[str] = []
        for otid in range(256):
            idx_val = index_vals[otid]
            expected = first_index.get(otid, MQTT_HA_INDEX_NONE)
            if idx_val != expected:
                cnt = count_per_id.get(otid, 0)
                mismatches.append(
                    f"id {otid}: index={hex(idx_val) if idx_val == MQTT_HA_INDEX_NONE else idx_val} "
                    f"expected={hex(expected) if expected == MQTT_HA_INDEX_NONE else expected} "
                    f"(rows in mqttHaSensors[]={cnt})"
                )

        total_ids_with_entries = len(first_index)
        total_entries = sum(count_per_id.values())
        if mismatches:
            self.add_result(EvaluationResult(
                "HA-DISC", "Sensor index consistency", "FAIL",
                f"{len(mismatches)} mismatch(es) across {total_ids_with_entries} IDs with entries",
                "; ".join(mismatches[:10]) + (" ..." if len(mismatches) > 10 else "")
            ))
        else:
            self.add_result(EvaluationResult(
                "HA-DISC", "Sensor index consistency", "PASS",
                f"All {total_ids_with_entries} IDs indexed correctly ({total_entries} sensor entries total)"
            ))

    def check_ha_binsensor_index_consistency(self):
        """Verify that mqttHaBinSensorIndex[] points to the correct first-entry
        row for every OT/pseudo ID that has entries in the INDEXED region of
        mqttHaBinSensors[], and 0xFFFF for IDs with none. Mirrors the sensor
        gate (check_ha_sensor_index_consistency) for the binary-sensor table.

        Two binary-specific wrinkles vs the sensor table:
          - Rows may be written either as ``{id, ...}`` or via the ``SAT_BIN(id,
            ...)`` macro (2.0.0 SAT aliases); both forms are counted.
          - ADR-105/106: only the first MQTT_HA_BINSENSOR_INDEXED_COUNT rows are
            covered by the index. Rows in the alias tail (>= INDEXED_COUNT) are
            NOT indexed, so they are excluded from first-entry computation. When
            no INDEXED_COUNT constant exists (1.x line), the whole array is
            indexed.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== HA Binary Sensor Index Consistency ==={Colors.ENDC}")

        cpp = config.FIRMWARE_ROOT / "mqtt_configuratie.cpp"
        if not cpp.exists():
            cpp = config.FIRMWARE_ROOT / "MQTTHaDiscovery.cpp"
        if not cpp.exists():
            self.add_result(EvaluationResult(
                "HA-DISC", "Binary sensor index consistency", "WARN",
                "Neither mqtt_configuratie.cpp nor MQTTHaDiscovery.cpp found — cannot verify"
            ))
            return

        try:
            source = cpp.read_text(encoding='utf-8', errors='ignore')
        except OSError as e:
            self.add_result(EvaluationResult(
                "HA-DISC", "Binary sensor index consistency", "FAIL",
                f"Could not read {cpp.name}: {e}"
            ))
            return

        # --- Parse mqttHaBinSensors[] body ---
        bin_block_re = re.compile(
            r"const\s+MqttHaBinSensorCfg\s+PROGMEM\s+mqttHaBinSensors\s*\[\s*\]\s*=\s*\{(.*?)\n\}\s*;",
            re.DOTALL,
        )
        m = bin_block_re.search(source)
        if not m:
            self.add_result(EvaluationResult(
                "HA-DISC", "Binary sensor index consistency", "FAIL",
                "Could not locate mqttHaBinSensors[] array — file restructured?"
            ))
            return

        bin_body = m.group(1)
        # A row starts with either `{ <id>,` or `SAT_BIN( <id>,`. The SAT_BIN
        # macro *definition* line (`#define SAT_BIN(id, ...`) has a non-numeric
        # first arg so it never matches; skip preprocessor lines anyway.
        row_re = re.compile(r"(?:\{|SAT_BIN\()\s*(\d+)\s*,")
        ids_in_order: List[int] = []
        for line in bin_body.split('\n'):
            code = line.split('//', 1)[0]
            if code.lstrip().startswith('#'):
                continue
            m_row = row_re.search(code)
            if m_row:
                ids_in_order.append(int(m_row.group(1)))

        if not ids_in_order:
            self.add_result(EvaluationResult(
                "HA-DISC", "Binary sensor index consistency", "WARN",
                "mqttHaBinSensors[] body parsed but no rows matched"
            ))
            return

        # --- Indexed region size (ADR-105). Absent on 1.x => whole array. ---
        idx_count_re = re.compile(r"MQTT_HA_BINSENSOR_INDEXED_COUNT\s*=\s*(\d+)")
        icm = idx_count_re.search(source)
        indexed_count = int(icm.group(1)) if icm else len(ids_in_order)

        # Build id -> first_row_index over the INDEXED region only.
        first_index: dict = {}
        for row_idx, id_val in enumerate(ids_in_order[:indexed_count]):
            if id_val not in first_index:
                first_index[id_val] = row_idx

        # --- Parse mqttHaBinSensorIndex[256] body ---
        index_block_re = re.compile(
            r"const\s+uint16_t\s+PROGMEM\s+mqttHaBinSensorIndex\s*\[\s*256\s*\]\s*=\s*\{(.*?)\n\}\s*;",
            re.DOTALL,
        )
        m2 = index_block_re.search(source)
        if not m2:
            self.add_result(EvaluationResult(
                "HA-DISC", "Binary sensor index consistency", "FAIL",
                "Could not locate mqttHaBinSensorIndex[256] array — file restructured?"
            ))
            return

        val_re = re.compile(r"^\s*(?:(0x[0-9A-Fa-f]+)|(\d+))\b")
        index_vals: List[int] = []
        for line in m2.group(1).split('\n'):
            code = line.split('//', 1)[0]
            vm = val_re.match(code)
            if not vm:
                continue
            index_vals.append(int(vm.group(1), 16) if vm.group(1) else int(vm.group(2)))

        if len(index_vals) != 256:
            self.add_result(EvaluationResult(
                "HA-DISC", "Binary sensor index consistency", "FAIL",
                f"mqttHaBinSensorIndex[256] parsed {len(index_vals)} values; expected 256"
            ))
            return

        # --- Validate consistency over the indexed region ---
        MQTT_HA_INDEX_NONE = 0xFFFF
        mismatches: List[str] = []
        for otid in range(256):
            idx_val = index_vals[otid]
            expected = first_index.get(otid, MQTT_HA_INDEX_NONE)
            if idx_val != expected:
                mismatches.append(
                    f"id {otid}: index={hex(idx_val) if idx_val == MQTT_HA_INDEX_NONE else idx_val} "
                    f"expected={hex(expected) if expected == MQTT_HA_INDEX_NONE else expected}"
                )

        if mismatches:
            self.add_result(EvaluationResult(
                "HA-DISC", "Binary sensor index consistency", "FAIL",
                f"{len(mismatches)} mismatch(es) across {len(first_index)} indexed IDs "
                f"(indexed region = {indexed_count} of {len(ids_in_order)} rows)",
                "; ".join(mismatches[:10]) + (" ..." if len(mismatches) > 10 else "")
            ))
        else:
            self.add_result(EvaluationResult(
                "HA-DISC", "Binary sensor index consistency", "PASS",
                f"All {len(first_index)} indexed IDs correct "
                f"(indexed region = {indexed_count} of {len(ids_in_order)} rows)"
            ))

    # ===== JSON BUFFER ARITHMETIC (TASK-368) =====

    def check_json_buffer_arithmetic(self):
        """Compute worst-case output length of ``snprintf_P(buf, sizeof(buf), PSTR(fmt), ...)``
        calls inside ``sendMQTTheapdiag`` and fail if it exceeds the buffer.

        Scope note: first iteration is narrowly scoped to the
        ``sendMQTTheapdiag`` function in ``MQTTstuff.ino`` because it was the
        Phase 2B perf review's concrete concern (TASK-352 raised 384->512 after
        measuring a 465-byte worst case). Expand scoping in a follow-up task
        once the parser handles non-numeric conversions robustly.

        Conversion budgeting:
          %lu -> 10 (uint32 max = 4294967295, 10 digits)
          %ld -> 11 (signed int32, sign + 10 digits)
          %u  -> 10 (treated as uint32 worst-case — safer than uint16=5)
          %d  -> 11 (signed, sign + 10 digits)
          %s  -> 0 with a warning (not inferrable without type info)
          %%  -> 1 literal percent
          literal bytes in the format string -> counted as-is
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== JSON Buffer Arithmetic (sendMQTTheapdiag) ==={Colors.ENDC}")

        mqtt_ino = config.FIRMWARE_ROOT / "MQTTstuff.ino"
        if not mqtt_ino.exists():
            self.add_result(EvaluationResult(
                "Buffer", "sendMQTTheapdiag arithmetic", "WARN",
                "MQTTstuff.ino not found — cannot verify"
            ))
            return

        try:
            source = mqtt_ino.read_text(encoding='utf-8', errors='ignore')
        except OSError as e:
            self.add_result(EvaluationResult(
                "Buffer", "sendMQTTheapdiag arithmetic", "FAIL",
                f"Could not read MQTTstuff.ino: {e}"
            ))
            return

        sig_re = re.compile(r"^void\s+sendMQTTheapdiag\s*\(", re.MULTILINE)
        m = sig_re.search(source)
        if not m:
            self.add_result(EvaluationResult(
                "Buffer", "sendMQTTheapdiag arithmetic", "WARN",
                "sendMQTTheapdiag() not found"
            ))
            return

        body, _ = self._extract_function_body(source, m.start())
        if not body:
            self.add_result(EvaluationResult(
                "Buffer", "sendMQTTheapdiag arithmetic", "FAIL",
                "Could not parse sendMQTTheapdiag() body"
            ))
            return

        # Extract buffer size: "char json[512];" or similar.
        buf_decl = re.search(r"\bchar\s+(\w+)\s*\[\s*(\d+)\s*\]", body)
        if not buf_decl:
            # The function was refactored to per-stat publishStatU32() calls;
            # with no fixed char[N] buffer there is no overflow surface, so the
            # arithmetic concern is moot rather than unverified.
            self.add_result(EvaluationResult(
                "Buffer", "sendMQTTheapdiag arithmetic", "PASS",
                "No fixed char[N] buffer in body — per-stat publish, "
                "buffer-arithmetic check not applicable"
            ))
            return
        buf_name = buf_decl.group(1)
        buf_size = int(buf_decl.group(2))

        # Pull the first snprintf_P(buf_name, sizeof(buf_name), PSTR("..."...), ...).
        # Capture the quoted format string; handle the PSTR("a" "b" "c") adjacent-
        # string concatenation idiom by grabbing everything between PSTR( and the
        # matching ) and then extracting every "..." inside.
        snp_re = re.compile(
            rf"snprintf_P\s*\(\s*{re.escape(buf_name)}\s*,\s*sizeof\(\s*{re.escape(buf_name)}\s*\)\s*,\s*PSTR\s*\(",
            re.DOTALL
        )
        sm = snp_re.search(body)
        if not sm:
            self.add_result(EvaluationResult(
                "Buffer", "sendMQTTheapdiag arithmetic", "WARN",
                f"No snprintf_P({buf_name}, sizeof({buf_name}), PSTR(...), ...) pattern found"
            ))
            return

        # Walk from end of PSTR( marker, balance parens to find matching ')'.
        i = sm.end()
        depth = 1
        n = len(body)
        pstr_start = i
        pstr_end = -1
        while i < n and depth > 0:
            c = body[i]
            if c == '"':
                # skip string literal
                i += 1
                while i < n and body[i] != '"':
                    if body[i] == '\\' and i + 1 < n:
                        i += 2
                        continue
                    i += 1
                i += 1
                continue
            if c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0:
                    pstr_end = i
                    break
            i += 1

        if pstr_end == -1:
            self.add_result(EvaluationResult(
                "Buffer", "sendMQTTheapdiag arithmetic", "FAIL",
                "Could not balance parens around PSTR(...)"
            ))
            return

        pstr_segment = body[pstr_start:pstr_end]
        # Extract every "..." chunk and concatenate.
        chunk_re = re.compile(r'"((?:[^"\\]|\\.)*)"')
        fmt_chars = ''.join(
            # Turn common escape sequences back into a single char for counting;
            # this is worst-case byte count of runtime output.
            chunk.encode('latin-1', 'backslashreplace').decode('unicode_escape')
            for chunk in chunk_re.findall(pstr_segment)
        )

        # Walk format string, budgeting each conversion.
        worst = 0
        unknown: List[str] = []
        i = 0
        while i < len(fmt_chars):
            c = fmt_chars[i]
            if c != '%':
                worst += 1
                i += 1
                continue
            # Consume optional flags/width/precision/length modifier.
            j = i + 1
            # flags
            while j < len(fmt_chars) and fmt_chars[j] in "-+ #0":
                j += 1
            # width (digits)
            while j < len(fmt_chars) and fmt_chars[j].isdigit():
                j += 1
            # precision
            if j < len(fmt_chars) and fmt_chars[j] == '.':
                j += 1
                while j < len(fmt_chars) and fmt_chars[j].isdigit():
                    j += 1
            # length modifiers (l, ll, h, hh, z, j, t, L)
            length = ''
            while j < len(fmt_chars) and fmt_chars[j] in "lhzjtL":
                length += fmt_chars[j]
                j += 1
            if j >= len(fmt_chars):
                # dangling %
                worst += 1
                i = j
                continue
            conv = fmt_chars[j]
            if conv == '%':
                worst += 1
            elif conv in ('u', 'd', 'i'):
                # worst-case 32-bit signed or unsigned: 10 or 11 chars.
                worst += 11 if conv in ('d', 'i') else 10
            elif conv in ('x', 'X', 'o'):
                worst += 8  # 32-bit hex/octal upper bound
            elif conv == 'c':
                worst += 1
            elif conv == 's':
                unknown.append("%s (skipped, length unknown)")
            elif conv in ('f', 'F', 'e', 'E', 'g', 'G'):
                worst += 24  # conservative double
            else:
                unknown.append(f"%{conv} (unknown conv)")
            i = j + 1

        # Plus NUL terminator.
        required = worst + 1
        headroom = buf_size - required
        detail_parts = [f"buf={buf_size}", f"worst={worst}", f"required(+NUL)={required}", f"headroom={headroom}"]
        if unknown:
            detail_parts.append("skipped: " + ", ".join(unknown))
        detail = ", ".join(detail_parts)

        if required > buf_size:
            self.add_result(EvaluationResult(
                "Buffer", "sendMQTTheapdiag arithmetic", "FAIL",
                f"Buffer too small: needs {required} bytes, have {buf_size}",
                detail
            ))
        elif headroom < 16:
            self.add_result(EvaluationResult(
                "Buffer", "sendMQTTheapdiag arithmetic", "WARN",
                f"Buffer has only {headroom} bytes of headroom (< 16 recommended)",
                detail
            ))
        else:
            self.add_result(EvaluationResult(
                "Buffer", "sendMQTTheapdiag arithmetic", "PASS",
                f"Buffer adequate: {headroom} bytes headroom",
                detail
            ))

    # ===== ESP8266 STATIC-DRAM GUARDS (memory audit, PR #644) =====

    def check_no_settings_state_snapshots(self):
        """Catch regression of the _noopSnapshot anti-pattern.

        Any ``static OTGWSettings <name>`` or ``static OTGWState <name>``
        declaration outside the canonical global definitions in
        ``OTGW-firmware.h`` is a multi-KB DRAM consumer on ESP8266 (one
        full struct copy per declaration). The audit's "Trim 1"
        eliminated the original instance in ``settingStuff.ino`` by
        replacing the snapshot with a CRC32 sentinel. This check
        prevents the pattern from reappearing.
        """
        src_dir = config.FIRMWARE_ROOT
        pat = re.compile(
            r"^\s*static\s+(OTGWSettings|OTGWState)\s+\w+\s*[;=]",
            re.MULTILINE,
        )
        # Inline allowlist marker (any of these on the same or previous line
        # exempts the declaration — used for the ESP32 fallback path where
        # crc32() from ESP8266 core is not available).
        ALLOW_MARKER = "noqa: settings-snapshot"
        offenders: List[str] = []
        for fn in list(src_dir.glob("*.ino")) + list(src_dir.glob("*.cpp")) + list(src_dir.glob("*.h")):
            if fn.name == "OTGW-firmware.h":
                continue  # canonical globals live here
            try:
                content = fn.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            lines = content.splitlines()
            for m in pat.finditer(content):
                line_no = content[: m.start()].count("\n") + 1
                # Check the matched line and the two lines above for the
                # marker (covers a short multi-line justification comment).
                idx = line_no - 1
                context_lines = lines[max(0, idx - 2) : idx + 1]
                if any(ALLOW_MARKER in ln for ln in context_lines):
                    continue
                offenders.append(f"{fn.name}:{line_no}")
        if offenders:
            shown = "; ".join(offenders[:5])
            if len(offenders) > 5:
                shown += f"; (+{len(offenders) - 5} more)"
            self.add_result(EvaluationResult(
                "Memory", "settings/state snapshot copies", "FAIL",
                f"Found {len(offenders)} `static OTGW(Settings|State)` declaration(s) outside OTGW-firmware.h",
                shown + " — use a CRC32 sentinel instead (memory audit Trim 1)"
            ))
        else:
            self.add_result(EvaluationResult(
                "Memory", "settings/state snapshot copies", "PASS",
                "No static OTGWSettings/OTGWState declarations outside OTGW-firmware.h"
            ))

    def check_dispatch_tables_progmem(self):
        """Catch dispatch tables placed in .rodata (= DRAM on ESP8266).

        Tables named with the ``k*`` prefix (project convention) and
        typed as a non-trivial struct (i.e. not a char/byte/int array)
        must carry the ``PROGMEM`` annotation, otherwise they sit in
        ``.rodata`` which is DRAM on the ESP8266 linker layout. The
        rows must then be dispatched via ``memcpy_P`` into stack-locals
        before reading their fields. See ``kSatMqttCmds`` in
        ``MQTTstuff.ino`` and ``kV2Routes`` in ``restAPI.ino`` for the
        canonical pattern (memory audit Trim 2).
        """
        src_dir = config.FIRMWARE_ROOT
        # Match: static const <StructType> k<Name>[] = { ... }   (no PROGMEM)
        pat = re.compile(
            r"^\s*static\s+const\s+([A-Za-z_]\w*)\s+(k[A-Za-z_]\w*)\s*\[\s*\]\s*=",
            re.MULTILINE,
        )
        # Element types we deliberately skip — these are char/byte/int arrays
        # whose string-pool placement on this linker layout is already
        # PROGMEM-equivalent, or whose individual size is trivially small.
        skip_types = {
            "char", "uint8_t", "int", "uint16_t", "uint32_t",
            "int32_t", "byte", "size_t",
        }
        offenders: List[str] = []
        for fn in list(src_dir.glob("*.ino")) + list(src_dir.glob("*.cpp")):
            try:
                content = fn.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for m in pat.finditer(content):
                element_type = m.group(1)
                if element_type in skip_types:
                    continue
                line_no = content[: m.start()].count("\n") + 1
                offenders.append(f"{fn.name}:{line_no} {m.group(2)} ({element_type})")
        if offenders:
            shown = "; ".join(offenders[:5])
            if len(offenders) > 5:
                shown += f"; (+{len(offenders) - 5} more)"
            self.add_result(EvaluationResult(
                "Memory", "dispatch tables in PROGMEM", "WARN",
                f"Found {len(offenders)} dispatch table(s) missing PROGMEM annotation",
                shown + " — annotate `[] PROGMEM` and dispatch via memcpy_P (audit Trim 2)"
            ))
        else:
            self.add_result(EvaluationResult(
                "Memory", "dispatch tables in PROGMEM", "PASS",
                "All k* struct-element dispatch tables are PROGMEM-annotated"
            ))

    # ===== STATUS BURST TUNING (TASK-353/368) =====

    def check_status_burst_cooldown_bound(self):
        """Guard against regressing ``STATUS_BURST_COOLDOWN_MS`` back to a
        large value. TASK-353 tuned it from 10000 -> 2000 to fit Crashevans'
        status cadence; any value >= 3000 should carry a ``// verified tuning``
        marker on one of the preceding 5 lines to prove it was re-validated.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== STATUS_BURST_COOLDOWN_MS Tuning Bound ==={Colors.ENDC}")

        # ADR-088 is binding (ADR-080), so a gate that cannot find its input
        # FAILs: a WARN here let the bound go unchecked from c880a0203 until
        # TASK-1171.
        name = "STATUS_BURST_COOLDOWN_MS bound"
        source = config.PROJECT_DIR / STATUS_BURST_COOLDOWN_SOURCE
        label = source.name
        if not source.exists():
            self.add_result(EvaluationResult(
                "Tuning", name, "FAIL",
                f"{STATUS_BURST_COOLDOWN_SOURCE} not found: the ADR-088 bound cannot be checked"
            ))
            return

        try:
            text = source.read_text(encoding='utf-8', errors='ignore')
        except OSError as e:
            self.add_result(EvaluationResult(
                "Tuning", name, "FAIL", f"Could not read {STATUS_BURST_COOLDOWN_SOURCE}: {e}"
            ))
            return

        findings = status_burst_cooldown_findings(text)
        if not findings:
            self.add_result(EvaluationResult(
                "Tuning", name, "FAIL",
                f"No STATUS_BURST_COOLDOWN_MS declaration in {STATUS_BURST_COOLDOWN_SOURCE}"
            ))
            return

        limit = STATUS_BURST_COOLDOWN_LIMIT_MS
        bad = [(ln, v) for ln, v, ok in findings if not ok]
        for ln, v in bad:
            self.add_result(EvaluationResult(
                "Tuning", name, "FAIL",
                f"STATUS_BURST_COOLDOWN_MS = {v} ms (>= {limit}) without '// verified tuning' marker",
                f"{label}:{ln}"
            ))
        if not bad:
            values = ", ".join(f"{v} ms" for _, v, _ in findings)
            self.add_result(EvaluationResult(
                "Tuning", name, "PASS",
                f"{len(findings)} per-board declaration(s) within bound: {values}",
                ", ".join(f"{label}:{ln}" for ln, _, _ in findings)
            ))

    def check_mqtt_pacer_wiring(self):
        """ADR-265 (TASK-2949.6): the SAT shadow gate calls mqttPaceAllows() and the MQTT_PACE_* constants are defined
        once. Guideline-level (ADR-080) until the target after cut 4."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== MQTT pacer wiring (ADR-265) ==={Colors.ENDC}")
        name = "MQTT pacer wiring"
        texts = []
        for rel in MQTT_PACE_SOURCES:
            path = config.PROJECT_DIR / rel
            if not path.exists():
                self.add_result(EvaluationResult("Tuning", name, "FAIL", f"{rel} not found: the pacer wiring cannot be checked"))
                return
            texts.append(path.read_text(encoding="utf-8", errors="ignore"))
        problems = mqtt_pacer_findings(*texts)
        if problems:
            for p in problems:
                self.add_result(EvaluationResult("Tuning", name, "FAIL", p))
        else:
            self.add_result(EvaluationResult("Tuning", name, "PASS",
                                             "satOutboxFull() asks mqttPaceAllows(); MQTT_PACE_* defined once"))

    def check_mqtt_pace_single_owner(self):
        """ADR-265 step 5 (TASK-2949.10): only mqttPaceAllows() compares the MQTT outbox depth, apart from the named sites."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== MQTT pace single owner (ADR-265) ==={Colors.ENDC}")
        name = "MQTT pace single owner"
        sources: Dict[str, str] = {}
        for pattern in ("*.ino", "*.cpp", "*.h"):
            for path in sorted(config.FIRMWARE_ROOT.glob(pattern)):
                sources[path.relative_to(config.PROJECT_DIR).as_posix()] = path.read_text(encoding="utf-8", errors="ignore")
        problems = mqtt_pace_single_owner_findings(sources)
        if problems:
            for p in problems:
                self.add_result(EvaluationResult("Tuning", name, "FAIL", p))
        else:
            self.add_result(EvaluationResult(
                "Tuning", name, "PASS",
                f"only mqttPaceAllows() and {len(MQTT_PACE_RAW_OUTBOX_SITES)} named hard-AND sites compare the outbox depth"))

    def check_sat_reference_snapshot(self):
        """TASK-3040: the local copy of Alex Wijn's SAT is present and at the commit the SAT ground-truth rule names."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== SAT reference snapshot (TASK-3040) ==={Colors.ENDC}")
        name = "SAT reference snapshot"
        rule = config.PROJECT_DIR / SAT_REFERENCE_RULE
        if not rule.exists():
            self.add_result(EvaluationResult("SAT", name, "FAIL", f"{SAT_REFERENCE_RULE} not found"))
            return
        up = config.PROJECT_DIR / SAT_REFERENCE_UPSTREAM
        up_text = up.read_text(encoding="utf-8", errors="ignore") if up.exists() else None
        status, msg = sat_reference_findings(up_text, rule.read_text(encoding="utf-8", errors="ignore"),
                                             quick=getattr(self, "quick", False))
        self.add_result(EvaluationResult("SAT", name, status, msg))

    def check_status_publishers_wrap_burst(self):
        """TASK-347/354: every status-publisher function whose name matches
        ``publish(Master|Slave)Status.*State`` in ``OTGW-Core.ino`` must wrap
        its sub-topic fanout with ``beginStatusBurst(`` and ``endStatusBurst(``
        so the drip loop and heap-health gate can quiesce during the burst.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Status Publishers Wrap Burst ==={Colors.ENDC}")

        core_ino = config.FIRMWARE_ROOT / "OTGW-Core.ino"
        if not core_ino.exists():
            self.add_result(EvaluationResult(
                "ADR-088", "Status publishers wrap burst", "WARN",
                "OTGW-Core.ino not found"
            ))
            return

        try:
            source = core_ino.read_text(encoding='utf-8', errors='ignore')
        except OSError as e:
            self.add_result(EvaluationResult(
                "ADR-088", "Status publishers wrap burst", "FAIL",
                f"Could not read OTGW-Core.ino: {e}"
            ))
            return

        # Signatures like "static void publishMasterStatusState(..."
        sig_re = re.compile(
            r"^\s*(?:static\s+)?void\s+(publish(?:Master|Slave)Status\w*State)\s*\(",
            re.MULTILINE
        )
        matches = list(sig_re.finditer(source))
        if not matches:
            self.add_result(EvaluationResult(
                "ADR-088", "Status publishers wrap burst", "WARN",
                "No publish(Master|Slave)Status*State functions found"
            ))
            return

        missing: List[str] = []
        covered: List[str] = []
        for m in matches:
            name = m.group(1)
            body, _ = self._extract_function_body(source, m.start())
            if not body:
                missing.append(f"{name} (body not parseable)")
                continue
            has_begin = bool(re.search(r"\bbeginStatusBurst\s*\(", body))
            has_end = bool(re.search(r"\bendStatusBurst\s*\(", body))
            if has_begin and has_end:
                covered.append(name)
            else:
                parts = []
                if not has_begin: parts.append("no beginStatusBurst(")
                if not has_end:   parts.append("no endStatusBurst(")
                missing.append(f"{name} [{', '.join(parts)}]")

        detail = f"covered={len(covered)}: " + ", ".join(covered)
        if missing:
            detail += f"; missing: {', '.join(missing)}"
            self.add_result(EvaluationResult(
                "ADR-088", "Status publishers wrap burst", "FAIL",
                f"{len(missing)} of {len(matches)} status publishers miss burst wrap",
                detail
            ))
        else:
            self.add_result(EvaluationResult(
                "ADR-088", "Status publishers wrap burst", "PASS",
                f"All {len(matches)} status publishers wrap begin/endStatusBurst()",
                detail
            ))

    # ===== ADR-088 SUB-RULE 3 GATE (TASK-426) =====

    def check_drip_consults_deferred(self):
        """TASK-426 / ADR-088 sub-rule 3: ``loopMQTTDiscovery()`` must consult
        ``isDripDeferred()`` before issuing a discovery drip publish so that
        Status-burst windowing can quiesce the drip during a fanout and during
        the post-burst cooldown. Without this consult, sub-rules 1 and 2 lose
        their effect because the drip would still fire on top of bursts.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Drip Consults isDripDeferred ==={Colors.ENDC}")

        mqtt_ino = config.FIRMWARE_ROOT / "MQTTstuff.ino"
        if not mqtt_ino.exists():
            self.add_result(EvaluationResult(
                "ADR-088", "Drip consults isDripDeferred", "WARN",
                "MQTTstuff.ino not found"
            ))
            return

        try:
            source = mqtt_ino.read_text(encoding='utf-8', errors='ignore')
        except OSError as e:
            self.add_result(EvaluationResult(
                "ADR-088", "Drip consults isDripDeferred", "FAIL",
                f"Could not read MQTTstuff.ino: {e}"
            ))
            return

        # Match the definition only (signature followed by '{', possibly across
        # lines). Loosely matching only the signature would also hit the forward
        # declaration in MQTTstuff.h-style prologue ("void loopMQTTDiscovery();")
        # and _extract_function_body would then walk past the ';' into an
        # unrelated function body.
        sig_re = re.compile(
            r"^\s*(?:static\s+)?void\s+(loopMQTTDiscovery)\s*\(\s*\)\s*\{",
            re.MULTILINE
        )
        m = sig_re.search(source)
        if not m:
            self.add_result(EvaluationResult(
                "ADR-088", "Drip consults isDripDeferred", "WARN",
                "loopMQTTDiscovery() definition not found in MQTTstuff.ino"
            ))
            return

        body, _ = self._extract_function_body(source, m.start())
        if not body:
            self.add_result(EvaluationResult(
                "ADR-088", "Drip consults isDripDeferred", "FAIL",
                "loopMQTTDiscovery() body not parseable"
            ))
            return

        if re.search(r"\bisDripDeferred\s*\(", body):
            self.add_result(EvaluationResult(
                "ADR-088", "Drip consults isDripDeferred", "PASS",
                "loopMQTTDiscovery() references isDripDeferred()"
            ))
        else:
            self.add_result(EvaluationResult(
                "ADR-088", "Drip consults isDripDeferred", "FAIL",
                "loopMQTTDiscovery() does not reference isDripDeferred()",
                "Add an isDripDeferred() check before the drip publish; see ADR-088 sub-rule 3"
            ))

    # ===== ADR-089 / ADR-121 GATES: RETIRED BY ADR-167 (TASK-1036) =====
    #
    # check_heap_tier_thresholds_ordered, check_heap_fragmentation_promotion,
    # check_heap_tier_entry_counters (ADR-089 sub-rules 1-3) and
    # check_per_consumer_heap_gate (ADR-121 Option B) lived here. ADR-167
    # retired the ESP8266-era heap tier machine and the per-consumer gating on
    # this ESP32-S3-only branch, so the code surface these gates parsed no
    # longer exists. Per ADR-080 a superseded binding rule must not keep a live
    # CI gate: the gates are removed, not left passing vacuously.

    # ===== DESIGN SYSTEM CHECKS =====

    def check_design_system_drift(self):
        """ADR-091 binding rule: literal classes emitted by HTML/JS must either
        have a CSS selector in data/*.css or be listed in the documented
        allowlist above. Grace release complete (TASK-480): actionable drift is
        now FAIL so CI blocks new design-system class drift.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Design-System Class Drift ==={Colors.ENDC}")

        data_dir = config.DATA_DIR
        if not data_dir.exists():
            self.add_result(EvaluationResult(
                "Design System", "Class drift", "WARN",
                f"data directory not found: {data_dir}"
            ))
            return

        try:
            used, defined, used_counts = scan_design_system_workspace(data_dir)
        except OSError as e:
            self.add_result(EvaluationResult(
                "Design System", "Class drift", "FAIL",
                f"Could not scan Web UI assets: {e}"
            ))
            return

        missing, _, allowlisted_missing = compute_drift(
            used,
            defined,
            DESIGN_SYSTEM_CLASS_ALLOWLIST,
        )

        if missing:
            details = []
            for cls in sorted(missing.keys(), key=lambda c: (-used_counts[c], c)):
                locs = missing[cls]
                details.append(f"{cls} first {locs[0]} ({used_counts[cls]} refs)")
            self.add_result(EvaluationResult(
                "Design System",
                "Class drift",
                "FAIL",
                f"{len(missing)} referenced CSS class(es) have no selector",
                "; ".join(details[:20])
            ))
            return

        self.add_result(EvaluationResult(
            "Design System",
            "Class drift",
            "PASS",
            f"No actionable drift ({len(allowlisted_missing)} intentional no-style class(es) allowlisted)"
        ))

    def check_ps_summary_master_topic_gate(self):
        """ADR-066 amendment 2026-05-02 (TASK-483 ACs #8-#13):
        ``publishPSSummaryFieldValue`` in ``OTGW-Core.ino`` must compute
        ``validForMaster = is_msgid_valid_for_master_topic_in_ps_summary(...)``
        and gate every ``sendMQTTData(...)`` / ``publishPSSummarySplitBytes(...)``
        call plus every ``OTcurrentSystemState.X = ...`` assignment on it.
        Without the gate, the PS=1 summary path bypasses the master-topic
        invariant for non-echo MsgIDs (Tr / TrSet / TrSetCH2 / TRoomCH2 /
        MaxRelModLevelSetting / RFsensorStatus) and reintroduces the v1.4.x
        flapping regression.

        The ``ot_flag8flag8`` case is excluded: it has its own per-MsgID
        switch (status-flag semantics, parallel to the OT_Statusflags
        exception in ``is_value_valid_for_master_topic``).
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== PS=1 Summary Master-Topic Gate ==={Colors.ENDC}")

        core_ino = config.FIRMWARE_ROOT / "OTGW-Core.ino"
        if not core_ino.exists():
            self.add_result(EvaluationResult(
                "ADR-066", "PS=1 master-topic gate", "WARN",
                "OTGW-Core.ino not found"
            ))
            return

        try:
            source = core_ino.read_text(encoding='utf-8', errors='ignore')
        except OSError as e:
            self.add_result(EvaluationResult(
                "ADR-066", "PS=1 master-topic gate", "FAIL",
                f"Could not read OTGW-Core.ino: {e}"
            ))
            return

        sig_re = re.compile(r"^\s*static\s+bool\s+publishPSSummaryFieldValue\s*\(", re.MULTILINE)
        m = sig_re.search(source)
        if not m:
            self.add_result(EvaluationResult(
                "ADR-066", "PS=1 master-topic gate", "FAIL",
                "publishPSSummaryFieldValue function not found in OTGW-Core.ino"
            ))
            return

        body, _ = self._extract_function_body(source, m.start())
        if not body:
            self.add_result(EvaluationResult(
                "ADR-066", "PS=1 master-topic gate", "FAIL",
                "publishPSSummaryFieldValue body not parseable"
            ))
            return

        guard_re = re.compile(
            r"\bvalidForMaster\s*=\s*is_msgid_valid_for_master_topic_in_ps_summary\s*\("
        )
        if not guard_re.search(body):
            self.add_result(EvaluationResult(
                "ADR-066", "PS=1 master-topic gate", "FAIL",
                "publishPSSummaryFieldValue does not compute validForMaster from "
                "is_msgid_valid_for_master_topic_in_ps_summary()"
            ))
            return

        value_cases = ['ot_f88', 'ot_s16', 'ot_u16', 'ot_s8s8', 'ot_u8u8', 'ot_u8']
        case_split = re.split(r"^\s*case\s+(ot_\w+)\s*:", body, flags=re.MULTILINE)
        cases = {}
        for i in range(1, len(case_split), 2):
            cases[case_split[i]] = case_split[i + 1] if i + 1 < len(case_split) else ""

        issues: List[str] = []
        for case_name in value_cases:
            case_body = cases.get(case_name)
            if case_body is None:
                issues.append(f"{case_name}: case missing")
                continue

            lines = case_body.splitlines()
            for line_no, line in enumerate(lines):
                stripped = line.strip()
                is_publish = (
                    'sendMQTTData(' in stripped
                    or 'publishPSSummarySplitBytes(' in stripped
                )
                is_state_write = re.match(r"OTcurrentSystemState\.\w+\s*=", stripped) is not None
                if not (is_publish or is_state_write):
                    continue
                # Same-line guard or guard-block opened within last few lines.
                window = '\n'.join(lines[max(0, line_no - 4):line_no + 1])
                if 'if (validForMaster' not in window:
                    issues.append(f"{case_name}: line '{stripped[:60]}' not gated on validForMaster")

        if issues:
            self.add_result(EvaluationResult(
                "ADR-066", "PS=1 master-topic gate", "FAIL",
                f"{len(issues)} ungated publish/state-write site(s) in publishPSSummaryFieldValue",
                "; ".join(issues)
            ))
        else:
            self.add_result(EvaluationResult(
                "ADR-066", "PS=1 master-topic gate", "PASS",
                f"publishPSSummaryFieldValue gates all {len(value_cases)} "
                f"value-bearing cases on validForMaster"
            ))

    # ===== ADR REFERENCE RESOLUTION (TASK-368) =====

    def check_adr_references_resolve(self):
        """Every ``ADR-NNN`` citation in ``docs/adr/*.md`` and firmware source
        must resolve to ``docs/adr/ADR-NNN-*.md``. Catches Phase 1B ghost-ADR
        class of finding (e.g. ADR-077/078/080 before TASK-355).

        Forward-citation escape hatch: if the ADR number appears on a line
        (or within a 40-char window around the match) that contains one of
        the markers ``future``, ``proposed``, or ``TBD`` (case-insensitive),
        the reference is treated as a known forward citation and not failed.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ADR References Resolve ==={Colors.ENDC}")

        # Inventory of existing ADR numbers.
        adr_dir = self.project_dir / "docs" / "adr"
        if not adr_dir.exists():
            self.add_result(EvaluationResult(
                "ADR", "References resolve", "WARN",
                "docs/adr/ not found"
            ))
            return

        existing_nums: set = set()
        file_name_re = re.compile(r"^ADR-(\d{3})-.*\.md$")
        for path in adr_dir.glob("ADR-*.md"):
            m = file_name_re.match(path.name)
            if m:
                existing_nums.add(m.group(1))

        # Scan targets: ADR docs + firmware source.
        scan_targets: List[Path] = list(adr_dir.glob("*.md"))
        fw = config.FIRMWARE_ROOT
        for pattern in ("*.ino", "*.cpp", "*.h"):
            scan_targets.extend(fw.glob(pattern))

        ref_re = re.compile(r"ADR-(\d{3})")
        forward_markers = re.compile(r"\b(future|proposed|TBD)\b", re.IGNORECASE)

        unresolved: List[Tuple[str, int, str]] = []
        total_refs = 0
        for target in scan_targets:
            try:
                with open(target, 'r', encoding='utf-8', errors='ignore') as f:
                    for lineno, line in enumerate(f, 1):
                        for m in ref_re.finditer(line):
                            total_refs += 1
                            num = m.group(1)
                            if num in existing_nums:
                                continue
                            # Forward-citation escape.
                            if forward_markers.search(line):
                                continue
                            rel = target.relative_to(self.project_dir) if target.is_absolute() else target
                            unresolved.append((str(rel), lineno, f"ADR-{num}"))
            except (OSError, UnicodeDecodeError):
                continue

        if not unresolved:
            self.add_result(EvaluationResult(
                "ADR", "References resolve", "PASS",
                f"All {total_refs} ADR-NNN references resolve to existing ADR files"
            ))
        else:
            # Show up to first 5 offenders in the message.
            sample = "; ".join(f"{n}:{ln}->{ref}" for n, ln, ref in unresolved[:5])
            self.add_result(EvaluationResult(
                "ADR", "References resolve", "FAIL",
                f"{len(unresolved)} unresolved ADR reference(s) out of {total_refs}",
                sample
            ))

    # ===== 1.7.2-beta.4 PORT GATES (TASK-1037 / ADR-170..173) =====

    def _read_fw(self, name: str) -> str:
        try:
            return (config.FIRMWARE_ROOT / name).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return ""

    def check_non_ot_discovery_single_source(self):
        """ADR-171 gate."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Non-OT Discovery Single Source (ADR-171) ==={Colors.ENDC}")
        r = non_ot_discovery_single_source(self._read_fw("MQTTstuff.ino"))
        if not (r["boot_found"] and r["markall_found"]):
            self.add_result(EvaluationResult(
                "ADR", "non-OT discovery single source", "WARN",
                "Could not locate both discovery queueing functions in MQTTstuff.ino"))
            return
        missing = [k for k, v in r.items() if k not in ("boot_found", "markall_found") and not v]
        if missing:
            self.add_result(EvaluationResult(
                "ADR", "non-OT discovery single source", "FAIL",
                f"ADR-171 violated: {', '.join(missing)}",
                "publishNonOTDiscoveryConfigs() and markAllMQTTConfigPending() must both "
                "delegate to queueNonOTDiscoveryIds(); the boot path must not hand-maintain "
                "its own setMQTTConfigPending() list (that drift hid SAT discovery at boot)"))
        else:
            self.add_result(EvaluationResult(
                "ADR", "non-OT discovery single source", "PASS",
                "Both discovery queueing entry points delegate to queueNonOTDiscoveryIds()"))

    def check_webserver_listener_retry(self):
        """TASK-1130 gate."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Port-80 Listener Retry (TASK-1130) ==={Colors.ENDC}")
        r = webserver_listener_retry(self._read_fw("FSexplorer.ino"), self._read_fw("OTGW-firmware.ino"))
        missing = [k for k, v in r.items() if not v]
        if missing:
            self.add_result(EvaluationResult(
                "Coding", "port-80 listener retry", "FAIL",
                f"TASK-1130 regression: {', '.join(missing)}",
                "startWebserver() must check server.state() right after server.begin() and log a "
                "failed bind; handleWebserverListener() must re-bind until LISTEN and leave a "
                "listening server alone; doBackgroundTasks() must fire it from timerWebListener. "
                "Without them the provisioning boot leaves port 80 refused until the next reboot, "
                "with nothing in the log (runtime check: test/host/test_webserver_listener_retry.py)"))
        else:
            self.add_result(EvaluationResult(
                "Coding", "port-80 listener retry", "PASS",
                "A refused port-80 bind is logged and retried from doBackgroundTasks()"))

    def check_generated_headers_current(self):
        """TASK-3638 gate: the committed generated PROGMEM headers (settingsHelpGz.h, otgwSimulationFixtureZ.h) hold what
        scripts/webui_pages.py writes now, so a source edit without a regenerate is caught before the push. Commit 67f86848f
        changed settingsHelp.h without settingsHelpGz.h and nothing noticed. Same comparison as
        tests/test_progmem_assets_deflated.py test_2 (array contents, not deflate bytes, TASK-3020), done here without
        unittest: its diff of two 20 KB byte strings ran past 120 s. One result on pass and on fail."""
        import gzip as _gzip
        import importlib.util as _ilu
        import zlib as _zlib
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Generated PROGMEM headers are current (TASK-3638) ==={Colors.ENDC}")
        name = "generated headers current"
        gen = self.project_dir / "scripts" / "webui_pages.py"
        fw = self.project_dir / "src" / "OTGW-firmware"

        def unpacked(header):
            out = {}
            for nm in re.findall(r"static const uint8_t (\w+)\[\] PROGMEM", header):
                m = re.search(nm + r"\[\]\s*PROGMEM\s*=\s*\{(.*?)\};", header, re.S)
                data = bytes(int(x, 16) for x in re.findall(r"0x([0-9a-f]{2})", m.group(1))) if m else b""
                out[nm] = _gzip.decompress(data) if data[:2] == b"\x1f\x8b" else _zlib.decompress(data)
            return out

        try:
            spec = _ilu.spec_from_file_location("webui_pages_eval3638", gen)
            mod = _ilu.module_from_spec(spec)
            spec.loader.exec_module(mod)
            stale = []
            for hname, want in mod.asset_headers(self.project_dir).items():
                have = (fw / hname).read_text(encoding="utf-8").replace("\r\n", "\n")
                if unpacked(have) != unpacked(want):
                    stale.append(hname)
        except Exception as exc:   # a broken generator or header is a finding, not a crash of the gate
            self.add_result(EvaluationResult("Build", name, "FAIL", f"could not compare the generated headers: {exc}",
                                             f"Run: python tests/test_progmem_assets_deflated.py"))
            return
        if stale:
            self.add_result(EvaluationResult(
                "Build", name, "FAIL", ", ".join(stale) + " stale: its source changed without a regenerate",
                "Regenerate with the build (or webui_pages.write_asset_headers) and commit the header with its source; "
                "details: python tests/test_progmem_assets_deflated.py"))
        else:
            self.add_result(EvaluationResult("Build", name, "PASS",
                                             "settingsHelpGz.h and otgwSimulationFixtureZ.h equal the generator output"))

    def check_settings_writer_separator(self):
        """TASK-1242/1244 gate: settings.ini stays valid JSON.

        The firmware reader is line-based and ignores commas, so a missing comma never
        shows on the device. The writeJson*KV helpers must own the separator; a per-call
        withComma flag let an appended (or #if-ed) key drop a comma (TASK-1242).
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== settings.ini stays valid JSON (TASK-1242/1243/1244/1245) ==={Colors.ENDC}")
        src = self._read_fw("settingStuff.ino")
        problems = []
        if re.search(r"\bwithComma\b", src):
            problems.append("a writeJson*KV helper still takes withComma")
        m = re.search(r"\b(?:void|bool) writeSettings\(bool show\)", src)
        start = m.start() if m else -1
        end = src.find("} // writeSettings()", start)
        if start < 0 or end < 0:
            problems.append("writeSettings() not found")
        else:
            body = src[start:end]
            flagged = re.findall(r'writeJson\w+KV\s*\(\s*file\s*,\s*F\("(\w+)"\)[^;]*,\s*(?:true|false)\s*\)\s*;', body)
            if flagged:
                problems.append(f"{len(flagged)} call(s) pass a comma flag, e.g. {flagged[0]}")
            if "settingsJsonFirstEntry = true" not in body:
                problems.append("writeSettings() does not reset settingsJsonFirstEntry")
            # Only the braces may bypass the helpers; any other direct write misses the separator.
            direct = [m.group(0) for m in re.finditer(r'file\.(?:printf_P|printf|print|println|write)\s*\(([^;]*)\)\s*;', body)
                      if m.group(1).strip() not in ('F("{\\n")', 'F("\\n}\\n")')]
            if direct:
                problems.append(f"{len(direct)} direct file write(s) in writeSettings() bypass the separator, "
                                f"e.g. {direct[0][:60]}")
            # The helpers escape into cMsg; pre-escaping into cMsg escapes in place and runs away (TASK-1245).
            if "escapeJsonStringTo" in body:
                problems.append("writeSettings() escapes a value itself; pass it raw, the helpers escape")
        # A non-finite float is written as 'nan'/'inf', which is not JSON (TASK-1243).
        outside_helper = re.sub(r"static float clampSettingFloat\(.*?\n\}", "", src, flags=re.S)
        raw_floats = re.findall(r"\b(?:atof|strtof)\s*\(\s*newValue", outside_helper)
        if raw_floats:
            problems.append(f"{len(raw_floats)} float setting(s) parse newValue without clampSettingFloat() "
                            f"(NaN/inf would reach settings.ini and REST)")
        if problems:
            self.add_result(EvaluationResult(
                "Coding", "settings.ini valid JSON", "FAIL",
                "; ".join(problems),
                "The writeJson*KV helpers write ',\\n' before every entry but the first "
                "(settingsJsonFirstEntry, reset by writeSettings()); callers pass no comma flag."))
        else:
            self.add_result(EvaluationResult(
                "Coding", "settings.ini valid JSON", "PASS",
                "writeJson*KV helpers own the separator; no per-call comma flags"))

    def check_discovery_autoheal_shape(self):
        """ADR-170 gate."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Discovery Auto-Heal Shape (ADR-170) ==={Colors.ENDC}")
        r = discovery_autoheal_shape(self._read_fw("OTGW-firmware.ino"), self._read_fw("MQTTstuff.ino"))
        missing = [k for k, v in r.items() if not v]
        if missing:
            self.add_result(EvaluationResult(
                "ADR", "discovery auto-heal shape", "FAIL",
                f"ADR-170 violated: {', '.join(missing)}",
                "The daily auto-heal must be a heap-gated markSeenMQTTConfigPending() / markAllMQTTConfigPending() drip. "
                "Re-adding an automatic startDiscoveryVerification() trigger reintroduces the "
                "false-missing republish loop that killed a 1.x field device in 82 minutes"))
        else:
            self.add_result(EvaluationResult(
                "ADR", "discovery auto-heal shape", "PASS",
                "Daily heal is a heap-gated drip republish; no automatic verify trigger"))

    def check_api_rate_limit_alias_coverage(self):
        """ADR-172 gate."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== API Rate-Limit Alias Coverage (ADR-172) ==={Colors.ENDC}")
        r = api_rate_limit_alias_coverage(self._read_fw("restAPI.ino"))
        offenders = r.pop("offenders", [])
        missing = [k for k, v in r.items() if not v]
        if missing:
            detail = "Aliased endpoints serving identical payloads must share ONE budget id"
            if offenders:
                detail += f" — inconsistent alias group(s): {', '.join(offenders)}"
            self.add_result(EvaluationResult(
                "ADR", "API rate-limit alias coverage", "FAIL",
                f"ADR-172 violated: {', '.join(missing)}", detail))
        else:
            self.add_result(EvaluationResult(
                "ADR", "API rate-limit alias coverage", "PASS",
                "Rate limiter hooked before dispatch; alias budgets consistent; problem+json headers complete"))

    def check_poll_window_coupling(self):
        """ADR-172/173 gate."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Poll/Window Coupling (ADR-172/173) ==={Colors.ENDC}")
        try:
            v2_js = (config.FIRMWARE_ROOT / "data" / "v2.js").read_text(encoding="utf-8", errors="ignore")
        except OSError:
            v2_js = ""
        r = poll_window_coupling(self._read_fw("restAPI.ino"), v2_js)
        if not r["constants_found"]:
            self.add_result(EvaluationResult(
                "ADR", "poll/window coupling", "WARN",
                "Could not read both the rate-limit windows and the v2.js poll constants "
                "(OTMON_POLL_MS, DEVTIME_POLL_MS)"))
        elif not r["ratios_ok"]:
            self.add_result(EvaluationResult(
                "ADR", "poll/window coupling", "FAIL",
                f"Server window drifted from the client poll period: {'; '.join(r['offenders'])}",
                "The otmonitor window must sit at 50-90% of v2.js OTMON_POLL_MS, and the device/time "
                "window at or below 90% of v2.js DEVTIME_POLL_MS. Too high 429s a well-behaved "
                "client; too low leaves the limiter slack"))
        else:
            self.add_result(EvaluationResult(
                "ADR", "poll/window coupling", "PASS",
                "Rate-limit windows track the shipped client poll periods"))

    def check_coding_standards(self):
        """Check coding standards and best practices"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Coding Standards ==={Colors.ENDC}")
        
        serial_debug_count = 0
        string_hot_hits: List[str] = []
        string_other_hits: List[str] = []

        src_dir = config.FIRMWARE_ROOT
        ino_cpp_files = collect_firmware_source_files(src_dir, include_h=False)

        for file in ino_cpp_files:
            with open(file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            # Serial.print detection (unchanged logic)
            for i, line in enumerate(content.split('\n'), 1):
                if 'Serial.print' in line and 'SetupDebug' not in line and '//' not in line.split('Serial.print')[0]:
                    serial_debug_count += 1
                    if self.verbose:
                        print(f"  {file.name}:{i}: Serial.print usage")

            # String class detection (widened regex: catches decl, init, direct-init;
            # skips reference forms which do not allocate). Split by ADR-180 hot path.
            hits = scan_string_usages_detailed(content, file.name)
            if is_hot_path_file(file.name):
                string_hot_hits.extend(hits)
            else:
                string_other_hits.extend(hits)

        if serial_debug_count > 0:
            self.add_result(EvaluationResult(
                "Coding", "Serial Debug Output", "WARN",
                f"Found {serial_debug_count} Serial.print() usage (should use Debug macros)"
            ))
        else:
            self.add_result(EvaluationResult(
                "Coding", "Serial Debug Output", "PASS",
                "No improper Serial.print() usage found"
            ))

        # ADR-180 hot-path String usage: reported as WARN with concrete call sites.
        # The rule is guideline-level per ADR-080, so it never fails the build.
        if string_hot_hits:
            self.add_result(EvaluationResult(
                "Coding", "String Class in Hot Path (ADR-180)", "WARN",
                f"Found {len(string_hot_hits)} String usages in hot-path files (SAT*, MQTTstuff, restAPI, OTGW-Core, OTDirect)",
                "; ".join(string_hot_hits[:10])
            ))
        else:
            self.add_result(EvaluationResult(
                "Coding", "String Class in Hot Path (ADR-180)", "PASS",
                "No String usages in hot-path files"
            ))

        if len(string_other_hits) > 5:
            self.add_result(EvaluationResult(
                "Coding", "String Class Usage", "WARN",
                f"Found {len(string_other_hits)} String class usages in non-hot-path files"
            ))
        else:
            self.add_result(EvaluationResult(
                "Coding", "String Class Usage", "PASS",
                f"Limited String usage ({len(string_other_hits)} non-hot-path instances)"
            ))

    def check_memory_usage(self):
        """Analyze memory usage patterns"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Memory Analysis ==={Colors.ENDC}")
        
        # Check for large buffers
        large_buffers: List[Tuple[str, int]] = []
        src_dir = config.FIRMWARE_ROOT
        ino_cpp_files = collect_firmware_source_files(src_dir)
        
        for file in ino_cpp_files:
            with open(file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                # Look for large array declarations
                matches = re.findall(r'char\s+\w+\[(\d+)\]', content)
                for size_str in matches:
                    size = int(size_str)
                    if size > 1024:
                        large_buffers.append((file.name, size))

        if large_buffers:
            total_size = sum([s for _, s in large_buffers])
            self.add_result(EvaluationResult(
                "Memory", "Large Buffers", "INFO",
                f"Found {len(large_buffers)} buffers > 1KB (total: {total_size} bytes)",
                "; ".join([f"{f}: {s}B" for f, s in large_buffers[:5]])
            ))

    # ===== PROGMEM COMPLIANCE CHECKS =====

    def check_progmem_compliance(self):
        """Check that string literals use PROGMEM wrappers (F(), PSTR(), _P suffixes)"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== PROGMEM Compliance ==={Colors.ENDC}")

        violations: List[str] = []
        src_dir = config.FIRMWARE_ROOT
        code_files = collect_firmware_source_files(src_dir)

        # Simple regex pre-filters — kept cheap. Real verification is done by
        # _progmem_call_violates(), which parses the arg list at paren-depth 1
        # so literals nested inside F(), PSTR(), or sub-function-calls (e.g.
        # httpServer.arg("v") inside strcmp) do NOT count as violations.
        debugln_re   = re.compile(r'\bDebugTln\s*\(')
        debugf_re    = re.compile(r'\bDebugTf\s*\(')
        snprintf_re  = re.compile(r'(?<!_P)\bsnprintf\s*\(')      # excludes snprintf_P
        strcmp_re    = re.compile(r'(?<!_P)\bstrcmp\s*\(')         # excludes strcmp_P
        strcasecmp_re = re.compile(r'(?<!_P)\bstrcasecmp\s*\(')   # excludes strcasecmp_P

        # ('match-name', regex, description, literal-arg-index)
        # literal-arg-index meaning:
        #   None  -> any unwrapped literal at depth 1 is a violation (strcmp, strcasecmp)
        #   N     -> only the Nth positional argument (0-based) being an unwrapped literal counts
        #            (DebugTln/DebugTf format is arg 0; snprintf format is arg 1, after the
        #            buffer at index 0). Other depth-1 literals are runtime data values, not
        #            flash-candidate strings, and are correctly ignored.
        call_specs = [
            ('DebugTln',   debugln_re,    'DebugTln without F() wrapper',                    0),
            ('DebugTf',    debugf_re,     'DebugTf without PSTR() wrapper',                  0),
            ('snprintf',   snprintf_re,   'snprintf without _P suffix',                      1),
            ('strcmp',     strcmp_re,     'strcmp with string literal (use strcmp_P + PSTR)', None),
            ('strcasecmp', strcasecmp_re, 'strcasecmp with string literal (use strcasecmp_P + PSTR)', None),
        ]

        for file in code_files:
            with open(file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.read().split('\n')

            # Track multi-line #define macro continuations. Lines that follow a
            # backslash-terminated line are part of the macro body, even though
            # they don't start with "#define" themselves. The macro expands at
            # the call site, so PROGMEM compliance is judged there, not here.
            prev_was_continuation = False
            for i, line in enumerate(lines, 1):
                stripped = line.strip()

                # If the previous line ended with a continuation, this line is
                # a macro-body line — skip it but keep the chain alive if it
                # also ends with a backslash.
                if prev_was_continuation:
                    prev_was_continuation = stripped.endswith('\\')
                    continue

                # Skip comment lines and #define macro openers; remember whether
                # the opener itself continues onto the next line.
                if stripped.startswith('//') or stripped.startswith('/*') or stripped.startswith('#define'):
                    prev_was_continuation = stripped.endswith('\\')
                    continue

                prev_was_continuation = False

                for name, pat, desc, arg_idx in call_specs:
                    for m in pat.finditer(line):
                        # m.end() points just past the opening '(' of the call
                        if _progmem_call_violates(line, m.end() - 1, arg_idx):
                            violations.append(f"{file.name}:{i}: {desc}")

        if violations:
            self.add_result(EvaluationResult(
                "PROGMEM", "Flash string compliance", "FAIL",
                f"Found {len(violations)} PROGMEM violations (wastes RAM)",
                "; ".join(violations[:10])
            ))
        else:
            self.add_result(EvaluationResult(
                "PROGMEM", "Flash string compliance", "PASS",
                "All string literals use proper PROGMEM wrappers"
            ))

    # ===== ARDUINOJSON BAN CHECK =====

    # ADR-146 (supersedes ADR-141, retires ADR-145; returns to the spirit of
    # ADR-042): ArduinoJson is FORBIDDEN anywhere in firmware application code, on
    # every branch. REST output is built with the streaming JsonEmit writer
    # (jsonEmit.h); inbound JSON uses the hand-rolled extractJsonField scanner
    # (jsonStuff.ino) / parseJsonKVLine. Vendored libraries under src/libraries/**
    # are out of scope (independent upstreams). Maintainer standing directive
    # (2026-06-19): never use ArduinoJson. collect_firmware_source_files() scans
    # the sketch root (config.FIRMWARE_ROOT = src/OTGW-firmware), which excludes
    # src/libraries, so the library-out-of-scope rule holds automatically.

    def check_no_arduinojson(self):
        """ADR-146: ArduinoJson is banned everywhere in firmware application code."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ArduinoJson Ban (ADR-146) ==={Colors.ENDC}")

        violations: List[str] = []
        src_dir = config.FIRMWARE_ROOT
        code_files = collect_firmware_source_files(src_dir)

        include_re = re.compile(r'#include\s*[<"]ArduinoJson')
        # Word-boundary match on the ArduinoJson public symbols so manual helpers
        # (writeJsonComma, kJsonAttrTopic, the JsonEmit class, parseJsonKVLine) are
        # NOT false-flagged.
        types_re = re.compile(
            r'\b(StaticJsonDocument|DynamicJsonDocument|JsonDocument|JsonObject|'
            r'JsonArray|JsonVariant|serializeJson|deserializeJson|measureJson)\b'
        )

        for file in code_files:
            with open(file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.read().split('\n')

            for i, line in enumerate(lines, 1):
                # Strip any // line-comment: a comment mentioning JsonDocument (e.g.
                # "streaming JsonEmit replaces the JsonDocument path") is provenance,
                # not a usage. Block comments are not stripped (none in practice).
                code = line.split('//', 1)[0]
                if include_re.search(code):
                    violations.append(f"{file.name}:{i}: #include ArduinoJson")
                if types_re.search(code):
                    violations.append(f"{file.name}:{i}: ArduinoJson symbol")

        if violations:
            self.add_result(EvaluationResult(
                "ArduinoJson", "Library ban (ADR-146)", "FAIL",
                f"Found {len(violations)} ArduinoJson usages. ArduinoJson is banned "
                f"project-wide (ADR-146); use JsonEmit (jsonEmit.h) for output and "
                f"extractJsonField/parseJsonKVLine for inbound JSON.",
                "; ".join(violations[:10])
            ))
        else:
            self.add_result(EvaluationResult(
                "ArduinoJson", "Library ban (ADR-146)", "PASS",
                "No ArduinoJson symbols in firmware application code (ADR-146 compliant)"
            ))

    # ===== STACK SAFETY CHECK =====

    def check_stack_safety(self):
        """Find non-static local char arrays > 256 bytes that risk stack overflow"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Stack Safety ==={Colors.ENDC}")

        warnings: List[str] = []
        src_dir = config.FIRMWARE_ROOT
        code_files = collect_firmware_source_files(src_dir)

        # Match lines starting with whitespace, containing char name[SIZE], not static
        buf_re = re.compile(r'char\s+(\w+)\[(\d+)\]')

        for file in code_files:
            with open(file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.read().split('\n')

            for i, line in enumerate(lines, 1):
                stripped = line.lstrip()
                # Only look at indented lines (local variables), skip globals and statics
                if not line or line[0] not in (' ', '\t'):
                    continue
                if 'static' in line:
                    continue
                m = buf_re.search(line)
                if m:
                    name = m.group(1)
                    size = int(m.group(2))
                    if size > 256:
                        warnings.append(f"{file.name}:{i}: {name}[{size}]")

        if warnings:
            self.add_result(EvaluationResult(
                "Stack", "Large local buffers", "WARN",
                f"Found {len(warnings)} non-static local char buffers > 256 bytes (ESP8266 has 4KB stack)",
                "; ".join(warnings[:10])
            ))
        else:
            self.add_result(EvaluationResult(
                "Stack", "Large local buffers", "PASS",
                "No oversized local char buffers found"
            ))

    # ===== BUILD SYSTEM CHECKS =====

    def check_build_system(self):
        """Validate build system configuration"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Build System ==={Colors.ENDC}")

        # Check platformio.ini (primary build system)
        pio_ini = self.project_dir / "platformio.ini"
        if pio_ini.exists():
            self.add_result(EvaluationResult(
                "Build", "platformio.ini", "PASS",
                "Found PlatformIO configuration (primary build system)"
            ))

            with open(pio_ini, 'r', encoding='utf-8', errors='ignore') as f:
                pio_content = f.read()

            # Parse [env:*] sections
            env_sections = re.findall(r'\[env:(\w+)\]', pio_content)
            if env_sections:
                self.add_result(EvaluationResult(
                    "Build", "PlatformIO environments", "INFO",
                    f"Found {len(env_sections)} build environments",
                    ", ".join(env_sections)
                ))

            # Check lib_deps version pinning
            lib_deps = re.findall(r'^\s+(\S.*\S)\s*$', pio_content, re.MULTILINE)
            # Filter to lines that look like library dependencies (after a lib_deps = line)
            in_lib_deps = False
            all_libs: List[str] = []
            unpinned: List[str] = []
            for line in pio_content.split('\n'):
                stripped = line.strip()
                if stripped.startswith('lib_deps'):
                    in_lib_deps = True
                    continue
                if in_lib_deps:
                    if stripped == '' or (not stripped.startswith(';') and '=' in stripped and not stripped.startswith('$')):
                        in_lib_deps = False
                        continue
                    if stripped.startswith(';') or stripped.startswith('$') or stripped == '':
                        continue
                    # This is a library line
                    lib_line = stripped.rstrip(';').strip()
                    if not lib_line or lib_line.startswith('$'):
                        continue
                    # Remove inline comments
                    if ';' in lib_line:
                        lib_line = lib_line[:lib_line.index(';')].strip()
                    all_libs.append(lib_line)
                    # Check if version-pinned (contains @ or is a URL)
                    if '@' not in lib_line and '://' not in lib_line:
                        unpinned.append(lib_line)

            if all_libs:
                if unpinned:
                    self.add_result(EvaluationResult(
                        "Build", "lib_deps version pinning", "WARN",
                        f"{len(unpinned)}/{len(all_libs)} libraries not version-pinned",
                        "; ".join(unpinned[:5])
                    ))
                else:
                    self.add_result(EvaluationResult(
                        "Build", "lib_deps version pinning", "PASS",
                        f"All {len(all_libs)} libraries are version-pinned or URL-based"
                    ))
        else:
            self.add_result(EvaluationResult(
                "Build", "platformio.ini", "FAIL",
                "platformio.ini not found (primary build system missing)"
            ))

        # Check Makefile (legacy)
        makefile = self.project_dir / "Makefile"
        if makefile.exists():
            self.add_result(EvaluationResult(
                "Build", "Makefile (legacy)", "INFO",
                "Found legacy Makefile"
            ))
        else:
            self.add_result(EvaluationResult(
                "Build", "Makefile (legacy)", "INFO",
                "No legacy Makefile (expected for PlatformIO-based builds)"
            ))

        # Check build.py
        build_script = self.project_dir / "build.py"
        if build_script.exists():
            self.add_result(EvaluationResult(
                "Build", "build.py", "PASS",
                "Found build script"
            ))
        else:
            self.add_result(EvaluationResult(
                "Build", "build.py", "WARN",
                "Build script not found"
            ))

    def check_dependencies(self):
        """Check library dependencies"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Dependencies ==={Colors.ENDC}")
        
        # Parse dependencies from Makefile
        lib_matches: List[str] = []
        makefile = self.project_dir / "Makefile"
        if makefile.exists():
            with open(makefile, 'r') as f:
                content = f.read()
                # Extract library installations
                lib_matches = re.findall(r'lib install (\S+)', content)
                if lib_matches:
                    self.add_result(EvaluationResult(
                        "Dependencies", "Library Count", "INFO",
                        f"Found {len(lib_matches)} library dependencies",
                        ", ".join(lib_matches)
                    ))

        # Check for library version pinning
        if lib_matches:
            pinned = [lib for lib in lib_matches if '@' in lib]
            if len(pinned) == len(lib_matches):
                self.add_result(EvaluationResult(
                    "Dependencies", "Version Pinning", "PASS",
                    "All dependencies are version-pinned"
                ))
            else:
                self.add_result(EvaluationResult(
                    "Dependencies", "Version Pinning", "WARN",
                    f"Only {len(pinned)}/{len(lib_matches)} dependencies are version-pinned"
                ))

    # ===== DOCUMENTATION CHECKS =====
    
    def check_documentation(self):
        """Check documentation coverage"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Documentation ==={Colors.ENDC}")
        
        # Check README
        readme = self.project_dir / "README.md"
        if readme.exists():
            with open(readme, 'r', encoding='utf-8') as f:
                content = f.read()
                size = len(content)
                
                sections = ['Installation', 'Build', 'Features', 'License']
                found_sections: List[str] = []
                for section in sections:
                    if section.lower() in content.lower():
                        found_sections.append(section)
                
                self.add_result(EvaluationResult(
                    "Documentation", "README.md", "PASS",
                    f"{size} bytes, {len(found_sections)}/{len(sections)} key sections",
                    ", ".join(found_sections)
                ))
        else:
            self.add_result(EvaluationResult(
                "Documentation", "README.md", "FAIL",
                "README.md not found"
            ))

        # Check for build documentation
        build_docs = ["BUILD.md", "FLASH_GUIDE.md"]
        for doc in build_docs:
            # Operational guides live under docs/guides/ per the project layout;
            # also accept repo root and docs/ for backward compatibility.
            candidates = [
                (self.project_dir / doc, doc),
                (self.project_dir / "docs" / doc, f"docs/{doc}"),
                (self.project_dir / "docs" / "guides" / doc, f"docs/guides/{doc}"),
            ]
            found = next(((p, label) for p, label in candidates if p.exists()), None)
            if found:
                p, label = found
                self.add_result(EvaluationResult(
                    "Documentation", doc, "PASS",
                    f"Found ({label}, {p.stat().st_size} bytes)"
                ))
            else:
                self.add_result(EvaluationResult(
                    "Documentation", doc, "WARN",
                    f"{doc} not found"
                ))

        # Check inline documentation (comments ratio)
        total_lines = 0
        comment_lines = 0
        src_dir = config.FIRMWARE_ROOT
        ino_files = list(src_dir.glob("*.ino"))
        
        for file in ino_files:
            with open(file, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    total_lines += 1
                    stripped = line.strip()
                    if stripped.startswith('//') or stripped.startswith('/*'):
                        comment_lines += 1

        if total_lines > 0:
            comment_ratio = (comment_lines / total_lines) * 100
            status = "PASS" if comment_ratio > 10 else "WARN"
            self.add_result(EvaluationResult(
                "Documentation", "Code Comments", status,
                f"{comment_ratio:.1f}% comment ratio ({comment_lines}/{total_lines} lines)"
            ))

    # ===== SECURITY CHECKS =====
    
    def check_security(self):
        """Check for common security issues"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Security Analysis ==={Colors.ENDC}")
        
        security_issues: Dict[str, List[str]] = {
            'hardcoded_creds': [],
            'unsafe_string_ops': [],
            'buffer_overflow_risk': [],
            'unsafe_sprintf': []
        }
        
        src_dir = config.FIRMWARE_ROOT
        all_code_files = collect_firmware_source_files(src_dir)
        
        for file in all_code_files:
            with open(file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                lines = content.split('\n')
                
                for i, line in enumerate(lines, 1):
                    # Check for potential hardcoded credentials
                    if re.search(r'(password|passwd|pwd|secret|key)\s*=\s*["\'](?!xxx|changeme|\*+)[^"\']{3,}["\']', line, re.I):
                        security_issues['hardcoded_creds'].append(f"{file.name}:{i}")
                    
                    # Check for unsafe string operations
                    if re.search(r'\b(strcpy|strcat|gets)\s*\(', line):
                        security_issues['unsafe_string_ops'].append(f"{file.name}:{i}")

                    # Check for bare sprintf (should use snprintf_P with size limit)
                    if re.search(r'\bsprintf\s*\(', line) and not re.search(r'\bsnprintf', line):
                        security_issues['unsafe_sprintf'].append(f"{file.name}:{i}")

        if security_issues['hardcoded_creds']:
            self.add_result(EvaluationResult(
                "Security", "Hardcoded Credentials", "WARN",
                f"Found {len(security_issues['hardcoded_creds'])} potential hardcoded credentials",
                "; ".join(security_issues['hardcoded_creds'][:3])
            ))
        else:
            self.add_result(EvaluationResult(
                "Security", "Hardcoded Credentials", "PASS",
                "No obvious hardcoded credentials found"
            ))

        if security_issues['unsafe_string_ops']:
            self.add_result(EvaluationResult(
                "Security", "Unsafe String Ops", "WARN",
                f"Found {len(security_issues['unsafe_string_ops'])} unsafe string operations",
                "; ".join(security_issues['unsafe_string_ops'][:3])
            ))
        else:
            self.add_result(EvaluationResult(
                "Security", "Unsafe String Ops", "PASS",
                "No unsafe string operations found"
            ))

        if security_issues['unsafe_sprintf']:
            self.add_result(EvaluationResult(
                "Security", "Unsafe sprintf", "WARN",
                f"Found {len(security_issues['unsafe_sprintf'])} bare sprintf() calls (use snprintf_P with size limit)",
                "; ".join(security_issues['unsafe_sprintf'][:5])
            ))
        else:
            self.add_result(EvaluationResult(
                "Security", "Unsafe sprintf", "PASS",
                "No bare sprintf() calls found"
            ))

    # ===== GIT REPOSITORY CHECKS =====
    
    def check_git_repository(self):
        """Check Git repository health"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Git Repository ==={Colors.ENDC}")
        
        git_dir = self.project_dir / ".git"
        if not git_dir.exists():
            self.add_result(EvaluationResult(
                "Git", "Repository", "WARN",
                "Not a Git repository"
            ))
            return

        # Check current branch
        rc, stdout, _ = self.run_command(["git", "branch", "--show-current"])
        if rc == 0:
            branch = stdout.strip()
            self.add_result(EvaluationResult(
                "Git", "Current Branch", "INFO",
                f"On branch: {branch}"
            ))

        # Check for uncommitted changes
        rc, stdout, _ = self.run_command(["git", "status", "--porcelain"])
        if rc == 0:
            if stdout.strip():
                changed_files = len(stdout.strip().split('\n'))
                self.add_result(EvaluationResult(
                    "Git", "Working Tree", "WARN",
                    f"{changed_files} uncommitted changes"
                ))
            else:
                self.add_result(EvaluationResult(
                    "Git", "Working Tree", "PASS",
                    "Clean working tree"
                ))

        # Check .gitignore
        gitignore = self.project_dir / ".gitignore"
        if gitignore.exists():
            with open(gitignore, 'r') as f:
                rules = [line.strip() for line in f if line.strip() and not line.startswith('#')]
                self.add_result(EvaluationResult(
                    "Git", ".gitignore", "PASS",
                    f"Found with {len(rules)} rules"
                ))
        else:
            self.add_result(EvaluationResult(
                "Git", ".gitignore", "WARN",
                ".gitignore not found"
            ))

    # ===== FILE SYSTEM CHECKS =====
    
    def check_filesystem_data(self):
        """Check data directory for LittleFS"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Filesystem Data ==={Colors.ENDC}")
        
        data_dir = config.DATA_DIR
        if not data_dir.exists():
            self.add_result(EvaluationResult(
                "Filesystem", "data/ directory", "FAIL",
                "data/ directory not found"
            ))
            return

        # Count files in data directory
        files = list(data_dir.rglob("*"))
        file_count = len([f for f in files if f.is_file()])
        total_size = sum([f.stat().st_size for f in files if f.is_file()])
        
        self.add_result(EvaluationResult(
            "Filesystem", "data/ content", "INFO",
            f"{file_count} files, {total_size} bytes total"
        ))

        # Check for web interface files
        web_files = ['.html', '.css', '.js', '.json']
        web_count = len([f for f in files if f.suffix in web_files])
        
        if web_count > 0:
            self.add_result(EvaluationResult(
                "Filesystem", "Web UI files", "PASS",
                f"Found {web_count} web interface files"
            ))

    # ===== VERSION CONTROL =====
    
    def check_host_cxx_tests(self):
        """TASK-3538: say, on every run, whether the host C++ tests can run on this machine. Without g++ or
        clang++ in PATH the tests that need one skip themselves and a green test run is not C++ coverage;
        INFO results are not printed by default, so this prints its own line."""
        found = shutil.which("g++") or shutil.which("clang++")
        if found:
            msg = f"Host C++ tests: a compiler is in PATH ({Path(found).name}); they run"
        else:
            msg = ("Host C++ tests: no g++ or clang++ in PATH, so tests that need one SKIP on this machine and a "
                   "green run is not C++ coverage (python scripts/run_tests.py lists them; WSL route: "
                   "docs/guides/test-runner.md)")
        print(f"{Colors.OKCYAN}{msg}{Colors.ENDC}")
        self.add_result(EvaluationResult("Tests", "Host C++ tests", "INFO", msg))

    def check_version_info(self):
        """Check version information"""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Version Information ==={Colors.ENDC}")
        
        version_file = config.FIRMWARE_ROOT / "version.h"
        if version_file.exists():
            with open(version_file, 'r') as f:
                content = f.read()
                
                # Extract version info
                semver_match = re.search(r'#define\s+_SEMVER_FULL\s+"([^"]+)"', content)
                build_match = re.search(r'#define\s+_BUILD\s+(\d+)', content)
                
                if semver_match:
                    version = semver_match.group(1)
                    build = build_match.group(1) if build_match else "unknown"
                    self.add_result(EvaluationResult(
                        "Version", "Version Info", "INFO",
                        f"Version: {version}, Build: {build}"
                    ))
                else:
                    self.add_result(EvaluationResult(
                        "Version", "Version Info", "WARN",
                        "Could not parse version information"
                    ))
        else:
            self.add_result(EvaluationResult(
                "Version", "version.h", "WARN",
                "version.h not found"
            ))

    # ===== ADR-102: OT-BUS LIVENESS TOPIC BAN =====

    def check_adr102_otbus_liveness_topic(self):
        """ADR-102 CI gate: sendMQTT(MQTTPubNamespace, CONLINEOFFLINE(...)) must never appear.
        That call writes OT-bus liveness to the HA availability topic, conflating MQTT-link
        state with OT-bus state and causing all HA entities to flap."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ADR-102: OT-Bus Liveness Topic Ban ==={Colors.ENDC}")

        forbidden_re = re.compile(
            r'sendMQTT\s*\(\s*MQTTPubNamespace\s*,\s*CONLINEOFFLINE'
        )
        src_dir = config.FIRMWARE_ROOT
        code_files = collect_firmware_source_files(src_dir)

        violations: List[str] = []
        for file in code_files:
            with open(file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
            for i, line in enumerate(lines, 1):
                if forbidden_re.search(line):
                    violations.append(f"{file.name}:{i}: {line.strip()}")

        if violations:
            self.add_result(EvaluationResult(
                "ADR-102", "OT-bus liveness topic ban", "FAIL",
                f"Found {len(violations)} forbidden sendMQTT(MQTTPubNamespace, CONLINEOFFLINE) call(s) — "
                "ADR-102: HA avty_t must reflect only the MQTT link (birth/LWT); use otgw_connected for OT-bus liveness",
                "; ".join(violations)
            ))
        else:
            self.add_result(EvaluationResult(
                "ADR-102", "OT-bus liveness topic ban", "PASS",
                "No sendMQTT(MQTTPubNamespace, CONLINEOFFLINE) call sites found"
            ))

    # ===== ADR-389: no log call of the Arduino core in our own source =====

    def check_no_core_log_calls(self):
        """ADR-389 gate: the image is built with CORE_DEBUG_LEVEL=0, so log_e() and the like of the Arduino core are empty
        macros and a line that uses them is gone without a warning. The core maps ESP_LOGx to them in every file that
        includes Arduino.h (CONFIG_ARDUHAL_ESP_LOG=1). Not in the .c files: those use the log of the ESP-IDF itself."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ADR-389: No Arduino Core Log Calls ==={Colors.ENDC}")

        call_re = re.compile(r'\b(?:(?:isr_)?log_[ewidv]|log_buf_[ewidv]|ESP_(?:EARLY_)?LOG[EWIDV])\s*\(')
        hits: List[str] = []
        for file in collect_firmware_source_files(config.FIRMWARE_ROOT):
            text = file.read_text(encoding='utf-8', errors='ignore')
            text = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), text, flags=re.S)
            for i, line in enumerate(text.splitlines(), 1):
                if call_re.search(_strip_line_comments(line)):
                    hits.append(f"{file.name}:{i}: {line.strip()}")

        if hits:
            self.add_result(EvaluationResult(
                "ADR-389", "No Arduino core log calls", "FAIL",
                f"Found {len(hits)} call(s) that CORE_DEBUG_LEVEL=0 leaves out of the image: use esp_rom_printf() for a line on "
                "USB, or DebugTf() for telnet",
                "; ".join(hits)
            ))
        else:
            self.add_result(EvaluationResult(
                "ADR-389", "No Arduino core log calls", "PASS",
                "No log_e() or ESP_LOGx() of the Arduino core in the firmware source"
            ))

    # ===== ADR-111: SAT publishes use helpers =====

    def check_sat_publishes_use_helpers(self):
        """ADR-111 binding rule: every MQTT publish under sat/* must flow through
        the publishIfChanged{F,I,B,S} helpers in SATmqttPublish.cpp. Direct
        sendMQTTData(F("sat/..."), ...) or sendMQTTData(PSTR("sat/..."), ...)
        outside the helper implementation file is forbidden — it bypasses the
        on-change + jittered-heartbeat gate and reverts the broker-flood the
        ADR was written to fix.

        We deliberately allow:
        - SATmqttPublish.cpp: the helper implementation itself.
        - sendMQTTData(topic, ...) where topic is a runtime char buffer built
          with snprintf_P (sat/ble/<mac>/..., sat/area/<i>) — those flow
          through publishIfChanged*'s const char* overloads, also implemented
          in SATmqttPublish.cpp. The regex below only catches literal F()/PSTR()
          sat/* topics, which is the misuse class we care about.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ADR-111 SAT Publishes Use Helpers ==={Colors.ENDC}")

        src_root = config.FIRMWARE_ROOT
        whitelist = {"SATmqttPublish.cpp"}
        # Match: sendMQTTData(F("sat/...   or   sendMQTTData(PSTR("sat/...
        # Allow arbitrary whitespace between tokens.
        bad_re = re.compile(r'sendMQTTData\s*\(\s*(?:F|PSTR)\s*\(\s*"sat/')

        violations = []
        for path in sorted(src_root.glob("*.ino")) + sorted(src_root.glob("*.cpp")):
            if path.name in whitelist:
                continue
            # Skip the Arduino sketch-concat build artifact (gitignored). The
            # concat strips // ADR-111 exception: markers, which would falsely
            # flag the excepted sat/target echo whenever a build is present.
            if path.name.endswith(".ino.cpp"):
                continue
            try:
                lines = path.read_text(encoding='utf-8', errors='ignore').split('\n')
            except OSError:
                continue
            for idx, line in enumerate(lines):
                stripped = line.lstrip()
                if stripped.startswith("//"):
                    continue
                if not bad_re.search(line):
                    continue
                # Allow a documented exception when the call carries an
                # `// ADR-111 exception:` marker on the same line or one of
                # the two preceding lines. Use sparingly — every exception
                # is a code-review smell.
                exception_window = "\n".join(lines[max(0, idx - 2):idx + 1])
                if "ADR-111 exception:" in exception_window:
                    continue
                violations.append((path.name, idx + 1, stripped[:120]))

        if not violations:
            self.add_result(EvaluationResult(
                "ADR-111", "SAT publishes use publishIfChanged helpers", "PASS",
                "No raw sendMQTTData(F(\"sat/...\")) call sites outside SATmqttPublish.cpp"
            ))
            return

        for fname, lineno, snippet in violations[:10]:
            self.add_result(EvaluationResult(
                "ADR-111", "SAT publishes use publishIfChanged helpers", "FAIL",
                f"Raw sendMQTTData(F(\"sat/...\")) bypasses on-change + heartbeat: {snippet}",
                f"{fname}:{lineno}"
            ))
        if len(violations) > 10:
            self.add_result(EvaluationResult(
                "ADR-111", "SAT publishes use publishIfChanged helpers", "FAIL",
                f"... and {len(violations) - 10} more violations (showing first 10)"
            ))

    # ===== BINARY-SAFE COMPARE CHECK =====

    def check_esp_abstraction_boundary(self):
        """ESP platform abstraction boundary (TASK-739).

        The 2.0.0 branch isolates all ESP8266/ESP32 conditional code behind a
        platform abstraction layer (platform*.h, boards.h, OTGW-ModUpdateServer
        trio). This check counts preprocessor sites outside that allowlist
        that branch on raw ESP platform symbols. The count must never rise
        above the recorded baseline; the baseline ratchets down task by task
        as remediation tiers complete (TASK-740..746). See
        docs/audits/2026-05-28-esp-abstraction-leak-audit.md."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ESP Abstraction Boundary ==={Colors.ENDC}")

        violations = scan_esp_abstraction_violations(self.project_dir)
        n = len(violations)
        baseline = ESP_ABSTRACTION_BASELINE
        details_head = "; ".join(violations[:8])

        if n == 0:
            self.add_result(EvaluationResult(
                "Architecture", "ESP abstraction boundary", "PASS",
                "No platform-conditional code outside the abstraction layer",
            ))
        elif n > baseline:
            self.add_result(EvaluationResult(
                "Architecture", "ESP abstraction boundary", "FAIL",
                f"Regression: {n} platform-conditional sites (baseline {baseline}). "
                f"New code must use platformXxx() shims or HAS_* board flags from boards.h.",
                details_head,
            ))
        else:
            self.add_result(EvaluationResult(
                "Architecture", "ESP abstraction boundary", "WARN",
                f"{n} platform-conditional sites outside abstraction layer "
                f"(baseline {baseline}, target 0). Lower ESP_ABSTRACTION_BASELINE "
                f"after each remediation tier task (TASK-740..746).",
                details_head,
            ))

    def check_ot_frame_queue_producer_region(self):
        """ADR-123 Phase-1 producer/consumer confinement (TASK-865.5).

        The OT-frame queue has exactly two producer sites: the PIC serial path
        (dispatchOTGWInputLine in OTGW-Core.ino) and the OTDirect path
        (bridgeFrameToParser in OTDirect.ino). Both enqueue via enqueueOTFrame()
        and the single consumer (drainOTFrameQueue) calls processOT() from
        loop(). This gate keeps the seam from drifting:

          1. enqueueOTFrame() CALL sites appear ONLY in the two producer files
             (OTGW-Core.ino, OTDirect.ino). A call anywhere else means a third
             producer slipped in, breaking the single-seam contract seq6 relies on.
          2. The mutex + queue are each created exactly once via
             setupOTConcurrency() (ADR-044 single-point-of-instantiation), called
             from setup().
          3. The OTStateLock RAII helper exists AND processOT() (the writer)
             acquires it in its body — so ALL five processOT call sites (the
             queue consumer plus the four OTDirect synth sites) are covered, not
             just the consumer.
          4. The OTGWSerial frame-INGEST surface (.available()/.read()) is
             confined to the producer file (OTGW-Core.ino / handlePICSerial).

        NOTE on scope: OTGWSerial as a whole is used across the firmware (reset,
        PIC flash, command send, banner detect) and CANNOT be globally confined,
        so the ENQUEUE SYMBOL (enqueueOTFrame) is the primary confinement
        assertion. The "only the PIC task may reference OTGWSerial" rule
        (ADR-123 §Enforcement) lands fully in seq6 (the PIC-task phase); here we
        confine only the ingest READ surface as a partial down-payment.

        NOTE on processOT(): this gate does NOT assert processOT() has a single
        call site. The two named frame producers (dispatchOTGWInputLine,
        bridgeFrameToParser) now enqueue, but four OTDirect command-RESPONSE
        synthesis sites (otDirectBridgeProcessStatus, the stats-line builder,
        synthesizeResponse, otDirectBridgeProcessPRResponse) keep calling
        processOT() directly BY DESIGN — they feed command echoes / PR= responses
        whose state updates must stay synchronous with the command path
        (OTDirect.ino synthesizeResponse comment). Queuing them would defer those
        updates to loop-end and change command-path behaviour. seq6 owns any
        further task-lift ordering. See the TASK-865.5 single-writer-map
        appendix."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ADR-123 OT-Frame Queue Producer Region ==={Colors.ENDC}")

        src_dir = config.FIRMWARE_ROOT
        producer_files = {"OTGW-Core.ino", "OTDirect.ino"}

        # --- (1) enqueueOTFrame() call sites only in producer files ----------
        enqueue_call = re.compile(r'\benqueueOTFrame\s*\(')
        # Declaration in OTGW-Core.h and definition in OTGW-Core.ino are NOT
        # calls; the definition line is "bool enqueueOTFrame(" (return type prefix).
        enqueue_def_or_decl = re.compile(r'\b(?:bool)\s+enqueueOTFrame\s*\(')
        stray_enqueue: List[str] = []
        enqueue_call_count = 0
        for f in collect_firmware_source_files(src_dir):
            try:
                lines = f.read_text(encoding='utf-8', errors='ignore').splitlines()
            except OSError:
                continue
            for i, line in enumerate(lines, 1):
                if not enqueue_call.search(line):
                    continue
                if enqueue_def_or_decl.search(line):
                    continue  # the function definition / forward decl, not a call
                if f.name in producer_files:
                    enqueue_call_count += 1
                else:
                    stray_enqueue.append(f"{f.name}:{i}: {line.strip()[:70]}")

        # --- (2) setupOTConcurrency() created once + called from setup() ------
        core_text = ""
        firmware_text = ""
        try:
            core_text = (src_dir / "OTGW-Core.ino").read_text(encoding='utf-8', errors='ignore')
        except OSError:
            pass
        try:
            firmware_text = (src_dir / "OTGW-firmware.ino").read_text(encoding='utf-8', errors='ignore')
        except OSError:
            pass

        has_setup_def = bool(re.search(r'\bvoid\s+setupOTConcurrency\s*\(', core_text))
        setup_calls = len(re.findall(r'(?<![\w])setupOTConcurrency\s*\(\s*\)', firmware_text))
        queue_create = "platformQueueCreate(" in core_text
        mutex_create = "platformMutexCreate(" in core_text

        # --- (3) OTStateLock RAII helper exists + processOT acquires it -------
        core_h_text = ""
        try:
            core_h_text = (src_dir / "OTGW-Core.h").read_text(encoding='utf-8', errors='ignore')
        except OSError:
            pass
        has_otstatelock = bool(re.search(r'\bstruct\s+OTStateLock\b', core_h_text))
        # The writer side: processOT() must take the lock so ALL five processOT
        # call sites (consumer + the four OTDirect synth sites) are covered. We
        # assert an OTStateLock is constructed in the processOT() body.
        processot_body = ""
        m = re.search(r'void\s+processOT\s*\([^)]*\)\s*\{', core_text)
        if m:
            processot_body = core_text[m.end():m.end() + 1500]  # first ~1500 chars of body
        processot_locks = bool(re.search(r'\bOTStateLock\b', processot_body))

        # --- (4) OTGWSerial frame-INGEST surface confined to the producer file -
        # OTGWSerial is firmware-wide (reset, flash, command-send, banner-detect)
        # and CANNOT be globally confined, but the frame-ingest READ surface
        # (.available()/.read()) belongs only in handlePICSerial() (OTGW-Core.ino).
        # A read/available elsewhere means a second ingest path slipped in.
        ingest_re = re.compile(r'OTGWSerial\s*\.\s*(?:available|read)\s*\(')
        stray_ingest: List[str] = []
        for f in collect_firmware_source_files(src_dir):
            if f.name == "OTGW-Core.ino":
                continue  # producer file: ingest read loop lives here
            if f.suffix in (".h", ".hpp"):
                continue  # headers carry only declarations/comments, no UART drain
            try:
                lines = f.read_text(encoding='utf-8', errors='ignore').splitlines()
            except OSError:
                continue
            for i, line in enumerate(lines, 1):
                # Strip // comments before scanning so prose mentioning the API
                # (e.g. seq6 comments referencing OTGWSerial.available()) is ignored.
                code = _strip_line_comments(line)
                if ingest_re.search(code):
                    stray_ingest.append(f"{f.name}:{i}: {line.strip()[:70]}")

        problems: List[str] = []
        if stray_enqueue:
            problems.append(f"enqueueOTFrame() called outside producer files: {stray_enqueue[:3]}")
        if enqueue_call_count < 2:
            problems.append(f"expected >=2 enqueueOTFrame() call sites in producers, found {enqueue_call_count}")
        if not has_setup_def:
            problems.append("setupOTConcurrency() definition missing in OTGW-Core.ino")
        if not (queue_create and mutex_create):
            problems.append("queue/mutex not created via platformQueueCreate/platformMutexCreate in OTGW-Core.ino")
        if setup_calls != 1:
            problems.append(f"setupOTConcurrency() must be called exactly once from setup(); found {setup_calls}")
        if not has_otstatelock:
            problems.append("OTStateLock RAII helper missing from OTGW-Core.h")
        if not processot_locks:
            problems.append("processOT() body does not acquire OTStateLock (writer side)")
        if stray_ingest:
            problems.append(f"OTGWSerial frame-ingest (.available()/.read()) outside producer file: {stray_ingest[:3]}")

        if problems:
            self.add_result(EvaluationResult(
                "ADR-123", "OT-frame queue producer region", "FAIL",
                "; ".join(problems[:5]),
                "; ".join(stray_enqueue[:5] + stray_ingest[:5])
            ))
        else:
            self.add_result(EvaluationResult(
                "ADR-123", "OT-frame queue producer region", "PASS",
                f"enqueueOTFrame confined to {sorted(producer_files)} "
                f"({enqueue_call_count} call sites); queue+mutex created once; "
                f"processOT acquires OTStateLock (writer side); OTGWSerial ingest "
                f"surface confined to producer; OTStateLock present"
            ))

    def check_pic_uart_task_owns_serial(self):
        """ADR-123 Phase-1 PIC-UART task sole-owner gate (TASK-865.6).

        seq6 lifts the PIC UART byte I/O onto a dedicated FreeRTOS task. The
        invariant: every RUNTIME OTGWSerial byte-I/O call
        (.read/.write/.available/.availableForWrite/.flush/.peek) must live ONLY
        inside the task-owner functions in OTGW-Core.ino:

          picSerialDrainOnce  — the RX/TX pump (task body helper)
          picSerialPumpUpgrade — loop-side drain while the task is parked (flash)
          picSerialFlushRx    — simulation-path UART discard (task parked)

        Everything else that touches OTGWSerial uses CONTROL methods (begin/end/
        resetPic/startUpgrade/firmwareVersion/processorToString/firmwareToString/
        registerXxxCallback) — those are the allowlisted setup / version-readout /
        upgrade / instantiation sites and are NOT byte I/O, so they are out of
        scope here. A byte-I/O call anywhere else means a second UART owner
        slipped in and the FIFO-drain guarantee (no Serial Buffer Overflow under
        load) is broken.

        Also asserts:
          - kMaxLinesPerDrain is gone from handlePICSerial() (the 4-lines/call
            bound is deleted; TASK-671/651 cap removed).
          - the task is created via platformTaskCreatePinned() exactly once, in
            startPICSerialTask(), called once from setup().
          - the task lifecycle is gated on isOTDirectEnabled() (NOT isPICEnabled())
            so banner recovery during a boot-miss still works.
          - (ADR-130, TASK-1175) the function registered with
            registerFirmwareCallback() runs inside OTGWSerial::read() on the task,
            so its body may not touch OTGWState, Debug*, String, MQTT, WebSocket,
            reportOTGWEvent, the watchdog or the command queue; it raises a flag
            that loop() consumes. The upgrade callbacks are out of scope: they
            run loop-side while the task is parked.
        """
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ADR-123 PIC-UART Task Sole-Owner ==={Colors.ENDC}")

        src_dir = config.FIRMWARE_ROOT
        # Runtime byte-I/O methods (NOT control methods like begin/end/resetPic).
        byteio_re = re.compile(
            r'OTGWSerial\s*\.\s*(?:read|write|available|availableForWrite|flush|peek)\s*\(')
        # The only functions allowed to contain runtime byte I/O.
        owner_fns = ("picSerialDrainOnce", "picSerialPumpUpgrade", "picSerialFlushRx")

        core_text = ""
        try:
            core_text = (src_dir / "OTGW-Core.ino").read_text(encoding='utf-8', errors='ignore')
        except OSError:
            pass

        # Compute the [start,end) byte span of each owner function body so we can
        # attribute each byte-I/O call to its enclosing function by offset.
        def _fn_span(text: str, name: str):
            m = re.search(r'(?:static\s+)?\w[\w:*&<> ]*\b' + re.escape(name) + r'\s*\([^;{]*\)\s*\{', text)
            if not m:
                return None
            i = text.index('{', m.start())
            depth = 0
            for j in range(i, len(text)):
                if text[j] == '{':
                    depth += 1
                elif text[j] == '}':
                    depth -= 1
                    if depth == 0:
                        return (m.start(), j + 1)
            return (m.start(), len(text))

        owner_spans = []
        missing_owner = []
        for fn in owner_fns:
            sp = _fn_span(core_text, fn)
            if sp is None:
                missing_owner.append(fn)
            else:
                owner_spans.append(sp)

        def _in_owner(off: int) -> bool:
            return any(s <= off < e for (s, e) in owner_spans)

        # (1) Every byte-I/O call across all firmware files must be inside an
        #     owner function in OTGW-Core.ino.
        stray_byteio: List[str] = []
        byteio_total = 0
        for f in collect_firmware_source_files(src_dir):
            try:
                text = f.read_text(encoding='utf-8', errors='ignore')
            except OSError:
                continue
            for m in byteio_re.finditer(text):
                # ignore matches inside a // line comment or a "string literal"
                # (e.g. the DebugTln(F("... OTGWSerial.available() ...")) banner).
                line_start = text.rfind('\n', 0, m.start()) + 1
                prefix = text[line_start:m.start()]
                if '//' in prefix:
                    continue
                if prefix.count('"') % 2 == 1:   # odd quotes => inside a string
                    continue
                byteio_total += 1
                if f.name == "OTGW-Core.ino" and _in_owner(m.start()):
                    continue
                ln = text.count('\n', 0, m.start()) + 1
                stray_byteio.append(f"{f.name}:{ln}")

        # (2) kMaxLinesPerDrain removed from handlePICSerial() (the actual cap, not
        #     a comment explaining it was removed). Strip // comments first.
        hps = _fn_span(core_text, "handlePICSerial")
        hps_body = core_text[hps[0]:hps[1]] if hps else ""
        hps_code = "\n".join(_strip_line_comments(l) for l in hps_body.splitlines())
        max_lines_in_hps = "kMaxLinesPerDrain" in hps_code

        # (3) task created once via the shim, in startPICSerialTask, called once
        #     from setup().
        firmware_text = ""
        try:
            firmware_text = (src_dir / "OTGW-firmware.ino").read_text(encoding='utf-8', errors='ignore')
        except OSError:
            pass
        has_task_create = "platformTaskCreatePinned(" in core_text
        start_task_def = bool(re.search(r'\bvoid\s+startPICSerialTask\s*\(', core_text))
        start_task_calls = len(re.findall(r'(?<![\w])startPICSerialTask\s*\(\s*\)', firmware_text))

        # (4) lifecycle gated on isOTDirectEnabled(), not isPICEnabled().
        spark = _fn_span(core_text, "picSerialTaskShouldPark")
        spark_body = core_text[spark[0]:spark[1]] if spark else ""
        park_gates_otdirect = "isOTDirectEnabled()" in spark_body

        problems: List[str] = []
        if missing_owner:
            problems.append(f"owner fn(s) not found in OTGW-Core.ino: {missing_owner}")
        if stray_byteio:
            problems.append(f"OTGWSerial byte-I/O outside task-owner fns: {stray_byteio[:5]}")
        if max_lines_in_hps:
            problems.append("kMaxLinesPerDrain still present in handlePICSerial() (RX bound not removed)")
        if not has_task_create:
            problems.append("PIC task not created via platformTaskCreatePinned() in OTGW-Core.ino")
        if not start_task_def:
            problems.append("startPICSerialTask() definition missing in OTGW-Core.ino")
        if start_task_calls != 1:
            problems.append(f"startPICSerialTask() must be called exactly once from setup(); found {start_task_calls}")
        if not park_gates_otdirect:
            problems.append("picSerialTaskShouldPark() must gate on isOTDirectEnabled() (banner-recovery invariant)")

        if problems:
            self.add_result(EvaluationResult(
                "ADR-123", "PIC-UART task sole-owner", "FAIL",
                "; ".join(problems[:5]),
                "; ".join(stray_byteio[:8])
            ))
        else:
            self.add_result(EvaluationResult(
                "ADR-123", "PIC-UART task sole-owner", "PASS",
                f"all {byteio_total} OTGWSerial byte-I/O calls confined to "
                f"{list(owner_fns)} in OTGW-Core.ino; kMaxLinesPerDrain removed from "
                f"handlePICSerial; task created once via platformTaskCreatePinned in "
                f"startPICSerialTask (1 setup() call); park gates on isOTDirectEnabled"
            ))

        # (5) ADR-130 seam (TASK-1175): the registerFirmwareCallback() target runs
        #     inside OTGWSerial::read() on the PIC task and may only raise flags.
        fw_sources: Dict[str, str] = {}
        for pattern in ("*.ino", "*.h", "*.cpp"):
            for f in sorted(src_dir.glob(pattern)):
                if f.name.endswith(".ino.cpp"):
                    continue
                try:
                    fw_sources[f.name] = f.read_text(encoding='utf-8', errors='ignore')
                except OSError:
                    pass
        seam = pic_task_callback_violations(fw_sources)
        if not seam["callbacks"]:
            self.add_result(EvaluationResult(
                "ADR-130", "PIC-task firmware callback seam", "FAIL",
                "no registerFirmwareCallback(<fn>) found; the seam check has nothing to inspect"))
        elif seam["missing"] or seam["violations"]:
            self.add_result(EvaluationResult(
                "ADR-130", "PIC-task firmware callback seam", "FAIL",
                "firmware callback does task-context work (it runs inside OTGWSerial::read() "
                "on the PIC task; raise a flag and apply loop-side)",
                "; ".join((seam["violations"] + [f"definition not found: {m}" for m in seam["missing"]])[:8])))
        else:
            self.add_result(EvaluationResult(
                "ADR-130", "PIC-task firmware callback seam", "PASS",
                f"registered firmware callback(s) {seam['callbacks']} only raise flags"))

    def check_binary_safe_compare(self):
        """INFO: flag every strncmp_P / strstr_P call site. These MUST operate on
        null-terminated text only; running them against binary buffers triggers
        Exception(2) on ESP8266. Use memcmp_P for binary data. See MEMORY.md."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Binary-safe Compare Audit ==={Colors.ENDC}")

        src_dir = config.FIRMWARE_ROOT
        code_files = collect_firmware_source_files(src_dir)

        hits: List[str] = []
        for file in code_files:
            with open(file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            hits.extend(scan_binary_compare_calls(content, file.name))

        if hits:
            self.add_result(EvaluationResult(
                "Coding", "Binary-safe compare audit", "INFO",
                f"Found {len(hits)} strncmp_P/strstr_P call sites; verify each operates on null-terminated text (use memcmp_P for binary)",
                "; ".join(hits[:10])
            ))
        else:
            self.add_result(EvaluationResult(
                "Coding", "Binary-safe compare audit", "PASS",
                "No strncmp_P / strstr_P call sites found"
            ))

    def check_otdirect_25238_bridge(self):
        """Regression gate for the ESP32/OTDirect 25238 bridge wiring.

        The bug class here is structural: the socket loop can exist, but if the
        cooperative service call or the no-PIC bridge ownership moves, the code
        still compiles while the bridge silently stops working. This check keeps
        the ownership split explicit and anchored to the current code layout."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== OTDirect 25238 Bridge Audit ==={Colors.ENDC}")

        handle_debug = config.FIRMWARE_ROOT / "handleDebug.ino"
        firmware = config.FIRMWARE_ROOT / "OTGW-firmware.ino"
        otdirect = config.FIRMWARE_ROOT / "OTDirect.ino"

        try:
            handle_debug_text = handle_debug.read_text(encoding='utf-8', errors='ignore')
            firmware_text = firmware.read_text(encoding='utf-8', errors='ignore')
            otdirect_text = otdirect.read_text(encoding='utf-8', errors='ignore')
        except OSError as exc:
            self.add_result(EvaluationResult(
                "Coding", "OTDirect 25238 bridge audit", "WARN",
                f"Could not read bridge source files: {exc}"
            ))
            return

        checks = otdirect_25238_bridge_regressions(handle_debug_text, firmware_text, otdirect_text)
        missing = [name for name, ok in checks.items() if not ok]

        if missing:
            details = []
            if "service_loop" in missing:
                details.append("OTGWstream must keep a cooperative service call from firmware/background code.")
            if "inbound_bridge" in missing:
                details.append("OTDirect.ino must own the no-PIC inbound TCP bridge and keep the OTGWstream read->sendPICSerial path.")
            if "outbound_fanout" in missing:
                details.append("OTDirect.ino must keep fanout from bridgeFrameToParser()/synthesizeResponse() back to OTGWstream.")
            if "short_error_fanout" in missing:
                details.append("OTDirect short PIC-style rejection statuses must fan out to OTGWstream before processOT().")
            if "pr_response_fanout" in missing:
                details.append("OTDirect synthesized PR= responses must fan out to OTGWstream before processOT().")
            if "ownership_split" in missing:
                details.append("The split must remain: core/network services the socket, OTDirect owns the no-PIC bridge behavior.")

            self.add_result(EvaluationResult(
                "Coding", "OTDirect 25238 bridge audit", "INFO",
                f"{len(missing)}/6 bridge regressions detected",
                " ".join(details)
            ))
        else:
            self.add_result(EvaluationResult(
                "Coding", "OTDirect 25238 bridge audit", "PASS",
                "OTGWstream service, OTDirect inbound bridge, outbound fanout, short status fanout, and PR response fanout are wired to the current ownership split"
            ))

    # ===== ADR-080 GATES =====

    def check_adr_gates(self):
        """ADR-080: Accepted ADRs must reference an automated gate OR carry a
        classification label (structural / historical / policy / guideline-level /
        meta-level). Without either, a binding-on-paper rule drifts unchecked --
        exactly the pattern that ADR-004 demonstrated before this check existed."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== ADR Gate Audit (ADR-080) ==={Colors.ENDC}")

        adr_dir = self.project_dir / "docs" / "adr"
        if not adr_dir.exists():
            self.add_result(EvaluationResult(
                "ADR", "ADR directory", "INFO",
                "docs/adr/ not found -- skipping ADR gate audit"
            ))
            return

        gaps: List[str] = []
        audited = 0
        for adr in sorted(adr_dir.glob("ADR-*.md")):
            try:
                text = adr.read_text(encoding='utf-8', errors='ignore')
            except OSError:
                continue
            if not adr_is_accepted(text):
                continue
            audited += 1
            if not adr_has_gate_or_label(text):
                gaps.append(adr.name)

        if gaps:
            self.add_result(EvaluationResult(
                "ADR", "ADR gate audit", "INFO",
                f"{len(gaps)}/{audited} Accepted ADRs lack both a gate reference "
                f"and a classification label (ADR-080)",
                "; ".join(gaps[:10])
            ))
        else:
            self.add_result(EvaluationResult(
                "ADR", "ADR gate audit", "PASS",
                f"All {audited} Accepted ADRs reference a gate or carry a classification label"
            ))

    def check_backlog_hygiene(self):
        """AC Deviation Protocol: Done tasks with unchecked ACs must reference a
        deviation, deferral, follow-up, or out-of-scope note. Otherwise the task
        is a silent partial Done -- the drift the protocol was written to prevent."""
        print(f"\n{Colors.BOLD}{Colors.OKBLUE}=== Backlog Hygiene (AC Deviation Protocol) ==={Colors.ENDC}")

        tasks_dir = self.project_dir / "backlog" / "tasks"
        if not tasks_dir.exists():
            self.add_result(EvaluationResult(
                "Backlog", "Backlog directory", "INFO",
                "backlog/tasks/ not found -- skipping hygiene check"
            ))
            return

        silent_partials: List[str] = []
        audited = 0
        for task in sorted(tasks_dir.glob("task-*.md")):
            try:
                text = task.read_text(encoding='utf-8', errors='ignore')
            except OSError:
                continue
            if task_status(text) != 'Done':
                continue
            audited += 1
            if task_unchecked_ac_count(text) == 0:
                continue
            if task_has_deviation_note(text):
                continue
            # Extract task id for a compact report
            short = task.name.split(' - ', 1)[0]
            silent_partials.append(short)

        if silent_partials:
            self.add_result(EvaluationResult(
                "Backlog", "AC Deviation Protocol", "INFO",
                f"{len(silent_partials)}/{audited} Done tasks have unchecked ACs without a deviation note",
                "; ".join(silent_partials[:10])
            ))
        else:
            self.add_result(EvaluationResult(
                "Backlog", "AC Deviation Protocol", "PASS",
                f"All {audited} Done tasks either have every AC checked or document the deviation"
            ))

    # ===== MAIN EVALUATION =====

    def evaluate_all(self, quick: bool = False):
        """Run all evaluations"""
        self.quick = quick
        print(f"\n{Colors.BOLD}{Colors.HEADER}{'='*60}{Colors.ENDC}")
        print(f"{Colors.BOLD}{Colors.HEADER}OTGW-firmware Workspace Evaluation{Colors.ENDC}")
        print(f"{Colors.BOLD}{Colors.HEADER}{'='*60}{Colors.ENDC}")
        print(f"{Colors.OKCYAN}Project: {self.project_dir}{Colors.ENDC}")
        print(f"{Colors.OKCYAN}Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{Colors.ENDC}\n")
        
        # Essential checks (always run)
        self.check_code_structure()
        self.check_build_system()
        self.check_version_info()
        self.check_host_cxx_tests()                   # TASK-3538
        self.check_progmem_compliance()
        self.check_no_arduinojson()
        self.check_binary_safe_compare()
        self.check_esp_abstraction_boundary()       # ESP abstraction guardrail (TASK-739)
        self.check_ot_frame_queue_producer_region()  # ADR-123 Phase-1 producer/consumer seam (TASK-865.5)
        self.check_pic_uart_task_owns_serial()       # ADR-123 Phase-1 PIC-UART task sole-owner (TASK-865.6)
        self.check_otdirect_25238_bridge()
        self.check_adr102_otbus_liveness_topic()     # ADR-102 CI gate (TASK-623)
        self.check_no_core_log_calls()               # ADR-389 gate (TASK-3799)
        self.check_sat_publishes_use_helpers()       # ADR-111 CI gate (TASK-722)
        self.check_adr_gates()
        self.check_backlog_hygiene()
        self.check_time_boundary_single_caller()      # ADR-086 CI gate (originally ADR-064, TASK-350)
        self.check_discovery_counter_instrumented()   # ADR-062 CI gate (TASK-364)
        self.check_publishedtopic_counter_reset()     # ADR-062 CI gate (TASK-364)
        self.check_ha_sensor_index_consistency()      # HA discovery gate (TASK-392)
        self.check_ha_binsensor_index_consistency()   # HA discovery gate (binary sensors)
        self.check_json_buffer_arithmetic()           # TASK-352/368
        self.check_no_settings_state_snapshots()      # ESP8266 memory audit PR #644 Trim 1 gate
        self.check_dispatch_tables_progmem()          # ESP8266 memory audit PR #644 Trim 2 gate
        self.check_status_burst_cooldown_bound()      # TASK-353/368
        self.check_mqtt_pacer_wiring()                # ADR-265, TASK-2949.6
        self.check_mqtt_pace_single_owner()           # ADR-265 step 5, TASK-2949.10

        self.check_sat_reference_snapshot()           # TASK-3040
        self.check_status_publishers_wrap_burst()     # TASK-347/354/368, ADR-088 sub-rule 1
        self.check_drip_consults_deferred()           # TASK-426, ADR-088 sub-rule 3
        self.check_design_system_drift()              # TASK-470, ADR-091 FAIL gate (TASK-480 grace complete)
        self.check_ps_summary_master_topic_gate()     # ADR-066 amendment / TASK-483
        self.check_adr_references_resolve()           # TASK-355/368
        self.check_non_ot_discovery_single_source()   # TASK-1037, ADR-171
        self.check_discovery_autoheal_shape()         # TASK-1037, ADR-170
        self.check_api_rate_limit_alias_coverage()    # TASK-1037, ADR-172
        self.check_poll_window_coupling()             # TASK-1037, ADR-172/173
        self.check_webserver_listener_retry()         # TASK-1130
        self.check_settings_writer_separator()        # TASK-1242/1244
        self.check_generated_headers_current()        # TASK-3638

        if not quick:
            # Detailed checks
            self.check_coding_standards()
            self.check_memory_usage()
            self.check_dependencies()
            self.check_documentation()
            self.check_security()
            self.check_git_repository()
            self.check_filesystem_data()
            self.check_stack_safety()

    def print_summary(self):
        """Print evaluation summary"""
        print(f"\n{Colors.BOLD}{Colors.HEADER}{'='*60}{Colors.ENDC}")
        print(f"{Colors.BOLD}{Colors.HEADER}Evaluation Summary{Colors.ENDC}")
        print(f"{Colors.BOLD}{Colors.HEADER}{'='*60}{Colors.ENDC}\n")
        
        total = len(self.results)
        pass_count = self.stats.get("PASS", 0)
        warn_count = self.stats.get("WARN", 0)
        fail_count = self.stats.get("FAIL", 0)
        info_count = self.stats.get("INFO", 0)
        
        print(f"Total Checks: {total}")
        print(f"{Colors.OKGREEN}✓ Passed: {pass_count}{Colors.ENDC}")
        print(f"{Colors.WARNING}⚠ Warnings: {warn_count}{Colors.ENDC}")
        print(f"{Colors.FAIL}✗ Failed: {fail_count}{Colors.ENDC}")
        print(f"{Colors.OKCYAN}ℹ Info: {info_count}{Colors.ENDC}")
        
        # Calculate health score
        if total > 0:
            health_score = ((pass_count + info_count) / total) * 100
            health_color = Colors.OKGREEN if health_score >= 80 else Colors.WARNING if health_score >= 60 else Colors.FAIL
            print(f"\n{Colors.BOLD}Health Score: {health_color}{health_score:.1f}%{Colors.ENDC}")
        
        # Exit code based on failures
        if fail_count > 0:
            return 1
        elif warn_count > 5:
            return 2
        return 0

    def generate_report(self, output_file: Path):
        """Generate detailed JSON report"""
        report: Dict[str, Any] = {
            "timestamp": datetime.now().isoformat(),
            "project_dir": str(self.project_dir),
            "summary": {
                "total": len(self.results),
                "passed": self.stats.get("PASS", 0),
                "warnings": self.stats.get("WARN", 0),
                "failed": self.stats.get("FAIL", 0),
                "info": self.stats.get("INFO", 0)
            },
            "results": []
        }
        
        for result in self.results:
            report["results"].append({
                "category": result.category,
                "name": result.name,
                "status": result.status,
                "message": result.message,
                "details": result.details,
                "timestamp": result.timestamp.isoformat()
            })
        
        with open(output_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\n{Colors.OKGREEN}Report saved to: {output_file}{Colors.ENDC}")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="OTGW-firmware Workspace Evaluation Framework",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Quick evaluation (essential checks only)"
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Generate detailed JSON report"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="evaluation-report.json",
        help="Output file for report (default: evaluation-report.json)"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Verbose output (show all checks)"
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable colored output"
    )
    
    args = parser.parse_args()
    
    if args.no_color:
        Colors.disable()
    
    # Get project directory
    project_dir = Path(__file__).parent.resolve()
    
    # Run evaluation
    evaluator = WorkspaceEvaluator(project_dir, verbose=args.verbose)
    evaluator.evaluate_all(quick=args.quick)
    
    # Print summary
    exit_code = evaluator.print_summary()
    
    # Generate report if requested
    if args.report:
        output_path = project_dir / args.output
        evaluator.generate_report(output_path)
    
    return exit_code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print(f"\n{Colors.WARNING}Evaluation interrupted by user{Colors.ENDC}")
        sys.exit(130)
    except Exception as e:
        print(f"\n{Colors.FAIL}Error: {e}{Colors.ENDC}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
