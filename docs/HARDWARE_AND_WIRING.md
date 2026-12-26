# Hardware Architecture, BOM & Breadboard Wiring

**Guitar Acclimation Monitor** is designed as a **simple DIY case device**. During the **Ukulele Pilot Test**, a Wi-Fi + `localhost` telemetry setup (`firmware/esp32_wifi_logger/` + `dashboard/`) was used strictly as a **lab testbench** after the breadboard common-cathode RGB LED burned out, allowing continuous 1 Hz logging and observation without a working status LED.

---

## 1. Bill of Materials (BOM)

> **Scope Note:** The table below lists core electronics components. **Battery, enclosure, and custom PCB depend on the builder's case layout and power choice.**

| Component | Pilot (v1 Lab Testbench) | Target v2 Device | Purpose |
|---|---|---|---|
| Microcontroller | ESP32-C3 SuperMini | `ATtiny1616-M` KiCad PCB draft (earlier concept: `ESP32-C3` deep sleep) | Sensor read, dew-point math, status logic |
| Wood Contact Sensor | 10k NTC Thermistor (`B = 3950`) | 10k NTC Thermistor (`B = 3950`, `JST-SH` connector) | Fast, smooth acoustic body temperature |
| Voltage Divider Resistor | 9,850 Ω measured (nominal 10 kΩ) | 10 kΩ (`PA1`-gated in PCB draft; `GPIO4` in `ESP32-C3` concept) | Half-bridge divider for NTC |
| Ambient Air / RH Sensor | DHT11 + 10 kΩ pull-up on `GPIO6` | `HDC2080` (`I2C` in PCB draft; `SHT30` / `SHT40` alt.) | Room temperature & RH for dew-point math |
| Visual Status Output | Common-cathode RGB LED *(burned out)* + onboard `GPIO8` LED | `1210` RGB LED (`D1` in PCB draft; `3× WS2812B` in `ESP32-C3` concept) | Red / Yellow / Green + humidity status |

---

## 2. Breadboard Prototypes & Exact Pinouts

