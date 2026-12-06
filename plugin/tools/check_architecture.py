"""Check an ESP-IDF project's code against its .esp-architecture/manifest/architecture.yaml.

usage: python check_architecture.py [--project DIR] [--manifest FILE] [--world FILE]

Defaults: --project . , --manifest <project>/.esp-architecture/manifest/architecture.yaml,
--world ../brief/world.yaml next to the manifest's folder (the brief's hardware, for the manifest check).
The architecture comes first: a component without code is missing, which is progress, not a failure.
Exit 0 when the only findings are missing components, 1 on a violation or an invalid manifest, 2 on bad usage.

Violations:
  include A -> B     a file of component A includes a header of B, and A does not depend on B
  requires D -> R    ESP-IDF component directory D requires R, which no component in D may use
  shared C           component C is not its own ESP-IDF component (shares its directory)
  unowned F          source file F in main/ or components/*/ belongs to no component
  ambiguous F        source file F is claimed by two components
Not a violation:
  missing C          component C has no source files under its path yet
"""
import argparse
import pathlib
import re
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from validate_manifest import effective_deps, load_world, validate  # noqa: E402

SOURCE_EXT = {".c", ".h", ".cpp", ".hpp", ".cc", ".hh"}
INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*"([^"]+)"', re.M)
CMAKE_KEYWORDS = {"SRCS", "SRC_DIRS", "EXCLUDE_SRCS", "INCLUDE_DIRS", "PRIV_INCLUDE_DIRS", "REQUIRES",
                  "PRIV_REQUIRES", "LDFRAGMENTS", "EMBED_FILES", "EMBED_TXTFILES", "KCONFIG",
                  "KCONFIG_PROJBUILD", "WHOLE_ARCHIVE", "REQUIRED_IDF_TARGETS"}


def idf_component_dirs(root):
    """ESP-IDF component directories of the project: main/ and components/*/ with a CMakeLists.txt.
    shortcut: EXTRA_COMPONENT_DIRS is not read; add it when a project uses it."""
    dirs = [root / "main"] + sorted(p for p in (root / "components").glob("*") if p.is_dir())
    return [d for d in dirs if (d / "CMakeLists.txt").is_file()]


def cmake_requirements(comp_dir):
    """REQUIRES + PRIV_REQUIRES from idf_component_register, plus idf_component.yml dependencies
    (the component manager adds those). Names use the registry form, e.g. espressif/mqtt.
    shortcut: literal names only; ${VAR} and if() blocks are not evaluated."""
    text = re.sub(r"#[^\n]*", "", (comp_dir / "CMakeLists.txt").read_text(encoding="utf-8"))
    reqs = set()
    for call in re.findall(r"idf_component_register\s*\((.*?)\)", text, re.S):
        current = None
        for tok in call.split():
            tok = tok.strip('"')
            if tok in CMAKE_KEYWORDS:
                current = tok
            elif current in ("REQUIRES", "PRIV_REQUIRES"):
                reqs.add(normalize(tok))
    manifest = comp_dir / "idf_component.yml"
    if manifest.is_file():
        deps = (yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}).get("dependencies") or {}
        reqs |= {normalize(n) for n in deps if n != "idf"}
    return reqs


def normalize(name):
    return name.replace("__", "/")


def owned_files(root, comps):
    """{relative posix path: [component ids]} for every source file a component claims."""
    owners = {}
    for c in comps:
        if "sources" in c:
            files = [f for g in c["sources"] for f in root.glob(g)]
        else:
            files = (root / c["path"]).rglob("*")
        for f in files:
            if f.is_file() and f.suffix in SOURCE_EXT:
                owners.setdefault(f.relative_to(root).as_posix(), []).append(c["id"])
    return owners


