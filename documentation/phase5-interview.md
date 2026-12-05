# Phase 5 — Incident response and disaster recovery interview practice

These are explanations of techniques practiced in a disposable virtual homelab. Do not present the exercises as production operations.

1. **What is an incident?** An event that degrades availability, correctness, security, or operational service objectives.
2. **What is triage?** Establish impact, scope, severity, current symptom and immediate risks before modifying systems.
3. **SEV-1 vs SEV-3?** SEV-1 affects critical service broadly and requires immediate coordination; SEV-3 is limited degradation with longer objectives.
4. **How do you select severity?** Use blast radius, business impact, data integrity and duration; reassess as evidence changes.
5. **Incident commander responsibilities?** Coordinate roles, timeline, communications, escalation and risk decisions.
6. **What belongs in a handoff?** Current status, impacted systems, hypothesis, actions, owner, outstanding risks and next steps.
7. **What is containment?** Limiting further harm before full root cause or repair is confirmed.
8. **What is a reversible change?** A remediation with a tested rollback and known scope.
9. **Why use a timeline?** Distinguish observation timestamps, decisions and causation during review.
10. **How is root cause different from trigger?** A trigger starts the event; root causes are underlying conditions that allowed it to become impactful.
11. **Why blameless postmortems?** Identify systemic improvements without discouraging honest reporting.
12. **What is RTO?** Maximum planned time to restore a service after an event; not necessarily achieved restoration time.
13. **What is RPO?** Maximum acceptable point-in-time data loss, often bounded by backup cadence.
14. **What is MTTD?** Mean elapsed time to detect incidents across a defined measured set.
15. **What is MTTA?** Mean elapsed time to acknowledge incidents; cannot be computed without real acknowledgement timestamps.
16. **What is MTTR?** Mean elapsed time to restore across incidents; single recovery measurement is not an aggregate mean.
17. **How do you validate backups?** Check header, size and checksum, inspect archive, restore into isolation, compare dataset fingerprints and counts.
18. **Does successful pg_dump prove recovery?** No. Restoration, schema integrity, records and source immutability must be verified.
19. **Why not restore into the source database?** Avoid loss of primary data, unexpected service impact and overwrite mistakes.
20. **How do you handle a corrupt archive?** Reject before restoration, preserve logs, inspect other known-good copies and document the evidence.
21. **What does SHA-256 verify?** Byte-for-byte agreement with a recorded digest; without a trusted signer, it does not guarantee authenticity against a malicious editor.
22. **How do you handle privilege separation?** Dedicated monitoring reader, limited scope, no superuser where unnecessary.
23. **What is a synthetic alert?** A controlled metric forcing a threshold for test purposes, not a real resource-pressure incident.
24. **How do you avoid false-positive alert tests?** Check preconditions and require a firing notification whose alert started during the exercise and match its start time and fingerprint to the resolved notification.
25. **Why use fresh disposable Compose projects?** To isolate synthetic faults and data from the normal lab and simplify scoped cleanup.
26. **Why does hard termination matter?** SIGKILL cannot run `finally`; incident tooling must document/manual reconcile any orphaned disposable resources.
27. **What is a safe network simulation?** A refused connection to a known unbound virtual endpoint; not a dangerous host-level firewall change.
28. **How do you diagnose database authentication?** Confirm safe rejection with deliberately invalid credentials while an independent valid monitor continues to succeed.
29. **What would you escalate?** Confirmed integrity risk, broad outage, unmet response objective, missing authority or inability to restore safely.
30. **What is the difference between exercise evidence and actual operations?** Exercise evidence is reproducible but constrained by virtual topology, synthetic load and scope; it is not production reliability evidence.

## Practice narrative

Describe the hypothesis, instrumented signal, scoped intervention, recovery action and exact data-verification evidence. Explicitly state when a CI run has not completed, when the trigger is simulated, and when you lack physical hardware or production access. Do not invent MTTD/MTTA/MTTR, RTO/RPO achievements, service-level agreements or successful recoveries.
