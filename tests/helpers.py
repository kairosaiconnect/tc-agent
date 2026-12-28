"""Synthetic PDFs and a throwaway repo root. No copyrighted forms."""

from __future__ import annotations

import shutil
from pathlib import Path

import pymupdf
import yaml

REPO = Path(__file__).resolve().parents[1]


def make_flat_form(path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((54, 80), "SAMPLE PURCHASE FORM", fontsize=14, fontname="helv")
    page.insert_text((54, 140), "Buyer:", fontsize=10, fontname="helv")
    page.draw_line(pymupdf.Point(100, 142), pymupdf.Point(400, 142), width=0.6)
    page.insert_text((54, 170), "Price:", fontsize=10, fontname="helv")
    page.draw_line(pymupdf.Point(100, 172), pymupdf.Point(220, 172), width=0.6)
    page.draw_rect(pymupdf.Rect(54, 200, 64, 210), width=0.8)
    page.insert_text((70, 209), "Cash", fontsize=10, fontname="helv")
    page.draw_line(pymupdf.Point(90, 640), pymupdf.Point(300, 640), width=0.6)
    page.insert_text((54, 652), "Buyer signature", fontsize=9, fontname="helv")
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    doc.close()


def make_acroform(path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    widget = pymupdf.Widget()
    widget.field_name = "buyer_name"
    widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
    widget.rect = pymupdf.Rect(72, 72, 300, 96)
    widget.field_value = ""
    page.add_widget(widget)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    doc.close()


SAMPLE_MAP = {
    "form_id": "sample-contract",
    "pages": 1,
    "page_width": 612,
    "page_height": 792,
    "origin": "top-left",
    "units": "pt",
    "fields": {
        "buyer_name": {
            "page": 1,
            "x": 104,
            "y": 140,
            "font_size": 10,
            "max_width": 280,
            "type": "text",
            "required": True,
        },
        "purchase_price": {
            "page": 1,
            "x": 104,
            "y": 170,
            "font_size": 10,
            "max_width": 110,
            "type": "money",
            "required": True,
        },
        "cash": {
            "page": 1,
            "x": 54,
            "y": 200,
            "type": "checkbox",
            "checkbox_size": 10,
            "required": False,
        },
    },
    "signatures": [
        {
            "id": "buyer_signature",
            "role": "Buyer",
            "kind": "signature",
            "page": 1,
            "x": 90,
            "y": 622,
            "w": 200,
            "h": 18,
            "required": True,
            "when": "send",
        }
    ],
}


def write_map(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(SAMPLE_MAP, sort_keys=False))


def make_repo(tmp: Path) -> Path:
    """Minimal repo that uses the synthetic form for every package step."""
    root = tmp / "repo"
    for folder in (
        "config",
        "templates/buyer",
        "templates/listing",
        "templates/brokerage",
        "transactions",
        "state-packs/teststate/buyer/maps",
    ):
        (root / folder).mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO / "config" / "packages.mississippi.default.yaml", root / "config" / "packages.yaml")
    (root / "config" / "brokerage.yaml").write_text(
        yaml.safe_dump(
            {
                "setup_complete": True,
                "state": "teststate",
                "agent": {"name": "Alex Agent", "license": "1", "phone": "555", "email": "a@example.com"},
                "brokerage": {"name": "Sample Brokerage", "address": "1 Main", "license": "B", "phone": "555"},
                "signature_platform": "docuseal",
            },
            sort_keys=False,
        )
    )
    (root / "config" / "brokerage-forms.yaml").write_text("forms: {}\n")
    (root / "BROKERAGE_RULES.md").write_text("# Brokerage rules\n")
    (root / "SKILL.md").write_text("# skill\n")
    make_flat_form(root / "templates" / "buyer" / "sample-contract.pdf")
    write_map(root / "state-packs" / "teststate" / "buyer" / "maps" / "sample-contract.yaml")
    pack = {
        "state": "teststate",
        "side": "buyer",
        "forms": {
            "sample-contract": {
                "template": "sample-contract.pdf",
                "map": "state-packs/teststate/buyer/maps/sample-contract.yaml",
            }
        },
    }
    (root / "state-packs" / "teststate" / "buyer" / "pack.yaml").write_text(yaml.safe_dump(pack, sort_keys=False))
    # Point the initial offer at the synthetic form only, so tests do not need MS blanks.
    packages = {
        "packages": {
            "initial_offer": {
                "label": "Initial offer",
                "forms": [
                    {"id": "sample-contract", "requirement": "required"},
                    {
                        "id": "sample-dual",
                        "requirement": "conditional",
                        "condition_key": "dual_agency",
                        "condition": "Dual agency",
                    },
                    {"id": "sample-addendum", "requirement": "optional"},
                ],
            }
        }
    }
    (root / "config" / "packages.yaml").write_text(yaml.safe_dump(packages, sort_keys=False))
    return root
