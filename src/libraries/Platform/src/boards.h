/*
***************************************************************************
**  Program  : boards.h
**  Version  : v2.0.0-alpha.137
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**
**  Board-specific pin maps.  Each supported hardware variant defines its
**  own GPIO assignments here.  Application code uses the PIN_* constants
**  and never references Dx aliases or raw GPIO numbers directly.
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.
***************************************************************************
*/

#ifndef BOARDS_H
#define BOARDS_H

// ---- Board capabilities (ADR-357) -------------------------------------------
// What a board has, per board profile (combo) or per fixed board (BOARD_FIXED_CAPS).
#define BOARD_CAP_STEPUP        0x01   // 24 V step-up on PIN_STEPUP_ENABLE
#define BOARD_CAP_BYPASS_RELAY  0x02   // relay on PIN_BYPASS_RELAY
#define BOARD_CAP_W5500         0x04   // W5500 Ethernet on the SPI pins
#define BOARD_CAP_OUTPUT_PIN    0x08   // a hole for the user GPIO output (TASK-3120)
#define BOARD_CAP_PIC           0x10   // PIC gateway on the board
#define BOARD_CAP_OT_TX_RMT     0x20   // OT TX frames may be played by the RMT peripheral (ADR-355; OTGW32 only, compiled in with OPENTHERM_TX_RMT)
#define BOARD_PROFILE_MAX_RESERVED 20  // longest reserved-pin list (OTGW32: 19) plus the -1 end mark

// ---- Board selection ------------------------------------------------------
// Build flags should define exactly one BOARD_* macro, e.g.:
//   -DBOARD_NODOSHOP_ESP32          (Nodoshop OTGW32 with ESP32-S3, OTDirect)
//   -DBOARD_NODOSHOP_ESP32_CLASSIC  (LOLIN S3 Mini in the Original OTGW D1-mini
//                                    socket: PIC gateway, compile-time — no
//                                    runtime detection)
//   -DBOARD_NODOSHOP_ESP32_COMBO    (one ESP32-S3 binary: PIC *or* OTDirect,
//                                    boot-detected — ADR-127)
//
// When no board is explicitly selected, auto-detect from the platform.

// The combo board (ADR-127, reviving ADR-125 with the verified Classic-on-S3
// pin map) is a single ESP32-S3 binary that runs on EITHER an Original OTGW PCB
// (PIC present) OR an OTGW32 (OTDirect). It reuses the full OTGW32 pin map +
// capability set as its base and layers the verified Classic pins + HAS_PIC on
// top (see the "combo delta" block at end of file). So it derives the ESP32
// base board here, BEFORE the auto-detect guard.
#if defined(BOARD_NODOSHOP_ESP32_COMBO) && !defined(BOARD_NODOSHOP_ESP32)
  #define BOARD_NODOSHOP_ESP32
#endif

#if !defined(BOARD_NODOSHOP_ESP32) && !defined(BOARD_NODOSHOP_ESP32_CLASSIC)
  #if defined(ESP32)
    #define BOARD_NODOSHOP_ESP32
  #endif
#endif

// ---------------------------------------------------------------------------
#if defined(BOARD_NODOSHOP_ESP32)
// ---------------------------------------------------------------------------
// Nodoshop OTGW32 — ESP32-S3 (4 MB flash)
//
// Pin assignments from OT-Thing-OTGW32/Firmware/include/hwdef.h (#ifdef NODO).
// This is the Nodoshop PCB variant of the OT-Thing design.
//
// No PIC: OT protocol is handled directly by OTDirect running on the ESP32-S3.
// The Nodoshop OTGW WiFi (ESP8266 + PIC) is a different product entirely.

// Buttons
#define PIN_BUTTON        0    // Boot button (active LOW, pull-up)
#define PIN_CONFIG_BUTTON 9    // Config button (active LOW)

// LEDs (all active LOW except PIN_LED_GREEN which is active HIGH)
#define PIN_LED1          2    // OT Red LED (active LOW)
#define PIN_LED2          8    // Status LED (active LOW)
#define PIN_LED_GREEN     48   // OT Green LED (active HIGH)

// I2C (OLED display)
#define PIN_I2C_SCL       17
#define PIN_I2C_SDA       18

// OpenTherm Direct — master (boiler side)
#define PIN_OT_MASTER_IN  21   // OT master input (from boiler)
#define PIN_OT_MASTER_OUT 1    // OT master output (to boiler)

