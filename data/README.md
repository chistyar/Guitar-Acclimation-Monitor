# Experimental Datasets (2026-12-21 Ukulele Pilot Test)

> **Important Scope Note:** All thermal acclimation datasets in this folder were recorded during the **2026-12-21 Ukulele Pilot Test** (ukulele body inside a padded case). A full-size acoustic guitar comparison test is scheduled separately and will be documented in a later update.

## Files

- `guitar_full_2026-12-21.csv` — Complete lab testbench log across `boot_id` `1..12` (`13,823` data rows). Includes early bench checks (`boot 1..8`, `10..11`), the early cooling test (`boot 9`), and the full 3.5-hour 1 Hz ukulele pilot (`boot 12`).
- `guitar_open_test_2026-12-21.csv` — Focused slice of `boot 12` (`948` data rows, `sample` `11152..12099`, `17:45:00 -> 18:00:51`) capturing the **open-immediately thermal shock test** on the cold ukulele.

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

| `boot_id` | Rows | Start | End | NTC (°C) | DHT11 (°C) | RH (%) | Purpose / Notes |
|---:|---:|---|---|---:|---:|---:|---|
| 1 | 33 | `2026-12-20 16:07:08` | `2026-12-20 16:08:09` | 24.41–25.63 | 23.2–23.3 | 24.9–25.7 | Initial ESP32-C3 Wi-Fi bench bring-up |
| 2 | 266 | `2026-12-20 16:07:08` | `2026-12-20 16:20:38` | 23.64–24.79 | 22.8–23.2 | 24.9–25.7 | Short bench logging test |
| 3 | 30 | `2026-12-20 16:06:04` | `2026-12-20 16:27:59` | 23.79–24.47 | 22.7–22.8 | 25.2–25.7 | Short bench logging test |
| 4 | 29 | `2026-12-20 16:27:27` | `2026-12-20 16:28:14` | 25.83–26.17 | 22.2–22.6 | 25.8–26.8 | Short bench logging test |
| 5 | 24 | `2026-12-20 16:58:32` | `2026-12-20 17:00:17` | 24.44–25.27 | 22.2–22.6 | 29.0–29.6 | Short bench logging test |
| 6 | 50 | `2026-12-20 16:59:16` | `2026-12-20 17:01:32` | 24.76–25.64 | 22.6–22.7 | 29.5–29.9 | Short bench logging test |
| 7 | 23 | `2026-12-20 17:00:21` | `2026-12-20 17:02:27` | 24.97–25.82 | 22.7–22.8 | 29.9–30.6 | Short bench logging test |
| 8 | 458 | `2026-12-20 17:01:40` | `2026-12-20 17:10:36` | 23.59–25.94 | 22.7–22.8 | 30.0–31.0 | Pre-pilot indoor bench stabilization |
| 9 | 777 | `2026-12-20 17:31:46` | `2026-12-21 14:33:59` | 12.80–23.17 | 0.6–22.3 | 27.5–95.1 | Early outdoor cooling test (down to 0.6 C air / 12.80 C NTC) + warming |
| 10 | 7 | `2026-12-21 14:07:47` | `2026-12-21 14:09:25` | 21.67–21.76 | 21.2–22.1 | 38.6–40.7 | Pre-pilot sensor check |
| 11 | 27 | `2026-12-21 14:07:35` | `2026-12-21 14:36:42` | 21.64–21.89 | 22.2–22.4 | 38.2–39.4 | Pre-pilot sensor check |
| 12 | 12,099 | `2026-12-21 14:34:50` | `2026-12-21 18:00:51` | 5.69–22.80 | 2.7–23.0 | 31.3–91.6 | 3.5-hour 1 Hz Ukulele Pilot Test (cooling, closed warming, inside control, open shock) |

## `boot 12` Ukulele Pilot Phases (`2026-12-21`)

1. **Closed-Case Cooling (`14:39:00 -> 15:39:00`):** Case taken outside (~2.8–3.1 °C). Ukulele body cooled from `22.80 °C` (`14:40:05`) down to `6.08 °C` (`15:39:00`), dropping below indoor room dew point (`7.1–7.8 °C`).
2. **Closed-Case Warming (`15:39:00 -> 16:36:25`):** Case brought into warm room (`~20.6 °C / ~43.6% RH`, `T_dew ≈ 7.8 °C`) and kept closed. Exponential warming time constant `τ ≈ 23.8 min` (`15:41:04 -> 16:35:00`, `RMSE ≈ 0.058 °C`), peak 1-min heating rate `+0.57 °C/min`, reaching `18.51 °C` in `~57.4 min`.
3. **Inside-Case Control Test (`16:51:00 -> 17:45:00`):** DHT11 placed *inside* the closed cold case outside. Sealed air absolute humidity held steady at `3.59–3.73 g/m³` (`17:02–17:16`) as RH rose from `34.7%` toward `67.0%`, with zero condensation (`T_wood > T_dew` throughout) and wood lagging inside air by up to `+6.34 °C`.
4. **Open-Immediately Shock Test (`17:45:00 -> 18:00:51`, `guitar_open_test_2026-12-21.csv`):** Cold ukulele (`5.73–5.95 °C`) brought indoors and case opened immediately around `17:49:00`. Time constant dropped to `τ ≈ 3.48 min`, peak 1-min body heating rate jumped to `+4.95 °C/min` (`+7.00 °C/min` air), local RH spiked `67.5% -> 83.3%`, and body crossed `18.5 °C` in `~6.1 min`.
