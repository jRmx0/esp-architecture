"""Generate an ESP-IDF project's Mermaid diagrams from its brief and manifest, one file per diagram.

usage: python generate_diagrams.py [--project DIR] [--world FILE] [--manifest DIR] [--out DIR] [--check]

Reads <project>/.espstack/architecture/brief/world.yaml and the manifest folder .espstack/architecture/manifest/ and writes
<out>/<diagram>.md (default <project>/.espstack/architecture/diagrams/), one file per diagram: context-diagram,
hardware-block-diagram, software-block-diagram, organigram, layering-diagram, interface-diagram. Each is compared with the
hand-drawn draft of the same name by compare_diagrams.py. Styles come only from plugin/skills/arch-diagrams/classes/.
--check   exit 1 when a file is missing or differs from what the inputs generate (stale diagrams)
"""
import argparse
import math
import pathlib
import re
import sys

import yaml

TOOLS = pathlib.Path(__file__).resolve().parent
CLASSES = TOOLS.parent / "skills" / "arch-diagrams" / "classes"
sys.path.insert(0, str(TOOLS))
from validate_manifest import (chain, direct_deps, effective_deps, entries, header_table, layer_box,  # noqa: E402
                               layer_lines, load, load_world, shown, validate)

DIAGRAMS = ("context-diagram", "hardware-block-diagram", "software-block-diagram", "organigram", "layering-diagram",
            "interface-diagram")
# The interface diagram has no hand-drawing skill yet, so its classes live here (name -> classDef style).
INTERFACE_CLASSES = {
    "entry": {"style": "fill:none,stroke:#888,stroke-dasharray:3 3", "use": "A feature's or core group's subgraph."},
    "api": {"style": "stroke:#58a6ff,stroke-width:2px", "use": "An api header, on the edge of its feature or core group."},
    "main": {"style": "stroke-width:3px", "use": "The component main."},
}
SEPARATE_PINS = {"gpio", "adc", "pwm"}  # each device uses its own pins or channels: no contention


def node(i):
    return f"n_{i}"  # prefix: Mermaid reserves words like end, graph, style


def label(*lines):
    text = "<br/>".join(l for l in lines if l)
    return '"' + text.replace('"', "#quot;") + '"'


def box(title, lines=()):
    """A box's label: its title, then its lines under a separator."""
    return label(title + ("<hr/>" + "<br/>".join(lines) if lines else ""))


def classes(diagram):
    if diagram == "interface-diagram":
        return INTERFACE_CLASSES
    return yaml.safe_load((CLASSES / f"{diagram}.yaml").read_text(encoding="utf-8"))


def styled(diagram, assigned):
    """classDef and class lines for the classes used, in the order of the diagram's classes file."""
    defs, out = classes(diagram), []
    unknown = sorted(c for c, ids in assigned.items() if ids and c not in defs)
    if unknown:
        raise ValueError(f"{diagram}: no class {', '.join(unknown)} in plugin/skills/arch-diagrams/classes/{diagram}.yaml")
    for c, d in defs.items():
        if assigned.get(c):
            out += [f"  classDef {c} {d['style']}", f"  class {','.join(dict.fromkeys(assigned[c]))} {c}"]
    return out


def badges(m):
    """SWB-15: shared subsystem id -> its badge, a circled letter in its shared class's color, in class order."""
    defs = classes("software-block-diagram")
    shared = sorted((s for s in m["subsystems"] if s.get("class", "").startswith("shared_")),
                    key=lambda s: list(defs).index(s["class"]))
    color = lambda s: re.search(r"stroke:(#\w+)", defs[s["class"]]["style"]).group(1)
    return {s["id"]: f"<span style='color:{color(s)}'>{chr(0x24B6 + ord(s['badge']) - ord('A'))}</span>" for s in shared}


