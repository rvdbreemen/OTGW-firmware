#!/usr/bin/env python3
"""Search the project's Markdown registers and print whole records, not lines.

Deterministic: standard library only, no network, no model, stable ordering.

    python scripts/register_search.py relay timeout             # all words, any order, any case
    python scripts/register_search.py --entry 412 --full        # one SAT entry (also Q-ids, K-ids)
    python scripts/register_search.py --task TASK-123           # records naming exactly that task
    python scripts/register_search.py --date 2026-11 boiler     # date or date prefix
    python scripts/register_search.py -r sat -r questions word  # only these registers
    python scripts/register_search.py --list                    # registers, files, record counts

Registers (-r):
    sat         docs/sat/decisions/sergeant-d-corrections.md       one record per "## N." entry
    questions   docs/sat/decisions/open-questions.md               one per table row, one per section
    answers     <comms>/robert_dm_answers_*.md, robert_answers_*.md
    asks        <comms>/open_asks_robert.md
    tasks       <comms>/task_numbers.md
    knowledge   <comms>/otgw_knowledge_ledger.md                   one per "### K-NNN"
    directives  docs/process/directive-changelog.md

A record is a bullet (with its nested lines), a table row, a paragraph, or a whole heading section.
A section is split only when bullets or rows are at least half of its lines, and never when its
heading starts with a Q-, K-, QD- or Conf- id.

The document title (the single "#" heading) is not searched; for a table row of the question queue only
the row itself is.

Ranking: query words in the heading, then query words found as whole words, then newer date, then
register order, file name and line.

SAT supersede marks come from replacements() in sat_corrections_index.py, applied to the heading and
the body of later entries. "In part" means that the rest of the older entry can still stand. "Named by later entries" lists other references. No mark
does NOT prove that an entry is still in force: wording such as "narrows entry N" is not read as
superseding. Read the later entries that name it. The mark is a text match, so it can also be wrong
the other way. Check the later entry before relying on it.

Dates: --date matches any ISO date in the record and the date of its nearest dated heading (SAT: the
date the index takes). Shown and sorted on: a date at the start of the record, else the heading's,
else the latest in the text. The title date of the asks and tasks lists is not used. A file name date
is shown as "file ...", and --date does not match on it.

Roots: <repo>/docs/sat/decisions (--decisions or OTGW_DECISIONS_DIR) and
<repo>/../OTGW-field-data/_comms (--comms or OTGW_COMMS_DIR). If the private submodule is not checked
out, point --decisions at a checkout that has it.

Exit code: 0 hits, 1 no hits, 2 usage error or nothing could be searched.
"""
import argparse
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sat_corrections_index as sci  # noqa: E402
from sat_open_questions import BEGIN, END  # noqa: E402

# name, base directory, file patterns
REGISTERS = (
    ("sat", "decisions", ("sergeant-d-corrections.md",)),
    ("questions", "decisions", ("open-questions.md",)),
    ("answers", "comms", ("robert_dm_answers_*.md", "robert_answers_*.md")),
    ("asks", "comms", ("open_asks_robert.md",)),
    ("tasks", "comms", ("task_numbers.md",)),
    ("knowledge", "comms", ("otgw_knowledge_ledger.md",)),
    ("directives", "repo", ("docs/process/directive-changelog.md",)),
)
NAMES = [name for name, _, _ in REGISTERS]

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
ITEM = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
SEPARATOR = re.compile(r"^\|[\s:|-]+\|?\s*$")
RECORD_ID = re.compile(r"^((?:QD|Q|K|Conf)-?\d[\w.-]*|(?:Q|Conf|QD|Plan)-[A-Z0-9][\w.-]*)")
ISO_DATE = re.compile(r"(?<!\d)20\d\d-\d\d-\d\d(?!\d)")
TASK_LIST = re.compile(r"(?i)\bTASK-(\d+(?:\.\d+)?)((?:\s*(?:,|/|\+|&|\band\b|\ben\b)\s*\d{3,4}(?:\.\d+)?(?![\d:-]))*)")
TASK_NUMBER = re.compile(r"\d+(?:\.\d+)?")
BARE_TASK = re.compile(r"(?<![\w.:#-])(\d{4}(?:\.\d+)?)(?![\w:-]|\.\d)")
ENTRY_REF = re.compile(r"(?i)\bentr(?:y|ies)\s+(\d[\d,\s and-]*)")
SNIPPET = 160


