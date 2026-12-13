"""Run: python -m unittest discover -s tests"""
import contextlib
import copy
import io
import pathlib
import sys
import tempfile
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugin" / "tools"))
import compare_diagrams as cd  # noqa: E402
import generate_diagrams as gd  # noqa: E402
from manifest_files import write_manifest  # noqa: E402
from test_check_architecture import MANIFEST  # noqa: E402

WORLD = {
    "version": 1,
    "system": {"name": "demo", "description": "demo"},
    "context": {"actors": [{"id": "user", "kind": "person", "description": "presses buttons"},
                           {"id": "cloud", "name": "Cloud", "kind": "system", "description": "backend"}],
                "flows": [{"from": "user", "to": "system", "data": 'says "hi"'},
                          {"from": "system", "to": "user", "data": "beeps"},
                          {"from": "user", "to": "cloud"}]},
    "hardware": {"processor": "ESP32",
                 "buses": [{"id": "spi2", "kind": "spi", "peripheral": "SPI2", "description": "SPI"},
                           {"id": "wifi", "kind": "wifi", "peripheral": "Wi-Fi", "description": "radio"}],
                 "devices": [{"id": "nor", "name": "NOR flash", "bus": "spi2", "description": "NOR flash"},
                             {"id": "lcd", "bus": "spi2", "description": "display"},
                             {"id": "phone", "bus": "wifi", "description": "phone"}]},
}
FULL = dict(copy.deepcopy(MANIFEST), **{
    "aspects": [{"device": "nor", "bus": "spi2", "title": "storage", "names": ["images", "fonts"]},
                {"device": "phone", "bus": "wifi", "names": ["messages"]}],
    "tasks": [{"id": "ui_task", "component": "ui", "priority": 3, "stack": 4096}],
})
FULL["subsystems"] = [{"id": "core", "class": "owner", "description": "everything"},
                      {"id": "flash_driver", "class": "driver", "description": "flash"}]
FULL["features"] = [{"id": "display", "description": "shows", "requirements": ["F-REQ-001"],
                     "api": [{"header": "display.h", "implemented_by": "ui"}]}]
FULL["core"] = [{"id": "storage", "description": "keeps", "requirements": ["NF-REQ-002"],
                 "api": [{"header": "storage.h", "implemented_by": "flash"}]}]
FULL["components"] = [
    {"id": "ui", "subsystem": "core", "feature": "display", "layer": "app", "description": "UI", "uses": ["storage.h"]},
    {"id": "flash", "subsystem": "flash_driver", "feature": "storage", "layer": "drivers", "description": "flash",
     "hardware": ["nor", "lcd"], "lines": ["read", "write"]},
    {"id": "main", "subsystem": "core", "layer": "app", "description": "main", "uses": ["display.h", "storage.h"]},
    {"id": "menu", "subsystem": "core", "feature": "display", "layer": "app", "description": "menu"},
]


def part(i, sub, layer="drivers", feature="modem", **kw):
    c = dict(id=i, subsystem=sub, layer=layer, description=i, **kw)
    return dict(c, feature=feature) if feature else c


# Owners inside owners; arrows between the components that use each other's headers (ORG-03).
NESTED = {
    "version": 1,
    "layers": [{"id": "app", "description": "top"}, {"id": "drivers", "description": "bottom"}],
    "features": [{"id": "modem", "description": "m", "requirements": ["F-REQ-001"],
                  "api": [{"header": "modem.h", "implemented_by": "modem_controller"}]}],
    "subsystems": [
        {"id": "top", "description": "entry"},
        {"id": "controller", "class": "owner", "description": "c"},
        {"id": "modem_bridge", "class": "owner", "parent": "controller", "description": "b"},
        {"id": "modem_driver", "class": "owner_driver", "description": "m"},
        {"id": "led", "class": "driver", "description": "l"},
    ],
    "components": [
        part("main", "top", "app", feature=None, uses=["modem.h"]),
        part("modem_controller", "controller", "app", uses=["operation.h", "data_link.h", "led_driver.h"]),
        part("to_modem_buffer", "modem_bridge", "app", uses=["data_link.h"]),
        part("to_autopilot_buffer", "modem_bridge", "app"),
        part("data_link", "modem_driver", interfaces=[{"header": "data_link.h"}]),
        part("operation", "modem_driver", interfaces=[{"header": "operation.h"}]),
        part("led_driver", "led", interfaces=[{"header": "led_driver.h"}]),
    ],
}
NESTED_DRAFT = """flowchart TD
  m[main]
  subgraph c[controller]
    subgraph b[modem bridge]
      t1[to modem buffer]
      t2[to autopilot buffer]
    end
    mc[modem controller]
  end
  subgraph d[modem driver]
    dl[data link]
    op[operation]
  end
  l[led driver]
  m --> mc
  t1 --> dl
  mc --> dl & op & l
  class m main
  class l driver
  class dl shared
  class c,b owner
  class d owner_driver
"""


