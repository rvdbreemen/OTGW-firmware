// TASK-3534.1 / ADR-355: host test of the OpenTherm library TX path through the RMT peripheral.
// The REAL src/libraries/OpenTherm/src/OpenTherm.cpp is compiled unchanged; Arduino, gptimer, RMT and the GPIO matrix are stubbed.
// WHAT THIS PROVES: library logic (state machine, stall limit, symbol list, who owns the pad at which moment, fallback).
// WHAT IT DOES NOT PROVE: edge timing, pad behaviour, polarity, glitches. The stub encodes the READING of the IDF in the spike note
// (pad source = GPIO matrix, digitalWrite writes the GPIO output register); the hardware is checked on the bench / with an analyser.
// Build twice: with -DOPENTHERM_TX_RMT (RMT stubs on the include path) and without (no RMT header may be needed).
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <vector>
#include "OpenTherm.h"
#include "soc/gpio_struct.h"

// ---------------- stub state ----------------
static unsigned long g_us = 1000000UL;
static int g_gpio_out[64];
static uint32_t g_pad_src[64];
#define PAD_GPIO 256
#define PAD_RMT 100

unsigned long micros() { return g_us; }
unsigned long millis() { return g_us / 1000UL; }
void delay(unsigned long ms) { g_us += ms * 1000UL; }
void delayMicroseconds(unsigned int us) { g_us += us; }
void yield() {}
void pinMode(int, int) {}
void digitalWrite(int pin, int level) { g_gpio_out[pin] = level ? 1 : 0; }
int digitalRead(int pin) { return g_gpio_out[pin]; }
void attachInterrupt(int, void (*)(void), int) {}
void attachInterruptArg(int, void (*)(void *), void *, int) {}
void detachInterrupt(int) {}
void noInterrupts() {}
void interrupts() {}

// gptimer
struct TimerState { bool created, started; gptimer_alarm_cb_t cb; void *arg; int starts; } TM;
esp_err_t gptimer_new_timer(const gptimer_config_t *, gptimer_handle_t *h) { TM.created = true; *h = (gptimer_handle_t)&TM; return ESP_OK; }
esp_err_t gptimer_del_timer(gptimer_handle_t) { TM.created = false; return ESP_OK; }
esp_err_t gptimer_register_event_callbacks(gptimer_handle_t, const gptimer_event_callbacks_t *c, void *a) { TM.cb = c->on_alarm; TM.arg = a; return ESP_OK; }
esp_err_t gptimer_enable(gptimer_handle_t) { return ESP_OK; }
esp_err_t gptimer_disable(gptimer_handle_t) { return ESP_OK; }
esp_err_t gptimer_set_alarm_action(gptimer_handle_t, const gptimer_alarm_config_t *) { return ESP_OK; }
esp_err_t gptimer_start(gptimer_handle_t) { TM.started = true; TM.starts++; return ESP_OK; }
esp_err_t gptimer_stop(gptimer_handle_t) { TM.started = false; return ESP_OK; }
static void timerTick() { if (TM.started && TM.cb) { gptimer_alarm_event_data_t e = {}; TM.cb((gptimer_handle_t)&TM, &e, TM.arg); } }