class Record:
    def __init__(self, register, path, line, heading, text, rid="", dates=(), title="", scope=None, date=""):
        self.register, self.path, self.line = register, path, line
        self.heading, self.text, self.rid, self.title = heading, text, rid, title
        self.scope = heading if scope is None else scope  # the part of the headings that is searched
        self.dates = list(dates)                          # every date --date matches
        self.date = date or max(self.dates, default="")   # the one shown and sorted on
        self.superseded_by, self.replaced_in_part_by, self.named_by = [], [], []
        self.source = ""

    def haystack(self):
        return (self.scope + "\n" + self.text).lower()

    def tasks(self):
        found = set()
        text = self.scope + "\n" + self.text
        for m in TASK_LIST.finditer(text):
            found.add(m.group(1))
            found.update(TASK_NUMBER.findall(m.group(2)))
        if self.register == "tasks":
            found.update(BARE_TASK.findall(text))
        return found


def read(path):
    return path.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")


# --- SAT register -------------------------------------------------------------------------------

def referenced(pattern, text, below):
    """Entry numbers lower than `below` that `pattern` names. Dates are removed first: sci.numbers
    would read the day of a date behind an entry number as another entry."""
    text = ISO_DATE.sub(" ", text)
    return {n for m in pattern.finditer(text) for n in sci.numbers(m.group(1)) if 0 < n < below}


def parse_sat(path):
    text = read(path)
    lines, line, done = [], 1, 0
    for m in sci.HEAD.finditer(text):
        line, done = line + text.count("\n", done, m.start()), m.start()
        lines.append(line)
    records, by_id, meta = [], {}, {}
    previous = None
    entries = list(sci.entries(text))
    for line, (num, title, body) in zip(lines, entries):
        info = sci.classify(num, title, body, previous, meta)
        previous = meta[num] = info
        record = Record("sat", path, line, title, body.strip("\n"), str(num),
                        [info["date"]] if info["date"] else [], title, scope=title)
        record.source = info["source"]
        records.append(record)
        by_id[num] = record
    for num, title, body in entries:
        replaced, in_part = sci.replacements(title, body, num)
        named = referenced(ENTRY_REF, title, num) | referenced(ENTRY_REF, body, num)
        for target in sorted({*replaced, *named}):
            if target in by_id:
                old = by_id[target]
                bucket = (old.replaced_in_part_by if target in in_part
                          else old.superseded_by if target in replaced else old.named_by)
                bucket.append(num)
    return records


# --- other registers ----------------------------------------------------------------------------

def sections(text):
    """Yield (stack of (line, level, title), [(line, text)]) for every heading section."""
    stack, body, fenced, skipping = [], [], False, False
    for number, line in enumerate(text.split("\n"), 1):
        if line.strip() == BEGIN:
            skipping = True
        if skipping:
            skipping = line.strip() != END
            continue
        if line.lstrip().startswith("```"):
            fenced = not fenced
        m = None if fenced else HEADING.match(line)
        if not m:
            body.append((number, line))
            continue
        level = len(m.group(1))
        childless = not any(t.strip() for _, t in body) and stack and level <= stack[-1][1]
        if body or childless:
            yield list(stack), body, childless
        stack = [h for h in stack if h[1] < level] + [(number, level, m.group(2).strip())]
        body = []
    yield list(stack), body, bool(stack) and not any(t.strip() for _, t in body)


def units(body):
    """Split a section into (kind, [(line, text)]); kind is item, row or para."""
    out, current, kind, blank, fenced, table = [], [], None, False, False, False

    def close():
        nonlocal current, kind
        if current:
            out.append((kind, current))
        current, kind = [], None

    for index, (number, line) in enumerate(body):
        if not line.strip():
            blank = True
            table = False
            if current:
                current.append((number, line))
            continue
        fence = line.lstrip().startswith("```")
        inside = fenced or fence
        if fence:
            fenced = not fenced
        if not inside and line.startswith("|"):
            close()
            following = body[index + 1][1] if index + 1 < len(body) else ""
            if not table and SEPARATOR.match(following):
                pass  # header row
            elif not SEPARATOR.match(line):
                out.append(("row", [(number, line)]))
            table = True
        elif not inside and ITEM.match(line):
            close()
            current, kind, table = [(number, line)], "item", False
        elif current and (inside or line[0] in " \t" or not blank):
            current.append((number, line))
        else:
            close()
            current, kind, table = [(number, line)], "para", False
        blank = False
    close()
    return out


