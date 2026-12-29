/*
***************************************************************************
**  Program  : graphHistoryStuff.ino
**  Version  : v2.0.0-beta.1048
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Device-side history of the Monitor graph series (TASK-1296): sampling from
**  the OT state once per slot (30 s, or 120 s with PSRAM) and GET /api/v2/graph/history. The pure
**  ring, commit and JSON logic is in graphHistoryStuff.h (host-tested).
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.
***************************************************************************
*/

static GraphHistRing  graphHistRing;
static GraphHistClock graphHistClock;
static PlatformMutex  graphHistMutex = nullptr;

// One block for the whole boot, allocated here and never freed: two exceptions to ADR-053, whose rule is about blocks that come and go.
// PSRAM boards keep 7 days (5046 slots, 90828 B) in PSRAM (ADR-193, ADR-245). Only when that block is not there, on a board without
// PSRAM or after a failed allocation, the small ring (126 slots, 2268 B) comes from the internal heap (ADR-420). When that fails too
// there is no history in this boot: graphHistReady() is false, the tick stores nothing and the request gets the low-memory answer.
void graphHistoryInit()
{
  if (void* big = platformPsramAllocOnce(GRAPH_HIST_LARGE_SLOTS * sizeof(GraphHistSlot))) {
    graphHistInit(graphHistRing, graphHistClock, (GraphHistSlot*)big, GRAPH_HIST_LARGE_SLOTS, GRAPH_HIST_LARGE_INTERVAL_S);
    DebugTf(PSTR("Graph history: %u slots of %u s in PSRAM\r\n"), (unsigned)graphHistRing.cap, (unsigned)graphHistRing.intervalS);
  } else if (void* small = platformInternalAllocOnce(GRAPH_HIST_SMALL_SLOTS * sizeof(GraphHistSlot))) {
    graphHistInit(graphHistRing, graphHistClock, (GraphHistSlot*)small, GRAPH_HIST_SMALL_SLOTS, GRAPH_HIST_SMALL_INTERVAL_S);
    DebugTf(PSTR("Graph history: %u slots of %u s in internal RAM\r\n"), (unsigned)graphHistRing.cap, (unsigned)graphHistRing.intervalS);
  } else {
    DebugTln(F("Graph history: no memory, off until the next restart"));
  }
  if (graphHistMutex == nullptr) graphHistMutex = platformMutexCreate();
}

// A value counts as present only after the boiler has answered that MsgID. After a replay the values of the recording stay in memory
// until the real bus replaces them: those do not count (ADR-405).
static inline bool graphHistSeen(uint8_t msgId) { return getMsgLastUpdated(msgId) != 0 && !otValueReplayed(msgId); }

