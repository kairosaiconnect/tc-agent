import base64
from pathlib import Path

import pytest

from tc_agent.crm.store import start_or_update_deal
from tc_agent.handoff import approve_handoff, prepare_handoff, send_handoff
from tc_agent.mail.providers import (
    AgentMailInbox,
    AgentMailSender,
    DryRunInbox,
    DryRunSender,
    GmailSender,
    ImapInbox,
    SmtpSender,
    get_inbox,
    get_sender,
)
from tests.helpers import make_repo
from tests.test_crm_and_handoff import _seed


def test_agentmail_sender_posts_body_and_pdf_attachment(tmp_path: Path, monkeypatch):
    pdf = tmp_path / "combined-signed.pdf"
    pdf.write_bytes(b"%PDF-signed-package")
    calls = []

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        calls.append({"method": method, "url": url, "headers": headers, "payload": payload})
        return {"message_id": "msg_123", "thread_id": "thd_123"}

    monkeypatch.setenv("AGENTMAIL_API_KEY", "am_test_key")
    monkeypatch.setenv("AGENTMAIL_INBOX_ID", "tc@agentmail.to")
    monkeypatch.setattr("tc_agent.mail.providers.http_json", fake_http)
    result = AgentMailSender().send(
        {
            "to": "lee.lister@example.com",
            "subject": "Signed offer package for 123 Sample Street",
            "body": "Please find the signed offer package for 123 Sample Street attached.",
            "attachments": [str(pdf)],
        },
        tmp_path,
    )
    assert result["sent"] is True
    assert result["provider"] == "agentmail"
    assert result["id"] == "msg_123"
    assert len(calls) == 1
    call = calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://api.agentmail.to/v0/inboxes/tc%40agentmail.to/messages/send"
    assert call["headers"]["Authorization"] == "Bearer am_test_key"
    assert call["payload"]["to"] == "lee.lister@example.com"
    assert call["payload"]["text"] == "Please find the signed offer package for 123 Sample Street attached."
    attachment = call["payload"]["attachments"][0]
    assert attachment["filename"] == "combined-signed.pdf"
    assert attachment["content_type"] == "application/pdf"
    assert base64.b64decode(attachment["content"]) == b"%PDF-signed-package"


def test_get_sender_respects_configured_provider(monkeypatch):
    monkeypatch.delenv("EMAIL_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTMAIL_API_KEY", "am_test_key")
    monkeypatch.setenv("AGENTMAIL_INBOX_ID", "inbox_123")
    assert isinstance(get_sender("dry-run"), DryRunSender)
    assert isinstance(get_sender("smtp"), SmtpSender)
    assert isinstance(get_sender("imap"), SmtpSender)
    assert isinstance(get_sender("gmail"), GmailSender)
    assert isinstance(get_sender("agentmail"), AgentMailSender)
    monkeypatch.setenv("EMAIL_PROVIDER", "dry-run")
    assert isinstance(get_sender("agentmail"), DryRunSender)
    monkeypatch.setenv("EMAIL_PROVIDER", "agentmail")
    assert isinstance(get_sender("dry-run"), AgentMailSender)
    monkeypatch.setenv("EMAIL_PROVIDER", "")
    assert isinstance(get_sender("imap"), SmtpSender)
    assert isinstance(get_inbox("imap"), ImapInbox)


def test_send_handoff_uses_agentmail_only_after_approval(tmp_path: Path, monkeypatch):
    root = make_repo(tmp_path)
    _seed(root)
    started = start_or_update_deal(
        {
            "Property Address": "123 Sample Street",
            "client_name": "Alex Buyer",
            "listing_agent_name": "Lee Lister",
            "Offer Price": 250000,
        },
        root,
    )
    folder = Path(started["folder"])
    signed = folder / "signed"
    signed.mkdir(exist_ok=True)
    (signed / "combined-signed.pdf").write_bytes(b"%PDF-signed")
    prepare_handoff(folder, root)
    brokerage = (root / "config" / "brokerage.yaml").read_text()
    (root / "config" / "brokerage.yaml").write_text(brokerage + "email:\n  provider: agentmail\n")
    calls = []

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        calls.append(url)
        return {"message_id": "msg_approved", "thread_id": "thd_approved"}

    monkeypatch.delenv("EMAIL_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTMAIL_API_KEY", "am_test_key")
    monkeypatch.setenv("AGENTMAIL_INBOX_ID", "inbox_123")
    monkeypatch.setattr("tc_agent.mail.providers.http_json", fake_http)
    with pytest.raises(PermissionError, match="has not been approved"):
        send_handoff(folder, root=root)
    assert calls == []
    approve_handoff(folder, "Alex Agent")
    sent = send_handoff(folder, root=root)
    assert sent["result"]["sent"] is True
    assert sent["result"]["provider"] == "agentmail"
    assert calls == ["https://api.agentmail.to/v0/inboxes/inbox_123/messages/send"]
    assert sent["draft"]["status"] == "sent"


