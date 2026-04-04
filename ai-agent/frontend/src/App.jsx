import { useState, useRef, useEffect } from "react";
import axios from "axios";
import PullRequestDisplay from "./components/PullRequestDisplay";
import QASection from "./components/QASection";
import "./App.css";

// Get backend URL from environment or determine automatically
const getBackendUrl = () => {
  // Check if we're in development with custom port
  const backendPort = import.meta.env.VITE_BACKEND_PORT || 
                      (window.location.hostname === 'localhost' ? '9000' : window.location.port);
  
  if (import.meta.env.VITE_BACKEND_URL) {
    return import.meta.env.VITE_BACKEND_URL;
  }
  
  // Determine backend URL based on frontend port
  const frontendPort = window.location.port;
  if (frontendPort === '5000') {
    return 'http://127.0.0.1:9000';  // Frontend on 5000 → Backend on 9000
  } else if (frontendPort === '3000') {
    return 'http://127.0.0.1:8000';  // Frontend on 3000 → Backend on 8000
  } else if (frontendPort === '3001') {
    return 'http://127.0.0.1:9000';  // Frontend on 3001 → Backend on 9000
  } else {
    // Production: use same host
    return `http://${window.location.hostname}:${backendPort}`;
  }
};

const BACKEND_URL = getBackendUrl();
console.log(`🔌 Using backend URL: ${BACKEND_URL}`);

