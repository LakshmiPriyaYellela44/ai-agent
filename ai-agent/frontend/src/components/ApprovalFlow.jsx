export default function ApprovalFlow({ session, onApprove }) {
  return (
    <div style={{ marginBottom: "20px", padding: "15px", border: "2px solid #28a745", borderRadius: "5px", backgroundColor: "#f0f8f5" }}>
      <h2>✅ Review & Approve</h2>
      
      <div style={{ marginBottom: "10px", fontSize: "14px", color: "#666" }}>
        <strong>Session ID:</strong> {session}
      </div>

      <div style={{ 
        marginBottom: "15px", 
        padding: "12px", 
        backgroundColor: "#e8f5e9", 
        border: "1px solid #81c784",
        borderRadius: "4px",
        fontSize: "13px",
        color: "#2e7d32"
      }}>
        <strong>✅ What will happen:</strong>
        <ul style={{ marginTop: "8px", marginBottom: "0px", paddingLeft: "20px" }}>
          <li>Patch will be applied to the cloned repository</li>
          <li>Patch file saved on server for manual use</li>
          <li>If GitHub token is configured, PR will be created automatically</li>
          <li>Otherwise, manual PR creation instructions will be provided</li>
        </ul>
      </div>

      <button
        onClick={onApprove}
        style={{
          padding: "10px 20px",
          backgroundColor: "#28a745",
          color: "white",
          border: "none",
          borderRadius: "4px",
          cursor: "pointer",
          fontSize: "16px",
          fontWeight: "bold"
        }}
      >
        🚀 Apply Patch
      </button>
    </div>
  );
}
