"""Notion CRM provider. Dry-run when NOTION_TOKEN or database ids are missing."""

from __future__ import annotations

import os
from typing import Any

from tc_agent.crm.schema import (
    AGENT_PROPERTIES,
    CLIENT_PROPERTIES,
    CLIENT_STATUS_OPTIONS,
    CLIENT_TYPES,
    DEAL_STATUSES,
)
from tc_agent.esign.base import http_json
from tc_agent.values import percent_of

MONEY_FIELDS = {"Earnest Money", "Seller Concessions", "Offer Price", "Pre-Approval Amount"}

NOTION_VERSION = "2022-06-28"
API = "https://api.notion.com/v1"


def _plain(prop: dict[str, Any] | None) -> Any:
    if not prop:
        return ""
    kind = prop.get("type")
    if kind == "title":
        return "".join(part.get("plain_text") or "" for part in prop.get("title") or [])
    if kind == "rich_text":
        return "".join(part.get("plain_text") or "" for part in prop.get("rich_text") or [])
    if kind == "email":
        return prop.get("email") or ""
    if kind == "phone_number":
        return prop.get("phone_number") or ""
    if kind == "number":
        return prop.get("number")
    if kind == "select":
        selected = prop.get("select") or {}
        return selected.get("name") or ""
    if kind == "date":
        date = prop.get("date") or {}
        return date.get("start") or ""
    if kind == "relation":
        return [item.get("id") for item in prop.get("relation") or [] if item.get("id")]
    return ""


def page_to_record(page: dict[str, Any]) -> dict[str, Any]:
    props = page.get("properties") or {}
    record = {"id": page.get("id")}
    for name, prop in props.items():
        record[name] = _plain(prop)
    return record


def _rich(value: Any) -> list[dict[str, Any]]:
    text = "" if value is None else str(value)
    return [{"type": "text", "text": {"content": text}}] if text else []


