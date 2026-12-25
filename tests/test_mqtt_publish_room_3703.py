#!/usr/bin/env python3
"""TASK-3703: MQTT must keep working on a board without PSRAM while the largest free block is small and the total free heap is fine.

Bench case (.76, beta.723, 2026-12-22): in two of the five normal-load boots the largest free block stayed at 7668 to 8180 B with
about 35 kB free. The library default (16384 B on the largest block) then refuses every PUBLISH, SUBSCRIBE and PINGREQ, and the broker
drops the connection after 90 s.

One program is built from the real mqttPublishRaw() (cut out of MQTTstuff.ino) and the real Packet.cpp of espMqttClient, with the
EMC_MIN_FREE_MEMORY that esp32-combo gets. Stubbed: the heap readings, PSRAM and the client's queue. The queue takes each packet's bytes
from the free heap, so a broker that stops reading is a queue that never empties. The build takes the ESP8266 branch of Helpers.h with a
stub that gives max(block, PSRAM); the ESP32 branch is pinned as text. NOT covered: the allocator, what lwIP takes when a packet is
written, and the lowest free heap on a unit. That is bench work.
Run: python tests/test_mqtt_publish_room_3703.py
"""
import configparser
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hostcc  # noqa: E402

REPO = HERE.parent
FW = REPO / "src" / "OTGW-firmware"
LIB_SRC = REPO / "src" / "libraries" / "espMqttClient" / "src"
FLOOR = 23808

ARDUINO_H = r"""
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
extern uint32_t g_block, g_psram;
struct EspStub { uint32_t getMaxFreeBlockSize() { return g_block > g_psram ? g_block : g_psram; } uint32_t getChipId() { return 1; } };
extern EspStub ESP;
"""

MAIN = r"""
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
using namespace espMqttClientInternals;
using espMqttClientTypes::Error;
EspStub ESP;
uint32_t g_block = 0, g_psram = 0;
static uint32_t g_free = 0;
static bool isUplinkUp() { return true; }
static void feedWatchDog() {}
static uint32_t platformFreeHeap() { return g_free; }
static uint32_t platformMaxFreeBlock() { return g_block; }
static bool platformHasPsram() { return g_psram != 0; }
static char MQTTPubNamespace[] = "OTGW/value/otgw";
static bool g_connected = true;
static int g_asked = 0;   // how often the firmware left the decision to the library
struct { struct { uint32_t iMqttDropsTotal = 0; } heapdiag; } state;
struct Client {   // the library's own packet decides; an accepted packet stays queued and costs its bytes
  bool connected() { return g_connected; }
  uint16_t publish(const char* t, uint8_t q, bool r, const uint8_t* p, size_t n) {
    g_asked++;
    Error e = Error::SUCCESS; Packet k(e, (uint16_t)1, t, p, n, q, r);
    if (e != Error::SUCCESS || !g_connected) return 0;
    g_free -= (uint32_t)k.size() + 32; return 1;
  }
} MQTTclient;
@@CODE@@
static int ping() { Error e = Error::SUCCESS; Packet p(e, (MQTTPacketType)PacketType.PINGREQ); return e == Error::SUCCESS; }
static int subscribe() { Error e = Error::SUCCESS; Packet p(e, (uint16_t)7, "cmd/#", (uint8_t)0); return e == Error::SUCCESS; }
int main(int argc, char** argv) {   // free block psram payload count status connected
  g_free = (uint32_t)atoi(argv[1]); g_block = (uint32_t)atoi(argv[2]); g_psram = (uint32_t)atoi(argv[3]);
  std::vector<uint8_t> body((size_t)atoi(argv[4]) + 1, 'x');
  int n = atoi(argv[5]), sent = 0;
  const char* topic = atoi(argv[6]) ? MQTTPubNamespace : "t/0123456789";
  g_connected = atoi(argv[7]) != 0;
  for (int i = 0; i < n; i++) sent += mqttPublishRaw(topic, body.data(), body.size() - 1, false);
  std::printf("%d %u %d %d %u %d\n", sent, (unsigned)g_free, ping(), subscribe(), (unsigned)state.heapdiag.iMqttDropsTotal, g_asked);
}
"""


