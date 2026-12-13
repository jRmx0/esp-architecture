"""Load an .espstack/architecture/manifest/ folder: one schema per file kind, joined into one manifest dict.

Files: layers.yaml, subsystems.yaml, features.yaml, aspects.yaml (optional), concurrency.yaml (optional) and
components/<id>.yaml, one per component, named by its id. Each file has `version: 1`.
The joined dict has the keys version, allow_sideways, layers, subsystems, features, core, aspects, tasks, isrs and
components; the generators and checks read only that.
"""
import json
import pathlib

import jsonschema
import yaml

SCHEMAS = pathlib.Path(__file__).resolve().parent.parent / "schema"
FILES = {"layers": "layers.yaml", "subsystems": "subsystems.yaml", "features": "features.yaml",
         "aspects": "aspects.yaml", "concurrency": "concurrency.yaml"}
REQUIRED = ("layers", "subsystems", "features")


def manifest_dir(root):
    return pathlib.Path(root) / ".espstack/architecture" / "manifest"


def schema_of(kind):
    return json.loads((SCHEMAS / f"{kind}.schema.json").read_text(encoding="utf-8"))


def file_errors(kind, data, where):
    return [f"{where}: {'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}"
            for e in jsonschema.Draft202012Validator(schema_of(kind)).iter_errors(data)]


def split(m):
    """{file path relative to the manifest folder: that file's content} for a joined manifest dict."""
    v = {"version": m.get("version", 1)}
    out = {"layers.yaml": {**v, **{k: m[k] for k in ("allow_sideways", "layers") if k in m}},
           "subsystems.yaml": {**v, "subsystems": m.get("subsystems", [])},
           "features.yaml": {**v, **{k: m[k] for k in ("features", "core") if k in m}}}
    if "aspects" in m:
        out["aspects.yaml"] = {**v, "aspects": m["aspects"]}
    if "tasks" in m or "isrs" in m:
        out["concurrency.yaml"] = {**v, **{k: m[k] for k in ("tasks", "isrs") if k in m}}
    for c in m.get("components", []):
        out[f"components/{c.get('id')}.yaml"] = {**v, **c}
    return out


def kind_of(path):
    return "component" if path.startswith("components/") else path[:-len(".yaml")]


def schema_errors(m):
    """Schema errors of a joined manifest, checked file by file as split() lays them out."""
    return [e for path, data in split(m).items() for e in file_errors(kind_of(path), data, path)]


def join(files):
    """A joined manifest dict from {relative path: content}."""
    m = {"version": 1}
    for path, data in files.items():
        if not isinstance(data, dict):
            continue
        body = {k: v for k, v in data.items() if k != "version"}
        if path.startswith("components/"):
            m.setdefault("components", []).append(body)
        else:
            m.update(body)
    m.setdefault("subsystems", [])
    m.setdefault("components", [])
    return m


def load(folder):
    """(joined manifest, errors). Errors: unreadable or stray files, a missing required file, a schema error in
    a file, a component file whose name is not its id. The manifest is partial when there are errors."""
    folder = pathlib.Path(folder)
    errors, files = [], {}
    if not folder.is_dir():
        return {}, [f"{folder}: not a manifest folder (layers.yaml, subsystems.yaml, components/<id>.yaml)"]
    paths = {name: folder / name for name in FILES.values()}
    paths.update({f"components/{p.name}": p for p in sorted((folder / "components").glob("*"))
                  if (folder / "components").is_dir()})
    for name in FILES.values():
        if not paths[name].is_file() and name.split(".")[0] in REQUIRED:
            errors.append(f"{name}: missing")
    for p in folder.iterdir():
        if p.name not in FILES.values() and p.name != "components":
            errors.append(f"{p.name}: not a manifest file")
    for name, p in paths.items():
        if not p.is_file():
            continue
        if p.suffix != ".yaml":
            errors.append(f"{name}: not a manifest file (components are <id>.yaml)")
            continue
        try:
            files[name] = yaml.safe_load(p.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as e:
            errors.append(f"{name}: {e}")
            continue
        if not isinstance(files[name], dict):
            errors.append(f"{name}: not a mapping")
            del files[name]
            continue
        errors += file_errors(kind_of(name), files[name], name)
        if name.startswith("components/") and files[name].get("id") != p.stem:
            errors.append(f"{name}: the file name must be the component's id ({files[name].get('id')})")
    return join(files), errors
