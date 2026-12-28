"""Overlay values onto flat PDFs, or fill AcroForm fields when present."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf

from tc_agent.field_map import Field, FieldMap
from tc_agent.values import money, truthy


def pdf_has_acroform(path: Path) -> bool:
    doc = pymupdf.open(path)
    try:
        for page in doc:
            widgets = list(page.widgets() or [])
            if widgets:
                return True
        return False
    finally:
        doc.close()


def fill_acroform(src: Path, dest: Path, values: dict[str, Any]) -> dict[str, Any]:
    doc = pymupdf.open(src)
    filled = []
    missing = []
    try:
        names = set()
        for page in doc:
            for widget in page.widgets() or []:
                names.add(widget.field_name)
                key = widget.field_name
                if key not in values and key.lower() not in {k.lower() for k in values}:
                    continue
                raw = values.get(key)
                if raw is None:
                    for k, v in values.items():
                        if k.lower() == key.lower():
                            raw = v
                            break
                if widget.field_type == pymupdf.PDF_WIDGET_TYPE_CHECKBOX:
                    widget.field_value = bool(truthy(raw))
                else:
                    widget.field_value = "" if raw is None else str(raw)
                widget.update()
                filled.append(key)
        for key in values:
            if key not in names and key.lower() not in {n.lower() for n in names if n}:
                missing.append(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        doc.save(dest)
    finally:
        doc.close()
    return {"mode": "acroform", "filled": filled, "unmapped_values": missing}


def _fit_text(text: str, font_size: float, max_width: float) -> tuple[str, float]:
    size = font_size
    while size >= 6:
        width = pymupdf.get_text_length(text, fontname="helv", fontsize=size)
        if width <= max_width:
            return text, size
        size -= 0.5
    # Last resort: trim with ellipsis
    trimmed = text
    while trimmed and pymupdf.get_text_length(trimmed + "…", fontname="helv", fontsize=6) > max_width:
        trimmed = trimmed[:-1]
    return (trimmed + "…") if trimmed != text else text, 6


def _wrap(text: str, font_size: float, max_width: float) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        trial = current + " " + word
        if pymupdf.get_text_length(trial, fontname="helv", fontsize=font_size) <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _draw_checkbox(page: pymupdf.Page, field: Field, checked: bool) -> None:
    if not checked:
        return
    size = field.checkbox_size
    x0, y0 = field.x, field.y
    # Inset the X so it sits inside the printed box.
    pad = 1.4
    page.draw_line(
        pymupdf.Point(x0 + pad, y0 + pad),
        pymupdf.Point(x0 + size - pad, y0 + size - pad),
        color=(0, 0, 0),
        width=1.1,
    )
    page.draw_line(
        pymupdf.Point(x0 + size - pad, y0 + pad),
        pymupdf.Point(x0 + pad, y0 + size - pad),
        color=(0, 0, 0),
        width=1.1,
    )


def _format_value(field: Field, raw: Any) -> str:
    if raw is None:
        return ""
    if field.type == "money":
        return money(raw)
    if field.type == "checkbox":
        return "yes" if truthy(raw) else ""
    return str(raw)


def fill_flat_pdf(src: Path, dest: Path, fmap: FieldMap, values: dict[str, Any]) -> dict[str, Any]:
    doc = pymupdf.open(src)
    warnings: list[str] = []
    written: list[str] = []
    try:
        for name, field in fmap.fields.items():
            if name not in values:
                continue
            raw = values[name]
            if field.page < 1 or field.page > doc.page_count:
                warnings.append(f"{name}: page {field.page} is outside the PDF")
                continue
            page = doc[field.page - 1]
            if field.type == "checkbox":
                _draw_checkbox(page, field, truthy(raw))
                if truthy(raw):
                    written.append(name)
                continue
            text = _format_value(field, raw)
            if text == "":
                continue
            if field.type == "multiline":
                lines = _wrap(text, field.font_size, field.max_width)
                max_lines = max(1, int(field.height // field.line_height))
                if len(lines) > max_lines:
                    warnings.append(f"{name}: text truncated to {max_lines} lines")
                    lines = lines[:max_lines]
                for i, line in enumerate(lines):
                    page.insert_text(
                        (field.x, field.y + i * field.line_height),
                        line,
                        fontname="helv",
                        fontsize=field.font_size,
                        color=(0, 0, 0),
                    )
                written.append(name)
                continue
            fitted, size = _fit_text(text, field.font_size, field.max_width)
            if fitted != text:
                warnings.append(f"{name}: text shortened to fit the blank")
            elif size < field.font_size:
                warnings.append(f"{name}: font reduced to {size:g}pt to fit the blank")
            page.insert_text(
                (field.x, field.y),
                fitted,
                fontname="helv",
                fontsize=size,
                color=(0, 0, 0),
            )
            written.append(name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        doc.save(dest)
    finally:
        doc.close()
    return {"mode": "overlay", "written": written, "warnings": warnings}


def fill_pdf(
    src: Path,
    dest: Path,
    values: dict[str, Any],
    fmap: FieldMap | None = None,
) -> dict[str, Any]:
    """Fill AcroForm fields when the PDF has them; otherwise overlay via the field map."""
    if pdf_has_acroform(src):
        return fill_acroform(src, dest, values)
    if fmap is None:
        raise ValueError(f"{src.name} is a flat PDF and needs a field map")
    return fill_flat_pdf(src, dest, fmap, values)
