#!/usr/bin/env python3
"""ADR-393 / TASK-3235: the web server refuses a connection when there is no memory, and always cleans up a broken one.

Bench 2026-12-03 22:39 (.76, beta.527): the unit restarted in async_tcp, std::bad_alloc from `new AsyncWebServerRequest` in the accept
function of ESPAsyncWebServer 3.11.2 src/WebServer.cpp.

Connections  compiles the WHOLE real AsyncTCP.cpp plus the real accept function of WebServer.cpp against a small lwIP stand-in
             (tests/fixtures/asynctcp_host.h) and lets allocations fail one by one. Three versions run on every test run:
               before     AsyncTCP 3.4.10 + 7befe25, WebServer.cpp 3.11.2: what the firmware had. RED: the error leaves the function.
               line_only  the same AsyncTCP, WebServer.cpp with new (std::nothrow). RED in another way: abort() queues an error event
                          for the client that is deleted right after it, and a broken connection without memory keeps its place.
               patched    both patches: nothing is left behind.
OwnNew       compiles the real src/OTGW-firmware/nothrowNew.cpp: null without memory, and the normal new is never called.
HashGate     scripts/espasyncws_accept_patch.py: known file, patched file, other file, line endings.
MapCheck     scripts/check_nothrow_new.py: red on libstdc++, on a missing table and on a missing name.

What this does not prove: the real allocator, the order of real tasks, and that the page recovers. That is for the bench (AC3, AC6).

The library files come from OTGW_LIBDEPS (a .pio/libdeps/esp32-combo folder), else from this worktree, else from ../OTGW-firmware.
Without them or without a host compiler the compile cases are skipped, they do not pass silently.

Run: python tests/test_espasyncws_accept_patch.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "scripts"))
import asynctcp_patch as tcp  # noqa: E402
import check_nothrow_new as chk  # noqa: E402
import espasyncws_accept_patch as acc  # noqa: E402
from hostcc import compile_cpp  # noqa: E402

EMPTY_HEADERS = ("lwip/ip6_addr.h", "lwip/ip_addr.h", "lwip/dns.h", "lwip/err.h", "lwip/inet.h", "lwip/opt.h", "lwip/tcp.h", "lwip/tcpip.h",
                 "lwip/pbuf.h", "lwip/priv/tcpip_priv.h", "freertos/semphr.h", "sdkconfig.h", "esp_timer.h", "AsyncTCPLogging.h")


def libdeps():
    places = [Path(os.environ["OTGW_LIBDEPS"])] if os.environ.get("OTGW_LIBDEPS") else [
        base / ".pio" / "libdeps" / "esp32-combo" for base in (REPO, REPO.parent / "OTGW-firmware")]
    for p in places:
        if (p / "AsyncTCP" / "src" / "AsyncTCP.cpp").is_file() and (p / "ESPAsyncWebServer" / "src" / "WebServer.cpp").is_file():
            return p
    return None


def read(path):
    return Path(path).read_bytes().decode("utf-8").replace("\r\n", "\n")


def backwards(text, patch_file):
    for old, new in tcp._hunks(read(patch_file)):
        assert text.count(new) == 1, f"a patched block of {patch_file.name} is not found once"
        text = text.replace(new, old)
    return text


def tcp_texts(text):
    """(AsyncTCP.cpp with 7befe25 only, AsyncTCP.cpp with both patches) from any known state of the file."""
    final = tcp.patched_text(text)
    return backwards(final, tcp.RESERVE_PATCH_FILE), final


def web_texts(text):
    """(WebServer.cpp 3.11.2, WebServer.cpp patched) from either state of the file."""
    base = text if tcp._sha(text) == acc.BASE_SHA256 else backwards(text, acc.PATCH_FILE)
    assert tcp._sha(base) == acc.BASE_SHA256, "WebServer.cpp is not the pinned 3.11.2"
    return base, acc.apply_patch(base, read(acc.PATCH_FILE))


def accept_function(web_cpp):
    m = re.search(r"(\[\]\(void \*s, AsyncClient \*c\) \{.*?\n    \})(?=,\n    this)", web_cpp, re.S)
    assert m, "the accept function was not found in WebServer.cpp"
    return m.group(1)


def run_connections(src, tcp_cpp, web_cpp):
    """{case: {counter: value}}, or None without a compiler."""
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        for name in EMPTY_HEADERS:
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text("#pragma once\n", encoding="utf-8")
        for name in ("AsyncTCP.h", "AsyncTCPSimpleIntrusiveList.h", "AsyncTCPVersion.h"):
            shutil.copy(src / name, d / name)
        shutil.copy(FIX / "asynctcp_host.h", d / "asynctcp_host.h")
        (d / "AsyncTCP.cpp").write_text(tcp_cpp, encoding="utf-8")
        (d / "t.cpp").write_text(read(FIX / "asynctcp_accept_main.cpp").replace("@@LAMBDA@@", accept_function(web_cpp)), encoding="utf-8")
        exe = compile_cpp(d / "t.cpp", d / "t.exe", gcc_flags=("-w",))
        if exe is None:
            return None
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"exit {r.returncode}\n{r.stdout}{r.stderr}"
    out = {}
    for line in r.stdout.splitlines():
        name, *fields = line.split()
        out[name] = {k: int(v) for k, v in (f.split("=") for f in fields)}
    return out


class Connections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lib = libdeps()
        if lib is None:
            raise unittest.SkipTest("no AsyncTCP and ESPAsyncWebServer sources (needs one esp32-combo build, or set OTGW_LIBDEPS)")
        src = lib / "AsyncTCP" / "src"
        tcp_old, tcp_new = tcp_texts(read(src / "AsyncTCP.cpp"))
        web_old, web_new = web_texts(read(lib / "ESPAsyncWebServer" / "src" / "WebServer.cpp"))
        cls.before = run_connections(src, tcp_old, web_old)
        if cls.before is None:
            raise unittest.SkipTest("no host C++ compiler")
        cls.line_only = run_connections(src, tcp_old, web_new)
        cls.patched = run_connections(src, tcp_new, web_new)

    def clean(self, case, **expected):
        """In the patched version nothing is left behind, and the given counters have these values."""
        got = self.patched[case]
        want = dict(threw=0, slots=0, clients=0, requests=0, events=0, stale=0, faults=0, **expected)
        self.assertEqual({k: got[k] for k in want}, want, case)

    # -- AC1
    def test_before_the_error_leaves_the_accept_function(self):
        self.assertEqual(self.before["no_memory_for_request"]["threw"], 1)

    def test_no_memory_for_the_request_refuses_the_connection_once(self):
        self.clean("no_memory_for_request", aborts=1, disconnects=0)

    def test_with_only_the_one_line_the_refused_client_is_used_after_delete(self):
        self.assertEqual(self.line_only["no_memory_for_request"]["threw"], 0)
        self.assertEqual(self.line_only["no_memory_for_request"]["stale"], 1)

    # -- a broken connection is always cleaned up
    def test_reset_without_memory_gives_the_place_back(self):
        for case in ("no_memory_at_reset", "no_memory_at_abort", "websocket_no_memory_at_reset"):
            with self.subTest(case):
                self.assertEqual((self.line_only[case]["disconnects"], self.line_only[case]["slots"]), (0, 1), "the old code must lose the place here")
                self.clean(case, disconnects=1)

    def test_reset_before_the_web_server_saw_the_connection(self):
        self.assertEqual(self.line_only["reset_before_accept"]["clients"], 1, "the old code must leave the client behind here")
        self.clean("reset_before_accept", disconnects=1)
        self.clean("reset_before_accept_no_memory", disconnects=0)

    def test_the_reserve_belongs_to_one_connection(self):
        got = self.patched["two_connections_one_reset"]
        self.assertEqual((got["disconnects"], got["extra"], got["clients"], got["requests"], got["events"]), (1, 1, 1, 1, 1))
        self.assertEqual((got["stale"], got["faults"]), (0, 0))

    def test_accept_refuses_when_one_of_its_three_objects_has_no_memory(self):
        for case in ("accept_no_first_event", "accept_no_second_event", "accept_no_client"):
            with self.subTest(case):
                self.clean(case, aborts=1, disconnects=0, extra=1)

    def test_with_memory_nothing_changes(self):
        for case, aborts in (("normal_close", 0), ("closed_by_browser", 0), ("aborted_by_us", 1), ("reset_by_browser", 0),
                             ("reset_with_waiting_events", 0), ("websocket_close", 0)):
            with self.subTest(case):
                self.clean(case, aborts=aborts, disconnects=1)
                self.assertEqual(self.patched[case], self.before[case])

    def test_a_client_of_our_own(self):
        self.clean("never_used")
        self.clean("outgoing_reset", extra=1)


OWN_NEW = r"""
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <new>
static bool g_full = false;
static int g_normal = 0;
namespace std { static void *otgw_malloc(size_t n) { return g_full ? nullptr : ::malloc(n); } }
#define malloc otgw_malloc
@@SOURCE@@
#undef malloc
void *operator new(std::size_t n) { g_normal++; void *p = g_full ? nullptr : std::malloc(n ? n : 1); if (!p) throw std::bad_alloc(); return p; }
void operator delete(void *p) noexcept { std::free(p); }
void operator delete(void *p, std::size_t) noexcept { std::free(p); }
void operator delete[](void *p) noexcept { std::free(p); }
int main() {
  void *a = ::operator new(356, std::nothrow), *b = ::operator new[](356, std::nothrow), *c = ::operator new(0, std::nothrow);
  const bool healthy = a && b && c;
  ::operator delete(a); ::operator delete[](b); ::operator delete(c);
  g_full = true;
  const bool null1 = !::operator new(356, std::nothrow), null2 = !::operator new[](356, std::nothrow);
  g_full = false;
  std::printf("healthy=%d null=%d%d normal=%d\n", healthy, null1, null2, g_normal);
  return 0;
}
"""


class OwnNew(unittest.TestCase):
    def run_with(self, source):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "n.cpp").write_text(OWN_NEW.replace("@@SOURCE@@", source), encoding="utf-8")
            exe = compile_cpp(d / "n.cpp", d / "n.exe", gcc_flags=("-w",))
            if exe is None:
                self.skipTest("no host C++ compiler")
            return subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout.strip()

    def test_ours_returns_null_and_never_calls_the_normal_new(self):
        self.assertEqual(self.run_with(read(REPO / "src" / "OTGW-firmware" / "nothrowNew.cpp")), "healthy=1 null=11 normal=0")

    def test_without_our_file_the_test_goes_red(self):
        self.assertNotEqual(self.run_with(""), "healthy=1 null=11 normal=0")


class HashGate(unittest.TestCase):
    def setUp(self):
        lib = libdeps()
        if lib is None:
            self.skipTest("no ESPAsyncWebServer sources")
        self.base, self.patched = web_texts(read(lib / "ESPAsyncWebServer" / "src" / "WebServer.cpp"))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.f = Path(tmp.name) / "WebServer.cpp"

    def test_the_known_file_is_patched_once(self):
        self.f.write_bytes(self.base.encode("utf-8"))
        self.assertEqual(acc.ensure_patched(self.f), "applied")
        self.assertEqual(tcp._sha(read(self.f)), acc.PATCHED_SHA256)
        self.assertEqual(acc.ensure_patched(self.f), "already")

    def test_line_endings_stay(self):
        self.f.write_bytes(self.base.replace("\n", "\r\n").encode("utf-8"))
        acc.ensure_patched(self.f)
        raw = self.f.read_bytes()
        self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))

    def test_another_file_stops_the_build_and_is_left_alone(self):
        other = self.base.replace("setRxTimeout(3)", "setRxTimeout(4)").encode("utf-8")
        self.f.write_bytes(other)
        with self.assertRaises(acc.PatchError):
            acc.ensure_patched(self.f)
        self.assertEqual(self.f.read_bytes(), other)
        self.f.unlink()
        with self.assertRaises(acc.PatchError):
            acc.ensure_patched(self.f)

    def test_exactly_one_line_changes(self):
        a, b = self.base.split("\n"), self.patched.split("\n")
        self.assertEqual(len(a), len(b))
        self.assertEqual(sum(x != y for x, y in zip(a, b)), 1)


LIBSTDCPP = r"D:/tools/xtensa-esp-elf/lib/esp32s3/no-rtti\libstdc++.a(new_opnt.o)"
CREF = ("Linker script and memory map\n .text 0x0\n\nCross Reference Table\n\nSymbol                                            File\n"
        "operator new(unsigned int)                        {normal}\n"
        "operator new(unsigned int, std::nothrow_t const&) {one}\n                                                  libnvs_flash.a(nvs_page.cpp.obj)\n"
        "operator new[](unsigned int, std::nothrow_t const&) {two}\n                                                  libnvs_flash.a(nvs_page.cpp.obj)\n")


class MapCheck(unittest.TestCase):
    def rules(self, text):
        return [v.split(":")[0] for v in chk.check(text)[0]]

    def test_ours_is_ok(self):
        self.assertEqual(self.rules(CREF.format(normal=LIBSTDCPP, one="cc1.ltrans4.ltrans.o", two="cc1.ltrans4.ltrans.o")), [])

    def test_the_map_of_a_build_before_this_change_is_red(self):
        self.assertEqual(self.rules(CREF.format(normal=LIBSTDCPP, one=LIBSTDCPP, two=LIBSTDCPP)), ["rule 3", "rule 3"])

    def test_one_of_the_two_is_red(self):
        self.assertEqual(self.rules(CREF.format(normal=LIBSTDCPP, one="ours.o", two=LIBSTDCPP)), ["rule 3"])

    def test_no_table_or_no_name_is_red(self):
        self.assertEqual(self.rules("Linker script and memory map\n .text 0x0\n"), ["rule 1"])
        self.assertEqual(self.rules("x\nCross Reference Table\n\nmain  main.o\n"), ["rule 2", "rule 2"])

    def test_the_file_on_the_next_line_is_read(self):
        text = CREF.format(normal=LIBSTDCPP, one="ours.o", two="\n                                                  " + LIBSTDCPP)
        self.assertEqual(self.rules(text), ["rule 3"])

    def test_the_build_runs_the_check(self):
        self.assertIn('"check_nothrow_new.py"', read(REPO / "build.py"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
