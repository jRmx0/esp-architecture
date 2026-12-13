"""Validate an .espstack/architecture/manifest/ folder: JSON Schema per file first, then cross-references, headers and layer rules.

usage: python validate_manifest.py <manifest folder> [--world <world.yaml>]
The folder holds layers.yaml, subsystems.yaml, aspects.yaml, concurrency.yaml and components/<id>.yaml
(see load_manifest.py). The brief's world.yaml (default: ../brief/world.yaml next to the manifest's folder)
holds the hardware the manifest refers to. Exit 0 when valid, 1 with one error per line otherwise.
"""
import pathlib
import re
import sys

import yaml

PLUGIN = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from load_manifest import load, schema_errors  # noqa: E402,F401  (re-exported for the other tools)

BLOCK_CLASSES = PLUGIN / "skills" / "arch-diagrams" / "classes" / "software-block-diagram.yaml"


def load_world(path):
    """The brief's world.yaml, or {} when the project has none yet."""
    path = pathlib.Path(path)
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.is_file() else {}


def chain(manifest, sid):
    """A subsystem and its owners, inside out; stops at a parent cycle."""
    parent, out = {s["id"]: s.get("parent") for s in manifest["subsystems"]}, []
    while sid and sid not in out:
        out.append(sid)
        sid = parent.get(sid)
    return out


def members(manifest, sid):
    """The components inside a subsystem, its inner subsystems' included."""
    return [c["id"] for c in manifest["components"] if sid in chain(manifest, c["subsystem"])]


def shown(i):
    """An id as diagrams show it: its words with spaces."""
    return i.replace("_", " ")


def entries(manifest):
    """[(kind, entry)]: the features, then the core groups, from features.yaml."""
    return [("feature", e) for e in manifest.get("features", [])] + [("core", e) for e in manifest.get("core", [])]


def entry_of(manifest):
    """{component id: (kind, entry id)} for the components that name a declared feature or core group."""
    kinds = {e["id"]: k for k, e in entries(manifest)}
    return {c["id"]: (kinds[c["feature"]], c["feature"]) for c in manifest["components"] if c.get("feature") in kinds}


def entry_dir(kind, eid):
    return f"components/{'features' if kind == 'feature' else 'core'}/{eid}"


def api_path(kind, eid):
    """The folder of an entry's header-only api component, <eid>_api."""
    return f"{entry_dir(kind, eid)}/{eid}_api"


def component_path(manifest, c):
    """A component's folder, derived from its feature or core group; main is main/. None when it has no known entry."""
    if c["id"] == "main":
        return "main"
    e = entry_of(manifest).get(c["id"])
    return f"{entry_dir(*e)}/impl/{c['id']}" if e else None


def header_table(manifest):
    """{header: {owner, home, api}}: owner is the component an edge to the header lands on (the implementing
    component for an api header), home the feature or core group it belongs to (None for main), api whether it is
    an api header. The first declaration wins; validate reports a duplicate."""
    out = {}
    for c in manifest["components"]:
        for i in c.get("interfaces", []):
            out.setdefault(i["header"], {"owner": c["id"], "home": c.get("feature"), "api": False})
    for _, e in entries(manifest):
        for a in e.get("api", []):
            out.setdefault(a["header"], {"owner": a["implemented_by"], "home": e["id"], "api": True})
    return out


def header_owner(manifest):
    """{header: the component an edge to it lands on}."""
    return {h: i["owner"] for h, i in header_table(manifest).items()}


def owners_of(manifest, headers):
    """The components that own the headers, in order, once each; unknown headers are skipped."""
    owner, comps = header_owner(manifest), {c["id"] for c in manifest["components"]}
    return list(dict.fromkeys(owner[h] for h in headers if owner.get(h) in comps))


def direct_deps(manifest):
    """{component: components it uses}: the owners of the headers in its `uses`, itself left out."""
    return {c["id"]: [o for o in owners_of(manifest, c.get("uses", [])) if o != c["id"]] for c in manifest["components"]}


def entry_deps(manifest):
    """{entry id: entries it uses}, from the headers its components use (main belongs to no entry)."""
    table, home = header_table(manifest), {c["id"]: c.get("feature") for c in manifest["components"]}
    out = {e["id"]: [] for _, e in entries(manifest)}
    for c in manifest["components"]:
        if home[c["id"]] in out:
            for h in c.get("uses", []):
                to = table.get(h, {}).get("home")
                if to in out and to != home[c["id"]] and to not in out[home[c["id"]]]:
                    out[home[c["id"]]].append(to)
    return out


