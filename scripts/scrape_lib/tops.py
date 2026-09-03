"""Tops Online scraper.

Tops Online (tops.co.th) is Central Group, sibling to Lotus's. The site is
Next.js, so we use the same `__NEXT_DATA__` + DOM-alt approach as Lotus's.

Category paths on Tops are `/en/category/<slug>` (or `/th/category/<slug>`).
Child links in `__NEXT_DATA__` carry a `path`/`url`/`href` field; we enqueue
anything that contains `/category/`.
"""

from __future__ import annotations

from typing import Any

from .generic import bfs_scrape, make_alt_filter, walk

BASE = "https://www.tops.co.th"

# Slug guesses based on Tops site nav. Adjust after a smoke run.
SEED_SLUGS: dict[str, dict[str, str]] = {
    "fresh-food": {"category": "Food & Dining", "subcategory": "Fresh"},
    "frozen-food": {"category": "Food & Dining", "subcategory": "Quick meals"},
    "ready-to-eat": {"category": "Food & Dining", "subcategory": "Quick meals"},
    "snacks": {"category": "Food & Dining", "subcategory": "Snacks"},
    "beverages": {"category": "Food & Dining", "subcategory": "Drinks & beverages"},
    "pantry": {"category": "Food & Dining", "subcategory": "Pantry"},
    "household": {"category": "Groceries", "subcategory": "Household"},
    "cleaning": {"category": "Groceries", "subcategory": "Cleaning"},
    "personal-care": {"category": "Health & Wellness", "subcategory": "Personal care"},
    "health-and-beauty": {"category": "Shopping", "subcategory": "Cosmetics"},
    "mother-and-baby": {"category": "Shopping", "subcategory": "Baby & kids"},
    "pet-care": {"category": "Groceries", "subcategory": "Pet supplies"},
}

ALT_FILTER = make_alt_filter(
    extra_excludes=["tops", "central", "delivery", "store-locator"],
    exact_excludes={"tops", "tops online", "central"},
)


def _child_extractor(next_data: dict, current_path: str) -> list[str]:
    paths: list[str] = []

    def has_link_keys(d: dict) -> bool:
        return isinstance(d, dict) and any(
            k in d for k in ("url", "path", "slug", "href")
        )

    for d in walk(next_data, has_link_keys):
        for key in ("url", "path", "href"):
            v = d.get(key)
            if isinstance(v, str) and "/category/" in v:
                paths.append(v)
    return list(dict.fromkeys(paths))


async def scrape(browser, raw_dir: str, categories: list[str] | None = None) -> list[dict[str, Any]]:
    return await bfs_scrape(
        browser,
        raw_dir,
        base_url=BASE,
        seed_slugs=SEED_SLUGS,
        seed_url_pattern="/en/category/{slug}",
        source_name="scrape_tops",
        alt_filter=ALT_FILTER,
        child_extractor=_child_extractor,
        dom_child_selector='a[href*="/category/"]',
        use_next_data=True,
        categories=categories,
    )
