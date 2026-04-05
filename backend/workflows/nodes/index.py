"""
Node: INDEX - Index repositories in Chroma (skip if already indexed).
Smart indexing - only re-indexes if explicitly requested (force_reindex=True).
Uses system prompt to guide indexing strategy.
"""

from pathlib import Path
from services.indexing_service import IndexingService
from workflows.prompts.prompt_manager import get_system_prompt

# Load this node's system prompt
SYSTEM_PROMPT = get_system_prompt("index")


def index_node(state: dict) -> dict:
    """
    Index repositories in Chroma vector database.
    Automatically skips already indexed repos (SMART INDEXING).
    
    Args:
        state: Dict with 'repo_paths' and optional 'force_reindex'
    
    Returns:
        Updated state with 'indexed_repos'
    """
    repo_paths = state.get('repo_paths', {})
    force_reindex = state.get('force_reindex', False)  # Optional: force re-indexing
    indexing_service = IndexingService()
    indexed_repos = {}
    
    for url, path in repo_paths.items():
        repo_name = url.rstrip('/').split('/')[-1].replace('.git', '')
        
        try:
            # Smart indexing - skips if already indexed (unless force_reindex=True)
            count = indexing_service.index_repository(
                Path(path), 
                repo_name,
                force_reindex=force_reindex
            )
            indexed_repos[repo_name] = count
            print(f"[OK] {repo_name}: {count} files indexed")
        except Exception as e:
            print(f"[ERROR] Indexing failed for {repo_name}: {e}")
            state['error'] = str(e)
            return state
    
    state.update({
        'indexed_repos': indexed_repos,
        'node_executed': 'index'
    })
    
    return state
