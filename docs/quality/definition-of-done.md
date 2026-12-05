# Mandatory Definition of Done

Applies to every assigned phase, including Phase 5. All gates are mandatory. Green CI alone is insufficient.

| Gate | Required evidence |
|---|---|
| Q01 Requirements | Stable identifiers for every requirement and subcriterion; complete acceptance matrix |
| Q02 Implementation | File/function traceability; independent correctness and regression audit |
| Q03 Security | Credential redaction, least privilege, safe input and filesystem handling; resolve blocking findings |
| Q04 Operational safety | Bounded isolated exercises, source preservation, failure/interruption cleanup evidence |
| Q05 Tests | Relevant unit and real integration tests; preserve previous phase checks |
| Q06 CI | Inspect completed successful required jobs and logs for exact latest PR head SHA |
| Q07 Artifacts | Inspect generated artifacts for completeness, provenance, redaction and consistency with logs |
| Q08 Documentation | Commands, architecture, limitations and measured evidence agree with implementation |
| Q09 Review | Inspect review submissions and threads; resolve blocking findings and repeat validation |
| Q10 Closure | Final matrix and evidence in PR; all mandatory requirements PASS; human approval before merge |

## Status semantics

PASS: criterion independently verified by relevant implementation review and actual execution evidence for the candidate revision. For documentation-only criteria, direct inspection is acceptable with an explicit reason why an execution test is not applicable.
FAIL: observed defect or unmet criterion.
BLOCKED: verification or implementation prevented by a specific unresolved dependency; record owner and next action.
NOT VERIFIED: evidence missing, incomplete, stale or not inspected.

Historical successes are useful but cannot establish latest-head PASS. Do not fabricate tests or mark unsupported criteria passed. Record limitations even for passing criteria. Split compound requirements into independently verifiable rows. Never use a limitation to silently waive a mandatory requirement.

## Review loop

Implement, self-review, test, push, inspect exact-head CI and artifacts, correct defects, inspect review comments, update matrix and PR. Repeat with bounded retries (reassess after three unsuccessful attempts at the same failure). Escalate only genuine blockers. Keep PR draft while any mandatory gate is FAIL, BLOCKED or NOT VERIFIED. Never merge without explicit owner approval.

Record final exact head SHA and evidence in the PR body after CI finishes; do not create endless documentation-only commits to record their own SHA. The committed matrix is a versioned audit snapshot; the PR must carry the final exact-head disposition and any updates.
