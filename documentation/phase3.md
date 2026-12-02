# Infrastructure operations
```mermaid
flowchart LR
  Host[Local host] --> Web[Nginx]
  Web --> App[Python API]
  App --> DB[PostgreSQL]
  DB --> Volume[(Named volume)]
```
Only web publishes a loopback port. App and database use Compose service DNS; backend network is internal. Nginx proxies HTTP, Python queries synthetic records, PostgreSQL persists them. Images are version-tagged, not digest locked. Compose health checks gate initial startup, not ongoing recovery. Restart policies handle process exits, not unhealthy status alone.

## SOP: startup and inspection
Run `bash infrastructure/lab.sh setup`, then `bash infrastructure/lab.sh start`, then `status` using the same launcher. Use `resources` for CPU/memory percentages and `logs` for sanitized recent line counts. Raw Docker logs are local-only; inspect with the project-scoped Compose command if authorized. Stop with `bash infrastructure/lab.sh stop`; named data remains. Restart recreates containers without deleting data. Never forward the port publicly.

## MOP: backup and recovery
Precheck healthy services and sufficient disk. Run `bash infrastructure/lab.sh backup`. It creates a private custom-format dump, verifies SHA-256 and archive listing, restores to a randomly named database, compares asset and maintenance counts and canonical ordered row SHA-256 fingerprints and drops only that database. Source counts remain unchanged. Abort on any failure; retain backup locally and escalate. The latest three successfully verified archives and checksum sidecars are retained; failed temporary archives are removed. This verifies the two lab tables, not arbitrary database objects. SQL examples in infrastructure/queries.sql are read-only.

## Commands and concepts
- Docker image: packaged filesystem and runtime configuration; container: running instance.
- Compose: declarative services, networks and volumes; up creates, down removes containers and networks.
- Named volume: persistent data independent of container lifecycle.
- pg_dump: logical archive; pg_restore: restore custom archive; pg_isready: server readiness, not application authentication.
- Nginx: reverse proxy; 502 indicates upstream failure, 503 may indicate application dependency failure.
- Docker stats: sampled resource usage; health status is not a complete service-level indicator.
- Docker access is effectively privileged on the host; use only an authorized existing daemon, no sudo or socket mounts.
- Budget: 448 MiB combined container memory limits, 1.25 CPU cores, 2 MiB logs per service, 16 MiB web tmpfs. Allow roughly 2 GiB free disk for images/builds and database. Named volumes have no portable hard quota; monitor capacity. PostgreSQL image initializes as root then drops to postgres; administrative operations use the bootstrap superuser; the application uses a separate read-only role and secret. Not production hardened.
- Credentials are generated in a private host directory; file is readable by container users through Compose bind-mounted secrets. No TLS on loopback lab. Do not share raw logs or state. No physical hardware work.

Existing Phase 3 volumes created before the role change require an authorized migration; initialization scripts only run on fresh volumes. Never delete an existing volume to upgrade. Secrets remain readable inside their intended containers, protected on the host by a private directory. Backup locking is local to the state directory.
