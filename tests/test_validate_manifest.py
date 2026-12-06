"""Run: python -m unittest discover -s tests"""
import copy
import pathlib
import sys
import tempfile
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugin" / "tools"))
import validate_manifest as vm  # noqa: E402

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
        {"id": "ui", "subsystem": "core", "layer": "app", "path": "components/ui", "description": "UI", "depends_on": ["flash_drv"]},
        {"id": "flash_drv", "subsystem": "core", "layer": "drivers", "path": "components/flash_drv", "description": "flash driver", "hardware": ["flash"]},
    ],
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

    def test_path_is_required(self):
        d = m(a=lambda d: d["components"][0].pop("path"))
        self.assertTrue(any("'path' is a required property" in e for e in validate(d)))

    def test_path_is_main_or_a_component_directory(self):
        d = m(a=lambda d: d["components"][0].update(path="src/ui"))
        self.assertTrue(any("does not match" in e for e in validate(d)))

    def test_gateway_target_architecture_is_valid(self):
        load = lambda n: yaml.safe_load((GATEWAY / n).read_text(encoding="utf-8"))
        self.assertEqual(vm.validate(load("architecture.yaml"), load("world.yaml")), [])


def nested(d):
    """core owns store, which holds flash_drv; ui directs store as a whole."""
    d["subsystems"].append({"id": "store", "parent": "core", "description": "storage"})
    d["components"][1]["subsystem"] = "store"
    d["components"][0]["depends_on"] = ["store"]


class Nesting(unittest.TestCase):
    def test_nested_subsystem_is_valid(self):
        self.assertEqual(validate(m(a=nested)), [])

    def test_subsystem_dependency_expands_to_its_members(self):
        d = m(a=nested, b=lambda d: d["subsystems"][1].update(depends_on=["ui"]))
        self.assertEqual(vm.effective_deps(split(d)[0]), {"ui": ["flash_drv"], "flash_drv": ["ui"]})
        errors = validate(d)
        self.assertTrue(any("upward" in e for e in errors), errors)
        self.assertTrue(any("dependency cycle" in e for e in errors), errors)

    def test_owner_dependency_reaches_inner_components(self):
        d = m(a=nested, b=lambda d: d["components"][0].pop("depends_on"),
              c=lambda d: d["subsystems"].append({"id": "top", "description": "t", "depends_on": ["store"]}),
              e=lambda d: d["components"][0].update(subsystem="top"))
        self.assertEqual(vm.effective_deps(split(d)[0])["ui"], ["flash_drv"])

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

    def test_subsystem_undeclared_dependency(self):
        errors = validate(m(a=nested, b=lambda d: d["subsystems"][1].update(depends_on=["ghost"])))
        self.assertIn("subsystem store: depends on undeclared component or subsystem ghost", errors)


class Rejects(unittest.TestCase):
    def check(self, manifest, fragment):
        errors = validate(manifest)
        self.assertTrue(any(fragment in e for e in errors), errors)

    def test_schema_unknown_key(self):
        self.check(m(a=lambda d: d.update(extra=1)), "Additional properties")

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

    def test_world_keys_belong_to_the_brief(self):
        errors = vm.validate(copy.deepcopy(MINIMAL), {})
        self.assertTrue(any("'system' were unexpected" in e or "system" in e for e in errors), errors)

    def test_duplicate_task(self):
        self.check(m(a=lambda d: d["tasks"].append(dict(d["tasks"][0]))), "task ui: id used twice")

    def test_undeclared_layer(self):
        self.check(m(a=lambda d: d["components"][0].update(layer="nope")), "layer nope is not declared")

    def test_undeclared_dependency(self):
        self.check(m(a=lambda d: d["components"][0].update(depends_on=["ghost"])), "undeclared component ghost")

    def test_self_dependency(self):
        self.check(m(a=lambda d: d["components"][0].update(depends_on=["ui"])), "depends on itself")

    def test_upward(self):
        self.check(m(a=lambda d: d["components"][1].update(depends_on=["ui"])), "upward")

    def test_sideways_forbidden(self):
        def edit(d):
            d["allow_sideways"] = False
            d["components"].append({"id": "logger", "subsystem": "core", "layer": "app", "path": "components/logger", "description": "log"})
            d["components"][0]["depends_on"].append("logger")
        self.check(m(a=edit), "same layer")

    def test_cycle(self):
        def edit(d):
            d["components"] += [
                {"id": "a", "subsystem": "core", "layer": "app", "path": "components/a", "description": "a", "depends_on": ["b"]},
                {"id": "b", "subsystem": "core", "layer": "app", "path": "components/b", "description": "b", "depends_on": ["a"]},
            ]
        self.check(m(a=edit), "dependency cycle: a -> b -> a")

    def test_subsystems_required(self):
        self.check(m(a=lambda d: d.pop("subsystems")), "'subsystems' is a required property")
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


class Cli(unittest.TestCase):
    def run_on(self, text, world=None):
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "manifest" / "architecture.yaml"
            p.parent.mkdir()
            p.write_text(text, encoding="utf-8")
            if world is not None:
                (pathlib.Path(tmp) / "brief").mkdir()
                (pathlib.Path(tmp) / "brief" / "world.yaml").write_text(yaml.safe_dump(world), encoding="utf-8")
            return vm.main(["validate_manifest.py", str(p)])

    def test_valid_exits_0(self):
        manifest, world = split(copy.deepcopy(MINIMAL))
        self.assertEqual(self.run_on(yaml.safe_dump(manifest), world), 0)

    def test_hardware_needs_the_brief(self):
        manifest, _ = split(copy.deepcopy(MINIMAL))
        self.assertEqual(self.run_on(yaml.safe_dump(manifest)), 1)

    def test_invalid_exits_1(self):
        self.assertEqual(self.run_on("version: 2\n"), 1)

    def test_broken_yaml_exits_1(self):
        self.assertEqual(self.run_on("layers: [\n"), 1)

    def test_empty_file_exits_1(self):
        self.assertEqual(self.run_on(""), 1)


if __name__ == "__main__":
    unittest.main()