def mermaid(text):
    return text.split("```mermaid\n")[1].split("```")[0]


class Render(unittest.TestCase):
    def setUp(self):
        self.files = gd.render(WORLD, FULL, "brief/world.yaml and manifest")

    def test_one_file_per_diagram_skill(self):
        self.assertEqual(tuple(self.files), gd.DIAGRAMS)
        for d in gd.DIAGRAMS:  # the interface diagram has no skill yet: its classes are in the generator
            self.assertTrue((ROOT / "plugin" / "skills" / "arch-diagrams" / "classes" / f"{d}.yaml").is_file() or d == "interface-diagram", d)

    def test_styles_only_from_classes(self):
        for d, text in self.files.items():
            defs = gd.classes(d)
            for line in mermaid(text).splitlines():
                self.assertNotRegex(line.strip(), r"^(style|linkStyle)\b", d)
                if line.strip().startswith("classDef "):
                    _, name, style = line.split(maxsplit=2)
                    self.assertEqual(style, defs[name]["style"])

    def test_context_merges_both_ways_and_escapes_quotes(self):
        text = mermaid(self.files["context-diagram"])
        self.assertIn('n_user <-- "↓ says #quot;hi#quot;<hr/>↑ beeps" --> n_system', text)
        self.assertIn('n_cloud["Cloud"]', text)
        self.assertIn("class n_system subject", text)
        self.assertIn("class n_cloud system", text)

    def test_context_two_way_label_wraps_each_part(self):
        w = {"system": {"name": "gw"}, "context": {"actors": [{"id": "ap", "name": "autopilot", "kind": "device"}],
             "flows": [{"from": "ap", "to": "system", "data": "modem bytes, pin commands, flow control, link version"},
                       {"from": "system", "to": "ap", "data": "modem bytes, modem status"},
                       {"from": "system", "to": "ap", "data": "flow control, link version, counters, logs"}]}}
        self.assertIn('n_ap <-- "↓ modem bytes, pin commands,<br/>flow control, link version<hr/>'
                      '↑ modem bytes, modem status,<br/>flow control, link version,<br/>counters, logs" --> n_system',
                      gd.context(w))

    def test_hardware_devices_and_shared(self):
        text = mermaid(self.files["hardware-block-diagram"])
        self.assertIn('cpu_box ---|"SPI2"| n_nor', text)
        self.assertIn('cpu_box ---|"Wi-Fi"| n_phone', text)  # the processor's own radio
        self.assertIn("class n_nor,n_lcd shared", text)
        self.assertIn("class cpu_box processor", text)

    def test_software_block(self):
        boxes, edges = cd.parse(mermaid(self.files["software-block-diagram"]))
        cpu = ("ESP32", ())
        storage = (("NOR flash", ()), ("storage", ("images", "fonts")))
        driver = (cpu, ("flash driver", ("read", "write")))
        self.assertEqual(boxes[storage], {"device"})
        self.assertEqual(boxes[driver], {"driver"})  # one component: one box
        self.assertEqual(boxes[(cpu, ("core", ()))], {"owner"})
        self.assertIn((cpu, ("core", ()), ("ui", ())), boxes)  # several components: a container
        self.assertIn(("---", (cpu, ("SPI2", ())), storage, ""), edges)  # undirected: ends in sorted order
        self.assertIn(("---", (cpu, ("SPI2", ())), driver, ""), edges)
        self.assertIn(("---", (cpu, ("core", ())), driver, ""), edges)
        self.assertIn(("---", (cpu, ("SPI2", ())), (("lcd", ()),), ""), edges)  # no aspects: the device box

    def test_organigram_main_driver_shared(self):
        text = mermaid(self.files["organigram"])
        self.assertIn("n_main --> n_ui", text)
        self.assertIn("class n_main main", text)
        self.assertIn("class n_flash driver", text)
        self.assertIn("class n_flash shared", text)
        self.assertIn("| `ui_task` | ui | 3 | 4096 |", self.files["organigram"])

    def test_organigram_owner_classes_match_software_blocks(self):
        org, swb = gd.classes("organigram"), gd.classes("software-block-diagram")
        for c in ("owner", "owner_driver"):
            self.assertEqual(org[c]["style"], swb[c]["style"], c)
        out = gd.styled("organigram", {"owner": ["n_ctr"], "owner_driver": ["n_mdrv"]})
        self.assertIn(f"  classDef owner {org['owner']['style']}", out)
        self.assertIn("  class n_mdrv owner_driver", out)

    def test_nested_owners(self):
        self.assertEqual(gd.validate(NESTED, WORLD), [])
        org = mermaid(gd.render(WORLD, NESTED, "x")["organigram"])
        self.assertEqual(cd.compare(cd.parse(NESTED_DRAFT), cd.parse(org)), [])

    def test_nested_software_blocks_join_outer_blocks(self):
        boxes, edges = cd.parse(mermaid(gd.render(WORLD, NESTED, "x")["software-block-diagram"]))
        cpu = ("ESP32", ())
        self.assertEqual(boxes[(cpu, ("controller", ()), ("modem bridge", ()), ("to modem buffer", ()))], frozenset())
        self.assertEqual(boxes[(cpu, ("controller", ()), ("modem bridge", ()))], {"owner"})
        inner = [e for e in edges if any(("modem bridge", ()) in p for p in e[1:3])]
        self.assertEqual(inner, [])  # SWB-11: lines go to the outer block
        self.assertIn(("---", (cpu, ("controller", ())), (cpu, ("modem driver", ())), ""), edges)
        self.assertFalse(any(("main", ()) in b for b in boxes))  # SWB: no main, nor its block left empty

    def test_interface_diagram_boxes_headers_and_arrows(self):
        m = copy.deepcopy(FULL)
        m["components"][1]["interfaces"] = [{"header": "flash.h", "includes": ["flash_info.h"]}, {"header": "flash_info.h"}]
        m["components"][3]["uses"] = ["flash.h"]
        text = mermaid(gd.render(WORLD, m, "x")["interface-diagram"])
        self.assertTrue(text.startswith("flowchart LR"))
        self.assertIn('subgraph e_display["display (feature)"]', text)
        self.assertIn('subgraph e_storage["storage (core)"]', text)
        self.assertIn('    h_storage["storage.h"]', text)  # the api header sits in its group, beside the components
        self.assertIn('    subgraph n_flash["flash"]\n      h_flash["flash.h"]\n      h_flash_info["flash_info.h"]\n    end', text)
        self.assertIn('    n_menu["menu"]', text)  # a component without interface headers is a plain box
        self.assertIn('  n_main["main"]', text)  # main is outside every group
        self.assertIn("n_ui --> h_storage", text)
        self.assertIn("n_main --> h_display", text)
        self.assertIn("n_menu --> h_flash", text)
        self.assertIn("h_flash -.-> h_flash_info", text)
        self.assertIn("n_ui ==>|implements| h_display", text)  # one thick arrow per api header, from its implementer
        self.assertIn("n_flash ==>|implements| h_storage", text)
        self.assertIn("class h_display,h_storage api", text)

    def test_interface_diagram_is_compared_like_the_others(self):
        made = mermaid(self.files["interface-diagram"])
        boxes, edges = cd.parse(made)
        self.assertIn((("display (feature)", ()), ("display.h", ())), boxes)
        self.assertIn(("-->", (("main", ()),), (("storage (core)", ()), ("storage.h", ())), ""), edges)
        self.assertIn(("==>", (("display (feature)", ()), ("ui", ())), (("display (feature)", ()), ("display.h", ())), "implements"), edges)
        self.assertEqual(cd.compare(cd.parse(made), cd.parse(made)), [])

    def test_layering_is_a_flowchart(self):
        text = mermaid(self.files["layering-diagram"])
        self.assertTrue(text.startswith("flowchart TD"))
        self.assertIn('subgraph n_drivers["drivers"]', text)
        self.assertIn('    n_spi2["SPI2"]', text)  # communication boxes in the bottom layer
        self.assertIn("n_flash --- n_spi2", text)
        self.assertNotIn("n_main", text)  # no main, so flash has one user and is not large
        self.assertNotIn("large", text)

    def test_layering_draws_a_subsystem_with_a_layer_as_one_box(self):
        m = copy.deepcopy(NESTED)
        m["subsystems"][2]["layer"] = "app"  # modem bridge
        m["subsystems"][3]["layer"] = "drivers"  # modem driver
        m["components"][3]["interfaces"] = [{"header": "to_autopilot_buffer.h"}]
        m["components"][2]["uses"] = ["data_link.h", "to_autopilot_buffer.h"]  # a line inside the bridge: dropped
        text = gd.layering({}, m)
        self.assertIn('subgraph n_app["app"]', text)
        self.assertIn('n_modem_bridge["modem bridge"]', text)
        self.assertIn('n_modem_driver["modem driver"]', text)
        for gone in ("n_main", "n_to_modem_buffer", "n_to_autopilot_buffer", "n_data_link", "n_operation", "n_modem_bridge --- n_modem_bridge"):
            self.assertNotIn(gone, text)
        self.assertEqual(text.count("n_modem_controller --- n_modem_driver"), 1)  # data link and operation lifted to one line
        self.assertIn("n_modem_bridge --- n_modem_driver", text)
        self.assertIn("class n_modem_driver large", text)  # two users after lifting

    def test_unknown_class_refused(self):
        m = copy.deepcopy(FULL)
        m["subsystems"][1]["class"] = "fancy"
        with self.assertRaises(ValueError):
            gd.render(WORLD, m, "x")


    def test_shared_block_badges_no_lines(self):
        m = copy.deepcopy(FULL)
        m["subsystems"].append({"id": "counts", "class": "shared_1", "badge": "C", "description": "counts"})
        m["core"].append({"id": "counting", "description": "c", "requirements": ["NF-REQ-003"],
                          "api": [{"header": "counting.h", "implemented_by": "counters"}]})
        m["components"].append({"id": "counters", "subsystem": "counts", "feature": "counting", "layer": "app", "description": "counts"})
        for c in m["components"]:
            if c["id"] in ("flash", "menu"):
                c.setdefault("uses", []).append("counting.h")
        text = mermaid(gd.render(WORLD, m, "x")["software-block-diagram"])
        c = "<span style='color:#d29922'>Ⓒ</span>"
        self.assertIn(f'n_counts["{c} counts"]', text)
        self.assertIn(f'n_flash_driver["flash driver<br/>{c}<hr/>read<br/>write"]', text)  # a box: badge line after <br/>
        self.assertIn(f'subgraph n_core["<div style=\'text-align:center\'>core<br/>{c}</div>"]', text)  # a container: centered
        self.assertNotRegex(text, r"n_counts\s*---|---\s*n_counts")
        self.assertIn("class n_counts shared_1", text)
        boxes, _ = cd.parse(text)
        self.assertEqual(boxes[(("ESP32", ()), ("Ⓒ counts", ()))], {"shared_1"})
        self.assertIn((("ESP32", ()), ("core Ⓒ", ())), boxes)  # compare_diagrams drops the span and div tags


