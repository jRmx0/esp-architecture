"""Generate an ESP-IDF project's Mermaid diagrams from its brief and manifest, one file per diagram.

usage: python generate_diagrams.py [--project DIR] [--world FILE] [--manifest FILE] [--out DIR] [--check | --as-is]

Reads <project>/.esp-architecture/brief/world.yaml and .esp-architecture/manifest/architecture.yaml and writes
<out>/<diagram>.md (default <project>/.esp-architecture/diagrams/), one file per diagram skill: context-diagram,
hardware-block-diagram, software-block-diagram, organigram, layering-diagram. Each is compared with the
hand-drawn draft of the same name by compare_diagrams.py. Styles come only from each skill's classes.yaml.
--check   exit 1 when a file is missing or differs from what the inputs generate (stale diagrams)
--as-is   print the include graph the code has now (from check_architecture), for discovery
"""
import argparse
import math
import pathlib
import re
import sys

import yaml

TOOLS = pathlib.Path(__file__).resolve().parent
SKILLS = TOOLS.parent / "skills"
sys.path.insert(0, str(TOOLS))
from check_architecture import include_edges, owned_files  # noqa: E402
from validate_manifest import load_world, schema_errors, validate  # noqa: E402

DIAGRAMS = ("context-diagram", "hardware-block-diagram", "software-block-diagram", "organigram", "layering-diagram")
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
    return yaml.safe_load((SKILLS / diagram / "classes.yaml").read_text(encoding="utf-8"))


def styled(diagram, assigned):
    """classDef and class lines for the classes used, in the order of the skill's classes.yaml."""
    defs, out = classes(diagram), []
    unknown = sorted(c for c, ids in assigned.items() if ids and c not in defs)
    if unknown:
        raise ValueError(f"{diagram}: no class {', '.join(unknown)} in plugin/skills/{diagram}/classes.yaml")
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
    the subsystem whose components drive it, and between subsystems whose components depend on each other."""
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
    uses = {s["id"]: [b for b in marks if b != s["id"] and any(sub.get(d) == b for c in m["components"]
                                                                if c["subsystem"] == s["id"] for d in c.get("depends_on", []))]
            for s in m["subsystems"]}

    def title(s, container):
        """The block's name, its own badge before it, the badges of the shared blocks it uses on a line under it."""
        name = s.get("name", s["id"])
        name = f"{marks[s['id']]} {name}" if s["id"] in marks else name
        if not uses[s["id"]]:
            return name
        name += "<br/>" + " ".join(marks[b] for b in uses[s["id"]])
        return f"<div style='text-align:center'>{name}</div>" if container else name

    out.append(f"  subgraph cpu_box[{label(hw.get('processor', w['system']['name']))}]")
    out += [f"    {node(b['id'])}[{label(tag(b))}]" for b in buses]
    cls["bus"] = [node(b["id"]) for b in buses]
    for s in m["subsystems"]:
        comps = [c for c in m["components"] if c["subsystem"] == s["id"]]
        if s.get("class"):
            cls.setdefault(s["class"], []).append(node(s["id"]))
        if len(comps) == 1:
            out.append(f"    {node(s['id'])}[{box(title(s, False), comps[0].get('lines', ()))}]")
            continue
        out.append(f"    subgraph {node(s['id'])}[{label(title(s, True))}]")
        out += [f"      {node(c['id'])}[{box(c.get('name', c['id']), c.get('lines', ()))}]" for c in comps]
        cells, pads = grid([node(c["id"]) for c in comps], "      ")
        out += cells
        cls.setdefault("pad", []).extend(pads)
        out.append("    end")
    out.append("  end")
    for c in m["components"]:
        for h in c.get("hardware", []):
            edges += [(node(b), node(c["subsystem"])) for b in dev_buses.get(h, [h])]
    edges += [tuple(sorted((node(sub[c["id"]]), node(sub[d]))))
              for c in m["components"] for d in c.get("depends_on", [])
              if d in sub and sub[d] != sub[c["id"]] and not {sub[d], sub[c["id"]]} & set(marks)]  # SWB-15: no lines
    out += [f"  {a} --- {b}" for a, b in dict.fromkeys(edges)]
    return fence(out + styled("software-block-diagram", cls))


def organigram(m):
    """Who directs whom: one arrow per depends_on, from the one that directs. Shared: more than one boss."""
    sub_class = {s["id"]: s.get("class", "") for s in m["subsystems"]}
    out, cls, users = ["flowchart TD"], {"main": [], "driver": []}, {}
    for c in m["components"]:
        out.append(f"  {node(c['id'])}[{label(c.get('name', c['id']))}]")
        if c["id"] == "main":
            cls["main"].append(node(c["id"]))
        if "driver" in sub_class.get(c["subsystem"], ""):
            cls["driver"].append(node(c["id"]))
    for c in m["components"]:
        for d in c.get("depends_on", []):
            out.append(f"  {node(c['id'])} --> {node(d)}")
            users.setdefault(d, []).append(c["id"])
    shared = [d for d, u in users.items() if len(u) > 1]
    cls["shared"] = [node(d) for d in shared]
    return fence(out + styled("organigram", cls)), shared


