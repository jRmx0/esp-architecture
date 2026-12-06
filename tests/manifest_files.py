"""Test helper: write a joined manifest dict as a manifest folder (layers.yaml, components/<id>.yaml, ...)."""
import pathlib
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "plugin" / "tools"))
import load_manifest  # noqa: E402


def write_manifest(folder, manifest):
    for path, data in load_manifest.split(manifest).items():
        p = pathlib.Path(folder) / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(yaml.safe_dump(data), encoding="utf-8")
