#!/usr/bin/env python3
"""TASK-4030: a delay just before an OpenTherm frame starts must not cut that frame off.

The transmitter of the OTGW32 (RMT) plays a frame of 34.2 ms by itself. process() aborts a frame that takes longer than 50 ms,
for a transmitter that hangs. The old code counted those 50 ms from a stamp taken before rmt_transmit(). When the loop task was
held up for more than 16 ms between that stamp and the start (a flash erase stops both cores, a higher task runs), a healthy frame
was stopped halfway.

The code under test is the real library, src/libraries/OpenTherm/src/OpenTherm.cpp, compiled unchanged on the host. The stubs are a
clock and an RMT channel that plays the symbols it was given. The stub counts on the wire: a frame that was stopped while it played
is "cut". Two kinds of delay: "freeze" (flash write: no interrupts either, the done event comes when the core runs again) and
"preempt" (another task runs: the done event comes on time, the loop task goes on later).

OTGW_SRC_REV=<revision> runs it on an older source. It needs a 32-bit unsigned long, as on the ESP32: MSVC.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402  (tests/hostcc.py picks the compiler)
from test_otd_master_line_stale_delay import ARDUINO_H, GPTIMER_H  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
LIB = "src/libraries/OpenTherm"

STUBS = {
    "Arduino.h": ARDUINO_H.replace("#define SOC_GPTIMER_SUPPORTED 1",
                                   "#define SOC_GPTIMER_SUPPORTED 1\n#define SOC_RMT_SUPPORTED 1\n#define OPENTHERM_TX_RMT"),
    "FunctionalInterrupt.h": "#pragma once\n#include <functional>\n",
    "driver/gptimer.h": GPTIMER_H,
    "esp_idf_version.h": "#pragma once\n#define ESP_IDF_VERSION_VAL(a, b, c) (((a) << 16) | ((b) << 8) | (c))\n"
                         "#define ESP_IDF_VERSION ESP_IDF_VERSION_VAL(5, 5, 0)\n",
    "esp_timer.h": "#pragma once\n#include <stdint.h>\nextern unsigned long g_us;\n"
                   "inline int64_t esp_timer_get_time() { return (int64_t)g_us; }\n",
    "soc/gpio_struct.h": "#pragma once\n#include <stdint.h>\n"
                         "struct gpio_dev_t { struct { uint32_t func_sel; } func_out_sel_cfg[49]; };\ninline gpio_dev_t GPIO;\n",
    "soc/gpio_sig_map.h": "#pragma once\n#define SIG_GPIO_OUT_IDX 256\n",
    "hal/gpio_ll.h": "#pragma once\n#include <stdint.h>\n#include <soc/gpio_struct.h>\n"
                     "inline void gpio_ll_set_level(gpio_dev_t *, uint32_t, uint32_t) {}\n",
    "esp_rom_gpio.h": "#pragma once\n#include <stdint.h>\n"
                      "inline void esp_rom_gpio_connect_out_signal(uint32_t, uint32_t, bool, bool) {}\n",
    "driver/rmt_encoder.h": "#pragma once\n#include <driver/rmt_tx.h>\n",
    "driver/rmt_tx.h": r"""#pragma once
#include <stdint.h>
#include <stddef.h>
#include <driver/gptimer.h>
typedef int gpio_num_t;
typedef enum { RMT_CLK_SRC_DEFAULT } rmt_clock_source_t;
typedef union { struct { uint32_t duration0 : 15, level0 : 1, duration1 : 15, level1 : 1; }; uint32_t val; } rmt_symbol_word_t;
struct rmt_channel_t; struct rmt_encoder_t;
typedef rmt_channel_t *rmt_channel_handle_t;
typedef rmt_encoder_t *rmt_encoder_handle_t;
typedef struct { gpio_num_t gpio_num; rmt_clock_source_t clk_src; uint32_t resolution_hz; size_t mem_block_symbols, trans_queue_depth;
                 struct { uint32_t invert_out : 1, init_level : 1; } flags; } rmt_tx_channel_config_t;
