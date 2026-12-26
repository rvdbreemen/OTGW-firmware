/*
***************************************************************************
**  Program  : Locationtypes.h
**  Version  : v2.0.0-beta.1000
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Per-component types header for the location of the gateway (ADR-079, ADR-336).
**  Contents:
**    - LocationSection (settings.location: latitude and longitude of the home)
**
**  TERMS OF USE: GNU GPLv3. See OTGW-firmware.h for the full notice.
***************************************************************************
*/

#pragma once

// TASK-3341 (ADR-336): the location is a general gateway setting, not a SAT setting. SAT reads it for the weather fetch and the sun
// elevation, remote telemetry needs it, the web UI asks for it in onboarding. 0,0 = no location (never set, cleared, or opted out).
// ini keys locationlat / locationlon (2 decimals); the old keys SATweatherlat / SATweatherlon stay as aliases (settingStuff.ino).
struct LocationSection {
  float fLat = 0.0f;   // latitude in degrees, -90..90
  float fLon = 0.0f;   // longitude in degrees, -180..180
};
