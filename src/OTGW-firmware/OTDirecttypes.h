/*
***************************************************************************
**  Program  : OTDirecttypes.h
**  Version  : v2.0.0-beta.630
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Per-component types header for the OT-direct (OTGW32) subsystem.
**  Extracted from OTGW-firmware.h per ADR-079. Bundles every OTDirect
**  type declaration in one place:
**
**    - OTDirectRequestOrigin enum (used by OTDirect.ino's async
**      master request helpers)
**    - OTDirectMode enum (gateway/monitor/bypass/master/loopback)
**    - OTDirectSection    (state.otd — transient runtime status)
**    - OTDirectSettingsSection (settings.otd — persisted configuration)
**
**  The whole file is a no-op on builds where HAS_DIRECT_OT is 0 (ESP8266
**  without OT-direct hardware), matching the original inline guards.
**
**  Naming and Hungarian-prefix conventions come from ADR-051 (unchanged).
**  Accessors still use state.otd.<field> / settings.otd.<field>; this
**  file only controls where the types are declared.
**
**  TERMS OF USE: GNU GPLv3. See OTGW-firmware.h for the full notice.
***************************************************************************
*/

#pragma once

#include <Arduino.h>

#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT

//====================================================================
//=== OT-direct runtime enums ===
//====================================================================

// Origin of a master-side OT request dispatched by OTDirect.ino. It decides how
// the thermostat is answered once the boiler has replied.
enum OTDirectRequestOrigin : uint8_t {
  OT_DIRECT_ORIGIN_GATEWAY = 0,           // the gateway's own request: no reply to the thermostat
  OT_DIRECT_ORIGIN_THERMOSTAT,            // a thermostat frame sent unchanged: the boiler's reply is relayed
  OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN  // a thermostat WRITE-DATA whose data an override replaced:
                                          // the reply is built from the thermostat's own frame
};

// OT-direct operating modes (gateway perspective)
enum OTDirectMode : uint8_t {
  OTD_MODE_GATEWAY  = 1,   // Full gateway: scheduler + thermostat forwarding + overrides (default)
  OTD_MODE_MONITOR  = 2,   // Transparent: forward all frames unmodified, log everything
  OTD_MODE_BYPASS   = 0,   // Thermostat direct to boiler via relay, OT-direct inactive
  OTD_MODE_MASTER   = 3,   // Sole OT master: scheduler only, no thermostat expected
  OTD_MODE_LOOPBACK = 4,   // Internal test: simulated boiler responses, no hardware needed
};

// TASK-466: PIC-style remote-override mode for TT=/TC= room-setpoint commands.
// MsgID 16 (TrSet) carries the actual setpoint value; MsgID 100
// (RemoteOverrideFunction) low byte carries flags telling the thermostat how
// to treat it. PIC distinguishes:
//   TT (temporary) -> Program override priority bit set (bit1 = 0x02)
//   TC (constant)  -> Manual  override priority bit set (bit0 = 0x01)
enum OTRemoteOverrideMode : uint8_t {
  OT_OVERRIDE_NONE      = 0,
  OT_OVERRIDE_TEMPORARY = 1,   // TT=
  OT_OVERRIDE_CONSTANT  = 2,   // TC=
};

// TASK-466: runtime state for the TT=/TC= remote-override state machine.
// Not persisted: matches PIC behaviour where heartbeat resets clear overrides.
struct OTRemoteOverrideState {
  OTRemoteOverrideMode mode;
  uint16_t f88Value;            // current override value (f8.8 of MsgID 16)
  uint32_t setAtMs;             // millis() when override was set
  uint32_t lastThermostatMs;    // millis() of last MsgID 16 frame from thermostat
  uint16_t lastThermostatVal;   // last thermostat-reported MsgID 16 value (f8.8); valid only when bHaveLastThermostat=true
  bool     bHaveLastThermostat; // TASK-498 (1A-M2): true after first observed thermostat MsgID 16; replaces the 0xFFFF magic-value sentinel that collided with a valid -0.0039 °C
  uint8_t  mismatchCount;       // ADR-223: mismatching thermostat MsgID 16 frames before acceptance
  bool     bAccepted;           // ADR-223: a thermostat MsgID 16 matched the override
  bool     bMsgId9Answered;     // ADR-223: MsgID 9 read answered with the override since it was set; counting starts then
};

//====================================================================
//=== state.otd — transient OT-direct runtime status ===
//====================================================================

