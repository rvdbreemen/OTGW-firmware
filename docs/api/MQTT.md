# OTGW-firmware MQTT Topic Documentation

This document describes all MQTT topics published and subscribed to by the OTGW-firmware.

> **Breaking change in 2.0.0 (MQTT consumers please read):** three OT-bus presence values (`boiler_connected`, `thermostat_connected`, `otgw_connected`) have moved out of the hardware-specific `otgw-pic/` and `otgw-otdirect/` subtrees into the generic `OTGW/value/<uniqueId>/` namespace. The `otgw-otdirect/ot_online` topic has been retired; the same concept now lives under `otgw_connected`. The firmware self-heals retained payloads on the deprecated topics at first MQTT reconnect. Home Assistant users do not need to do anything; custom consumers should update their topic patterns. See [OT-bus state (generic, since 2.0.0)](#ot-bus-state-generic-since-200) and [Migration from 1.4.x / pre-release 2.0.0 (OT-bus state topics)](#migration-from-14x--pre-release-200-ot-bus-state-topics). Background: ADR-084.
>
> **Breaking change in 2.0.0 (binary_sensor topic labels):** 37 OT-spec-derived binary_sensor topic labels have been replaced with HA-core-style self-describing aliases (`dhw_present` → `supports_hot_water`, etc.). The two name sets are mutually exclusive; setting `mqttuselegacyottopics = true` switches back to the legacy labels. The firmware drains the retained payloads of the *other* name set on toggle (cleanup state persisted to `/mqtt_topic_cleanup.bin` to survive power loss mid-drain). Background: ADR-105 (superseded) → ADR-106.
>
> **Discovery in 2.0.0 is JIT by default (ADR-100).** The boot-time bulk publish is gone. At MQTT start only the non-OT set is queued: climate (ID 0), the outside-temperature number (ID 27) and pseudo-IDs 241 to 255. Any other OT MsgID is queued when a valid frame for it arrives and its config is not yet marked published; the discovery drip publishes the config on a later tick. A manual force and the daily re-announce (ADR-170, Proposed; on by default) queue every ID that has a discovery table entry, seen on the bus or not. When the gateway reconnects after more than 5 minutes offline (`MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS`), a broker-restart heuristic clears the discovery state, re-queues the non-OT set and resets the value trackers. A Home Assistant restart (`homeassistant/status` goes `offline`, then `online`) re-publishes values, not discovery (ADR-174). See [Discovery Lifecycle](#discovery-lifecycle).
>
> **Flat per-value topics are policy (ADR-101).** The firmware never publishes aggregated JSON value payloads. Each value lives on its own topic with a scalar payload. HA discovery configs are the only JSON publishes, as required by the discovery protocol. Do not propose OT-Thing-style nested-JSON shims.

## Overview

The OTGW-firmware uses MQTT as its primary integration method with Home Assistant and other home automation systems. It publishes OpenTherm data, device status, and sensor readings, and subscribes to command topics for controlling the OpenTherm Gateway.

## Topic Structure

### Namespace Convention

All MQTT topics follow a namespace convention based on user-configurable settings:

- **Publish namespace**: `{TopTopic}/value/{UniqueId}/`
- **Subscribe namespace**: `{TopTopic}/set/{UniqueId}/`
- **Last Will and Testament**: published to the publish namespace root

Where:

- `{TopTopic}` = `settings.mqtt.sTopTopic` (default: `OTGW`)
- `{UniqueId}` = `settings.mqtt.sUniqueid` (default: `otgw-{MAC_ADDRESS}`)

**Example** with defaults:

- Publish: `OTGW/value/otgw-AABBCCDDEEFF/boilertemperature`
- Subscribe: `OTGW/set/otgw-AABBCCDDEEFF/setpoint`

### Connection Lifecycle

On MQTT connect:

1. **Birth message**: Publishes `"online"` to the publish namespace root (retained)
2. **Last Will**: Configured to publish `"offline"` to the publish namespace root (retained) when the connection drops
3. **Republish after a long outage**: only when the gateway was disconnected for more than 5 minutes. It resets the value trackers (`requestMQTTRepublishAll()`), clears the discovery done and pending state, and re-queues the non-OT discovery set. The connect handler skips this step after a shorter outage and on the first connect after boot. When the firmware's WiFi state machine has to reconnect, it restarts MQTT through `startMQTT()`, which resets the discovery state whatever the outage length (see [Discovery Modes](#discovery-modes)).
4. **Subscribes** to `{TopTopic}/set/{UniqueId}/#` for incoming commands
5. **Subscribes** to `homeassistant/status` for Home Assistant lifecycle detection
6. **Publishes** version info, state information, and cached PIC settings

---

## Published Topics

All published topics are under the publish namespace `{TopTopic}/value/{UniqueId}/` unless otherwise noted. Topics are published with `retain = true` by default.

### Firmware & Device Information

Published at startup, on MQTT (re)connect, and every 5 minutes.

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `otgw-firmware/version` | `"2.0.0-alpha.492+abc1234"` | Firmware version string. Retained, so a client that subscribes later (for example Homey at pairing) gets it at once |
| `otgw-firmware/reboot_count` | `"42"` | Number of reboots since first boot |
| `otgw-firmware/reboot_reason` | `"Software/System restart"` | Last reboot reason |
| `otgw-firmware/uptime` | `"12345"` | Uptime in seconds (not retained) |
| `otgw-firmware/hardware_type` | `"otgw-original"` / `"otgw32"` / `"diyless-s3mini"` (ADR-357) | Static hardware type (board class), compile-time. Use this for codepath/UI selection instead of `otgw-pic/picavailable` (ADR-113). Future: `"ot-thing"`. Retained. |
| `otgw-firmware/board` | `"esp8266"` / `"esp32s3"` | Hardware board identifier |
| `otgw-firmware/hardware_mode` | `"pic"` / `"otdirect"` | Active hardware mode |
| `otgw-firmware/network_mode` | `"wifi"` / `"ethernet"` / `"ap"` | Active network mode |
| `otgw-firmware/error` | `"LittleFS mount failed..."` | Error messages (not retained, only when applicable) |
| `otgw-firmware/command_dropped` | `"TT=22.0"` | A command the PIC did not confirm after 5 tries, or a command an OTGW32 OT-Direct refused when it ran, published once per drop (not retained). A command the PIC refuses with an error code is published at once with the code appended, for example `"ZZ=1 (NG)"` or `"PR=Q (BV)"`, and is not retried. Includes the gateway's own `PR=` readouts. Home Assistant sensor "Last Dropped Command". |
| `otgw-firmware/boiler/unsupported_msgids` | `"14W,24R,26R"` | MsgIDs the boiler answered with Unknown-DataID: `<id>R` for a read, `<id>W` for a write (retained; republished at every connect, also empty) |
| `otgw-firmware/boiler/supported_msgids` | `"0R,3R,5R,25R,1W,16W"` | MsgIDs the boiler acknowledged (read ack `<id>R`, write ack `<id>W`); the `blAR`/`blAW` columns of `GET /api/v2/otgw/ot-support`. Retained, updated within a minute of a new MsgID and republished at every MQTT connect; published once at least one MsgID is known, never as an empty list |
| `otgw-firmware/thermostat/sent_msgids` | `"0R,3R,17R,1W,16W,24W"` | MsgIDs the thermostat sent as read (`<id>R`) or write (`<id>W`); the `tsR`/`tsW` columns of `GET /api/v2/otgw/ot-support`. Retained, same update rule as `supported_msgids` |
| `otgw-firmware/thermostat/override_refused` | `"true"` / `"false"` | Observed behaviour: does the thermostat follow a `TT=`/`TC=` override? `false` = its own MsgID 16 setpoint came within 0.25 C of the value sent; `true` = it still differed 300 s after the command (the PIC drops the override after about 3 minutes). Every `TT=`/`TC=` counts, SAT's own push too, also with SAT off; `TT=0`/`TC=0` cancels and judges nothing; an override equal to the thermostat's own setpoint is not judged. Retained, published only after the first judgement (before that the topic is absent, not `false`). Only a command the gateway accepted counts (queued or sent); one that was dropped is not judged. After a `true`, a thermostat dial turned to the value last sent flips the verdict to `false` (it did follow, this time). Not persisted over a restart. A gateway reset also clears the override and can read as `true` inside the 300 s window; this is what the gateway saw, not what the thermostat supports. Same publish and reconnect path as `sent_msgids` |
| `otgw-firmware/command_retry_exceeded` | `"ON"` / `"OFF"` | `ON` after a dropped command, `OFF` again after the next confirmed command on a PIC or an accepted OTGW32 command that is not a `PR=` readout or a SAT `PM=` message (retained; republished as `OFF` after a reboot). Home Assistant binary sensor "Command Dropped". The total count is `cmd_dropped` in `/api/v2/device/info`. A drop while MQTT is disconnected is not published afterwards. |

Commands go through a queue on PIC boards. A new command replaces one with the same two-letter code that is still waiting (so `TT=20` followed by `TT=21` sends only `TT=21`), except `TP=` commands: each `TP=` is queued behind the others. Commands from MQTT and most internal ones are always queued, never replaced. A command the PIC does not confirm after 5 tries is dropped and reported on `otgw-firmware/command_dropped`. A command the PIC refuses (error code `NG`, `SE`, `BV`, `OR`, `NS`, `NF` or `OE`) is removed at once and reported there with the code, for example `ZZ=1 (NG)`; a refusal never sets `command_retry_exceeded` to `OFF`. OT-Direct boards (OTGW32) run commands from another task on the loop task; a command OT-Direct refuses when it runs (for example a full queue to the boiler or a validation error) is dropped and reported on `otgw-firmware/command_dropped` and counted in `cmd_dropped`, as on a PIC board; a ring that is full on arrival is reported too.

### OT-bus state (generic, since 2.0.0)

Published at startup, on MQTT (re)connect, and whenever the values change. These three topics describe what the OTGW-firmware observes on the OpenTherm bus, independent of whether the hardware uses the PIC coprocessor or the native OTDirect driver. Before 2.0.0 these values lived under `otgw-pic/` or `otgw-otdirect/`; see the [migration section](#migration-from-14x--pre-release-200-ot-bus-state-topics) for details.

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `boiler_connected` | `"ON"` / `"OFF"` | A boiler is visible on the OpenTherm bus (frames received from the slave side). |
| `thermostat_connected` | `"ON"` / `"OFF"` | A thermostat is visible on the OpenTherm bus (frames received from the master side). |
| `otgw_connected` | `"ON"` / `"OFF"` | The OpenTherm bus is active (the firmware is exchanging frames). This topic replaces the former `otgw-otdirect/ot_online` and mirrors the former `otgw-pic/otgw_connected`. |

Payloads are **not** retained: these three values reflect live OpenTherm-bus state, and broker-side liveness is carried separately by the retained birth/LWT availability at the publish-namespace root (ADR-102). Published as `OTGW/value/<uniqueId>/<topic>` using the configured `TopTopic` and `UniqueId` (see [Namespace Convention](#namespace-convention)).

### PIC Gateway Information

Published at startup, on MQTT (re)connect, and every 5 minutes.

Note: the OT-bus presence values (`boiler_connected`, `thermostat_connected`, `otgw_connected`) were previously listed here. Since 2.0.0 they are published under the generic namespace; see [OT-bus state (generic, since 2.0.0)](#ot-bus-state-generic-since-200) and the [migration section](#migration-from-14x--pre-release-200-ot-bus-state-topics).

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `otgw-pic/version` | `"5.4"` | PIC firmware version |
| `otgw-pic/deviceid` | `"gateway"` | PIC device ID |
| `otgw-pic/firmwaretype` | `"gateway"` | PIC firmware type (gateway/interface/diagnose) |
| `otgw-pic/gateway_mode` | `"ON"` / `"OFF"` | Gateway mode (ON) vs monitor mode (OFF) |

### PIC Settings

Published retained: on change (the PR= answer) and on every MQTT connect. Only fields that have been queried (non-empty) are published. They are no longer republished every 5 minutes; after the PIC is removed the retained values stay on the broker until cleared (for example `mosquitto_pub -r -n -t <topic>`).

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `otgw-pic/settings/setpoint_override` | `"N"`, `"T20.50"`, `"c19.00"`, `"n"` | Remote room setpoint override (`PR=O`, only `TT=`/`TC=`): `N` none, `T`/`C` temporary/constant and the setpoint, lowercase `t`/`c` while the thermostat has not accepted it yet, `n` while a clear is pending. A `CS=` flow setpoint override is not part of it |
| `otgw-pic/settings/setback` | `"15.00"` | Setback temperature |
| `otgw-pic/settings/dhw_override` | `""` | DHW override state |
| `otgw-pic/settings/gpio` | `"0/1"` | GPIO pin configuration |
| `otgw-pic/settings/gpio_states` | `"0/0"` | GPIO pin states |
| `otgw-pic/settings/led` | `"FXOMPC"` | LED A-F function letters (`PR=L`; `FXOMPC` is the PIC default) |
| `otgw-pic/settings/tweaks` | `"1/1/1/1"` | Tweak flags |
| `otgw-pic/settings/temp_sensor` | `"O"` / `"R"` | Function of the temperature sensor on the PIC (`PR=D`: outside or return water). Not a temperature; the reading is `otgw-pic/temperature_reading` below |
| `otgw-pic/settings/smart_power` | `"Low power"` / `"Medium power"` / `"High power"` | Smart Power level towards the thermostat (`PR=P`) |
| `otgw-pic/settings/thermostat_detect` | `"D"` | Thermostat model (`PR=R`): `D` auto-detect, `S` standard, `R` Remeha (detected), `C` Celcia 20, `I` iSense |
| `otgw-pic/settings/builddate` | `"17:52 12-03-2023"` | PIC firmware build time (`PR=B`, `HH:MM DD-MM-YYYY`) |
| `otgw-pic/settings/clock_mhz` | `"4 MHz"` | PIC clock speed (`PR=C`) |
| `otgw-pic/settings/reset_cause` | `"Power-on"` | Last PIC reset cause. An answer that is not plain text (after a PIC firmware update the PIC can answer with the byte `0xFF`) is published as hex, for example `"0xFF"` |
| `otgw-pic/settings/standalone_interval` | `"0"` | Standalone mode interval |
| `otgw-pic/settings/voltage_ref` | `"3.3"` | Voltage reference |

### PIC temperature sensor (Original OTGW with PIC, opt-in)

The PIC can carry its own temperature sensor. With the setting **PIC temperature sensor** on (off by default; `pictempsensor` in the REST settings, `PICtempsensor` in `settings.ini`) the gateway reads it with `PR=E` every 3 minutes and publishes each valid reading. A PIC without a sensor answers `-`; then nothing is published and Home Assistant gets no entity. OT-Direct boards have no PIC and never publish it. When the sensor's function is return water (`PR=D` answers `R`), the once-a-minute return water readout already asks `PR=E` and its replies serve both.

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `otgw-pic/temperature_reading` | `"19.19"` | Temperature of the sensor on the PIC in °C. Home Assistant: sensor `PIC_Temperature_Reading` (temperature, °C) on the Sensors device, announced with the first valid reading |

### OT Direct (OTGW32)

Published at startup, on MQTT (re)connect, and every 5 minutes. Only present in OTGW32 builds (`HAS_DIRECT_OT=1`). On standard ESP8266+PIC hardware, only `otgw-otdirect/available` is published with value `"OFF"`.

Note: the OT-bus presence values (`boiler_connected`, `thermostat_connected`) and the former `ot_online` topic were previously listed here. Since 2.0.0 these values are published under the generic namespace; `ot_online` has been retired in favour of `otgw_connected`. See [OT-bus state (generic, since 2.0.0)](#ot-bus-state-generic-since-200) and the [migration section](#migration-from-14x--pre-release-200-ot-bus-state-topics).

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `otgw-otdirect/available` | `"ON"` / `"OFF"` | Whether OT-direct hardware is present and enabled |
| `otgw-otdirect/mode` | `"gateway"` / `"monitor"` / `"bypass"` / `"master"` / `"loopback"` | Current operating mode of the OT-direct engine |
| `otgw-otdirect/bypass` | `"ON"` / `"OFF"` | Whether the bypass relay is active |
| `otgw-otdirect/monitor_mode` | `"ON"` / `"OFF"` | Whether transparent pass-through mode is active |
| `otgw-otdirect/master_mode` | `"ON"` / `"OFF"` | Whether OTGW32 is acting as sole OT master |
| `otgw-otdirect/stepup` | `"ON"` / `"OFF"` | Whether the 24V step-up converter is active |
| `otgw-otdirect/schedule_active` | `"11"` | Number of OT polling schedule entries currently active |
| `otgw-otdirect/schedule_disabled` | `"1"` | Number of schedule entries disabled because boiler returned UNKNOWN_DATA_ID |
| `otgw-otdirect/overrides_active` | `"2"` | Number of active write-override slots, plus 1 while a `TT=`/`TC=` remote override is active |

These topics are only published when `isOTDirectEnabled()` returns true. Topics prefixed `otgw-otdirect/` are skipped during MQTT discovery replay when OT-direct is not enabled.

### OpenTherm Status Flags (Message ID 0)

Published when status flag values change. Individual bits are published as `"ON"` / `"OFF"`.

#### Master Status (Thermostat to Boiler)

| Topic | Description |
| ----- | ----------- |
| `status_master` | Full master status as text string |
| `chenable` | Central heating enable |
| `dhwenable` | DHW enable |
| `coolingenable` | Cooling enable |
| `otc_active` | Outside temperature compensation active |
| `ch2enable` | Central heating 2 enable |
| `summerwintermode` | Summer/winter mode |
| `dhwblockingenable` | DHW blocking enable |

#### Slave Status (Boiler to Thermostat)

| Topic | Description |
| ----- | ----------- |
| `status_slave` | Full slave status as text string |
| `faultindicator` | Fault indicator |
| `chmodus` | Central heating active |
| `dhwmode` | DHW active |
| `flamestatus` | Flame status |
| `coolingactive` | Cooling active |
| `ch2modus` | CH2 active |
| `diagnosticindicator` | Diagnostic indicator |

### OpenTherm ASF Flags (Message ID 5)

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `ASF_flags` | `"00000000"` | Application-specific fault flags (binary) |
| `OEMFaultCode` | `"0"` | OEM fault code |
| `service_request` | `"ON"` / `"OFF"` | Service request flag |
| `lockout_reset` | `"ON"` / `"OFF"` | Lockout reset flag |
| `low_water_pressure` | `"ON"` / `"OFF"` | Low water pressure flag |
| `gas_flame_fault` | `"ON"` / `"OFF"` | Gas/flame fault flag |
| `air_pressure_fault` | `"ON"` / `"OFF"` | Air pressure fault flag |
| `water_over_temperature` | `"ON"` / `"OFF"` | Water over-temperature flag |

### OpenTherm Configuration (Message IDs 3, 70, 74)

#### Slave Configuration (Boiler, ID 3)

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `slave_configuration` | `"00000001"` | Slave configuration flags (binary) |
| `slave_memberid_code` | `"0"` | Slave member ID code |
| `dhw_present` | `"ON"` / `"OFF"` | DHW present |
| `control_type` (legacy: `control_type_modulation`) | `"ON"` / `"OFF"` | Control type: `ON` = on/off control, `OFF` = modulating |
| `cooling_config` | `"ON"` / `"OFF"` | Cooling configuration |
| `dhw_config` | `"ON"` / `"OFF"` | DHW configuration |
| `supports_pump_control` | `"ON"` / `"OFF"` | `ON` = the boiler allows the master low-off and pump control function (bit 4 is 0) |
| `master_low_off_pump_control_function` (legacy) | `"ON"` / `"OFF"` | Bit 4 itself: `ON` = not allowed |
| `ch2_present` | `"ON"` / `"OFF"` | CH2 present |
| `supports_remote_water_filling` | `"ON"` / `"OFF"` | Remote water filling function: `ON` = available or unknown (bit 6 is 0), `OFF` = not available. A boiler with OpenTherm 2.2 or older cannot tell, so `ON` proves nothing there. Before 2.0.0-beta.981 this topic was `supports_remote_reset`, with `ON` = not available |
| `remote_water_filling_function` (legacy) | `"ON"` / `"OFF"` | Bit 6 itself: `ON` = not available |
| `heat_cool_mode_control` | `"ON"` / `"OFF"` | Heat/cool mode control |

#### Master Configuration (Thermostat, ID 70)

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `master_configuration` | `"00000000"` | Master configuration flags (binary) |
| `master_configuration_smart_power` | `"ON"` / `"OFF"` | Smart power |
| `master_memberid_code` | `"0"` | Master member ID code |

#### VH Configuration (Ventilation/Heat-recovery, ID 74)

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `vh_configuration` | `"00000000"` | VH configuration flags (binary) |
| `vh_configuration_system_type` | `"ON"` / `"OFF"` | System type |
| `vh_configuration_bypass` | `"ON"` / `"OFF"` | Bypass |
| `vh_configuration_speed_control` | `"ON"` / `"OFF"` | Speed control |
| `vh_memberid_code` | `"0"` | VH member ID code |

### OpenTherm Numeric Values

Published when OpenTherm messages are received. The topic name matches the OpenTherm message label. Common topics include:

| Topic | Unit | Description |
| ----- | ---- | ----------- |
| `controlsetpoint` | C | Control setpoint (CH water temp target) |
| `roomsetpoint` | C | Room setpoint |
| `roomtemperature` | C | Current room temperature |
| `relmodlvl` | % | Relative modulation level, as the boiler sends it. Some boilers also send a value outside 0 to 100 (seen: -100, 105 and 126); that is not a modulation but means unknown (TASK-4074) |
| `maxrelmodlvl` | % | Max relative modulation level setting |
| `boilertemperature` | C | Boiler water temperature |
| `returnwatertemperature` | C | Return water temperature |
| `dhwtemperature` | C | DHW temperature |
| `dhwsetpoint` | C | DHW setpoint |
| `maxchwatersetpoint` | C | Max CH water setpoint |
| `outsidetemperature` | C | Outside temperature |
| `chwaterpressure` | bar | CH water pressure |
| `oemdiagnosticcode` | - | OEM diagnostic code |
| `controlsetpoint2` | C | Control setpoint for CH2 |
| `roomsetpoint2` | C | Room setpoint for CH2 |
| `dhw_flowrate` | L/min | DHW flow rate |
| `exhaust_temperature` | C | Exhaust temperature |
| `boiler_fan_speed` | rpm | Boiler fan speed |
| `electrical_current_burner_flame` | uA | Burner flame current |
| `dhwboundaries` | C | DHW boundaries |
| `maxchboundaries` | C | Max CH boundaries |
| `otc_hc_ratio_ub_lb` | - | OTC HC ratio upper/lower bound |

The exact set of published topics depends on which OpenTherm message IDs the thermostat and boiler exchange. Any valid OT message ID (0-127) with a defined label will generate a corresponding MQTT topic.

### Remote Boiler Parameters (Message ID 6)

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `RBP_flags_transfer_enable` | `"00000000"` | Transfer enable flags (binary) |
| `RBP_flags_read_write` | `"00000000"` | Read/write flags (binary) |
| `rbp_dhw_setpoint` | `"ON"` / `"OFF"` | DHW setpoint transfer enabled |
| `rbp_max_ch_setpoint` | `"ON"` / `"OFF"` | Max CH setpoint transfer enabled |
| `rbp_rw_dhw_setpoint` | `"ON"` / `"OFF"` | DHW setpoint read/write |
| `rbp_rw_max_ch_setpoint` | `"ON"` / `"OFF"` | Max CH setpoint read/write |

### Remote Override (Message ID 100)

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `remote_override_function` | `"00000000"` | Remote override flags (binary) |
| `remote_override_manual_change_priority` | `"ON"` / `"OFF"` | Manual change priority |
| `remote_override_program_change_priority` | `"ON"` / `"OFF"` | Program change priority |

### VH Status Flags (Message IDs 70, 71)

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `status_vh_master` | text | VH master status text |
| `status_vh_slave` | text | VH slave status text |

### VH Transfer/RW Flags (Message ID 73)

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `vh_transfer_enable_nominal_ventilation_value` | `"ON"` / `"OFF"` | Nominal ventilation transfer enabled |
| `vh_rw_nominal_ventilation_value` | `"ON"` / `"OFF"` | Nominal ventilation read/write |

### Solar Storage (Message IDs 101, 102, 103)

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `solar_storage_slave_configuration` | `"00000000"` | Solar configuration (binary) |
| `solar_storage_slave_memberid_code` | `"0"` | Solar member ID |
| `solar_storage_system_type` | `"ON"` / `"OFF"` | System type |
| `solar_storage_master_mode` | `"0"` | Master solar mode |
| `solar_storage_slave_fault_indicator` | `"ON"` / `"OFF"` | Solar fault indicator |
| `solar_storage_mode_status` | `"0"` | Solar mode status |
| `solar_storage_slave_status` | `"0"` | Solar slave status |

### SAT (Smart Autotune Thermostat)

Topics are under the standard publish namespace when SAT is enabled. This section is the complete topic inventory; the SAT Home Assistant entities are in [SAT Discovery Entities](#sat-discovery-entities).

#### Publish semantics (ADR-111, since 2.0.0-alpha.72)

SAT topics no longer publish on every control cycle. Each topic under `sat/*` uses **on-change + jittered heartbeat** semantics:

1. **First-seen**: published immediately at first evaluation (boot or first SAT enable).
2. **On-change**: published when the value differs from the last-published value by more than a per-field tolerance (float fields) or strictly (bool/int/string fields). See tolerance table below.
3. **Jittered heartbeat**: each topic independently schedules a heartbeat at a random time in the `[7 min, 11 min]` window after its last publish. This keeps non-retained topics alive in Home Assistant without a synchronised burst.
4. **Boot-scatter**: the first heartbeat after boot is scheduled at a random point in `[0, 11 min]` per topic, so the post-boot wave is spread across the full 11-minute window.

**Maximum observation delay:** 11 minutes in the worst case (silent value, first heartbeat not yet due). Retained topics recover immediately from broker memory on reconnect; non-retained topics re-appear within 11 minutes.

**MQTT reconnect:** most SAT shadows are **not** reset on reconnect. Retained topics are already present on the broker. Non-retained topics re-publish within 11 minutes via the scheduled heartbeat. This is an intentional divergence from the OT publish contract (ADR-052), whose trackers are reset on a reconnect after more than 5 minutes offline. Exception: the full republish (`requestMQTTRepublishAll()`) also resets the core-state shadows (`satRepublishCoreState()`, TASK-1284), so `sat/enabled`, `sat/active`, `sat/safety_tripped`, `sat/fallback_active`, `sat/push_refused`, `sat/sh_rejected`, `sat/pm25_no_slot`, `sat/cs_not_delivered`, `sat/room_temp_lost`, `sat/ot_link_lost`, `sat/outside_temp_missing`, `sat/external_temp_enable`, `sat/simulation_available`, `sat/mode`, `sat/control_mode`, `sat/preset`, `sat/climate_target` and `sat/climate_current` publish again on the next pass.

**While SAT is held back (TASK-3129):** the settings echoes (`sat/zone_count`, `sat/weather_lat`, `sat/weather_lon`, `sat/valve_offset`, the presets, the other retained `sat/*` settings) do not depend on SAT controlling the boiler. SAT is held back for the first 60 s after a boot, while the boiler has not answered for 30 s, and while no outside temperature younger than 1 h exists. In those states only the settings echo is published (47 distinct retained topics seen on the OTGW32 bench unit and 77 on an Original OTGW ESP32-S3 bench unit, 2026-12-04; nothing that comes from the control loop, so no `sat/setpoint`, `sat/pid_output`, `sat/error` or other run-time value with zeros or defaults), once after the boot silence (as soon as MQTT is connected; on the Original OTGW bench unit the first topic arrived 73 s after the boot and the echo was complete after about 90 s), and then only again: (1) after a change of a SAT setting, (2) after a full republish request, which happens when the broker was offline for more than 5 minutes (`MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS`) or when Home Assistant comes back online (the ADR-174 epoch bump in `satRepublishCoreState()`). A short reconnect (5 minutes or less) publishes nothing again, because the broker still holds the retained topics. It is not repeated on a timer. The values that need a control tick (`sat/setpoint`, `sat/pid_output`, `sat/error`, `sat/target` and the other run-time topics) appear after the first control tick, as before. While SAT is safety-tripped (`sat/safety_tripped` is on) no echo is published, because the control loop returns at the safety check before the echo step. Publishing the echo sends nothing to the boiler.

**Home Assistant restart:** the ADR-174 republish resets the OT trackers and the SAT core-state shadows listed above. The other SAT shadows keep their last-published state, so the other non-retained `sat/*` topics (the BLE values included) wait for their next change or heartbeat, up to 11 minutes.

**Exceptions to on-change + heartbeat:** the zone diagnostics `sat/zone/<n>/*` are published retained, on change, from one extra room and only for a zone that has received data, and when preset `"none"` restores the saved target, `sat/target` is published at once (retained) before the next regular pass.

**Float tolerance constants** (from `SATmqttPublish.h`):

| Constant | Value | Used for |
|---|---|---|
| `SAT_EPS_TEMP` | 0.05 °C | `setpoint`, `target`, `room_temp`, `outside_temp` |
| `SAT_EPS_TEMP_COARSE` | 0.1 °C | `heating_curve`, `pwm_switch_margin`, `max_setpoint`, `requested_setpoint` |
| `SAT_EPS_PID_OUTPUT` | 0.5 °C | `pid_output` (derivative jitter damping) |
| `SAT_EPS_PID_TERM` | 0.1 °C | `pid_p`, `pid_i`, `pid_d` |
| `SAT_EPS_ERROR` | 0.05 °C | `error`, `error_mean` |
| `SAT_EPS_KP` | 0.01 | `kp` |
| `SAT_EPS_KI` | 0.00001 | `ki` |
| `SAT_EPS_KD` | 0.1 | `kd` |
| `SAT_EPS_DERIVATIVE` | 0.0005 | `raw_derivative`, `thermal_coeff`, `thermal_drop_rate` |
| `SAT_EPS_FRACTION` | 0.005 | `duty_ratio`, `overshoot_fraction`, `pwm_duty`, `pressure_drop_rate`, `error_stddev` |
| `SAT_EPS_PRESSURE` | 0.02 bar | `pressure`, `ch_pressure` |
| `SAT_EPS_POWER` | 0.05 kW | `power` |
| `SAT_EPS_ENERGY` | 0.005 kWh | `energy_total` |
| `SAT_EPS_PV_W` | 25 W | PV topics |
| `SAT_EPS_DURATION` | 1.0 s | duration fields |

These thresholds are tunable; they are guideline-level under ADR-111 and may be adjusted based on field feedback without requiring a new ADR.

#### Core Control State

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/enabled` | `"true"` / `"false"` | yes | SAT enabled setting, i.e. the user's choice (matches the `sat/enabled` command). Published while SAT is disabled too. It stays `"false"` during an MQTT-loss takeover; `sat/fallback_active` shows that |
| `sat/mode` | `"off"` / `"continuous"` / `"pwm"` | yes | ACTUAL control mode; always `"off"` while SAT is disabled or tripped. A `sat/control_mode` command in that state only changes `sat/control_mode` |
| `sat/control_mode` | `"auto"` | yes | Always `"auto"`: the `sat/control_mode` command is ignored since this version (SAT chooses between continuous and PWM by itself; the command only writes a log line). `sat/mode` is the mode in use |
| `sat/preset` | `"none"` / `"away"` / `"eco"` / `"comfort"` / `"sleep"` / `"activity"` / `"home"` | yes | Active preset, same names as the `sat/preset` command (`"none"` = no preset) |
| `sat/fallback_active` | `"true"` / `"false"` | yes | SAT has taken over because MQTT was lost for more than 5 minutes (opt-in setting `SATmqttfallback`, default off; the takeover lives in state and never changes `sat/enabled` or the saved settings). In practice it reads `"false"` over MQTT: the takeover only runs while MQTT is down and is lifted before the first publish after reconnect. REST `GET /api/v2/sat/status` (`fallback_active`) shows it live |
| `sat/room_temp_lost` | `"true"` / `"false"` | yes | SAT sees no valid room temperature (no source, stale source, or a value outside -10 to 50 C). SAT keeps heating on the heating curve alone: P, I and D are 0, there is no trip and no time limit. Clears when a valid reading returns, and when SAT is switched off. REST `GET /api/v2/sat/status` (`room_temp_lost`) shows it live |
| `sat/ot_link_lost` | `"true"` / `"false"` | yes | SAT has seen no boiler reply for 30 s (any B frame counts, Data-Invalid replies included). On entering this state SAT sends once the same hand-back as a switch-off (`CS=0`, `CH=1`, `MM=T`) and then sends nothing to the boiler; SAT stays enabled. Clears, and SAT resumes by itself, on the first boiler reply. In PWM `sat/mode` stays `pwm` during the loss, with the cycle paused (TASK-3426). Not used in SAT simulation; on a PIC gateway in PS=1 summary mode the state is held as it is (no B lines to judge), on OT-Direct PS=1 is checked normally. Not checked without a command interface (no PIC, not OT-Direct): the interface safety trip applies there. Clears when SAT is switched off, without sending the hand-back again. Decided: the 30 s rule and Data-Invalid counting as a reply (maintainer, Q33 A), the automatic resume (Sergeant D, Q34 A, entry 79). REST `GET /api/v2/sat/status` (`ot_link_lost`) shows it live (TASK-1365) |
| `sat/no_ignition` | `"true"` / `"false"` | yes | CH asked (PWM ON phase, or CS above the cold cutoff) for 180 s with the flow below CS and no flame. Diagnostic only, no control action (TASK-1882). |
| `sat/heating_failure` | `"true"` / `"false"` | yes | SAT at the maximum (setpoint clamped or PWM at maximum duty) for 15 min and the room rose < 0.5 C. The 15 min restart in a tolerance-band pause (CH held off by the band), so a band pause is silent and its cooling never counts (Q-428a, entry 501); a PWM OFF phase does not restart them. Diagnostic only, no control action; slow houses can trigger it on a cold morning (TASK-1882). |
| `sat/outside_temp_missing` | `"true"` / `"false"` | yes | SAT has no valid outside temperature: none younger than 1 hour from the external sensor (MQTT/REST), the boiler (MsgID 27, live Read-Ack only, not the PS=1 summary; from beta.381 also the PIC's own Read-Ack to the thermostat with the `OT=` value, TASK-2040), the weather service, or the value saved with the PID state at the last restart. On entering this state SAT sends once the same hand-back as a switch-off (`CS=0`, `CH=1`, `MM=T`) and then sends nothing to the boiler; SAT stays enabled. Clears, and SAT resumes by itself, on the first pass with a valid outside temperature. Clears when SAT is switched off. Decided by Sergeant D (entries 56, 57, 126). REST `GET /api/v2/sat/status` (`outside_temp_missing`) shows it live (TASK-1390) |
| `sat/flow_temp_missing` | `"true"` / `"false"` | yes | The boiler's flow temperature (MsgID 25) is not fresh: the boiler answers Data-Invalid or Unknown-DataID, or no valid value arrived for 60 s. A boot where MsgID 25 never arrived counts only after 360 s from the boot. On entering this state SAT sends once the same hand-back as for a missing outside temperature (`CS=0`, `CH=1`, `MM=T`) and then sends nothing to the boiler; SAT stays enabled, and it keeps asking for the flow temperature: on a PIC board with its own `PM=25` request, on the OTGW32 in the place of a read that the thermostat repeats (ADR-383). Clears, and SAT resumes by itself, on the first pass with a fresh flow temperature: a paused PWM then continues after its off time, continuous mode resumes in continuous mode (ADR-333, ADR-338). While the boiler reports a fault there is no flow hand-back. Clears when SAT is switched off. REST `GET /api/v2/sat/status` (`flow_temp_missing`) shows it live |
| `sat/confirm_state` | `"off"` / `"inactive"` / `"waiting"` / `"ok"` / `"expired"` | yes | State of the confirmation timeout (ADR-439, setting `SATconfirmtimeout`). `off`: the timeout is 0. `inactive`: SAT is off for another reason, also during the takeover of `SATmqttfallback`. `waiting`: SAT was on when the gateway started and waits for the first confirmation; the boiler is handed back. `ok`: confirmed in time. `expired`: no confirmation came and SAT switched itself off; this stays, also after a restart, until SAT is switched on or the timeout goes to 0. The seconds that are left are only in the REST status (`confirm_remaining_s`). |
| `sat/stop_reason` | `"none"` / `"confirmation_missing"` | yes | Why SAT switched itself off; `none` when it did not (ADR-439). In the REST status that is an empty text. |
| `sat/simulation_available` | `"true"` / `"false"` | yes | `"false"` while a real boiler answers and simulation is off: enabling simulation is refused then (TASK-795). `"true"` otherwise, also while simulation is on, so it can always be switched off. Same rule as the web UI switch, which is disabled while REST `sim_available` is `false` and simulation is off. Published whether SAT is enabled or not. It is the second availability topic of the HA simulation switch (ADR-255, TASK-2014). Right after boot it reads `"true"` until the first boiler reply is seen |
| `sat/push_refused` | `"true"` / `"false"` | yes | Push setpoint (`SATpushsetpoint`) is on, a `TC=` was pushed, and the thermostat's own setpoint (MsgID 16) still differs from it by more than 0.25 C five minutes or more later: the thermostat refuses the remote setpoint and keeps its own value. Status only, SAT does not push again, also not when this thermostat was disconnected and comes back (TASK-3777). Clears on a new push, push off, SAT off, or when the thermostat setpoint matches. Integrations such as Homey can fall back to their own SAT-to-thermostat sync while it is `"true"`. REST `GET /api/v2/sat/status` (`push_refused`) shows it live |
| `sat/sh_rejected` | `"true"` / `"false"` | yes | The boiler refused the value of SAT's MsgID 57 write (`SH=`, the Max flow setpoint SAT sends): its answer was Data-Invalid. `"false"` while the answer is Write-Ack, Unknown-DataID (the boiler does not implement MsgID 57: not a problem, REST shows `"unsupported"`, TASK-3003) or not seen yet (no answer since SAT's last `SH=`; on a PIC board the answer only shows when the thermostat itself writes MsgID 57). Status only, SAT keeps sending `SH=` by its normal rules (on a change and once after a restart). Clears on the next `SH=`, a Write-Ack, or when SAT is switched off. Transient, never stored. REST `GET /api/v2/sat/status` (`sh_write`: `"unknown"`, `"accepted"`, `"rejected"`, `"unsupported"`) shows all four states. TASK-1412.13, Sergeant D entry 252 |
| `sat/pm25_no_slot` | `"true"` / `"false"` | yes | SAT needs the flow temperature and there is no thermostat request in whose place it can be asked. On the OTGW32 in gateway mode: no read of MsgID 25 went to the boiler for 120 s while SAT was on, and the boiler did not answer the last three with Unknown-DataID (ADR-383, ADR-422, TASK-3779). On a PIC board in gateway mode: the thermostat has not read the flow temperature (MsgID 25) for 300 s and the last valid flow sample is at least 20 s old, so SAT wants to ask for it with `PM=25`, but either the PIC showed no alternative slot in the last 120 s (no thermostat request it could replace, so a `PM=25` would never be answered) or SAT's last `PM=25` went unanswered (the PIC priority slot came free after 60 s without a boiler reply). Status only: SAT keeps trying while a slot shows. `"false"` when the thermostat reads MsgID 25 itself, the flow sample is fresh, SAT is off, PS=1, monitor mode, or MsgID 25 is marked unsupported. Transient, never stored. No HA discovery entity. REST `GET /api/v2/sat/status` shows it as `pm25_no_slot` with the counters `pm25_sent`, `pm25_answered`, `pm25_unanswered`, and `pm25_last_unanswered`: `true` when there was a slot but SAT's last `PM=25` got no answer (PIC board). TASK-1653, maintainer decision entry 276 The same status also counts SAT's own `PM=28` for a missing return temperature (MsgID 28 without a valid sample for 30 s, same slot rule, no topic of its own): `pm28_sent`, `pm28_answered`, `pm28_unanswered` (TASK-1759 part C, entry 296). |
| `sat/cs_not_delivered` | `"true"` / `"false"` | yes | PIC board in gateway mode only (not PS=1, not SAT simulation). SAT is active, its last `CH=` was 1 and its last `CS=` was 8 C or more, but no MsgID 1 frame went to the boiler (R) or came from it (B) for 120 s. The PIC acknowledges `CS=` on the serial link, but it puts the value only into a MsgID 1 write the thermostat sends; a thermostat that stops sending MsgID 1 leaves SAT with CH enable alone, and the boiler keeps the last setpoint it received. Once this has been true, the PWM pause (OFF phase) of this gateway sends `CH=0` with the calculated setpoint instead of `CS=10`, so that no 10 °C stays behind in the boiler; this ends with a restart, or when SAT is switched off or trips on a safety limit, and it is not done in SAT simulation. The stop at a boiler fault stays `CS=10` with `CH=0` (TASK-3945). `"false"` again with the next MsgID 1 frame, at `CH=0`, or when SAT is off. Each PWM ON phase gets its own 120 s. Transient, never stored. No HA discovery entity. REST `GET /api/v2/sat/status` shows it as `cs_not_delivered`; telnet and remote telemetry carry a `SATCSND state=<0/1> since=<s> cs=<C> seen=<0/1>` line (`seen=1`: the PWM pause sends the calculated setpoint) on each change and every 60 s while it holds. TASK-3601, GH 709 |
| `sat/active` | `"true"` / `"false"` | yes | Whether SAT controller is actively controlling; `"false"` while disabled or tripped |
| `sat/setpoint` | `"43.1"` | yes | Final flow temperature setpoint sent to boiler (°C). In a PWM pause this is 10, also when the calculated setpoint goes out instead (see `sat/cs_not_delivered`) |
| `sat/target` | `"21.0"` | yes | Target room temperature (°C) |
| `sat/climate_target` | `"21.0"` | yes | Target on the Home Assistant thermostat card: SAT's target while SAT is enabled, the thermostat setpoint (TrSet) while SAT is off (°C). Also published while SAT is off (TASK-1979) |
| `sat/climate_current` | `"20.8"` | yes | Room temperature on the thermostat card: the temperature SAT regulates on while SAT is enabled, the thermostat room temperature (Tr) while SAT is off (°C). Also published while SAT is off (TASK-1979) |
| `sat/heating_curve` | `"42.3"` | yes | Heating curve calculated value (°C) |
| `sat/pid_output` | `"43.1"` | yes | PID output = curve + P + I + D (°C) |
| `sat/pwm_switch_margin` | `"3.0"` | yes | The one overshoot margin (°C, 0.5-5.0, default 3.0). Continuous to PWM when flow - requested setpoint stays at or above this for 60 s; also the margin of the cycle class OVERSHOOT. A stored old default of 1.5 or 2.0 becomes 3.0 once; a value set by the user stays |
| `sat/requested_setpoint` | `"43.0"` | no | Requested flow setpoint including the solar offset, clamped to the minimum setpoint and `sat/max_setpoint` (°C) |
| `sat/max_setpoint` | `"62.0"` | yes | Maximum flow setpoint SAT works with (°C) (TASK-1373): the user's Max flow setpoint (`set/<node>/sat/max_setpoint`) cut into the boiler's MsgID 49 bounds (20 to 80 without them), at most 50 for underfloor, 40 for a heat pump and 65 (the old global ceiling). While the user has not chosen a value: 62 for radiators, 50 for underfloor, 40 for a heat pump. Before TASK-1373 this was the fixed 62 / 45 / 40 table |
| `sat/modulation_state` | `"OFF"` / `"HOT_WATER"` / `"PWM_OFF"` / `"COLD"` / `"ACTIVE"` | no | Modulation state. `"OFF"` while SAT is not active; `"COLD"` = flow temperature below 22 °C |
| `sat/pwm_state` | `"IDLE"` / `"ON"` / `"OFF"` | no | PWM phase; `"IDLE"` when the control mode is not PWM |
| `sat/current_modulation` | `"45"` | no | Modulation SAT sends (%): the value of `MM=`, 0 for a gas boiler in PWM, the configured maximum otherwise (since TASK-3143 SAT sends no `MM=T` in PWM) |
| `sat/sim/last_cmd` | command string | no | Last PIC / OT-Direct command that simulation mode kept off the bus. Published only while simulation is on |

#### PID Components

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/error` | `"0.50"` | no | PID error = target - room temp (°C) |
| `sat/pid_p` | `"0.82"` | no | Proportional term (°C) |
| `sat/pid_i` | `"0.03"` | no | Integral term (°C) |
| `sat/pid_d` | `"-0.04"` | no | Derivative term (°C) |
| `sat/pid_attributes` | JSON | no | PID attributes `{"error","proportional","integral","derivative"}` (°C, two decimals); republished when one of the four PID topics changes |
| `sat/raw_derivative` | `"-0.04"` | no | Raw (unfiltered) derivative term |
| `sat/kp` | `"29.6700"` | no | Current Kp gain (4 decimals) |
| `sat/ki` | `"0.003532"` | no | Current Ki gain (6 decimals) |
| `sat/kd` | `"9969.12"` | no | Current Kd gain (2 decimals): 336 x Kp |
| `sat/error_mean` | `"0.12"` | no | Mean PID error over the ring buffer (published regardless of the error-monitoring setting) |
| `sat/error_stddev` | `"0.34"` | no | Std deviation of PID error over ring buffer |

#### Temperature Sensors

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/room_temp` | `"20.8"` | no | Room temperature used by PID (°C) |
| `sat/room_source` | `"auto"` | yes | The primary room temperature source setting `SATroomsource`: `auto`, `thermostat`, `external`, `ble` or `areas` (TASK-3011). On the broker after every boot and reconnect |
| `sat/room_temp_source` | `"ble"` | yes | The source SAT used for `sat/room_temp` right now: `simulation`, `ble` (the pinned sensor), `areas`, `external`, `thermostat`, `estimate` (thermal fallback) or `none` (TASK-3015, ADR-293). Also a Home Assistant diagnostic sensor |
| `sat/outside_temp` | `"8.0"` | no | Outside temperature used by heating curve (°C) |
| `sat/outside_src` | `"weather"` | yes | Where `sat/outside_temp` came from right now: `sensor` (OpenTherm MsgID 27, an external push over MQTT or REST, or the outside simulation), `weather` (the weather service) or `none`. A value restored from flash after a restart reports `none`. A run-time topic: it is published with the other control values, not with the held-back settings echo, so while SAT is held back it keeps its last value (TASK-3254). The retained copy on the broker therefore lags in two cases: after a restart it still shows the value of the previous run until SAT passes its start-up gates (boot silence, OpenTherm link, restart step) and publishes for the first time (seen 6+ min on a bench unit, cause not established), and after the source is gone (for example the simulation is switched off) it stays until SAT runs again. `outside_src` in `GET /api/v2/sat/status` is always the live value |
| `sat/estimated_room` | `"20.5"` | no | Estimated room temp during sensor fallback (°C) |
| `sat/pre_custom_temperature` | `"20.5"` | no | Target saved when a preset was activated, restored by preset `"none"` (°C). Also set when window detection switches to the Activity preset from no preset (thermo-nova `climate.py:819`, `:619-620`). Kept over a reboot in `/sat/sat_preset.json` (TASK-1487). Published only when > 0 |
| `sat/pre_activity_temperature` | `"20.5"` | no | Target saved when window detection switched to the Activity preset (°C), restored when the window closes while Activity is still the preset. Choosing another preset during the switch clears it, and the close then keeps that preset (thermo-nova `climate.py:830-832`). Kept over a reboot (TASK-1487). Published only when > 0 |
| `sat/area/<n>` | `"21.3"` | no | Area temperature n (0-3) as used by multi-area averaging (°C). Published only while multi-area is on, for the first `SATmultiareacount` areas |

Removed in TASK-1282 (Sergeant D entry 114): the comfort adjust feature is gone, together with the topics `sat/comfort_offset`, `sat/comfort_adjust_enable`, `sat/comfort_humidity` and `sat/comfort_max_offset`, the command topics `sat/comfort_adjust`, `sat/comfort_humidity` and `sat/comfort_max_offset`, and the `sat_comfort_adjust_enable` switch. Home Assistant drops the old switch because the firmware empties its retained discovery config. The Thermal comfort model (`sat/thermal_comfort`, Summer Simmer Index) was removed later in TASK-3180.

Removed in TASK-3180 (Sergeant D entries 515, 597, 598 and 600): the Thermal comfort model is gone. SAT regulates on the measured room temperature in every path, and humidity changes no control value. Removed: the setting topic `sat/thermal_comfort`, the humidity input (command topic `sat/humidity`, the settings topic `sat/humidity_timeout_s`, the state topics `sat/humidity` and `sat/humidity_valid`) and the topics `sat/summer_simmer_index` and `sat/summer_simmer_perception`. A stored thermal-comfort value in `settings.ini` is ignored. The firmware empties the retained copies of `sat/thermal_comfort`, `sat/humidity_timeout_s`, `sat/summer_simmer_index` and `sat/summer_simmer_perception` on every boot. The summer cutoff (`sat/summer_simmer_enable`, `sat/summer_threshold`, `sat/summer_min_hours`) and `sat/ble_humidity` (display only) stay.

#### Boiler and Cycle Status

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/boiler_status` | `"at_setpoint"` | no | Boiler status name (see table below) |
| `sat/flame_status` | `"HEALTHY"` | no | Flame health status string, upper case (see table below) |
| `sat/flame_health` | `"ON"` / `"OFF"` | yes | Problem binary: ON = flame problem (`STUCK_ON`, `STUCK_OFF`, `PWM_SHORT`, `SHORT_CYCLING`), OFF = no problem. Not published while the flame status is `INSUFFICIENT_DATA`. The REST `detail=full` health JSON `flame_health`, `device_health` and `cycle_health` use the same polarity and meaning since TASK-1496 (`flame_health` is `null` instead of unpublished) |
| `sat/cycle_class` | `"good"` | no | Last cycle classification string (see table below) |
| `sat/cycle_attributes` | JSON | no | Cycle attributes `{"kind","sample_count","duration_seconds","max_flow_temperature","fraction_space_heating","fraction_domestic_hot_water"}`; `kind` is `UNKNOWN` / `CENTRAL_HEATING` / `DOMESTIC_HOT_WATER` / `MIXED`. Republished when a cycle ends |
| `sat/cycle_health` | `"ON"` / `"OFF"` | yes | Problem binary: ON when the last cycle class is `overshoot`, `underheat`, `underheat_pwm` or `short` |
| `sat/cycle_phase` | `"startup"` / `"steady"` / `"cooldown"` / `"idle"` | no | Current cycle phase |
| `sat/cycles_this_hour` | `"3"` | no | PWM ON-phase starts in the last 3600 s (rolling window; falls as starts leave it) |
| `sat/pwm_last_cmd_on_s` | `"446"` | no | TASK-1880: ON time SAT asked for at the start of the last closed PWM ON phase, in s |
| `sat/pwm_last_ignition_delay_s` | `"8"` | no | TASK-1880: ON start to the first CH flame of that phase, in s; `0` = already burning, `-1` = the burner never lit |
| `sat/pwm_last_flame_on_s` | `"390"` | no | TASK-1880: CH flame seconds inside that phase (a hot-water flame is not counted) |
| `sat/pwm_last_ignited` | `"1"` | no | TASK-1880: `1` when the boiler lit a CH flame in that phase, `0` when it never did |
| `sat/pwm_phases_not_ignited` | `"0"` | no | TASK-1880: PWM ON phases since boot in which the burner never lit |
| `sat/pwm_duty` | `"0.65"` | no | PWM duty cycle (0.00-1.00) |
| `sat/duty_ratio` | `"0.70"` | no | EMA duty ratio (flame-on fraction); a cycle whose off gap is unknown (flame already burning when SAT started) is not in the EMA |
| `sat/overshoot_fraction` | `"0.12"` | no | EMA fraction of cycles with overshoot |
| `sat/device_health` | `"ON"` / `"OFF"` | yes | Binary, ON = problem: ON while the boiler status has not been evaluated yet since boot (thermo-nova `INSUFFICIENT_DATA`). Before TASK-1485 the description said "ON when the boiler status is `off`" |

**4-hour cycle statistics** (rolling 4-hour window, all non-retained):

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/4h_cycles` | `"12"` | no | Cycles in the window, at most 240. With more cycles in 4 hours the averages, fractions and percentiles below cover the newest 240; `sat/4h_duty_ratio` covers all |
| `sat/4h_avg_on_sec` | `"540.0"` | no | Average flame-on time per cycle (s) |
| `sat/4h_avg_off_sec` | `"900.0"` | no | Average off time between cycles (s), over the known gaps only: a flame already burning when SAT started has an unknown first gap and is left out (0 when there is none) |
| `sat/4h_avg_flow_temp` | `"45.2"` | no | Average flow temperature (°C) |
| `sat/4h_duty_ratio` | `"0.375"` | no | Flame-on seconds of the cycles ending in the last 4 h / 14 400 s (0-1), every flame counted, also when SAT has run for less than 4 h (thermo-nova `_duty_ratio_since`; TASK-1412.15, before: on / (on + off) over the cycles) |
| `sat/4h_overshoot_fraction` | `"0.083"` | no | Fraction of cycles classed overshoot (0-1) |
| `sat/4h_underheat_fraction` | `"0.000"` | no | Fraction of cycles classed underheat (0-1) |
| `sat/4h_flow_ret_delta_p50` | `"8.5"` | no | Median flow-return temperature difference (°C) |
| `sat/4h_flow_ret_delta_p90` | `"12.0"` | no | 90th percentile flow-return temperature difference (°C) |

#### System Health and Safety

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/safety_tripped` | `"true"` / `"false"` | yes | Safety shutdown active. Published `"true"` when a safety trip disables SAT (with `sat/active` false and `sat/mode` off), `"false"` again when SAT is re-enabled |
| `sat/valves_open` | `"true"` / `"false"` | no | Whether TRV valves are reported open |
| `sat/window_open` | `"false"` | no | Window-open detection state |
| `sat/ch_sync` | `"ON"` / `"OFF"` | yes | Problem binary: ON when SAT active and the boiler CH-active bit (MsgID 0) have disagreed for 60 s |
| `sat/setpoint_sync` | `"ON"` / `"OFF"` | yes | Problem binary: ON when, with SAT active, the setpoint that SAT sends and the boiler TSet (MsgID 1) have differed by more than 0.5 °C for 60 s. Each time the boiler confirms the present setpoint, the 60 s start again |
| `sat/modulation_sync` | `"ON"` / `"OFF"` | yes | Problem binary: ON when, with SAT active, `SATmaxmodulation` and the boiler max relative modulation setting (MsgID 14) have differed for 60 s |
| `sat/modulation_reliable` | `"true"` | no | Whether boiler modulation feedback is reliable |
| `sat/setpoint_mismatch` | `"false"` | no | `"true"` when the setpoint that SAT sends and the boiler TSet (MsgID 1) have differed by more than 1.0 °C for 60 s. Each time the boiler confirms the present setpoint, the 60 s start again |

#### Pressure Monitoring

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/pressure` | `"1.5"` | no | Smoothed system pressure (bar) |
| `sat/pressure_drop_rate` | `"-0.02"` | no | Pressure drop rate (bar/hour, negative = dropping) |
| `sat/pressure_alarm` | `"false"` | no | Pressure alarm active |
| `sat/pressure_health` | `"ON"` / `"OFF"` | yes | Binary, ON = pressure problem (too low, too high or dropping too fast, confirmed), the same polarity as the other `*_health` topics. Breaking (TASK-1485): before, ON meant healthy |
| `sat/ch_pressure` | `"1.52"` | no | CH water pressure as reported by the boiler (bar, two decimals) |
| `sat/ch_pressure_status` | `"ok"` / `"low"` / `"high"` | no | Pressure status. `"low"` / `"high"` only while the pressure alarm is confirmed and the smoothed pressure is outside the min/max band; a drop-rate alarm reports `"ok"` |

#### Power and Energy

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/power` | `"12.5"` | no | Estimated boiler power (kW): 0 with the flame off, otherwise minimum + modulation × (maximum - minimum). 0 after SAT stops controlling |
| `sat/energy_total` | `"234.5"` | yes | Cumulative energy (kWh, retained for HA energy dashboard) |
| `sat/energy_estimated_kwh` | `"256.1"` | yes | Estimated gas input (kWh, `sat/power` / `satboilerefficiency`, capped by `satboilerratedkw`). Published only when `satboilerratedkw` > 0 |
| `sat/consumption` | `"1.180"` | no | CH gas consumption (m³/h, 3 decimals): `satminconsumption` + modulation/100 × (`satmaxconsumption` − `satminconsumption`) while the flame is on, the boiler reports CH mode (status bit 1, as `centralheating`) and not hot-water active (status bit 2, as `dhwmode`), else `0`. In simulation the simulated flame stands in for CH mode. Published only when both settings are > 0; with either at 0 (the default) the topic is not published (TASK-1484, split TASK-1506). A modulation outside 0 to 100 is not used: the last valid one stays, and 0 % (the minimum) as long as there was none (TASK-4074) |
| `sat/consumption_dhw` | `"2.500"` | no | DHW gas consumption (m³/h, 3 decimals), the same formula while the flame is on and the boiler reports hot-water active (status bit 2), else `0`. During a hot-water draw `sat/consumption` reads `0` and this topic carries the value. Always `0` in simulation. Published under the same condition as `sat/consumption` (TASK-1506) |

#### Heating Curve Recommendation

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/curve_recommendation` | `"increase"` / `"decrease"` / `"hold"` / `"insufficient"` | no | Automatic heating curve recommendation |
| `sat/curve_recommendation_attributes` | JSON | no | Recommendation attributes `{"error_threshold","daily_mean_error","daily_sample_count","recent_mean_error"}`; republished when `sat/curve_recommendation` changes |
| `sat/heating_curve_recommendation` | `"increase"` / `"decrease"` / `"hold"` / `"insufficient"` | yes | Recommendation from the daily-median history (consecutive days above or below the threshold). All lower case since TASK-1485 (before: `INCREASE` / `DECREASE` / `HOLD`) |

#### Presets

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/preset_comfort` | `"21.0"` | yes | Comfort preset target temperature (°C) |
| `sat/preset_eco` | `"18.0"` | yes | Eco preset target temperature (°C) |
| `sat/preset_away` | `"15.0"` | yes | Away preset target temperature (°C) |
| `sat/preset_sleep` | `"16.0"` | yes | Sleep preset target temperature (°C) |
| `sat/preset_activity` | `"10.0"` | yes | Activity preset target temperature (°C) |
| `sat/preset_home` | `"18.0"` | yes | Home preset target temperature (°C) |

#### Settings Echo Topics

The following topics echo the current configured values. They are retained and published on change plus heartbeat.

| Topic | Example | Description |
| ----- | ------- | ----------- |
| `sat/heating_curve_coeff` | `"1.5"` | Heating curve coefficient (set with the `sat/heating_curve_coeff` command) |
| `sat/control_interval` | `"30"` | Control loop interval (seconds; set with the `sat/interval` command) |
| `sat/max_modulation` | `"100"` | Max relative modulation % (0 to 100; 100 = no cap). The state topic of the Home Assistant number entity `SAT Max Relative Modulation` (TASK-1514) |
| `sat/flame_off_offset` | `"18.0"` | PWM ON phase only: hold offset above the return temperature while waiting for the flame (°C) |
| `sat/min_start_setpoint` | `"22.0"` | Minimum start setpoint: the lowest control setpoint at which the boiler starts (°C, 10 to 80, default 22). Until the flame lights SAT sends at least this value; the PWM OFF phase still sends 10 (or the calculated setpoint, see `sat/cs_not_delivered`). Before the flame it does not act in three cases: in the first minutes after boot until the return temperature is known, with PWM overshoot protection off, and while the flow temperature is unknown |
| `sat/flow_offset` | `"2.0"` | Continuous mode max setpoint drop (°C) |
| `sat/mod_sup_delay` | `"20.0"` | Seconds after ignition before SAT suppresses modulation |
| `sat/mod_sup_offset` | `"1.0"` | While suppressing modulation, the setpoint sits this far below the flow temperature (°C) |
| `sat/boiler_capacity` | `"24.0"` | Highest boiler output (kW). MsgID 15 wins and is saved in the setting, at most once an hour |
| `sat/dhw_capacity` | `"0.0"` | Capacity (kW) while the boiler reports DHW active (0 = use boiler capacity) |
| `sat/boiler_min_power` | `"0.0"` | Lowest boiler output (kW) while it burns. MsgID 15 wins and is saved in the setting, at most once an hour; 0 = unknown: 20 % of the maximum |
| `sat/boiler_rated_kw` | `"24.0"` | Rated boiler input (kW, `satboilerratedkw`); 0 disables `sat/energy_estimated_kwh` |
| `sat/boiler_efficiency` | `"0.90"` | Boiler efficiency used for the estimated gas input (`satboilerefficiency`) |
| `sat/summer_threshold` | `"18.0"` | Summer simmer outdoor temperature threshold (°C) |
| `sat/target_temp_step` | `"0.5"` | Target temperature step (°C) |
| `sat/min_pressure` | `"0.8"` | Min pressure alarm threshold (bar) |
| `sat/max_pressure` | `"2.5"` | Max pressure alarm threshold (bar) |
| `sat/max_pressure_drop` | `"0.10"` | Max acceptable pressure drop rate |
| `sat/dhw_setpoint` | `"55.0"` | DHW setpoint (°C) |
| `sat/heating_system` | `"1"` | Heating system type (0=auto, 1=radiators, 2=heat pump, 3=underfloor) |
| `sat/manufacturer` | `"Remeha"` | Detected/configured boiler manufacturer name |
| `sat/manufacturer_id` | `"5"` | Configured manufacturer setting as a number (`SATmanufacturer`) |
| `sat/simulation` | `"ON"` / `"OFF"` | Simulation mode setting (same value as `sat/simulation_enable`, other payload) |
| `sat/sensor_max_age` | `"300"` | Max age of the external room temperature (s) |
| `sat/error_monitoring` | `"true"` / `"false"` | Error-monitoring setting. It has no other effect today |
| `sat/heating_mode` | `"comfort"` / `"eco"` | Heating mode. Stored and published; the control loop does not use it today |
| `sat/cycles_per_hour` | `"3"` | Target PWM cycles per hour |
| `sat/after_stop` | `"0"` / `"1"` | Experimental setting (ADR-374): after a heating stop that paused PWM, `0` = continue in PWM, `1` = start in continuous |
| `sat/valve_offset` | `"0.00"` | Valve offset. Stored and published; the control loop does not use it today |
| `sat/solar_freeze_integral` | `"true"` / `"false"` | Freeze the PID integral during solar gain |

The example values are illustrative, not the defaults.

#### Thermal Model

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/thermal_coeff` | `"0.05"` | yes | Learned thermal drop coefficient (°C/hr per °C delta) |
| `sat/thermal_drop_rate` | `"0.03"` | no | Current thermal drop rate sample |
| `sat/thermal_model_valid` | `"true"` | yes | Whether thermal model has sufficient data |

The coefficient is learned only while SAT controls the boiler, that is while the previous control pass got past every gate. When SAT stops controlling, the decay period that is being measured ends, so a sample never spans a stretch where the flame state was not known (TASK-2010; telnet "SAT thermal: learning paused, SAT is not controlling the boiler").

#### Heating Curve Self-Tune Progress

Telemetry of the self-tune (TASK-1881), published only while `curve_self_tune` is on. Values change once an hour at most.
The counters cover the current window: they start at 0 when the window empties (a manual or a self-tune coefficient
change, the self-tune switched on, a reboot) and are not stored in `/sat_tune.json`, so after a reboot they restart at 0
while a restored window keeps its counted hours.

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/curve_tune/running` | `"true"` / `"false"` | no | The self-tune clock runs (self-tune on and SAT enabled) |
| `sat/curve_tune/window_hours` | `"5"` | no | Counted hours in the window (12 are needed for a decision; ADR-260 replaced `sat/curve_tune/days` and `sat/curve_tune/clean_hours_today`) |
| `sat/curve_tune/last_decision` | `"hold"` | no | Last hourly decision: `raise`, `lower`, `hold`, or `none` before the first hour closes |
| `sat/curve_tune/last_reason` | `"few_days"` | no | Reason of the last hourly record (`day_not_counted` = the hour did not count, `few_days` = fewer than 12 counted hours in the window): `few_days`, `day_not_counted`, `no_phases`, `inside_band`, `phases_disagree`, `phases_agree`, `at_limit` (`none` before the first hour) |
| `sat/curve_tune/steps/count` | `"4"` | no | Step history of the self-tune (TASK-3508), diagnostics only: steps the tuner applied since the history began. Kept in `/sat_tune_steps.json` across reboots; simulated steps are never stored. The four `steps` topics are published while the self-tune is on |
| `sat/curve_tune/steps/run` | `"-2"` | no | `+k`: the last k steps were raises, `-k`: lowers, `0`: no step yet or a manual coefficient change since the last step |
| `sat/curve_tune/steps/sign_flips` | `"1"` | no | Steps whose direction differs from the step before |
| `sat/curve_tune/steps/confidence` | `"0.63"` | no | TASK-3518, diagnostics only: settled x stable, 0..1. settled = min(band_hours / 48, 1) with band_hours the counted-hour decisions inside the band since the last step, a tuner restart after off, or a manual change; stable = 1 - sign flips / pairs over the newest 8 steps. `band_hours` and both parts are in `steps/history` and on REST |
| `sat/curve_tune/steps/history` | `{"v":2,"steps":4,"run":-2,"sign_flips":1,"last_sign":-1,"band_hours":30,"confidence":0.42,"history":[[1765990000,2.00,2.20],...]}` | no | The last 16 steps, oldest first, as `[unix_time, old, new]` (`unix_time` 0 = no clock); published on change and on the JSON-attributes heartbeat |
| `sat/curve_tune/excluded_hours/<reason>` | `"3"` | no | Hours that did not count, per reason (the first reason of each hour), one topic per reason: `not_sat`, `dhw`, `no_sun`, `sun`, `pwm`, `flame_off`, `min_mod` (modulation at or below the boiler minimum, not counted while the room is more than 0.1 C under the target, TASK-3106), `coeff_changed`, `no_ticks`, `not_controlling`, `few_ticks`, `no_room`, `diag_event` (a no-ignition or heating-failure event was active, Sergeant D entry 358, TASK-1882), `target_change` (the target changed by 0.5 C or more and the room has not settled: within 2 hours, or up to 4 hours while the room is more than 0.3 C from the target, TASK-3575), `no_demand` (the room was more than 0.3 C above the target while SAT asked for no heat, for example in a night setback, TASK-3948) |

#### Solar Gain

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/solar_gain` | `"true"` / `"false"` | no | Solar gain compensation currently active |
| `sat/indoor_rise_rate` | `"0.8"` | no | Measured indoor temperature rise rate (°C/hr) |
| `sat/solar_gain_sun_elevation` | `"32.5"` | no | Current sun elevation (degrees). Published only while a valid sun elevation is known |

#### Summer Simmer

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/summer_active` | `"false"` | no | Summer simmer mode currently suppressing heating |
| `sat/summer_hours_above` | `"4.5"` | no | Hours outdoor temp has been above threshold |

#### PV-surplus Boost (TASK-640)

All retained.

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/pv_boost_enabled` | `"1"` / `"0"` | yes | PV boost setting (payload `"1"`/`"0"`, not `"true"`/`"false"`) |
| `sat/pv_boost_threshold_w` | `"1500"` | yes | Surplus threshold to start a boost (W) |
| `sat/pv_boost_hold_s` | `"120"` | yes | Hold time (s) |
| `sat/pv_boost_delta_c` | `"1.0"` | yes | Target raise during a boost (°C) |
| `sat/pv_boost_max_indoor_c` | `"23.0"` | yes | No boost above this room temperature (°C) |
| `sat/pv_boost_max_duration_min` | `"240"` | yes | Maximum boost duration (min) |
| `sat/pv_surplus_max_age` | `"21600"` | yes | Max age of the pushed PV surplus (s) |
| `sat/pv_surplus_w` | `"1800"` | yes | Last pushed PV surplus (W). Published only while PV boost is on |
| `sat/pv_surplus_valid` | `"true"` / `"false"` | yes | Whether the pushed surplus is fresh. Published only while PV boost is on |
| `sat/pv_boost_active` | `"true"` / `"false"` | yes | Boost active. Published only while PV boost is on |
| `sat/pv_boost_applied_c` | `"1.0"` | yes | Raise currently applied (°C). Published only while PV boost is on |

#### Weather (Open-Meteo)

Published only while weather is enabled (`SATweatherenable`) and the last poll was valid. Non-retained. Units are the raw provider values; Home Assistant discovery converts wind to m/s.

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/weather/temperature` | `"8.4"` | no | Outdoor temperature (°C) |
| `sat/weather/apparent_temp` | `"5.9"` | no | Apparent temperature (°C) |
| `sat/weather/humidity` | `"82"` | no | Relative humidity (%) |
| `sat/weather/wind_speed` | `"14.4"` | no | Wind speed (km/h) |
| `sat/weather/cloud_cover` | `"75"` | no | Cloud cover (%) |
| `sat/weather/wind_direction` | `"230"` | no | Wind direction (degrees). Forecast builds only (`HAS_WEATHER_FORECAST`) |
| `sat/weather/wind_gusts` | `"28.8"` | no | Wind gusts (km/h). Forecast builds only |
| `sat/weather/pressure_msl` | `"1013.2"` | no | Sea-level pressure (hPa). Forecast builds only |
| `sat/weather/precipitation` | `"0.2"` | no | Precipitation (mm). Forecast builds only |
| `sat/weather/rain` | `"0.2"` | no | Rain (mm). Forecast builds only |
| `sat/weather/snowfall` | `"0.0"` | no | Snowfall in cm (Open-Meteo reports snowfall in centimetres, `current_units.snowfall = "cm"`; Home Assistant discovery labels it cm, TASK-1464). Forecast builds only |
| `sat/weather/weather_code` | `"3"` | no | WMO weather code. Forecast builds only |
| `sat/weather/is_day` | `"1"` / `"0"` | no | Daylight (payload `"1"`/`"0"`). Forecast builds only |

#### Weather location (retained)

The location the weather fetch and the sun elevation use (the settings `locationlat` and `locationlon` since TASK-3341; the old names `satweatherlat` and `satweatherlon` stay as aliases and the topics below do not change; TASK-3016). Published through the on-change helper, 4 decimals, **retained**. `0.0000` for both means no location set.

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/weather_lat` | `"52.3702"` | yes | Latitude in degrees (-90 to 90) |
| `sat/weather_lon` | `"4.8952"` | yes | Longitude in degrees (-180 to 180) |

**Privacy:** these are the user's coordinates. A retained topic keeps them on the MQTT broker and hands them to every client, bridge and log that subscribes to `#` or to this device's topics (Home Assistant, Homey, broker backups). Use a location that is accurate enough for the weather (a town centre works) or leave the setting at 0 if the broker is shared. Setting the location from the web UI or REST stays possible. The topics are published by the SAT publish pass, so only while SAT is enabled, and they are published with the value that is set: `0.0000` for a location that was never set (the value 0 is not skipped).

#### Multi-zone Diagnostics

Published retained through the on-change helpers (ADR-111), for each configured extra room n (1-based) that has received data. With `zone_count` 0, or for a room that never received data, nothing is published.

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/zone/<n>/active` | `"true"` / `"false"` | yes | Zone has fresh room temperature and setpoint and is not off |
| `sat/zone/<n>/output` | `"42.5"` | yes | Zone PID output (°C) |
| `sat/zone/<n>/error` | `"0.50"` | yes | Zone setpoint minus zone room temperature (°C) |
| `sat/zone_count` | `"0"` | yes | Number of extra rooms (the `zone_count` command, 0 to 4); published with the other settings echoes |

#### SAT Switch State Topics (TASK-284)

State topics for the SAT boolean switches. Payloads are `"true"` / `"false"`. All retained.

| Topic | Description |
| ----- | ----------- |
| `sat/solar_gain_enable` | Solar gain compensation enable state |
| `sat/summer_simmer_enable` | Summer simmer enable state |
| `sat/multi_area_enable` | Multi-area averaging enable state |
| `sat/simulation_enable` | Simulation mode enable state |
| `sat/window_detection_enable` | Window detection enable state |
| `sat/overshoot_protection_enable` | PWM overshoot protection (start-up and modulation suppression) enable state |
| `sat/push_setpoint_enable` | Push-setpoint enable state |
| `sat/follow_thermostat_enable` | Follow-thermostat enable state: a setpoint change on the thermostat becomes the SAT target |
| `sat/curve_self_tune_enable` | Heating curve self-tune enable state (`SATcurveselftune`) |
| `sat/fireplace_mode` | Fireplace mode state (`true`/`false`): SAT heats on the heating curve only, as with a missing room temperature (TASK-1374) |
| `sat/external_temp_enable` | Use the MQTT/REST indoor temperature (`sat/indoor_temp`) as the room source (`SATexternaltemp`) |
| `sat/preset_sync_enable` | Preset-sync enable state |
| `sat/dhw_enabled` | DHW heating enable state (`SATdhwenabled`): SAT sends the DHW setpoint only while on |
| `sat/dhw_enable` | Master hot-water enable (`SATdhwenable`, `HW=` command); only acted on when the boiler reports a storage tank (MsgID 3 HB3) |

The OPV calibration (`sat/ovp_*`) was removed in TASK-891.6; its topics no longer exist.

#### Climate Entity Attributes

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/climate_attributes` | JSON | no | `json_attributes_topic` of the thermostat climate entity. Keys: `optimal_coefficient`, `coefficient_derivative`, `minimum_setpoint`, `boiler_flame_timing`, `boiler_temperature_cold`, `boiler_temperature_tracking`, `boiler_temperature_derivative`, `error_source`, `error_pid`, `integral_enabled`, `derivative_enabled`, `derivative_raw`, `current_kp`, `current_ki`, `current_kd`, `relative_modulation_enabled`. Several are fixed values (`coefficient_derivative` 0.0, `boiler_temperature_tracking` false, `boiler_temperature_derivative` 0.0, `error_source` "main", `integral_enabled` / `derivative_enabled` true). Heartbeat only |

#### BLE Temperature Sensor (ESP32 only)

These topics are only available when BLE is enabled on ESP32 hardware. `sat/ble_temp`, `sat/ble_humidity`, `sat/ble_sensor_rssi` and `sat/ble_battery` are published only while `sat/ble_temp_valid` is `"true"`.

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/ble_temp` | `"20.50"` | no | BLE sensor temperature (°C, two decimals). Selected sensor only; see also the per-MAC topics below. |
| `sat/ble_humidity` | `"55.0"` | no | BLE sensor humidity (%). Not published until the sensor has sent a humidity, or when its last one is more than 5 minutes old. |
| `sat/ble_sensor_rssi` | `"-72"` | no | BLE sensor RSSI (dBm) |
| `sat/ble_battery` | `"85"` | no | BLE sensor battery level (%). Not published until the sensor has sent its battery level. |
| `sat/ble_sensor_count` | `"1"` | no | Number of active BLE sensors seen |
| `sat/ble_temp_valid` | `"true"` | no | BLE temperature reading is valid and non-stale |

##### Per-MAC topics (since 2.0.0, TASK-488)

The sensor the user selected (`SATblemac`, must be in the roster) publishes its
state values under a per-MAC topic prefix, as long as it was seen within the
stale window. Other roster sensors do not publish here since TASK-508; they are
visible in `GET /api/v2/sat/ble/discovery`. The MAC is rendered as 12 lowercase
hex characters with no separators.

| Topic | Value | Retained | Description |
| ----- | ----- | -------- | ----------- |
| `sat/ble/<mac>/temp` | `"20.50"` | no | Per-sensor temperature (°C, two decimals). Not published until the sensor has sent a temperature, or when its last one is more than 5 minutes old. |
| `sat/ble/<mac>/rh` | `"55.20"` | no | Per-sensor humidity (%, two decimals). Not published until the sensor has sent a humidity, or when its last one is more than 5 minutes old. |
| `sat/ble/<mac>/bat` | `"85"` | no | Per-sensor battery level (%). Not published until the sensor has sent its battery level. |
| `sat/ble/<mac>/rssi` | `"-72"` | no | Per-sensor RSSI (dBm) |

Example: a Xiaomi LYWSD03MMC at MAC `A4:C1:38:12:34:56` publishes under
`OTGW/value/<uniqueId>/sat/ble/a4c138123456/temp` etc. The per-MAC topics update at the
`iBleInterval` cadence (see `Advanced Settings`) on top of every BLE
advertisement that the radio sees (continuous scan since 2.0.0).

##### Home Assistant auto-discovery (since 2.0.0, TASK-488)

For the selected sensor's MAC, the firmware publishes four retained
auto-discovery configs to the standard HA prefix so the sensor appears
in Home Assistant without manual yaml. Discovery is one-shot per MAC
per session; subsequent scans of the same MAC do not re-publish.

| Topic | Retained | Description |
| ----- | -------- | ----------- |
| `<HaPrefix>/sensor/<uniqueId>_ble_<mac>_temp/config` | yes | Temperature entity, `device_class: temperature`, °C |
| `<HaPrefix>/sensor/<uniqueId>_ble_<mac>_rh/config` | yes | Humidity entity, `device_class: humidity`, % |
| `<HaPrefix>/sensor/<uniqueId>_ble_<mac>_bat/config` | yes | Battery entity, `device_class: battery`, % |
| `<HaPrefix>/sensor/<uniqueId>_ble_<mac>_rssi/config` | yes | Signal-strength entity, `device_class: signal_strength`, dBm |

Each config also carries a `device` block grouping the four entities under
a single HA device with `model: "BLE Sensor"`, `manufacturer: "BLE"`, and
`via_device: <uniqueId>`. The state_topic field references the per-MAC
topics in the table above.

The four configs carry `avty_t` (the gateway availability topic, so the entities go unavailable when the gateway is offline) and `exp_aft: 1260` (expire_after, 21 minutes: a probe that sends no value for that long turns unavailable instead of keeping its last value) (TASK-2971.1). The SAT summary entities (`sat_ble_*`) are not changed. Topics, unique ids and names are unchanged.

If `bDiscoveryPublished` was set but the publish failed (low heap, MQTT
not yet connected, broker hiccup), the helper returns `false` and the
caller retries on the next iBleInterval cycle - discovery is never
silently dropped (TASK-489 + TASK-493).

#### Value Tables

**Boiler status names** (`sat/boiler_status`): `off`, `idle`, `preheating`, `at_setpoint`, `modulating_up`, `modulating_down`, `ignition_surge`, `stalled_ignition`, `anti_cycling`, `pump_starting`, `waiting_flame`, `overshoot_cooling`, `post_cycle`, `heating`, `cooling`, `heating_hot_water`

**Cycle class** (`sat/cycle_class`): `none`, `good`, `overshoot`, `underheat`, `short`, `uncertain`, `underheat_pwm`, `insufficient`. Since TASK-1588 a flame with fewer than 3 one-second samples is not recorded as a cycle (thermo-nova `tracker.py:98-100`): it no longer produces `insufficient`, and does not change `sat/cycle_class`, the cycle count or the 4 h / 24 h values. `insufficient` stays in the list for the duration <= 0 rule, which a running firmware does not reach

**Flame status** (`sat/flame_status`): `INSUFFICIENT_DATA`, `HEALTHY`, `IDLE_OK`, `STUCK_ON`, `STUCK_OFF`, `PWM_SHORT`, `SHORT_CYCLING`

### Raw OpenTherm Message (Optional)

When `settings.mqtt.bOTmessage` is enabled:

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `otmessage` | `"T80000200"` | Raw OpenTherm message string |

### Event Reports

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `event_report` | text | OTGW event notification messages |

### Error Reports

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `Error 01` | text | Error: line too short |
| `Error 02` | text | Error: line too long |
| `Error 03` | text | Error: parity check failed |
| `Error 04` | text | Error: invalid response type |
| `Error_BufferOverflow` | count | Serial buffer overflow counter |

### S0 Pulse Counter

Published when S0 counter is enabled (`settings.s0.bEnabled`):

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `s0pulsecount` | `"123"` | Pulse count in current interval |
| `s0pulsecounttot` | `"456789"` | Total pulse count since boot |
| `s0pulsetime` | `"500"` | Last pulse duration (ms) |
| `s0powerkw` | `"1.234"` | Calculated power in kW |

### DHW Water Total (Energy Dashboard)

A cumulative domestic hot water volume, integrated by the gateway from MsgID 19 (DHW flow rate, L/min), so the Home Assistant Energy dashboard can use it as a water source without a helper (ADR-176, TASK-1123). Topic, unit and discovery fields match the 1.x line.

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `dhw_water_total` | `"1234.5"` | Litres, one decimal. Published every 60 s, not retained. |

**When it is published.** Nothing is announced or published until a MsgID 19 frame has decoded on this boot: the first 60 s publish after that queues the Home Assistant discovery config and sends the first value, just in time as on the 1.x line (ADR-182; see [DHW Water Total (faux id 241)](#dhw-water-total-faux-id-241)). Home Assistant can receive that first value before the config and drop it; the next 60 s publish fills the entity. MsgID 19 appears only when a master asks for it: the thermostat on a PIC gateway, and on OT-Direct also the gateway's own schedule (every 10 s). On a gateway whose bus never carries MsgID 19 the entity does not appear, and neither does it on a PIC gateway in PS=1 mode, which decodes no frames at all. A total restored from flash does not count as a decoded frame. The one exception is a reset, which publishes `0.0` when it runs, if MQTT can publish at that moment (see **Reset** below); before the entity is announced, Home Assistant ignores that value.

**What counts.** Only the boiler's Read-Ack frames (B). The summary line a PIC sends in PS=1 mode does not count (ADR-181): the PIC builds it from stored values, so after the boiler stops answering MsgID 19 every summary repeats the last flow with no age, and counting it would keep adding water. A PIC gateway in PS=1 mode therefore adds no water; its flow-rate sensor still updates. Answers the gateway builds itself (A frames: PIC answers, OT-Direct SR= and RM= answers, and OT-Direct master mode replaying cached boiler values to a thermostat) do not count, and neither does the OT-Direct PS=1 summary, which repeats values the B frames already delivered. Volume is flow times elapsed time, each sample covering the interval before it; an interval longer than 60 seconds between two samples counts as a gap and adds nothing, and extra samples of the same reading only split an interval. A reading no MsgID 19 frame can carry (not a number, infinite, or above 128 L/min; the f8.8 format ends at 127.996) adds nothing either.

**Sampling limitation.** This is an estimate from a sparse sample stream, not a metrologically valid water meter. The boiler reports a flow rate only when asked, typically every 10 seconds or less often, and the gateway assumes that rate held for the whole preceding interval. A draw shorter than the sampling interval can be missed entirely, the start and end of each draw are placed at the nearest sample, and a pause of more than 60 seconds between samples counts nothing. Do not use it for billing or leak detection without comparing it against a real water meter.

**Reset.** `POST /api/v2/otgw/reset_water_total`, or an MQTT publish to `<TopTopic>/set/<node_id>/otgw/reset_water_total` with any payload and without the retain flag (a reset that arrives as a retained message after a reconnect is ignored), sets the total to 0 (ADR-176). Both only queue the request, and the REST answer comes before the reset runs. The main loop then zeroes the total in RAM and in `/dhw_water.json` in one step and publishes `0.0`, also when no MsgID 19 frame has decoded on this boot. Home Assistant reads the drop to 0 as a meter reset (see the 90% rule below) and starts a new cycle from 0, so the long-term statistic keeps what it counted before the reset.

- The reset waits while the gateway cannot write the file: during a firmware, filesystem or PIC upgrade, and while LittleFS is unavailable (a failed health probe, for example on a full filesystem). It runs as soon as the file can be written, so RAM, file and the published 0 change together. A reboot before then drops the request, and the total stays as it was.
- The `0.0` is published only if MQTT can publish at that moment (connected, heap not critical), and nothing retries it. Home Assistant then first sees the next 60 s value, the water drawn since the reset, and compares it with the last value it received before the reset. Below 90% of that value it is a meter reset, and the statistic stays right. At 90% or more, which takes a long MQTT outage or a small total before the reset, the statistic misses that last pre-reset value: it counts only the water drawn beyond it.
- If the file write fails without an error (on a full filesystem the read-back differs), the 60 s task and the next orderly restart write the 0 until one succeeds; a power cut before that brings the old total back after the reboot, and Home Assistant counts that jump up as consumption.
- A reset writes the file only when the total or the file is not already 0, so repeated resets cost no flash writes.
- The sample clock is kept: the next MsgID 19 sample adds its interval to 0 as usual, so if water was flowing at the moment of the reset, up to one sample interval of it (typically 10 s) is counted after the reset.
- Publish the MQTT command without the retain flag: the broker delivers a retained command again on every reconnect, and each delivery resets the total.

**Persistence.** The total survives a reboot. It lives in `/dhw_water.json` on LittleFS (never in `settings.ini`). The gateway writes it when at least 10 L are unsaved, or 15 minutes after the last write when any water is unsaved, and on every orderly restart. This rule allows at most one write a minute, and while writes succeed none while no water is drawn; a reset adds one write when there is something to zero (see **Reset**). A write that fails (a full filesystem) is tried again every minute until one succeeds.

- An unclean reboot can make the published total drop. A power cut, or a firmware flash over USB (the chip is reset without an orderly restart), loses the water drawn since the last write: under 10 L plus up to one minute of flow. The water of that last minute was never published. The rest was, so after the reboot the published total is up to 10 L lower than the last value Home Assistant received, as long as the file writes succeed (on a full filesystem they fail and the gap grows). Home Assistant's recorder compares each new value of a `total_increasing` sensor with 0.9 times the previous one (`reset_detected()` in `homeassistant/components/sensor/recorder.py`):
  - At 90% of the previous value or more, the drop is logged as a dip and those litres are subtracted from the statistic.
  - Below 90%, the drop counts as a meter reset: a new cycle starts from 0 and the whole restored total is added to the statistic, so the Energy dashboard shows it as new consumption. A drop of under 10 L is more than 10% only while the total is below 100 L, so this can happen in the first days after the counter starts or after a reset, and not later.
- Besides the reset command, flashing a filesystem image over USB (`flash_otgw.bat --fs`) erases the file together with the settings. A web filesystem OTA keeps the total: the gateway writes the file again before it reboots. Deleting the file in the file manager and then rebooting from the web UI also writes it again; only a power cycle after deleting it starts from 0.
- When the filesystem is not there at boot and comes back later in the same start, the gateway reads the file then and adds the water counted since the boot (TASK-4056). Until it has read the file it publishes no total and does not write the file.
- A file that does not hold a number from 0 to 1e10 L is ignored at boot, and the total starts from 0. 1e10 L is more than a century of the largest flow MsgID 19 can report.
- Test traffic counts as well. A frame replay of `/otgw_simulation.log` (`POST /api/v2/simulate/start`, on either transport) feeds its MsgID 19 frames through the same path as a live bus, and the litres they add stay in the total. OT-Direct loopback (`GW=L`) answers MsgID 19 with 0 L/min: it adds nothing, but it is a decoded MsgID 19 frame, so the restored total is published.

**Differences from the 1.x line.** The entity contract (topic, name, `device_class`, unit, `state_class`) and the accumulation (flow times elapsed time, the 60 s gap cap, no value before the first MsgID 19 frame) are the same. The differences:

- Persistence: 1.x keeps the total in RAM only, so it starts from 0 after every reboot. This line keeps it in `/dhw_water.json`.
- Reset: 1.x has no reset surface; a reboot zeroes its total. This line has `POST /api/v2/otgw/reset_water_total` and `set/<node_id>/otgw/reset_water_total`.
- Gateway answers: 1.x counts every MsgID 19 value that reaches the master topic, including a proxy A (a gateway answer with no boiler reply before it). This line counts boiler B frames only.
- Discovery id and unique id: faux id 241 and `<node_id>-sensors_dhw_water_total` here, faux id 243 and `<node_id>-dhw_water_total` on 1.x (see [DHW Water Total (faux id 241)](#dhw-water-total-faux-id-241)).
- Number type: this line accumulates in a `double`, 1.x in a `float`. A float's step reaches 1/32 L at 2^18 L (262,144 L), so from there on the 1.x total rounds away water this line keeps.
- Number formatting: both publish litres with one decimal and no exponent. 1.x formats with `dtostrf()` into a 16-byte buffer, this line with `snprintf_P("%.1f")` into a 24-byte buffer, which bounds any total.
- Flow readings: this line ignores a reading that is not a number, infinite or above 128 L/min; 1.x ignores only zero and negative flow. No MsgID 19 frame carries such a reading, so both lines count the same for every frame.

### Dallas Temperature Sensors

Published when GPIO sensors are enabled (`settings.sensors.bEnabled`):

| Topic | Value | Description |
| ----- | ----- | ----------- |
| `{sensor_address}` | `"21.5"` | Temperature in Celsius |

Where `{sensor_address}` is the Dallas 1-Wire address (e.g., `28FF64D1841703F1`). The address format depends on the `gpiosensorslegacyformat` setting.

### Source-Separated Topics (Optional)

When `settings.mqtt.bSeparateSources` is enabled, OpenTherm data is published to two source-specific sibling topics alongside the canonical topic:

```
{TopTopic}/value/{UniqueId}/{label}             ← canonical (always published)
{TopTopic}/value/{UniqueId}/{label}_thermostat  ← when bSeparateSources=true
{TopTopic}/value/{UniqueId}/{label}_boiler      ← when bSeparateSources=true
```

All three are sibling leaves. Each is a normal MQTT topic - the canonical no longer has children, which makes topic-browser UX (mosquitto_sub, MQTT Explorer) straightforward and removes the structural ambiguity that the earlier nested shape created.

#### Topic semantics (2.0.0+, ADR-096 worldview model + ADR-097 sibling-suffix shape)

Each per-source topic shows what *that device* sees on the OpenTherm bus, regardless of which side put the frame on the wire.

- **`{label}_thermostat`** = the value the thermostat sent (write requests) or received (read responses, including any gateway-faked answer).
- **`{label}_boiler`** = the value the boiler received (write requests, including any gateway override) or sent (read responses).
- **`{label}` (canonical)** = boiler-side worldview, identical to `{label}_boiler` when both are published.

Override behavior is implicit: when the two source topics diverge for the same metric, the gateway is intervening.

**Example: `TSet` with `CS=27.37` setpoint override active, thermostat asking 23 °C:**

| Topic | Value | Meaning |
|---|---|---|
| `…/value/<id>/TSet_thermostat` | `23.00` | What the thermostat asked for |
| `…/value/<id>/TSet_boiler` | `27.37` | What the boiler actually received |
| `…/value/<id>/TSet` (canonical) | `27.37` | What was actually transmitted (= boiler-side worldview) |

Without override, all three publish the same value. `_thermostat` and `_boiler` always update independently regardless of override state - `_thermostat` keeps showing the thermostat's intent, `_boiler` keeps showing what reaches the boiler.

#### Frame-to-topic routing reference

| OT frame | Direction | Routes to `_thermostat` | Routes to `_boiler` | Routes to canonical |
|---|---|---|---|---|
| `T` (thermostat-write) | M→S | yes | yes (when no R follows) | yes (when no R follows) |
| `R` (gateway-substituted write) | M→S | no | yes | yes |
| `B` (boiler-response) | S→M | yes (when no A follows) | yes | yes |
| `A` (gateway-faked answer) | S→M | yes | yes for a proxy A (no B behind it, e.g. MaxTSet/57); no for an answer override, where the genuine B owns it (ADR-103) | same as `_boiler` |

There is no `_gateway` topic - override is visible by comparing `_thermostat` and `_boiler`.

#### Canonical-topic publish gating (ADR-097, preserved)

The canonical topic `{TopTopic}/value/{UniqueId}/{label}` does not receive Write-Ack frames. The `_boiler` topic is additionally gated by a per-MsgID `bSlaveEchoesValue` flag in the OTlookup table. For MsgIDs where the OpenTherm v4.2 specification defines the slave's Write-Ack data field as undefined (typically `Tr` 24, `TrSet` 16, `MaxRelModLevelSetting` 14, `TrSetCH2` 23, `TRoomCH2` 37, `RFstrengthbatterylevel` 98), the `_boiler` topic is NOT updated for Write-Ack messages. The slave's acknowledgement carries no measurement; suppressing it avoids polluting the per-source observability surface with fake-zero readings.

For MsgIDs where the slave does store and echo the value (most R/W parameters, Class 5 remote boiler parameters such as `MaxTSet` 57 and `TdhwSet` 56, Class 6 transparent slave parameters, R/W counters), the `_boiler` topic continues to publish the slave's stored value, including clamped or modified variants distinct from the master's request.

See `docs/audits/MQTT-message-id-echo-audit.md` for the full per-MsgID classification with spec-citation rationale.

#### Gateway override topics `{TopTopic}/<label>/override` (ADR-118, TASK-1389)

Retained, republished every 60 s while an override is active (not refreshed for 10 minutes = stale). The value is always the one that the gateway put in, never the one that it replaced (ADR-438). Since 2.0.3 the topic of `TrOverride` (`TT=`, `TC=`) and `Toutside` (`OT=`) also appears when the boiler does not answer that message itself, the topic of `TrOverride` is removed as soon as the gateway answers it with 0, and `TdhwSet` (`SW=`) and `MaxTSet` (`SH=`) no longer show the old value of the thermostat. An outside temperature that a sensor on the PIC measures is no override and has no topic here. Home Assistant gets one sensor per override-capable MsgID (Gateway device). For `MaxRelModLevelSetting/override` (MsgID 14) the value is the percentage the PIC applies after `MM=`: the substituted write (`R` frame, e.g. `100.00` after `MM=100`), unit `%`, no `device_class` (the other override sensors stay `temperature`, `°C`). The Write-Ack of that write is not used: its data byte is per spec undefined for MsgID 14 (`bSlaveEchoesValue` false). Before TASK-1389 this topic showed `0.00` and was declared as a temperature.

The override store is RAM only, so a reboot forgets every override. After each MQTT connect the firmware therefore sends an empty retained message (which removes a retained topic) to `{label}/override` for every f8.8 MsgID that has no active override in the store, one topic at a time, at least 100 ms apart and only while the outbox is shallow, once the connect burst is done (about 40 topics, a few seconds). An override that is active again keeps its topic and is republished within 60 s. Before TASK-1991 a topic retained from before the reboot stayed, and Home Assistant kept showing the old value (`OTGW-Core.ino` staleOverrideClear, `MQTTstuff.ino` staleOverrideClearTick).

#### Migration note (2.0.0 topic-shape transition)

Two changes shipped in successive 2.0.0 alpha builds. Migration guidance:

1. **Worldview routing (ADR-096, alpha.3).** Earlier builds routed `A` (gateway-faked answer) frames to `/boiler` and dropped `T` frames during gateway override. ADR-096 corrected both: `A` now routes to the thermostat topic (where the value actually arrives), and `T` is preserved on the thermostat topic and canonical even when the gateway substitutes a different value to the boiler.
2. **Sibling-suffix shape (ADR-097, alpha.4+).** Earlier builds used nested children topics (`{label}/thermostat`, `{label}/boiler`). ADR-097 replaces these with siblings (`{label}_thermostat`, `{label}_boiler`) so the canonical topic is a clean leaf without children. Discovery configs are auto-updated on boot - Home Assistant unsubscribes from the old topic and subscribes to the new one in place (verified against `homeassistant/components/mqtt/subscription.py`). The mutual-exclusion rule from ADR-095 is dropped; the canonical entity now stays advertised alongside the two source variants.

**Cleanup of stale retained values:** old retained values at the previous nested topics (`{label}/thermostat`, `{label}/boiler`) linger on the broker as orphans because the firmware no longer publishes there. Home Assistant ignores them after discovery refresh (it has unsubscribed). Users with broker access can clear them with:

```bash
mosquitto_pub -h <broker> -t '<base>/value/<id>/<label>/thermostat' -r -n
mosquitto_pub -h <broker> -t '<base>/value/<id>/<label>/boiler' -r -n
```

HA users with `bSeparateSources = true` who built **manual** YAML sensor configs against the older routing or topic shape should re-point them at `{label}_thermostat` / `{label}_boiler`. Auto-discovered users need no action.

---

## Subscribed Topics

### Command Topics

The firmware subscribes to `{TopTopic}/set/{UniqueId}/#` and processes commands published to sub-topics.

#### Direct Commands

While SAT is enabled the gateway refuses the heating commands `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`, `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=`, also when they come through one of the topics below, and the topic `otgw32/room_setpoint`. Hot water (`HW=`, `SW=`, `BW=`, `MW=`) and all other commands stay free. A refusal is counted in `ext_cmd_refused` of `GET /api/v2/sat/status`; there is no answer over MQTT (ADR-380).

| Topic Suffix | Payload | OT Command | Description |
| ------------ | ------- | ---------- | ----------- |
| `command` | `"TT=20.5"` | (raw) | Raw OTGW command string |
| `setpoint` | `"20.5"` | `TT=20.5` | Temporary temperature setpoint |
| `constant` | `"20.5"` | `TC=20.5` | Constant temperature setpoint |
| `outside` | `"12.0"` | `OT=12.0` | Outside temperature |
| `hotwater` | `"1"` | `HW=1` | Hot water on/off/push (`0`, `1`, `P`, other=auto) |
| `gatewaymode` | `"1"` / `"0"` / `"2"` / `"S"` / `"M"` / `"L"` / `"R"` | `GW=…` | Operating mode (see table below) |
| `setback` | `"15.0"` | `SB=15.0` | Setback temperature |
| `maxchsetpt` | `"80"` | `SH=80` | Max CH water setpoint (°C) |
| `maxdhwsetpt` | `"60"` | `SW=60` | Max DHW setpoint |
| `maxmodulation` | `"100"` | `MM=100` | Max modulation level |
| `ctrlsetpt` | `"55"` | `CS=55` | Control setpoint |
| `ctrlsetpt2` | `"0"` | `C2=0` | Control setpoint 2 |
| `chenable` | `"1"` | `CH=1` | Central heating enable |
| `chenable2` | `"0"` | `H2=0` | Central heating 2 enable |
| `ventsetpt` | `"50"` | `VS=50` | Ventilation setpoint |
| `coolingenable` | `"0"` / `"1"` | `CE=0` / `CE=1` | Cooling enable (bit2 of OT master status). Not persisted. |
| `summermode` | `"0"` / `"1"` | `SM=0` / `SM=1` | Summer mode (bit5 of OT master status). Persisted to flash. |
| `dhwblocking` | `"0"` / `"1"` | `BW=0` / `BW=1` | DHW blocking (bit6 of OT master status). Not persisted. |
| `coolinglevel` | `"50.0"` | `CC=50.0` | Cooling control signal (MsgID 7, 0-100%). Alias: `coolingcontrol`. |
| `coolingcontrol` | `"50.0"` | `CC=50.0` | Cooling control signal (MsgID 7, 0-100%). Alias for `coolinglevel`. |
| `ch1opermode` | `"0"`–`"15"` | `MH=x` | CH1 operating mode (lower nibble of MsgID 99 byte 4). Values 0-15 per OT spec. |
| `dhwopermode` | `"0"`–`"15"` | `MW=x` | DHW operating mode (lower nibble of MsgID 99 byte 3). Values 0-15 per OT spec. |
| `ch2opermode` | `"0"`–`"15"` | `M2=x` | CH2 operating mode (upper nibble of MsgID 99 byte 4). Values 0-15 per OT spec. |
| `remoterequest` | `"0"` | `RR=x` | Remote request (MsgID 4, WRITE_DATA). Value is the request code byte, 0 to 255; text is `SE`, above 255 is `OR`. On OT-Direct it is sent again when the boiler does not answer, three times in all. |
| `timesync` | `"HH:MM/DOW"` | `SC=HH:MM/DOW` | Time/day sync (MsgID 20). DOW is day-of-week 1-7. No response synthesized. |
| `printsummary` | `"0"` / `"1"` | `PS=0` / `PS=1` | Print summary mode. 1=suppress frame-by-frame output; emit periodic CSV summary. 0=resume normal output. |
| `msginterval` | `"500"` | `MI=500` | Time between two OpenTherm messages in ms (100-1275, default 1000; more than 1000 works as 1000). OTGW32 in standalone master mode only; persisted. Acknowledge value is in centiseconds (divide by 10). |
| `failsafe` | `"0"` / `"1"` | `FS=0` / `FS=1` | Fail safety, stored and answered like the PIC (there: a monitor-mode start after a watchdog reset). Persisted. No effect on OT-Direct. |
| `gpioa` | `"0"`-`"9"` | `GA=x` | GPIO-A function code. On OTGW32: stored locally and returned by PR=G query, but has no hardware effect. |
| `gpiob` | `"0"`-`"9"` | `GB=x` | GPIO-B function code. On OTGW32: stored locally and returned by PR=G query, but has no hardware effect. |
| `leda` | `"F"` | `LA=F` | LED A function code (B/C/E/F/H/M/O/P/R/T/W/X). Dedicated topic for `LA=`. |
| `ledb` | `"F"` | `LB=F` | LED B function code. |
| `ledc` | `"F"` | `LC=F` | LED C function code. |
| `ledd` | `"F"` | `LD=F` | LED D function code. |
| `lede` | `"F"` | `LE=F` | LED E function code. |
| `ledf` | `"F"` | `LF=F` | LED F function code. |
| `resetgateway` | `"1"` | *(hardware reset)* | Reset the OTGW PIC via the hardware reset pin. Payload must be exactly `"1"` (matches the HA-discovery button `payload_press`); any other payload is logged and ignored. Rate-limited to one reset per 5 seconds to absorb storms from misconfigured automations (TASK-668). No-op on OTGW32 (no PIC). |

**Gateway mode values (`gatewaymode` topic)**

| Payload | OT Command | Mode | Description |
|---------|-----------|------|-------------|
| `"1"` | `GW=1` | Gateway | Full gateway: scheduler + thermostat forwarding + overrides (default) |
| `"P"` | `GW=P` | Bypass | Thermostat direct to boiler via relay; OT-direct inactive. **Not available in this release:** no relay support in the firmware; the answer is `NG`. (`GW=0` is monitor.) |
| `"2"` or `"S"` | `GW=2` / `GW=S` | Master/Standalone | OTGW32 is the sole OT master; scheduler only, no thermostat expected. OTGW32 extension. |
| `"M"` | `GW=M` | Monitor | Transparent pass-through; all frames forwarded unmodified. OTGW32 extension. |
| `"L"` | `GW=L` | Loopback | Internal loopback test mode with simulated boiler responses; no hardware needed. OTGW32 extension. |
| `"R"` | `GW=R` | Reset | Full gateway reset: clears all transient state and restarts OT interfaces. OTGW32 extension. |

On standard PIC firmware, only `0` (monitor) and `1` (gateway) are recognized.

#### Advanced Commands

| Topic Suffix | Payload | OT Command | Description |
| ------------ | ------- | ---------- | ----------- |
| `temperaturesensor` | `"O=21.5"` | `TS=O=21.5` | Temperature sensor function (`O`=outside, `R`=return) |
| `addalternative` | `"12"` | `AA=12` | Re-enable a previously disabled schedule entry (MsgID 1-127) |
| `delalternative` | `"12"` | `DA=12` | Disable a schedule entry (MsgID 1-127) |
| `unknownid` | `"12"` | `UI=12` | Mark MsgID as unknown: gateway responds UNKNOWN_DATAID to thermostat. MsgIDs 0, 1, 3, 14, 17 and 25 are never marked |
| `knownid` | `"12"` | `KI=12` | Mark MsgID as known again; restore normal forwarding |
| `priomsg` | `"12"` | `PM=12` | Send MsgID on next cycle with priority (force immediate poll) |
| `setresponse` | `"18:1,230"` | `SR=18:1,230` | Set stored response override: gateway answers thermostat for MsgID with this data word, given as two decimal bytes (high, low). One value without a comma is a decimal byte up to 255; above that, or with a letter A-F, it is read as a hex data word |
| `clearrespons` | `"12"` | `CR=12` | Clear stored response override for MsgID |
| `setresponsemod` | `"12:0000"` | `RM=12:0000` | Set response modifier: the data word of the boiler's answer to this MsgID is replaced by this value before the thermostat gets it. ID 0-127 (1 to 3 digits), value 1 to 4 hex digits; anything else answers `BV` |
| `clearresponsemod` | `"12"` | `CM=12` | Clear response modifier for MsgID |
| `resetcounter` | `"HBS"` | `RS=HBS` | Reset a boiler energy/runtime counter (see table below) |
| `ignoretransitations` | `"0"` / `"1"` | `IT=0` / `IT=1` | Ignore transitions in OT signal (0=off, 1=on) |
| `overridehb` | `"0"` / `"1"` | `OH=0` / `OH=1` | Copy the MsgID 100 override flags into the high byte (0=off, 1=on, default 1 like the PIC; TASK-1961) |
| `forcethermostat` | `"I"` | `FT=I` | Force thermostat detection mode (mirrors PIC FT= command) |
| `voltageref` | `"3"` | `VR=3` | Voltage reference setting (stored locally, returned by PR=V) |
| `debugptr` | `"00"` | `DP=00` | Debug pointer: 2 or 3 hex digits, any other value answers `SE` as on the PIC (no-op; acknowledged as 3 digits, `DP: 000`, but has no effect on OTGW32) |
| `thermostatslaveparam` | `"11:0"` | `TP=11:0` | Read TSP/FHB thermostat slave parameter. Format: `MsgID:Index` (read) or `MsgID:Index=Value` (write). Valid MsgIDs: 11/13 (HC), 89/91 (DHW), 106/108 (solar). FHB entries (13, 91, 108) are read-only. A wrong number is refused and nothing is sent to the boiler. |

**Reset counter codes (`resetcounter` topic / `RS=` command)**

OTGW32 maps counter names to OT MsgIDs via WRITE_DATA with value 0. Any other payload answers `SE`, as on the PIC:

| Payload | OT MsgID | Counter |
|---------|----------|---------|
| `HBS` | 116 | Heat burner starts |
| `HPS` | 117 | Heat pump starts |
| `WPS` | 118 | Warm water pump starts |
| `WBS` | 119 | Warm water burner starts |
| `HBH` | 120 | Heat burner operating hours |
| `HPH` | 121 | Heat pump operating hours |
| `WPH` | 122 | Warm water pump operating hours |
| `WBH` | 123 | Warm water boiler operating hours |

**PR= query commands**

Sending `PR=X` returns the current value of register `X`. On OTGW32 these are synthesized from internal state; the responses are compatible with the PIC firmware format.

| Topic suffix | Payload | Returns | Description |
|--------------|---------|---------|-------------|
| `command` | `"PR=A"` | `PR: A=OpenTherm Gateway 6.8 OTGW32` | Banner in the PIC format, the board after the version; the version is the PIC command set OT-Direct implements (pyotgw and OTmonitor read it) |
| `command` | `"PR=M"` | `PR: M=G` / `M=M` / `M=P` / `M=S` / `M=L` | Current gateway mode: G=gateway, M=monitor, P=passthru (bypass), S=standalone, L=loopback |
| `command` | `"PR=O"` | `PR: O=T20.50` / `O=C20.50` / `O=N` | Room setpoint override: T=temporary (TT=), C=constant (TC=), lowercase `t`/`c` until the thermostat accepts it, N=none, `n` while a clear is pending; a `CS=` override reports N (TASK-1848) |
| `command` | `"PR=S"` | `PR: S=15.00` | Setback temperature (SB= value) |
| `command` | `"PR=W"` | `PR: W=0` / `W=1` / `W=A` | DHW override: 0=off, 1=on, A=auto |
| `command` | `"PR=G"` | `PR: G=00` | GPIO A+B function codes (stored locally, no hardware effect on OTGW32) |
| `command` | `"PR=I"` | `PR: I=00` | GPIO A+B input states (always `00` on OTGW32, no GPIO inputs) |
| `command` | `"PR=L"` | `PR: L=FXOMPC` | LED A–F function chars, PIC default `FXOMPC` (stored locally, no hardware effect on OTGW32) |
| `command` | `"PR=T"` | `PR: T=11` | Tweaks: two digits without separator, ignore transitions (`IT=`) then override high byte (`OH=`); both default 1 as on the PIC (TASK-1797, TASK-1961) |
| `command` | `"PR=D"` | `PR: D=O` | Temp sensor function (O=outside, R=return) |
| `command` | `"PR=P"` | `PR: P=Medium power` | Smart Power level towards the thermostat: `Low power`, `Medium power` or `High power` (TASK-1848) |
| `command` | `"PR=R"` | `PR: R=D` | Thermostat model: `D` (auto-detect, default) or `S`, `C`, `I` after `FT=` (TASK-1848) |
| `command` | `"PR=B"` | `PR: B=Apr  8 2026` | Firmware build date |
| `command` | `"PR=C"` | `PR: C=240` | CPU clock in MHz (ESP32-S3 at 240 MHz) |
| `command` | `"PR=Q"` | `PR: Q=P` / `Q=C` / `Q=W` / `Q=B` / `Q=E` | Reset cause: P=power-on, C=software(cold), W=watchdog, B=brownout, E=external |
| `command` | `"PR=N"` | `PR: N=10` | Message interval in centiseconds (100ms → N=10) |
| `command` | `"PR=V"` | `PR: V=3` | Voltage reference value |

**LED function codes (`LA=` through `LF=` commands)**

| Topic suffix | Payload | OT Command | Description |
|--------------|---------|------------|-------------|
| `command` | `"LA=F"` | `LA=F` | LED A function. On OTGW32: stored locally; returned by `PR=L`; no hardware LED effect. |
| `command` | `"LB=X"` | `LB=X` | LED B function. Same no-op note as LA=. |
| `command` | `"LC=O"` | `LC=O` | LED C function. Same no-op note as LA=. |
| `command` | `"LD=M"` | `LD=M` | LED D function. Same no-op note as LA=. |
| `command` | `"LE=P"` | `LE=P` | LED E function. Same no-op note as LA=. |
| `command` | `"LF=C"` | `LF=C` | LED F function. Same no-op note as LA=. |

All `LA=` through `LF=` commands are accepted and echoed back as a valid response on both PIC and OTGW32 builds. On OTGW32 they only update the internal state reported by `PR=L`; there is no physical LED hardware driven by these codes.

#### SAT Commands

SAT-specific commands are nested under the `sat/` sub-topic. All commands are subscribed under `{TopTopic}/set/{UniqueId}/sat/<subtopic>`.

**Core Control Commands:**

| Topic Suffix | Payload | Description |
| ------------ | ------- | ----------- |
| `sat/target` | `"21.5"` | Set SAT target room temperature (5.0-30.0 °C, persisted to flash) |
| `sat/climate_target` | `"21.5"` | The Home Assistant thermostat card's target (°C). While SAT is enabled it sets SAT's target like `sat/target` (and selects a preset with the same temperature); while SAT is off it sends `TT=<value>` as before (TASK-1979). The thermostat card in Home Assistant sends the bare number here |
| `sat/indoor_temp` | `"20.8"` | Push external indoor temperature. Valid for 5 minutes (setting `SATsensormaxage`): repeat it, for example every minute, also when it did not change. Do not send it retained: the broker would deliver an old value again after a reconnect. Frost protection never uses a retained value |
| `sat/outdoor_temp` | `"8.0"` | Push external outdoor temperature (expires after 1 hour) |
| `sat/enabled` | `"true"` / `"false"` | Enable or disable SAT controller |
| `sat/control_mode` | `"continuous"` / `"pwm"` / `"auto"` or `"0"` / `"1"` / `"2"`, or `"off"` | Ignored since this version, except `"off"`: SAT chooses between continuous and PWM by itself and the command only writes a log line. `"off"` switches SAT off (same as `sat/enabled` 0) |
| `sat/preset` | `"away"` / `"eco"` / `"comfort"` / `"sleep"` / `"activity"` / `"home"` | Activate a named preset |

**Window and Humidity Commands:**

| Topic Suffix | Payload | Description |
| ------------ | ------- | ----------- |
| `sat/window` | `"open"` / `"closed"` / `"1"` / `"0"` / `"ON"` | Window open/closed detection |
| `sat/valves_open` | `"true"` / `"false"` / `"1"` / `"open"` | Report TRV valves open state |

**Multi-Area Temperature:**

| Topic Suffix | Payload | Description |
| ------------ | ------- | ----------- |
| `sat/area/0` | `"21.3"` | Push area 0 temperature (°C) |
| `sat/area/1` | `"20.1"` | Push area 1 temperature (°C) |
| `sat/area/2` | `"19.8"` | Push area 2 temperature (°C) |
| `sat/area/3` | `"22.0"` | Push area 3 temperature (°C) |

**Multi-Zone Temperature Control:**

| Topic Suffix | Payload | Description |
| ------------ | ------- | ----------- |
| `sat/zone/<n>/room_temp` | `"20.5"` | Push room temperature for zone n (1-based index) |
| `sat/zone/<n>/setpoint` | `"21.0"` | Push setpoint for zone n (1-based index) |
| `sat/zone_count` | `"2"` | Set the number of extra rooms next to the main room (0-4, default 0 = none). State echo: `sat/zone_count` (retained) |
| `sat/zone_timeout_s` | `"600"` | Set zone inactivity timeout in seconds |

**Solar and Sun Elevation:**

| Topic Suffix | Payload | Description |
| ------------ | ------- | ----------- |
| `sat/sun_elevation` | `"32.5"` | Push sun elevation in degrees (from HA sun entity). Wins over the value computed from the weather latitude/longitude while younger than 1 hour; REST `sat/status` reports `sun_elevation_source` (TASK-2015) |
| `sat/solar_min_elevation` | `"12.0"` | Set minimum sun elevation for solar gain activation |
| `sat/weather_lat` | `"52.3702"` | Set the weather latitude (-90 to 90, persisted like the REST setting `satweatherlat`). A payload that is not one number inside the range is ignored, not clamped. Ignored while the location opt-out is set: clear `ui_locationoptout` first (a retained command, which the broker delivers at every subscribe, never ends the opt-out). State echo: `sat/weather_lat` (retained) |
| `sat/weather_lon` | `"4.8952"` | Set the weather longitude (-180 to 180, persisted like `satweatherlon`). Out-of-range or non-numeric payloads are ignored. Ignored while the location opt-out is set, like the latitude. State echo: `sat/weather_lon` (retained) |

**PV-surplus Boost (TASK-640):**

| Topic Suffix | Payload | Description |
| ------------ | ------- | ----------- |
| `sat/pv_surplus_w` | `"1800"` | Push the current PV surplus (W, 0-50000) |
| `sat/pv_boost_enabled` | `"1"` / `"0"` / `"true"` | Enable or disable the PV boost |
| `sat/pv_boost_threshold_w` | `"1500"` | Surplus threshold (W), setting `SATpvboostthresholdw` |
| `sat/pv_boost_hold_s` | `"120"` | Hold time (s), setting `SATpvboostholds` |
| `sat/pv_boost_delta_c` | `"1.0"` | Target raise (°C), setting `SATpvboostdeltac` |
| `sat/pv_boost_max_indoor_c` | `"23.0"` | Max room temperature for a boost (°C), setting `SATpvboostmaxindoorc` |
| `sat/pv_boost_max_duration_min` | `"240"` | Max boost duration (min), setting `SATpvboostmaxdurationmin` |
| `sat/pv_surplus_max_age` | `"21600"` | Max age of the pushed PV surplus (s, 60 to 86400), setting `SATpvsurplusmaxage` |

The OPV calibration commands (`sat/ovp_start`, `sat/ovp_stop`, `sat/ovp_value`, `sat/ovp_enabled`) were removed in TASK-891.6 and are ignored.

**PID Control and Maintenance:**

| Topic Suffix | Payload | Description |
| ------------ | ------- | ----------- |
| `sat/reset_integral` | (any) | Reset PID integral accumulator to zero |
| `sat/flush` | (any) | Flush short-lived data (PID integral + cycle statistics window) |
| `sat/confirm` | `"1"`, not retained | The outside controller still decides: starts the confirmation period of SAT again (ADR-439). A retained message is refused; it never switches SAT on |
| `sat/flush_threshold_h` | `"4"` | Configure auto-flush threshold in hours |

**Feature Switches (TASK-284, bound to HA switch entities):**

Payloads: `"true"` / `"false"`. Each of these corresponds to one of the auto-discovered SAT switches (see SAT Discovery Entities).

| Topic Suffix | Bound SAT setting | Description |
| ------------ | ----------------- | ----------- |
| `sat/solar_gain` | `SATsolargain` | Enable solar gain compensation |
| `sat/summer_simmer` | `SATsummersimmer` | Enable summer simmer suppression |
| `sat/multi_area` | `SATmultiarea` | Enable multi-area temperature averaging |
| `sat/simulation` | `SATsimulation` | Enable simulation mode |
| `sat/window_detection` | `SATwindowdetect` | Enable automatic window detection |
| `sat/overshoot_protection` | `SATovershootprotection` | PWM overshoot protection: CS override in the PWM phases (default on) |
| `sat/push_setpoint` | `SATpushsetpoint` | Enable pushing setpoint changes to boiler |
| `sat/external_temp` | `SATexternaltemp` | Prefer the MQTT/REST indoor temperature (`sat/indoor_temp`) over the thermostat room temperature. State: `sat/external_temp_enable` |
| `sat/room_source` | `SATroomsource` | Primary room temperature source: `auto`, `thermostat`, `external`, `ble` or `areas`. State: `sat/room_source` (TASK-3011) |
| `sat/follow_thermostat` | `SATfollowthermostat` | A room setpoint change on the thermostat (MsgID 16) becomes the SAT target and clears an active preset. Defaults to the push-setpoint value on units with no stored value |
| `sat/curve_self_tune` | `SATcurveselftune` | Heating curve self-tune on/off (default on): SAT decides after every counted hour, once the window holds 12 counted hours of clean heating, and changes the curve slope by 0.05; a change empties that window, so two steps are at least 12 counted hours apart (ADR-205, ADR-260). State: `sat/curve_self_tune_enable` |
| `sat/fireplace_mode` | `SATfireplace` | Fireplace mode (default off): SAT sends only the heating curve value to the control loop, P/I/D 0, exactly as with a missing room temperature. For a room with a stove or air conditioner. The room temperature stays shown |
| `sat/preset_sync` | `SATpresetsync` | Enable HA preset-sync subscription |
| `sat/dhw_enabled` | `SATdhwenabled` | Enable DHW heating |
| `sat/dhw_enable` | `SATdhwenable` | Master hot-water enable (`HW=`); only acted on with a storage tank (MsgID 3 HB3). Its switch is discovered only then |

`sat/mqtt_fallback` (key `SATmqttfallback`) is a settings command, not an auto-discovered switch, and has no Home Assistant entity. "Take over when MQTT is lost": after more than 5 minutes without MQTT, SAT controls the boiler until MQTT is back; off (default): the thermostat keeps control. It only starts after MQTT was connected at least once since boot, so a simultaneous power cut of broker and OTGW does not trigger it. Switching SAT off yourself during the outage ends the takeover and it does not restart until MQTT has been back. Also settable through `POST /api/v2/settings` (`satmqttfallback`).

**Heating System Select (TASK-284):**

| Topic Suffix | Payload | Description |
| ------------ | ------- | ----------- |
| `sat/heating_system` | `"0"` / `"1"` / `"2"` / `"3"` | Heating system type (0=auto, 1=radiators, 2=heat pump, 3=underfloor). Bound to `SATsystem`. |

**Other Settings Commands (tuning and thresholds):**

These topics update the matching SAT setting directly. Payloads are numeric strings unless noted.

| Topic Suffix | Bound SAT setting | Notes |
| ------------ | ----------------- | ----- |
| `sat/heating_curve_coeff` | `SATcoefficient` | Heating curve coefficient (state echo: `sat/heating_curve_coeff`; the state topic `sat/heating_curve` is the computed curve value). Renamed from `sat/heating_curve` in TASK-1485, no alias: the old command is ignored. The REST setting `POST /api/v2/sat/settings/heating_curve_coeff` uses the same name since TASK-1496 |
| `sat/interval` | `SATinterval` | Control loop interval (seconds) |
| `sat/pwm_switch_margin` | `SATpwmswitchmargin` | PWM switch margin (°C, default 3.0) |
| `sat/manufacturer` | `SATmanufacturer` | Boiler manufacturer as a number (0 = automatic); a name is ignored |
| `sat/max_modulation` | `SATmaxmodulation` | Max relative modulation % (0 to 100; 100 = no cap). Caps every `MM=` SAT sends. Home Assistant discovers it as the number entity `SAT Max Relative Modulation` (0 to 100, step 1); the SAT page has a slider for it in the Central Heating Settings card (TASK-1514) |
| `sat/dhw_setpoint` | `SATdhwsetpoint` | DHW setpoint (°C) |
| `sat/max_setpoint` | `SATmaxsetpoint` | Max flow setpoint (MaxTSet) (°C, 20 to 80; 0 = not chosen). A chosen value is sent to the boiler as `SH=` (MsgID 57) when it changes and once after a restart; nothing is sent while 0. Home Assistant discovers it as the number entity `SAT Max Flow Setpoint` (20 to 80, step 1) |
| `sat/flame_off_offset` | `SATflameoffset` | Setpoint offset when flame is off |
| `sat/min_start_setpoint` | `SATminstartsetpoint` | Minimum start setpoint (°C, 10 to 80, default 22) |
| `sat/flow_offset` | `SATflowoffset` | Continuous mode max setpoint drop (°C) |
| `sat/summer_threshold` | `SATsummerthreshold` | Summer simmer outdoor threshold (°C) |
| `sat/summer_min_hours` | `SATsummerminhours` | Hours above threshold to activate summer mode |
| `sat/ble_enable` | `SATbleenable` | Enable BLE sensor (ESP32 only) |
| `sat/ble_mac` | `SATblemac` | BLE sensor MAC address, such as `AA:BB:CC:DD:EE:FF`; empty clears the choice, any other text is ignored (TASK-3850) |
| `sat/ble_failover` | `SATblefailover` | When the chosen BLE sensor goes stale, use another fresh sensor from the roster |
| `sat/ble_interval` | `SATbleinterval` | BLE poll interval (s) |
| `sat/preset_sync_topic` | `SATpresetsynctopic` | Preset-sync MQTT topic to subscribe to |
| `sat/multi_area_count` | `SATmultiareacount` | Number of multi-area inputs |
| `sat/mod_sup_delay` | `SATmodsupdelay` | Modulation suppression delay |
| `sat/mod_sup_offset` | `SATmodsupoffset` | Modulation suppression offset |
| `sat/boiler_capacity` | `SATboilercapacity` | Highest boiler output (kW); MsgID 15 wins |
| `sat/dhw_capacity` | `SATdhwcapacity` | DHW capacity (kW), 0 = use boiler capacity |
| `sat/boiler_min_power` | `SATboilerminpower` | Lowest boiler output (kW); MsgID 15 wins, 0 = unknown: 20 % of the maximum |
| `sat/target_temp_step` | `SATtempstep` | Target temperature step (°C) |
| `sat/min_pressure` | `SATminpressure` | Min pressure alarm threshold (bar) |
| `sat/max_pressure` | `SATmaxpressure` | Max pressure alarm threshold (bar) |
| `sat/max_pressure_drop` | `SATmaxpressdrop` | Max acceptable pressure drop rate |
| `sat/preset_comfort` | `SATpresetcomfort` | Comfort preset temperature |
| `sat/preset_eco` | `SATpreseteco` | Eco preset temperature |
| `sat/preset_away` | `SATpresetaway` | Away preset temperature |
| `sat/preset_sleep` | `SATpresetsleep` | Sleep preset temperature |
| `sat/preset_activity` | `SATpresetactivity` | Activity preset temperature |
| `sat/preset_home` | `SATpresethome` | Home preset temperature |
| `sat/sensor_max_age` | `SATsensormaxage` | Max age of the external room temperature (s, 60 to 86400), default 300 |
| `sat/error_monitoring` | `SATerrormon` | Error-monitoring flag. Stored and published as `sat/error_monitoring`; it has no other effect today |
| `sat/heating_mode` | `SATheatingmode` | Heating mode: `"eco"`, `"comfort"`, or numeric |
| `sat/cycles_per_hour` | `SATcyclesperhour` | PWM cycles per hour for gas boilers and hybrids: 3 or 4, default 3 (2 and lower store 3, 5 and higher store 4) |
| `sat/after_stop` | `SATafterstop` | Experimental (ADR-374): after a heating stop that paused PWM, `0` = continue in PWM (default), `1` = start in continuous |
| `sat/valve_offset` | `SATvalveoffset` | Valve offset (-1 to 1). Stored and published; the control loop does not use it today |
| `sat/solar_freeze_integral` | `SATsolarfreezeint` | Freeze PID integral during solar gain |

The full list of SAT topics, with payload formats, is in [SAT (Smart Autotune Thermostat)](#sat-smart-autotune-thermostat) above; setting ranges and defaults are in the SAT chapter of the user manual (`docs/manuals/en/ch05-sat-thermostat.md`).

**Example**  - Set SAT target to 21.5°C:
```bash
mosquitto_pub -h mqtt-broker -t "OTGW/set/otgw-AABBCCDDEEFF/sat/target" -m "21.5"
```

**Example**  - Push room temperature from external sensor:
```bash
mosquitto_pub -h mqtt-broker -t "OTGW/set/otgw-AABBCCDDEEFF/sat/indoor_temp" -m "20.8"
```

**Example**  - Activate the Away preset:
```bash
mosquitto_pub -h mqtt-broker -t "OTGW/set/otgw-AABBCCDDEEFF/sat/preset" -m "away"
```

**Example**  - Disable SAT:
```bash
mosquitto_pub -h mqtt-broker -t "OTGW/set/otgw-AABBCCDDEEFF/sat/enabled" -m "false"
```

#### OTGW32 Commands (OT-direct)

OTGW32-specific commands are nested under the `otgw32/` sub-topic. All commands are subscribed under `{TopTopic}/set/{UniqueId}/otgw32/<subtopic>`. These are only processed on OTGW32 builds (`HAS_DIRECT_OT=1`); on standard PIC firmware, they are ignored.

| Topic Suffix | Payload | Description |
| ------------ | ------- | ----------- |
| `otgw32/room_temp` | `"20.8"` | Push room temperature to OT-direct engine |
| `otgw32/room_setpoint` | `"21.0"` | Push room setpoint to OT-direct engine. Refused while SAT is enabled, like `BS=`; a value from before is cleared when SAT is turned on (TASK-3781) |

Both take one number from -40 to 127, such as `21` or `20.5`, with a point as the decimal separator and without a unit. Any other message, such as `unavailable`, an empty message, `20,5` or `21.5 °C`, is ignored (TASK-3808) and the value you sent before stays in force.

- `room_temp` is valid for 5 minutes (TASK-3771). Repeat it, for example every minute, also when it did not change. Send it without the retain flag: a retained `room_temp`, the copy the broker hands out after every reconnect, is ignored, because the broker does not say how old it is. So after a restart the boiler gets no room temperature over this topic until your next message. After 5 minutes without a new value the gateway stops, as with `RT=0`: the value of a connected thermostat goes to the boiler again, and without a thermostat the gateway sends no room temperature. OpenTherm has no message to take a value back, so the boiler may go on with the last one; we did not verify what boilers do. A value set with the command `RT=` has no time limit. The last one you send counts, over MQTT or with `RT=`.
- `room_setpoint` has no time limit: the gateway keeps passing it to the boiler until a new value arrives, SAT is turned on or the gateway restarts, also when your sender stays away.

**Example** -- Push room temperature to OTGW32:
```bash
mosquitto_pub -h mqtt-broker -t "OTGW/set/otgw-AABBCCDDEEFF/otgw32/room_temp" -m "20.8"
```

#### Gateway Commands (`otgw/`)

Commands for the gateway's own functions are nested under the `otgw/` sub-topic: `{TopTopic}/set/{UniqueId}/otgw/<subtopic>`. They do not need an OT command interface (a PIC or OT-Direct), so every board accepts them. The sub-topic is matched case-insensitively.

| Topic Suffix | Payload | Description |
| ------------ | ------- | ----------- |
| `otgw/reset_water_total` | (any) | Reset the DHW water total (`dhw_water_total`) to 0 in RAM and in `/dhw_water.json`, then publish `0.0` (ADR-176). The reset waits while an upgrade runs or LittleFS is unavailable, and the `0.0` goes out only while MQTT can publish (see [DHW Water Total](#dhw-water-total-energy-dashboard), **Reset**). The MQTT half of `POST /api/v2/otgw/reset_water_total`. Publish it without the retain flag. A reset that arrives as a retained message, the copy the broker hands out after every reconnect, is ignored, so it cannot zero the total again; a reset published with the retain flag while the gateway is offline therefore does nothing. |

**Example** -- Reset the DHW water total:
```bash
mosquitto_pub -h mqtt-broker -t "OTGW/set/otgw-AABBCCDDEEFF/otgw/reset_water_total" -m "1"
```

#### Alternative Topic Names

Commands can also be sent using the two-letter OTGW command codes directly as topic suffixes. For example, `TT`, `TC`, `OT`, etc.

### Home Assistant Status

| Topic | Description |
| ----- | ----------- |
| `homeassistant/status` | Monitors HA lifecycle (`online`/`offline`). An `offline` arms the handler; the next `online` calls `requestMQTTRepublishAll()`, so each OT value re-publishes when its frame next arrives (ADR-174). Discovery configs are not re-published: they are retained on the broker. An `online` without a preceding `offline`, such as a retained birth message replayed on reconnect, only logs a telnet debug line. The `mqttharebootdetection` setting has no effect on this. |

---

## Home Assistant Auto-Discovery

The firmware supports Home Assistant MQTT auto-discovery, publishing discovery configuration messages to the `{haprefix}/` topic tree (default: `homeassistant/`).

### Architecture: Streaming Discovery

Discovery configs are no longer built from a filesystem template (`data/mqttha.cfg`, now archived under `docs/archive/`). The source of truth is the streaming compose functions in `src/OTGW-firmware/MQTTHaDiscovery.cpp`, which build each config directly into MQTT publish frames via a two-pass (MEASURE then WRITE) `MqttJsonWriter`. This eliminates the historical `sLine[1200]` staging buffer and avoids file I/O during discovery.

Each discovery publish uses `client.beginPublish()` with `retain = true`, so HA receives a full retained config per entity.

### Discovery Configuration

Discovery topics follow the pattern:

```
{haprefix}/{component}/{node_id}/{object_id}/config
```

Where:

- `{haprefix}` = `settings.mqtt.sHaprefix` (default: `homeassistant`)
- `{component}` = HA component type (`sensor`, `binary_sensor`, `switch`, `select`, `climate`, `number`)
- `{node_id}` = `settings.mqtt.sUniqueid` (default: `otgw-{MAC}`)
- `{object_id}` = unique identifier for the entity

### Entity Inventory

The firmware emits the following entity categories (`MQTTHaDiscovery.cpp` and the discovery loop in `MQTTstuff.ino` on `dev`):

| Component | Count | Source | Notes |
|-----------|-------|--------|-------|
| `sensor` | 405 (`MQTT_HA_SENSOR_COUNT`) | PROGMEM table `mqttHaSensors[]` (indexed via `mqttHaSensorIndex[256]`) | Covers all OT numeric fields, status decoding, RBP, VH, solar, SAT sensor fan-out |
| `binary_sensor` | 114 (`MQTT_HA_BINSENSOR_COUNT`) | PROGMEM table `mqttHaBinSensors[]` (first 77 rows indexed via `mqttHaBinSensorIndex[256]`) | Master/slave status bits, ASF flags, SAT health binaries. 37 of these rows have HA-core-style alias siblings (ADR-106); the discovery streamer publishes exactly one of the two name sets depending on `settings.mqtt.bUseLegacyOtTopics`. 25 rows carry a `device_class` since TASK-2971.2: `running` (flame, central heating, hot water, cooling), `problem` (fault flags) and `connectivity` (boiler and thermostat connected). The payload values stay `ON`/`OFF`; only the words Home Assistant shows change. |
| `climate` | 2 | `streamClimateDiscovery(idx=0/1)` | 0 = Thermostat, 1 = DHW Control |
| `number` | 1 | `streamNumberDiscovery()` | `Toutside_override` slider |
| `switch` (SAT, TASK-284) | 15 (`SAT_HA_SWITCH_COUNT`) | `streamSatSwitchDiscovery(idx=0..14)` | See list below; idx 10 (`dhw_enable`) only when the boiler reports a storage tank (MsgID 3 HB3) |
| `select` (SAT, TASK-284) | 2 (`SAT_HA_SELECT_COUNT`) | `streamSatSelectDiscovery(idx=0..1)` | `sat_heating_system` (options `"0"`..`"3"`), `sat_preset` (TASK-1490) |
| `button` (PIC control) | 1 | `streamButtonDiscovery()` | `resetgateway` - pseudo-ID 244 |
| `select` (PIC control) | 8 | `streamSelectDiscovery(idx=0..7)` | `gpioa`/`gpiob` + `leda`–`ledf` - pseudo-ID 244 |
| `sensor` (Dallas) | runtime | `streamDallasSensorDiscovery()` via `configSensors()` | Published per detected 1-Wire address |

The SAT switch and select entries piggyback on OT pseudo-ID 0 in the discovery bitmap (they are streamed alongside the climate entities and marked done together with ID 0). The number entity is marked done with OT ID 27.

#### PIC Control Entities (pseudo-ID 244)

Published unconditionally via the discovery drip, like the other PIC pseudo-IDs (249/250) on this dual-target branch (the TASK-543 gating decision): the entity is always discovered, and the set-commands plus the `otgw-pic/settings/*` state topics are PIC-gated at their source (ignored / not updated when no PIC is present; no-op on OTGW32). They appear under the OTGW device card in Home Assistant.

- **Button** `resetgateway` → `{set}/resetgateway` (`entity_category: config`, `payload_press: "1"`, hardware PIC reset). The handler enforces the same payload (`"1"`) and adds a 5-second rate-limit so a misconfigured automation cannot storm the PIC (TASK-668).
- **Selects** `gpioa`/`gpiob` (options `0`–`7`, state `otgw-pic/settings/gpio`, `value_template {{ value[0|1] }}`) and `leda`–`ledf` (options `B C E F H M O P R T W X`, state `otgw-pic/settings/led`, `value_template {{ value[0..5] }}`); command topics `{set}/{gpioa|…|ledf}`.

#### DHW Water Total (faux id 241)

One `sensor`: name "DHW Water Total", `device_class: water`, `unit_of_measurement: L`, `state_class: total_increasing`, icon `mdi:water`, state topic `<TopTopic>/value/<node_id>/dhw_water_total`, `uniq_id` `<node_id>-sensors_dhw_water_total`. Home Assistant accepts `water` with `L` and `total_increasing` as an Energy dashboard water source. Faux id 241 routes to the `sensors_` source prefix like the S0 counter, so the unique id does not change with the OT engine (`pic_` or `otd_`), which can differ between boots on a combo board in auto mode.

The entity is announced just in time (ADR-182), as on the 1.x line: only after a MsgID 19 frame has decoded on this boot. The first 60 s publish after that queues the config, and from then on `queueNonOTDiscoveryIds()`, the ADR-171 helper, queues 241 again on MQTT start, the broker-restart heuristic and every `markAllMQTTConfigPending()`, which skips 241 in its table walk so the helper alone decides. On a gateway whose bus never carries MsgID 19, and on a PIC gateway in PS=1 mode, the entity does not appear. A build that announced it at boot (2.0.0 alphas before ADR-182) left a retained config on the broker; Home Assistant keeps that entity until it is removed there. The 1.x line announces the same fields under faux id 243 with `uniq_id` `<node_id>-dhw_water_total`; on this line 243 is the OTDirect flame metrics id, and every `uniq_id` carries the ADR-140 source prefix.

### Discovery Modes

Since 2.0.0 (ADR-100) per-MsgID configs are JIT by default. The paths below queue IDs by setting a pending bit; the `loopMQTTDiscovery()` drip publishes the configs of one pending ID per tick.

1. **MQTT start** (`startMQTT()`: boot, a saved MQTT or hostname setting, WiFi reconnect, a switch to Ethernet, or the telnet `r` key while MQTT is down): the done and pending bitmaps are cleared and only the non-OT set is queued for the drip. That set is climate (ID 0), the outside-temperature number (ID 27) and pseudo-IDs 241 to 255: the DHW water total, hvac companions, OTDirect flame metrics, PIC controls, S0, Dallas, heap statistics, firmware info, PIC info, PIC settings, diagnostics and the four SAT groups. Other OT MsgIDs are not queued here. The one exception is a pending device-topology migration (TASK-648): then the full set is queued instead, here and in the broker-restart heuristic below. The broker retains the discovery configs already published, so a Home Assistant restart re-loads them from the broker. The firmware then re-sends values, not configs (ADR-174).

2. **JIT discovery (on OT message)**: when a valid OT frame arrives and the config of its MsgID is not yet marked published, `processOT()` sets the pending bit for that MsgID. It publishes nothing itself: the drip publishes the config on a later tick and then marks it published. The PS=1 summary path and the Dallas sensor poll queue their IDs the same way. A MsgID that never appears on the bus is still queued by every call to `markAllMQTTConfigPending()`: items 4 and 5, a verify run that finds configs missing, an `MQTTuseLegacyOtTopics` toggle and a pending topology migration.

3. **Broker restart heuristic**: in the MQTT connect handler, if the firmware was offline for more than `MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS` (5 minutes), the done and pending bitmaps are cleared, the non-OT set is re-queued and `requestMQTTRepublishAll()` resets the value trackers. JIT (item 2) then queues each OT MsgID again when its next frame arrives, and the drip re-publishes it. This recovers from a broker reinstall or persistence loss without the boot-time storm of pre-2.0.0 builds. After a shorter outage the connect handler does nothing more. A reconnect by the firmware's WiFi state machine still runs `startMQTT()` (item 1), whatever the outage length.

4. **Manual force**: `POST /api/v2/otgw/discovery`, `POST /api/v2/discovery/republish` (60-second cooldown) or the `F` key on the telnet debug console. All three call `markAllMQTTConfigPending()`. It marks every ID that has a discovery table entry, seen on the bus or not, plus the non-OT set. The drip re-publishes them over the following minutes.

5. **Daily re-announce** (ADR-170): once a day the firmware calls `markSeenMQTTConfigPending()` on its own. It marks only the real OT IDs that carried a value on this bus (TASK-3579), plus the non-OT set. See [Daily discovery re-announce](#daily-discovery-re-announce-adr-170).

6. **One-time orphan cleanup** (TASK-3582, 2.x port of 1.x TASK-3577, GH #711): configs that older firmware left retained for OT IDs this bus never carried are emptied with a zero-byte retained publish, one OT ID per drip tick, only on a tick with no discovery publish pending. OT ID 0 and 27 are never removed. It runs once by itself, one hour after boot when a bus map was read from `/ot-thermo.json` or `/ot-boiler.json` (else after 24 hours; marker file `/disc-cleanup.done`), and on demand through `POST /api/v2/discovery/cleanup`. An ID seen later is announced again by JIT discovery (item 2).

The `loopMQTTDiscovery()` drip publishes one pending ID per tick: every 2 seconds, or every 10 seconds under heap pressure. It takes the lowest pending ID first. One ID can carry several configs. The drip skips its tick during a Status-frame burst and the cooldown after it.

### Source-Separated Discovery

When `settings.mqtt.bSeparateSources` is enabled, discovery entries with source-template placeholders are expanded into two source-variant entities matching the worldview routing model (ADR-096) and topic shape (ADR-097), additive to the always-advertised canonical entity:

- `{entity}` - canonical (boiler-side worldview), always advertised regardless of `bSeparateSources`. ADR-097 dropped ADR-095's mutual-exclusion rule because the canonical and source variants now have non-overlapping `state_topic`s.
- `{entity}_thermostat` - value the thermostat sees (its sent write or its received read response, including any gateway-faked answer). State topic: `{base}/value/{id}/{label}_thermostat`.
- `{entity}_boiler` - value the boiler sees (its received write, including any gateway override, or its sent read response). State topic: `{base}/value/{id}/{label}_boiler`.

There is no `{entity}_gateway` variant; gateway override is observable via divergence between the two source-variant topics.

### SAT Discovery Entities

SAT entities are announced with the non-OT discovery IDs 251 to 255 (`queueNonOTDiscoveryIds()` in `MQTTstuff.ino`), and the SAT switches and select with the climate pass (ID 0). They all sit on the SAT device route (`HaDevice::Sat`). The tables list each entity by its state topic suffix under `%mqtt_pub_topic%`. Most `sat/*` state topics are only published while SAT is enabled, so these entities read `unknown` until then.

Not every `sat/*` topic has an entity. The audit in [`docs/sat/sat-ha-entity-audit.md`](../sat/sat-ha-entity-audit.md) (TASK-1486) lists the 91 published `sat/*` state topics without one, with a decision per topic: add an entity, MQTT-only, or open.

**Thermostat climate entity:** there is no separate SAT climate entity. The thermostat climate entity (`<HaPrefix>/climate/<node>/climate/config`) keeps its unique id and carries `json_attributes_topic` = `sat/climate_attributes`. Since TASK-1979 (ADR-248) it follows SAT while SAT is enabled: the target command goes to `set/<node>/sat/climate_target` (bare value, `{{ value }}`), the target and current temperature come from `sat/climate_target` and `sat/climate_current`, and the presets `comfort`, `eco`, `away`, `sleep`, `activity` and `home` use `set/<node>/sat/preset` and `sat/preset` (`none` is not listed, Home Assistant refuses it). While SAT is off `sat/climate_target` and `sat/climate_current` carry `TrSet` and `Tr`, and the card sends `TT=` as before. The two state topics are forced out again on every SAT enable or disable and on a full republish (Home Assistant online), and are re-sent at least every 300 s when unchanged, like `hvac_mode`. `min_temp` is 5 C. The mode (off/heat/cool) stays read-only; the discovery payload does not change when SAT is switched.

**Sensor entities, SAT control (ID 252):**

| State topic | Unit | Notes |
|-------------|------|-------|
| `sat/target` | °C | Target room temperature |
| `sat/mode` | - | Actual control mode (off/continuous/pwm) |
| `sat/setpoint` | °C | Flow setpoint sent to the boiler |
| `sat/heating_curve` | °C | Heating curve value |
| `sat/pid_output` | °C | `json_attributes_topic` = `sat/pid_attributes` |
| `sat/error` | °C | PID error |
| `sat/room_temp` | °C | Room temperature used by the PID |
| `sat/outside_temp` | °C | Outside temperature used by the heating curve |
| `sat/pid_p`, `sat/pid_i`, `sat/pid_d` | °C | PID terms |
| `sat/raw_derivative` | - | Raw derivative |
| `sat/kp`, `sat/ki`, `sat/kd` | - | PID gains |
| `sat/boiler_status` | - | Boiler status name |
| `sat/cycle_class` | - | `json_attributes_topic` = `sat/cycle_attributes` |
| `sat/pwm_duty` | % | `value_template` multiplies the raw 0-1 value by 100 |
| `sat/duty_ratio` | % | Raw 0-1 value x 100 |
| `sat/overshoot_fraction` | % | Raw 0-1 value x 100 |
| `sat/cycle_phase` | - | Cycle phase |
| `sat/pwm_switch_margin` | °C | PWM switch margin |
| `sat/cycles_this_hour` | - | `state_class` `measurement` (rolling-hour count, falls as starts leave the hour) |
| `sat/pwm_last_cmd_on_s`, `sat/pwm_last_ignition_delay_s`, `sat/pwm_last_flame_on_s` | s | Diagnostic; last closed PWM ON phase (TASK-1880) |
| `sat/pwm_last_ignited` | - | Diagnostic; 1 lit, 0 never lit (TASK-1880) |
| `sat/pwm_phases_not_ignited` | - | Diagnostic; `state_class` `total_increasing`, resets at boot (TASK-1880) |
| `sat/4h_cycles` | - | 4-hour cycle count |
| `sat/4h_avg_on_sec`, `sat/4h_avg_off_sec` | s | 4-hour averages |
| `sat/4h_avg_flow_temp` | °C | 4-hour average flow temperature |
| `sat/4h_duty_ratio`, `sat/4h_overshoot_fraction`, `sat/4h_underheat_fraction` | % | Raw 0-1 value x 100 |
| `sat/4h_flow_ret_delta_p50`, `sat/4h_flow_ret_delta_p90` | °C | Flow-return difference percentiles |
| `sat/power` | kW | `device_class` `power`, `state_class` `measurement` (TASK-1276) |
| `sat/energy_total` | kWh | `device_class` `energy`, `state_class` `total_increasing` for the HA Energy dashboard (TASK-1276) |
| `sat/energy_estimated_kwh` | kWh | Name "SAT Estimated Gas Input"; `device_class` `energy`, `state_class` `total_increasing`. Published only when `satboilerratedkw` > 0, so the entity reads `unknown` until then (TASK-1276) |

**Sensor entities, BLE, pressure and weather (ID 253):**

| State topic | Unit | Notes |
|-------------|------|-------|
| `sat/ble_temp` | °C | BLE temperature of the selected sensor (ESP32 only) |
| `sat/ble_humidity` | % | BLE humidity of the selected sensor (ESP32 only) |
| `sat/ch_pressure` | bar | CH water pressure |
| `sat/weather/temperature`, `sat/weather/apparent_temp` | °C | Weather |
| `sat/weather/humidity` | % | Weather |
| `sat/weather/wind_speed`, `sat/weather/wind_gusts` | m/s | `value_template` converts the published km/h to m/s |
| `sat/weather/wind_direction` | ° | Weather |
| `sat/weather/cloud_cover` | % | Weather |
| `sat/weather/pressure_msl` | hPa | Weather |
| `sat/weather/precipitation`, `sat/weather/rain` | mm | Weather |
| `sat/weather/snowfall` | cm | Weather |
| `sat/weather/weather_code` | - | WMO weather code |

**Sensor entities, diagnostic category (ID 251):**

| State topic | Unit | Notes |
|-------------|------|-------|
| `sat/ble_sensor_rssi` | dBm | BLE RSSI; device_class `signal_strength`, state_class `measurement` (TASK-1462) |
| `sat/ble_battery` | % | BLE battery |
| `sat/ble_sensor_count` | - | BLE sensors seen |
| `sat/ch_pressure_status` | - | `ok` / `low` / `high` |

**Sensor entities, flame status and state (ID 254):**

| State topic | Device class | Unit | Category | Notes |
|-------------|--------------|------|----------|-------|
| `sat/flame_status` | - | - | - | Flame status string |
| `sat/requested_setpoint` | temperature | °C | - | `state_class` `measurement` (TASK-1490; thermo-nova `sensor.py:71`) |
| `sat/heating_curve_recommendation` | - | - | - | Lower-case recommendation string (TASK-1490; thermo-nova `sensor.py:299`) |
| `sat/manufacturer` | - | - | diagnostic | Detected boiler manufacturer name (TASK-1490; thermo-nova `sensor.py:402`) |
| `sat/pressure_drop_rate` | - | bar/h | diagnostic | `state_class` `measurement`; the input of `pressure_health` (TASK-1490) |

`sat/consumption` (m³/h, ID 252) was already announced by TASK-1506. `sat/max_setpoint` is the number entity `sat_max_setpoint` (TASK-1373), so it gets no extra sensor.

**Binary sensor entities:**

| State topic | Device class | Payloads | Notes |
|-------------|--------------|----------|-------|
| `sat/active` | - | `true` / `false` | SAT actively controlling |
| `sat/safety_tripped` | problem | `true` / `false` | Safety shutdown |
| `sat/flame_health` | problem | `ON` / `OFF` | ON = flame problem |
| `sat/valves_open` | - | `true` / `false` | TRV valves reported open |
| `sat/device_health` | problem, diagnostic | `ON` / `OFF` | ON = insufficient boiler data (TASK-1490, after TASK-1485) |
| `sat/cycle_health` | problem, diagnostic | `ON` / `OFF` | ON = cycle problem (TASK-1490) |
| `sat/pressure_health` | problem, diagnostic | `ON` / `OFF` | ON = pressure problem (TASK-1490, after TASK-1485) |
| `sat/setpoint_sync`, `sat/modulation_sync`, `sat/ch_sync` | problem, diagnostic | `ON` / `OFF` | ON = the boiler does not follow the commanded value (TASK-1490) |
| `sat/window_open` | window | `true` / `false` | Window detection state (TASK-1490) |
| `sat/fallback_active`, `sat/room_temp_lost`, `sat/ot_link_lost`, `sat/no_ignition`, `sat/heating_failure`, `sat/push_refused`, `sat/sh_rejected` | problem, diagnostic | `true` / `false` | SAT handed control back, and its causes (TASK-1490, audit section 2) |
| `sat/confirm_state` | problem, diagnostic | template: `ON` at `expired`, else `OFF` | SAT switched itself off because the outside controller no longer confirmed (ADR-439) |
| `sat/ble_temp_valid` | none, diagnostic (ID 251) | `true` / `false` | The BLE temperature reading is valid and not stale. Announced as a sensor before TASK-1462; the old `sensor/<node>/sat_sat_ble_temp_valid` config is emptied (retained) by every SAT discovery pass |
| `sat/weather/is_day` | - | `1` / `0` | Daylight (ID 253) |

**Multi-zone entities (ID 255):** for each configured zone n, and for a zone that still has fresh data: `sat_zone_<n>_active` (binary sensor, `sat/zone/<n>/active`, `true` / `false`), `sat_zone_<n>_output` and `sat_zone_<n>_error` (sensors, °C, `sat/zone/<n>/output` and `sat/zone/<n>/error`).

**PV-surplus boost entities (ID 255, TASK-640):** always announced: switch `sat_pv_boost_enabled` (state and command `sat/pv_boost_enabled`, payloads `1` / `0`) and numbers `sat_pv_boost_threshold_w` (100-10000 W), `sat_pv_boost_hold_s` (30-600 s), `sat_pv_boost_delta_c` (0.5-5 °C), `sat_pv_boost_max_indoor_c` (18-28 °C), `sat_pv_boost_max_duration_min` (30-1440 min), each with state and command topic `sat/pv_boost_*`. Only while PV boost is on: sensors `sat_pv_surplus_w` (W) and `sat_pv_boost_applied_c` (°C), binary sensor `sat_pv_boost_active`.

**BLE per-MAC entities:** see "Home Assistant auto-discovery" under BLE Temperature Sensor.

The topics `sat/estimated_room`, `sat/current_modulation`, `sat/pressure`, `sat/error_mean`, `sat/error_stddev`, `sat/thermal_*`, `sat/indoor_rise_rate`, `sat/curve_recommendation`, `sat/summer_*`, `sat/pressure_alarm`, `sat/modulation_reliable`, `sat/setpoint_mismatch`, `sat/solar_gain` and `sat/curve_tune/*` are published but have no discovery entity. There is no SAT DHW-setpoint number entity.

**Switch entities (TASK-284):**

Each switch publishes its state to `%mqtt_pub_topic%/<state topic>` and takes commands on `%mqtt_sub_topic%/<command topic>`. Payloads are literal `"true"` / `"false"` (`pl_on` / `pl_off`).

| uniq_id suffix | Command topic suffix | State topic suffix | Icon |
|----------------|----------------------|--------------------|------|
| `-sat-solar-gain-enable` | `sat/solar_gain` | `sat/solar_gain_enable` | `mdi:white-balance-sunny` |
| `-sat-summer-simmer-enable` | `sat/summer_simmer` | `sat/summer_simmer_enable` | `mdi:weather-sunny-alert` |
| `-sat-external-temp-enable` | `sat/external_temp` | `sat/external_temp_enable` | `mdi:home-thermometer` |
| `-sat-multi-area-enable` | `sat/multi_area` | `sat/multi_area_enable` | `mdi:home-group` |
| `-sat-simulation-enable` | `sat/simulation` | `sat/simulation_enable` | `mdi:flask` |
| `-sat-window-detection-enable` | `sat/window_detection` | `sat/window_detection_enable` | `mdi:window-open-variant` |
| `-sat-push-setpoint-enable` | `sat/push_setpoint` | `sat/push_setpoint_enable` | `mdi:upload` |
| `-sat-preset-sync-enable` | `sat/preset_sync` | `sat/preset_sync_enable` | `mdi:sync` |
| `-sat-dhw-enabled` | `sat/dhw_enabled` | `sat/dhw_enabled` | `mdi:water-boiler` |
| `-sat-dhw-enable` | `sat/dhw_enable` | `sat/dhw_enable` | `mdi:water-boiler`; announced only when the boiler reports a storage tank (MsgID 3 HB3) |
| `-sat-overshoot-protection-enable` | `sat/overshoot_protection` | `sat/overshoot_protection_enable` | `mdi:shield-check` |
| `-sat-follow-thermostat-enable` | `sat/follow_thermostat` | `sat/follow_thermostat_enable` | `mdi:thermostat` |
| `-sat-curve-self-tune-enable` | `sat/curve_self_tune` | `sat/curve_self_tune_enable` | `mdi:auto-fix` |
| `-sat-fireplace-mode` | `sat/fireplace_mode` | `sat/fireplace_mode` | `mdi:fireplace` |
| `-sat-enabled` | `sat/enabled` | `sat/enabled` | `mdi:power`; SAT on/off (TASK-1490) |

Every switch is available while the device availability topic (`avty_t`, the LWT) says `online` (ADR-102). The simulation switch (`-sat-simulation-enable`) has a second availability topic instead (ADR-255): `avty` lists the device topic and `%mqtt_pub_topic%/sat/simulation_available` (`pl_avail` `"true"`, `pl_not_avail` `"false"`) with `avty_mode` `all`, so Home Assistant shows it unavailable while a boiler answers and enabling simulation would be refused (TASK-795). Before TASK-2014 the switch jumped back to off instead. Needs Home Assistant 2021.2 or later for `availability_mode`.

**Select entity (TASK-284):**

| Object id | Command topic suffix | State topic suffix | Options |
|-----------|----------------------|--------------------|---------|
| `sat_heating_system` | `sat/heating_system` | `sat/heating_system` | `"0"`, `"1"`, `"2"`, `"3"` |
| `sat_preset` | `sat/preset` | `sat/preset` | `"none"`, `"away"`, `"eco"`, `"comfort"`, `"sleep"`, `"activity"`, `"home"` (TASK-1490) |

**Retired SAT entities (`kRetiredSatEntities`):** on every SAT discovery pass the firmware empties the retained discovery config and the retained state topic of these removed switches, so Home Assistant drops them:

| Component | Object id | State topic | Removed by |
|-----------|-----------|-------------|------------|
| switch | `sat_force_pwm_enable` | `sat/force_pwm_enable` | TASK-1332 |
| switch | `sat_pwm_auto_switch_enable` | `sat/pwm_auto_switch_enable` | TASK-1341 |
| switch | `sat_comfort_adjust_enable` | `sat/comfort_adjust_enable` | TASK-1282 |
| switch | `sat_auto_tune_enable` | `sat/auto_tune_enable` | TASK-1413 |

TASK-1413 also empties the retained value topics `sat/auto_tune` and `sat/auto_tune_rate` (no discovery entity). The hourly heating-curve coefficient auto-tune is gone, with the `SATautotune` / `SATautotunerate` settings and the `auto_tune*` REST fields.

The OPV switch (`sat_ovp_enabled`) is not in this list; it was removed earlier (TASK-891.6).

### Retained discovery verification (v1.4.1+)

Since 1.4.1 the firmware can actively verify that its retained Home Assistant discovery configs are still present on the broker. This closes the gap where the broker loses retained state while Home Assistant stays connected, such as a `mosquitto` restart without `persistence true`, a volatile-filesystem crash or a manual `mosquitto_pub -r -n` deletion. The Home Assistant restart handler does not cover this: it re-sends values, not configs (ADR-174). The broker-restart heuristic only fires after more than 5 minutes offline. See [ADR-062](../adr/ADR-062-retained-discovery-verification.md) for the verify mechanism and the memory trade-offs.

On 2.0.0 the verify runs on demand only. The automatic daily verify is gone. A daily re-announce without any readback replaced it ([ADR-170](../adr/ADR-170-daily-drip-republish-replaces-discovery-verify-readback.md)); see [Daily discovery re-announce](#daily-discovery-re-announce-adr-170) below.

**Mechanism**. The firmware subscribes to the node-scoped wildcard `<haprefix>/+/<nodeId>/#` for up to 15 seconds, counts retained discovery messages that arrive, and compares the total against `state.discovery.iPublishedTopicCount`. If fewer than expected arrive, it calls `markAllMQTTConfigPending()` and the drip re-announces every config. A run that aborts on low heap or a lost MQTT connection does not republish. Foreign-nodeId retained configs that happen to pass through the wildcard are counted separately as "orphans" for diagnostics.

**Triggers**. A verify run can start in two ways:

1. **REST**: `POST /api/v2/discovery/verify`. See `docs/api/README.md` and `openapi.yaml` for the full contract, including the `409` / `503` error cases.
2. **Telnet debug key**: pressing `V` on the debug console starts an immediate verify window.

Both paths refuse to start unless MQTT is connected, no firmware flash (ESP or PIC) is running, NTP time is set, uptime is at least 1 hour, no drip is pending, free heap is at least 6000 bytes and no verify is already active.

**Why OTGW does not delete orphans**. The `nodeId` in the subscribe wildcard is user-configurable. Two OTGW devices, or an OTGW plus a test-bench instance, can legitimately share the same `<haprefix>`. Deleting everything under another node's path would silently wipe a neighbour's entities. OTGW therefore only *counts* orphans and publishes the number in `disc_last_orphan`; cleanup is always a manual broker operation.

**Diagnostic interpretation**.

- `disc_last_missing > 0` after a run with outcome `missing` means a republish was just triggered. An `aborted_heap` run also records its missing count, but does not republish. An `aborted_disconnect` run records no counts: `disc_last_missing` and `disc_last_orphan` keep the values of the run before it. Wait for the drip to finish (observable via `pending_ids` on `GET /api/v2/discovery`), then start a second verify. If `last_missing` is still non-zero after two or three passes, investigate the broker: retained-message settings, persistence configuration, backup/restore gaps.
- `disc_last_orphan > 0` is purely informational. On a shared broker it is expected and does not require action.
- `disc_last_verify_epoch` only moves on a manual verify. The daily re-announce stamps `disc_last_daily_heal_epoch` instead.
- An aborted run also moves `disc_last_verify_epoch`. Read `verification.last_outcome` on `GET /api/v2/discovery` to tell the runs apart: `clean`, `missing`, `aborted_heap` or `aborted_disconnect`. An `aborted_heap` run is harmless, but it shows the device is under memory pressure from another subsystem.

#### Daily discovery re-announce (ADR-170)

At the first minute tick after the local calendar day changes (in the configured NTP time zone), the firmware calls `markAllMQTTConfigPending()`. The drip then re-publishes the discovery configs, one ID per tick. Like a manual force, this covers every ID with a discovery table entry, including MsgIDs never seen on the bus. It subscribes to nothing and counts nothing, so a slow broker cannot produce a false "missing" and a retry storm.

It runs only when all of these hold:

- `MQTTdiscoveryAutoVerify` is `true` (the default).
- MQTT is enabled and connected.
- NTP time is set and uptime is above 1 hour.
- No manual verify is active and no drip is pending.
- Free heap is at least 18432 bytes and the largest free block at least 9216 bytes. This is the drip's own restore check, not a separate threshold.

If a condition fails at that moment, that day is skipped; there is no retry before the next day change. Each run stamps `disc_last_daily_heal_epoch` (see [Heap diagnostic telemetry](#heap-diagnostic-telemetry)).

**Disabling**. Despite its name, `MQTTdiscoveryAutoVerify` (`settings.mqtt.bDiscoveryAutoVerify`) now switches the daily re-announce. It is not on the settings page, and `POST /api/v2/settings` rejects it as an unknown setting. To turn it off, change its line in `/settings.ini` to `"MQTTdiscoveryAutoVerify": false` and reboot. `GET /api/v2/discovery` reports the current value as `settings.auto_verify`. The on-demand verify works regardless of this setting.

### Discovery Lifecycle

- On MQTT start (`startMQTT()`: boot, a saved MQTT or hostname setting, WiFi reconnect, a switch to Ethernet, or the telnet `r` key while MQTT is down): the done and pending bitmaps are cleared and only the non-OT set (IDs 0, 27 and 241 to 255) is queued for the drip, unless a device-topology migration is pending. Other OT MsgIDs are queued JIT as their frames arrive.
- On MQTT connect after more than 5 minutes offline: the value trackers are reset (`requestMQTTRepublishAll()`), the done and pending bitmaps are cleared and the non-OT set is re-queued. After a shorter outage, and on the first connect after boot, the connect handler does nothing more; a reconnect by the firmware's WiFi state machine still goes through `startMQTT()` (previous item).
- On Home Assistant restart (`homeassistant/status` goes `offline`, then `online`): the value trackers are reset so every OT value re-publishes when its frame next arrives. Discovery is untouched; the broker still holds the retained configs (ADR-174).
- On manual force (`POST /api/v2/otgw/discovery`, `POST /api/v2/discovery/republish`, telnet `F`): every ID with a discovery table entry, plus the non-OT set, is re-queued.
- Once a day, subject to the conditions above: the same full re-queue (ADR-170).
- Discovery configs are published with `retain = true`.
- The drip publishes one pending ID every 2 seconds. It slows to every 10 seconds when free heap drops below 16384 bytes and the largest free block below 8192 bytes. It returns to 2 seconds after two consecutive ticks with free heap of at least 18432 bytes and a largest block of at least 9216 bytes. It publishes nothing while free heap is below `MQTT_DISCOVERY_HEAP_MIN` (2048 bytes).

### Discovery Composition

Discovery configs are composed in flash by streaming functions in `MQTTHaDiscovery.cpp`:

- `streamSensorDiscovery()`, `streamBinarySensorDiscovery()` iterate hand-maintained PROGMEM config arrays (`mqttHaSensors[]`, `mqttHaBinSensors[]`) in `MQTTHaDiscovery.cpp`.
- `streamClimateDiscovery(idx)`, `streamNumberDiscovery()`, `streamSatSwitchDiscovery(idx)`, `streamSatSelectDiscovery(idx)` are hardcoded per index.
- `streamDallasSensorDiscovery(addr)` handles the runtime-addressed Dallas sensors.

Each function uses a two-pass `MqttJsonWriter` (first pass measures bytes, second writes via `PubSubClient::beginPublish()` + chunked payload writes) so no full-message RAM buffer is needed.

Runtime values interpolated into configs (instead of template placeholders) come from a `HaDiscoveryContext`:

| Context field | Used for |
| ------------- | -------- |
| `nodeId` | `{MQTT unique id}` (default `otgw-{MAC}`) |
| `hostname` | Entity `name` prefix |
| `haPrefix` | Discovery topic prefix |
| `mqttPubTopic` | Publish/state topic base |
| `mqttSubTopic` | Subscribe/command topic base |
| `version` | `device.sw_version` and `origin.sw` |
| `configUrl` | `device.cu` (`configuration_url`): `http://<IP of the active transport>/`, shown by HA as **Visit** on the device page. The IP, not `<hostname>.local`, because mDNS does not resolve on every client; it changes with the next discovery run after an IP change, so give the gateway a DHCP reservation. See [`docs/guides/REVERSE_PROXY_AND_HA_INGRESS.md`](../guides/REVERSE_PROXY_AND_HA_INGRESS.md). |

Source-separated discovery (when `settings.mqtt.bSeparateSources = true`) is handled at stream time by `expandAndStreamSensorSources()`, which emits two variants (`_thermostat`, `_boiler`) for sensors marked with `MQTT_HA_FLAG_ANY_SOURCE`. The canonical entity is emitted by the SEPARATE non-`ANY_SOURCE` base entry in `mqttHaSensors[]` and is always advertised regardless of `bSeparateSources` (ADR-097 dropped ADR-095's mutual-exclusion rule). Per ADR-096 the routing of values to those variants is decided at publish time by `publishToSourceTopic()` using the worldview model: `_thermostat` carries what the thermostat sees, `_boiler` carries what the boiler sees, and canonical mirrors `_boiler`. Per ADR-097 the topic separator between the label and the source segment is an underscore (sibling-suffix shape), not a slash (the earlier nested-children shape). There is no `_gateway` variant.

---

## HA Discovery: one device per gateway (ADR-140)

In 2.0.0 the firmware announces **one Home Assistant device per gateway**, plus **one child device per BLE sensor**. The earlier multi-device layouts (five devices, ADR-122; seven devices, ADR-124) are superseded by ADR-140 and no longer exist.

### The devices

| Device | Identifier | Name | Source |
|---|---|---|---|
| Gateway | `{nodeId}` | `OpenTherm Gateway (<hostname>)`, with manufacturer, model and `sw_version` | `MQTTHaDiscovery.cpp` device block (around :2420-2447): the full block on the first entity of a discovery cycle, the bare `identifiers` on every other entity |
| BLE sensor (one per paired sensor, ADR-148) | `{nodeId}_ble_<mac>` | per sensor | `MQTTstuff.ino` BLE discovery (around :3750-3830): `via_device` points at the gateway device |

`{nodeId}` is `settings.mqtt.sUniqueid` (default `otgw-{MAC}`). There is no setting that splits the gateway into more devices.

### Grouping inside the one device

Every entity's `unique_id` is `{nodeId}-<source prefix><label>`, plus `_thermostat` or `_boiler` for a bilateral OpenTherm value (`MQTTHaDiscovery.cpp` around :2509-2520). The source prefix names the engine that produced the value (`haSourcePrefix()`, around :2409-2417):

| Prefix | Source |
|---|---|
| `esp_` | ESP32 firmware and diagnostics (heap, WiFi, uptime, version) |
| `pic_` | OpenTherm values through the PIC (Original OTGW) |
| `otd_` | OpenTherm values from the OT-Direct engine |
| `sat_` | Smart Autotune Thermostat, including its BLE sensor entities |
| `sensors_` | on-board sensors (Dallas DS18B20, S0 pulse counter) |

Exactly one of `pic_` and `otd_` is active on a unit. Home Assistant shows the entities in its three native sections; `entity_category` (`config` for writable settings, `diagnostic` for faults, counters and connectivity) puts them into the Configuration and Diagnostic sections.

### Topic naming (independent of the device layout)

**`settings.mqtt.bUseLegacyOtTopics` (OT-topic label naming, standalone)**

This is the ADR-106 standalone flag. It controls whether legacy OT-spec-derived topic names or the new self-describing 2.0.0 aliases are used. The default is upgrade-aware:

| Install context | `bUseLegacyOtTopics` default | Reason |
|---|---|---|
| Fresh install (2.0.0 config) | `false` (self-describing topics) | Key `MQTTuseLegacyOtTopics` is present in the settings file; stored/default value honoured. |
| 1.x.x upgrade | `true` (legacy topics) | Key is absent from the 1.x.x settings file (predates ADR-106); `readSettings` detects the absent key and defaults to legacy. Existing MQTT automations keep working. |
| Existing 2.0.0 alpha config | stored value honoured | Key is present; no regression. |

Toggling `bUseLegacyOtTopics` triggers cleanup of the retained payloads in the other name set via the persistent bitmap in `/mqtt_topic_cleanup.bin` (ADR-106 design). See also the settings table entry for `mqttuselegacyottopics` and ADR-106.

### Entity defaults for new registrations (2.0.0-beta.439 and later)

In the discovery configs, 44 protocol-internal sensors (the raw byte values ending in `_hb`, `_lb` or `_u8`, plus `status_master` and `status_slave`) have `enabled_by_default` false and `entity_category` diagnostic, and 21 SAT tuning sensors (PID terms and output, Kp, Ki, Kd, raw derivative, error, duty and overshoot values, the 4 hour averages) have `entity_category` diagnostic and stay enabled. Home Assistant uses `enabled_by_default` only when it registers an entity for the first time: a new installation shows the 44 sensors as disabled entities under Diagnostics on the device page, and an existing installation keeps its entities and their state. Topics, `uniq_id`, names, `stat_t` and `cmd_t` do not change (the discovery payload diff test compares 1755 config topics before and after).

### Value topics and payloads are unchanged

Only HA discovery grouping and unique_ids are described here. MQTT value topics, payloads and retain flags do not depend on it.

---

## Heap diagnostic telemetry

The firmware publishes heap-pressure and discovery counters as 26 individual retained topics under `{TopTopic}/value/{UniqueId}/otgw-firmware/stats/*`. Each metric lives on its own topic (no JSON bundling) so consumers can subscribe to a single counter, expose it as a Home Assistant sensor without JSON path templating, or graph it directly in Grafana.

**Topic prefix**: `{TopTopic}/value/{UniqueId}/otgw-firmware/stats/<metric>` (all retained)

**Cadence**: once per hour, on the wall-clock hour boundary. Publishing is dispatched by the unified time handler introduced in ADR-086, which also drives the daily discovery re-announce (ADR-170). No publish happens while MQTT is disconnected.

**Device identity**: to map `{UniqueId}` (e.g. `otgw-a1b2c3`) back to a human-readable device name, subscribe to `{TopTopic}/value/{UniqueId}/otgw-firmware/hostname` (retained, published on every MQTT (re)connect).

**Metrics**: most topics carry *session counters* that reset to zero on reboot. A few are *live samples* measured at publish time. Four are *last-known* values: three from the previous discovery verify run and one from the last daily re-announce. Three are *watermarks*: the lowest or highest value seen so far. Payloads are plain ASCII decimal numbers.

| Metric topic suffix | Type | Kind | Meaning |
| ------------------- | ---- | ---- | ------- |
| `ws_drops` | uint32 | session counter | WebSocket messages dropped since boot: refused while the heap is CRITICAL, or not queued for every connected client because a client's send queue was full (TASK-3017). A climbing value with clients connected points at a client that stopped reading. |
| `mqtt_drops` | uint32 | session counter | MQTT messages dropped because of memory since boot: heap CRITICAL, no room for the message (boards without PSRAM), or refused by the MQTT client while connected. The same number is `hd_mqtt_drops` in `/api/v2/device/info`. |
| `enter_low` | uint32 | session counter | Transitions into the `HEAP_LOW` tier (from `HEALTHY`). |
| `enter_warning` | uint32 | session counter | Transitions into the `HEAP_WARNING` tier. |
| `enter_critical` | uint32 | session counter | Transitions into the `HEAP_CRITICAL` tier. |
| `drip_burst_skip` | uint32 | session counter | Discovery drip ticks skipped while a Status-frame burst was active (TASK-342). |
| `drip_cooldown_skip` | uint32 | session counter | Discovery drip ticks skipped in the post-burst cooldown window (TASK-347). This is a status-burst pacing counter, not a heap-pressure counter. |
| `drip_slowmode` | uint32 | session counter | Transitions into the 10-second slow-mode cadence caused by heap pressure. |
| `free_heap` | uint32 | live sample | `ESP.getFreeHeap()` at publish time, in bytes. |
| `max_block` | uint32 | live sample | `platformMaxFreeBlock()` at publish time, in bytes. On ESP8266 this maps to `ESP.getMaxFreeBlockSize()`; on ESP32 it maps to `ESP.getMaxAllocHeap()`. |
| `frag_pct` | uint8 | live sample | Heap fragmentation percentage at publish time (0 – 100). |
| `disc_verify_runs` | uint32 | session counter | Lifetime count of retained-discovery verify windows started since boot. |
| `disc_republish_triggered` | uint32 | session counter | Lifetime count of verify runs that ended with missing configs and triggered a republish. |
| `disc_last_missing` | uint16 | last known | Retained configs missing at the end of the previous verify run. A run that ends `aborted_disconnect` leaves it unchanged. |
| `disc_last_orphan` | uint16 | last known | Foreign-nodeId retained configs observed during the previous verify run (informational). A run that ends `aborted_disconnect` leaves it unchanged. |
| `disc_published_topics` | uint32 | live-ish | Running count of discovery topics successfully published since boot. Incremented inside the streaming helpers after a successful `endPublish`. |
| `disc_last_verify_epoch` | uint32 | last known | Unix-epoch timestamp at which the last verify run ended, aborted runs included (0 = none since boot). Only a manual verify moves it. |
| `disc_last_daily_heal_epoch` | uint32 | last known | Unix-epoch timestamp of the last daily discovery re-announce (ADR-170). 0 = none since boot. |
| `min_max_block` | uint32 | watermark | Smallest `platformMaxFreeBlock()` value seen by the 1 Hz sampler since boot or the last telnet `z`, in bytes. |
| `min_free_heap` | uint32 | watermark | Lowest free heap since boot, from the ESP32 allocator's own watermark (`platformMinFreeHeap()`), in bytes. Telnet `z` does not reset it. |
| `max_loop_gap_ms` | uint32 | watermark | Longest gap between two `loop()` entries since boot or the last telnet `z`, in milliseconds. |
| `maxblock_lt2k` | uint32 | session counter | 1 Hz samples in which the largest free block was below 2048 bytes. |
| `maxblock_lt4k` | uint32 | session counter | 1 Hz samples with the largest free block from 2048 to 4095 bytes. |
| `maxblock_lt8k` | uint32 | session counter | 1 Hz samples with the largest free block from 4096 to 8191 bytes. |
| `maxblock_lt16k` | uint32 | session counter | 1 Hz samples with the largest free block from 8192 to 16383 bytes. |
| `maxblock_ge16k` | uint32 | session counter | 1 Hz samples with the largest free block of 16384 bytes or more. |

**Counter reset semantics**

- All `session counter` topics reset to zero on reboot and increase monotonically while the firmware runs. They are *cumulative* within a session.
- Telnet `z` zeroes `ws_drops`, `mqtt_drops`, the `enter_*` and `drip_*` counters and `max_loop_gap_ms`. It also restarts the `maxblock_*` histogram and `min_max_block` from one fresh sample. It does not touch the `disc_*` topics or `min_free_heap`.
- `live sample` topics reflect the state at the moment of publish; do not use them to infer trends without sampling.
- The verify `last known` topics hold the result of the *previous* verify run. They are not updated while a verify window is open. A window that closes because MQTT disconnected updates only `disc_last_verify_epoch`.

Subscribing to `{TopTopic}/value/{UniqueId}/otgw-firmware/stats/+` gives you all 26 topics as individual messages. A matching REST surface is available at `GET /api/v2/discovery` for the discovery-specific subset of these fields (see `docs/api/README.md`).

Home Assistant discovery (pseudo-ID 247) announces the first 17 topics of the table, `ws_drops` to `disc_last_verify_epoch`. The other nine have no Home Assistant entity; read them from the broker.

---

## MQTT Publish Gating

The firmware implements several safeguards to prevent MQTT message storms:

### Interval Gate

`mqttPublishAllowed` is a global flag managed by the `OTPublishGate` system. It controls whether `sendMQTTData()` calls are permitted. This prevents publishing faster than the configured interval (`settings.mqtt.iInterval`).

### Value-Change Deduplication

For most OpenTherm message IDs, the firmware tracks the last published value and only re-publishes when the value changes. This significantly reduces MQTT traffic for stable readings.

### Status Bit Throttling

Individual status flag bits (master/slave status, Message ID 0) have per-bit publish timers to prevent rapid toggling from flooding MQTT.

### Heap Health Backpressure

The `canPublishMQTT()` function checks heap health before each publish. When free heap drops below critical thresholds, MQTT publishing is throttled or suspended to prevent crashes.

### Shared pacer for MQTT bursts (2.0.0-beta.439 and later)

The SAT topics, the Home Assistant discovery configs, the connect-time steps, the clean-up of old override topics and the hourly statistics ask one shared pacer before they publish. The pacer says "wait" while more than 6 messages sit in the MQTT outbox (`MQTT_PACE_MAX_OUTBOX`) or the largest free memory block is below 17408 bytes (`MQTT_PACE_MIN_BLOCK`, a limit for bulk messages only; on a board without PSRAM a single message is refused when the total free memory is below 23808 bytes plus the message, or when no free block can hold it). A held step always goes out in the end: after 5000 ms for the connect steps, the override clean-up and the hourly statistics (`MQTT_PACE_MAX_WAIT_MS`, `CONN_STAGE_MAX_WAIT_MS`); for the SAT topics a closed stretch that is 5000 ms old lets one ask per 500 ms through, whoever asks and whatever closed it (the wait is measured in time, not in passes); and after at most 5 discovery ticks for a discovery config (1 s per tick, 10 s per tick while memory is low). The SAT hold after a connect ends after 60 s at the latest. Messages, topics and values do not change; only the moment of sending does.

The limits are not calibrated for a unit without extra RAM yet in this beta; calibration follows. Until then a small unit can see its MQTT messages held up to the bounds above.

Beta builds only: the steps can be switched off at runtime with the telnet keys `x` (SAT topics), `y` (discovery), `c` (connect steps) and `k` (override clean-up and hourly statistics), or with `POST /api/v2/debug/flags` and the names `pacesat`, `pacedrip`, `paceconn` and `pacetail`; a reboot switches them back on. The counters `hd_pace_*` are on the heap telemetry line. A release build has the pacer always on. The MQTT socket also has Nagle on (a few small messages leave in one packet), which can delay a message slightly.

### Republish on Reconnect and Home Assistant Restart

`requestMQTTRepublishAll()` resets the value-change trackers of every OT message slot, the Status (MsgID 0) and StatusVH (MsgID 70) bit and byte trackers, and the ASF, RBP and Remote Override trackers. It also forces the next Status and StatusVH frames to publish; `hvac_mode` and `hvac_action` follow that forced Status frame. It sends nothing itself: each value goes out as first-seen when its OT frame next arrives.

Three paths trigger it:

1. **MQTT reconnect after more than 5 minutes offline** (`MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS`). A shorter outage skips it. So does the first connect after boot, when every tracker is still empty.
2. **Home Assistant restart**: `homeassistant/status` goes `offline`, then `online` (ADR-174). Only an observed `offline` arms it; a replayed retained `online` cannot arm it. Once armed, the flag survives any reconnect until an `online` consumes it, so an `online` replayed after a reconnect does fire it. Only a reboot clears an armed flag without firing it.
3. **`POST /api/v2/mqtt/republish`**, with a 60-second cooldown.

The SAT topics are part of this reset (TASK-1284, TASK-1603): `requestMQTTRepublishAll()` also calls `satRepublishCoreState()` (`SATcontrol.ino`). That clears the shadows of the SAT core state topics (`sat/enabled`, `sat/active`, `sat/mode`, `sat/preset`, `sat/room_source` and the other core flags), forces the two HA thermostat card topics, and bumps `g_satShadowEpoch` so every other SAT shadow counts as unseen. Each SAT topic then goes out again on its next publish pass; the core set also while SAT is off, the rest only while SAT publishes. See the SAT publish semantics above.

### MQTT Gate Debug Flag

The `bMQTTGate` flag (`state.debug.bMQTTGate`) enables verbose telnet debug output for the MQTT interval gating and value-change deduplication logic. When enabled, the firmware logs each publish decision including whether a message was suppressed by the gate, the interval timer state, and the value-change check result.

Toggle via telnet debug console: press `g` to enable/disable MQTT gate logging.

A remote telemetry record leaves these lines out, also while the flag is on (TASK-3892). They are recorded only when the telemetry mode of the gateway is `full`, `full+trace`, or `custom` with `mqttgate`.

This flag is runtime-only and is not persisted across reboots.

---

## Configuration Settings

These MQTT-related settings are configurable via the REST API (`/api/v2/settings`) or the Web UI:

| Setting | Default | Description |
| ------- | ------- | ----------- |
| `mqttenable` | `false` | Enable/disable MQTT |
| `mqttbroker` | `""` | MQTT broker hostname or IP |
| `mqttbrokerport` | `1883` | MQTT broker port |
| `mqttuser` | `""` | MQTT username (empty for anonymous) |
| `mqttpasswd` | `""` | MQTT password |
| `mqtttoptopic` | `"OTGW"` | Top-level topic prefix |
| `mqtthaprefix` | `"homeassistant"` | HA discovery prefix |
| `mqttuniqueid` | `"otgw-{MAC}"` | Unique device ID |
| `mqttharebootdetection` | `true` | Deprecated (ADR-174); gates nothing. Still read from and written to `/settings.ini` and still accepted by `POST /api/v2/settings`, so old configs and clients keep working. It is no longer on the settings page or in `GET /api/v2/settings`. A Home Assistant restart re-publishes values, never discovery, whatever this is set to. |
| `mqttotmessage` | `false` | Publish raw OT messages |
| `mqttonchangepublishing` | `true` | On-change publishing (ADR-116). When `true`, publish on change with a heartbeat every `mqttinterval` seconds. When `false`, legacy publish-every-message. Absent key (older config) loads as `true`. |
| `mqttinterval` | `60` | Heartbeat interval (seconds) for unchanged values when `mqttonchangepublishing=true`. Default `60`; on upgrade a stored `0` is migrated once to `60`. With `mqttonchangepublishing=false` (or interval `0`) the firmware publishes every message. |
| `mqttseparatesources` | `false` | Publish to source-separated sub-topics |
| `mqtthaforceupdate` | `false` | Adds `"force_update":true` to the Home Assistant discovery configs of room temperature (ID 24) and outside temperature (ID 27), so HA records every update, also when the value did not change (GH #708). Only for HA consumers that treat a steady value as stale, such as the HA SAT component; the built-in SAT reads MsgID 27 from the OT bus and does not need it. A change re-announces only those two configs, and only when they were already announced. |
| `mqttuselegacyottopics` | upgrade-aware | **Standalone OT-topic naming switch (ADR-106).** When `true`, publish the 37 legacy OT-spec-derived binary_sensor names; when `false`, publish the new self-describing HA-core-style aliases. The two name sets are mutually exclusive. Default is upgrade-aware: fresh installs default `false` (key present in config file); 1.x.x upgrades default `true` (key absent from pre-ADR-106 config; `readSettings` detects absence and falls back to legacy). Toggle triggers cleanup of retained payloads in the other name set via a persistent bitmap in `/mqtt_topic_cleanup.bin`. Independent of `mqttlegacymode` (device topology). |

---

## Example MQTT Messages

### Subscribing to All Data

```bash
mosquitto_sub -h mqtt-broker -t "OTGW/value/otgw-AABBCCDDEEFF/#" -v
```

### Setting Room Temperature

```bash
mosquitto_pub -h mqtt-broker -t "OTGW/set/otgw-AABBCCDDEEFF/setpoint" -m "21.5"
```

### Sending Raw OTGW Command

```bash
mosquitto_pub -h mqtt-broker -t "OTGW/set/otgw-AABBCCDDEEFF/command" -m "TT=21.5"
```

### Enabling Hot Water

```bash
mosquitto_pub -h mqtt-broker -t "OTGW/set/otgw-AABBCCDDEEFF/hotwater" -m "1"
```

### Setting Gateway Mode

```bash
mosquitto_pub -h mqtt-broker -t "OTGW/set/otgw-AABBCCDDEEFF/gatewaymode" -m "1"
```

### Home Assistant YAML Example (Manual)

If not using auto-discovery, you can manually configure MQTT sensors:

```yaml
mqtt:
  sensor:
    - name: "Boiler Temperature"
      state_topic: "OTGW/value/otgw-AABBCCDDEEFF/boilertemperature"
      unit_of_measurement: "\u00b0C"
      device_class: temperature

    - name: "Room Temperature"
      state_topic: "OTGW/value/otgw-AABBCCDDEEFF/roomtemperature"
      unit_of_measurement: "\u00b0C"
      device_class: temperature

    - name: "CH Water Pressure"
      state_topic: "OTGW/value/otgw-AABBCCDDEEFF/chwaterpressure"
      unit_of_measurement: "bar"
      device_class: pressure

  binary_sensor:
    - name: "Flame Status"
      state_topic: "OTGW/value/otgw-AABBCCDDEEFF/flamestatus"
      payload_on: "ON"
      payload_off: "OFF"

    - name: "CH Mode"
      state_topic: "OTGW/value/otgw-AABBCCDDEEFF/chmodus"
      payload_on: "ON"
      payload_off: "OFF"
```

---

## Migration from 1.4.x / pre-release 2.0.0 (OT-bus state topics)

Starting with 2.0.0, three OT-bus presence values have been promoted from hardware-specific subtrees to the generic value namespace. They describe what the OTGW-firmware observes on the OpenTherm bus, not properties of the PIC coprocessor or the OT-direct driver, so they no longer belong under a hardware-specific prefix. Background and rationale: ADR-084 (amends ADR-065).

### Before / after topic map

| Old topic (1.4.x / pre-release 2.0.0)                               | New topic (2.0.0 and later)                         |
|---------------------------------------------------------------------|-----------------------------------------------------|
| `OTGW/value/<uniqueId>/otgw-pic/boiler_connected`                   | `OTGW/value/<uniqueId>/boiler_connected`            |
| `OTGW/value/<uniqueId>/otgw-pic/thermostat_connected`               | `OTGW/value/<uniqueId>/thermostat_connected`        |
| `OTGW/value/<uniqueId>/otgw-pic/otgw_connected`                     | `OTGW/value/<uniqueId>/otgw_connected`              |
| `OTGW/value/<uniqueId>/otgw-otdirect/boiler_connected`              | `OTGW/value/<uniqueId>/boiler_connected`            |
| `OTGW/value/<uniqueId>/otgw-otdirect/thermostat_connected`          | `OTGW/value/<uniqueId>/thermostat_connected`        |
| `OTGW/value/<uniqueId>/otgw-otdirect/ot_online` (renamed)           | `OTGW/value/<uniqueId>/otgw_connected`              |

Six old topic paths, three new canonical topics. Payload semantics are unchanged: `"ON"` / `"OFF"`, retained.

### Automatic cleanup (no action required)

The 2.0.0 firmware self-heals. On every MQTT reconnect it briefly subscribes to the six deprecated topics above and clears any retained payload it finds by republishing an empty retained message. After the first successful reconnect following the upgrade, your broker no longer serves stale retained values on the old topics. This is idempotent: on brokers that never saw the pre-2.0.0 firmware, the cleanup is a silent no-op.

### Manual cleanup (advanced users)

If you prefer to clean up manually (for example, you do not boot the device after the upgrade, or you manage broker state with external tooling), publish an empty retained message on each deprecated topic:

```bash
# Replace <broker> and <uniqueId>.
# The default uniqueId is otgw-<MAC>, where <MAC> is the last three octets
# of the device MAC address, uppercased.
BROKER=192.168.1.10
UID=otgw-AABBCC

for leaf in \
    otgw-pic/boiler_connected \
    otgw-pic/thermostat_connected \
    otgw-pic/otgw_connected \
    otgw-otdirect/boiler_connected \
    otgw-otdirect/thermostat_connected \
    otgw-otdirect/ot_online ; do
  mosquitto_pub -h "$BROKER" -t "OTGW/value/$UID/$leaf" -r -n
done
```

Flags explained:

- `-r`: set the retain flag on the publish.
- `-n`: send a null (zero-length) payload. Combined with `-r`, this instructs the broker to delete the retained entry for that topic (MQTT 3.1.1, section 3.3.1.3).

### Listing which retained topics still exist on your broker

Before or after the cleanup, inspect retained state with:

```bash
mosquitto_sub -h "$BROKER" -t 'OTGW/value/+/otgw-pic/#'      -v --retained-only -W 2
mosquitto_sub -h "$BROKER" -t 'OTGW/value/+/otgw-otdirect/#' -v --retained-only -W 2
```

`-W 2` exits after 2 seconds of silence, which is enough for any retained delivery on a local broker.

### Home Assistant consumers

The firmware re-announces these discovery configs by itself after the upgrade. The `Boiler connected` and `Thermostat connected` binary_sensor entities belong to ID 0, which is in the non-OT set that every MQTT start queues, the first boot after the upgrade included. Both keep their `unique_id`, so entity history and automations are preserved across the upgrade. Once the drip has published ID 0, their `state_topic` shows the new generic path. On OTGW32 builds without a PIC, these two entities now appear for the first time (they were previously gated behind the PIC flag).

---

## Related Documentation

- **REST API**: See [README.md](README.md) for the REST API reference
- **OTGW Commands**: See the [OTGW firmware documentation](https://otgw.tclcode.com/firmware.html) for the full PIC command reference
- **OpenTherm Protocol**: See `docs/opentherm specification/` in the repository
