"""DocuSign eSignature REST provider.

Builds one envelope for the whole package, either as separate documents or as
one merged PDF. Signature, initial, and date tabs come from the field maps and
are placed by PDF-point coordinates (origin top-left) or by anchor text.
Buyer signs before co-buyer unless the caller sets a different routing order.
"""

from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any

import pymupdf

from tc_agent.esign.base import ESignProvider, http_download, http_json
from tc_agent.esign.docusign_auth import access_token

ROLE_ORDER = {
    "buyer": "1",
    "buyer2": "2",
    "co-buyer": "2",
    "cobuyer": "2",
    "licensee": "3",
    "seller": "4",
    "seller2": "5",
}


def merge_package(documents: list[dict[str, Any]], dest: Path) -> list[dict[str, Any]]:
    """Merge package PDFs and shift each signature spot onto the merged page."""
    merged = pymupdf.open()
    spots: list[dict[str, Any]] = []
    page_offset = 0
    try:
        for doc in documents:
            src = pymupdf.open(doc["path"])
            try:
                merged.insert_pdf(src)
                for spot in doc.get("spots") or []:
                    shifted = dict(spot)
                    shifted["page"] = int(spot["page"]) + page_offset
                    spots.append(shifted)
                page_offset += src.page_count
            finally:
                src.close()
        dest.parent.mkdir(parents=True, exist_ok=True)
        merged.save(dest)
    finally:
        merged.close()
    return [
        {
            "path": str(dest),
            "name": dest.name,
            "spots": spots,
            "page_width": documents[0].get("page_width") if documents else 612,
            "page_height": documents[0].get("page_height") if documents else 792,
        }
    ]


class DocuSignProvider(ESignProvider):
    name = "docusign"

    def __init__(self) -> None:
        self.account_id = os.environ.get("DOCUSIGN_ACCOUNT_ID", "").strip()
        self.base_url = os.environ.get(
            "DOCUSIGN_BASE_URL", "https://demo.docusign.net/restapi"
        ).rstrip("/")
        self._token = ""

    def token(self) -> str:
        if not self._token:
            self._token = access_token()
        return self._token

    def configured(self) -> bool:
        return bool(self.account_id and self.token())

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token()}",
            "Accept": "application/json",
        }

    def build_envelope(
        self,
        *,
        title: str,
        documents: list[dict[str, Any]],
        signers: list[dict[str, Any]],
        status: str = "sent",
        webhook_url: str | None = None,
    ) -> dict[str, Any]:
        docs = []
        role_ids: dict[str, str] = {}
        signer_payload = []
        for index, signer in enumerate(signers, start=1):
            role = signer.get("role") or f"Signer{index}"
            role_ids[role] = str(index)
            role_ids[role.lower()] = str(index)
            routing = signer.get("routing_order") or ROLE_ORDER.get(role.lower()) or str(index)
            signer_payload.append(
                {
                    "email": signer["email"],
                    "name": signer.get("name") or signer["email"],
                    "recipientId": str(index),
                    "routingOrder": str(routing),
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
                recipient_id = role_ids.get(role) or role_ids.get(str(role).lower())
                if not recipient_id:
                    if spot.get("required", True):
                        raise ValueError(
                            f"Missing signer for required role {role}. "
                            "A send cannot go out with a required signature, initial, or date left off."
                        )
                    continue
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

        envelope: dict[str, Any] = {
            "emailSubject": title,
            "status": status,
            "documents": docs,
            "recipients": {"signers": signer_payload},
        }
        if webhook_url:
            envelope["eventNotification"] = {
                "url": webhook_url,
                "loggingEnabled": "true",
                "requireAcknowledgment": "true",
                "includeDocuments": "false",
                "envelopeEvents": [{"envelopeEventStatusCode": "completed"}],
            }
        return envelope

    def create_submission(
        self,
        *,
        title: str,
        documents: list[dict[str, Any]],
        signers: list[dict[str, Any]],
        dry_run: bool = False,
        document_mode: str = "separate",
        webhook_url: str | None = None,
        merged_path: Path | None = None,
    ) -> dict[str, Any]:
        mode = (document_mode or "separate").strip().lower()
        package = documents
        if mode == "merged":
            if merged_path is None:
                merged_path = Path(documents[0]["path"]).parent / "package-merged.pdf"
            package = merge_package(documents, merged_path)
        webhook_url = webhook_url or os.environ.get("TC_WEBHOOK_PUBLIC_URL", "").strip() or None
        if webhook_url and not webhook_url.rstrip("/").endswith("/webhooks/docusign"):
            webhook_url = webhook_url.rstrip("/") + "/webhooks/docusign"
        envelope = self.build_envelope(
            title=title,
            documents=package,
            signers=signers,
            webhook_url=webhook_url,
        )
        if dry_run or not self.configured():
            preview = {
                **envelope,
                "documents": [
                    {**doc, "documentBase64": f"<base64 {len(doc['documentBase64'])} chars>"}
                    for doc in envelope["documents"]
                ],
            }
            reason = (
                "dry-run requested"
                if dry_run
                else "DocuSign is not configured. Set DOCUSIGN_ACCOUNT_ID and either JWT credentials, an OAuth token, or DOCUSIGN_ACCESS_TOKEN."
            )
            return {
                "provider": self.name,
                "dry_run": True,
                "reason": reason,
                "document_mode": mode,
                "request": preview,
            }
        url = f"{self.base_url}/v2.1/accounts/{self.account_id}/envelopes"
        result = http_json("POST", url, headers=self._headers(), payload=envelope)
        return {
            "provider": self.name,
            "dry_run": False,
            "document_mode": mode,
            "response": result,
        }

    def get_status(self, submission_id: str) -> dict[str, Any]:
        if not self.configured():
            return {"provider": self.name, "dry_run": True, "id": submission_id, "status": "unknown"}
        url = f"{self.base_url}/v2.1/accounts/{self.account_id}/envelopes/{submission_id}"
        result = http_json("GET", url, headers=self._headers())
        return {"provider": self.name, "dry_run": False, "response": result}

    def download_completed(self, submission_id: str, dest_dir: Path) -> list[Path]:
        if not self.configured():
            raise RuntimeError("DocuSign is not configured")
        dest_dir.mkdir(parents=True, exist_ok=True)
        headers = self._headers()
        combined = dest_dir / "combined-signed.pdf"
        certificate = dest_dir / "certificate-of-completion.pdf"
        base = f"{self.base_url}/v2.1/accounts/{self.account_id}/envelopes/{submission_id}/documents"
        http_download(f"{base}/combined", combined, headers)
        http_download(f"{base}/certificate", certificate, headers)
        return [combined, certificate]
