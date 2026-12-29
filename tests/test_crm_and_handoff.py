import json
from pathlib import Path

import pytest

from tc_agent.crm.local import LocalStore
from tc_agent.crm.mapping import offer_from_records
from tc_agent.crm.match import lookup_by_name
from tc_agent.crm.notion import setup_databases
from tc_agent.crm.store import lookup_client, start_or_update_deal
from tc_agent.handoff import approve_handoff, prepare_handoff, send_handoff
from tc_agent.inbox_monitor import check_inbox
from tc_agent.signed_docs import save_completed
from tests.helpers import make_repo

DEMO = json.loads((Path(__file__).resolve().parents[1] / "examples" / "crm-demo.json").read_text())


def _seed(root: Path) -> None:
    path = root / "crm" / "store.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(DEMO))


def test_fuzzy_lookup_and_ambiguous_names():
    found = lookup_by_name("Alex Buyer", DEMO["clients"])
    assert found["status"] == "found"
    assert found["record"]["Email"] == "alex.buyer@example.com"
    close = lookup_by_name("Alex", DEMO["clients"])
    assert close["status"] == "ambiguous"
    assert {item["Name"] for item in close["matches"]} == {"Alex Buyer", "Alexis Buyer"}


def test_deal_maps_onto_offer_fields(tmp_path: Path):
    root = make_repo(tmp_path)
    _seed(root)
    result = start_or_update_deal(
        {
            "Property Address": "123 Sample Street",
            "client_name": "Alex Buyer",
            "listing_agent_name": "Lee Lister",
            "City": "Jackson",
            "Zip": "39201",
            "Offer Price": 250000,
            "Earnest Money": "1%",
            "Closing Date": "2026-03-15",
            "Seller Concessions": "3%",
            "Offer Expiration": "2026-02-03",
            "Year Built": 1965,
            "Status": "Drafting",
        },
        root,
    )
    offer = result["offer"]
    assert offer["buyer_name"] == "Alex Buyer"
    assert offer["buyer_name_2"] == "Jordan Buyer"
    assert offer["purchase_price"] == 250000
    assert offer["listing_agent_email"] == "lee.lister@example.com"
    assert offer["conditions"]["built_before_1978"] is True
    assert Path(result["folder"], "offer.json").is_file()
    looked = lookup_client("Alex Buyer", root)
    assert looked["status"] == "found"


def test_ambiguous_client_stops_deal_start(tmp_path: Path):
    root = make_repo(tmp_path)
    _seed(root)
    with pytest.raises(RuntimeError, match="Ambiguous client"):
        start_or_update_deal({"Property Address": "9 Other Street", "client_name": "Alex"}, root)


def test_notion_setup_dry_run_without_token(monkeypatch):
    monkeypatch.delenv("NOTION_TOKEN", raising=False)
    result = setup_databases(parent_page_id="", dry_run=False)
    assert result["dry_run"] is True
    assert result["request"]["clients"]["properties"]["Name"]["title"] == {}
    assert "Buyer" in [item["name"] for item in result["request"]["clients"]["properties"]["Client Type"]["select"]["options"]]


def test_notion_reads_number_and_select_properties(monkeypatch):
    from tc_agent.crm.notion import page_to_record

    record = page_to_record(
        {
            "id": "deal-1",
            "properties": {
                "Property Address": {"type": "title", "title": [{"plain_text": "123 Sample Street"}]},
                "Offer Price": {"type": "number", "number": 250000},
                "Earnest Money": {"type": "number", "number": 2500},
                "Seller Concessions": {"type": "number", "number": 7500},
                "Year Built": {"type": "number", "number": 1998},
                "Closing Date": {"type": "date", "date": {"start": "2027-03-15"}},
                "Offer Expiration": {"type": "date", "date": {"start": "2027-02-03"}},
                "Status": {"type": "select", "select": {"name": "Drafting"}},
                "Client": {"type": "relation", "relation": [{"id": "client-1"}]},
                "Listing Agent": {"type": "relation", "relation": [{"id": "agent-1"}]},
            },
        }
    )
    assert record["Earnest Money"] == 2500
    assert record["Seller Concessions"] == 7500
    assert record["Status"] == "Drafting"
    assert record["Client"] == ["client-1"]

    client = page_to_record(
        {
            "id": "client-1",
            "properties": {
                "Name": {"type": "title", "title": [{"plain_text": "Alex Buyer"}]},
                "Email": {"type": "email", "email": "alex.buyer@example.com"},
                "Phone": {"type": "phone_number", "phone_number": "601-555-0100"},
                "Co-Buyer Email": {"type": "email", "email": "jordan.buyer@example.com"},
                "Pre-Approval Amount": {"type": "number", "number": 275000},
                "Client Type": {"type": "select", "select": {"name": "Buyer"}},
                "Status": {"type": "select", "select": {"name": "Active"}},
            },
        }
    )
    assert client["Phone"] == "601-555-0100"
    assert client["Pre-Approval Amount"] == 275000
    assert client["Status"] == "Active"


