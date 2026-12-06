"""Run: python -m unittest discover -s tests"""
import copy
import pathlib
import sys
import tempfile
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugin" / "tools"))
import load_manifest as lm  # noqa: E402
import validate_manifest as vm  # noqa: E402
from manifest_files import write_manifest  # noqa: E402

GATEWAY = ROOT / "examples" / "gateway"
WORLD_KEYS = ("system", "context", "hardware")

MINIMAL = {
    "version": 1,
    "system": {"name": "demo", "description": "demo device"},
    "context": {
        "actors": [{"id": "user", "kind": "person", "description": "presses the button"}],
        "flows": [{"from": "user", "to": "system", "data": "button press"}],
    },
    "hardware": {
        "buses": [{"id": "spi2", "kind": "spi", "description": "SPI bus"}],
        "devices": [{"id": "flash", "bus": "spi2", "description": "external flash"}],
    },
    "subsystems": [{"id": "core", "description": "everything"}],
    "layers": [{"id": "app", "description": "top"}, {"id": "drivers", "description": "bottom"}],
    "components": [
        {"id": "ui", "subsystem": "core", "feature": "display", "layer": "app", "description": "UI", "uses": ["storage.h"]},
        {"id": "flash_drv", "subsystem": "core", "feature": "storage", "layer": "drivers", "description": "flash driver", "hardware": ["flash"]},
    ],
    "features": [{"id": "display", "description": "shows things", "requirements": ["F-REQ-001"]}],
    "core": [{"id": "storage", "description": "keeps things", "requirements": ["NF-REQ-002"],
              "api": [{"header": "storage.h", "implemented_by": "flash_drv"}]}],
    "tasks": [{"id": "ui", "component": "ui", "priority": 3, "stack": 4096}],
}


def split(d):
    """MINIMAL-style dict -> (manifest, world): the brief's part goes to world.yaml."""
    world = {"version": 1, **{k: d[k] for k in WORLD_KEYS if k in d}}
    return {k: v for k, v in d.items() if k not in WORLD_KEYS}, world


def validate(d):
    return vm.validate(*split(d))


def m(**edits):
    """MINIMAL with edits applied by callables: m(x=lambda d: ...)."""
    d = copy.deepcopy(MINIMAL)
    for f in edits.values():
        f(d)
    return d


class Valid(unittest.TestCase):
    def test_minimal_is_valid(self):
        self.assertEqual(validate(copy.deepcopy(MINIMAL)), [])

    def test_gateway_target_architecture_is_valid(self):
        manifest, errors = lm.load(GATEWAY / "manifest")
        self.assertEqual(errors, [])
        world = yaml.safe_load((GATEWAY / "world.yaml").read_text(encoding="utf-8"))
        self.assertEqual(vm.validate(manifest, world), [])


def nested(d):
    """core owns store, which holds flash_drv."""
    d["subsystems"].append({"id": "store", "parent": "core", "description": "storage"})
    d["components"][1]["subsystem"] = "store"


class Nesting(unittest.TestCase):
    def test_nested_subsystem_is_valid(self):
        self.assertEqual(validate(m(a=nested)), [])

    def test_edges_are_the_components_own_uses(self):
        self.assertEqual(vm.effective_deps(split(m(a=nested))[0]), {"ui": ["flash_drv"], "flash_drv": []})

    def test_subsystem_has_no_uses(self):
        errors = validate(m(a=nested, b=lambda d: d["subsystems"][1].update(uses=["ui.h"])))
        self.assertTrue(any("Additional properties" in e and "uses" in e for e in errors), errors)

    def test_subsystem_layer_must_be_declared(self):
        errors = validate(m(a=nested, b=lambda d: d["subsystems"][1].update(layer="ghost")))
        self.assertIn("subsystem store: layer ghost is not declared", errors)

    def test_subsystem_box_obeys_the_layer_order(self):
        d = m(a=nested, b=lambda d: d["subsystems"][1].update(layer="drivers"))
        self.assertEqual(validate(d), [])
        self.assertEqual(vm.layer_lines(split(d)[0]), [("ui", "store")])
        errors = validate(m(a=nested, b=lambda d: d["subsystems"][1].update(layer="app"),
                            c=lambda d: d.update(allow_sideways=False)))
        self.assertIn("box ui uses store in the layering diagram: same layer, allow_sideways is false", errors)

    def test_undeclared_parent(self):
        errors = validate(m(a=nested, b=lambda d: d["subsystems"][1].update(parent="ghost")))
        self.assertIn("subsystem store: parent ghost is not declared", errors)

    def test_parent_cycle(self):
        errors = validate(m(a=nested, b=lambda d: d["subsystems"][0].update(parent="store")))
        self.assertIn("subsystem core: parent cycle", errors)


