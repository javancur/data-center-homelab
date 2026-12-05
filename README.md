# Data Center Homelab — Phases 1–5 (Phase 5 in review)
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
- Phase 2: Linux diagnostics, cgroup v2 reporting and isolated break-fix exercises.
- Phase 3: virtual server infrastructure and database recovery.
- Phase 4: optional Prometheus, Grafana and Alertmanager monitoring.
- Phase 5: incident management and isolated disaster recovery (under validation).

License: MIT.


## Phase 2 quick start
```bash
bash automation/lab.sh diagnostics --cpu 85 --memory 85 --disk 85
bash automation/lab.sh --format json exercise all
bash automation/lab.sh permissions README.md
python3 -m unittest discover -s tests -v
```
CLI also supports `service UNIT` and `network PORT` (loopback only; use only authorized lab services). Exit codes: 0 healthy/pass, 1 warning/fault, 2 invalid arguments, 3 unavailable. No runtime dependencies beyond Python 3.10+ and Bash; systemctl optional. Resource models use 50 ms CPU, 1 MiB memory or 1 MiB temporary storage, not actual host pressure. No public ports or external DNS. See [architecture](documentation/architecture.md), [networking](documentation/networking.md), [exercises](incident-management/phase2-exercises.md), [decision tree](documentation/troubleshooting.md), [interview practice](documentation/interview.md), [RAID](storage/raid.md) and [hardware scenarios](hardware/failure-scenarios.md).

## Phase 3
Requires authorized Docker Engine and Compose v2. Run `bash infrastructure/lab.sh start`, `status`, `backup`, `stop` (same launcher). See [operations](documentation/phase3.md), [exercises](incident-management/phase3-exercises.md), [interview questions](documentation/phase3-interview.md). Integration: `python3 -m infrastructure.integration`. No public forwarding. Synthetic data only.

## Phase 4 — Monitoring (optional)

Run `python -m monitoring.control` for disposable integration validation. See [monitoring operations](documentation/phase4.md).

Roadmap: 1 foundation; 2 Linux/networking; 3 Docker; 4 monitoring; 5 incident management and disaster recovery; 6 Python/Bash/SQL automation; 7 security hardening; 8 portfolio and interviews.

## Phase 5 — Incident management and disaster recovery (development)

The Phase 5 branch adds a disposable, virtual incident runner and manifest-backed PostgreSQL recovery proof. The new twelve-scenario suite includes synthetic CPU/memory/disk metrics and actual scoped service interruptions. Execution does not imply production experience. See [Phase 5 procedures and limitations](documentation/phase5.md) and [incident/DR interview preparation](documentation/phase5-interview.md).

```bash
python -m automation.lab --format json incident list
python -m automation.lab --format json incident application
python -m automation.incidents
mkdir -m 700 -p "$HOME/phase5-safe-backups"
python -m automation.lab --format json recovery create --directory "$HOME/phase5-safe-backups"
# Use the actual backup filename returned by recovery create:
python -m automation.lab --format json recovery verify --directory "$HOME/phase5-safe-backups" --archive backup-REPLACE_WITH_ACTUAL_ID.dump
python -m automation.lab --format json incident report --scenario application
```

The full integration suite requires Docker Compose and synthetic data only. Phase 5 validation is pending. Remaining limits: networking exercises are bounded connection diagnostics rather than host-level packet loss; restart/crash behavior and cleanup require CI verification; measured results are not available until the full integration suite completes. See Phase 5 docs. 
