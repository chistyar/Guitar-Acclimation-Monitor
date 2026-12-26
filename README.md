# Guitar Acclimation Monitor

**Lab report & open-source DIY case device.**  
Replaces cold-weather waiting guesswork with direct wood temperature, thermal gradient, and anti-condensation safety.



---

## Navigation

| Section / Document | What's Inside |
|---|---|
| **[`APPARATUS.md`](docs/APPARATUS.md)** | Instruments, sensors, measured resistor values, and test conditions |
| **[`HARDWARE_AND_WIRING.md`](docs/HARDWARE_AND_WIRING.md)** | Exact pinouts, BOM, and breadboard diagrams |
| **[`GuitarAcclimator.fzz`](assets/GuitarAcclimator.fzz)** | Editable Fritzing project file (both breadboard layouts) |
| **[`Thermistor vs DHT11 test`](Thermistor%20vs%20DHT11%20test/)** | Stage 1 calibration experiment (RPi 5 + `Thermistor with ADS7830` vs `DHT11`, CSV/XLSX) |
| **[`README.md`](data/README.md)** | Stage 2 ukulele (`ukulele_01` to `ukulele_03`) & Stage 3 guitar (`guitar_01`, `guitar_02`) cleaned datasets |
| **[`COMMUNITY_RESEARCH.md`](docs/COMMUNITY_RESEARCH.md)** | Community discussion (7.8K views, 37 comments) vs. data |
| **[`Guitar case.kicad_pcb`](hardware/kicad/Guitar%20case.kicad_pcb)** | First-draft v2 KiCad PCB (`ATtiny1616-M` + `HDC2080` + `CR2032`, unrouted) |
| **[`V2_ARCHITECTURE.md`](docs/V2_ARCHITECTURE.md)** | Target v2 deep-sleep design + [`acclimation_logic.h`](firmware/v2_indicator_reference/acclimation_logic.h) |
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

