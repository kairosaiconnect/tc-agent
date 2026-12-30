"""First-run setup interview answers written into config files."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tc_agent.config_loader import load_yaml, save_yaml
from tc_agent.paths import config_dir, repo_root
from tc_agent.signing_path import normalize_signing_path

QUESTIONS = [
    {"id": "agent_name", "prompt": "What is your name as it should appear on forms?", "required": True},
    {"id": "agent_license", "prompt": "What is your real estate license number?", "required": True},
    {"id": "agent_phone", "prompt": "What phone number should print on forms?", "required": True},
    {"id": "agent_email", "prompt": "What email should print on forms and receive signed-document notices?", "required": True},
    {
        "id": "state",
        "prompt": "Which state are you licensed in?",
        "required": True,
        "default": "Mississippi",
        "note": "Only Mississippi buyer-side forms are pre-mapped. Other states must map their own forms.",
    },
    {"id": "brokerage_name", "prompt": "What is your brokerage firm name?", "required": True},
    {"id": "brokerage_address", "prompt": "What is the brokerage mailing address?", "required": True},
    {"id": "brokerage_license", "prompt": "What is the brokerage license number?", "required": True},
    {"id": "brokerage_phone", "prompt": "What is the brokerage phone number?", "required": True},
    {
        "id": "compensation_percent",
        "prompt": "Default buyer-broker compensation percent, if you use one?",
        "optional": True,
        "default": "",
        "skip_ok": True,
        "note": "Leave blank to fill this per deal.",
    },
    {
        "id": "signing_path",
        "prompt": "Does your brokerage require Dotloop, or should packages go out with DocuSign?",
        "required": True,
        "default": "docusign",
        "note": "DocuSign is the usual choice. Use a Dotloop path only if the brokerage requires Dotloop.",
    },
    {
        "id": "docusign_document_mode",
        "prompt": "For DocuSign, send the package as separate documents or one merged PDF?",
        "default": "separate",
        "skip_ok": True,
        "ask_only_if_requested": True,
        "note": "Use separate unless the realtor asks to change it.",
    },
    {
        "id": "compliance_destination",
        "prompt": "Where do signed files go for brokerage compliance?",
        "optional": True,
        "default": "",
        "skip_ok": True,
        "note": "Examples: Dotloop, broker email, or none. Skip if you are not sure.",
    },
    {
        "id": "dotloop_template_id",
        "prompt": "If the brokerage uses a Dotloop loop template, what is the template id?",
        "optional": True,
        "default": "",
        "skip_ok": True,
        "skip_unless": "signing path uses Dotloop",
    },
    {
        "id": "crm_provider",
        "prompt": "Should client records stay in a local file on this computer, or in Notion?",
        "default": "local",
        "skip_ok": True,
        "note": "Local needs no extra account. Notion needs a Notion account and keys.",
    },
    {
        "id": "email_provider",
        "prompt": "For inbox checks and the listing-agent email, skip for now, use my Gmail, use my email account, or use AgentMail?",
        "default": "skip for now",
        "skip_ok": True,
        "note": "Skip for now keeps drafts on this computer and sends nothing. Live email can wait until after the practice run.",
    },
    {
        "id": "required_forms_notes",
        "prompt": "Does your brokerage require any extra forms, or a different list, at buyer signup, offer, counter, or amendment?",
        "optional": True,
        "default": "",
        "skip_ok": True,
        "note": "If you skip this, the starter package list stays in place. You can change it later.",
    },
    {
        "id": "preferences",
        "prompt": "Any other preferences, such as who holds earnest money, inspection days, or offer expiration time?",
        "optional": True,
        "default": "",
        "skip_ok": True,
    },
]


def setup_complete(root: Path | None = None) -> bool:
    root = root or repo_root()
    data = load_yaml(config_dir(root) / "brokerage.yaml")
    return bool(data.get("setup_complete"))


def normalize_crm_provider(value: Any) -> str:
    raw = str(value or "local").strip().lower()
    if "notion" in raw:
        return "notion"
    return "local"


def normalize_email_provider(value: Any) -> str:
    raw = str(value or "dry-run").strip().lower().replace("_", "-")
    if raw in {
        "",
        "dry-run",
        "dry run",
        "none",
        "skip",
        "later",
        "skip for now",
        "not now",
        "no email yet",
    }:
        return "dry-run"
    if "agentmail" in raw or "agent mail" in raw:
        return "agentmail"
    # The token-based Gmail API path is only for an explicit short test.
    if raw in {"gmail", "gmail api", "gmail-api", "gmail token", "gmail access token"}:
        return "gmail"
    if "gmail" in raw:
        return "imap"
    if "imap" in raw or "smtp" in raw or "my email" in raw or "email account" in raw or "inbox" in raw:
        return "imap"
    if raw in {"imap", "smtp"}:
        return "imap"
    raise ValueError(
        "Email choice not recognized. Use skip for now, use my Gmail, use my email account, "
        "AgentMail, or the explicit gmail token provider for a short test."
    )


def _flatten_answers(answers: dict[str, Any]) -> dict[str, Any]:
    flat = dict(answers or {})
    agent = flat.get("agent")
    if isinstance(agent, dict):
        flat.setdefault("agent_name", agent.get("name"))
        flat.setdefault("agent_license", agent.get("license"))
        flat.setdefault("agent_phone", agent.get("phone"))
        flat.setdefault("agent_email", agent.get("email"))
        flat.setdefault("compensation_percent", agent.get("compensation_percent"))
    brokerage = flat.get("brokerage")
    if isinstance(brokerage, dict):
        flat.setdefault("brokerage_name", brokerage.get("name"))
        flat.setdefault("brokerage_address", brokerage.get("address"))
        flat.setdefault("brokerage_license", brokerage.get("license"))
        flat.setdefault("brokerage_phone", brokerage.get("phone"))
    return flat


def apply_answers(answers: dict[str, Any], root: Path | None = None) -> dict[str, str]:
    root = root or repo_root()
    cfg = config_dir(root)
    answers = _flatten_answers(answers)
    raw_path = answers.get("signing_path") or answers.get("signature_platform") or "docusign"
    signing_path = normalize_signing_path(str(raw_path))
    mode = str(answers.get("docusign_document_mode") or "separate").strip().lower()
    if mode not in {"separate", "merged"}:
        mode = "separate"
    brokerage = {
        "setup_complete": True,
        "setup_completed_at": datetime.now(timezone.utc).isoformat(),
        "state": (answers.get("state") or "Mississippi").strip().lower(),
        "agent": {
            "name": answers.get("agent_name") or "",
            "license": answers.get("agent_license") or "",
            "phone": answers.get("agent_phone") or "",
            "email": answers.get("agent_email") or "",
            "compensation_percent": answers.get("compensation_percent") or "",
        },
        "brokerage": {
            "name": answers.get("brokerage_name") or "",
            "address": answers.get("brokerage_address") or "",
            "license": answers.get("brokerage_license") or "",
            "phone": answers.get("brokerage_phone") or "",
        },
        "signing_path": signing_path,
        "docusign_document_mode": mode,
        "dotloop": {
            "use_loop_it": True,
            "template_id": answers.get("dotloop_template_id") or "",
            "folder_name": "Offer package",
        },
        "compliance": {
            "destination": answers.get("compliance_destination") or "",
        },
        "crm": {
            "provider": normalize_crm_provider(answers.get("crm_provider")),
            "local_path": "crm/store.json",
        },
        "email": {
            "provider": normalize_email_provider(answers.get("email_provider")),
        },
        "preferences": {
            "notes": answers.get("preferences") or "",
            "required_forms_notes": answers.get("required_forms_notes") or "",
        },
    }
    save_yaml(cfg / "brokerage.yaml", brokerage)

    packages_path = cfg / "packages.yaml"
    if not packages_path.is_file():
        default = cfg / "packages.mississippi.default.yaml"
        if default.is_file():
            packages_path.write_text(default.read_text())

    rules = _rules_markdown(brokerage, answers)
    rules_path = root / "BROKERAGE_RULES.md"
    rules_path.write_text(rules)
    return {
        "brokerage": str(cfg / "brokerage.yaml"),
        "packages": str(packages_path),
        "rules": str(rules_path),
    }


def _rules_markdown(brokerage: dict[str, Any], answers: dict[str, Any]) -> str:
    agent = brokerage["agent"]
    firm = brokerage["brokerage"]
    path = brokerage.get("signing_path")
    dotloop_note = (
        "Dotloop Public API cannot place signature or date fields or send for signature. "
        "If the signing path is dotloop, the agent opens the loop, places the boxes, and sends in the Dotloop UI."
    )
    if path == "docusign + dotloop compliance upload":
        dotloop_note = (
            "DocuSign collects the signatures. After the signed PDF is saved, upload that package into the brokerage Dotloop loop."
        )
    return "\n".join(
        [
            "# Brokerage rules",
            "",
            "The TC agent reads this file on every run. Edit it anytime, or rerun the setup interview.",
            "",
            f"- Agent: {agent.get('name') or '(not set)'}",
            f"- License: {agent.get('license') or '(not set)'}",
            f"- Brokerage: {firm.get('name') or '(not set)'}",
            f"- State: {brokerage.get('state')}",
            f"- Signing path: {path}",
            f"- DocuSign document mode: {brokerage.get('docusign_document_mode')}",
            f"- Compliance destination: {brokerage.get('compliance', {}).get('destination') or '(not set)'}",
            f"- Dotloop template id: {(brokerage.get('dotloop') or {}).get('template_id') or '(none)'}",
            f"- CRM: {(brokerage.get('crm') or {}).get('provider') or 'local'}",
            f"- Email: {(brokerage.get('email') or {}).get('provider') or 'dry-run'}",
            "",
            "## Required forms and brokerage notes",
            "",
            answers.get("required_forms_notes") or "Use config/packages.yaml. Confirm conditional forms with the agent before filling.",
            "",
            "## Preferences",
            "",
            answers.get("preferences") or "(none recorded)",
            "",
            "## Hard rules",
            "",
            "- Never send a document for signature until the agent has reviewed the checklist and explicitly approved.",
            "- Never email the listing agent until the realtor explicitly approves that email.",
            "- Never commit blank state or brokerage form PDFs.",
            "- Only signatures, initials, and dates are collected in DocuSign. Everything else is pre-filled.",
            f"- {dotloop_note}",
            "",
        ]
    )
