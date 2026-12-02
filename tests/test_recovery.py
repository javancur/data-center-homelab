import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from infrastructure.manage import LabError
from infrastructure.recovery import digest, load, manifest_for, restore, validate, safe_archive
from automation.incidents import SCENARIOS, classify, exercise, require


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

    def test_restoration_uses_isolated_database_and_drops_it(self):
        lab = Mock()
        lab.counts.side_effect = [[3, 1], [3, 1], [3, 1]]
        lab.fingerprint.side_effect = [self.fingerprint] * 3
        report = restore(lab, self.data, self.manifest)
        self.assertTrue(report["original_unchanged"])
        queries = [call.args[0] for call in lab.sql.call_args_list]
        self.assertTrue(queries[0].startswith("CREATE DATABASE restore_"))
        self.assertTrue(queries[-1].startswith("DROP DATABASE restore_"))
        self.assertEqual(queries[0].split()[-1], queries[-1].split()[-1])
        self.assertNotIn("DROP DATABASE assets", queries)

    def test_cleanup_on_restore_failure(self):
        lab = Mock()
        lab.counts.return_value = [3, 1]
        lab.fingerprint.return_value = self.fingerprint
        lab.run.side_effect = [Mock(), Mock(), RuntimeError("failed")]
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

    def test_require(self):
        with self.assertRaises(LabError):
            require(False, "failed")
