#!/usr/bin/env python3
"""TASK-3812 (ADR-394): a request from a port that was used shortly before gets a connection at once.

The test compiles the REAL lwIP core of the framework (framework-espidf, the C files) with the REAL functions between
[tcp-reuse:start] and [tcp-reuse:end] of platform_esp32.h, and sends it whole IP packets. A small server answers and closes
first, so the connection ends in TIME-WAIT as on the gateway. Then a packet arrives on the same pair of addresses and
ports, and the test looks at what lwIP sends back.

"stock" runs the same packets without our listener: there a new request gets a bare ACK and no connection, which is the bug.
With a platform_esp32.h without the block (set OTGW_PLATFORM_H to an old one) the "fixed" run behaves as stock and is red.

Not proven here: the order of raw_input() and tcp_input() in the PREBUILT library, and what clients really send. The test
bench shows both. The public headers of the source and of the prebuilt library are compared, see test_same_lwip.
Run: python tests/test_tcp_port_reuse_3812.py
"""
import filecmp
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import hostcc  # noqa: E402

PLATFORM_H = Path(os.environ.get("OTGW_PLATFORM_H", REPO / "src" / "libraries" / "Platform" / "src" / "platform_esp32.h"))
FSEXPLORER = REPO / "src" / "OTGW-firmware" / "FSexplorer.ino"
START, END = "// [tcp-reuse:start]", "// [tcp-reuse:end]"
CORE = "init def inet_chksum ip mem memp netif pbuf raw stats sys tcp tcp_in tcp_out timeouts".split()
V4 = "icmp ip4 ip4_addr ip4_frag".split()
V6 = "icmp6 inet6 ip6 ip6_addr ip6_frag nd6".split()
OLD = """
struct PlatformTcpReuse { unsigned opened, clientLow, ownLow; };   // no block in this platform_esp32.h: nothing is registered
inline PlatformTcpReuse &platformTcpReuseState() { static PlatformTcpReuse s = { 0, 0, 0 }; return s; }
inline bool platformTcpReuseBegin() { return false; }
"""

LWIPOPTS = """
#pragma once
/* Host build of the lwIP core for one test. Sizes as in the sdkconfig of the framework, where the test depends on them. */
#ifdef __cplusplus
extern "C" {
#endif
void t_need_lock(void); unsigned int t_isn(void); void *t_malloc(size_t n);
#ifdef __cplusplus
}
#endif
#define NO_SYS 1
#define SYS_LIGHTWEIGHT_PROT 0
#define LWIP_TIMERS 0
#define ESP_LWIP 1
#define LWIP_SOCKET 0
#define LWIP_NETCONN 0
#define LWIP_NETIF_API 0
#define LWIP_IPV4 1
#define LWIP_IPV6 1
#define LWIP_IPV6_MLD 0
#define LWIP_IPV6_REASS 0
#define LWIP_IPV6_FRAG 0
#define LWIP_IPV6_AUTOCONFIG 0
#define LWIP_IPV6_SEND_ROUTER_SOLICIT 0
#define LWIP_IPV6_DUP_DETECT_ATTEMPTS 0
#define ESP_ND6_QUEUEING 0
#define IP_REASSEMBLY 0
#define IP_FRAG 0
#define LWIP_ARP 0
#define LWIP_ETHERNET 0
#define LWIP_UDP 0
#define LWIP_DHCP 0
#define LWIP_DNS 0
#define LWIP_IGMP 0
#define LWIP_RAW 1
#define LWIP_TCP 1
#define LWIP_STATS 0
#define LWIP_HAVE_LOOPIF 0
#define LWIP_NETIF_LOOPBACK 0
#define MEM_LIBC_MALLOC 1
#define MEMP_MEM_MALLOC 1
#define MEM_ALIGNMENT 8
#define mem_clib_malloc t_malloc
#define MEMP_NUM_TCP_PCB 16
#define MEMP_NUM_RAW_PCB 16
#define TCP_MSS 1436
#define TCP_WND 5760
#define TCP_SND_BUF 5760
#define TCP_LISTEN_BACKLOG 1
#define TCP_MSL 60000
#define SO_REUSE 1
#define CHECKSUM_CHECK_IP 0
#define CHECKSUM_CHECK_TCP 0
#define CHECKSUM_CHECK_ICMP 0
#define CHECKSUM_CHECK_ICMP6 0
#define LWIP_ASSERT_CORE_LOCKED() t_need_lock()
#define LWIP_HOOK_TCP_ISN(l, lp, r, rp) t_isn()
"""
CC_H = """
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
void t_assert(const char *what);
#ifdef __cplusplus
}
#endif
#define LWIP_PLATFORM_DIAG(x)
#define LWIP_PLATFORM_ASSERT(x) t_assert(x)
#define LWIP_NO_UNISTD_H 1
#define LWIP_RAND() 4u
#define PACK_STRUCT_USE_INCLUDES 1
"""

