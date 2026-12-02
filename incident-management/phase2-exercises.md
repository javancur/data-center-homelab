# Phase 2 break-fix exercises
Run each with `bash automation/lab.sh --format json exercise NAME`. Examples below are completed **simulated example tickets**, not claims of historical incidents. Actual execution evidence is the CLI result and CI logs. Resource and DNS alert inputs are synthetic; other probes operate on isolated virtual fixtures.

## unreachable-service
- Symptoms: TCP connection refused.
- Diagnostic steps: Probe reserved non-listening port.
- Expected observation: TCP false.
- Remediation: Start isolated HTTP service.
- Rollback/cleanup: Close service and reserved socket.
- Validation: HTTP 200.
- Operational purpose: distinguish no listener from unrelated failures and verify recovery.
- Completed simulated example incident SIM-P2-1: impact limited to lab fixture; symptom TCP connection refused; diagnostic observation TCP false; root cause No listener; remediation Start isolated HTTP service; validation HTTP 200; cleanup Close service and reserved socket; example status closed, no production impact. Escalate if actual validation fails.

## dns-failure
- Symptoms: Synthetic name missing.
- Diagnostic steps: Inspect isolated resolver table.
- Expected observation: Missing mapping.
- Remediation: Insert synthetic mapping.
- Rollback/cleanup: Discard table.
- Validation: Mapping resolves.
- Operational purpose: distinguish missing synthetic record from unrelated failures and verify recovery.
- Completed simulated example incident SIM-P2-2: impact limited to lab fixture; symptom Synthetic name missing; diagnostic observation Missing mapping; root cause Missing synthetic record; remediation Insert synthetic mapping; validation Mapping resolves; cleanup Discard table; example status closed, no production impact. Escalate if actual validation fails.

## permissions
- Symptoms: Owner read bit missing.
- Diagnostic steps: Inspect fixture mode.
- Expected observation: Owner read false.
- Remediation: Set fixture mode 0600.
- Rollback/cleanup: Remove temporary fixture.
- Validation: Owner read true.
- Operational purpose: distinguish incorrect mode from unrelated failures and verify recovery.
- Completed simulated example incident SIM-P2-3: impact limited to lab fixture; symptom Owner read bit missing; diagnostic observation Owner read false; root cause Incorrect mode; remediation Set fixture mode 0600; validation Owner read true; cleanup Remove temporary fixture; example status closed, no production impact. Escalate if actual validation fails.

## high-cpu
- Symptoms: Synthetic CPU threshold warning.
- Diagnostic steps: Run at most 50 ms CPU workload and evaluate modeled 90%.
- Expected observation: Warning at 80%.
- Remediation: Stop workload and evaluate modeled 10%.
- Rollback/cleanup: Discard model.
- Validation: Health ok.
- Operational purpose: distinguish modeled cpu pressure from unrelated failures and verify recovery.
- Completed simulated example incident SIM-P2-4: impact limited to lab fixture; symptom Synthetic CPU threshold warning; diagnostic observation Warning at 80%; root cause Modeled CPU pressure; remediation Stop workload and evaluate modeled 10%; validation Health ok; cleanup Discard model; example status closed, no production impact. Escalate if actual validation fails.

## memory-pressure
- Symptoms: Synthetic memory warning.
- Diagnostic steps: Allocate at most 1 MiB and evaluate modeled 90%.
- Expected observation: Warning at 80%.
- Remediation: Release allocation and evaluate modeled 10%.
- Rollback/cleanup: Discard model.
- Validation: Health ok.
- Operational purpose: distinguish modeled memory pressure from unrelated failures and verify recovery.
- Completed simulated example incident SIM-P2-5: impact limited to lab fixture; symptom Synthetic memory warning; diagnostic observation Warning at 80%; root cause Modeled memory pressure; remediation Release allocation and evaluate modeled 10%; validation Health ok; cleanup Discard model; example status closed, no production impact. Escalate if actual validation fails.

## storage-warning
- Symptoms: Synthetic capacity warning.
- Diagnostic steps: Write 1 MiB temporary file and evaluate modeled 90%.
- Expected observation: Warning at 80%.
- Remediation: Remove temporary directory and evaluate modeled 10%.
- Rollback/cleanup: Automatic temporary cleanup.
- Validation: Health ok.
- Operational purpose: distinguish modeled capacity pressure from unrelated failures and verify recovery.
- Completed simulated example incident SIM-P2-6: impact limited to lab fixture; symptom Synthetic capacity warning; diagnostic observation Warning at 80%; root cause Modeled capacity pressure; remediation Remove temporary directory and evaluate modeled 10%; validation Health ok; cleanup Automatic temporary cleanup; example status closed, no production impact. Escalate if actual validation fails.

## wrong-port
- Symptoms: Client targets wrong port.
- Diagnostic steps: Compare reserved port with running service.
- Expected observation: TCP false on wrong port.
- Remediation: Use actual ephemeral service port.
- Rollback/cleanup: Close both sockets.
- Validation: HTTP 200.
- Operational purpose: distinguish incorrect port from unrelated failures and verify recovery.
- Completed simulated example incident SIM-P2-7: impact limited to lab fixture; symptom Client targets wrong port; diagnostic observation TCP false on wrong port; root cause Incorrect port; remediation Use actual ephemeral service port; validation HTTP 200; cleanup Close both sockets; example status closed, no production impact. Escalate if actual validation fails.

## process-termination
- Symptoms: Child exits unexpectedly.
- Diagnostic steps: Inspect owned child exit status.
- Expected observation: Nonzero exit.
- Remediation: Launch replacement child.
- Rollback/cleanup: Reap both children.
- Validation: Replacement exits zero.
- Operational purpose: distinguish simulated termination from unrelated failures and verify recovery.
- Completed simulated example incident SIM-P2-8: impact limited to lab fixture; symptom Child exits unexpectedly; diagnostic observation Nonzero exit; root cause Simulated termination; remediation Launch replacement child; validation Replacement exits zero; cleanup Reap both children; example status closed, no production impact. Escalate if actual validation fails.
