# Guitar Acclimation Monitor

**Lab report & open-source offline DIY case indicator (`~$3-5` bare electronics).**  
Replaces cold-weather waiting guesswork with direct wood temperature, thermal gradient (`ΔT`), and Magnus dew-point safety.

> **Status:** Target device is **100% offline** (no Wi-Fi, no app, no cloud). Because the breadboard RGB LED burned out during prototyping, I temporarily used Wi-Fi + `localhost` as a **lab testbench** to record the 1 Hz measurements below.

---

## Navigation

| Section / Document | What's Inside |
|---|---|
| **[`docs/APPARATUS.md`](docs/APPARATUS.md)** | Instruments, sensors, measured resistor values, and test conditions |
| **[`docs/HARDWARE_AND_WIRING.md`](docs/HARDWARE_AND_WIRING.md)** | Exact pinouts, `~$3-5` BOM, breadboard diagrams, and hardware caveats |
| **[`assets/GuitarAcclimator.fzz`](assets/GuitarAcclimator.fzz)** | Editable Fritzing project file (both breadboard layouts) |
| **[`Termistor vs DHT11 test/`](Termistor%20vs%20DHT11%20test/)** | Stage 1 calibration experiment (RPi 5 + `ADS7830` vs `DHT11`, CSV/XLSX) |
| **[`data/README.md`](data/README.md)** | Stage 2 cleaned datasets (`ukulele_01_partial`, `ukulele_02_closed_cycle`, `ukulele_03_open_shock`) |
| **[`docs/COMMUNITY_RESEARCH.md`](docs/COMMUNITY_RESEARCH.md)** | Reddit `r/AcousticGuitar` (`1ymfx9d`, 7.8K views, 37 comments) vs. data |
| **[`docs/V2_OFFLINE_ARCHITECTURE.md`](docs/V2_OFFLINE_ARCHITECTURE.md)** | Target offline deep-sleep v2 design + [`acclimation_logic.h`](firmware/v2_indicator_reference/acclimation_logic.h) |
| **[`docs/DEVPOST_SUBMISSION.md`](docs/DEVPOST_SUBMISSION.md)** | Ready-to-paste GenHacks Devpost write-up & checklist |

---

## 1. Objective & Hypothesis

Bringing a cold acoustic instrument into a warm room (`~20.6 °C / 43.7% RH`, dew point `7.82 °C`) risks **condensation** and **thermal shock**. On Reddit `r/AcousticGuitar` (`1ymfx9d`), players claim padded cases do not insulate, equalization takes ~20 min, or touching the outside of the case is enough.

**Goal:** Measure real wood vs. air behavior across two stages (sensor calibration, then controlled case experiments) and define a safe, offline Red / Yellow / Green indicator threshold.

---

## 2. Apparatus Summary

| Component | Stage 1 (Calibration) | Stage 2 (Pilot Testbench) | Target v2 (Offline) |
|---|---|---|---|
| **Host / MCU** | Raspberry Pi 5 + `ADS7830` (`0x4B`) | `ESP32-C3 SuperMini` (`12-bit` ADC) | `ESP32-C3 SuperMini` (`deep sleep`) |
| **Wood Sensor** | `10k NTC` (`B = 3950`, `9,850 Ω` div.) | `10k NTC` (`GPIO4`, `10 kΩ` div.) | `10k NTC` (non-adhesive felt/silicone mount) |
| **Air / RH Sensor** | `DHT11` (`GPIO17`, kernel IIO) | `DHT11` (`GPIO6`) | `SHT30` / `SHT40` (I2C) |
| **Indicator / Log** | CSV / XLSX | Onboard LED (`GPIO8`) + `LittleFS` + lab Wi-Fi | `3x WS2812B` LEDs (no Wi-Fi) |
| **Instrument** | Bench air (room & windowsill) | [Flight NUS350 DC Soprano Ukulele](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) | Full-size acoustic guitar (planned) |

> **Full details, diagrams & Fritzing source:** [`docs/APPARATUS.md`](docs/APPARATUS.md) · [`docs/HARDWARE_AND_WIRING.md`](docs/HARDWARE_AND_WIRING.md) · [`assets/GuitarAcclimator.fzz`](assets/GuitarAcclimator.fzz)

---

## 3. Stage 1: Sensor Calibration (`Termistor vs DHT11 test/`)

**Purpose:** Verify whether an inexpensive `10k NTC` thermistor responds smoother and more reliably than a digital `DHT11` before mounting sensors on an instrument.

| Test (`20 min`, `600` samples @ `2 s`) | NTC Avg | DHT11 Avg | Offset (NTC - DHT11) | Avg RH | DHT11 Valid |
|---|---:|---:|---:|---:|---:|
| **Room** | `23.54 °C` | `22.75 °C` | `+0.79 °C` | `43.47%` | `595 / 600` (`99.2%`) |
| **Windowsill** | `19.80 °C` | `18.99 °C` | `+0.81 °C` | `50.06%` | `591 / 600` (`98.5%`) |

**Result:** Consistent `~0.8 °C` offset across a `~3.8 °C` temperature shift confirms `B = 3950`. `DHT11` shows `0.1 °C` quantization steps and `0.8-1.5%` dropped reads, motivating `NTC` for wood contact and `SHT30/SHT40` for v2 ambient sensing.

![Fig. 1: Stage 1 Sensor Calibration](charts/05_thermistor_vs_dht11_calibration.png)  
*Fig. 1. Stage 1 baseline (`Termistor vs DHT11 test/`): smooth NTC response vs. stepped DHT11 output and read errors.*

---

## 4. Stage 2: Ukulele Pilot Experiment (`data/`)

