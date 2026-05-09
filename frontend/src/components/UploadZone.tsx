import { useCallback, useRef, useState } from "react";

interface Props {
  onFileSelected: (file: File) => void;
  onSubmit: () => void;
  isLoading: boolean;
}

export default function UploadZone({ onFileSelected, onSubmit, isLoading }: Props) {
  const [preview, setPreview] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFile = useCallback(
    (file: File) => {
      onFileSelected(file);
      setPreview(URL.createObjectURL(file));
    },
    [onFileSelected]
  );

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      const file = e.dataTransfer.files[0];
      if (file?.type.startsWith("image/")) handleFile(file);
    },
    [handleFile]
  );

  return (
    <div style={{ marginBottom: 24 }}>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        style={{
          border: `2px dashed ${dragOver ? "#4f46e5" : "#cbd5e1"}`,
          borderRadius: 12,
          padding: 40,
          textAlign: "center",
          cursor: "pointer",
          background: dragOver ? "#eef2ff" : "#f8fafc",
          transition: "all 0.2s",
        }}
      >
        <p style={{ margin: 0, fontSize: 16, color: "#64748b" }}>
          Drag & drop a receipt image here, or click to browse
        </p>
        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          hidden
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) handleFile(file);
          }}
        />
      </div>

      {preview && (
        <img
          src={preview}
          alt="Preview"
          style={{
            marginTop: 16,
            maxHeight: 300,
            borderRadius: 8,
            border: "1px solid #e2e8f0",
          }}
        />
      )}

      <div style={{ marginTop: 16 }}>
        <button
          onClick={onSubmit}
          disabled={isLoading || !preview}
          style={{
            padding: "8px 24px",
            borderRadius: 6,
            border: "none",
            background: isLoading || !preview ? "#94a3b8" : "#4f46e5",
            color: "#fff",
            fontSize: 14,
            fontWeight: 600,
            cursor: isLoading || !preview ? "not-allowed" : "pointer",
          }}
        >
          {isLoading ? "Processing..." : "Run OCR"}
        </button>
      </div>
    </div>
  );
}
