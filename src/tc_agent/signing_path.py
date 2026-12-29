"""Resolve the brokerage signing path.

Allowed values:
- docusign
- dotloop
- docusign + dotloop compliance upload
"""

from __future__ import annotations

from typing import Any

DOCUSIGN = "docusign"
DOTLOOP = "dotloop"
COMPLIANCE = "docusign + dotloop compliance upload"


def normalize_signing_path(value: str | None) -> str:
    raw = (value or DOCUSIGN).strip().lower()
    compact = " ".join(raw.replace("_", " ").replace("+", " + ").split())
    if compact in {"dotloop"}:
        return DOTLOOP
    if "dotloop" in compact and "docusign" in compact:
        return COMPLIANCE
    if compact in {"docusign", "docusign compliance", ""}:
        return DOCUSIGN
    if "compliance" in compact and "dotloop" in compact:
        return COMPLIANCE
    raise ValueError(
        "signing_path must be 'docusign', 'dotloop', or 'docusign + dotloop compliance upload'"
    )


def signing_path_from_config(brokerage: dict[str, Any], override: str | None = None) -> str:
    if override:
        return normalize_signing_path(override)
    if brokerage.get("signing_path"):
        return normalize_signing_path(str(brokerage.get("signing_path")))
    # Older configs used signature_platform. DocuSign is the only e-sign provider.
    legacy = str(brokerage.get("signature_platform") or "").strip().lower()
    if legacy == "dotloop":
        return DOTLOOP
    if brokerage.get("dotloop_compliance_upload"):
        return COMPLIANCE
    return DOCUSIGN


def uses_docusign(path: str) -> bool:
    return path in {DOCUSIGN, COMPLIANCE}


def uses_dotloop_signing(path: str) -> bool:
    return path == DOTLOOP


def uses_dotloop_compliance(path: str) -> bool:
    return path == COMPLIANCE
