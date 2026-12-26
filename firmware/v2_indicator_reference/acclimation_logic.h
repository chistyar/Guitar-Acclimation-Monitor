/*
 * Guitar Acclimation Monitor - v2 Device Reference Logic (Header Only)
 *
 * Pure decision and sensor-math reference originally drafted for the ESP32-C3
 * v2 concept (GPIO4 10k NTC B=3950 + 10k divider, GPIO6 room temp/RH, 3x WS2812B
 * LEDs) and directly portable to the ATtiny1616-M + HDC2080 KiCad PCB draft.
 *
 * Formula origins:
 * - Thermistor temperature: standard Steinhart-Hart B-parameter equation.
 * - Dew point: Magnus-Tetens approximation (Alduchov & Eskridge, 1996:
 *   a = 17.625, b = 243.04 C).
 */

#ifndef ACCLIMATION_LOGIC_H
#define ACCLIMATION_LOGIC_H

#include <math.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
  LED_GREEN  = 0,
  LED_YELLOW = 1,
  LED_RED    = 2
} AcclimationLed;

typedef enum {
  REASON_SAFE              = 0,
  REASON_MODERATE_DELTA    = 1,
  REASON_HUMIDITY_BAND     = 2,
  REASON_CONDENSATION_RISK = 3,
  REASON_THERMAL_SHOCK     = 4,
  REASON_SENSOR_ERROR      = 5
} AcclimationReason;

typedef struct {
  AcclimationLed led;
  AcclimationReason reason;
  float delta_t;      // T_room - T_wood (C)
  float dew_point_c;  // Room dew point (C)
  float dew_margin_c; // T_wood - T_dew (C)
} AcclimationStatus;

// Convert ADC millivolts across a 10k divider (at 3.3V) to Celsius via B=3950.
static inline float ntcCelsius(float mv, float vcc_mv, float r_fixed, float r0, float b_val) {
  const float t0_k = 298.15f;
  if (!isfinite(mv) || !isfinite(vcc_mv) || mv <= 10.0f || mv >= (vcc_mv - 10.0f)) {
    return NAN;
  }
  float r_ntc = r_fixed * (mv / (vcc_mv - mv));
  if (r_ntc <= 0.0f) return NAN;
  float inv_t = (1.0f / t0_k) + (logf(r_ntc / r0) / b_val);
  return (1.0f / inv_t) - 273.15f;
}

// Compute room dew point (C) via Magnus-Tetens coefficients (a=17.625, b=243.04).
static inline float dewPointCelsius(float t_room, float rh_room) {
  const float a = 17.625f;
  const float b = 243.04f;
  if (!isfinite(t_room) || !isfinite(rh_room) || rh_room <= 0.0f || rh_room > 100.0f) {
    return NAN;
  }
  float gamma = logf(rh_room / 100.0f) + (a * t_room) / (b + t_room);
  float denom = a - gamma;
  if (denom == 0.0f || !isfinite(denom)) return NAN;
  return (b * gamma) / denom;
}

// Evaluate Red / Yellow / Green case-opening safety from wood and room readings.
static inline AcclimationStatus evaluateAcclimation(float t_wood, float t_room, float rh_room) {
  AcclimationStatus out;

  // Fail-safe guard FIRST: disconnected or invalid readings always map to RED.
  if (!isfinite(t_wood) || !isfinite(t_room) || !isfinite(rh_room) ||
      rh_room <= 0.0f || rh_room > 100.0f) {
    out.led = LED_RED;
    out.reason = REASON_SENSOR_ERROR;
    out.delta_t = NAN;
    out.dew_point_c = NAN;
    out.dew_margin_c = NAN;
    return out;
  }

  float t_dew = dewPointCelsius(t_room, rh_room);
  if (!isfinite(t_dew)) {
    out.led = LED_RED;
    out.reason = REASON_SENSOR_ERROR;
    out.delta_t = NAN;
    out.dew_point_c = NAN;
    out.dew_margin_c = NAN;
    return out;
  }

  float delta_t = t_room - t_wood;
  float abs_delta = fabsf(delta_t);
  float dp_margin = t_wood - t_dew;

  out.delta_t = delta_t;
  out.dew_point_c = t_dew;
  out.dew_margin_c = dp_margin;

  // RED: condensation risk (T_wood <= T_dew + 2.0 C) or severe thermal shock (> 5.0 C).
  if (dp_margin <= 2.0f) {
    out.led = LED_RED;
    out.reason = REASON_CONDENSATION_RISK;
    return out;
  }
  if (abs_delta > 5.0f) {
    out.led = LED_RED;
    out.reason = REASON_THERMAL_SHOCK;
    return out;
  }

  // YELLOW: moderate gradient (2..5 C) or room RH outside 35-65% acoustic band (40-55% ideal).
  if (abs_delta > 2.0f) {
    out.led = LED_YELLOW;
    out.reason = REASON_MODERATE_DELTA;
    return out;
  }
  if (rh_room < 35.0f || rh_room > 65.0f) {
    out.led = LED_YELLOW;
    out.reason = REASON_HUMIDITY_BAND;
    return out;
  }

  // GREEN: equilibrated (<= 2.0 C), safely above dew point, and safe room humidity.
  out.led = LED_GREEN;
  out.reason = REASON_SAFE;
  return out;
}

#ifdef __cplusplus
}
#endif

#endif