# Phase 5 — Incident management and disaster recovery (virtual lab)

**Scope:** Docker Compose disposable project with synthetic asset data. No actual enterprise outage or physical hardware activity. Use the existing Phase 3 and Phase 4 runbooks for service commands, database diagnostics, Prometheus, Grafana and Alertmanager.

## Lifecycle and ownership

1. Detect an alert, failed probe or ticket and record its timestamp and source.
2. Triage blast radius, customer impact, symptoms, unknowns and false positives.
3. Classify severity; declare incident commander and primary responder.
4. Investigate using scoped diagnostics, service status, metrics and sanitized logs.
5. Escalate if severity/time objectives are breached or access is insufficient.
6. Contain only the disposable project to prevent worsening damage.
7. Remediate the confirmed cause; execute a documented change plan.
8. Recover service and verify application, database, ingress and monitoring.
9. Validate firing and resolved alerts and local notification delivery when supported.
10. Write root cause analysis, preventive actions, owners and deadlines.
11. Close after evidence review and handoff.

## Severity and escalation policy (training objectives, not SLAs)

| Level | Example | Acknowledge objective | Escalate |
|---|---|---|---|
| SEV-1 | Database unavailable affecting all requests | 5 min | Immediately to incident commander and database lead |
| SEV-2 | Application or ingress outage | 15 min | At declaration, or no recovery plan within 30 min |
| SEV-3 | Degraded metrics or simulated resource warning | 30 min | If persists 60 min or escalates in impact |
| SEV-4 | Documentation defect without service impact | Next business day | If security or wider impact emerges |

These are illustrative objectives, **not** achieved timings. RTO is the maximum acceptable restoration time; RPO is the maximum acceptable data loss interval. MTTD requires several measured detection samples; MTTA requires actual acknowledgement timestamps; MTTR requires multiple incident recovery samples. Exercise detection/recovery fields are individual monotonic-clock durations, not aggregate MTTR. The homelab currently has no independently established SLA or RPO guarantee.

## Architecture

```mermaid
flowchart LR
 CLI[Incident CLI] --> E[Disposable Compose project]
 E --> W[Nginx]
 W --> A[Python application]
 A --> D[(Synthetic PostgreSQL)]
 E --> O[Observer]
 O --> P[Prometheus]
 P --> M[Alertmanager]
 M --> O
 P --> G[Grafana]
 E --> B[Checksum and JSON manifest]
 B --> R[(Isolated random recovery DB)]
```

The recovery extension uses a custom-format `pg_dump` archive, SHA-256 and a JSON manifest recording archive size, source record counts and a content fingerprint. A verified recovery restores into `restore_<random 12 lowercase hex>` and compares the restored dataset with the manifest, then confirms that the original database was not altered. The isolated recovery database is dropped in a `finally` block. Three Phase 5 archives are retained in the disposable state directory, and the existing Phase 3 archive behavior remains unchanged.

## Incident scenarios and runbooks

Each `incident` exercise runs in a fresh disposable lab. Expected and observed evidence must be kept separate.

| Scenario | Expected signal and investigation | Recovery and validation |
|---|---|---|
| application | `ServiceUnavailable`; probe, `compose ps`, app logs | Restore app; verify 200 probe, firing/resolved transitions and matching notification occurrence (start time and fingerprint) |
| database | `DatabaseUnavailable`; independent SQL probe, database logs | Restore db; verify SQL connection, app health and notification resolution |
| proxy | `ServiceUnavailable`; Nginx health and logs | Restart web and verify probe; no public port exposure |
| crash | Terminated virtual app process; health check, restart policy, logs | Recreate service and verify |
| network | Scoped TCP connection to a deliberately unbound loopback port fails | Verify expected refusal and normal Compose connection; not packet-loss simulation |
| dns | A reserved invalid domain fails, while Compose service name resolves | No host DNS modifications; verify service name |
| cpu | `SyntheticCPU` with 95%, labeled synthetic | Reset metric to normal; verify alert resolved |
| memory | `SyntheticMemory` with 95%, labeled synthetic | Reset metric to normal; verify alert resolved |
| disk | `SyntheticDisk` with 0.01 free ratio, labeled synthetic | Reset metric; no actual disk filling |
| connection | Deliberately invalid lab_monitor password fails authentication | Verify PostgreSQL password rejection and a fresh successful independent probe; never change real credentials |
| monitoring | `MonitoringTargetFailure` for observer | Restart observer; verify target healthy |
| restore | Custom backup, manifest and isolated recovery proof | Validate original and recovered data fingerprints |

Run `python -m automation.lab --format json incident list` to list scenarios, `python -m automation.lab --format json incident application` to run one, or `python -m automation.incidents` for all twelve. These commands require authorized Docker Engine and Compose. The full suite can be expensive; CI execution is authoritative for Docker results. For local use, review volume and image resources beforehand.

## Explicit backup and recovery CLI

A persistent backup is created only when you explicitly choose a directory owned by the current user with permissions `0700`. The directory must already exist. Archive and JSON metadata are written with `0600` permissions and will not overwrite existing files. The source database is the synthetic disposable lab, never the persistent default project.

