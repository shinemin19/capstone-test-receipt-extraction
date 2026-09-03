"""Generic BFS scraper used by retailer modules.

Each retailer module defines a `Config` (seeds, URL pattern, exclusions, etc.)
and calls `bfs_scrape(...)`. Site-specific details (Next.js vs DOM-only,
child-link extraction) are passed in as callbacks.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Awaitable, Callable

from playwright.async_api import Page, TimeoutError as PWTimeout

from .browser import new_context, polite_delay, scroll_to_bottom


def extract_next_data(html: str) -> dict | None:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.+?)</script>', html, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def walk(obj: Any, finder, depth: int = 0):
    """Generator yielding values from a nested dict/list where finder(val) is True."""
    if depth > 50:
        return
    if isinstance(obj, dict):
        for v in obj.values():
            yield from walk(v, finder, depth + 1)
        if finder(obj):
            yield obj
    elif isinstance(obj, list):
        for item in obj:
            yield from walk(item, finder, depth + 1)


def slug_from_path(p: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", p.strip("/").lower())[:60] or "root"


def make_alt_filter(extra_excludes: list[str] | None = None,
                    exact_excludes: set[str] | None = None):
    """Return a function that decides if an alt-text looks like a product name."""
    default_excludes = [
        "icon", "arrow", "logo", "banner", "widget", "menu", "burger",
        "close", "back", "cart", "user", "profile", "language", "search",
        "qrcode", "appledownload", "googleplaydownload", "huaweidownload",
    ]
    excludes = default_excludes + (extra_excludes or [])
    exact = exact_excludes or set()

    def _filter(alt: str) -> bool:
        a = alt.strip().lower()
        if not (4 <= len(a) <= 140):
            return False
        if a in exact:
            return False
        for pat in excludes:
            if pat in a:
                return False
        return True

    return _filter


async def extract_dom_products(page: Page, alt_filter) -> list[str]:
    """Pull product names from <img alt='...'> on rendered page."""
    alts: list[str] = await page.eval_on_selector_all(
        "img[alt]",
        "els => els.map(e => e.getAttribute('alt')).filter(Boolean)",
    )
    seen = set()
    out: list[str] = []
    for a in alts:
        if not alt_filter(a):
            continue
        norm = a.strip().lower()
        if norm in seen:
            continue
        seen.add(norm)
        out.append(a.strip())
    return out


async def fetch_page(
    page: Page,
    url: str,
    raw_dir: str,
    tag: str,
    alt_filter,
    use_next_data: bool = True,
    extra_scroll: int = 6,
) -> tuple[dict | None, str, list[str]]:
    """Returns (next_data_or_None, title, dom_product_names)."""
    try:
        await page.goto(url, timeout=30_000, wait_until="domcontentloaded")
    except PWTimeout:
        print(f"    [timeout] {url}")
        return None, "", []
    title = (await page.title()) or ""
    low = title.lower()
    if "just a moment" in low or "checking your browser" in low or "access denied" in low:
        print(f"    [blocked] {url} ({title})")
        return None, title, []
    try:
        await page.wait_for_selector("img[alt]", timeout=8_000)
    except PWTimeout:
        pass
    await scroll_to_bottom(page, max_scrolls=extra_scroll, pause_ms=800)
    await page.wait_for_timeout(1500)

    html = await page.content()
    with open(os.path.join(raw_dir, f"{tag}.html"), "w", encoding="utf-8") as f:
        f.write(html)

    next_data = extract_next_data(html) if use_next_data else None
    if next_data:
        with open(os.path.join(raw_dir, f"{tag}.json"), "w", encoding="utf-8") as f:
            json.dump(next_data, f, ensure_ascii=False, indent=2)

    dom_products = await extract_dom_products(page, alt_filter)
    return next_data, title, dom_products


ChildExtractor = Callable[[dict, str], list[str]]  # (next_data, current_path) -> child paths


async def bfs_scrape(
    browser,
    raw_dir: str,
    *,
    base_url: str,
    seed_slugs: dict[str, dict[str, str]],
    seed_url_pattern: str,
    source_name: str,
    alt_filter,
    child_extractor: ChildExtractor | None = None,
    dom_child_selector: str | None = None,
    use_next_data: bool = True,
    max_depth: int = 3,
    max_pages_per_seed: int = 25,
    skip_depth_zero_products: bool = True,
    added_date: str = "2026-05-11",
    categories: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Run BFS over `seed_slugs`, collecting product alt-texts.

    `seed_url_pattern` example: "/en/category/{slug}" — `{slug}` is filled per seed.
    `child_extractor` runs on Next.js data when available.
    `dom_child_selector` is a CSS selector that yields child <a href> elements
        when Next.js data is missing or fails (fallback for non-Next.js sites).
    """
    os.makedirs(raw_dir, exist_ok=True)
    seeds = categories or list(seed_slugs.keys())

    ctx = await new_context(browser)
    page = await ctx.new_page()
    all_products: list[dict[str, Any]] = []

    try:
        for slug in seeds:
            mapping = seed_slugs.get(slug)
            if not mapping:
                continue
            print(f"  === {slug} ===")
            queue: list[tuple[str, int]] = [(seed_url_pattern.format(slug=slug), 0)]
            visited: set[str] = set()
            pages_visited = 0
            products_here: list[dict] = []

            while queue and pages_visited < max_pages_per_seed:
                path, depth = queue.pop(0)
                if path in visited or depth > max_depth:
                    continue
                visited.add(path)
                pages_visited += 1
                url = path if path.startswith("http") else f"{base_url}{path}"
                tag = slug_from_path(path)
                nd, title, dom_products = await fetch_page(
                    page, url, raw_dir, tag, alt_filter,
                    use_next_data=use_next_data,
                )
                if skip_depth_zero_products and depth == 0:
                    dom_products = []
                if dom_products:
                    print(f"    {path}: {len(dom_products)} products at depth {depth}")
                    for name in dom_products:
                        products_here.append({
                            "product_name": name,
                            "category": mapping["category"],
                            "subcategory": mapping.get("subcategory"),
                            "source": source_name,
                            "added_date": added_date,
                            "_source_url": url,
                        })

                # Collect children
                children: list[str] = []
                if nd and child_extractor:
                    children.extend(child_extractor(nd, path))
                if not children and dom_child_selector:
                    try:
                        hrefs = await page.eval_on_selector_all(
                            dom_child_selector,
                            "els => els.map(e => e.getAttribute('href')).filter(Boolean)",
                        )
                        children.extend(hrefs)
                    except Exception:
                        pass

                # Normalise children: drop absolute external, strip query strings
                cleaned: list[str] = []
                for c in children:
                    if not c:
                        continue
                    if c.startswith("http") and base_url not in c:
                        continue
                    if c.startswith(base_url):
                        c = c[len(base_url):]
                    c = c.split("#")[0]
                    if c and c not in visited and c != path:
                        cleaned.append(c)

                if not dom_products:
                    print(f"    {path}: no products, {len(cleaned)} children")
                for c in dict.fromkeys(cleaned):  # dedup preserving order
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
            print(f"  -> {slug} total: {len(seen)} unique products")
    finally:
        await page.close()
        await ctx.close()

    parsed_path = os.path.join(raw_dir, f"{source_name}_parsed.json")
    with open(parsed_path, "w", encoding="utf-8") as f:
        json.dump(all_products, f, ensure_ascii=False, indent=2)

    return all_products
