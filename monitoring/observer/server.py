import json
import shutil
import time
import urllib.request
from pathlib import Path

import psycopg
from http.server import BaseHTTPRequestHandler, HTTPServer

notifications = []
synthetic = {}
samples = []


def metrics():
    start = time.monotonic()
    try:
        with urllib.request.urlopen("http://web:8080/health", timeout=2) as response:
            up = int(response.status == 200)
    except OSError:
        up = 0
    elapsed = time.monotonic() - start
    samples.append(1 - up)
    del samples[:-20]
    disk = shutil.disk_usage("/")
    with open("/proc/meminfo") as handle:
        mem = dict((line.split(":")[0], int(line.split()[1])) for line in handle if ":" in line)
    with open("/proc/uptime") as handle:
        uptime = float(handle.read().split()[0])
    with open("/proc/stat") as handle:
        ticks = [int(x) for x in handle.readline().split()[1:9]]
    previous = getattr(metrics, "ticks", ticks)
    metrics.ticks = ticks
    delta = [a - b for a, b in zip(ticks, previous)]
    cpu = 100 * (1 - (delta[3] + delta[4]) / max(1, sum(delta))) if sum(delta) else 0
    db_start = time.monotonic()
    try:
        with psycopg.connect(host="db", dbname="assets", user="lab_monitor",
                             password=Path("/run/secrets/monitor_password").read_text(),
                             connect_timeout=2, options="-c statement_timeout=2000") as conn:
            conn.execute("SELECT 1").fetchone()
            db_up = 1
    except (OSError, psycopg.Error):
        db_up = 0
    values = {"lab_cpu_percent": cpu,
              "lab_memory_percent": 100 * (1 - mem["MemAvailable"] / mem["MemTotal"]),
              "lab_disk_available_ratio": disk.free / disk.total,
              "lab_disk_available_bytes": disk.free,
              "lab_uptime_seconds": uptime, "lab_http_up": up,
              "lab_http_latency_seconds": elapsed,
              "lab_http_error_ratio": sum(samples) / len(samples),
              "lab_database_up": db_up,
              "lab_database_query_seconds": time.monotonic() - db_start,
              "lab_probe_requests_total": getattr(metrics, "count", 0) + 1}
    for key, value in synthetic.items():
        values["lab_synthetic_" + key] = value
    metrics.count = values["lab_probe_requests_total"]
    with open("/proc/net/dev") as handle:
        rows = [line.split(":")[1].split() for line in handle if ":" in line]
    values["lab_network_receive_bytes_total"] = sum(int(row[0]) for row in rows)
    values["lab_network_transmit_bytes_total"] = sum(int(row[8]) for row in rows)
    return "".join(f"{key} {value}\n" for key, value in values.items()).encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/metrics":
            data = metrics()
        elif self.path == "/notifications":
            data = json.dumps(notifications).encode()
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8"
                         if self.path == "/metrics" else "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        if self.path == "/exercise" and self.client_address[0] == "127.0.0.1" and 0 < size <= 1024:
            payload = json.loads(self.rfile.read(size))
            allowed = {"cpu": 95, "memory": 95, "disk": 0.01, "errors": 0.9, "latency": 2}
            if payload not in ({}, *({key: value} for key, value in allowed.items())):
                self.send_error(400)
                return
            synthetic.clear()
            synthetic.update(payload)
            self.send_response(200)
            self.end_headers()
            return
        if self.path != "/notify" or not 0 < size <= 65536:
            self.send_error(400)
            return
        payload = json.loads(self.rfile.read(size))
        for alert in payload.get("alerts", []):
            notifications.append({"name": alert.get("labels", {}).get("alertname"),
                                  "status": alert.get("status"), "time": time.time(),
                                  "starts_at": alert.get("startsAt"),
                                  "fingerprint": alert.get("fingerprint")})
        del notifications[:-100]
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 9100), Handler).serve_forever()
