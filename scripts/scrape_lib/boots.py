"""Boots TH scraper.

Boots (th.boots.com) is a SAP Hybris site like Watsons, with `/c/<slug>`
category URLs. SKU overlap with Watsons is high — expect lots of duplicates
that `transform.py`'s dedup will drop. Worth running anyway for the unique
Boots-house brands (Boots own-label, No7, Soap & Glory, etc.).
"""

from __future__ import annotations

from typing import Any

from .generic import bfs_scrape, make_alt_filter

BASE = "https://th.boots.com"

SEED_SLUGS: dict[str, dict[str, str]] = {
    "skincare": {"category": "Shopping", "subcategory": "Skincare"},
    "make-up": {"category": "Shopping", "subcategory": "Cosmetics"},
    "fragrance": {"category": "Shopping", "subcategory": "Fragrance"},
    "haircare": {"category": "Health & Wellness", "subcategory": "Haircare"},
    "toiletries": {"category": "Health & Wellness", "subcategory": "Personal care"},
    "health-pharmacy": {"category": "Health & Wellness", "subcategory": "Health"},
    "vitamins-supplements": {"category": "Health & Wellness", "subcategory": "Supplements"},
    "mother-baby": {"category": "Shopping", "subcategory": "Baby & kids"},
    "men": {"category": "Health & Wellness", "subcategory": "Men"},
}

ALT_FILTER = make_alt_filter(
    extra_excludes=[
        "boots", "no7", "soap-and-glory-logo",
        "promotion-banner", "category-tile",
        "delivery", "store-locator", "loyalty",
    ],
    exact_excludes={"boots", "boots thailand"},
)


async def scrape(browser, raw_dir: str, categories: list[str] | None = None) -> list[dict[str, Any]]:
    return await bfs_scrape(
        browser,
        raw_dir,
        base_url=BASE,
        seed_slugs=SEED_SLUGS,
        seed_url_pattern="/c/{slug}",
        source_name="scrape_boots",
        alt_filter=ALT_FILTER,
        child_extractor=None,
        dom_child_selector='a[href*="/c/"]',
        use_next_data=False,
        max_pages_per_seed=20,
        categories=categories,
    )