class Compare(unittest.TestCase):
    def test_same_graph_matches_whatever_the_ids_layout_and_breaks(self):
        drawn = ('flowchart TD\n  subgraph x["A"]\n    a["one<br/>two"]\n    p[" "]\n    a ~~~ p\n  end\n'
                 '  b["B<hr/>c<br/>d"] --- a\n  class b drv\n')
        made = ('flowchart TD\n  n_b["B<hr/>c<br/>d"]\n  subgraph n_x["A"]\n    n_a["one two"]\n  end\n'
                '  n_a --- n_b\n  classDef drv stroke:red\n  class n_b drv\n')
        self.assertEqual(cd.compare(cd.parse(drawn), cd.parse(made)), [])

    def test_two_way_label_drawn_by_hand_matches_generated(self):
        drawn = 'flowchart TD\n  a["A"] <-- "↓ x, y,<br>z<hr>↑ w" --> b["B"]\n'
        made = 'flowchart TD\n  n_a["A"]\n  n_b["B"]\n  n_a <-- "↓ x, y, z<hr/>↑ w" --> n_b\n'
        self.assertEqual(cd.parse(drawn)[1], {("<-->", (("A", ()),), (("B", ()),), "↓ x, y, z / ↑ w")})
        self.assertEqual(cd.compare(cd.parse(drawn), cd.parse(made)), [])
        self.assertNotEqual(cd.compare(cd.parse(drawn), cd.parse(made.replace("↑ w", "↑ v"))), [])

    def test_differences_are_listed(self):
        drawn = 'flowchart TD\n  a["A"] --- b["B"]\n  class a x\n'
        made = 'flowchart TD\n  a["A"] --> b["B"]\n  c["C"]\n'
        out = cd.compare(cd.parse(drawn), cd.parse(made))
        self.assertIn("box only generated: C", out)
        self.assertIn("classes differ: A: draft ['x'], generated -", out)
        self.assertIn("line only in the draft: A --- B", out)
        self.assertIn("line only generated: A --> B", out)

    def test_ampersand_links_each_pair(self):
        _, edges = cd.parse("flowchart TD\n  a[A] & b[B] --> c[C] & d[D]\n")
        self.assertEqual({(e[1][0][0], e[2][0][0]) for e in edges}, {("A", "C"), ("A", "D"), ("B", "C"), ("B", "D")})

    def test_frontmatter_and_chains(self):
        src = '---\nconfig:\n  flowchart: {}\n---\nflowchart TD\n  a["A"] --- b["B"] --- c["C"]\n  a -->|"go"| c\n'
        boxes, edges = cd.parse(src)
        self.assertEqual(set(boxes), {(("A", ()),), (("B", ()),), (("C", ()),)})
        self.assertEqual(len(edges), 3)
        self.assertIn(("-->", (("A", ()),), (("C", ()),), "go"), edges)


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = gd.main(["generate_diagrams.py", *args])
    return code, out.getvalue(), err.getvalue()


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        write_manifest(self.root / ".espstack/architecture" / "manifest", FULL)
        self.write("brief/world.yaml", WORLD)

    def write(self, path, data):
        p = self.root / ".espstack/architecture" / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data if isinstance(data, str) else yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_write_then_check_passes(self):
        self.assertEqual(run("--project", str(self.root))[0], 0)
        written = sorted(p.stem for p in (self.root / ".espstack/architecture/diagrams").glob("*.md"))
        self.assertEqual(written, sorted(gd.DIAGRAMS))
        self.assertEqual(run("--project", str(self.root), "--check")[0], 0)

    def test_check_fails_when_missing(self):
        code, out, _ = run("--project", str(self.root), "--check")
        self.assertEqual(code, 1)
        self.assertIn("stale or missing", out)

    def test_check_fails_after_edit(self):
        run("--project", str(self.root))
        m = copy.deepcopy(FULL)
        m["layers"][0]["description"] = "changed"
        write_manifest(self.root / ".espstack/architecture" / "manifest", m)
        self.assertEqual(run("--project", str(self.root), "--check")[0], 1)

    def test_schema_error_refused(self):
        self.write("manifest/layers.yaml", "version: 1\n")
        code, out, _ = run("--project", str(self.root))
        self.assertEqual(code, 1)
        self.assertIn("Fix the manifest first", out)

    def test_rule_error_drawn_with_warning(self):
        m = copy.deepcopy(FULL)
        m["components"][1]["uses"] = ["ui.h"]
        write_manifest(self.root / ".espstack/architecture" / "manifest", m)
        code, _, err = run("--project", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("warning:", err)

    def test_generated_matches_itself_as_a_draft(self):
        run("--project", str(self.root))
        arch = self.root / ".espstack/architecture"
        (arch / "draft").mkdir()
        text = (arch / "diagrams" / "organigram.md").read_text(encoding="utf-8")
        (arch / "draft" / "organigram.md").write_text(text, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cd.main(["compare_diagrams.py", "--project", str(self.root)]), 0)
        self.assertIn("organigram: matches", out.getvalue())


if __name__ == "__main__":
    unittest.main()
