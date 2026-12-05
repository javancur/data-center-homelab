"""Integrity-checked, manifest-backed backup verification and isolated recovery.

This is an extension of the existing Phase 3 backup, not a replacement.
"""
import hashlib
import json
import os
import re
import secrets
import stat
from datetime import datetime, timezone
from pathlib import Path

from infrastructure.manage import LabError

LIMIT = 8 * 1024 * 1024
NAME = re.compile(r"backup-[a-f0-9]{24}\.dump")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest_for(data, counts, fingerprint):
    if not data.startswith(b"PGDMP") or not 5 <= len(data) <= LIMIT:
        raise LabError("invalid PostgreSQL archive")
    if len(counts) != 2 or any(type(n) is not int or n < 0 for n in counts):
        raise LabError("invalid backup counts")
    if not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
        raise LabError("invalid source fingerprint")
    return {
        "format": "pg_dump_custom",
        "version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sha256": digest(data),
        "bytes": len(data),
        "database": "assets",
        "source_counts": counts,
        "source_fingerprint": fingerprint,
        "recovery_test": "pending",
    }


def validate(data, manifest):
    if not isinstance(manifest, dict) or manifest.get("version") != 1:
        raise LabError("invalid manifest version")
    if manifest.get("database") != "assets" or manifest.get("format") != "pg_dump_custom":
        raise LabError("invalid backup format")
    if not isinstance(data, bytes) or not data.startswith(b"PGDMP"):
        raise LabError("corrupt backup header")
    if not 5 <= len(data) <= LIMIT or type(manifest.get("bytes")) is not int:
        raise LabError("invalid backup size")
    if len(data) != manifest["bytes"] or digest(data) != manifest.get("sha256"):
        raise LabError("backup integrity mismatch")
    if not re.fullmatch(r"[a-f0-9]{64}", str(manifest.get("source_fingerprint"))):
        raise LabError("invalid backup fingerprint")
    counts = manifest.get("source_counts")
    if not isinstance(counts, list) or len(counts) != 2 or any(
            type(value) is not int or value < 0 for value in counts):
        raise LabError("invalid manifest counts")
    return True


def safe_archive(state, name):
    if not NAME.fullmatch(name):
        raise LabError("invalid backup filename")
    raw = Path(state)
    if raw.is_symlink():
        raise LabError("backup directory symlink prohibited")
    base = raw.resolve(strict=True)
    if not base.is_dir():
        raise LabError("invalid backup directory")
    target = base / name
    if target.is_symlink():
        raise LabError("backup symlink prohibited")
    return target


def read_private_file(path, limit):
    """Read bounded owned files with O_NOFOLLOW to avoid symlink races."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
            raise LabError("invalid backup file")
        if stat.S_IMODE(info.st_mode) & 0o077:
            raise LabError("backup permissions too permissive")
        if info.st_size > limit:
            raise LabError("backup file too large")
        data = handle.read(limit + 1)
        if len(data) > limit:
            raise LabError("backup file too large")
        return data


def load(state, name):
    archive = safe_archive(state, name)
    manifest_path = archive.with_suffix(".json")
    data = read_private_file(archive, LIMIT)
    manifest_bytes = read_private_file(manifest_path, 16384)
    try:
        manifest = json.loads(manifest_bytes)
    except (UnicodeDecodeError, ValueError) as exc:
        raise LabError("invalid backup manifest JSON") from exc
    validate(data, manifest)
    return data, manifest


def restore(lab, data, manifest):
    """Verify custom archive before restoring to a disposable, random database."""
    validate(data, manifest)
    lab.run("exec", "-T", "db", "pg_restore", "--list", input_data=data)
    name = "restore_" + secrets.token_hex(6)
    before = lab.counts()
    original = lab.fingerprint()
    schema_before = lab.schema_fingerprint()
    lab.sql("CREATE DATABASE " + name)
    try:
        lab.run("exec", "-T", "db", "pg_restore", "--exit-on-error", "-U", "lab",
                "-d", name, input_data=data)
        observed = lab.counts(name)
        actual_fingerprint = lab.fingerprint(name)
        schema_after = lab.schema_fingerprint(name)
        if schema_after != schema_before:
            raise LabError("restored table schema differs from original")
        if observed != manifest["source_counts"] or actual_fingerprint != manifest["source_fingerprint"]:
            raise LabError("recovered dataset differs from backup manifest")
        if (lab.counts() != before or lab.fingerprint() != original
                or lab.schema_fingerprint() != schema_before):
            raise LabError("original database changed during recovery")
        return {"isolated_restore": True, "recovered_counts": observed,
                "fingerprint_verified": True, "schema_verified": True,
                "original_unchanged": True}
    finally:
        lab.sql("DROP DATABASE " + name)
