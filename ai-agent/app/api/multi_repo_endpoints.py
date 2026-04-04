"""
Enhanced FastAPI endpoints for multi-repo workflow and chat refinement
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import List, Dict, Optional
import uuid
from datetime import datetime

from app.services.multi_repo_workflow import MultiRepoWorkflow
from app.services.chat_refinement import ChatRefinementService, build_refinement_prompt
from app.services.jira_service import JiraClient
from app.llm.groq_client import generate

router = APIRouter(prefix="/api", tags=["workflow"])

# In-memory chat service (replace with DB in production)
chat_service = ChatRefinementService()
active_workflows = {}


# ==================== MODELS ====================

class WorkflowRequest(BaseModel):
    """Start multi-repo workflow"""
    ticket_key: str
    repo_urls: Optional[List[str]] = None  # If not provided, will extract from JIRA


class ChatMessage(BaseModel):
    """Chat message in refinement session"""
    content: str
    session_id: str


class ApprovalRequest(BaseModel):
    """Approve generated code and create PRs"""
    session_id: str
    comments: Optional[str] = None


class RefineRequest(BaseModel):
    """Refine code based on feedback"""
    session_id: str
    feedback: str


# ==================== ENDPOINTS ====================

@router.post("/workflow/multi-repo/start")
async def start_multi_repo_workflow(request: WorkflowRequest, background_tasks: BackgroundTasks):
    """
    Start workflow across multiple repositories
    
    Flow:
    1. Fetch JIRA ticket
    2. Extract repo URLs from ticket or use provided list
    3. Run workflow for each repo in parallel
    4. Return session ID for chat refinement
    """
    try:
        # Fetch JIRA ticket as dictionary
        print(f"\n{'='*70}")
        print(f"[WORKFLOW] Starting multi-repo workflow for {request.ticket_key}")
        print(f"{'='*70}\n")
        
        try:
            client = JiraClient()
            issue = client.get_issue(request.ticket_key)
            ticket_data = client.parse_issue(issue)
            description = ticket_data.get('description', '')
        except:
            # JIRA not configured or ticket not found
            description = f"Ticket: {request.ticket_key}"
        
        # Create workflow instance
        workflow = MultiRepoWorkflow(
            ticket_key=request.ticket_key,
            ticket_description=description
        )
        
        # Override repos if provided
        if request.repo_urls:
            workflow.repos = request.repo_urls
        
        # Run workflows for all repos
        results = await workflow.process_all_repos()
        
        # Create chat session
        session_id = str(uuid.uuid4())
        session = chat_service.create_session(session_id, request.ticket_key)
        
        # Store workflow
        active_workflows[session_id] = {
            "workflow": workflow,
            "ticket_key": request.ticket_key,
            "created_at": datetime.now(),
            "status": "pending_review"
        }
        
        # Add initial system message
        chat_service.add_message(
            session_id,
            "assistant",
            f"Generated code for {len(workflow.generated_files_by_repo)} repositories.\n\n"
            f"{workflow.get_generated_files_summary()}\n"
            f"Please review and provide feedback for refinement."
        )
        
        print(f"[SESSION] Created: {session_id}")
        
        return {
            "status": "success",
            "session_id": session_id,
            "ticket": request.ticket_key,
            "repositories_processed": len(workflow.repos),
            "results": results,
            "message": "Workflow completed. Review generated files and suggest refinements."
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/chat/{session_id}/message")
async def chat_message(session_id: str, message: ChatMessage):
    """
    Send chat message during code refinement
    """
    try:
        workflow_data = active_workflows.get(session_id)
        if not workflow_data:
            raise HTTPException(status_code=404, detail="Session not found")
        
        workflow = workflow_data["workflow"]
        
        # Add user message to chat
        chat_service.add_message(session_id, "user", message.content)
        
        print(f"\n[CHAT] User message in {session_id}:")
        print(f"{message.content}\n")
        
        # Build context for LLM response
        context = chat_service.get_session(session_id).get_conversation_context()
        
        files_summary = workflow.get_generated_files_summary()
        
        prompt = f"""
You are a code review assistant helping refine AI-generated code.

{files_summary}

Chat History:
{context}

User's latest feedback: {message.content}

Respond helpfully by:
1. Acknowledging the feedback
2. Identifying which files need changes
3. Suggesting specific improvements
4. Asking clarifying questions if needed
5. Provide updated code snippets if applicable

