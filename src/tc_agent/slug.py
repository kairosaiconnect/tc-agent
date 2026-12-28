"""Filesystem-safe transaction folder names."""

from __future__ import annotations

import re


def address_slug(address: str) -> str:
    text = (address or "").strip().lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = text.strip("-")
    return text or "untitled-property"
