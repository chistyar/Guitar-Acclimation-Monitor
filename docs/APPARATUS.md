# Apparatus & Experimental Setup

Complete list of instruments, sensors, microcontrollers, and wiring used across the calibration baseline, ukulele pilot, and full-size guitar tests.

## 1. Instruments Tested

| Instrument | Role | Key Specs | Case / Bag |
|---|---|---|---|
| [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) | Pilot instrument (`ukulele_01_partial_cycle`, `ukulele_02_closed_cycle`, `ukulele_03_open_shock_cycle`) | Soprano (12 frets to body / 17 total), laminate African Sapele top/back/sides (arched back), Okoume neck, Walnut fretboard & bridge, Bone nut/saddle | Included padded gig bag |
| [**Parkwood W81E-WBAG-BKS**](https://guitarhouse.by/parkwood-w81e-wbag-bks-elektroakusticheskaya-gitara-chernaya-s-chekhlom) | Full-size guitar (`guitar_01_closed_cycle`, `guitar_02_open_shock_cycle`) | 41" dreadnought electro-acoustic, Spruce top, Mahogany back & sides, Rosewood fretboard, ABS binding, `CE302T` preamp, Black Satin finish | Original padded gig bag (similar to ukulele bag, slightly thinner main fabric) |

## 2. Measurement Rigs

### Stage 1: Calibration Baseline (`Thermistor vs DHT11 test/`)
- **Host:** Raspberry Pi 5 running Raspberry Pi OS
- **ADC:**  `ADS7830` 8-bit I2C ADC 
- **Thermistor:** 10k NTC (`R0 = 10,000 Ω` at `25 °C`, `B = 3950 K`), voltage divider with measured fixed resistor **`9,850 Ω`** (`3.3 V -> 9,850 Ω -> A0 -> NTC -> GND`)
- **Ambient Sensor:** `DHT11` on `GPIO17` with `10 kΩ` pull-up to `3.3 V`, read via Linux kernel IIO driver (`dtoverlay=dht11,gpiopin=17`, `/sys/bus/iio/devices/iio:device0`)

![Raspberry Pi 5 + ADS7830 + DHT11 Calibration Breadboard](../assets/breadboard_rpi_ads7830_dht11.jpg)

### Stage 2 & 3: Pilot Testbench (`data/ukulele_*.csv` & `data/guitar_*.csv`)
- **MCU:** `ESP32-C3 SuperMini` (`4 MB` flash, onboard `12-bit` ADC with `analogReadMilliVolts()` calibration, `WiFi.setTxPower(WIFI_POWER_8_5dBm)` for stable RF link)
- **Wood Contact Sensor:** 10k NTC thermistor (`R0 = 10,000 Ω`, `B = 3950 K`) on `GPIO4` (`ADC1`) with measured **`9,850 Ω`** divider (`32x` oversampling per reading; pilot CSVs were logged with `10,000 Ω` nominal, a `~0.3 °C` calibration shift; firmware updated afterwards)
- **Ambient / Inside-Case Sensor:** `DHT11` on `GPIO6` with `10 kΩ` pull-up to `3.3 V`
- **Status LED:** Onboard blue LED (`GPIO8`, active-LOW; pulses `80 ms` per sample, blinks `5 Hz` on filesystem error or low flash). The original breadboard 4-pin common-cathode RGB LED burned out during bench testing.
- **Storage & Telemetry:** Onboard `LittleFS`  with 1 Hz HTTP POST telemetry to `dashboard/server.py` (used strictly as a lab testbench instead of the burned-out RGB LED)

![ESP32-C3 SuperMini Breadboard Prototype](../assets/breadboard_esp32c3_prototype.jpg)

Editable Fritzing project file for both rigs: [`GuitarAcclimator.fzz`](../assets/GuitarAcclimator.fzz).

## 3. Target v2 Device
- **Concept (earlier doc spec):** `ESP32-C3 SuperMini` (deep sleep), `10k NTC` (`B = 3950 K`), `SHT30`/`SHT40`, `3x WS2812B` LEDs, direct LiPo/LiFePO4 battery, reference logic in [`acclimation_logic.h`](../firmware/v2_indicator_reference/acclimation_logic.h).
- **Current KiCad PCB draft (unrouted first attempt):** [`Guitar case.kicad_pcb`](../hardware/kicad/Guitar%20case.kicad_pcb) (`57.5 × 30.0 mm`) switches to ultra-low-power **`ATtiny1616-M`** (`VQFN-20`), **`HDC2080`** (`I2C` temp/RH), **`CR2032`**, `JST-SH` NTC connector (`PA1`-gated), `1210` RGB LED (`D1`), and `TP1-3` (`UPDI`).
- **Missing / limitations:** routing is not finished (`35` unrouted connections across `14` nets), layout is a first-time KiCad draft (not optimized or fab-ready), and **no enclosure or case** exists yet (neither DIY nor finished), with no mounting holes.

## 4. Test Conditions Summary

| Test ID | Duration | Instrument | DHT11 Placement | Outside / Room Air |
|---|---:|---|---|---|
| `ukulele_01_partial_cycle` | `~26.4 min` | Flight NUS350 DC | Outside case | Outdoor dip to `0.6 °C`, incomplete cycle |
| `ukulele_02_closed_cycle` | `~133.0 min` (`~2.2 h`) | Flight NUS350 DC | Outside case | Outdoor median `~2.9 °C` -> room `~20.6 °C / 43.7% RH` |
| `ukulele_03_open_shock_cycle` | `~71.1 min` (`~1.2 h`) | Flight NUS350 DC | Inside case (`~54 min`), then exposed on opening (`~12 min`) | Cold closed case -> opened immediately into warm room |
| `guitar_01_closed_cycle` | `~155.9 min` (`~2.6 h`) | Parkwood W81E-WBAG-BKS | Outside case | Balcony `~12.0 °C` -> closed room warming `22.3 -> 22.9 °C / 37.3% RH` (no condensation risk) |
| `guitar_02_open_shock_cycle` | `~103.9 min` (`~1.7 h`) | Parkwood W81E-WBAG-BKS | Outside case | Balcony `~11.6 °C` -> opened immediately in `23.4 °C / 39.9% RH` room (no condensation risk) |
