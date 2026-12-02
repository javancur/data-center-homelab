import json
import secrets
import socket
import tempfile
from http.client import HTTPConnection, HTTPException

from infrastructure.manage import Lab, LabError


def probe(port):
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", "/health")
        return conn.getresponse().status == 200
    except (OSError, HTTPException):
        return False
    finally:
        conn.close()


def require(condition, stage="unspecified"):
    if not condition:
        raise LabError("integration assertion failed: " + stage)


def main():
    with tempfile.TemporaryDirectory() as directory:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        lab = Lab("dch-phase3-" + secrets.token_hex(6), directory, port)
        results = {}
        try:
            lab.up()
            require(lab.wait(lambda: probe(port)), "startup HTTP")
            require(lab.counts() == [3, 1])
            require(lab.sql("SELECT has_table_privilege('lab_reader','asset','SELECT')") == "t")
            require(lab.sql("SELECT has_table_privilege('lab_reader','asset','INSERT')") == "f")
            require(lab.sql("SELECT rolsuper FROM pg_roles WHERE rolname='lab_reader'") == "f")
            results["startup"] = True
            for service, name in (("web", "web-failure"), ("app", "app-termination"),
                                  ("db", "database-connectivity")):
                lab.run("stop", service)
                require(lab.wait(lambda: not probe(port)), name + " detection")
                lab.run("start", service)
                require(lab.wait(lambda: probe(port)), name + " recovery")
                results[name] = True
            bad = lab.run("exec", "-T", "web", "nginx", "-t", "-c",
                          "/nonexistent.conf", check=False)
            require(bad.returncode != 0 and probe(port))
            results["incorrect-configuration"] = True
            lab.run("stop", "db")
            require(lab.wait(lambda: lab.status()["services"].get("app", {}).get(
                "health") == "unhealthy", 90))
            results["health-check-failure"] = True
            lab.run("stop", "app", "web")
            lab.run("up", "-d", "--no-deps", "--no-build", "web")
            states = lab.status()["services"]
            require(states.get("db", {}).get("state") == "exited", "dependency database stopped")
            require(states.get("app", {}).get("state") == "exited", "dependency application stopped")
            require(states.get("web", {}).get("state") == "running", "dependency proxy running")
            require(lab.wait(lambda: not probe(port)), "dependency failure detection")
            lab.run("start", "db")
            lab.run("start", "app")
            lab.up()
            require(lab.wait(lambda: probe(port)), "dependency recovery")
            results["dependency-failure"] = True
            lab.sql("INSERT INTO asset VALUES ('SIM-104','compute','healthy')")
            lab.down()
            lab.up()
            require(lab.counts() == [4, 1] and probe(port))
            results["persistent-storage"] = True
            results["backup-restoration"] = lab.backup_restore()
            require(results["backup-restoration"]["content_verified"])
            require(lab.wait(lambda: lab.status()["healthy"]))
            print(json.dumps({"evidence": "live_virtual", "results": results}, indent=2))
        finally:
            lab.down(volumes=True)


if __name__ == "__main__":
    main()
