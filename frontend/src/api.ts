import type {
  Engine,
  OcrResponse,
  ExtractProvider,
  ExtractedReceipt,
  ExtractedItem,
  CategorizeResponse,
  Category,
} from "./types";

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

export async function categorizeItems(items: ExtractedItem[]): Promise<CategorizeResponse> {
  const res = await fetch(`${API_URL}/api/categorize`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ items }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Categorization failed");
  }
  return res.json();
}

export async function addProduct(
  product_name: string,
  category: Category,
  subcategory: string | null = null
): Promise<void> {
  const res = await fetch(`${API_URL}/api/products`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ product_name, category, subcategory }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Save failed");
  }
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