def test_notion_writes_follow_live_property_types(monkeypatch):
    from tc_agent.crm.notion import NotionStore

    writes = []

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        if method == "GET" and url.endswith("/databases/deals"):
            return {
                "properties": {
                    "Property Address": {"type": "title"},
                    "Offer Price": {"type": "number"},
                    "Earnest Money": {"type": "number"},
                    "Seller Concessions": {"type": "number"},
                    "Status": {"type": "select"},
                    "Closing Date": {"type": "date"},
                }
            }
        if method == "GET" and url.endswith("/databases/text-deals"):
            return {
                "properties": {
                    "Property Address": {"type": "title"},
                    "Offer Price": {"type": "number"},
                    "Earnest Money": {"type": "rich_text"},
                    "Seller Concessions": {"type": "rich_text"},
                    "Status": {"type": "select"},
                }
            }
        if method == "POST" and url.endswith("/query"):
            return {"results": [], "has_more": False}
        if method == "POST" and url.endswith("/pages"):
            writes.append(payload)
            return {"id": "new-deal", "properties": {}}
        raise AssertionError(f"unexpected {method} {url}")

    monkeypatch.setenv("NOTION_TOKEN", "secret")
    monkeypatch.setenv("NOTION_CLIENTS_DATABASE_ID", "clients")
    monkeypatch.setenv("NOTION_AGENTS_DATABASE_ID", "agents")
    monkeypatch.setenv("NOTION_DEALS_DATABASE_ID", "deals")
    monkeypatch.setattr("tc_agent.crm.notion.http_json", fake_http)
    store = NotionStore()
    store.upsert_deal(
        {
            "Property Address": "123 Sample Street",
            "Offer Price": 250000,
            "Earnest Money": "1%",
            "Seller Concessions": "3%",
            "Closing Date": "2027-03-15",
            "Status": "Drafting",
        }
    )
    props = writes[0]["properties"]
    assert props["Earnest Money"] == {"number": 2500}
    assert props["Seller Concessions"] == {"number": 7500}
    assert props["Status"] == {"select": {"name": "Drafting"}}
    assert props["Closing Date"] == {"date": {"start": "2027-03-15"}}

    store.deals_id = "text-deals"
    store._types.clear()
    store.upsert_deal(
        {
            "Property Address": "123 Sample Street",
            "Offer Price": 250000,
            "Earnest Money": "1%",
            "Seller Concessions": "3%",
            "Status": "Drafting",
        }
    )
    text_props = writes[1]["properties"]
    assert text_props["Earnest Money"]["rich_text"][0]["text"]["content"] == "1%"
    assert text_props["Seller Concessions"]["rich_text"][0]["text"]["content"] == "3%"


def test_notion_client_status_writes_as_select(monkeypatch):
    from tc_agent.crm.notion import NotionStore

    writes = []

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        if method == "GET":
            return {
                "properties": {
                    "Name": {"type": "title"},
                    "Email": {"type": "email"},
                    "Phone": {"type": "phone_number"},
                    "Status": {"type": "select"},
                    "Client Type": {"type": "select"},
                    "Pre-Approval Amount": {"type": "number"},
                }
            }
        if method == "POST" and url.endswith("/query"):
            return {"results": [], "has_more": False}
        if method == "POST" and url.endswith("/pages"):
            writes.append(payload)
            return {"id": "client-1", "properties": {}}
        raise AssertionError(f"unexpected {method} {url}")

    monkeypatch.setenv("NOTION_TOKEN", "secret")
    monkeypatch.setenv("NOTION_CLIENTS_DATABASE_ID", "clients")
    monkeypatch.setenv("NOTION_AGENTS_DATABASE_ID", "agents")
    monkeypatch.setenv("NOTION_DEALS_DATABASE_ID", "deals")
    monkeypatch.setattr("tc_agent.crm.notion.http_json", fake_http)
    NotionStore().upsert_client(
        {
            "Name": "Alex Buyer",
            "Email": "alex.buyer@example.com",
            "Phone": "601-555-0100",
            "Status": "Active",
            "Client Type": "Buyer",
            "Pre-Approval Amount": 275000,
        }
    )
    props = writes[0]["properties"]
    assert props["Status"] == {"select": {"name": "Active"}}
    assert props["Email"] == {"email": "alex.buyer@example.com"}
    assert props["Phone"] == {"phone_number": "601-555-0100"}
    assert props["Pre-Approval Amount"] == {"number": 275000.0}


