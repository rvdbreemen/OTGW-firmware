#!/usr/bin/env python3
"""Build the machine-readable index of docs/sat/decisions/sergeant-d-corrections.md (TASK-1630).

The register's entries are immutable, so their metadata lives next to them in
docs/sat/decisions/sergeant-d-corrections.index.json, one record per entry. Every field is taken
from what the entry itself states; nothing is guessed:

  id                  entry number from the "## N." heading
  title               heading text
  date                last YYYY-MM-DD in the heading, else the first one on the Source line
  source              first the trailing "(...)" tag of the heading: Sergeant D -> "sergeant-d",
                      maintainer -> "maintainer", our reading / our finding / interpretation /
                      not his words / fact check -> "port-team" (our own reading, not his words).
                      Then the Source line: Robert -> maintainer; sergeantd, #alpha-testing,
                      #dev-sat-mqtt or "HH:MM UTC, message" -> sergeant-d; "no new statement" or
                      coordinator -> port-team; "same message (as entry N)" -> that entry's source.
                      "unknown" otherwise
  kind                "decision" (heading tag says decision), "interpretation" (our own reading),
                      "answer" (Source line is an answer or a reply to a queued question),
                      "correction" (heading says correct...), else "unclassified"
  discord_link        first discord.com/channels URL in the entry, else null
  supersedes          entries this one names, in its heading or its text, as corrected/changed/replaced/
                      superseded/overridden. "Refines", "narrows", "amends" and "follows" are not read
                      as a replacement
  supersedes_in_part  those of them that it replaces only in part: for one case, one point, one rule, a
                      "changes" or "corrects entry N", or a correction of how an entry was recorded.
                      Read both: the rest of the older entry can still stand
  tasks               TASK ids named in the entry
  confirmed_by_entry  the later entry whose heading says it confirms this one, else null

    python scripts/sat_corrections_index.py            # print a summary
    python scripts/sat_corrections_index.py --update   # rewrite the index file
    python scripts/sat_corrections_index.py --check    # exit 1 when the index is stale

Run --update after adding an entry to the register.
To search the register and the answer registers: python scripts/register_search.py --help
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTER = ROOT / "docs" / "sat" / "decisions" / "sergeant-d-corrections.md"
INDEX = ROOT / "docs" / "sat" / "decisions" / "sergeant-d-corrections.index.json"
HEAD = re.compile(r"^## (\d+)\.\s+(.*)$", re.M)
DATE = re.compile(r"\b(20\d\d-\d\d-\d\d)\b")
LINK = re.compile(r"https://discord\.com/channels/[\d/]+")
TASK = re.compile(r"\bTASK-\d+(?:\.\d+)?\b")
# A list of entry numbers: "5", "257-264", "105 to 107", "44/237", "96, 101 and 104".
NUMS = r"\d+(?:\s*(?:-|/|,\s*and\b|,|\band\b|\bto\b)\s*\d+)*"
ENTRY = r"\bentr(?:y|ies)\s+(?P<nums>" + NUMS + r")\b"
# "changes entry 5", "supersedes the 60 s rule of entry 5", "supersedes his answer of DATE (entry 5)"
ACTIVE = re.compile(r"(?i)\b(?P<verb>corrects|changes|replaces|supersedes|overrides|overrules|reverses)\s+"
                    r"(?P<what>(?:(?!\bentr(?:y|ies)\b)[^;:,()]){0,80}?)\(?" + ENTRY)
# "Correction of our own record in entry 5", "Time correction for entry 5", "Erratum (ours) to entry 5"
ERRATUM = re.compile(r"(?i)\b(?:correction|erratum)\s+(?:\([^()]*\)\s+)?(?:of|to|for)\s+"
                     r"(?P<what>(?:(?!\bentr(?:y|ies)\b)[^;:,()]){0,80}?)" + ENTRY)
# "the second part of entry 5 is replaced by entry 30", "Entry 5 corrected"
PASSIVE = re.compile(r"(?i)(?P<what>\bof\s+)?" + ENTRY + r"\s+(?:\([^()]*\)\s+)?(?:(?:is|are|was|were)\s+)?"
                     r"(?P<verb>corrected|replaced|superseded|changed|overruled)\b")
# In the text of an entry only this plain form counts: it argues about other entries too often for the wider ones.
SUPERSEDES = re.compile(r"(?i)\b(?P<verb>corrects|changes|replaces|supersedes|overrides)\s+" + ENTRY)
# What follows the numbers when only a part or one case is meant.
PART_AFTER = re.compile(r"(?i)\s*(?:'s\b|for\b|only\b|point\b|partly\b|in part\b|as we\b|on\b|as far as\b)")
# "it does not decide whether it replaces entry 25", "no later entry changes entry 5"
NOT_SAID = re.compile(r"(?i)\b(?:whether|not|no later entry)\s+(?:\w+\s+){0,2}$")
CONFIRMS = re.compile(r"(?i)\bconfirms\b.*?" + ENTRY)


def without_dates(text):
    """A date after an entry number ("entry 5, 2026-11-04") must not be read as more numbers."""
    return DATE.sub("DATE", text)


def numbers(text):
    """'257-264' -> 257..264; '96, 101 and 104' -> [96, 101, 104]."""
    out = []
    for m in re.finditer(r"(\d+)\s*(?:-|\bto\b)\s*(\d+)|(\d+)", text):
        if m.group(1):
            out.extend(range(int(m.group(1)), int(m.group(2)) + 1))
        else:
            out.append(int(m.group(3)))
    return out


def is_change(m):
    """"Changes" and "corrects" alter an entry; often most of it stands, so they never mark the whole of it."""
    return m.groupdict().get("verb", "").lower() in ("changes", "changed", "corrects", "corrected")


def replacements(title, body, num):
    """(entries that this one replaces or corrects, those of them it replaces only in part).

    The heading decides whether it is in part; the text decides for an entry the heading does not name."""
    title, body = without_dates(title), without_dates(body)
    found, part = {}, set()
    for m in [*ACTIVE.finditer(title), *PASSIVE.finditer(title), *ERRATUM.finditer(title)]:
        qualified = (m.re is ERRATUM or is_change(m) or PART_AFTER.match(title, m.end())
                     or (m["what"] or "").strip().lower() not in ("", "maintainer", "our", "our own"))
        for n in numbers(m["nums"]):
            found[n] = True
            if qualified:
                part.add(n)
    in_text = {}
    for m in SUPERSEDES.finditer(body):
        if NOT_SAID.search(body, max(0, m.start() - 60), m.start()):
            continue
        for n in numbers(m["nums"]):
            in_text[n] = in_text.get(n, True) and bool(is_change(m) or PART_AFTER.match(body, m.end()))
    part |= {n for n, qualified in in_text.items() if qualified and n not in found}
    every = {n for n in {*found, *in_text} if n != num}
    return sorted(every), sorted(part & every)


def entries(text):
    heads = list(HEAD.finditer(text))
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        yield int(h.group(1)), h.group(2).strip(), text[h.end():end]


def source_line(body):
    m = re.search(r"^\*\*Source:?\*\*:?\s*(.*)$", body, re.M)
    return m.group(1).strip() if m else ""


OWN_WORDS = re.compile(r"(?i)\b(our reading|our finding|our interpretation|interpretation|not his words|fact check)\b")


def heading_tag(title):
    """The trailing '(...)' of a heading, e.g. 'Sergeant D, 2026-11-04' or 'maintainer decision, ...'."""
    m = re.search(r"\(([^()]*)\)\s*$", title)
    return m.group(1) if m else ""


def source_of(title, src, previous, by_id):
    tag = heading_tag(title).lower()
    if "sergeant d" in tag:
        return "sergeant-d"
    if "maintainer" in tag:
        return "maintainer"
    if OWN_WORDS.search(tag):
        return "port-team"
    src = src.lstrip("- ").strip()
    if re.match(r"(?i)robert\b", src):
        return "maintainer"
    if re.match(r"(?i)(sergeantd|#alpha-testing|#dev-sat-mqtt|\d\d:\d\d UTC, message)", src):
        return "sergeant-d"
    if re.match(r"(?i)(no new statement|none new|coordinator\b)", src) or OWN_WORDS.search(title):
        return "port-team"
    ref = re.match(r"(?i)(?:the )?same message as entry (\d+)|entry (\d+)\b", src)
    if ref:
        target = int(ref.group(1) or ref.group(2))
        if target in by_id:
            return by_id[target]["source"]
    if re.match(r"(?i)(the )?same message", src) and previous:
        return previous["source"]
    return "unknown"


def classify(num, title, body, previous=None, by_id=None):
    src = source_line(body)
    tag = heading_tag(title).lower()
    source = source_of(title, src, previous, by_id or {})
    if "decision" in tag:
        kind = "decision"
    elif OWN_WORDS.search(tag) or OWN_WORDS.search(title):
        kind = "interpretation"
    elif re.search(r"(?i)\breply to Q[\w.-]+|\banswer\b", src):
        kind = "answer"
    elif re.search(r"(?i)\bcorrect", title):
        kind = "correction"
    else:
        kind = "unclassified"
    dates = DATE.findall(title) or DATE.findall(src)
    link = LINK.search(body)
    sup, sup_part = replacements(title, body, num)
    return {
        "id": num,
        "title": title,
        "date": dates[-1] if DATE.findall(title) else (dates[0] if dates else None),
        "source": source,
        "kind": kind,
        "discord_link": link.group(0) if link else None,
        "supersedes": sup,
        "supersedes_in_part": sup_part,
        "tasks": sorted(set(TASK.findall(body + " " + title)), key=lambda t: [int(x) for x in re.findall(r"\d+", t)]),
        "confirmed_by_entry": None,
    }


def build(text=None):
    if text is None:
        text = REGISTER.read_text(encoding="utf-8").replace("\r\n", "\n")
    records, by_id = [], {}
    for n, t, b in entries(text):
        r = classify(n, t, b, records[-1] if records else None, by_id)
        records.append(r)
        by_id[n] = r
    for n, title, _ in entries(text):
        m = CONFIRMS.search(without_dates(title))
        if m:
            for target in numbers(m["nums"]):
                if target in by_id and target != n and by_id[target]["confirmed_by_entry"] is None:
                    by_id[target]["confirmed_by_entry"] = n
    return records


def render(records):
    return json.dumps({"generated_by": "scripts/sat_corrections_index.py (TASK-1630)",
                       "register": "docs/sat/sergeant-d-corrections.md",
                       "entries": records}, indent=1, ensure_ascii=False) + "\n"


def main(argv):
    if not REGISTER.exists():
        print("SAT decision register not checked out (docs/sat/decisions, private submodule): skipped")
        return 0
    records = build()
    want = render(records)
    if "--update" in argv:
        INDEX.write_text(want, encoding="utf-8", newline="\n")
        print(f"index updated: {len(records)} entries")
        return 0
    if "--check" in argv:
        have = INDEX.read_text(encoding="utf-8").replace("\r\n", "\n") if INDEX.exists() else ""
        if have != want:
            print("index is stale: run python scripts/sat_corrections_index.py --update", file=sys.stderr)
            return 1
        print("index is current")
        return 0
    from collections import Counter
    print(f"{len(records)} entries")
    for field in ("source", "kind"):
        print(field, dict(Counter(r[field] for r in records)))
    print("confirmed", sum(1 for r in records if r["confirmed_by_entry"]),
          "| with supersedes", sum(1 for r in records if r["supersedes"]),
          "| without link", sum(1 for r in records if not r["discord_link"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
