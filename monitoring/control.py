import base64
import json
import time
import os
import secrets
import stat
import re
import socket
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

from infrastructure.manage import Lab, LabError

ROOT = Path(__file__).resolve().parent


def monitoring_role_sql(password):
    """Create/update only the dedicated non-privileged monitoring login."""
    if not re.fullmatch(r"[a-f0-9]{64}", password):
        raise LabError("invalid monitoring credential")
    return (
        "DO $monitor_role$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'lab_monitor') THEN "
        "CREATE ROLE lab_monitor LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION; "
        "END IF; END $monitor_role$;\n"
        "ALTER ROLE lab_monitor WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION "
        "PASSWORD '" + password + "';\n"
        "ALTER ROLE lab_monitor SET default_transaction_read_only = on;\n"
    )


class Monitor(Lab):
    def setup(self):
        super().setup()
        for name in ("grafana_password", "monitor_password"):
            path = self.state / name
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            except FileExistsError:
                pass
            else:
                with os.fdopen(fd, "w") as handle:
                    handle.write(secrets.token_hex(32))
                    os.fchmod(handle.fileno(), 0o444)
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd) as handle:
                info = os.fstat(handle.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                        or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o444
                        or not re.fullmatch(r"[a-f0-9]{64}", handle.read(65))):
                    raise LabError("invalid monitoring secret")

    def ports(self):
        return (19090, 13000) if self.project == "dch-phase3" else (self.port + 1, self.port + 2)

    def up(self):
        self.setup()
        self.run("up", "-d", "--build", "--wait", "db", "app", "web", timeout=300)
        password = (self.state / "monitor_password").read_text()
        sql = monitoring_role_sql(password)
        self.run("exec", "-T", "db", "psql", "-X", "-v", "ON_ERROR_STOP=1",
                 "-U", "lab", "-d", "assets", input_data=sql.encode())
        self.run("up", "-d", "--build", "--wait", "--wait-timeout", "120", timeout=300)

    def ci_diagnostics(self, output):
        for name in ("grafana_password", "monitor_password"):
            path = self.state / name
            if path.is_file() and not path.is_symlink():
                value = path.read_bytes()
                if value:
                    output = output.replace(value, b"[redacted]")
        super().ci_diagnostics(output)

    def run(self, *args, input_data=None, timeout=120, check=True):
        env = dict(os.environ, LAB_SECRET_FILE=str(self.state / "password"),
                   LAB_APP_SECRET_FILE=str(self.state / "app_password"),
                   GRAFANA_SECRET_FILE=str(self.state / "grafana_password"),
                   MONITOR_SECRET_FILE=str(self.state / "monitor_password"),
                   LAB_PORT=str(self.port), PROM_PORT=str(self.ports()[0]),
                   GRAFANA_PORT=str(self.ports()[1]))
        command = ["docker", "compose", "-p", self.project,
                   "-f", str(ROOT.parent / "infrastructure/compose.yaml"),
                   "-f", str(ROOT / "compose.yaml"), *args]
        try:
            result = subprocess.run(command, env=env, input=input_data,
                                    capture_output=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LabError("monitoring Docker unavailable or timed out") from exc
        if check and result.returncode:
            self.ci_diagnostics(result.stderr)
            raise LabError("monitoring operation failed: " + args[0])
        return result

    def query(self, expression):
        url = f"http://127.0.0.1:{self.ports()[0]}/api/v1/query?" + urlencode({"query": expression})
        with urllib.request.urlopen(url, timeout=3) as response:
            return json.load(response)["data"]["result"]

    def notifications(self):
        result = self.run("exec", "-T", "observer", "python", "-c",
                          "import urllib.request; print(urllib.request.urlopen('http://localhost:9100/notifications', timeout=3).read().decode())", timeout=10)
        return json.loads(result.stdout)

    def report(self):
        checks = {}
        for name, port, path in (("prometheus", self.ports()[0], "/-/ready"),
                                 ("grafana", self.ports()[1], "/api/health")):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=3) as response:
                    checks[name] = response.status == 200
            except OSError:
                checks[name] = False
        for name, expression in (("observer", 'up{job="observer"} == 1'),
                                 ("alertmanager", 'up{job="alertmanager"} == 1'),
                                 ("application", 'up{job="application"} == 1'),
                                 ("database", "lab_database_up == 1")):
            try:
                checks[name] = bool(self.query(expression))
            except (OSError, ValueError, KeyError):
                checks[name] = False
        return {"healthy": all(checks.values()), "services": checks}

    def validate(self):
        self.run("run", "--rm", "--no-deps", "--entrypoint", "promtool",
                 "prometheus", "check", "config", "/etc/prometheus/prometheus.yml")
        self.run("run", "--rm", "--no-deps", "--entrypoint", "promtool",
                 "prometheus", "check", "rules", "/etc/prometheus/rules.yml")


def action(name):
    lab = Monitor()
    if name == "start":
        lab.up()
    elif name == "stop":
        lab.run("stop", "prometheus", "grafana", "alertmanager", "observer")
        return {"stopped": True}, 0
    elif name == "resources":
        return {"resources": lab.resources(), "service_health": lab.status()}, 0
    elif name == "validate":
        lab.setup()
        lab.validate()
        return {"validated": True}, 0
    report = lab.report()
    return report, 0 if report["healthy"] else 1


