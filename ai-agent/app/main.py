from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from uuid import uuid4
import requests
import logging

from app.services.workflow import run_workflow
from app.services.patch_executor import apply_patch
from app.services.pr_service import create_pr
from app.services.patch_handler import save_patch, get_patch_instructions
from app.services.qa_service import (
    answer_question,
    ask_about_repo,
    ask_about_ticket,
    ask_combined,
    QASession,
    check_repo_indexed,
    get_or_index_repo
)
from app.api.multi_repo_endpoints import router as multi_repo_router

logger = logging.getLogger(__name__)

app = FastAPI()

# Enable CORS for frontend - accepts any localhost port
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        # Default ports
        "http://localhost:3000", "http://127.0.0.1:3000",
        "http://localhost:8000", "http://127.0.0.1:8000",
        # Custom ports
        "http://localhost:3001", "http://127.0.0.1:3001",
        "http://localhost:3002", "http://127.0.0.1:3002",
        "http://localhost:3003", "http://127.0.0.1:3003",
        "http://localhost:5000", "http://127.0.0.1:5000",  # NEW: Frontend on 5000
        "http://localhost:5001", "http://127.0.0.1:5001",
        "http://localhost:5173", "http://127.0.0.1:5173",  # Vite default
        "http://localhost:8001", "http://127.0.0.1:8001",
        "http://localhost:8002", "http://127.0.0.1:8002",
        "http://localhost:8003", "http://127.0.0.1:8003",
        "http://localhost:9000", "http://127.0.0.1:9000",
        "http://localhost:9001", "http://127.0.0.1:9001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include multi-repo workflow router
app.include_router(multi_repo_router)

sessions = {}
qa_sessions = {}  # Store Q&A conversation sessions


def create_pr_from_branch(repo_url: str, branch_name: str, ticket_key: str, base_branch: str = "main") -> tuple[dict, str]:
    """
    Create a pull request on GitHub after human approval.
    
    Returns: (pr_object, error_message)
    """
    import logging
    import re
    logger = logging.getLogger(__name__)
    
    try:
        from app.core.config import settings
        
        # Validate required parameters
        if not branch_name or not str(branch_name).strip():
            error = "Branch name is empty or None - workflow must create a branch before PR creation"
            logger.error(f"❌ {error}")
            return None, error
        
        if not base_branch or not str(base_branch).strip():
            error = "Base branch is empty or None - cannot determine where to merge PR"
            logger.error(f"❌ {error}")
            return None, error
        
        if not settings.github_token:
            return None, "GitHub token not configured. Set GITHUB_TOKEN environment variable."
        
        # Parse repo owner/name from URL
        repo_match = re.search(r'github\.com[:/]([^/]+)/(.+?)(\.git)?$', repo_url)
        if not repo_match:
            return None, f"Could not parse GitHub repo URL: {repo_url}"
        
        owner = repo_match.group(1)
        repo = repo_match.group(2).replace('.git', '')
        full_repo = f"{owner}/{repo}"
        
        logger.info(f"📦 Creating PR for {full_repo}")
        logger.info(f"   Branch: {branch_name} → {base_branch}")
        
        pr_data = {
            "title": f"[AI] {ticket_key}: AI-Generated Implementation",
            "body": f"Automated implementation from JIRA ticket {ticket_key}\n\nApproved for creation.",
            "head": branch_name,
            "base": base_branch
        }
        
        url = f"https://api.github.com/repos/{full_repo}/pulls"
        headers = {
            "Authorization": f"token {settings.github_token}",
            "Accept": "application/vnd.github.v3+json"
        }
        
        logger.info(f"   [API] Calling GitHub API...")
        response = requests.post(url, json=pr_data, headers=headers, timeout=10)
        
        if response.status_code in [200, 201]:
            pr_response = response.json()
            logger.info(f"   ✅ PR created: #{pr_response.get('number')}")
            logger.info(f"   🔗 URL: {pr_response.get('html_url')}")
            return pr_response, None
        else:
            error_msg = f"HTTP {response.status_code}"
            try:
                error_json = response.json()
                if error_json.get('message'):
                    error_msg = error_json['message']
            except:
                pass
            logger.error(f"   ❌ PR creation failed: {error_msg}")
            return None, error_msg
    
    except Exception as e:
        logger.error(f"   ❌ Exception: {str(e)}")
        return None, str(e)