def tree(m):
    """{subsystem: (its components, its inner subsystems)}, None holding the outermost subsystems."""
    out = {None: ([], [])}
    for s in m["subsystems"]:
        out[s["id"]] = ([c for c in m["components"] if c["subsystem"] == s["id"]], [])
    ids = set(out)
    for s in m["subsystems"]:
        p = s.get("parent")
        out[p if p in ids and s["id"] not in chain(m, p) else None][1].append(s)  # a parent cycle: drawn outermost
    return out


def container(t, sid):
    comps, inner = t[sid]
    return len(comps) > 1 or bool(inner)


def fence(lines):
    return "```mermaid\n" + "\n".join(lines) + "\n```"


def bus_ids(device):
    """A device's `bus` is one bus id or a list of them."""
    return [device["bus"]] if isinstance(device["bus"], str) else device["bus"]


def shared_buses(buses, devices):
    return [b["id"] for b in buses
            if sum(b["id"] in bus_ids(d) for d in devices) > 1 and b["kind"] not in SEPARATE_PINS]


def tag(bus):
    return bus.get("peripheral", bus["kind"].upper())


def wrap(text, width=30):
    """A comma-separated list as lines of about `width` characters, broken only after a comma."""
    out = []
    for item in text.split(", "):
        if out and len(out[-1]) + 2 + len(item) <= width:
            out[-1] += ", " + item
        else:
            if out:
                out[-1] += ","
            out.append(item)
    return "<br/>".join(out)


def context(w):
    """The device as one box and the parties around it, top down in the order the flows first name them;
    flows both ways between two parties share one double arrow, its label the ↓ part, <hr/>, the ↑ part."""
    ctx = w.get("context", {})
    out = ["flowchart TD", f"  {node('system')}[{label(w['system']['name'])}]"]
    cls = {"subject": [node("system")]}
    for a in ctx.get("actors", []):
        out.append(f"  {node(a['id'])}[{label(a.get('name', a['id']))}]")
        cls.setdefault(a["kind"], []).append(node(a["id"]))
    flows = ctx.get("flows", [])
    order = list(dict.fromkeys(end for f in flows for end in (f["from"], f["to"])))
    pairs = {}  # (upper, lower) -> [flows down, flows up]; the party named first is drawn above
    for f in flows:
        down = order.index(f["from"]) <= order.index(f["to"])
        pair = (f["from"], f["to"]) if down else (f["to"], f["from"])
        pairs.setdefault(pair, ([], []))[0 if down else 1].append(f.get("data"))
    for (upper, lower), (down, up) in pairs.items():
        dn, un = ", ".join(d for d in down if d), ", ".join(d for d in up if d)
        if down and up:
            text = "<hr/>".join(wrap(f"{mark} {d}") for mark, d in (("↓", dn), ("↑", un)) if d)
            a, start, b = upper, "<--", lower
        else:
            text = wrap(dn or un)
            a, start, b = (upper, "--", lower) if down else (lower, "--", upper)
        link = f"{start} {label(text)} -->" if text else start + ">"
        out.append(f"  {node(a)} {link} {node(b)}")
    return fence(out + styled("context-diagram", cls))


def hardware(w):
    """The processor as one box and each device it talks to outside it, one labelled line per bus or radio."""
    hw = w.get("hardware", {})
    buses = {b["id"]: b for b in hw.get("buses", [])}
    links = [(d, b) for d in hw.get("devices", []) for b in bus_ids(d)]
    devices = list({d["id"]: d for d, _ in links}.values())
    shared = set(shared_buses(list(buses.values()), devices))
    out = ["flowchart LR", f"  cpu_box[{label(hw.get('processor', w['system']['name']))}]"]
    out += [f"  {node(d['id'])}[{label(d.get('name', d['id']))}]" for d in devices]
    out += [f"  cpu_box ---|{label(tag(buses[b]))}| {node(d['id'])}" for d, b in links]
    cls = {"processor": ["cpu_box"]}
    for d in devices:
        cls.setdefault("shared" if shared & set(bus_ids(d)) else "device", []).append(node(d["id"]))
    return fence(out + styled("hardware-block-diagram", cls))


