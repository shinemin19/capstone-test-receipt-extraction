"""THE GATE (PLAN §7). Fine-tune google/byt5-small on 50 verified pairs and
prove it can MEMORIZE them (no held-out set — memorization is the point).

A clean PASS converts "will fine-tuning work?" from a 6-week unknown into a
1-day signal. FAIL/PARTIAL → do NOT proceed to Phase 3.1; debug per §7.

Runs on Colab T4 OR Mac MPS — training only, fully API-free.

    cd overfit-test && .venv/bin/python scripts/overfit_test.py \
        --epochs 120 --lr 5e-4 --max-source 1024 --max-target 512
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import torch                                       # noqa: E402
from torch.utils.data import DataLoader, Dataset   # noqa: E402
from transformers import (AutoTokenizer,           # noqa: E402
                          AutoModelForSeq2SeqLM)
from rapidfuzz.fuzz import token_sort_ratio        # noqa: E402

import dataset_store as ds                          # noqa: E402
from dataset_store import to_gold_string            # noqa: E402  (THE SAME serializer)

MODEL = "google/byt5-small"


def device():
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def load_pairs(limit=50):
    data = ds.list_dataset()
    verified = [r for r in data["rows"] if r.get("verified")]
    # Spread across store_type, push long/messy receipts in first (§6/§7).
    verified.sort(key=lambda r: -r.get("input_bytes", 0))
    pairs = []
    for r in verified:
        sp = os.path.join(ds.SURYA_DIR, r["id"] + ".json")
        gp = os.path.join(ds.GOLD_DIR, r["id"] + ".json")
        if not (os.path.exists(sp) and os.path.exists(gp)):
            continue
        surya = json.load(open(sp, encoding="utf-8"))
        gold = json.load(open(gp, encoding="utf-8"))
        pairs.append({
            "id": r["id"],
            "input": surya.get("text", ""),
            "target": to_gold_string(gold),     # canonical, single source
            "gold": gold,
            "store_type": r.get("store_type", "other"),
        })
    return pairs[:limit]


class DS(Dataset):
    def __init__(self, pairs, tok, ms, mt):
        self.p, self.tok, self.ms, self.mt = pairs, tok, ms, mt

    def __len__(self):
        return len(self.p)

    def __getitem__(self, i):
        x = self.tok(self.p[i]["input"], max_length=self.ms,
                     truncation=True, padding="max_length",
                     return_tensors="pt")
        y = self.tok(self.p[i]["target"], max_length=self.mt,
                     truncation=True, padding="max_length",
                     return_tensors="pt")
        labels = y.input_ids.squeeze(0)
        labels[labels == self.tok.pad_token_id] = -100
        return {
            "input_ids": x.input_ids.squeeze(0),
            "attention_mask": x.attention_mask.squeeze(0),
            "labels": labels,
        }


def field_metrics(pred_obj, gold_obj):
    g = ds.normalize_gold(gold_obj)
    try:
        p = ds.normalize_gold(pred_obj)
    except Exception:  # noqa: BLE001
        p = {"shop_name": "", "date": "", "items": [], "total": ""}
    shop = p["shop_name"].lower() == g["shop_name"].lower()
    date = p["date"] == g["date"]
    try:
        total = abs(float(p["total"] or 0) - float(g["total"] or 0)) <= 0.01
    except ValueError:
        total = False
    matched, used = 0, set()
    for gi in g["items"]:
        for j, pi in enumerate(p["items"]):
            if j in used:
                continue
            if (token_sort_ratio(gi["name"], pi["name"]) >= 85 and
                    abs(float(gi["price"] or 0) - float(pi["price"] or 0)) <= 0.01):
                matched += 1
                used.add(j)
                break
    P = matched / len(p["items"]) if p["items"] else (1.0 if not g["items"] else 0.0)
    R = matched / len(g["items"]) if g["items"] else 1.0
    F1 = 2 * P * R / (P + R) if (P + R) else 0.0
    return {"shop": shop, "date": date, "total": total,
            "item_p": P, "item_r": R, "item_f1": F1}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=120)
    ap.add_argument("--lr", type=float, default=5e-4)
    ap.add_argument("--max-source", type=int, default=1024)
    ap.add_argument("--max-target", type=int, default=512)
    ap.add_argument("--batch", type=int, default=2)
    ap.add_argument("--grad-accum", type=int, default=2)
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--grad-checkpoint", action="store_true",
                    help="trade compute for memory (fit larger max_length on "
                         "a T4). Pure memory optimization — same loss/eval.")
    args = ap.parse_args()

    dev = device()
    pairs = load_pairs(args.limit)
    print(f"device={dev}  pairs={len(pairs)}  "
          f"max_src={args.max_source} max_tgt={args.max_target}")
    if len(pairs) < 50:
        print(f"⚠ only {len(pairs)} verified pairs (<50). GATE BLOCKED — "
              f"finish verification in the web UI first (PLAN §7 step 1).")
        if len(pairs) == 0:
            return

    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForSeq2SeqLM.from_pretrained(MODEL).to(dev)
    if args.grad_checkpoint:
        model.gradient_checkpointing_enable()
        model.config.use_cache = False   # required with checkpointing
        print("gradient checkpointing ON (memory-only; gate result unchanged)")
    loader = DataLoader(DS(pairs, tok, args.max_source, args.max_target),
                        batch_size=args.batch, shuffle=True)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr)

    model.train()
    for ep in range(1, args.epochs + 1):
        tot, opt_steps = 0.0, 0
        opt.zero_grad()
        for step, b in enumerate(loader, 1):
            b = {k: v.to(dev) for k, v in b.items()}
            loss = model(**b).loss / args.grad_accum
            loss.backward()
            tot += loss.item() * args.grad_accum
            if step % args.grad_accum == 0:
                opt.step()
                opt.zero_grad()
                opt_steps += 1
        if ep == 1 or ep % 10 == 0 or ep == args.epochs:
            print(f"epoch {ep:3d}/{args.epochs}  loss={tot/len(loader):.5f}")

    # ---- evaluate on the SAME 50 (memorization check) ----
    model.eval()
    model.config.use_cache = True   # restore KV-cache for fast generation
    exact, fm_acc = 0, []
    rows = []
    with torch.no_grad():
        for p in pairs:
            enc = tok(p["input"], max_length=args.max_source, truncation=True,
                      return_tensors="pt").to(dev)
            out = model.generate(**enc, max_length=args.max_target,
                                 num_beams=1)
            pred = tok.decode(out[0], skip_special_tokens=True)
            is_exact = pred == p["target"]
            exact += is_exact
            try:
                pj = json.loads(pred)
            except json.JSONDecodeError:
                pj = {}
            fm = field_metrics(pj, p["gold"])
            fm_acc.append(fm)
            rows.append({"id": p["id"], "store_type": p["store_type"],
                         "exact": is_exact, **fm})

    n = len(pairs)
    em = exact / n
    avg = lambda k: sum(r[k] for r in fm_acc) / n

    print("\n================= GATE RESULT =================")
    print(f"exact-string match : {exact}/{n}  = {em:.3f}")
    print(f"shop_name acc      : {avg('shop'):.3f}")
    print(f"date acc           : {avg('date'):.3f}")
    print(f"total (±0.01) acc  : {avg('total'):.3f}")
    print(f"items precision    : {avg('item_p'):.3f}")
    print(f"items recall       : {avg('item_r'):.3f}")
    print(f"items F1           : {avg('item_f1'):.3f}")

    if em >= 0.95:
        verdict = "PASS — capacity proven. Proceed to Phase 3.1 (full training)."
    elif avg("item_f1") >= 0.7:
        verdict = ("PARTIAL — under-trained or truncation. Do NOT scale. "
                   "Check §7: serializer, max_length vs §6, lr/epochs, "
                   "price-as-string. Rerun.")
    else:
        verdict = ("FAIL — STOP. Structural break. Do NOT proceed to 3.1. "
                   "Debug §7 checklist in order.")
    print("\nVERDICT:", verdict)
    print("===============================================")

    rep = os.path.join(os.path.dirname(__file__), "..", "dataset",
                       "overfit_result.json")
    json.dump({
        "n": n, "exact_match": em,
        "field": {k: avg(k) for k in
                  ("shop", "date", "total", "item_p", "item_r", "item_f1")},
        "verdict": verdict, "args": vars(args), "per_pair": rows,
    }, open(rep, "w"), ensure_ascii=False, indent=2)
    print(f"wrote {rep}\nRecord PASS/PARTIAL/FAIL + metrics in "
          f"../SESSION_PROGRESS.md (PLAN §8 step 8).")


if __name__ == "__main__":
    main()
