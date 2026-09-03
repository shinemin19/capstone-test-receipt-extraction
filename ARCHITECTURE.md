# MyCents — System Architecture

> Reference for the capstone architecture diagram. Created 2026-05-17.
> Source of truth for the pipeline shape; ML feasibility status tracked in
> `SESSION_PROGRESS.md` and `overfit-test/PROGRESS.md`.

---

## 1. End-to-end pipeline (top level)

```
┌──────────┐   ┌───────────────┐   ┌──────────┐   ┌──────────────┐   ┌───────────────┐   ┌─────────────┐
│  Receipt │──▶│  Image        │──▶│  Surya   │──▶│  Extraction  │──▶│ Categorization│──▶│ User review │
│  image   │   │  preprocess   │   │  OCR     │   │  (structured │   │  pipeline     │   │  + storage  │
│ (camera/ │   │  (normalize)  │   │          │   │   receipt)   │   │  (6 steps)    │   │             │
│  upload) │   └───────────────┘   └──────────┘   └──────────────┘   └───────────────┘   └─────────────┘
└──────────┘
```

Each stage below expands. The diagram you draw for the capstone should keep
these five stages as the spine.

---

## 2. Image preprocessing (normalization)

Receipts arrive as phone photos: rotated 90°/180°, tilted a few degrees, or
perspective-skewed (photographed at an angle). Fed raw, this degrades OCR and
**breaks the bbox/layout parser's column geometry entirely** (Receipt Parsing
Plan Risk #3). A frozen `preprocess` module normalizes the image first.

```
                 ┌──────────────────────────────┐
receipt image ──▶│ preprocess  (frozen module)  │──▶ Surya OCR
                 │  1. EXIF orientation transpose│
                 │  2. deskew (in-plane tilt)    │
                 │  3. perspective de-warp [P2]  │
                 └──────────────────────────────┘
                   ▲ identical module + params ▲
          ┌────────┴────────┐        ┌──────────┴──────────┐
          │ dataset-build   │        │ production inference │
          │ path (labeling) │        │ path                 │
          └─────────────────┘        └──────────────────────┘
```

**Consistency constraint (the key architectural point):** the *same*
preprocessing runs at dataset-build time and at inference. If gold is built
from straightened images but production feeds raw skewed ones (or vice-versa),
the model/parser sees a distribution it was never trained on — a silent
accuracy sink and exactly the train/serve drift the overfit gate cannot catch.

| Tier | Technique | Cost / risk | When |
|---|---|---|---|
| 1 | EXIF orientation transpose (`PIL.ImageOps.exif_transpose`) | trivial, near-zero risk | now / Phase 1 |
| 2 | Deskew small in-plane rotation (Hough / projection-profile, OpenCV, CPU) | low | Phase 1, before full training |
| 3 | Perspective de-warp (detect receipt quad → 4-point `warpPerspective`) | heavier, needs tuning | Phase 2 |

Tier 3 is **mandatory only for the layout-parser path** (Option A, §4) — its
column/y-band geometry collapses under skew. The ByT5 path (Option B) is
byte-robust and Surya tolerates mild skew, so tiers 1–2 suffice there.

> Implementation note (not an architecture concern): deskew/perspective change
> Surya's text + bbox, so adding them invalidates already-verified gold pairs
> until re-OCR'd. Sequenced as a deliberate dataset version bump **before
> Phase 3.1 full training**, never interleaved with the overfit gate.

---

## 3. OCR — Surya

- Surya `FoundationPredictor` / `DetectionPredictor` / `RecognitionPredictor`.
- Output per receipt: full `text` **plus** `lines[{bbox, confidence}]`.
- `bbox` is retained for the future layout parser; the ByT5 target uses flat
  `text` only.
- Frozen copy discipline: the OCR shape must not move once the dataset is built
  (`overfit-test/ocr.py` is a pinned `surya-ocr==0.17.1` copy of the backend's).

---

## 4. Extraction — Surya text → structured receipt

Converts OCR output into the narrow schema:

```json
{ "shop_name": "string", "date": "YYYY-MM-DD",
  "items": [{ "name": "string", "price": "0.00" }], "total": "0.00" }
```

Two designed paths, with a documented fallback so the project never bets
entirely on one:

```
                         ┌───────────────────────────────┐
   Surya text  ─────────▶│ Option B: ByT5 seq2seq        │──┐
   (flat)                │  (fine-tuned text→JSON)       │  │
                         └───────────────────────────────┘  │
                                                             ├──▶ structured receipt
   Surya lines[bbox] ───▶┌───────────────────────────────┐  │
                         │ Option A: layout/bbox rule    │──┘
                         │  parser (column + y-band)     │   (fallback / Phase 2)
                         └───────────────────────────────┘
```

### Feasibility gate (methodology, not a runtime box)

Before scaling ByT5, an **overfit test** (Phase 3.0) fine-tunes
`google/byt5-small` on 50+ human-verified pairs and checks it can memorize
them (exact-string ≥ 0.95). This is a cheap go/no-go that converts a 6-week
unknown into a 1-day signal; on FAIL/PARTIAL the project leans on the Option A
fallback. **Draw this as a checkpoint annotation on the methodology, not as a
component in the runtime data flow.** Current status: run #1 = PARTIAL
(under-trained), rerun configured — see `SESSION_PROGRESS.md`.

---

## 5. Categorization pipeline (6 sequential steps)

Structured receipt items → expense categories. Sequential; first confident hit
wins.

```
item ─▶ 1. Product DB exact match            (95%)
        2. Fuzzy match / typo correction     (80%)
        3. Brand DB lookup                    (80%)
        4. Keyword match            (≥70% threshold)
        5. ML classifier (RandomForest)  (≥70% thr.)
        6. User review (manual fallback)  ──▶ saved → becomes a Step-1
                                              exact match next time
                                              (the learning loop)
```

Categories: Food & Dining, Groceries, Transport, Shopping, Health & Wellness,
Bills & Utilities, Entertainment, Education.

Step 6 feedback writes to the Product DB, closing a learning loop: a manual
pick today is an automatic exact match tomorrow.

---

## 6. Storage & components

| Concern | Technology |
|---|---|
| Mobile client | Flutter (Dart) |
| Backend API | Python FastAPI |
| Product / Brand / Keyword DBs | MongoDB |
| Users / Expenses | Firebase Firestore |
| OCR | Surya |
| Extraction | ByT5 (Option B) / bbox rule parser (Option A fallback) |
| ML categorizer | scikit-learn RandomForest |
| RAG (categorizer assist) | LangChain + Gemini |

---

## 7. Two data-flow paths (put this on the diagram)

The architecture's defining property: the **labeling/training path** and the
**production path** share the same preprocessing + OCR, so the model is always
served the distribution it was trained on.

```
 OFFLINE  (build the dataset, once)        ONLINE  (production, every receipt)
 ───────────────────────────────────        ──────────────────────────────────
 images ─▶ preprocess ─▶ Surya ─▶ oracle    photo ─▶ preprocess ─▶ Surya ─▶ ByT5
            (same)        (same)   LLM                  (same)       (same)   ▼
                            ▼      label                              structured
                       human-verified gold                            receipt ─▶ categorize
                            ▼                                                    ─▶ user review
                       ByT5 fine-tune (gated by overfit test)
```

The oracle LLM appears **only** on the offline path, used once as a labeling
tool — it never ships to production.
```
</content>
