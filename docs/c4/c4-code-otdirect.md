# C4 Code Level: OTDirect Module (ESP32 Native OpenTherm Master/Slave)

## Overview

- **Name**: OTDirect Module
- **Description**: Direct GPIO-based OpenTherm protocol implementation for OTGW32 (ESP32-S3), providing master/slave mode capability without the PIC gateway. Handles boiler communication (master), thermostat communication (slave), frame bridging to the existing OT parser, and comprehensive command emulation matching the original PIC firmware interface.
- **Location**: `/src/OTGW-firmware/OTDirect.ino`
- **Language**: Arduino C++ (ESP32)
- **Purpose**: Replace PIC gateway for native OpenTherm protocol handling on ESP32, supporting bidirectional communication (boiler master, thermostat slave), operating modes (gateway/monitor/bypass/master/loopback), and full PIC command compatibility via text-based serial API.

## Architecture

The OTDirect module operates as a cooperative OpenTherm stack layered on the project's existing asynchronous framework:

1. **Hardware Interface**: Two independent OpenTherm instances (master and slave) using GPIO pins and ISR-based Manchester encoding
2. **Asynchronous Scheduling**: Non-blocking frame scheduler with configurable polling intervals (about one frame per second; status every 2 s, flow temperature every 10 s, slow queries every 10 min)
3. **Frame Bridging**: 32-bit OT frames formatted as 9-char hex strings ("B%08lX") and fed to `processOT()`, reusing the entire existing parser/MQTT/REST/WebSocket stack
4. **Command Emulation**: Text-based command interface (XX=value) matching PIC firmware, translating to OpenTherm frames or local state changes
5. **Boot selection**: the module is compiled when `HAS_DIRECT_OT` is set. On the OTGW32 target `initOTDirect()` always runs; on the combo image (ADR-127) `setup()` calls it only when no PIC answers (auto mode, for that boot), or when `settings.iBoardMode` forces OT-Direct. While OT-Direct is active the PIC UART is closed and the PIC task parks (`isOTDirectEnabled()`).
6. **Operating Modes**: Five distinct modes (bypass, gateway, monitor, master, loopback) with different forwarding/override behaviors

### Key Design Patterns

- **Non-Blocking Async**: Uses `OpenTherm::sendRequestAsync()` with completion checks in `loopOTDirect()` - never blocks the scheduler
- **Ring Buffers**: Schedule table (94 entries), command queue (12 frames, **coalesce-by-MsgID** - TASK-494, repeated set commands for the same MsgID overwrite the pending entry instead of stacking), override tables (7 repeater, 16 response, 8 response-modify), unknown-ID blacklist (16 entries)
- **3-Strike Auto-Blacklist**: MsgIDs that return UNKNOWN_DATA_ID three times are auto-disabled from polling
- **Periodic Write Cache**: Boiler setpoints are written every 15s to keep values alive if thermostat disconnects
- **Repeater Overrides**: Thermostat frames can be intercepted and their data values replaced before forwarding to boiler (gateway mode)
- **Response Modifiers**: Boiler responses can be intercepted and their data bytes modified before forwarding to thermostat
- **Thermostat Timeout & Setback**: Fail-safe mechanism applies room setpoint override when thermostat offline for >N seconds
- **SAT is the only temperature controller**: OT-Direct has no heating curve, PI room compensation or CH hysteresis of its own (removed in TASK-1684). In master mode without SAT enabled and without a `CS=` override, no MsgID 1 is written and CH enable (bit 0) of the MsgID 0 master status is off (`buildStatusRequest()`: `IS_MASTER_MODE() && !otdCsOverrideActive() && !satOwnsControlSetpoint()`); an external `CS=` of 8 C or more expires after 63.5 s (`OT_CSC2_EXPIRY_MS`, TASK-1834) and must be repeated; below 8 C it stays until `CS=0` (TASK-1917)
- **Flame Ratio Tracking (TASK-184)**: 3-hour rolling window of flame on/off duty cycle and transition frequency

## Code Elements

### Initialization & Setup

#### `void initOTDirect()`
- **Purpose**: Initialize OT-direct hardware, master/slave interfaces, load persisted settings, probe OT bus, send protocol handshake to boiler, auto-detect thermostat
- **Behavior**:
  - Restores operating mode from `settings.otd.iMode` (or forces gateway if bypass is not available or not enabled), and restores setback temperature, summer mode, fail-safe, message interval and the ventilation setpoint from `settings.otd.*`
  - Initializes bypass relay (if present) and step-up 24V converter
  - Probes master input for idle bus (≥70% HIGH samples)
  - Starts master interface with `otMaster.begin(masterISR)`
  - Starts slave interface with `otSlave.begin(slaveISR, handleSlaveRequest)` (conditional on mode)
  - Sends protocol handshake: MsgID 2 (master config), 3 (slave config query), 124 (OT version 2.2), 126 (product info)
  - Sets `state.hw.eMode = HW_MODE_OT_DIRECT` when no PIC is active
  - Auto-detects thermostat if enabled (`settings.otd.bAutoDetect`, gateway mode): waits 5s for a frame on the slave bus; switches to master mode if none received

#### ISR Handlers (static)
- **`static void IRAM_ATTR masterISR()`** - Calls `otMaster.handleInterrupt()` (delegates to OpenTherm library)
- **`static void IRAM_ATTR slaveISR()`** - Calls `otSlave.handleInterrupt()` (delegates to OpenTherm library)

### Master (Boiler) Communication

#### `void loopOTDirect()`
- **Purpose**: Main cooperative loop called from `doBackgroundTasks()` (every iteration, non-blocking)
- **Behavior**:
  - Calls `otMaster.process()` and `otSlave.process()` to drive ISR-based TX/RX state machines
  - Checks if async master request completed (`otMasterRequestActive && otMaster.isReady()`), calls `handleMasterResponse()`
  - `otdBetweenFrames()` applies a saved OTDmode and runs the commands of other tasks. It runs at the start of the pass and again right after `handleMasterResponse()`: with a silent boiler the next request starts in the same pass, so the start of a pass alone would never find a free moment
  - Detects thermostat connectivity from pending slave frames
  - Handles pending thermostat frames based on mode:
    - **Master mode**: `handleMasterModeSlaveFrame()` - respond from cache instead of forwarding
    - **Monitor mode**: Forward unmodified without overrides
    - **Gateway mode**: Check UI/SR tables, apply value overrides, forward to boiler
  - Schedules next periodic master request (looks every 10 ms, skipped in monitor mode)
  - Emits PS=1 summary line if pending
  - Updates state.otd stats once per second and expires the CS= and C2= overrides of 8 C or more after 63.5 s without a refresh (below 8 C they stay, TASK-1917) and the SC= override after 63.5 s (PIC `CommandExpiry` parity; the CS= expiry is skipped while SAT owns the control setpoint)
  - Publishes flame ratio metrics every 60s

#### `static bool sendMasterRequestAsync(unsigned long request, OTDirectRequestOrigin origin)`
- **Purpose**: Initiate non-blocking OT master request (poll boiler or forward thermostat frame)
- **Parameters**:
  - `request`: 32-bit OpenTherm frame
  - `origin`: `OT_DIRECT_ORIGIN_GATEWAY` for a scheduled poll or a queued command (no reply to the thermostat). `OT_DIRECT_ORIGIN_THERMOSTAT` for a thermostat frame forwarded unchanged. `OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN` for a thermostat WRITE-DATA frame whose data an override replaced. Callers: `scheduleMasterRequest()` and `loopOTDirect()`.
