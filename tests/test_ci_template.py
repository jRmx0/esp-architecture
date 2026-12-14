"""Run: python -m unittest discover -s tests"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "espstack.yml"
FIXTURE = ROOT / "tests" / "ci_project"
COMMAND = re.compile(r'python "\$TOOLS/([\w.]+\.py)"([^\n)]*)')


def template_commands():
    """[(tool, args)] of every check the reusable workflow runs, in order."""
    steps = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["architecture"]["steps"]
    return [(m[1], m[2].split()) for s in steps for m in COMMAND.finditer(s.get("run", ""))]


def run_template(project):
    """{tool: exit code} for the workflow's checks run in project, with this checkout's tools."""
    return {tool: subprocess.run([sys.executable, str(ROOT / "plugin" / "tools" / tool), *args],
                                 cwd=project, capture_output=True).returncode
            for tool, args in template_commands()}


class Template(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = pathlib.Path(self.tmp.name) / "p"
        shutil.copytree(FIXTURE, self.project)
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)  # hub_links.py lists files with git

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, text):
        p = self.project / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def test_runs_every_check(self):
        self.assertEqual([t for t, _ in template_commands()],
                         ["validate_brief.py", "validate_manifest.py", "check_records.py",
                          "generate_diagrams.py", "hub_links.py", "check_architecture.py"])

    def test_passes_with_every_component_missing(self):
        self.assertEqual(set(run_template(self.project).values()), {0})

    def test_fails_on_a_requirement_in_no_feature(self):
        reqs = self.project / ".espstack/architecture/brief/requirements.md"
        self.write(".espstack/architecture/brief/requirements.md",
                   reqs.read_text(encoding="utf-8") + "| F-REQ-099 | Untraced | Text. |\n")
        codes = run_template(self.project)
        self.assertEqual(codes.pop("check_records.py"), 1)
        self.assertEqual(set(codes.values()), {0})

    def test_fails_on_a_forbidden_include(self):
        self.write("main/ui.c", '#include "keys.h"\n')
        self.write("components/features/input/impl/keys/include/keys.h", "void keys_read(void);\n")
        codes = run_template(self.project)
        self.assertEqual(codes.pop("check_architecture.py"), 1)
        self.assertEqual(set(codes.values()), {0})


if __name__ == "__main__":
    unittest.main()
