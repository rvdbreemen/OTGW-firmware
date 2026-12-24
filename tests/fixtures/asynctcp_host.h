// Host stand-in for lwIP and FreeRTOS, so the whole real AsyncTCP.cpp compiles on a PC (tests/test_espasyncws_accept_patch.py).
// What matters for the test behaves as in lwIP: tcp_abort() calls the error callback at once, tcp_close() calls none.
// Every allocation is tracked and never really freed, so a use or a second delete of a deleted object is seen for sure.
#pragma once
#include <cinttypes>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <new>
#include <string>
#include <type_traits>
#include <utility>
#ifdef _MSC_VER
#define __attribute__(x)
#endif

// ---- memory
struct LiveBlock { void *p; std::size_t n; };
static LiveBlock g_live[4096];
static std::size_t g_failSize = 0;   // allocations of this size fail ...
static int g_failSkip = 0;           // ... after this many of them succeeded
static int g_doubleDelete = 0;
static bool memFails(std::size_t n) { return g_failSize && n == g_failSize && g_failSkip-- <= 0; }
static void *memGet(std::size_t n) {
  void *p = std::malloc(n ? n : 1);
  for (LiveBlock &b : g_live) if (!b.p) { b = {p, n}; return p; }
  std::abort();
}
static void memPut(void *p) {
  if (!p) return;
  for (LiveBlock &b : g_live) if (b.p == p) { std::memset(p, 0xDD, b.n); b.p = nullptr; return; }
  g_doubleDelete++;
}
static bool isLive(const void *p) { for (LiveBlock &b : g_live) if (b.p == p) return true; return false; }
static int liveOf(std::size_t n) { int c = 0; for (LiveBlock &b : g_live) if (b.p && b.n == n) c++; return c; }
void *operator new(std::size_t n) { if (memFails(n)) throw std::bad_alloc(); return memGet(n); }
void *operator new(std::size_t n, const std::nothrow_t &) noexcept { return memFails(n) ? nullptr : memGet(n); }
void operator delete(void *p) noexcept { memPut(p); }
void operator delete(void *p, std::size_t) noexcept { memPut(p); }
void operator delete(void *p, const std::nothrow_t &) noexcept { memPut(p); }

// ---- ESP-IDF and FreeRTOS
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_FAIL -1
#define ESP_IDF_VERSION_MAJOR 5
#define CONFIG_ASYNC_TCP_USE_WDT 0
static int64_t esp_timer_get_time() { return 1000000; }
typedef void *SemaphoreHandle_t;
typedef void *TaskHandle_t;
typedef void (*TaskFunction_t)(void *);
typedef unsigned UBaseType_t;
typedef int BaseType_t;
#define pdTRUE 1
#define portMAX_DELAY 0xffffffffu
static int g_lockDepth = 0, g_deadlock = 0;
static SemaphoreHandle_t xSemaphoreCreateMutex() { static int m; return &m; }
static bool xSemaphoreTake(SemaphoreHandle_t m, uint32_t) { if (!m || g_lockDepth) g_deadlock++; g_lockDepth++; return true; }
static void xSemaphoreGive(SemaphoreHandle_t) { g_lockDepth--; }
static int xTaskCreatePinnedToCore(TaskFunction_t, const char *, uint32_t, void *, UBaseType_t, TaskHandle_t *t, BaseType_t) { static int h; *t = &h; return 1; }
static int xTaskCreate(TaskFunction_t, const char *, uint32_t, void *, UBaseType_t, TaskHandle_t *t) { static int h; *t = &h; return 1; }
static void xTaskNotifyGive(TaskHandle_t) {}
static uint32_t ulTaskNotifyTake(int, uint32_t) { return 0; }
static void vTaskDelete(TaskHandle_t) {}

// ---- lwIP
#define LWIP_IPV4 1
#define LWIP_IPV6 0
typedef int8_t err_t;
enum { ERR_OK = 0, ERR_MEM = -1, ERR_BUF = -2, ERR_TIMEOUT = -3, ERR_RTE = -4, ERR_INPROGRESS = -5, ERR_VAL = -6, ERR_WOULDBLOCK = -7,
       ERR_USE = -8, ERR_ALREADY = -9, ERR_ISCONN = -10, ERR_CONN = -11, ERR_IF = -12, ERR_ABRT = -13, ERR_RST = -14, ERR_CLSD = -15, ERR_ARG = -16 };
