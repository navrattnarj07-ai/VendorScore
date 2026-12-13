"""Executes the frontend render functions (Node) against payloads built from the real engine."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.payloads import vendor_payloads


@unittest.skipUnless(shutil.which("node"), "node not installed")
class RenderSmoke(unittest.TestCase):
    def test_all_renderers_all_archetypes(self):
        vendors, scenarios = vendor_payloads()
        self.assertEqual(len(vendors), 7)
        self.assertIsNotNone(scenarios["featured_pair"])
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"vendors": vendors, "scenarios": scenarios}, f)
        r = subprocess.run(["node", str(Path(__file__).parent / "render_smoke.js"), f.name], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("0 problems", r.stdout)


if __name__ == "__main__":
    unittest.main()
