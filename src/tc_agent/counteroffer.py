"""Read an incoming counter, diff it against the current offer, draft a buyer note."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pymupdf

from tc_agent.values import as_number, money

TERM_PATTERNS = {
    "purchase_price": [
        r"(?:purchase\s+price|price|counter(?:ed)?\s+(?:at|to))\s*[:\-]?\s*\$?\s*([0-9][0-9,]*(?:\.\d{2})?)",
        r"\$\s*([0-9]{2,3}(?:,[0-9]{3})+(?:\.\d{2})?)",
    ],
    "closing_date": [
        r"(?:clos(?:e|ing)(?:\s+date)?)\s*[:\-]?\s*([A-Za-z]+\s+\d{1,2},?\s+\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4})",
    ],
    "seller_concessions": [
        r"(?:seller\s+concessions?|seller\s+contribution|closing\s+cost(?:s)?)\s*[:\-]?\s*(\$?\s*[0-9][0-9,]*(?:\.\d{2})?\s*%?)",
    ],
    "earnest_money": [
        r"(?:earnest\s+money|deposit)\s*[:\-]?\s*(\$?\s*[0-9][0-9,]*(?:\.\d{2})?\s*%?)",
    ],
    "offer_expires": [
        r"(?:expir(?:e|es|ation)|respond\s+by)\s*[:\-]?\s*([A-Za-z]+\s+\d{1,2},?\s+\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4})",
    ],
}


def extract_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        doc = pymupdf.open(path)
        try:
            return "\n".join(page.get_text("text") for page in doc)
        finally:
            doc.close()
    return path.read_text(errors="replace")


def parse_terms(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for key, patterns in TERM_PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if match:
                found[key] = match.group(1).strip()
                break
    # Contingency mentions
    contingencies = []
    for label, pattern in (
        ("inspection", r"inspection"),
        ("financing", r"financ|loan|appraisal"),
        ("sale_of_buyer_home", r"sale of (?:buyer|purchaser)"),
    ):
        if re.search(pattern, text, flags=re.IGNORECASE):
            contingencies.append(label)
    if contingencies:
        found["contingencies_mentioned"] = ", ".join(contingencies)
    return found


def _norm(value: Any) -> str:
    if value is None:
        return ""
    number = as_number(value)
    if number is not None:
        return money(number)
    return str(value).strip()


def diff_terms(current: dict[str, Any], incoming: dict[str, str]) -> list[dict[str, str]]:
    keys = [
        "purchase_price",
        "closing_date",
        "seller_concessions",
        "earnest_money",
        "offer_expires",
        "contingencies",
    ]
    rows = []
    for key in keys:
        before = current.get(key)
        if key == "earnest_money" and before in (None, ""):
            before = current.get("earnest_money_amount") or current.get("earnest_money_percent")
        if key == "seller_concessions" and before in (None, ""):
            before = current.get("seller_concessions_amount")
        after = incoming.get(key) or incoming.get("contingencies_mentioned" if key == "contingencies" else key)
        if after in (None, "") and before in (None, ""):
            continue
        changed = _norm(before) != _norm(after) and after not in (None, "")
        rows.append(
            {
                "term": key,
                "current": "" if before is None else str(before),
                "counter": "" if after is None else str(after),
                "changed": "yes" if changed else "no",
            }
        )
    return rows


def summarize(current: dict[str, Any], incoming_text: str, source_name: str) -> dict[str, Any]:
    parsed = parse_terms(incoming_text)
    rows = diff_terms(current, parsed)
    changed = [r for r in rows if r["changed"] == "yes"]
    lines = [
        f"Counter received from {source_name}.",
        f"{len(changed)} tracked term(s) changed." if changed else "No tracked term change was detected automatically. Read the source before advising the buyer.",
        "",
    ]
    for row in rows:
        mark = "CHANGED" if row["changed"] == "yes" else "same or not stated"
        lines.append(f"- {row['term']}: current={row['current'] or '—'} | counter={row['counter'] or '—'} ({mark})")
    lines.append("")
    lines.append("This summary is for the agent. It is not legal advice and it is not sent to anyone.")
    buyer = current.get("buyer_name") or "the buyer"
    draft = [
        f"Subject: Counteroffer on {current.get('property_address') or 'the property'}",
        "",
        f"{buyer},",
        "",
        "We received a counteroffer. Here is what changed compared with the offer we sent:",
        "",
    ]
    if changed:
        for row in changed:
            draft.append(f"- {row['term'].replace('_', ' ')}: was {row['current'] or 'not stated'}, now {row['counter']}")
    else:
        draft.append("- The automated read did not isolate a changed term. I will walk you through the counter before you decide.")
    draft.extend(
        [
            "",
            "Please tell me whether you want to accept, reject, or counter again. Nothing will be signed or sent until you decide and I confirm.",
            "",
            "Draft only — agent must approve before this note goes to the buyer.",
        ]
    )
    return {
        "parsed": parsed,
        "diff": rows,
        "summary": "\n".join(lines),
        "buyer_draft": "\n".join(draft),
    }


def run_counter(
    *,
    transaction_dir: Path,
    source: Path,
) -> dict[str, Any]:
    offer_path = transaction_dir / "offer.json"
    current = json.loads(offer_path.read_text()) if offer_path.is_file() else {}
    text = extract_text(source)
    result = summarize(current, text, source.name)
    out_dir = transaction_dir / "counters"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "incoming.txt").write_text(text)
    (out_dir / "summary.md").write_text(result["summary"])
    (out_dir / "buyer-draft.txt").write_text(result["buyer_draft"])
    (out_dir / "diff.json").write_text(json.dumps(result, indent=2))
    result["folder"] = str(out_dir)
    return result