class Rejects(unittest.TestCase):
    def check(self, manifest, fragment):
        errors = validate(manifest)
        self.assertTrue(any(fragment in e for e in errors), errors)

    def test_schema_unknown_key(self):
        self.check(m(a=lambda d: d["components"][0].update(extra=1)), "Additional properties")
        self.check(m(a=lambda d: d["components"][0].update(name="UI")), "Additional properties")
        self.check(m(a=lambda d: d["components"][0].update(depends_on=["flash_drv"])), "Additional properties")

    def test_schema_bad_id(self):
        self.check(m(a=lambda d: d["components"][0].update(id="Bad-Id")), "does not match")

    def test_duplicate_id_across_kinds(self):
        self.check(m(a=lambda d: d["components"][1].update(id="flash")), "id used twice")

    def test_reserved_system_id(self):
        self.check(m(a=lambda d: d["components"][0].update(id="system")), "id used twice")

    def test_id_used_by_the_brief(self):
        self.check(m(a=lambda d: d["subsystems"][0].update(id="user")), "subsystem user: id used twice, or by the brief")

    def test_class_must_exist(self):
        self.assertEqual(validate(m(a=lambda d: d["subsystems"][0].update({"class": "owner"}))), [])
        self.check(m(a=lambda d: d["subsystems"][0].update({"class": "fancy"})), "class fancy is not in")

    def test_shared_block_needs_class_and_badge(self):
        shared = lambda **kw: m(a=lambda d: d["subsystems"][0].update(kw))
        self.assertEqual(validate(shared(**{"class": "shared_1", "badge": "C"})), [])
        self.check(shared(**{"class": "shared_1"}), "needs both a shared_N class and a badge")
        self.check(shared(badge="C"), "needs both a shared_N class and a badge")
        self.check(shared(**{"class": "shared_1", "badge": "c"}), "does not match")

    def test_aspects(self):
        ok = {"device": "flash", "bus": "spi2", "title": "storage", "names": ["settings", "images"]}
        self.assertEqual(validate(m(a=lambda d: d.update(aspects=[ok]))), [])
        self.check(m(a=lambda d: d.update(aspects=[dict(ok, device="lcd")])), "device lcd is not in the brief")
        self.check(m(a=lambda d: d.update(aspects=[dict(ok, bus="i2c0")])), "not on bus i2c0")
        self.check(m(a=lambda d: d.update(aspects=[{k: v for k, v in ok.items() if k != "title"}])), "needs a title")
        self.check(m(a=lambda d: d.update(aspects=[ok, ok])), "listed twice")

    def test_duplicate_task(self):
        self.check(m(a=lambda d: d["tasks"].append(dict(d["tasks"][0]))), "task ui: id used twice")

    def test_undeclared_layer(self):
        self.check(m(a=lambda d: d["components"][0].update(layer="nope")), "layer nope is not declared")

    def test_undeclared_dependency(self):
        self.check(m(a=lambda d: d["components"][0].update(uses=["ghost.h"])), "uses unknown header ghost.h")

    def test_self_dependency(self):
        self.check(m(a=lambda d: d["components"][0].update(interfaces=[{"header": "ui.h"}], uses=["ui.h"])),
                   "uses its own header ui.h")

    def test_upward(self):
        self.check(m(a=lambda d: d["components"][1].update(uses=["ui.h"]),
                     b=lambda d: d["components"][0].update(interfaces=[{"header": "ui.h"}])), "upward")

    def test_at_most_one_driver_layer(self):
        def edit(d):
            for l in d["layers"]:
                l["drivers"] = True
        self.check(m(a=edit), "only one layer can hold the drivers")

    def test_sideways_forbidden(self):
        def edit(d):
            d["allow_sideways"] = False
            d["components"].append({"id": "logger", "subsystem": "core", "layer": "app", "description": "log",
                                   "interfaces": [{"header": "logger.h"}]})
            d["components"][0]["uses"].append("logger.h")
        self.check(m(a=edit), "same layer")

    def test_cycle(self):
        def edit(d):
            d["components"] += [
                {"id": "a", "subsystem": "core", "layer": "app", "description": "a", "uses": ["b.h"], "interfaces": [{"header": "a.h"}]},
                {"id": "b", "subsystem": "core", "layer": "app", "description": "b", "uses": ["a.h"], "interfaces": [{"header": "b.h"}]},
            ]
        self.check(m(a=edit), "dependency cycle: a -> b -> a")

    def test_subsystems_required(self):
        self.check(m(a=lambda d: d.update(subsystems=[])), "should be non-empty")
        self.check(m(a=lambda d: d["components"][0].pop("subsystem")), "'subsystem' is a required property")

    def test_undeclared_subsystem(self):
        self.check(m(a=lambda d: d["components"][0].update(subsystem="nope")), "subsystem nope is not declared")

    def test_empty_subsystem(self):
        self.check(m(a=lambda d: d["subsystems"].append({"id": "radio", "description": "r"})),
                   "subsystem radio: no component or inner subsystem belongs to it")

    def test_subsystem_id_unique_across_kinds(self):
        self.check(m(a=lambda d: d["subsystems"].append({"id": "ui", "description": "u"})), "component ui: id used twice")

    def test_component_unknown_hardware(self):
        self.check(m(a=lambda d: d["components"][1].update(hardware=["lcd"])), "hardware lcd")

    def test_task_unknown_component(self):
        self.check(m(a=lambda d: d["tasks"][0].update(component="ghost")), "component ghost is not declared")


