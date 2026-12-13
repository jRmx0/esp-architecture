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
  outside F          source file F is under components/ but in no component's or api's folder
  api H F            function F of api header H has no definition in the component that implements H
  init H             api header H declares no <H without .h>_init function
  undeclared H       header H is in the include/ folder of a component or an api but the manifest does not declare it
  absent H           the manifest declares header H (component interface or api) but no such file exists
  unused A -> f      A lists header H in `uses` but its .c files never name function f, which H or a header H
                     includes declares
  verb H f           function f of header H lacks the prefix <H without .h>_; on the component interface of a
                     component in the layer marked `drivers: true` it must also be <prefix>_open, _close, _read, _write or _ioctl_<action>;
                     the header <id>_close.h holds only the function <id>_close
  extern H v         header H declares the non-const extern variable v
  main F f           file F of main defines function f; main defines only app_main
  ci W               the CI workflow W is absent while .github/workflows/ exists, or its job `architecture`
                     differs from the template's (only runs-on may differ, and ref may name a newer release)
  hooks S            the project's Claude Code settings file S turns the hooks off
Not a violation:
  missing C          component C has no .c file in its folder yet (headers come first)
"""
import argparse
import copy
import json
import pathlib
import re
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from validate_manifest import (api_path, component_path, effective_deps, entries, header_table, load, load_world,  # noqa: E402
                               validate)

TEMPLATE = pathlib.Path(__file__).resolve().parent.parent / "templates" / "esp-architecture.yml"
WORKFLOW = ".github/workflows/esp-architecture.yml"
PLUGIN_REPO = "jRmx0/esp-architecture"
DRIVER_VERB = re.compile(r"(open|close|read|write|ioctl_\w+)$")
HEADER_EXT = {".h", ".hpp", ".hh"}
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


PROTOTYPE = re.compile(r"(?:^|(?<=[;{}]))\s*([\w\s\*]+?)\b(\w+)\s*\(([^;{}]*)\)\s*;")


# In the text before the name: typedef (a type, not a function), return and else (a statement in an inline body).
NOT_BEFORE = {"typedef", "return", "else"}
# As the name: a C type, so the match is a function pointer such as `void (*f)(int)`.
NOT_A_NAME = {"void", "int", "char", "short", "long", "float", "double", "signed", "unsigned", "struct", "union",
              "enum", "const", "volatile", "bool"}


def prototypes(text):
    """The names of the functions a header declares. shortcut: a regex over the text without comments, so macros
    that expand to declarations and unusual declarators can fool it."""
    return [m[2] for m in PROTOTYPE.finditer(clean(text))
            if m[1].strip() and not NOT_BEFORE.intersection(m[1].split()) and m[2] not in NOT_A_NAME
            and not m[3].lstrip().startswith("*")]


EXTERN = re.compile(r'\bextern\b(?!\s*")([^;{}]*);')


def extern_variables(text):
    """The non-const extern variables a header declares. shortcut: regex over the text without comments; a
    function pointer variable is read by its (*name)."""
    out = []
    for m in EXTERN.finditer(clean(text)):
        decl = m[1]
        if "(" in decl and "(*" not in decl.replace(" ", ""):
            continue  # a function
        if "const" in decl.rsplit("*", 1)[-1].split():
            continue  # the variable itself is const (for a pointer, const after the last *)
        name = re.search(r"\(\s*\*\s*(\w+)", decl) or re.search(r"(\w+)\s*(?:\[[^\]]*\]\s*)*$", decl)
        if name:
            out.append(name[1])
    return out


def defines(text, name):
    return re.search(r"^[ \t]*[\w\s\*]+?\b" + re.escape(name) + r"\s*\([^;{}]*\)\s*\{", clean(text), re.M) is not None


DEFINITION = re.compile(r"^[A-Za-z_][\w\s\*]*?\b(\w+)\s*\([^;{}]*\)\s*\{", re.M)


def definitions(text):
    """The names of the functions a C file defines. shortcut: a regex for definitions that start in column 0,
    the usual C layout; an indented definition is missed."""
    return DEFINITION.findall(clean(text))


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


def header_files(root, manifest):
    """{declared header: its file}: a component interface is looked for in its component's folder, an api header in
    the api folder. A header with no file is left out (it is `absent`)."""
    out = {}
    for c in manifest["components"]:
        rel = component_path(manifest, c)
        for i in c.get("interfaces", []):
            f = next(iter(sorted((root / rel).rglob(i["header"]))), None) if rel and (root / rel).is_dir() else None
            if f:
                out[i["header"]] = f
    for kind, e in entries(manifest):
        api_dir = root / api_path(kind, e["id"])
        for a in e.get("api", []):
            f = next(iter(sorted(api_dir.rglob(a["header"]))), None) if api_dir.is_dir() else None
            if f:
                out[a["header"]] = f
    return out


def header_functions(files, header, seen=None):
    """The functions a header declares, then those of the declared headers it includes, each once."""
    seen = set() if seen is None else seen
    seen.add(header)
    text = files[header].read_text(encoding="utf-8", errors="replace")
    names = prototypes(text)
    for m in INCLUDE.finditer(text):
        inc = pathlib.PurePosixPath(m.group(1)).name
        if inc in files and inc not in seen:
            names += header_functions(files, inc, seen)
    return list(dict.fromkeys(names))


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


def release(ref):
    return tuple(int(n) for n in re.findall(r"\d+", str(ref)))


def plugin_ref(job):
    """Pops and returns the ref of the step that checks out the plugin's repo, or None."""
    for step in job.get("steps") or []:
        if isinstance(step, dict) and (step.get("with") or {}).get("repository") == PLUGIN_REPO:
            return step["with"].pop("ref", None)
    return None


