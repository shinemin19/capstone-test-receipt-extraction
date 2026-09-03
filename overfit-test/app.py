"""Standalone annotation backend (PLAN §4). Separate process from
../backend/main.py — runs on port 8001.

    cd overfit-test && .venv/bin/uvicorn app:app --port 8001 --reload

Endpoints:
  POST /preannotate?provider=groq  multipart file → Surya+oracle, persists an
                                   UNVERIFIED row, returns suggested_gold
  POST /save                       finalize a VERIFIED pair (422 on bad gold)
  GET  /dataset                    manifest rows + summary
  POST /batch-preannotate          walk source dir in a background thread
  GET  /                           serves web/index.html
"""
import base64
import os
import threading

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import dataset_store as ds
from ocr import run_ocr
from oracle import annotate

app = FastAPI(title="MyCents overfit-test annotation backend")

HERE = os.path.dirname(__file__)
WEB_DIR = os.path.join(HERE, "web")
TMP_DIR = os.path.join(HERE, ".tmp")
os.makedirs(TMP_DIR, exist_ok=True)

_batch_state = {"running": False, "done": 0, "total": 0, "current": "", "log": []}


@app.get("/")
def index():
    return FileResponse(os.path.join(WEB_DIR, "index.html"))


@app.post("/preannotate")
async def preannotate(provider: str = "groq", file: UploadFile = File(...)):
    raw = await file.read()
    ext = os.path.splitext(file.filename or "")[1].lower() or ".jpg"
    rid = ds.compute_id(raw)

    tmp_path = os.path.join(TMP_DIR, rid + ext)
    with open(tmp_path, "wb") as f:
        f.write(raw)
    try:
        surya = run_ocr(tmp_path)
    finally:
        os.remove(tmp_path)

    oracle_raw = annotate(surya["text"], provider=provider)
    suggested = ds.coerce_to_gold(oracle_raw)

    ds.store_pending(raw, ext, surya, oracle_raw, suggested)

    return {
        "id": rid,
        "surya": surya,
        "oracle_raw": oracle_raw,
        "suggested_gold": suggested,
        "image_b64": "data:image/{};base64,{}".format(
            "jpeg" if ext in (".jpg", ".jpeg") else ext.lstrip("."),
            base64.b64encode(raw).decode(),
        ),
    }


class SaveBody(BaseModel):
    id: str
    gold: dict
    meta: dict = {}
    image: str | None = None  # optional data-URL; usually already stored
    surya: dict | None = None
    oracle_raw: dict | None = None


@app.post("/save")
def save(body: SaveBody):
    img_bytes = None
    if body.image:
        b64 = body.image.split(",", 1)[-1]
        img_bytes = base64.b64decode(b64)
    try:
        row = ds.save_pair(
            body.id, body.gold, body.meta,
            image_bytes=img_bytes, surya=body.surya,
            oracle_raw=body.oracle_raw,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"errors": e.args[0]})
    return {"ok": True, "row": row}


@app.get("/dataset")
def dataset():
    out = ds.list_dataset()
    out["batch"] = _batch_state
    return out


@app.get("/item/{rid}")
def item(rid: str):
    """Load a stored (verified or not) row for the verification UI."""
    import json
    row = ds.get_row(rid)
    if not row:
        raise HTTPException(404, "unknown id")
    sp = os.path.join(ds.SURYA_DIR, rid + ".json")
    gp = os.path.join(ds.GOLD_DIR, rid + ".json")
    op = os.path.join(ds.ORACLE_DIR, rid + ".json")
    surya = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    gold = json.load(open(gp, encoding="utf-8")) if os.path.exists(gp) else {}
    oracle_raw = json.load(open(op, encoding="utf-8")) if os.path.exists(op) else {}
    return {"row": row, "surya": surya, "gold": gold, "oracle_raw": oracle_raw}


class BatchBody(BaseModel):
    provider: str = "groq"
    source_dir: str = "../mycents-data/ocr_test/receipts"


def _run_batch(provider: str, source_dir: str):
    src = source_dir if os.path.isabs(source_dir) else os.path.join(HERE, source_dir)
    exts = {".jpg", ".jpeg", ".png", ".webp"}
    files = sorted(
        os.path.join(src, fn) for fn in os.listdir(src)
        if os.path.splitext(fn)[1].lower() in exts
    )
    _batch_state.update(running=True, done=0, total=len(files), log=[])
    try:
        for path in files:
            with open(path, "rb") as f:
                raw = f.read()
            rid = ds.compute_id(raw)
            _batch_state["current"] = os.path.basename(path)
            existing = ds.get_row(rid)
            if existing:  # idempotent: skip already-processed ids
                _batch_state["done"] += 1
                _batch_state["log"].append(f"skip {rid} (exists)")
                continue
            ext = os.path.splitext(path)[1].lower()
            try:
                surya = run_ocr(path)
                oracle_raw = annotate(surya["text"], provider=provider)
                suggested = ds.coerce_to_gold(oracle_raw)
                ds.store_pending(raw, ext, surya, oracle_raw, suggested)
                _batch_state["log"].append(f"ok   {rid} {os.path.basename(path)}")
            except Exception as e:  # noqa: BLE001 — keep grinding the corpus
                _batch_state["log"].append(f"FAIL {os.path.basename(path)}: {e}")
            _batch_state["done"] += 1
    finally:
        _batch_state.update(running=False, current="")


@app.post("/batch-preannotate")
def batch_preannotate(body: BatchBody):
    if _batch_state["running"]:
        raise HTTPException(409, "batch already running")
    t = threading.Thread(
        target=_run_batch, args=(body.provider, body.source_dir), daemon=True
    )
    t.start()
    return {"started": True, "source_dir": body.source_dir, "provider": body.provider}


app.mount("/dataset-files", StaticFiles(directory=ds.DATASET_DIR), name="dataset-files")
