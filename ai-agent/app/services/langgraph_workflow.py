"""
LangGraph-based workflow for AI Code Agent.
Uses nodes (steps) and edges (transitions) for robust orchestration.
"""

import os
import requests
from typing import TypedDict, Optional, List
from langgraph.graph import StateGraph, END
from app.services.repo_manager import clone_repo
from app.rag.indexer import index_repo
from app.rag.retriever import retrieve
from app.llm.groq_client import generate
from app.services.jira_service import get_jira_ticket
from app.services.file_handler import create_new_files


class WorkflowState(TypedDict):
    """State that flows through the workflow nodes"""
    ticket_key: str
    repo_url: str
    ticket_description: Optional[str]
    repo_path: Optional[str]
    context: Optional[List[str]]
    patch: Optional[str]
    new_files: Optional[List]
    created_files: Optional[List]
    patches_applied: Optional[bool]
    branch_name: Optional[str]
    base_branch: Optional[str]
    commit_hash: Optional[str]
    pr_url: Optional[str]
    human_approval: Optional[bool]
    error: Optional[str]
    status: str


def node_fetch_jira_ticket(state: WorkflowState) -> WorkflowState:
    """Node: Fetch JIRA ticket details"""
    try:
        print(f"[JIRA] Node: Fetching JIRA ticket {state['ticket_key']}...")
        ticket_description = get_jira_ticket(state['ticket_key'])
        state['ticket_description'] = ticket_description
        state['status'] = "ticket_fetched"
        print(f"   [OK] Ticket fetched: {len(ticket_description)} chars")
        return state
    except Exception as e:
        state['error'] = f"Failed to fetch JIRA ticket: {str(e)}"
        state['status'] = "failed"
        print(f"   [FAIL] Error: {state['error']}")
        return state


def node_clone_repository(state: WorkflowState) -> WorkflowState:
    """Node: Clone repository"""
    try:
        print(f"[CLONE] Node: Cloning repository {state['repo_url']}...")
        path = clone_repo(state['repo_url'])
        state['repo_path'] = path
        state['status'] = "repo_cloned"
        print(f"   [OK] Repo cloned to: {path}")
        return state
    except Exception as e:
        state['error'] = f"Failed to clone repository: {str(e)}"
        state['status'] = "failed"
        print(f"   [FAIL] Error: {state['error']}")
        return state


def node_index_repository(state: WorkflowState) -> WorkflowState:
    """Node: Index repository code with embeddings"""
    try:
        print(f"[INDEX] Node: Indexing repository code...")
        index_repo(state['repo_path'], state['repo_url'])
        state['status'] = "repo_indexed"
        print(f"   [OK] Repository indexed")
        return state
    except Exception as e:
        state['error'] = f"Failed to index repository: {str(e)}"
        state['status'] = "failed"
        print(f"   [FAIL] Error: {state['error']}")
        return state


def node_retrieve_context(state: WorkflowState) -> WorkflowState:
    """Node: Retrieve relevant code chunks using RAG"""
    try:
        print(f"[RETRIEVE] Node: Retrieving context from indexed codebase...")
        
        if not state.get('ticket_description'):
            print(f"   ⚠️  No ticket description available, skipping context retrieval")
            state['context'] = []
            state['status'] = "context_retrieved"
            return state
        
        # Retrieve relevant code chunks from the repository
        context = retrieve(state['ticket_description'], top_k=15, max_results=8)
        
        if not context:
            print(f"   ⚠️  No matching code chunks found in repository")
            print(f"      Make sure the repository is indexed and contains relevant files")
            state['context'] = []
        else:
            state['context'] = context
            print(f"   ✅ Retrieved {len(context)} relevant code chunks:")
            for idx, chunk in enumerate(context, 1):
                chunk_preview = chunk.replace('\n', ' ')[:60]
                print(f"      {idx}. {chunk_preview}...")
        
        state['status'] = "context_retrieved"
        return state
    except Exception as e:
        state['error'] = f"Failed to retrieve context: {str(e)}"
        state['status'] = "failed"
        print(f"   [FAIL] Error: {state['error']}")
        import traceback
        print(f"   {traceback.format_exc()}")
        return state


