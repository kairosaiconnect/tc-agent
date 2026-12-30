"""Remove the sample practice transaction after the realtor agrees."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from tc_agent.paths import repo_root, transactions_dir

SAMPLE_ADDRESS = "123 Sample Street"
SAMPLE_SLUG = "123-sample-street"
SAMPLE_BUYER = "Alex Buyer"


def cleanup_sample(root: Path | None = None) -> dict[str, Any]:
    root = root or repo_root()
    folder = transactions_dir(root) / SAMPLE_SLUG
    if not folder.exists():
        return {"removed": False, "reason": "No sample transaction folder is present.", "folder": str(folder)}
    offer_path = folder / "offer.json"
    if offer_path.is_file():
        offer = json.loads(offer_path.read_text())
        address = str(offer.get("property_address") or "").strip()
        buyer = str(offer.get("buyer_name") or "").strip()
        if address and address != SAMPLE_ADDRESS:
            raise ValueError("That folder is not the sample transaction. It was left in place.")
        if buyer and buyer != SAMPLE_BUYER:
            raise ValueError("That folder is not the sample transaction. It was left in place.")
    shutil.rmtree(folder)
    return {"removed": True, "folder": str(folder), "note": "The sample practice files were removed. Blank forms were left in place."}
