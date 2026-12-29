"""Load a local .env file without overriding variables already set."""

from __future__ import annotations

import os
from pathlib import Path

from tc_agent.paths import repo_root


def load_env(root: Path | None = None) -> None:
    path = (root or repo_root()) / ".env"
    if not path.is_file():
        return
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
