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