def ci_findings(root):
    """The `ci` finding when the project has GitHub workflows but not the template's checks."""
    if not (root / ".github" / "workflows").is_dir():
        return {}
    path = root / WORKFLOW
    if not path.is_file():
        return {f"ci {WORKFLOW}": f"absent: copy {TEMPLATE.name} from the plugin's templates/"}
    want = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
    try:
        have = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        have = None
    job = copy.deepcopy(((have or {}).get("jobs") or {}).get("architecture")) if isinstance(have, dict) else None
    if not isinstance(job, dict):
        return {f"ci {WORKFLOW}": "no job architecture"}
    template_job = copy.deepcopy(want["jobs"]["architecture"])
    floor, ref = plugin_ref(template_job), plugin_ref(job)
    job.pop("runs-on", None)
    template_job.pop("runs-on", None)
    triggers = have.get("on", have.get(True))  # YAML 1.1 reads the key `on` as true
    if "pull_request" not in (triggers or {}):
        return {f"ci {WORKFLOW}": "does not run on pull_request"}
    if ref is None or release(ref) < release(floor):
        return {f"ci {WORKFLOW}": f"the plugin ref {ref} is older than the template's {floor}"}
    if job != template_job:
        return {f"ci {WORKFLOW}": "the job architecture differs from the template's"}
    return {}


def hooks_findings(root):
    """The `hooks` finding for each project Claude Code settings file that turns the hooks off."""
    found = {}
    for name in ("settings.json", "settings.local.json"):
        path = root / ".claude" / name
        try:
            settings = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(settings, dict) and (settings.get("disableAllHooks") is True or
                                           (settings.get("env") or {}).get("ESP_ARCHITECTURE_HOOKS") == "off"):
            found[f"hooks .claude/{name}"] = "turns the esp-architecture hooks off"
    return found


