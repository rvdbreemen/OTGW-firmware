#!/usr/bin/env python3
"""TASK-3696 AC1: how long is MQTT away after a direct WiFi to Ethernet switch?

    python tests/test_mqtt_switch_to_wire_3696.py

Real code: the vendored espMqttClient (MqttClient.cpp, packets, parser) and handleMQTT() with its state machine.
Stubbed: the TCP socket below the client, the clock and the diagnostics.

What the socket does when the radio goes off, read in the sources of the core this firmware links (esp-idf 9bb7aa84fe,
esp-lwip ebabd6d7, versions.txt of framework-arduinoespressif32-libs):
  WiFi.disconnect() -> WIFI_EVENT_STA_DISCONNECTED -> esp_netif_action_disconnected() -> esp_netif_down_api():
  netif_set_addr(ANY) -> netif_do_ip_addr_changed() -> tcp_netif_ip_addr_changed() -> tcp_abort() for every connection
  from the old address. NetworkClient::connected() reads ECONNABORTED and answers false.
That happens on another task, so the abort comes a moment after the switch: scenario "aborted", with a delay.
Two scenarios without the abort bound the claim: "silent" (the socket takes data, nobody answers) and "full" (the send
buffer is full, nobody answers). "full" is the control: it must show the long wait, else this test proves nothing.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(os.environ.get("OTGW_REPO", Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(REPO / "tests"))
import hostcc  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
LIB = REPO / "src" / "libraries" / "espMqttClient" / "src"


def text(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def braced(src, head):
    m = re.search(head, src, re.M)
    if not m:
        raise AssertionError("not found: " + head)
    i, depth = src.index("{", m.start()), 0
    for k in range(i, len(src)):
        depth += (src[k] == "{") - (src[k] == "}")
        if depth == 0:
            return src[m.start():k + 1]
    raise AssertionError("unbalanced: " + head)


HELPERS = r"""#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdlib>
uint32_t millis();
#define EMC_GET_FREE_MEMORY() 1000000000
#define EMC_YIELD()
#define EMC_GENERATE_CLIENTID(x) snprintf(x, EMC_CLIENTID_LENGTH, "Client")
#define EMC_SEMAPHORE_TAKE()
#define EMC_SEMAPHORE_GIVE()
"""
LOGGING = "#pragma once\n#define emc_log_i(...)\n#define emc_log_e(...)\n#define emc_log_w(...)\n"
IPADDR = r"""#pragma once
#include <cstdint>
class IPAddress { public: uint32_t a = 0; IPAddress() {} IPAddress(uint32_t v) : a(v) {} IPAddress(uint8_t, uint8_t, uint8_t, uint8_t) {}
  operator uint32_t() const { return a; } };
"""

PRE = r"""
#include <algorithm>
#include <cstdarg>
#include <cstring>
#include <string>
#include "lib/MqttClient.cpp"
#include "lib/TypeDefs.cpp"
#include "lib/Packets/Packet.cpp"
#include "lib/Packets/Parser.cpp"
#include "lib/Packets/RemainingLength.cpp"
#include "lib/Packets/StringUtil.cpp"
#include "lib/MqttClientSetup.h"
static uint32_t g_now = 1000;
uint32_t millis() { return g_now; }
typedef uint8_t byte;
#ifdef _MSC_VER
static size_t strlcpy(char* d, const char* s, size_t n) { if (n) { strncpy(d, s, n - 1); d[n - 1] = 0; } return strlen(s); }
#endif
static long random(long a, long) { return a; }

// the socket: one connection at a time; a new one reaches the broker over the new interface and gets its CONNACK
struct Socket : espMqttClientInternals::Transport {
  bool open = false, aborted = false, dead = false, full = false;
  uint32_t ackAt = 0;
  bool connect(IPAddress, uint16_t) override { open = true; aborted = dead = full = false; ackAt = g_now + 20; return true; }
  bool connect(const char*, uint16_t p) override { return connect(IPAddress(), p); }
  size_t write(const uint8_t*, size_t n) override { return (!open || aborted || full) ? 0 : n; }
  int read(uint8_t* b, size_t) override {
    if (!open || aborted || dead || !ackAt || g_now < ackAt) return 0;
    ackAt = 0; b[0] = 0x20; b[1] = 2; b[2] = 0; b[3] = 0; return 4;
  }
  void stop() override { open = false; }
  bool connected() override { return open && !aborted; }
  bool disconnected() override { return !connected(); }
};
struct espMqttClient : MqttClientSetup<espMqttClient> {
  Socket s;
  espMqttClient() : MqttClientSetup(espMqttClientTypes::UseInternalTask::NO, 1, 1) { _transport = &s; }
};
static espMqttClient MQTTclient;

