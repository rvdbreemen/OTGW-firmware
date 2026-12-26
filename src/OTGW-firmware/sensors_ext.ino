/*
**  Program  : output_ext.ino
**  Version  : v2.0.0-beta.1014
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**  Contributed by Sjorsjuhmaniac
**  Modified by Rob Roos to enable MQ autoconfigure and cleanup
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.   
** 
** most code shamelessly copied from Miles Burton's - Arduino Dallas library
** example 'Multiple'   
*/
// Number of temperature devices found
int numberOfDevices;

const float SIM_SENSOR_MIN = 20.0f;
const float SIM_SENSOR_MAX = 60.0f;
const int SIM_SENSOR_COUNT = 3;
const uint32_t SIM_SENSOR_UPDATE_INTERVAL_SECONDS = 10;

static time_t simLastUpdateTime = 0;

const uint8_t DallasSimDeviceAddresses[SIM_SENSOR_COUNT][8] = {
  {0x28, 0xD0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
  {0x28, 0xD0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02},
  {0x28, 0xD0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x03}
};

// --- dallasLabels begin
// TASK-1912: the RAM copy of /dallas_labels.ini. GET /api/v2/sensors/labels answers from it and POST/PUT replaces it, so
// the web UI's read-merge-write (v2.js saveDallasLabel) always reads the last write: before, a POST wrote the file on
// async_tcp and a second edit could merge onto a stale read. The loop task writes the file when the copy changed (temp
// file + rename, so a power cut keeps the old file), never while flashing, and doRestart() flushes it like the
// settings. ensureSensorDefaultLabels() (setup, or async_tcp for telnet key d and REST) works on the file under the same lock and reloads the copy.
// The mutex guards the copy; REST takes it with a short wait and answers 503 when busy (fetchWithRetry retries).
// The loop flush holds it only to copy the next piece of the labels to the stack: the flash write (up to ~1 s) runs
// without it, so REST never waits on flash (TASK-3742: no second buffer of 2 KB). A generation counter tells the flush
// whether a POST arrived during the write; then the copy stays dirty and the next pass writes it. Only doRestart(), the
// rename at the end of a write and the reload of a changed file hold the lock across a file access. Every task logs only
// after the unlock: a log line takes the telnet lock, and telnet key d takes that lock first and this one second.
// FSexplorer can upload or delete the file directly (async_tcp). It calls dallasLabelsFileChanged(), which only
// records a reload request and the generation at that moment; the loop task reads the file and takes it over unless
// a POST came after the request (the last action wins). The reload runs before the flush in the same pass, and the flush
// looks for a request again before the rename, so an older edit never writes over the user's file (TASK-3817).
static const size_t   DALLAS_LABELS_MAX = 2048;              // = the POST body limit in updateAllDallasLabels()
static const char     kDallasLabelsFile[] = "/dallas_labels.ini";
static const char     kDallasLabelsTmp[]  = "/dallas_labels.tmp";
static char           s_dlBuf[DALLAS_LABELS_MAX + 1] = "{}";
static const size_t   DL_CHUNK = 128;                        // bytes the loop flush copies to the stack per piece
static uint32_t       s_dlGen = 0;                           // counts replacements of the copy
static bool           s_dlReloadReq = false;                 // FSexplorer changed the file: reload on the loop task
static uint32_t       s_dlReloadGen = 0;                     // s_dlGen when that request was made
static bool           s_dlDirty = false;                     // the copy differs from the file
static bool           s_dlUnread = false;                    // the file holds something that the copy does not: no default labels
static uint32_t       s_dlRetryMs = 0;                       // a failed write waits before the next try
static PlatformMutex  s_dlMutex = nullptr;

bool dallasLabelsLock(uint32_t waitMs) { return platformMutexLock(s_dlMutex, waitMs); }
void dallasLabelsUnlock() { platformMutexUnlock(s_dlMutex); }
const char* dallasLabelsJson() { return s_dlBuf; }           // caller holds the lock

// Caller holds the lock and has validated json as a flat object of at most DALLAS_LABELS_MAX bytes.
void dallasLabelsReplaceLocked(const char* json, size_t len) {
  if (len > DALLAS_LABELS_MAX) len = DALLAS_LABELS_MAX;
  memcpy(s_dlBuf, json, len);
  s_dlBuf[len] = '\0';
  s_dlGen++;
  s_dlDirty = true;
  s_dlUnread = false;
  s_dlRetryMs = 0;
}

// Read /dallas_labels.ini into buf (DALLAS_LABELS_MAX + 1 bytes); "{}" when it is missing, empty, too large or not
// an object. Returns the size of a file that was not loaded because it is empty or too large, else -1; the caller logs
// that after the unlock.
static int32_t readDallasLabelsFile(char* buf) {
  strlcpy(buf, "{}", DALLAS_LABELS_MAX + 1);
  s_dlUnread = !LittleFSmounted;
  if (!LittleFSmounted) return -1;
  File f = LittleFS.open(kDallasLabelsFile, "r");
  if (!f) {
    s_dlUnread = LittleFS.exists(kDallasLabelsFile);          // there, but no memory to open it
    return -1;
  }
  const size_t size = f.size();
  if (size == 0 || size > DALLAS_LABELS_MAX) {
    f.close();
    s_dlUnread = size != 0;
    return (int32_t)size;
  }
  const size_t n = f.read(reinterpret_cast<uint8_t*>(buf), DALLAS_LABELS_MAX);
  f.close();
  buf[n] = '\0';
  if (n != size || buf[0] != '{' || buf[n - 1] != '}') {
    strlcpy(buf, "{}", DALLAS_LABELS_MAX + 1);
    s_dlUnread = true;
  }
  return -1;
}

static int32_t loadDallasLabelsLocked() {
  const int32_t skipped = readDallasLabelsFile(s_dlBuf);
  s_dlDirty = false;
  return skipped;
}

static void logDallasLabelsSkipped(int32_t size) {            // without the lock
  if (size >= 0) DebugTf(PSTR("Dallas labels: %s has %u bytes, not loaded (max %u)\r\n"), kDallasLabelsFile, (unsigned)size,
                         (unsigned)DALLAS_LABELS_MAX);
}

// Setup, loop task: read the file once, before the web server starts.
void loadDallasLabels() {
  if (s_dlMutex == nullptr) s_dlMutex = platformMutexCreate();
  platformMutexLock(s_dlMutex);
  const int32_t skipped = loadDallasLabelsLocked();
  platformMutexUnlock(s_dlMutex);
  logDallasLabelsSkipped(skipped);
}

// Write json to /dallas_labels.ini through the temp file; fsCommitTempFile() (TASK-1913) checks the size and renames,
// and on a failure removes the temp file, so the old file stays.
static bool writeDallasLabelsFile(const char* json, size_t len) {
  if (!LittleFSmounted) return false;
  File f = LittleFS.open(kDallasLabelsTmp, "w");
  if (f) {
    f.write(reinterpret_cast<const uint8_t*>(json), len);
    f.close();
  }
  return fsCommitTempFile(kDallasLabelsTmp, kDallasLabelsFile, len);
}

// Caller holds the lock (flushDallasLabels).
static bool flushDallasLabelsLocked() {
  if (!s_dlDirty) return true;
  if (s_dlReloadReq && s_dlReloadGen == s_dlGen) return true;   // the file is newer than the copy (TASK-3817)
  if (!writeDallasLabelsFile(s_dlBuf, strlen(s_dlBuf))) return false;
  s_dlDirty = false;
  return true;
}

// Loop task: write the copy when it changed, in pieces of DL_CHUNK bytes. The lock is held to copy one
// piece and for the rename, never across the write of the text. A POST between two pieces would make the file a mix of
// two versions: then the temp file goes and the next pass writes, without the 30 s wait of a failed write.
static void writeChangedDallasLabels() {
  if (!LittleFSmounted) return;
  uint8_t chunk[DL_CHUNK];
  uint32_t gen = 0;
  size_t len = 0, off = 0;
  bool changed = false;
  File f = LittleFS.open(kDallasLabelsTmp, "w");
  while (f) {
    platformMutexLock(s_dlMutex);
    if (off == 0) { gen = s_dlGen; len = strlen(s_dlBuf); }
    else changed = s_dlGen != gen;
    const size_t n = len - off < sizeof(chunk) ? len - off : sizeof(chunk);
    if (!changed) memcpy(chunk, s_dlBuf + off, n);
    platformMutexUnlock(s_dlMutex);
    if (changed) break;
    f.write(chunk, n);
    off += n;
    if (off >= len) break;
  }
  if (f) f.close();
  // TASK-3817: the rename is under the lock. An upload reports itself under the same lock while its file is still open, so
  // it is either seen here, or the rename over the open file is refused, or it starts after the rename and wins.
  platformMutexLock(s_dlMutex);
  if (__atomic_load_n(&s_dlReloadReq, __ATOMIC_ACQUIRE)) changed = true;
  const bool ok = fsCommitTempFile(kDallasLabelsTmp, kDallasLabelsFile, changed ? 0 : len);   // 0: only remove the temp file
  platformMutexUnlock(s_dlMutex);
  if (changed) return;
  if (!ok) DebugTln(F("Dallas labels: write failed, the old file stays; retry in 30 s"));

  platformMutexLock(s_dlMutex);
  if (!ok) s_dlRetryMs = millis();
  else if (s_dlGen == gen) s_dlDirty = false;   // an edit after the last piece keeps the copy dirty for the next pass
  platformMutexUnlock(s_dlMutex);
}

// Loop task, doRestart(): write a pending edit now. The lock stays taken during the write: there is no next pass, and an
// edit that arrives meanwhile gets a 503 in place of a lost write.
void flushDallasLabels() {
  platformMutexLock(s_dlMutex);
  const bool ok = flushDallasLabelsLocked();
  platformMutexUnlock(s_dlMutex);
  if (!ok) DebugTln(F("Dallas labels: write failed, the old file stays"));
}

// Any task (FSexplorer runs on async_tcp): path was uploaded or deleted. Only the labels file asks for a reload.
void dallasLabelsFileChanged(const char* path) {
  if (path == nullptr) return;
  while (*path == '/') path++;
  if (strcmp(path, kDallasLabelsFile + 1) != 0) return;
  platformMutexLock(s_dlMutex);                                 // waits for a rename that is busy (TASK-3817)
  __atomic_store_n(&s_dlReloadGen, __atomic_load_n(&s_dlGen, __ATOMIC_ACQUIRE), __ATOMIC_RELAXED);
  __atomic_store_n(&s_dlReloadReq, true, __ATOMIC_RELEASE);
  platformMutexUnlock(s_dlMutex);
}

// Loop task: take the file over, unless a POST came after the request. The file is read into the copy itself, so the lock
// is held for that read: a REST call in that moment can get a 503 (only after an upload or delete of this file).
static void reloadDallasLabels() {
  int32_t skipped = -1;
  platformMutexLock(s_dlMutex);
  const uint32_t gen = __atomic_load_n(&s_dlReloadGen, __ATOMIC_RELAXED);
  __atomic_store_n(&s_dlReloadReq, false, __ATOMIC_RELEASE);   // under the lock: the default labels look at it (TASK-3817)
  if (s_dlGen == gen) {
    skipped = loadDallasLabelsLocked();
    s_dlRetryMs = 0;
  }
  platformMutexUnlock(s_dlMutex);
  logDallasLabelsSkipped(skipped);
}

// Loop task, from loopLittleFSStatus() (so never while flashing).
void loopDallasLabels() {
  if (__atomic_load_n(&s_dlReloadReq, __ATOMIC_ACQUIRE)) reloadDallasLabels();
  if (!__atomic_load_n(&s_dlDirty, __ATOMIC_ACQUIRE)) return;   // a hint only: at worst the same text is written once more
  if (s_dlRetryMs != 0 && (uint32_t)(millis() - s_dlRetryMs) < 30000UL) return;
  writeChangedDallasLabels();
}
// --- dallasLabels end

// Give every sensor (real or simulated) without a label a default one, in the RAM copy; the loop task writes it to flash
// through the temp file (TASK-3817: no flash access and no log line under the lock). Not when an uploaded file waits to be
// read or the file could not be loaded: the copy is then not what the user has on flash.
void ensureSensorDefaultLabels()
{
  const char* prefix = state.debug.bSensorSim ? "Sim Sensor" : "Sensor";
  uint16_t added = 0;                                        // one bit per sensor (MAXDALLASDEVICES is 16)
  platformMutexLock(s_dlMutex);
  if (!s_dlUnread && !__atomic_load_n(&s_dlReloadReq, __ATOMIC_ACQUIRE)) {
    for (int i = 0; i < DallasrealDeviceCount; i++) {
      char pair[52];
      size_t n = snprintf_P(pair, sizeof(pair), PSTR(",\"%s\""), getDallasAddress(DallasrealDevice[i].addr));
      if (strstr(s_dlBuf, pair + 1)) continue;               // this sensor has a label
      n += snprintf_P(pair + n, sizeof(pair) - n, PSTR(":\"%s %d\"}"), prefix, i + 1);
      const size_t skip = strchr(s_dlBuf, '"') ? 0 : 1;      // no comma before the first pair
      const size_t at = strlen(s_dlBuf) - 1;                 // the closing brace
      if (at + n - skip > DALLAS_LABELS_MAX) break;          // no room: the labels that are there stay
      strlcpy(s_dlBuf + at, pair + skip, sizeof(s_dlBuf) - at);
      added |= (uint16_t)(1u << i);
    }
    if (added) {
      s_dlGen++;                                             // a loop flush that is between two pieces stops (TASK-3742)
      s_dlDirty = true;
      s_dlRetryMs = 0;
    }
  }
  platformMutexUnlock(s_dlMutex);
  for (int i = 0; i < DallasrealDeviceCount; i++) {
    if (added & (1u << i)) DebugTf(PSTR("Created default label '%s %d' for sensor %s\r\n"), prefix, i + 1, getDallasAddress(DallasrealDevice[i].addr));
  }
}

void initSimulatedDallasSensors()
{
  DallasrealDeviceCount = SIM_SENSOR_COUNT;
  numberOfDevices = SIM_SENSOR_COUNT;
  simLastUpdateTime = 0;

  for (int i = 0; i < SIM_SENSOR_COUNT; i++)
  {
    memcpy(DallasrealDevice[i].addr, DallasSimDeviceAddresses[i], sizeof(DeviceAddress));
    DallasrealDevice[i].tempC = 30.0f + (i * 5.0f);
    DallasrealDevice[i].lasttime = 0;
  }

  if (state.debug.bSensors)
  {
    DebugTf(PSTR("Sensor simulation enabled: %d virtual sensors initialized\r\n"), SIM_SENSOR_COUNT);
  }
}

// Use default constructor (no pin) so no GPIO is touched before settings load.
// oneWire.begin(settingGPIOSENSORSpin) is called inside initSensors() after
// readSettings() has loaded the correct pin value. (ADR-020)
OneWire oneWire;

// Pass our oneWire reference to Dallas Temperature sensor 
DallasTemperature sensors(&oneWire);

// Initialise the oneWire bus on the GPIO pin 
void initSensors() {
  bSensorsDetected = false;  // Reset runtime detection state on each init call
  if (!settings.sensors.bEnabled && !state.debug.bSensorSim)
  {
    DallasrealDeviceCount = 0;
    numberOfDevices = 0;
    return;
  }

  if (state.debug.bSensorSim)
  {
    initSimulatedDallasSensors();
    ensureSensorDefaultLabels();
    bSensorsDetected = true;  // Simulation counts as successfully initialized
    return;
  }

  if (isBoardReservedPin(settings.sensors.iPin)) {   // TASK-1552: never put the 1-Wire bus on a board pin
    DebugTf(PSTR("Dallas sensors: GPIO%d is used by the board, choose another pin; sensors not started\r\n"), settings.sensors.iPin);
    return;
  }
  DEBUG_GATED(bSensors, DBGREC_SENSORS, DebugTfX, PSTR("init GPIO Temperature sensors on GPIO%d...\r\n"), settings.sensors.iPin);

  oneWire.begin(settings.sensors.iPin);

  // Start the DS18B20 sensor
  sensors.begin();
  sensors.setWaitForConversion(false);  // Use async mode to avoid blocking main loop for ~750ms

  // Grab a count of devices on the wire
  numberOfDevices = sensors.getDeviceCount();

  DallasrealDeviceCount = 0;   // To determine the total found real temp sensors

  if (numberOfDevices > MAXDALLASDEVICES) 
  {
    DebugTf(PSTR("***ERR More (%d) sensor devices found than allowed(%d) on the bus\r\n"), numberOfDevices, MAXDALLASDEVICES);
    numberOfDevices = MAXDALLASDEVICES ;  // limit to max number of devices
  }
  DEBUG_GATED(bSensors, DBGREC_SENSORS, DebugTfX, PSTR("Sensors: Found %d device(s)\r\n"), numberOfDevices);
   // Loop through each device, check if it is real temp sensor

  for (int i = 0; i < numberOfDevices; i++)
  {
    // Search the wire for address
    if (sensors.getAddress(DallasrealDevice[i].addr, i))
    {
    DEBUG_GATED(bSensors, DBGREC_SENSORS, DebugTfX, PSTR("Device address %u device(s)\r\n"), (unsigned int) DallasrealDevice[i].addr);
    DallasrealDevice[i].tempC = 0 ;
    DallasrealDevice[i].lasttime = 0 ;
    
    // Labels are now managed by Web UI via /dallas_labels.json file
    // No label storage in backend memory
    
    DallasrealDeviceCount++;
    }
    else
    {
      DebugTf(PSTR("***ERR Found ghost device %d but could not detect address. Check power and cabling\r\n"), i);
    }
  }

  if (numberOfDevices < 1 or DallasrealDeviceCount < 1)
  {
    DebugTf(PSTR("***ERR No Sensors Found on GPIO%d. Check wiring and reboot to search again.\r\n"), settings.sensors.iPin);
    return;  // bSensorsDetected stays false
  }

  // Create default labels for discovered sensors if they don't exist yet
  ensureSensorDefaultLabels();
  bSensorsDetected = true;  // Sensors successfully detected and initialized
}

// Send the sensor device address to MQ for Autoconfigure
// Sends the discovery config of the Dallas sensors from index `next` on. TASK-3705: a refused config stops the call with
// `next` at that sensor and returns false; the ID is marked done after the last one. The drip passes a
// sensor that stays refused (DRIP_MAX_TRIES), so "done" can leave that one out until the next full discovery.
bool configSensors(uint16_t &next)
{
if (settings.mqtt.bEnable) {
    DEBUG_GATED(bSensors, DBGREC_SENSORS, DebugTfX, PSTR("Sensor Device MQ configuration started \r\n"));

    for (int i = next; i < DallasrealDeviceCount ; i++)
    {
      const char * strDeviceAddress = getDallasAddress(DallasrealDevice[i].addr);
      DEBUG_GATED(bSensors, DBGREC_SENSORS, DebugTfX, PSTR("Sensor Device MQ configuration for device no[%d] addr[%s] \r\n"), i, strDeviceAddress);
      if (!sensorAutoConfigure(OTGWdallasdataid, false, strDeviceAddress)) return false;
      next = (uint16_t)(i + 1);
    }
    // after last sensor set the ConfigDone flag
    setMQTTConfigDone(OTGWdallasdataid);
  }
  return true;
} // configSensors()

// begin dallas-read record (sliced by tests/test_dallas_first_reading.py)
// TASK-1824: with setWaitForConversion(false), requestTemperatures() only starts a conversion and getTempC()
// reads the scratchpad, which holds the result of the PREVIOUS conversion. Until a first conversion has
// completed it holds the DS18B20 power-on value 85.0, and a sensor that browns out returns to it.
static bool dallasConversionRequested = false;   // a conversion was started on an earlier poll

#define DALLAS_POWER_ON_C       85.0f   // DS18B20 scratchpad value after power-on (0x0550)
#define DALLAS_POWER_ON_JUMP_C  10.0f   // an exact 85.0 this far from the previous value is a reset, not a reading

// true when tempC is a measurement to store and publish. havePrev: this sensor already has a valid value.
static bool dallasReadingValid(float tempC, bool havePrev, float prevC)
{
  if (tempC == DEVICE_DISCONNECTED_C) return false;
  if (tempC == DALLAS_POWER_ON_C && (!havePrev || fabsf(tempC - prevC) > DALLAS_POWER_ON_JUMP_C)) return false;
  return true;
}
// end dallas-read record

 void pollSensors()
 {
  time_t now = time(nullptr);
  if (!bSensorsDetected) return;  // Guard on runtime detection state, not persisted setting

  // TASK-1824: read only after a conversion was started on an earlier poll; the first poll after boot only starts one.
  const bool conversionDone = dallasConversionRequested;
  if (!state.debug.bSensorSim)
  {
    sensors.requestTemperatures(); // Non-blocking: setWaitForConversion(false) in initSensors()
    dallasConversionRequested = true;
  }
  bool simUpdateDue = true;
  if (state.debug.bSensorSim && simLastUpdateTime != 0 && (now - simLastUpdateTime) < (time_t)SIM_SENSOR_UPDATE_INTERVAL_SECONDS)
  {
    simUpdateDue = false;
  }

  // Queue sensor discovery if not yet published; drainOnePendingDiscovery() handles it.
  if (settings.mqtt.bEnable && !getMQTTConfigDone(OTGWdallasdataid)) {
    setMQTTConfigPending(OTGWdallasdataid);
  }
  // Loop through each real device, store temperature data and send to MQ 
  for (int i = 0; i < DallasrealDeviceCount; i++)
  {
    // Convert device address to string
    const char * strDeviceAddress = getDallasAddress(DallasrealDevice[i].addr);
    // Store the C temp in struc to allow it to be shown on Homepage through restAPI.ino
    if (state.debug.bSensorSim)
    {
      if (simUpdateDue)
      {
        float delta = (random(0, 21) - 10) / 20.0f; // -0.5 to +0.5
        float nextTemp = DallasrealDevice[i].tempC + delta;
        if (nextTemp < SIM_SENSOR_MIN) nextTemp = SIM_SENSOR_MIN;
        if (nextTemp > SIM_SENSOR_MAX) nextTemp = SIM_SENSOR_MAX;
        DallasrealDevice[i].tempC = nextTemp;
      }
    }
    else
    {
      if (!conversionDone) continue;   // TASK-1824: no completed conversion yet, the scratchpad still says 85.0
      float tempC = sensors.getTempC(DallasrealDevice[i].addr);
      if (!dallasReadingValid(tempC, DallasrealDevice[i].lasttime != 0, DallasrealDevice[i].tempC)) {
        // Disconnected or read error (Finding #29), or the 85.0 power-on value (TASK-1824): keep the previous value
        DEBUG_GATED(bSensors, DBGREC_SENSORS, DebugTfX, PSTR("Sensor [%s] no valid reading (%.1f), skipping\r\n"), strDeviceAddress, tempC);
        continue;
      }
      DallasrealDevice[i].tempC = tempC;
    }
    DallasrealDevice[i].lasttime = (uint32_t)now ;
#if HAS_REMOTE_TELEMETRY
    remoteTelemetryEvDallas((uint8_t)i, strDeviceAddress, DallasrealDevice[i].tempC);   // TASK-1473
#endif
    
    // Debug logging: always show simulated values in telnet for visibility
    if (state.debug.bSensorSim)
    {
      if (simUpdateDue)
      {
        DebugTf(PSTR("[SIM] Sensor device no[%d] addr[%s] TempC: %4.1f\r\n"), i, strDeviceAddress, DallasrealDevice[i].tempC);
      }
    }
    else if (state.debug.bSensors)
    {
      DebugTf(PSTR("Sensor device no[%d] addr[%s] TempC: %f\r\n"), i, strDeviceAddress, DallasrealDevice[i].tempC);
    }

    if (settings.mqtt.bEnable ) {
      //Build string for MQTT, use sendMQTTData for this
      // ref MQTTPubNamespace = settings.mqtt.sTopTopic + "/value/" + strDeviceAddress ;
      char _msg[15]{0};
      // strDeviceAddress is already a const char* from getDallasAddress()
      // Just format the temperature value
      snprintf_P(_msg, sizeof _msg, PSTR("%4.1f"), DallasrealDevice[i].tempC);

      // DebugTf(PSTR("Topic: %s -- Payload: %s\r\n"), strDeviceAddress, _msg);
      if (state.debug.bSensors) DebugFlush();
      sendMQTTData(strDeviceAddress, _msg);
    }

    // TASK-587: Auto-route sensor temperature to SAT area if address is mapped
    for (int areaIdx = 0; areaIdx < 4; areaIdx++) {
      if (settings.sat.sSensorArea[areaIdx][0] != '\0' &&
          strcasecmp(strDeviceAddress, settings.sat.sSensorArea[areaIdx]) == 0) {
        satSetAreaTemp(areaIdx, DallasrealDevice[i].tempC);
        if (state.debug.bSensors) {
          DebugTf(PSTR("Sensor [%s] auto-routed to SAT area %d: %4.1f\r\n"),
                  strDeviceAddress, areaIdx, DallasrealDevice[i].tempC);
        }
      }
    }
  }
  if (state.debug.bSensorSim)
  {
    simLastUpdateTime = now;
  }

  // DebugTln(F("end polling sensors"));
  DebugFlush();
}

// function to print a device address
char* getDallasAddress(DeviceAddress deviceAddress)
{
  static char dest[17]; // 8 bytes * 2 chars + 1 null
  static const char hexchars[] PROGMEM = "0123456789ABCDEF";
  
  if (settings.sensors.bLegacyFormat) {
    // Replicate the "buggy" behavior of previous versions (~v0.10.x)
    // which produced a compressed/corrupted ID (approx 9-10 chars)
    // This provides backward compatibility for Home Assistant automations.
    memset(dest, 0, sizeof(dest));
    
    for (uint8_t i = 0; i < 8; i++) {
        uint8_t val = deviceAddress[i];
        if (val < 16) {
           strlcat(dest, "0", sizeof(dest));
        }
        // Emulate: s-printf(dest+i, "%X", val);
        char hexBuffer[4];
        snprintf_P(hexBuffer, sizeof(hexBuffer), PSTR("%X"), val);
        size_t len = strlen(hexBuffer);
        
        // Write at offset i, overwriting existing chars
        for(size_t k=0; k<len; k++) {
            if (i+k < sizeof(dest)-1) {
                dest[i+k] = hexBuffer[k];
            }
        }
        // Ensure null termination at the end of what we just wrote
        if (i+len < sizeof(dest)) {
            dest[i+len] = '\0';
        }
    }
    return dest;
  }

  // Standard Correct Format (16 hex chars)
  for (uint8_t i = 0; i < 8; i++)
  {
    uint8_t b = deviceAddress[i];
    dest[i*2]   = pgm_read_byte(&hexchars[b >> 4]);
    dest[i*2+1] = pgm_read_byte(&hexchars[b & 0x0F]);
  }
  dest[16] = '\0';
  return dest;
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
