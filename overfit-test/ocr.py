"""Surya OCR — RE-DONE here, adapted from ../backend/ocr.py (PLAN §0, §4).

Frozen copy on purpose: the dataset's OCR shape (text + lines[bbox,confidence])
must not move when the main backend is refactored. Same Surya
Foundation/Detection/Recognition setup, same _is_noise filter, same output dict.
Models load once at import and stay alive for the server's lifetime.
"""
from PIL import Image
from surya.foundation import FoundationPredictor
from surya.recognition import RecognitionPredictor
from surya.detection import DetectionPredictor
import time

# Load models once at import time — kept alive for the process lifetime
_foundation = FoundationPredictor()
_detector = DetectionPredictor()
_recognizer = RecognitionPredictor(_foundation)


def run_ocr(image_path: str, lang: str = "eng+tha") -> dict:
    """Run Surya OCR on a receipt image. Returns text + per-line bbox/confidence."""
    start = time.time()

    image = Image.open(image_path)

    # Downscale large images — doesn't hurt accuracy, saves a bit of time.
    # NOTE: this is the OCR-time downscale (frozen at 2000, matches ../backend).
    # The committed dataset image is separately downscaled to <=1600 on save.
    w, h = image.size
    max_dim = 2000
    if max(w, h) > max_dim:
        scale = max_dim / max(w, h)
        image = image.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

    ocr_w, ocr_h = image.size  # post-downscale size — bbox coords are in THIS space
    preds = _recognizer([image], det_predictor=_detector)

    lines = []
    for text_line in preds[0].text_lines:
        text = text_line.text.strip()
        if not text:
            continue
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
        "image_size": [ocr_w, ocr_h],  # bbox coordinate space (for UI overlay)
        "processing_time_ms": elapsed_ms,
    }


def _is_noise(text: str) -> bool:
    """Filter out CJK/symbol hallucinations Surya produces on decorative lines."""
    if len(text) < 2:
        return False
    useful = sum(
        1 for c in text
        if c.isascii() or "฀" <= c <= "๿"
    )
    ratio = useful / len(text)
    return ratio < 0.5
