import csv
import json
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

HOST = "0.0.0.0"
PORT = 8080
BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "data.csv"
HTML_PATH = BASE_DIR / "index.html"

lock = threading.Lock()
seen_keys = set()
samples = []
alerts = []

settings = {
    "diff_threshold": 15.0,
    "disconnect_timeout": 45.0,
}

state = {
    "connected": False,
    "ever_connected": False,
    "last_seen_ts": None,
    "last_seen_iso": None,
    "device_ip": None,
    "rssi": None,
    "free_bytes": None,
    "total_bytes": None,
    "pending_remaining": 0,
    "boot_id": None,
    "dht_err_total": 0,
    "last_diff_alert_ts": 0.0,
    "diff_alert_active": False,
}


def add_alert(kind, title, message, value=None):
    now = datetime.now()
    entry = {
        "id": int(time.time() * 1000) + len(alerts),
        "ts": now.strftime("%Y-%m-%d %H:%M:%S"),
        "epoch": time.time(),
        "kind": kind,
        "title": title,
        "message": message,
        "value": value,
    }
    alerts.append(entry)
    if len(alerts) > 200:
        del alerts[:-200]
    print(f"[ALERT][{entry['ts']}] {title}: {message}", flush=True)


def init_csv():
    if not CSV_PATH.exists():
        with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(
                ["timestamp", "boot_id", "sample", "sec", "thermistor_c", "dht11_c", "diff_c", "humidity_pct"]
            )
        return

    with open(CSV_PATH, "r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                bid = int(row["boot_id"])
                sid = int(row["sample"])
                seen_keys.add((bid, sid))
                t_ntc = float(row["thermistor_c"]) if row["thermistor_c"] not in ("", "ERR", "nan") else None
                t_dht = float(row["dht11_c"]) if row["dht11_c"] not in ("", "ERR") else None
                diff = float(row["diff_c"]) if row["diff_c"] not in ("", "ERR") else None
                hum = float(row["humidity_pct"]) if row["humidity_pct"] not in ("", "ERR") else None
                samples.append({
                    "ts": row["timestamp"],
                    "boot_id": bid,
                    "s": sid,
                    "sec": int(row["sec"]),
                    "t_ntc": t_ntc,
                    "t_dht": t_dht,
                    "diff": diff,
                    "h": hum,
                })
            except (KeyError, ValueError):
                continue


def watchdog_loop():
    while True:
        time.sleep(2.0)
        with lock:
            if state["connected"] and state["last_seen_ts"] is not None:
                elapsed = time.time() - state["last_seen_ts"]
                if elapsed > settings["disconnect_timeout"]:
                    state["connected"] = False
                    add_alert(
                        "disconnect",
                        "ESP32 disconnected",
                        f"No data received for {int(elapsed)} s (threshold {int(settings['disconnect_timeout'])} s).",
                    )


def handle_batch(payload):
    """Ingest a JSON batch, deduplicate by (boot_id, sample), and append new rows to CSV."""
    now = datetime.now()
    now_epoch = time.time()
    boot_id = int(payload.get("boot_id", 0))
    batch_items = payload.get("samples", [])
    if not isinstance(batch_items, list):
        raise ValueError("samples must be a list")

    secs = [item.get("sec") for item in batch_items if isinstance(item.get("sec"), (int, float))]
    max_sec = max(secs) if secs else None

    added_rows = []
    max_abs_diff = None
    max_diff_signed = None

    with lock:
        was_connected = state["connected"]
        was_ever = state["ever_connected"]
        state["connected"] = True
        state["ever_connected"] = True
        state["last_seen_ts"] = now_epoch
        state["last_seen_iso"] = now.strftime("%Y-%m-%d %H:%M:%S")
        state["device_ip"] = payload.get("ip")
        state["rssi"] = payload.get("rssi")
        state["free_bytes"] = payload.get("free_bytes")
        state["total_bytes"] = payload.get("total_bytes")
        state["pending_remaining"] = int(payload.get("pending_remaining", 0))
        state["boot_id"] = boot_id

        if not was_connected:
            msg = f"from {state['device_ip']} (RSSI {state['rssi']} dBm)."
            if was_ever:
                add_alert("connect", "ESP32 reconnected", f"Back online {msg}")
            else:
                add_alert("connect", "ESP32 connected", f"Connected {msg}")

        for item in batch_items:
            try:
                sid = int(item["s"])
                sec = int(item["sec"])
            except (KeyError, ValueError, TypeError):
                continue

            item_bid = int(item.get("boot_id", boot_id))
            key = (item_bid, sid)
            if key in seen_keys:
                continue
            seen_keys.add(key)

            t_ntc = item.get("t_ntc")
            t_ntc = round(float(t_ntc), 2) if t_ntc is not None and t_ntc != "ERR" else None

            t_dht = item.get("t_dht")
            if t_dht is not None and t_dht != "ERR":
                t_dht = round(float(t_dht), 1)
            else:
                t_dht = None
                state["dht_err_total"] += 1

            hum = item.get("h")
            hum = round(float(hum), 1) if hum is not None and hum != "ERR" else None
            diff = round(t_ntc - t_dht, 2) if (t_ntc is not None and t_dht is not None) else None

            if max_sec is not None and max_sec >= sec and (max_sec - sec) <= 86400:
                ts_dt = now - timedelta(seconds=(max_sec - sec))
            else:
                ts_dt = now

            rec = {
                "ts": ts_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "boot_id": item_bid,
                "s": sid,
                "sec": sec,
                "t_ntc": t_ntc,
                "t_dht": t_dht,
                "diff": diff,
                "h": hum,
            }
            samples.append(rec)
            added_rows.append(rec)

            if diff is not None and (max_abs_diff is None or abs(diff) > max_abs_diff):
                max_abs_diff = abs(diff)
                max_diff_signed = diff

        if len(samples) > 10000:
            del samples[:-10000]

        if added_rows:
            with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                for r in added_rows:
                    writer.writerow([
                        r["ts"],
                        r["boot_id"],
                        r["s"],
                        r["sec"],
                        "" if r["t_ntc"] is None else r["t_ntc"],
                        "ERR" if r["t_dht"] is None else r["t_dht"],
                        "" if r["diff"] is None else r["diff"],
                        "ERR" if r["h"] is None else r["h"],
                    ])

        thr = settings["diff_threshold"]
        if max_abs_diff is not None:
            if max_abs_diff > thr:
                if (not state["diff_alert_active"]) or (now_epoch - state["last_diff_alert_ts"] > 60.0):
                    state["diff_alert_active"] = True
                    state["last_diff_alert_ts"] = now_epoch
                    add_alert(
                        "temp_diff",
                        "High temperature difference",
                        f"|Thermistor - DHT11| = {max_abs_diff:.2f} C ({max_diff_signed:+.2f} C), limit {thr:.1f} C.",
                        value=round(max_abs_diff, 2),
                    )
            elif state["diff_alert_active"]:
                state["diff_alert_active"] = False
                add_alert(
                    "info",
                    "Temperature difference normal",
                    f"Difference returned below {thr:.1f} C ({max_abs_diff:.2f} C).",
                    value=round(max_abs_diff, 2),
                )

    print(
        f"[BATCH] +{len(added_rows)}/{len(batch_items)} rows | boot={boot_id} | ip={payload.get('ip')} "
        f"| rssi={payload.get('rssi')} | pending={payload.get('pending_remaining', 0)}",
        flush=True,
    )
    return {"ok": True, "added": len(added_rows), "received": len(batch_items)}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send_json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            body = HTML_PATH.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/data":
            with lock:
                age = round(time.time() - state["last_seen_ts"], 1) if state["last_seen_ts"] else None
                data = {
                    "state": {**state, "last_seen_age_s": age},
                    "settings": dict(settings),
                    "total_samples": len(samples),
                    "latest": samples[-1] if samples else None,
                    "samples": samples[-1200:],
                    "alerts": list(reversed(alerts[-50:])),
                }
            self._send_json(200, data)
        elif path == "/api/csv":
            body = CSV_PATH.read_bytes() if CSV_PATH.exists() else b""
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="esp32_data.csv"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            self._send_json(400, {"error": f"invalid json: {exc}"})
            return

        if path == "/api/batch":
            try:
                self._send_json(200, handle_batch(payload))
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/settings":
            with lock:
                if "diff_threshold" in payload:
                    settings["diff_threshold"] = max(0.5, float(payload["diff_threshold"]))
                if "disconnect_timeout" in payload:
                    settings["disconnect_timeout"] = max(10.0, float(payload["disconnect_timeout"]))
                res = dict(settings)
            self._send_json(200, {"ok": True, "settings": res})
        elif path == "/api/clear":
            with lock:
                samples.clear()
                seen_keys.clear()
                alerts.clear()
                state["dht_err_total"] = 0
                state["diff_alert_active"] = False
                with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
                    csv.writer(f).writerow(
                        ["timestamp", "boot_id", "sample", "sec", "thermistor_c", "dht11_c", "diff_c", "humidity_pct"]
                    )
            self._send_json(200, {"ok": True})
        else:
            self._send_json(404, {"error": "not found"})


def main():
    init_csv()
    threading.Thread(target=watchdog_loop, daemon=True).start()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"ESP32 Monitor listening on http://{HOST}:{PORT} (open http://localhost:{PORT})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()