def find_violations(root, manifest):
    """{finding key: example detail}. Keys start with the kind: include, requires, folder, unowned, outside, ci, hooks, api, init, undeclared, absent, verb, extern, main, unused, missing."""
    comps = {c["id"]: c for c in manifest["components"]}
    rank = {l["id"]: i for i, l in enumerate(manifest["layers"])}
    where = folders(root, manifest)
    owners = owned_files(root, manifest, where)
    deps = effective_deps(manifest)
    table = header_table(manifest)
    found = {}

    for c in comps.values():
        rel = component_path(manifest, c)
        if not rel or not any(f.suffix in DEFINITION_EXT for f in sources_in(root, rel)):
            found[f"missing {c['id']}"] = f"no .c file in {rel or 'its folder'}"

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
                if key not in owners and not (f.suffix in HEADER_EXT and f.parent.name == "include"):  # that one is `undeclared`
                    found[f"unowned {key}"] = "no component owns it (an api folder holds only the headers of its api)"
    skip = tuple(rel + "/" for rel in where) + tuple(rel + "/" for rel in set(dirs) - set(where))  # those are `folder`
    for f in sorted((root / "components").rglob("*")) if (root / "components").is_dir() else []:
        key = f.relative_to(root).as_posix()
        if f.is_file() and f.suffix in SOURCE_EXT and not key.startswith(skip):
            found[f"outside {key}"] = "under components/ but in no component's or api's folder"
    found |= ci_findings(root) | hooks_findings(root)
    if "main" not in where and (root / "main").is_dir():
        for f in sources_in(root, "main"):
            found[f"unowned {f.relative_to(root).as_posix()}"] = "no component main in the manifest"
    elif "main" in where:
        for f in sources_in(root, "main"):
            if f.suffix in DEFINITION_EXT:
                for fn in definitions(f.read_text(encoding="utf-8", errors="replace")):
                    if fn != "app_main":
                        found[f"main {f.relative_to(root).as_posix()} {fn}"] = "main defines only app_main: move it into a component"

    files = header_files(root, manifest)
    driver_layers = {l["id"] for l in manifest["layers"] if l.get("drivers")}  # none flagged: no verb check on interfaces
    declared = {}
    for c in comps.values():
        rel = component_path(manifest, c)
        for i in c.get("interfaces", []):
            declared[i["header"]] = (rel, c)
        for h in sorted(f.name for f in (root / rel / "include").rglob("*") if f.suffix in HEADER_EXT) if rel and (root / rel / "include").is_dir() else []:
            if h not in {i["header"] for i in c.get("interfaces", [])}:
                found[f"undeclared {h}"] = f"{rel}/include: not in the interfaces of {c['id']}"
    for kind, e in entries(manifest):
        rel = api_path(kind, e["id"])
        names = {a["header"] for a in e.get("api", [])}
        for a in e.get("api", []):
            declared[a["header"]] = (rel, comps.get(a["implemented_by"]))
        for h in sorted(f.name for f in (root / rel / "include").rglob("*") if f.suffix in HEADER_EXT) if (root / rel / "include").is_dir() else []:
            if h not in names:
                found[f"undeclared {h}"] = f"{rel}/include: not in the api of {e['id']}"
    for h, (rel, owner) in sorted(declared.items()):
        if h not in files:
            found[f"absent {h}"] = f"declared, but no file {h} in {rel}"
            continue
        text = files[h].read_text(encoding="utf-8", errors="replace")
        prefix = h[:-2] + "_"
        driver = not table[h]["api"] and owner is not None and owner["layer"] in driver_layers
        close_header = driver and h == f"{owner['id']}_close.h"  # the one function allowed there is <id>_close
        for fn in dict.fromkeys(prototypes(text)):
            if close_header:
                if fn != f"{owner['id']}_close":
                    found[f"verb {h} {fn}"] = f"{h} holds only {owner['id']}_close"
            elif not fn.startswith(prefix):
                found[f"verb {h} {fn}"] = f"a function of {h} starts with {prefix}"
            elif driver and not DRIVER_VERB.fullmatch(fn[len(prefix):]):
                found[f"verb {h} {fn}"] = f"a driver interface has only {prefix}open, close, read, write and ioctl_<action>"
        for v in extern_variables(text):
            found[f"extern {h} {v}"] = "a public header declares no non-const extern variable"

    for c in comps.values():
        rel = component_path(manifest, c)
        code = "\n".join(clean(f.read_text(encoding="utf-8", errors="replace")) for f in sources_in(root, rel)
                         if f.suffix in DEFINITION_EXT) if rel else ""
        if not code:
            continue
        for h in c.get("uses", []):
            if h in files:
                for fn in header_functions(files, h):
                    if not re.search(r"\b" + re.escape(fn) + r"\b", code):
                        found[f"unused {c['id']} -> {fn}"] = f"{c['id']} uses {h} but never calls {fn}"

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