```bash
mkdir -m 700 -p "$HOME/phase5-safe-backups"
python -m automation.lab --format json recovery create --directory "$HOME/phase5-safe-backups"
python -m automation.lab --format json recovery verify --directory "$HOME/phase5-safe-backups" --archive backup-REPLACE_WITH_ACTUAL_ID.dump
python -m automation.lab --format json recovery validate --directory "$HOME/phase5-safe-backups" --archive backup-REPLACE_WITH_ACTUAL_ID.dump
python -m automation.lab --format json recovery restore --directory "$HOME/phase5-safe-backups" --archive backup-REPLACE_WITH_ACTUAL_ID.dump
```

`verify` checks the archive contents against its manifest without Docker. `validate` additionally checks that the recorded restoration test succeeded (it does not repeat restoration). `restore` repeats a real isolated restoration in a new disposable environment and verifies record counts and fingerprints. `create` itself validates the written archive, runs isolated restoration, and copies only verified synthetic backup bytes to the requested directory. Retention of copied user-owned archives is manual; automatic three-archive retention applies only inside the temporary lab. These archives are not encrypted; keep them private and delete them when no longer needed.

CI runs the public Bash launcher through create, verify, validate, and restore with disposable data. It compares the saved checksum and schema evidence, and requires a truncated copy to fail verify, validate, and restore with redacted JSON and exit 3. The workflow also interrupts an observed application outage with SIGTERM. It checks the exact disposable Compose project for remaining containers, networks, volumes, and temporary state. Inspect `phase5-recovery-acceptance.jsonl` from the candidate's workflow before treating these checks as verified.

## Templates

### Incident report

- Incident ID (synthetic), title, severity, impact and scope
- Detected at (UTC), detection source, acknowledged at, commander
- Timeline (UTC): evidence, decision, actor, timestamp and confidence
- Symptom, hypothesis, commands, redacted logs and measured metrics
- Escalation recipient, trigger, acknowledgement, handoff and owner
- Containment, remediation, recovery validation and rollback
- Expected results compared with actual results
- RTO/RPO objectives separate from observed detection/recovery seconds
- Root cause with supporting evidence and remaining unknowns
- Preventive actions, due dates and closure approver

### Handoff

State: service status; alert state; impact; current working hypothesis; actions taken; outstanding risks; immediate next safe step; escalation contact and time; links to evidence. Do not include credentials or raw dumps.

### Blameless postmortem

State what happened, timeline, contributing system conditions, recovery actions, what worked, what hindered detection, customer impact if actually measured, prevention actions and evidence limitations. Do not blame operators and do not fabricate events.

## Illustrative case studies — not yet executed

**Case A: Application stops.** Expected: probe fails, ServiceUnavailable fires and local notification is recorded. Expected recovery: restart app and verify HTTP success plus resolved notification. No observed time is claimed.

**Case B: Database unavailable.** Expected: independent database metric reports unavailable, application requests fail, investigation checks database health. Recovery: restart database and validate query and application. No observed time is claimed.

**Case C: Corrupt backup.** Expected: altered archive or digest rejected before restoration. Recovery: select another validated archive, restore to isolated DB and compare records. No actual corrupted archive was executed in this example.

## Operational safeguards and known limitations

No host-level network changes, actual CPU/memory/disk exhaustion, privileged Docker or socket mounts. Failure injection targets only allowed Compose services in a random disposable project. The public Phase 5 incident and recovery commands unwind their cleanup on catchable SIGTERM (exit 143). A hard process kill or kernel crash may bypass Python cleanup; such remnants need a reviewed project-scoped cleanup, never an indiscriminate prune. The observer retains the alert start time and fingerprint so each firing notification can be matched to its resolution. The exercise rejects occurrences that started before fault injection. Human acknowledgements are outside the automated exercise. Some exercises intentionally share mechanisms; they do not prove distinct real network or connection fault modes. No continuous enterprise traffic, real on-call response or audited recovery SLA is represented.

## Verified execution evidence (2026-12-02)

[GitHub Actions run 46939109201](https://github.com/javancur/data-center-homelab/actions/runs/46939109201), commit `ad5313f8f834898c0ce618c90640c68b59b8dc15`: 50 unit tests and all 12 incident exercises passed, including prior infrastructure and monitoring integration. Evidence artifact: `phase5-incident-evidence` (ID 15639703223).

| Case | Observed detection | Observed recovery | Validation |
|---|---:|---:|---|
| Application outage | 28.25 s | 10.10 s | Firing and resolved notifications verified |
| Database outage | 18.23 s | 10.09 s | Firing and resolved notifications verified |
| Backup restoration | Not measured | Not measured | 3 asset and 1 maintenance records; checksum, schema and fingerprint verified; source unchanged; truncated archive rejected |

These are historical observations for that exact commit, not production SLA evidence or proof of subsequent commits. Monitoring-target notification delivery was not verified. TCP/DNS/authentication tests are negative diagnostics, not service outages. No human acknowledgement or RPO measurement was recorded.
