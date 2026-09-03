"""Watsons TH scraper.

Watsons (watsons.co.th) sits behind Akamai. The first hit may produce a
sensor-validate challenge; the shared `fetch_page` will log "[blocked]" and
move on, so partial output is normal here. Slowing the polite delay and
running `--headed` improves the pass-rate.

Category URLs are `/en/c/<slug>` or `/th/c/<slug>`. Watsons uses SAP Hybris
under the hood, not Next.js, so we rely on DOM crawling for both products
and child links.

Watsons categories map mostly to **Health & Wellness** and **Shopping**
(cosmetics). It has very little food/grocery, so we don't seed those.
"""

from __future__ import annotations

from typing import Any

from .generic import bfs_scrape, make_alt_filter

BASE = "https://www.watsons.co.th"

SEED_SLUGS: dict[str, dict[str, str]] = {
    "skincare": {"category": "Shopping", "subcategory": "Skincare"},
    "makeup": {"category": "Shopping", "subcategory": "Cosmetics"},
    "fragrance": {"category": "Shopping", "subcategory": "Fragrance"},
    "haircare": {"category": "Health & Wellness", "subcategory": "Haircare"},
    "personal-care": {"category": "Health & Wellness", "subcategory": "Personal care"},
    "health": {"category": "Health & Wellness", "subcategory": "Health"},
    "supplements": {"category": "Health & Wellness", "subcategory": "Supplements"},
    "men": {"category": "Health & Wellness", "subcategory": "Men"},
    "baby-mom": {"category": "Shopping", "subcategory": "Baby & kids"},
    "sexual-wellness": {"category": "Health & Wellness", "subcategory": "Sexual wellness"},
}

ALT_FILTER = make_alt_filter(
    extra_excludes=[
        "watsons", "watson", "promotion-banner", "category-tile",
        "member-card", "delivery", "store-locator",
    ],
    exact_excludes={"watsons", "watsons thailand"},
)


async def scrape(browser, raw_dir: str, categories: list[str] | None = None) -> list[dict[str, Any]]:
    return await bfs_scrape(
        browser,
        raw_dir,
        base_url=BASE,
        seed_slugs=SEED_SLUGS,
        seed_url_pattern="/en/c/{slug}",
        source_name="scrape_watsons",
        alt_filter=ALT_FILTER,
        child_extractor=None,
        dom_child_selector='a[href*="/c/"]',
        use_next_data=False,
        max_pages_per_seed=20,
        categories=categories,
    )
