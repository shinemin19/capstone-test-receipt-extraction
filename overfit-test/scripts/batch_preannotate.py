"""CLI batch pre-annotation (PLAN §4, §8 step 4).

Walks the source receipt corpus, runs Surya + the offline oracle on every
NOT-yet-stored id, writes images/ + surya/ + oracle/ + a suggested gold/ and a
verified:false manifest row. Idempotent (content-addressed ids). Surya is slow
(~20s/image) — start it and let it grind; verify in the web UI meanwhile.

    cd overfit-test && .venv/bin/python scripts/batch_preannotate.py \
        --provider groq --source ../mycents-data/ocr_test/receipts
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import dataset_store as ds          # noqa: E402
from ocr import run_ocr             # noqa: E402
from oracle import annotate         # noqa: E402

EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="groq", choices=["groq", "gemini"])
    ap.add_argument("--source", default="../mycents-data/ocr_test/receipts")
    args = ap.parse_args()

    root = os.path.join(os.path.dirname(__file__), "..")
    src = args.source if os.path.isabs(args.source) else os.path.join(root, args.source)
    files = sorted(
        os.path.join(src, fn) for fn in os.listdir(src)
        if os.path.splitext(fn)[1].lower() in EXTS
    )
    print(f"{len(files)} images in {src} · oracle={args.provider}")

    ok = skip = fail = 0
    for i, path in enumerate(files, 1):
        with open(path, "rb") as f:
            raw = f.read()
        rid = ds.compute_id(raw)
        name = os.path.basename(path)
        if ds.get_row(rid):
            skip += 1
            print(f"[{i}/{len(files)}] skip {rid} {name}")
            continue
        t0 = time.time()
        try:
            surya = run_ocr(path)
            oracle_raw = annotate(surya["text"], provider=args.provider)
            suggested = ds.coerce_to_gold(oracle_raw)
            ds.store_pending(raw, os.path.splitext(path)[1].lower(),
                             surya, oracle_raw, suggested)
            ok += 1
            print(f"[{i}/{len(files)}] ok   {rid} {name} "
                  f"({time.time()-t0:.0f}s, {len(suggested['items'])} items)")
        except Exception as e:  # noqa: BLE001 — keep grinding the corpus
            fail += 1
            print(f"[{i}/{len(files)}] FAIL {name}: {e}")

    print(f"\ndone: ok={ok} skip={skip} fail={fail}")
    print("Now verify in the web UI (≥50 verified:true needed for the gate).")


if __name__ == "__main__":
    main()