HARNESS = r"""
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vector>
#include "lwip/init.h"
#include "lwip/netif.h"
#include "lwip/raw.h"
#include "lwip/ip.h"
#include "lwip/ip4.h"
#include "lwip/ip6.h"
#include "lwip/sys.h"
#include "lwip/priv/tcp_priv.h"

static int g_lock = 1, g_bad = 0, g_mallocs = 0, g_failMalloc = 0;
static u32_t g_ms = 0, g_isn = 0;
extern "C" {
void t_need_lock(void) { if (g_lock != 1) { g_bad++; printf("BAD|no core lock\n"); } }
void t_assert(const char *what) { g_bad++; printf("BAD|%s\n", what); }
unsigned int t_isn(void) { return g_isn; }
void *t_malloc(size_t n) { g_mallocs++; if (g_failMalloc) return nullptr; return malloc(n); }
u32_t sys_now(void) { return g_ms; }
}
#undef LOCK_TCPIP_CORE
#undef UNLOCK_TCPIP_CORE
#define LOCK_TCPIP_CORE()   do { if (g_lock) { g_bad++; printf("BAD|lock taken twice\n"); } g_lock = 1; } while (0)
#define UNLOCK_TCPIP_CORE() do { g_lock = 0; } while (0)
//@@CODE@@

// ---- the wire
struct Seen { u8_t flags; u32_t seq, ack; u16_t len, port; };
static std::vector<Seen> g_out;
static netif g_nif;
static ip_addr_t g_gw4, g_pc4, g_gw6, g_gw6b, g_pc6;
static void see(pbuf *p, u16_t ipLen) {
  std::vector<u8_t> b(p->tot_len);
  pbuf_copy_partial(p, b.data(), p->tot_len, 0);
  const u8_t proto = ipLen == 20 ? b[9] : b[6];
  if (proto != IP_PROTO_TCP) return;
  const u8_t *t = b.data() + ipLen;
  auto r32 = [](const u8_t *x) { return ((u32_t)x[0] << 24) | ((u32_t)x[1] << 16) | ((u32_t)x[2] << 8) | x[3]; };
  Seen s = { (u8_t)(t[13] & 0x3f), r32(t + 4), r32(t + 8), (u16_t)(b.size() - ipLen - (t[12] >> 4) * 4), (u16_t)((t[2] << 8) | t[3]) };
  g_out.push_back(s);
}
static err_t out4(netif *, pbuf *p, const ip4_addr_t *) { see(p, 20); return ERR_OK; }
static err_t out6(netif *, pbuf *p, const ip6_addr_t *) { see(p, 40); return ERR_OK; }
static err_t outLink(netif *, pbuf *) { return ERR_OK; }
static err_t nifInit(netif *n) {
  n->name[0] = 't'; n->name[1] = '0'; n->mtu = 1500; n->output = out4; n->output_ip6 = out6; n->linkoutput = outLink;
  return ERR_OK;
}
// A TCP packet of the client. cut > 0: the first buffer holds only the IP header and cut bytes of the TCP header.
static void sendTcp(bool v6, u16_t cport, u8_t flags, u32_t seq, u32_t ack, u16_t len = 0, u16_t cut = 0, u8_t ipOpt = 0) {
  const u16_t ipLen = v6 ? 40 : 20 + ipOpt, tot = ipLen + 20 + len;
  std::vector<u8_t> b(tot, 0);
  if (v6) {
    b[0] = 0x60; b[4] = (u8_t)((20 + len) >> 8); b[5] = (u8_t)(20 + len); b[6] = IP_PROTO_TCP; b[7] = 64;
    memcpy(&b[8], ip_2_ip6(&g_pc6)->addr, 16); memcpy(&b[24], ip_2_ip6(&g_gw6)->addr, 16);
  } else {
    b[0] = (u8_t)(0x40 | (ipLen / 4)); b[2] = (u8_t)(tot >> 8); b[3] = (u8_t)tot; b[8] = 64; b[9] = IP_PROTO_TCP;
    memcpy(&b[12], &ip_2_ip4(&g_pc4)->addr, 4); memcpy(&b[16], &ip_2_ip4(&g_gw4)->addr, 4);
    for (u8_t i = 0; i < ipOpt; i++) b[20 + i] = 1;   // "no operation"
  }
  u8_t *t = &b[ipLen];
  auto w32 = [](u8_t *x, u32_t v) { x[0] = (u8_t)(v >> 24); x[1] = (u8_t)(v >> 16); x[2] = (u8_t)(v >> 8); x[3] = (u8_t)v; };
  t[0] = (u8_t)(cport >> 8); t[1] = (u8_t)cport; t[2] = 0; t[3] = 80; w32(t + 4, seq); w32(t + 8, ack);
  t[12] = 0x50; t[13] = flags; t[14] = 0xff; t[15] = 0xff;
  const u16_t first = cut ? ipLen + cut : tot;
  pbuf *p = pbuf_alloc(PBUF_RAW, first, PBUF_RAM);
  memcpy(p->payload, b.data(), first);
  if (first < tot) {
    pbuf *q = pbuf_alloc(PBUF_RAW, tot - first, PBUF_RAM);
    memcpy(q->payload, b.data() + first, tot - first);
    pbuf_cat(p, q);
  }
  g_out.clear();
  ip_input(p, &g_nif);
}
static const char *reply() {
  if (g_out.empty()) return "NONE";
  const u8_t f = g_out.back().flags;
  return (f & TCP_RST) ? "RST" : (f & TCP_SYN) ? "SYNACK" : "ACK";
}

// ---- the server: takes a request, answers g_answer bytes and closes first, as our web server does
static tcp_pcb *g_listen = nullptr, *g_srv = nullptr;
static u32_t g_answer = 100, g_got = 0, g_left = 0;
static void more(tcp_pcb *t) {
  static u8_t body[1436];
  while (g_left) {
    const u16_t n = (u16_t)LWIP_MIN(g_left, sizeof(body));
    if (tcp_sndbuf(t) < n || tcp_write(t, body, n, TCP_WRITE_FLAG_COPY) != ERR_OK) break;
    g_left -= n;
  }
  if (g_left == 0 && g_srv) { g_srv = nullptr; tcp_arg(t, nullptr); tcp_recv(t, nullptr); tcp_sent(t, nullptr); tcp_err(t, nullptr); tcp_close(t); }
  else tcp_output(t);
}
static err_t onSent(void *, tcp_pcb *t, u16_t) { if (g_srv) more(t); return ERR_OK; }
static void onErr(void *, err_t) { g_srv = nullptr; }
static err_t onRecv(void *, tcp_pcb *t, pbuf *p, err_t) {
  if (!p) return ERR_OK;
  g_got += p->tot_len; tcp_recved(t, p->tot_len); pbuf_free(p);
  g_left = g_answer; more(t); return ERR_OK;
}
static err_t onAccept(void *, tcp_pcb *t, err_t) {
  g_srv = t; tcp_recv(t, onRecv); tcp_sent(t, onSent); tcp_err(t, onErr); return ERR_OK;
}
static void listenOn(const ip_addr_t *ip) {
  if (g_listen) { tcp_close(g_listen); g_listen = nullptr; }
  if (!ip) return;
  tcp_pcb *t = tcp_new_ip_type(IPADDR_TYPE_ANY);
  ip_set_option(t, SOF_REUSEADDR);
  if (tcp_bind(t, ip, 80) != ERR_OK) { g_bad++; printf("BAD|bind\n"); }
  g_listen = tcp_listen(t); tcp_accept(g_listen, onAccept);
}
static int count(tcp_pcb *l) { int n = 0; for (; l; l = l->next) n++; return n; }

// ---- one whole request: true when the answer came in full and the connection ended in TIME-WAIT
struct Conn { bool v6; u16_t port; u32_t cnext, snext; };
static bool finish(Conn &c, u32_t synSeq, bool synIsSent = false) {
  if (!synIsSent) sendTcp(c.v6, c.port, TCP_SYN, synSeq, 0);
  if (g_out.empty() || g_out.back().flags != (TCP_SYN | TCP_ACK) || g_out.back().ack != synSeq + 1) return false;
  c.cnext = synSeq + 1; c.snext = g_out.back().seq + 1;
  const u32_t start = c.snext;
  sendTcp(c.v6, c.port, TCP_ACK, c.cnext, c.snext);
  g_got = 0;
  sendTcp(c.v6, c.port, TCP_ACK | TCP_PSH, c.cnext, c.snext, 40);
  c.cnext += 40;
  bool fin = false;
  for (int guard = 0; guard < 4000 && !fin && !g_out.empty(); guard++) {
    for (const Seen &s : g_out) if (s.seq == c.snext) { c.snext += s.len; if (s.flags & TCP_FIN) { c.snext++; fin = true; } }
    if (!fin) sendTcp(c.v6, c.port, TCP_ACK, c.cnext, c.snext);
  }
  sendTcp(c.v6, c.port, TCP_ACK | TCP_FIN, c.cnext, c.snext);
  c.cnext++;
  return fin && g_got == 40 && c.snext - start == g_answer + 1 && tcp_tw_pcbs && tcp_tw_pcbs->rcv_nxt == c.cnext && tcp_tw_pcbs->snd_nxt == c.snext;
}
static void clean() { g_srv = nullptr; while (tcp_active_pcbs) tcp_abort(tcp_active_pcbs); while (tcp_tw_pcbs) tcp_abort(tcp_tw_pcbs); }
static unsigned c0[3];
static void mark() { const PlatformTcpReuse &r = platformTcpReuseState(); c0[0] = r.opened; c0[1] = r.clientLow; c0[2] = r.ownLow; }
// name|reply|connections in TIME-WAIT|active connections|opened|client number low|own number low
static void show(const char *name) {
  const PlatformTcpReuse &r = platformTcpReuseState();
  printf("%s|%s|%d|%d|%u|%u|%u\n", name, reply(), count(tcp_tw_pcbs), count(tcp_active_pcbs), (unsigned)r.opened - c0[0],
         (unsigned)r.clientLow - c0[1], (unsigned)r.ownLow - c0[2]);
}
static Conn ended(bool v6 = false, u32_t cisn = 1000000, u32_t sisn = 5000000, u16_t port = 50000) {
  clean(); g_isn = sisn;
  Conn c = { v6, port, 0, 0 };
  if (!finish(c, cisn)) { g_bad++; printf("BAD|the first request did not finish\n"); }
  g_isn = c.snext + 100000;      // our own number of a later connection
  mark(); return c;
}

int main(int argc, char **argv) {
  const bool fixed = argc > 1 && !strcmp(argv[1], "fixed");
  lwip_init();
  ip4_addr_t ip, mask, gw; IP4_ADDR(&ip, 192, 0, 2, 1); IP4_ADDR(&mask, 255, 255, 255, 0); IP4_ADDR(&gw, 192, 0, 2, 254);
  netif_add(&g_nif, &ip, &mask, &gw, nullptr, nifInit, ip_input);
  IP_ADDR4(&g_gw4, 192, 0, 2, 1); IP_ADDR4(&g_pc4, 192, 0, 2, 9);
  IP_ADDR6_HOST(&g_gw6, 0x20010db8, 0, 0, 1); IP_ADDR6_HOST(&g_pc6, 0x20010db8, 0, 0, 9);
  netif_ip6_addr_set(&g_nif, 0, ip_2_ip6(&g_gw6)); netif_ip6_addr_set_state(&g_nif, 0, IP6_ADDR_PREFERRED);
  IP_ADDR6_HOST(&g_gw6b, 0x20010db8, 0, 0, 2);
  netif_ip6_addr_set(&g_nif, 1, ip_2_ip6(&g_gw6b)); netif_ip6_addr_set_state(&g_nif, 1, IP6_ADDR_PREFERRED);
  netif_set_default(&g_nif); netif_set_link_up(&g_nif); netif_set_up(&g_nif);
  if (fixed) {
    g_lock = 0;
    g_failMalloc = 1; const bool none = platformTcpReuseBegin(); g_failMalloc = 0;
    const bool first = platformTcpReuseBegin(); const int m = g_mallocs;
    const bool again = platformTcpReuseBegin();
    printf("BEGIN|%d|%d|%d|%d\n", none, first, again, g_mallocs - m);
    g_lock = 1;
  }
  listenOn(IP_ANY_TYPE);
  Conn c;

  c = ended(); sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("new");
  c = ended(); { const u32_t s = c.cnext + 100000; printf("new_answer|%d\n", finish(c, s)); }
  c = ended(); sendTcp(0, c.port, TCP_SYN, c.cnext + 1, 0); show("client_plus_1");
  c = ended(); sendTcp(0, c.port, TCP_SYN, c.cnext, 0); show("client_equal");
  c = ended(); sendTcp(0, c.port, TCP_SYN, c.cnext - 5000, 0); show("client_lower");
  c = ended(); sendTcp(0, c.port, TCP_SYN | TCP_ECE | TCP_CWR, c.cnext + 100000, 0); show("syn_ecn");
  c = ended(); sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0, 0, 0, 4); show("ip_option");

  // old packets before a new connection
  c = ended(); sendTcp(0, c.port, TCP_SYN, 1000000, 0); show("old_syn");
  c = ended(); sendTcp(0, c.port, TCP_ACK | TCP_PSH, c.cnext - 41, c.snext, 40); show("old_data");
  c = ended(); sendTcp(0, c.port, TCP_ACK, c.cnext, c.snext); show("old_ack");
  // the same old packets while the new connection runs: it stays, takes no old data and still answers
  for (int k = 0; k < 3; k++) {
    c = ended(); const u32_t n = c.cnext + 100000, oldNext = c.cnext, oldS = c.snext;
    sendTcp(0, c.port, TCP_SYN, n, 0);
    if (g_out.empty() || !(g_out.back().flags & TCP_SYN)) { printf("during_%d|no connection\n", k); continue; }
    const u32_t s = g_out.back().seq + 1;
    sendTcp(0, c.port, TCP_ACK, n + 1, s); g_got = 0;
    if (k == 0) sendTcp(0, c.port, TCP_SYN, 1000000, 0);
    if (k == 1) sendTcp(0, c.port, TCP_ACK | TCP_PSH, oldNext - 41, oldS, 40);
    if (k == 2) sendTcp(0, c.port, TCP_ACK, oldNext, oldS);
    const unsigned stale = g_got; const int act = count(tcp_active_pcbs);
    sendTcp(0, c.port, TCP_ACK | TCP_PSH, n + 1, s, 40);
    printf("during_%d|%u|%d|%u\n", k, stale, act, (unsigned)g_got);
  }
  // a delayed SYN with a higher number opens an entry; the client did not ask for it and resets it
  c = ended(); { const u32_t n = c.cnext + 100000; sendTcp(0, c.port, TCP_SYN, n, 0); sendTcp(0, c.port, TCP_RST, n + 1, 0); show("reset_by_client"); }

  // other flags
  c = ended(); sendTcp(0, c.port, TCP_SYN | TCP_ACK, c.cnext + 100000, c.snext); show("syn_ack");
  c = ended(); sendTcp(0, c.port, TCP_SYN | TCP_RST, c.cnext + 100000, 0); show("syn_rst");
  c = ended(); sendTcp(0, c.port, TCP_SYN | TCP_FIN, c.cnext + 100000, 0); show("syn_fin");
  // another client port, and only the right one of two
  c = ended(); sendTcp(0, 50001, TCP_SYN, c.cnext + 100000, 0); show("other_port");
  // a second computer with the same port number, and the same computer on another address of the gateway
  c = ended(); { const ip_addr_t pc = g_pc4; IP_ADDR4(&g_pc4, 192, 0, 2, 10); sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("other_client"); g_pc4 = pc; }
  c = ended(true); { const ip_addr_t here = g_gw6; g_gw6 = g_gw6b; sendTcp(1, c.port, TCP_SYN, c.cnext + 100000, 0); show("other_own_address"); g_gw6 = here; }
  c = ended(); { Conn d = { false, 50002, 0, 0 }; if (!finish(d, 7000000)) printf("BAD|second request\n"); mark();
    sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("one_of_two"); printf("left_port|%u\n", tcp_tw_pcbs ? tcp_tw_pcbs->remote_port : 0); }
  // nobody listens, or only on another address
  c = ended(); listenOn(nullptr); sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("no_listener"); listenOn(IP_ANY_TYPE);
  c = ended(); { ip_addr_t o; IP_ADDR4(&o, 192, 0, 2, 77); listenOn(&o); sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("listener_elsewhere"); listenOn(IP_ANY_TYPE); }
  c = ended(); listenOn(&g_gw4); sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("listener_here"); listenOn(IP_ANY_TYPE);

  // our own number
  c = ended(); g_isn = c.snext; sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("own_equal");
  c = ended(); g_isn = c.snext + 1; sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("own_plus_1");
  // a large file just before: 60 kB in 10 ms, while our number rises by 250 per ms; 300 ms later there is room
  g_answer = 60000; c = ended(); g_isn = 5000000 + 10 * 250; sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("large_at_once");
  g_isn = 5000000 + 310 * 250; mark(); sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("large_later"); g_answer = 100;

  // numbers that wrap: the client up, the client down, our own
  c = ended(0, 0xFFFFFF00u); sendTcp(0, c.port, TCP_SYN, 0x00010000u, 0); show("wrap_client_up");
  c = ended(0, 0xFFFFFFF0u); sendTcp(0, c.port, TCP_SYN, 0xFFFFFF00u, 0); show("wrap_client_down");
  c = ended(0, 1000000, 0xFFFFFF00u); g_isn = 0x00010000u; sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("wrap_own");

  c = ended(); sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0, 0, 16); show("split_header");
  c = ended(true); sendTcp(1, c.port, TCP_SYN, c.cnext + 100000, 0); show("v6_new");
  c = ended(true); sendTcp(1, c.port, TCP_SYN, c.cnext - 5000, 0); show("v6_lower");
  c = ended(true); sendTcp(0, c.port, TCP_SYN, c.cnext + 100000, 0); show("v6_then_v4");
  clean();
  printf("BAD_TOTAL|%d\n", g_bad);
  return 0;
}
"""

