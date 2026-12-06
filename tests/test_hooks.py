"""Run: python -m unittest discover -s tests"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = ROOT / "plugin" / "hooks" / "check_hook.py"
FIXTURE = ROOT / "tests" / "ci_project"


class Hooks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = pathlib.Path(self.tmp.name) / "p"
        shutil.copytree(FIXTURE, self.project)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, text):
        p = self.project / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def hook(self, event, file_path=None, stop_hook_active=False, **env):
        """The decision the hook prints, or None."""
        data = {"cwd": str(self.project), "stop_hook_active": stop_hook_active,
                "tool_input": {"file_path": str(self.project / file_path)} if file_path else {}}
        base = {k: v for k, v in os.environ.items() if k != "ESP_ARCHITECTURE_HOOKS"}
        env = {**base, "CLAUDE_PROJECT_DIR": str(self.project), **env}
        p = subprocess.run([sys.executable, str(HOOK), event], input=json.dumps(data), env=env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout) if p.stdout.strip() else None

    def forbidden_include(self):
        self.write("main/ui.c", '#include "keys.h"\n')
        self.write("components/features/input/impl/keys/include/keys.h", "void keys_read(void);\n")

    def test_missing_components_only_pass(self):
        self.assertIsNone(self.hook("post", "main/ui.c"))
        self.assertIsNone(self.hook("stop"))

    def test_forbidden_include_reported_after_the_edit(self):
        self.forbidden_include()
        d = self.hook("post", "main/ui.c")
        self.assertEqual(d["decision"], "block")
        self.assertIn("include main -> keys", d["reason"])

    def test_forbidden_include_blocks_the_end_of_the_turn(self):
        self.forbidden_include()
        d = self.hook("stop")
        self.assertEqual(d["decision"], "block")
        self.assertIn("include main -> keys", d["reason"])

    def test_stale_diagrams_block_the_end_of_the_turn(self):
        (self.project / ".esp-architecture/diagrams/organigram.md").unlink()
        d = self.hook("stop")
        self.assertIn("generate_diagrams.py --check", d["reason"])

    def test_stop_blocks_only_once(self):
        self.forbidden_include()
        self.assertIsNone(self.hook("stop", stop_hook_active=True))

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=self.project,
                       check=True, capture_output=True)

    def test_stop_skips_a_clean_git_tree(self):
        self.forbidden_include()
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        self.assertIsNone(self.hook("stop"))
        self.write("README.md", "outside the checked folders\n")
        self.assertIsNone(self.hook("stop"))
        self.write("main/ui.h", "void ui_show(void);\n")
        self.assertEqual(self.hook("stop")["decision"], "block")

    def test_edit_outside_the_code_is_not_checked(self):
        self.forbidden_include()
        self.assertIsNone(self.hook("post", "README.md"))

    def test_project_without_manifest_is_skipped(self):
        self.forbidden_include()
        shutil.rmtree(self.project / ".esp-architecture")
        self.assertIsNone(self.hook("post", "main/ui.c"))
        self.assertIsNone(self.hook("stop"))

    def test_turned_off(self):
        self.forbidden_include()
        self.assertIsNone(self.hook("stop", ESP_ARCHITECTURE_HOOKS="off"))


if __name__ == "__main__":
    unittest.main()
