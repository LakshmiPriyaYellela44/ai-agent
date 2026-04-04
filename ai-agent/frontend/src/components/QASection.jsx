import { useState, useRef, useEffect } from "react";
import axios from "axios";

export default function QASection({ backendUrl }) {
  const [qaMessages, setQAMessages] = useState([
    { type: "bot", text: "💬 Welcome to Q&A! Ask me anything about your repository or JIRA tickets.\n\n❓ Examples:\n• 'What does the authentication service do?'\n• 'Explain the database schema'\n• 'How do I add a new API endpoint?'\n• 'What are the requirements for LEAR-3?'\n\n⭐ NEW: Enter a GitHub URL to auto-index and analyze repositories!" }
  ]);
  const [question, setQuestion] = useState("");
  const [repoUrl, setRepoUrl] = useState("");
  const [selectedRepo, setSelectedRepo] = useState("");
  const [selectedTicket, setSelectedTicket] = useState("");
  const [qaLoading, setQALoading] = useState(false);
  const [isIndexing, setIsIndexing] = useState(false);
  const [indexingProgress, setIndexingProgress] = useState("");
  const [qaMode, setQAMode] = useState("general"); // "general", "repo", "ticket", "combined"
  const [sessionId, setSessionId] = useState(null);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [qaMessages]);

  const addQAMessage = (type, text) => {
    setQAMessages(prev => [...prev, { type, text }]);
  };

  const determineMode = () => {
    if (selectedRepo && selectedTicket) return "combined";
    if (selectedRepo) return "repo";
    if (selectedTicket) return "ticket";
    return "general";
  };

  // Extract repo name from GitHub URL
  const extractRepoName = (url) => {
    try {
      const match = url.match(/\/([^/]+?)(\.git)?$/);
      return match ? match[1] : null;
    } catch {
      return null;
    }
  };

  // Auto-index repository from URL
  const handleAutoIndexRepo = async () => {
    if (!repoUrl.trim()) {
      addQAMessage("bot", "❌ Please enter a GitHub repository URL");
      return;
    }

    const extractedName = extractRepoName(repoUrl);
    if (!extractedName) {
      addQAMessage("bot", "❌ Invalid GitHub URL format. Expected: https://github.com/user/repo or https://github.com/user/repo.git");
      return;
    }

    setIsIndexing(true);
    setIndexingProgress("🔍 Checking if repository is already indexed...");
    addQAMessage("bot", `🔄 Processing repository: ${extractedName}`);

    try {
      // First check if already indexed
      const checkRes = await axios.get(
        `${backendUrl}/index/repo/check/${extractedName}`,
        { timeout: 10000 }
      );

      if (checkRes.data.is_indexed) {
        setIndexingProgress(`✅ Repository already indexed (${checkRes.data.chunk_count} chunks)`);
        setSelectedRepo(extractedName);
        addQAMessage("bot", `✅ Repository "${extractedName}" is already indexed!\n\n📊 Chunks available: ${checkRes.data.chunk_count}\n\nYou can now ask questions about this repository.`);
      } else {
        setIndexingProgress("📥 Repository not indexed. Starting indexing process...");
        
        // Call auto-index endpoint
        const indexRes = await axios.post(
          `${backendUrl}/ask/repo/auto`,
          { question: "Start indexing", repo_url: repoUrl, repo_name: extractedName },
          { timeout: 120000 } // 2-minute timeout for large repos
        );

        if (indexRes.data.indexed) {
          setIndexingProgress(`✅ Indexing complete (${indexRes.data.chunk_count} chunks)`);
          setSelectedRepo(extractedName);
          addQAMessage("bot", `✅ Repository "${extractedName}" has been indexed successfully!\n\n📊 Chunks indexed: ${indexRes.data.chunk_count}\n\nYou can now ask questions about this repository.`);
        } else {
          setIndexingProgress("⚠️ Indexing status unclear");
          addQAMessage("bot", `⚠️ Repository processing completed but status unclear. Try asking a question anyway.`);
          setSelectedRepo(extractedName);
        }
      }

      setRepoUrl(""); // Clear URL input after success
    } catch (error) {
      console.error("❌ Indexing error:", error);
      
      if (error.code === 'ECONNABORTED') {
        setIndexingProgress("⏱️ Indexing timeout - repository may be large");
        addQAMessage("bot", `⏱️ Indexing took too long (>2 minutes). The repository might be very large. Try again or use a smaller repository.`);
      } else if (!error.response) {
        setIndexingProgress("🔌 Connection error");
        addQAMessage("bot", `🔌 Connection Error: Backend unavailable at ${backendUrl}`);
      } else if (error.response?.status === 422) {
        const detail = error.response?.data?.detail;
        const errorMsg = Array.isArray(detail) 
          ? detail.map(e => `${e.loc?.join('.')}: ${e.msg}`).join('\n')
          : detail || "Invalid request format";
        setIndexingProgress("❌ Validation error");
        addQAMessage("bot", `❌ Error: ${errorMsg}`);
      } else {
        const errorMsg = error.response?.data?.error || error.response?.data?.detail || error.message;
        setIndexingProgress(`❌ ${errorMsg}`);
        addQAMessage("bot", `❌ Indexing failed: ${errorMsg}\n\n💡 Make sure the URL is a valid GitHub repository.`);
      }
    }

    setIsIndexing(false);
  };

  const askQuestion = async () => {
    if (!question.trim()) {
      addQAMessage("bot", "❌ Please enter a question");
      return;
    }

    const currentMode = determineMode();
    setQALoading(true);
    addQAMessage("user", question);
    addQAMessage("bot", "⏳ Searching knowledge base...");

    try {
      let endpoint = `${backendUrl}/ask`;
      let payload = { question };

      // Determine which endpoint to use based on context
      if (currentMode === "combined") {
        endpoint = `${backendUrl}/ask`;
        payload = {
          question,
          repo_name: selectedRepo,
          ticket_key: selectedTicket,
          session_id: sessionId
        };
      } else if (currentMode === "repo") {
        endpoint = `${backendUrl}/ask/repo`;
        payload = {
          question,
          repo_name: selectedRepo,
          session_id: sessionId
        };
      } else if (currentMode === "ticket") {
        endpoint = `${backendUrl}/ask/ticket`;
        payload = {
          question,
          ticket_key: selectedTicket,
          session_id: sessionId
        };
      } else {
        // General mode requires context per backend spec
        addQAMessage("bot", "⚠️ Please provide a repository name or JIRA ticket for context to get better answers.");
        setQuestion("");
        setQAMessages(prev => prev.slice(0, -2));
        setQALoading(false);
        return;
      }

      console.log(`📤 POST ${endpoint}`, payload);

      const res = await axios.post(endpoint, payload, {
        timeout: 30000,
        headers: {
          'Content-Type': 'application/json'
        }
      });

      if (res.status === 200 && res.data.answer) {
        // Remove the placeholder message
        setQAMessages(prev => prev.slice(0, -1));

        const answer = res.data.answer;
        addQAMessage("bot", answer);

        // Store session ID for conversation continuity
        if (res.data.session_id) {
          setSessionId(res.data.session_id);
        }

        // Show context sources if available
        if (res.data.context_source) {
          addQAMessage("bot", `📚 Context Source: ${res.data.context_source}`);
        }
      } else {
        setQAMessages(prev => prev.slice(0, -1));
        addQAMessage("bot", `❌ No answer found. Try rephrasing your question or selecting a repository/ticket.`);
      }

    } catch (error) {
      console.error("❌ Q&A error:", error);
      setQAMessages(prev => prev.slice(0, -1));

      if (error.code === 'ECONNABORTED') {
        addQAMessage("bot", `⏱️ Request timeout. The backend might be busy. Try again in a moment.`);
      } else if (error.message === "Network Error" || !error.response) {
        addQAMessage("bot", `🔌 Connection Error: Backend unavailable at ${backendUrl}\n\n💡 Please ensure:\n• Backend server is running on port 9000\n• You have repository/ticket context selected`);
      } else if (error.response?.status === 422) {
        // Validation error
        const detail = error.response?.data?.detail;
        const errorMsg = Array.isArray(detail) 
          ? detail.map(e => `${e.loc?.join('.')}: ${e.msg}`).join('\n')
          : detail || error.response?.data?.message || "Invalid request format";
        addQAMessage("bot", `❌ Validation Error:\n${errorMsg}\n\n💡 Make sure you've filled in all required fields.`);
      } else {
        const errorMsg = error.response?.data?.detail || error.response?.data?.message || error.message;
        addQAMessage("bot", `❌ Error: ${errorMsg}\n\n💡 Try selecting a repository or ticket for better context.`);
      }
    }

    setQuestion("");
    setQALoading(false);
  };

  const clearSession = () => {
    setSessionId(null);
    setQAMessages([
      { type: "bot", text: "💬 Welcome to Q&A! Ask me anything about your repository or JIRA tickets.\n\n❓ Examples:\n• 'What does the authentication service do?'\n• 'Explain the database schema'\n• 'How do I add a new API endpoint?'\n• 'What are the requirements for LEAR-3?'\n\n⭐ NEW: Enter a GitHub URL to auto-index and analyze repositories!" }
    ]);
    addQAMessage("bot", "🔄 Conversation history cleared. Starting fresh!");
  };

  return (
    <div className="qa-section">
      <div className="qa-container">
        <div className="qa-header">
          <h2>❓ Knowledge Base Q&A</h2>
          <p>Ask questions about your repository and tickets. Auto-index GitHub repositories for instant analysis!</p>
        </div>

        <div className="qa-messages">
          {qaMessages.map((msg, idx) => (
            <div key={idx} className={`qa-message ${msg.type}`}>
              <div className="qa-message-content">
                {msg.text.split('\n').map((line, i) => {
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
                })}
              </div>
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* Auto-Indexing Section */}
        <div className="qa-indexing-section">
          <h3>🔍 Auto-Index Repository</h3>
          <div className="indexing-input-group">
            <input
              type="text"
              placeholder="GitHub URL (e.g., https://github.com/user/repo.git)"
              value={repoUrl}
              onChange={(e) => setRepoUrl(e.target.value)}
              disabled={isIndexing || qaLoading}
              className="repo-url-input"
            />
            <button
              onClick={handleAutoIndexRepo}
              disabled={isIndexing || qaLoading || !repoUrl.trim()}
              className="btn btn-index"
            >
              {isIndexing ? "⏳ Indexing..." : "📥 Index Repo"}
            </button>
          </div>
          {indexingProgress && (
            <div className="indexing-progress">
              {indexingProgress}
            </div>
          )}
        </div>

        <div className="qa-context">
          <div className="context-row">
            <input
              type="text"
              placeholder="Repository name (e.g., practise) - Auto-filled or manual"
              value={selectedRepo}
              onChange={(e) => setSelectedRepo(e.target.value)}
              disabled={qaLoading}
            />
            <input
              type="text"
              placeholder="JIRA Ticket (e.g., LEAR-3) - Optional"
              value={selectedTicket}
              onChange={(e) => setSelectedTicket(e.target.value)}
              disabled={qaLoading}
            />
          </div>
          <div className="mode-indicator">
            {selectedRepo && selectedTicket && "🔗 Asking about: Ticket + Repository"}
            {selectedRepo && !selectedTicket && "📦 Asking about: Repository"}
            {!selectedRepo && selectedTicket && "🎫 Asking about: Ticket"}
            {!selectedRepo && !selectedTicket && "🌍 Asking: General knowledge"}
          </div>
        </div>

        <div className="qa-input-section">
          <div className="qa-input-group">
            <input
              type="text"
              placeholder="Ask a question..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && !qaLoading && askQuestion()}
              disabled={qaLoading}
              className="qa-input"
            />
            <button
              onClick={askQuestion}
              disabled={qaLoading || !question.trim()}
              className="btn btn-qa"
            >
              {qaLoading ? "⏳ Loading..." : "❓ Ask"}
            </button>
          </div>

          <div className="qa-actions">
            {sessionId && (
              <span className="session-badge">
                💾 Session: {sessionId.substring(0, 8)}...
              </span>
            )}
            {sessionId && (
              <button
                onClick={clearSession}
                disabled={qaLoading}
                className="btn btn-clear"
              >
                🔄 New Conversation
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