# name: (reply, TIME-WAIT, active, opened, client number low, own number low) with our listener
FIXED = {
    "new": "SYNACK|0|1|1|0|0", "client_plus_1": "SYNACK|0|1|1|0|0",
    "client_equal": "RST|1|0|0|1|0",            # lwIP: a SYN inside the window of the finished connection gets a reset
    "client_lower": "ACK|1|0|0|1|0", "syn_ecn": "SYNACK|0|1|1|0|0", "ip_option": "SYNACK|0|1|1|0|0",
    "old_syn": "ACK|1|0|0|1|0", "old_data": "ACK|1|0|0|0|0", "old_ack": "NONE|1|0|0|0|0",
    "reset_by_client": "NONE|0|0|1|0|0",
    "syn_ack": "ACK|1|0|0|0|0", "syn_rst": "NONE|1|0|0|0|0", "syn_fin": "ACK|1|0|0|0|0",
    "other_port": "SYNACK|1|1|0|0|0", "one_of_two": "SYNACK|1|1|1|0|0",
    "other_client": "SYNACK|1|1|0|0|0", "other_own_address": "SYNACK|1|1|0|0|0",
    "no_listener": "ACK|1|0|0|0|0", "listener_elsewhere": "ACK|1|0|0|0|0", "listener_here": "SYNACK|0|1|1|0|0",
    "own_equal": "ACK|1|0|0|0|1", "own_plus_1": "SYNACK|0|1|1|0|0",
    "large_at_once": "ACK|1|0|0|0|1", "large_later": "SYNACK|0|1|1|0|0",
    "wrap_client_up": "SYNACK|0|1|1|0|0", "wrap_client_down": "ACK|1|0|0|1|0", "wrap_own": "SYNACK|0|1|1|0|0",
    "split_header": "NONE|1|0|0|0|0",
    "v6_new": "SYNACK|0|1|1|0|0", "v6_lower": "ACK|1|0|0|1|0", "v6_then_v4": "SYNACK|1|1|0|0|0",
}
OPENS = [k for k, v in FIXED.items() if v.split("|")[3] == "1" and k != "reset_by_client"]

