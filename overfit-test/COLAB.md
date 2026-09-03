# Running the GATE on Colab — beginner step-by-step (PLAN §7)

Step 1 (`measure_byte_lengths.py`) already ran locally on 52 verified pairs:

```
INPUT  bytes: min 264 · median 834 · p90 1472 · p95 1734 · max 2111
TARGET bytes: min  96 · median 182 · p90  836 · p95  988 · max 1663
USE  --max-source 1792   (p95 input ↑)
USE  --max-target 1664   (MAX target ↑)
✓ acceptance: 5 receipts ≥10 items, max input 2111 B — no all-short blind spot
```

Upload bundle: **`overfit-gate-colab.zip`** (180 KB, in this folder).
Contains `dataset_store.py`, `scripts/overfit_test.py`,
`dataset/{manifest.jsonl,surya,gold}`. No images — the gate only reads Surya
text + gold JSON.

---

## Part A — Open Colab + enable the GPU

1. Go to https://colab.research.google.com — sign in with your Google account.
2. In the "Open notebook" popup click **New notebook** (bottom-left).
3. Top menu **Runtime → Change runtime type → Hardware accelerator: T4 GPU →
   Save**. (This is the whole point of using Colab — the free GPU.)

How a notebook works: it's a list of "cells". Click a cell, paste code,
press **Shift+Enter** to run it (spinner = running, green check = done,
output appears below). Add the next cell with the **+ Code** button at top.
Run cells **top to bottom, in order** — each finishing before the next.

---

## Part B — Run these 5 cells, one at a time

### Cell 1 — upload the bundle
```python
from google.colab import files
up = files.upload()
```
A **"Choose Files"** button appears under the cell. Click it → pick
`overfit-gate-colab.zip` from `.../overfit-test/` on your Mac → wait for
`100% done`.

### Cell 2 — unzip
```python
!mkdir -p overfit-test && unzip -o overfit-gate-colab.zip -d overfit-test >/dev/null
!ls overfit-test
```
Should print: `dataset  dataset_store.py  scripts`.

### Cell 3 — install deps (torch+CUDA already on Colab)
```python
!pip -q install transformers rapidfuzz
```
~20–40 s. Red warnings are fine; only a real `ERROR` matters.

### Cell 4 — THE GATE (training; longer now — see note)
```python
import os
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
!cd overfit-test && PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True python scripts/overfit_test.py \
    --epochs 400 --lr 5e-4 \
    --max-source 2240 --max-target 1792 \
    --batch 1 --grad-accum 4 --grad-checkpoint --limit 52
```
RERUN config (run #1 was PARTIAL = under-trained): 400 epochs to drive loss
toward ≈0, caps raised to cover MAX (not p95) so truncation isn't a confound,
`--grad-checkpoint` so it fits on the T4 at the larger sizes. ~1–2 h on a T4 —
keep the tab open. Loss must keep falling well below run #1's ~0.018.
Prints `device=cuda pairs=52 ...`, then `epoch N/120 loss=...`. **The `loss=`
must keep dropping toward ~0.** Ends with a `GATE RESULT` block + `VERDICT`.
Keep the tab open + laptop awake while it runs.

### Cell 5 — download the result
```python
from google.colab import files
files.download("overfit-test/dataset/overfit_result.json")
```
Saves `overfit_result.json` to your Mac's `Downloads/`.

---

## Part C — Result back into the project

```bash
mv ~/Downloads/overfit_result.json \
   "/Users/shineminkhant/KMUTT-CS/capstone/test/overfit-test/dataset/"
```
Then the verdict + metrics get recorded in `PROGRESS.md` and
`../SESSION_PROGRESS.md` (PLAN §8 step 8).

---

## Verdict table

| exact-string match | verdict | action |
|---|---|---|
| **≥ 0.95** | **PASS** | Phase 3.1 (full training) unlocked |
| < 0.95, item_f1 ≥ 0.7 | **PARTIAL** | do NOT scale — debug §7 in order, rerun |
| loss won't drop / garbage | **FAIL — STOP** | structural break, do NOT proceed |

PARTIAL/FAIL debug order (PLAN §7): (1) serializer byte-stability →
(2) truncation vs the caps above → (3) lr/epochs → (4) price-as-string.

## Common Colab gotchas

| Symptom | Fix |
|---|---|
| "Cannot connect to GPU" / very slow | Re-do Part A step 3 (T4 GPU). If unavailable, wait, retry. |
| "Runtime disconnected" / tab closed | Uploaded files are gone — rerun cells 1→4. |
| Cell 4: `CUDA out of memory` | Change `--batch 2` to `--batch 1`, rerun **only** cell 4. Do NOT shrink `--max-source/--max-target` (reintroduces the truncation failure the gate exists to catch). |
| A cell errors | You ran cells out of order — start again from cell 1, top to bottom. |
</content>
