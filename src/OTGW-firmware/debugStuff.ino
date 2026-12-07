/*
***************************************************************************
**  Program  : debugStuff.ino
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Debug-output machinery IMPLEMENTATION (ADR-079 split).
**  Companion header: debugStuff.h (macros + function declarations).
**  Data companion  : Debugtypes.h (state.debug trace toggles).
**
**  Two helpers live here so that only one translation unit instantiates
**  the function bodies (matches the project-wide stuff.h/.ino pattern
**  and removes the prior multi-definition fragility of Debug.h):
**
**    - _debugPrintf_P(fmt, ...)
**        PROGMEM-format-string helper. vsnprintf_P into a 320-byte stack
**        buffer, then debugTelnet.print(buf). Strings longer than 319
**        chars are silently truncated -- acceptable for debug output.
**
**    - _debugBOL(fn, line)
**        Beginning-of-line prefix: "HH:MM:SS.uuuuuu (heap|block) fn(line): ".
**        Caches the timezone object, timestamp, and heap stats for a full
**        second so high-volume flags (bMQTTGate) do not burn CPU on
**        ZonedDateTime conversions or free-list walks on every debug line.
**
**  TERMS OF USE: GNU GPLv3. See OTGW-firmware.h for the full notice.
***************************************************************************
*/

// SimpleTelnet inherits from Stream/Print. _debugVPrintf (used by Debugf/DebugfX, which print the body only) formats into a
// 320-byte stack buffer and sends it with one debugTelnet.print(); a body of more than 319 chars is cut there (TASK-2901 PoC kept).
// DebugTf/DebugTln (the lines with a prefix) use the one-buffer path of TASK-3107 below.
// TASK-3107: one debug line = prefix + body in ONE buffer, sent with ONE debugTelnet.print(), so a line from another task cannot land
// between the prefix and the body (before: the prefix was its own print(), the body a second one, and the prefix was formatted into
// function statics shared by every task). The per-second cache (time decomposition, heap figures) stays, behind a short portMUX copy
// section (a few bytes, no heap walk, no ZonedDateTime inside it); a task that finds the cache stale refreshes it outside the section.
// LONG LINES (TASK-3107): prefix + body share one buffer of DEBUG_LINE_MAX bytes. A longer line is cut at the end of the buffer and ends
// with the marker '~'; when the format ended with a newline the cut line still ends with CRLF (before, a cut body lost its CRLF and the
// next line's prefix glued onto it). The recorder gets the full tokens (format + arguments) as before and a 'truncated' flag.
static const size_t DEBUG_LINE_MAX = 384;   // prefix <= ~60 B + body; the stack cost of one debug call is this buffer
static portMUX_TYPE _dbgSnapMux = portMUX_INITIALIZER_UNLOCKED;
static time_t   _dbgSnapSec = 0;              // the second the snapshot belongs to (0 = none)
static char     _dbgSnapPrefix[35] = "";      // "HH:MM:SS.%06d (%7u|%6u) "
static uint32_t _dbgSnapHeap = 0, _dbgSnapBlock = 0;
static TimeZone _dbgTz;                       // the cached zone, read and written only inside the section
static time_t   _dbgTzStamp = 0;
static bool     _dbgTzInit = false;

