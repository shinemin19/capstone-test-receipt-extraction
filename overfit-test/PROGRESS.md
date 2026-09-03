# overfit-test — Progress

> Updated 2026-05-17. Scope: Phase 1 data pipeline + Phase 3.0 ByT5 overfit
> GATE (PLAN.md). The final PASS/PARTIAL/FAIL verdict also goes in
> `../SESSION_PROGRESS.md` per PLAN §8 step 8; this file tracks the build +
> annotation status and open work.

## Status: GATE RUN #1 = PARTIAL (under-trained) — rerun configured, do NOT scale

### Gate run #1 (2026-05-17, Colab T4)
Config: `--epochs 120 --lr 5e-4 --max-source 1792 --max-target 1664 --batch 1
--grad-accum 4 --limit 52` (batch dropped 2→1 after a T4 CUDA OOM at batch 2).

| metric | value |
|---|---|
| exact-string match | **0.750** (39/52) |
| shop / date / total | 0.962 / 0.962 / 0.962 |
| items P / R / F1 | 0.888 / 0.899 / 0.886 |
| final train loss | ~0.018 (plateaued/flat last 30 epochs) |

**Verdict: PARTIAL — under-trained.** Phase 3.1 NOT unlocked.

Diagnosis (PLAN §7 checklist, in order):
1. Serializer byte-stability — **CLEAN** (0/52 unstable locally). Ruled out.
2. Truncation — **minor confound only**: 2/52 inputs (max 2111 B) and 1/52
   target (1663 B, 24 items) exceed the caps. Explains ~1–2 of 13 fails.
3. **LR/epochs — primary cause.** Loss flat ~0.018 (not ≈0); every in-bounds
   non-exact is a 4–24-item receipt; greedy decode degenerates (id
   `0d27fefb942e` over-generated ~9× items; id `6235fa640ed4` emitted invalid
   JSON on a 2-item receipt). Capacity is proven (39 perfect, fields 0.96) —
   it's under-trained, not a structural break (NOT FAIL).
4. Price-as-float — ruled out (`total` acc 0.96, no systemic leak).

Action = PLAN §7 PARTIAL path "fix per checklist, rerun, don't scale":
epochs 120→400, caps raised to MAX not p95 (`--max-source 2240
--max-target 1792`), `--grad-checkpoint` added to the gate script (memory-only,
result-neutral) so the larger run fits on a T4. See `COLAB.md` Cell 4.

---

### Pre-run status (kept for reference): GATE-READY (52 verified ≥ 50)

### Pipeline (built, smoke-tested 2026-05-16)
- `ocr.py` — Surya frozen copy (`surya-ocr==0.17.1`, own py3.13 venv)
- `oracle.py` — offline labeler, primary `groq-llama-3.3-70b`
- `dataset_store.py` — canonical `to_gold_string()` + validate + storage
- `app.py` (:8001) + `web/index.html` — upload / preannotate / verify UI
- `scripts/` — `batch_preannotate.py`, `measure_byte_lengths.py`,
  `overfit_test.py`
- End-to-end verified: Surya → Groq → coerce → store → /item → /save (422 +
  valid). Serializer byte-stable & idempotent.

### Conventions locked
- Gold schema frozen (PLAN §2/§9): `{shop_name, date, items[{name,price}], total}`.
- **Multi-quantity** (2026-05-17): no `quantity` field; a qty-N line = N
  identical rows at unit price; `coerce_to_gold` auto-expands oracle quantity.
- **Discounts** excluded from `items`; `total` = net charged. Bill-discount
  receipt → Σ>total amber (expected, tag `discount`).
- **Free / B1G1 item** → keep the row at price `0.00` (not deleted); Σ stays
  green; distinguishable from bill-discount. `discount` tag is manifest-only
  metadata for eval slicing — never enters the gold.

## Annotation status (from manifest, 2026-05-17)

| | |
|---|---|
| Total preannotated | 84 |
| **Verified** | **52** (gate-ready ✓) |
| Unverified remaining | 32 |

**By store_type (verified):** restaurant 23 · convenience 13 · coffee 9 ·
other 7 · **supermarket 0**

**Conditions (verified):** mixed-th-en 25 · clean 20 · short 20 · discount 7 ·
faded 3 · long 2

**Input bytes (Surya text, verified):** min 264 · median 834 · p90 1472 ·
p95 1734 · max 2111 · receipts with ≥10 items: **5**

