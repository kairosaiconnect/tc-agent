"""Load brokerage config, package definitions, and the state form catalog."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from tc_agent.paths import config_dir, repo_root, state_packs_dir, templates_dir


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text()) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a YAML mapping")
    return data


def save_yaml(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))


def load_brokerage(root: Path | None = None) -> dict[str, Any]:
    root = root or repo_root()
    return load_yaml(config_dir(root) / "brokerage.yaml")


def load_packages(root: Path | None = None) -> dict[str, Any]:
    root = root or repo_root()
    path = config_dir(root) / "packages.yaml"
    if not path.is_file():
        path = config_dir(root) / "packages.mississippi.default.yaml"
    return load_yaml(path)


def load_pack(root: Path | None = None, state: str | None = None, side: str = "buyer") -> dict[str, Any]:
    root = root or repo_root()
    brokerage = load_brokerage(root)
    state = (state or brokerage.get("state") or "mississippi").lower()
    pack_path = state_packs_dir(root) / state / side / "pack.yaml"
    pack = load_yaml(pack_path)
    # Brokerage-private forms can be registered in config/brokerage-forms.yaml
    extra = load_yaml(config_dir(root) / "brokerage-forms.yaml")
    forms = dict(pack.get("forms") or {})
    for form_id, spec in (extra.get("forms") or {}).items():
        forms[form_id] = spec
    pack["forms"] = forms
    pack["_path"] = str(pack_path)
    return pack


def find_template(form_spec: dict[str, Any], root: Path | None = None) -> Path | None:
    root = root or repo_root()
    names = []
    if form_spec.get("template"):
        names.append(form_spec["template"])
    names.extend(form_spec.get("aliases") or [])
    folders = [
        templates_dir(root) / "buyer",
        templates_dir(root) / "listing",
        templates_dir(root) / "brokerage",
        templates_dir(root),
    ]
    for folder in folders:
        if not folder.is_dir():
            continue
        for name in names:
            candidate = folder / name
            if candidate.is_file():
                return candidate
        # Case-insensitive fallback
        lowered = {p.name.lower(): p for p in folder.glob("*.pdf")}
        for name in names:
            hit = lowered.get(name.lower())
            if hit:
                return hit
    return None


def find_map(form_spec: dict[str, Any], root: Path | None = None) -> Path | None:
    root = root or repo_root()
    rel = form_spec.get("map")
    if not rel:
        return None
    path = Path(rel)
    if path.is_file():
        return path
    candidate = root / rel
    if candidate.is_file():
        return candidate
    return None
