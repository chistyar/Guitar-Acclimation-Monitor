# Hardware Architecture, BOM & Breadboard Wiring

**Guitar Acclimation Monitor** is designed as a **simple DIY case device**. During the **Ukulele Pilot Test**, a Wi-Fi + `localhost` telemetry setup (`firmware/esp32_wifi_logger/` + `dashboard/`) was used strictly as a **lab testbench** after the breadboard common-cathode RGB LED burned out, allowing continuous 1 Hz logging and observation without a working status LED.

---

## 1. Bill of Materials (BOM)

> **Scope Note:** The table below lists core electronics components. **Battery, enclosure, and custom PCB depend on the builder's case layout and power choice.**

| Component | Pilot (v1 Lab Testbench) | Target v2 Device | Purpose |
|---|---|---|---|
| Microcontroller | ESP32-C3 SuperMini | ESP32-C3 SuperMini (deep sleep) | 12-bit ADC, sensor read, status logic |
| Wood Contact Sensor | 10k NTC Thermistor (`B = 3950`) | 10k NTC Thermistor (`B = 3950`) | Fast, smooth acoustic body temperature |
| Voltage Divider Resistor | 9,850 Ω measured (nominal 10 kΩ) | 10 kΩ (1% metal film) | Half-bridge divider for NTC on `GPIO4` |
| Ambient Air / RH Sensor | DHT11 + 10 kΩ pull-up on `GPIO6` | SHT30 / SHT40 (I2C) or upgraded external sensor | Room temperature & RH for dew-point math |
| Visual Status Output | Common-cathode RGB LED *(burned out)* + onboard `GPIO8` LED | 3× WS2812B addressable LEDs | Red / Yellow / Green + humidity status |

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

## 3. Nitrocellulose-Safe Non-Adhesive Thermistor Mount

Many vintage and high-end acoustic guitars (and some boutique instruments) use **nitrocellulose lacquer**, which reacts chemically with adhesive tapes, vinyl, rubberized foam, and cyanoacrylate/hot-melt glues - causing permanent finish softening, blushing, or burn marks.

**Mounting Rule for Guitar Cases:**
- **NEVER** tape, glue, or stick the thermistor bead or wiring directly onto nitrocellulose lacquer.
- **Recommended non-adhesive mount:** Seat the thermistor inside a soft, untreated cotton/microfiber-wrapped **felt or silicone clip** (or a padded soundhole/case-lip cushion) that rests gently against the back/side or neck block without adhesives or PVC/vinyl contact.
- The 10k NTC thermal bead conducts through thin felt/silicone within seconds while keeping the finish chemically isolated.

---

## 4. Honest Engineering Challenges & Caveats

I hit several real hardware and thermal issues while building and testing the pilot rig. Documenting them openly is essential for anyone reproducing or iterating on this design:

1. **3.3V LDO Short During Early Prototyping:**
   - An early breadboard wiring mistake shorted the `3.3 V` rail regulated by the onboard LDO. Always verify rail continuity with a multimeter before plugging in USB-C or a battery, and keep exposed NTC leads heat-shrunk so they cannot short against metal case latches or strings.
2. **Burned-Out Common-Cathode RGB LED -> Wi-Fi Testbench Pivot & 3× WS2812B in v2:**
   - The single 4-pin common-cathode RGB LED shown on the left side of the ESP32-C3 breadboard diagram burned out on the bench. Rather than stopping the pilot experiments, I pivoted to `firmware/esp32_wifi_logger/` + `dashboard/` (`localhost:8080`) purely as a **lab testbench** to observe live readings and record 1 Hz CSV logs.
   - For **v2**, I replace the discrete 4-pin RGB LED with **3× addressable WS2812B LEDs** on a single data line - giving separate, unmistakable Red/Yellow/Green acclimation + humidity indication with built-in current control.
3. **ESP32-C3 SuperMini Wi-Fi `WIFI_POWER_8_5dBm` Fix:**
   - On the ESP32-C3 SuperMini, default maximum Wi-Fi TX power frequently triggers RF brownouts, poor antenna coupling, and association drops on compact boards. In `firmware/esp32_wifi_logger/esp32_wifi_logger.ino`, capping TX power via `WiFi.setTxPower(WIFI_POWER_8_5dBm)` stabilized the lab telemetry link across the 3.5-hour `ukulele_02_closed_cycle` / `ukulele_03_open_shock_cycle` run.
   - *(Note: The target v2 device does not need Wi-Fi at all.)*
