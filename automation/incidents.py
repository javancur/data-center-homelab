"""Disposable incident exercises; never operate on the persistent lab."""
import json
import secrets
import socket
import tempfile
import time
from datetime import datetime, timezone

from automation.termination import interruptible_cli
from infrastructure.manage import LabError
from infrastructure.recovery import load, validate
from monitoring.control import Monitor

SCENARIOS = {
    "application": ("app", "ServiceUnavailable", "SEV-2"),
    "database": ("db", "DatabaseUnavailable", "SEV-1"),
    "proxy": ("web", "ServiceUnavailable", "SEV-2"),
    "crash": ("app", "ServiceUnavailable", "SEV-2"),
    "network": ("web", "ServiceUnavailable", "SEV-2"),
    "dns": ("", "", "SEV-3"),
    "cpu": ("cpu", "SyntheticCPU", "SEV-3"),
    "memory": ("memory", "SyntheticMemory", "SEV-3"),
    "disk": ("disk", "SyntheticDisk", "SEV-3"),
    "connection": ("db", "DatabaseUnavailable", "SEV-2"),
    "monitoring": ("observer", "MonitoringTargetFailure", "SEV-2"),
    "restore": ("", "", "SEV-2"),
}
SYNTHETIC = {"cpu": 95, "memory": 95, "disk": 0.01}


# Run inside the observer, which has the pinned psycopg client and database access.
AUTHENTICATION_PROBE = r"""
import re
import psycopg

try:
    with psycopg.connect(host="db", dbname="assets", user="lab_monitor",
                         password="invalid", connect_timeout=2):
        pass
except psycopg.OperationalError as exc:
    # libpq can discard SQLSTATE for errors during connection startup.
    # Match only the pinned lab server's password rejection for this role.
    if exc.sqlstate == "28P01" or (exc.sqlstate is None and re.search(
            r'(?m)^.*\bFATAL:[ \t]+password authentication failed for user "lab_monitor"[ \t]*$',
            str(exc))):
        print("invalid password rejected")
        raise SystemExit(0)
raise SystemExit(1)
"""


def utc():
    return datetime.now(timezone.utc).isoformat()


def classify(name):
    if name not in SCENARIOS:
        raise LabError("unknown incident")
    return SCENARIOS[name][2]


def require(condition, message):
    if not condition:
        raise LabError(message)


def inject(lab, payload):
    lab.run("exec", "-T", "observer", "python", "-c",
            "import sys,urllib.request; urllib.request.urlopen(urllib.request.Request("
            "'http://127.0.0.1:9100/exercise',data=sys.stdin.buffer.read()),timeout=3).close()",
            input_data=json.dumps(payload).encode(), timeout=10)


def notification_occurrences(notifications, alert, status, since):
    occurrences = set()
    for notification in notifications:
        if notification.get("name") != alert or notification.get("status") != status:
            continue
        starts_at = notification.get("starts_at")
        fingerprint = notification.get("fingerprint")
        if not isinstance(starts_at, str) or not isinstance(fingerprint, str) or not fingerprint:
            continue
        try:
            started = datetime.fromisoformat(starts_at)
        except ValueError:
            continue
        if started.tzinfo is not None and started >= since:
            occurrences.add((fingerprint, starts_at))
    return occurrences


