"""Send an approved package for signature. Refuses without agent approval."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tc_agent.config_loader import find_map, load_brokerage, load_pack
from tc_agent.esign.base import get_provider
from tc_agent.field_map import load_field_map
from tc_agent.paths import repo_root
from tc_agent.review import require_approval
from tc_agent.signed_docs import record_submission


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


def send_for_signature(
    folder: Path,
    *,
    signers: list[dict[str, Any]],
    provider_name: str | None = None,
    dry_run: bool = False,
    root: Path | None = None,
) -> dict[str, Any]:
    root = root or repo_root()
    require_approval(folder)
    brokerage = load_brokerage(root)
    provider_name = provider_name or brokerage.get("signature_platform") or "docuseal"
    if provider_name in {"none", ""}:
        raise RuntimeError("No signature platform is configured. Set signature_platform in config/brokerage.yaml.")
    documents = _spots_for_folder(folder, root)
    missing = [d["name"] for d in documents if not Path(d["path"]).is_file()]
    if missing:
        raise FileNotFoundError(f"Draft PDFs missing: {', '.join(missing)}")
    provider = get_provider(provider_name)
    offer = json.loads((folder / "offer.json").read_text()) if (folder / "offer.json").is_file() else {}
    title = f"Please sign: {offer.get('property_address') or folder.name}"
    result = provider.create_submission(
        title=title,
        documents=documents,
        signers=signers,
        dry_run=dry_run,
    )
    submission_id = None
    response = result.get("response")
    if isinstance(response, dict):
        submission_id = response.get("id") or response.get("envelopeId")
    elif isinstance(response, list) and response:
        submission_id = response[0].get("submission_id") or response[0].get("id")
    record = {
        "provider": provider_name,
        "dry_run": bool(result.get("dry_run")),
        "submission_id": submission_id,
        "signers": signers,
        "result": result,
    }
    record_submission(folder, record)
    sent_dir = folder / "sent"
    sent_dir.mkdir(exist_ok=True)
    (sent_dir / "esign-request.json").write_text(json.dumps(record, indent=2))
    return record
