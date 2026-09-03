# MyCents — Session Progress & Handoff

Last updated: 2026-05-17

This file is the catch-up document for resuming work. Read this first, then `CLAUDE.md`.

---

## ByT5 overfit-test GATE (Phase 3.0) — PLAN §8 step 8 record

**2026-05-17 — Gate run #1: PARTIAL (under-trained). Phase 3.1 NOT unlocked.**

52 verified pairs, Colab T4, `byt5-small`, 120 ep / lr 5e-4 / src 1792 /
tgt 1664 / batch 1 (OOM forced 2→1). Exact-string **0.750** (39/52);
shop/date/total 0.962; items F1 0.886; train loss plateaued ~0.018.

Root cause (PLAN §7 checklist): serializer **clean** (0/52 unstable),
truncation a **minor** confound (2 inputs / 1 target over cap), price-float
ruled out → **primary = under-training** (loss flat ≠ 0; all in-bounds misses
are many-item receipts; greedy decode degenerates). Capacity is proven, so
**PARTIAL not FAIL**. Per §7 PARTIAL path: rerun, do **not** scale.

Rerun configured (Colab `overfit-test/COLAB.md` Cell 4): epochs 400, caps
raised to MAX (src 2240 / tgt 1792), `--grad-checkpoint` added to
`overfit_test.py` (memory-only, result-neutral). Detail + per-pair analysis in
`overfit-test/PROGRESS.md`. Phase 3.1 begins only on a clean PASS (≥0.95).

---

## Current System State

### Pipeline (working end-to-end)
Receipt image → OCR (Surya / EasyOCR / RapidOCR) → LLM extraction (Gemini / 6 Groq variants) → **Categorization pipeline** (5 steps) → User review (Step 6).

The categorization pipeline lives in `backend/categorizer.py`:
1. **Step 1**: Product DB exact match (95% confidence)
2. **Step 2**: Fuzzy match against Product DB, 85% threshold (80%)
3. **Step 3**: Brand DB substring match with Thai-aware boundaries (80%)
4. **Step 4**: Keyword DB substring match, ≥0.70 weight (variable)
5. **Step 5**: ML classifier — **STUB** (returns `needs_review`)
6. **Step 6**: User picks category via UI → saved to `mycents-data/product_db/user_added_products.json` → becomes a Step 1 exact match next time (the learning loop)

### Database state (snapshot)

| DB | Count | Notes |
|---|---|---|
| Product DB | **~996 entries** across 9 JSON files in `mycents-data/product_db/` | Mix of curated, Open Food Facts (237), and Lotus's-scraped (237) |
| Brand DB | **353 entries** in `mycents-data/brand_db/brands.json` | Includes Thai aliases + Wikidata additions |
| Keyword DB | **2265 entries** in `mycents-data/keyword_db/keywords.json` | 178 curated + 2087 from Google Product Taxonomy (noisy but tolerable) |

### Important category rule (changed mid-session)
**All edibles → `Food & Dining`.** Originally Groceries held food items, but the user merged them. Groceries is now reserved for non-edible household items (cleaning supplies, paper goods, kitchenware, pet supplies). 157 entries were migrated. The 8 valid categories are still: `Food & Dining, Groceries, Transport, Shopping, Health & Wellness, Bills & Utilities, Entertainment, Education`.

---

## What Was Built This Session

### Backend (`backend/`)
- **`categorizer.py`** — full 5-step pipeline, DB-loading singleton, `add_product()` for user-review saves
- **`main.py`** — added 3 new endpoints:
  - `POST /api/categorize` — takes `{items: [...]}`, returns categorizations
  - `POST /api/products` — saves a user-reviewed item to Product DB
  - `GET /api/categories` — returns the 8-category list
  - Extended `POST /api/pipeline/{engine}/{provider}` to also return `categorized_items`
- **`extractor_prompt.py`** — updated to (a) force `THB` default (no more USD bugs), (b) instruct LLM to correct OCR typos against Thai-receipt context, (c) explicitly exclude discount/total lines (`ส่วนลด`, `ยอดสุทธิ`, etc.)
- **`requirements.txt`** — added `rapidfuzz`, `easyocr`, `rapidocr-onnxruntime`

### Frontend (`frontend/src/`)
- **`components/CategorizedView.tsx`** — table showing each item with category badge, match step, confidence, "Save to Product DB" dropdown for Step-5 items, summary header
- **`components/PipelineTrace.tsx`** — horizontal pill bar visualizing which of the 5 steps were tried (×), matched (✓), or skipped (·)
- **`App.tsx`** — wired in a "Categorize" button below each LLM extraction result
- **`api.ts`, `types.ts`** — `categorizeItems()`, `addProduct()`, related types

