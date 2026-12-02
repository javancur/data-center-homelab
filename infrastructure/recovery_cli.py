"""Phase 5 explicit synthetic backup workflow and offline archive verification."""
import json
import os
import secrets
import socket
import stat
import tempfile
from pathlib import Path

from infrastructure.manage import LabError
from infrastructure.recovery import load, restore
from monitoring.control import Monitor


def private_dir(directory):
    target = Path(directory).expanduser()
    if target.is_symlink():
        raise LabError("backup directory symlink prohibited")
    target = target.resolve(strict=True)
    info = target.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise LabError("invalid backup directory owner")
    if stat.S_IMODE(info.st_mode) & 0o077:
        raise LabError("backup directory must not be accessible to other users")
    return target


def copy_backup(source, destination, name):
    """Copy verified synthetic archive into an existing private user-owned directory."""
    data, manifest = load(source, name)
    destination = private_dir(destination)
    archive = destination / name
    sidecar = archive.with_suffix(".json")
    staged = []
    try:
        for path, payload in ((archive, data), (sidecar, json.dumps(manifest, sort_keys=True).encode())):
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            staged.append(path)
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
        load(destination, name)
    except BaseException:
        for path in staged:
            path.unlink(missing_ok=True)
        raise
    return {"archive": name, "manifest": sidecar.name, "integrity_verified": True}


def _disposable(operation):
    with tempfile.TemporaryDirectory() as directory:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        lab = Monitor("dch-phase3-" + secrets.token_hex(6), directory, port)
        try:
            lab.up()
            if not lab.wait(lambda: lab.report()["healthy"], 90):
                raise LabError("recovery lab unhealthy")
            return operation(lab)
        finally:
            lab.down(volumes=True)


def workflow(action, directory, archive=None):
    if action not in ("create", "verify", "restore", "validate"):
        raise LabError("invalid recovery action")
    destination = private_dir(directory)
    if action == "create":
        def operation(lab):
            created = lab.phase5_backup()
            result = copy_backup(lab.state, destination, created["archive"])
            result["recovery_proof"] = created["verification"]
            result["evidence"] = "isolated synthetic database"
            return result
        return _disposable(operation)
    if archive is None:
        raise LabError("archive name required")
    data, manifest = load(destination, archive)
    if action == "verify":
        return {"archive": archive, "checksum_verified": True,
                "size_bytes": len(data), "manifest": manifest}
    if action == "validate":
        if manifest.get("recovery_test") != "passed":
            raise LabError("archive lacks successful recovery evidence")
        return {"archive": archive, "checksum_verified": True,
                "recorded_recovery_test": "passed"}
    return _disposable(lambda lab: restore(lab, data, manifest))