# Request models
class RunRequest(BaseModel):
    ticket_key: str
    repo: str


class MultiRepoRequest(BaseModel):
    """Request model for multi-repo workflows with structured data"""
    ticket_key: str
    repos: list[str]  # List of repo URLs instead of comma-separated string


# Q&A Request Models
class AskQuestionRequest(BaseModel):
    """Request model for asking questions about repo or ticket"""
    question: str
    repo_name: Optional[str] = None  # Repository name (e.g., "practise")
    ticket_key: Optional[str] = None  # JIRA ticket key (e.g., "LEAR-3")
    session_id: Optional[str] = None  # Optional for conversation continuity


class AskRepoRequest(BaseModel):
    """Request model for questions about a specific repository"""
    question: str
    repo_name: str  # Repository name
    session_id: Optional[str] = None


class AskTicketRequest(BaseModel):
    """Request model for questions about a JIRA ticket"""
    question: str
    ticket_key: str  # JIRA ticket key
    session_id: Optional[str] = None


@app.get("/health")
def health():
    """Health check endpoint"""
    return {"status": "healthy", "message": "AI Agent backend is running"}


@app.post("/validate/jira")
def validate_jira():
    """Test JIRA connection and credentials"""
    from app.services.jira_service import JiraClient
    
    try:
        client = JiraClient()
        # Try to authenticate by making a simple API call
        client._make_request("/myself")
        return {
            "status": "success",
            "message": "JIRA connection successful",
            "details": "Credentials are valid and JIRA is accessible"
        }
    except ValueError as e:
        return {
            "status": "error",
            "message": "JIRA credentials not configured",
            "details": str(e),
            "solution": "Set JIRA_URL, JIRA_USERNAME, and JIRA_API_TOKEN in .env file"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": "JIRA connection failed",
            "details": str(e),
            "solution": "Verify JIRA credentials, URL, and network connectivity"
        }