// OpenTherm Direct — slave (thermostat side)
#define PIN_OT_SLAVE_IN   6    // OT slave input (from thermostat)
#define PIN_OT_SLAVE_OUT  7    // OT slave output (to thermostat)

// Step-up converter (18V OT bus power)
#define PIN_STEPUP_ENABLE 10   // HIGH = enable 18V step-up

// Dallas 1-Wire temperature sensor
#define PIN_1WIRE         4

// Bypass relay
#define PIN_BYPASS_RELAY  47

// SPI pins for W5500 Ethernet module
#define PIN_SPI_CS        14   // W5500 chip select
#define PIN_SPI_INT       15   // W5500 interrupt
#define PIN_SPI_RST       16   // W5500 reset
#define PIN_SPI_SCK       12   // SPI clock
#define PIN_SPI_MISO      13   // SPI MISO
#define PIN_SPI_MOSI      11   // SPI MOSI

// LED PWM brightness (ledc, 8-bit resolution, active-LOW LEDs use output inversion)
// 5/255 ≈ 2% on-time → dim glow, same as OT-Thing firmware LED_BRIGHTNESS
#define LED_BRIGHTNESS    5

// Feature flags for Nodoshop OTGW32
#define HAS_PIC           0    // No PIC: OT protocol handled by OTDirect (ESP32-S3 native)
#define HAS_PIC_WATCHDOG  0    // No external 0x26 watchdog board on OTGW32 (TWDT instead)
#define HAS_DIRECT_OT     1    // Direct OT master/slave via OTDirect library
#define HAS_OTGW32_RELAY_DRIVE 1  // TASK-3450: drive the bypass relay pin (GPIO47) HIGH at an OT-Direct boot
#define HAS_ETH_CAPABLE   1    // Has W5500 Ethernet module
#define HAS_OLED_CAPABLE  1    // Onboard 128x64 SSD1306 I2C OLED (runtime probe at 0x3C)
// SAT feature flags (ESP-abstraction Tier 0, TASK-740; see
// docs/audits/2026-05-28-esp-abstraction-leak-audit.md §"Tier 0").
// Tier 0 only declares these; the raw #if defined(ESP32) gates are
// switched over in Tiers 1-3. Values reflect current ESP32 behaviour.
#define HAS_SAT              1  // Smart Auto Thermostat runs on OTGW32 (OTDirect boiler control)
#define HAS_SAT_BLE          1  // ESP32-S3 BLE radio present (SATble.ino room-sensor support)
#define HAS_WEATHER_FORECAST 1  // Full weather incl. 24h hourly forecast arrays (independent of HAS_SAT)
#define HAS_REST_TX_COALESCING 1  // sync WebServer stalls ~9ms/sendContent on ESP32; coalesce into 4KB chunks (TASK-743)
#define HW_TYPE_NAME      "otgw32"        // Static hardware-type slug / board class (ADR-113)
#define BOARD_NAME        "Nodoshop OTGW32 (ESP32-S3)"  // Display string (boardName())
#define HAS_LEDC_LED      1    // LEDs PWM-dimmed via ledc (LED_BRIGHTNESS above)
#define BOARD_FIXED_CAPS  (BOARD_CAP_STEPUP | BOARD_CAP_BYPASS_RELAY | BOARD_CAP_W5500 | BOARD_CAP_OT_TX_RMT)   // fixed OTGW32 build (ADR-357)

// SAT per-platform buffer sizing (ESP-abstraction Tier 3, TASK-743). ESP32-S3
// has ample SRAM, so the SAT history buffers run much deeper than on ESP8266.
// Ring indices that exceed 255 slots need uint16_t counters; see SAT_RING_IDX_T.
#define SAT_WIN4H_SIZE          240  // rolling 4h cycle window (4h of 1-min cycles, 16 B each)
#define SAT_FLOW_SAMPLE_SIZE    256  // per-cycle flow sample ring (1024 B SRAM, better p90/p10)
#define SAT_TAIL_SAMPLE_SIZE    180  // end-of-cycle tail = 180s @1Hz
#define HCR_DAYS                30   // heating-curve daily-median ring (4-week trend)
#define HCR_INTRADAY_SIZE       1440 // intra-day samples (per-minute, one day)
#define SAT_CYCLES_FILE_BUF_SIZE 4896  // sat_cycles.json read buffer (60 records)
// Ring head/count index width: ESP32 rings reach 1440 slots, so the index
// counters need a 16-bit type.
typedef uint16_t SAT_RING_IDX_T;