gpio_dev_t GPIO;
#ifdef OPENTHERM_TX_RMT
struct RmtState {
    bool created, enabled, inflight, fail, txFail, disableFail; int disables, transmits, enables, encDel, encNew; int pin, rmtOut, eot, initLevel, lastConnectLevel; unsigned transmitTakesUs; bool doneDuringTransmit; uint32_t padSrcAtTransmit;
    rmt_symbol_word_t syms[64]; size_t n; rmt_tx_done_callback_t cb; void *cbArg;
} R;
void esp_rom_gpio_connect_out_signal(uint32_t pin, uint32_t sig, bool, bool) { if (sig == PAD_RMT) R.lastConnectLevel = R.rmtOut; g_pad_src[pin] = sig; GPIO.func_out_sel_cfg[pin].func_sel = sig; }
esp_err_t rmt_new_tx_channel(const rmt_tx_channel_config_t *c, rmt_channel_handle_t *h) {
    if (R.fail) return ESP_FAIL;
    R.created = true; R.pin = c->gpio_num; R.initLevel = c->flags.init_level; R.rmtOut = c->flags.init_level;
    esp_rom_gpio_connect_out_signal(R.pin, PAD_RMT, false, false);   // the driver connects the pad to the RMT signal for good
    *h = (rmt_channel_handle_t)&R; return ESP_OK;
}
esp_err_t rmt_new_copy_encoder(const rmt_copy_encoder_config_t *, rmt_encoder_handle_t *e) { R.encNew++; *e = (rmt_encoder_handle_t)&R.n; return ESP_OK; }
esp_err_t rmt_del_encoder(rmt_encoder_handle_t) { R.encDel++; return ESP_OK; }
esp_err_t rmt_tx_register_event_callbacks(rmt_channel_handle_t, const rmt_tx_event_callbacks_t *c, void *a) { R.cb = c->on_trans_done; R.cbArg = a; return ESP_OK; }
esp_err_t rmt_enable(rmt_channel_handle_t) { R.enabled = true; R.enables++; return ESP_OK; }
esp_err_t rmt_disable(rmt_channel_handle_t) { if (R.disableFail) return ESP_FAIL; R.enabled = false; R.inflight = false; R.disables++; return ESP_OK; }
esp_err_t rmt_del_channel(rmt_channel_handle_t) { R.created = false; return ESP_OK; }
esp_err_t rmt_transmit(rmt_channel_handle_t, rmt_encoder_handle_t, const void *p, size_t bytes, const rmt_transmit_config_t *c) {
    if (R.txFail || !R.enabled || R.inflight) return ESP_FAIL;
    R.n = bytes / sizeof(rmt_symbol_word_t); memcpy(R.syms, p, bytes);
    R.padSrcAtTransmit = g_pad_src[R.pin];
    R.eot = c->flags.eot_level; R.inflight = true; R.rmtOut = R.syms[0].level0; R.transmits++;
    g_us += R.transmitTakesUs;                       // the calling task was held up before rmt_transmit() returned
    if (R.doneDuringTransmit && R.cb) {              // held up for longer than the whole frame: the done event came first
        R.inflight = false; R.rmtOut = R.eot; rmt_tx_done_event_data_t e = {R.n}; R.cb((rmt_channel_handle_t)&R, &e, R.cbArg);
    }
    return ESP_OK;
}
static void rmtDone(bool force = false) {      // the peripheral finished the frame (force: a done event that arrives late)
    if (!R.cb || (!R.inflight && !force)) return;
    R.inflight = false; R.rmtOut = R.eot; rmt_tx_done_event_data_t e = {R.n}; R.cb((rmt_channel_handle_t)&R, &e, R.cbArg);
}
#endif

static int padLevel(int pin) {
    if (g_pad_src[pin] == PAD_GPIO) return g_gpio_out[pin];
#ifdef OPENTHERM_TX_RMT
    return R.rmtOut;
#else
    return -1;
#endif
}
static bool padOnGpio(int pin) { return g_pad_src[pin] == PAD_GPIO; }

// ---------------- test object ----------------
class T : public OpenTherm {
public:
    T(int in, int out, bool slave = false) : OpenTherm(in, out, slave) {}
    using OpenTherm::txStatus; using OpenTherm::txIdleLevel; using OpenTherm::requestTimestamp; using OpenTherm::txIdleChangeRequest;
    using OpenTherm::setIdleState; using OpenTherm::setActiveState; using OpenTherm::smartPowerEnabled;
    bool rmtOn() {
#ifdef OPENTHERM_TX_RMT
        return txRmt != nullptr ? true : beginRmtTx();
#else
        return false;
#endif
    }
    bool rmtActive() {
#ifdef OPENTHERM_TX_RMT
        return txRmt != nullptr;
#else
        return false;
#endif
    }
};

static const int OUTP = 5, INP = 4;
static int g_fail = 0, g_pass = 0;
#define CHECK(name, cond) do { if (cond) { g_pass++; printf("  ok    %s\n", name); } else { g_fail++; printf("  FAIL  %s  (%s:%d)\n", name, __FILE__, __LINE__); } } while (0)

static T *fresh(bool rmtFail = false, bool slave = false) {
    memset(g_gpio_out, 0, sizeof g_gpio_out);
    for (auto &s : g_pad_src) s = PAD_GPIO;
    memset(&TM, 0, sizeof TM);
    g_us = 1000000UL;
#ifdef OPENTHERM_TX_RMT
    memset(&R, 0, sizeof R); memset(&GPIO, 0, sizeof GPIO);
    for (int i = 0; i < 64; i++) GPIO.func_out_sel_cfg[i].func_sel = PAD_GPIO;
    R.fail = rmtFail;
#else
    (void)rmtFail;
#endif
    T *t = new (calloc(1, sizeof(T))) T(INP, OUTP, slave);   // zeroed like a static object in the firmware
    t->begin();
    return t;
}
static const unsigned long REQ = 0x00123456UL;   // arbitrary request word

