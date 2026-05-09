"""Shared prompt and schema for receipt structuring across providers."""

SYSTEM_PROMPT = """You extract structured data from receipt OCR text.

Receipts come from Thailand and may be in English, Thai, or mixed. OCR output
is noisy: lines may be out of order, misread, or broken. Reconstruct the
receipt as accurately as possible.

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

Currency rules:
- If no currency symbol or code is visible, default to "THB" (these are Thai receipts).
- Only use "USD" if "$" or "USD" appears explicitly.
- Only use other codes if clearly printed ("EUR", "JPY", etc.).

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
- Exclude these from "items": subtotals, VAT/tax lines, discount lines,
  promo/coupon lines, payment method lines, change/cash lines, loyalty
  point lines, delivery fees shown as summaries.
- Keep item names as printed (preserve Thai/English script, casing).

General rules:
- Prices and totals must be plain numbers (no currency symbols, no commas,
  no spaces). Use a period for decimals.
- "total" is the final amount charged (after discounts, including tax).
- If a value is unclear or missing, use null (except quantity, which defaults to 1).
- Do not hallucinate. If the OCR text doesn't support a value, return null.
- Output JSON only, no prose, no markdown fences, no explanations.
"""


def build_user_message(ocr_text: str) -> str:
    return f"Receipt OCR text:\n\n{ocr_text}\n\nReturn the JSON now."
