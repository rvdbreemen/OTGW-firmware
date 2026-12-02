// Remote telemetry: the line buffer of the debug tee (M5 of the flip review 2026-12-02, TASK-3135 AC2 follow-up).
//
// The tee copies every debug byte into one line buffer; the buffer is scrubbed (SSID, MAC, host names, addresses) and then recorded.
// Two things went wrong with the first version:
//   1. Every task appended without a lock while the flush scrubbed the buffer in place on another task (a torn length, a half scrubbed line).
//   2. A full buffer was flushed at exactly its last byte, so an address or the SSID that straddled the border was cut in two and neither half
//      matched the scrub.
// This header is the pure part (no FreeRTOS, host-compilable, tested by tests/test_remote_telemetry_tee.py): the caller holds the recorder lock around
// put() and flushAll(); a full buffer is cut after the last delimiter and the unfinished token is carried to the next line.
#pragma once
#include <cstddef>
#include <cstring>

namespace rtel {

// A delimiter ends a token that the scrub could match. '.', ':' and '-' are NOT delimiters: they sit inside addresses, MACs and host names.
inline bool teeDelimiter(char c) {
  return c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == ',' || c == ';' || c == '=' || c == '"' || c == '\'' || c == '[' || c == ']' ||
         c == '(' || c == ')' || c == '{' || c == '}' || c == '<' || c == '>' || c == '/' || c == '\\' || c == '|';
}

// How many bytes of a FULL buffer to flush: up to and including the last delimiter. No delimiter in the whole buffer: all of it
// (a single token longer than the buffer cannot be an address or a name that the scrub knows).
inline size_t teeCutPoint(const char *buf, size_t len) {
  for (size_t i = len; i > 0; i--)
    if (teeDelimiter(buf[i - 1])) return i;
  return len;
}

// Where to cut a line that lost bytes: after the last delimiter. The unfinished token before the loss (a first half of the SSID, say) is
// dropped with it, because its other half is gone and the scrub could not match what is left. No delimiter: nothing is kept.
inline size_t teeKeepPoint(const char *buf, size_t len) {
  for (size_t i = len; i > 0; i--)
    if (teeDelimiter(buf[i - 1])) return i;
  return 0;
}

template <size_t N>
struct TeeLine {
  char buf[N];
  size_t len = 0;
  bool dropping = false;   // M5 (second read): a byte of this line was lost; the rest of the line is not recorded

  // Append one byte. flush(char *chunk, size_t n) gets a chunk that it may scrub in place; it is called at a newline (the whole line)
  // and when the buffer is full (up to the last delimiter; the rest stays in the buffer for the next call).
  template <class Flush>
  void put(char c, Flush &&flush) {
    if (dropping) {
      if (c != '\n') return;   // the line lost a byte: skip to its end
      dropping = false;
    }
    if (len < N) buf[len++] = c;
    if (c == '\n') {
      flush(buf, len);
      len = 0;
    } else if (len == N) {
      const size_t cut = teeCutPoint(buf, len);
      flush(buf, cut);
      memmove(buf, buf + cut, len - cut);
      len -= cut;
    }
  }

  // A write of this line was lost (the recorder lock was busy): keep only the whole tokens before the loss and skip the rest of the line.
  // Dropping one byte and recording the following ones would split a known word (SSID, broker) so that the scrub misses both halves.
  void loseLine() {
    len = teeKeepPoint(buf, len);
    dropping = true;
  }

  // End of a line from the outside (remoteTelemetryTeeFlush()): flush what is there.
  template <class Flush>
  void flushAll(Flush &&flush) {
    // `dropping` stays set: only a real newline ends a line that lost bytes. Clearing it here would record the rest of that line, and a word
    // that was cut by the loss would reach the scrub in halves (security review of d0ba28fa2).
    if (!len) return;
    flush(buf, len);
    len = 0;
  }
};

}  // namespace rtel
