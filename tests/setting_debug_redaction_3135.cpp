// Host harness for tests/test_setting_debug_log_redaction_3135.py (TASK-3135, review M2): the REAL diagRedactSetting() of
// src/OTGW-firmware/localRecording.h, called with the setting values the two debug lines (settingStuff.ino, restAPI.ino) print.
// One line per case: "<field>|<value>|<shown>".
#include <cstdint>
#include <cstdio>
#include <cstring>
#include "localRecording.h"

int main() {
  struct C { const char *f, *v; } cases[] = {
    {"webhookurl", "http://homeassistant.local:8123/api/webhook/AbCdEf123456SecretToken"},
    {"webhookpayload", "{\"state\":\"%state%\"}"},
    {"hostname", "otgw-woonkamer"},
    {"mqttbroker", "mqtt.thuis.example"},
    {"ntpserver", "ntp.thuis.example"},
    {"mqtttopTopic", "huis-ketel"},
    {"staticip", "192.168.1.50"},
    {"mqttport", "1883"},
    {"satbleenable", "true"},
    {"sathomelat", "52.3731"},
    {"hostname", ""},
    {"mqttpasswd", "hunter2"},
  };
  for (const C &c : cases) {
    char out[24];
    diagRedactSetting(c.f, c.v, out, sizeof(out));
    printf("%s|%s|%s\n", c.f, c.v, out);
  }
  return 0;
}
