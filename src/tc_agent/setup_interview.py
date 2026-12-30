"""First-run setup interview answers written into config files."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tc_agent.config_loader import load_yaml, save_yaml
from tc_agent.paths import config_dir, repo_root
from tc_agent.signing_path import normalize_signing_path

QUESTIONS = [
    {"id": "agent_name", "prompt": "What is your name as it should appear on forms?"},
    {"id": "agent_license", "prompt": "What is your real estate license number?"},
    {"id": "agent_phone", "prompt": "What phone number should print on forms?"},
    {"id": "agent_email", "prompt": "What email should print on forms and receive signed-document notices?"},
    {"id": "state", "prompt": "Which state are you licensed in? (example: Mississippi)"},
    {"id": "brokerage_name", "prompt": "What is your brokerage firm name?"},
    {"id": "brokerage_address", "prompt": "What is the brokerage mailing address?"},
    {"id": "brokerage_license", "prompt": "What is the brokerage license number?"},
    {"id": "brokerage_phone", "prompt": "What is the brokerage phone number?"},
    {"id": "compensation_percent", "prompt": "Default buyer-broker compensation percent, if you use one? (leave blank to fill per deal)"},
    {
        "id": "signing_path",
        "prompt": "Which signing path should be the default: docusign, dotloop, or docusign + dotloop compliance upload?",
    },
    {
        "id": "docusign_document_mode",
        "prompt": "For DocuSign, send the package as separate documents or one merged PDF? (separate or merged)",
    },
    {"id": "compliance_destination", "prompt": "Where do signed files go for brokerage compliance? (example: Dotloop, broker email, or none)"},
    {"id": "dotloop_template_id", "prompt": "If the brokerage uses a Dotloop loop template, what is the template id? (optional)"},
    {"id": "crm_provider", "prompt": "Where should client, agent, and deal records live: local JSON for a demo, or Notion?"},
    {"id": "email_provider", "prompt": "How should the agent check mail and send the listing-agent email: dry-run, gmail, imap, or agentmail?"},
    {"id": "required_forms_notes", "prompt": "Which forms does your brokerage require at buyer signup, initial offer, counter, and amendment? Note any private brokerage forms."},
    {"id": "preferences", "prompt": "Any other preferences? (default earnest holder, inspection days, offer expiration time)"},
]


def setup_complete(root: Path | None = None) -> bool:
    root = root or repo_root()
    data = load_yaml(config_dir(root) / "brokerage.yaml")
    return bool(data.get("setup_complete"))


def apply_answers(answers: dict[str, Any], root: Path | None = None) -> dict[str, str]:
    root = root or repo_root()
    cfg = config_dir(root)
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
            "provider": (answers.get("crm_provider") or "local").strip().lower(),
            "local_path": "crm/store.json",
        },
        "email": {
            "provider": (answers.get("email_provider") or "dry-run").strip().lower(),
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
