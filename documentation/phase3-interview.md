# Infrastructure interview practice
1. **Image versus container?** Image is a packaged template; container is an isolated runtime instance.
2. **Why Compose?** It declares repeatable multi-service topology.
3. **Why reverse proxy?** It provides a stable entry point and forwards requests upstream.
4. **What is 502?** Proxy received an invalid upstream response or could not reach it.
5. **What is 503?** Service temporarily unavailable.
6. **Why internal network?** Limit direct external connectivity to backend services.
7. **Why loopback publish?** Restrict host access to local interfaces.
8. **Why service DNS?** Container addresses can change after recreation.
9. **What is a volume?** Persistent storage independent of a container writable layer.
10. **Does down delete volumes?** Not by default.
11. **What is readiness?** Ability to serve requests now.
12. **What is liveness?** Whether a process is alive or making progress.
13. **Does unhealthy restart automatically?** Not with Docker restart policy alone.
14. **Why dependency health gates?** Avoid initial startup before dependencies are ready.
15. **Why pg_dump?** Portable logical backup.
16. **Why custom format?** Supports pg_restore and selective restore.
17. **Why isolated restore?** Avoid overwriting source data.
18. **Why checksum?** Detect archive byte changes.
19. **Are equal counts enough?** No, validate content and constraints too.
20. **Why CPU limits?** Bound contention with other workloads.
21. **Why rotate logs?** Reduce disk exhaustion risk.
22. **Why no Docker socket mount?** Socket access can control the host daemon.
23. **Why avoid global prune?** It may remove unrelated resources.
24. **How verify recovery?** Check end-to-end request, dependency health and data integrity.
