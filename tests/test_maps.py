from pathlib import Path

from tc_agent.field_map import load_field_map

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / "state-packs" / "mississippi" / "buyer" / "maps"


def test_mississippi_maps_are_coordinates_only():
    expected = {
        "f1-contract.yaml",
        "f14-counter.yaml",
        "f27-buyer-disclosure.yaml",
        "f10-dual-agency.yaml",
        "mrec-working-with-broker.yaml",
        "f8a-exclusive-buyer-agency.yaml",
        "f45-amendment.yaml",
        "f48-earnest-escrow.yaml",
        "f50a-buyer-agency-amendment.yaml",
        "blank-addendum.yaml",
    }
    found = {p.name for p in MAPS.glob("*.yaml")}
    assert expected <= found
    for path in MAPS.glob("*.yaml"):
        fmap = load_field_map(path)
        assert fmap.fields
        assert fmap.signatures
        text = path.read_text()
        # Maps must not carry form sentences.
        assert "Buyer agrees" not in text
        assert "Copyright" not in text
        for field in fmap.fields.values():
            assert 1 <= field.page <= fmap.pages
            assert 0 <= field.x <= fmap.page_width
            assert 0 <= field.y <= fmap.page_height
