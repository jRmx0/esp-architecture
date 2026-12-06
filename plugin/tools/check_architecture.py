"""Check an ESP-IDF project's code against its manifest folder .esp-architecture/manifest/.

usage: python check_architecture.py [--project DIR] [--manifest DIR] [--world FILE]

Defaults: --project . , --manifest <project>/.esp-architecture/manifest (a folder),
--world ../brief/world.yaml next to the manifest's folder (the brief's hardware, for the manifest check).
The architecture comes first: a component without code is missing, which is progress, not a failure.
Exit 0 when the only findings are missing components, 1 on a violation or an invalid manifest, 2 on bad usage.
Folders are derived from the manifest: main/, components/<features|core>/<entry>/<entry>_api/ (the header-only
api) and components/<features|core>/<entry>/impl/<id>/.

Violations:
  include A -> B     a file of component A includes a header of B that A does not list in `uses`
  requires D -> R    ESP-IDF component directory D requires R, which no component in D may use. main may also
                     require every component that implements an api (to link it), and nothing else outside
                     its `idf_requires` and the api components
  folder D           ESP-IDF component directory D is the folder of no component and no api
  unowned F          source file F is in a component or api folder but belongs to no component
  api H F            function F of api header H has no definition in the component that implements H
  init H             api header H declares no <H without .h>_init function
Not a violation:
  missing C          component C has no source files in its folder yet
"""
import argparse
import pathlib
import re
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from validate_manifest import (api_path, component_path, effective_deps, entries, header_table, load, load_world,  # noqa: E402
                               validate)

SOURCE_EXT = {".c", ".h", ".cpp", ".hpp", ".cc", ".hh"}
DEFINITION_EXT = {".c", ".cpp", ".cc"}
INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*"([^"]+)"', re.M)
CMAKE_KEYWORDS = {"SRCS", "SRC_DIRS", "EXCLUDE_SRCS", "INCLUDE_DIRS", "PRIV_INCLUDE_DIRS", "REQUIRES",
                  "PRIV_REQUIRES", "LDFRAGMENTS", "EMBED_FILES", "EMBED_TXTFILES", "KCONFIG",
                  "KCONFIG_PROJBUILD", "WHOLE_ARCHIVE", "REQUIRED_IDF_TARGETS"}


def idf_component_dirs(root):
    """ESP-IDF component directories of the project, those with a CMakeLists.txt: main/, components/*/,
    components/<features|core>/<entry>/*/ (the api) and components/<features|core>/<entry>/impl/*/.
    shortcut: EXTRA_COMPONENT_DIRS is not read; the folders above are the only places looked at."""
    found = [root / "main"] + sorted((root / "components").glob("*"))
    for kind in ("features", "core"):
        found += sorted((root / "components" / kind).glob("*/*")) + sorted((root / "components" / kind).glob("*/impl/*"))
    return [d for d in found if d.is_dir() and (d / "CMakeLists.txt").is_file()]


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


def clean(text):
    """C source without comments and preprocessor lines."""
    text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.S)
    return re.sub(r"^[ \t]*#(?:[^\n]*\\\n)*[^\n]*", "", text, flags=re.M)


PROTOTYPE = re.compile(r"(?:^|(?<=[;}]))\s*([\w\s\*]+?)\b(\w+)\s*\(([^;{}]*)\)\s*;")


def prototypes(text):
    """The names of the functions a header declares. shortcut: a regex over the text without comments, so macros
    that expand to declarations and unusual declarators can fool it."""
    return [m[2] for m in PROTOTYPE.finditer(clean(text)) if "typedef" not in m[1].split()]


def defines(text, name):
    return re.search(r"^[ \t]*[\w\s\*]+?\b" + re.escape(name) + r"\s*\([^;{}]*\)\s*\{", clean(text), re.M) is not None


def folders(root, manifest):
    """{relative posix folder: ("component", c) | ("api", kind, entry)} for every folder the manifest derives."""
    out = {}
    for c in manifest["components"]:
        path = component_path(manifest, c)
        if path:
            out[path] = ("component", c)
    for kind, e in entries(manifest):
        out[api_path(kind, e["id"])] = ("api", kind, e)
    return out


def sources_in(root, rel):
    return [f for f in (root / rel).rglob("*") if f.is_file() and f.suffix in SOURCE_EXT]


def owned_files(root, manifest, where):
    """{relative posix path: component id} for every source file in a component's folder; the header files of an api
    folder belong to the component that implements the header."""
    owners, table = {}, {}
    for _, e in entries(manifest):
        for a in e.get("api", []):
            table[(e["id"], a["header"])] = a["implemented_by"]
    for rel, w in where.items():
        for f in sources_in(root, rel):
            key = f.relative_to(root).as_posix()
            if w[0] == "component":
                owners[key] = w[1]["id"]
            elif (w[2]["id"], f.name) in table and f.suffix in {".h", ".hpp", ".hh"}:
                owners[key] = table[(w[2]["id"], f.name)]
    return owners


