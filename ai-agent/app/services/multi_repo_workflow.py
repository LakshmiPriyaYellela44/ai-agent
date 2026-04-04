"""
Multi-Repository Workflow with Chat Refinement
Handles JIRA tickets that require changes across multiple repositories
with interactive human-LLM chat for code refinement before PR creation
"""

import re
from typing import List, Dict, Optional, Tuple
from app.services.langgraph_workflow import run_workflow_with_graph
from app.llm.groq_client import generate


def extract_repo_urls_from_ticket(ticket_description: str) -> List[str]:
    """
    Extract GitHub repository URLs from JIRA ticket description
    Supports multiple repo URLs in various formats:
    - https://github.com/owner/repo
    - https://github.com/owner/repo.git
    - github.com/owner/repo
    """
    # Regex to match GitHub URLs
    github_regex = r'https?://(?:www\.)?github\.com[:/][\w\-]+/[\w\-]+'
    
    matches = re.findall(github_regex, ticket_description)
    
    # Ensure .git extension for consistency and remove duplicates
    repos = list(set([
        url if url.endswith('.git') else f"{url}.git"
        for url in matches
    ]))
    
    return repos


def extract_affected_files(ticket_description: str) -> Dict[str, List[str]]:
    """
    Extract file paths affected in each repository
    Format examples in JIRA:
    - repo: https://github.com/user/repo -> files: src/App.js, src/utils/helper.js
    """
    affected = {}
    
    # Look for repo mentions followed by file lists
    lines = ticket_description.split('\n')
    current_repo = None
    
    for line in lines:
        # Check if line mentions a repo
        repo_match = re.search(r'https?://(?:www\.)?github\.com[:/]([\w\-]+/[\w\-]+)', line)
        if repo_match:
            repo_url = repo_match.group(0)
            if not repo_url.endswith('.git'):
                repo_url += '.git'
            current_repo = repo_url
            affected[current_repo] = []
        
        # Check if line mentions files
        elif current_repo and ('file' in line.lower() or '/' in line):
            # Extract file paths
            files = re.findall(r'[\w/.-]+\.(js|py|jsx|tsx|ts|java|go|rb|php|html|css)', line)
            affected[current_repo].extend(files)
    
    return affected


