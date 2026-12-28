"""Resolve which forms belong in a package for a transaction step.

Packages are never hardcoded in Python. They come from config/packages.yaml.
Conditional forms are included only after the agent confirms the condition.
"""

from __future__ import annotations

from typing import Any


class PackageError(Exception):
    pass


def _condition_value(conditions: dict[str, Any], key: str | None) -> Any:
    if not key:
        return None
    if key in conditions:
        return conditions[key]
    return None


def resolve_package(
    packages_cfg: dict[str, Any],
    step: str,
    conditions: dict[str, Any] | None = None,
    include_optional: list[str] | None = None,
    conditions_confirmed: bool = False,
) -> dict[str, Any]:
    packages = packages_cfg.get("packages") or {}
    if step not in packages:
        known = ", ".join(sorted(packages)) or "(none)"
        raise PackageError(f"Unknown step '{step}'. Configured steps: {known}")
    package = packages[step]
    conditions = conditions or {}
    include_optional = set(include_optional or [])

    selected: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    questions: list[dict[str, Any]] = []

    for item in package.get("forms") or []:
        form_id = item["id"]
        requirement = str(item.get("requirement") or "required").lower()
        condition_key = item.get("condition_key")
        condition_text = item.get("condition") or condition_key or ""
        entry = {
            "id": form_id,
            "requirement": requirement,
            "condition": condition_text,
            "condition_key": condition_key,
            "note": item.get("note"),
        }
        if requirement == "required":
            selected.append(entry)
            continue
        if requirement == "optional":
            if form_id in include_optional or conditions.get(f"include_{form_id}") is True:
                selected.append(entry)
            else:
                skipped.append({**entry, "reason": "optional and not requested"})
            continue
        if requirement == "conditional":
            value = _condition_value(conditions, condition_key)
            if value is None or not conditions_confirmed:
                questions.append(
                    {
                        "form_id": form_id,
                        "condition_key": condition_key,
                        "question": condition_text
                        or f"Does this transaction need {form_id}?",
                        "current_value": value,
                    }
                )
                skipped.append({**entry, "reason": "waiting for agent confirmation"})
                continue
            if bool(value):
                selected.append(entry)
            else:
                skipped.append({**entry, "reason": f"condition not met: {condition_text}"})
            continue
        raise PackageError(f"Form {form_id} has unknown requirement '{requirement}'")

    return {
        "step": step,
        "label": package.get("label") or step,
        "selected": selected,
        "skipped": skipped,
        "questions": questions,
        "ready": len(questions) == 0,
    }
