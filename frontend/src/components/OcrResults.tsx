import type { OcrResponse } from "../types";

interface Props {
  result: OcrResponse;
}

function confColor(conf: number): string {
  if (conf >= 0.9) return "#22c55e";
  if (conf >= 0.7) return "#eab308";
  return "#ef4444";
}

export default function OcrResults({ result }: Props) {
  return (
    <div>
      <div
        style={{
          display: "flex",
          gap: 16,
          marginBottom: 12,
          fontSize: 13,
          color: "#64748b",
          flexWrap: "wrap",
        }}
      >
        <span>File: <strong>{result.filename}</strong></span>
        <span>Lines: <strong>{result.line_count}</strong></span>
        <span>Time: <strong>{(result.processing_time_ms / 1000).toFixed(1)}s</strong></span>
      </div>

      {/* Full text panel */}
      <div style={{ marginBottom: 20 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
          <h3 style={{ margin: 0, fontSize: 14, color: "#334155" }}>Extracted Text</h3>
          <button
            onClick={() => navigator.clipboard.writeText(result.text)}
            style={{
              padding: "4px 10px",
              fontSize: 12,
              borderRadius: 4,
              border: "1px solid #cbd5e1",
              background: "#fff",
              cursor: "pointer",
            }}
          >
            Copy
          </button>
        </div>
        <pre
          style={{
            background: "#1e293b",
            color: "#e2e8f0",
            padding: 16,
            borderRadius: 8,
            overflow: "auto",
            maxHeight: 400,
            fontSize: 13,
            lineHeight: 1.5,
            whiteSpace: "pre-wrap",
            wordBreak: "break-word",
          }}
        >
          {result.text || "(no text extracted)"}
        </pre>
      </div>

      {/* Per-line confidence breakdown */}
      <h3 style={{ margin: "0 0 8px", fontSize: 14, color: "#334155" }}>
        Line Confidence
      </h3>
      <div
        style={{
          background: "#f8fafc",
          border: "1px solid #e2e8f0",
          borderRadius: 8,
          overflow: "auto",
          maxHeight: 400,
        }}
      >
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
          <thead>
            <tr style={{ borderBottom: "1px solid #e2e8f0", color: "#64748b" }}>
              <th style={{ padding: "8px 12px", textAlign: "left", fontWeight: 500 }}>#</th>
              <th style={{ padding: "8px 12px", textAlign: "left", fontWeight: 500 }}>Text</th>
              <th style={{ padding: "8px 12px", textAlign: "right", fontWeight: 500 }}>Conf</th>
            </tr>
          </thead>
          <tbody>
            {result.lines.map((line, i) => (
              <tr key={i} style={{ borderBottom: "1px solid #f1f5f9" }}>
                <td style={{ padding: "6px 12px", color: "#94a3b8" }}>{i + 1}</td>
                <td style={{ padding: "6px 12px", fontFamily: "monospace" }}>{line.text}</td>
                <td
                  style={{
                    padding: "6px 12px",
                    textAlign: "right",
                    fontWeight: 600,
                    color: confColor(line.confidence),
                  }}
                >
                  {(line.confidence * 100).toFixed(0)}%
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
