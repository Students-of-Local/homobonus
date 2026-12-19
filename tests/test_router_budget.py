"""Keep each guide one lookup away without loading the whole catalog."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RouterTests(unittest.TestCase):
    def test_direct_routes(self):
        entry = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        lanes = {p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")} - {"ivo"}
        self.assertTrue(lanes)
        for lane in lanes:
            self.assertIn(f"skills/{lane}/SKILL.md", entry)

    def test_entry_budget(self):
        self.assertLessEqual((ROOT / "SKILL.md").stat().st_size, 7500)
