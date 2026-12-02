"""Report structures for reproducible virtual incident investigations."""
from automation.incidents import SCENARIOS, classify, utc
from infrastructure.manage import LabError

DETAILS = {
    "application": ("Application unavailable", "ServiceUnavailable", "app health, proxy response, scoped logs"),
    "database": ("PostgreSQL unavailable", "DatabaseUnavailable", "independent SQL probe and db health"),
    "proxy": ("Nginx ingress unavailable", "ServiceUnavailable", "Nginx status and HTTP probe"),
    "crash": ("App container terminated", "ServiceUnavailable", "container exit state and restart policy"),
    "network": ("Controlled TCP refusal", "none", "connection attempt on unused loopback port"),
    "dns": ("Reserved DNS name unresolvable", "none", "getaddrinfo and service-name resolution"),
    "cpu": ("Synthetic CPU pressure", "SyntheticCPU", "observer synthetic metric and alert state"),
    "memory": ("Synthetic memory pressure", "SyntheticMemory", "observer synthetic metric and alert state"),
    "disk": ("Synthetic low disk free ratio", "SyntheticDisk", "observer synthetic metric and alert state"),
    "connection": ("Invalid PostgreSQL credential", "none", "isolated authentication rejection"),
    "monitoring": ("Prometheus observer target unavailable", "MonitoringTargetFailure", "Prometheus target health"),
    "restore": ("Restore proof required", "none", "checksum, manifest and recovered record fingerprint"),
}


def report_template(name):
    if name not in SCENARIOS:
        raise LabError("unknown incident")
    title, alert, diagnostic = DETAILS[name]
    return {
        "incident": name,
        "title": title,
        "severity": classify(name),
        "status": "illustrative_unexecuted",
        "created_at_utc": utc(),
        "impact": "not measured",
        "incident_commander": "not assigned",
        "timeline": [],
        "acknowledged_at_utc": None,
        "expected_alert": alert,
        "diagnostic_plan": diagnostic,
        "detected_at_utc": None,
        "contained_at_utc": None,
        "recovered_at_utc": None,
        "validation": "not executed",
        "root_cause": "not established",
        "observations": [],
        "escalation": {"reason": "not assessed", "recipient": "unassigned"},
        "handoff": {"owner": "unassigned", "next_action": "run isolated exercise"},
        "preventive_actions": [],
        "closure": {"approved": False},
        "rto_objective_seconds": None,
        "rpo_objective_seconds": None,
        "mtta_seconds": None,
        "measured_detection_seconds": None,
        "measured_recovery_seconds": None,
    }
