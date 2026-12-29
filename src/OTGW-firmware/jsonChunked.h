/*
***************************************************************************
**  Program  : jsonChunked.h
**  Version  : v2.0.0-beta.1049
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  TRUE chunked / pull-based JSON streaming for the ESP32-S3 REST path
**  (TASK-883). The real fix for the under-flood cbuf "Failed to allocate"
**  resize storm that the alpha.216 heap-tier backpressure gate only MITIGATES.
**
**  WHY: restBeginStream() (webServerCompat.h) writes a whole response into one
**  contiguous AsyncResponseStream cbuf. Under an 8-16 worker flood the internal-
**  RAM heap fragments below the response size, every cbuf grow fails, and
**  AsyncResponseStream::write() logs "Failed to allocate" per write through the
**  slow esp_diagnostics hook until async_tcp misses the 30 s watchdog. The gate
**  caps concurrency; it does not remove the whole-response buffer.
**
**  HOW: AsyncChunkedResponse pulls the body in TCP-window-sized pieces. Its
**  filler is called repeatedly with a monotonically increasing `index` (= bytes
**  produced so far; WebResponses.cpp AsyncChunkedResponse::_fillBuffer passes
**  _filledLength) and must return bytes [index, index+maxLen). We re-run a
**  single-pass JsonEmit closure each call into a WINDOWING Print sink that
**  discards bytes < index and captures [index, index+maxLen). Peak memory is one
**  ~1460 B window plus the small std::function/snapshot the closure owns; there
**  is NO whole-response contiguous buffer, so the resize storm cannot occur even
**  when the heap is fragmented below the response size. Returning 0 ends the
**  response; the piece that reached the end is remembered, so the call after it
**  returns 0 without another run.
**
**  COST: O(n^2) in response size (each window re-serializes from byte 0 up to its
**  end). n is a few KB and windows are ~1460 B, so ~response/1460 passes; the
**  same re-serialize-per-window trade ADR-145 made (with the now-removed ArduinoJson
**  path), here on JsonEmit. The deliberate "no whole buffer" vs "re-serialize" choice.
**
**  DETERMINISM CONTRACT (critical): the emit closure MUST produce byte-identical
**  output on every call. If a field's TEXT WIDTH changes between window passes
**  (e.g. freeheap 95828 -> 100240, uptime ticking a second, a live temperature),
**  the byte offsets shift and the window misaligns -> corrupt JSON on the wire.
**    - Request-STABLE state (settings.*, config) may be read live: it does not
**      change during the few milliseconds a single response streams.
**    - Any VOLATILE field (heap, uptime, millis-derived, live OT/sensor telemetry,
**      perf counters) MUST be captured in a SNAPSHOT that the closure owns (a
**      heap object captured by value/shared_ptr in the lambda), so every re-run
**      reads the same frozen value. The snapshot is small and fixed-size — far
**      cheaper and non-fragmenting versus the whole-response cbuf it replaces.
**
**  CONCURRENCY: the backpressure gate admits up to REST_MAX_INFLIGHT responses,
**  whose filler callbacks interleave over time as TCP windows ACK. The window
**  sink is stack-local per call (no sharing). Any snapshot MUST be per-response
**  heap (owned by the closure), never file-static, or concurrent chunked
**  responses would clobber each other.
**
**  CHECK (safety net, not a reason to read a volatile value live): each run
**  computes a checksum over the bytes that were sent before and compares it with
**  the one of the earlier pieces. Different, or shorter than what was sent: the
**  connection is broken off without the closing piece, so the client sees a
**  failed answer and never a complete one with wrong bytes. That is right for a
**  setting that is saved during the answer; a value that changes by itself
**  belongs in the snapshot, or the answer breaks off too often.
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.
***************************************************************************
*/

#ifndef JSONCHUNKED_H
#define JSONCHUNKED_H

#include <Arduino.h>
#include <functional>
#include <memory>
#include <ESPAsyncWebServer.h>
#include "jsonEmit.h"

// From webServerCompat.h (single per-request context, safe under async_tcp
// serialization for the binding step; the filler runs later from the async path).
extern AsyncWebServerRequest* currentRequest;
extern bool                   g_responseSent;
void webApplyHeaders(AsyncWebServerResponse* resp);
void webNoteShift(const char* route);   // restAPI.ino: counts and logs an answer that was broken off by the check below
inline void webAnswerNoMemory(AsyncWebServerResponse* resp);   // webServerCompat.h

