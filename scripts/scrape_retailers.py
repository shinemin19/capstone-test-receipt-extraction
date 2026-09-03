#!/usr/bin/env python3
"""Orchestrator for Phase 2 retailer scraping.

Usage:
  python scripts/scrape_retailers.py --retailer lotus           # smoke test
  python scripts/scrape_retailers.py --retailer all             # full run
  python scripts/scrape_retailers.py --retailer lotus --no-insert  # scrape only, skip DB write
  python scripts/scrape_retailers.py --retailer lotus --headed  # show the browser
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

# Allow running from project root: `python scripts/scrape_retailers.py`
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scrape_lib import browser as br
from scrape_lib import lotus, tops, bigc, makro, watsons, boots
from scrape_lib.transform import transform_and_insert

RETAILERS = {
    "lotus": (lotus.scrape, "lotus_products.json"),
    "tops": (tops.scrape, "tops_products.json"),
    "bigc": (bigc.scrape, "bigc_products.json"),
    "makro": (makro.scrape, "makro_products.json"),
    "watsons": (watsons.scrape, "watsons_products.json"),
    "boots": (boots.scrape, "boots_products.json"),
}

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(PROJECT_ROOT, "mycents-data", "raw", "phase2")


async def run(retailer: str, headed: bool, insert: bool) -> None:
    targets = (
        list(RETAILERS.items())
        if retailer == "all"
        else [(retailer, RETAILERS[retailer])]
    )

    async with br.launch_browser(headless=not headed) as browser:
        for name, (scrape_fn, out_file) in targets:
            print(f"\n=== {name} ===")
            os.makedirs(os.path.join(RAW_DIR, name), exist_ok=True)
            try:
                raw = await scrape_fn(browser, os.path.join(RAW_DIR, name))
            except Exception as e:
                print(f"  [error] {name}: {e}")
                continue

            print(f"  scraped: {len(raw)} raw records")
            if not insert or not raw:
                continue

            counts = transform_and_insert(raw, out_file)
            print(
                f"  inserted: {counts['inserted']} "
                f"(raw={counts['raw']} cleaned={counts['cleaned']} "
                f"deduped={counts['deduped']})"
            )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--retailer",
        choices=list(RETAILERS.keys()) + ["all"],
        default="lotus",
        help="Which retailer to scrape (default: lotus for smoke test)",
    )
    ap.add_argument("--headed", action="store_true", help="Show the browser window")
    ap.add_argument(
        "--no-insert",
        action="store_true",
        help="Skip writing to DB (raw output only)",
    )
    args = ap.parse_args()
    asyncio.run(run(args.retailer, args.headed, not args.no_insert))


if __name__ == "__main__":
    main()
