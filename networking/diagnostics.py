"""Loopback-only connectivity probes; no addresses or exception text emitted."""
from http import client as http_client
import socket
import subprocess
import sys

from linux.inventory import collect


def dns():
    # NSS lookup of localhost only, bounded in a child process.
    try:
        result = subprocess.run([sys.executable, "-c",
                                 "import socket; socket.getaddrinfo('localhost', None)"],
                                capture_output=True, timeout=2)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def tcp(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def http(port):
    conn = http_client.HTTPConnection("127.0.0.1", port, timeout=0.5)
    try:
        conn.request("GET", "/")
        return conn.getresponse().status == 200
    except (OSError, http_client.HTTPException):
        return False
    finally:
        conn.close()


def connectivity(port):
    return {"evidence": "live_virtual", "scope": "loopback",
            "local_name_resolution": dns(), "tcp_connected": tcp(port),
            "http_ok": http(port), "interfaces": collect()["network"]}
