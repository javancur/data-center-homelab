import hashlib
import json
import os
import re
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICES = ("db", "app", "web")


class LabError(RuntimeError):
    pass


class Lab:
    def __init__(self, project="dch-phase3", state=None, port=18080):
        if not re.fullmatch(r"dch-phase3(?:-[a-f0-9]{12})?", project):
            raise LabError("invalid project")
        self.project = project
        self.state = Path(state or ROOT / ".local").resolve()
        self.port = port

    def setup(self):
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.state.chmod(0o700)
        secret = self.state / "password"
        if not secret.exists():
            fd = os.open(secret, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as handle:
                handle.write(secrets.token_hex(32))
        # Private parent directory; bind-mounted secret readable by container users.
        secret.chmod(0o444)

    def run(self, *args, input_data=None, timeout=120, check=True):
        env = dict(os.environ, LAB_SECRET_FILE=str(self.state / "password"),
                   LAB_PORT=str(self.port))
        try:
            result = subprocess.run(["docker", "compose", "-p", self.project, "-f",
                                     str(ROOT / "compose.yaml"), *args],
                                    input=input_data, capture_output=True, timeout=timeout, env=env)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LabError("Docker unavailable or timed out") from exc
        if check and result.returncode:
            raise LabError("Compose operation failed")
        return result

    def up(self):
        self.setup()
        self.run("up", "-d", "--build", "--wait", "--wait-timeout", "120", timeout=300)

    def down(self, volumes=False):
        if volumes and self.project == "dch-phase3":
            raise LabError("persistent volume deletion prohibited")
        self.run("down", *(["--volumes"] if volumes else []))

    def sql(self, query, database="assets"):
        if not re.fullmatch(r"(assets|restore_[a-f0-9]{12})", database):
            raise LabError("invalid database")
        return self.run("exec", "-T", "db", "psql", "-X", "-v", "ON_ERROR_STOP=1",
                        "-U", "lab", "-d", database, "-Atc", query).stdout.decode().strip()

    def counts(self, database="assets"):
        return [int(self.sql("SELECT count(*) FROM " + table, database))
                for table in ("asset", "maintenance")]

    def backup_restore(self):
        before = self.counts()
        dump = self.run("exec", "-T", "db", "pg_dump", "-U", "lab", "-Fc", "assets").stdout
        if not dump.startswith(b"PGDMP") or len(dump) > 8 * 1024 * 1024:
            raise LabError("invalid or oversized backup")
        digest = hashlib.sha256(dump).hexdigest()
        self.setup()
        fd, path = tempfile.mkstemp(prefix="backup-", suffix=".dump", dir=self.state)
        with os.fdopen(fd, "wb") as handle:
            handle.write(dump)
        data = Path(path).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise LabError("checksum mismatch")
        self.run("exec", "-T", "db", "pg_restore", "--list", input_data=data)
        name = "restore_" + secrets.token_hex(6)
        self.sql("CREATE DATABASE " + name)
        try:
            self.run("exec", "-T", "db", "pg_restore", "--exit-on-error",
                     "-U", "lab", "-d", name, input_data=data)
            after = self.counts(name)
            if after != before or self.counts() != before:
                raise LabError("restore count mismatch")
            return {"backup_bytes": len(data), "checksum_verified": True,
                    "source_counts": before, "restored_counts": after, "source_unchanged": True}
        finally:
            self.sql("DROP DATABASE " + name)

    def status(self):
        raw = self.run("ps", "-a", "--format", "json").stdout.decode()
        rows = json.loads(raw) if raw.lstrip().startswith("[") else [
            json.loads(line) for line in raw.splitlines() if line.strip()]
        states = {}
        for row in rows:
            if row.get("Service") in SERVICES:
                state, health = row.get("State"), row.get("Health")
                states[row["Service"]] = {
                    "state": state if state in ("running", "exited", "created", "restarting") else "unknown",
                    "health": health if health in ("healthy", "unhealthy", "starting") else "unknown"}
        return {"services": states, "healthy": all(
            states.get(s, {}).get("health") == "healthy" for s in SERVICES)}

    def resources(self):
        result = {}
        for service in SERVICES:
            cid = self.run("ps", "-q", service).stdout.decode().strip()
            if not re.fullmatch(r"[a-f0-9]{12,64}", cid):
                continue
            raw = subprocess.run(["docker", "stats", "--no-stream", "--format",
                                  "{{.CPUPerc}} {{.MemPerc}}", cid],
                                 capture_output=True, timeout=10, check=False).stdout.decode()
            match = re.fullmatch(r"\s*([0-9.]+)%\s+([0-9.]+)%\s*", raw)
            if match:
                result[service] = {"cpu_percent": float(match[1]), "memory_percent": float(match[2])}
        return result

    def logs(self):
        return {s: {"recent_line_count": len(self.run("logs", "--no-color",
                "--tail", "20", s).stdout.splitlines())} for s in SERVICES}

    def wait(self, predicate, seconds=45):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if predicate():
                return True
            time.sleep(1)
        return False


def action(name):
    lab = Lab()
    if name == "setup":
        lab.setup()
        return {"setup": True}, 0
    if name != "start" and not (lab.state / "password").is_file():
        raise LabError("run setup first")
    if name == "start":
        lab.setup()
        lab.up()
    elif name == "stop":
        lab.down()
        return {"stopped": True}, 0
    elif name == "restart":
        lab.down()
        lab.up()
    elif name == "backup":
        return lab.backup_restore(), 0
    elif name == "resources":
        return {"resources": lab.resources()}, 0
    elif name == "logs":
        return {"logs": lab.logs()}, 0
    report = lab.status()
    return report, 0 if report["healthy"] else 1
