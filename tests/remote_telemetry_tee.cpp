// Host harness for the tee line buffer (flip review M5). Compiled by tests/test_remote_telemetry_tee.py, also with a broken copy of
// RemoteTelemetryTee.h (the first version: a full buffer is flushed at its last byte).
//
// It includes the REAL src/OTGW-firmware/RemoteTelemetryTee.h (rtel::TeeLine, the buffer RemoteTelemetryDevice.h feeds under its lock)
// and the REAL localRecording.h (diagScrubAll, the scrub that the device runs on every chunk). Lines go in byte by byte; the flush
// callback scrubs the chunk like remoteTelemetryTeeChunkLocked() and appends it to `recorded`.
// Output, one line per case:  <NAME> ok   or   <NAME> FAIL <what>
#include <cstdio>
#include <cstring>
#include <string>

#include "RemoteTelemetryTee.h"
#include "localRecording.h"

static const char *SSID = "HomeNet-5G";
static const char *WORDS[] = {SSID};

static std::string recorded;

struct Chunker {
  void operator()(char *chunk, size_t n) const {
    diagScrubAll(chunk, n, true, WORDS, 1);
    recorded.append(chunk, n);
  }
};

static std::string run(const std::string &in, bool endWithFlushAll) {
  recorded.clear();
  rtel::TeeLine<256> tee;
  Chunker f;
  for (char c : in) tee.put(c, f);
  if (endWithFlushAll) tee.flushAll(f);
  return recorded;
}

static std::string filler(size_t n) {          // n bytes of "x x x ..." ending in a space when n is even
  std::string s;
  while (s.size() < n) s += (s.size() % 2 == 0) ? 'x' : ' ';
  return s;
}

static bool hasAny(const std::string &s, const char *const *needles, size_t n) {
  for (size_t i = 0; i < n; i++)
    if (s.find(needles[i]) != std::string::npos) return true;
  return false;
}

static void report(const char *name, bool ok, const char *what) {
  if (ok) printf("%s ok\n", name);
  else printf("%s FAIL %s\n", name, what);
}

int main() {
  const char *ssidBits[] = {"HomeN", "et-5G", "HomeNet-5G"};
  const char *ipBits[] = {"192.1", "168.1", "1.77", "192.168.1.77"};

  // the SSID starts at byte 252 of the line, so the old full-buffer flush at byte 256 cut it in two halves that match nothing
  {
    std::string out = run(filler(252) + "HomeNet-5G tail\n", false);
    report("SPLIT_SSID", !hasAny(out, ssidBits, 3), "part of the SSID reached the record");
  }
  // the address starts at byte 248: the first version cut it after "192.168.", two halves that are no address any more
  {
    std::string out = run(filler(248) + "192.168.1.77 tail\n", false);
    report("SPLIT_IP", !hasAny(out, ipBits, 4), "part of the address reached the record");
  }
  // nothing is lost or doubled by the carry: a harmless line comes out byte for byte
  {
    std::string in = filler(700) + "end\n";
    report("BYTES_KEPT", run(in, false) == in, "bytes lost or doubled");
  }
  // a short line is flushed at its newline, nothing stays behind
  {
    std::string in = "short line\n";
    rtel::TeeLine<256> tee;
    recorded.clear();
    Chunker f;
    for (char c : in) tee.put(c, f);
    report("NEWLINE", recorded == in && tee.len == 0, "the newline did not flush the line");
  }
  // 600 bytes without a delimiter: flushed whole at the border, the buffer never stays full
  {
    std::string in(600, 'a');
    rtel::TeeLine<256> tee;
    recorded.clear();
    Chunker f;
    for (char c : in) tee.put(c, f);
    tee.flushAll(f);
    report("NO_DELIMITER", recorded == in && tee.len == 0, "a token without delimiter got stuck or lost");
  }
  // the last byte of a full buffer is a delimiter: all of it goes, nothing is carried
  {
    std::string in = filler(255) + " ";
    rtel::TeeLine<256> tee;
    recorded.clear();
    Chunker f;
    for (char c : in) tee.put(c, f);
    report("DELIMITER_LAST", recorded == in && tee.len == 0, "a delimiter at the border was not taken whole");
  }
  // an unfinished line is flushed by flushAll()
  {
    std::string in = "no newline yet";
    report("FLUSH_ALL", run(in, true) == in, "flushAll lost the open line");
  }
  // a write lost the lock in the middle of "ssid=HomeNet-5G": the first half is dropped with the rest of the line, the next line is whole again
  {
    rtel::TeeLine<256> tee;
    recorded.clear();
    Chunker f;
    for (char c : std::string("ssid=Hom")) tee.put(c, f);
    tee.loseLine();
    for (char c : std::string("Net-5G x\nnext line\n")) tee.put(c, f);
    const char *bits[] = {"Hom", "Net-5G"};
    report("LOST_LINE_NO_HALF", !hasAny(recorded, bits, 2), "half of the SSID reached the record after a lost write");
    report("LOST_LINE_NEXT_OK", recorded == "ssid=\nnext line\n", recorded.c_str());
  }
  // a loss with no whole token before it records nothing of that line; flushAll() (a new debug call) does NOT end the dropped line, only a newline does
  {
    rtel::TeeLine<256> tee;
    recorded.clear();
    Chunker f;
    for (char c : std::string("Hom")) tee.put(c, f);
    tee.loseLine();
    tee.flushAll(f);
    for (char c : std::string("Net-5G x\nok\n")) tee.put(c, f);
    const char *bits[] = {"Hom", "Net-5G"};
    report("LOST_LINE_STAYS_DROPPED", !hasAny(recorded, bits, 2) && recorded == "\nok\n" && !tee.dropping, recorded.c_str());
  }
  return 0;
}