def test_agentmail_inbox_reads_api_when_imap_is_absent(monkeypatch):
    monkeypatch.delenv("EMAIL_PROVIDER", raising=False)
    monkeypatch.delenv("IMAP_HOST", raising=False)
    monkeypatch.delenv("IMAP_USER", raising=False)
    monkeypatch.delenv("IMAP_PASSWORD", raising=False)
    monkeypatch.setenv("AGENTMAIL_API_KEY", "am_test_key")
    monkeypatch.setenv("AGENTMAIL_INBOX_ID", "tc@agentmail.to")
    calls = []

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        calls.append(url)
        if "/messages?" in url:
            return {
                "messages": [
                    {
                        "message_id": "<msg-1@agentmail.to>",
                        "subject": "Counter on 123 Sample Street",
                        "labels": ["received", "unread"],
                    }
                ]
            }
        if "/attachments/" in url:
            return {"download_url": "https://download.example.test/counter.pdf", "filename": "counter.pdf"}
        return {
            "message_id": "<msg-1@agentmail.to>",
            "subject": "Counter on 123 Sample Street",
            "from": "lee.lister@example.com",
            "text": "Seller counteroffer for 123 Sample Street.",
            "labels": ["received", "unread"],
            "attachments": [{"attachment_id": "att_1", "filename": "counter.pdf"}],
        }

    monkeypatch.setattr("tc_agent.mail.providers.http_json", fake_http)
    monkeypatch.setattr("tc_agent.mail.providers._download_bytes", lambda url: b"%PDF-counter")
    inbox = get_inbox("agentmail")
    assert isinstance(inbox, AgentMailInbox)
    messages = inbox.fetch_recent()
    assert len(messages) == 1
    assert messages[0]["subject"] == "Counter on 123 Sample Street"
    assert "123 Sample Street" in messages[0]["body"]
    assert messages[0]["attachments"][0]["filename"] == "counter.pdf"
    assert messages[0]["attachments"][0]["bytes"] == b"%PDF-counter"
    assert calls[0] == "https://api.agentmail.to/v0/inboxes/tc%40agentmail.to/messages?limit=20&labels=received"
    assert isinstance(get_sender("agentmail"), AgentMailSender)
    assert isinstance(get_sender("dry-run"), DryRunSender)
    assert isinstance(get_inbox("dry-run"), DryRunInbox)


def test_agentmail_inbox_returns_only_received_messages(monkeypatch):
    monkeypatch.delenv("EMAIL_PROVIDER", raising=False)
    monkeypatch.delenv("IMAP_HOST", raising=False)
    monkeypatch.delenv("IMAP_USER", raising=False)
    monkeypatch.delenv("IMAP_PASSWORD", raising=False)
    monkeypatch.setenv("AGENTMAIL_API_KEY", "am_test_key")
    monkeypatch.setenv("AGENTMAIL_INBOX_ID", "tc@agentmail.to")
    fetched = []

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        fetched.append(url)
        if "/messages?" in url:
            return {
                "messages": [
                    {
                        "message_id": "<sent-handoff@agentmail.to>",
                        "subject": "Signed offer package for 123 Sample Street",
                        "from": "tc@agentmail.to",
                        "labels": ["sent"],
                    },
                    {
                        "message_id": "<counter-1@agentmail.to>",
                        "subject": "Counter on 123 Sample Street",
                        "from": "lee.lister@example.com",
                        "labels": ["received"],
                    },
                ]
            }
        if "sent-handoff" in url:
            raise AssertionError("Sent handoff mail should not be fetched as incoming")
        return {
            "message_id": "<counter-1@agentmail.to>",
            "subject": "Counter on 123 Sample Street",
            "from": "lee.lister@example.com",
            "text": "Seller counteroffer for 123 Sample Street.",
            "labels": ["received"],
            "attachments": [],
        }

    monkeypatch.setattr("tc_agent.mail.providers.http_json", fake_http)
    messages = AgentMailInbox().fetch_recent()
    assert [message["id"] for message in messages] == ["<counter-1@agentmail.to>"]
    assert all("sent-handoff" not in url for url in fetched[1:])


def test_agentmail_inbox_reads_imap_when_imap_settings_are_present(monkeypatch):
    monkeypatch.delenv("EMAIL_PROVIDER", raising=False)
    monkeypatch.setenv("AGENTMAIL_API_KEY", "am_test_key")
    monkeypatch.setenv("AGENTMAIL_INBOX_ID", "inbox_123")
    monkeypatch.setenv("IMAP_HOST", "imap.example.com")
    monkeypatch.setenv("IMAP_USER", "agent@example.com")
    monkeypatch.setenv("IMAP_PASSWORD", "secret")
    assert isinstance(get_inbox("agentmail"), ImapInbox)
    assert isinstance(get_sender("agentmail"), AgentMailSender)
    monkeypatch.setenv("EMAIL_PROVIDER", "dry-run")
    assert isinstance(get_inbox("agentmail"), DryRunInbox)
    assert isinstance(get_sender("agentmail"), DryRunSender)


def test_imap_select_failure_raises_before_search(monkeypatch):
    class FakeImap:
        def __init__(self, host):
            self.host = host
            self.searched = False

        def login(self, user, password):
            return "OK", [b"Logged in"]

        def select(self, mailbox):
            assert mailbox == "Missing"
            return "NO", [b"Mailbox does not exist"]

        def search(self, charset, criterion):
            self.searched = True
            raise AssertionError("SEARCH ran after a failed SELECT")

        def logout(self):
            return "BYE", [b""]

    created = {}

    def factory(host):
        client = FakeImap(host)
        created["client"] = client
        return client

    monkeypatch.setenv("IMAP_HOST", "imap.example.com")
    monkeypatch.setenv("IMAP_USER", "agent@example.com")
    monkeypatch.setenv("IMAP_PASSWORD", "secret")
    monkeypatch.setenv("IMAP_MAILBOX", "Missing")
    monkeypatch.setattr("tc_agent.mail.providers.imaplib.IMAP4_SSL", factory)
    with pytest.raises(RuntimeError, match="Could not select IMAP mailbox 'Missing'"):
        ImapInbox().fetch_recent()
    assert created["client"].searched is False
