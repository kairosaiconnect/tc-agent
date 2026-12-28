#!/usr/bin/env python3
"""Write Mississippi buyer field maps.

Coordinates only. No form text. Origin top-left, PDF points.
y for text is the baseline, placed just above the underline.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "state-packs" / "mississippi" / "buyer" / "maps"


def baseline(line_y: float, size: float = 9) -> float:
    return round(line_y - 2.0, 1)


def text(page, x, line_y, width, required=False, size=9, ftype="text"):
    return {
        "page": page,
        "x": round(x, 1),
        "y": baseline(line_y, size),
        "font_size": size,
        "max_width": round(width, 1),
        "type": ftype,
        "required": required,
    }


def box(page, x, y, required=False, size=9):
    return {
        "page": page,
        "x": round(x, 1),
        "y": round(y, 1),
        "font_size": 8,
        "max_width": size,
        "type": "checkbox",
        "checkbox_size": size,
        "required": required,
    }


def sig(id_, role, kind, page, x, y, w, h, when="send", required=True):
    return {
        "id": id_,
        "role": role,
        "kind": kind,
        "page": page,
        "x": round(x, 1),
        "y": round(y, 1),
        "w": round(w, 1),
        "h": round(h, 1),
        "required": required,
        "when": when,
    }


def write(name: str, pages: int, fields: dict, signatures: list) -> None:
    payload = {
        "form_id": name,
        "pages": pages,
        "page_width": 612,
        "page_height": 792,
        "origin": "top-left",
        "units": "pt",
        "fields": fields,
        "signatures": signatures,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.yaml").write_text(yaml.safe_dump(payload, sort_keys=False))
    print(f"wrote {name}: {len(fields)} fields, {len(signatures)} sign spots")


def f1():
    fields = {
        "buyer_name": text(1, 148, 157.5, 420, True),
        "seller_name": text(1, 82, 169.0, 488, False),
        "property_legal_1": text(1, 186, 204.0, 384, True),
        "property_legal_2": text(1, 56, 215.5, 514, False),
        "street_address": text(1, 56, 227.1, 188, True, 8),
        "city": text(1, 257, 227.1, 90, True, 8),
        "zip": text(1, 360, 227.1, 46, False, 8),
        "county": text(1, 424, 227.1, 94, True, 8),
        "ppin_1": text(1, 286, 247.7, 88, False, 8),
        "ppin_2": text(1, 385, 247.7, 84, False, 8),
        "ppin_3": text(1, 480, 247.7, 92, False, 8),
        "drapes_remain": box(1, 533.7, 284.2),
        "fridge_will": box(1, 259.4, 364.7),
        "fridge_will_not": box(1, 299.8, 364.7),
        "purchase_price": text(1, 336, 397.7, 154, True, 9, "money"),
        "earnest_tendered": box(1, 72.0, 445.6),
        "earnest_amount": text(1, 221, 455.1, 72, False, 8, "money"),
        "earnest_holder_listing": box(1, 453.7, 445.6),
        "earnest_holder_buyer": box(1, 530.6, 445.6),
        "earnest_not_tendered": box(1, 72.0, 520.6),
        "earnest_later_amount": text(1, 280, 541.6, 68, False, 8, "money"),
        "earnest_later_listing": box(1, 503.9, 532.1),
        "earnest_later_buyer_broker": box(1, 54.0, 543.6),
        "earnest_escrow_attached": box(1, 72.0, 618.7),
        "loan_applicable": box(2, 191.5, 153.6),
        "loan_fha": box(2, 72.0, 164.9),
        "loan_va": box(2, 72.0, 176.1),
        "loan_conventional": box(2, 72.0, 187.3),
        "loan_usda_direct": box(2, 72.0, 198.6),
        "loan_usda_guaranteed": box(2, 72.0, 209.9),
        "loan_renovation": box(2, 72.0, 221.1),
        "loan_renovation_type": text(2, 282, 230.7, 164, False, 8),
        "loan_other": box(2, 72.0, 232.4),
        "loan_other_text": text(2, 116, 241.9, 330, False, 8),
        "loan_unspecified": box(2, 72.0, 243.7),
        "appraisal_applicable": box(2, 195.2, 615.7),
        "appraisal_not_applicable": box(2, 266.2, 615.7),
        "sale_without_warranty": box(2, 54.0, 672.7),
        "inspections": box(3, 54.0, 70.8, True),
        "inspection_negotiate_days": text(3, 555, 279.9, 20, False, 8),
        "wdir_na": box(3, 322.5, 454.3),
        "wdir_buyer": box(3, 401.2, 454.3),
        "wdir_seller": box(3, 445.9, 454.3),
        "closing_day": text(4, 130, 129.3, 30, True, 8),
        "closing_month": text(4, 194, 129.3, 90, True, 8),
        "closing_year": text(4, 295, 129.3, 40, True, 8),
        "deed_general": box(4, 328.1, 142.8),
        "deed_special": box(4, 460.0, 142.8),
        "deed_assignment": box(4, 54.0, 154.3),
        "deed_quitclaim": box(4, 166.8, 154.3),
        "vesting_names": text(4, 56, 175.3, 510, True, 8),
        "propane_prorate": box(4, 445.0, 303.8),
        "seller_contribution": box(4, 72.0, 326.8),
        "seller_contribution_amount": text(4, 488, 336.3, 84, False, 8, "money"),
        "possession_at_closing": box(4, 72.0, 372.8, True),
        "possession_addendum": box(4, 72.0, 384.2),
        "mls_name": text(4, 490, 428.8, 82, False, 7),
        "pcds_received": box(4, 54.0, 453.9),
        "pcds_not_received": box(4, 54.0, 476.8),
        "buyer_brokerage": text(5, 158, 313.4, 148, True, 8),
        "buyer_agent": text(5, 384, 313.4, 188, True, 8),
        "buyer_brokerage_address": text(5, 192, 324.8, 378, False, 8),
        "buyer_brokerage_license": text(5, 208, 336.3, 98, False, 8),
        "buyer_agent_license": text(5, 435, 336.3, 136, False, 8),
        "buyer_brokerage_phone": text(5, 185, 347.8, 120, False, 8),
        "buyer_agent_phone": text(5, 412, 347.8, 158, False, 8),
        "buyer_agent_email": text(5, 144, 359.3, 426, False, 8),
        "listing_brokerage": text(5, 156, 379.9, 150, False, 8),
        "listing_agent": text(5, 382, 379.9, 188, False, 8),
        "listing_brokerage_address": text(5, 190, 391.4, 380, False, 8),
        "listing_brokerage_license": text(5, 206, 402.8, 100, False, 8),
        "listing_agent_license": text(5, 433, 402.8, 138, False, 8),
        "listing_brokerage_phone": text(5, 183, 414.3, 122, False, 8),
        "listing_agent_phone": text(5, 410, 414.3, 160, False, 8),
        "listing_agent_email": text(5, 142, 426.4, 428, False, 8),
        "agency_seller_only": box(5, 54.0, 439.3),
        "agency_both": box(5, 54.0, 450.9),
        "agency_dual": box(5, 54.0, 462.3),
        "agency_buyer_only": box(5, 54.0, 485.3),
        "comp_none": box(5, 72.0, 577.3),
        "comp_buyer_pays": box(5, 72.0, 588.7),
        "comp_offset": box(5, 72.0, 600.3),
        "comp_seller_percent_checked": box(5, 86.4, 640.9),
        "comp_seller_percent": text(5, 103, 650.4, 56, False, 8),
        "comp_seller_dollar_checked": box(5, 86.4, 652.4),
        "comp_seller_dollar": text(5, 110, 661.9, 140, False, 8, "money"),
        "comp_listing_percent_checked": box(5, 86.4, 681.3),
        "comp_listing_percent": text(5, 103, 690.8, 56, False, 8),
        "comp_listing_dollar_checked": box(5, 86.4, 692.8),
        "comp_listing_dollar": text(5, 110, 702.3, 140, False, 8, "money"),
        "seller_email": text(6, 110, 477.8, 460, False, 8),
        "listing_agent_email_notice": text(6, 141, 489.3, 428, False, 8),
        "buyer_email": text(6, 110, 500.8, 460, False, 8),
        "buyer_agent_email_notice": text(6, 137, 512.3, 432, False, 8),
        "special_provisions_1": text(6, 56, 619.9, 514, True, 8),
        "special_provisions_2": text(6, 56, 634.3, 514, False, 8),
        "special_provisions_3": text(6, 56, 648.8, 514, False, 8),
        "special_provisions_4": text(6, 56, 663.3, 514, False, 8),
        "special_provisions_5": text(6, 56, 677.9, 514, False, 8),
        "special_provisions_6": text(6, 56, 692.4, 514, False, 8),
        "offer_expires_time": text(7, 278, 48.2, 48, True, 8),
        "offer_expires_am": box(7, 367.4, 38.7),
        "offer_expires_pm": box(7, 406.3, 38.7),
        "offer_expires_date": text(7, 56, 59.8, 140, True, 8),
        "attach_dual_agency": box(7, 54.0, 96.8),
        "attach_lead_paint": box(7, 297.0, 96.8),
        "attach_repair": box(7, 54.0, 108.3),
        "attach_option": box(7, 297.0, 108.3),
        "attach_refusal": box(7, 54.0, 119.7),
        "attach_backup": box(7, 297.0, 119.7),
        "attach_pre_possession": box(7, 54.0, 131.3),
        "attach_va_fha": box(7, 297.0, 131.3),
        "attach_post_possession": box(7, 54.0, 142.8),
        "attach_fha_hud": box(7, 297.0, 142.8),
        "attach_other": box(7, 54.0, 154.3),
        "attach_other_text": text(7, 96, 163.8, 350, False, 8),
        "buyer_sign_day": text(7, 118, 286.4, 24, False, 8),
        "buyer_sign_month": text(7, 179, 286.4, 88, False, 8),
        "buyer_sign_year": text(7, 277, 286.4, 36, False, 8),
        "buyer_sign_time": text(7, 332, 286.4, 56, False, 8),
        "buyer_sign_am": box(7, 394.1, 276.8),
        "buyer_sign_pm": box(7, 429.1, 276.8),
        "buyer_phone": text(7, 86, 320.8, 214, False, 8),
        "buyer_phone_2": text(7, 351, 320.8, 218, False, 8),
    }
    signatures = [
        sig("buyer_1_signature", "Buyer", "signature", 7, 92, 288, 216, 18, "send"),
        sig("buyer_2_signature", "Buyer2", "signature", 7, 356, 288, 216, 18, "send", False),
        sig("seller_1_signature", "Seller", "signature", 7, 94, 386, 214, 18, "later"),
        sig("seller_2_signature", "Seller2", "signature", 7, 358, 386, 214, 18, "later", False),
        sig("seller_counter_1", "Seller", "signature", 7, 94, 486, 214, 17, "later", False),
        sig("seller_reject_1", "Seller", "signature", 7, 94, 576, 214, 25, "later", False),
        sig("seller_backup_1", "Seller", "signature", 7, 94, 666, 214, 17, "later", False),
    ]
    write("f1-contract", 7, fields, signatures)


def f14():
    fields = {
        "counter_number": text(1, 358, 75.5, 96, True),
        "property_address_1": text(1, 56, 169.0, 514, True),
        "property_address_2": text(1, 56, 180.5, 514, False),
        "buyer_name": text(1, 146, 192.0, 380, True),
        "seller_name": text(1, 56, 203.5, 490, False),
        "offer_date": text(1, 80, 215.1, 136, False, 8),
        "expire_date": text(1, 68, 388.5, 148, True, 8),
        "expire_time": text(1, 258, 388.5, 54, True, 8),
        "expire_am": box(1, 320.1, 379.0),
        "expire_pm": box(1, 362.5, 379.0),
        "sign_day": text(1, 118, 476.1, 24, False, 8),
        "sign_month": text(1, 179, 476.1, 84, False, 8),
        "sign_year": text(1, 273, 476.1, 34, False, 8),
        "sign_time": text(1, 327, 476.1, 40, False, 8),
        "sign_am": box(1, 371.6, 466.6),
        "sign_pm": box(1, 406.9, 466.6),
    }
    for i, y in enumerate([226.5, 238.0, 249.5, 261.0, 272.6, 284.1, 295.5, 307.0, 318.5, 330.0], start=1):
        fields[f"term_{i}"] = text(1, 56, y, 510, i == 1, 8)
    signatures = [
        sig("buyer_1_signature", "Buyer", "signature", 1, 92, 478, 214, 16, "send"),
        sig("buyer_2_signature", "Buyer2", "signature", 1, 356, 478, 216, 16, "send", False),
        sig("seller_1_signature", "Seller", "signature", 1, 94, 544, 214, 16, "later"),
        sig("seller_2_signature", "Seller2", "signature", 1, 358, 544, 216, 16, "later", False),
    ]
    write("f14-counter", 1, fields, signatures)


def f27():
    fields = {
        "broker_name": text(1, 256, 157.5, 266, True),
        "agent_name": text(1, 96, 169.0, 184, True),
        "buyer_name": text(1, 340, 169.0, 230, True),
        "buyer_name_2": text(1, 56, 180.5, 174, False),
        "property_address": text(1, 136, 192.0, 434, True),
        "property_address_2": text(1, 56, 203.5, 446, False),
    }
    signatures = [
        sig("buyer_1_signature", "Buyer", "signature", 3, 124, 668, 270, 16, "send"),
        sig("buyer_1_date", "Buyer", "date", 3, 432, 668, 140, 16, "send"),
        sig("buyer_2_signature", "Buyer2", "signature", 3, 124, 689, 270, 16, "send", False),
        sig("buyer_2_date", "Buyer2", "date", 3, 432, 689, 140, 16, "send", False),
    ]
    write("f27-buyer-disclosure", 3, fields, signatures)


def f10():
    fields = {
        "seller_name": text(1, 100, 152.4, 460, False),
        "buyer_name": text(1, 100, 169.7, 460, True),
        "property": text(1, 110, 186.7, 450, True),
        "offer_day": text(1, 52, 219.4, 98, False, 8),
        "offer_month_year": text(1, 164, 219.4, 50, False, 8),
        "brokerage_name": text(1, 52, 507.4, 164, True, 8),
        "licensee_name": text(1, 246, 507.4, 154, True, 8),
        "licensee_name_2": text(1, 412, 507.4, 152, False, 8),
        "seller_print": text(1, 254, 567.4, 308, False, 8),
        "buyer_print": text(1, 254, 601.7, 308, True, 8),
    }
    signatures = [
        sig("seller_1_signature", "Seller", "signature", 1, 190, 539, 188, 18, "later"),
        sig("seller_1_date", "Seller", "date", 1, 80, 542, 70, 14, "later"),
        sig("buyer_1_signature", "Buyer", "signature", 1, 190, 573, 188, 18, "send"),
        sig("buyer_1_date", "Buyer", "date", 1, 80, 576, 70, 14, "send"),
    ]
    write("f10-dual-agency", 1, fields, signatures)


def mrec():
    fields = {
        "client_seller": box(1, 49.3, 598.5, False, 8),
        "client_buyer": box(1, 49.3, 609.6, True, 8),
        "customer": box(1, 402.2, 609.6, False, 8),
        "client_dual": box(1, 49.3, 620.5, False, 8),
    }
    signatures = [
        sig("client_1_signature", "Buyer", "signature", 1, 44, 660, 128, 18, "send"),
        sig("client_1_date", "Buyer", "date", 1, 176, 662, 34, 14, "send"),
        sig("licensee_signature", "Licensee", "signature", 1, 222, 660, 128, 18, "send"),
        sig("licensee_date", "Licensee", "date", 1, 356, 662, 32, 14, "send"),
        sig("client_2_signature", "Buyer2", "signature", 1, 44, 691, 128, 18, "send", False),
        sig("client_2_date", "Buyer2", "date", 1, 176, 693, 34, 14, "send", False),
    ]
    write("mrec-working-with-broker", 1, fields, signatures)


def f8a():
    fields = {
        "buyer_name": text(1, 122, 154.5, 448, True),
        "buyer_address": text(1, 128, 166.0, 442, False),
        "buyer_phone_cell": text(1, 112, 177.5, 114, False, 8),
        "buyer_phone_work": text(1, 279, 177.5, 122, False, 8),
        "buyer_phone_home": text(1, 456, 177.5, 116, False, 8),
        "buyer_email": text(1, 85, 189.0, 484, False, 8),
        "brokerage_name": text(1, 178, 212.5, 392, True),
        "brokerage_address": text(1, 128, 224.1, 442, False),
        "brokerage_phone_cell": text(1, 112, 235.5, 194, False, 8),
        "brokerage_phone_work": text(1, 360, 235.5, 210, False, 8),
        "brokerage_email": text(1, 85, 247.0, 484, False, 8),
        "expire_date": text(1, 514, 296.6, 60, False, 7),
        "expire_time": text(1, 94, 308.1, 74, False, 8),
        "expire_am": box(1, 181.1, 298.6),
        "expire_pm": box(1, 222.3, 298.6),
        "geo_checked": box(1, 179.8, 356.5),
        "geo_area": text(1, 56, 377.6, 514, False, 8),
        "price_low": text(1, 192, 424.0, 96, False, 8, "money"),
        "price_high": text(1, 315, 424.0, 90, False, 8, "money"),
        "comp_percent_checked": box(1, 54.0, 484.5),
        "comp_percent": text(1, 71, 494.0, 42, False, 8),
        "wwreb_attached": box(4, 226.9, 189.3, True),
        "wwreb_not_attached": box(4, 294.2, 189.3),
        "sign_day": text(4, 118, 229.3, 24, False, 8),
        "sign_month": text(4, 179, 229.3, 118, False, 8),
        "sign_year": text(4, 308, 229.3, 56, False, 8),
        "buyer_print": text(4, 107, 282.0, 194, True, 8),
        "buyer_print_2": text(4, 372, 282.0, 198, False, 8),
        "broker_firm": text(4, 161, 308.5, 408, True, 8),
        "broker_print": text(4, 107, 377.0, 224, True, 8),
    }
    signatures = [
        sig("buyer_1_signature", "Buyer", "signature", 4, 94, 240, 208, 16, "send"),
        sig("buyer_2_signature", "Buyer2", "signature", 4, 358, 240, 214, 16, "send", False),
        sig("broker_signature", "Licensee", "signature", 4, 54, 313, 280, 22, "send"),
    ]
    write("f8a-exclusive-buyer-agency", 4, fields, signatures)


def f45():
    fields = {
        "amendment_number": text(1, 286, 61.7, 30, True, 8),
        "contract_date": text(1, 56, 169.0, 116, False, 8),
        "city": text(1, 385, 169.0, 182, False, 8),
        "county": text(1, 99, 180.5, 118, False, 8),
        "legal_1": text(1, 56, 192.0, 510, False, 8),
        "legal_2": text(1, 56, 203.5, 510, False, 8),
        "street_address": text(1, 56, 215.1, 200, True, 8),
        "city_town": text(1, 268, 215.1, 170, False, 8),
        "zip": text(1, 468, 215.1, 96, False, 8),
        "earnest_checked": box(1, 54.0, 396.7),
        "earnest_amount": text(1, 250, 406.2, 88, False, 8, "money"),
        "buyer_checked": box(1, 54.0, 279.2),
        "buyer_amended": text(1, 176, 288.8, 394, False, 8),
        "seller_checked": box(1, 54.0, 302.8),
        "seller_amended": text(1, 175, 312.3, 394, False, 8),
        "address_checked": box(1, 54.0, 326.2),
        "address_amended": text(1, 221, 335.7, 348, False, 8),
        "price_checked": box(1, 54.0, 373.2),
        "price_amount": text(1, 218, 382.7, 84, False, 8, "money"),
        "closing_checked": box(1, 54.0, 650.0),
        "closing_day": text(1, 295, 663.2, 44, False, 8),
        "closing_month": text(1, 374, 663.2, 130, False, 8),
        "closing_year": text(1, 516, 663.2, 52, False, 8),
        "other_checked": box(3, 54.0, 108.8),
        "other_1": text(3, 134, 118.3, 436, False, 8),
        "other_2": text(3, 56, 129.9, 514, False, 8),
        "other_3": text(3, 56, 141.3, 514, False, 8),
        "other_4": text(3, 56, 152.8, 514, False, 8),
        "other_5": text(3, 56, 164.3, 514, False, 8),
        "sign_day": text(3, 118, 272.3, 24, False, 8),
        "sign_month": text(3, 179, 272.3, 88, False, 8),
        "sign_year": text(3, 277, 272.3, 36, False, 8),
    }
    signatures = [
        sig("seller_1_signature", "Seller", "signature", 3, 94, 276, 208, 16, "later"),
        sig("seller_1_date", "Seller", "date", 3, 110, 298, 190, 14, "later"),
        sig("buyer_1_signature", "Buyer", "signature", 3, 92, 317, 210, 16, "send"),
        sig("buyer_1_date", "Buyer", "date", 3, 110, 339, 190, 14, "send"),
        sig("buyer_2_signature", "Buyer2", "signature", 3, 356, 317, 216, 16, "send", False),
        sig("buyer_2_date", "Buyer2", "date", 3, 374, 339, 190, 14, "send", False),
    ]
    write("f45-amendment", 3, fields, signatures)


def f48():
    fields = {
        "day": text(1, 211, 157.4, 64, False, 8),
        "month": text(1, 311, 157.4, 130, False, 8),
        "year": text(1, 452, 157.4, 52, False, 8),
        "buyer_name": text(1, 56, 169.0, 312, True),
        "responsible_broker": text(1, 56, 180.5, 398, True),
        "escrow_agent": text(1, 56, 192.0, 312, True),
        "contract_date": text(1, 459, 215.5, 110, False, 8),
        "property": text(1, 300, 227.0, 268, True, 8),
        "property_2": text(1, 56, 238.4, 200, False, 8),
        "earnest_amount": text(1, 402, 273.5, 80, True, 8, "money"),
        "seller_print": text(2, 58, 348.0, 220, False, 8),
        "buyer_print": text(2, 328, 348.0, 230, False, 8),
    }
    signatures = [
        sig("seller_signature", "Seller", "signature", 2, 56, 307, 230, 20, "later"),
        sig("buyer_signature", "Buyer", "signature", 2, 326, 307, 246, 20, "send"),
        sig("broker_signature", "Licensee", "signature", 2, 56, 390, 230, 20, "send"),
        sig("escrow_signature", "Escrow", "signature", 2, 326, 390, 246, 20, "later"),
    ]
    write("f48-earnest-escrow", 2, fields, signatures)


def f50a():
    fields = {
        "amendment_number": text(1, 290, 61.7, 32, True, 8),
        "buyer_name": text(1, 56, 169.0, 370, True, 8),
        "broker_name": text(1, 56, 180.5, 360, True, 8),
        "agreement_date": text(1, 80, 192.0, 128, False, 8),
        "property_checked": box(1, 184.3, 206.0),
        "property": text(1, 430, 215.5, 140, False, 8),
        "property_2": text(1, 56, 227.1, 510, False, 8),
        "other_checked": box(2, 54.0, 188.7),
        "other_1": text(2, 164, 198.3, 406, False, 8),
        "sign_day": text(2, 118, 319.9, 24, False, 8),
        "sign_month": text(2, 179, 319.9, 118, False, 8),
        "sign_year": text(2, 308, 319.9, 56, False, 8),
        "buyer_print": text(2, 107, 372.5, 194, True, 8),
        "buyer_print_2": text(2, 372, 372.5, 198, False, 8),
        "broker_firm": text(2, 161, 398.9, 408, True, 8),
        "broker_print": text(2, 107, 460.0, 460, True, 8),
    }
    signatures = [
        sig("buyer_1_signature", "Buyer", "signature", 2, 94, 330, 208, 16, "send"),
        sig("buyer_2_signature", "Buyer2", "signature", 2, 358, 330, 214, 16, "send", False),
        sig("broker_signature", "Licensee", "signature", 2, 54, 403, 294, 22, "send"),
    ]
    write("f50a-buyer-agency-amendment", 2, fields, signatures)


def addendum():
    fields = {
        "addendum_number": text(1, 312, 75.5, 78, True),
        "contract_date": text(1, 178, 168.1, 130, False, 8),
        "seller_name": text(1, 38, 184.1, 400, False),
        "buyer_name": text(1, 38, 199.9, 380, True),
        "property_address": text(1, 86, 215.8, 484, True),
    }
    # Body lines are not pre-printed as separate fields in the extract; place
    # evenly in the open body area under the property line.
    y = 240.0
    for i in range(1, 16):
        fields[f"body_{i}"] = {
            "page": 1,
            "x": 40,
            "y": y,
            "font_size": 9,
            "max_width": 530,
            "type": "text",
            "required": i == 1,
        }
        y += 16
    signatures = [
        sig("buyer_1_signature", "Buyer", "signature", 1, 126, 603, 180, 22, "send"),
        sig("seller_1_signature", "Seller", "signature", 1, 400, 603, 174, 22, "later"),
        sig("buyer_2_signature", "Buyer2", "signature", 1, 126, 629, 180, 22, "send", False),
        sig("seller_2_signature", "Seller2", "signature", 1, 400, 629, 174, 22, "later", False),
    ]
    write("blank-addendum", 1, fields, signatures)


if __name__ == "__main__":
    f1()
    f14()
    f27()
    f10()
    mrec()
    f8a()
    f45()
    f48()
    f50a()
    addendum()
