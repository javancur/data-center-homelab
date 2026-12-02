"""Read-only diagnostics with bounded sampling and no raw identifiers."""
import os
import platform
import stat
import subprocess
import time
from pathlib import Path

from linux.inventory import collect


def cpu_ticks():
    values = [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
    return sum(values), values[3] + values[4]


def percentage(used, total):
    return round(100 * used / total, 2) if total > 0 else None


def cpu_usage():
    total, idle = cpu_ticks()
    time.sleep(0.15)
    end, end_idle = cpu_ticks()
    return percentage(end - total - (end_idle - idle), end - total)


def cgroup(root=Path("/sys/fs/cgroup"), membership=Path("/proc/self/cgroup")):
    """Read cgroup v2 limits, including visible ancestors; never emit paths."""
    try:
        relative = next(x.split(":", 2)[2] for x in membership.read_text().splitlines()
                        if x.startswith("0::"))
        root = root.resolve()
        path = (root / relative.lstrip("/")).resolve()
        if not path.is_dir():
            return {"status": "unavailable"}
        if not path.resolve().is_relative_to(root.resolve()):
            return {"status": "unavailable"}
        ancestors = [path]
        while ancestors[-1] != root:
            ancestors.append(ancestors[-1].parent)
        memory_limits = []
        cpu_limits = []
        for item in ancestors:
            if (item / "memory.max").exists():
                value = (item / "memory.max").read_text().strip()
                if value != "max":
                    memory_limits.append(int(value))
            if (item / "cpu.max").exists():
                quota, period = (item / "cpu.max").read_text().split()
                if quota != "max":
                    cpu_limits.append(int(quota) / int(period))
        current = int((path / "memory.current").read_text())
        limit = min(memory_limits, default=None)
        return {"status": "v2", "memory_current_bytes": current,
                "memory_limit_bytes": limit,
                "memory_percent": percentage(current, limit) if limit else None,
                "cpu_quota_cores": min(cpu_limits, default=None)}
    except (OSError, ValueError, StopIteration, ZeroDivisionError):
        return {"status": "unavailable"}


def permissions(path):
    info = Path(path).stat()
    return {"mode": oct(stat.S_IMODE(info.st_mode)),
            "owned_by_current_user": info.st_uid == os.getuid(),
            "group_matches": info.st_gid in [os.getgid(), *os.getgroups()],
            "owner_read": bool(info.st_mode & stat.S_IRUSR)}


def service(name):
    try:
        result = subprocess.run(["systemctl", "is-active", "--", name],
                                capture_output=True, text=True, timeout=2)
        state = result.stdout.strip()
        return {"state": state if state in ("active", "inactive", "failed",
                "activating", "deactivating", "unknown") else "unavailable"}
    except (OSError, subprocess.TimeoutExpired):
        return {"state": "unavailable"}


def health(metrics, thresholds):
    return {key: "unknown" if value is None else
            "warning" if value >= thresholds[key] else "ok"
            for key, value in metrics.items()}


def diagnostics(thresholds):
    data = collect()
    cg = cgroup()
    memory = data["memory"]
    disk = data["storage_root"]
    arch = platform.machine()
    try:
        cpu = cpu_usage()
    except (OSError, ValueError, IndexError):
        cpu = None
    metrics = {"cpu": cpu,
               "memory": cg.get("memory_percent") if cg.get("memory_limit_bytes")
               else percentage(memory["total_bytes"] - memory["available_bytes"],
                               memory["total_bytes"]) if memory else None,
               "disk": percentage(disk["used_bytes"], disk["total_bytes"]) if disk else None}
    return {"evidence": "live_virtual", "inventory": data, "cgroup": cg,
            "cpu_spec": {"architecture": arch if arch in (
                "x86_64", "aarch64", "i686", "armv7l", "riscv64") else "other",
                "logical_cpus": os.cpu_count(), "affinity_cpus": len(os.sched_getaffinity(0))},
            "metrics_percent": metrics, "cpu_scope": "visible system",
            "memory_scope": "cgroup" if cg.get("memory_limit_bytes") else "visible system",
            "health": health(metrics, thresholds)}
