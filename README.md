# Guitar Acclimation Monitor

**Lab report & open-source DIY case indicator (`~$3-5` bare electronics).**  
Replaces cold-weather waiting guesswork with direct wood temperature, thermal gradient, and anti-condensation safety.



---

## Navigation

| Section / Document | What's Inside |
|---|---|
| **[`APPARATUS.md`](docs/APPARATUS.md)** | Instruments, sensors, measured resistor values, and test conditions |
| **[`HARDWARE_AND_WIRING.md`](docs/HARDWARE_AND_WIRING.md)** | Exact pinouts, `~$3-5` BOM and breadboard diagrams |
| **[`GuitarAcclimator.fzz`](assets/GuitarAcclimator.fzz)** | Editable Fritzing project file (both breadboard layouts) |
| **[`Thermistor vs DHT11 test`](Thermistor%20vs%20DHT11%20test/)** | Stage 1 calibration experiment (RPi 5 + `Thermistor with ADS7830` vs `DHT11`, CSV/XLSX) |
| **[`README.md`](data/README.md)** | Stage 2 cleaned datasets (`ukulele_01_partial_cycle`, `ukulele_02_closed_cycle`, `ukulele_03_open_shock_cycle`) |
| **[`COMMUNITY_RESEARCH.md`](docs/COMMUNITY_RESEARCH.md)** | [Reddit `r/AcousticGuitar`](https://www.reddit.com/r/AcousticGuitar/comments/1ymfx9d/comment/19u9ltd39ptpf/) (7.8K views, 37 comments) vs. data |
| **[`V2_ARCHITECTURE.md`](docs/V2_OFFLINE_ARCHITECTURE.md)** | Target offline deep-sleep v2 design + [`acclimation_logic.h`](firmware/v2_indicator_reference/acclimation_logic.h) |
| **[`DEVPOST_SUBMISSION.md`](docs/DEVPOST_SUBMISSION.md)** | Ready-to-paste GenHacks Devpost write-up & checklist |

---

## 1. Objective & Hypothesis

Bringing a cold acoustic instrument into a warm room risks **condensation** and **thermal shock**. On [Reddit `r/AcousticGuitar`](https://www.reddit.com/r/AcousticGuitar/comments/1ymfx9d/comment/19u9ltd39ptpf/), players claim:
 - padded cases do not insulate.
 - equalization takes ~20 min.
 - touching the outside of the case is enough.

**Goal:** Calibrate Thermistor vs DHT11 accuracy. Measure real wood vs. air behavior across guitar and ukulele tests and define a safe threshold.

---

## 2. Apparatus Summary

| Component | Stage 1 (Calibration) | Stage 2 (Pilot Testbench) | Target v2 (Product design) |
|---|---|---|---|
| **Host / MCU** | Raspberry Pi 5 + `ADS7830` | `ESP32-C3 SuperMini` (`12-bit` ADC) | `?` |
| **Wood Sensor** | `10k NTC` (`B = 3950`, `9,850 Ω` div.) | `10k NTC` (`GPIO4`, `9,850 Ω` div.; pilot CSVs logged with `10,000 Ω`, `~0.3 °C` shift) | `10k NTC` (non-adhesive felt/silicone mount) |
| **Air / RH Sensor** | `DHT11` | `DHT11` | `SHT30` / `SHT40` (I2C) |
| **Indicator / Log** | CSV / XLSX | Onboard LED (`GPIO8`) + `LittleFS` + lab Wi-Fi | `3x WS2812B` LEDs (no Wi-Fi) |
| **Instrument** | Bench air (room & windowsill) | [Flight NUS350 DC Soprano Ukulele](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/)<br>Full-size acoustic guitar (planned) | --- |

> **Full details, diagrams & Fritzing source:** [`APPARATUS.md`](docs/APPARATUS.md) · [`HARDWARE_AND_WIRING.md`](docs/HARDWARE_AND_WIRING.md) · [`GuitarAcclimator.fzz`](assets/GuitarAcclimator.fzz)

---

## 3. Stage 1: Sensor Calibration (`Thermistor vs DHT11 test`)

**Purpose:** Compare the measurement difference between a `10k NTC` thermistor and a digital `DHT11` before using them in the prototype.

| Test (`20 min`, `600` samples @ `2 s`) | NTC Avg | DHT11 Avg | Offset (NTC - DHT11) | Avg RH | DHT11 Valid |
|---|---:|---:|---:|---:|---:|
| **Room** | `23.54 °C` | `22.75 °C` | `+0.79 °C` | `43.47%` | `595 / 600` (`99.2%`) |
| **Windowsill** | `19.80 °C` | `18.99 °C` | `+0.81 °C` | `50.06%` | `591 / 600` (`98.5%`) |

> `DHT11` may output errors due to a slow internal refresh cycle and fragile single-wire timing.

**Result:** Across a `~3.8 °C` temperature shift (room vs. windowsill), the `10k NTC` thermistor and `DHT11` maintained a steady **`~0.8 °C` offset** (`+0.79 °C` room, `+0.81 °C` windowsill). 

![Fig. 1: Stage 1 Sensor Calibration](charts/05_thermistor_vs_dht11_calibration.png)  
*Fig. 1. Stage 1 baseline (`Thermistor vs DHT11 test/`): smooth NTC response vs. stepped DHT11 output and read errors.*

---

## 4. Stage 2: Ukulele Pilot Experiment (`data/`)

**Instrument:** [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) (laminate African Sapele, arched back, included padded gig bag).  
**Datasets (`1 Hz`):** `ukulele_01_partial_cycle.csv` (`777` rows, `~26 min`), `ukulele_02_closed_cycle.csv` (`7,965` rows, `~2.2 h`), `ukulele_03_open_shock_cycle.csv` (`4,134` rows, `~1.2 h`).

> **Note:** `ukulele_01_partial_cycle` is an incomplete initial run (not held long enough in cold or warm: air `0.6 °C`, body `12.80 °C`). Full metrics below come from `ukulele_02_closed_cycle` and `ukulele_03_open_shock_cycle`.

### Summary of Experimental Phases

| Phase | Duration | Body (`T`) | `τ` | Peak Rate | Air RH (Start -> End) | Peak RH | Finding |
|---|---:|---:|---:|---:|---:|---:|---|
| **1. Closed Cooling** (`closed_cycle`) | `~59 min` | `22.8 -> 6.1 °C` | `20.0 min` | - | `36.8% -> 91.5%` | `91.5%` | Wood drops below `7.8 °C` dew point |
| **2. Closed Warming** (`closed_cycle`) | `~57 min` | `6.1 -> 18.5 °C` | `23.8 min` | `+0.6 °C/min` | `91.5% -> 43.6%` | `91.6%` | Gentle buffer; `57.9 min` to `|ΔT| <= 2.0 °C`* |
| **3. Inside Control** (`open_shock_cycle`) | `~54 min` | `19.4 -> 6.2 °C` | - | - | `41.9% -> 67.0%` | `67.0%` | Sealed cold case: `+7.68 °C` dew margin |
| **4. Open Shock** (`open_shock_cycle`) | `~12 min` | `5.9 -> 21.1 °C` | **`3.5 min`** | **`+5.0 °C/min`** | `67.8% -> 41.6%` | **`83.3%`** | **`8.7×` harsher**; `+1.12 °C` dew margin (risk) |

> **Main comparison:** Opening early is **`6.8×` faster by `τ`** (`23.8 -> 3.5 min`), **`5.3×` faster to `|ΔT| <= 2.0 °C`** (`11.0 min` vs. `57.9 min`, accounting for warmer room air `23.0 °C` vs. `20.6 °C`), and **`8.7×` harsher** (`+0.6 -> +5.0 °C/min`). Inside the sealed cold case, absolute humidity held steady at **`3.59-3.73 g/m³`** (dew margin `>= +7.68 °C`), whereas opening dropped the margin to **`+1.12 °C`** (**condensation risk** inside the `+2.0 °C` alert zone, not confirmed liquid droplets) and spiked local RH **`67.5% -> 83.3%`** in `~90 s`. Exact values are in [`metrics_summary.json`](analysis/metrics_summary.json).  
> *Calibration sensitivity: subtracting the `~0.8 °C` Stage 1 offset from the NTC reading leaves `|ΔT| = 2.14 °C` at the end of the `70.7 min` closed-warming record (would not hit `GREEN` yet).*

### Experimental Figures

![Fig. 2: Full Combined Thermal Timeline](charts/01_pilot_full_timeline.png)  
*Fig. 2. Combined `~3.4 h` timeline across all 4 phases (`ukulele_02_closed_cycle` + `ukulele_03_open_shock_cycle`).*

![Fig. 3: Closed-Case Warming vs Open-Immediately Shock](charts/02_closed_warming_vs_open_shock.png)  
*Fig. 3. Both warming runs started near `~6 °C`: closed case vs. opened immediately.*

![Fig. 4: Heating Rates and Time Constants](charts/03_heating_rates_and_tau.png)  
*Fig. 4. 1-minute rolling heating rate (`dT/dt`) and fitted exponential time constants (`τ`).*

![Fig. 5: Dew Point Margin and Humidity Control](charts/04_dew_point_and_humidity_control.png)  
*Fig. 5. Top: sealed cold case keeps wood at least `+7.68 °C` above dew point. Bottom: opening triggers an immediate local RH spike (`+1.12 °C` min dew margin = condensation risk).*

> **Dataset details & schema:** [`README.md`](data/README.md) · **Metrics JSON:** [`metrics_summary.json`](analysis/metrics_summary.json)

---

## 5. Stage 3: Full-Size Guitar Test (Planned)

All Stage 2 data above comes from a **laminate soprano ukulele**. A full-size acoustic guitar test is planned next (larger wood mass and air volume should yield slower `τ` values).

| Metric | Ukulele Pilot (`Flight NUS350 DC`) | Full-Size Acoustic Guitar (Planned) |
|---|---|---|
| **Closed Cooling `τ_cool`** | `20.00 min` | *TBD* |
| **Closed Warming `τ_closed`** | `23.82 min` | *TBD* |
| **Open Shock `τ_open`** | `3.49 min` (`6.8×` faster) | *TBD* |
| **Peak Body Rate (`Closed` vs. `Open`)** | `+0.57` vs. `+4.95 °C/min` (`8.7×`) | *TBD* |
| **Time to `|ΔT| <= 2.0 °C` (`Closed` vs. `Open`)** | `57.9 min` vs. `11.0 min` (`5.3×`)* | *TBD* |

---

## 6. Conclusions: Community Claims vs. Measured Data

| Reddit Claim ([`r/AcousticGuitar`](https://www.reddit.com/r/AcousticGuitar/comments/1ymfx9d/comment/19u9ltd39ptpf/)) | Measured Result (Ukulele Pilot) | Verdict |
|---|---|---|
| *"Cases provide no thermal protection"* (`BarbersBasement`) | Closed case cut peak heating rate **`8.7×`** and raised `τ` **`6.8×`** | **Not supported in this pilot** |
| *"Temp equalizes in a few / 20 minutes"* (`Gavtoon`, `TheTurtleCub`) | Reached `|ΔT| <= 2.0 °C` in **`57.9 min`** (closed), not 20 min | **Not supported in this pilot** |
| *"Open when the case feels warm"* (`rogue_jackalope`) | After `~9 min` indoors, air was `19.17 °C` while wood was `8.90 °C` (`-10.28 °C` lag) | **Not supported in this pilot** |
| *"Cold closed cases cause condensation / poly never checks"* (`speakingseriously`) | Inside closed case: steady `3.59-3.73 g/m³` (`+7.68 °C` margin). Opening dropped margin to **`+1.12 °C`** (condensation risk) and spiked RH **`67.5% -> 83.3%`** | **Nuanced** (risk spikes on early opening) |

> **Full community analysis:** [`docs/COMMUNITY_RESEARCH.md`](docs/COMMUNITY_RESEARCH.md)

---

## 7. Target v2 Offline Device & Engineering Caveats

Target standalone device (`~$3-5` bare electronics; battery, enclosure, and PCB separate) uses **reference decision logic only** in [`firmware/v2_indicator_reference/acclimation_logic.h`](firmware/v2_indicator_reference/acclimation_logic.h):

| LED | Condition | Meaning |
|---|---|---|
| **RED** | `T_wood <= T_dew + 2.0 °C` OR `|ΔT| > 5.0 °C` OR sensor fault | Condensation/shock risk or fail-safe error |
| **YELLOW** | `2.0 °C < |ΔT| <= 5.0 °C` OR room RH outside `35-65%` | Still acclimating or humidity advisory |
| **GREEN** | `|ΔT| <= 2.0 °C`, `T_wood > T_dew + 2.0 °C`, RH `35-65%` | Safe to open |

**Key hardware lessons from prototyping** (details in [`docs/HARDWARE_AND_WIRING.md`](docs/HARDWARE_AND_WIRING.md)):
- `3.3 V` LDO short during early breadboarding; **burned-out RGB LED** -> pivot to `3x WS2812B` in v2.
- `ESP32-C3 SuperMini` required `WiFi.setTxPower(WIFI_POWER_8_5dBm)` for stable lab telemetry (not needed offline in v2).
- Continuous Wi-Fi caused power-bank auto-shutoff and `+2-3 °C` self-heating -> solved by **deep sleep** in v2.
- `DHT11` (`±2 °C / ±5% RH`) limits dew-point accuracy -> upgrade to **`SHT30`/`SHT40`** in v2.
- **Nitro-safe mounting:** never tape/glue directly onto nitrocellulose lacquer; use a felt/silicone clip.

> **Architecture details:** [`docs/V2_OFFLINE_ARCHITECTURE.md`](docs/V2_OFFLINE_ARCHITECTURE.md)

---

## 8. Reproducibility & Repo Layout

```bash
pip install -r analysis/requirements.txt
python analysis/analyze_and_plot.py   # recompute metrics & regenerate all 5 charts
python tests/verify_repo.py           # privacy, schema, metrics, assets & doc checks
```

<details>
<summary><b>Folder Structure (click to expand)</b></summary>

```text
Guitar-Acclimation-Monitor/
├── README.md                          # Lab report overview & navigation
├── Thermistor vs DHT11 test/          # Stage 1 calibration experiment (RPi 5 + ADS7830)
├── assets/                            # Breadboard diagrams + GuitarAcclimator.fzz
├── data/                              # Stage 2 clean ukulele CSVs + schema
├── analysis/                          # analyze_and_plot.py, metrics_summary.json
├── charts/                            # 5 publication-grade 260-DPI PNG figures
├── firmware/
│   ├── esp32_wifi_logger/             # Sanitized Wi-Fi lab logger (placeholders)
│   ├── esp32_logger/                  # Sanitized offline LittleFS logger
│   └── v2_indicator_reference/        # Offline v2 reference logic (acclimation_logic.h)
├── dashboard/                         # Optional lab testbench server & UI
├── docs/                              # APPARATUS, HARDWARE, V2, COMMUNITY, DEVPOST
└── tests/                             # verify_repo.py automated checks
```
</details>

---

## 9. Remaining Items (Checklist)

Full Devpost copy is ready in [`docs/DEVPOST_SUBMISSION.md`](docs/DEVPOST_SUBMISSION.md).

- [ ] **Friday's full-size acoustic guitar dataset** to complete the Stage 3 `Ukulele vs. Guitar` table.
- [ ] **KiCad PCB design** for the standalone v2 offline indicator (`3x WS2812B` + deep sleep + `SHT30/40`), since the breadboard RGB LED burned out on the pilot prototype.
- [ ] **Real prototype photos & short demo video** (up to 3 min) for the Devpost gallery.
- [ ] **Devpost form fields** (author handle, track/category, cover image, live URL).