### Gate-readiness check vs PLAN §6 acceptance
- ✓ ≥50 verified (52).
- ✓ Long/large receipts present: 5 with ≥10 items, max input 2111 B (near
  p95) — satisfies "must include receipts near p90+ input, ≥1 with 10+ items".
  All-short corpus risk avoided.
- ⚠ **`supermarket` = 0.** Supermarket receipts are the canonical long /
  many-line / discount-heavy case; absence skews the per-store-type eval and
  under-represents exactly the hard tail. Add some before/at Phase 3.1.
- ⚠ `long` (2) and `faded` (3) thin — fine for the overfit gate (it tests
  capacity, not robustness) but flag for the real Phase 3 eval.

## Next steps

1. `.venv/bin/python scripts/measure_byte_lengths.py` → read recommended
   `max_source_length` (≈ p95↑) / `max_target_length` (≈ max↑), confirm long
   receipts in the 50.
2. `.venv/bin/python scripts/overfit_test.py --max-source <p95↑> --max-target <max↑>`
   → run the GATE on the 52 (eval on the same set; memorization is the point).
3. Record verdict + metrics here **and** in `../SESSION_PROGRESS.md`. Phase 3.1
   (full training) begins **only on a clean PASS** (exact-string ≥ 0.95).
4. If PARTIAL/FAIL → debug PLAN §7 checklist in order (serializer stability →
   truncation vs §6 → lr/epochs → price-as-string).

## Open data gaps (before Phase 3.1, not blocking the gate)
- No supermarket receipts (Lotus's / Big C / Tops / Makro) — add for
  per-store-type coverage and long/discount density.
- `long` / `faded` under-sampled; verify the 32 remaining unverified favoring
  these tags.

---

## TO THINK ABOUT — Image pre-processing for skewed / rotated receipt photos

Some uploaded photos are **not axis-aligned** (rotated, tilted, perspective-
skewed phone shots). This is currently **unhandled** — `ocr.py` only EXIF-
agnostically downscales then feeds Surya directly. It matters more than it
looks because it degrades two stages, and the worse one is downstream:

1. **ByT5 input (Option B):** skew raises Surya character/line errors → noisier
   training input. ByT5 is byte-robust, so survivable but not free.
2. **Layout/bbox rule parser (Option A, Phase 2) — the real problem.** That
   parser clusters line `bbox` by x-range to find the price vs description
   column and pairs items by y-band. **Rotation/skew breaks the column &
   y-band geometry entirely** — this is Risk #3 in the Receipt Parsing Plan
   ("bbox geometry breaks down on skewed scans"). Pre-processing is the
   highest-leverage mitigation for Option A, not a nice-to-have.

### Consistency constraint (important)
Whatever preprocessing is adopted must run **identically at training-data
build time and in production**. If gold is built from straightened images but
production feeds raw skewed ones (or vice-versa), the model/parser sees a
distribution it was never trained on — a silent accuracy sink and exactly the
kind of train/serve drift the overfit gate cannot catch.

### Options to evaluate (cheap → involved)
- **EXIF orientation normalization** — `ImageOps.exif_transpose()`. Trivial,
  fixes 90°/180° phone-rotation cases. Do this first; near-zero risk.
- **Deskew (small in-plane rotation)** — projection-profile or Hough-line
  angle estimate, rotate to horizontal text. Classic, fast, CPU-only.
- **Perspective / document de-warp** — detect the receipt quadrilateral
  (OpenCV contour or a lightweight doc-scanner model) → 4-point warp to a
  flat rectangle. Best for angled phone photos; heavier, needs tuning.
- **Surya-native?** Surya does some internal layout handling but does **not**
  return de-skewed coordinates we can rely on for the bbox column parser —
  assume we own straightening.

### Suggested approach
- Add a frozen `preprocess.py` stage **before** `ocr.py` (mirror the
  "frozen copy" discipline; one place, imported by app + scripts).
- Stage 1 ship now: EXIF transpose + deskew (low risk, clear win).
- Stage 2 (Phase 2, when the bbox parser exists): perspective de-warp,
  measured against the layout-parser F1 — that's the consumer that actually
  needs it.
- Re-run any already-verified pairs whose source was skewed through the new
  preprocessing so the dataset stays single-distribution (re-OCR changes
  Surya text/bbox → re-verify those gold rows).
- Decide & document this in PLAN "Open decisions" / Phase 2 before scaling.