// MQTT per-platform tuning (ESP-abstraction Tier 3, TASK-743).
#define MQTT_DISCOVERY_HEAP_MIN   2048   // discovery-publish heap floor (larger DRAM budget)
#define STATUS_BURST_COOLDOWN_MS  250    // post-burst drip pause (ADR-088; more heap headroom)

// ---------------------------------------------------------------------------
#elif defined(BOARD_NODOSHOP_ESP32_CLASSIC)
// ---------------------------------------------------------------------------
// Original OTGW PCB with a LOLIN S3 Mini (ESP32-S3) in the D1-mini socket.
//
// Same Nodoshop Original OTGW hardware as the ESP8266 board above — PIC gateway,
// 0x26 I2C watchdog, optional I2C OLED — but with an S3 Mini instead of a
// D1 mini. The S3 Mini is footprint-compatible: each Classic signal lands on
// the S3 GPIO at the matching D1-mini hole. Mapping verified against the
// official LOLIN S3 Mini pin diagram + Arduino variant pins_arduino.h
// (docs/hardware/PINOUT.md):
//
//   hole  D1-mini GPIO  S3 GPIO  signal
//   TX    1             43       PIC UART (ESP TX -> PIC RX)
//   RX    3             44       PIC UART (ESP RX <- PIC TX)
//   D1    5             36       I2C SCL (watchdog 0x26 + OLED)
//   D2    4             35       I2C SDA
//   D3    0             18       Config/reset button
//   D4    2             16       LED1
//   D5    14            12       PIC reset
//   D0    16            4        LED2
//
// This is a fixed, compile-time board: HAS_PIC=1, no OTDirect, no runtime
// hardware detection (supersedes the ADR-125 combo experiment).

#define PIN_I2C_SCL       36   // D1 hole
#define PIN_I2C_SDA       35   // D2 hole
#define PIN_BUTTON        18   // D3 hole (active LOW)
#define PIN_PIC_RST       12   // D5 hole
#define PIN_LED1          16   // D4 hole (active LOW)
#define PIN_LED2          4    // D0 hole (active LOW)
#define PIN_PIC_RX        44   // RX hole (ESP RX <- PIC TX)
#define PIN_PIC_TX        43   // TX hole (ESP TX -> PIC RX)

// Feature flags — Classic gateway capabilities on an S3 Mini
#define HAS_PIC           1    // PIC microcontroller drives the OT bus
#define HAS_PIC_WATCHDOG  1    // Classic PCB carries the external 0x26 I2C watchdog (optional SECONDARY; ESP32 TWDT is primary, ADR-135)
#define HAS_DIRECT_OT     0    // No OT-direct hardware on the Classic PCB
#define HAS_OTGW32_RELAY_DRIVE 0  // TASK-3450: no relay on the Classic PCB
#define HAS_ETH_CAPABLE   0    // No W5500 on the Classic PCB
#define HAS_OLED_CAPABLE  1    // Optional I2C OLED on the Classic I2C header
// SAT runs fine on the S3 (RAM/BLE present); boiler control goes via the PIC
// command queue, which SAT already uses on this hardware class.
#define HAS_SAT              1
#define HAS_SAT_BLE          1  // S3 BLE radio present (SATble room sensors)
#define HAS_WEATHER_FORECAST 1  // S3 RAM budget allows the hourly forecast arrays
#define HAS_REST_TX_COALESCING 1  // same sync-WebServer stall as OTGW32 (TASK-743)
#define HW_TYPE_NAME      "otgw-original"  // Static hardware-type slug / board class (ADR-113)
#define BOARD_FIXED_CAPS  (BOARD_CAP_PIC | BOARD_CAP_OUTPUT_PIN)   // fixed Classic build (ADR-357)
#define BOARD_NAME        "Nodoshop OTGW Original (ESP32-S3)"  // Display string (boardName())
#define HAS_LEDC_LED      1    // S3 ledc PWM dimming, same as OTGW32
// LED PWM brightness (ledc, 8-bit; active-LOW LEDs use output inversion)
#define LED_BRIGHTNESS    5
// LOLIN on-board RGB pixel as WiFi status (TASK-1221); same pins as the combo.
#define HAS_STATUS_PIXEL     1
#define PIN_PIXEL_MINI       47   // S3 Mini, colour order RGB
#define PIN_PIXEL_PRO        8    // S3 Mini Pro, colour order GRB (core default)
#define PIN_PIXEL_PRO_POWER  7    // S3 Mini Pro pixel power enable (HIGH = on)

