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
import check_architecture as ca  # noqa: E402
import load_manifest  # noqa: E402
from manifest_files import write_manifest  # noqa: E402

MANIFEST = {
    "version": 1,
    "subsystems": [{"id": "core", "description": "everything"}],
    "layers": [{"id": "app", "description": "top"}, {"id": "drivers", "description": "bottom"}],
    "components": [
        {"id": "ui", "subsystem": "core", "layer": "app", "path": "main", "description": "UI",
         "uses": ["flash.h"], "idf_requires": ["esp_timer"]},
        {"id": "flash", "subsystem": "core", "layer": "drivers", "path": "components/flash", "description": "flash",
         "interfaces": [{"header": "flash.h"}], "idf_requires": ["esp_driver_spi"]},
    ],
}

FILES = {
    "main/CMakeLists.txt": 'idf_component_register(SRCS "ui.c" INCLUDE_DIRS "." PRIV_REQUIRES flash esp_timer)\n',
    "main/ui.c": '#include "flash.h"\n#include "esp_timer.h"\n',
    "components/flash/CMakeLists.txt": 'idf_component_register(SRCS "flash.c" INCLUDE_DIRS "include"\n  REQUIRES esp_driver_spi)\n',
    "components/flash/include/flash.h": "void flash_read(void);\n",
    "components/flash/flash.c": '#include "flash.h"\n',
}


