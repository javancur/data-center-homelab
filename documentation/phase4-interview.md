# Monitoring interview preparation

1. **Prometheus?** Pull-based time-series collection.

2. **Grafana?** Queries data sources and visualizes results.

3. **Alertmanager?** Groups, routes and deduplicates alerts.

4. **Exporter?** Exposes metrics for scraping.

5. **Counter?** Monotonic value except resets.

6. **Gauge?** Value that can rise or fall.

7. **Histogram?** Bucketed observations used for quantiles.

8. **rate?** Per-second counter increase adjusted for resets.

9. **up?** Whether a scrape succeeded.

10. **Scrape interval?** Frequency of metric collection.

11. **Evaluation interval?** Frequency of rule evaluation.

12. **Alert for duration?** Condition must persist before firing.

13. **Pending?** Condition true but duration not met.

14. **Resolved?** Previously firing condition no longer active.

15. **SLI?** Measured service indicator.

16. **SLO?** Target for an indicator.

17. **SLA?** Service agreement.

18. **Error budget?** Allowed unreliability under SLO.

19. **RED?** Rate, errors, duration.

20. **USE?** Utilization, saturation, errors.

21. **Golden signals?** Latency, traffic, errors, saturation.

22. **MTTD?** Mean time to detect.

23. **MTTR?** Mean time to recover in this lab.

24. **Cardinality?** Number of distinct label combinations.

25. **Probe versus request metrics?** Probes measure synthetic requests, not user traffic.

26. **Container versus host?** Namespaces and cgroups constrain visibility; do not assume physical scope.