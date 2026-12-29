from pathlib import Path

import pymupdf

from tc_agent.esign.docusign import DocuSignProvider, merge_package
from tc_agent.signed_docs import parse_docusign_event
from tests.helpers import make_flat_form


def _docs(pdf: Path, spots: list[dict]) -> list[dict]:
    return [{"path": str(pdf), "name": pdf.name, "spots": spots}]


def test_docusign_dry_run_places_tabs_and_routes_cobuyer(tmp_path: Path):
    pdf = tmp_path / "draft.pdf"
    make_flat_form(pdf)
    spots = [
        {
            "id": "buyer_signature",
            "role": "Buyer",
            "kind": "signature",
            "page": 1,
            "x": 90.4,
            "y": 622.2,
            "when": "send",
        },
        {
            "id": "buyer_initial",
            "role": "Buyer",
            "kind": "initial",
            "page": 1,
            "x": 40,
            "y": 700,
            "when": "send",
        },
        {
            "id": "buyer_date",
            "role": "Buyer",
            "kind": "date",
            "page": 1,
            "x": 300,
            "y": 622,
            "when": "send",
        },
        {
            "id": "cobuyer_signature",
            "role": "Buyer2",
            "kind": "signature",
            "page": 1,
            "anchor": "Co-buyer signature",
            "when": "send",
        },
        {
            "id": "seller_signature",
            "role": "Seller",
            "kind": "signature",
            "page": 1,
            "x": 90,
            "y": 680,
            "when": "later",
        },
    ]
    signers = [
        {"role": "Buyer", "name": "Alex Buyer", "email": "alex@example.com"},
        {"role": "Buyer2", "name": "Jordan Buyer", "email": "jordan@example.com"},
    ]
    dry = DocuSignProvider().create_submission(
        title="Sample",
        documents=_docs(pdf, spots),
        signers=signers,
        dry_run=True,
        webhook_url="https://example.test",
    )
    assert dry["dry_run"] is True
    signers_out = dry["request"]["recipients"]["signers"]
    assert signers_out[0]["routingOrder"] == "1"
    assert signers_out[1]["routingOrder"] == "2"
    tabs = signers_out[0]["tabs"]
    assert tabs["signHereTabs"][0]["xPosition"] == "90"
    assert tabs["initialHereTabs"]
    assert tabs["dateSignedTabs"]
    assert signers_out[1]["tabs"]["signHereTabs"][0]["anchorString"] == "Co-buyer signature"
    assert dry["request"]["eventNotification"]["url"].endswith("/webhooks/docusign")
    assert dry["request"]["documents"][0]["documentBase64"].startswith("<base64")
    assert len(dry["request"]["documents"]) == 1


def test_docusign_merged_envelope_shifts_pages(tmp_path: Path):
    first = tmp_path / "one.pdf"
    second = tmp_path / "two.pdf"
    make_flat_form(first)
    make_flat_form(second)
    documents = [
        {
            "path": str(first),
            "name": "one.pdf",
            "spots": [{"role": "Buyer", "kind": "signature", "page": 1, "x": 10, "y": 20, "when": "send"}],
        },
        {
            "path": str(second),
            "name": "two.pdf",
            "spots": [{"role": "Buyer", "kind": "signature", "page": 1, "x": 30, "y": 40, "when": "send"}],
        },
    ]
    merged = merge_package(documents, tmp_path / "merged.pdf")
    assert len(merged) == 1
    assert [spot["page"] for spot in merged[0]["spots"]] == [1, 2]
    doc = pymupdf.open(merged[0]["path"])
    assert doc.page_count == 2
    doc.close()

    dry = DocuSignProvider().create_submission(
        title="Sample",
        documents=documents,
        signers=[{"role": "Buyer", "name": "Alex Buyer", "email": "alex@example.com"}],
        dry_run=True,
        document_mode="merged",
        merged_path=tmp_path / "package-merged.pdf",
    )
    assert dry["document_mode"] == "merged"
    assert len(dry["request"]["documents"]) == 1
    pages = [tab["pageNumber"] for tab in dry["request"]["recipients"]["signers"][0]["tabs"]["signHereTabs"]]
    assert pages == ["1", "2"]


def test_docusign_mock_http_and_download(tmp_path: Path, monkeypatch):
    pdf = tmp_path / "draft.pdf"
    make_flat_form(pdf)
    docs = _docs(
        pdf,
        [{"role": "Buyer", "kind": "signature", "page": 1, "x": 90, "y": 622, "when": "send"}],
    )
    signers = [{"role": "Buyer", "name": "Alex Buyer", "email": "alex@example.com"}]

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        assert method == "POST"
        assert url.endswith("/envelopes")
        assert payload["status"] == "sent"
        assert payload["recipients"]["signers"][0]["tabs"]["signHereTabs"]
        return {"envelopeId": "env-1", "status": "sent"}

    downloads = []

    def fake_download(url, dest, headers=None):
        downloads.append(url)
        dest.write_bytes(b"%PDF-signed")
        return dest

    monkeypatch.setenv("DOCUSIGN_ACCESS_TOKEN", "token")
    monkeypatch.setenv("DOCUSIGN_ACCOUNT_ID", "acct")
    monkeypatch.setattr("tc_agent.esign.docusign.http_json", fake_http)
    monkeypatch.setattr("tc_agent.esign.docusign.http_download", fake_download)
    live = DocuSignProvider().create_submission(title="Sample", documents=docs, signers=signers, dry_run=False)
    assert live["response"]["envelopeId"] == "env-1"
    saved = DocuSignProvider().download_completed("env-1", tmp_path / "signed")
    assert [path.name for path in saved] == ["combined-signed.pdf", "certificate-of-completion.pdf"]
    assert downloads[0].endswith("/documents/combined")
    assert downloads[1].endswith("/documents/certificate")


def test_docusign_stays_dry_run_without_keys(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("DOCUSIGN_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("DOCUSIGN_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("DOCUSIGN_INTEGRATION_KEY", raising=False)
    pdf = tmp_path / "draft.pdf"
    make_flat_form(pdf)
    result = DocuSignProvider().create_submission(
        title="Sample",
        documents=_docs(pdf, []),
        signers=[{"role": "Buyer", "name": "Alex", "email": "alex@example.com"}],
        dry_run=False,
    )
    assert result["dry_run"] is True


def test_parse_connect_and_event_notification_payloads():
    envelope_id, status = parse_docusign_event(
        b'{"event":"envelope-completed","data":{"envelopeId":"abc","envelopeSummary":{"status":"completed"}}}',
        {"event": "envelope-completed", "data": {"envelopeId": "abc", "envelopeSummary": {"status": "completed"}}},
    )
    assert envelope_id == "abc"
    assert status == "completed"
    xml = b"<DocuSignEnvelopeInformation><EnvelopeStatus><EnvelopeID>xyz</EnvelopeID><Status>Completed</Status></EnvelopeStatus></DocuSignEnvelopeInformation>"
    envelope_id, status = parse_docusign_event(xml, {})
    assert envelope_id == "xyz"
    assert status == "Completed"
