import json
import unittest
from unittest.mock import patch
from infrastructure.manage import LabError
from pathlib import Path

from monitoring.control import Monitor, monitoring_role_sql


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

    def test_monitoring_role_sql_valid_dollar_quoting_and_scope(self):
        credential = "a" * 64
        sql = monitoring_role_sql(credential)
        self.assertIn("DO $monitor_role$ BEGIN ", sql)
        self.assertIn("END IF; END $monitor_role$;", sql)
        self.assertNotIn("DO $ BEGIN", sql)
        self.assertEqual(sql.count("$monitor_role$"), 2)
        self.assertIn("SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'lab_monitor'", sql)
        self.assertIn("CREATE ROLE lab_monitor LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION", sql)
        self.assertIn("ALTER ROLE lab_monitor WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION", sql)
        self.assertIn("ALTER ROLE lab_monitor SET default_transaction_read_only = on;", sql)
        self.assertEqual(sql.count(credential), 1)
        self.assertNotIn("lab_reader", sql)
        self.assertNotIn("ALTER ROLE lab ", sql)

    def test_monitoring_role_sql_rejects_untrusted_credentials(self):
        for bad in ("", "a" * 63, "a" * 65, "A" * 64, "a" * 63 + "'",
                    "a" * 63 + ";", "a" * 63 + "\\n"):
            with self.subTest(bad=repr(bad)), self.assertRaises(LabError):
                monitoring_role_sql(bad)

    def test_monitoring_role_sql_passed_to_psql_on_stdin(self):
        lab = Monitor("dch-phase3-123456abcdef", port=19000)
        credential = "b" * 64
        with patch.object(lab, "setup"), patch.object(lab, "run") as run:
            with patch("pathlib.Path.read_text", return_value=credential):
                lab.up()
        self.assertEqual(run.call_count, 3)
        args, kwargs = run.call_args_list[1]
        self.assertEqual(args[:7], ("exec", "-T", "db", "psql", "-X", "-v", "ON_ERROR_STOP=1"))
        self.assertEqual(args[7:], ("-U", "lab", "-d", "assets"))
        self.assertEqual(kwargs["input_data"], monitoring_role_sql(credential).encode())
        self.assertEqual(kwargs["input_data"].count(b"$monitor_role$"), 2)