def tasks(m):
    rows = [f"| `{t['id']}` | {t['component']} | {t.get('priority', '')} | {t.get('stack', '')} |" for t in m.get("tasks", [])]
    rows += [f"| ISR `{i['id']}` | {i['component']} | {i['source']} | |" for i in m.get("isrs", [])]
    if not rows:
        return ""
    return "\n\n| Task | Component | Priority | Stack |\n|---|---|---|---|\n" + "\n".join(rows)


def layering(w, m):
    """One subgraph per layer, from the top; the communication boxes the components use sit in the bottom
    layer. A line joins a component to each one it uses; a component with more than one user is large."""
    hw = w.get("hardware", {})
    buses = {b["id"]: b for b in hw.get("buses", [])}
    dev_buses = {d["id"]: bus_ids(d) for d in hw.get("devices", [])}
    used = {c["id"]: list(dict.fromkeys(b for h in c.get("hardware", []) for b in dev_buses.get(h, [h])))
            for c in m["components"]}
    bottom = list(dict.fromkeys(b for bs in used.values() for b in bs))
    out, cls, users = ["flowchart TD"], {"layer": [], "bus": [node(b) for b in bottom]}, {}
    layers = m["layers"]
    for n, l in enumerate(layers):
        out.append(f"  subgraph {node(l['id'])}[{label(l['id'])}]")
        out += [f"    {node(c['id'])}[{label(c.get('name', c['id']))}]" for c in m["components"] if c["layer"] == l["id"]]
        if n == len(layers) - 1:
            out += [f"    {node(b)}[{label(tag(buses[b]))}]" for b in bottom]
        out.append("  end")
        cls["layer"].append(node(l["id"]))
    out += [f"  {node(a['id'])} ~~~ {node(b['id'])}" for a, b in zip(layers, layers[1:])]
    for c in m["components"]:
        for d in c.get("depends_on", []) + used[c["id"]]:
            out.append(f"  {node(c['id'])} --- {node(d)}")
            users.setdefault(d, []).append(c["id"])
    cls["large"] = [node(d) for d, u in users.items() if len(u) > 1 and d not in buses]
    table = "\n".join(f"| `{l['id']}` | {l['description']} |" for l in layers)
    return fence(out + styled("layering-diagram", cls)) + "\n\n| Layer | Holds |\n|---|---|\n" + table


TITLES = {"context-diagram": "Context diagram", "hardware-block-diagram": "Hardware block diagram",
          "software-block-diagram": "Software block diagram", "organigram": "Organigram",
          "layering-diagram": "Layering diagram"}


def render(w, m, src):
    """{diagram: file text}."""
    org, shared = organigram(m)
    bodies = {
        "context-diagram": ("The device and the world around it.", context(w)),
        "hardware-block-diagram": ("The processor and the devices it talks to directly, one line per bus or radio.",
                                   hardware(w)),
        "software-block-diagram": ("From the hardware to the product function.", software(w, m)),
        "organigram": ("Who directs whom, from the top down (`depends_on`)."
                       + (f" Shared, more than one boss: {', '.join(shared)}." if shared else ""), org + tasks(m)),
        "layering-diagram": ("Layers from the top; each box joined to what it uses below.", layering(w, m)),
    }
    head = f"Generated from {src} by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py."
    return {d: f"# {TITLES[d]}\n\n{head}\n\n{text}\n\n{body}\n" for d, (text, body) in bodies.items()}


def as_is(root, m):
    comps = {c["id"]: c for c in m["components"]}
    rank = {l["id"]: i for i, l in enumerate(m["layers"])}
    edges = include_edges(root, owned_files(root, comps.values()))
    out, bad = ["flowchart TD"], []
    for n, ((src, dst), _) in enumerate(sorted(edges.items())):
        out.append(f"  {node(src)}[{label(src)}] --> {node(dst)}[{label(dst)}]")
        if dst not in comps[src].get("depends_on", []):
            bad.append(str(n))
    if bad:
        out.append(f"  linkStyle {','.join(bad)} stroke:#d33,stroke-width:2px")  # discovery only, never compared
    upward = sum(1 for s, d in edges if rank[comps[d]["layer"]] < rank[comps[s]["layer"]])
    return (f"Includes between components in the code now: {len(edges)} edges, {len(bad)} not in the manifest (red), "
            f"{upward} upward.\n\n" + fence(out) + "\n")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=".")
    ap.add_argument("--world")
    ap.add_argument("--manifest")
    ap.add_argument("--out")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--as-is", action="store_true")
    args = ap.parse_args(argv[1:])
    root = pathlib.Path(args.project).resolve()
    arch = root / ".esp-architecture"
    manifest_path = pathlib.Path(args.manifest).resolve() if args.manifest else arch / "manifest" / "architecture.yaml"
    world_path = pathlib.Path(args.world).resolve() if args.world else arch / "brief" / "world.yaml"
    out_dir = pathlib.Path(args.out).resolve() if args.out else arch / "diagrams"

    try:
        m = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
        w = load_world(world_path)
    except (OSError, yaml.YAMLError) as e:
        print(e)
        return 1
    errors = schema_errors(m)
    if errors:
        for e in errors:
            print(f"{manifest_path}: {e}")
        print("Fix the manifest first.")
        return 1
    for e in validate(m, w):  # still drawable
        print(f"warning: {manifest_path}: {e}", file=sys.stderr)

    if args.as_is:
        sys.stdout.write(as_is(root, m))
        return 0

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
