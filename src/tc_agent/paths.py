"""Locate the repo root and standard folders."""

from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    env = os.environ.get("TC_AGENT_ROOT")
    if env:
        return Path(env).resolve()
    here = Path(__file__).resolve()
    # src/tc_agent/paths.py -> repo root
    candidate = here.parents[2]
    if (candidate / "config").is_dir() or (candidate / "SKILL.md").is_file():
        return candidate
    return Path.cwd().resolve()


def config_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / "config"


def templates_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / "templates"


def transactions_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / "transactions"


def state_packs_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / "state-packs"