def effective_deps(manifest):
    """{component: components it may call}: the owners of the headers in its own `uses`. Every edge is a component's own."""
    return direct_deps(manifest)


def layer_box(manifest):
    """{component: (its box in the layering diagram, that box's layer)}: the outermost subsystem around it that
    has a `layer` is drawn as one box; otherwise the component is its own box."""
    subs = {s["id"]: s for s in manifest["subsystems"]}
    out = {}
    for c in manifest["components"]:
        boxed = [s for s in chain(manifest, c["subsystem"]) if "layer" in subs.get(s, {})]
        out[c["id"]] = (boxed[-1], subs[boxed[-1]]["layer"]) if boxed else (c["id"], c["layer"])
    return out


def layer_lines(manifest):
    """The layering diagram's lines between boxes, user first: the uses edges lifted to the boxes, lines inside a
    box dropped, each pair once."""
    box, eff = layer_box(manifest), effective_deps(manifest)
    return list(dict.fromkeys((box[c][0], box[d][0]) for c, ds in eff.items() for d in ds if box[c][0] != box[d][0]))


def validate(manifest, world=None):
    """Return a list of error strings; empty means valid. world: the brief's world.yaml, for the hardware."""
    errors = schema_errors(manifest)
    if not manifest.get("components"):
        errors.append("components: no component file")
    if errors:
        return errors  # cross-reference checks assume the shape is right

    world = world or {}
    owner = header_owner(manifest)
    hw = world.get("hardware", {})
    layers = [l["id"] for l in manifest["layers"]]
    subsystems = [s["id"] for s in manifest["subsystems"]]
    flagged = [l["id"] for l in manifest["layers"] if l.get("drivers")]
    if len(flagged) > 1:
        errors.append(f"layers {', '.join(flagged)} all have drivers: true; only one layer can hold the drivers")
    comps = {c["id"]: c for c in manifest["components"]}
    buses = [b["id"] for b in hw.get("buses", [])]
    dev_buses = {d["id"]: [d["bus"]] if isinstance(d["bus"], str) else d["bus"] for d in hw.get("devices", [])}
    devices = list(dev_buses)
    world_ids = {"system", *[a["id"] for a in world.get("context", {}).get("actors", [])], *buses, *devices,
                 *[i["id"] for i in world.get("interfaces", [])]}

    # one namespace for everything a diagram draws as a box, the brief's ids included
    seen = set(world_ids)
    for kind, ids in (("subsystem", subsystems), ("layer", layers), ("component", [c["id"] for c in manifest["components"]])):
        for i in ids:
            if i in seen:
                errors.append(f"{kind} {i}: id used twice, or by the brief (or 'system', which is reserved)")
            seen.add(i)
    known = set(yaml.safe_load(BLOCK_CLASSES.read_text(encoding="utf-8")))
    errors += [f"subsystem {s['id']}: class {s['class']} is not in arch-diagrams/classes/software-block-diagram.yaml"
               for s in manifest["subsystems"] if s.get("class") and s["class"] not in known]
    shared = [s for s in manifest["subsystems"] if s.get("class", "").startswith("shared_") or "badge" in s]
    for s in shared:
        if not s.get("class", "").startswith("shared_") or "badge" not in s:
            errors.append(f"subsystem {s['id']}: a shared block needs both a shared_N class and a badge (SWB-15)")
    for key in ("class", "badge"):
        values = [s.get(key) for s in shared if s.get(key)]
        errors += [f"{key} {v}: used by more than one shared block (SWB-15)" for v in sorted({v for v in values if values.count(v) > 1})]
    for a in manifest.get("aspects", []):
        where = f"aspects {a['device']}/{a['bus']}"
        if a["device"] not in dev_buses:
            errors.append(f"{where}: device {a['device']} is not in the brief")
        elif a["bus"] not in dev_buses[a["device"]]:
            errors.append(f"{where}: the device is not on bus {a['bus']}")
        if len(a["names"]) > 1 and not a.get("title"):
            errors.append(f"{where}: more than one name needs a title")
    pairs = [(a["device"], a["bus"]) for a in manifest.get("aspects", [])]
    errors += [f"aspects {d}/{b}: listed twice" for d, b in sorted(set(pairs)) if pairs.count((d, b)) > 1]
    task_ids = [t["id"] for t in manifest.get("tasks", [])]
    errors += [f"task {t}: id used twice" for t in sorted({t for t in task_ids if task_ids.count(t) > 1})]

    for kind in ("tasks", "isrs"):
        for t in manifest.get(kind, []):
            if t["component"] not in comps:
                errors.append(f"{kind[:-1]} {t['id']}: component {t['component']} is not declared")

    used = {c["subsystem"] for c in manifest["components"]} | {s.get("parent") for s in manifest["subsystems"]}
    errors += [f"component {c['id']}: subsystem {c['subsystem']} is not declared"
               for c in manifest["components"] if c["subsystem"] not in subsystems]
    errors += [f"subsystem {s}: no component or inner subsystem belongs to it" for s in subsystems if s not in used]
    for s in manifest["subsystems"]:
        p = s.get("parent")
        if p is not None and p not in subsystems:
            errors.append(f"subsystem {s['id']}: parent {p} is not declared")
        elif p is not None and s["id"] in chain(manifest, p):
            errors.append(f"subsystem {s['id']}: parent cycle")

    errors += header_errors(manifest)
    errors += entry_errors(manifest)

    rank = {l: i for i, l in enumerate(layers)}  # 0 = top
    sideways = manifest.get("allow_sideways", True)
    eff = effective_deps(manifest)
    for c in manifest["components"]:
        if c["layer"] not in rank:
            errors.append(f"component {c['id']}: layer {c['layer']} is not declared")
            continue
        for h in c.get("hardware", []):
            if h not in buses and h not in devices:
                errors.append(f"component {c['id']}: hardware {h} is not a bus or device of the brief")
        for h in c.get("uses", []):
            if h not in owner:
                errors.append(f"component {c['id']}: uses unknown header {h}")
            elif owner[h] == c["id"] and not header_table(manifest)[h]["api"]:
                errors.append(f"component {c['id']}: uses its own header {h}")
        for dep in eff[c["id"]]:
            if comps[dep]["layer"] in rank:
                here, there = rank[c["layer"]], rank[comps[dep]["layer"]]
                if there < here:
                    errors.append(f"component {c['id']} ({c['layer']}) depends on {dep} ({comps[dep]['layer']}): upward")
                elif there == here and not sideways:
                    errors.append(f"component {c['id']} depends on {dep}: same layer, allow_sideways is false")

    for s in manifest["subsystems"]:
        if "layer" in s and s["layer"] not in rank:
            errors.append(f"subsystem {s['id']}: layer {s['layer']} is not declared")
    box = {b: l for b, l in layer_box(manifest).values()}
    for a, b in layer_lines(manifest):
        if (a in comps and b in comps) or box[a] not in rank or box[b] not in rank:
            continue  # between two components: checked above
        if rank[box[b]] < rank[box[a]]:
            errors.append(f"box {a} ({box[a]}) uses {b} ({box[b]}) in the layering diagram: upward")
        elif rank[box[b]] == rank[box[a]] and not sideways:
            errors.append(f"box {a} uses {b} in the layering diagram: same layer, allow_sideways is false")

    errors += [f"dependency cycle: {' -> '.join(cyc)}" for cyc in _cycles(eff)]
    return errors


