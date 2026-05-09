import easyocr
import time

# Load model once at import time
_reader = easyocr.Reader(["en", "th"], gpu=False, verbose=False)


def run_ocr(image_path: str) -> dict:
    """Run EasyOCR on a receipt image."""
    start = time.time()

    results = _reader.readtext(image_path)

    lines = []
    for bbox, text, conf in results:
        text = text.strip()
        if not text:
            continue
        lines.append({
            "text": text,
            "confidence": round(float(conf), 3),
            "bbox": [int(coord) for point in bbox for coord in point],
        })

    full_text = "\n".join(line["text"] for line in lines)
    elapsed_ms = round((time.time() - start) * 1000)

    return {
        "text": full_text,
        "lines": lines,
        "line_count": len(lines),
        "processing_time_ms": elapsed_ms,
    }