Editable Fritzing source file containing both breadboard layouts: [`GuitarAcclimator.fzz`](../assets/GuitarAcclimator.fzz) *(open with [Fritzing](https://fritzing.org/))*.

### 2.1 Stage 1 - Raspberry Pi 5 + ADS7830 + DHT11 Calibration Rig

Before building the ESP32-C3 logger, I ran simultaneous 20-minute room and windowsill calibration tests (`Thermistor vs DHT11 test/`) to verify contact NTC smoothness and response against DHT11 quantization and dropped reads.

![Raspberry Pi 5 + ADS7830 + DHT11 Breadboard Diagram](../assets/breadboard_rpi_ads7830_dht11.jpg)

| Subsystem | Signal / Pin | Connection | Notes |
|---|---|---|---|
| Power Rails | `3V3` / `GND` | Breadboard `+` / `-` rails via T-Cobbler Plus | `3.3 V` logic and divider excitation |
| `ADS7830` ADC (I2C `0x4B`) | `VIN` / `GND` | `+` rail (`3.3 V`) / `-` rail (`GND`) | 8-bit I2C ADC |
| `ADS7830` ADC (I2C `0x4B`) | `SDA` / `SCL` | T-Cobbler `SDA` / `SCL` | Linux I2C bus `1` (`smbus2`) |
| `ADS7830` ADC (I2C `0x4B`) | `A0` (cmd `0x84`) | NTC divider midpoint | 10-sample average per reading |
| 10k NTC Divider | Fixed resistor (`9,850 Ω` measured) | `3.3 V` -> resistor -> `A0` node -> NTC -> `GND` | `R0 = 10 kΩ`, `B = 3950`, `T0 = 298.15 K` |
| `DHT11` Sensor | `VCC` (Pin 1) | `+` rail (`3.3 V`) | - |
| `DHT11` Sensor | `DATA` (Pin 2) | T-Cobbler `#17` (`GPIO17`) + 10 kΩ pull-up to `3.3 V` | `dtoverlay=dht11,gpiopin=17` (IIO `iio:device0`) |
| `DHT11` Sensor | `NC` (Pin 3) / `GND` (Pin 4) | Unconnected / `-` rail (`GND`) | - |

---

### 2.2 Stage 2 - ESP32-C3 SuperMini Prototype (Ukulele Pilot)

The ESP32-C3 SuperMini prototype moved sampling onto a compact microcontroller with hardware ADC oversampling (`32×` in Wi-Fi lab logger, `16×` in local LittleFS logger) and Steinhart-Hart B-parameter conversion (`R0 = 10 kΩ`, `B = 3950`, `VCC = 3300 mV`).

![ESP32-C3 SuperMini Breadboard Prototype Diagram](../assets/breadboard_esp32c3_prototype.jpg)

| Subsystem | ESP32-C3 Pin | Wiring / Notes | Firmware Constant |
|---|---|---|---|
| Wood Contact NTC | `GPIO4` (ADC1) | `3.3 V` -> `9,850 Ω` measured resistor -> `GPIO4` -> `10k NTC` -> `GND` *(updated in firmware after pilot; pilot CSVs used `10,000 Ω` nominal)* | `PIN_NTC = 4` |
| Ambient Temp & RH (DHT11) | `GPIO6` | `VCC` -> `3.3 V`, `GND` -> `GND`, `DATA` -> `GPIO6` with `10 kΩ` pull-up to `3.3 V` | `PIN_DHT = 6` |
| Onboard Status LED | `GPIO8` | Active-LOW onboard blue LED (`LOW` = ON, `HIGH` = OFF); pulses 80 ms on sample write | `PIN_LED = 8` |
| Original RGB LED *(v1)* | Left-side GPIOs | Common-cathode 4-pin RGB LED with series resistors -> **burned out during bench testing** | Replaced by 3× WS2812B in v2 |
| Power | `5V` / `GND` or USB-C | Lab bench powered via USB / power bank (see self-heating caveat below) | - |

---

## 3. Thermistor Mounting (Nitrocellulose-Safe)

Nitrocellulose lacquer on vintage and high-end acoustic guitars reacts with tape, vinyl, rubberized foam, and most glues, so I would not stick the thermistor directly to the wood. Instead, the mount should use a soft felt or silicone sleeve wrapped in cotton/microfiber that rests gently against the body or neck block without adhesive contact. Heat conducts through thin felt/silicone in a few seconds while keeping the finish isolated.

---

## 4. Prototyping Issues & Design Decisions

During bench testing and the ukulele pilot, I ran into a few practical hardware issues that shaped the next revision:

1. **3.3V rail short on the vero board:** An early wiring mistake shorted the `3.3 V` rail through the onboard LDO. Since then I check rail continuity before powering up and keep exposed thermistor leads heat-shrunk so they cannot touch strings or metal latches.
2. **Burned-out RGB LED:** The 4-pin common-cathode RGB LED in the breadboard layout burned out during testing. To keep collecting data instead of stalling the pilot, I added the temporary Wi-Fi lab logger. For v2, the status LED moves onto a proper PCB with current-limiting resistors (no Wi-Fi).
3. **Power-bank auto-shutoff & self-heating:** Keeping the ESP32-C3 awake continuously warmed the board by `~2-3 °C` (skewing nearby air readings) and triggered smart power-bank shutoffs. In v2 I switched to deep sleep on a direct battery cell so average power and self-heating stay negligible.
4. **DHT11 accuracy limits:** In `Thermistor vs DHT11 test/`, the DHT11 showed `0.1 °C` / `1%` step quantization, ~`0.8 °C` offset against the NTC (`+0.79 °C` room, `+0.81 °C` windowsill), and occasional failed reads (`99.2%` / `98.5%` success). Its `±2 °C / ±5% RH` tolerance was enough for a large cold shock, so for v2 I moved to a calibrated I2C sensor (`HDC2080` in the KiCad PCB draft; `SHT30`/`SHT40` also work).
5. **Instrument test scope:** The initial thermal constants (`τ_closed = 23.82 min`, `τ_open = 3.49 min`) come from a [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) (laminate African Sapele, padded gig bag). Both closed-case and open-shock cycles are now also logged on a full-size [**Parkwood W81E-WBAG-BKS**](https://guitarhouse.by/parkwood-w81e-wbag-bks-elektroakusticheskaya-gitara-chernaya-s-chekhlom) dreadnought (`τ_cool = 30.33 / 27.99 min`, `τ_closed = 25.19 min` free / `31.41 min` adj., `τ_open = 6.87 min`, `+0.49` vs. `+1.89 °C/min`).

---

## 5. v2 KiCad PCB Draft

I put together an initial `57.5 × 30.0 mm` KiCad project in [`Guitar case.kicad_pcb`](../hardware/kicad/Guitar%20case.kicad_pcb), [`Guitar case.kicad_sch`](../hardware/kicad/Guitar%20case.kicad_sch), and [`Guitar case.csv`](../hardware/kicad/Guitar%20case.csv).

![First-draft v2 KiCad PCB Top Preview](../assets/pcb_v2_top_preview.png)

- **Main parts:** `ATtiny1616-M` (`VQFN-20`), `HDC2080` (`TI S-PWSON-N6` I2C temp/RH), `CR2032` holder (`Panasonic HFN`), `TH1` (`JST-SH` 2-pin connector for the 10k NTC), `D1` (`LED_KRGB` 1210 RGB LED + `3× 220 Ω`), `C1/C3/C4` (`0.1 µF`), `C2` (`47 µF`), `R1/R5/R6` (`10 kΩ`), and `TP1-3` (`UPDI`).
- **Power saving:** I wired the NTC divider (`R1` + `TH1`) to `PA1` instead of `+3V`, so the MCU only powers the thermistor during a measurement instead of draining the `CR2032` continuously.

**What still needs work:**
1. **Routing & cleanup (first-time KiCad layout):** This is my first PCB design, so the layout is rough and still unrouted (`0` tracks, `35` unrouted connections across `14` nets). I still need to add a `GND` pour and thermal vias under `U2`'s exposed pad, clean up `3` silkscreen overlaps (`R3`/`R4`), clear `11` ERC errors (`9` unused `U2` pins + `2` missing `PWR_FLAG`), and add silkscreen labels for `TP1-3`/`TH1`/`D1`.
2. **No enclosure yet:** I have not designed a case or housing for either a DIY build or a finished unit, and the board does not have mounting holes yet.
3. **Assembly:** Using `0402` passives, `VQFN-20` (`0.4 mm` pitch), and `HDC2080` (`S-PWSON-N6`) makes it compact for SMT/reflow assembly, though harder to hand-solder than larger packages.
4. **LED voltage on `CR2032`:** Blue and green LED channels typically need `Vf ≈ 2.8-3.2 V`, while a `CR2032` drops toward `2.4-2.6 V` under load, so I need to check brightness before ordering boards.
5. **Firmware port:** The math in `acclimation_logic.h` was drafted alongside the earlier `ESP32-C3` notes in `V2_ARCHITECTURE.md`, so I still need to port it into firmware for `ATtiny1616` + `HDC2080`.