def join(lines):
    return "\n".join(t for _, t in lines).strip("\n")


def heading_dates(stack, path):
    year = ISO_DATE.search(path.name)
    for _, _, title in reversed(stack):
        found = ISO_DATE.findall(title)
        if found:
            return found
        m = re.search(r"\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b", title)
        if m and year:
            month = "JanFebMarAprMayJunJulAugSepOctNovDec".index(m.group(2)) // 3 + 1
            return [f"{year.group()[:4]}-{month:02d}-{int(m.group(1)):02d}"]
    return []


def parse_markdown(register, path):
    records = []
    for stack, body, childless in sections(read(path)):
        heading = " > ".join(t for _, _, t in stack)
        leaf = stack[-1][2] if stack else ""
        own_id = RECORD_ID.match(leaf)
        filled = [(n, t) for n, t in body if t.strip() and t.strip() != "---"]
        if not filled and not childless:
            continue
        parts = units(body)
        listed = sum(1 for kind, lines in parts if kind != "para" for _, t in lines if t.strip())
        if own_id or not filled or listed * 2 < len(filled):
            line = stack[-1][0] if stack else filled[0][0]
            chunks = [("section", line, join(body))]
        else:
            chunks = [(kind, lines[0][0], join(lines)) for kind, lines in parts if join(lines) != "---"]
        for kind, line, text in chunks:
            rid = own_id.group(1).rstrip(".") if own_id else ""
            title = leaf
            if kind == "row":
                first = text.strip().strip("|").split("|")[0].strip()
                m = RECORD_ID.match(first)
                rid = m.group(1) if m else rid
                title = (leaf + " / " if leaf else "") + first
            below = [h for h in stack if h[1] > 1]  # the document title would match every record
            scope = "" if register == "questions" and kind == "row" else " > ".join(t for _, _, t in below)
            # These two files are rolling lists: the date in their title is the last refresh, not the line's.
            headed = heading_dates(below if register in ("asks", "tasks") else stack, path)
            written = ISO_DATE.findall(text)
            leading = ISO_DATE.search(text[:40])
            date = leading.group() if leading else max(headed or written, default="")
            records.append(Record(register, path, line, heading, text, rid, written + headed,
                                  title or path.name, scope, date))
    return records


# --- loading and searching ----------------------------------------------------------------------

def load(roots, wanted):
    """Return ({register: records}, [messages about registers that were not found])."""
    found, missing = {}, []
    for name, base, patterns in REGISTERS:
        if name not in wanted:
            continue
        root = roots[base]
        files = sorted({p for pattern in patterns for p in root.glob(pattern) if p.is_file()})
        if not files:
            hint = " (private submodule not checked out? use --decisions)" if base == "decisions" else ""
            missing.append(f"not searched: {name}: no {' or '.join(patterns)} under {root}{hint}")
            continue
        found[name] = [r for p in files for r in (parse_sat(p) if name == "sat" else parse_markdown(name, p))]
    return found, missing


def whole_word(word, text):
    return re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text) is not None


def search(records, words, any_word=False, entry=None, task=None, date=None):
    words = [w.lower() for w in words]
    hits = []
    for r in records:
        hay = r.haystack()
        if words and not (any if any_word else all)(w in hay for w in words):
            continue
        if entry and r.rid.lower() != entry:
            continue
        if task and task not in r.tasks():
            continue
        if date and not any(d.startswith(date) for d in r.dates):
            continue
        head = r.scope.lower()
        hits.append((sum(w in head for w in words), sum(whole_word(w, hay) for w in words), r))
    hits.sort(key=lambda h: (h[2].path.name, h[2].line))
    hits.sort(key=lambda h: NAMES.index(h[2].register))
    hits.sort(key=lambda h: h[2].date, reverse=True)
    hits.sort(key=lambda h: (-h[0], -h[1]))
    return [r for _, _, r in hits]


