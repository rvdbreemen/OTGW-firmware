// Remote telemetry: one task at a time through a check-then-set (M8 of the flip review 2026-12-02).
//
// remoteTelemetryUpdateActive() is called from the loop task and from the telemetry task. It reads remoteTelemetryActive, takes the lock, changes the
// state and only then sets the flag, so two tasks that both saw "not active" both ran begin() (the second wipes the record the first started) and both
// wrote the boot and session markers; two tasks that both saw "active" wrote the pause marker twice. The claim makes the whole transition
// one-at-a-time: the task that does not get it returns and re-evaluates on its next call (the function is called every pass).
// Pure part, host-compilable, tested by tests/test_remote_telemetry_races.py. ADR-090 style: a RAII guard, released on every return.
#pragma once
#include <atomic>
#include <cstdint>

namespace rtel {

struct ClaimFlag {
  std::atomic<uint8_t> v{0};
};

class Claim {
 public:
  explicit Claim(ClaimFlag &f) : f_(f), got_(f.v.exchange(1, std::memory_order_acq_rel) == 0) {}
  ~Claim() {
    if (got_) f_.v.store(0, std::memory_order_release);
  }
  Claim(const Claim &) = delete;
  Claim &operator=(const Claim &) = delete;
  bool got() const { return got_; }

 private:
  ClaimFlag &f_;
  bool got_;
};

// S9: a request from the REST task to the loop task as ONE atomic word (source and on/off together). The first version kept the source and the
// value in two volatile variables: a second request between the two reads could pair the source of one request with the value of the other.
struct OptInMailbox {
  std::atomic<int16_t> v{-1};
  void post(uint8_t src, bool on) { v.store((int16_t)((src << 1) | (on ? 1 : 0)), std::memory_order_release); }
  bool take(uint8_t &src, bool &on) {
    const int16_t x = v.exchange(-1, std::memory_order_acq_rel);
    if (x < 0) return false;
    src = (uint8_t)(x >> 1);
    on = (x & 1) != 0;
    return true;
  }
};

}  // namespace rtel
