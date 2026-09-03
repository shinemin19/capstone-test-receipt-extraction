# MyCents — Annotation Pipeline + ByT5 Overfit-Test (self-contained)

> Created 2026-05-16. Operationalizes **Phase 1 (data pipeline)** and the
> **Phase 3.0 overfit-test GATE** from `../Receipt Parsing Plan.md`.
>
> **This whole effort is isolated in `overfit-test/`.** It does *not* import
> from `../backend/`. Surya OCR is **re-done inside this folder** (its own
> `ocr.py`, its own venv, its own deps) so the test is fully self-contained and
> reproducible without touching the main app.

---

## 0. Why this exists (read first)

The Receipt Parsing Plan makes the overfit test **mandatory** before scaling
ByT5. The gate's input is **50 human-verified (Surya text → gold JSON) pairs**,
which don't exist yet — we have raw images but no stored, schema-stable gold
JSON. This folder builds the smallest thing that produces those pairs, stores
them in a training-ready layout, and runs the gate.

Scope: extraction stage only. Categorizer untouched. Nothing here ships to
production — the LLM oracle is used **offline, once**, as a labeling tool.

### Self-contained, by design

The main app (`../backend/`) keeps running untouched. We **re-implement Surya
here** rather than import `../backend/ocr.py` because:

- This test must be reproducible standalone (own venv, own `requirements.txt`).
- It must survive refactors of the main backend.
- The Receipt Parsing Plan locks Surya as the OCR — re-doing it here keeps the
  exact OCR shape (`text` + `lines[bbox,confidence]`) frozen for the dataset.

`overfit-test/ocr.py` is **adapted from** `../backend/ocr.py` (same Surya
Foundation/Detection/Recognition setup, same noise filter, same output dict).
The oracle code is likewise **copied/adapted** from `../backend/
extractor_gemini.py` / `extractor_groq.py` into `overfit-test/oracle.py`.
Copies, not imports — isolation is the point.

---

## 1. Folder layout

```
overfit-test/
├── PLAN.md                     # this file (the plan lives here)
├── .env                        # GEMINI_API_KEY / GROQ_API_KEY (gitignored)
├── requirements.txt            # surya-ocr, fastapi, transformers, torch, …
├── ocr.py                      # Surya, RE-DONE here (adapted from ../backend/ocr.py)
├── oracle.py                   # offline LLM labeling (adapted from ../backend extractors)
├── dataset_store.py            # canonical serializer + save/validate/list
├── app.py                      # standalone FastAPI: preannotate/save/dataset/batch + serves web/
├── web/
│   └── index.html              # minimal single-page annotation UI (vanilla, no build step)
├── scripts/
│   ├── batch_preannotate.py    # walk source images → Surya+oracle → unverified rows
│   ├── measure_byte_lengths.py # Risk #2: UTF-8 byte distribution → pick max_length
│   └── overfit_test.py         # the GATE: fine-tune byt5-small on 50, eval on those 50
└── dataset/                    # the stored training-ready pairs (the deliverable)
    ├── images/<id>.<ext>
    ├── surya/<id>.json
    ├── gold/<id>.json
    ├── oracle/<id>.json
    └── manifest.jsonl
```

