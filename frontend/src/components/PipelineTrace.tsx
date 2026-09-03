interface Props {
  matchedStep: number; // 1..5; 5 means needs_review
  needsReview: boolean;
}

const STEPS: { id: number; short: string; full: string }[] = [
  { id: 1, short: "P=", full: "Product exact" },
  { id: 2, short: "P~", full: "Product fuzzy" },
  { id: 3, short: "B", full: "Brand" },
  { id: 4, short: "K", full: "Keyword" },
  { id: 5, short: "ML", full: "ML / Review" },
];

export default function PipelineTrace({ matchedStep, needsReview }: Props) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 2, marginBottom: 4 }}>
      {STEPS.map((s, idx) => {
        let bg = "#e2e8f0";
        let color = "#94a3b8";
        let icon = "·";
        let border = "1px solid transparent";

        if (s.id < matchedStep) {
          // Tried, didn't match
          bg = "#fef2f2";
          color = "#b91c1c";
          icon = "×";
        } else if (s.id === matchedStep) {
          if (needsReview) {
            bg = "#fef3c7";
            color = "#b45309";
            icon = "⚠";
            border = "1px solid #f59e0b";
          } else {
            bg = "#dcfce7";
            color = "#15803d";
            icon = "✓";
            border = "1px solid #22c55e";
          }
        } else {
          // Not reached
          bg = "#f8fafc";
          color = "#cbd5e1";
          icon = "·";
        }

        return (
          <div key={s.id} style={{ display: "flex", alignItems: "center", gap: 2 }}>
            <div
              title={`Step ${s.id}: ${s.full}`}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 3,
                padding: "2px 6px",
                borderRadius: 10,
                background: bg,
                color,
                border,
                fontSize: 10,
                fontWeight: 600,
                minWidth: 32,
                justifyContent: "center",
              }}
            >
              <span>{icon}</span>
              <span>{s.short}</span>
            </div>
            {idx < STEPS.length - 1 && (
              <span style={{ color: "#cbd5e1", fontSize: 9 }}>→</span>
            )}
          </div>
        );
      })}
    </div>
  );
}
