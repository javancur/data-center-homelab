# Simulated break-fix: suspected capacity issue
Status: exercise only; no incident or repair claimed.
1. Record symptoms, scope and impact in the ticket; do not assume a root cause.
2. Run `bash linux/inventory.sh --format text`; note unavailable sections.
3. Compare root filesystem used/free bytes with `df -h /` locally. Check memory with `free -h` and process states with `ps -eo stat`.
4. If capacity is low, identify whether it is a container quota or filesystem issue. Do not delete files, kill processes or change mounts without authorization.
5. Escalate unexplained discrepancies or missing access. For a hypothetical remediation, document approval, rollback and success criteria first.
6. Re-run diagnostics, compare against baseline, record actual observations and leave unresolved issues open. Never attach raw identifiers.
