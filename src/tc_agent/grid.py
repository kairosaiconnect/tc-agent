"""Render a PDF page with a coordinate grid so a field map can be built by eye."""

from __future__ import annotations

from pathlib import Path

import pymupdf


def render_grid(
    pdf_path: Path,
    page_number: int,
    dest: Path,
    step: int = 36,
    zoom: float = 2.0,
) -> Path:
    doc = pymupdf.open(pdf_path)
    try:
        if page_number < 1 or page_number > doc.page_count:
            raise ValueError(f"Page {page_number} is outside 1..{doc.page_count}")
        page = doc[page_number - 1]
        # Draw on a copy so the source PDF is never modified.
        overlay = pymupdf.open()
        overlay.insert_pdf(doc, from_page=page_number - 1, to_page=page_number - 1)
        grid_page = overlay[0]
        width, height = grid_page.rect.width, grid_page.rect.height
        red = (0.85, 0.15, 0.15)
        blue = (0.15, 0.25, 0.75)
        x = 0
        while x <= width:
            grid_page.draw_line(pymupdf.Point(x, 0), pymupdf.Point(x, height), color=red, width=0.3)
            grid_page.insert_text((x + 1, 8), str(int(x)), fontsize=6, color=red, fontname="helv")
            x += step
        y = 0
        while y <= height:
            grid_page.draw_line(pymupdf.Point(0, y), pymupdf.Point(width, y), color=blue, width=0.3)
            grid_page.insert_text((2, y + 7), str(int(y)), fontsize=6, color=blue, fontname="helv")
            y += step
        grid_page.insert_text(
            (width - 210, height - 8),
            "origin top-left, units PDF points",
            fontsize=7,
            color=(0.2, 0.2, 0.2),
            fontname="helv",
        )
        pix = grid_page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        dest.parent.mkdir(parents=True, exist_ok=True)
        pix.save(dest)
        overlay.close()
        return dest
    finally:
        doc.close()


def render_page(pdf_path: Path, page_number: int, dest: Path, zoom: float = 1.7) -> Path:
    doc = pymupdf.open(pdf_path)
    try:
        page = doc[page_number - 1]
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        dest.parent.mkdir(parents=True, exist_ok=True)
        pix.save(dest)
        return dest
    finally:
        doc.close()