| Component | Stage 1 (Calibration) | Stage 2 & 3 (Pilot Testbench) | Target v2 (Product design) |
|---|---|---|---|
| **Host / MCU** | Raspberry Pi 5 + `ADS7830` | `ESP32-C3 SuperMini` (`12-bit` ADC) | `ATtiny1616-M` (KiCad PCB draft; earlier concept: `ESP32-C3` deep sleep) |
| **Wood Sensor** | `10k NTC` (`B = 3950`, `9,850 Ω` div.) | `10k NTC` (`GPIO4`, `9,850 Ω` div.; pilot & guitar CSVs logged with `10,000 Ω`, `~0.3 °C` shift) | `10k NTC` (non-adhesive felt/silicone mount, `PA1`-gated divider) |
| **Air / RH Sensor** | `DHT11` | `DHT11` | `HDC2080` (`I2C`) in PCB draft (`SHT30` / `SHT40` alt.) |
| **Indicator / Log** | CSV / XLSX | Onboard LED (`GPIO8`) + `LittleFS` + lab Wi-Fi | `1210` RGB LED in PCB draft (or `3x WS2812B` in `ESP32-C3` concept; no Wi-Fi) |
| **Instrument** | Bench air (room & windowsill) | [Flight NUS350 DC Soprano Ukulele](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/)<br>[Parkwood W81E-WBAG-BKS](https://guitarhouse.by/parkwood-w81e-wbag-bks-elektroakusticheskaya-gitara-chernaya-s-chekhlom) (dreadnought) | --- |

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

> **Main comparison:** Opening early is **`6.8×` faster by `τ`** (`23.8 -> 3.5 min`), **`5.3×` faster to `|ΔT| <= 2.0 °C`** (`11.0 min` vs. `57.9 min`, accounting for warmer room air `23.0 °C` vs. `20.6 °C`), and **`8.7×` harsher** (`+0.6 -> +5.0 °C/min`). Inside the sealed cold case, absolute humidity held steady at **`3.59-3.73 g/m³`** (dew margin `>= +7.68 °C`), whereas opening dropped the margin to **`+1.12 °C`** (**condensation risk** inside the `+2.0 °C` alert zone, not confirmed liquid droplets) and spiked local RH **`67.5% -> 83.3%`** in `~90 s`. Exact phase fit metrics are in [`metrics_summary.json`](analysis/metrics_summary.json); `|ΔT| <= 2.0 °C` crossings and dew margins are computed from the pilot CSVs.  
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

## 5. Stage 3: Full-Size Acoustic Guitar (`guitar_01_closed_cycle.csv` & `guitar_02_open_shock_cycle.csv`)

**Instrument:** [**Parkwood W81E-WBAG-BKS**](https://guitarhouse.by/parkwood-w81e-wbag-bks-elektroakusticheskaya-gitara-chernaya-s-chekhlom) (41" dreadnought electro-acoustic, Spruce top, Mahogany back/sides, Rosewood fretboard, Black Satin finish, `CE302T` preamp; original padded gig bag, similar to the ukulele bag with slightly thinner main fabric).  
**Datasets (`1 Hz`, `R_FIXED = 10,000 Ω`):**
- `guitar_01_closed_cycle.csv` (`9,347` rows, `~156 min`: closed cooling `~65 min` down to `13.37 °C` -> closed room warming `~76 min` in `22.3 -> 22.9 °C / 37.3% RH`; `DHT11` valid `95.1%`).
- `guitar_02_open_shock_cycle.csv` (`6,126` rows, `~104 min`: closed cooling `~53 min` down to `14.23 °C` -> **opened immediately** for `~33 min` in `23.4 °C / 39.9% RH`; `DHT11` valid `95.4%`).

| Metric | Ukulele Pilot (`Flight NUS350 DC`) | Full-Size Guitar (`Parkwood W81E-WBAG-BKS`) |
|---|---|---|
| **Closed Cooling `τ_cool`** | `20.00 min` | **`30.33 min`** (run 1) / **`27.99 min`** (run 2) (`~1.4-1.5×` slower) |
| **Closed Warming `τ_closed`** | `23.82 min` | **`25.19 min`** free / **`31.41 min`** offset-adj. |
| **Open Shock `τ_open`** | `3.49 min` (`6.8×` faster) | **`6.87 min`** free (`3.7×` faster; **`2.0×` slower** than bare ukulele) |
| **Peak Body Rate (`Closed` vs. `Open`)** | `+0.57` vs. `+4.95 °C/min` (`8.7×`) | **`+0.49` vs. `+1.89 °C/min` (`3.9×`)** |
| **Time to `|ΔT| <= 2.0 °C` (`Closed` vs. `Open`)** | `57.9 min` vs. `11.0 min` (`5.3×`)* | **`53.7 min` vs. `22.7 min` (`2.4×` raw)** / **`37.1` vs. `12.7 min` (`2.9×` offset-adj.)** |

![Fig. 6: Full-Size Guitar Closed-Case Cycle vs Ukulele](charts/fig6_guitar_closed_vs_ukulele.png)  
*Fig. 6. Top: full `~156 min` closed-case cycle on the Parkwood W81E-WBAG-BKS. Bottom: normalized closed-case warming overlay against the Flight NUS350 DC ukulele.*

![Fig. 7: Full-Size Guitar Closed vs Open Shock and Comparison Bars](charts/fig7_guitar_closed_vs_open.png)  
*Fig. 7. Top: matched `ΔT₀ ≈ 8.5 °C` warming runs on the Parkwood W81E-WBAG-BKS (closed gig bag vs. opened immediately). Bottom: `τ` and peak heating rate comparison across both instruments.*

> **Key takeaways & caveats:** Once the gig bag is removed, the dreadnought body warms **`2.0×` slower** than the soprano ukulele (`τ_open = 6.87` vs. `3.49 min`), confirming its larger thermal mass, while inside the bag the Parkwood's thinner main fabric made closed warming much closer to the ukulele's (`~70 min` for `90%` recovery on both). Opening early was still **`3.7×` faster by `τ`** and **`3.9×` harsher** (`+0.49 -> +1.89 °C/min`) even on a mild `8.5 °C` step. Minimum dew margins stayed **`+6.16 °C` (closed) / `+6.95 °C` (open)**, so both balcony tests measure thermal inertia (`τ`), not condensation risk. Indoor baseline offset (`NTC - DHT11`) repeated tightly at **`-0.58 °C`** and **`-0.56 °C`**. Exact metrics: [`guitar_metrics.json`](analysis/guitar_metrics.json).

---

## 6. Conclusions: Community Claims vs. Measured Data

| Community Claim | Measured Result (Ukulele Pilot) | Verdict |
|---|---|---|
| *"Cases provide no thermal protection"* (`BarbersBasement`) | Closed case cut peak heating rate **`8.7×`** and raised `τ` **`6.8×`** | **Not supported in this pilot** |
| *"Temp equalizes in a few / 20 minutes"* (`Gavtoon`, `TheTurtleCub`) | Reached `|ΔT| <= 2.0 °C` in **`57.9 min`** (closed), not 20 min | **Not supported in this pilot** |
| *"Open when the case feels warm"* (`rogue_jackalope`) | After `~9 min` indoors, air was `19.17 °C` while wood was `8.90 °C` (`-10.28 °C` lag) | **Not supported in this pilot** |
| *"Cold closed cases cause condensation / poly never checks"* (`speakingseriously`) | Inside closed case: steady `3.59-3.73 g/m³` (`+7.68 °C` margin). Opening dropped margin to **`+1.12 °C`** (condensation risk) and spiked RH **`67.5% -> 83.3%`** | **Nuanced** (risk spikes on early opening) |

> **Stage 3 guitar corroboration:** Full-size dreadnought tests (`guitar_01_closed_cycle.csv`, `guitar_02_open_shock_cycle.csv`) confirmed the same directional physics even on a milder `~8.5 °C` step (`3.7×` faster `τ`, `3.9×` harsher peak heating rate, and `2.0×` slower bare-body warming once uncased).  
> **Full community analysis:** [`COMMUNITY_RESEARCH.md`](docs/COMMUNITY_RESEARCH.md)

---

## 7. Target v2 Device & Engineering Caveats

Target v2 device uses **reference decision logic only** in [`acclimation_logic.h`](firmware/v2_indicator_reference/acclimation_logic.h):

| LED | Condition | Meaning |
|---|---|---|
| **RED** | `T_wood <= T_dew + 2.0 °C` OR `|ΔT| > 5.0 °C` OR sensor fault | Condensation/shock risk or fail-safe error |
| **YELLOW** | `2.0 °C < |ΔT| <= 5.0 °C` OR room RH outside `35-65%` | Still acclimating or humidity advisory |
| **GREEN** | `|ΔT| <= 2.0 °C`, `T_wood > T_dew + 2.0 °C`, RH `35-65%` | Safe to open |

**Key hardware lessons from prototyping** (details in [`HARDWARE_AND_WIRING.md`](docs/HARDWARE_AND_WIRING.md)):
- `3.3 V` LDO short during early breadboarding; **burned-out RGB LED** -> pivot to `3x WS2812B` in v2.
- `ESP32-C3 SuperMini` required `WiFi.setTxPower(WIFI_POWER_8_5dBm)` for stable lab telemetry (not needed in v2).
- Continuous Wi-Fi caused power-bank auto-shutoff and `+2-3 °C` self-heating -> solved by **deep sleep** in v2.
- `DHT11` (`±2 °C / ±5% RH`) limits dew-point accuracy -> upgrade to **`SHT30`/`SHT40`** in v2.
- **Nitro-safe mounting:** never tape/glue directly onto nitrocellulose lacquer; use a felt/silicone clip.

> **Architecture details:** [`V2_ARCHITECTURE.md`](docs/V2_ARCHITECTURE.md)

### First-Draft v2 KiCad PCB & Current Limitations

![First-draft v2 KiCad PCB Top Preview](assets/pcb_v2_top_preview.png)
*Unrouted draft (`57.5 × 30.0 mm`, [`Guitar case.kicad_pcb`](hardware/kicad/Guitar%20case.kicad_pcb), [`Guitar case.kicad_sch`](hardware/kicad/Guitar%20case.kicad_sch), [`Guitar case.csv`](hardware/kicad/Guitar%20case.csv)): `ATtiny1616-M` (`VQFN-20`), `HDC2080` (`I2C` temp/RH), `CR2032` holder, `JST-SH` 2-pin NTC connector (`PA1`-gated divider to save battery), `1210` common-cathode RGB LED (`D1`), and `TP1-3` (`UPDI`).*

**Honest limitations (v2 PCB draft):**
- **First-ever KiCad / PCB design (not production-ready):** unrouted (`0` tracks, `35` unrouted connections across `14` nets), `3` silkscreen overlap warnings (`R3`/`R4`), `11` ERC errors to clear (`9` unused MCU pins + `2` `PWR_FLAG`), no `GND` copper pour or thermal vias under `U2`, and no silkscreen labels on `TP1-3`/`TH1`/`D1`.
- **No enclosure or case yet:** there is currently **no housing/enclosure** designed for either a DIY build or a finished product, and the board has no mounting holes yet.
- **Assembly & electrical caveats:** `0402` passives, `VQFN-20` (`0.4 mm` pitch), and `HDC2080` (`S-PWSON-N6`) require reflow/hot air rather than basic hand-soldering. Verify green/blue LED forward voltage (`Vf`) against `CR2032` voltage sag under load (`~2.4-2.6 V`).
- **Doc/code sync:** [`acclimation_logic.h`](firmware/v2_indicator_reference/acclimation_logic.h) still carries comments for the earlier `ESP32-C3` concept, though its C math is portable to `ATtiny1616` + `HDC2080`.

---

## 8. Reproducibility & Repo Layout

```bash
pip install -r analysis/requirements.txt
python analysis/analyze_and_plot.py   # recompute Stage 1-2 metrics & regenerate charts 01-05 (Stage 3 guitar_metrics.json and fig6-fig7 are pre-generated)
python tests/verify_repo.py           # privacy, schema, metrics, assets & doc checks
```

<details>
<summary><b>Folder Structure (click to expand)</b></summary>

```text
Guitar-Acclimation-Monitor/
├── README.md                          # Lab report overview & navigation
├── Thermistor vs DHT11 test/          # Stage 1 calibration experiment (RPi 5 + ADS7830)
├── assets/                            # Breadboard diagrams, GuitarAcclimator.fzz, PCB preview
├── hardware/kicad/                    # First-draft v2 KiCad project (.kicad_pro/.sch/.pcb, BOM CSV)
├── data/                              # Clean ukulele & guitar CSVs + schema
├── analysis/                          # analyze_and_plot.py, metrics_summary.json, guitar_metrics.json
├── charts/                            # 7 publication-grade 260-DPI PNG figures
├── firmware/
│   ├── esp32_wifi_logger/             # Sanitized Wi-Fi lab logger (placeholders)
│   ├── esp32_logger/                  # Sanitized local LittleFS logger
│   └── v2_indicator_reference/        # v2 reference logic (acclimation_logic.h)
├── dashboard/                         # Optional lab testbench server & UI
├── docs/                              # APPARATUS, HARDWARE, V2, COMMUNITY, DEVPOST
└── tests/                             # verify_repo.py automated checks
```
</details>

---

## 9. Remaining Items (Checklist)

Full Devpost copy is ready in [`DEVPOST_SUBMISSION.md`](docs/DEVPOST_SUBMISSION.md).

- [x] **Full-size guitar dataset (closed + open shock)** (`guitar_01_closed_cycle.csv`, `guitar_02_open_shock_cycle.csv`).
- [ ] **Finish KiCad PCB routing & cleanup:** route the `35` unrouted connections across `14` nets, add `GND` pour + thermal vias, fix `R3`/`R4` silkscreen & `11` ERC flags, add `TP1-3` labels and mounting holes (first-ever KiCad design, currently an unrouted draft).
- [ ] **Real prototype photos & short demo video** (up to 3 min) for the Devpost gallery.
- [ ] **Design an enclosure / housing:** currently no case exists for either a DIY build or a finished product.
- [ ] **Devpost form fields** (author handle, track/category, cover image, live URL).

---

## 10. AI Tools Disclosure

For transparency in this solo project, I used AI assistants during development:
- **Antigravity / Gemini models:** coding, writing and editing repository/submission texts, video editing and production, and data analysis.
- **Claude models:** repository and submission review, and finding/brainstorming the project idea.