// Writes "HH:MM:SS.uuuuuu (heap|block) fn(line): " into out. Returns the length. Also hands back the numbers the recorder's
// prefix event needs. Safe to call from any task.
static size_t _debugPrefix(char *out, size_t cap, const char *fn, int line, int64_t &epochUs, uint32_t &heap, uint32_t &block)
{
   time_t now_sec = time(nullptr);
   timeval now;
   gettimeofday(&now, nullptr);

   char pre[sizeof(_dbgSnapPrefix)];
   bool fresh = false;
   TimeZone tz;
   bool tzNeeded;
   portENTER_CRITICAL(&_dbgSnapMux);
   if (_dbgSnapSec == now_sec && now_sec != 0) {
     memcpy(pre, _dbgSnapPrefix, sizeof(pre));
     heap = _dbgSnapHeap; block = _dbgSnapBlock;
     fresh = true;
   }
   tz = _dbgTz;
   tzNeeded = !_dbgTzInit || (now_sec > 0 && now_sec - _dbgTzStamp > 300);
   portEXIT_CRITICAL(&_dbgSnapMux);

   if (tzNeeded) {   // created outside the section; refresh every 5 minutes, keep the old zone when the new one is invalid
     TimeZone newTz = timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
     if (!newTz.isError() || !_dbgTzInit) {
       portENTER_CRITICAL(&_dbgSnapMux);
       _dbgTz = newTz; _dbgTzStamp = now_sec; _dbgTzInit = true;
       portEXIT_CRITICAL(&_dbgSnapMux);
       tz = newTz;
     }
   }

   if (!fresh) {     // time decomposition and heap figures change once per second: computed once, outside the section
     ZonedDateTime t = ZonedDateTime::forUnixSeconds64(now_sec, tz);
     heap  = platformFreeHeap();
     block = platformMaxFreeBlock();
     snprintf_P(pre, sizeof(pre), PSTR("%02d:%02d:%02d.%%06d (%7u|%6u) "), t.hour(), t.minute(), t.second(), heap, block);
     portENTER_CRITICAL(&_dbgSnapMux);
     memcpy(_dbgSnapPrefix, pre, sizeof(pre));
     _dbgSnapHeap = heap; _dbgSnapBlock = block; _dbgSnapSec = now_sec;
     portEXIT_CRITICAL(&_dbgSnapMux);
   }

   epochUs = (int64_t)now_sec * 1000000LL + now.tv_usec;
   // the first snprintf's format is the runtime RAM buffer 'pre', so snprintf_P does not apply to it
   int written = snprintf(out, cap, pre, (int)now.tv_usec);
   if (written < 0) written = 0;
   if ((size_t)written < cap) written += snprintf_P(out + written, cap - written, PSTR("%-12.12s(%4d): "), fn, line);
   if ((size_t)written >= cap) { written = (int)cap - 1; out[written] = '\0'; }
   return (size_t)written;
}

// Marks a line that did not fit: the last bytes become '~' and, when the line was meant to end with a newline, CRLF.
static void _debugCutMarker(char *line, size_t cap, bool endsWithNewline)
{
   const size_t tail = endsWithNewline ? 3 : 1;   // '~' (+ "\r\n")
   const size_t at = cap - 1 - tail;
   line[at] = '~';
   if (endsWithNewline) { line[at + 1] = '\r'; line[at + 2] = '\n'; }
   line[at + tail] = '\0';
}

static bool _debugFmtEndsWithNewline(PGM_P fmt)
{
   const size_t n = strlen_P(fmt);
   return n > 0 && pgm_read_byte(fmt + n - 1) == '\n';
}

// TASK-2901 (Robert 2026-11-20, full mode "alleen opnemen"): telnet = false prints nothing on telnet; the line still
// goes to the remote telemetry recorder. Every Debug macro without the X suffix passes true.
static void _debugVPrintf(bool telnet, PGM_P fmt, va_list args) {
    char buf[320];   // TASK-1412.5: the SATTICK line (with fc/fage/rc/rage) is up to 284 chars in the worst case, 293 with rsrc (TASK-1590)
#if HAS_REMOTE_TELEMETRY
    va_list rec;
    va_copy(rec, args);
    int written = vsnprintf_P(buf, sizeof(buf), fmt, args);
    if (telnet) debugTelnet.print(buf);
    // TASK-2901 PoC: the line as tokens (format address + binary arguments); the printed text is the fallback.
    remoteTelemetryPrintf(fmt, rec, buf, strlen(buf), written >= (int)sizeof(buf));
    va_end(rec);
#else
    vsnprintf_P(buf, sizeof(buf), fmt, args);
    if (telnet) debugTelnet.print(buf);
#endif
}

void _debugPrintf_P(PGM_P fmt, ...) {
    va_list args;
    va_start(args, fmt);
    _debugVPrintf(true, fmt, args);
    va_end(args);
}

