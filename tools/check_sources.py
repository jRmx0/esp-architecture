"""Maintainer check: every rule has a source in sources.local.yaml.

Rules: plugin/rules/rules.yaml, and each diagram skill's plugin/skills/<name>/rules.md (headings "### ABC-nn Title").

usage: python tools/check_sources.py
Exit 0 when every rule has an entry with source, location and context and no entry names an
unknown rule; 1 otherwise. Skipped (exit 0) when sources.local.yaml is absent, e.g. in CI,
because the file is private and never committed.
"""
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES = ROOT / "plugin" / "rules" / "rules.yaml"
SKILLS = ROOT / "plugin" / "skills"
SKILL_RULE = re.compile(r"^###[ \t]+([A-Z]{3}-[0-9]{2})\b", re.M)
SOURCES = ROOT / "sources.local.yaml"
FIELDS = ("source", "location", "context")


def skill_rule_ids(folder=SKILLS):
    return [i for f in sorted(folder.glob("*/rules.md")) for i in SKILL_RULE.findall(f.read_text(encoding="utf-8"))]


def check(rules, sources, extra=()):
    ids = [r["id"] for r in rules["rules"]] + list(extra)
    errors = [f"{i}: rule ID used twice" for i in sorted(set(ids)) if ids.count(i) > 1]
    errors += [f"{i}: no entry in sources.local.yaml" for i in ids if i not in sources]
    errors += [f"{i}: entry for a rule that does not exist" for i in sources if i not in ids]
    errors += [f"{i}: missing {f}" for i in ids if i in sources for f in FIELDS
               if not (sources[i] or {}).get(f)]
    return errors


def main():
    if not SOURCES.is_file():
        print("sources.local.yaml not found: skipped")
        return 0
    errors = check(yaml.safe_load(RULES.read_text(encoding="utf-8")),
                   yaml.safe_load(SOURCES.read_text(encoding="utf-8")) or {}, skill_rule_ids())
    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
