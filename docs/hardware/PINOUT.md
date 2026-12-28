# OTGW Pinout Reference

Canonical GPIO map for every supported OTGW hardware variant. Four configurations:

1. **Original OTGW (PIC)**: Wemos D1 mini (ESP8266) + PIC microcontroller.
2. **OTGW32**: the OpenTherm Gateway OTGW32 board, ESP32-S3, native OTDirect (no PIC).
3. **esp32-classic (S3 in Original OTGW socket)**: LOLIN S3 Mini dropped into the
   Original OTGW D1-mini socket; fixed compile-time PIC build (ADR-126).
4. **esp32-combo (ADR-127)**: one ESP32-S3 binary that carries the OTGW32 map
   (table 2) *and* the Original OTGW-on-S3 map (table 3) and boot-detects which board
   it is running on. See section 4.

## Sources of truth

| Configuration | Authority | File |
|---|---|---|
| Original OTGW (PIC) | **dev branch pin defines** | `dev:src/OTGW-firmware/OTGW-firmware.h` (`#define I2CSCL D1` …) |
| OTGW32 (OTDirect) | **OTGW32 hardware definition** (`#ifdef NODO`) | `boards.h` → `BOARD_NODOSHOP_ESP32` |
| esp32-classic | ADR-126 standalone section | `boards.h` → `BOARD_NODOSHOP_ESP32_CLASSIC` |
| esp32-combo | ADR-127 combo delta | `boards.h` → `BOARD_NODOSHOP_ESP32_COMBO` |

The S3 Mini / S3 Mini Pro are **pin-compatible with the Wemos D1 mini footprint**:
a shield (or the Original OTGW socket) drives the same physical holes, only the GPIO
behind each hole changes. That is what makes the esp32-classic build possible.

---

## 1. Original OTGW + PIC: Wemos D1 mini (ESP8266)

Truth = dev branch `OTGW-firmware.h`:

```c
#define I2CSCL D1   // GPIO5
#define I2CSDA D2   // GPIO4
#define BUTTON D3   // GPIO0
#define PICRST D5   // GPIO14
#define LED1   D4   // GPIO2
#define LED2   D0   // GPIO16
OTGWSerial OTGWSerial(PICRST, LED2);   // PIC UART = hardware UART0 (RX/TX), reset on PICRST
```

| Signal | D1-mini hole | ESP8266 GPIO | Notes |
|---|---|---|---|
| PIC serial RX | RX | GPIO3 | UART0, ESP RX ← PIC TX |
| PIC serial TX | TX | GPIO1 | UART0, ESP TX → PIC RX |
| PIC reset | D5 | GPIO14 | `PICRST` |
| I2C SCL | D1 | GPIO5 | watchdog 0x26 + OLED |
| I2C SDA | D2 | GPIO4 | |
| Config / reset button | D3 | GPIO0 | active LOW, pull-up |
| LED1 (OT) | D4 | GPIO2 | active LOW (onboard LED) |
| LED2 (status) | D0 | GPIO16 | active LOW; also PIC-flash progress LED |

Full Wemos D1 mini footprint reference: `D0=16, D1=5, D2=4, D3=0, D4=2, D5=14,
D6=12, D7=13, D8=15, TX=1, RX=3, A0=ADC`.

---

## 2. OTGW32 board (ESP32-S3, OTDirect)

Truth = the reference `hwdef.h` (`#ifdef NODO`), mirrored into `boards.h`
`BOARD_NODOSHOP_ESP32`. No PIC: OT protocol is driven directly by OTDirect.