#ifdef OPENTHERM_TX_RMT
static void stepProcess(T *t, unsigned ms) { for (unsigned i = 0; i < ms; i++) { g_us += 1000; t->process(); } }

static void h1_stall() {
    printf("H1 stall watchdog\n");
    T *t = fresh(); t->rmtOn();
    CHECK("H1 rmt channel active", t->rmtActive());
    CHECK("H1 request accepted", t->sendRequestAsync(REQ));
    CHECK("H1 state TX_DATA at start", t->txStatus == OpenThermTxStatus::TX_DATA);
    stepProcess(t, 34);   // a healthy frame takes 34 ms, no done callback yet
    CHECK("H1 healthy 34 ms frame is not aborted", t->txStatus == OpenThermTxStatus::TX_DATA && t->getLastResponseStatus() != OpenThermResponseStatus::TIMEOUT);
    rmtDone();
    CHECK("H1 done moves to WAIT_RESPONSE", t->txStatus == OpenThermTxStatus::WAIT_RESPONSE);
    T *u = fresh(); u->rmtOn(); u->sendRequestAsync(REQ);
    stepProcess(u, 100);  // the done event never comes
    CHECK("H1 lost done is caught (TIMEOUT, state IDLE)", u->txStatus == OpenThermTxStatus::IDLE && u->getLastResponseStatus() == OpenThermResponseStatus::TIMEOUT);
}

static void h2_idle_writes() {
    printf("H2 idle level writes after a frame\n");
    T *t = fresh(); t->rmtOn(); t->sendRequestAsync(REQ); stepProcess(t, 34); rmtDone();
    const int idle = !t->txIdleLevel, active = t->txIdleLevel ? 1 : 0;
    t->setActiveState();
    CHECK("H2 setActiveState reaches the pad", padLevel(OUTP) == active);
    t->setIdleState();
    CHECK("H2 setIdleState reaches the pad", padLevel(OUTP) == idle);
    // low power signal: idle, 30 ms active, 20 ms idle, 30 ms, back to IDLE
    T *lp = fresh(); lp->rmtOn(); lp->sendRequestAsync(REQ); stepProcess(lp, 34); rmtDone();
    stepProcess(lp, 1100);                        // response timeout (1 s default)
    bool ok = lp->requestLowPower();
    CHECK("H2 low power accepted", ok);
    std::vector<int> seq; int last = -2;
    for (int ms = 0; ms < 120; ms++) { g_us += 1000; lp->process(); int l = padLevel(OUTP); if (l != last) { seq.push_back(l); last = l; } }
    const int li = !lp->txIdleLevel, la = lp->txIdleLevel ? 1 : 0;
    CHECK("H2 low power signal reaches the pad (idle, active, idle)", seq.size() == 3 && seq[0] == li && seq[1] == la && seq[2] == li);
    // Smart Power idle switch between frames
    T *sp = fresh(); sp->rmtOn(); sp->sendRequestAsync(REQ); stepProcess(sp, 34); rmtDone();
    const bool before = sp->txIdleLevel;
    sp->txIdleChangeRequest = true; sp->requestTimestamp = g_us - 5000;
    g_us += 1000; sp->process();
    CHECK("H2 Smart Power switch flips the idle level", sp->txIdleLevel != before);
    CHECK("H2 Smart Power switch reaches the pad", padLevel(OUTP) == (sp->txIdleLevel ? 0 : 1));
}

static void h3_symbols() {
    printf("H3 symbol list\n");
    for (int pol = 0; pol < 2; pol++) {
        T *t = fresh(); t->rmtOn(); t->txIdleLevel = pol; t->sendRequestAsync(REQ);
        const int act = pol ? 1 : 0, idl = 1 - act;
        bool ok = (R.n == 35 && R.syms[0].duration0 == 100 && R.syms[0].duration1 == 100 && R.syms[0].level0 == (unsigned)idl && R.syms[0].level1 == (unsigned)idl);   // lead-in
        for (size_t j = 0; ok && j < 34; j++) {
            const size_t k = j;
            int b = (k == 0 || k == 33) ? 1 : (int)((REQ >> (32 - k)) & 1);
            ok = R.syms[k + 1].duration0 == 500 && R.syms[k + 1].duration1 == 500 && R.syms[k + 1].level0 == (unsigned)(b ? act : idl) && R.syms[k + 1].level1 == (unsigned)(b ? idl : act);
        }
        char nm[64]; snprintf(nm, sizeof nm, "H3 lead-in + 34 Manchester symbols, txIdleLevel=%d", pol);
        CHECK(nm, ok);
        snprintf(nm, sizeof nm, "H3 eot level is the idle level, txIdleLevel=%d", pol);
        CHECK(nm, R.eot == idl);
    }
}

