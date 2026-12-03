"""Ownership and observed-outage regressions for the live Compose acceptance probe."""
import json
import unittest
from pathlib import Path

from infrastructure.recovery_integration import owned_app_snapshot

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
