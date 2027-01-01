/*
***************************************************************************
**  Program  : OToverrideMark.h
**  Version  : v2.0.5-beta.12
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Which frame carries a value that the gateway put in (TASK-3981)?
**  The OT log marks that frame with '*' and prints the value, and the
**  list of overrides (ADR-118, ADR-438) stores it.
**
**  The answer needs the whole exchange, not one frame. T = the question of
**  the thermostat, R = what the gateway sends to the boiler in its place,
**  B = the answer of the boiler, A = what the gateway answers the
**  thermostat in its place.
**   - Only the data of the question changed (CS=, MM=, CH=): R holds the
**     value of the gateway. A gives the thermostat its own data back, so
**     it notices nothing. A '*' there would show the wrong number.
**   - The type changed too (OT=: a read of MsgID 27 becomes a write): the
**     PIC fills in its own value again, so R and A both hold it.
**  Source: gateway.asm 6.8 (OverrideUsed, setbyte1, SendAltResponse).
**
**  No Arduino or firmware state in here, so a host test compiles it as it is.
**
**  TERMS OF USE: GNU GPLv3. See OTGW-firmware.h for the full notice.
***************************************************************************
*/

#pragma once

#include <stdint.h>

// OpenTherm message types (spec v4.2 table 2), as OTGW-Core.h OTLibMessageType.
static const uint8_t OT_MARK_READ_DATA  = 0;
static const uint8_t OT_MARK_WRITE_DATA = 1;
static const uint8_t OT_MARK_READ_ACK   = 4;

// The verdict on one frame. It travels with the frame in OpenthermData_t::overrideMark.
static const uint8_t OT_MARK_NONE    = 0;
static const uint8_t OT_MARK_REQUEST = 1;   // an R with the value of the gateway
static const uint8_t OT_MARK_ANSWER  = 2;   // an A with the value of the gateway

// The exchange that is going on. A T starts it, an A ends it.
struct OtMarkExchange {
  bool     haveT       = false;
  bool     haveB       = false;
  bool     replaced    = false;   // an R with another type or other data took the place of the T
  bool     typeChanged = false;   // ... and the type was another one
  bool     otherR      = false;   // an R without its T: a question of the gateway itself, or the T got lost
  uint8_t  tId = 0, tType = 0, bId = 0, bType = 0, otherRId = 0;
  uint16_t tData = 0, bData = 0;
};

// Can the value of MsgID 27 be a measurement of a sensor on the PIC itself? The PIC sends that in the same way as an OT= value.
// PR=G gives the functions of GPIO A and B, and 7 on B is the temperature sensor. PR=D then says O (outside) or R (return).
// PR=D alone is not enough: it also says O without a sensor. Not read yet counts as "can be", so nothing is marked by guess.
// A mixed-up answer counts as not read: a recording holds a PR=G stored as "0PR: W=".
// A PIC older than version 5 has no PR=D. OT-Direct has no PIC and no such sensor.
static inline bool otOutsideCanBeSensor(bool picBoard, const char* gpio, const char* tempSensor)
{
  if (!picBoard) return false;
  if (gpio[0] < '0' || gpio[0] > '9' || gpio[1] < '0' || gpio[1] > '9') return true;
  if (gpio[1] != '7') return false;
  return tempSensor[0] != 'R';
}

// The answers that say "no override": 0 on MsgID 9 and 39 (room setpoint), 99 (operating mode) and 100 (function of the override).
static inline bool otAnswerSaysNoOverride(uint8_t type, uint8_t id, uint16_t data)
{
  return type == OT_MARK_READ_ACK && data == 0 && (id == 9 || id == 39 || id == 99 || id == 100);
}

// One frame at arrival, in bus order. src is the source letter ('T', 'B', 'R', 'A'), data the 16 data bits.
// local: the gateway made the frame itself (OT-Direct); replayed: a line of the simulation file.
// outsideCanBeSensor: see above. remoteOverride: a TT= or TC= is active on OT-Direct.
static inline uint8_t otOverrideMarkNote(OtMarkExchange& x, char src, uint8_t type, uint8_t id, uint16_t data,
                                         bool local, bool replayed, bool outsideCanBeSensor, bool remoteOverride)
{
  if (src == 'T') {
    x = OtMarkExchange();
    x.haveT = true; x.tId = id; x.tType = type; x.tData = data;
    return OT_MARK_NONE;
  }
  if (src == 'B') {
    x.haveB = true; x.bId = id; x.bType = type; x.bData = data;
    return OT_MARK_NONE;
  }
  if (src == 'R') {
    if (!x.haveT || x.haveB || x.tId != id) {
      x.otherR = true; x.otherRId = id;
      return OT_MARK_NONE;
    }
    if (x.tType == type && x.tData == data) return OT_MARK_NONE;   // sent on as it was
    x.replaced = true;
    x.typeChanged = (x.tType != type);
    const bool statusId = (id == 0 || id == 70 || id == 101);      // a read that carries the flags of the master
    if (type != OT_MARK_WRITE_DATA && !(type == OT_MARK_READ_DATA && statusId)) return OT_MARK_NONE;
    return (id == 27 && outsideCanBeSensor) ? OT_MARK_NONE : OT_MARK_REQUEST;
  }
  if (src != 'A') return OT_MARK_NONE;

  const OtMarkExchange was = x;
  x = OtMarkExchange();
  if (type != OT_MARK_READ_ACK) return OT_MARK_NONE;               // a Write-Ack mostly repeats the thermostat, or holds no value
  if (id == 6 || id == 28 || id == 125) return OT_MARK_NONE;       // always written by the PIC, or always a measurement: no command
  if (otAnswerSaysNoOverride(type, id, data)) return OT_MARK_NONE;
  if (id == 27 && outsideCanBeSensor) return OT_MARK_NONE;
  if (was.haveT && was.tId == id && was.replaced) return was.typeChanged ? OT_MARK_ANSWER : OT_MARK_NONE;
  if (was.otherR && was.otherRId == id) return OT_MARK_NONE;       // the T is not known, so neither is what the gateway changed
  if (was.haveB && was.bId == id) {
    if (id == 56 || id == 57) return OT_MARK_NONE;                 // can be the PIC's own maximum instead of SW= or SH=
    return (was.bType != type || was.bData != data) ? OT_MARK_ANSWER : OT_MARK_NONE;
  }
  // No answer of the boiler on this MsgID: the PIC used the turn for another question. Only the ids of which the value is
  // known to come from a command. OT-Direct in master mode answers from its cache, where MsgID 9 can also be the boiler's.
  if (replayed) return OT_MARK_NONE;
  if (id == 27) return local ? OT_MARK_NONE : OT_MARK_ANSWER;
  if (id == 9)  return (!local || remoteOverride) ? OT_MARK_ANSWER : OT_MARK_NONE;
  return OT_MARK_NONE;
}