static void h4_timestamps() {
    printf("H4 timestamps and timeouts\n");
    T *t = fresh(); t->rmtOn();
    unsigned long start = g_us; t->sendRequestAsync(REQ);
    CHECK("H4 requestTimestamp = frame start", t->requestTimestamp == start);
    g_us += 34000; unsigned long end = g_us; rmtDone();
    CHECK("H4 requestTimestamp = frame end after done", t->requestTimestamp == end);
    stepProcess(t, 1100);
    CHECK("H4 response timeout still fires", t->getLastResponseStatus() == OpenThermResponseStatus::TIMEOUT);
}

static void h6_abort() {
    printf("H6 abort path and idempotent hand-back\n");
    T *t = fresh(); t->rmtOn(); t->sendRequestAsync(REQ);
    stepProcess(t, 100);    // lost done: stall recovery
    CHECK("H6 stall recovery leaves the pad on the GPIO source", padOnGpio(OUTP));
    CHECK("H6 stall recovery leaves the pad at the idle level", padLevel(OUTP) == (t->txIdleLevel ? 0 : 1));
    CHECK("H6 the aborted frame was stopped in the peripheral", R.disables >= 1 && R.enabled);
    rmtDone(true);          // a late done event for the aborted frame
    CHECK("H6 a late done leaves state IDLE", t->txStatus == OpenThermTxStatus::IDLE);
    CHECK("H6 a late done leaves the pad on GPIO at idle", padOnGpio(OUTP) && padLevel(OUTP) == (t->txIdleLevel ? 0 : 1));
    T *u = fresh(); u->rmtOn(); u->sendRequestAsync(REQ); stepProcess(u, 34); rmtDone(); rmtDone(true);
    CHECK("H6 double done: pad on GPIO at idle", padOnGpio(OUTP) && padLevel(OUTP) == (u->txIdleLevel ? 0 : 1));
    CHECK("H6 double done: state WAIT_RESPONSE", u->txStatus == OpenThermTxStatus::WAIT_RESPONSE);
    u->txStatus = OpenThermTxStatus::IDLE; stepProcess(u, 1100);
    CHECK("H6 a second frame after an abort still goes out through RMT", u->sendRequestAsync(REQ) && R.transmits == 2);
}

static void h8_end_restart() {
    printf("H8 end() and restart\n");
    T *t = fresh(); t->rmtOn(); t->sendRequestAsync(REQ); stepProcess(t, 34); rmtDone();
    t->end();
    CHECK("H8 end() releases the RMT channel", !t->rmtActive() && !R.created);
    CHECK("H8 end() leaves the pad on GPIO at LOW", padOnGpio(OUTP) && padLevel(OUTP) == 0);
    t->begin();
    CHECK("H8 channel can be created again after end() and begin()", t->rmtOn() && t->rmtActive());
    CHECK("H8 pad on GPIO between frames after the restart", padOnGpio(OUTP));
}

// ---- findings of the Opus refute review (2026-12-18) ----
static void h9_slave_reply() {
    printf("H9 slave reply on the RMT path (review B1)\n");
    T *s = fresh(false, true); s->rmtOn();
    CHECK("H9 slave reply accepted", s->sendResponse(REQ));
    g_us += 200; s->process();
    CHECK("H9 reply not aborted 200 us into the frame", s->txStatus == OpenThermTxStatus::TX_DATA && R.disables == 0 && s->rmtTxStallAborts() == 0);
    stepProcess(s, 34); rmtDone();
    CHECK("H9 reply ends in IDLE after the done event", s->txStatus == OpenThermTxStatus::IDLE && s->rmtTxFramesDone() == 1);
}