### Scraper (`scripts/`)
- **`scrape_retailers.py`** — orchestrator with `--retailer lotus|tops|bigc|makro|watsons|boots|all`, `--headed`, `--no-insert`
- **`scrape_lib/browser.py`** — Playwright launch + stealth + scroll helpers, Thailand locale
- **`scrape_lib/lotus.py`** — **WORKING** Lotus's scraper. BFS through categories, parses `__NEXT_DATA__` for navigation, extracts product names from `<img alt="...">` after waiting for XHR. Produced 237 clean entries.
- **`scrape_lib/tops.py, bigc.py, makro.py, watsons.py, boots.py`** — stubs only; copy Lotus's pattern when implementing
- **`scrape_lib/transform.py`** — clean + dedup + insert into Product DB

### Key bugfixes
- **Thai word-boundary fix in matcher**: Python `\b` doesn't work with Thai combining marks (`์`, `ิ`). Replaced with a custom `_contains_token` that does plain substring match for Thai script and alphanumeric-boundary check for Latin. Crucial — without this, NO Thai brand/keyword matched.
- **Currency fix**: LLM was outputting USD for THB receipts. Strengthened prompt with explicit "plain numbers on a Thai receipt are baht, not dollars."
- **Surya OCR** required `python3.13` venv (3.9 was too old; `surya.foundation` doesn't exist in old versions).

---

## Open Issues / Known Gaps

1. **Lotus's coverage** — REVISITED 2026-05-11. The earlier "7 of 12 returned 0" note was inaccurate: a live run showed all 12 `/en/category/<slug>` pages do render ~14–15 product tiles at depth 0, plus some discover deeper hub children (fresh-food → 86, beverages → 144, household → 29, pet-supplies → 26). Two changes applied: (a) phase-1 depth-0 products are now kept (the old `if depth == 0: dom_products = []` was throwing away real products as if they were nav chrome); (b) added 128 explicit hub-prefixed phase-2 seeds (`weekly-promotion/roll-back`, `weekly-promotion/new-product`, `b2b-clubpack`, `only-at-lotus-s` × 16 slugs × 2 path-shapes) for additional coverage. Global visited set prevents cross-seed re-fetching. Expected total: ≥399 records (vs. the previous 267).
2. **Some Thai snack brands too OCR-damaged to match** — items like `ฮาฮาจัพเต็มเต็ม รส` are OCR garbling that no DB can rescue at 85% fuzzy. The user-review loop is the right tool here.
3. **Step 5 (ML) is a stub.** Decision was deferred: not enough labeled data for traditional RF. When ready, options are (a) embedding similarity with multilingual sentence-transformers, (b) LLM classifier as a second pass, (c) traditional sklearn once we have 500+ labeled examples.
4. **Keyword DB is noisy** — 2087 of the 2265 keywords are generic Google Taxonomy entries at weight 0.70. Perf is fine; may produce occasional false positives. User chose to keep them and revisit if real receipts show miscategorization.
5. **Receipt-level context not yet used** — when a receipt shop is clearly a restaurant (`หมูกระทะ`, `ชาบู` in shop_name), items should default to Food & Dining regardless of keyword. Would be a "Step 0" enhancement.
6. **`shop_name`-based override** is a logical next addition to the pipeline.

---

## What To Do Next (in priority order)

### 1. Implement remaining retailer scrapers
Six retailers planned, only **Lotus's** done. Next ones to build in `scripts/scrape_lib/`:
- **`tops.py`** — Tops Online (`tops.co.th`). May share infrastructure with Lotus's since both are Central group.
- **`bigc.py`** — Big C (`bigc.co.th`). Likely Cloudflare-protected. Try the same `__NEXT_DATA__` + DOM-alt approach first.
- **`makro.py`** — Makro Click (`makroclick.com`). Some categories login-walled; target public ones.
- **`watsons.py`** — Watsons TH (`watsons.co.th`). Akamai-protected. Health & beauty SKUs.
- **`boots.py`** — Boots TH (`boots.co.th`). Often redirects to Watsons in TH; may be a subset.

Each follows the same pattern as `lotus.py`:
1. Define `SEED_SLUGS` mapping → MyCents category
2. BFS through `__NEXT_DATA__` to find product-listing URLs
3. At each leaf, extract products from `<img alt="...">` filtered by an exclusion list
4. Saves raw HTML + parsed JSON to `mycents-data/raw/phase2/<retailer>/`

Run with `python scripts/scrape_retailers.py --retailer <name> --headed --no-insert` to smoke-test, then drop `--no-insert` once selectors are right.

### 2. Fix Lotus's coverage gaps
After other retailers, revisit Lotus's missing categories. Likely fix: use a different entry URL (search results page, or the `/category/promotion/...` paths that worked) instead of the bare `/en/category/<slug>` paths.

### 3. ML classifier (Step 5)
Once total products approach 2000+, decide on approach:
- Quickest path: embedding similarity using `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` against the DB. No training; works with the data we have.
- Most accurate path: fine-tune a small classifier on `(product_name, category)` pairs from the DB.
Don't build until DB is richer.

### 4. Shop-name override (Step 0 idea)
If `shop_name` matches a restaurant pattern (`*กระทะ*`, `*ชาบู*`, `*buffet*`, etc.), default all items on that receipt to Food & Dining regardless of keyword. Cheap win for BBQ/hotpot receipts.

---

## Commands Cheatsheet

### Activate environment
```bash
cd /Users/shineminkhant/KMUTT-CS/capstone/test/backend
source .venv/bin/activate     # Python 3.13 venv, REQUIRED for Surya
```

### Run the app (two terminals)
```bash
# Terminal 1 — backend
cd backend && source .venv/bin/activate
uvicorn main:app --reload

# Terminal 2 — frontend
cd frontend && npm run dev
```

### Run a scraper
```bash
# Smoke test (headed browser, no DB write)
python scripts/scrape_retailers.py --retailer lotus --headed --no-insert

# Real run (insert into Product DB)
python scripts/scrape_retailers.py --retailer lotus

# Full sweep (after other retailers implemented)
python scripts/scrape_retailers.py --retailer all
```

### Smoke-test the categorizer
```bash
cd backend && source .venv/bin/activate
python -c "
from categorizer import get_categorizer
c = get_categorizer()
print('Stats:', c.stats())
for n in ['Big Mac', 'มาม่า', 'สิงห์น้ำดื่ม']:
    m = c.categorize_one(n)
    print(f'{n} -> step {m.step} | {m.category} | matched_on={m.matched_on}')
"
```

---

## Key Files Reference

```
mycents-data/
  product_db/                       (9 files, ~996 entries)
    convenience_store_products.json
    supermarket_products.json
    restaurant_items.json
    other_products.json
    retailer_specific_products.json
    open_food_facts_products.json   (237, from Phase 1 OFF API)
    lotus_products.json             (237, from Phase 2 scraper)
    sitemap_products.json           (empty — sitemaps all blocked)
    user_added_products.json        (user-review saves)
  brand_db/brands.json              (353 entries)
  keyword_db/keywords.json          (2265 entries)
  raw/phase1/                       (Phase 1 raw fetches, audit only)
  raw/phase2/                       (Phase 2 scraper raw output, gitignored)

backend/
  main.py                           (FastAPI app, all endpoints)
  categorizer.py                    (5-step pipeline + add_product)
  extractor_prompt.py               (LLM system prompt — recently strengthened)
  ocr*.py, extractor_*.py           (existing, untouched)
  requirements.txt                  (added rapidfuzz, easyocr, rapidocr)
  scrape_requirements.txt           (playwright + stealth)
  .venv/                            (Python 3.13)

frontend/src/
  App.tsx
  api.ts, types.ts
  components/
    UploadZone.tsx
    OcrResults.tsx
    ExtractedView.tsx
    CategorizedView.tsx              (NEW)
    PipelineTrace.tsx                (NEW)

scripts/
  scrape_retailers.py               (orchestrator)
  scrape_lib/
    browser.py                       (Playwright + stealth)
    lotus.py                         (WORKING)
    tops.py, bigc.py, makro.py, watsons.py, boots.py  (STUBS)
    transform.py                     (raw → DB)
```

---

## Decisions Locked In

- Edibles → Food & Dining (not Groceries)
- Fuzzy threshold: 85% (rapidfuzz token_sort_ratio)
- Keyword min confidence: 0.70
- DB storage: JSON files (MongoDB import deferred until post-prototype)
- ML classifier: deferred until more labeled data
- Scraper bilingual: Thai-only output (matches Thai receipts; English duplicate not needed)
- Scrape Lotus's first as proof of pattern → confirmed working with 237 products
