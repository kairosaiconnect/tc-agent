from pathlib import Path

import pymupdf

from tc_agent.field_map import load_field_map
from tc_agent.filler import _fit_text, fill_pdf
from tc_agent.offer import build_context, joined_party_names, values_for_form

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / "state-packs" / "mississippi" / "buyer" / "maps"

# Forms whose buyer line is a single blank. F27 has a separate co-buyer blank.
SINGLE_BUYER_LINES = {
    "f1-contract": ("buyer_name", "vesting_names"),
    "f14-counter": ("buyer_name",),
    "f10-dual-agency": ("buyer_name",),
    "f8a-exclusive-buyer-agency": ("buyer_name",),
    "f48-earnest-escrow": ("buyer_name",),
    "f50a-buyer-agency-amendment": ("buyer_name",),
    "blank-addendum": ("buyer_name",),
}

PRINT_FIELDS = {
    "f10-dual-agency": {"buyer_print": "Alex Buyer"},
    "f8a-exclusive-buyer-agency": {"buyer_print": "Alex Buyer", "buyer_print_2": "Jordan Buyer"},
    "f48-earnest-escrow": {"buyer_print": "Alex Buyer"},
    "f50a-buyer-agency-amendment": {"buyer_print": "Alex Buyer", "buyer_print_2": "Jordan Buyer"},
}

LONG_BUYER = "Alexandra Marie Buyer-Worthington"
LONG_COBUYER = "Jordan Christopher Buyer-Worthington"


def _ctx(**extra):
    offer = {
        "buyer_name": "Alex Buyer",
        "buyer_name_2": "Jordan Buyer",
        "property_address": "123 Sample Street",
        "city": "Jackson",
        "zip": "39201",
        "county": "Hinds",
        "purchase_price": 250000,
        "closing_date": "2026-03-15",
        "offer_date": "2026-02-01",
    }
    offer.update(extra)
    return build_context(offer, {})


def test_joined_party_names_includes_cobuyer():
    assert joined_party_names("Alex Buyer", "Jordan Buyer") == "Alex Buyer and Jordan Buyer"
    assert joined_party_names("Alex Buyer", "") == "Alex Buyer"
    assert joined_party_names("Alex Buyer", "Alex Buyer") == "Alex Buyer"


def test_single_buyer_lines_include_cobuyer_and_print_names_stay_per_signer():
    ctx = _ctx()
    combined = "Alex Buyer and Jordan Buyer"
    for form_id, fields in SINGLE_BUYER_LINES.items():
        values = values_for_form(form_id, ctx)
        for field in fields:
            assert values[field] == combined, f"{form_id}.{field}"
        for field, expected in PRINT_FIELDS.get(form_id, {}).items():
            assert values[field] == expected, f"{form_id}.{field}"

    disclosure = values_for_form("f27-buyer-disclosure", ctx)
    assert disclosure["buyer_name"] == "Alex Buyer"
    assert disclosure["buyer_name_2"] == "Jordan Buyer"

    alone = values_for_form("f1-contract", _ctx(buyer_name_2=""))
    assert alone["buyer_name"] == "Alex Buyer"
    assert alone["vesting_names"] == "Alex Buyer"


def test_explicit_vesting_names_are_kept():
    values = values_for_form("f1-contract", _ctx(vesting_names="Alex Buyer, as joint tenant"))
    assert values["vesting_names"] == "Alex Buyer, as joint tenant"
    assert values["buyer_name"] == "Alex Buyer and Jordan Buyer"


def test_long_combined_names_fit_each_single_buyer_line():
    combined = joined_party_names(LONG_BUYER, LONG_COBUYER)
    for form_id, fields in SINGLE_BUYER_LINES.items():
        fmap = load_field_map(MAPS / f"{form_id}.yaml")
        for field_name in fields:
            field = fmap.fields[field_name]
            fitted, size = _fit_text(combined, field.font_size, field.max_width)
            assert fitted == combined, f"{form_id}.{field_name} truncated at {size}pt"
            assert size >= 6
            assert pymupdf.get_text_length(fitted, fontname="helv", fontsize=size) <= field.max_width


def test_long_combined_name_is_written_in_full(tmp_path: Path):
    combined = joined_party_names(LONG_BUYER, LONG_COBUYER)
    fmap = load_field_map(MAPS / "f48-earnest-escrow.yaml")
    field = fmap.fields["buyer_name"]
    src = tmp_path / "blank.pdf"
    dest = tmp_path / "filled.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.draw_line(pymupdf.Point(field.x, field.y + 2), pymupdf.Point(field.x + field.max_width, field.y + 2))
    doc.save(src)
    doc.close()

    report = fill_pdf(src, dest, {"buyer_name": combined}, fmap)
    assert not any("shortened" in warning for warning in report["warnings"])
    filled = pymupdf.open(dest)
    text = filled[0].get_text("text")
    filled.close()
    assert LONG_BUYER in text
    assert LONG_COBUYER in text
    assert "and" in text