# One condition of the decision taken out per line; the case that must notice it.
MUTANTS = {
    "any packet with SYN": ("(TCP_SYN | TCP_ACK | TCP_RST | TCP_FIN)) != TCP_SYN", "TCP_SYN) != TCP_SYN", "syn_ack"),
    "client number not checked": ("!TCP_SEQ_GT(lwip_ntohl(h->seqno), tw->rcv_nxt)", "false", "client_lower"),
    "client number compared without wrapping": ("!TCP_SEQ_GT(lwip_ntohl(h->seqno), tw->rcv_nxt)", "lwip_ntohl(h->seqno) <= tw->rcv_nxt", "wrap_client_down"),
    "client number may be equal": ("!TCP_SEQ_GT(lwip_ntohl(h->seqno), tw->rcv_nxt)", "TCP_SEQ_LT(lwip_ntohl(h->seqno), tw->rcv_nxt)", "client_equal"),
    "own number not checked": ("!TCP_SEQ_GT(tcp_next_iss(tw), tw->snd_nxt)", "false", "own_equal"),
    "listener not checked": (" || !platformTcpReuseHasListener(localPort)", "", "no_listener"),
    "address of the listener not checked": ("if (ip_addr_eq(&l->local_ip, ip_current_dest_addr()) || ip_addr_isany(&l->local_ip)) return true;", "return true;", "listener_elsewhere"),
    "port of the client not checked": ("tw->remote_port == remotePort && ", "", "other_port"),
    "address of the client not checked": ("ip_addr_eq(&tw->remote_ip, ip_current_src_addr()) && ", "", "other_client"),
    "own address not checked": (" && ip_addr_eq(&tw->local_ip, ip_current_dest_addr())", "", "other_own_address"),
    "header length not checked": ("if (p->len < ipLen + TCP_HLEN) return 0;", "", "split_header"),
    "IP header taken as 20 bytes": ("const uint16_t ipLen = ip_current_header_tot_len();", "const uint16_t ipLen = 20;", "v6_new"),
}


