from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

REPO_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_DIR / "data"
CAL_DIR = REPO_DIR / "Termistor vs DHT11 test"
OUT_JSON = Path(__file__).resolve().parent / "metrics_summary.json"
CHARTS_DIR = REPO_DIR / "charts"

# Okabe-Ito colorblind-safe palette
C_BLUE = "#0072B2"
C_VERMILION = "#D55E00"
C_GREEN = "#009E73"
C_AMBER = "#E69F00"
C_PURPLE = "#CC79A7"
C_SKY = "#56B4E9"
C_SLATE = "#333333"
C_GRAY = "#777777"

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "#FAFAFA",
    "axes.edgecolor": "#CCCCCC",
    "axes.grid": True,
    "grid.color": "#E2E2E2",
    "grid.linewidth": 0.7,
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "legend.framealpha": 0.94,
    "legend.edgecolor": "#CCCCCC",
})


def magnus_dew_point(temp_c, rh_pct):
    """Magnus-Tetens dew point (C) using Alduchov & Eskridge coefficients."""
    a, b = 17.625, 243.04
    gamma = np.log(rh_pct / 100.0) + (a * temp_c) / (b + temp_c)
    return (b * gamma) / (a - gamma)


def absolute_humidity_gm3(temp_c, rh_pct):
    """Ideal-gas absolute humidity (g/m^3) from temperature (C) and RH (%)."""
    es_hpa = 6.112 * np.exp((17.67 * temp_c) / (temp_c + 243.5))
    return (es_hpa * rh_pct * 2.1674) / (273.15 + temp_c)


def exp_approach(t_min, t_inf, amplitude, tau_min):
    """First-order lumped-capacitance thermal model: T(t) = T_inf - A * exp(-t / tau)."""
    return t_inf - amplitude * np.exp(-t_min / tau_min)


def fit_tau(df_slice, p0):
    t_min = (df_slice["ts"] - df_slice["ts"].iloc[0]).dt.total_seconds().to_numpy() / 60.0
    y = df_slice["thermistor_c"].to_numpy()
    popt, _ = curve_fit(exp_approach, t_min, y, p0=p0, maxfev=10000)
    pred = exp_approach(t_min, *popt)
    rmse = float(np.sqrt(np.mean((y - pred) ** 2)))
    return {
        "t_min": t_min,
        "pred": pred,
        "t_inf_c": float(popt[0]),
        "amplitude_c": float(popt[1]),
        "tau_min": float(popt[2]),
        "rmse_c": rmse,
        "n_samples": int(len(df_slice)),
    }


