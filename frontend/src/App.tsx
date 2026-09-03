import { useState } from "react";
import UploadZone from "./components/UploadZone";
import OcrResults from "./components/OcrResults";
import ExtractedView from "./components/ExtractedView";
import CategorizedView from "./components/CategorizedView";
import { uploadReceipt, extractReceipt, categorizeItems } from "./api";
import type {
  Engine,
  OcrResponse,
  ExtractProvider,
  ExtractedReceipt,
  CategorizedItem,
} from "./types";

const PROVIDERS: { value: ExtractProvider; label: string }[] = [
  { value: "gemini", label: "Gemini 2.5 Flash" },
  { value: "groq", label: "Groq Llama 3.3 70B" },
  { value: "groq-8b", label: "Groq Llama 3.1 8B Instant" },
  { value: "groq-qwen3-32b", label: "Groq Qwen3 32B" },
  { value: "groq-llama4-scout", label: "Groq Llama 4 Scout 17B" },
  { value: "groq-gpt-oss-120b", label: "Groq GPT-OSS 120B" },
];

type ExtractKey = `${Engine}:${ExtractProvider}`;

const ENGINES: { value: Engine; label: string; desc: string }[] = [
  { value: "surya", label: "Surya", desc: "High accuracy, ~20s" },
  { value: "easyocr", label: "EasyOCR", desc: "Faster, ~18s" },
  { value: "rapidocr", label: "RapidOCR", desc: "Fastest, ~1-2s" },
];