def lwip_source():
    core = Path(os.environ.get("PLATFORMIO_CORE_DIR") or Path.home() / ".platformio")
    return core / "packages" / "framework-espidf" / "components" / "lwip" / "lwip" / "src"


def block():
    text = PLATFORM_H.read_text(encoding="utf-8")
    return text[text.index(START):text.index(END)] if START in text else OLD


class Build:
    """The lwIP objects are compiled once; every variant of our code only compiles the harness."""
    dir = objs = incs = None

    @classmethod
    def prepare(cls):
        if cls.objs is not None:
            return
        cls.tmp = tempfile.TemporaryDirectory(prefix="tcpreuse-")
        cls.dir = Path(cls.tmp.name)
        arch = cls.dir / "inc" / "arch"
        arch.mkdir(parents=True)
        (cls.dir / "inc" / "lwipopts.h").write_text("#include <stddef.h>\n" + LWIPOPTS, encoding="utf-8")
        (arch / "cc.h").write_text(CC_H, encoding="utf-8")
        (arch / "bpstruct.h").write_text("#ifdef _MSC_VER\n#pragma warning(disable: 4103)\n#endif\n#pragma pack(push, 1)\n", encoding="utf-8")
        (arch / "epstruct.h").write_text("#pragma pack(pop)\n", encoding="utf-8")
        src = lwip_source()
        cls.incs = [cls.dir / "inc", src / "include"]
        files = [src / "core" / f"{n}.c" for n in CORE] + [src / "core" / "ipv4" / f"{n}.c" for n in V4] + \
                [src / "core" / "ipv6" / f"{n}.c" for n in V6]
        cc, detail = hostcc.choose()
        objdir = cls.dir / "obj"
        objdir.mkdir()
        if cc == "cl":
            inc = " ".join(f'/I"{i}"' for i in cls.incs)
            (cls.dir / "files.rsp").write_text("\n".join(f'"{f}"' for f in files), encoding="utf-8")
            r = subprocess.run(f'call "{detail}" >nul && cl /nologo /c /W0 {inc} /Fo:"{objdir}\\\\" @"{cls.dir / "files.rsp"}"',
                               shell=True, cwd=cls.dir, capture_output=True, text=True)
            if r.returncode:
                raise AssertionError("lwIP does not compile:\n" + r.stdout[-3000:] + r.stderr[-1000:])
            cls.objs = [objdir / f"{f.stem}.obj" for f in files]
        else:
            c = "clang" if cc.startswith("clang") else "gcc"   # the C compiler that goes with the choice of hostcc
            for f in files:
                subprocess.run([c, "-w", "-c", *(f"-I{i}" for i in cls.incs), "-o", str(objdir / f"{f.stem}.o"), str(f)], check=True)
            cls.objs = [objdir / f"{f.stem}.o" for f in files]

    @classmethod
    def run(cls, name, code, mode):
        cls.prepare()
        exe = cls.dir / f"{name}.exe"
        if not exe.exists():
            cpp = cls.dir / f"{name}.cpp"
            cpp.write_text(HARNESS.replace("//@@CODE@@", code), encoding="utf-8")
            hostcc.compile_cpp(cpp, exe, includes=cls.incs, sources=cls.objs, gcc_flags=("-w",), cl_flags=("/W0",))
        r = subprocess.run([str(exe), mode], capture_output=True, text=True, timeout=60)
        out = dict(line.split("|", 1) for line in r.stdout.splitlines() if "|" in line and not line.startswith("BAD|"))
        return r.returncode, out, [line for line in r.stdout.splitlines() if line.startswith("BAD|")]