The 10 way terminal block (J4) is not fitted at the factory; the user fits it. Terminal 1 is the one nearest the reset button. Terminals 1 and 2 are the OpenTherm boiler lines and terminals 3 and 4 are the OpenTherm thermostat lines. Terminal 5 is labelled DI: it is connected to GPIO 5 through a 330 ohm series resistor, with a 3.3 k pull-up resistor and a 470 pF capacitor to ground (net SWR in the schematic). It is a general purpose digital input, confirmed by the hardware owner; as an S0 input it is untested on the OTGW32. The terminal block has two digital inputs: this one and the 1-wire line (GPIO 4), which is intended for DS18x20 temperature sensors. Terminals 6 to 10 carry power, ground and the 1-wire line (GPIO 4, with a 3.3 k pull-up resistor and a 470 pF capacitor to ground, intended for DS18x20 temperature sensors); their order is not confirmed. Do not connect anything to terminals 6 to 10 until it is documented. **Warning: the DI pad (GPIO 5, the S0 default) and the 1-wire pad (GPIO 4) are 3.3 V inputs and are not 5 V tolerant. Do not connect an S0 meter or sensor that drives them to 5 V or 12 V** (reported by the board's hardware owner). Unused GPIOs of the ESP32-S3 are not brought out on the board (a congested two-layer board), so do not expect spare pins. The pin order of terminals 1 to 5 is hardware information from an OTGW32 owner. The GPIO output has no pad on this board.

| Signal | S3 GPIO | Notes |
|---|---|---|
| OT master IN (from boiler) | 21 | OTDirect master |
| OT master OUT (to boiler) | 1 | |
| OT slave IN (from thermostat) | 6 | OTDirect slave |
| OT slave OUT (to thermostat) | 7 | |
| I2C SCL | 17 | OLED (SSD1306 @0x3C) |
| I2C SDA | 18 | |
| 1-Wire (Dallas) | 4 | |
| Step-up enable (18V OT bus) | 10 | HIGH = enable |
| Bypass relay (optional: no option on board version 1.0, a modification on 1.1, supported on newer boards) | 47 | driven HIGH once at an OT-Direct boot = relay energised = pass-through (TASK-3450); never driven on a PIC boot |
| W5500 SPI SCK | 12 | Ethernet |
| W5500 SPI MISO | 13 | |
| W5500 SPI MOSI | 11 | |
| W5500 CS | 14 | |
| W5500 INT | 15 | |
| W5500 RST | 16 | |
| LED1 (OT red) | 2 | active LOW |
| LED2 (status) | 8 | active LOW |
| LED green (OT) | 48 | active HIGH |
| Boot button | 0 | active LOW |
| Config button | 9 | active LOW |

Schematic check (net names of the ESP32-S3 module, from the picture an OTGW32 owner sent, 2026-11-27): the nets agree with the table for GPIO 0 (BOOT), 1 (OTM_TX), 2 (RED), 4 (DQ, the 1-wire line), 6 (OTS_RX), 7 (OTS_TX), 9 (CFG), 11 (MOSI), 12 (SCK), 13 (MISO), 14 (CS), 15 (INT), 16 (RST), 17 (SCL), 18 (SDA) and 21 (OTM_RX). GPIO 47 is named REL in the picture; that it is the bypass relay is likely but not confirmed. Not in the table: the picture shows a net SWR on GPIO 5, which is terminal 5 (DI), confirmed by the hardware owner (the S0 counter starts on GPIO 5 by default, TASK-3120, untested with an S0 meter), and no net on GPIO 3. Unresolved differences: GPIO 10 is named EN24 in the picture while the table says an 18 V step-up; GPIO 8 is named GRN and GPIO 48 RGN while the table calls GPIO 8 the status LED and GPIO 48 the OT green LED. The picture shows no net for an S0 counter or a GPIO output.

Firmware defaults on the OTGW32 (TASK-3120): the Dallas pin starts at GPIO 4 (a stored legacy default 10, the step-up enable pin, is moved to 4 once; any other stored pin stays); the S0 counter pin starts at GPIO 5, the DI pad (net SWR) of the terminal block (a stored legacy default 12, the W5500 SCK, is moved to 5 once; any other stored pin stays), and counting S0 pulses on it is untested; the GPIO output is not available (no pad), `has_output_pin` is false in `GET /api/v2/device/info`.

---

## 3. esp32-classic: S3 Mini in the Original OTGW D1-mini socket (ADR-126)

Fixed compile-time PIC build (`BOARD_NODOSHOP_ESP32_CLASSIC`): the same Original OTGW
PCB as table 1, with the S3 Mini GPIO behind each D1-mini hole. No OTDirect, no
runtime detection (ADR-126).

### 3a. Footprint mapping (D1-mini hole → S3 Mini GPIO)

High-confidence rows are the boot-critical signals, cross-checked against the reference design's
own W5500 wiring (`SCK/MISO/MOSI = 12/13/11`, which lands on the D5/D6/D7 holes,
an independent confirmation of the footprint).

| D1-mini hole | function | ESP8266 GPIO | S3 Mini GPIO | Confidence |
|---|---|---|---|---|
| TX | UART0 TX | 1 | **43** | high (LOLIN "TX") |
| RX | UART0 RX | 3 | **44** | high (LOLIN "RX") |
| D1 | I2C SCL | 5 | **36** | high (LOLIN "SCL") |
| D2 | I2C SDA | 4 | **35** | high (LOLIN "SDA") |
| D5 | SPI SCK | 14 | **12** | high (= reference W5500 SCK) |
| D6 | SPI MISO | 12 | **13** | high (LOLIN "MISO") |
| D7 | SPI MOSI | 13 | **11** | high (LOLIN "MOSI") |
| D8 | SPI SS | 15 | **10** | high (LOLIN "SS", variant `pins_arduino.h`) |
| D0 | IO (LED2) | 16 | **4** | high (S3 Mini pin diagram, outer row) |
| D3 | IO (button) | 0 | **18** | high (S3 Mini pin diagram, outer row) |
| D4 | IO (LED1) | 2 | **16** | high (S3 Mini pin diagram, outer row) |
| A0 | ADC | A0 | **2** | high (S3 Mini pin diagram, outer row) |
| RST | reset | RST | EN | high (S3 Mini pin diagram) |

All rows confirmed against the official LOLIN S3 Mini pin diagram
(`s3_mini_v1.0.0_4_16x9.jpg`, wemos.cc), the **outer** pin row is the
D1-mini-compatible footprint; the inner row carries extra S3 GPIOs.
Cross-checked against the Arduino core variant
(`variants/lolin_s3_mini/pins_arduino.h`: TX=43, RX=44, SDA=35, SCL=36,
SCK=12, MISO=13, MOSI=11, SS=10).

### 3b. esp32-classic pin map (`boards.h` → `BOARD_NODOSHOP_ESP32_CLASSIC`)

| Macro | S3 GPIO | From hole | Original OTGW signal |
|---|---|---|---|
| `PIN_PIC_RST` | **12** | D5 | PIC reset |
| `PIN_PIC_RX` | **44** | RX | PIC UART (ESP RX ← PIC TX) |
| `PIN_PIC_TX` | **43** | TX | PIC UART (ESP TX → PIC RX) |
| `PIN_I2C_SCL` | **36** | D1 | I2C SCL (watchdog 0x26 + OLED) |
| `PIN_I2C_SDA` | **35** | D2 | I2C SDA |
| `PIN_BUTTON` | **18** | D3 | Config/reset button |
| `PIN_LED1` | **16** | D4 | LED1 (active LOW) |
| `PIN_LED2` | **4** | D0 | LED2 (active LOW) |

Capabilities: `HAS_PIC=1`, `HAS_PIC_WATCHDOG=1` (the Original OTGW PCB carries the
external 0x26 I2C watchdog and this build feeds it), `HAS_DIRECT_OT=0`,
`HAS_ETH_CAPABLE=0`, `HAS_OLED_CAPABLE=1`, SAT/BLE/weather enabled with the
ESP32 buffer sizing.

---

## 4. esp32-combo: one binary, boot-detected (ADR-127)

`BOARD_NODOSHOP_ESP32_COMBO` derives the full OTGW32 map (table 2) as its base
and layers the verified Original OTGW-on-S3 pins (table 3b) on top under the
`PIN_CLASSIC_*` / `PIN_PIC_*` macros. Boot detection (PIC-probe-first,
persisted in `settings.iBoardMode`) decides which map is live; runtime
accessors (`activeI2cSda/Scl()`, `activeLed1/2()`, `activeButton()`) resolve
the conflicting positions.

Conflicting GPIO positions between the two physical boards:

| GPIO | Original OTGW-on-S3 | OTGW32 |
|---|---|---|
| 12 | PIC reset | W5500 SPI SCK |
| 16 | LED1 | W5500 RST |
| 4 | LED2 | 1-Wire (Dallas) |
| 18 | Config button | I2C SDA (OLED) |

The PIC UART (43/44) and the Original OTGW I2C pair (35/36) are unused on the
OTGW32, so the boot probe and the early 0x26 watchdog disarm are harmless
there. Pre-detection default is the **Original OTGW** map (the 0x26 disarm is the
safety-critical consumer); after detection `applyResolvedComboPins()` re-pins
I2C, the ledc LED channels and the OLED button onto the live map.

Capabilities: `HAS_PIC=1`, `HAS_DIRECT_OT=1`, `HAS_PIC_WATCHDOG=1` (0x26 feed
runtime-gated on PIC mode; ESP32 TWDT always on), `HAS_RUNTIME_HW_DETECT=1`,
OTGW32 peripheral set (Ethernet/OLED/SAT/BLE/weather).

### 4a. Third combo variant: S3 Mini Pro in the Original OTGW socket (ADR-158)

The combo also boot-detects a **LOLIN S3 Mini Pro** dropped into the Original OTGW
socket and selects a third pin map (`PIN_CLASSIC_PRO_*`). The Pro reroutes its
headers to free GPIO 33–36 for its on-board TFT, so the GPIO behind each
D1-mini hole differs from the plain S3 Mini; only the PIC UART (43/44) is the
same. Detection is the Pro's on-board **QMI8658C IMU** (I2C 0x6A/0x6B,
WHO_AM_I=0x05) on the Pro I2C bus (11/12), probed before the 0x26 watchdog
disarm. An IMU hit ⇒ Original OTGW + PIC + Pro pin map; cached/forced via
`settings.iBoardMode=3`.