@app.post("/run")
def run(request: RunRequest):
    """
    Generate AI patch and new files from JIRA ticket.
    
    Supports:
    - Single repo: {"ticket_key": "KAN-8", "repo": "https://github.com/your/repo.git"}
    - Multiple repos (comma-separated): {"ticket_key": "KAN-8", "repo": "https://github.com/user/repo1.git, https://github.com/user/repo2.git"}
    - Multiple repos (space-separated): {"ticket_key": "KAN-8", "repo": "https://github.com/user/repo1.git https://github.com/user/repo2.git"}
    
    If multiple repos detected, delegates to multi-repo workflow.
    """
    from fastapi.responses import JSONResponse
    from app.services.multi_repo_workflow import MultiRepoWorkflow
    from app.core.workflow_history import get_completed_workflow
    import asyncio
    
    session = str(uuid4())
    
    import logging
    logger = logging.getLogger(__name__)
    
    # CHECK HISTORY FIRST - If this ticket+repo was already done, return the PR URL
    try:
        logger.info(f"Checking workflow history for {request.ticket_key}")
        previous_pr = get_completed_workflow(request.ticket_key, request.repo)
        
        if previous_pr:
            logger.info(f"✅ Found previous PR for this ticket+repo")
            return {
                "success": True,
                "status": "already_completed",
                "message": f"✅ This ticket was already implemented!\n\n📌 Previous Implementation:\n\nTicket: {request.ticket_key}\nRepo: {request.repo}\nBranch: {previous_pr.get('branch_name', 'unknown')}\nFiles Created: {previous_pr.get('files_created', 0)}\n\n🔗 PR Link: {previous_pr.get('pr_url', 'N/A')}\n\nNote: No new PR was created because this exact ticket+repo combination was already completed.",
                "ticket_key": request.ticket_key,
                "repo": request.repo,
                "previous_pr": previous_pr,
                "pr_url": previous_pr.get('pr_url'),
                "branch_name": previous_pr.get('branch_name'),
                "already_completed": True
            }
    except Exception as e:
        logger.warning(f"History check failed (continuing): {str(e)}")
        # Continue with normal workflow if history check fails
    
    # Check if multiple repos (comma-separated OR space-separated URLs)
    repo_input = request.repo.strip()
    
    # Try splitting by comma first
    repos = [r.strip() for r in repo_input.split(',') if r.strip()]
    
    # If only one repo after comma split, try splitting by space (for URL detection)
    if len(repos) == 1:
        # Look for patterns like "https://...repo1 https://...repo2"
        parts = repo_input.split()
        # Filter for parts that look like URLs
        potential_urls = [p.strip() for p in parts if p.startswith('http')]
        if len(potential_urls) > 1:
            repos = potential_urls
    
    # Route to multi-repo workflow if multiple repos detected
    if len(repos) > 1:
        logger.info(f"🤖 START: Multi-repo workflow - {len(repos)} repositories")
        try:
            # Get ticket details as dictionary
            from app.services.jira_service import JiraClient
            try:
                client = JiraClient()
                issue = client.get_issue(request.ticket_key)
                ticket_data = client.parse_issue(issue)
                description = ticket_data.get('description', '')
            except:
                # JIRA not configured or ticket not found, use empty description
                description = f"Ticket: {request.ticket_key}"
            
            # Create and run multi-repo workflow for each repo sequentially
            workflow = MultiRepoWorkflow(request.ticket_key, description)
            workflow.repos = [r if r.endswith('.git') else f"{r}.git" for r in repos]
            
            # Run the workflow for each repo (synchronously)
            results = asyncio.run(workflow.process_all_repos())
            
            logger.info(f"✅ Multi-repo processing completed: {len(repos)} repositories")
            
            # Store results and workflow for later reference
            sessions[session] = {
                "workflow": workflow,
                "ticket_key": request.ticket_key,
                "multi_repo": True,
                "repos": workflow.repos,
                "results": results,
                "generated_files": workflow.generated_files_by_repo
            }
            
            return {
                "success": True,
                "session": session,
                "ticket_key": request.ticket_key,
                "repos_processed": len(repos),
                "repos": workflow.repos,
                "results": results,
                "message": f"✅ Multi-repo workflow completed for {len(repos)} repositories",
                "total_repos": len(workflow.repos)
            }
        except Exception as e:
            error_msg = str(e)
            logger.error(f"❌ Multi-repo workflow error: {error_msg}")
            return JSONResponse(
                status_code=400,
                content={
                    "error": "Multi-repo workflow failed",
                    "message": error_msg,
                    "suggestion": "Verify JIRA ticket exists and all repository URLs are accessible."
                }
            )
    
    # Single repo workflow (original behavior)
    logger.info(f"🤖 START: Processing ticket_key={request.ticket_key}, repo={repos[0] if repos else 'NONE'}")

    if not repos:
        return JSONResponse(
            status_code=400,
            content={
                "error": "No repository provided",
                "message": "repo field is empty or contains only commas",
                "suggestion": "Provide a valid GitHub URL"
            }
        )

    try:
        # Get full workflow state, not just tuple
        from app.services.langgraph_workflow import run_workflow_with_graph
        workflow_state = run_workflow_with_graph(request.ticket_key, repos[0])
        
        patch = workflow_state.get('patch', '')
        path = workflow_state.get('repo_path', '')
        ticket_description = workflow_state.get('ticket_description', '')
        new_files = workflow_state.get('new_files', [])
        created_files = workflow_state.get('created_files', [])
        branch_name = workflow_state.get('branch_name', '')
        base_branch = workflow_state.get('base_branch', 'main')
        
        logger.info(f"✅ Workflow completed. Files: {len(created_files)}, Patch size: {len(patch)} chars")
        logger.info(f"   Branch: {branch_name} → {base_branch}")
        logger.info(f"   ⏸️  AWAITING APPROVAL - PR will be created after human review")
    except Exception as e:
        error_msg = str(e)
        logger.error(f"❌ Workflow error: {error_msg}")
        # Return proper error response with 400 status
        return JSONResponse(
            status_code=400,
            content={
                "error": "Workflow failed",
                "message": error_msg,
                "ticket_key": request.ticket_key,
                "repo": repos[0],
                "suggestion": "Verify JIRA ticket exists, repo is accessible, and credentials are correct."
            }
        )

    # Extract repo name from URL
    repo_name = repos[0].split("/")[-1].replace(".git", "")
    
    # Save patch to file
    patch_file = save_patch(patch, session, request.ticket_key, repo_name)

    sessions[session] = {
        "patch": patch,
        "path": path,
        "repo": repos[0],
        "ticket_key": request.ticket_key,
        "ticket_description": ticket_description,
        "patch_file": patch_file,
        "repo_name": repo_name,
        "new_files": new_files,
        "created_files": created_files,
        "branch_name": branch_name,
        "base_branch": base_branch,
        "workflow_state": workflow_state
    }

    logger.info(f"✅ Session {session} created with {len(created_files)} files")

    return {
        "success": True,
        "session": session,
        "patch": patch,
        "ticket_key": request.ticket_key,
        "ticket_description": ticket_description,
        "patch_file": patch_file,
        "new_files": new_files,
        "created_files": created_files,
        "branch_name": branch_name,
        "message": f"✅ Generated patch and {len(created_files)} new files! Ready for approval and PR creation."
    }


