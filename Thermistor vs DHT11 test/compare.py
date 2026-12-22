import csv
import math
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
import smbus2

R_FIXED  = 9850.0
R0       = 10000.0
B_VAL    = 3950.0
T0       = 298.15
ADS_ADDR = 0x4B
ADS_CMD  = 0x84

DHT_DIR  = Path("/sys/bus/iio/devices/iio:device0")
COUNT    = int(sys.argv[1]) if len(sys.argv) > 1 else 600
INTERVAL = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
OUT_DIR  = Path(__file__).resolve().parent


def read_thermistor(bus):
    """Read averaged ADS7830 channel A0 voltage and convert it to temperature in Celsius."""
    vals = [bus.read_byte_data(ADS_ADDR, ADS_CMD) for _ in range(10)]
    adc = sum(vals) / len(vals)
    r_ntc = R_FIXED * (adc / (255.0 - adc))
    return 1.0 / (1.0 / T0 + math.log(r_ntc / R0) / B_VAL) - 273.15


def read_dht11():
    """Read temperature (C) and relative humidity (%) from the Linux DHT11 IIO sysfs driver."""
    try:
        t = int((DHT_DIR / "in_temp_input").read_text().strip()) / 1000.0
        h = int((DHT_DIR / "in_humidityrelative_input").read_text().strip()) / 1000.0
        return t, h
    except OSError:
        return None, None


def col_letter(idx):
    """Convert a 1-based column index into an Excel column letter."""
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(65 + rem) + res
    return res


def build_sheet_xml(rows):
    """Serialize table rows into Excel worksheet XML with numeric, text, and formula cells."""
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
        '<sheetData>',
    ]
    for r_idx, row in enumerate(rows, start=1):
        lines.append(f'<row r="{r_idx}">')
        for c_idx, val in enumerate(row, start=1):
            ref = f"{col_letter(c_idx)}{r_idx}"
            if val is None or val == "":
                continue
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                lines.append(f'<c r="{ref}"><v>{val}</v></c>')
            elif isinstance(val, str) and val.startswith("="):
                lines.append(f'<c r="{ref}"><f>{escape(val[1:])}</f></c>')
            else:
                text = escape(str(val))
                lines.append(f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>')
        lines.append('</row>')
    lines.append('</sheetData></worksheet>')
    return "\n".join(lines)


def write_xlsx(path, rows):
    """Write a minimal valid XLSX workbook containing a single worksheet of measurement rows."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Thermistor vs DHT11" sheetId="1" r:id="rId1"/></sheets>'
        '</workbook>'
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/>'
        '</Relationships>'
    )
    sheet_xml = build_sheet_xml(rows)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def main():
    """Collect simultaneous thermistor and DHT11 readings at a fixed interval and export CSV and XLSX files."""
    bus = smbus2.SMBus(1)
    th_vals, dh_vals = [], []
    xlsx_rows = [["Index", "Timestamp", "Elapsed_s", "Thermistor_C", "DHT11_C", "Diff_C", "Humidity_pct"]]
    csv_path = OUT_DIR / "thermistor_vs_dht11.csv"
    xlsx_path = OUT_DIR / "thermistor_vs_dht11.xlsx"

    print(f"{'№':>4} | {'Терм (°C)':>9} | {'DHT11 (°C)':>10} | {'Разница':>8} | {'Влажн.':>7}")
    print("-" * 52)

    t0 = time.monotonic()
    i = 0
    try:
        with open(csv_path, "w", newline="", encoding="utf-8") as cf:
            writer = csv.writer(cf)
            writer.writerow(xlsx_rows[0])
            with ThreadPoolExecutor(max_workers=2) as ex:
                while COUNT == 0 or i < COUNT:
                    wait = (t0 + i * INTERVAL) - time.monotonic()
                    if wait > 0:
                        time.sleep(wait)
                    i += 1
                    f_th = ex.submit(read_thermistor, bus)
                    f_dh = ex.submit(read_dht11)
                    t_th = f_th.result()
                    t_dh, rh = f_dh.result()
                    elapsed = round(time.monotonic() - t0, 2)
                    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    th_vals.append(t_th)

                    if t_dh is not None:
                        dh_vals.append(t_dh)
                        diff = round(t_th - t_dh, 2)
                        row = [i, ts, elapsed, round(t_th, 2), round(t_dh, 1), diff, round(rh, 1)]
                        print(f"{i:4d} | {t_th:9.2f} | {t_dh:10.1f} | {diff:+6.2f}°C | {rh:6.1f}%", flush=True)
                    else:
                        row = [i, ts, elapsed, round(t_th, 2), "ERR", "", ""]
                        print(f"{i:4d} | {t_th:9.2f} | {'ERR':>10} | {'—':>8} | {'—':>7}", flush=True)

                    writer.writerow(row)
                    cf.flush()
                    xlsx_rows.append(row)
    except KeyboardInterrupt:
        pass
    finally:
        bus.close()

    last_data_row = len(xlsx_rows)
    if last_data_row >= 2:
        xlsx_rows.append([
            "AVG",
            "",
            "",
            f"=AVERAGE(D2:D{last_data_row})",
            f"=AVERAGE(E2:E{last_data_row})",
            f"=AVERAGE(F2:F{last_data_row})",
            f"=AVERAGE(G2:G{last_data_row})",
        ])

    write_xlsx(xlsx_path, xlsx_rows)

    print("-" * 52)
    if th_vals and dh_vals:
        avg_th = sum(th_vals) / len(th_vals)
        avg_dh = sum(dh_vals) / len(dh_vals)
        print(f"{'Ср.':>4} | {avg_th:9.2f} | {avg_dh:10.2f} | {avg_th - avg_dh:+6.2f}°C | ({len(dh_vals)}/{len(th_vals)} ok)")
    print(f"Saved: {xlsx_path}")


if __name__ == "__main__":
    main()
