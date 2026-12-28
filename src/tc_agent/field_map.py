"""Load and validate field maps.

Coordinate system (documented in docs/field-maps.md):
- Units are PDF points (1/72 inch).
- Origin is the top-left corner of the page.
- Page numbers are 1-based.
- For text, date, and money fields, (x, y) is the text baseline.
- For checkboxes, (x, y) is the top-left of the box.
- Signature boxes use top-left (x, y) plus width and height.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

FIELD_TYPES = {"text", "date", "money", "checkbox", "multiline"}
SIGN_KINDS = {"signature", "initial", "date"}


@dataclass
class Field:
    name: str
    page: int
    x: float
    y: float
    type: str = "text"
    font_size: float = 9
    max_width: float = 200
    required: bool = False
    height: float = 12
    line_height: float = 11
    checkbox_size: float = 9
    source: str | None = None


@dataclass
class SignSpot:
    id: str
    role: str
    kind: str
    page: int
    x: float
    y: float
    w: float
    h: float
    required: bool = True
    when: str = "send"  # send | later
    anchor: str | None = None


@dataclass
class FieldMap:
    form_id: str
    pages: int
    page_width: float = 612
    page_height: float = 792
    origin: str = "top-left"
    units: str = "pt"
    fields: dict[str, Field] = field(default_factory=dict)
    signatures: list[SignSpot] = field(default_factory=list)
    path: Path | None = None

    def required_fields(self) -> list[Field]:
        return [f for f in self.fields.values() if f.required]


def _as_float(value: Any, default: float) -> float:
    if value is None:
        return default
    return float(value)


def load_field_map(path: Path) -> FieldMap:
    raw = yaml.safe_load(path.read_text()) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"Field map must be a mapping: {path}")
    form_id = str(raw.get("form_id") or path.stem)
    pages = int(raw.get("pages") or 1)
    fmap = FieldMap(
        form_id=form_id,
        pages=pages,
        page_width=_as_float(raw.get("page_width"), 612),
        page_height=_as_float(raw.get("page_height"), 792),
        origin=str(raw.get("origin") or "top-left"),
        units=str(raw.get("units") or "pt"),
        path=path,
    )
    if fmap.origin != "top-left" or fmap.units != "pt":
        raise ValueError(f"{path}: only origin=top-left and units=pt are supported")

    for name, spec in (raw.get("fields") or {}).items():
        if not isinstance(spec, dict):
            raise ValueError(f"{path}: field {name} must be a mapping")
        ftype = str(spec.get("type") or "text")
        if ftype not in FIELD_TYPES:
            raise ValueError(f"{path}: field {name} has unknown type {ftype}")
        fmap.fields[name] = Field(
            name=name,
            page=int(spec["page"]),
            x=float(spec["x"]),
            y=float(spec["y"]),
            type=ftype,
            font_size=_as_float(spec.get("font_size"), 9),
            max_width=_as_float(spec.get("max_width"), 200),
            required=bool(spec.get("required", False)),
            height=_as_float(spec.get("height"), 12),
            line_height=_as_float(spec.get("line_height"), 11),
            checkbox_size=_as_float(spec.get("checkbox_size"), 9),
            source=spec.get("source"),
        )

    for spec in raw.get("signatures") or []:
        kind = str(spec.get("kind") or "signature")
        if kind not in SIGN_KINDS:
            raise ValueError(f"{path}: signature {spec.get('id')} has unknown kind {kind}")
        fmap.signatures.append(
            SignSpot(
                id=str(spec["id"]),
                role=str(spec.get("role") or "signer"),
                kind=kind,
                page=int(spec["page"]),
                x=float(spec["x"]),
                y=float(spec["y"]),
                w=float(spec.get("w") or spec.get("width") or 160),
                h=float(spec.get("h") or spec.get("height") or 18),
                required=bool(spec.get("required", True)),
                when=str(spec.get("when") or "send"),
                anchor=spec.get("anchor"),
            )
        )
    return fmap


def dump_field_map(fmap: FieldMap) -> str:
    payload: dict[str, Any] = {
        "form_id": fmap.form_id,
        "pages": fmap.pages,
        "page_width": fmap.page_width,
        "page_height": fmap.page_height,
        "origin": fmap.origin,
        "units": fmap.units,
        "fields": {},
        "signatures": [],
    }
    for name, f in fmap.fields.items():
        item = {
            "page": f.page,
            "x": round(f.x, 1),
            "y": round(f.y, 1),
            "font_size": f.font_size,
            "max_width": round(f.max_width, 1),
            "type": f.type,
            "required": f.required,
        }
        if f.type == "multiline":
            item["height"] = f.height
            item["line_height"] = f.line_height
        if f.type == "checkbox":
            item["checkbox_size"] = f.checkbox_size
        if f.source:
            item["source"] = f.source
        payload["fields"][name] = item
    for s in fmap.signatures:
        payload["signatures"].append(
            {
                "id": s.id,
                "role": s.role,
                "kind": s.kind,
                "page": s.page,
                "x": round(s.x, 1),
                "y": round(s.y, 1),
                "w": round(s.w, 1),
                "h": round(s.h, 1),
                "required": s.required,
                "when": s.when,
            }
        )
    return yaml.safe_dump(payload, sort_keys=False)
