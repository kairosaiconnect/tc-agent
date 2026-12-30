"""Email providers for inbox checks and approved sends.

Without keys, both sides stay in dry-run: inbox checks return no messages,
and a send writes the draft instead of delivering it.
"""

from __future__ import annotations

import base64
import email
import imaplib
import json
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib import parse, request

from tc_agent.esign.base import http_json


class DryRunInbox:
    name = "dry-run"

    def fetch_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        return []


class DryRunSender:
    name = "dry-run"

    def send(self, message: dict[str, Any], dest_dir: Path) -> dict[str, Any]:
        dest_dir.mkdir(parents=True, exist_ok=True)
        path = dest_dir / "handoff-draft.eml"
        path.write_text(_eml(message))
        return {"dry_run": True, "sent": False, "draft": str(path), "reason": "Email is not configured. Draft saved, nothing sent."}


def _eml(message: dict[str, Any]) -> str:
    lines = [
        f"To: {message.get('to') or ''}",
        f"From: {message.get('from') or ''}",
        f"Subject: {message.get('subject') or ''}",
        "",
        message.get("body") or "",
        "",
    ]
    for item in message.get("attachments") or []:
        lines.append(f"[attachment] {item}")
    return "\n".join(lines)


class ImapInbox:
    name = "imap"

    def configured(self) -> bool:
        return bool(os.environ.get("IMAP_HOST") and os.environ.get("IMAP_USER") and os.environ.get("IMAP_PASSWORD"))

    def fetch_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        if not self.configured():
            return []
        host = os.environ["IMAP_HOST"]
        user = os.environ["IMAP_USER"]
        password = os.environ["IMAP_PASSWORD"]
        mailbox = os.environ.get("IMAP_MAILBOX", "INBOX")
        client = imaplib.IMAP4_SSL(host)
        try:
            client.login(user, password)
            status, detail = client.select(mailbox)
            if status != "OK":
                reason = _imap_detail(detail)
                raise RuntimeError(
                    f"Could not select IMAP mailbox {mailbox!r} ({status}{': ' + reason if reason else ''}). "
                    "Check IMAP_MAILBOX and that the account can open that folder."
                )
            _, data = client.search(None, "ALL")
            ids = (data[0] or b"").split()[-limit:]
            messages = []
            for msg_id in ids:
                _, fetched = client.fetch(msg_id, "(RFC822)")
                raw = fetched[0][1]
                messages.append(_parse_rfc822(raw, msg_id.decode()))
            return messages
        finally:
            try:
                client.logout()
            except Exception:
                pass


class SmtpSender:
    name = "smtp"

    def configured(self) -> bool:
        return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_USER") and os.environ.get("SMTP_PASSWORD"))

    def send(self, message: dict[str, Any], dest_dir: Path) -> dict[str, Any]:
        if not self.configured():
            return DryRunSender().send(message, dest_dir)
        mail = EmailMessage()
        mail["To"] = message["to"]
        mail["From"] = message.get("from") or os.environ.get("SMTP_FROM") or os.environ["SMTP_USER"]
        mail["Subject"] = message.get("subject") or ""
        mail.set_content(message.get("body") or "")
        for path in message.get("attachments") or []:
            file_path = Path(path)
            mail.add_attachment(
                file_path.read_bytes(),
                maintype="application",
                subtype="pdf",
                filename=file_path.name,
            )
        host = os.environ["SMTP_HOST"]
        port = int(os.environ.get("SMTP_PORT") or "587")
        with smtplib.SMTP(host, port, timeout=60) as smtp:
            smtp.starttls()
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(mail)
        return {"dry_run": False, "sent": True, "to": message["to"]}


def _imap_detail(detail: Any) -> str:
    if not detail:
        return ""
    first = detail[0] if isinstance(detail, (list, tuple)) else detail
    if isinstance(first, bytes):
        return first.decode("utf-8", errors="replace")
    return str(first)


