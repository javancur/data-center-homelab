"""Unified Phase 2 CLI."""
import argparse
import json
import math
import subprocess

from infrastructure.manage import action, LabError
from infrastructure.recovery_cli import workflow as recovery_workflow
from monitoring.control import action as monitoring_action
from automation.exercises import NAMES, exercise
from automation.incidents import SCENARIOS, run_suite
from automation.reporting import report_template
from automation.termination import interruptible_cli
from linux.diagnostics import diagnostics, permissions, service
from networking.diagnostics import connectivity


def percent(value):
    number = float(value)
    if not math.isfinite(number) or not 0 < number <= 100:
        raise argparse.ArgumentTypeError("threshold must be in (0, 100]")
    return number


def port_number(value):
    number = int(value)
    if not 1 <= number <= 65535:
        raise argparse.ArgumentTypeError("invalid port")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    sub = parser.add_subparsers(dest="command", required=True)
    diag = sub.add_parser("diagnostics")
    for key in ("cpu", "memory", "disk"):
        diag.add_argument("--" + key, type=percent, default=85)
    sub.add_parser("permissions").add_argument("path")
    sub.add_parser("service").add_argument("unit")
    sub.add_parser("network").add_argument("port", type=port_number)
    sub.add_parser("exercise").add_argument("name", choices=(*NAMES, "all"))
    sub.add_parser("infra").add_argument("action", choices=("setup", "start", "stop", "restart", "status", "resources", "logs", "backup"))
    sub.add_parser("monitoring").add_argument("action", choices=("start", "stop", "status", "validate", "resources"))
    incident = sub.add_parser("incident")
    incident.add_argument("name", choices=("list", "all", "report", *SCENARIOS))
    incident.add_argument("--scenario", choices=tuple(SCENARIOS))
    recovery = sub.add_parser("recovery")
    recovery.add_argument("action", choices=("create", "verify", "restore", "validate"))
    recovery.add_argument("--directory", required=True)
    recovery.add_argument("--archive")
    args = parser.parse_args()
    if args.command in ("incident", "recovery"):
        return interruptible_cli(lambda: run(args))
    return run(args)


def run(args):
    code = 0
    try:
        if args.command == "diagnostics":
            report = diagnostics({k: getattr(args, k) for k in ("cpu", "memory", "disk")})
            if "unknown" in report["health"].values() or report["inventory"]["unavailable_sections"]:
                code = 3
            elif "warning" in report["health"].values():
                code = 1
        elif args.command == "permissions":
            report = permissions(args.path)
        elif args.command == "service":
            report = service(args.unit)
            code = 0 if report["state"] == "active" else 3 if report["state"] == "unavailable" else 1
        elif args.command == "network":
            report = connectivity(args.port)
            code = 0 if all(report[k] for k in (
                "local_name_resolution", "tcp_connected", "http_ok")) else 1
        elif args.command == "monitoring":
            report, code = monitoring_action(args.action)
        elif args.command == "incident":
            if args.name == "list":
                report = {"incidents": list(SCENARIOS)}
            elif args.name == "report":
                if args.scenario is None:
                    raise LabError("incident report requires --scenario")
                report = report_template(args.scenario)
            else:
                report = run_suite(SCENARIOS if args.name == "all" else (args.name,))
        elif args.command == "recovery":
            report = recovery_workflow(args.action, args.directory, args.archive)
        elif args.command == "infra":
            report, code = action(args.action)
        else:
            results = [exercise(n) for n in (NAMES if args.name == "all" else (args.name,))]
            report = {"results": results}
            code = 0 if all(r["passed"] for r in results) else 1
    except (OSError, ValueError, TimeoutError, LabError, subprocess.SubprocessError):
        report = {"error": "operation unavailable or timed out"}
        code = 3
    if args.format == "json":
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        for key, value in report.items():
            print(f"{key}: {json.dumps(value, sort_keys=True)}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
