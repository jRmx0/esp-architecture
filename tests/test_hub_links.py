"""Run: python -m unittest discover -s tests"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL = ROOT / "plugin" / "tools" / "hub_links.py"
URL = "https://github.com/jRmx0/esp-knowledge/blob/main/"

HUB = {
    "INDEX.md": "# Index\n\n## Projects that use this hub\n\n| Project | Code |\n|---|---|\n"
                "| Gateway | `acme/gateway` (`C:\\gw`) |\n| Pilot | `acme/pilot` |\n",
    "boards/b.md": "# Board\n\n## Pins\nGPIO4 is TX.\n\n## Power\n5 V.\n\n```\n## not a heading\n```\n",
}


def git(path, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=path,
                   check=True, capture_output=True)


def repo(path, files):
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", "main")
    write(path, files)
    git(path, "add", "-A")
    git(path, "commit", "-qm", "init")
    return path


def write(path, files):
    for name, text in files.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(text, encoding="utf-8")


class HubLinks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.gh = pathlib.Path(self.tmp.name)
        self.hub = repo(self.gh / "jRmx0" / "esp-knowledge", HUB)
        repo(self.gh / "acme" / "gateway", {"wiki/Pins.md": f"See [pins]({URL}boards/b.md#pins).\n"})
        repo(self.gh / "acme" / "pilot", {"README.md": f"Power: {URL}boards/b.md#power\n"})

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, *args, cwd=None):
        r = subprocess.run([sys.executable, str(TOOL), "--github", f"{self.gh.as_posix()}/", *args],
                           cwd=cwd or self.hub, capture_output=True, text=True)
        return r.returncode, r.stdout

    def body(self, text):
        path = self.gh / "body.md"
        path.write_text(text, encoding="utf-8")
        return ["--body-file", str(path)]

    # check
    def test_check_passes_on_good_links(self):
        self.assertEqual(self.run_tool("check", "--project", str(self.gh / "acme" / "gateway"))[0], 0)

    def test_check_fails_on_a_missing_section_or_file(self):
        p = repo(self.gh / "p", {"a.md": f"{URL}boards/b.md#not-a-heading\n{URL}chips/x.md#pins\n"})
        code, out = self.run_tool("check", "--project", str(p))
        self.assertEqual(code, 1)
        self.assertIn("a.md:1: boards/b.md has no section #not-a-heading", out)
        self.assertIn("a.md:2: chips/x.md is not in the hub", out)

    def test_check_skips_the_hub_without_links(self):
        p = repo(self.gh / "p", {"a.md": "https://github.com/jRmx0/esp-knowledge/blob/main/boards/b.md\n"})
        r = subprocess.run([sys.executable, str(TOOL), "--github", "nowhere/", "check", "--project", str(p)],
                           capture_output=True)
        self.assertEqual(r.returncode, 0)

    # refs
    def test_refs_lists_a_changed_section(self):
        write(self.hub, {"boards/b.md": HUB["boards/b.md"].replace("5 V.", "3.3 V.")})
        code, out = self.run_tool("refs", "--base", "HEAD")
        self.assertEqual((code, out.strip()), (0, "acme/pilot README.md:1 boards/b.md#power changed"))

    def test_refs_fails_on_a_removed_section(self):
        write(self.hub, {"boards/b.md": HUB["boards/b.md"].replace("## Pins", "## Pin map")})
        code, out = self.run_tool("refs", "--base", "HEAD")
        self.assertEqual((code, out.strip()), (1, "acme/gateway wiki/Pins.md:1 boards/b.md#pins removed"))

    def test_refs_is_quiet_without_changes(self):
        self.assertEqual(self.run_tool("refs", "--base", "HEAD"), (0, ""))

    # pr-body
    def test_pr_body_needs_the_section(self):
        self.assertEqual(self.run_tool("pr-body", "--base", "HEAD", *self.body("## Why\nx\n"))[0], 1)
        self.assertEqual(self.run_tool("pr-body", "--base", "HEAD", *self.body("## References\n\n## Why\n"))[0], 1)
        self.assertEqual(self.run_tool("pr-body", "--base", "HEAD", *self.body("## References\nnone\n"))[0], 0)

    def test_pr_body_needs_every_hit(self):
        write(self.hub, {"boards/b.md": HUB["boards/b.md"].replace("5 V.", "3.3 V.")})
        code, out = self.run_tool("pr-body", "--base", "HEAD", *self.body("## References\nnone\n"))
        self.assertEqual(code, 1)
        self.assertIn("acme/pilot README.md:1 boards/b.md#power changed", out)
        ok = "## References\n- acme/pilot boards/b.md#power: https://github.com/acme/pilot/issues/7\n"
        self.assertEqual(self.run_tool("pr-body", "--base", "HEAD", *self.body(ok))[0], 0)
        ok = "## References\n- acme/pilot boards/b.md#power: no change: the text still holds\n"
        self.assertEqual(self.run_tool("pr-body", "--base", "HEAD", *self.body(ok))[0], 0)


if __name__ == "__main__":
    unittest.main()
