import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import psycopg


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def do_GET(self):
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
