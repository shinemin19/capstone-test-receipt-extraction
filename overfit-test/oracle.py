"""Offline LLM labeling oracle (PLAN §0, §4, §9).

Copied/adapted from ../backend/extractor_gemini.py + extractor_groq.py +
extractor_prompt.py. Used OFFLINE, ONCE, as a pre-annotation tool only — never
in any production path. Returns the raw RICH schema the live extractors emit
(shop_name/datetime/items[name,price,quantity]/total/currency); the narrowing
to the ByT5 gold schema happens in dataset_store.coerce_to_gold().

Primary oracle = groq-llama-3.3-70b (PLAN §9; this is the distillation ceiling,
Risk #4 — use the best). gemini-2.5-flash also available via provider=gemini.
"""
import json
import os
import time

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# ---- shared prompt (adapted from ../backend/extractor_prompt.py) ------------

SYSTEM_PROMPT = """You extract structured data from receipt OCR text.

Receipts come from Thailand and may be in English, Thai, or mixed. OCR output
is noisy: lines may be out of order, misread, or broken. Reconstruct the
receipt as accurately as possible AND correct obvious OCR errors.

Return ONLY a JSON object with this exact schema:
{
  "shop_name": string | null,
  "datetime": string | null,   // ISO 8601 (YYYY-MM-DDTHH:MM:SS) if possible, else raw string
  "items": [
    { "name": string, "price": number, "quantity": number }
  ],
  "total": number | null,
  "currency": string | null    // 3-letter code, e.g. "THB", "USD"
}

Currency rules (STRICT — Thai receipts):
- ALWAYS default to "THB" unless the receipt explicitly shows a different
  currency symbol or 3-letter code. THB is correct even when no currency
  symbol is printed at all (most Thai receipts omit it entirely).
- Do NOT use "USD" just because prices are written in plain numbers like
  "108.00" or "฿113". Plain numbers on a Thai receipt are baht, not dollars.
- Only use "USD" if the literal characters "$" or "USD" appear in the text.
- Only use other codes ("EUR", "JPY", etc.) if clearly printed.

OCR error correction (IMPORTANT — Thai receipts are often misread):
- Thai OCR commonly garbles consonants and vowel marks. When you can clearly
  identify the intended word from context (shop type, common Thai products,
  receipt structure), correct it in the "name" field.
- Common 7-Eleven / supermarket / pharmacy items have predictable Thai names.
  Examples of corrections you should make:
    "กล้วยพลมทลง"          → "กล้วยหอมทอง"           (golden banana)
    "คลับแชนด์วิช ทูน่าหลั" → "คลับแซนด์วิช ทูน่า"     (tuna club sandwich)
    "อลดสุทธิ์"              → "ยอดสุทธิ" (this is a TOTAL line — exclude from items)
    "ส่วนอด"                 → "ส่วนลด" (this is a DISCOUNT line — exclude)
- If a line is too garbled to identify with confidence, keep the original
  text as-is rather than guessing. Do NOT invent items.
- Apply the same correction logic to English item names ("Bg Mac" → "Big Mac").
- shop_name should also be cleaned up if recognizable
  ("7-El€ven" / "7-Eleven" / "เซเว่น" → "7-Eleven").

Item rules (IMPORTANT — read carefully):
- "quantity" is REQUIRED. If not stated on the receipt, use 1. Never use null.
- "price" is the UNIT PRICE for ONE unit of that item (not the line total).
- Buy-1-Get-1 / promotional free items: Thai receipts often print the same
  product name twice (once paid, once free, the second with price 0 or
  marked "FREE" / "แถม" / "ฟรี"). Consolidate these into ONE item with
  quantity = 2, price = the paid unit price. Do NOT create a duplicate
  zero-price item.
- If the same item name appears on multiple lines with the same price,
  merge them: sum the quantities, keep the unit price.
- EXCLUDE these from "items" (they are not products):
    * subtotals, VAT/tax lines, service charges
    * discount / promo / coupon lines (Thai: ส่วนลด, แลกแต้ม, แถม-as-summary)
    * the final total (Thai: ยอดสุทธิ, รวมทั้งสิ้น, ยอดรวม, สุทธิ)
    * item-count summaries ("6 ชิ้น", "Total items: N")
    * payment method (cash/credit/QR), change, cashback
    * loyalty point earnings, delivery fees as summaries
- Keep item names in the original script (Thai / English), but you MAY fix
  obvious OCR character errors per the rules above.

General rules:
- Prices and totals must be plain numbers (no currency symbols, no commas,
  no spaces). Use a period for decimals.
- "total" is the final amount charged (after discounts, including tax).
- If a value is unclear or missing, use null (except quantity, which defaults to 1).
- Do not hallucinate items that aren't on the receipt. Correcting a garbled
  Thai word into a known product is allowed; inventing a new product is not.
- Output JSON only, no prose, no markdown fences, no explanations.
"""


def build_user_message(ocr_text: str) -> str:
    return f"Receipt OCR text:\n\n{ocr_text}\n\nReturn the JSON now."


# ---- providers --------------------------------------------------------------

_gemini_model = None
_groq_client = None

GROQ_MODEL = "llama-3.3-70b-versatile"
GROQ_LABEL = "groq-llama-3.3-70b"
GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_LABEL = "gemini-2.5-flash"


def _gemini(ocr_text: str) -> dict:
    global _gemini_model
    import google.generativeai as genai
    if _gemini_model is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY not set in overfit-test/.env")
        genai.configure(api_key=api_key)
        _gemini_model = genai.GenerativeModel(
            GEMINI_MODEL,
            system_instruction=SYSTEM_PROMPT,
            generation_config={
                "response_mime_type": "application/json",
                "temperature": 0.1,
            },
        )
    start = time.time()
    resp = _gemini_model.generate_content(build_user_message(ocr_text))
    return _parse(resp.text, GEMINI_LABEL, start)


def _groq(ocr_text: str) -> dict:
    global _groq_client
    from groq import Groq
    if _groq_client is None:
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY not set in overfit-test/.env")
        _groq_client = Groq(api_key=api_key)
    start = time.time()
    resp = _groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_message(ocr_text)},
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )
    return _parse(resp.choices[0].message.content, GROQ_LABEL, start)


def _parse(raw: str, provider: str, start: float) -> dict:
    elapsed_ms = round((time.time() - start) * 1000)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return {
            "error": f"Failed to parse JSON: {e}",
            "raw": raw,
            "provider": provider,
            "processing_time_ms": elapsed_ms,
        }
    return {"provider": provider, "processing_time_ms": elapsed_ms, **data}


def annotate(ocr_text: str, provider: str = "groq") -> dict:
    """Run the offline oracle. provider ∈ {'groq','gemini'}. Returns raw rich JSON."""
    if provider == "gemini":
        return _gemini(ocr_text)
    if provider == "groq":
        return _groq(ocr_text)
    raise ValueError(f"unknown provider {provider!r} (use 'groq' or 'gemini')")