def grid(ids, indent):
    """Two rows: column i holds ids[i] over ids[i + half]; an odd count gets one empty pad cell."""
    half = math.ceil(len(ids) / 2)
    top, bottom = ids[:half], ids[half:]
    pads = [f"p_{top[0]}"] if len(bottom) < len(top) and len(ids) > 1 else []
    out = [f'{indent}{p}[" "]' for p in pads]
    out += [f"{indent}{a} ~~~ {b}" for a, b in zip(top, bottom + pads)]
    return out, pads


def software(w, m):
    """Devices with their aspects outside the processor; inside it, the communication boxes and one box per
    subsystem: a container of its components when it has several, else one box. Lines: aspect to bus, bus to
    the subsystem whose components drive it, and between subsystems whose components depend on each other. The component `main` is left out."""
    comps = [c for c in m["components"] if c["id"] != "main"]  # the diagram has no main; nor a block left empty
    m = dict(m, components=comps, subsystems=[s for s in m["subsystems"]
                                              if any(s["id"] in chain(m, c["subsystem"]) for c in comps)])
    hw = w.get("hardware", {})
    buses, devices = hw.get("buses", []), hw.get("devices", [])
    dev_buses = {d["id"]: bus_ids(d) for d in devices}
    aspects = m.get("aspects", [])
    out, cls, edges = ["flowchart TD"], {"device": []}, []
    for d in devices:
        groups = [a for a in aspects if a["device"] == d["id"]]
        cls["device"].append(node(d["id"]))
        if not groups:
            out.append(f"  {node(d['id'])}[{label(d.get('name', d['id']))}]")
            edges += [(node(b), node(d["id"])) for b in dev_buses[d["id"]]]
            continue
        out.append(f"  subgraph {node(d['id'])}[{label(d.get('name', d['id']))}]")
        for g in groups:
            gid = f"a_{d['id']}_{g['bus']}"
            out.append(f"    {gid}[{box(g['title'], g['names']) if g.get('title') else label(g['names'][0])}]")
            cls["device"].append(gid)
            edges.append((gid, node(g["bus"])))
        out.append("  end")
    sub = {c["id"]: c["subsystem"] for c in m["components"]}
    marks = badges(m)
    eff = effective_deps(m)
    uses = {s["id"]: [b for b in marks if b != s["id"] and any(sub.get(d) == b for c in m["components"]
                                                                if c["subsystem"] == s["id"] for d in eff[c["id"]])]
            for s in m["subsystems"]}

    def title(s, container):
        """The block's name, its own badge before it, the badges of the shared blocks it uses on a line under it."""
        name = shown(s["id"])
        name = f"{marks[s['id']]} {name}" if s["id"] in marks else name
        if not uses[s["id"]]:
            return name
        name += "<br/>" + " ".join(marks[b] for b in uses[s["id"]])
        return f"<div style='text-align:center'>{name}</div>" if container else name

    out.append(f"  subgraph cpu_box[{label(hw.get('processor', w['system']['name']))}]")
    out += [f"    {node(b['id'])}[{label(tag(b))}]" for b in buses]
    cls["bus"] = [node(b["id"]) for b in buses]
    t = tree(m)

    def block(s, indent):
        comps, inner = t[s["id"]]
        if s.get("class"):
            cls.setdefault(s["class"], []).append(node(s["id"]))
        if not container(t, s["id"]):
            return [f"{indent}{node(s['id'])}[{box(title(s, False), comps[0].get('lines', ()) if comps else ())}]"]
        lines = [f"{indent}subgraph {node(s['id'])}[{label(title(s, True))}]"]
        for i in inner:
            lines += block(i, indent + "  ")
        lines += [f"{indent}  {node(c['id'])}[{box(shown(c['id']), c.get('lines', ()))}]" for c in comps]
        cells, pads = grid([node(i["id"]) for i in inner] + [node(c["id"]) for c in comps], indent + "  ")
        cls.setdefault("pad", []).extend(pads)
        return lines + cells + [f"{indent}end"]

    for s in t[None][1]:
        out += block(s, "    ")
    out.append("  end")
    top = {c["id"]: chain(m, c["subsystem"])[-1] for c in m["components"]}  # SWB-11: lines go to the outer block
    for c in m["components"]:
        for h in c.get("hardware", []):
            edges += [(node(b), node(top[c["id"]])) for b in dev_buses.get(h, [h])]
    edges += [tuple(sorted((node(top[c]), node(top[d]))))
              for c, ds in effective_deps(m).items() for d in ds
              if top[d] != top[c] and not {sub[d], sub[c]} & set(marks)]  # SWB-15: no lines
    out += [f"  {a} --- {b}" for a, b in dict.fromkeys(edges)]
    return fence(out + styled("software-block-diagram", cls))