def include_edges(root, owners):
    """{(src, dst): first "file:line"} for every include of another component's header.
    Headers no component owns (ESP-IDF, libc) are skipped."""
    # header basename -> owning component (first owner wins when ambiguous: reported separately)
    header_owner = {}
    for f, ids in owners.items():
        header_owner.setdefault(pathlib.PurePosixPath(f).name, ids[0])
    edges = {}
    for f, ids in sorted(owners.items()):
        text = (root / f).read_text(encoding="utf-8", errors="replace")
        for m in INCLUDE.finditer(text):
            dst = header_owner.get(pathlib.PurePosixPath(m.group(1)).name)
            if dst is not None and dst != ids[0] and (ids[0], dst) not in edges:
                edges[(ids[0], dst)] = f"{f}:{text.count(chr(10), 0, m.start()) + 1}"
    return edges


def find_violations(root, manifest):
    """{finding key: example detail}. Keys start with the kind: include, requires, shared, unowned, ambiguous, missing."""
    comps = {c["id"]: c for c in manifest["components"]}
    rank = {l["id"]: i for i, l in enumerate(manifest["layers"])}
    owners = owned_files(root, comps.values())
    deps = effective_deps(manifest)
    found = {}

    for f, ids in owners.items():
        if len(ids) > 1:
            found[f"ambiguous {f}"] = f"claimed by {', '.join(sorted(ids))}"
    for c in comps.values():
        if not any(c["id"] in ids for ids in owners.values()):
            found[f"missing {c['id']}"] = f"no source files under {c['path']}"

    for (src, dst), where in include_edges(root, owners).items():
        if dst not in deps[src]:
            upward = rank[comps[dst]["layer"]] < rank[comps[src]["layer"]]
            found[f"include {src} -> {dst}"] = where + (" (upward)" if upward else "")

    component_dirs = {d.resolve(): d for d in idf_component_dirs(root)}
    by_dir = {}
    for c in comps.values():
        by_dir.setdefault((root / c["path"]).resolve(), []).append(c)
    for d, members in by_dir.items():
        if len(members) > 1:
            for c in members:
                others = sorted(o["id"] for o in members if o is not c)
                found[f"shared {c['id']}"] = f"{c['path']} also holds {', '.join(others)}"
    for d_abs, d in component_dirs.items():
        members = by_dir.get(d_abs, [])
        allowed = {normalize(r) for c in members for r in c.get("idf_requires", [])}
        for c in members:
            for dep in deps[c["id"]]:
                allowed.add(pathlib.PurePosixPath(comps[dep]["path"]).name)
        for req in sorted(cmake_requirements(d) - allowed):
            found[f"requires {d.name} -> {req}"] = f"{d.relative_to(root).as_posix()}/CMakeLists.txt or idf_component.yml"

    for d in component_dirs.values():
        for f in d.rglob("*"):
            rel = f.relative_to(root).as_posix()
            if f.is_file() and f.suffix in SOURCE_EXT and rel not in owners:
                found[f"unowned {rel}"] = "no component's path or sources covers it"
    return found


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=".")
    ap.add_argument("--manifest")
    ap.add_argument("--world")
    args = ap.parse_args(argv[1:])
    root = pathlib.Path(args.project).resolve()
    arch = root / ".esp-architecture"
    manifest_path = pathlib.Path(args.manifest) if args.manifest else arch / "manifest" / "architecture.yaml"
    world_path = pathlib.Path(args.world) if args.world else manifest_path.resolve().parent.parent / "brief" / "world.yaml"

    try:
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
        world = load_world(world_path)
    except (OSError, yaml.YAMLError) as e:
        print(f"{e}")
        return 1
    errors = validate(manifest, world)
    if errors:
        for e in errors:
            print(f"{manifest_path}: {e}")
        print("Fix the manifest first.")
        return 1

    found = find_violations(root, manifest)
    missing = sorted(k.split(" ", 1)[1] for k in found if k.startswith("missing "))
    violations = sorted(k for k in found if not k.startswith("missing "))
    for k in violations:
        print(f"violation: {k}  [{found[k]}]")
    if missing:
        print(f"missing: {', '.join(missing)}")
    total = len(manifest["components"])
    print(f"{total - len(missing)} of {total} components have code, {len(violations)} violations")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
