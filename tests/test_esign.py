from pathlib import Path

from tc_agent.esign.docuseal import DocuSealProvider, points_to_fraction
from tc_agent.esign.docusign import DocuSignProvider
from tests.helpers import make_flat_form


def test_docuseal_fraction_origin_top_left():
    area = points_to_fraction({"x": 306, "y": 396, "w": 61.2, "h": 79.2, "page": 1}, 612, 792)
    assert area["x"] == 0.5
    assert area["y"] == 0.5
    assert area["page"] == 1


def test_docuseal_dry_run_and_mock_http(tmp_path: Path, monkeypatch):
    pdf = tmp_path / "draft.pdf"
    make_flat_form(pdf)
    provider = DocuSealProvider()
    docs = [
        {
            "path": str(pdf),
            "name": "draft.pdf",
            "page_width": 612,
            "page_height": 792,
            "spots": [
                {
                    "id": "buyer_signature",
                    "role": "Buyer",
                    "kind": "signature",
                    "page": 1,
                    "x": 90,
                    "y": 622,
                    "w": 200,
                    "h": 18,
                    "when": "send",
                },
                {
                    "id": "seller_signature",
                    "role": "Seller",
                    "kind": "signature",
                    "page": 1,
                    "x": 90,
                    "y": 680,
                    "w": 200,
                    "h": 18,
                    "when": "later",
                },
            ],
        }
    ]
    signers = [{"role": "Buyer", "name": "Alex Buyer", "email": "alex@example.com"}]
    dry = provider.create_submission(title="Sample", documents=docs, signers=signers, dry_run=True)
    assert dry["dry_run"] is True
    fields = dry["request"]["documents"][0]["fields"]
    assert len(fields) == 1
    assert fields[0]["type"] == "signature"
    assert "<base64" in dry["request"]["documents"][0]["file"]

    calls = []

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        calls.append((method, url, payload))
        return {"id": 42, "status": "pending"}

    monkeypatch.setenv("DOCUSEAL_API_KEY", "test-key")
    monkeypatch.setattr("tc_agent.esign.docuseal.http_json", fake_http)
    live = DocuSealProvider().create_submission(title="Sample", documents=docs, signers=signers, dry_run=False)
    assert live["dry_run"] is False
    assert live["response"]["id"] == 42
    assert calls[0][0] == "POST"
    assert calls[0][1].endswith("/submissions/pdf")
    assert calls[0][2]["documents"][0]["fields"][0]["areas"][0]["page"] == 1


def test_docusign_dry_run_and_mock_http(tmp_path: Path, monkeypatch):
    pdf = tmp_path / "draft.pdf"
    make_flat_form(pdf)
    docs = [
        {
            "path": str(pdf),
            "name": "draft.pdf",
            "spots": [
                {
                    "id": "buyer_signature",
                    "role": "Buyer",
                    "kind": "signature",
                    "page": 1,
                    "x": 90.4,
                    "y": 622.2,
                    "w": 200,
                    "h": 18,
                    "when": "send",
                },
                {
                    "id": "buyer_date",
                    "role": "Buyer",
                    "kind": "date",
                    "page": 1,
                    "x": 300,
                    "y": 622,
                    "w": 80,
                    "h": 16,
                    "when": "send",
                },
            ],
        }
    ]
    signers = [{"role": "Buyer", "name": "Alex Buyer", "email": "alex@example.com"}]
    dry = DocuSignProvider().create_submission(title="Sample", documents=docs, signers=signers, dry_run=True)
    assert dry["dry_run"] is True
    tabs = dry["request"]["recipients"]["signers"][0]["tabs"]
    assert tabs["signHereTabs"][0]["xPosition"] == "90"
    assert tabs["dateSignedTabs"]
    assert "documentBase64" not in dry["request"]["documents"][0] or dry["request"]["documents"][0]["documentBase64"].startswith("<base64")

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        assert method == "POST"
        assert url.endswith("/envelopes")
        assert payload["recipients"]["signers"][0]["tabs"]["signHereTabs"]
        return {"envelopeId": "env-1", "status": "sent"}

    monkeypatch.setenv("DOCUSIGN_ACCESS_TOKEN", "token")
    monkeypatch.setenv("DOCUSIGN_ACCOUNT_ID", "acct")
    monkeypatch.setattr("tc_agent.esign.docusign.http_json", fake_http)
    live = DocuSignProvider().create_submission(title="Sample", documents=docs, signers=signers, dry_run=False)
    assert live["response"]["envelopeId"] == "env-1"
