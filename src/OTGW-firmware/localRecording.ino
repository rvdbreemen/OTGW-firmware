/*
***************************************************************************
**  Program  : localRecording.ino
**  Version  : v2.0.0-beta.1000
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Local diagnostic recording (TASK-2984, ADR-268): start, stop and the boot
**  resume behind /api/v2/diag/recording. The ring is the remote telemetry
**  recorder's local ring (RemoteTelemetryDevice.h); a build without that
**  recorder has no local recording and the routes answer 404.
**
**  TERMS OF USE: GNU GPLv3. See OTGW-firmware.h for the full notice.
***************************************************************************
*/

#if HAS_REMOTE_TELEMETRY

// Manual start (REST). A refusal is not an error: the status reports diagStartReasonText().
DiagStartResult recordingStart()
{
  const DiagStartResult r = (DiagStartResult)remoteTelemetryLocalStart();
  if (r == DIAG_START_OK) updateSetting("DiagRecordingOn", "true");
  return r;
}

bool recordingStop()
{
  const bool ok = remoteTelemetryLocalStop();
  if (ok) updateSetting("DiagRecordingOn", "false");     // a stop that hit a busy lock leaves the recording on, so the setting stays on
  return ok;
}

// From setup() after the reboot log is written: a recording that was on when the unit rebooted starts again; the
// reboot is its first event (EV_REBOOT) once the recorder captures.
void recordingBootResume()
{
  if (!settings.diag.bRecordingOn) return;
  const uint8_t r = remoteTelemetryLocalStart();
  DebugTf(PSTR("Recorder: resume %s%s%s\r\n"), r == DIAG_START_OK ? "started" : "refused", r == DIAG_START_OK ? "" : ": ",
          diagStartReasonText((DiagStartResult)r));
}

#endif   // HAS_REMOTE_TELEMETRY
