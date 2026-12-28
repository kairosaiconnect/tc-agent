"""DocuSign eSignature REST provider (developer sandbox by default).

Creates an envelope with signHere, initialHere, and dateSigned tabs placed by
PDF-point coordinates (origin top-left), or by anchor text when a spot has an
anchor. Only those tab types are used; other fields are pre-filled.
"""

from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any

from tc_agent.esign.base import ESignProvider, http_json


class DocuSignProvider(ESignProvider):
    name = "docusign"

    def __init__(self) -> None:
        self.access_token = os.environ.get("DOCUSIGN_ACCESS_TOKEN", "").strip()
        self.account_id = os.environ.get("DOCUSIGN_ACCOUNT_ID", "").strip()
        self.base_url = os.environ.get(
            "DOCUSIGN_BASE_URL", "https://demo.docusign.net/restapi"
        ).rstrip("/")

    def configured(self) -> bool:
        return bool(self.access_token and self.account_id)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
        }

    def build_envelope(
        self,
        *,
        title: str,
        documents: list[dict[str, Any]],
        signers: list[dict[str, Any]],
        status: str = "sent",
    ) -> dict[str, Any]:
        docs = []
        # recipient_id by role
        role_ids: dict[str, str] = {}
        signer_payload = []
        for index, signer in enumerate(signers, start=1):
            role = signer.get("role") or f"Signer{index}"
            role_ids[role] = str(index)
            signer_payload.append(
                {
                    "email": signer["email"],
                    "name": signer.get("name") or signer["email"],
                    "recipientId": str(index),
                    "routingOrder": str(signer.get("routing_order") or index),
                    "tabs": {"signHereTabs": [], "initialHereTabs": [], "dateSignedTabs": []},
                }
            )

        for doc_index, doc in enumerate(documents, start=1):
            path = Path(doc["path"])
            docs.append(
                {
                    "documentBase64": base64.b64encode(path.read_bytes()).decode("ascii"),
                    "name": doc.get("name") or path.name,
                    "fileExtension": "pdf",
                    "documentId": str(doc_index),
                }
            )
            for spot in doc.get("spots") or []:
                if spot.get("when") == "later":
                    continue
                role = spot.get("role") or (signers[0].get("role") if signers else "Buyer")
                recipient_id = role_ids.get(role) or "1"
                tab: dict[str, Any] = {
                    "documentId": str(doc_index),
                    "recipientId": recipient_id,
                    "pageNumber": str(spot["page"]),
                }
                if spot.get("anchor"):
                    tab["anchorString"] = spot["anchor"]
                    tab["anchorUnits"] = "pixels"
                    tab["anchorXOffset"] = "0"
                    tab["anchorYOffset"] = "0"
                else:
                    tab["xPosition"] = str(int(round(float(spot["x"]))))
                    tab["yPosition"] = str(int(round(float(spot["y"]))))
                kind = spot.get("kind") or "signature"
                target = next(s for s in signer_payload if s["recipientId"] == recipient_id)
                if kind == "initial":
                    target["tabs"]["initialHereTabs"].append(tab)
                elif kind == "date":
                    target["tabs"]["dateSignedTabs"].append(tab)
                else:
                    target["tabs"]["signHereTabs"].append(tab)

        return {
            "emailSubject": title,
            "status": status,
            "documents": docs,
            "recipients": {"signers": signer_payload},
        }

    def create_submission(
        self,
        *,
        title: str,
        documents: list[dict[str, Any]],
        signers: list[dict[str, Any]],
        dry_run: bool = False,
    ) -> dict[str, Any]:
        envelope = self.build_envelope(title=title, documents=documents, signers=signers)
        if dry_run or not self.configured():
            preview = {
                **envelope,
                "documents": [
                    {**doc, "documentBase64": f"<base64 {len(doc['documentBase64'])} chars>"}
                    for doc in envelope["documents"]
                ],
            }
            reason = "dry-run requested" if dry_run else "DOCUSIGN_ACCESS_TOKEN or DOCUSIGN_ACCOUNT_ID is not set"
            return {"provider": self.name, "dry_run": True, "reason": reason, "request": preview}
        url = f"{self.base_url}/v2.1/accounts/{self.account_id}/envelopes"
        result = http_json("POST", url, headers=self._headers(), payload=envelope)
        return {"provider": self.name, "dry_run": False, "response": result}

    def get_status(self, submission_id: str) -> dict[str, Any]:
        if not self.configured():
            return {"provider": self.name, "dry_run": True, "id": submission_id, "status": "unknown"}
        url = f"{self.base_url}/v2.1/accounts/{self.account_id}/envelopes/{submission_id}"
        result = http_json("GET", url, headers=self._headers())
        return {"provider": self.name, "dry_run": False, "response": result}

    def download_completed(self, submission_id: str, dest_dir: Path) -> list[Path]:
        if not self.configured():
            raise RuntimeError("DocuSign is not configured")
        url = (
            f"{self.base_url}/v2.1/accounts/{self.account_id}/envelopes/"
            f"{submission_id}/documents/combined"
        )
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"docusign-{submission_id}.pdf"
        # Combined document is raw PDF bytes.
        from urllib import request

        req = request.Request(url, method="GET")
        for key, value in self._headers().items():
            req.add_header(key, value)
        with request.urlopen(req, timeout=60) as resp:
            dest.write_bytes(resp.read())
        return [dest]
