"""Turn a plain offer instruction JSON into per-form field values."""

from __future__ import annotations

from typing import Any

from tc_agent.values import date_parts, money, percent_of, truthy


def _get(offer: dict[str, Any], *keys: str, default: Any = "") -> Any:
    for key in keys:
        if key in offer and offer[key] not in (None, ""):
            return offer[key]
    return default


def earnest_amount(offer: dict[str, Any]) -> float | None:
    if offer.get("earnest_money_amount") not in (None, ""):
        try:
            return float(str(offer["earnest_money_amount"]).replace(",", "").replace("$", ""))
        except ValueError:
            return None
    pct = offer.get("earnest_money_percent")
    if pct in (None, "") and isinstance(offer.get("earnest_money"), str) and "%" in str(offer.get("earnest_money")):
        pct = offer.get("earnest_money")
    if pct not in (None, ""):
        return percent_of(offer.get("purchase_price"), pct)
    if offer.get("earnest_money") not in (None, ""):
        try:
            return float(str(offer["earnest_money"]).replace(",", "").replace("$", ""))
        except ValueError:
            return None
    return None


def concession_amount(offer: dict[str, Any]) -> float | None:
    if offer.get("seller_concessions_amount") not in (None, ""):
        try:
            return float(str(offer["seller_concessions_amount"]).replace(",", "").replace("$", ""))
        except ValueError:
            return None
    raw = offer.get("seller_concessions")
    if raw in (None, ""):
        return None
    text = str(raw).strip()
    if text.endswith("%") or (text.replace(".", "", 1).isdigit() and float(text) <= 100 and offer.get("seller_concessions_is_percent")):
        return percent_of(offer.get("purchase_price"), text)
    if text.endswith("%"):
        return percent_of(offer.get("purchase_price"), text)
    try:
        number = float(text.replace("$", "").replace(",", ""))
    except ValueError:
        return None
    # A bare number <= 10 with no dollar sign is treated as a percent when the
    # instruction said "3% seller concessions" and the parser stored 3.
    if number <= 10 and offer.get("seller_concessions_is_percent", True) and "$" not in text:
        # Only treat as percent if the original instruction used a percent, or
        # the dedicated percent flag is set. Default True matches the sample
        # instruction style ("3% seller concessions") when the JSON stores 3.
        if "%" in text or offer.get("seller_concessions_percent") or (
            isinstance(raw, (int, float)) and float(raw) <= 10
        ):
            return percent_of(offer.get("purchase_price"), number)
    return number


def joined_party_names(*names: Any) -> str:
    """Join buyer names for a form line that has only one buyer blank."""
    parts: list[str] = []
    for name in names:
        text = str(name or "").strip()
        if text and text not in parts:
            parts.append(text)
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{parts[0]} and {parts[1]}"
    return ", ".join(parts[:-1]) + ", and " + parts[-1]


def brokerage_defaults(brokerage: dict[str, Any]) -> dict[str, Any]:
    agent = brokerage.get("agent") or {}
    firm = brokerage.get("brokerage") or {}
    return {
        "buyer_brokerage": firm.get("name") or "",
        "buyer_brokerage_address": firm.get("address") or "",
        "buyer_brokerage_license": firm.get("license") or "",
        "buyer_brokerage_phone": firm.get("phone") or "",
        "buyer_agent": agent.get("name") or "",
        "buyer_agent_license": agent.get("license") or "",
        "buyer_agent_phone": agent.get("phone") or "",
        "buyer_agent_email": agent.get("email") or "",
        "compensation_percent": agent.get("compensation_percent") or firm.get("compensation_percent") or "",
    }


