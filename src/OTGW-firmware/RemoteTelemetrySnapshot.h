// Remote telemetry: reading the settings file for the daily snapshot (M7 of the flip review 2026-12-02).
//
// The first version read a line with readBytesUntil('\n', line, 191): a line longer than the buffer was cut and the REST of it was read as the next
// line, so a fragment of a long value (a webhook URL, a free text) was parsed as a key and recorded as a raw field name. Pure part, host-compilable,
// tested by tests/test_remote_telemetry_races.py:
//   snapshotReadLine()  always consumes the whole line; what does not fit is dropped and `cut` says so;
//   snapshotParseLine() splits  "key": value,  into key and value (quotes and the trailing comma removed); a cut line gets the value "(cut)",
//                       never its tail.
// TASK-3341 (ADR-336), also tested by tests/test_location_setting_3341.py:
//   locationWireName()  maps locationlat/lon and satweatherlat/lon (any case) to the wire names SATweatherlat/SATweatherlon, the names
//                       every telemetry decoder and dashboard reads; every other name is returned unchanged;
//   SnapshotLocation    the settings file carries both location pairs (dual-write); the snapshot reports one pair: an old key is held
//                       back until the end of the file and dropped when the new key was in the file.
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

// Case-insensitive equality, no locale and no libc dependency (this header also compiles on the host).
inline bool eqi(const char *a, const char *b) {
  for (; *a && *b; a++, b++) {
    char x = *a, y = *b;
    if (x >= 'A' && x <= 'Z') x = (char)(x + 32);
    if (y >= 'A' && y <= 'Z') y = (char)(y + 32);
    if (x != y) return false;
  }
  return *a == *b;
}

// 0 = not a location key, 1 = latitude, 2 = longitude; isOld = one of the two satweather names.
inline int locationAxis(const char *field, bool &isOld) {
  isOld = false;
  if (eqi(field, "locationlat")) return 1;
  if (eqi(field, "locationlon")) return 2;
  isOld = true;
  if (eqi(field, "satweatherlat")) return 1;
  if (eqi(field, "satweatherlon")) return 2;
  isOld = false;
  return 0;
}

inline const char *locationWireName(const char *field) {
  bool isOld;
  const int axis = locationAxis(field, isOld);
  return axis == 1 ? "SATweatherlat" : axis == 2 ? "SATweatherlon" : field;
}

class SnapshotLocation {
 public:
  // True when the line is held back (an old key): the caller does not report it now. A new key is reported at once, as its wire name.
  bool hold(const char *key, const char *val) {
    bool isOld;
    const int axis = locationAxis(key, isOld);
    if (axis == 0) return false;
    const int i = axis - 1;
    if (!isOld) { sawNew_[i] = true; return false; }
    strncpy(oldVal_[i], val, sizeof(oldVal_[i]) - 1);
    oldVal_[i][sizeof(oldVal_[i]) - 1] = 0;
    haveOld_[i] = true;
    return true;
  }
  // After the last line: the held old keys whose new key never came, through emit(key, value). Returns how many.
  template <class Emit>
  unsigned release(Emit &&emit) {
    unsigned n = 0;
    for (int i = 0; i < 2; i++) {
      if (haveOld_[i] && !sawNew_[i]) { emit(i == 0 ? "SATweatherlat" : "SATweatherlon", oldVal_[i]); n++; }
    }
    return n;
  }

 private:
  bool sawNew_[2] = {false, false};
  bool haveOld_[2] = {false, false};
  char oldVal_[2][32] = {{0}, {0}};
};

}  // namespace rtel
