"""Create or update a Dotloop loop and upload a package PDF.

The Public API cannot place signature fields or send for signature. After an
upload on the Dotloop signing path, the agent opens the loop, places the boxes,
and sends from the Dotloop UI.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from tc_agent.config_loader import load_brokerage
from tc_agent.dotloop import DotloopClient
from tc_agent.package_pdf import merge_drafts
from tc_agent.paths import repo_root
from tc_agent.review import require_approval

ROLE_MAP = {
    "buyer": "BUYER",
    "buyer2": "BUYER",
    "co-buyer": "BUYER",
    "cobuyer": "BUYER",
    "seller": "SELLER",
    "seller2": "SELLER",
    "licensee": "BUYING_AGENT",
    "agent": "BUYING_AGENT",
    "listing_agent": "LISTING_AGENT",
}


def _mdy(value: Any) -> str:
    text = str(value or "").strip()
    if len(text) >= 10 and text[4] == "-" and text[7] == "-":
        year, month, day = text[:10].split("-")
        return f"{month}/{day}/{year}"
    if text:
        try:
            return datetime.fromisoformat(text).strftime("%m/%d/%Y")
        except ValueError:
            return text
    return ""


def loop_details(offer: dict[str, Any]) -> dict[str, Any]:
    address = str(offer.get("property_address") or "")
    details: dict[str, Any] = {
        "Property Address": {
            "Street Name": address,
            "City": offer.get("city") or "",
            "State/Prov": offer.get("state") or "",
            "Zip/Postal Code": offer.get("zip") or "",
            "County": offer.get("county") or "",
        },
        "Financials": {},
        "Contract Dates": {},
        "Offer Dates": {},
    }
    if offer.get("purchase_price") not in (None, ""):
        details["Financials"]["Purchase/Sale Price"] = str(offer.get("purchase_price"))
    if offer.get("earnest_money") not in (None, ""):
        details["Financials"]["Earnest Money Amount"] = str(offer.get("earnest_money"))
    if offer.get("closing_date"):
        details["Contract Dates"]["Closing Date"] = _mdy(offer.get("closing_date"))
    if offer.get("offer_date"):
        details["Offer Dates"]["Offer Date"] = _mdy(offer.get("offer_date"))
    expires = offer.get("offer_expires") or offer.get("offer_expiration")
    if expires:
        details["Offer Dates"]["Offer Expiration Date"] = _mdy(expires)
    return details


def _participants(signers: list[dict[str, Any]], offer: dict[str, Any]) -> list[dict[str, str]]:
    people = []
    seen = set()
    for signer in signers:
        email = str(signer.get("email") or "").strip().lower()
        if not email or email in seen:
            continue
        seen.add(email)
        role = ROLE_MAP.get(str(signer.get("role") or "buyer").lower(), "BUYER")
        people.append(
            {
                "fullName": signer.get("name") or signer.get("email") or "",
                "email": signer.get("email") or "",
                "role": role,
            }
        )
    seller_email = str(offer.get("seller_email") or "").strip()
    if seller_email and seller_email.lower() not in seen:
        people.append(
            {
                "fullName": offer.get("seller_name") or seller_email,
                "email": seller_email,
                "role": "SELLER",
            }
        )
    return people


def _loop_id(result: dict[str, Any]) -> str:
    response = result.get("response") or {}
    data = response.get("data") if isinstance(response, dict) else None
    if isinstance(data, dict) and data.get("id") is not None:
        return str(data["id"])
    if isinstance(response, dict) and response.get("id") is not None:
        return str(response["id"])
    return ""


def _folder_id(result: dict[str, Any]) -> str:
    response = result.get("response") or {}
    data = response.get("data") if isinstance(response, dict) else None
    if isinstance(data, dict) and data.get("id") is not None:
        return str(data["id"])
    return ""


def upload_package(
    folder: Path,
    *,
    signers: list[dict[str, Any]],
    pdf: Path | None = None,
    dry_run: bool = False,
    compliance: bool = False,
    root: Path | None = None,
    client: DotloopClient | None = None,
) -> dict[str, Any]:
    """Upload one merged PDF into a Dotloop loop.

    compliance=True uploads an already signed package and does not ask the
    agent to place signature boxes. The Dotloop signing path uploads the
    unsigned filled package and tells the agent to finish in the Dotloop UI.
    """
    root = root or repo_root()
    if not compliance:
        require_approval(folder)
    brokerage = load_brokerage(root)
    offer = json.loads((folder / "offer.json").read_text()) if (folder / "offer.json").is_file() else {}
    client = client or DotloopClient()
    dry = dry_run or not client.configured()
    if pdf is None:
        if compliance:
            signed = folder / "signed" / "combined-signed.pdf"
            if not signed.is_file():
                raise FileNotFoundError(f"Signed package missing: {signed}")
            pdf = signed
        else:
            pdf = merge_drafts(folder)

    dotloop_cfg = brokerage.get("dotloop") or {}
    template_id = str(dotloop_cfg.get("template_id") or "").strip()
    use_loop_it = bool(dotloop_cfg.get("use_loop_it", True))
    folder_name = str(dotloop_cfg.get("folder_name") or ("Signed package" if compliance else "Offer package"))
    address = str(offer.get("property_address") or folder.name)
    participants = _participants(signers, offer)
    body: dict[str, Any] = {
        "name": address[:200],
        "transactionType": "PURCHASE_OFFER",
        "status": "UNDER_CONTRACT" if compliance else "PRE_OFFER",
        "streetName": address,
        "city": offer.get("city") or "",
        "state": offer.get("state") or "",
        "zipCode": offer.get("zip") or "",
        "county": offer.get("county") or "",
        "country": "US",
        "participants": participants,
    }
    if template_id:
        body["templateId"] = int(template_id) if template_id.isdigit() else template_id

    existing = {}
    state_path = folder / "dotloop.json"
    if state_path.is_file():
        existing = json.loads(state_path.read_text())

    created = None
    loop_id = str(existing.get("loop_id") or "")
    if not loop_id:
        created = client.create_loop(body, use_loop_it=use_loop_it, dry_run=dry)
        loop_id = _loop_id(created) or ("dry-run-loop" if dry else "")
    details = client.update_details(loop_id, loop_details(offer), dry_run=dry)
    added = []
    if not use_loop_it or not created:
        for person in participants:
            added.append(client.add_participant(loop_id, person, dry_run=dry))
    folder_result = client.create_folder(loop_id, folder_name, dry_run=dry)
    folder_id = _folder_id(folder_result) or ("dry-run-folder" if dry else "")
    uploaded = client.upload_document(loop_id, folder_id, pdf, dry_run=dry)

    record = {
        "provider": "dotloop",
        "dry_run": dry,
        "compliance": compliance,
        "loop_id": loop_id,
        "folder_id": folder_id,
        "uploaded_file": pdf.name,
        "loop_url": ((created or {}).get("response") or {}).get("data", {}).get("loopUrl") if created else existing.get("loop_url"),
        "next_step": (
            "Signed package uploaded for brokerage compliance."
            if compliance
            else "Dotloop cannot place signature or date fields or send for signature. Open the loop, place the boxes, and send from the Dotloop UI."
        ),
        "create": created,
        "details": details,
        "participants": added,
        "folder": folder_result,
        "upload": uploaded,
        "documents": existing.get("documents") or [],
    }
    state_path.write_text(json.dumps(record, indent=2))
    return record


def _documents_from_folders(payload: dict[str, Any]) -> list[dict[str, Any]]:
    response = payload.get("response") or payload
    rows = response.get("data") if isinstance(response, dict) else None
    if not isinstance(rows, list):
        return []
    found = []
    for folder in rows:
        folder_id = folder.get("id")
        for doc in folder.get("documents") or []:
            found.append(
                {
                    "folder_id": str(folder_id),
                    "document_id": str(doc.get("id")),
                    "name": doc.get("filename") or doc.get("name") or f"{doc.get('id')}.pdf",
                    "updated": doc.get("updated") or "",
                }
            )
    return found


def fetch_updated_documents(
    folder: Path,
    *,
    client: DotloopClient | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Download loop documents that are new or newer than the last snapshot."""
    state_path = folder / "dotloop.json"
    if not state_path.is_file():
        return {"polled": False, "reason": "no dotloop loop recorded"}
    state = json.loads(state_path.read_text())
    if state.get("dry_run") and not dry_run:
        client = client or DotloopClient()
        if not client.configured():
            return {"polled": False, "reason": "dotloop dry-run"}
    client = client or DotloopClient()
    loop_id = str(state.get("loop_id") or "")
    listed = client.list_folders(loop_id, dry_run=dry_run or not client.configured())
    if listed.get("dry_run"):
        return {"polled": False, "reason": "dotloop dry-run", "request": listed}
    current = _documents_from_folders(listed)
    previous = {
        (item.get("folder_id"), item.get("document_id")): item.get("updated")
        for item in state.get("documents") or []
    }
    saved = []
    signed_dir = folder / "signed" / "dotloop"
    for doc in current:
        key = (doc["folder_id"], doc["document_id"])
        if key in previous and previous[key] == doc["updated"]:
            continue
        # The first snapshot is the file we uploaded. Later updates or new
        # documents are treated as signed copies returned by Dotloop.
        if not previous and not state.get("compliance"):
            continue
        dest = signed_dir / doc["name"]
        client.download_document(loop_id, doc["folder_id"], doc["document_id"], dest)
        saved.append(str(dest))
    state["documents"] = current
    state_path.write_text(json.dumps(state, indent=2))
    return {"polled": True, "saved": saved, "documents": current}