@unittest.skipUnless(hostcc.pick(), "no host C++ compiler")
@unittest.skipUnless((lwip_source() / "core" / "tcp_in.c").exists(), "NOT TESTED: no lwIP source in framework-espidf of PLATFORMIO_CORE_DIR")
class RealLwip(unittest.TestCase):
    maxDiff = None

    def test_stock_lwip_does_not_answer_a_new_request(self):
        rc, out, bad = Build.run("real", block(), "stock")
        self.assertEqual((rc, bad), (0, []))
        for name in OPENS:
            with self.subTest(name):
                want = {"client_plus_1": "RST", "one_of_two": "ACK"}.get(name, "ACK")   # +1 lies inside the old window
                self.assertEqual(out[name].split("|")[0], want)
                self.assertEqual(out[name].split("|")[2], "0", "stock lwIP opened a connection")
        self.assertEqual(out["new_answer"], "0")

    def test_every_case_with_the_listener(self):
        rc, out, bad = Build.run("real", block(), "fixed")
        self.assertEqual((rc, bad), (0, []))
        self.assertEqual({k: out.get(k) for k in FIXED}, FIXED)
        self.assertEqual(out["left_port"], "50002")
        self.assertEqual(out["BAD_TOTAL"], "0")

    def test_the_new_connection_gets_its_whole_answer(self):
        self.assertEqual(Build.run("real", block(), "fixed")[1]["new_answer"], "1")

    def test_old_packets_do_not_disturb_the_new_connection(self):
        out = Build.run("real", block(), "fixed")[1]
        for k in range(3):   # bytes of the old packet given to the server | active connections | bytes of the new request
            self.assertEqual(out[f"during_{k}"], "0|1|40")

    def test_register_without_memory_then_once(self):
        # false without memory, true, true again, and the second call asks for no memory
        self.assertEqual(Build.run("real", block(), "fixed")[1].get("BEGIN"), "0|1|1|0")

    def test_every_condition_is_needed(self):
        code = block()
        for i, (name, (old, new, case)) in enumerate(MUTANTS.items()):
            with self.subTest(name):
                self.assertEqual(code.count(old), 1, "the text of this condition changed")
                out = Build.run(f"mutant{i}", code.replace(old, new), "fixed")[1]
                self.assertNotEqual(out.get(case), FIXED[case], f"nothing noticed: {name}")