class Headers(unittest.TestCase):
    def check(self, manifest, fragment):
        errors = validate(manifest)
        self.assertTrue(any(fragment in e for e in errors), errors)

    def test_non_snake_case_ids(self):
        for bad in ("Flash", "flash-drv", "flash__drv", "flash_", "1flash"):
            self.check(m(a=lambda d: d["components"][1].update(id=bad)), "does not match")

    def test_duplicate_header(self):
        self.check(m(a=lambda d: d["components"][0].update(interfaces=[{"header": "storage.h"}])), "header storage.h: declared twice")

    def test_header_name_follows_the_component(self):
        self.check(m(a=lambda d: d["components"][1].update(interfaces=[{"header": "flash_drv.h"}, {"header": "other.h"}],
                                                           uses=[])), "header other.h must be flash_drv.h or flash_drv_<role>.h")
        self.check(m(a=lambda d: d["components"][1].update(interfaces=[{"header": "flash_drv.h"}, {"header": "flash_driver.h"}])),
                   "must be flash_drv.h or flash_drv_<role>.h")
        self.check(m(a=lambda d: d["components"][1].update(interfaces=[{"header": "Flash_drv.h"}])), "does not match")

    def test_includes_stay_in_the_component(self):
        def edit(d):
            d["components"][1]["interfaces"] = [{"header": "flash_drv.h", "includes": ["flash_drv_close.h"]}, {"header": "flash_drv_close.h"}]
            d["components"][0]["interfaces"] = [{"header": "ui.h", "includes": ["flash_drv.h"]}]
        errors = validate(m(a=edit))
        self.assertIn("header ui.h: includes flash_drv.h, which is not a header of component ui", errors)
        self.assertFalse(any("flash_drv_close.h" in e for e in errors), errors)  # included by a sibling: used

    def test_includes_unknown_header(self):
        self.check(m(a=lambda d: d["components"][1].update(interfaces=[{"header": "flash_drv.h", "includes": ["ghost.h"]}])),
                   "ghost.h, which is not a declared header")

    def test_unused_header(self):
        self.check(m(a=lambda d: d["components"][1].update(interfaces=[{"header": "flash_drv_close.h"}])),
                   "header flash_drv_close.h: declared in component flash_drv but nothing uses it")
        self.check(m(a=lambda d: d["components"][0].pop("uses")), "header storage.h: declared in core storage api but nothing uses it")

    def test_derived_edges(self):
        d = split(m())[0]
        self.assertEqual(vm.effective_deps(d), {"ui": ["flash_drv"], "flash_drv": []})  # an api header: the edge lands on its implementer
        self.assertEqual(vm.shown("flash_drv"), "flash drv")


def comp(i, layer, feature, **kw):
    return {"id": i, "subsystem": "core", "layer": layer, **({"feature": feature} if feature else {}), "description": i, **kw}


def entry(i, req, **kw):
    return {"id": i, "description": i, "requirements": [req], **kw}


