import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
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
        for name in ("password", "app_password"):
            secret = self.state / name
            try:
                fd = os.open(secret, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            except FileExistsError:
                pass
            else:
                with os.fdopen(fd, "w") as handle:
                    handle.write(secrets.token_hex(32))
            fd = os.open(secret, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd) as handle:
                info = os.fstat(handle.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                        or info.st_nlink != 1 or not re.fullmatch(r"[a-f0-9]{64}", handle.read())):
                    raise LabError("invalid local secret")
                os.fchmod(handle.fileno(), 0o444)

    def run(self, *args, input_data=None, timeout=120, check=True):
        env = dict(os.environ, LAB_SECRET_FILE=str(self.state / "password"),
                   LAB_APP_SECRET_FILE=str(self.state / "app_password"),
                   LAB_PORT=str(self.port))
        try:
            result = subprocess.run(["docker", "compose", "-p", self.project, "-f",
                                     str(ROOT / "compose.yaml"), *args],
                                    input=input_data, capture_output=True, timeout=timeout, env=env)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LabError("Docker unavailable or timed out") from exc
        if check and result.returncode:
            self.ci_diagnostics(result.stderr)
            raise LabError("Compose operation failed: " + args[0])
        return result

    def ci_diagnostics(self, output):
        if os.environ.get("GITHUB_ACTIONS") != "true" or self.project == "dch-phase3":
            return
        message = output.decode(errors="replace")
        for name in ("password", "app_password"):
            secret = self.state / name
            if secret.is_file():
                value = secret.read_text().strip()
                if value:
                    message = message.replace(value, "[redacted]")
        message = message.replace(str(self.state), "[state]").replace(str(ROOT), "[repo]")
        message = re.sub(r"\b[a-f0-9]{12,64}\b", "[identifier]", message)
        message = re.sub(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b", "[address]", message)
        for line in message[-12000:].splitlines():
            print("docker diagnostic: " + line, flush=True)

    def up(self):
        self.setup()
        try:
            self.run("up", "-d", "--build", "--wait", "--wait-timeout", "120", timeout=300)
        except LabError:
            if os.environ.get("GITHUB_ACTIONS") == "true" and self.project != "dch-phase3":
                for args in (("ps", "-a"), ("logs", "--no-color", "--tail", "30")):
                    try:
                        result = self.run(*args, check=False, timeout=15)
                        self.ci_diagnostics(result.stdout + result.stderr)
                    except LabError as exc:
                        print("diagnostic collection failed: " + str(exc), flush=True)
            raise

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

    def fingerprint(self, database="assets"):
        return self.sql("""SELECT encode(sha256(convert_to(
            jsonb_build_array(
              (SELECT jsonb_agg(to_jsonb(a) ORDER BY id) FROM asset a),
              (SELECT jsonb_agg(to_jsonb(m) ORDER BY id) FROM maintenance m)
            )::text, 'UTF8')), 'hex')""", database)

    def schema_fingerprint(self, database="assets"):
        """Hash stable public asset/maintenance column definitions for recovery proof."""
        return self.sql("""SELECT encode(sha256(convert_to(coalesce((
            SELECT string_agg(
                table_name || ':' || column_name || ':' || udt_name || ':' ||
                ordinal_position::text || ':' || is_nullable,
                E'\\n' ORDER BY table_name, ordinal_position)
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name IN ('asset', 'maintenance')), ''), 'UTF8')), 'hex')""",
            database)

    def backup_restore(self):
        self.setup()
        fd = os.open(self.state / "backup.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise LabError("backup already running") from exc
            return self._backup_restore()

    def _backup_restore(self):
        before = self.counts()
        fingerprint = self.fingerprint()
        dump = self.run("exec", "-T", "db", "pg_dump", "-U", "lab", "-Fc", "assets").stdout
        if not dump.startswith(b"PGDMP") or len(dump) > 8 * 1024 * 1024:
            raise LabError("invalid or oversized backup")
        digest = hashlib.sha256(dump).hexdigest()
        fd, path = tempfile.mkstemp(prefix="pending-", suffix=".dump", dir=self.state)
        pending = Path(path)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(dump)
            data = pending.read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise LabError("checksum mismatch")
            self.run("exec", "-T", "db", "pg_restore", "--list", input_data=data)
            name = "restore_" + secrets.token_hex(6)
            self.sql("CREATE DATABASE " + name)
            try:
                self.run("exec", "-T", "db", "pg_restore", "--exit-on-error",
                         "-U", "lab", "-d", name, input_data=data)
                after = self.counts(name)
                if (after != before or self.counts() != before
                        or self.fingerprint(name) != fingerprint or self.fingerprint() != fingerprint):
                    raise LabError("restore content mismatch")
            finally:
                self.sql("DROP DATABASE " + name)
            archive = pending.with_name("backup-" + secrets.token_hex(12) + ".dump")
            sidecar = archive.with_suffix(".sha256")
            fd = os.open(sidecar, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, "w") as handle:
                    handle.write(digest + "\n")
                pending.replace(archive)
            except BaseException:
                sidecar.unlink(missing_ok=True)
                raise
            self.retain_backups()
            return {"backup_bytes": len(data), "checksum_verified": True,
                    "source_counts": before, "restored_counts": after,
                    "source_unchanged": True, "content_verified": True}
        finally:
            pending.unlink(missing_ok=True)

    def phase5_backup(self):
        """Write verified archive and metadata only for a disposable integration project."""
        from infrastructure.recovery import manifest_for, restore, validate

        if self.project == "dch-phase3":
            raise LabError("Phase 5 recovery commands require a disposable project")
        self.setup()
        before = self.counts()
        fingerprint = self.fingerprint()
        data = self.run("exec", "-T", "db", "pg_dump", "-U", "lab", "-Fc", "assets").stdout
        metadata = manifest_for(data, before, fingerprint)
        validate(data, metadata)
        filename = "backup-" + secrets.token_hex(12) + ".dump"
        archive = self.state / filename
        sidecar = archive.with_suffix(".json")
        try:
            with archive.open("xb") as handle:
                os.fchmod(handle.fileno(), 0o600)
                handle.write(data)
            with sidecar.open("x") as handle:
                os.fchmod(handle.fileno(), 0o600)
                json.dump(metadata, handle, sort_keys=True)
            from infrastructure.recovery import load

            # Verify the actual on-disk bytes, not only the in-memory pg_dump.
            checked_data, checked_manifest = load(self.state, filename)
            verification = restore(self, checked_data, checked_manifest)
            metadata["recovery_test"] = "passed"
            with sidecar.open("w") as handle:
                json.dump(metadata, handle, sort_keys=True)
            # Re-read the committed manifest and archive before reporting success.
            load(self.state, filename)
            self.retain_phase5_backups()
        except BaseException:
            archive.unlink(missing_ok=True)
            sidecar.unlink(missing_ok=True)
            raise
        return {"archive": filename, "manifest": sidecar.name, "verification": verification,
                "checksum_verified": True}

    def retain_phase5_backups(self):
        archives = sorted((p for p in self.state.glob("backup-*.dump")
                           if re.fullmatch(r"backup-[a-f0-9]{24}\.dump", p.name)
                           and p.is_file() and not p.is_symlink()
                           and p.with_suffix(".json").is_file()
                           and not p.with_suffix(".json").is_symlink()),
                          key=lambda p: p.stat().st_mtime_ns, reverse=True)
        for old in archives[3:]:
            old.unlink()
            old.with_suffix(".json").unlink()

    def retain_backups(self):
        archives = sorted((p for p in self.state.glob("backup-*.dump")
                           if re.fullmatch(r"backup-[a-f0-9]{24}\.dump", p.name)
                           and p.is_file() and not p.is_symlink()),
                          key=lambda p: p.stat().st_mtime_ns, reverse=True)
        for old in archives[3:]:
            old.unlink()
            old.with_suffix(".sha256").unlink(missing_ok=True)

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
