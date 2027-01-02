#!/usr/bin/env python3
"""The checks of .github/workflows/instruction-gates.yml, runnable by hand too (TASK-3669).

  python scripts/ci_instruction_gates.py tests                 instruction blocks + the tests in the gate: field of the binding ADRs
  python scripts/ci_instruction_gates.py judge <base> <tip>    declarative ADR rules on the lines the range adds, and unreadable rule blocks

A binding ADR names its tests in the frontmatter `gate:` field; they are read from there, so a new binding ADR with a test joins by itself.
Env JUDGE_BLOCKS=true makes a violation fail; without it a violation is printed as a GitHub warning and the job passes.
"""
import glob
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTRUCTION_TESTS = ("test_agent_core_block.py", "test_sat_ground_truth_block.py", "test_claude_md_core.py", "test_adr_governance.py",
                     "test_docs_no_em_dash.py", "test_manual_no_task_numbers.py")
RULE_KEYS = {"forbid_import", "forbid_pattern", "require_pattern", "llm_judge", "llm_judge_reason"}


def adr_files(root):
    return sorted(glob.glob(str(root / "docs" / "adr" / "ADR-[0-9]*.md")))


def field(text, name):
    m = re.search(rf"^{name}:\s*(.+)$", text.split("\n---", 1)[0], re.M)
    return m.group(1).strip().strip("\"'") if m else ""


def gate_tests(root=ROOT):
    """{test file name: ADR} for the Python tests that a binding, Accepted ADR names as its gate."""
    out = {}
    for p in adr_files(root):
        t = Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")
        if field(t, "binding") == "true" and field(t, "status") == "Accepted":
            for name in re.findall(r"tests/(test_\w+\.py)", field(t, "gate")):
                out[name] = field(t, "id")
    return out


def unreadable_rules(root=ROOT):
    """Accepted ADRs whose Enforcement block the judge ignores: not JSON, or a key it does not know."""
    bad = []
    for p in adr_files(root):
        t = Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.search(r"^## Enforcement\b.*?```json\n(.*?)\n```", t, re.S | re.M)
        if not m or field(t, "status") not in ("Accepted", "Amended"):
            continue
        try:
            extra = sorted(set(json.loads(m.group(1))) - RULE_KEYS)
        except ValueError as e:
            bad.append(f"{os.path.basename(p)}: not valid JSON ({e})")
            continue
        if extra:
            bad.append(f"{os.path.basename(p)}: unknown key(s) {', '.join(extra)}")
    return bad


def run_tests():
    gates, rc = gate_tests(), 0
    if not gates:
        print("::error::no binding ADR names a test as its gate: the frontmatter was not read")
        return 1
    for name in [*INSTRUCTION_TESTS, *sorted(gates)]:
        p = subprocess.run([sys.executable, str(ROOT / "tests" / name)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(f"{'PASS' if p.returncode == 0 else 'FAIL'}  tests/{name}" + (f"  (gate of {gates[name]})" if name in gates else ""))
        if p.returncode != 0:
            rc = 1
            print((p.stdout + p.stderr)[-3000:])
            print(f"::error file=tests/{name}::instruction or binding ADR test failed")
    return rc


def judge(base, tip):
    bad = unreadable_rules()
    for b in bad:
        print(f"::error::the ADR judge ignores the Enforcement block of {b}")
    diff = subprocess.run(["git", "diff", "--unified=0", "--diff-filter=d", "--no-renames", base, tip], cwd=ROOT, capture_output=True).stdout
    p = subprocess.run([sys.executable, str(ROOT / "bin" / "adr-judge"), "--diff", "-", "--adr-dir", "docs/adr/"], cwd=ROOT, input=diff, capture_output=True)
    text = (p.stdout + p.stderr).decode("utf-8", "replace")
    print(re.sub(r"(?m)^ +(ADVISORY .*|ADR has llm_judge:true.*)\n", "", text))
    if "skipping" in text:          # over max_diff_bytes the judge passes without looking: say so, never as a clean pass
        print("::warning::the push is too large for the ADR judge: its lines were NOT checked against the declarative rules")
    if p.returncode not in (0, 1):
        print(f"::error::adr-judge could not run (exit {p.returncode})")
        return 1
    if p.returncode == 1:
        blocks = os.environ.get("JUDGE_BLOCKS") == "true"
        print(f"::{'error' if blocks else 'warning'}::the push breaks a declarative ADR rule, see the log above")
        return 1 if blocks or bad else 0
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["tests"]:
        sys.exit(run_tests())
    if len(a) == 3 and a[0] == "judge":
        sys.exit(judge(a[1], a[2]))
    print(__doc__)
    sys.exit(2)
