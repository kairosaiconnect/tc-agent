"""Prepare a package: choose forms from config, fill drafts, write the checklist."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from tc_agent.config_loader import find_map, find_template, load_brokerage, load_pack, load_packages
from tc_agent.field_map import load_field_map
from tc_agent.filler import fill_pdf, pdf_has_acroform
from tc_agent.offer import build_context, values_for_form
from tc_agent.packages import resolve_package
from tc_agent.crm.store import sync_status_for_folder
from tc_agent.paths import repo_root, transactions_dir
from tc_agent.review import build_checklist, review_form, write_checklist
from tc_agent.setup_interview import setup_complete
from tc_agent.slug import address_slug


class PrepareError(Exception):
    def __init__(self, message: str, payload: dict[str, Any] | None = None):
        super().__init__(message)
        self.payload = payload or {}


def transaction_folder(address: str, root: Path | None = None) -> Path:
    return transactions_dir(root) / address_slug(address)


def prepare_package(
    offer: dict[str, Any],
    *,
    root: Path | None = None,
    step: str | None = None,
) -> dict[str, Any]:
    root = root or repo_root()
    step = step or offer.get("step") or "initial_offer"
    address = offer.get("property_address") or offer.get("address")
    if not address:
        raise PrepareError("Offer JSON needs property_address")

    if not setup_complete(root):
        raise PrepareError(
            "Setup is not complete. Run the setup interview in SKILL.md and apply the answers "
            "with python -m tc_agent apply-setup <answers.json> before filling any form.",
            {"setup_complete": False},
        )

    brokerage = load_brokerage(root)
    packages_cfg = load_packages(root)
    pack = load_pack(root)
    conditions = dict(offer.get("conditions") or {})
    # Allow top-level condition keys too.
    for key in (
        "dual_agency",
        "third_party_escrow",
        "built_before_1978",
        "agency_disclosure_needed",
        "buyer_agency_already_signed",
    ):
        if key in offer and key not in conditions:
            conditions[key] = offer[key]

    resolved = resolve_package(
        packages_cfg,
        step,
        conditions=conditions,
        include_optional=list(offer.get("include_optional") or []),
        conditions_confirmed=bool(offer.get("conditions_confirmed")),
    )
    if not resolved["ready"]:
        raise PrepareError(
            "Confirm conditional forms with the agent before filling.",
            {"questions": resolved["questions"], "step": step},
        )

    folder = transaction_folder(address, root)
    drafts = folder / "drafts"
    drafts.mkdir(parents=True, exist_ok=True)
    (folder / "sent").mkdir(exist_ok=True)
    (folder / "signed").mkdir(exist_ok=True)

    ctx = build_context(offer, brokerage)
    form_reviews = []
    outputs = []
    catalog = pack.get("forms") or {}

    for item in resolved["selected"]:
        form_id = item["id"]
        spec = catalog.get(form_id)
        if not spec:
            raise PrepareError(
                f"Form '{form_id}' is in packages.yaml but not in the form catalog. "
                "Add it to the state pack or config/brokerage-forms.yaml."
            )
        if spec.get("unavailable"):
            raise PrepareError(
                f"Form '{form_id}' is required by the package but is not in this pack yet. "
                f"{spec.get('note') or 'Add the blank PDF and a field map, or remove it from packages.yaml.'}"
            )
        template = find_template(spec, root)
        if template is None:
            expected = spec.get("template")
            raise PrepareError(
                f"Blank form for '{form_id}' was not found. "
                f"Download your licensed blank and save it as templates/buyer/{expected} "
                f"(or templates/brokerage/{expected})."
            )
        map_path = find_map(spec, root)
        fmap = load_field_map(map_path) if map_path else None
        values = values_for_form(form_id, ctx)
        # Brokerage forms may declare a values file or use offer.form_values
        extra_values = (offer.get("form_values") or {}).get(form_id) or {}
        values.update(extra_values)
        dest = drafts / f"{form_id}.pdf"
        if fmap is None and not pdf_has_acroform(template):
            raise PrepareError(f"Form '{form_id}' is flat and has no field map at {spec.get('map')}")
        fill_report = fill_pdf(template, dest, values, fmap)
        review = review_form(form_id, fmap, values, str(dest)) if fmap else {
            "form_id": form_id,
            "pdf": str(dest),
            "fields": [],
            "missing_required": [],
            "signature_spots": [],
            "complete_for_send": True,
            "note": "AcroForm fill; review the PDF visually.",
        }
        review["fill"] = fill_report
        form_reviews.append(review)
        outputs.append(str(dest))

    checklist = build_checklist(
        step=step,
        address=address,
        forms=form_reviews,
        skipped=resolved["skipped"],
        questions=resolved["questions"],
    )
    write_checklist(folder, checklist)
    (folder / "offer.json").write_text(json.dumps(offer, indent=2))
    (folder / "package.json").write_text(
        json.dumps(
            {
                "step": step,
                "selected": resolved["selected"],
                "skipped": resolved["skipped"],
                "outputs": outputs,
            },
            indent=2,
        )
    )
    # Keep a copy of the instruction next to drafts for the counteroffer loop.
    shutil.copyfile(folder / "offer.json", drafts / "offer.json")
    sync_status_for_folder(folder, "Awaiting Review", root)
    return {
        "folder": str(folder),
        "drafts": outputs,
        "checklist": str(folder / "checklist.md"),
        "status": checklist["status"],
        "missing_required": checklist["missing_required"],
        "setup_complete": setup_complete(root),
        "read_first": ["BROKERAGE_RULES.md", "config/packages.yaml", "config/brokerage.yaml"],
    }
