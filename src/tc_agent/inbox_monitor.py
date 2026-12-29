"""Match inbox messages to deals and run the counter summary. Never sends mail."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from tc_agent.config_loader import load_brokerage
from tc_agent.counteroffer import run_counter
from tc_agent.crm.store import get_store, set_deal_status
from tc_agent.mail.providers import get_inbox
from tc_agent.paths import repo_root, transactions_dir
from tc_agent.slug import address_slug


def _addresses(root: Path) -> list[str]:
    found = []
    try:
        for deal in get_store(root).list_deals():
            address = str(deal.get("Property Address") or "").strip()
            if address:
                found.append(address)
    except Exception:
        pass
    base = transactions_dir(root)
    if base.is_dir():
        for folder in base.iterdir():
            offer_path = folder / "offer.json"
            if offer_path.is_file():
                offer = json.loads(offer_path.read_text())
                address = str(offer.get("property_address") or "").strip()
                if address and address not in found:
                    found.append(address)
    return found


def match_address(text: str, addresses: list[str]) -> str | None:
    haystack = re.sub(r"\s+", " ", (text or "").lower())
    hits = [address for address in addresses if address.lower() in haystack]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        hits.sort(key=len, reverse=True)
        return hits[0]
    return None


def _is_completion(message: dict[str, Any]) -> bool:
    text = f"{message.get('subject') or ''} {message.get('body') or ''}".lower()
    sender = str(message.get("from") or "").lower()
    return "docusign" in sender or "completed" in text or "envelope" in text


def _is_counter(message: dict[str, Any]) -> bool:
    text = f"{message.get('subject') or ''} {message.get('body') or ''}".lower()
    return "counter" in text


def check_inbox(root: Path | None = None, *, inbox=None, limit: int = 20) -> dict[str, Any]:
    root = root or repo_root()
    provider = ((load_brokerage(root).get("email") or {}).get("provider"))
    inbox = inbox or get_inbox(provider)
    messages = inbox.fetch_recent(limit)
    addresses = _addresses(root)
    handled = []
    for message in messages:
        blob = f"{message.get('subject') or ''}\n{message.get('body') or ''}"
        address = match_address(blob, addresses)
        if not address:
            handled.append({"id": message.get("id"), "matched": False})
            continue
        folder = transactions_dir(root) / address_slug(address)
        folder.mkdir(parents=True, exist_ok=True)
        saved = []
        for attachment in message.get("attachments") or []:
            name = Path(str(attachment.get("filename") or "attachment.bin")).name
            dest_dir = folder / ("signed" if _is_completion(message) and not _is_counter(message) else "counters")
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / name
            data = attachment.get("bytes") or b""
            if isinstance(data, str):
                data = data.encode("utf-8")
            dest.write_bytes(data)
            saved.append(str(dest))
        action = "noted"
        summary = None
        if _is_counter(message):
            source = folder / "counters" / "incoming-email.txt"
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text(blob)
            if saved:
                source = Path(saved[0])
            summary = run_counter(transaction_dir=folder, source=source)
            try:
                set_deal_status(address, "Counter Received", root)
            except (KeyError, ValueError):
                pass
            action = "counter"
        elif _is_completion(message):
            action = "completion"
        handled.append(
            {
                "id": message.get("id"),
                "matched": True,
                "address": address,
                "action": action,
                "saved": saved,
                "summary": None if summary is None else summary.get("summary"),
            }
        )
    return {"checked": len(messages), "handled": handled, "dry_run": getattr(inbox, "name", "") == "dry-run"}
