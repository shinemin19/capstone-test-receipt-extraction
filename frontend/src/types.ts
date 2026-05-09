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
