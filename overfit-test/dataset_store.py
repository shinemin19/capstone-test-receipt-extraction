"""Canonical gold serializer + dataset storage (PLAN §2, §3).

This is the SINGLE source of truth for the ByT5 training target string. The
save endpoint AND scripts/overfit_test.py both import to_gold_string() from
here — never two copies. Drift in this file is exactly the structural failure
the overfit gate exists to catch, so keep it boring and deterministic.
"""
import hashlib
import json
import os
import re
import threading
from datetime import datetime, timezone

DATASET_DIR = os.path.join(os.path.dirname(__file__), "dataset")
IMAGES_DIR = os.path.join(DATASET_DIR, "images")
SURYA_DIR = os.path.join(DATASET_DIR, "surya")
GOLD_DIR = os.path.join(DATASET_DIR, "gold")
ORACLE_DIR = os.path.join(DATASET_DIR, "oracle")
MANIFEST = os.path.join(DATASET_DIR, "manifest.jsonl")

for _d in (IMAGES_DIR, SURYA_DIR, GOLD_DIR, ORACLE_DIR):
    os.makedirs(_d, exist_ok=True)

_manifest_lock = threading.Lock()

STORE_TYPES = ("convenience", "supermarket", "restaurant", "coffee", "other")
CONDITIONS = ("clean", "faded", "long", "short", "discount", "mixed-th-en")

