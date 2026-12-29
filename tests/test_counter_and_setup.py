from pathlib import Path

from tc_agent.counteroffer import diff_terms, parse_terms, run_counter
from tc_agent.values import percent_of
from tc_agent.setup_interview import apply_answers, setup_complete
from tests.helpers import make_repo


def test_one_percent_earnest_is_not_the_full_price():
    assert percent_of(250000, "1%") == 2500
    assert percent_of(250000, 1) == 2500
    assert percent_of(250000, "3%") == 7500


def test_counter_diff_detects_price_and_closing_change():
    text = (
        "Seller counteroffer. Purchase price $245,000. "
        "Closing date March 20, 2026. Earnest money $2,500. "
        "Seller concessions $5,000. Inspection contingency remains."
    )
    parsed = parse_terms(text)
    assert "245,000" in parsed["purchase_price"]
    rows = diff_terms(
        {
            "purchase_price": 250000,
            "closing_date": "2026-03-15",
            "earnest_money": 2500,
            "seller_concessions": 7500,
        },
        parsed,
    )
    changed = {row["term"] for row in rows if row["changed"] == "yes"}
    assert "purchase_price" in changed
    assert "closing_date" in changed


def test_counter_writes_summary(tmp_path: Path):
    folder = tmp_path / "deal"
    folder.mkdir()
    (folder / "offer.json").write_text(
        '{"property_address": "123 Sample Street", "buyer_name": "Alex Buyer", "purchase_price": 250000, "closing_date": "2026-03-15"}'
    )
    source = tmp_path / "counter.txt"
    source.write_text("Counter: purchase price $240,000. Closing date 2026-03-22.")
    result = run_counter(transaction_dir=folder, source=source)
    assert (folder / "counters" / "summary.md").is_file()
    assert "240,000" in result["summary"]
    assert "Draft only" not in result["buyer_draft"]
    assert "must approve" not in result["buyer_draft"]
    assert "Draft only" in result["notice"]
    saved = (folder / "counters" / "buyer-draft.txt").read_text()
    assert "Draft only" not in saved
    assert "Alex Buyer" in saved


def test_setup_interview_writes_config(tmp_path: Path):
    root = make_repo(tmp_path)
    (root / "config" / "brokerage.yaml").write_text("setup_complete: false\nstate: mississippi\n")
    assert setup_complete(root) is False
    written = apply_answers(
        {
            "agent_name": "Alex Agent",
            "agent_license": "MS-1",
            "agent_phone": "601-555-0100",
            "agent_email": "alex@example.com",
            "state": "Mississippi",
            "brokerage_name": "Sample Brokerage",
            "brokerage_address": "1 Main",
            "brokerage_license": "B-1",
            "brokerage_phone": "601-555-0199",
            "signing_path": "docusign + dotloop compliance upload",
            "docusign_document_mode": "merged",
            "compliance_destination": "Dotloop",
            "dotloop_template_id": "1424",
            "required_forms_notes": "Broker intake form at signup.",
            "preferences": "Expire offers at 5 PM.",
        },
        root,
    )
    assert setup_complete(root) is True
    rules = Path(written["rules"]).read_text()
    assert "Sample Brokerage" in rules
    assert "compliance upload" in rules
    assert "Broker intake form at signup." in rules
    brokerage = (root / "config" / "brokerage.yaml").read_text()
    assert "docusign + dotloop compliance upload" in brokerage
    assert "merged" in brokerage
