# Phase 4 monitoring

Optional virtual lab. No physical server or production experience is claimed.

```mermaid
flowchart LR
  Web --> App --> DB
  Observer --> Web
  Prometheus --> Observer
  Prometheus --> Alertmanager --> Observer
  Grafana --> Prometheus
```

## SOP
Run python -m automation.lab monitoring start, then monitoring status.
Open localhost:13000 for Grafana (admin, password in infrastructure/.local/grafana_password).
Prometheus is localhost:19090. Never forward these ports publicly.
Run monitoring validate to check configuration and rules. Stop with monitoring stop.
Phase 3 can run without the monitoring overlay. Do not use global prune.

## Alert investigation

### MOP
Record baseline, check target up, inspect the relevant dashboard, compare with service status and scoped logs, identify cause, restore service, verify health and alert resolution. Roll back by stopping monitoring services. For CPU/memory/disk alerts inspect scope and capacity; do not stress the host. For HTTP errors/latency inspect probe and app logs; for database alerts verify app and database separately. For target failure check observer status and scrape configuration.

## Scope and limitations
CPU/memory/uptime are container-visible Linux kernel views, not physical measurements; disk is observer filesystem capacity; network counters are observer namespace. HTTP rate/error/latency are active probes, not real user traffic. Database probe uses a separate lab_monitor login and SELECT 1; duration includes connection and query time, not full database performance statistics. Application counters include health requests and exclude metrics scrapes. No tracing backend. Prometheus retention 24h/128MB target (not a hard filesystem quota). Additional memory limits 640 MiB and CPU 1.4 cores; combined 1088 MiB and 2.65 cores. Allow several GB free disk for images and volumes. Grafana storage has no hard quota.

## Concepts
Metrics are numerical time series; logs are events; traces follow requests across services. Monitoring checks known conditions; observability supports investigating unknown conditions. PromQL rate(counter[1m]) estimates per-second increase. Golden signals: latency, traffic, errors, saturation. RED: rate, errors, duration. USE: utilization, saturation, errors. SLI is measured behavior; SLO is a target; SLA is an agreement. Availability = successful eligible requests / eligible requests. A 99.9% SLO permits 0.1% error budget. MTTD and MTTR are averages of measured detection and recovery durations. Reduce alert fatigue with actionable thresholds, duration and escalation. These concepts are documented, not all implemented.

## Simulated incident
Illustrative only: application unavailable, HTTP probe fails, inspect app and database, restart failed service, verify probe and resolved alert. No measured timings claimed.

## Alert-specific runbooks

| Alert | Investigate | Remediate and verify |
|---|---|---|
| HighCPU | Compare kernel-visible CPU and scoped Docker stats | Reduce lab workload; verify threshold clears |
| HighMemory | Compare available memory and container limits | Stop unnecessary lab workloads; verify recovery |
| LowDisk | Inspect observer capacity and lab volumes | Remove only known disposable lab artifacts; verify free capacity |
| ServiceUnavailable | Check web/app health and scoped logs | Restore failed service; verify HTTP 200 |
| HTTPErrorRate | Compare probe errors and application counters | Correct application or database fault; verify error ratio |
| HighLatency | Compare probe duration and database query duration | Resolve slow dependency; verify latency |
| DatabaseUnavailable | Check independent SELECT 1 and database logs | Start database and verify independent probe |
| MonitoringTargetFailure | Check Prometheus target error and service state | Restore exporter or target; verify up=1 |

Synthetic alerts use the same investigation concepts but reset the injected value instead of modifying host resources. Integration measures detection and recovery with monotonic clocks; no timings are claimed until execution. Application outage recovery also verifies local firing and resolved notifications. Container resource samples use the existing project-scoped CLI, not a continuous Docker exporter. No full PostgreSQL statistics exporter or distributed tracing is implemented.
