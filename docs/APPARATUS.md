# Apparatus & Experimental Setup

Complete list of instruments, sensors, microcontrollers, and wiring used across the calibration baseline and ukulele pilot tests.

## 1. Instruments Tested

| Instrument | Role | Key Specs | Case / Bag |
|---|---|---|---|
| [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) | Pilot instrument (`ukulele_01_partial_cycle`, `ukulele_02_closed_cycle`, `ukulele_03_open_shock_cycle`) | Soprano (12 frets to body / 17 total), laminate African Sapele top/back/sides (arched back), Okoume neck, Walnut fretboard & bridge, Bone nut/saddle | Included padded gig bag |
| *Full-size acoustic guitar* | *Planned comparison test* | *TBD* | *TBD* |

## 2. Measurement Rigs

### Stage 1: Calibration Baseline (`Thermistor vs DHT11 test/`)
- **Host:** Raspberry Pi 5 running Debian / Raspberry Pi OS
- **ADC:** Adafruit `ADS7830` 8-bit I2C ADC (bus `1`, address `0x4B`, single-ended channel `A0` / command `0x84`)
- **Thermistor:** 10k NTC (`R0 = 10,000 Ω` at `25 °C`, `B = 3950 K`), voltage divider with measured fixed resistor **`9,850 Ω`** (`3.3 V -> 9,850 Ω -> A0 -> NTC -> GND`)
- **Ambient Sensor:** `DHT11` on `GPIO17` with `10 kΩ` pull-up to `3.3 V`, read via Linux kernel IIO driver (`dtoverlay=dht11,gpiopin=17`, `/sys/bus/iio/devices/iio:device0`)

![Raspberry Pi 5 + ADS7830 + DHT11 Calibration Breadboard](../assets/breadboard_rpi_ads7830_dht11.jpg)

### Stage 2: Ukulele Pilot Testbench (`data/ukulele_*.csv`)
- **MCU:** `ESP32-C3 SuperMini` (`4 MB` flash, onboard `12-bit` ADC with `analogReadMilliVolts()` calibration, `WiFi.setTxPower(WIFI_POWER_8_5dBm)` for stable RF link)
- **Wood Contact Sensor:** 10k NTC thermistor (`R0 = 10,000 Ω`, `B = 3950 K`) on `GPIO4` (`ADC1`) with measured **`9,850 Ω`** divider (`32x` oversampling per reading; pilot CSVs were logged with `10,000 Ω` nominal, a `~0.3 °C` calibration shift; firmware updated afterwards)
- **Ambient / Inside-Case Sensor:** `DHT11` on `GPIO6` with `10 kΩ` pull-up to `3.3 V`
- **Status LED:** Onboard blue LED (`GPIO8`, active-LOW; pulses `80 ms` per sample, blinks `5 Hz` on filesystem error or low flash). The original breadboard 4-pin common-cathode RGB LED burned out during bench testing.
- **Storage & Telemetry:** Onboard `LittleFS` (`~1.44 MB` partition, immediate `flush`/`close` backup + `/queue.csv` retry queue) with 1 Hz HTTP POST telemetry to `dashboard/server.py` (used strictly as a lab testbench instead of the burned-out RGB LED)

![ESP32-C3 SuperMini Breadboard Prototype](../assets/breadboard_esp32c3_prototype.jpg)

Editable Fritzing project file for both rigs: [`../assets/GuitarAcclimator.fzz`](../assets/GuitarAcclimator.fzz).

## 3. Target Standalone Offline Build (v2)
- **MCU:** `ESP32-C3 SuperMini` running in **deep sleep** (eliminates continuous `+2..3 °C` self-heating and power-bank auto-shutoff)
- **Contact Sensor:** 10k NTC thermistor (`B = 3950 K`) on `GPIO4` inside a **non-adhesive**, nitrocellulose-safe felt or silicone mount
- **Room Sensor:** `SHT30` / `SHT40` (I2C, `±0.2 °C / ±2% RH` typical) replacing `DHT11`
- **Indicator:** **3x addressable `WS2812B` LEDs** (Red / Yellow / Green + humidity warning)
- **Power:** Direct Li-ion / LiPo or LiFePO4 battery (no USB power bank)
- **Software:** Reference decision logic only in [`../firmware/v2_indicator_reference/acclimation_logic.h`](../firmware/v2_indicator_reference/acclimation_logic.h) (no Wi-Fi, no app, no cloud)

## 4. Test Conditions Summary

| Test ID | Duration | Instrument | DHT11 Placement | Outside / Room Air |
|---|---:|---|---|---|
| `ukulele_01_partial_cycle` | `~26.4 min` | Flight NUS350 DC | Outside case | Outdoor dip to `0.6 °C`, incomplete cycle |
| `ukulele_02_closed_cycle` | `~133.0 min` (`~2.2 h`) | Flight NUS350 DC | Outside case | Outdoor median `~2.9 °C` -> room `~20.6 °C / 43.7% RH` |
| `ukulele_03_open_shock_cycle` | `~71.1 min` (`~1.2 h`) | Flight NUS350 DC | Inside case (`~54 min`), then exposed on opening (`~12 min`) | Cold closed case -> opened immediately into warm room |
