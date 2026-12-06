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
    "features": [{"id": "display", "description": "shows things", "requirements": ["F-REQ-001"]}],
    "core": [{"id": "storage", "description": "keeps things", "requirements": ["NF-REQ-002"],
              "api": [{"header": "storage.h", "implemented_by": "flash"}]}],
    "components": [
        {"id": "main", "subsystem": "core", "layer": "app", "description": "starts it",
         "uses": ["storage.h"], "idf_requires": ["esp_timer"]},
        {"id": "flash", "subsystem": "core", "feature": "storage", "layer": "drivers", "description": "flash",
         "idf_requires": ["esp_driver_spi"]},
    ],
}
FLASH = "components/core/storage/impl/flash"
API = "components/core/storage/storage_api"

FILES = {
    "main/CMakeLists.txt": 'idf_component_register(SRCS "ui.c" INCLUDE_DIRS "." PRIV_REQUIRES storage_api flash esp_timer)\n',
    "main/ui.c": '#include "storage.h"\n#include "esp_timer.h"\n',
    f"{API}/CMakeLists.txt": 'idf_component_register(INCLUDE_DIRS "include")\n',
    f"{API}/include/storage.h": "void storage_init(void);\nint storage_read(void);\n",
    f"{FLASH}/CMakeLists.txt": 'idf_component_register(SRCS "flash.c" PRIV_REQUIRES storage_api esp_driver_spi)\n',
    f"{FLASH}/flash.c": '#include "storage.h"\nvoid storage_init(void) {}\nint storage_read(void) { return 0; }\n',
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


def flash(**kw):
    return dict(MANIFEST["components"][1], **kw)


class Violations(unittest.TestCase):
    def test_clean_project(self):
        with Project() as p:
            self.assertEqual(p.violations(), {})
            self.assertEqual(p.run()[0], 0)

    def test_a_component_in_a_nested_subsystem_is_checked_the_same(self):
        m = dict(MANIFEST, subsystems=MANIFEST["subsystems"] + [{"id": "store", "parent": "core", "description": "s"}],
                 components=[MANIFEST["components"][0], flash(subsystem="store")])
        with Project(m) as p:
            self.assertEqual(p.violations(), {})

    def test_undeclared_include_is_upward(self):
        with Project() as p:
            p.write(f"{FLASH}/flash.c", '#include "storage.h"\n\n#include "ui.h"\n')
            p.write("main/ui.h", "")
            v = p.violations()
            self.assertEqual(v["include flash -> main"], f"{FLASH}/flash.c:3 (upward)")

    def test_include_of_a_header_not_in_uses(self):
        with Project() as p:
            p.write("main/ui.c", '#include "storage.h"\n#include "storage_private.h"\n')
            p.write(f"{FLASH}/storage_private.h", "")
            self.assertEqual(p.violations()["include main -> flash"], "main/ui.c:2")

    def test_a_feature_including_a_component_header_of_another_feature(self):
        m = dict(MANIFEST, features=MANIFEST["features"] + [{"id": "radio", "description": "r", "requirements": ["F-REQ-003"]}],
                 components=[*MANIFEST["components"], {"id": "modem", "subsystem": "core", "feature": "radio", "layer": "app",
                                                       "description": "m", "uses": ["storage.h"]}])
        with Project(m) as p:
            p.write("components/features/radio/impl/modem/CMakeLists.txt", 'idf_component_register(SRCS "modem.c" PRIV_REQUIRES storage_api)\n')
            p.write("components/features/radio/impl/modem/modem.c", '#include "storage.h"\n#include "storage_private.h"\n')
            p.write(f"{FLASH}/storage_private.h", "")
            self.assertEqual(list(p.violations()), ["include modem -> flash"])

    def test_requires_not_allowed(self):
        with Project() as p:
            p.write(f"{FLASH}/CMakeLists.txt", 'idf_component_register(SRCS "flash.c" REQUIRES storage_api esp_driver_spi esp_wifi)\n')
            self.assertIn("requires flash -> esp_wifi", p.violations())

    def test_main_may_link_every_implementer_and_nothing_else(self):
        with Project() as p:
            self.assertEqual(p.violations(), {})  # main requires flash, which implements storage.h
        m = dict(MANIFEST, components=[*MANIFEST["components"], {"id": "helper", "subsystem": "core", "feature": "storage", "layer": "drivers",
                                                                 "description": "h"}])
        with Project(m) as p:
            p.write("main/CMakeLists.txt", 'idf_component_register(SRCS "ui.c" PRIV_REQUIRES storage_api flash helper esp_timer)\n')
            p.write("components/core/storage/impl/helper/CMakeLists.txt", 'idf_component_register(SRCS "h.c")\n')
            p.write("components/core/storage/impl/helper/h.c", "")
            self.assertEqual(list(p.violations()), ["requires main -> helper"])  # it implements no api

    def test_a_component_requires_the_api_not_the_implementer(self):
        m = dict(MANIFEST, features=MANIFEST["features"] + [{"id": "radio", "description": "r", "requirements": ["F-REQ-003"]}],
                 components=[*MANIFEST["components"], {"id": "modem", "subsystem": "core", "feature": "radio", "layer": "app",
                                                       "description": "m", "uses": ["storage.h"]}])
        with Project(m) as p:
            p.write("components/features/radio/impl/modem/CMakeLists.txt", 'idf_component_register(SRCS "modem.c" PRIV_REQUIRES storage_api)\n')
            p.write("components/features/radio/impl/modem/modem.c", '#include "storage.h"\n')
            self.assertEqual(p.violations(), {})
            p.write("components/features/radio/impl/modem/CMakeLists.txt", 'idf_component_register(SRCS "modem.c" PRIV_REQUIRES flash)\n')
            self.assertIn("requires modem -> flash", p.violations())

    def test_managed_dependency_counts_as_requirement(self):
        with Project() as p:
            p.write("main/idf_component.yml", "dependencies:\n  idf: '>=6.0'\n  espressif/mqtt: '^1.1.0'\n")
            self.assertEqual(list(p.violations()), ["requires main -> espressif/mqtt"])

    def test_managed_dependency_allowed_in_either_spelling(self):
        m = with_components(dict(MANIFEST["components"][0], idf_requires=["esp_timer", "espressif__mqtt"]), MANIFEST["components"][1])
        with Project(manifest=m) as p:
            p.write("main/idf_component.yml", "dependencies:\n  espressif/mqtt: '*'\n")
            self.assertEqual(p.violations(), {})

    def test_a_component_in_the_wrong_folder(self):
        with Project() as p:
            p.write("components/flash/CMakeLists.txt", 'idf_component_register(SRCS "flash.c" PRIV_REQUIRES storage_api)\n')
            p.write("components/flash/flash.c", "")
            v = p.violations()
            self.assertIn("folder components/flash", v)
            self.assertNotIn("unowned components/flash/flash.c", v)

    def test_unowned_file(self):
        with Project() as p:
            p.write(f"{API}/include/other.h", "")
            self.assertEqual(list(p.violations()), [f"unowned {API}/include/other.h"])

    def test_main_files_need_a_main_component(self):
        m = dict(MANIFEST, features=MANIFEST["features"],
                 components=[{"id": "ui", "subsystem": "core", "feature": "display", "layer": "app", "description": "u", "uses": ["storage.h"]},
                             MANIFEST["components"][1]])
        with Project(m, files={**FILES, "main/extra.c": ""}) as p:
            self.assertIn("unowned main/extra.c", p.violations())

    def test_an_api_folder_is_header_only(self):
        with Project() as p:
            p.write(f"{API}/storage.c", "")
            self.assertIn(f"unowned {API}/storage.c", p.violations())

    def test_missing_component(self):
        with Project(files={k: v for k, v in FILES.items() if not k.startswith(FLASH)}) as p:
            self.assertEqual(list(p.violations()), ["missing flash"])

    def test_api_function_without_a_definition(self):
        with Project() as p:
            p.write(f"{FLASH}/flash.c", '#include "storage.h"\nvoid storage_init(void) {}\n')
            self.assertEqual(p.violations(), {"api storage.h storage_read": "no definition in flash"})

    def test_api_without_init(self):
        with Project() as p:
            p.write(f"{API}/include/storage.h", "int storage_read(void);\n")
            p.write(f"{FLASH}/flash.c", "int storage_read(void) { return 0; }\n")
            self.assertEqual(list(p.violations()), ["init storage.h"])

    def test_prototypes_by_regex(self):
        text = """/* void hidden(void); */
        #define MACRO(x) call(x);
        typedef void (*cb_t)(int);
        extern int counter;
        const char *storage_name(void);   // comment
        int storage_read(int (*cb)(int), unsigned long n);
        static inline int inline_one(void) { return 1; }
        """
        self.assertEqual(ca.prototypes(text), ["storage_name", "storage_read"])

    def test_cmake_comments_and_variables_ignored(self):
        with Project() as p:
            p.write(f"{FLASH}/CMakeLists.txt",
                    '# REQUIRES esp_wifi\nidf_component_register(SRCS "flash.c" PRIV_REQUIRES storage_api esp_driver_spi) # esp_wifi\n')
            self.assertEqual(p.violations(), {})

    def test_component_folders_are_found_at_the_derived_depths(self):
        with Project() as p:
            p.write("components/features/display/impl/ui/CMakeLists.txt", "")
            p.write("components/features/display/impl/ui/test/CMakeLists.txt", "")  # a component's own test folder
            found = sorted(d.relative_to(p.root).as_posix() for d in ca.idf_component_dirs(p.root))
            self.assertEqual(found, ["components/core/storage/impl/flash", "components/core/storage/storage_api",
                                     "components/features/display/impl/ui", "main"])


class Report(unittest.TestCase):
    def test_manifest_without_code_is_all_missing_and_passes(self):
        with Project(files={}) as p:
            code, out = p.run()
            self.assertEqual(code, 0)
            self.assertIn("missing: flash, main", out)
            self.assertIn("0 of 2 components have code, 0 violations", out)

    def test_progress_counts_components_with_code(self):
        with Project(files={k: v for k, v in FILES.items() if k.startswith("components/")}) as p:
            code, out = p.run()
            self.assertEqual(code, 0)
            self.assertIn("missing: main", out)
            self.assertIn("1 of 2 components have code", out)

    def test_forbidden_include_fails(self):
        with Project() as p:
            p.write(f"{FLASH}/flash.c", '#include "ui.h"\n')
            p.write("main/ui.h", "")
            code, out = p.run()
            self.assertEqual(code, 1)
            self.assertIn("violation: include flash -> main", out)

    def test_violation_with_missing_component_fails(self):
        m = with_components(*MANIFEST["components"],
                            {"id": "radio", "subsystem": "core", "feature": "storage", "layer": "drivers", "description": "r"})
        with Project(manifest=m) as p:
            p.write(f"{FLASH}/CMakeLists.txt", 'idf_component_register(SRCS "flash.c" PRIV_REQUIRES storage_api esp_wifi)\n')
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
        m = with_components(MANIFEST["components"][0], flash(hardware=["spi2"]))
        with Project(manifest=m) as p:
            code, out = p.run()
            self.assertEqual(code, 1)
            self.assertIn("hardware spi2 is not a bus or device of the brief", out)
            p.write(".esp-architecture/brief/world.yaml",
                    yaml.safe_dump({"version": 1, "hardware": {"buses": [{"id": "spi2", "kind": "spi", "description": "SPI"}]}}))
            self.assertEqual(p.run()[0], 0)


if __name__ == "__main__":
    unittest.main()
