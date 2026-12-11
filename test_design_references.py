"""Check the real-product design reference index (not model compliance)."""
import json,re,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent
REF=ROOT/"docs/design-reference"
class DesignReferences(unittest.TestCase):
 def test_reference_contract(self):
  data=json.loads((REF/"patterns.json").read_text(encoding="utf-8"))
  expected={"navigation","chat","literature","manuscript","experiments","code-review","notebooks"}
  self.assertEqual(set(data["patterns"]),expected)
  for surface,pattern in data["patterns"].items():
   with self.subTest(surface=surface):
    self.assertTrue(pattern["product"])
    self.assertTrue(pattern["source"].startswith("https://"))
    self.assertTrue(pattern["observed"])
    self.assertTrue(pattern["adaptation"])
    self.assertTrue(pattern["avoid"])
    self.assertGreaterEqual(len(pattern["acceptance"]),2)
  skill=(ROOT/".agents/skills/research-ui-craft/SKILL.md").read_text(encoding="utf-8")
  self.assertIn("docs/design-reference/patterns.json",skill)
  self.assertIn("docs/design-reference/PRODUCT_PATTERNS.md",skill)
  self.assertTrue((REF/"PRODUCT_PATTERNS.md").is_file())
 def test_scenario_routes(self):
  data=json.loads((REF/"patterns.json").read_text(encoding="utf-8"))
  for scenario in data["scenarios"]:
   with self.subTest(task=scenario["task"]):
    self.assertIn(scenario["surface"],data["patterns"])
    self.assertTrue(scenario["must_preserve"])
    self.assertTrue(scenario["verification"])
  self.assertEqual({s["surface"] for s in data["scenarios"]},set(data["patterns"]))
if __name__=="__main__":unittest.main()
