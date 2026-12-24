// Driver of tests/test_espasyncws_accept_patch.py. AsyncTCP.cpp is the real file; the marker in main() becomes the real accept function of the web server.
#include "asynctcp_host.h"
#include "AsyncTCP.cpp"

static int g_slots = 0, g_disconnects = 0, g_errors = 0;
struct AsyncWebServer {};
struct AsyncWebServerRequest {   // as the real one: it holds a place, and the disconnect callback deletes the request and the client
  char pad[1001];                // a size that nothing else here has
  AsyncClient *_client;
  AsyncWebServerRequest(AsyncWebServer *, AsyncClient *c) : _client(c) {
    g_slots++;
    c->onError([](void *, AsyncClient *, int8_t) { g_errors++; }, this);
    c->onDisconnect([](void *r, AsyncClient *) { g_disconnects++; g_slots--; delete static_cast<AsyncWebServerRequest *>(r); }, this);
  }
  ~AsyncWebServerRequest() { _client->onDisconnect(nullptr); delete _client; }
};

static const std::size_t EV = sizeof(lwip_tcp_event_packet_t), CL = sizeof(AsyncClient), RQ = sizeof(AsyncWebServerRequest);
static int g_stale = 0, g_threw = 0;
static void failOn(std::size_t size, int skip = 0) { g_failSize = size; g_failSkip = skip; }

static void pump() {   // what the async_tcp task does
  while (lwip_tcp_event_packet_t *e = _get_async_event()) {
    if (e->client && !isLive(e->client)) { g_stale++; e->client = nullptr; }   // the firmware would use a deleted object here
    try { AsyncTCP_detail::handle_async_event(e); } catch (const std::bad_alloc &) { g_threw++; }
  }
}
static err_t arrive() { tcp_pcb *p = newPcb(ESTABLISHED); err_t r = g_listen->accept(g_listen->arg, p, ERR_OK); g_lastPcb = p; return r; }

static void report(const char *name, int extra = 0) {
  std::printf("%s aborts=%d threw=%d disconnects=%d slots=%d clients=%d requests=%d events=%d stale=%d faults=%d extra=%d\n", name, g_aborts, g_threw,
              g_disconnects, g_slots, liveOf(CL), liveOf(RQ), liveOf(EV), g_stale, g_doubleDelete + g_deadlock + g_usedGonePcb + (g_lockDepth != 0), extra);
  g_failSize = 0;
  g_aborts = g_threw = g_disconnects = g_slots = g_stale = g_doubleDelete = g_deadlock = g_usedGonePcb = g_errors = 0;
  if (_async_queue_mutex) while (lwip_tcp_event_packet_t *e = _get_async_event()) _free_event(e);   // no queue before the server has started
  for (LiveBlock &b : g_live) if (b.p && (b.n == EV || b.n == CL || b.n == RQ)) b.p = nullptr;   // a leak of one case is not counted again in the next
}

int main() {
  if (EV == CL || EV == RQ || CL == RQ) { std::printf("sizes are not unique\n"); return 1; }
  { AsyncClient never; }                                   // no server and no queue yet: the destructor must cope with that
  report("never_used");

  AsyncWebServer web;
  auto web_accept = @@LAMBDA@@;
  AsyncServer server((uint16_t)80);
  server.onClient(web_accept, &web);
  server.begin();
  if (!g_listen || !g_listen->accept) { std::printf("the server does not listen\n"); return 1; }

  { err_t r = arrive(); pump(); int up = g_slots; g_lastPcb->arg ? ((AsyncClient *)g_lastPcb->arg)->close() : void(); pump(); report("normal_close", r == ERR_OK && up == 1); }
  { arrive(); pump(); g_lastPcb->recv(g_lastPcb->arg, g_lastPcb, nullptr, ERR_OK); pump(); report("closed_by_browser"); }
  { arrive(); pump(); ((AsyncClient *)g_lastPcb->arg)->abort(); pump(); report("aborted_by_us"); }
  { arrive(); pump(); lwipDrops(g_lastPcb, ERR_RST); pump(); report("reset_by_browser"); }
  { arrive(); pump(); g_lastPcb->poll(g_lastPcb->arg, g_lastPcb); lwipDrops(g_lastPcb, ERR_RST); pump(); report("reset_with_waiting_events"); }

  { arrive(); failOn(RQ); pump(); report("no_memory_for_request"); }
  { arrive(); pump(); failOn(EV); lwipDrops(g_lastPcb, ERR_RST); pump(); report("no_memory_at_reset"); }
  { arrive(); pump(); failOn(EV); ((AsyncClient *)g_lastPcb->arg)->abort(); pump(); report("no_memory_at_abort"); }
  { arrive(); lwipDrops(g_lastPcb, ERR_RST); pump(); report("reset_before_accept"); }
  { arrive(); lwipDrops(g_lastPcb, ERR_RST); failOn(RQ); pump(); report("reset_before_accept_no_memory"); }
  { arrive(); arrive(); tcp_pcb *b = g_lastPcb; pump(); failOn(EV); lwipDrops(b, ERR_RST); pump(); int left = g_slots; g_failSize = 0; report("two_connections_one_reset", left); }

  { failOn(EV, 0); err_t r = arrive(); pump(); report("accept_no_first_event", r == ERR_ABRT); }
  { failOn(EV, 1); err_t r = arrive(); pump(); report("accept_no_second_event", r == ERR_ABRT); }
  { failOn(CL); err_t r = arrive(); pump(); report("accept_no_client", r == ERR_ABRT); }

  // a WebSocket deletes the client inside its own disconnect callback
  server.onClient([](void *, AsyncClient *c) { g_slots++; c->onDisconnect([](void *, AsyncClient *x) { g_disconnects++; g_slots--; delete x; }, nullptr); }, nullptr);
  { arrive(); pump(); ((AsyncClient *)g_lastPcb->arg)->close(); pump(); report("websocket_close"); }
  { arrive(); pump(); failOn(EV); lwipDrops(g_lastPcb, ERR_RST); pump(); report("websocket_no_memory_at_reset"); }

  // an outgoing connection has no reserve and still gets its error event
  { AsyncClient *c = new AsyncClient(); c->onError([](void *, AsyncClient *, int8_t) { g_errors++; }, nullptr); ip_addr_t a{1};
    c->connect(a, 80); _tcp_connected(c, g_lastPcb, ERR_OK); pump();
    lwipDrops(g_lastPcb, ERR_RST); pump(); int e = g_errors; delete c; report("outgoing_reset", e); }
  return 0;
}
