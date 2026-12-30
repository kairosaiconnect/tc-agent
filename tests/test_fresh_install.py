import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from tc_agent.esign.docusign import DocuSignProvider
from tc_agent.mail.providers import DryRunSender, get_sender
from tc_agent.review import approve_checklist
from tc_agent.send import send_for_signature
from tc_agent.workflow import PrepareError, prepare_package
from tests.helpers import SAMPLE_MAP, make_flat_form, make_repo, write_map

ROOT = Path(__file__).resolve().parents[1]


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


def _write_sign_map(root: Path, signatures: list[dict]) -> None:
    mapped = dict(SAMPLE_MAP)
    mapped["signatures"] = signatures
    write_map(root / "state-packs" / "teststate" / "buyer" / "maps" / "sample-contract.yaml")
    path = root / "state-packs" / "teststate" / "buyer" / "maps" / "sample-contract.yaml"
    path.write_text(yaml.safe_dump(mapped, sort_keys=False))


def _prepare_approved(root: Path) -> Path:
    result = prepare_package(_offer(), root=root)
    folder = Path(result["folder"])
    approve_checklist(folder, "Alex Agent")
    return folder


def test_prepare_stops_when_setup_is_incomplete(tmp_path: Path):
    root = make_repo(tmp_path)
    brokerage = yaml.safe_load((root / "config" / "brokerage.yaml").read_text())
    brokerage["setup_complete"] = False
    (root / "config" / "brokerage.yaml").write_text(yaml.safe_dump(brokerage, sort_keys=False))
    with pytest.raises(PrepareError, match="Setup is not complete") as exc:
        prepare_package(_offer(), root=root)
    assert exc.value.payload["setup_complete"] is False
    assert not (root / "transactions" / "123-sample-street" / "drafts").exists()


def test_cli_missing_input_file_exits_nonzero():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    proc = subprocess.run(
        [sys.executable, "-m", "tc_agent", "prepare-offer", "does-not-exist.json"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    payload = json.loads(proc.stdout)
    assert "not found" in payload["error"].lower() or "no such file" in payload["error"].lower()


def test_send_fills_licensee_from_brokerage_setup(tmp_path: Path):
    root = make_repo(tmp_path)
    _write_sign_map(
        root,
        [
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
            },
            {
                "id": "licensee_signature",
                "role": "Licensee",
                "kind": "signature",
                "page": 1,
                "x": 90,
                "y": 660,
                "w": 200,
                "h": 18,
                "required": True,
                "when": "send",
            },
            {
                "id": "licensee_date",
                "role": "Licensee",
                "kind": "date",
                "page": 1,
                "x": 300,
                "y": 660,
                "w": 40,
                "h": 14,
                "required": True,
                "when": "send",
            },
            {
                "id": "buyer2_signature",
                "role": "Buyer2",
                "kind": "signature",
                "page": 1,
                "x": 90,
                "y": 700,
                "w": 200,
                "h": 18,
                "required": False,
                "when": "send",
            },
        ],
    )
    folder = _prepare_approved(root)
    sent = send_for_signature(
        folder,
        signers=[{"role": "Buyer", "name": "Alex Buyer", "email": "alex.buyer@example.com"}],
        provider_name="docusign",
        dry_run=True,
        root=root,
    )
    roles = [signer["role"] for signer in sent["signers"]]
    assert roles == ["Buyer", "Licensee"]
    assert sent["signers"][1]["name"] == "Alex Agent"
    assert sent["signers"][1]["email"] == "a@example.com"
    recipients = sent["result"]["request"]["recipients"]["signers"]
    assert len(recipients) == 2
    licensee_tabs = recipients[1]["tabs"]
    assert licensee_tabs["signHereTabs"]
    assert licensee_tabs["dateSignedTabs"]


def test_single_buyer_send_does_not_need_buyer2(tmp_path: Path):
    root = make_repo(tmp_path)
    _write_sign_map(
        root,
        [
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
            },
            {
                "id": "buyer2_signature",
                "role": "Buyer2",
                "kind": "signature",
                "page": 1,
                "x": 90,
                "y": 700,
                "w": 200,
                "h": 18,
                "required": False,
                "when": "send",
            },
        ],
    )
    folder = _prepare_approved(root)
    sent = send_for_signature(
        folder,
        signers=[{"role": "Buyer", "name": "Alex Buyer", "email": "alex.buyer@example.com"}],
        provider_name="docusign",
        dry_run=True,
        root=root,
    )
    assert [signer["role"] for signer in sent["signers"]] == ["Buyer"]
    recipients = sent["result"]["request"]["recipients"]["signers"]
    assert len(recipients) == 1
    assert recipients[0]["tabs"]["signHereTabs"]


def test_send_refuses_when_licensee_cannot_be_filled(tmp_path: Path):
    root = make_repo(tmp_path)
    _write_sign_map(
        root,
        [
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
            },
            {
                "id": "licensee_signature",
                "role": "Licensee",
                "kind": "signature",
                "page": 1,
                "x": 90,
                "y": 660,
                "w": 200,
                "h": 18,
                "required": True,
                "when": "send",
            },
        ],
    )
    brokerage = yaml.safe_load((root / "config" / "brokerage.yaml").read_text())
    brokerage["agent"]["email"] = ""
    (root / "config" / "brokerage.yaml").write_text(yaml.safe_dump(brokerage, sort_keys=False))
    folder = _prepare_approved(root)
    with pytest.raises(ValueError, match="Licensee"):
        send_for_signature(
            folder,
            signers=[{"role": "Buyer", "name": "Alex Buyer", "email": "alex.buyer@example.com"}],
            provider_name="docusign",
            dry_run=True,
            root=root,
        )


def test_send_refuses_missing_required_buyer(tmp_path: Path):
    root = make_repo(tmp_path)
    folder = _prepare_approved(root)
    with pytest.raises(ValueError, match="Buyer"):
        send_for_signature(
            folder,
            signers=[{"role": "Licensee", "name": "Alex Agent", "email": "a@example.com"}],
            provider_name="docusign",
            dry_run=True,
            root=root,
        )


def test_docusign_refuses_to_drop_required_signer_tabs(tmp_path: Path):
    pdf = tmp_path / "draft.pdf"
    make_flat_form(pdf)
    spots = [
        {"role": "Buyer", "kind": "signature", "page": 1, "x": 10, "y": 20, "when": "send", "required": True},
        {"role": "Licensee", "kind": "signature", "page": 1, "x": 30, "y": 40, "when": "send", "required": True},
        {"role": "Buyer2", "kind": "signature", "page": 1, "x": 50, "y": 60, "when": "send", "required": False},
    ]
    with pytest.raises(ValueError, match="Licensee"):
        DocuSignProvider().create_submission(
            title="Sample",
            documents=[{"path": str(pdf), "name": "draft.pdf", "spots": spots}],
            signers=[{"role": "Buyer", "name": "Alex Buyer", "email": "alex@example.com"}],
            dry_run=True,
        )


def test_dry_run_provider_ignores_agentmail_keys(monkeypatch):
    monkeypatch.delenv("EMAIL_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTMAIL_API_KEY", "am_test_key")
    monkeypatch.setenv("AGENTMAIL_INBOX_ID", "inbox_123")
    assert isinstance(get_sender("dry-run"), DryRunSender)