typedef struct { int unused; } rmt_copy_encoder_config_t;
typedef struct { size_t num_symbols; } rmt_tx_done_event_data_t;
typedef bool (*rmt_tx_done_callback_t)(rmt_channel_handle_t, const rmt_tx_done_event_data_t *, void *);
typedef struct { rmt_tx_done_callback_t on_trans_done; } rmt_tx_event_callbacks_t;
typedef struct { int loop_count; struct { uint32_t eot_level : 1, queue_nonblocking : 1; } flags; } rmt_transmit_config_t;
esp_err_t rmt_new_tx_channel(const rmt_tx_channel_config_t *, rmt_channel_handle_t *);
esp_err_t rmt_new_copy_encoder(const rmt_copy_encoder_config_t *, rmt_encoder_handle_t *);
esp_err_t rmt_tx_register_event_callbacks(rmt_channel_handle_t, const rmt_tx_event_callbacks_t *, void *);
esp_err_t rmt_enable(rmt_channel_handle_t);
esp_err_t rmt_disable(rmt_channel_handle_t);
esp_err_t rmt_del_channel(rmt_channel_handle_t);
esp_err_t rmt_del_encoder(rmt_encoder_handle_t);
esp_err_t rmt_transmit(rmt_channel_handle_t, rmt_encoder_handle_t, const void *, size_t, const rmt_transmit_config_t *);
""",
}

MAIN_CPP = r"""#include "OpenTherm.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
unsigned long g_us = 1000;
gptimer_t g_timer;
struct rmt_channel_t { rmt_tx_done_callback_t cb; void *user; bool playing, stuck; unsigned long startUs, lengthUs, doneUs; };
struct rmt_encoder_t { int unused; };
static rmt_channel_t ch;
static rmt_encoder_t enc;
static int g_cut = 0, g_played = 0;
static unsigned long g_before = 0, g_after = 0;   // delay between the call of rmt_transmit() and the start, and after the start
static bool g_freeze = true;                      // the delay stops the interrupts too

static void doneIfOver(bool onTime) {
  if (!ch.playing || ch.stuck || (long)(g_us - (ch.startUs + ch.lengthUs)) < 0) return;
  const unsigned long now = g_us;
  if (onTime) g_us = ch.startUs + ch.lengthUs;
  ch.playing = false; g_played++; ch.doneUs = g_us;
  ch.cb(&ch, nullptr, ch.user);
  g_us = now;
}
static void delayFor(unsigned long us) { g_us += us; doneIfOver(!g_freeze); }
esp_err_t rmt_new_tx_channel(const rmt_tx_channel_config_t *, rmt_channel_handle_t *h) { ch = rmt_channel_t{}; *h = &ch; return ESP_OK; }
esp_err_t rmt_new_copy_encoder(const rmt_copy_encoder_config_t *, rmt_encoder_handle_t *h) { *h = &enc; return ESP_OK; }
esp_err_t rmt_tx_register_event_callbacks(rmt_channel_handle_t c, const rmt_tx_event_callbacks_t *cb, void *u) { c->cb = cb->on_trans_done; c->user = u; return ESP_OK; }
esp_err_t rmt_enable(rmt_channel_handle_t) { return ESP_OK; }
esp_err_t rmt_disable(rmt_channel_handle_t c) { if (c->playing && !c->stuck) g_cut++; c->playing = false; return ESP_OK; }
esp_err_t rmt_del_channel(rmt_channel_handle_t) { return ESP_OK; }
esp_err_t rmt_del_encoder(rmt_encoder_handle_t) { return ESP_OK; }
esp_err_t rmt_transmit(rmt_channel_handle_t c, rmt_encoder_handle_t, const void *payload, size_t bytes, const rmt_transmit_config_t *) {
  delayFor(g_before);
  const rmt_symbol_word_t *s = (const rmt_symbol_word_t *)payload;
  c->lengthUs = 0;
  for (size_t i = 0; i < bytes / sizeof(*s); i++) c->lengthUs += s[i].duration0 + s[i].duration1;
  c->startUs = g_us; c->playing = true;
  delayFor(g_after);
  return ESP_OK;
}