// Called from doTaskEvery1s() on the loop task, the task that runs processOT(),
// so OTcurrentSystemState is read without a lock. Only the ring write and the
// clock update take the mutex (the REST handler reads them on async_tcp).
void graphHistoryTick()
{
  uint8_t f = 0;
  if (isFlameStatus())             f |= GRAPH_HIST_FLAG_FLAME;
  if (isDomesticHotWaterActive())  f |= GRAPH_HIST_FLAG_DHW;
  if (isCentralHeatingActive())    f |= GRAPH_HIST_FLAG_CH;
  if (state.debug.bOTGWSimulation || settings.sat.bSimulation) f |= GRAPH_HIST_ACC_SIM;   // ADR-405: replay or simulated boiler, not measured
  // The flags of a recording stay in memory too, until the boiler itself answers MsgID 0; a request alone also marks that value as real.
  if (state.debug.bOTGWSimulation) graphHistClock.statusReplayed = true;
  else if (graphHistClock.statusReplayed && boilerAnswerAgeS(0, millis()) == 0) graphHistClock.statusReplayed = false;
  if (graphHistClock.statusReplayed) f &= GRAPH_HIST_ACC_SIM;
  graphHistClock.flagsAcc |= f;

  const uint32_t k = graphHistIntervalsDue(graphHistRing, graphHistClock, millis());
  if (k == 0) return;

  GraphHistSlot s = graphHistEmptySlot();
  s.flow    = graphHistEncTemp(OTcurrentSystemState.Tboiler, graphHistSeen(25));
  s.ret     = graphHistEncTemp(OTcurrentSystemState.Tret,    graphHistSeen(28));
  s.chSet   = graphHistEncTemp(OTcurrentSystemState.TSet,    graphHistSeen(1));
  s.roomSet = graphHistEncTemp(OTcurrentSystemState.TrSet,   graphHistSeen(16));
  // TASK-2018 (ADR-256): the target SAT regulates to (target_temp of /api/v2/sat/status), only while SAT is enabled.
  s.satTarget = graphHistEncTemp(settings.sat.fTargetTemp, satIsEnabled());
  // TASK-3007 (ADR-291): the room SAT regulates on (the value of satGetRoomTemp(), /api/v2/sat/status room_temp), only while
  // SAT is enabled and its room is not lost; satRoomForHistory() is NAN when no source has a usable value.
  {
    const bool satOn = satIsEnabled() && !state.sat.bRoomTempLost;
    const float satRoomC = satOn ? satRoomForHistory() : NAN;
    s.satRoom = graphHistEncTemp(satRoomC, satOn && !isnan(satRoomC));
  }
  // TASK-1578: a slot taken during a room dropout stores no value (same rule as the live graph).
  const uint16_t trAt = getMsgLastUpdated(24);   // 0 = never reported
  s.room    = graphHistEncRoom(OTcurrentSystemState.Tr, graphHistSeen(24), satIsEnabled() && state.sat.bRoomTempLost,
                               elapsedTrackedSeconds(currentTrackedSeconds(), trAt));
  s.mod     = graphHistEncMod (OTcurrentSystemState.RelModLevel, graphHistSeen(17));
  // Outside follows the browser rule (v2.js): weather API when valid, else MsgID 27. TASK-1937: valid means fresh,
  // SAT's rule. Since TASK-3856 bValid also goes off when the last fetch is too old; the age check here covers the time until that happens.
  const bool wxFresh = state.sat.weather.bValid && state.sat.weather.iLastUpdateMs != 0 &&
                       (uint32_t)(millis() - state.sat.weather.iLastUpdateMs) < GRAPH_HIST_WEATHER_VALID_MS;
  if (wxFresh) s.outside = graphHistEncTemp(state.sat.weather.fTemperature, true);
  else                          s.outside = graphHistEncTemp(OTcurrentSystemState.Toutside, graphHistSeen(27));

  platformMutexLock(graphHistMutex);
  graphHistCommit(graphHistRing, graphHistClock, k, s);
  platformMutexUnlock(graphHistMutex);
}

// GET /api/v2/graph/history. Runs on async_tcp. head, count and the newest-slot
// age are frozen ONCE under the mutex into a per-response snapshot. The chunked
// emitter re-runs once per ~1460 B TCP window and every pass must produce the
// same bytes, so the closure reads only the snapshot and the slot data: it takes
// no lock and never reads millis() or the live head/count. The response stops
// GRAPH_HIST_MARGIN slots short of the ring size.
//
// The margin counts PUSHED SLOTS, not ticks. One late tick can push many gap slots
// at once (graphHistCommit). 6 slots are 3 minutes on the small ring (30 s slots) and
// 12 minutes on the large ring (120 s slots). A stream that is open longer reads slots
// that were written again: a client that stops reading can cause that, and so can a
// 1 Hz tick that stalls. restSendChunked sees the difference and breaks the answer off,
// so the client gets a failed request and never a complete body with wrong values.
void sendGraphHistory()
{
  if (!graphHistReady(graphHistRing) || platformMaxFreeBlock() < 8192) { sendApiBusyLowHeap(); return; }

  // TASK-1963 (ADR-245): ?hours=N (1..168) asks for a longer window than the default 24 h; a window
  // of more than GRAPH_HIST_MAX_EMIT ring slots comes back thinned (graphHistMakeSnapshot).
  uint32_t windowS = GRAPH_HIST_DEFAULT_WINDOW_S;
  if (hasArgCompat("hours")) {
    const long h = atol(argCompat("hours"));
    if (h >= 1) windowS = (uint32_t)((h > 168 ? 168 : h) * 3600L);
  }

  auto snap = std::make_shared<GraphHistSnapshot>();
  if (!platformMutexLock(graphHistMutex, 100)) { sendApiBusy(F("history busy")); return; }
  *snap = graphHistMakeSnapshot(graphHistRing, graphHistClock, millis(), windowS);
  platformMutexUnlock(graphHistMutex);

  webPushHeader(F("Cache-Control"), F("no-cache"));
  restSendChunked("application/json", [snap](JsonEmit& je) {
    graphHistEmitJson(je, graphHistRing, *snap);
  });
}

/***************************************************************************
*
* This program is free software: you can redistribute it and/or modify
* it under the terms of the GNU General Public License as published by
* the Free Software Foundation, either version 3 of the License, or
* (at your option) any later version.
*
* This program is distributed in the hope that it will be useful,
* but WITHOUT ANY WARRANTY; without even the implied warranty of
* MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
* GNU General Public License for more details.
*
* You should have received a copy of the GNU General Public License
* along with this program. If not, see <https://www.gnu.org/licenses/>.
*
****************************************************************************
*/
