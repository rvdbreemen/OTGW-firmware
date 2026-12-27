#!/usr/bin/env python3
"""ADR-301 / TASK-3119: host tests for the ESPAsyncWebServer 3.11.2 static recursive mutex build-time patch.

Three groups:
  HashGate     scripts/espasyncws_patch.ensure_patched(): plain 3.11.2 -> 'applied' and the patched sha256; patched -> 'already';
               any other content -> PatchError and the file is left alone; line endings are kept; the patched header has no
               `typedef std::recursive_mutex mutex_type`.
  Wrapper      the REAL static_recursive_mutex class, cut out of the PATCHED header and compiled on the host against a small
               FreeRTOS stub: its constructor allocates nothing (operator new is armed to fail), it locks recursively
               (lock, lock, try_lock, unlock x3) and works under std::lock_guard / std::unique_lock, the two types the library uses.
  Model        A MODEL of the old path, labelled as such: a recursive mutex created like the toolchain does it
               (an init function whose result is ignored; here it fails like pthread_mutex_init() does at a critical heap and leaves
               the mutex word unwritten). The model shows that a lock() on it follows an unwritten word. It is the red arm that
               proves the Wrapper test would notice the failure class; it is NOT the ESP pthread and says nothing about the unit.
               The proof on the unit is the K-hold bench of TASK-3119 (old image vs patched image).

Source of the header: OTGW_ESPASYNCWS_H (a file path) if set, else .pio/libdeps/esp32-combo/ESPAsyncWebServer/src/ESPAsyncWebServer.h;
if that is still plain 3.11.2 the stored patch is applied in memory first. Without the file or without a host compiler the compile
cases are skipped, they do not pass silently.

Run: python tests/test_espasyncws_mutex_patch.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "scripts"))
from test_sat_pwm_override import compile_cpp  # noqa: E402
try:
    import espasyncws_patch as ep  # noqa: E402
except ImportError:   # the patch is not on this tree: the tests below fail with a message, they do not skip
    ep = None

LIBDEPS = REPO / ".pio" / "libdeps" / "esp32-combo" / "ESPAsyncWebServer" / "src" / "ESPAsyncWebServer.h"
SRC = Path(os.environ["OTGW_ESPASYNCWS_H"]) if os.environ.get("OTGW_ESPASYNCWS_H") else LIBDEPS


def header_text():
    """The header as the build will compile it: LF text, patched. None when there is no copy to test."""
    if ep is None:
        raise AssertionError("scripts/espasyncws_patch.py is missing: the ADR-301 patch is not on this tree")
    if not SRC.is_file():
        return None, None
    text = SRC.read_bytes().decode("utf-8").replace("\r\n", "\n")
    base = text
    if ep._base._sha(text) == ep.BASE_SHA256:
        text = ep.apply_patch(text, ep.PATCH_FILE.read_text(encoding="utf-8"))
    elif ep._base._sha(text) != ep.PATCHED_SHA256:
        return None, None
    if ep._base._sha(base) == ep.PATCHED_SHA256:
        base = None   # only the patched copy is on disk: the base is not needed by the compile cases
    return text, base


class HashGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patched, cls.base = header_text()
        if cls.patched is None:
            raise unittest.SkipTest("no ESPAsyncWebServer 3.11.2 header (build once, or set OTGW_ESPASYNCWS_H)")

    def test_stored_patch_reaches_the_pinned_sha(self):
        self.assertEqual(ep._base._sha(self.patched), ep.PATCHED_SHA256)

    def test_patched_header_has_no_std_recursive_mutex_typedef(self):
        self.assertNotIn("typedef std::recursive_mutex mutex_type", self.patched)
        self.assertIn("typedef static_recursive_mutex mutex_type;", self.patched)
        self.assertIn("#include <freertos/semphr.h>", self.patched)

    def test_ensure_patched_applies_keeps_crlf_and_is_idempotent(self):
        if self.base is None:
            self.skipTest("only the patched header is on disk")
        for eol in ("\n", "\r\n"):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "ESPAsyncWebServer.h"
                p.write_bytes(self.base.replace("\n", eol).encode("utf-8"))
                self.assertEqual(ep.ensure_patched(p), "applied")
                out = p.read_bytes().decode("utf-8")
                self.assertEqual(("\r\n" in out), eol == "\r\n")
                self.assertEqual(ep._base._sha(out.replace("\r\n", "\n")), ep.PATCHED_SHA256)
                self.assertEqual(ep.ensure_patched(p), "already")

    def test_unknown_content_fails_and_is_not_touched(self):
        if self.base is None:
            self.skipTest("only the patched header is on disk")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "ESPAsyncWebServer.h"
            changed = self.base + "\n// a newer library version\n"
            p.write_bytes(changed.encode("utf-8"))
            with self.assertRaises(ep.PatchError):
                ep.ensure_patched(p)
            self.assertEqual(p.read_bytes().decode("utf-8"), changed)
            with self.assertRaises(ep.PatchError):
                ep.ensure_patched(Path(d) / "missing.h")


class BuildHook(unittest.TestCase):
    """The build must apply the patch: scripts/patch_pio_libs.py is the PlatformIO pre-script of every esp32 env (SCons only, so it is
    read as text), and a missing or failing patch must stop the build."""

    def test_patch_pio_libs_applies_the_mutex_patch_and_stops_the_build_on_failure(self):
        hook = (REPO / "scripts" / "patch_pio_libs.py").read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.search(r"import espasyncws_patch\n(.*)\Z", hook, re.S)
        self.assertIsNotNone(m, "patch_pio_libs.py does not import espasyncws_patch (ADR-301 patch not registered)")
        block = m.group(1)
        self.assertIn("espasyncws_patch.libdeps_h(", block)
        self.assertIn("espasyncws_patch.ensure_patched(", block)
        self.assertIn("env.Exit(1)", block, "a failed patch must stop the build")

    def test_stored_patch_and_script_exist(self):
        self.assertTrue((REPO / "scripts" / "espasyncws_patch.py").is_file(), "scripts/espasyncws_patch.py missing")
        self.assertTrue((REPO / "scripts" / "patches" / "espasyncwebserver-3.11.2-static-mutex.patch").is_file(), "stored patch missing")


FREERTOS_STUB = r"""
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <mutex>
#define pdTRUE 1
#define pdFALSE 0
#define portMAX_DELAY 0xffffffffu
struct StaticSemaphore_t { int count; int owner; unsigned magic; };       // the object's own buffer
typedef StaticSemaphore_t* SemaphoreHandle_t;
static int g_news = 0; static bool g_armed = false;
void* operator new(size_t n) { ++g_news; if (g_armed) { std::puts("ALLOC while armed"); std::exit(9); } void* p = std::malloc(n ? n : 1); if (!p) std::abort(); return p; }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, size_t) noexcept { std::free(p); }
static SemaphoreHandle_t xSemaphoreCreateRecursiveMutexStatic(StaticSemaphore_t* b) { b->count = 0; b->owner = 0; b->magic = 0xC0FFEE; return b; }
static void vSemaphoreDelete(SemaphoreHandle_t h) { h->magic = 0; }
static int xSemaphoreTakeRecursive(SemaphoreHandle_t h, unsigned) { if (h->magic != 0xC0FFEE) return pdFALSE; ++h->count; return pdTRUE; }
static int xSemaphoreGiveRecursive(SemaphoreHandle_t h) { if (h->magic != 0xC0FFEE || h->count == 0) return pdFALSE; --h->count; return pdTRUE; }
"""

WRAPPER_MAIN = r"""
@@CLASS@@
typedef static_recursive_mutex mutex_type;
typedef std::lock_guard<mutex_type> lock_guard_type;
typedef std::unique_lock<mutex_type> unique_lock_type;
int main() {
  alignas(mutex_type) unsigned char raw[sizeof(mutex_type)];
  std::memset(raw, 0xA5, sizeof(raw));                 // a fresh heap block holds leftovers, as in the crash
  g_armed = true;                                      // any allocation from here on is a failure of the test
  mutex_type* m = new (raw) mutex_type();              // placement: no operator new of ours
  m->lock(); m->lock();
  const bool again = m->try_lock();
  m->unlock(); m->unlock(); m->unlock();
  { lock_guard_type g(*m); lock_guard_type g2(*m); }
  { unique_lock_type u(*m); u.unlock(); }
  g_armed = false;
  m->~mutex_type();
  std::printf("created_ok again=%d news=%d size=%zu\n", (int)again, g_news, sizeof(mutex_type));
  return 0;
}
"""

MODEL_MAIN = r"""
// MODEL of the old path (std::recursive_mutex on this toolchain): the constructor calls an init function and drops its result.
// The init function fails like pthread_mutex_init() at a critical heap (malloc or semaphore creation fails) and does not write the word.
static bool g_heapCritical = true;
static int fake_pthread_mutex_init(unsigned* word) { if (g_heapCritical) return 12 /*ENOMEM*/; *word = 0x3FC90000u; return 0; }
struct model_recursive_mutex {
  unsigned word;                                       // what the new list node's memory held
  model_recursive_mutex() { (void)fake_pthread_mutex_init(&word); }   // result ignored, as libstdc++ does
  bool initialised() const { return word == 0x3FC90000u; }
};
int main() {
  alignas(model_recursive_mutex) unsigned char raw[sizeof(model_recursive_mutex)];
  std::memset(raw, 0xA5, sizeof(raw));
  model_recursive_mutex* m = new (raw) model_recursive_mutex();
  std::printf("model initialised=%d word=0x%x\n", (int)m->initialised(), m->word);
  return 0;
}
"""


class Wrapper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text, _ = header_text()
        if text is None:
            raise unittest.SkipTest("no ESPAsyncWebServer 3.11.2 header (build once, or set OTGW_ESPASYNCWS_H)")
        m = re.search(r"^class static_recursive_mutex \{.*?^\};\n", text, re.S | re.M)
        if not m:
            raise AssertionError("static_recursive_mutex class not found in the patched header")
        cls.cls_text = m.group(0)
        cls.tmp = tempfile.TemporaryDirectory()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_cpp(self, name, main):
        cpp = Path(self.tmp.name) / (name + ".cpp")
        cpp.write_text(FREERTOS_STUB + main.replace("@@CLASS@@", self.cls_text), encoding="utf-8")
        exe = compile_cpp(cpp, Path(self.tmp.name) / (name + (".exe" if os.name == "nt" else "")))
        if exe is None:
            self.skipTest("no host C++ compiler")
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        return r

    def test_real_class_constructs_without_allocating_and_locks_recursively(self):
        r = self.run_cpp("wrapper", WRAPPER_MAIN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("created_ok again=1 news=0", r.stdout)

    def test_model_of_the_old_path_shows_the_failure_class(self):
        # RED ARM, a model only: the mutex word stays unwritten when the creation fails at a critical heap.
        r = self.run_cpp("model", MODEL_MAIN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("model initialised=0 word=0xa5a5a5a5", r.stdout)


if __name__ == "__main__":
    unittest.main()
