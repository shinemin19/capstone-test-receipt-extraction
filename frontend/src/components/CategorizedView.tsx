import { useState } from "react";
import type { CategorizedItem, Category } from "../types";
import { addProduct } from "../api";
import PipelineTrace from "./PipelineTrace";

const CATEGORIES: Category[] = [
  "Food & Dining",
  "Groceries",
  "Transport",
  "Shopping",
  "Health & Wellness",
  "Bills & Utilities",
  "Entertainment",
  "Education",
];

const STEP_LABELS: Record<number, string> = {
  1: "Product (exact)",
  2: "Product (fuzzy)",
  3: "Brand",
  4: "Keyword",
  5: "Needs review",
};

const CATEGORY_COLORS: Record<string, string> = {
  "Food & Dining": "#fde68a",
  Groceries: "#bbf7d0",
  Transport: "#bfdbfe",
  Shopping: "#fbcfe8",
  "Health & Wellness": "#fecaca",
  "Bills & Utilities": "#e9d5ff",
  Entertainment: "#fed7aa",
  Education: "#a5f3fc",
};

interface Props {
  items: CategorizedItem[];
  onItemSaved: (index: number, category: Category) => void;
}

export default function CategorizedView({ items, onItemSaved }: Props) {
  const [drafts, setDrafts] = useState<Record<number, Category>>({});
  const [savingIdx, setSavingIdx] = useState<number | null>(null);
  const [savedIdx, setSavedIdx] = useState<Set<number>>(new Set());
  const [error, setError] = useState<string | null>(null);

  const handleSave = async (idx: number, item: CategorizedItem) => {
    const chosen = drafts[idx];
    if (!chosen) return;
    setSavingIdx(idx);
    setError(null);
    try {
      await addProduct(item.name, chosen);
      setSavedIdx((s) => new Set(s).add(idx));
      onItemSaved(idx, chosen);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setSavingIdx(null);
    }
  };

  const matchCount = items.filter((i) => !i.categorization.needs_review).length;
  const reviewCount = items.length - matchCount;

  return (
    <div style={{ fontSize: 13 }}>
      <div style={{ display: "flex", gap: 12, marginBottom: 8, fontSize: 11, color: "#64748b", flexWrap: "wrap", alignItems: "center" }}>
        <span><strong style={{ color: "#15803d" }}>{matchCount}</strong> matched</span>
        <span><strong style={{ color: "#b45309" }}>{reviewCount}</strong> need review</span>
        <span style={{ marginLeft: "auto", display: "flex", gap: 8, alignItems: "center" }}>
          <span style={{ display: "inline-block", padding: "1px 5px", background: "#fef2f2", color: "#b91c1c", borderRadius: 8, fontSize: 9 }}>× tried</span>
          <span style={{ display: "inline-block", padding: "1px 5px", background: "#dcfce7", color: "#15803d", borderRadius: 8, fontSize: 9 }}>✓ matched</span>
          <span style={{ display: "inline-block", padding: "1px 5px", background: "#fef3c7", color: "#b45309", borderRadius: 8, fontSize: 9 }}>⚠ review</span>
          <span style={{ display: "inline-block", padding: "1px 5px", background: "#f8fafc", color: "#cbd5e1", borderRadius: 8, fontSize: 9 }}>· skipped</span>
        </span>
      </div>
      {error && (
        <div style={{ padding: 8, background: "#fef2f2", color: "#dc2626", borderRadius: 4, marginBottom: 8, fontSize: 12 }}>
          {error}
        </div>
      )}
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
        <thead>
          <tr style={{ borderBottom: "1px solid #e2e8f0", color: "#64748b" }}>
            <th style={{ textAlign: "left", padding: "6px 6px" }}>Item</th>
            <th style={{ textAlign: "right", padding: "6px 6px", width: 60 }}>Price</th>
            <th style={{ textAlign: "left", padding: "6px 6px", width: 180 }}>Category</th>
            <th style={{ textAlign: "left", padding: "6px 6px" }}>Match</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item, i) => {
            const cz = item.categorization;
            const isSaved = savedIdx.has(i);
            const needsReview = cz.needs_review && !isSaved;
            const displayCategory = isSaved ? drafts[i] : cz.category;
            const bg = displayCategory ? CATEGORY_COLORS[displayCategory] : "#f1f5f9";
            return (
              <tr key={i} style={{ borderBottom: "1px solid #f1f5f9", verticalAlign: "top" }}>
                <td style={{ padding: "8px 6px" }}>{item.name}</td>
                <td style={{ padding: "8px 6px", textAlign: "right" }}>
                  {item.price?.toFixed(2) ?? "—"}
                </td>
                <td style={{ padding: "8px 6px" }}>
                  {needsReview ? (
                    <div style={{ display: "flex", gap: 4, flexDirection: "column" }}>
                      <select
                        value={drafts[i] ?? ""}
                        onChange={(e) =>
                          setDrafts((d) => ({ ...d, [i]: e.target.value as Category }))
                        }
                        disabled={savingIdx === i}
                        style={{
                          padding: "4px 6px",
                          fontSize: 12,
                          borderRadius: 4,
                          border: "1px solid #cbd5e1",
                        }}
                      >
                        <option value="">Select category…</option>
                        {CATEGORIES.map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                      </select>
                      <button
                        onClick={() => handleSave(i, item)}
                        disabled={!drafts[i] || savingIdx === i}
                        style={{
                          padding: "4px 8px",
                          fontSize: 11,
                          border: "none",
                          borderRadius: 4,
                          background: drafts[i] && savingIdx !== i ? "#4f46e5" : "#94a3b8",
                          color: "#fff",
                          cursor: drafts[i] && savingIdx !== i ? "pointer" : "not-allowed",
                        }}
                      >
                        {savingIdx === i ? "Saving..." : "Save to Product DB"}
                      </button>
                    </div>
                  ) : (
                    <span
                      style={{
                        display: "inline-block",
                        padding: "2px 8px",
                        borderRadius: 12,
                        background: bg,
                        fontSize: 11,
                        fontWeight: 600,
                      }}
                    >
                      {displayCategory ?? "—"}
                      {cz.subcategory && (
                        <span style={{ fontWeight: 400, opacity: 0.7 }}>
                          {" · "}
                          {cz.subcategory}
                        </span>
                      )}
                    </span>
                  )}
                </td>
                <td style={{ padding: "8px 6px", color: "#64748b", fontSize: 11 }}>
                  {isSaved ? (
                    <span style={{ color: "#16a34a", fontWeight: 600 }}>
                      ✓ Saved to Product DB
                    </span>
                  ) : (
                    <>
                      <PipelineTrace
                        matchedStep={cz.step}
                        needsReview={cz.needs_review}
                      />
                      <div>
                        <strong>{STEP_LABELS[cz.step] ?? cz.method}</strong>
                        {cz.confidence > 0 && (
                          <span style={{ marginLeft: 6 }}>
                            ({(cz.confidence * 100).toFixed(0)}%)
                          </span>
                        )}
                      </div>
                      {cz.matched_on && <div>via: {cz.matched_on}</div>}
                    </>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
