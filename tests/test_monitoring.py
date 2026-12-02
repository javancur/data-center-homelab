import json
import unittest
from pathlib import Path

from monitoring.control import Monitor


class MonitoringTests(unittest.TestCase):
    def test_dashboards(self):
        root = Path(__file__).resolve().parents[1] / "monitoring/dashboards"
        dashboards = [json.loads(path.read_text()) for path in root.glob("*.json")]
        self.assertEqual(len(dashboards), 5)
        self.assertEqual(len({d["uid"] for d in dashboards}), 5)
        for dashboard in dashboards:
            self.assertTrue(dashboard["panels"])
            for panel in dashboard["panels"]:
                self.assertEqual(panel["datasource"]["uid"], "lab-prometheus")

    def test_default_port(self):
        self.assertEqual(Monitor().port, 18080)

    def test_monitoring_ports(self):
        self.assertEqual(Monitor().ports(), (19090, 13000))
        self.assertEqual(Monitor("dch-phase3-123456abcdef", port=20000).ports(), (20001, 20002))
