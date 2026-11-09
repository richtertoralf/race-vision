"""Runs the Node unit tests of the pure capture-page functions (capture-logic.js)."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


@unittest.skipUnless(shutil.which("node"), "Node.js not installed")
class CaptureLogicTest(unittest.TestCase):
    def test_node_unit_tests(self):
        result = subprocess.run(["node", "--test", str(ROOT / "test_capture_logic.cjs")],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