// Windowing Print sink: receives the FULL response byte stream from a re-run of
// the emit closure, but only copies the bytes that fall in [winStart, winStart+cap)
// into `out`. Bytes before winStart advance the logical position and are dropped;
// bytes at/after winStart fill `out` until it is full (further bytes are counted
// but dropped). written() is how many landed in this window (0 => index is at or
// past the end of the response => the response is complete).
// It also keeps a checksum (32-bit FNV-1a: one changed byte always gives another value) of all bytes up to the end of this window.
class RestChunkWindow : public Print {
public:
  RestChunkWindow(uint8_t* out, size_t cap, size_t winStart)
    : _out(out), _cap(cap), _start(winStart), _pos(0), _written(0) {}

  size_t write(uint8_t b) override {
    put(b);
    return 1;
  }
  size_t write(const uint8_t* buf, size_t size) override {
    for (size_t i = 0; i < size; ++i) put(buf[i]);
    return size;
  }
  using Print::write;

  size_t written() const { return _written; }

  static constexpr uint32_t SUM_START = 2166136261u;
  uint32_t sum() const { return _sum; }                                   // of the bytes [0, winStart + written)
  bool     sameStart(uint32_t sent) const { return _pos >= _start && (_pos == _start ? _sum : _before) == sent; }
  bool     atEnd() const { return _start + _written >= _pos; }            // nothing is left for a next window

private:
  void put(uint8_t b) {
    if (_pos == _start) _before = _sum;
    if (_pos < _start) add(b);
    else if (_written < _cap) { _out[_written++] = b; add(b); }
    ++_pos;
  }
  void add(uint8_t b) { _sum = (_sum ^ b) * 16777619u; }

  uint8_t* _out;
  size_t   _cap;
  size_t   _start;
  size_t   _pos;       // logical byte position in the full response
  size_t   _written;   // bytes copied into _out this window
  uint32_t _sum    = SUM_START;
  uint32_t _before = SUM_START;   // _sum at winStart
};

// The emit closure: writes the COMPLETE JSON response via the given JsonEmit on
// every call. Must be deterministic (see DETERMINISM CONTRACT above).
using RestEmitFn = std::function<void(JsonEmit&)>;

// One answer that is being sent in pieces.
struct RestPieces {
  RestEmitFn             emit;
  AsyncWebServerRequest* request;                       // currentRequest is another request by the time a later piece is asked for
  uint32_t               sent   = RestChunkWindow::SUM_START;   // checksum of the bytes sent so far
  bool                   ended  = false;                // the last piece reached the end
  bool                   broken = false;

  RestPieces(RestEmitFn e, AsyncWebServerRequest* r) : emit(std::move(e)), request(r) {}

  size_t fill(uint8_t* buf, size_t maxLen, size_t index) {
    if (broken) return RESPONSE_TRY_AGAIN;
    if (ended)  return 0;
    RestChunkWindow win(buf, maxLen, index);
    JsonEmit je(win);
    emit(je);
    if (!win.sameStart(sent)) {
      broken = true;
      webNoteShift(request->url().c_str());
      // abort(), not close(): close() deletes the request, and this answer with it, while this function still runs
      if (request->client()) request->client()->abort();
      return RESPONSE_TRY_AGAIN;                        // not 0: that would write the closing piece of a complete answer
    }
    sent  = win.sum();
    ended = win.atEnd();
    return win.written();
  }
};

// Send `emitFn`'s JSON as a true chunked response (no whole-response buffer).
// Sends exactly once; no-op if the request already sent. The closure is moved
// into a shared_ptr so it (and any snapshot it captured) lives across all the
// async filler calls and is freed when the response object is destroyed.
inline void restSendChunked(const char* contentType, RestEmitFn emitFn) {
  if (!currentRequest || g_responseSent) return;
  auto pieces = std::make_shared<RestPieces>(std::move(emitFn), currentRequest);
  AsyncWebServerResponse* resp = currentRequest->beginChunkedResponse(
      contentType,
      [pieces](uint8_t* buf, size_t maxLen, size_t index) -> size_t { return pieces->fill(buf, maxLen, index); });
  if (!resp) return;            // alloc failure: leave unsent (handler may 503)
  webApplyHeaders(resp);
  currentRequest->send(resp);
  g_responseSent = true;
}

