"""Prepare and, only after approval, send the signed package to the listing agent."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tc_agent.config_loader import load_brokerage
from tc_agent.crm.store import sync_status_for_folder
from tc_agent.mail.providers import get_sender
from tc_agent.paths import repo_root

HANDOFF_NOTICE = "This draft is not sent until the realtor approves it."


def _offer(folder: Path) -> dict[str, Any]:
    path = folder / "offer.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text())


def signed_attachments(folder: Path) -> list[Path]:
    signed = folder / "signed"
    if not signed.is_dir():
        return []
    files = sorted(path for path in signed.rglob("*") if path.is_file() and path.suffix.lower() == ".pdf")
    return files


def prepare_handoff(folder: Path, root: Path | None = None) -> dict[str, Any]:
    root = root or repo_root()
    offer = _offer(folder)
    attachments = signed_attachments(folder)
    if not attachments:
        raise FileNotFoundError(f"No signed PDFs in {folder / 'signed'}")
    to_addr = offer.get("listing_agent_email") or ""
    address = offer.get("property_address") or folder.name
    draft = {
        "to": to_addr,
        "from": offer.get("buyer_agent_email") or "",
        "subject": f"Signed offer package for {address}",
        "body": f"Please find the signed offer package for {address} attached.",
        "attachments": [str(path) for path in attachments],
        "status": "awaiting_realtor_approval",
        "notice": HANDOFF_NOTICE,
        "prepared_at": datetime.now(timezone.utc).isoformat(),
    }
    out = folder / "handoff"
    out.mkdir(parents=True, exist_ok=True)
    (out / "draft.json").write_text(json.dumps(draft, indent=2))
    sync_status_for_folder(folder, "Signed", root)
    return draft


def approve_handoff(folder: Path, approved_by: str) -> dict[str, Any]:
    path = folder / "handoff" / "draft.json"
    if not path.is_file():
        raise FileNotFoundError("Prepare the listing-agent email before approving it")
    draft = json.loads(path.read_text())
    draft["status"] = "approved"
    draft["approved_by"] = approved_by
    draft["approved_at"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(draft, indent=2))
    return draft


def send_handoff(folder: Path, *, dry_run: bool = False, root: Path | None = None) -> dict[str, Any]:
    root = root or repo_root()
    path = folder / "handoff" / "draft.json"
    if not path.is_file():
        raise PermissionError("Prepare the listing-agent email and get approval before sending")
    draft = json.loads(path.read_text())
    if draft.get("status") != "approved":
        raise PermissionError("The listing-agent email has not been approved")
    if not draft.get("to"):
        raise RuntimeError("The deal has no listing agent email")
    provider = ((load_brokerage(root).get("email") or {}).get("provider"))
    sender = get_sender(provider)
    if dry_run:
        result = {"dry_run": True, "sent": False, "reason": "dry-run requested"}
    else:
        result = sender.send(draft, folder / "handoff")
    draft["send_result"] = result
    if result.get("sent"):
        draft["status"] = "sent"
        sync_status_for_folder(folder, "Sent to Listing Agent", root)
    path.write_text(json.dumps(draft, indent=2))
    return {"draft": draft, "result": result}
