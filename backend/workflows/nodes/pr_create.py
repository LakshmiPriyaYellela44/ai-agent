"""
Node: PR_CREATE - Create pull request with generated code changes.

Flow:
1. Verify user approval
2. Apply code changes to files using LLMCodeApplier
3. Commit changes to new branch
4. Create GitHub PR with actual URL
5. Return PR link for user

Uses system prompt to guide PR quality standards.
"""

from pathlib import Path
from services.git_service import GitService
from services.llm_service import LLMService
from services.code_writer import LLMCodeApplier
from config import get_settings
from workflows.prompts.prompt_manager import get_system_prompt

settings = get_settings()

# Load this node's system prompt
SYSTEM_PROMPT = get_system_prompt("pr_create")


def pr_create_node(state: dict) -> dict:
    """
    Create pull request with actual code changes applied.
    
    REQUIRES: user_approved must be True (set after user approval via chat)
    
    Args:
        state: Dict with:
            - generated_code: LLM-generated changes (JSON format with file operations)
            - repo_paths: Dict of {repo_url: repo_path}
            - user_message: Original user request
            - ticket_ids: List with JIRA ticket ID
            - user_approved: Boolean confirmation from user
    
    Returns:
        Updated state with:
        - pr_created: List of PR results with actual GitHub URLs
        - file_changes: List of files modified
        - pr_links: List of clickable PR URLs
    """
    
    # ===== CHECK 1: Did user approve? =====
    if not state.get('user_approved', False):
        state['error'] = '❌ Cannot create PR - User has not approved the generated code. Waiting for approval.'
        state['node_executed'] = 'pr_create'
        print(f"[BLOCKED] {state['error']}")
        return state
    
    repo_paths = state.get('repo_paths', {})
    generated_code = state.get('generated_code', '')
    ticket_id = state.get('ticket_ids', ['AUTO'])[0] if state.get('ticket_ids') else 'AUTO'
    user_message = state.get('user_message', 'Auto-generated changes')
    
    if not repo_paths:
        state['error'] = 'No repositories available to create PR'
        return state
    
    if not generated_code:
        state['error'] = 'No generated code to apply'
        return state
    
    git_service = GitService()
    llm_service = LLMService()
    pr_results = []
    pr_links = []
    all_file_changes = []
    
    for repo_url, repo_path in repo_paths.items():
        try:
            repo_path_obj = Path(repo_path)
            
            print(f"\n[PR_CREATE] Processing {repo_url}...")
            
            # ===== STEP 1: Create branch =====
            import time
            timestamp = str(int(time.time()))[-6:]
            branch_name = f"feature/{ticket_id.lower()}-{timestamp}"
            
            git_service.create_branch(repo_path_obj, branch_name)
            print(f"[✓] Branch created: {branch_name}")
            
            # ===== STEP 2: Apply code changes using LLMCodeApplier =====
            code_applier = LLMCodeApplier(str(repo_path_obj))
            apply_result = code_applier.apply_llm_code_generation(generated_code)
            
            if not apply_result['success']:
                print(f"[WARN] Code application had issues: {apply_result.get('message', 'Unknown error')}")
                # Continue anyway - user can see what was attempted
            
            file_changes = apply_result.get('changes', [])
            all_file_changes.extend(file_changes)
            print(f"[✓] Applied {len(file_changes)} file changes")
            
            # ===== STEP 3: Commit changes =====
            commit_msg = f"[{ticket_id}] {user_message[:60]}"
            commit_hash = git_service.commit_changes(repo_path_obj, commit_msg)
            print(f"[✓] Committed: {commit_hash}")
            
            # ===== STEP 4: Generate PR description =====
            pr_desc_prompt = f"""{SYSTEM_PROMPT}

## Ticket
{ticket_id}

## User Request
{user_message}

## Changes Applied
{len(file_changes)} files modified:
{chr(10).join(f"- {change.get('file_path', 'unknown')}: {change.get('action', '?')}" for change in file_changes[:10])}

Create a professional, concise PR description."""
            
            pr_description = llm_service.generate(pr_desc_prompt, max_tokens=800)
            print(f"[✓] PR description generated")
            
            # ===== STEP 5: Create GitHub PR =====
            pr_info = git_service.create_pull_request(
                repo_path_obj,
                branch_name,
                f"[{ticket_id}] {user_message[:60]}",
                pr_description
            )
            
            # Extract PR URL if available
            pr_url = pr_info.get('pr_url', None)
            
            if pr_url:
                print(f"[✓✓✓] PR CREATED: {pr_url}")
                pr_links.append({
                    'ticket': ticket_id,
                    'repo': repo_url,
                    'url': pr_url,
                    'pr_number': pr_info.get('pr_number'),
                    'branch': branch_name
                })
            else:
                print(f"[INFO] Branch pushed (PR URL not available): {pr_info.get('status', 'pushed')}")
                pr_links.append({
                    'ticket': ticket_id,
                    'repo': repo_url,
                    'branch': branch_name,
                    'status': 'branch_pushed',
                    'message': 'Branch pushed successfully. Manual PR creation may be needed.'
                })
            
            pr_results.append({
                'repo': repo_url,
                'branch': branch_name,
                'pr_info': pr_info,
                'files_changed': file_changes,
                'commit_hash': commit_hash
            })
        
        except Exception as e:
            print(f"[ERROR] PR creation failed for {repo_url}: {e}")
            import traceback
            traceback.print_exc()
            state['error'] = f"PR creation error: {str(e)}"
            return state
    
    # ===== Update state with results =====
    state.update({
        'pr_created': pr_results,
        'pr_links': pr_links,
        'file_changes': all_file_changes,
        'node_executed': 'pr_create',
        'status': 'pr_created_with_real_links'
    })
    
    print(f"\n[✓✓✓] PR_CREATE NODE COMPLETE: {len(pr_links)} PR(s) created")
    
    return state