enum tcp_state { CLOSED = 0, LISTEN, SYN_SENT, SYN_RCVD, ESTABLISHED, FIN_WAIT_1, FIN_WAIT_2, CLOSE_WAIT, CLOSING, LAST_ACK, TIME_WAIT };
struct ip4_addr_t { uint32_t addr; };
typedef ip4_addr_t ip_addr_t;
#define IPADDR_TYPE_V4 0
#define IPADDR_TYPE_ANY 46
#define INADDR_ANY 0u
#define ip4_addr_set_zero(a) ((a)->addr = 0)
#define SOF_KEEPALIVE 8
struct pbuf { pbuf *next; void *payload; uint16_t len; uint16_t tot_len; };
struct tcp_pcb;
typedef err_t (*tcp_recv_fn)(void *, tcp_pcb *, pbuf *, err_t);
typedef err_t (*tcp_sent_fn)(void *, tcp_pcb *, uint16_t);
typedef void (*tcp_err_fn)(void *, err_t);
typedef err_t (*tcp_poll_fn)(void *, tcp_pcb *);
typedef err_t (*tcp_accept_fn)(void *, tcp_pcb *, err_t);
typedef err_t (*tcp_connected_fn)(void *, tcp_pcb *, err_t);
typedef void (*dns_found_callback)(const char *, const ip_addr_t *, void *);
struct tcp_pcb {
  int state; uint8_t so_options; uint32_t keep_idle, keep_intvl, keep_cnt; ip_addr_t remote_ip, local_ip; uint16_t remote_port, local_port;
  void *arg; tcp_recv_fn recv; tcp_sent_fn sent; tcp_err_fn errf; tcp_poll_fn poll; tcp_accept_fn accept; bool gone;
};
static int g_aborts = 0, g_closes = 0, g_usedGonePcb = 0;
static tcp_pcb *g_listen = nullptr, *g_lastPcb = nullptr;
static tcp_pcb *newPcb(int state) { tcp_pcb *p = (tcp_pcb *)std::calloc(1, sizeof(tcp_pcb)); p->state = state; return g_lastPcb = p; }   // never freed
static void use(tcp_pcb *p) { if (p->gone) g_usedGonePcb++; }
static void tcp_arg(tcp_pcb *p, void *a) { use(p); p->arg = a; }
static void tcp_recv(tcp_pcb *p, tcp_recv_fn f) { use(p); p->recv = f; }
static void tcp_sent(tcp_pcb *p, tcp_sent_fn f) { use(p); p->sent = f; }
static void tcp_err(tcp_pcb *p, tcp_err_fn f) { use(p); p->errf = f; }
static void tcp_poll(tcp_pcb *p, tcp_poll_fn f, uint8_t) { use(p); p->poll = f; }
static void tcp_accept(tcp_pcb *p, tcp_accept_fn f) { use(p); p->accept = f; }
static void lwipDrops(tcp_pcb *p, err_t why) {   // the end of tcp_abandon() and of a received RST: the pcb is gone, then the error callback
  use(p);
  tcp_err_fn f = p->errf; void *a = p->arg;
  p->gone = true;
  if (f) f(a, why);
}
static void tcp_abort(tcp_pcb *p) { g_aborts++; lwipDrops(p, ERR_ABRT); }
static err_t tcp_close(tcp_pcb *p) { use(p); g_closes++; p->gone = true; return ERR_OK; }
static err_t tcp_output(tcp_pcb *p) { use(p); return ERR_OK; }
static err_t tcp_write(tcp_pcb *p, const void *, uint16_t, uint8_t) { use(p); return ERR_OK; }
static void tcp_recved(tcp_pcb *p, uint16_t) { use(p); }
static err_t tcp_connect(tcp_pcb *p, const ip_addr_t *, uint16_t, tcp_connected_fn) { use(p); p->state = SYN_SENT; return ERR_OK; }
static err_t tcp_bind(tcp_pcb *p, const ip_addr_t *, uint16_t) { use(p); return ERR_OK; }
static tcp_pcb *tcp_listen_with_backlog(tcp_pcb *p, uint8_t) { p->state = LISTEN; return g_listen = p; }
static tcp_pcb *tcp_new_ip_type(uint8_t) { return newPcb(CLOSED); }
static uint16_t tcp_sndbuf(tcp_pcb *) { return 5744; }
static uint16_t tcp_mss(tcp_pcb *) { return 1436; }
static void tcp_nagle_disable(tcp_pcb *p) { use(p); }
static void tcp_nagle_enable(tcp_pcb *p) { use(p); }
static bool tcp_nagle_disabled(tcp_pcb *) { return true; }
static uint8_t pbuf_free(pbuf *) { return 1; }
static err_t dns_gethostbyname(const char *, ip_addr_t *, dns_found_callback, void *) { return ERR_INPROGRESS; }
struct tcpip_api_call_data { int unused; };
typedef err_t (*tcpip_api_call_fn)(tcpip_api_call_data *);
static err_t tcpip_api_call(tcpip_api_call_fn f, tcpip_api_call_data *d) { return f(d); }

#define async_tcp_log_e(...) ((void)0)
#define async_tcp_log_w(...) ((void)0)
#define async_tcp_log_i(...) ((void)0)
#define async_tcp_log_d(...) ((void)0)
#define async_tcp_log_v(...) ((void)0)
