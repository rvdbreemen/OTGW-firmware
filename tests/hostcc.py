"""hostcc.py: the one place that picks the host C++ compiler for the host tests (TASK-3645).

Order: the compiler named in OTGW_HOST_CXX (g++, clang++ or cl), else g++, else clang++, else MSVC cl through
vswhere and vcvars64.bat. Without the variable the choice follows the PATH of the calling session, which is why two
worktrees could compile the same test with different compilers. A pinned compiler that is not there raises: no
silent fallback. The first compile of a process prints the choice once to stderr ("[hostcc] compiler: ...").

compile_cpp() returns the exe path, or None when no compiler is found (callers skip the test then).
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ENV = "OTGW_HOST_CXX"
KNOWN = ("g++", "clang++", "cl")
_announced = False
ASAN_DLL = "clang_rt.asan_dynamic-x86_64.dll"


def vcvars():
    """Path of vcvars64.bat of the newest Visual Studio with the C++ tools, or None."""
    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / \
        "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    if not vswhere.exists():
        return None
    out = subprocess.run([str(vswhere), "-latest", "-products", "*", "-requires",
                          "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                          "-property", "installationPath"],
                         capture_output=True, text=True).stdout.strip()
    bat = Path(out) / "VC" / "Auxiliary" / "Build" / "vcvars64.bat" if out else None
    return bat if bat and bat.exists() else None


def pick(which=shutil.which, find_vcvars=None):
    """(name, detail): name is g++, clang++ or cl; detail is the compiler path or the vcvars64.bat path.
    None when no compiler is found. Raises RuntimeError when OTGW_HOST_CXX names an unknown or missing one."""
    find_vcvars = find_vcvars or vcvars
    want = os.environ.get(ENV, "").strip()
    if want:
        if want not in KNOWN:
            raise RuntimeError("%s=%s: use one of %s" % (ENV, want, ", ".join(KNOWN)))
        if want == "cl":
            bat = find_vcvars()
            if not bat:
                raise RuntimeError("%s=cl but vswhere finds no MSVC with the C++ tools" % ENV)
            return ("cl", str(bat))
        path = which(want)
        if not path:
            raise RuntimeError("%s=%s but %s is not on PATH" % (ENV, want, want))
        return (want, path)
    for cc in ("g++", "clang++"):
        path = which(cc)
        if path:
            return (cc, path)
    bat = find_vcvars()
    return ("cl", str(bat)) if bat else None


def _announce(choice):
    global _announced
    if not _announced:
        _announced = True
        pinned = " (pinned by %s)" % ENV if os.environ.get(ENV, "").strip() else ""
        print("[hostcc] compiler: %s  %s%s" % (choice[0], choice[1], pinned), file=sys.stderr)


def choose():
    """pick(), and name the choice on stderr once per process. For callers that build their own command line."""
    choice = pick()
    if choice:
        _announce(choice)
    return choice


def compile_cpp(cpp, exe, gcc_flags=(), cl_flags=(), tail=3000, std="c++17", includes=(), defines=(), sources=(), workdir=None):
    """Compile one C++ file, plus the extra files in sources, into exe; returns the path of the exe to run.

    gcc_flags go to g++ and clang++, cl_flags to MSVC; includes are folders and defines are NAME or NAME=VALUE, for
    all three. tail is how much of the MSVC output a failed compile shows. workdir takes the MSVC object files
    (default: the folder of cpp). With MSVC an exe name without a suffix gets .exe, because cl adds it.
    A failed compile raises CalledProcessError with g++ and clang++ (their messages go to stderr), AssertionError
    with MSVC."""
    choice = choose()
    if choice is None:
        return None
    cc, detail = choice
    cpp, exe = Path(cpp), Path(exe)
    if cc != "cl":
        subprocess.run([cc, f"-std={std}", *gcc_flags, *(f"-D{d}" for d in defines), *(f"-I{i}" for i in includes),
                        "-o", str(exe), str(cpp), *(str(x) for x in sources)], check=True)
        return exe
    if not exe.suffix:
        exe = exe.with_suffix(".exe")
    work = Path(workdir) if workdir else cpp.parent
    extra = "".join(" " + f for f in (*cl_flags, *(f"/D{d}" for d in defines), *(f'/I"{i}"' for i in includes)))
    files = " ".join(f'"{x}"' for x in (cpp, *sources))
    cmd = f'call "{detail}" >nul && cl /nologo /std:{std} /EHsc{extra} /Fe:"{exe}" /Fo:"{work}\\\\" {files}'
    if "/fsanitize=address" in cl_flags:
        # The exe needs this DLL and it is only on the PATH of the vcvars shell; without it Windows stops the exe with
        # 0xC0000135. cmd looks it up on that PATH and copies it next to the exe.
        cmd += f' && (for %I in ({ASAN_DLL}) do @copy /y "%~$PATH:I" "{exe.parent}" >nul)'
    r = subprocess.run(cmd, shell=True, cwd=work, capture_output=True, text=True)
    if r.returncode:
        raise AssertionError("host compile failed:\n" + r.stdout[-tail:] + r.stderr[-1000:])
    return exe
