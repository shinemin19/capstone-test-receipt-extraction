"""Lotus's online shop scraper.

Lotus's runs on Next.js. The reliable approach is to extract the
__NEXT_DATA__ JSON blob from each page rather than scraping the DOM
(which is virtualised and selector-fragile).

Two page types we encounter:
  1) Category-navigation page (only sub-categories, no products)
  2) Leaf product-listing page (has a 'products' array)

Strategy: BFS from each seed URL up to depth 3, collecting any products
we find along the way.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from playwright.async_api import Page, TimeoutError as PWTimeout

from .browser import new_context, polite_delay, scroll_to_bottom

BASE = "https://www.lotuss.com"

# Top-level slugs to start BFS from → MyCents category mapping.
#
# Lotus's `/en/category/<slug>` only resolves for a small subset of slugs;
# many top-level pages we expected (snacks, ready-meal, beauty, baby-kids,
# cleaning, personal-care, rice-noodle, seasoning) return pageProps.error={}
# from the Next.js endpoint. Real product listings live under hub prefixes:
#   /category/weekly-promotion/{hub}/<slug>
#   /category/b2b-clubpack/<slug>
#   /category/b2b-clubpack/<slug>/<slug>
#   /category/only-at-lotus-s/<group>/<slug>
# We keep the original slug seeds (some still work and discover children),
# then add explicit hub-prefixed seeds for everything else.
SEED_SLUGS: dict[str, dict[str, str]] = {
    "fresh-food": {"category": "Food & Dining", "subcategory": "Fresh"},
    "ready-meal-and-frozen": {"category": "Food & Dining", "subcategory": "Quick meals"},
    "snacks-and-confectionery": {"category": "Food & Dining", "subcategory": "Snacks"},
    "beverages": {"category": "Food & Dining", "subcategory": "Drinks & beverages"},
    "rice-noodle-and-other-staple": {"category": "Food & Dining", "subcategory": "Pantry"},
    "seasoning-and-cooking-ingredient": {"category": "Food & Dining", "subcategory": "Pantry"},
    "household": {"category": "Groceries", "subcategory": "Household"},
    "cleaning-and-laundry": {"category": "Groceries", "subcategory": "Cleaning"},
    "personal-care": {"category": "Health & Wellness", "subcategory": "Personal care"},
    "beauty": {"category": "Shopping", "subcategory": "Cosmetics"},
    "baby-and-kids": {"category": "Shopping", "subcategory": "Baby & kids"},
    "pet-supplies": {"category": "Groceries", "subcategory": "Pet supplies"},
}

# Explicit leaf URLs under hub prefixes. Each is a path that — based on the
# observed successful crawls — points directly at a product-listing page
# (so depth=0 extraction is enabled). We sweep multiple hubs per category;
# 404s just yield nothing and we move on.
HUB_PREFIXES = [
    "/category/weekly-promotion/roll-back",
    "/category/weekly-promotion/new-product",
    "/category/b2b-clubpack",
    "/category/only-at-lotus-s",
]

# Mapping target slug → MyCents category (used to build the hub URLs).
HUB_SLUG_TARGETS: dict[str, dict[str, str]] = {
    "snack-and-confectionery": {"category": "Food & Dining", "subcategory": "Snacks"},
    "snacks-and-confectionery": {"category": "Food & Dining", "subcategory": "Snacks"},
    "ready-meal-and-frozen": {"category": "Food & Dining", "subcategory": "Quick meals"},
    "ready-meal": {"category": "Food & Dining", "subcategory": "Quick meals"},
    "fresh-food": {"category": "Food & Dining", "subcategory": "Fresh"},
    "beverages": {"category": "Food & Dining", "subcategory": "Drinks & beverages"},
    "rice-noodle-and-other-staple": {"category": "Food & Dining", "subcategory": "Pantry"},
    "seasoning-and-cooking-ingredient": {"category": "Food & Dining", "subcategory": "Pantry"},
    "household": {"category": "Groceries", "subcategory": "Household"},
    "cleaning-and-laundry": {"category": "Groceries", "subcategory": "Cleaning"},
    "personal-care": {"category": "Health & Wellness", "subcategory": "Personal care"},
    "health-and-beauty": {"category": "Shopping", "subcategory": "Cosmetics"},
    "beauty": {"category": "Shopping", "subcategory": "Cosmetics"},
    "baby-and-kids": {"category": "Shopping", "subcategory": "Baby & kids"},
    "pet-supplies": {"category": "Groceries", "subcategory": "Pet supplies"},
    "pet-and-supplies": {"category": "Groceries", "subcategory": "Pet supplies"},
}


def _build_hub_seeds() -> list[tuple[str, dict[str, str]]]:
    """Cartesian product: each hub prefix × each known target slug.

    Also generates `<hub>/<slug>/<slug>` (the doubled form we saw work for
    `b2b-clubpack/beverages/beverages` and `only-at-lotus-s/pet-and-supplies/pet-supplies`).
    """
    out: list[tuple[str, dict[str, str]]] = []
    for hub in HUB_PREFIXES:
        for slug, mapping in HUB_SLUG_TARGETS.items():
            out.append((f"{hub}/{slug}", mapping))
            out.append((f"{hub}/{slug}/{slug}", mapping))
    return out


HUB_SEEDS = _build_hub_seeds()

MAX_DEPTH = 3
MAX_PAGES_PER_SEED = 25  # safety cap


def _extract_next_data(html: str) -> dict | None:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.+?)</script>', html, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def _walk(obj: Any, finder, depth: int = 0):
    """Generator yielding values from a nested dict/list where finder(val) is True."""
    if depth > 50:
        return
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _walk(v, finder, depth + 1)
        if finder(obj):
            yield obj
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk(item, finder, depth + 1)


ALT_EXCLUDE_PATTERNS = [
    "icon", "arrow", "logo", "banner", "widget-item", "lotus's | โลตัส",
    "lotus's club card", "order-history", "search", "burger", "close",
    "back", "menu", "cart", "user", "profile", "language",
    "qrcode", "appledownload", "googleplaydownload", "huaweidownload",
]

ALT_EXACT_EXCLUDE = {"lotus", "lotus's", "โลตัส"}


def _looks_like_product_alt(alt: str) -> bool:
    """Heuristic: product image alt texts are 5–120 chars, not in exclude list."""
    a = alt.strip().lower()
    if not (4 <= len(a) <= 120):
        return False
    if a in ALT_EXACT_EXCLUDE:
        return False
    for pat in ALT_EXCLUDE_PATTERNS:
        if pat in a:
            return False
    return True


async def _extract_dom_products(page) -> list[str]:
    """Pull product names from <img alt='...'> on rendered page."""
    alts: list[str] = await page.eval_on_selector_all(
        "img[alt]",
        "els => els.map(e => e.getAttribute('alt')).filter(Boolean)",
    )
    seen = set()
    out = []
    for a in alts:
        if not _looks_like_product_alt(a):
            continue
        norm = a.strip().lower()
        if norm in seen:
            continue
        seen.add(norm)
        out.append(a.strip())
    return out


def _extract_child_paths(next_data: dict) -> list[str]:
    """Find category children URLs to follow."""
    paths: list[str] = []
    def looks_like_child(d: dict) -> bool:
        return "path" in d and "name" in d and "level" in d
    for d in _walk(next_data, looks_like_child):
        p = d.get("path", "")
        if isinstance(p, str) and p.startswith("/category/"):
            paths.append(p)
    return list(dict.fromkeys(paths))  # dedup preserving order


async def _fetch_page(page: Page, url: str, raw_dir: str, tag: str) -> tuple[dict | None, str, list[str]]:
    """Returns (next_data, title, dom_product_names)."""
    try:
        await page.goto(url, timeout=30_000, wait_until="domcontentloaded")
    except PWTimeout:
        print(f"    [timeout] {url}")
        return None, "", []
    title = (await page.title()) or ""
    if "just a moment" in title.lower() or "checking your browser" in title.lower():
        print(f"    [cloudflare] {url}")
        return None, title, []
    # Wait for product images to load after the page's XHR fires.
    # Lotus's product images have alt text — wait briefly for any to appear.
    try:
        await page.wait_for_selector("img[alt]", timeout=8_000)
    except PWTimeout:
        pass
    await scroll_to_bottom(page, max_scrolls=6, pause_ms=800)
    # Give product XHRs a moment to settle after final scroll
    await page.wait_for_timeout(1500)

    html = await page.content()
    with open(os.path.join(raw_dir, f"{tag}.html"), "w", encoding="utf-8") as f:
        f.write(html)
    next_data = _extract_next_data(html)
    if next_data:
        with open(os.path.join(raw_dir, f"{tag}.json"), "w", encoding="utf-8") as f:
            json.dump(next_data, f, ensure_ascii=False, indent=2)
        # Lotus's 404s set pageProps.page.error={} and render ~10 default
        # "recommended" tiles. Treat as not-found: drop products to avoid
        # poisoning the DB with wrongly-categorised tiles.
        try:
            page_props = next_data.get("props", {}).get("pageProps", {})
            page_obj = page_props.get("page", {})
            if isinstance(page_obj, dict) and "error" in page_obj and "data" not in page_obj:
                print(f"    [404] {url}")
                return next_data, title, []
        except AttributeError:
            pass
    dom_products = await _extract_dom_products(page)
    return next_data, title, dom_products


def _slug_from_path(p: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", p.strip("/").lower())[:60]


async def scrape(browser, raw_dir: str, categories: list[str] | None = None) -> list[dict[str, Any]]:
    os.makedirs(raw_dir, exist_ok=True)
    # Two-phase plan: (1) the original `/en/category/<slug>` seeds, which act
    # mostly as navigation entry points; (2) explicit hub-prefixed leaf URLs
    # for the slugs that 404 under the bare path. Phase-2 seeds are themselves
    # product pages, so depth-0 product extraction is allowed for them.
    # Phase 1 keeps depth-0 products: empirically those pages render ~14-15
    # real product tiles, not just nav chrome (confirmed by a live run).
    phase1_seeds: list[tuple[str, dict[str, str], bool]] = [
        (f"/en/category/{slug}", SEED_SLUGS[slug], False)
        for slug in (categories or list(SEED_SLUGS.keys()))
        if slug in SEED_SLUGS
    ]
    phase2_seeds: list[tuple[str, dict[str, str], bool]] = [
        (path, mapping, False) for (path, mapping) in HUB_SEEDS
    ]
    all_seeds = phase1_seeds + phase2_seeds

    ctx = await new_context(browser)
    page = await ctx.new_page()
    all_products: list[dict[str, Any]] = []
    global_visited: set[str] = set()  # share across seeds so we don't re-fetch

    try:
        for seed_path, mapping, skip_depth_zero in all_seeds:
            print(f"  === {seed_path} ===")
            queue: list[tuple[str, int]] = [(seed_path, 0)]
            visited: set[str] = set()
            pages_visited = 0
            products_here: list[dict] = []

            while queue and pages_visited < MAX_PAGES_PER_SEED:
                path, depth = queue.pop(0)
                if path in visited or path in global_visited or depth > MAX_DEPTH:
                    continue
                visited.add(path)
                global_visited.add(path)
                pages_visited += 1
                url = f"{BASE}{path}" if not path.startswith("http") else path
                tag = _slug_from_path(path) or "root"
                nd, title, dom_products = await _fetch_page(page, url, raw_dir, tag)
                # Skip depth-0 products only for nav-style seeds (phase 1).
                if depth == 0 and skip_depth_zero:
                    dom_products = []
                if dom_products:
                    print(f"    {path}: {len(dom_products)} products at depth {depth}")
                    for name in dom_products:
                        products_here.append({
                            "product_name": name,
                            "category": mapping["category"],
                            "subcategory": mapping["subcategory"],
                            "source": "scrape_lotus",
                            "added_date": "2026-05-11",
                            "_source_url": url,
                        })
                # Always also enqueue children if any — sub-categories may have more
                if nd:
                    children = _extract_child_paths(nd)
                    if not dom_products:
                        print(f"    {path}: no products, {len(children)} children")
                    for c in children:
                        if c not in visited:
                            queue.append((c, depth + 1))
                await polite_delay(1.5, 3.0)

            # Dedup within seed
            seen = set()
            for prod in products_here:
                key = prod["product_name"].lower().strip()
                if key in seen:
                    continue
                seen.add(key)
                all_products.append(prod)
            print(f"  -> {seed_path} total: {len(seen)} unique products")
    finally:
        await page.close()
        await ctx.close()

    with open(os.path.join(raw_dir, "lotus_parsed.json"), "w", encoding="utf-8") as f:
        json.dump(all_products, f, ensure_ascii=False, indent=2)

    return all_products
