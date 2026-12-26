# v2 Device Architecture & Indicator Logic

> **Implementation Scope Notice:** `firmware/v2_indicator_reference/acclimation_logic.h` provides **reference decision math and sensor-safety logic only** - not a complete v2 firmware project, Wi-Fi stack, or full WS2812B LED driver application. The Wi-Fi logger (`firmware/esp32_wifi_logger/`) and Python dashboard (`dashboard/`) were built strictly as a **lab testbench** for the pilot experiments.

---

## 1. Why No Wi-Fi & Why Deep Sleep?

A guitar case device does not need Wi-Fi, a phone app, or cloud telemetry to answer the one question a guitarist actually has after coming inside from the cold:

> **"Is it safe to open my case right now - or will opening it cause condensation or thermal shock?"**

Moving from the v1 continuous lab logger to the v2 device architecture solves two hardware problems identified during prototyping:
1. **Eliminates `+2..3 °C` Self-Heating:** Continuous Wi-Fi/CPU operation warms the ESP32-C3 SuperMini PCB and nearby air sensor. Deep sleep keeps average dissipation negligible so ambient `T_room` is not biased.
2. **Eliminates Power-Bank Auto-Shutoff & Extends Battery Life:** Instead of relying on USB power banks (which shut off below minimum load thresholds), v2 runs from a direct battery supply with **deep-sleep wake cycles** (periodic timer wake or physical wake button when checking the case).

---

## 2. Target v2 Hardware Mapping

| Function | Pin / Interface | Component | Role in v2 |
|---|---|---|---|
| Wood Surface Temperature (`T_wood`) | `GPIO4` (ADC1) | 10k NTC Thermistor (`R0 = 10 kΩ`, `B = 3950`) + `10 kΩ` divider (1% metal film; `9,850 Ω` measured on pilot rig) | Non-adhesive nitro-safe contact measurement on instrument body |
| External Room Temp & RH (`T_room`, `RH_room`) | `GPIO6` (or I2C in v2) | External temp/RH sensor (`DHT11` in v1; `SHT30`/`SHT40` recommended in v2) | Measures outside-case room air to compute room dew point & `ΔT` |
| Status Display | Single-wire data pin | **3× Addressable WS2812B LEDs** | Replaces burned-out common-cathode RGB LED with clear multi-LED Red/Yellow/Green + humidity readout |

---

## 3. Deep-Sleep Wake Cycle (Target v2 Flow)

```text
  [Deep Sleep]  (microamps; zero self-heating)
       │
       ├──► Wake (button press to check case OR periodic timer)
       │
       ├──► Read GPIO4 ADC (oversampled mV) -> ntcCelsius() -> T_wood
       ├──► Read external room sensor       -> T_room, RH_room
       │
       ├──► evaluateAcclimation(T_wood, T_room, RH_room)
       │      ├── Guard 1: Invalid / NaN / RH out of (0, 100] -> RED (REASON_SENSOR_ERROR)
       │      ├── Dew Point: Magnus-Tetens T_dew
       │      ├── Guard 2: T_wood <= T_dew + 2.0 °C         -> RED (REASON_CONDENSATION_RISK)
       │      ├── Guard 3: |T_room - T_wood| > 5.0 °C        -> RED (REASON_THERMAL_SHOCK)
       │      ├── Guard 4: 2.0 °C < |T_room - T_wood| <= 5°C -> YELLOW (REASON_MODERATE_DELTA)
       │      ├── Guard 5: RH_room < 35% or RH_room > 65%    -> YELLOW (REASON_HUMIDITY_BAND)
       │      └── Otherwise                                  -> GREEN (REASON_SAFE)
       │
       ├──► Drive 3× WS2812B LEDs for brief viewing window (e.g., 5-10 s)
       │
       └──► Enter Deep Sleep
```

---

## 4. Mathematical & Safety Logic (`acclimation_logic.h`)

### 4.1 Fail-Safe Input Validation (Executed First)
Before any dew-point or delta calculation runs, `evaluateAcclimation()` checks:
```c
!isfinite(t_wood) || !isfinite(t_room) || !isfinite(rh_room) || rh_room <= 0.0f || rh_room > 100.0f
```
- `ntcCelsius()` also returns `NAN` if the ADC voltage hits open-circuit or short-circuit rails (`mv <= 10.0f || mv >= vcc_mv - 10.0f`).
- Any disconnected wire, bad DHT11/SHT checksum, or out-of-range reading immediately returns `LED_RED` with `REASON_SENSOR_ERROR`. **A broken sensor can never fail open to `GREEN`.**