| Macro | S3 GPIO | From hole | Original OTGW signal |
|---|---|---|---|
| `PIN_CLASSIC_PRO_PIC_RST` | **40** | D5 | PIC reset (= TFT SCK, cosmetic) |
| `PIN_CLASSIC_PRO_I2C_SCL` | **11** | D1 | I2C SCL (0x26 watchdog + OLED + IMU) |
| `PIN_CLASSIC_PRO_I2C_SDA` | **12** | D2 | I2C SDA |
| `PIN_CLASSIC_PRO_BUTTON` | **13** | D3 | Config/reset button |
| `PIN_CLASSIC_PRO_LED1` | **14** | D4 | LED1 (active LOW) |
| `PIN_CLASSIC_PRO_LED2` | **41** | D0 | LED2 (active LOW) |

Conflicting GPIO positions vs the OTGW32 base (resolved by the runtime
accessors, one owner per boot. Ethernet inits only in OTDirect mode):

| GPIO | Original OTGW-Pro | OTGW32 |
|---|---|---|
| 11 | I2C SCL | W5500 SPI MOSI |
| 12 | I2C SDA | W5500 SPI SCK |
| 13 | button | W5500 SPI MISO |
| 14 | LED1 | W5500 CS |

Verified against the WEMOS `S3_MINI_PRO` schematic (P2/P3 "Pins" sheet) and the
Arduino variant `lolin_s3_mini_pro/pins_arduino.h`. The Pro stays the
`otgw-original` hardware-type slug (ADR-113); the module distinction is
diagnostic only.

Historical combo rationale: `docs/hardware/combo-esp32-s3-pinout.md`,
ADR-125 → ADR-126 → revived as ADR-127 → S3 Mini Pro added by ADR-158.
