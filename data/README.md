# Experimental Datasets (Ukulele Pilot & Full-Size Guitar)

> **Scope Note:** The three `ukulele_*.csv` files were recorded on a [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) (laminate African Sapele top/back/sides, Okoume neck, Walnut fretboard/bridge, inside its included padded gig bag). Both `guitar_*.csv` files were recorded on a [**Parkwood W81E-WBAG-BKS**](https://guitarhouse.by/parkwood-w81e-wbag-bks-elektroakusticheskaya-gitara-chernaya-s-chekhlom) dreadnought electro-acoustic guitar in its original padded gig bag (similar construction, slightly thinner main fabric).

## Datasets

| File | `test_id` | Rows | Duration | DHT11 Placement | Description |
|---|---|---:|---:|---|---|
| `ukulele_01_partial_cycle.csv` | `ukulele_01_partial_cycle` | 777 | `~26.4 min` | Outside case | **Partial cycle** (did not hold long enough in cold or warm). Air dropped to `0.6 °C`, body to `12.80 °C`. |
| `ukulele_02_closed_cycle.csv` | `ukulele_02_closed_cycle` | 7,965 | `~133.0 min` (`~2.2 h`) | Outside case | **Full closed-case cycle**: cooling (`~59 min`, down to `6.08 °C` at `~2.9 °C` outside) + closed-case warming (`~57 min` to `18.5 °C`, `τ = 23.82 min`). |
| `ukulele_03_open_shock_cycle.csv` | `ukulele_03_open_shock_cycle` | 4,134 | `~71.1 min` (`~1.2 h`) | Inside case (control), then exposed on opening | **Full control + open-shock cycle**: sealed cold case (`~54 min`, steady abs. humidity `3.59-3.73 g/m³`, `+7.68 °C` min dew margin) + open-immediately shock (`~12 min`, `τ = 3.49 min`, `+4.95 °C/min`, RH spike `67.5% -> 83.3%`, `+1.12 °C` min dew margin = condensation risk). |
| `guitar_01_closed_cycle.csv` | `guitar_01_closed_cycle` | 9,347 | `~155.9 min` (`~2.6 h`) | Outside case | **Full-size guitar closed-case cycle**: cooling (`~65 min`, down to `13.37 °C` at `~12.0 °C` outside, `τ_cool = 30.33 min`) + closed warming (`~76 min` to `21.46 °C`, `τ_free = 25.19 min` / `τ_adj = 31.41 min`, `+0.49 °C/min`). Min dew margin `+6.16 °C` (no condensation risk in this milder balcony run). |
| `guitar_02_open_shock_cycle.csv` | `guitar_02_open_shock_cycle` | 6,126 | `~103.9 min` (`~1.7 h`) | Outside case | **Full-size guitar open-shock cycle**: closed cooling (`~53 min`, down to `14.23 °C`, `τ_cool = 27.99 min`) + opened immediately (`~33 min` to `21.81 °C`, `τ_free = 6.87 min`, `+1.89 °C/min`, `3.9×` harsher than closed). Min dew margin `+6.95 °C`. |

*(The separate Raspberry Pi 5 + ADS7830 calibration datasets remain untouched in `../Thermistor vs DHT11 test/`. Note: all Stage 2 & 3 CSVs above were recorded with `R_FIXED = 10,000 Ω` in firmware; the sanitized firmware uses the measured `9,850 Ω` value, a `~0.3 °C` calibration difference.)*

## CSV Schema

All 5 CSV files share the same 7-column format (no dates or boot counters):

| Column | Type | Description |
|---|---|---|
| `test_id` | string | Readable test identifier (`ukulele_01_partial_cycle`, `ukulele_02_closed_cycle`, `ukulele_03_open_shock_cycle`, `guitar_01_closed_cycle`, `guitar_02_open_shock_cycle`) |
| `sample` | integer | 1-based sample counter within each test |
| `elapsed_s` | integer | Elapsed seconds from the start of the test (`0, 1, 2, ...`) |
| `thermistor_c` | float | 10k NTC contact thermistor temperature (°C, Steinhart-Hart `B = 3950`) |
| `dht11_c` | float or `"ERR"` | DHT11 air temperature (°C); `"ERR"` on failed sensor reads |
| `diff_c` | float or empty | `thermistor_c - dht11_c` (°C); empty when `dht11_c == "ERR"` |
| `humidity_pct` | float or `"ERR"` | DHT11 relative humidity (%); `"ERR"` on failed sensor reads |

When parsing with `pandas`, coerce `thermistor_c`, `dht11_c`, `diff_c`, and `humidity_pct` using `pd.to_numeric(..., errors="coerce")`.