def money_amount(value: Any, offer_price: Any = None, *, concessions: bool = False) -> float:
    """Turn a percent or dollar value into a dollar amount."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
        text = str(value)
    else:
        text = str(value).strip()
        if text.endswith("%"):
            amount = percent_of(offer_price, text)
            if amount is None:
                raise ValueError(f"Cannot convert {value!r} to dollars without an offer price")
            return float(amount)
        number = float(text.replace("$", "").replace(",", ""))
    if concessions and number <= 10 and "$" not in text and "%" not in text:
        amount = percent_of(offer_price, number)
        if amount is None:
            raise ValueError(f"Cannot convert concession {value!r} to dollars without an offer price")
        return float(amount)
    if isinstance(value, str) and value.strip().endswith("%"):
        amount = percent_of(offer_price, value)
        if amount is None:
            raise ValueError(f"Cannot convert {value!r} to dollars without an offer price")
        return float(amount)
    return number


def record_to_properties(
    record: dict[str, Any],
    schema: dict[str, str],
    live_types: dict[str, str] | None = None,
) -> dict[str, Any]:
    props: dict[str, Any] = {}
    for name, fallback in schema.items():
        if name not in record or record.get(name) in (None, ""):
            continue
        kind = (live_types or {}).get(name) or fallback
        value = record[name]
        if kind == "title":
            props[name] = {"title": _rich(value)}
        elif kind == "rich_text":
            props[name] = {"rich_text": _rich(value)}
        elif kind == "email":
            props[name] = {"email": str(value)}
        elif kind == "phone_number":
            props[name] = {"phone_number": str(value)}
        elif kind == "number":
            if name in {"Earnest Money", "Seller Concessions"}:
                amount = money_amount(
                    value,
                    record.get("Offer Price"),
                    concessions=name == "Seller Concessions",
                )
            else:
                amount = float(str(value).replace("$", "").replace(",", ""))
            props[name] = {"number": amount}
        elif kind == "select":
            props[name] = {"select": {"name": str(value)}}
        elif kind == "date":
            props[name] = {"date": {"start": str(value)[:10]}}
        elif kind == "relation":
            ids = value if isinstance(value, list) else [value]
            props[name] = {"relation": [{"id": item} for item in ids if item]}
    return props


def database_payload(title: str, parent_page_id: str, properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "parent": {"type": "page_id", "page_id": parent_page_id},
        "title": [{"type": "text", "text": {"content": title}}],
        "properties": properties,
    }


def clients_schema() -> dict[str, Any]:
    props: dict[str, Any] = {}
    for name, kind in CLIENT_PROPERTIES.items():
        if name == "Client Type":
            props[name] = {"select": {"options": [{"name": item} for item in CLIENT_TYPES]}}
        elif name == "Status":
            props[name] = {"select": {"options": [{"name": item} for item in CLIENT_STATUS_OPTIONS]}}
        else:
            props[name] = {kind: {}}
    return props


def agents_schema() -> dict[str, Any]:
    return {name: {kind: {}} for name, kind in AGENT_PROPERTIES.items()}


def deals_schema(clients_id: str, agents_id: str) -> dict[str, Any]:
    return {
        "Property Address": {"title": {}},
        "Client": {"relation": {"database_id": clients_id, "single_property": {}}},
        "Listing Agent": {"relation": {"database_id": agents_id, "single_property": {}}},
        "City": {"rich_text": {}},
        "Zip": {"rich_text": {}},
        "County": {"rich_text": {}},
        "Legal Description": {"rich_text": {}},
        "Year Built": {"number": {}},
        "Seller Name": {"rich_text": {}},
        "Offer Price": {"number": {"format": "dollar"}},
        "Earnest Money": {"number": {"format": "dollar"}},
        "Closing Date": {"date": {}},
        "Seller Concessions": {"number": {"format": "dollar"}},
        "Offer Expiration": {"date": {}},
        "Status": {"select": {"options": [{"name": item} for item in DEAL_STATUSES]}},
        "Notes": {"rich_text": {}},
    }


class NotionStore:
    name = "notion"

    def __init__(self) -> None:
        self.token = os.environ.get("NOTION_TOKEN", "").strip()
        self.clients_id = os.environ.get("NOTION_CLIENTS_DATABASE_ID", "").strip()
        self.agents_id = os.environ.get("NOTION_AGENTS_DATABASE_ID", "").strip()
        self.deals_id = os.environ.get("NOTION_DEALS_DATABASE_ID", "").strip()
        self._types: dict[str, dict[str, str]] = {}

    def configured(self) -> bool:
        return bool(self.token and self.clients_id and self.agents_id and self.deals_id)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Notion-Version": NOTION_VERSION,
            "Accept": "application/json",
        }

    def _property_types(self, database_id: str) -> dict[str, str]:
        if database_id in self._types:
            return self._types[database_id]
        result = http_json("GET", f"{API}/databases/{database_id}", headers=self._headers())
        types = {
            name: str(prop.get("type") or "")
            for name, prop in (result.get("properties") or {}).items()
        }
        self._types[database_id] = types
        return types

    def _query(self, database_id: str) -> list[dict[str, Any]]:
        if not self.configured():
            return []
        rows: list[dict[str, Any]] = []
        cursor = None
        while True:
            payload: dict[str, Any] = {"page_size": 100}
            if cursor:
                payload["start_cursor"] = cursor
            result = http_json(
                "POST",
                f"{API}/databases/{database_id}/query",
                headers=self._headers(),
                payload=payload,
            )
            rows.extend(page_to_record(page) for page in result.get("results") or [])
            if not result.get("has_more"):
                break
            cursor = result.get("next_cursor")
        return rows

    def list_clients(self) -> list[dict[str, Any]]:
        return self._query(self.clients_id)

    def list_agents(self) -> list[dict[str, Any]]:
        return self._query(self.agents_id)

    def list_deals(self) -> list[dict[str, Any]]:
        return self._query(self.deals_id)

    def find_deal(self, address: str) -> dict[str, Any] | None:
        needle = address.strip().lower()
        for deal in self.list_deals():
            if str(deal.get("Property Address") or "").strip().lower() == needle:
                return deal
        return None

    def _create_or_update(self, database_id: str, record: dict[str, Any], schema: dict[str, str], title_key: str) -> dict[str, Any]:
        if not self.configured():
            return {"dry_run": True, "record": record}
        existing = None
        needle = str(record.get(title_key) or "").strip().lower()
        for row in self._query(database_id):
            if str(row.get(title_key) or "").strip().lower() == needle:
                existing = row
                break
        props = record_to_properties(record, schema, self._property_types(database_id))
        if existing and existing.get("id"):
            result = http_json(
                "PATCH",
                f"{API}/pages/{existing['id']}",
                headers=self._headers(),
                payload={"properties": props},
            )
        else:
            result = http_json(
                "POST",
                f"{API}/pages",
                headers=self._headers(),
                payload={"parent": {"database_id": database_id}, "properties": props},
            )
        return page_to_record(result)

    def upsert_client(self, record: dict[str, Any]) -> dict[str, Any]:
        return self._create_or_update(self.clients_id, record, CLIENT_PROPERTIES, "Name")

    def upsert_agent(self, record: dict[str, Any]) -> dict[str, Any]:
        return self._create_or_update(self.agents_id, record, AGENT_PROPERTIES, "Name")

    def upsert_deal(self, record: dict[str, Any]) -> dict[str, Any]:
        schema = {
            "Property Address": "title",
            "Client": "relation",
            "Listing Agent": "relation",
            "City": "rich_text",
            "Zip": "rich_text",
            "County": "rich_text",
            "Legal Description": "rich_text",
            "Year Built": "number",
            "Seller Name": "rich_text",
            "Offer Price": "number",
            "Earnest Money": "number",
            "Closing Date": "date",
            "Seller Concessions": "number",
            "Offer Expiration": "date",
            "Status": "select",
            "Notes": "rich_text",
        }
        status = record.get("Status") or "Drafting"
        if status not in DEAL_STATUSES:
            raise ValueError(f"Unknown deal status: {status}")
        return self._create_or_update(self.deals_id, {**record, "Status": status}, schema, "Property Address")

    def set_deal_status(self, address: str, status: str) -> dict[str, Any]:
        deal = self.find_deal(address)
        if not deal:
            raise KeyError(f"No deal for {address}")
        deal["Status"] = status
        return self.upsert_deal(deal)


def setup_databases(*, parent_page_id: str, dry_run: bool = False) -> dict[str, Any]:
    token = os.environ.get("NOTION_TOKEN", "").strip()
    parent = parent_page_id or os.environ.get("NOTION_PARENT_PAGE_ID", "").strip()
    preview = {
        "clients": database_payload("Clients", parent or "<page id>", clients_schema()),
        "agents": database_payload("Agents", parent or "<page id>", agents_schema()),
        "deals": "Created after Clients and Agents, with relations to those databases.",
    }
    if dry_run or not token or not parent:
        return {
            "dry_run": True,
            "reason": "Set NOTION_TOKEN and NOTION_PARENT_PAGE_ID, and share that page with the integration.",
            "request": preview,
        }
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Accept": "application/json",
    }
    clients = http_json("POST", f"{API}/databases", headers=headers, payload=database_payload("Clients", parent, clients_schema()))
    agents = http_json("POST", f"{API}/databases", headers=headers, payload=database_payload("Agents", parent, agents_schema()))
    deals = http_json(
        "POST",
        f"{API}/databases",
        headers=headers,
        payload=database_payload("Deals", parent, deals_schema(clients["id"], agents["id"])),
    )
    return {
        "dry_run": False,
        "NOTION_CLIENTS_DATABASE_ID": clients.get("id"),
        "NOTION_AGENTS_DATABASE_ID": agents.get("id"),
        "NOTION_DEALS_DATABASE_ID": deals.get("id"),
    }
