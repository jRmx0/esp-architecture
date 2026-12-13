"""Check that an ESP-IDF project's requirements trace through its manifest.

usage: python check_records.py [--project DIR]

Reads the manifest folder <project>/.espstack/architecture/manifest/ and .espstack/architecture/brief/requirements.md.
Exit 0 when every functional requirement is in a feature or core group and every requirement ID that the
manifest cites exists; 1 with one error per line otherwise; 2 on bad usage. The validator already refuses a
requirement in two groups. A non-functional requirement is a quality across the firmware, so it needs no group.

  requirements.md   tables "| ID | Title | Requirement |", one row per requirement,
                    its first cell the ID: F-REQ-nnn (functional) or NF-REQ-nnn (non-functional)
"""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from validate_manifest import load, load_world, validate  # noqa: E402

REQ_ID = r"(?:NF|F)-REQ-[0-9]{3}"


def requirement_ids(path):
    """[REQ ids] of table rows whose first cell is the ID, in order, duplicates kept for the caller."""
    if not path.is_file():
        return []
    return re.findall(rf"^[ \t]*\|[ \t]*({REQ_ID})[ \t]*\|", path.read_text(encoding="utf-8"), re.M)


def check(root, manifest):
    """Return a list of error strings; empty means every functional requirement traces to its feature or core group."""
    req_list = requirement_ids(root / ".espstack/architecture" / "brief" / "requirements.md")
    reqs = set(req_list)
    errors = [f"requirements.md: {r} used twice" for r in sorted(reqs) if req_list.count(r) > 1]
    grouped = set()
    for kind, name in (("features", "feature"), ("core", "core")):
        for item in manifest.get(kind, []):
            for r in item.get("requirements", []):
                grouped.add(r)
                if r not in reqs:
                    errors.append(f"{name} {item['id']}: {r} is not in requirements.md")
    for item in manifest.get("components", []):
        errors += [f"component {item['id']}: {r} is not in requirements.md"
                   for r in item.get("requirements", []) if r not in reqs]
    errors += [f"requirements.md: {r} is in no feature or core group" for r in sorted(reqs - grouped)
               if r.startswith("F-")]
    return errors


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
    errors = check(root, manifest)
    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