struct OTDirectSection {       // state.otd — OT-direct (OTGW32) runtime status
  uint8_t  iScheduleTotal    = 0;   // total schedule entries
  uint8_t  iScheduleActive   = 0;   // entries not disabled by boiler
  uint8_t  iScheduleDisabled = 0;   // entries disabled (UNKNOWN_DATA_ID)
  uint8_t  iOverrideCount    = 0;   // number of active write overrides
  bool     bBypassActive     = false; // true = thermostat direct to boiler (relay)
  bool     bStepUpEnabled    = false; // 24V step-up converter on
  bool     bMonitorMode      = false; // true = transparent pass-through, no overrides applied
  OTDirectMode eMode         = OTD_MODE_GATEWAY; // current operating mode
  bool     bMasterMode       = false;    // true = standalone master, no thermostat
  bool     bThermostatConnected = false; // thermostat recently seen (within timeout)
  uint32_t iLastThermostatMs = 0;        // millis() of last thermostat frame received
  bool     bMasterRequestActive = false; // TASK-1966: a boiler request is in flight (otMasterRequestActive)
  uint16_t iCmdRingDropped   = 0;        // TASK-1966: commands refused because the TASK-1761 ring was full
  // TASK-466: PIC-style TT=/TC= remote-override mode (none/temporary/constant)
  OTRemoteOverrideMode eOverrideMode = OT_OVERRIDE_NONE;
  uint16_t iOverrideF88      = 0;        // f8.8 value of the active TT/TC override (0 when none)
};

//====================================================================
//=== settings.otd — persisted OT-direct configuration ===
//====================================================================

// GPIO map of the two OpenTherm lines (settings.otd.iPinMap). OTGW32 is the Nodoshop board; DiylessS3Mini is a
// LOLIN S3 Mini with the DIYLESS OpenTherm Master shield (boiler) and Slave shield (thermostat) stacked on it.
enum class OtdPinMap : uint8_t {
  Otgw32        = 0,
  DiylessS3Mini = 1,
};

struct OTDirectSettingsSection {
  uint8_t  iMode              = 1;     // OTD_MODE_GATEWAY default, persisted across reboot
  bool     bAutoDetect        = true;  // Auto-detect thermostat presence at boot
  float    fSetbackTemp       = 16.0f; // SB= setback temperature, stored and printed (PR=S) like the PIC; no effect on OT-Direct
  bool     bEnableSlave       = true;  // Enable slave interface in master mode
  bool     bSummerMode        = false; // SM= summer mode (bit5 of master status)
  bool     bFailSafe          = true;  // FS= stored and answered like the PIC; no effect on OT-Direct (TASK-1950)
  uint16_t iMsgInterval       = 100;   // MI= minimum inter-message gap (ms, 100-1275)
  bool     bHasBypassRelay    = false; // Persisted: bypass relay fitted on this board (user-declared, TASK-933 P2)
  // --- TASK-584: ventilation override persistence ---
  bool     bVentEnable        = false; // Ventilation control enabled (OT MsgID 70 HB bit0)
  bool     bOpenBypass        = false; // Open bypass valve (OT MsgID 70 HB bit2)
  bool     bAutoBypass        = false; // Automatic bypass valve mode (OT MsgID 70 HB bit3)
  bool     bFreeVentEnable    = false; // Free ventilation mode (OT MsgID 70 HB bit4)
  uint8_t  iVentSetpoint      = 0;     // Ventilation setpoint 0-100% (OT MsgID 71 LB)
  // --- TASK-1836: command state the PIC keeps in EEPROM (gateway.asm SaveConfig), restored at boot.
  // Written by the commands only; not offered in GET/POST /api/v2/settings.
  uint8_t  iDhwOverride       = 0xFF;  // HW= 0 or 1, 0xFF = A (thermostat decides); HW=P is not stored
  float    fDhwSetpoint       = 0.0f;  // SW= DHW setpoint (MsgID 56), 0 = none
  float    fMaxChSetpoint     = 0.0f;  // SH= max CH setpoint (MsgID 57), 0 = none
  bool     bIgnoreTransitions = true;  // IT= (PIC default 1)
  bool     bOverrideHB        = true;  // OH= (PIC default 1, TASK-1961; settings without the OTDohpicdefault marker migrate once)
  char     sUnknownIds[64]    = "";    // UI= list, Data-IDs separated by a space (KI= removes)
  uint8_t  iPinMap            = 0;     // OtdPinMap: GPIOs of the OT lines, applied at the next boot
};

// ADR-229 (TASK-1805): the status commands otdRelayedStatusHB() reads. Here, not in OTDirect.ino,
// because the Arduino-generated prototypes in front of the sketch name it.
// --- OtdStatusCmd begin
struct OtdStatusCmd {
  bool csOverride, chModeOff;   // bit 0: CS= held, CH=
  bool dhwSwitch, dhwEnable;    // bit 1: HW=0/1 or a DHW push (PIC HotWaterSwitch/HotWaterEnable, dhwpushspoof)
  bool coolHeld, coolEnable;    // bit 2: a CL= cooling level held (PIC SysCoolLevel), CE=
  bool ch2Held, ch2Enable;      // bit 4: a C2= CH2 setpoint held (PIC SysCH2Setpoint), H2=
  bool summer;                  // bit 5: SM=1
  bool dhwBlocking;             // bit 6: BW=1
};
// --- OtdStatusCmd end

#endif // HAS_DIRECT_OT