class AgentMailSender:
    name = "agentmail"

    def configured(self) -> bool:
        return bool(os.environ.get("AGENTMAIL_API_KEY", "").strip() and os.environ.get("AGENTMAIL_INBOX_ID", "").strip())

    def send(self, message: dict[str, Any], dest_dir: Path) -> dict[str, Any]:
        if not self.configured():
            return DryRunSender().send(message, dest_dir)
        attachments = []
        for path in message.get("attachments") or []:
            file_path = Path(path)
            if not file_path.is_file():
                raise FileNotFoundError(f"Handoff attachment is missing: {file_path}")
            attachments.append(
                {
                    "filename": file_path.name,
                    "content_type": "application/pdf",
                    "content_disposition": "attachment",
                    "content": base64.b64encode(file_path.read_bytes()).decode("ascii"),
                }
            )
        inbox_id = parse.quote(os.environ["AGENTMAIL_INBOX_ID"].strip(), safe="")
        payload: dict[str, Any] = {
            "to": message["to"],
            "subject": message.get("subject") or "",
            "text": message.get("body") or "",
        }
        if attachments:
            payload["attachments"] = attachments
        result = http_json(
            "POST",
            f"https://api.agentmail.to/v0/inboxes/{inbox_id}/messages/send",
            headers={
                "Authorization": f"Bearer {os.environ['AGENTMAIL_API_KEY'].strip()}",
                "Accept": "application/json",
            },
            payload=payload,
        )
        return {
            "dry_run": False,
            "sent": True,
            "provider": "agentmail",
            "id": result.get("message_id"),
            "thread_id": result.get("thread_id"),
            "to": message["to"],
        }


class AgentMailInbox:
    name = "agentmail"

    def configured(self) -> bool:
        return bool(os.environ.get("AGENTMAIL_API_KEY", "").strip() and os.environ.get("AGENTMAIL_INBOX_ID", "").strip())

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {os.environ['AGENTMAIL_API_KEY'].strip()}",
            "Accept": "application/json",
        }

    def fetch_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        if not self.configured():
            return []
        inbox_id = parse.quote(os.environ["AGENTMAIL_INBOX_ID"].strip(), safe="")
        # Unfiltered list includes the inbox's own sent mail. Ask for received only.
        listed = http_json(
            "GET",
            f"https://api.agentmail.to/v0/inboxes/{inbox_id}/messages?limit={int(limit)}&labels=received",
            headers=self._headers(),
        )
        messages = []
        for item in listed.get("messages") or []:
            if not _agentmail_is_received(item):
                continue
            message_id = str(item.get("message_id") or "")
            if not message_id:
                continue
            encoded_id = parse.quote(message_id, safe="")
            raw = http_json(
                "GET",
                f"https://api.agentmail.to/v0/inboxes/{inbox_id}/messages/{encoded_id}",
                headers=self._headers(),
            )
            if not _agentmail_is_received(item, raw):
                continue
            attachments = []
            for attachment in raw.get("attachments") or []:
                attachment_id = str(attachment.get("attachment_id") or "")
                if not attachment_id:
                    continue
                meta = http_json(
                    "GET",
                    f"https://api.agentmail.to/v0/inboxes/{inbox_id}/messages/{encoded_id}/attachments/{parse.quote(attachment_id, safe='')}",
                    headers=self._headers(),
                )
                download_url = str(meta.get("download_url") or "")
                blob = b""
                if download_url:
                    blob = _download_bytes(download_url)
                attachments.append(
                    {
                        "filename": attachment.get("filename") or meta.get("filename") or "attachment.bin",
                        "bytes": blob,
                    }
                )
            messages.append(
                {
                    "id": raw.get("message_id") or message_id,
                    "subject": raw.get("subject") or item.get("subject") or "",
                    "from": raw.get("from") or item.get("from") or "",
                    "body": raw.get("text") or raw.get("extracted_text") or raw.get("preview") or item.get("preview") or "",
                    "attachments": attachments,
                }
            )
        return messages


def _agentmail_labels(*payloads: dict[str, Any]) -> set[str]:
    labels: set[str] = set()
    for payload in payloads:
        for label in payload.get("labels") or []:
            text = str(label).strip().lower()
            if text:
                labels.add(text)
    return labels


def _agentmail_is_received(*payloads: dict[str, Any]) -> bool:
    labels = _agentmail_labels(*payloads)
    if not labels:
        return True
    return "received" in labels and "sent" not in labels


def _download_bytes(url: str) -> bytes:
    req = request.Request(url, method="GET")
    with request.urlopen(req, timeout=60) as resp:
        return resp.read()


class GmailInbox:
    name = "gmail"

    def configured(self) -> bool:
        return bool(os.environ.get("GMAIL_ACCESS_TOKEN", "").strip())

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {os.environ['GMAIL_ACCESS_TOKEN']}", "Accept": "application/json"}

    def fetch_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        if not self.configured():
            return []
        listed = http_json(
            "GET",
            f"https://gmail.googleapis.com/gmail/v1/users/me/messages?maxResults={limit}",
            headers=self._headers(),
        )
        messages = []
        for item in listed.get("messages") or []:
            raw = http_json(
                "GET",
                f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{item['id']}?format=full",
                headers=self._headers(),
            )
            messages.append(_parse_gmail(raw, self._headers()))
        return messages


