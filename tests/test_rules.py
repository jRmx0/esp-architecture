"""Run: python -m unittest discover -s tests"""
import pathlib
import re
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent

CATALOG = yaml.safe_load((ROOT / "plugin" / "rules" / "rules.yaml").read_text(encoding="utf-8"))
CHECKERS = {"validate_manifest", "check_architecture", "check_records", "generate_diagrams", "review"}


class Catalog(unittest.TestCase):
    def test_rules_are_well_formed(self):
        ids = [r["id"] for r in CATALOG["rules"]]
        self.assertEqual(len(ids), len(set(ids)), "duplicate rule ID")
        for r in CATALOG["rules"]:
            with self.subTest(r["id"]):
                self.assertRegex(r["id"], r"^RULE-[0-9]{3}$")
                self.assertEqual(set(r) - {"see"}, {"id", "area", "rule", "rationale", "checked_by"})
                self.assertTrue(r["rule"].strip() and r["rationale"].strip())
                self.assertTrue(r["checked_by"] and set(r["checked_by"]) <= CHECKERS, r["checked_by"])
                for url in r.get("see", []):
                    self.assertTrue(url.startswith("https://docs.espressif.com/"), url)

    def test_no_book_citation(self):
        text = (ROOT / "plugin" / "rules" / "rules.yaml").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"(?i)\b(chapter|ch\.|page|pp?\.|figure)\b", text))


SKILL_RULES = sorted((ROOT / "plugin" / "skills").glob("*/rules.md"))
BOOK = re.compile(r"(?i)\b(chapter|ch\.|page|pp?\.|figure)\b")


class SkillRules(unittest.TestCase):
    """Each diagram skill's rules.md: '### ABC-nn Title', then the rule, then a 'Why:' line."""

    def test_rules_are_well_formed(self):
        for f in SKILL_RULES:
            text = f.read_text(encoding="utf-8")
            blocks = re.split(r"^###[ \t]+", text, flags=re.M)[1:]
            with self.subTest(f.parent.name):
                self.assertTrue(blocks, "no rules")
                prefixes = {b[:3] for b in blocks}
                self.assertEqual(len(prefixes), 1, "one ID prefix per skill")
                for b in blocks:
                    self.assertRegex(b, r"^[A-Z]{3}-[0-9]{2} \S")
                    self.assertRegex(b, r"(?m)^\*\*Why:\*\* \S", b.splitlines()[0])

    def test_ids_unique_across_skills(self):
        ids = [i for f in SKILL_RULES for i in re.findall(r"(?m)^###[ \t]+([A-Z]{3}-[0-9]{2})\b", f.read_text(encoding="utf-8"))]
        self.assertEqual(len(ids), len(set(ids)))

    def test_no_book_citation(self):
        for f in (ROOT / "plugin" / "skills").glob("*/*.md"):
            with self.subTest(str(f.relative_to(ROOT))):
                self.assertIsNone(BOOK.search(f.read_text(encoding="utf-8")))

    def test_classes_are_well_formed(self):
        for f in (ROOT / "plugin" / "skills").glob("*/classes.yaml"):
            with self.subTest(f.parent.name):
                classes = yaml.safe_load(f.read_text(encoding="utf-8"))
                self.assertTrue(classes)
                for name, c in classes.items():
                    self.assertRegex(name, r"^[a-z][a-z0-9_]*$")
                    self.assertEqual(set(c), {"style", "use"}, name)


if __name__ == "__main__":
    unittest.main()
