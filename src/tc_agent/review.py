"""Completeness checklist. Nothing is sent until the agent approves."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tc_agent.field_map import FieldMap
from tc_agent.values import truthy


def _present(value: Any, field_type: str) -> bool:
    if field_type == "checkbox":
        return True  # unchecked is a completed choice; required checkboxes are handled separately
    if value is None:
        return False
    if isinstance(value, str) and value.strip() == "":
        return False
    return True


def review_form(
    form_id: str,
    fmap: FieldMap,
    values: dict[str, Any],
    pdf_path: str | None = None,
) -> dict[str, Any]:
    fields = []
    missing_required = []
    for name, field in fmap.fields.items():
        value = values.get(name)
        filled = _present(value, field.type)
        if field.type == "checkbox":
            status = "checked" if truthy(value) else "unchecked"
            filled = True
        else:
            status = "filled" if filled else "blank"
        row = {
            "field": name,
            "page": field.page,
            "type": field.type,
            "required": field.required,
            "status": status,
            "value": value if field.type != "checkbox" else bool(truthy(value)),
        }
        fields.append(row)
        if field.required and field.type != "checkbox" and not filled:
            missing_required.append(name)
        if field.required and field.type == "checkbox" and not truthy(value):
            missing_required.append(name)

    spots = []
    for spot in fmap.signatures:
        spots.append(
            {
                "id": spot.id,
                "role": spot.role,
                "kind": spot.kind,
                "page": spot.page,
                "required": spot.required,
                "when": spot.when,
                "status": "awaiting_signature" if spot.when == "send" else "later_counterparty",
            }
        )

    return {
        "form_id": form_id,
        "pdf": pdf_path,
        "fields": fields,
        "missing_required": missing_required,
        "signature_spots": spots,
        "complete_for_send": len(missing_required) == 0,
    }


def build_checklist(
    *,
    step: str,
    address: str,
    forms: list[dict[str, Any]],
    skipped: list[dict[str, Any]],
    questions: list[dict[str, Any]],
) -> dict[str, Any]:
    missing = []
    for form in forms:
        for name in form.get("missing_required") or []:
            missing.append(f"{form['form_id']}.{name}")
    ready = len(missing) == 0 and len(questions) == 0
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "step": step,
        "property_address": address,
        "status": "awaiting_agent_approval" if ready else "incomplete",
        "agent_approval": None,
        "ready_for_approval": ready,
        "missing_required": missing,
        "unconfirmed_conditions": questions,
        "forms": forms,
        "skipped_forms": skipped,
        "send_blocked_until": "The real estate agent must review this checklist and explicitly approve before any document is sent for signature.",
    }


def checklist_markdown(checklist: dict[str, Any]) -> str:
    lines = [
        f"# Completeness review — {checklist.get('property_address')}",
        "",
        f"Step: {checklist.get('step')}",
        f"Status: {checklist.get('status')}",
        "",
        "Nothing is sent until the agent approves.",
        "",
    ]
    if checklist.get("unconfirmed_conditions"):
        lines.append("## Confirm these conditions before filling")
        for q in checklist["unconfirmed_conditions"]:
            lines.append(f"- {q.get('form_id')}: {q.get('question')}")
        lines.append("")
    if checklist.get("missing_required"):
        lines.append("## Missing required fields")
        for name in checklist["missing_required"]:
            lines.append(f"- {name}")
        lines.append("")
    for form in checklist.get("forms") or []:
        lines.append(f"## {form['form_id']}")
        lines.append("")
        lines.append("| Field | Page | Required | Status |")
        lines.append("| --- | --- | --- | --- |")
        for row in form.get("fields") or []:
            lines.append(
                f"| {row['field']} | {row['page']} | {'yes' if row['required'] else 'no'} | {row['status']} |"
            )
        lines.append("")
        lines.append("Signature, initial, and date spots:")
        for spot in form.get("signature_spots") or []:
            lines.append(
                f"- {spot['id']} ({spot['role']} {spot['kind']}, page {spot['page']}, {spot['when']}): {spot['status']}"
            )
        lines.append("")
    if checklist.get("skipped_forms"):
        lines.append("## Not included")
        for item in checklist["skipped_forms"]:
            lines.append(f"- {item.get('id')}: {item.get('reason')}")
        lines.append("")
    approval = checklist.get("agent_approval")
    if approval:
        lines.append(f"Approved by {approval.get('by')} at {approval.get('at')}.")
    else:
        lines.append("Agent approval: NOT YET GIVEN.")
    lines.append("")
    return "\n".join(lines)


def write_checklist(folder: Path, checklist: dict[str, Any]) -> tuple[Path, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    json_path = folder / "checklist.json"
    md_path = folder / "checklist.md"
    json_path.write_text(json.dumps(checklist, indent=2))
    md_path.write_text(checklist_markdown(checklist))
    return json_path, md_path


def approve_checklist(folder: Path, approved_by: str) -> dict[str, Any]:
    path = folder / "checklist.json"
    if not path.is_file():
        raise FileNotFoundError(f"No checklist at {path}")
    checklist = json.loads(path.read_text())
    if not checklist.get("ready_for_approval"):
        raise PermissionError("Checklist is incomplete. Fill missing fields and confirm conditions before approval.")
    checklist["agent_approval"] = {
        "by": approved_by,
        "at": datetime.now(timezone.utc).isoformat(),
        "statement": "Agent reviewed the filled forms and checklist and approved sending for signature.",
    }
    checklist["status"] = "approved"
    write_checklist(folder, checklist)
    return checklist


def require_approval(folder: Path) -> dict[str, Any]:
    path = folder / "checklist.json"
    if not path.is_file():
        raise PermissionError("No checklist found. Run prepare and review before sending.")
    checklist = json.loads(path.read_text())
    if checklist.get("status") != "approved" or not checklist.get("agent_approval"):
        raise PermissionError(
            "Agent approval is required before anything is sent. "
            "Review checklist.md, then run: tc-agent approve <transaction-folder> --by \"Agent Name\""
        )
    return checklist
