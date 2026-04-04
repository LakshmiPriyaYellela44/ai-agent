"""
Workflow history tracking module.

Tracks completed JIRA tickets and their corresponding PR URLs to prevent
duplicate PR creation and provide users with previous implementation links.
"""

import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# History file location
HISTORY_DB = Path(__file__).parent.parent.parent / "workflow_history.json"


def get_workflow_history() -> Dict[str, Any]:
    """
    Load workflow history from file.

    Returns:
        Dictionary mapping "{ticket_key}:{repo}" to PR information
    """
    if not HISTORY_DB.exists():
        logger.info("Creating new workflow history database")
        return {}

    try:
        with open(HISTORY_DB, 'r') as f:
            history = json.load(f)
            logger.debug(f"Loaded {len(history)} completed workflows")
            return history
    except Exception as e:
        logger.error(f"Failed to load history: {str(e)}")
        return {}


def save_workflow_history(history: Dict[str, Any]) -> None:
    """
    Save workflow history to file.

    Args:
        history: Dictionary of completed workflows

    Raises:
        IOError: If file cannot be written
    """
    try:
        with open(HISTORY_DB, 'w') as f:
            json.dump(history, f, indent=2)
            logger.info(f"Saved {len(history)} workflows to history")
    except IOError as e:
        logger.error(f"Failed to save history: {str(e)}")
        raise


def get_completed_workflow(
    ticket_key: str,
    repo_url: str
) -> Optional[Dict[str, Any]]:
    """
    Check if a JIRA ticket + repo combination was already processed.

    Args:
        ticket_key: JIRA ticket key (e.g., "LEAR-3")
        repo_url: GitHub repository URL

    Returns:
        PR information dict if found, None otherwise
    """
    if not ticket_key or not repo_url:
        raise ValueError("ticket_key and repo_url cannot be empty")

    history = get_workflow_history()

    # Normalize repo URL for comparison
    repo_normalized = repo_url.rstrip('/').replace('.git', '')

    # Create lookup key
    history_key = f"{ticket_key}:{repo_normalized}"

    if history_key in history:
        pr_info = history[history_key]
        logger.info(
            f"Found completed workflow: {ticket_key} in {repo_normalized}"
        )
        return pr_info

    logger.debug(f"No previous workflow found for {history_key}")
    return None


def save_completed_workflow(
    ticket_key: str,
    repo_url: str,
    pr_number: int,
    pr_url: str,
    branch_name: str,
    files_created: int
) -> None:
    """
    Save a completed workflow to history.

    Args:
        ticket_key: JIRA ticket key
        repo_url: GitHub repository URL
        pr_number: GitHub PR number
        pr_url: Full URL to the PR
        branch_name: Git branch name created
        files_created: Number of files created/modified

    Raises:
        ValueError: If required parameters are empty
    """
    if not ticket_key or not repo_url or not pr_url:
        raise ValueError(
            "ticket_key, repo_url, and pr_url are required"
        )

    history = get_workflow_history()

    # Normalize repo URL
    repo_normalized = repo_url.rstrip('/').replace('.git', '')
    history_key = f"{ticket_key}:{repo_normalized}"

    # Store PR information
    history[history_key] = {
        "ticket_key": ticket_key,
        "repo_url": repo_url,
        "pr_number": pr_number,
        "pr_url": pr_url,
        "branch_name": branch_name,
        "files_created": files_created,
        "completed_at": None  # Will be set by LLM timestamp if needed
    }

    save_workflow_history(history)
    logger.info(f"Saved workflow: {history_key} → PR #{pr_number}")