def build_context(offer: dict[str, Any], brokerage: dict[str, Any]) -> dict[str, Any]:
    """Canonical values shared by every form mapper."""
    ctx = brokerage_defaults(brokerage)
    ctx.update({k: v for k, v in offer.items() if v is not None})
    price = offer.get("purchase_price")
    earnest = earnest_amount(offer)
    concession = concession_amount(offer)
    closing = date_parts(offer.get("closing_date"))
    offer_date = date_parts(offer.get("offer_date") or offer.get("signed_date"))
    expire = date_parts(offer.get("offer_expires") or offer.get("closing_date"))
    ctx["purchase_price_fmt"] = money(price) if price not in (None, "") else ""
    ctx["earnest_amount"] = earnest
    ctx["earnest_fmt"] = money(earnest) if earnest is not None else ""
    ctx["concession_amount"] = concession
    ctx["concession_fmt"] = money(concession) if concession is not None else ""
    ctx["closing"] = closing
    ctx["offer_date"] = offer_date
    ctx["expire"] = expire
    ctx["property_address"] = _get(offer, "property_address", "address")
    ctx["city"] = _get(offer, "city")
    ctx["zip"] = _get(offer, "zip", "zip_code")
    ctx["county"] = _get(offer, "county")
    ctx["buyer_name"] = _get(offer, "buyer_name", "buyer")
    ctx["buyer_name_2"] = _get(offer, "buyer_name_2")
    # Single buyer-name lines use both names. Signature print-name fields stay per signer.
    ctx["buyer_party_names"] = joined_party_names(ctx["buyer_name"], ctx["buyer_name_2"])
    ctx["seller_name"] = _get(offer, "seller_name", "seller")
    ctx["seller_name_2"] = _get(offer, "seller_name_2")
    ctx["legal_description"] = _get(offer, "legal_description", "property_description")
    ctx["loan_type"] = str(_get(offer, "loan_type", default="conventional")).lower()
    ctx["cash"] = truthy(offer.get("cash")) or ctx["loan_type"] in {"cash", "none"}
    ctx["inspections"] = not truthy(offer.get("waive_inspections"))
    ctx["dual_agency"] = truthy((offer.get("conditions") or {}).get("dual_agency") or offer.get("dual_agency"))
    ctx["third_party_escrow"] = truthy(
        (offer.get("conditions") or {}).get("third_party_escrow") or offer.get("third_party_escrow")
    )
    ctx["special_provisions"] = _get(offer, "special_provisions", default="NONE")
    ctx["mls_name"] = _get(offer, "mls_name", default="")
    ctx["deed_type"] = str(_get(offer, "deed_type", default="general_warranty")).lower()
    ctx["possession"] = str(_get(offer, "possession", default="at_closing")).lower()
    ctx["pcds"] = str(_get(offer, "pcds", default="not_received")).lower()
    ctx["agency"] = str(_get(offer, "agency", default="buyer_broker" if not ctx["dual_agency"] else "dual")).lower()
    ctx["earnest_holder"] = str(_get(offer, "earnest_holder", default="buyer_broker")).lower()
    ctx["fridge_remains"] = offer.get("fridge_remains")
    ctx["offer_expires_time"] = _get(offer, "offer_expires_time", default="5:00")
    ctx["offer_expires_ampm"] = str(_get(offer, "offer_expires_ampm", default="PM")).upper()
    ctx["compensation_percent"] = _get(offer, "compensation_percent", default=ctx.get("compensation_percent") or "")
    return ctx