- **Behavior**:
  - Loopback mode: answers at once with `simulateLoopbackResponse()`, bridges the request (`bridgeSentRequest()`) and the reply to the parser, caches the reply (`otBoilerCacheStore()`), sets `state.otBus.bOnline`, sends nothing to the boiler and returns `true`. A forwarded thermostat frame is answered through `replyToThermostat()`, the same rule as for a real boiler reply. It returns before the steps below, so `otLastAnySendMs` is not updated.
  - Returns `false` while SAT simulation (`settings.sat.bSimulation`) or the OTGW simulation (`state.debug.bOTGWSimulation`) is on: `satSimulationBlocksBusTx()` (SATcontrol.ino) blocks the boiler-side TX
  - Returns `false` if master busy (collision avoidance)
  - Calls `otMaster.sendRequestAsync(request)` to initiate non-blocking send
  - Bridges the request frame to the parser through `bridgeSentRequest()` (prefix 'T' for a forwarded thermostat frame, 'R' for a gateway request; for an overridden frame the thermostat's original is logged as 'T' and the sent frame as 'R')
  - Updates `otLastAnySendMs` for MI= (message interval) gap tracking
  - Returns `true` if async initiated successfully

#### `static void handleMasterResponse()`
- **Purpose**: Process completed async master request (called from `loopOTDirect()` when ready)
- **Behavior**:
  - Gets response via `otMaster.getLastResponse()` and status via `otMaster.getLastResponseStatus()`
  - On SUCCESS:
    - Bridges response frame to parser (prefix 'B')
    - Sets `state.otBus.bOnline = true` and calls `satNotifyBoilerFrameSeen()`
    - Caches the boiler response through `otBoilerCacheStore()` for master-mode slave responses (data-ids 0-127 only, TASK-1177)
    - Updates flame ratio state from a MsgID 0 reply's slave status (bit 3 = flame active); a reply for MsgID 128 does not
    - Implements 3-strike auto-blacklist: increments 2-bit counter for UNKNOWN_DATA_ID; disables schedule entry on third strike
    - Monitors DHW push state machine (MsgID 0): transitions PENDING→STARTED→IDLE, detects timeout
  - On a boiler DATA-INVALID reply (library status INVALID with even parity, message type DATA-INVALID and the Data-ID of the request): bridges it to the parser (prefix 'B'), does not cache it
  - On any other failure: Sets `state.otBus.bOnline = false` only for status request (MsgID 0)
  - After SUCCESS or DATA-INVALID: answers a forwarded thermostat frame through `replyToThermostat()`. A timeout or a corrupt reply gets no answer (OT spec v4.2 §4.5: the thermostat retries)
  - Clears `otMasterRequestActive` flag

#### `static void replyToThermostat(OTDirectRequestOrigin origin, unsigned long sentReq, unsigned long boilerResp)`
- **Purpose**: Answer a forwarded thermostat frame once, after the boiler's reply (OT spec v4.2 §4.3.2, TASK-1178). Called from `handleMasterResponse()` and from the loopback branch of `sendMasterRequestAsync()`
- **Behavior**:
  - `OT_DIRECT_ORIGIN_GATEWAY`: no reply
  - `OT_DIRECT_ORIGIN_THERMOSTAT`: the boiler's reply, with the RM= response modifiers applied in gateway mode
  - `OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN`: `buildOverriddenReply()`: WRITE-ACK with the thermostat's own Data-ID and data, whatever the boiler answered, as the PIC answers a data-only substitution (gateway.asm:2456-2472). For MsgID 56/57 one rule applies whatever the frame's parity bit: a boiler WRITE-ACK returns the boiler's echo, an UNKNOWN-DATAID the override value and a DATA-INVALID the thermostat's own value. The PIC gives these answers for a frame with parity bit 0; for parity bit 1 its `setbyte1` (gateway.asm:2672-2677) marks the frame rewritten and it answers a boiler WRITE-ACK or DATA-INVALID differently
  - Bridges a reply that differs from the boiler's frame as 'A', once `otSlave.sendResponse()` has accepted it
  - Host test: `test/host/build_and_run_override_reply.ps1 -OldVsFix` compares the code with and without the TASK-1178 fix

#### `static void scheduleMasterRequest()`
- **Purpose**: Pick next message to send: queued commands and the schedule table take turns (ADR-378)
- **Behavior**:
  - Returns early if master busy (`otMasterRequestActive`)
  - Returns early if MI= minimum gap not satisfied
  - Sends a command from the ring buffer, unless the previous turn was a command too and the table has an entry due
  - Waits for MI= (`settings.otd.iMsgInterval`, at most 1000 ms; 500 ms while `satNoReturnFloodActive()`; from the start of the previous send) and for the 100 ms MWT from the end of the previous conversation (`OTD_MWT_MS`, `otdLastConvEndMs` stamped by `handleMasterResponse()`, OT spec v4.2 :1100, TASK-1954)
  - Of the entries that are due, the one furthest past its interval goes out (largest age / interval, TASK-3773), skipping disabled entries. When nothing is due and the last frame is 1 s old, MsgID 0 fills the turn, so the boiler gets a frame within the spec's 1.15 s, also after a failed one. While the bus is offline (`!state.otBus.bOnline`) only MsgID 0 is sent. MsgIDs 70 and 71 poll every 10 s when the slave reports a ventilation/HRV application (`otIsVentSlave()`)
  - After a boot every entry is due at once, and the age of an entry that was never asked counts from there, so it gets its turn on a boiler that answers every ID too. An ID that answered Unknown-DataID is not asked again in that first round; after it, it is asked again after 30 s, until the third time disables it. All entries start level (due, and no more than that) when the boiler has been away and nothing was read for 10 s, or when the scheduler itself sent nothing for 10 s (monitor mode). What goes out:
    - Status (MsgID 0): uses `buildStatusRequest()` with current flags; a changed flag takes the next turn of the table, and so does a status that was not sent for 3 s (4 s while commands wait)
    - Read entries: sent on interval with READ_DATA
    - Write entries: sent only if `valueSet=true` (cache populated), uses cached value with WRITE_DATA
  - Updates `entry.lastSentMs` only on successful async send (timer advances only on send, not on collision)

#### `unsigned long buildStatusRequest()`
- **Purpose**: Construct MsgID 0 status request with current master flags
- **Returns**: READ_DATA frame with master status flags in HB
- **Details**: Uses `otMasterStatusFlags` (bits: 0=CH, 1=DHW, 2=cooling, 4=CH2, 5=summer, 6=DHW blocking)

### Slave (Thermostat) Communication

#### `static void handleSlaveRequest(unsigned long request, OpenThermResponseStatus status)`
- **Purpose**: Callback when thermostat sends frame on slave bus
- **Behavior**:
  - If status is SUCCESS: stores frame in `otSlaveFrame` and sets `otSlaveFramePending = true`
  - Called from OpenTherm library ISR context

#### `static void handleMasterModeSlaveFrame(unsigned long frame)`
- **Purpose**: In master mode (standalone), respond to thermostat as if we ARE the boiler
- **Behavior**:
  - While the boiler is offline (`!state.otBus.bOnline`, its last MsgID 0 failed) it only logs the thermostat frame and sends no answer, so the thermostat sees the loss instead of the last cached status (TASK-1807)
  - A thermostat WRITE_DATA of any ID except 1, 16 and 24 (and 8, 14 while SAT owns the setpoint) never reaches this handler: `loopOTDirect()` relays it to the boiler in the next free master slot (after the frame in flight and the 100 ms MWT, `OTD_MWT_MS`) through `applyOverrides()`, ahead of the ring and the schedule, and `handleMasterResponse()` returns the boiler's answer when it belongs to the current thermostat request and comes within `OTD_REPLY_DEADLINE_MS` of the relay's send (`otdMasterRelaysWrite()`, TASK-1812, ADR-241 Proposed)
  - Extracts msgId and msgType (bits 28-30)
  - If READ_DATA (type 0):
    - Returns cached boiler value via `buildOTResponse(4, msgId, cache)` (READ_ACK)
    - Returns DATA_INVALID (type 6) if no cached value yet, e.g. the 60 s schedule tier for up to 60 s after a master-mode boot (ADR-066, spec v4.2 4.3: supported, no value now; TASK-1808)
    - Returns UNKNOWN_DATA_ID (type 7) when the boiler's last answer for that id was Unknown-DataID (`getUnknownCount() > 0`), and always for an OEM data-id 128-255 (the cache holds 0-127)
  - If WRITE_DATA (type 1):
    - Echoes back as WRITE_ACK (type 5)
    - Updates write cache for MsgID 1 (TSet, not while SAT owns the control setpoint), 16 (room setpoint), 24 (room temp) so scheduler keeps sending to boiler
    - MsgID 1 > 0 sets the CS override and starts the CS expiry window (`OT_CSC2_EXPIRY_MS`, 63.5 s) for every value, also below 8 C (the TASK-1917 permanence is for a user `CS=` only); MsgID 1 = 0 clears the override like `CS=0` (TASK-1811)
  - Otherwise: Returns UNKNOWN_DATA_ID
  - Bridges frame and response to parser ('T' + 'A' prefixes)
  - Sends response via `otSlave.sendResponse()`

### Frame Bridging & Parsing

#### `static void bridgeFrameToParser(char prefix, unsigned long frame)`
- **Purpose**: Format 32-bit OT frame and feed to `processOT()` for parsing/logging
- **Behavior**:
  - Formats as 9-char string: "P%08lX" (prefix + 8-digit hex) and mirrors it to port 25238 (`otDirectBridgeWriteLine()`)
  - Enqueues it with `enqueueOTFrame()`; `drainOTFrameQueue()` hands it to `processOT()` in `loop()`, which reuses entire existing stack (OT parser, MQTT, REST, WebSocket, HA discovery). In PS=1 mode `otHideReports` rides along as `suppressOutput`: the frame is still parsed, only its per-frame output is skipped (TASK-293)
  - Tags an answer the gateway made itself (every 'A', and every 'B' in loopback mode) as `OTFRAME_SRC_OTDIRECT_LOCAL` instead of `OTFRAME_SRC_OTDIRECT`, so `processOT()` never lets it set or retract a boiler-unsupported verdict (TASK-1086)
  - Host test: `python test/host/test_boiler_unsupported_origin.py --old-rev <commit before TASK-1086>` replays the producers' frames through this function, the frame queue and `processOT()`, and compares the bitmaps with the code before the fix
- **Prefixes**:
  - 'T' = thermostat frame
  - 'R' = gateway request
  - 'B' = boiler response
  - 'A' = gateway answer (direct response without boiler)

#### `static void bridgeSentRequest(unsigned long request, OTDirectRequestOrigin origin)`
- **Purpose**: Log a request that is about to go to the boiler. An overridden thermostat frame logs the thermostat's original as 'T' and the sent frame as 'R'; an unchanged thermostat frame logs 'T'; everything else logs 'R'

#### `static void otBoilerCacheStore(unsigned long response)`
- **Purpose**: Store a boiler reply in `otBoilerCache[]`. Data-ids 128-255 are skipped; an UNKNOWN-DATA-ID reply clears the slot; a DATA-INVALID reply keeps the previous value (TASK-1925) (see Boiler Response Cache)

#### `bool otDirectBoilerPresent()`
- **Purpose**: True once the boiler has answered MsgID 3 (`otBoilerCacheValid[3]`), false in loopback mode. Read cross-file by `satBoilerHardwarePresent()` so SAT simulation cannot switch itself off on synthetic traffic (TASK-795, ADR-117)

#### Port 25238 bridge helpers
- `static void otDirectBridgeWriteLine(const char* line, size_t len)` - write a line plus CRLF to `OTGWstream`, only while `settings.mqtt.bLegacyPort25238Enabled`
- `static void otDirectBridgeProcessStatus(const char* status)` - answer a command with a two-letter status (for example `NG`) on port 25238 and through `processOT()`
- `static void otDirectBridgeProcessPRResponse(const char* prLine)` - same for a synthesized `PR:` line
- `void handleOTDirectBridgeStream()` - line-buffered input from the port 25238 client (128-byte lines, at most 4 lines per call), each line goes to `sendPICSerial()`, which routes to `handleOTDirectCommand()` when no PIC is active. Called from `doBackgroundTasks()` while OT-Direct is active. The setting is off by default

#### `static void emitSummaryLine()` and the PS=1 store (TASK-1800)
- **Purpose**: answer PS=1 byte for byte as the PIC does (Robert 2026-11-11): one summary line of 34 fields per PS=1, on port 25238 and to the parser
- **Store** (`otdPsNoteFrame()`, called from `bridgeFrameToParser()`; PIC StoreValue): keeps the raw data word of Data-IDs 0,1,6,7,8,14,15,16,17,18,19,23,24,25,26,27,28,31,33,48,49,56,57,70,71,77,116-123 from a thermostat WRITE_DATA (T, before overrides), a boiler READ_ACK (B) and, without a thermostat, the gateway's own WRITE_DATA (R). Data-Invalid, Unknown-DataID and answers the gateway makes itself (A) are not stored. Zero at boot
- **Print** (PIC StoreProcTable and print routines): status as `BBBBBBBB/BBBBBBBB`, f8.8 as `<int>.<2 digits>` with the PIC's rounding (a low byte 0xFF rounds up), MsgID 27 with `-` only (no `+`), MsgID 33 as a signed 16-bit integer, MsgID 15/48/49 as `HB/LB`, MsgID 71/77 as their low byte, counters 116-123 as unsigned 16-bit
- **When**: `PS=1` answers `PS: 1`, sets `otSummaryPending`, and the next `loopOTDirect()` pass emits the line once. T/B/R/A reports stay hidden on port 25238 until `PS=0` (`otHideReports`); the parser still gets every frame. `PS=` with another value answers `PS: BV`, with more than one character `PS: SE`
- **Test**: `tests/test_otd_ps1_summary_pic.py` (golden line from the PIC routines in gateway.asm)

### Command Handler

#### `bool handleOTDirectCommand(const char* buf, int len, bool satOwn = false)`
- **Purpose**: Process PIC-style text commands (XX=value) and translate to OT frames/state changes
- **Return value (TASK-1593)**: `true` = accepted, `false` = refused: too short or malformed, an error reply (`NG`, `BV`, `OR`, `SE`, `NF`, `NS`), an unknown command, or a write that `enqueueWriteCommand()` could not put in the 12-slot command ring (ring full, no pending frame for that MsgID to replace). The replies to the sender are unchanged. `addCommandToQueue()` maps `false` to `CmdQueueResult::Dropped`, so SAT does not cache a refused `CS=`/`MM=` as delivered. Callers that ignore the result (`sendPICSerial()`) behave as before.
- **Behavior**:
  - Parses buf[0-1] as command code, buf[2] must be '=', buf[3+] is value
  - Implements full PIC command set across 9 categories:

**Category 1: Setpoint Write Commands** (enqueue + cache + override)
- `CS=xx.x` - Control setpoint (MsgID 1, TSet). Value 0 clears. While `satOwnsControlSetpoint()` is true an external `CS=` is refused and answered `NG`; SAT's own `CS=` passes on the `satCommandInFlight()` marker (ADR-179, TASK-1150). A `CS=` of 8 C or more expires after 63.5 s without a refresh, unless SAT owns the setpoint (PIC parity, TASK-442, TASK-1834); a `CS=` or `C2=` below 8 C stays until `CS=0`/`C2=0`, as on the PIC (`otdCsc2ExpiryStamp()`, TASK-1917). The release tests the f8.8 value, like the PIC's `SetCtrlSetpoint` (gateway.asm:4218-4226), so a value that converts to 0 (for example `CS=0.001`) releases too.
- `TT=xx.x` - Temporary thermostat-side room override (ADR-223). Gateway mode: answered to the thermostat only, as MsgID 9 (value) and MsgID 100 (flags `0x03`, manual and program change priority, PIC `b'11'`, TASK-1750), nothing is written to the boiler; released by the PIC rule (see the remote-override state machine below). Master mode: writes MsgID 16 + MsgID 100. Value 0 clears.
- `TC=xx.x` - Constant thermostat-side room override (ADR-223). Same as `TT=` with MsgID 100 flags `0x01` (manual change priority only); released by the same rule. Value 0 clears.
- `BS=xx.x` - Fake boiler room setpoint (intercepts thermostat MsgID 16 frame, replaces data bytes before forwarding). Value 0 clears.
- `C2=xx.x` - Control setpoint CH2 (MsgID 8, TsetCH2)
- `CC=xx.x` - Cooling control (MsgID 7, 0-100%)
- `SW=xx.x` - DHW setpoint (MsgID 56, TdhwSet); in gateway mode also carried once on the thermostat's next READ 56 (rewritten to WRITE 56 when MsgID 6 LB bit 0 allows it, `otdRelayRw` block, TASK-1803)
- `SH=xx.x` - Max CH water setpoint (MsgID 57, MaxTSet); same once-rewrite of the thermostat's READ 57 (MsgID 6 LB bit 1)
- `MM=xx` - Max relative modulation (MsgID 14)
- `OT=xx.x` - Outside temperature (MsgID 27, Toutside); in gateway mode every thermostat READ 27 goes to the boiler as WRITE 27 with the value and the thermostat gets READ_ACK with it (PIC UserOutsideTemp, TASK-1803)
- `VS=xx` - Ventilation setpoint (MsgID 71)
- `SC=HH:MM/DOW` - Time sync (MsgID 20)

**Category 2: Status Flag Commands** (immediate effect on MsgID 0 master status byte)
- `HW=0/1/A/P` - DHW enable + DHW push state machine
- `CH=0/1` - CH enable override of bit 0, PIC `CHModeOff` semantics (TASK-1346): the command sets `otChModeOff`, which persists until the next `CH=` and is cleared at init. It reaches MsgID 0 only while a `CS=` override is active (gateway.asm:53; pyotgw/pyotgw.py:602-603): `otdEffectiveMasterFlags(otMasterStatusFlags, otChModeOff, otdCsOverrideActive())` in `buildStatusRequest()`. Without a CS override bit 0 is the board's own value (boot 1, hysteresis suspend, setback), so `CS=0`, the 63.5 s CS expiry and `satDisable()` hand bit 0 back. Gateway mode with a real thermostat (TASK-1238) is not covered.
- `H2=0/1` - CH2 enable (bit 4)
- `SM=0/1` - Summer mode (bit 5, persisted)
- `BW=0/1` - DHW blocking (bit 6)
- `CE=0/1` - Cooling enable (bit 2)
- `CL=xx.x` - Cooling level (alias for CC=)

**Category 3: Operating Mode Commands** (MsgID 99)
- `MH=x` - Operating mode CH1 (0-15, lower nibble of byte4)
- `MW=x` - Operating mode DHW (0-15, lower nibble of byte3)
- `M2=x` - Operating mode CH2 (0-15, upper nibble of byte4)
- While a mode write (or the `HW=P` push) is pending, the thermostat's own READ 99 is sent as the gateway's WRITE 99 and answered with the READ_ACK the PIC gives (`otdOper99` block, TASK-1906)
- `RR=x` - Remote request (MsgID 4, one-shot WRITE_DATA)

**Category 4: Gateway Control**
- `GW=0` / `GW=M` - Monitor mode (transparent pass-through, no overrides; PIC parity, TASK-438)
- `GW=1` - Gateway mode (full override processing, slave interface enabled)
- `GW=2` / `GW=S` - Master mode (sole OT master, thermostat optional)
- `GW=P` - Bypass mode (relay direct thermostat to boiler; OT-Direct extension, `NG` without a bypass relay)
- `GW=L` - Loopback test mode (simulated boiler responses)
- `GW=R` - Full reset (clears transient state, restarts OT interfaces)

**Category 5: PR= Register Queries** (read-only responses)
- `PR=A` → "OpenTherm Gateway 6.8 OTGW32" (`OTD_PIC_COMPAT_VERSION`, PIC format, TASK-1797); `PR=T` → two digits without separator, "T=11" by default (IT=1, OH=1)
- `PR=M` → Mode char (G gateway, P bypass, M monitor, S master, L loopback)
- `PR=O` → Override status (N/C value/T value)
- `PR=S` → Setback temp
- `PR=W` → DHW override (A/0/1)
- `PR=G` / `PR=I` / `PR=L` / `PR=T` / `PR=D` / `PR=P` / `PR=R` / `PR=B` / `PR=C` / `PR=Q` / `PR=N` / `PR=V` → Various status

**Category 6: PS= Summary Mode**
- `PS=1` - one PIC-format summary line, T/B/R/A reports hidden on port 25238 until `PS=0` (TASK-1800)
- `PS=0` - Disable (resume normal frame output)

**Category 7: Schedule Management**
- `AA=MsgID` - Re-enable disabled schedule entry
- `DA=MsgID` - Disable schedule entry
- `PM=MsgID` - Priority: send immediately on next cycle (or one-shot READ if not in schedule). Data-IDs 0-255; after a table size (10, 12, 88, 90, 105, 107) or a string ID (93-95) the `otdPmChain` block reads every entry or character like the PIC (TASK-1847)

**Category 8: Override Tables**
- `SR=MsgID:HB,LB` (decimal bytes, or one decimal byte; four hex digits with a letter also work) - Set response override: the request still goes to the boiler, and `otdSrReply()` puts the stored value into its answer with the request's own ack type (also over Data-Invalid or Unknown-DataID), as the PIC's WordResponse/ByteResponse. Only the IDs whose PIC dispatch entry is WordResponse, MandatoryWord or ByteResponse, or whose own handler jumps to WordResponse for every answer (5, 8, 48, 49 and the TSP size IDs 10/12/88/90/105/107); MsgID 100 (WordResponse only on some paths) is left out (`otdPicSrIds`, recomputed from gateway.asm by `tests/test_otd_sr_reply_pic.py`); ByteResponse IDs 70 and 101 keep the request's high byte ORed in. Gateway and loopback mode; no answer when the boiler times out (TASK-1804 A6)
- `CR=MsgID` - Clear response override
- `UI=MsgID` - Mark as unknown (respond UNKNOWN_DATA_ID to thermostat). An ID that every boiler must know (1, 3, 14, 17, 25) is answered but not marked, 0 is refused (TASK-3876)
- `KI=MsgID` - Mark as known again (restore normal forwarding)
- `RM=MsgID:HHHH` - Set response modifier (replaces the data word of the boiler's answer to the thermostat; 1-3 decimal digits, 1-4 hex digits, else BV)
- `CM=MsgID` - Clear response modifier

**Unknown or invalid commands** are answered `NG` through `otDirectBridgeProcessStatus()`. A bare `XX=` of a command whose PIC parser refuses an empty value answers `SE`; `OT=`, `MM=` and `CL=` clear (`otdPicBareValueCmd`, TASK-1957).

**Category 9: Configuration & State**
- `SB=xx.x` - Setback temperature (engaged when thermostat times out)
- `IT=0/1` - Ignore transitions
- `OH=0/1` - Override high byte: copy the MsgID 100 flags into the high byte. Default 1 like the PIC (TASK-1961); a `settings.ini` without the `OTDohpicdefault` marker gets `OH=1` once at boot
- `RS=HBS/...` - Reset boiler counter (WRITE_DATA with value 0)
- `MI=nnn` - Message interval (100-1275ms, 10ms units)
- `FS=0/1` - Fail safety (controls setback on disconnect)
- `TP=MsgID:Index[=Value]` - Thermostat slave parameters (TSP/FHB)
- `GA=x` / `GB=x` - GPIO function codes (no-op, store locally)
- `LA=-LF=` - LED function config (no-op, store locally)
- `VR=x` - Voltage reference (no-op, store locally)
- `TS=O/R` - Temperature sensor function (no-op, store locally)
- `FT=x` - Force thermostat detection (no-op, store locally)
- `DP=xx` / `DP=xxx` - Debug pointer, 2 or 3 hex digits, else SE (no-op, answers the 3-digit address)

#### `static void enqueueWriteCommand(uint8_t msgId, uint16_t dataValue, const char* label)`
- **Purpose**: Helper to build frame, enqueue, update cache, and activate override
- **Behavior**:
  - Builds WRITE_DATA frame via `OpenTherm::buildRequest()`
  - Enqueues in ring buffer (returns false if queue full, logs error)
  - Updates periodic write cache via `updateWriteCache()` so scheduler keeps sending value to boiler
  - Activates repeater override via `setOverride()` so thermostat frames for this MsgID get modified
  - Logs frame if debug mode enabled

#### `static void synthesizeResponse(char c0, char c1, const char* value)`
- **Purpose**: Format PIC-style response and feed to `processOT()` for command confirmation
- **Behavior**:
  - Formats as "XX: value" (e.g., "CS: 50.25")
  - Calls `processOT()` to emit response, triggering command queue clearing, MQTT confirmations, WebSocket events, settings updates

### Response Path Control

#### `static unsigned long applyResponseModifiers(unsigned long response)`
- **Purpose**: Modify boiler response data bytes before forwarding to thermostat (gateway mode only)
- **Behavior**:
  - Searches `otResponseModifiers[]` table for active entry matching response msgId
  - Replaces lower 16 bits (data value) while keeping message type and msgId
  - Recalculates parity via `setOTParityBit()`
  - Returns modified response

#### `static void setResponseModifier(uint8_t msgId, uint16_t value)`
- **Purpose**: Register or update response modifier for a MsgID

#### `static void clearResponseModifier(uint8_t msgId)`
- **Purpose**: Remove response modifier for a MsgID

#### `static void clearAllResponseModifiers()`
- **Purpose**: Clear all response modifiers (called on reset)

### Override Processing (Repeater Mode)

#### `static unsigned long applyOverrides(unsigned long frame, bool &modified)`
- **Purpose**: Intercept thermostat frame and replace data value if override active for that MsgID
- **Behavior**:
  - Does not observe MsgID 16: `loopOTDirect()` hands each received thermostat frame once to `onThermostatMsgID16()` (TT/TC release rule) before the alternative-slot, UI= and SR= branches
  - Leaves a READ-DATA unchanged; only a WRITE-DATA is substituted. The one exception is the thermostat's READ-DATA MsgID 0 in gateway mode (ADR-208, TASK-1600): while a CS override is held, `otdRelayedStatusFrame()` sets bit 0 (CH enable) of the master status from `otdEffectiveMasterFlags()` (the same rule as the gateway's own MsgID 0), recomputes parity, leaves other bits and the low byte, and marks the frame modified. `buildOverriddenReply()` then answers the thermostat with the boiler's slave status (low byte) and the thermostat's original master status (high byte), as the PIC `statusreturn` (gateway.asm:2745-2750); a non-READ-ACK boiler answer goes back unchanged
  - Searches `otOverrides[]` table for active entry matching msgId
  - Replaces lower 16 bits (data value) while keeping message type and msgId, when the override value differs from the thermostat's
  - Recalculates parity
  - Sets `modified = true` only when the data changed. The caller then sends the frame with `OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN`: it is logged as 'T' (original) and 'R' (sent), and the thermostat gets `buildOverriddenReply()` when the boiler answers
  - Returns the frame to send

#### `static void setOverride(uint8_t msgId, uint16_t value)`
- **Purpose**: Activate repeater override for a MsgID

#### `static void clearOverride(uint8_t msgId)`
- **Purpose**: Deactivate repeater override for a MsgID

### Operating Mode Management

#### `static void setOTDirectMode(OTDirectMode newMode)`
- **Purpose**: Switch operating mode with hardware reconfiguration
- **Parameters**: `OTD_MODE_BYPASS`, `OTD_MODE_GATEWAY`, `OTD_MODE_MONITOR`, `OTD_MODE_MASTER`, `OTD_MODE_LOOPBACK`
- **Behavior**:
  - A GW= for the mode already running applies nothing (TASK-1839); the setting is still written
  - A switch between gateway and monitor keeps all command state, as on the PIC, and only flushes the command queue
    (`otdFlushCmdQueue()`, ADR-223; Robert's decision, TASK-1839). A switch into or out of master, loopback or bypass
    calls `resetTransientState()` to clear non-persisted state
  - Bypass relay on a mode switch: HIGH for bypass, LOW for other modes, but only when `HAS_BYPASS_RELAY` is set, which no board sets (`OTDirect.ino:3498-3542`); the OTGW32 instead drives GPIO47 HIGH once at an OT-Direct boot (`OTDirect.ino:1416-1423`, pass-through only)
  - Conditionally starts/stops slave interface based on mode:
    - Bypass: leaves the slave interface as it was
    - Gateway/Monitor: ensures slave running
    - Master: starts if `bEnableSlave=true`, stops otherwise
    - Loopback: does not touch the slave interface; it stays as the previous mode left it
  - Persists mode to settings via `updateSetting("OTDmode", ...)`

#### `static void resetTransientState()`
- **Purpose**: Clear all non-persisted transient state (called on GW=R and on a mode change into or out of master, loopback or bypass; not between gateway and monitor, TASK-1839)
- **Behavior**:
  - Clears the boiler value cache (`otBoilerCache[]`, `otBoilerCacheValid[]`) and the MsgID 3 source marker, so `otDirectBoilerPresent()` and `otIsVentSlave()` read only answers given after the reset (TASK-1807)
  - Resets operating mode overrides (MH, MW, M2)
  - Clears DHW push state machine
  - Disables summary mode
  - Resets thermostat connectivity tracking
  - Clears schedule disable flags (re-enables all entries)
  - Clears unknown-ID list and counters
  - Clears response overrides and write caches
  - Clears repeater overrides
  - Clears response modifiers
  - Flushes the command ring (consumer-side: frames queued before the reset are dropped, frames queued after it are kept)
  - Resets setback engagement
  - Clears fake room setpoint (BS=)

#### `static void checkThermostatTimeout()`
- **Purpose**: Detect thermostat disconnect and reconnect (called once per second)
- **Behavior**:
  - If no thermostat frame was ever seen: prints the PIC line "Thermostat disconnected" once (TASK-1850) and returns
  - Counts the thermostat as lost after 3 s without a frame (a fixed `timeoutMs`, TASK-1802 bug 9; the setting it replaced was removed by TASK-1950)
  - On loss: sets `state.otd.bThermostatConnected = false`, forgets the thermostat's writes, prints "Thermostat disconnected"; there is no setback (TASK-1806): the gateway's own frames carry CH off unless a CS= is in force
  - On return: sets `bThermostatConnected = true` and prints "Thermostat connected"

### Loopback Test Mode

#### `static unsigned long simulateLoopbackResponse(unsigned long request)`
- **Purpose**: Generate fake boiler response for loopback testing (no hardware needed)
- **Behavior**:
  - WRITE_DATA (type 1), any MsgID 0-255: returns WRITE_ACK with the request data echoed. The table is not read.
  - Any other request type is answered as a read:
    - MsgID 128-255, past the end of `otLoopbackData[]`: returns UNKNOWN_DATA_ID with data 0. The table is not read (TASK-1072).
    - MsgID 0-127: returns READ_ACK with the table value, or UNKNOWN_DATA_ID with data 0 when the entry is 0xFFFF.
  - The range guard takes the table size from `sizeof(otLoopbackData) / sizeof(otLoopbackData[0])`, so it follows the declaration.
  - Builds every response with `buildOTResponse()`, which sets the parity bit.
  - Has no side effects. The caller, `sendMasterRequestAsync()`, bridges both frames to the parser and caches the response through `otBoilerCacheStore()`, which skips data-ids 128-255 (TASK-1177).
  - Host test: `test/host/build_and_run_loopback.ps1` runs it for every MsgID and message type. Add `-OldVsFix` to compare with the code before the TASK-1072 fix.

#### `static const uint16_t PROGMEM otLoopbackData[128]`
- **Purpose**: Simulated boiler data table for loopback mode, indexed by MsgID 0-127
- **Values**: Realistic f8.8 temperatures, modulation levels, counters, etc.; 0xFFFF for unsupported MsgIDs

### Flame Ratio Tracking (TASK-184)

#### `static void initFlameRatio()`
- **Purpose**: Initialize flame tracking ring buffers (called from `initOTDirect()`)

#### `static void flameRatioSet(bool flame)`
- **Purpose**: Called when flame state changes (from MsgID 0 response, bit 3)
- **Behavior**:
  - On first transition: pre-fills on-time buffer with 60 (sensible default for first incomplete minute)
  - Counts rising edges as one cycle
  - Accumulates elapsed on-time in current accumulator

#### `static void loopFlameRatio()`
- **Purpose**: Commit ring buffer every 60s and publish to MQTT
- **Behavior**:
  - Every 60 seconds: finalizes on-time for current minute, commits buffers, advances ring index
  - Publishes `otgw32/flame_duty_pct` (0-100) and `otgw32/flame_cycles_per_hour` (decimal) to MQTT

#### `uint8_t getFlameRatioDuty()`
- **Returns**: Flame on-time percentage over 3-hour window (0-100%)

#### `float getFlameRatioFreq()`
- **Returns**: Flame cycle frequency (cycles/hour, one decimal place)

### MQTT-Sourced Input Routing (TASK-185)

#### `void otdMqttSetRoomTemp(float tempC)`
- **Purpose**: Route room temperature from MQTT into MsgID 24 write cache
- **Behavior**:
  - Validates range [-40, 127]°C
  - Converts to f8.8 format
  - Enqueues WRITE_DATA frame via `enqueueWriteCommand()`

#### `void otdMqttSetRoomSetpoint(float tempC)`
- **Purpose**: Route room setpoint from MQTT into MsgID 16 write cache
- **Behavior**:
  - Validates range [-40, 127]°C
  - Converts to f8.8 format
  - Enqueues WRITE_DATA frame

### Status & JSON Serialization

#### `void updateOTDirectStatus()`
- **Purpose**: Refresh `state.otd` with current stats (called once per second)
- **Updates**:
  - `iScheduleTotal`, `iScheduleActive`, `iScheduleDisabled` (counts from schedule table)
  - `iOverrideCount` (active repeater overrides)
  - `bBypassActive`, `bStepUpEnabled`, `bMonitorMode`, `bMasterMode`
  - `eMode`, `iLastThermostatMs`

#### `void sendOTDirectOverridesJSON()`
- **Purpose**: Stream all active overrides as JSON into the per-request response stream (`restBeginStream()` and `JsonEmit`, ADR-146); called from `handleOTDirect()` in restAPI.ino
- **Format**: `{"overrides":{"write":[...], "response":[...], "modify":[...], "unknown":[...]}}`; all four arrays are always emitted

### Data Structures & State Variables

#### OpenTherm Interface Instances
- `static OpenTherm otMaster(PIN_OT_MASTER_IN, PIN_OT_MASTER_OUT)` - Master (boiler)
- `static OpenTherm otSlave(PIN_OT_SLAVE_IN, PIN_OT_SLAVE_OUT, true)` - Slave (thermostat), isSlave=true

#### Schedule Entry
```cpp
struct OTScheduleEntry {        // 8 bytes (TASK-3742)
  uint32_t lastSentMs;           // Timestamp of last send
  uint16_t cachedValue;          // f8.8 or raw
  uint8_t  msgId;                // Message ID 0-127
  uint8_t  intervalIdx      : 3; // One of six poll intervals; intervalMs() gives the time
  bool     disabled         : 1; // Auto-set on 3× UNKNOWN_DATA_ID
  bool     isWrite          : 1; // true=periodic WRITE, false=READ
  bool     valueSet         : 1; // true=cache populated (write entries only)
  bool     thermostatWrites : 1; // The thermostat writes this Data-ID itself
};
static OTScheduleEntry otSchedule[OT_SCHEDULE_SIZE] // 105 entries
```

#### Frame Override (Repeater Mode)
```cpp
struct OTFrameOverride {
  uint8_t  msgId;
  bool     active;
  uint16_t overrideValue;      // Data to inject into thermostat frame
};
static OTFrameOverride otOverrides[] // 9 entries: MsgID 1,7,8,14,16,24,56,57,71 (16 = BS= / MQTT room_setpoint rewrite)
```

**TT=/TC= remote-override state machine (TASK-466, ADR-223, PIC parity)**: in gateway mode the override is answer state only.
- The thermostat's READ of MsgID 9 gets READ_ACK with the override setpoint, its READ of MsgID 100 READ_ACK with the flags (TT `0x03`, TC `0x01`, `otdOverrideFlagsData()`; with `OH=1` also in the high byte), built by `otdRemoteOverrideReply()` from `replyToThermostat()`. MsgID 9 and 100 are never an alternative slot (`otdRemoteOverrideHoldsSlot()`): without an override the thermostat gets READ_ACK 0.
- Nothing is written to the boiler and the thermostat's WRITE 16 is not rewritten.
- Release rule (`onThermostatMsgID16()`, gateway.asm `roomsetptdiff`), the same for TT and TC: frames count only after the first MsgID 9 answer (`bMsgId9Answered`); a MsgID 16 within `OT_OVERRIDE_HONOR_DELTA_F88` (0.25 C) sets `bAccepted`; before acceptance the `OT_OVERRIDE_RELEASE_MISMATCHES`-th (4th) mismatch calls `clearRemoteOverride()`, after acceptance the first. `loopOTDirect()` calls it once per received thermostat frame.
- `clearRemoteOverride()` (TT=0, TC=0, release) clears the override state only; a BS= or MQTT room_setpoint write on MsgID 16 stays, and the first MsgID 9 read afterwards is answered READ_ACK 0 once. `BS=0` clears MsgID 16 whatever set it.
- Master mode (no thermostat, nobody reads MsgID 9): `setRemoteOverride()` enqueues WRITE 16 (setpoint) and WRITE 100 (flags); `clearRemoteOverride()` clears the MsgID 16 slot, puts a `BS=` or MQTT room_setpoint value back into it (`otdRoom16*`, TASK-1751) and enqueues WRITE 100 = 0.

`otRemoteOverride` holds the mode (`OT_OVERRIDE_NONE`/`TEMPORARY`/`CONSTANT`), the f8.8 value, the timestamps, `mismatchCount`, `bAccepted` and `bMsgId9Answered`.

#### Response Override
```cpp
struct OTResponseOverride {
  uint8_t  msgId;
  bool     active;
  uint16_t value;              // Data to return directly to thermostat
};
static OTResponseOverride otResponseOverrides[OT_RESPONSE_OVERRIDE_MAX] // 16 entries
```

#### Response Modifier
```cpp
struct OTResponseModify {
  uint8_t  msgId;
  bool     active;
  uint16_t value;              // Data to substitute in boiler response
};
static OTResponseModify otResponseModifiers[OT_RESPONSE_MODIFY_MAX] // 8 entries
```

#### Flame Ratio Buffer
```cpp
struct FlameRatioBuf {
  uint8_t buf[FLAME_BUF_SIZE]; // 180 slots (3 hours)
  uint32_t sum;                // Running sum for current ratio
  uint8_t  current;            // Accumulator for current minute
};
static struct {
  FlameRatioBuf on;            // Seconds of flame-on per minute
  FlameRatioBuf cycles;        // Flame-on transitions per minute
  uint8_t  idx;                // Current ring buffer index
  bool     currentFlame;       // Last observed flame state
  bool     init;               // true once first minute completes
  uint32_t lastEdge;           // millis() of last transition
  uint32_t lastInc;            // millis() of last 1-minute increment
} otFlame
```

#### Command Queue (Ring Buffer)
```cpp
static constexpr uint8_t OT_CMD_QUEUE_SIZE = 12;
static uint32_t otCmdQueue[OT_CMD_QUEUE_SIZE];
static uint8_t  otCmdHead = 0;   // Write position
static uint8_t  otCmdTail = 0;   // Read position
static uint8_t  otCmdQueueHighWater = 0;  // TASK-494: peak depth observed
```

**Coalesce-by-MsgID (TASK-494)**: `enqueueCommand()` walks the pending entries for any frame with the same MsgID and overwrites it in place rather than appending. This is the only correct behavior for the rapid `set MsgID 100=X` / `set MsgID 100=Y` sequences MQTT can produce - the older value is stale by definition; appending stacks would saturate the queue and surface as a queue-full error even when the actual demand is one slot. High-water (`otCmdQueueHighWater`) is published as a diagnostic so a genuine saturation versus a stale-value churn can be told apart at runtime.

#### Boiler Response Cache
```cpp
static uint16_t otBoilerCache[128];       // Indexed by MsgID
static bool     otBoilerCacheValid[128];  // Validity flags
```
Written only by `otBoilerCacheStore()`, which stores data-ids 0-127 and skips 128-255: masking an OEM data-id with 0x7F would put it in another id's slot (a Remeha MsgID 131 reply on MsgID 3, which `otDirectBoilerPresent()` and `otIsVentSlave()` read). TASK-1177; host proof `test/host/build_and_run_override_reply.ps1 -Suite 1177 -OldVsFix`. An UNKNOWN-DATA-ID reply clears the id's slot instead of storing its data bytes: the OpenTherm library reports UNKNOWN-DATA-ID as SUCCESS, and every cache reader (master-mode replies, the AUTO heating curve, the PI and CH-hysteresis paths, the flame ratio) keys on the valid flag. TASK-1184; host proof `-Suite 1184 -OldVsFix`.

#### Unknown-ID 3-Strike Counter
```cpp
static uint8_t otUnknownCounters[32];     // 128 MsgIDs × 2 bits = 32 bytes
```

### Utility Functions

#### `static bool probeOTBus()`
- **Purpose**: Check if OT master input shows idle (HIGH) state
- **Returns**: true if ≥70% of 10 samples are HIGH

#### `static void enableStepUp()`
- **Purpose**: Enable 24V step-up converter for OT slave bus

#### `static unsigned long buildOTResponse(uint8_t type, uint8_t msgId, uint16_t data)`
- **Purpose**: Build OT response frame with parity
- **Parameters**: type (4=READ_ACK, 5=WRITE_ACK, 7=UNKNOWN_DATAID)

#### `static inline void setOTParityBit(unsigned long &frame)`
- **Purpose**: Set bit 31 to make total number of 1-bits even

#### `static void updateWriteCache(uint8_t msgId, uint16_t value)`
- **Purpose**: Update periodic write cache for a MsgID in schedule table

#### `static void clearWriteOverride(uint8_t msgId)`
- **Purpose**: Clear both repeater override and write cache for a MsgID

#### `static bool checkBoolean(const char* value)`
- **Purpose**: Validate strict 0/1 input

#### 3-Strike Auto-Blacklist Helpers
- `getUnknownCount(uint8_t msgId)` - Get 2-bit counter for MsgID
- `incUnknownCount(uint8_t msgId)` - Increment (saturates at 3)
- `clearUnknownCount(uint8_t msgId)` - Reset counter
- The counters cover MsgIDs 0-127, the range otSchedule polls. Each helper ignores
  128-255 (bound derived from sizeof(otUnknownCounters)): the thermostat pass-through
  can relay OEM ids such as Remeha 131-133, and indexing them wrote past the array
  (TASK-1173).

#### Unknown-ID List Helpers
- `isUnknownId(uint8_t msgId)` - Check if MsgID in UI table

## Dependencies

### Internal Dependencies
- `enqueueOTFrame(buf, len, suppressOutput, source)` - frame producer entry (via `bridgeFrameToParser()`); `drainOTFrameQueue()` in `loop()` hands each frame to `processOT()` for parsing, MQTT publication, WebSocket broadcast and HA discovery
- `processOT(buf, len)` - called directly only for synthesized command responses (`synthesizeResponse()`, `otDirectBridgeProcessStatus()`, `otDirectBridgeProcessPRResponse()`)
- `satOwnsControlSetpoint()`, `satCommandInFlight()`, `satNotifyBoilerFrameSeen()`, `satSimulationBlocksBusTx()` - SAT coupling (SATcontrol.ino)
- `sendWebSocketJSON()` - mode and connection status messages
- `OTGWstream` - port 25238 mirror (`otDirectBridgeWriteLine()`), only while `settings.mqtt.bLegacyPort25238Enabled`
- `updateSetting(key, value)` - Persist settings changes to LittleFS
- `sendMQTTData(topic, value)` - Publish to MQTT
- `state.otd.*`, `state.otBus.*`, `state.debug.*` - Runtime state structure
- `settings.otd.*` - Persistent configuration structure
- `OTcurrentSystemState` - Parsed boiler data cache (populated by parser from OT frames)
- `DebugTln()`, `DebugTf()` - Telnet debug output

### External Dependencies
- **OpenTherm.h** (project-pinned library, `/src/libraries/OpenTherm/src/OpenTherm.h`): the submodule points at
  `rvdbreemen/opentherm_library`, branch `fix-timer-wrap`, commit `51aa68e` (Phunkafizer master `720cee9` plus the
  timer fixes of upstream PR Phunkafizer/opentherm_library#1: `isReady()` stays usable without a valid answer past
  2^31 us, `setDelay()` across the `micros()` wrap, `end()` resets the transmit state, a stalled transmit ends with
  TIMEOUT after 10 ms). Maintainer exception to the no-library-changes rule (Robert, DM 1571553430923911252 and
  1571560593712746617; TASK-1980). Back to Phunkafizer once the PR is merged there.
  - Classes: `OpenTherm` (master/slave, async/sync modes)
  - Enums: `OpenThermMessageType`, `OpenThermMessageID`, `OpenThermResponseStatus`
  - Methods: `begin()`, `sendRequestAsync()`, `sendResponse()`, `process()`, `getLastResponse()`, `getLastResponseStatus()`, `isReady()`, `handleInterrupt()`, `buildRequest()`, `buildResponse()`, `getMessageType()`, `getDataID()`, `isValidResponse()`, `parity()`
- **Arduino Core (ESP32)**
  - `attachInterrupt()` - Register ISRs
  - `digitalWrite()`, `pinMode()`, `digitalRead()`
  - `millis()` - Timer
  - `delay()`, `delayMicroseconds()`
  - `snprintf_P()`, `strlcpy()`, `dtostrf()` - String utilities
  - `constrain()`, `abs()`, `pow()`, `powf()`
- **Hardware**
  - GPIO pins: `PIN_OT_MASTER_IN`, `PIN_OT_MASTER_OUT`, `PIN_OT_SLAVE_IN`, `PIN_OT_SLAVE_OUT`, `PIN_STEPUP_ENABLE`, `PIN_BYPASS_RELAY` (if enabled)

## Operating Modes & Behavior

### Mode: Bypass (GW=P)
- **Thermostat**: Direct to boiler via relay; OT-direct master/slave not involved
- **Gateway**: Relay closed (thermostat bypasses ESP32)
- **Use case**: Emergency failover when OT-direct disabled
- **Precondition**: `HAS_BYPASS_RELAY && settings.otd.bHasBypassRelay`

### Mode: Gateway (GW=1, default)
- **Thermostat**: Sends to OT-direct slave
- **Master**: Forwards to boiler with optional overrides
- **Overrides**: UI (unknown-ID), SR (response), repeater (value injection)
- **Scheduler**: Runs periodic reads/writes to boiler
- **Slots with a thermostat (TASK-1707)**: one boiler frame per thermostat frame; the gateway's own reads and queued
  commands go out only in the slot of a thermostat request the boiler does not support (`otdAltSlotTaken()`), as on the PIC
- **Flow and return temperature slot (TASK-1759, ADR-224; TASK-3779, ADR-383, ADR-422)**: when no valid MsgID 25 or MsgID 28 arrived for 30 s and SAT is on (not in SAT
  simulation), the gateway takes the slot of one supported thermostat READ every 30 s (`otdRetSlotTaken()`, checked
  right after the TASK-1707 slot, for MsgID 25 first and then for MsgID 28, each with its own 30 s; MsgID 25 also while SAT
  has handed the boiler back): that MsgID goes to the boiler and the thermostat gets READ_ACK with the boiler's cached
  value for the ID it asked. Only the candidate read is used: the first READ the boiler answers READ_ACK unmodified,
  never MsgID 0, a write, MsgID 9/100, an SR=/UI= ID, the MsgID being read, or a question with an index (MsgID 11, 13, 89, 91, 93, 94, 95,
  106, 108) or with flags of the thermostat (MsgID 70, 101); its cached answer must be younger than 30 s
  (`otdRetNoteReply()` stamps it). A deliberate deviation from the PIC (ADR-224); PIC boards are unchanged
  (Q-1759b). MsgID 25 waits until the thermostat has not asked it for 45 s (`otdFlowThermostatAsks()`), and is tried again after 10 s
  instead of 30 s while SAT has a usable flow temperature (`satFlowUsable()`). Three Unknown-DataID answers in a row stop the reads until
  another answer or a restart (`otdFlowUnknownRow` for 25, the 3-strike counter for 28). `otdFlowReadHasNoSlot()` is true when no read of MsgID 25 went out for 120 s; SAT shows it as `pm25_no_slot`.
  Host tests: `tests/test_otd_return_temp_slot.py`, `tests/test_otd_flow_temp_slot_3779.py`
- **Use case**: Normal operation with thermostat + boiler

### Mode: Monitor (GW=0 or GW=M)
- **Thermostat**: Transparent pass-through (all frames unmodified)
- **Master**: Never injects own frames (scheduler skipped)
- **Overrides**: Disabled
- **Use case**: Logging/monitoring without interference

### Mode: Master (GW=2/S)
- **Thermostat**: Optional; if present, we respond from cache (we ARE the boiler)
- **Master**: Sole OT master, runs full scheduler
- **Slave**: Conditional (depends on `settings.otd.bEnableSlave`)
- **Use case**: Standalone control without thermostat

### Mode: Loopback (GW=L)
- **Boiler**: Simulated; `sendMasterRequestAsync()` answers each request with `simulateLoopbackResponse()` instead of sending it to the boiler
- **Thermostat**: Optional; frames from a connected thermostat take the gateway-mode path. UI/SR table hits are answered directly; the other frames get the repeater overrides and go to the simulator
- **Master**: The scheduler still runs; its requests are answered instantly
- **Use case**: Testing full stack (parser, MQTT, WebSocket, HA) without hardware

## Key Intervals & Timing

| Interval Name           | Duration  | Purpose |
|-------------------------|-----------|---------|
| OT_FRAME_GAP_MS         | 1 s       | Longest gap between two frames; MI= can make it shorter |
| OT_FLOOD_GAP_MS         | 500 ms    | Gap during SAT's start-up flood |
| OT_STATUS_INTERVAL_MS   | 2 s       | MsgID 0 (OT_STATUS_FIRST_MS, 3 s, until the unknown IDs are out of the table) |
| OT_TEMP_INTERVAL_MS     | 10 s      | MsgID 25, flow temperature |
| OT_MID_INTERVAL_MS      | 15 s      | MsgIDs 28 and 17, and the write of MsgID 1 |
| OT_WRITE_INTERVAL_MS    | 30 s      | Other periodic writes, and MsgID 18 |
| OT_READ_INTERVAL_MS     | 60 s      | Other temperatures |
| OT_SLOW_INTERVAL_MS     | 600 s     | Config, diagnostics, boundaries, counters |
| OT_UNKNOWN_RETRY_MS     | 30 s      | An ID that answered Unknown-DataID, after the first round |
| OT_VENT_FAST_INTERVAL_MS | 10 s     | MsgID 70/71 poll when the slave is a ventilation/HRV unit |
| OT_CSC2_EXPIRY_MS / OT_SC_EXPIRY_MS | 63.5 s / 63.5 s | CS=/C2= (8 C or more) and SC= overrides expire without a refresh; CS=/C2= below 8 C never expire |
| OT_DHW_PUSH_TIMEOUT_MS  | 30 s      | DHW push state machine timeout |
| FLAME_BUF_SIZE          | 180 min   | 3-hour rolling window (flame ratio) |
| Loop schedule check     | 10 ms     | Scheduler polling interval |
| Status update           | 1 s       | `updateOTDirectStatus()` cadence |

## Known Constraints & Edge Cases

1. **Manchester Encoding**: OT bus operates at ~1kHz; frame transmission takes ~150ms
2. **Thermostat Timeout**: fixed 3 s without a thermostat frame (TASK-1802 bug 9); no setback on a loss (TASK-1806)
3. **3-Strike Auto-Blacklist**: MsgIDs returning UNKNOWN_DATA_ID ≥3 times are auto-disabled; manual `AA=MsgID` re-enables
4. **Response vs Request Paths**: Response modifiers (RM=) applied only in gateway mode; repeater overrides (value injection) applied in both gateway and master modes
5. **Loopback Mode**: Simulation is instant (no timing); useful for testing parser/MQTT without OT hardware
6. **Master mode CH enable**: `buildStatusRequest()` clears bit 0 of the MsgID 0 master status while master mode has no CS override (an external `CS=` or a thermostat MsgID 1 write) and SAT is not enabled (`satOwnsControlSetpoint()`); with an override, bit 0 follows `CH=` (`otChModeOff`). Gateway mode is unchanged
7. **Flame Ratio**: Pre-filled to 60s on first transition; 0 if not yet initialized
8. **Command Queue**: 12-frame limit; drops commands if full (logs error)
9. **Write Cache**: Periodic writes inactive until `valueSet=true` (first command sets value)
10. **Fake Room Setpoint (BS=)**: Intercepts thermostat's own MsgID 16 frame, replaces data bytes before forwarding (same mechanism as PIC gateway.asm:3019-3024)

## Testing & Verification

- **Loopback Mode**: `GW=L` enables full-stack testing with simulated boiler (parser, MQTT, WebSocket, HA discovery all functional)
- **Summary Mode**: `PS=1` emits comma-separated values matching PIC format (useful for scripting/monitoring)
- **Debug Output**: `state.debug.bOTmsg` enables telnet logging of OT frames
- **REST API**: `/api/v2/otdirect/status` returns JSON with schedule/override counts, mode, connectivity
- **MQTT Topics**:
  - `otgw32/flame_duty_pct` - Flame on-time % (under the configured MQTT top topic)
  - `otgw32/flame_cycles_per_hour` - Flame cycle frequency
  - Standard OT topics populated by parser (temperature, modulation, etc.)

---

## File Locations & References

- **Main Implementation**: `/src/OTGW-firmware/OTDirect.ino`
- **OpenTherm Library**: `/src/libraries/OpenTherm/src/OpenTherm.h` (frame encoding, Manchester encoding, ISR-based state machine)
- **OTGWSerial Library**: `/src/libraries/OTGWSerial/OTGWSerial.h` (PIC communication - not used in OT-direct, included for reference)
- **Settings Structure**: `OTGW-firmware.h` (`settings.otd.*`)
- **State Structure**: `OTGW-firmware.h` (`state.otd.*`, `state.otBus.*`)
- **Parser Integration**: `OTGW-Core.ino` (`processOT()` callback)
- **MQTT Integration**: `MQTTstuff.ino` (`sendMQTTData()`)

---

## Implementation Notes

### Async Non-Blocking Design
The OTDirect module never blocks the main scheduler. Boiler communication uses OpenTherm's `sendRequestAsync()` method with completion checks via `isReady()` in the main loop. Thermostat frames are processed as they arrive on the slave ISR; responses are sent asynchronously from `handleMasterResponse()` or `handleMasterModeSlaveFrame()`.

### Frame Bridging Pattern
All 32-bit OT frames (request, response, gateway-generated) are formatted as 9-character hex strings and fed through `processOT()`, which reuses the entire existing stack (parser, MQTT, REST, WebSocket, HA discovery). The frames travel through `enqueueOTFrame()` (source `OTFRAME_SRC_OTDIRECT`, or `OTFRAME_SRC_OTDIRECT_LOCAL` for gateway-made answers), so `processOT()` runs on the loop task from `drainOTFrameQueue()`. This design eliminates code duplication and ensures consistent handling across all communication paths.

### Command Emulation Strategy
The `handleOTDirectCommand()` function implements full PIC command compatibility by translating text commands to OpenTherm frames, state changes, or local overrides. Commands are processed immediately or queued (for boiler transmission) and synthesized responses are generated to maintain the illusion of a real PIC gateway.

### Flame Ratio Tracking
The flame on-time and cycle frequency (TASK-184) are tracked in a 180-minute rolling window (3 hours), matching OT-Thing behavior. A ring buffer structure with running sums provides O(1) updates and efficient duty-cycle/frequency calculations.