def test_notion_query_is_mocked(monkeypatch):
    from tc_agent.crm.notion import NotionStore

    def fake_http(method, url, headers=None, payload=None, timeout=60):
        assert method == "POST"
        assert url.endswith("/query")
        return {
            "results": [
                {
                    "id": "page-1",
                    "properties": {
                        "Name": {"type": "title", "title": [{"plain_text": "Alex Buyer"}]},
                        "Email": {"type": "email", "email": "alex.buyer@example.com"},
                    },
                }
            ],
            "has_more": False,
        }

    monkeypatch.setenv("NOTION_TOKEN", "secret")
    monkeypatch.setenv("NOTION_CLIENTS_DATABASE_ID", "clients")
    monkeypatch.setenv("NOTION_AGENTS_DATABASE_ID", "agents")
    monkeypatch.setenv("NOTION_DEALS_DATABASE_ID", "deals")
    monkeypatch.setattr("tc_agent.crm.notion.http_json", fake_http)
    rows = NotionStore().list_clients()
    assert rows[0]["Name"] == "Alex Buyer"


def test_handoff_requires_approval_and_dry_run_does_not_send(tmp_path: Path):
    root = make_repo(tmp_path)
    _seed(root)
    started = start_or_update_deal(
        {
            "Property Address": "123 Sample Street",
            "client_name": "Alex Buyer",
            "listing_agent_name": "Lee Lister",
            "Offer Price": 250000,
        },
        root,
    )
    folder = Path(started["folder"])
    signed = folder / "signed"
    signed.mkdir(exist_ok=True)
    (signed / "combined-signed.pdf").write_bytes(b"%PDF-signed")
    draft = prepare_handoff(folder, root)
    assert draft["status"] == "awaiting_realtor_approval"
    assert draft["to"] == "lee.lister@example.com"
    assert "not sent until the realtor approves" not in draft["body"]
    assert draft["notice"] == "This draft is not sent until the realtor approves it."
    assert draft["body"] == "Please find the signed offer package for 123 Sample Street attached."
    with pytest.raises(PermissionError):
        send_handoff(folder, root=root)
    approve_handoff(folder, "Alex Agent")
    sent = send_handoff(folder, dry_run=True, root=root)
    assert sent["result"]["sent"] is False
    store = LocalStore(root / "crm" / "store.json")
    assert store.find_deal("123 Sample Street")["Status"] == "Signed"


class FakeInbox:
    name = "fake"

    def fetch_recent(self, limit=20):
        return [
            {
                "id": "m1",
                "subject": "Counteroffer on 123 Sample Street",
                "from": "lee.lister@example.com",
                "body": "Seller counteroffer. Purchase price $245,000. Closing date March 20, 2026.",
                "attachments": [{"filename": "counter.txt", "bytes": b"Purchase price $245,000."}],
            }
        ]


def test_inbox_matches_counter_and_summarizes(tmp_path: Path):
    root = make_repo(tmp_path)
    _seed(root)
    start_or_update_deal(
        {"Property Address": "123 Sample Street", "client_name": "Alex Buyer", "Offer Price": 250000},
        root,
    )
    result = check_inbox(root, inbox=FakeInbox())
    assert result["handled"][0]["action"] == "counter"
    folder = Path(root / "transactions" / "123-sample-street")
    assert (folder / "counters" / "summary.md").is_file()
    assert "245,000" in (folder / "counters" / "summary.md").read_text()
    store = LocalStore(root / "crm" / "store.json")
    assert store.find_deal("123 Sample Street")["Status"] == "Counter Received"


def test_completion_prepares_handoff_without_sending(tmp_path: Path, monkeypatch):
    root = make_repo(tmp_path)
    _seed(root)
    started = start_or_update_deal(
        {
            "Property Address": "123 Sample Street",
            "client_name": "Alex Buyer",
            "listing_agent_name": "Lee Lister",
        },
        root,
    )
    folder = Path(started["folder"])

    class FakeProvider:
        def download_completed(self, submission_id, dest_dir):
            dest_dir.mkdir(parents=True, exist_ok=True)
            path = dest_dir / "combined-signed.pdf"
            path.write_bytes(b"%PDF")
            return [path]

    monkeypatch.setattr("tc_agent.signed_docs.get_provider", lambda name: FakeProvider())
    saved = save_completed(folder, "docusign", "env-1", root)
    assert saved
    draft = json.loads((folder / "handoff" / "draft.json").read_text())
    assert draft["status"] == "awaiting_realtor_approval"
    assert "not sent until the realtor approves" not in draft["body"]
    store = LocalStore(root / "crm" / "store.json")
    assert store.find_deal("123 Sample Street")["Status"] == "Signed"


def test_offer_mapping_keeps_existing_field_names():
    offer = offer_from_records(
        {"Property Address": "123 Sample Street", "Offer Price": 250000, "City": "Jackson"},
        {"Name": "Alex Buyer", "Co-Buyer Name": "Jordan Buyer", "Email": "alex.buyer@example.com"},
        {"Name": "Lee Lister", "Email": "lee.lister@example.com"},
    )
    assert offer["property_address"] == "123 Sample Street"
    assert offer["buyer_email"] == "alex.buyer@example.com"
    assert offer["listing_agent"] == "Lee Lister"
