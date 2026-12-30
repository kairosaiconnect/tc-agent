"""Local JSON CRM. A missing file starts as an empty store."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from tc_agent.crm.schema import DEAL_STATUSES


class LocalStore:
    name = "local"

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.is_file():
            self._write({"clients": [], "agents": [], "deals": []})

    def _read(self) -> dict[str, Any]:
        return json.loads(self.path.read_text())

    def _write(self, data: dict[str, Any]) -> None:
        self.path.write_text(json.dumps(data, indent=2))

    def list_clients(self) -> list[dict[str, Any]]:
        return list(self._read().get("clients") or [])

    def list_agents(self) -> list[dict[str, Any]]:
        return list(self._read().get("agents") or [])

    def list_deals(self) -> list[dict[str, Any]]:
        return list(self._read().get("deals") or [])

    def upsert_client(self, record: dict[str, Any]) -> dict[str, Any]:
        return self._upsert("clients", record, "Name")

    def upsert_agent(self, record: dict[str, Any]) -> dict[str, Any]:
        return self._upsert("agents", record, "Name")

    def upsert_deal(self, record: dict[str, Any]) -> dict[str, Any]:
        status = record.get("Status") or "Drafting"
        if status not in DEAL_STATUSES:
            raise ValueError(f"Unknown deal status: {status}")
        record = {**record, "Status": status}
        return self._upsert("deals", record, "Property Address")

    def set_deal_status(self, address: str, status: str) -> dict[str, Any]:
        if status not in DEAL_STATUSES:
            raise ValueError(f"Unknown deal status: {status}")
        data = self._read()
        for deal in data.get("deals") or []:
            if str(deal.get("Property Address") or "").strip().lower() == address.strip().lower():
                deal["Status"] = status
                self._write(data)
                return deal
        raise KeyError(f"No deal for {address}")

    def find_deal(self, address: str) -> dict[str, Any] | None:
        needle = address.strip().lower()
        for deal in self.list_deals():
            if str(deal.get("Property Address") or "").strip().lower() == needle:
                return deal
        return None

    def _upsert(self, collection: str, record: dict[str, Any], key: str) -> dict[str, Any]:
        data = self._read()
        rows = data.setdefault(collection, [])
        record = dict(record)
        record.setdefault("id", str(uuid.uuid4()))
        needle = str(record.get(key) or "").strip().lower()
        for index, existing in enumerate(rows):
            same_id = record.get("id") and existing.get("id") == record.get("id")
            same_key = needle and str(existing.get(key) or "").strip().lower() == needle
            if same_id or same_key:
                merged = {**existing, **record, "id": existing.get("id") or record["id"]}
                rows[index] = merged
                self._write(data)
                return merged
        rows.append(record)
        self._write(data)
        return record
