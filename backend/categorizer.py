"""MyCents categorization pipeline.

Sequential lookup over Product DB (exact + fuzzy), Brand DB, Keyword DB.
Step 5 (ML classifier) is a stub — unmatched items flag for user review.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, asdict
from typing import Any

from rapidfuzz import fuzz, process

DATA_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "mycents-data",
)
USER_PRODUCTS_FILE = os.path.join(DATA_ROOT, "product_db", "user_added_products.json")

FUZZY_THRESHOLD = 85
KEYWORD_MIN_CONFIDENCE = 0.70

CATEGORIES = [
    "Food & Dining",
    "Groceries",
    "Transport",
    "Shopping",
    "Health & Wellness",
    "Bills & Utilities",
    "Entertainment",
    "Education",
]


def _normalize(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def _is_thai(s: str) -> bool:
    return any("฀" <= c <= "๿" for c in s)


def _contains_token(haystack: str, needle: str) -> bool:
    """Substring match.

    Thai script doesn't use spaces between words, so for Thai tokens we
    do a plain substring check. For Latin tokens we require non-alphanumeric
    boundaries to avoid false positives like "ais" inside "raisin".
    """
    if not needle:
        return False
    if _is_thai(needle):
        return needle in haystack
    start = 0
    nlen = len(needle)
    while True:
        idx = haystack.find(needle, start)
        if idx == -1:
            return False
        before = haystack[idx - 1] if idx > 0 else ""
        after = haystack[idx + nlen] if idx + nlen < len(haystack) else ""
        if not before.isalnum() and not after.isalnum():
            return True
        start = idx + 1


@dataclass
class Match:
    item_name: str
    category: str | None
    subcategory: str | None
    confidence: float
    step: int
    method: str
    matched_on: str | None
    needs_review: bool


def _load_json_array(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_products() -> list[dict]:
    folder = os.path.join(DATA_ROOT, "product_db")
    products: list[dict] = []
    for name in sorted(os.listdir(folder)):
        if name.endswith(".json"):
            products.extend(_load_json_array(os.path.join(folder, name)))
    return products


def _load_brands() -> list[dict]:
    return _load_json_array(os.path.join(DATA_ROOT, "brand_db", "brands.json"))


def _load_keywords() -> list[dict]:
    return _load_json_array(os.path.join(DATA_ROOT, "keyword_db", "keywords.json"))


class Categorizer:
    """Holds normalized DB indexes for fast repeated lookups."""

    def __init__(self) -> None:
        products = _load_products()
        brands = _load_brands()
        keywords = _load_keywords()

        self._product_exact: dict[str, dict] = {
            _normalize(p["product_name"]): p for p in products
        }
        self._product_names: list[str] = list(self._product_exact.keys())

        self._brand_index: dict[str, dict] = {}
        for b in brands:
            self._brand_index[_normalize(b["brand_name"])] = b
            for alias in b.get("aliases", []):
                self._brand_index[_normalize(alias)] = b

        self._keywords: list[dict] = [
            {**k, "_norm": _normalize(k["keyword"])} for k in keywords
        ]

    def stats(self) -> dict[str, int]:
        return {
            "products": len(self._product_exact),
            "brands": len(self._brand_index),
            "keywords": len(self._keywords),
        }

    def _exact(self, name: str) -> Match | None:
        hit = self._product_exact.get(name)
        if not hit:
            return None
        return Match(
            item_name=name,
            category=hit["category"],
            subcategory=hit.get("subcategory"),
            confidence=0.95,
            step=1,
            method="product_exact",
            matched_on=hit["product_name"],
            needs_review=False,
        )

    def _fuzzy(self, name: str) -> Match | None:
        if not self._product_names:
            return None
        result = process.extractOne(
            name,
            self._product_names,
            scorer=fuzz.token_sort_ratio,
            score_cutoff=FUZZY_THRESHOLD,
        )
        if not result:
            return None
        matched_name, score, _ = result
        hit = self._product_exact[matched_name]
        return Match(
            item_name=name,
            category=hit["category"],
            subcategory=hit.get("subcategory"),
            confidence=0.80,
            step=2,
            method="product_fuzzy",
            matched_on=f"{hit['product_name']} ({score:.0f}%)",
            needs_review=False,
        )

    def _brand(self, name: str) -> Match | None:
        # Substring match: any brand/alias appearing in the item name
        for token, brand in self._brand_index.items():
            if not token:
                continue
            if _contains_token(name, token):
                return Match(
                    item_name=name,
                    category=brand["category"],
                    subcategory=brand.get("subcategory"),
                    confidence=0.80,
                    step=3,
                    method="brand_match",
                    matched_on=brand["brand_name"],
                    needs_review=False,
                )
        return None

    def _keyword(self, name: str) -> Match | None:
        best: tuple[float, dict] | None = None
        for kw in self._keywords:
            token = kw["_norm"]
            if not token:
                continue
            if _contains_token(name, token):
                weight = float(kw.get("confidence_weight", 0.0))
                if weight < KEYWORD_MIN_CONFIDENCE:
                    continue
                if best is None or weight > best[0]:
                    best = (weight, kw)
        if not best:
            return None
        weight, kw = best
        return Match(
            item_name=name,
            category=kw["category"],
            subcategory=kw.get("subcategory"),
            confidence=weight,
            step=4,
            method="keyword_match",
            matched_on=kw["keyword"],
            needs_review=False,
        )

    def categorize_one(self, raw_name: str) -> Match:
        name = _normalize(raw_name)
        for fn in (self._exact, self._fuzzy, self._brand, self._keyword):
            match = fn(name)
            if match:
                return match
        # Step 5 stub — ML classifier not implemented yet
        return Match(
            item_name=raw_name,
            category=None,
            subcategory=None,
            confidence=0.0,
            step=5,
            method="ml_not_implemented",
            matched_on=None,
            needs_review=True,
        )

    def add_product(
        self,
        product_name: str,
        category: str,
        subcategory: str | None = None,
    ) -> dict:
        """Add a user-reviewed product to in-memory index and persist to disk."""
        if category not in CATEGORIES:
            raise ValueError(f"Unknown category: {category}")
        if not product_name.strip():
            raise ValueError("product_name must be non-empty")

        from datetime import date
        entry = {
            "product_name": product_name.strip(),
            "category": category,
            "subcategory": subcategory,
            "source": "user_review",
            "added_date": date.today().isoformat(),
        }

        normalized = _normalize(product_name)
        self._product_exact[normalized] = entry
        if normalized not in self._product_names:
            self._product_names.append(normalized)

        existing: list[dict] = []
        if os.path.exists(USER_PRODUCTS_FILE):
            try:
                existing = _load_json_array(USER_PRODUCTS_FILE)
            except (json.JSONDecodeError, OSError):
                existing = []
        existing.append(entry)
        with open(USER_PRODUCTS_FILE, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
        return entry

    def categorize_items(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        results = []
        for item in items:
            name = item.get("name", "")
            match = self.categorize_one(name)
            results.append({
                **item,
                "categorization": asdict(match),
            })
        return results


_singleton: Categorizer | None = None


def get_categorizer() -> Categorizer:
    global _singleton
    if _singleton is None:
        _singleton = Categorizer()
    return _singleton
