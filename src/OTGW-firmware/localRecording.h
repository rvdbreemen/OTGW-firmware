/*
***************************************************************************
**  Program  : localRecording.h
**  Version  : v2.0.0-beta.1038
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  What the local diagnostic recording shares with the REST routes and the
**  remote telemetry codec (TASK-2984, ADR-268): the start result and its text,
**  the persisted "DiagRecordingOn" setting, two limits and the redaction of
**  secrets. The recorder itself is the remote telemetry recorder's local ring
**  (RemoteTelemetryDevice.h, RecRing.h); ADR-268 retired the ADR-213 recorder.
**  Pure C++ with no Arduino or platform include, so host tests compile it.
**
**  TERMS OF USE: GNU GPLv3. See OTGW-firmware.h for the full notice.
***************************************************************************
*/

#pragma once

#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DIAG_REC_MIN_FREE_AFTER   5120u                   // ADR-030 rung: refuse a ring that would leave less heap
#define DIAG_FILL_TRY_AGAIN       ((size_t)0xFFFFFFFFu)   // == RESPONSE_TRY_AGAIN of the async web server

// ---- why a start was refused (reported by /api/v2/diag/recording/status) -----
enum DiagStartResult : uint8_t {
  DIAG_START_OK          = 0,
  DIAG_START_ALREADY     = 1,    // a recording runs: not an error
  DIAG_REFUSED_HEAP      = 2,    // free heap after the allocation would be below 5120 B
  DIAG_REFUSED_ALLOC     = 3,    // the allocation failed
  DIAG_REFUSED_NO_PSRAM  = 4     // no PSRAM on this board and the heap cannot hold the recorder (TASK-3350)
};

inline const char* diagStartReasonText(DiagStartResult r) {
  switch (r) {
    case DIAG_START_OK:      return "";
    case DIAG_START_ALREADY: return "already running";
    case DIAG_REFUSED_HEAP:  return "free heap would drop below 5120 B";
    case DIAG_REFUSED_ALLOC: return "allocation failed";
    case DIAG_REFUSED_NO_PSRAM: return "not available on this board: the recorder needs PSRAM and this board has none";
  }
  return "";
}

// settings.diag (ADR-051): persisted as "DiagRecordingOn" in settings.ini.
struct DiagSettingsSection {
  bool bRecordingOn = false;      // a recording runs, or ran when the unit rebooted; resume at boot
};

// ---- redaction (ADR-213 decision 6, kept by ADR-268: the download is open, so this is mandatory) --
static inline char diagLower(char c) { return (c >= 'A' && c <= 'Z') ? (char)(c + 32) : c; }

static inline bool diagContainsNoCase(const char* hay, size_t hayLen, const char* needle) {
  size_t nl = strlen(needle);
  if (nl == 0 || hayLen < nl) return false;
  for (size_t i = 0; i + nl <= hayLen; i++) {
    size_t j = 0;
    while (j < nl && diagLower(hay[i + j]) == needle[j]) j++;
    if (j == nl) return true;
  }
  return false;
}

// A setting or key name whose value must never enter the ring: passwords, keys, tokens, MQTT
// credentials, webhook URLs (they carry tokens), BLE MAC addresses and the serial number of a room sensor (SATsensorarea0..3, TASK-3793:
// with only digits it would pass as a plain number).
static inline bool diagNameIsSecret(const char* name, size_t len) {
  static const char* const kWords[] = { "pass", "key", "token", "secret", "user", "mac", "url", "psk", "auth", "sensorarea" };
  for (size_t i = 0; i < sizeof(kWords) / sizeof(kWords[0]); i++)
    if (diagContainsNoCase(name, len, kWords[i])) return true;
  return false;
}

// Location settings end in "lat" or "lon" (SATweatherlat, SATweatherlon).
static inline bool diagNameIsLocation(const char* name, size_t len) {
  if (len < 3) return false;
  const char* e = name + len - 3;
  return (diagLower(e[0]) == 'l' && diagLower(e[1]) == 'a' && diagLower(e[2]) == 't') ||
         (diagLower(e[0]) == 'l' && diagLower(e[1]) == 'o' && diagLower(e[2]) == 'n');
}

