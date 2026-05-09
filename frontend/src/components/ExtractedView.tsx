import type { ExtractedReceipt } from "../types";

export default function ExtractedView({ data }: { data: ExtractedReceipt }) {
  if (data.error) {
    return (
      <div style={{ padding: 12, background: "#fef2f2", borderRadius: 6, fontSize: 13 }}>
        <div style={{ color: "#dc2626", fontWeight: 600, marginBottom: 6 }}>
          Extraction error
        </div>
        <div style={{ color: "#7f1d1d", marginBottom: 8 }}>{data.error}</div>
        {data.raw && (
          <pre style={{ fontSize: 11, whiteSpace: "pre-wrap", margin: 0 }}>
            {data.raw}
          </pre>
        )}
      </div>
    );
  }

  const fmtPrice = (n: number | null | undefined) =>
    n == null ? "—" : n.toFixed(2);

  return (
    <div style={{ fontSize: 13, display: "flex", flexDirection: "column", gap: 10 }}>
      <div style={{ display: "flex", justifyContent: "space-between", color: "#64748b", fontSize: 11 }}>
        <span>{data.provider}</span>
        <span>{data.processing_time_ms} ms</span>
      </div>

      <div>
        <div style={{ color: "#64748b", fontSize: 11, textTransform: "uppercase" }}>Shop</div>
        <div style={{ fontWeight: 600 }}>{data.shop_name || "—"}</div>
      </div>

      <div>
        <div style={{ color: "#64748b", fontSize: 11, textTransform: "uppercase" }}>Date/Time</div>
        <div>{data.datetime || "—"}</div>
      </div>

      <div>
        <div style={{ color: "#64748b", fontSize: 11, textTransform: "uppercase", marginBottom: 4 }}>
          Items ({data.items?.length ?? 0})
        </div>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
          <thead>
            <tr style={{ borderBottom: "1px solid #e2e8f0", color: "#64748b" }}>
              <th style={{ textAlign: "left", padding: "4px 6px" }}>Name</th>
              <th style={{ textAlign: "right", padding: "4px 6px", width: 40 }}>Qty</th>
              <th style={{ textAlign: "right", padding: "4px 6px", width: 70 }}>Price</th>
            </tr>
          </thead>
          <tbody>
            {(data.items ?? []).map((it, i) => (
              <tr key={i} style={{ borderBottom: "1px solid #f1f5f9" }}>
                <td style={{ padding: "4px 6px" }}>{it.name}</td>
                <td style={{ padding: "4px 6px", textAlign: "right" }}>{it.quantity ?? "—"}</td>
                <td style={{ padding: "4px 6px", textAlign: "right" }}>{fmtPrice(it.price)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", paddingTop: 6, borderTop: "1px solid #cbd5e1" }}>
        <strong>Total</strong>
        <strong>
          {fmtPrice(data.total)} {data.currency ?? ""}
        </strong>
      </div>
    </div>
  );
}
