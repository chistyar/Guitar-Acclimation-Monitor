# Guitar Acclimation Monitor

**An offline, standalone ~$3–5 DIY guitar-case indicator that replaces cold-weather waiting guesswork with real-time wood temperature, thermal gradient, and dew-point safety.**

> **Target Product vs. Lab Testbench:** The target Guitar Acclimation Monitor is a **completely offline, standalone indicator** inside your instrument case (Red / Yellow / Green LEDs - no Wi-Fi, no phone app, no cloud). During the **Ukulele Pilot Test**, my breadboard common-cathode RGB LED burned out, so I temporarily built a **Wi-Fi + Python `localhost` dashboard** (`firmware/esp32_wifi_logger/` + `dashboard/`) strictly as a **lab testbench** to observe live telemetry and log 1 Hz CSV data.

---

## Why This Exists

When a cold acoustic instrument comes inside from winter air (`~2.9 °C`) into a warm room (`~20.6 °C / 43.7% RH`, dew point `7.82 °C`), opening the case too early exposes freezing wood and lacquer to warm indoor air - driving rapid surface warming and immediate local condensation. On `r/AcousticGuitar`, players debate clock rules ("wait 30 minutes" vs "open it now"), because there is no visible signal showing what the wood inside a padded case is actually doing.

**Guitar Acclimation Monitor** measures the wood directly (non-adhesive 10k NTC thermistor on `GPIO4`) alongside room air/humidity (`GPIO6`) and answers one question with a glance: **Red (Do Not Open)**, **Yellow (Acclimating / Humidity Caution)**, or **Green (Safe to Open)**.

---

## Ukulele Pilot Test Results (`ukulele_02_closed_cycle` + `ukulele_03_open_shock`, ~3.4 h)