// Round a decimal string to 0.1 (half away from zero) without floating point. Writes "-12.3".
// Returns false when the text is not a plain decimal number.
static inline bool diagRoundTenth(const char* s, char* out, size_t cap) {
  size_t i = 0;
  bool neg = false;
  if (s[i] == '-') { neg = true; i++; } else if (s[i] == '+') { i++; }
  if (s[i] < '0' || s[i] > '9') return false;
  uint32_t ip = 0;
  while (s[i] >= '0' && s[i] <= '9') { if (ip < 100000u) ip = ip * 10u + (uint32_t)(s[i] - '0'); i++; }
  uint32_t d1 = 0, d2 = 0;
  if (s[i] == '.') {
    i++;
    if (s[i] >= '0' && s[i] <= '9') { d1 = (uint32_t)(s[i] - '0'); i++; }
    if (s[i] >= '0' && s[i] <= '9') { d2 = (uint32_t)(s[i] - '0'); i++; }
    while (s[i] >= '0' && s[i] <= '9') i++;
  }
  if (s[i] != '\0') return false;
  uint32_t tenths = ip * 10u + d1 + (d2 >= 5u ? 1u : 0u);
  char tmp[16];
  int n = 0;
  uint32_t whole = tenths / 10u, frac = tenths % 10u;
  char w[12]; int wn = 0;
  do { w[wn++] = (char)('0' + whole % 10u); whole /= 10u; } while (whole && wn < 11);
  if (neg && tenths != 0) tmp[n++] = '-';
  while (wn) tmp[n++] = w[--wn];
  tmp[n++] = '.'; tmp[n++] = (char)('0' + frac); tmp[n] = '\0';
  if ((size_t)n + 1 > cap) return false;
  memcpy(out, tmp, (size_t)n + 1);
  return true;
}

// TASK-3423 P4 and P4b: one rounding rule for a location in every recorded output. Every path starts from the float32 the setting holds
// (clampSettingFloat stores strtof of the text) and applies the text rule, diagRoundTenth() (half away from zero on the second decimal),
// to that float printed at 4 decimals, the text MQTT publishes. A debug line that hands a float to printf("%.1f") is rounded by the token
// encoder on the float32 instead (half to even), and for a value the UI saves with two decimals that ends in 5 (52.05 is the float32
// 52.0499992) the two rules differ by 0.1 degree; so diagLocationTenth() returns the float32 of the rule's answer, and a minus zero is
// gone ("-0.04" gives 0.0). A text path has the same problem from the other side: settings.ini holds the float at 5 decimals, so 146.15
// (float32 146.149994) is written "146.14999", and a command may carry more than 4 decimals ("44.149979"); rounding that text directly
// gives another 0.1 degree value than the float32 does, and a pair that differs pins the value to a few metres. diagRoundLocationText()
// therefore goes through the float32 as well. A value that is not a plain decimal number (NaN, infinity, text) carries no location: the
// helper returns it as it is, the text function returns false.
static inline bool diagRoundFloatTenth(float v, char* out, size_t cap) {
  char txt[64];
  snprintf(txt, sizeof txt, "%.4f", (double)v);
  return diagRoundTenth(txt, out, cap);
}

static inline float diagLocationTenth(float v) {
  char out[24];
  if (!diagRoundFloatTenth(v, out, sizeof out)) return v;
  return strtof(out, nullptr);
}

static inline bool diagRoundLocationText(const char* s, char* out, size_t cap) {
  char plain[24];
  if (!diagRoundTenth(s, plain, sizeof plain)) return false;      // the grammar check: only a plain decimal number is a location
  return diagRoundFloatTenth(strtof(s, nullptr), out, cap);
}

static inline void diagRedactBody(char* buf, size_t len);

