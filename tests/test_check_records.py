"""Run: python -m unittest discover -s tests"""
import contextlib
import io
import pathlib
import sys
import tempfile
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugin" / "tools"))
import check_records as cr  # noqa: E402
import load_manifest  # noqa: E402
from manifest_files import write_manifest  # noqa: E402

MANIFEST = {
    "version": 1,
    "subsystems": [{"id": "core", "description": "all of it"}],
    "layers": [{"id": "app", "description": "top"}],
    "features": [{"id": "display", "description": "shows", "requirements": ["F-REQ-001"]}],
    "components": [{"id": "ui", "subsystem": "core", "feature": "display", "layer": "app", "description": "UI",
                    "requirements": ["F-REQ-001"]}],
}

REQS = ("# Requirements\n\n## Display\n\n| ID | Title | Requirement |\n|---|---|---|\n"
        "| F-REQ-001 | Show the state | The device shows its state. |\n"
        "| NF-REQ-002 | Boot fast | Under 2 s; not F-REQ-009. |\n")


def req_row(req, title="Extra"):
    return f"| {req} | {title} | Text. |\n"


FILES = {".espstack/architecture/brief/requirements.md": REQS}


class Project:
    def __init__(self, manifest=MANIFEST, files=FILES):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        write_manifest(self.root / ".espstack/architecture" / "manifest", manifest)
        for path, text in files.items():
            self.write(path, text)

    def write(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def errors(self):
        return cr.check(self.root, load_manifest.load(self.root / ".espstack/architecture" / "manifest")[0])

    def run(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cr.main(["check_records.py", "--project", str(self.root)])
        return code, out.getvalue()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.tmp.cleanup()


def edit(**changes):
    m = yaml.safe_load(yaml.safe_dump(MANIFEST))
    for kind, fields in changes.items():
        m[kind][0].update(fields)
    return m


class Records(unittest.TestCase):
    def test_traced_project_passes(self):
        with Project() as p:
            self.assertEqual(p.errors(), [])
            self.assertEqual(p.run()[0], 0)

    def test_feature_requirements_must_exist(self):
        m = edit(features={"requirements": ["F-REQ-001", "F-REQ-009"]})
        with Project(manifest=m) as p:
            self.assertEqual(p.errors(), ["feature display: F-REQ-009 is not in requirements.md"])
        m = edit(features={})
        m["core"] = [{"id": "storage", "description": "s", "requirements": ["F-REQ-008"]}]
        with Project(manifest=m) as p:
            self.assertEqual(p.errors(), ["core storage: F-REQ-008 is not in requirements.md"])

    def test_component_requirements_must_exist(self):
        with Project(manifest=edit(components={"requirements": ["F-REQ-009"]})) as p:
            self.assertEqual(p.errors(), ["component ui: F-REQ-009 is not in requirements.md"])

    def test_functional_requirement_needs_a_group(self):
        with Project() as p:
            p.write(".espstack/architecture/brief/requirements.md",
                    REQS + req_row("F-REQ-003", "Log faults") + req_row("NF-REQ-004", "Small"))
            self.assertEqual(p.errors(), ["requirements.md: F-REQ-003 is in no feature or core group"])

    def test_only_table_rows_define_requirements(self):
        with Project() as p:
            p.write(".espstack/architecture/brief/requirements.md", REQS + "\n## F-REQ-003 Old heading form\nSee F-REQ-004.\n")
            self.assertEqual(cr.requirement_ids(p.root / ".espstack/architecture/brief/requirements.md"), ["F-REQ-001", "NF-REQ-002"])
            p.write(".espstack/architecture/brief/requirements.md", REQS + req_row("REQ-003", "No kind prefix"))
            self.assertEqual(cr.requirement_ids(p.root / ".espstack/architecture/brief/requirements.md"), ["F-REQ-001", "NF-REQ-002"])

    def test_duplicate_ids(self):
        with Project() as p:
            p.write(".espstack/architecture/brief/requirements.md", REQS + req_row("F-REQ-001", "Again"))
            self.assertEqual(p.errors(), ["requirements.md: F-REQ-001 used twice"])

    def test_no_requirements_file(self):
        with Project(files={}) as p:
            self.assertEqual(p.errors(), ["feature display: F-REQ-001 is not in requirements.md",
                                          "component ui: F-REQ-001 is not in requirements.md"])

    def test_code_is_not_read(self):
        with Project() as p:
            p.write("main/ui.c", "// F-REQ-009\n")
            self.assertEqual(p.errors(), [])

    def test_decisions_field_is_refused(self):
        with Project(manifest=edit(layers={"decisions": ["DEC-001"]})) as p:
            code, out = p.run()
            self.assertEqual(code, 1)
            self.assertIn("decisions", out)

    def test_invalid_manifest_stops_the_check(self):
        with Project() as p:
            p.write(".espstack/architecture/manifest/layers.yaml", "version: 1\n")
            code, out = p.run()
            self.assertEqual(code, 1)
            self.assertIn("Fix the manifest first", out)


if __name__ == "__main__":
    unittest.main()
