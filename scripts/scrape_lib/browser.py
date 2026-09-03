"""Shared Playwright setup with stealth + sensible defaults."""

from __future__ import annotations

import asyncio
import random
from contextlib import asynccontextmanager

from playwright.async_api import async_playwright, Browser, BrowserContext

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/130.0.0.0 Safari/537.36"
)


@asynccontextmanager
async def launch_browser(headless: bool = True):
    """Yield a Playwright Browser configured for stealth scraping."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )
        try:
            yield browser
        finally:
            await browser.close()


async def new_context(browser: Browser) -> BrowserContext:
    ctx = await browser.new_context(
        user_agent=UA,
        viewport={"width": 1920, "height": 1080},
        locale="th-TH",
        timezone_id="Asia/Bangkok",
        extra_http_headers={
            "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
        },
    )
    # Try to apply stealth patches; fall back silently if package missing
    try:
        from playwright_stealth import stealth_async  # type: ignore
        # Apply on each page open
        ctx.on("page", lambda page: asyncio.create_task(stealth_async(page)))
    except ImportError:
        pass
    return ctx


async def polite_delay(min_s: float = 2.0, max_s: float = 5.0) -> None:
    await asyncio.sleep(random.uniform(min_s, max_s))


async def scroll_to_bottom(page, max_scrolls: int = 8, pause_ms: int = 600) -> None:
    """Scroll progressively to trigger lazy-loaded product cards."""
    last_height = 0
    for _ in range(max_scrolls):
        height = await page.evaluate("document.body.scrollHeight")
        if height == last_height:
            break
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(pause_ms)
        last_height = height
