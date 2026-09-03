# MyCents — Receipt Parsing with a Self-Hosted Small Language Model

> Revised 2026-05-16. This supersedes the earlier draft. Changes from v1:
> OCR locked to Surya (Phase 0), layout/bbox-aware rule parser, ByT5-small
> instead of T5-small, LLM-as-offline-labeling-oracle instead of pure manual
> annotation, field-level precision/recall eval defined up front, synthetic
> data scaled up, realistic 6–8 week timeline, **calibrated confidence/risk
> assessment added, and an overfit-test gate before any full training run.**

## Context & Problem

For the MyCents capstone we extract structured data from OCR'd shop receipts.
Target output:

```json
{
  "shop_name": "...",
  "items": [
    {"name": "...", "price": 0.00}
  ],
  "total": 0.00,
  "date": "..."
}
```

### Constraints

- **Advisor is against API calls in production** (Groq, Gemini, OpenAI, etc.) — we must own the deployed pipeline
- **Free with no usage limits** — no paid inference endpoints at serve time
- **Must work in production** when MyCents is deployed, not just locally
- **Most receipts are in Thai**, frequently mixed Thai–English, often messy

### Scope note

This plan replaces **only the extraction stage** (currently
`backend/extractor_gemini.py` + the 6 Groq variants in
`backend/extractor_groq.py`) — that is the only part of the system that calls an
API. The categorizer (`backend/categorizer.py`) is already DB-based with no
network calls and is **out of scope** here; it stays as-is and consumes this
stage's `items` output unchanged.

---

## Phase 0 — Lock the OCR Engine: Surya (DECIDED)

Everything downstream (regex, annotation, model training data, eval) is built
to fit one engine's exact output shape. Changing engines later means rebuilding
the parser. The A/B comparison work is done — **Surya is locked.**

### Why Surya

- Best accuracy on Thai + mixed Thai–English in our own engine comparison.
- Runs fully locally (`backend/ocr.py` loads the model at import; no network
  call), so it satisfies "free, no usage limits, no API in production."
