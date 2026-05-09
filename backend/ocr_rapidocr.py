from rapidocr_onnxruntime import RapidOCR
import time

_engine = RapidOCR()


def run_ocr(image_path: str) -> dict:
    """Run RapidOCR on a receipt image."""
    start = time.time()

    result, _ = _engine(image_path)

    lines = []
    if result:
        for bbox, text, conf in result:
            text = text.strip()
            if not text:
                continue
            flat_bbox = [int(coord) for point in bbox for coord in point]
            lines.append({
                "text": text,
                "confidence": round(float(conf), 3),
                "bbox": flat_bbox,
            })

    full_text = "\n".join(line["text"] for line in lines)
    elapsed_ms = round((time.time() - start) * 1000)

    return {
        "text": full_text,
        "lines": lines,
        "line_count": len(lines),
        "processing_time_ms": elapsed_ms,
    }
