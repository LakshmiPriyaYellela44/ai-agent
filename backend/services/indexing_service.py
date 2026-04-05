"""
Code indexing and semantic search service.
Smart indexing - skips re-indexing already indexed repositories.
"""

import chromadb
from pathlib import Path
from config import get_settings

settings = get_settings()


class IndexingService:
    """Handle repository indexing and semantic search with smart deduplication."""
    
    def __init__(self):
        self.client = chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)
    
    def get_or_create_collection(self, repo_name: str):
        """Get or create Chroma collection for repository."""
        collection_name = f"repo_{repo_name.replace('/', '_').replace('.', '_')}"
        return self.client.get_or_create_collection(name=collection_name)
    
    def is_repository_indexed(self, repo_name: str) -> bool:
        """Check if repository is already indexed (has documents)."""
        try:
            collection = self.get_or_create_collection(repo_name)
            count = collection.count()
            is_indexed = count > 0
            if is_indexed:
                print(f"✓ Repository '{repo_name}' already indexed ({count} files)")
            return is_indexed
        except Exception as e:
            print(f"Error checking if repo is indexed: {e}")
            return False
    
    def index_repository(self, repo_path: Path, repo_name: str, force_reindex: bool = False):
        """
        Index all relevant files in repository.
        
        Args:
            repo_path: Path to repository
            repo_name: Name of repository
            force_reindex: If True, clear and re-index even if already indexed
            
        Returns:
            Number of files indexed (0 if already indexed and not forced)
        """
        # Smart indexing: skip if already indexed
        if not force_reindex and self.is_repository_indexed(repo_name):
            print(f"[SKIP] Repository '{repo_name}' is already indexed. Using cached index.")
            return 0
        
        collection = self.get_or_create_collection(repo_name)
        
        # If force_reindex, clear collection first
        if force_reindex:
            collection.delete(where={})  # Delete all documents
            print(f"⚠ Clearing collection for {repo_name} (force_reindex=True)")
        
        indexed_count = 0
        
        # Index common source files
        extensions = {'.py', '.js', '.ts', '.java', '.cpp', '.go', '.rs', '.md', '.txt'}
        ignore_dirs = {'.git', '__pycache__', 'node_modules', '.venv', 'venv', 'dist', 'build'}
        
        for file_path in repo_path.rglob('*'):
            if file_path.is_file():
                if file_path.suffix in extensions:
                    if not any(ignore in file_path.parts for ignore in ignore_dirs):
                        try:
                            content = file_path.read_text(errors='ignore')
                            rel_path = file_path.relative_to(repo_path)
                            
                            collection.add(
                                ids=[f"{repo_name}:{rel_path}:{str(hash(content))[:8]}"],
                                documents=[content],
                                metadatas=[{
                                    "repo": repo_name,
                                    "file_path": str(rel_path),
                                    "language": file_path.suffix[1:],
                                    "size": len(content)
                                }]
                            )
                            indexed_count += 1
                        except Exception as e:
                            print(f"Error indexing {file_path}: {e}")
        
        print(f"✓ Indexed {indexed_count} NEW files from {repo_name}")
        return indexed_count
    
    def search(self, repo_name: str, query: str, limit: int = 5) -> list:
        """Search indexed repository."""
        collection = self.get_or_create_collection(repo_name)
        
        try:
            results = collection.query(
                query_texts=[query],
                n_results=limit
            )
            
            # Extract chunks
            chunks = []
            if results['documents'] and results['documents'][0]:
                for doc, meta in zip(results['documents'][0], results['metadatas'][0]):
                    chunks.append({
                        'file_path': meta['file_path'],
                        'content': doc[:500],  # First 500 chars
                        'language': meta['language']
                    })
            
            return chunks
        except Exception as e:
            print(f"Search failed: {e}")
            return []
