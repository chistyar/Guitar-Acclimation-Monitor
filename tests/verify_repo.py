from pathlib import Path
import json
import py_compile
import re
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

REPO_DIR = Path(__file__).resolve().parent.parent

BINARY_EXTS = {".png", ".jpg", ".jpeg", ".xlsx"}
SSID_RE = re.compile(r'\bWIFI_SSID\s*=\s*"([^"]*)"')
PASS_RE = re.compile(r'\bWIFI_PASS\s*=\s*"([^"]*)"')
WIFI_BEGIN_RE = re.compile(r'WiFi\.begin\(\s*"([^"]*)"\s*,\s*"([^"]*)"\s*\)')
# Bounded RFC1918 IPv4 literals so decimal CSV readings cannot false-positive.
RFC1918_RE = re.compile(
    r"(?<![\d.])(?:"
    r"192\.168\.(?:25[0-5]|2[0-4]\d|1?\d\d?)\.(?:25[0-5]|2[0-4]\d|1?\d\d?)|"
    r"10\.(?:25[0-5]|2[0-4]\d|1?\d\d?)\.(?:25[0-5]|2[0-4]\d|1?\d\d?)\.(?:25[0-5]|2[0-4]\d|1?\d\d?)|"
    r"172\.(?:1[6-9]|2\d|3[01])\.(?:25[0-5]|2[0-4]\d|1?\d\d?)\.(?:25[0-5]|2[0-4]\d|1?\d\d?)"
    r")(?![\d.])"
)
LOCAL_PATH_RE = re.compile(r"(?i)(?:[a-z]:[\\/]+[u]sers[\\/]|/[u]sers/)")


def scan_text(label, text, errors):
    for m in SSID_RE.finditer(text):
        if m.group(1) != "YOUR_WIFI_SSID":
            errors.append(f"{label}: non-placeholder WIFI_SSID assignment")
    for m in PASS_RE.finditer(text):
        if m.group(1) != "YOUR_WIFI_PASSWORD":
            errors.append(f"{label}: non-placeholder WIFI_PASS assignment")
    for m in WIFI_BEGIN_RE.finditer(text):
        if m.group(1) != "YOUR_WIFI_SSID" or m.group(2) != "YOUR_WIFI_PASSWORD":
            errors.append(f"{label}: non-placeholder WiFi.begin() credentials")
    if RFC1918_RE.search(text):
        errors.append(f"{label}: private RFC1918 IP literal detected")
    if LOCAL_PATH_RE.search(text):
        errors.append(f"{label}: local user filesystem path detected")


def check_privacy():
    res = subprocess.run(
        ["git", "-C", str(REPO_DIR), "-c", "core.quotePath=false", "ls-files", "-c", "-o", "--exclude-standard"],
        capture_output=True,
        text=True,
        check=True,
    )
    files = [line.strip() for line in res.stdout.splitlines() if line.strip()]
    assert files, "No repository files returned by git ls-files"

    errors = []
    for rel in files:
        path = REPO_DIR / rel
        if not path.is_file():
            continue
        ext = path.suffix.lower()
        if ext == ".xlsx":
            with zipfile.ZipFile(path, "r") as zf:
                for member in zf.namelist():
                    if member.endswith((".xml", ".rels")):
                        xml_text = zf.read(member).decode("utf-8", errors="ignore")
                        scan_text(f"{rel}!{member}", xml_text, errors)
        elif ext not in BINARY_EXTS:
            text = path.read_text(encoding="utf-8", errors="ignore")
            scan_text(rel, text, errors)

    assert not errors, "Privacy scan failed:\n  " + "\n  ".join(errors)
    return f"scanned {len(files)} repo files + xlsx XML entries, 0 leaks"


def magnus_dew_point(temp_c, rh_pct):
    a, b = 17.625, 243.04
    gamma = np.log(rh_pct / 100.0) + (a * temp_c) / (b + temp_c)
    return (b * gamma) / (a - gamma)


def abs_humidity_gm3(temp_c, rh_pct):
    es_hpa = 6.112 * np.exp((17.67 * temp_c) / (temp_c + 243.5))
    return (es_hpa * rh_pct * 2.1674) / (273.15 + temp_c)


def fit_exp_tau(df_slice, p0):
    t_min = (df_slice["ts"] - df_slice["ts"].iloc[0]).dt.total_seconds().to_numpy() / 60.0
    y = df_slice["thermistor_c"].to_numpy()
    popt, _ = curve_fit(lambda t, t_inf, amp, tau: t_inf - amp * np.exp(-t / tau), t_min, y, p0=p0, maxfev=10000)
    return float(popt[2])