def load_pilot_csv(path):
    df = pd.read_csv(path)
    df["ts"] = pd.to_datetime(df["timestamp"])
    for col in ["thermistor_c", "dht11_c", "diff_c", "humidity_pct"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["dew_point_c"] = magnus_dew_point(df["dht11_c"], df["humidity_pct"])
    df["abs_hum_gm3"] = absolute_humidity_gm3(df["dht11_c"], df["humidity_pct"])
    # 1-minute rolling heating/cooling rate (60 samples at 1 Hz)
    df["rate_ntc_c_min"] = df["thermistor_c"].diff(60)
    df["rate_dht_c_min"] = df["dht11_c"].diff(60)
    return df


def load_calibration_csv(path):
    df = pd.read_csv(path)
    for col in ["Elapsed_s", "Thermistor_C", "DHT11_C", "Diff_C", "Humidity_pct"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def compute_metrics(full_df, open_df, cal_room_df, cal_win_df):
    b9 = full_df[full_df["boot_id"] == 9]
    b12 = full_df[full_df["boot_id"] == 12].copy().reset_index(drop=True)

    # 1. Closed-case cooling (boot 12)
    cool_win = b12[(b12["ts"] >= "2026-12-21 14:39:00") & (b12["ts"] <= "2026-12-21 15:39:00")]
    cool_peak_row = cool_win.loc[cool_win["thermistor_c"].idxmax()]
    cool_min_row = cool_win.loc[cool_win["thermistor_c"].idxmin()]
    cool_fit_slice = b12[(b12["ts"] >= cool_peak_row["ts"]) & (b12["ts"] <= "2026-12-21 15:39:00")]
    cool_fit = fit_tau(cool_fit_slice, p0=[3.0, -17.0, 20.0])
    out_air = b12[(b12["ts"] >= "2026-12-21 15:00:00") & (b12["ts"] <= "2026-12-21 15:37:00")]

    # 2. Closed-case warming (boot 12)
    warm_win = b12[(b12["ts"] >= "2026-12-21 15:39:00") & (b12["ts"] <= "2026-12-21 16:36:25")]
    warm_fit_slice = b12[(b12["ts"] >= "2026-12-21 15:41:04") & (b12["ts"] <= "2026-12-21 16:35:00")]
    warm_fit = fit_tau(warm_fit_slice, p0=[20.0, 14.0, 23.0])
    warm_peak_rate_row = warm_win.loc[warm_win["rate_ntc_c_min"].idxmax()]
    warm_185_row = warm_win[warm_win["thermistor_c"] >= 18.5].iloc[0]
    warm_end_room = b12[(b12["ts"] >= "2026-12-21 16:30:00") & (b12["ts"] <= "2026-12-21 16:37:00")]
    lag_1546 = b12[(b12["ts"] >= "2026-12-21 15:46:00") & (b12["ts"] <= "2026-12-21 15:47:00")]

    # 3. Inside-case control test (boot 12)
    ctrl_win = b12[(b12["ts"] >= "2026-12-21 16:51:00") & (b12["ts"] <= "2026-12-21 17:45:00")].copy()
    ctrl_steady = b12[(b12["ts"] >= "2026-12-21 17:02:00") & (b12["ts"] <= "2026-12-21 17:16:00")]
    ctrl_win["wood_minus_air"] = ctrl_win["thermistor_c"] - ctrl_win["dht11_c"]
    ctrl_max_lag_row = ctrl_win.loc[ctrl_win["wood_minus_air"].idxmax()]
    ctrl_min_dp_margin = float((ctrl_win["thermistor_c"] - ctrl_win["dew_point_c"]).min())

    # 4. Open-immediately shock test
    open_fit_slice = open_df[open_df["ts"] >= "2026-12-21 17:49:00"]
    open_fit = fit_tau(open_fit_slice, p0=[21.5, 16.0, 3.5])
    open_peak_ntc = open_df.loc[open_df["rate_ntc_c_min"].idxmax()]
    open_peak_dht = open_df.loc[open_df["rate_dht_c_min"].idxmax()]
    open_rh_win = open_df[(open_df["ts"] >= "2026-12-21 17:48:00") & (open_df["ts"] <= "2026-12-21 17:51:00")]
    open_185_row = open_df[open_df["thermistor_c"] >= 18.5].iloc[0]

    def cal_stats(cdf):
        ok_n = int(cdf["DHT11_C"].notna().sum())
        total_n = int(len(cdf))
        th_avg = float(cdf["Thermistor_C"].mean())
        dh_avg = float(cdf["DHT11_C"].mean())
        return {
            "samples": total_n,
            "thermistor_avg_c": round(th_avg, 2),
            "dht11_avg_c": round(dh_avg, 2),
            "avg_diff_c": round(th_avg - dh_avg, 2),
            "avg_humidity_pct": round(float(cdf["Humidity_pct"].mean()), 2),
            "dht11_ok_count": ok_n,
            "dht11_err_count": total_n - ok_n,
            "dht11_ok_pct": round(100.0 * ok_n / total_n, 1),
        }

    warm_to_185_min = (warm_185_row["ts"] - pd.Timestamp("2026-12-21 15:39:00")).total_seconds() / 60.0
    open_to_185_min = (open_185_row["ts"] - pd.Timestamp("2026-12-21 17:49:00")).total_seconds() / 60.0
    room_end_t = float(warm_end_room["dht11_c"].mean())
    room_end_rh = float(warm_end_room["humidity_pct"].mean())
    room_end_dp = float(magnus_dew_point(room_end_t, room_end_rh))

    metrics = {
        "pilot_scope": "Ukulele Pilot Test",
        "datasets": {
            "guitar_full_rows": int(len(full_df)),
            "guitar_open_test_rows": int(len(open_df)),
            "boot_ids": sorted(int(x) for x in full_df["boot_id"].unique()),
            "boot_9": {
                "rows": int(len(b9)),
                "start": str(b9["timestamp"].iloc[0]),
                "end": str(b9["timestamp"].iloc[-1]),
                "min_dht11_c": round(float(b9["dht11_c"].min()), 1),
                "min_thermistor_c": round(float(b9["thermistor_c"].min()), 2),
            },
            "boot_12": {
                "rows": int(len(b12)),
                "start": str(b12["timestamp"].iloc[0]),
                "end": str(b12["timestamp"].iloc[-1]),
            },
        },
        "closed_case_cooling": {
            "window": "14:40:05 -> 15:39:00",
            "peak_body_c": round(float(cool_peak_row["thermistor_c"]), 2),
            "peak_timestamp": str(cool_peak_row["timestamp"]),
            "min_body_c": round(float(cool_min_row["thermistor_c"]), 2),
            "min_timestamp": str(cool_min_row["timestamp"]),
            "outside_air_median_c": round(float(out_air["dht11_c"].median()), 1),
            "tau_min": round(cool_fit["tau_min"], 2),
            "t_inf_c": round(cool_fit["t_inf_c"], 2),
            "rmse_c": round(cool_fit["rmse_c"], 4),
            "fit_samples": cool_fit["n_samples"],
        },
        "closed_case_warming": {
            "fit_window": "15:41:04 -> 16:35:00",
            "fit_samples": warm_fit["n_samples"],
            "tau_min": round(warm_fit["tau_min"], 2),
            "t_inf_c": round(warm_fit["t_inf_c"], 2),
            "rmse_c": round(warm_fit["rmse_c"], 4),
            "peak_rate_c_per_min": round(float(warm_peak_rate_row["rate_ntc_c_min"]), 2),
            "peak_rate_timestamp": str(warm_peak_rate_row["timestamp"]),
            "reached_18_5c_temp_c": round(float(warm_185_row["thermistor_c"]), 2),
            "reached_18_5c_timestamp": str(warm_185_row["timestamp"]),
            "time_to_18_5c_min": round(warm_to_185_min, 2),
            "room_end_dht11_c": round(room_end_t, 1),
            "room_end_rh_pct": round(room_end_rh, 1),
            "room_end_dew_point_c": round(room_end_dp, 2),
            "nine_min_lag_1546_ntc_mean_c": round(float(lag_1546["thermistor_c"].mean()), 2),
            "nine_min_lag_1546_dht11_mean_c": round(float(lag_1546["dht11_c"].mean()), 2),
            "nine_min_lag_1546_diff_c": round(float(lag_1546["thermistor_c"].mean() - lag_1546["dht11_c"].mean()), 2),
        },
        "inside_case_control": {
            "window": "16:51:00 -> 17:45:00",
            "rh_min_pct": round(float(ctrl_win["humidity_pct"].min()), 1),
            "rh_max_pct": round(float(ctrl_win["humidity_pct"].max()), 1),
            "abs_humidity_1702_1716_min_gm3": round(float(ctrl_steady["abs_hum_gm3"].min()), 2),
            "abs_humidity_1702_1716_max_gm3": round(float(ctrl_steady["abs_hum_gm3"].max()), 2),
            "min_dew_point_margin_c": round(ctrl_min_dp_margin, 2),
            "zero_condensation": bool(ctrl_min_dp_margin > 0.0),
            "max_wood_lag_above_air_c": round(float(ctrl_max_lag_row["wood_minus_air"]), 2),
            "max_wood_lag_timestamp": str(ctrl_max_lag_row["timestamp"]),
            "max_wood_lag_wood_c": round(float(ctrl_max_lag_row["thermistor_c"]), 2),
            "max_wood_lag_air_c": round(float(ctrl_max_lag_row["dht11_c"]), 1),
        },
        "open_immediately_shock": {
            "fit_window": "17:49:00 -> 18:00:51",
            "fit_samples": open_fit["n_samples"],
            "tau_min": round(open_fit["tau_min"], 2),
            "t_inf_c": round(open_fit["t_inf_c"], 2),
            "rmse_c": round(open_fit["rmse_c"], 4),
            "tau_speedup_vs_closed": round(warm_fit["tau_min"] / open_fit["tau_min"], 1),
            "peak_body_rate_c_per_min": round(float(open_peak_ntc["rate_ntc_c_min"]), 2),
            "peak_body_rate_timestamp": str(open_peak_ntc["timestamp"]),
            "body_rate_ratio_vs_closed": round(float(open_peak_ntc["rate_ntc_c_min"]) / float(warm_peak_rate_row["rate_ntc_c_min"]), 1),
            "peak_air_rate_c_per_min": round(float(open_peak_dht["rate_dht_c_min"]), 2),
            "peak_air_rate_timestamp": str(open_peak_dht["timestamp"]),
            "rh_spike_min_pct": round(float(open_rh_win["humidity_pct"].min()), 1),
            "rh_spike_max_pct": round(float(open_rh_win["humidity_pct"].max()), 1),
            "reached_18_5c_timestamp": str(open_185_row["timestamp"]),
            "time_to_18_5c_min": round(open_to_185_min, 2),
            "speedup_to_18_5c_vs_closed": round(warm_to_185_min / open_to_185_min, 1),
        },
        "thermistor_vs_dht11_calibration": {
            "room": cal_stats(cal_room_df),
            "windowsill": cal_stats(cal_win_df),
        },
    }
    return metrics, b12, cool_fit_slice, cool_fit, warm_fit_slice, warm_fit, open_fit_slice, open_fit


def plot_01_full_timeline(b12, metrics):
    fig, ax = plt.subplots(figsize=(12, 5.8), dpi=260)
    t_origin = b12["ts"].iloc[0]
    elapsed_min = (b12["ts"] - t_origin).dt.total_seconds() / 60.0
    phases = [
        ("14:39:00", "15:39:00", C_SKY, "1. Closed Cooling\n(~60 min, out ~2.9 °C)"),
        ("15:39:00", "16:36:25", C_GREEN, "2. Closed Warming\n(~57 min, room ~20.6 °C)"),
        ("16:51:00", "17:45:00", C_AMBER, "3. Inside-Case Control\n(~54 min, DHT11 inside)"),
        ("17:49:00", "18:00:51", C_VERMILION, "4. Open Shock\n(~12 min)"),
    ]
    for s, e, col, label in phases:
        x0 = (pd.Timestamp(f"2026-12-21 {s}") - t_origin).total_seconds() / 60.0
        x1 = (pd.Timestamp(f"2026-12-21 {e}") - t_origin).total_seconds() / 60.0
        ax.axvspan(x0, x1, color=col, alpha=0.11)
        ax.text((x0 + x1) / 2, 24.4, label, ha="center", va="top", fontsize=8.5, fontweight="bold", color=C_SLATE)

    ax.plot(elapsed_min, b12["thermistor_c"], color=C_BLUE, lw=2.0, label="Ukulele Body (NTC Thermistor, °C)")
    ax.plot(elapsed_min, b12["dht11_c"], color=C_VERMILION, lw=1.4, alpha=0.85, ls="--", label="Air (DHT11, °C)")

    dp_room = metrics["closed_case_warming"]["room_end_dew_point_c"]
    ax.axhline(dp_room, color=C_GREEN, ls=":", lw=1.5, label=f"Room Dew Point ({dp_room:.1f} °C)")

    x_min = (pd.Timestamp("2026-12-21 15:39:00") - t_origin).total_seconds() / 60.0
    x_warm_end = (pd.Timestamp("2026-12-21 16:36:25") - t_origin).total_seconds() / 60.0
    x_open_185 = (pd.Timestamp("2026-12-21 17:55:06") - t_origin).total_seconds() / 60.0
    ax.annotate(
        f"Body Min {metrics['closed_case_cooling']['min_body_c']:.2f} °C\n(< {dp_room:.1f} °C Dew Point)",
        xy=(x_min, 6.08),
        xytext=(x_min - 37, 11.8),
        arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=1.1),
        fontsize=8.5, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=C_GRAY, alpha=0.92),
    )
    ax.annotate(
        f"Closed Warming: {metrics['closed_case_warming']['time_to_18_5c_min']:.1f} min to 18.5 °C\n(τ = {metrics['closed_case_warming']['tau_min']:.1f} min)",
        xy=(x_warm_end, 18.51),
        xytext=(x_warm_end - 44, 13.0),
        arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=1.1),
        fontsize=8.5, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=C_GRAY, alpha=0.92),
    )
    ax.annotate(
        f"Open Shock: {metrics['open_immediately_shock']['time_to_18_5c_min']:.1f} min to 18.5 °C\n(+{metrics['open_immediately_shock']['peak_body_rate_c_per_min']:.2f} °C/min)",
        xy=(x_open_185, 18.5),
        xytext=(x_open_185 - 49, 18.8),
        arrowprops=dict(arrowstyle="->", color=C_VERMILION, lw=1.2),
        fontsize=8.5, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=C_VERMILION, alpha=0.95),
    )

    ax.set_title("Ukulele Pilot Test — Full ~3.4-Hour Thermal Timeline (boot_id = 12, 1 Hz)", pad=12)
    ax.set_xlabel("Elapsed Time (minutes)")
    ax.set_ylabel("Temperature (°C)")
    ax.set_ylim(1.0, 25.5)
    ax.legend(loc="lower left", fontsize=8.8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "01_pilot_full_timeline.png", dpi=260)
    plt.close(fig)


