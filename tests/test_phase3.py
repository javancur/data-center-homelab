import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from infrastructure.manage import Lab, LabError


class InfrastructureTests(unittest.TestCase):
    def test_secret_repeatable(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = Lab(state=directory)
            lab.setup()
            path = Path(directory) / "password"
            original = path.read_text()
            lab.setup()
            self.assertEqual(original, path.read_text())
            self.assertEqual(len(original), 64)
            self.assertEqual(Path(directory).stat().st_mode & 0o777, 0o700)

    def test_protect_volume(self):
        with self.assertRaises(LabError):
            Lab().down(volumes=True)

    def test_project_scope(self):
        with self.assertRaises(LabError):
            Lab("unrelated")

    def test_missing_docker(self):
        with patch("subprocess.run", side_effect=FileNotFoundError):
            with self.assertRaises(LabError):
                Lab().status()

    def test_separate_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = Lab(state=directory)
            lab.setup()
            self.assertNotEqual((Path(directory) / "password").read_text(),
                                (Path(directory) / "app_password").read_text())

    def test_secret_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "unrelated"
            target.write_text("unchanged")
            (root / "password").symlink_to(target)
            with self.assertRaises(OSError):
                Lab(state=root).setup()
            self.assertEqual(target.read_text(), "unchanged")

    def test_retention_scoped(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for i in range(5):
                archive = root / ("backup-" + str(i) * 24 + ".dump")
                archive.write_bytes(b"test")
                archive.with_suffix(".sha256").write_text("test")
            unrelated = root / "unrelated.dump"
            unrelated.touch()
            Lab(state=root).retain_backups()
            self.assertEqual(len(list(root.glob("backup-*.dump"))), 3)
            self.assertEqual(len(list(root.glob("*.sha256"))), 3)
            self.assertTrue(unrelated.exists())
