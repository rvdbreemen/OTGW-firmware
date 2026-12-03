// Host harness: what the REAL scrub (src/OTGW-firmware/localRecording.h, diagScrubAll) does to the debug lines that an OT-Direct
// bridge command (port 25238) prints. Compiled by tests/test_remote_telemetry_bridge_text_not_recorded.py.
// Output, one line per case:  <input> => <scrubbed>
#include <cstdio>
#include <cstring>
#include <string>

#include "localRecording.h"

static const char *WORDS[] = {"HomeNet-5G"};   // a known word, to show the scrub does its job on those

static void show(const char *line) {
  char buf[256];
  strncpy(buf, line, sizeof(buf) - 1);
  buf[sizeof(buf) - 1] = '\0';
  diagScrubAll(buf, strlen(buf), true, WORDS, 1);
  printf("%s => %s\n", line, buf);
}

int main() {
  show("OTDirect bridge: Sending [PR=A] (4)");
  show("> PR=A");
  show("OTD: cmd \"PR=A\" (len=4)");
  show("OTDirect bridge: Sending [CS=45.5] (7)");
  show("OTD: cmd \"SW=61.0\" (len=7)");
  show("OTD: cmd \"CS=45.5\" (len=7)");
  show("control: ssid HomeNet-5G and 192.168.1.20");   // the scrub itself works on what it knows
  return 0;
}