Keep response concise but thorough.
"""
        
        # Generate LLM response
        assistant_response = generate(prompt, "")
        
        # Add assistant message to chat
        chat_service.add_message(session_id, "assistant", assistant_response)
        
        print(f"[CHAT] Assistant response:")
        print(f"{assistant_response}\n")
        
        return {
            "status": "success",
            "session_id": session_id,
            "response": assistant_response,
            "message_count": len(chat_service.get_session(session_id).messages)
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/chat/{session_id}/refine")
async def refine_with_feedback(session_id: str, request: RefineRequest):
    """
    Apply feedback to refine generated files
    """
    try:
        workflow_data = active_workflows.get(session_id)
        if not workflow_data:
            raise HTTPException(status_code=404, detail="Session not found")
        
        workflow = workflow_data["workflow"]
        
        # Add feedback message
        chat_service.add_message(session_id, "user", f"Please refine the code: {request.feedback}")
        
        print(f"\n[REFINE] Processing feedback for {session_id}")
        print(f"Feedback: {request.feedback}\n")
        
        # Build refinement prompt
        refinement_prompt = build_refinement_prompt(
            ticket_key=workflow.ticket_key,
            ticket_description=workflow.ticket_description,
            generated_files={},  # Would include actual generated files
            user_feedback=request.feedback
        )
        
        # Generate refined code from LLM
        refinement_response = generate(refinement_prompt, "")
        
        # Add response to chat
        chat_service.add_message(session_id, "assistant", refinement_response)
        
        # Extract suggested updates
        suggestions = chat_service.parse_assistant_response(refinement_response)
        
        for suggestion in suggestions:
            chat_service.get_session(session_id).add_suggestion(suggestion)
        
        print(f"[REFINE] Generated {len(suggestions)} suggestions")
        
        return {
            "status": "success",
            "session_id": session_id,
            "refinement_response": refinement_response,
            "suggestions_count": len(suggestions),
            "next_step": "Approve changes to create PRs"
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/workflow/{session_id}/approve")
async def approve_and_create_prs(session_id: str, request: ApprovalRequest):
    """
    Approve refined code and create PRs for all repositories
    """
    try:
        workflow_data = active_workflows.get(session_id)
        if not workflow_data:
            raise HTTPException(status_code=404, detail="Session not found")
        
        workflow = workflow_data["workflow"]
        session = chat_service.get_session(session_id)
        
        # Mark session as approved
        session.mark_approved()
        
        print(f"\n{'='*70}")
        print(f"[APPROVAL] Creating PRs for {session_id}")
        print(f"{'='*70}\n")
        
        # Create PRs for all repos
        pr_results = await workflow.finalize_and_create_prs()
        
        # Add completion message
        completion_msg = f"""
Workflow completed!

PRs created for {len(pr_results)} repositories:
{chr(10).join([f"- {repo}: {pr_results[repo].get('pr_url', 'pending')}" for repo in pr_results])}

Session: {session_id}
User Comments: {request.comments or 'None'}
"""
        
        chat_service.add_message(session_id, "assistant", completion_msg)
        
        # Update workflow status
        workflow_data["status"] = "completed"
        
        return {
            "status": "success",
            "session_id": session_id,
            "pr_results": pr_results,
            "message": "PRs created successfully for all repositories"
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/chat/{session_id}/status")
async def get_chat_status(session_id: str):
    """Get status of refinement session"""
    workflow_data = active_workflows.get(session_id)
    if not workflow_data:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = chat_service.get_session(session_id)
    workflow = workflow_data["workflow"]
    
    return {
        "session_id": session_id,
        "ticket": workflow.ticket_key,
        "status": workflow_data["status"],
        "created_at": workflow_data["created_at"].isoformat(),
        "message_count": len(session.messages),
        "suggestions_count": len(session.suggestions),
        "approved": session.approved,
        "repositories": len(workflow.repos),
        "chat_history": [msg.to_dict() for msg in session.messages]
    }


@router.get("/chat/{session_id}/history")
async def get_chat_history(session_id: str):
    """Get full chat history for session"""
    session = chat_service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return {
        "session_id": session_id,
        "messages": [
            {
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.timestamp.isoformat()
            }
            for msg in session.messages
        ]
    }


@router.post("/workflow/traditional")
async def start_traditional_workflow(request: WorkflowRequest):
    """
    Start traditional single-repo workflow (backward compatibility)
    """
    try:
        from app.services.langgraph_workflow import run_workflow_with_graph
        
        if not request.repo_urls or len(request.repo_urls) == 0:
            raise HTTPException(status_code=400, detail="repo_urls required")
        
        repo_url = request.repo_urls[0]
        
        print(f"\n[WORKFLOW] Starting traditional workflow")
        print(f"Ticket: {request.ticket_key}")
        print(f"Repo: {repo_url}\n")
        
        # Run workflow
        state = run_workflow_with_graph(request.ticket_key, repo_url)
        
        return {
            "status": "success",
            "ticket": request.ticket_key,
            "repo": repo_url,
            "pr_url": state.get('pr_url'),
            "branch": state.get('branch_name'),
            "files_created": len(state.get('created_files', [])),
            "workflow_status": state.get('status')
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
