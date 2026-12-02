# Interview practice
- Why can a TCP connection succeed while HTTP fails? Transport is reachable but application protocol or handler can fail.
- Does localhost resolution prove DNS works? No; NSS may resolve from local files.
- Why inspect cgroups? Container quotas can be lower than host capacity.
- Why use a threshold instead of exhausting memory? It tests alert logic without disrupting other workloads.
- What does mode 0600 mean? Owner read/write, no group or other permissions.
- Why distinguish process exit from service recovery? A replacement process must be validated independently.
- Is RAID a backup? No; it does not protect against deletion or all correlated failures.
- What is the first step before replacing a FRU? Verify authorization, asset identity, safety and redundancy.