static void h10_idle_switch_mid_frame() {
    printf("H10 Smart Power idle switch never inside a frame (review M1)\n");
    T *t = fresh(); t->rmtOn(); t->sendRequestAsync(REQ);
    const bool before = t->txIdleLevel;
    stepProcess(t, 5); t->txIdleChangeRequest = true; stepProcess(t, 5);
    CHECK("H10 no idle switch while the frame plays", t->txIdleLevel == before && t->txIdleChangeRequest);
    stepProcess(t, 24); rmtDone();
    CHECK("H10 pad back on GPIO at the old idle level after the frame", padOnGpio(OUTP) && padLevel(OUTP) == (before ? 0 : 1));
    stepProcess(t, 3);
    CHECK("H10 the switch happens after the frame", t->txIdleLevel != before);
    CHECK("H10 and reaches the pad", padOnGpio(OUTP) && padLevel(OUTP) == (t->txIdleLevel ? 0 : 1));
}

static void h11_lead_in_connect() {
    printf("H11 pad switch order: before the frame when the channel shows the idle level, after it otherwise\n");
    for (int pol = 0; pol < 2; pol++) {
        T *t = fresh(); t->txIdleLevel = pol; t->setIdleState(); t->rmtOn();
        const int idle = pol ? 0 : 1;
        R.transmitTakesUs = 5000;                  // a long hold-up inside rmt_transmit() must not matter on this path
        t->sendRequestAsync(REQ);
        char nm[96]; snprintf(nm, sizeof nm, "H11 first frame: pad on RMT before the frame starts, txIdleLevel=%d", pol);
        CHECK(nm, R.padSrcAtTransmit == PAD_RMT);
        snprintf(nm, sizeof nm, "H11 first frame: level at the pad switch is idle, txIdleLevel=%d", pol);
        CHECK(nm, R.lastConnectLevel == idle);
        snprintf(nm, sizeof nm, "H11 first frame: no late pad switch counted, txIdleLevel=%d", pol);
        CHECK(nm, t->rmtTxLatePadSwitches() == 0);
        rmtDone(); R.transmitTakesUs = 0;
        // Smart Power flipped the idle level between frames: the idle channel still shows the old level
        t->txIdleLevel = !pol; t->setIdleState(); t->txStatus = OpenThermTxStatus::IDLE;
        const int idle2 = (!pol) ? 0 : 1;
        t->sendRequestAsync(REQ);
        snprintf(nm, sizeof nm, "H11 after an idle switch: pad still on GPIO when the frame starts, txIdleLevel=%d", !pol);
        CHECK(nm, R.padSrcAtTransmit == PAD_GPIO);
        snprintf(nm, sizeof nm, "H11 after an idle switch: level at the pad switch is the new idle, txIdleLevel=%d", !pol);
        CHECK(nm, R.lastConnectLevel == idle2 && !padOnGpio(OUTP));
        rmtDone(); t->txStatus = OpenThermTxStatus::IDLE;
        t->sendRequestAsync(REQ);
        snprintf(nm, sizeof nm, "H11 the frame after that is pad-first again, txIdleLevel=%d", !pol);
        CHECK(nm, R.padSrcAtTransmit == PAD_RMT && R.lastConnectLevel == idle2);
    }
}

static void h15_late_pad_switch() {
    printf("H15 a pad switch that comes after the lead-in is counted; a frame that is over is not left on RMT\n");
    for (unsigned held : {100u, 300u}) {
        T *t = fresh(); t->rmtOn(); t->sendRequestAsync(REQ); rmtDone();
        t->txIdleLevel = !t->txIdleLevel; t->setIdleState(); t->txStatus = OpenThermTxStatus::IDLE;
        R.transmitTakesUs = held; t->sendRequestAsync(REQ);
        char nm[96]; snprintf(nm, sizeof nm, "H15 held up %u us after transmit: late switches = %u", held, held > 200 ? 1u : 0u);
        CHECK(nm, t->rmtTxLatePadSwitches() == (held > 200 ? 1u : 0u));
    }
    T *t = fresh(); t->rmtOn(); t->sendRequestAsync(REQ); rmtDone();
    t->txIdleLevel = !t->txIdleLevel; t->setIdleState(); t->txStatus = OpenThermTxStatus::IDLE;
    R.transmitTakesUs = 40000; R.doneDuringTransmit = true; t->sendRequestAsync(REQ);
    CHECK("H15 frame over before the switch: counted as late", t->rmtTxLatePadSwitches() == 1);
    CHECK("H15 frame over before the switch: pad back on GPIO at idle", padOnGpio(OUTP) && padLevel(OUTP) == (t->txIdleLevel ? 0 : 1));
    CHECK("H15 frame over before the switch: state WAIT_RESPONSE", t->txStatus == OpenThermTxStatus::WAIT_RESPONSE);
}

