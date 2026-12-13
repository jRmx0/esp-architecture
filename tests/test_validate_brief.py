"""Run: python -m unittest discover -s tests"""
import copy
import pathlib
import sys
import tempfile
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugin" / "tools"))
import validate_brief as vb  # noqa: E402

WORLD = {
    "version": 1,
    "system": {"name": "demo", "description": "demo device"},
    "context": {
        "actors": [{"id": "user", "kind": "person", "description": "presses the button"},
                   {"id": "cloud", "kind": "system", "description": "stores readings"}],
        "flows": [{"from": "user", "to": "system", "data": "button press"}],
    },
    "hardware": {
        "processor": "ESP32",
        "buses": [{"id": "spi2", "kind": "spi", "description": "SPI bus"}],
        "devices": [{"id": "flash", "bus": "spi2", "description": "external flash"}],
    },
    "interfaces": [{"id": "api", "change": "evolving", "owner": "us", "other_side": ["cloud backend"],
                    "between": ["cloud"], "description": "readings upload"}],
}
BRIEF = """# Brief

## Purpose
A demo.

## Scenarios
### SC-01 Press
1. The user presses the button.

## Out of scope
- Nothing.

## Glossary
- demo: this device.
"""
REQS = "| ID | Title | Requirement |\n|---|---|---|\n| F-REQ-001 | Press | Reacts to the button. |\n| NF-REQ-001 | Fast | Within 100 ms. |\n"
QUESTION = "# Open questions\n\n## Which host may reset?\n- Asked by: organigram\n- Blocks: reset\n"


class Project:
    def __init__(self, world=None, brief=BRIEF, reqs=REQS, questions=None):
        self.files = {"world.yaml": yaml.safe_dump(world or WORLD), "brief.md": brief, "requirements.md": reqs}
        if questions is not None:
            self.files["open-questions.md"] = questions

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        for name, text in self.files.items():
            if text is not None:
                p = root / ".espstack/architecture" / "brief" / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, encoding="utf-8")
        return vb.check(root)

    def __exit__(self, *exc):
        self.tmp.cleanup()


def world(f):
    w = copy.deepcopy(WORLD)
    f(w)
    return w


class Brief(unittest.TestCase):
    def expect(self, project, fragment):
        with project as errors:
            self.assertTrue(any(fragment in e for e in errors), errors)

    def test_valid(self):
        with Project(questions=QUESTION) as errors:
            self.assertEqual(errors, [])

    def test_missing_file(self):
        self.expect(Project(reqs=None), "requirements.md: missing")

    def test_interface_change_must_be_fixed_or_evolving(self):
        self.expect(Project(world(lambda w: w["interfaces"][0].update(change="maybe"))), "change")

    def test_interface_between_unknown(self):
        self.expect(Project(world(lambda w: w["interfaces"][0].update(between=["ghost"]))), "ghost is not an actor or device")

    def test_device_on_undeclared_bus(self):
        self.expect(Project(world(lambda w: w["hardware"]["devices"][0].update(bus="i2c0"))), "bus i2c0 is not declared")

    def test_open_hardware_needs_no_devices(self):
        with Project(world(lambda w: w.update(hardware={"open": True}))) as errors:
            self.assertEqual(errors, [])

    def test_hardware_without_devices_must_be_open(self):
        self.expect(Project(world(lambda w: w.update(hardware={"processor": "ESP32"}))), "set open: true")

    def test_duplicate_ids(self):
        self.expect(Project(world(lambda w: w["interfaces"][0].update(id="flash"))), "flash: id used twice")

    def test_missing_section(self):
        self.expect(Project(brief=BRIEF.replace("## Glossary", "## Words")), "missing section ## Glossary")

    def test_duplicate_scenario(self):
        self.expect(Project(brief=BRIEF.replace("## Out of scope", "### SC-01 Again\n\n## Out of scope")), "SC-01 used twice")

    def test_duplicate_requirement(self):
        self.expect(Project(reqs=REQS + "| F-REQ-001 | Again | Twice. |\n"), "F-REQ-001 used twice")

    def test_question_needs_fields(self):
        self.expect(Project(questions="# Open questions\n\n## Who?\n- Asked by: x\n"), "has no '- Blocks:' line")


if __name__ == "__main__":
    unittest.main()