class Features(unittest.TestCase):
    def check(self, manifest, fragment):
        errors = validate(manifest)
        self.assertTrue(any(fragment in e for e in errors), errors)

    def test_feature_is_required_but_for_main(self):
        self.check(m(a=lambda d: d["components"][0].pop("feature")), "component ui: feature is required")
        self.assertEqual(validate(m(a=lambda d: d["components"].append(comp("main", "app", None)))), [])

    def test_main_belongs_to_no_feature(self):
        self.check(m(a=lambda d: d["components"].append(comp("main", "app", "display"))), "component main: belongs to no feature")

    def test_unknown_feature(self):
        self.check(m(a=lambda d: d["components"][0].update(feature="ghost")), "feature ghost is not declared in features.yaml")

    def test_folders_are_derived(self):
        d = split(m(a=lambda d: d["components"].append(comp("main", "app", None))))[0]
        paths = {c["id"]: vm.component_path(d, c) for c in d["components"]}
        self.assertEqual(paths, {"ui": "components/features/display/impl/ui", "flash_drv": "components/core/storage/impl/flash_drv",
                                 "main": "main"})
        self.assertEqual(vm.api_path("core", "storage"), "components/core/storage/storage_api")

    def test_entry_needs_a_requirement(self):
        self.check(m(a=lambda d: d["features"][0].update(requirements=[])), "should be non-empty")
        self.check(m(a=lambda d: d["features"][0].pop("requirements")), "'requirements' is a required property")

    def test_requirement_in_one_entry_only(self):
        self.check(m(a=lambda d: d["core"][0].update(requirements=["F-REQ-001"])), "F-REQ-001: in both display and storage")

    def test_entry_ids_are_unique(self):
        self.check(m(a=lambda d: d["core"][0].update(id="display")), "id used twice in features.yaml")

    def test_implemented_by(self):
        self.check(m(a=lambda d: d["core"][0]["api"][0].update(implemented_by="ui")),
                   "api storage.h is implemented_by ui, which is not a component of storage")
        self.check(m(a=lambda d: d["core"][0]["api"][0].update(implemented_by="ghost")), "implemented_by ghost, which is not declared")

    def test_api_header_names_and_unused(self):
        self.check(m(a=lambda d: d["core"][0]["api"][0].update(header="store.h")), "header store.h must be storage.h or storage_<role>.h")
        self.check(m(a=lambda d: d["components"][0].pop("uses")), "nothing uses it")
        # the implementer using its own api does not count as a user
        self.check(m(a=lambda d: d["components"][0].pop("uses"), b=lambda d: d["components"][1].update(uses=["storage.h"])), "nothing uses it")

    def test_api_includes_stay_in_the_api(self):
        def edit(d):
            d["core"][0]["api"] = [{"header": "storage.h", "includes": ["storage_types.h"], "implemented_by": "flash_drv"},
                                   {"header": "storage_types.h", "implemented_by": "flash_drv"}]
        self.assertEqual(validate(m(a=edit)), [])
        self.check(m(a=lambda d: d["core"][0]["api"][0].update(includes=["ui.h"])), "ui.h, which is not a declared header")

    def test_api_component_name_is_taken(self):
        self.check(m(a=lambda d: d["components"][0].update(id="storage_api")), "the api component storage_api has the id of a component")

    def test_component_interface_stays_in_its_entry(self):
        def edit(d):
            d["components"][1]["interfaces"] = [{"header": "flash_drv.h"}]
            d["components"][0]["uses"] = ["storage.h", "flash_drv.h"]
        self.check(m(a=edit), "component ui: flash_drv.h is an interface of component flash_drv; only components of storage may use it")

    def test_component_interface_is_used_inside_its_entry(self):
        def edit(d):
            d["components"].append(comp("flash_helper", "drivers", "storage", uses=["flash_drv.h"]))
            d["components"][1]["interfaces"] = [{"header": "flash_drv.h"}]
        self.assertEqual(validate(m(a=edit)), [])

    def test_main_uses_only_api_headers(self):
        def edit(d):
            d["components"].append(comp("main", "app", None, uses=["storage.h", "flash_drv.h"]))
            d["components"][1]["interfaces"] = [{"header": "flash_drv.h"}]
        self.check(m(a=edit), "component main: flash_drv.h is an interface of component flash_drv; only components of storage may use it")

    def test_core_never_uses_a_feature(self):
        def edit(d):
            d["features"][0]["api"] = [{"header": "display.h", "implemented_by": "ui"}]
            d["components"][1]["uses"] = ["display.h"]
            d["components"][1]["layer"] = "app"
        self.check(m(a=edit), "core group storage uses feature display")

    def test_features_form_no_cycle(self):
        def edit(d):
            d["features"] += [entry("a", "F-REQ-003", api=[{"header": "a.h", "implemented_by": "a_impl"}]),
                              entry("b", "F-REQ-002", api=[{"header": "b.h", "implemented_by": "b_impl"}])]
            d["components"] += [comp("a_impl", "app", "a", uses=["b.h"]), comp("b_impl", "app", "b", uses=["a.h"])]
        self.check(m(a=edit), "dependency cycle between a -> b -> a")

    def test_feature_may_use_core_and_other_features(self):
        def edit(d):
            d["features"] += [entry("a", "F-REQ-003", api=[{"header": "a.h", "implemented_by": "a_impl"}]),
                              entry("b", "F-REQ-002")]
            d["components"] += [comp("a_impl", "app", "a", uses=["storage.h"]), comp("b_impl", "app", "b", uses=["a.h"])]
        self.assertEqual(validate(m(a=edit)), [])