class MultiRepoWorkflow:
    """Orchestrates workflow across multiple repositories"""
    
    def __init__(self, ticket_key: str, ticket_description: str):
        self.ticket_key = ticket_key
        self.ticket_description = ticket_description
        self.repos = extract_repo_urls_from_ticket(ticket_description)
        self.affected_files = extract_affected_files(ticket_description)
        self.workflow_states = {}
        self.chat_history = []
        self.generated_files_by_repo = {}
    
    async def process_all_repos(self) -> Dict:
        """
        Process JIRA ticket across all discovered repositories
        Returns: Dictionary with results for each repo
        """
        if not self.repos:
            return {
                "status": "error",
                "message": "No GitHub repositories found in JIRA ticket",
                "ticket": self.ticket_key
            }
        
        print(f"\n[MULTI-REPO] Processing {len(self.repos)} repositories for {self.ticket_key}")
        print(f"Repos: {self.repos}\n")
        
        results = {}
        
        for repo_url in self.repos:
            try:
                print(f"[REPO] Processing: {repo_url}")
                
                # Run workflow for this repo
                state = run_workflow_with_graph(self.ticket_key, repo_url)
                
                self.workflow_states[repo_url] = state
                
                # Store generated files for chat refinement
                self.generated_files_by_repo[repo_url] = {
                    "files": state.get('created_files', []),
                    "patch": state.get('patch', ''),
                    "branch": state.get('branch_name', ''),
                    "status": state.get('status', '')
                }
                
                results[repo_url] = {
                    "status": state.get('status'),
                    "files_created": len(state.get('created_files', [])),
                    "branch": state.get('branch_name'),
                    "pr_url": state.get('pr_url')
                }
                
                print(f"   [OK] Completed: {len(state.get('created_files', []))} files")
            
            except Exception as e:
                print(f"   [FAIL] Error: {str(e)}")
                results[repo_url] = {
                    "status": "failed",
                    "error": str(e)
                }
        
        return results
    
    def get_generated_files_summary(self) -> str:
        """
        Get human-readable summary of all generated files for chat context
        """
        summary = f"\n{'='*70}\n"
        summary += f"GENERATED FILES ACROSS {len(self.generated_files_by_repo)} REPOSITORIES\n"
        summary += f"{'='*70}\n\n"
        
        for repo_url, files_info in self.generated_files_by_repo.items():
            summary += f"Repository: {repo_url}\n"
            summary += f"Branch: {files_info['branch']}\n"
            summary += f"Files Created: {len(files_info['files'])}\n"
            
            for file_path in files_info['files']:
                summary += f"  - {file_path}\n"
            
            summary += "\n"
        
        return summary
    
    async def chat_refinement(self, user_message: str) -> str:
        """
        Interactive chat with LLM to refine generated files
        User can suggest changes, improvements, or fixes
        """
        # Build context for LLM
        context = f"""
You are code review assistant helping refine AI-generated code for JIRA ticket {self.ticket_key}.

JIRA Ticket Description:
{self.ticket_description}

{self.get_generated_files_summary()}

User's Feedback/Suggestion:
{user_message}

Based on the user's feedback:
1. Identify which files need to be changed
2. Suggest specific improvements
3. Provide updated code snippets
4. Ask clarifying questions if needed

Format your response as:
- FILES TO UPDATE: [list of files]
- CHANGES NEEDED: [detailed changes]
- UPDATED CODE: [code snippets]
- CLARIFICATIONS: [any questions]
"""
        
        # Get LLM response
        response = generate(context, "")
        
        # Store in chat history
        self.chat_history.append({
            "role": "user",
            "message": user_message,
            "timestamp": __import__('time').time()
        })
        
        self.chat_history.append({
            "role": "assistant",
            "message": response,
            "timestamp": __import__('time').time()
        })
        
        return response
    
    async def apply_chat_suggestions(self, suggestions: str) -> Dict:
        """
        Apply suggestions from chat to update generated files
        Returns: Updated file contents
        """
        updated_files = {}
        
        # Parse suggestions to identify files and changes
        # This is a simplified version - in production would be more sophisticated
        
        for repo_url, files_info in self.generated_files_by_repo.items():
            for file_path in files_info['files']:
                # For each file, ask LLM to generate updated version
                update_prompt = f"""
Based on this feedback for {file_path}:
{suggestions}

Generate the COMPLETE updated code for {file_path}.
Return ONLY the code, no explanations.
"""
                
                updated_code = generate(update_prompt, "")
                
                updated_files[file_path] = {
                    "original": "TODO: store original",
                    "updated": updated_code,
                    "repo": repo_url
                }
        
        return updated_files
    
    async def finalize_and_create_prs(self) -> Dict:
        """
        After chat refinement complete, create PRs for all repos
        """
        pr_results = {}
        
        print(f"\n[MULTI-REPO] Creating PRs for {len(self.workflow_states)} repositories\n")
        
        for repo_url, state in self.workflow_states.items():
            try:
                # PR already created during workflow, just collect results
                pr_url = state.get('pr_url')
                
                pr_results[repo_url] = {
                    "status": "success" if pr_url else "pending",
                    "pr_url": pr_url,
                    "branch": state.get('branch_name'),
                    "files_created": len(state.get('created_files', []))
                }
                
                print(f"[PR] {repo_url}")
                print(f"   URL: {pr_url}")
                print(f"   Files: {len(state.get('created_files', []))}\n")
            
            except Exception as e:
                pr_results[repo_url] = {
                    "status": "error",
                    "error": str(e)
                }
        
        return pr_results
    
    def get_status(self) -> Dict:
        """Get current status of multi-repo workflow"""
        return {
            "ticket": self.ticket_key,
            "repositories": len(self.repos),
            "generated_files": len(self.generated_files_by_repo),
            "chat_messages": len(self.chat_history),
            "workflow_states": {
                repo: state.get('status')
                for repo, state in self.workflow_states.items()
            }
        }
