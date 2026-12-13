"""Run: python -m unittest discover -s tests

The example project examples/features (two features, one core group) passes every check the CI template runs.
Its build (idf.py and PlatformIO, MINIMAL_BUILD on) is proved by hand; see the plugin README.
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "features"
TOOLS = ROOT / "plugin" / "tools"


def run(tool, *args):
    p = subprocess.run([sys.executable, str(TOOLS / tool), *args], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


class Example(unittest.TestCase):
    def test_every_check_passes(self):
        for tool, args in (("validate_brief.py", ("--project", str(EXAMPLE))),
                           ("validate_manifest.py", (str(EXAMPLE / ".espstack/architecture" / "manifest"),)),
                           ("check_records.py", ("--project", str(EXAMPLE))),
                           ("generate_diagrams.py", ("--project", str(EXAMPLE), "--check")),
                           ("check_architecture.py", ("--project", str(EXAMPLE)))):
            code, out = run(tool, *args)
            self.assertEqual(code, 0, f"{tool}: {out}")

    def test_all_five_components_have_code(self):
        self.assertIn("5 of 5 components have code, 0 violations", run("check_architecture.py", "--project", str(EXAMPLE))[1])

    def test_the_headers_alone_pass_with_every_component_missing(self):
        """What the arch-interfaces skill leaves: the manifest and the header files, no .c file and no build file."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "project"
            shutil.copytree(EXAMPLE, root)
            for f in [*root.rglob("*.c"), *root.rglob("CMakeLists.txt")]:
                if "components" in f.parts or f.parent.name == "main":
                    f.unlink()
            code, out = run("check_architecture.py", "--project", str(root))
            self.assertEqual(code, 0, out)
            self.assertIn("0 of 5 components have code, 0 violations", out)
            (root / "components/core/platform/platform_api/include/platform.h").unlink()
            code, out = run("check_architecture.py", "--project", str(root))
            self.assertEqual(code, 1)
            self.assertIn("absent platform.h", out)

    def test_the_arch_interfaces_skill_cites_real_rules(self):
        skill = (ROOT / "plugin" / "skills" / "arch-interfaces" / "SKILL.md").read_text(encoding="utf-8")
        rules = (ROOT / "plugin" / "rules" / "rules.yaml").read_text(encoding="utf-8")
        cited = set(re.findall(r"RULE-\d{3}", skill))
        self.assertTrue(cited)
        for rule in cited:
            self.assertIn(f"id: {rule}", rules)

    def test_top_level_cmake_adds_the_feature_folders(self):
        text = (EXAMPLE / "CMakeLists.txt").read_text(encoding="utf-8")
        for glob in ("components/features/*", "components/core/*", "components/features/*/impl", "components/core/*/impl"):
            self.assertIn(glob, text)
        self.assertIn("MINIMAL_BUILD ON", text)


if __name__ == "__main__":
    unittest.main()
