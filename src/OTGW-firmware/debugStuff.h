/*
***************************************************************************
**  Program  : debugStuff.h
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**  Met dank aan Willem Aandewiel en Erik
**
**  Debug-output MACHINERY interface (ADR-079 split):
**    - Debug* macros (telnet-routed print/println/printf)
**    - DebugT* macros (same with timestamp + function(line) prefix via _debugBOL)
**    - DebugFlush macro
**    - Forward declarations for the two helper functions implemented in
**      debugStuff.ino.
**
**  This file is PURE INTERFACE: only macros and function decls, no bodies.
**  Bodies live in debugStuff.ino to follow the project-wide stuff.h/.ino
**  sibling convention (see MQTTstuff.h/.ino, helperStuff.h/.ino,
**  networkStuff.h/.ino, OTGW-Core.h/.ino).
**
**  Runtime per-subsystem trace toggles (state.debug.bXxx) live in the data
**  sibling: Debugtypes.h. Module-specific conditional macros (OTDebug*,
**  MQTTDebug*, RESTDebug*, SensorDebug*, SATDebug*, OTDDebug*) are defined
**  locally per .ino file, gated on those flags.
**
**  On 2.x the PIC link is OTGWSerial on UART0 and Serial is the USB CDC
**  port. Debug output goes only to the telnet client via debugTelnet
**  (SimpleTelnet<1>, declared in OTGW-firmware.h, defined in
**  networkStuff.ino).
**
**  TERMS OF USE: GNU GPLv3. See OTGW-firmware.h for the full notice.
***************************************************************************
*/

#pragma once

#include <platform.h>

// ============================================================================
// Types (ADR-081 — merged from former Debugtypes.h)
// ============================================================================
//
// DebugSection lives here (inside debugStuff.h) because debug is a component
// that owns both machinery and a state-struct, and per ADR-081 types merge
// into <Component>stuff.h when a stuff.h sibling exists.
// Runtime per-subsystem trace toggles; accessed as state.debug.<field>.

struct DebugSection {          // state.debug — Runtime diagnostic output flags
  bool     bOTmsg                 = true;   // was bDebugOTmsg — OpenTherm message trace
  bool     bRestAPI               = false;  // was bDebugRestAPI — REST API request trace
  bool     bMQTT                  = false;  // was bDebugMQTT — MQTT publish/receive trace
  bool     bMQTTGate              = false;  // MQTT gate decisions: interval/change-based publish logic
  bool     bSensors               = false;  // was bDebugSensors — Dallas sensor scan trace
  bool     bNTP                   = true;   // NTP time sync telemetry (on by default for diagnostics)
  bool     bSensorSim             = false;  // was bDebugSensorSimulation
  bool     bOTGWSimulation        = false;  // was bDebugOTGWSimulation
  bool     bSAT                   = true;   // SAT decisions, one line per control tick, boot milestones (default on, low volume)
  bool     bSATTrace              = false;  // SAT high-volume trace: per-pass detail, PID internals, MQTT publish passes (TASK-1521, default off)
  bool     bOTDirect              = true;   // OTDirect frame handling + PI loop trace (default on)
  bool     bSATBLE                = false;  // SAT BLE scan/parse/match/update trace (ESP32-only, default off: log-spam on busy advert bursts)
  bool     bPaceSat               = true;   // ADR-265 cut 1 (TASK-2949.6): false = the SAT shadow gate without the MQTT pacer; settable only in prerelease builds (debugFlags.h), RAM only
  bool     bPaceDrip              = true;   // ADR-265 cut 2 (TASK-2949.7): false = the discovery drip waits on its own outbox threshold; settable only in prerelease builds, RAM only
  bool     bPaceConn              = true;   // ADR-265 cut 3 (TASK-2949.8): false = the connect portions decide on their own outbox and block thresholds; prerelease only, RAM only
  bool     bPaceTail              = true;   // ADR-265 cut 4 (TASK-2949.9): false = the stale override sweep and the hourly stats without the pacer; prerelease only, RAM only
  bool     bWsCooldown            = true;   // TASK-3123 lane A: false = no 30 s /ws handshake cooldown after a recovery (arm without it); prerelease only, RAM only
  bool     bWsAbort               = true;   // TASK-3119 lane A: false = a refused /ws handshake gets the library 401 (arm without the abort); prerelease only, RAM only
  bool     bWsGate                = true;   // ADR-301 / TASK-3231: false = the /ws handshake gate admits everything (bench arm without the gate); prerelease only, RAM only, a stable build always gates
  uint8_t  iRestCap               = 4;      // TASK-3091: the REST in-flight cap override (2..8); read only in prerelease builds (restAPI.ino), RAM only; 4 = REST_MAX_INFLIGHT as shipped (ADR-300); next to the one-byte flags: alone at the end it costs 4 B
  uint32_t iOTGWSimulationIntervalMs = 750;
  uint32_t iOTGWSimulationNextDueMs  = 0;
};

// ============================================================================
// Interface (macros + function declarations)
// ============================================================================