void _debugPrintfX_P(bool telnet, PGM_P fmt, ...) {
    va_list args;
    va_start(args, fmt);
    _debugVPrintf(telnet, fmt, args);
    va_end(args);
}

// The prefix alone (DebugT / DebugTX: the caller prints the rest in later calls, so those two stay prefix-then-body).
void _debugBOLX(const char *fn, int line, bool telnet)
{
   char bol[96];
   int64_t epochUs; uint32_t heap, block;
   _debugPrefix(bol, sizeof(bol), fn, line, epochUs, heap, block);
   if (telnet) debugTelnet.print(bol);
#if HAS_REMOTE_TELEMETRY
   // TASK-2901 PoC: the prefix as the recorder sends it (time as printed, heap numbers, function, line).
   remoteTelemetryBol(fn, line, epochUs, heap, block);
#endif
}

void _debugBOL(const char *fn, int line) { _debugBOLX(fn, line, true); }

// TASK-3107: DebugTf/DebugTfX: prefix + printf body in one buffer, one telnet print.
void _debugTfX(bool telnet, const char *fn, int line, PGM_P fmt, ...) {
    char ln[DEBUG_LINE_MAX];
    int64_t epochUs; uint32_t heap, block;
    const size_t p = _debugPrefix(ln, sizeof(ln), fn, line, epochUs, heap, block);
    va_list args;
    va_start(args, fmt);
#if HAS_REMOTE_TELEMETRY
    va_list rec;
    va_copy(rec, args);
#endif
    const int written = vsnprintf_P(ln + p, sizeof(ln) - p, fmt, args);
    va_end(args);
    const bool truncated = written >= (int)(sizeof(ln) - p);
    if (truncated) _debugCutMarker(ln, sizeof(ln), _debugFmtEndsWithNewline(fmt));
    if (telnet) debugTelnet.print(ln);
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryBol(fn, line, epochUs, heap, block);
    remoteTelemetryPrintf(fmt, rec, ln + p, strlen(ln + p), truncated);
    va_end(rec);
#endif
}

// TASK-3107: DebugTln for F() and char* lines: prefix + text + CRLF in one buffer, one telnet print. The recorder gets the prefix event
// and the text as before (its own sink: the telnet copy is the single print above).
static void _debugTlnLine(const char *fn, int line, const char *text, size_t textLen, PGM_P flashText)
{
    char ln[DEBUG_LINE_MAX];
    int64_t epochUs; uint32_t heap, block;
    size_t p = _debugPrefix(ln, sizeof(ln), fn, line, epochUs, heap, block);
    const size_t room = sizeof(ln) - p;                       // bytes left behind the prefix, the NUL included
    size_t n = textLen;
    bool truncated = false;
    if (n + 3 > room) { n = room > 4 ? room - 4 : 0; truncated = true; }   // text + CRLF + NUL must fit; else text + '~' + CRLF + NUL
    if (flashText) memcpy_P(ln + p, flashText, n); else memcpy(ln + p, text, n);
    if (truncated) ln[p + n++] = '~';
    ln[p + n] = '\r'; ln[p + n + 1] = '\n'; ln[p + n + 2] = '\0';
    debugTelnet.print(ln);
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryBol(fn, line, epochUs, heap, block);
    if (flashText) remoteTelemetryRecOnly.println((const __FlashStringHelper *)flashText); else remoteTelemetryRecOnly.println(text);
#endif
}

void _debugTln(const char *fn, int line, const __FlashStringHelper *s) { _debugTlnLine(fn, line, nullptr, strlen_P((PGM_P)s), (PGM_P)s); }
void _debugTln(const char *fn, int line, const char *s) { _debugTlnLine(fn, line, s, strlen(s), nullptr); }
void _debugTln(const char *fn, int line) { _debugTlnLine(fn, line, "", 0, nullptr); }

void enableDebugForPrerelease() {
  state.debug.bRestAPI    = true;
  state.debug.bMQTT       = true;
  state.debug.bMQTTGate   = true;
  state.debug.bSensors    = true;
  state.debug.bSATBLE     = true;
  DebugTln(F("[prerelease] verbose debug enabled: restapi mqtt mqtt_gate sensors sat_ble"));
}