### 4.2 Steinhart-Hart B-Parameter Thermistor Conversion
- **Formula origin:** Standard Steinhart-Hart simplified B-parameter equation for NTC thermistors (`R0 = 10000 Ω`, `B = 3950 K`, `T0 = 298.15 K`, `R_fixed = 9850 Ω` measured at `3300 mV`):
  - `R_ntc = R_fixed * (mv / (vcc_mv - mv))`
  - `1 / T_K = (1 / T0) + ln(R_ntc / R0) / B`

### 4.3 Magnus-Tetens Room Dew Point
- **Formula origin:** Magnus-Tetens saturation vapor pressure approximation using the Alduchov & Eskridge (1996) coefficients (`a = 17.625`, `b = 243.04 °C`):
  - `gamma = ln(RH_room / 100) + (a * T_room) / (b + T_room)`
  - `T_dew = (b * gamma) / (a - gamma)`
- Computed from **external room air** (`T_room`, `RH_room`), because warm indoor air rushing into a newly opened case is what condenses on cold lacquer and bare braces.

### 4.4 Red / Yellow / Green Decision Table

| LED State | Reason Enum | Condition | Physical Meaning |
|---|---|---|---|
| **RED** *(Fail-Safe)* | `REASON_SENSOR_ERROR` | `NaN`, non-finite, or `RH <= 0%` / `RH > 100%` | Sensor fault or disconnected lead - do not assume safe |
| **RED** *(Do Not Open)* | `REASON_CONDENSATION_RISK` | `T_wood - T_dew <= 2.0 °C` | Wood is at or near room dew point; opening invites moisture condensation |
| **RED** *(Do Not Open)* | `REASON_THERMAL_SHOCK` | <code>&#124;T_room - T_wood&#124; &gt; 5.0 °C</code> | Opening now causes rapid surface warming/expansion gradient |
| **YELLOW** *(Wait / Caution)* | `REASON_MODERATE_DELTA` | <code>2.0 °C &lt; &#124;T_room - T_wood&#124; &lt;= 5.0 °C</code> | Above dew point, but instrument is still acclimating |
| **YELLOW** *(Humidity Advisory)* | `REASON_HUMIDITY_BAND` | `RH_room < 35%` or `RH_room > 65%` | Thermal delta is safe (`<= 2.0 °C`), but room humidity is outside safe acoustic range (`40-55%` ideal) |
| **GREEN** *(Safe to Open)* | `REASON_SAFE` | <code>&#124;T_room - T_wood&#124; &lt;= 2.0 °C</code> AND `T_wood > T_dew + 2.0 °C` AND `35% <= RH_room <= 65%` | Instrument is thermally equilibrated and safe to uncase |

*(See [`acclimation_logic.h`](../firmware/v2_indicator_reference/acclimation_logic.h) for the exact C/C++ reference implementation.)*

---

## 5. Current KiCad PCB Draft Mapping (`ATtiny1616-M` + `HDC2080`)

The initial `ESP32-C3` + `SHT30`/`SHT40` + `3× WS2812B` architecture above remains a valid breadboard-friendly option, while the first-draft unrouted KiCad PCB ([`Guitar case.kicad_pcb`](../hardware/kicad/Guitar%20case.kicad_pcb), `57.5 × 30.0 mm`) targets lower standby power on a `CR2032` coin cell:
- **MCU:** `ATtiny1616-M` (`VQFN-20`), programmed via `TP1-3` (`PA0` UPDI, `+3V`, `GND`).
- **Wood NTC:** `10 kΩ` NTC via `TH1` (`JST-SH`) + `10 kΩ` divider `R1` + `0.1 µF` filter `C3`, read on `PA2` ADC and power-gated by `PA1` so the divider draws zero current in sleep.
- **Air / RH:** `HDC2080` (`I2C` on `PB0`/`PB1` with `10 kΩ` pull-ups `R5`/`R6` and interrupt `PA4`).
- **Indicator:** `1210` common-cathode RGB LED (`D1`) driven through `220 Ω` resistors (`R2-R4`) on `PB3-PB5`.
- **Portability:** All dew-point and threshold functions in `acclimation_logic.h` are pure C math and port directly to `ATtiny1616` + `HDC2080`.