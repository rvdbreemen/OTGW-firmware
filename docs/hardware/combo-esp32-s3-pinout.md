> **REVIVED (ADR-127, 2026-06-12):** the combo board returned as the
> `esp32-combo` build after the ADR-125 detection failure was root-caused
> (OTGWSerial probed on default UART pins 16/17 instead of 43/44; fixed by
> passing rx/tx pins into the constructor). Current canonical map:
> `PINOUT.md` §4 + `boards.h` → `BOARD_NODOSHOP_ESP32_COMBO`. The fixed
> `esp32-classic` build (ADR-126) also remains. The historical mapping
> rationale below is still valid.

# Combo ESP32-S3 pinout: Original OTGW (PIC) and OTGW32 (OTDirect)

Reference pin map for the **combo board** (ADR-125): a single ESP32-S3 binary
that runs on **either** an Original OTGW PCB (Wemos D1-mini socket + PIC) **or**
an OTGW32 (native OTDirect). The S3 board (LOLIN **S3 Mini** / **S3
Mini Pro**) is **pin-compatible with the Wemos D1 mini footprint**, so when it
sits in the Original OTGW socket each signal lands on the S3 GPIO at the matching
footprint hole.

Sources of truth:
- **Original OTGW (PIC):** dev branch `boards.h` → `BOARD_NODOSHOP_ESP8266`, plus
  the Wemos D1 mini pin table.
- **OTGW32 (OTDirect):** OTGW32 hardware → `boards.h`
  → `BOARD_NODOSHOP_ESP32`.
- **S3 Mini ↔ D1 mini:** footprint compatibility (shield signals land on the
  same holes). Cross-checked: the reference design's W5500 `SCK/MISO/MOSI = 12/13/11`
  equals the S3 Mini's SPI at the D1-mini D5/D6/D7 holes. An independent
  confirmation of the footprint mapping.

---

## 1. Wemos D1 mini footprint → S3 Mini GPIO

The Original OTGW was designed around the D1 mini. The S3 Mini drops into the same
holes; the right-hand column is the ESP32-S3 GPIO at each hole.

| D1-mini hole | D1-mini function | ESP8266 GPIO (Original OTGW) | S3 Mini GPIO | Confidence |
|---|---|---|---|---|
| TX | UART0 TX | GPIO1 | **43** | high (LOLIN "TX") |
| RX | UART0 RX | GPIO3 | **44** | high (LOLIN "RX") |
| D1 | I2C SCL | GPIO5 | **36** | high (LOLIN "SCL") |
| D2 | I2C SDA | GPIO4 | **35** | high (LOLIN "SDA") |
| D5 | SPI SCK | GPIO14 | **12** | high (LOLIN "SCK" = reference W5500 SCK) |
| D6 | SPI MISO | GPIO12 | **13** | high (LOLIN "MISO") |
| D7 | SPI MOSI | GPIO13 | **11** | high (LOLIN "MOSI") |
| D8 | SPI SS | GPIO15 | **10** | high (LOLIN "SS", variant `pins_arduino.h`) |
| D0 | IO (LED2) | GPIO16 | **4** | high (S3 Mini pin diagram, outer row) |
| D3 | IO (button) | GPIO0 | **18** | high (S3 Mini pin diagram, outer row) |
| D4 | IO (LED1) | GPIO2 | **16** | high (S3 Mini pin diagram, outer row) |
| A0 | ADC | A0 | **2** | high (S3 Mini pin diagram, outer row) |
| RST | reset | RST | EN | high (S3 Mini pin diagram) |

All rows confirmed against the official LOLIN S3 Mini pin diagram
(`s3_mini_v1.0.0_4_16x9.jpg`, wemos.cc): the **outer** pin row is the
D1-mini-compatible footprint, the inner row carries extra S3 GPIOs. Also
cross-checked against the Arduino core variant
(`variants/lolin_s3_mini/pins_arduino.h`).

---

## 2. Original OTGW: what the socket actually drives

From dev `boards.h` (`BOARD_NODOSHOP_ESP8266`) + the hole each uses:

| Original OTGW signal | D1-mini hole | ESP8266 GPIO | → S3 Mini GPIO (combo, PIC mode) |
|---|---|---|---|
| PIC reset (`PIN_PIC_RST`) | D5 | 14 | **12** |
| PIC serial RX (`PIN_PIC_RX`) | RX | 3 | **44** |
| PIC serial TX (`PIN_PIC_TX`) | TX | 1 | **43** |
| I2C SCL (watchdog 0x26 + OLED) | D1 | 5 | **36** |
| I2C SDA | D2 | 4 | **35** |
| Button | D3 | 0 | **18** (= OTGW32 I2C SDA: needs runtime gating if wired) |
| LED1 | D4 | 2 | **16** (= OTGW32 W5500 RST: needs runtime gating if wired) |
| LED2 | D0 | 16 | **4** (= OTGW32 1-Wire: needs runtime gating if wired) |

> Note: the Original OTGW PCB also carries the external **0x26 I2C watchdog** on the
> I2C bus. The ESP32 Task Watchdog is the primary watchdog; the combo also
> feeds the 0x26 chip unconditionally (`HAS_PIC_WATCHDOG=1`). On an OTGW32 that
> feed is a harmless no-op, because the chip is absent.

---

## 3. OTGW32: ESP32-S3 native, OTDirect

From `boards.h` (`BOARD_NODOSHOP_ESP32`). This is NOT a D1-mini footprint; it is
the OTGW32 board. The combo uses these in **OTDirect mode**.

