"""Subprocess signal regression at the public Phase 5 entry points."""
import os
import selectors
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = '''
import runpy
import signal
import sys
from monitoring.control import Monitor

def up(self):
    print("active", flush=True)
    signal.pause()
    raise AssertionError("test subprocess was not interrupted")

def down(self, volumes=False):
    assert volumes is True
    print("cleanup", flush=True)

Monitor.up = up
Monitor.down = down
module = sys.argv.pop(1)
runpy.run_module(module, run_name="__main__", alter_sys=True)
'''


class Phase5TerminationTests(unittest.TestCase):
    def test_sigterm_unwinds_phase5_entry_points(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backup = root / "backup"
            backup.mkdir(mode=0o700)
            cases = (
                ("automation.incidents",),
                ("automation.lab", "--format", "json", "incident", "application"),
                ("automation.lab", "--format", "json", "recovery", "create",
                 "--directory", str(backup)),
            )
            for args in cases:
                with self.subTest(args=args), subprocess.Popen(
                    [sys.executable, "-c", SCRIPT, *args], cwd=ROOT,
                    env=dict(os.environ, TMPDIR=directory), text=True,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                ) as child:
                    try:
                        with selectors.DefaultSelector() as selector:
                            selector.register(child.stdout, selectors.EVENT_READ)
                            self.assertTrue(selector.select(10), "CLI never reached disposable setup")
                            self.assertEqual(child.stdout.readline().strip(), "active")
                        child.send_signal(signal.SIGTERM)
                        out, err = child.communicate(timeout=10)
                        self.assertEqual(child.returncode, 143, err)
                        self.assertEqual(out.splitlines(), ["cleanup"])
                        self.assertEqual(set(root.iterdir()), {backup})
                        self.assertFalse(any(backup.iterdir()))
                    finally:
                        if child.poll() is None:
                            child.kill()
                            child.wait(timeout=10)
