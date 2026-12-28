"""Webhook listener and polling fallback for completed signature packets."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from tc_agent.esign.base import get_provider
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


def save_completed(folder: Path, provider_name: str, submission_id: str) -> list[str]:
    provider = get_provider(provider_name)
    signed = folder / "signed"
    paths = provider.download_completed(submission_id, signed)
    _notify(folder, f"Signed documents saved from {provider_name} submission {submission_id}: {len(paths)} file(s).")
    return [str(p) for p in paths]


def poll_folder(folder: Path) -> dict[str, Any]:
    record = load_submission(folder)
    if not record or record.get("dry_run"):
        return {"folder": str(folder), "polled": False, "reason": "no live submission"}
    provider_name = record.get("provider")
    submission_id = str(record.get("submission_id") or "")
    if not provider_name or not submission_id:
        return {"folder": str(folder), "polled": False, "reason": "submission id missing"}
    provider = get_provider(provider_name)
    status = provider.get_status(submission_id)
    response = status.get("response") or {}
    state = str(response.get("status") or response.get("state") or "").lower()
    done = state in {"completed", "complete", "signed"}
    saved: list[str] = []
    if done:
        saved = save_completed(folder, provider_name, submission_id)
    return {"folder": str(folder), "polled": True, "status": state, "saved": saved}


def poll_all(root: Path | None = None) -> list[dict[str, Any]]:
    root = root or repo_root()
    results = []
    base = transactions_dir(root)
    if not base.is_dir():
        return results
    for folder in sorted(p for p in base.iterdir() if p.is_dir()):
        if (folder / "esign.json").is_file():
            results.append(poll_folder(folder))
    return results


class WebhookHandler(BaseHTTPRequestHandler):
    root: Path = Path(".")

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            return json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return {"raw": raw.decode("utf-8", errors="replace")}

    def do_POST(self) -> None:  # noqa: N802
        payload = self._read_json()
        if self.path.startswith("/webhooks/docuseal"):
            result = self._handle_docuseal(payload)
        elif self.path.startswith("/webhooks/docusign"):
            result = self._handle_docusign(payload)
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
        return None

    def _handle_docuseal(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = payload.get("data") or payload
        submission_id = str(data.get("submission_id") or data.get("id") or "")
        event = str(payload.get("event_type") or payload.get("event") or "")
        folder = self._find_folder(submission_id)
        if folder is None:
            return {"ok": False, "reason": "unknown submission", "id": submission_id}
        _notify(folder, f"DocuSeal webhook {event} for {submission_id}")
        saved: list[str] = []
        if "complet" in event.lower() or str(data.get("status") or "").lower() == "completed":
            try:
                saved = save_completed(folder, "docuseal", submission_id)
            except Exception as exc:  # noqa: BLE001 — webhook must acknowledge and log
                _notify(folder, f"DocuSeal download failed: {exc}")
                return {"ok": False, "error": str(exc)}
        return {"ok": True, "saved": saved}

    def _handle_docusign(self, payload: dict[str, Any]) -> dict[str, Any]:
        envelope_id = str(
            payload.get("envelopeId")
            or (payload.get("data") or {}).get("envelopeId")
            or payload.get("envelope_id")
            or ""
        )
        status = str(payload.get("status") or (payload.get("data") or {}).get("envelopeSummary", {}).get("status") or "")
        folder = self._find_folder(envelope_id)
        if folder is None:
            return {"ok": False, "reason": "unknown envelope", "id": envelope_id}
        _notify(folder, f"DocuSign webhook status={status} envelope={envelope_id}")
        saved: list[str] = []
        if status.lower() == "completed":
            try:
                saved = save_completed(folder, "docusign", envelope_id)
            except Exception as exc:  # noqa: BLE001
                _notify(folder, f"DocuSign download failed: {exc}")
                return {"ok": False, "error": str(exc)}
        return {"ok": True, "saved": saved}


def serve(host: str = "0.0.0.0", port: int = 8787, root: Path | None = None) -> None:
    WebhookHandler.root = root or repo_root()
    server = ThreadingHTTPServer((host, port), WebhookHandler)
    print(f"TC webhook listener on http://{host}:{port}/webhooks/docuseal and /webhooks/docusign")
    server.serve_forever()
