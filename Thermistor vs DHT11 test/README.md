# Thermistor vs DHT11 Test (Raspberry Pi 5)

Simultaneous comparison of a 10k NTC thermistor (via ADS7830 I2C ADC) and a DHT11 sensor (via Linux kernel IIO driver).

## Hardware Setup
- **DHT11:** `GPIO17` with 10 kΩ pull-up resistor to `3.3V`
  - Kernel overlay enabled in `/boot/firmware/config.txt`: `dtoverlay=dht11,gpiopin=17`
  - Exposed at `/sys/bus/iio/devices/iio:device0`
- **NTC Thermistor:** `ADS7830` at I2C address `0x4B`, channel `A0` (`0x84`)
  - Divider: `3.3V -> 9850 Ω -> A0 -> Thermistor (R0 = 10 kΩ, B = 3950) -> GND`

## Usage
```bash
python3 -u compare.py 600 2
```
Arguments: `COUNT` (default `600`) and `INTERVAL` in seconds (default `2.0`). Exports `thermistor_vs_dht11.csv` and `thermistor_vs_dht11.xlsx` with `=AVERAGE(...)` formulas.

## Test Results (20 min each, 600 samples, 2 s interval)

| Test | Files | Thermistor avg | DHT11 avg | Avg diff (Therm − DHT11) | Avg humidity | DHT11 ok |
|---|---|---:|---:|---:|---:|---:|
| 1. Room | `thermistor_vs_dht11.xlsx` / `.csv` | 23.54 °C | 22.75 °C | +0.79 °C | 43.47 % | 595/600 (99.2%) |
| 2. Windowsill | `thermistor_vs_dht11_windowsill.xlsx` / `.csv` | 19.80 °C | 18.99 °C | +0.81 °C | 50.06 % | 591/600 (98.5%) |
