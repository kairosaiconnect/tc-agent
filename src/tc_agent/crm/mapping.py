"""Map CRM records onto the existing offer JSON fields."""

from __future__ import annotations

from typing import Any

from tc_agent.crm.schema import AGENT_TO_OFFER, CLIENT_TO_OFFER, DEAL_TO_OFFER


def _copy(source: dict[str, Any], mapping: dict[str, str], offer: dict[str, Any]) -> None:
    for src, dest in mapping.items():
        value = source.get(src)
        if value not in (None, ""):
            offer[dest] = value


def offer_from_records(
    deal: dict[str, Any],
    client: dict[str, Any] | None = None,
    agent: dict[str, Any] | None = None,
) -> dict[str, Any]:
    offer: dict[str, Any] = {"step": "initial_offer"}
    _copy(deal, DEAL_TO_OFFER, offer)
    if client:
        _copy(client, CLIENT_TO_OFFER, offer)
        offer["client_type"] = client.get("Client Type") or ""
        offer["client_status"] = client.get("Status") or ""
    if agent:
        _copy(agent, AGENT_TO_OFFER, offer)
    year = offer.get("year_built")
    try:
        if year not in (None, "") and int(float(year)) < 1978:
            offer.setdefault("conditions", {})
            offer["conditions"]["built_before_1978"] = True
    except (TypeError, ValueError):
        pass
    offer["conditions_confirmed"] = False
    return offer
