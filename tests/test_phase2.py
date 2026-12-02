import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from automation.exercises import NAMES, exercise, local_service
from linux.diagnostics import cgroup, health, permissions
from networking.diagnostics import connectivity


class PhaseTwoTests(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual(health({"cpu": 80}, {"cpu": 80}), {"cpu": "warning"})
        self.assertEqual(health({"cpu": None}, {"cpu": 80}), {"cpu": "unknown"})

    def test_cgroup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "membership").write_text("0::/\n")
            (root / "memory.max").write_text("100")
            (root / "memory.current").write_text("50")
            (root / "cpu.max").write_text("50000 100000")
            result = cgroup(root, root / "membership")
            self.assertEqual(result["memory_percent"], 50)
            self.assertEqual(result["cpu_quota_cores"], 0.5)

    def test_permissions_privacy(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "secret-identifier"
            path.touch(mode=0o600)
            self.assertNotIn("secret-identifier", json.dumps(permissions(path)))

    def test_network(self):
        with local_service() as port:
            report = connectivity(port)
            self.assertTrue(report["tcp_connected"])
            self.assertTrue(report["http_ok"])
            self.assertNotIn("127.0.0.1", json.dumps(report))
            self.assertNotIn("localhost", json.dumps(report))

    def test_all_exercises(self):
        for name in NAMES:
            with self.subTest(name=name):
                self.assertTrue(exercise(name)["passed"])

    def test_cli(self):
        result = subprocess.run(["bash", "automation/lab.sh", "--format", "json",
                                 "exercise", "all"], capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(json.loads(result.stdout)["results"]), 8)

    def test_invalid_threshold(self):
        result = subprocess.run(["bash", "automation/lab.sh", "diagnostics", "--cpu", "nan"],
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 2)