def header_errors(manifest):
    """Header names are unique in the project and fit their owner; `includes` stay inside the component or api;
    every header has a user (an api header: a user other than its implementer): a component that uses it, or a
    header of the same set that includes it. A component interface is used only inside its own feature or core
    group; from outside, only api headers."""
    errors, seen, included = [], {}, set()
    comps = {c["id"]: c for c in manifest["components"]}
    sets = [(f"component {c['id']}", c["id"], c.get("interfaces", [])) for c in manifest["components"]]
    sets += [(f"{kind} {e['id']} api", e["id"], e.get("api", [])) for kind, e in entries(manifest)]
    for label, ident, items in sets:
        own = [i["header"] for i in items]
        for i in items:
            h = i["header"]
            if h in seen:
                errors.append(f"header {h}: declared twice ({seen[h]} and {label})")
            seen.setdefault(h, label)
            if not (h == f"{ident}.h" or re.fullmatch(re.escape(ident) + r"_[a-z0-9]+(_[a-z0-9]+)*\.h", h)):
                errors.append(f"{label}: header {h} must be {ident}.h or {ident}_<role>.h")
            for inc in i.get("includes", []):
                if inc == h:
                    errors.append(f"header {h}: includes itself")
                elif inc not in own:
                    errors.append(f"header {h}: includes {inc}, which is not a header of {label.removesuffix(' api')}"
                                  if inc in {x for _, _, its in sets for it in its for x in [it["header"]]}
                                  else f"header {h}: includes {inc}, which is not a declared header")
            included.update(i.get("includes", []))
    table = header_table(manifest)
    users = set(included)
    for c in manifest["components"]:
        for h in c.get("uses", []):
            info = table.get(h)
            if info and not (info["api"] and info["owner"] == c["id"]):
                users.add(h)  # an implementer's own use of its api header does not count
            if info and not info["api"] and info["owner"] != c["id"] and (c.get("feature") is None or info["home"] != c.get("feature")):
                errors.append(f"component {c['id']}: {h} is an interface of component {info['owner']}; only components of "
                              f"{info['home'] or 'main'} may use it, others use an api header")
    errors += [f"header {h}: declared in {where} but nothing uses it" for h, where in seen.items() if h not in users]
    return errors


