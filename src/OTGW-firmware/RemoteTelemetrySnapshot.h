// Remote telemetry: reading the settings file for the daily snapshot (M7 of the flip review 2026-12-02).
//
// The first version read a line with readBytesUntil('\n', line, 191): a line longer than the buffer was cut and the REST of it was read as the next
// line, so a fragment of a long value (a webhook URL, a free text) was parsed as a key and recorded as a raw field name. Pure part, host-compilable,
// tested by tests/test_remote_telemetry_races.py:
//   snapshotReadLine()  always consumes the whole line; what does not fit is dropped and `cut` says so;
//   snapshotParseLine() splits  "key": value,  into key and value (quotes and the trailing comma removed); a cut line gets the value "(cut)",
//                       never its tail.
#pragma once
#include <cstddef>
#include <cstring>

namespace rtel {

// next() returns the next byte of the file or a negative number at the end. Returns false at the end of the file when no byte was read.
template <class Next>
inline bool snapshotReadLine(Next &&next, char *line, size_t cap, size_t &len, bool &cut) {
  len = 0;
  cut = false;
  bool any = false;
  int c;
  while ((c = next()) >= 0) {
    any = true;
    if (c == '\n') break;
    if (len + 1 < cap) line[len++] = (char)c;
    else cut = true;
  }
  line[len] = 0;
  return any;
}

// "key": value,   ->  key, value. False when the line is no key line.
inline bool snapshotParseLine(char *line, bool cut, char *key, size_t keyCap, char *val, size_t valCap) {
  char *k = strchr(line, '"');
  if (!k) return false;
  char *ke = strchr(k + 1, '"');
  if (!ke) return false;
  char *colon = strchr(ke, ':');
  if (!colon) return false;
  size_t kl = (size_t)(ke - k - 1);
  if (kl >= keyCap) kl = keyCap - 1;
  memcpy(key, k + 1, kl);
  key[kl] = 0;
  if (cut) {                                    // the end of the line is gone: the value is not known, and its tail is never a field
    strncpy(val, "(cut)", valCap - 1);
    val[valCap - 1] = 0;
    return true;
  }
  char *v = colon + 1;
  while (*v == ' ') v++;
  size_t vl = strlen(v);
  while (vl && (v[vl - 1] == ',' || v[vl - 1] == '\r' || v[vl - 1] == ' ')) vl--;
  if (vl >= 2 && v[0] == '"' && v[vl - 1] == '"') { v++; vl -= 2; }
  if (vl >= valCap) vl = valCap - 1;
  memcpy(val, v, vl);
  val[vl] = 0;
  return true;
}

}  // namespace rtel