def plot_02_warming_vs_open(b12, open_df, warm_fit_slice, warm_fit, open_fit_slice, open_fit, metrics):
    fig, ax = plt.subplots(figsize=(10.5, 5.6), dpi=260)

    closed_df = b12[(b12["ts"] >= "2026-12-21 15:39:00") & (b12["ts"] <= "2026-12-21 16:40:00")].copy()
    closed_t = (closed_df["ts"] - pd.Timestamp("2026-12-21 15:39:00")).dt.total_seconds() / 60.0
    open_sub = open_df[open_df["ts"] >= "2026-12-21 17:49:00"].copy()
    open_t = (open_sub["ts"] - pd.Timestamp("2026-12-21 17:49:00")).dt.total_seconds() / 60.0

    ax.plot(closed_t, closed_df["thermistor_c"], color=C_BLUE, lw=2.3, label="Closed-Case Warming (Measured NTC)")
    warm_fit_t = (warm_fit_slice["ts"] - pd.Timestamp("2026-12-21 15:39:00")).dt.total_seconds() / 60.0
    ax.plot(warm_fit_t, warm_fit["pred"], color=C_SKY, ls="--", lw=1.6,
            label=f"Closed Exp. Fit (τ = {metrics['closed_case_warming']['tau_min']:.2f} min, RMSE = {metrics['closed_case_warming']['rmse_c']:.3f} °C)")

    ax.plot(open_t, open_sub["thermistor_c"], color=C_VERMILION, lw=2.3, label="Open-Immediately Shock (Measured NTC)")
    open_fit_t = (open_fit_slice["ts"] - pd.Timestamp("2026-12-21 17:49:00")).dt.total_seconds() / 60.0
    ax.plot(open_fit_t, open_fit["pred"], color=C_AMBER, ls="--", lw=1.6,
            label=f"Open Exp. Fit (τ = {metrics['open_immediately_shock']['tau_min']:.2f} min)")

    ax.axhline(18.5, color=C_GREEN, ls=":", lw=1.6, label="Safe Threshold (18.5 °C, ΔT ≈ 2 °C)")

    t_open_185 = metrics["open_immediately_shock"]["time_to_18_5c_min"]
    t_closed_185 = metrics["closed_case_warming"]["time_to_18_5c_min"]
    ax.scatter([t_open_185, t_closed_185], [18.5, 18.5], color=[C_VERMILION, C_BLUE], zorder=5, s=45)

    ax.annotate(
        f"Open Shock: {t_open_185:.1f} min to 18.5 °C\nτ = {metrics['open_immediately_shock']['tau_min']:.2f} min ({metrics['open_immediately_shock']['tau_speedup_vs_closed']}× faster)",
        xy=(t_open_185, 18.5), xytext=(11.5, 20.6),
        arrowprops=dict(arrowstyle="->", color=C_VERMILION, lw=1.2),
        fontsize=9, bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=C_VERMILION, alpha=0.95),
    )
    ax.annotate(
        f"Closed Case: {t_closed_185:.1f} min to 18.5 °C\nτ = {metrics['closed_case_warming']['tau_min']:.2f} min (Gentle Buffer)",
        xy=(t_closed_185, 18.5), xytext=(32.0, 11.2),
        arrowprops=dict(arrowstyle="->", color=C_BLUE, lw=1.2),
        fontsize=9, bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=C_BLUE, alpha=0.95),
    )

    ax.set_title("Ukulele Pilot Test — Closed-Case Warming vs Open-Immediately Shock", pad=12)
    ax.set_xlabel("Elapsed Time from Indoor Entry / Opening (minutes)")
    ax.set_ylabel("Ukulele Body Temperature (°C)")
    ax.set_xlim(-0.5, 62.0)
    ax.set_ylim(5.0, 23.0)
    ax.legend(loc="lower right", fontsize=8.8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "02_closed_warming_vs_open_shock.png", dpi=260)
    plt.close(fig)