// SAT per-platform buffer sizing — ESP32-S3 SRAM budget (same as OTGW32).
#define SAT_WIN4H_SIZE          240
#define SAT_FLOW_SAMPLE_SIZE    256
#define SAT_TAIL_SAMPLE_SIZE    180
#define HCR_DAYS                30
#define HCR_INTRADAY_SIZE       1440
#define SAT_CYCLES_FILE_BUF_SIZE 4896
typedef uint16_t SAT_RING_IDX_T;

// MQTT per-platform tuning — ESP32-S3 values (same as OTGW32).
#define MQTT_DISCOVERY_HEAP_MIN   2048
#define STATUS_BURST_COOLDOWN_MS  250

// ---------------------------------------------------------------------------
#else
  #error "No board defined. Set BOARD_NODOSHOP_ESP32, BOARD_NODOSHOP_ESP32_CLASSIC or BOARD_NODOSHOP_ESP32_COMBO."
#endif

// ---------------------------------------------------------------------------
// Combo board delta (ADR-127) — applied ON TOP of the OTGW32 (ESP32-S3) base.
//
// One ESP32-S3 binary that boot-detects PIC (Original OTGW PCB) vs OTDirect
// (OTGW32) and drives the matching subsystem. The OTGW32 peripheral pin map +
// capability flags above are the base; here we add the field-verified
// Classic-on-S3 pins (same map as BOARD_NODOSHOP_ESP32_CLASSIC above) and flip
// HAS_PIC on. Runtime selection (state.hw.eMode / isPICEnabled()) decides
// which subsystem is initialized, so each shared GPIO has one live owner per
// boot. Conflicting positions between the two physical boards:
//
//   GPIO  Classic-on-S3        OTGW32
//   12    PIC reset            SPI SCK (W5500)
//   16    LED1                 SPI RST (W5500)
//   4     LED2                 1-Wire (Dallas)
//   18    Config button        I2C SDA (OLED)
//
// The PIC UART (43/44) and the Classic I2C pair (35/36) are unused on the
// OTGW32, so the boot probe and the early 0x26 watchdog disarm are harmless
// there. Application code resolves the conflicting positions through the
// runtime accessors activeI2cSda()/activeI2cScl()/activeLed1()/activeLed2()/
// activeButton() (OTGW-firmware.h) and gates combo behaviour on
// HAS_RUNTIME_HW_DETECT, never on the raw board macro (ESP-abstraction rule).
// ---------------------------------------------------------------------------
#if defined(BOARD_NODOSHOP_ESP32_COMBO)
  // Both OT engines are compiled in; the mutual-exclusion of HAS_PIC /
  // HAS_DIRECT_OT used by the fixed boards is replaced by runtime gating.
  #undef  HAS_PIC
  #define HAS_PIC           1    // PIC serial driver (OTGWSerial) is linked in
  // The Classic PCB carries the external 0x26 I2C watchdog as an OPTIONAL
  // SECONDARY layer (the ESP32 TWDT is the primary watchdog, ADR-135); the combo
  // feeds it UNCONDITIONALLY (no isPICEnabled() gate, see OTGW-Core.ino
  // feedWatchDog), because 0x26 presence is not reliably detectable. On an
  // OTGW32 (or a Classic without the chip) the feed is a harmless NACKed no-op.
  #undef  HAS_PIC_WATCHDOG
  #define HAS_PIC_WATCHDOG  1
  // HAS_DIRECT_OT stays 1 (OTDirect linked in, from the OTGW32 base).
  #define HAS_RUNTIME_HW_DETECT 1  // boot-detect PIC vs OTDirect + dual pin map

  // Override the display/board identity. HW_TYPE_NAME stays defined from the
  // base (otgw32) but is unused on the combo: hardwareTypeName() resolves the
  // slug at runtime from state.hw.eMode (ADR-127).
  #undef  BOARD_NAME
  #define BOARD_NAME        "Nodoshop OTGW Combo (ESP32-S3)"

  // ---- Classic-on-S3 pins (field-verified, same as ESP32_CLASSIC above) ----
  //   hole  D1-mini GPIO  S3 GPIO  signal
  //   TX    1             43       PIC UART (ESP TX -> PIC RX)
  //   RX    3             44       PIC UART (ESP RX <- PIC TX)
  //   D1    5             36       I2C SCL (watchdog 0x26 + OLED)
  //   D2    4             35       I2C SDA
  //   D3    0             18       Config/reset button
  //   D4    2             16       LED1
  //   D5    14            12       PIC reset
  //   D0    16            4        LED2
  #define PIN_PIC_RST          12   // D5 hole
  #define PIN_PIC_RX           44   // RX hole (ESP RX <- PIC TX)
  #define PIN_PIC_TX           43   // TX hole (ESP TX -> PIC RX)
  #define PIN_CLASSIC_I2C_SCL  36   // D1 hole (0x26 watchdog + OLED in PIC mode)
  #define PIN_CLASSIC_I2C_SDA  35   // D2 hole
  #define PIN_CLASSIC_BUTTON   18   // D3 hole (active LOW)
  #define PIN_CLASSIC_LED1     16   // D4 hole (active LOW)
  #define PIN_CLASSIC_LED2     4    // D0 hole (active LOW)

  // ---- Classic-on-S3-Mini-Pro pins (ADR-158) ------------------------------
  // A LOLIN S3 Mini PRO dropped into the same Original OTGW socket. The Pro
  // reroutes its 2x8 headers to free GPIO 33-36 for its on-board TFT, so the
  // GPIO behind each D1-mini hole differs from the plain S3 Mini. Verified
  // against the WEMOS S3_MINI_PRO schematic (P2/P3 "Pins" sheet) + the Arduino
  // variant `lolin_s3_mini_pro/pins_arduino.h`:
  //   hole  D1-mini  S3MiniPro GPIO  signal
  //   TX    1        43             PIC UART (ESP TX -> PIC RX)   [same as Mini]
  //   RX    3        44             PIC UART (ESP RX <- PIC TX)   [same as Mini]
  //   D1    5        11             I2C SCL (0x26 watchdog + OLED + on-board IMU)
  //   D2    4        12             I2C SDA
  //   D3    0        13             Config/reset button
  //   D4    2        14             LED1
  //   D5    14       40             PIC reset (= TFT SCK; toggling shows TFT noise only)
  //   D0    16       41             LED2
  #define PIN_CLASSIC_PRO_PIC_RST  40   // D5 hole
  #define PIN_CLASSIC_PRO_I2C_SCL  11   // D1 hole
  #define PIN_CLASSIC_PRO_I2C_SDA  12   // D2 hole
  #define PIN_CLASSIC_PRO_BUTTON   13   // D3 hole (active LOW)
  #define PIN_CLASSIC_PRO_LED1     14   // D4 hole (active LOW)
  #define PIN_CLASSIC_PRO_LED2     41   // D0 hole (active LOW)

  // Boot discriminator (ADR-158): the Pro carries an on-board QMI8658C 6-axis
  // IMU on its I2C bus (11/12); the plain S3 Mini does not. Probe WHO_AM_I at
  // both possible 7-bit addresses (SA0 strap) and verify the chip-id byte so a
  // stray device on a non-Pro bus cannot trigger a false positive.
  #define PRO_IMU_I2C_ADDR_LO      0x6A  // QMI8658C, SA0 low
  #define PRO_IMU_I2C_ADDR_HI      0x6B  // QMI8658C, SA0 high
  #define PRO_IMU_WHOAMI_REG       0x00  // WHO_AM_I register
  #define PRO_IMU_WHOAMI_VALUE     0x05  // QMI8658 chip id

  // ---- LOLIN on-board RGB pixel (WS2812B) as WiFi status (TASK-1221) -------
  // Driven only on a LOLIN S3 Mini / S3 Mini Pro, never on an OTGW32. The LOLIN
  // modules are ESP32-S3FH4R2 (flash and PSRAM in the package), which the chip's
  // eFuse records, so isLolinModule() tells them apart before the WiFi portal,
  // which runs ahead of PIC detection (TASK-3528: no longer psramFound(), as an
  // OTGW32 with an N8R2 module has PSRAM too). Pins and colour order from the core
  // variants lolin_s3_mini / lolin_s3_mini_pro (pins_arduino.h).
  #define HAS_STATUS_PIXEL         1
  #define PIN_PIXEL_MINI           47   // S3 Mini, colour order RGB
  #define PIN_PIXEL_PRO            8    // S3 Mini Pro, colour order GRB (core default)
  #define PIN_PIXEL_PRO_POWER      7    // S3 Mini Pro pixel power enable (HIGH = on)

  // ---- DIYLESS OpenTherm shields on a LOLIN S3 Mini (ADR-357) ---------------
  // The DIYLESS Master shield (boiler) and Slave shield (thermostat) stacked on
  // the D1-mini headers of a LOLIN S3 Mini (PR 716, docs/hardware/combo-esp32-s3-pinout.md):
  //   hole  D1-mini  S3 Mini GPIO  signal
  //   D2    4        35            Master shield "in"  (from boiler)
  //   D1    5        36            Master shield "out" (to boiler)
  //   D6    12       13            Slave shield "in"   (from thermostat)
  //   D7    13       11            Slave shield "out"  (to thermostat)
  // No step-up, no bypass relay, no W5500, no PIC, no I2C bus of the board. GPIO
  // 35/36 are free only with quad PSRAM (S3FH4R2); octal PSRAM uses GPIO 33-37.
  #define PIN_DIYLESS_OT_MASTER_IN   35
  #define PIN_DIYLESS_OT_MASTER_OUT  36
  #define PIN_DIYLESS_OT_SLAVE_IN    13
  #define PIN_DIYLESS_OT_SLAVE_OUT   11

  // ---- Board profiles (ADR-357) ---------------------------------------------
  // One row per board the combo image can drive, indexed by the ComboPinMap
  // value (OTGW-firmware.h): 0 OTGW32, 1 Classic S3 Mini, 2 Classic S3 Mini Pro,
  // 3 DIYLESS shields on a LOLIN S3 Mini. The runtime accessors
  // (activeI2cSda() ..., boardPinReserved(), boardHasOutputPin(), and the
  // OT-Direct step-up and relay drives) read the active row, so a new board is
  // a new row plus its detection rule. -1 = the board has no such pin.
  struct BoardProfile {
    const char* slug;            // hardware-type slug (ADR-113)
    const char* name;            // display name
    int8_t i2cSda, i2cScl;       // the board's I2C bus (OLED; 0x26 watchdog on a Classic)
    int8_t button, led1, led2;
    int8_t otMasterIn, otMasterOut, otSlaveIn, otSlaveOut;   // OT-Direct lines
    uint8_t caps;                // BOARD_CAP_* bits
    int8_t reserved[BOARD_PROFILE_MAX_RESERVED];   // pins the board drives, ended by -1
  };
  #define BOARD_PROFILE_COUNT 4
  static const BoardProfile kBoardProfiles[BOARD_PROFILE_COUNT] = {
    { "otgw32", "Nodoshop OTGW32 (ESP32-S3)",
      PIN_I2C_SDA, PIN_I2C_SCL, PIN_BUTTON, PIN_LED1, PIN_LED2,
      PIN_OT_MASTER_IN, PIN_OT_MASTER_OUT, PIN_OT_SLAVE_IN, PIN_OT_SLAVE_OUT,
      BOARD_CAP_STEPUP | BOARD_CAP_BYPASS_RELAY | BOARD_CAP_W5500 | BOARD_CAP_OT_TX_RMT,
      { PIN_BUTTON, PIN_CONFIG_BUTTON, PIN_LED1, PIN_LED2, PIN_LED_GREEN, PIN_I2C_SCL, PIN_I2C_SDA,
        PIN_OT_MASTER_IN, PIN_OT_MASTER_OUT, PIN_OT_SLAVE_IN, PIN_OT_SLAVE_OUT, PIN_STEPUP_ENABLE,
        PIN_BYPASS_RELAY, PIN_SPI_CS, PIN_SPI_INT, PIN_SPI_RST, PIN_SPI_SCK, PIN_SPI_MISO, PIN_SPI_MOSI, -1 } },
    { "otgw-original", "Nodoshop OTGW Original (LOLIN S3 Mini)",
      PIN_CLASSIC_I2C_SDA, PIN_CLASSIC_I2C_SCL, PIN_CLASSIC_BUTTON, PIN_CLASSIC_LED1, PIN_CLASSIC_LED2,
      -1, -1, -1, -1,
      BOARD_CAP_PIC | BOARD_CAP_OUTPUT_PIN,
      { PIN_PIC_RX, PIN_PIC_TX, PIN_PIC_RST, PIN_CLASSIC_I2C_SCL, PIN_CLASSIC_I2C_SDA, PIN_CLASSIC_BUTTON,
        PIN_CLASSIC_LED1, PIN_CLASSIC_LED2, PIN_PIXEL_MINI, -1 } },
    { "otgw-original", "Nodoshop OTGW Original (LOLIN S3 Mini Pro)",
      PIN_CLASSIC_PRO_I2C_SDA, PIN_CLASSIC_PRO_I2C_SCL, PIN_CLASSIC_PRO_BUTTON, PIN_CLASSIC_PRO_LED1,
      PIN_CLASSIC_PRO_LED2,
      -1, -1, -1, -1,
      BOARD_CAP_PIC | BOARD_CAP_OUTPUT_PIN,
      { PIN_PIC_RX, PIN_PIC_TX, PIN_CLASSIC_PRO_PIC_RST, PIN_CLASSIC_PRO_I2C_SCL, PIN_CLASSIC_PRO_I2C_SDA,
        PIN_CLASSIC_PRO_BUTTON, PIN_CLASSIC_PRO_LED1, PIN_CLASSIC_PRO_LED2, PIN_PIXEL_PRO, PIN_PIXEL_PRO_POWER, -1 } },
    // DIYLESS: not selectable yet (boardmode 4 is accepted from TASK-3524 on). Button = the S3 Mini BOOT button,
    // status = the RGB pixel; no LEDs and no I2C bus of its own (D1/D2 carry the Master shield).
    { "diyless-s3mini", "DIYLESS OpenTherm shields (LOLIN S3 Mini)",
      -1, -1, PIN_BUTTON, -1, -1,
      PIN_DIYLESS_OT_MASTER_IN, PIN_DIYLESS_OT_MASTER_OUT, PIN_DIYLESS_OT_SLAVE_IN, PIN_DIYLESS_OT_SLAVE_OUT,
      BOARD_CAP_OUTPUT_PIN,
      { PIN_DIYLESS_OT_MASTER_IN, PIN_DIYLESS_OT_MASTER_OUT, PIN_DIYLESS_OT_SLAVE_IN, PIN_DIYLESS_OT_SLAVE_OUT,
        PIN_PIXEL_MINI, PIN_BUTTON, -1 } },
  };
  // The row of a ComboPinMap value; an out-of-range value reads the OTGW32 row.
  static inline const BoardProfile& boardProfileAt(uint8_t map) {
    return kBoardProfiles[map < BOARD_PROFILE_COUNT ? map : 0];
  }
  static inline bool boardProfileHas(uint8_t map, uint8_t cap) { return (boardProfileAt(map).caps & cap) != 0; }
  static inline bool boardProfileReserves(uint8_t map, int pin) {
    const BoardProfile& p = boardProfileAt(map);
    for (uint8_t i = 0; i < BOARD_PROFILE_MAX_RESERVED && p.reserved[i] >= 0; i++) {
      if (p.reserved[i] == pin) return true;
    }
    return false;
  }