/*---- start macros -------------------------------------------------------*/

#if HAS_REMOTE_TELEMETRY
// TASK-2901 PoC: the same output, through the remote telemetry recorder's tee (RemoteTelemetry.h), which writes every byte on to
// debugTelnet and keeps a copy of the line. Each argument is still evaluated once.
#include "RemoteTelemetry.h"
#define Debug(...)      ({ remoteTelemetryTee.print(__VA_ARGS__);    })
#define Debugln(...)    ({ remoteTelemetryTee.println(__VA_ARGS__);  })
#else
#define Debug(...)      ({ debugTelnet.print(__VA_ARGS__);    })
#define Debugln(...)    ({ debugTelnet.println(__VA_ARGS__);  })
#endif
#define Debugf(...)     ({ _debugPrintf_P(__VA_ARGS__);       })

#define DebugFlush()    ({ debugTelnet.flush(); })

#define DebugT(...)     ({ _debugBOL(__FUNCTION__, __LINE__);  \
                           Debug(__VA_ARGS__);                 \
                        })
// TASK-2937 (flash): one call per site for the common F() and char* lines (~360 sites); other types keep two calls.
#define DebugTln(...)   ({ _debugTln(__FUNCTION__, __LINE__, ##__VA_ARGS__); })
// TASK-2937 (flash): prefix and printf in one call per site, the biggest share of the debug code (~560 sites)
#define DebugTf(...)    ({ _debugTfX(true, __FUNCTION__, __LINE__, __VA_ARGS__); })

// TASK-2901 (Robert 2026-11-20, full mode "alleen opnemen"): the X sinks take `telnet` first. With telnet false the
// line goes to the remote telemetry recorder only. DEBUG_GATED() is the gate of a debug category: the user's flag
// decides what telnet shows; the line is formatted once, also when only the recorder wants it (DEBUG_REC).
// Bits = the order of rtel::REMOTE_FLAGS (RemoteTelemetryPolicy.h) and of kDebugFlags (debugFlags.h).
#define DBGREC_OTMSG     (1u << 0)
#define DBGREC_RESTAPI   (1u << 1)
#define DBGREC_MQTT      (1u << 2)
#define DBGREC_SENSORS   (1u << 3)
#define DBGREC_SAT       (1u << 4)
#define DBGREC_OTDIRECT  (1u << 5)
#define DBGREC_SATBLE    (1u << 6)
#define DBGREC_SATTRACE  (1u << 7)
#define DBGREC_MQTTGATE  (1u << 8)
#define DBGREC_NTP       (1u << 9)
#if HAS_REMOTE_TELEMETRY
#define DEBUG_REC(bit)        remoteTelemetryRecords(bit)
// One print call per site: the sink is picked first (both are a Print), so the call is not inlined twice.
#define DebugSinkX(t)         ((t) ? static_cast<Print &>(remoteTelemetryTee) : static_cast<Print &>(remoteTelemetryRecOnly))
#define DebugX(t, ...)        ({ DebugSinkX(t).print(__VA_ARGS__); })
#define DebuglnX(t, ...)      ({ DebugSinkX(t).println(__VA_ARGS__); })
#else
#define DEBUG_REC(bit)        false
#define DebugX(t, ...)        Debug(__VA_ARGS__)
#define DebuglnX(t, ...)      Debugln(__VA_ARGS__)
#endif
#define DebugfX(t, ...)       ({ _debugPrintfX_P((t), __VA_ARGS__); })
#define DebugTX(t, ...)       ({ _debugBOLX(__FUNCTION__, __LINE__, (t)); DebugX((t), __VA_ARGS__); })
#define DebugTlnX(t, ...)     ({ _debugBOLX(__FUNCTION__, __LINE__, (t)); DebuglnX((t), ##__VA_ARGS__); })
#define DebugTfX(t, ...)      ({ _debugTfX((t), __FUNCTION__, __LINE__, __VA_ARGS__); })
#define DEBUG_GATED(member, bit, sink, ...) \
  ({ const bool _dbgT = state.debug.member; if (_dbgT || DEBUG_REC(bit)) sink(_dbgT, ##__VA_ARGS__); })

/*---- end macros ---------------------------------------------------------*/

// Forward declarations. Implementations live in debugStuff.ino so that only
// a single translation unit instantiates the function bodies -- preventing
// the multi-definition linker-error class when any future standalone .cpp
// picks up this header.
void _debugPrintf_P(PGM_P fmt, ...);
void _debugPrintfX_P(bool telnet, PGM_P fmt, ...);
void _debugBOL(const char *fn, int line);
void _debugBOLX(const char *fn, int line, bool telnet);
void _debugTfX(bool telnet, const char *fn, int line, PGM_P fmt, ...);
void _debugTln(const char *fn, int line, const __FlashStringHelper *s);
void _debugTln(const char *fn, int line, const char *s);
void _debugTln(const char *fn, int line);
template <typename T> inline void _debugTln(const char *fn, int line, const T &v) { _debugBOL(fn, line); Debugln(v); }
void enableDebugForPrerelease();