#define F(s) (s)
#define PSTR(s) (s)
#define CSTR(s) (s)
#define snprintf_P snprintf
#define MQTTDebugTln(...) ((void)0)
#define MQTTDebugTf(...) ((void)0)
#define MQTTDebugT(...) ((void)0)
#define MQTTDebug(...) ((void)0)
#define MQTTDebugf(...) ((void)0)
#define DebugTf(...) ((void)0)
#define DebugTln(...) ((void)0)
#define connProbe(x) ((void)0)
#define MQTT_NAME_DEFAULT "otgw-"
#define MQTT_ID_MAX_LEN 96
static void bootHeapTick() {} static void bootHeapFinish(const char*) {} static void heapBurstClose(const char*) {} static void heapBurstTick() {}
static void tickDiscoveryVerification() {} static void mqttV2MigrationTick() {} static void connStageTick() {} static void staleOverrideClearTick() {}
static void mqttRetryPendingSubscribes() {} static void publishActiveOverrides() {} static void publishBirthOnline() {}
static bool isUplinkUp() { return true; }          // a direct switch: never without an uplink
static uint32_t platformFreeHeap() { return 100000; } static uint32_t platformMaxFreeBlock() { return 50000; }
static void platformGetMacAddress(uint8_t*) {}
static bool platformResolveHost(const char*, IPAddress& out) { out = IPAddress(0x0A000001u); return true; }
static bool isValidIP(IPAddress ip) { return (uint32_t)ip != 0; }
struct { struct { bool bEnable = true; char sBroker[65] = "broker"; int iBrokerPort = 1883; char sUser[8] = ""; char sPasswd[8] = ""; } mqtt; } settings;
struct { struct { bool bConnected = false; uint32_t iLastConnectedMs = 0; } mqtt; } state;
static uint32_t MQTTbrokerIP = 0; static char MQTTbrokerResolvedFor[65] = "";
static const char* mqttBrokerIPText(char (&b)[16]) { return b; }
static int8_t reconnectAttempts = 0;
static char MQTTclientId[MQTT_ID_MAX_LEN], MQTTPubNamespace[64] = "OTGW/value/x";
static inline bool mqttBeginConnect() { return MQTTclient.connect(); }
"""

MAIN = r"""
static uint32_t g_connackAt = 0;
static void tick(uint32_t ms) { for (uint32_t e = g_now + ms; g_now < e; g_now += 10) handleMQTT(); }
int main(int, char** v) {
  const std::string sc = v[1]; const uint32_t late = atoi(v[2]), backlog = atoi(v[3]);
  MQTTclient.onConnect([](bool) { state.mqtt.bConnected = true; stateMQTT = MQTT_STATE_IS_CONNECTED; reconnectAttempts = 0; g_connackAt = g_now; });
  MQTTclient.onDisconnect([](espMqttClientTypes::DisconnectReason) { state.mqtt.bConnected = false; });
  stateMQTT = MQTT_STATE_INIT; tick(5000);
  if (!MQTTclient.connected()) { puts("precondition: not connected"); return 1; }
  const uint32_t t0 = g_now; g_connackAt = 0;
  Socket& s = MQTTclient.s;
  s.dead = true; if (sc == "full") s.full = true;          // from here nothing comes back on the old socket
  for (uint32_t i = 0; i < backlog; i++) MQTTclient.publish("t", 0, false, "1");
  stateMQTT = MQTT_STATE_INIT; handleMQTT();               // startMQTT() at the end of switchToEthernet()
  bool done = sc != "aborted";
  while (!g_connackAt && g_now - t0 < 400000) {
    if (!done && g_now - t0 >= late) { if (s.dead) s.aborted = true; done = true; }
    handleMQTT(); g_now += 10;
  }
  printf("%ld\n", g_connackAt ? (long)(g_connackAt - t0) : -1L);
  return 0;
}
"""


class SwitchToTheWire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        d = Path(tmp.name)
        shutil.copytree(LIB, d / "lib")
        parser = d / "lib/Packets/Parser.h"   # MSVC has no __attribute__; no code reads these structs as raw bytes
        parser.write_text(text(parser).replace("struct __attribute__((__packed__)) {", "struct {"), encoding="utf-8")
        (d / "lib/Helpers.h").write_text(HELPERS)
        (d / "lib/Logging.h").write_text(LOGGING)
        (d / "lib/Transport/ClientPosixIPAddress.h").write_text(IPADDR)
        mq = text(FW / "MQTTstuff.ino")
        states = re.search(r"^enum states_of_MQTT \{[^\n]*\n(enum states_of_MQTT stateMQTT[^\n]*)", mq, re.M).group(0)
        prog = "\n".join([PRE, text(FW / "safeTimers.h"), text(FW / "mqttBrokerAddress.h").replace("#include <Arduino.h>", ""),
                          states, braced(mq, r"^void handleMQTT\(\)\s*\{"), MAIN])
        (d / "p.cpp").write_text(prog, encoding="utf-8")
        cls.exe = hostcc.compile_cpp(d / "p.cpp", d / "p.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def ms(self, sc, late=0, backlog=0):
        out = subprocess.run([str(self.exe), sc, str(late), str(backlog)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout)
        t = int(out.stdout)
        print(f"{sc:8} abort after {late:4} ms, {backlog:2} waiting: CONNACK after {t / 1000:.1f} s")
        return t

    def test_back_within_seconds_as_the_core_aborts_the_old_connection(self):
        for late in (0, 100, 1000, 3000):
            for backlog in (0, 20):
                with self.subTest(late=late, backlog=backlog):
                    self.assertIn(self.ms("aborted", late, backlog), range(0, 15001))

    def test_back_within_seconds_even_without_the_abort(self):
        for backlog in (0, 20):
            with self.subTest(backlog=backlog):
                self.assertIn(self.ms("silent", 0, backlog), range(0, 15001))

    def test_control_a_full_send_buffer_without_the_abort_waits_long(self):
        self.assertGreater(self.ms("full", 0, 5), 60000)


if __name__ == "__main__":
    unittest.main()