def plot_03_rates_and_tau(b12, open_df, metrics):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 5.3), dpi=260, gridspec_kw={"width_ratios": [1.45, 1.0]})

    closed_df = b12[(b12["ts"] >= "2026-12-21 15:39:00") & (b12["ts"] <= "2026-12-21 16:39:00")].copy()
    closed_t = (closed_df["ts"] - pd.Timestamp("2026-12-21 15:39:00")).dt.total_seconds() / 60.0
    open_sub = open_df[open_df["ts"] >= "2026-12-21 17:49:00"].copy()
    open_t = (open_sub["ts"] - pd.Timestamp("2026-12-21 17:49:00")).dt.total_seconds() / 60.0

    ax1.plot(open_t, open_sub["rate_dht_c_min"], color=C_AMBER, ls="--", lw=1.6, label="Open Shock — Air (DHT11)")
    ax1.plot(open_t, open_sub["rate_ntc_c_min"], color=C_VERMILION, lw=2.2, label="Open Shock — Ukulele Body (NTC)")
    ax1.plot(closed_t, closed_df["rate_ntc_c_min"], color=C_BLUE, lw=2.0, label="Closed Case — Ukulele Body (NTC)")

    p_open_ntc = metrics["open_immediately_shock"]["peak_body_rate_c_per_min"]
    p_open_dht = metrics["open_immediately_shock"]["peak_air_rate_c_per_min"]
    p_closed = metrics["closed_case_warming"]["peak_rate_c_per_min"]

    ax1.annotate(f"Air Peak: +{p_open_dht:.2f} °C/min", xy=(1.83, p_open_dht), xytext=(7.0, 6.75),
                 arrowprops=dict(arrowstyle="->", color=C_AMBER, lw=1.1), fontsize=8.8,
                 bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=C_AMBER))
    ax1.annotate(f"Body Peak: +{p_open_ntc:.2f} °C/min\n({metrics['open_immediately_shock']['body_rate_ratio_vs_closed']}× harsher)",
                 xy=(1.8, p_open_ntc), xytext=(8.5, 4.65),
                 arrowprops=dict(arrowstyle="->", color=C_VERMILION, lw=1.1), fontsize=8.8,
                 bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=C_VERMILION))
    ax1.annotate(f"Closed Peak: +{p_closed:.2f} °C/min", xy=(5.78, p_closed), xytext=(11.5, 1.4),
                 arrowprops=dict(arrowstyle="->", color=C_BLUE, lw=1.1), fontsize=8.8,
                 bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=C_BLUE))

    ax1.set_title("1-Minute Rolling Heating Rate (dT/dt)")
    ax1.set_xlabel("Elapsed Time (minutes)")
    ax1.set_ylabel("Heating Rate (°C / min)")
    ax1.set_xlim(0, 45)
    ax1.set_ylim(-0.4, 7.8)
    ax1.legend(loc="center right", bbox_to_anchor=(0.98, 0.42), fontsize=8.4)

    ax2.remove()
    gs_right = fig.add_gridspec(2, 1, left=0.63, right=0.97, top=0.84, bottom=0.12, hspace=0.45)
    ax2_top = fig.add_subplot(gs_right[0, 0])
    ax2_bot = fig.add_subplot(gs_right[1, 0])

    tau_vals = [metrics["closed_case_warming"]["tau_min"], metrics["open_immediately_shock"]["tau_min"]]
    bars_t = ax2_top.barh(["Open Shock", "Closed Case"], [tau_vals[1], tau_vals[0]], color=[C_VERMILION, C_BLUE], height=0.55)
    ax2_top.set_title(f"Time Constant τ ({metrics['open_immediately_shock']['tau_speedup_vs_closed']}× faster open)")
    ax2_top.set_xlabel("Minutes (higher = gentler buffering)")
    ax2_top.set_xlim(0, 30.0)
    for b in bars_t:
        w = b.get_width()
        ax2_top.text(w + 0.5, b.get_y() + b.get_height() / 2, f"{w:.2f} min", va="center", fontsize=9, fontweight="bold")

    rate_vals = [p_closed, p_open_ntc]
    bars_r = ax2_bot.barh(["Open Shock", "Closed Case"], [rate_vals[1], rate_vals[0]], color=[C_VERMILION, C_BLUE], height=0.55)
    ax2_bot.set_title(f"Peak Body Rate ({metrics['open_immediately_shock']['body_rate_ratio_vs_closed']}× harsher open)")
    ax2_bot.set_xlabel("°C / min (lower = safer)")
    ax2_bot.set_xlim(0, 6.4)
    for b in bars_r:
        w = b.get_width()
        ax2_bot.text(w + 0.12, b.get_y() + b.get_height() / 2, f"+{w:.2f} °C/min", va="center", fontsize=9, fontweight="bold")

    fig.suptitle("Ukulele Pilot Test — Heating Rates & Thermal Time Constants", fontsize=12.5, fontweight="bold", y=0.97)
    fig.subplots_adjust(left=0.07, right=0.56, top=0.84, bottom=0.12)
    fig.savefig(CHARTS_DIR / "03_heating_rates_and_tau.png", dpi=260)
    plt.close(fig)