def check_data_and_metrics():
    pilot_cols = ["test_id", "sample", "elapsed_s", "thermistor_c", "dht11_c", "diff_c", "humidity_pct"]
    cal_cols = ["Index", "Timestamp", "Elapsed_s", "Thermistor_C", "DHT11_C", "Diff_C", "Humidity_pct"]

    partial_df = pd.read_csv(REPO_DIR / "data/ukulele_01_partial_cycle.csv")
    closed_df = pd.read_csv(REPO_DIR / "data/ukulele_02_closed_cycle.csv")
    open_df = pd.read_csv(REPO_DIR / "data/ukulele_03_open_shock_cycle.csv")
    cal_room = pd.read_csv(REPO_DIR / "Thermistor vs DHT11 test/thermistor_vs_dht11.csv")
    cal_win = pd.read_csv(REPO_DIR / "Thermistor vs DHT11 test/thermistor_vs_dht11_windowsill.csv")

    assert list(partial_df.columns) == pilot_cols and len(partial_df) == 777
    assert list(closed_df.columns) == pilot_cols and len(closed_df) == 7965
    assert list(open_df.columns) == pilot_cols and len(open_df) == 4134
    assert (partial_df["test_id"] == "ukulele_01_partial_cycle").all()
    assert (closed_df["test_id"] == "ukulele_02_closed_cycle").all()
    assert (open_df["test_id"] == "ukulele_03_open_shock_cycle").all()
    assert list(cal_room.columns) == cal_cols and len(cal_room) == 600
    assert list(cal_win.columns) == cal_cols and len(cal_win) == 600

    for df in (partial_df, closed_df, open_df):
        for c in ("elapsed_s", "thermistor_c", "dht11_c", "diff_c", "humidity_pct"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df["dp_c"] = magnus_dew_point(df["dht11_c"], df["humidity_pct"])
        df["ah_gm3"] = abs_humidity_gm3(df["dht11_c"], df["humidity_pct"])
        df["rate_ntc"] = df["thermistor_c"].diff(60)
        df["rate_dht"] = df["dht11_c"].diff(60)

    assert abs(float(partial_df["dht11_c"].min()) - 0.6) <= 0.05
    assert abs(float(partial_df["thermistor_c"].min()) - 12.80) <= 0.02

    summary = json.loads((REPO_DIR / "analysis/metrics_summary.json").read_text(encoding="utf-8"))
    assert summary["datasets"]["ukulele_01_partial_cycle"]["rows"] == 777
    assert summary["datasets"]["ukulele_02_closed_cycle"]["rows"] == 7965
    assert summary["datasets"]["ukulele_03_open_shock_cycle"]["rows"] == 4134
    assert abs(summary["closed_case_cooling"]["min_body_c"] - 6.08) <= 0.02
    assert abs(summary["closed_case_warming"]["tau_min"] - 23.82) <= 0.1
    assert abs(summary["closed_case_warming"]["peak_rate_c_per_min"] - 0.57) <= 0.02
    assert summary["inside_case_control"]["zero_condensation"] is True
    assert abs(summary["inside_case_control"]["max_wood_lag_above_air_c"] - 6.34) <= 0.02
    assert abs(summary["open_immediately_shock"]["tau_min"] - 3.49) <= 0.1
    assert abs(summary["open_immediately_shock"]["peak_body_rate_c_per_min"] - 4.95) <= 0.02
    assert abs(summary["open_immediately_shock"]["peak_air_rate_c_per_min"] - 7.00) <= 0.02
    for df in (cal_room, cal_win):
        for c in ("Thermistor_C", "DHT11_C", "Humidity_pct"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    room_diff = float(cal_room["Thermistor_C"].mean() - cal_room["DHT11_C"].mean())
    win_diff = float(cal_win["Thermistor_C"].mean() - cal_win["DHT11_C"].mean())
    assert abs(summary["thermistor_vs_dht11_calibration"]["room"]["avg_diff_c"] - room_diff) <= 0.01
    assert abs(summary["thermistor_vs_dht11_calibration"]["windowsill"]["avg_diff_c"] - win_diff) <= 0.01

    return "3 clean ukulele CSV schemas, row counts & metrics_summary.json match"


def check_charts_and_assets():
    charts = [
        "charts/01_pilot_full_timeline.png",
        "charts/02_closed_warming_vs_open_shock.png",
        "charts/03_heating_rates_and_tau.png",
        "charts/04_dew_point_and_humidity_control.png",
        "charts/05_thermistor_vs_dht11_calibration.png",
    ]
    for rel in charts:
        p = REPO_DIR / rel
        assert p.is_file() and p.stat().st_size > 10000, f"missing or tiny chart: {rel}"
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", f"invalid PNG header: {rel}"

    photos = [
        "assets/breadboard_rpi_ads7830_dht11.jpg",
        "assets/breadboard_esp32c3_prototype.jpg",
    ]
    for rel in photos:
        p = REPO_DIR / rel
        assert p.is_file() and p.stat().st_size > 10000, f"missing or tiny photo: {rel}"
        assert p.read_bytes()[:3] == b"\xff\xd8\xff", f"invalid JPEG header: {rel}"

    return "5 PNG charts + 2 JPEG breadboard photos verified"


def check_code_and_v2_scope():
    py_files = [
        REPO_DIR / "dashboard/server.py",
        REPO_DIR / "analysis/analyze_and_plot.py",
        REPO_DIR / "Thermistor vs DHT11 test/compare.py",
    ]
    with tempfile.TemporaryDirectory() as td:
        for pf in py_files:
            assert pf.is_file(), f"missing Python file: {pf}"
            py_compile.compile(str(pf), cfile=str(Path(td) / (pf.stem + ".pyc")), doraise=True)

    wifi_ino = (REPO_DIR / "firmware/esp32_wifi_logger/esp32_wifi_logger.ino").read_text(encoding="utf-8")
    for token in ("WIFI_POWER_8_5dBm", '"YOUR_WIFI_SSID"', '"YOUR_WIFI_PASSWORD"', "YOUR_PC_LOCAL_IP", "PIN_NTC = 4", "PIN_DHT = 6", "PIN_LED = 8"):
        assert token in wifi_ino, f"esp32_wifi_logger.ino missing {token}"

    offline_ino = (REPO_DIR / "firmware/esp32_logger/esp32_logger.ino").read_text(encoding="utf-8")
    for token in ("PIN_NTC = 4", "PIN_DHT = 6", "PIN_LED = 8"):
        assert token in offline_ino, f"esp32_logger.ino missing {token}"

    html = (REPO_DIR / "dashboard/index.html").read_text(encoding="utf-8")
    for token in ("/api/data", "/api/batch", "/api/settings", "/api/clear", "/api/csv", "YOUR_PC_LOCAL_IP"):
        assert token in html, f"dashboard/index.html missing {token}"

    v2_h = (REPO_DIR / "firmware/v2_indicator_reference/acclimation_logic.h").read_text(encoding="utf-8")
    for token in ("ntcCelsius", "dewPointCelsius", "evaluateAcclimation", "isfinite", "REASON_SENSOR_ERROR"):
        assert token in v2_h, f"acclimation_logic.h missing {token}"
    assert "void setup(" not in v2_h and "void loop(" not in v2_h, "acclimation_logic.h must remain reference logic only"

    return "py_compile passed, firmware/dashboard contracts intact, v2 scope verified"


def check_docs_and_structure():
    cal_files = [
        "Thermistor vs DHT11 test/README.md",
        "Thermistor vs DHT11 test/compare.py",
        "Thermistor vs DHT11 test/thermistor_vs_dht11.csv",
        "Thermistor vs DHT11 test/thermistor_vs_dht11.xlsx",
        "Thermistor vs DHT11 test/thermistor_vs_dht11_windowsill.csv",
        "Thermistor vs DHT11 test/thermistor_vs_dht11_windowsill.xlsx",
    ]
    for rel in cal_files:
        p = REPO_DIR / rel
        assert p.is_file() and p.stat().st_size > 0, f"missing intact calibration file: {rel}"

    doc_files = [
        "README.md",
        "data/README.md",
        "docs/HARDWARE_AND_WIRING.md",
        "docs/V2_OFFLINE_ARCHITECTURE.md",
        "docs/COMMUNITY_RESEARCH.md",
        "docs/DEVPOST_SUBMISSION.md",
    ]
    texts = {}
    for rel in doc_files:
        p = REPO_DIR / rel
        assert p.is_file() and p.stat().st_size > 50, f"missing or empty doc: {rel}"
        texts[rel] = p.read_text(encoding="utf-8").lower()

    data_readme = texts["data/README.md"]
    for token in ("ukulele_01_partial_cycle", "ukulele_02_closed_cycle", "ukulele_03_open_shock_cycle"):
        assert token in data_readme, f"data/README.md missing '{token}'"

    combined = "\n".join(texts.values())
    required_concepts = [
        ("ukulele pilot label", ("ukulele", "pilot")),
        ("Friday full-size guitar placeholder", ("friday", "guitar")),
        ("BOM documentation", ("bill of materials", "bom")),
        ("Reddit 1ymfx9d research", ("1ymfx9d", "reddit")),
        ("Devpost summary", ("devpost",)),
        ("remaining user checklist", ("checklist", "remaining")),
        ("Thermistor vs DHT11 test explanation", ("thermistor vs dht11 test",)),
        ("hardware caveats", ("wifi_power_8_5dbm", "ws2812b", "deep sleep", "nitro")),
    ]
    for label, keywords in required_concepts:
        for kw in keywords:
            assert kw in combined, f"documentation missing concept '{label}' (keyword: {kw})"

    return "all required docs, calibration folder & key concepts verified"


def main():
    checks = [
        ("1. Privacy & Sanitization Scan", check_privacy),
        ("2. Data & Metric Verification", check_data_and_metrics),
        ("3. Charts & Assets Verification", check_charts_and_assets),
        ("4. Code & v2 Scope Verification", check_code_and_v2_scope),
        ("5. Documentation & Structure Verification", check_docs_and_structure),
    ]
    failed = 0
    for name, fn in checks:
        try:
            detail = fn()
            print(f"[PASS] {name}: {detail}")
        except AssertionError as exc:
            failed += 1
            print(f"[FAIL] {name}: {exc}")
        except Exception as exc:
            failed += 1
            print(f"[FAIL] {name}: {type(exc).__name__}: {exc}")

    if failed:
        print(f"\nVerification finished with {failed} failure(s).")
        sys.exit(1)
    print("\nAll 5 verification checks PASSED.")


if __name__ == "__main__":
    main()
