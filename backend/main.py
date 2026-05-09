import tempfile
import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, File, UploadFile, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware

from ocr import run_ocr as surya_ocr
from ocr_easyocr import run_ocr as easyocr_ocr
from ocr_rapidocr import run_ocr as rapidocr_ocr
from extractor_gemini import extract as extract_gemini
from extractor_groq import (
    extract as extract_groq,
    extract_8b as extract_groq_8b,
    extract_qwen3_32b,
    extract_llama4_scout,
    extract_gpt_oss_120b,
)

app = FastAPI(title="MyCents OCR API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

_engines = {
    "surya": surya_ocr,
    "easyocr": easyocr_ocr,
    "rapidocr": rapidocr_ocr,
}

_extractors = {
    "gemini": extract_gemini,
    "groq": extract_groq,
    "groq-8b": extract_groq_8b,
    "groq-qwen3-32b": extract_qwen3_32b,
    "groq-llama4-scout": extract_llama4_scout,
    "groq-gpt-oss-120b": extract_gpt_oss_120b,
}


async def _save_upload(file: UploadFile) -> str:
    if file.content_type and not file.content_type.startswith("image/"):
        raise HTTPException(400, "File must be an image")

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(400, "File too large (max 10 MB)")

    suffix = os.path.splitext(file.filename or "img.png")[1]
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(contents)
        return tmp.name


@app.post("/api/ocr/{engine}")
async def ocr_endpoint(
    engine: str,
    file: UploadFile = File(...),
):
    if engine not in _engines:
        raise HTTPException(400, f"Unknown engine: {engine}. Use: {list(_engines.keys())}")

    tmp_path = await _save_upload(file)
    try:
        result = _engines[engine](tmp_path)
    except Exception as e:
        raise HTTPException(500, f"OCR failed: {e}")
    finally:
        os.unlink(tmp_path)

    return {
        "filename": file.filename,
        "engine": engine,
        **result,
    }


@app.post("/api/extract/{provider}")
async def extract_endpoint(provider: str, payload: dict = Body(...)):
    if provider not in _extractors:
        raise HTTPException(400, f"Unknown provider: {provider}. Use: {list(_extractors.keys())}")
    text = payload.get("text", "")
    if not text.strip():
        raise HTTPException(400, "Body must include non-empty 'text'")
    try:
        return _extractors[provider](text)
    except Exception as e:
        raise HTTPException(500, f"Extraction failed: {e}")


@app.post("/api/pipeline/{engine}/{provider}")
async def pipeline_endpoint(
    engine: str,
    provider: str,
    file: UploadFile = File(...),
):
    """Run OCR then structure the text with an SLM provider in one call."""
    if engine not in _engines:
        raise HTTPException(400, f"Unknown engine: {engine}. Use: {list(_engines.keys())}")
    if provider not in _extractors:
        raise HTTPException(400, f"Unknown provider: {provider}. Use: {list(_extractors.keys())}")

    tmp_path = await _save_upload(file)
    try:
        ocr_result = _engines[engine](tmp_path)
    except Exception as e:
        os.unlink(tmp_path)
        raise HTTPException(500, f"OCR failed: {e}")
    os.unlink(tmp_path)

    try:
        extracted = _extractors[provider](ocr_result["text"])
    except Exception as e:
        raise HTTPException(500, f"Extraction failed: {e}")

    return {
        "filename": file.filename,
        "engine": engine,
        "ocr_time_ms": ocr_result.get("processing_time_ms"),
        "ocr_text": ocr_result["text"],
        "extracted": extracted,
    }