@app.post("/run-multi")
def run_multi(request: MultiRepoRequest):
    """
    Generate AI patches for MULTIPLE repositories from a single JIRA ticket.
    
    Request body:
    {
        "ticket_key": "KAN-8",
        "repos": [
            "https://github.com/owner/repo1.git",
            "https://github.com/owner/repo2.git"
        ]
    }
    
    This is the preferred way to handle multi-repo workflows.
    """
    from fastapi.responses import JSONResponse
    from app.services.multi_repo_workflow import MultiRepoWorkflow
    
    import logging
    logger = logging.getLogger(__name__)
    
    session = str(uuid4())
    
    if not request.repos or len(request.repos) == 0:
        return JSONResponse(
            status_code=400,
            content={
                "error": "No repositories provided",
                "message": "repos list is empty",
                "suggestion": "Provide at least one GitHub repository URL"
            }
        )
    
    logger.info(f"🤖 START: Multi-repo workflow - {len(request.repos)} repositories for {request.ticket_key}")
    
    try:
        # Get ticket details as dictionary
        from app.services.jira_service import JiraClient
        try:
            client = JiraClient()
            issue = client.get_issue(request.ticket_key)
            ticket_data = client.parse_issue(issue)
            description = ticket_data.get('description', '')
        except:
            # JIRA not configured or ticket not found, use empty description
            description = f"Ticket: {request.ticket_key}"
        
        # Create and configure workflow
        workflow = MultiRepoWorkflow(request.ticket_key, description)
        workflow.repos = [r if r.endswith('.git') else f"{r}.git" for r in request.repos]
        
        # Store in session
        sessions[session] = {
            "workflow": workflow,
            "ticket_key": request.ticket_key,
            "repos": workflow.repos,
            "multi_repo": True,
            "status": "generated"
        }
        
        logger.info(f"✅ Multi-repo session created: {session} with {len(workflow.repos)} repos")
        
        return {
            "success": True,
            "session": session,
            "ticket_key": request.ticket_key,
            "repo_count": len(workflow.repos),
            "repos": workflow.repos,
            "message": "Multi-repo workflow created. Use /api/workflow/multi-repo/start for full features with chat refinement.",
            "next_step": "POST /api/workflow/multi-repo/start to enable chat refinement"
        }
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"❌ Multi-repo setup error: {error_msg}")
        return JSONResponse(
            status_code=400,
            content={
                "error": "Multi-repo setup failed",
                "message": error_msg,
                "ticket_key": request.ticket_key,
                "repos_count": len(request.repos),
                "suggestion": "Verify JIRA ticket and repository URLs are accessible"
            }
        )


