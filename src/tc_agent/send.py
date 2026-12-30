"""Send an approved package for signature. Refuses without agent approval."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tc_agent.config_loader import find_map, load_brokerage, load_pack
from tc_agent.dotloop_flow import upload_package
from tc_agent.esign.base import get_provider
from tc_agent.field_map import load_field_map
from tc_agent.crm.store import sync_status_for_folder
from tc_agent.paths import repo_root
from tc_agent.review import require_approval
from tc_agent.signed_docs import record_submission
from tc_agent.signing_path import signing_path_from_config, uses_dotloop_compliance, uses_dotloop_signing


def _spots_for_folder(folder: Path, root: Path) -> list[dict[str, Any]]:
    package = json.loads((folder / "package.json").read_text())
    pack = load_pack(root)
    documents = []
    for item in package.get("selected") or []:
        form_id = item["id"]
        spec = (pack.get("forms") or {}).get(form_id) or {}
        pdf = folder / "drafts" / f"{form_id}.pdf"
        map_path = find_map(spec, root)
        spots = []
        page_width, page_height = 612, 792
        if map_path:
            fmap = load_field_map(map_path)
            page_width, page_height = fmap.page_width, fmap.page_height
            for spot in fmap.signatures:
                spots.append(
                    {
                        "id": f"{form_id}:{spot.id}",
                        "role": spot.role,
                        "kind": spot.kind,
                        "page": spot.page,
                        "x": spot.x,
                        "y": spot.y,
                        "w": spot.w,
                        "h": spot.h,
                        "required": spot.required,
                        "when": spot.when,
                        "anchor": spot.anchor,
                    }
                )
        documents.append(
            {
                "path": str(pdf),
                "name": f"{form_id}.pdf",
                "spots": spots,
                "page_width": page_width,
                "page_height": page_height,
            }
        )
    return documents


def _role_key(role: Any) -> str:
    return str(role or "").strip().lower()


def _required_send_roles(documents: list[dict[str, Any]]) -> list[str]:
    roles: list[str] = []
    seen: set[str] = set()
    for doc in documents:
        for spot in doc.get("spots") or []:
            if spot.get("when") == "later":
                continue
            if not spot.get("required", True):
                continue
            role = str(spot.get("role") or "").strip()
            key = _role_key(role)
            if not key or key in seen:
                continue
            seen.add(key)
            roles.append(role)
    return roles


def complete_signers(
    signers: list[dict[str, Any]],
    documents: list[dict[str, Any]],
    brokerage: dict[str, Any],
) -> list[dict[str, Any]]:
    """Fill the Licensee from brokerage setup when needed, then refuse a send that is missing a required signer."""
    completed = [dict(signer) for signer in signers]
    present = {_role_key(signer.get("role")) for signer in completed}
    required_roles = _required_send_roles(documents)

    if "licensee" in {_role_key(role) for role in required_roles} and "licensee" not in present:
        agent = brokerage.get("agent") or {}
        name = str(agent.get("name") or "").strip()
        email = str(agent.get("email") or "").strip()
        if not name or not email:
            raise ValueError(
                "This package needs a Licensee signer for the agent's signature and date. "
                'Pass --signer "Licensee,Name,email", or finish brokerage setup so the agent name and email can be used.'
            )
        completed.append({"role": "Licensee", "name": name, "email": email})
        present.add("licensee")

    missing = [role for role in required_roles if _role_key(role) not in present]
    if missing:
        needed = ", ".join(missing)
        raise ValueError(
            f"Send is missing required signer role(s): {needed}. "
            'Pass --signer "role,name,email" for each required signer. '
            "Buyer2 is optional and is only needed when a co-buyer is on the deal."
        )
    return completed


def send_for_signature(
    folder: Path,
    *,
    signers: list[dict[str, Any]],
    provider_name: str | None = None,
    dry_run: bool = False,
    document_mode: str | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    root = root or repo_root()
    require_approval(folder)
    brokerage = load_brokerage(root)
    path = signing_path_from_config(brokerage, provider_name)
    documents = _spots_for_folder(folder, root)
    signers = complete_signers(signers, documents, brokerage)
    if uses_dotloop_signing(path):
        uploaded = upload_package(folder, signers=signers, dry_run=dry_run, root=root)
        record = {
            "provider": "dotloop",
            "signing_path": path,
            "dry_run": bool(uploaded.get("dry_run")),
            "submission_id": uploaded.get("loop_id"),
            "signers": signers,
            "result": uploaded,
        }
        record_submission(folder, record)
        sent_dir = folder / "sent"
        sent_dir.mkdir(exist_ok=True)
        (sent_dir / "esign-request.json").write_text(json.dumps(record, indent=2))
        if not record["dry_run"]:
            sync_status_for_folder(folder, "Out for Signature", root)
        return record

    missing = [d["name"] for d in documents if not Path(d["path"]).is_file()]
    if missing:
        raise FileNotFoundError(f"Draft PDFs missing: {', '.join(missing)}")
    provider = get_provider("docusign")
    offer = json.loads((folder / "offer.json").read_text()) if (folder / "offer.json").is_file() else {}
    title = f"Please sign: {offer.get('property_address') or folder.name}"
    mode = document_mode or brokerage.get("docusign_document_mode") or "separate"
    result = provider.create_submission(
        title=title,
        documents=documents,
        signers=signers,
        dry_run=dry_run,
        document_mode=mode,
        merged_path=folder / "drafts" / "package-merged.pdf",
    )
    submission_id = None
    response = result.get("response")
    if isinstance(response, dict):
        submission_id = response.get("envelopeId") or response.get("id")
    record = {
        "provider": "docusign",
        "signing_path": path,
        "compliance_upload": uses_dotloop_compliance(path),
        "dry_run": bool(result.get("dry_run")),
        "submission_id": submission_id,
        "document_mode": mode,
        "signers": signers,
        "result": result,
    }
    record_submission(folder, record)
    sent_dir = folder / "sent"
    sent_dir.mkdir(exist_ok=True)
    (sent_dir / "esign-request.json").write_text(json.dumps(record, indent=2))
    if not record["dry_run"]:
        sync_status_for_folder(folder, "Out for Signature", root)
    return record
