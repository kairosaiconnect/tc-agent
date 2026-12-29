import json
from pathlib import Path

import pytest

from tc_agent.review import approve_checklist, require_approval
from tc_agent.send import send_for_signature
from tc_agent.workflow import PrepareError, prepare_package
from tests.helpers import make_repo


def _offer(**extra):
    data = {
        "step": "initial_offer",
        "property_address": "123 Sample Street",
        "buyer_name": "Alex Buyer",
        "purchase_price": 250000,
        "conditions_confirmed": True,
        "conditions": {"dual_agency": False},
        "form_values": {
            "sample-contract": {
                "buyer_name": "Alex Buyer",
                "purchase_price": "250,000",
                "cash": False,
            }
        },
    }
    data.update(extra)
    return data


def test_prepare_blocks_unconfirmed_conditions(tmp_path: Path):
    root = make_repo(tmp_path)
    with pytest.raises(PrepareError) as exc:
        prepare_package(_offer(conditions_confirmed=False, conditions={}), root=root)
    assert exc.value.payload["questions"]


def test_prepare_writes_draft_and_checklist(tmp_path: Path):
    root = make_repo(tmp_path)
    result = prepare_package(_offer(), root=root)
    folder = Path(result["folder"])
    assert (folder / "drafts" / "sample-contract.pdf").is_file()
    assert (folder / "checklist.md").is_file()
    checklist = json.loads((folder / "checklist.json").read_text())
    assert checklist["status"] == "awaiting_agent_approval"
    assert checklist["missing_required"] == []
    assert any(spot["kind"] == "signature" for spot in checklist["forms"][0]["signature_spots"])


def test_send_requires_approval(tmp_path: Path):
    root = make_repo(tmp_path)
    result = prepare_package(_offer(), root=root)
    folder = Path(result["folder"])
    with pytest.raises(PermissionError):
        require_approval(folder)
    with pytest.raises(PermissionError):
        send_for_signature(
            folder,
            signers=[{"role": "Buyer", "name": "Alex Buyer", "email": "alex@example.com"}],
            provider_name="docusign",
            dry_run=True,
            root=root,
        )
    approve_checklist(folder, "Alex Agent")
    sent = send_for_signature(
        folder,
        signers=[{"role": "Buyer", "name": "Alex Buyer", "email": "alex.buyer@example.com"}],
        provider_name="docusign",
        dry_run=True,
        root=root,
    )
    assert sent["dry_run"] is True
    tabs = sent["result"]["request"]["recipients"]["signers"][0]["tabs"]
    assert tabs["signHereTabs"]
