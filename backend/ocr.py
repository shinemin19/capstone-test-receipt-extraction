from PIL import Image
from surya.foundation import FoundationPredictor
from surya.recognition import RecognitionPredictor
from surya.detection import DetectionPredictor
import time

# Load models once at import time — kept alive for the server's lifetime
_foundation = FoundationPredictor()
_detector = DetectionPredictor()
_recognizer = RecognitionPredictor(_foundation)


def run_ocr(image_path: str, lang: str = "eng+tha") -> dict:
    """Run Surya OCR on a receipt image."""
    start = time.time()

    image = Image.open(image_path)

    # Downscale large images — doesn't hurt accuracy, saves a bit of time
    w, h = image.size
    max_dim = 2000
    if max(w, h) > max_dim:
        scale = max_dim / max(w, h)
        image = image.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

    preds = _recognizer([image], det_predictor=_detector)

    # Build structured output
    lines = []
    for text_line in preds[0].text_lines:
        text = text_line.text.strip()
        # Skip empty lines and Surya artifacts (CJK hallucinations on separator lines)
        if not text:
            continue
        # Filter out lines that are mostly non-Latin/Thai noise
        if _is_noise(text):
            continue
        lines.append({
            "text": text,
            "confidence": round(text_line.confidence, 3),
            "bbox": text_line.bbox,
        })

    full_text = "\n".join(line["text"] for line in lines)
    elapsed_ms = round((time.time() - start) * 1000)

    return {
        "text": full_text,
        "lines": lines,
        "line_count": len(lines),
        "processing_time_ms": elapsed_ms,
    }


def _is_noise(text: str) -> bool:
    """Filter out CJK/symbol hallucinations Surya produces on decorative lines."""
    if len(text) < 2:
        return False
    # Count characters that are Latin, Thai, digits, or common punctuation
    useful = sum(
        1 for c in text
        if c.isascii() or "\u0e00" <= c <= "\u0e7f"
    )
    ratio = useful / len(text)
    return ratio < 0.5
