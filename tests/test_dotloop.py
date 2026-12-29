import json
from pathlib import Path

from tc_agent.dotloop import DotloopClient
from tc_agent.dotloop_flow import fetch_updated_documents, upload_package
from tc_agent.review import approve_checklist
from tc_agent.send import send_for_signature
from tc_agent.workflow import prepare_package
from tests.helpers import make_repo
from tests.test_workflow import _offer


def test_dotloop_dry_run_without_keys(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("DOTLOOP_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("DOTLOOP_PROFILE_ID", raising=False)
    root = make_repo(tmp_path)
    brokerage = root / "config" / "brokerage.yaml"
    brokerage.write_text(brokerage.read_text().replace("signing_path: docusign", "signing_path: dotloop"))
    folder = Path(prepare_package(_offer(), root=root)["folder"])
    approve_checklist(folder, "Alex Agent")
    sent = send_for_signature(
        folder,
        signers=[{"role": "Buyer", "name": "Alex Buyer", "email": "alex.buyer@example.com"}],
        dry_run=True,
        root=root,
    )
    assert sent["provider"] == "dotloop"
    assert sent["dry_run"] is True
    assert "cannot place signature" in sent["result"]["next_step"]
    assert (folder / "drafts" / "package-merged.pdf").is_file()


def test_dotloop_mock_http_creates_loop_and_uploads(tmp_path: Path, monkeypatch):
    root = make_repo(tmp_path)
    folder = Path(prepare_package(_offer(), root=root)["folder"])
    approve_checklist(folder, "Alex Agent")
    calls = []

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        calls.append((method, url, payload))
        if method == "POST" and "/loop-it" in url:
            return {"data": {"id": 34308, "loopUrl": "https://www.dotloop.com/m/loop?viewId=34308"}}
        if method == "PATCH":
            return {"data": payload}
        if method == "POST" and url.endswith("/folder/"):
            return {"data": {"id": 77, "name": payload["name"]}}
        return {"data": {"id": 1}}

    uploads = []

    def fake_upload(self, loop_id, folder_id, pdf, dry_run=False):
        uploads.append((loop_id, folder_id, pdf.name))
        return {"dry_run": False, "response": {"data": {"id": 9, "name": pdf.name}}}

    monkeypatch.setenv("DOTLOOP_ACCESS_TOKEN", "token")
    monkeypatch.setenv("DOTLOOP_PROFILE_ID", "4711")
    monkeypatch.setattr("tc_agent.dotloop.http_json", fake_http)
    monkeypatch.setattr(DotloopClient, "upload_document", fake_upload)
    record = upload_package(
        folder,
        signers=[{"role": "Buyer", "name": "Alex Buyer", "email": "alex.buyer@example.com"}],
        root=root,
    )
    assert record["dry_run"] is False
    assert record["loop_id"] == "34308"
    assert any(method == "POST" and "/loop-it" in url for method, url, _ in calls)
    detail_calls = [payload for method, url, payload in calls if method == "PATCH"]
    assert detail_calls[0]["Financials"]["Purchase/Sale Price"] == "250000"
    assert detail_calls[0]["Property Address"]["Street Name"] == "123 Sample Street"
    assert uploads == [("34308", "77", "package-merged.pdf")]


def test_dotloop_webhook_fetch_downloads_updated_document(tmp_path: Path, monkeypatch):
    folder = tmp_path / "deal"
    folder.mkdir()
    (folder / "dotloop.json").write_text(
        json.dumps(
            {
                "loop_id": "34308",
                "dry_run": False,
                "documents": [{"folder_id": "77", "document_id": "9", "updated": "2026-02-01T00:00:00Z", "name": "package-merged.pdf"}],
            }
        )
    )

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        assert "include_documents=true" in url
        return {
            "data": [
                {
                    "id": 77,
                    "documents": [
                        {
                            "id": 9,
                            "filename": "package-merged.pdf",
                            "updated": "2026-02-02T00:00:00Z",
                        }
                    ],
                }
            ]
        }

    def fake_download(self, loop_id, folder_id, document_id, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"%PDF-signed")
        return dest

    monkeypatch.setenv("DOTLOOP_ACCESS_TOKEN", "token")
    monkeypatch.setenv("DOTLOOP_PROFILE_ID", "4711")
    monkeypatch.setattr("tc_agent.dotloop.http_json", fake_http)
    monkeypatch.setattr(DotloopClient, "download_document", fake_download)
    result = fetch_updated_documents(folder)
    assert result["saved"]
    assert Path(result["saved"][0]).read_bytes().startswith(b"%PDF")


def test_compliance_upload_uses_signed_pdf(tmp_path: Path, monkeypatch):
    root = make_repo(tmp_path)
    folder = Path(prepare_package(_offer(), root=root)["folder"])
    signed = folder / "signed"
    signed.mkdir(exist_ok=True)
    (signed / "combined-signed.pdf").write_bytes(b"%PDF-signed")
    monkeypatch.delenv("DOTLOOP_ACCESS_TOKEN", raising=False)
    record = upload_package(
        folder,
        signers=[{"role": "Buyer", "name": "Alex Buyer", "email": "alex.buyer@example.com"}],
        compliance=True,
        dry_run=True,
        root=root,
    )
    assert record["compliance"] is True
    assert record["uploaded_file"] == "combined-signed.pdf"
    assert record["dry_run"] is True