@app.post("/approve/{session}")
def approve(session: str):
    """
    Approve generated patch and new files, apply them, and optionally create PR.
    Handles BOTH single-repo and multi-repo sessions.
    """
    from fastapi.responses import JSONResponse
    import logging
    logger = logging.getLogger(__name__)
    
    if session not in sessions:
        return JSONResponse(
            status_code=404,
            content={"error": "Session not found", "session": session}
        )
    
    s = sessions[session]
    
    # Check if this is a multi-repo session
    if s.get("multi_repo"):
        # Multi-repo workflow approval
        results_summary = []
        total_prs_created = 0
        total_prs_failed = 0
        
        try:
            # Get repos from session
            repos = s.get("repos", [])
            workflow_results = s.get("results", {})
            generated_files = s.get("generated_files", {})
            
            logger.info(f"🤖 Approving {len(repos)} repos")
            
            for repo_url in repos:
                pr_result = {
                    "repo": repo_url,
                    "pr_status": "pending",
                    "pr": None,
                    "pr_error": None
                }
                
                # Get branch name and base branch from workflow results
                repo_result = workflow_results.get(repo_url, {})
                branch_name = repo_result.get("branch")
                base_branch = repo_result.get("base_branch", "main")
                
                # Validate branch was created
                if not branch_name or not str(branch_name).strip():
                    logger.warning(f"⚠️  No branch created for {repo_url}")
                    pr_result["pr_status"] = "failed"
                    pr_result["pr_error"] = "Workflow did not create a branch for this repository"
                    total_prs_failed += 1
                    results_summary.append(pr_result)
                    continue
                
                # Create PR using helper function
                pr, pr_error = create_pr_from_branch(repo_url, branch_name, s.get('ticket_key', ''), base_branch)
                
                if pr:
                    pr_result["pr"] = pr
                    pr_result["pr_status"] = "created"
                    total_prs_created += 1
                else:
                    pr_result["pr_status"] = "failed"
                    pr_result["pr_error"] = pr_error or "Unknown error"
                    total_prs_failed += 1
                
                results_summary.append(pr_result)
            
            logger.info(f"✅ PR Creation Summary: {total_prs_created} created, {total_prs_failed} failed")
            
            return {
                "status": "success",
                "message": f"✅ Multi-repo approval completed",
                "session": session,
                "multi_repo": True,
                "repos_processed": len(repos),
                "repos": repos,
                "prs_created": total_prs_created,
                "prs_failed": total_prs_failed,
                "results_summary": results_summary,
                "workflow_results": workflow_results,
                "note": f"✅ {total_prs_created} PRs created successfully" if total_prs_failed == 0 else f"⚠️ {total_prs_created} created, {total_prs_failed} failed"
            }
        
        except Exception as e:
            error_msg = str(e)
            logger.error(f"❌ Multi-repo approval error: {error_msg}")
            
            return JSONResponse(
                status_code=400,
                content={
                    "error": "Multi-repo approval failed",
                    "message": error_msg,
                    "session": session
                }
            )
            
            return JSONResponse(
                status_code=400,
                content={
                    "error": "Multi-repo approval failed",
                    "message": error_msg,
                    "session": session
                }
            )
    
    else:
        # Single-repo workflow approval
        if "repo" not in s:
            return JSONResponse(
                status_code=400,
                content={
                    "error": "Session data incomplete",
                    "message": "No repository data found in session",
                    "session": session
                }
            )
        
        # Check if there are actual changes to commit
        patch = s.get("patch", "")
        created_files = s.get("created_files", [])
        has_patch = patch and patch.strip()
        has_files = created_files and len(created_files) > 0
        
        # If no changes were generated, inform user instead of creating empty PR
        if not has_patch and not has_files:
            logger.info(f"ℹ️ No changes generated for this ticket")
            return {
                "status": "no_changes",
                "message": "📌 No Changes Generated\n\nThis JIRA ticket appears to have been already implemented or the required files already exist in the repository.\n\nThis is likely because:\n1. The same ticket has been run before (previous PR created)\n2. The files are already present in your codebase\n3. The LLM determined no additional changes were needed\n\n💡 If you need to regenerate, try:\n- Deleting the files from the repo first, or\n- Running with a different branch name in settings",
                "session": session,
                "ticket_key": s.get("ticket_key"),
                "repo": s.get("repo"),
                "prs_created": 0,
                "prs_failed": 0,
                "results_summary": []
            }
        
        logger.info(f"✅ [HUMAN APPROVED] Creating PR for approval...")
        
        # Create PR using the branch that was pushed during workflow
        branch_name = s.get("branch_name")
        base_branch = s.get("base_branch", "main")
        
        # Validate branch was created during workflow
        if not branch_name or not str(branch_name).strip():
            logger.error(f"❌ Branch name is None - workflow did not create a branch")
            return JSONResponse(
                status_code=400,
                content={
                    "error": "Branch creation failed",
                    "message": "Workflow did not create a branch. This usually means the workflow encountered an error during branch creation.",
                    "session": session,
                    "suggestion": "Check workflow logs for errors in the commit/push step",
                    "workflow_state": s.get("workflow_state", {})
                }
            )
        
        pr, pr_error = create_pr_from_branch(
            s["repo"],
            branch_name,
            s.get('ticket_key', ''),
            base_branch
        )
        
        if pr:
            logger.info(f"✅ PR created successfully!")
            
            # Save to workflow history for future reference
            try:
                from app.core.workflow_history import save_completed_workflow
                save_completed_workflow(
                    ticket_key=s.get('ticket_key', ''),
                    repo_url=s.get("repo", ""),
                    pr_number=pr.get('number', 0),
                    pr_url=pr.get('html_url', ''),
                    branch_name=branch_name,
                    files_created=len(s.get("created_files", []))
                )
                logger.info(f"✅ Saved workflow to history")
            except Exception as e:
                logger.warning(f"Failed to save to history: {str(e)}")
            
            # Format response consistently with multi-repo
            pr_result = {
                "repo": pr.get('head', {}).get('repo', {}).get('full_name', s.get("repo", "repository")),
                "pr_status": "created",
                "pr": pr,
                "pr_error": None
            }
            
            return {
                "status": "success",
                "message": "✅ PR Created and Ready for Review!",
                "session": session,
                "multi_repo": False,
                "results_summary": [pr_result],
                "prs_created": 1,
                "prs_failed": 0,
                "pr": pr,
                "pr_url": pr.get('html_url'),
                "pr_number": pr.get('number'),
                "files_created": len(s["created_files"]),
                "created_files": s["created_files"]
            }
        else:
            logger.error(f"❌ PR creation failed: {pr_error}")
            return JSONResponse(
                status_code=400,
                content={
                    "error": "PR creation failed",
                    "message": pr_error,
                    "session": session,
                    "branch": branch_name,
                    "repo": s["repo"],
                    "suggestion": "Verify GitHub token, repository access, and that branch is properly pushed"
                }
            )



