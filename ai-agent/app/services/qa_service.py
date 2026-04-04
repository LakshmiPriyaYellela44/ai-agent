"""
Knowledge Q&A Service

Provides question-answering capabilities for repository and JIRA data.
Combines RAG retrieval with JIRA information to answer user questions.
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime

from app.rag.retriever import retrieve as rag_retrieve
from app.services.jira_service import get_issue_details
from app.llm.groq_client import generate as llm_generate

logger = logging.getLogger(__name__)


class QASession:
    """Manages a single Q&A session with conversation history"""
    
    def __init__(self, session_id: str, repo_name: str = None, ticket_key: str = None):
        """
        Initialize Q&A session
        
        Args:
            session_id: Unique session identifier
            repo_name: Repository name for context
            ticket_key: JIRA ticket key for context (optional)
        """
        self.session_id = session_id
        self.repo_name = repo_name
        self.ticket_key = ticket_key
        self.messages: List[Dict] = []
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
    
    def add_message(self, role: str, content: str) -> None:
        """Add message to conversation history"""
        self.messages.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now()
        })
        self.updated_at = datetime.now()
    
    def get_context(self) -> str:
        """Get formatted conversation context for LLM"""
        context = "=== CONVERSATION HISTORY ===\n\n"
        for msg in self.messages:
            role_label = "USER" if msg["role"] == "user" else "ASSISTANT"
            context += f"[{role_label}] {msg['timestamp'].strftime('%H:%M:%S')}\n"
            context += f"{msg['content']}\n\n"
        return context


def answer_question(
    question: str,
    repo_name: Optional[str] = None,
    ticket_key: Optional[str] = None,
    session: Optional[QASession] = None
) -> str:
    """
    Answer a user question by combining RAG and JIRA data
    
    Args:
        question: User's question
        repo_name: Repository name for RAG retrieval
        ticket_key: JIRA ticket key for context
        session: Optional conversation session for history
    
    Returns:
        Answer text from LLM
    
    Raises:
        ValueError: If neither repo_name nor ticket_key provided
    """
    
    if not repo_name and not ticket_key:
        raise ValueError("Must provide either repo_name or ticket_key")
    
    logger.info(f"🤔 Question: {question}")
    
    # Collect context from multiple sources
    context_parts = []
    
    # 1. RAG Retrieval - Get relevant code chunks
    if repo_name:
        try:
            logger.info(f"   📚 Retrieving from repository: {repo_name}")
            code_chunks = rag_retrieve(question, top_k=15, max_results=5)
            
            if code_chunks:
                context_parts.append("=== RELEVANT CODE ===\n")
                for idx, chunk in enumerate(code_chunks, 1):
                    context_parts.append(f"\n--- Code Chunk {idx} ---\n{chunk}")
            else:
                logger.warning(f"   ⚠️  No code chunks found for question")
        except Exception as e:
            logger.error(f"   ❌ Error retrieving code: {str(e)}")
    
    # 2. JIRA Context - Get ticket information
    if ticket_key:
        try:
            logger.info(f"   🎫 Retrieving JIRA ticket: {ticket_key}")
            issue = get_issue_details(ticket_key)
            
            if issue:
                jira_context = f"""
=== JIRA TICKET CONTEXT ===
Key: {issue.get('key', 'N/A')}
Summary: {issue.get('summary', 'N/A')}
Description: {issue.get('description', 'N/A')}
Status: {issue.get('status', 'N/A')}
Type: {issue.get('type', 'N/A')}
"""
                context_parts.append(jira_context)
            else:
                logger.warning(f"   ⚠️  Could not retrieve JIRA ticket {ticket_key}")
        except Exception as e:
            logger.error(f"   ❌ Error retrieving JIRA: {str(e)}")
    
    # 3. Build context string
    combined_context = "\n".join(context_parts)
    
    # 4. Conversation history (if session exists)
    history_context = ""
    if session:
        history_context = f"\n\n{session.get_context()}"
    
    # 5. Build prompt for LLM
    prompt = f"""
You are a helpful knowledge assistant for a software development team.
You have access to code repositories and JIRA tickets.

User Question: {question}

Context Information:
{combined_context}
{history_context}

Please provide a comprehensive and helpful answer based on the available context.
If information is not available in the context, say so clearly.
Format your answer with:
- Direct answer to the question
- Relevant details from code or tickets
- Any recommendations or next steps (if applicable)
"""
    
    # 6. Generate answer using LLM
    try:
        logger.info(f"   🧠 Generating answer...")
        answer = llm_generate(prompt, "")
        
        # Add to session if provided
        if session:
            session.add_message("user", question)
            session.add_message("assistant", answer)
        
        logger.info(f"   ✅ Answer generated ({len(answer)} chars)")
        return answer
    
    except Exception as e:
        error_msg = f"Failed to generate answer: {str(e)}"
        logger.error(f"   ❌ {error_msg}")
        raise


def ask_about_repo(question: str, repo_name: str, session: Optional[QASession] = None) -> str:
    """
    Ask a question about a repository
    
    Args:
        question: Question about the repo
        repo_name: Repository name
        session: Optional conversation session
    
    Returns:
        Answer from LLM
    """
    return answer_question(question, repo_name=repo_name, session=session)


def ask_about_ticket(question: str, ticket_key: str, session: Optional[QASession] = None) -> str:
    """
    Ask a question about a JIRA ticket
    
    Args:
        question: Question about the ticket
        ticket_key: JIRA ticket key (e.g., "LEAR-3")
        session: Optional conversation session
    
    Returns:
        Answer from LLM
    """
    return answer_question(question, ticket_key=ticket_key, session=session)


def ask_combined(
    question: str,
    repo_name: str,
    ticket_key: str,
    session: Optional[QASession] = None
) -> str:
    """
    Ask a question combining both repo and ticket context
    
    Args:
        question: Question
        repo_name: Repository name
        ticket_key: JIRA ticket key
        session: Optional conversation session
    
    Returns:
        Answer from LLM
    """
    return answer_question(
        question,
        repo_name=repo_name,
        ticket_key=ticket_key,
        session=session
    )