export default function App() {
  const [activeTab, setActiveTab] = useState("code"); // "code" or "qa"
  const [messages, setMessages] = useState([
    { type: "bot", text: "👋 Hi! I'm an AI Code Agent. I can generate code patches from JIRA tickets.\n\n📝 Enter a JIRA ticket key and a GitHub repo URL to get started!" }
  ]);
  const [ticket, setTicket] = useState("");
  const [repo, setRepo] = useState("");
  const [loading, setLoading] = useState(false);
  const [session, setSession] = useState("");
  const [patchData, setPatchData] = useState(null);
  const [prResults, setPrResults] = useState(null);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const addMessage = (type, text) => {
    setMessages(prev => [...prev, { type, text }]);
  };

  const run = async () => {
    if (!ticket.trim() || !repo.trim()) {
      addMessage("bot", "❌ Please enter both JIRA ticket key and repository URL");
      return;
    }

    setLoading(true);
    addMessage("user", `🔍 Generate patch for ${ticket} in ${repo}`);
    addMessage("bot", "⏳ Processing... (cloning repo, indexing code, generating patch)");

    try {
      console.log(`📤 Sending request to ${BACKEND_URL}/run`);
      const res = await axios.post(`${BACKEND_URL}/run`, {
        ticket_key: ticket,
        repo
      });

      if (res.status === 200 && res.data.success) {
        console.log("✅ Success response:", res.data);
        
        // Handle "already completed" status - ticket was done before
        if (res.data.already_completed) {
          addMessage("bot", res.data.message);
          setLoading(false);
          return;
        }
        
        // Handle multi-repo response
        if (res.data.repos_processed) {
          addMessage("bot", `🎉 Multi-Repo Workflow Complete!\n\n📊 Processed ${res.data.repos_processed} repositories:\n\n${res.data.repos.map((r, i) => `${i + 1}. 📦 ${r}`).join('\n')}\n\n✅ Ready to create PRs - Click "Approve & Apply" button!`);
          
          setPatchData({
            session: res.data.session,
            ticketKey: res.data.ticket_key,
            multiRepo: true,
            repos: res.data.repos,
            results: res.data.results
          });
        }
        // Handle single-repo response
        else {
          setPatchData({
            session: res.data.session,
            patch: res.data.patch,
            ticketKey: res.data.ticket_key,
            ticketDescription: res.data.ticket_description,
            patchFile: res.data.patch_file,
            newFiles: res.data.new_files || [],
            createdFiles: res.data.created_files || []
          });

          // Show ticket details
          addMessage("bot", `📋 JIRA Ticket: ${res.data.ticket_key}\n\n${res.data.ticket_description}`);

          // Show generated files
          if (res.data.created_files && res.data.created_files.length > 0) {
            addMessage("bot", `✅ Generated ${res.data.created_files.length} new files:\n\n${res.data.created_files.map(f => `📄 ${f}`).join("\n")}`);
          }

          // Show patch preview
          if (res.data.patch && res.data.patch.length > 0) {
            const patchPreview = res.data.patch.substring(0, 500);
            addMessage("bot", `📝 Patch Preview (${res.data.patch.length} chars):\n\n\`\`\`\n${patchPreview}...\n\`\`\`\n\nClick "Approve & Apply" to proceed with these changes.`);
          } else {
            addMessage("bot", "✅ No changes needed or files created successfully.");
          }
        }

      } else if (res.status === 400) {
        console.log("❌ Error response:", res.data);
        addMessage("bot", `❌ Error: ${res.data.message}\n\n💡 ${res.data.suggestion}`);
      }

    } catch (error) {
      console.error("🔴 Request error:", error);
      
      if (error.response?.status === 400) {
        addMessage("bot", `❌ Error: ${error.response.data?.message || "Request failed"}\n\n💡 ${error.response.data?.suggestion || "Check your inputs and try again."}`);
      } else if (error.response?.data?.detail) {
        addMessage("bot", `❌ Server Error: ${error.response.data.detail}`);
      } else {
        addMessage("bot", `❌ Connection Error: ${error.message}`);
      }
    }

    setLoading(false);
  };

  const approve = async () => {
    if (!patchData?.session) {
      addMessage("bot", "❌ No session found. Please generate a patch first.");
      return;
    }

    setLoading(true);
    addMessage("user", "✅ Approve and apply changes");
    addMessage("bot", "⏳ Creating PR...");

    try {
      const res = await axios.post(`${BACKEND_URL}/approve/${patchData.session}`);
      
      console.log("✅ Approve response:", res.data);
      
      // Handle "no changes" status
      if (res.data.status === "no_changes") {
        addMessage("bot", res.data.message);
        setLoading(false);
        return;
      }
      
      // Extract results using consistent format
      const results = res.data.results_summary || [];
      const created = res.data.prs_created || 0;
      const failed = res.data.prs_failed || 0;
      const total = created + failed;
      
      // Multi-repo: Display all PRs in card format
      if (res.data.multi_repo && results.length > 1) {
        setPrResults(results);
        
        let msg = `✅ Multi-Repo Approval Complete!\n\n`;
        msg += `📊 Results: ${created}/${total} PRs created`;
        if (failed > 0) {
          msg += ` (${failed} failed)`;
        }
        
        addMessage("bot", msg);
        addMessage("bot", "✅ See PR details below!");
      }
      // Single-repo: Display PR as simple message
      else if (results.length > 0) {
        const prResult = results[0];
        
        if (prResult.pr_status === 'created' && prResult.pr) {
          const pr = prResult.pr;
          const prMessage = `✅ PR Created Successfully!\n\n🔗 Link: ${pr.html_url}\n\n📝 Branch: ${pr.head?.ref || 'N/A'}\n🏷️ Title: ${pr.title}`;
          addMessage("bot", prMessage);
        } else if (prResult.pr_error) {
          addMessage("bot", `❌ PR Creation Failed\n\n${prResult.pr_error}`);
        }
      }
      // Fallback
      else if (res.data.instructions) {
        addMessage("bot", `📌 Manual PR Instructions:\n\n${res.data.instructions}`);
      } else {
        addMessage("bot", `✅ Changes applied successfully!`);
      }

    } catch (error) {
      console.error("❌ Approve error:", error);
      const errorMsg = error.response?.data?.detail || error.response?.data?.message || error.message || "Unknown error";
      addMessage("bot", `❌ Error: ${errorMsg}`);
    }

    setLoading(false);
  };


  return (
    <div className="app-container">
      <div className="tab-navigation">
        <button
          className={`tab-button ${activeTab === "code" ? "active" : ""}`}
          onClick={() => setActiveTab("code")}
        >
          🚀 Code Generation
        </button>
        <button
          className={`tab-button ${activeTab === "qa" ? "active" : ""}`}
          onClick={() => setActiveTab("qa")}
        >
          ❓ Knowledge Q&A
        </button>
      </div>

      {activeTab === "code" ? (
        // Code Generation Tab
        <div className="chat-box">
        <div className="chat-header">
          <h1>🤖 AI Code Agent</h1>
          <p>Generate code patches from JIRA tickets</p>
        </div>

        <div className="messages-container">
          {messages.map((msg, idx) => (
            <div key={idx} className={`message ${msg.type}`}>
              <div className="message-content">
                {msg.type === 'pr' ? (
                  <div dangerouslySetInnerHTML={{ __html: msg.text }} />
                ) : (
                  msg.text.split('\n').map((line, i) => {
                    // Make URLs clickable
                    const urlRegex = /(https?:\/\/[^\s]+)/g;
                    const parts = line.split(urlRegex);
                    return (
                      <div key={i}>
                        {parts.map((part, j) => 
                          urlRegex.test(part) ? (
                            <a 
                              key={j} 
                              href={part} 
                              target="_blank" 
                              rel="noopener noreferrer"
                              style={{ color: '#0284c7', textDecoration: 'underline', fontWeight: '500' }}
                            >
                              {part}
                            </a>
                          ) : (
                            <span key={j}>{part}</span>
                          )
                        )}
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* Display Pull Requests */}
        {prResults && prResults.length > 0 && (
          <div className="pr-display-section">
            <PullRequestDisplay prs={prResults} />
          </div>
        )}

        <div className="input-section">
          <div className="input-group">
            <input
              type="text"
              placeholder="JIRA Ticket (e.g., PROJ-123)"
              value={ticket}
              onChange={(e) => setTicket(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && !loading && run()}
              disabled={loading || !!patchData}
            />
            <input
              type="text"
              placeholder="GitHub Repo URL (e.g., https://github.com/user/repo.git)"
              value={repo}
              onChange={(e) => setRepo(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && !loading && run()}
              disabled={loading || !!patchData}
            />
          </div>

          <div className="button-group">
            <button 
              onClick={run} 
              disabled={loading || !ticket.trim() || !repo.trim()}
              className="btn btn-primary"
            >
              {loading ? "⏳ Processing..." : "🚀 Generate Patch"}
            </button>

            {patchData && (
              <button 
                onClick={approve} 
                disabled={loading}
                className="btn btn-success"
              >
                {loading ? "⏳ Applying..." : "✅ Approve & Apply"}
              </button>
            )}

            {patchData && (
              <button 
                onClick={() => {
                  setPatchData(null);
                  setPrResults(null);
                  setTicket("");
                  setRepo("");
                  addMessage("bot", "🔄 Ready for new request!");
                }}
                disabled={loading}
                className="btn btn-secondary"
              >
                🔄 New Request
              </button>
            )}
          </div>
        </div>
      </div>
      ) : (
        // Q&A Tab
        <QASection backendUrl={BACKEND_URL} />
      )}
    </div>
  );
}