# ============================================================
# Q&A ENDPOINTS - Knowledge Base Question Answering
# ============================================================

@app.post("/ask")
def ask_question(request: AskQuestionRequest):
    """
    Ask a question about repository code or JIRA tickets.
    Combines RAG retrieval with JIRA context for comprehensive answers.
    """
    try:
        # Validate input
        if not request.question or not request.question.strip():
            return {
                "status": "error",
                "message": "Question cannot be empty",
                "code": "EMPTY_QUESTION"
            }
        
        if not request.repo_name and not request.ticket_key:
            return {
                "status": "error",
                "message": "Must provide either repo_name or ticket_key",
                "code": "MISSING_CONTEXT"
            }
        
        # Get or create session
        session = None
        if request.session_id:
            session = qa_sessions.get(request.session_id)
        
        # If no session, create new one
        if not session:
            session_id = str(uuid4())
            session = QASession(
                session_id=session_id,
                repo_name=request.repo_name,
                ticket_key=request.ticket_key
            )
            qa_sessions[session_id] = session
        
        logger.info(f"â“ Question: {request.question}")
        if request.repo_name:
            logger.info(f"   ðŸ“š Repository: {request.repo_name}")
        if request.ticket_key:
            logger.info(f"   ðŸŽ« Ticket: {request.ticket_key}")
        
        # Get answer
        answer = answer_question(
            question=request.question,
            repo_name=request.repo_name,
            ticket_key=request.ticket_key,
            session=session
        )
        
        return {
            "status": "success",
            "session_id": session.session_id,
            "question": request.question,
            "answer": answer,
            "context": {
                "repo_name": request.repo_name,
                "ticket_key": request.ticket_key
            },
            "message_count": len(session.messages)
        }
    
    except Exception as e:
        logger.error(f"âŒ Error answering question: {str(e)}")
        return {
            "status": "error",
            "message": str(e),
            "code": "ANSWER_ERROR"
        }


