"""Webhook listener and polling fallback for completed signature packets."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from tc_agent.crm.store import sync_status_for_folder
from tc_agent.dotloop_flow import fetch_updated_documents, upload_package
from tc_agent.esign.base import get_provider
from tc_agent.handoff import prepare_handoff
from tc_agent.paths import repo_root, transactions_dir


def _notify(folder: Path, message: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "notifications.log"
    stamp = datetime.now(timezone.utc).isoformat()
    with path.open("a") as handle:
        handle.write(f"{stamp} {message}\n")
    return path


def record_submission(folder: Path, record: dict[str, Any]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "esign.json"
    path.write_text(json.dumps(record, indent=2))
    return path


def load_submission(folder: Path) -> dict[str, Any]:
    path = folder / "esign.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text())


def save_completed(folder: Path, provider_name: str, submission_id: str, root: Path | None = None) -> list[str]:
    provider = get_provider(provider_name)
    signed = folder / "signed"
    paths = provider.download_completed(submission_id, signed)
    _notify(folder, f"Signed documents saved from {provider_name} submission {submission_id}: {len(paths)} file(s).")
    record = load_submission(folder)
    if record.get("compliance_upload"):
        signers = record.get("signers") or []
        try:
            upload_package(folder, signers=signers, compliance=True, root=root or repo_root())
            _notify(folder, "Uploaded the DocuSign-signed package to the Dotloop loop for compliance.")
        except Exception as exc:  # noqa: BLE001 — keep the signed files even if the compliance copy fails
            _notify(folder, f"Dotloop compliance upload failed: {exc}")
    sync_status_for_folder(folder, "Signed", root or repo_root())
    try:
        prepare_handoff(folder, root or repo_root())
        _notify(folder, "Listing-agent email drafted. It is not sent until the realtor approves it.")
    except Exception as exc:  # noqa: BLE001
        _notify(folder, f"Listing-agent draft was not prepared: {exc}")
    return [str(p) for p in paths]


def poll_folder(folder: Path) -> dict[str, Any]:
    record = load_submission(folder)
    if (folder / "dotloop.json").is_file() and (not record or record.get("provider") == "dotloop"):
        fetched = fetch_updated_documents(folder)
        return {"folder": str(folder), "provider": "dotloop", **fetched}
    if not record or record.get("dry_run"):
        if (folder / "dotloop.json").is_file():
            fetched = fetch_updated_documents(folder)
            return {"folder": str(folder), "provider": "dotloop", **fetched}
        return {"folder": str(folder), "polled": False, "reason": "no live submission"}
    provider_name = record.get("provider") or "docusign"
    submission_id = str(record.get("submission_id") or "")
    if not submission_id:
        return {"folder": str(folder), "polled": False, "reason": "submission id missing"}
    provider = get_provider(provider_name)
    status = provider.get_status(submission_id)
    response = status.get("response") or {}
    state = str(response.get("status") or response.get("state") or "").lower()
    done = state in {"completed", "complete", "signed"}
    saved: list[str] = []
    if done:
        saved = save_completed(folder, provider_name, submission_id, root=folder.parent.parent)
    result = {"folder": str(folder), "polled": True, "status": state, "saved": saved}
    if (folder / "dotloop.json").is_file() or record.get("compliance_upload"):
        result["dotloop"] = fetch_updated_documents(folder)
    return result


def poll_all(root: Path | None = None) -> list[dict[str, Any]]:
    root = root or repo_root()
    results = []
    base = transactions_dir(root)
    if not base.is_dir():
        return results
    for folder in sorted(p for p in base.iterdir() if p.is_dir()):
        if (folder / "esign.json").is_file() or (folder / "dotloop.json").is_file():
            results.append(poll_folder(folder))
    return results


def parse_docusign_event(raw: bytes, payload: dict[str, Any]) -> tuple[str, str]:
    """Return envelope id and status from Connect JSON, eventNotification JSON, or XML."""
    text = raw.decode("utf-8", errors="replace")
    if text.lstrip().startswith("<"):
        envelope = re.search(r"<EnvelopeID>([^<]+)</EnvelopeID>", text, re.I)
        status = re.search(r"<Status>([^<]+)</Status>", text, re.I)
        return (envelope.group(1) if envelope else "", status.group(1) if status else "")
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    summary = data.get("envelopeSummary") if isinstance(data.get("envelopeSummary"), dict) else {}
    envelope_id = str(
        payload.get("envelopeId")
        or data.get("envelopeId")
        or payload.get("envelope_id")
        or summary.get("envelopeId")
        or ""
    )
    status = str(
        payload.get("status")
        or summary.get("status")
        or data.get("status")
        or ""
    )
    event = str(payload.get("event") or "")
    if not status and "completed" in event.lower():
        status = "completed"
    return envelope_id, status


def verify_dotloop_signature(raw: bytes, timestamp: str, signature: str, signing_key: str) -> bool:
    if not signing_key:
        return True
    signed = f"{timestamp}.".encode("utf-8") + raw
    digest = hmac.new(signing_key.encode("utf-8"), signed, hashlib.sha1).hexdigest()
    return hmac.compare_digest(digest, signature or "")


class WebhookHandler(BaseHTTPRequestHandler):
    root: Path = Path(".")

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _read_raw(self) -> bytes:
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b"{}"

    def do_POST(self) -> None:  # noqa: N802
        raw = self._read_raw()
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            payload = {}
        if self.path.startswith("/webhooks/docusign"):
            result = self._handle_docusign(raw, payload)
        elif self.path.startswith("/webhooks/dotloop"):
            result = self._handle_dotloop(raw, payload)
        else:
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps(result).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _find_folder(self, submission_id: str) -> Path | None:
        base = transactions_dir(self.root)
        if not base.is_dir():
            return None
        for folder in base.iterdir():
            record = load_submission(folder)
            if str(record.get("submission_id") or "") == str(submission_id):
                return folder
            state_path = folder / "dotloop.json"
            if state_path.is_file():
                state = json.loads(state_path.read_text())
                if str(state.get("loop_id") or "") == str(submission_id):
                    return folder
        return None

    def _handle_docusign(self, raw: bytes, payload: dict[str, Any]) -> dict[str, Any]:
        envelope_id, status = parse_docusign_event(raw, payload)
        folder = self._find_folder(envelope_id)
        if folder is None:
            return {"ok": False, "reason": "unknown envelope", "id": envelope_id}
        _notify(folder, f"DocuSign webhook status={status} envelope={envelope_id}")
        saved: list[str] = []
        if status.lower() == "completed":
            try:
                saved = save_completed(folder, "docusign", envelope_id, root=self.root)
            except Exception as exc:  # noqa: BLE001
                _notify(folder, f"DocuSign download failed: {exc}")
                return {"ok": False, "error": str(exc)}
        return {"ok": True, "saved": saved}

    def _handle_dotloop(self, raw: bytes, payload: dict[str, Any]) -> dict[str, Any]:
        signing_key = os.environ.get("DOTLOOP_WEBHOOK_SIGNING_KEY", "").strip()
        if signing_key:
            timestamp = self.headers.get("X-DOTLOOP-WEBHOOK-TIMESTAMP") or ""
            signature = self.headers.get("X-DOTLOOP-WEBHOOK-SIGNATURE") or ""
            if not verify_dotloop_signature(raw, timestamp, signature, signing_key):
                return {"ok": False, "reason": "invalid dotloop signature"}
        event_type = str(payload.get("eventType") or "")
        loop_id = str((payload.get("event") or {}).get("id") or "")
        folder = self._find_folder(loop_id)
        if folder is None:
            return {"ok": False, "reason": "unknown loop", "id": loop_id}
        _notify(folder, f"Dotloop webhook {event_type} loop={loop_id}")
        if event_type and event_type != "LOOP_UPDATED":
            return {"ok": True, "ignored": event_type}
        try:
            fetched = fetch_updated_documents(folder)
        except Exception as exc:  # noqa: BLE001
            _notify(folder, f"Dotloop document fetch failed: {exc}")
            return {"ok": False, "error": str(exc)}
        return {"ok": True, **fetched}


def serve(host: str = "0.0.0.0", port: int = 8787, root: Path | None = None) -> None:
    WebhookHandler.root = root or repo_root()
    server = ThreadingHTTPServer((host, port), WebhookHandler)
    print(f"TC webhook listener on http://{host}:{port}/webhooks/docusign and /webhooks/dotloop")
    server.serve_forever()
