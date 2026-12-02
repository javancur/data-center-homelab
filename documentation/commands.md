# Beginner command guide
| Command | Meaning | Operations relevance |
|---|---|---|
| `cat /etc/os-release` | Distribution metadata | Compatibility |
| `uname -r` | Kernel release | Patch troubleshooting |
| `lscpu` | CPU topology | Capacity planning |
| `free -h` | Memory in readable units | Memory pressure |
| `df -h /` | Root filesystem usage | Capacity incidents |
| `ip link` | Interface link state | Connectivity triage |
| `ps -eo stat` | Process states only | Workload triage |
| `uptime` | Time since boot and load | Restart investigation |

Run locally only; raw command output may contain identifiers. The inventory uses Python standard library and Linux procfs/sysfs instead of publishing raw command output. R means runnable, S sleeping, D uninterruptible sleep, Z zombie. A snapshot is not a root-cause diagnosis.