class Source(unittest.TestCase):
    def test_same_lwip(self):
        """The public headers of the source we compile are those of the prebuilt library in the firmware."""
        src = lwip_source() / "include" / "lwip"
        lib = src.parents[6] / "framework-arduinoespressif32-libs" / "esp32s3" / "include" / "lwip" / "lwip" / "src" / "include" / "lwip"
        if not src.exists() or not lib.exists():
            self.skipTest("NOT TESTED: framework-espidf or the prebuilt library is not installed")
        names = [p.relative_to(lib) for p in lib.rglob("*.h")]
        self.assertGreater(len(names), 50)
        self.assertEqual([str(n) for n in names if not (src / n).exists() or not filecmp.cmp(lib / n, src / n, shallow=False)], [])

    def test_callback_takes_no_lock_logs_nothing_and_asks_no_memory(self):
        code = re.sub(r"//[^\n]*", "", block())
        body = code[code.index("platformTcpReuseHasListener"):code.index("inline bool platformTcpReuseBegin")]
        for word in ("LOCK_TCPIP_CORE", "Debug", "ESP_LOG", "log_", "malloc", "new ", "pbuf_"):
            self.assertNotIn(word, body)

    def test_registered_before_the_web_server_listens(self):
        code = re.sub(r"//[^\n]*", "", FSEXPLORER.read_text(encoding="utf-8"))
        start = code[code.index("void startWebserver(){"):]
        start = start[:start.index("\n}")]
        self.assertIn("platformTcpReuseBegin()", start)
        self.assertLess(start.index("platformTcpReuseBegin()"), start.index("server.begin()"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
