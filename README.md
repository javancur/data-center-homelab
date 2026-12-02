# Data Center Homelab — Phase 1
Personal infrastructure operations lab targeting skills relevant to data center technician and production operations engineering roles. Independent learning project, not affiliated with Meta.

## Objectives
Practice read-only Linux diagnostics, networking and storage triage, asset tracking, automation, change control and incident documentation.

## Architecture
Ubuntu/Codespaces → Bash launcher → Python standard-library collectors → allowlisted report (text or JSON). GitHub Actions validates the scripts and tests. Synthetic hardware records and procedure templates are separate from observed virtual data.

| Directory | Purpose |
|---|---|
| linux | Inventory utilities |
| networking | Interface diagnostics |
| hardware | Synthetic assets |
| storage | Capacity diagnostics |
| monitoring | Monitoring roadmap |
| automation | CLI and automation guidance |
| incident-management | Ticket and runbook |
| documentation | SOP, MOP and command guide |
| tests | Automated tests |

## Setup
Open this repository in Codespaces or clone it on Ubuntu. Requires Bash, Python 3.10+ and readable Linux procfs/sysfs. No root, physical equipment, paid services or runtime pip dependencies. Codespaces free quotas apply.

```bash
bash linux/inventory.sh --format text
mkdir -p reports
bash linux/inventory.sh --format json > reports/inventory.json
python3 -m unittest discover -s tests -v
bash -n linux/inventory.sh
```

Optional developer lint tools: ShellCheck and Ruff (CI pins Ruff 0.11.13). Run `shellcheck linux/inventory.sh` and `ruff check linux tests`. See [command guide](documentation/commands.md).

## Evidence and privacy
Reports are local and ignored by Git. Only selected numeric metrics, normalized OS/kernel fields, anonymous interface labels and process state counts are emitted. No hostnames, IP/MAC addresses, usernames, command lines, serial numbers or environment variables are collected for output. Review even sanitized reports before sharing; aggregate metrics can still fingerprint an environment. The hardware CSV is synthetic, and incident and procedure documents are unexecuted templates.

## Limitations
Container-visible CPU, memory, uptime and filesystem values may reflect the host rather than cgroup limits. Root filesystem capacity is not a physical drive inventory. Process counts are best-effort snapshots, not service health. Bash delegates to Python to avoid divergent privacy logic. Missing sections are null with a section name and nonzero exit status. No physical repairs, BMC access, production changes or real incidents are claimed.

## Roadmap
- Phase 1: inventory, documentation, tests and CI.
- Phase 2: isolated network and storage fault simulations, cgroup-aware metrics.
- Phase 3: monitoring, alerting, incident drills and recovery evidence.
- Phase 4: supervised physical hardware practice where available.

License: MIT.
