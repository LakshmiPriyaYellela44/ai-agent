export default function PatchPreview({ patch }) {
  return (
    <div style={{ marginBottom: "20px", padding: "15px", border: "1px solid #ddd", borderRadius: "5px", backgroundColor: "#f9f9f9" }}>
      <h2>📋 Generated Patch</h2>
      <pre
        style={{
          backgroundColor: "#f5f5f5",
          padding: "10px",
          borderRadius: "4px",
          overflowX: "auto",
          maxHeight: "400px",
          overflowY: "auto",
          fontSize: "12px",
          lineHeight: "1.4"
        }}
      >
        {patch}
      </pre>
    </div>
  );
}
