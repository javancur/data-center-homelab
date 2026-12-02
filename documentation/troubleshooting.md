# Troubleshooting decision tree
1. Establish impact and baseline; check whether issue is isolated. If unsafe or outside authorization, escalate.
2. Service unreachable? Check local name resolution, then TCP listener, then HTTP. If TCP fails, verify port and service state; if HTTP fails, inspect application health.
3. Access denied? Inspect mode and ownership; do not broaden permissions blindly.
4. Slow service? Compare CPU, memory and filesystem metrics against thresholds; distinguish host from cgroup scope.
5. Process absent? Verify exit status and approved restart procedure; never terminate unrelated processes.
6. Apply smallest authorized change, validate against baseline, roll back on failure, record evidence and escalate unresolved causes.