| OTGW32 signal | S3 GPIO |
|---|---|
| OT master IN / OUT | 21 / 1 |
| OT slave IN / OUT | 6 / 7 |
| I2C SCL / SDA (OLED) | 17 / 18 |
| W5500 SPI SCK/MISO/MOSI | 12 / 13 / 11 |
| W5500 CS / INT / RST | 14 / 15 / 16 |
| 1-Wire (Dallas) | 4 |
| Step-up enable | 10 |
| Bypass relay | 47 |
| LED1 / LED2 / LED_GREEN | 2 / 8 / 48 |
| Boot / Config button | 0 / 9 |

---

## 4. Resulting combo pin map (boards.h `BOARD_NODOSHOP_ESP32_COMBO`)

The combo = OTGW32 base map **+** the PIC delta. Both subsystems' pins are
compiled in; **runtime detection** (`state.hw.eMode`) decides which is active,
so a GPIO shared between the two maps (e.g. **12** = W5500-SCK in OTDirect mode
*and* PIC-reset in PIC mode) has exactly one live owner per boot.

| Combo macro | Value (S3 GPIO) | Used in mode | From |
|---|---|---|---|
| `PIN_PIC_RST` | **12** | PIC | D5 hole |
| `PIN_PIC_RX` | **44** | PIC | RX hole |
| `PIN_PIC_TX` | **43** | PIC | TX hole |
| `PIN_PIC_I2C_SCL` | **36** | PIC | D1 hole |
| `PIN_PIC_I2C_SDA` | **35** | PIC | D2 hole |
| `PIN_I2C_SCL` / `PIN_I2C_SDA` | 17 / 18 | OTDirect | reference hwdef |
| `PIN_OT_MASTER_IN/OUT` | 21 / 1 | OTDirect | reference hwdef |
| `PIN_OT_SLAVE_IN/OUT` | 6 / 7 | OTDirect | reference hwdef |
| W5500 SPI (CS/INT/RST/SCK/MISO/MOSI) | 14/15/16/12/13/11 | OTDirect | reference hwdef |

### Conflict check (PIC mode pins vs OTGW32 map)
PIC-mode pins 12/43/44/35/36 vs OTGW32 pins {0,1,2,4,6,7,8,9,10,11,13,14,15,16,
17,18,21,47,48}:
- **12** overlaps W5500-SCK: intentional, runtime-gated (different owner per mode).
- **43, 44, 35, 36** do not overlap the OTGW32 map: distinct GPIOs, no contention.

---

## 5. Verification

The combo prints its detection result on USB at boot:

```
[combo] detect: eMode=1 picEnabled=1 boardMode=1 pro=0 (RST=12 RX=44 TX=43 I2C=35/36)
```

- `picEnabled=1, eMode=1` → PIC found on these pins (Original OTGW mode). Correct.
- `picEnabled=0, eMode=2` → PIC not found → either a pin is still wrong or the
  PIC wiring differs; re-check against this table.

What USB shows, from 2.0.2 (ADR-389):

- the text of the boot ROM and the bootloader;
- the line above, and a line that starts with `[oled]` when a display answers on the pins of the OTGW32 before the board is known;
- errors of the ESP-IDF libraries, in the form `E (1234) wifi: ...`;
- the text of a crash or of the task watchdog.

Error lines of the Arduino core, in the form `[  1234][E][Wire.cpp:...] ...`, are no longer in the firmware. Older versions
print them. The log of the firmware itself is on telnet, not on USB.


## 6. Pin defaults and electrical claims

A pin default or an electrical claim stays unconfirmed, and the default stays unset, until the hardware owner states it in his own words with the voltage limits. The commit that sets it cites the link to his message. A pin default ships in a beta only when that beta's notes carry its electrical limits.

The claims about the OTGW32 that the documents carry today, and where each one comes from (read from the notes of TASK-3120 and TASK-3115 on 2026-12-02; the code lines were checked in the same pass). A claim whose message link is not recorded is marked as such: it stays a claim of the hardware owner until the link is added.

| Claim | Source | Link to the owner's message |
|---|---|---|
| The W5500 Ethernet chip uses SPI on GPIO 11, 12, 13, 14 and 15 | the hardware owner, #beta-testing, 2026-11-27 | 1575787624054919179 |
| The 1-wire line (Dallas sensors) is on GPIO 4; the Dallas pin default on an OTGW32 is 4 | the same message ("1-Wire is connected to GPIO 4"); `PIN_1WIRE` in `src/libraries/Platform/src/boards.h` | 1575787624054919179 |
| Terminal block J4 is not fitted at the factory; terminal 1 is nearest the reset button | the hardware owner, #beta-testing, 2026-11-27 | 1575791889997635705 |
| Terminals 1 and 2 are the OpenTherm boiler lines, terminals 3 and 4 the thermostat lines | the hardware owner, #beta-testing, 2026-11-27 | 1575792251446108192 |
| Terminal 5 (DI) is on GPIO 5 through a 330 ohm series resistor, with a 3.3 k pull-up and a 470 pF capacitor to ground; the S0 pin default on an OTGW32 is 5 | the hardware owner's corrected answer, recorded in the notes of TASK-3120 | not recorded in the task notes |
| The DI pad (GPIO 5) and the 1-wire pad (GPIO 4) are 3.3 V inputs and are not 5 V tolerant | "reported by the board's hardware owner" (the 3.3 V warning in this file and the manual) | not recorded in the task notes |

Open: the three links marked "not recorded" belong with the owner of TASK-3120 and the commit that set the S0 default (`af250d5b8`); counting S0 pulses on the DI pad is untested (the manual says so).