def plot_04_dew_point_and_humidity(b12, open_df, metrics):
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11.4, 8.0), dpi=260)

    # Top: Inside-case control (~54 min)
    ctrl = b12[(b12["ts"] >= "2026-12-21 16:51:00") & (b12["ts"] <= "2026-12-21 17:45:00")].copy()
    ctrl_t0 = ctrl["ts"].iloc[0]
    ctrl["el_min"] = (ctrl["ts"] - ctrl_t0).dt.total_seconds() / 60.0
    ctrl_valid = ctrl.dropna(subset=["dew_point_c"])
    ax1.plot(ctrl["el_min"], ctrl["thermistor_c"], color=C_BLUE, lw=2.0, label="Ukulele Body (NTC, °C)")
    ax1.plot(ctrl_valid["el_min"], ctrl_valid["dht11_c"], color=C_VERMILION, lw=1.6, ls="--", label="Inside-Case Air (DHT11, °C)")
    ax1.plot(ctrl_valid["el_min"], ctrl_valid["dew_point_c"], color=C_GREEN, lw=1.8, ls=":", label="Inside-Case Dew Point (°C)")
    ax1.fill_between(ctrl_valid["el_min"], ctrl_valid["dew_point_c"], ctrl_valid["thermistor_c"], color=C_GREEN, alpha=0.12,
                     label=f"Safe Margin (min +{metrics['inside_case_control']['min_dew_point_margin_c']:.2f} °C)")

    ax1_rh = ax1.twinx()
    ax1_rh.plot(ctrl_valid["el_min"], ctrl_valid["humidity_pct"], color=C_PURPLE, lw=1.6, alpha=0.9, label="Inside RH (%)")
    ax1_rh.set_ylabel("Relative Humidity (%)", color=C_PURPLE)
    ax1_rh.tick_params(axis="y", colors=C_PURPLE)
    ax1_rh.set_ylim(18, 92)
    ax1_rh.grid(False)

    ah_min = metrics["inside_case_control"]["abs_humidity_1702_1716_min_gm3"]
    ah_max = metrics["inside_case_control"]["abs_humidity_1702_1716_max_gm3"]
    ax1.text(
        0.02, 0.04,
        f"Closed Cold Case Control: Abs. Humidity steady {ah_min:.2f}–{ah_max:.2f} g/m³ (14 min window) | "
        f"RH {metrics['inside_case_control']['rh_min_pct']:.1f}% → {metrics['inside_case_control']['rh_max_pct']:.1f}%, ZERO condensation | "
        f"Max wood lag +{metrics['inside_case_control']['max_wood_lag_above_air_c']:.2f} °C",
        transform=ax1.transAxes, fontsize=8.4,
        bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=C_GRAY, alpha=0.95),
    )
    ax1.set_title("Inside-Case Control Phase (~54 min): Closed Case Prevents Condensation")
    ax1.set_xlabel("Phase Duration (minutes)")
    ax1.set_ylabel("Temperature (°C)")
    ax1.set_ylim(-7.5, 23.5)
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax1_rh.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8.1, ncol=2)

    # Bottom: Open shock (~16 min slice)
    open_t0 = open_df["ts"].iloc[0]
    open_plot = open_df.copy()
    open_plot["el_min"] = (open_plot["ts"] - open_t0).dt.total_seconds() / 60.0
    open_valid = open_plot.dropna(subset=["dew_point_c"])
    ax2.plot(open_plot["el_min"], open_plot["thermistor_c"], color=C_BLUE, lw=2.0, label="Ukulele Body (NTC, °C)")
    ax2.plot(open_valid["el_min"], open_valid["dht11_c"], color=C_VERMILION, lw=1.6, ls="--", label="Local Air (DHT11, °C)")
    ax2.plot(open_valid["el_min"], open_valid["dew_point_c"], color=C_GREEN, lw=1.8, ls=":", label="Dew Point (°C)")

    ax2_rh = ax2.twinx()
    ax2_rh.plot(open_valid["el_min"], open_valid["humidity_pct"], color=C_PURPLE, lw=1.8, label="Local RH (%)")
    ax2_rh.set_ylabel("Relative Humidity (%)", color=C_PURPLE)
    ax2_rh.tick_params(axis="y", colors=C_PURPLE)
    ax2_rh.set_ylim(20, 92)
    ax2_rh.grid(False)

    open_x = (pd.Timestamp("2026-12-21 17:49:00") - open_t0).total_seconds() / 60.0
    ax2.axvline(open_x, color=C_SLATE, ls="-.", lw=1.2)
    ax2.text(open_x + 0.15, 20.8, "Case Opened", fontsize=8.8, fontweight="bold", color=C_SLATE)

    rh_min = metrics["open_immediately_shock"]["rh_spike_min_pct"]
    rh_max = metrics["open_immediately_shock"]["rh_spike_max_pct"]
    rh_peak_x = (pd.Timestamp("2026-12-21 17:50:40") - open_t0).total_seconds() / 60.0
    ax2_rh.annotate(
        f"RH Spiked {rh_min:.1f}% → {rh_max:.1f}%\nin ~90 s on Opening",
        xy=(rh_peak_x, rh_max),
        xytext=(rh_peak_x + 2.8, 81.0),
        arrowprops=dict(arrowstyle="->", color=C_PURPLE, lw=1.2),
        fontsize=8.6, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=C_PURPLE, alpha=0.95),
    )

    ax2.set_title("Open-Immediately Shock Phase (~16 min): Rapid Local RH Spike & Thermal Gradient")
    ax2.set_xlabel("Phase Duration (minutes)")
    ax2.set_ylabel("Temperature (°C)")
    ax2.set_ylim(-3.0, 24.0)
    h3, l3 = ax2.get_legend_handles_labels()
    h4, l4 = ax2_rh.get_legend_handles_labels()
    ax2.legend(h3 + h4, l3 + l4, loc="lower right", fontsize=8.1, ncol=2)

    fig.suptitle("Ukulele Pilot Test — Dew Point Margin & Humidity Dynamics", fontsize=12.5, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(CHARTS_DIR / "04_dew_point_and_humidity_control.png", dpi=260)
    plt.close(fig)


def plot_05_calibration(cal_room_df, cal_win_df, metrics):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 5.2), dpi=260)

    specs = [
        (ax1, cal_room_df, "room", "Room Baseline (20 min, 600 samples @ 2 s)", (22.05, 24.10)),
        (ax2, cal_win_df, "windowsill", "Windowsill Baseline (20 min, 600 samples @ 2 s)", (17.85, 20.90)),
    ]
    for ax, df, key, title, ylim in specs:
        t_min = df["Elapsed_s"] / 60.0
        ax.plot(t_min, df["Thermistor_C"], color=C_BLUE, lw=2.0, label="10k NTC Thermistor (°C)")
        ax.step(t_min, df["DHT11_C"], where="post", color=C_VERMILION, lw=1.5, label="DHT11 (°C, 0.1 °C steps)")

        err_mask = df["DHT11_C"].isna()
        if err_mask.any():
            ax.scatter(t_min[err_mask], df.loc[err_mask, "Thermistor_C"], color=C_AMBER, marker="x", s=45, zorder=5,
                       label=f"DHT11 Read ERR ({int(err_mask.sum())}/{len(df)})")

        st = metrics["thermistor_vs_dht11_calibration"][key]
        ax.text(
            0.03, 0.04,
            f"NTC Avg: {st['thermistor_avg_c']:.2f} °C | DHT11 Avg: {st['dht11_avg_c']:.2f} °C\n"
            f"Mean Offset (NTC − DHT11): +{st['avg_diff_c']:.2f} °C\n"
            f"Avg RH: {st['avg_humidity_pct']:.2f}% | DHT11 OK: {st['dht11_ok_count']}/{st['samples']} ({st['dht11_ok_pct']:.1f}%)",
            transform=ax.transAxes, fontsize=8.4,
            bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=C_GRAY, alpha=0.95),
        )
        ax.set_title(title)
        ax.set_xlabel("Elapsed Time (minutes)")
        ax.set_ylabel("Temperature (°C)")
        ax.set_ylim(*ylim)
        ax.legend(loc="upper right", fontsize=8.3)

    fig.suptitle("RPi 5 + ADS7830 Calibration Baseline — NTC Thermistor vs DHT11 Response & Quantization",
                 fontsize=12.2, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(CHARTS_DIR / "05_thermistor_vs_dht11_calibration.png", dpi=260)
    plt.close(fig)


def main():
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    full_df = load_pilot_csv(DATA_DIR / "guitar_full_2026-12-21.csv")
    open_df = load_pilot_csv(DATA_DIR / "guitar_open_test_2026-12-21.csv")
    cal_room_df = load_calibration_csv(CAL_DIR / "termistor_vs_dht11.csv")
    cal_win_df = load_calibration_csv(CAL_DIR / "termistor_vs_dht11_windowsill.csv")

    metrics, b12, cool_fit_slice, cool_fit, warm_fit_slice, warm_fit, open_fit_slice, open_fit = compute_metrics(
        full_df, open_df, cal_room_df, cal_win_df
    )
    OUT_JSON.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    plot_01_full_timeline(b12, metrics)
    plot_02_warming_vs_open(b12, open_df, warm_fit_slice, warm_fit, open_fit_slice, open_fit, metrics)
    plot_03_rates_and_tau(b12, open_df, metrics)
    plot_04_dew_point_and_humidity(b12, open_df, metrics)
    plot_05_calibration(cal_room_df, cal_win_df, metrics)
    print("Generated metrics_summary.json and 5 charts successfully.")


if __name__ == "__main__":
    main()
