# Devpost Showcase Summary & Remaining User Checklist

Ready-to-paste project story for **GenHacks on Devpost**, plus a concrete checklist of final items needed from the project owner before submission.

---

## 1. Devpost Project Copy

### Project Title
**Guitar Acclimation Monitor**

### Tagline
*An offline ~$3–5 DIY case indicator that replaces cold-weather guesswork with real-time wood temperature, thermal gradient, and dew-point math.*

### Inspiration
Bring an acoustic guitar inside from winter air (`~3 °C`) into a heated room (`~20.6 °C`) and open the case too early, and warm indoor moisture immediately meets freezing wood - triggering condensation, rapid swelling/shrinkage gradients, and finish checking on nitrocellulose lacquer. On [`r/AcousticGuitar`](https://www.reddit.com/r/AcousticGuitar/comments/1ymfx9d/comment/19u9ltd39ptpf/) (7.8K views, 37 comments), players fiercely debate whether to wait 15 minutes, 2 hours, or not at all, because nobody can actually *see* the temperature of the wood inside a closed padded case. I set out to build a **$3–5 standalone, completely offline case indicator** that tells you with a single glance - **Red / Yellow / Green** - when it is physically safe to uncase your instrument.

### What It Does
- **Verified on the pilot prototype (`ESP32-C3` + lab testbench):** Reads acoustic body temperature (`T_wood`) via a 10k NTC thermistor (`B = 3950`) on `GPIO4`, reads room/inside-case temperature (`T_room`) and relative humidity (`RH_room`) via `DHT11`, logs 1 Hz telemetry to `LittleFS` + temporary Wi-Fi dashboard, and computes the Magnus-Tetens dew point (`T_dew`).
- **Fail-safe decision logic (`firmware/v2_indicator_reference/acclimation_logic.h`):** Reference C/C++ header implementing Red / Yellow / Green states with a `+2.0 °C` dew-point margin and `|T_room - T_wood|` thermal-shock checks:
  - **RED:** Condensation risk (`T_wood <= T_dew + 2.0 °C`), severe thermal shock (`|ΔT| > 5.0 °C`), or fail-safe `SENSOR_ERROR`.
  - **YELLOW:** Moderate gradient (`2.0 °C < |ΔT| <= 5.0 °C`) or room humidity outside the safe `35-65% RH` band (`40-55%` ideal).
  - **GREEN:** Thermally equilibrated (`|ΔT| <= 2.0 °C`), safely above dew point, and safe room humidity.
- **Planned standalone v2 hardware (KiCad PCB, not yet assembled):** Because the breadboard RGB LED burned out during prototyping, the physical traffic-light LED is **not working on the current prototype**. Version 2 moves the same logic onto a custom **KiCad PCB** with `ESP32-C3` deep sleep, `SHT30/SHT40`, and `3× WS2812B` LEDs.

### How I Built It
1. **Sensor Calibration Baseline (`Thermistor vs DHT11 test/`):** Before touching an instrument, I ran two 20-minute comparison tests (600 samples @ 2 s) on a **Raspberry Pi 5 + ADS7830 I2C ADC + DHT11**, proving that the 10k NTC tracked smoothly without `0.1 °C` step quantization or dropped reads (`99.2%` room / `98.5%` windowsill DHT11 read success; `+0.79 °C` / `+0.81 °C` mean offset).
2. **ESP32-C3 Lab Testbench & Ukulele Pilot (`ukulele_02_closed_cycle` / `ukulele_03_open_shock_cycle`, `~3.4 h`):** Tested on a [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) (laminate African Sapele body, padded gig bag). When my breadboard common-cathode RGB LED burned out, I built a temporary **Wi-Fi + Python `localhost:8080` lab testbench** (`firmware/esp32_wifi_logger/` + `dashboard/`) to stream 1 Hz telemetry into CSVs (`13,823` total rows; `12,099` rows across the two full cycles). Note: pilot CSVs were recorded with `R_FIXED = 10,000 Ω` nominal; firmware now uses the measured `9,850 Ω` (`~0.3 °C` calibration difference).
3. **Empirical Verification (`analysis/analyze_and_plot.py`):** Using `pandas`, `numpy`, and `scipy.optimize.curve_fit`, I quantified closed-case cooling (`6.08 °C` min, below `7.82 °C` room dew point), closed-case warming (`τ = 23.82 min`, `RMSE = 0.058 °C`, `+0.57 °C/min` peak, `57.9 min` to `|ΔT| <= 2.0 °C`; subtracting the `~0.8 °C` Stage 1 offset leaves `|ΔT| = 2.14 °C` at `70.7 min`), inside-case sealed control (`3.59-3.73 g/m³` steady absolute humidity, `+7.68 °C` min dew margin), and open-immediately thermal shock (`τ = 3.49 min`, `6.8×` faster; `11.0 min` to `|ΔT| <= 2.0 °C` = **`5.3×` faster** in warmer `23.0 °C` room air; `+4.95 °C/min` body heating, `8.7×` harsher; `RH 67.5% -> 83.3%` spike in ~90s; **`+1.12 °C` min dew margin = condensation risk**, droplets not directly observed).
4. **Standalone v2 Reference Architecture:** Defined the deep-sleep offline v2 design (`docs/V2_OFFLINE_ARCHITECTURE.md`) and fail-safe C/C++ decision header (`firmware/v2_indicator_reference/acclimation_logic.h`).

### Challenges I Ran Into
- **3.3V LDO short** during early breadboard wiring.
- **Burned-out common-cathode RGB LED**, which forced my pivot to the Wi-Fi + `localhost` lab testbench and led to choosing **3× WS2812B** LEDs for v2.
- **ESP32-C3 SuperMini Wi-Fi brownouts**, fixed in the lab logger with `WiFi.setTxPower(WIFI_POWER_8_5dBm)`.
- **Power-bank auto-shutoff & `+2..3 °C` continuous self-heating**, solved in the v2 architecture via **ESP32-C3 deep sleep**.
- **DHT11 quantization, `±2 °C / ±5% RH` accuracy, and dropped reads**, motivating an upgrade to **SHT30/SHT40** in v2.
- **Finish safety:** Designing a strictly **non-adhesive** thermistor mount so nothing ever touches nitrocellulose lacquer.

### Accomplishments That I'm Proud Of
- **Empirical data over internet folklore:** Captured 12,099 1 Hz samples in this ukulele pilot showing a **`6.8×` time-constant collapse**, **`5.3×` faster equilibration to `|ΔT| <= 2.0 °C`** (in warmer `23.0 °C` air), and **`8.7×` steeper heating rate** when opening a cold case early, plus inside-case measurements staying **`>= +7.68 °C` above dew point** while closed.
- **$3–5 bare-electronics BOM** that any guitarist can build without cloud accounts or apps.
- **Fail-safe-by-design reference logic** that maps any sensor error or NaN reading to `RED`.

### What I Learned
- Exterior room air temperature lies: 9 minutes after coming inside, room air read `19.17 °C` while the ukulele inside the closed case was still `8.90 °C` (`-10.28 °C` lag).
- Sealed cold cases maintain steady absolute humidity (`3.59-3.73 g/m³`) and stay `>= +7.68 °C` above dew point; condensation risk happens *at the moment of premature opening* (`RH 67.5% -> 83.3%` in ~90 s, `+1.12 °C` min dew margin).

### What's Next
- Design the **KiCad PCB** for the standalone offline v2 indicator (ESP32-C3 deep sleep, `SHT30/SHT40`, `3× WS2812B` LEDs, and direct battery input) to replace the burned-out breadboard prototype.
- Run **Friday's full-size acoustic guitar test** to compare a full dreadnought/orchestra body's `τ_closed`, `τ_open`, and peak `dT/dt` against the ukulele pilot.
- Build a 3D-printed nitro-safe non-adhesive case clip once the PCB is finalized.

---

## 2. Remaining Items Needed From User

Before finalizing the **GenHacks Devpost** submission (and updating the repo after Friday's test), the following items are still needed from you:

- [ ] **KiCad PCB Design (v2):** Schematic & PCB layout in KiCad for the standalone offline indicator (`ESP32-C3` deep sleep + `SHT30/SHT40` + `3× WS2812B` LEDs + direct battery connector), since the breadboard RGB LED burned out on the current prototype.
- [ ] **Friday's Full-Size Acoustic Guitar Dataset:** Run the same closed-cooling -> closed-warming -> open-shock test on a full-size acoustic guitar and populate the `Ukulele vs Guitar` comparison table in `README.md`.
- [ ] **Physical Build Photos & Demo Video:** Real photos of the breadboard / prototype mounted in a case (plus a short Devpost demo video up to 3 min showing the live readout and experimental results).
- [ ] **Final Enclosure & Battery Details:** Exact battery cell chosen for the standalone v2 deep-sleep unit (e.g., LiPo/LiFePO4 capacity) and enclosure/clip CAD or renders if applicable.
- [ ] **Devpost Submission Form Fields:** Author handle, hackathon track/category selection, cover thumbnail image, and final public Devpost project URL.