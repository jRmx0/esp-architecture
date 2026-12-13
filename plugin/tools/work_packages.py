"""List an ESP-IDF project's work packages: its missing components, in the order to build them.

usage: python work_packages.py [--project DIR]

Reads <project>/.espstack/architecture/manifest/ and the code, as check_architecture.py does. A missing component (no
.c file yet) is one work package. A package comes after every missing component it uses, so the first package is
always one that can be built now; ties go to the lower layer, then core before features, then the id. Each package
names its folder, the headers it implements (its own interfaces and the api headers it implements), the components it
uses and the requirements it serves (its own and its feature's or core group's). Run it again after each merged
package or manifest change: the order is derived, never stored.
Exit 0 with the list (empty when every component has code), 1 on an invalid manifest, 2 on bad usage.
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from check_architecture import find_violations  # noqa: E402
from validate_manifest import component_path, effective_deps, entries, load, load_world, validate  # noqa: E402


def packages(root, manifest):
    """[package dict] for the missing components, each after the missing components it uses."""
    missing = {k.split(" ", 1)[1] for k in find_violations(root, manifest) if k.startswith("missing ")}
    comps = {c["id"]: c for c in manifest["components"]}
    rank = {l["id"]: i for i, l in enumerate(manifest["layers"])}
    kind = {e["id"]: (k, e) for k, e in entries(manifest)}
    deps = effective_deps(manifest)
    implements = {}
    for _, e in entries(manifest):
        for a in e.get("api", []):
            implements.setdefault(a["implemented_by"], []).append(a["header"])

    def key(cid):
        c = comps[cid]
        return (-rank[c["layer"]], kind.get(c.get("feature"), ("feature",))[0] != "core", cid)

    order, left = [], set(missing)
    while left:
        ready = [c for c in left if not (set(deps.get(c, [])) & left - {c})]
        # shortcut: a uses cycle among missing components takes the lowest layer first; the validator bars most cycles
        nxt = min(ready or left, key=key)
        order.append(nxt)
        left.discard(nxt)

    out = []
    for cid in order:
        c = comps[cid]
        entry = kind.get(c.get("feature"), (None, {}))[1]
        out.append({
            "component": cid,
            "layer": c["layer"],
            "folder": component_path(manifest, c),
            "headers": [i["header"] for i in c.get("interfaces", [])] + implements.get(cid, []),
            "uses": sorted(deps.get(cid, [])),
            "after": [d for d in order[:order.index(cid)] if d in deps.get(cid, [])],
            "requirements": list(dict.fromkeys(c.get("requirements", []) + entry.get("requirements", []))),
        })
    return out


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=".")
    root = pathlib.Path(ap.parse_args(argv[1:]).project).resolve()
    path = root / ".espstack/architecture" / "manifest"
    manifest, errors = load(path)
    errors = errors or validate(manifest, load_world(root / ".espstack/architecture" / "brief" / "world.yaml"))
    if errors:
        for e in errors:
            print(f"{path}: {e}")
        print("Fix the manifest first.")
        return 1
    pkgs = packages(root, manifest)
    for n, p in enumerate(pkgs, 1):
        print(f"{n}. {p['component']}  (layer {p['layer']}, {p['folder']})")
        for label in ("headers", "uses", "after", "requirements"):
            print(f"   {label}: {', '.join(p[label]) or '-'}")
    print(f"{len(pkgs)} work packages")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