def snippet(record, words):
    flat = " ".join(record.text.split())
    low = flat.lower()
    positions = [low.find(w.lower()) for w in words if w.lower() in low]
    start = max(0, min(positions) - SNIPPET // 3) if positions else 0
    cut = flat[start:start + SNIPPET]
    return ("..." if start else "") + cut + ("..." if start + SNIPPET < len(flat) else "")


def render(record, words, full):
    name = f"#{record.rid}" if record.register == "sat" else record.rid
    date = record.date
    if not date:
        m = ISO_DATE.search(record.path.name)
        date = f"file {m.group()}" if m else "no date"
    head = " ".join(x for x in (f"[{record.register}]", name, date, record.source) if x)
    if record.superseded_by:
        head += "  ** CORRECTED/SUPERSEDED by entry " + ", ".join(map(str, record.superseded_by)) + " **"
    if record.replaced_in_part_by:
        head += "  ** CHANGED OR CORRECTED IN PART by entry " + ", ".join(map(str, record.replaced_in_part_by)) + " **"
    title = " ".join(record.title.split())
    where = f"{record.path.name}:{record.line}"
    if record.named_by and not full:
        where += f", named by {len(record.named_by)} later"
    out = [f"{head}  {title if full or len(title) <= 80 else title[:80] + '...'}  ({where})"]
    if full:
        out.append(f"  file: {record.path.as_posix()}")
        if record.named_by:
            out.append("  named by later entries: " + ", ".join(map(str, record.named_by)))
        if record.register != "sat" and record.heading:
            out.append(f"  in: {record.heading}")
        out += ["", record.text, ""]
    else:
        out.append("  " + snippet(record, words))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="*", help="words that must all occur (case-insensitive substrings)")
    ap.add_argument("--any", action="store_true", help="one of the words is enough")
    ap.add_argument("--entry", help="SAT entry number, or a Q-/K-id")
    ap.add_argument("--task", help="TASK-123 or 123; subtasks and longer numbers do not match")
    ap.add_argument("--date", help="YYYY-MM-DD or a prefix")
    ap.add_argument("-r", "--register", action="append", choices=NAMES, help="repeatable")
    ap.add_argument("-n", "--limit", type=int, default=10, help="hits to show, 0 is all (default 10)")
    ap.add_argument("--full", action="store_true", help="print whole records")
    ap.add_argument("--list", action="store_true", help="show registers and record counts")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--decisions", type=Path, help="directory of the SAT registers")
    ap.add_argument("--comms", type=Path, help="directory of the local answer registers")
    a = ap.parse_args(argv)
    if not (a.words or a.entry or a.task or a.date or a.list):
        ap.error("give words, --entry, --task, --date or --list")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    repo = a.repo.resolve()
    roots = {
        "repo": repo,
        "decisions": a.decisions or Path(os.environ.get("OTGW_DECISIONS_DIR") or repo / "docs" / "sat" / "decisions"),
        "comms": a.comms or Path(os.environ.get("OTGW_COMMS_DIR") or repo.parent / "OTGW-field-data" / "_comms"),
    }
    found, missing = load(roots, a.register or NAMES)
    for message in missing:
        print(message, file=sys.stderr)
    if not found:
        return 2
    if a.list:
        for name, records in found.items():
            files = sorted({r.path.as_posix() for r in records})
            print(f"{name}: {len(records)} records in {len(files)} file(s)")
            for f in files:
                print(f"  {f}")
        return 0

    entry = a.entry.lstrip("#").lower() if a.entry else None
    task = re.sub(r"(?i)^task-", "", a.task) if a.task else None
    hits = search([r for records in found.values() for r in records], a.words, a.any, entry, task, a.date)
    shown = hits[:a.limit] if a.limit > 0 else hits
    for record in shown:
        print(render(record, a.words, a.full))
    print(f"{len(hits)} hit(s), showing {len(shown)}")
    return 0 if hits else 1


if __name__ == "__main__":
    sys.exit(main())
