export interface OcrLine {
  text: string;
  confidence: number;
  bbox: number[];
}

export type Engine = "surya" | "easyocr" | "rapidocr";

export interface OcrResponse {
  filename: string;
  engine: Engine;
  text: string;
  lines: OcrLine[];
  line_count: number;
  processing_time_ms: number;
}

export type ExtractProvider =
  | "gemini"
  | "groq"
  | "groq-8b"
  | "groq-qwen3-32b"
  | "groq-llama4-scout"
  | "groq-gpt-oss-120b";

export interface ExtractedItem {
  name: string;
  price: number;
  quantity: number | null;
}

export interface ExtractedReceipt {
  provider: string;
  processing_time_ms: number;
  shop_name?: string | null;
  datetime?: string | null;
  items?: ExtractedItem[];
  total?: number | null;
  currency?: string | null;
  error?: string;
  raw?: string;
}

export type Category =
  | "Food & Dining"
  | "Groceries"
  | "Transport"
  | "Shopping"
  | "Health & Wellness"
  | "Bills & Utilities"
  | "Entertainment"
  | "Education";

export interface Categorization {
  item_name: string;
  category: Category | null;
  subcategory: string | null;
  confidence: number;
  step: number;
  method: string;
  matched_on: string | null;
  needs_review: boolean;
}

export interface CategorizedItem extends ExtractedItem {
  categorization: Categorization;
}

export interface CategorizeResponse {
  items: CategorizedItem[];
  db_stats: { products: number; brands: number; keywords: number };
}
