"""First-run setup interview answers written into config files."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tc_agent.config_loader import load_yaml, save_yaml
from tc_agent.paths import config_dir, repo_root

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
    {"id": "signature_platform", "prompt": "Which signature platform should be the default: docuseal, docusign, or none for now?"},
    {"id": "compliance_destination", "prompt": "Where do signed files go for brokerage compliance? (example: Dotloop loop email, broker email, or none)"},
    {"id": "dotloop_email", "prompt": "If you use Dotloop, what is the loop email that should receive signed PDFs? (optional)"},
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
        "signature_platform": (answers.get("signature_platform") or "none").strip().lower(),
        "compliance": {
            "destination": answers.get("compliance_destination") or "",
            "dotloop_email": answers.get("dotloop_email") or "",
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
            f"- Default signature platform: {brokerage.get('signature_platform')}",
            f"- Compliance destination: {brokerage.get('compliance', {}).get('destination') or '(not set)'}",
            f"- Dotloop email: {brokerage.get('compliance', {}).get('dotloop_email') or '(none)'}",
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
            "- Never commit blank state or brokerage form PDFs.",
            "- Only signatures, initials, and dates are collected in the e-sign platform. Everything else is pre-filled.",
            "- Dotloop is compliance storage only. It cannot place signature fields.",
            "",
        ]
    )
