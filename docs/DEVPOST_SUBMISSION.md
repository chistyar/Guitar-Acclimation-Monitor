# Devpost Showcase Summary & Remaining User Checklist

Ready-to-paste project story for **GenHacks on Devpost**, plus a concrete checklist of final items needed from the project owner before submission.

---

## 1. Devpost Project Copy

### Project Title
**Guitar Acclimation Monitor**

### Tagline
*A DIY case device that replaces cold-weather guesswork with real-time wood temperature, thermal gradient, and dew-point math.*

### Inspiration
Bring an acoustic guitar inside from winter air (`~3 °C`) into a heated room (`~20.6 °C`) and open the case too early, and warm indoor moisture immediately meets freezing wood - triggering condensation, rapid swelling/shrinkage gradients, and finish checking on nitrocellulose lacquer. On [`r/AcousticGuitar`](https://www.reddit.com/r/AcousticGuitar/comments/1ymfx9d/comment/19u9ltd39ptpf/) (7.8K views, 37 comments), players fiercely debate whether to wait 15 minutes, 2 hours, or not at all, because nobody can actually *see* the temperature of the wood inside a closed padded case. I set out to build a **DIY case device** that tells you with a single glance - **Red / Yellow / Green** - when it is physically safe to uncase your instrument.

### What It Does
- **Verified on the pilot prototype (`ESP32-C3` + lab testbench):** Reads acoustic body temperature (`T_wood`) via a 10k NTC thermistor (`B = 3950`) on `GPIO4`, reads room/inside-case temperature (`T_room`) and relative humidity (`RH_room`) via `DHT11`, logs 1 Hz telemetry to `LittleFS` + temporary Wi-Fi dashboard, and computes the Magnus-Tetens dew point (`T_dew`).
- **Fail-safe decision logic (`firmware/v2_indicator_reference/acclimation_logic.h`):** Reference C/C++ header implementing Red / Yellow / Green states with a `+2.0 °C` dew-point margin and `|T_room - T_wood|` thermal-shock checks:
  - **RED:** Condensation risk (`T_wood <= T_dew + 2.0 °C`), severe thermal shock (`|ΔT| > 5.0 °C`), or fail-safe `SENSOR_ERROR`.
  - **YELLOW:** Moderate gradient (`2.0 °C < |ΔT| <= 5.0 °C`) or room humidity outside the safe `35-65% RH` band (`40-55%` ideal).
  - **GREEN:** Thermally equilibrated (`|ΔT| <= 2.0 °C`), safely above dew point, and safe room humidity.
- **Planned v2 device (KiCad PCB draft, not yet assembled):** Because the breadboard RGB LED burned out during prototyping, the physical traffic-light LED is **not working on the current prototype**. For v2, the initial breadboard concept uses `ESP32-C3` deep sleep, `SHT30/SHT40`, and `3× WS2812B` LEDs, while my first-draft unrouted KiCad PCB (`57.5 × 30.0 mm`, `hardware/kicad/`) targets `CR2032` standby life with an `ATtiny1616-M`, `HDC2080`, `PA1`-gated NTC divider, and `1210` RGB LED (no enclosure designed yet).

### How I Built It
1. **Sensor Calibration Baseline (`Thermistor vs DHT11 test/`):** Before touching an instrument, I ran two 20-minute comparison tests (600 samples @ 2 s) on a **Raspberry Pi 5 + ADS7830 I2C ADC + DHT11**, proving that the 10k NTC tracked smoothly without `0.1 °C` step quantization or dropped reads (`99.2%` room / `98.5%` windowsill DHT11 read success; `+0.79 °C` / `+0.81 °C` mean offset).
2. **ESP32-C3 Lab Testbench & Ukulele Pilot (`ukulele_02_closed_cycle` / `ukulele_03_open_shock_cycle`, `~3.4 h`):** Tested on a [**Flight NUS350 DC Soprano Ukulele**](https://flightmusic.com/product/flight-nus350-dc-soprano-ukulele/) (laminate African Sapele body, padded gig bag). When my breadboard common-cathode RGB LED burned out, I built a temporary **Wi-Fi + Python `localhost:8080` lab testbench** (`firmware/esp32_wifi_logger/` + `dashboard/`) to stream 1 Hz telemetry into CSVs (`12,876` ukulele rows across 3 CSVs; `12,099` rows across the two full cycles). Note: pilot and guitar CSVs were recorded with `R_FIXED = 10,000 Ω` nominal; sanitized firmware now uses the measured `9,850 Ω` (`~0.3 °C` calibration shift).
3. **Stage 2 Empirical Verification (`analysis/analyze_and_plot.py`):** Using `pandas`, `numpy`, and `scipy.optimize.curve_fit`, I quantified closed-case cooling (`6.08 °C` min, below `7.82 °C` room dew point), closed-case warming (`τ = 23.82 min`, `RMSE = 0.058 °C`, `+0.57 °C/min` peak, `57.9 min` to `|ΔT| <= 2.0 °C`; subtracting the `~0.8 °C` Stage 1 offset leaves `|ΔT| = 2.14 °C` at `70.7 min`), inside-case sealed control (`3.59-3.73 g/m³` steady absolute humidity, `+7.68 °C` min dew margin), and open-immediately thermal shock (`τ = 3.49 min`, `6.8×` faster; `11.0 min` to `|ΔT| <= 2.0 °C` = **`5.3×` faster** in warmer `23.0 °C` room air; `+4.95 °C/min` body heating, `8.7×` harsher; `RH 67.5% -> 83.3%` spike in ~90s; **`+1.12 °C` min dew margin = condensation risk**, droplets not directly observed).
4. **Stage 3 Full-Size Acoustic Guitar Tests (`guitar_01_closed_cycle.csv`, `guitar_02_open_shock_cycle.csv`, `15,473` guitar rows; `28,349` total rows across all 5 CSVs):** Repeated both closed-case and open-immediately runs on a [**Parkwood W81E-WBAG-BKS**](https://guitarhouse.by/parkwood-w81e-wbag-bks-elektroakusticheskaya-gitara-chernaya-s-chekhlom) dreadnought in its padded gig bag (`~12 °C` mild balcony tests, `~8.5 °C` step; `guitar_metrics.json`, `fig6_guitar_closed_vs_ukulele.png`, `fig7_guitar_closed_vs_open.png`). Closed cooling slowed to `τ_cool = 30.33 / 27.99 min`; closed warming gave `τ_closed = 25.19 min` free (`31.41 min` offset-adjusted) and `+0.49 °C/min` peak (`53.7 min` raw / `37.1 min` offset-adjusted to `|ΔT| <= 2.0 °C`), whereas opening immediately collapsed `τ_open` to `6.87 min` free (**`3.7×` faster**, still **`2.0×` slower** bare-body than the ukulele) and spiked peak heating to `+1.89 °C/min` (**`3.9×` harsher**; `22.7 min` raw / `12.7 min` offset-adjusted to `|ΔT| <= 2.0 °C`). Minimum dew margins stayed `+6.16 °C` (closed) and `+6.95 °C` (open), so these mild balcony runs measured thermal inertia (`τ`) rather than condensation risk; indoor baseline offsets (`NTC - DHT11`) repeated tightly at `-0.58 °C` and `-0.56 °C`.
5. **v2 Reference Architecture & KiCad PCB Draft:** Defined the deep-sleep v2 logic (`docs/V2_ARCHITECTURE.md`, `firmware/v2_indicator_reference/acclimation_logic.h`) and laid out a first-draft unrouted KiCad PCB (`hardware/kicad/`).

### Challenges I Ran Into
- **3.3V LDO short** during early breadboard wiring.
- **Burned-out common-cathode RGB LED**, which forced my pivot to the Wi-Fi + `localhost` lab testbench and led to redesigning the output LED with proper current limiting for v2.
- **ESP32-C3 SuperMini Wi-Fi brownouts**, fixed in the lab logger with `WiFi.setTxPower(WIFI_POWER_8_5dBm)`.
- **Power-bank auto-shutoff & `+2..3 °C` continuous self-heating**, solved in the v2 architecture via deep sleep (in the `ESP32-C3` concept or `ATtiny1616-M` + `CR2032` PCB draft).
- **DHT11 quantization, `±2 °C / ±5% RH` accuracy, and dropped reads**, motivating an upgrade to **`HDC2080`** (`SHT30/SHT40` alternative) in v2.
- **Finish safety:** Designing a strictly **non-adhesive** thermistor mount so nothing ever touches nitrocellulose lacquer.

### Accomplishments That I'm Proud Of
- **Empirical data across two instrument sizes:** Captured `28,349` 1 Hz samples across 5 clean datasets (`12,876` ukulele + `15,473` full-size dreadnought guitar) showing a **`6.8×` time-constant collapse** (`5.3×` faster equilibration to `|ΔT| <= 2.0 °C`, `8.7×` steeper heating rate) on the cold ukulele shock and **`3.7×` `τ` / `3.9×` heating-rate severity** on the dreadnought guitar (`2.0×` larger bare-body thermal inertia than the ukulele), plus inside-case ukulele control measurements staying **`>= +7.68 °C` above dew point** while closed.
- **Simple DIY bill of materials** that any guitarist can build without cloud accounts or apps.
- **Fail-safe-by-design reference logic** that maps any sensor error or NaN reading to `RED`.

### What I Learned
- Exterior room air temperature lies: 9 minutes after coming inside, room air read `19.17 °C` while the ukulele inside the closed case was still `8.90 °C` (`-10.28 °C` lag).
- Sealed cold cases maintain steady absolute humidity (`3.59-3.73 g/m³`) and stay `>= +7.68 °C` above dew point; condensation risk happens *at the moment of premature opening* (`RH 67.5% -> 83.3%` in ~90 s, `+1.12 °C` min dew margin).
- Larger guitar body mass doubles the bare-body time constant (`τ_open = 6.87` vs `3.49 min`), while gig-bag fabric thickness noticeably affects closed-case warming speed.

### What's Next
- Finish routing and ERC/DRC cleanup on the first-draft **KiCad PCB** (`ATtiny1616-M` + `HDC2080` + `CR2032` + `JST-SH` NTC + `1210` RGB LED; currently unrouted, first-time PCB layout).
- Design a **housing/enclosure** (currently none exists for either a DIY build or a finished product) and add PCB mounting holes.
- Port the decision math from `acclimation_logic.h` into `ATtiny1616` + `HDC2080` firmware.

### AI Tools Disclosure
For transparency in this solo project, I used AI assistants across the build and submission:
- **Antigravity / Gemini models:** coding, writing and editing repository/submission texts, video editing and production, and data analysis.
- **Claude models:** repository and submission review, and finding/brainstorming the project idea.

---

## 2. Remaining Items Needed From User

Before finalizing the **GenHacks Devpost** submission, the following items are still needed from you:

- [ ] **Finish KiCad PCB Routing & Cleanup:** Route the `35` unrouted connections across `14` nets, add `GND` pour + thermal vias, fix `R3`/`R4` silkscreen & `11` ERC errors, add `TP1-3` labels and mounting holes (first-time KiCad design; currently an unrouted draft).
- [ ] **Enclosure / Case Design:** No enclosure or housing currently exists for either a DIY build or a finished product.
- [x] **Full-Size Guitar Dataset (Closed + Open Shock):** Both `guitar_01_closed_cycle.csv` (`τ_cool = 30.33 min`, `τ_closed = 25.19 min` free / `31.41 min` adj., `+0.49 °C/min`) and `guitar_02_open_shock_cycle.csv` (`τ_cool = 27.99 min`, `τ_open = 6.87 min` free, `+1.89 °C/min` = `3.9×` harsher) are recorded and added to [`README.md`](../README.md).
- [ ] **Physical Build Photos & Demo Video:** Real photos of the breadboard / prototype mounted in a case (plus a short Devpost demo video up to 3 min showing the live readout and experimental results).
- [ ] **Devpost Submission Form Fields:** Author handle, hackathon track/category selection, cover thumbnail image, and final public Devpost project URL.
