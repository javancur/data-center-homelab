"""Bounded CI acceptance for the public Phase 5 commands, using synthetic data."""

import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import tempfile
import time
from pathlib import Path

from infrastructure.recovery import NAME

ROOT = Path(__file__).resolve().parents[1]
CLI = ("bash", "automation/lab.sh", "--format", "json")
PROJECT = re.compile(r"dch-phase3-[a-f0-9]{12}")
GONE = re.compile(
    r"Error(?: response from daemon)?: No such (?:object|container): ([a-f0-9]{12,64})",
    re.IGNORECASE,
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def recovery_command(action, directory, archive=None, expected=0):
    command = [*CLI, "recovery", action, "--directory", str(directory)]
    if archive is not None:
        command.extend(("--archive", archive))
    with subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, start_new_session=True) as process:
        try:
            output, _diagnostics = process.communicate(timeout=330)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.communicate(timeout=120)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate(timeout=10)
            raise RuntimeError(f"recovery {action} timed out") from None
    require(process.returncode == expected, f"unexpected recovery {action} exit: {process.returncode}")
    try:
        record = json.loads(output)
    except ValueError:
        raise RuntimeError(f"invalid recovery {action} JSON") from None
    require(isinstance(record, dict), "recovery output must be a JSON object")
    return record


def restore_verified(record, counts):
    return record.get("recovered_counts") == counts and all(
        record.get(key) is True for key in
        ("isolated_restore", "fingerprint_verified", "schema_verified", "original_unchanged")
    )


def recovery_roundtrip(directory):
    created = recovery_command("create", directory)
    archive = created.get("archive", "")
    require(isinstance(archive, str) and NAME.fullmatch(archive), "unsafe archive name")
    sidecar = Path(archive).with_suffix(".json")
    require(created.get("manifest") == sidecar.name, "unexpected manifest name")
    require(created.get("integrity_verified") is True, "create did not verify archive")
    paths = (directory / archive, directory / sidecar)
    for path in paths:
        require(not path.is_symlink() and stat.S_IMODE(path.stat().st_mode) == 0o600,
                "archive and manifest must be private regular outputs")
    archive_bytes = paths[0].read_bytes()
    verify = recovery_command("verify", directory, archive)
    manifest = json.loads(paths[1].read_bytes())
    require(verify.get("checksum_verified") is True and verify.get("manifest") == manifest,
            "verify did not match the written manifest")
    digest = hashlib.sha256(archive_bytes).hexdigest()
    require(verify.get("size_bytes") == len(archive_bytes) and manifest.get("sha256") == digest,
            "verify did not match actual archive bytes")
    counts = [3, 1]  # Repository fixture: three assets and one maintenance record.
    require(manifest.get("source_counts") == counts, "unexpected synthetic fixture counts")
    require(restore_verified(created.get("recovery_proof", {}), counts),
            "create did not prove isolated recovery")
    validated = recovery_command("validate", directory, archive)
    require(validated.get("checksum_verified") is True and
            validated.get("recorded_recovery_test") == "passed", "validate did not confirm recovery")
    restored = recovery_command("restore", directory, archive)
    require(restore_verified(restored, counts), "restore did not prove isolated recovery")
    require(paths[0].read_bytes() == archive_bytes and json.loads(paths[1].read_bytes()) == manifest,
            "restore modified its input backup")
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        corrupt = Path(temp)
        for path, data in ((corrupt / archive, archive_bytes[:-1]),
                           (corrupt / sidecar, paths[1].read_bytes())):
            path.write_bytes(data)
            path.chmod(0o600)
        for action in ("verify", "validate", "restore"):
            rejected = recovery_command(action, corrupt, archive, expected=3)
            require(rejected == {"error": "operation unavailable or timed out"},
                    "corrupt archive did not produce the redacted error JSON")
    return {"check": "public_recovery_cli", "actions": ["create", "verify", "validate", "restore"],
            "checksum_verified": True, "backup_unchanged": True, "corrupt_archive_rejected": True,
            "isolated_restore": restored, "passed": True}


def docker(*args):
    result = subprocess.run(("docker", *args), capture_output=True, text=True, timeout=20)
    require(result.returncode == 0, f"Docker {args[0]} observation failed")
    return result.stdout.strip()


