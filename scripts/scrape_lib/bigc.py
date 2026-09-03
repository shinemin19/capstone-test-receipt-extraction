"""Big C scraper.

Big C Shopping Online (bigc.co.th) is *not* Next.js — it's a more traditional
SSR site with a magento-like URL scheme (`/category/<slug>` or
`/shoponline/<slug>`). It also tends to sit behind Cloudflare; expect the
'Just a moment...' interstitial on first hit. The shared `fetch_page` already
detects and reports that.

Approach: DOM-only. We enqueue children by scraping `<a href>` that point at
deeper category paths, and read product names from `<img alt>` (Big C uses
descriptive alt text on its product tiles).
"""

from __future__ import annotations

from typing import Any

from .generic import bfs_scrape, make_alt_filter

BASE = "https://www.bigc.co.th"

# Big C URL slugs (in Thai mostly, but the site exposes English aliases too).
# Use English slugs that the site recognises; adjust after smoke run.
SEED_SLUGS: dict[str, dict[str, str]] = {
    "fresh-food": {"category": "Food & Dining", "subcategory": "Fresh"},
    "frozen-food": {"category": "Food & Dining", "subcategory": "Quick meals"},
    "snacks-and-sweets": {"category": "Food & Dining", "subcategory": "Snacks"},
    "beverages": {"category": "Food & Dining", "subcategory": "Drinks & beverages"},
    "grocery-and-staple-food": {"category": "Food & Dining", "subcategory": "Pantry"},
    "household": {"category": "Groceries", "subcategory": "Household"},
    "home-cleaning": {"category": "Groceries", "subcategory": "Cleaning"},
    "personal-care": {"category": "Health & Wellness", "subcategory": "Personal care"},
    "beauty-and-cosmetic": {"category": "Shopping", "subcategory": "Cosmetics"},
    "mom-and-baby": {"category": "Shopping", "subcategory": "Baby & kids"},
    "pet-supplies": {"category": "Groceries", "subcategory": "Pet supplies"},
}

ALT_FILTER = make_alt_filter(
    extra_excludes=["bigc", "big c", "big-c", "promotion", "category-tile"],
    exact_excludes={"bigc", "big c"},
)


async def scrape(browser, raw_dir: str, categories: list[str] | None = None) -> list[dict[str, Any]]:
    return await bfs_scrape(
        browser,
        raw_dir,
        base_url=BASE,
        seed_slugs=SEED_SLUGS,
        seed_url_pattern="/category/{slug}",
        source_name="scrape_bigc",
        alt_filter=ALT_FILTER,
        child_extractor=None,
        dom_child_selector='a[href*="/category/"]',
        use_next_data=False,
        categories=categories,
    )