@app.post("/ask/repo")
def ask_repo_question(request: AskRepoRequest):
    """Ask a question specifically about a repository"""
    try:
        if not request.question or not request.question.strip():
            return {"status": "error", "message": "Question cannot be empty"}
        
        # Get or create session
        session = None
        if request.session_id:
            session = qa_sessions.get(request.session_id)
        
        if not session:
            session_id = str(uuid4())
            session = QASession(session_id=session_id, repo_name=request.repo_name)
            qa_sessions[session_id] = session
        
        logger.info(f"â“ Repo Question: {request.question}")
        logger.info(f"   ðŸ“š Repository: {request.repo_name}")
        
        # Get answer
        answer = ask_about_repo(request.question, request.repo_name, session=session)
        
        return {
            "status": "success",
            "session_id": session.session_id,
            "question": request.question,
            "answer": answer,
            "repo_name": request.repo_name,
            "message_count": len(session.messages)
        }
    
    except Exception as e:
        logger.error(f"âŒ Error: {str(e)}")
        return {"status": "error", "message": str(e)}


@app.post("/ask/ticket")
def ask_ticket_question(request: AskTicketRequest):
    """Ask a question specifically about a JIRA ticket"""
    try:
        if not request.question or not request.question.strip():
            return {"status": "error", "message": "Question cannot be empty"}
        
        # Get or create session
        session = None
        if request.session_id:
            session = qa_sessions.get(request.session_id)
        
        if not session:
            session_id = str(uuid4())
            session = QASession(session_id=session_id, ticket_key=request.ticket_key)
            qa_sessions[session_id] = session
        
        logger.info(f"â“ Ticket Question: {request.question}")
        logger.info(f"   ðŸŽ« Ticket: {request.ticket_key}")
        
        # Get answer
        answer = ask_about_ticket(request.question, request.ticket_key, session=session)
        
        return {
            "status": "success",
            "session_id": session.session_id,
            "question": request.question,
            "answer": answer,
            "ticket_key": request.ticket_key,
            "message_count": len(session.messages)
        }
    
    except Exception as e:
        logger.error(f"âŒ Error: {str(e)}")
        return {"status": "error", "message": str(e)}


@app.get("/ask/session/{session_id}")
def get_qa_session(session_id: str):
    """Get conversation history for a Q&A session"""
    session = qa_sessions.get(session_id)
    
    if not session:
        return {
            "status": "error",
            "message": f"Session {session_id} not found"
        }
    
    return {
        "status": "success",
        "session_id": session_id,
        "created_at": session.created_at.isoformat(),
        "updated_at": session.updated_at.isoformat(),
        "context": {
            "repo_name": session.repo_name,
            "ticket_key": session.ticket_key
        },
        "messages": [
            {
                "role": msg["role"],
                "content": msg["content"],
                "timestamp": msg["timestamp"].isoformat()
            }
            for msg in session.messages
        ],
        "message_count": len(session.messages)
    }


@app.post("/ask/session/{session_id}/continue")
def continue_qa_session(session_id: str, request: AskQuestionRequest):
    """Continue a Q&A conversation in an existing session"""
    session = qa_sessions.get(session_id)
    
    if not session:
        return {
            "status": "error",
            "message": f"Session {session_id} not found"
        }
    
    try:
        # Get answer using existing session context
        answer = answer_question(
            question=request.question,
            repo_name=session.repo_name,
            ticket_key=session.ticket_key,
            session=session
        )
        
        return {
            "status": "success",
            "session_id": session_id,
            "question": request.question,
            "answer": answer,
            "message_count": len(session.messages)
        }
    
    except Exception as e:
        logger.error(f"âŒ Error: {str(e)}")
        return {"status": "error", "message": str(e)}


@app.delete("/ask/session/{session_id}")
def clear_qa_session(session_id: str):
    """Clear a Q&A session history"""
    if session_id in qa_sessions:
        del qa_sessions[session_id]
        return {
            "status": "success",
            "message": f"Session {session_id} cleared"
        }
    else:
        return {
            "status": "error",
            "message": f"Session {session_id} not found"
        }


# ==================== AUTO-INDEXING ENDPOINTS ====================

class IndexRepoRequest(BaseModel):
    """Request model for repository indexing"""
    repo_url: str
    repo_name: Optional[str] = None


