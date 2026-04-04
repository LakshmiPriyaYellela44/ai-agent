"""
Chat Refinement Service
Manages interactive human-LLM chat sessions for code refinement
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Optional
import json


@dataclass
class ChatMessage:
    """Single chat message in refinement session"""
    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class CodeSuggestion:
    """Parsed suggestion from LLM feedback"""
    file_path: str
    change_type: str  # "add", "modify", "remove"
    description: str
    code_snippet: Optional[str] = None
    line_range: Optional[str] = None


class ChatSession:
    """Manages single refinement chat session"""
    
    def __init__(self, session_id: str, ticket_key: str):
        self.session_id = session_id
        self.ticket_key = ticket_key
        self.messages: List[ChatMessage] = []
        self.suggestions: List[CodeSuggestion] = []
        self.approved = False
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
    
    def add_message(self, role: str, content: str) -> ChatMessage:
        """Add message to chat history"""
        message = ChatMessage(role=role, content=content)
        self.messages.append(message)
        self.updated_at = datetime.now()
        return message
    
    def add_suggestion(self, suggestion: CodeSuggestion):
        """Add parsed code suggestion"""
        self.suggestions.append(suggestion)
    
    def get_conversation_context(self) -> str:
        """Get formatted conversation for LLM context"""
        context = "=== REFINEMENT CHAT HISTORY ===\n\n"
        
        for msg in self.messages:
            role_label = "USER" if msg.role == "user" else "ASSISTANT"
            context += f"[{role_label}] {msg.timestamp.strftime('%H:%M:%S')}\n"
            context += f"{msg.content}\n\n"
        
        return context
    
    def mark_approved(self):
        """Mark session as approved for PR creation"""
        self.approved = True
        self.updated_at = datetime.now()
    
    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "ticket_key": self.ticket_key,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "approved": self.approved,
            "messages": [msg.to_dict() for msg in self.messages],
            "suggestions_count": len(self.suggestions),
            "message_count": len(self.messages)
        }


class ChatRefinementService:
    """Service for managing multiple chat sessions"""
    
    def __init__(self):
        self.sessions: Dict[str, ChatSession] = {}
    
    def create_session(self, session_id: str, ticket_key: str) -> ChatSession:
        """Create new refinement chat session"""
        session = ChatSession(session_id, ticket_key)
        self.sessions[session_id] = session
        return session
    
    def get_session(self, session_id: str) -> Optional[ChatSession]:
        """Retrieve existing session"""
        return self.sessions.get(session_id)
    
    def add_message(self, session_id: str, role: str, content: str) -> ChatMessage:
        """Add message to session"""
        session = self.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        return session.add_message(role, content)
    
    def parse_assistant_response(self, response: str) -> List[CodeSuggestion]:
        """
        Parse LLM response to extract structured suggestions
        Expected format:
        FILES TO UPDATE: file1.js, file2.py
        CHANGES NEEDED: description...
        UPDATED CODE: <code>...</code>
        """
        suggestions = []
        
        # Extract files mentioned
        files_match = response.split("FILES TO UPDATE:")
        if len(files_match) > 1:
            files_section = files_match[1].split("CHANGES NEEDED:")[0]
            files = [f.strip() for f in files_section.split(",")]
            
            for file_path in files:
                if file_path:
                    suggestion = CodeSuggestion(
                        file_path=file_path,
                        change_type="modify",
                        description=response
                    )
                    suggestions.append(suggestion)
        
        return suggestions
    
    def get_approval_prompt(self, session_id: str) -> str:
        """Get formatted prompt for user approval"""
        session = self.get_session(session_id)
        if not session:
            return ""
        
        prompt = f"""
========================================
REFINEMENT SESSION SUMMARY
========================================

Ticket: {session.ticket_key}
Session: {session.session_id}
Messages: {len(session.messages)}

Chat History:
{session.get_conversation_context()}

Suggestions Discussed: {len(session.suggestions)}

STATUS: Ready for approval

Do you approve these changes to proceed with PR creation?
(Type 'approve' or 'continue' to refine further)
========================================
"""
        return prompt
    
    def export_session(self, session_id: str) -> str:
        """Export session to JSON format"""
        session = self.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        return json.dumps(session.to_dict(), indent=2)


def extract_file_updates_from_response(response: str) -> Dict[str, str]:
    """
    Extract file paths and their updated code from LLM response
    Expects format with code blocks
    """
    file_updates = {}
    
    # Find code blocks with file paths
    import re
    
    # Match patterns like: file.js: <code>...</code>
    pattern = r'(?:^|\n)([^\n:]+\.(?:js|py|jsx|tsx|ts|java|go|rb|php|html|css)):\s*(?:<code>)?\s*(.*?)(?:</code>)?(?=\n[A-Za-z]|$)'
    
    matches = re.findall(pattern, response, re.DOTALL)
    for file_path, code in matches:
        file_updates[file_path.strip()] = code.strip()
    
    return file_updates


def build_refinement_prompt(
    ticket_key: str,
    ticket_description: str,
    generated_files: Dict[str, str],
    user_feedback: str
) -> str:
    """
    Build comprehensive prompt for LLM code refinement
    """
    files_summary = "\n".join([
        f"- {path}: {len(content)} lines"
        for path, content in generated_files.items()
    ])
    
    prompt = f"""
You are a code review expert refining AI-generated code based on user feedback.

JIRA TICKET: {ticket_key}
DESCRIPTION: {ticket_description}

GENERATED FILES ({len(generated_files)} total):
{files_summary}

Generated Files Content:
{json.dumps(generated_files, indent=2)}

USER FEEDBACK:
{user_feedback}

TASK:
1. Review user feedback against generated files
2. Identify specific changes needed
3. Suggest improvements with code examples
4. Maintain code quality and consistency
5. Address security and performance concerns

RESPONSE FORMAT:
FILES TO UPDATE: [comma-separated paths]
CHANGES NEEDED: [detailed description]
UPDATED CODE: [provide complete updated file contents]
CLARIFICATIONS: [ask any questions if needed]
"""
    
    return prompt
