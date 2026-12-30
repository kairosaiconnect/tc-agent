"""Choose the CRM provider and run lookup, deal, and status commands."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from tc_agent.config_loader import load_brokerage
from tc_agent.crm.local import LocalStore
from tc_agent.crm.mapping import offer_from_records
from tc_agent.crm.match import lookup_by_name
from tc_agent.crm.notion import NotionStore
from tc_agent.crm.schema import DEAL_STATUSES
from tc_agent.paths import repo_root, transactions_dir
from tc_agent.slug import address_slug


def crm_provider_name(provider: str | None = None) -> str:
    """Return the CRM provider. A blank CRM_PROVIDER leaves brokerage.yaml in charge."""
    env_name = (os.environ.get("CRM_PROVIDER") or "").strip().lower()
    if env_name:
        return env_name
    return (provider or "local").strip().lower() or "local"


def get_store(root: Path | None = None):
    root = root or repo_root()
    brokerage = load_brokerage(root)
    crm = brokerage.get("crm") or {}
    provider = crm_provider_name(crm.get("provider"))
    if provider == "notion":
        return NotionStore()
    path = Path(crm.get("local_path") or "crm/store.json")
    if not path.is_absolute():
        path = root / path
    return LocalStore(path)


def lookup_client(name: str, root: Path | None = None) -> dict[str, Any]:
    return lookup_by_name(name, get_store(root).list_clients())


def lookup_agent(name: str, root: Path | None = None) -> dict[str, Any]:
    return lookup_by_name(name, get_store(root).list_agents())


def _clean_record(payload: dict[str, Any], allowed: tuple[str, ...], required: str) -> dict[str, Any]:
    record = {}
    for key in allowed:
        if key in payload and payload[key] not in (None, ""):
            record[key] = payload[key]
        snake = key.lower().replace(" ", "_").replace("-", "_")
        if snake in payload and payload[snake] not in (None, "") and key not in record:
            record[key] = payload[snake]
    name = str(record.get(required) or payload.get("name") or "").strip()
    if not name:
        raise ValueError(f"A record needs {required}")
    record[required] = name
    return record


def add_client(payload: dict[str, Any], root: Path | None = None) -> dict[str, Any]:
    from tc_agent.crm.schema import CLIENT_PROPERTIES

    record = _clean_record(payload, tuple(CLIENT_PROPERTIES), "Name")
    record.setdefault("Client Type", "Buyer")
    record.setdefault("Status", "Active")
    saved = get_store(root).upsert_client(record)
    return {"saved": True, "client": saved}


def add_agent(payload: dict[str, Any], root: Path | None = None) -> dict[str, Any]:
    from tc_agent.crm.schema import AGENT_PROPERTIES

    record = _clean_record(payload, tuple(AGENT_PROPERTIES), "Name")
    saved = get_store(root).upsert_agent(record)
    return {"saved": True, "agent": saved}


def _resolve(lookup: dict[str, Any], label: str) -> dict[str, Any]:
    if lookup.get("status") == "found":
        return lookup["record"]
    if lookup.get("status") == "ambiguous":
        names = [item.get("Name") for item in lookup.get("matches") or []]
        raise RuntimeError(f"Ambiguous {label}: {', '.join(str(n) for n in names)}. Ask which one.")
    raise KeyError(f"No {label} matched")


def start_or_update_deal(payload: dict[str, Any], root: Path | None = None) -> dict[str, Any]:
    root = root or repo_root()
    store = get_store(root)
    address = str(payload.get("Property Address") or payload.get("property_address") or "").strip()
    if not address:
        raise ValueError("A deal needs Property Address")
    client = None
    agent = None
    client_name = payload.get("client_name") or payload.get("Client Name")
    agent_name = payload.get("listing_agent_name") or payload.get("Listing Agent Name")
    if client_name:
        client = _resolve(lookup_by_name(str(client_name), store.list_clients()), "client")
    if agent_name:
        agent = _resolve(lookup_by_name(str(agent_name), store.list_agents()), "listing agent")
    existing = store.find_deal(address) or {}
    deal = {**existing, **{k: v for k, v in payload.items() if k[:1].isupper() or k in {"Status", "Notes"}}}
    deal["Property Address"] = address
    deal.setdefault("Status", "Drafting")
    if client and client.get("id"):
        deal["Client"] = [client["id"]]
        deal["client_name"] = client.get("Name")
    if agent and agent.get("id"):
        deal["Listing Agent"] = [agent["id"]]
        deal["listing_agent_name"] = agent.get("Name")
    saved = store.upsert_deal(deal)
    offer = offer_from_records(saved if isinstance(saved, dict) else deal, client, agent)
    folder = transactions_dir(root) / address_slug(address)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "offer.json").write_text(json.dumps(offer, indent=2))
    (folder / "deal.json").write_text(json.dumps({"deal": saved, "client": client, "agent": agent}, indent=2))
    return {"deal": saved, "offer": offer, "folder": str(folder), "client": client, "agent": agent}


def set_deal_status(address: str, status: str, root: Path | None = None) -> dict[str, Any]:
    if status not in DEAL_STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(DEAL_STATUSES)}")
    root = root or repo_root()
    saved = get_store(root).set_deal_status(address, status)
    folder = transactions_dir(root) / address_slug(address)
    deal_path = folder / "deal.json"
    if deal_path.is_file():
        data = json.loads(deal_path.read_text())
        deal = data.get("deal") or {}
        deal["Status"] = status
        data["deal"] = deal
        deal_path.write_text(json.dumps(data, indent=2))
    return saved


def sync_status_for_folder(folder: Path, status: str, root: Path | None = None) -> dict[str, Any] | None:
    offer_path = folder / "offer.json"
    if not offer_path.is_file():
        return None
    offer = json.loads(offer_path.read_text())
    address = offer.get("property_address")
    if not address:
        return None
    try:
        return set_deal_status(str(address), status, root)
    except (KeyError, RuntimeError, ValueError):
        return None
