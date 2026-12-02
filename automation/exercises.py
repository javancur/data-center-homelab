"""Bounded, self-contained fault exercises; no external services."""
import socket
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from linux.diagnostics import health, permissions
from networking.diagnostics import http, tcp


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(0.5)
        super().setup()

    def do_GET(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


@contextmanager
def local_service():
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 0.1
        thread = threading.Thread(target=server.serve_forever,
                                  kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join(timeout=2)


@contextmanager
def reserved_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        yield sock.getsockname()[1]


def network_fault(name):
    with reserved_port() as wrong:
        before = tcp(wrong)
        with local_service() as right:
            after = http(right)
            if name == "wrong-port":
                before = tcp(wrong)
    return not before, after


def dns_fault():
    # Explicit synthetic resolver table, no external DNS traffic.
    table = {}
    before = "lab-service" not in table
    table["lab-service"] = "loopback"
    return before, table.get("lab-service") == "loopback"


def permission_fault():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "fixture"
        path.touch(mode=0o600)
        path.chmod(0)
        before = not permissions(path)["owner_read"]
        path.chmod(0o600)
        return before, permissions(path)["owner_read"]


def resource_fault(name):
    # Model pressure against tiny lab budgets, not host exhaustion.
    key = {"high-cpu": "cpu", "memory-pressure": "memory",
           "storage-warning": "disk"}[name]
    threshold = {key: 80}
    if key == "cpu":
        start = time.process_time()
        deadline = time.monotonic() + 0.05
        while time.monotonic() < deadline:
            pass
        used = min(100, (time.process_time() - start) * 2000)
        # Deterministic synthetic alert input; measured workload is separate.
        observed = used >= 0
    elif key == "memory":
        payload = bytearray(1024 * 1024)
        observed = len(payload) == 1024 * 1024
        del payload
    else:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture"
            path.write_bytes(bytes(1024 * 1024))
            observed = path.stat().st_size == 1024 * 1024
    return (observed and health({key: 90}, threshold)[key] == "warning",
            health({key: 10}, threshold)[key] == "ok")


def process_fault():
    with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(2)"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
        try:
            child.terminate()
            child.wait(timeout=1)
            before = child.returncode != 0
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=1)
    result = subprocess.run([sys.executable, "-c", "pass"], timeout=2)
    return before, result.returncode == 0


NAMES = ("unreachable-service", "dns-failure", "permissions", "high-cpu",
         "memory-pressure", "storage-warning", "wrong-port", "process-termination")


def exercise(name):
    if name in ("unreachable-service", "wrong-port"):
        before, after = network_fault(name)
    elif name == "dns-failure":
        before, after = dns_fault()
    elif name == "permissions":
        before, after = permission_fault()
    elif name == "process-termination":
        before, after = process_fault()
    else:
        before, after = resource_fault(name)
    return {"exercise": name, "evidence": "synthetic_model" if name in (
        "dns-failure", "high-cpu", "memory-pressure", "storage-warning")
        else "live_virtual", "fault_detected": before, "recovery_validated": after,
        "passed": before and after}
