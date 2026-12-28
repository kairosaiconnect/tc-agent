"""DocuSeal REST provider.

POST /submissions/pdf with field areas. DocuSeal stores areas as fractions of
the page (0..1), origin top-left. Field maps use PDF points, so this module
converts before sending.

Only signature, initial, and date fields are sent. Everything else is pre-filled.
"""

from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any

from tc_agent.esign.base import ESignProvider, http_download, http_json


def points_to_fraction(spot: dict[str, Any], page_width: float, page_height: float) -> dict[str, Any]:
    return {
        "x": round(float(spot["x"]) / page_width, 6),
        "y": round(float(spot["y"]) / page_height, 6),
        "w": round(float(spot["w"]) / page_width, 6),
        "h": round(float(spot["h"]) / page_height, 6),
        "page": int(spot["page"]),
    }


class DocuSealProvider(ESignProvider):
    name = "docuseal"

    def __init__(self) -> None:
        self.api_key = os.environ.get("DOCUSEAL_API_KEY", "").strip()
        self.base_url = os.environ.get("DOCUSEAL_BASE_URL", "https://api.docuseal.com").rstrip("/")

    def _headers(self) -> dict[str, str]:
        return {"X-Auth-Token": self.api_key, "Accept": "application/json"}

    def build_payload(
        self,
        *,
        title: str,
        documents: list[dict[str, Any]],
        signers: list[dict[str, Any]],
    ) -> dict[str, Any]:
        docs_payload = []
        for index, doc in enumerate(documents, start=1):
            path = Path(doc["path"])
            page_width = float(doc.get("page_width") or 612)
            page_height = float(doc.get("page_height") or 792)
            fields = []
            for spot in doc.get("spots") or []:
                if spot.get("when") == "later":
                    continue
                kind = spot.get("kind") or "signature"
                ds_type = {"signature": "signature", "initial": "initials", "date": "date"}.get(kind, "signature")
                fields.append(
                    {
                        "name": spot["id"],
                        "type": ds_type,
                        "role": spot.get("role") or "Buyer",
                        "required": bool(spot.get("required", True)),
                        "areas": [points_to_fraction(spot, page_width, page_height)],
                    }
                )
            docs_payload.append(
                {
                    "name": doc.get("name") or path.name,
                    "file": base64.b64encode(path.read_bytes()).decode("ascii"),
                    "fields": fields,
                    "position": index,
                }
            )
        submitters = []
        for signer in signers:
            submitters.append(
                {
                    "role": signer.get("role") or signer.get("name"),
                    "email": signer["email"],
                    "name": signer.get("name") or signer["email"],
                }
            )
        return {
            "name": title,
            "documents": docs_payload,
            "submitters": submitters,
            "send_email": True,
        }

    def create_submission(
        self,
        *,
        title: str,
        documents: list[dict[str, Any]],
        signers: list[dict[str, Any]],
        dry_run: bool = False,
    ) -> dict[str, Any]:
        payload = self.build_payload(title=title, documents=documents, signers=signers)
        if dry_run or not self.api_key:
            # Do not include the base64 PDF in the dry-run record.
            preview = {
                **payload,
                "documents": [
                    {**doc, "file": f"<base64 {len(doc['file'])} chars>"} for doc in payload["documents"]
                ],
            }
            return {
                "provider": self.name,
                "dry_run": True,
                "reason": "dry-run requested" if dry_run else "DOCUSEAL_API_KEY is not set",
                "request": preview,
            }
        result = http_json(
            "POST",
            f"{self.base_url}/submissions/pdf",
            headers=self._headers(),
            payload=payload,
        )
        return {"provider": self.name, "dry_run": False, "response": result}

    def get_status(self, submission_id: str) -> dict[str, Any]:
        if not self.api_key:
            return {"provider": self.name, "dry_run": True, "id": submission_id, "status": "unknown"}
        result = http_json(
            "GET",
            f"{self.base_url}/submissions/{submission_id}",
            headers=self._headers(),
        )
        return {"provider": self.name, "dry_run": False, "response": result}

    def download_completed(self, submission_id: str, dest_dir: Path) -> list[Path]:
        if not self.api_key:
            raise RuntimeError("DOCUSEAL_API_KEY is not set")
        result = http_json(
            "GET",
            f"{self.base_url}/submissions/{submission_id}/documents",
            headers=self._headers(),
        )
        saved: list[Path] = []
        dest_dir.mkdir(parents=True, exist_ok=True)
        for doc in result.get("documents") or []:
            url = doc.get("url")
            if not url:
                continue
            name = doc.get("name") or f"{submission_id}.pdf"
            if not name.lower().endswith(".pdf"):
                name += ".pdf"
            saved.append(http_download(url, dest_dir / name))
        return saved