@app.get("/index/repo/check/{repo_name}")
def check_repository_indexed(repo_name: str):
    """
    Check if a repository is already indexed
    
    Returns:
        - is_indexed: bool (whether repo is indexed)
        - chunk_count: int (number of code chunks if indexed)
    """
    from app.services.qa_service import check_repo_indexed
    
    try:
        is_indexed, chunk_count = check_repo_indexed(repo_name)
        return {
            "status": "success",
            "repo_name": repo_name,
            "is_indexed": is_indexed,
            "chunk_count": chunk_count
        }
    except Exception as e:
        logger.error(f"❌ Error checking repository: {str(e)}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/index/repo")
def index_repository(request: IndexRepoRequest):
    """
    Manually trigger repository indexing
    
    Workflow:
    1. Checks if repo is already indexed (skips if yes)
    2. Clones repository from GitHub URL
    3. Indexes all supported code files
    4. Stores embeddings in database
    
    Returns:
        - indexed: bool
        - chunk_count: int
        - status: str (description of what happened)
    """
    from app.services.qa_service import get_or_index_repo
    
    if not request.repo_url or not request.repo_name:
        return {
            "status": "error",
            "message": "Both repo_url and repo_name are required"
        }
    
    try:
        logger.info(f"📥 Indexing repository: {request.repo_name}")
        logger.info(f"   URL: {request.repo_url}")
        
        result = get_or_index_repo(
            repo_url=request.repo_url,
            repo_name=request.repo_name
        )
        
        return {
            "status": "success",
            **result
        }
    
    except TimeoutError as e:
        logger.error(f"⏱️  Timeout: {str(e)}")
        return {
            "status": "error",
            "message": f"Repository indexing timed out: {str(e)}"
        }
    except ValueError as e:
        logger.error(f"❌ Invalid input: {str(e)}")
        return {
            "status": "error",
            "message": str(e)
        }
    except Exception as e:
        logger.error(f"❌ Indexing error: {str(e)}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/ask/repo/auto")
def ask_with_auto_index(request: dict):
    """
    Ask a question about a repository with automatic indexing
    
    Workflow:
    1. Check if repo is indexed
    2. If not indexed: Clone and index automatically
    3. Answer the question using indexed content
    
    Request body:
    {
        "question": "What does this repo do?",
        "repo_url": "https://github.com/user/repo.git",
        "repo_name": "repo",
        "session_id": "optional-session-id"
    }
    """
    from app.services.qa_service import get_or_index_repo, answer_question, QASession
    
    question = request.get("question", "")
    repo_url = request.get("repo_url", "")
    repo_name = request.get("repo_name", "")
    session_id = request.get("session_id", None)
    
    if not question or not repo_url:
        return {
            "status": "error",
            "message": "Both 'question' and 'repo_url' are required"
        }
    
    if not repo_name:
        # Extract repo name from URL if not provided
        import re
        match = re.search(r'/([^/]+?)(\.git)?$', repo_url)
        if match:
            repo_name = match.group(1)
        else:
            return {
                "status": "error",
                "message": "Could not extract repository name from URL"
            }
    
    try:
        logger.info(f"🚀 Auto-indexing workflow started")
        logger.info(f"   Repository: {repo_name}")
        logger.info(f"   URL: {repo_url}")
        
        # Auto-index if needed
        index_result = get_or_index_repo(repo_url, repo_name)
        logger.info(f"✅ Repository ready: {index_result['status']}")
        
        # Get or create session
        if not session_id:
            session_id = str(uuid4())
        
        if session_id not in qa_sessions:
            qa_sessions[session_id] = QASession(session_id, repo_name=repo_name)
        
        session = qa_sessions[session_id]
        
        # Answer the question
        logger.info(f"💭 Generating answer...")
        answer = answer_question(
            question=question,
            repo_name=repo_name,
            session=session
        )
        
        return {
            "status": "success",
            "session_id": session_id,
            "question": question,
            "answer": answer,
            "indexed": index_result["indexed"],
            "chunk_count": index_result["chunk_count"],
            "repo_name": repo_name
        }
    
    except TimeoutError:
        return {
            "status": "error",
            "message": "Repository indexing timed out (5 minutes). Repository may be very large."
        }
    except Exception as e:
        logger.error(f"❌ Error: {str(e)}")
        return {
            "status": "error",
            "message": str(e)
        }

