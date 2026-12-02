"""Read-only, allowlisted Linux inventory; never emit raw identifiers."""
import argparse
import json
import os
import platform
import re
import shutil
from pathlib import Path


def collect():
    errors = []

    def safe(section, fn):
        try:
            return fn()
        except (OSError, ValueError, KeyError):
            errors.append(section)
            return None

    def memory():
        values = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, value = line.partition(":")
            if key in ("MemTotal", "MemAvailable"):
                values[key] = int(value.split()[0]) * 1024
        return {"total_bytes": values["MemTotal"],
                "available_bytes": values["MemAvailable"]}

    def network():
        result = []
        for i, path in enumerate(sorted(Path("/sys/class/net").iterdir())):
            state = (path / "operstate").read_text().strip()
            result.append({"interface": f"interface-{i + 1}",
                           "state": state if state in (
                               "up", "down", "unknown", "dormant",
                               "lowerlayerdown", "notpresent", "testing"
                           ) else "unknown"})
        return result

    def processes():
        counts = {}
        for path in Path("/proc").iterdir():
            if not path.name.isdecimal():
                continue
            try:
                raw = (path / "stat").read_text()
                state = raw.rsplit(")", 1)[1].split()[0]
            except (OSError, IndexError):
                continue
            state = state if state in "RSDZTWtXxIKP" else "other"
            counts[state] = counts.get(state, 0) + 1
        return {"visible_count": sum(counts.values()), "by_state": counts}

    def storage():
        usage = shutil.disk_usage("/")
        return dict(zip(("total_bytes", "used_bytes", "free_bytes"), usage))

    def kernel():
        match = re.match(r"^[0-9]+\.[0-9]+(?:\.[0-9]+)?", platform.release())
        return match.group() if match else "unknown"

    def distro():
        data = platform.freedesktop_os_release()
        name = data.get("ID", "")
        version = data.get("VERSION_ID", "")
        return {"family": name if name in ("ubuntu", "debian", "fedora",
                "alpine", "rhel", "centos", "arch") else "other",
                "version": version if re.fullmatch(r"[0-9.]{1,12}", version)
                else "unknown"}

    return {"schema_version": 1, "scope": "visible Linux environment",
            "os": safe("os", distro), "kernel": safe("kernel", kernel),
            "cpu": {"logical_count": os.cpu_count()},
            "memory": safe("memory", memory),
            "storage_root": safe("storage", storage),
            "network": safe("network", network),
            "processes": safe("processes", processes),
            "uptime_seconds": safe("uptime", lambda: int(float(
                Path("/proc/uptime").read_text().split()[0]))),
            "unavailable_sections": errors}


def render(report, fmt):
    if fmt == "json":
        return json.dumps(report, indent=2, sort_keys=True)
    return "Linux inventory (identifiers omitted)\n" + "\n".join(
        f"{key}: {json.dumps(value, sort_keys=True)}"
        for key, value in report.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    report = collect()
    print(render(report, args.format))
    return 1 if report["unavailable_sections"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
