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
from app.llm.groq_client import generate_answer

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
        answer = generate_answer(prompt)
        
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


def check_repo_indexed(repo_name: str) -> tuple[bool, int]:
    """
    Check if a repository is already indexed in the database
    
    Args:
        repo_name: Name of the repository to check
    
    Returns:
        Tuple of (is_indexed: bool, chunk_count: int)
    """
    from app.db.session import SessionLocal
    from app.db.models import CodeChunk
    
    db = SessionLocal()
    try:
        chunk_count = db.query(CodeChunk).filter_by(repo=repo_name).count()
        is_indexed = chunk_count > 0
        logger.info(f"✅ Repository check - {repo_name}: indexed={is_indexed}, chunks={chunk_count}")
        return is_indexed, chunk_count
    finally:
        db.close()


def get_or_index_repo(repo_url: str, repo_name: str, clone_path: Optional[str] = None) -> dict:
    """
    Get repository info or auto-index if not already indexed
    
    Workflow:
    1. Check if repo is already indexed
    2. If YES: Return status with chunk count
    3. If NO: Clone repo and trigger indexing
    
    Args:
        repo_url: GitHub repository URL (e.g., https://github.com/user/repo.git)
        repo_name: Repository name for identification
        clone_path: Optional custom clone path (default: temp directory)
    
    Returns:
        Dict with keys:
            - indexed: bool (was already indexed or just indexed)
            - chunk_count: int (number of code chunks)
            - repo_name: str (repository name)
            - status: str (description of action taken)
    
    Raises:
        ValueError: If URL is invalid or cloning fails
        Exception: If indexing fails
    """
    import subprocess
    import tempfile
    import shutil
    from pathlib import Path
    
    # Check if already indexed
    is_indexed, chunk_count = check_repo_indexed(repo_name)
    if is_indexed:
        logger.info(f"📦 Repository already indexed: {repo_name} ({chunk_count} chunks)")
        return {
            "indexed": True,
            "chunk_count": chunk_count,
            "repo_name": repo_name,
            "status": f"Repository already indexed with {chunk_count} code chunks"
        }
    
    # Not indexed yet - need to clone and index
    logger.info(f"📥 Starting auto-indexing for: {repo_name}")
    logger.info(f"   Repository URL: {repo_url}")
    
    # Prepare clone directory
    if clone_path is None:
        clone_path = Path(tempfile.gettempdir()) / repo_name
    else:
        clone_path = Path(clone_path)
    
    # Clean up existing directory if present
    if clone_path.exists():
        logger.info(f"   Cleaning up existing directory: {clone_path}")
        shutil.rmtree(clone_path)
    
    try:
        # Clone the repository
        logger.info(f"🔄 Cloning repository...")
        result = subprocess.run(
            ["git", "clone", "--depth=1", repo_url, str(clone_path)],
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout for clone
        )
        
        if result.returncode != 0:
            error_msg = result.stderr or result.stdout
            logger.error(f"❌ Clone failed: {error_msg}")
            raise ValueError(f"Failed to clone repository: {error_msg}")
        
        logger.info(f"✅ Repository cloned successfully")
        
        # Index the repository
        logger.info(f"📚 Indexing repository content...")
        from app.rag.indexer import index_repo
        
        index_repo(str(clone_path), repo_name)
        
        # Get final chunk count
        _, final_chunk_count = check_repo_indexed(repo_name)
        
        logger.info(f"✅ Indexing complete: {final_chunk_count} chunks indexed")
        
        return {
            "indexed": True,
            "chunk_count": final_chunk_count,
            "repo_name": repo_name,
            "status": f"Repository successfully indexed with {final_chunk_count} code chunks"
        }
    
    except subprocess.TimeoutExpired:
        logger.error(f"❌ Clone operation timed out after 5 minutes")
        raise TimeoutError("Repository clone operation timed out (5 minutes)")
    
    except Exception as e:
        logger.error(f"❌ Error during auto-indexing: {str(e)}")
        raise
    
    finally:
        # Clean up temporary clone directory
        if clone_path.exists():
            try:
                logger.info(f"🧹 Cleaning up temporary files")
                shutil.rmtree(clone_path)
            except Exception as e:
                logger.warning(f"⚠️  Could not clean up temp directory: {str(e)}")