struct Line : OpenTherm {
  Line(bool slave) : OpenTherm(4, 5, slave) {}
  int tx() const { return (int)txStatus; }
  unsigned long stamp() const { return requestTimestamp; }
  void startAt(unsigned long us) { delayTimestamp = us; }   // on the unit the clock starts at 0, as this stamp does
};
static int g_timeouts = 0;
static void onResp(unsigned long, OpenThermResponseStatus s) { if (s == OpenThermResponseStatus::TIMEOUT) g_timeouts++; }

// <master|slave> <freeze|preempt> <before us> <after us> <play|stuck|again> <clock at the send> <delay us> <after this many passes>
int main(int argc, char **argv) {
  const bool slave = !strcmp(argv[1], "slave"), again = !strcmp(argv[5], "again");
  static Line master(false), thermostat(true);
  Line &ot = slave ? thermostat : master;
  const unsigned long clock = strtoul(argv[6], nullptr, 10), later = strtoul(argv[7], nullptr, 10);
  const int laterAt = atoi(argv[8]);
  g_us = clock - 2000000UL;
  ot.startAt(g_us);
  ot.begin(nullptr, onResp);               // takes 1 s: activateBoiler()
  printf("rmt %d\n", (int)ot.beginRmtTx());
  while (g_us != clock) { g_us += 1000; ot.process(); }
  for (int frame = 0; frame < (again ? 2 : 1); frame++) {
    g_freeze = !strcmp(argv[2], "freeze");
    g_before = strtoul(argv[3], nullptr, 10); g_after = strtoul(argv[4], nullptr, 10);
    g_timeouts = 0;
    const bool sent = slave ? ot.sendResponse(0x40000000UL) : ot.sendRequestAsync(0x00000000UL);
    ch.stuck = !strcmp(argv[5], "stuck") || (again && frame == 0);
    const unsigned long start = ch.startUs;
    unsigned long abortedAfter = 0;
    for (int i = 0; i < 400; i++) {        // the loop task: one pass per 250 us, 100 ms
      if (later && i == laterAt) { g_freeze = !strcmp(argv[2], "freeze"); delayFor(later); }   // held up while the frame plays
      ot.process();
      if (!abortedAfter && ot.rmtTxStallAborts() == (uint32_t)(frame + 1)) abortedAfter = g_us - start;
      g_freeze = false; delayFor(250);
    }
    printf("start %lu\nsent %d\nlength %lu\nplayed %d\ncut %d\ndone %lu\naborts %lu\ntimeouts %d\ntx %d\naborted_after %lu\nstamp_minus_end %ld\n", start, (int)sent, ch.lengthUs,
           g_played, g_cut, (unsigned long)ot.rmtTxFramesDone(), (unsigned long)ot.rmtTxStallAborts(), g_timeouts, ot.tx(), abortedAfter,
           (long)(ot.stamp() - ch.doneUs));
    for (int i = 0; i < 1100; i++) { g_us += 1000; ot.process(); }   // the answer that does not come
  }
  return 0;
}
"""
IDLE, TX_DATA, WAIT_RESPONSE = 0, 1, 2


def read_lib(name):
    rev = os.environ.get("OTGW_SRC_REV")
    if not rev:
        return (REPO / LIB / "src" / name).read_text(encoding="utf-8")
    def git(*args):
        return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    commit = git("-C", str(REPO), "rev-parse", f"{rev}:{LIB}").strip()      # a submodule: the revision names a commit of the library
    return git("-C", str(REPO / LIB), "show", f"{commit}:src/{name}")


class StallLimit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix="otrmt_"))
        cls.addClassCleanup(shutil.rmtree, cls.work, ignore_errors=True)
        for name, text in STUBS.items():
            (cls.work / "stub" / name).parent.mkdir(parents=True, exist_ok=True)
            (cls.work / "stub" / name).write_text(text, encoding="utf-8")
        for name in ("OpenTherm.cpp", "OpenTherm.h"):
            (cls.work / name).write_text(read_lib(name), encoding="utf-8")
        (cls.work / "main.cpp").write_text(MAIN_CPP, encoding="utf-8")
        cls.exe = hostcc.compile_cpp(cls.work / "main.cpp", cls.work / "t.exe", std="c++20", includes=(cls.work / "stub", cls.work),
                                     sources=(cls.work / "OpenTherm.cpp",))
        if cls.exe is None:
            raise unittest.SkipTest("needs MSVC (32-bit unsigned long, as on the ESP32)")

    def send(self, line="master", kind="freeze", before=0, after=0, how="play", clock=5_000_000, later=0, passes=0):
        out = subprocess.run([str(self.exe), line, kind, str(before), str(after), how, str(clock), str(later), str(passes)],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = {k: int(v) for k, v in (row.split() for row in out.stdout.splitlines())}
        self.assertEqual((result["rmt"], result["sent"], result["length"]), (1, 1, 34200), "the run itself is wrong")
        return result

    def assertWhole(self, r, line):
        """The frame played to its end and the line waits for the answer (the thermostat side has nothing to wait for)."""
        self.assertEqual({k: r[k] for k in ("played", "cut", "done", "aborts", "timeouts", "tx")},
                         {"played": 1, "cut": 0, "done": 1, "aborts": 0, "timeouts": 0, "tx": IDLE if line == "slave" else WAIT_RESPONSE})

    def test_a_delay_before_the_start_does_not_cut_the_frame(self):
        for line in ("master", "slave"):
            for kind in ("freeze", "preempt"):
                for ms in (0, 10, 15, 17, 25, 45, 100, 400):
                    with self.subTest(line=line, kind=kind, ms=ms):
                        self.assertWhole(self.send(line, kind, before=ms * 1000), line)

    def test_a_delay_after_the_start_does_not_cut_the_frame_and_keeps_its_end(self):
        for line in ("master", "slave"):
            for kind in ("freeze", "preempt"):
                for ms in (1, 20, 33, 35, 60, 400):
                    with self.subTest(line=line, kind=kind, ms=ms):
                        r = self.send(line, kind, after=ms * 1000)
                        self.assertWhole(r, line)
                        self.assertEqual(r["stamp_minus_end"], 0, "the wait for the answer counts from the end of the frame")

    def test_a_delay_while_the_frame_plays_does_not_cut_it_and_keeps_its_end(self):
        for line in ("master", "slave"):
            for kind in ("freeze", "preempt"):
                for ms in (60, 400):
                    for passes in (0, 1, 80, 136):          # of 250 us: right after the send, in the middle, just before the end at 34.2 ms
                        with self.subTest(line=line, kind=kind, ms=ms, passes=passes):
                            r = self.send(line, kind, later=ms * 1000, passes=passes)
                            self.assertWhole(r, line)
                            self.assertEqual(r["stamp_minus_end"], 0, "the wait for the answer counts from the end of the frame")

    def test_the_clock_may_wrap(self):
        # micros() starts again at 0 during the delay of 45 ms, during the frame, and between its end and the limit
        for before_wrap in (20_000, 60_000, 90_000):
            with self.subTest(before_wrap=before_wrap):
                r = self.send(before=45_000, clock=2**32 - before_wrap)
                self.assertEqual(r["start"], (2**32 - before_wrap + 45_000) % 2**32, "the run itself is wrong")
                self.assertWhole(r, "master")

    def test_a_transmitter_that_hangs_is_still_stopped(self):
        for line in ("master", "slave"):
            for ms in (0, 45, 400):
                with self.subTest(line=line, ms=ms):
                    r = self.send(line, before=ms * 1000, how="stuck")
                    self.assertEqual((r["played"], r["aborts"], r["timeouts"], r["tx"]), (0, 1, 1, IDLE))
                    self.assertLessEqual(r["aborted_after"], 50_500, "counted from the start of the frame")

    def test_the_frame_after_a_hang_is_sent_whole(self):
        for ms in (0, 45):
            with self.subTest(ms=ms):
                r = self.send(before=ms * 1000, how="again")
                self.assertEqual((r["played"], r["cut"], r["done"], r["aborts"], r["timeouts"], r["tx"]), (1, 0, 1, 1, 0, WAIT_RESPONSE))


if __name__ == "__main__":
    unittest.main()
