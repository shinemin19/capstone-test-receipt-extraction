"""Transform raw scraper output into DB schema and append with dedup."""

from __future__ import annotations

import json
import os
import re
from typing import Iterable

DATA_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "mycents-data",
)


def _normalize(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def _existing_product_names() -> set[str]:
    folder = os.path.join(DATA_ROOT, "product_db")
    names: set[str] = set()
    for fname in os.listdir(folder):
        if not fname.endswith(".json"):
            continue
        with open(os.path.join(folder, fname), "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                continue
        for entry in data:
            names.add(_normalize(entry.get("product_name", "")))
    return names


def _clean_name(raw: str) -> str:
    """Strip trailing prices, currency, common cruft."""
    s = raw.strip()
    # Remove trailing price like "฿15.00" or "15.00 THB"
    s = re.sub(r"\s*[฿$]\s*\d[\d,.]*\s*(THB|บาท)?\s*$", "", s)
    s = re.sub(r"\s*\d+(\.\d+)?\s*(THB|บาท)\s*$", "", s)
    # Collapse whitespace
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def transform_and_insert(
    raw_records: Iterable[dict],
    output_file: str,
) -> dict[str, int]:
    """Apply cleaning + dedup, write to `output_file` under product_db/.

    Returns counts: {raw, cleaned, deduped, inserted}.
    """
    raw_list = list(raw_records)
    counts = {"raw": len(raw_list), "cleaned": 0, "deduped": 0, "inserted": 0}

    existing = _existing_product_names()
    seen_in_batch: set[str] = set()
    final: list[dict] = []

    for rec in raw_list:
        name = _clean_name(rec.get("product_name", ""))
        if not name or len(name) < 3:
            continue
        counts["cleaned"] += 1
        norm = _normalize(name)
        if norm in existing or norm in seen_in_batch:
            continue
        seen_in_batch.add(norm)
        final.append({
            "product_name": name,
            "category": rec["category"],
            "subcategory": rec.get("subcategory"),
            "source": rec.get("source", "scrape"),
            "added_date": rec.get("added_date", "2026-05-11"),
        })

    counts["deduped"] = counts["cleaned"] - len(final)
    counts["inserted"] = len(final)

    out_path = os.path.join(DATA_ROOT, "product_db", output_file)
    # If file exists, append; otherwise create
    if os.path.exists(out_path):
        with open(out_path, "r", encoding="utf-8") as f:
            try:
                existing_data = json.load(f)
            except json.JSONDecodeError:
                existing_data = []
        existing_data.extend(final)
        final = existing_data
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(final, f, ensure_ascii=False, indent=2)

    return counts
