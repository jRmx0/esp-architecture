"""Validate a project's brief: .espstack/architecture/brief/ (what the project builds).

usage: python validate_brief.py [--project DIR]
Exit 0 when the brief is well formed, 1 with one error per line otherwise.

  world.yaml          plugin/schema/world.schema.json, then cross-references
  brief.md            sections Purpose, Scenarios, Out of scope, Glossary; scenarios "### SC-nn Title"
  requirements.md     tables "| ID | Title | Requirement |", IDs F-REQ-nnn or NF-REQ-nnn, each once
  open-questions.md   optional; each "## <question>" has the lines "- Asked by:" and "- Blocks:"
"""
import argparse
import json
import pathlib
import re
import sys

import jsonschema
import yaml

SCHEMA = pathlib.Path(__file__).resolve().parent.parent / "schema" / "world.schema.json"
SECTIONS = ("Purpose", "Scenarios", "Out of scope", "Glossary")
REQ_ROW = re.compile(r"^[ \t]*\|[ \t]*((?:NF|F)-REQ-[0-9]{3})[ \t]*\|", re.M)


def schema_errors(world):
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    return [f"{'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}"
            for e in jsonschema.Draft202012Validator(schema).iter_errors(world)]


def world_errors(world):
    errors = schema_errors(world)
    if errors:
        return errors  # cross-reference checks assume the shape is right
    ctx, hw = world.get("context", {}), world.get("hardware", {})
    actors = [a["id"] for a in ctx.get("actors", [])]
    buses = [b["id"] for b in hw.get("buses", [])]
    devices = [d["id"] for d in hw.get("devices", [])]
    ifaces = [i["id"] for i in world.get("interfaces", [])]
    seen = {"system"}
    for kind, ids in (("actor", actors), ("bus", buses), ("device", devices), ("interface", ifaces)):
        for i in ids:
            if i in seen:
                errors.append(f"{kind} {i}: id used twice (or 'system', which is reserved)")
            seen.add(i)
    for d in hw.get("devices", []):
        for b in [d["bus"]] if isinstance(d["bus"], str) else d["bus"]:
            if b not in buses:
                errors.append(f"device {d['id']}: bus {b} is not declared")
    for f in ctx.get("flows", []):
        for e in {f["from"], f["to"]} - {"system"}:
            if e not in actors:
                errors.append(f"flow {f['from']} -> {f['to']}: {e} is not an actor")
    for i in world.get("interfaces", []):
        for e in i.get("between", []):
            if e not in actors and e not in devices:
                errors.append(f"interface {i['id']}: {e} is not an actor or device")
    if hw and not hw.get("open") and not devices:
        errors.append("hardware: no devices; set open: true while the hardware is not chosen")
    return errors


def section(text, name):
    m = re.search(rf"^##[ \t]+{re.escape(name)}[ \t]*\n(.*?)(?=^##[ \t]|\Z)", text, re.M | re.S)
    return m.group(1) if m else None


def brief_errors(text):
    errors = [f"brief.md: missing section ## {s}" for s in SECTIONS if section(text, s) is None]
    ids = re.findall(r"^###[ \t]+(SC-[0-9]{2})\b", section(text, "Scenarios") or "", re.M)
    errors += [f"brief.md: {i} used twice" for i in sorted(set(ids)) if ids.count(i) > 1]
    return errors


def requirement_errors(text):
    ids = REQ_ROW.findall(text)
    errors = [f"requirements.md: {i} used twice" for i in sorted(set(ids)) if ids.count(i) > 1]
    return errors or ([] if ids else ["requirements.md: no requirement rows"])


def question_errors(text):
    errors = []
    for m in re.finditer(r"^##[ \t]+(.+?)[ \t]*\n(.*?)(?=^##[ \t]|\Z)", text, re.M | re.S):
        for field in ("Asked by", "Blocks"):
            if not re.search(rf"^-[ \t]+{field}:[ \t]*\S", m.group(2), re.M):
                errors.append(f"open-questions.md: '{m.group(1)}' has no '- {field}:' line")
    return errors


def check(root):
    brief = root / ".espstack/architecture" / "brief"
    errors = []
    for name in ("world.yaml", "brief.md", "requirements.md"):
        if not (brief / name).is_file():
            errors.append(f"{name}: missing")
    if errors:
        return errors
    try:
        world = yaml.safe_load((brief / "world.yaml").read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        return [f"world.yaml: {e}"]
    errors += [f"world.yaml: {e}" for e in world_errors(world)]
    errors += brief_errors((brief / "brief.md").read_text(encoding="utf-8"))
    errors += requirement_errors((brief / "requirements.md").read_text(encoding="utf-8"))
    questions = brief / "open-questions.md"
    if questions.is_file():
        errors += question_errors(questions.read_text(encoding="utf-8"))
    return errors


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=".")
    errors = check(pathlib.Path(ap.parse_args(argv[1:]).project).resolve())
    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
