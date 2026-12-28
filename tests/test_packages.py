from pathlib import Path

import yaml

from tc_agent.packages import resolve_package

ROOT = Path(__file__).resolve().parents[1]


def _packages():
    return yaml.safe_load((ROOT / "config" / "packages.yaml").read_text())


def test_initial_offer_is_not_every_mapped_form():
    cfg = _packages()
    ids = [item["id"] for item in cfg["packages"]["initial_offer"]["forms"]]
    assert "f1-contract" in ids
    assert "f8a-exclusive-buyer-agency" not in ids
    assert "f14-counter" not in ids
    assert "f45-amendment" not in ids


def test_conditional_forms_block_until_confirmed():
    cfg = _packages()
    pending = resolve_package(cfg, "initial_offer", conditions={}, conditions_confirmed=False)
    assert pending["ready"] is False
    assert any(q["condition_key"] == "dual_agency" for q in pending["questions"])
    assert any("before 1978" in (q["question"] or "") for q in pending["questions"])

    confirmed = resolve_package(
        cfg,
        "initial_offer",
        conditions={
            "buyer_disclosure_needed": True,
            "agency_disclosure_needed": True,
            "dual_agency": False,
            "third_party_escrow": False,
            "built_before_1978": False,
        },
        conditions_confirmed=True,
    )
    assert confirmed["ready"] is True
    selected = [item["id"] for item in confirmed["selected"]]
    assert selected == ["f1-contract", "f27-buyer-disclosure", "mrec-working-with-broker"]
    skipped = {item["id"] for item in confirmed["skipped"]}
    assert "f10-dual-agency" in skipped
    assert "f48-earnest-escrow" in skipped
    assert "blank-addendum" in skipped


def test_optional_form_only_when_requested():
    cfg = _packages()
    conditions = {
        "buyer_disclosure_needed": False,
        "agency_disclosure_needed": False,
        "dual_agency": True,
        "third_party_escrow": True,
        "built_before_1978": False,
    }
    without = resolve_package(cfg, "initial_offer", conditions=conditions, conditions_confirmed=True)
    assert "blank-addendum" not in [i["id"] for i in without["selected"]]
    assert "f10-dual-agency" in [i["id"] for i in without["selected"]]
    assert "f48-earnest-escrow" in [i["id"] for i in without["selected"]]
    with_opt = resolve_package(
        cfg,
        "initial_offer",
        conditions=conditions,
        conditions_confirmed=True,
        include_optional=["blank-addendum"],
    )
    assert "blank-addendum" in [i["id"] for i in with_opt["selected"]]


def test_signup_and_counter_packages():
    cfg = _packages()
    signup = resolve_package(cfg, "buyer_agency_signup", conditions_confirmed=True)
    assert [i["id"] for i in signup["selected"]] == [
        "mrec-working-with-broker",
        "f8a-exclusive-buyer-agency",
    ]
    counter = resolve_package(cfg, "counter", conditions_confirmed=True)
    assert [i["id"] for i in counter["selected"]] == ["f14-counter"]
