#!/usr/bin/env python3
"""PreToolUse guard: prevent direct editing of Backlog.md task files.

Hard-blocks two patterns (CLAUDE.md CRITICAL rule: never edit those files by hand, always use the `backlog` CLI):
  1. Edit/Write/MultiEdit on a task file in backlog/tasks, backlog/completed or backlog/archive/tasks
  2. a shell command (Bash or PowerShell tool) that writes the content of a task file: a redirection (> or >>), tee, sed -i, perl -i,
     truncate, dd of=, cp/mv/install onto a task file, a PowerShell Set-Content/Add-Content/Out-File/Copy-Item/Move-Item, or an inline
     python/node/perl/ruby script that names a task file and writes a file.

Not blocked on purpose:
  - the `backlog` CLI, also when a note quotes such a path or command
  - reading (cat, grep, ls, git show, sed without -i)
  - git, including git mv, git restore and git checkout, and rm: the documented id renumbering and conflict recovery use them
It is a guard against habit, not a sandbox: a path built from variables, a loop variable or a script file on disk is not seen. The guard
fails open: a payload or a command line it cannot parse never blocks work.

Exit codes:
  0  allow
  2  deny (Claude Code surfaces stderr to the model)

Hook payload (JSON on stdin):
  {
    "tool_name": "Edit" | "Write" | "MultiEdit" | "Bash" | "PowerShell" | ...,
    "tool_input": {
      "file_path": "...",        # for Edit/Write/MultiEdit
      "command":   "..."         # for Bash/PowerShell
    }
  }
"""
import json
import re
import shlex
import sys

TASK_FILE = re.compile(r"(?:^|/)backlog/(?:tasks|completed|archive/tasks)/[^/]+\.md$", re.IGNORECASE)
TASK_DIR = re.compile(r"(?:^|/)backlog/(?:tasks|completed|archive/tasks)/?$", re.IGNORECASE)
IN_TASKS = re.compile(r"backlog[\\/]+(?:tasks|completed|archive[\\/]+tasks)[\\/]", re.IGNORECASE)
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
SEPARATORS = {";", "&", "&&", "|", "||", "|&", "(", ")", "\n"}
WRAPPERS = {"sudo", "env", "command", "nohup", "time", "exec", "then", "do", "else", "{", "!"}
INTERPRETERS = re.compile(r"^(?:python[0-9.]*|py|node|perl|ruby)$")
SCRIPT_WRITES = re.compile(r"""write_text|write_bytes|writeFile|appendFile|File\.write|\.write\(|open\([^)]*['"][rb]*[wax][bt+]*['"]""")
PS_WRITERS = {"set-content", "add-content", "out-file", "clear-content", "sc", "ac"}
PS_COPIERS = {"copy-item", "move-item"}

HELP = (
    "Use the backlog CLI instead (never the backlog MCP server):\n"
    "  backlog task create \"Title\" -d \"...\" --ac \"...\"   add a task\n"
    "  backlog task edit <id> ...   status, ACs, plan, notes, final summary\n"
    "  backlog task <id> --plain    read-only inspect\n"
    "Reference: docs/guides/backlog-cli.md. On Windows call node "
    "<npm-prefix>/node_modules/backlog.md/cli.js directly (TASK-1635)."
)


def _block(reason: str) -> None:
    sys.stderr.write(reason + "\n" + HELP + "\n")
    sys.exit(2)


def _is_task_file(word: str) -> bool:
    return bool(TASK_FILE.search(word.replace("\\", "/")))


def _is_task_target(word: str) -> bool:
    """A task file, or the task directory itself (the destination of cp/mv)."""
    return _is_task_file(word) or bool(TASK_DIR.search(word.replace("\\", "/")))


def _split_heredocs(command: str):
    """The command without its heredoc bodies, and the bodies: a body is data, unless an interpreter reads it."""
    kept, bodies, lines, i = [], [], command.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        kept.append(line)
        i += 1
        for m in HEREDOC.finditer(line):
            body = []
            while i < len(lines) and lines[i].strip() != m.group(2):
                body.append(lines[i])
                i += 1
            i += 1                                              # the terminator
            bodies.append("\n".join(body))
    return "\n".join(kept), bodies