class Cli(unittest.TestCase):
    def run_on(self, manifest, world=None, edit=None):
        """Write manifest (a joined dict) as a manifest folder, let edit(folder) change it, then run the CLI."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp) / "manifest"
            write_manifest(folder, manifest)
            if edit:
                edit(folder)
            if world is not None:
                (pathlib.Path(tmp) / "brief").mkdir()
                (pathlib.Path(tmp) / "brief" / "world.yaml").write_text(yaml.safe_dump(world), encoding="utf-8")
            return vm.main(["validate_manifest.py", str(folder)])

    def test_valid_exits_0(self):
        manifest, world = split(copy.deepcopy(MINIMAL))
        self.assertEqual(self.run_on(manifest, world), 0)

    def test_hardware_needs_the_brief(self):
        manifest, _ = split(copy.deepcopy(MINIMAL))
        self.assertEqual(self.run_on(manifest), 1)

    def test_file_name_must_be_the_component_id(self):
        manifest, world = split(copy.deepcopy(MINIMAL))
        self.assertEqual(self.run_on(manifest, world, lambda f: (f / "components" / "ui.yaml").rename(f / "components" / "gui.yaml")), 1)
        _, errors = lm.load(self.folder_with(lambda f: (f / "components" / "ui.yaml").rename(f / "components" / "gui.yaml")))
        self.assertTrue(any("file name must be the component's id" in e for e in errors), errors)

    def folder_with(self, edit):
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp, ignore_errors=True))
        write_manifest(pathlib.Path(tmp), split(copy.deepcopy(MINIMAL))[0])
        edit(pathlib.Path(tmp))
        return tmp

    def test_stray_and_missing_files(self):
        _, errors = lm.load(self.folder_with(lambda f: (f / "extra.yaml").write_text("version: 1\n")))
        self.assertIn("extra.yaml: not a manifest file", errors)
        _, errors = lm.load(self.folder_with(lambda f: (f / "layers.yaml").unlink()))
        self.assertIn("layers.yaml: missing", errors)
        _, errors = lm.load(self.folder_with(lambda f: (f / "components" / "readme.md").write_text("x")))
        self.assertTrue(any("readme.md" in e for e in errors), errors)

    def test_every_file_has_a_version(self):
        _, errors = lm.load(self.folder_with(lambda f: (f / "layers.yaml").write_text("layers: [{id: app, description: top}]\n")))
        self.assertTrue(any("'version' is a required property" in e for e in errors), errors)

    def test_broken_yaml_exits_1(self):
        manifest, world = split(copy.deepcopy(MINIMAL))
        self.assertEqual(self.run_on(manifest, world, lambda f: (f / "layers.yaml").write_text("layers: [\n")), 1)

    def test_empty_file_exits_1(self):
        manifest, world = split(copy.deepcopy(MINIMAL))
        self.assertEqual(self.run_on(manifest, world, lambda f: (f / "subsystems.yaml").write_text("")), 1)

    def test_not_a_folder_exits_1(self):
        self.assertEqual(vm.main(["validate_manifest.py", "no/such/folder"]), 1)


if __name__ == "__main__":
    unittest.main()