def include_findings(root, owners, uses):
    """{(src, dst): first "file:line"} for every include of another component's header that src does not use.
    Headers no component owns (ESP-IDF, libc) are skipped."""
    header_owner = {}
    for f, cid in owners.items():
        if f.endswith((".h", ".hpp", ".hh")):
            header_owner.setdefault(pathlib.PurePosixPath(f).name, cid)
    found = {}
    for f, src in sorted(owners.items()):
        text = (root / f).read_text(encoding="utf-8", errors="replace")
        for m in INCLUDE.finditer(text):
            name = pathlib.PurePosixPath(m.group(1)).name
            dst = header_owner.get(name)
            if dst is not None and dst != src and name not in uses.get(src, ()) and (src, dst) not in found:
                found[(src, dst)] = f"{f}:{text.count(chr(10), 0, m.start()) + 1}"
    return found


def allowed_requires(manifest, c, table, apis, impls):
    """The ESP-IDF component names a component's REQUIRES may hold: its idf_requires, the api component of each api
    header it uses or implements, and the components whose interface it uses. main also links every implementer."""
    allowed = {normalize(r) for r in c.get("idf_requires", [])}
    comps = {x["id"]: x for x in manifest["components"]}
    for h in c.get("uses", []):
        info = table.get(h)
        if info is None:
            continue
        if info["api"]:
            allowed.add(f"{info['home']}_api")
        else:
            allowed.add(info["owner"])
    allowed |= {f"{home}_api" for h, home in apis.items() if table[h]["owner"] == c["id"]}
    if c["id"] == "main":
        allowed |= impls
    return allowed


def find_violations(root, manifest):
    """{finding key: example detail}. Keys start with the kind: include, requires, folder, unowned, api, init, missing."""
    comps = {c["id"]: c for c in manifest["components"]}
    rank = {l["id"]: i for i, l in enumerate(manifest["layers"])}
    where = folders(root, manifest)
    owners = owned_files(root, manifest, where)
    deps = effective_deps(manifest)
    table = header_table(manifest)
    found = {}

    for c in comps.values():
        rel = component_path(manifest, c)
        if not rel or not sources_in(root, rel):
            found[f"missing {c['id']}"] = f"no source files in {rel or 'its folder'}"

    uses = {c["id"]: set(c.get("uses", [])) for c in comps.values()}
    for (src, dst), loc in include_findings(root, owners, uses).items():
        upward = rank[comps[dst]["layer"]] < rank[comps[src]["layer"]]
        found[f"include {src} -> {dst}"] = loc + (" (upward)" if upward else "")

    dirs = {d.relative_to(root).as_posix(): d for d in idf_component_dirs(root)}
    for rel in sorted(set(dirs) - set(where) - {"main"}):
        found[f"folder {rel}"] = "no component's or api's folder (a component's folder comes from its feature or core group)"

    apis = {a["header"]: e["id"] for _, e in entries(manifest) for a in e.get("api", [])}
    impls = {a["implemented_by"] for _, e in entries(manifest) for a in e.get("api", [])}
    api_names = {f"{e['id']}_api" for _, e in entries(manifest)}
    for rel, d in dirs.items():
        w = where.get(rel) or (("component", comps["main"]) if rel == "main" and "main" in comps else None)
        if w is None:
            continue
        if w[0] == "component":
            allowed = allowed_requires(manifest, w[1], table, apis, impls)
        else:
            allowed = api_names | {normalize(r) for a in w[2].get("api", []) for r in comps.get(a["implemented_by"], {}).get("idf_requires", [])}
        for req in sorted(cmake_requirements(d) - allowed):
            found[f"requires {d.name} -> {req}"] = f"{rel}/CMakeLists.txt or idf_component.yml"

    for rel, w in where.items():
        if rel in dirs or (root / rel).is_dir():
            for f in sources_in(root, rel):
                key = f.relative_to(root).as_posix()
                if key not in owners:
                    found[f"unowned {key}"] = "no component owns it (an api folder holds only the headers of its api)"
    if "main" not in where and (root / "main").is_dir():
        for f in sources_in(root, "main"):
            found[f"unowned {f.relative_to(root).as_posix()}"] = "no component main in the manifest"

    for kind, e in entries(manifest):
        api_dir = root / api_path(kind, e["id"])
        for a in e.get("api", []):
            header = next(iter(sorted(api_dir.rglob(a["header"]))), None) if api_dir.is_dir() else None
            if header is None:
                continue
            names = prototypes(header.read_text(encoding="utf-8", errors="replace"))
            if f"{a['header'][:-2]}_init" not in names:
                found[f"init {a['header']}"] = f"declares no {a['header'][:-2]}_init"
            impl = comps.get(a["implemented_by"])
            code = [f for f in sources_in(root, component_path(manifest, impl)) if f.suffix in DEFINITION_EXT] if impl else []
            if code:
                text = "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in code)
                for fn in dict.fromkeys(names):
                    if not defines(text, fn):
                        found[f"api {a['header']} {fn}"] = f"no definition in {a['implemented_by']}"
    return found


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=".")
    ap.add_argument("--manifest")
    ap.add_argument("--world")
    args = ap.parse_args(argv[1:])
    root = pathlib.Path(args.project).resolve()
    arch = root / ".esp-architecture"
    manifest_path = pathlib.Path(args.manifest) if args.manifest else arch / "manifest"
    world_path = pathlib.Path(args.world) if args.world else manifest_path.resolve().parent / "brief" / "world.yaml"

    try:
        world = load_world(world_path)
    except (OSError, yaml.YAMLError) as e:
        print(f"{e}")
        return 1
    manifest, errors = load(manifest_path)
    errors = errors or validate(manifest, world)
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