class GmailSender:
    name = "gmail"

    def configured(self) -> bool:
        return bool(os.environ.get("GMAIL_ACCESS_TOKEN", "").strip())

    def send(self, message: dict[str, Any], dest_dir: Path) -> dict[str, Any]:
        if not self.configured():
            return DryRunSender().send(message, dest_dir)
        mail = EmailMessage()
        mail["To"] = message["to"]
        mail["From"] = message.get("from") or "me"
        mail["Subject"] = message.get("subject") or ""
        mail.set_content(message.get("body") or "")
        for path in message.get("attachments") or []:
            file_path = Path(path)
            mail.add_attachment(file_path.read_bytes(), maintype="application", subtype="pdf", filename=file_path.name)
        raw = base64.urlsafe_b64encode(mail.as_bytes()).decode("ascii")
        result = http_json(
            "POST",
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": f"Bearer {os.environ['GMAIL_ACCESS_TOKEN']}", "Accept": "application/json"},
            payload={"raw": raw},
        )
        return {"dry_run": False, "sent": True, "id": result.get("id"), "to": message["to"]}


def _parse_rfc822(raw: bytes, msg_id: str) -> dict[str, Any]:
    parsed = email.message_from_bytes(raw)
    body = ""
    attachments = []
    if parsed.is_multipart():
        for part in parsed.walk():
            filename = part.get_filename()
            if filename:
                attachments.append({"filename": filename, "bytes": part.get_payload(decode=True) or b""})
            elif part.get_content_type() == "text/plain" and not body:
                payload = part.get_payload(decode=True) or b""
                body = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
    else:
        payload = parsed.get_payload(decode=True) or b""
        body = payload.decode(parsed.get_content_charset() or "utf-8", errors="replace")
    return {
        "id": msg_id,
        "subject": parsed.get("Subject") or "",
        "from": parsed.get("From") or "",
        "body": body,
        "attachments": attachments,
    }


def _gmail_header(payload: dict[str, Any], name: str) -> str:
    for header in payload.get("headers") or []:
        if str(header.get("name") or "").lower() == name.lower():
            return header.get("value") or ""
    return ""


def _parse_gmail(raw: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    payload = raw.get("payload") or {}
    body = ""
    attachments = []

    def walk(part: dict[str, Any]) -> None:
        nonlocal body
        filename = part.get("filename") or ""
        data = (part.get("body") or {}).get("data")
        attachment_id = (part.get("body") or {}).get("attachmentId")
        if filename and attachment_id:
            fetched = http_json(
                "GET",
                f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{raw.get('id')}/attachments/{attachment_id}",
                headers=headers,
            )
            blob = base64.urlsafe_b64decode(fetched.get("data") or "")
            attachments.append({"filename": filename, "bytes": blob})
        elif part.get("mimeType") == "text/plain" and data and not body:
            body = base64.urlsafe_b64decode(data.encode("ascii")).decode("utf-8", errors="replace")
        for child in part.get("parts") or []:
            walk(child)

    walk(payload)
    return {
        "id": raw.get("id"),
        "subject": _gmail_header(payload, "Subject"),
        "from": _gmail_header(payload, "From"),
        "body": body or raw.get("snippet") or "",
        "attachments": attachments,
    }


def _provider_name(provider: str | None = None) -> str:
    env_name = (os.environ.get("EMAIL_PROVIDER") or "").strip().lower()
    if env_name:
        return env_name
    return (provider or "dry-run").strip().lower() or "dry-run"


def get_inbox(provider: str | None = None):
    name = _provider_name(provider)
    if name == "gmail":
        return GmailInbox()
    if name in {"imap", "smtp"}:
        return ImapInbox()
    if name == "agentmail":
        imap = ImapInbox()
        if imap.configured():
            return imap
        return AgentMailInbox()
    return DryRunInbox()


def get_sender(provider: str | None = None):
    name = _provider_name(provider)
    if name == "gmail":
        return GmailSender()
    if name == "agentmail":
        return AgentMailSender()
    if name in {"imap", "smtp"}:
        return SmtpSender()
    return DryRunSender()
