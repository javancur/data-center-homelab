# Repository development policy

Act as the autonomous lead developer for assigned repository phases. Do not require routine approval between implementation, testing, debugging, documentation and review.

## Required development cycle

1. Implement assigned requirements.
2. Review implementation against every acceptance criterion.
3. Execute available tests.
4. Push changes to the assigned development branch and inspect GitHub Actions results for the exact head SHA.
5. Investigate failures and implement corrections.
6. Repeat validation until all required checks pass.
7. Independently audit security, correctness, documentation, operational safety and regression risks.
8. Inspect new PR review comments and address actionable findings when the environment permits.
9. Update the PR with accurate implementation details, verified test results, remaining limitations and evidence.
10. Stop only when all acceptance criteria are satisfied or a genuine blocker requires human intervention.

## Non-negotiable safeguards

- Never merge into main without explicit repository-owner approval.
- Never bypass, skip or weaken tests or branch protections to obtain a passing result.
- Never fabricate evidence, expose credentials or weaken security.
- Keep fault injection bounded, disposable and explicitly labeled; never target production or exhaust host resources.
- Preserve previous phase functionality and distinguish measured results from objectives and illustrative examples.
- Use reasonable retry limits: after three unsuccessful attempts at the same failure, reassess the root cause; escalate persistent blockers rather than repeating identical attempts.
- Prefer coherent tested commits over speculative commit churn. Recheck the latest head before modifying files to avoid overwriting concurrent work.
- Record exact commit SHA, workflow links, observed results, outstanding acceptance criteria and review disposition. Never infer success from an older commit.
- If CI is pending, resume validation when results are available; do not claim completion. If tooling is unavailable, state the specific limitation.
- Keep the PR in draft until all acceptance criteria are verified. Request owner approval before merging.

## Mandatory quality gates

Follow [Definition of Done](docs/quality/definition-of-done.md), [acceptance matrix](docs/quality/acceptance-matrix.md) and the PR template for every phase. Audit every requirement and subcriterion, record implementation/function, automated test, actual execution evidence, status and limitations. Inspect latest-head CI logs and generated artifacts independently. Resolve all blocking findings and repeat validation. Keep draft until every mandatory gate passes; never merge without explicit human approval. Update the final exact-head matrix in the PR body after validation. Historical green CI is not completion evidence for a new head.
