"""Format offer values for overlay onto forms."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


def parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def money(value: Any) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, str):
        cleaned = value.replace("$", "").replace(",", "").strip()
        if cleaned.endswith("%"):
            return value
        try:
            value = float(cleaned)
        except ValueError:
            return value
    number = float(value)
    if abs(number - round(number)) < 0.001:
        return f"{int(round(number)):,}"
    return f"{number:,.2f}"


def as_number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace("$", "").replace(",", "").strip()
    if text.endswith("%"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def percent_of(price: Any, pct: Any) -> float | None:
    p = as_number(price)
    if p is None or pct is None or pct == "":
        return None
    raw = str(pct).strip()
    had_percent = raw.endswith("%")
    text = raw.replace("%", "").strip()
    try:
        rate = float(text)
    except ValueError:
        return None
    # "1%" and a bare 1 both mean one percent. A value below 1 with no
    # percent sign is treated as an already-decimal fraction (0.01 = 1%).
    if had_percent or rate >= 1:
        rate = rate / 100.0
    return round(p * rate, 2)


def truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y", "x", "checked", "on"}


def date_parts(value: Any) -> dict[str, str]:
    parsed = parse_date(value)
    if not parsed:
        return {"day": "", "month": "", "year": "", "iso": "", "long": ""}
    return {
        "day": str(parsed.day),
        "month": MONTHS[parsed.month - 1],
        "year": str(parsed.year),
        "iso": parsed.isoformat(),
        "long": f"{MONTHS[parsed.month - 1]} {parsed.day}, {parsed.year}",
    }
