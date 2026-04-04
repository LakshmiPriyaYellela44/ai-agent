export default function TicketForm({
  ticket,
  repo,
  setTicket,
  setRepo,
  onRun,
  loading
}) {
  return (
    <div style={{ marginBottom: "20px", padding: "15px", border: "1px solid #ddd", borderRadius: "5px" }}>
      <h2>Create AI Patch</h2>
      
      <div style={{ marginBottom: "10px" }}>
        <label>JIRA Ticket Key: </label>
        <input
          type="text"
          placeholder="e.g., PROJ-123 or BUG-456"
          value={ticket}
          onChange={(e) => setTicket(e.target.value.toUpperCase())}
          style={{
            width: "100%",
            padding: "8px",
            marginTop: "5px",
            border: "1px solid #ccc",
            borderRadius: "4px"
          }}
        />
        <small style={{ color: "#666" }}>Enter JIRA ticket key to fetch ticket details automatically</small>
      </div>

      <div style={{ marginBottom: "10px" }}>
        <label>GitHub Repo URL: </label>
        <input
          type="text"
          placeholder="e.g., https://github.com/your/repo.git"
          value={repo}
          onChange={(e) => setRepo(e.target.value)}
          style={{
            width: "100%",
            padding: "8px",
            marginTop: "5px",
            border: "1px solid #ccc",
            borderRadius: "4px"
          }}
        />
      </div>

      <button
        onClick={onRun}
        disabled={loading || !ticket || !repo}
        style={{
          padding: "10px 20px",
          backgroundColor: "#007bff",
          color: "white",
          border: "none",
          borderRadius: "4px",
          cursor: loading ? "not-allowed" : "pointer",
          opacity: loading ? 0.6 : 1
        }}
      >
        {loading ? "Processing..." : "Generate Patch"}
      </button>
    </div>
  );
}
