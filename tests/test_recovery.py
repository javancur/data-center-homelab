import hashlib
import json
import tempfile
from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from types import SimpleNamespace
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from infrastructure.manage import LabError
from infrastructure.recovery import digest, load, manifest_for, restore, validate, safe_archive
from infrastructure.recovery_cli import copy_backup, private_dir, workflow
from automation.incidents import AUTHENTICATION_PROBE, SCENARIOS, classify, exercise, require


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.data = b"PGDMP" + b"x" * 128
        self.fingerprint = hashlib.sha256(b"dataset").hexdigest()
        self.manifest = manifest_for(self.data, [3, 1], self.fingerprint)

    def test_manifest_roundtrip(self):
        self.assertEqual(self.manifest["sha256"], digest(self.data))
        self.assertTrue(validate(self.data, self.manifest))

    def test_truncated_and_corrupt_archive(self):
        for data in (b"", self.data[:-1], b"XXXXX" + self.data[5:],
                     self.data + b"damage"):
            with self.subTest(length=len(data)), self.assertRaises(LabError):
                validate(data, self.manifest)

    def test_metadata_tampering(self):
        for key, value in (("source_counts", [4, 1]), ("sha256", "f" * 64),
                           ("bytes", -1), ("version", 2), ("database", "wrong")):
            with self.subTest(key=key):
                bad = dict(self.manifest)
                bad[key] = value
                if key == "source_counts":
                    self.assertTrue(validate(self.data, bad))
                else:
                    with self.assertRaises(LabError):
                        validate(self.data, bad)

    def test_filename_guard(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(LabError):
                safe_archive(directory, "../password")
            with self.assertRaises(LabError):
                safe_archive(directory, "backup-123.dump")

    def test_disk_manifest_roundtrip_and_secure_copy(self):
        name = "backup-" + "a" * 24 + ".dump"
        with tempfile.TemporaryDirectory() as root:
            source = Path(root) / "source"
            destination = Path(root) / "destination"
            source.mkdir(mode=0o700)
            destination.mkdir(mode=0o700)
            archive = source / name
            sidecar = archive.with_suffix(".json")
            archive.write_bytes(self.data)
            sidecar.write_text(json.dumps(self.manifest))
            archive.chmod(0o600)
            sidecar.chmod(0o600)
            self.assertEqual(load(source, name)[0], self.data)
            self.assertTrue(copy_backup(source, destination, name)["integrity_verified"])
            self.assertEqual(load(destination, name)[1]["sha256"], self.manifest["sha256"])

    def test_offline_verification_rejects_corrupted_persisted_archive(self):
        name = "backup-" + "b" * 24 + ".dump"
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / name
            sidecar = archive.with_suffix(".json")
            archive.write_bytes(self.data)
            sidecar.write_text(json.dumps(self.manifest))
            archive.chmod(0o600)
            sidecar.chmod(0o600)
            self.assertTrue(workflow("verify", directory, name)["checksum_verified"])
            archive.write_bytes(self.data[:-1])
            with self.assertRaises(LabError):
                workflow("verify", directory, name)

    def test_offline_verify_requires_explicit_private_directory(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root) / "public"
            directory.mkdir(mode=0o755)
            with self.assertRaises(LabError):
                private_dir(directory)

    def test_symlink_archive_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            name = "backup-" + "c" * 24 + ".dump"
            target = Path(root) / "elsewhere"
            target.write_bytes(self.data)
            (Path(root) / name).symlink_to(target)
            with self.assertRaises(LabError):
                load(root, name)

    def test_copy_refuses_existing_destination_without_overwrite(self):
        name = "backup-" + "d" * 24 + ".dump"
        with tempfile.TemporaryDirectory() as root:
            source = Path(root) / "source"
            destination = Path(root) / "destination"
            source.mkdir(mode=0o700)
            destination.mkdir(mode=0o700)
            (source / name).write_bytes(self.data)
            (source / name).with_suffix(".json").write_text(json.dumps(self.manifest))
            for path in (source / name, (source / name).with_suffix(".json")):
                path.chmod(0o600)
            existing = destination / name
            existing.write_text("preserve")
            with self.assertRaises(FileExistsError):
                copy_backup(source, destination, name)
            self.assertEqual(existing.read_text(), "preserve")

    def test_restoration_uses_isolated_database_and_drops_it(self):
        lab = Mock()
        lab.counts.side_effect = [[3, 1], [3, 1], [3, 1]]
        lab.fingerprint.side_effect = [self.fingerprint] * 3
        report = restore(lab, self.data, self.manifest)
        self.assertTrue(report["original_unchanged"])
        self.assertTrue(report["schema_verified"])
        queries = [call.args[0] for call in lab.sql.call_args_list]
        self.assertTrue(queries[0].startswith("CREATE DATABASE restore_"))
        self.assertTrue(queries[-1].startswith("DROP DATABASE restore_"))
        self.assertEqual(queries[0].split()[-1], queries[-1].split()[-1])
        self.assertNotIn("DROP DATABASE assets", queries)

    def test_restoration_rejects_corrupt_content_before_database_access(self):
        lab = Mock()
        with self.assertRaises(LabError):
            restore(lab, self.data[:-1], self.manifest)
        lab.run.assert_not_called()
        lab.sql.assert_not_called()

    def test_restoration_rejects_tampered_expected_counts(self):
        lab = Mock()
        lab.counts.side_effect = [[3, 1], [3, 1]]
        lab.fingerprint.side_effect = [self.fingerprint, self.fingerprint]
        changed = dict(self.manifest, source_counts=[4, 1])
        with self.assertRaises(LabError):
            restore(lab, self.data, changed)
        self.assertTrue(lab.sql.call_args_list[-1].args[0].startswith("DROP DATABASE restore_"))

    def test_restored_schema_mismatch_rejected_and_cleaned(self):
        lab = Mock()
        lab.counts.return_value = [3, 1]
        lab.fingerprint.return_value = self.fingerprint
        lab.schema_fingerprint.side_effect = ["a" * 64, "b" * 64]
        with self.assertRaises(LabError):
            restore(lab, self.data, self.manifest)
        self.assertTrue(lab.sql.call_args_list[-1].args[0].startswith("DROP DATABASE restore_"))

    def test_cleanup_on_restore_failure(self):
        lab = Mock()
        lab.counts.return_value = [3, 1]
        lab.fingerprint.return_value = self.fingerprint
        lab.run.side_effect = [Mock(), RuntimeError("failed")]
        with self.assertRaises(RuntimeError):
            restore(lab, self.data, self.manifest)
        self.assertTrue(lab.sql.call_args_list[-1].args[0].startswith("DROP DATABASE restore_"))


class IncidentTests(unittest.TestCase):
    def test_all_twelve_classified(self):
        self.assertEqual(len(SCENARIOS), 12)
        for name in SCENARIOS:
            self.assertIn(classify(name), {"SEV-1", "SEV-2", "SEV-3", "SEV-4"})

    def test_invalid_name(self):
        with self.assertRaises(LabError):
            classify("production")

    def test_persistent_project_rejected(self):
        lab = Mock(project="dch-phase3")
        with self.assertRaises(LabError):
            exercise(lab, "application")
        lab.run.assert_not_called()

    def test_connection_exercise_requires_postgres_password_rejection(self):
        class OperationalError(Exception):
            sqlstate = None

        cases = (
            ("invalid password", "28P01", True),
            ('connection failed: FATAL:  password authentication failed for user "lab_monitor"', None, True),
            ("connection to server failed: Connection refused", None, False),
            ('could not translate host name "db" to address', None, False),
            ("connection timeout expired", None, False),
            ("FATAL:  no pg_hba.conf entry for host", "28000", False),
        )
        for message, sqlstate, rejected in cases:
            with self.subTest(message=message, sqlstate=sqlstate):
                error = OperationalError(message)
                error.sqlstate = sqlstate
                client = SimpleNamespace(OperationalError=OperationalError,
                                         connect=Mock(side_effect=error))
                lab = Mock(project="disposable")
                lab.query.return_value = [1]
                lab.wait.side_effect = lambda predicate, seconds: predicate()

                def run_probe(*args, input_data, **kwargs):
                    self.assertEqual(input_data, AUTHENTICATION_PROBE.encode())
                    output = StringIO()
                    with patch.dict("sys.modules", {"psycopg": client}), redirect_stdout(output):
                        with self.assertRaises(SystemExit) as result:
                            exec(input_data, {})
                    return SimpleNamespace(returncode=result.exception.code,
                                           stdout=output.getvalue().encode())

                lab.run.side_effect = run_probe
                if rejected:
                    self.assertTrue(exercise(lab, "connection")["passed"])
                    lab.query.assert_called_once()
                else:
                    with self.assertRaisesRegex(LabError, "credential rejection not observed"):
                        exercise(lab, "connection")
                    lab.query.assert_not_called()

    def test_exercise_correlates_firing_and_resolved_notifications(self):
        def notification(status, starts_at, fingerprint="alert-fingerprint"):
            return {"name": "ServiceUnavailable", "status": status,
                    "time": 1893456001, "starts_at": starts_at, "fingerprint": fingerprint}

        stale_start = "2029-12-31T23:59:00Z"
        current_start = "2030-01-01T00:00:01Z"
        stale_firing = notification("firing", stale_start)
        stale_resolved = notification("resolved", stale_start)
        current_firing = notification("firing", current_start)
        current_resolved = notification("resolved", current_start)
        cases = (
            ([stale_firing], [], "fresh firing notification missing"),
            ([stale_firing, current_firing], [stale_resolved], "matching resolved notification missing"),
            ([current_firing], [notification("resolved", current_start, "other")],
             "matching resolved notification missing"),
            ([current_firing], [notification("resolved", None)], "matching resolved notification missing"),
            ([stale_firing, current_firing], [stale_resolved, current_resolved], None),
        )
        for firing, resolved, error in cases:
            with self.subTest(firing=firing, resolved=resolved):
                lab = Mock(project="disposable")
                lab.query.side_effect = [[], [1], [], [1]]
                lab.report.return_value = {"healthy": True}
                lab.notifications.side_effect = [firing, firing + resolved]
                lab.wait.side_effect = lambda predicate, seconds: predicate()
                with patch("automation.incidents.datetime", wraps=datetime) as clock:
                    clock.now.return_value = datetime(2030, 1, 1, tzinfo=timezone.utc)
                    if error:
                        with self.assertRaisesRegex(LabError, error):
                            exercise(lab, "application")
                    else:
                        self.assertTrue(exercise(lab, "application")["notifications_verified"])
                lab.run.assert_any_call("up", "-d", "--no-deps", "--no-build", "app")

    def test_suite_rejects_invalid_name_before_docker(self):
        from automation.incidents import run_suite
        with patch("automation.incidents.Monitor") as monitor, self.assertRaises(LabError):
            run_suite(("not-a-lab-failure",))
        monitor.assert_not_called()

    def test_suite_cleanup_runs_after_failure(self):
        from automation.incidents import run_suite
        with (
            patch("automation.incidents.Monitor") as monitor,
            patch("automation.incidents.exercise", side_effect=LabError("simulated failure")),
        ):
            lab = monitor.return_value
            lab.wait.return_value = True
            lab.report.return_value = {"healthy": True}
            lab.query.return_value = [1]
            with self.assertRaises(LabError):
                run_suite(("application",))
            lab.down.assert_called_once_with(volumes=True)

    def test_monitoring_diagnostics_redact_secrets(self):
        from monitoring.control import Monitor
        with tempfile.TemporaryDirectory() as state:
            secret = "f" * 64
            (Path(state) / "grafana_password").write_text(secret)
            lab = Monitor("dch-phase3-123456abcdef", state)
            with patch("infrastructure.manage.Lab.ci_diagnostics") as emit:
                lab.ci_diagnostics(("credential " + secret).encode())
            transmitted = emit.call_args.args[0]
            self.assertNotIn(secret.encode(), transmitted)
            self.assertIn(b"[redacted]", transmitted)

    def test_require(self):
        with self.assertRaises(LabError):
            require(False, "failed")