def node_generate_code(state: WorkflowState) -> WorkflowState:
    """Node: Generate patch and new files using LLM"""
    try:
        print(f"[LLM] Node: Generating code with LLM...")
        
        context_str = ""
        if state.get('context'):
            print(f"   📊 Retrieved {len(state['context'])} context chunks from RAG")
            context_str = "\n---\n".join(state['context'])
        
        # Build ELITE production-ready code generation prompt
        elite_system_prompt = """
You are an ELITE tier-1 Python architect with 15+ years experience at Google, Meta, and Microsoft.
Your code is deployed to millions of users daily. Production systems depend on your code quality.

CRITICAL: Code that violates ANY standard below will be REJECTED. NO EXCEPTIONS. NO SHORTCUTS.
"""
        
        elite_task_prompt = f"""
=== JIRA TICKET REQUIREMENT ===
{state.get('ticket_description', 'No ticket description available')}

=== EXISTING CODE CONTEXT ===
{context_str if context_str else 'No existing code. Generate complete, fresh implementation.'}

=== MANDATORY CODE STANDARDS (ABSOLUTE REQUIREMENTS) ===

VIOLATION = AUTOMATIC REJECTION

STANDARD 1: EVERY FUNCTION MUST HAVE ALL OF THESE
────────────────────────────────────────────────
✓ Type hints on ALL parameters and return value
✓ Full docstring: summary + detailed description + Args + Returns + Raises section
✓ Explicit error handling (name specific exceptions)
✓ Logging for important operations and errors
✓ Input validation for public functions
✓ No print() statements anywhere

EXAMPLE - PRODUCTION QUALITY:
```python
def validate_and_save_user(
    user_data: dict,
    db_connection: DatabaseConnection
) -> int:
    Validate user input and save to database, returning the new user ID.
    
    This function performs comprehensive validation of user data including
    email format, name length, and age requirements before attempting
    database insertion. All errors are logged appropriately.
    
    Args:
        user_data: Dictionary containing 'name', 'email', 'age' keys.
                   Name must be 1-100 chars, email must be valid format,
                   age must be 18-120.
        db_connection: Active database connection instance.
    
    Returns:
        Integer ID of newly created user (>0)
    
    Raises:
        ValueError: If any input validation fails (invalid email, age, name)
        DatabaseError: If database insert fails for any reason
        TypeError: If parameter types are incorrect
    
    # Validate inputs
    if not isinstance(user_data, dict):
        raise TypeError(f"user_data must be dict, got {{type(user_data).__name__}}")
    if not isinstance(db_connection, DatabaseConnection):
        raise TypeError("Invalid db_connection")
    
    name = user_data.get('name', '').strip()
    email = user_data.get('email', '').strip()
    age = user_data.get('age')
    
    if not name or len(name) > 100:
        logger.warning(f"Invalid name: {{name}}")
        raise ValueError(f"Name must be 1-100 chars, got {{len(name)}}")
    
    if not _is_valid_email(email):
        logger.warning(f"Invalid email: {{email}}")
        raise ValueError(f"Email format invalid: {{email}}")
    
    if not isinstance(age, int) or age < 18 or age > 120:
        logger.warning(f"Invalid age: {{age}}")
        raise ValueError(f"Age must be 18-120, got {{age}}")
    
    try:
        logger.info(f"Attempting to save user: {{name}} ({{email}})")
        user_id = db_connection.insert_user({{
            'name': name,
            'email': email,
            'age': age
        }})
        logger.info(f"User saved successfully with ID: {{user_id}}")
        return user_id
    except DatabaseError as e:
        logger.error(f"Database error while saving user: {{str(e)}}")
        raise
    except Exception as e:
        logger.exception(f"Unexpected error: {{str(e)}}")
        raise DatabaseError(f"Failed to save user: {{str(e)}}")
```

EXAMPLE - WHAT NOT TO DO (WILL BE REJECTED):
```python
def save_user(data, db):  # NO type hints!
    return db.insert(data)  # NO docstring, NO validation, NO error handling, NO logging!
```

STANDARD 2: EVERY MODULE/FILE MUST HAVE THESE
──────────────────────────────────────────────
✓ Module docstring at TOP explaining the module's purpose
✓ Imports organized: stdlib → third-party → local (3 groups with blank lines)
✓ Constants in UPPERCASE at module level
✓ Logger setup: logger = logging.getLogger(__name__)
✓ NO print() statements
✓ NO from import * statements
✓ Proper __all__ for public exports

EXAMPLE - PRODUCTION MODULE:
```python
Module: app.services.user_service
Purpose: Handle all user-related operations including CRUD, validation,
         authentication, and profile management. All operations include
         comprehensive error handling and structured logging.

import logging
from typing import List, Optional, Dict
from datetime import datetime

import requests
from sqlalchemy.orm import Session

from app.config import settings
from app.models import User
from app.exceptions import UserNotFoundError, InvalidUserError

logger = logging.getLogger(__name__)

DEFAULT_PAGE_SIZE = 50
MAX_NAME_LENGTH = 100
MIN_PASSWORD_LENGTH = 8

__all__ = ['UserService', 'get_user_by_id', 'create_user', 'delete_user']

class UserService:
    def __init__(self, db_session: Session) -> None:
        Initialize UserService with database session.
        ...
```

STANDARD 3: EVERY CLASS MUST HAVE THESE
────────────────────────────────────────
✓ Class docstring explaining purpose, usage, and attributes
✓ __init__ with type hints and comprehensive docstring
✓ ALL methods have complete docstrings + type hints + error handling
✓ Private methods prefixed with underscore (_method_name)
✓ Proper initialization validation
✓ Clear separation between public and private interfaces

STANDARD 4: TESTS MUST BE PROFESSIONAL
───────────────────────────────────────
✓ Descriptive test function names (test_<feature>_<scenario>_<expected>)
✓ Each test has docstring explaining what it tests
✓ Test both success and failure scenarios
✓ Use proper assertions (assertRaises for exceptions)
✓ Mock external dependencies
✓ No hardcoded values outside test setup

EXAMPLE - PROFESSIONAL TEST:
```python
def test_validate_and_save_user_with_valid_data_returns_positive_id() -> None:
    Test that valid user data is saved and returns positive integer ID.
    
    Given: Valid user data with all required fields
    When: validate_and_save_user is called
    Then: Should return positive integer ID and log success
    
    mock_db = create_mock_db()
    user_data = {{
        'name': 'John Doe',
        'email': 'john@example.com',
        'age': 30
    }}
    result = validate_and_save_user(user_data, mock_db)
    assert isinstance(result, int), "Result must be integer"
    assert result > 0, "User ID must be positive"
    mock_db.insert_user.assert_called_once()

def test_validate_and_save_user_with_invalid_email_raises_value_error() -> None:
    Test that invalid email raises ValueError with appropriate message.
    
    mock_db = create_mock_db()
    user_data = {{
        'name': 'John Doe',
        'email': 'invalid-email',  # Invalid format
        'age': 30
    }}
    with pytest.raises(ValueError) as exc_info:
        validate_and_save_user(user_data, mock_db)
    assert 'Email format invalid' in str(exc_info.value)
    mock_db.insert_user.assert_not_called()
```

STANDARD 5: README MUST INCLUDE
────────────────────────────────
✓ Project purpose and what problem it solves
✓ Project structure diagram/explanation
✓ Setup instructions (step-by-step)
✓ Configuration/environment variables documented
✓ How to run the application
✓ How to run tests
✓ API endpoints listed (if applicable)
✓ Common issues and solutions
✓ Contributing guidelines

STANDARD 6: ERROR HANDLING REQUIREMENTS
─────────────────────────────────────────
✓ NEVER use bare except: or except Exception
✓ ALWAYS use specific exception types
✓ Always log before raising
✓ Provide descriptive error messages
✓ Include context in error messages

BAD:
```python
try:
    do_something()
except:
    pass
```

GOOD:
```python
try:
    do_something()
except ValueError as e:
    logger.error(f"Invalid value provided: {{str(e)}}")
    raise ValueError(f"Configuration error: {{str(e)}}")
except DatabaseError as e:
    logger.exception(f"Database operation failed")
    raise
```

=== YOUR CRITICAL TASK ===

1. **ANALYZE** the ticket requirements completely
2. **GENERATE** production-ready files (not generic boilerplate)
3. **VERIFY** each file against ALL standards above
4. **NEVER** skip error handling, validation, or logging
5. **ENFORCE** type hints on EVERY function
6. **ENSURE** comprehensive docstrings on EVERY function/class
7. **INCLUDE** proper unit tests that test both success and failure paths
8. **CREATE** a complete README with setup and usage instructions

If any standard is violated, REGENERATE immediately.

=== RESPONSE FORMAT (STRICT JSON) ===

{{
    "analysis": "Detailed explanation of what you generated and how you met EACH quality standard",
    "compliance_verification": {{
        "type_hints_complete": true,
        "docstrings_complete": true,
        "error_handling_specific": true,
        "logging_everywhere": true,
        "no_print_statements": true,
        "constants_in_uppercase": true,
        "tests_comprehensive": true,
        "imports_organized": true,
        "readme_complete": true
    }},
    "patch": "git diff (empty if no mods)",
    "new_files": [
        {{
            "path": "path/to/file.py",
            "content": "COMPLETE production-grade code - fully escaped for JSON"
        }}
    ]
}}

=== BEGIN GENERATION ===

Analyze ticket and generate PROFESSIONAL, PRODUCTION-READY code following EVERY standard above.
"""
        
        # Combine prompts and call LLM with elite standards
        combined_elite_prompt = elite_system_prompt + "\n\n" + elite_task_prompt
        patch, new_files = generate(combined_elite_prompt, context_str)
        
        # Ensure new_files is a list
        if not isinstance(new_files, list):
            new_files = []
        
        # Validate that we generated something
        has_patch = patch and patch.strip()
        has_files = new_files and len(new_files) > 0
        
        if not has_patch and not has_files:
            print(f"   ⚠️  WARN: LLM generated no code changes")
            print(f"   💡 TIP: Check LLM response format, or this might be planning-only ticket")
            state['patch'] = ""
            state['new_files'] = []
            state['status'] = "code_generated"
        else:
            state['patch'] = patch if patch else ""
            state['new_files'] = new_files
            state['status'] = "code_generated"
            
            if has_patch:
                print(f"   ✅ Generated patch ({len(patch)} chars)")
            if has_files:
                print(f"   ✅ Generated {len(new_files)} new files:")
                for f in new_files:
                    fpath = f.get("path", "unknown")
                    fsize = len(f.get("content", ""))
                    print(f"      📄 {fpath} ({fsize} chars)")
        
        return state
    except Exception as e:
        state['error'] = f"Failed to generate code: {str(e)}"
        state['status'] = "failed"
        print(f"   [FAIL] Error: {state['error']}")
        import traceback
        print(f"   {traceback.format_exc()}")
        return state