- Returns per-line `bbox` as `[x1, y1, x2, y2]` plus `confidence` — required for
  the layout-aware parser below. (EasyOCR/RapidOCR give 4-point boxes; Typhoon
  gives none. Parser code is written against Surya's 4-number format only.)

### Known cost: speed

Surya is slow (~20s/receipt on our hardware). Accepted for the prototype and
capstone demo. Production latency is a deployment concern (batching / async /
GPU), not a parser-design concern, and is explicitly deferred.

### License caveat (must be documented in the capstone report)

Surya is **not** unconditionally free the way Tesseract (Apache-2.0) is:

| | Tesseract | Surya |
|---|---|---|
| Code | Apache-2.0, unrestricted | **GPL-3.0** |
| Weights | n/a | **Modified AI Pubs Open Rail-M** |
| Commercial use | Always free | Free for research/personal/**startups under $2M funding *or* revenue**; above that a paid Datalab license is required |

For the capstone and early deployment we are far under the $2M threshold, so
Surya is genuinely free with no limits. Two things to record in the report so
the "works in production" claim is defensible:

1. If MyCents ever exceeds $2M funding/revenue, Surya requires relicensing or a
   swap to an Apache-licensed engine (Tesseract) — a known, bounded migration.
2. GPL-3.0 copyleft does **not** trigger for a hosted backend that only serves
   API responses (no binary distribution), which matches our architecture. It
   *would* trigger if Surya were shipped inside a distributed app.

---

## Why Not a Free API (unchanged rationale)

| Option | Problem |
|--------|---------|
| Groq / Gemini / OpenAI free tiers | Advisor: no API calls in production |
| HF Inference API | Rate-limited, still an API call, limited free credits |
| HF Spaces (free CPU) | 2 vCPU/16GB, sleeps, ~30s+ cold start |
| HF Inference Endpoints | ~$40+/mo, not free |
| Self-host LLM on cloud GPU | ~$50–150/mo, not free |

Hosting even a 3B LLM in production needs a GPU server ($50–150/mo min). There
is no truly free way to serve a general LLM in production. Hence small,
CPU-only, self-hosted models below.

> **Important reframe:** "No API in production" does **not** mean "no LLM ever."
> We may use the existing Groq/Gemini extractors **offline, once**, purely as a
> *labeling oracle* to bootstrap training data (knowledge distillation). The
> deployed model calls nothing. See Data Collection.

---

## Recommended Approaches (Self-Hosted, Free, No API)

### Option A — Layout-Aware Rule-Based Parser (Primary candidate)

A dedicated parser that uses **2D layout, not flattened text**. Receipt parsing
is fundamentally a column-alignment problem (item name left, price right,
sometimes wrapped), and Surya already gives us the `bbox` to exploit it.

- **Column alignment via bbox:** cluster line boxes by x-range to find the
  price column vs. the description column; pair an item name with the price on
  (or nearest to) its y-band. This replaces the fragile "price = `\d+\.\d{2}` at
  end of line" assumption.
- **Price regex** within the detected price column: `\d{1,3}(?:,\d{3})*\.\d{2}`
- **Total detection** by keyword on the y-axis near the bottom: `รวม`,
  `ยอดรวม`, `ยอดสุทธิ`, `รวมสุทธิ`, `TOTAL`, `NET`, `GRAND TOTAL`
- **Shop name** from the top y-band: first high-confidence non-numeric lines,
  or match against a known-store list
- **Noise filtering** of VAT / discount / loyalty / footer lines (`ส่วนลด`,
  `ภาษี`, `VAT`, `เงินทอน`, `แต้ม`) — reuse the exclusion logic already
  strengthened in `extractor_prompt.py`

**Needs:** 30–50 annotated Surya outputs (incl. bbox), Python + regex +
lightweight geometry. Optionally spaCy NER as a secondary signal on the
description column only (not on the raw flat stream). No GPU. ~50MB deploy.

**Strengths:** very fast, tiny, strong engineering story, excellent on
clean/structured Thai receipts once columns are detected.
**Weaknesses:** still degrades on badly skewed scans where bbox geometry breaks
down; needs rule updates for new layouts.

### Option B — Fine-Tuned Micro Seq2seq (Fallback)

Fine-tune a small model: raw OCR text → structured JSON.

- **Base model: ByT5-small** (byte-level), **not T5-small.** T5-small's
  SentencePiece vocab is English-centric and cannot represent Thai meaningfully.
  ByT5 is byte-level, so it (a) has no Thai vocab problem and (b) is inherently
  robust to the exact OCR garbling we see (e.g. `ฮาฮาจัพเต็มเต็ม`). mT5-small is
  the alternative if ByT5 underperforms.
- **Realistic size:** ~1.0–1.5 GB on disk (not the "~250MB" from v1, which
  assumed T5-small). CPU inference is a few seconds per receipt — acceptable,
  not "instant."
- **Training data:** 300–500+ (raw OCR text → JSON) pairs, heavily augmented
  with synthetic receipts (see below).
- **Training compute:** Colab free tier or MacBook (training only — fully
  compliant; nothing calls an API at serve time).

**Strengths:** robust to messy OCR, generalizes to unseen layouts, "I trained a
model" is a strong ML capstone claim.
**Weaknesses:** needs the labeled set; larger deploy than Option A.

### Option C — Hybrid (Recommended overall, best capstone story)

Run both; let **measured accuracy**, not assumption, decide ordering. Likely
shape:

```
Receipt → Surya OCR → layout rule parser
        → ByT5 fallback when rules fail / low confidence
        → rule-based post-check (Σ item prices ≈ total; flag mismatch)
        → user confirmation → save
```

Note the rules also act as a **post-processor/sanity check** on the model
output (price sum vs. total), not only as a first-pass gate. The capstone report
compares A vs. B vs. C with the precision/recall metrics defined below — that
comparison table is the strongest academic deliverable.

---

## Comparison Table

| | A (Layout Rules) | B (ByT5-small) | C (Hybrid) |
|---|---|---|---|
| Data needed | 30–50 annotated (+bbox) | 300–500+ pairs | Both |
| Effort | Geometry + rule tuning | Compute + labeled set | Both |
| Accuracy (clean OCR) | Very high | High | Highest |
| Handles messy OCR | Moderate (bbox helps) | Robust | Best |
| Deploy size | ~50MB | ~1.0–1.5GB | ~1.5GB |
| Capstone impression | Strong engineering | Strong ML | Strongest |
| CPU-only / no GPU / no API | Yes | Yes | Yes |

---

## Confidence Assessment & Risk (read before committing the timeline)

These are engineering-judgment estimates, not measured results. They exist to
set expectations honestly and to justify the hybrid architecture.

| "Works" means… | Confidence | Basis |
|---|---|---|
| Fine-tuning runs, emits valid schema JSON | **~90%** | A 300M seq2seq learns fixed-template JSON reliably with a few hundred examples. Easy part. |
| Good on *clean/structured* Thai receipts | **~70–80%** | Achievable with realistic synthetic data. |
| Model **alone** robust on *messy real Thai OCR*, replacing Gemini/Groq | **~40–55%** | The genuinely hard part. Do **not** bet the project on this. |
| **Hybrid** (rules + model + Σ-price check) hits a defensible capstone result | **~75–85%** | Rules carry clean receipts; the model only has to help the messy tail. |

**Key framing: confidence is assessed on the *hybrid*, not on "ByT5 replaces
the LLM."** Option C exists precisely so the project does not depend on a small
model trained on a few hundred Thai receipts being a hero.

### Top risks (ordered by concern)

1. **Synthetic-data realism — make-or-break.** 300–500 real pairs is thin;
   the model leans on thousands of synthetic ones. If injected noise doesn't
   match *real Surya error patterns*, the model overfits fake noise and fails on
   real receipts. Swings the messy-OCR number ~40%→~65%. Mitigation: sample the
   noise model from real Phase-1 Surya outputs (already in the data plan).
2. **Byte-level + Thai = long sequences.** Thai characters are **3 bytes each
   in UTF-8**, so a 600-char receipt ≈ 1,800 input bytes. Capping `max_length`
   to fit Colab T4 memory truncates long receipts and caps accuracy exactly on
   the 10+-item receipts we care about. Concrete tradeoff, not hypothetical.
3. **Fallback inherits the hardest cases with the least signal.** The rule
   parser uses Surya bbox/layout; ByT5 sees only flattened text. In the hybrid
   the model gets the receipts rules failed on *and* has less spatial signal
   than rules had. Survivable, but don't expect it to rescue the worst scans.
4. **Distillation ceiling.** Labels come from Gemini/Groq offline; the student's
   ceiling ≈ the teacher's accuracy minus a bit, plus it learns the teacher's
   systematic errors. Human verification raises the ceiling but is labor —
   partial verification = partial ceiling. State this in the report.

### What is already de-risked

- **Thai tokenization solved** by choosing ByT5 over T5-small (T5-small cannot
  represent Thai at all). Biggest failure mode removed.
- **JSON validity is not a real risk** — small models template structured
  output well.
- **Rules carry the easy majority** — most convenience/supermarket receipts are
  clean and structured; the rule parser handles them without the model.

---

## Evaluation Metric (defined up front — required for the report)

Exact-JSON match is too harsh and makes good models look bad. Use **field-level
metrics** on an 80/20 train/test split:

- `shop_name`: exact-match accuracy (normalized whitespace/case)
- `date`: exact-match accuracy (normalized to ISO)
- `total`: exact-match within ±0.01 THB
- **`items`: precision / recall / F1** where a predicted item is a true positive
  if its name fuzzy-matches a gold item (rapidfuzz `token_sort_ratio` ≥ 85,
  reusing the threshold already used in `categorizer.py`) **and** its price is
  exact within ±0.01
- Report a **per-store-type breakdown** (convenience / supermarket / restaurant
  / coffee) and a **clean vs. messy** breakdown — this is the comparison the
  advisor will want to see.

---

## Data Collection Plan

### Status / Target

- ~50 receipts collected (mostly Thai). Target **150–200**.

### Receipt variety to cover

- Convenience: 7-Eleven, FamilyMart, Lawson 108
- Supermarket: Lotus's, Big C, Tops, Makro
- Restaurant: MK, Sizzler, fast food, street food (if a receipt is given)
- Coffee: Café Amazon, Starbucks, Inthanin
- Other: Watsons, pharmacies, BTS/MRT top-up
- Conditions (intentionally include the bad ones): clean, faded/crumpled, long
  (10+ items), short (1–2), with discount/promo/VAT lines, mixed Thai–English

### How to get the labels (the v1 bottleneck, fixed)

Manually authoring exact JSON for 150–200 messy Thai receipts is days of
error-prone work and was the hidden risk in v1. Instead:

1. Run all receipts through **Surya** → save raw OCR text **and** the bbox JSON.
2. Pre-generate the gold JSON by running the **existing Groq/Gemini extractors
   once, offline** (knowledge distillation). They are excellent at this and we
   already own the code.
3. **Human-verify and correct every pre-annotation** (review, don't author).
   Frame in the report as *"LLM-assisted pre-annotation, 100% human-verified"* —
   this is standard, honest practice and keeps production API-free (the deployed
   model calls nothing).

| Source | Count | Purpose |
|--------|-------|---------|
| Already collected | 50 | Initial dev |
| Teammates contribute | 30–40 | Store variety |
| Targeted gap collection | 30–40 | Missing types |
| **Synthetic augmentation** | **1,000s** | Edge cases, messy OCR robustness |

**Synthetic data is a primary source, not an afterthought.** Generate receipts
with known ground-truth JSON, render them, then inject *Surya-like* noise
(character confusions observed in real Surya outputs, line drops, column jitter)
to produce thousands of (noisy text → JSON) pairs cheaply. This is the biggest
robustness lever for Option B.

---

## Implementation Plan (realistic: 6–8 weeks, not 4)

### Phase 0 — OCR locked: Surya ✅ (done)

### Phase 1 — Data Pipeline (Week 1–2)

1. Batch-run all receipts through Surya; persist `{raw_text, lines[+bbox]}`.
2. Offline LLM pre-annotation → JSON, then human-verify all.
3. Build the synthetic generator (ground-truth → render → Surya-like noise).
4. Freeze an 80/20 train/test split; lock the eval harness above.

### Phase 2 — Layout Rule Parser (Week 2–4)

1. Implement bbox column clustering (price col vs. description col).
2. Item↔price pairing by y-band; total/shop/date detection by region.
3. Exclusion filtering for VAT/discount/footer.
4. Evaluate on the test split; record per-store-type + clean/messy F1.

### Phase 3 — Fine-Tune ByT5-small (Week 4–6)

**3.0 — Overfit-test GATE (do this first, ~1 day, before any full run).**
Fine-tune base `google/byt5-small` on only ~50 real pairs and confirm it can
*memorize them* (near-100% on the training set itself). This collapses "will
fine-tuning work?" from a 6-week unknown into a 1-day signal:

- **Cannot overfit 50** → something is structurally broken (sequence length,
  label format, learning rate). **Stop and fix before scaling — do not proceed
  to 3.1.**
- **Can overfit 50** → the model has the capacity; the remaining problem is
  data realism/volume, which is tractable. Proceed.

This gate is mandatory. It is the cheapest insurance in the plan — discovering a
structural failure in week 5 instead of day 1 is the main avoidable disaster.

1. Format real + synthetic pairs as ByT5 input→JSON.
2. Train on Colab/Mac; evaluate on the held-out split.
3. Compare A vs. B vs. C on identical metrics (per-store-type + clean/messy).

### Phase 4 — Integrate into MyCents (Week 6–8)

1. Wire Surya → rule parser → ByT5 fallback → Σ-price post-check.
2. Replace the Gemini/Groq calls in the live extraction path; keep that code as
   the offline labeling oracle (do not delete).
3. User-confirmation UI before save; feed corrections back as new labels.

---

## Local Dev Setup

- **Machine:** MacBook Air M4, 16GB RAM, 256GB.
- **Dev-only LLM prototyping:** Ollama + a small model is fine for experiments;
  must not be in the production path.
- **Production:** layout rule parser + ByT5-small — CPU-only, no GPU, no API,
  runs on a cheap VPS (size the disk for the ~1.5GB model).

---

## Open Questions (reduced)

- spaCy NER as a secondary signal on the description column — worth the
  dependency, or do bbox rules + ByT5 already cover it?
- Exact synthetic-noise model: which Surya error patterns to simulate, sampled
  from real Phase-1 outputs.
- Annotation schema details for bbox-aware gold (store char-level spans?).
- Teammate availability for receipt contribution and verification load.

---

## Decisions Locked In

- OCR engine: **Surya** (license caveat documented; revisit only above $2M)
- Parser is **layout/bbox-aware**, not flat-text regex
- Fallback model: **ByT5-small** (not T5-small — Thai vocab)
- Labels: **LLM offline pre-annotation, human-verified** (not pure manual)
- Synthetic data: **primary source, thousands of pairs**
- Eval: **field-level precision/recall**, per-store-type + clean/messy
- Timeline: **6–8 weeks**
- Existing Groq/Gemini code: **kept as offline oracle, removed from prod path**
- **Overfit-test gate (Phase 3.0) is mandatory** before any full training run —
  no scaling until base ByT5 memorizes 50 pairs
- Success is judged on the **hybrid system**, not on ByT5 replacing the LLM
  alone (see Confidence Assessment)