4. **Power-Bank Auto-Shutoff & `+2..3 °C` Continuous Self-Heating -> Deep Sleep in v2:**
   - Running the ESP32-C3 continuously (`1 Hz` polling + active Wi-Fi) warms the PCB/enclosure by **~2–3 °C**, biasing an attached ambient sensor if placed nearby, and draws enough irregular current to either drain small cells quickly or trigger auto-shutoff on smart USB power banks when idle.
   - **v2 Solution:** Use **ESP32-C3 deep sleep** with a dedicated LiPo/LiFePO4 or primary cell (no smart power-bank keep-alive needed). Waking briefly on a timer or lid/button check to read sensors and update LEDs eliminates continuous self-heating.
5. **DHT11 `±2 °C / ±5% RH` Accuracy & Quantization Limits -> SHT30/SHT40 in v2:**
   - As proven in `Thermistor vs DHT11 test/`, the DHT11 suffers from `0.1 °C` / `1%` step quantization, sluggish response, ~`0.8 °C` offset relative to the NTC (`+0.79 °C` room, `+0.81 °C` windowsill), and occasional failed reads (`99.2%` and `98.5%` success rates). Its `±2 °C / ±5% RH` datasheet tolerance is adequate for a coarse lab pilot (`16 °C` cold shock) but too loose near dew-point thresholds.
   - **v2 Solution:** Replace DHT11 on the ambient/room channel with a calibrated I2C sensor such as **SHT30** or **SHT40** (`±0.2 °C / ±2% RH` typical, reliable I2C reads).
6. **Pilot Calibration Scope (Ukulele vs Full-Size Guitar):**
   - All thermal time constants (`τ_closed = 23.82 min`, `τ_open = 3.49 min`) in the initial dataset were measured on a [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) (laminate African Sapele top/back/sides, arched back, Okoume neck, Walnut fretboard/bridge) in its included padded gig bag. A full-size acoustic guitar has higher body volume and thermal mass and will be tested separately to refine wait-time expectations (though real-time `ΔT` + dew-point sensing in v2 adapts automatically to any instrument).

---

## 5. v2 KiCad PCB Draft & Honest Limitations

An unrouted first-draft KiCad project (`57.5 × 30.0 mm`) is included in [`Guitar case.kicad_pcb`](../hardware/kicad/Guitar%20case.kicad_pcb), [`Guitar case.kicad_sch`](../hardware/kicad/Guitar%20case.kicad_sch), and [`Guitar case.csv`](../hardware/kicad/Guitar%20case.csv).

![First-draft v2 KiCad PCB Top Preview](../assets/pcb_v2_top_preview.png)

- **Main components (BOM):** `ATtiny1616-M` (`VQFN-20`), `HDC2080` (`TI S-PWSON-N6` I2C temp/RH), `CR2032` holder (`Panasonic HFN`), `TH1` (`JST-SH` 2-pin connector for 10k NTC), `D1` (`LED_KRGB` 1210 RGB LED + `3× 220 Ω`), `C1/C3/C4` (`0.1 µF`), `C2` (`47 µF`), `R1/R5/R6` (`10 kΩ`), and `TP1-3` (`UPDI`).
- **Good design decision:** the NTC voltage divider (`R1` + `TH1`) is power-gated from `PA1` instead of tied permanently to `+3V`, avoiding continuous coin-cell drain during sleep.

**Known limitations & missing work:**
1. **First-ever KiCad / PCB layout (not optimal, unrouted):** `0` tracks, `35` unconnected pads, no `GND` pour or thermal vias under `U2`'s exposed pad, `3` silkscreen overlap warnings (`R3`/`R4`), `11` ERC errors (`9` unused `U2` pins + `2` missing `PWR_FLAG`), and no silkscreen labels on `TP1-3`/`TH1`/`D1`.
2. **No enclosure / housing:** there is currently **no case or enclosure** designed for either a DIY build or a finished product, and the board has no mounting holes yet.
3. **Difficult hand-soldering:** `0402` passives, `VQFN-20` (`0.4 mm` pitch), and `HDC2080` (`S-PWSON-N6`) are well suited for reflow/SMT assembly but hard to hand-solder for beginners.
4. **LED voltage vs `CR2032`:** blue/green LED channels typically need `Vf ≈ 2.8-3.2 V`, while a `CR2032` sags toward `2.4-2.6 V` under load; verify brightness before fabrication.
5. **Logic compatibility:** the earlier `ESP32-C3` concept in `V2_OFFLINE_ARCHITECTURE.md` uses the same math header (`acclimation_logic.h`), which still needs to be ported into firmware for `ATtiny1616` + `HDC2080`.