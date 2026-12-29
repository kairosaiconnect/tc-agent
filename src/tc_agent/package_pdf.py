"""Merge the filled drafts for one transaction into a single PDF."""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf


def draft_pdfs(folder: Path) -> list[Path]:
    package_path = folder / "package.json"
    drafts = folder / "drafts"
    if package_path.is_file():
        package = json.loads(package_path.read_text())
        paths = []
        for item in package.get("selected") or []:
            candidate = drafts / f"{item['id']}.pdf"
            if candidate.is_file():
                paths.append(candidate)
        if paths:
            return paths
    return sorted(p for p in drafts.glob("*.pdf") if p.name != "offer.json")


def merge_drafts(folder: Path, dest: Path | None = None) -> Path:
    paths = draft_pdfs(folder)
    if not paths:
        raise FileNotFoundError(f"No draft PDFs in {folder / 'drafts'}")
    dest = dest or (folder / "drafts" / "package-merged.pdf")
    merged = pymupdf.open()
    try:
        for path in paths:
            src = pymupdf.open(path)
            try:
                merged.insert_pdf(src)
            finally:
                src.close()
        dest.parent.mkdir(parents=True, exist_ok=True)
        merged.save(dest)
    finally:
        merged.close()
    return dest