def _words(command: str, powershell: bool):
    """Shell words; operators and newlines are words of their own. A quoted text stays one word."""
    lex = shlex.shlex(command, posix=True, punctuation_chars="();<>|&\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    # a backslash is a path separator in PowerShell; in bash it stays an escape character
    if powershell:
        lex.escape = ""
    out = []
    for w in lex:
        # shlex glues adjacent operators ("\n(" or ")\n"); newlines are cut loose here
        if "\n" in w and not w.strip("();<>|&\n"):
            out += [p for p in re.split(r"(\n)", w) if p]
        else:
            out.append(w)
    return out


def _writes_task_file(words, bodies):
    """The reason when one simple command writes a task file, else None."""
    args, i = [], 0
    while i < len(words):                                       # redirections, wherever they stand
        w = words[i]
        if re.fullmatch(r"&?>{1,2}[|&]?", w):
            if i + 1 < len(words) and _is_task_file(words[i + 1]):
                return f"a redirection into {words[i + 1]}"
            i += 2
            continue
        args.append(w)
        i += 1
    while args and (args[0] in WRAPPERS or re.fullmatch(r"[A-Za-z_]\w*=.*", args[0], re.S)):
        args.pop(0)
    if not args:
        return None
    name = re.sub(r"\.exe$", "", args[0].replace("\\", "/").rsplit("/", 1)[-1].lower())
    rest = args[1:]
    files = [w for w in rest if _is_task_file(w)]
    if name in ("tee", "truncate") and files:
        return f"{name} {files[0]}"
    if name in ("sed", "perl") and files:
        for w in rest:
            if w.startswith("--in-place") or re.fullmatch(r"-[a-zA-Z]*i.*", w) and not w.startswith("--") and w[1] != "e":
                return f"{name} in place on {files[0]}"
    if name == "dd":
        for w in rest:
            if w.startswith("of=") and _is_task_file(w[3:]):
                return f"dd onto {w[3:]}"
    if name in ("cp", "mv", "install"):
        plain = [w for w in rest if not w.startswith("-")]
        if len(plain) > 1 and _is_task_target(plain[-1]):
            return f"{name} onto {plain[-1]}"
    if name in PS_WRITERS and files:
        return f"{args[0]} {files[0]}"
    if name in PS_COPIERS:
        plain = [w for w in rest if not w.startswith("-")]
        if len(plain) > 1 and _is_task_target(plain[-1]):
            return f"{args[0]} onto {plain[-1]}"
    if INTERPRETERS.match(name):
        inline = any(re.fullmatch(r"-[a-zA-Z]*[ce]", w) for w in rest)
        stdin = "<<" in rest or "<<-" in rest or any(w.startswith("<<") for w in rest)
        for script in (rest if inline else []) + (bodies if stdin else []):
            if IN_TASKS.search(script) and SCRIPT_WRITES.search(script):
                return f"an inline {name} script that writes a file under backlog/"
    return None


def shell_reason(command: str, powershell: bool = False):
    """Why the command is blocked, or None. Anything that cannot be parsed is allowed."""
    if not re.search(r"backlog[\\/]+(?:tasks|completed|archive)", command, re.IGNORECASE):
        return None
    try:
        text, bodies = _split_heredocs(command)
        words = _words(text, powershell)
    except ValueError:
        return None
    simple = []
    for w in words + [";"]:
        if w in SEPARATORS or (w and not w.strip("();|&\n")):
            reason = _writes_task_file(simple, bodies) if simple else None
            if reason:
                return reason
            simple = []
        else:
            simple.append(w)
    return None


def main() -> None:
    try:
        payload = json.load(sys.stdin)
        # Case-insensitive name and `path` key also cover non-Claude harnesses (OMP etc.).
        tool_name = str(payload.get("tool_name", "")).lower()
        tool_input = payload.get("tool_input") or {}
        file_path = str(tool_input.get("file_path") or tool_input.get("path") or "")
        command = str(tool_input.get("command") or "")
    except Exception:
        # Fail-open: a malformed hook payload should never block real work.
        sys.exit(0)

    if tool_name in ("edit", "write", "multiedit"):
        if _is_task_file(file_path):
            _block("Blocked: never edit a Backlog task file directly (CLAUDE.md CRITICAL rule).")
    elif tool_name in ("bash", "powershell"):
        try:
            reason = shell_reason(command, tool_name == "powershell")
        except Exception:
            reason = None
        if reason:
            _block(f"Blocked: this command writes a Backlog task file by hand ({reason}); CLAUDE.md CRITICAL rule.")

    sys.exit(0)


if __name__ == "__main__":
    main()
