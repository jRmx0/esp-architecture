"""Run: python -m unittest discover -s tests

The example project examples/features (two features, one core group) passes every check the CI template runs.
Its build (idf.py and PlatformIO, MINIMAL_BUILD on) is proved by hand; see the plugin README.
"""
import pathlib
import subprocess
import sys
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
                           ("validate_manifest.py", (str(EXAMPLE / ".esp-architecture" / "manifest"),)),
                           ("check_records.py", ("--project", str(EXAMPLE))),
                           ("generate_diagrams.py", ("--project", str(EXAMPLE), "--check")),
                           ("check_architecture.py", ("--project", str(EXAMPLE)))):
            code, out = run(tool, *args)
            self.assertEqual(code, 0, f"{tool}: {out}")

    def test_all_five_components_have_code(self):
        self.assertIn("5 of 5 components have code, 0 violations", run("check_architecture.py", "--project", str(EXAMPLE))[1])

    def test_top_level_cmake_adds_the_feature_folders(self):
        text = (EXAMPLE / "CMakeLists.txt").read_text(encoding="utf-8")
        for glob in ("components/features/*", "components/core/*", "components/features/*/impl", "components/core/*/impl"):
            self.assertIn(glob, text)
        self.assertIn("MINIMAL_BUILD ON", text)


if __name__ == "__main__":
    unittest.main()