def organigram(w, m):
    """Who directs whom: one arrow per used component, from the one that directs, and from each component to the
    communication boxes it drives, at the bottom (ORG-02). A block with several parts is a box that holds them
    (ORG-03); an arrow to or from it means the block as a whole (ORG-04). Shared: more than one boss, per box
    (ORG-05); pins each device uses on its own are not shared."""
    hw = w.get("hardware", {})
    buses = {b["id"]: b for b in hw.get("buses", [])}
    dev_buses = {d["id"]: bus_ids(d) for d in hw.get("devices", [])}
    t = tree(m)
    out, cls, users = ["flowchart TD"], {"main": [], "driver": [], "owner": [], "owner_driver": []}, {}
    box_of = {}  # manifest id -> the id of its box: a block of one component is that component's box

    def block(s, indent):
        comps, inner = t[s["id"]]
        kind = s.get("class", "")
        if not container(t, s["id"]):
            for c in comps:
                box_of[s["id"]] = c["id"]
                cls["driver"] += [node(c["id"])] if "driver" in kind else []
            return [f"{indent}{node(c['id'])}[{label(shown(c['id']))}]" for c in comps]
        box_of[s["id"]] = s["id"]
        cls["owner_driver" if "driver" in kind else "owner"].append(node(s["id"]))
        lines = [f"{indent}subgraph {node(s['id'])}[{label(shown(s['id']))}]"]
        for i in inner:
            lines += block(i, indent + "  ")
        lines += [f"{indent}  {node(c['id'])}[{label(shown(c['id']))}]" for c in comps]
        return lines + [f"{indent}end"]

    for s in t[None][1]:
        out += block(s, "  ")
    cls["main"] = [node(c["id"]) for c in m["components"] if c["id"] == "main"]
    drives = [(c["id"], b) for c in m["components"] for h in c.get("hardware", []) for b in dev_buses.get(h, [h])]
    bottom = list(dict.fromkeys(b for _, b in drives))
    out += [f"  {node(b)}[{label(tag(buses[b]))}]" for b in bottom]
    cls["bus"] = [node(b) for b in bottom]
    arrows = [(c, d) for c, ds in direct_deps(m).items() for d in ds] + drives
    for a, d in arrows:
        a, d = box_of.get(a, a), box_of.get(d, d)
        out.append(f"  {node(a)} --> {node(d)}")
        users.setdefault(d, []).append(a)
    shared = [d for d, u in users.items() if len(set(u)) > 1 and buses.get(d, {}).get("kind") not in SEPARATE_PINS]
    cls["shared"] = [node(d) for d in shared]
    return fence(out + styled("organigram", cls)), shared


def tasks(m):
    rows = [f"| `{t['id']}` | {t['component']} | {t.get('priority', '')} | {t.get('stack', '')} |" for t in m.get("tasks", [])]
    rows += [f"| ISR `{i['id']}` | {i['component']} | {i['source']} | |" for i in m.get("isrs", [])]
    if not rows:
        return ""
    return "\n\n| Task | Component | Priority | Stack |\n|---|---|---|---|\n" + "\n".join(rows)


