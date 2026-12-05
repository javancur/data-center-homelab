"""Ownership and observed-outage regressions for the live Compose acceptance probe."""
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from infrastructure.recovery_integration import inspect_inventory, owned_app_snapshot

ROOT = Path("/tmp/private-ci-run")
PROJECT = "dch-phase3-123456789abc"


def row(state, health="none", project=PROJECT, source=None, destination="/run/secrets/app_password"):
    mounts = [{"Type": "bind", "Source": str(source or ROOT / "temp-state" / "app_password"),
               "Destination": destination}]
    return f"{project} {state} {health} {json.dumps(mounts)}"


class OwnershipTests(unittest.TestCase):
    def test_same_project_matches_are_not_ambiguous(self):
        self.assertEqual(owned_app_snapshot(ROOT, "\n".join([
            row("exited"), row("exited"), row("exited", "unhealthy"),
        ])), (PROJECT, False, True))

    def test_running_or_starting_app_prevents_outage_match(self):
        self.assertEqual(owned_app_snapshot(ROOT, "\n".join([
            row("exited"), row("running", "healthy"),
        ])), (PROJECT, True, False))
        self.assertEqual(owned_app_snapshot(ROOT, "\n".join([
            row("exited"), row("created"),
        ])), (PROJECT, False, False))

    def test_ambiguous_distinct_owned_projects_still_fail(self):
        with self.assertRaisesRegex(RuntimeError, "ambiguous disposable incident project"):
            owned_app_snapshot(ROOT, "\n".join([
                row("exited"), row("exited", project="dch-phase3-abcdef123456"),
            ]))

    def test_mount_must_match_intended_secret_and_private_directory(self):
        self.assertIsNone(owned_app_snapshot(ROOT, "\n".join([
            row("exited", source=ROOT.parent / "private-ci-run-other" / "state" / "app_password"),
            row("exited", destination="/tmp/other"),
            row("exited", project="dch-phase3"),
        ])))


class InspectInventoryTests(unittest.TestCase):
    def test_transient_disappearance_discards_partial_output(self):
        container = "987654321abc"
        for prefix in ("Error: No such object:", "Error response from daemon: No such container:"):
            result = subprocess.CompletedProcess([], 1, "partial output", f"{prefix} {container}\n")
            with self.subTest(prefix=prefix), patch(
                "infrastructure.recovery_integration.subprocess.run", return_value=result
            ):
                self.assertIsNone(inspect_inventory((container,), "format"))

    def test_genuine_errors_are_redacted_and_not_retryable(self):
        container = "987654321abc"
        errors = (
            (f"Error: No such object: {container}\npermission denied at a private path", "permission denied"),
            ("Cannot connect to the Docker daemon at a private path", "daemon unavailable"),
            ("template parsing error near a private value", "template error"),
            ("Error: No such object: 123456789abc", "unexpected CLI error"),
        )
        for stderr, category in errors:
            result = subprocess.CompletedProcess([], 1, "", stderr)
            with self.subTest(category=category), patch(
                "infrastructure.recovery_integration.subprocess.run", return_value=result
            ), self.assertRaisesRegex(RuntimeError, rf"{category}; exit 1"):
                inspect_inventory((container,), "format")
