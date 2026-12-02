// Remote telemetry: the low-heap gate before a TLS connect (S6 of the flip review 2026-12-02).
// remoteTelemetryConnect() had the gate; remoteTelemetryRefresh() opened its own TLS connection without it, so a token refresh could start a handshake
// (tens of KB) on a nearly empty heap. Both now ask rtel::heapGateOk(). Pure, host-compilable, tested by tests/test_remote_telemetry_heap_gate.py.
#pragma once
#include <cstdint>

namespace rtel {
static const uint32_t HEAP_GATE_MIN_FREE = 12288;
static const uint32_t HEAP_GATE_MIN_BLOCK = 4096;
inline bool heapGateOk(uint32_t freeHeap, uint32_t maxBlock) { return freeHeap >= HEAP_GATE_MIN_FREE && maxBlock >= HEAP_GATE_MIN_BLOCK; }
}  // namespace rtel
