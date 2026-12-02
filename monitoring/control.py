import json
import time
import os
import secrets
import socket
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from infrastructure.manage import Lab, LabError

ROOT = Path(__file__).resolve().parent


class Monitor(Lab):
    def setup(self):
        super().setup()
        path = self.state / "grafana_password"
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            return
        with os.fdopen(fd, "w") as handle:
            handle.write(secrets.token_hex(32))
            os.fchmod(handle.fileno(), 0o444)

    def run(self, *args, input_data=None, timeout=120, check=True):
        env = dict(os.environ, LAB_SECRET_FILE=str(self.state / "password"),
                   LAB_APP_SECRET_FILE=str(self.state / "app_password"),
                   GRAFANA_SECRET_FILE=str(self.state / "grafana_password"),
                   LAB_PORT=str(self.port), PROM_PORT=str(self.port + 1),
                   GRAFANA_PORT=str(self.port + 2))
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

    def report(self):
        checks = {}
        for name, port, path in (("prometheus", self.port + 1, "/-/ready"),
                                 ("grafana", self.port + 2, "/api/health")):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=3) as response:
                    checks[name] = response.status == 200
            except OSError:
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
            def query(expression):
                from urllib.parse import urlencode
                url = f"http://127.0.0.1:{port + 1}/api/v1/query?" + urlencode({"query": expression})
                with urllib.request.urlopen(url, timeout=3) as response:
                    return json.load(response)["data"]["result"]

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
            detection = time.monotonic() - started
            started = time.monotonic()
            lab.run("start", "app")
            if not lab.wait(lambda: bool(query('lab_http_up == 1')) and not query(
                    'ALERTS{alertname="ServiceUnavailable",alertstate="firing"}'), 60):
                raise LabError("outage alert did not resolve")
            print(json.dumps({"health": lab.report(), "detection_seconds": detection,
                              "recovery_seconds": time.monotonic() - started}))
        finally:
            lab.down(volumes=True)


if __name__ == "__main__":
    integration()
