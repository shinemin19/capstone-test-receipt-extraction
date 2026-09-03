"""Risk #2 — UTF-8 byte distribution → pick max_length (PLAN §6).

Thai = 3 bytes/char in UTF-8; ByT5 is byte-level. Capping max_length too low
truncates exactly the long 10+-item receipts we care about. Run this BEFORE
the gate to choose max_source_length / max_target_length, and to confirm the
50 gate pairs actually include long receipts.

    cd overfit-test && .venv/bin/python scripts/measure_byte_lengths.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import dataset_store as ds                       # noqa: E402
from dataset_store import to_gold_string         # noqa: E402  (the SAME serializer)


def stats(xs):
    xs = sorted(xs)
    n = len(xs)
    if n == 0:
        return None
    pick = lambda p: xs[min(n - 1, int(p * n))]
    return {
        "n": n, "min": xs[0], "median": pick(0.5),
        "p90": pick(0.9), "p95": pick(0.95), "max": xs[-1],
    }


def histogram(xs, width=50):
    if not xs:
        return
    lo, hi = min(xs), max(xs)
    bins = [0] * 10
    span = max(1, hi - lo)
    for x in xs:
        bins[min(9, int((x - lo) / span * 10))] += 1
    mx = max(bins) or 1
    for i, c in enumerate(bins):
        a = lo + i * span // 10
        print(f"  {a:6d}+ | {'█' * int(c / mx * width):<{width}} {c}")


def main():
    data = ds.list_dataset()
    verified = [r for r in data["rows"] if r.get("verified")]
    print(f"verified pairs: {len(verified)}")

    in_bytes, tgt_bytes, long_items = [], [], 0
    for r in verified:
        sp = os.path.join(ds.SURYA_DIR, r["id"] + ".json")
        gp = os.path.join(ds.GOLD_DIR, r["id"] + ".json")
        if not (os.path.exists(sp) and os.path.exists(gp)):
            continue
        surya = json.load(open(sp, encoding="utf-8"))
        gold = json.load(open(gp, encoding="utf-8"))
        in_bytes.append(len(surya.get("text", "").encode("utf-8")))
        tgt_bytes.append(len(to_gold_string(gold).encode("utf-8")))
        if len(gold.get("items", [])) >= 10:
            long_items += 1

    si, st = stats(in_bytes), stats(tgt_bytes)
    print("\n== INPUT bytes (surya text) =="); print(si)
    histogram(in_bytes)
    print("\n== TARGET bytes (to_gold_string) =="); print(st)
    histogram(tgt_bytes)

    if si and st:
        src_cap = (si["p95"] + 64) // 64 * 64
        tgt_cap = (st["max"] + 64) // 64 * 64
        print(f"\nRECOMMEND  max_source_length ≈ {src_cap}  (p95 input ↑)")
        print(f"RECOMMEND  max_target_length ≈ {tgt_cap}  (MAX target ↑)")
        print(f"\nLong receipts (≥10 items) among verified: {long_items}")
        if long_items < 1:
            print("⚠ ACCEPTANCE FAIL: include ≥1 receipt with 10+ items in the "
                  "50 (all-short hides truncation — PLAN §6).")
        else:
            print("✓ acceptance: long/p90+ receipts present.")


if __name__ == "__main__":
    main()