//=====[ TASK-3788: an answer sent entry by entry ]==============================
// For an answer that is a list of small entries with live values. Nothing is built twice and nothing is stored: the only thing kept
// between two pieces is the number of the next entry. Each entry goes out whole, in one piece, so a value that changes halfway cannot
// break the JSON (restSendChunked() above needs a snapshot for that).
//
// ENTRY(out, n) writes entry n, or nothing when it has nothing to say, and returns false past the last one. Entry numbers must not
// depend on live values. Head and tail are entries too. GUARD is constructed for each piece and gone before the piece is sent.
//
// Three outcomes per piece: bytes; 0 when all entries are out, which ends the answer; or a broken connection, when one entry does not
// fit an empty piece. Waiting for a larger piece is not one of them: the library spends a credit on each call and only acknowledged data
// gives it back, so it would stop calling and the browser would wait. The static_assert keeps that case out of a normal build.
static constexpr size_t REST_ENTRY_MAX = 256;                               // longest entry with its comma; the test measures the real one
static constexpr size_t REST_PIECE_MIN = CONFIG_LWIP_TCP_MSS / 2 - 8;       // write_send_buffs() asks for no smaller piece (3.11.2)
static_assert(REST_ENTRY_MAX <= REST_PIECE_MIN, "an entry may not fit the smallest piece the web library asks for");

class RestEntryWindow : public Print {
public:
  RestEntryWindow(uint8_t* out, size_t cap) : _out(out), _cap(cap) {}
  size_t write(uint8_t b) override { return write(&b, 1); }
  size_t write(const uint8_t* buf, size_t size) override {
    if (_full || size > _cap - _len) { _full = true; return 0; }
    memcpy(_out + _len, buf, size);
    _len += size;
    return size;
  }
  using Print::write;
  size_t length() const { return _len; }
  bool   full() const { return _full; }

private:
  uint8_t* _out;
  size_t   _cap;
  size_t   _len  = 0;
  bool     _full = false;
};

// Puts a comma in front of the first byte, so an entry that writes nothing leaves no comma.
class RestEntryComma : public Print {
public:
  RestEntryComma(Print& out, bool comma) : _out(out), _comma(comma) {}
  size_t write(uint8_t b) override { return write(&b, 1); }
  size_t write(const uint8_t* buf, size_t size) override {
    if (_comma && size > 0) { _comma = false; _out.print(','); }
    return _out.write(buf, size);
  }
  using Print::write;

private:
  Print& _out;
  bool   _comma;
};

typedef bool (*RestEntryFn)(Print& out, uint16_t n);

// One piece: whole entries from `next` on, as many as fit.
template <RestEntryFn ENTRY, class GUARD>
size_t restFillEntries(AsyncWebServerRequest* request, uint16_t& next, uint8_t* buf, size_t maxLen) {
  GUARD guard;
  (void)guard;
  RestEntryWindow win(buf, maxLen);
  for (;;) {
    const size_t whole = win.length();
    const bool   more  = ENTRY(win, next);
    if (win.full()) {
      if (whole > 0) return whole;                 // this entry comes first in the next piece
      // abort(), not close(): close() deletes the request, and this answer with it, while this function still runs. After abort() lwIP
      // reports the error through the event queue and the clean-up comes later.
      if (request->client()) request->client()->abort();
      return RESPONSE_TRY_AGAIN;                   // not 0: that would write the closing piece of a complete answer
    }
    if (!more) return win.length();
    next++;
  }
}

template <RestEntryFn ENTRY, class GUARD>
void restSendEntries(const char* contentType) {
  if (!currentRequest || g_responseSent) return;
  AsyncWebServerRequest* const request = currentRequest;   // currentRequest is not this request any more when a later piece is asked for
  uint16_t next = 0;
  auto filler = [request, next](uint8_t* buf, size_t maxLen, size_t) mutable -> size_t {
    return restFillEntries<ENTRY, GUARD>(request, next, buf, maxLen);
  };
  AsyncWebServerResponse* resp = nullptr;
  try {
    resp = request->beginChunkedResponse(contentType, filler);
    webApplyHeaders(resp);
  } catch (const std::bad_alloc&) {   // as restOpenStream(): nothing else catches it, and that ends the firmware
    webAnswerNoMemory(resp);
    return;
  }
  request->send(resp);
  g_responseSent = true;
}

#endif // JSONCHUNKED_H

/***************************************************************************
*
* This program is free software: you can redistribute it and/or modify
* it under the terms of the GNU General Public License as published by
* the Free Software Foundation, either version 3 of the License, or
* (at your option) any later version.
*
* This program is distributed in the hope that it will be useful,
* but WITHOUT ANY WARRANTY; without even the implied warranty of
* MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
* GNU General Public License for more details.
*
* You should have received a copy of the GNU General Public License
* along with this program. If not, see <https://www.gnu.org/licenses/>.
*
****************************************************************************
*/