_PRICE_RE = re.compile(r"^\d+\.\d{2}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_WS_RE = re.compile(r"\s+")


# ---- §2 canonical serialization --------------------------------------------

def _money(v) -> str:
    """Coerce a price/total to a 2-decimal string. '' stays '' (missing total)."""
    if v is None or v == "":
        return ""
    if isinstance(v, str):
        s = v.strip().replace(",", "")
        if s == "":
            return ""
        v = float(s)
    return f"{float(v):.2f}"


def _clean_name(s) -> str:
    return _WS_RE.sub(" ", str(s or "")).strip()


def _norm_date(v) -> str:
    """ISO YYYY-MM-DD only; anything else (incl. datetime w/ time) → date part
    if parseable, else ''. Never invent a date."""
    if not v:
        return ""
    s = str(v).strip()
    if _DATE_RE.match(s):
        return s
    # Accept a leading ISO date inside an ISO datetime like 2026-05-16T10:00:00
    m = re.match(r"^(\d{4}-\d{2}-\d{2})[T ]", s)
    if m:
        return m.group(1)
    return ""


def normalize_gold(gold: dict) -> dict:
    """Apply §2 normalization rules. Idempotent. Returns a fresh dict."""
    items = []
    for it in (gold.get("items") or []):
        items.append({
            "name": _clean_name(it.get("name")),
            "price": _money(it.get("price")),
        })
    return {
        "shop_name": _clean_name(gold.get("shop_name")),
        "date": _norm_date(gold.get("date")),
        "items": items,
        "total": _money(gold.get("total")),
    }


def to_gold_string(gold: dict) -> str:
    """THE canonical target. Byte-identical for equal content.

    json.dumps(ensure_ascii=False, sort_keys=True, separators=(",",":")).
    ensure_ascii=False keeps Thai literal so byte length is honest.
    """
    return json.dumps(
        normalize_gold(gold),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _qty(v) -> int:
    """Oracle quantity → a sane positive int. Garbage/missing → 1.
    Capped at 99 so an OCR-misread price-as-quantity can't explode the row."""
    try:
        n = int(round(float(str(v).strip())))
    except (TypeError, ValueError):
        return 1
    return max(1, min(99, n))


def coerce_to_gold(oracle_raw: dict) -> dict:
    """Map the oracle's RICH schema → the narrow ByT5 gold schema (PLAN §9).

    Drops currency (eval not defined on it; kept only in oracle/).
    Quantity is NOT a gold field (PLAN §9 frozen): a qty-N line is encoded as
    N identical rows at the UNIT price, so Σ(items) reconciles with total and
    the schema stays frozen (chosen convention 2026-05-17).
    """
    src_date = oracle_raw.get("datetime") or oracle_raw.get("date") or ""
    items = []
    for it in (oracle_raw.get("items") or []):
        if not it.get("name"):
            continue
        for _ in range(_qty(it.get("quantity", 1))):
            items.append({"name": it.get("name"), "price": it.get("price")})
    return normalize_gold({
        "shop_name": oracle_raw.get("shop_name") or "",
        "date": src_date,
        "items": items,
        "total": oracle_raw.get("total"),
    })


# ---- validation (client mirrors this; PLAN §4 /save, §5 UI) ----------------

def validate_gold(gold: dict) -> list[str]:
    """Return a list of human-readable errors. Empty list == valid."""
    errs: list[str] = []
    if not isinstance(gold, dict):
        return ["gold must be a JSON object"]

    for key in ("shop_name", "date", "items", "total"):
        if key not in gold:
            errs.append(f"missing required key: {key!r}")

    if "shop_name" in gold and not isinstance(gold["shop_name"], str):
        errs.append("shop_name must be a string (use \"\" if absent)")

    if "date" in gold:
        d = gold["date"]
        if not isinstance(d, str):
            errs.append("date must be a string")
        elif d != "" and not _DATE_RE.match(d):
            errs.append(f"date must be YYYY-MM-DD or \"\" (got {d!r})")

    if "total" in gold:
        t = gold["total"]
        if not isinstance(t, str):
            errs.append("total must be a string like \"12.00\" (not a number)")
        elif t != "" and not _PRICE_RE.match(t):
            errs.append(f"total must match ^\\d+\\.\\d{{2}}$ or \"\" (got {t!r})")

    if "items" in gold:
        if not isinstance(gold["items"], list):
            errs.append("items must be a list (use [] if none, never absent)")
        else:
            for i, it in enumerate(gold["items"]):
                if not isinstance(it, dict):
                    errs.append(f"items[{i}] must be an object")
                    continue
                name = it.get("name")
                price = it.get("price")
                if not isinstance(name, str) or name.strip() == "":
                    errs.append(f"items[{i}].name must be a non-empty string")
                if not isinstance(price, str) or not _PRICE_RE.match(price or ""):
                    errs.append(
                        f"items[{i}].price must match ^\\d+\\.\\d{{2}}$ "
                        f"(got {price!r})"
                    )
    return errs


# ---- §3 storage -------------------------------------------------------------

def compute_id(image_bytes: bytes) -> str:
    return hashlib.sha1(image_bytes).hexdigest()[:12]


def _utf8_len(s: str) -> int:
    return len(s.encode("utf-8"))


def _read_manifest() -> list[dict]:
    if not os.path.exists(MANIFEST):
        return []
    rows = []
    with open(MANIFEST, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _write_manifest(rows: list[dict]) -> None:
    tmp = MANIFEST + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, MANIFEST)


def get_row(rid: str) -> dict | None:
    for r in _read_manifest():
        if r["id"] == rid:
            return r
    return None


def _upsert_row(row: dict) -> None:
    with _manifest_lock:
        rows = _read_manifest()
        for i, r in enumerate(rows):
            if r["id"] == row["id"]:
                rows[i] = {**r, **row}
                _write_manifest(rows)
                return
        rows.append(row)
        _write_manifest(rows)


def _downscale_jpeg(image_bytes: bytes, ext: str) -> tuple[bytes, str]:
    """Downscale to <=1600px long edge so dataset/ stays committable (PLAN §3)."""
    from io import BytesIO
    from PIL import Image
    img = Image.open(BytesIO(image_bytes))
    w, h = img.size
    if max(w, h) > 1600:
        scale = 1600 / max(w, h)
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    out = BytesIO()
    if ext.lower() in (".jpg", ".jpeg"):
        if img.mode != "RGB":
            img = img.convert("RGB")
        img.save(out, "JPEG", quality=85)
        return out.getvalue(), ".jpg"
    img.save(out, "PNG", optimize=True)
    return out.getvalue(), ".png"


def store_pending(image_bytes: bytes, ext: str, surya: dict,
                   oracle_raw: dict, suggested_gold: dict) -> str:
    """Persist an UNVERIFIED row (PLAN §4 /batch + the upload-then-verify flow).

    Writes images/, surya/, oracle/ and a suggested gold/ so a refresh before
    verification doesn't lose the upload. verified:false until /save.
    """
    rid = compute_id(image_bytes)
    img_small, real_ext = _downscale_jpeg(image_bytes, ext)

    with open(os.path.join(IMAGES_DIR, rid + real_ext), "wb") as f:
        f.write(img_small)
    with open(os.path.join(SURYA_DIR, rid + ".json"), "w", encoding="utf-8") as f:
        json.dump(surya, f, ensure_ascii=False, indent=2)
    with open(os.path.join(ORACLE_DIR, rid + ".json"), "w", encoding="utf-8") as f:
        json.dump(oracle_raw, f, ensure_ascii=False, indent=2)

    sg = normalize_gold(suggested_gold)
    existing = get_row(rid)
    if not (existing and existing.get("verified")):
        with open(os.path.join(GOLD_DIR, rid + ".json"), "w",
                  encoding="utf-8") as f:
            json.dump(sg, f, ensure_ascii=False, indent=2)

    row = existing or {
        "id": rid,
        "image": f"images/{rid}{real_ext}",
        "ext": real_ext,
        "store_type": "other",
        "conditions": [],
        "oracle": oracle_raw.get("provider", "unknown"),
        "verified": False,
        "input_bytes": _utf8_len(surya.get("text", "")),
        "target_bytes": _utf8_len(to_gold_string(sg)),
        "split": "train",
        "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": "",
    }
    _upsert_row(row)
    return rid


def save_pair(rid: str, gold: dict, meta: dict,
              image_bytes: bytes | None = None,
              surya: dict | None = None,
              oracle_raw: dict | None = None) -> dict:
    """Finalize a VERIFIED pair (PLAN §4 /save). Raises ValueError w/ the
    error list on validation failure (caller maps to HTTP 422)."""
    errs = validate_gold(gold)
    if errs:
        raise ValueError(errs)

    gold_n = normalize_gold(gold)

    if image_bytes is not None and not os.path.exists(
        os.path.join(IMAGES_DIR, rid + ".jpg")
    ) and not os.path.exists(os.path.join(IMAGES_DIR, rid + ".png")):
        img_small, real_ext = _downscale_jpeg(image_bytes, ".jpg")
        with open(os.path.join(IMAGES_DIR, rid + real_ext), "wb") as f:
            f.write(img_small)
    if surya is not None:
        with open(os.path.join(SURYA_DIR, rid + ".json"), "w",
                  encoding="utf-8") as f:
            json.dump(surya, f, ensure_ascii=False, indent=2)
    if oracle_raw is not None:
        with open(os.path.join(ORACLE_DIR, rid + ".json"), "w",
                  encoding="utf-8") as f:
            json.dump(oracle_raw, f, ensure_ascii=False, indent=2)

    with open(os.path.join(GOLD_DIR, rid + ".json"), "w",
              encoding="utf-8") as f:
        json.dump(gold_n, f, ensure_ascii=False, indent=2)

    surya_text = ""
    sp = os.path.join(SURYA_DIR, rid + ".json")
    if os.path.exists(sp):
        with open(sp, encoding="utf-8") as f:
            surya_text = json.load(f).get("text", "")

    existing = get_row(rid) or {}
    img_rel = existing.get("image")
    if not img_rel:
        for e in (".jpg", ".png"):
            if os.path.exists(os.path.join(IMAGES_DIR, rid + e)):
                img_rel = f"images/{rid}{e}"
                break

    store_type = meta.get("store_type", "other")
    if store_type not in STORE_TYPES:
        raise ValueError([f"store_type must be one of {STORE_TYPES}"])
    conditions = [c for c in meta.get("conditions", []) if c in CONDITIONS]

    row = {
        "id": rid,
        "image": img_rel or f"images/{rid}.jpg",
        "ext": os.path.splitext(img_rel or ".jpg")[1],
        "store_type": store_type,
        "conditions": conditions,
        "oracle": existing.get("oracle", "unknown"),
        "verified": True,
        "input_bytes": _utf8_len(surya_text),
        "target_bytes": _utf8_len(to_gold_string(gold_n)),
        "split": existing.get("split", "train"),
        "created": existing.get(
            "created",
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        ),
        "note": meta.get("note", ""),
    }
    _upsert_row(row)
    return row


def list_dataset() -> dict:
    """manifest rows + summary (PLAN §4 GET /dataset)."""
    rows = _read_manifest()
    verified = [r for r in rows if r.get("verified")]
    by_store: dict[str, int] = {}
    for r in verified:
        by_store[r.get("store_type", "other")] = (
            by_store.get(r.get("store_type", "other"), 0) + 1
        )

    def bucket(n: int) -> str:
        if n < 200:
            return "<200"
        if n < 500:
            return "200-499"
        if n < 1000:
            return "500-999"
        if n < 2000:
            return "1000-1999"
        return "2000+"

    in_buckets: dict[str, int] = {}
    for r in rows:
        b = bucket(r.get("input_bytes", 0))
        in_buckets[b] = in_buckets.get(b, 0) + 1

    return {
        "rows": rows,
        "summary": {
            "total": len(rows),
            "verified": len(verified),
            "unverified": len(rows) - len(verified),
            "by_store_type": by_store,
            "input_byte_buckets": in_buckets,
            "gate_ready": len(verified) >= 50,
        },
    }
