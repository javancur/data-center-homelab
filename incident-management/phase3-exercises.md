# Phase 3 exercises
Run `python3 -m infrastructure.integration` to execute all scenarios in a disposable project. Expected observations below are simulated example tickets, not actual execution records. CI logs provide actual evidence. Never inject faults into the persistent project.

## web-failure
Symptoms: HTTP unavailable. Diagnostic: inspect scoped health and HTTP probe or archive checks. Injected root cause: web stopped. Remediation: start web. Rollback: return to known-good Compose configuration and start dependencies. Validation: HTTP healthy. Cleanup: disposable project down with its own volume only. Example incident SIM-P3-1 (simulated): lab-only impact; cause web stopped; action start web; expected closure evidence HTTP healthy; escalate if validation fails.

## app-termination
Symptoms: proxy failure. Diagnostic: inspect scoped health and HTTP probe or archive checks. Injected root cause: app stopped. Remediation: start app. Rollback: return to known-good Compose configuration and start dependencies. Validation: HTTP healthy. Cleanup: disposable project down with its own volume only. Example incident SIM-P3-2 (simulated): lab-only impact; cause app stopped; action start app; expected closure evidence HTTP healthy; escalate if validation fails.

## database-connectivity
Symptoms: application unavailable. Diagnostic: inspect scoped health and HTTP probe or archive checks. Injected root cause: db stopped. Remediation: start db. Rollback: return to known-good Compose configuration and start dependencies. Validation: HTTP healthy. Cleanup: disposable project down with its own volume only. Example incident SIM-P3-3 (simulated): lab-only impact; cause db stopped; action start db; expected closure evidence HTTP healthy; escalate if validation fails.

## incorrect-configuration
Symptoms: nginx config test fails. Diagnostic: inspect scoped health and HTTP probe or archive checks. Injected root cause: missing config file. Remediation: retain known-good config. Rollback: return to known-good Compose configuration and start dependencies. Validation: live HTTP unaffected. Cleanup: disposable project down with its own volume only. Example incident SIM-P3-4 (simulated): lab-only impact; cause missing config file; action retain known-good config; expected closure evidence live HTTP unaffected; escalate if validation fails.

## health-check-failure
Symptoms: app unhealthy. Diagnostic: inspect scoped health and HTTP probe or archive checks. Injected root cause: db stopped. Remediation: restore dependencies. Rollback: return to known-good Compose configuration and start dependencies. Validation: HTTP healthy. Cleanup: disposable project down with its own volume only. Example incident SIM-P3-5 (simulated): lab-only impact; cause db stopped; action restore dependencies; expected closure evidence HTTP healthy; escalate if validation fails.

## dependency-failure
Symptoms: upstream unavailable. Diagnostic: inspect scoped health and HTTP probe or archive checks. Injected root cause: web started without app. Remediation: normal Compose up. Rollback: return to known-good Compose configuration and start dependencies. Validation: HTTP healthy. Cleanup: disposable project down with its own volume only. Example incident SIM-P3-6 (simulated): lab-only impact; cause web started without app; action normal Compose up; expected closure evidence HTTP healthy; escalate if validation fails.

## persistent-storage
Symptoms: service offline. Diagnostic: inspect scoped health and HTTP probe or archive checks. Injected root cause: containers removed. Remediation: recreate with named volume. Rollback: return to known-good Compose configuration and start dependencies. Validation: inserted record persists. Cleanup: disposable project down with its own volume only. Example incident SIM-P3-7 (simulated): lab-only impact; cause containers removed; action recreate with named volume; expected closure evidence inserted record persists; escalate if validation fails.

## backup-restoration
Symptoms: archive and source counts. Diagnostic: inspect scoped health and HTTP probe or archive checks. Injected root cause: restore needed. Remediation: restore isolated database. Rollback: return to known-good Compose configuration and start dependencies. Validation: counts and checksum match. Cleanup: disposable project down with its own volume only. Example incident SIM-P3-8 (simulated): lab-only impact; cause restore needed; action restore isolated database; expected closure evidence counts and checksum match; escalate if validation fails.
