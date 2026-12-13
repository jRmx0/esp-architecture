"""Run: python -m unittest discover -s tests"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugin" / "tools"))
import load_manifest  # noqa: E402
import work_packages as wp  # noqa: E402
from test_check_architecture import FILES, FLASH, MANIFEST, Project  # noqa: E402


def packages(files):
    with Project(MANIFEST, files) as p:
        return wp.packages(p.root, load_manifest.load(p.root / ".espstack/architecture" / "manifest")[0])


class WorkPackagesTest(unittest.TestCase):
    def test_order_follows_uses(self):
        pkgs = packages({k: v for k, v in FILES.items() if not k.endswith(".c")})
        self.assertEqual([p["component"] for p in pkgs], ["flash", "main"])
        flash, main = pkgs
        self.assertEqual(flash["folder"], FLASH)
        self.assertEqual(flash["headers"], ["storage.h"])
        self.assertEqual(flash["requirements"], ["NF-REQ-002"])
        self.assertEqual(main["after"], ["flash"])

    def test_code_done_is_no_package(self):
        pkgs = packages({k: v for k, v in FILES.items() if k != "main/ui.c"})
        self.assertEqual([(p["component"], p["after"]) for p in pkgs], [("main", [])])

    def test_all_built_is_empty(self):
        self.assertEqual(packages(FILES), [])


if __name__ == "__main__":
    unittest.main()