static void h16_channel_given_up() {
    printf("H16 a channel that cannot be stopped three times in a row is given up; the timer path takes over\n");
    T *t = fresh(); t->rmtOn(); t->sendRequestAsync(REQ);
    R.disableFail = true; stepProcess(t, 120);
    CHECK("H16 two failed recoveries: still waiting on the channel", t->rmtActive() && t->txStatus == OpenThermTxStatus::TX_DATA && t->rmtTxRecoverFailures() == 2);
    stepProcess(t, 60);
    CHECK("H16 third failure: channel given up", !t->rmtActive() && t->rmtTxRecoverFailures() == 3);
    CHECK("H16 state IDLE with TIMEOUT, pad on GPIO at idle", t->txStatus == OpenThermTxStatus::IDLE && t->getLastResponseStatus() == OpenThermResponseStatus::TIMEOUT && padOnGpio(OUTP) && padLevel(OUTP) == (t->txIdleLevel ? 0 : 1));
    stepProcess(t, 200);
    const int before = R.transmits;
    CHECK("H16 next request goes out on the GPTimer path", t->sendRequestAsync(REQ) && TM.started && R.transmits == before);
}

static void h12_transmit_fail() {
    printf("H12 failed rmt_transmit is reported (review m3)\n");
    T *t = fresh(); t->rmtOn(); R.txFail = true;
    CHECK("H12 request refused", !t->sendRequestAsync(REQ));
    CHECK("H12 state IDLE, pad on GPIO at idle", t->txStatus == OpenThermTxStatus::IDLE && padOnGpio(OUTP) && padLevel(OUTP) == (t->txIdleLevel ? 0 : 1));
    CHECK("H12 failure counted", t->rmtTxTransmitFailures() == 1);
    T *s = fresh(false, true); s->rmtOn(); R.txFail = true;
    CHECK("H12 slave reply refused", !s->sendResponse(REQ));
}

static void h13_disable_fail() {
    printf("H13 no double completion when rmt_disable fails (review m4)\n");
    T *t = fresh(); t->rmtOn(); t->sendRequestAsync(REQ);
    R.disableFail = true; stepProcess(t, 100);
    CHECK("H13 frame left to the done event", t->txStatus == OpenThermTxStatus::TX_DATA && t->rmtTxStallAborts() == 0);
    R.disableFail = false; rmtDone();
    CHECK("H13 done then completes the frame once", t->txStatus == OpenThermTxStatus::WAIT_RESPONSE && t->getLastResponseStatus() != OpenThermResponseStatus::TIMEOUT);
}

static void h14_encoder_lifetime() {
    printf("H14 encoder is deleted with the channel (review m2)\n");
    T *t = fresh(); t->rmtOn(); t->end();
    CHECK("H14 end() deletes the encoder", R.encNew == 1 && R.encDel == 1);
}
#endif

static void h5_fallback() {
    printf("H5 GPTimer path (allocation failure or flag off)\n");
    T *t = fresh(true);
    CHECK("H5 RMT channel not available", !t->rmtOn());
    CHECK("H5 request accepted", t->sendRequestAsync(REQ));
    CHECK("H5 GPTimer started", TM.started);
    int ticks = 0; while (TM.started && ticks < 200) { timerTick(); ticks++; }
    CHECK("H5 68 half-bit ticks plus the end tick", ticks == 69);
    CHECK("H5 state WAIT_RESPONSE after the frame", t->txStatus == OpenThermTxStatus::WAIT_RESPONSE);
    CHECK("H5 pad stayed on the GPIO source", padOnGpio(OUTP));
#ifdef OPENTHERM_TX_RMT
    CHECK("H5 no RMT transmit happened", R.transmits == 0);
#endif
}

int main() {
#ifdef OPENTHERM_TX_RMT
    printf("== OpenTherm RMT TX host test (flag ON)\n");
    h1_stall(); h2_idle_writes(); h3_symbols(); h4_timestamps(); h6_abort(); h8_end_restart(); h9_slave_reply(); h10_idle_switch_mid_frame(); h11_lead_in_connect(); h15_late_pad_switch(); h16_channel_given_up(); h12_transmit_fail(); h13_disable_fail(); h14_encoder_lifetime();
#else
    printf("== OpenTherm host test (flag OFF: no RMT header on the include path)\n");
#endif
    h5_fallback();
    printf("== %d passed, %d failed\n", g_pass, g_fail);
    return g_fail ? 1 : 0;
}