// TASK-2937 (AC: no IP addresses in the stream, Robert 2026-11-21): find dotted IPv4 addresses (a.b.c.d, 1-3 digits
// each) and MAC/BSSID addresses (six hex pairs with ':' or '-'); with mask, each one is overwritten with '*' in
// place (the text never changes length). Returns how many were found. A version like 2.0.0 or a time like 08:55:38
// does not match (too few groups).
static inline bool diagIsDigit(char c) { return c >= '0' && c <= '9'; }
static inline bool diagIsHex(char c) { return diagIsDigit(c) || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F'); }
static inline size_t diagScrubAddrs(char* buf, size_t len, bool mask) {
  size_t found = 0;
  size_t i = 0;
  while (i < len) {
    const bool startOk = i == 0 || !(diagIsHex(buf[i - 1]) || buf[i - 1] == '.' || buf[i - 1] == ':' || buf[i - 1] == '-');
    size_t end = 0;
    if (startOk && diagIsDigit(buf[i])) {                 // IPv4: 4 groups of 1-3 digits
      size_t j = i, g = 0;
      while (g < 4) {
        size_t d = 0;
        while (j < len && diagIsDigit(buf[j]) && d < 3) { j++; d++; }
        if (d == 0) break;
        g++;
        if (g < 4) { if (j < len && buf[j] == '.') j++; else break; }
      }
      if (g == 4 && !(j < len && (diagIsDigit(buf[j]) || (buf[j] == '.' && j + 1 < len && diagIsDigit(buf[j + 1]))))) end = j;
    }
    if (!end && startOk && diagIsHex(buf[i])) {           // MAC: 6 hex pairs, ':' or '-'
      size_t j = i, g = 0;
      while (g < 6 && j + 1 < len && diagIsHex(buf[j]) && diagIsHex(buf[j + 1])) {
        j += 2; g++;
        if (g < 6) { if (j < len && (buf[j] == ':' || buf[j] == '-')) j++; else break; }
      }
      if (g == 6 && !(j < len && diagIsHex(buf[j]))) end = j;
    }
    if (end) {
      found++;
      if (mask) memset(buf + i, '*', end - i);
      i = end;
    } else {
      i++;
    }
  }
  return found;
}

static inline bool diagIsWordChar(char c) { return diagIsDigit(c) || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_'; }
// M1/M9 (2026-12-02): IPv6 addresses. A token of hex digits and ':' with at least two colons that either has "::" or has all 7 colons (8 groups),
// standing alone (no letter, digit or '_' right before or after, and no '.' or '-' before it: 2.0.0-beta stays, a MAC is handled by diagScrubAddrs),
// is overwritten with '*' of the same length. A time (08:55:38: no "::", 2 colons), "std::string" and "Wifi::begin" (a letter touches the token) stay.
static inline size_t diagScrubIPv6(char* buf, size_t len, bool mask) {
  size_t found = 0;
  size_t i = 0;
  while (i < len) {
    const bool startOk = i == 0 || !(diagIsWordChar(buf[i - 1]) || buf[i - 1] == '.' || buf[i - 1] == '-' || buf[i - 1] == ':');
    if (startOk && (diagIsHex(buf[i]) || buf[i] == ':')) {
      size_t j = i, colons = 0;
      bool dbl = false;
      while (j < len && (diagIsHex(buf[j]) || buf[j] == ':')) {
        if (buf[j] == ':') { colons++; if (j > i && buf[j - 1] == ':') dbl = true; }
        j++;
      }
      const bool endOk = j == len || !(diagIsWordChar(buf[j]) || buf[j] == '.' || buf[j] == '-');
      if (endOk && colons >= 2 && (dbl || colons == 7) && j - i >= 3) {
        found++;
        if (mask) memset(buf + i, '*', j - i);
        i = j;
        continue;
      }
      i = j > i ? j : i + 1;
      continue;
    }
    i++;
  }
  return found;
}

// TASK-3793: a word that is a MAC with colons (a known BLE sensor) is also masked in its form without separators, as the MQTT topics carry
// it: diagScrubBareHex() leaves 12 digits without a letter alone, because a MAC has no checksum that tells it from a counter.
static inline bool diagIsAlnumChar(char c) { return diagIsDigit(c) || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); }
static inline char diagHexUpper(char c) { return (c >= 'a' && c <= 'f') ? (char)(c - 'a' + 'A') : c; }
static inline size_t diagScrubCompactMac(char* buf, size_t len, const char* mac, bool mask) {   // mac: exactly 17 characters
  char hex[12];
  for (size_t i = 0, n = 0; i < 17; i++) {
    if (i % 3 == 2) { if (mac[i] != ':') return 0; }
    else if (!diagIsHex(mac[i])) return 0;
    else hex[n++] = diagHexUpper(mac[i]);
  }
  size_t found = 0;
  for (size_t i = 0; i + 12 <= len; i++) {
    if ((i > 0 && diagIsAlnumChar(buf[i - 1])) || (i + 12 < len && diagIsAlnumChar(buf[i + 12]))) continue;   // part of a longer word
    size_t k = 0;
    while (k < 12 && diagHexUpper(buf[i + k]) == hex[k]) k++;
    if (k < 12) continue;
    found++;
    if (mask) memset(buf + i, '*', 12);
    i += 11;
  }
  return found;
}
// TASK-2937 (AC: no WiFi SSID in the stream): overwrite every exact occurrence of a known value (the SSID the unit
// is joined to, the fallback AP's default password) with '*' of the same length. A value shorter than 3 characters
// is left alone: masking it would wipe ordinary words. Returns how many were found.
static inline size_t diagScrubWord(char* buf, size_t len, const char* word, bool mask) {
  const size_t wl = word ? strlen(word) : 0;
  if (wl < 3) return 0;
  size_t found = wl == 17 ? diagScrubCompactMac(buf, len, word, mask) : 0;   // before the length check: this form is shorter than the word
  if (len < wl) return found;
  for (size_t i = 0; i + wl <= len;) {
    if (memcmp(buf + i, word, wl) == 0) {
      found++;
      if (mask) memset(buf + i, '*', wl);
      i += wl;
    } else {
      i++;
    }
  }
  return found;
}

// TASK-3010 (Robert 2026-11-21: no e-mail address in the stream): an e-mail address (local@domain.tld) is
// overwritten with '*' of the same length. Returns how many were found.
static inline bool diagIsMailChar(char c) {
  return diagIsHex(c) || (c >= 'g' && c <= 'z') || (c >= 'G' && c <= 'Z') || c == '.' || c == '_' || c == '-' || c == '+';
}
static inline size_t diagScrubEmail(char* buf, size_t len, bool mask) {
  size_t found = 0;
  for (size_t at = 0; at < len; at++) {
    if (buf[at] != '@') continue;
    size_t s = at;
    while (s > 0 && diagIsMailChar(buf[s - 1])) s--;
    size_t e = at + 1, dot = 0;
    while (e < len && diagIsMailChar(buf[e])) { if (buf[e] == '.') dot = e; e++; }
    if (s == at || !dot || dot + 1 >= e || dot == at + 1) continue;   // needs local part, domain and a dotted tld
    found++;
    if (mask) memset(buf + s, '*', e - s);
    at = e;
  }
  return found;
}

// Telemetry privacy review 2026-11-27 (coordinator, grep of the recorder's paths): a MAC without separators (the BLE sensors' topics
// sat/ble/<12 hex>/..., MQTT unique ids) and a 1-wire ROM address (16 hex, in the sensor debug lines) are not caught by the ':' / '-'
// MAC pattern. A token of exactly 12 or 16 hex digits with at least one letter a-f, not part of a longer word, is overwritten with
// '*'. A plain decimal number of that length (a counter, a time stamp in ms has 13 digits) is left alone, unless its 16 digits are a
// 1-wire ROM address: 16 characters are the ROM address of a 1-wire temperature sensor when the first byte is a family code that DallasTemperature
// accepts and the last byte is the Dallas CRC8 of the seven before it. The library returns only addresses with a right CRC, so this
// recognises a sensor without a list of known ones, also one that is no longer connected. An ordinary 16 digit number passes only when it
// starts with such a code and has the right last byte by chance (about 1 in 256 of those). Returns how many.
static inline uint8_t diagHexNibble(char c) { return (uint8_t)(diagIsDigit(c) ? c - '0' : (c | 0x20) - 'a' + 10); }
static inline bool diagIsRomAddress(const char* s) {   // s: 16 hex characters
  uint8_t crc = 0;
  for (size_t i = 0; i < 8; i++) {
    uint8_t b = (uint8_t)((diagHexNibble(s[2 * i]) << 4) | diagHexNibble(s[2 * i + 1]));
    if (i == 0 && b != 0x10 && b != 0x22 && b != 0x28 && b != 0x3B && b != 0x42) return false;
    if (i == 7) return b == crc;
    for (uint8_t k = 0; k < 8; k++, b >>= 1) crc = (uint8_t)((crc >> 1) ^ (((crc ^ b) & 1) ? 0x8C : 0));
  }
  return false;
}
static inline size_t diagScrubBareHex(char* buf, size_t len, bool mask) {
  size_t found = 0, i = 0;
  while (i < len) {
    if (!diagIsHex(buf[i]) || (i > 0 && diagIsAlnumChar(buf[i - 1]))) { i++; continue; }
    size_t j = i;
    bool letter = false;
    while (j < len && diagIsHex(buf[j])) { if (!diagIsDigit(buf[j])) letter = true; j++; }
    const size_t n = j - i;
    const bool bounded = !(j < len && diagIsAlnumChar(buf[j]));
    if (bounded && (((n == 12 || n == 16) && letter) || (n == 16 && diagIsRomAddress(buf + i)))) {
      found++;
      if (mask) memset(buf + i, '*', n);
    }
    i = j;
  }
  return found;
}

// Telemetry privacy review 2026-11-27 (flag 3, coordinator decision): no hostname in the stream (MQTT broker, NTP server,
// the user's own domain, "homeassistant.local"). A token of host characters with at least one dot whose last label is a
// known top-level domain or a local-network suffix is overwritten with '*' of the same length. A file name (settings.ini,
// index.html), a version (2.0.0) and an IPv4 address (the last label is a number) are not matched. Returns how many.
static inline bool diagIsHostChar(char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '-';
}
static inline bool diagIsHostTld(const char* t, size_t n) {
  static const char* const kTld[] = { "local", "lan", "home", "internal", "localdomain", "arpa", "com", "net", "org",
                                      "nl", "be", "de", "eu", "io", "dev", "uk", "fr", "nu", "info", "app", "cloud",
                                      "me", "co", "tv", "us" };
  for (size_t k = 0; k < sizeof(kTld) / sizeof(kTld[0]); k++) {
    const char* w = kTld[k];
    if (strlen(w) != n) continue;
    size_t j = 0;
    while (j < n && diagLower(t[j]) == w[j]) j++;
    if (j == n) return true;
  }
  return false;
}
static inline size_t diagScrubHostnames(char* buf, size_t len, bool mask) {
  size_t found = 0, i = 0;
  while (i < len) {
    if (!diagIsHostChar(buf[i])) { i++; continue; }
    const size_t s = i;
    size_t lastDot = 0, dots = 0;
    while (i < len && (diagIsHostChar(buf[i]) || (buf[i] == '.' && i + 1 < len && diagIsHostChar(buf[i + 1])))) {
      if (buf[i] == '.') { lastDot = i; dots++; }
      i++;
    }
    if (dots && diagIsHostTld(buf + lastDot + 1, i - lastDot - 1)) {
      found++;
      if (mask) memset(buf + s, '*', i - s);
    }
  }
  return found;
}

// Telemetry privacy review 2026-11-27 (flag 2): the weather location leaves at 0.1 degree, as the setting does. Rounds a decimal
// text in place and keeps its length (zero padded: "52.3702" -> "52.4000"); text that is not a number, or whose rounded form is
// longer than the original ("5" -> "5.0"), is overwritten with '*'. Returns true when the text was a number that fitted.
static inline bool diagRoundLocationPad(char* v, size_t len) {
  char in[24], out[24];
  if (len == 0 || len >= sizeof in) { if (len) memset(v, '*', len); return false; }
  memcpy(in, v, len);
  in[len] = '\0';
  if (!diagRoundLocationText(in, out, sizeof out)) { memset(v, '*', len); return false; }
  const size_t n = strlen(out);
  if (n > len) { memset(v, '*', len); return false; }
  memcpy(v, out, n);
  if (n < len) memset(v + n, '0', len - n);
  return true;
}

// A topic segment that is exactly weather_lat or weather_lon (case-insensitive, like the SAT command dispatcher's strcasecmp).
static inline bool diagSegmentIsLocationCmd(const char* seg, size_t len) {
  static const char kLat[] = "weather_lat", kLon[] = "weather_lon";   // .rodata; no _P helpers in this host-compiled header
  if (len != sizeof(kLat) - 1) return false;
  bool lat = true, lon = true;
  for (size_t i = 0; i < len; i++) {
    const char c = diagLower(seg[i]);
    if (c != kLat[i]) lat = false;
    if (c != kLon[i]) lon = false;
  }
  return lat || lon;
}

// The value of an MQTT publish or command whose topic carries a location name is rounded to 0.1 degree in place (same length).
// Two rules: a segment that is exactly weather_lat or weather_lon, anywhere in the topic (the dispatcher reads the segment after
// "sat/" and ignores the rest, so .../sat/weather_lat/set or a trailing "/" sets the location too), or a last segment that ends in
// lat or lon (.../weather_lat, .../lat). A node or room segment that merely ends in lat or lon does not match. Any other topic is
// left alone.
static inline bool diagTopicIsLocation(const char* topic) {
  if (!topic) return false;
  const char* seg = topic;
  const char* last = topic;
  for (const char* p = topic;; p++) {
    if (*p == '/' || *p == '\0') {
      if (diagSegmentIsLocationCmd(seg, (size_t)(p - seg))) return true;
      if (*p == '\0') break;
      seg = p + 1;
      last = seg;
    }
  }
  return diagNameIsLocation(last, strlen(last));
}
static inline void diagRedactTopicValue(const char* topic, char* val, size_t len) {
  if (diagTopicIsLocation(topic)) diagRoundLocationPad(val, len);
}

// TASK-3430 (ADR-302, never collected: a precise location): the sun elevation at known times locates a unit to tens of metres (one day
// of sat/solar_gain_sun_elevation narrows the 0.1 degree cell to about 30 to 70 m, a week to about 15 to 20 m), and rounding it only slows
// that down. The record therefore keeps that an elevation was sent, not the number: the word "set", as for a setting that is not a plain
// number (TASK-3010). A topic segment that is exactly sun_elevation (the command: the SAT dispatcher reads the segment after "sat/",
// case-insensitive, skips empty levels and ignores what follows) or solar_gain_sun_elevation (the publish), anywhere in the topic.
// solar_min_elevation, a user threshold, is a different segment and keeps its value.
static inline bool diagSegmentIsElevation(const char* seg, size_t len) {
  static const char kCmd[] = "sun_elevation", kPub[] = "solar_gain_sun_elevation";   // .rodata; no _P helpers in this host-compiled header
  const bool tryCmd = (len == sizeof(kCmd) - 1), tryPub = (len == sizeof(kPub) - 1);
  if (!tryCmd && !tryPub) return false;
  bool cmd = tryCmd, pub = tryPub;
  for (size_t i = 0; i < len; i++) {
    const char c = diagLower(seg[i]);
    if (cmd && c != kCmd[i]) cmd = false;
    if (pub && c != kPub[i]) pub = false;
  }
  return cmd || pub;
}
static inline bool diagTopicIsElevation(const char* topic) {
  if (!topic) return false;
  const char* seg = topic;
  for (const char* p = topic;; p++) {
    if (*p == '/' || *p == '\0') {
      if (diagSegmentIsElevation(seg, (size_t)(p - seg))) return true;
      if (*p == '\0') return false;
      seg = p + 1;
    }
  }
}
// The value of a sun elevation topic becomes "set". `len` is the value's length and changes to 3; the buffer holds `cap` bytes, "set" and
// the NUL need 4. An empty value stays empty (nothing was sent). In a buffer too small for the word the text is overwritten with '*'.
static inline void diagRedactElevationValue(const char* topic, char* val, size_t& len, size_t cap) {
  if (len == 0 || !diagTopicIsElevation(topic)) return;
  if (cap < 4) { memset(val, '*', len); return; }
  val[0] = 's'; val[1] = 'e'; val[2] = 't'; val[3] = '\0';
  len = 3;
}

// Telemetry privacy review 2026-11-27 (flag 1): the u32 of a network event carries the unit's IP address when the event is
// "WiFi up" (kind 0), which the text scrubbers never see. The address is never sent: kind 0 sends 0. "WiFi down" (kind 1)
// carries the disconnect reason, which is kept.
static inline uint32_t diagNetField(uint8_t kind, uint32_t value) {
  return kind == 0 ? 0u : value;
}

// TASK-3010: a plain number ("21", "-0.5", "1e3" excluded) or a boolean. Only these setting values are sent as they
// are; any other text becomes "set" or "empty" (Robert 2026-11-21: "Ik wil echt strak aan geen persoonlijke data").
static inline bool diagIsPlainValue(const char* v) {
  if (!v || !v[0]) return false;
  static const char kTrue[] = "true", kFalse[] = "false";   // .rodata; no _P helpers in this host-compiled header
  if (!strcmp(v, kTrue) || !strcmp(v, kFalse)) return true;
  size_t i = (v[0] == '-' || v[0] == '+') ? 1 : 0;
  bool digit = false, dot = false;
  for (; v[i]; i++) {
    if (diagIsDigit(v[i])) digit = true;
    else if (v[i] == '.' && !dot) dot = true;
    else return false;
  }
  return digit;
}

// The value a Setting record may carry. Secrets become "set" or "empty"; location becomes 0.1 degree; TASK-3010:
// any other value is sent only when it is a plain number or a boolean, else "set" or "empty".
static inline void diagRedactSetting(const char* field, const char* value, char* out, size_t cap) {
  if (cap == 0) return;
  const size_t fl = strlen(field);
  if (diagNameIsSecret(field, fl)) {
    const char* r = (value && value[0]) ? "set" : "empty";
    size_t n = strlen(r); if (n + 1 > cap) n = cap - 1;
    memcpy(out, r, n); out[n] = '\0';
    return;
  }
  if (diagNameIsLocation(field, fl) && value) {
    if (diagRoundLocationText(value, out, cap)) return;
    const char* r = "set";                      // not a plain number: do not copy it
    size_t n = strlen(r); if (n + 1 > cap) n = cap - 1;
    memcpy(out, r, n); out[n] = '\0';
    return;
  }
  if (!diagIsPlainValue(value)) {                 // TASK-3010: free text (names, hosts, topics, addresses) stays home
    const char* r = (value && value[0]) ? "set" : "empty";
    size_t n = strlen(r); if (n + 1 > cap) n = cap - 1;
    memcpy(out, r, n); out[n] = '\0';
    return;
  }
  size_t n = strlen(value);
  if (n + 1 > cap) n = cap - 1;
  memcpy(out, value, n);
  out[n] = '\0';
}

// Blank the value that follows a secret-looking key in a JSON or form body, in place.
// Handles  "key":"value"  "key": value  key=value&...  Best effort on the shapes the REST and MQTT
// command paths accept; it never lengthens the text.
static inline void diagRedactBody(char* buf, size_t len) {
  size_t i = 0;
  while (i < len) {
    // a key token: letters, digits, '_' or '-'
    size_t ks = i;
    while (i < len && ((buf[i] >= 'a' && buf[i] <= 'z') || (buf[i] >= 'A' && buf[i] <= 'Z') ||
                       (buf[i] >= '0' && buf[i] <= '9') || buf[i] == '_' || buf[i] == '-')) i++;
    size_t ke = i;
    if (ke == ks) { i++; continue; }
    const bool isSecret = diagNameIsSecret(buf + ks, ke - ks);
    const bool isLocation = !isSecret && diagNameIsLocation(buf + ks, ke - ks);   // telemetry privacy review 2026-11-27: 0.1 degree
    if (!isSecret && !isLocation) continue;
    size_t j = ke;
    if (j < len && buf[j] == '"') j++;                       // closing quote of a JSON key
    while (j < len && buf[j] == ' ') j++;
    if (j >= len || (buf[j] != ':' && buf[j] != '=')) continue;
    j++;
    while (j < len && buf[j] == ' ') j++;
    size_t vs;
    if (j < len && buf[j] == '"') {                          // quoted value
      j++;
      vs = j;
      while (j < len && buf[j] != '"') j++;
    } else {                                                 // bare value
      vs = j;
      while (j < len && buf[j] != ',' && buf[j] != '}' && buf[j] != '&' && buf[j] != ' ') j++;
    }
    if (isLocation) diagRoundLocationPad(buf + vs, j - vs);
    else memset(buf + vs, '*', j - vs);
    i = j;
  }
  diagScrubAddrs(buf, len, true);   // TASK-2937: no IPv4 or MAC address leaves through a body or a setting value
  diagScrubEmail(buf, len, true);   // TASK-3010: no e-mail address either
}

// TASK-3820: the short number that getDallasAddress() writes for a wired sensor with the setting "Legacy topic format". Each byte writes over
// the second digit of the one before it, so the first digit of every byte is left, and of the last byte both: 8 or 9 characters.
static inline void diagShortRomNumber(const uint8_t* rom, char* out /* 10 bytes */) {
  static const char kHex[] = "0123456789ABCDEF";
  size_t n = 0;
  for (; n < 8; n++) out[n] = kHex[rom[n] > 0x0F ? rom[n] >> 4 : rom[n]];
  if (rom[7] > 0x0F) out[n++] = kHex[rom[7] & 0x0F];
  out[n] = '\0';
}

// ---- scrub pipeline begin (telemetry privacy review 2026-11-27, F1, F2, F5) ----
// One scrub over a text: addresses, e-mail addresses, hostnames, then every known word: the SSID, the AP default password, the unit's
// own MAC and host name, and every free-text setting the unit knows at run time (MQTT broker, user, topic prefix and unique id, NTP
// server). A known word shorter than 3 characters is left alone (diagScrubWord). Returns how many were found.
static inline size_t diagScrubAll(char* buf, size_t len, bool mask, const char* const* words, size_t nWords) {
  size_t n = diagScrubAddrs(buf, len, mask) + diagScrubIPv6(buf, len, mask) + diagScrubEmail(buf, len, mask) + diagScrubHostnames(buf, len, mask) +
             diagScrubBareHex(buf, len, mask);
  for (size_t i = 0; i < nWords; i++) n += diagScrubWord(buf, len, words[i], mask);
  return n;
}

// An MQTT publish or command as it enters the record: a command value is redacted by key name first, a location topic's value goes
// to 0.1 degree, a sun elevation topic's value becomes "set" (valLen changes then), then topic and value are scrubbed. `top` is a
// NUL-terminated copy, `val` a copy of valLen bytes in a buffer of valCap bytes that the caller owns.
static inline void diagPrepareMqtt(bool isCommand, char* top, char* val, size_t& valLen, const char* const* words, size_t nWords, size_t valCap) {
  if (isCommand) diagRedactBody(val, valLen);
  diagRedactTopicValue(top, val, valLen);
  diagRedactElevationValue(top, val, valLen, valCap);
  diagScrubAll(top, strlen(top), true, words, nWords);
  diagScrubAll(val, valLen, true, words, nWords);
}

// A REST body as it enters the record.
static inline void diagPrepareBody(char* body, size_t len, const char* const* words, size_t nWords) {
  diagRedactBody(body, len);
  diagScrubAll(body, len, true, words, nWords);
}

// A firmware event's file name is user-chosen text: only its extension (".hex", ".bin", ".html", at most 5 letters or digits after
// the dot) is kept, else "". The name and the directory never leave.
static inline void diagFwClass(const char* path, char* out, size_t cap) {
  if (cap == 0) return;
  out[0] = '\0';
  if (!path) return;
  const char* dot = nullptr;
  for (const char* p = path; *p; p++) {
    if (*p == '/') dot = nullptr;
    else if (*p == '.') dot = p;
  }
  if (!dot) return;
  size_t n = strlen(dot + 1);
  if (n == 0 || n > 5 || n + 2 > cap) return;
  for (size_t i = 0; i < n; i++) {
    const char c = dot[1 + i];
    if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'))) return;
  }
  out[0] = '.';
  memcpy(out + 1, dot + 1, n);
  out[n + 1] = '\0';
}
// ---- scrub pipeline end ----

