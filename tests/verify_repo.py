from pathlib import Path
from urllib.parse import unquote
import json
import py_compile
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

REPO_DIR = Path(__file__).resolve().parent.parent

BINARY_EXTS = {".png", ".jpg", ".jpeg", ".xlsx", ".fzz"}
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
LOCAL_PATH_RE = re.compile(r"(?i)(?:[a-z]:[\\/]+[u]sers[\\/]|/[u]sers/|\biarik\b)")

WE_OUR_RE = re.compile(r"\b(we|our|ours|ourselves|us|team)\b", re.I)
DASH_RE = re.compile(r"[\u2014\u2013]")
ISO_DATE_RE = re.compile(r"\b202\d[-/]\d{2}[-/]\d{2}\b")
CLOCK_TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")
WEEKDAY_RE = re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I)
MONTH_RE = re.compile(
    r"\b(january|february|march|april|may|june|july|august|september|october|november|december|"
    r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\b",
    re.I,
)
BANNED_WORDS_RE = re.compile(r"(?:\boffline\b|\bstandalone\b|\blow[- ]cost\b|\bbare electronics\b|\$\d+)", re.I)
BOOT_RE = re.compile(r"(?:\bboot_id\b|\bboot\s+\d+\b)", re.I)
THERMISTOR_TYPO_RE = re.compile(r"\b(thermsitor|termistor|thermister)\b", re.I)
MD_LINK_RE = re.compile(r"(!?\[([^\]]*)\])\(([^)]+)\)")
REDDIT_URL = "https://www.reddit.com/r/AcousticGuitar/comments/1ymfx9d/comment/19u9ltd39ptpf/"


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
        errors.append(f"{label}: local user filesystem path or username detected")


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
    fzz_entries = 0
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
        elif ext == ".fzz":
            with zipfile.ZipFile(path, "r") as zf:
                for member in zf.namelist():
                    if member.endswith((".fz", ".fzp", ".svg", ".xml")):
                        fzz_entries += 1
                        xml_text = zf.read(member).decode("utf-8", errors="ignore")
                        scan_text(f"{rel}!{member}", xml_text, errors)
        elif ext not in BINARY_EXTS:
            text = path.read_text(encoding="utf-8", errors="ignore")
            scan_text(rel, text, errors)

    assert not errors, "Privacy scan failed:\n  " + "\n  ".join(errors)
    return f"scanned {len(files)} repo files + xlsx XML + {fzz_entries} fzz XML entries, 0 leaks"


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
    guitar_closed_df = pd.read_csv(REPO_DIR / "data/guitar_01_closed_cycle.csv")
    guitar_open_df = pd.read_csv(REPO_DIR / "data/guitar_02_open_shock_cycle.csv")
    cal_room = pd.read_csv(REPO_DIR / "Thermistor vs DHT11 test/thermistor_vs_dht11.csv")
    cal_win = pd.read_csv(REPO_DIR / "Thermistor vs DHT11 test/thermistor_vs_dht11_windowsill.csv")

    assert list(partial_df.columns) == pilot_cols and len(partial_df) == 777
    assert list(closed_df.columns) == pilot_cols and len(closed_df) == 7965
    assert list(open_df.columns) == pilot_cols and len(open_df) == 4134
    assert list(guitar_closed_df.columns) == pilot_cols and len(guitar_closed_df) == 9347
    assert list(guitar_open_df.columns) == pilot_cols and len(guitar_open_df) == 6126
    assert (partial_df["test_id"] == "ukulele_01_partial_cycle").all()
    assert (closed_df["test_id"] == "ukulele_02_closed_cycle").all()
    assert (open_df["test_id"] == "ukulele_03_open_shock_cycle").all()
    assert (guitar_closed_df["test_id"] == "guitar_01_closed_cycle").all()
    assert (guitar_open_df["test_id"] == "guitar_02_open_shock_cycle").all()
    assert list(cal_room.columns) == cal_cols and len(cal_room) == 600
    assert list(cal_win.columns) == cal_cols and len(cal_win) == 600

    for df in (partial_df, closed_df, open_df, guitar_closed_df, guitar_open_df):
        for c in ("elapsed_s", "thermistor_c", "dht11_c", "diff_c", "humidity_pct"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df["dp_c"] = magnus_dew_point(df["dht11_c"], df["humidity_pct"])
        df["ah_gm3"] = abs_humidity_gm3(df["dht11_c"], df["humidity_pct"])
        df["rate_ntc"] = df["thermistor_c"].diff(60)
        df["rate_dht"] = df["dht11_c"].diff(60)

    assert abs(float(partial_df["dht11_c"].min()) - 0.6) <= 0.05
    assert abs(float(partial_df["thermistor_c"].min()) - 12.80) <= 0.02
    assert abs(float(guitar_closed_df["thermistor_c"].min()) - 13.37) <= 0.02
    assert abs(float(guitar_open_df[guitar_open_df["elapsed_s"] >= 4266]["thermistor_c"].iloc[0]) - 14.23) <= 0.02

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

    guitar = json.loads((REPO_DIR / "analysis/guitar_metrics.json").read_text(encoding="utf-8"))
    assert guitar["rows"] == 9347
    assert guitar["open_shock_run"]["rows"] == 6126
    assert abs(guitar["closed_cooling"]["tau_min"] - 30.33) <= 0.05
    assert abs(guitar["open_shock_run"]["closed_cooling"]["tau_min"] - 27.99) <= 0.05
    assert abs(guitar["closed_warming"]["tau_free_min"] - 25.19) <= 0.05
    assert abs(guitar["open_shock_run"]["open_warming"]["tau_free_min"] - 6.87) <= 0.05
    assert abs(guitar["closed_warming"]["peak_body_rate_c_per_min"] - 0.49) <= 0.02
    assert abs(guitar["open_shock_run"]["open_warming"]["peak_body_rate_c_per_min"] - 1.89) <= 0.02
    assert abs(guitar["closed_warming"]["min_dew_margin_c"] - 6.16) <= 0.05
    assert abs(guitar["open_shock_run"]["open_warming"]["min_dew_margin_c"] - 6.95) <= 0.05
    assert abs(guitar["comparison"]["guitar_tau_speedup_free"] - 3.7) <= 0.1
    assert abs(guitar["comparison"]["guitar_rate_ratio_open_vs_closed"] - 3.9) <= 0.1

    for df in (cal_room, cal_win):
        for c in ("Thermistor_C", "DHT11_C", "Humidity_pct"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    room_diff = float(cal_room["Thermistor_C"].mean() - cal_room["DHT11_C"].mean())
    win_diff = float(cal_win["Thermistor_C"].mean() - cal_win["DHT11_C"].mean())
    assert abs(summary["thermistor_vs_dht11_calibration"]["room"]["avg_diff_c"] - room_diff) <= 0.01
    assert abs(summary["thermistor_vs_dht11_calibration"]["windowsill"]["avg_diff_c"] - win_diff) <= 0.01

    return "5 clean ukulele + guitar CSV schemas, row counts, metrics_summary.json & guitar_metrics.json match"


def check_charts_and_assets():
    pngs = [
        "charts/01_pilot_full_timeline.png",
        "charts/02_closed_warming_vs_open_shock.png",
        "charts/03_heating_rates_and_tau.png",
        "charts/04_dew_point_and_humidity_control.png",
        "charts/05_thermistor_vs_dht11_calibration.png",
        "charts/fig6_guitar_closed_vs_ukulele.png",
        "charts/fig7_guitar_closed_vs_open.png",
        "assets/pcb_v2_top_preview.png",
    ]
    for rel in pngs:
        p = REPO_DIR / rel
        assert p.is_file() and p.stat().st_size > 10000, f"missing or tiny PNG: {rel}"
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", f"invalid PNG header: {rel}"

    photos = [
        "assets/breadboard_rpi_ads7830_dht11.jpg",
        "assets/breadboard_esp32c3_prototype.jpg",
    ]
    for rel in photos:
        p = REPO_DIR / rel
        assert p.is_file() and p.stat().st_size > 10000, f"missing or tiny photo: {rel}"
        assert p.read_bytes()[:3] == b"\xff\xd8\xff", f"invalid JPEG header: {rel}"

    fzz_path = REPO_DIR / "assets/GuitarAcclimator.fzz"
    assert fzz_path.is_file(), "missing assets/GuitarAcclimator.fzz"
    with zipfile.ZipFile(fzz_path, "r") as zf:
        assert "WoodTemp.fz" in zf.namelist(), "WoodTemp.fz missing inside GuitarAcclimator.fzz"
        ET.fromstring(zf.read("WoodTemp.fz").decode("utf-8"))

    kicad_files = [
        "hardware/kicad/Guitar case.kicad_pcb",
        "hardware/kicad/Guitar case.kicad_sch",
        "hardware/kicad/Guitar case.kicad_pro",
        "hardware/kicad/Guitar case.csv",
    ]
    for rel in kicad_files:
        p = REPO_DIR / rel
        assert p.is_file() and p.stat().st_size > 0, f"missing KiCad file: {rel}"
    sch_text = (REPO_DIR / "hardware/kicad/Guitar case.kicad_sch").read_text(encoding="utf-8")
    assert '(date "")' in sch_text, "Guitar case.kicad_sch must have cleared (date \"\")"

    return "7 PNG charts + PCB preview + 2 JPEG diagrams + sanitized .fzz + 4 KiCad files verified"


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

    local_ino = (REPO_DIR / "firmware/esp32_logger/esp32_logger.ino").read_text(encoding="utf-8")
    for token in ("PIN_NTC = 4", "PIN_DHT = 6", "PIN_LED = 8", "ESP32-C3 LOCAL LOGGER READY"):
        assert token in local_ino, f"esp32_logger.ino missing {token}"
    assert "offline" not in local_ino.lower(), "esp32_logger.ino must not use banned word offline"

    server_py = (REPO_DIR / "dashboard/server.py").read_text(encoding="utf-8")
    assert "disconnect_timeout" in server_py, "dashboard/server.py missing disconnect_timeout"
    assert "offline" not in server_py.lower(), "dashboard/server.py must not use banned word offline"

    html = (REPO_DIR / "dashboard/index.html").read_text(encoding="utf-8")
    for token in ("/api/data", "/api/batch", "/api/settings", "/api/clear", "/api/csv", "YOUR_PC_LOCAL_IP", "disconnect_timeout", "Disconnect timeout"):
        assert token in html, f"dashboard/index.html missing {token}"
    assert "offline" not in html.lower(), "dashboard/index.html must not use banned word offline"

    v2_h = (REPO_DIR / "firmware/v2_indicator_reference/acclimation_logic.h").read_text(encoding="utf-8")
    for token in ("ntcCelsius", "dewPointCelsius", "evaluateAcclimation", "isfinite", "REASON_SENSOR_ERROR", "ATtiny1616"):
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
        "docs/APPARATUS.md",
        "docs/HARDWARE_AND_WIRING.md",
        "docs/V2_ARCHITECTURE.md",
        "docs/COMMUNITY_RESEARCH.md",
        "docs/DEVPOST_SUBMISSION.md",
        "Thermistor vs DHT11 test/README.md",
    ]
    texts = {}
    lint_errors = []
    for rel in doc_files:
        p = REPO_DIR / rel
        assert p.is_file() and p.stat().st_size > 50, f"missing or empty doc: {rel}"
        raw = p.read_text(encoding="utf-8")
        texts[rel] = raw.lower()

        if WE_OUR_RE.search(raw):
            lint_errors.append(f"{rel}: solo-voice violation ({WE_OUR_RE.search(raw).group(0)})")
        if DASH_RE.search(raw):
            lint_errors.append(f"{rel}: em-dash or en-dash detected")
        if ISO_DATE_RE.search(raw):
            lint_errors.append(f"{rel}: ISO date detected")
        if CLOCK_TIME_RE.search(raw):
            lint_errors.append(f"{rel}: clock time detected")
        if WEEKDAY_RE.search(raw):
            lint_errors.append(f"{rel}: weekday detected ({WEEKDAY_RE.search(raw).group(0)})")
        for m in MONTH_RE.finditer(raw):
            if m.group(0) == "may":
                continue
            lint_errors.append(f"{rel}: month token detected ({m.group(0)})")
        if BANNED_WORDS_RE.search(raw):
            lint_errors.append(f"{rel}: banned word/price detected ({BANNED_WORDS_RE.search(raw).group(0)})")
        if BOOT_RE.search(raw):
            lint_errors.append(f"{rel}: raw boot_id/boot number detected")
        if THERMISTOR_TYPO_RE.search(raw):
            lint_errors.append(f"{rel}: thermistor spelling typo ({THERMISTOR_TYPO_RE.search(raw).group(0)})")

        stripped_urls = raw.replace(REDDIT_URL, "")
        if "1ymfx9d" in stripped_urls:
            lint_errors.append(f"{rel}: raw 1ymfx9d outside clean Reddit URL")
        visible_reddit = len(re.findall(r"r/AcousticGuitar", stripped_urls, re.I))
        if visible_reddit > 1:
            lint_errors.append(f"{rel}: r/AcousticGuitar mentioned {visible_reddit} times (max 1)")

        for m in MD_LINK_RE.finditer(raw):
            full_label, disp, target = m.group(1), m.group(2), m.group(3)
            if not full_label.startswith("![") and ("/" in disp or "\\" in disp) and "r/AcousticGuitar" not in disp:
                lint_errors.append(f"{rel}: path prefix in markdown link label: {full_label}")
            if not target.startswith(("http://", "https://", "#")):
                clean_target = unquote(target.split("#")[0])
                resolved = (p.parent / clean_target).resolve()
                if not resolved.exists():
                    lint_errors.append(f"{rel}: broken local link {target}")

    assert not lint_errors, "R2 doc lint failed:\n  " + "\n  ".join(lint_errors)

    data_readme = texts["data/README.md"]
    for token in (
        "ukulele_01_partial_cycle",
        "ukulele_02_closed_cycle",
        "ukulele_03_open_shock_cycle",
        "guitar_01_closed_cycle",
        "guitar_02_open_shock_cycle",
    ):
        assert token in data_readme, f"data/README.md missing '{token}'"

    for ai_doc in ("README.md", "docs/DEVPOST_SUBMISSION.md"):
        doc_l = texts[ai_doc]
        for kw in ("antigravity", "gemini", "claude", "coding", "data analysis", "video", "review"):
            assert kw in doc_l, f"{ai_doc} missing AI-tools disclosure keyword '{kw}'"

    combined = "\n".join(texts.values())
    required_concepts = [
        ("Stage 3 guitar datasets", ("guitar_01_closed_cycle", "guitar_02_open_shock_cycle")),
        ("BOM documentation", ("bill of materials", "bom")),
        ("Reddit research", ("1ymfx9d", "reddit")),
        ("Devpost summary", ("devpost",)),
        ("remaining user checklist", ("checklist", "remaining")),
        ("Thermistor vs DHT11 test explanation", ("thermistor vs dht11 test",)),
        ("hardware caveats", ("wifi_power_8_5dbm", "ws2812b", "deep sleep", "nitro")),
        ("KiCad v2 PCB draft", ("attiny1616", "hdc2080")),
    ]
    for label, keywords in required_concepts:
        for kw in keywords:
            assert kw in combined, f"documentation missing concept '{label}' (keyword: {kw})"

    return "all 8 docs, R2 lint, R3 AI disclosure, calibration & Stage 3 concepts verified"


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
