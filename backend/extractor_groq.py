"""Receipt structuring via Groq (free tier) — supports multiple Llama models."""
import json
import os
import time

from groq import Groq

from extractor_prompt import SYSTEM_PROMPT, build_user_message

_client = None


def _get_client():
    global _client
    if _client is None:
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY env var not set")
        _client = Groq(api_key=api_key)
    return _client


def _extract(ocr_text: str, model_name: str, provider_label: str) -> dict:
    start = time.time()
    client = _get_client()
    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_message(ocr_text)},
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )
    elapsed_ms = round((time.time() - start) * 1000)

    raw = response.choices[0].message.content
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return {
            "error": f"Failed to parse JSON: {e}",
            "raw": raw,
            "provider": provider_label,
            "processing_time_ms": elapsed_ms,
        }

    return {
        "provider": provider_label,
        "processing_time_ms": elapsed_ms,
        **data,
    }


def extract(ocr_text: str) -> dict:
    return _extract(ocr_text, "llama-3.3-70b-versatile", "groq-llama-3.3-70b")


def extract_8b(ocr_text: str) -> dict:
    return _extract(ocr_text, "llama-3.1-8b-instant", "groq-llama-3.1-8b-instant")


def extract_qwen3_32b(ocr_text: str) -> dict:
    return _extract(ocr_text, "qwen/qwen3-32b", "groq-qwen3-32b")


def extract_llama4_scout(ocr_text: str) -> dict:
    return _extract(
        ocr_text,
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "groq-llama-4-scout-17b",
    )


def extract_gpt_oss_120b(ocr_text: str) -> dict:
    return _extract(ocr_text, "openai/gpt-oss-120b", "groq-gpt-oss-120b")
