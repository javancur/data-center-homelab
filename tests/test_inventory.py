import json
import subprocess
import unittest
from unittest.mock import patch

from linux import inventory


class InventoryTests(unittest.TestCase):
    def test_json(self):
        report = inventory.collect()
        self.assertEqual(json.loads(inventory.render(report, "json")), report)
        self.assertEqual(report["schema_version"], 1)

    def test_redaction(self):
        with patch("platform.release", return_value="6.8.0-private-host"):
            report = inventory.collect()
        self.assertEqual(report["kernel"], "6.8.0")
        self.assertNotIn("private-host", inventory.render(report, "json"))
        for item in report["network"] or []:
            self.assertRegex(item["interface"], r"^interface-[0-9]+$")
            self.assertEqual(set(item), {"interface", "state"})

    def test_partial(self):
        with patch("shutil.disk_usage", side_effect=PermissionError):
            report = inventory.collect()
        self.assertIsNone(report["storage_root"])
        self.assertIn("storage", report["unavailable_sections"])

    def test_text(self):
        self.assertIn("identifiers omitted", inventory.render({}, "text"))

    def test_bash_cli(self):
        result = subprocess.run(
            ["bash", "linux/inventory.sh", "--format", "json"],
            capture_output=True, text=True, check=False)
        self.assertIn(result.returncode, (0, 1))
        self.assertEqual(json.loads(result.stdout)["schema_version"], 1)

    def test_invalid_argument(self):
        result = subprocess.run(
            ["bash", "linux/inventory.sh", "--format", "invalid"],
            capture_output=True, check=False)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