def owned_app_snapshot(directory, inventory):
    candidates = {}
    for line in inventory.splitlines():
        project, state, health, mounts = line.split(" ", 3)
        if not PROJECT.fullmatch(project):
            continue
        for mount in json.loads(mounts) or ():
            source = Path(mount["Source"])
            if (mount["Type"] == "bind" and mount["Destination"] == "/run/secrets/app_password"
                    and source.name == "app_password" and source.parent.parent == directory):
                candidates.setdefault(project, set()).add((state, health))
                break
    require(len(candidates) <= 1, "ambiguous disposable incident project")
    if not candidates:
        return None
    project, states = next(iter(candidates.items()))
    healthy = ("running", "healthy") in states
    stopped = all(state in ("exited", "dead") for state, _ in states) and any(
        state == "exited" for state, _ in states
    )
    return project, healthy, stopped


def inspect_inventory(ids, fmt):
    result = subprocess.run(("docker", "container", "inspect", "--format", fmt, *ids),
                            capture_output=True, text=True, timeout=20)
    if not result.returncode:
        return result.stdout
    # Compose can replace an app between list and inspect. Only an exact missing
    # ID from this snapshot is retryable; discard the entire partial snapshot.
    lines = [line.strip() for line in result.stderr.splitlines() if line.strip()]
    missing = [GONE.fullmatch(line) for line in lines]
    if missing and all(m is not None and m.group(1) in ids for m in missing):
        return None
    detail = result.stderr.lower()
    if "permission denied" in detail or "access denied" in detail:
        category = "permission denied"
    elif "cannot connect" in detail or "is the docker daemon running" in detail:
        category = "daemon unavailable"
    elif "template" in detail:
        category = "template error"
    else:
        category = "unexpected CLI error"
    raise RuntimeError(f"Docker inspect observation failed ({category}; exit {result.returncode})")


def disposable_app(directory):
    ids = docker("ps", "-a", "-q", "--filter", "label=com.docker.compose.service=app").splitlines()
    if not ids:
        return None
    # Only inspect labels, state and mount metadata; never read a secret file.
    fmt = ('{{index .Config.Labels "com.docker.compose.project"}} '
           '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} '
           '{{json .Mounts}}')
    inventory = inspect_inventory(tuple(dict.fromkeys(ids)), fmt)
    return None if inventory is None else owned_app_snapshot(directory, inventory)


def project_resources(project):
    owned = f"label=com.docker.compose.project={project}"
    return [docker("ps", "-a", "-q", "--filter", owned),
            docker("network", "ls", "-q", "--filter", owned),
            docker("volume", "ls", "-q", "--filter", owned)]


def interrupted_run(directory):
    env = dict(os.environ, TMPDIR=str(directory))
    process = subprocess.Popen((*CLI, "incident", "application"), cwd=ROOT, env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               start_new_session=True)
    project = None
    healthy_seen = False
    try:
        deadline = time.monotonic() + 270
        while time.monotonic() < deadline:
            require(process.poll() is None, "incident exited before interruption")
            active = disposable_app(directory)
            if active:
                observed, healthy, stopped = active
                require(project in (None, observed), "disposable project identity changed")
                project = observed
                healthy_seen = healthy_seen or healthy
                if stopped and healthy_seen:
                    break
            time.sleep(0.5)
        else:
            raise RuntimeError("did not observe the scoped app outage")
        require(all(project_resources(project)), "expected disposable resources before interruption")
        process.send_signal(signal.SIGTERM)
        require(process.wait(timeout=120) == 143, "unexpected interrupted CLI exit")
        require(not any(project_resources(project)), "disposable Docker resources survived interruption")
        require(not any(directory.iterdir()), "disposable state survived interruption")
        return {"check": "interrupted_incident_cleanup", "signal": "SIGTERM", "exit_code": 143,
                "healthy_baseline_observed": True, "outage_observed": True, "containers_remaining": 0, "networks_remaining": 0,
                "volumes_remaining": 0, "temporary_state_removed": True, "passed": True}
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=120)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=10)
        # Do not conceal leftover resources or clean up any other project.
        # The acceptance workflow uses a disposable hosted runner.
        if project is not None and any(project_resources(project)):
            raise RuntimeError("isolated project resources remained; discard the CI runner")


def main():
    with tempfile.TemporaryDirectory(prefix="dch-recovery-proof-") as name:
        root = Path(name).resolve()
        backup, scratch = root / "backups", root / "scratch"
        backup.mkdir(mode=0o700)
        scratch.mkdir(mode=0o700)
        print(json.dumps(recovery_roundtrip(backup), sort_keys=True), flush=True)
        print(json.dumps(interrupted_run(scratch), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