class Project:
    """A throwaway ESP-IDF project on disk."""

    def __init__(self, manifest=MANIFEST, files=FILES):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        write_manifest(self.root / ".esp-architecture" / "manifest", manifest)
        for path, text in files.items():
            self.write(path, text)

    def write(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def violations(self):
        return ca.find_violations(self.root, load_manifest.load(self.root / ".esp-architecture" / "manifest")[0])

    def run(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ca.main(["check_architecture.py", "--project", str(self.root), *args])
        return code, out.getvalue()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.tmp.cleanup()


def with_components(*comps):
    return dict(MANIFEST, components=list(comps))


class Violations(unittest.TestCase):
    def test_clean_project(self):
        with Project() as p:
            self.assertEqual(p.violations(), {})
            self.assertEqual(p.run()[0], 0)

    def test_a_component_in_a_nested_subsystem_is_checked_the_same(self):
        ui, flash = (dict(c) for c in MANIFEST["components"])
        flash["subsystem"] = "store"
        m = dict(MANIFEST, subsystems=MANIFEST["subsystems"] + [{"id": "store", "parent": "core", "description": "s"}],
                 components=[ui, flash])
        with Project(m) as p:
            self.assertEqual(p.violations(), {})

    def test_undeclared_include_is_upward(self):
        with Project() as p:
            p.write("components/flash/flash.c", '#include "flash.h"\n\n#include "ui.h"\n')
            p.write("main/ui.h", "")
            v = p.violations()
            self.assertEqual(v["include flash -> ui"], "components/flash/flash.c:3 (upward)")

    def test_requires_not_allowed(self):
        with Project() as p:
            p.write("components/flash/CMakeLists.txt", 'idf_component_register(SRCS "flash.c" REQUIRES esp_driver_spi esp_wifi)\n')
            self.assertIn("requires flash -> esp_wifi", p.violations())

    def test_managed_dependency_counts_as_requirement(self):
        with Project() as p:
            p.write("main/idf_component.yml", "dependencies:\n  idf: '>=6.0'\n  espressif/mqtt: '^1.1.0'\n")
            self.assertEqual(list(p.violations()), ["requires main -> espressif/mqtt"])

    def test_managed_dependency_allowed_in_either_spelling(self):
        m = with_components(dict(MANIFEST["components"][0], idf_requires=["esp_timer", "espressif__mqtt"]),
                            MANIFEST["components"][1])
        with Project(manifest=m) as p:
            p.write("main/idf_component.yml", "dependencies:\n  espressif/mqtt: '*'\n")
            self.assertEqual(p.violations(), {})

    def test_shared_component_directory(self):
        m = with_components(
            dict(MANIFEST["components"][0], sources=["main/ui.c"]),
            {"id": "log", "subsystem": "core", "layer": "app", "path": "main", "sources": ["main/log.c"], "description": "log"},
            MANIFEST["components"][1])
        with Project(manifest=m) as p:
            p.write("main/log.c", "")
            v = p.violations()
            self.assertIn("shared ui", v)
            self.assertIn("shared log", v)

    def test_unowned_file(self):
        m = with_components(dict(MANIFEST["components"][0], sources=["main/ui.c"]), MANIFEST["components"][1])
        with Project(manifest=m) as p:
            p.write("main/extra.c", "")
            self.assertIn("unowned main/extra.c", p.violations())

    def test_ambiguous_file(self):
        m = with_components(MANIFEST["components"][0],
                            dict(MANIFEST["components"][1], sources=["components/flash/*.c", "main/ui.c"]))
        with Project(manifest=m) as p:
            self.assertIn("ambiguous main/ui.c", p.violations())

    def test_missing_component(self):
        m = with_components(MANIFEST["components"][0], dict(MANIFEST["components"][1], path="components/gone"))
        with Project(manifest=m) as p:
            self.assertIn("missing flash", p.violations())

    def test_cmake_comments_and_variables_ignored(self):
        with Project() as p:
            p.write("components/flash/CMakeLists.txt",
                    '# REQUIRES esp_wifi\nidf_component_register(SRCS "flash.c" REQUIRES esp_driver_spi) # esp_wifi\n')
            self.assertEqual(p.violations(), {})


class Report(unittest.TestCase):
    def test_manifest_without_code_is_all_missing_and_passes(self):
        with Project(files={}) as p:
            code, out = p.run()
            self.assertEqual(code, 0)
            self.assertIn("missing: flash, ui", out)
            self.assertIn("0 of 2 components have code, 0 violations", out)

    def test_progress_counts_components_with_code(self):
        with Project(files={k: v for k, v in FILES.items() if k.startswith("components/")}) as p:
            code, out = p.run()
            self.assertEqual(code, 0)
            self.assertIn("missing: ui", out)
            self.assertIn("1 of 2 components have code", out)

    def test_forbidden_include_fails(self):
        with Project() as p:
            p.write("components/flash/flash.c", '#include "ui.h"\n')
            p.write("main/ui.h", "")
            code, out = p.run()
            self.assertEqual(code, 1)
            self.assertIn("violation: include flash -> ui", out)

    def test_violation_with_missing_component_fails(self):
        m = with_components(*MANIFEST["components"],
                            {"id": "radio", "subsystem": "core", "layer": "drivers", "path": "components/radio", "description": "r"})
        with Project(manifest=m) as p:
            p.write("components/flash/CMakeLists.txt", 'idf_component_register(SRCS "flash.c" REQUIRES esp_wifi)\n')
            code, out = p.run()
            self.assertEqual(code, 1)
            self.assertIn("violation: requires flash -> esp_wifi", out)
            self.assertIn("missing: radio", out)

    def test_bad_usage_exits_2(self):
        with Project() as p, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as e:
                p.run("--baseline", "x")
            self.assertEqual(e.exception.code, 2)

    def test_invalid_manifest_stops_the_check(self):
        with Project() as p:
            p.write(".esp-architecture/manifest/layers.yaml", "version: 1\n")
            code, out = p.run()
            self.assertEqual(code, 1)
            self.assertIn("Fix the manifest first", out)

    def test_manifest_is_checked_with_the_brief_world(self):
        m = with_components(MANIFEST["components"][0], dict(MANIFEST["components"][1], hardware=["spi2"]))
        with Project(manifest=m) as p:
            code, out = p.run()
            self.assertEqual(code, 1)
            self.assertIn("hardware spi2 is not a bus or device of the brief", out)
            p.write(".esp-architecture/brief/world.yaml",
                    yaml.safe_dump({"version": 1, "hardware": {"buses": [{"id": "spi2", "kind": "spi", "description": "SPI"}]}}))
            self.assertEqual(p.run()[0], 0)


if __name__ == "__main__":
    unittest.main()