def layering(w, m):
    """One subgraph per layer, from the top, under its name; the communication boxes the components use sit in
    the bottom layer. A subsystem with a `layer` is one box there, its members' lines lifted to it. A line joins
    a box to each one it uses; a box with more than one user is large. The component `main` is left out."""
    m = dict(m, components=[c for c in m["components"] if c["id"] != "main"])
    hw = w.get("hardware", {})
    buses = {b["id"]: b for b in hw.get("buses", [])}
    dev_buses = {d["id"]: bus_ids(d) for d in hw.get("devices", [])}
    box = layer_box(m)
    names = {i: shown(i) for i in [s["id"] for s in m["subsystems"]] + [c["id"] for c in m["components"]]}
    lines = layer_lines(m) + list(dict.fromkeys((box[c["id"]][0], b) for c in m["components"]
                                                for h in c.get("hardware", []) for b in dev_buses.get(h, [h])))
    bottom = list(dict.fromkeys(b for _, b in lines if b in buses))
    out, cls, users = ["flowchart TD"], {"layer": [], "bus": [node(b) for b in bottom]}, {}
    layers = m["layers"]
    for n, l in enumerate(layers):
        out.append(f"  subgraph {node(l['id'])}[{label(shown(l['id']))}]")
        out += [f"    {node(b)}[{label(names[b])}]" for b in dict.fromkeys(b for b, bl in box.values() if bl == l["id"])]
        if n == len(layers) - 1:
            out += [f"    {node(b)}[{label(tag(buses[b]))}]" for b in bottom]
        out.append("  end")
        cls["layer"].append(node(l["id"]))
    out += [f"  {node(a['id'])} ~~~ {node(b['id'])}" for a, b in zip(layers, layers[1:])]
    for a, d in lines:
        out.append(f"  {node(a)} --- {node(d)}")
        users.setdefault(d, []).append(a)
    cls["large"] = [node(d) for d, u in users.items() if len(u) > 1 and d not in buses]
    table = "\n".join(f"| `{l['id']}` | {l['description']} |" for l in layers)
    return fence(out + styled("layering-diagram", cls)) + "\n\n| Layer | Holds |\n|---|---|\n" + table


def interfaces(m):
    """One box per feature and core group (a subgraph) holding its api headers and, as boxes, its components; a
    component with interface headers is a box that holds them. A solid arrow goes from each component (and main,
    outside every group) to each header it uses, a dashed arrow from a header to each header it includes, and a thick
    arrow `implements` from the component that implements an api header to it. Across
    groups the arrows reach only api headers: the checker fails any other. Headers with no declaration are not drawn."""
    table = header_table(m)
    hid = lambda h: "h_" + h[:-2]
    out, cls = ["flowchart LR"], {"entry": [], "api": [], "main": []}
    comps = [c for c in m["components"] if c.get("feature") is not None or c["id"] == "main"]

    def component(c, indent):
        heads = c.get("interfaces", [])
        if not heads:
            return [f"{indent}{node(c['id'])}[{label(shown(c['id']))}]"]
        return ([f"{indent}subgraph {node(c['id'])}[{label(shown(c['id']))}]"]
                + [f"{indent}  {hid(i['header'])}[{label(i['header'])}]" for i in heads] + [f"{indent}end"])

    for kind, e in entries(m):
        sid = f"e_{e['id']}"
        out.append(f"  subgraph {sid}[{label(shown(e['id']) + f' ({kind})')}]")
        cls["entry"].append(sid)
        for a in e.get("api", []):
            out.append(f"    {hid(a['header'])}[{label(a['header'])}]")
            cls["api"].append(hid(a["header"]))
        for c in comps:
            if c.get("feature") == e["id"]:
                out += component(c, "    ")
        out.append("  end")
    for c in comps:
        if c["id"] == "main":
            out += component(c, "  ")
            cls["main"].append(node("main"))
    arrows, includes = [], []
    for c in comps:
        arrows += [f"  {node(c['id'])} --> {hid(h)}" for h in c.get("uses", []) if h in table]
        includes += [(i["header"], inc) for i in c.get("interfaces", []) for inc in i.get("includes", [])]
    for _, e in entries(m):
        includes += [(a["header"], inc) for a in e.get("api", []) for inc in a.get("includes", [])]
    arrows += [f"  {node(a['implemented_by'])} ==>|implements| {hid(a['header'])}"
               for _, e in entries(m) for a in e.get("api", []) if a["implemented_by"] in {c["id"] for c in comps}]
    arrows += [f"  {hid(a)} -.-> {hid(b)}" for a, b in dict.fromkeys(includes) if a in table and b in table]
    return fence(out + arrows + styled("interface-diagram", cls))