def integration():
    with tempfile.TemporaryDirectory() as directory:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        lab = Monitor("dch-phase3-" + secrets.token_hex(6), directory, port)
        try:
            lab.setup()
            lab.validate()
            lab.up()
            if not lab.wait(lambda: lab.report()["healthy"], 90):
                raise LabError("monitoring readiness failed")
            query = lab.query
            token = base64.b64encode(("admin:" + (lab.state / "grafana_password").read_text()).encode()).decode()
            request = urllib.request.Request(f"http://127.0.0.1:{lab.ports()[1]}/api/search?type=dash-db",
                                             headers={"Authorization": "Basic " + token})
            with urllib.request.urlopen(request, timeout=5) as response:
                dashboards = {item["uid"] for item in json.load(response)}
            if not {"overview", "linux", "app", "database", "incident"} <= dashboards:
                raise LabError("dashboard provisioning failed")

            if not lab.wait(lambda: bool(query('lab_http_up == 1')), 60):
                with urllib.request.urlopen(
                        f"http://127.0.0.1:{port + 1}/api/v1/targets", timeout=3) as response:
                    targets = json.load(response)["data"]["activeTargets"]
                for target in targets:
                    if target.get("labels", {}).get("job") == "observer":
                        lab.ci_diagnostics(json.dumps({
                            "health": target.get("health"),
                            "lastError": target.get("lastError")}).encode())
                result = lab.run("logs", "--no-color", "--tail", "30", "observer", check=False)
                lab.ci_diagnostics(result.stdout + result.stderr)
                raise LabError("observer scrape failed")
            started = time.monotonic()
            lab.run("stop", "app")
            if not lab.wait(lambda: bool(query('ALERTS{alertname="ServiceUnavailable",alertstate="firing"}')), 60):
                raise LabError("outage alert did not fire")
            if not lab.wait(lambda: any(n["name"] == "ServiceUnavailable" and n["status"] == "firing"
                                        for n in lab.notifications()), 45):
                raise LabError("firing notification missing")
            detection = time.monotonic() - started
            started = time.monotonic()
            lab.run("up", "-d", "--no-deps", "--no-build", "app")
            if not lab.wait(lambda: bool(query('lab_http_up == 1')) and not query(
                    'ALERTS{alertname="ServiceUnavailable",alertstate="firing"}'), 60):
                raise LabError("outage alert did not resolve")
            if not lab.wait(lambda: any(n["name"] == "ServiceUnavailable" and n["status"] == "resolved"
                                        for n in lab.notifications()), 45):
                raise LabError("resolved notification missing")
            results = {"application-outage": {"detection_seconds": detection,
                       "recovery_seconds": time.monotonic() - started},
                       "alert-notification-resolution": {"verified": True}}
            for service, alert in (("db", "DatabaseUnavailable"), ("observer", "MonitoringTargetFailure")):
                started = time.monotonic()
                lab.run("stop", service)
                expression = 'ALERTS{alertname="' + alert + '",alertstate="firing"}'
                if not lab.wait(lambda: bool(query(expression)), 60):
                    raise LabError(alert + " did not fire")
                detected = time.monotonic() - started
                started = time.monotonic()
                lab.run("up", "-d", "--no-deps", "--no-build", service)
                if not lab.wait(lambda: not query(expression) and lab.report()["healthy"], 90):
                    raise LabError(alert + " did not recover")
                results[alert] = {"detection_seconds": detected,
                                  "recovery_seconds": time.monotonic() - started}
            def inject(payload):
                lab.run("exec", "-T", "observer", "python", "-c",
                        "import sys,urllib.request; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:9100/exercise', data=sys.stdin.buffer.read()), timeout=3).close()",
                        input_data=json.dumps(payload).encode(), timeout=10)

            for key, value, alert in (("cpu", 95, "SyntheticCPU"), ("memory", 95, "SyntheticMemory"),
                                      ("disk", 0.01, "SyntheticDisk"), ("errors", 0.9, "SyntheticErrors"),
                                      ("latency", 2, "SyntheticLatency")):
                expression = 'ALERTS{alertname="' + alert + '",alertstate="firing"}'
                started = time.monotonic()
                try:
                    inject({key: value})
                    if not lab.wait(lambda: bool(query(expression)), 45):
                        raise LabError(alert + " did not fire")
                    detected = time.monotonic() - started
                finally:
                    inject({})
                started = time.monotonic()
                if not lab.wait(lambda: not query(expression), 45):
                    raise LabError(alert + " did not resolve")
                results[alert] = {"evidence": "synthetic", "detection_seconds": detected,
                                  "recovery_seconds": time.monotonic() - started}
            print(json.dumps({"health": lab.report(), "exercises": results}))
        except Exception:
            for args in (("ps", "-a"), ("logs", "--no-color", "--tail", "20")):
                try:
                    result = lab.run(*args, check=False, timeout=10)
                    lab.ci_diagnostics(result.stdout + result.stderr)
                except LabError:
                    pass
            raise
        finally:
            lab.down(volumes=True)


if __name__ == "__main__":
    integration()