- **Own venv:** `python -m venv overfit-test/.venv` — Surya + Torch + Transformers are heavy; keep them out of the main backend venv.
- **Source images:** read from the existing `../mycents-data/ocr_test/receipts/` (don't copy the corpus; `batch_preannotate.py` reads it in place and writes results into `overfit-test/dataset/`).
- **`dataset/` is the capstone deliverable** and is committed (keep images downscaled, see §2).

---

## 2. Canonical gold schema & serialization (decide before any code)

ByT5 training target uses the **narrow** schema the Receipt Parsing Plan eval is
defined on (not the live extractor's richer shape).

```json
{
  "shop_name": "string",
  "date": "YYYY-MM-DD",
  "items": [{"name": "string", "price": "0.00"}],
  "total": "0.00"
}
```

**Serialization rules (prevent the "label format" structural failure the gate exists to catch):**

- `json.dumps(gold, ensure_ascii=False, sort_keys=True, separators=(",", ":"))`
- `ensure_ascii=False` — keep Thai literal so byte length is honest, not `\uXXXX`-inflated.
- `sort_keys=True` + fixed separators — byte-identical target every time.
- **Prices and `total` are 2-decimal strings** (`"12.00"`, never `12.0`/`12`). Parse to float only at eval time.
- `date` ISO `YYYY-MM-DD`; no date → `""` (never invent).
- Missing `shop_name` → `""`. `items` may be `[]`, never absent.
- `name` whitespace-collapsed + stripped; no other normalization.

Lives once in `overfit-test/dataset_store.py::to_gold_string()`. Both the save
endpoint and `overfit_test.py` import it — never two copies (drift here is
exactly what the gate would falsely blame on the model).

---

## 3. Dataset storage (`overfit-test/dataset/`)

- `<id>` = `sha1(image_bytes)[:12]` — content-addressed, re-uploading is idempotent, id stable across machines.
- `manifest.jsonl`, one row per receipt:

```json
{"id":"a1b2c3d4e5f6","image":"images/a1b2c3d4e5f6.jpg","ext":".jpg",
 "store_type":"convenience","conditions":["clean","mixed-th-en"],
 "oracle":"groq-llama-3.3-70b","verified":true,
 "input_bytes":1840,"target_bytes":260,"split":"train",
 "created":"2026-05-16T10:00:00Z","note":""}
```

- `store_type` ∈ {convenience, supermarket, restaurant, coffee, other} → per-store-type eval later.
- `conditions` tags from the Receipt Parsing Plan (clean, faded, long, short, discount, mixed-th-en).
- `surya/<id>.json` keeps full Surya output incl. **bbox** (for the future layout parser; bbox is *not* in the ByT5 target).
- `oracle/<id>.json` keeps the raw LLM pre-annotation (distillation-ceiling analysis, Risk #4).
- Downscale image to ≤1600px long edge on save (keep the dir committable).

---

## 4. Standalone backend (`overfit-test/app.py`)

A small FastAPI app, **separate process from `../backend/main.py`** (run on a
different port, e.g. 8001). Imports `ocr.py`, `oracle.py`, `dataset_store.py`
from this folder. Endpoints:

- `POST /preannotate?provider=groq` — `multipart: file`. Surya → oracle → coerce to §2 schema. Returns `{id, surya, oracle_raw, suggested_gold}`. Does **not** save.
- `POST /save` — `{id, image, surya, oracle_raw, gold, meta}`. `validate_gold` → on pass `save_pair` writes all four files + manifest atomically, computes `input_bytes`/`target_bytes`. 422 + error list on fail.
- `GET /dataset` — manifest rows + summary (counts, by store_type, byte-length buckets, verified vs not).
- `POST /batch-preannotate` — `{provider, source_dir=../mycents-data/ocr_test/receipts}`. Walks folder, runs Surya+oracle for each **unannotated** id, writes `surya/`+`oracle/`+`verified:false` row. Surya ≈20s/image → process incrementally, frontend polls `/dataset` (don't block one request on 50×20s).
- `GET /` — serves `web/index.html`.

`ocr.py` here: same Surya `FoundationPredictor` / `DetectionPredictor` /
`RecognitionPredictor` load-at-import, same `_is_noise` filter, same return dict
as `../backend/ocr.py`. Frozen copy — the dataset's OCR shape must not move.

---

## 5. Verification UI (`overfit-test/web/index.html`)

Single static page, vanilla JS, **no build step** (served by `app.py`). Two panes:

- **Left:** receipt image, zoom/pan; toggle to overlay Surya `bbox` boxes (we have them) to visually confirm a line maps to the right text.
- **Right:** form pre-filled from `suggested_gold`:
  - `shop_name`, `date` (ISO), editable `items` table (name/price, add/del/reorder), `total`
  - live **Σ(item prices) vs total** indicator (green ≤±0.01, amber otherwise — the Receipt Parsing Plan sanity check surfaced to the annotator)
  - `store_type` dropdown + `conditions` checkboxes → manifest
- **Below:** raw Surya text read-only for cross-check; "Save verified" disabled until client-side validation matches `validate_gold`.

Workflow: pick an unverified item from `/dataset` list → loads `suggested_gold`
→ correct → Save → next. Target ~1–2 min/receipt, **review don't author**.

---

## 6. Byte-length measurement (Risk #2 — before the gate, ~30 min)

Thai = 3 bytes/char UTF-8; ByT5 is byte-level. `scripts/measure_byte_lengths.py`:

- `surya/*.json` → `input_bytes`; `gold/*.json` → `to_gold_string` → `target_bytes`.
- Print min/median/p90/p95/max + histogram for both.
- Recommend `max_source_length` = p95 input ↑, `max_target_length` = max target ↑.

**Acceptance:** the 50 gate pairs must include receipts near **p90+ input**
(≥1 with 10+ items). All-short 50 → gate passes but hides truncation → defeats
its purpose.

---

## 7. The overfit-test GATE (`scripts/overfit_test.py`)

Run on Colab T4 **or** Mac MPS (training only — fully API-free).

1. Select 50 `verified:true` pairs, spread across `store_type`, **include long/messy** (§6). <50 verified → gate blocked, finish verification first.
2. `input = surya.text`, `target = to_gold_string(gold)` (import the *same* serializer from `dataset_store.py`).
3. Fine-tune `google/byt5-small` on the 50, **no held-out set** (we want memorization): epochs 100+ / train to loss≈0, lr `5e-4` start, `max_*_length` from §6, batch 2–4 + grad-accum for T4.
4. Evaluate on the **same 50**: exact-string match vs `to_gold_string(gold)`; plus field-level (Receipt Parsing Plan defs): `shop_name`/`date` exact, `total` ±0.01, `items` P/R/F1 (rapidfuzz `token_sort_ratio ≥ 85` + price ±0.01).

### Pass / fail

| Result on the 50 train pairs | Verdict | Action |
|---|---|---|
| Exact-string match **≥ 0.95** | **PASS** | Capacity proven → proceed to Phase 3.1 (full training). |
| <0.95 but field-F1 high & rising with epochs | **PARTIAL** | Under-trained or truncation. Fix per checklist, rerun. Don't scale. |
| Loss won't drop / garbage | **FAIL — STOP** | Structural break. Do **not** proceed to 3.1. |

### If FAIL/PARTIAL — check in order

1. Target not byte-stable — confirm all targets went through `to_gold_string`; diff two serializations of one object.
2. Truncation — `max_*_length` below §6 max? long-receipt targets cut?
3. Learning rate — loss flat → raise lr/epochs; diverges → lower lr.
4. Float-repr leakage — confirm prices are `"0.00"` strings, not floats.

A clean PASS converts "will fine-tuning work?" from a 6-week unknown into a
1-day signal — the entire reason this is done before scaling.

---

## 8. Execution order

1. **§2** lock gold schema + serializer (decision, ~30 min).
2. Scaffold `overfit-test/`: venv, `requirements.txt`, `.env`, copy/adapt `ocr.py` + `oracle.py`.
3. **§4** `dataset_store.py` + `app.py` endpoints.
4. Run `batch-preannotate` over `../mycents-data/ocr_test/receipts/` with the chosen oracle. Surya is slow — start it, let it grind.
5. **§5** build `web/index.html`; **verify ≥ 50 pairs** (human-time bottleneck — front-load).
6. **§6** `measure_byte_lengths.py` → pick `max_length`s, confirm long receipts in the 50.
7. **§7** `overfit_test.py` → apply the gate.
8. Record PASS/PARTIAL/FAIL + metrics in `../SESSION_PROGRESS.md`. Phase 3.1 begins **only on PASS**.

---

## 9. Open decisions (resolve while building, don't block)

- **Oracle for pre-annotation:** `gemini-2.5-flash` vs `groq-llama-3.3-70b`. Pick one primary (= distillation ceiling, Risk #4 — use the best). Both adapted into `oracle.py`.
- **bbox in training target?** No — ByT5 sees flat text only (Option B framing). bbox stays in `surya/` for the future layout parser.
- **Drop `quantity`/`currency` from gold?** Yes for the ByT5 target (eval not defined on them); kept in `oracle/`.
- **Port for `app.py`:** default 8001 (8000 is the main backend).
- **Image commit size:** downscale ≤1600px long edge; revisit if `dataset/` gets heavy.