def values_for_form(form_id: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """Map canonical context onto the field names in that form's field map."""
    mapper = MAPPERS.get(form_id)
    if mapper is None:
        # Brokerage forms: pass through any keys that match field names, plus common aliases.
        return dict(ctx.get("form_values", {}).get(form_id) or {})
    return mapper(ctx)


def _f1(ctx: dict[str, Any]) -> dict[str, Any]:
    closing = ctx["closing"]
    offer_date = ctx["offer_date"]
    expire = ctx["expire"]
    loan = ctx["loan_type"]
    cash = ctx["cash"]
    holder = ctx["earnest_holder"]
    tendered = ctx["earnest_amount"] is not None and not ctx["third_party_escrow"]
    values: dict[str, Any] = {
        "buyer_name": ctx["buyer_party_names"],
        "seller_name": ctx["seller_name"],
        "property_legal_1": ctx["legal_description"] or ctx["property_address"],
        "street_address": ctx["property_address"],
        "city": ctx["city"],
        "zip": ctx["zip"],
        "county": ctx["county"],
        "purchase_price": ctx["purchase_price_fmt"],
        "earnest_tendered": tendered,
        "earnest_amount": ctx["earnest_fmt"] if tendered else "",
        "earnest_holder_listing": tendered and holder == "listing_broker",
        "earnest_holder_buyer": tendered and holder == "buyer_broker",
        "earnest_not_tendered": ctx["earnest_amount"] is not None and not tendered and not ctx["third_party_escrow"],
        "earnest_later_amount": ctx["earnest_fmt"] if (ctx["earnest_amount"] is not None and not tendered) else "",
        "earnest_later_listing": (not tendered) and holder == "listing_broker" and not ctx["third_party_escrow"],
        "earnest_later_buyer_broker": (not tendered) and holder == "buyer_broker" and not ctx["third_party_escrow"],
        "earnest_escrow_attached": ctx["third_party_escrow"],
        "loan_applicable": (not cash),
        "loan_fha": (not cash) and loan == "fha",
        "loan_va": (not cash) and loan == "va",
        "loan_conventional": (not cash) and loan in {"conventional", "conv"},
        "loan_usda_direct": (not cash) and loan == "usda_direct",
        "loan_usda_guaranteed": (not cash) and loan == "usda_guaranteed",
        "loan_unspecified": (not cash) and loan in {"unspecified", "tbd"},
        "appraisal_applicable": truthy(ctx.get("appraisal", True)) and not cash,
        "appraisal_not_applicable": cash or not truthy(ctx.get("appraisal", True)),
        "inspections": ctx["inspections"],
        "inspection_negotiate_days": ctx.get("inspection_negotiate_days") or "3",
        "wdir_buyer": str(ctx.get("wdir") or "buyer").lower() == "buyer",
        "wdir_seller": str(ctx.get("wdir") or "").lower() == "seller",
        "wdir_na": str(ctx.get("wdir") or "").lower() in {"na", "n/a", "not_applicable"},
        "closing_day": closing["day"],
        "closing_month": closing["month"],
        "closing_year": closing["year"],
        "deed_general": ctx["deed_type"] in {"general_warranty", "general", ""},
        "deed_special": ctx["deed_type"] in {"special_warranty", "special"},
        "deed_quitclaim": ctx["deed_type"] in {"quitclaim"},
        "vesting_names": ctx.get("vesting_names") or ctx["buyer_party_names"],
        "seller_contribution": bool(ctx["concession_fmt"]),
        "seller_contribution_amount": ctx["concession_fmt"],
        "possession_at_closing": ctx["possession"] in {"at_closing", "closing", ""},
        "possession_addendum": ctx["possession"] in {"addendum", "pre", "post"},
        "mls_name": ctx["mls_name"],
        "pcds_received": ctx["pcds"] in {"received", "yes"},
        "pcds_not_received": ctx["pcds"] not in {"received", "yes"},
        "buyer_brokerage": ctx["buyer_brokerage"],
        "buyer_agent": ctx["buyer_agent"],
        "buyer_brokerage_address": ctx["buyer_brokerage_address"],
        "buyer_brokerage_license": ctx["buyer_brokerage_license"],
        "buyer_agent_license": ctx["buyer_agent_license"],
        "buyer_brokerage_phone": ctx["buyer_brokerage_phone"],
        "buyer_agent_phone": ctx["buyer_agent_phone"],
        "buyer_agent_email": ctx["buyer_agent_email"],
        "listing_brokerage": ctx.get("listing_brokerage") or "",
        "listing_agent": ctx.get("listing_agent") or "",
        "listing_brokerage_address": ctx.get("listing_brokerage_address") or "",
        "listing_brokerage_license": ctx.get("listing_brokerage_license") or "",
        "listing_agent_license": ctx.get("listing_agent_license") or "",
        "listing_brokerage_phone": ctx.get("listing_brokerage_phone") or "",
        "listing_agent_phone": ctx.get("listing_agent_phone") or "",
        "listing_agent_email": ctx.get("listing_agent_email") or "",
        "agency_seller_only": ctx["agency"] in {"seller_only", "unrepresented"},
        "agency_both": ctx["agency"] in {"buyer_broker", "both", ""} and not ctx["dual_agency"],
        "agency_dual": ctx["dual_agency"] or ctx["agency"] == "dual",
        "agency_buyer_only": ctx["agency"] == "buyer_only",
        "comp_none": str(ctx.get("compensation") or "").lower() == "none",
        "comp_buyer_pays": str(ctx.get("compensation") or "").lower() == "buyer_pays",
        "comp_offset": str(ctx.get("compensation") or "offset").lower() in {"offset", ""},
        "comp_seller_percent_checked": bool(ctx.get("compensation_percent")),
        "comp_seller_percent": ctx.get("compensation_percent") or "",
        "seller_email": ctx.get("seller_email") or "",
        "listing_agent_email_notice": ctx.get("listing_agent_email") or "",
        "buyer_email": ctx.get("buyer_email") or "",
        "buyer_agent_email_notice": ctx["buyer_agent_email"],
        "special_provisions_1": ctx["special_provisions"],
        "offer_expires_time": ctx["offer_expires_time"],
        "offer_expires_am": ctx["offer_expires_ampm"] == "AM",
        "offer_expires_pm": ctx["offer_expires_ampm"] != "AM",
        "offer_expires_date": expire["long"] or closing["long"],
        "attach_dual_agency": ctx["dual_agency"],
        "attach_other": bool(ctx.get("other_attachments")),
        "attach_other_text": ctx.get("other_attachments") or "",
        "buyer_sign_day": offer_date["day"],
        "buyer_sign_month": offer_date["month"],
        "buyer_sign_year": offer_date["year"],
        "buyer_phone": ctx.get("buyer_phone") or "",
        "buyer_phone_2": ctx.get("buyer_phone_2") or "",
    }
    if ctx.get("fridge_remains") is True:
        values["fridge_will"] = True
    elif ctx.get("fridge_remains") is False:
        values["fridge_will_not"] = True
    if ctx.get("ppin"):
        values["ppin_1"] = ctx["ppin"]
    return values


def _f14(ctx: dict[str, Any]) -> dict[str, Any]:
    lines = ctx.get("counter_lines") or []
    if isinstance(lines, str):
        lines = [lines]
    values = {
        "counter_number": ctx.get("counter_number") or "1",
        "property_address_1": ctx["property_address"],
        "property_address_2": ", ".join(p for p in [ctx["city"], ctx.get("state_abbr") or "MS", ctx["zip"]] if p),
        "buyer_name": ctx["buyer_party_names"],
        "seller_name": ctx["seller_name"],
        "offer_date": (ctx.get("original_offer_date") and date_parts(ctx.get("original_offer_date"))["long"])
        or ctx["offer_date"]["long"],
        "expire_date": ctx["expire"]["long"],
        "expire_time": ctx.get("counter_expires_time") or ctx["offer_expires_time"],
        "expire_am": str(ctx.get("counter_expires_ampm") or ctx["offer_expires_ampm"]).upper() == "AM",
        "expire_pm": str(ctx.get("counter_expires_ampm") or ctx["offer_expires_ampm"]).upper() != "AM",
        "sign_day": ctx["offer_date"]["day"],
        "sign_month": ctx["offer_date"]["month"],
        "sign_year": ctx["offer_date"]["year"],
    }
    for i in range(1, 11):
        values[f"term_{i}"] = lines[i - 1] if i - 1 < len(lines) else ""
    return values


def _f27(ctx: dict[str, Any]) -> dict[str, Any]:
    return {
        "broker_name": ctx["buyer_brokerage"],
        "agent_name": ctx["buyer_agent"],
        "buyer_name": ctx["buyer_name"],
        "buyer_name_2": ctx["buyer_name_2"],
        "property_address": ", ".join(
            p for p in [ctx["property_address"], ctx["city"], ctx["zip"]] if p
        ),
    }


def _f10(ctx: dict[str, Any]) -> dict[str, Any]:
    return {
        "seller_name": ctx["seller_name"],
        "buyer_name": ctx["buyer_party_names"],
        "property": ", ".join(p for p in [ctx["property_address"], ctx["city"], ctx["county"]] if p),
        "offer_day": ctx["offer_date"]["long"],
        "offer_month_year": "",
        "brokerage_name": ctx["buyer_brokerage"],
        "licensee_name": ctx["buyer_agent"],
        "licensee_name_2": ctx.get("listing_agent") or "",
        "seller_print": ctx["seller_name"],
        "buyer_print": ctx["buyer_name"],
    }


def _mrec(ctx: dict[str, Any]) -> dict[str, Any]:
    dual = ctx["dual_agency"]
    return {
        "client_seller": False,
        "client_buyer": not dual,
        "client_dual": dual,
        "customer": False,
    }


def _f8a(ctx: dict[str, Any]) -> dict[str, Any]:
    expire = date_parts(ctx.get("agency_expires"))
    return {
        "buyer_name": ctx["buyer_party_names"],
        "buyer_address": ctx.get("buyer_address") or "",
        "buyer_phone_cell": ctx.get("buyer_phone") or "",
        "buyer_email": ctx.get("buyer_email") or "",
        "brokerage_name": ctx["buyer_brokerage"],
        "brokerage_address": ctx["buyer_brokerage_address"],
        "brokerage_phone_cell": ctx["buyer_brokerage_phone"],
        "brokerage_email": ctx.get("brokerage_email") or ctx["buyer_agent_email"],
        "expire_date": expire["iso"],
        "expire_time": ctx.get("agency_expires_time") or "",
        "price_low": money(ctx.get("price_low")) if ctx.get("price_low") else "",
        "price_high": money(ctx.get("price_high")) if ctx.get("price_high") else "",
        "comp_percent_checked": bool(ctx.get("compensation_percent")),
        "comp_percent": ctx.get("compensation_percent") or "",
        "geo_checked": bool(ctx.get("agency_area") or ctx["property_address"]),
        "geo_area": ctx.get("agency_area") or ctx["property_address"],
        "wwreb_attached": True,
        "sign_day": ctx["offer_date"]["day"],
        "sign_month": ctx["offer_date"]["month"],
        "sign_year": ctx["offer_date"]["year"],
        "buyer_print": ctx["buyer_name"],
        "buyer_print_2": ctx["buyer_name_2"],
        "broker_firm": ctx["buyer_brokerage"],
        "broker_print": ctx["buyer_agent"],
    }


def _f45(ctx: dict[str, Any]) -> dict[str, Any]:
    closing = ctx["closing"]
    values = {
        "amendment_number": ctx.get("amendment_number") or "1",
        "contract_date": date_parts(ctx.get("contract_date") or ctx.get("offer_date_raw"))["long"]
        or ctx["offer_date"]["long"],
        "city": ctx["city"],
        "county": ctx["county"],
        "legal_1": ctx["legal_description"] or ctx["property_address"],
        "street_address": ctx["property_address"],
        "city_town": ctx["city"],
        "zip": ctx["zip"],
        "earnest_checked": bool(ctx.get("amend_earnest")),
        "earnest_amount": money(ctx.get("amend_earnest")) if ctx.get("amend_earnest") else "",
        "price_checked": bool(ctx.get("amend_price")),
        "price_amount": money(ctx.get("amend_price")) if ctx.get("amend_price") else "",
        "closing_checked": bool(ctx.get("amend_closing")),
        "closing_day": closing["day"],
        "closing_month": closing["month"],
        "closing_year": closing["year"],
        "other_checked": bool(ctx.get("amendment_text")),
        "sign_day": ctx["offer_date"]["day"],
        "sign_month": ctx["offer_date"]["month"],
        "sign_year": ctx["offer_date"]["year"],
    }
    chunks = _wrap_words(ctx.get("amendment_text") or "", 95)
    for i in range(1, 6):
        values[f"other_{i}"] = chunks[i - 1] if i - 1 < len(chunks) else ""
    return values


def _wrap_words(text: str, width: int) -> list[str]:
    words = str(text).split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = (current + " " + word).strip()
        if len(trial) > width:
            if current:
                lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def _f48(ctx: dict[str, Any]) -> dict[str, Any]:
    d = ctx["offer_date"]
    return {
        "day": d["day"],
        "month": d["month"],
        "year": d["year"],
        "buyer_name": ctx["buyer_party_names"],
        "responsible_broker": ctx["buyer_brokerage"],
        "escrow_agent": ctx.get("escrow_agent") or "",
        "contract_date": d["long"],
        "property": ctx["property_address"],
        "earnest_amount": ctx["earnest_fmt"],
        "buyer_print": ctx["buyer_name"],
        "seller_print": ctx["seller_name"],
    }


def _f50a(ctx: dict[str, Any]) -> dict[str, Any]:
    return {
        "amendment_number": ctx.get("amendment_number") or "1",
        "buyer_name": ctx["buyer_party_names"],
        "broker_name": ctx["buyer_brokerage"],
        "agreement_date": date_parts(ctx.get("agency_date"))["long"],
        "property_checked": bool(ctx["property_address"]),
        "property": ctx["property_address"],
        "property_2": "",
        "other_checked": bool(ctx.get("amendment_text")),
        "other_1": ctx.get("amendment_text") or "",
        "sign_day": ctx["offer_date"]["day"],
        "sign_month": ctx["offer_date"]["month"],
        "sign_year": ctx["offer_date"]["year"],
        "buyer_print": ctx["buyer_name"],
        "buyer_print_2": ctx["buyer_name_2"],
        "broker_firm": ctx["buyer_brokerage"],
        "broker_print": ctx["buyer_agent"],
    }


def _addendum(ctx: dict[str, Any]) -> dict[str, Any]:
    body = ctx.get("addendum_text") or ctx.get("special_provisions") or ""
    lines = []
    if body:
        # Split into roughly line-sized chunks for the blank body.
        words = str(body).split()
        current = ""
        for word in words:
            trial = (current + " " + word).strip()
            if len(trial) > 95:
                lines.append(current)
                current = word
            else:
                current = trial
        if current:
            lines.append(current)
    values = {
        "addendum_number": ctx.get("addendum_number") or "1",
        "contract_date": ctx["offer_date"]["long"],
        "seller_name": ctx["seller_name"],
        "buyer_name": ctx["buyer_party_names"],
        "property_address": ctx["property_address"],
    }
    for i in range(1, 16):
        values[f"body_{i}"] = lines[i - 1] if i - 1 < len(lines) else ""
    return values


MAPPERS = {
    "f1-contract": _f1,
    "f14-counter": _f14,
    "f27-buyer-disclosure": _f27,
    "f10-dual-agency": _f10,
    "mrec-working-with-broker": _mrec,
    "f8a-exclusive-buyer-agency": _f8a,
    "f45-amendment": _f45,
    "f48-earnest-escrow": _f48,
    "f50a-buyer-agency-amendment": _f50a,
    "blank-addendum": _addendum,
}