**Instrument:** [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) (laminate African Sapele, arched back, included padded gig bag).  
**Datasets (`1 Hz`):** `ukulele_01_partial.csv` (`777` rows, `~26 min`), `ukulele_02_closed_cycle.csv` (`7,965` rows, `~2.2 h`), `ukulele_03_open_shock.csv` (`4,134` rows, `~1.2 h`).

> **Note:** `ukulele_01_partial` is an incomplete initial run (not held long enough in cold or warm: air `0.6 °C`, body `12.80 °C`). Full metrics below come from `ukulele_02_closed_cycle` and `ukulele_03_open_shock`.

### Summary of Experimental Phases

| Phase | Dataset | Duration | Key Measurements | Finding |
|---|---|---:|---|---|
| **1. Closed Cooling** | `ukulele_02_closed_cycle` | `~59 min` | Air `2.9 °C`; body `22.80 -> 6.08 °C` (`τ = 20.00 min`, `RMSE = 0.154 °C`) | Wood drops below room dew point (`7.82 °C`) in `< 1 h` |
| **2. Closed Warming** | `ukulele_02_closed_cycle` | `~57 min` | `τ = 23.82 min` (`RMSE = 0.058 °C`); peak `+0.57 °C/min`; `57.42 min` to `18.51 °C`; after `~9 min`, wood `8.90 °C` vs. air `19.17 °C` (`-10.28 °C` lag) | Padded case buffers gently; exterior air misleads |
| **3. Inside Control** | `ukulele_03_open_shock` | `~54 min` | `DHT11` sealed inside: abs. humidity `3.59-3.73 g/m³`, RH `34.7% -> 67.0%`, min dew margin `+7.68 °C`, max wood lag `+6.34 °C` | Closed cold case traps dry air (**zero condensation**) |
| **4. Open Shock** | `ukulele_03_open_shock` | `~12 min` | `τ = 3.49 min` (**`6.8×` faster**); peak body **`+4.95 °C/min`** (**`8.7×` harsher**); peak air **`+7.00 °C/min`**; RH **`67.5% -> 83.3%`** in `~90 s`; `6.12 min` to `18.5 °C` (**`9.4×` faster**) | Premature opening causes thermal shock & local moisture surge |

### Experimental Figures

![Fig. 2: Full Combined Thermal Timeline](charts/01_pilot_full_timeline.png)  
*Fig. 2. Combined `~3.4 h` timeline across all 4 phases (`ukulele_02_closed_cycle` + `ukulele_03_open_shock`).*

![Fig. 3: Closed-Case Warming vs Open-Immediately Shock](charts/02_closed_warming_vs_open_shock.png)  
*Fig. 3. Both warming runs started near `~6 °C`: closed case vs. opened immediately.*

![Fig. 4: Heating Rates and Time Constants](charts/03_heating_rates_and_tau.png)  
*Fig. 4. 1-minute rolling heating rate (`dT/dt`) and fitted exponential time constants (`τ`).*

![Fig. 5: Dew Point Margin and Humidity Control](charts/04_dew_point_and_humidity_control.png)  
*Fig. 5. Top: sealed cold case keeps wood above dew point (zero condensation). Bottom: opening triggers an immediate local RH spike.*

> **Dataset details & schema:** [`data/README.md`](data/README.md) · **Metrics JSON:** [`analysis/metrics_summary.json`](analysis/metrics_summary.json)

---

## 5. Stage 3: Full-Size Guitar Test (Planned)

All Stage 2 data above comes from a **laminate soprano ukulele**. A full-size acoustic guitar test is planned next (larger wood mass and air volume should yield slower `τ` values).

| Metric | Ukulele Pilot (`Flight NUS350 DC`) | Full-Size Acoustic Guitar (Planned) |
|---|---|---|
| **Closed Cooling `τ_cool`** | `20.00 min` | *TBD* |
| **Closed Warming `τ_closed`** | `23.82 min` | *TBD* |
| **Open Shock `τ_open`** | `3.49 min` (`6.8×` faster) | *TBD* |
| **Peak Body Rate (`Closed` vs. `Open`)** | `+0.57` vs. `+4.95 °C/min` (`8.7×`) | *TBD* |
| **Time to `18.5 °C` (`Closed` vs. `Open`)** | `57.42 min` vs. `6.12 min` | *TBD* |

---

## 6. Conclusions: Community Claims vs. Measured Data

| Reddit Claim (`r/AcousticGuitar`, `1ymfx9d`) | Measured Result (Ukulele Pilot) | Verdict |
|---|---|---|
| *"Cases provide no thermal protection"* (`BarbersBasement`) | Closed case cut peak heating rate **`8.7×`** and raised `τ` **`6.8×`** | **Refuted** |
| *"Temp equalizes in a few / 20 minutes"* (`Gavtoon`, `TheTurtleCub`) | Reached `18.5 °C` in **`57.42 min`** (closed), not 20 min | **Refuted** |
| *"Open when the case feels warm"* (`rogue_jackalope`) | After `~9 min` indoors, air was `19.17 °C` while wood was `8.90 °C` (`-10.28 °C` lag) | **Refuted** |
| *"Cold closed cases cause condensation / poly never checks"* (`speakingseriously`) | Inside closed case: steady `3.59-3.73 g/m³` (**zero condensation**). Opening spiked local RH **`67.5% -> 83.3%`** | **Nuanced** (condensation hits on early opening) |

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
├── Termistor vs DHT11 test/           # Stage 1 calibration experiment (RPi 5 + ADS7830)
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
- [ ] **Real prototype photos & short demo video** for the Devpost gallery.
- [ ] **Final v2 enclosure, battery cell, and PCB details** (plus optional Fritzing Schematic/PCB PNG exports).
- [ ] **Devpost form fields** (author handle, track/category, cover image, live URL).
