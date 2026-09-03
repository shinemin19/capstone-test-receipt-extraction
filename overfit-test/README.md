# overfit-test — annotation pipeline + ByT5 overfit GATE

Self-contained (own venv, own Surya, own deps). Does **not** import from
`../backend/`. Implements PLAN.md. Nothing here ships to production — the LLM
oracle is used offline, once, as a labeling tool only.

## Setup (done)

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt   # surya-ocr==0.17.1, torch, transformers…
# .env already holds GEMINI_API_KEY / GROQ_API_KEY (gitignored)
```

## Run the annotation UI

```bash
.venv/bin/uvicorn app:app --port 8001        # add --reload while developing
```

Open <http://localhost:8001>.

- **Upload receipts** (top-left button) → each runs Surya (~20s) + the oracle,
  appears in the queue as *to verify*.
- Or **Batch-preannotate corpus** → walks `../mycents-data/ocr_test/receipts/`
  in the background; queue auto-refreshes as rows land.
- Pick a queue item → review the pre-filled form against the image (toggle
  **show Surya bbox** to confirm a line maps to the right text) → fix → the
  Σ-items-vs-total indicator and live validation guard you → **Save verified**.
  "Review, don't author" — target ~1–2 min/receipt.

Oracle defaults to **groq-llama-3.3-70b** (PLAN §9 distillation ceiling);
switch to gemini-2.5-flash in the header dropdown.

## Then run the GATE

```bash
# 1. headless batch (alternative to the UI button), then verify ≥50 in the UI
.venv/bin/python scripts/batch_preannotate.py --provider groq

# 2. pick max_length + confirm long receipts are in the 50  (PLAN §6)
.venv/bin/python scripts/measure_byte_lengths.py

# 3. THE GATE — fine-tune byt5-small on the 50, eval on the same 50 (PLAN §7)
.venv/bin/python scripts/overfit_test.py --max-source <p95↑> --max-target <max↑>
```

`overfit_test.py` writes `dataset/overfit_result.json` and prints
PASS / PARTIAL / FAIL. Record the verdict + metrics in `../SESSION_PROGRESS.md`.
**Phase 3.1 (full training) begins only on a PASS.**

## Layout

`ocr.py` Surya (frozen copy) · `oracle.py` offline LLM labeler ·
`dataset_store.py` canonical serializer + storage · `app.py` FastAPI :8001 ·
`web/index.html` annotation UI · `scripts/` batch / byte-measure / gate ·
`dataset/` the committed deliverable (images, surya, gold, oracle, manifest).

> Multi-quantity convention (chosen 2026-05-17, PLAN §2/§9 stay frozen): a
> qty-N line is **N identical rows at the unit price** — no `quantity` field.
> `coerce_to_gold` auto-expands the oracle's quantity, so the pre-fill already
> reconciles with `total`. Discounts are still excluded from `items` (the
> `total` is the net charged amount).

> Deviation from PLAN §4: `/preannotate` persists an *unverified* row
> immediately (image+surya+oracle+suggested gold) instead of a stateless
> round-trip, so an upload survives a refresh before it's verified. `/save`
> finalizes it as `verified:true`. Matches how batch works.
