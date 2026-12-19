"""Keep each guide one lookup away without loading the whole catalog."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RouterTests(unittest.TestCase):
    def test_direct_routes(self):
        entry = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(entry, (ROOT / "skills/ivo/SKILL.md").read_text(encoding="utf-8"))
        table = entry.split("## 1. Route")[1].split("## 2.")[0]
        routes = {lane: task.lower() for task, lane in re.findall(
            r"^\| ([^|]+) \| `skills/([\w-]+)/SKILL.md`", table, re.MULTILINE)}
        expected = set("state-law business-law personal-legal business-finance careers management marketing sales suppliers presentations".split())
        self.assertEqual(set(routes), expected)
        for lane in expected:
            self.assertTrue((ROOT / "skills" / lane / "SKILL.md").is_file(), lane)
        self.assertIn("candidate interview", routes["careers"])
        self.assertIn("hiring interviews", routes["management"])
        self.assertIn("commercial leases", routes["business-law"])
        self.assertIn("residential leases", routes["personal-legal"])
        self.assertRegex(entry, r"lease or employment reviews, use personal-legal .*then state-law")

    def test_entry_budget(self):
        self.assertLessEqual((ROOT / "SKILL.md").stat().st_size, 7500)