> **Important Scope Label:** All thermal curves and metrics below come from the **Ukulele Pilot Tests** on a [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) (laminate African Sapele top/back/sides, Okoume neck, Walnut fretboard/bridge, inside its included padded gig bag), split into 3 clean CSV datasets: `data/ukulele_01_partial.csv` (`777` rows, `~26 min`), `data/ukulele_02_closed_cycle.csv` (`7,965` rows, `~2.2 h`), and `data/ukulele_03_open_shock.csv` (`4,134` rows, `~1.2 h`). A comparison test on a **full-size acoustic guitar** is planned next (see [Ukulele vs. Guitar](#ukulele-vs-guitar-next-test-placeholder)).

### Key Verified Findings (`analysis/metrics_summary.json`)

| Phase (ukulele pilot) | Duration | Key Measurements | What It Proves |
|---|---|---|---|
| **1. Closed-Case Cooling** | `~59 min` | Outside air median `2.9 °C`; body cooled `22.80 °C -> 6.08 °C` (below `7.82 °C` room dew point); free 3-param fit `τ = 20.00 min` (`T_inf = 5.60 °C`, `RMSE = 0.154 °C`, `3,520` samples) | Even a padded case cools the wood below indoor dew point in under an hour |
| **2. Closed-Case Warming** | `~57 min` *(fit `54 min`, `3,237` samples)* | `τ = 23.82 min` (`T_inf = 19.73 °C`, `RMSE = 0.058 °C`); peak 1-min rate `+0.57 °C/min` (`~6 min` indoors); reached `18.51 °C` in `57.42 min` (`≈ 57.4 min`); after `~9 min` indoors body was `8.90 °C` vs `19.17 °C` exterior air (`-10.28 °C` lag) | Closed case buffers warming gently; exterior room air lags far ahead of the wood inside |
| **3. Inside-Case Control** *(DHT11 inside closed cold case)* | `~54 min` | Absolute humidity held steady at `3.59–3.73 g/m³` (during a `14 min` steady window); RH shifted `34.7% -> 67.0%`; min dew-point margin `+7.68 °C` (**zero condensation**); wood lagged inside air by up to `+6.34 °C` (`15.14 °C` vs `8.8 °C` after `~9 min`) | Keeping a cold case **closed** traps dry cold air and **prevents condensation** |
| **4. Open-Immediately Shock** | `~12 min` *(`709` fit samples)* | `τ = 3.49 min` (**`6.8×` faster** than closed); peak body heating **`+4.95 °C/min`** (`~1.8 min` after opening, **`8.7×` harsher** than `+0.57 °C/min`); peak air heating **`+7.00 °C/min`** (`~1.8 min` after opening); local RH spiked **`67.5% -> 83.3%`** in `~90 s`; reached `18.5 °C` in **`6.12 min`** (**`9.4×` faster**) | Opening early exposes cold wood to an `8.7×` thermal shock and immediate local moisture surge |

*(Early `ukulele_01_partial` in `data/ukulele_01_partial.csv` also captures an initial `~26 min` outdoor cooling/warming cycle down to `0.6 °C` air / `12.80 °C` NTC across `777` rows; see `data/README.md` for all all 3 ukulele tests details.)*

### 1. Full ~3.4-Hour Pilot Timeline (ukulele pilot)
![Ukulele Pilot Test - Full Thermal Timeline](charts/01_pilot_full_timeline.png)

### 2. Closed-Case Warming vs. Open-Immediately Thermal Shock
![Ukulele Pilot Test - Closed-Case Warming vs Open-Immediately Shock](charts/02_closed_warming_vs_open_shock.png)

### 3. 1-Minute Heating Rates (`dT/dt`) & Time Constants (`τ`)
![Ukulele Pilot Test - Heating Rates & Thermal Time Constants](charts/03_heating_rates_and_tau.png)

### 4. Dew Point Margin & Inside-Case Humidity Control
![Ukulele Pilot Test - Dew Point Margin & Humidity Dynamics](charts/04_dew_point_and_humidity_control.png)

---

## Ukulele vs. Guitar (Next Test Placeholder)

All pilot metrics above are from the **ukulele pilot test**. Because a full-size acoustic guitar has substantially larger internal air volume, greater wood mass, and typically a rigid hardshell or thicker gig bag, its cooling/warming time constants are expected to differ significantly. This table reserves slots for the **full-size acoustic guitar test**:

| Metric | Ukulele Pilot (ukulele pilot) | Full-Size Acoustic Guitar Test | Expected Difference / Notes |
|---|---|---|---|
| Instrument & Case | [Flight NUS350 DC Soprano Ukulele](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) (laminate Sapele, padded gig bag) | *TBD - Full-size acoustic guitar* | Higher wood thermal mass & larger enclosed air volume |
| Closed-Case Cooling `τ_cool` | `19.99 min` *(free 3-param fit)* | *TBD (Friday dataset)* | Larger body/case expected to yield slower `τ_cool` |
| Closed-Case Warming `τ_closed` | `23.83 min` (`RMSE = 0.058 °C`) | *TBD (Friday dataset)* | Longer safe equilibration window expected |
| Open-Immediately `τ_open` | `3.48 min` (`6.8×` faster) | *TBD (Friday dataset)* | Direct room convection vs. soundboard/back thermal mass |
| Peak Body Heating Rate (`Closed` vs `Open`) | `+0.57 °C/min` vs `+4.95 °C/min` (`8.7×`) | *TBD (Friday dataset)* | Quantifies shock severity on full-size top & bracing |
| Time to Safe `18.5 °C` (`Closed` vs `Open`) | `57.42 min` vs `6.12 min` | *TBD (Friday dataset)* | Validates why fixed "15-min" rules fail across instruments |

---

## Core Baseline: `Termistor vs DHT11 test/` Purpose & Findings

Before building the ESP32-C3 logger, I preserved the standalone **`Termistor vs DHT11 test/`** experiment (Raspberry Pi 5 + `ADS7830` 8-bit I2C ADC at `0x4B` + Linux IIO `DHT11` on `GPIO17`) as part of the project core. Its purpose was to prove whether an inexpensive 10k NTC contact thermistor could respond faster and more smoothly than a digital DHT11 without step lag or dropped packets.

| Baseline Test (20 min, 600 samples @ 2 s) | NTC Avg | DHT11 Avg | Mean Offset (NTC − DHT11) | Avg RH | DHT11 Read Success |
|---|---:|---:|---:|---:|---:|
| **Room** (`termistor_vs_dht11.csv`) | `23.54 °C` | `22.75 °C` | `+0.79 °C` | `43.47%` | `595 / 600` (`99.2%`, 5 `ERR`) |
| **Windowsill** (`termistor_vs_dht11_windowsill.csv`) | `19.80 °C` | `18.99 °C` | `+0.81 °C` | `50.06%` | `591 / 600` (`98.5%`, 9 `ERR`) |

- **Why it matters:** The DHT11 exhibits visible `0.1 °C` step quantization, slower thermal response, a consistent `~0.8 °C` offset, and `0.8–1.5%` dropped reads - making it unsuitable as the wood contact sensor and motivating an upgrade from DHT11 to **SHT30/SHT40** for room ambient sensing in v2.

![RPi 5 + ADS7830 Calibration Baseline - NTC Thermistor vs DHT11](charts/05_thermistor_vs_dht11_calibration.png)

---

## Hardware Architecture, ~$3–5 BOM & Engineering Caveats

- **Bare-Electronics BOM (~$3–5):** ESP32-C3 SuperMini, 10k NTC thermistor (`B = 3950`), `10 kΩ` resistor divider (`GPIO4`), external temp/RH sensor (`GPIO6` - DHT11 in v1 pilot, SHT30/SHT40 in v2), and 3× addressable WS2812B LEDs in v2. *(Battery, enclosure, and PCB are separate.)*
- **Apparatus & Test Setup:** Complete list of instruments, sensors, measured resistor values, and rigs in [`docs/APPARATUS.md`](docs/APPARATUS.md).
- **Breadboard Photos, Fritzing Source & Exact Pinouts:** Documented in [`docs/HARDWARE_AND_WIRING.md`](docs/HARDWARE_AND_WIRING.md) with both diagrams (`assets/breadboard_rpi_ads7830_dht11.jpg`, `assets/breadboard_esp32c3_prototype.jpg`) and the editable Fritzing project [`assets/GuitarAcclimator.fzz`](assets/GuitarAcclimator.fzz).
- **Nitrocellulose-Safe Mount:** Never tape or glue a thermistor onto nitro lacquer; use a non-adhesive felt or silicone clip.
- **Honest Engineering Caveats** (full details in [`docs/HARDWARE_AND_WIRING.md`](docs/HARDWARE_AND_WIRING.md)):
  1. Early **3.3V LDO short** during breadboard assembly.
  2. **Burned-out common-cathode RGB LED** -> forced the temporary Wi-Fi + `localhost` lab testbench pivot, and motivated **3× WS2812B** LEDs in v2.
  3. **ESP32-C3 SuperMini Wi-Fi fix:** Required `WiFi.setTxPower(WIFI_POWER_8_5dBm)` in the lab logger to stop RF brownouts/drops.
  4. **Power-bank auto-shutoff & `+2..3 °C` continuous self-heating:** Continuous polling warmed the PCB and tripped USB power-bank shutoffs; solved in v2 via **ESP32-C3 deep sleep**.
  5. **DHT11 `±2 °C / ±5% RH` & quantization limits:** Motivating **SHT30/SHT40** in v2.
  6. **Ukulele vs. guitar mass difference:** Pilot time constants apply to the ukulele; the upcoming full-size guitar test will measure a larger body.

---

## Standalone v2 Offline Architecture (Reference Logic Only)

The target v2 indicator runs **completely offline** on an ESP32-C3 SuperMini using deep sleep wake cycles (`GPIO4` 10k NTC + `GPIO6` external temp/RH + 3× WS2812B LEDs). See [`docs/V2_OFFLINE_ARCHITECTURE.md`](docs/V2_OFFLINE_ARCHITECTURE.md) and [`firmware/v2_indicator_reference/acclimation_logic.h`](firmware/v2_indicator_reference/acclimation_logic.h) *(concise reference math & decision header only - not full standalone firmware)*:

- **Fail-Safe Guard First:** Non-finite/`NaN` sensor inputs or invalid `RH` immediately return `LED_RED` (`REASON_SENSOR_ERROR`) so broken wires never report `GREEN`.
- **RED (Do Not Open):** `T_wood <= T_dew + 2.0 °C` (Magnus-Tetens dew point) OR `|T_room - T_wood| > 5.0 °C`.
- **YELLOW (Wait / Humidity Caution):** `2.0 °C < |T_room - T_wood| <= 5.0 °C` OR room RH outside `35–65%` (`40–55%` ideal).
- **GREEN (Safe to Open):** `|T_room - T_wood| <= 2.0 °C`, `T_wood > T_dew + 2.0 °C`, and room RH within `35–65%`.

---

## Community Research (`r/AcousticGuitar`, Post `1ymfx9d`)

I analyzed Reddit thread **`1ymfx9d`** on `r/AcousticGuitar` (**7.8K views, 37 comments**) and tested common claims against `ukulele_02_closed_cycle` / `ukulele_03_open_shock` data in [`docs/COMMUNITY_RESEARCH.md`](docs/COMMUNITY_RESEARCH.md):
- **Addressing skepticism (`speakingseriously`, `TheTurtleCub`):** Even if modern poly finishes resist checking, opening early inflicts an **`8.7×` steeper heating rate** (`+4.95 °C/min` body, `+7.00 °C/min` air) and spikes local RH **`67.5% -> 83.3%`** on exposed bare interior bracing, fretboard, and hardware.
- **Addressing player misconceptions (`BarbersBasement`, `Gavtoon`, `rogue_jackalope`):** Exterior room air (`19.17 °C` after `~9 min` indoors) lies about closed-case wood temperature (`8.90 °C`, `-10.28 °C` lag), and keeping a cold case closed keeps inside absolute humidity steady (`3.59–3.73 g/m³`) with **zero condensation**.

---

## Repository Structure

```text
Guitar-Acclimation-Monitor/
├── README.md                                  # Project showcase, pilot findings & charts
├── Termistor vs DHT11 test/                   # Preserved RPi 5 + ADS7830 calibration experiment
├── assets/                                    # Breadboard wiring diagrams
├── data/                                      # Pilot CSV datasets (3 clean ukulele CSVs) & schema
├── firmware/
│   ├── esp32_wifi_logger/                     # Sanitized Wi-Fi lab testbench sketch (placeholders)
│   ├── esp32_logger/                          # Sanitized offline LittleFS logger sketch
│   └── v2_indicator_reference/                # Standalone v2 decision logic header (reference only)
├── dashboard/                                 # Lab testbench HTTP server & canvas dashboard
├── analysis/                                  # Reproducible Python metrics & plotting scripts
├── charts/                                    # 5 generated 260-DPI verification charts
├── docs/                                      # Hardware, v2 architecture, community & Devpost docs
└── tests/                                     # Automated privacy, metrics & repo checks
```

---

## Reproducing Analysis & Lab Testbench

1. **Recompute metrics and regenerate all 5 charts from the CSVs:**
   ```bash
   pip install -r analysis/requirements.txt
   python analysis/analyze_and_plot.py
   ```
2. **Run automated privacy & integrity verification:**
   ```bash
   python tests/verify_repo.py
   ```
3. **Run the optional lab testbench dashboard (if logging raw 1 Hz bench data):**
   - Set `YOUR_WIFI_SSID`, `YOUR_WIFI_PASSWORD`, and `YOUR_PC_LOCAL_IP` in `firmware/esp32_wifi_logger/esp32_wifi_logger.ino`.
   - Start `python dashboard/server.py` and open `http://localhost:8080`.

---

## Devpost Showcase & Remaining Items Checklist

Full Devpost submission copy is ready in [`docs/DEVPOST_SUBMISSION.md`](docs/DEVPOST_SUBMISSION.md). **Remaining items still needed from the user before final Devpost submission:**

- [ ] **Friday's full-size acoustic guitar dataset** (`τ_closed`, `τ_open`, peak `dT/dt`, time to `18.5 °C`) to fill the `Ukulele vs. Guitar` table.
- [ ] **Real physical build photos & short demo video** of the breadboard / case-mounted prototype for the Devpost gallery.
- [ ] **Final enclosure, battery cell, and PCB details** for the standalone v2 build.
- [ ] **Devpost form fields** (author handle, hackathon track/category, cover image, live Devpost URL).