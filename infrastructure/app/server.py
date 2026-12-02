import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import psycopg


COUNTERS = {"requests": 0, "errors": 0, "duration": 0.0}


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def do_GET(self):
        if self.path == "/metrics":
            body = (f'lab_app_requests_total {COUNTERS["requests"]}\n'
                    f'lab_app_errors_total {COUNTERS["errors"]}\n'
                    f'lab_app_request_duration_seconds_sum {COUNTERS["duration"]}\n'
                    f'lab_app_request_duration_seconds_count {COUNTERS["requests"]}\n').encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.end_headers()
            self.wfile.write(body)
            return
        start = time.monotonic()
        self.status_code = 500
        try:
            self.handle_request()
        finally:
            COUNTERS["requests"] += 1
            COUNTERS["errors"] += int(self.status_code >= 400)
            COUNTERS["duration"] += time.monotonic() - start

    def send_response(self, code, message=None):
        self.status_code = code
        super().send_response(code, message)

    def handle_request(self):
        if self.path not in ("/", "/health", "/assets"):
            self.send_error(404)
            return
        try:
            with psycopg.connect(host="db", dbname="assets", user="lab_reader",
                                 password=Path("/run/secrets/app_password").read_text().strip(),
                                 connect_timeout=2, options="-c statement_timeout=2000 -c default_transaction_read_only=on") as conn:
                count = conn.execute("SELECT count(*) FROM asset").fetchone()[0]
            status, data = 200, {"healthy": True, "synthetic_asset_count": count}
        except (OSError, psycopg.Error):
            status, data = 503, {"healthy": False}
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