TITLES = {"context-diagram": "Context diagram", "hardware-block-diagram": "Hardware block diagram",
          "software-block-diagram": "Software block diagram", "organigram": "Organigram",
          "layering-diagram": "Layering diagram", "interface-diagram": "Interface diagram"}


def render(w, m, src):
    """{diagram: file text}."""
    org, shared = organigram(w, m)
    bodies = {
        "context-diagram": ("The device and the world around it.", context(w)),
        "hardware-block-diagram": ("The processor and the devices it talks to directly, one line per bus or radio.",
                                   hardware(w)),
        "software-block-diagram": ("From the hardware to the product function.", software(w, m)),
        "organigram": ("Who directs whom, from the top down (the headers each component uses)."
                       + (f" Shared, more than one boss: {', '.join(shared)}." if shared else ""), org + tasks(m)),
        "layering-diagram": ("Layers from the top; each box joined to what it uses below.", layering(w, m)),
        "interface-diagram": ("Each feature and core group with its api headers and its components; an arrow from a user "
                              "to the header it uses, a dashed arrow from a header to the headers it includes, a thick arrow from the component that implements an api header to it.",
                              interfaces(m)),
    }
    head = f"Generated from {src} by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py."
    return {d: f"# {TITLES[d]}\n\n{head}\n\n{text}\n\n{body}\n" for d, (text, body) in bodies.items()}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=".")
    ap.add_argument("--world")
    ap.add_argument("--manifest")
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv[1:])
    root = pathlib.Path(args.project).resolve()
    arch = root / ".espstack/architecture"
    manifest_path = pathlib.Path(args.manifest).resolve() if args.manifest else arch / "manifest"
    world_path = pathlib.Path(args.world).resolve() if args.world else arch / "brief" / "world.yaml"
    out_dir = pathlib.Path(args.out).resolve() if args.out else arch / "diagrams"

    try:
        w = load_world(world_path)
    except (OSError, yaml.YAMLError) as e:
        print(e)
        return 1
    m, errors = load(manifest_path)
    if errors:
        for e in errors:
            print(f"{manifest_path}: {e}")
        print("Fix the manifest first.")
        return 1
    for e in validate(m, w):  # still drawable
        print(f"warning: {manifest_path}: {e}", file=sys.stderr)

    def rel(p):
        try:
            return p.relative_to(root).as_posix()
        except ValueError:
            return p.name

    try:
        files = render(w, m, f"{rel(world_path)} and {rel(manifest_path)}")
    except (KeyError, ValueError) as e:
        print(f"cannot draw: {e}")
        return 1
    stale = [d for d, text in files.items()
             if not (out_dir / f"{d}.md").is_file() or (out_dir / f"{d}.md").read_text(encoding="utf-8") != text]
    if args.check:
        for d in stale:
            print(f"{out_dir / (d + '.md')}: stale or missing; run generate_diagrams.py")
        return 1 if stale else 0
    out_dir.mkdir(parents=True, exist_ok=True)
    for d, text in files.items():
        (out_dir / f"{d}.md").write_text(text, encoding="utf-8", newline="\n")
    print(f"{out_dir}: {len(files)} diagrams written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
