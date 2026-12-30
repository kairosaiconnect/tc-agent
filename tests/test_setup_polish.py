import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

from tc_agent.crm.store import add_agent, add_client, get_store, lookup_agent, lookup_client
from tc_agent.sample_cleanup import cleanup_sample
from tc_agent.setup_interview import apply_answers, normalize_email_provider, setup_complete
from tests.helpers import make_repo

ROOT = Path(__file__).resolve().parents[1]


def test_local_store_starts_empty(tmp_path: Path):
    root = make_repo(tmp_path)
    store_path = root / "crm" / "store.json"
    assert not store_path.exists()
    store = get_store(root)
    assert store.list_clients() == []
    assert store.list_agents() == []
    assert store_path.is_file()
    data = json.loads(store_path.read_text())
    assert data == {"clients": [], "agents": [], "deals": []}


def test_add_client_and_agent_then_lookup(tmp_path: Path):
    root = make_repo(tmp_path)
    missing = lookup_client("Pat Buyer", root)
    assert missing["status"] == "not_found"
    saved = add_client(
        {"Name": "Pat Buyer", "Email": "pat.buyer@example.com", "Phone": "601-555-0111"},
        root,
    )
    assert saved["saved"] is True
    found = lookup_client("Pat Buyer", root)
    assert found["status"] == "found"
    assert found["record"]["Email"] == "pat.buyer@example.com"
    add_agent({"name": "Riley Lister", "email": "riley.lister@example.com", "Brokerage": "Sample Listing"}, root)
    agent = lookup_agent("Riley Lister", root)
    assert agent["status"] == "found"
    assert agent["record"]["Brokerage"] == "Sample Listing"


def test_cli_add_client_on_empty_store(tmp_path: Path):
    root = make_repo(tmp_path)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    env["TC_AGENT_ROOT"] = str(root)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "tc_agent",
            "crm-add-client",
            "--name",
            "Pat Buyer",
            "--email",
            "pat.buyer@example.com",
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["client"]["Name"] == "Pat Buyer"
    lookup = lookup_client("Pat Buyer", root)
    assert lookup["status"] == "found"


def test_apply_setup_accepts_skipped_optional_answers(tmp_path: Path):
    root = make_repo(tmp_path)
    (root / "config" / "brokerage.yaml").write_text("setup_complete: false\nstate: mississippi\n")
    written = apply_answers(
        {
            "agent_name": "Alex Agent",
            "agent_license": "MS-1",
            "agent_phone": "601-555-0100",
            "agent_email": "alex@example.com",
            "state": "Mississippi",
            "brokerage_name": "Sample Brokerage",
            "brokerage_address": "1 Main",
            "brokerage_license": "B-1",
            "brokerage_phone": "601-555-0199",
        },
        root,
    )
    assert setup_complete(root) is True
    brokerage = yaml.safe_load(Path(written["brokerage"]).read_text())
    assert brokerage["signing_path"] == "docusign"
    assert brokerage["docusign_document_mode"] == "separate"
    assert brokerage["crm"]["provider"] == "local"
    assert brokerage["email"]["provider"] == "dry-run"
    assert brokerage["agent"]["compensation_percent"] == ""
    assert brokerage["dotloop"]["template_id"] == ""


def test_apply_setup_accepts_grouped_and_everyday_answers(tmp_path: Path):
    root = make_repo(tmp_path)
    apply_answers(
        {
            "agent": {
                "name": "Alex Agent",
                "license": "MS-1",
                "phone": "601-555-0100",
                "email": "alex@example.com",
            },
            "brokerage": {
                "name": "Sample Brokerage",
                "address": "1 Main",
                "license": "B-1",
                "phone": "601-555-0199",
            },
            "state": "Mississippi",
            "email_provider": "skip for now",
            "crm_provider": "keep them on this computer",
        },
        root,
    )
    brokerage = yaml.safe_load((root / "config" / "brokerage.yaml").read_text())
    assert brokerage["agent"]["name"] == "Alex Agent"
    assert brokerage["brokerage"]["name"] == "Sample Brokerage"
    assert brokerage["email"]["provider"] == "dry-run"
    assert brokerage["crm"]["provider"] == "local"


def test_email_choices_use_everyday_words():
    assert normalize_email_provider("skip for now") == "dry-run"
    assert normalize_email_provider("use my Gmail") == "imap"
    assert normalize_email_provider("use my email account") == "imap"
    assert normalize_email_provider("gmail") == "gmail"
    assert normalize_email_provider("gmail api") == "gmail"


def test_unrecognized_email_choice_is_rejected(tmp_path: Path):
    try:
        normalize_email_provider("carrier pigeon")
        raise AssertionError("unknown email choice should be rejected")
    except ValueError as exc:
        assert "not recognized" in str(exc).lower()
    root = make_repo(tmp_path)
    try:
        apply_answers(
            {
                "agent_name": "Alex Agent",
                "agent_license": "MS-1",
                "agent_phone": "601-555-0100",
                "agent_email": "alex@example.com",
                "state": "Mississippi",
                "brokerage_name": "Sample Brokerage",
                "brokerage_address": "1 Main",
                "brokerage_license": "B-1",
                "brokerage_phone": "601-555-0199",
                "email_provider": "carrier pigeon",
            },
            root,
        )
        raise AssertionError("apply-setup should reject an unknown email choice")
    except ValueError as exc:
        assert "not recognized" in str(exc).lower()


def test_cleanup_sample_removes_only_the_sample_folder(tmp_path: Path):
    root = make_repo(tmp_path)
    folder = root / "transactions" / "123-sample-street"
    folder.mkdir(parents=True)
    (folder / "offer.json").write_text(
        json.dumps({"property_address": "123 Sample Street", "buyer_name": "Alex Buyer"})
    )
    (folder / "checklist.md").write_text("sample")
    result = cleanup_sample(root)
    assert result["removed"] is True
    assert not folder.exists()
    again = cleanup_sample(root)
    assert again["removed"] is False


def test_cleanup_sample_refuses_a_real_looking_folder(tmp_path: Path):
    root = make_repo(tmp_path)
    folder = root / "transactions" / "123-sample-street"
    folder.mkdir(parents=True)
    (folder / "offer.json").write_text(
        json.dumps({"property_address": "123 Sample Street", "buyer_name": "Real Buyer"})
    )
    try:
        cleanup_sample(root)
        raise AssertionError("cleanup should have refused")
    except ValueError as exc:
        assert "left in place" in str(exc)
    assert folder.exists()
