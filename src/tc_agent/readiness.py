"""Report what first-run setup still needs. Never prints secrets or sends anything."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from tc_agent.config_loader import find_map, find_template, load_brokerage, load_pack, load_packages
from tc_agent.crm.store import crm_provider_name
from tc_agent.esign.docusign_auth import jwt_configured, token_cache_path
from tc_agent.mail.providers import _provider_name
from tc_agent.packages import resolve_package
from tc_agent.paths import repo_root
from tc_agent.setup_interview import setup_complete
from tc_agent.signing_path import (
    signing_path_from_config,
    uses_dotloop_compliance,
    uses_dotloop_signing,
    uses_docusign,
)

SAMPLE_OFFER_CONDITIONS = {
    "buyer_disclosure_needed": True,
    "agency_disclosure_needed": True,
    "dual_agency": False,
    "third_party_escrow": False,
    "built_before_1978": False,
}

SETUP_FIELDS = (
    ("agent.name", ("agent", "name")),
    ("agent.license", ("agent", "license")),
    ("agent.phone", ("agent", "phone")),
    ("agent.email", ("agent", "email")),
    ("state", ("state",)),
    ("brokerage.name", ("brokerage", "name")),
    ("brokerage.address", ("brokerage", "address")),
    ("brokerage.license", ("brokerage", "license")),
    ("brokerage.phone", ("brokerage", "phone")),
    ("signing_path", ("signing_path",)),
    ("crm.provider", ("crm", "provider")),
    ("email.provider", ("email", "provider")),
)


def _filled(data: dict[str, Any], path: tuple[str, ...]) -> bool:
    current: Any = data
    for key in path:
        if not isinstance(current, dict):
            return False
        current = current.get(key)
    return bool(str(current or "").strip())


def _env_set(name: str) -> bool:
    return bool(os.environ.get(name, "").strip())


def _cached_token_present(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return False
    return bool(str(data.get("access_token") or "").strip() or str(data.get("refresh_token") or "").strip())


def _docusign_status(root: Path) -> dict[str, Any]:
    missing: list[str] = []
    if not _env_set("DOCUSIGN_ACCOUNT_ID"):
        missing.append("DOCUSIGN_ACCOUNT_ID")
    key_path = os.environ.get("DOCUSIGN_PRIVATE_KEY_PATH", "").strip()
    jwt_ready = jwt_configured() and bool(key_path) and Path(key_path).is_file()
    token_ready = _env_set("DOCUSIGN_ACCESS_TOKEN")
    cached = _cached_token_present(token_cache_path(root))
    refresh_ready = cached and _env_set("DOCUSIGN_CLIENT_SECRET")
    if not (jwt_ready or token_ready or cached or refresh_ready):
        missing.append("DocuSign login: JWT key files, a saved token, or DOCUSIGN_ACCESS_TOKEN")
        if jwt_configured() and key_path and not Path(key_path).is_file():
            missing.append("DocuSign private key file named by DOCUSIGN_PRIVATE_KEY_PATH")
    return {
        "needed": True,
        "credentials_present": not missing,
        "missing": missing,
        "dry_run_without_keys": True,
    }


def _dotloop_status(root: Path) -> dict[str, Any]:
    missing: list[str] = []
    token_ok = _env_set("DOTLOOP_ACCESS_TOKEN") or _cached_token_present(root / ".dotloop-token.json")
    if not token_ok:
        missing.append("DOTLOOP_ACCESS_TOKEN or a saved Dotloop token")
    if not _env_set("DOTLOOP_PROFILE_ID"):
        missing.append("DOTLOOP_PROFILE_ID")
    return {
        "needed": True,
        "credentials_present": not missing,
        "missing": missing,
        "dry_run_without_keys": True,
    }


def _crm_status(provider: str) -> dict[str, Any]:
    if provider != "notion":
        return {
            "provider": provider or "local",
            "credentials_present": True,
            "missing": [],
            "note": "Local client records need no keys.",
        }
    missing = [
        name
        for name in (
            "NOTION_TOKEN",
            "NOTION_CLIENTS_DATABASE_ID",
            "NOTION_AGENTS_DATABASE_ID",
            "NOTION_DEALS_DATABASE_ID",
        )
        if not _env_set(name)
    ]
    return {
        "provider": "notion",
        "credentials_present": not missing,
        "missing": missing,
    }


def _email_status(provider: str) -> dict[str, Any]:
    name = (provider or "dry-run").strip().lower() or "dry-run"
    missing: list[str] = []
    if name in {"dry-run", ""}:
        return {
            "provider": "dry-run",
            "credentials_present": True,
            "missing": [],
            "note": "Dry-run needs no email keys and sends nothing.",
        }
    if name == "gmail":
        if not _env_set("GMAIL_ACCESS_TOKEN"):
            missing.append("GMAIL_ACCESS_TOKEN")
    elif name in {"imap", "smtp"}:
        for key in ("IMAP_HOST", "IMAP_USER", "IMAP_PASSWORD", "SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"):
            if not _env_set(key):
                missing.append(key)
    elif name == "agentmail":
        if not _env_set("AGENTMAIL_API_KEY"):
            missing.append("AGENTMAIL_API_KEY")
        if not _env_set("AGENTMAIL_INBOX_ID"):
            missing.append("AGENTMAIL_INBOX_ID")
    else:
        missing.append(f"Unknown email provider '{name}'")
    return {
        "provider": name,
        "credentials_present": not missing,
        "missing": missing,
    }


def _form_status(form_id: str, requirement: str, pack: dict[str, Any], root: Path) -> dict[str, Any]:
    spec = (pack.get("forms") or {}).get(form_id) or {}
    template = find_template(spec, root) if spec else None
    mapped = find_map(spec, root) if spec else None
    unavailable = bool(spec.get("unavailable"))
    expected_name = spec.get("template") or f"{form_id}.pdf"
    present = bool(template) and bool(mapped) and not unavailable
    reason = ""
    if unavailable:
        reason = "This starter pack marks the form unavailable. Add your own blank and field map before using it."
    elif not spec:
        reason = "No catalog entry or field map for this form. Map it before filling."
    elif not template:
        reason = f"Blank PDF not found. Save it as {expected_name}."
    elif not mapped:
        reason = "Field map is missing."
    return {
        "id": form_id,
        "requirement": requirement,
        "expected_filename": expected_name,
        "blank_present": bool(template),
        "map_present": bool(mapped),
        "unavailable": unavailable,
        "ready": present,
        "reason": reason,
    }


def _package_forms(root: Path) -> dict[str, Any]:
    packages_cfg = load_packages(root)
    pack = load_pack(root)
    packages_out = []
    missing_required: list[str] = []
    missing_other: list[str] = []
    seen_required: set[str] = set()
    for step, package in (packages_cfg.get("packages") or {}).items():
        forms = []
        for item in package.get("forms") or []:
            form_id = item["id"]
            requirement = str(item.get("requirement") or "required").lower()
            status = _form_status(form_id, requirement, pack, root)
            forms.append(status)
            if not status["ready"]:
                if requirement == "required" and form_id not in seen_required:
                    missing_required.append(form_id)
                    seen_required.add(form_id)
                elif requirement != "required" and form_id not in missing_other and form_id not in missing_required:
                    missing_other.append(form_id)
        packages_out.append({"step": step, "label": package.get("label") or step, "forms": forms})

    sample_missing: list[str] = []
    try:
        resolved = resolve_package(
            packages_cfg,
            "initial_offer",
            conditions=SAMPLE_OFFER_CONDITIONS,
            conditions_confirmed=True,
        )
        for item in resolved.get("selected") or []:
            status = _form_status(item["id"], item.get("requirement") or "required", pack, root)
            if not status["ready"]:
                sample_missing.append(item["id"])
    except Exception:
        sample_missing.append("initial_offer package")

    return {
        "ready": not missing_required,
        "packages": packages_out,
        "missing_required": missing_required,
        "missing_conditional_or_optional": missing_other,
        "missing_for_sample_offer": sample_missing,
    }


def readiness_report(root: Path | None = None) -> dict[str, Any]:
    """Inspect local setup. Does not send mail, envelopes, or API writes."""
    root = root or repo_root()
    brokerage = load_brokerage(root)
    complete = setup_complete(root)
    missing_answers = [label for label, path in SETUP_FIELDS if not _filled(brokerage, path)]
    if not complete:
        missing_answers = ["setup_complete"] + missing_answers

    forms = _package_forms(root)
    signing_path = signing_path_from_config(brokerage)
    docusign = _docusign_status(root) if uses_docusign(signing_path) else {
        "needed": False,
        "credentials_present": True,
        "missing": [],
    }
    dotloop_needed = uses_dotloop_signing(signing_path) or uses_dotloop_compliance(signing_path)
    dotloop = _dotloop_status(root) if dotloop_needed else {
        "needed": False,
        "credentials_present": True,
        "missing": [],
    }
    crm_provider = crm_provider_name((brokerage.get("crm") or {}).get("provider"))
    crm = _crm_status(crm_provider)
    email_provider = _provider_name((brokerage.get("email") or {}).get("provider"))
    email = _email_status(email_provider)

    missing: list[str] = []
    if not complete:
        missing.append("Finish the setup interview and save the answers.")
    for field in missing_answers:
        if field != "setup_complete":
            missing.append(f"Setup answer missing: {field}")
    for form_id in forms["missing_required"]:
        missing.append(f"Required blank form or map missing: {form_id}")
    for form_id in forms["missing_for_sample_offer"]:
        if form_id not in forms["missing_required"]:
            missing.append(f"Sample offer needs this blank form or map: {form_id}")
    if docusign.get("needed") and not docusign.get("credentials_present"):
        missing.extend(f"DocuSign credential missing: {item}" for item in docusign["missing"])
    if dotloop.get("needed") and not dotloop.get("credentials_present"):
        missing.extend(f"Dotloop credential missing: {item}" for item in dotloop["missing"])
    if not crm.get("credentials_present"):
        missing.extend(f"CRM credential missing: {item}" for item in crm["missing"])
    if not email.get("credentials_present"):
        missing.extend(f"Email credential missing: {item}" for item in email["missing"])

    setup_ready = complete and not [field for field in missing_answers if field != "setup_complete"]
    practice_ready = setup_ready and not forms["missing_for_sample_offer"]
    live_ready = (
        practice_ready
        and forms["ready"]
        and bool(docusign.get("credentials_present"))
        and bool(dotloop.get("credentials_present"))
        and bool(crm.get("credentials_present"))
        and bool(email.get("credentials_present"))
    )
    return {
        "setup_complete": complete,
        "ready": live_ready,
        "practice_ready": practice_ready,
        "sent_anything": False,
        "setup": {
            "complete": complete,
            "answers_ready": setup_ready,
            "missing": missing_answers,
        },
        "forms": forms,
        "signing": {
            "path": signing_path,
            "docusign": docusign,
            "dotloop": dotloop,
        },
        "crm": crm,
        "email": email,
        "missing": missing,
        "note": "This check only reads local files and environment names. It does not send anything and it never prints secret values.",
    }
