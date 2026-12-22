# Experimental Datasets (Ukulele Pilot Test)

> **Important Scope Note:** All thermal acclimation datasets in this folder were recorded during the **Ukulele Pilot Test** on a [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) (laminate African Sapele top/back/sides, Okoume neck, Walnut fretboard/bridge, inside its included padded gig bag). A full-size acoustic guitar comparison test is scheduled separately and will be documented in a later update.

## Files

- `guitar_full_2026-12-21.csv` — Complete lab testbench log across `boot_id` `1..12` (`13,823` data rows). Includes early bench checks (`boot 1..8`, `10..11`), the early cooling test (`boot 9`, `~26 min`), and the full `~3.4 h` 1 Hz ukulele pilot (`boot 12`).
- `guitar_open_test_2026-12-21.csv` — Focused slice of `boot 12` (`948` data rows, `~16 min`) capturing the **open-immediately thermal shock test** on the cold ukulele.

*(The separate Raspberry Pi 5 + ADS7830 calibration datasets remain untouched in `../Termistor vs DHT11 test/`.)*

## CSV Schema

Both CSV files share the exact 8-column format produced by `dashboard/server.py`:

| Column | Type | Description |
|---|---|---|
| `timestamp` | `YYYY-MM-DD HH:MM:SS` | Host PC receive timestamp (local time) |
| `boot_id` | integer | Monotonic ESP32 boot counter stored in NVS (`1..12`) |
| `sample` | integer | 1-based sample counter within each `boot_id` |
| `sec` | integer | ESP32 uptime in seconds (`millis() / 1000`) |
| `thermistor_c` | float | 10k NTC contact thermistor temperature (°C, Steinhart-Hart `B = 3950`) |
| `dht11_c` | float or `"ERR"` | DHT11 air temperature (°C); `"ERR"` on failed sensor reads |
| `diff_c` | float or empty | `thermistor_c - dht11_c` (°C); empty when `dht11_c == "ERR"` |
| `humidity_pct` | float or `"ERR"` | DHT11 relative humidity (%); `"ERR"` on failed sensor reads |

When parsing with `pandas`, coerce `thermistor_c`, `dht11_c`, `diff_c`, and `humidity_pct` using `pd.to_numeric(..., errors="coerce")`.

## `boot_id` (`1..12`) Summary (`guitar_full_2026-12-21.csv`)

| `boot_id` | Rows | Duration | NTC (°C) | DHT11 (°C) | RH (%) | Purpose / Notes |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 33 | `~1 min` | 24.41–25.63 | 23.2–23.3 | 24.9–25.7 | Initial ESP32-C3 Wi-Fi bench bring-up |
| 2 | 266 | `~14.6 min` | 23.64–24.79 | 22.8–23.2 | 24.9–25.7 | Short bench logging test |
| 3 | 30 | `~32 s` | 23.79–24.47 | 22.7–22.8 | 25.2–25.7 | Short bench logging test |
| 4 | 29 | `~29 s` | 25.83–26.17 | 22.2–22.6 | 25.8–26.8 | Short bench logging test |
| 5 | 24 | `~1.1 min` | 24.44–25.27 | 22.2–22.6 | 29.0–29.6 | Short bench logging test |
| 6 | 50 | `~1.2 min` | 24.76–25.64 | 22.6–22.7 | 29.5–29.9 | Short bench logging test |
| 7 | 23 | `~55 s` | 24.97–25.82 | 22.7–22.8 | 29.9–30.6 | Short bench logging test |
| 8 | 458 | `~8.0 min` | 23.59–25.94 | 22.7–22.8 | 30.0–31.0 | Pre-pilot indoor bench stabilization |
| 9 | 777 | `~26.4 min` | 12.80–23.17 | 0.6–22.3 | 27.5–95.1 | Early outdoor cooling test (down to 0.6 C air / 12.80 C NTC) + warming |
| 10 | 7 | `~1.6 min` | 21.67–21.76 | 21.2–22.1 | 38.6–40.7 | Pre-pilot sensor check |
| 11 | 27 | `~1.8 min` | 21.64–21.89 | 22.2–22.4 | 38.2–39.4 | Pre-pilot sensor check |
| 12 | 12,099 | `~3.4 h` | 5.69–22.80 | 2.7–23.0 | 31.3–91.6 | 1 Hz Ukulele Pilot Test (cooling, closed warming, inside control, open shock) |

## `boot 12` Ukulele Pilot Phases

1. **Closed-Case Cooling (`~59 min`):** Case taken outside (~2.8–3.1 °C). Ukulele body cooled from `22.80 °C` down to `6.08 °C`, dropping below indoor room dew point (`7.1–7.8 °C`).
2. **Closed-Case Warming (`~57 min`):** Case brought into warm room (`~20.6 °C / ~43.6% RH`, `T_dew ≈ 7.8 °C`) and kept closed. Exponential warming time constant `τ ≈ 23.8 min` (`54 min` fit window, `RMSE ≈ 0.058 °C`), peak 1-min heating rate `+0.57 °C/min`, reaching `18.51 °C` in `~57.4 min`.
3. **Inside-Case Control Test (`~54 min`):** DHT11 placed *inside* the closed cold case outside. Sealed air absolute humidity held steady at `3.59–3.73 g/m³` (during a `14 min` steady window) as RH rose from `34.7%` toward `67.0%`, with zero condensation (`T_wood > T_dew` throughout) and wood lagging inside air by up to `+6.34 °C`.
4. **Open-Immediately Shock Test (`~16 min` slice, `~12 min` post-open, `guitar_open_test_2026-12-21.csv`):** Cold ukulele (`5.73–5.95 °C`) brought indoors and case opened immediately. Time constant dropped to `τ ≈ 3.48 min`, peak 1-min body heating rate jumped to `+4.95 °C/min` (`+7.00 °C/min` air), local RH spiked `67.5% -> 83.3%` in `~90 s`, and body crossed `18.5 °C` in `~6.1 min`.
