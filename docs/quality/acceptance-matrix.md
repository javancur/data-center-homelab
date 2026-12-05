# Acceptance matrix

Mandatory for every phase. Copy the column structure for future phases and assign stable IDs. Split requirements further wherever evidence differs. Status values: PASS, FAIL, BLOCKED, NOT VERIFIED. See [Definition of Done](definition-of-done.md).

## Phase 5 — initial audit snapshot

Historical evidence: [run 46939109201](https://github.com/javancur/data-center-homelab/actions/runs/46939109201), SHA `ad5313f8f834898c0ce618c90640c68b59b8dc15`, 50 unit tests, 12 exercises, artifact upload ID 15639703223. Logs were inspected; artifact contents have not independently been inspected. New policy commits require fresh validation. All rows remain NOT VERIFIED for the new candidate until independently audited; historical successes are not erased.

| ID | Requirement | Implementation / function | Automated test | Actual execution evidence | Status | Known limitations / next action |
|---|---|---|---|---|---|---|
| P5-01 | Baseline audit and Phase 4 reuse | AGENTS.md; infrastructure/manage.py; monitoring/control.py | Phase 1–4 CI | Prior run passed; main CI owner-confirmed | NOT VERIFIED | Independent exact main run audit outstanding |
| P5-02a | Lifecycle, severity, escalation | documentation/phase5.md; automation/incidents.py:classify | tests/test_recovery.py:IncidentTests | 50 tests historical | NOT VERIFIED | Review severity examples and objectives |
| P5-02b | Report, timeline, escalation, handoff, postmortem templates | automation/reporting.py:report_template; documentation/phase5.md | Dedicated template test not established | No direct evidence | NOT VERIFIED | Template coverage audit |
| P5-03.1 | application exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: application passed | NOT VERIFIED | Latest-head evidence pending |
| P5-03.2 | database exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: database passed | NOT VERIFIED | Latest-head evidence pending |
| P5-03.3 | proxy exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: proxy passed | NOT VERIFIED | Latest-head evidence pending |
| P5-03.4 | crash exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: crash passed | NOT VERIFIED | Latest-head evidence pending |
| P5-03.5 | network exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: network passed | NOT VERIFIED | Negative diagnostic, not actual service outage |
| P5-03.6 | dns exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: dns passed | NOT VERIFIED | Negative diagnostic, not actual service outage |
| P5-03.7 | cpu exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: cpu passed | NOT VERIFIED | Synthetic metric only |
| P5-03.8 | memory exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: memory passed | NOT VERIFIED | Synthetic metric only |
| P5-03.9 | disk exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: disk passed | NOT VERIFIED | Synthetic metric only |
| P5-03.10 | connection exercise | automation/incidents.py:exercise, AUTHENTICATION_PROBE | test_connection_exercise_requires_postgres_password_rejection; python -m automation.incidents | 28P01 and pinned-server FATAL accepted; refusal, DNS, timeout and other SQLSTATE rejected in unit coverage | NOT VERIFIED | Exact-head integration pending; scoped credential diagnostic |
| P5-03.11 | monitoring exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: monitoring passed | NOT VERIFIED | Receiver notification not verified |
| P5-03.12 | restore exercise | automation/incidents.py:exercise | python -m automation.incidents | Historical JSON result: restore passed | NOT VERIFIED | Latest-head evidence pending |
| P5-03.13 | Per-scenario commands, symptoms, cause, recovery, cleanup and expected/actual | documentation/phase5.md; automation/incidents.py:exercise | Suite and documentation review | Historical JSON results | NOT VERIFIED | Full per-scenario runbook audit |
| P5-04a | Timestamped backup, manifest, checksum, integrity | infrastructure/manage.py:phase5_backup; infrastructure/recovery.py:load,validate | tests/test_recovery.py:RecoveryTests | Historical restore JSON checksum verified | NOT VERIFIED | Timestamp in manifest; filename random |
| P5-04b | Isolated restoration, schema/records, original unchanged | infrastructure/recovery.py:restore | RecoveryTests; incident restore | Historical counts [3,1], schema/fingerprint/source verified | NOT VERIFIED | Schema coverage limited |
| P5-04c | Corruption, incomplete archive, failed restore and retention | infrastructure/recovery.py:validate,restore; infrastructure/manage.py:retain_phase5_backups | RecoveryTests; incident restore | Historical truncated archive rejected | NOT VERIFIED | Retention and actual failed restore audit |
| P5-05a | RTO/RPO definitions and objectives | documentation/phase5.md | Documentation review | Historical report fields null | NOT VERIFIED | No achieved objectives or RPO measurement |
| P5-05b | Actual detection/recovery timings; MTTD/MTTA/MTTR limits | automation/incidents.py:exercise; documentation/phase5.md | Incident suite | Historical application 28.25s detection / 10.10s recovery | NOT VERIFIED | No acknowledgement or aggregate claims |
| P5-06a | Prometheus/Grafana/Alertmanager integration and dashboard | monitoring/control.py; monitoring/dashboards/incident.json | Phase 4 and 5 integration | Historical jobs passed | NOT VERIFIED | Dashboard audit pending |
| P5-06b | Firing, resolved, notifications and stale evidence | automation/incidents.py:exercise, notification_occurrences; monitoring/observer/server.py:Handler.do_POST | test_exercise_correlates_firing_and_resolved_notifications; incident suite | Delayed firing and resolution, mismatched fingerprint and missing start rejected in unit coverage | NOT VERIFIED | Exact-head integration pending; observer outage receiver unavailable |
| P5-07a | Incident list/run/report/all CLI | automation/lab.py; automation/reporting.py:report_template | IncidentTests; CLI tests to audit | Historical suite passed | NOT VERIFIED | Direct CLI coverage pending |
| P5-07b | Backup create/verify/restore/validate CLI; JSON/errors/timeouts | infrastructure/recovery_cli.py:workflow; automation/lab.py | RecoveryTests; infrastructure/recovery_integration.py:recovery_roundtrip | Exact-head public CLI artifact pending | NOT VERIFIED | Confirm all four commands and corrupt input rejection in CI |
| P5-08 | Documentation, three evidence case studies, interview and roadmap | README.md; documentation/phase5.md; documentation/phase5-interview.md | Documentation review | Historical run cited in phase5.md | NOT VERIFIED | Reconcile illustrative and actual examples |
| P5-09a | Isolation, synthetic data, no privileged/public exposure, preserve phases | automation/incidents.py:run_suite; infrastructure/compose.yaml; monitoring/compose.yaml | Phase 1–5 integration | Historical jobs passed | NOT VERIFIED | Independent security review pending |
| P5-09b | Credentials, filesystem, bounded operations, cleanup on failure/interruption | infrastructure/recovery.py:read_private_file; automation/incidents.py:run_suite | RecoveryTests; IncidentTests; Phase5TerminationTests; infrastructure/recovery_integration.py:interrupted_run | Exact-head live SIGTERM artifact pending | NOT VERIFIED | Confirm project containers, networks, volumes and temporary state removed; SIGKILL excluded |
| P5-10 | Existing workflow, full lint/compile/unit/integration, no bypass |  .github/workflows/ci.yml; tests/test_recovery.py | validate job | Historical 50 tests and 12 exercises passed | NOT VERIFIED | Latest head CI pending |
| P5-11 | All acceptance gates verified | docs/quality/definition-of-done.md | Q01–Q10 audit | Historical green CI only | NOT VERIFIED | All mandatory rows must PASS |
| P5-12 | Final report, PR, exact SHA, evidence and no merge | PR #5; docs/quality/acceptance-matrix.md | PR inspection | Draft PR exists | NOT VERIFIED | Final report and exact-head verification pending |

## Quality gates

| ID | Implementation / reference | Test or review | Actual evidence | Status | Limitations |
|---|---|---|---|---|---|
| Q01 | definition-of-done.md | Gate audit | Historical evidence only; candidate audit pending | NOT VERIFIED | See gate definition and Phase 5 rows |
| Q02 | definition-of-done.md | Gate audit | Historical evidence only; candidate audit pending | NOT VERIFIED | See gate definition and Phase 5 rows |
| Q03 | definition-of-done.md | Gate audit | Historical evidence only; candidate audit pending | NOT VERIFIED | See gate definition and Phase 5 rows |
| Q04 | definition-of-done.md | Gate audit | Historical evidence only; candidate audit pending | NOT VERIFIED | See gate definition and Phase 5 rows |
| Q05 | definition-of-done.md | Gate audit | Historical evidence only; candidate audit pending | NOT VERIFIED | See gate definition and Phase 5 rows |
| Q06 | definition-of-done.md | Gate audit | Historical evidence only; candidate audit pending | NOT VERIFIED | See gate definition and Phase 5 rows |
| Q07 | definition-of-done.md | Gate audit | Historical evidence only; candidate audit pending | NOT VERIFIED | See gate definition and Phase 5 rows |
| Q08 | definition-of-done.md | Gate audit | Historical evidence only; candidate audit pending | NOT VERIFIED | See gate definition and Phase 5 rows |
| Q09 | definition-of-done.md | Gate audit | Historical evidence only; candidate audit pending | NOT VERIFIED | See gate definition and Phase 5 rows |
| Q10 | definition-of-done.md | Gate audit | Historical evidence only; candidate audit pending | NOT VERIFIED | See gate definition and Phase 5 rows |

Final exact-head dispositions and artifact inspection results must be recorded in PR #5 after validation. No merge without owner approval.