function App() {
  const [file, setFile] = useState<File | null>(null);
  const [engine, setEngine] = useState<Engine>("surya");
  const [results, setResults] = useState<Record<string, OcrResponse>>({});
  const [isLoading, setIsLoading] = useState<Engine | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [extracted, setExtracted] = useState<Partial<Record<ExtractKey, ExtractedReceipt>>>({});
  const [extracting, setExtracting] = useState<ExtractKey | null>(null);
  const [categorized, setCategorized] = useState<Partial<Record<ExtractKey, CategorizedItem[]>>>({});
  const [categorizing, setCategorizing] = useState<ExtractKey | null>(null);

  const handleCategorize = async (key: ExtractKey) => {
    const data = extracted[key];
    if (!data?.items?.length) return;
    setCategorizing(key);
    setError(null);
    try {
      const res = await categorizeItems(data.items);
      setCategorized((prev) => ({ ...prev, [key]: res.items }));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Categorization failed");
    } finally {
      setCategorizing(null);
    }
  };

  const handleExtract = async (eng: Engine, provider: ExtractProvider) => {
    const ocr = results[eng];
    if (!ocr?.text) return;
    const key: ExtractKey = `${eng}:${provider}`;
    setExtracting(key);
    setError(null);
    try {
      const data = await extractReceipt(ocr.text, provider);
      setExtracted((prev) => ({ ...prev, [key]: data }));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Extraction failed");
    } finally {
      setExtracting(null);
    }
  };

  const handleSubmit = async (selectedEngine: Engine) => {
    if (!file) return;
    setIsLoading(selectedEngine);
    setError(null);
    try {
      const res = await uploadReceipt(file, selectedEngine);
      setResults((prev) => ({ ...prev, [selectedEngine]: res }));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setIsLoading(null);
    }
  };

  const handleRunBoth = async () => {
    if (!file) return;
    setError(null);
    // Run sequentially to avoid overloading
    for (const eng of ENGINES) {
      setIsLoading(eng.value);
      try {
        const res = await uploadReceipt(file, eng.value);
        setResults((prev) => ({ ...prev, [eng.value]: res }));
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : `${eng.label} failed`);
      }
    }
    setIsLoading(null);
  };

  return (
    <div
      style={{
        maxWidth: 1100,
        margin: "0 auto",
        padding: "32px 24px",
        fontFamily:
          '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
      }}
    >
      <h1 style={{ fontSize: 24, marginBottom: 4 }}>MyCents OCR Tester</h1>
      <p style={{ color: "#64748b", marginTop: 0, marginBottom: 24 }}>
        Upload a receipt photo and compare OCR engines
      </p>

      <UploadZone
        onFileSelected={(f) => {
          setFile(f);
          setResults({});
          setExtracted({});
        }}
        onSubmit={() => handleSubmit(engine)}
        isLoading={isLoading !== null}
      />

      {/* Engine selection */}
      <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap", alignItems: "center" }}>
        {ENGINES.map((eng) => (
          <button
            key={eng.value}
            onClick={() => {
              setEngine(eng.value);
              if (file) handleSubmit(eng.value);
            }}
            disabled={isLoading !== null || !file}
            style={{
              padding: "8px 20px",
              borderRadius: 6,
              border: engine === eng.value ? "2px solid #4f46e5" : "1px solid #cbd5e1",
              background: engine === eng.value ? "#eef2ff" : "#fff",
              cursor: isLoading !== null || !file ? "not-allowed" : "pointer",
              fontSize: 14,
              fontWeight: engine === eng.value ? 600 : 400,
              opacity: isLoading !== null ? 0.6 : 1,
            }}
          >
            {isLoading === eng.value ? "Processing..." : eng.label}
            <span style={{ fontSize: 11, color: "#94a3b8", marginLeft: 6 }}>{eng.desc}</span>
          </button>
        ))}

        <button
          onClick={handleRunBoth}
          disabled={isLoading !== null || !file}
          style={{
            padding: "8px 20px",
            borderRadius: 6,
            border: "none",
            background: isLoading !== null || !file ? "#94a3b8" : "#4f46e5",
            color: "#fff",
            fontSize: 14,
            fontWeight: 600,
            cursor: isLoading !== null || !file ? "not-allowed" : "pointer",
          }}
        >
          {isLoading ? `Running ${isLoading}...` : "Run All"}
        </button>
      </div>

      {error && (
        <div
          style={{
            padding: "12px 16px",
            background: "#fef2f2",
            color: "#dc2626",
            borderRadius: 8,
            marginBottom: 16,
            fontSize: 14,
          }}
        >
          {error}
        </div>
      )}

      {/* Results side by side when both exist, single otherwise */}
      {Object.keys(results).length > 0 && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: Object.keys(results).length > 2 ? "1fr 1fr 1fr" : Object.keys(results).length > 1 ? "1fr 1fr" : "1fr",
            gap: 24,
          }}
        >
          {ENGINES.map(
            (eng) =>
              results[eng.value] && (
                <div key={eng.value}>
                  <h2
                    style={{
                      fontSize: 16,
                      margin: "0 0 12px",
                      padding: "8px 12px",
                      background: "#f1f5f9",
                      borderRadius: 6,
                    }}
                  >
                    {eng.label}
                  </h2>
                  <OcrResults result={results[eng.value]} />

                  <div
                    style={{
                      marginTop: 16,
                      padding: 12,
                      border: "1px solid #e2e8f0",
                      borderRadius: 8,
                      background: "#fafafa",
                    }}
                  >
                    <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>
                      Structured Extraction (SLM)
                    </div>
                    <div style={{ display: "flex", gap: 8, marginBottom: 12, flexWrap: "wrap" }}>
                      {PROVIDERS.map((p) => {
                        const key: ExtractKey = `${eng.value}:${p.value}`;
                        const busy = extracting === key;
                        return (
                          <button
                            key={p.value}
                            onClick={() => handleExtract(eng.value, p.value)}
                            disabled={extracting !== null}
                            style={{
                              padding: "6px 12px",
                              fontSize: 12,
                              borderRadius: 6,
                              border: "1px solid #cbd5e1",
                              background: busy ? "#e0e7ff" : "#fff",
                              cursor: extracting ? "not-allowed" : "pointer",
                            }}
                          >
                            {busy ? "Extracting..." : `Extract via ${p.label}`}
                          </button>
                        );
                      })}
                    </div>
                    <div style={{ display: "grid", gap: 12 }}>
                      {PROVIDERS.map((p) => {
                        const key: ExtractKey = `${eng.value}:${p.value}`;
                        const data = extracted[key];
                        if (!data) return null;
                        return (
                          <div
                            key={p.value}
                            style={{
                              padding: 12,
                              background: "#fff",
                              border: "1px solid #e2e8f0",
                              borderRadius: 6,
                            }}
                          >
                            <ExtractedView data={data} />
                            {!!data.items?.length && (
                              <div style={{ marginTop: 12, paddingTop: 12, borderTop: "1px dashed #e2e8f0" }}>
                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                                  <div style={{ fontSize: 12, fontWeight: 600 }}>Categorization</div>
                                  <button
                                    onClick={() => handleCategorize(key)}
                                    disabled={categorizing === key}
                                    style={{
                                      padding: "4px 10px",
                                      fontSize: 11,
                                      borderRadius: 4,
                                      border: "1px solid #4f46e5",
                                      background: categorizing === key ? "#e0e7ff" : "#4f46e5",
                                      color: categorizing === key ? "#4f46e5" : "#fff",
                                      cursor: categorizing === key ? "not-allowed" : "pointer",
                                      fontWeight: 600,
                                    }}
                                  >
                                    {categorizing === key
                                      ? "Categorizing..."
                                      : categorized[key]
                                      ? "Re-run"
                                      : "Categorize"}
                                  </button>
                                </div>
                                {categorized[key] && (
                                  <CategorizedView
                                    items={categorized[key]!}
                                    onItemSaved={() => {
                                      // Item saved — keep state as-is; CategorizedView shows ✓
                                    }}
                                  />
                                )}
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              )
          )}
        </div>
      )}
    </div>
  );
}

export default App;