#else
  // Fixed boards: one compile-time board, so the capability test ignores the map.
  static inline bool boardProfileHas(uint8_t, uint8_t cap) { return (BOARD_FIXED_CAPS & cap) != 0; }
#endif

// HAS_RUNTIME_HW_DETECT: 1 only on the combo board class (ADR-127); every
// other board is a fixed compile-time class. Defined 0 here so application
// code can gate on it unconditionally.
#ifndef HAS_RUNTIME_HW_DETECT
#define HAS_RUNTIME_HW_DETECT 0
#endif

// HAS_STATUS_PIXEL: 1 only on the combo (LOLIN RGB pixel, TASK-1221).
#ifndef HAS_STATUS_PIXEL
#define HAS_STATUS_PIXEL 0
#endif

// HAS_REMOTE_TELEMETRY: the remote telemetry recorder with an outbound TLS upload (TASK-2937, ADR-218, ADR-263). Set by the
// esp32-combo env (-DOTGW_REMOTE_TELEMETRY_POC=1, also inherited by esp32-combo-tlsdyn); opt-in, default off at run time.
#if defined(OTGW_REMOTE_TELEMETRY_POC) && OTGW_REMOTE_TELEMETRY_POC
#define HAS_REMOTE_TELEMETRY 1
#else
#define HAS_REMOTE_TELEMETRY 0
#endif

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

#endif // BOARDS_H