def node_apply_patches(state: WorkflowState) -> WorkflowState:
    """Node: Apply git patches to existing files"""
    try:
        print(f"[PATCH] Node: Applying patches to existing files...")
        
        if not state['patch'] or not state['patch'].strip():
            print(f"   [SKIP] No patches to apply")
            state['patches_applied'] = False
            return state
        
        if not state['repo_path']:
            print(f"   [WARN]  No repository path, skipping patch apply")
            state['patches_applied'] = False
            return state
        
        # Save patch to file and apply with git
        import subprocess
        patch_file = os.path.join(state['repo_path'], ".agent_patch.diff")
        
        with open(patch_file, 'w', encoding='utf-8') as f:
            f.write(state['patch'])
        
        # Apply patch using git apply
        result = subprocess.run(
            ['git', 'apply', patch_file],
            cwd=state['repo_path'],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            print(f"   [OK] Patches applied successfully")
            state['patches_applied'] = True
        else:
            print(f"   [WARN]  Patch apply returned code {result.returncode}: {result.stderr}")
            state['patches_applied'] = False
        
        return state
    except Exception as e:
        print(f"   [WARN]  Error applying patches: {str(e)}")
        state['patches_applied'] = False
        return state


def node_create_files(state: WorkflowState) -> WorkflowState:
    """Node: Create new files in the repository"""
    try:
        print(f"[CREATE] Node: Creating new files...")
        
        if not state['new_files'] or len(state['new_files']) == 0:
            print(f"   [SKIP] No new files to create")
            state['created_files'] = []
            state['status'] = "files_created"
            return state
        
        created_files = create_new_files(state['repo_path'], state['new_files'])
        state['created_files'] = created_files
        state['status'] = "files_created"
        print(f"   [OK] Created {len(created_files)} new files")
        return state
    except Exception as e:
        state['error'] = f"Failed to create files: {str(e)}"
        state['status'] = "failed"
        print(f"   [FAIL] Error: {state['error']}")
        return state


def node_commit_and_push(state: WorkflowState) -> WorkflowState:
    """Node: Commit changes and push to repository"""
    try:
        print(f"[COMMIT] Node: Committing and pushing changes...")
        
        if not state['repo_path']:
            print(f"   [WARN]  No repository path")
            return state
        
        import subprocess
        import time
        
        # ALWAYS create feature branch for PR review (even if no changes)
        timestamp = int(time.time() * 1000)  # milliseconds for uniqueness
        branch_name = f"ai-patch-{state['ticket_key'].lower()}-{timestamp}"
        state['branch_name'] = branch_name
        
        # Detect default branch before creating new branch
        default_branch = get_default_branch(state['repo_path'])
        state['base_branch'] = default_branch
        print(f"   [DETECT] Default branch detected: {default_branch}")
        
        # Check out base branch first
        checkout_base = subprocess.run(
            ['git', 'checkout', default_branch],
            cwd=state['repo_path'],
            capture_output=True,
            text=True
        )
        
        if checkout_base.returncode != 0:
            print(f"   [WARN]  Could not checkout {default_branch}: {checkout_base.stderr}")
        
        # Pull latest changes from origin
        pull = subprocess.run(
            ['git', 'pull', 'origin', default_branch],
            cwd=state['repo_path'],
            capture_output=True,
            text=True
        )
        
        if pull.returncode != 0:
            print(f"   [INFO]  (Pull may fail if first run - continuing)")
        
        # Create branch (always, for PR)
        checkout = subprocess.run(
            ['git', 'checkout', '-b', branch_name],
            cwd=state['repo_path'],
            capture_output=True,
            text=True
        )
        
        if checkout.returncode != 0:
            print(f"   [WARN]  Failed to create branch: {checkout.stderr}")
            return state
        
        print(f"   [OK] Branch created: {branch_name}")
        
        # Check if there are any actual changes
        status = subprocess.run(
            ['git', 'status', '--porcelain'],
            cwd=state['repo_path'],
            capture_output=True,
            text=True
        )
        
        has_changes = bool(status.stdout.strip())
        
        if has_changes:
            # Stage changes
            subprocess.run(
                ['git', 'add', '.'],
                cwd=state['repo_path'],
                capture_output=True
            )
            
            # Commit
            commit_msg = f"AI: Implement {state['ticket_key']} - Generated patches and files"
            result = subprocess.run(
                ['git', 'commit', '-m', commit_msg],
                cwd=state['repo_path'],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                print(f"   [OK] Changes committed")
                # Get commit hash
                hash_result = subprocess.run(
                    ['git', 'rev-parse', 'HEAD'],
                    cwd=state['repo_path'],
                    capture_output=True,
                    text=True
                )
                state['commit_hash'] = hash_result.stdout.strip()
            else:
                print(f"   [WARN] Commit failed: {result.stderr}")
        else:
            # No changes to commit, but create empty commit anyway  
            print(f"   [INFO] No changes detected, creating empty commit for review")
            commit_msg = f"AI: Implement {state['ticket_key']} - Review requested (no file changes)"
            result = subprocess.run(
                ['git', 'commit', '--allow-empty', '-m', commit_msg],
                cwd=state['repo_path'],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                print(f"   [OK] Empty commit created for review")
                hash_result = subprocess.run(
                    ['git', 'rev-parse', 'HEAD'],
                    cwd=state['repo_path'],
                    capture_output=True,
                    text=True
                )
                state['commit_hash'] = hash_result.stdout.strip()
            else:
                print(f"   [WARN] Empty commit failed: {result.stderr}")
        
        # Push to remote
        print(f"   [PUSH] Pushing to remote...")
        push_result = subprocess.run(
            ['git', 'push', '-u', 'origin', branch_name],
            cwd=state['repo_path'],
            capture_output=True,
            text=True
        )
        
        if push_result.returncode == 0:
            print(f"   [OK] Pushed to origin/{branch_name}")
            state['status'] = "pushed"
            return state
        else:
            print(f"   [WARN] Push failed: {push_result.stderr}")
            return state
            
    except Exception as e:
        state['error'] = f"Failed to commit/push: {str(e)}"
        state['status'] = "failed"
        print(f"   [FAIL] Error: {state['error']}")
        return state


def node_create_pr(state: WorkflowState) -> WorkflowState:
    """Node: Create pull request on GitHub"""
    try:
        print(f"[PR] Node: Creating pull request...")
        
        if not state['branch_name']:
            print(f"   [WARN]  No branch name available")
            return state
        
        # Check if there are any changes to PR
        if not state['patches_applied'] and not state['created_files']:
            print(f"   [SKIP] No changes to create PR for")
            return state
        
        # Extract repo owner/name from URL
        import re
        repo_match = re.search(r'github\.com[:/]([^/]+)/(.+?)(\.git)?$', state['repo_url'])
        if not repo_match:
            print(f"   [WARN]  Could not parse GitHub repo URL: {state['repo_url']}")
            return state
        
        owner = repo_match.group(1)
        repo = repo_match.group(2).replace('.git', '')
        full_repo = f"{owner}/{repo}"
        
        print(f"   [INFO] Target repo: {full_repo}")
        print(f"   [BRANCH] Branch: {state['branch_name']}")
        
        # Try to create PR using GitHub API
        try:
            from app.core.config import settings
            
            if not settings.github_token:
                print(f"   ℹ️  GitHub token not configured")
                print(f"   [TIP] To auto-create PRs, set GITHUB_TOKEN environment variable")
                return state
            
            pr_data = {
                "title": f"[AI] {state['ticket_key']}: AI-Generated Implementation",
                "body": f"Automated implementation from JIRA ticket {state['ticket_key']}\n\nFiles: {len(state['created_files']) if state['created_files'] else 0} created",
                "head": state['branch_name'],
                "base": state.get('base_branch', 'main')
            }
            
            url = f"https://api.github.com/repos/{full_repo}/pulls"
            headers = {
                "Authorization": f"token {settings.github_token}",
                "Accept": "application/vnd.github.v3+json"
            }
            
            print(f"   [API] Calling GitHub API...")
            response = requests.post(url, json=pr_data, headers=headers, timeout=10)
            
            if response.status_code in [200, 201]:
                pr_response = response.json()
                state['pr_url'] = pr_response.get('html_url')
                pr_number = pr_response.get('number')
                print(f"   [OK] PR created: #{pr_number}")
                print(f"   [URL] URL: {state['pr_url']}")
            else:
                error_msg = response.text
                print(f"   [FAIL] PR creation failed (HTTP {response.status_code})")
                
                # Parse GitHub error response
                try:
                    error_json = response.json()
                    if error_json.get('message'):
                        print(f"   Error: {error_json['message']}")
                    if error_json.get('errors'):
                        for err in error_json['errors']:
                            print(f"   - {err.get('field')}: {err.get('code')}")
                except:
                    pass
                
                print(f"   [TIP] Possible solutions:")
                print(f"   - Ensure branch is pushed: git push -u origin {state['branch_name']}")
                print(f"   - Verify base branch 'main' exists (might be 'master')")
                print(f"   - Check GitHub token permissions")
        
        except ImportError:
            print(f"   [WARN]  pr_service not available")
        except requests.Timeout:
            print(f"   [WARN]  GitHub API request timed out")
        except Exception as pr_error:
            print(f"   [WARN]  Could not create PR: {str(pr_error)}")
        
        return state
    except Exception as e:
        print(f"   [WARN]  Error in PR creation node: {str(e)}")
        import traceback
        traceback.print_exc()
        return state


def node_summarize_results(state: WorkflowState) -> WorkflowState:
    """Node: Summarize and prepare final results"""
    print(f"\n[SUMMARY] Node: Summarizing results...")
    state['status'] = "complete"
    
    # Print summary
    print(f"\n{'='*70}")
    print(f"[RESULTS] WORKFLOW SUMMARY FOR {state['ticket_key']}")
    print(f"{'='*70}")
    print(f"Repository: {state['repo_url']}")
    print(f"Status: {state['status']}")
    print(f"Patches generated: {bool(state['patch'])}")
    print(f"Patches applied: {state.get('patches_applied', False)}")
    print(f"New files created: {len(state['created_files']) if state['created_files'] else 0}")
    if state['created_files']:
        for f in state['created_files']:
            print(f"  - {f}")
    print(f"Branch created: {state.get('branch_name', 'N/A')}")
    
    # Show PR status based on human_approval
    if state.get('human_approval', False):
        print(f"PR created: {state.get('pr_url', 'N/A')}")
    else:
        print(f"⏸️  AWAITING HUMAN APPROVAL for PR creation")
        print(f"   Branch ready: {state.get('branch_name', 'N/A')}")
        print(f"   Use /approve endpoint to create PR after review")
    
    print(f"{'='*70}\n")
    
    print(f"   [OK] Workflow completed successfully")
    return state


def should_continue(state: WorkflowState) -> str:
    """Router: Check if workflow should continue or fail"""
    if state['status'] == "failed":
        print(f"\n[STOP] Stopping workflow due to error: {state['error']}")
        return "end"
    return "continue"


def get_default_branch(repo_path: str) -> str:
    """
    Detect the default branch (main or master)
    """
    import subprocess
    try:
        # Check what the remote HEAD points to
        result = subprocess.run(
            ['git', 'symbolic-ref', 'refs/remotes/origin/HEAD'],
            cwd=repo_path,
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            # Output like: refs/remotes/origin/main
            ref = result.stdout.strip().split('/')[-1]
            if ref:
                return ref
    except:
        pass
    
    # Fallback: try common branch names
    for branch in ['main', 'master', 'develop']:
        check = subprocess.run(
            ['git', 'rev-parse', f'origin/{branch}'],
            cwd=repo_path,
            capture_output=True
        )
        if check.returncode == 0:
            return branch
    
    # Default fallback
    return "main"


def approval_checkpoint(state: WorkflowState) -> str:
    """
    Conditional edge: Check if human approval is granted for PR creation.
    Returns next node name based on human_approval flag.
    """
    if state.get("human_approval", False):
        print(f"✅ [HUMAN APPROVED] Creating PR...")
        return "create_pr"
    else:
        print(f"⏸️  [AWAITING APPROVAL] Skipping PR creation, waiting for human approval...")
        return "summarize_results"


def build_workflow():
    """Build and return the LangGraph workflow"""
    workflow = StateGraph(WorkflowState)
    
    # Add nodes
    workflow.add_node("fetch_jira_ticket", node_fetch_jira_ticket)
    workflow.add_node("clone_repository", node_clone_repository)
    workflow.add_node("index_repository", node_index_repository)
    workflow.add_node("retrieve_context", node_retrieve_context)
    workflow.add_node("generate_code", node_generate_code)
    workflow.add_node("apply_patches", node_apply_patches)
    workflow.add_node("create_files", node_create_files)
    workflow.add_node("commit_and_push", node_commit_and_push)
    workflow.add_node("create_pr", node_create_pr)
    workflow.add_node("summarize_results", node_summarize_results)
    
    # Set entry point
    workflow.set_entry_point("fetch_jira_ticket")
    
    # Add edges (transitions)
    workflow.add_edge("fetch_jira_ticket", "clone_repository")
    workflow.add_edge("clone_repository", "index_repository")
    workflow.add_edge("index_repository", "retrieve_context")
    workflow.add_edge("retrieve_context", "generate_code")
    workflow.add_edge("generate_code", "apply_patches")
    workflow.add_edge("apply_patches", "create_files")
    workflow.add_edge("create_files", "commit_and_push")
    
    # 🎯 CONDITIONAL EDGE: Check human_approval before creating PR
    workflow.add_conditional_edges(
        "commit_and_push",
        approval_checkpoint,
        {
            "create_pr": "create_pr",
            "summarize_results": "summarize_results"
        }
    )
    
    workflow.add_edge("create_pr", "summarize_results")
    workflow.add_edge("summarize_results", END)
    
    # Compile the workflow
    return workflow.compile()


# Create the workflow graph
workflow_graph = build_workflow()


def run_workflow_with_graph(ticket_key: str, repo_url: str):
    """
    Execute the workflow using LangGraph.
    
    Args:
        ticket_key: JIRA ticket key (e.g., "KAN-8")
        repo_url: GitHub repository URL
    
    Returns:
        Final workflow state with results
    """
    print(f"\n{'='*70}")
    print(f"[START] LangGraph Workflow")
    print(f"{'='*70}")
    print(f"Ticket: {ticket_key}")
    print(f"Repo: {repo_url}\n")
    
    # Initial state
    initial_state: WorkflowState = {
        "ticket_key": ticket_key,
        "repo_url": repo_url,
        "ticket_description": None,
        "repo_path": None,
        "context": None,
        "patch": None,
        "new_files": None,
        "created_files": None,
        "patches_applied": False,
        "branch_name": None,
        "base_branch": None,
        "commit_hash": None,
        "pr_url": None,
        "human_approval": False,
        "error": None,
        "status": "initialized"
    }
    
    # Execute workflow
    try:
        final_state = workflow_graph.invoke(initial_state)
        
        print(f"\n{'='*70}")
        print(f"[COMPLETE] Workflow Completed: {final_state['status']}")
        print(f"{'='*70}\n")
        
        return final_state
    except Exception as e:
        print(f"\n[FAIL] Workflow failed: {str(e)}")
        raise


# Export for backward compatibility - fallback to old interface
def run_workflow(ticket_key, repo_url):
    """Backward-compatible wrapper that uses LangGraph internally"""
    final_state = run_workflow_with_graph(ticket_key, repo_url)
    
    # Return in old format
    return (
        final_state.get('patch', ''),
        final_state.get('repo_path', ''),
        final_state.get('ticket_description', ''),
        final_state.get('new_files', []),
        final_state.get('created_files', [])
    )


if __name__ == "__main__":
    """
    Run workflow from command line.
    
    Usage:
        python langgraph_workflow.py <ticket_key> <repo_url>
    
    Environment variables (used as fallback):
        JIRA_TICKET_KEY: JIRA ticket key (default: KAN-8)
        GITHUB_REPO_URL: GitHub repository URL
    
    Example:
        python langgraph_workflow.py KAN-8 https://github.com/user/repo.git
        JIRA_TICKET_KEY=KAN-9 GITHUB_REPO_URL=https://... python langgraph_workflow.py
    """
    import sys
    import os
    
    # Get arguments from command line or environment
    ticket_key = sys.argv[1] if len(sys.argv) > 1 else os.getenv("JIRA_TICKET_KEY", "KAN-8")
    repo_url = sys.argv[2] if len(sys.argv) > 2 else os.getenv("GITHUB_REPO_URL", "")
    
    if not ticket_key or not repo_url:
        print("Error: Missing required arguments")
        print(__doc__)
        sys.exit(1)
    
    print(f"\nRunning workflow with:")
    print(f"  Ticket: {ticket_key}")
    print(f"  Repo: {repo_url}")
    
    try:
        state = run_workflow_with_graph(ticket_key, repo_url)
        print(f"\nFinal Status: {state['status']}")
        if state.get('error'):
            print(f"Error: {state['error']}")
    except Exception as e:
        print(f"Workflow execution failed: {e}")
        sys.exit(1)
