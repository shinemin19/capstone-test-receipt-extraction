"""Receipt structuring via Gemini 1.5 Flash (free tier)."""
import json
import os
import time

import google.generativeai as genai

from extractor_prompt import SYSTEM_PROMPT, build_user_message

_MODEL_NAME = "gemini-2.5-flash"
_model = None


def _get_model():
    global _model
    if _model is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY env var not set")
        genai.configure(api_key=api_key)
        _model = genai.GenerativeModel(
            _MODEL_NAME,
            system_instruction=SYSTEM_PROMPT,
            generation_config={
                "response_mime_type": "application/json",
                "temperature": 0.1,
            },
        )
    return _model


def extract(ocr_text: str) -> dict:
    start = time.time()
    model = _get_model()
    response = model.generate_content(build_user_message(ocr_text))
    elapsed_ms = round((time.time() - start) * 1000)

    raw = response.text
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return {
            "error": f"Failed to parse JSON: {e}",
            "raw": raw,
            "provider": "gemini-2.5-flash",
            "processing_time_ms": elapsed_ms,
        }

    return {
        "provider": "gemini-2.5-flash",
        "processing_time_ms": elapsed_ms,
        **data,
    }
