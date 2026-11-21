/*
***************************************************************************
**  Program  : localRecording.h
**  Version  : v2.0.0-beta.417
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
#include <string.h>

#define DIAG_REC_MIN_FREE_AFTER   5120u                   // ADR-030 rung: refuse a ring that would leave less heap
#define DIAG_FILL_TRY_AGAIN       ((size_t)0xFFFFFFFFu)   // == RESPONSE_TRY_AGAIN of the async web server

// ---- why a start was refused (reported by /api/v2/diag/recording/status) -----
enum DiagStartResult : uint8_t {
  DIAG_START_OK          = 0,
  DIAG_START_ALREADY     = 1,    // a recording runs: not an error
  DIAG_REFUSED_HEAP      = 2,    // free heap after the allocation would be below 5120 B
  DIAG_REFUSED_ALLOC     = 3     // the allocation failed
};

inline const char* diagStartReasonText(DiagStartResult r) {
  switch (r) {
    case DIAG_START_OK:      return "";
    case DIAG_START_ALREADY: return "already running";
    case DIAG_REFUSED_HEAP:  return "free heap would drop below 5120 B";
    case DIAG_REFUSED_ALLOC: return "allocation failed";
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
// credentials, webhook URLs (they carry tokens) and BLE MAC addresses.
static inline bool diagNameIsSecret(const char* name, size_t len) {
  static const char* const kWords[] = { "pass", "key", "token", "secret", "user", "mac", "url", "psk", "auth" };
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

static inline void diagRedactBody(char* buf, size_t len);

// The value a Setting record may carry. Secrets become "set" or "empty"; location becomes 0.1 degree.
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
    if (diagRoundTenth(value, out, cap)) return;
    const char* r = "set";                      // not a plain number: do not copy it
    size_t n = strlen(r); if (n + 1 > cap) n = cap - 1;
    memcpy(out, r, n); out[n] = '\0';
    return;
  }
  size_t n = value ? strlen(value) : 0;
  if (n + 1 > cap) n = cap - 1;
  if (n) memcpy(out, value, n);
  out[n] = '\0';
  // A free-text value (a webhook payload template) can itself hold "token":"..." or key=...
  diagRedactBody(out, n);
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
    if (!diagNameIsSecret(buf + ks, ke - ks)) continue;
    size_t j = ke;
    if (j < len && buf[j] == '"') j++;                       // closing quote of a JSON key
    while (j < len && buf[j] == ' ') j++;
    if (j >= len || (buf[j] != ':' && buf[j] != '=')) continue;
    j++;
    while (j < len && buf[j] == ' ') j++;
    if (j < len && buf[j] == '"') {                          // quoted value
      j++;
      while (j < len && buf[j] != '"') { buf[j] = '*'; j++; }
    } else {                                                 // bare value
      while (j < len && buf[j] != ',' && buf[j] != '}' && buf[j] != '&' && buf[j] != ' ') { buf[j] = '*'; j++; }
    }
    i = j;
  }
}
