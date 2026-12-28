from pathlib import Path

import pymupdf

from tc_agent.field_map import load_field_map
from tc_agent.filler import fill_pdf, pdf_has_acroform
from tc_agent.grid import render_grid
from tests.helpers import make_acroform, make_flat_form, write_map


def test_overlay_places_text_on_the_blank(tmp_path: Path):
    src = tmp_path / "blank.pdf"
    dest = tmp_path / "filled.pdf"
    map_path = tmp_path / "map.yaml"
    make_flat_form(src)
    write_map(map_path)
    fmap = load_field_map(map_path)
    report = fill_pdf(
        src,
        dest,
        {"buyer_name": "Alex Buyer", "purchase_price": 250000, "cash": True},
        fmap,
    )
    assert report["mode"] == "overlay"
    doc = pymupdf.open(dest)
    words = doc[0].get_text("words")
    doc.close()
    buyer = [w for w in words if w[4] == "Alex"]
    assert buyer, "buyer name was not written"
    # Baseline is y=140; the word box should sit just above the underline at y=142.
    assert 125 < buyer[0][1] < 142
    assert 100 < buyer[0][0] < 120
    price = [w for w in words if w[4] == "250,000"]
    assert price


def test_acroform_fill(tmp_path: Path):
    src = tmp_path / "acro.pdf"
    dest = tmp_path / "acro-filled.pdf"
    make_acroform(src)
    assert pdf_has_acroform(src)
    report = fill_pdf(src, dest, {"buyer_name": "Alex Buyer"})
    assert report["mode"] == "acroform"
    doc = pymupdf.open(dest)
    values = [w.field_value for w in doc[0].widgets()]
    doc.close()
    assert "Alex Buyer" in values


def test_grid_renders(tmp_path: Path):
    src = tmp_path / "blank.pdf"
    make_flat_form(src)
    out = render_grid(src, 1, tmp_path / "grid.png")
    assert out.is_file()
    assert out.stat().st_size > 1000