def exercise(lab, name):
    require(lab.project != "dch-phase3", "disposable project required")
    severity = classify(name)
    service, alert, _ = SCENARIOS[name]
    report = {"incident": name, "severity": severity, "started_at": utc(),
              "evidence": "synthetic" if name in SYNTHETIC else "isolated",
              "expected": "detect fault and validate recovery",
              "timeline": [{"at_utc": utc(), "event": "exercise started"}],
              "acknowledged_at_utc": None,
              "rto_objective_seconds": None,
              "rpo_objective_seconds": None}
    if name == "restore":
        report["recovery"] = lab.phase5_backup()
        require(report["recovery"]["verification"]["fingerprint_verified"], "restore mismatch")
        saved, manifest = load(lab.state, report["recovery"]["archive"])
        require(validate(saved, manifest), "written backup failed integrity check")
        try:
            validate(saved[:-1], manifest)
        except LabError:
            report["corrupt_archive_rejected"] = True
        else:
            raise LabError("corrupt archive was accepted")
    elif name == "dns":
        result = lab.run("exec", "-T", "observer", "python", "-c",
                         "import socket; socket.getaddrinfo('phase5.invalid',80)",
                         check=False, timeout=10)
        require(result.returncode != 0 and b"gaierror" in result.stderr, "DNS fault not observed")
        lab.run("exec", "-T", "observer", "python", "-c",
                "import socket; socket.getaddrinfo('web',8080)", timeout=10)
        report["observation"] = "invalid DNS name rejected; service name resolves"
        report["evidence"] = "isolated resolver diagnostic"
        report["recovery_seconds"] = None
    elif name == "network":
        started = time.monotonic()
        result = lab.run("exec", "-T", "observer", "python", "-c",
                         "import socket; socket.create_connection(('127.0.0.1', 1), timeout=2)",
                         check=False, timeout=10)
        require(result.returncode != 0 and b"ConnectionRefusedError" in result.stderr,
                "isolated TCP refusal was not observed")
        lab.run("exec", "-T", "observer", "python", "-c",
                "import socket; socket.create_connection(('web', 8080), timeout=2).close()",
                timeout=10)
        report.update(observation="isolated TCP refusal; Compose network connectivity unaffected",
                      detection_seconds=time.monotonic() - started,
                      recovery_seconds=None, evidence="isolated connectivity diagnostic")
    elif name == "connection":
        started = time.monotonic()
        # Deliberately invalid credential, never an actual secret or role change.
        result = lab.run("exec", "-T", "observer", "python", "-",
                         input_data=AUTHENTICATION_PROBE.encode(), check=False, timeout=10)
        require(result.returncode == 0 and result.stdout.strip() == b"invalid password rejected",
                "database credential rejection not observed")
        expression = f"timestamp(lab_database_up == 1) >= {time.time()}"
        require(lab.wait(lambda: bool(lab.query(expression)), 30),
                "fresh independent database monitor success not observed")
        report.update(observation="incorrect credential refused; normal monitor unaffected",
                      detection_seconds=time.monotonic() - started,
                      recovery_seconds=None, evidence="isolated authentication diagnostic")
    else:
        expression = 'ALERTS{alertname="' + alert + '",alertstate="firing"'
        if name == "monitoring":
            expression += ',job="observer"'
        expression += '}'
        require(lab.wait(lambda: not lab.query(expression), 60), "stale alert")
        started = time.monotonic()
        wall = datetime.now(timezone.utc)
        firing = set()

        def firing_received():
            firing.update(notification_occurrences(lab.notifications(), alert, "firing", wall))
            return bool(firing)

        try:
            if name in SYNTHETIC:
                inject(lab, {name: SYNTHETIC[name]})
            elif name == "crash":
                lab.run("kill", "-s", "SIGKILL", service)
                lab.run("stop", service)
            else:
                lab.run("stop", service)
            report["timeline"].append({"at_utc": utc(), "event": "scoped fault injected"})
            require(lab.wait(lambda: bool(lab.query(expression)), 60), "alert not firing")
            report["timeline"].append({"at_utc": utc(), "event": "Prometheus alert firing"})
            report["detection_seconds"] = time.monotonic() - started
            if name != "monitoring":
                require(lab.wait(firing_received, 45), "fresh firing notification missing")
        finally:
            recovery = time.monotonic()
            if name in SYNTHETIC:
                inject(lab, {})
            else:
                lab.run("up", "-d", "--no-deps", "--no-build", service)
        require(lab.wait(lambda: not lab.query(expression) and lab.report()["healthy"]
                         and bool(lab.query("lab_http_up == 1")), 90), "recovery failed")
        if name != "monitoring":
            require(lab.wait(lambda: bool(firing & notification_occurrences(
                lab.notifications(), alert, "resolved", wall)), 45),
                "matching resolved notification missing")
        report["recovery_seconds"] = time.monotonic() - recovery
        report["timeline"].append({"at_utc": utc(), "event": "service and alerts recovered"})
        report["notifications_verified"] = name != "monitoring"
    report["timeline"].append({"at_utc": utc(), "event": "validation completed"})
    report.update(passed=True, observed_result="checks passed", closed_at=utc())
    return report


def run_suite(names):
    names = tuple(names)
    for name in names:
        classify(name)
    reports = []
    # One disposable deployment for the suite avoids redundant builds,
    # while preserving isolation from the persistent lab.
    with tempfile.TemporaryDirectory() as directory:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        lab = Monitor("dch-phase3-" + secrets.token_hex(6), directory, port)
        try:
            lab.up()
            for name in names:
                require(lab.wait(lambda: lab.report()["healthy"]
                                 and bool(lab.query("lab_http_up == 1")), 90),
                        "baseline unhealthy before " + name)
                reports.append(exercise(lab, name))
                if __name__ == "__main__":
                    print(json.dumps(reports[-1]), flush=True)
        finally:
            lab.down(volumes=True)
    return {"results": reports}


def main():
    run_suite(SCENARIOS)


if __name__ == "__main__":
    raise SystemExit(interruptible_cli(main))