def entry_errors(manifest):
    """features.yaml: unique ids, requirements served once, implementers, folders, no core-to-feature use, no cycle."""
    errors, ids, reqs = [], {}, {}
    comps = {c["id"]: c for c in manifest["components"]}
    for kind, e in entries(manifest):
        if e["id"] in ids:
            errors.append(f"{kind} {e['id']}: id used twice in features.yaml")
        ids[e["id"]] = kind
        for r in e.get("requirements", []):
            if r in reqs:
                errors.append(f"{r}: in both {reqs[r]} and {e['id']}; a requirement is in at most one feature or core group")
            reqs.setdefault(r, e["id"])
        if f"{e['id']}_api" in comps:
            errors.append(f"{kind} {e['id']}: the api component {e['id']}_api has the id of a component")
        for a in e.get("api", []):
            by = comps.get(a["implemented_by"])
            if by is None:
                errors.append(f"{kind} {e['id']}: api {a['header']} is implemented_by {a['implemented_by']}, which is not declared")
            elif by.get("feature") != e["id"]:
                errors.append(f"{kind} {e['id']}: api {a['header']} is implemented_by {a['implemented_by']}, which is not a component of {e['id']}")
    for c in manifest["components"]:
        f = c.get("feature")
        if c["id"] == "main":
            if f is not None:
                errors.append("component main: belongs to no feature or core group")
        elif f is None:
            errors.append(f"component {c['id']}: feature is required (a feature or core group of features.yaml)")
        elif f not in ids:
            errors.append(f"component {c['id']}: feature {f} is not declared in features.yaml")
    deps = entry_deps(manifest)
    errors += [f"core group {a} uses feature {b}" for a, bs in deps.items() if ids.get(a) == "core" for b in bs if ids.get(b) == "feature"]
    errors += [f"dependency cycle between {' -> '.join(cyc)}" for cyc in _cycles(deps)]
    return errors


def _cycles(deps):
    """One representative path per cycle found by DFS over {component: components it calls}."""
    found, state = [], {}  # state: 1 = on stack, 2 = done

    def visit(node, path):
        state[node] = 1
        for dep in deps[node]:
            if state.get(dep) == 1:
                found.append(path[path.index(dep):] + [dep])
            elif dep not in state:
                visit(dep, path + [dep])
        state[node] = 2

    for c in deps:
        if c not in state:
            visit(c, [c])
    return found


def main(argv):
    args = [a for a in argv[1:] if a != "--world"]
    if len(argv) not in (2, 4) or (len(argv) == 4 and argv[2] != "--world"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    path = pathlib.Path(args[0])
    world_path = pathlib.Path(args[1]) if len(args) == 2 else path.resolve().parent / "brief" / "world.yaml"
    try:
        world = load_world(world_path)
    except (OSError, yaml.YAMLError) as e:
        print(f"{world_path}: {e}")
        return 1
    manifest, errors = load(path)
    errors = errors or validate(manifest, world)
    for e in errors:
        print(f"{path}: {e}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