def text(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def option_lines(section, option):
    cp = configparser.RawConfigParser(strict=False, comment_prefixes=(";", "#"), inline_comment_prefixes=(";",))
    cp.read_string(text(REPO / "platformio.ini"))
    return [ln.strip() for ln in cp.get(section, option, fallback="").splitlines() if ln.strip()]


def library_gate():
    """EMC_MIN_FREE_MEMORY as esp32-combo gets it, None when the library default applies."""
    if "${env.build_flags}" not in option_lines("env:esp32-combo", "build_flags"):
        return None
    if any("EMC_MIN_FREE_MEMORY" in ln for s in ("env", "env:esp32", "env:esp32-combo") for ln in option_lines(s, "build_unflags")):
        return None
    if any("EMC_MIN_FREE_MEMORY" in ln for ln in option_lines("env:esp32-combo", "build_flags")):
        raise AssertionError("set EMC_MIN_FREE_MEMORY in [env] only")
    m = [int(x) for ln in option_lines("env", "build_flags") for x in re.findall(r"-D\s*EMC_MIN_FREE_MEMORY=(\d+)", ln)]
    if len(m) > 1:
        raise AssertionError("EMC_MIN_FREE_MEMORY is set more than once in [env]")
    return m[0] if m else None


class PublishRoom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = Path(tempfile.mkdtemp(prefix="mqtt_room_"))
        cls.addClassCleanup(shutil.rmtree, d, True)
        (d / "Arduino.h").write_text(ARDUINO_H, encoding="utf-8")
        ino = text(FW / "MQTTstuff.ino")
        room = re.search(r"^static bool mqttHasRoom\(.*?^\}", ino, re.M | re.S)   # absent on a revision before the drip fix
        body = (room[0] + "\n" if room else "") + re.search(r"^bool mqttPublishRaw\(.*?^\}", ino, re.M | re.S)[0]
        gate = library_gate()
        parts = ["#define ARDUINO_ARCH_ESP8266 1"] + ([f"#define EMC_MIN_FREE_MEMORY {gate}"] if gate is not None else [])
        parts += [f'#include "{(LIB_SRC / "Packets" / n).as_posix()}"' for n in ("RemainingLength.cpp", "StringUtil.cpp", "Packet.cpp")]
        cpp = d / "room.cpp"
        cpp.write_text("\n".join(parts) + "\n" + MAIN.replace("@@CODE@@", body), encoding="utf-8")
        inc = [str(d), str(LIB_SRC)]
        cls.exe = hostcc.compile_cpp(cpp, d / "room.exe", gcc_flags=[f"-I{i}" for i in inc], cl_flags=[f'/I"{i}"' for i in inc])
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    def run_raw(self, free, block, psram=0, payload=100, count=1, status=0, connected=1):
        args = (free, block, psram, payload, count, status, connected)
        out = subprocess.run([str(self.exe), *map(str, args)], capture_output=True, text=True, check=True)
        return tuple(map(int, out.stdout.split()))   # sent, free heap left, ping, subscribe, hd_mqtt_drops, library asked

    def run_case(self, *args, **kw):
        sent, left, ping, sub, *_ = self.run_raw(*args, **kw)
        return sent, left, bool(ping), bool(sub)

    def sent_and_drops(self, *args, **kw):
        r = self.run_raw(*args, **kw)
        return r[0], r[4]

    def test_small_block_with_enough_free_heap_works(self):
        for block in (7668, 8180, 8692, 10740, 15348):   # seen on the bench while MQTT was refused
            for payload in (4, 1105):                    # 1105: the largest discovery config
                with self.subTest(block=block, payload=payload):
                    sent, _, ping, sub = self.run_case(30000, block, payload=payload)
                    self.assertEqual((sent, ping, sub), (1, True, True))

    def test_free_heap_floor_counts_the_packet(self):
        need = 12 + 100   # topic + payload
        self.assertEqual(self.run_case(FLOOR + need, 20000)[0], 1)
        self.assertEqual(self.run_case(FLOOR + need - 1, 20000)[0], 0)

    def test_block_must_hold_the_packet(self):
        self.assertEqual(self.run_case(40000, 12 + 1105 + 512 + 1000, payload=1105)[0], 1)
        self.assertEqual(self.run_case(40000, 2100, payload=1700)[0], 0)

    def test_stalled_broker_stops_at_the_floor_and_ping_still_passes(self):
        for payload in (10, 1105):
            with self.subTest(payload=payload):
                sent, left, ping, sub = self.run_case(35000, 8180, payload=payload, count=5000)
                self.assertGreater(sent, 0)
                self.assertLess(sent, 5000)
                self.assertGreaterEqual(left, FLOOR - 64)   # 64: header and list node of the last packet
                self.assertTrue(ping and sub)

    def test_online_status_passes_below_the_free_heap_floor(self):
        self.assertEqual(self.sent_and_drops(9000, 7668, payload=6, status=1), (1, 0))
        self.assertEqual(self.sent_and_drops(9000, 7668, payload=6), (0, 1), "another topic of the same size must be refused")

    def test_online_status_still_needs_a_block(self):
        self.assertEqual(self.sent_and_drops(9000, 500, payload=6, status=1), (0, 1))

    def test_every_refusal_counts_once(self):
        self.assertEqual(self.sent_and_drops(30000, 8180), (1, 0))
        self.assertEqual(self.sent_and_drops(20000, 8180, count=5), (0, 5), "free heap below the floor")
        self.assertEqual(self.sent_and_drops(40000, 700, payload=300, count=3), (0, 3), "no block for the packet")
        self.assertEqual(self.sent_and_drops(40000, 1500, count=2), (0, 2), "block below the 2048 of the library")

    def test_the_firmware_says_no_where_the_library_would(self):   # ADR-403: mqttCanSend() trusts the answer of mqttHasRoom()
        for payload, status in ((6, 1), (100, 0), (244, 0), (1105, 0)):
            for block in (700, 767, 768, 1500, 2047, 2048, 2200, 4000):
                with self.subTest(payload=payload, block=block):
                    r = self.run_raw(40000, block, payload=payload, status=status)
                    self.assertEqual(r[0], r[5], "the firmware saw room, the library did not")
                    self.assertEqual(r[0], int(block >= max(2048, 12 + payload + 512)))

    def test_without_a_connection_nothing_counts(self):
        self.assertEqual(self.sent_and_drops(20000, 8180, connected=0), (0, 0))
        self.assertEqual(self.sent_and_drops(40000, 20000, connected=0), (0, 0))

    def test_with_psram_nothing_is_refused_as_before(self):
        sent, _, ping, sub = self.run_case(9000, 1500, psram=2000000, payload=1105)
        self.assertEqual((sent, ping, sub), (1, True, True))


class Wiring(unittest.TestCase):
    def test_the_online_status_is_the_only_publish_on_the_status_topic(self):
        calls = re.findall(r"mqttPublishRaw\(MQTTPubNamespace,[^\n]*", text(FW / "MQTTstuff.ino"))
        self.assertEqual(len(calls), 1, calls)
        self.assertIn('"online"', calls[0])

    def test_the_counter_is_in_device_info(self):
        self.assertIn('je.field(F("hd_mqtt_drops"),       snap->st.heapdiag.iMqttDropsTotal);', text(FW / "restAPI.ino"))

    def test_floor_follows_the_rest_and_critical_limits(self):
        m = re.search(r"PUBLISH_FREE_FLOOR = (\d+)U \+ (\d+)U \+ 4U \* 1600U;", text(FW / "MQTTstuff.ino"))
        self.assertIsNotNone(m, "no free heap floor in mqttHasRoom()")
        rest = re.search(r"REST_RMAX\s*=\s*(\d+)", text(FW / "restGateDiag.h"))[1]
        crit = re.search(r"#define HEAP_CRITICAL_THRESHOLD\s+(\d+)", text(FW / "helperStuff.ino"))[1]
        self.assertEqual((m[1], m[2]), (rest, crit))
        self.assertEqual(int(m[1]) + int(m[2]) + 6400, FLOOR)

    def test_the_library_measures_the_larger_of_heap_and_psram(self):
        branch = re.search(r"#if defined\(ARDUINO_ARCH_ESP32\)(.*?)#elif", text(LIB_SRC / "Helpers.h"), re.S)[1]
        self.assertIn("std::max(ESP.getMaxAllocHeap(), ESP.getMaxAllocPsram())", branch)


if __name__ == "__main__":
    unittest.main(verbosity=2)
