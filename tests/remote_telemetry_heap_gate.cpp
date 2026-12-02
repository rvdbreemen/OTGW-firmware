#include <cstdio>
#include "RemoteTelemetryHeapGate.h"
int main() {
  printf("GATE_LOW_HEAP %s\n", rtel::heapGateOk(12287, 8000) ? "FAIL" : "ok");
  printf("GATE_LOW_BLOCK %s\n", rtel::heapGateOk(40000, 4095) ? "FAIL" : "ok");
  printf("GATE_OK %s\n", rtel::heapGateOk(12288, 4096) ? "ok" : "FAIL");
  return 0;
}
