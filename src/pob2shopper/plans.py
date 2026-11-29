from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_data_dir() -> Path:
    return project_root() / "data"


def load_manifest(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_manifests(data_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    root = data_dir or default_data_dir()
    manifests: dict[str, dict[str, Any]] = {}
    for path in sorted(root.glob("*.json")):
        data = load_manifest(path)
        source_id = data.get("pob_id")
        if source_id:
            manifests[str(source_id)] = data
    return manifests

