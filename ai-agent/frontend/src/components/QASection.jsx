import { useState, useRef, useEffect } from "react";
import axios from "axios";

export default function QASection({ backendUrl }) {
  const [qaMessages, setQAMessages] = useState([
    { type: "bot", text: "💬 Welcome to Q&A! Ask me anything about your repository or JIRA tickets.\n\n❓ Examples:\n• 'What does the authentication service do?'\n• 'Explain the database schema'\n• 'How do I add a new API endpoint?'\n• 'What are the requirements for LEAR-3?'" }
  ]);
  const [question, setQuestion] = useState("");
  const [selectedRepo, setSelectedRepo] = useState("");
  const [selectedTicket, setSelectedTicket] = useState("");
  const [qaLoading, setQALoading] = useState(false);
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
      { type: "bot", text: "💬 Welcome to Q&A! Ask me anything about your repository or JIRA tickets.\n\n❓ Examples:\n• 'What does the authentication service do?'\n• 'Explain the database schema'\n• 'How do I add a new API endpoint?'\n• 'What are the requirements for LEAR-3?'" }
    ]);
    addQAMessage("bot", "🔄 Conversation history cleared. Starting fresh!");
  };

  return (
    <div className="qa-section">
      <div className="qa-container">
        <div className="qa-header">
          <h2>❓ Knowledge Base Q&A</h2>
          <p>Ask questions about your repository and tickets</p>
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

        <div className="qa-context">
          <div className="context-row">
            <input
              type="text"
              placeholder="Repository name (e.g., practise) - Optional"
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
