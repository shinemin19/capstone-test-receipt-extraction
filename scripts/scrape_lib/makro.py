"""Makro Click scraper.

Makro Pro / Makro Click (makro.pro or makroclick.com) is a Vue/Nuxt SPA. Many
catalogue pages are public; some checkout flows require login but we never
reach those. URL pattern is `/th-th/main-category/<slug>` or
`/en/category/<slug>` depending on locale.

We use Nuxt-style `__NUXT__` data when available, but also fall back to
`<a href>` DOM crawling for child links.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .generic import bfs_scrape, make_alt_filter

BASE = "https://www.makro.pro"

SEED_SLUGS: dict[str, dict[str, str]] = {
    "fresh-food": {"category": "Food & Dining", "subcategory": "Fresh"},
    "frozen-food": {"category": "Food & Dining", "subcategory": "Quick meals"},
    "snacks-confectionery": {"category": "Food & Dining", "subcategory": "Snacks"},
    "beverages": {"category": "Food & Dining", "subcategory": "Drinks & beverages"},
    "rice-cooking-essentials": {"category": "Food & Dining", "subcategory": "Pantry"},
    "household": {"category": "Groceries", "subcategory": "Household"},
    "cleaning-products": {"category": "Groceries", "subcategory": "Cleaning"},
    "personal-care": {"category": "Health & Wellness", "subcategory": "Personal care"},
    "beauty": {"category": "Shopping", "subcategory": "Cosmetics"},
    "baby-kids": {"category": "Shopping", "subcategory": "Baby & kids"},
    "pet-care": {"category": "Groceries", "subcategory": "Pet supplies"},
}

ALT_FILTER = make_alt_filter(
    extra_excludes=["makro", "siammakro", "promotion-tile", "category-tile"],
    exact_excludes={"makro", "makro pro", "makro click"},
)


async def scrape(browser, raw_dir: str, categories: list[str] | None = None) -> list[dict[str, Any]]:
    return await bfs_scrape(
        browser,
        raw_dir,
        base_url=BASE,
        seed_slugs=SEED_SLUGS,
        seed_url_pattern="/en/category/{slug}",
        source_name="scrape_makro",
        alt_filter=ALT_FILTER,
        child_extractor=None,
        dom_child_selector='a[href*="/category/"]',
        use_next_data=False,
        categories=categories,
    )
