// Host harness for TASK-3423 P2. Compiled by tests/test_diag_topic_location_segments.py against the REAL localRecording.h (or a copy
// of an older one: the test puts the header under test first on the include path). It feeds MQTT topics and a payload with
// four decimals through diagRedactTopicValue(), the call remoteTelemetryPrepareMqtt() makes for EV_MQTT_IN and EV_MQTT_PUB, and checks
// whether the payload came out at 0.1 degree. Output, one line per case: <NAME> ok | <NAME> FAIL <payload after the call>
#include <cstdio>
#include <cstring>
#include <string>

#include "localRecording.h"

static std::string redact(const char *topic, const char *value) {
  char v[32];
  snprintf(v, sizeof v, "%s", value);
  diagRedactTopicValue(topic, v, strlen(v));
  return v;
}
static void rounded(const char *name, const char *topic) {
  const std::string r = redact(topic, "10.1234");
  if (r == "10.1000") printf("%s ok\n", name);
  else printf("%s FAIL %s\n", name, r.c_str());
}
static void untouched(const char *name, const char *topic) {
  const std::string r = redact(topic, "21.5678");
  if (r == "21.5678") printf("%s ok\n", name);
  else printf("%s FAIL %s\n", name, r.c_str());
}

int main() {
  rounded("LAST_SEGMENT_LAT", "otgw-a1b2/set/otgw-a1b2/sat/weather_lat");
  rounded("LAST_SEGMENT_LON", "otgw-a1b2/set/otgw-a1b2/sat/weather_lon");
  rounded("PUBLISH_TOPIC", "otgw-a1b2/value/otgw-a1b2/sat/weather_lat");
  rounded("EXTRA_SEGMENT_SET", "otgw-a1b2/set/otgw-a1b2/sat/weather_lat/set");
  rounded("EXTRA_SEGMENT_STATE", "otgw-a1b2/set/otgw-a1b2/sat/weather_lon/state");
  rounded("TRAILING_SLASH", "otgw-a1b2/set/otgw-a1b2/sat/weather_lat/");
  rounded("EMPTY_LEVEL_BEFORE", "otgw-a1b2/set/otgw-a1b2/sat//weather_lat");
  rounded("MIXED_CASE_WITH_EXTRA", "otgw-a1b2/set/otgw-a1b2/sat/WEATHER_LAT/x");
  rounded("MIXED_CASE_LON", "otgw-a1b2/set/otgw-a1b2/sat/Weather_Lon");
  rounded("LAST_SEGMENT_SUFFIX_LAT", "home/garden/lat");
  rounded("LAST_SEGMENT_SUFFIX_LON", "home/garden/lon");

  untouched("NODE_ENDING_IN_LAT_UNTOUCHED", "otgw-a1b2/set/salon-lat/sat/target_temp");
  untouched("ROOM_ENDING_IN_LON_UNTOUCHED", "otgw-a1b2/value/melon/sat/room_temp");
  untouched("PLAIN_TOPIC_UNTOUCHED", "otgw-a1b2/set/otgw-a1b2/sat/target_temp");
  untouched("PREFIX_ONLY_NOT_A_MATCH", "otgw-a1b2/set/otgw-a1b2/sat/weather_lat_offset_x");
  untouched("NULL_TOPIC_UNTOUCHED", nullptr);
  return 0;
}
