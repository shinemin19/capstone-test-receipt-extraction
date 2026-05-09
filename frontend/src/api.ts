import type { Engine, OcrResponse, ExtractProvider, ExtractedReceipt } from "./types";

const API_URL = "http://localhost:8000";

export async function uploadReceipt(
  file: File,
  engine: Engine
): Promise<OcrResponse> {
  const form = new FormData();
  form.append("file", file);

  const res = await fetch(`${API_URL}/api/ocr/${engine}`, {
    method: "POST",
    body: form,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "OCR request failed");
  }

  return res.json();
}

export async function extractReceipt(
  text: string,
  provider: ExtractProvider
): Promise<ExtractedReceipt> {
  const res = await fetch(`${API_URL}/api/extract/${provider}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Extraction failed");
  }

  return res.json();
}
