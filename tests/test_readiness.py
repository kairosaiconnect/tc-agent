import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

from tc_agent.crm.local import LocalStore
from tc_agent.crm.notion import NotionStore
from tc_agent.crm.store import get_store
from tc_agent.envfile import load_env
from tc_agent.readiness import readiness_report
from tc_agent.setup_interview import apply_answers, normalize_crm_provider, normalize_email_provider
from tests.helpers import make_repo

ROOT = Path(__file__).resolve().parents[1]
SECRET = "super-secret-token-value-do-not-print"


def _ready_brokerage(root: Path, **extra) -> None:
    data = yaml.safe_load((root / "config" / "brokerage.yaml").read_text())
    data.update(
        {
            "setup_complete": True,
            "crm": {"provider": extra.pop("crm_provider", "local"), "local_path": "crm/store.json"},
            "email": {"provider": extra.pop("email_provider", "dry-run")},
        }
    )
    data.update(extra)
    (root / "config" / "brokerage.yaml").write_text(yaml.safe_dump(data, sort_keys=False))


def test_blank_crm_provider_uses_brokerage_yaml(tmp_path: Path, monkeypatch):
    root = make_repo(tmp_path)
    _ready_brokerage(root, crm_provider="notion")
    monkeypatch.delenv("CRM_PROVIDER", raising=False)
    assert isinstance(get_store(root), NotionStore)
    monkeypatch.setenv("CRM_PROVIDER", "")
    assert isinstance(get_store(root), NotionStore)
    monkeypatch.setenv("CRM_PROVIDER", "local")
    assert isinstance(get_store(root), LocalStore)


def test_copied_env_example_does_not_override_interview_crm(tmp_path: Path, monkeypatch):
    root = make_repo(tmp_path)
    example = (ROOT / ".env.example").read_text()
    (root / ".env").write_text(example)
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
            "crm_provider": "Notion",
            "email_provider": "imap",
        },
        root,
    )
    for key in ("CRM_PROVIDER", "EMAIL_PROVIDER"):
        monkeypatch.delenv(key, raising=False)
    load_env(root)
    assert os.environ.get("CRM_PROVIDER", "") == ""
    assert os.environ.get("EMAIL_PROVIDER", "") == ""
    assert isinstance(get_store(root), NotionStore)
    report = readiness_report(root)
    assert report["crm"]["provider"] == "notion"
    assert report["email"]["provider"] == "imap"


def test_readiness_reports_missing_setup_forms_and_credentials(tmp_path: Path, monkeypatch):
    root = make_repo(tmp_path)
    brokerage = yaml.safe_load((root / "config" / "brokerage.yaml").read_text())
    brokerage["setup_complete"] = False
    brokerage["agent"]["name"] = ""
    brokerage["crm"] = {"provider": "notion"}
    brokerage["email"] = {"provider": "imap"}
    brokerage["signing_path"] = "docusign"
    (root / "config" / "brokerage.yaml").write_text(yaml.safe_dump(brokerage, sort_keys=False))
    (root / "templates" / "buyer" / "sample-contract.pdf").unlink()
    monkeypatch.setenv("NOTION_TOKEN", SECRET)
    monkeypatch.delenv("NOTION_CLIENTS_DATABASE_ID", raising=False)
    monkeypatch.delenv("DOCUSIGN_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("DOCUSIGN_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("IMAP_PASSWORD", raising=False)
    report = readiness_report(root)
    dumped = json.dumps(report)
    assert SECRET not in dumped
    assert report["setup_complete"] is False
    assert report["ready"] is False
    assert report["practice_ready"] is False
    assert report["sent_anything"] is False
    assert "setup_complete" in report["setup"]["missing"]
    assert "agent.name" in report["setup"]["missing"]
    assert "sample-contract" in report["forms"]["missing_required"]
    assert "NOTION_CLIENTS_DATABASE_ID" in report["crm"]["missing"]
    assert "NOTION_TOKEN" not in report["crm"]["missing"]
    assert "DOCUSIGN_ACCOUNT_ID" in report["signing"]["docusign"]["missing"]
    assert "IMAP_PASSWORD" in report["email"]["missing"]
    assert SECRET not in dumped


def test_readiness_practice_ready_without_live_keys(tmp_path: Path, monkeypatch):
    root = make_repo(tmp_path)
    _ready_brokerage(root)
    monkeypatch.delenv("DOCUSIGN_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("DOCUSIGN_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("DOCUSIGN_INTEGRATION_KEY", raising=False)
    report = readiness_report(root)
    assert report["practice_ready"] is True
    assert report["ready"] is False
    assert report["email"]["credentials_present"] is True
    assert report["crm"]["credentials_present"] is True
    assert report["signing"]["docusign"]["credentials_present"] is False
    assert report["sent_anything"] is False


def test_readiness_never_sends_or_calls_network(tmp_path: Path, monkeypatch):
    root = make_repo(tmp_path)
    _ready_brokerage(root, email_provider="imap", crm_provider="notion")
    monkeypatch.setenv("IMAP_HOST", "imap.example.com")
    monkeypatch.setenv("IMAP_USER", "agent@example.com")
    monkeypatch.setenv("IMAP_PASSWORD", SECRET)
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_USER", "agent@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", SECRET)
    monkeypatch.setenv("NOTION_TOKEN", SECRET)
    monkeypatch.setenv("NOTION_CLIENTS_DATABASE_ID", "clients")
    monkeypatch.setenv("NOTION_AGENTS_DATABASE_ID", "agents")
    monkeypatch.setenv("NOTION_DEALS_DATABASE_ID", "deals")
    monkeypatch.setenv("DOCUSIGN_ACCOUNT_ID", "acct")
    monkeypatch.setenv("DOCUSIGN_ACCESS_TOKEN", SECRET)

    def boom(*_args, **_kwargs):
        raise AssertionError("readiness must not send or call the network")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    monkeypatch.setattr("tc_agent.esign.base.http_json", boom)
    monkeypatch.setattr("tc_agent.mail.providers.http_json", boom)
    report = readiness_report(root)
    dumped = json.dumps(report)
    assert SECRET not in dumped
    assert report["ready"] is True
    assert report["practice_ready"] is True
    assert report["sent_anything"] is False


def test_cli_setup_status_and_readiness_match(tmp_path: Path):
    root = make_repo(tmp_path)
    _ready_brokerage(root)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    env["TC_AGENT_ROOT"] = str(root)
    env["DOCUSIGN_ACCESS_TOKEN"] = SECRET
    for command in ("setup-status", "readiness"):
        proc = subprocess.run(
            [sys.executable, "-m", "tc_agent", command],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0
        assert SECRET not in proc.stdout
        payload = json.loads(proc.stdout)
        assert payload["setup_complete"] is True
        assert payload["sent_anything"] is False
        assert "forms" in payload
        assert "crm" in payload
        assert "email" in payload


def test_interview_normalizes_plain_language_choices():
    assert normalize_crm_provider("Notion") == "notion"
    assert normalize_crm_provider("local JSON for a demo") == "local"
    assert normalize_email_provider("skip") == "dry-run"
    assert normalize_email_provider("IMAP and SMTP") == "imap"
    assert normalize_email_provider("AgentMail") == "agentmail"
